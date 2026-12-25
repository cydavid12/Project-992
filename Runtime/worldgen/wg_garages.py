"""Parking: open decks, garage storeys under towers, carports, ways in with barrier and sign, gated drives, valet stands. Called by wg_buildings.py; the storeys themselves are drawn by godot/shaders/deck_inside.gdshader on one quad per wall.

    mark(city, h)           after the class of a house is known: h.deck = the storeys that are parking, or None
    prepare(G, K, items)    once, before tiles are built: finds the ways in (h.way), gates (h.gate) and valet stands (h.valet) that stand clear of furniture, plants and neighbours, and frees the kerb bays before them
District: "garages": {"podium": share of towers, "carport": share of blocks, "gate": share, "valet": metres between two stands}. Without it only map houses of kind "parking" change; {"off": true} switches the additions off.
"""
import json
import math
import os

import numpy as np
import shapely
from shapely.geometry import LineString, Point, Polygon

import wg_common as C

S = C.srgb
SOLID, CABLE, FINS, SHEET, BLOCK, LOUVRE, WAY, LIT = 0, 1, 2, 3, 4, 5, 7, 8
METAL = ["d9d8d2", "b9b2a4", "8e9291", "5a5f61", "c8b79a", "e6e4de", "7d7468"]
YELLOW, BLACK, WHITE, RED = [np.array([*S(c), .5]) for c in ("e3ac1c", "1b1b1b", "eeeeea", "b3231f")]
STEEL = np.array([*S("8b8f90"), .4])


def cfg(D):
    q = D.get("garages") or {}
    return {} if q.get("off") else q


# -------------------------------------------------------------------- which storeys
def mark(city, h):
    h.deck, h.way, h.gate, h.valet = None, None, None, None
    q, r = cfg(city.D), C.rng(city.D["seed"], h.id, "deck")
    if h.style == "garage":
        if not h.z_min:                                           # storeys of a car park are lower than those of a house
            body = h.gh + h.n * h.fh
            gh = min(3.7, body) if body > 6.2 else body if body < 4.6 else body / 2
            n = max(0, int(round((body - gh) / 3.15)))
            h.gh, h.n, h.fh = (gh, n, (body - gh) / n) if n else (body, 0, h.fh)
        if (h.gh if not h.z_min else h.fh) < 2.5:
            return
        kind, lo, hi = r.choice(6, p=[.34, .20, .16, .12, .06, .12]), 0 if not h.z_min else 1, h.n
    elif h.near and not h.z_min and h.style in ("condo", "glass") and h.n >= 2 and h.area > 650:
        above = max([v["z"] for v in (h.scan or {}).get("vol", [])[1:]] or [0]) - h.base
        if above > 30 and 8 < h.H < 36 and r.random() < q.get("podium", 0) + .25 * ("podium" in q):
            hi = h.n                                              # the tower stands on it: the low part is the car park
        elif h.n >= 9 and r.random() < q.get("podium", 0):
            hi = int(r.integers(3, 8))
        else:
            return
        kind, lo = r.choice(6, p=[.15, .05, .30, .25, .08, .17]), 1
    elif h.near and not h.z_min and h.style == "apart" and 1 <= h.n <= 7 and h.area > 200 and not h.on_shop_street and r.random() < q.get("carport", 0):
        kind, lo, hi = SOLID, 0, 0
    else:
        return
    kind = int(kind)
    h.deck = dict(lo=lo, hi=hi, kind=kind, seed=int(r.integers(1000)), sill=1.07 if kind == SOLID else .22 if kind == CABLE else .30, carport=h.style == "apart", bay=float(r.uniform(5.2, 8.2)),
                  tint=S(METAL[int(r.integers(len(METAL)))]) if kind in (FINS, SHEET, LOUVRE) else S("e4e0d6") if kind == BLOCK else np.array(h.wall))


def covers(h, w, f):
    d = getattr(h, "deck", None)
    if not d or not d["lo"] <= f <= d["hi"] or d["carport"] and not (w.front and w.L > 7):
        return False
    return not (f == 0 and w.shop) or h.style != "garage"


