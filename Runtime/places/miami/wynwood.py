"""Wynwood and Midtown, km 14 to 21 of the set path: painted warehouses, galleries and workshops, new flats, yards behind fences, overhead wires.

Plugged in by style.py. A house gets a kit (`finish`), then `facade` draws its walls at levels 0 and 1 instead of the window grid of wg_buildings: openings of any size and place are real holes,
and a painted wall IS the mural (same quads), so paint costs no second layer and can never cross a window. Levels 2 and 3 keep the plain shell with the murals on it.
All walls, bare or painted, are one material, "mural": the shader works out concrete block, brick and panel joints and reads the picture only where there is one.
Everything is drawn by rng(place, house id, purpose): a rebuild is identical.
"""
import json
import math
import os
import types

import numpy as np
from shapely.geometry import LineString, Point, Polygon, box

import wg_common as C

HERE = os.path.dirname(os.path.abspath(__file__))
S = C.srgb
KM, KM_CORE, KM_WIRE = (14.0, 21.0), (16.5, 19.7), (16.3, 19.0)      # the whole piece; the streets of the painted warehouses; wooden poles. path() pulls the ends after km 19 to their places: where the drive reaches the bay, and where it leaves for the Design District (no murals, wires or yard fences there: design.py)
BAY, NORTH = -1760.0, -3392.0                                              # x east: shore at the Julia Tuttle Causeway; 36th Street where the drive turns into North Miami Avenue
MASONRY = dict(plaster=0.0, block=.3, brick=.6, panel=.8)

STYLES = {
    # low: levels 2 and 3 only see a blank wall (windows under 0.25 m are skipped by the grid)
    "warehouse": dict(fh=3.3, gh=4.2, bay=8.0, w=.15, h=.3, sill=1.0, par=.7, frame="slider", shops=False, mat="wall", age=(.35, .95), pitched=0, wall=["d9d4c8", "cfc8b8", "e4d5c4", "c8c2b4", "ddd6c8"]),
    # new flats: beyond 620 m the facade shader draws these bays
    "midtown": dict(fh=3.15, gh=4.9, bay=3.9, w=2.3, h=2.2, sill=.25, par=1.1, frame="slider3", shops=False, mat="wall", age=(.03, .3), pitched=0, wall=["f0eeea", "e6e4df", "dcdad4", "c9c9c6", "f4f3f0"]),
}
#        painted fronts of the district: body, base band
PAINT = [("ece8df", "8f8c86"), ("e9e6de", "2b2c2e"), ("2a2b2d", "2a2b2d"), ("3b3f42", "232527"), ("d98f9b", "c97b88"), ("1f7f86", "17626a"), ("d9a441", "b98630"), ("b9b5ac", "8d8a83"), ("27468f", "1d3569"), ("c4543c", "9c3f2c"), ("9fb9a6", "7c9884"), ("f1efe9", "e2dfd7"),
         ("e7c9a9", "b97f5a"), ("a9c4cf", "6f8f9d"), ("5b6b52", "3f4b39"), ("8c3f33", "6e2f27"), ("d8d2c4", "57544d"), ("c9cdc6", "7f8a80")]
BRICK = ["8a4a35", "7a4232", "96573c", "a06a4a", "e4ddd0", "d5d0c4"]
CANVAS = ["2e4a3f", "b5432f", "1f3f5c", "c9a24a", "2b2c2e", "d8d2c4", "8f2f3a", "4f7d78"]
METAL = ["b9bcbb", "8f979a", "d8d6ce", "55595b", "2f3234", "74807a"]
FLAT_ACC = ["2e3134", "4a4d4f", "8a5a3a", "a8582f", "1f6f78", "b98b2f", "7b8b8f", "5d3f33"]


def rgba(h, a=.6, k=1.0):
    return np.array([*np.clip(S(h) * k, 0, .9), a])


# ---------------------------------------------------------------- the set path
_line = None


def path():
    """(points x east y north, km) every 5 m between km 14 and 21."""
    global _line, KM, KM_CORE
    if _line is None:
        L = json.load(open(os.path.join(C.ROOT, "Runtime", "director", "paths", "miami.json")))["line"]
        x, z = np.array(L)[3600:, 0], np.array(L)[3600:, 2]        # after km 18
        at = lambda e: 18.0 + float(np.argmax((x > e) & (z > -3850) & (z < -3600))) / 200
        KM, KM_CORE = (KM[0], at(BAY)), (KM_CORE[0], at(NORTH))
        i = np.arange(int(KM[0] * 200), int(KM[1] * 200) + 1)
        _line = np.array([(L[k][0], -L[k][2]) for k in i]), i / 200.0
    return _line


def near(p):
    """Distance of points to the path and the km there."""
    pts, km = path()
    d = np.hypot(*(np.atleast_2d(p)[:, None, :2] - pts[None]).transpose(2, 0, 1))
    i = np.unravel_index(int(np.argmin(d)), d.shape)
    return float(d[i]), float(km[i[1]])


def classify(city, h):
    if h.kind in ("roof", "shelter", "carport", "parking"):
        return None
    if getattr(h, "z_min", None):                                  # an upper volume follows the flats it stands on
        o = next((o for o in reversed(city.houses[-12:]) if o.id == h.part_of), None)
        h.under = getattr(o, "wyn", None)
        if h.under and not h.under["flat"] and h.under["kit"] != "metal" and h.H - h.z_min < 9:
            h.km = o.km
            return "masonry", "warehouse"                          # the upper floor of a workshop is built like the floor below
        return ("masonry", "midtown") if h.under and h.under["flat"] else None
    pts, _ = path()
    c = np.asarray(h.poly.exterior.coords)[:-1, :2]
    lo, hi = pts.min(0) - 90, pts.max(0) + 90
    if (c.max(0) < lo).any() or (c.min(0) > hi).any():
        return None
    d, km = near(np.vstack([c, (c + np.roll(c, -1, 0)) / 2]))
    h.km = km
    if 3.2 < h.H < 11 and (d < 34 or d < 110 and h.area > 170) and KM[0] <= km <= KM[1]:
        h.far = d
        return "masonry", "warehouse"
    if 11 <= h.H < 46 and d < 70 and h.area > 160 and KM[0] <= km <= KM[1]:
        return "masonry", "midtown"
    return None


def finish(city, h):
    if h.style != "masonry" or h.st.get("bay") not in (8.0, 3.9):
        return
    if getattr(h, "under", None):
        h.wyn = h.under
        if h.wyn["flat"]:
            h.km = 0.0
        else:
            h.wyn = dict(h.wyn, upper=True, band=None)
        return
    r = C.rng(city.D["seed"], h.id, "wyn")
    y = dict(flat=h.st["bay"] == 3.9)
    if y["flat"]:
        y["acc"], y["acc2"] = [FLAT_ACC[int(i)] for i in r.choice(len(FLAT_ACC), 2, replace=False)]
        y["bay"] = float(r.uniform(3.5, 4.3))
        y["pat"] = ["LWL", "LLF", "WLLW", "LFLW", "FLLF", "LWWL"][int(r.integers(6))]
        y["frame"], y["rail"], y["solid"] = r.random() < .6, int(r.integers(3)), r.random() < .35
    else:
        y["core"] = KM_CORE[0] <= h.km <= KM_CORE[1]
        y["kit"] = str(r.choice(["warehouse", "gallery", "workshop", "metal", "shops"], p=[.33, .25, .15, .05, .22] if y["core"] else [.16, .20, .08, .02, .54]))
        if y["kit"] == "metal" and max(np.hypot(*np.diff(np.asarray(h.poly.exterior.coords)[:, :2], axis=0).T)) > 11:
            y["kit"] = "workshop"                                  # a long sheet wall is a bare wall
        y["mas"] = str(r.choice(["plaster", "block", "brick", "panel"], p=[.44, .33, .12, .11]))
        k = PAINT[int(r.integers(len(PAINT)))]
        if y["mas"] == "brick":
            k = (BRICK[int(r.integers(len(BRICK)))], "2b2c2e")
        y["band"] = k[1] if r.random() < .55 else None
        h.wall = np.clip(S(k[0]) * r.uniform(.88, 1.02), .015, .86)
        y["crown"] = str(r.choice(["flat", "step", "steps", "raise", "gable"], p=[.42, .2, .12, .16, .10]))
        h.trim = h.wall * .92 if r.random() < .6 else S(k[1])
        y["metal"] = METAL[int(r.integers(len(METAL)))]
    h.wyn = y


# ---------------------------------------------------------------- pictures
def table():
    if not hasattr(table, "d"):
        p = os.path.join(C.ROOT, "Runtime", "facades", "murals.json")
        j = json.load(open(p)) if os.path.exists(p) else dict(murals=[], small=[])
        table.d = j["murals"], {k: [m for m in j["small"] if m["kinds"][0] == k] for k in ("tag", "paste", "shutter", "door")}
    return table.d


