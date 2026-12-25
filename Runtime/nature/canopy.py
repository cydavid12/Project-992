"""Broad-leaved street trees of Miami: live oak, gumbo limbo, banyan (strangler fig), sea grape as a tree, flamboyant; and the paving their roots lift.  Used by plants.py; alone: python3 Runtime/nature/canopy.py  prints size, triangles and gaps of every kind.
A crown here is not a leader with side branches: a short trunk forks into a few heavy limbs, and the branches grow toward free light (space colonisation, Runions 2007) inside separate clumps of the crown. The sky shows between the clumps, and every leaf hangs on wood that leads to the trunk.
Thickness follows the pipe rule (a limb is as thick as the twigs it feeds). All levels share one skeleton, only thin wood and leaf cards are left out farther away, so a change of level moves nothing."""
import functools, os, sys, zlib
import numpy as np
from scipy.spatial import cKDTree
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "World"))
import vegetation_mesh as vm
from vegetation_mesh import Mesh, Z, TAU, unit, tubes
lerp = lambda a, b, t: a + (b - a) * t
# H height, W crown width, fork: height of the first fork, r: trunk radius, limbs, clump: radius of one clump, gap: how far clumps stand apart (1 = touching), flat: height of a clump / width, top: share of the crown's height that is dome above the widest place, under: how low the outer clumps hang (share of H), leader: 0 = open fork
# cards: atlas, per metre of twig, size, flat, droop. roots: count, reach m, thickness m
S = {
    "liveoak": dict(H=9.2, W=11.5, fork=2.5, r=.31, limbs=5, wig=.24, bark="oak", clump=1.35, gap=.98, flat=.66, under=.40, lay=2.6, cards=("liveoak", 3.4, 1.28, 0, .1), roots=(7, 2.3, .085), flare=.40, gnarl=.05),
    "gumbo_limbo": dict(H=9.6, W=9.0, fork=1.9, r=.27, limbs=4, wig=.34, bark="gumbo", clump=1.25, gap=1.16, flat=.72, under=.44, lay=2.2, cards=("gumbo", 1.9, 1.15, .15, .25), roots=(5, 1.3, .06), flare=.45, gnarl=.03),
    "banyan": dict(H=11.5, W=16.5, fork=2.7, r=.72, limbs=8, wig=.20, bark="fig", clump=1.75, gap=.96, flat=.62, under=.36, lay=2.9, cards=("banyan", 1.9, 1.22, 0, .15), roots=(10, 3.8, .13), flare=.75, gnarl=.20, pillars=13),
    "seagrape_tree": dict(H=5.6, W=6.4, fork=.9, r=.11, limbs=4, stems=3, wig=.30, bark="smooth", clump=1.0, gap=.98, flat=.75, under=.28, lay=1.9, cards=("seagrape", 4.6, .82, 0, .1), roots=(4, .9, .04), flare=.3, gnarl=.06),
    "flamboyant": dict(H=7.4, W=11.5, fork=2.0, r=.25, limbs=5, wig=.22, bark="fig", clump=1.3, gap=1.10, flat=.46, under=.60, lay=1.5, cards=("flamboyant", 2.0, 1.15, .72, .1), roots=(7, 1.9, .075), flare=.6, gnarl=.04),
}
AGE = [dict(), dict(H=.93, W=1.12), dict(H=.66, W=.58, r=.42, roots=0), dict(H=1.06, W=1.04, r=1.22, thin=.62, dead=.18, roots=1.25)]          # 0 and 1 full grown, 2 young, 3 old with a thin crown and dead wood

