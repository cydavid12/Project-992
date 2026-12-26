#!/usr/bin/env python3
"""Shapes, materials and shade of the far Miami towers: towers.json.gz -> pack.bin and meta.json.   python3 Runtime/skyline/model.py

towers.json.gz holds what was measured (outlines from OpenStreetMap, ODbL; roofs from the public laser scan). It needs no network: `build.py`
makes it from the map, this file only models. Roofs are left out: the car's eye is always under them.
"""
import gzip
import json
import math
import os
import struct
import zlib

import numpy as np
from PIL import Image, ImageDraw
from shapely import affinity
from shapely.geometry import LineString, Point, Polygon, box
from shapely.strtree import STRtree

HERE = os.path.dirname(os.path.abspath(__file__))
GROUND = 1.4                      # NAVD88 metres the walls stand on
SPAN = 64.0                       # metres one facade picture covers, both ways
FREE = (-512, -512)               # a tile that is never loaded: what stands on it is never hidden
CURTAIN, FINS, SLABS, STACKS, STUCCO, WAVE, RIBBON, PRECAST, GARAGE, PLANT, WHITE, LEAVES = range(12)
LAMP, MAST = 14, 15               # card shapes that turn to the eye
BAY = {CURTAIN: 2.0, FINS: 3.2, SLABS: 8.0, STACKS: 4.0, STUCCO: 4.0, WAVE: 4.0, RIBBON: 4.0, PRECAST: 4.0, GARAGE: 4.0, PLANT: 4.0, WHITE: 4.0, LEAVES: 8.0}
FLOOR = {CURTAIN: 4.0, FINS: 4.0, RIBBON: 4.0, PRECAST: 4.0}          # the others: 3.2


def roll(i, salt):
    x = (int(i) * 374761393 + int(salt) * 668265263) & 0xFFFFFFFF
    x = (x ^ (x >> 13)) * 1274126177 & 0xFFFFFFFF
    return ((x ^ (x >> 16)) & 0xFFFFFF) / 16777215.0


def poly_of(ring):
    p = Polygon(ring).buffer(0)
    return max(p.geoms, key=lambda g: g.area) if p.geom_type == "MultiPolygon" else p


def ring_of(p):
    r = np.asarray(p.exterior.coords)[:-1, :2]
    a = (r[:, 0] * np.roll(r[:, 1], -1) - np.roll(r[:, 0], -1) * r[:, 1]).sum()
    return r if a > 0 else r[::-1]


def inset(p, d):
    q = p.buffer(-d, join_style=2)
    if q.geom_type == "MultiPolygon":
        q = max(q.geoms, key=lambda g: g.area) if len(q.geoms) else Polygon()
    return q.simplify(0.5) if not q.is_empty else q


def inset_to(p, area):
    lo, hi = 0.0, 60.0
    for _ in range(18):
        m = (lo + hi) / 2
        lo, hi = (m, hi) if inset(p, m).area > area else (lo, m)
    q = inset(p, lo)
    return q if not q.is_empty and q.area > area * 0.6 else p


def rounded(p, r):
    q = p.buffer(-r, join_style=2).buffer(r, quad_segs=3)
    return q if q.geom_type == "Polygon" and q.area > 0.8 * p.area else p


def axes_of(p):
    """Middle, long unit axis, length and width of the smallest box round the outline."""
    c = np.asarray(p.minimum_rotated_rectangle.exterior.coords)[:4]
    e, f = c[1] - c[0], c[2] - c[1]
    if np.hypot(*e) < np.hypot(*f):
        e, f = f, e
    return c.mean(0), e / np.hypot(*e), float(np.hypot(*e)), float(np.hypot(*f))


class Mesh:
    def __init__(self):
        self.P, self.N, self.UV, self.C, self.O, self.I = [], [], [], [], [], []

    def quad(self, pts, normals, uvs, c, own):
        """pts: around the quad, anticlockwise seen from outside in east, north, up; written clockwise, which is Godot's front."""
        b = len(self.P)
        for p, n, t in zip(pts, normals, uvs):
            self.P.append((p[0], p[2] + GROUND, -p[1])); self.N.append((n[0], n[2], -n[1])); self.UV.append(t); self.C.append(c); self.O.append(own)
        self.I += (b, b + 2, b + 1, b, b + 3, b + 2)