def crop(m, pw, ph, r):
    """Part of picture m that fills pw x ph metres without stretching it: (u left, v at the foot, u right, v at the top)."""
    u0, vt, u1, vb = m["uv"]
    a, b = m["m"][0] / m["m"][1], pw / ph
    if b > a:                                                      # wall longer than the picture: cut above and below
        k = (vb - vt) * (1 - a / b)
        o = k * r.uniform(.25, .6)
        vt, vb = vt + o, vb - (k - o)
    else:
        k = (u1 - u0) * (1 - b / a)
        o = k * r.uniform(.3, .7) if not m["id"].startswith("word") else 0
        u0, u1 = u0 + o, u1 - (k - o)
    if not m["id"].startswith("word") and r.random() < .5:
        u0, u1 = u1, u0
    return u0, vb, u1, vt


def fill(ops, zones, L, body, seed, bent=False):
    """Windows for what is still blank: no stretch of a storey stays without opening or paint for more than 5.5 m.
    bent: a short side of a curved front; it takes its piece of a window band."""
    ops, n = list(ops), max(1, int(round((body + .7) / 3.6)))
    for f in range(n):
        lo, hi = f * body / n, (f + 1) * body / n
        v1 = min(hi - .4, lo + 2.75) if f == 0 else hi - .55
        v0 = v1 - (1.15 if n == 1 or f else 1.05)
        e = sorted([(o[0], o[1]) for o in ops if o[2] < v1 + .3 and o[3] > v0 - .3] + [(z[0], z[1]) for z in zones if z[5] is not None and z[3] > v1])
        at = 0.0
        for a, b in e + [(L, L)]:
            g = a - at
            if g > (1.25 if bent else 5.4) and v0 > lo + .5:
                k = max(1, int(g / 4.4))
                hw = g / k / 2 - .17 if bent else min(1.15, g / k * .28)
                ops += [(float(x - hw), float(x + hw), float(v0), float(v1), "high" if f == 0 or n == 1 else "upper", {"flat": 1}) for x in at + (np.arange(k) + .5) * g / k]
            at = max(at, b)
    return ops


def onstreet(w):
    """The wall shows its face to the street: doors and shop fronts belong here."""
    pts, _ = path()
    mid = w.a + w.t * w.L / 2
    d = np.hypot(*(pts - mid).T)
    j = int(np.argmin(d))
    return w.hide <= 0 and (w.front or float(w.n @ (pts[j] - mid)) / max(d[j], .1) > .75 and d[j] < 40)


def plan(city):
    """Which walls are painted: {(house id, side): [(u0, u1, v0, v1, crop, night cd/m2)]}. In the order of the drive, so that the same picture never comes twice within 300 m."""
    if getattr(city, "_wyn_plan", None) is not None:
        return city._wyn_plan
    big = table()[0]
    out, used, rows = {}, {m["id"]: -9.0 for m in big}, []
    pts, kms = path()
    seen = getattr(city, "seen", None)
    for h in city.houses:
        if not getattr(h, "wyn", None) or getattr(h, "km", 0) < KM[0] or h.km > KM[1] or h.wyn.get("kit") == "metal":
            continue
        for w in city.walls(h):
            if w.L < 5 or w.hide > 1.5 or seen is not None and str(w.k) not in seen.get(h.id, {}):
                continue
            m = w.a + w.t * w.L / 2
            d = np.hypot(*(pts - m).T)
            j = int(np.argmin(d))
            if d[j] > 75 or w.n @ (pts[j] - m) < -4:
                continue
            rows.append((float(kms[j]), h, w, float(w.n @ (pts[j] - m) / max(d[j], .1))))
    rows.sort(key=lambda q: (q[0], q[1].id, q[2].k))
    for km, h, w, face in rows:
        r = C.rng(city.D["seed"], h.id, "paint", w.k)
        flat = h.wyn["flat"]
        street = face > .5
        core = KM_CORE[0] <= km <= KM_CORE[1]
        if not core:                                               # Midtown and Edgewater: windows instead (fill)
            continue
        if flat:
            p = .0 if street or w.front else .55
        elif h.wyn.get("upper"):
            p = .0                                                 # upper floors keep their wall and their windows
        elif street or w.front:
            p = {"warehouse": .85, "gallery": .42, "workshop": .55, "shops": .22}[h.wyn["kit"]]
        else:                                                      # sides and backs have few openings: a long one is never left bare
            p = 1.0 if w.L > 12 else .7
        if r.random() > p and (flat or w.L < 7.5 or len(low_ops(city, h, w, C.rng(city.D["seed"], h.id, "low", w.k), h.roof_z - h.base + h.par, onstreet(w))) > (w.L >= 12)):
            continue                                               # a long wall without openings is always painted
        top = h.roof_z - h.base + (h.par if not h.pitched else 0)
        lo, hi = (max(h.gh, .3), top - 1.2) if flat else (0.0, top)      # a blank party wall of the flats is painted above the ground floor
        ph = hi - lo
        a, b = (0.0, w.L)
        if not flat and w.L > 16 and r.random() < .35:             # part of the front stays plain
            cut = r.uniform(.22, .4) * w.L
            a, b = (cut, w.L) if r.random() < .5 else (0.0, w.L - cut)
        n = max(1, int(round((b - a) / (2.35 * ph)))) if not flat else 1
        cuts = np.linspace(a, b, n + 1)
        cuts[1:-1] += r.uniform(-.12, .12, n - 1) * (b - a) / n
        q = []
        for u0, u1 in zip(cuts[:-1], cuts[1:]):
            if n > 2 and r.random() < .12:
                continue
            asp = (u1 - u0) / ph
            fits = lambda m: not m["id"].startswith("word") or 1 < asp / (m["m"][0] / m["m"][1]) < 1.3      # lettering is never cut
            free = sorted((abs(math.log(m["m"][0] / m["m"][1] / asp)) + 1.6 * max(0, .3 - (km - used[m["id"]])) / .3 * 3 + .35 * r.random(), m["id"]) for m in big if fits(m))
            if not free:
                break
            m = next(m for m in big if m["id"] == free[0][1])
            used[m["id"]] = km
            q.append((float(u0), float(u1), lo, hi, crop(m, u1 - u0, ph, r), float(m["night"]), m["id"]))
        if q:
            out[(h.id, int(w.k))] = q
    city._wyn_plan = out
    return out


# ---------------------------------------------------------------- wall with holes
def compose(m, h, w, lo, top, ops, zones, lod, seed, band=None):
    """Fill the wall from lo to top except the openings ops [(u0, u1, v0, v1)]. zones: [(u0, u1, v0, v1, colour or None, crop, night)]; a zone with a crop is painted."""
    L = w.L
    U = {0.0, L}
    for q in list(ops) + list(zones):
        U.update((float(np.clip(q[0], 0, L)), float(np.clip(q[1], 0, L))))
    U = np.array(sorted(U))
    U = U[np.r_[True, np.diff(U) > 1e-3]]
    U[-1] = L
    age = .25 + .7 * h.age
    done = {}
    for a, b in zip(U[:-1], U[1:]):
        c = (a + b) / 2
        V = {lo, top}
        if lo < 0 < top:
            V.add(0.0)
        if band and lo < band[0] < top:
            V.add(band[0])
        O = [o for o in ops if o[0] < c < o[1]]
        Z = [z for z in zones if z[0] < c < z[1]]
        for q in O + Z:
            V.update(float(np.clip(x, lo, top)) for x in q[2:4])
        V = sorted(V)
        for v0, v1 in zip(V[:-1], V[1:]):
            e = (v0 + v1) / 2
            if v1 - v0 < 1e-3 or any(o[2] < e < o[3] for o in O):
                continue
            z = next((i for i, z in enumerate(zones) if z[0] < c < z[1] and z[2] < e < z[3]), None) if e > 0 else None
            sill = next((v1 for o in O if abs(o[2] - v1) < 1e-3 and v1 > .4), 0.0)
            done.setdefault((round(v0, 3), round(v1, 3), z, round(sill, 3)), []).append([a, b])
    for (v0, v1, z, sill), spans in done.items():
        S_ = [spans[0][:]]
        for a, b in spans[1:]:
            if a - S_[-1][1] < 1e-6:
                S_[-1][1] = b
            else:
                S_.append([a, b])
        u0, u1 = np.array(S_).T
        k = np.ones(len(u0))
        P = w.rect(u0, u1, v0 * k, v1 * k)
        uv = np.stack([np.stack(x, -1) for x in ((u0, v0 * k), (u1, v0 * k), (u1, v1 * k), (u0, v1 * k))], 1)
        Z = zones[z] if z is not None else None
        if Z is not None and Z[5] is not None:
            q = Z[5]
            f = lambda u, v: np.stack([q[0] + (u - Z[0]) / (Z[1] - Z[0]) * (q[2] - q[0]), q[1] + (v - Z[2]) / (Z[3] - Z[2]) * (q[3] - q[1])], -1)
            m.quads("mural", P, uv=np.stack([f(uv[:, i, 0], uv[:, i, 1]) for i in range(4)], 1), uv2=uv, col=np.array([*h.wall, age]), c0=(house(h, seed), h.base, top, Z[6]))
            continue
        col = Z[4] if Z is not None and Z[4] is not None else band[1] if band and v1 <= band[0] + 1e-3 else h.wall
        plain(m, h, P, uv, [*col[:3], age], seed, top, L if corner(h, w) else 0.0, sill)


