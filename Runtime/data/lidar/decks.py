#!/usr/bin/env python3
"""Bridge decks of Miami measured in the two laser scans: python3 Runtime/data/lidar/decks.py --ramps, then without  -> Runtime/worldgen/districts/miami_measured.json (read by wg_ground.link_z).
Per map bridge: height along the centre line every 5 m, clear width between the railings, railing height, and how much of it the scan shows. County scan (2024) first, NOAA (2019) where it is empty and as a second opinion."""
import json, math, os, sys
import numpy as np
from scipy import ndimage
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.normpath(os.path.join(H, '..', '..', '..'))
sys.path[:0] = [H, os.path.join(R, 'Runtime/worldgen'), os.path.join(R, 'World')]
import county, points
_T = {}
def cloud(src, l, pad=12):
    """Points beside a link: s along, u to the right, z, class."""
    if l.poly.is_empty: return None
    b = l.poly.bounds; out = []
    for i in range(math.floor((b[0] - pad) / 256), math.floor((b[2] + pad) / 256) + 1):
        for j in range(math.floor((-b[3] - pad) / 256), math.floor((-b[1] + pad) / 256) + 1):
            if (src, i, j) not in _T:
                if len(_T) > 24: _T.pop(next(iter(_T)))
                _T[src, i, j] = (county if src == 'county' else points).tile(i, j)
            q = _T[src, i, j]; out.append(q[(q['x'] > b[0] - pad) & (q['x'] < b[2] + pad) & (q['y'] > b[1] - pad) & (q['y'] < b[3] + pad)])
    q = np.concatenate(out)
    if not len(q): return None
    S = np.arange(0, l.length, 1.0); C = l.at(S); h = np.array([l.heading(s) for s in S])
    from scipy.spatial import cKDTree
    xy = np.c_[q['x'], q['y']]; d, k = cKDTree(C).query(xy, distance_upper_bound=pad + 14); m = np.isfinite(d); xy, k, q = xy[m], k[m], q[m]
    e = xy - C[k]; return S[k] + (e * h[k]).sum(1), e[:, 0] * h[k][:, 1] - e[:, 1] * h[k][:, 0], q['z'].astype(float), q['k']
def stations(l, c, ends, ds=2.0):
    """Height of the centre line every ds metres. Every station offers its flat surfaces; the smoothest well covered chain of them wins (dynamic programming), so a crossing deck above or a street below is not taken for this one."""
    s, u, z, k = c; st = np.arange(0, l.length + ds / 2, ds); cand = []; o = np.argsort(s); s, u, z, k = s[o], u[o], z[o], k[o]
    for x in st:
        a, b = np.searchsorted(s, (x - 1.6, x + 1.6)); L, Rr = np.interp(x, l.s, l.ul) + .5, np.interp(x, l.s, l.ur) - .5
        m = (u[a:b] > L) & (u[a:b] < Rr) & (np.abs(s[a:b] - x) < 1.6); U, Z, Kc = u[a:b][m], z[a:b][m], k[a:b][m] & 63; got = []; n = max(2, int(Rr - L))
        if len(Z) >= 8:
            h, e = np.histogram(Z, np.arange(Z.min() - .5, Z.max() + .6, .1)); w = ndimage.uniform_filter1d(h.astype(float), 5)
            for _ in range(5):
                p = int(w.argmax())
                if w[p] * 5 < 5: break
                zc = e[p] + .05; w[max(0, p - 8):p + 9] = 0; f = np.abs(Z - zc) < .45
                t = np.polyfit(U[f], Z[f], 1) if np.ptp(U[f]) > 2 else np.array([0, zc])
                if abs(t[0]) > .12: t = np.array([0, zc])
                r = Z - np.polyval(t, U); g = np.abs(r) < .12; mid = (L + Rr) / 2
                if g.sum() < 5: continue
                t0 = np.polyval(t, mid) + np.median(r[g]); cov = len(np.unique(((U[g] - L) / (Rr - L) * n).astype(int))) / n
                if cov > .3: got.append((float(t0), cov - .5 * float(np.isin(Kc[g], (2, 9, 13, 20)).mean()) * min(1, max(0, min(x, l.length - x) - 15) / 25), float(t[0])))      # bare earth in the middle of a bridge is what lies below it
        cand.append(got)
    INF = 1e9; prev = None; back = []                                             # state = candidate or "not seen" (carries the last height)
    for i, x in enumerate(st):
        e0 = lambda q: sum(.8 * max(0, abs(q - zz) - .35) for p, zz in ends if zz is not None and abs(x - p) < 1.1)
        cur = [(g[0], 1.0 - g[1] + e0(g[0]), g) for g in cand[i]]
        if prev is None: prev = [(q, c0, None, g) for q, c0, g in cur] + [(ends[0][1] if ends[0][1] is not None else (cand[i][0][0] if cand[i] else np.nan), .9, None, None)]; back.append(prev); continue
        new = []
        for q, c0, g in cur:
            best = (INF, None)
            for n, (pz, pc, _, pg) in enumerate(prev):
                dz = abs(q - pz) if np.isfinite(pz) else 0; t = pc + c0 + 2.0 * (max(0, dz - .14) / .12) * (1 if pg else .5)
                if t < best[0]: best = (t, n)
            new.append((q, best[0], best[1], g))
        n = min(range(len(prev)), key=lambda n: prev[n][1]); new += [(pz, pc + .9, n2, None) for n2, (pz, pc, _, _) in enumerate(prev) if pc < prev[n][1] + 6]
        back.append(new); prev = new
    n = min(range(len(prev)), key=lambda n: prev[n][1]); Zs, X = np.full(len(st), np.nan), np.full(len(st), np.nan)
    for i in range(len(st) - 1, -1, -1):
        q, _, b, g = back[i][n]
        if g: Zs[i], X[i] = g[0], g[2]
        n = b if b is not None else 0
    return st, Zs, X, min(p[1] for p in prev)
