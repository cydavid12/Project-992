"""Zakkyo-building kit: window and balcony modules, furnished shopfronts, blade signs, rooftops.

Local frame of every facade part: outward = +X, along the frontage = +Y, up = +Z, wall face at x = 0.
"""
import math, random
from kit import B, M, inst, lamp, place, rects, sag, Matrix, Vector

FH = 3.05  # storey height
BW = 2.0  # bay width


def wall_hole(b, w, h, y0, y1, z0, z1, mat="TK_W_plaster", t=.2):
    """Wall panel with one opening and true reveals."""
    b.box((-t, 0, 0), (0, w, z0), mat, 0)
    b.box((-t, 0, z1), (0, w, h), mat, 0)
    b.box((-t, 0, z0), (0, y0, z1), mat, 0)
    b.box((-t, y1, z0), (0, w, z1), mat, 0)


def roombox(b, y0, y1, z0, z1, d=2.4, mat="TK_Room", x=-.2):
    v = [(xx, y, z) for xx in (x - d, x) for y in (y0, y1) for z in (z0, z1)]
    b.add(v, [(0, 1, 3, 2), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)], mat)


def sliding(b, y0, y1, z0, z1, x=-.09, frame="TK_Alu", panes=2, mid=None):
    """Japanese sliding sash: outer frame, staggered leaves, optional mid rail."""
    f = .045
    b.box((x - .05, y0, z0), (x + .05, y1, z0 + f), frame)
    b.box((x - .05, y0, z1 - f), (x + .05, y1, z1), frame)
    b.box((x - .05, y0, z0), (x + .05, y0 + f, z1), frame)
    b.box((x - .05, y1 - f, z0), (x + .05, y1, z1), frame)
    w = (y1 - y0) / panes
    for i in range(panes):
        a, c, xx = y0 + i * w, y0 + (i + 1) * w, x + (.018 if i % 2 else -.018)
        for y in (a + f, c - f):
            b.box((xx - .014, y - .024, z0 + f), (xx + .014, y + .024, z1 - f), frame, .003)
        for z in [z0 + f + .02, z1 - f - .02] + ([mid] if mid else []):
            b.box((xx - .013, a + f, z - .022), (xx + .013, c - f, z + .022), frame, .003)
        b.quad((xx, a + f, z0 + f), (xx, c - f, z0 + f), (xx, c - f, z1 - f), (xx, a + f, z1 - f), "TK_Glass")


def curtain(b, y0, y1, z0, z1, x=-.24):
    n = max(8, int((y1 - y0) * 26))
    b.grid(n, 1, lambda u, v: (x + .022 * math.sin(u * n * 1.05), y0 + (y1 - y0) * u, z0 + (z1 - z0) * v), "TK_Curtain")


def cloth(b, y0, y1, z0, z1, x=-.24, seed=0):
    """What closes a window at night: heavy drawn curtains, lace, a paper screen on a timber grid or a roller blind."""
    k, w = seed % 4, y1 - y0
    if k == 0:                                             # two halves that do not quite meet
        m = y0 + w * .56
        curtain(b, y0, m - .035, z0, z1, x)
        curtain(b, m + .03, y1, z0, z1, x - .03)
        roombox(b, y0 - .1, y1 + .1, z0 - .1, z1 + .1, 1.6)
    elif k == 1:                                           # one side pushed back over a lit room
        curtain(b, y0, y0 + w * .62, z0, z1, x)
        curtain(b, y1 - w * .12, y1, z0, z1, x)
        roombox(b, y0 - .15, y1 + .15, .2, 2.6)
        lived_in(b, y0 + w * .55, y1, z0, z1, f"cloth{seed}")
    elif k == 2:                                           # shoji
        for a, c, dx in ((y0, y0 + w * .47, 0.), (y0 + w * .16, y0 + w * .63, -.035)):   # two leaves, one slid most of the way behind the other
            X = x + dx
            b.quad((X, a, z0), (X, c, z0), (X, c, z1), (X, a, z1), "TK_Curtain")
            n, m = max(3, int((c - a) / .2)), max(3, int((z1 - z0) / .3))
            for i in range(n + 1):
                y, t = a + (c - a) * i / n, .02 if i in (0, n) else .006
                b.box((X + .004, y - t, z0), (X + .02, y + t, z1), "TK_WoodLight", 0)
            for j in range(m + 1):
                z = z0 + (z1 - z0) * j / m
                b.box((X + .004, a, z - .006), (X + .02, c, z + .006), "TK_WoodLight", 0)
        roombox(b, y0 - .15, y1 + .15, .2, 2.6)
        lived_in(b, y0 + w * .6, y1, z0, z1, f"shoji{seed}")
    else:                                                  # roller blind with the room showing below it
        z = z0 + (z1 - z0) * .38
        b.quad((x, y0 + .02, z), (x, y1 - .02, z), (x, y1 - .02, z1), (x, y0 + .02, z1), "TK_Curtain")
        b.box((x - .012, y0 + .02, z - .025), (x + .012, y1 - .02, z), "TK_Alu", 0)
        b.tube([(x + .01, y1 - .1, z), (x + .01, y1 - .1, z - .16)], .004, "TK_White", 5)
        roombox(b, y0 - .15, y1 + .15, .2, 2.6)
        lived_in(b, y0, y1, z0, z1, f"cloth{seed}")