# -------------------------------------------------------------------- walls
def deck(city, m, h, w, lod):
    d = h.deck
    L, one = w.L, h.gh > 0
    if L < 4 or d["carport"] and not (w.front and L > 7):
        return
    runs = []
    if d["lo"] == 0 and h.gh and covers(h, w, 0):
        k = d["kind"] if d["kind"] not in (CABLE, SHEET) else SOLID       # at street level nobody hangs a cable
        runs.append((0.0, h.gh, h.gh, 1, k, 0.0 if d["carport"] else d["sill"] if k == d["kind"] else 1.07))
    lo = max(d["lo"], 1)
    if d["hi"] >= lo:
        n, v = d["hi"] - lo + 1, h.gh + (lo - 1) * h.fh
        runs.append((v, v + n * h.fh, h.fh, n, d["kind"], d["sill"]))
    bays = max(1, int(round(L / d["bay"])))
    bay, hs = L / bays, (h.seed * 97, h.base, 0, 0)
    conc = np.array([*h.wall, .25 + .7 * h.age])
    for v0, v1, fh, n, kind, sill in runs:
        if w.hide > v0:
            k = math.ceil((w.hide - v0) / fh - .05)
            v0, n = v0 + k * fh, n - k
            if n < 1:
                continue
        col = np.array([*(d["tint"] if kind == d["kind"] else h.wall), conc[3]])
        m.quads("deck_inside", w.rect(0, L, v0, v1, .03), uv=np.array([[0, 0], [L, 0], [L, v1 - v0], [0, v1 - v0]]), uv2=(L, fh), col=col, c0=((d["seed"] + (0 if v0 else 500)) % 1000, kind, sill, bay))
        if lod:
            continue
        fl = v0 + fh * np.arange(n)
        if kind in (SOLID, CABLE):                                # what stands out: rails, slab edges, piers
            a, b = np.r_[fl[0], fl[1:] - .72, v1 - .72], np.r_[fl + sill, v1]
            k = b - a > .02
            w.box(m, "wall", -.13, L + .13, a[k], b[k], .0, .16, conc, "flrtb", c0=hs)
            x = bay * np.arange(bays + 1)
            w.box(m, "wall", np.maximum(x - .28, 0), np.minimum(x + .28, L), v0, v1, .0, .09, conc, "flr", c0=hs)
        else:                                                     # a screen has a frame, and brackets that hold it off the slab
            for a in (v0 - .06, v1 - .12):
                w.box(m, "trim", -.12, L + .12, a, a + .16, .0, .17, np.array([*np.array(d["tint"]) * .75, .45]), "flrtb")


# -------------------------------------------------------------------- letters from strokes, raised and lit
def _arc(cx, cy, rx, ry, a, b, n=9):
    t = np.radians(np.linspace(a, b, n))
    return [(cx + rx * math.cos(q), cy + ry * math.sin(q)) for q in t]


_LET = {"P": [[(0, 0), (0, 1), (.3, 1), *_arc(.3, .74, .24, .26, 90, -90, 7), (0, .48)]], "A": [[(0, 0), (.28, 1), (.56, 0)], [(.1, .3), (.46, .3)]],
        "R": [[(0, 0), (0, 1), (.3, 1), *_arc(.3, .74, .24, .26, 90, -90, 7), (0, .48)], [(.28, .48), (.55, 0)]], "K": [[(0, 0), (0, 1)], [(.52, 1), (0, .42)], [(.17, .58), (.55, 0)]],
        "I": [[(0, 0), (0, 1)]], "N": [[(0, 0), (0, 1), (.54, 0), (.54, 1)]], "G": [[*_arc(.3, .5, .3, .5, 48, 340, 15), (.58, .46), (.34, .46)]], "V": [[(0, 1), (.28, 0), (.56, 1)]], "L": [[(0, 1), (0, 0), (.46, 0)]],
        "E": [[(.46, 1), (0, 1), (0, 0), (.46, 0)], [(0, .52), (.4, .52)]], "T": [[(0, 1), (.56, 1)], [(.28, 1), (.28, 0)]], "O": [[*_arc(.3, .5, .3, .5, 0, 360, 17)]], "U": [[(0, 1), (0, .28), *_arc(.27, .28, .27, .28, 180, 360, 7), (.54, 1)]],
        "X": [[(0, 0), (.54, 1)], [(0, 1), (.54, 0)]], "S": [[*_arc(.27, .75, .25, .25, 30, 270, 9), *_arc(.27, .25, .25, .25, 90, -150, 9)]], "6": [[*_arc(.27, .29, .26, .29, 0, 360, 13)], [(.42, 1), (.03, .4)]], "8": [[*_arc(.27, .25, .27, .25, 0, 360, 13)], [*_arc(.27, .75, .23, .25, 0, 360, 13)]],
        "'": [[(0, 1), (0, .78)]]}


def text(s, size, bold=.17):
    """Triangles of a word, middle at x = 0, foot at y = 0."""
    x, V, F, n = 0.0, [], [], 0
    from wg_ground import ear, polys
    for c in s:
        if c == " ":
            x += .45
            continue
        g = shapely.union_all([LineString(q).buffer(bold / 2, cap_style="flat", join_style="mitre", mitre_limit=2) for q in _LET[c]])
        x -= g.bounds[0]
        for p in polys(g):
            v, f = ear(p)
            v = np.asarray(v)[:, :2]
            V.append(v + [x, 0])
            F.append(np.asarray(f) + n)
            n += len(v)
        x += g.bounds[2] + .17
    V, F = np.concatenate(V), np.concatenate(F)
    return (V - [(x - .17) / 2, 0]) * size, F


def write(m, s, size, at, right, up, col, nits=(0, 260), bold=.17):
    """A word on any plane: `at` = middle of its foot, right and up = unit vectors as seen by the reader."""
    v, f = text(s, size, bold)
    right, up = np.asarray(right, float), np.asarray(up, float)
    n = np.cross(right, up)
    m.add("deck_inside", np.asarray(at) + v[:, :1] * right + v[:, 1:] * up, f, n=np.tile(n, (len(v), 1)), uv=v, uv2=(1, 1), col=(*col[:3], 1), c0=(0, LIT, nits[0] / 100, nits[1] / 100))


