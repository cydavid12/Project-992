#!/usr/bin/env python3
"""Everything man-made on the sea side of Ocean Drive -> godot/beach.bin (own work, numpy only, 10 s):   python3 Runtime/beach/bake.py
Coral wall with its openings, showers, bins, rope posts and mats of the walks, volleyball, exercise bars, dune grass, lifeguard towers in own designs, umbrellas and loungers.
Where: the line of the wall runs 7 m behind the outermost palms of Lummus Park, five of the towers stand where the laser scan of 2019 (NOAA, USGS) shows a single body of 5 m on the open sand (TOWERS),
the walks lie on the axes of the streets between their double rows of palms. Everything else is placed by us. Lawn, sand, paths and trees belong to worldgen and nature.
Axes of the engine: x east, y up, z south, metres. Heights are above the ground: beach.gd adds the terrain at the anchor of each vertex."""
import gzip, json, math, os, zlib
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
CHUNK = 160.0; WOOD, CORAL, PLAIN, CLOTH, SAND, FLAG, LEAF = range(7)      # what the shader does with a surface (COLOR.a)
lin = lambda h: tuple(((int(h[i:i + 2], 16) / 255 + .055) / 1.055) ** 2.4 if int(h[i:i + 2], 16) > 10 else int(h[i:i + 2], 16) / 255 / 12.92 for i in (0, 2, 4))
V = lambda *a: np.array(a, float)


class Part:
    """Triangles of one object in its own frame. fine: too thin to be drawn from afar (level 1)."""
    def __init__(s): s.t = []
    def tri(s, p, n, uv, col, kind, fine=False):
        p = np.asarray(p, float).reshape(-1, 3, 3); k = len(p); col = np.broadcast_to(np.asarray(col, float), (k, 3, 3)) if np.ndim(col) < 3 else col
        s.t.append((p, np.broadcast_to(np.asarray(n, float).reshape((-1, 1, 3) if np.ndim(n) < 3 else (-1, 3, 3)), (k, 3, 3)), np.asarray(uv, float).reshape(-1, 3, 2), col, np.full(k, kind), np.full(k, fine)))
    def quad(s, a, b, c, d, col, kind, fine=False, n=None, uv=None):
        """a b c d counter-clockwise seen from outside."""
        a, b, c, d = (np.asarray(q, float) for q in (a, b, c, d)); m = np.cross(b - a, c - a) if n is None else np.asarray(n, float); m = m / max(np.linalg.norm(m), 1e-9)
        if uv is None: w, h = np.linalg.norm(b - a), np.linalg.norm(d - a); uv = ((0, 0), (w, 0), (w, h), (0, h))
        s.tri([[a, b, c], [a, c, d]], m, [[uv[0], uv[1], uv[2]], [uv[0], uv[2], uv[3]]], col, kind, fine)
    def box(s, at, size, col, kind=PLAIN, fine=False, turn=0., tilt=0., roll=0., skip="", taper=(1, 1)):
        """Middle of the underside at `at`; tilt turns about x, roll about z, then turn about y. taper: top against bottom (x, z)."""
        w, h, d = np.asarray(size, float) / (2, 1, 2); q = np.array([[x * w * (taper[0] if y else 1), y * h, z * d * (taper[1] if y else 1)] for y in (0, 1) for x, z in ((-1, -1), (1, -1), (1, 1), (-1, 1))]); q = q @ rot(turn, tilt, roll).T + at
        for f, (i, j, k, l) in dict(d=(0, 1, 2, 3), u=(7, 6, 5, 4), n=(1, 0, 4, 5), s=(3, 2, 6, 7), e=(2, 1, 5, 6), w=(0, 3, 7, 4)).items():
            if f not in skip: s.quad(q[i], q[j], q[k], q[l], col, kind, fine)
    def bar(s, a, b, r, col, kind=PLAIN, n=5, fine=False, r2=None, cap=False):
        a, b = V(*a), V(*b); u = b - a; L = np.linalg.norm(u); u /= L; e = np.cross(u, (0, 1, 0) if abs(u[1]) < .9 else (1, 0, 0)); e /= np.linalg.norm(e); f = np.cross(u, e); r2 = r if r2 is None else r2
        w = [math.cos(2 * math.pi * i / n) * e + math.sin(2 * math.pi * i / n) * f for i in range(n + 1)]; g = 2 * math.pi * r / n
        for i in range(n):
            p, q = w[i], w[i + 1]; A, B, C, D = a + p * r, b + p * r2, b + q * r2, a + q * r; ua, ub = g * i, g * (i + 1)
            s.tri([[A, D, C], [A, C, B]], [[p, q, q], [p, q, p]], [[(ua, 0), (ub, 0), (ub, L)], [(ua, 0), (ub, L), (ua, L)]], col, kind, fine)
            if cap: s.tri([[b, B, C]], u, [[(0, 0), (.1, 0), (0, .1)]], col, kind, fine)
    def prism(s, ring, y0, y1, cols, kind=PLAIN, top=None, scale=1., bottom=False, fine=False, smooth=False):
        """Walls over a ground outline (x, z), anticlockwise seen from above with z to the south (that is: x to -z). cols: one, or one per side. scale: top against bottom."""
        R = np.asarray(ring, float); n = len(R); c = R.mean(0); T = c + (R - c) * scale; u = 0.
        for i in range(n):
            j = (i + 1) % n; a, b = V(R[i, 0], y0, R[i, 1]), V(R[j, 0], y0, R[j, 1]); c2, d = V(T[j, 0], y1, T[j, 1]), V(T[i, 0], y1, T[i, 1]); w = np.linalg.norm(b - a); h = np.linalg.norm(d - a)
            s.quad(a, b, c2, d, cols[i % len(cols)] if np.ndim(cols) > 1 else cols, kind, fine, uv=((u, 0), (u + w, 0), (u + w, h), (u, h))); u += w
        if top is not None: s.fan([V(x, y1, z) for x, z in T], top, kind, fine)
        if bottom: s.fan([V(x, y0, z) for x, z in R[::-1]], top if top is not None else cols, kind, fine)
    def fan(s, pts, col, kind=PLAIN, fine=False, peak=None):
        c = np.mean(pts, 0) if peak is None else np.asarray(peak, float)
        for i in range(len(pts)):
            a, b = pts[i], pts[(i + 1) % len(pts)]; n = np.cross(a - c, b - c); n /= max(np.linalg.norm(n), 1e-9); s.tri([[c, a, b]], n, [[(c[0], c[2]), (a[0], a[2]), (b[0], b[2])]], col, kind, fine)
    def add(s, o, at=(0, 0, 0), turn=0., size=1., tint=None):
        R = rot(turn).T * size
        for p, n, uv, c, k, f in o.t: s.t.append((p @ R + at, n @ (R / size), uv, c if tint is None else np.clip(c * tint, 0, .95), k, f))