def m_window(kind, w=BW, v=0):
    b = B()
    y0, y1, z0, z1 = {"ribbon": (.06, w - .06, .78, 2.3), "tall": (.3, w - .3, .35, 2.45),
                      "small": (.55, 1.15, 1.2, 2.0), "pipes": (.6, 1.0, 1.7, 2.0)}.get(kind, (.22, w - .22, .82, 2.12))
    wall_hole(b, w, FH, y0, y1, z0, z1)
    if kind in ("small", "pipes"):
        sliding(b, y0, y1, z0, z1, panes=1)
        q = random.Random(f"small{v}")
        if v == 1:                                          # kitchen: clear pane, pans on a rail, a lit room
            roombox(b, y0 - .5, y1 + .5, .2, 2.6)
            lived_in(b, y0, y1, z0, z1, "kitchen")
        elif v == 2:                                        # tilted glass louvres of a bathroom, the fan stays dark behind
            for i in range(int((z1 - z0 - .1) / .085)):
                z = z0 + .07 + i * .085
                b.quad((-.17, y0 + .05, z), (-.17, y1 - .05, z), (-.10, y1 - .05, z + .07), (-.10, y0 + .05, z + .07), "TK_GlassFrost")
            roombox(b, y0 - .4, y1 + .4, .2, 2.6, 1.5)
        else:                                               # frosted lower pane, bottles and brushes as shapes right behind it
            zz = z0 + (z1 - z0) * (.62 if v == 0 else 1.)
            b.quad((-.12, y0, z0), (-.12, y1, z0), (-.12, y1, zz), (-.12, y0, zz), "TK_GlassFrost")
            roombox(b, y0 - .4, y1 + .4, .2, 2.6, 1.7)
        y = y0 + .08
        while y < y1 - .08 and kind == "small":
            h = q.uniform(.1, .24)
            b.lathe([(.032, z0), (.034, z0 + h * .7), (.012, z0 + h * .8), (.012, z0 + h), (0, z0 + h)], q.choice(("TK_White", "TK_RedPaint", "TK_Leaf", "TK_Beige")), (-.165, y, 0), 10)
            y += q.uniform(.08, .2)
        b.lathe([(.0, .1), (.085, .1), (.09, .02), (.09, 0)], "TK_Alu", (0, 1.55, 2.3), 16, "x")  # vent cowl
        b.tube([(.05, 1.86, 0), (.05, 1.86, FH)], .035, "TK_Beige", 10, False)
        for z in (.6, 2.1):
            b.box((0, 1.81, z), (.06, 1.91, z + .03), "TK_Galv")
        if kind == "pipes":  # riser cluster, cable tray and junction boxes
            for y, r, m in ((.12, .055, "TK_Beige"), (.26, .03, "TK_Beige"), (.34, .012, "TK_Rubber"), (.38, .014, "TK_Rubber"), (1.3, .022, "TK_Galv")):
                b.tube([(r + .015, y, 0), (r + .015, y, FH)], r, m, 10, False)
            b.box((0, 1.38, 0), (.07, 1.62, FH), "TK_Galv", .006)
            b.box((0, 1.2, .7), (.13, 1.7, 1.15), "TK_Beige", .015)
            b.tube([(.05, .12, 1.0), (.05, .8, 1.02), (.05, 1.86, 1.1)], .028, "TK_Beige", 8, False)
        return b
    sliding(b, y0, y1, z0, z1, panes=3 if kind == "ribbon" else 2, frame="TK_AluDark" if kind == "tall" else "TK_Alu")
    b.box((-.03, y0 - .04, z0 - .05), (.05, y1 + .04, z0 - .005), "TK_Alu")  # drip sill
    if kind == "curtain":
        cloth(b, y0, y1, z0, z1, seed=v)
    elif kind == "half":
        c = (.42, .3, .55, .2)[v]
        curtain(b, y0, y0 + (y1 - y0) * c, z0, z1)
        roombox(b, y0 - .15, y1 + .15, .2, 2.6)
        lived_in(b, y0 + (y1 - y0) * c, y1, z0, z1, f"{kind}{v}")
    elif kind == "ribbon":
        q = random.Random(70 + v)
        for i in range((9, 3, 22, 14)[v]):  # part-lowered venetian blind
            b.box((-.235, y0, z1 - .06 - i * .055), (-.215, y1, z1 - .045 - i * .055), "TK_White", 0)
        roombox(b, .14, w - .02, .1, 2.75, 4.)
        for x in (-1.0, -2.3, -3.5):                         # ceiling fittings in rows, desks with screens, chairs, cabinets, a column
            b.box((x - .15, .5, 2.68), (x + .15, w - .5, 2.72), "TK_OfficeLamp", 0)
        for x in (-1.3, -2.7):
            y = q.uniform(.15, .5)
            b.box((x - .35, y, .72), (x + .35, y + 1.2, .75), "TK_WoodLight" if v % 2 else "TK_Inner", 0)
            for i in range(2):
                yy = y + .15 + i * .55
                b.box((x - .02, yy, .82), (x + .02, yy + .42, 1.12), "TK_Black", .003)
                b.box((x + .021, yy + .02, .85), (x + .022, yy + .4, 1.1), "TK_Screen", 0)
                b.box((x - .62, yy + .05, .45), (x - .56, yy + .42, 1.0), "TK_Cloth", .02)
        for i in range(4):
            y = .2 + i * .42
            b.box((-3.95, y, .1), (-3.6, y + .4, q.uniform(1.0, 1.9)), q.choice(("TK_Beige", "TK_InnerWhite", "TK_Galv")), .004)
        if v == 3:
            b.box((-1.9, .3, .1), (-1.6, .6, 2.75), "TK_InnerWhite", .01)
        poster(b, .9, 1.2, .5, f"p{v * 2}", -3.94)
    else:
        roombox(b, .14, w - .02, .1, 2.6)
        lived_in(b, y0, y1, z0, z1, f"{kind}{v}" if v else kind)
    if kind == "grille":
        for i in range(11):
            y = y0 + (y1 - y0) * i / 10
            b.box((.05, y - .006, z0 - .03), (.062, y + .006, z1 + .03), "TK_Alu", 0)
        for z in (z0, z1):
            b.box((0, y0 - .02, z - .015), (.064, y1 + .02, z + .015), "TK_Alu")
    return b


def lived_in(b, y0, y1, z0, z1, seed):
    """What a lit window shows from the street: curtains pushed aside, a blind, a pendant lamp and things on the sill and shelves."""
    r = random.Random(seed)
    w = y1 - y0
    for a, c in ((y0, y0 + w * r.uniform(.14, .22)), (y1 - w * r.uniform(.10, .26), y1)):
        b.grid(14, 1, lambda u, v: (-.24 + .035 * math.sin(u * 30.), a + (c - a) * u, z0 + (z1 - z0) * v), "TK_ClothLight")
    b.tube([(-.22, y0 - .05, z1 - .03), (-.22, y1 + .05, z1 - .03)], .014, "TK_AluDark", 6)
    for i in range(r.randint(3, 8)):                      # slats of a half-raised blind
        b.box((-.33, y0 + .02, z1 - .05 - i * .05), (-.30, y1 - .02, z1 - .038 - i * .05), "TK_White", 0)
    y = y0 + w * r.uniform(.35, .7)
    b.tube([(-1.3, y, 2.6), (-1.3, y, 2.12)], .008, "TK_Black", 5)
    b.lathe([(.05, 2.14), (.20, 1.98), (.205, 1.96), (0, 1.99)], "TK_LampWarm" if r.random() < .5 else "TK_Lantern", (-1.3, y, 0), 18)
    for i in range(3):                                    # shelf on the back wall with books and boxes
        z = 1.0 + i * .38
        b.box((-2.55, y0 + .1, z - .02), (-2.3, y1 - .1, z), "TK_Wood", 0)
        q = y0 + .12
        while q < y1 - .25:
            t = r.uniform(.03, .14)
            if r.random() < .8:
                b.box((-2.52, q, z), (-2.33, q + t, z + r.uniform(.12, .3)), r.choice(("TK_RedPaint", "TK_Beige", "TK_Cloth", "TK_Black", "TK_WoodLight", "TK_TrainStripe")), 0)
            q += t + .006
    q = y0 + .12
    while q < y1 - .2:                                     # sill: bottles, pots, folded things
        k = r.random()
        if k < .35:
            b.lathe([(.05, z0), (.06, z0 + .1), (0, z0 + .1)], "TK_Beige", (-.16, q, 0), 12)
            for j in range(9):
                t, h = 6.283 * j / 9, r.uniform(.12, .3)
                b.tube([(-.16, q, z0 + .1), (-.16 + .06 * math.cos(t), q + .07 * math.sin(t), z0 + .1 + h)], [.004, .013], "TK_Leaf", 5)
        elif k < .6:
            b.lathe([(.03, z0), (.03, z0 + .15), (.011, z0 + .2), (.011, z0 + .25), (0, z0 + .25)], r.choice(("TK_Black", "TK_White", "TK_Leaf")), (-.16, q, 0), 10)
        q += r.uniform(.12, .4)


