"""Goods (instanced) and shop fittings for World/stores.py. No Blender import at the top; numpy meshes only.
Goods: origin at the middle of the base, front faces -Y. Fittings: functions returning an F, origin on the floor at the front middle."""
import math
import random

import numpy as np

from buildings_mesh import Mesh
from stores import ALU, BLACK, BRASS, C, CHROME, DARK, F, GREY, OAK, OFF, PINE, STEEL, TUBE, WALNUT, WARM, WHITE, size

GOODS, EXTRA = {}, {}


def good(fn):
    GOODS[fn.__name__] = fn
    return fn


def wrap(m, prof, mat="pack", n=14, turns=2.0):
    """Lathe with label coordinates once or twice round."""
    a = np.linspace(0, 2 * math.pi, n + 1)
    z0, z1 = prof[0][1], prof[-1][1]
    v = [(r * math.sin(t), -r * math.cos(t), z) for r, z in prof for t in a]
    uv = [((i / n * turns / 2 * 2) % 1.0001 if turns == 1 else i / n, (z - z0) / (z1 - z0), 0) for _, z in prof for i in range(n + 1)]
    f = [(i * (n + 1) + j, i * (n + 1) + j + 1, (i + 1) * (n + 1) + j + 1, (i + 1) * (n + 1) + j) for i in range(len(prof) - 1) for j in range(n)]
    m.add(v, f, mat, tuv=uv)


def card(m, x0, x1, y0, y1, z0, z1, mat="pack", side="icol", front=True):
    """Carton: printed front and top, plain sides."""
    m.box(x0, x1, y0, y1, z0, z1, side, .0015, skip=("-y",))
    m.add([(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)], [(0, 1, 2, 3)], mat, tuv=[(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)])


def ball(m, r, mat="icol", n=12, squash=1.0, dent=.10, tip=0.0):
    p = [(r * math.sin(t) * (1 + .02 * math.cos(3 * t)), r * squash * (1 - math.cos(t))) for t in np.linspace(0, math.pi, 8)]
    p[-1] = (0, p[-1][1] - r * dent + tip)
    p[0] = (0, 0)
    m.lathe(p, mat, n)


@good
def bottle(m):
    m.lathe([(0, 0), (.031, 0), (.033, .01), (.033, .055)], "gel", 14)
    wrap(m, [(.0333, .055), (.0333, .145)])
    m.lathe([(.033, .145), (.030, .165), (.014, .195), (.0135, .203)], "gel", 14)
    m.lathe([(.015, .203), (.015, .219), (0, .219)], C(240, 240, 238, rough=.35), 12)


@good
def glassbottle(m):
    m.lathe([(0, 0), (.036, 0), (.038, .008), (.038, .07)], "gel", 14)
    wrap(m, [(.0383, .07), (.0383, .15)])
    m.lathe([(.038, .15), (.037, .19), (.015, .235), (.0145, .285), (.0165, .29), (.0165, .305), (0, .305)], "gel", 14)


@good
def can(m):
    m.lathe([(0, 0), (.026, 0), (.033, .008)], ALU, 14)
    wrap(m, [(.033, .008), (.033, .112)])
    m.lathe([(.033, .112), (.027, .121), (.026, .118), (0, .118)], ALU, 14)


@good
def tin(m):
    wrap(m, [(.0375, .003), (.0375, .107)])
    m.lathe([(.0375, .107), (.0385, .110), (.036, .110), (.036, .106), (0, .106)], ALU, 16)


@good
def jar(m):
    m.lathe([(0, 0), (.036, 0), (.039, .008), (.039, .02)], "gel", 14)
    wrap(m, [(.0393, .02), (.0393, .075)])
    m.lathe([(.039, .075), (.034, .090)], "gel", 14)
    m.lathe([(.037, .088), (.037, .104), (0, .105)], C(196, 156, 60, rough=.3, metal=.8), 14)


@good
def carton(m):
    card(m, -.036, .036, -.036, .036, 0, .165)
    m.hexa([(-.036, -.036, .165), (.036, -.036, .165), (.036, .036, .165), (-.036, .036, .165), (-.036, -.003, .197), (.036, -.003, .197), (.036, .003, .197), (-.036, .003, .197)], "icol")


@good
def box(m):
    card(m, -.045, .045, -.02, .02, 0, .125)


@good
def bigbox(m):
    card(m, -.095, .095, -.035, .035, 0, .27)


@good
def tray(m):
    m.box(-.10, .10, -.075, .075, 0, .030, C(26, 24, 24, rough=.3), .004)
    m.add([(-.097, -.072, .031), (.097, -.072, .031), (.097, .072, .040), (-.097, .072, .040)], [(0, 1, 2, 3)], "pack", tuv=[(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)])


@good
def onigiri(m):
    o = [(-.040, 0), (.040, 0), (.046, .012), (.010, .072), (-.010, .072), (-.046, .012)]
    m.add([(x, -.015, z) for x, z in o] + [(x, .015, z) for x, z in o], [tuple(range(6)), tuple(range(11, 5, -1))] + [(i, i + 6, (i + 1) % 6 + 6, (i + 1) % 6) for i in range(6)], C(240, 238, 230, rough=.25))
    m.box(-.026, .026, -.017, .017, 0, .045, C(20, 26, 22, rough=.25), .002)
    m.box(-.022, .022, -.0185, -.017, .010, .040, "icol")


@good
def bag(m):
    """Pillow bag with crimped ends."""
    n, k = 9, 9
    v, uv = [], []
    for s in (-1, 1):
        for j in range(k):
            for i in range(n):
                a, b = i / (n - 1), j / (k - 1)
                puff = (max(0, math.sin(math.pi * a)) * max(0, math.sin(math.pi * min(1, max(0, (b - .06) / .88))))) ** .5 * .036
                puff *= 1 + .12 * math.sin(a * 17 + b * 9 + s)
                v.append(((a - .5) * (.165 - .012 * math.sin(math.pi * b)), s * puff, b * .225))
                uv.append((a if s < 0 else 1 - a, b, 0))
    f = [(j * n + i, j * n + i + 1, (j + 1) * n + i + 1, (j + 1) * n + i) for j in range(k - 1) for i in range(n - 1)]
    m.add(v, f + [tuple(q + n * k for q in reversed(t)) for t in f], "pack", tuv=uv)


@good
def magazine(m):
    m.box(-.105, .105, .0012, .010, 0, .28, C(236, 234, 228, rough=.4))
    m.add([(-.105, 0, 0), (.105, 0, 0), (.105, 0, .28), (-.105, 0, .28)], [(0, 1, 2, 3)], "pack", tuv=[(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)])


@good
def paper(m):
    """Folded newspaper stack, 14 cm, headline up."""
    for i in range(9):
        o = .004 * math.sin(i * 2.7)
        m.box(-.19 + o, .19 + o, -.14, .14, i * .015, i * .015 + .0145, C(214, 210, 198, rough=.8), .004)
    m.add([(-.188, -.138, .1352), (.188, -.138, .1352), (.188, .138, .1352), (-.188, .138, .1352)], [(0, 1, 2, 3)], "pack", tuv=[(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)])


@good
def bookrun(m):
    """30 cm of books, spines out."""
    r = random.Random(4)
    x = -.15
    while x < .149:
        w = min(.0375, .15 - x)
        h = .24 - r.random() * .012
        m.box(x, x + w - .001, .002, .16, 0, h, C(200, 192, 170, rough=.8))
        x += w
    m.add([(-.15, 0, 0), (.15, 0, 0), (.15, 0, .24), (-.15, 0, .24)], [(0, 1, 2, 3)], "pack", tuv=[(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)])


@good
def bookstack(m):
    r = random.Random(9)
    z = 0
    for i in range(6):
        h, w, d, o = r.uniform(.018, .042), r.uniform(.10, .13), r.uniform(.075, .10), r.uniform(-.012, .012)
        c = r.choice([(92, 34, 28), (34, 52, 42), (32, 38, 66), (120, 88, 48), (60, 46, 38), (190, 178, 150)])
        m.box(-w + o, w + o, -d, d, z, z + h, C(*c, rough=.6), .002)
        m.box(-w + o + .004, w + o + .003, -d - .001, d - .004, z + .004, z + h - .004, C(216, 206, 180, rough=.9))
        z += h