def rot(turn=0., tilt=0., roll=0.):
    c, s = math.cos(turn), math.sin(turn); a, b = math.cos(tilt), math.sin(tilt); e, f = math.cos(roll), math.sin(roll)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]]) @ np.array([[1, 0, 0], [0, a, -b], [0, b, a]]) @ np.array([[e, -f, 0], [f, e, 0], [0, 0, 1]])


circle = lambda r, n, at=(0, 0), start=0.: [(at[0] + r * math.cos(start + 2 * math.pi * i / n), at[1] - r * math.sin(start + 2 * math.pi * i / n)) for i in range(n)]
WHITE, CREAM, DARK, STEEL, DECK = lin("ebe8df"), lin("efe3c8"), lin("23282b"), lin("b9bcba"), lin("a08c72")
PINK, CORALC, YELLOW, TEAL, SKY, MINT, NAVY, ORANGE, LILAC, RED = map(lin, ("e79bb0", "e5705c", "f0c443", "2aa5a3", "7cc0dc", "a9dcc4", "27466f", "ee8a3a", "a78bc4", "c43a34"))


# ------------------------------------------------------------------ lifeguard towers: own designs. The front (+x) looks at the sea, the ramp comes from the land
def opening(o, x, y, z, w, h, face, frame):
    """Dark opening with a frame on a wall that looks along +x, -x (face 0, 2) or +z, -z (1, 3); a shutter folded up over it."""
    t = (0, -math.pi / 2, math.pi, math.pi / 2)[face]; q = Part(); q.box((.03, y, 0), (.05, h, w), DARK, skip="wdu")
    for k in (-1, 1): q.box((.05, y - .06, k * (w / 2 + .04)), (.09, h + .12, .08), frame, WOOD, skip="w")
    q.box((.05, y - .1, 0), (.11, .08, w + .16), frame, WOOD, skip="w"); q.box((.30, y + h + .1, 0), (.66, .05, w + .12), frame, WOOD, roll=.42); o.add(q, (x, 0, z), t)


def stand(o, rail, post, half=(2.5, 2.3), h=1.9, ramp=6.2):
    """Posts, bracing, deck, railings, ramp with rails, ladder and rescue board: what all towers share."""
    a, b = half
    for x in (-a + .25, 0, a - .25):
        for z in (-b + .25, b - .25): o.bar((x, -.5, z), (x, h, z), .10, post, WOOD, 6)
    for z in (-b + .25, b - .25):
        o.bar((-a + .3, .15, z), (-.05, h - .15, z), .045, post, WOOD, 4); o.bar((a - .3, .15, z), (.05, h - .15, z), .045, post, WOOD, 4); o.box((0, h - .26, z), (2 * a, .22, .09), post, WOOD)
    o.box((0, h, 0), (2 * a + .1, .11, 2 * b + .1), DECK, WOOD); y = h + .11; o.box((a + .06, h - .1, 0), (.05, .26, 2 * b + .16), rail, WOOD); [o.box((0, h - .1, k * (b + .06)), (2 * a + .1, .26, .05), rail, WOOD) for k in (-1, 1)]
    def fence(p, q, n, lift=0.):
        p, q = V(*p), V(*q)
        for i in range(n + 1): c = p + (q - p) * i / n; o.bar(c, c + (0, 1.05, 0), .04, rail, WOOD, 4)
        for k, r in ((1.05, .05), (.72, .028), (.40, .028)): o.bar(p + (0, k, 0), q + (0, k, 0), r, rail, WOOD, 4, fine=k < 1)
    fence((-a, y, b), (a, y, b), 4); fence((-a, y, -b), (a, y, -b), 4); fence((a, y, -b), (a, y, -.55), 2); fence((a, y, .55), (a, y, b), 2); fence((-a, y, -b), (-a, y, -1.0), 1); fence((-a, y, .75), (-a, y, b), 1)
    A, B = V(-a, h + .08, 0), V(-a - ramp, .02, 0); w = .8
    o.quad(A + (0, 0, w), A + (0, 0, -w), B + (0, 0, -w), B + (0, 0, w), DECK, WOOD); o.quad(A + (0, -.14, -w), A + (0, -.14, w), B + (0, -.14, w), B + (0, -.14, -w), DECK, WOOD)
    for k in (-w, w):
        o.quad(*((B + (0, -.16, k), A + (0, -.16, k), A + (0, .06, k), B + (0, .06, k)) if k > 0 else (A + (0, -.16, k), B + (0, -.16, k), B + (0, .06, k), A + (0, .06, k))), rail, WOOD)
        fence(A + (0, 0, k), B + (0, 0, k), 4); o.bar(A + (B - A) * .5 + (0, -1.3, k), A + (B - A) * .5 + (0, -.1, k), .07, post, WOOD, 5)
    for k in (-.28, .28): o.bar((a + .75, -.2, k), (a + .05, h + .1, k), .035, rail, WOOD, 4)
    for i in range(6): f = i / 6; o.box((a + .72 - .67 * f, .12 + f * (h - .1), 0), (.10, .035, .56), rail, WOOD, fine=True)
    return y