class Tower:
    """Everything of one building: mesh, tile, seed, own number for the shade."""
    def __init__(self, mesh, t, own):
        self.m, self.seed, self.own, self.top = mesh, float(own % 997) + 0.5, own, float(t["h"])
        self.tile = (math.floor(t["c"][0] / 256.0), math.floor(-t["c"][1] / 256.0)); self.glow = 0.0

    def c(self, layer):
        return (float(layer) + 16.0 * self.glow, self.seed, float((self.tile[0] + 512) * 1024 + self.tile[1] + 512), self.top)

    def wall(self, lower, upper, z0, z1, layer, smooth=False):
        """Between two rings with equal counts. Bays are stretched so that no window is cut at a corner."""
        n = len(lower); u = math.floor(self.seed) * 8.0; bay = BAY[layer]
        cuts = max(1, math.ceil((z1 - z0) / 70.0)); out = []
        for i in range(n):
            d = lower[(i + 1) % n] - lower[i]; L = np.hypot(*d); out.append(np.array([d[1], -d[0]]) / max(L, 1e-6))
        for i in range(n):
            j = (i + 1) % n; L = float(np.hypot(*(lower[j] - lower[i])))
            if L < 0.3: continue
            w = max(round(L / bay), 1) * bay if L > bay * 1.5 else L
            nn = [out[i], out[i]]
            if smooth or L < 6.0:              # a rounded corner is one curve, not facets
                for k, q in ((0, out[i - 1]), (1, out[j])):
                    if np.dot(q, out[i]) > 0.8: nn[k] = (q + out[i]) / np.hypot(*(q + out[i]))
            for s in range(cuts):
                a, b = s / cuts, (s + 1) / cuts; za, zb = z0 + (z1 - z0) * a, z0 + (z1 - z0) * b
                pa, pb, pc, pd = (lower[i] * (1 - a) + upper[i] * a, lower[j] * (1 - a) + upper[j] * a, lower[j] * (1 - b) + upper[j] * b, lower[i] * (1 - b) + upper[i] * b)
                N = [(q[0], q[1], 0.0) for q in (nn[0], nn[1], nn[1], nn[0])]
                self.m.quad([(*pa, za), (*pb, za), (*pc, zb), (*pd, zb)], N, [(u, za), (u + w, za), (u + w, zb), (u, zb)], self.c(layer), self.own)
            u += w

    def block(self, p, z0, z1, layer):
        if z1 - z0 < 0.5 or p.is_empty or p.area < 4: return
        r = ring_of(p); self.wall(r, r, z0, z1, layer)

    def soffit(self, p, z):
        """Underside of what hangs over; only fans of convex outlines, seen from far below."""
        r = ring_of(p.convex_hull)
        for i in range(1, len(r) - 1, 2):
            k = min(i + 2, len(r) - 1); self.m.quad([(*r[0], z), (*r[k], z), (*r[i + 1 if i + 1 < k else i], z), (*r[i], z)], [(0, 0, -1)] * 4, [(0, 0)] * 4, self.c(WHITE), self.own)

    def beam(self, a, b, w, layer=WHITE):
        """A square bar between two points (east, north, up)."""
        a, b = np.asarray(a, float), np.asarray(b, float); d = b - a; L = np.linalg.norm(d)
        if L < 0.3: return
        d /= L; s = np.cross(d, (0, 0, 1.0)); s = np.array([1.0, 0, 0]) if np.linalg.norm(s) < 0.1 else s / np.linalg.norm(s); t = np.cross(s, d)
        for x, y in ((s, t), (t, -s), (-s, -t), (-t, s)):
            h = w / 2; q = [a + x * h - y * h, a + x * h + y * h, b + x * h + y * h, b + x * h - y * h]
            if np.dot(np.cross(q[1] - q[0], q[2] - q[0]), x) < 0: q = q[::-1]
            self.m.quad(q, [tuple(x)] * 4, [(0, a[2]), (0, a[2]), (0, b[2]), (0, b[2])], self.c(layer), self.own)

    def lamp(self, x, y, z, candela, kind):
        """A light as a card: the shader keeps it at least a pixel wide and spreads its strength over that size. kind: 0 steady red, 1 flashing red, 2 warm lamp."""
        c = self.c(LAMP); c = (c[0], self.seed, c[2], candela)
        self.m.quad([(x, y, z)] * 4, [(0, 0, 1)] * 4, [(-1 + 4 * kind, -1), (1 + 4 * kind, -1), (1 + 4 * kind, 1), (-1 + 4 * kind, 1)], c, self.own)

    def mast(self, x, y, z0, z1, width):
        c = self.c(MAST); c = (c[0], self.seed, c[2], width)
        self.m.quad([(x, y, z0), (x, y, z0), (x, y, z1), (x, y, z1)], [(0, 0, 1)] * 4, [(-1, z0), (1, z0), (1, z1), (-1, z1)], c, self.own)


# ---------------------------------------------------------------- the named shapes, from their real outline and published height
def sail(b, p, h):
    """The bayfront sail: the outline stays on the river side and draws in from the bay side, slowly, then fast."""
    r = ring_of(rounded(p, 6.0)); m, ax, L, _ = axes_of(p); ax = ax if ax[0] < 0 else -ax; back = m + ax * L / 2
    b.block(p, 0, 26, GARAGE)
    zs = [26, h * .3, h * .5, h * .66, h * .78, h * .87, h * .94, h]; s = [1, .99, .95, .88, .79, .68, .56, .40]; rings = []
    for k in s: along = (r - back) @ ax; rings.append(r + np.outer(along * (k - 1), ax))
    for i in range(len(zs) - 1): b.wall(rings[i], rings[i + 1], zs[i], zs[i + 1], SLABS, True)
    return Polygon(rings[-1])


def saw(b, p, h):
    """The financial centre with the saw-tooth side: its top floors step back tooth by tooth toward the bay."""
    x0, y0, x1, y1 = p.bounds; b.block(p, 0, h * .80, PRECAST); z = h * .80; n = 7; e = p
    for k in range(1, n + 1):
        e = p.intersection(box(x0 - 1, y0 - 1, x1 - k * (x1 - x0) * .085, y1 + 1)); e = max(e.geoms, key=lambda g: g.area) if e.geom_type != "Polygon" else e
        b.block(e, z, z + h * .20 / n, PRECAST); z += h * .20 / n
    b.top = h; return e


