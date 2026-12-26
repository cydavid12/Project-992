#!/usr/bin/env python3
"""The free ways of the people: takes the lines places.py has planned on the bare map and lays them through the city as it was really built (walls.py), so that nobody walks through anything.
  python3 ways.py miami [in.p9ca] [out.p9ca]      an existing cast.p9ca without a new places.py (about 6 minutes, 6 GB); places.py calls fit() by itself
Written into the file:
  walk_p, walk_n   new middle lines, 2 m between the points, on the ground that is drawn; only pieces that are free from end to end, only where the drive can see them (OUT metres)
  walk_d           at every point the direction across the line (x, z); walk_w: how far to that side one may walk, cm to the left (against walk_d) and to the right of the line. Between two points a side s is the straight line
                   from p0 + d0 * clamp(s) to p1 + d1 * clamp(s): every such line has been tried, a body 0.30 m in radius fits all along
  link             at both ends of every line [line, point, direction]: where one goes on, in a straight step that is free for everybody on the line; -1: turn round
  spot_free        room round a standing place for the middles of people, cm; spot_wide: free length of wall to either side for a show, cm
  foot_key, foot   blocks of 16 m near crossings, bays and stages, 64 x 64 cells: 0 nobody can stand here, 255 a kerb, else height in 2 cm steps above foot_y"""
import json, math, os, struct, sys, time
import numba
import numpy as np
import shapely
from scipy.spatial import cKDTree
from shapely.geometry import LineString
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import store  # noqa: E402
import walls  # noqa: E402
OUT, ROOM, SIDE, STEP, SUB, MIN = 150., .30, 1.6, .1, 8, 4                       # metres from the drive; free radius; reach across; steps across; rows in 2 m; points of the shortest line
WALK = np.zeros(16, bool); WALK[[3, 5, 6, 7, 10]] = True                        # car parks (drives over the pavement), pavement, plaza, concrete


@numba.njit(cache=True)
def _way(free, cost, start, n, nt, sub, jump):
    """The cheapest way along the rows of every line: column at each point, -1 where a line is broken; first[k]: a new piece begins at k. free[k, u, t]: row u of 0..sub-1 between k and k + 1."""
    N = len(cost); best = np.full((N, nt), 1e9); frm = np.full((N, nt), -9, np.int32); col = np.full(N, -1, np.int32); new = np.zeros(N, np.bool_)
    for w in range(len(start)):
        a, b = start[w], start[w] + n[w]; low = 0.
        for k in range(a, b):
            m = 1e9
            for t in range(nt):
                if not free[k, 0, t]:
                    continue
                c, f = low + 40., -1
                if k > a:
                    for t1 in range(max(0, t - jump), min(nt, t + jump + 1)):
                        if best[k - 1, t1] > 1e8 or best[k - 1, t1] + .3 * (t - t1) ** 2 >= c:
                            continue
                        good = True
                        for u in range(1, sub):
                            x = t1 + (t - t1) * u / sub; i = int(x)
                            if not free[k - 1, u, i] or not free[k - 1, u, min(i + 1, nt - 1) if x > i else i]:
                                good = False; break
                        if good:
                            c, f = best[k - 1, t1] + .3 * (t - t1) ** 2, t1
                best[k, t] = c + cost[k, t]; frm[k, t] = f; m = min(m, best[k, t])
            low = m if m < 1e8 else low
        k = b - 1
        while k >= a:
            t = int(np.argmin(best[k]))
            if best[k, t] > 1e8:
                k -= 1; continue
            while True:
                col[k] = t; f = frm[k, t]
                if f < 0:
                    new[k] = True; k -= 1; break
                t = f; k -= 1
    return col, new


