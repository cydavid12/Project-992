"""Shops, pavement clutter, wall attachments and theatre pieces for World/buildings.py (owner buildings2). No Blender import.

Goods use the materials "stock" (own colour), "stock_shelf" and "stock_print" (painted tiles); attribute tuv holds the colour or (u, v, tile).
"""
import math
import random

import numpy as np

from buildings_mesh import Mesh, outline
from buildings_parts import _bv, _leaves, part

# trade: (shelf tile, invented names). Tiles: tins bottles books clothes bread records tools boxes
TRADES = {
    "deli": (0, ["DELI", "MARLOW DELI", "THE GOOD PICKLE", "TWO BROTHERS DELI"]), "grocer": (0, ["GROCERY", "CORNER MARKET", "GREENLEAF PRODUCE", "FRUIT & VEG"]),
    "wine": (1, ["WINE & SPIRITS", "THE CELLAR", "VINTNER"]), "bakery": (4, ["BAKERY", "MORNING LOAF", "PATISSERIE", "BREAD & SALT"]),
    "books": (2, ["BOOKS", "KESTREL BOOKS", "QUILL AND LANTERN BOOKS", "USED & RARE"]), "florist": (0, ["FLOWERS", "WILD FERN", "THE STEM"]),
    "fashion": (3, ["ATELIER", "HALCYON", "OUTFITTERS", "VINTAGE"]), "tailor": (3, ["TAILOR", "ALTERATIONS", "BESPOKE"]),
    "shoes": (7, ["SHOE REPAIR", "COBBLER", "BOOTMAKER"]), "hardware": (6, ["HARDWARE", "KEYS & LOCKS", "PAINT & TOOLS"]),
    "records": (5, ["RECORDS", "SLOW GROOVE", "WAX & WIRE"]), "cafe": (1, ["CORNER CAFE", "COFFEE", "ESPRESSO", "THE BLUE CUP"]),
    "eat": (1, ["PIZZA", "NOODLES", "TRATTORIA", "OYSTER BAR", "SUPPER ROOM", "DUMPLINGS"]), "barber": (7, ["BARBER", "HAIR", "CLOSE SHAVE"]),
    "laundry": (7, ["LAUNDRY", "WASH & FOLD", "DRY CLEANING"]), "pharmacy": (7, ["PHARMACY", "APOTHECARY"])}
RESORT = ["cafe", "eat", "fashion", "wine", "florist", "books", "bakery"]
FRUIT = [(.55, .06, .03), (.62, .30, .03), (.20, .36, .06), (.60, .48, .05), (.30, .05, .09), (.55, .22, .04)]
CLOTH = [(.05, .06, .09), (.45, .41, .34), (.26, .04, .04), (.58, .56, .52), (.10, .13, .09), (.025, .025, .027), (.36, .24, .13), (.18, .26, .36), (.50, .26, .10)]


def paint(m, col, fn):
    """Run fn on a scratch mesh and merge it with one colour on every vertex."""
    t = Mesh()
    fn(t)
    t.attr["tuv"] = [(0, np.broadcast_to(np.asarray(col, float), (t.n, 3)))]
    m.merge(t)


def tile(m, x0, x1, y, z0, z1, n, mat="stock_print", u=(0, 1), v=(0, 1)):
    m.wall_poly([(x0, z0), (x1, z0), (x1, z1), (x0, z1)], y, mat, tuv=[(u[0], v[0], n), (u[1], v[0], n), (u[1], v[1], n), (u[0], v[1], n)])


def ball(m, x, y, z, r, mat="stock", sx=1.0, sz=1.0, n=7):
    a = np.arange(n) * 2 * math.pi / n
    v = [(x, y, z - r * sz)] + [(x + r * sx * math.cos(p) * math.cos(t), y + r * math.cos(p) * math.sin(t), z + r * sz * math.sin(p)) for p in (-.6, .15, .85) for t in a] + [(x, y, z + r * sz)]
    k = len(v) - 1
    f = [(0, 1 + (j + 1) % n, 1 + j) for j in range(n)] + [(1 + i * n + j, 1 + i * n + (j + 1) % n, 1 + (i + 1) * n + (j + 1) % n, 1 + (i + 1) * n + j) for i in range(2) for j in range(n)]
    m.add(v, f + [(1 + 2 * n + j, 1 + 2 * n + (j + 1) % n, k) for j in range(n)], mat)


def balls(m, pts, r, cols, mat="stock", sz=1.0, n=6):
    """Many small balls in one go. r and cols may be one value or one per ball; cols=None leaves the colour out."""
    pts = np.asarray(pts, float).reshape(-1, 3)
    if not len(pts):
        return
    t = Mesh()
    ball(t, 0, 0, 0, 1.0, mat, 1.0, sz, n)
    v = np.concatenate(t.v)
    k, base = len(v), m.n
    rr = np.broadcast_to(np.asarray(r, float), (len(pts),))
    vv = (v[None] * rr[:, None, None] + pts[:, None]).reshape(-1, 3)
    loops, sizes = t.f[0][1], t.f[0][2]
    m.v.append(vv)
    m.n += len(vv)
    m.f.append((mat, (loops[None] + np.arange(len(pts))[:, None] * k).ravel() + base, np.tile(sizes, len(pts))))
    if cols is not None:
        c = np.broadcast_to(np.asarray(cols, float), (len(pts), 3))
        m.attr.setdefault("tuv", []).append((base, np.repeat(c, k, 0)))


