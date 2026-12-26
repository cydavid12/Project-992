"""Known towers of Miami for model.py: which paint, glass, wall picture and night light each one has, and own simplified forms for those a local looks for.

Outlines and heights come from towers.json.gz and known.json (map and laser scan; `was: fact` = younger than both, lot from the map, height as published, plan a box from memory).
Colour, wall and crown are from memory of the real houses: our own drawing, no photograph used. No names here, only map numbers; Runtime/teamb/realskyline.md says which is which.
"""
import json
import math
import os

import numpy as np
from shapely.geometry import Point, Polygon, box
from shapely.ops import unary_union

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = json.load(open(os.path.join(HERE, "known.json")))
CURTAIN, FINS, SLABS, STACKS, STUCCO, WAVE, RIBBON, PRECAST, GARAGE, PLANT, WHITE, LEAVES, GLASSY, FRAMES = range(14)
# wall paint, times the picture's own colour
W, C, SAND, TAN, PEACH, GREY, SLATE, ROSE, YELLOW, BARE, COPPER, GREEN = ((1.20, 1.19, 1.17), (1.14, 1.07, .95), (1.02, .90, .74), (.82, .70, .56), (1.12, .84, .70), (.80, .82, .85), (.46, .49, .53), (.92, .78, .72), (1.20, 1.02, .66), (.62, .60, .57), (.80, .50, .32), (.34, .62, .52))
# glass, see COATS in facade.gdshader
STEEL, SEA, BRONZE, BLUE, TEAL, SILVER, ROSEGOLD, BLACK = range(8)
# after dark: 0 rooms only, 1 warm crown, 2 white crown, 3 blue, 4 magenta, 5 teal, 6 amber, 7 whole house warm, 8 whole house white, 9 whole house in slowly changing colours, 10 moving light from foot to crown, 11 building site, 12 arena
def paint_code(paint, coat, night): return tuple(int(min(max(v / 1.5, 0), 1) * 255 + .5) for v in paint) + (coat * 16 + night,)


def poly(r): p = Polygon(r).buffer(0); return max(p.geoms, key=lambda g: g.area) if p.geom_type != "Polygon" else p
def ccw(p):
    r = np.asarray(p.exterior.coords)[:-1, :2]; a = (r[:, 0] * np.roll(r[:, 1], -1) - np.roll(r[:, 0], -1) * r[:, 1]).sum(); return r if a > 0 else r[::-1]
def soft(p, r): q = p.buffer(-r, join_style=2).buffer(r, quad_segs=4); return q if q.geom_type == "Polygon" and not q.is_empty else p
def less(p, d): q = p.buffer(-d, join_style=2); return p if q.is_empty else max(q.geoms, key=lambda g: g.area) if q.geom_type != "Polygon" else q
def around(p, n): return ccw(Polygon([p.exterior.interpolate(k / n, normalized=True).coords[0] for k in range(n)]))
def rect(cx, cy, w, d): return box(cx - w / 2, cy - d / 2, cx + w / 2, cy + d / 2)
def body(t, k=None): B = sorted(t["body"], key=lambda q: q["z1"]); return [poly(q["ring"]) for q in B] if k is None else poly(B[k]["ring"])
def tall(t): return poly(max(t["body"], key=lambda q: (q["z1"], poly(q["ring"]).area))["ring"])
def crane(b, x, y, z, turn, reach=38.0):
    d = np.array([math.cos(turn), math.sin(turn)]); b.beam((x, y, z - 6), (x, y, z + 16), 1.6); b.beam((x - d[0] * 12, y - d[1] * 12, z + 15), (x + d[0] * reach, y + d[1] * reach, z + 15), 1.3); b.beam((x, y, z + 16), (x, y, z + 22), 1.0)
    b.beam((x, y, z + 21.5), (x + d[0] * reach * .7, y + d[1] * reach * .7, z + 15.5), .4); b.lamp(x + d[0] * reach, y + d[1] * reach, z + 16.5, 160.0, 0); b.lamp(x, y, z + 22.5, 160.0, 0)