@numba.njit(cache=True)
def _wide(free, col, new, last, nt, sub):
    """Free columns below and above the way at every point, valid for both pieces beside it."""
    N = len(col); lo, hi = np.full(N, 99, np.int32), np.full(N, 99, np.int32)
    for k in range(N):
        if col[k] < 0:
            continue
        end = last[k] or col[k + 1] < 0 or new[k + 1]
        for u in range(1 if end else sub):
            x = col[k] + (0 if end else (col[k + 1] - col[k]) * u / sub); i = int(x); j = min(i + 1, nt - 1) if x > i else i; a = 0
            while i - a - 1 >= 0 and free[k, u, i - a - 1]: a += 1
            b = 0
            while j + b + 1 < nt and free[k, u, j + b + 1]: b += 1
            lo[k], hi[k] = min(lo[k], a), min(hi[k], b)
            if not end:
                lo[k + 1], hi[k + 1] = min(lo[k + 1], a), min(hi[k + 1], b)
    return lo, hi


def across(q):
    """Unit vectors to the right of the way at every point, halfway between the pieces beside it."""
    d = np.diff(q[:, [0, 2]], axis=0); d /= np.maximum(np.hypot(*d.T), 1e-9)[:, None]; m = np.vstack([d[:1], d[:-1] + d[1:], d[-1:]]); m /= np.maximum(np.hypot(*m.T), 1e-9)[:, None]; return np.stack([-m[:, 1], m[:, 0]], 1)


def lines(W, P, n, zone):
    t = np.arange(-SIDE, SIDE + .01, STEP); nt = len(t); keep = np.repeat([k for k in range(len(n))], n); near = shapely.contains_xy(zone, P[:, 0], P[:, 2]); Q, N = [], []; at = np.r_[0, np.cumsum(n)]
    for w in range(len(n)):                                                      # what lies near the drive, whole points in a row
        k = np.nonzero(near[at[w]:at[w + 1]])[0]
        for r in np.split(k, np.nonzero(np.diff(k) > 1)[0] + 1):
            if len(r) >= MIN:
                Q.append(P[at[w]:at[w + 1]][r]); N.append(len(r))
    X = np.concatenate([across(q) for q in Q]); Q = np.concatenate(Q).astype(float); N = np.array(N); at = np.r_[0, np.cumsum(N)[:-1]]; last = np.zeros(len(Q), bool); last[at + N - 1] = True; free = np.zeros((len(Q), SUB, nt), bool); hgt = np.full((len(Q), SUB, nt), np.nan, np.float32); wide = np.zeros((len(Q), nt), np.float32)
    nxt = np.where(last, np.arange(len(Q)), np.minimum(np.arange(len(Q)) + 1, len(Q) - 1)); u = np.arange(SUB) / SUB
    for a in range(0, len(Q), 6000):
        s = slice(a, a + 6000); A = Q[s][:, [0, 2]][:, None] + X[s][:, None] * t[None, :, None]; B = Q[nxt[s]][:, [0, 2]][:, None] + X[nxt[s]][:, None] * t[None, :, None]
        xz = A[:, None] * (1 - u[None, :, None, None]) + B[:, None] * u[None, :, None, None]; y = Q[s][:, 1][:, None] * (1 - u) + Q[nxt[s]][:, 1][:, None] * u; p = np.concatenate([xz[..., :1], np.broadcast_to(y[..., None, None], (*xz.shape[:3], 1)), xz[..., 1:]], -1).reshape(-1, 3); g, m = W.ground(p); ok = WALK[m] & ~np.isnan(g); d = np.zeros(len(p))
        d[ok] = W.clear(np.c_[p[ok, 0], g[ok], p[ok, 2]]); go = B - A; dir_ = (Q[nxt[s]] - Q[s])[:, [0, 2]]; fold = (go * dir_[:, None]).sum(-1) < .35 * (dir_ ** 2).sum(-1)[:, None]      # inside of a tight corner: the lines would run backwards
        f = (ok & (d >= ROOM)).reshape(-1, SUB, nt); f[:, 1:] &= ~(fold & ~last[s][:, None])[:, None]; free[s] = f; hgt[s] = g.reshape(-1, SUB, nt); wide[s] = d.reshape(-1, SUB, nt)[:, 0]
    # a step in the ground is no way: neighbours across must be level with each other
    h = np.where(free, hgt, np.nan); step = np.abs(np.diff(h, axis=2)) > .035; free[:, :, 1:] &= ~step; free[:, :, :-1] &= ~step; along = np.abs(np.diff(h, axis=1)) > .07; free[:, 1:] &= ~along; free[:, :-1] &= ~along
    cost = .5 * np.abs(t)[None] + 3. * np.maximum(.75 - wide, 0) ** 2 * 4; col, new = _way(free, cost, at, N, nt, SUB, 5); lo, hi = _wide(free, col, new, last, nt, SUB)
    out, i = [], 0
    while i < len(Q):
        if col[i] < 0:
            i += 1; continue
        j = i + 1
        while j < len(Q) and col[j] >= 0 and not new[j] and not last[j - 1]:
            j += 1
        if j - i >= MIN:
            c = t[col[i:j]]; q = Q[i:j].copy(); q[:, [0, 2]] += X[i:j] * c[:, None]; q[:, 1] = hgt[np.arange(i, j), 0, col[i:j]]; out.append([q, X[i:j].copy(), np.minimum(np.stack([lo[i:j], hi[i:j]], 1) * STEP, 1.3)])
        i = j
    return out


