"""Weathering as thin decals (material "grime"): leaks under sills and air conditioners, rust, peeled paint, foot dirt, damp with salt, burst concrete, tyre marks on kerbs and barriers, stains round posts.

One quad each, 18 mm (kerbs 7 mm) in front of the surface, only in level 0. The picture is multiplied by the decal: no light is worked out again, one texture read, one draw call per tile.
Nothing is evenly spaced: how badly a house leaks, which window columns are at fault and which wall is patched are drawn once per house and wall; about one house in five is freshly painted and stays clean.
OFF unless P992_GRIME=1 while building: the walls draw their own water marks now (wallfn.inc: run_t) at no extra cost, and a multiplied quad a leak is drawn on top of the finished wall.
"""
import math
import os

import numpy as np
from shapely.geometry import Point

import wg_common as C
from grime_tex import CELLS

ON = os.environ.get("P992_GRIME", "0") == "1"
CELL = {n: i for i, n in enumerate(CELLS)}
OUT = .018
RENDER = np.array([.41, .38, .33])                                   # bare cement render, linear
OLD = [C.srgb(c) for c in ("e8d9b8", "9fc3c0", "d9a48f", "efe9dc", "b9c7b0", "c8b9a2")]      # an older coat


def fresh(seed):
    """The same draw as wall_fresh() in wallfn.inc: about one house in five was painted this year."""
    f = lambda x: x - math.floor(x)
    x, y = math.floor(seed * 97 + 1e-4), 2.2
    q = [f(x * .1031), f(y * .1031), f(x * .1031)]
    d = sum(a * (b + 33.33) for a, b in zip(q, (q[1], q[2], q[0])))
    q = [a + d for a in q]
    return f((q[0] + q[1]) * q[2]) <= .18


def uv(cell, crop=(0, 1), flip=False, v=(0, 1)):
    """Corners lower left, lower right, upper right, upper left. v: part of the cell from its lower edge."""
    k = CELL[cell]
    x, y = k % 4, k // 4
    a, b = (x + c * .996 + .002 for c in crop)
    if flip:
        a, b = (2 * x + 1 - q for q in (a, b))
    lo, hi = (y + 1 - (c * .996 + .002) for c in v)
    return np.array([[a, lo], [b, lo], [b, hi], [a, hi]]) / 4


def put(m, w, cell, u0, u1, v0, v1, k, under=None, crop=(0, 1), flip=False, d=OUT):
    """One decal on a wall. v0 may be a pair (left, right): the ground is not level. under: what the bare spots show as a share of the wall colour."""
    a, b = v0 if isinstance(v0, tuple) else (v0, v0)
    q = np.array([w.p(u0, a, d), w.p(u1, b, d), w.p(u1, v1, d), w.p(u0, v1, d)])[None]
    c = np.full(3, .5) if under is None else np.clip(np.asarray(under) / 2, .02, 1)
    m.quads("grime", q, uv=uv(cell, crop, flip), col=np.array([*c, min(max(k, 0), 1)]))


class Holes:
    """Rectangles of a wall that a decal must not cross: openings, ledges."""

    def __init__(self):
        self.r = []

    def add(self, u0, u1, v0, v1):
        self.r.append((u0, u1, v0, v1))

    def free(self, u0, u1, v0, v1):
        return not any(a < u1 and b > u0 and c < v1 and d > v0 for a, b, c, d in self.r)

    def under(self, u0, u1, v):
        """How far down from v the wall between u0 and u1 stays free."""
        return min([v - d for a, b, c, d in self.r if a < u1 and b > u0 and d <= v + .02] or [1e3])


def foot(K, h, p):
    """Pavement or ground at the wall, above the wall's zero."""
    g = K.g
    if not hasattr(K, "kerb_zone"):
        K.kerb_zone = C.Local(g.kerbed())
    k = float(g.kerb_h(p[None])[0]) if K.kerb_zone.contains(Point(p)) else 0.0
    return float(g.H(p)) + k - h.base