def house(h, seed):
    """CUSTOM0.x of a wall: the house's number, and in its fraction what the house is built of."""
    y = getattr(h, "wyn", None) or {}
    return math.floor(seed * 97) + MASONRY[y.get("mas", "plaster")]


def plain(m, h, P, uv, col, seed, top, L=0.0, sill=0.0, mas=None):
    """Bare wall: P (k, 4, 3), uv metres along and up. L: length of the wall, for its worn corners (0: none)."""
    x = house(h, seed) if mas is None else math.floor(seed * 97) + MASONRY[mas]
    m.quads("mural", P, uv=np.broadcast_to([L / 128, 0.0], (4, 2)), uv2=np.broadcast_to(np.asarray(uv, float).reshape(-1, 4, 2), (len(np.asarray(P).reshape(-1, 4, 3)), 4, 2)), col=np.asarray(col, float), c0=(x, h.base, top, -8.0 - sill))


def slats(m, h, P, col, seed):
    """Bare roller door, drawn by the material of the walls."""
    P = np.asarray(P, float).reshape(-1, 4, 3)
    L, v = float(np.hypot(*(P[0, 1] - P[0, 0])[:2])), P[0, [0, 0, 2, 2], 2] - h.base
    m.quads("mural", P, uv=np.zeros((4, 2)), uv2=np.stack([[0, L, L, 0], v], -1)[None], col=np.array([*col[:3], .6]), c0=(math.floor(seed * 97), h.base, v[2] + 9, 101.0))


def corner(h, w):
    """Both ends of the wall are corners of the house, not joints of a curved or bent front: only corners wear."""
    q = np.asarray(h.poly.exterior.coords)[:-1, :2]
    d = np.roll(q, -1, 0) - q
    d /= np.maximum(np.hypot(*d.T)[:, None], 1e-6)
    k = w.k
    return bool(d[k - 1] @ d[k] < .85 and d[(k + 1) % len(d)] @ d[k] < .85)


def bits(m, w, u0, u1, v0, v1, w0, w1, col, faces="flrtb", nits=0.0, metal=0.0, rust=.3):
    w.box(m, "wyn_bits", u0, u1, v0, v1, w0, w1, col, faces, c0=(nits, metal, rust, 0))


def reveal(m, h, w, u0, u1, v0, v1, d, col, seed, floor=True):
    P, o = w.p, np.ones(1)
    a, b, y0, y1 = u0 * o, u1 * o, v0 * o, v1 * o
    z = 0 * o
    Q = [([P(a, y0, z), P(a, y0, z - d), P(a, y1, z - d), P(a, y1, z)], .86), ([P(b, y0, z - d), P(b, y0, z), P(b, y1, z), P(b, y1, z - d)], .86), ([P(a, y1, z - d), P(b, y1, z - d), P(b, y1, z), P(a, y1, z)], .7)]
    if floor:
        Q.append(([P(a, y0, z), P(b, y0, z), P(b, y0, z - d), P(a, y0, z - d)], .95))
    for q, k in Q:
        plain(m, h, np.stack(q, 1), [[0, v0], [d, v0], [d, v1], [0, v1]], [*np.asarray(col)[:3] * k, .5], seed, v1 + 9, mas="plaster")


def glass(m, w, u0, u1, v0, v1, d, floor, height, kind, r, grid=(0, 0), curtain=None, room=0):
    """One pane. kind 1 home, 2 shop with a photographed room, 4 office, 6 gallery (white room with pictures). grid: metres between bars that the shader draws (far levels); 0: they are geometry."""
    s = .4
    W = u1 - u0
    seed = room if kind == 2 else math.floor(r.random() * 997)
    uv = np.array([[s, v0 - floor], [s + W, v0 - floor], [s + W, v1 - floor], [s, v1 - floor]])
    c = curtain if curtain is not None else S(["e9e4d8", "f2f0ea", "cdc4b2", "b9c0c2", "dcd6ca"][int(r.integers(5))])
    m.quads("wyn_glass", w.rect(u0, u1, v0, v1, -d), uv=uv, uv2=(W + 2 * s, height), col=np.array([*c, r.random()]), c0=(seed, kind, round(grid[0], 2), round(grid[1], 2)))


def bars(m, w, u0, u1, v0, v1, d, nx, ys, col, fw=.05, deep=.05):
    """Frame, nx columns, horizontal bars at heights ys."""
    k = dict(rust=.1)
    bits(m, w, u0, u0 + fw, v0, v1, -d, -d + deep, col, "fr", **k)
    bits(m, w, u1 - fw, u1, v0, v1, -d, -d + deep, col, "fl", **k)
    bits(m, w, u0 + fw, u1 - fw, [v0, v1 - fw], [v0 + fw, v1], -d, -d + deep, col, "ftb", **k)
    if nx > 1:
        x = u0 + (u1 - u0) * np.arange(1, nx) / nx
        bits(m, w, x - fw * .4, x + fw * .4, v0 + fw, v1 - fw, -d, -d + deep * .8, col, "flr", **k)
    for y in ys:
        bits(m, w, u0 + fw, u1 - fw, y - fw * .4, y + fw * .4, -d, -d + deep * .75, col, "ftb", **k)


def painted(m, w, rect, d, uv, h, top, seed, night, col, ribs=False):
    u0, u1, v0, v1 = rect
    a, vb, b, vt = uv
    n = (max(abs(night), .02) + (100 if ribs else 0)) * (-1 if not ribs else 1)      # over 100: metal slats; below zero: cut out along the picture's alpha
    m.quads("mural", w.rect(u0, u1, v0, v1, d), uv=np.array([[[a, vb], [b, vb], [b, vt], [a, vt]]]), uv2=np.array([[[u0, v0], [u1, v0], [u1, v1], [u0, v1]]]), col=col, c0=(math.floor(seed * 97), h.base, top, n))


def small_uv(q):
    u0, vt, u1, vb = q["uv"]
    return u0, vb, u1, vt


# ---------------------------------------------------------------- low houses
def low_ops(city, h, w, r, top, street):
    """Openings of one wall of a low house: [(u0, u1, v0, v1, kind, extra)]."""
    L, k, ops = w.L, h.wyn["kit"], []
    body = h.roof_z - h.base
    two = body > 6.4
    if h.wyn.get("upper"):                                         # rows of steel windows, most of them in line with each other
        n, k = max(1, int(round(body / 3.6))), max(0, int((L - .6) / (2.7 + 1.6 * h.seed)))
        c = (np.arange(k) + .5) * L / max(k, 1)
        hw = min(L / max(k, 1) * .33, .85 + .45 * h.seed)
        return [(float(x - hw), float(x + hw), f * body / n + .85, min((f + 1) * body / n - .5, f * body / n + 2.5), "upper", {}) for f in range(n) for x in c] if body > 2.3 else []
    if not street or L < 3.2:                                      # side towards a yard: a door, a barred window, vents
        x = 1.0
        while x < L - 2.2:
            q = r.random()
            if q < .2:
                ops.append((x, x + .98, 0.0, 2.14, "door", {}))
            elif q < .55 and body > 3.4:
                ops.append((x, x + r.uniform(1.0, 1.9), 1.5, 2.5, "barred", {}))
            x += r.uniform(3.4, 7.0)
        if two and L > 4 and w.hide <= 0:                          # upper floor: a few windows, not in a row with the front
            n = int(L / r.uniform(3.4, 5.5))
            v0 = max(4.3, body - 2.5)
            ops += [(float(x - .55), float(x + .55), v0, min(v0 + 1.4, body - .45), "upper", {}) for x in (np.arange(n) + .5) * L / max(n, 1) if r.random() < .8 and body - .45 - v0 > .8]
        return ops
    if k == "shops":                                               # shops and cafes side by side, one or two shut for good
        n = max(1, int(round((L - .5) / r.uniform(4.0, 6.2))))
        c = (L - .5) / n
        hh = min(body - .95, r.uniform(2.9, 3.35))
        for i in range(n):
            a, b, q = .25 + i * c + .22, .25 + (i + 1) * c - .22, r.random()
            if q < .14:
                e = a + min(b - a, 3.4)
                ops.append((a, e, .02, hh, "roll", {}))
            elif b - a > 1.2:
                ops.append((a, b, .02, hh, "front", dict(room=int(r.choice([0, 1, 4, 6, 7, 8, 9])), awn=r.random() < .55, col=CANVAS[int(r.integers(len(CANVAS)))], stripe=r.random() < .25, name=int(r.integers(32)), door=int(r.integers(2)), D=float(r.uniform(.9, 1.5)))))
    x = r.uniform(.5, 1.1) if k != "shops" else L
    first = True
    while x < L - 1.7:
        left = L - x - .5
        q = r.random()
        if k == "gallery":
            wd, kind = (min(r.uniform(3.0, 5.4), left), "steel") if q < .66 else (min(r.uniform(2.9, 3.9), left), "sect") if q < .8 else (1.0, "door")
            gap = r.uniform(.35, 1.0) if r.random() < .6 else r.uniform(1.8, 4.5)
        elif k == "workshop":
            wd, kind = (min(r.uniform(3.0, 4.0), left), "roll") if q < .7 else (1.0, "door") if q < .85 else (min(r.uniform(1.4, 2.6), left), "barred")
            gap = r.uniform(.8, 2.2)
        else:
            wd, kind = (min(r.uniform(3.0, 4.4), left), "roll") if q < (.34 if not first else .55) else (1.0, "door") if q < .62 else (min(r.uniform(1.6, 3.4), left), "high")
            gap = r.uniform(2.0, 6.5)
        if wd < (.95 if kind == "door" else 1.3):
            break
        hh = {"steel": min(body - .75, r.uniform(3.0, 3.7)), "sect": min(body - .7, 3.1), "door": 2.16, "roll": min(body - .65, r.uniform(3.0, 3.9))}.get(kind)
        if kind == "high":
            v0 = min(2.7, body - 1.5)
            q = (x, x + wd, v0, min(v0 + 1.0, body - .4))
        elif kind == "barred":
            q = (x, x + wd, 1.05, min(2.35, body - .5))
        else:
            q = (x, x + wd, .02 if kind in ("roll", "sect", "door") else r.choice([.1, .45]), hh)
        if q[3] - q[2] > .6:
            ops.append((*map(float, q), kind, {}))
        x += wd + gap
        first = False
    if two:                                                        # upper floor: a row of steel windows on the bays of its own
        n = max(1, int(L / r.uniform(2.6, 3.6)))
        c = (np.arange(n) + .5) * L / n
        hw = min(L / n - .7, r.uniform(1.4, 2.4)) / 2
        v0 = max(4.3 if k != "shops" else 4.5, body - 2.7)
        if hw > .4 and body - .5 - v0 > .9 and r.random() < .75:
            ops += [(float(x - hw), float(x + hw), v0, min(v0 + 1.6, body - .45), "upper", {}) for x in c]
    return ops