def m_blank(w=BW):
    b = B()
    b.box((-.2, 0, 0), (0, w, FH), "TK_W_plaster", 0)
    b.lathe([(.0, .1), (.085, .1), (.09, .02), (.09, 0)], "TK_Alu", (0, 1.2, 2.4), 16, "x")
    return b


def m_balcony(kind, w=BW, v=0):
    b = B()
    wall_hole(b, w, FH, .15, w - .3, .12, 2.12)
    sliding(b, .15, w - .3, .12, 2.12, mid=1.05 if kind == "bars" else None)
    if kind == "panel":
        cloth(b, .15, w - .3, .12, 2.12, seed=v)
    else:
        curtain(b, .15, (.75, .45, 1.1, .6)[v], .12, 2.12)
        roombox(b, .14, w - .02, .1, 2.6)
        lived_in(b, (.75, .45, 1.1, .6)[v], w - .3, .12, 2.12, f"bal{kind}{v}")
    b.box((0, 0, -.14), (1.05, w, .02), "TK_Concrete", .008)
    b.box((1.0, 0, -.2), (1.08, w, -.1), "TK_Concrete", .008)
    if kind == "panel":
        b.box((.95, 0, 0), (1.05, w, 1.12), "TK_W_plaster", .008)
        b.box((.92, 0, 1.12), (1.08, w, 1.17), "TK_Alu", .01)
    elif kind == "frost":
        for y in (.03, w / 2, w - .03):
            b.box((.98, y - .02, 0), (1.03, y + .02, 1.1), "TK_Alu")
        b.box((.97, 0, 1.1), (1.05, w, 1.15), "TK_Alu", .01)
        for a, c in ((.05, w / 2 - .03), (w / 2 + .03, w - .05)):
            b.box((.995, a, .1), (1.005, c, 1.02), "TK_GlassFrost", 0)
    else:
        for i in range(17):
            y = w * (i + .5) / 17
            b.box((.99, y - .009, .08), (1.01, y + .009, 1.1), "TK_AluDark", 0)
        for z in (.06, 1.12):
            b.box((.97, 0, z - .022), (1.03, w, z + .022), "TK_AluDark", .006)
    b.tube([(.55, 0, 2.2), (.55, w, 2.2)], .016, "TK_Alu", 8, False)  # laundry pole
    q = random.Random(kind + str(v))                       # what stands and hangs on a balcony all winter
    y = .2
    while y < w - .4 and v:
        t = q.random()
        if t < .3:                                          # washing left out under the slab above
            b.grid(5, 4, lambda a, c: (.55 + .015 * math.sin(a * 9 + c * 4), y + .38 * a, 2.18 - .62 * c), q.choice(("TK_ClothLight", "TK_Cloth", "TK_White")))
        elif t < .55:
            b.box((.5, y, .02), (.9, y + .34, q.uniform(.3, .75)), q.choice(("TK_Beige", "TK_White", "TK_WoodLight")), .01)
        elif t < .75:
            b.lathe([(.09, .02), (.13, .26), (.12, .27), (0, .25)], "TK_Brick2", (.8, y + .15, 0), 12)
            for j in range(11):
                a, h = .571 * j, q.uniform(.25, .6)
                b.tube([(.8, y + .15, .25), (.8 + .13 * math.cos(a), y + .15 + .13 * math.sin(a), .25 + h)], [.005, .02], "TK_Leaf", 5)
        y += q.uniform(.4, .6)
    b.tube([(.08, w - .1, -.14), (.08, w - .1, FH - .14)], .038, "TK_Beige", 10, False)
    return b


# ---------------------------------------------------------------- shopfronts
def goods_cell(rnd):
    i, j = rnd.randrange(16), rnd.randrange(8)
    return i / 16 + .003, j / 8 + .005, (i + 1) / 16 - .003, (j + 1) / 8 - .005


def packs(b, rnd, x, y0, y1, z, d=.3, h=(.1, .24), lit=False, gap=.012):
    """A shelf run of individually sized packets, bottles and cans facing +X."""
    y, mat = y0, "TK_GoodsLit" if lit else "TK_Goods"
    while y < y1 - .05:
        w, hh, c = rnd.uniform(.05, .15), rnd.uniform(*h), goods_cell(rnd)
        for _ in range(rnd.randint(1, 4)):
            if y + w > y1:
                break
            if w < .085:
                r = w * .46
                b.lathe([(r, z), (r, z + hh * .8), (r * .5, z + hh * .93), (r * .5, z + hh)], mat, (x - r, y + r, 0), 10, uvrect=c)
            else:
                xx = x - rnd.uniform(0, .02)
                b.box((xx - d, y, z), (xx - .001, y + w, z + hh), "TK_Inner", 0)
                b.quad((xx, y, z), (xx, y + w, z), (xx, y + w, z + hh), (xx, y, z + hh), mat, c)
            y += w + gap
        y += .02