@good
def disc(m):
    """Plate standing up, painted front."""
    n = 28
    a = np.arange(n) * 2 * math.pi / n
    ring = lambda r, y: [(r * math.sin(t), y, .5 + -r * math.cos(t)) for t in a]
    v = [(0, .02, .5)] + ring(.34, .02) + ring(.5, -.015) + ring(.5, -.005)
    f = [(0, 1 + (i + 1) % n, 1 + i) for i in range(n)] + [(1 + k * n + i, 1 + k * n + (i + 1) % n, 1 + (k + 1) * n + (i + 1) % n, 1 + (k + 1) * n + i) for k in range(2) for i in range(n)]
    m.add(v, [tuple(reversed(q)) for q in f], "pack", tuv=[(.5 + x, z, 0) for x, y, z in v])


@good
def vase(m):
    wrap(m, [(.045, 0), (.075, .05), (.088, .11), (.070, .17), (.036, .21), (.036, .24), (.052, .26)], n=20)
    m.lathe([(.052, .26), (.044, .255), (.030, .2)], C(120, 110, 90), 20)


@good
def fruit(m):
    ball(m, .040, squash=.95)
    m.cyl(0, 0, .066, .076, .003, C(70, 50, 24), 5)


@good
def lemon(m):
    p = [(0, -.058), (.010, -.052), (.026, -.036), (.036, -.014), (.037, .010), (.028, .034), (.012, .050), (.008, .060), (0, .062)]
    n = Mesh()
    n.lathe(p, "icol", 12)
    for v in n.v:
        v[:] = v[:, [0, 2, 1]] + (0, 0, .036)
    n.f = [(mt, np.concatenate([q[::-1] for q in np.split(l, np.cumsum(z)[:-1])]), z) for mt, l, z in n.f]
    m.merge(n)
    m.beam((0, .05, .036), (.02, .085, .058), .028, .0012, C(46, 92, 34, rough=.45))


@good
def banana(m):
    for i in range(6):
        t = (i - 2.5) * .16
        pts = [(math.sin(t) * (.02 + .10 * s) + (i - 2.5) * .006, .05 - .17 * s, .085 - .085 * math.cos(s * 1.7 - .35) * 1.0 + .012 * (i % 2)) for s in np.linspace(0, 1, 7)]
        m.tube(pts, [.007, .015, .018, .019, .018, .013, .006], "icol", 7)
    m.cyl(0, .055, .0, .03, .014, C(110, 96, 30), 6)


@good
def greens(m):
    """Lettuce or herb head."""
    r = random.Random(2)
    for i in range(26):
        t, k = i * 2.4, .35 + i / 40
        x, y = math.cos(t), math.sin(t)
        q = [(x * .02, y * .02, .01), (x * .10 * k - y * .06, y * .10 * k + x * .06, .10 + .05 * r.random()), (x * .13 * k, y * .13 * k, .15 + .05 * r.random()), (x * .10 * k + y * .06, y * .10 * k - x * .06, .10 + .04 * r.random())]
        m.add(q, [(0, 1, 2, 3)], "leaf")


@good
def bunch(m):
    """Flower bunch in paper: 16 blooms with layered petals, leaves, cone."""
    r = random.Random(5)
    m.lathe([(.028, 0), (.035, .02), (.105, .27), (.100, .262)], C(232, 224, 204, rough=.7), 11)
    for i in range(17):
        t, k = i * 2.4, math.sqrt(i / 17) * .105
        x, y, z = k * math.cos(t), k * math.sin(t), .335 - k * .55 + r.uniform(-.012, .018)
        m.tube([(x * .4, y * .4, .18), (x, y, z)], .0025, C(60, 110, 40), 4, False)
        for ring, (n, ra, up) in enumerate(((7, .027, .004), (6, .019, .014), (4, .010, .020))):
            for j in range(n):
                a = j * 2 * math.pi / n + ring * .5 + i
                c, s = math.cos(a), math.sin(a)
                m.add([(x + c * .003, y + s * .003, z), (x + c * ra - s * ra * .5, y + s * ra + c * ra * .5, z + up), (x + c * ra * 1.15, y + s * ra * 1.15, z + up + .003), (x + c * ra + s * ra * .5, y + s * ra - c * ra * .5, z + up)], [(0, 1, 2, 3)], "icol")
    for i in range(22):
        a, k = r.uniform(0, 6.28), r.uniform(.06, .12)
        c, s, z = math.cos(a), math.sin(a), r.uniform(.24, .31)
        m.add([(c * k * .7, s * k * .7, z - .04), (c * k - s * .02, s * k + c * .02, z), (c * k * 1.3, s * k * 1.3, z + .035), (c * k + s * .02, s * k - c * .02, z)], [(0, 1, 2, 3)], C(56, 104, 44, rough=.5))


@good
def loaf(m):
    p = [(0, 0), (.055, .004), (.072, .028), (.066, .056), (.040, .076), (0, .082)]
    n = Mesh()
    n.lathe(p, "bake", 16)
    for v in n.v:
        v[:, 0] *= 1.75
    m.merge(n)
    for i in range(3):
        m.beam((-.05 + i * .045, -.03, .077), (-.03 + i * .045, .03, .077), .010, .004, C(232, 200, 146, rough=.8))


@good
def bun(m):
    m.lathe([(0, 0), (.040, .003), (.050, .020), (.040, .040), (.018, .049), (0, .051)], "bake", 14)


@good
def croissant(m):
    pts = [(math.sin(t) * .062, -.030 + .055 * math.cos(t), .024 + .004 * math.cos(3 * t)) for t in np.linspace(-1.75, 1.75, 15)]
    m.tube(pts, [.006 + .022 * math.sin(math.pi * i / 14) ** .8 * (1 if i % 2 else .82) for i in range(15)], "bake", 9)


@good
def cake(m):
    m.lathe([(0, 0), (.115, 0), (.115, .004), (.02, .004)], C(235, 230, 220, rough=.3), 28)
    m.lathe([(.10, .004), (.10, .060), (.095, .066), (0, .066)], "icol", 28)
    for i in range(10):
        a = i * math.pi / 5
        m.lathe([(.010, 0), (.012, .008), (.005, .016), (0, .020)], C(250, 244, 232, rough=.5), 8, (.078 * math.cos(a), .078 * math.sin(a), .066))
        m.lathe([(0, 0), (.008, .006), (0, .015)], C(170, 24, 30, rough=.2), 7, (.078 * math.cos(a), .078 * math.sin(a), .082))


@good
def pizza(m):
    r = random.Random(8)
    m.lathe([(0, .004), (.21, .004), (.226, .008), (.230, .020), (.218, .028), (.205, .017), (0, .015)], "bake", 36)
    m.lathe([(.206, .0175), (.1, .019), (0, .019)], C(236, 178, 84, rough=.32), 36)
    m.lathe([(.21, .0170), (.196, .0185)], C(176, 50, 24, rough=.3), 36)
    for i in range(34):
        a, k = r.uniform(0, 6.28), r.uniform(.02, .19)
        s = r.uniform(.010, .021)
        m.lathe([(s, 0), (s * .8, .003), (0, .003)], r.choice([C(162, 40, 26, rough=.3), C(250, 226, 160, rough=.35), C(206, 96, 40, rough=.3)]), 9, (k * math.cos(a), k * math.sin(a), .0185))