def level(W, L):
    """Splits the lines where the ground between two points, anywhere in the strip, is not where the feet will be; narrows it first."""
    out = []; u = np.linspace(0, 1, 9)[1:-1]
    q = np.concatenate([l[0] for l in L]); x = np.concatenate([l[1] for l in L]); w = np.concatenate([l[2] for l in L]); n = np.array([len(l[0]) for l in L]); last = np.zeros(len(q), bool); last[np.cumsum(n) - 1] = True; k = np.nonzero(~last)[0]; bad = np.zeros(len(q), bool)
    for share in (1., .5, 0.):
        S = np.linspace(-1, 1, 15) if share else np.zeros(1); worst = np.zeros(len(k))
        for s in S:
            a = [q[i][:, [0, 2]] + x[i] * np.where(s < 0, s * w[i, 0], s * w[i, 1])[:, None] for i in (k, k + 1)]
            for v in u:
                p = a[0] * (1 - v) + a[1] * v; y = q[k, 1] * (1 - v) + q[k + 1, 1] * v; g, _ = W.ground(np.c_[p[:, 0], y, p[:, 1]]); d = W.clear(np.c_[p[:, 0], np.where(np.isnan(g), y, g), p[:, 1]]); e = np.abs(g - y); worst = np.maximum(worst, np.where(np.isnan(e) | (d < ROOM - .02), 9, e))
        b = worst > .045
        if share == 0:
            bad[k[b]] = True
        else:
            for i in (k[b], k[b] + 1):
                w[i] *= .5 if share == 1. else 0.
    at = 0
    for m in n:
        cut = np.r_[0, np.nonzero(bad[at:at + m - 1])[0] + 1, m]
        for a, b in zip(cut[:-1], cut[1:]):
            if b - a >= MIN:
                out.append([q[at + a:at + b], x[at + a:at + b], w[at + a:at + b]])
        at += m
    return out