def shelf_unit(b, rnd, x, y0, y1, z0=.1, n=5, dz=.36, d=.36, mat="TK_InnerWhite", **k):
    b.box((x - d - .03, y0, 0), (x - d, y1, z0 + n * dz), mat, .003)
    for y in (y0, y1):
        b.box((x - d, y - .012, 0), (x, y + .012, z0 + n * dz), mat, .003)
    for i in range(n):
        z = z0 + i * dz
        b.box((x - d, y0, z - .02), (x + .01, y1, z), mat, .003)
        b.box((x + .01, y0, z - .028), (x + .016, y1, z + .008), "TK_White", 0)
        packs(b, rnd, x - .02, y0 + .02, y1 - .02, z, d - .06, (.12, dz * .8), **k)


def lantern(b, c, r=.17, h=.42, face="l0"):
    n = 12
    prof = [(r * (.55 + .45 * math.sin(math.pi * (.09 + .82 * i / n)) ** .6) + (.004 if i % 2 else 0), -h / 2 + h * i / n + c[2]) for i in range(n + 1)]
    b.lathe(prof, "TK_Lantern", (c[0], c[1], 0), 28, uvrect=rects()[face])
    for s in (-1, 1):
        z = c[2] + s * h / 2
        b.lathe([(r * .1, z - .02), (r * .62, z - .02), (r * .62, z + .02), (r * .1, z + .02)], "TK_Black", (c[0], c[1], 0), 20)
    b.tube([(c[0], c[1], c[2] + h / 2), (c[0], c[1], c[2] + h / 2 + .16)], .005, "TK_Black", 6)


def noren(b, y0, y1, ztop, face, x=.1, drop=.62):
    R, n = rects()[face], 4
    b.tube([(x, y0 - .08, ztop + .02), (x, y1 + .08, ztop + .02)], .014, "TK_WoodLight", 8)
    w = (y1 - y0) / n
    for i in range(n):
        a, ph = y0 + i * w + .008, i * 1.7
        u0, u1 = R[0] + (R[2] - R[0]) * i / n, R[0] + (R[2] - R[0]) * (i + 1) / n
        b.grid(14, 8, lambda u, v: (x + (1 - v) * (.03 * math.sin(u * 7 + ph) + .025 * math.sin(ph)), a + u * (w - .016), ztop - drop + v * drop),
               "TK_Noren", uv=(u0, R[1], u1, R[3]))


def stool(b, x, y, top="TK_RedPaint"):
    b.lathe([(.0, .66), (.15, .66), (.165, .69), (.16, .73), (.0, .74)], top, (x, y, 0), 20)
    b.tube([(x, y, .02), (x, y, .66)], .022, "TK_Alu", 10)
    b.lathe([(.17, 0), (.165, .02), (.02, .035)], "TK_Alu", (x, y, 0), 20)


def fascia(b, w, z0, z1, face, d=.16, lit=True):
    b.box((0, .06, z0), (d, w - .06, z1), "TK_AluDark", .008)
    R = rects()[face]
    cy, hw, x = w / 2, min(w / 2 - .1, (z1 - z0 - .06) * R[4] / 2), d + .004
    hh = hw / R[4]
    zc = (z0 + z1) / 2
    b.quad((x, cy - hw, zc - hh), (x, cy + hw, zc - hh), (x, cy + hw, zc + hh), (x, cy - hw, zc + hh), "TK_Sign" if lit else "TK_Print", R)


def poster(b, y, z, h, face, x=.012, mat="TK_Print"):
    R = rects()[face]
    w = h * R[4]
    b.quad((x, y, z), (x, y + w, z), (x, y + w, z + h), (x, y, z + h), mat, R)