@good
def scoop(m):
    """Heaped gelato tub with folded waves, 33 x 18 cm."""
    n, k = 22, 12
    v = []
    for j in range(k):
        for i in range(n):
            a, b = i / (n - 1), j / (k - 1)
            e = min(1, 6 * min(a, 1 - a)) * min(1, 6 * min(b, 1 - b))
            z = .05 * e + .055 * math.sin(math.pi * b) * e + .018 * e * math.sin(a * 19 + 5 * math.sin(b * 4)) + .008 * math.sin(a * 41 + b * 23) * e
            v.append(((b - .5) * .165, (a - .5) * .33, z))
    m.add(v, [(j * n + i + 1, j * n + i, (j + 1) * n + i, (j + 1) * n + i + 1)[::-1] for j in range(k - 1) for i in range(n - 1)], "gel")
    m.box(-.088, .088, -.172, .172, -.10, .004, STEEL, .003, skip=("+z",))


@good
def shoe(m):
    """Low trainer, toe to -Y."""
    n = 15
    sec = []
    for i in range(n):
        t = i / (n - 1)
        y = -.145 + .29 * t
        w = .049 - .012 * math.sin(math.pi * min(1, t * 1.25)) ** 4 - (.02 * max(0, t - .9) * 10 if t > .9 else 0) - (.030 * (1 - t / .12) ** 2 if t < .12 else 0)
        h = .035 + .055 * min(1, max(0, (t - .12) / .42)) ** 1.2 + (.022 * max(0, (t - .72) / .28))
        sec.append((y, w, h))
    v, cols = [], 9
    for y, w, h in sec:
        for j in range(cols):
            a = math.pi * j / (cols - 1)
            v.append((w * math.cos(a) * (1 if j in (0, cols - 1) else .97), y, .026 + (h - .0) * math.sin(a) ** .72))
    m.add(v, [(i * cols + j, i * cols + j + 1, (i + 1) * cols + j + 1, (i + 1) * cols + j) for i in range(n - 1) for j in range(cols - 1)] + [tuple(range(cols - 1, -1, -1)), tuple((n - 1) * cols + j for j in range(cols))], "icol")
    for z0, z1, g, c in ((0, .012, .004, C(60, 58, 56, rough=.7)), (.012, .032, .006, C(240, 238, 232, rough=.5))):
        o = [(w + g, y) for y, w, h in sec]
        ring = o + [(-x, y) for x, y in reversed(o)]
        k = len(ring)
        m.add([(x, y, z0) for x, y in ring] + [(x, y, z1) for x, y in ring], [(i, (i + 1) % k, (i + 1) % k + k, i + k) for i in range(k)] + [tuple(range(k, 2 * k))], c)
    for i in range(5):
        y = -.052 + i * .021
        m.beam((-.021, y, .070 + i * .0068), (.021, y, .070 + i * .0068), .007, .004, C(244, 242, 236, rough=.7))


@good
def bagpack(m):
    """Handbag or satchel."""
    m.hexa([(-.15, -.05, 0), (.15, -.05, 0), (.15, .05, 0), (-.15, .05, 0), (-.13, -.03, .20), (.13, -.03, .20), (.13, .03, .20), (-.13, .03, .20)], "icol")
    m.tube([(-.08, -.02, .19), (-.07, -.02, .29), (0, -.02, .33), (.07, -.02, .29), (.08, -.02, .19)], .006, "icol", 6)
    m.box(-.02, .02, -.052, -.044, .10, .13, BRASS, .003)


@good
def plush(m):
    """Round whale-like toy: body, belly, eyes, fins, tail."""
    b = Mesh()
    b.lathe([(0, 0), (.05, .006), (.085, .040), (.092, .075), (.075, .118), (.035, .142), (0, .148)], "icol", 16)
    m.merge(b)
    m.lathe([(0, 0), (.050, .004), (.084, .038), (.0935, .062)], C(246, 242, 236, rough=.9), 16, (0, -.004, 0))
    for s in (-1, 1):
        m.lathe([(0, -.008), (.009, 0), (0, .009)], BLACK, 8, (s * .038, -.082, .080))
        m.hexa([(s * .08, -.01, .035), (s * .14, .0, .02), (s * .14, .03, .02), (s * .08, .03, .035), (s * .08, -.01, .05), (s * .14, .0, .028), (s * .14, .03, .028), (s * .08, .03, .05)], "icol")
        m.hexa([(0, .08, .05), (s * .06, .14, .09), (s * .06, .16, .09), (0, .10, .05), (0, .08, .065), (s * .06, .14, .10), (s * .06, .16, .10), (0, .10, .065)], "icol")


@good
def cup(m):
    m.lathe([(0, 0), (.028, 0), (.038, .085), (.040, .088), (.036, .086), (.027, .01)], "icol", 14)


@good
def glassware(m):
    m.lathe([(0, 0), (.028, 0), (.033, .11), (.031, .11), (.027, .07), (0, .07)], "gel", 14)


@good
def plate(m):
    m.lathe([(0, 0), (.07, 0), (.125, .014), (.125, .017), (.07, .006), (0, .006)], "icol", 28)


@good
def necklace(m):
    """Velvet bust with a chain and stones."""
    m.lathe([(0, 0), (.055, 0), (.05, .008), (.018, .03), (.030, .07), (.075, .13), (.070, .165), (.026, .195), (.022, .24), (0, .242)], C(30, 26, 40, rough=.95), 18)
    pts = [(.062 * math.sin(t), -.072 + .012 * (1 - math.cos(t)), .160 - .040 * math.cos(t)) for t in np.linspace(-1.9, 1.9, 15)]
    m.tube(pts, .0028, "imetal", 5, False)
    for i, (x, y, z) in enumerate(pts[3:12]):
        s = .0045 + .004 * (1 - abs(i - 4) / 4.5)
        m.lathe([(0, -s * 1.4), (s, 0), (s * .6, s * .5), (0, s * .5)], "gel", 6, (x, y - .004, z - s))


@good
def ringbox(m):
    m.box(-.022, .022, -.02, .02, 0, .018, C(30, 26, 40, rough=.9), .003)
    m.hexa([(-.022, .02, .018), (.022, .02, .018), (.022, .024, .018), (-.022, .024, .018), (-.022, .030, .05), (.022, .030, .05), (.022, .034, .05), (-.022, .034, .05)], C(30, 26, 40, rough=.9))
    m.tube([(.009 * math.cos(t), -.002, .026 + .009 * math.sin(t)) for t in np.linspace(0, 6.28, 13)], .0014, "imetal", 5, False)
    m.lathe([(0, 0), (.004, .004), (0, .006)], "gel", 6, (0, -.002, .034))


@good
def watch(m):
    m.lathe([(0, 0), (.022, 0), (.024, .004), (.024, .010), (.021, .012)], "imetal", 20, (0, 0, .012))
    m.lathe([(.021, .0225), (0, .0225)][::-1], "icol", 20)
    for s in (-1, 1):
        m.hexa([(-.010, s * .020, .010), (.010, s * .020, .010), (.008, s * .070, .002), (-.008, s * .070, .002), (-.010, s * .020, .015), (.010, s * .020, .015), (.008, s * .070, .005), (-.008, s * .070, .005)], C(50, 34, 26, rough=.6))


@good
def guitar(m):
    """Standing acoustic guitar, 1 m."""
    o = [(0, .0), (.12, .015), (.185, .10), (.16, .22), (.115, .29), (.135, .38), (.12, .45), (.04, .48)]
    o += [(-x, z) for x, z in reversed(o[1:])]
    n = len(o)
    m.add([(x, -.05, z) for x, z in o] + [(x, .05, z) for x, z in o], [tuple(range(n)), tuple(range(2 * n - 1, n - 1, -1))] + [(i, i + n, (i + 1) % n + n, (i + 1) % n) for i in range(n)], "icol")
    m.add([(.048 * math.cos(t), -.0515, .31 + .048 * math.sin(t)) for t in np.linspace(0, 6.28, 17)[:-1]], [tuple(range(16))], BLACK)
    m.box(-.026, .026, -.066, -.044, .36, .86, C(60, 38, 26, rough=.4), .004)
    m.box(-.035, .035, -.060, -.044, .86, 1.0, WALNUT, .004)
    m.box(-.05, .05, -.062, -.05, .14, .16, WALNUT, .002)