def mannequin(m, r, x, y, z, S="stock"):
    c, skin, h = r.choice(CLOTH), r.choice([(.50, .47, .43), (.06, .06, .06), (.42, .28, .19)]), r.uniform(.96, 1.04)
    dress = r.random() < .5
    P = lambda col, prof, n=12, dx=0: paint(m, col, lambda t: t.lathe([(a, b * h) for a, b in prof], S, n, (x + dx, y, z)))
    if dress:
        P(c, [(.0, .52), (.27, .5), (.17, 1.0), (.135, 1.10), (.17, 1.32), (.06, 1.46), (0, 1.47)])
        for s in (-.07, .07):
            P(skin, [(.035, .02), (.05, .3), (.055, .54)], 7, s)
    else:
        P(c, [(0, .82), (.18, .82), (.15, 1.08), (.20, 1.34), (.07, 1.47), (0, 1.48)])
        c2 = r.choice(CLOTH)
        for s in (-.085, .085):
            P(c2, [(.055, .04), (.07, .45), (.10, .86)], 8, s)
    for s in (-1, 1):
        paint(m, c, lambda t: t.tube([(x + s * .17, y, z + 1.36 * h), (x + s * .27, y - .02, z + 1.08 * h), (x + s * r.uniform(.2, .3), y - r.uniform(0, .16), z + .84 * h)], [.052, .042, .028], S, 10))
        paint(m, c, lambda t: ball(t, x + s * .165, y, z + 1.355 * h, .062, S, n=9))
    P(skin, [(.04, 1.44), (.045, 1.52), (.075, 1.58), (.085, 1.67), (.05, 1.77), (0, 1.78)], 9)
    P((.3, .3, .3), [(0, .0), (.16, 0), (.16, .015), (0, .02)], 12)


def chair(m, x, y, z, turn, S, col):
    def f(t):
        for a, b in ((-.18, -.18), (.18, -.18), (.18, .18), (-.18, .18)):
            t.beam((a, b, 0), (a, b, .45 if b < 0 else .88), .03, .03, S)
        t.box(-.21, .21, -.21, .21, .43, .47, S)
        t.box(-.2, .2, .165, .195, .62, .88, S)
    q = Mesh()
    paint(q, col, f)
    m.merge(q, (x, y, z), turn)


def table(m, x, y, z, S, col, r=.34):
    paint(m, col, lambda t: (t.lathe([(0, .70), (r, .70), (r, .735), (0, .74)], S, 14, (x, y, z)), t.lathe([(.2, 0), (.03, .04), (.03, .7)], S, 8, (x, y, z))))
    paint(m, (.55, .53, .5), lambda t: [t.cyl(x + a, y + b, z + .74, z + .80, .035, S, 7) for a, b in ((-.12, .05), (.14, -.08))])


def crate(m, r, x, y, z, S, W, tilt=.18, w=.46, d=.36, col=None):
    """Slatted box of fruit leaning towards the street."""
    q = Mesh()
    paint(q, (.30, .20, .11), lambda t: (t.box(-w / 2, w / 2, 0, d, 0, .03, W), t.box(-w / 2, w / 2, -.012, 0, 0, .13, W), t.box(-w / 2, w / 2, d, d + .012, 0, .15, W),
                                         t.box(-w / 2 - .012, -w / 2, 0, d, 0, .13, W), t.box(w / 2, w / 2 + .012, 0, d, 0, .13, W)))
    c, rad = np.array(col or r.choice(FRUIT)), r.choice((.032, .038, .048))
    nx, ny = int(w / (rad * 2.05)), int(d / (rad * 2.05))
    balls(q, [(-w / 2 + rad + i * rad * 2.05, rad + j * rad * 2.05, .11 + r.uniform(0, .025)) for i in range(nx) for j in range(ny)], rad, [c * r.uniform(.7, 1.25) for _ in range(nx * ny)], S, n=5)
    a = Mesh()
    v = np.concatenate(q.v) if q.v else np.zeros((0, 3))
    c1, s1 = math.cos(tilt), math.sin(tilt)
    q.v = [np.stack([v[:, 0], v[:, 1] * c1 - v[:, 2] * s1, v[:, 1] * s1 + v[:, 2] * c1], 1)]
    m.merge(q, (x, y, z), 0)