def crown(s, g):
    """Middles and radii of the clumps: two shells of a dome, jittered, a few missing."""
    H, R, c = s["H"], s["W"] / 2, s["clump"]; lo = s["under"] * H; out = []
    for shell in (1., .56):
        r_, h = R * .90 * shell - c * .55, (H - lo) * (1 if shell == 1 else .60) - c * s["flat"]; n = max(3, int(round(TAU * r_ * (r_ + h) / 2 / (2 * c * s["gap"] * (1 if shell == 1 else 1.2)) ** 2 * 1.18))); u = (np.arange(n) + .5) / n; a = np.arange(n) * vm.GOLDEN + g.uniform(0, TAU); rr = np.sqrt(1 - u ** (2. if s["lay"] > 2 else 1.5)); z = u          # a spiral over the dome: no rings, no rows
        out += np.stack([rr * r_ * np.cos(a), rr * r_ * np.sin(a), lo + c * s["flat"] * .6 + h * z, 0 * a + c], 1).tolist()
    p = np.array(out); p[:, :3] += g.normal(0, .26, (len(p), 3)) * p[:, 3:] * [1, 1, .8]; p[:, 3] *= g.uniform(.72, 1.22, len(p)); lop = 1 + .13 * np.cos(np.arctan2(p[:, 1], p[:, 0]) - g.uniform(0, TAU)) + .08 * np.cos(2 * np.arctan2(p[:, 1], p[:, 0]) + g.uniform(0, TAU)); p[:, :2] *= lop[:, None]          # wind and light make no perfect dome
    return p[g.random(len(p)) > .09]

def limb(g, a, b, n, wig, up):
    """A sinuous limb from a to b: leaves the trunk steeply, then lies down, as oaks and figs do."""
    t = np.linspace(0, 1, n)[:, None]; L = np.linalg.norm(b - a); m = a + (b - a) * [.42, .42, 0] + Z * ((b - a)[2] * .5 + up * L); p = (1 - t) ** 2 * a + 2 * t * (1 - t) * m + t * t * b; w = np.zeros((n, 3))
    for k in (1, 2, 3): w += g.normal(0, 1, 3) / k * np.sin(np.pi * k * t + g.uniform(-.6, .6)) * np.sin(np.pi * t) ** .5
    return p + w * wig * L * .115