# ------------------------------------------------------------------------------------------------ forms: (tower, record, height, wall) -> outline at the top
def cubes(b, t, h, lay):
    """Nine glass cubes, each pushed aside from the one below; the two highest are still bare frames (topped out December 2026)."""
    b.block(body(t, 0), 0, 24, CURTAIN); s = 31.0; e = h / 9; x, y = -2706.0, 85.0; go = ((0, 0), (4.6, -3.0), (-3.4, 3.4), (4.4, 4.0), (-4.6, -2.6), (3.6, -4.0), (-4.2, 3.0), (4.2, 2.2), (-1.0, -2.4))
    for k, (u, v) in enumerate(go):
        q = rect(x + u, y + v, s, s); z = k * e
        if k < 7: b.block(q, z + (1.4 if k else 0), z + e, CURTAIN); b.block(less(q, 2.2), z - .2, z + 1.6, PLANT)
        else: b.colour(C); b.block(q, z + 1.0, z + e, GARAGE); b.block(less(q, 5), z, z + e, PLANT)
        if k: b.soffit(q, z + 1.4)
    crane(b, x + 9, y + 9, h, 2.3); return rect(x - 1, y - 2.4, s, s)

def tulip(b, t, h, lay):
    b.block(body(t, 0), 0, 48, GARAGE); p = soft(tall(t), 7); r = around(p, 20); m = r.mean(0); zs = (48, 90, 130, 165, 195, 220, 240, 256, h); s = (.80, .83, .88, .95, 1.03, 1.08, 1.06, .97, .74); R = [m + (r - m) * k for k in s]
    for i in range(8): b.wall(R[i], R[i + 1], zs[i], zs[i + 1], lay, True)
    return Polygon(R[-1])

def ripple(b, t, h, lay):
    """Slab edges that swell and draw in from floor to floor."""
    b.block(body(t, 0), 0, 42, GARAGE); r = around(soft(tall(t), 8), 24); m = r.mean(0); d = (r - m) / np.linalg.norm(r - m, axis=1)[:, None]; zs = np.linspace(42, h - 9, 15); a = np.arange(24) / 24 * 2 * math.pi
    R = [r + d * (1.9 * np.sin(z / 27.0 + 2 * a) + .8 * np.sin(z / 11.0 - 3 * a))[:, None] for z in zs]
    for i in range(14): b.wall(R[i], R[i + 1], zs[i], zs[i + 1], lay, True)
    q = less(Polygon(R[-1]), 4); b.block(q, h - 9, h, CURTAIN); return q

def sail(b, t, h, lay):
    """The bayfront sail, by the steps of the scan: the bay end stands, the river end leans back slowly, then fast; the bay end curves in a little under the top."""
    r = ccw(soft(body(t, 0), 5)); r = np.asarray(Polygon(r).segmentize(9.0).exterior.coords)[:-1, :2]; r = ccw(Polygon(r)); x0, x1 = r[:, 0].min(), r[:, 0].max(); b.block(body(t, 0), 0, 24, CURTAIN)
    zs = (24, 90, 120, 145, 165, 182, 198, 212, 226, 238, h); a = (0, .02, .06, .12, .20, .28, .35, .41, .47, .54, .64); e = (0, 0, 0, 0, .01, .03, .05, .07, .10, .13, .17); R = []; yc = r[:, 1].mean()
    for u, v in zip(a, e): k = (r[:, 0] - x0) / (x1 - x0); lo, hi = x0 + (x1 - x0) * u, x1 - (x1 - x0) * v; s = 1 - .35 * v / .17 * .5; R.append(np.stack([lo + (hi - lo) * k, yc + 4 * v + (r[:, 1] - yc) * s], 1))
    for i in range(len(zs) - 1): b.wall(R[i], R[i + 1], zs[i], zs[i + 1], lay, True)
    return Polygon(R[-1])