def lit(m, q, col, nits):
    m.quads("deck_inside", q, uv=np.array([[0, 0], [1, 0], [1, 1], [0, 1.]]), uv2=(1, 1), col=(*col[:3], 1), c0=(0, LIT, nits[0] / 100, nits[1] / 100))


def bx(m, mat, c, ax, size, z0, z1, col, top=None):
    """Upright box: middle c, direction ax of its first side, size (along, across); top: second size, for tapered things."""
    ax = np.asarray(ax, float)
    ay = np.array([-ax[1], ax[0]])
    k = np.array([[-1, -1], [1, -1], [1, 1], [-1, 1]]) / 2
    a, b = [np.asarray(c)[:2] + (k[:, :1] * s[0]) * ax + (k[:, 1:] * s[1]) * ay for s in (size, top or size)]
    A, B = np.c_[a, np.full(4, z0)], np.c_[b, np.full(4, z1)]
    m.quads(mat, np.array([[A[i], A[(i + 1) % 4], B[(i + 1) % 4], B[i]] for i in range(4)] + [B]), uv=np.array([[0, 0], [1, 0], [1, 1], [0, 1.]]), col=col)


def cone(m, mat, c, r0, r1, z0, z1, col, k=8, cap=False):
    t = np.arange(k + 1) * math.tau / k
    e = np.c_[np.cos(t), np.sin(t)]
    a, b = np.c_[c[0] + r0 * e[:, 0], c[1] + r0 * e[:, 1], np.full(k + 1, z0)], np.c_[c[0] + r1 * e[:, 0], c[1] + r1 * e[:, 1], np.full(k + 1, z1)]
    m.quads(mat, np.stack([a[:-1], a[1:], b[1:], b[:-1]], 1), uv=np.array([[0, 0], [1, 0], [1, 1], [0, 1.]]), col=col)
    if cap:
        m.add(mat, b[:-1], [[0, i, i + 1] for i in range(1, k - 1)], n=np.tile([0, 0, 1.], (k, 1)), uv=e[:-1], col=col)


def apron(city, m, w, u0, u1, reach, flare=.6):
    """Concrete over the pavement up to the kerb, and a wedge down to the gutter."""
    g = city.g
    s = np.linspace(0, reach, max(2, int(reach / 1.5) + 1))
    rows = []
    for i, x in enumerate(s):
        f = flare * max(0, (x - reach + 1.2) / 1.2)
        e = np.array([w.a + w.t * u + w.n * x for u in (u0 - f, (u0 + u1) / 2, u1 + f)])
        rows.append(np.c_[e, g.H(e) + g.kerb_h(e - w.n * .1) + .014])
    e = rows[-1][:, :2] + w.n * .34
    rows.append(np.c_[e, g.H(e) + .022])
    R = np.array(rows)
    q = np.concatenate([np.stack([R[:-1, k], R[:-1, k + 1], R[1:, k + 1], R[1:, k]], 1) for k in (0, 1)])
    if np.cross(q[0, 1] - q[0, 0], q[0, 3] - q[0, 0])[2] < 0:
        q = q[:, ::-1]
    m.quads("concrete", q, uv=q[..., :2], col=(1, 1, 1, .5))