def flagpole(o, x, y, z, h=3.4):
    o.bar((x, y, z), (x, y + h, z), .035, WHITE, n=5)
    for i in range(6):                                                   # cloth: beach.gd gives the colour of the day, the shader the wind (uv.x = metres from the pole)
        a, b = i * .2, (i + 1) * .2; o.quad(V(x + a, y + h - .85, z), V(x + b, y + h - .85, z), V(x + b, y + h - .05, z), V(x + a, y + h - .05, z), (1, 1, 1), FLAG, uv=((a, 0), (b, 0), (b, .8), (a, .8)))


def board(o, x, y, z, turn, c):
    q = Part(); n = 9; pts = [(math.sin(math.pi * (i / n) ** .8) * .27, 3.0 * i / n) for i in range(n + 1)]; ring = [V(.05, b, a) for a, b in pts] + [V(.05, b, -a) for a, b in pts[1:-1][::-1]]; q.fan(ring[::-1], c); q.fan([p * (-1, 1, 1) for p in ring], c); o.add(q, (x, y, z), turn)


def tower(style):
    o = Part(); C = [dict(rail=WHITE, post=TEAL), dict(rail=ORANGE, post=WHITE), dict(rail=PINK, post=WHITE), dict(rail=MINT, post=CREAM), dict(rail=LILAC, post=ORANGE), dict(rail=NAVY, post=SKY), dict(rail=CORALC, post=CREAM)][style]; y = stand(o, **C); d = -.35
    if style == 0:                                                       # striped drum under a wide flat disc
        R = circle(1.55, 16, (d, 0)); o.prism(R, y, y + 2.45, [PINK, WHITE], WOOD); [opening(o, d + 1.53 * math.cos(a), y + 1.0, 1.53 * math.sin(a), 1.0, .85, f, TEAL) for a, f in ((0, 0), (math.pi / 2, 1), (-math.pi / 2, 3))]; o.box((d - 1.5, y, 0), (.12, 2.0, .85), TEAL, WOOD)
        for r, h, c in ((2.35, 2.45, TEAL), (1.5, 2.66, WHITE), (.7, 2.95, YELLOW)): o.prism(circle(r, 16, (d, 0)), y + h, y + h + (.21 if r > 1 else .5), c, top=c, bottom=r > 1)
        flagpole(o, d, y + 3.4, 0, 2.2)
    elif style == 1:                                                     # butterfly roof, band of colour, port holes
        o.prism([(d - 1.6, 1.5), (d + 1.6, 1.5), (d + 1.6, -1.5), (d - 1.6, -1.5)], y, y + .9, TEAL, WOOD); o.prism([(d - 1.6, 1.5), (d + 1.6, 1.5), (d + 1.6, -1.5), (d - 1.6, -1.5)], y + .9, y + 2.4, YELLOW, WOOD)
        opening(o, d + 1.6, y + 1.0, 0, 2.0, .9, 0, WHITE); o.box((d - 1.62, y, .2), (.1, 2.0, .85), ORANGE, WOOD)
        for k in (-1, 1):
            o.fan([V(d + .1 + .42 * math.cos(a), y + 1.55 + .42 * math.sin(a), k * 1.53) for a in np.linspace(0, 2 * math.pi, 13)[:-1] * k], DARK); o.box((d, y + 2.34, k * 1.15), (4.6, .16, 2.42), ORANGE, WOOD, tilt=-k * .24)
        for x in (-1.5, 1.5): o.box((d + x, y + 2.3, 0), (.12, .2, 3.0), WHITE, WOOD)
        flagpole(o, 2.3, y, -2.1, 4.2)
    elif style == 2:                                                     # barrel vault with rays on both gables
        o.prism([(d - 1.7, 1.45), (d + 1.7, 1.45), (d + 1.7, -1.45), (d - 1.7, -1.45)], y, y + 1.95, SKY, WOOD); n = 12; arc = [(1.75 * math.cos(math.pi * i / n), 1.35 * math.sin(math.pi * i / n)) for i in range(n + 1)]
        for i in range(n):
            (z0, h0), (z1, h1) = arc[i], arc[i + 1]; o.quad(V(d - 2.2, y + 1.95 + h0, z0), V(d + 2.3, y + 1.95 + h0, z0), V(d + 2.3, y + 1.95 + h1, z1), V(d - 2.2, y + 1.95 + h1, z1), WHITE if i % 4 < 2 else PINK, WOOD)
            for x, s in ((d + 1.72, 1), (d - 1.72, -1)): p = [V(x, y + 1.95, 0), V(x, y + 1.95 + h0 * .96, z0 * .96), V(x, y + 1.95 + h1 * .96, z1 * .96)]; p = p[::s]; o.tri([p], (s, 0, 0), [[(0, 0), (1, 0), (1, 1)]], (YELLOW, CORALC)[i % 2], WOOD)
        [opening(o, *q, 1.3, .85, f, WHITE) for q, f in (((d + 1.7, y + .95, 0), 0), ((d + .2, y + .95, 1.45), 1), ((d + .2, y + .95, -1.45), 3))]; o.box((d - 1.72, y, 0), (.1, 1.9, .85), WHITE, WOOD); flagpole(o, 2.3, y, 2.1, 4.4)
    elif style == 3:                                                     # leaning walls, three thin eyebrows, flat roof
        R = [(d - 1.45, 1.3), (d + 1.45, 1.3), (d + 1.45, -1.3), (d - 1.45, -1.3)]; o.prism(R, y, y + 2.5, MINT, WOOD, scale=1.25); [opening(o, d + 1.62, y + 1.1, 0, 1.7, .85, 0, WHITE), opening(o, d, y + 1.1, 1.46, 1.5, .85, 1, WHITE), opening(o, d, y + 1.1, -1.46, 1.5, .85, 3, WHITE)]; o.box((d - 1.62, y, 0), (.12, 2.0, .85), CORALC, WOOD)
        for k, (w, h) in enumerate(((3.95, .34), (4.25, 2.24), (4.6, 2.5))): o.box((d, y + h, 0), (w if k else 3.35, .09 if k < 2 else .2, (w if k else 3.35) - .35), WHITE if k else CORALC, WOOD)
        o.box((d - .3, y + 2.7, 0), (2.4, .28, 1.9), CORALC, WOOD); flagpole(o, d - 1.2, y + 2.7, 0, 2.6)
    elif style == 4:                                                     # six sides, two roofs like a lantern
        R = circle(1.75, 6, (d, 0), math.pi / 6); o.prism(R, y, y + 2.2, [ORANGE, CREAM, ORANGE, CREAM, ORANGE, CREAM], WOOD); opening(o, d + 1.52, y + 1.0, 0, 1.2, .8, 0, LILAC); o.box((d - 1.52, y, 0), (.1, 1.95, .8), LILAC, WOOD)
        for k in (-1, 1):
            q = Part(); opening(q, 1.52, y + 1.0, 0, 1.2, .8, 0, LILAC); o.add(q, (d, 0, 0), k * math.pi / 3)
        o.prism(circle(2.5, 6, (d, 0), math.pi / 6), y + 2.12, y + 2.72, LILAC, WOOD, scale=.45, bottom=True); o.prism(circle(1.0, 6, (d, 0), math.pi / 6), y + 2.72, y + 3.1, CREAM, WOOD); o.prism(circle(1.5, 6, (d, 0), math.pi / 6), y + 3.1, y + 3.75, LILAC, WOOD, top=LILAC, scale=.08, bottom=True); flagpole(o, d, y + 3.7, 0, 1.9)
    elif style == 5:                                                     # wave of a roof over a white box with blue bands
        for k in range(5): o.prism([(d - 1.65, 1.5), (d + 1.65, 1.5), (d + 1.65, -1.5), (d - 1.65, -1.5)], y + .48 * k, y + .48 * (k + 1), (WHITE, SKY)[k % 2], WOOD)
        [opening(o, *q, 1.5, .85, f, NAVY) for q, f in (((d + 1.65, y + 1.0, 0), 0), ((d, y + 1.0, 1.5), 1), ((d, y + 1.0, -1.5), 3))]; o.box((d - 1.67, y, 0), (.1, 2.0, .85), NAVY, WOOD); n = 14; P = [(d - 2.6 + 5.2 * i / n, y + 2.72 + .34 * math.sin(i / n * 2 * math.pi + .5) + .25 * i / n) for i in range(n + 1)]
        for (x0, y0), (x1, y1) in zip(P, P[1:]): o.quad((x0, y0 + .12, 2.0), (x1, y1 + .12, 2.0), (x1, y1 + .12, -2.0), (x0, y0 + .12, -2.0), TEAL, WOOD); o.quad((x0, y0, -2.0), (x1, y1, -2.0), (x1, y1, 2.0), (x0, y0, 2.0), WHITE, WOOD); [o.quad(*((V(x0, y0, z), V(x1, y1, z), V(x1, y1 + .12, z), V(x0, y0 + .12, z))[::1 if z > 0 else -1]), WHITE, WOOD) for z in (2.0, -2.0)]
        for x in (-1.6, 1.6):
            for z in (-1.4, 1.4): o.bar((d + x, y + 2.3, z), (d + x, y + 2.95, z), .05, WHITE, WOOD, 4)
        flagpole(o, 2.3, y, -2.1, 4.4)
    else:                                                                # stepped white-and-coral block with a tall fin
        o.prism([(d - 1.7, 1.45), (d + 1.7, 1.45), (d + 1.7, -1.45), (d - 1.7, -1.45)], y, y + 2.3, CREAM, WOOD); [opening(o, *q, 1.6, .85, f, CORALC) for q, f in (((d + 1.7, y + 1.0, 0), 0), ((d + .3, y + 1.0, 1.45), 1), ((d + .3, y + 1.0, -1.45), 3))]; o.box((d - 1.72, y, .3), (.1, 1.95, .8), TEAL, WOOD)
        for w, h, t, c in ((4.4, 2.3, .16, CORALC), (3.0, 2.46, .3, CREAM), (2.0, 2.76, .26, CORALC)): o.box((d, y + h, 0), (w, t, w * .88), c, WOOD)
        o.box((d - .9, y + 1.9, 0), (1.1, 2.5, .16), TEAL, WOOD); [o.box((d - .9, y + 3.2 + .3 * k, 0), (1.3, .08, .3), CREAM, WOOD) for k in range(3)]; flagpole(o, 2.3, y, 2.1, 4.2)
    board(o, -.6, y - 1.95, 2.5, math.pi / 2 - .1, (YELLOW, WHITE, RED, ORANGE, WHITE, YELLOW, SKY)[style]); return o