@functools.lru_cache(4)
def skeleton(name, var):
    """-> pos, parent, radius, sway, phase of the nodes; parents always come before their children."""
    s = dict(S[name]); a = AGE[var]; s["H"] *= a.get("H", 1); s["W"] *= a.get("W", 1); s["r"] *= a.get("r", 1); young = var == 2; s["fork"] *= .82 if young else 1; s["clump"] *= .72 if young else 1
    g = np.random.default_rng([zlib.crc32(name.encode()) % 9973, var, 3]); C = crown(s, g); P, par, ph, main = [], [], [], []
    def add(p, q, f, m): P.append(np.asarray(p, float)); par.append(q); ph.append(f); main.append(m); return len(P) - 1
    n = s.get("stems", 1); tips = []
    for k in range(n):
        az = TAU * k / n + g.uniform(-.5, .5); base = np.array([np.cos(az), np.sin(az), 0]) * (s["r"] * 1.35 if n > 1 else 0); top = base * (3.2 if n > 1 else 0) + np.r_[g.normal(0, .16, 2) * s["fork"] / 2.5, s["fork"] * g.uniform(.9, 1.1)]; T = limb(g, base - [0, 0, .25], top, 9, s["wig"] * .8, .06); q = -1 if k == 0 else 0
        for i, p in enumerate(T): q = add(p, q, 0., 1.)
        tips.append(q)
    # heavy limbs go to the middle of a sector of clumps, one or two of them up into the dome
    ang = np.arctan2(C[:, 1], C[:, 0]); m = max(2, s["limbs"] - 2 * young); a0 = g.uniform(0, TAU); ends = []
    for k in range(m):
        c = a0 + TAU * (k + g.uniform(-.25, .25)) / m; d = np.abs((ang - c + np.pi) % TAU - np.pi) < np.pi / m; q = C[d] if d.any() else C; e = q[:, :3].mean(0) * [1.12, 1.12, 1] ; ends.append((e - [0, 0, s["clump"] * .55], c))
    ends.append((C[:, :3].mean(0) * [.4, .4, 1] + [0, 0, .20 * (s["H"] - s["fork"])], a0 + 1.)); used = []
    for k, (e, c) in enumerate(ends):
        root = min(tips, key=lambda t: np.linalg.norm(P[t][:2] - e[:2])); q = root
        for _ in range(int(g.integers(0, 3))): q = par[q] if n == 1 else q          # limbs leave the trunk at different heights
        L = limb(g, P[q], e, max(6, int(np.linalg.norm(e - P[q]) / .32)), s["wig"], .16); f = float(g.random())
        for p in L[1:]: q = add(p, q, f, 1.)
        used.append(q)
    # every clump gets a branch of its own from the nearest wood that already leads its way: short roads and few crossings
    way = np.zeros(len(P)); D = [Z] * len(P)
    for q in range(1, len(P)): way[q] = way[par[q]] + np.linalg.norm(P[q] - P[par[q]]); D[q] = unit(P[q] - P[par[q]])
    way = list(way); wood = [q for q in range(len(P)) if q >= 9 * n]
    for c in C[np.argsort(np.linalg.norm(C[:, :3] - [0, 0, s["fork"]], axis=1) + g.normal(0, .5, len(C)))]:
        e = c[:3] - [0, 0, c[3] * s["flat"] * .35]; X = np.array([P[q] for q in wood]); v = e - X; d = np.linalg.norm(v, axis=1); turn = 1 - (v / np.maximum(d, .01)[:, None] * np.array([D[q] for q in wood])).sum(1)
        if d.min() < .5: continue
        q = wood[int(np.argmin(d + .30 * np.array([way[k] for k in wood]) + .9 * turn * np.minimum(d, 2) + 3 * (v[:, 2] < -.6)))]; a0_, L_ = P[q], np.linalg.norm(e - P[q]); k = max(4, int(L_ / .28)); t = np.linspace(0, 1, k)[:, None]; mid = a0_ + D[q] * L_ * .42 + Z * L_ * .06; B = (1 - t) ** 2 * a0_ + 2 * t * (1 - t) * mid + t * t * e
        for h in (1, 2): B = B + g.normal(0, 1, 3) / h * np.sin(np.pi * h * t) * s["wig"] * L_ * .13
        f = ph[q]          # one phase along a limb: joints never tear in the wind
        for p in B[1:]: o = q; q = add(p, q, f, 1.); way.append(way[o] + np.linalg.norm(p - P[o])); D.append(unit(p - P[o])); wood.append(q)
    # free light in the clumps
    per = 46; u = unit(g.normal(0, 1, (len(C) * per, 3))) * g.random((len(C) * per, 1)) ** (1 / 2.2); i = np.repeat(np.arange(len(C)), per); A = C[i, :3] + u * C[i, 3:] * [1, 1, s["flat"]]; A = A[A[:, 2] > s["under"] * s["H"] * .9]; step, reach, kill = .24, 3.4, .42
    for it in range(110):
        X = np.array(P); ok = np.arange(len(X)) >= 5 * n; d, j = cKDTree(X[ok]).query(A, distance_upper_bound=reach); hit = np.isfinite(d); live = np.nonzero(ok)[0]
        if not hit.any(): break
        A = A[~hit | (d > kill)]; j, hit2 = j[(~hit | (d > kill))], hit[(~hit | (d > kill))]
        if not hit2.any(): break
        k = live[j[hit2]]; v = unit(A[hit2] - X[k]); S_ = np.zeros((len(X), 3)); np.add.at(S_, k, v); cnt = np.bincount(k, minlength=len(X)); grow = np.nonzero(cnt)[0]; new = 0
        for q in grow:
            w = unit(S_[q] / cnt[q] + g.normal(0, .16, 3) + .06 * Z); p = X[q] + w * step
            if np.min(np.linalg.norm(X - p, axis=1)) > step * .45: add(p, int(q), ph[q], 0.); new += 1
        if not new: break
    P, par, ph = np.array(P), np.array(par), np.array(ph); N = len(P); kids = np.bincount(par[1:], minlength=N) if N > 1 else np.zeros(1); tip = np.where(kids == 0, 1., 0.); up = np.zeros(N); L = np.zeros(N)
    for q in range(N - 1, 0, -1): up[q] += tip[q] + .035; up[par[q]] += up[q]
    lead = {}
    for q in range(N - 1, 0, -1):
        if par[q] not in lead or up[q] > up[lead[par[q]]]: lead[par[q]] = q
    best = lambda q: lead[par[q]] == q; ex = np.log(s["r"] / .0065) / np.log(max(up[0] / n, 2)); rad = np.maximum(.0065 * np.maximum(up, 1) ** ex, .0055); rad[0] = rad[1] if n == 1 else s["r"]
    for k in range(n):          # below the fork the trunk runs over into its limbs without a shoulder
        t = np.arange(9) + 9 * k; o = np.nonzero(np.isin(par, t) & (np.arange(N) >= 9 * n))[0]; big = rad[o].max() if len(o) else rad[t[-1]]; rad[t] = np.minimum(rad[t], lerp(rad[t[0]], max(big * 1.45, rad[t[0]] * .62), np.linspace(0, 1, 9) ** 2.2))
        for j in o: rad[j] = max(rad[j], .34 * rad[t[-1]])
    for q in range(9 * n, N): rad[q] = max(rad[q], rad[par[q]] * .80 if rad[par[q]] > .05 and best(q) else 0)
    for q in range(1, N): L[q] = L[par[q]] + np.linalg.norm(P[q] - P[par[q]]) * float(np.clip(1 - rad[q] / (s["r"] * .55), 0, 1))
    return s, P, par, rad, .0125 * L ** 1.45, ph, tip, C