def display(m, trade, x0, x1, y0, y1, z0, zt, seed):
    """Window dressing between the glass (y0) and the start of the shop (y1), standing on z0."""
    r, S, w = random.Random(f"{trade}{seed}"), "stock", x1 - x0
    bed = r.choice([(.30, .24, .17), (.42, .40, .36), (.10, .09, .085), (.20, .12, .07)])
    paint(m, bed, lambda t: t.box(x0, x1, y0, y1, z0 - .04, z0, S))
    n = lambda pitch: [x0 + w * (i + .5) / max(1, round(w / pitch)) for i in range(max(1, round(w / pitch)))]
    d = y1 - y0
    sh = TRADES[trade][0]

    def shelf(z1, y=y1 - .04, k=sh):
        u0 = r.random() * .3
        tile(m, x0, x1, y, z0, z1, k, "stock_shelf", (u0, u0 + min(.7, w / 2.4)), (0, min(1, (z1 - z0) / 2.4)))
    if trade in ("deli", "grocer"):
        for x in n(.5):
            crate(m, r, x, y0 + .06, z0 + .02, S, S)
            crate(m, r, x, y0 + .42, z0 + .20, S, S)
        paint(m, bed, lambda t: t.box(x0, x1, y0 + .42, y0 + .82, z0, z0 + .18, S))
        if trade == "deli":                                               # hanging hams and strings of peppers
            for x in n(.42):
                if r.random() < .6:
                    c = r.choice([(.30, .09, .05), (.40, .17, .08), (.34, .03, .02)])
                    L = r.uniform(.25, .5)
                    paint(m, c, lambda t: (t.lathe([(0, zt - .15 - L), (.06, zt - .1 - L), (.07, zt - .25), (.02, zt - .12), (.004, zt)], S, 8, (x, y0 + r.uniform(.2, .5), 0))))
    elif trade == "wine":
        for k, (yy, zz) in enumerate(((y0 + .15, 0), (y0 + .38, .14), (y0 + .6, .28))):
            paint(m, bed, lambda t: t.box(x0, x1, yy - .1, yy + .13, z0, z0 + zz + .01, S))
            for x in n(.13):
                if r.random() < .8:
                    c = np.array(r.choice([(.04, .09, .04), (.10, .03, .015), (.32, .26, .10), (.03, .03, .03)]))
                    paint(m, c, lambda t: t.lathe([(0, 0), (.038, 0), (.038, .19), (.014, .25), (.014, .31), (0, .31)], S, 8, (x, yy, z0 + zz + .01)))
                    paint(m, r.choice([(.6, .57, .48), (.45, .08, .05), (.5, .4, .12)]), lambda t: t.cyl(x, yy, z0 + zz + .06, z0 + zz + .15, .0385, S, 8, caps=False))
    elif trade == "bakery":
        for k, zz in enumerate((.02, .36, .70)):
            if k:
                paint(m, (.5, .5, .48), lambda t: t.box(x0 + .05, x1 - .05, y0 + .16, y0 + .6, z0 + zz - .015, z0 + zz, S))
            kind = r.random()
            for x in n(.24 if kind < .7 else .36):
                for yy in (y0 + .26, y0 + .47):
                    if kind < .7:
                        paint(m, np.array(r.choice([(.42, .21, .07), (.50, .29, .11), (.30, .13, .045)])) * r.uniform(.85, 1.15), lambda t: ball(t, x + r.uniform(-.02, .02), yy, z0 + zz + .05, .075, S, r.choice((1.0, 1.45)), .75, 9))
                    else:
                        c = r.choice([(.62, .56, .46), (.16, .06, .03), (.60, .24, .26), (.55, .47, .2)])
                        paint(m, c, lambda t: t.lathe([(.12, 0), (.12, .09), (.10, .105), (0, .105)], S, 16, (x, yy, z0 + zz)))
                        paint(m, (.5, .04, .04), lambda t: [ball(t, x + .07 * math.cos(q), yy + .07 * math.sin(q), z0 + zz + .115, .012, S, n=5) for q in np.arange(6)])
    elif trade == "books":
        shelf(z0 + 1.15)
        for x in n(.33):
            zz = z0
            for _ in range(r.randrange(3, 9)):
                h, a, b = r.uniform(.018, .05), r.uniform(.09, .13), r.uniform(.07, .1)
                paint(m, r.choice(CLOTH + FRUIT), lambda t: t.box(x - a, x + a, y0 + .28 - b, y0 + .28 + b, zz, zz + h, S))
                zz += h
            if r.random() < .7:
                q = r.randrange(16)
                paint(m, (.5, .48, .42), lambda t: t.box(x - .085, x + .085, y0 + .302, y0 + .325, zz, zz + .25, S))
                tile(m, x - .085, x + .085, y0 + .30, zz, zz + .25, q)
    elif trade == "florist":
        g = np.random.default_rng(seed)
        for x in n(.36):
            for yy, zz in ((y0 + .2, 0), (y0 + .55, .22)):
                rr = r.uniform(.09, .13)
                paint(m, r.choice([(.30, .32, .33), (.12, .15, .13), (.45, .43, .38)]), lambda t: t.lathe([(rr * .8, 0), (rr, .26), (0, .24)], S, 12, (x, yy, z0 + zz)))
                t = Mesh()
                _leaves(t, g, 70, rr * 1.5, .34, .24, .11, S)
                t.attr["tuv"] = [(0, np.repeat(np.array([(.035, .09, .025)]) * g.uniform(.6, 1.6, (70, 1)), 4, 0))]
                m.merge(t, (x, yy, z0 + zz))
                c = np.array(r.choice([(.60, .06, .10), (.62, .50, .08), (.66, .62, .58), (.36, .10, .42), (.66, .26, .34), (.62, .20, .03)]))
                pq = [(r.uniform(0, 6.28), rr * 1.7 * math.sqrt(r.random())) for _ in range(16)]
                balls(m, [(x + q * math.cos(a), yy + q * math.sin(a), z0 + zz + .56 + r.uniform(-.08, .1)) for a, q in pq], [r.uniform(.022, .04) for _ in pq], [c * r.uniform(.75, 1.2) for _ in pq], S, .7, 5)
    elif trade in ("fashion", "tailor"):
        for x in n(.95):
            mannequin(m, r, x + r.uniform(-.1, .1), y0 + r.uniform(.3, .5), z0)
        for x in n(1.3):
            b = r.uniform(.15, .4)
            paint(m, r.choice([(.50, .48, .44), (.05, .05, .05)]), lambda t: t.box(x + .3, x + .62, y0 + .3, y0 + .6, z0, z0 + b, S))
            c = r.choice(CLOTH)
            paint(m, c, lambda t: (t.hexa([(x + .33, y0 + .4, z0 + b), (x + .59, y0 + .4, z0 + b), (x + .59, y0 + .52, z0 + b), (x + .33, y0 + .52, z0 + b), (x + .37, y0 + .43, z0 + b + .18), (x + .55, y0 + .43, z0 + b + .18), (x + .55, y0 + .49, z0 + b + .18), (x + .37, y0 + .49, z0 + b + .18)], S),
                                   t.tube([(x + .40, y0 + .46, z0 + b + .18), (x + .46, y0 + .46, z0 + b + .31), (x + .52, y0 + .46, z0 + b + .18)], .008, S, 5)))
    elif trade == "shoes":
        for k in range(3):
            paint(m, bed, lambda t: t.box(x0, x1, y0 + .1 + k * .25, y1, z0, z0 + .16 * (k + 1), S))
            for x in n(.3):
                c, yy, zz = r.choice([(.10, .045, .02), (.02, .02, .02), (.28, .15, .07), (.25, .03, .03)]), y0 + .12 + k * .25, z0 + .16 * (k + 1)
                for s in (-.055, .055):
                    paint(m, c, lambda t: (t.hexa([(x + s - .04, yy, zz), (x + s + .04, yy, zz), (x + s + .035, yy + .22, zz), (x + s - .035, yy + .22, zz), (x + s - .03, yy + .03, zz + .045), (x + s + .03, yy + .03, zz + .045), (x + s + .03, yy + .21, zz + .10), (x + s - .03, yy + .21, zz + .10)], S)))
    elif trade == "hardware":
        shelf(z0 + 1.5)
        for x in n(.62):
            c = r.choice(FRUIT + CLOTH)
            for k in range(3):
                for i in range(3 - k):
                    paint(m, (.42, .42, .42) if (i + k) % 2 else c, lambda t: t.cyl(x - .2 + i * .19 + k * .095, y0 + .25, z0 + k * .19, z0 + .18 + k * .19, .085, S, 12))
        for x in n(1.1):
            paint(m, (.40, .27, .13), lambda t: t.tube([(x + .3, y0 + .5, z0), (x + .36, y0 + .62, z0 + 1.35)], .012, S, 6))
            paint(m, (.45, .33, .10), lambda t: t.box(x + .17, x + .43, y0 + .45, y0 + .54, z0, z0 + .13, S))
    elif trade == "records":
        for k, zz in enumerate((.05, .42, .79)):
            for x in n(.36):
                if r.random() < .9:
                    tile(m, x - .155, x + .155, y0 + .2 + k * .16, z0 + zz, z0 + zz + .31, r.randrange(16))
            paint(m, (.12, .07, .04), lambda t: t.box(x0, x1, y0 + .19 + k * .16, y0 + .25 + k * .16, z0 + zz - .05, z0 + zz, S))
    elif trade in ("cafe", "eat"):
        wood = r.choice([(.20, .105, .05), (.10, .055, .03), (.46, .43, .38)])
        for x in n(1.25):
            table(m, x, y0 + .42, z0 - .3, S, wood)
            chair(m, x - .52, y0 + .44, z0 - .3, math.pi / 2, S, wood)
            chair(m, x + .52, y0 + .44, z0 - .3, -math.pi / 2, S, wood)
            paint(m, r.choice([(.03, .03, .03), (.35, .20, .05), (.10, .16, .12)]), lambda t: t.lathe([(.17, zt - .62), (.05, zt - .47), (.008, zt - .45), (.008, zt)], S, 12, (x, y0 + .42, 0)))
            m.lathe([(0, zt - .66), (.05, zt - .63), (.045, zt - .57), (0, zt - .55)], "lamp_warm", 8, (x, y0 + .42, 0))
        if trade == "eat":                                                # half curtain on a brass rail
            c = np.array(r.choice([(.30, .03, .03), (.56, .52, .44), (.05, .12, .08)]))
            k = max(4, int(w / .06))
            v = [(x0 + w * i / k, y0 + .05 + .018 * (-1) ** i, z) for z in (z0 + .02, z0 + .62) for i in range(k + 1)]
            m.add(v, [(i, i + 1, k + 2 + i, k + 1 + i) for i in range(k)], S, tuv=np.array([c * (1.0 if i % 2 else .6) for i in range(2 * k + 2)]))
            paint(m, (.45, .30, .10), lambda t: t.tube([(x0, y0 + .05, z0 + .64), (x1, y0 + .05, z0 + .64)], .01, S, 6))
    elif trade == "barber":
        for x in n(1.25):
            c = r.choice([(.24, .025, .02), (.03, .03, .03), (.05, .12, .10)])
            paint(m, c, lambda t: (t.box(x - .28, x + .28, y0 + .25, y0 + .75, z0 + .12, z0 + .27, S, .03), t.box(x - .26, x + .26, y0 + .7, y0 + .82, z0 + .25, z0 + .95, S, .03), t.box(x - .12, x + .12, y0 + .73, y0 + .8, z0 + .98, z0 + 1.2, S, .03)))
            paint(m, (.5, .5, .5), lambda t: t.lathe([(.26, -.3), (.05, -.24), (.05, .12)], S, 12, (x, y0 + .5, z0)))
    elif trade == "laundry":
        for x in n(.68):
            for zz in (z0 - .3, z0 + .6):
                paint(m, (.52, .53, .54), lambda t: t.box(x - .32, x + .32, y1 - .25, y1, zz, zz + .86, S, .01))
                a = np.linspace(0, 2 * math.pi, 19)[:-1]
                m.wall_poly([(x + .21 * math.cos(q), zz + .42 + .21 * math.sin(q)) for q in a], y1 - .262, S, tuv=[(.34, .35, .36)] * 18)
                m.wall_poly([(x + .16 * math.cos(q), zz + .42 + .16 * math.sin(q)) for q in a], y1 - .266, S, tuv=[(.03, .04, .05)] * 18)
    else:                                                                 # pharmacy: tidy pyramids of cartons and a card
        shelf(z0 + 1.0)
        for x in n(.5):
            c = r.choice([(.56, .56, .54), (.22, .42, .48), (.52, .20, .20), (.2, .4, .28)])
            for k in range(4):
                for i in range(4 - k):
                    paint(m, np.array(c) * r.uniform(.85, 1.1), lambda t: t.box(x - .2 + i * .1 + k * .05, x - .11 + i * .1 + k * .05, y0 + .2, y0 + .3, z0 + k * .13, z0 + k * .13 + .125, S))
    for _ in range(r.randrange(0, 3)):                                    # bills taped inside the glass
        s = r.choice((.2, .3, .42))
        x = r.uniform(x0 + s, x1 - s) if x1 - x0 > 2.2 * s else (x0 + x1) / 2
        zz = r.choice((z0 + .04, z0 + .5, zt - 1.45 * s - .05))
        tile(m, x - s / 2, x + s / 2, y0 + .012, zz, zz + s * 1.4, r.randrange(16))