@good
def ski(m):
    """Pair of skis standing upright, 1.7 m, printed top sheet."""
    for s in (-1, 1):
        prof = [(-.0, 0.0), (0, .1), (0, 1.52), (-.02, 1.62), (-.07, 1.70)]
        w = [.045, .052, .055, .050, .015]
        v = [(s * .056 + q * b, y, z) for (y, z), b in zip(prof, w) for q in (-1, 1)]
        v += [(x, y + .012, z) for x, y, z in v]
        f = [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(4)] + [(2 * i + 10, 2 * i + 12, 2 * i + 13, 2 * i + 11) for i in range(4)]
        f += [(2 * i, 2 * i + 2, 2 * i + 12, 2 * i + 10) for i in range(4)] + [(2 * i + 1, 2 * i + 11, 2 * i + 13, 2 * i + 3) for i in range(4)]
        m.add(v, f, "icol")
        m.box(s * .056 - .03, s * .056 + .03, -.045, 0, .62, .72, BLACK, .008)
        m.box(s * .056 - .03, s * .056 + .03, -.050, 0, .88, 1.0, BLACK, .008)
        m.box(s * .056 - .018, s * .056 + .018, -.002, 0, 1.12, 1.42, C(244, 244, 240, rough=.3))


@good
def skiboot(m):
    m.box(-.05, .05, -.15, .13, 0, .04, BLACK, .008)
    m.hexa([(-.05, -.14, .04), (.05, -.14, .04), (.055, .12, .04), (-.055, .12, .04), (-.038, -.12, .10), (.038, -.12, .10), (.055, .10, .16), (-.055, .10, .16)], "icol")
    m.hexa([(-.055, -.03, .12), (.055, -.03, .12), (.055, .12, .12), (-.055, .12, .12), (-.058, -.07, .33), (.058, -.07, .33), (.058, .10, .36), (-.058, .10, .36)], "icol")
    for z in (.10, .17, .24, .30):
        m.box(-.062, .062, -.075 + (z - .1) * -.02 - .02, -.05, z, z + .014, ALU, .003)


@good
def surfboard(m):
    """Standing board, 2 m."""
    n = 17
    v = []
    for i in range(n):
        t = i / (n - 1)
        w = .27 * max(.02, math.sin(math.pi * t ** .82)) ** .62
        y = -.10 * (t - .4) ** 2
        for q in (-1, -.6, 0, .6, 1):
            v.append((w * q, y - .028 * (1 - q * q), 2.0 * t))
        v += [(w * .6, y + .025, 2.0 * t), (0, y + .032, 2.0 * t), (-w * .6, y + .025, 2.0 * t)]
    m.add(v, [(i * 8 + j, i * 8 + (j + 1) % 8, (i + 1) * 8 + (j + 1) % 8, (i + 1) * 8 + j) for i in range(n - 1) for j in range(8)], "icol")
    m.box(-.012, .012, -.036, .034, .02, 1.98, C(210, 190, 150, rough=.4))


@good
def shirt(m):
    """Garment on a hanger, seen edge-on or from the front; hook at z = 0."""
    o = [(0, -.05), (.10, -.075), (.21, -.12), (.25, -.30), (.185, -.32), (.17, -.22), (.18, -.72)]
    o = [(-x, z) for x, z in o[1:]] + [(x, z) for x, z in reversed(o)]
    n = len(o)
    v = [(x, -.018 - .010 * math.cos(x * 40), z) for x, z in o] + [(x, .018 + .010 * math.cos(x * 37), z) for x, z in o]
    f = [(i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n)]
    m.add(v, f + [tuple(range(n)), tuple(range(2 * n - 1, n - 1, -1))], "icol")
    m.tube([(0, 0, -.06), (0, 0, -.01), (.012, 0, .006), (0, 0, .015), (-.010, 0, .004)], .0022, STEEL, 5, False)


@good
def camera(m):
    m.box(-.065, .065, -.025, .025, 0, .08, "icol", .008)
    m.box(-.022, .022, -.02, .02, .08, .10, "icol", .005)
    m.cyl(0, 0, 0, .06, .032, BLACK, 16)
    m.box(-.065, .065, -.0265, -.0245, .055, .075, ALU, .001)


@good
def phone(m):
    m.box(-.037, .037, -.005, .004, .0, .155, BLACK, .004)
    m.add([(-.034, -.0054, .004), (.034, -.0054, .004), (.034, -.0054, .151), (-.034, -.0054, .151)], [(0, 1, 2, 3)], "icol")


@good
def bowl(m):
    m.lathe([(0, 0), (.035, 0), (.037, .010), (.095, .070), (.098, .075), (.090, .070), (.080, .058)], "icol", 22)
    m.lathe([(.083, .060), (0, .062)][::-1], C(150, 84, 34, rough=.12), 22)
    m.lathe([(.022, .063), (.022, .067), (0, .068)], C(250, 244, 226, rough=.3), 12, (.035, .01, 0))
    m.box(-.05, 0, -.045, .0, .061, .066, C(196, 132, 104, rough=.4), .002)
    for i in range(7):
        m.cyl(-.03 + i * .008, .04 + .006 * (i % 2), .061, .066, .005, C(80, 140, 50), 6)


@good
def suitcase(m):
    m.box(-.19, .19, -.11, .11, .05, .60, "icol", .03)
    for i in range(6):
        m.box(-.15 + i * .056, -.13 + i * .056, -.114, -.108, .10, .55, "icol", .002)
    for s in (-1, 1):
        m.cyl(s * .15, -.07, 0, .05, .02, BLACK, 8)
        m.tube([(s * .07, .09, .58), (s * .07, .09, .95)], .006, ALU, 6)
    m.box(-.08, .08, .075, .105, .94, .97, BLACK, .006)


@good
def crate(m):
    """Slatted wooden fruit crate 50 x 34 x 16."""
    w = C(196, 158, 104, rough=.75, k="wood")
    for s in (-1, 1):
        for z in (.01, .06, .11):
            m.box(-.25, .25, s * .165 - .005, s * .165 + .005, z, z + .040, w)
            m.box(s * .245 - .005, s * .245 + .005, -.165, .165, z, z + .040, w)
        for q in (-1, 1):
            m.box(s * .235 - .012, s * .235 + .012, q * .15 - .012, q * .15 + .012, 0, .165, w)
    m.box(-.24, .24, -.16, .16, .008, .014, w)


@good
def bucket(m):
    m.lathe([(0, 0), (.095, 0), (.13, .29), (.136, .30), (.128, .298), (.12, .22), (0, .22)], "icol", 18)


@good
def vinyl(m):
    m.box(-.155, .155, .001, .006, 0, .31, C(230, 226, 216, rough=.6))
    m.add([(-.155, 0, 0), (.155, 0, 0), (.155, 0, .31), (-.155, 0, .31)], [(0, 1, 2, 3)], "pack", tuv=[(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)])


# ---------------------------------------------------------------- shelf filling
FRUITC = {"apple": (.42, .03, .025), "orange": (.70, .22, .02), "tomato": (.50, .035, .02), "lime": (.18, .32, .04), "lemon": (.80, .56, .03), "peach": (.72, .32, .16), "plum": (.12, .02, .06), "avocado": (.035, .055, .015), "grapefruit": (.76, .36, .10), "mango": (.70, .30, .05)}
DRINKC = [(.50, .24, .03), (.12, .22, .05), (.60, .52, .40), (.04, .015, .01), (.72, .74, .74), (.55, .06, .04), (.62, .40, .05)]


def _pal(r):
    return tuple(c ** 1.6 for c in (r.uniform(.2, .95), r.uniform(.2, .95), r.uniform(.2, .95)))