def crown(m, h, w, r, top, zones, lod, seed):
    """Front parapet that is higher than the roof edge; returns its outline [(u0, u1, height)] for the coping."""
    L, k = w.L, h.wyn["crown"]
    if k == "flat" or L < 6:
        return [(0.0, L, top)]
    if k == "raise":
        q = [(0.0, L, top + r.uniform(.35, .9))]
    elif k == "step":
        a, b = L * r.uniform(.22, .34), L * r.uniform(.66, .78)
        q = [(0.0, a, top), (a, b, top + r.uniform(.5, 1.1)), (b, L, top)]
    elif k == "steps":
        a, u = L * r.uniform(.12, .2), r.uniform(.35, .6)
        q = [(0.0, a, top), (a, 2 * a, top + u), (2 * a, L - 2 * a, top + 2 * u), (L - 2 * a, L - a, top + u), (L - a, L, top)]
    else:                                                          # a gable in small steps reads as a slope and keeps every quad upright
        n, u = 9, r.uniform(.9, 1.6)
        e = np.linspace(0, L, n + 1)
        q = [(float(a), float(b), top + u * (1 - abs((a + b) / L - 1))) for a, b in zip(e[:-1], e[1:])]
    col = np.array([*h.wall, .5])
    P = w.p
    for i, (a, b, t) in enumerate(q):
        if t - top < .02:
            continue
        z = next((z for z in zones if z[5] is not None and z[0] - .01 <= (a + b) / 2 <= z[1]), None)
        f = np.array([[a, top], [b, top], [b, t], [a, t]])
        if z is not None:                                          # the painter went on over the step: last row of the picture's crop, stretched by the same scale
            s = (z[5][3] - z[5][1]) / (z[3] - z[2])
            uv = np.stack([z[5][0] + (f[:, 0].clip(z[0], z[1]) - z[0]) / (z[1] - z[0]) * (z[5][2] - z[5][0]), z[5][3] - s * (f[:, 1] - top) * .5], -1)
            m.quads("mural", w.rect(a, b, top, t), uv=uv[None], uv2=f[None], col=col, c0=(house(h, seed), h.base, t, z[6]))
        else:
            plain(m, h, w.rect(a, b, top, t), f, col, seed, t, L)
        plain(m, h, np.stack([P(b, top, -.22), P(a, top, -.22), P(a, t, -.22), P(b, t, -.22)])[None], f, col, seed, t)
        for u, o in ((a, q[i - 1][2] if i else top), (b, q[i + 1][2] if i + 1 < len(q) else top)):
            if t - o > .02:
                g = [P(u, o, -.22), P(u, o, 0), P(u, t, 0), P(u, t, -.22)]
                plain(m, h, np.stack(g if u == a else g[::-1])[None], [[0, o], [.22, o], [.22, t], [0, t]], col, seed, t)
    return q


def low(city, m, h, w, lod, top, foot, seed):
    y = h.wyn
    r = C.rng(city.D["seed"], h.id, "low", w.k)
    street = onstreet(w)
    if y["kit"] == "metal" and lod < 2:
        return metal_shed(city, m, h, w, lod, top, foot, seed, r, street)
    zones = [(q[0], q[1], q[2], q[3], None, q[4], q[5]) for q in plan(city).get((h.id, int(w.k)), [])]
    lo = max(foot, min(w.hide - 2.5, top - .2)) if w.hide > 0 else foot
    ops = low_ops(city, h, w, r, top, street) if w.hide <= 0 and lod < 2 else []
    bent = w.L <= 5.4 and not corner(h, w) and not ops
    if w.hide <= 0 and lod < 2 and (bent or not y.get("upper")):
        ops = fill(ops, zones, w.L, h.roof_z - h.base, h.seed, bent)
    band = (.7 + .6 * (h.seed * 7 % 1), S(y["band"])) if y["band"] and not zones else None
    if lod:                                                        # from 170 m the added windows lie flat on the wall: 2 triangles instead of a hole with its reveal
        for u0, u1, v0, v1, *_ in (o for o in ops if o[5].get("flat")):
            glass(m, w, u0, u1, v0, v1, -.02, v0 - .9, 3.4, 4, r, ((u1 - u0) / 2, (v1 - v0) / 2))
        ops = [o for o in ops if not o[5].get("flat")]
    compose(m, h, w, lo, top, [o[:4] for o in ops], zones, lod, seed, band)
    if w.hide > 0 or lod > 2:
        return
    crest = crown(m, h, w, r, top, zones, lod, seed) if street else [(0.0, w.L, top)]
    if lod > 1:
        return
    for a, b, t in crest:                                          # metal coping with a drip edge
        bits(m, w, a - .03, b + .03, t, t + .05, -.27, .05, rgba(y["metal"], .45), "flrtbk", metal=.3)
    shut, doors = table()[1]["shutter"], table()[1]["door"]
    wc = np.array([*h.wall, .25 + .7 * h.age])
    dark = rgba(["1c1d1f", "26282a", "33302b", "e4e2dc"][int(r.integers(4))], .45)
    rooms = [0, 1, 4, 6, 7, 8, 9]
    for u0, u1, v0, v1, kind, x in ops:
        W, H = u1 - u0, v1 - v0
        if kind == "front":
            front(city, m, h, w, lod, (u0, u1, v0, v1), x, h.wall * .95, dark, seed, r, (h.gh if h.n else top) - .1)
            continue
        c = (u0 + u1) / 2
        z = next((z for z in zones if z[5] is not None and z[0] < c < z[1]), None)
        rc = h.wall * .95
        fine = lod == 0
        if kind in ("roll", "door"):
            d = .24 if kind == "roll" else .12
            reveal(m, h, w, u0, u1, v0, v1, d, rc, seed, floor=False)
            e = (u0, u1, v0, v1)
            if z is not None and u0 > z[0] and u1 < z[1] and r.random() < .6:      # the picture runs across the door
                q = z[5]
                f = lambda u, v: (q[0] + (u - z[0]) / (z[1] - z[0]) * (q[2] - q[0]), q[1] + (v - z[2]) / (z[3] - z[2]) * (q[3] - q[1]))
                (a, vb), (b, vt) = f(u0, v0), f(u1, v1)
                painted(m, w, e, -d, (a, vb, b, vt), h, top, seed, 0, wc, ribs=kind == "roll")
            elif kind == "roll" and shut and r.random() < .4:
                painted(m, w, e, -d, small_uv(shut[int(r.integers(len(shut)))]), h, top, seed, 0, wc, ribs=True)
            elif kind == "roll":
                slats(m, h, w.rect(*e, -d), rgba(METAL[int(r.integers(len(METAL)))], 1), seed)
            elif doors and r.random() < .35:
                painted(m, w, e, -d, small_uv(doors[int(r.integers(len(doors)))]), h, top, seed, 0, wc)
                bits(m, w, u0, u1, v0, v1, -d - .01, -d - .005, rgba(y["metal"], .5), "f")
            else:
                bits(m, w, u0, u1, v0, v1, -d - .05, -d, rgba(["33383b", "6b7072", "8c2f24", "1f4f55", "d8d5cc"][int(r.integers(5))], .5), "f", rust=.6)
            if fine and kind == "roll":
                g = rgba(y["metal"], .5)
                bits(m, w, [u0, u1 - .07], [u0 + .07, u1], v0, v1, -d, -d + .07, g, "flr", metal=.4, rust=.6)
                bits(m, w, u0 - .06, u1 + .06, v1 - .02, v1 + .34, 0, .3, g, "flrtb", metal=.3, rust=.7)       # drum housing over the opening
                bits(m, w, u0 + .1, u1 - .1, v0, v0 + .09, -d, -d + .05, rgba("2b2b2b", .8), "ft")
                bits(m, w, c - .16, c + .16, v0 + .75, v0 + .8, -d, -d + .05, rgba("202020", .5), "ftb")
                for u in (u0 - .32, u1 + .32):                     # guard posts, safety yellow long ago
                    if r.random() < .5 and y["kit"] != "shops":
                        bits(m, w, u - .07, u + .07, foot, 1.0, .42, .56, rgba("c9a02a", .6), "flrt", rust=.9)
            if fine and kind == "door":
                bits(m, w, [u0 - .05, u1, u0 - .05], [u0, u1 + .05, u1 + .05], [v0, v0, v1], [v1, v1, v1 + .05], -.03, .015, dark, "flrt")
                bits(m, w, u1 - .16, u1 - .1, 1.0, 1.14, -d, -d + .06, rgba("c8c8c4", .3), "flrtb", metal=.8)
                bits(m, w, c - .11, c + .11, v1 + .28, v1 + .44, 0, .17, rgba("34373a", .5), "flrt")          # wall pack over the door
                bits(m, w, c - .09, c + .09, v1 + .275, v1 + .28, .02, .15, rgba("fff0d8", .4), "b", nits=2600)
            continue
        two = kind == "upper"
        d = .2 if kind != "steel" else .16
        reveal(m, h, w, u0, u1, v0, v1, d, rc, seed)
        k, room = (4, 0) if two or kind in ("high", "barred") else ((6, 0) if y["kit"] == "gallery" and seed < .62 else (2, rooms[int((seed * 31 + u0) % len(rooms))]))
        nx = max(1, int(round(W / (1.15 if kind == "steel" else .85 if kind == "sect" else .8))))
        ys = {"steel": [v0 + .0 + H * .72] + ([v0 + H * .36] if seed > .5 else []), "sect": list(v0 + H * np.arange(1, 5) / 5)}.get(kind, [v0 + H * .5])
        glass(m, w, u0, u1, v0, v1, d, 0.0 if not two else v0 - .9, 3.4 if two else max(v1 + .4, 3.4), k, r, (0, 0) if fine else (W / nx, H / (len(ys) + 1)), room=room)
        if fine:
            bars(m, w, u0, u1, v0, v1, d, nx, ys, dark)
            if kind == "barred" or kind == "high" and seed > .6 and not x.get("flat"):   # burglar bars
                x = np.arange(u0 + .07, u1 - .03, .125)
                g = rgba("2a2a2a" if seed > .4 else "dcdad4", .6)
                bits(m, w, x - .008, x + .008, v0 + .02, v1 - .02, -.05, -.034, g, "flr", rust=.8)
                bits(m, w, u0, u1, [v0 + .12, v1 - .15], [v0 + .15, v1 - .12], -.05, -.03, g, "ftb", rust=.8)
            if not two and v0 > .3:
                bits(m, w, u0 - .05, u1 + .05, v0 - .07, v0, 0, .06, np.array([*rc, .85]), rust=0)
        if kind == "steel" and W > 2.6 and seed * 7 % 1 < .5:      # flat steel canopy on two rods
            t = v1 + .12
            bits(m, w, u0 - .25, u1 + .25, t, t + .12, 0, 1.25, dark, "flrtb")
            if fine:
                bits(m, w, [u0 + .1, u1 - .13], [u0 + .13, u1 - .1], t + .12, min(t + .95, top - .1), .02, .05, dark, "flr")
    if street and lod <= 1 and y["kit"] == "gallery" and w.L > 7 and top - 3.9 > .7:       # lettering board of an invented house
        n = int(r.integers(32))
        s = min(.55, (top - 3.9) * .6)
        x = r.uniform(.6 + 3 * s, max(.7 + 3 * s, w.L - .6 - 3 * s))
        if x + 3 * s < w.L and not zones:
            if lod == 0:
                city.sign(m, w, x - 3 * s, x + 3 * s, 3.95, 3.95 + s, .05, n)
            bits(m, w, x - 3 * s, x + 3 * s, 3.95, 3.95 + s, 0, .048, dark, "lrtb")
    if lod:
        return
    if y.get("upper"):
        return
    services(city, m, h, w, r, top, foot, ops, y, seed, street)
    clutter(m, h, w, r, top, ops, zones, seed, wc)