def smooth(st, z, sig=2.0):
    ok = np.isfinite(z)
    if ok.sum() < 3: return None
    q = np.interp(st, st[ok], z[ok]); q = ndimage.median_filter(q, 5, mode='nearest'); return ndimage.gaussian_filter1d(q, sig, mode='nearest')
def section(l, c, st, z):
    """Clear width and railing: height of the highest thing just outside each edge of the flat deck, median over the stations."""
    s, u, zz, k = c; d = zz - np.interp(s, st, z); a, b = float(np.median(l.ul)), float(np.median(l.ur)); m = (s > 6) & (s < l.length - 6); s, u, d = s[m], u[m], d[m]; E, W = [], []
    for x in np.arange(6, l.length - 6, 4.0):
        q = np.abs(s - x) < 3; U, D = u[q], d[q]; row = []
        for sg in (-1, 1):
            v = np.arange(2.0, 16, .25); lim = np.nan; rail = np.nan
            for w in v:
                f = np.abs(U - sg * (w + .125) - (a + b) / 2) < .2; flat = np.abs(D[f]) < .28
                if f.sum() >= 3 and flat.mean() < .5:
                    lim = w; g = (sg * (U - (a + b) / 2) > w - .15) & (sg * (U - (a + b) / 2) < w + .7) & (D > .3) & (D < 2.2); rail = np.percentile(D[g], 85) if g.sum() >= 3 else np.nan; break
            row += [lim, rail]
        E.append(row)
    if not E: return {}
    E = np.array(E); r = {}
    med = lambda v: round(float(np.nanmedian(v)), 2) if np.isfinite(v).sum() >= max(2, .3 * len(v)) else None
    L, Rr = med(E[:, 0]), med(E[:, 2])
    if L is not None and Rr is not None: r['clear_width'], r['offset'] = round(L + Rr, 2), round((Rr - L) / 2, 2)
    r['rail'] = [med(E[:, 1]), med(E[:, 3])]; return r