def links(W, L):
    """At both ends of every line the best line to go on with: [line, point, direction]."""
    for l in L:                                                                 # people close up towards an end, so that the step is free for all of them
        l[2][[0, -1]] = np.minimum(l[2][[0, -1]], .45)
    n = np.array([len(l[0]) for l in L]); at = np.r_[0, np.cumsum(n)[:-1]]; q = np.concatenate([l[0] for l in L]); x = np.concatenate([l[1] for l in L]); w = np.concatenate([l[2] for l in L]); who = np.repeat(np.arange(len(n)), n); tree = cKDTree(q[:, [0, 2]]); out = np.full((len(L), 2, 3), -1, np.int32); cand = []
    for i in range(len(L)):
        for e in (0, 1):
            k = at[i] + (n[i] - 1 if e else 0); o = k + (-1 if e else 1); d = (q[k] - q[o])[[0, 2]]; d /= max(np.hypot(*d), 1e-9)
            for j in tree.query_ball_point(q[k][[0, 2]], 6.5):
                if who[j] == i or abs(q[j, 1] - q[k, 1]) > .5:
                    continue
                g = (q[j] - q[k])[[0, 2]]; D = np.hypot(*g); s = j - at[who[j]]
                if D > .05 and D < .8 and g @ d < 0 or D >= .8 and g @ d < .25 * D:
                    continue
                for r in (1, -1):
                    if (n[who[j]] - 1 - s if r > 0 else s) < 3:
                        continue
                    f = (q[j + r] - q[j])[[0, 2]]; f /= max(np.hypot(*f), 1e-9); c = f @ d
                    if c < -.3 or D >= .8 and f @ g < .2 * D:
                        continue
                    cand.append((i, e, j, r, D + 1.5 * (1 - c) - .02 * min(n[who[j]] - 1 - s if r > 0 else s, 20)))
    if not cand:
        return out
    C = np.array(cand); i, e, j, r = C[:, :4].astype(int).T; k = at[i] + np.where(e == 1, n[i] - 1, 0); turn = np.where(e == 1, 1, -1) * r; good = np.ones(len(C), bool); u = np.linspace(0, 1, 28)      # turn: right stays right, or the line runs the other way
    for s in np.linspace(-1, 1, 11):
        side = np.where(s < 0, s * w[k, 0], s * w[k, 1]); far = np.clip(side * turn, -w[j, 0], w[j, 1]); a = q[k][:, [0, 2]] + x[k] * side[:, None]; b = q[j][:, [0, 2]] + x[j] * far[:, None]
        for v in u:
            p = a * (1 - v) + b * v; y = q[k, 1] * (1 - v) + q[j, 1] * v; g, m = W.ground(np.c_[p[:, 0], y, p[:, 1]], .3, .3); good &= ~np.isnan(g) & (np.abs(g - y) < .06) & (W.clear(np.c_[p[:, 0], np.where(np.isnan(g), y, g), p[:, 1]]) >= ROOM + .02)
    for c in np.nonzero(good)[0][np.argsort(-C[good, 4])]:                      # the best comes last and stays
        out[i[c], e[c]] = [who[j[c]], j[c] - at[who[j[c]]], r[c]]
    return out


def stand(W, p, yaw, reach=1.3):
    """The nearest place to each spot with room for a body, and the room there: (places, metres)."""
    f = np.stack([-np.sin(yaw), -np.cos(yaw)], 1); r = np.stack([-f[:, 1], f[:, 0]], 1); best = np.full(len(p), -1e9); at = p.copy(); room = np.zeros(len(p))
    O = [(o, s) for o in np.arange(-.2, reach + .01, .15) for s in (0, .3, -.3, .6, -.6, 1., -1., 1.4, -1.4)]
    for c in range(0, len(O), 11):
        q = np.concatenate([p + np.insert(f * o + r * s, 1, 0, axis=1) for o, s in O[c:c + 11]]); g, d = _open(W, q); q[:, 1] = np.where(np.isnan(g), q[:, 1], g)
        for i, (o, s) in enumerate(O[c:c + 11]):
            w = slice(i * len(p), (i + 1) * len(p)); v = np.minimum(d[w], 1.4) * 1.6 - abs(s) * .25 - max(o, 0) * .35 - (d[w] < ROOM + .02) * 100; k = v > best; best[k], at[k], room[k] = v[k], q[w][k], d[w][k]
    return at, np.maximum(room - ROOM, 0) * (best > -50)