def chains(P, par, rad, keep):
    """Cut the tree into branches: the thickest child goes on, the others begin new ones at the parent."""
    N = len(P); best = np.full(N, -1); alive = rad >= keep
    for q in range(1, N):
        b = best[par[q]]
        if alive[q] and (b < 0 or rad[q] > rad[b]): best[par[q]] = q
    out = []
    for q in range(N):
        if not alive[q] or q and best[par[q]] == q: continue
        c = [par[q]] if q else []; k = q
        while k >= 0: c.append(k); k = best[k]
        if len(c) > 1: out.append(np.array(c))
    return out

def pack(ch, P, rad, sway, ph, K):
    """Chains -> Branches with K points each, evenly along their length."""
    B = len(ch); o = [np.empty((B, K, 3)), np.empty((B, K)), np.empty((B, K))]; L = np.empty(B); f = np.empty(B)
    for b, c in enumerate(ch):
        l = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P[c], axis=0), axis=1))]; t = np.linspace(0, l[-1], K); L[b] = l[-1]; r = rad[c].copy(); r[0] = min(r[0], r[1] * 1.25) if c[0] else r[0]
        for i in range(3): o[0][b, :, i] = np.interp(t, l, P[c, i])
        o[1][b] = np.interp(t, l, r); o[2][b] = np.interp(t, l, sway[c]); f[b] = ph[c[-1]]
    return vm.Branches(o[0], o[1], o[2], f, L, np.zeros(B, int), np.zeros(B))

def roots(s, var, reach=1.):
    """Roots that run out over the ground: half sunk, forked, tapering; the same ones that lift the paving (heave)."""
    k, L, r = s["roots"]; k = int(k * reach); g = np.random.default_rng([71, var, int(s["W"] * 10)]); out = []
    for i in range(k):
        a = TAU * (i + g.uniform(-.3, .3)) / k; l = L * reach * g.uniform(.55, 1.15); q = np.linspace(0, 1, 9); turn = a + np.cumsum(g.normal(0, .16, 9)); step = l / 8; xy = np.cumsum(np.c_[np.cos(turn), np.sin(turn)] * step, 0) + np.array([np.cos(a), np.sin(a)]) * s["r"] * .75; rr = r * reach * g.uniform(.75, 1.2) * (1 - .72 * q ** 1.2)
        z = .20 * np.exp(-q * 7) * (s["r"] / .3) + rr * (.42 - .95 * q ** 1.7) + .012 * np.sin(q * 11 + i); out.append((np.c_[xy, z], rr))
        if g.random() < .7: b = int(g.integers(3, 5)); n = 9 - b; tt = turn[b] + g.choice([-1, 1]) * g.uniform(.4, .8) + np.cumsum(g.normal(0, .14, n)); p = np.cumsum(np.c_[np.cos(tt), np.sin(tt)] * step * .75, 0) + xy[b]; e = np.linspace(q[b], 1, n + 1); pt = np.vstack([out[-1][0][b], np.c_[p, rr[b] * .7 * (.4 - 1.0 * e[1:] ** 1.5)]]); f = np.linspace(0, 1, 9); out.append((np.stack([np.interp(f, np.linspace(0, 1, n + 1), pt[:, j]) for j in range(3)], 1), np.interp(f, [0, 1], [rr[b] * .72, r * .2])))
    p, w = np.array([o[0] for o in out]), np.array([o[1] for o in out]); return vm.Branches(p, w, np.zeros(w.shape), np.zeros(len(p)), np.linalg.norm(np.diff(p, axis=1), axis=2).sum(1), np.zeros(len(p), int), np.zeros(len(p)))

