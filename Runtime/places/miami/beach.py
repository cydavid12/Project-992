"""South Beach along the drive, km 0 to 3.5: the houses that rt/facades does not replace (east side, South of Fifth, 5th Street, upper volumes that stand
behind a hand-finished front) become stepped Art Deco instead of plain slabs with punched holes. Called by style.py; geometry goes into worldgen's own
materials (wall, trim, pane)
plus one of its own, "keystone" (cut coral stone, the stone of the district's portals and bases; Poly Haven scan, CC0): one more surface in the tiles of the beach.

Three kinds, chosen by the house id: stream (one long eyebrow a floor that runs round the corners), band (sill and head lines), rib (paired eyebrows,
pilasters and a stepped parapet). All get a coloured foot, stripes and a coping; curved walls get ribbon windows.
"""
import json
import math
import os
import zlib

import numpy as np
from shapely.geometry import LineString, Point, Polygon
from shapely.geometry.polygon import orient

HERE = os.path.dirname(os.path.abspath(__file__))
KM = (0.0, 3500.0)
REACH = 135.0
WEST = 2100.0                                                             # nothing on the islands

# body, accent: sets as they are painted there, sun-bleached. Every third small house is white; long blocks are pale
SETS = [("fbf8f0", "93c4c0"), ("f3c5bb", "7fb5a8"), ("c2e0d1", "e3a585"), ("f5e2a8", "86aecb"), ("fbf8f0", "e2a08a"), ("bfd8e8", "efd59a"), ("f4cfab", "93b8ac"), ("f7ecd4", "d98f74"), ("dcd2e8", "9486bd"), ("fbf8f0", "7ea6c6"), ("e3ebc8", "85ad80")]
PALE = [0, 4, 7, 9, 3]
PASTEL = [q[0] for q in SETS]
CONDO = ["fbf8f1", "f8f4e9", "f6eeda", "eef2f2"]
LOOK = {"1c0d36c2": 1, "3298db7b": 3}                                    # the two corner houses at km 2.2 stand face to face: pink with sea green, butter with blue
SHOPS = ("1c0d36c2", "3298db7b")
_b = dict(fh=3.05, gh=3.6, sill=.85, h=1.38, par=.8, age=(.08, .42), pitched=0.0, wall=PASTEL, shops=False, mat="wall", reveal=.30)
STYLES = {
    "beach_stream": dict(_b, bay=2.75, w=2.15, frame="slider3"),
    "beach_band": dict(_b, bay=2.5, w=1.6, frame="slider"),
    "beach_rib": dict(_b, bay=2.35, w=1.4, h=1.5, sill=.78, frame="casement"),
    "beach_condo": dict(fh=3.0, gh=4.6, bay=3.9, w=3.1, h=2.35, sill=.05, wall=CONDO, par=1.2, reveal=.34, frame="slider3", age=(.03, .25)),
}
for _k in ("stream", "band", "rib"):
    STYLES["beach_%s_shop" % _k] = dict(STYLES["beach_" + _k], shops=True, gh=4.0)
    STYLES["beach_%s_here" % _k] = dict(STYLES["beach_%s_shop" % _k])      # shops on a street that the district does not list as a shopping street
REACH_SHOP = 48.0
HERE_KM = (1560.0, 2700.0)                                                # Ocean Drive south of 5th Street, South Pointe Drive
SHOP_STREETS = ("5th Street", "Collins Avenue", "Washington Avenue", "Alton Road")
_LINE = _FRONTS = _SOUTH = None


def srgb(h):
    c = np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)]) / 255.0
    return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)


def line():
    global _LINE
    if _LINE is None:
        p = json.load(open(os.path.join(HERE, "..", "..", "director", "paths", "miami.json")))
        a, b = (int(k / p["step_m"]) for k in KM)
        _LINE = LineString([(q[0], -q[2]) for q in p["line"][a:b + 1]])
    return _LINE


def fronts():
    """Colours of the hand-finished fronts by house id (written by rt/facades), for the upper volumes behind them."""
    global _FRONTS
    if _FRONTS is None:
        f = os.path.join(HERE, "..", "..", "facades", "replace_miami.json")
        _FRONTS = json.load(open(f)).get("paint", {}) if os.path.exists(f) else {}
    return _FRONTS