def wall(K, m, h, w, rows, top):
    """All decals of one near wall. Own random stream: the house itself is built exactly as without them."""
    if not ON or not h.near or w.L < 1.2 or h.style in ("glass", "shed", "canopy"):
        return
    r = C.rng(K.D["seed"], h.id, "grime", round(float(w.a[0]), 1), round(float(w.a[1]), 1))
    hr = C.rng(K.D["seed"], h.id, "leaky")
    leaky = float(np.clip(hr.gamma(2.2, .38), .1, 1.6))               # the same for all walls of the house
    worn = h.age * (.15 if fresh(h.seed) else 1.0)
    wet = float(np.clip(worn * leaky * (1.2 if w.n[1] > .3 else 1.0), 0, 1.1))      # north walls dry last
    painted = h.st.get("shops", True) is False                       # Wynwood warehouse: a mural may hang here
    L, col = w.L, np.maximum(h.wall, .03)
    H = Holes()
    ledge = .30 if h.style in ("deco", "apart") else .06
    for f, a, b, n, cw, hw, kind, v0, fh in rows:
        c = w.off + cw * (np.arange(n) + .5)
        for x in c:
            H.add(x - hw - .03, x + hw + .03, a - .07, b + (ledge if f else .10))
    front = w.front and w.hide <= 0
    if front and w.shop and rows and rows[0][0] == 0:
        H.add(0, L, rows[0][1], h.gh)                                # awnings and signs
    elif h.style == "shop" and front and h.n:
        H.add(0, L, h.gh - .33, h.gh - .07)
    if h.style == "garage":
        for f, a, b, n, cw, hw, kind, v0, fh in rows:                # rails of the decks stand 12 cm proud
            H.add(0, L, v0, a)
    lo = w.hide if w.hide > 0 else -1.0
    H.add(0, L, -50, lo)
    crown = top - (.70 if h.style == "deco" and front else .24 if h.style in ("apart", "shop") and h.par else .02)
    if h.style == "condo" and [q for q in rows if q[0]] and L > 6 and (w.front or L > 14):
        slabs(K, m, h, w, [q for q in rows if q[0]], r, worn, wet, col)
        H.add(0, L, h.gh - .3, crown)                                # behind the balconies nobody looks
    if crown < lo + .8:
        return
    leaks(m, h, w, rows, r, wet, H, painted)
    crest(m, h, w, r, wet, crown, H, painted)
    ground(K, m, h, w, rows, r, worn, wet, col, H, painted)
    if not painted:
        patches(m, h, w, r, worn, col, H, crown, lo)


def leaks(m, h, w, rows, r, wet, H, painted):
    """Under the sills. One bad gutter wets a whole column of windows, so columns and not single windows are drawn first."""
    cols = {}
    for f, a, b, n, cw, hw, kind, v0, fh in rows:
        if kind in ("shopfront", "lobby", "roller") or a - v0 < .3 or h.style == "garage":
            continue
        for i, x in enumerate(w.off + cw * (np.arange(n) + .5)):
            bad, last = cols.setdefault(round(float(x) * 2), [float(r.beta(.6, 1.5)), str(r.choice(CELLS[:4], p=[.34, .24, .24, .18]))])
            v = a - .07
            room = min(H.under(x - hw, x + hw, v), v)
            if room < .3 or r.random() > min(.95, wet * (.35 + 1.4 * bad)):
                continue
            q = last if r.random() < .55 else str(r.choice(CELLS[:4]))
            s = .5 * (r.random() ** 1.5)                             # not every leak is as wide as its sill
            c0 = 0 if q != "sill" or s < .15 else float(r.uniform(0, s))
            c1 = 1 if q != "sill" or s < .15 else c0 + 1 - s
            W = 2 * hw + .16
            put(m, w, q, x - W / 2 + W * c0, x - W / 2 + W * c1, v - min(room, float(r.uniform(.5, 1.1) + 1.3 * bad * wet)), v, .30 + .55 * wet * (.5 + bad) * r.uniform(.7, 1.2), crop=(c0, c1), flip=r.random() < .5)
    for x, a in getattr(w, "coolers", []):                           # they drip whatever the age of the paint
        v = a - .07
        W = float(r.uniform(.9, 1.5))
        put(m, w, "cooler", x - W / 2, x + W / 2, v - min(H.under(x - W * .5, x + W * .5, v), v, float(r.uniform(1.0, 2.6))), v, r.uniform(.6, 1.0), flip=r.random() < .5) if v > .5 else None
    n = r.poisson(.10 * w.L * wet * (.4 if painted else 1))          # brackets, old signs, cable hooks
    for _ in range(min(n, 5)):
        for _ in range(6):
            q = "rust" if r.random() < .7 else "rust_row"
            W, l = float(r.uniform(.5, .9)) if q == "rust" else float(r.uniform(.8, 1.5)), float(r.uniform(.5, 1.5))
            x, v = float(r.uniform(.4, max(w.L - .4, .5))), float(r.uniform(1.8, max(h.roof_z - h.base - .5, 2)))
            z = W * (.1 if q == "rust" else .45)
            if H.free(x - z, x + z, v - l, v) and x - z > 0 and x + z < w.L:
                c = (.5 - z / W, .5 + z / W)
                put(m, w, q, x - z, x + z, v - l, v, r.uniform(.45, 1.0), crop=c, flip=r.random() < .5)
                break


