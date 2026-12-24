"""Authoring source for the GT3 RS side graphic and rear badge (run outside Blender, needs shapely).

Hand-placed control points in design units: 6 units = 1 px of direct_side (about 3489 units per metre on the
door), u to the rear of the left side, v down. Output: details_gfxdata.py (rings in metres, v up).
Usage: python details_gfx_author.py out.py
"""
import sys
from shapely.geometry import Polygon, LineString, MultiPolygon, box
from shapely.ops import unary_union

UPM = 3489.0


def spline(pts, closed=True, n=24):
    """Hermite spline through pts; a third tuple item marks a sharp corner."""
    P = [(p[0], p[1]) for p in pts]
    C = [len(p) > 2 for p in pts]
    N, out = len(P), []
    for i in range(N if closed else N - 1):
        j = (i + 1) % N
        a, b = P[i], P[j]
        ends = not closed
        pa = a if C[i] or (ends and i == 0) else P[i - 1]
        pb = b if C[j] or (ends and j == N - 1) else P[(j + 1) % N]
        L = ((b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2) ** .5

        def tan(p, m, q):
            """Tangent at m of the circle-like arc p-m-q (chord slopes weighted by the opposite length)."""
            d0 = ((m[0] - p[0]) ** 2 + (m[1] - p[1]) ** 2) ** .5
            d1 = ((q[0] - m[0]) ** 2 + (q[1] - m[1]) ** 2) ** .5
            v = [((m[k] - p[k]) / d0 * d1 if d0 else 0) + ((q[k] - m[k]) / d1 * d0 if d1 else 0) for k in (0, 1)]
            if not d0 or not d1:
                v = [q[k] - p[k] for k in (0, 1)]
            h = (v[0] ** 2 + v[1] ** 2) ** .5 or 1
            z = [q[k] - p[k] for k in (0, 1)]
            g = (z[0] ** 2 + z[1] ** 2) ** .5 or 1
            return ((v[0] / h + z[0] / g) * L / 2, (v[1] / h + z[1] / g) * L / 2)
        ta, tb = tan(pa, a, b), tan(a, b, pb)
        if C[i] and C[j]:
            out.append(a)
            continue
        m = max(3, min(n, int(L / 5)))
        for k in range(m):
            t = k / m
            h0, h1 = 2*t**3 - 3*t*t + 1, t**3 - 2*t*t + t
            h2, h3 = -2*t**3 + 3*t*t, t**3 - t*t
            out.append(tuple(h0*a[q] + h1*ta[q] + h2*b[q] + h3*tb[q] for q in (0, 1)))
    if not closed:
        out.append(P[-1])
    return out


def poly(pts, dx=0):
    return Polygon(spline([(p[0] + dx, *p[1:]) for p in pts])).buffer(0)


def soft(g, r):
    """Round convex and concave corners by r."""
    return g.buffer(-r, 24).buffer(2 * r, 24).buffer(-r, 24)


T, G3 = 1440, 2760  # local offsets of the two drawing tiles
c = 1

# --- band -------------------------------------------------------------------------------------------------
band_top = [(-527, 295), (0, 281), (1000, 257), (1760, 240), (2420, 228), (3000, 219), (3560, 217), (3900, 224), (4357, 246)]
band_bot = [(4298, 552), (3900, 536), (3560, 522), (2640, 523), (1560, 540), (0, 555), (-467, 563)]
band = Polygon(spline(band_top, False) + spline(band_bot, False))
band = band.buffer(-48, 24).buffer(48, 24).union(band.intersection(box(-600, 200, 4400, 420)).buffer(-14, 16).buffer(14, 16))

# --- G ----------------------------------------------------------------------------------------------------
g_outer_hi = [(1034, 143), (880, 156), (700, 184), (540, 218), (400, 261), (300, 303)]
g_low = [(170, 373), (112, 418), (97, 455), (118, 490), (180, 512), (290, 522), (430, 518), (600, 497), (740, 465),
         (850, 420), (930, 365), (1008, 285, c), (860, 288), (720, 303), (610, 326), (537, 373, c), (700, 360), (862, 340, c),
         (800, 381), (700, 415), (560, 440), (420, 450), (310, 450), (255, 441), (243, 420), (270, 385), (350, 340),
         (470, 293), (600, 268)]
G_side = poly([(1034, 143, c)] + g_outer_hi[1:] + g_low + [(760, 256, c), (1034, 250, c)])
G_badge = poly([(1048, 135, c)] + g_outer_hi[1:] + g_low[:-2] + [(470, 285), (600, 248), (760, 227), (985, 216, c)])
G_line = poly([(268, 277, c), (400, 221), (560, 171), (720, 143), (900, 127), (1056, 119, c), (1034, 143, c)] + g_outer_hi[1:] + [(210, 350, c)])

# --- T ----------------------------------------------------------------------------------------------------
T_stem = [(1088, 495, c), (1165, 497), (1212, 482), (1242, 452)]
T_side = poly([(1333, 197, c)] + T_stem + [(1412, 247, c), (1412, 150, c), (1333, 150, c)])
T_badge = poly([(1165, 128, c), (1752, 108, c), (1690, 218, c), (1448, 224, c), (1242, 452)][:4] + [(1262, 432)] +
               [(1212, 482), (1165, 497), (1088, 495, c), (1312, 228, c), (1072, 235, c)])
T_line = poly([(1120, 120, c), (1430, 107), (1762, 98, c), (1746, 113, c), (1440, 121), (1165, 133, c), (1115, 182, c), (1064, 182, c)])
T_lite = poly([(1280, 197, c), (1333, 197, c), (1273, 270, c), (1219, 270, c)])

# --- 3 ----------------------------------------------------------------------------------------------------
three_low = [(738, 270, c), (780, 292), (791, 320), (770, 358), (700, 402), (580, 443), (430, 470), (250, 486), (110, 485),
             (10, 478, c), (85, 413, c), (200, 420), (350, 415), (480, 397), (580, 370), (618, 342), (605, 322), (560, 311),
             (480, 306), (380, 307, c), (425, 260, c), (500, 258), (600, 248), (680, 227)]
three_side = poly(three_low + [(722, 200, c), (722, 150, c), (835, 150, c), (835, 230, c)], T)
three_badge = poly([(430, 126, c), (520, 112), (640, 107), (760, 113), (835, 132), (860, 165), (835, 215)] +
                   [(752, 268)] + three_low[1:-2] + [(600, 245), (668, 218), (690, 192), (640, 178), (520, 181), (358, 204, c)], T)
three_line = poly([(405, 116, c), (520, 101), (650, 97), (740, 105), (832, 130, c), (720, 117), (600, 113), (500, 121),
                   (430, 133, c), (374, 173, c), (322, 174, c)], T)
three_mid = poly([(380, 236, c), (520, 233), (620, 214), (692, 186, c), (712, 186), (722, 200), (680, 227), (600, 248), (500, 258),
                  (425, 260, c), (380, 262, c)], T)

# --- RS outline (one closed centreline shared by both letters) ------------------------------------------------
# R entries in tile T, S entries in tile G3
def t(*p): return [(q[0] + T, *q[1:]) for q in p]
def s(*p): return [(q[0] + G3, *q[1:]) for q in p]
def fillet(pts):
    """Closed polyline whose corner k is replaced by a curve starting d_k before and after the vertex."""
    out = []
    for i, (x, y, d) in enumerate(pts):
        for k in range(13):
            w = k / 12
            q = []
            for px, py, _ in (pts[i - 1], pts[(i + 1) % len(pts)]):
                L = ((px - x) ** 2 + (py - y) ** 2) ** .5
                q.append((x + (px - x) / L * d, y + (py - y) / L * d, x + (px - x) / L * d * .42, y + (py - y) / L * d * .42))
            a, b = q
            m = 1 - w
            out.append(tuple(m**3 * a[n] + 3*m*m*w * a[n + 2] + 3*m*w*w * b[n + 2] + w**3 * b[n] for n in (0, 1)))
    return out


loop = t((1110, 124, 6), (853, 462, 6), (1056, 460, 6), (1242, 199, 6), (1494, 199, 26), (1452, 254, 30), (1292, 255, 6),
         (1198, 379, 22), (1500, 467, 110))
loop += s((868, 468, 170), (1040, 243, 5), (655, 246, 20), (722, 196, 44), (1068, 195, 5), (1112, 112, 5), (605, 114, 180),
          (415, 313, 26), (786, 317, 18), (690, 373, 60), (98, 371, 20), (152, 314, 42), (285, 310, 50), (374, 160, 44), (322, 117, 50))
rs_ring = LineString((lambda q: q + q[:1])(fillet(loop)))
RS_side = rs_ring.buffer(18, 16)
RS_badge = rs_ring.buffer(13, 16)

R_line = Polygon(spline(t((972, 240, c), (1095, 80, c), (1560, 73)) + s((180, 73), (268, 76), (322, 93), (376, 132, c), (300, 104), (240, 97), (0, 99))
                        + t((1115, 106, c), (1016, 240, c)))).buffer(0)
R_in = poly([(1175, 240, c), (1234, 160, c), (1470, 159, c), (1488, 160), (1497, 170), (1488, 181), (1470, 184, c), (1250, 184, c), (1211, 240, c)], T)
R_cnt = poly([(1262, 217, c), (1446, 217, c), (1436, 229), (1400, 235), (1290, 236, c), (1248, 240, c)], T)
R_leg = poly([(348, 153, c), (355, 166), (345, 186), (318, 230, c), (282, 230, c), (322, 192)], G3)
S_line = poly([(470, 226, c), (508, 163), (560, 121), (640, 91), (780, 71), (950, 65), (1095, 66), (1125, 76), (1146, 104, c),
               (1090, 93), (950, 93), (800, 98), (680, 118), (590, 157), (512, 226, c)], G3)
S_in = poly([(640, 220, c), (690, 180), (760, 156), (850, 150), (1058, 148, c), (1078, 130, c), (1090, 134, c), (1068, 176, c), (850, 178),
             (770, 188), (712, 212), (690, 228, c)], G3)
S_cnt = poly([(770, 216, c), (1052, 216, c), (1040, 232, c), (752, 232, c)], G3)

side = band.difference(unary_union([G_side, T_side, three_side]))
side = side.difference(RS_side.intersection(box(2200, 0, 4400, 600)))
rs_lines = unary_union([R_line, R_in, R_cnt, R_leg, S_line, S_in, S_cnt]).difference(RS_side)
side = unary_union([side, G_line, T_line, T_lite, three_line, three_mid, rs_lines])
side = side.buffer(-2, 8).buffer(5, 8).buffer(-3, 8)
badge = unary_union([soft(G_badge, 3), soft(T_badge, 3), soft(three_badge, 3), RS_badge])


# --- plate lettering: own engraved-plate alphabet, stroke skeletons in mm (cap height 76, stroke 10.5) ------------
def path(pts):
    """Open skeleton with filleted inner vertices."""
    f = fillet(pts)
    return LineString([pts[0][:2]] + f[13:-13] + [pts[-1][:2]])


H, W, K = 76.0, 10.5, 5.25


PLATE_TEXT = "RXK 723"   # invented random plate; change it here and regenerate


def glyphs():
    """Alphabet for the plate: character -> (shape, advance width)."""
    def st(p, cap=2): return path(p).buffer(K, 24, cap_style=cap, join_style=1)
    def bar(a, b, c=2): return LineString([a, b]).buffer(K, 24, cap_style=c)
    T = H - K
    clip = box(-20, 0, 80, H)
    bowl = st([(K, 34.5, 0), (40, 34.5, 17), (40, T, 17), (K, T, 0)])
    R = unary_union([box(0, 0, W, H), bowl, Polygon([(20, 34), (32, 35), (47, 0), (35, 0)])])
    Kk = unary_union([box(0, 0, W, H), Polygon([(W, 24), (47, H), (34, H), (W, 41)]), Polygon([(16.5, 36), (25, 46), (48, 0), (35.5, 0)])])
    X = unary_union([Polygon([(0, 0), (12, 0), (47, H), (35, H)]), Polygon([(35, 0), (47, 0), (12, H), (0, H)])])
    V = Polygon([(0, H), (11.5, H), (24, 17), (36.5, H), (48, H), (30, 0), (18, 0)])
    Hh = unary_union([box(0, 0, W, H), box(36, 0, 46.5, H), box(0, 33, 46.5, 43.5)])
    L = unary_union([box(0, 0, W, H), box(0, 0, 42, W)])
    Tt = unary_union([box(0, H - W, 46, H), box(17.75, 0, 28.25, H)])
    ring = path_ring()
    two = unary_union([st([(K, 54, 0), (K, T, 16), (39, T, 16), (39, 41, 14), (K, 12, 6), (K, K, 0)]), box(0, 0, 44, W)])
    three = unary_union([st([(K, 56, 0), (K, T, 15), (39, T, 15), (39, 39, 13), (18, 39, 0)]),
                         st([(18, 39, 0), (40, 39, 14), (40, K, 16), (K, K, 15), (K, 20, 0)])])
    four = unary_union([Polygon([(25, H), (37, H), (12, 26), (0, 26)]), box(0, 16, 47, 26.5), box(29, 0, 39.5, 46)])
    seven = unary_union([box(0, H - W, 45, H), Polygon([(32, H - W - 1), (33, H), (45, H), (45, H - W), (21, 0), (9.5, 0)])])
    return {"R": (R, 47), "K": (Kk, 48), "X": (X, 47), "V": (V, 48), "H": (Hh, 46.5), "L": (L, 42), "T": (Tt, 46),
            "0": (ring, 45), "2": (two.intersection(clip), 44), "3": (three, 45), "4": (four, 47), "7": (seven, 45)}


def path_ring():
    """Stadium-shaped zero."""
    return box(18, 18, 27, H - 18).buffer(18, 24).difference(box(18, 18, 27, H - 18).buffer(18 - W, 24))


def plate(text=PLATE_TEXT, gap=9.0, space=20.0, max_width=300.0):
    """Rings per character, centred, scaled down uniformly to max_width mm."""
    G = glyphs()
    items, x = [], 0.0
    for ch in text:
        if ch == " ":
            x += space - gap
            continue
        g, w = G[ch]
        items.append((g, x))
        x += w + gap
    total = x - gap
    k = min(1.0, max_width / total) / 1000
    out = []
    for g, x0 in items:
        g = g.buffer(-.8, 12).buffer(1.6, 12).buffer(-.8, 12).simplify(.02)
        assert g.geom_type == "Polygon", "plate glyph must be one piece"
        out.append([[(round((px + x0 - total / 2) * k, 6), round((py - H / 2) * k, 6)) for px, py in r.coords[:-1]]
                    for r in [g.exterior, *g.interiors]])
    return out


def rings(geom, cx, cy, minarea=150):
    out = []
    for p in (geom.geoms if isinstance(geom, MultiPolygon) else [geom]):
        if p.area < minarea:
            continue
        p = p.simplify(0.35)
        q = [[(round((x - cx) / UPM, 5), round((cy - y) / UPM, 5)) for x, y in r.coords[:-1]]
             for r in [p.exterior, *p.interiors] if Polygon(r).area >= minarea]
        out.append(q)
    return out


if __name__ == "__main__":
    # origin of SIDE is design point u=1800 v=390, i.e. direct_side px (2000, 1425)
    S, B = rings(side, 1800, 390), rings(badge, 2000, 315)
    with open(sys.argv[1], "w") as f:
        f.write('"""Generated by details_gfx_author.py: polygons [outer, hole, ...] in metres, u reading direction, v up."""\n')
        f.write(f"SIDE = {S!r}\nBADGE = {B!r}\nPLATE = {plate()!r}\n")
    print(len(S), sum(len(r) for p in S for r in p), len(B), sum(len(r) for p in B for r in p))
