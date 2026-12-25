"""South Beach along the drive, km 0 to 3.5: the houses that rt/facades does not replace (east side, South of Fifth, 5th Street, upper volumes that stand
behind a hand-finished front) become stepped Art Deco instead of plain slabs with punched holes. Called by style.py; geometry goes into worldgen's own
materials (wall, trim, pane), so there is no new shader, no new draw call and no texture.

Three kinds, chosen by the house id: stream (one long eyebrow a floor that runs round the corners), band (sill and head lines), rib (paired eyebrows,
pilasters and a stepped parapet). All get a coloured foot, stripes and a coping; curved walls get ribbon windows.
"""
import json
import math
import os

import numpy as np
from shapely.geometry import LineString

HERE = os.path.dirname(os.path.abspath(__file__))
KM = (0.0, 3500.0)
REACH = 135.0
WEST = 2100.0                                                             # nothing on the islands

# body, accent: sets as they are painted there, sun-bleached. Every third small house is white; long blocks are pale
SETS = [("fbf8f0", "93c4c0"), ("f3c5bb", "7fb5a8"), ("c2e0d1", "e3a585"), ("f5e2a8", "86aecb"), ("fbf8f0", "e2a08a"), ("bfd8e8", "efd59a"), ("f4cfab", "93b8ac"), ("f7ecd4", "d98f74"), ("dcd2e8", "9486bd"), ("fbf8f0", "7ea6c6"), ("e3ebc8", "85ad80")]
PALE = [0, 4, 7, 9, 3]
PASTEL = [q[0] for q in SETS]
CONDO = ["fbf8f1", "f8f4e9", "f6eeda", "eef2f2"]
_b = dict(fh=3.05, gh=3.6, sill=.85, h=1.38, par=.8, age=(.08, .42), pitched=0.0, wall=PASTEL, shops=False, mat="wall")
STYLES = {
    "beach_stream": dict(_b, bay=2.75, w=2.15, frame="slider3"),
    "beach_band": dict(_b, bay=2.5, w=1.6, frame="slider"),
    "beach_rib": dict(_b, bay=2.35, w=1.4, h=1.5, sill=.78, frame="casement"),
    "beach_condo": dict(fh=3.0, gh=4.6, bay=3.9, w=3.1, h=2.35, sill=.05, wall=CONDO, par=1.2, frame="slider3", age=(.03, .25)),
}
for _k in ("stream", "band", "rib"):
    STYLES["beach_%s_shop" % _k] = dict(STYLES["beach_" + _k], shops=True, gh=4.0)
SHOP_STREETS = ("5th Street", "Collins Avenue", "Washington Avenue", "Alton Road")
_LINE = _FRONTS = None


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


def pick(h):
    """Kind from the id alone, so that every volume of a house agrees and a rebuild is identical."""
    return ("stream", "band", "rib")[sum(map(ord, h.id.split("#")[0])) % 3]


def classify(city, h):
    if h.kind in ("roof", "shelter", "carport", "parking") or h.area < 45 or h.c[0] < WEST or line().distance(h.poly) > REACH:
        return None
    if h.H - (getattr(h, "z_min", 0) or 0) > 26:
        return "condo", "beach_condo"
    shop = h.on_shop_street and h.street in SHOP_STREETS and not getattr(h, "z_min", 0)
    return "masonry", "beach_" + pick(h) + ("_shop" if shop else "")


def ours(h):
    return h.st.get("wall") is PASTEL or h.st.get("wall") is CONDO


def finish(city, h):
    if not ours(h):
        return
    n = sum(map(ord, h.id.split("#")[0]))
    q = SETS[PALE[n % len(PALE)] if h.area > 500 or h.style == "condo" else n * 7 % len(SETS)]
    if h.style != "condo":
        h.wall = srgb(q[0]) * .9
    h.accent = srgb(q[1]) * .95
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


def ledge(m, w, ends, v0, v1, d, col, c0=None, under=True):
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
    m.quads("wall", np.array(q, float), uv=np.array(uv, float), col=col, c0=c0)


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
    if not h.z_min and lod == 0:
        ledge(m, w, e, 0.0, .42, .035, np.array([*h.accent * .55 + h.wall * .2, .5]), c0, under=False)
    if not rows and curve and L > .45:
        ribbon(m, h, w, lod, rk)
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