def _open(W, q):
    """Ground under q and the free radius round it for a body and for level feet, at most 1.45."""
    g, m = W.ground(q); ok = WALK[m] & ~np.isnan(g); d = np.zeros(len(q)); d[ok] = W.clear(np.c_[q[ok, 0], g[ok], q[ok, 2]])
    t = np.arange(12) * math.tau / 12; k = np.nonzero(ok & (d > .25))[0]; R = np.array([.25, .6, .95, 1.3])      # the ground of all circles in one call: many small ones wait for each other on a busy machine
    if len(k):
        x = q[k, 0][:, None, None] + R[:, None] * np.cos(t); z = q[k, 2][:, None, None] + R[:, None] * np.sin(t); h, _ = W.ground(np.stack([x.ravel(), np.broadcast_to(g[k][:, None, None], x.shape).ravel(), z.ravel()], 1)); bad = (~(np.abs(h.reshape(x.shape) - g[k][:, None, None]) <= .05)).any(2); first = np.where(bad.any(1), R[bad.argmax(1)], 9.); d[k] = np.minimum(d[k], first)
    return np.where(ok, g, np.nan), d


def feet(W, places):
    """Blocks of 16 m round places [(x, z), reach]: cells of 0.25 m with the height of the ground where a body can stand; 255: free, but on a kerb or in the gutter."""
    c = np.unique(np.concatenate([np.floor((at + [i, j]) / 16).astype(int) for at, reach in places for i in (-reach, 0, reach) for j in (-reach, 0, reach)]), axis=0); u = (np.arange(64) + .5) / 4; X, Z = np.meshgrid(u, u, indexing="ij"); key, base, out = [], [], []; tree = cKDTree(W.line[:, [0, 2]])
    for a, b in c:
        x, z = a * 16 + X.ravel(), b * 16 + Z.ravel(); y0 = W.line[tree.query([a * 16 + 8, b * 16 + 8])[1], 1]; p = np.c_[x, np.full(len(x), y0 + .1), z]; g, m = W.ground(p, 1.6, 1.8); ok = ~np.isnan(g)
        if not ok.any():
            continue
        d = np.zeros(len(p)); d[ok] = W.clear(np.c_[x[ok], g[ok], z[ok]]); G = g.reshape(64, 64); flat = np.ones((64, 64), bool)
        with np.errstate(invalid="ignore"):
            for ax in (0, 1):
                s = ~(np.abs(np.diff(G, axis=ax)) < .05); lo, hi = [slice(None)] * 2, [slice(None)] * 2; lo[ax], hi[ax] = slice(None, -1), slice(1, None); flat[tuple(lo)] &= ~s; flat[tuple(hi)] &= ~s
        lo = float(np.nanmin(g[ok])); v = np.where(ok & (d >= .42), np.where(flat.ravel() & (m != 4) & (g < lo + 5), np.round((np.nan_to_num(g) - lo) / .02) + 1, 255), 0); key.append((a, b)); base.append(lo); out.append(v.astype(np.uint8))
    return np.array(key, np.int32).reshape(-1, 2), np.array(base, np.float32), np.concatenate(out) if out else np.zeros(0, np.uint8)


def corners(slug, zone):
    """Ends of the roads near the drive, where people cross."""
    p = os.path.join(walls.CACHE, "director", slug + ".p9g")
    if not os.path.exists(p):
        return np.zeros((0, 2))
    b = open(p, "rb").read(); n = struct.unpack("<I", b[8:12])[0]; L = {q[0]: q for q in json.loads(b[12:12 + n])["layout"]}; o = 12 + n; arr = lambda k: np.frombuffer(b, "<f4" if L[k][1] == "f" else "<i4", L[k][2], o + L[k][3])      # noqa: E731
    e = arr("lane_p0") + arr("lane_pn") - 1; q = np.concatenate([np.stack([arr("px")[e], arr("pz")[e]], 1), np.stack([arr("xing_x"), arr("xing_z")], 1)]); return q[shapely.contains_xy(zone, q[:, 0], q[:, 1])].astype(float)


