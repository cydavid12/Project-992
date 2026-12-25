"""Where the printed and painted things of Runtime/posters hang. Called by Runtime/places/miami/style.py while rt/worldgen builds the houses:
  props(G, K, PR)   once: the few free-standing billboards on the mainland;   dress(city, m, h, w, rows, lod, rk, wc, top)   one wall;   tile(city, m, i, j, lod)   posts, cabinets, shelters of a tile.
All flat quads in the tile's house mesh, three materials (bills, ink, bills_spill) = at most three draw calls a tile. Every choice comes from the house or the object, so a rebuild is identical and no other random choice moves.
P992_POSTERS=0 leaves everything out."""
import json, math, os, sys, zlib
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.normpath(os.path.join(HERE, "..", "..")); T = 256; ON = os.environ.get("P992_POSTERS", "1") != "0"
B = json.load(open(os.path.join(HERE, "bills.json"))); BY = {}
for _n in sorted(B): BY.setdefault(B[_n]["kind"], []).append(_n)
KIND = dict(poster=0, flyer=0, paper=0, board_s=1, tall=3, board=4, menu=5, banner=6, card=2)
# along the drive: to km, how thick paper, paint and stickers lie, who hangs a letting sign, share of empty shops
ZONES = [(3.5, "beach", .35, .15, .7, .02, .02), (8.8, "causeway", 0, .1, .2, 0, 0), (12.5, "downtown", .6, .5, 1., .06, .08), (17., "midtown", .9, .9, 1.2, .07, .10), (19.6, "wynwood", 1.6, 1.8, 2., .06, .06), (22., "midtown", 1., 1., 1.2, .08, .10), (25.2, "causeway", 0, .1, .2, 0, 0), (99., "collins", .3, .2, .7, .03, .04)]
KEYS = ("name", "paper", "paint", "stick", "let", "vacant")
_PR = None; _P = None

def path():
    """drive line x east, y north, one point every 5 m, and a search tree"""
    global _P
    if _P is None:
        from scipy.spatial import cKDTree
        L = np.array(json.load(open(os.path.join(ROOT, "Runtime", "director", "paths", "miami.json")))["line"]); p = np.c_[L[:, 0], -L[:, 2]]; _P = (p, cKDTree(p))
    return _P
def zone(p):
    d, i = path()[1].query(np.asarray(p, float)[:2]); km = i * .005; q = next(z for z in ZONES if km < z[0]); return dict(zip(KEYS, q[1:])), float(d), km, path()[0][i]
def rng(*k): return np.random.default_rng(zlib.crc32(repr(("posters",) + k).encode()))
def pick(g, kind): return BY[kind][int(g.integers(len(BY[kind])))]

def quad(m, P, name, g, wear, size, kind=None, nits=None):
    """P: four corners counter-clockwise from the lower left, seen from the front"""
    b = B[name]; u0, v0, u1, v1 = b["uv"]; ink = b["sheet"] == "ink"; k = (1 if b["kind"] == "sticker" else 0) if ink else KIND[b["kind"]] if kind is None else kind
    m.quads(b["sheet"], np.asarray(P)[None], uv=np.array([[u0, v1], [u1, v1], [u1, v0], [u0, v0]]), uv2=np.array([[[0, 0], [size[0], 0], size, [0, size[1]]]], float), col=(1, 1, 1, float(np.clip(wear, 0, 1))), c0=(k + .02 + .96 * float(g.random()), size[0], size[1], b["nits"] if nits is None else nits))
def buff(m, P, g, col, size): m.quads("ink", np.asarray(P)[None], uv2=np.array([[[0, 0], [size[0], 0], size, [0, size[1]]]], float), col=(*np.clip(col, 0, 1), .3), c0=(2.02 + .96 * float(g.random()), size[0], size[1], 0))
def turned(w, u, v, sw, sh, a, d):
    """corners of a piece on wall w, centre u, v, turned by a, d in front"""
    c, s = math.cos(a), math.sin(a); x = np.array([-sw, sw, sw, -sw]) / 2; y = np.array([-sh, -sh, sh, sh]) / 2; return w.p(u + x * c - y * s, v + x * s + y * c, d)