def piers(l, c, st, z):
    """Pulses that slip in below the deck hit its supports: spacing and one position of the comb that fits them, or {} when they show none."""
    s, u, zz, k = c; d = zz - np.interp(s, st, z); m = (u > l.ul.mean() - 2.5) & (u < l.ur.mean() + 2.5) & (d < -1.8) & (zz > .35) & ((k & 63) != 2); x = s[m]
    if len(x) < 60 or l.length < 90: return {}
    h = np.minimum(np.histogram(x, np.arange(0, l.length + .5, .5))[0], 6).astype(float); n = len(h); t = (np.arange(n) + .5) / 2; best = []; w = np.nonzero(h)[0]
    if len(w) < 12: return {}
    lo, hi = t[w[int(.03 * len(w))]], t[w[int(.97 * len(w))]]
    if hi - lo < 70: return {}
    I = (t >= lo) & (t <= hi); mean = h[I].mean()
    for P in np.arange(9, min(50, (hi - lo) / 3), .1):
        f = np.bincount((((t[I] - lo) % P) / P * int(P * 2)).astype(int), h[I], int(P * 2) + 1)[:int(P * 2)]; f = ndimage.uniform_filter1d(f, 5, mode='wrap') / ((hi - lo) / P); j = int(f.argmax()); q = f[j] / mean
        a = lo + (j + .5) / 2; hits = [h[max(0, int(2 * v) - 4):int(2 * v) + 5].sum() > 2 for v in np.arange(a, hi, P)]
        if sum(hits) >= 4 and np.mean(hits) > .65: best.append((q, P, a, hits))
    if not best: return {}
    q, P, a, hits = max((b for b in best), key=lambda b: b[0]); q, P, a, hits = max((b for b in best if abs(b[1] - min(c[1] for c in best if c[0] > .75 * q)) < 1.5), key=lambda b: b[0])      # twice the spacing fits as well: take the shortest
    return {'pier': round(float(P), 1), 'pier_at': l.at(a).round(1).tolist(), 'piers_seen': int(sum(hits))} if q > 1.9 else {}
def wall(l, c, st, z, x):
    """Barrier on the outer side of a causeway: distance of its face from the map's axis and its height above the pavement beside it; median of cuts every 10 m."""
    s, u, zz, k = c; ok = np.isfinite(x)
    if ok.sum() < 5: return None
    h = zz - np.interp(s, st, z) - np.interp(s, st[ok], x[ok]) * (u - (l.ul.mean() + l.ur.mean()) / 2); W = []
    for a in np.arange(10, l.length - 10, 10.0):
        m = np.abs(s - a) < 2.5
        for w in np.arange(4, 12, .2):
            f = m & (np.abs(u - w - .1) < .2)
            if f.sum() >= 4 and np.median(np.abs(h[f])) > .2:
                f = m & (u > w - .1) & (u < w + .8); t = float(np.percentile(h[f], 90)); W.append((w, t)); break
    W = np.array([q for q in W if .45 < q[1] < 1.35])
    if len(W) < max(4, .3 * l.length / 10): return None
    q = np.percentile(W, [20, 50, 80], axis=0); return {'ways': l.ways, 'name': l.name, 'face': round(float(q[1, 0]), 2), 'top': round(float(q[1, 1]), 2), 'spread': [round(float(q[2, i] - q[0, i]), 2) for i in (0, 1)], 'cuts': len(W), 'lane_edge_in_model': round(float(l.ur.mean()), 2)}
def walls(G):
    out = []
    for l in G.links:
        if l.name not in G.D.get('concrete_streets', []) or l.bridge or l.length < 80: continue
        for src in ('county', 'noaa'):
            c = cloud(src, l, 6)
            if c is None or len(c[0]) < 50 * l.length / 10: continue
            st, z, x, _ = stations(l, c, [(0, None), (l.length, None)]); q = smooth(st, z); w = wall(l, c, st, q, x) if q is not None else None
            if w: out.append({**w, 'source': src}); print('wall', w, src, flush=True); break
    return out