# -------------------------------------------------------------------- the way in
def portal(city, m, h, w, lod):
    q = h.way
    u0, u1, reach = q["u0"], q["u1"], q["reach"]
    r = C.rng(city.D["seed"], h.id, "way")
    top, W, P = 2.55, u1 - u0, w.p
    m.quads("deck_inside", w.rect(u0, u1, 0, top, .19), uv=np.array([[0, 0], [W, 0], [W, top], [0, top]]), uv2=(W, 3.3), col=np.array([*h.wall, .5]), c0=(h.deck["seed"], WAY, 0, W))
    conc = np.array([*h.trim, .5])
    dark = np.array([*(h.accent * .55 if r.random() < .5 else S("2e3336")), .4])
    f = min(max(h.gh, 3.1), 3.6)
    w.box(m, "trim", [u0 - .38, u1], [u0, u1 + .38], 0, top, 0, .42, conc, "flr")
    w.box(m, "trim", u0 - .38, u1 + .38, top, f, 0, .95, dark, "flrtb")
    mid, t3, up = (u0 + u1) / 2, np.array([*w.t, 0]), np.array([0, 0, 1.])
    write(m, "PARKING", min(.42, (f - top) * .5), P(mid, top + (f - top) * .27, .965), t3, up, S("f4f2ea"))
    if q["apron"]:
        apron(city, m, w, u0, u1, reach)
    if lod:
        return
    # the hanging bar, yellow and black
    x = np.linspace(u0 + .15, u1 - .15, 13)
    for k in (0, 1):
        w.box(m, "trim", x[k:-1:2], x[k + 1::2], 2.14, 2.27, .80, .88, YELLOW if k else BLACK, "ftb")
    w.box(m, "trim", [u0 + .5, u1 - .52], [u0 + .52, u1 - .5], 2.27, top, .83, .85, STEEL, "flr")
    w.box(m, "trim", mid - .62, mid + .62, 2.13, 2.37, .885, .90, YELLOW, "flrtb")
    write(m, "6'8", .15, P(mid, 2.175, .905), t3, up, S("111111"), (0, 0), .2)
    # lamps under the canopy
    for u in (u0 + W * .25, u0 + W * .75):
        lit(m, np.stack([P(u - .5, top - .012, .5), P(u + .5, top - .012, .5), P(u + .5, top - .012, .62), P(u - .5, top - .012, .62)])[None], S("fff1d8"), (300, 1100))
    # blade with a white P, read from both directions of the road
    s, z0 = u1 + .62, f + .35
    if h.gh + h.n * h.fh > z0 + 1.3 and s < w.L - .1:
        w.box(m, "trim", s - .07, s + .07, z0 - .06, z0 + 1.06, .16, 1.32, STEEL, "flrtbk")
        n3 = np.array([*w.n, 0])
        for sg in (1, -1):
            R = -n3 if sg > 0 else n3
            c = P(s + sg * .075, z0, .74)
            e = np.stack([c - R * .53, c + R * .53, c + R * .53 + up, c - R * .53 + up])
            lit(m, e[None], S("1556b8"), (0, 120))
            write(m, "P", .74, c + up * .13 + t3 * sg * .006, R, up, S("ffffff"), (0, 420), .2)
    # island, ticket post, barrier arms
    lanes = [(u0, mid), (mid, u1)] if W > 5 else [(u0, u1)]
    if W > 5:
        w.box(m, "trim", mid - .28, mid + .28, -.02, .14, .3, 1.75, YELLOW, "flrtb")
    for k, (a, b) in enumerate(lanes):
        s, sg = (b, -1) if k == 0 and W > 5 else (a, 1)
        s += .0 if W > 5 else .3
        o = P(s, 0, 1.25)
        zb = o[2] + (.12 if W > 5 else 0)
        bx(m, "trim", o[:2] + w.t * sg * -.02, w.t, (.20, .26), zb, zb + 1.02, np.array([*S("d8d9d6"), .35]))
        if k == 0:
            bx(m, "trim", P(s, 0, 1.62)[:2], w.t, (.24, .22), zb, zb + 1.28, dark)
            lit(m, np.stack([P(s - .08, 1.10, 1.735), P(s + .08, 1.10, 1.735), P(s + .08, 1.24, 1.735), P(s - .08, 1.24, 1.735)])[None], S("9fe0c0"), (20, 90))
        N, opened = b - a - .55, r.random() < .35
        g = np.linspace(.0, N, 8)
        dv = np.array([0, 0, 1.]) if opened else t3 * sg
        e2 = -t3 * sg if opened else up
        base = np.array([*o[:2], zb + .92]) + t3 * sg * .10
        n3 = np.array([*w.n, 0]) * .16
        for i in range(7):
            A, B = base + dv * g[i] + n3, base + dv * g[i + 1] + n3
            v = np.stack([A - e2 * .045, B - e2 * .045, B + e2 * .045, A + e2 * .045])
            nn = np.cross(v[1] - v[0], v[3] - v[0])
            for z in ((v if nn @ n3 > 0 else v[::-1]), (v if nn @ n3 < 0 else v[::-1]) - n3 * .25):
                m.quads("trim", z[None], col=RED if i % 2 else WHITE)