class Spots:
    """Free places on one wall: nothing over a window, nothing over what hangs there already."""
    def __init__(s, L, lo, hi, taken): s.L, s.lo, s.hi, s.t = L, lo, hi, list(taken)
    def free(s, r, pad=.04): return r[0] >= .12 and r[2] <= s.L - .12 and r[1] >= s.lo and r[3] <= s.hi and not any(r[0] < b[2] + pad and r[2] > b[0] - pad and r[1] < b[3] + pad and r[3] > b[1] - pad for b in s.t)
    def find(s, g, sw, sh, v0, v1, tries=9):
        for _ in range(tries):
            if s.L < sw + .3 or v1 < v0: return None
            u, v = g.uniform(.12, s.L - .12 - sw), g.uniform(v0, v1); r = (u, v, u + sw, v + sh)
            if s.free(r): return r
    def take(s, r): s.t.append(r); return r

def dress(city, m, h, w, rows, lod, rk, wc, top):
    if not ON or lod > 2 or w.L < 1.2 or w.hide > .6 or getattr(h, "z_min", 0) or h.style == "canopy": return
    mid = w.a + w.t * w.L / 2; z, dist, km, at = zone(mid)
    if dist > 90 or float((at - mid) @ w.n) < .12 * dist: return                                   # not beside the drive, or turned away from it
    seen = getattr(city, "seen", None); near = dist
    if seen is not None:
        r = seen.get(h.id, {}).get(str(w.k)); near = r[2] if r else 999.
    g = rng(h.id, w.k); taken = [(w.off + cw * (i + .5) - hw, a, w.off + cw * (i + .5) + hw, b) for f, a, b, n, cw, hw, kind, v0, fh in rows for i in range(n)]
    try: mu = city._mural_plan.get((h.id, int(w.k))) or {}                                          # Wynwood: the paintings of Runtime/facades/murals.py come first
    except AttributeError: mu = {}
    if mu.get("rect"): taken.append(tuple(mu["rect"]))
    taken += [tuple(s["rect"]) for s in mu.get("small", [])]
    low = max(0., h.foot - h.base); S = Spots(w.L, low, top - .15, taken); home = h.style in ("villa", "condo", "glass"); shop = next((r for r in rows if r[0] == 0 and r[6] == "shopfront"), None)
    # ---- large: a wallscape on a blank side wall, a cloth banner between two rows of windows. Seen from afar too, so on three levels
    if z["name"] in ("downtown", "midtown") and near < 160 and w.L > 16.5 and top > 10 and g.random() < .5:
        name = pick(g, "board"); bw, bh = B[name]["m"]; r = S.find(g, bw, bh, 5., max(5., min(top - bh - 1, 16)), 24)
        if r: S.take(r); w.box(m, "trim", r[0] - .1, r[2] + .1, r[1] - .1, r[3] + .1, 0, .16, np.array([.16, .16, .17, .5]), "lrtbf"); quad(m, w.rect(r[0], r[2], r[1], r[3], .18)[0], name, g, g.uniform(.1, .7), (bw, bh))
    if not home and near < 90 and w.L > 6 and g.random() < z["let"] + (.03 if shop else 0):
        name = pick(g, "banner") if g.random() < .6 else None; name = name if name else pick(g, "board_s"); k = 1. if B[name]["kind"] == "banner" else g.choice([1., 1.4, 1.9]); sw, sh = (q * k for q in B[name]["m"]); r = S.find(g, sw, sh, max(2.5, low), min(top - sh - .2, 7.5), 20)
        if r and lod < 2: S.take(r); d = .035 if k > 1 or B[name]["kind"] == "board_s" else .025; quad(m, w.rect(r[0], r[2], r[1], r[3], d)[0], name, g, g.uniform(.1, .9), (sw, sh)); w.box(m, "trim", r[0], r[2], r[1], r[3], 0, d - .006, np.array([.5, .5, .48, .5]), "lrtb") if B[name]["kind"] == "board_s" else None
    if lod > 0 or near > 75: return
    if shop: glass(city, m, h, w, shop, g, z, near, S)
    if near > 60: return
    busy = 0. if h.style in ("villa",) else .25 if home else 1.
    # ---- paste-ups: one bill several times side by side, or a ragged patchwork of layers
    if g.random() < .30 * z["paper"] * busy and w.L > 2.4:
        one = pick(g, "poster"); same = g.random() < .55; n = int(g.integers(2, 8)); two = g.random() < .25; u = g.uniform(.2, max(.21, w.L - .65 * n - .2)); v = max(low + .55, .75) + g.uniform(0, .35); sw, sh = B[one]["m"]; old = g.uniform(.1, 1)
        for j in range(1 + two):
            for i in range(n):
                name = one if same else pick(g, "poster"); r = (u + i * (sw + .01) + g.normal(0, .008), v + j * (sh + .01) + g.normal(0, .01)); r = (*r, r[0] + sw, r[1] + sh)
                if not S.free(r, -.02) or g.random() < .06: continue
                quad(m, turned(w, (r[0] + r[2]) / 2, (r[1] + r[3]) / 2, sw, sh, g.normal(0, .012), .013), name, g, np.clip(old + g.normal(0, .2), .05, 1), (sw, sh))
                if g.random() < .16 and near < 30: f = pick(g, "flyer"); fw, fh = B[f]["m"]; quad(m, turned(w, r[0] + g.uniform(.15, .45), r[1] + g.uniform(.2, .7), fw, fh, g.normal(0, .06), .018), f, g, g.uniform(.1, .8), (fw, fh))
        S.take((u, v, u + n * (sw + .01), v + (1 + two) * sh))
    # ---- single sheets and small boards
    if near < 32:
        for _ in range(int(g.poisson(.5 * z["paper"] * busy))):
            f = pick(g, "flyer"); fw, fh = B[f]["m"]; r = S.find(g, fw, fh, low + 1.1, low + 1.75)
            if r: S.take(r); quad(m, turned(w, r[0] + fw / 2, r[1] + fh / 2, fw, fh, g.normal(0, .03), .013), f, g, g.random(), (fw, fh))
        if g.random() < .10 * busy: f = ("l_camera", "l_tow", "l_valet", "l_hire")[int(g.integers(4))]; sw, sh = (q * .52 for q in B[f]["m"]); r = S.find(g, sw, sh, low + 1.7, low + 2.3); r and (S.take(r), quad(m, w.rect(r[0], r[2], r[1], r[3], .02)[0], f, g, g.random(), (sw, sh)))
    # ---- paint: tags, now and then rolled over with a colour that nearly matches, sometimes a throw-up
    for _ in range(int(g.poisson(.75 * z["paint"] * busy * min(1.6, w.L / 9)))):
        t = pick(g, "tag"); k = float(g.uniform(.55, 1.35)); sw, sh = (q * k for q in B[t]["m"]); r = S.find(g, sw, sh, low + .35, low + 1.5, 5)
        if not r: continue
        if g.random() < .30: x, y = r[0] - .15, r[1] - .05; q = (max(.13, x), y, min(w.L - .13, r[2] + .2), r[3] + .1); S.free(q, 0) and buff(m, w.rect(q[0], q[2], q[1], q[3], .009)[0], g, np.asarray(h.wall[:3]) * g.uniform(.72, 1.12) * (1 + g.normal(0, .03, 3)), (q[2] - q[0], q[3] - q[1])); S.take(q); r = r if g.random() < .5 else None
        if r: S.take(r); quad(m, turned(w, (r[0] + r[2]) / 2, (r[1] + r[3]) / 2, sw, sh, g.normal(0, .05), .015), t, g, g.uniform(0, .9), (sw, sh))
    if z["paint"] > .8 and g.random() < .10 * z["paint"]:
        t = pick(g, "throw"); k = float(g.uniform(.8, 1.15)); sw, sh = (q * k for q in B[t]["m"]); r = S.find(g, sw, sh, low + .2, low + .9)
        if r: S.take(r); quad(m, w.rect(r[0], r[2], r[1], r[3], .014)[0], t, g, g.uniform(0, .7), (sw, sh))