KINDS = {   # proto, tiles, facing pitch, depth pitch, height, how many facings of one article
    "drink": [("bottle", range(0, 16), .071, .072, .22, (2, 4))], "soda": [("can", range(16, 32), .070, .070, .125, (2, 5)), ("bottle", range(16, 32), .071, .072, .22, (2, 4))],
    "beer": [("glassbottle", range(24, 32), .080, .080, .31, (3, 5)), ("can", range(22, 32), .070, .070, .125, (3, 6))],
    "wine": [("glassbottle", range(118, 124), .082, .082, .31, (3, 5))], "milk": [("carton", range(8, 14), .077, .078, .2, (2, 4))],
    "snack": [("bag", range(32, 64), .172, .075, .23, (1, 3))], "box": [("box", range(64, 96), .096, .044, .13, (1, 4))], "dry": [("bigbox", range(74, 96), .20, .075, .28, (1, 3)), ("box", range(64, 96), .096, .044, .13, (2, 4))],
    "jar": [("jar", range(112, 128), .083, .083, .11, (2, 4))], "tin": [("tin", range(112, 128), .080, .080, .115, (2, 5))], "meal": [("tray", range(96, 112), .212, .16, .05, (1, 2))],
    "oni": [("onigiri", [0], .098, .034, .075, (3, 5))], "mag": [("magazine", range(128, 160), .218, .02, .28, (1, 2))], "book": [("bookrun", range(160, 176), .30, .2, .24, (1, 1))], "oldbook": [("bookrun", range(176, 192), .30, .2, .24, (1, 1))],
    "care": [("box", range(72, 80), .096, .044, .13, (1, 3)), ("bottle", range(0, 10), .071, .072, .22, (1, 3))],
    "loaf": [("loaf", [0], .27, .16, .09, (2, 4)), ("bun", [0], .108, .11, .055, (3, 6))], "bun": [("bun", [0], .108, .11, .055, (3, 6)), ("croissant", [0], .15, .12, .06, (3, 5))],
    "vase": [("vase", range(192, 208), .20, .2, .27, (1, 1))], "shoe": [("shoe", [0], .13, .32, .14, (2, 2))]}


def fill(f, x0, x1, y, z, depth, kind, rows=2, gaps=.05, pitch=0.0, room=9.0, cards=None):
    """Faces goods along a shelf edge the way staff do: several of one article side by side, some pulled forward, some sold out."""
    r, x = f.rng, x0
    while x < x1 - .03:
        opts = [o for o in KINDS[kind] if o[4] <= room] or KINDS[kind][-1:]
        proto, tiles, px, py, h, n = r.choice(opts)
        t, col = r.choice(list(tiles)), _pal(r)
        if proto in ("bottle", "glassbottle"):
            col = r.choice(DRINKC) if proto == "bottle" else r.choice([(.02, .045, .015), (.05, .02, .006), (.03, .05, .02)])
        elif proto == "jar":
            col = r.choice([(.5, .10, .03), (.62, .36, .05), (.10, .14, .03), (.20, .03, .06)])
        elif proto in ("loaf", "bun", "croissant"):
            col = r.choice([(.46, .22, .07), (.36, .15, .045), (.58, .32, .12)])
        k = r.randint(*n)
        for i in range(k):
            if x + px > x1 + .004:
                x = x1
                break
            if r.random() > gaps:
                back = r.choice((0, 0, 0, .02, .05)) if proto not in ("bookrun", "magazine") else 0
                for j in range(max(1, min(rows, int(depth / py)))):
                    f.put(proto, x + px / 2 + r.uniform(-.003, .003), y + py / 2 + j * py + back, z, r.uniform(-.06, .06) if proto not in ("bookrun", "magazine", "box", "bigbox") else r.uniform(-.015, .015), t, col, pitch=pitch)
            x += px
        if cards is not None:
            f.tile(224 + r.choice(cards), max(x - px * k / 2, x0 + .04), y - .009, z - .018, .055, .034)


def shelves(w=1.2, h=1.5, d=.42, levels=(.12, .45, .78, 1.10), kinds=("snack", "box", "tin", "drink"), seed=0, cards=(0, 1, 15), frame=WHITE, back=OFF, rows=2, light=False, wood=False):
    """One-sided shelf bay, front at y=0, back at y=d."""
    f = F(seed)
    f.box(-w / 2, w / 2, d - .02, d, 0, h, back)
    for s in (-1, 1):
        f.box(s * w / 2 - .015, s * w / 2 + .015, .02 if wood else d - .06, d, 0, h, frame, .003)
    f.box(-w / 2, w / 2, .02, d, 0, max(.02, levels[0] - .03), frame)
    top = list(levels[1:]) + [h + .35]
    for i, z in enumerate(levels):
        dd = d - .03 - (.05 * i if not wood else 0)
        y0 = d - .02 - dd
        f.box(-w / 2 + .01, w / 2 - .01, y0, d - .02, z - .025, z, frame, .003)
        if cards is not None:
            f.box(-w / 2 + .01, w / 2 - .01, y0 - .006, y0, z - .036, z + .002, C(230, 60, 50, rough=.3) if cards == "red" else C(238, 238, 232, rough=.3))
        fill(f, -w / 2 + .03, w / 2 - .03, y0 + .01, z, dd - .02, kinds[i % len(kinds)], rows, room=top[i] - z - .04, cards=cards if cards != "red" else (0, 1))
        if light:
            f.box(-w / 2 + .03, w / 2 - .03, y0 + .01, y0 + .03, top[i] - .05 if i < len(levels) - 1 else h - .03, top[i] - .04 if i < len(levels) - 1 else h - .02, C(255, 244, 226, emit=5))
    return f


def gondola(L=2.4, h=1.35, kinds=("snack", "box", "tin", "snack"), seed=0, cards=(0, 1, 15), **k):
    """Two-sided island along X."""
    f, n = F(seed), max(1, round(L / 1.2))
    for i in range(n):
        x = -L / 2 + (i + .5) * L / n
        for q in (0, 1):
            f.fit(shelves(L / n, h, .40, tuple(z for z in (.12, .42, .72, 1.02) if z < h - .15), kinds[(i + q) % 2:] + kinds[:(i + q) % 2], f"{seed}/{i}/{q}", cards, **k), x, -.40 if q == 0 else .40, 0, 0 if q == 0 else math.pi)
    return f


def fridge(w=1.5, h=2.05, d=.7, kinds=("drink", "drink", "soda", "milk", "beer"), seed=0, doors=2, col=WHITE, levels=5, cards=(0, 1), glow=6.0, open_=False):
    """Upright chiller: lit inside, glass doors with handles, shelves on a slope, or an open multideck."""
    f = F(seed)
    f.box(-w / 2, w / 2, d - .05, d, 0, h, WHITE)
    for s in (-1, 1):
        f.box(s * w / 2 - .03, s * w / 2 + .03, 0, d, 0, h, col, .008)
    f.box(-w / 2, w / 2, 0, d, h - .18, h, col, .008)
    f.box(-w / 2, w / 2, .0, d, 0, .18, DARK, .006)
    for i in range(9):
        f.box(-w / 2 + .06, w / 2 - .06, -.004, .0, .035 + i * .014, .041 + i * .014, BLACK)
    for s in (-1, 1):                                                      # upright tubes behind the door posts
        f.box(s * (w / 2 - .05) - .01, s * (w / 2 - .05) + .01, .05, .07, .22, h - .2, C(236, 246, 255, emit=glow))
    f.box(-w / 2 + .06, w / 2 - .06, .05, .07, h - .2, h - .19, C(236, 246, 255, emit=glow))
    step = (h - .42) / levels
    for i in range(levels):
        z = .21 + i * step
        f.box(-w / 2 + .04, w / 2 - .04, .09, d - .06, z - .012, z, ALU)
        f.box(-w / 2 + .04, w / 2 - .04, .084, .09, z - .03, z + .008, C(240, 240, 238, rough=.3))
        k = kinds[i % len(kinds)]
        fill(f, -w / 2 + .06, w / 2 - .06, .10, z, d - .2, k, 3, .04, room=step - .02, cards=cards)
    if not open_:
        dw = (w - .04) / doors
        for i in range(doors):
            x0 = -w / 2 + .02 + i * dw
            for a, b, c, e in ((0, .035, .2, h - .2), (dw - .035, dw, .2, h - .2), (0, dw, .2, .24), (0, dw, h - .24, h - .2)):
                f.box(x0 + a + .003, x0 + b - .003, -.035, 0, c, e, col, .005)
            f.quad((x0 + dw / 2, -.018, h / 2), dw - .06, h - .46, "vitrine")
            f.tube([(x0 + (dw - .06 if i % 2 == 0 else .06), -.075, .9), (x0 + (dw - .06 if i % 2 == 0 else .06), -.075, 1.4)], .010, STEEL, 8)
    f.lamp(0, -.02, h * .5, 5000, 7 * w, (w * .8, h * .7), (0, -1, 0), 150)
    return f