# ---------------------------------------------------------------- pavement
def bag(m, r, x, y, z, s, col=(.018, .018, .02)):
    paint(m, col, lambda t: (t.lathe([(0, 0), (.26 * s, .02), (.33 * s, .17 * s), (.27 * s, .36 * s), (.09 * s, .47 * s), (.05 * s, .50 * s), (.10 * s, .57 * s), (0, .56 * s)], "goods", 9, (x, y, z))))


@part
def pavement(m, lod, kind="bags", seed=0, w=2.0):
    """Things people leave or stand by the wall; nothing reaches past 1.3 m. Origin on the wall line at ground level."""
    r, G = random.Random(f"{kind}{seed}"), "goods"
    if lod > 1:
        return
    if kind == "bags":
        for i in range(r.randrange(3, 8)):
            bag(m, r, r.uniform(-w / 2, w / 2), -r.uniform(.3, .75), 0 if i < 5 else .3, r.uniform(.7, 1.15), r.choice([(.018, .018, .02)] * 4 + [(.10, .13, .16), (.42, .42, .42)]))
        for _ in range(r.randrange(1, 4)):
            x, a, h = r.uniform(-w / 2, w / 2), r.uniform(.2, .32), r.uniform(.15, .4)
            paint(m, np.array((.32, .21, .12)) * r.uniform(.8, 1.1), lambda t: t.box(x - a, x + a, -.95, -.6, 0, h, G, .004))
    elif kind == "bins":
        for i in range(max(1, int(w / .7))):
            x, c = -w / 2 + .35 + i * .68, r.choice([(.03, .06, .04), (.05, .055, .06), (.04, .07, .14), (.18, .17, .16)])
            paint(m, c, lambda t: (t.hexa([(x - .23, -.75, .08), (x + .23, -.75, .08), (x + .23, -.25, .08), (x - .23, -.25, .08), (x - .29, -.83, .98), (x + .29, -.83, .98), (x + .29, -.18, .98), (x - .29, -.18, .98)], G),
                                   t.hexa([(x - .31, -.86, .98), (x + .31, -.86, .98), (x + .31, -.16, .98), (x - .31, -.16, .98), (x - .27, -.80, 1.03), (x + .27, -.80, 1.03), (x + .27, -.2, 1.09), (x - .27, -.2, 1.09)], G)))
            m.tube([(x - .27, -.2, .1), (x + .27, -.2, .1)], .1, "metal_dark", 10)
    elif kind == "crates":                                                # grocer's stands under the window
        for i in range(max(1, int(w / .52))):
            x = -w / 2 + .26 + i * .52
            paint(m, (.28, .19, .11), lambda t: (t.box(x - .24, x + .24, -.9, -.12, 0, .32, G, .006), t.box(x - .24, x + .24, -.5, -.12, .32, .52, G, .006)))
            crate(m, r, x, -.92, .34, G, G, .2)
            crate(m, r, x, -.52, .56, G, G, .2)
            tile(m, x - .07, x + .07, -.945, .36, .46, 2, "print_out", (.1, .5), (.5, .8))
    elif kind == "flowers":
        g = np.random.default_rng(seed)
        for i in range(max(2, int(w / .36))):
            for yy, zz in ((-.85, 0), (-.45, .2)):
                x, rr = -w / 2 + .18 + i * .36 + r.uniform(-.03, .03), r.uniform(.1, .14)
                m.lathe([(rr * .8, zz), (rr, zz + .27), (0, zz + .25)], "metal_galv", 12, (x, yy, 0))
                _leaves(m, g, 60, rr * 1.5, .32, zz + .24, .11, "plant")
                c = np.array(r.choice([(.55, .05, .09), (.60, .48, .07), (.62, .58, .54), (.34, .10, .40), (.60, .19, .03)]))
                balls(m, [(x + r.uniform(-1, 1) * rr * 1.4, yy + r.uniform(-1, 1) * rr * 1.4, zz + .54 + r.uniform(-.07, .1)) for _ in range(12)], .03, c, G, .7, 5)
    elif kind == "tables":
        c = r.choice([(.05, .05, .05), (.26, .14, .07), (.05, .12, .09), (.40, .38, .34)])
        for i in range(max(1, int(w / 1.5))):
            x = -w / 2 + .75 + i * 1.5
            table(m, x, -.62, 0, G, c, .3)
            chair(m, x - .5, -.6, 0, math.pi / 2 + r.uniform(-.4, .4), G, c)
            chair(m, x + .5, -.62, 0, -math.pi / 2 + r.uniform(-.4, .4), G, c)
    elif kind == "board":                                                 # folding price board
        x, q = 0, r.choice((1, 2, 9, 5))
        for s in (-1, 1):
            m.hexa([(x - .3, -.8 + s * .24, 0), (x + .3, -.8 + s * .24, 0), (x + .3, -.8 + s * .21, 0), (x - .3, -.8 + s * .21, 0), (x - .3, -.8 + s * .03, 1.0), (x + .3, -.8 + s * .03, 1.0), (x + .3, -.8, 1.0), (x - .3, -.8, 1.0)], "timber_dark")
        m.add([(-.25, -1.038, .1), (.25, -1.038, .1), (.25, -.855, .92), (-.25, -.855, .92)], [(0, 1, 2, 3)], "print_out", tuv=[(0, 0, q), (1, 0, q), (1, 1, q), (0, 1, q)])
    elif kind == "standpipe":
        m.tube([(0, 0, .55), (0, -.22, .55)], .05, "metal_bronze", 10)
        for s in (-1, 1):
            m.tube([(0, -.2, .55), (s * .15, -.32, .5)], .045, "metal_bronze", 10)
            m.tube([(s * .15, -.32, .5), (s * .17, -.36, .49)], .062, "metal_bronze", 10)
        m.box(.5, .74, -.06, 0, .9, 1.3, "metal_painted", .008)
        m.tube([(.62, -.03, 1.3), (.62, -.03, 3.0)], .016, "metal_galv", 6)
    elif kind == "planter":
        m.box(-w / 2, w / 2, -.62, -.12, 0, .5, r.choice(("concrete", "timber_dark", "metal_dark")), .015)
        _leaves(m, np.random.default_rng(seed), int(260 * w), 1, .75, 0, .14, "plant")
        v = m.v[-1]
        a = v.reshape(-1, 4, 3)
        k = a.mean(1, keepdims=True)
        k2 = np.stack([k[..., 0] * w * .46, -.37 + k[..., 1] * .24, .45 + k[..., 2]], -1)
        m.v[-1] = (a - k + k2).reshape(-1, 3)
    elif kind == "wood":                                                  # split logs under the eaves
        nx, nz = int(w / .15), 7
        for i in range(nx):
            for j in range(nz):
                rr = r.uniform(.055, .075)
                m.tube([(-w / 2 + .08 + i * .15 + (j % 2) * .07, -.42 + r.uniform(-.03, .03), .1 + j * .13), (-w / 2 + .08 + i * .15 + (j % 2) * .07, -.03, .1 + j * .13)], rr, "cut_timber", 6)
    elif kind == "scooter":
        c = r.choice([(.35, .03, .02), (.45, .43, .37), (.10, .20, .22), (.03, .03, .03)])
        for x in (-.6, .6):
            m.lathe([(.12, -.05), (.21, -.05), (.23, 0), (.21, .05), (.12, .05)], "metal_dark", 18, (0, 0, 0))
            v = m.v[-1]
            m.v[-1] = np.stack([v[:, 0] + x, -.55 + v[:, 2], v[:, 1] + .23], 1)
        paint(m, c, lambda t: (t.box(.1, .82, -.68, -.42, .38, .74, G, .08), t.box(-.32, .2, -.66, -.44, .22, .32, G, .03), t.hexa([(-.62, -.72, .3), (-.34, -.72, .24), (-.34, -.38, .24), (-.62, -.38, .3), (-.46, -.66, .98), (-.34, -.66, .98), (-.34, -.44, .98), (-.46, -.44, .98)], G)))
        paint(m, (.02, .02, .02), lambda t: (t.box(.05, .8, -.66, -.44, .74, .83, G, .03), t.tube([(-.42, -.88, 1.02), (-.42, -.22, 1.02)], .016, G, 6)))
        m.lathe([(0, -.02), (.06, 0), (0, .03)], "metal_alu", 10, (-.52, -.55, .92))