def south():
    global _SOUTH
    if _SOUTH is None:
        q = np.asarray(line().coords)
        _SOUTH = LineString(q[int(HERE_KM[0] / 5):int(HERE_KM[1] / 5)])
    return _SOUTH


def faces(city, h, w):
    """A long side within sight of the drive is a front (portal, canopy, balconies) even behind a wide verge, and carries the shops of a "_here" house."""
    if not h.n and not getattr(h, "z_min", 0) and h.gh > 3.9 and h.st["h"] < 2 and not h.st.get("shops"):      # a pavilion of one high storey: tall windows, not house windows lost in the wall. Here and not in finish: it works on a kept city too
        h.st.update(sill=.55, h=min(2.7, h.gh - 1.5), w=1.95, bay=min(h.st["bay"], 2.75), frame="casement")
    if w.hide > 0 or w.L < 4.5 or getattr(h, "z_min", 0) or line().distance(h.poly) > REACH_SHOP:
        return
    m = w.a + w.t * w.L / 2 + w.n * .3
    c = line().interpolate(line().project(Point(m)))
    v = np.array([c.x, c.y]) - m
    d = float(np.hypot(*v))
    if d > REACH_SHOP + 12 or float(v @ w.n) < .3 * d:
        return
    ray = LineString([m, c])
    if any(city.houses[i] is not h and h.id.split("#")[0] != city.houses[i].id.split("#")[0] and city.houses[i].poly.intersects(ray) for i in city.tree.query(ray)):
        return
    w.front = True
    if h.st.get("here"):
        w.shop = True
        w.sname = getattr(w, "sname", None)


for _k in STYLES:
    STYLES[_k]["faces"] = True          # only a mark, and what tells our houses apart (ours): the city is kept in a pickle, which holds no functions; style.faces is called
for _k in ("stream", "band", "rib"):
    STYLES["beach_%s_here" % _k]["here"] = True


def number(h):
    return sum(map(ord, h.id.split("#")[0]))


def pick(h):
    """Kind from the id alone, so that every volume of a house agrees and a rebuild is identical."""
    return ("stream", "band", "rib")[sum(map(ord, h.id.split("#")[0])) % 3]


def classify(city, h):
    if h.kind in ("roof", "shelter", "carport", "parking") or h.area < 45 or h.c[0] < WEST or line().distance(h.poly) > REACH:
        return None
    if h.H - (getattr(h, "z_min", 0) or 0) > 26:
        return "condo", "beach_condo"
    if getattr(h, "z_min", 0):
        return "masonry", "beach_" + pick(h)
    if h.on_shop_street and h.street in SHOP_STREETS:
        return "masonry", "beach_" + pick(h) + "_shop"
    here = (number(h) % 5 < 3 or h.id[:8] in SHOPS) and h.area > 150 and south().distance(h.poly) < 40
    return "masonry", "beach_" + pick(h) + ("_here" if here else "")


def ours(h):
    return bool(h.st.get("faces"))          # a mark, not "is PASTEL": the city comes back from its pickle with copies of all lists, and every ledge, portal and coping was lost there


def finish(city, h):
    if not ours(h):
        return
    n = sum(map(ord, h.id.split("#")[0]))
    q = SETS[PALE[n % len(PALE)] if h.style == "condo" else LOOK.get(h.id[:8], zlib.crc32(h.id.split("#")[0].encode()) % len(SETS))]
    if h.style != "condo":
        h.wall = (srgb(q[0]) * .72 + np.array([.80, .77, .70]) * .28) * .92      # bleached by the sun: a quarter chalk
    h.accent = srgb(q[1]) * .95
    if h.st.get("shops") and h.n == 1 and h.gh < 3.2:                     # a shop floor is higher than the flats above it
        g = min(3.3, h.gh + h.fh - 2.6)
        h.gh, h.fh = g, h.gh + h.fh - g
    h.trim = srgb("f7f5ee") * .95
    p = fronts().get(h.id.split("#")[0])
    if p:
        h.wall, h.trim, h.accent = (srgb(c.lstrip("#")) * .94 for c in p)