FOOD = {1: None, 2: "m_cuban", 3: "m_brunch", 4: "m_chalk", 5: "m_pizza", 10: "m_brunch", 11: "m_sea"}      # room of the shop window -> its card
def glass(city, m, h, w, row, g, z, near, S):
    """What sticks on the shop windows and hangs on the piers between them. The pane lies .208 m back, its bars .175 m."""
    f, a, b, n, cw, hw, kind, v0, fh = row; c = w.off + cw * (np.arange(n) + .5); W = 2 * hw; kb = max(2, int(round(W / 1.35))); lw = W / kb; D = -.2; lights = lambda i: [(c[i] - hw + lw * j + .07, c[i] - hw + lw * (j + 1) - .07) for j in range(kb)]
    def put(name, u, v, k=1., wear=.2, d=D, **o): sw, sh = (q * k for q in B[name]["m"]); quad(m, w.rect(u - sw / 2, u + sw / 2, v - sh / 2, v + sh / 2, d)[0], name, g, wear, (sw, sh), **o)
    for t in city.tenants(h, w, n):
        i0, nb, room = t[:3]; L = [q for i in range(i0, i0 + nb) for q in lights(i)]; ua, ub = L[0]; door = (ua + ub) / 2
        if g.random() < z["vacant"]:                                                                   # empty: brown paper inside the glass, one sheet hangs, a letting sign
            for x0, x1 in L:
                if g.random() < .93: name = "p_kraft" if g.random() < .7 else "p_news"; v1 = min(b, 2.2) - g.uniform(0, .5) * (g.random() < .3); quad(m, w.rect(x0, x1, a + .46, v1, D)[0], name, g, g.uniform(.2, .9), (x1 - x0, v1 - a - .46), kind=2)
            i = int(g.integers(len(L))); q = ("l_lease", "l_seal", "l_rent")[int(g.integers(3))]; x0, x1 = L[i]; put(q, (x0 + x1) / 2, a + 1.55, min(1.1, (x1 - x0) / .92), g.uniform(.1, .6), D + .012); continue
        if near > 45: continue
        put(("c_open", "c_open", "c_back", "c_closed")[int(g.integers(4))], door + g.normal(0, .06), a + 1.5, .9, kind=2); put("c_hours" if g.random() < .75 else "c_noshirt", ua + .2, a + 1.12, .85, kind=2)
        for _ in range(int(g.integers(0, 6) * min(1., z["stick"]))): s = pick(g, "sticker"); sw, sh = B[s]["m"]; quad(m, turned(w, g.uniform(ua + .1, ub - .1), a + g.uniform(.62, 1.0), sw, sh, g.normal(0, .12), D), s, g, g.random(), (sw, sh))
        for x0, x1 in L[1:]:                                                                           # notices, a sale, gig posters behind the glass; most panes stay clear
            q = g.random()
            if q < .07: put("c_sale", (x0 + x1) / 2, a + 1.5, 2.6, kind=2)
            elif q < .07 + .10 * z["paper"]: put(pick(g, "poster"), x0 + .34 if x1 - x0 > .7 else (x0 + x1) / 2, a + 1.1, .9, .1, kind=2)
            elif q < .14 + .14 * z["paper"]: put(pick(g, "flyer"), x0 + .16, a + 1.35 + g.normal(0, .1), 1., .1, kind=2)
        name = FOOD.get(room, 0)
        if name and g.random() < .8:
            if room in (3, 4, 11) and g.random() < .5: name = ("m_sea", "m_drinks", "m_brunch")[int(g.integers(3))]
            u = c[i0] - hw - (cw - W) / 2; sw, sh = (q * .84 for q in B[name]["m"])
            if u > .3 and cw - W > sw + .04: w.box(m, "trim", u - sw / 2 - .025, u + sw / 2 + .025, 1.24, 1.32 + sh, 0, .05, np.array([.10, .09, .08, .4]), "lrtbf"); quad(m, w.rect(u - sw / 2, u + sw / 2, 1.265, 1.265 + sh, .062)[0], name, g, .1, (sw, sh)); S.take((u - sw / 2, 1.2, u + sw / 2, 1.9))
    for i in range(n + 1):                                                                             # the piers: a sheet or a few stickers at eye height
        u = w.off + cw * i; u = u if 0 < i < n else (.13 if i == 0 else w.L - .13)
        if 0 < i < n and near < 30 and g.random() < .22 * z["paper"]: f_ = pick(g, "flyer"); sw, sh = B[f_]["m"]; r = (u - sw / 2, 1.3, u + sw / 2, 1.3 + sh); S.free(r, .01) and (S.take(r), quad(m, turned(w, u + g.normal(0, .02), 1.3 + sh / 2 + g.normal(0, .05), sw, sh, g.normal(0, .04), .013), f_, g, g.random(), (sw, sh)))