# ------------------------------------------------------------------ smaller things
def shower():
    o = Part(); o.box((0, -.25, 0), (2.4, .31, 2.4), lin("b7ab98"), SAND); o.box((0, .06, 0), (.42, .75, .42), TEAL, PLAIN); o.box((0, .81, 0), (.5, .08, .5), WHITE); o.bar((0, .8, 0), (0, 2.35, 0), .06, STEEL, n=6, cap=True)
    for k in (-1, 1): o.bar((0, 2.2, 0), (0, 2.28, k * .42), .025, STEEL, n=4); o.bar((0, 2.28, k * .42), (0, 2.16, k * .42), .07, STEEL, n=6); o.bar((.2, .5, k * .12), (.34, .46, k * .12), .03, STEEL, n=4, fine=True)
    return o


def drum(c, lid=True):
    o = Part(); o.prism(circle(.29, 10), -.05, .86, c, top=DARK); o.prism(circle(.31, 10), .5, .56, tuple(.7 * v for v in c)); return o


def pillar():
    o = Part(); o.box((0, -.3, 0), (.78, 1.28, .78), lin("b9a98b"), CORAL, skip="d", taper=(.96, .96)); o.box((0, .98, 0), (.92, .11, .92), lin("cbbfa6"), CORAL); return o