def front(city, m, h, w, lod, q, x, rc, dark, seed, r, over):
    """Shop front: one photographed room behind a frame with a door, a stall riser, a board with an invented name, often an awning. over: height up to which board and awning may reach."""
    u0, u1, v0, v1 = q
    W, d = u1 - u0, .24
    reveal(m, h, w, u0, u1, v0, v1, d, rc, seed)
    glass(m, w, u0, u1, v0, v1, d, 0.0, max(3.2, v1 + .3), 2, r, (0, 0) if lod == 0 else (W / max(1, round(W / 1.4)), 0), room=x["room"])
    e = (u0, u0 + 1.0) if x["door"] == 0 else (u1 - 1.0, u1)       # the door
    g = (e[1], u1) if x["door"] == 0 else (u0, e[0])               # the window beside it
    acc = rgba(x["col"], .6, .8)
    if W > 1.9:
        bits(m, w, g[0], g[1], v0, .46, -d, -d + .07, acc, "flrt", rust=.15)
    if lod == 0:
        n = max(1, int(round((g[1] - g[0]) / 1.5)))
        bars(m, w, *g, .46, v1, d, n, [2.45] if v1 > 2.9 else [], dark, .06, .07)
        bars(m, w, *e, v0, v1, d, 1, [2.2], dark, .075, .08)
        k = e[1] - .17 if x["door"] == 0 else e[0] + .14
        bits(m, w, k, k + .03, .9, 1.25, -d + .08, -d + .12, rgba("c8c8c4", .3), "flrtb", metal=.8)
    H0 = v1 - .12
    if x["awn"]:
        H1, D, P = min(v1 + .55, over), x["D"], w.p
        c = np.array([*S(x["col"]) * .9, 1.0 if x["stripe"] else .3])
        uv = np.array([[0, 0], [W, 0], [W, 1], [0, 1]])
        cloth = "awning" if lod == 0 else "wyn_bits"               # from 170 m on one surface less
        c[3] = c[3] if lod == 0 else .9
        m.quads(cloth, np.stack([P(u0, H0, D), P(u1, H0, D), P(u1, H1, .02), P(u0, H1, .02)])[None], uv=uv, col=c)
        m.quads(cloth, np.stack([P(u0, H0 - .24, D), P(u1, H0 - .24, D), P(u1, H0, D), P(u0, H0, D)])[None], uv=uv * [1, .24], col=c)
        for u, a in ((u0, 1), (u1, -1)):
            m.add(cloth, np.stack([P(u, H0, D), P(u, H1, .02), P(u, H0, .02)]), [[0, 1, 2]] if a < 0 else [[0, 2, 1]], uv=[[0, 0], [1, 1], [1, 0]], col=c)
        z = H1 + .08
    else:
        z = v1 + .14
    sh = min(W * .86 / 6, over - z, .62)
    if sh > .24:
        c = (u0 + u1) / 2
        bits(m, w, c - sh * 3, c + sh * 3, z, z + sh, 0, .10, dark, "lrtb")
        if lod == 0:
            city.sign(m, w, c - sh * 3, c + sh * 3, z, z + sh, .102, x["name"])