# ---------------------------------------------------------------- street furniture: (asset name begins with, radius at height v, share of posts that carry something)
POSTS = [("lamp_led", lambda v: .1 - .0052 * (v - .4)), ("lamp_acorn", lambda v: .085 if v < 1 else .066), ("lamp_cobra", lambda v: .105 - .0054 * v), ("lamp_double", lambda v: .13 - .0065 * v), ("signal_mast", lambda v: .184 - .006 * v), ("signal_ped_post", lambda v: .055)]
def frame(it):
    """local furniture axes (x left of the reader, y front, z up) -> world, with the lean the engine gives the object"""
    a, p, yaw, c = it; q, r = (c[4], c[5]) if len(c) > 5 else (0, 0); s, k = math.sin, math.cos
    R = np.array([[k(yaw), 0, s(yaw)], [0, 1, 0], [-s(yaw), 0, k(yaw)]]) @ np.array([[1, 0, 0], [0, k(q), -s(q)], [0, s(q), k(q)]]) @ np.array([[k(r), -s(r), 0], [s(r), k(r), 0], [0, 0, 1]])
    def f(P): P = np.asarray(P, float); g = np.stack([P[..., 0], P[..., 2], -P[..., 1]], -1) @ R.T; return np.stack([g[..., 0], -g[..., 2], g[..., 1]], -1) + np.asarray(p, float)
    return f