def shop(kind, w, h, seed, sign, D=4.5):
    """Ground-floor unit with a furnished interior, D metres deep."""
    b, rnd = B(), random.Random(seed)
    head = min(2.45, h - .8)
    lit = kind != "shutter"
    b.box((-.25, 0, head + .12), (0, w, h), "TK_W_plaster", 0)
    for y in (0, w - .12):
        b.box((-.25, y, 0), (.02, y + .12, h), "TK_W_plaster", .006)
    white = kind in ("drug", "flower")
    inner = "TK_InnerWhite" if white else "TK_Inner"
    if lit:
        b.box((-D - .1, .1, 0), (-D, w - .1, h), inner, 0)
        for y in (.08, w - .1):
            b.box((-D, y, 0), (-.25, y + .02, h), inner, 0)
        b.box((-D, .1, head + .35), (-.25, w - .1, head + .4), inner, 0)
        b.box((-D, .1, -.02), (0, w - .1, .03), "TK_Paving2", 0)
    tube = "TK_TubeCool" if white else "TK_TubeWarm"
    rp = lambda: f"p{rnd.randrange(10)}"
    if kind == "drug":
        for i in range(int((w - .9) / 1.3) + 1):
            y = .8 + i * 1.3
            b.box((-D + .4, y - .06, head + .3), (-.5, y + .06, head + .345), tube, .004)
        shelf_unit(b, rnd, -D + .45, .2, w - .2, n=6)
        for y in (.15, w - .55):
            shelf_unit(b, rnd, -.75, y, y + .4, n=5)
        for x in (-1.35, -2.6):
            shelf_unit(b, rnd, x, w * .3, w * .85, n=4, dz=.33)
        for i in range(3):  # pavement dump bins under the eave
            y = .25 + i * (w - .8) / 2.6
            b.box((.15, y, .0), (.6, y + .62, .55), "TK_White", .01)
            for q in range(3):
                packs(b, rnd, .58 - q * .13, y + .03, y + .6, .55 + q * .02, .1, (.07, .16))
        sliding(b, .14, w * .28, .04, head, -.12, "TK_Alu", 2)
        for i in range(4):
            poster(b, w * .3 + i * .5, 1.3 + (i % 2) * .3, .55, rp(), -.1)
    elif kind in ("izakaya", "ramen", "bar"):
        for i in range(3):
            y = w * (i + .5) / 3
            z = head + .12
            b.lathe([(.02, z), (.13, z - .10), (.135, z - .12), (.12, z - .115), (.02, z - .02)], "TK_Black", (-1.4, y, 0), 20)
            b.lathe([(.0, z - .13), (.05, z - .12), (.055, z - .09), (.02, z - .05)], "TK_LampWarm", (-1.4, y, 0), 14)
            b.tube([(-1.4, y, z), (-1.4, y, head + .36)], .004, "TK_Black", 6)
        b.box((-D + 1.0, .3, head + .28), (-D + 1.1, w - .3, head + .33), tube, .004)
        b.box((-2.5, .25, 0), (-2.0, w - .5, 1.0), "TK_Wood", .01)
        b.box((-2.6, .25, 1.0), (-1.9, w - .5, 1.05), "TK_WoodLight", .012)
        for i in range(int((w - 1) / .62)):
            stool(b, -1.6, .55 + i * .62)
        shelf_unit(b, rnd, -D + .4, .3, w - .4, .95, 4, .36, .3, "TK_Wood")
        packs(b, rnd, -2.15, .4, w - .7, 1.05, .1, (.09, .2))
        for i in range(int((w - .6) / .24)):  # menu strips above the counter
            poster(b, .3 + i * .24, head - .28, .3, rp(), -D + 1.05)
        if kind == "izakaya":  # timber lattice doors either side of the noren
            for i in range(int((w - .3) / .085)):
                y = .16 + i * .085
                if w * .36 < y < w * .64 or y > w - .16:
                    continue
                b.box((-.13, y, .5), (-.1, y + .024, head), "TK_Wood", .003)
            for a, c in ((.14, w * .36), (w * .64, w - .14)):
                b.box((-.14, a, .03), (-.09, c, .5), "TK_Wood", .006)
                for z in (1.1, 1.75):
                    b.box((-.135, a, z), (-.095, c, z + .035), "TK_Wood", .003)
                b.quad((-.15, a, .5), (-.15, c, .5), (-.15, c, head), (-.15, a, head), "TK_GlassFrost")
            noren(b, w * .36, w * .64, head - .02, "n1", .04, .7)
        else:
            sliding(b, .14, w * .6, .04, head, -.12, "TK_AluDark", 3, 1.0)
            noren(b, w * .1, w * .72, head - .02, "n0" if kind == "ramen" else "n2", .05, .55)
            b.box((-.14, w * .6, 0), (-.06, w - .12, head), "TK_Wood", .006)
            for i in range(3):
                poster(b, w * .63 + i * .32, 1.0, .5, rp(), -.05)
        n = max(3, int(w / .75))
        for i in range(n):
            lantern(b, (.45, .45 + i * (w - .9) / (n - 1), head + .02), face=("l1" if i % 3 == 1 and sign == "h03" else "l0") if kind in ("izakaya", "bar") else "l3")
        b.box((.3, w - .75, 0), (.34, w - .3, .95), "TK_Wood", .008)  # menu board
        poster(b, w - .72, .2, .56, f"p{rnd.randrange(0, 5) * 2 + 1}", .345)
    elif kind in ("books", "cafe", "flower"):
        for i in range(3):
            y = w * (i + .5) / 3
            b.box((-3.8, y - .05, head + .28), (-.6, y + .05, head + .34), tube, .004)
        if kind == "books":
            for x in (-.95, -2.3, -D + .4):
                shelf_unit(b, rnd, x, .3 if x < -1 else w * .5, w - .3, n=6, dz=.33, mat="TK_Wood")
        elif kind == "cafe":
            for i in range(int(w / 1.3)):
                y = .8 + i * 1.3
                b.lathe([(.0, .72), (.33, .72), (.33, .75), (.0, .75)], "TK_WoodLight", (-1.1, y, 0), 24)
                b.tube([(-1.1, y, 0), (-1.1, y, .72)], .025, "TK_Black", 8)
                stool(b, -.6, y, "TK_Wood")
                stool(b, -1.65, y, "TK_Wood")
            shelf_unit(b, rnd, -D + .4, w * .36, w * .78, .95, 4, .36, .3, "TK_Wood")
            b.box((-D, .12, 0), (-D + .03, w - .12, 1.05), "TK_Wood", .004)
            for i in range(3):  # low pendants and small prints: the room behind the glass
                y = w * (.36 + .22 * i)
                b.lathe([(.03, 1.98), (.17, 1.80), (.175, 1.78), (.03, 1.96)], "TK_Black", (-1.1, y, 0), 24)
                b.lathe([(0, 1.79), (.045, 1.80), (.05, 1.84), (0, 1.88)], "TK_LampWarm", (-1.1, y, 0), 14)
                b.tube([(-1.1, y, 1.97), (-1.1, y, head + .36)], .004, "TK_Black", 6)
                if i != 1:
                    poster(b, y - .5, 1.35, .42, rp(), -D + .035)
        else:
            flowers(b, rnd, w)
        sliding(b, .14, w * .3, .04, head, -.12, "TK_AluDark", 1, 1.0)
        b.box((-.18, w * .3, 0), (-.02, w - .12, .45), "TK_Brick2", .006)
        sliding(b, w * .3, w - .12, .45, head, -.12, "TK_AluDark", 2)
        for i in range(2):
            poster(b, w * .4 + i * 1.7, .62, .3, rp(), -.08)
    elif kind == "shutter":
        shutter(b, w, head, seed, sign, rp)
    elif kind == "lobby":  # stair entrance to the tenants above
        b.box((-.2, w * .5, 0), (-.02, w - .1, head + .15), "TK_W_mosaic", .006)
        for i in range(12):
            b.box((-.8 - i * .27, .12, 0), (-.5 - i * .27, w * .5, .19 * (i + 1)), "TK_Paving", .006)
        b.tube([(-.4, .2, .95), (-3.6, .2, 3.2)], .02, "TK_Alu", 8)
        b.box((-2.2, .12, head + .1), (-.4, .2, head + .16), "TK_TubeCool", .004)
        for i in range(4):
            for j in range(3):
                y = w * .56 + j * .3
                b.box((-.02, y, 1.0 + i * .17), (.01, y + .28, 1.155 + i * .17), "TK_Alu", .004)
        poster(b, w * .62, 1.8, .75, "d1", .006, "TK_SignDim")
    b.box((-.12, .1, -.01), (.1, w - .1, .035), "TK_Kerb", .008)
    if kind in ("izakaya", "ramen", "bar", "flower", "books"):  # fabric awning
        n, zt, dp = int(w * 6), head + .5, .95
        b.grid(n, 1, lambda u, v: (.05 + dp * (1 - v), .1 + (w - .2) * u, zt - .33 * (1 - v)), "TK_Awning")
        b.grid(n, 1, lambda u, v: (.05 + dp + .004 * math.sin(u * 40), .1 + (w - .2) * u, zt - .33 - .17 * (1 - v)), "TK_Awning")
        for y in (.12, w / 2, w - .12):
            b.tube([(.03, y, zt - .33), (.05 + dp, y, zt - .335)], .011, "TK_Alu", 6)
        z0 = head + .52
    else:  # flat eave with recessed downlights
        b.box((0, 0, head + .13), (.85, w, head + .22), "TK_AluDark", .008)
        n = max(2, int(w / 1.4))
        for i in range(n if lit else 0):
            b.lathe([(.0, head + .125), (.055, head + .1255), (.06, head + .13)], "TK_LampCool" if white else "TK_LampWarm", (.5, (i + .5) * w / n, 0), 14)
        z0 = head + .24
    if sign and h - z0 > .35:
        fascia(b, w, z0, min(h - .04, z0 + .8), sign, lit=lit)
    b.tube([(.05, w - .06, 0), (.05, w - .06, h)], .045, "TK_Beige", 10, False)
    return b