def tree(name, var, lod):
    import plants as pl
    shade = lod == 3; lod = min(lod, 2); s, P, par, rad, sway, ph, tip, C = skeleton(name, var); a = AGE[var]; m = Mesh(); n = s.get("stems", 1); bark = "bark." + s["bark"]; r0 = s["r"]
    for lo, hi, K, sd in ((.075, 9., (15, 9, 6), (11, 7, 4)), (.026, .075, (9, 5, 4), (6, 4, 3)), (.010, .026, (6, 4, 0), (4, 3, 0)), (0., .010, (3, 0, 0), (3, 0, 0))):          # wood by thickness: far levels drop the thin wood, never the limbs
        if not K[lod] or shade and hi < 1: continue
        c = [q for q in chains(P, par, rad, 0.) if lo <= rad[q[1]] < hi]; first = [q for q in c if q[0] < 1 or q[1] == 1]; c = [q for q in c if not (q[0] < 1 or q[1] == 1)]
        if first and lo > .05:
            t = pack(first[:1], P, rad, sway, ph, (24, 13, 7)[lod]); fl = pl.vp._flare(s["flare"], r0, var + 3, s["gnarl"]); tubes(m, t, (20, 11, 6)[lod], bark, .5, flare=fl)
            if first[1:]: tubes(m, pack(first[1:], P, rad, sway, ph, K[lod]), sd[lod], bark, .5, collar=.4)
        if c: b = pack(c, P, rad, sway, ph, K[lod]); b.rad = np.maximum(b.rad, (0, .007, .016)[lod]); tubes(m, b, sd[lod], bark, .5, collar=.45 if lod < 2 else 0)
    if lod < 2 and s["roots"] and a.get("roots", 1): tubes(m, roots(s, var, a.get("roots", 1)), (7, 4)[lod], bark, .45)
    if s.get("pillars") and var != 2: pillars(m, s, P, rad, var, lod, shade, bark)
    g = np.random.default_rng([zlib.crc32(name.encode()) % 997, var, 5]); at, per, size, flat, droop = s["cards"]; tw = [q for q in chains(P, par, rad, 0.) if rad[q[1]] < .024 and P[q[-1], 2] > s["fork"]]; b = pack(tw, P, rad, sway, ph, 4); b.length = np.maximum(b.length, .3); lv = lod + shade; per *= (1.12, 1.12, 1.35, 1.2)[lv]
    want = b.length * .88 * per * a.get("thin", 1) * pl.DENSE.get(at, 1.8) * 1.45 * (1, .62, .24, .11)[lv]; got = np.maximum(1, np.round(want)); b = b.take(np.random.default_rng(29).random(len(b)) * got < want * (1.1, 1.2, 1.25, 1.2)[lv])          # cards() gives every twig at least one card: without this a far crown would be fuller than a near one
    pl.cards(m, g, b, at, per * a.get("thin", 1), size * (.86 if var == 2 else 1), flat, droop, lod + shade, dead=a.get("dead", .03), t0=.12); return m

def pillars(m, s, P, rad, var, lod, shade, bark):
    """Banyan: aerial roots. Some reached the ground and became posts, some hang as thin strands from the limbs, many have grown together with the trunk."""
    g = np.random.default_rng([19, var]); q = np.nonzero((rad > .05) & (P[:, 2] > 2.2) & (P[:, 2] < s["H"] * .62) & (np.linalg.norm(P[:, :2], axis=1) > s["r"] * 1.1))[0]
    if not len(q): return
    near = np.exp(-np.linalg.norm(P[q, :2], axis=1) / 1.6); post = g.choice(q, min(s["pillars"], len(q)), replace=False, p=near / near.sum()); hang = g.choice(q, min(len(q), 46)) if lod < 2 else []
    for ids, solid in ((post, True), (hang, False)):
        if not len(ids): continue
        n = len(ids); K = 6 if lod < 2 else 3; t = np.linspace(0, 1, K); top = P[ids] - [0, 0, .02]; end = np.full(n, -.1) if solid else np.maximum(top[:, 2] - g.uniform(.5, 2.4, n), 2.15); k = np.empty((n, K, 3)); bend = g.normal(0, .06 if solid else .10, (n, 2)); f = np.sin(np.pi * t)[None, :, None]
        k[..., :2] = top[:, None, :2] * (1 - (.10 if solid else 0) * t[None, :, None]) + bend[:, None] * f; k[..., 2] = top[:, 2:] + (end - top[:, 2])[:, None] * t; r = (g.uniform(.025, .085, n) if solid else g.uniform(.004, .010, n))[:, None] * (1 + (.35 * (2 * t - 1) ** 2 if solid else -.5 * t))[None] * np.ones((n, 1)); sw = np.zeros((n, K)) if solid else .05 * t[None] ** 1.5 * np.ones((n, 1))
        tubes(m, vm.Branches(k, r, sw, g.random(n), top[:, 2] - end, np.zeros(n, int), np.zeros(n)), (7, 4, 3)[lod] if solid else 3, bark, .5)