def approaches(G, top=None, old=()):
    """Roads that the scan shows well above the terrain where they reach a bridge (walled ramps, which the bare-earth terrain leaves out): from the bridge to where they touch the ground."""
    from shapely.geometry import LineString, Point
    key = lambda p: (round(float(p[0]), 1), round(float(p[1]), 1)); node = {}; out = [dict(q) for q in old]; raised = set(); done = set()
    for l in G.links:
        if l.kind != 'service':
            for i in (0, -1): node.setdefault(key(l.p[i]), []).append((l, i))
    todo = [k for k, a in node.items() if any(l.bridge for l, _ in a)]
    way = {r['id']: r for r in G.P.roads}
    while todo:
        k = todo.pop(); ground = [(l, i) for l, i in node[k] if not l.bridge]
        for l, i in ground:
            if l.id in done or l.length < 1.5: continue
            got = None
            for src in ('county', 'noaa'):
                c = cloud(src, l)
                if c is None or len(c[0]) < 50: continue
                v = (top or {}).get(k); st, z, x, _ = stations(l, c, [(0, v if i == 0 else None), (l.length, v if i else None)])
                if np.isfinite(z).mean() > (.55 if v is None else .4): got = smooth(st, z); break
            if got is None and l.length < 8 and (top or {}).get(k): st = np.array([0, l.length]); got = np.full(2, top[k])      # a short piece between two decks
            if got is None: continue
            d = got - G.H(l.at(st)); d = d if i == 0 else d[::-1]
            if not .6 < d[0] < (9 if (top or {}).get(k) is None else 25): continue                                    # less is bent into the last metres of the deck
            n = next((n for n, v in enumerate(d) if v < .3), next((n for n in range(len(d)) if d[n] < .5 and st[n] > 60), None)); top = top if top is not None else {}; far = key(l.p[-1 if i == 0 else 0]); whole = n is None or st[n] > l.length - 6; cut = l.length if whole else max(st[n], 8.0)
            print('raised', l.id, l.name, round(l.length), '%.1f m at the bridge, ground after %.0f m' % (d[0], cut), 'to the next node' if whole else '', flush=True); done.add(l.id)
            a, b = (0, cut) if i == 0 else (l.length - cut, l.length)
            for s0, s1, w, rev in l.seg:                                         # the map ways under this stretch
                u, v = max(a, s0), min(b, s1)
                if v - u < 1: continue
                f0, f1 = ((LineString(w['xy']).project(Point(l.at(q)), normalized=True)) for q in (u, v)); f0, f1 = sorted((f0, f1)); pa, pb = w.get('part', (0, 1)); f0, f1 = (0.0 if f0 * LineString(w['xy']).length < 1.5 else round(f0, 4)), (1.0 if (1 - f1) * LineString(w['xy']).length < 1.5 else round(f1, 4)); f0, f1 = round(pa + f0 * (pb - pa), 4), round(pa + f1 * (pb - pa), 4)
                out.append({'way': w['id'], 'from': f0, 'to': f1, 'height': round(float(d[0]), 1)})
            if whole and d[-1] > .6: top.setdefault(far, float((got if i == 0 else got[::-1])[-1])); todo.append(far)
    m = {}
    for q in out:                                                                # one stretch per way
        o = m.setdefault(q['way'], q); o['from'], o['to'], o['height'] = min(o['from'], q['from']), max(o['to'], q['to']), max(o['height'], q['height'])
    return sorted(m.values(), key=lambda q: q['way'])
_E = {}
def cost(t):
    """How badly link n fits the scan when one end is held at height v (all other ends as they are)."""
    n, i, v = t; l = _J[0][n]; e = list(_E.get(n) or _J[1](l)); e[i] = (e[i][0], v); b = 1e9
    for src in ('county', 'noaa'):
        c = cloud(src, l, 4)
        if c is not None and len(c[0]) > 50: b = min(b, stations(l, c, e)[3])
    return b if b < 1e9 else 0.0