def shutter(b, w, head, seed, sign, rp):
    """A shop closed for the night: ribbed curtain in guide rails, sometimes stopped short over a lit floor, painted name, lock,
    notices, a wall lamp and whatever stays outside."""
    q = random.Random(seed * 31 + 5)
    kind = seed % 3
    gap = (0., .42, 0.)[kind]
    n = int((w - .24) / 1.35) or 1
    bays = [(.12 + (w - .24) * i / n, .12 + (w - .24) * (i + 1) / n) for i in range(n)]
    for i, (a, c) in enumerate(bays):
        g = gap if i == 0 else 0.
        m = int((head + .12 - g) / .075)
        for k in range(m):                                  # interlocking slats: a rounded rib each
            z = g + .06 + k * .075
            b.add([(x, y, z + dz) for y in (a + .03, c - .03) for x, dz in ((-.085, 0.), (-.066, .02), (-.064, .05), (-.085, .073))],
                  [(0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3)], "TK_Shutter")
        b.box((-.10, a + .03, g), (-.045, c - .03, g + .065), "TK_Galv", .006)
        b.box((-.045, (a + c) / 2 - .06, g + .015), (-.02, (a + c) / 2 + .06, g + .045), "TK_Stainless", .004)
        for y in (a, c):
            b.box((-.12, y - .03, 0), (-.03, y + .03, head + .12), "TK_Alu", .004)
        if g:                                               # someone still cleaning up inside
            b.box((-2.4, a, -.02), (-.1, c, .03), "TK_Paving2", 0)
            b.box((-2.4, a, 0), (-2.35, c, 1.), "TK_Inner", 0)
            b.box((-1.3, a + .2, .9), (-1.2, c - .2, .93), "TK_LampWarm", 0)
            for y in (a + .3, c - .5):
                b.tube([(-.9, y, 0), (-.9, y, .8)], .02, "TK_Black", 6)
    b.box((-.15, .1, head - .1), (.14, w - .1, head + .2), "TK_Galv", .02)
    if sign:                                                # the shop's own graphic, faded on the slats
        R = rects()[sign]; sw = min(w * .55, 2.4); sh = sw / R[4]
        b.quad((-.058, w / 2 - sw / 2, 1.5), (-.058, w / 2 + sw / 2, 1.5), (-.058, w / 2 + sw / 2, 1.5 + sh), (-.058, w / 2 - sw / 2, 1.5 + sh), "TK_Print", R)
    for i in range(q.randint(2, 4)):
        poster(b, q.uniform(.3, w - .7), q.uniform(1.0, 1.5), q.uniform(.21, .42), rp(), -.05)
    b.box((.0, w - .34, 1.2), (.09, w - .12, 1.55), "TK_Beige", .01)
    b.tube([(.03, w - .23, 1.55), (.03, w - .23, head + .5)], .012, "TK_Galv", 6)
    y = w * q.uniform(.2, .4)                              # bulkhead lamp over the shutter
    b.tube([(.05, y, head + .42), (.26, y, head + .46), (.30, y, head + .40)], .012, "TK_Black", 6)
    b.lathe([(.02, head + .40), (.11, head + .34), (.115, head + .32), (.03, head + .37)], "TK_AluDark", (.30, y, 0), 16)
    b.lathe([(0, head + .30), (.04, head + .32), (.03, head + .36)], "TK_OfficeLamp", (.30, y, 0), 10)
    y = .3
    while y < w - .8:                                      # crates, drums, a planter, folded signs
        t = q.random()
        if t < .3:
            for k in range(q.randint(1, 4)):
                z, c = k * .31, q.choice(("TK_RedPaint", "TK_Orange", "TK_TrainStripe"))
                b.box((.06, y, z), (.42, y + .5, z + .30), c, .012)
                for h in (.08, .17):
                    b.box((.421, y + .05, z + h), (.425, y + .45, z + h + .05), "TK_Black", 0)
            y += .6
        elif t < .45:
            b.lathe([(.17, 0), (.2, .5), (.21, .52), (.19, .55), (.05, .6), (0, .6)], q.choice(("TK_Leaf", "TK_Beige", "TK_Galv")), (.3, y + .22, 0), 18)
            y += .55
        elif t < .6:
            b.box((.08, y, .0), (.34, y + .65, .22), "TK_Brick2", .012)
            for k in range(22):
                a, h = q.uniform(0, 6.28), q.uniform(.2, .55)
                yy = y + .06 + .53 * k / 22
                b.tube([(.21, yy, .2), (.21 + .13 * math.cos(a), yy + .11 * math.sin(a), .2 + h)], [.004, .016], "TK_Leaf", 5)
            y += .8
        else:
            y += q.uniform(.3, .9)


def flowers(b, rnd, w):
    for _ in range(26):
        x, y, r, hh = rnd.uniform(-1.8, .5), rnd.uniform(.3, w - .3), rnd.uniform(.08, .16), rnd.uniform(.2, .45)
        b.lathe([(r * .75, 0), (r, hh), (r * .9, hh)], rnd.choice(["TK_White", "TK_Galv", "TK_Orange"]), (x, y, 0), 14)
        for _ in range(16):
            a, t = rnd.uniform(0, 6.28), rnd.uniform(.2, 1.)
            p = Vector((x, y, hh))
            q = p + Vector((math.cos(a) * t * .28, math.sin(a) * t * .28, rnd.uniform(.15, .5)))
            s, mid = Vector((-math.sin(a), math.cos(a), 0)) * .035, p.lerp(q, .6) + Vector((0, 0, .06))
            b.add([p, mid - s, q, mid + s], [(0, 1, 2, 3)], "TK_Leaf")
            if t > .75:
                b.lathe([(0, q.z - .03), (.04, q.z), (.03, q.z + .025), (0, q.z + .03)], rnd.choice(["TK_RedPaint", "TK_White", "TK_Tactile"]), (q.x, q.y, 0), 7)