def fit(slug, A, W=None, say=print):
    """A: the arrays of cast.p9ca as places.py plans them -> the same, free of walls."""
    numba.set_num_threads(int(np.clip(numba.get_num_threads() - os.getloadavg()[0], 1, numba.get_num_threads())))      # threads that wait for a busy core cost more than they bring
    t0 = time.time(); A = {k: np.array(v) for k, v in A.items()}; v3 = lambda k: A[k].reshape(-1, 3).astype(float); bays = np.c_[v3("bay_p"), A["bay_yaw"]]      # noqa: E731
    W = W or walls.city(slug, bays=bays, say=say); zone = W.way.simplify(3).buffer(OUT); shapely.prepare(zone); near = lambda p: shapely.contains_xy(zone, p[:, 0], p[:, 2]); say("ways: the city after %d s" % (time.time() - t0))      # noqa: E731
    L = lines(W, v3("walk_p"), A["walk_n"].astype(int), zone); say("ways: %d lines after %d s" % (len(L), time.time() - t0)); L = level(W, L); K = links(W, L); L = [l for l, k in zip(L, K) if len(l[0]) >= 9 or (k[:, 0] >= 0).any()]; K = links(W, L); q = np.concatenate([l[0] for l in L]); was = near(v3("walk_p")).sum()
    A["walk_n"] = np.array([len(l[0]) for l in L], np.int32); A["walk_p"] = q.astype(np.float32); A["walk_d"] = np.concatenate([l[1] for l in L]).astype(np.float32); w = np.concatenate([l[2] for l in L]); A["walk_w"] = np.floor(w * 100 + .01).astype(np.uint8); A["link"] = K.astype(np.int32)
    say("ways: %.0f km of lines near the drive, %.0f km are free, %d of %d ends go on, middle width %.2f m; %d s" % (was * .002, len(q) * .002, (K[:, :, 0] >= 0).sum(), 2 * len(K), np.median(w.sum(1)), time.time() - t0))
    p, a = v3("spot_p"), A["spot_a"].reshape(-1, 3); k = near(p); n = k.sum(); p, a = p[k], a[k]; q, r = stand(W, p, a[:, 0]); k = r > .02; q, r, a = q[k], r[k], a[k]
    k = np.zeros(len(q), bool); tree = cKDTree(q[:, [0, 2]])                    # several may have been moved to the same free place: the one that is used most often (smallest number) stays
    for i in np.argsort(a[:, 2]):
        k[i] = not any(k[j] for j in tree.query_ball_point(q[i][[0, 2]], 1.7))
    q, r, a = q[k], r[k], a[k]
    A["spot_p"], A["spot_a"], A["spot_free"] = q.astype(np.float32), a.astype(np.float32), np.floor(r * 100).astype(np.uint8); A["spot_wide"] = _front(W, q, a).astype(np.int32); say("ways: %d of %d standing places, room for four at %d, for a show at %d" % (len(q), n, (r > .78).sum(), (A["spot_wide"] >= 250).sum()))
    p, y = v3("seat_p"), A["seat_yaw"].astype(float); g, m = W.ground(p); d = np.minimum.reduce([W.clear(np.c_[p[:, 0] + np.cos(y) * s, np.where(np.isnan(g), 0, g), p[:, 2] - np.sin(y) * s], skip=2) for s in (-.38, 0, .38)]); k = near(p) & ~np.isnan(g) & (d >= .27); say("ways: %d of %d benches near the drive" % (k.sum(), near(p).sum())); p[:, 1] = np.where(np.isnan(g), p[:, 1], g); A["seat_p"], A["seat_yaw"] = p[k].astype(np.float32), A["seat_yaw"][k]
    p, a = v3("stage_p"), A["stage_a"].reshape(-1, 4).copy(); q, a, k = _stage(W, p, a); say("ways: %d of %d stages" % (k.sum(), len(p))); A["stage_p"], A["stage_a"] = q[k].astype(np.float32), a[k].astype(np.float32)
    c = corners(slug, W.way.simplify(3).buffer(45)); b = bays[shapely.contains_xy(W.way.simplify(3).buffer(15), bays[:, 0], bays[:, 2])][:, [0, 2]]; A["foot_key"], A["foot_y"], A["foot"] = feet(W, [(c, 5.), (b, 3.)]); say("ways: %d blocks of footing, %.1f MB; %d s" % (len(A["foot_y"]), len(A["foot"]) / 1e6, time.time() - t0))
    return {k: v.reshape(-1) for k, v in A.items()}