def court(net=(YELLOW, NAVY)):
    """8 by 16 m, net across x."""
    o = Part(); tape, pad = net
    for k in (-1, 1):
        z = k * 5.0; o.bar((0, -.4, z), (0, 2.5, z), .06, STEEL, n=6, cap=True); o.prism(circle(.13, 8, (0, z)), .0, 1.9, pad); o.bar((0, 2.35, z), (0, 2.40, k * 4.3), .012, DARK, n=3, fine=True)
        o.box((0, -.03, k * 4.0), (16, .045, .06), pad, CLOTH, skip="d"); o.box((k * 8.0, -.03, 0), (.06, .045, 8), pad, CLOTH, skip="d")
    o.box((0, 2.34, 0), (.02, .09, 9.0), tape, CLOTH); o.box((0, 1.42, 0), (.02, .07, 9.0), tape, CLOTH); [o.box((0, 1.45, k * 4.0), (.02, .95, .06), tape, CLOTH) for k in (-1, 1)]
    for i in range(1, 9): o.box((0, 1.45 + .1 * i, 0), (.008, .010, 9.0), DARK, CLOTH, fine=True)      # the lines across only; those up and down would flicker at this distance
    return o


def gym():
    """Exercise bars: painted steel frames of three heights on one row of posts, rings of rungs between them."""
    o = Part(); H = (2.75, 2.75, 2.3, 2.3, 1.5, 1.5); c = (lin("2f6ea8"), YELLOW)
    for i, h in enumerate(H):
        for k in (-1, 1): o.bar((i * 1.9, -.3, k * .75), (i * 1.9, h, k * .75), .05, c[0], n=6, cap=True)
        o.bar((i * 1.9, h - .06, -.75), (i * 1.9, h - .06, .75), .025, c[1], n=5)
        if i: [o.bar((i * 1.9 - 1.9, min(h, H[i - 1]) - .1, k * .75), (i * 1.9, min(h, H[i - 1]) - .1, k * .75), .028, c[1], n=5) for k in (-1, 1)]
    for i in range(7): o.bar((.27 * i, 2.6, -.75), (.27 * i, 2.6, .75), .02, c[1], n=4, fine=True)
    for z in (2.4, 3.6): o.box((3.4, .0, z), (1.5, .42, .38), lin("a8a093"), SAND); o.box((6.2, .05, z), (1.2, .5, .3), c[0], PLAIN, taper=(.9, .8))
    return o


def umbrella(c, d):
    o = Part(); n = 8; R = [V(1.12 * math.cos(2 * math.pi * i / n), 1.92, -1.12 * math.sin(2 * math.pi * i / n)) for i in range(n)]; top = V(0, 2.38, 0)
    for i in range(n):
        a, b = R[i], R[(i + 1) % n]; m = np.cross(a - top, b - top); m /= np.linalg.norm(m); q = c if i % 2 else d; e = m + (0, .5, 0); e /= np.linalg.norm(e); o.tri([[top, a, b]], e, [[(0, 0), (1, 1), (1, 0)]], q, CLOTH); o.quad(a + (0, -.14, 0), b + (0, -.14, 0), b, a, q, CLOTH, fine=True)
    o.bar((0, -.3, 0), (0, 2.42, 0), .024, WHITE, n=4); return o


def lounger(c, back=.75):
    o = Part(); o.box((-.35, .27, 0), (1.35, .09, .6), c, CLOTH); o.box((.60, .27, 0), (.75, .09, .6), c, CLOTH, roll=back)
    for x in (-.9, .25):
        for k in (-1, 1): o.box((x, -.05, k * .26), (.05, .34, .05), WHITE, fine=True)
    return o