def blade(face, w=.72, t=.24, dim=False):
    """Projecting illuminated sign: faces look up and down the street, bracket on the wall side."""
    b, R = B(), rects()[face]
    h, m = w / R[4], "TK_SignDim" if dim else "TK_Sign"
    b.box((.22, -t / 2, 0), (.27 + w, t / 2, h + .05), "TK_AluDark", .012)
    x0, x1, z0, z1, y = .245, .245 + w, .025, h + .025, t / 2 + .003
    b.quad((x0, -y, z0), (x1, -y, z0), (x1, -y, z1), (x0, -y, z1), m, R)
    b.quad((x1, y, z0), (x0, y, z0), (x0, y, z1), (x1, y, z1), m, R)
    for z in (h * .15, h * .85):
        b.box((0, -.03, z - .03), (.25, .03, z + .03), "TK_Galv")
        b.box((-.01, -.09, z - .1), (.012, .09, z + .1), "TK_Galv")
    b.tube([(.1, .02, h * .85), (.06, .05, h * .5), (.03, .06, h * .2)], .008, "TK_Rubber", 6)
    return b, h


def rooftop(b, rnd, w, d, z):
    """Parapet, stair head, water tank and aerial (front face x=0, depth to -d)."""
    for lo, hi in (((-.2, 0, z), (0, w, z + .9)), ((-d, 0, z), (-d + .2, w, z + .9)), ((-d, 0, z), (0, .2, z + .9)), ((-d, w - .2, z), (0, w, z + .9))):
        b.box(lo, hi, "TK_W_plaster", 0)
    b.box((-.26, -.03, z + .9), (.05, w + .03, z + .97), "TK_Alu", .01)
    px, py = -d * .55, w * rnd.uniform(.25, .4)
    b.box((px - 1.6, py - 1.2, z), (px + 1.0, py + 1.2, z + 2.4), "TK_W_plaster", .02)
    if rnd.random() < .6:
        cx, cy, q0 = -1.6, w * .72, z + 1.5
        for sx in (-.7, .7):
            for sy in (-.7, .7):
                b.box((cx + sx - .04, cy + sy - .04, z), (cx + sx + .04, cy + sy + .04, q0), "TK_Galv")
        prof = [(.0, q0), (.95, q0), (1., q0 + .05)]
        for q in range(4):
            u = q0 + .25 + q * .36
            prof += [(1., u), (1.025, u + .02), (1.025, u + .06), (1., u + .08)]
        b.lathe(prof + [(1., q0 + 1.6), (.9, q0 + 1.75), (.2, q0 + 1.95), (0, q0 + 1.97)], "TK_Beige", (cx, cy, 0), 28)
    ax, ay = -rnd.uniform(1., 3.), w * .15
    b.tube([(ax, ay, z), (ax, ay, z + 4.2)], .025, "TK_Galv", 6)
    for i in range(7):
        x = ax - .5 + i * .16
        b.tube([(x, ay - .45 + i * .03, z + 3.8), (x, ay + .45 - i * .03, z + 3.8)], .007, "TK_Galv", 5)
    b.tube([(ax - .6, ay, z + 3.8), (ax + .6, ay, z + 3.8)], .012, "TK_Galv", 5)


MODS = {}


VARIED = ("curtain", "half", "small", "ribbon", "window", "tall", "grille")


def mod(kind, key=""):
    """Storey module; key (plot, floor, bay) picks one of four furnishings without touching the layout's random stream."""
    v = random.Random("mod" + key).randrange(4) if key and (kind in VARIED or kind.startswith("bal_")) else 0
    if (kind, v) not in MODS:
        MODS[kind, v] = (m_balcony(kind[4:], v=v) if kind.startswith("bal_") else m_blank() if kind == "blank" else m_window(kind, v=v)).mesh(f"TK_mod_{kind}_{v}")
    return MODS[kind, v]


STYLES = {"office": ["ribbon"] * 4 + ["half"], "mansion": ["bal_panel", "bal_bars", "bal_frost"],
          "zakkyo": ["window", "curtain", "half", "grille", "tall"], "old": ["grille", "curtain", "half", "small"]}
SIGN_KIND = {"v00": "sign_crimson", "v01": "sign_warm", "v14": "sign_crimson", "v13": "sign_turquoise", "v05": "sign_turquoise", "v09": "sign_turquoise"}


def rewall(o, wall):
    for sl in o.material_slots:
        if sl.material.name == "TK_W_plaster":
            sl.link = "OBJECT"
            sl.material = M(wall)


