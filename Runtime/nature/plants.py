"""Real-time plants: python3 Runtime/nature/plants.py [species ...] -> cache/nature/mesh/<species>_<variant>_<lod>.bin (read by godot/tools/import_plants.gd).
Skeletons and palms come from World/vegetation_plants.py; here crowns become bent cards of scanned shoots (twigs.py), and every vertex gets crown occlusion.
Variants: 0 and 1 full grown, 2 young, 3 old or stressed (thin crown, dead branches or fronds, more lean). LOD 0 near, 1 middle, 2 far, 3 (palms and trees) shadow of plants farther than 26 m; impostors are baked from LOD 0. Every level keeps the leaf area seen from the side: tools/approach.gd measures it.
Vertex: position, normal (Y up), uv, uv2 = (sway metres, phase), colour = (tone, occlusion, flutter / 0.2 m, 1 = leaf that uses the soft crown normal)."""
import concurrent.futures as cf, copy, json, math, os, sys, zlib
import numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.path.insert(0, os.path.join(ROOT, "World"))
import vegetation_mesh as vm, vegetation_plants as vp
from vegetation_mesh import Mesh, Z, TAU, unit, tubes, shoot, stamp
OUT = os.path.join(ROOT, "cache", "nature", "mesh"); lerp = lambda a, b, t: a + (b - a) * t

# ---- trees and shrubs with leaf cards. H, r, levels as in World/vegetation_plants.TREES; cards: atlas, per metre of last branches, size (x the atlas' metres), flat = lies level, droop
def base(name, **k): s = copy.deepcopy(vp.TREES[name]); s.pop("needle", None); s.pop("leaf", None); s.pop("fruit", None); s.update(k); return s
L = lambda per_m, t, ang, L, **k: dict(per_m=per_m, t=t, ang=ang, L=L, **{"trop": 0.1, "wig": .1, "K": 7, **k})
S = {
    "liveoak": dict(H=8.6, r=.30, wig=.05, bark="oak", flare=.6, gnarl=.05, levels=[L(2.3, (.20, .97), (74, 30), 5.6, shape="dome", trop=(.10, .3), wig=.17, K=11),
        L(2.6, (.16, .98), (58, 40), .42, trop=.12, wig=.18, K=6, taper_l=.45), L(3.2, (.2, .98), (52, 38), .42, trop=.05, wig=.16, K=4, taper_l=.4)], cards=("liveoak", 5.2, 1.30, 0, .1)),
    "seagrape": dict(H=3.6, r=.05, wig=.12, bark="smooth", stems=7, stem_ang=(12, 52), stem_r=.35, levels=[L(3.6, (.2, .98), (60, 34), .50, shape="dome", trop=(.2, .4), wig=.15, K=6)], cards=("seagrape", 5.5, .95, 0, .1)),
    "locust": dict(H=11.0, r=.14, wig=.03, bark="oak", levels=[L(2.4, (.26, .98), (58, 26), 4.0, shape="vase", trop=(.15, .2), wig=.10, K=10), L(2.4, (.2, .98), (54, 40), .42, wig=.14, K=6, taper_l=.45)], cards=("locust", 5.2, 1.35, .45, .15)),
    "plane": dict(H=14.0, r=.21, wig=.025, bark="plane", levels=[L(2.1, (.24, .98), (60, 24), 4.4, shape="dome", trop=(.2, .3), wig=.09, K=10), L(2.2, (.2, .98), (54, 40), .42, wig=.13, K=6, taper_l=.45)], cards=("plane", 5.0, 1.15, .2, .1)),
    "zelkova": dict(H=11.0, r=.17, wig=.025, bark="smooth", levels=[L(3.2, (.24, .98), (38, 18), 4.9, shape="vase", trop=(.15, .1), wig=.08, K=10), L(2.6, (.25, .98), (42, 34), .42, trop=-.05, wig=.12, K=6, taper_l=.45)], cards=("zelkova", 5.5, 1.35, .25, .15)),
    "ginkgo": dict(H=11.5, r=.16, wig=.02, bark="oak", levels=[L(3.4, (.22, .985), (56, 24), 3.0, shape="cone", trop=(.25, .3), wig=.07, K=9), L(2.6, (.18, .98), (52, 38), .36, trop=.1, wig=.12, K=5, taper_l=.4)], cards=("ginkgo", 5.6, 1.35, .1, .1)),
    "birch": dict(H=9.5, r=.085, wig=.045, bark="birch", levels=[L(3.8, (.18, .985), (50, 28), 2.7, shape="spindle", trop=(.2, .2), wig=.1, K=9, bark="birch_twig"), L(3.6, (.18, .98), (48, 36), .42, trop=-.35, wig=.13, K=6, taper_l=.5, bark="birch_twig")], cards=("birch", 5.2, 1.25, .1, .5)),
    "birch_dwarf": dict(H=1.7, r=.014, wig=.13, bark="birch_twig", stems=9, stem_ang=(15, 58), stem_r=.2, levels=[L(6, (.15, .98), (48, 32), .5, shape="dome", trop=(.3, .3), wig=.16, K=5)], cards=("birch", 8, .8, .1, .1)),
    "lemon": dict(H=3.5, r=.07, wig=.05, bark="smooth", levels=[L(6, (.26, .97), (64, 34), 1.6, shape="dome", trop=(.22, .2), wig=.12, K=8), L(4, (.2, .98), (54, 38), .44, trop=-.1, wig=.15, K=5, taper_l=.45)], cards=("lemon", 7.0, 1.0, 0, .15), fruit=dict(kind="lemon", n=70, size=.072)),
    "olive": dict(H=5.0, r=.17, wig=.10, bark="oak", gnarl=.14, flare=.7, levels=[L(3.6, (.28, .97), (60, 28), 2.5, shape="dome", trop=(.2, .3), wig=.16, K=8), L(3.6, (.2, .98), (52, 36), .44, trop=.05, wig=.16, K=5, taper_l=.45)], cards=("olive", 7.5, 1.35, 0, .1)),
    "cypress": base("cypress", levels=[L(9, (.03, .985), (30, 14), 1.75, shape="column", trop=(.38, .1), wig=.06, K=6)], cards=("cypress", 5.5, 1.25, 0, -.35)),
    "stone_pine": base("stone_pine", levels=base("stone_pine")["levels"][:2] + [L(3.0, (.25, .98), (55, 38), .5, trop=.75, wig=.14, K=4, taper_l=.3)], cards=("pine", 3.6, 1.05, .1, -.6)),
    "cedar_lebanon": base("cedar_lebanon", levels=base("cedar_lebanon")["levels"][:2], cards=("cedar", 7.5, 1.25, .85, .05)),
    "spruce": base("spruce", levels=base("spruce")["levels"][:1], cards=("spruce", 8.2, 1.30, .72, .55)),
    "larch": base("larch", levels=base("larch")["levels"][:1], cards=("larch", 6.2, 1.25, .5, .55)),
    "maquis": dict(H=1.6, r=.022, wig=.14, bark="twig", stems=11, stem_ang=(8, 62), stem_r=.3, levels=[L(7, (.2, .98), (55, 32), .46, shape="dome", trop=(.3, .4), wig=.16, K=5)], cards=("maquis", 9, 1.15, 0, 0)),
    "heath": dict(H=.42, r=.006, wig=.14, bark="twig", stems=16, stem_ang=(8, 74), stem_r=.42, levels=[L(12, (.2, .98), (55, 32), .5, shape="dome", trop=(.3, .4), wig=.16, K=4)], cards=("maquis", 12, .52, 0, 0)),
    "bougainvillea": dict(H=2.1, r=.022, wig=.10, bark="twig", stems=13, stem_ang=(5, 68), stem_r=.35, levels=[L(4.5, (.15, .98), (50, 30), .5, shape="dome", trop=(.1, -.3), wig=.16, K=6)], cards=("bougain", 7.5, 1.1, 0, .3)),
}
DENSE = {'spruce': 1.5, 'cypress': 1.6, 'cedar': 1.4, 'larch': 1.5, 'liveoak': 2.2, 'plane': 2.2, 'locust': 2.0, 'pine': 1.6}
AGE = [dict(), dict(), dict(size=.62, thin=1.0, dead=.02), dict(size=1.08, thin=.62, dead=.20)]