def staircase(b, t, h, lay):
    """The old financial centre: a stone prism whose bay corner climbs down in steps over the last fifteen floors."""
    p = body(t, 0); x0, y0, x1, y1 = p.bounds; n = 9; z0 = h * .74; b.block(p, 0, z0, lay); e = p; dz = (h - z0) / n
    for k in range(1, n + 1):
        cut = Polygon([(x1 + 1, y1 + 1), (x1 + 1, y1 - (y1 - y0) * .105 * k), (x1 - (x1 - x0) * .085 * k, y1 - (y1 - y0) * .105 * k), (x1 - (x1 - x0) * .085 * k, y1 + 1)]); e = p.difference(cut).intersection(box(x0 - 1, y0 - 1, x1 - (x1 - x0) * .055 * k, y1 + 1)); e = e if e.geom_type == "Polygon" else max(e.geoms, key=lambda g: g.area)
        b.block(e, z0 + dz * (k - 1), z0 + dz * k, lay)
    return e

def exo(b, t, h, lay):
    """The slim tower by the park in its white outer skeleton: two lines on each side that part, reach the corners at a third of the height, cross at two thirds and open again. Course of the lines from the unread landmarks work."""
    B = body(t); big = box(-2851.2, 811.3, -2811.2, 848.9); z0 = 14.0; b.block(poly(t["body"][0]["ring"]), 0, 25, FINS); r = ccw(soft(big, 4)); core = less(soft(big, 4), 2.0); b.block(core, z0, h - 6, CURTAIN)
    hz = (0, .05, .12, .20, .27, .335, .40, .48, .56, .635, .71, .79, .87, .94, 1.0); u = (.36, .33, .40, .60, .82, .955, .92, .68, .35, 0, -.36, -.68, -.88, -.95, -.90); x0, y0, x1, y1 = big.bounds; mx, my, hx, hy = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2, (y1 - y0) / 2
    for sx, sy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        for sg in (1, -1):
            P = [(mx + sx * hx + abs(sy) * k * sg * hx * .96, my + sy * hy + abs(sx) * k * sg * hy * .96, z0 - 14 + q * (h - z0 + 14)) for q, k in zip(hz, u)]
            for i in range(len(P) - 1): b.beam(P[i], P[i + 1], 2.4 if i < 8 else 1.9)
    for sx in (-1, 1):
        for sy in (-1, 1): b.beam((mx + sx * hx * .93, my + sy * hy * .93, 14), (mx + sx * hx * .93, my + sy * hy * .93, h), 1.7)
    b.block(big.buffer(.3), h - 2.2, h, WHITE); return core

def three(b, t, h, lay):
    """Three round tiers toward the river on a garage: outlines of the map's own parts. White bands of metal and glass; floodlit after dark."""
    P = [(z, poly(r)) for z, r in DATA["parts"]["300232867"]]; z = 0.0; tops = sorted({q[0] for q in P if q[0] < 182})
    b.block(unary_union([q for _, q in P]).buffer(6, join_style=2).buffer(0), 0, 38, GARAGE)
    for k in tops:
        u = unary_union([q.buffer(.15) for a, q in P if a >= k]); u = (max(u.geoms, key=lambda g: g.area) if u.geom_type != "Polygon" else u).simplify(.4); b.block(Polygon(u.exterior), max(z, 38), k - 2.6, lay); b.block(Polygon(u.buffer(.6).exterior), k - 2.6, k, WHITE); z = k
    q = [q for a, q in P if a > 182][0]; b.block(q, 180, h - 1, PLANT); return q

def press(b, t, h, lay):
    """The old press tower: broad base, slim yellow shaft, set-back lantern, small dome. Parts and heights from the map."""
    P = [(z, poly(r)) for z, r in DATA["parts"]["290629021"]]; b.block(P[6][1], 0, 15.2, PRECAST); b.block(P[5][1], 15.2, 20, PRECAST); s = P[4][1]; m = np.asarray(s.centroid.coords[0]); q = P[3][1]
    b.block(s, 15, 55, PRECAST); b.block(s.buffer(.8, join_style=2), 54, 55.6, WHITE); b.block(q.buffer(.6, join_style=2), 55.6, 63.4, STUCCO); b.block(q.buffer(1.2, join_style=2), 63.4, 64.4, WHITE); o = Point(m).buffer(4.0, quad_segs=2); b.block(o, 64.4, 70, STUCCO); r = ccw(o)
    for z0, z1, s0, s1 in ((70, 73.5, .85, .72), (73.5, 76.2, .72, .25)): b.wall(m + (r - m) * s0, m + (r - m) * s1, z0, z1, WHITE, True)
    b.mast(m[0], m[1], 76, 83, .5); return None

