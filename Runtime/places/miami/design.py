"""The Design District, NE 38th to 41st Street between North Miami Avenue and the railway: low flagship stores behind sculptural screens, a paved court with a glass dome, a parking house worn like a print.

Plugged in by style.py. A house gets `h.dd`; `facade` draws its walls at levels 0 to 2, level 3 keeps the plain shell. All walls and screens are one material, "dd_skin" (one texture read, always opaque).
Everything here is our own drawing. The names over the shops are invented; none is a brand. Drawn by rng(place, house id, purpose): a rebuild is identical.
"""
import json
import math
import os
import types

import numpy as np
from shapely.geometry import LineString, Point, Polygon

import wg_common as C

S = C.srgb
AREA = Polygon([(-3425, 3888), (-2868, 3888), (-2868, 4162), (-3425, 4162)])      # x east, y north
COURT = Polygon([(-3070.6, 4036.5), (-3043.6, 4037.0), (-3042.4, 4062.6), (-3070.2, 4061.0)])      # the open court on 40th Street
HEART = np.array([-3057.0, 4048.5])                                       # its dome
STONE, RIB, HOLES, BUBBLE, MIRROR, PLAIN, WEAVE, LETTER, FOLD, FIN = range(10)
STYLES = {"flagship": dict(fh=4.1, gh=4.7, bay=5.2, w=3.0, h=2.6, sill=.4, par=.9, frame="slider3", shops=False, mat="wall", age=(.02, .12), pitched=0, wall=["f0ece4", "e6dfd2", "d9d0c0", "efeeea", "cfc8ba"])}
#          screen, paint of the screen, roughness, paint of the ground floor, its surface, metal of doors and reveals, size of the pattern
KITS = {
    "fins": (FIN, ["f3f1ec", "efeae0"], .42, ["e9e4d9", "dcd3c4"], STONE, "8d7350", .46),
    "bronze": (FIN, ["6a4c33", "7a5a3c"], .38, ["cfc2ae", "33302c"], STONE, "5a4330", .52),
    "lace": (HOLES, ["f1efea", "e8e4da"], .40, ["f0ede6"], PLAIN, "2b2a28", .125),
    "copper": (HOLES, ["b77a52", "a96b46"], .34, ["2f2c29", "d8cbb8"], STONE, "3a2c22", .16),
    "ink": (HOLES, ["31373d", "24323f"], .36, ["e2ddd3"], STONE, "c2a66e", .14),
    "bubbles": (BUBBLE, ["f4f2ee"], .35, ["f1eee8"], PLAIN, "b9bcbd", 1.15),
    "mirror": (MIRROR, ["b7c6cc", "c9cdc9"], .05, ["1f2123", "d6d0c4"], STONE, "17181a", 1.45),
    "flutes": (RIB, ["dcd3c4", "cfc4b2", "e2c9b9"], .82, ["d6ccbb", "e6ddd0"], RIB, "3b322a", .24),
    "folds": (FOLD, ["efece6", "d8c49c", "e7d9d2"], .32, ["f0ece4", "38342f"], PLAIN, "a88a55", 1.05),
    "slab": (STONE, ["e4dccd", "4a4742", "d3bfa6"], .62, ["e4dccd"], STONE, "8d7350", .95),
}
NAMES = ["VEYRAULT", "ONDELLE", "CASA BRISEL", "MARROWE", "SOLENNE AUBE", "TAVIRELL", "LINDQVARN", "KESTREL VANE", "DORELLE", "FIORAVENTE", "HALVENROOD", "NOORVIK", "OSTREA BLUE", "SERAVINO", "THE QUIET ROOM", "MIRELLANE", "VOLTERRANE",
         "ELMSWORTH ROE", "ZEPHYRINE", "CALLOWAY MOSS", "ARDENNET", "PELLUCIDE", "ROSCANVEL", "THIBERTINE", "SABLONNE", "QUILLON", "MAISON ILVE", "BREVANNES", "ESTUARIO", "HALCYON ROW", "PALOMARE", "INVERLUNE",
         "ALDERQUIST", "BELLACOSTE", "CORVANTE", "DAMASQUINE", "EVERWOLD", "FENNIMORA", "HOLLINDRE", "JUNIPERO ROW", "KALLISTRE", "LORIMONDE", "MONTAVERE", "NIGHTJAR ROE", "ORPHELINE", "PIERROUET", "QUENTARO", "RIVENHOLM", "SILVANEL",
         "TREMONTELLE", "VALDROSE", "WESTERLUND ROE", "XANTELLE", "YSOLDE MARR", "ZANTHERRE", "AMBROSELLE", "BRISAVERDE", "DOVRENNE", "ESPERLINE", "GREYMOSS HILL", "HARROWELLE", "LUNAVEIL", "MIRADORRA", "SEVERELLE"]
FONTS = ("JosefinSans.ttf", "DMSerifDisplay-Regular.ttf", "JosefinSans.ttf")

_line = None


def path():
    global _line
    if _line is None:
        L = np.array([(q[0], -q[2]) for q in json.load(open(os.path.join(C.ROOT, "Runtime", "director", "paths", "miami.json")))["line"]])
        x0, y0, x1, y1 = AREA.bounds
        k = (L[:, 0] > x0 - 90) & (L[:, 0] < x1 + 90) & (L[:, 1] > y0 - 90) & (L[:, 1] < y1 + 90)
        _line = L[k] if k.any() else np.array([[-3372.0, 4064.0], [-2966.0, 4076.0]])
    return _line


def rgba(h, a=.5, k=1.0):
    return np.array([*np.clip(S(h) * k, 0, .86), a])


# ---------------------------------------------------------------- which house, which kit
def classify(city, h):
    if h.kind in ("roof", "shelter", "carport"):
        return None
    if getattr(h, "z_min", None):
        o = next((o for o in reversed(city.houses[-12:]) if o.id == h.part_of), None)
        return ("masonry", "flagship") if o is not None and getattr(o, "dd", None) else None
    if not AREA.contains(Point(h.c)) or h.H > 32 or h.area < 55:
        return None
    if h.H < 6.2:                                                  # single-storey sheds of the old quarter: rebuilt as shops of two storeys, as most of them have been. One body, without the steps the scan saw on their roofs
        r = C.rng(city.D["seed"], h.id, "dd high")
        v = [q["z"] - h.base for q in (h.scan or {}).get("vol", [])[1:]]
        h.H = float(np.clip(max(v + [0]), r.uniform(7.4, 8.6), 10.6)) if v or h.area > 900 else float(r.uniform(7.4, 10.6))
        if h.scan:
            h.scan = {k: v for k, v in h.scan.items() if k not in ("pitch", "plant", "vol")} | {"roof": h.base + h.H - .6, "par": .6}
    return "masonry", "flagship"


def finish(city, h):
    if h.style != "masonry" or h.st.get("bay") != 5.2:
        return
    h.dd = dict(upper=bool(getattr(h, "z_min", None)), park=h.area > 3300 and 12 < h.H < 32)