def _front(W, q, a):
    """Free length of pavement to either side of a spot, 2 m deep, for a show before a wall; cm. Only where street.gd asks (shops)."""
    out = np.zeros(len(q)); on = np.nonzero((a[:, 1] > 0) & (a[:, 2] < .25))[0]
    if not len(on):
        return out
    f = np.stack([-np.sin(a[on, 0]), -np.cos(a[on, 0])], 1); r = np.stack([-f[:, 1], f[:, 0]], 1); wide = np.full(len(on), 4.2)
    for s in np.arange(0, 4.21, .3):
        for g_ in (1, -1):
            for o in np.arange(0, 2.01, .33):
                p = q[on].copy(); p[:, [0, 2]] += f * o + r * s * g_; g, m = W.ground(p, .3, .3); bad = np.isnan(g) | ~WALK[m] | (np.abs(g - q[on, 1]) > .06) | (W.clear(np.c_[p[:, 0], np.where(np.isnan(g), 0, g), p[:, 2]]) < .28); wide = np.where(bad, np.minimum(wide, s - .3), wide)
    out[on] = np.maximum(wide, 0) * 100; return out


def _stage(W, p, a):
    keep = np.ones(len(p), bool); g, _ = W.ground(p, .6, .8); keep &= ~np.isnan(g); p[:, 1] = np.where(np.isnan(g), p[:, 1], g)
    for i in np.nonzero(keep)[0]:
        if a[i, 0] == 3:
            b = a[i, 2]; f, r = np.array([-math.sin(b), -math.cos(b)]), np.array([math.cos(b), -math.sin(b)]); q = np.array([np.r_[p[i, 0], p[i, 2]] + r * x - f * z for x, z in ((0, 0), (1.42, -7.15), (1.55, -2.6), (0, -7.5))]); h, _ = W.ground(np.c_[q[:, 0], np.full(4, p[i, 1]), q[:, 1]]); d = W.clear(np.c_[q[:, 0], np.where(np.isnan(h), 0, h), q[:, 1]]); keep[i] = not np.isnan(h).any() and (np.abs(h - p[i, 1]) < .25).all() and d.min() > .3; continue
        good = 0.; R = np.arange(0, a[i, 1] + .01, .3); r = np.concatenate([np.full(max(1, int(x * 20)), x) for x in R]); t = np.concatenate([np.linspace(0, math.tau, max(1, int(x * 20)), endpoint=False) for x in R])
        q = np.c_[p[i, 0] + r * np.cos(t), np.full(len(t), p[i, 1]), p[i, 2] + r * np.sin(t)]; h, _ = W.ground(q, .4, .4); bad = ~(np.abs(h - p[i, 1]) <= .06) | (W.clear(np.c_[q[:, 0], np.nan_to_num(h), q[:, 2]]) < .28); good = max(r[bad].min() - .3 if bad.any() else R[-1], 0)
        a[i, 1] = min(a[i, 1], good + .3); keep[i] = a[i, 1] >= 3
    return p, a, keep


def main():
    slug = sys.argv[1]; f = sys.argv[2] if len(sys.argv) > 2 else os.path.join(walls.CACHE, "worlds", slug, "cast.p9ca"); g = sys.argv[3] if len(sys.argv) > 3 else f; meta, A = store.load(f)
    if meta.get("free"):
        print("ways:", f, "is already free; run places.py for a new one"); return
    A = fit(slug, A); meta.update(free=1, walks=len(A["walk_n"]), metres=int(len(A["walk_p"]) / 3 * 2)); store.save(g, meta, A); print("ways: %s, %.1f MB" % (g, os.path.getsize(g) / 1e6))


if __name__ == "__main__":
    main()