# -------------------------------------------------------------------- a gate beside the house
def gate(city, m, h, w, lod):
    q = h.gate
    r = C.rng(city.D["seed"], h.id, "gate")
    side, W, fill = q["side"], q["wide"], q["fill"]
    X = lambda x: (w.L + x) if side > 0 else -x                    # metres from the house into the gap
    ptc, irn = np.array([*h.trim, .5]), np.array([*S(["1d2022", "23211f", "e2e1dc"][int(r.integers(3))]), .4])
    z = 1.95 + .25 * r.random()

    def b(mat, x0, x1, v0, v1, d0, d1, col, faces="flrtbk"):
        a, c = X(np.asarray(x0, float)), X(np.asarray(x1, float))
        w.box(m, mat, np.minimum(a, c), np.maximum(a, c), v0, v1, d0, d1, col, faces)
    for x in (.06, .06 + .44 + W):
        b("wall", x, x + .44, -.5, z, -.64, -.2, ptc)
        b("wall", x - .05, x + .49, z, z + .09, -.69, -.15, ptc)
        if lod == 0:
            c = w.p(X(x + .22), z + .09, -.42)
            bx(m, "trim", c[:2], w.t, (.2, .2), c[2], c[2] + .05, irn)
            for i in range(4):
                e = np.array([math.cos(i * math.pi / 2 + math.atan2(w.t[1], w.t[0])), math.sin(i * math.pi / 2 + math.atan2(w.t[1], w.t[0]))])
                s = np.array([-e[1], e[0]])
                p = c[:2] + e * .08
                lit(m, np.array([[*(p - s * .08), c[2] + .05], [*(p + s * .08), c[2] + .05], [*(p + s * .08), c[2] + .27], [*(p - s * .08), c[2] + .27]])[None], S("ffe2b0"), (0, 300))
            bx(m, "trim", c[:2], w.t, (.22, .22), c[2] + .27, c[2] + .31, irn)
    x0, x1 = .5, .5 + W
    if fill > .1:
        b("wall", x1 + .44, x1 + .44 + fill, -.5, z - .25, -.55, -.33, ptc)
    if lod == 0 and q["style"] < .7:                               # upright bars in a frame
        n = int(W / .125)
        x = x0 + .06 + (W - .12) * (np.arange(n) + .5) / n
        b("trim", x - .011, x + .011, .12, z - .22, -.43, -.41, irn, "flrk")
        for v in (.10, .95, z - .24):
            b("trim", x0 + .04, x1 - .04, v, v + .06, -.445, -.395, irn)
        b("trim", [x0 + .03, (x0 + x1) / 2 - .03, x1 - .09], [x0 + .09, (x0 + x1) / 2 + .03, x1 - .03], .08, z - .16, -.45, -.39, irn)
    else:                                                          # boards of wood or metal
        n = 1 if lod else int((z - .25) / .15)
        v = .08 + (z - .25) * np.arange(n) / n
        b("trim", x0 + .04, x1 - .04, v, v + (z - .25) / n - (.018 if n > 1 else 0), -.44, -.40, irn if q["style"] < .85 else np.array([*S("8a5b34"), .55]), "ftbk")
    if q["apron"]:
        a, c = sorted((float(X(x0)), float(X(x1))))
        apron(city, m, w, a, c, q["reach"], .35)
    if lod == 0:                                                   # keypad on a bent post
        p = w.p(X(x0 + .25 if q["reach"] < 2.5 else x0 + W + .3), 0, .55)
        zg = float(city.g.H(p[None, :2])[0]) + float(city.g.kerb_h(p[None, :2])[0])
        bx(m, "trim", p[:2], w.t, (.06, .06), zg, zg + 1.05, irn)
        bx(m, "trim", p[:2], w.t, (.17, .11), zg + 1.05, zg + 1.32, STEEL)