def plan(city):
    """Kit, colours and name of every house, from west to east and north to south: no kit within 26 m of itself, no name twice."""
    if getattr(city, "_dd_plan", None) is not None:
        return city._dd_plan
    out, done, names = {}, [], 0
    hs = sorted((h for h in city.houses if getattr(h, "dd", None) and not h.dd["upper"]), key=lambda h: (-round(h.c[1] / 60), h.c[0]))
    r0 = C.rng(city.D["seed"], "dd names")
    order = list(r0.permutation(len(NAMES)))
    for h in hs:
        r = C.rng(city.D["seed"], h.id, "dd")
        big = np.ptp(np.asarray(h.poly.exterior.coords), axis=0).max() > 16
        near = [(h.poly.distance(o.poly), k) for o, k in done if h.poly.distance(o.poly) < 60]
        best = None
        for k in KITS:
            w = r.random() + sum(4.0 if d < 8 else 1.6 if d < 26 else .35 for d, q in near if q == k or {q, k} <= {"fins", "bronze"} or {q, k} <= {"lace", "copper", "ink"} and d < 8)
            w += .5 if k == "bubbles" and not big else 0
            if best is None or w < best[0]:
                best = w, k
        k = best[1]
        skin, paint, rough, ground, gs, metal, size = KITS[k]
        done.append((h, k))
        d = float(np.hypot(*(path() - h.c).T).min()) if len(path()) else 99
        out[h.id] = dict(kit=k, skin=skin, paint=rgba(paint[int(r.integers(len(paint)))], rough, r.uniform(.95, 1.03)), ground=rgba(ground[int(r.integers(len(ground)))], .55, r.uniform(.95, 1.03)), gs=gs, metal=rgba(metal, .32), size=size * float(r.uniform(.9, 1.15)),
                         name=NAMES[order[names % len(NAMES)]], font=int(r.integers(3)), id=float(r.uniform(.01, .97)), slit=float(r.random()), bay=float(r.uniform(4.4, 7.2)), top=float(r.uniform(.15, .8)), room=[11, 13][int(r.random() < .45)], show=int(r.integers(4)))
        if d < 90:
            names += 1
    city._dd_plan = out
    return out


def spec(city, h):
    return plan(city).get(h.id) or plan(city).get(getattr(h, "part_of", None) or "")


# ---------------------------------------------------------------- pieces
def skin(m, P, uv, col, kind, idn, size=.6, uv2=None, foot=99.0, nits=0.0):
    m.quads("dd_skin", P, uv=np.asarray(uv, float).reshape(-1, 4, 2), uv2=None if uv2 is None else np.asarray(uv2, float).reshape(-1, 4, 2) if np.ndim(uv2) > 1 else uv2, col=np.asarray(col, float), c0=(kind + idn, size, foot, nits))


def quad_uv(u0, u1, v0, v1):
    return np.stack([np.stack(x, -1) for x in np.broadcast_arrays(*[np.atleast_1d(np.asarray(q, float)) for q in (u0, u1, v0, v1)]) and [(np.atleast_1d(u0) * 1.0, np.atleast_1d(v0) * 1.0), (np.atleast_1d(u1) * 1.0, np.atleast_1d(v0) * 1.0), (np.atleast_1d(u1) * 1.0, np.atleast_1d(v1) * 1.0), (np.atleast_1d(u0) * 1.0, np.atleast_1d(v1) * 1.0)]], 1)


def sheet(m, w, rect, ops, d, col, kind, idn, size, foot=99.0, nits=0.0):
    """A flat field of wall or screen at depth d with openings left out."""
    a, b, lo, hi = rect
    if b - a < .02 or hi - lo < .02:
        return
    ops = [o for o in ops if o[1] > a and o[0] < b and o[3] > lo and o[2] < hi]
    U = np.unique(np.round(np.clip([a, b] + [x for o in ops for x in o[:2]], a, b), 4))
    rows = {}
    for u0, u1 in zip(U[:-1], U[1:]):
        c = (u0 + u1) / 2
        at = lo
        for o in sorted((o for o in ops if o[0] < c < o[1]), key=lambda o: o[2]):
            if o[2] > at + 1e-3:
                rows.setdefault((round(at, 4), round(min(o[2], hi), 4)), []).append([u0, u1])
            at = max(at, o[3])
        if hi > at + 1e-3:
            rows.setdefault((round(at, 4), round(hi, 4)), []).append([u0, u1])
    q = []
    for (v0, v1), sp in rows.items():
        k = [sp[0][:]]
        for u0, u1 in sp[1:]:
            if u0 - k[-1][1] < 1e-6:
                k[-1][1] = u1
            else:
                k.append([u0, u1])
        q += [(u0, u1, v0, v1) for u0, u1 in k]
    u0, u1, v0, v1 = np.array(q).T
    uv = quad_uv(u0, u1, v0, v1)
    skin(m, w.rect(u0, u1, v0, v1, d), uv, col, kind, idn, size, (uv - [a, lo]) / [max(b - a, .1), max(hi - lo, .1)], foot, nits)


def bars(m, w, u0, u1, v0, v1, w0, w1, col, faces="flrtb", kind=PLAIN, idn=.5, foot=99.0, nits=0.0):
    w.box(m, "dd_skin", u0, u1, v0, v1, w0, w1, col, faces, c0=(kind + idn, .6, foot, nits))


def hollow(m, w, u0, u1, v0, v1, d, col, floor=True):
    """The four cheeks of an opening, in the metal of the house."""
    P = w.p
    Q = [[P(u0, v0, 0), P(u0, v0, -d), P(u0, v1, -d), P(u0, v1, 0)], [P(u1, v0, -d), P(u1, v0, 0), P(u1, v1, 0), P(u1, v1, -d)], [P(u0, v1, -d), P(u1, v1, -d), P(u1, v1, 0), P(u0, v1, 0)]]
    if floor:
        Q.append([P(u0, v0, 0), P(u1, v0, 0), P(u1, v0, -d), P(u0, v0, -d)])
    W, H = u1 - u0, v1 - v0
    uv = [[[0, 0], [d, 0], [d, H], [0, H]]] * 2 + [[[0, 0], [W, 0], [W, d], [0, d]]] * (2 if floor else 1)
    skin(m, np.array(Q).reshape(-1, 4, 3), uv, col, PLAIN, .5)


def pane(m, w, u0, u1, v0, v1, d, y, show, i, h):
    """Shop window: a calm room behind it, goods on a low stage, lit all night (hours 0 to 24)."""
    W = u1 - u0
    seed = int((h.seed * 997 + i * 31) % 97)
    m.quads("shopglass", w.rect(u0, u1, v0, v1, d), uv=np.array([[0, v0], [W, v0], [W, v1], [0, v1]]), uv2=(W, v0 + .02), col=np.array([.8, .78, .74, 0.05]), c0=(y["room"] + 32 * show + 1024 * (i % 2), 240, 127 + 2048 * seed, round(W * 100)))


def office(m, w, u0, u1, v0, v1, d, fl, h, grid=(0, 0)):
    s, W = .4, u1 - u0
    m.quads("wyn_glass", w.rect(u0, u1, v0, v1, d), uv=np.array([[s, v0 - fl], [s + W, v0 - fl], [s + W, v1 - fl], [s, v1 - fl]]), uv2=(W + 2 * s, 3.6), col=np.array([*S("e9e4d8"), (h.seed * 7 + u0 * .37) % 1]), c0=(math.floor(h.seed * 997 + u0), 4, *grid))


# ---------------------------------------------------------------- lettering, cut from open fonts (cache/stores/font)
_glyphs = {}