def flat(F, c, x, z, sw, sh, a=0.): u, v = np.array([-sw, sw, sw, -sw]) / 2, np.array([-sh, -sh, sh, sh]) / 2; k, s = math.cos(a), math.sin(a); c, x, z = (np.asarray(q, float) for q in (c, x, z)); return F(c + (u * k - v * s)[:, None] * x + (u * s + v * k)[:, None] * z)
def wrapped(m, F, name, g, rad, v, th, wear):
    """a sheet round a post, in strips; not wider than half the way round"""
    b = B[name]; sw, sh = b["m"]; sw, sh = (sw, sh) if sw < 2.8 * rad else (2.8 * rad, sh * 2.8 * rad / sw); r = rad + .007; n = max(1, int(math.ceil(sw / r / .6))); u0, v0, u1, v1 = b["uv"]; k = (1 if b["kind"] == "sticker" else 0) + .02 + .96 * float(g.random())
    for i in range(n):
        f0, f1 = i / n, (i + 1) / n; t0, t1 = th + (f0 - .5) * sw / r, th + (f1 - .5) * sw / r; r2 = r / math.cos((t1 - t0) / 2) ** .5; q = [(r2 * math.cos(t), r2 * math.sin(t), y) for t, y in ((t0, v), (t1, v), (t1, v + sh), (t0, v + sh))]
        m.quads(b["sheet"], F(q)[None], uv=np.array([[u0 + (u1 - u0) * f, y] for f, y in ((f0, v1), (f1, v1), (f1, v0), (f0, v0))]), uv2=np.array([[[f0 * sw, 0], [f1 * sw, 0], [f1 * sw, sh], [f0 * sw, sh]]]), col=(1, 1, 1, wear), c0=(k, sw, sh, 0.))