# -------------------------------------------------------------------- valet
def valet(city, m, h, lod):
    q = h.valet
    r = C.rng(city.D["seed"], h.id, "valet")
    o, t, n = [np.asarray(q[k], float) for k in ("at", "t", "n")]          # n points to the road
    z = float(city.g.H(o[None])[0]) + float(city.g.kerb_h(o[None])[0])
    wood = np.array([*S(["2a1d15", "191b1d", "4a3222", "e8e5dc"][int(r.integers(4))]), .35])
    cloth = np.array([*np.clip(S(["1f2c3d", "e9e4d6", "6d1f24", "20382f", "202021"][int(r.integers(5))]), 0, .85), 0])
    # umbrella: eight ribs, a valance, a heavy foot
    R, zt, k = 1.22, z + 2.72, 8
    a = np.arange(k + 1) * math.tau / k + r.uniform(0, 1)
    u = o - t * .62
    rim = np.c_[u[0] + R * np.cos(a), u[1] + R * np.sin(a), np.full(k + 1, zt - .46)]
    for i in range(k):
        m.add("awning", [[*u, zt], rim[i], rim[i + 1]], [[0, 1, 2]], uv=[[0, 1], [0, 0], [1, 0]], col=cloth)
        m.add("awning", [[*u, zt - .012], rim[i + 1] - [0, 0, .012], rim[i] - [0, 0, .012]], [[0, 1, 2]], uv=[[0, 1], [0, 0], [1, 0]], col=cloth * .8)
    m.quads("awning", np.stack([rim[:-1] - [0, 0, .17], rim[1:] - [0, 0, .17], rim[1:], rim[:-1]], 1), uv=np.array([[0, 0], [1, 0], [1, .2], [0, .2]]), col=cloth)
    bx(m, "trim", u, t, (.045, .045), z, zt - .02, STEEL)
    # desk: plinth, body, sloping top, brass rail, the word towards the road
    bx(m, "trim", o, t, (.62, .46), z, z + .08, wood * [.7, .7, .7, 1])
    bx(m, "trim", o, t, (.56, .40), z + .08, z + 1.02, wood)
    ay = np.array([-t[1], t[0]])
    c = o - n * .02
    A = [np.r_[c + t * x + n * y, z + 1.02 + (.05 if y > 0 else .0)] for x, y in ((-.33, -.26), (.33, -.26), (.33, .24), (-.33, .24))]
    if ay @ n < 0:
        A = A[::-1]
    A = np.array(A)
    m.quads("trim", A[None] + [0, 0, .04], col=wood)
    m.quads("trim", np.stack([np.stack([A[i], A[(i + 1) % 4], A[(i + 1) % 4] + [0, 0, .04], A[i] + [0, 0, .04]]) for i in range(4)]), col=wood)
    if lod:
        return
    right = np.array([*(t if np.cross(t, [0, 0, 1])[:2] @ n > 0 else -t), 0]) if False else np.array([-n[1], n[0], 0])
    white, up = S("efe9d8") if wood[0] < .3 else S("20242a"), np.array([0, 0, 1.])
    write(m, "VALET", .115, [*(o + n * .206), z + .66], right, up, white, (0, 14))
    bx(m, "trim", o - n * .1 + t * .1, t, (.22, .30), z + 1.075, z + 1.09, np.array([*S("f0eee6"), .5]))      # ticket book
    # board on a post by the kerb
    p = o + t * 1.55
    bx(m, "trim", p, t, (.34, .34), z, z + .05, BLACK)
    bx(m, "trim", p, t, (.035, .035), z, z + 1.25, STEEL)
    bx(m, "trim", p, t, (.52, .03), z + 1.12, z + 1.78, wood)
    for sg in (1, -1):
        f = [*(p + n * sg * .0165), 0]
        write(m, "VALET", .13, np.array(f) + [0, 0, z + 1.50], right * sg, up, white, (0, 14))
        write(m, "PARKING", .085, np.array(f) + [0, 0, z + 1.30], right * sg, up, white, (0, 14))
    # cones along the kerb
    for x in q["cones"]:
        c = o + t * x + n * r.uniform(.28, .34)
        zc = float(city.g.H(c[None])[0]) + float(city.g.kerb_h(c[None])[0])
        org = np.array([*S("d8481c"), .6])
        bx(m, "trim", c, t, (.36, .36), zc, zc + .03, BLACK)
        for r0, r1, z0, z1, cc in ((.135, .098, .03, .27, org), (.098, .066, .27, .46, WHITE), (.066, .03, .46, .70, org)):
            cone(m, "trim", c, r0, r1, zc + z0, zc + z1, cc, 9, z1 > .6)
    if r.random() < .5:                                                   # brass luggage cart
        c, brass = o - t * 1.85 - n * .45, np.array([*S("b08a3e"), .22])
        bx(m, "trim", c, t, (1.05, .58), z + .16, z + .22, np.array([*S("5b1a1c"), .8]))
        for x in (-.5, .5):
            for y in (-.26, .26):
                e = c + t * x + ay * y
                bx(m, "trim", e, t, (.03, .03), z + .05, z + 1.62, brass)
                bx(m, "trim", e, t, (.12, .05), z, z + .12, BLACK)
            bx(m, "trim", c + t * x, t, (.03, .55), z + 1.62, z + 1.65, brass)
        for y in (-.26, .26):
            bx(m, "trim", c + ay * y, t, (1.03, .03), z + 1.62, z + 1.65, brass)
        for x, s, hh, cc in ((-.22, (.30, .46), .62, "23272d"), (.18, (.36, .42), .48, "6b2f2a")):
            bx(m, "trim", c + t * x, t, s, z + .22, z + .22 + hh, np.array([*S(cc), .5]))


# -------------------------------------------------------------------- top deck
PAINTS = ["e9e9e6", "17181a", "8f9396", "3a3d40", "7a1b1a", "1d2f4d", "b9b2a2", "f1f1ee"]


def small_car(m, c, ax, z, r):
    """Fourteen faces: a car as seen over a parapet."""
    ax = np.asarray(ax)
    col = np.array([*S(PAINTS[int(r.integers(len(PAINTS)))]) * .9, .3])
    tall = r.random() < .45
    b, H, gl = (.98 if tall else .84), (1.74 if tall else 1.43), np.array([.02, .026, .03, .12])
    L = r.uniform(4.4, 4.9)
    bx(m, "trim", c, ax, (L - .3, 1.7), z + .2, z + .55, col, (L, 1.84))
    bx(m, "trim", c, ax, (L, 1.84), z + .55, z + b, col, (L - .35, 1.66))
    q = c - ax * (.25 if not tall else .45)
    bx(m, "trim", q, ax, (2.9 if not tall else 3.5, 1.58), z + b, z + H - .05, gl, (1.55 if not tall else 2.6, 1.28))
    bx(m, "trim", q, ax, (1.6 if not tall else 2.65, 1.3), z + H - .05, z + H, col)