def glyph(font, ch):
    """Triangles of one letter, cap height 1: (vertices, faces, advance)."""
    k = font, ch
    if k in _glyphs:
        return _glyphs[k]
    from fontTools.pens.recordingPen import DecomposingRecordingPen
    from fontTools.ttLib import TTFont
    if font not in _glyphs:
        f = os.path.join(C.ROOT, "cache", "stores", "font", font)
        t = TTFont(f if os.path.exists(f) else os.path.join(os.path.dirname(f), "Oswald.ttf"))
        if "fvar" in t:
            from fontTools.varLib import instancer
            t = instancer.instantiateVariableFont(t, {"wght": min(max(330, t["fvar"].axes[0].minValue), t["fvar"].axes[0].maxValue)})
        _glyphs[font] = t.getGlyphSet(), t.getBestCmap(), getattr(t["OS/2"], "sCapHeight", 0) or 700
    gs, cm, cap = _glyphs[font]
    g = gs[cm[ord(ch)]]
    pen = DecomposingRecordingPen(gs)
    g.draw(pen)
    rings, cur = [], []
    for op, a in pen.value:
        if op == "moveTo":
            cur = [a[0]]
        elif op == "lineTo":
            cur.append(a[0])
        elif op == "qCurveTo":
            p = list(a)
            on = cur[-1]
            for i in range(len(p) - 1):
                c = p[i]
                e = p[i + 1] if i == len(p) - 2 else ((p[i][0] + p[i + 1][0]) / 2, (p[i][1] + p[i + 1][1]) / 2)
                cur += [((1 - s) ** 2 * on[0] + 2 * s * (1 - s) * c[0] + s * s * e[0], (1 - s) ** 2 * on[1] + 2 * s * (1 - s) * c[1] + s * s * e[1]) for s in (.5, 1)]
                on = e
        elif op == "curveTo":
            o, b, c, e = cur[-1], *a
            cur += [tuple((1 - s) ** 3 * o[i] + 3 * s * (1 - s) ** 2 * b[i] + 3 * s * s * (1 - s) * c[i] + s ** 3 * e[i] for i in (0, 1)) for s in (.34, .67, 1)]
        elif op in ("closePath", "endPath") and len(cur) > 2:
            rings.append(cur)
            cur = []
    from wg_buildings import ear, polys
    g_ = Polygon()
    for q in rings:                                                # inner outlines cut holes, whatever way round they run
        g_ = g_.symmetric_difference(Polygon(q).buffer(0))
    V, F, n = [], [], 0
    for p in polys(g_):
        v, f = ear(p.simplify(cap * .004))
        V.append(v)
        F.append(f + n)
        n += len(v)
    _glyphs[k] = (np.concatenate(V) / cap if V else np.zeros((0, 2)), np.concatenate(F) if F else np.zeros((0, 3), int), g.width / cap)
    return _glyphs[k]


def letters(m, w, text, u, v, cap, d, col, font, wide, room=1e9):
    """Middle of the line at u, foot at v. wide: extra space between letters in cap heights."""
    G = [(None, None, .45) if c == " " else glyph(font, c) for c in text]
    L = sum(g[2] + wide for g in G) - wide
    cap = min(cap, room / L)
    if cap < .14:
        return 0
    x = u - L * cap / 2
    for V, F, adv in G:
        if V is not None and len(F):
            P = w.p(x + V[:, 0] * cap, v + V[:, 1] * cap, d)
            m.add("dd_skin", P, F, n=np.tile([[*w.n, 0]], (len(P), 1)), uv=np.zeros((len(P), 2)), col=col, c0=(LETTER + .5, 1, 99, 0))
        x += (adv + wide) * cap
    return L * cap


# ---------------------------------------------------------------- one wall
def facing(w):
    pts = path()
    mid = w.a + w.t * w.L / 2
    c = HEART - mid
    if w.hide <= 0 and w.L > 4 and COURT.exterior.distance(Point(mid)) < 9 and w.n @ c > .7 * np.hypot(*c):      # the houses round the court turn their windows to it
        return True
    d = np.hypot(*(pts - mid).T)
    j = int(np.argmin(d))
    return w.hide <= 0 and w.L > 3 and (w.front or float(w.n @ (pts[j] - mid)) / max(d[j], .1) > .7 and d[j] < 34)


def facade(city, m, h, w, lod, top, foot, seed):
    y = spec(city, h) if getattr(h, "dd", None) else None
    if y is None or lod > 2:
        return False
    up, L = h.dd["upper"], w.L
    lo = max(foot, min(w.hide - .5, top - .2)) if w.hide > 0 else foot
    street = facing(w)
    k, idn = y["skin"], y["id"]
    wall = y["ground"]
    if w.hide > 0 or L < 1.2:                                      # what stands behind a neighbour, and the short sides of steps
        sheet(m, w, (0, L, lo, top), [], 0, wall, PLAIN if k == RIB else y["gs"], idn, .95)
        return True
    if not street:
        side(city, m, h, w, lod, top, lo, y)
        return True
    G = 0.0 if up else min(top - .6, h.gh if h.n else 4.6 if top > 7.4 else min(4.4, top - 1.1))
    if h.dd["park"]:
        parking(city, m, h, w, lod, top, lo, G, y)
        return True
    n = max(1, int(round(L / 19.0))) if L > 30 else 1                # a front as long as a block is several shops, each with its own skin
    for i in range(n):
        q = w if n == 1 else city.wall_class(w.a + w.t * L * i / n, w.a + w.t * L * (i + 1) / n, w.z0)
        q.k, q.hide = w.k, w.hide
        shop(city, m, h, q, lod, top, lo, G, y if not i else tenant(city, h, w.k, i))
    return True


def tenant(city, h, side, i):
    """The shop number i of a long front: another kit than its neighbours, another name."""
    r = C.rng(city.D["seed"], h.id, "dd tenant", side, i)
    first = list(KITS).index(spec(city, h)["kit"])
    here = {spec(city, city.houses[j])["name"] for j in city.tree.query(h.poly.buffer(90)) if getattr(city.houses[j], "dd", None)}
    far = [q for q in NAMES if q not in here][i::4] or NAMES      # not a name that hangs in sight, and not the one of the next shop
    k = list(KITS)[(first + i * 3 + side) % len(KITS)] if i else list(KITS)[first]
    skin_, paint, rough, ground, gs, metal, size = KITS[k]
    y = dict(spec(city, h), kit=k, skin=skin_, paint=rgba(paint[int(r.integers(len(paint)))], rough), ground=rgba(ground[int(r.integers(len(ground)))], .55), gs=gs, metal=rgba(metal, .32), size=size, name=str(r.choice(far)), font=int(r.integers(3)), id=float(r.uniform(.01, .97)), slit=float(r.random()), top=float(r.uniform(.15, .9)))
    return y