def crest(m, h, w, r, wet, crown, H, painted):
    """Tears under the parapet in groups, and now and then a drain that has overflowed for years."""
    x, on = float(r.uniform(-1.5, 1)), r.random() < .5
    while x < w.L - .5:
        l = float(r.uniform(1.6, 4.2))
        a, b = max(x, 0), min(x + l, w.L)
        if on and b - a > .5:
            v = min(H.under(a, b, crown), float(r.uniform(.45, .9) + 1.1 * wet * r.random()))
            if v > .25:
                put(m, w, "coping", a, b, crown - v, crown, (.25 + .65 * wet) * r.uniform(.6, 1.1) * (.6 if painted else 1), crop=((a - x) / l, (b - x) / l), flip=r.random() < .5)
        x += l * float(r.uniform(.7, 1.0))
        on = r.random() < (.35 + .6 * min(wet, 1) if on else .12 + .45 * min(wet, 1))
    for _ in range(r.poisson(.045 * w.L * wet)):
        for _ in range(8):
            W, l = float(r.uniform(1.5, 3.2)), float(min(r.uniform(1.8, 6.5), crown - .2))
            z = W * float(r.uniform(.17, .30))
            if z * 2 > w.L:
                continue
            c = float(r.uniform(z, w.L - z))
            l = min(l, H.under(c - z, c + z, crown))
            if l > 1.0:
                put(m, w, "gutter", c - z, c + z, crown - l, crown, r.uniform(.45, .95), crop=(.5 - z / W, .5 + z / W), flip=r.random() < .5)
                break


def ground(K, m, h, w, rows, r, worn, wet, col, H, painted):
    """Along the foot: splashed soil nearly everywhere but uneven, rising damp with a line of salt on some old walls."""
    if w.hide > 0 or h.z_min:
        return
    block = [(a, b, c, d) for a, b, c, d in H.r if c > -1 and c < 1.6]
    gz = lambda u: foot(K, h, w.a + w.t * u + w.n * .12)
    x = float(r.uniform(-1, .4))
    while x < w.L - .3:
        l = float(r.uniform(1.4, 4.4))
        a, b = max(x, 0.0), min(x + l, w.L)
        x += l * float(r.uniform(.62, 1.0)) + (float(r.uniform(.5, 3)) if r.random() < .3 else 0)
        if b - a < .4:
            continue
        damp = r.random() < .5 * wet
        ht = float(r.uniform(.55, 1.0) if not damp else r.uniform(.7, 1.5))
        z0, z1 = gz(a), gz(b)
        if not -1.2 < z0 < 1.5 or abs(z0 - z1) > .6:                 # a terrace or a bank stands there
            continue
        pieces = [(a, b)]
        t = max(z0, z1) + ht
        for u0, u1, v0, v1 in block:                                 # doors cut the strip, windows only lower it
            if v0 < max(z0, z1) + .35:
                pieces = [(p, q) for c, d in pieces for p, q in ((c, min(d, u0)), (max(c, u1), d)) if q - p > .15]
            elif u0 < b and u1 > a:
                t = min(t, v0)
        cell = "tide" if damp else "splash"
        k = (.35 + .6 * worn) * r.uniform(.6, 1.1) * (.7 if painted else 1)
        fl = r.random() < .5
        for p, q in pieces:
            c0, c1 = (p - a) / (b - a), (q - a) / (b - a)
            e = lambda u: z0 + (z1 - z0) * (u - a) / (b - a) - .01
            put(m, w, cell, p, q, (e(p), e(q)), t, k, under=RENDER / col, crop=(1 - c1, 1 - c0) if fl else (c0, c1), flip=fl)