def exo(b, body, h):
    """The museum tower: glass behind a white outer skeleton whose lines leave the corners low down, cross and close again at the crown."""
    b.block(poly_of(body[0]["ring"]), 0, body[0]["z1"], GARAGE); big = max(body[1:], key=lambda q: poly_of(q["ring"]).area); p = poly_of(big["ring"]).convex_hull; core = inset(p, 2.0)
    b.block(core, body[0]["z1"], h, CURTAIN); m, ax, L, W = axes_of(p); si = np.array([-ax[1], ax[0]]); z0 = body[0]["z1"]
    edge = np.asarray(core.exterior.coords)
    for face in (si if si[0] > 0 else -si,):          # the long front toward the bay: two lines a side that leave the corners, lean in and out again; the short ones carry only the edge columns
        along = np.array([-face[1], face[0]]); far = (edge - m) @ face; on = ((edge - m) @ along)[far > far.max() - 5]; L = float(np.ptp(on)); base = m + face * (far.max() + .5) + along * (on.max() + on.min()) / 2
        for sg in (-1, 1):
            for a0, a1, k0 in ((.94, .30, 1.0), (.42, .94, 1.0)):
                last = None
                for k in range(15):
                    t = k / 14; x = sg * L / 2 * (a0 + (a1 - a0) * math.sin(t * math.pi) ** 1.3); q = base + along * x; q = (q[0], q[1], z0 + (h - z0) * t)
                    if last: b.beam(last, q, 2.0 - .8 * math.sin(t * math.pi))
                    last = q
    for z in (z0 + 2, h - 1): b.block(p.buffer(-.8), z, z + 1.8, WHITE)
    return core


def tiers(b, body, h):
    """The three-tier tower on its garage, rounded toward the river, washed with light from top to bottom after dark."""
    p = poly_of(body[0]["ring"]); m, ax, L, W = axes_of(p); b.block(p.buffer(6, join_style=2), 0, 38, GARAGE); b.glow = 1.0
    disc = Point(m + np.array([-L * .30, L * .30])).buffer(L * 1.0, quad_segs=10)
    for k, (z0, z1) in enumerate(((38, h * .64), (h * .64, h * .83), (h * .83, h))):
        q = inset(p, k * 5.0).intersection(disc); q = q if q.geom_type == "Polygon" else max(q.geoms, key=lambda g: g.area); b.block(q, z0, z1 - 2.5, RIBBON); b.block(q.buffer(.5), z1 - 2.5, z1, WHITE)
    return q


def lantern(b, body, h):
    """The old newspaper tower: wide base, slim shaft, set-back lantern with a small dome."""
    b.glow = 1.0; b.block(poly_of(body[0]["ring"]), 0, 17, PRECAST); m, ax, L, W = axes_of(poly_of(body[1]["ring"])); si = np.array([-ax[1], ax[0]]); m = np.asarray(m)
    def sq(a, turn=0.0):
        k = [(-a, -a), (a, -a), (a, a), (-a, a)]; return Polygon([m + ax * x + si * y for x, y in k])
    b.block(sq(8.6), 17, 50, PRECAST); b.block(sq(9.3), 50, 52, WHITE); b.block(sq(7.2), 52, 60, STUCCO); b.block(sq(5.6), 60, 66, PRECAST)
    last = Point(m).buffer(4.4, quad_segs=3); b.block(last, 66, 72, STUCCO); r0 = ring_of(last)
    for z0, z1, s0, s1 in ((72, 74.6, 1.08, .86), (74.6, 76.6, .86, .3)): b.wall(m + (r0 - m) * s0, m + (r0 - m) * s1, z0, z1, WHITE, True)
    b.mast(m[0], m[1], 76.5, 84, .5)


def steps(b, p, h):
    b.block(p, 0, h * .84, RIBBON); b.block(inset(p, 3.2), h * .84, h * .93, RIBBON); b.block(inset(p, 7.5), h * .93, h, WHITE)
    return inset(p, 7.5)


# published heights where the map and the scan were silent or older than the building
NAMED = {995059087: ("sail", 249.0), 398246359: ("saw", 233.0), 9396621: ("exo", 216.0), 300232867: ("tiers", 191.0), 290629021: ("lantern", 84.0), 51806483: ("steps", 240.0), 283161497: ("plain", 265.0)}
DROP = {9396620}                  # a second outline on the lot of 9396621: a corner of its garage, not a tower


def layer_for(t):
    a, h, new = roll(t["id"], 31), t["h"], t["h"] > 95
    if t["style"] == 0: return CURTAIN if a < .52 else FINS if a < .86 else RIBBON
    if t["style"] == 2: return PRECAST
    if t["style"] == 3: return RIBBON if a < .4 else STACKS if a < .7 else PRECAST
    if new: return SLABS if a < .27 else STACKS if a < .72 else WAVE if a < .88 else CURTAIN
    return STUCCO if a < .46 else SLABS if a < .70 else STACKS if a < .9 else WAVE