def shop(city, m, h, w, lod, top, lo, G, y):
    """One front of at most 30 m."""
    L, k, idn, wall = w.L, y["skin"], y["id"], y["ground"]
    r = C.rng(city.D["seed"], h.id, "dd wall", w.k, round(float(w.a[0])))
    head = G - .75
    ops = []
    if G > 2.6:                                                    # shop floor: few, large windows between plain piers; one of them holds the door
        n = max(1, int(round((L - .6) / y["bay"])))
        c = (L - .6) / n
        p = min(.42 + .5 * y["slit"], c * .16)
        ops = [(.3 + i * c + p, .3 + (i + 1) * c - p, .16, head) for i in range(n)]
    door = int(r.integers(len(ops))) if ops else -1
    ops = [(a, b, .02 if i == door else v0, v1) for i, (a, b, v0, v1) in enumerate(ops)]
    # openings of the upper floors: deep framed windows cut into the screen, in line with the shop windows
    tall = []
    if top - G > 3.0 and k not in (FIN, MIRROR, BUBBLE):
        at = [o for i, o in enumerate(ops) if (i + int(y["slit"] * 3)) % 3 == 0] or ([(L * .3, L * .7, 0, 0)] if L > 5 else [])
        v0, v1 = G + .95, min(top - .75, G + 3.9)
        if v1 - v0 > 1.4:
            tall = [((a + b) / 2 - min(1.25, (b - a) / 2 - .2), (a + b) / 2 + min(1.25, (b - a) / 2 - .2), v0, v1) for a, b, *_ in at if b - a > 1.6]
    lamp = 13.0 if k not in (HOLES, BUBBLE, MIRROR) else 4.0
    if lod == 2:
        sheet(m, w, (0, L, lo, top), [(*o[:2], .2, o[3]) for o in ops], 0, y["paint"], k, idn, y["size"], G + .2, lamp)
        for a, b, v0, v1 in ops:
            skin(m, w.rect(a, b, .2, v1, -.02), quad_uv(a, b, .2, v1), rgba("20262a", .08), MIRROR, idn, 2.0)
        return
    sheet(m, w, (0, L, lo, G + .3 if top - G > 1 else top), ops, 0, wall, y["gs"], idn, y["size"] if y["gs"] == RIB else .95)
    metal = y["metal"]
    shows = [0, 1, 3, 8]
    for i, (a, b, v0, v1) in enumerate(ops):
        d = .42 if lod == 0 else .3
        hollow(m, w, a, b, v0, v1, d, metal)
        if lod == 0 and i == door and b - a > 2.4:                 # double glass door in a bronze frame, windows beside it
            c = (a + b) / 2 if b - a < 5 else a + 1.6
            q = [(a, c - 1.0), (c - 1.0, c + 1.0), (c + 1.0, b)]
        else:
            q = [(a, b)]
        for j, (e, f) in enumerate(q):
            if f - e < .01:
                continue
            mid = len(q) == 3 and j == 1
            pane(m, w, e, f, v0, v1, -d, y, 12 if mid or f - e < 1.8 else shows[(y["show"] + i + j) % 4], i * 3 + j, h)
            if lod == 0:
                t = .05
                bars(m, w, [e, f - t], [e + t, f], v0, v1, -d, -d + .07, metal, "flr")
                bars(m, w, e + t, f - t, [v0, v1 - t], [v0 + (.1 if mid else t), v1], -d, -d + .07, metal, "ftb")
                if mid:
                    bars(m, w, e + .97, e + 1.03, v0, 2.7, -d, -d + .07, metal, "flr")
                    bars(m, w, e, f, 2.7, 2.76, -d, -d + .07, metal, "ftb")
                    bars(m, w, [e + .84, e + 1.12], [e + .88, e + 1.16], .75, 1.95, -d + .1, -d + .14, rgba("c9ad74", .2), "flrtb")
    # lettering on the plain band between the windows and the screen
    band = G + .3 - head
    if G > 2.6 and L > 4:
        cap = min(.40, band * .42)
        ink = rgba("c9ad74", .25) if sum(wall[:3]) < .5 else rgba("2a2723", .4) if y["slit"] < .6 else rgba("9a7b48", .3)
        u = L / 2 if y["font"] != 1 or L < 14 else ops[door][0] + min(3.2, L * .3)
        roofed = L > 6 and y["slit"] > .35                         # with a canopy over the door the letters stand on its edge
        if lod == 0:
            c = (ops[door][0] + ops[door][1]) / 2
            letters(m, w, y["name"], c if roofed else u, head + (.16 if roofed else .34), cap, 1.13 if roofed else .05, y["metal"] if roofed and sum(y["metal"][:3]) > .3 else ink, FONTS[y["font"]], .16 if y["font"] == 1 else .34, ops[door][1] - ops[door][0] if roofed else L * .8)
    screen(m, h, w, lod, top, G, y, tall, lamp)
    if lod == 0 and G > 2.6 and L > 6 and y["slit"] > .35:         # thin steel canopy over the door, lit from inside its edge
        a, b = ops[door][0] - .15, ops[door][1] + .15
        bars(m, w, a, b, head + .06, head + .14, 0, 1.15, metal, "flrtb")
        bars(m, w, a + .12, b - .12, head + .05, head + .058, .2, 1.0, rgba("ffe9c8", .5), "b", LETTER)


def screen(m, h, w, lod, top, G, y, tall, lamp):
    """The upper floors: a skin that stands off the wall, closed at its edges, with the lamp line at its foot."""
    L, k, idn = w.L, y["skin"], y["id"]
    lo, hi = (G + .3, top + y["top"]) if not h.dd["upper"] else (.02, top + .1)
    if top - lo < .8:
        bars(m, w, -.02, L + .02, top - .02, top + .06, -.25, .06, y["metal"], "flrtbk")
        return
    off = .38 if lod == 0 else .3
    a, b = (.0, L) if L < 5 else (.12, L - .12)
    foot = lo + .02
    if k == FIN and lod == 0:                                      # fins as real blades before a dark glass wall
        sheet(m, w, (0, L, lo, top), [], 0, rgba("2a2e31", .3), PLAIN, idn, .6)
        fl = max(1, int(round((top - lo) / 4.0)))
        for i in range(fl):
            v0, v1 = lo + (top - lo) * i / fl + .35, lo + (top - lo) * (i + 1) / fl - .3
            if v1 - v0 > .8 and b - a > 1:
                office(m, w, a + .1, b - .1, v0, v1, .02, v0 - .5, h)
        n = max(2, int(round((b - a) / y["size"])))
        x = a + (np.arange(n) + .5) * (b - a) / n
        s = np.arange(n) / max(n, 1)
        deep = off * (.62 + .38 * np.sin(s * 9.0 + idn * 20))       # the depth of the blades runs along the front like a slow wave
        bars(m, w, x - .035, x + .035, lo, hi, .03, .03 + deep, y["paint"], "flrtb", PLAIN, idn, foot, lamp)
        bars(m, w, a, b, [lo - .02, top - .05], [lo + .06, top + .03], .0, off + .06, y["paint"], "flrtb", PLAIN, idn)
        return
    P = w.p
    sheet(m, w, (0, L, lo, top), tall, 0, y["ground"], PLAIN, idn, .6)
    sheet(m, w, (a, b, lo, hi), tall, off, y["paint"], k, idn, y["size"], foot, lamp)
    H = hi - lo
    edge = [[P(a, lo, 0), P(a, lo, off), P(a, hi, off), P(a, hi, 0)], [P(b, lo, off), P(b, lo, 0), P(b, hi, 0), P(b, hi, off)]]
    skin(m, np.array(edge), [[[0, 0], [off, 0], [off, H], [0, H]]] * 2, y["paint"], PLAIN, idn)
    W = b - a
    skin(m, np.array([[P(a, lo, 0), P(b, lo, 0), P(b, lo, off), P(a, lo, off)], [P(a, hi, off), P(b, hi, off), P(b, hi, -.2), P(a, hi, -.2)], [P(b, top - .1, -.2), P(a, top - .1, -.2), P(a, hi, -.2), P(b, hi, -.2)]]),
         [[[0, 0], [W, 0], [W, off], [0, off]]] * 3, y["paint"], PLAIN, idn)
    skin(m, np.array([[P(a, top - .1, -.2), P(a, top - .1, 0), P(a, hi, 0), P(a, hi, -.2)], [P(b, top - .1, 0), P(b, top - .1, -.2), P(b, hi, -.2), P(b, hi, 0)]]), [[[0, 0], [.2, 0], [.2, 1], [0, 1]]] * 2, y["paint"], PLAIN, idn)
    if lod == 0:
        bars(m, w, a + .1, b - .1, lo - .015, lo - .005, off * .35, off * .6, rgba("ffe4bd", .5), "b", LETTER)      # lamp line under the screen: lights the pavement edge, not the eye
    for u0, u1, v0, v1 in tall:
        d = .30
        P0 = types.SimpleNamespace(p=lambda u, v, q=0.0: w.p(u, v, np.asarray(q) + off))
        hollow(m, P0, u0, u1, v0, v1, off + d, y["metal"])
        office(m, w, u0, u1, v0, v1, -d, v0 - .3, h, (0, 0) if lod == 0 else ((u1 - u0) / 2, 0))
        if lod == 0:
            bars(m, w, [u0, (u0 + u1) / 2 - .025, u1 - .05], [u0 + .05, (u0 + u1) / 2 + .025, u1], v0, v1, -d, -d + .06, y["metal"], "flr")