def patches(m, h, w, r, worn, col, H, crown, lo):
    """Paint that comes off. Few and in groups: one wall of an old house may have three, the next none."""
    n = r.poisson(1.1 * worn ** 1.5 * min(w.L / 9, 2.2) * (2.2 if r.random() < .3 else .5))
    if not n:
        return
    c = float(r.uniform(0, w.L)), float(r.uniform(1, max(crown, 1.5)))
    for _ in range(min(n, 6)):
        for _ in range(9):
            W, l = float(r.gamma(3, .32)) + .35, 0
            l = W * float(r.uniform(.7, 1.3))
            x, v = c[0] + float(r.normal(0, 2.2)), c[1] + float(r.normal(0, 1.4))
            if x - W / 2 > .02 and x + W / 2 < w.L - .02 and v - l / 2 > max(lo, .3) and v + l / 2 < crown - .05 and H.free(x - W / 2, x + W / 2, v - l / 2, v + l / 2):
                u = RENDER * r.uniform(.8, 1.15) if r.random() < .62 else OLD[int(r.integers(len(OLD)))] * r.uniform(.75, .95)
                q = "peel" if r.random() < .72 else "peel_low" if r.random() < .7 else "spall"
                put(m, w, q, x - W / 2, x + W / 2, v - l / 2, v + l / 2, r.uniform(.8, 1.0), under=(RENDER * .8 if q == "spall" else u) / col, flip=r.random() < .5)
                break


def slabs(K, m, h, w, up, r, worn, wet, col):
    """Balconies of tall houses: tears down solid parapets, rust where a bar has burst the edge."""
    if int(h.seed * 4) != 1:
        return
    D = 1.5 + OUT
    for q in up:
        z = q[7]
        for _ in range(r.poisson(.09 * w.L * (.2 + wet))):
            l = float(r.uniform(1.4, 3.6))
            x = float(r.uniform(.2, max(w.L - l - .2, .25)))
            if x + l < w.L - .2:
                put(m, w, "coping", x, x + l, z - .1, z + .99, r.uniform(.35, .8), flip=r.random() < .5, d=D)
        if r.random() < .035 * w.L * worn:
            x = float(r.uniform(.2, max(w.L - 1.2, .25)))
            put(m, w, "spall", x, x + .9, z - .19, z + .62, .95, under=RENDER * .8 / col, flip=r.random() < .5, d=D)


# ------------------------------------------------------------ kerbs, barriers, posts
def strips(m, mat):
    """Faces of a swept profile: lists of (k, 4, 3) arrays from the foot up, the same k pieces in each; only the side that rises."""
    out, last = [], None
    for p in m.parts.get(mat, []):
        v, f = p[0], p[1]
        if len(v) % 4 or len(f) * 2 != len(v) or not len(v):
            last = None
            continue
        q = v.reshape(-1, 4, 3)
        if (q[:, 3, 2] - q[:, 0, 2]).mean() < -.005:
            last = None
            continue
        if last is not None and len(last[-1]) == len(q) and np.abs(last[-1][:, 2:, :2] - q[:, [1, 0], :2]).max() < .02:
            last.append(q)
        else:
            last = [q]
            out.append(last)
    return out


def swept(m, rows, i, cell, s0, s1, a0, a1, k, under=None, flip=False, d=.008):
    """Decal on piece i of a strip: s along (0 to 1), a up the profile in metres. Bent over the faces of the profile."""
    a, l = 0.0, a1 - a0
    for q in rows:
        p = q[i]
        t = float(np.linalg.norm((p[3] + p[2] - p[0] - p[1]) / 2))
        e0, e1 = max(a0, a), min(a1, a + t)
        if e1 - e0 > .004:
            n = np.cross(p[1] - p[0], p[3] - p[0])
            n = n / max(np.linalg.norm(n), 1e-9)
            at = lambda s, y: (p[0] * (1 - s) + p[1] * s) * (1 - y) + (p[3] * (1 - s) + p[2] * s) * y + n * d
            y0, y1 = (e0 - a) / t, (e1 - a) / t
            c = np.full(3, .5) if under is None else np.clip(np.asarray(under) / 2, .02, 1)
            m.quads("grime", np.array([at(s0, y0), at(s1, y0), at(s1, y1), at(s0, y1)])[None], uv=uv(cell, flip=flip, v=((e0 - a0) / l, (e1 - a0) / l)), col=np.array([*c, k]))
        a += t