def crown(b, p, z, h, layer, i):
    """What closes the top: plant behind a screen, set-backs, a fin wall or an open frame."""
    a = roll(i, 41); m, ax, L, W = axes_of(p); si = np.array([-ax[1], ax[0]])
    if h < 60 or a < .30:
        q = inset_to(p, max(p.area * (.18 + .25 * roll(i, 42)), 40)); s = (roll(i, 43) - .5) * .4 * L; b.block(affinity.translate(q, *(ax * s)).intersection(p.buffer(-.5)) if a < .2 else q, z, z + 3.5 + 3.5 * roll(i, 44), PLANT)
    elif a < .55:
        q = inset(p, 3.0); d = 4 + 4 * roll(i, 45); b.block(q, z, z + d, layer); b.block(inset(p, 6.5), z + d, z + d + 4.5, PLANT)
    elif a < .78:                 # screen wall on the two long sides, plant between
        r = p.minimum_rotated_rectangle; d = 6 + 5 * roll(i, 46); b.block(inset(p, 3.5), z, z + d * .7, PLANT)
        for s in (-1, 1): q = Polygon([m + si * s * (W / 2 - .2) + ax * x + si * s * y for x, y in ((-L * .42, -.9), (L * .42, -.9), (L * .42, 0), (-L * .42, 0))]); b.block(q, z, z + d, WHITE)
    else:                         # an open frame round the plant
        d = 7 + 4 * roll(i, 47); b.block(inset(p, 4.0), z, z + d * .6, PLANT); r = ring_of(p.simplify(3.0)); n = len(r)
        for k in range(n):
            u, v = r[k], r[(k + 1) % n]; b.beam((*u, z), (*u, z + d), 1.0); b.beam((*u, z + d), (*v, z + d), 1.4)


def split(p, h, i):
    """A lot outline taller than a house is a garage with a tower on it: no one builds 60 floors 90 m deep. Returns the tower outlines and the garage's height."""
    m, ax, L, W = axes_of(p); fit = 1500.0 if h > 90 else 1900.0
    if p.area < fit * 1.45 or h < 50: return [p], 0.0
    pod = 3.2 * round((13 + 14 * roll(i, 51)) / 3.2)
    if p.area > 4300 and L > 95 and p.area / (L * W) > .6:
        cut = LineString([m - np.array([-ax[1], ax[0]]) * 400, m + np.array([-ax[1], ax[0]]) * 400]).buffer(9.0); two = p.difference(cut)
        if two.geom_type == "MultiPolygon": return [inset_to(g, fit * (.8 + .4 * roll(i, 52))) for g in sorted(two.geoms, key=lambda g: -g.area)[:2]], pod
    return [inset_to(p, fit * (.9 + .5 * roll(i, 53)))], pod


def tower(mesh, t, own):
    b = Tower(mesh, t, own); i = t["id"]; body = t["body"]; h = t["h"]; lay = layer_for(t)
    if i in NAMED:
        kind, h = NAMED[i]; b.top = h; p = poly_of(body[0]["ring"])
        top = p
        if kind == "sail": top = sail(b, p, h)
        elif kind == "saw": top = saw(b, p, h)
        elif kind == "exo": top = exo(b, body, h)
        elif kind == "tiers": top = tiers(b, body, h)
        elif kind == "lantern": lantern(b, body, h); return b, h, [p]
        elif kind == "steps": top = steps(b, p, h)
        else: b.block(p.buffer(7, join_style=2), 0, 58, GARAGE); b.block(rounded(p, 5), 58, h - 8, SLABS); b.block(inset(p, 2), h - 8, h, CURTAIN)
        shape = [top]
    else:
        P = [poly_of(q["ring"]) for q in body]
        # a cap over the whole lot, carried by a slimmer part, came from the scan being higher than the map: that part grows instead
        keep = [k for k, q in enumerate(body) if not (q["z0"] > 20 and q["z1"] - q["z0"] < .4 * h and len(body) > 1 and P[k].area > 1.6 * max((P[j].area for j in range(len(body)) if j != k and body[j]["z1"] >= q["z0"] - 1), default=1e9))]
        ends = [body[k]["z1"] for k in keep]; lift = h - max(ends); shape = []
        for k in keep:
            q, p = body[k], P[k]; z1 = q["z1"] + (lift if q["z1"] == max(ends) else 0)
            if z1 < 30 or q["low"]: b.block(p, q["z0"], z1, GARAGE if z1 < 45 and roll(i, 61) < .6 else lay); continue
            parts, pod = split(p, z1 - q["z0"], i + k) if q["z0"] < 1 else ([p], 0.0)
            if pod: b.block(p, 0, pod, GARAGE if roll(i, 62) < .65 else lay)
            for n, g in enumerate(parts):
                top = z1 - (6.4 * n if len(parts) > 1 and roll(i, 63) > .5 else 0); g = rounded(g, 4.5) if lay in (SLABS, WAVE) and roll(i, 64) > .35 else g
                if t["was"] == "step" and top > 64: b.block(g, max(q["z0"], pod), top * .82, lay); g = inset(g, 3.5); b.block(g, top * .82, top, lay)
                else: b.block(g, max(q["z0"], pod), top, lay)
                if g.is_empty: continue
                shape.append(g)
                if top > h - 8 and not (n == 0 and k == keep[0] and t["plant"]): crown(b, g, top, top, lay, i + n)
        for q in t["plant"][:3]:
            g = poly_of(q["ring"])
            if shape and shape[0].buffer(2).covers(g.centroid): b.block(g.intersection(shape[0].buffer(1)) if g.intersection(shape[0].buffer(1)).geom_type == "Polygon" else g, max(q["z0"], h - 1), max(q["z1"], h + 3), PLANT)
        shape = shape or [P[0]]
    # obstruction lights, steady ones stronger than their 32 candela because a lens flares on them: steady red on what is over 60 m, a red flasher on what is over 107 m
    if h > 60:
        q = shape[0]; m, ax, L, W = axes_of(q); z = h + 6.0
        if h > 107 and roll(i, 71) < .8: x = m + ax * (roll(i, 72) - .5) * L * .3; y = z + 5 + 13 * roll(i, 73); b.mast(x[0], x[1], h, y, .7); b.lamp(x[0], x[1], y + .6, 1500.0 if h > 130 else 160.0, 1 if h > 130 else 0)
        for s in ((-1, 1) if L > 28 else (0,)): x = m + ax * s * L * .42; b.lamp(x[0], x[1], h + 1.5, 160.0, 0)
    return b, h, shape