def court(b, t, h, lay):
    """The old court house: two broad steps, a stone shaft, a stepped pyramid."""
    P = [(z, poly(r)) for z, r in DATA["parts"]["294683600"]]; b.block(P[2][1], 0, 20, lay); b.block(P[1][1], 20, 32, lay); s = P[0][1]; b.block(s, 32, 82, lay); b.block(s.buffer(.7, join_style=2), 81, 82.4, WHITE)
    for k in range(6): b.block(less(s, 1.8 + 1.75 * k), 82.4 + k * 3.0, 85.4 + k * 3.0, WHITE if k > 2 else lay)
    r = ccw(less(s, 11)); m = r.mean(0); b.wall(r, m + (r - m) * .08, 100.4, h, WHITE); return less(s, 9)

def arena(b, t, h, lay):
    p = poly(DATA["parts"]["25312625"][0][1]); p = p.simplify(3.0); b.block(p, 0, 17, CURTAIN); b.block(p.buffer(2.5), 17, 20, WHITE); b.block(less(p, 5), 20, 31, WHITE); r = around(less(p, 5), 28); m = r.mean(0)
    b.wall(r, m + (r - m) * .84, 31, 37.5, WHITE, True); b.wall(m + (r - m) * .84, m + (r - m) * .5, 37.5, 41.3, WHITE, True); return Polygon(m + (r - m) * .6)

def halls(b, t, h, lay):
    """The opera house and concert hall: pale stone in steps, as the scan has them."""
    b.block(tall(t), 0, 12, lay); q = None
    for z0, z1, r in DATA["steps"].get(str(t["id"]), []): q = poly(r); b.block(q, z0, z1, lay)
    return q or tall(t)

def laser(b, t, h, lay):
    """The steps the scan measured, one above the other."""
    S = DATA["steps"][str(t["id"])]; k0 = h / S[-1][1]; S = [(z0 * k0, z1 * k0, poly(r)) for z0, z1, r in S]; p = body(t, 0); b.block(p, 0, S[0][0], GARAGE if S[0][0] < 60 else lay)
    for z0, z1, q in S: b.block(q, z0, z1, PLANT if q.area < .28 * p.area and z1 - z0 < 9 else lay)
    return S[-1][2] if len(S) < 2 or S[-1][2].area > .3 * p.area else S[-2][2]

def lighthouse(b, t, h, lay):
    """The pastel tower at the harbour mouth: steps of the scan, then a round lantern with a green roof."""
    S = [(z0, z1, poly(r)) for z0, z1, r in DATA["steps"][str(t["id"])]]; b.block(body(t, 0), 0, 30, lay); b.block(soft(body(t, 0), 5), 30, S[0][1], lay)
    for z0, z1, q in S[1:]: b.block(q, z0, z1, lay)
    q = S[-1][2]; m = np.asarray(q.centroid.coords[0]); r = ccw(Point(m).buffer(11, quad_segs=3)); z = S[-1][1]; b.wall(r, r, z, z + 5, STUCCO, True); b.colour(GREEN); b.wall(m + (r - m) * 1.06, m + (r - m) * .12, z + 5, h, WHITE, True); return Point(m).buffer(3)