def counter(w=2.4, h=.95, d=.62, top=OFF, front=OAK, kick=True):
    f = F()
    f.box(-w / 2, w / 2, .03, d, .10 if kick else 0, h - .04, front, .004)
    f.box(-w / 2, w / 2, .08, d, 0, .10, BLACK)
    f.box(-w / 2 - .02, w / 2 + .02, 0, d + .02, h - .04, h, top, .008)
    return f


def till(col=C(44, 46, 50, rough=.35)):
    f = F()
    f.box(-.18, .18, .0, .38, 0, .09, col, .008)
    f.box(-.03, .03, .16, .22, .09, .22, col, .006)
    f.fit(_monitor(.34, .24), 0, .17, .33, math.pi)
    f.box(-.09, .09, .02, .05, .20, .27, col, .005)                        # customer display, card reader
    f.box(.24, .32, -.06, .10, 0, .035, BLACK, .006)
    f.quad((.28, -.02, .037), .06, .06, C(120, 170, 200, emit=1.0), 0, -1.5)
    return f


def _monitor(w, h, col=C(90, 150, 210, emit=1.6)):
    f = F()
    f.box(-w / 2, w / 2, .0, .03, -h / 2, h / 2, BLACK, .005)
    f.quad((0, -.002, 0), w - .03, h - .03, col)
    return f


def stool(seat=C(170, 30, 30, rough=.45), h=.72):
    f = F()
    f.lathe([(0, h - .06), (.155, h - .06), (.172, h - .04), (.172, h - .015), (.14, h), (0, h + .004)], seat, 20)
    f.lathe([(.174, h - .05), (.178, h - .04), (.174, h - .03)], CHROME, 20)
    f.lathe([(0, 0), (.19, 0), (.19, .012), (.05, .03), (.028, .05), (.028, h - .06)], CHROME, 18)
    f.tube([(.15 * math.cos(t), .15 * math.sin(t), .24) for t in np.linspace(0, 6.284, 19)], .010, CHROME, 6, False)
    return f


def chair(col=C(40, 40, 42, rough=.5), seat=None, kind="cafe"):
    """Front of the seat at -Y."""
    f = F()
    seat = seat or col
    if kind == "wicker":                                                   # woven terrace chair with arms
        for s in (-1, 1):
            f.tube([(s * .24, -.2, 0), (s * .24, -.2, .42), (s * .27, -.2, .64), (s * .27, .2, .66), (s * .25, .24, .85)], .013, col, 7)
            f.tube([(s * .23, .24, 0), (s * .24, .22, .42)], .013, col, 7)
        for i in range(9):
            t = math.pi * (i / 8)
            f.beam((-.25 + i * .0625, .24 + .03 * math.sin(t), .44), (-.25 + i * .0625, .27 + .03 * math.sin(t), .86), .055, .008, seat, (0, 1, 0))
        f.box(-.25, .25, -.22, .24, .42, .455, seat, .012)
        return f
    for s in (-1, 1):
        f.tube([(s * .19, -.19, 0), (s * .18, -.18, .44)], .011, col, 7)
        f.tube([(s * .19, .22, 0), (s * .18, .18, .44), (s * .175, .24, .84)], .011, col, 7)
    f.box(-.205, .205, -.21, .20, .44, .468, seat, .012)
    for z in (.62, .76):
        f.beam((-.18, .212 + (z - .62) * .15, z), (.18, .212 + (z - .62) * .15, z), .014, .07, seat)
    return f


def table(r=.35, h=.74, top=C(226, 224, 218, rough=.25), leg=BLACK, square=False, cloth=None):
    f = F()
    if square:
        f.box(-r, r, -r, r, h - .03, h, top, .006)
    else:
        f.lathe([(0, h - .03), (r - .01, h - .03), (r, h - .02), (r, h - .008), (r - .01, h), (0, h)], top, 32)
    f.lathe([(0, 0), (.22, 0), (.21, .015), (.03, .03), (.026, h - .03)], leg, 20)
    if cloth:
        n = 40
        a = np.arange(n) * 2 * math.pi / n
        e = r * 1.02
        k = lambda t: min(e / max(abs(math.cos(t)), .01), e / max(abs(math.sin(t)), .01)) if square else e
        v = [(k(t) * math.cos(t), k(t) * math.sin(t), h + .004) for t in a] + [((k(t) + .02 + .02 * math.sin(7 * t)) * math.cos(t), (k(t) + .02 + .02 * math.sin(7 * t)) * math.sin(t), h - .22 - .03 * math.cos(4 * t)) for t in a]
        f.add(v, [tuple(range(n))] + [(i + n, (i + 1) % n + n, (i + 1) % n, i) for i in range(n)], cloth)
    return f


def setting(f, x, y, z, n=2, r=.2, cup=True):
    """Used cafe table: cups, glasses, plates, napkins, a menu."""
    g = f.rng
    for i in range(n):
        a = i * 2 * math.pi / n + g.uniform(-.3, .3)
        px, py = x + r * math.cos(a), y + r * math.sin(a)
        f.put("plate", px, py, z, 0, 0, (.80, .79, .76), .62 if cup else .9)
        if cup:
            f.put("cup", px, py, z + .006, 0, 0, (.80, .79, .76), .75)
        f.put("glassware", px + .09 * math.cos(a + 1.2), py + .09 * math.sin(a + 1.2), z, 0, 0, g.choice([(.75, .30, .03), (.62, .66, .66), (.55, .45, .06), (.35, .04, .04)]))
    f.box(x - .05, x + .05, y - .035, y + .035, z, z + .03, C(238, 236, 230, rough=.8), .004)