def roof(city, m, h, safe, lod):
    """Rows of bays with cars, lamp posts and the stair house instead of coolers."""
    if lod > 1 or h.area < 250:
        return
    r = C.rng(city.D["seed"], h.id, "top deck")
    z = h.roof_z
    a = city.angle(h)
    ax, ay = np.array([math.cos(a), math.sin(a)]), np.array([-math.sin(a), math.cos(a)])
    c0 = np.array(safe.centroid.coords[0])
    q = np.asarray(safe.exterior.coords)[:, :2] - c0
    X, Y = q @ ax, q @ ay
    keep = safe.buffer(-.25)
    if getattr(h, "above", None):
        keep = keep.difference(shapely.union_all([o.poly for o in h.above]).buffer(1.2))
    # stair house in a corner
    s = c0 + ax * (X.min() + 2.6) + ay * (Y.min() + 3.4)
    p = shapely.box(-1.7, -2.6, 1.7, 2.6)
    k = Polygon([s + ax * u + ay * v for u, v in np.asarray(p.exterior.coords)])
    if keep.contains(k):
        bx(m, "wall", s, ax, (3.4, 5.2), z, z + 2.9, np.array([*h.wall, .5]))
        bx(m, "trim", s, ax, (3.7, 5.5), z + 2.9, z + 3.02, np.array([*h.trim, .5]))
        g = s + ax * 1.705 + ay * 1.2
        if lod == 0:
            bx(m, "trim", g, ax, (.03, 1.0), z, z + 2.1, np.array([*S("5c6466"), .4]))
            e = np.array([[*(g + ay * u + ax * .02), z + v] for u, v in ((-.35, 2.2), (.35, 2.2), (.35, 2.34), (-.35, 2.34))])
            lit(m, e[None], S("fff0d0"), (0, 500))
        keep = keep.difference(k.buffer(.8))
    if keep.is_empty:
        return
    W = Y.max() - Y.min()
    rows = [(Y.min() + .5, 1), (Y.max() - .5, -1)] if W > 16 else [(Y.min() + .5, 1)]
    y = Y.min() + 5.4 + 6.8
    while y + 10 + 6.8 + 5 < Y.max():                              # double rows in the middle
        rows += [(y + 5.1, -1), (y + 5.1, 1)]
        y += 10.2 + 6.8
    shapely.prepare(keep)
    for y0, sg in rows:
        for x in np.arange(X.min() + .4, X.max() - 2.6, 2.6):
            c = c0 + ax * (x + 1.3) + ay * (y0 + sg * 2.5)
            b = Polygon([c + ax * u + ay * v for u, v in ((-1.2, -2.4), (1.2, -2.4), (1.2, 2.4), (-1.2, 2.4))])
            if not keep.contains(b):
                continue
            if lod == 0:
                bx(m, "trim", c - ax * 1.3, ay, (4.9, .10), z + .004, z + .012, np.array([.62, .62, .59, .7]))
            if r.random() < .55:
                small_car(m, c + ax * r.normal(0, .08) + ay * r.normal(0, .15), ay * (1 if r.random() < .7 else -1), z, r)
    for x in np.arange(X.min() + 9, X.max() - 4, 17.0):
        c = c0 + ax * x + ay * (Y.min() + Y.max()) / 2
        if not keep.contains(Point(c)):
            continue
        bx(m, "wall", c, ax, (.55, .55), z, z + .75, np.array([*h.trim, .6]))
        bx(m, "trim", c, ax, (.12, .12), z + .75, z + 5.6, STEEL, (.09, .09))
        for sg in (1, -1):
            e = c + ay * sg * .75
            bx(m, "trim", c + ay * sg * .3, ay, (.6, .05), z + 5.52, z + 5.58, STEEL)
            bx(m, "trim", e, ay, (.55, .3), z + 5.5, z + 5.6, STEEL)
            v = np.array([[*(e + ay * u + ax * w), z + 5.49] for u, w in ((-.24, -.12), (-.24, .12), (.24, .12), (.24, -.12))])
            if np.cross(v[1] - v[0], v[3] - v[0])[2] > 0:
                v = v[::-1]
            lit(m, v[None], S("fff2dc"), (0, 1400))
            for t in (1, -1):                                      # the glowing edge seen from the side
                g = np.array([[*(e + ay * u * t + ax * .152 * t), z + v2] for u, v2 in ((.24, 5.50), (-.24, 5.50), (-.24, 5.525), (.24, 5.525))])
                lit(m, g[None], S("fff2dc"), (0, 900))


# -------------------------------------------------------------------- where they can stand
def _strip(w, u0, u1, d0, d1):
    return Polygon([w.a + w.t * u + w.n * d for u, d in ((u0, d0), (u1, d0), (u1, d1), (u0, d1))])