def agree(G, jobs, rec, on, key, pool):
    """Decks that meet in the air must meet at one height: where the first pass disagrees, the height that fits all of them best is held and those links are measured again."""
    at = {}
    for n, l in enumerate(jobs):
        for i in (0, -1): at.setdefault(key(l.p[i]), []).append((n, i))
    todo = []
    for k, a in at.items():
        v = sorted((rec[n]['line'][i][2], n, i) for n, i in a if 'line' in rec[n])
        if k in on or len(v) < 2 or v[-1][0] - v[0][0] < .6: continue
        c = [[v[0][0]]]
        for q in v[1:]: c[-1].append(q[0]) if q[0] - c[-1][-1] < .6 else c.append([q[0]])
        todo.append((k, a, [float(np.mean(q)) for q in c]))
    T = [(n, i, v) for k, a, V in todo for v in V for n, i in a]; W = dict(zip(T, pool.map(cost, T, chunksize=1))); E = {}
    for k, a, V in todo:
        v = min(V, key=lambda v: sum(W[n, i, v] for n, i in a)); print('node', k, 'heights', np.round(V, 1).tolist(), 'costs', [round(sum(W[n, i, q] for n, i in a), 1) for q in V], '->', round(v, 1), flush=True)
        for n, i in a: E.setdefault(n, {})[i] = v
    return {n: [(p, e.get(i, v)) for (p, v), i in zip(_E.get(n) or _J[1](jobs[n]), (0, -1))] for n, e in E.items()}
def partly(l, st, z, ends):
    """A long bridge that the scan shows only from one end: what is seen, then a curve that leaves with the last slope and lands level at the other end."""
    ok = np.isfinite(z); n = len(st)
    for back in (False, True):
        o = ok[::-1] if back else ok; h = z[::-1] if back else z; k = next((i for i in range(n) if not o[i:i + 4].any()), n)
        if k * 2 < 60 or k > n - 20: continue
        q = smooth(st[:k], h[:k]); k -= 5; g = float(np.polyfit(st[k - 10:k], q[k - 10:k], 1)[0]); L = l.length - st[k]; e = ends[0 if back else -1][1]
        if e is None: continue
        t = (st[k:] - st[k]) / L; r = np.r_[q[:k], q[k] * (2 * t ** 3 - 3 * t ** 2 + 1) + g * L * (t ** 3 - 2 * t ** 2 + t) + e * (3 * t ** 2 - 2 * t ** 3)]
        return (r[::-1], [round(l.length - float(st[k])), round(l.length)]) if back else (r, [0, round(float(st[k]))])
    return None
def deck(n):
    l = _J[0][n]; ends = _E.get(n) or _J[1](l); got = {}
    for src in ('county', 'noaa'):
        c = cloud(src, l)
        if c is None or len(c[0]) < 50: continue
        st, z, x, _ = stations(l, c, ends); q = smooth(st, z)
        part = partly(l, st, z, ends) if np.isfinite(z).mean() < .35 and l.length > 200 else None
        if part: got[src] = (part[0], float(np.isfinite(z).mean()), z, x, {'measured_from_to': part[1], 'note': 'the scan stops over the water: beyond this a smooth curve to the other end, an estimate'}); continue
        if q is None or np.isfinite(z).mean() < .35: got[src] = (None, float(np.isfinite(z).mean())); continue
        got[src] = (q, float(np.isfinite(z).mean()), z, x, {**section(l, c, st, q), **piers(l, c, st, q)})
    good = [s for s in got if got[s][0] is not None]; r = {'ways': l.ways, 'name': l.name, 'kind': l.kind, 'length': round(l.length, 1), 'link': l.id}
    if good:
        for g in good[1:]:
            if 'pier' not in got[good[0]][4] and 'pier' in got[g][4]: got[good[0]][4].update({k: v for k, v in got[g][4].items() if k.startswith('pier')})
        s = max(good, key=lambda g: got[g][1] + (.12 if g == 'county' else 0)); q, seen, z, x, sec = got[s]; n = np.unique(np.r_[np.arange(0, l.length, 5.0), l.length]); P = l.at(n)
        r.update(source=s, seen=round(seen, 2), crossfall=round(float(np.nanmedian(x)), 3), **sec, line=np.c_[P, np.interp(n, st, q)].round(2).tolist())
        if len(good) == 2: d = got['county'][0] - got['noaa'][0]; r['other_scan'] = {'median': round(float(np.median(d)), 2), 'p90': round(float(np.percentile(np.abs(d), 90)), 2)}
    else: r['seen'] = round(max([v[1] for v in got.values()] or [0]), 2)
    zz = [p[2] for p in r.get('line', [[0, 0, 0]])]
    return r, ' '.join(map(str, (l.id, l.name, round(l.length), {k: v for k, v in r.items() if k not in ('ways', 'line', 'link', 'name', 'kind', 'length')}, 'z', zz[0], max(zz), zz[-1], '| ground', [None if e[1] is None else round(e[1], 2) for e in ends], 'old', round(float(l.z.max()), 1))))