def services(city, m, h, w, r, top, foot, ops, y, seed, street):
    """What hangs on every warehouse wall: downpipes from scuppers, meters and conduit, lamps, a vent, a cooler."""
    L = w.L
    clear = lambda a, b, v0=0, v1=9: not any(o[0] - .06 < b and o[1] + .06 > a and o[2] < v1 and o[3] > v0 for o in ops)
    g = rgba(y["metal"], .55)
    for x in np.arange(r.uniform(.4, 1.4), L - .3, r.uniform(8, 13)) if L > 9 or corner(h, w) and L > 5 else ():
        x = next((q for q in (x, x + .8, x - .8, x + 1.7) if .2 < q < L - .2 and clear(q - .1, q + .1)), None)
        if x is None:
            continue
        t = h.roof_z - h.base
        bits(m, w, x - .14, x + .14, t - .3, t - .02, 0, .2, g, "flrtb", metal=.3, rust=.8)
        bits(m, w, x - .05, x + .05, .18, t - .3, .025, .125, g, "flr", metal=.3, rust=.8)
        for v in np.arange(1.2, t - .5, 1.9):
            bits(m, w, x - .075, x + .075, v, v + .035, 0, .13, g, "flrtb", metal=.3)
        bits(m, w, x - .05, x + .05, .08, .2, .05, .24, g, "flrtb", metal=.3, rust=1.)
    x = r.uniform(.6, max(.7, L - 1.6))
    if L > 6 and clear(x - .2, x + 1.1):                          # meters
        e = rgba("8e9496", .5)
        for i in range(int(r.integers(1, 4))):
            bits(m, w, x + i * .36, x + .28 + i * .36, 1.25, 1.75, 0, .15, e, "flrtb", metal=.4, rust=.5)
            bits(m, w, x + .06 + i * .36, x + .22 + i * .36, 1.5, 1.68, .15, .22, rgba("30363a", .2), "flrtb")
        bits(m, w, x + .12, x + .16, 1.75, top - .5, 0, .05, e, "flr", metal=.4, rust=.6)
        bits(m, w, x + .12, x + .16, foot, 1.25, 0, .05, e, "flr", metal=.4, rust=.6)
    if street:
        for x in np.arange(r.uniform(1.2, 2.5), L - .5, 4.6):      # barn lamps on bent arms; the wash on the painting comes from the mural shader
            v = min(top - .35, 4.9)
            if clear(x - .3, x + .3, v - .5, v + .4) and L > 7:
                k = rgba("1d1f21", .5)
                bits(m, w, x - .015, x + .015, v + .1, v + .13, 0, .55, k, "flrtb")
                bits(m, w, x - .015, x + .015, v, v + .13, .52, .55, k, "flr")
                bits(m, w, x - .17, x + .17, v - .1, v, .36, .7, k, "flrt")
                bits(m, w, x - .13, x + .13, v - .1, v - .095, .4, .66, rgba("ffe2b8", .5), "b", nits=3200)
    for _ in range(int(L / 11) if (h.id, int(w.k)) not in plan(city) else 0):      # no vent in the eye of a portrait
        x, v = r.uniform(.5, L - 1.2), h.roof_z - h.base - r.uniform(.75, 1.1)
        if clear(x - .1, x + .9, v - .4, v + .7) and v > 2.6:
            if r.random() < .5:
                s = np.arange(5) * .085
                bits(m, w, x, x + .5, v + s, v + s + .055, 0, .05, rgba("9b9d99", .6), "ftb", rust=.7)
            else:                                                  # window cooler on a bracket, stained wall below it
                bits(m, w, x, x + .66, v - .02, v + .42, 0, .46, rgba("d0cdc2", .6), "flrtb", rust=.8)
                bits(m, w, x + .05, x + .61, v + .04, v + .36, .46, .465, rgba("4c4e4c", .8), "f")


def clutter(m, h, w, r, top, ops, zones, seed, wc):
    """Tags along the foot, paste-ups beside doors."""
    tags, paste = table()[1]["tag"], table()[1]["paste"]
    x = r.uniform(.3, 2.0)
    while tags and x < w.L - 2.2:
        s = r.uniform(.7, 1.25)
        q = (x, x + 2.1 * s, r.uniform(.3, .9), 0)
        q = (*q[:3], q[2] + .95 * s)
        if r.random() < (.34 if not zones else .12) and q[1] < w.L - .1 and not any(o[0] < q[1] and o[1] > q[0] and o[2] < q[3] for o in ops):
            painted(m, w, q, .006, small_uv(tags[int(r.integers(len(tags)))]), h, top, seed, 0, wc)
        x += r.uniform(2.6, 7)
    for o in ops:
        if paste and o[4] in ("door", "roll") and r.random() < .5:
            n, a = int(r.integers(1, 4)), o[1] + .22
            if a + .55 * n < w.L - .1 and not any(q is not o and q[0] < a + .55 * n and q[1] > a and q[2] < 2 for q in ops):
                p = paste[int(r.integers(len(paste)))]
                for i in range(n):                                 # the same bill two or three times in a row, as they are glued
                    painted(m, w, (a + i * .52, a + i * .52 + .5, 1.05, 1.75), .008 + .001 * i, small_uv(p), h, top, seed, 0, wc)


def metal_shed(city, m, h, w, lod, top, foot, seed, r, street):
    """Corrugated workshop: ribbed sheets on a block base, one big door."""
    L, y = w.L, h.wyn
    b = min(1.1, top * .3)
    door = None
    if street and L > 5:
        c, hw = r.uniform(.35, .65) * L, min(2.1, L * .3)
        door = (c - hw, c + hw, 0.02, min(3.8, top - 1.0))
    ops = [door] if door else []
    compose(m, h, w, foot, b, [(*o[:3], min(o[3], b)) for o in ops], [], lod, seed)
    col = np.array([*S(["8d979a", "a9adab", "5f7f8c", "9c4b36", "c3c0b4"][int(seed * 5)]), .6])
    for u0, u1, v0 in ([(0, L, b)] if not door else [(0, door[0], b), (door[1], L, b), (door[0], door[1], door[3])]):
        if u1 - u0 > .02 and top > v0:
            m.quads("corrugated", w.rect(u0, u1, v0, top, .02), uv=np.array([[u0, v0], [u1, v0], [u1, top], [u0, top]]), col=col)
    if door:
        u0, u1, v0, v1 = door
        reveal(m, h, w, u0, u1, v0, v1, .2, h.wall, seed, floor=False)
        slats(m, h, w.rect(u0, u1, v0, v1, -.2), rgba(y["metal"], 1), seed)
    if lod == 0:
        bits(m, w, 0, L, top - .02, top + .16, -.05, .1, rgba(y["metal"], .5), "flrtb", metal=.3, rust=.8)
        if L > 5:
            services(city, m, h, w, r, top, foot, [(*o, "roll") for o in ops], y, seed, street)