HULL = {}
def hulls(atlas, m):
    """Outline of each of the four shoots of an atlas with at most m corners, in card coordinates (u right, v up). A card cut to it keeps the same picture and draws about half as many clear pixels."""
    if (atlas, m) in HULL: return HULL[atlas, m]
    import cv2; from scipy.spatial import ConvexHull
    A = cv2.imread(os.path.join(ROOT, f"cache/nature/twigs/{atlas}_a.png"), -1)[..., 3]; n = A.shape[0] // 2; out = []; g = np.random.default_rng(5)
    for c in range(4):
        q = np.argwhere(cv2.dilate((A[c // 2 * n:c // 2 * n + n, c % 2 * n:c % 2 * n + n] > 100).astype(np.uint8), np.ones((7, 7))))[:, ::-1] / (n - 1.); q = q[ConvexHull(q).vertices]
        t = np.sort(np.where(g.random((60000, m)) < .25, g.integers(0, 4, (60000, m)) * .25, g.random((60000, m))) * TAU, 1); N = np.stack([np.cos(t), np.sin(t)], -1); h = (N @ q.T).max(-1)          # m tangents at the outline; their corners must stay in the shoot's own cell
        N2, h2 = np.roll(N, -1, 1), np.roll(h, -1, 1); k = N[..., 0] * N2[..., 1] - N[..., 1] * N2[..., 0]; ok = (k > .02).all(1); k = np.maximum(k, 1e-6); x = np.stack([(h * N2[..., 1] - h2 * N[..., 1]) / k, (h2 * N[..., 0] - h * N2[..., 0]) / k], -1); ok &= ((x > -.001) & (x < 1.001)).all((1, 2))
        y = np.roll(x, -1, 1); area = np.where(ok, (x[..., 0] * y[..., 1] - x[..., 1] * y[..., 0]).sum(1) / 2, 9); P = x[area.argmin()] if area.min() < 1 else np.array([[0, 0], [1, 0], [1, 1], [0, 1]] + [[0, 1]] * (m - 4), float); out.append(np.c_[P[:, 0], 1 - P[:, 1]].clip(0, 1))
    HULL[atlas, m] = np.array(out); return HULL[atlas, m]

FULL = {'seagrape': (1, 1.10, 1.28, 1), 'liveoak': (1, 1, 1.12, 1), 'maquis': (1, 1.05, 1.18, 1), 'bougain': (1, 1.07, 1.10, 1)}          # per level: a little larger cards where cover_test.py found less than nine tenths of the crown
def cards(mesh, g, br, atlas, per_m, size, flat, droop, lod, sway_flutter=.05, dead=.05, t0=.22):
    M = json.load(open(os.path.join(ROOT, "cache/nature/twigs/twigs.json")))[atlas]["m"] * size; per_m = per_m * DENSE.get(atlas, 1.8) * 1.45; size = size * .86; keep = (1, .62, .24, .11)[lod]; grow = (1, 1.18, 1.72, 2.45)[lod] * FULL.get(atlas.replace('_far', ''), (1, 1.05, 1, 1))[lod]
    i, k, q = vp._along(g, br, per_m * keep, t0); n = len(i)
    if lod == 2 and os.path.exists(os.path.join(ROOT, f"cache/nature/twigs/{atlas}_far_a.png")): atlas += "_far"          # a shoot with as many more leaves as the card is larger: the leaves keep their size
    if lod: j = np.random.default_rng(3).random(n) < 1.02; i, k, q = i[j], k[j], q[j]
    n = len(i); q = np.where(g.random(n) < .22, 1.0, q); p, tan, r, sw = br.at(i, q); a = np.where(k % 2 == 0, 1., -1.) * g.uniform(.5, 1.15, n) * np.where(q > .97, .3, 1)
    sd, up = vm.side_up(tan); roll = g.uniform(0, TAU, n); s2 = np.cos(roll)[:, None] * sd + np.sin(roll)[:, None] * up
    lev = unit(np.cross(tan, Z) + 1e-6); s2 = unit(lerp(s2, lev, flat)); d = unit(np.cos(a)[:, None] * tan + np.sin(a)[:, None] * s2 - droop * .5 * Z + g.normal(0, .12, (n, 3)))
    nh = unit(lerp(g.normal(0, 1, (n, 3)) + .5 * Z, np.tile(Z, (n, 1)), flat)); x = unit(np.cross(d, nh)); nr = np.cross(x, d); W = M * grow * g.uniform(.78, 1.15, n)
    deadb = np.random.default_rng(9).random(len(br)) < dead; cell = np.where(deadb[i] | (g.random(n) < .05), 3, g.integers(0, 3, n))
    mid = p + W[:, None] * .55 * d
    m = (6, 5, 5, 4)[lod]; h = hulls(atlas, m)[cell]          # the nearest level is a fan round a middle that lies deeper: a shoot is not flat
    if lod == 0: h = np.concatenate([h, np.tile([[[.5, .5]]], (n, 1, 1))], 1); f = np.array([[6, a, (a + 1) % 6] for a in range(6)]); m = 7
    else: f = np.array([[0, a, a + 1] for a in range(1, m - 1)])
    u, v = h[..., 0], h[..., 1]; fold = .16 * (lod == 0)
    P = p[:, None] + W[:, None, None] * ((u - .5)[..., None] * x[:, None] + v[..., None] * d[:, None] + (fold * abs(u - .5) * 2)[..., None] * nr[:, None]) - (W[:, None] * (.10 + .34 * max(droop, 0)) * v ** 2)[..., None] * Z
    uv = np.stack([(cell % 2)[:, None] * .5 + u * .5, (cell // 2)[:, None] * .5 + (1 - v) * .5], -1); ph = br.phase[i]
    w = np.empty((n, m, 3)); w[..., 0], w[..., 1], w[..., 2] = sw[:, None], ph[:, None], sway_flutter * v
    F = (f[None] + (np.arange(n) * m)[:, None, None]).reshape(-1, 3); mesh.add(P.reshape(-1, 3), F, uv.reshape(-1, 2)[F], "twig." + atlas, np.repeat(np.clip(g.normal(.5, .16, n), 0, 1), m), w.reshape(-1, 3))

def tree(name, var, lod):
    shade = lod == 3; lod = min(lod, 2)          # level 3 only casts shadows: trunk and few large cards
    s = copy.deepcopy(S[name]); a = AGE[var]; key = zlib.crc32(name.encode()) % 997 + var; mesh = Mesh(); stems = s.get("stems", 1); f = a.get("size", 1)
    s["H"] *= f; s["r"] *= f ** 1.2; s["levels"][0]["per_m"] /= f ** .5
    if stems == 1: s["levels"][0]["L"] *= f ** .9
    at, per, size, flat, droop = s["cards"]; lv = vp.skeleton(s, name, var); g = np.random.default_rng([key, 5]); thin = a.get("thin", 1)
    for li, br in enumerate(lv):
        b = br
        if lod == 2 and li > 1 or shade and li: break
        if lod and li: b = br.take(np.argsort(-br.length)[:max(3, int(len(br) * ((1, .7), (.8, .35))[lod - 1][min(li - 1, 1)]))])
        K = b.pts.shape[1]; ix = np.unique(np.linspace(0, K - 1, min(K, ((26, 12, 6), (9, 5, 3), (5, 3, 3), (4, 3, 3))[min(li, 3)][lod])).round().astype(int))
        b = vm.Branches(b.pts[:, ix], np.maximum(b.rad[:, ix], (0, .006, .014)[lod]), b.sway[:, ix], b.phase, b.length, b.parent, b.t); one = li == 0 and stems == 1
        kw = dict(flare=vp._flare(s.get("flare", .32), s["r"], var + 3, s.get("gnarl", 0))) if one else {}
        tubes(mesh, b, ((18, 10, 6) if one else (7, 5, 3) if li < 2 else (4, 3, 3))[lod], "bark." + (s["levels"][li - 1].get("bark", s["bark"]) if li else s["bark"]), .5, collar=.5 if li and lod < 2 else 0, **kw)
    if stems == 1 and len(lv) > 2 and name != "cedar_lebanon": cards(mesh, g, lv[1], at, per * .35 * thin, size, flat, droop, lod + shade, dead=a.get("dead", .05), t0=.6)
    cards(mesh, g, lv[-1], at, per * thin / f ** .5, size * f ** .35, flat, droop, lod + shade, dead=a.get("dead", .05), t0=.05 if name in ("spruce", "larch", "cypress") else .2)
    if s.get("fruit") and lod < 2: vp._fruit(mesh, g, s["fruit"], lv[-1], lod)
    return mesh

# ---- palms
PV = {  # trunk height per variant, dead hanging fronds (the city trims its street palms: only the old variant keeps a few), share of fronds
    "palm_coconut": dict(H=(9.5, 12.5, 4.2, 13.5), dead=(0, 0, 0, 4), n=(33, 31, 22, 24)), "palm_royal": dict(H=(10.5, 13.0, 5.5, 15.5), dead=(0, 0, 0, 1), n=(17, 16, 13, 13)),
    "palm_date": dict(H=(6.8, 8.6, 3.0, 11.0), dead=(0, 0, 0, 6), n=(60, 56, 44, 46))}
CROWN = {  # pairs per LOD, steps along a leaflet, leaflet m, width m, hang, V, elevation top..bottom, droop, spread of all of them, share of missing leaflets, wind combing
    "palm_coconut": dict(pairs=(88, 64, 36, 8, 14), K=(3, 2, 1, 1, 1), leaflet=.92, width=.046, hang=(1.0, 2.6), vee=.10, el=(84, -48), droop=(.75, 1.75), wild=.30, gap=.10, comb=.34, full=(1, 1, 1.32, 1, 1.40)),
    "palm_royal": dict(pairs=(84, 60, 36, 8, 14), K=(3, 2, 1, 1, 1), leaflet=.78, width=.040, hang=(.7, 1.6), vee=.42, el=(82, -14), droop=(.8, 1.55), wild=.16, gap=.05, comb=.16, full=(1, 1.05, 1.52, 1, 1.86)),
    "palm_date": dict(pairs=(62, 34, 30, 7, 10), K=(2, 1, 1, 1, 1), leaflet=.40, width=.028, hang=(.1, .5), vee=.62, el=(87, -46), droop=(.35, 1.15), wild=.14, gap=.06, comb=.06)}
def fronds(m, g, base, d, ln, droop, C, lod, mat, tone, hang, leaflet=1., gap=.1, rach="palm.rachis", petiole=.14):
    B, K = len(base), (12, 8, 4, 4, 4)[lod]; far = lod > 1
    pts = np.empty((B, K, 3)); pts[:, 0] = base; h = unit(d * [1, 1, 0] + 1e-6); side = np.cross(h, Z); el = np.arcsin(np.clip(d[:, 2], -1, 1)); lat = g.normal(0, .28, B); twist = g.normal(0, .42 * C["wild"] / .3, B); gl = np.random.default_rng(int(g.integers(1 << 30)))          # everything per frond is drawn before anything per leaflet, so that all levels have the same fronds
    for k in range(1, K):
        t = k / (K - 1); e = np.maximum(el - droop * t ** 1.5, -1.5); q = np.cos(e)[:, None] * unit(h + side * (lat * t)[:, None]) + np.sin(e)[:, None] * Z; pts[:, k] = pts[:, k - 1] + q * (ln / (K - 1))[:, None]
    t = np.linspace(0, 1, K); br = vm.Branches(pts, .030 * (1 - .9 * t[None] ** .7) * np.ones((B, 1)), .30 * ln[:, None] / 4 * t[None] ** 2, g.random(B), ln, np.zeros(B, int), np.zeros(B)); sd = unit(np.cross(h, Z))
    if far:       # the stalk is one narrow strip; the shadow (level 3) has none and few wide leaflets; level 4 is the last model before the far picture: half the leaflets of level 2, each wider
        w = np.outer(np.ones(B), [.045, .035, .022, .008]); o = unit(sd + .8 * Z); P = np.stack([pts - o[:, None] * w[..., None], pts + o[:, None] * w[..., None]], 2).reshape(-1, 3)
        F = (np.arange(B)[:, None] * 8 + np.arange(3) * 2).reshape(-1, 1) + [0, 1, 3, 2]; sw = np.zeros((len(P), 3)); sw[:, 0] = np.repeat(br.sway.ravel(), 2); sw[:, 1] = np.repeat(br.phase, 8)
        if lod != 3: m.add(P, F, np.tile([[0, 0], [1, 0], [1, 1], [0, 1.]], (len(F), 1, 1)), mat, np.repeat(tone, 8) if np.ndim(tone) else tone, sw)
    else: tubes(m, br, (5, 3)[lod], rach, tone)
    n = C["pairs"][lod]; grow = min(C["pairs"][0] / n, 5) ** .92; i = np.repeat(np.arange(B), 2 * n); k = np.tile(np.arange(2 * n), B); keep = gl.random(len(i)) > gap * (1 + 2.5 * np.sin(k // 2 * .55 + i * 2.1).clip(0) ** 6); i, k = i[keep], k[keep]; sg = np.where(k % 2 == 0, 1., -1.); q = petiole + (1 - petiole) * (k // 2 + gl.uniform(.1, .9, len(i))) / n
    p, tan, r, sw = br.at(i, q); sd, up = vm.side_up(tan); roll = twist[i]; sd, up = np.cos(roll)[:, None] * sd + np.sin(roll)[:, None] * up, np.cos(roll)[:, None] * up - np.sin(roll)[:, None] * sd      # a frond twists on its stalk
    x = (q - petiole) / (1 - petiole); L_ = C["leaflet"] * leaflet * np.clip(np.sin(np.pi * (.18 + .78 * x)) ** .6, .15, 1) * gl.uniform(.78, 1.12, len(i)); a = 1.15 - .70 * x ** 1.6 + gl.normal(0, .09, len(i)); v = C["vee"] + gl.normal(0, .16, len(i))
    dr = np.cos(a)[:, None] * tan + np.sin(a)[:, None] * (sg[:, None] * np.cos(v)[:, None] * sd + np.sin(v)[:, None] * up); W = C["width"] * (.55 + .45 * np.sin(np.pi * np.clip(.2 + .7 * x, 0, 1))) * grow * C.get('full', (1, 1, 1, 1, 1))[lod] * (2.5 if C["K"][lod] == 1 else 1)          # a leaflet of one triangle covers less than a curved one
    vp._ribbons(m, p, dr, L_, W, hang[i] * gl.uniform(.6, 1.35, len(i)), C["K"][lod], mat, np.clip(tone[i] + gl.normal(0, .14, len(i)), 0, 1), sw, br.phase[i], False); return br
def palm(name, var, lod):
    P, v, C = vp.PALMS[name], PV[name], CROWN[name]; keep = dict(P); g = np.random.default_rng([zlib.crc32(name.encode()), var, 77]); Lf = P["L"] * (1, 1.05, .82, .9)[var] * (1.0 if name != "palm_coconut" else .95)
    P.update(H=v["H"][var], n=1, L=.5, pairs=8, r=P["r"] * (1, 1.04, .9, .95)[var])
    try: m = vp.palm(name, var, (1, 2, 3, 3, 3)[lod], "leaf", 0)          # trunk, crownshaft, boots, fruit
    finally: P.clear(); P.update(keep)
    ft = m.v[0]; k = ft[:, 2] < 2.2; ax = ft[(ft[:, 2] > 1.2) & (ft[:, 2] < 2.2)].mean(0) if (k & (ft[:, 2] > 1.2)).any() else ft[k].mean(0); lo = ft[ft[:, 2] < .1].mean(0); w = np.clip(ft[k][:, 2:] / 1.7, 0, 1); mid = lo * (1 - w) + ax * w; g2 = 1 + {"palm_coconut": .5, "palm_royal": .3}.get(name, .2) * np.exp(-np.maximum(ft[k][:, 2:], 0) / .5) * (1 + .12 * np.sin(np.arctan2(ft[k][:, 1:2] - mid[:, 1:2], ft[k][:, :1] - mid[:, :1]) * 3 + var)); ft[k] = np.c_[(mid + (ft[k] - mid) * g2)[:, :2], ft[k][:, 2]]      # swollen foot
    c = m.v[0][m.v[0][:, 2] > m.v[0][:, 2].max() - .25].mean(0); top = c + Z * (1.4 if name == "palm_royal" else .05); n = v["n"][var] + (4 if name == "palm_coconut" else 0); q = (np.arange(n) + g.uniform(0, 1, n)) / n
    a = np.arange(n) * vm.GOLDEN + g.normal(0, .22, n); el = np.radians(C["el"][0] + (C["el"][1] - C["el"][0]) * q ** 1.1 + g.normal(0, 26 * C["wild"], n)); d = np.stack([np.cos(a) * np.cos(el), np.sin(a) * np.cos(el), np.sin(el)], 1); d = unit(d + np.array([1., .25, .05]) * C["comb"] * (.3 + .7 * q)[:, None])      # the trade wind combs crowns toward local +X
    ln = Lf * (.62 + .42 * np.minimum(1, q * 3.2)) * g.uniform(1 - .55 * C["wild"], 1.06, n); fronds(m, g, top + d * .13 - Z * (.32 * q)[:, None], d, ln, (C["droop"][0] + (C["droop"][1] - C["droop"][0]) * q) * g.uniform(1 - C["wild"], 1 + C["wild"], n), C, lod, "leaf." + name, np.clip(.78 - .62 * q ** 1.4 + g.normal(0, .10, n), 0, 1), C["hang"][0] + (C["hang"][1] - C["hang"][0]) * q ** 1.5, gap=C["gap"])
    n = v["dead"][var]
    if n:       # brown fronds that hang against the trunk, half stripped
        a = g.uniform(0, TAU, n); el = np.radians(g.uniform(-80, -50, n)); d = np.stack([np.cos(a) * np.cos(el), np.sin(a) * np.cos(el), np.sin(el)], 1); fronds(m, g, top + d * .12 - .3 * Z, d, Lf * g.uniform(.5, .9, n), g.uniform(.3, .7, n), C, lod, "leaf.dead", g.random(n), np.full(n, 3.), leaflet=.75, gap=.35, rach="palm.dead")
    return m

FAN4 = 1.0          # metres from the end of the stalk to the points of a level 4 fan; cover_test.py measures the crown
def fan_palm(name, var, lod):
    """Sabal (cabbage palm): round head of folded, drooping, split fans; boots or smooth ringed trunk."""
    g = np.random.default_rng([31, var]); m = Mesh(); H = (6.2, 8.5, 2.4, 10.5)[var]; K = 60; z = np.linspace(-.2, H, K); u = np.clip(z / H, 0, 1); az = g.uniform(0, TAU); off = (.25, .8, .1, 1.3)[var] * u ** 2 * np.sin(u * 2.2 + .3)
    c = np.stack([np.cos(az) * off, np.sin(az) * off, z], 1); r = .165 * (1 + .10 * np.sin(u * 5 + var)) * (1 + .6 * np.exp(-np.maximum(z, 0) / .25)); ix = np.unique(np.linspace(0, K - 1, (40, 16, 6, 4, 5)[lod]).astype(int))
    tubes(m, vm.Branches(c[None, ix], r[None, ix], np.zeros((1, len(ix))), np.zeros(1), np.array([H]), np.zeros(1, int), np.zeros(1)), (18, 10, 6, 5, 5)[lod], "bark.palm_ring"); top = c[-1]
    if lod < 2:       # old leaf bases below the crown
        gb = np.random.default_rng(var); n = (150, 60)[lod] if var != 3 else 40; q = np.sqrt(gb.random(n)); zz = H - (H * .75 if var in (0, 2) else 1.4) * (1 - q); a = np.arange(n) * vm.GOLDEN; o = np.stack([np.cos(a), np.sin(a), 0 * a], 1); cc = np.stack([np.interp(zz, z, c[:, k]) for k in range(3)], 1)
        R = np.stack([np.stack([-np.sin(a), np.cos(a), 0 * a], 1), unit(Z + .55 * o), unit(o - .55 * Z)], -1)
        boot = vm.Leaf([[-.3, 0, 0], [.3, 0, 0], [.13, 1, .0], [-.13, 1, 0], [-.3, .05, .16], [.3, .05, .16], [.13, 1, .1], [-.13, 1, .1]], [[4, 5, 6], [4, 6, 7], [0, 4, 7], [0, 7, 3], [5, 1, 2], [5, 2, 6], [7, 6, 2], [7, 2, 3]]); stamp(m, boot, cc + o * .155, R, .34 * gb.uniform(.7, 1.2, n), "bark.palm_boot", gb.random(n), flutter=0)
    def fans(n, q, dead):
        a = np.arange(n) * vm.GOLDEN + g.normal(0, .2, n); el = np.radians(np.where(dead, g.uniform(-80, -50, n), 82 - 112 * q ** 1.1 + g.normal(0, 6, n))); d = np.stack([np.cos(a) * np.cos(el), np.sin(a) * np.cos(el), np.sin(el)], 1)
        ln = np.where(dead, .8, 1.35) * g.uniform(.85, 1.1, n); pet = shoot(g, top + d * .12 - Z * .3 * q[:, None], d, ln, .017, .011, 6, .02, np.where(dead, -.2, -.45), stiff=.05); tubes(m, pet, (4, 3, 3, 3, 3)[lod], "palm.dead" if dead else "palm.rachis", .4) if lod < 3 else None
        if lod == 3:       # shadow only: a folded fan of four triangles
            t = np.radians([-112, -56, 0, 56, 112]); p, tan, _, _ = pet.at(np.arange(n), np.ones(n)); sd, up = vm.side_up(tan); r_ = .78 * (.70 + .3 * np.cos(t * .7)); hang = (.7 if dead else .32) * r_[None, :, None] * Z
            P = np.concatenate([p[:, None], p[:, None] + r_[None, :, None] * (np.cos(t)[None, :, None] * tan[:, None] + np.sin(t)[None, :, None] * sd[:, None]) - hang], 1).reshape(-1, 3); F = (np.arange(n)[:, None, None] * 6 + np.array([[0, 1, 2, 3], [0, 3, 4, 5]])).reshape(-1, 4); m.add(P, F, np.tile([[0, 0], [1, 0], [1, 1], [0, 1.]], (len(F), 1, 1)), "leaf.palm_fan", .5, np.zeros((len(P), 3))); return
        if lod == 4:       # the last model before the far picture: a closed folded blade with four points and its stalk, seven triangles. Seven single leaflets as thin as needles without stalks were no crown: a bare trunk with spikes in the air round it
            j = np.arange(7); t = np.radians(112. * (j / 3. - 1)); p, tan, _, sway = pet.at(np.arange(n), np.ones(n)); sd, up = vm.side_up(tan); r_ = FAN4 * np.where(j % 2, .46, 1.12) * (.78 + .22 * np.cos(t * .7)); hang = np.where(dead, .7, .45)[None, None] * (r_ ** 2)[None, :, None] * Z
            E = p[:, None] + r_[None, :, None] * (np.cos(t)[None, :, None] * tan[:, None] + np.sin(t)[None, :, None] * sd[:, None] + (.30 * np.abs(np.sin(t)))[None, :, None] * up[:, None]) - hang; o = unit(np.cross(p - top, Z) + 1e-6) * .035; b0 = top + d * .12 - Z * .3 * q[:, None]
            P = np.concatenate([p[:, None], E, (b0 - o)[:, None], (b0 + o)[:, None]], 1).reshape(-1, 3); F = (np.arange(n)[:, None, None] * 10 + np.array([[0, k + 1, k + 2] for k in range(6)] + [[8, 9, 0]])).reshape(-1, 3); one = [[[.5, .1], [k % 2, .8], [(k + 1) % 2, .8]] for k in range(6)] + [[[0, .1], [1, .1], [.5, .2]]]
            w = np.zeros((n, 10, 3)); w[:, :8, 0], w[:, :8, 1] = np.asarray(sway)[:, None], np.asarray(pet.phase)[:, None]; w[:, 1:8, 2] = .03; tn = g.random(n); tone = np.clip(tn if dead else .66 - .45 * q, 0, 1); m.add(P, F, np.tile(np.array(one, float), (n, 1, 1)), "leaf.dead" if dead else "leaf.palm_fan", np.repeat(tone, 10), w.reshape(-1, 3)); return
        tn = g.random(n); gl = np.random.default_rng(int(g.integers(1 << 30))); s = (36, 24, 9, 0, 7)[lod]; i, k = np.repeat(np.arange(n), s), np.tile(np.arange(s), n); p, tan, _, sway = pet.at(i, np.ones(len(i))); sd, up = vm.side_up(tan); x = (k + .5) / s * 2 - 1; t = np.radians(112 * x); p = p + tan * (.32 * (1 - abs(x)))[:, None] - Z * (.12 * (1 - abs(x)))[:, None]
        dr = np.cos(t)[:, None] * tan + np.sin(t)[:, None] * sd + (.42 * np.abs(np.sin(t)) + .07 * (-1.) ** k)[:, None] * up; l2 = 1.0 * (.70 + .3 * np.cos(t * .7)) * gl.uniform(.88, 1.06, len(i)); tone = np.clip((tn if dead else .66 - .45 * q)[i] + gl.normal(0, .07, len(i)), 0, 1)
        vp._ribbons(m, p, dr, l2, np.full(len(i), .052 * 36 / s * (1, 1.12, 1.42, 1, 1)[lod]), np.where(dead, 1.9, 1.05) * gl.uniform(.7, 1.3, len(i)), (4, 3, 2, 0, 1)[lod], "leaf.dead" if dead else "leaf.palm_fan", tone, sway, pet.phase[i], lod < 1)
    n = (42, 38, 26, 26)[var]; fans(n, (np.arange(n) + g.random(n)) / n, False); n = (0, 0, 0, 9)[var]; n and fans(n, g.random(n), True); return m

# ---- shrubs that are not trees
def hedge(name, var, lod):
    """Clipped ficus hedge, 1 m long along X, 0.7 deep, 1.1 high; ends open so that modules join; variant 3 has bare patches."""
    g = np.random.default_rng([41, var]); m = Mesh(); n = (420, 170, 60)[lod]; hx, hy, hz = .5, .30, 1.05; a = g.random(n); side = g.integers(0, 5, n); side = np.where(side > 2, side % 3, side); x = g.uniform(-.56, .56, n); p = np.empty((n, 3)); nr = np.empty((n, 3)); yy, zz = g.uniform(-hy, hy, n), hz * g.random(n) ** .8
    for k, (P, N) in enumerate([((x, 0 * x - hy, zz), (0, -1, .15)), ((x, 0 * x + hy, zz), (0, 1, .15)), ((x, yy, 0 * x + hz), (0, 0, 1))]): j = side == k; p[j] = np.stack(P, 1)[j]; nr[j] = N
    p += .035 * np.sin(p[:, :1] * 6.28 * 2 + var) * nr; p -= nr * g.uniform(.0, .16, n)[:, None]
    if var == 3: j = np.sin(p[:, 0] * 7 + 1) * np.sin(p[:, 2] * 5 + 2) < .45; p, nr = p[j], nr[j]; n = len(p)
    d = unit(nr * .55 + g.normal(0, .5, (n, 3)) + .45 * Z); br = vm.Branches(np.stack([p - d * .24 + d * .24 * t for t in (0, .5, 1)], 1), np.full((n, 3), .004), np.full((n, 3), .012), g.random(n), np.full(n, .24), np.zeros(n, int), np.zeros(n))
    M = .30 * (.80, 1.15, 1.95)[lod]; x_ = unit(np.cross(d, nr + g.normal(0, .5, (n, 3)))); cell = np.where(g.random(n) < (.08 if var < 3 else .3), 3, g.integers(0, 3, n)); h = hulls("ficus", 5)[cell]; u, v = h[..., 0], h[..., 1]; W = M * g.uniform(.8, 1.2, n)
    P = p[:, None] - (d * W[:, None] * .75)[:, None] + W[:, None, None] * ((u - .5)[..., None] * x_[:, None] + v[..., None] * d[:, None]); F = (np.array([[0, 1, 2], [0, 2, 3], [0, 3, 4]])[None] + np.arange(n)[:, None, None] * 5).reshape(-1, 3); uv = np.stack([(cell % 2)[:, None] * .5 + u * .5, (cell // 2)[:, None] * .5 + (1 - v) * .5], -1)
    w = np.zeros((n, 5, 3)); w[..., 0], w[..., 1], w[..., 2] = .01, g.random(n)[:, None], .02 * v; m.add(P.reshape(-1, 3), F, uv.reshape(-1, 2)[F], "twig.ficus", np.repeat(np.clip(g.normal(.5, .18, n), 0, 1), 5), w.reshape(-1, 3))
    b = [(-.52, .52), (-hy + .13, hy - .13), (-.05, hz - .14)]; q = np.array([[b[0][i & 1], b[1][i >> 1 & 1], b[2][i >> 2]] for i in range(8)]); f = np.array([[0, 1, 5, 4], [3, 2, 6, 7], [4, 5, 7, 6], [2, 0, 4, 6], [1, 3, 7, 5]]); m.add(q, f, np.tile([[0, 0], [1, 0], [1, 1], [0, 1.]], (5, 1, 1)), "core.dark", .3, smooth=False); return m

def opuntia(name, var, lod):
    g = np.random.default_rng([51, var]); m = Mesh(); P, D, N, Sz = [], [], [], []
    def pad(p, d, n, s, depth):
        P.append(p); D.append(d); N.append(n); Sz.append(s); e = p + d * s * .93
        if depth and g.random() < .95:
            for _ in range(g.integers(1, 4)):
                x = np.cross(d, n); t = g.uniform(-1, 1); d2 = unit(d * .9 + x * t * .9 + n * g.normal(0, .35) + .35 * Z); pad(p + d * s * (.55 + .38 * math.cos(t)) + x * t * s * .33, d2, unit(np.cross(np.cross(d2, n + g.normal(0, .5, 3)), d2)), s * g.uniform(.78, 1.0), depth - 1)
    for _ in range((7, 10, 4, 9)[var]): a = g.uniform(0, TAU); d = unit(np.array([math.cos(a), math.sin(a), g.uniform(.9, 2.6)])); pad(np.array([math.cos(a), math.sin(a), 0]) * g.uniform(.05, .5), d, unit(np.cross(d, g.normal(0, 1, 3))), g.uniform(.30, .42), (4, 4, 2, 4)[var])
    P, D, N, Sz = map(np.array, (P, D, N, Sz)); e = vm.ellipsoid(.36, .055, .5, (12, 8, 5)[lod], (8, 5, 4)[lod]); e.v = e.v + np.array([0, 0, .47]); w = 1 - .45 * np.clip(.5 - e.v[:, 2], 0, 1); e.v = e.v * np.stack([w, w * .8 + .2, 0 * w + 1], 1)
    R = np.stack([np.cross(N, D), N, D], -1); stamp(m, e, P, R, Sz, "leaf.opuntia", np.clip(g.normal(.5, .2, len(P)), 0, 1), flutter=0, smooth=True)
    if lod < 2: j = np.repeat(np.arange(len(P)), 5); j = j[g.random(len(j)) < .22]; t = g.uniform(-1, 1, len(j)); q = P[j] + D[j] * (Sz[j] * (.62 + .36 * np.cos(t)))[:, None] + np.cross(D[j], N[j]) * (t * Sz[j] * .36)[:, None]; stamp(m, vm.ellipsoid(.3, .3, .5, 6, 4), q + D[j] * .02, vm.frames(D[j], N[j]) if False else R[j], .062, "fruit.fig", g.random(len(j)), flutter=0, smooth=True)
    return m

def tuft(name, var, lod):
    """Grasses: lawn (St Augustine), dune (sea oats), dry (tawny roadside), bunch (mountain tussock). A tuft is one instance of the ground scatter."""
    T = {"g_lawn": (13, .085, .0085, .55, .055), "g_leaf": (1, .15, .1, 0, .2), "g_rough": (16, .15, .0055, .7, .07), "g_dune": (34, .75, .007, .9, .10), "g_dry": (20, .32, .0035, .7, .08), "g_tussock": (44, .38, .004, .9, .10)}[name]; g = np.random.default_rng([zlib.crc32(name.encode()), var]); m = Mesh()
    if name == "g_leaf":        # a few big fallen leaves (sea grape, almond), curled, 6 to 13 cm, lying apart
        k = 3; nn = (5, 3, 2)[lod]; u, w = np.meshgrid(np.linspace(-1, 1, nn), np.linspace(0, 1, nn)); u, w = u.ravel(), w.ravel(); f = np.array([[r_ * nn + c_, r_ * nn + c_ + 1, (r_ + 1) * nn + c_ + 1, (r_ + 1) * nn + c_] for r_ in range(nn - 1) for c_ in range(nn - 1)])
        for j in range(k): s_ = g.uniform(.06, .13); wd = np.sin(np.pi * np.clip(w * .92 + .05, 0, 1)) ** .7 * .38 if nn > 2 else .3 + 0 * w; cu = g.uniform(.05, .5); q = np.stack([u * wd, w - .5, cu * (u * wd) ** 2 * 2.5 + cu * .5 * (w - .5) ** 2 * 2 + .03 * np.sin(u * 5 + w * 7 + j)], 1) * s_; a_ = g.uniform(0, TAU); q = np.stack([q[:, 0] * np.cos(a_) - q[:, 1] * np.sin(a_), q[:, 0] * np.sin(a_) + q[:, 1] * np.cos(a_), q[:, 2] + .02], 1) + [g.uniform(-.8, .8), g.uniform(-.8, .8), 0]; m.add(q, f, np.stack([u / 2 + .5, w * .7], 1)[f], "leaf.g_leaf", float(g.random()), np.zeros((len(q), 3)))
        return m
    n = max(4, int(T[0] * (1, .5, .25)[lod])); a = g.uniform(0, TAU, n); rr = T[4] * np.sqrt(g.random(n)) * (1.6 if name == "g_lawn" else 1)
    b = np.stack([np.cos(a) * rr, np.sin(a) * rr, 0 * a - .008], 1); a2 = a + g.normal(0, .9, n); lean = g.uniform(.15, 1.0, n) * (1.0 if name != "g_dune" else .55); d = unit(np.stack([np.cos(a2) * lean, np.sin(a2) * lean, 0 * a + 1], 1)); ln = T[1] * g.uniform(.5, 1.15, n) * (.8, 1.1, .6, 1.)[var]
    vp._ribbons(m, b, d, ln, np.full(n, T[2] * (1, 1.7, 3)[lod]), T[3] * g.uniform(.4, 1.6, n), (3, 2, 1)[lod] if T[1] > .1 else (2, 1, 1)[lod], "leaf." + name, np.clip(g.normal(.45, .2, n), 0, 1), .0 * ln, g.random(n), False)
    for w in m.wind: w[:, 2] = w[:, 2] * 1.6
    if name in ("g_dune", "g_dry") and lod < 2:
        k = 4 if name == "g_dune" else 5; a = g.uniform(0, TAU, k); d = unit(np.stack([np.cos(a) * .22, np.sin(a) * .22, 0 * a + 1], 1)); st = shoot(g, d * 0, d, g.uniform(1.3, 1.8, k) * T[1], .0016, .0010, 6, .03, -.35, stiff=.12); tubes(m, st, 3, "leaf.seed", .5); j = np.repeat(np.arange(k), (16, 5)[lod]); p, tan, _, sw = st.at(j, g.uniform(.74, 1, len(j)))
        stamp(m, vm.leaf_card(.42, .1), p, vm.frames(unit(tan * .7 - .5 * Z + g.normal(0, .4, (len(j), 3))), g.normal(0, 1, (len(j), 3))), T[1] * (.048, .085)[lod], "leaf.seed", g.random(len(j)), sw, st.phase[j], .02)
    return m

def pit(name, var, lod):
    """Opening in the paving round a street tree: bowed soil inside a worn concrete rim; 1.3 m square or round."""
    g = np.random.default_rng([61, var]); m = Mesh(); n = (24, 14, 8)[lod]; a = np.linspace(0, TAU, n, endpoint=False); k = 4 if var % 2 else 2; sq = lambda r: np.stack([np.sign(np.cos(a)) * abs(np.cos(a)) ** (.5 if k == 4 else 1), np.sign(np.sin(a)) * abs(np.sin(a)) ** (.5 if k == 4 else 1)], 1) * r
    R0, R1 = (.62, .70, .55, .66)[var], .10; rows = [(sq(R0 + R1), -.06), (sq(R0 + R1), .035), (sq(R0), .038), (sq(R0), .0)]; v = np.concatenate([np.c_[p, np.full(n, z)] for p, z in rows]); j = np.arange(n); f = np.concatenate([np.stack([j + r * n, (j + 1) % n + r * n, (j + 1) % n + (r + 1) * n, j + (r + 1) * n], 1) for r in range(3)]); m.add(v, f, np.zeros(f.shape + (2,)), "pit.rim", .5, smooth=False)
    q = [sq(R0 * t) * (1 + .0 * t) for t in (1, .6, .25)]; h = [.012, .05, .09]; v = np.concatenate([np.c_[p, z + g.normal(0, .009, n)] for p, z in zip(q, h)] + [[[0, 0, .1]]]); f = np.concatenate([np.stack([j + r * n, (j + 1) % n + r * n, (j + 1) % n + (r + 1) * n, j + (r + 1) * n], 1) for r in range(2)] + [np.stack([j + 2 * n, (j + 1) % n + 2 * n, np.full(n, 3 * n), np.full(n, 3 * n)], 1)]); m.add(v, f, v[f][..., :2], "pit.soil", .5); return m

ROCKS = {"rock": ("boulder_01", "namaqualand_boulder_02", "namaqualand_boulder_05", "rock_07")}
def rock(name, var, lod):
    """Loose rock about 1 m across from a CC0 scan: welded, simplified, set on its flattest side a little in the ground."""
    import fast_simplification as fs, vegetation_scans as vs, trimesh
    i = ROCKS[name][var]; T_ = trimesh.load(f"{ROOT}/cache/nature/src/phm/{i}/{i}.gltf", force="mesh", process=False); v, f = np.asarray(T_.vertices, float), np.asarray(T_.faces); _, a, b = np.unique(np.round(v, 5), axis=0, return_index=True, return_inverse=True); v, f = v[a], b.ravel()[f]; f = f[(f[:, 0] != f[:, 1]) & (f[:, 1] != f[:, 2]) & (f[:, 0] != f[:, 2])]
    part = trimesh.Trimesh(v, f, process=False).split(only_watertight=False); q = max(part, key=lambda t: np.prod(np.ptp(t.vertices, axis=0))); v, f = np.asarray(q.vertices, np.float32), np.asarray(q.faces); n = (1600, 420, 90)[lod]; v, f = fs.simplify(v, f, 1 - n / len(f)) if len(f) > n else (v, f)
    v = np.stack([v[:, 0], -v[:, 2], v[:, 1]], 1); v = (v - (v.min(0) + v.max(0)) / 2) / np.ptp(v[:, :2], axis=0).max(); v[:, 2] -= v[:, 2].min() + np.ptp(v[:, 2]) * .16; m = Mesh(); m.add(v, f, np.zeros(f.shape + (2,)), "rock.scan", .5); return m

BUILD = {**{k: rock for k in ROCKS}, "tree_pit": pit, **{k: tree for k in S}, **{k: palm for k in PV}, "palm_sabal": fan_palm, "hedge": hedge, "opuntia": opuntia, **{k: tuft for k in ("g_lawn", "g_leaf", "g_rough", "g_dune", "g_dry", "g_tussock")}}

def occlusion(p, area, nrm):
    """Sky seen from each point through the plant itself: leaf area on a voxel grid, marched along 13 directions."""
    lo, hi = p.min(0), p.max(0); h = max(float((hi - lo).max()) / 40, .012); D = np.ceil((hi - lo) / h).astype(int) + 3; ix = ((p - lo) / h).astype(int) + 1; vol = np.zeros(D); np.add.at(vol, tuple(ix.T), area); vol /= h * h
    dirs = [np.array([0, 0, 1.])] + [np.array([math.cos(a) * math.cos(e), math.sin(a) * math.cos(e), math.sin(e)]) for e, k in ((.9, 5), (.3, 7)) for a in np.arange(k) * TAU / k + e]; tot = np.zeros(len(p)); ws = 0; O = []
    for d in dirs:
        t = np.zeros(len(p))
        for s in range(1, 26):
            q = np.floor((p - lo) / h + 1 + d * (s + .3)).astype(int); ok = ((q >= 0) & (q < D)).all(1)
            if not ok.any(): break
            t[ok] += vol[tuple(q[ok].T)]
        w = .35 + d[2]; tot += w * np.exp(-.42 * t); ws += w; O.append(np.exp(-.6 * t))
    fit = np.linalg.lstsq(np.c_[np.array(dirs), np.ones(len(dirs))], np.array(O), rcond=None)[0].T          # light that gets through from any direction d: fit[3] + fit[:3] . d
    return tot / ws, fit

def sides(p, uv, idx):
    """Per vertex: direction in which UV.x grows and half the blade's width, so the shader can keep far blades one pixel wide. int8 x 4: unit direction, sqrt(half width / .25 m)."""
    d, k = np.zeros((len(p), 3)), np.zeros(len(p)); T_ = idx.reshape(-1, 3)
    for a, b in ((0, 1), (1, 2), (2, 0)):
        i, j = T_[:, a], T_[:, b]; du = uv[j, 0] - uv[i, 0]; f = (abs(uv[i, 1] - uv[j, 1]) < 1e-4) & (abs(du) > .2); i, j = i[f], j[f]; h = (p[j] - p[i]) / du[f][:, None] / 2; o = T_[f, 3 - a - b]
        for q in (i, j): np.add.at(d, q, h); np.add.at(k, q, 1)
        e = k[o] == 0; np.add.at(d, o[e], h[e] * 1e-6)          # a tip has the direction of its blade and no width
    d[k > 0] /= k[k > 0, None]; n = np.linalg.norm(d, axis=1); w = np.where(k > 0, n, 0); return np.round(np.c_[d / np.maximum(n, 1e-12)[:, None], np.sqrt(np.clip(w / .25, 0, 1))] * 127).astype(np.int8)

def export(job):
    name, var, lod = job; A = BUILD[name](name, var, lod).arrays(); v = A["v"]; one = [x for x in A["slots"] if x.startswith("leaf.")][:1]
    if lod == 3 and one: A["mat"], A["slots"] = A["mat"] * 0, one          # a shadow needs one draw, not one per material
    fi = np.repeat(np.arange(len(A["sizes"])), A["sizes"]); st = np.r_[0, np.cumsum(A["sizes"])[:-1]]
    tri, tm = [], []; k0 = st; quad = A["sizes"] == 4; lp = np.arange(len(A["loops"]))
    t = np.concatenate([np.stack([k0, k0 + 1, k0 + 2], 1), np.stack([k0[quad], k0[quad] + 2, k0[quad] + 3], 1)]); tm = np.r_[A["mat"], A["mat"][quad]]; ts = np.r_[A["smooth"], A["smooth"][quad]]; L_ = A["loops"]
    e = np.cross(v[L_[t[:, 1]]] - v[L_[t[:, 0]]], v[L_[t[:, 2]]] - v[L_[t[:, 0]]]); ar = np.linalg.norm(e, axis=1) / 2; vn = np.zeros_like(v, float)
    for c in range(3): np.add.at(vn, L_[t[:, c]], e)
    vn = unit(vn + 1e-12); va = np.zeros(len(v)); [np.add.at(va, L_[t[:, c]], ar / 3) for c in range(3)]
    leafslot = np.array([s.split(".")[0] in ("twig", "leaf") for s in A["slots"]]); solid = np.zeros(len(v), bool); solid[L_[t[~leafslot[tm]].ravel()]] = True
    big = v[:, 2].max() > .9; cov = np.where(solid, .35, .45 if any(s.startswith("twig") for s in A["slots"]) else .8); ao, op = occlusion(v, va * cov, vn) if len(v) > 60 else (np.ones(len(v)), np.tile([0, 0, 0, 1.], (len(v), 1))); g = [name.startswith("g_")]; ao = np.clip(.10 + .90 * ao ** .8, .06, 1) if not g[0] else np.clip(.35 + .65 * v[:, 2] / max(v[:, 2].max(), .01), 0, 1)
    twig = np.zeros(len(v), bool); tw = np.array([s.startswith("twig") for s in A["slots"]]); twig[L_[t[tw[tm]].ravel()]] = True
    if twig.any():      # soft crown normal: away from the crown's middle axis, a little upward
        q = v[twig]; c = q.mean(0); c[2] = lerp(q[:, 2].min(), q[:, 2].max(), .35); ext = np.ptp(q, 0) / 2 + .05; so = unit(unit((q - c) / ext ** 1.0) * [1, 1, .8] + [0, 0, .25]); cn = vn[twig]; cn = cn * np.where((cn * so).sum(1, keepdims=True) < 0, -1, 1); vn[twig] = unit(so * .62 + cn * .48)
    parts, blob = [], b""; perm = lambda a: np.stack([a[:, 0], a[:, 2], -a[:, 1]], 1).astype("<f4")
    for s, nm in enumerate(A["slots"]):
        tt = t[tm == s]
        if not len(tt): continue
        cr = tt.ravel(); key = np.stack([L_[cr], *np.round(A["uv"][cr] * 4096).astype(int).T], 1); _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True); c = cr[first]; vi = L_[c]; idx = inv.reshape(-1, 3)[:, ::-1]
        col = np.stack([A["tone"][vi], ao[vi], np.clip(A["wind"][vi, 2] / .2, 0, 1), np.full(len(vi), 1. if nm.startswith("twig") else 0.)], 1); uv = A["uv"][c]; uv = np.stack([uv[:, 0], uv[:, 1] if nm.startswith("twig") else uv[:, 1]], 1)
        arr = [perm(v[vi]), perm(vn[vi]), uv.astype("<f4"), np.stack([A["wind"][vi, 0], A["wind"][vi, 1]], 1).astype("<f4"), col.astype("<f4"), idx.ravel().astype("<i4")]; side = nm.startswith("leaf.") and nm != "leaf.opuntia"; arr += [sides(arr[0], uv, idx)] if side else []; gets = not g[0] and nm.split(".")[0] in ("leaf", "twig") and nm != "leaf.opuntia"; arr += [np.round(np.c_[perm(op[vi][:, :3]), op[vi][:, 3]].clip(-1, 1) * 127).astype(np.int8)] if gets else []; blob += b"".join(a.tobytes() for a in arr); parts.append(dict(mat=nm, nv=len(vi), ni=idx.size, side=side, open=gets))
    H = json.dumps(dict(name=name, var=var, lod=lod, parts=parts, lo=perm(v.min(0)[None])[0].tolist(), hi=perm(v.max(0)[None])[0].tolist())).encode(); H += b" " * (-len(H) % 4)
    open(f"{OUT}/{name}_{var}_{lod}.bin", "wb").write(np.array([len(H)], "<i4").tobytes() + H + blob); return name, var, lod, int(len(t)), v.max(0).round(1).tolist(), round(float(ao[twig].mean() if twig.any() else ao.mean()), 2)

if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True); names = sys.argv[1:] or list(BUILD); jobs = [(n, v, l) for n in names for v in range(4) for l in range(5 if BUILD[n] in (palm, fan_palm) else 4 if BUILD[n] is tree else 3)]; R = {}
    with cf.ProcessPoolExecutor(4) as ex:
        for r in ex.map(export, jobs): r[2] < 3 and R.setdefault(r[0], []).append(r[3]); (r[1] == 0 and r[2] == 0) and print(r, flush=True)
    p = f"{OUT}/tris.json"; J = json.load(open(p)) if os.path.exists(p) else {}; J.update(R); json.dump(J, open(p, "w")); [print(k, [v[i:i + 3] for i in range(0, 12, 3)]) for k, v in R.items()]