def side(city, m, h, w, lod, top, lo, y):
    """Sides and backs: the stone or plaster of the ground floor, upright windows in it, a door; never a blank wall."""
    L, up = w.L, h.dd["upper"]
    r = C.rng(city.D["seed"], h.id, "dd side", w.k)
    ops, body = [], top - .5
    fl = max(1, int(round(body / 3.9)))
    n = int((L - 1.0) // 3.3)
    if n and body > 2.6:
        c = L / n
        hw = .54 + .26 * y["slit"]
        for f in range(fl):
            v0, v1 = f * body / fl + (1.0 if f == 0 and not up else .7), (f + 1) * body / fl - .45
            if v1 - v0 > .7:
                ops += [((i + .5) * c - hw, (i + .5) * c + hw, v0, v1) for i in range(n)]
    kind, size = (y["skin"], y["size"]) if y["skin"] in (RIB, STONE) else (y["gs"], .95 if y["gs"] != RIB else y["size"])
    if not ops:                                                    # plant rooms and low upper floors: fluted, so that no plain board stands on the roof
        kind, size = RIB, .26
    if lod == 2:
        sheet(m, w, (0, L, lo, top), ops, 0, y["ground"], kind, y["id"], size)
        for o in ops:
            skin(m, w.rect(*o, -.02), quad_uv(*o), rgba("20262a", .08), MIRROR, y["id"], 2.0)
        return
    if ops and not up and lod == 0:                                # service door in the metal of the house
        i = int(r.integers(n))
        a = ops[i][0] - .1
        ops[i] = (a, a + 1.1, .02, 2.3)
        hollow(m, w, *ops[i], .12, y["metal"], False)
        bars(m, w, *ops[i], -.17, -.12, y["metal"], "f")
        bars(m, w, a + .92, a + .97, .9, 1.4, -.12, -.06, rgba("c8c8c4", .25), "flrtb")
        bars(m, w, a + .3, a + .8, 2.55, 2.63, 0, .16, y["metal"], "flrt")
        bars(m, w, a + .34, a + .76, 2.54, 2.548, .02, .14, rgba("ffe4bd", .5), "b", LETTER)
    sheet(m, w, (0, L, lo, top), ops, 0, y["ground"], kind, y["id"], size, .1, 5.0)
    for j, o in enumerate(ops):
        if o[2] < .1:
            continue
        hollow(m, w, *o, .22, y["metal"] if lod == 0 else y["ground"])
        office(m, w, *o, -.22, o[2] - .8, h, (0, 0) if lod == 0 else (1.2, 0))
        if lod == 0:
            bars(m, w, [o[0], o[1] - .045], [o[0] + .045, o[1]], o[2], o[3], -.22, -.17, y["metal"], "flr")
    bars(m, w, -.02, L + .02, top - .01, top + .05, -.26, .04, y["metal"], "flrtbk")
    if lod == 0 and L > 7:                                         # rain pipe let into the wall line
        x = L / max(n, 1) if n > 1 else .35
        bars(m, w, x - .05, x + .05, .1, top - .3, .0, .09, y["metal"], "flr")


def parking(city, m, h, w, lod, top, lo, G, y):
    """The parking house: shops below, above them open decks behind three different prints, one to each street."""
    L = w.L
    face = WEAVE if abs(w.n[0]) > .7 else FOLD if w.n[1] < 0 else HOLES      # east and west the woven print, south folds, north the gilded sheet
    paint = {WEAVE: rgba("d9a72e", .5), HOLES: rgba("cfa95a", .32), FOLD: rgba("e9e6df", .35)}[face]
    size = {WEAVE: 2.3, HOLES: .26, FOLD: 1.7}[face]
    n = max(1, int(round((L - .6) / 6.0)))
    c = (L - .6) / n
    ops = [(.3 + i * c + .45, .3 + (i + 1) * c - .45, .16, G - .9) for i in range(n)] if G > 2.8 else []
    gate = n // 2 if n > 3 else -1
    sheet(m, w, (0, L, lo, top), [o for i, o in enumerate(ops)], 0, rgba("d8d3c8", .7), STONE, y["id"], .95)
    if lod < 2:
        shows = [0, 3, 8, 1]
        for i, (a, b, v0, v1) in enumerate(ops):
            hollow(m, w, a, b, v0, v1, .4, y["metal"])
            if i == gate:                                          # way in for cars: a dark mouth with a lit ceiling
                skin(m, w.rect(a, b, v0, v1, -.4), quad_uv(a, b, v0, v1), rgba("1a1b1c", .9), PLAIN, .5)
                bars(m, w, a + .5, b - .5, v1 - .3, v1 - .22, -.4, -.3, rgba("fff0d6", .5), "fb", LETTER)
                continue
            pane(m, w, a, b, v0, v1, -.4, y, shows[i % 4], i, h)
            if lod == 0:
                bars(m, w, [a, b - .05], [a + .05, b], v0, v1, -.4, -.33, y["metal"], "flr")
                bars(m, w, a + .05, b - .05, [v0, v1 - .05], [v0 + .05, v1], -.4, -.33, y["metal"], "ftb")
        if lod == 0 and gate >= 0:
            letters(m, w, "PARKING", (ops[gate][0] + ops[gate][1]) / 2, G - .72, .3, .04, rgba("2a2723", .4), FONTS[0], .3, 4)
    a, b, v0, v1, off = .1, L - .1, G + .1, top + .5, .55
    sheet(m, w, (a, b, v0, v1), [], off if lod < 2 else .05, paint, face, y["id"], size, G, 16.0)
    if lod < 2:
        P = w.p
        H = v1 - v0
        skin(m, np.array([[P(a, v0, 0), P(a, v0, off), P(a, v1, off), P(a, v1, 0)], [P(b, v0, off), P(b, v0, 0), P(b, v1, 0), P(b, v1, off)]]), [[[0, 0], [off, 0], [off, H], [0, H]]] * 2, paint, PLAIN, .5)
        skin(m, np.array([[P(a, v0, 0), P(b, v0, 0), P(b, v0, off), P(a, v0, off)], [P(a, v1, off), P(b, v1, off), P(b, v1, 0), P(a, v1, 0)], [P(b, top - .1, 0), P(a, top - .1, 0), P(a, v1, 0), P(b, v1, 0)]]), [[[0, 0], [b - a, 0], [b - a, off], [0, off]]] * 3, paint, PLAIN, .5)


def built(city, m, h, lod):
    """What worldgen adds in "wall" (parapet, closed sides) goes to the one material of the district: fewer draw calls."""
    if getattr(h, "dd", None) is None or lod > 2:
        return
    y = spec(city, h)
    for v, f, n, uv, uv2, col, c0 in m.parts.pop("wall", []):
        a = np.zeros_like(c0)
        a[:] = (PLAIN + .5, .6, 99, 0)
        if abs(uv).max() > 300:
            uv = uv - np.floor(uv.min(0))
        m.parts.setdefault("dd_skin", []).append((v, f, n, uv, np.zeros_like(uv), np.broadcast_to(np.asarray(y["ground"], np.float32), col.shape).copy() if y else col, a))


# ---------------------------------------------------------------- the court, sculptures, planters, valets
def ball(n):
    """Points of an icosahedron cut n times, and for each the corners of its cell."""
    p = (1 + 5 ** .5) / 2
    V = np.array([(-1, p, 0), (1, p, 0), (-1, -p, 0), (1, -p, 0), (0, -1, p), (0, 1, p), (0, -1, -p), (0, 1, -p), (p, 0, -1), (p, 0, 1), (-p, 0, -1), (-p, 0, 1)], float)
    F = np.array([(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8), (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)])
    P, T, at = [], [], {}
    for a, b, c in F:
        k = {}
        for i in range(n + 1):
            for j in range(n + 1 - i):
                q = (V[a] * (n - i - j) + V[b] * i + V[c] * j) / n
                q = q / np.linalg.norm(q)
                key = tuple(np.round(q, 5) + 0.0)
                if key not in at:
                    at[key] = len(P)
                    P.append(q)
                k[i, j] = at[key]
        for i in range(n):
            for j in range(n - i):
                T.append((k[i, j], k[i + 1, j], k[i, j + 1]))
                if j < n - i - 1:
                    T.append((k[i + 1, j], k[i + 1, j + 1], k[i, j + 1]))
    P, T = np.array(P), np.array(T)
    mid = P[T].mean(1)
    mid /= np.linalg.norm(mid, axis=1, keepdims=True)
    return P, [mid[(T == i).any(1)] for i in range(len(P))]


def dome(m, at, z, R, lod):
    """A white shell of round windows, open towards the street: every cell of the ball carries one lens of glass in a thick ring. Our own design."""
    P, cells = ball(3 if lod == 0 else 2)
    seg = 14 if lod == 0 else 7
    c = np.array([*at, z + R * .52])
    white = rgba("f2f0ea", .38)
    for p, q in zip(P, cells):
        if p[2] < -.5 or (p[2] < .28 and p[:2] @ np.array([.1, 1.0]) > .80 * np.hypot(*p[:2])):      # the way in, on the side of 40th Street
            continue
        e = np.cross(p, [0, 0, 1.0]) if abs(p[2]) < .95 else np.array([1.0, 0, 0])
        e -= p * (e @ p)
        e /= np.linalg.norm(e)
        f = np.cross(p, e)
        a = np.arctan2(q @ f, q @ e)
        q = q[np.argsort(a)]
        a = np.sort(a)
        r = min(np.linalg.norm(q - p, axis=1).min() * .80, 1) * R
        t = np.linspace(0, math.tau, seg, endpoint=False)
        ring = lambda rad, h: c + p * (R + h) + rad * (np.cos(t)[:, None] * e + np.sin(t)[:, None] * f)
        # outer edge of the cell: the ray at angle t cut with the polygon of its corners
        o = []
        for x in t:
            d = np.cos(x) * e + np.sin(x) * f
            best = 9.0
            for i in range(len(q)):
                u, v = q[i], q[(i + 1) % len(q)]
                U, V_ = np.array([u @ e, u @ f]), np.array([v @ e, v @ f])
                D = np.array([np.cos(x), np.sin(x)])
                den = D[0] * (V_ - U)[1] - D[1] * (V_ - U)[0]
                if abs(den) > 1e-9:
                    s = (U[0] * (V_ - U)[1] - U[1] * (V_ - U)[0]) / den
                    k = (U[0] * D[1] - U[1] * D[0]) / den
                    if s > 0 and -1e-6 <= k <= 1 + 1e-6:
                        best = min(best, s)
            w = d * best + p * math.sqrt(max(1 - best * best, 0))
            o.append(c + w * R)
        o, r1, r2 = np.array(o), ring(r, .10), ring(r * .97, -.06)
        nx = lambda A: np.roll(A, -1, 0)
        put = lambda A, B, col, kind, nits=0.0: m.quads("dd_skin", np.stack([A, nx(A), nx(B), B], 1), uv=np.array([[0, 0], [.4, 0], [.4, .4], [0, .4]]), col=col, c0=(kind + .3, 9, 0, nits))
        put(o, r1, white, PLAIN, 9.0)
        if lod == 0:
            put(r1, r2, white * [.8, .8, .8, 1], PLAIN)
        g = c + p * (R + .02 if lod == 0 else R + .05)
        V = np.vstack([r2 if lod == 0 else r1, g[None]])
        m.add("dd_skin", V, [[i, (i + 1) % seg, seg] for i in range(seg)], uv=np.zeros((seg + 1, 2)) + [3, 3], col=rgba(["3a5458", "7d6442", "3a474e", "65504a", "44564e"][int(abs(math.sin(p[0] * 91.7 + p[1] * 37.1 + p[2] * 53.3)) * 4.99)], .07), c0=(PLAIN + .37, 4, 3, 26))      # panes in five quiet tints, lit from within at night
        if lod == 0:                                               # seen through the way in: the inside of the shell and of its panes
            q = c + (np.array([o, r1]) - c) * .985
            m.quads("dd_skin", np.stack([nx(q[0]), q[0], q[1], nx(q[1])], 1), uv=np.array([[0, 0], [.4, 0], [.4, .4], [0, .4]]), col=white, c0=(PLAIN + .3, 9, 0, 7))
            m.add("dd_skin", V - p * .03, [[(i + 1) % seg, i, seg] for i in range(seg)], uv=np.zeros((seg + 1, 2)) + [3, 3], col=rgba("8a8f8c", .2), c0=(PLAIN + .37, 4, 3, 9))
    n = 24 if lod == 0 else 12                                      # its ring of stone, a seat all round
    t = np.linspace(0, math.tau, n + 1)
    rr = R * math.sqrt(max(1 - .52 ** 2, .1))
    for r0, r1, z0, z1 in ((rr + .25, rr + .25, -.3, .42), (rr + .25, rr - .35, .42, .42)):
        A = np.c_[at + r0 * np.c_[np.cos(t), np.sin(t)], np.full(n + 1, z + z0)]
        B = np.c_[at + r1 * np.c_[np.cos(t), np.sin(t)], np.full(n + 1, z + z1)]
        k = [i for i in range(n) if not (math.sin((t[i] + t[i + 1]) / 2) > .93)]
        m.quads("dd_skin", np.stack([A[:-1], A[1:], B[1:], B[:-1]], 1)[k], uv=np.array([[0, 0], [1, 0], [1, .6], [0, .6]]), col=rgba("ddd6c8", .6), c0=(PLAIN + .4, 1, 0, 6))


def tube(m, P, r, col, seg, closed=True, nits=0.0):
    """A pipe along points P."""
    P = np.asarray(P, float)
    d = np.roll(P, -1, 0) - np.roll(P, 1, 0) if closed else np.gradient(P, axis=0)
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    e = np.cross(d, [0, 0, 1.0])
    e = np.where(np.linalg.norm(e, axis=1, keepdims=True) < .2, np.cross(d, [1.0, 0, 0]), e)
    e /= np.linalg.norm(e, axis=1, keepdims=True)
    for i in range(1, len(e)):
        if e[i] @ e[i - 1] < 0:
            e[i] *= -1
    f = np.cross(d, e)
    t = np.linspace(0, math.tau, seg, endpoint=False)
    N = np.cos(t)[None, :, None] * e[:, None] + np.sin(t)[None, :, None] * f[:, None]
    V = P[:, None] + N * r
    n = len(P)
    F = []
    for i in range(n if closed else n - 1):
        for j in range(seg):
            a, b, c, g = i * seg + j, i * seg + (j + 1) % seg, ((i + 1) % n) * seg + (j + 1) % seg, ((i + 1) % n) * seg + j
            F += [(a, b, c), (a, c, g)] if e[0] @ np.cross(f[0], d[0]) > 0 else [(a, c, b), (a, g, c)]
    m.add("dd_skin", V.reshape(-1, 3), F, n=N.reshape(-1, 3), uv=np.c_[np.repeat(np.arange(n) * .2, seg), np.tile(np.arange(seg) * .1, n)], col=col, c0=(PLAIN + .5, 1, 0, nits))


def sculpture(m, at, z, kind, lod):
    k, s = (1, 10) if lod == 0 else (2, 6)
    block(m, at, z, .95, .95, -.3, .28, rgba("e3ded3", .6))
    c = np.array([*at, z + .28])
    if kind == 0:                                                  # three loops that lean on each other
        for i, (h, col) in enumerate(((2.3, "d8402c"), (1.9, "e9b53a"), (1.6, "f2f0ea"))):
            t = np.linspace(0, math.tau, 40 // k, endpoint=False)
            a = i * 2.1
            x, y = np.cos(t) * .62, (1 - np.cos(t * 1.0 + 0)) * 0 + np.sin(t)
            tube(m, c + np.c_[x * math.cos(a), x * math.sin(a), (y + 1) * h / 2 + .1], .11, rgba(col, .16), s, nits=8.0)
    elif kind == 1:                                                # a ribbon that climbs and turns once
        t = np.linspace(0, 1, 34 // k)
        w = .55 - .3 * t
        a = t * 4.6
        L, R = (c + np.c_[sg * w * np.cos(a), sg * w * np.sin(a), .02 + 4.1 * t] for sg in (1, -1))
        q = np.stack([L[:-1], R[:-1], R[1:], L[1:]], 1)
        m.quads("dd_skin", np.concatenate([q, q[:, ::-1]]), uv=np.array([[0, 0], [1, 0], [1, .3], [0, .3]]), col=rgba("c9d4d8", .10), c0=(MIRROR + .2, 30, 99, 0))
    else:                                                          # pebbles stacked to a tall figure
        z0 = c[2]
        for i, (r, h, col) in enumerate(((.62, .7, "1f6f78"), (.50, .62, "e58f7b"), (.42, .55, "f0c94c"), (.33, .5, "7fa98f"), (.24, .42, "27468f"))):
            n, o = (12, 6) if lod == 0 else (7, 4)
            t, p = np.meshgrid(np.linspace(0, math.tau, n + 1), np.linspace(0, math.pi, o + 1))
            P = np.stack([c[0] + .06 * math.sin(i * 2.4) + r * np.sin(p) ** .7 * np.cos(t), c[1] + .06 * math.cos(i * 1.9) + r * np.sin(p) ** .7 * np.sin(t), z0 + h / 2 * (1 - np.cos(p))], -1)
            N = np.stack([np.sin(p) * np.cos(t), np.sin(p) * np.sin(t), -np.cos(p)], -1)
            I = np.arange((n + 1) * (o + 1)).reshape(o + 1, n + 1)
            F = np.concatenate([np.stack([I[:-1, :-1], I[:-1, 1:], I[1:, 1:]], -1).reshape(-1, 3), np.stack([I[:-1, :-1], I[1:, 1:], I[1:, :-1]], -1).reshape(-1, 3)])
            m.add("dd_skin", P.reshape(-1, 3), F, n=N.reshape(-1, 3), uv=np.stack([t * r, p * r], -1).reshape(-1, 2), col=rgba(col, .35), c0=(PLAIN + .5, 1, 0, 6))
            z0 += h * .93


def block(m, at, z, wx, wy, z0, z1, col, turn=0.0, kind=PLAIN, nits=0.0, faces=5):
    ca, sa = math.cos(turn), math.sin(turn)
    q = np.array(at) + np.array([[-wx, -wy], [wx, -wy], [wx, wy], [-wx, wy]]) @ np.array([[ca, sa], [-sa, ca]])
    a, b = q, np.roll(q, -1, 0)
    o = np.ones(4)
    L = np.array([wx, wy, wx, wy]) * 2
    Z = lambda p, h: np.c_[p, (z + h) * o]
    uv = np.stack([np.c_[0 * L, 0 * L], np.c_[L, 0 * L], np.c_[L, 0 * L + z1 - z0], np.c_[0 * L, 0 * L + z1 - z0]], 1)
    m.quads("dd_skin", np.stack([Z(a, z0), Z(b, z0), Z(b, z1), Z(a, z1)], 1), uv=uv, col=col, c0=(kind + .4, .8, 0, nits))
    m.quads("dd_skin", np.array([np.c_[q, (z + z1) * o]]), uv=np.array([[0, 0], [wx * 2, 0], [wx * 2, wy * 2], [0, wy * 2]]), col=col, c0=(kind + .4, .8, 99, 0))


def things(city):
    """Everything free-standing, planned once: [(kind, place, turn, number)]; the plants for wg_nature.py: [(species, place, scale)]."""
    if getattr(city, "_dd_things", None) is not None:
        return city._dd_things
    from shapely import prepare
    posts = getattr(city, "_dd_posts", [])
    g, out, green = city.g, [], []
    car = g.car
    prepare(car)
    pts = path()
    used = []

    def free(p, r, road=.45, wall=.5):
        q = Point(p)
        if any(math.hypot(p[0] - a, p[1] - b) < r + .55 for a, b in posts):
            return False
        if car.distance(q) < r + road or any(math.hypot(p[0] - a, p[1] - b) < r + s + .4 for a, b, s in used):
            return False
        k = city.tree.query(q.buffer(r + wall))
        return not any(city.houses[i].poly.distance(q) < r + wall for i in k) and g.land.contains(q)

    def add(kind, p, r, turn=0.0, n=0):
        used.append((float(p[0]), float(p[1]), r))
        out.append((kind, np.array(p, float), float(turn), n))
    open_ = not any(getattr(city.houses[i], "z_min", 0) == 0 and city.houses[i].poly.intersection(COURT).area > 30 for i in city.tree.query(COURT))
    if open_:                                                      # the court: dome, two rows of palms in stone beds, seats, two figures
        add("dome", HEART, 5.0)
        for i, (x, y, s) in enumerate(((-3067.6, 4058.6, 1), (-3067.6, 4051.2, 0), (-3067.6, 4043.6, 1), (-3046.2, 4058.8, 0), (-3046.4, 4051.4, 1), (-3046.6, 4043.8, 0))):
            if free((x, y), .9, wall=.4):
                add("bed", (x, y), .95, 0, i)
                green += [("palm_royal" if i % 2 else "palm_date", (x, y), .92 + .1 * (i % 3)), ("hedge", (x + .45, y + .3), .42), ("hedge", (x - .4, y - .35), .4)]
        for i, (x, y) in enumerate(((-3062.8, 4059.4), (-3051.4, 4059.6), (-3057.0, 4040.0))):
            if free((x, y), .95):
                add("figure", (x, y), 1.0, 0, i)
        for i, (x, y, t) in enumerate(((-3064.2, 4047.6, 1.57), (-3049.8, 4047.8, 1.57), (-3062.0, 4040.4, 0), (-3052.0, 4040.6, 0))):
            if free((x, y), .8):
                add("seat", (x, y), .9, t)
    # along the drive: planted beds at the kerb, now and then a valet's stand
    s, valets, last = 0.0, 0, None
    for i in range(1, len(pts) - 1):
        t = pts[i + 1] - pts[i - 1]
        L = np.hypot(*t)
        if L < 1e-6 or L > 25 or not AREA.buffer(-4).contains(Point(pts[i])):
            continue
        t /= L
        s += float(np.hypot(*(pts[i] - pts[i - 1])))
        if s < 15:
            continue
        s = 0.0
        r = C.rng(city.D["seed"], "dd kerb", round(float(pts[i][0])), round(float(pts[i][1])))
        for sg in (1, -1):
            n = np.array([t[1], -t[0]]) * sg
            for o in np.arange(3.5, 13, .25):
                p = pts[i] + n * o
                if car.distance(Point(p)) > .95:
                    break
            else:
                continue
            j = len(out)
            if r.random() < .3 and valets < 5 and (last is None or np.hypot(*(p - last)) > 130) and free(p, .5):
                valets, last = valets + 1, p
                add("valet", p, .8, math.atan2(t[1], t[0]), j)
            elif free(p, .62, .3, 1.9):
                add("trough", p, 1.0, math.atan2(t[1], t[0]), j)
                green += [("hedge", p + t * q, .40) for q in (-.55, 0.0, .55)]
                if r.random() < .5 and free(p + t * 2.6, .3, .3, 1.6):
                    q = p + t * 2.6
                    add("ring", q, .5, 0, j)
                    green.append((str(r.choice(["palm_royal", "palm_sabal", "palm_date"])), q, float(r.uniform(.72, .95))))
    # open yards beside the drive: palms in a grid, each in a stone ring, instead of an empty floor
    ln = LineString(pts)
    x0, y0, x1, y1 = AREA.bounds
    for x in np.arange(x0 + 6, x1, 9.5):
        for y in np.arange(y0 + 5, y1, 9.5):
            p = np.array([x, y])
            d = ln.distance(Point(p))
            if 8 < d < 42 and not COURT.buffer(3).contains(Point(p)) and free(p, 1.2, 3.2, 3.6):
                r = C.rng(city.D["seed"], "dd grove", round(x), round(y))
                if r.random() < .75:
                    add("ring", p, 1.0, 0, 0)
                    green.append((str(r.choice(["palm_royal", "palm_date"])), (float(x), float(y)), float(r.uniform(.8, 1.05))))
    city._dd_things = out, green
    return city._dd_things


FIXED = ("lamp", "signal", "sign_", "street_names", "hydrant", "cabinet", "meter", "pay_station", "bus_shelter", "utility")      # these stay, and beds and stands keep clear of them
AWAY = ("trash_bags", "sandwich_board", "news_boxes", "scaffold", "shed_newsstand", "leaf_litter")                       # swept away here


def posts(city, PR):
    city._dd_posts = [tuple(map(float, it[1][:2])) for it in PR.items if it[0].startswith(FIXED) and AREA.contains(Point(it[1][:2]))]


def plants(city, PR=None):
    if PR is not None:
        posts(city, PR)
    return things(city)[1]


def props(city, PR):
    """The common street furniture gives way: no rubbish bags before these windows, nothing inside a bed or a figure."""
    posts(city, PR)
    mine = things(city)[0]
    gone = lambda it: AREA.contains(Point(it[1][:2])) and (it[0].startswith(AWAY) or not it[0].startswith(FIXED) and any(math.hypot(it[1][0] - p[0], it[1][1] - p[1]) < (5.2 if k == "dome" else 1.5) for k, p, *_ in mine))
    drop = {id(it) for it in PR.items if gone(it)}
    PR.items = [it for it in PR.items if id(it) not in drop]
    PR.by = {k: [it for it in v if id(it) not in drop] for k, v in PR.by.items()}


def tile(city, m, i, j, lod):
    if lod > 1 or not hasattr(city.g, "car"):
        return
    T = 256
    if not AREA.intersects(Polygon([(i * T, -j * T), ((i + 1) * T, -j * T), ((i + 1) * T, -(j + 1) * T), (i * T, -(j + 1) * T)])):
        return
    stone = rgba("e1dbcf", .6)
    for kind, p, turn, n in things(city)[0]:
        if not (i * T <= p[0] < (i + 1) * T and -(j + 1) * T <= p[1] < -j * T):
            continue
        z = float(city.g.H(p[None])[0] + city.g.kerb_h(p[None])[0])
        if kind == "dome":
            dome(m, p, z, 4.3, lod)
        elif kind == "figure":
            sculpture(m, p, z, n % 3, lod)
        elif kind == "bed":
            block(m, p, z, .95, .95, -.3, .48, stone, nits=5)
        elif kind == "trough":
            block(m, p, z, .95, .30, -.3, .50, rgba(["e1dbcf", "3a3835", "cfc8ba"][n % 3], .6), turn, PLAIN, 2)
        elif kind == "ring":
            block(m, p, z, .62, .62, -.3, .10, stone, turn)
        elif kind == "seat":
            block(m, p, z, .9, .28, .34, .46, rgba("a9835a", .5), turn)
            block(m, p, z, .88, .26, -.3, .34, stone, turn, nits=6)
        elif kind == "valet":                                      # a slim stand with a parasol; the word on it is all it says
            block(m, p, z, .30, .22, -.05, 1.08, rgba("23262a", .35), turn)
            t = np.linspace(0, math.tau, 9)
            c, r = np.array([*p, z]), 1.25
            tube(m, [c + [0, 0, .9], c + [0, 0, 2.62]], .025, rgba("c9ad74", .25), 6, closed=False)
            V = np.vstack([c + np.c_[r * np.cos(t[:-1]), r * np.sin(t[:-1]), np.full(8, 2.25)], [c + [0, 0, 2.68]]])
            F = [[a, (a + 1) % 8, 8] for a in range(8)]
            m.add("dd_skin", np.vstack([V, V]), F + [[a + 9, 17, b + 9] for a, b in ((q, (q + 1) % 8) for q in range(8))], uv=np.zeros((18, 2)) + .3, col=rgba("f0ece2", .8), c0=(PLAIN + .5, 1, 99, 0))
            if lod == 0:
                a = np.array([math.cos(turn), math.sin(turn)])
                for sg in (1, -1):
                    w = city.wall_class(p - a * .3 * sg + np.array([a[1], -a[0]]) * .225 * sg, p + a * .3 * sg + np.array([a[1], -a[0]]) * .225 * sg, z)
                    letters(m, w, "VALET", .3, .78, .145, .006, rgba("c9ad74", .3), FONTS[0], .12, .5)