# ---------------------------------------------------------------- wall attachments
@part
def split_ac(m, lod, seed=0):
    """Outdoor condenser on brackets with its lagged pipe and a rust run."""
    r = random.Random(seed)
    m.box(-.40, .40, -.42, -.12, 0, .56, "metal_painted", _bv(lod, .015))
    if lod == 0:
        a = np.linspace(0, 2 * math.pi, 17)[:-1]
        m.wall_poly([(-.10 + .22 * math.cos(q), .28 + .22 * math.sin(q)) for q in a], -.422, "metal_dark")
        for k in (.07, .13, .19):
            m.lathe([(k - .004, 0), (k, .006), (k + .004, 0)], "metal_painted", 14)
            v = m.v[-1]
            m.v[-1] = np.stack([v[:, 0] - .10, -.428 - v[:, 2], v[:, 1] + .28], 1)
    for x in (-.3, .3):
        m.beam((x, 0, -.02), (x, -.42, -.02), .03, .03, "metal_dark")
        m.beam((x, 0, -.26), (x, -.36, -.03), .025, .025, "metal_dark")
    L = r.uniform(.6, 1.6)
    m.tube([(.41, -.2, .12), (.50, -.12, .10), (.52, -.03, .3), (.52, -.03, L)], .022, "metal_painted", 6)
    m.tube([(.30, -.2, .0), (.32, -.05, -.2), (.33, -.02, -r.uniform(.6, 1.2))], .008, "metal_painted", 4)
    stain(m, .32, -.1, .22, 1.3, "stain")
    stain(m, 0, -.25, .7, .9, "stain_rust")