def arch(b, t, h, lay):
    """The office tower whose street front is one hollow arch: the middle of the east side draws back, most at mid height."""
    p = body(t, 0); m, L = np.asarray(p.centroid.coords[0]), None; c = np.asarray(p.minimum_rotated_rectangle.exterior.coords)[:4]; e, f = c[1] - c[0], c[2] - c[1]; ln, sh = (e, f) if np.hypot(*e) > np.hypot(*f) else (f, e); LL, SS = np.hypot(*ln), np.hypot(*sh); ln, sh = ln / LL, sh / SS; sh = sh if sh[0] > 0 else -sh; b.block(p, 0, 22, lay)
    zs = np.linspace(22, h - 14, 13); n = 11; R = []
    for z in zs:
        k = (z - 22) / (h - 36); row = []
        for i in range(n): s = -1 + 2 * i / (n - 1); half = .92 * math.sqrt(max(1 - (k * .97) ** 2.2, 0)); deep = 9.0 * max(1 - (s / max(half, .05)) ** 2, 0) ** .5 if abs(s) < half else 0.0; row.append(m + ln * s * LL / 2 + sh * (SS / 2 - deep))
        back = [m + ln * s * LL / 2 - sh * SS / 2 for s in (1, 0, -1)]; R.append(np.array(row + back))
    flip = (np.array([R[0][:, 0] * np.roll(R[0][:, 1], -1) - np.roll(R[0][:, 0], -1) * R[0][:, 1]]).sum() < 0); R = [r[::-1] if flip else r for r in R]
    for i in range(12): b.wall(R[i], R[i + 1], zs[i], zs[i + 1], lay)
    q = less(p, 2.5); b.block(p, h - 14, h - 8, lay); b.block(less(p, 6), h - 8, h, CURTAIN); return less(p, 6)

def wedge(b, t, h, lay):
    """Three-cornered house with round corners, balconies all round, a glass crown standing free above the roof."""
    B = t["body"]; b.block(poly(B[0]["ring"]), 0, B[0]["z1"], GARAGE); p = soft(poly(B[1]["ring"]), 6); b.block(p, B[1]["z0"], B[1]["z1"], lay); q = soft(poly(B[2]["ring"]), 5); b.block(less(q, 1), B[2]["z0"] - .5, h, CURTAIN); return less(q, 2)

def screens(b, t, h, lay):
    """The tallest slab of the avenue: long, rounded ends, stepped screens of different height round the plant."""
    b.block(body(t, 0), 0, 59, GARAGE); p = soft(tall(t), 9); b.block(p, 59, h - 16, lay); m = np.asarray(p.centroid.coords[0]); a, c, d, e = p.bounds
    b.block(less(p, 1.0).intersection(box(a, c, d, m[1] + 12)), h - 16, h, CURTAIN); b.block(less(p, 1.0).intersection(box(a, m[1] + 12, d, e)), h - 16, h - 7, CURTAIN); return less(p, 6)

def steps(b, t, h, lay):
    p = body(t, 0); b.block(p, 0, h * .82, lay); b.block(less(p, 2.8), h * .82, h * .90, lay); b.block(less(p, 5.6), h * .90, h * .955, lay); b.block(less(p, 8.6), h * .955, h, WHITE); return less(p, 8.6)

def prow(b, t, h, lay):
    """Sharp grey glass house whose two long walls run on above the roof as slanting blades."""
    B = sorted(t["body"], key=lambda q: q["z1"]); [b.block(poly(q["ring"]), q["z0"], q["z1"], GARAGE) for q in B[:-1]]; p = tall(t); z = h - 16; b.block(p, 0, z, lay); r = ccw(p); m = r.mean(0); b.block(less(p, 5), z, z + 7, PLANT)
    x0, y0, x1, y1 = p.bounds
    for k, half in enumerate((box(x0, y0, m[0] - 3, y1), box(m[0] + 4, y0, x1, y1))):
        q = less(p, .6).intersection(half); q = q if q.geom_type == "Polygon" else max(q.geoms, key=lambda g: g.area); a = ccw(q.simplify(1)); c = a.mean(0); e = c + (a - c) * np.array([.35, .9]) + np.array([(-1 if k == 0 else 1) * 2.0, 0]); b.wall(a, e, z, h if k else h - 6, CURTAIN)
    return less(p, 8)

def waist(b, t, h, lay):
    """Narrow at the waist: three volumes of glass, the middle one drawn in."""
    b.block(body(t, 0), 0, 22, WHITE); r = around(soft(tall(t), 4), 20); m = r.mean(0); zs = (22, 80, 84, 100, 128, 142, 146, h); s = (1.0, 1.0, .90, .86, .86, .90, 1.0, 1.0)
    for i in range(7): b.wall(m + (r - m) * [s[i], 1], m + (r - m) * [s[i + 1], 1], zs[i], zs[i + 1], lay, True)
    return Polygon(m + (r - m) * .8)