def heave(name, var, lod):
    """Paving round an old tree: slabs cracked, tilted and pushed up over the roots, soil in the opening. 0 light, 1 and 3 strong, 2 only a cracked corner. Stands on the pavement, +Y away from the road (1.8 m to each side and back, .84 m to the kerb), sinks away with distance like tree_pit."""
    g = np.random.default_rng([83, var]); m = Mesh(); lift = (.045, .085, .03, .11)[var]; hole = (.62, .78, .55, .85)[var]; n = 3 if var != 2 else 2; w = .92; tops, sides_ = [], []
    ang = TAU * (np.arange(5) + g.uniform(-.3, .3, 5)) / 5; ridge = lambda x, y: sum(np.exp(-((np.cos(a) * y - np.sin(a) * x) / .30) ** 2) * (np.cos(a) * x + np.sin(a) * y > 0) for a in ang).clip(0, 1) * np.exp(-np.maximum(np.hypot(x, y) - .6, 0) / .62)
    for i in range(-n + 1, n):
        for j in range(-n + 1, n):
            cx, cy = i * w, j * w; far = np.hypot(cx, cy)
            if far > 1.95 or cy < -.5: continue          # -Y is the kerb, .95 m away: nothing hangs over the gutter
            c = np.array([[-1, -1], [1, -1], [1, 1], [-1, 1.]]) * (w / 2 - .008) + [cx, cy]; parts = [c]
            if lod < 2 and far < 1.5 and g.random() < .75: t, u = g.uniform(.3, .7, 2); k = int(g.integers(2)); c = np.roll(c, k, 0); A, B = c[0] + (c[1] - c[0]) * t, c[3] + (c[2] - c[3]) * u; e = unit(B - A)[[1, 0]] * [1, -1] * .006; parts = [np.array([c[0], A - e, B - e, c[3]]), np.array([A + e, c[1], c[2], B + e])]          # one crack through the slab
            for q in parts:
                r = np.hypot(*q.T); out = np.maximum(r, hole) / np.maximum(r, 1e-6); q = np.where((r < hole)[:, None], q * out[:, None], q); q[:, 1] = np.maximum(q[:, 1], -.84); mid = q.mean(0)
                if np.hypot(*mid) < hole * .96 or abs((np.roll(q[:, 0], -1) * q[:, 1] - q[:, 0] * np.roll(q[:, 1], -1)).sum()) < .06: continue
                h = lift * ridge(*q.T) * g.uniform(.8, 1.2); A = np.c_[q, np.ones(4)]; z = A @ np.linalg.lstsq(A, h, rcond=None)[0]; edge = np.clip((1.75 - np.hypot(*mid)) / .5, 0, 1); z = np.maximum(z * edge, 0) + .004 * edge - .02 * (1 - edge); tops.append(np.c_[q, z])
    for q in tops:
        t = float(g.uniform(.2, .8)); uv = q[:, :2] + g.uniform(0, 3, 2); m.add(q, [[0, 1, 2, 3]], uv[None], "pit.slab", t, smooth=False); lo = q * [1, 1, 0] - [0, 0, .05]; f = np.array([[k, 4 + k, 4 + (k + 1) % 4, (k + 1) % 4] for k in range(4)]); m.add(np.r_[q, lo], f, np.tile([[0, 0], [0, .1], [w, .1], [w, 0.]], (4, 1, 1)), "pit.slab", t * .5, smooth=False)
    k = (18, 12, 7)[lod]; a = np.arange(k) / k * TAU; rr = lambda f: hole * f * (1 + .05 * np.sin(3 * a + var)); v = np.r_[np.c_[np.cos(a) * rr(1.10), np.sin(a) * rr(1.10), 0 * a - .015], np.c_[np.cos(a) * rr(.6), np.sin(a) * rr(.6), 0 * a + .05 + .02 * np.sin(a * 5)], [[0, 0, .08]]]; j = np.arange(k); f = np.r_[np.c_[j, (j + 1) % k, (j + 1) % k + k, j + k], np.c_[j + k, (j + 1) % k + k, 0 * j + 2 * k, 0 * j + 2 * k]]; m.add(v, f, v[f][..., :2], "pit.soil", .5); return m