def stain(m, x, z, w, L, mat="stain", y=-.004):
    m.wall_poly([(x - w / 2, z - L), (x + w / 2, z - L), (x + w / 2, z), (x - w / 2, z)], y, mat, tuv=[(0, 1, w), (w, 1, w), (w, 0, w), (0, 0, w)])


@part
def cables(m, lod, w=6.0, seed=0, n=3):
    """Sagging service cables clipped along a facade, with a junction box and a drop."""
    r = random.Random(seed)
    if lod > 1:
        return
    for i in range(n):
        z, k = r.uniform(-.06, .10) + i * .035, max(2, round(w / r.uniform(1.6, 2.6)))
        pts, sag = [], r.uniform(.02, .12)
        for a in range(k):
            for q in (0, .25, .5, .75):
                pts.append((-w / 2 + w * (a + q) / k, -.03 - .012 * i, z - sag * 4 * q * (1 - q)))
        m.tube(pts + [(w / 2, -.03 - .012 * i, z)], r.choice((.006, .009, .012)), "metal_dark", 5 if lod == 0 else 3)
    x = r.uniform(-w * .4, w * .4)
    m.box(x - .11, x + .11, -.10, 0, -.16, .12, "metal_painted", _bv(lod, .008))
    m.tube([(x, -.03, -.16), (x + .02, -.03, -r.uniform(.8, 2.4))], .008, "metal_dark", 4)


@part
def laundry(m, lod, w=2.2, seed=0):
    """Washing on two lines under a window."""
    r = random.Random(seed)
    if lod > 1:
        return
    for s in (-1, 1):
        m.beam((s * w / 2, 0, 0), (s * w / 2, -.62, .02), .025, .025, "metal_dark")
    for y in (-.32, -.56):
        m.tube([(-w / 2, y, .02), (0, y, -.03), (w / 2, y, .02)], .003, "metal_galv", 3)
        x = -w / 2 + .08
        while x < w / 2 - .2:
            a, L = r.uniform(.22, .7), r.uniform(.35, .85)
            a = min(a, w / 2 - x - .05)
            c = np.array(r.choice([(.62, .61, .58), (.60, .56, .48), (.10, .18, .32), (.42, .07, .06), (.05, .05, .06), (.52, .40, .16), (.34, .46, .52)]))
            n = max(4, int(a / .05))
            ph = r.uniform(0, 6)
            rows = 5
            v = [(x + a * i / n, y + .022 * math.sin(i * 1.7 + ph) * (j / rows) + .03 * (j / rows) ** 2 * math.sin(ph), -.01 - L * j / rows - .02 * math.sin(i * .9 + ph) * (j == rows)) for j in range(rows + 1) for i in range(n + 1)]
            m.add(v, [((j + 1) * (n + 1) + i, (j + 1) * (n + 1) + i + 1, j * (n + 1) + i + 1, j * (n + 1) + i) for j in range(rows) for i in range(n)], "goods_cloth", tuv=c)
            x += a + r.uniform(.02, .12)


@part
def meter_box(m, lod, seed=0):
    r = random.Random(seed)
    for i in range(r.randrange(1, 4)):
        x = i * .36
        m.box(x - .15, x + .15, -.13, 0, 0, .42, "metal_painted" if i % 2 else "metal_galv", _bv(lod, .008))
        m.tube([(x, -.05, 0), (x, -.05, -.6)], .014, "metal_galv", 5)
    stain(m, 0, 0, .35, .6, "stain_rust")