# ---------------------------------------------------------------- what stands between and before the towers
# Line of the water along both shores (north, east), read off the outermost real outlines; between them by hand from the real coast.
MAIN = [(-2900, -3200), (-2400, -2860), (-2100, -2722), (-1800, -2672), (-1500, -2600), (-1000, -2560), (-740, -2540), (-620, -2322), (-300, -2296), (300, -2292), (560, -2306), (1240, -2300), (1500, -2350), (2100, -2362), (3900, -2352), (4700, -2372)]
BEACH = [(-900, 2225), (-600, 2015), (-300, 1920), (300, 1862), (700, 1782), (1500, 1800), (1900, 1880), (2300, 1975), (3000, 2010), (3400, 2230), (4000, 2330), (4700, 2640), (6000, 3150), (7600, 3600)]
PARKS = [(-430, 250, -2500), (640, 1230, -2620)]        # north from, to, and east of: lawns and trees, no houses


def shore(line, y): return float(np.interp(y, [q[0] for q in line], [q[1] for q in line]))


def between(mesh, shapes, own):
    """Low houses and the green edge of the shore. The houses are NOT measured: true heights of ordinary blocks, set in the gaps of the real towers."""
    rng = np.random.default_rng(992); tree = STRtree(shapes); n = 0
    def bit(x, y, h): return Tower(mesh, {"c": (x, y), "h": h}, own + (int(x // 40) * 31 + int(y // 40)) % 400)
    for y in np.arange(-2700, 4700, 46.0):
        e = shore(MAIN, y)
        for k in range(15):
            x = e - 66 - 46 * k + rng.uniform(-9, 9); yy = y + rng.uniform(-9, 9)
            if any(a < yy < b and x > c for a, b, c in PARKS) or rng.random() < .28 + .02 * k: continue
            w, d = rng.uniform(13, 21), rng.uniform(11, 18); g = affinity.rotate(box(x - w, yy - d, x + w, yy + d), -3 if yy > 0 else 8)
            if len(tree.query(g.buffer(5), "intersects")): continue
            h = float(np.clip(rng.lognormal(2.6, .5), 6.5, 34)); t = bit(x, yy, h); t.block(g, 0, h, (STUCCO, STUCCO, GARAGE, RIBBON, PRECAST, SLABS)[rng.integers(6)]); n += 1
    def green(line, back, lo, hi, gap, seed):
        r = np.random.default_rng(seed); ys = np.arange(line[0][0], line[-1][0], 3.6); a = np.interp(ys, ys[::7], r.uniform(0, 1, len(ys[::7]))); s = -1 if line is MAIN else 1
        hs = lo + (hi - lo) * (.5 * a + .5 * r.uniform(0, 1, len(ys)) ** 2); on = np.repeat(r.random(len(ys) // 9 + 1) > gap, 9)
        for j in range(len(ys) - 1):
            if not on[j]: continue
            y0, y1 = ys[j], ys[j + 1]; x0, x1 = (shore(line, q) + s * back for q in (y0, y1)); t = bit(x0, y0, 12.0)
            if back > 20 and len(tree.query(Point(x0, y0), "within")): continue
            f = np.array([y1 - y0, -(x1 - x0)]); f = f / np.hypot(*f) * (1 if s < 0 else -1); rows = ((0, 0.0, -.3), (1.6, .55, .1), (-1.5, 1.0, .75)); u = y0
            for (o0, z0, n0), (o1, z1, n1) in zip(rows, rows[1:]):
                q = [(x0 + f[0] * o0, y0 + f[1] * o0, hs[j] * z0), (x1 + f[0] * o0, y1 + f[1] * o0, hs[j + 1] * z0), (x1 + f[0] * o1, y1 + f[1] * o1, hs[j + 1] * z1), (x0 + f[0] * o1, y0 + f[1] * o1, hs[j] * z1)]
                N = [(f[0] * (1 - k), f[1] * (1 - k), k) for k in (n0, n0, n1, n1)]; T = [(u, q[0][2]), (u + 5, q[1][2]), (u + 5, q[2][2]), (u, q[3][2])]
                if s > 0: q, N, T = q[::-1], N[::-1], T[::-1]
                mesh.quad(q, N, T, t.c(LEAVES), t.own)
    green(MAIN, 6, 5, 13, .18, 1); green(MAIN, 60, 6, 15, .35, 2); green(BEACH, 6, 5, 12, .12, 3); green(BEACH, 70, 7, 15, .2, 4); green(BEACH, 220, 7, 16, .25, 5)
    for line, sg in ((MAIN, -1), (BEACH, 1)):          # lamps of the shore path and the streets behind it
        for y in np.arange(line[0][0], line[-1][0], 38.0):
            if rng.random() < .3: continue
            back = rng.choice([2, 2, 2, 40]); x = shore(line, y) + sg * back; bit(x, y, 9.0).lamp(x + (2 if sg < 0 else -2), y, rng.uniform(5, 9.5), float(rng.uniform(250, 900)), 2)
    return n


# ---------------------------------------------------------------- shade: how high the other houses stand in eight directions
def shade(mesh, solids, cell=5.0):
    """Eight horizon angles per corner (0 to 90 degrees in a byte, from north, clockwise): the sun and the open sky are asked against them, so towers shade each other without a shadow map."""
    x0, y0, x1, y1 = -13500, -7500, 7500, 13500; W, H = int((x1 - x0) / cell), int((y1 - y0) / cell)
    top, who = Image.new("F", (W, H), 0.0), Image.new("I", (W, H), 0); dt, dw = ImageDraw.Draw(top), ImageDraw.Draw(who)
    for p, h, own in sorted(solids, key=lambda s: s[1]):
        xy = [((x - x0) / cell, (y - y0) / cell) for x, y in p.exterior.coords]; dt.polygon(xy, fill=float(h)); dw.polygon(xy, fill=int(own) + 1)
    top, who = np.asarray(top), np.asarray(who); P, N, O = np.asarray(mesh.P, np.float32), np.asarray(mesh.N, np.float32), np.asarray(mesh.O) + 1
    ex, no, up = P[:, 0] + N[:, 0] * 3, -P[:, 2] - N[:, 2] * 3, P[:, 1] - GROUND; best = np.zeros((len(P), 8), np.float32); d = 7.0
    while d < 1500:
        for k in range(8):
            a = k * math.pi / 4; i = np.clip(((ex + math.sin(a) * d - x0) / cell).astype(int), 0, W - 1); j = np.clip(((no + math.cos(a) * d - y0) / cell).astype(int), 0, H - 1)
            t = np.where(who[j, i] == O, 0, top[j, i]) - up; best[:, k] = np.maximum(best[:, k], t / d)
        d *= 1.09
    return np.clip(np.degrees(np.arctan(best)) / 90.0 * 255.0 + .5, 0, 255).astype(np.uint8)


# ---------------------------------------------------------------- facade pictures: colour is linear, alpha is the share of glass
R = 1024


def facades():
    px = R / SPAN; yy, xx = np.mgrid[0:R, 0:R]; y, x = (yy + .5) / px, (xx + .5) / px
    def h2(a, b, s): a, b = np.asarray(a).astype(np.int64), np.asarray(b).astype(np.int64); v = (a * 374761393 + b * 668265263 + s * 2246822519) & 0xFFFFFFFF; v = ((v ^ (v >> 13)) * 1274126177) & 0xFFFFFFFF; return ((v ^ (v >> 16)) & 0xFFFF) / 65535.0
    def new(c, g=0.0): im = np.empty((R, R, 4), np.float32); im[..., :3] = c; im[..., 3] = g; return im
    def put(im, m, c, g):
        c = np.asarray(c, np.float32); im[m, :3] = c[m] if c.ndim == 3 else c; im[m, 3] = g[m] if isinstance(g, np.ndarray) else g
    def grey(v, tint=(1, 1, 1)): return (np.asarray(v, np.float32)[..., None] * np.asarray(tint, np.float32)) if np.ndim(v) else np.asarray(tint, np.float32) * v
    out = []
    def glass(cx, cy, s):
        """Panes: mostly dark, some with a blind or a curtain behind."""
        a, b = h2(cx, cy, s), h2(cx, cy, s + 1); v = .020 + .022 * b; v = np.where(a > .72, .10 + .16 * b, v); return grey(v, (.92, 1.0, 1.04)), np.where(a > .72, .72, 1.0).astype(np.float32)
    # 0 curtain wall: 4 m floors, 2 m panes, a darker spandrel, thin bars
    f, c, fy, fx = np.floor(y / 4), np.floor(x / 2), y % 4, x % 2; col, g = glass(c, f, 1); im = new(0); put(im, np.ones((R, R), bool), col, g)
    put(im, fy < 1.05, grey(.055 + .03 * h2(f * 0, f, 5), (.8, 1.0, 1.12)), .62); put(im, (fx < .14) | (np.abs(fy - 1.05) < .07), (.20, .215, .23), 0.0); put(im, (x % 16) < .34, (.26, .27, .28), 0.0); out.append(im)
    # 1 glass behind upright fins
    f, c, fy, fx = np.floor(y / 4), np.floor(x / 1.6), y % 4, x % 3.2; col, g = glass(c, f, 11); im = new(0); put(im, np.ones((R, R), bool), col, g); put(im, fy < .8, (.10, .105, .11), .35); put(im, fx < .5, (.50, .50, .48), 0.0); put(im, (fx >= .5) & (fx < 1.0), col * .45, .55); out.append(im)
    def balcony(im, m, fy, unit, f, s, depth=1.0):
        """One storey of a balcony front: slab edge, glass rail, the shaded room front behind."""
        a = h2(unit, f, s); col, g = glass(np.floor(x / 1.33), f, s + 2); put(im, m, col * .55, g * .42)
        put(im, m & (h2(np.floor(x / 1.33), f, s + 3) > .62), grey(.10 + .05 * a, (1.0, .97, .92)), 0.05)                       # wall piece or drawn curtain in the shade
        put(im, m & (fy > 2.72), (.045, .046, .048), 0.0)                                                                        # under the next slab
        put(im, m & (fy < 1.38), grey(.20 + .04 * a, (.90, 1.0, 1.04)), .30); put(im, m & (np.abs(fy - 1.38) < .05), (.42, .43, .44), 0.0); put(im, m & (fy < .34), (.62, .61, .59), 0.0)
    fy, f = y % 3.2, np.floor(y / 3.2)
    # 2 slab after slab over the whole front, party walls every 8 m
    im = new(.6); balcony(im, np.ones((R, R), bool), fy, np.floor(x / 8), f, 21); put(im, ((x % 8) < .32) & (fy > .34), (.24, .235, .23), 0.0); out.append(im)
    # 3 stacks: balcony bays between piers and flush glass
    im = new((.60, .59, .57)); edges = [(0, 1.6, "w"), (1.6, 9.6, "b"), (9.6, 11.2, "w"), (11.2, 16, "g"), (16, 17.6, "w"), (17.6, 22.4, "p"), (22.4, 24, "w"), (24, 32, "b"), (32, 40, "b"), (40, 41.6, "w"), (41.6, 48, "g"), (48, 50, "w"), (50, 58, "b"), (58, 64, "p")]
    for a, b, k in edges:
        m = (x >= a) & (x < b)
        if k == "b": balcony(im, m, fy, np.floor(x / 8), f, 31); put(im, m & (((x - a) < .3) | ((b - x) < .3)), (.30, .295, .285), 0.0)
        elif k == "g": col, g = glass(np.floor(x / 1.6), f, 33); put(im, m, col, g); put(im, m & (fy < .55), (.14, .145, .15), .25); put(im, m & ((x % 1.6) < .1), (.3, .3, .3), 0.0)
        elif k == "p": q = m & (np.abs((x - a) % 2.4 - 1.2) < .75) & (fy > .95) & (fy < 2.6); col, g = glass(np.floor((x - a) / 2.4) + a, f, 35); put(im, q, col, g * .9); put(im, q & (fy > 2.4), (.05, .05, .05), .2)
    out.append(im)
    # 4 rendered wall with single windows and a small balcony in every fourth bay
    im = new((.50, .485, .455)); bx = x % 4; c = np.floor(x / 4); q = (np.abs(bx - 2) < 1.05) & (fy > .9) & (fy < 2.45); col, g = glass(c, f, 41); put(im, q, col, g * .9); put(im, q & (fy > 2.25), (.04, .04, .04), .2); put(im, (np.abs(bx - 2) < 1.15) & (fy > .78) & (fy < .9), (.60, .59, .56), 0.0); balcony(im, ((c % 4) == 1) & (np.abs(bx - 2) < 1.9), fy, c, f, 43); out.append(im)
    # 5 waving slabs: the white edge swells and thins along the front, shifted from floor to floor
    im = new(.6); balcony(im, np.ones((R, R), bool), fy, np.floor(x / 8), f, 51); w = .34 + .62 * np.clip(np.sin((x / 32 + f * .1) * 2 * math.pi) * .5 + .5, 0, 1) ** 2; put(im, fy < w, (.63, .62, .60), 0.0); out.append(im)
    # 6 white bands and dark strips of windows
    f, fy = np.floor(y / 4), y % 4; im = new((.52, .515, .50)); col, g = glass(np.floor(x / 1.33), f, 61); q = fy > 1.7; put(im, q, col, g); put(im, q & (fy > 3.7), (.05, .05, .05), .3); put(im, q & ((x % 1.333) < .09), (.12, .12, .12), 0.0); put(im, q & ((x % 8) < .5), (.42, .415, .40), 0.0); out.append(im)
    # 7 deep stone grid
    im = new((.44, .415, .375)); bx = x % 2; q = (np.abs(bx - 1) < .62) & (fy > 1.0) & (fy < 3.3); col, g = glass(np.floor(x / 2), f, 71); put(im, q, col, g * .9); put(im, q & (fy > 2.95), (.035, .035, .035), .1); put(im, q & (bx < .6), (.20, .19, .17), 0.0); out.append(im)
    # 8 garage: open decks behind bands and ribs
    fy, f = y % 3.2, np.floor(y / 3.2); im = new((.46, .45, .43)); q = fy > 1.25; put(im, q, grey(.05 + .05 * h2(np.floor(x / 4), f, 81)), 0.0); put(im, (x % 4) < .4, (.40, .39, .37), 0.0); put(im, q & (x % .8 < .22) & (h2(np.floor(x / 16), 0 * f, 83) > .5), (.36, .35, .33), 0.0); out.append(im)
    # 9 plant behind louvres
    im = new((.24, .245, .25)); put(im, (y % .5) < .2, (.09, .09, .095), 0.0); put(im, (x % 4) < .25, (.32, .32, .32), 0.0); out.append(im)
    # 10 white members
    out.append(new((.64, .635, .62)))
    # 11 leaves: clumps lit on top and black between
    rng = np.random.default_rng(7); n = np.zeros((R, R), np.float32)
    for k, a in ((8, .30), (16, .30), (40, .25), (100, .15)):
        q = np.pad(rng.random((k, k)), ((0, 1), (0, 1)), "wrap"); n += a * np.asarray(Image.fromarray(q.astype(np.float32)).resize((R + R // k, R + R // k), Image.BICUBIC))[:R, :R]
    s = np.clip((n - .3) / .45, 0, 1); out.append(np.dstack([.006 + .034 * s ** 1.6, .012 + .046 * s ** 1.6, .005 + .015 * s ** 1.6, np.zeros_like(s)]).astype(np.float32))
    # rain streaks and old paint on the walls: slow, weak, never on the glass
    st = np.repeat(np.asarray(Image.fromarray(np.random.default_rng(9).random((8, 96)).astype(np.float32)).resize((R, R), Image.BICUBIC))[None], 1, 0)[0]
    for k in (2, 3, 4, 5, 6, 7, 8, 10): out[k][..., :3] *= (1.04 - .17 * st * (1 - out[k][..., 3]))[..., None]
    return [im.reshape(R // 4, 4, R // 4, 4, 4).mean((1, 3)) for im in out]


def lights():
    """Lit rooms, 128 x 128 cells of 4 texels: layer 0 flats, 1 offices. The four channels are four sets of rooms that go on one after the other; a smaller level is their true mean, so far windows melt into a glow instead of sparkling."""
    n, k = 128, 4; res = []; rng = np.random.default_rng(23)
    for office in (0, 1):
        im = np.zeros((n, n, 4), np.float32)
        for f in range(n):
            x = 0; mood = rng.random()
            while x < n:
                w = int(rng.integers(3, 26)) if office else int(rng.integers(1, 4)); w = min(w, n - x)
                r = rng.random() * (.55 + .9 * mood) if office else rng.random(); r = r * 1.0; s = 0 if r < .08 else 1 if r < .22 else 2 if r < .40 else 3 if r < .60 else -1
                if s >= 0:
                    v = rng.uniform(.45, 1.0) * np.ones(w) if office else rng.uniform(.18, 1.0, w) ** 1.3
                    if office: v *= rng.uniform(.35, 1.0, w)
                    else: v[rng.random(w) < .2] *= .15
                    im[f, x:x + w, s] = v
                x += w
        res.append(np.repeat(np.repeat(im, k, 0), k, 1))
    return res


def mips(im):
    """Every level from the linear mean of the one above; 8 bit."""
    raw = b""
    while True:
        raw += np.clip(im * 255 + .5, 0, 255).astype(np.uint8).tobytes()
        if im.shape[0] == 1: return raw
        im = im.reshape(im.shape[0] // 2, 2, im.shape[1] // 2, 2, 4).mean((1, 3))


# ---------------------------------------------------------------- pack
def main():
    src = json.load(gzip.open(os.path.join(HERE, "towers.json.gz"), "rt")); T = [t for t in src["towers"] if t["id"] not in DROP]
    sectors = [Mesh() for _ in range(4)]; solids, records, shapes = [], [], []
    for own, t in enumerate(T):
        sec = (0 if t["c"][0] < -400 else 1) + (0 if t["c"][1] < (700 if t["c"][0] < -400 else 1500) else 2); b, h, shape = tower(sectors[sec], t, own)
        low = [poly_of(q["ring"]) for q in t["body"]]; shapes += low
        for q in low: solids.append((q, min(h, 20) if len(low) == 1 and shape[0].area < q.area * .8 else min(h, max(z["z1"] for z in t["body"])) if len(low) == 1 else 12, own))
        solids += [(q, h, own) for q in shape if not q.is_empty]
        records.append((t["id"] & 0x7FFFFFFF, *b.tile, h, t["c"][0], -t["c"][1], int(t["id"] in NAMED), int(t["scan"])))
    fill = Mesh(); low = between(fill, shapes, 1000); sectors.append(fill)
    x = [r[1] for r in records]; y = [r[2] for r in records]
    fx, fy = [int(c[2]) // 1024 - 512 for c in fill.C], [int(c[2]) % 1024 - 512 for c in fill.C]
    tx0, ty0 = min(x + fx) - 1, min(y + fy) - 1; nx, ny = max(x + fx) - tx0 + 2, max(y + fy) - ty0 + 2
    tris = sum(len(m.I) // 3 for m in sectors); body = b""
    for m in sectors:
        A = [np.asarray(q, np.float32).tobytes() for q in (m.P, m.N, m.UV, m.C)]; hz = shade(m, solids)
        body += struct.pack("<II", len(m.P), len(m.I)) + b"".join(A) + hz[:, :4].tobytes() + hz[:, 4:].tobytes() + np.asarray(m.I, np.int32).tobytes()
    pics = [facades(), lights()]
    for im in pics: body += struct.pack("<III", im[0].shape[0], len(im), len(mips(im[0]))) + b"".join(mips(q) for q in im)
    for r in records: body += struct.pack("<iiifffii", *r)
    head = b"SKY2" + struct.pack("<IIIiiiiI", len(sectors), len(records), tris, tx0, ty0, nx, ny, len(body)); z = zlib.compress(body, 9)
    open(os.path.join(HERE, "pack.bin"), "wb").write(head + z)
    old = json.load(open(os.path.join(HERE, "meta.json"))); verts = sum(len(m.P) for m in sectors)
    meta = {"buildings": len(records), "low_houses_invented": low, "triangles": tris, "vertices": verts, "draws": len(sectors), "pack_bytes": len(head) + len(z), "raw_bytes": len(body), "scanned": sum(r[7] for r in records), "landmarks": sum(r[6] for r in records),
            "cameras": old["cameras"], "credit": "Building outlines © OpenStreetMap contributors, ODbL 1.0. Heights: USGS 3DEP and NOAA where the scan meets the footprint, otherwise the map's own figure. US public domain for the scan.", "switch": "--no-skyline"}
    json.dump(meta, open(os.path.join(HERE, "meta.json"), "w"), indent=1, ensure_ascii=False); print({k: v for k, v in meta.items() if k not in ("cameras", "credit")})
    return pics


if __name__ == "__main__":
    import sys
    pics = main()
    if len(sys.argv) > 1:            # look at the pictures: model.py <file.png>
        a = np.concatenate([np.concatenate(pics[0][i:i + 4], 1) for i in (0, 4, 8)])[..., :3]; Image.fromarray((np.clip(a, 0, 1) ** (1 / 2.2) * 255).astype(np.uint8)[::-1]).save(sys.argv[1])