def prepare(G, K, items=(), quiet=False):
    """Sets way, gate and valet of the houses beside the drive. items: (name, (x, y, z), ...) of the street furniture. Repeatable: the same input gives the same places."""
    D, q = G.D, cfg(G.D)
    for h in K.houses:
        if not hasattr(h, "deck"):
            h.deck = None
        h.way = h.gate = h.valet = None
    if not q:
        return
    pts = [(p[1][0], p[1][1]) for p in items if not p[0].startswith(("stud", "hump", "leaf"))]
    f = C.out(D["slug"], "plants.json")
    if os.path.exists(f):
        pts += [(p[1], p[2]) for p in json.load(open(f))]
    tree = shapely.STRtree(shapely.points(np.array(pts))) if pts else None
    line = C.path_line(D)
    clear = lambda g, r: tree is None or not len(tree.query(g, predicate="dwithin", distance=r))
    houses = lambda g, h: any(K.houses[i] is not h and not K.houses[i].z_min and K.houses[i].poly.intersects(g) for i in K.tree.query(g))
    car = C.Local(G.car)

    def reach(p, n, far=11.0):
        for d in np.arange(0, far, .1):
            if car.distance(Point(p + n * d)) < .02:
                return float(d)
        return None
    freed, stands, count = [], [], [0, 0, 0]
    for h in sorted(K.houses, key=lambda h: h.id):
        if not h.near or h.z_min or h.style in ("canopy", "hut", "shed") or line is not None and line.distance(h.poly) > 70:
            continue
        r = C.rng(D["seed"], h.id, "ways")
        parking = h.deck and not h.deck["carport"]
        want_gate = h.style in ("villa", "apart", "condo") and not h.on_shop_street and r.random() < q.get("gate", 0)
        want_valet = q.get("valet") and (h.style in ("condo", "glass") and h.n >= 6 or h.style == "deco" and h.n >= 1 and h.on_shop_street)
        if not (parking or want_gate or want_valet):
            continue
        W = [w for w in K.walls(h) if w.front]
        if parking:
            for w in sorted((w for w in W if w.L > 9), key=lambda w: (w.shop, -w.L)):
                wide = 6.4 if w.L > 14 else 3.4
                for u in np.roll(np.arange(1.0, w.L - wide - 1.4, .8), int(r.integers(0, 40))):
                    d = reach(w.a + w.t * (u + wide / 2), w.n)
                    if d is None or d < 1.2:
                        continue
                    g = _strip(w, u - .5, u + wide + .5, .05, d + .1)
                    if not clear(g, .45) or houses(g, h) or not G.shore.contains(g):
                        continue
                    h.way = dict(k=w.k, u0=float(u), u1=float(u + wide), reach=d, apron=True)
                    freed.append(_strip(w, u - .6, u + wide + .6, d, d + 2.4))
                    count[0] += 1
                    break
                if h.way:
                    break
        if want_gate and not h.way:
            for w in W:
                for side in (1, -1) if r.random() < .5 else (-1, 1):
                    e = w.b if side > 0 else w.a
                    t = w.t * side
                    if h.poly.distance(Point(e + t * .8 - w.n * .4)) < .3:
                        continue
                    ray = LineString([e + t * .1 - w.n * .42, e + t * 13 - w.n * .42])
                    k = [K.houses[i] for i in K.tree.query(ray, predicate="intersects") if K.houses[i] is not h and not K.houses[i].z_min]
                    free = min([o.poly.intersection(ray).distance(Point(e)) for o in k] or [99])
                    if not 4.1 < free < 12:
                        continue
                    wide = min(free - 1.05, 4.4)
                    fill = free - wide - 1.0
                    p0 = e + t * (.5 + wide / 2)
                    d = reach(p0, w.n, 14)
                    if d is None or d < .8:
                        continue
                    b = lambda x0, x1, y0, y1: Polygon([e + t * x + w.n * y for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))])
                    g, yard = b(.3, .8 + wide, -5, d + .1), b(0, free - .1, -.75, .1)
                    if car.distance(Point(p0 - w.n * 2)) < 1.5 or not clear(g, .35) or not clear(yard, .2) or houses(g, h) or not G.shore.contains(g) or shapely.intersects(G.car, yard):
                        continue
                    h.gate = dict(k=w.k, side=side, wide=wide, fill=fill, reach=d, apron=True, style=float(r.random()))
                    freed.append(b(.2, .8 + wide, d, d + 2.4))
                    count[1] += 1
                    break
                if h.gate:
                    break
        if want_valet:
            for w in W:
                if w.L < 7 or h.valet:
                    continue
                us = [w.L * x for x in (.5, .35, .65, .22, .78)]
                if h.way and h.way["k"] == w.k:
                    us = [u for u in us if not h.way["u0"] - 3 < u < h.way["u1"] + 3]
                for u in us:
                    p = w.a + w.t * u
                    d = reach(p, w.n)
                    if d is None or d < 2.6:
                        continue
                    o = p + w.n * (d - .72)
                    g = _strip(w, u - 2.4, u + 1.9, d - 1.35, d - .1)
                    if any(np.hypot(*(o - s)) < q["valet"] for s in stands) or not clear(g, .25) or houses(g, h) or not G.shore.contains(g) or getattr(G, "ramps", None) is not None and len(G.ramps) and np.hypot(*(np.asarray(G.ramps) - o).T).min() < 3.5:
                        continue
                    h.valet = dict(at=o.tolist(), t=w.t.tolist(), n=w.n.tolist(), cones=[x for x in (-5.4, -3.0, 2.6, 5.2) if clear(Point(o + w.t * x), .5) and abs(car.distance(Point(o + w.t * x)) - .72) < .25])
                    stands.append(o)
                    freed.append(_strip(w, u - 6.4, u + 6.4, d, d + 2.4))
                    count[2] += 1
                    break
    n = 0
    if freed and getattr(G, "bays", None):
        t = shapely.STRtree(freed)
        keep = [b for b in G.bays if not len(t.query(Point(b["xy"]).buffer(2.3), predicate="intersects"))]
        n = len(G.bays) - len(keep)
        G.bays = keep
    if not quiet:
        print("parking: %d ways in, %d gates, %d valet stands; %d kerb bays kept free before them; %d houses with decks" % (*count, n, sum(bool(h.deck) for h in K.houses)), flush=True)