def pile(c):
    """After hours: loungers in a stack under a cover, umbrellas laid beside it."""
    o = Part(); o.box((0, 0, 0), (2.0, .95, 1.5), c, CLOTH, taper=(.93, .86)); [o.bar((-1.0, .1 + .13 * (k // 3), .95 + .14 * (k % 3)), (1.1, .1 + .13 * (k // 3), .95 + .14 * (k % 3)), .06, WHITE, CLOTH, n=5) for k in range(6)]; return o


def oats(g):
    """Sea oats: a loose fan of blades, brown at the foot, with bowed seed heads. Each stands for a tuft of blades, 14 cm wide at the foot: single ones would flicker, the road is never nearer than 100 m."""
    o = Part(); n = 9; green, tan, seed = lin("7d8450"), lin("b7a572"), lin("c9ae74")
    for i in range(n):
        a = g.uniform(0, 2 * math.pi); r = g.uniform(0, .38); h = g.uniform(.45, .95); u = V(math.cos(a), 0, math.sin(a)); s = np.cross(u, (0, 1, 0)) * .07; p = u * r; k = g.uniform(.25, .6); q = p + u * h * k * .5 + (0, h * .62, 0); t = p + u * h * k * 1.25 + (0, h, 0)
        c = np.array(green) * (1 - (m := g.uniform(.1, .9))) + np.array(tan) * m; f = np.array(tan) * .5; e = u * .5 + (0, .85, 0); e /= np.linalg.norm(e); C = np.array([[f, f, c], [f, c, c], [c, c, c]])
        o.tri([[p - s, p + s, q + s * .8], [p - s, q + s * .8, q - s * .8], [q - s * .8, q + s * .8, t]], e, np.zeros((3, 3, 2)), C, LEAF)
        if i % 3 == 0: w = s * .9; b = t + (0, .32, 0); o.tri([[t - w, t + w, b + u * .16]], e, np.zeros((1, 3, 2)), seed, LEAF)
    return o


def vine(g):
    """Railroad vine: a flat green mat with a ragged edge."""
    o = Part(); n = 11; r = [g.uniform(.55, 1.25) for _ in range(n)]; c = np.array(lin("5f7a3c")) * g.uniform(.8, 1.15); P = [V(r[i] * math.cos(2 * math.pi * i / n), -.03, -r[i] * math.sin(2 * math.pi * i / n)) for i in range(n)]; o.fan(P, c, LEAF, peak=(0, .13, 0)); return o


# ------------------------------------------------------------------ where
PALMS = [(-1112, 3306), (-1050, 3307), (-935, 3299), (-870, 3282), (-800, 3273), (-735, 3256), (-670, 3249), (-598, 3246), (-528, 3232), (-430, 3217), (-355, 3205), (-280, 3184), (-240, 3177), (-130, 3146), (-60, 3138), (20, 3129), (90, 3113), (150, 3111), (210, 3105)]      # z, x of the outermost crowns
WALKS = [-1000, -925, -795, -657, -536, -415, -262, -129, 9, 148]         # axes of the walks from the street ends to the water
TOWERS = [(-1205, 3452, 3, False), (-994, 3438, 1, True), (-627, 3382, 0, True), (-398, 3349, 5, False), (-151, 3312, 2, True), (57, 3254, 4, True), (250, 3214, 6, True)]      # z, x, design, seen by the laser (no: place assumed from the line of the others)
COURTS = [(-206, 13), (-186, 13), (-166, 13), (-206, 25), (-186, 25), (-166, 25), (-892, 14), (-872, 14)]      # z, metres seaward of the wall
FIELDS = [(-1060, YELLOW, WHITE), (-960, lin("2c5fb0"), WHITE), (-760, CORALC, WHITE), (-700, TEAL, WHITE), (-565, YELLOW, YELLOW), (-470, lin("2c5fb0"), lin("2c5fb0")), (-330, WHITE, CORALC), (-95, TEAL, TEAL), (110, ORANGE, WHITE)]
PLAY = (-226, -146)                                                       # no dune grass between the courts


def edge(z):
    """The coral wall: a slow serpentine 7 m behind the palms."""
    a = np.array(PALMS, float); z = np.asarray(z, float); k = np.linspace(-34, 34, 15); w = np.exp(-(k / 18) ** 2); x = sum(np.interp(z + q, a[:, 0], a[:, 1]) * v for q, v in zip(k, w)) / w.sum(); return x + 7.0 + 1.3 * np.sin(z / 15.) + .7 * np.sin(z / 37. + 1)


class World:
    def __init__(s): s.g = np.random.default_rng(992); s.o = {}; s.trees = trees()
    def put(s, layer, part, x, z, turn=0., size=1., lift=0., tint=None, anchor=None):
        """One object: all its vertices stand on the ground of one point."""
        k = (math.floor(z / CHUNK), layer); q = Part(); q.add(part, (x, lift, z), turn, size, tint); s.o.setdefault(k, []).append((q, (x, z) if anchor is None else anchor))
    def free(s, x, z, r): return not len(s.trees) or np.hypot(s.trees[:, 0] - x, s.trees[:, 1] - z).min() > r


def trees():
    f = os.path.join(ROOT, "Runtime/worldgen/districts/trees_miami.json.gz"); t = json.load(gzip.open(f))["tiles"] if os.path.exists(f) else {}; return np.array([(r[0], -r[1]) for v in t.values() for r in v["trees"] if r[0] > 3000 and -1300 < -r[1] < 300])


def wall(W):
    """Pieces of 2 m, broken at the walks; each end of a piece stands on its own ground."""
    g = W.g; cut = sorted(WALKS); lo, hi = -1096.0, 214.0; runs = []; a = lo
    for c in cut: runs.append((a, c - 2.6)); a = c + 2.6
    runs.append((a, hi)); base, cap = np.array(lin("b9a98b")), np.array(lin("cbbfa6"))
    for a, b in runs:
        for level, step in (("solid0", 2.0), ("solid1", 8.0)):
            n = max(1, round((b - a) / step)); z = np.linspace(a, b, n + 1); x = edge(z); t = np.gradient(x, z); u = np.stack([np.ones_like(t), -t], 1) / np.sqrt(1 + t * t)[:, None]; rough = (g.normal(0, .012, (n + 1, 2)) if level == "solid0" else np.zeros((n + 1, 2))); h = .50 + rough[:, 0]
            for i in range(n):
                P = lambda j, side, y, w: V(x[j] + u[j, 0] * side * w, y, z[j] + u[j, 1] * side * w); o = Part(); s0, s1 = z[i] - a, z[i + 1] - a; tone = 1 + (g.normal(0, .06) if level == "solid0" else 0)
                for side in (-1, 1):
                    w = .22 + (rough[i, 1], rough[i + 1, 1])[0]; q = [P(i, side, -.35, .23), P(i + 1, side, -.35, .23), P(i + 1, side, h[i + 1], .215), P(i, side, h[i], .215)]; r = [P(i, side, h[i], .27), P(i + 1, side, h[i + 1], .27), P(i + 1, side, h[i + 1] + .08, .265), P(i, side, h[i] + .08, .265)]; uv = ((s0, -.35), (s1, -.35), (s1, .5), (s0, .5)); uc = ((s0, .5), (s1, .5), (s1, .58), (s0, .58))
                    if side > 0: q, r, uv, uc = q[::-1], r[::-1], uv[::-1], uc[::-1]
                    o.quad(*q[::-1], base * tone, CORAL, uv=uv[::-1]); o.quad(*r[::-1], cap * tone, CORAL, uv=uc[::-1])
                top = [P(i, -1, h[i] + .08, .265), P(i, 1, h[i] + .08, .265), P(i + 1, 1, h[i + 1] + .08, .265), P(i + 1, -1, h[i + 1] + .08, .265)]; o.quad(*top[::-1], cap * tone, CORAL, n=(0, 1, 0), uv=((s1, 0), (s1, .5), (s0, .5), (s0, 0)))
                k = (math.floor(z[i] / CHUNK), level); W.o.setdefault(k, []).append((o, [(x[i], z[i]), (x[i + 1], z[i + 1])]))
        for z in (a, b):
            if lo < z < hi: W.put("solid", pillar(), float(edge(z)), z)


def walks(W):
    g = W.g; blue = lin("5d7f94")
    for i, z in enumerate(WALKS):
        x = float(edge(z)); W.put("solid", shower(), x + 3.4, z + (5.0 if i % 2 else -5.0)); [W.put("solid", drum(c), x - 1.6, z + (3.6 + .8 * k) * (-1 if i % 2 else 1)) for k, c in enumerate((lin("2f6ea8"), lin("3d7a4c")))]
        for k in range(16):                                              # mat rolled out over the sand, rope posts on both sides through the dune
            o = Part(); o.box((0, -.05, 0), (3.02, .075, 1.9), np.array(blue) * g.uniform(.9, 1.1), CLOTH, skip="dew"); W.put("solid", o, x + 2.2 + 3 * k, z + .25 * math.sin(k * .5))
        for k in range(9):
            for s in (-1, 1): o = Part(); o.bar((0, -.4, 0), (g.normal(0, .02), 1.0, g.normal(0, .02)), .055, lin("8d7a5f"), WOOD, 5, cap=True); o.bar((.0, .88, 0), (3.0, .88, 0), .018, lin("d8cba8"), CLOTH, 3, fine=True); W.put("solid", o, x + 9 + 3 * k, z + s * 1.9)
        q = Part(); [q.bar((0, -.3, k * .5), (0, 2.0, k * .5), .045, lin("6d7a70"), WOOD, 5) for k in (-1, 1)]; q.box((.0, 1.0, 0), (.05, .95, 1.1), TEAL, PLAIN); q.box((-.03, 1.55, 0), (.02, .3, .95), WHITE, PLAIN); [q.box((-.03, 1.12, -.35 + .35 * j), (.02, .28, .24), (YELLOW, WHITE, RED)[j], PLAIN) for j in range(3)]; W.put("solid", q, x - 1.2, z + (3.3 if i % 2 else -3.3))
    for z in np.arange(-1080, 230, 46): W.put("solid", drum((lin("2f6ea8"), lin("3d7a4c"), lin("c9b13a"))[int(g.integers(3))]), float(edge(z)) + g.uniform(48, 95), z + g.uniform(-9, 9))


def dunes(W):
    """Grass and vines in patches on a strip 14 to 32 m behind the wall, open at the walks and at the courts; the hills themselves are the real ground."""
    g = W.g; A = [oats(g) for _ in range(6)]; M = [vine(g) for _ in range(3)]; z = -1085.0; n = 0
    while z < 225:
        z += g.uniform(.35, .85)
        if min(abs(z - w) for w in WALKS) < 4 or PLAY[0] < z < PLAY[1] or -900 < z < -864: continue
        d = 14 + 18 * g.beta(1.6, 1.6); patch = math.sin(z / 9.) + math.sin(z / 23. + d / 5) + .6 * math.sin(z / 4.1 + d)
        if patch < -.35: continue
        x = float(edge(z)) + d; s = g.uniform(.8, 1.45) * (1.1 if patch > .8 else .9); t = g.uniform(0, 6.3); n += 1; tint = np.clip(g.normal(1, .1, 3) * g.uniform(.85, 1.1), .7, 1.25)
        if g.random() < .16: W.put("grass", M[int(g.integers(3))], x, z, t, s * 1.3, tint=tint); continue
        W.put("grass", A[int(g.integers(6))], x, z, t, s, tint=tint)
    return n


def shade(W):
    """Rented umbrellas in three rows on the sand in front of the towers; out only in dry daylight."""
    g = W.g; T = np.array([(a[0], a[1]) for a in TOWERS], float); n = 0
    for z0, c, d in FIELDS:
        U, L = umbrella(c, d), [lounger(np.array(c) * k + np.array(WHITE) * (1 - k)) for k in (.85, .1)]
        for r in range(3):
            for i in range(12):
                z = z0 - 20 + i * 3.6 + g.normal(0, .15); x = float(np.interp(z, T[:, 0], T[:, 1])) - 22 + r * 4.4 + g.normal(0, .2)
                if np.hypot(T[:, 0] - z, T[:, 1] - x).min() < 13 or g.random() < .1: continue
                q = Part(); q.add(U, (0, 0, 0), g.uniform(0, .7)); [q.add(L[(i + r) % 2], (.1, 0, k * .62), g.normal(0, .05)) for k in (-1, 1)]; W.put("day", q, x, z); n += 1
        for i in range(4): W.put("late", pile(np.array(c) * .8), float(np.interp(z0 + i * 3, T[:, 0], T[:, 1])) - 18, z0 - 6 + i * 3.2, g.normal(0, .1))
    return n


def build():
    W = World(); wall(W); walks(W); n = dunes(W); u = shade(W)
    for z, x, s, _ in TOWERS: W.put("solid", tower(s), x, z, W.g.normal(0, .06) + math.atan(.16))
    for z, d in COURTS: W.put("solid", court(((YELLOW, NAVY), (WHITE, RED))[z < -800]), float(edge(z)) + d - 2, z, math.pi / 2 + .16)
    z = -232.0; x = next((x for x in np.arange(edge(z) - 14, edge(z) - 26, -.5) if all(W.free(x + q, z, 2.2) for q in (0, 3, 6, 9))), None)
    if x is not None: W.put("solid", gym(), x, z, .1)
    return W, dict(grass=n, umbrellas=u, gym=x is not None)


# ------------------------------------------------------------------ surfaces: four layers of 256 pixels to a metre and a half; red albedo factor / 2, green and blue slope, alpha roughness
def textures(N=256):
    g = np.random.default_rng(7); from numpy.fft import fft2, ifft2, fftfreq; f = np.hypot(*np.meshgrid(fftfreq(N), fftfreq(N))) * N
    def noise(a, b, p=1.): w = np.where((f >= a) & (f <= b), 1 / np.maximum(f, 1) ** p, 0); q = ifft2(fft2(g.normal(size=(N, N))) * w).real; return q / q.std()
    X, Y = np.meshgrid(np.arange(N), np.arange(N))
    def cells(n, seed=0):
        p = g.uniform(0, N, (n, 2)); d1, d2, at = np.full((N, N), 1e9), np.full((N, N), 1e9), np.zeros((N, N), int)
        for i, (a, b) in enumerate(p): dx, dy = abs(X - a), abs(Y - b); d = np.hypot(np.minimum(dx, N - dx), np.minimum(dy, N - dy)); q = d < d1; d2 = np.where(q, d1, np.minimum(d2, d)); at = np.where(q, i, at); d1 = np.where(q, d, d1)
        return d1, d2, at
    def pack(h, a, r, k): sx, sy = np.roll(h, 1, 1) - np.roll(h, -1, 1), np.roll(h, 1, 0) - np.roll(h, -1, 0); return np.stack([np.clip(a / 2, 0, 1), np.clip(.5 + sx * k, 0, 1), np.clip(.5 + sy * k, 0, 1), np.clip(np.broadcast_to(r, a.shape), 0, 1)], -1)
    out = []; d1, d2, at = cells(34); joint = np.clip((d2 - d1) / 7, 0, 1); p1, _, _ = cells(420); pit = np.clip(p1 / 4.2, 0, 1); p2, _, _ = cells(90); hole = np.clip(p2 / 5.5, 0, 1) ** .5      # coral stone: fitted lumps, shell pits
    h = joint ** .5 * 1.3 + pit * .55 + hole * .5 + noise(2, 60, .8) * .09; a = (.42 + .58 * joint) * (.62 + .38 * pit) * (.72 + .28 * hole) * (1 + .13 * g.normal(size=34)[at]) * (1 + .07 * noise(1, 8)); out.append(pack(h, a / a.mean(), .9, .35))
    b = X * 8 // N; e = np.minimum(X % (N // 8), N // 8 - 1 - X % (N // 8)); gr = np.repeat(ifft2(fft2(g.normal(size=(N, N))) * (abs(np.fft.fftfreq(N))[:, None] * N < 3)).real, 1, 1); gr /= gr.std(); j = np.clip(e / 2., 0, 1); wear = np.clip(noise(3, 40, 1.) + .5 * gr - 1.5, 0, 1)      # painted boards of 19 cm, upright, worn
    out.append(pack(j * 1.0 + gr * .05, (.35 + .65 * j) * (1 + .05 * g.normal(size=8)[b]) * (1 + .035 * gr) * (1 - .25 * wear) / .96, .55 + .3 * wear, .3))
    out.append(pack(noise(2, 90, .7) * .1, 1 + .05 * noise(1, 30), .5 + .05 * noise(1, 20), .1)); w = np.sin(X * 2 * math.pi / 4) * np.sin(Y * 2 * math.pi / 4); out.append(pack(noise(2, 60, 1.2) * .5 + w * .05, 1 + .06 * noise(1, 12) + .03 * w, .85, .2))      # plain paint; cloth and rough cement
    return (np.stack(out) * 255 + .5).astype(np.uint8)


def merge(rows, level):
    """Objects of one chunk and layer -> shared vertices, triangles, anchors."""
    P, N, U, C, A, I = [], [], [], [], [], []; anchors = []
    for part, at in rows:
        two = isinstance(at, list); base = len(anchors); anchors += at if two else [at]
        for p, n, uv, c, k, f in part.t:
            if level and f[0]: continue
            q = p.reshape(-1, 3); P.append(q); N.append(np.asarray(n).reshape(-1, 3)); U.append(uv.reshape(-1, 2)); C.append(np.c_[np.asarray(c).reshape(-1, 3), np.repeat((k + .5) / 8, 3)])
            A.append(np.full(len(q), base) if not two else base + (np.hypot(q[:, 0] - at[1][0], q[:, 2] - at[1][1]) < np.hypot(q[:, 0] - at[0][0], q[:, 2] - at[0][1])))
    if not P: return None
    M = np.concatenate([np.concatenate(P), np.concatenate(N), np.concatenate(U), np.concatenate(C), np.concatenate(A)[:, None]], 1).astype("<f4"); M[:, :3] = np.round(M[:, :3], 3); M[:, 3:6] = np.round(M[:, 3:6], 2); M[:, 6:12] = np.round(M[:, 6:12], 3); u, i = np.unique(M, axis=0, return_inverse=True); i = i.reshape(-1, 3).astype("<i4")
    i = i[:, ::-1]                                                        # the engine's front faces turn the other way
    o = i.ravel(); first = np.full(len(u), len(o)); np.minimum.at(first, o, np.arange(len(o))); order = np.argsort(first); back = np.empty(len(u), int); back[order] = np.arange(len(u))      # vertices in the order of use
    return u[order], back[i].astype("<i4"), np.array(anchors, "<f4")


LEVELS = dict(solid=(0, 1), grass=(0,), day=(1,), late=(1,))              # umbrellas and grass are never near enough for more than one


def main():
    W, info = build(); blob = bytearray(); head = []; tri = {}
    for k, name in sorted({(k, l.rstrip("01")) for k, l in W.o}):
        for lv in LEVELS[name]:
            m = merge(W.o.get((k, name), []) + W.o.get((k, f"{name}{lv}"), []), lv)
            if m is None: continue
            v, i, a = m; at = len(blob)
            for q in (v[:, 0:3], v[:, 3:6], v[:, 6:8], v[:, 8:12], v[:, 12].astype("<i4"), i, a): blob += np.ascontiguousarray(q).tobytes()
            head.append(dict(chunk=k, layer=name, level=lv, at=at, vertices=len(v), triangles=len(i), anchors=len(a))); tri[name, lv] = tri.get((name, lv), 0) + len(i)
    t = textures(); at = len(blob); blob += t.tobytes(); raw = bytes(blob); z = zlib.compress(raw, 9)
    h = json.dumps(dict(schema="p992.beach/1", place="miami", chunk=CHUNK, meshes=head, texture=dict(at=at, size=t.shape[1], layers=t.shape[0]), bytes=len(raw), towers=[dict(x=x, z=z_, design=s, measured=m) for z_, x, s, m in TOWERS], credit="Places from laser scans of NOAA and USGS 3DEP (public domain)"), separators=(",", ":")).encode()
    f = os.path.join(HERE, "godot", "beach.bin"); open(f, "wb").write(b"BCH1" + np.uint32(len(h)).tobytes() + h + z); print(info, {f"{a}{b}": n for (a, b), n in tri.items()}, len(head), "meshes", len(z) // 1024, "KB packed", len(raw) // 1024, "KB open")


if __name__ == "__main__": main()