@part
def blade_box(m, lod, w=.8, h=.6, lit=True):
    """Projecting shop sign, seen from both directions along the street. Lettering is added by the style."""
    m.box(-.05, .05, -.12 - w, -.12, 0, h, "sign_box", _bv(lod, .01))
    m.box(-.055, .055, -.13 - w, -.11 - w, -.01, h + .01, "metal_dark")
    for z in (.02, h - .04):
        m.beam((0, 0, z), (0, -.14, z), .03, .03, "metal_dark")
    return [dict(pos=(0, -.12 - w / 2, h / 2), dir=(0, -1, 0), color=(1, .8, .55), watts=14, size=w, kind="fascia")] if lit else []


# ---------------------------------------------------------------- hotel and theatre fronts
def bulbs(m, pts, lod, r=.028):
    balls(m, pts, r, [(i, 0, 0) for i in range(len(pts))], "bulb", 1.0, 6 if lod == 0 else 4)


@part
def marquee(m, lod, w=9.0, d=3.0, h=1.15):
    """Theatre canopy: lit soffit with bulbs, white letter boards on three sides (letters by the style). Origin at the soffit on the wall."""
    a, b = w / 2, w / 2 - .9
    path = [(-a, 0), (-b, -d), (b, -d), (a, 0)]
    m.cap(path, 0, "trim_paint", up=False)
    m.cap(path, h + .3, "roof_felt")
    m.sweep(path, [(0, 0), (.10, 0), (.10, .14), (.03, .16)], "metal_bronze", closed=False, caps=False)
    m.sweep(path, [(0, .16), (0, h)], "lightbox", closed=False, caps=False)
    m.sweep(path, [(0, h), (.12, h + .02), (.12, h + .16), (0, h + .30)], "metal_bronze", closed=False, caps=False)
    if lod < 2:
        for k in range(1, 3):
            z = .16 + (h - .16) * k / 3
            m.sweep(path, [(.002, z - .008), (.014, z), (.002, z + .008)], "metal_dark", closed=False, caps=False)
        st = .30 if lod == 0 else .6
        edge = []
        for (x0, y0), (x1, y1) in zip(path, path[1:]):
            L = math.dist((x0, y0), (x1, y1))
            n = int(L / (st * .6))
            nx, ny = (y1 - y0) / L, -(x1 - x0) / L
            edge += [(x0 + (x1 - x0) * i / n + nx * .11, y0 + (y1 - y0) * i / n + ny * .11, z) for z in (.07, h + .09) for i in range(n)]
        bulbs(m, edge, lod)
        soft = [(x, y, -.02) for y in np.arange(-d + .25, -.1, st) for x in np.arange(-a + .3 + .9 * -y / d, a - .3 - .9 * -y / d, st)]
        bulbs(m, soft, lod, .035)
        for x in (-b * .7, b * .7):
            m.tube([(x, 0, h + 3.2), (x, -d * .8, h + .3)], .022, "metal_dark", 6)
    return [dict(pos=(0, -d * .55, -.06), dir=(0, 0, -1), color=(1.0, .72, .42), watts=60 * w, size=w * .8, kind="canopy"),
            dict(pos=(0, -d - .4, h * .5), dir=(0, -1, -.1), color=(1.0, .88, .70), watts=14 * w, size=w * .8, kind="sign")]


@part
def blade_sign(m, lod, h=9.0, d=1.5, t=.42):
    """Tall theatre blade at right angles to the wall. Letters by the style."""
    top = [(-.35, h), (-.6, h + .5), (-d * .6, h + 1.0), (-d - .1, h + .55), (-d - .25, h)]
    pr = [(-.35, 0), (-d - .25, 0)]
    for s in (-1, 1):
        v = [(s * t / 2, y, z) for y, z in pr + top[::-1]]
        m.add(v, [tuple(range(len(v))) if s < 0 else tuple(range(len(v)))[::-1]], "shop_paint")
        for y in (-.42, -d - .18):
            m.tube([(s * (t / 2 + .03), y, .15), (s * (t / 2 + .03), y, h - .1)], .018, "neon", 6)
    loop = pr + top[::-1]
    for (y0, z0), (y1, z1) in zip(loop, loop[1:] + loop[:1]):
        m.add([(-t / 2, y0, z0), (t / 2, y0, z0), (t / 2, y1, z1), (-t / 2, y1, z1)], [(0, 1, 2, 3)], "metal_bronze")
    for z in (.5, h * .5, h - .5):
        m.beam((0, 0, z), (0, -.4, z), .1, .1, "metal_dark")
    if lod < 2:
        st = .22 if lod == 0 else .5
        bulbs(m, [(s * .1, -d - .28, z) for s in (-1, 1) for z in np.arange(.1, h, st)] + [(s * (t / 2 + .02), -.62, z) for s in (-1, 1) for z in np.arange(.2, h - .2, st)], lod)
    return [dict(pos=(s * .6, -d * .6, h * .5), dir=(s, -.1, 0), color=(1, .66, .40), watts=70, size=2.0, kind="sign") for s in (-1, 1)]


@part
def poster_case(m, lod, n=0, w=1.0, h=1.5):
    m.box(-w / 2 - .07, w / 2 + .07, -.10, 0, -.07, h + .07, "metal_bronze", _bv(lod, .012))
    tile(m, -w / 2, w / 2, -.102, 0, h, n % 16, "print_lit")


@part
def street_awning(m, lod, w=2.6, d=3.4, z=2.75):
    """Residents' or hotel canvas canopy on brass posts, rounded over."""
    k = 9 if lod < 2 else 4
    a = np.linspace(0, math.pi, k + 1)
    pr = [(w / 2 * math.cos(q), z + w * .22 * math.sin(q)) for q in a]
    pr = [(w / 2, z - .28)] + pr + [(-w / 2, z - .28)]
    n = len(pr)
    m.add([(x, -y, zz) for y in (0, d) for x, zz in pr], [(i, i + n, i + 1 + n, i + 1) for i in range(n - 1)], "accent_canvas")
    m.add([(x, -d, zz) for x, zz in pr[1:-1]] + [(-w / 2, -d, z - .28), (w / 2, -d, z - .28)], [tuple(range(n - 1, -1, -1))], "accent_canvas")
    for x in (-w / 2 + .08, w / 2 - .08):
        m.cyl(x, -d + .12, 0, z, .032, "metal_bronze", 10)
        m.cyl(x, -d + .12, 0, .1, .07, "metal_bronze", 10)
        m.tube([(x, 0, z), (x, -d + .1, z)], .016, "metal_bronze", 6)
    for y in (-d * .3, -d * .7):
        m.cyl(0, y, z + .1, z + .13, .09, "lamp_warm", 10)
    return [dict(pos=(0, -d / 2, z - .05), dir=(0, 0, -1), color=(1.0, .7, .42), watts=40, size=1.2, kind="canopy")]