def scanned(PR, a, c):
    """true when wg_props puts a scan of another shape in place of this object"""
    S = getattr(sys.modules.get("wg_props"), "SCANS", {}).get(a)
    if not S: return False
    q = S[int(c[1] * 997) % len(S)][1]; return (c[1] * 31) % 1 < q.get("mix_by_place", {}).get(PR.G.D["slug"], q["mix"])

def tile(city, m, i, j, lod):
    if not ON or _PR is None or lod > 2: return
    cells = getattr(city, "cells", None); no = np.zeros((16, 16), bool); both = None if cells is None else cells.get("ground", no) | cells.get("deck", no)
    for it in _PR.by.get((i, j), []):
        a, p, yaw, c = it; big = a.startswith("billboard")
        if not (big or lod == 0 or lod == 1 and a == "bus_shelter"): continue
        if cells is not None and not both[int(-p[1] // 16) % 16, int(p[0] // 16) % 16]: continue          # rt/worldgen leaves this one out: the camera never sees it
        z, dist, km, at = zone(p); g = rng("item", a, round(p[0], 1), round(p[1], 1))
        if dist > (400 if big else 80): continue
        F = frame(it)
        if big: name = c[6] if len(c) > 6 else pick(g, "board"); quad(m, flat(F, (0, .295, 11.5), (-1, 0, 0), (0, 0, 1), 14.62, 4.32), name, g, g.uniform(.1, .7), B[name]["m"]); continue
        if a == "bus_shelter":
            names = [pick(g, "tall") for _ in (0, 1)]; w8 = g.uniform(.05, .5); X = 2.1
            for name, x, sx in zip(names, (X - .021, X - .179), (1, -1)): quad(m, flat(F, (x, -.1, 1.25), (0, sx, 0), (0, 0, 1), 1.215, 1.815), name, g, w8, (1.215, 1.815))
            if lod: continue
            for x, sx in ((X - .01, 1), (X - .19, -1)): col = (1., .93, .84, 1.); P = F([(x, -.1 - sx * 1.5, .035), (x + sx * 2.6, -.1 - sx * 1.5, .035), (x + sx * 2.6, -.1 + sx * 1.5, .035), (x, -.1 + sx * 1.5, .035)]); m.quads("bills_spill", P[None], uv=np.array([[0, 0], [0, 1], [1, 1], [1, 0]]), col=col, c0=(0, 3., 2.6, 26.))
            if g.random() < .5 * z["paint"]: t = pick(g, "tag"); k = .6; quad(m, flat(F, (-.7 + g.uniform(-.1, .9), -.677, 1.25), (-1, 0, 0), (0, 0, 1), 1.5 * k, .75 * k), t, g, g.random(), (1.5 * k, .75 * k))
            [quad(m, flat(F, (g.uniform(-1.8, 1.4), -.676, g.uniform(.7, 1.9)), (-1, 0, 0), (0, 0, 1), *B[s]["m"], g.normal(0, .2)), s, g, g.random(), B[s]["m"]) for s in (pick(g, "sticker") for _ in range(int(g.poisson(1.5 * z["stick"]))))]; continue
        if dist > 40: continue
        q = next((r for n, r in POSTS if a.startswith(n)), None)
        if q:
            for _ in range(int(g.poisson(2.2 * z["stick"]))): v = g.uniform(1.0, 2.15); wrapped(m, F, pick(g, "sticker"), g, q(v), v, g.uniform(0, 6.28), g.random())
            if q(1.4) > .06 and g.random() < .35 * z["paper"]: v = g.uniform(1.15, 1.6); wrapped(m, F, pick(g, "flyer"), g, q(v), v, math.pi / 2 + g.choice([0, math.pi]) + g.normal(0, .5), g.uniform(.2, 1))
            continue
        box = dict(cabinet=(.56, .34, .30, 1.70), cabinet_small=(.31, .2, .28, 1.15), mailbox=(.28, .27, .4, 1.0), pay_station=(.18, .13, .2, 1.4), news_boxes=(.68, .2, .55, 1.06)).get(a)
        if not box or scanned(_PR, a, c): continue
        hx, hy, z0, z1 = box; sides = [((-hx - .007, 0), (0, -1, 0), hy), ((hx + .007, 0), (0, 1, 0), hy)] + ([((0, hy + .007), (-1, 0, 0), hx)] if a.startswith("cabinet") else [])      # the back has a door with handle and vents; of the others only the plain ends
        for (cx, cy), ax, half in sides:
            for _ in range(int(g.poisson(1.6 * z["stick"] * half / .34))): s = pick(g, "sticker"); sw, sh = B[s]["m"]; o = g.uniform(-half + sw / 2, half - sw / 2); quad(m, flat(F, (cx + ax[0] * o, cy + ax[1] * o, g.uniform(z0 + sh, z1 - sh)), ax, (0, 0, 1), sw, sh, g.normal(0, .15)), s, g, g.random(), (sw, sh))
            if half > .3 and g.random() < .45 * z["paint"]: t = pick(g, "tag"); sw = min(1.9 * half, 1.); quad(m, flat(F, (cx * 1.004, cy * 1.004, (z0 + z1) / 2 + g.normal(0, .12)), ax, (0, 0, 1), sw, sw / 2, g.normal(0, .06)), t, g, g.random(), (sw, sw / 2))

def props(G, K, PR):
    """Free-standing billboards: the City of Miami has them, Miami Beach forbids them. At most eight, a pole in open ground beside the drive between downtown and the Julia Tuttle Causeway, face to the traffic, clear of houses."""
    global _PR; _PR = PR
    if not ON or "billboard" not in sys.modules["wg_props"].INFO: return
    p, _ = path(); last = -9e9; deck = list(BY["board"]); g = rng("billboards"); g.shuffle(deck); n = 0
    for i in range(int(8900 / 5), int(22000 / 5), 3):
        if i * 5 - last < 420 or n >= 8: continue
        h = p[min(i + 3, len(p) - 1)] - p[i - 3]; h = h / max(np.hypot(*h), 1e-6); rt = np.array([h[1], -h[0]])
        for off in (9., 12., 15., 19., 24., -13., -17., -22.):
            q = p[i] + rt * off
            if not PR.ok(q, .7, .8, .9): continue
            if min(PR.house(q + s * rt * k) for s in (-1, 1) for k in (3.7, 7.4)) < .6 or PR.house(q) < 8.2: continue      # the board is 15 m wide and starts 9 m up
            name = deck[n % len(deck)]; d = -h; PR.put("billboard", q, d, g, .7, lean=.05); a, P, yaw, c = PR.items[-1]; PR.items[-1] = (a, P, yaw - math.copysign(.10, off), c); PR.by.setdefault((math.floor(P[0] / T), math.floor(-P[1] / T)), []).append(PR.items[-1]); last = i * 5; n += 1; break
    print("billboards", n)