def corners(city, h):
    """{side: (left, right)}: how far a ledge of depth 1 runs past each end so that it meets the next side's ledge (negative in inner corners); None = it ends there."""
    if not hasattr(h, "_mitre"):
        W = {w.k: w for w in city.walls(h)}
        n = len(h.poly.exterior.coords) - 1

        def at(a, b):
            if a is None or b is None or a.hide > 0 or b.hide > 0:
                return None
            t = math.atan2(a.t[0] * b.t[1] - a.t[1] * b.t[0], float(a.t @ b.t))
            return math.tan(np.clip(t, -1.9, 1.9) / 2)
        h._mitre = {k: (at(W.get((k - 1) % n), W[k]), at(W[k], W.get((k + 1) % n))) for k in W}
        h._turn = {k: tuple(9.0 if v is None else abs(v) for v in q) for k, q in h._mitre.items()}
    return h._mitre


def ledge(m, w, ends, v0, v1, d, col, c0=None, under=True, mat="wall"):
    """Shelf along the whole side, mitred with its neighbours: front, top, underside, and a cap where it ends."""
    L, P = w.L, w.p
    a, b = (0.0 if e is None else e * d for e in ends)
    if L + a + b < .02:
        return
    u0, u1 = -a, L + b
    q = [[P(u0, v0, d), P(u1, v0, d), P(u1, v1, d), P(u0, v1, d)], [P(u0, v1, d), P(u1, v1, d), P(L, v1, 0), P(0, v1, 0)]]
    uv = [[[u0, v0], [u1, v0], [u1, v1], [u0, v1]], [[u0, 0], [u1, 0], [L, d], [0, d]]]
    if under:
        q.append([P(0, v0, 0), P(L, v0, 0), P(u1, v0, d), P(u0, v0, d)])
        uv.append([[0, 0], [L, 0], [u1, d], [u0, d]])
    if ends[0] is None:
        q.append([P(0, v0, 0), P(0, v0, d), P(0, v1, d), P(0, v1, 0)])
        uv.append([[0, v0], [d, v0], [d, v1], [0, v1]])
    if ends[1] is None:
        q.append([P(L, v0, d), P(L, v0, 0), P(L, v1, 0), P(L, v1, d)])
        uv.append([[0, v0], [d, v0], [d, v1], [0, v1]])
    m.quads(mat, np.array(q, float), uv=np.array(uv, float), col=col, c0=c0)


def ribbon(m, h, w, lod, rk):
    """Window band on a short side of a curved wall: glass almost flush, frame and posts in front."""
    st, L = h.st, w.L
    fr = np.array([*h.frame, .3])
    for f in range(h.n + 1):
        v0, fh = (0.0, h.gh) if f == 0 else (h.gh + (f - 1) * h.fh, h.fh)
        if fh <= 0 or v0 + .6 * fh < w.hide:
            continue
        a, b = st["sill"], st["sill"] + st["h"]
        if f == 0:
            a, b = min(a + (fh - h.fh) * .3, fh * .4), min(a + st["h"], fh - .45)
        b = min(b, fh - .22)
        if b - a < .5:
            continue
        c0 = (math.floor(rk.random() * 997), 1.0, 4.2, rk.random())
        m.quads("pane", w.rect(0, L, v0 + a, v0 + b, .012), uv=np.array([[.7, a], [.7 + L, a], [.7 + L, b], [.7, b]]), uv2=(L + 1.4, fh - .3), col=np.array([*srgb("e9e4d8"), rk.random()]), c0=c0)
        w.box(m, "trim", 0, L, np.array([v0 + a - .05, v0 + b - .03]), np.array([v0 + a + .03, v0 + b + .05]), 0, .05, fr, "ftb")
        if lod == 0:
            w.box(m, "trim", np.array([0, L - .03]), np.array([.03, L]), v0 + a, v0 + b, 0, .045, fr, "flr")