# ---------------------------------------------------------------- new flats
def flats(city, m, h, w, lod, top, foot, seed):
    y = h.wyn
    L = w.L
    r = C.rng(city.D["seed"], h.id, "flat", w.k)
    rh = C.rng(city.D["seed"], h.id, "flatside")                   # the same on all sides
    gh = h.gh if h.gh > 0 else 0.0
    A, B = S(y["acc"]), S(y["acc2"])
    lo = max(foot, min(w.hide - 2.5, top - .2)) if w.hide > 0 else foot
    paint = [(q[0], q[1], q[2], q[3], None, q[4], q[5]) for q in plan(city).get((h.id, int(w.k)), [])]
    zones, ops = list(paint), []
    n = max(1, int(round((L - .9) / y["bay"]))) if L > 3.4 else 0
    cw = (L - .9) / n if n else 0
    # columns: the pattern is mirrored about the middle, so that a front has an order
    p = y["pat"]
    cols = [p[min(i, n - 1 - i) % len(p)] for i in range(n)]
    if paint or not w.front and L < 9:
        cols = []
    x = lambda i: .45 + i * cw
    if gh:
        zones.append((0, L, 0.0, gh, A if y["solid"] else S("6b6a67"), None, 0))
    i = 0
    while i < len(cols):                                           # colour fields over whole columns
        j = i
        while j + 1 < len(cols) and cols[j + 1] == cols[i]:
            j += 1
        if cols[i] == "W":
            zones.append((x(i), x(j + 1), gh, top - h.par + .0, B if rh.random() < .5 else h.wall * .82, None, 0))
        i = j + 1
    for i, c in enumerate(cols):
        for f in range(h.n):
            v = gh + f * h.fh
            if v + .5 < w.hide:
                continue
            if c == "L":
                ops.append((x(i) + .18, x(i + 1) - .18, v + .06, v + h.fh - .32, "loggia", f))
            elif c == "F":
                e = x(i) + cw / 2
                ops += [(e - 1.36, e - .3, v + .1, v + h.fh - .45, "tall", f), (e + .3, e + 1.36, v + .1, v + h.fh - .45, "tall", f)] if cw > 3.2 else [(e - .6, e + .6, v + .1, v + h.fh - .45, "tall", f)]
            else:
                e = x(i) + cw / 2
                hw = min(1.15, cw / 2 - .5)
                ops.append((e - hw, e + hw, v + .8, v + h.fh - .5, "win", f))
    if gh > 3 and w.front and w.hide <= 0 and L > 5:               # shops, lobby, garage door
        k = max(1, int(round((L - .8) / 5.4)))
        s = (L - .8) / k
        g = int(r.integers(k)) if k > 2 and r.random() < .5 else -1
        ops += [(.4 + i * s + .25, .4 + (i + 1) * s - .25, .06, gh - 1.05, "garage" if i == g else "retail", i) for i in range(k)]
    elif gh > 3 and w.hide <= 0 and L > 7:                         # the side towards the lane: garage, bin room, bike room, louvres
        e = r.uniform(.9, 2.2)
        while e < L - 3.4:
            q = r.random()
            b, v0, v1, kind = (min(r.uniform(3.4, 5.6), L - e - .5), .05, min(gh - 1.2, 3.1), "garage") if q < .38 else (1.9, .05, 2.3, "steel") if q < .62 else (min(r.uniform(2.2, 5.0), L - e - .5), max(1.6, gh - 2.6), gh - 1.1, "louvre")
            if v1 - v0 > .6:
                ops.append((e, e + b, v0, v1, kind, 0))
            e += b + r.uniform(1.1, 3.2)
    compose(m, h, w, lo, top, [o[:4] for o in ops], zones, lod, seed)
    if w.hide > 0 and not ops:
        return
    fr = rgba("222426" if y["acc"] != "7b8b8f" else "8a8f90", .4)
    white = np.array([*np.clip(h.wall * 1.02, 0, .86), .75])
    zone = lambda u, v: next((z[4] for z in zones if z[4] is not None and z[0] < u < z[1] and z[2] < v < z[3]), h.wall)
    for u0, u1, v0, v1, kind, f in ops:
        W, H = u1 - u0, v1 - v0
        rc = zone((u0 + u1) / 2, (v0 + v1) / 2)
        if kind == "loggia":
            d = 1.45 if h.area > 260 else .55                      # in a slim house the back wall of a deep loggia came out at the next corner
            reveal(m, h, w, u0, u1, v0, v1, d, rc, seed, floor=lod == 0)
            glass(m, w, u0, u1, v0, v1, d, v0, h.fh - .3, 1, r, (0, 0) if lod == 0 else (W / 3, 0))
            if lod == 0:
                bars(m, w, u0, u1, v0, v1, d, 3, [], fr)
            rl = y["rail"]
            if rl == 0:                                            # glass
                m.quads("rail_glass", w.rect(u0 + .03, u1 - .03, v0 + .08, v0 + 1.04, .03), uv=np.array([[0, 0], [W, 0], [W, 1], [0, 1]]), col=np.array([.55, .66, .66, .5]))
            elif rl == 1 and lod == 0:                             # flat steel pickets
                q = np.arange(u0 + .06, u1 - .02, .115)
                bits(m, w, q - .006, q + .006, v0 + .08, v0 + 1.02, .0, .04, fr, "flr", rust=.1)
            elif rl == 2:                                          # perforated sheet, light shows at its edges only
                bits(m, w, u0 + .02, u1 - .02, v0 + .06, v0 + 1.0, .02, .04, np.array([*A * .9, .5]), "fk", rust=.1)
            if lod == 0:
                bits(m, w, u0, u1, v0 + 1.02, v0 + 1.07, -.0, .05, fr, "ftb", rust=.1)
            if lod == 0 and r.random() < .45:                      # somebody lives here
                a = r.uniform(u0 + .3, u1 - .9)
                bits(m, w, a, a + .5, v0 + .02, v0 + .46, -1.0, -.5, rgba(["7a5a40", "d8d4c8", "33373a", "4d6b55"][int(r.integers(4))], .7), "flrt")
                bits(m, w, a, a + .5, v0 + .46, v0 + .9, -1.0, -.94, rgba(["7a5a40", "d8d4c8", "33373a", "4d6b55"][int(r.integers(4))], .7), "flrt")
        elif kind == "steel":                                      # double door
            reveal(m, h, w, u0, u1, v0, v1, .14, rc, seed, floor=False)
            bits(m, w, u0, u1, v0, v1, -.18, -.14, rgba("5d6365", .5), "f", rust=.3)
            if lod == 0:
                bits(m, w, (u0 + u1) / 2 - .012, (u0 + u1) / 2 + .012, v0, v1, -.14, -.136, rgba("151617", .7), "f")
                bits(m, w, [(u0 + u1) / 2 - .14, (u0 + u1) / 2 + .1], [(u0 + u1) / 2 - .1, (u0 + u1) / 2 + .14], .95, 1.2, -.14, -.08, rgba("c8c8c4", .3), "flrtb", metal=.8)
        elif kind == "louvre":
            reveal(m, h, w, u0, u1, v0, v1, .12, rc, seed)
            bits(m, w, u0, u1, v0, v1, -.16, -.12, rgba("17181a", .8), "f")
            if lod == 0:
                q = np.arange(v0 + .02, v1 - .06, .11)
                bits(m, w, u0, u1, q, q + .06, -.12, -.03, rgba("8b9092", .5), "ftb", rust=.2)
        elif kind == "garage":
            reveal(m, h, w, u0, u1, v0, v1, .5, rc, seed, floor=False)
            slats(m, h, w.rect(u0, u1, v0, v1, -.5), rgba("5b5f60", 1), seed)
        else:
            d = .2 if kind != "retail" else .35
            reveal(m, h, w, u0, u1, v0, v1, d, rc, seed)
            nx = 2 if kind == "win" else 1 if kind == "tall" else max(2, int(round(W / 1.5)))
            ys = [] if kind != "retail" else [v0 + 2.6] if H > 3 else []
            glass(m, w, u0, u1, v0, v1, d, v0 - (.8 if kind == "win" else .05), h.fh - .3 if kind != "retail" else max(3.3, gh - .8), 1 if kind != "retail" else (6 if (f + int(seed * 9)) % 3 == 0 else 2), r, (0, 0) if lod == 0 else (W / nx, 0),
                  room=[0, 1, 4, 7, 8, 9][int(r.integers(6))])
            if lod == 0:
                bars(m, w, u0, u1, v0, v1, d, nx, ys, fr, .055, .06)
                if kind == "win":
                    bits(m, w, u0 - .04, u1 + .04, v0 - .05, v0, 0, .05, fr, "flrtb", rust=.1)
    if paint or w.hide > 0:
        return
    if gh > 3 and w.front:                                         # flat canopy and the line between base and flats
        bits(m, w, 0, L, gh - .55, gh - .3, 0, 1.3 if L > 8 else .1, fr, "flrtb", rust=.1)
        if lod == 0:
            c = np.arange(.4 + 1.3, L - 1, 2.7)
            bits(m, w, c - .06, c + .06, gh - .56, gh - .551, .6, .72, rgba("fff1dc", .4), "b", nits=2200)
    if y["frame"] and len(cols) > 3:                               # white boxes drawn round blocks of flats, thrown out from the wall
        i, a = 0, .25
        while i < len(cols):
            j = min(len(cols), i + int(rh.integers(2, 4)))
            f0 = int(rh.integers(0, 2))
            f1 = min(h.n, f0 + int(rh.integers(2, 5)))
            if cols[i] == "L" and f1 - f0 >= 2 and rh.random() < .75:
                u0, u1, v0, v1 = x(i) - .02, x(j) + .02, gh + f0 * h.fh, gh + f1 * h.fh - .12
                for q in ((u0, u0 + a, v0, v1), (u1 - a, u1, v0, v1), (u0 + a, u1 - a, v0 - .0, v0 + .1), (u0 + a, u1 - a, v1 - .2, v1)):
                    bits(m, w, *q, 0, .42, white, rust=0)
            i = j
    bits(m, w, 0, L, top, top + .06, -.27, .05, fr, "flrtbk", rust=.1)


def facade(city, m, h, w, lod, top, foot, seed):
    """Hook of wg_buildings.City.facade: True when the wall was drawn here."""
    y = getattr(h, "wyn", None)
    if y is None or lod > (1 if y["flat"] else 2):
        return False
    (flats if y["flat"] else low)(city, m, h, w, lod, top, foot, seed)
    return True


def built(city, m, h, lod):
    """Fewer surfaces, so fewer draw calls: what worldgen's roof and its closed sides made of "wall" goes to the one wall material, from level 1 on (170 m) the small metal too."""
    if getattr(h, "wyn", None) is None:
        return
    for k in ("wall", "wyn_bits") if lod else ("wall",):
        for v, f, n, uv, uv2, col, c0 in m.parts.pop(k, []):
            a = np.zeros_like(c0)
            a[:] = (math.floor(h.seed * 97), h.base, 0, -8)
            if k == "wall":
                a[:, 2] = uv2[:, 0]                                # top of the wall
            if abs(uv).max() > 300:                                # roofs carry map coordinates: stored in 16 bits they would coarsen those of every wall
                uv = uv - np.floor(uv.min(0))
            m.parts.setdefault("mural", []).append((v, f, n, np.zeros_like(uv), uv, col, a))


# ---------------------------------------------------------------- yards and wires
def yards(city):
    """Fences that close the gaps between neighbouring houses along the drive, and what stands behind them. Never across a carriageway or drive."""
    if getattr(city, "_wyn_yards", None) is not None:
        return city._wyn_yards
    from shapely import prepare
    g, out = city.g, []
    pts, km = path()
    car = g.car
    prepare(car)
    seen = getattr(city, "seen", None)
    for side in (1, -1):
        row = []
        for i in range(len(pts) - 1):
            if not KM_CORE[0] <= km[i] <= KM_CORE[1]:
                continue
            for f in (0, .5):
                p = pts[i] + (pts[i + 1] - pts[i]) * f
                t = (pts[i + 1] - pts[i]) / max(np.hypot(*(pts[i + 1] - pts[i])), 1e-6)
                n = np.array([t[1], -t[0]]) * side
                ray = LineString([p, p + n * 34])
                hit = [city.houses[k] for k in city.tree.query(ray, predicate="intersects")]
                hit = [(o.poly.intersection(ray).distance(Point(p)), o) for o in hit if not getattr(o, "z_min", 0)]
                row.append((p, n, *(min(hit, key=lambda q: q[0]) if hit else (None, None)), float(km[i])))
        i = 0
        while i < len(row):
            if row[i][2] is not None:
                i += 1
                continue
            j = i
            while j < len(row) and row[j][2] is None:
                j += 1
            if i and j < len(row) and 2 <= j - i <= 20 and abs(row[i - 1][1] @ row[j][1]) > .98:
                a, b = row[i - 1], row[j]
                d = max(a[2], b[2]) + .25
                if d < 24:
                    out.append((a[0] + a[1] * d, b[0] + b[1] * d, a[1], a[4]))
            i = max(j, i + 1)
    r0 = []
    for a, b, n, k in out:
        L = float(np.hypot(*(b - a)))
        r = C.rng(city.D["seed"], "yard", round(float(a[0])), round(float(a[1])))
        ln = LineString([a, b])
        if L < 2.5 or car.intersects(ln.buffer(.5)) or not all(g.land.contains(Point(a + (b - a) * f)) for f in (.1, .5, .9)):
            continue
        z = float(np.max(g.H(np.array([a, b]))) + .12)
        w = city.wall_class(a, b, z)                               # outside towards the street
        if w.n @ n > 0:
            w = city.wall_class(w.b, w.a, z)
        r0.append((w, str(r.choice(["chain", "ply", "block"], p=[.5, .22, .28])), n, k, r.integers(1 << 30)))
    city._wyn_yards = r0
    return r0