BUILD = {**{k: tree for k in S}, "root_heave": heave}

# ---- which tree stands in which street
STREET = {  # share of kinds among broad-leaved trees, by street name (first match); the rest by quarter. From photographs and general knowledge of the city, not from a count.
    "Brickell": {"liveoak": 6, "gumbo_limbo": 2, "banyan": .5}, "Biscayne": {"liveoak": 6, "gumbo_limbo": 1.5}, "Ocean Drive": {"seagrape_tree": 5, "gumbo_limbo": 1}, "Collins": {"seagrape_tree": 1.5, "gumbo_limbo": 3, "liveoak": 2}, "Washington": {"liveoak": 3, "gumbo_limbo": 2, "flamboyant": .6},
    "Northwest 2nd": {"liveoak": 6, "gumbo_limbo": 1, "flamboyant": .5}, "Alton": {"liveoak": 4, "gumbo_limbo": 2, "flamboyant": .8}, "Pine Tree": {"banyan": 3, "liveoak": 3}, "Meridian": {"liveoak": 5, "gumbo_limbo": 2, "flamboyant": 1}, "": {"liveoak": 5, "gumbo_limbo": 2.6, "flamboyant": .7, "banyan": .3}}
SPACE = {"liveoak": 9.0, "gumbo_limbo": 7.6, "banyan": 14., "seagrape_tree": 6., "flamboyant": 9.5}          # metres between trunks at which crowns of full size close to a roof
def draw(mix, u):
    k = list(mix); w = np.cumsum([mix[a] for a in k], dtype=float); return k[int(np.searchsorted(w / w[-1], min(u, .999999)))]
def street(name): return next(v for k, v in STREET.items() if k in (name or ""))
def frac(*k): return zlib.crc32("|".join(map(str, k)).encode()) / 2 ** 32
def choose(name, side, x, y, h, w, sizes, by_sea=False, soft=False):
    """Kind for a tree the scan measured (height h, crown width w). One planting: the same street side and 90 m have the same kind, one in seven was replaced later. A kind that cannot be this tall or wide is not taken."""
    block = (name, side, int(np.floor(x / 90)), int(np.floor(y / 90))); u = frac(*block) if frac(round(x, 1), round(y, 1)) > .14 else frac(round(y, 1), round(x, 1)); mix = dict(street(name))
    if h < 4.6 and w < 4: return "seagrape"
    if w > 13 and h > 8: mix["banyan"] = mix.get("banyan", 0) + 4 * (1 + soft)
    if by_sea: mix = {"seagrape_tree": 5 if h < 7.5 else 1, "gumbo_limbo": 2, "liveoak": .6}
    fit = {k: v for k, v in mix.items() if k in sizes and any(.52 < h / q[0] < 1.75 and .5 < w / q[1] / (h / q[0]) < 1.8 for q in sizes[k])}; return draw(fit or ({"liveoak": 1} if "liveoak" in sizes else {"seagrape": 1}), u)

if __name__ == "__main__":
    for k in S:
        for v in range(4):
            s, P, par, rad, *_ , C = skeleton(k, v); T = [tree(k, v, l) for l in range(4)]; p = np.concatenate(T[0].v); print(f"{k:14s}{v}  {p[:, 2].max():5.1f} high {np.ptp(p[:, 0]):5.1f} x {np.ptp(p[:, 1]):5.1f} wide, foot {rad[1]:.2f}, nodes {len(P)}, triangles", [t.tris() for t in T], flush=True)