def plain(b, t, h, lay):
    """Parts as they are; the tower with soft corners, a drawn-in top floor and one lower box of plant."""
    B = sorted(t["body"], key=lambda q: q["z1"]); p = tall(t); base = [q for q in B if q["z1"] < h * .6]
    for q in base: b.block(poly(q["ring"]), q["z0"], q["z1"], GARAGE if q["z1"] < 65 else lay)
    if p.area > 2700:                    # the map has the whole lot: a garage with a slab on it
        b.block(p, 0, 30, GARAGE); base = [{"z1": 30, "ring": ccw(p).tolist()}]; lot = p; d = 1.0
        while p.area > 2050 and d < 40: p = less(lot, d); d += 1
    p = soft(p, 4); b.block(p, max([q["z1"] for q in base] + [0]) if base and poly(base[-1]["ring"]).buffer(2).covers(p) else 0, h - 9, lay); b.block(less(p, 3), h - 9, h - 3.5, CURTAIN); b.block(less(p, 7), h - 3.5, h, PLANT); return less(p, 3)

def site(b, t, h, lay):
    """Half way up: glass below, bare floors above, two cranes."""
    b.block(body(t, 0), 0, 30, GARAGE); p = tall(t); b.block(p, 30, h * .62, lay); b.block(p, h * .62, h, GARAGE); m = p.centroid; crane(b, m.x + 14, m.y + 8, h, .6); return less(p, 4)

def parts(b, t, h, lay):
    """Every part of the map at its own height, the highest with a white frame round it."""
    B = sorted(t["body"], key=lambda q: q["z1"])
    for q in B: b.block(poly(q["ring"]), q["z0"], q["z1"] if q is not B[-1] else h, GARAGE if q["z1"] < 45 else lay)
    p = poly(B[-1]["ring"]); r = ccw(p.minimum_rotated_rectangle)
    for i in range(4): u, v = r[i], r[(i + 1) % 4]; b.beam((*u, h - 14), (*u, h + 1), 1.5); b.beam((*u, h), (*v, h), 1.8)
    return p