def attic(m, w, L, a, b, fr, tc, c0, rk, lod):
    """Strip windows of 2.6 m, almost flush, and a flat rib beside each."""
    n = max(1, int((L - 1.0) // 4.2))
    c = (np.arange(n) + .5) * L / n
    u0, u1 = c - 1.3, c + 1.3
    m.quads("pane", w.rect(u0, u1, a, b, .012), uv=np.array([[.7, a], [3.3, a], [3.3, b], [.7, b]]), uv2=(4.0, 2.6), col=np.c_[np.tile(srgb("e9e4d8"), (n, 1)), rk.random(n)], c0=np.c_[np.floor(rk.random(n) * 997), np.full(n, 1.0), np.full(n, 4.2), rk.random(n)])
    for v in (a - .04, b - .02):
        w.box(m, "trim", u0 - .04, u1 + .04, v, v + .06, 0, .05, fr, "flrtb")
    if lod == 0:
        x = np.concatenate([u0 - .04, u1 - .02, c - .02])
        w.box(m, "trim", x, x + .06, a, b, 0, .045, fr, "flr")
        w.box(m, "wall", (c[1:] + c[:-1]) / 2 - .12, (c[1:] + c[:-1]) / 2 + .12, 0, b + .3, 0, .07, tc, "flr", c0=c0) if n > 1 and tc is not None else None


def balconies(m, h, w, rows, lod, wc, tc, ac, c0):
    """Shallow balconies with a rounded-off solid front and a rail, one pair of windows wide, the same bays on every upper floor."""
    for f, a, b, n, cw, hw, kind, v0, fh in rows:
        j = np.arange(1, n - 1, 4) if n > 3 else np.array([0])
        c = w.off + cw * (j + .5)
        u0, u1, z = c - hw - .25, c + np.where(j + 1 < n, cw, 0) + hw + .25, v0 + .04
        if lod:                                                          # from 170 m: slab and front are one box
            w.box(m, "wall", u0, u1, z - .16, z + .62, 0, 1.08, wc, "flrb", c0=c0)
            continue
        w.box(m, "wall", u0 - .06, u1 + .06, z - .16, z, 0, 1.12, tc, "flrtb", c0=c0)
        w.box(m, "wall", u0, u1, z, z + .62, .94, 1.06, wc, "flrtk", c0=c0)
        w.box(m, "wall", np.r_[u0, u1 - .1], np.r_[u0 + .1, u1], z, z + .62, 0, .94, wc, "flrt", c0=c0)
        for q in range(2):
            w.box(m, "wall", u0, u1, z + .2 + q * .17, z + .27 + q * .17, 1.06, 1.08, ac, "ftb", c0=c0)
        steel = np.array([*srgb("e4e2da"), .3])
        for v in (.8, .98):
            w.box(m, "trim", u0, u1, z + v, z + v + .035, .985, 1.02, steel, "ftbk")
        x = np.concatenate([u0, u1 - .035, (u0 + u1) / 2])
        w.box(m, "trim", x, x + .035, z + .62, z + .98, .985, 1.02, steel, "flr")


def crown(m, h, w, top, tc, ac, wc, c0, lod):
    """Stepped parapet over the middle of a front, three ribs and the painted field between them."""
    c, L, hh = w.L / 2, w.L, 1.1 + .9 * h.seed
    s = min(1.0, L / 12)
    for i, (hw, up) in enumerate(((3.1, .4), (2.1, .72), (1.15, 1.0))):
        w.box(m, "wall", c - hw * s, c + hw * s, top - .02, top + hh * up, -.3, .015 + .012 * i, wc, "flrk", c0=c0)
        w.box(m, "wall", c - hw * s - .05, c + hw * s + .05, top + hh * up, top + hh * up + .08, -.34, .08 + .012 * i, tc, "flrtbk", c0=c0)
    z = h.gh + .15 if not h.z_min else .15
    x = np.array([-1.0, 0.0, 1.0]) * .78 * s
    w.box(m, "wall", c + x - .13, c + x + .13, z, top + hh * np.array([.62, .92, .62]), 0, .22, tc, "flrtb", c0=c0)
    if lod == 0:
        for q in range(3):
            w.box(m, "wall", c - 1.0 * s, c + 1.0 * s, top + .12 + q * .17, top + .2 + q * .17, 0, .1, ac, "ftb", c0=c0)


def dress(city, m, h, w, rows, lod, rk, wc, top):
    if lod > 1 or not ours(h):
        return
    e = corners(city, h).get(w.k)
    if e is None or w.hide > 0:
        return
    L, k = w.L, pick(h)
    tc, ac = np.array([*h.trim, .2]), np.array([*h.accent, .25])
    c0 = (h.seed * 97, h.base, 0, 0)
    curve = min(h._turn[w.k]) < .32
    ledge(m, w, e, top - .13, top + .03, .11, tc, c0, under=lod == 0)    # coping
    if not h.z_min:
        base(m, h, w, e, rows, lod, c0, tc)
    if lod == 0:
        spandrels(m, h, w, rows, tc, ac, c0)
        if h.style != "condo" and L > 1.2 and covered(city, h):
            rail(m, w, top)
    if not rows and curve and L > .45:
        ribbon(m, h, w, lod, rk)
    if h.z_min and not h.n and L > 5 and top - h.par > 1.9:              # a low set-back floor without storeys: strip windows between ribs, or it is one long blank box
        attic(m, w, L, .62, min(top - h.par - .4, 1.95), np.array([*h.frame, .3]), tc, c0, rk, lod)
    up = [r for r in rows if r[0] > 0 or h.z_min]
    st = h.st
    if h.style == "condo":
        for q in range(2):
            ledge(m, w, e, top - .62 - q * .26, top - .48 - q * .26, .05, ac, c0, under=False)
        if w.front and L > 14:                                           # coloured piers close the balconies in at both ends
            w.box(m, "wall", np.array([.05, L - .75]), np.array([.7, L - .1]), h.gh, top + 1.3, 0, 1.62, tc, "flrt", c0=c0)
            w.box(m, "wall", np.array([.27, L - .53]), np.array([.48, L - .32]), h.gh, top + 1.75, 1.6, 1.78, ac, "flrtb", c0=c0)
        return
    # floors, whether or not this side is long enough for windows: the lines must not stop at a corner
    fl = [(0.0 if h.z_min and f == 1 else h.gh + (f - 1) * h.fh) if not h.z_min else (f - 1) * h.fh for f in range(1, h.n + 1)]
    fl = [v for v in fl if v + st["sill"] + st["h"] < top - .1]
    for i, v in enumerate(fl):
        a, b = v + st["sill"], v + min(st["sill"] + st["h"], h.fh - .22)
        if k == "stream":
            ledge(m, w, e, b + .1, b + .2, .52, tc, c0)
        elif k == "band":
            ledge(m, w, e, b + .1, b + .19, .3, tc, c0)
            if lod == 0:
                ledge(m, w, e, a - .2, a - .08, .05, ac, c0)
        elif L > (0 if lod == 0 else 6):
            r = next((r for r in up if abs(r[7] - v) < .05), None)
            if r:
                n, cw, hw = r[3], r[4], r[5]
                c = w.off + cw * (np.arange(n) + .5)
                j = np.arange(0, n, 2)
                u0, u1 = c[j] - hw - .2, c[np.minimum(j + 1, n - 1)] + hw + .2
                w.box(m, "wall", u0, u1, b + .1, b + .2, 0, .45, tc, c0=c0)
                j = np.arange(2, n, 2)
                if len(j) and i == 0 and lod == 0:                                    # pilasters between the pairs, over all floors
                    x = w.off + cw * j
                    w.box(m, "wall", x - .11, x + .11, v - .1, top + .28, 0, .13, tc, "flrt", c0=c0)
    for q in range(3 if lod == 0 else 1):                                # speed lines under the coping
        ledge(m, w, e, top - .4 - q * .16, top - .33 - q * .16, .035, ac, c0, under=False)
    if not h.z_min and h.n and (w.front or L > 9):                       # flat canopy over the ground floor
        if not st.get("shops") or not w.shop:
            ledge(m, w, e, h.gh - .3, h.gh - .14, .95 if w.front else .35, tc, c0)
    if k != "rib" and L > 9 and len(up) > (1 if h.z_min else 0):
        balconies(m, h, w, [r for r in up if r[0] > 0 or h.z_min], lod, wc, tc, ac, c0)
    if L > 9 and not covered(city, h) and (w.front or L >= .8 * max(q for q in lengths(h))):
        crown(m, h, w, top, tc, ac, wc, c0, lod)


STONE = [("d9c6a6", 0.0), ("cdb592", 0.0), ("dccfb8", 0.0), ("cbbda4", 1.0)]                 # tint, 1 = field stones


def base(m, h, w, e, rows, lod, c0, tc):
    """Stone foot up to the sills of the ground floor (between shop windows: piers up to the canopy) and, on a long front without shops, a stone portal with a glazed door."""
    r = next((r for r in rows if r[0] == 0), None)
    t = STONE[number(h) // 3 % len(STONE)]
    sc = np.array([*srgb(t[0]) * .82, t[1]])
    c0 = (h.seed * 97, h.base, 0, 0)
    if r and r[6] in ("shopfront", "lobby"):
        f, a, b, n, cw, hw, kind, v0, fh = r
        c = w.off + cw * (np.arange(n + 1))
        g = max((cw - 2 * hw) / 2 - .02, .08)
        w.box(m, "keystone", np.maximum(c - g, .02), np.minimum(c + g, w.L - .02), min(0.0, h.foot - h.base), b + .05, 0, .13, sc, "flr", c0=c0)
        return
    v = max(.42, (r[1] - .12) if r else .9)
    ledge(m, w, e, min(0.0, h.foot - h.base), v, .055, sc, c0, under=False, mat="keystone")
    if lod == 0:
        ledge(m, w, e, v, v + .06, .085, tc, c0)
    if not r or not w.front or w.L < 9:
        return
    f, a, b, n, cw, hw, kind, v0, fh = r
    x = w.off + cw * (n // 2 + .5)
    s, y, hh = max(hw + .5, 1.45), .14, min(b + .38, fh - .32)
    w.box(m, "keystone", np.array([x - s, x + s - .42]), np.array([x - s + .42, x + s]), 0, hh, 0, .5, sc, "flr", c0=c0)
    w.box(m, "keystone", x - s, x + s, hh, hh + .34, 0, .56, sc, "flrtb", c0=c0)
    u0, u1 = x - s + .42, x + s - .42
    m.quads("pane", w.rect(u0, u1, y, hh, .16), uv=np.array([[.3, y], [.3 + u1 - u0, y], [.3 + u1 - u0, hh], [.3, hh]]), uv2=(u1 - u0 + .6, fh - .3), col=np.array([*srgb("e9e4d8"), .5]), c0=(11, 3., 7., .5))
    w.box(m, "keystone", x - s - .15, x + s + .15, 0, y, 0, 1.0, sc, "flrt", c0=c0)       # step
    if lod == 0:
        fr = np.array([*srgb("c9b98e") * .8, .3])
        q = np.array([u0, (u0 + u1) / 2 - .05, u1 - .07])
        w.box(m, "trim", q, q + np.array([.07, .1, .07]), y, hh, .16, .23, fr, "flr")
        w.box(m, "trim", u0, u1, np.array([y, min(2.2, hh - .3), hh - .07]), np.array([y + .16, min(2.2, hh - .3) + .07, hh]), .16, .225, fr, "ftb")
        w.box(m, "trim", (u0 + u1) / 2 + np.array([-.13, .1]), (u0 + u1) / 2 + np.array([-.1, .13]), .95, 1.5, .23, .29, fr, "flrtb")


def spandrels(m, h, w, rows, tc, ac, c0):
    """Between the two windows of a pair: a fluted panel in the accent colour, as on the real houses, so that no floor is a row of equal holes."""
    if h.style == "condo":
        return
    for f, a, b, n, cw, hw, kind, v0, fh in rows:
        if n < 2 or kind in ("shopfront", "lobby") or (f == 0 and not h.z_min):
            continue
        c = w.off + cw * (np.arange(0, n - 1, 2) + .5)
        u0, u1 = c + hw + .09, c + cw - hw - .09
        if u1[0] - u0[0] < .25:
            continue
        w.box(m, "wall", u0, u1, a - .02, b + .02, 0, .03, ac, "f", c0=c0)
        k = int(np.clip((u1[0] - u0[0]) / .3, 2, 3))
        x = np.concatenate([u0 + (u1 - u0) * (i + .5) / k for i in range(k)])
        w.box(m, "wall", x - .055, x + .055, a - .02, b + .02, .03, .08, tc, "flr", c0=c0)


def rail(m, w, top):
    """Pipe rail on the parapet in front of a roof terrace."""
    t = np.array([*srgb("e6e4dc") * .9, .3])
    k = max(1, int(round(w.L / 1.5)))
    x = np.linspace(.06, w.L - .06, k + 1)
    w.box(m, "trim", x - .018, x + .018, top, top + .52, -.14, -.105, t, "flrk")
    v = np.array([.24, .5])
    w.box(m, "trim", 0, w.L, top + v, top + v + .035, -.14, -.105, t, "ftbk")


def slab(m, mat, q, z0, z1, col, c0=None, top=True, ends=True):
    """Closed prism over ring q (counter-clockwise, no repeat)."""
    q = np.asarray(q, float)
    v = np.roll(q, -1, 0)
    L = np.hypot(*(v - q).T)
    o = np.ones(len(q))
    k = slice(None) if ends else slice(0, 1)                               # a louvre blade: only its front
    m.quads(mat, np.stack([np.c_[q, z0 * o], np.c_[v, z0 * o], np.c_[v, z1 * o], np.c_[q, z1 * o]], 1)[k], uv=np.stack([np.c_[0 * L, z0 * o], np.c_[L, z0 * o], np.c_[L, z1 * o], np.c_[0 * L, z1 * o]], 1)[k], col=col, c0=c0)
    if top and len(q) == 4:
        m.quads(mat, np.c_[q, z1 * o][None], uv=q[None], col=col, c0=c0)
    elif top:
        from wg_buildings import ear
        v, f = ear(Polygon(q))
        m.add(mat, np.c_[v, np.full(len(v), z1)], f, n=np.tile([0, 0, 1.], (len(v), 1)), uv=v, col=col)


def roof(city, m, h, deck, lod):
    """What stands on the roofs: a cap, a louvre and stripes on the lift rooms the laser scan has, coolers with their pipes, a pergola on a terrace."""
    if lod > 1 or not ours(h):
        return
    tc, ac = np.array([*h.trim, .3]), np.array([*h.accent, .3])
    steel = np.array([*srgb("c4c6c3"), .4])
    c0 = (h.seed * 97, h.base, 0, 0)
    above = [o.poly for o in getattr(h, "above", None) or []]
    for cx, cy, wx, wy, hh, z in (h.scan or {}).get("plant", []):
        if hh <= 2.1 or not deck.buffer(-.4).contains(Point(cx, cy)) or any(o.contains(Point(cx, cy)) for o in above):
            continue
        t = h.scan["axis"]
        R = np.array([[math.cos(t), math.sin(t)], [-math.sin(t), math.cos(t)]])
        g = Polygon(np.array([[-wx, -wy], [wx, -wy], [wx, wy], [-wx, wy]]) / 2 @ R + [cx, cy]).intersection(deck.buffer(-.1))      # cut at the parapet as in wg_buildings.roof_plant
        if g.geom_type != "Polygon" or g.area < 3:
            continue
        box = lambda d: np.asarray(orient(g.buffer(d, join_style=2)).exterior.coords)[:-1, :2]
        r = h.roof_z
        slab(m, "wall", box(.14), r + hh - .1, r + hh + .08, tc, c0)
        if lod:
            continue
        for i in range(2):
            slab(m, "wall", box(.03), r + hh - .5 - i * .22, r + hh - .4 - i * .22, ac, c0, top=False)
        q = box(.0)
        for u, v in zip(q, np.roll(q, -1, 0)):                             # a louvred opening in the middle of each side
            L = float(np.hypot(*(v - u)))
            if L < 2.2:
                continue
            t = (v - u) / L
            n = np.array([t[1], -t[0]])
            c, k = (u + v) / 2, min(L * .28, 1.1)
            H = min(1.25, hh - 1.4)
            P = np.array([c - t * k, c + t * k, c + t * k - n * .02, c - t * k - n * .02])
            slab(m, "trim", P + n * .02, r + .5, r + .5 + H, np.array([*srgb("3c4142"), .6]), top=False)
            P = np.array([c - t * k + n * .07, c + t * k + n * .07, c + t * k, c - t * k])
            for i in range(int(H / .2)):
                slab(m, "trim", P, r + .53 + i * .2, r + .63 + i * .2, steel, ends=False)
    if lod or h.area < 90:
        return
    safe = deck.buffer(-1.0)
    for o in above:
        safe = safe.difference(o.buffer(.6))
    if safe.is_empty:
        return
    rk = np.random.default_rng(number(h) * 31 + int(h.roof_z * 10))
    x0, y0, x1, y1 = safe.bounds
    t = city.angle(h)
    R = np.array([[math.cos(t), math.sin(t)], [-math.sin(t), math.cos(t)]])
    used = [Point(p[:2]).buffer(max(p[2:4]) * .75 + .4) for p in (h.scan or {}).get("plant", [])]
    want = [("cooler", 2.4, 1.0)] * int(min(5, 1 + h.area / 160)) + [("pipe", .3, .3)] * int(min(6, 2 + h.area / 120)) + ([("pergola", 4.4, 2.8)] if above and h.style != "condo" else [])
    for kind, wx, wy in want[::-1]:
        for _ in range(16):
            c = np.array([rk.uniform(x0, x1), rk.uniform(y0, y1)])
            box = lambda a, b, d=(0, 0): (np.array([[-a, -b], [a, -b], [a, b], [-a, b]]) / 2 + d) @ R + c
            p = Polygon(box(wx, wy))
            if not safe.contains(p) or any(p.intersects(o) for o in used):
                continue
            used.append(p.buffer(.5))
            z = h.roof_z
            if kind == "pipe":
                slab(m, "trim", box(.12, .12), z, z + rk.uniform(.5, 1.3), steel)
            elif kind == "cooler":
                for i in (-.62, .62):                                      # two condensers on a frame, dark grille below a light lid
                    g = np.array([*srgb("d2d3cd") * rk.uniform(.75, 1), .5])
                    slab(m, "trim", box(.86, .86, (i, 0)), z + .18, z + .95, np.array([*srgb("565b5c"), .6]))
                    for q in range(4):
                        slab(m, "roof_unit", box(.92, .92, (i, 0)), z + .16 + q * .22, z + .24 + q * .22, g)
                    slab(m, "roof_unit", box(.92, .92, (i, 0)), z + .95, z + 1.05, g)
                slab(m, "trim", box(2.4, .08), z, z + .16, steel)
                slab(m, "trim", box(.07, 1.6, (0, .5)), z + .1, z + .17, steel)
            else:
                wood = np.array([*srgb("8d6b4a"), .6])
                for a in (-2.1, 2.1):
                    for b in (-1.3, 1.3):
                        slab(m, "trim", box(.12, .12, (a, b)), z, z + 2.45, wood)
                for b in (-1.3, 1.3):
                    slab(m, "trim", box(4.6, .1, (0, b)), z + 2.4, z + 2.58, wood)
                for a in np.arange(-2.1, 2.2, .35):
                    slab(m, "trim", box(.06, 3.0, (a, 0)), z + 2.58, z + 2.7, wood)
            break


def covered(city, h):
    """Whether another volume of the same house stands on this one's roof: then its middle carries no crown."""
    if not hasattr(h, "_covered"):
        i = h.id.split("#")[0]
        o = (city.houses[k] for k in city.tree.query(h.poly))
        h._covered = any(q is not h and q.id.split("#")[0] == i and abs(q.base - h.roof_z) < 1.2 and q.poly.intersects(h.poly) for q in o)
    return h._covered


def lengths(h):
    q = np.asarray(h.poly.exterior.coords)[:, :2]
    return np.hypot(*np.diff(q, axis=0).T)