def edges(m, r, out):
    """Kerbs and concrete barriers of a tile's mesh m, written to out. Tyre marks come in runs (a tight bend, a parking row), tears from the barrier's top likewise."""
    if not ON:
        return
    for mat in ("kerb", "barrier"):
        for rows in strips(m, mat):
            H = sum(float(np.linalg.norm(q[:, 3] + q[:, 2] - q[:, 0] - q[:, 1], axis=1).mean()) / 2 for q in rows)
            if mat == "barrier" and not .5 < H < 2.2 or mat == "kerb" and H < .1:
                continue
            L = np.linalg.norm(rows[0][:, 1] - rows[0][:, 0], axis=1)
            hot, end = r.random(), 0.0                               # how much happens here; drawn anew every few metres
            for i, l in enumerate(L):
                end -= l
                if end < 0:
                    hot, end = float(r.beta(.55, 1.3)), float(r.uniform(6, 30))
                if l < .5:
                    continue
                for _ in range(min(r.poisson(l * (.05 + .42 * hot)), 8)):
                    w = float(min(l, r.uniform(.7, 2.6) if mat == "kerb" else r.uniform(1.0, 3.4)))
                    s = float(r.uniform(0, 1 - w / l)) if l > w else 0.0
                    e, k, fl, u = s + w / l, float(r.uniform(.45, 1.0)), r.random() < .5, r.random()
                    if mat == "kerb":
                        if u < .62:
                            swept(out, rows, i, "scuff", s, e, 0, .16, k, flip=fl, d=.006)
                        elif u < .9:
                            swept(out, rows, i, "splash", s, e, 0, .15, k, flip=fl, d=.006)
                        else:
                            w = min(w, .55)
                            swept(out, rows, i, "peel_low", s, s + w / l, -.02, .19, k, under=(.62, .6, .56), flip=fl, d=.006)
                    elif u < .40:
                        swept(out, rows, i, "coping", s, e, H - float(r.uniform(.35, .85)), H - .01, k, flip=fl, d=.012)
                    elif u < .74:
                        swept(out, rows, i, "splash", s, e, .10, float(r.uniform(.5, .95)), k, flip=fl, d=.012)
                    elif u < .88:
                        c = float(r.uniform(.35, .7))
                        swept(out, rows, i, "scuff", s, e, c - .22, c + .22, k * .8, flip=fl, d=.012)
                    elif u < .95:
                        w = min(w, 1.1)
                        swept(out, rows, i, "rust_row" if r.random() < .5 else "rust", s, s + w / l, max(H - 1.0, .1), H - .03, k, flip=fl, d=.012)
                    else:
                        w = min(w, .8)
                        swept(out, rows, i, "spall", s, s + w / l, max(H - .75, .1), H - .02, .95, under=(.62, .6, .55), flip=fl, d=.012)


POSTS = ("lamp", "mast", "signal", "sign", "street_names", "hydrant", "bollard", "ped", "pay_station", "parking", "bike_rack", "meter", "utility", "utilbox", "news_boxes", "mailbox", "cabinet", "pole", "bin_", "guard_pipe")


def posts(G, inst, i, j, r, out, car, T=256):
    """Rust and dirt on the pavement round the foot of some posts. inst: the furniture list of a tile, engine axes from its corner."""
    if not ON:
        return
    for name, rows in inst.items():
        if not name.startswith("st_") or not any(name[3:].startswith(p) or name[3:].startswith("scan_" + p) for p in POSTS):
            continue
        for q in rows:
            x, y, z = i * T + q[0], -j * T - q[2], q[1]
            u, a, s = r.random(3)
            if u > .15 + .6 * (q[8] if len(q) > 8 else .4):
                continue
            s, a = .30 + .32 * s, a * math.tau
            p = np.array([x, y]) + np.array([[-1, -1], [1, -1], [1, 1], [-1, 1]]) @ np.array([[math.cos(a), math.sin(a)], [-math.sin(a), math.cos(a)]]) * s
            g = G.H(p)
            if np.ptp(g) > .09 or np.abs(G.kerb_h(p) + g - z).max() > .06 or any(car.distance(Point(c)) < .16 for c in p):      # not over a kerb, not on a ramp
                continue
            k = .4 + .55 * float(q[8] if len(q) > 8 else .4)
            out.quads("grime", np.c_[p, g + G.kerb_h(p) + .009][None], uv=uv("ground"), col=(.5, .5, .5, k))