# number on the map: form (None = the ordinary one), height (None = as measured), wall, paint, glass, night
KNOWN = {
    1459955388: (cubes, 319.7, CURTAIN, GREY, SILVER, 11),
    676817045: (screens, 265.0, SLABS, W, BLUE, 2),
    954745204: (wedge, 224.0, WAVE, W, STEEL, 2),
    1180320017: (plain, 157.0, WAVE, W, BRONZE, 1),
    463472271: (plain, None, GLASSY, SLATE, STEEL, 0),
    1198194479: (plain, 176.5, STACKS, W, BLUE, 0),
    995419557: (plain, None, RIBBON, SAND, BRONZE, 0),
    812641422: (ripple, 290.0, GLASSY, W, STEEL, 11),
    1363671549: (tulip, 272.0, GLASSY, W, BLUE, 11),
    300491451: (ripple, 258.5, WAVE, W, SILVER, 11),
    995059087: (sail, 249.0, GLASSY, SLATE, BLUE, 3),
    51806483: (steps, 240.0, FINS, C, STEEL, 2),
    398246359: (staircase, 233.0, PRECAST, (1.12, 1.0, .93), BRONZE, 1),
    283161497: (laser, 160.7, SLABS, W, SEA, 1),
    995060605: (plain, None, CURTAIN, GREY, SILVER, 2),
    9396621: (exo, 216.0, CURTAIN, W, BLACK, 2),
    483326775: (prow, None, CURTAIN, GREY, STEEL, 2),
    992535952: (parts, None, GLASSY, W, BLUE, 10),
    319427738: (plain, None, STACKS, W, BLUE, 1),
    919062007: (plain, None, CURTAIN, GREY, BLUE, 3),
    1071017393: (plain, None, GLASSY, W, STEEL, 0),
    465518927: (plain, None, SLABS, W, TEAL, 5),
    954745216: (laser, None, SLABS, GREY, BLACK, 4),
    300232867: (three, 191.0, RIBBON, W, SILVER, 9),
    300211766: (plain, None, STACKS, C, SEA, 1),
    319427739: (plain, None, GLASSY, W, BLUE, 3),
    435234024: (plain, None, STACKS, W, SEA, 0),
    296968438: (laser, None, GLASSY, W, STEEL, 6),
    296968436: (laser, None, GLASSY, W, STEEL, 6),
    296968437: (plain, None, GLASSY, W, STEEL, 0),
    952486637: (laser, None, CURTAIN, GREY, BLUE, 2),
    237435619: (plain, None, FRAMES, W, STEEL, 2),
    444351430: (plain, 188.0, GLASSY, W, BRONZE, 1),
    995059089: (plain, 183.0, WAVE, W, BLUE, 2),
    587693106: (plain, None, STACKS, W, TEAL, 3),
    643553505: (plain, None, SLABS, W, BLUE, 0), 643553506: (plain, None, GLASSY, W, SEA, 0), 643553511: (plain, None, WAVE, W, STEEL, 2),
    1360151970: (plain, None, WAVE, W, BLUE, 0), 628377019: (plain, None, WAVE, W, SEA, 0), 927927331: (plain, None, WAVE, W, STEEL, 0),
    468023495: (plain, None, GLASSY, W, BLUE, 2),
    468023480: (plain, None, GLASSY, W, BLUE, 0),
    435238579: (plain, None, STACKS, PEACH, SEA, 0), 435234049: (plain, None, STACKS, SAND, SEA, 0),
    255191962: (plain, 198.0, SLABS, W, BLUE, 2), 435730634: (plain, 198.0, SLABS, W, STEEL, 2),
    1099368834: (plain, 198.0, FINS, W, TEAL, 0),
    954741754: (waist, 198.0, GLASSY, GREY, SILVER, 0),
    6: (plain, 198.0, FRAMES, COPPER, ROSEGOLD, 11),
    1201845149: (plain, 213.0, GLASSY, SLATE, BLACK, 4),
    1390991222: (plain, 176.5, WAVE, W, STEEL, 0),
    7: (site, 130.0, CURTAIN, GREY, BLUE, 11),
    996951351: (plain, None, STACKS, W, STEEL, 0),
    435740069: (laser if "435740069" in DATA["steps"] else plain, None, STACKS, SAND, BRONZE, 0),
    1105389915: (plain, None, GLASSY, W, BLUE, 0), 1105389918: (plain, None, GLASSY, W, BLUE, 0),
    375937493: (plain, None, RIBBON, C, BRONZE, 1),
    463472237: (plain, None, STACKS, C, BRONZE, 4),
    300510112: (arch, 148.0, CURTAIN, GREY, BLUE, 2),
    995419556: (plain, 155.0, PRECAST, SAND, BRONZE, 0),
    294683600: (court, 103.8, PRECAST, C, BLACK, 7),
    290629021: (press, 83.0, PRECAST, YELLOW, BLACK, 7),
    25312625: (arena, 41.3, WHITE, W, BLACK, 12),
    314061996: (halls, 36.3, WHITE, SAND, BLACK, 7),
    300486578: (plain, None, CURTAIN, GREY, SEA, 3), 300193839: (plain, None, PRECAST, ROSE, BRONZE, 0), 299469143: (plain, None, RIBBON, ROSE, BRONZE, 0), 300247847: (plain, None, RIBBON, C, SEA, 0),
    300492232: (plain, None, SLABS, W, SEA, 0), 400594464: (plain, None, GLASSY, W, BLUE, 0), 300267002: (plain, None, PRECAST, ROSE, BLACK, 2),
    # South Beach, both sides of the harbour mouth
    117915459: (lighthouse, 151.2, STACKS, PEACH, SEA, 6),
    301906634: (laser, 149.1, SLABS, W, SEA, 2), 301920897: (laser, 130.0, SLABS, W, SEA, 2),
    117915438: (laser, 127.0, SLABS, W, TEAL, 0), 237435613: (laser, None, SLABS, W, TEAL, 0), 117915448: (plain, None, GLASSY, GREY, SILVER, 0), 263002505: (laser, 95.3, STUCCO, PEACH, SEA, 0),
    258423134: (plain, None, STACKS, W, BLUE, 4), 237435612: (plain, None, SLABS, W, SEA, 0),
}