def building(coll, rnd, name, at, rot, w, floors, d=9., wall="TK_W_plaster", style="zakkyo", shops=(("izakaya", 1., "h00"),),
             gf=3.7, blades=(), sides=(None, None), detail=True, corner=None, D=4.5):
    """One plot. at = ground point of the frontage's local origin; rot turns outward +X to the street.
    sides = first exposed storey of the y=0 and y=w flanks (None = hidden by a neighbour).
    corner = (flank index, [(kind, width m, sign)], [(graphic face, width, storey)]): shopfronts and wall signs on a side-road flank.
    shops = [(kind, width fraction, sign face)], blades = [(face, y, width)] stacked upward when they share y."""
    T = Matrix.Translation(at) @ Matrix.Rotation(rot, 4, "Z")
    P = lambda x, y, z: T @ Vector((x, y, z))
    heroes = [k[5:] for k, *_ in (*shops, *(corner[1] if corner else ())) if k.startswith("hero:")]    # stocked shops of World/stores.py
    if heroes:
        import hero
        gf = max(hero.top(k) for k in heroes)
    H = gf + floors * FH
    y = 0.
    for k, (kind, frac, sign) in enumerate(shops):
        sw = w * frac
        if kind.startswith("hero:"):
            hero.store(kind[5:], P(0, y + sw / 2, 0), rot); y += sw
            continue
        rewall(shop(kind, sw, gf, rnd.randrange(10 ** 6), sign, D).obj(f"TK_shop_{name}_{k}", coll, P(0, y, 0), rot), wall)
        if kind not in ("shutter", "lobby"):
            lamp(coll, f"shop_{name}_{k}", "shop", P(.1, y + sw / 2, 1.9), (sw * .8, 1.4), T.to_3x3() @ Vector((1, 0, -.75)))
        y += sw
    n, kinds = max(1, round(w / BW)), STYLES[style]
    sy = w / (n * BW)
    col_kind = [rnd.choice(kinds) for _ in range(n)]
    for f in range(floors):
        fk = rnd.choice(kinds)
        for i in range(n):
            kd = fk if style in ("office", "mansion") else (col_kind[i] if rnd.random() < .7 else rnd.choice(kinds))
            if style == "zakkyo" and i == n - 1 and n > 2:
                kd = "small"
            inst(mod(kd, f"{name}|{f}|{i}"), f"TK_w_{name}", coll, P(0, i * BW * sy, gf + f * FH), rot, (1, sy, 1), {0: wall})
            if detail and rnd.random() < (.5 if style == "mansion" else .3):
                bal = kd.startswith("bal_")
                q = P(.38 if bal else .24, (i + .72) * BW * sy, gf + f * FH + (.03 if bal else .1))
                place("exterior_aircon_unit", coll, q, rot + math.pi / 2, pick=[rnd.randrange(2)])
    b = B()  # flanks, slab, back wall, string courses
    for yy, t, ex in ((0, .12, sides[0]), (w, -.12, sides[1])):
        b.box((-d, yy, gf if corner and corner[0] == (yy > 0) else 0), (-.2, yy + t, H if ex is None else gf + ex * FH), "TK_W_plaster", 0)
    b.box((-d, .1, H - .1), (-.02, w - .1, H), "TK_W_plaster", 0)
    b.box((-d, 0, 0), (-d + .1, w, H), "TK_W_plaster", 0)
    if heroes:
        b.box((-d, .1, gf - .06), (-.02, w - .1, gf), "TK_W_plaster", 0)
    for f in range(floors):
        z = gf + f * FH
        b.box((-.02, 0, z - .06), (.045, w, z + .06), "TK_W_plaster", .008)
    r3 = random.Random(name)  # own stream, so the plots themselves stay as designed
    for f in range(floors):  # telephone and power drops looped along the courses, tapped by risers and junction boxes
        z = gf + f * FH + r3.uniform(-.25, .12)
        for q in range(r3.randint(1, 3)):
            y0, y1 = sorted((r3.uniform(.1, w - .1), r3.uniform(.1, w - .1)))
            if y1 - y0 > 1.:
                b.tube(sag((.07 + .02 * q, y0, z), (.07 + .02 * q, y1, z + r3.uniform(-.1, .1)), r3.uniform(.04, .22)), .009, "TK_Rubber", 5, False)
        yy = r3.uniform(.4, w - .5)
        b.box((.0, yy, z - .42), (.1, yy + r3.uniform(.14, .3), z - .14), r3.choice(["TK_Beige", "TK_Galv"]), .006)
        b.tube([(.03, yy + .06, z - .42), (.03, yy + .06, z - r3.uniform(.9, 2.6))], .014, "TK_Galv", 6, False)
    rooftop(b, rnd, w, d, H)
    b.tube([(.04, .1, 0), (.04, .1, H + .3)], .05, "TK_Beige", 10, False)
    b.tube([(.04, .24, gf), (.04, .24, H - 1)], .018, "TK_Rubber", 6, False)
    b.box((0, .3, gf - .5), (.16, .62, gf - .06), "TK_Beige", .012)
    flank = "TK_W_plaster" if wall == "TK_W_tilebrown" else wall
    rewall(b.obj(f"TK_body_{name}", coll, P(0, 0, 0), rot), flank)
    nb = round((d - .2) / BW)
    sb = (d - .2) / (nb * BW)
    for s in (0, 1):  # exposed flanks: risers, bathroom windows, a few lit rooms
        if sides[s] is None:
            continue
        r2 = rot + (math.pi / 2 if s else -math.pi / 2)
        cr = corner and corner[0] == s
        if cr:
            x, out = -D - .25 if heroes else -1.5, T.to_3x3() @ Vector((0, 1 if s else -1, 0))
            yf = w if s else 0.
            c = B()
            c.box((x, yf - .12 if s else 0, 0), (-.2, yf if s else .12, gf), "TK_W_plaster", 0)
            for k, (kind, sw, sign) in enumerate(corner[1]):
                if kind.startswith("hero:"):
                    hero.store(kind[5:], P(x - sw / 2, yf, 0), r2); x -= sw
                    continue
                rewall(shop(kind, sw, gf, 77 + k, sign, 2.1).obj(f"TK_corner_{name}_{k}", coll, P(x if s else x - sw, yf, 0), r2), flank)
                lamp(coll, f"corner_{name}_{k}", "shop", P(x - sw / 2, yf, 1.9) + out * .15, (sw * .8, 1.4), out + Vector((0, 0, -.6)))
                x -= sw
            c.box((-d, yf - .12 if s else 0, 0), (x, yf if s else .12, gf), "TK_W_plaster", 0)
            rewall(c.obj(f"TK_cornerwall_{name}", coll, P(0, 0, 0), rot), flank)
            for face, gw, fl in corner[2]:
                q = B(); R = rects()[face]; gh = gw / R[4]
                q.box((0, 0, 0), (.16, gw, gh), "TK_AluDark", .015)
                q.quad((.164, .04, .04), (.164, gw - .04, .04), (.164, gw - .04, gh - .04), (.164, .04, gh - .04), "TK_Sign", R)
                q.obj(f"TK_wallsign_{name}_{face}", coll, P(-1.0 if s else -1.0 - gw, yf, gf + fl * FH + .35) + out * .26, r2)
        col = [rnd.choice(["curtain", "window", "half", "small", "tall"] if cr else ["small", "pipes", "small", "half", "curtain", "blank"]) for _ in range(nb)]
        for f in range(sides[s], floors):
            for i in range(nb):
                kd = col[i] if rnd.random() < .85 else "small"
                x = -.2 - i * BW * sb if s else -.2 - (i + 1) * BW * sb
                inst(mod(kd, f"{name}|{s}|{f}|{i}"), f"TK_fw_{name}", coll, P(x, w if s else 0, gf + f * FH), r2, (1, sb, 1), {0: flank})
                if detail and kd in ("half", "curtain", "window") and rnd.random() < (.8 if cr else .5):
                    q = P(x + (-1.45 if s else 1.45) * sb, w + .24 if s else -.24, gf + f * FH + .1)
                    place("exterior_aircon_unit", coll, q, r2 + math.pi / 2, pick=[rnd.randrange(2)])
    top = {}
    for face, yy, bw in blades:
        z = top.get(yy, gf + .25)
        s, h = blade(face, bw)
        s.obj(f"TK_blade_{name}_{face}", coll, P(0, yy, z), rot)
        lamp(coll, f"sign_{name}_{face}", SIGN_KIND.get(face, "sign_warm"), P(.22 + bw / 2, yy + (.2 if rot else -.2), z + h / 2), (bw, h), (0, -1, -.3))
        top[yy] = z + h + .3
    return H