def cased(w=1.5, h=1.28, d=.75, kind="cake", seed=0, front=OAK, glow=7.0, tiers=2):
    """Glazed counter display with a tilted pane: cakes, bread, jewellery, gelato."""
    f = F(seed)
    base = .55 if kind != "gelato" else .86
    f.box(-w / 2, w / 2, .06, d, .08, base, front, .005)
    f.box(-w / 2, w / 2, .10, d, 0, .08, BLACK)
    f.box(-w / 2, w / 2, .0, d, base, base + .03, STEEL, .004)
    f.box(-w / 2, w / 2, .24, d, h - .03, h, STEEL if kind != "jewel" else BRASS, .004)
    f.quad((0, .12, (base + .03 + h - .03) / 2), w, math.hypot(h - base - .06, .22), "vitrine", 0, math.atan2(.22, h - base - .06))
    f.box(-w / 2 + .02, w / 2 - .02, .27, .29, h - .05, h - .035, C(255, 236, 206, emit=glow))
    for s in (-1, 1):
        f.quad((s * w / 2, d / 2 + .1, (base + h) / 2), d - .25, h - base - .06, "vitrine", s * math.pi / 2)
    r = f.rng
    if kind == "gelato":
        n = int((w - .06) / .18)
        cols = [(.86, .78, .40), (.42, .50, .16), (.46, .27, .12), (.80, .22, .24), (.80, .76, .68), (.10, .045, .02), (.86, .84, .78), (.52, .06, .14), (.42, .24, .12), (.90, .46, .16)]
        for q in range(2):
            for i in range(n):
                k = (i + q * n) % len(cols)
                f.put("scoop", -w / 2 + .03 + (i + .5) * (w - .06) / n, .24 + q * .355 + .02, .93 + q * .03, r.uniform(-.02, .02), 0, cols[k], (1, .98, r.uniform(.8, 1.35)))
                f.sign(f"ge_f{k}", -w / 2 + .03 + (i + .5) * (w - .06) / n, .16 + q * .355, .99 + q * .03, .13)
    else:
        for t in range(tiers):
            z = base + .035 + t * (h - base - .06) / tiers
            y0, y1 = .10 + t * .13, d - .05
            if t:
                f.box(-w / 2 + .02, w / 2 - .02, y0, y1, z - .008, z, C(210, 226, 224, rough=.05))
            if kind == "cake":
                x = -w / 2 + .14
                while x < w / 2 - .1:
                    p = r.choice(["cake", "cake", "bun", "croissant"])
                    if p == "cake":
                        f.put("cake", x, (y0 + y1) / 2 - .05, z, r.uniform(0, 6), 0, r.choice([(.72, .60, .42), (.10, .035, .015), (.66, .15, .18), (.80, .70, .30), (.42, .22, .09)]))
                    else:
                        for q in range(4):
                            f.put(p, x + (q % 2 - .5) * .10, y0 + .10 + (q // 2) * .12, z, r.uniform(-.3, .3), 0, r.choice([(.46, .20, .06), (.58, .30, .10)]))
                    f.tile(224 + r.choice((7, 9, 10)), x, y0 + .012, z + .03, .06, .04, 0, .2)
                    x += .265
            elif kind == "jewel":
                f.box(-w / 2 + .02, w / 2 - .02, y0, y1, z, z + .012, C(34, 28, 44, rough=.95))
                x = -w / 2 + .10
                while x < w / 2 - .08:
                    g = r.choice([(.86, .62, .24), (.80, .80, .82), (.86, .62, .24), (.82, .50, .36)])
                    p = r.choice(["necklace", "ringbox", "watch", "ringbox", "watch"]) if t == 0 else r.choice(["ringbox", "watch"])
                    if p == "necklace":
                        f.put(p, x, y0 + .24, z + .012, r.uniform(-.2, .2), 0, g)
                        x += .17
                    else:
                        for q in range(3):
                            f.put(p, x, y0 + .06 + q * .09, z + .012, r.uniform(-.1, .1), 0, g if p == "ringbox" else r.choice([(.02, .03, .08), (.7, .7, .66), (.02, .02, .02)]))
                        x += .075
    f.lamp(0, .30, h - .06, 3000 if kind != "gelato" else 4000, 5 * w, (w * .9, .05), (0, .1, -1), 170)
    return f


def magrack(w=1.8, h=1.35, tiers=4, seed=0, base=128, n=32, frame=WHITE):
    """Stepped magazine rack, covers facing out."""
    f = F(seed)
    f.box(-w / 2, w / 2, .28, .32, 0, h, frame, .004)
    r = f.rng
    for i in range(tiers):
        z, y = .16 + i * (h - .30) / tiers, .02 + i * .07
        f.box(-w / 2, w / 2, y - .02, .30, z - .02, z, frame, .003)
        f.box(-w / 2, w / 2, y - .024, y - .018, z - .02, z + .035, C(220, 224, 226, rough=.2))
        x = -w / 2 + .12
        while x < w / 2 - .09:
            t = base + r.randrange(n)
            for q in range(r.randint(1, 3)):
                f.put("magazine", x + r.uniform(-.004, .004), y + q * .013, z, r.uniform(-.02, .02), t, (1, 1, 1), pitch=-.16)
            x += .222
    return f


def produce(kinds, w=2.4, tiers=3, seed=0, awn=False, cards=(3, 4, 5), mat=C(60, 110, 60, rough=.8), depth=1.1, z0=.42):
    """Stepped fruit stand of tilted crates, each heaped with one kind, price cards on sticks."""
    f = F(seed)
    r, n = f.rng, max(1, round(w / .52))
    f.box(-w / 2, w / 2, .02, depth, 0, z0 - .06, mat, .006)
    it = 0
    for t in range(tiers):
        y, z = .19 + t * .345, z0 + t * .17
        f.box(-w / 2, w / 2, y - .17, depth, z - .07, z - .02, mat, .004)
        for i in range(n):
            x = -w / 2 + (i + .5) * w / n
            k = kinds[it % len(kinds)]
            it += 1
            f.put("crate", x, y, z - .02, 0, 0, pitch=.18)
            top = z + .10
            if k == "banana":
                for q in range(6):
                    f.put("banana", x - .15 + .15 * (q % 3), y - .07 + .15 * (q // 3), top - .01 + .025 * (q // 3), r.uniform(-.3, .3), 0, (.72, .50, .05))
            elif k in ("lettuce", "herbs"):
                for q in range(8):
                    f.put("greens", x - .18 + .12 * (q % 4), y - .08 + .16 * (q // 4), top - .02 + .03 * (q // 4), r.uniform(0, 6), 0, (.12, .26, .04) if k == "lettuce" else (.04, .14, .025), r.uniform(.8, 1.05))
            else:
                s = {"plum": .72, "lime": .72, "grapefruit": 1.3, "mango": 1.15, "tomato": .85}.get(k, 1.0)
                p = "lemon" if k in ("lemon", "lime", "mango", "avocado") else "fruit"
                c = FRUITC[k]
                a = .078 * s if p == "fruit" else .076 * s
                for lay in range(3):
                    nx, ny = int(.46 / a) - lay * 1, int(.30 / a) - lay
                    for u in range(max(nx, 1)):
                        for v in range(max(ny, 1)):
                            cc = tuple(q * r.uniform(.82, 1.15) for q in c)
                            yy = (v - (ny - 1) / 2) * a
                            f.put(p, x + (u - (nx - 1) / 2) * a + r.uniform(-.006, .006), y + yy, top - .055 + yy * .18 + lay * a * .66, r.uniform(0, 6.28), 0, cc, s * r.uniform(.93, 1.05), pitch=r.uniform(-.3, .3))
            f.tube([(x + .16, y - .15, z + .10), (x + .16, y - .16, z + .30)], .003, STEEL, 5)
            f.tile(224 + r.choice(cards), x + .16, y - .166, z + .31, .13, .10, r.uniform(-.1, .1), .1)
    return f


def flowers(w=1.6, tiers=2, seed=0, cards=(6, 5)):
    f = F(seed)
    r = f.rng
    cols = [(.55, .015, .03), (.80, .30, .40), (.80, .62, .05), (.80, .78, .72), (.45, .12, .50), (.80, .25, .03), (.72, .05, .16)]
    for t in range(tiers):
        z = t * .22
        if t:
            f.box(-w / 2, w / 2, .12 + t * .28 - .14, .12 + t * .28 + .16, 0, z, C(40, 60, 44, rough=.7), .004)
        n = int(w / .29)
        for i in range(n):
            x, y = -w / 2 + (i + .5) * w / n, .14 + t * .28
            c = r.choice(cols)
            f.put("bucket", x, y, z, 0, 0, r.choice([(.02, .02, .022), (.10, .16, .11), (.30, .30, .30)]))
            for q in range(3):
                a = q * 2.1 + r.random()
                f.put("bunch", x + .055 * math.cos(a), y + .055 * math.sin(a), z + .14, r.uniform(0, 6), 0, tuple(v * r.uniform(.85, 1.1) for v in c), r.uniform(.95, 1.15), pitch=.18 * math.cos(a), roll=.18 * math.sin(a))
            if i % 2 == 0:
                f.tile(224 + r.choice(cards), x, y - .135, z + .16, .11, .085, 0, .15)
    return f


def rail(w=1.2, h=1.45, n=16, seed=0, cols=None):
    """Clothes rail along X with hangers edge-on."""
    f = F(seed)
    f.tube([(-w / 2, 0, 0), (-w / 2, 0, h), (w / 2, 0, h), (w / 2, 0, 0)], .012, CHROME, 8)
    for s in (-1, 1):
        f.box(s * w / 2 - .02, s * w / 2 + .02, -.24, .24, 0, .03, CHROME, .005)
    for i in range(n):
        c = f.rng.choice(cols) if cols else _pal(f.rng)
        f.put("shirt", -w / 2 + .06 + i * (w - .12) / max(1, n - 1), 0, h - .005, math.pi / 2 + f.rng.uniform(-.15, .15), 0, c)
    return f


def panels(f, w, d, h, nx=3, ny=3, size=(1.2, .3), kelvin=5000, watts=120, emit=9.0, margin=.8):
    """Recessed ceiling lights as real openings with trim, plus the lamps that do the lighting."""
    c = C(238, 246, 255, emit=emit) if kelvin >= 4500 else C(255, 236, 206, emit=emit)
    for i in range(nx):
        for j in range(ny):
            x, y = -w / 2 + (i + .5) * w / nx, margin + (j + .5) * (d - margin) / ny
            f.box(x - size[0] / 2, x + size[0] / 2, y - size[1] / 2, y + size[1] / 2, h - .012, h - .004, c)
            f.box(x - size[0] / 2 - .02, x + size[0] / 2 + .02, y - size[1] / 2 - .02, y + size[1] / 2 + .02, h - .003, h + .0, WHITE)
    for j in range(2):
        f.lamp(0, margin * .5 + (j + .5) * (d - margin * .5) / 2, h - .06, kelvin, watts / 2, (w * .8, d * .22))


def pendants(f, xs, y, z, kelvin=2700, watts=12, shade=BLACK, r=.14, top=3.4):
    for x in xs:
        f.tube([(x, y, z + .22), (x, y, top)], .004, BLACK, 5, False)
        f.lathe([(r, z), (r * .82, z + .10), (.03, z + .20), (0, z + .22)], shade, 22, (x, y, 0))
        f.lathe([(r - .006, z + .001), (r * .8, z + .095), (.02, z + .18)][::-1], C(250, 236, 206, rough=.5), 22, (x, y, 0))
        f.lathe([(0, z + .03), (.03, z + .05), (.022, z + .10), (0, z + .12)], C(255, 210, 150, emit=28), 10, (x, y, 0))
        f.lamp(x, y, z + .01, kelvin, watts, (r * 1.4, r * 1.4), (0, 0, -1), 160)


def tracks(f, w, y, z, n=5, aim=(0, 1, -1.2), kelvin=3000, watts=9):
    """Spot track along X; every head is modelled, two wide lamps light the room."""
    f.box(-w / 2, w / 2, y - .015, y + .015, z, z + .03, BLACK, .003)
    a = np.array(aim, float) / np.linalg.norm(aim)
    for i in range(n):
        x = -w / 2 + (i + .5) * w / n
        p = np.array([x, y, z - .06])
        f.tube([p - a * .05, p + a * .09], .032, BLACK, 12)
        f.tube([p + a * .088, p + a * .092], .027, C(255, 232, 196, emit=40), 12)
    f.lamp(0, y, z - .05, kelvin, watts * n, (w * .8, .15), tuple(a), 130)


def umbrella(r=1.5, h=2.35, col=C(236, 226, 200, rough=.9, k="fabric"), pole=PINE, n=8, square=False):
    """Terrace parasol with sagging panels, valance and ribs."""
    f = F()
    f.tube([(0, 0, 0), (0, 0, h + .45)], .024, pole, 10)
    f.lathe([(0, 0), (.27, 0), (.27, .07), (.05, .10), (.04, .2)], C(120, 118, 112, rough=.9), 24)
    rim = [(r * math.cos(t), r * math.sin(t)) for t in np.arange(n) * 2 * math.pi / n + math.pi / n]
    if square:
        rim = [(r, -r), (r, r), (-r, r), (-r, -r)]
        rim = [q for i in range(4) for q in (rim[i], tuple((np.array(rim[i]) + rim[(i + 1) % 4]) / 2))]
        n = 8
    for i in range(n):
        a, b = np.array(rim[i]), np.array(rim[(i + 1) % n])
        v, k = [], 5
        for j in range(k + 1):
            t = j / k
            for s in np.linspace(0, 1, 5):
                p = (a * (1 - s) + b * s) * t
                v.append((*p, h + .42 * (1 - t) - .045 * math.sin(math.pi * s) * t - .03 * math.sin(math.pi * t)))
        q = [(j * 5 + s, (j + 1) * 5 + s, (j + 1) * 5 + s + 1, j * 5 + s + 1) for j in range(k) for s in range(4)]
        f.add(v, q, col)
        f.add([v[-5 + s] for s in range(5)] + [(x * 1.005, y * 1.005, z - .16 - .015 * (s % 2)) for s, (x, y, z) in enumerate(v[-5:])], [(s, s + 5, s + 6, s + 1) for s in range(4)], col)
        f.tube([(0, 0, h + .38), (a[0], a[1], h - .015)], .008, pole, 5)
        f.tube([(0, 0, h - .32), (a[0] * .5, a[1] * .5, h + .17)], .007, pole, 5)
    return f


def sandwich(name, w=.6):
    """A-board on the pavement."""
    f = F()
    W, H = size(name)
    h = H * w / W
    for s in (0, 1):
        g = F()
        g.sign(name, 0, -.012, h / 2 + .08, w, back=.02)
        for q in (-1, 1):
            g.box(q * w / 2 - .02, q * w / 2 + .02, -.008, .022, 0, h + .12, WALNUT, .004)
        g.box(-w / 2, w / 2, -.010, .022, h + .08, h + .12, WALNUT, .004)
        k = Mesh()
        a = .20
        for v in g.m.v:
            y, z = v[:, 1].copy(), v[:, 2].copy()
            v[:, 1], v[:, 2] = y * math.cos(a) + (z - h - .1) * math.sin(a), z * math.cos(a) - y * math.sin(a)
        f.m.merge(g.m, (0, 0, 0), s * math.pi)
    return f


def bench(w=1.5, wood=OAK):
    f = F()
    for i in range(3):
        f.box(-w / 2, w / 2, .02 + i * .13, .13 + i * .13, .42, .45, wood, .006)
    for s in (-1, 1):
        f.box(s * (w / 2 - .12) - .03, s * (w / 2 - .12) + .03, .03, .37, 0, .42, wood, .006)
    return f


def planter(r=.24, h=.45, kind="box", col=C(150, 84, 56, rough=.8), leaf=(.045, .11, .03), seed=0):
    f = F(seed)
    f.lathe([(0, 0), (r * .72, 0), (r, h * .9), (r * 1.06, h * .92), (r * 1.06, h), (r * .95, h), (r * .92, h - .05), (0, h - .05)], col, 26)
    g = f.rng
    if kind == "ball":
        f.tube([(0, 0, h - .05), (0, 0, h + .6)], .016, C(90, 66, 44), 7)
    zc = h + (.78 if kind == "ball" else .22)
    for i in range(46 if kind == "ball" else 34):
        t, u = g.uniform(0, 6.28), g.uniform(-1, 1)
        q = math.sqrt(1 - u * u) * r * 1.1
        f.put("greens", q * math.cos(t), q * math.sin(t), zc + u * r * 1.1 - .06, g.uniform(0, 6), 0, tuple(v * g.uniform(.7, 1.3) for v in leaf), g.uniform(.75, 1.05), pitch=g.uniform(-.9, .9), roll=g.uniform(-.9, .9))
    return f


def bin_(col=C(60, 64, 66, rough=.5), slot=True):
    f = F()
    f.box(-.21, .21, 0, .42, .03, .82, col, .02)
    f.box(-.20, .20, .01, .41, .82, .88, col, .03)
    if slot:
        f.box(-.13, .13, -.004, .02, .68, .77, BLACK, .01)
    return f


def _car(st, s, pos, yaw, col, design="wedge", colour=None, seed=0):
    """Original supercar from World/supercars.py standing in a showroom, nose to -Y at yaw 0."""
    import supercars
    root, pose = supercars.build(design, colour=colour, finish="clean", lamps="day", lod=0, seed=seed, collection=col)
    c, n = math.cos(yaw), math.sin(yaw)
    root.location, root.rotation_euler.z = (pos[0] - n * 1.25 * -1 * -1, pos[1] + c * 1.25, pos[2]), yaw + math.pi
    pose(distance=0, steer=.25)


EXTRA["car"] = _car