def tile(city, m, i, j, lod):
    if lod > 1 or not hasattr(city.g, "car"):
        return
    T = 256
    inside = lambda p: i * T <= p[0] < (i + 1) * T and -(j + 1) * T <= p[1] < -j * T
    big, small = table()
    for w, kind, n, km, sd in yards(city):
        if not inside((w.a + w.b) / 2):
            continue
        r = np.random.default_rng(int(sd))
        L = w.L
        g = rgba("9aa0a0", .5)
        if kind == "chain":
            m.quads("wyn_mesh", w.rect(0, L, .02, 2.1), uv=np.array([[0, 0], [L, 0], [L, 2.08], [0, 2.08]]), col=g)
            x = np.append(np.arange(0, L, 2.9), L)
            bits(m, w, x - .03, x + .03, -.4, 2.16, -.07, -.01, g, "flrtk", metal=.5, rust=.7)
            bits(m, w, 0, L, 2.07, 2.11, -.06, -.02, g, "ftbk", metal=.5, rust=.7)
            if lod == 0 and r.random() < .5:                       # wind screen, faded green or black, torn off in one field
                c = rgba(["2c4a3a", "1c1d1e", "39505f"][int(r.integers(3))], .9)
                k = int(r.integers(0, len(x)))
                for q in range(len(x) - 1):
                    if q != k:
                        bits(m, w, x[q] + .02, x[q + 1] - .02, .12, 1.95, -.012, -.01, c, "fk", rust=.5)
        else:
            top, t = (2.35, .05) if kind == "ply" else (float(r.uniform(1.7, 2.3)), .2)
            pic = big[int(r.integers(len(big)))] if big and r.random() < .75 else None
            c = np.array([*S(["2a2b2d", "d9d4c8", "1f7f86", "d98f9b"][int(r.integers(4))]), .6])
            f = np.array([[[0, 0], [L, 0], [L, top], [0, top]]], float)
            o, no = types.SimpleNamespace(base=w.z0, wyn=dict(mas="block" if kind == "block" else "plaster")), float(sd % 97) / 97
            if pic:
                q = crop(pic, L, top, r)
                m.quads("mural", w.rect(0, L, 0, top), uv=np.array([[[q[0], q[1]], [q[2], q[1]], [q[2], q[3]], [q[0], q[3]]]]), uv2=f, col=c, c0=(house(o, no), w.z0, top, 0))
            else:
                plain(m, o, w.rect(0, L, 0, top), f, c, no, top, L)
            plain(m, o, w.rect(0, L, -.5, 0), f - [0, .5], c, no, top)
            plain(m, o, np.stack([w.p(L, -.5, -t), w.p(0, -.5, -t), w.p(0, top, -t), w.p(L, top, -t)])[None], f, c, no, top)
            bits(m, w, -.02, L + .02, top, top + .06, -t - .03, .03, c, "flrtbk", rust=0)
            bits(m, w, 0, L, 0, top, -t, 0, c, "lr", rust=0)
            if kind == "ply" and lod == 0:
                x = np.arange(1.22, L, 1.22)
                bits(m, w, x - .006, x + .006, 0, top, 0, .003, rgba("17181a", .9), "f")
        # the yard behind: a container, a skip, pallets
        x = r.uniform(.8, 2.5)
        while x < L - 3:
            q = r.random()
            W, D, H = (6.06, 2.44, 2.59) if q < .35 else (1.85, 1.2, 1.35) if q < .7 else (1.2, 1.0, float(r.integers(2, 8)) * .145)
            y0 = -r.uniform(1.6, 5)
            foot = Polygon([w.p(x + a, 0, y0 - b)[:2] for a, b in ((0, 0), (W, 0), (W, D), (0, D))]).buffer(.3)
            if x + W < L and not city.g.car.intersects(foot) and not any(city.houses[k].poly.intersects(foot) for k in city.tree.query(foot)):
                mat = "corrugated" if q < .35 else "wyn_bits"
                c = rgba(["7d3a2c", "28507a", "4b5a4e", "b8b4a8", "c07a2e"][int(r.integers(5))] if q < .35 else ["2f5a43", "2c3f58", "3a3a3a"][int(r.integers(3))] if q < .7 else "a08660", .7)
                w.box(m, mat, x, x + W, -.1, H - .15, y0 - D, y0, c, "flrtk", c0=(0, 0, .9, 0))
            x += W + r.uniform(1, 6)
    for P in getattr(city, "wyn_spans", []):
        if inside((P[0] + P[1]) / 2):
            wires(m, *P)


def wire(m, a, b, sag, r, col=(.03, .03, .032), n=8):
    """One cable as a strip that the shader turns to the camera. NORMAL: its direction; UV: side and radius in metres."""
    t = np.linspace(0, 1, n + 1)[:, None]
    p = a + (b - a) * t - np.array([0, 0, 1.0]) * 4 * sag * t * (1 - t)
    d = np.gradient(p, axis=0)
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    k = np.arange(n) * 2
    m.add("wyn_wire", np.repeat(p, 2, 0), np.c_[k, k + 1, k + 3, k, k + 3, k + 2].reshape(-1, 3), n=np.repeat(d, 2, 0), uv=np.c_[np.tile([-1.0, 1.0], n + 1), np.full(2 * n + 2, r)], col=np.array([*col, 1.0]))


def wires(m, a, b, top, seed, drop):
    r = np.random.default_rng(seed)
    L = float(np.hypot(*(b - a)[:2]))
    d = (b - a)[:2] / L
    s = np.array([d[1], -d[0], 0])
    h = np.array([0, 0, 1.0])
    for o in (-1.1, -.6, .6, 1.1):
        wire(m, a + s * o + h * (top - .23), b + s * o + h * (top - .23), L * .012 * r.uniform(.85, 1.15), .008)
    wire(m, a + s * .12 + h * (top - 2.0), b + s * .12 + h * (top - 2.0), L * .018, .016)      # triplex
    for z, q in ((top - 3.6, .028), (top - 3.95, .019), (top - 4.3, .024)):                       # telephone and cable television, lashed and never tidy
        wire(m, a + s * .15 + h * z, b + s * .15 + h * (z + r.uniform(-.15, .15)), L * r.uniform(.014, .026), q)
    if r.random() < .6:                                            # slack loop
        c = a + (b - a) * r.uniform(.05, .12) + h * (top - 4.05)
        wire(m, c, c + np.array([*d, 0]) * 1.4, .28, .02)
    for e in drop:                                                 # service drops to the houses
        wire(m, a + s * .12 + h * (top - 2.1), np.asarray(e, float), .5 + .012 * np.hypot(*(np.asarray(e)[:2] - a[:2])), .013)


def props(G, K, PR):
    """Wooden poles with transformers on one side of the streets of the district; the spans between them for tile()."""
    import sys
    INFO = sys.modules[type(PR).__module__].INFO if type(PR).__module__ in sys.modules else {}
    pts, km = path()
    K.wyn_spans, last, s = [], None, 0.0
    if "utility_pole" not in INFO:
        return
    import zlib
    for i in range(1, len(pts) - 1):
        if not KM_WIRE[0] <= km[i] <= KM_WIRE[1]:
            continue
        t = pts[i + 1] - pts[i - 1]
        t = t / np.hypot(*t)
        s += float(np.hypot(*(pts[i] - pts[i - 1])))
        n = np.array([-t[1], t[0]])                                # left of the drive: the poles stand against the sky across the street
        if last is not None and s < 33:
            continue
        r = np.random.default_rng(zlib.crc32(b"pole%d" % i))
        p = next((q for q in (pts[i] + n * o for o in np.arange(4.5, 16, .25)) if PR.car.distance(Point(q)) > .5 and PR.ok(q, .19, .3, .3, .8)), None)
        if p is None:
            if s > 62:
                last = None
            continue
        PR.put("utility_pole" if r.random() < .45 else "utility_pole_plain", p, t, r, .2, lean=.7)
        it = PR.items[-1]
        PR.by.setdefault((math.floor(p[0] / 256), math.floor(-p[1] / 256)), []).append(it)
        q = np.array(it[1], float)
        drop = []
        for k in K.tree.query(Point(p).buffer(24)):
            o = K.houses[k]
            if getattr(o, "wyn", None) and r.random() < .45 and len(drop) < 2:
                e = o.poly.exterior.interpolate(o.poly.exterior.project(Point(p + r.normal(0, 3, 2))))
                drop.append((e.x, e.y, o.roof_z + .1))
        if last is not None and np.hypot(*(q - last)[:2]) < 64:
            K.wyn_spans.append((last, q, 11.5, int(r.integers(1 << 30)), drop))
        last, s = q, 0.0