def main():
    import wg_ground
    f = os.path.join(R, 'Runtime/worldgen/districts/miami_measured.json')
    if '--ramps' in sys.argv:                                                    # first pass, on the bridges of the map alone
        old = json.load(open(f)) if os.path.exists(f) and '--more' in sys.argv else {}      # --more: again, now that the decks themselves are measured
        if not old and os.path.exists(f): os.unlink(f)
        G = wg_ground.Ground('miami'); top = {}
        for l in G.bridges:
            if l.scanned:
                z = G.scanned(l)
                for i in (0, -1): top.setdefault((round(float(l.p[i][0]), 1), round(float(l.p[i][1]), 1)), []).append(float(z[i]))
        q = approaches(G, {k: float(np.median(v)) for k, v in top.items()}, old.get('ramps', ())); json.dump({'schema': 'p992.measured/1', 'ramps': q}, open(f, 'w')); print(len(q), 'raised stretches'); return
    ramps = json.load(open(f)).get('ramps', []) if os.path.exists(f) else []; G = wg_ground.Ground('miami'); key = lambda p: (round(float(p[0]), 1), round(float(p[1]), 1)); on = {key(l.p[i]) for l in G.links if not l.bridge and l.kind != 'service' for i in (0, -1)}
    only = [a for a in sys.argv[1:] if a[0] != '-']; jobs = [l for l in G.bridges if not only or any(w in l.ways or w == l.id for w in only)]; import multiprocessing as mp
    global _J; _J = (jobs, lambda l: [(p, float(G.H(l.p[i])) if key(l.p[i]) in on else None) for p, i in ((0, 0), (l.length, -1))])
    rec, text, todo = [None] * len(jobs), {}, list(range(len(jobs)))
    for turn in range(4):
        with mp.get_context('fork').Pool(4) as pool:                              # a new pool sees the heights held so far
            for n, (r, t) in zip(todo, pool.imap(deck, todo)): rec[n], text[n] = r, t
            if turn == 3: break
            E = agree(G, jobs, rec, on, key, pool)
        if not E: break
        _E.update(E); todo = sorted(E)
    for n in sorted(text): print(text[n])
    for r in rec:                                                                # its twin beside it without any returns: the same curve, an estimate
        if 'line' in r or r['length'] < 200: continue
        for o in rec:
            if o.get('measured_from_to') and o['name'] == r['name'] and abs(o['length'] - r['length']) < 20:
                l = next(l for l in jobs if l.id == r['link']); A = np.array(o['line']); ln = __import__('shapely').LineString(A[:, :2]); s = np.r_[0, np.cumsum(np.hypot(*np.diff(A[:, :2], axis=0).T))]; n = np.unique(np.r_[np.arange(0, l.length, 5.0), l.length]); P = l.at(n)
                if ln.distance(__import__('shapely').Point(l.at(l.length / 2))) < 40: r.update(source='estimate', note='same as its twin ' + o['link'], line=np.c_[P, np.interp(__import__('shapely').line_locate_point(ln, __import__('shapely').points(P)), s, A[:, 2])].round(2).tolist())
    if only:
        d = json.load(open(f)); by = {r['link']: r for r in rec}; d['bridges'] = [by.get(b['link'], b) for b in d['bridges']]; json.dump(d, open(f, 'w'), separators=(',', ':')); print(len(by), 'links replaced')
    else:
        json.dump({'schema': 'p992.measured/1', 'frame': 'x east, y north, z NAVD88; metres', 'credit': 'USGS 3DEP (Miami-Dade 2024), NOAA topobathymetric lidar 2019; US public domain', 'ramps': ramps, 'walls': walls(G), 'bridges': rec}, open(f, 'w'), separators=(',', ':'))
if __name__ == '__main__': main()
