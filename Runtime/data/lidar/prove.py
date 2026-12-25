#!/usr/bin/env python3
"""Error of the city's roofs and decks against the laser scans, and the pictures. python3 Runtime/data/lidar/prove.py <state.pkl before> [errors] [bridges] [skyline]
Roofs: every return on a roof (single pulse, more than 2 m above ground) against the model surface at the same place. Decks: centre line every 2 m."""
import json, math, os, pickle, sys
import numpy as np, shapely
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.normpath(os.path.join(H, '..', '..', '..')); O = os.path.join(R, 'Handoff/renders/worldgen')
sys.path[:0] = [H, os.path.join(R, 'Runtime/worldgen'), os.path.join(R, 'World')]
import county, decks, points, wg_state
def surface(K, near):
    """Houses as (outline, roof, pitch), low ones first."""
    return sorted(((h.poly, h.roof_z, (getattr(h, 'scan', None) or {}).get('pitch', .42) if h.pitched else 0.0, h) for h in near), key=lambda t: t[1])
def roof_error(K, base, ids, src):
    """Mean absolute error per house. base: the houses whose footprints are tested; K: the model under test."""
    r = {}
    tiles = {}
    for h in base:
        if h.id in ids: tiles.setdefault((int(h.c[0] // 256), int(-h.c[1] // 256)), []).append(h)
    for (i, j), hs in sorted(tiles.items()):
        q = np.concatenate([src.tile(a, b) for a in (i - 1, i, i + 1) for b in (j - 1, j, j + 1) if src is county or os.path.exists(county.C / f'noaa/{a}_{b}.pts')] or [np.zeros(0, [('x', 'f8'), ('y', 'f8'), ('z', 'f4'), ('k', 'u1')])])
        q = q[((q['k'] & 64) > 0) & ~np.isin(q['k'] & 63, (2, 9, 13, 17, 20))]
        if not len(q): continue
        o = np.argsort(q['x']); q = q[o]
        for h in hs:
            b = h.poly.bounds; a0, a1 = np.searchsorted(q['x'], (b[0], b[2])); p = q[a0:a1]; p = p[(p['y'] > b[1]) & (p['y'] < b[3])]; m = shapely.contains_xy(h.poly.buffer(-.8), p['x'], p['y']) & (p['z'] > h.zg.min() + 2); p = p[m]
            if len(p) < 25: continue
            z = np.full(len(p), np.nan)
            for poly, roof, pitch, g in surface(K, [K.houses[i] for i in K.tree.query(h.poly)]):
                k = shapely.contains_xy(poly, p['x'], p['y']); z[k] = roof if not pitch else roof + pitch * shapely.distance(poly.exterior, shapely.points(p['x'][k], p['y'][k]))
            e = np.abs(z - p['z']); e = e[np.isfinite(e)]
            if len(e): r[h.id] = (float(e.mean()), h.area)
    return r
def stats(e): e = np.asarray(e); return f'mean {e.mean():.2f} m, 90 % below {np.percentile(e, 90):.2f} m, n {len(e)}'
def deck_z(G, l):
    """Model height on the points of link l in another state of the model: nearest bridge link that shares a map way."""
    best, z = np.full(len(l.p), 5.0), G.H(l.p).copy()
    for o in G.links:
        if set(o.ways) & set(l.ways):
            ln = shapely.LineString(o.p); pt = shapely.points(l.p); d = shapely.distance(ln, pt); k = d < best; z[k] = np.interp(shapely.line_locate_point(ln, pt[k]), o.s, o.z); best[k] = d[k]
    return z
def main():
    _, G0, K0 = pickle.load(open(sys.argv[1], 'rb')); G1, K1 = wg_state.load('miami'); what = sys.argv[2:] or ['errors', 'bridges', 'skyline']; os.makedirs(O, exist_ok=True)
    path = np.array(json.load(open(os.path.join(R, 'Runtime/director/paths/miami.json')))['line']); P = shapely.LineString(np.c_[path[:, 0], -path[:, 2]]); shapely.prepare(P)
    if 'errors' in what:
        ids = {h.id for h in K1.houses if h.src == 'scan' and '#' not in h.id}; base = [h for h in K0.houses if h.near]
        near = {h.id for h in base if P.distance(h.poly) < 300}; done = {h.id for h in K1.houses if h.src == 'scan'}
        print('houses within 300 m of the path', len(near), 'measured', len(near & done), '| in the detail box', len(base), 'measured', len({h.id for h in base} & done), 'with volumes', len({h.part_of for h in K1.houses if '#' in h.id}))
        for name, src in (('county 2024 (source of the heights)', county), ('NOAA 2019 (independent)', points)):
            a, b = roof_error(K0, base, ids, src), roof_error(K1, base, ids, src); k = sorted(set(a) & set(b)); kn = [i for i in k if i in near]
            for t, q in (('all', k), ('300 m from the path', kn)):
                if q: print('roofs', name, t, '\n   before', stats([a[i][0] for i in q]), '\n   after ', stats([b[i][0] for i in q]), '| weighted by area', *(round(float(np.average([d[i][0] for i in q], weights=[d[i][1] for i in q])), 2) for d in (a, b)))
    if 'errors' in what or 'decks' in what:
        for t, L in (('all decks', G1.bridges), ('decks within 30 m of the path', [l for l in G1.bridges if P.distance(l.poly) < 30])):
            A, B, N, n = [], [], [], 0
            for l in L:
                if not l.scanned or l.guess: continue
                z = G1.scanned(l); n += 1; A.append(np.abs(deck_z(G0, l) - z)); B.append(np.abs(l.z - z))
            print(t, n, 'measured of', len(L), '\n   before', stats(np.concatenate(A)), '\n   after ', stats(np.concatenate(B)))
    import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
    plt.rcParams.update({'font.size': 9, 'axes.spines.top': False, 'axes.spines.right': False, 'axes.edgecolor': '#888', 'figure.facecolor': 'white'})
    if 'bridges' in what:
        M = [('MacArthur Causeway, east bridge, westbound', ['w128495183', 'w38842331']), ('MacArthur Causeway, east bridge, eastbound', ['w809021248', 'w38842634', 'w86626789']), ('MacArthur Causeway, west bridge, westbound', ['w1119777532', 'w1335994109', 'w11137691', 'w1335994108']),
             ('MacArthur Causeway, west bridge, eastbound', ['w38842647', 'w38842400', 'w680707624']), ('Venetian Causeway, west bridge', ['w39028112']), ('Brickell Avenue bridge, southbound', ['w213240950', 'w128504278', 'w293375992']), ('Julia Tuttle Causeway, west bridge', ['w39033447']), ('Julia Tuttle Causeway, east bridge', ['w39033504'])]
        f, ax = plt.subplots(4, 2, figsize=(15, 13)); used = set()
        for (t, ways), a in zip(M, ax.flat):
            L = [l for l in G1.links if (l.bridge or l.ramp) and set(l.ways) & set(ways) and l.kind != 'service']; L = [max(L, key=lambda l: l.length)] + [l for l in L if l is not max(L, key=lambda l: l.length)] if L else []
            if not L: a.set_title(t + ': not in the model'); continue
            l0 = L[0]; o = l0.p[0]; d = l0.p[-1] - o; d = d / np.hypot(*d); W = []
            for l in L:
                c = [(decks.cloud(n, l), n) for n in ('county', 'noaa')]
                for (q, n), col in zip(c, ('#9dbbd8', '#e3c49a')):
                    if q is None: continue
                    m = (np.abs(q[1]) < 3) & (q[2] > -1) & (q[2] < l.z.max() + 5); s = np.clip(q[0][m], 0, l.length); i = np.random.default_rng(1).permutation(m.sum())[:9000]; x = (l.at(s[i]) - o) @ d; a.plot(x, q[2][m][i], '.', ms=1.2, color=col, rasterized=True, zorder=1, label={'county': 'laser returns 2024', 'noaa': 'laser returns 2019'}[n] if l is l0 else None)
                x = (l.p - o) @ d; a.plot(x, deck_z(G0, l), color='#c0392b', lw=1.6, ls='--', label='deck before' if l is l0 else None); a.plot(x, l.z, color='#111', lw=1.8, label='deck now' if l is l0 else None); a.plot(x, G1.H(l.p), color='#7a9a5a', lw=1, label='terrain' if l is l0 else None)
                e = np.abs(l.z - G1.scanned(l)) if l.scanned else [np.nan]; e0 = np.abs(deck_z(G0, l) - G1.scanned(l)) if l.scanned else [np.nan]; W.append((l.length, np.mean(e0), np.mean(e)))
            w = np.array(W); a.set_title(t + ('   not in the scan, shape estimated' if any(getattr(l, 'guess', 0) for l in L) or not np.isfinite(w).all() else f'   mean error {np.average(w[:, 1], weights=w[:, 0]):.2f} m before, {np.average(w[:, 2], weights=w[:, 0]):.2f} m now'), fontsize=10, loc='left'); a.set_ylabel('height, m'); a.grid(alpha=.25); a.set_ylim(-1.5, None)
        ax[0, 0].legend(markerscale=6, fontsize=8, loc='upper left', frameon=False); [a.set_xlabel('distance along the bridge, m') for a in ax[-1]]; plt.tight_layout(); plt.savefig(os.path.join(O, 'miami_bridge_profiles.png'), dpi=75); print('miami_bridge_profiles.png')
    if 'skyline' in what:
        from PIL import Image, ImageDraw
        def view(kind, eye, az, fov, el, W=1500, Hh=300, far=3400):
            im = Image.new('RGB', (W, Hh), (196, 214, 230)); dr = ImageDraw.Draw(im); f = W / 2 / math.tan(fov / 2); ca, sa = math.cos(az), math.sin(az); hor = Hh * .86
            def pr(x, y, z): dx, dy = x - eye[0], y - eye[1]; u, v = dx * sa - dy * ca, dx * ca + dy * sa; return u / np.maximum(v, 1) * f + W / 2, hor - (z - eye[2]) / np.maximum(v, 1) * f, v
            dr.rectangle((0, hor, W, Hh), fill=(120, 140, 150))
            if kind == 'scan':
                z = np.full((Hh, W), np.inf)
                for i in range(math.floor((eye[0] - far) / 256), math.floor((eye[0] + far) / 256) + 1):
                    for j in range(math.floor((-eye[1] - far) / 256), math.floor((-eye[1] + far) / 256) + 1):
                        c = np.array([i * 256 + 128 - eye[0], -(j * 256 + 128) - eye[1]]); v = c @ [ca, sa]
                        if v < 100 or np.hypot(*c) > far or abs(c @ [sa, -ca]) > v * math.tan(fov / 2) + 300: continue
                        q = county.tile(i, j); q = q[(q['z'] > 2)]; u, w, d = pr(q['x'], q['y'], q['z']); ok = (u >= 1) & (u < W - 2) & (w >= 1) & (w < Hh - 2) & (d > 30)
                        for a in (0, 1):
                            for b in (0, 1, 2): np.minimum.at(z, ((w[ok]).astype(int).clip(0, Hh - 4) + b, u[ok].astype(int) + a), d[ok])
                g = np.isfinite(z); k = np.clip(np.where(g, z, 0) / far, 0, 1)[..., None]; I = np.asarray(im).copy(); I[g] = (np.array([70, 74, 82]) * (1 - k) + np.array([176, 192, 208]) * k)[g]; return Image.fromarray(I)
            hs = [h for h in kind.houses if np.hypot(*(h.c - eye[:2])) < far and (h.c - eye[:2]) @ [ca, sa] > 40]; F = []
            for h in hs:
                q = np.asarray(h.poly.exterior.coords)[:, :2]; z0, z1 = h.foot, h.roof_z + h.par
                for a, b in zip(q[:-1], q[1:]):
                    n = np.array([b[1] - a[1], a[0] - b[0]]); m = (a + b) / 2 - eye[:2]
                    if n @ m > 0 or m @ [ca, sa] < 30: continue
                    F.append((float(np.hypot(*m)), a, b, z0, z1, float(n @ [.6, -.5] / max(np.hypot(*n), 1e-6)), h))
            for dd, a, b, z0, z1, s, h in sorted(F, key=lambda t: -t[0]):
                x, y, _ = pr(np.array([a[0], b[0], b[0], a[0]]), np.array([a[1], b[1], b[1], a[1]]), np.array([z0, z0, z1, z1])); k = min(1, dd / far); c = np.array([150, 146, 138]) * (.72 + .4 * s) * (1 - k) + np.array([184, 200, 215]) * k; dr.polygon(list(zip(x, y)), fill=tuple(int(v) for v in np.clip(c, 0, 255)))
            return im
        from PIL import ImageFont
        for name, eye, to, fov in (('downtown', (-1500, 1085, 11.0), (-2900, 250), 82), ('beach', (2050, -900, 70.0), (3150, 900), 62)):
            az = math.atan2(to[1] - eye[1], to[0] - eye[0]); rows = [('before', view(K0, eye, az, math.radians(fov), 0)), ('now', view(K1, eye, az, math.radians(fov), 0)), ('laser scan 2024', view('scan', eye, az, math.radians(fov), 0))]; S = Image.new('RGB', (1500, 3 * 304))
            for i, (t, im) in enumerate(rows): S.paste(im, (0, i * 304)); ImageDraw.Draw(S).text((10, i * 304 + 6), t, fill=(20, 20, 20), font=ImageFont.load_default(20))
            S.save(os.path.join(O, f'miami_skyline_{name}.png')); print(f'miami_skyline_{name}.png')
if __name__ == '__main__': main()