@part
def billboard(m, lod, w=9.0, h=4.5, n=0, z=2.2):
    """Roof hoarding with floodlamps; the picture is an invented print."""
    for x in np.linspace(-w / 2 + .3, w / 2 - .3, max(2, round(w / 2.4))):
        m.beam((x, .1, 0), (x, .1, z + h), .12, .12, "metal_dark")
        m.beam((x, 2.0, 0), (x, .1, z + h * .8), .08, .08, "metal_dark")
    m.box(-w / 2 - .12, w / 2 + .12, -.05, .08, z - .12, z + h + .12, "metal_dark")
    tile(m, -w / 2, w / 2, -.055, z, z + h, n % 16, "print_lit", (0, 1), (.2, .85))
    m.box(-w / 2, w / 2, -1.0, -.1, z - .35, z - .31, "metal_galv")
    for x in np.linspace(-w / 2 + .8, w / 2 - .8, max(2, round(w / 2.2))) if lod < 2 else ():
        m.tube([(x, -.1, z - .3), (x, -1.1, z - .2), (x, -1.15, z)], .02, "metal_dark", 5)
        m.box(x - .2, x + .2, -1.25, -1.05, z - .02, z + .1, "metal_dark")


# ---------------------------------------------------------------- stone gothic pieces
@part
def pinnacle(m, lod, h=4.0, w=.8, mat="trim_stone"):
    """Square shaft, gablets and a crocketed spirelet. Origin at its foot, centre."""
    s = h * .42
    m.box(-w / 2, w / 2, -w / 2, w / 2, 0, s, mat, _bv(lod, .02))
    m.box(-w * .6, w * .6, -w * .6, w * .6, s - .1, s + .06, mat, _bv(lod, .02))
    if lod < 2:
        for a in range(4):
            c, k = math.cos(a * math.pi / 2), math.sin(a * math.pi / 2)
            R = lambda x, y, z: (x * c - y * k, x * k + y * c, z)
            m.add([R(-w * .55, -w * .58, s), R(w * .55, -w * .58, s), R(0, -w * .58, s + w * 1.05), R(0, 0, s + w * 1.05)], [(0, 1, 2), (1, 3, 2), (0, 2, 3)], mat)
    r = w * .40
    v = [(x * r, y * r, s) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))] + [(0, 0, h)]
    m.add(v, [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)], mat)
    if lod < 2:
        for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            for t in np.linspace(.18, .85, 5 if lod == 0 else 3):
                ball(m, x * r * (1 - t) * 1.08, y * r * (1 - t) * 1.08, s + (h - s) * t, w * .085 * (1.2 - t * .6), mat, n=5)
        ball(m, 0, 0, h - .02, w * .13, mat, sz=1.4, n=6)


@part
def gargoyle(m, lod, L=1.1, mat="trim_stone"):
    """Plain beast-headed water spout."""
    m.hexa([(-.14, 0, -.16), (.14, 0, -.16), (.14, 0, .16), (-.14, 0, .16), (-.09, -L * .7, .0), (.09, -L * .7, .0), (.09, -L * .7, .2), (-.09, -L * .7, .2)], mat)
    if lod < 2:
        ball(m, 0, -L * .78, .13, .15, mat, n=7)
        m.hexa([(-.07, -L * .82, .04), (.07, -L * .82, .04), (.07, -L * .82, .17), (-.07, -L * .82, .17), (-.04, -L, .03), (.04, -L, .03), (.04, -L, .10), (-.04, -L, .10)], mat)
        for s in (-1, 1):
            m.add([(s * .06, -L * .72, .22), (s * .14, -L * .70, .2), (s * .13, -L * .62, .40)], [(0, 1, 2), (2, 1, 0)], mat)


@part
def rose(m, lod, r=3.0, spokes=12, mat="trim_stone"):
    """Round traceried window in a blank wall; origin at its centre."""
    n = 48 if lod < 2 else 24
    a = np.arange(n) * 2 * math.pi / n
    c = [(r * math.cos(t), r * math.sin(t)) for t in a]
    m.pane(c, -.02, (6.0, 2 * r, 8.0), (-3.0, -r))
    q = [(r * .97, -.02), (r * .97, -.20), (r * 1.05, -.30), (r * 1.18, -.30), (r * 1.24, -.18), (r * 1.24, 0)]
    m.add([(p * math.cos(t), y, p * math.sin(t)) for p, y in q for t in a], [(i * n + j, i * n + (j + 1) % n, i * n + n + (j + 1) % n, i * n + n + j)[::-1] for i in range(len(q) - 1) for j in range(n)], mat)
    if lod < 2:
        for k in range(spokes):
            t = 2 * math.pi * k / spokes
            m.beam((r * .22 * math.cos(t), -.10, r * .22 * math.sin(t)), (r * .72 * math.cos(t), -.10, r * .72 * math.sin(t)), .10, .16, mat, up=(0, 1, 0))
            o = np.array([(r * .83 + 0) * math.cos(t + math.pi / spokes), (r * .83) * math.sin(t + math.pi / spokes)])
            rr = r * .155
            pts = [(o[0] + rr * math.cos(b), -.10, o[1] + rr * math.sin(b)) for b in np.linspace(0, 2 * math.pi, 13)]
            m.tube(pts, .06, mat, 5, caps=False)
        for rr in (.22, .70):
            m.tube([(r * rr * math.cos(b), -.10, r * rr * math.sin(b)) for b in np.linspace(0, 2 * math.pi, 33)], .07, mat, 5, caps=False)
