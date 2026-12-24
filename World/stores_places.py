"""Miami, Dubai, Amalfi, Nocturne, Alps and Norway hero stores. Same frame as stores_shops.py: front on y=0, pavement at y<0."""
import math

from stores import ALU, BLACK, BRASS, C, CHROME, DARK, F, GREY, OAK, OFF, PINE, STEEL, TUBE, WALNUT, WHITE, shop
from stores_fit import (bench, bin_, cased, chair, counter, fill, fridge, gondola, magrack, panels, pendants, planter, produce, rail, sandwich, setting, shelves, stool, table, till, tracks, umbrella)
from stores_shops import awning, front, lightbox, neon, poster, room, soffit, steam

PI = math.pi
LIME = C(238, 230, 212, rough=.85, k="out")                                # limewashed plaster


def globe(z, r, wave=0.0, n=14):
    """Smooth ball profile for lathe, optionally with soft ripples."""
    return [(max(0.0, r * math.sin(t) * (1 + wave * math.sin(9 * t))) if 0 < i < n else 0, z - r * math.cos(t)) for i, t in enumerate([PI * k / n for k in range(n + 1)])]


def terrace(f, spots, seat, frame, top=C(226, 224, 218, rough=.25), cloth=None, r=.34, square=False, kind="cafe", busy=2):
    """Tables with two or four chairs, half of them in use. spots: [(x, y, chairs)]."""
    g = f.rng
    for i, (x, y, n) in enumerate(spots):
        f.fit(table(r, .74, top, frame, square, cloth), x, y)
        for q in range(n):
            a = q * 2 * PI / n + (PI / 2 if n == 2 else PI / 4) + g.uniform(-.12, .12)
            R = r + .33 + g.uniform(-.05, .12)
            f.fit(chair(frame, seat, kind), x + R * math.cos(a), y + R * math.sin(a), 0, a - PI / 2 + PI + PI + g.uniform(-.15, .15))
        if i % 3 != 2:
            setting(f, x, y, .748, 2, .19, i % 2 == 0)
        else:
            f.box(x - .05, x + .05, y - .035, y + .035, .745, .775, C(238, 236, 230, rough=.8), .004)


# ---------------------------------------------------------------- Miami
@shop("hotel", 12.0, 7.0, 3.3)
def hotel(f, w, d, h):
    """Seafront hotel porch: raised terrazzo terrace under a deep canopy, lobby and bar behind."""
    room(f, w, d, h, C(224, 200, 186, rough=.10, k="terrazzo"), C(188, 226, 220, rough=.6), C(244, 240, 232))
    front(f, w, h, [("glass", 3.4), ("door", 1.2), ("door", 1.2), ("glass", 3.4)], 2.9, C(236, 232, 224, rough=.35), .5, C(244, 206, 190, rough=.7, k="out"), .15, transom=2.4)
    pink, white = C(244, 206, 190, rough=.7, k="out"), C(244, 240, 232, rough=.6, k="out")
    f.box(-w / 2, w / 2, -3.2, 0, 0, .30, C(214, 190, 176, rough=.2, k="terrazzo"), .02)
    f.box(-1.5, 1.5, -3.55, -3.15, 0, .15, C(214, 190, 176, rough=.2, k="terrazzo"), .01)
    f.box(-w / 2, w / 2, -3.3, 0, 3.05, 3.30, white, .03)
    for z in (3.10, 3.18, 3.25):
        f.box(-w / 2 - .01, w / 2 + .01, -3.33, -3.29, z, z + .025, C(60, 180, 180, rough=.4, k="out"), .004)
    for x in (-5.7, -2.1, 2.1, 5.7):
        f.lathe([(.16, .3), (.16, 3.05)], white, 24, (x, -3.0, 0))
        f.lathe([(.20, .30), (.20, .42), (.165, .45)], pink, 24, (x, -3.0, 0))
    for a, b in ((-5.55, -2.25), (2.25, 5.55)):                              # rail between the columns
        for z in (.62, .90, 1.18):
            f.tube([(a, -3.0, z), (b, -3.0, z)], .018, CHROME if z > 1 else C(60, 180, 180, rough=.4), 8)
    f.sign("hotel", 0, -3.12, 3.72, 4.0, emit=4.0)
    f.sign("hotel", 0, -3.10, 3.72, 4.0, emit=2.0)
    for x in (-1.7, 0, 1.7):
        f.box(x - .012, x + .012, -3.10, -3.07, 3.3, 3.75, STEEL)
    f.lamp(0, -3.35, 3.7, (1, .30, .55), 60, (4, .5), (0, -1, -.3), 170)
    f.lamp(0, -3.36, 3.05, (.15, .85, .8), 22, (11, .05), (0, -.6, -1), 170)
    sea = C(60, 150, 156, rough=.6)
    g = F(1)
    terrace(g, [(-4.7, -1.0, 2), (-3.0, -1.1, 2), (-4.0, -2.2, 4), (3.0, -1.0, 2), (4.8, -1.1, 2), (3.7, -2.2, 4)], C(222, 196, 150, rough=.7), C(190, 160, 116, rough=.6), kind="wicker", cloth=C(246, 244, 238, rough=.8), r=.38)
    f.fit(g, 0, 0, .30)
    for x, y, a, p in ((-4.72, -1.75, 0, "chat"), (3.65, -1.45, 0, "chat"), (4.85, -1.85, PI, "phone")):
        f.person(x, y, a, p, z=.30 - .36, bag="none")
    f.person(-1.9, -1.4, 1.3, "wait", z=.30, bag="none", hat="none")
    f.person(.4, -4.0, PI, "strap")
    for x in (-5.6, -.95 - .6, .95 + .6, 5.6):
        f.fit(planter(.28, .5, "ball", white, (.03, .10, .035), int(x * 9)), x, -.42 if abs(x) < 3 else -.35, .30)
    for x in (-4.0, 0, 4.0):                                                 # ceiling fans
        f.tube([(x, -1.6, 2.74), (x, -1.6, 3.05)], .02, white, 8)
        f.cyl(x, -1.6, 2.66, 2.76, .10, BRASS, 18)
        for i in range(5):
            a = i * 1.2566 + x
            f.beam((x + .1 * math.cos(a), -1.6 + .1 * math.sin(a), 2.71), (x + .68 * math.cos(a), -1.6 + .68 * math.sin(a), 2.71), .13, .012, C(190, 150, 100, k="wood"), (.15 * math.sin(a), -.15 * math.cos(a), 1))
    f.lamp(0, -1.5, 3.0, 2700, 170, (10, 1.5))
    f.fit(counter(3.4, 1.12, .6, C(230, 226, 216, rough=.1), C(60, 180, 180, rough=.4)), 3.2, 4.4, .02)       # bar
    f.fit(shelves(3.2, 2.3, .3, (1.0, 1.4, 1.8), ("wine", "beer"), 6, None, wood=True, light=True), 3.2, d - .45, .02)
    f.person(3.3, 5.6, 0, "wait", bag="none")
    for i in range(4):
        f.fit(stool(C(244, 206, 190, rough=.5), .76), 2.0 + i * .8, 4.0, .02)
    f.fit(counter(2.4, 1.1, .6, C(230, 226, 216, rough=.1), WALNUT), -3.0, 4.8, .02)
    f.person(-3.0, 5.9, 0, "wait", bag="none")
    f.lamp(0, 3.6, h - .1, 3000, 260, (10, 4))
    pendants(f, (2.2, 3.2, 4.2, -3.6, -2.4), 4.6, 2.2, 2700, 10, BRASS, .16, h)
    f.sign("h_menu", 2.35, -3.05, 1.25, .45, back=.03)


@shop("surf", 6.6, 7.0, 3.1)
def surf(f, w, d, h):
    room(f, w, d, h, C(196, 164, 120, rough=.5, k="wood"), C(244, 242, 234), C(240, 238, 230))
    front(f, w, h, [("glass", 2.4), ("open", 1.3), ("glass", 2.2)], 2.75, C(240, 238, 232, rough=.4), .25, C(120, 196, 200, rough=.65, k="out"), .3)
    f.box(-2.7, 2.7, -.12, -.07, 3.02, 3.98, C(250, 246, 236, rough=.6), .01)
    f.sign("surf", 0, -.124, 3.50, 5.2)
    for x in (-1.8, 0, 1.8):                                                 # gooseneck lamps
        f.tube([(x, -.08, 4.1), (x, -.35, 4.28), (x, -.62, 4.18), (x, -.66, 4.08)], .012, DARK, 8)
        f.lathe([(.12, 3.98), (.04, 4.08), (0, 4.10)], DARK, 18, (x, -.66, 0))
        f.lamp(x, -.62, 3.99, 3000, 26, (.16, .16), (0, .75, -1), 130)
    cols = [(.80, .76, .66), (.85, .42, .10), (.08, .42, .50), (.72, .10, .08), (.88, .72, .14), (.78, .76, .72), (.16, .32, .60)]
    for i in range(7):                                                       # boards: rack inside and three outside
        f.put("surfboard", -w / 2 + .42, 1.6 + i * .48, .06, PI / 2, 0, cols[i], (1, 1, 1.0 + .1 * (i % 3)), pitch=-.10)
        f.put("surfboard", -2.2 + i * .75, d - .35, .06, 0, 0, cols[(i * 3) % 7], (1, 1, 1.05), pitch=-.10)
    for i, x in enumerate((-2.95, 2.55, 2.98)):
        f.put("surfboard", x, -.34, 0, 0, 0, cols[(i * 2 + 1) % 7], (1, 1, 1.0 + .08 * i), pitch=-.13)
    warm = [(.80, .30, .22), (.10, .42, .48), (.82, .70, .30), (.78, .76, .70), (.10, .14, .30), (.85, .52, .48)]
    f.fit(rail(1.9, 1.45, 24, 1, warm), .2, 2.6, .02)
    f.fit(rail(1.9, 1.45, 24, 2, warm), .2, 4.0, .02)
    f.fit(rail(1.3, 1.45, 14, 3, warm), -1.55, -.62)
    for k, x in ((-1, -1.65), (1, 1.75)):                                    # windows: folded shirts, sun cream, hats, a cooler
        f.box(x - .95, x + .95, .25, .75, .3, .62, C(200, 164, 116, k="wood"), .006)
        for i in range(6):
            for z in range(4):
                f.box(x - .85 + i * .3, x - .62 + i * .3, .34, .62, .62 + z * .035, .652 + z * .035, C(*[(230, 120, 90), (80, 170, 176), (240, 214, 120), (240, 238, 230), (40, 60, 110)][(i + z // 2) % 5], rough=.8), .008)
        for i in range(5):
            f.tube([(x - .7 + i * .35, .5, .77), (x - .7 + i * .35, .5, 1.0)], .008, OAK, 6)
            f.lathe([(.17, 1.00), (.165, 1.012), (.09, 1.02), (.085, 1.10), (0, 1.12)], C(220, 190, 140, rough=.85), 20, (x - .7 + i * .35, .5, 0))
    f.fit(counter(1.8, 1.0, .6, OAK, C(120, 196, 200, rough=.5)), 2.35, 3.8, .02, -PI / 2)
    f.fit(till(), 2.4, 3.7, 1.02, -PI / 2)
    f.person(3.0, 3.8, PI / 2, "wait", bag="none")
    f.person(1.0, 1.9, .5, "look")
    f.fit(sandwich("su_rent", .6), 1.35, -.95, 0, .15)
    f.lamp(0, 3.4, h - .1, 3500, 300, (5, 5))
    tracks(f, 5.6, .5, h - .3, 7, (0, .3, -1), 3500, 12)
    neon(f, "n_open", 2.5, 2.4, .5)


def icecase(f, w, d, h, name, menu, floor, wall, trim, outer, awn):
    room(f, w, d, h, floor, wall, C(244, 242, 236))
    front(f, w, h, [("open", 3.0), ("glass", 1.2)], 2.6, trim, .28, outer, .4)
    awning(f, w - .3, 3.0, 1.35, .5, awn, None, .24, lamp=0)
    f.sign(name, 0, -.075, 3.52, w * .80, back=.02)
    for x in (-w * .28, w * .28):
        f.lamp(x, -.5, 4.0, 3000, 14, (.2, .2), (0, .8, -1), 130)
    f.fit(cased(2.9, 1.36, .95, "gelato", 2, trim, 7), -.45, .55, .02)
    f.box(-1.9, 1.0, .53, .56, .10, .80, C(250, 246, 240, rough=.25), .006)
    for i in range(12):                                                      # cones and cups on the case
        f.lathe([(0, 0), (.008, .0), (.032, .13), (.030, .13), (0, .02)], C(210, 160, 96, rough=.75), 10, (-1.75 + i * .055, 1.32, 1.39))
    for i in range(5):
        for z in range(8):
            f.lathe([(.034, 0), (.040, .02), (.038, .02)], C(*[(250, 250, 246), (244, 150, 160)][i % 2], rough=.5), 12, (.1 + i * .1, 1.34, 1.39 + z * .018))
    f.sign(menu, -.6, d - .125, 2.05, 1.9 if menu == "he_menu" else 1.0, emit=.8)
    f.fit(counter(3.4, .95, .5, STEEL, wall), -.6, d - .65, .02)
    f.lathe([(0, .95), (.16, .95), (.16, 1.35), (.10, 1.42), (0, 1.43)], STEEL, 20, (-1.6, d - .4, 0))
    f.box(-.4, .3, d - .60, d - .15, .97, 1.45, STEEL, .02)
    f.person(-.9, 2.0, 0, "look", bag="none")
    f.person(.35, 2.05, -.2, "wait", bag="none")
    f.lamp(0, 2.2, h - .1, 3500, 190, (3.8, 2.5))
    pendants(f, (-1.5, -.45, .6), .95, 1.98, 2700, 9, trim, .13, h)


@shop("icecream", 5.4, 5.0, 2.9)
def icecream(f, w, d, h):
    icecase(f, w, d, h, "helado", "he_menu", C(244, 236, 226, rough=.18, k="checker"), C(250, 206, 210, rough=.3, k="tile10"), C(60, 170, 170, rough=.35), C(250, 170, 186, rough=.6, k="out"), C(250, 246, 240, rough=.8, k="out"))
    f.fit(bench(1.3, C(60, 170, 170, rough=.4)), 1.75, -.55)
    f.person(-.9, -1.0, PI, "wait")
    f.person(-.25, -1.05, PI - .3, "chat", kind="child")
    f.fit(bin_(C(60, 170, 170, rough=.4)), 2.3, -1.2)
    neon(f, "n_open", 1.95, 2.2, .5)
    f.lamp(0, -.7, 2.6, 3500, 46, (4, .4))


@shop("ventanita", 5.6, 4.5, 2.9)
def ventanita(f, w, d, h):
    """Walk-up coffee window with a stainless shelf, menu boards on the wall, domino table."""
    room(f, w, d, h, C(190, 90, 70, rough=.3, k="tile"), C(240, 226, 190, rough=.3, k="tile10"), C(236, 232, 222))
    wall = C(250, 220, 140, rough=.75, k="out")
    front(f, w, h, [("wall", 1.1), ("open", 2.6), ("door", 1.0)], 2.45, C(20, 60, 120, rough=.4), .25, wall, .2, wall)
    awning(f, w - .3, 2.95, 1.2, .45, C(20, 60, 120, rough=.8, k="out"), None, .22)
    f.sign("ventanita", 0, -.075, 3.52, 4.6, back=.02)
    for x in (-1.5, 1.5):
        f.lamp(x, -.5, 4.0, 3000, 14, (.2, .2), (0, .8, -1), 130)
    x0, x1 = -1.45, 1.27
    f.box(x0, x1, .0, .55, 0, 1.05, wall, .008)
    f.box(x0 - .05, x1 + .05, -.38, .60, 1.05, 1.09, STEEL, .008)
    for i in range(3):                                                       # pastry warmer on the sill
        z = 1.12 + i * .16
        f.box(.25, 1.2, .08, .50, z - .01, z, STEEL)
        for q in range(8):
            f.put("croissant" if i == 1 else "bun", .33 + q * .115, .28, z, f.rng.uniform(-.3, .3), 0, (.55, .28, .09), .95)
    for x in (.25, 1.2):
        f.box(x - .012, x + .012, .06, .52, 1.09, 1.62, STEEL)
    f.box(.24, 1.21, .06, .52, 1.60, 1.63, STEEL)
    f.quad((.72, .06, 1.35), .95, .5, "vitrine")
    f.lamp(.72, .3, 1.58, 2700, 5, (.8, .3))
    for i in range(5):                                                       # little cups and a jug of water on the shelf
        f.put("cup", -1.2 + i * .13, -.18 + .05 * (i % 2), 1.09, 0, 0, (.80, .78, .74), .55)
    f.lathe([(0, 1.09), (.13, 1.09), (.13, 1.40), (.14, 1.42), (0, 1.44)], C(230, 120, 40, rough=.35), 20, (-.40, -.15, 0))
    f.box(-1.4, 1.2, d - .7, d - .15, .02, .95, STEEL, .01)
    f.box(-.9, .3, d - .65, d - .2, .95, 1.45, CHROME, .03)                    # espresso machine
    for x in (-.65, -.3, .05):
        f.cyl(x, d - .68, 1.10, 1.18, .035, STEEL, 12)
        f.tube([(x, d - .68, 1.12), (x, d - .86, 1.10)], .012, BLACK, 7)
    for i in range(10):
        f.put("cup", -.8 + i * .1, d - .42, 1.45, 0, 0, (.80, .78, .74), .6)
    f.sign("ve_menu", .1, d - .12, 2.15, 2.0, emit=.7)
    f.sign("ve_menu", -2.0, -.075, 1.72, .92, back=.02)
    f.person(-.5, 1.1, 0, "wait", bag="none", hat="none")
    f.person(-.6, 2.7, PI, "look", bag="none")
    for x, a, p in ((-1.0, PI, "coffee"), (.35, PI - .4, "coffee"), (1.0, PI + .7, "chat")):
        f.person(x, -.95, a, p)
    f.lamp(0, 2.0, h - .1, 4000, 190, (4, 2.5))
    f.lamp(-.1, -.6, 2.5, 3500, 40, (3, .4))
    f.fit(table(.36, .72, OAK, BLACK, True), -2.15, -1.5)
    for a in range(4):
        t = a * PI / 2
        f.fit(chair(C(20, 60, 120, rough=.45)), -2.15 + .62 * math.cos(t), -1.5 + .62 * math.sin(t), 0, t + PI / 2 + PI)
    for i in range(14):
        f.box(-2.34 + (i % 7) * .055, -2.30 + (i % 7) * .055, -1.55 + (i // 7) * .09, -1.48 + (i // 7) * .09, .722, .732, C(248, 246, 238, rough=.3), .002)


# ---------------------------------------------------------------- Dubai
STONE = C(206, 192, 170, rough=.16, k="tile")


@shop("showroom", 17.0, 10.0, 5.0)
def showroom(f, w, d, h, cars=(("wedge", "orange"), ("hyper", "graphite"), ("gt", "white"))):
    """Full-height glass box with original supercars from World/supercars.py on a polished floor."""
    room(f, w, d, h, C(222, 218, 210, rough=.05, k="tile"), C(34, 34, 36, rough=.35), C(28, 28, 30, rough=.5))
    front(f, w, h, [("glass", 6), ("auto", 2.2), ("glass", 6)], 4.9, BLACK, .35, C(44, 44, 48, rough=.2, k="out"), .08)
    f.sign("cars", 0, -.09, 5.62, 9.5, emit=2.6)
    for i, (des, col) in enumerate(cars):
        x = (-5.0, .9, 5.6)[i % 3]
        y = (4.0, 6.4, 3.8)[i % 3]
        f.lathe([(0, .02), (2.75, .02), (2.75, .08), (2.72, .09), (0, .09)], C(60, 60, 62, rough=.12), 64, (x, y, 0)) if i == 1 else None
        f.extra.append(("car", (x, y, .09 if i == 1 else .02), (.55, -.35, -.6)[i % 3], dict(design=des, colour=col, seed=i)))
    for i in range(3):                                                       # hexagonal light grid over the cars
        for j in range(5):
            cx, cy = -6.4 + j * 3.2 + (i % 2) * 1.6, 2.2 + i * 2.7
            p = [(cx + 1.55 * math.cos(t * PI / 3 + PI / 6), cy + 1.55 * math.sin(t * PI / 3 + PI / 6), h - .12) for t in range(7)]
            for a, b in zip(p, p[1:]):
                if max(abs(a[0]), abs(b[0])) < w / 2 - .1 and max(a[1], b[1]) < d and min(a[1], b[1]) > .3:
                    f.beam(a, b, .07, .03, C(246, 250, 255, emit=16))
    f.lamp(-4, 4.5, h - .2, 5000, 620, (6, 5))
    f.lamp(4, 4.5, h - .2, 5000, 620, (6, 5))
    f.box(-7.5, 7.5, d - .16, d - .1, 1.2, 1.24, C(255, 214, 160, emit=8))
    f.box(-3.2, 3.2, d - .5, d - .15, .02, 3.6, C(90, 62, 42, rough=.35, k="woodz"), .01)
    f.fit(counter(2.6, 1.0, .7, C(230, 226, 218, rough=.08), C(40, 40, 42, rough=.2)), -1.6, d - 2.0, .02)
    f.person(-1.7, d - .9, 0, "wait", bag="none")
    for x in (-7.2, -6.3):
        f.box(x - .38, x + .38, d - 1.5, d - .75, .1, .42, C(170, 128, 84, rough=.5), .06)
        f.box(x - .38, x + .38, d - .95, d - .72, .30, .82, C(170, 128, 84, rough=.5), .06)
    f.person(-2.6, 2.6, PI + .6, "look")
    f.person(3.2, 3.0, -1.2, "chat")
    f.person(3.0, 3.9, -1.4, "chat")
    for x in (-7.9, 7.9):
        f.fit(planter(.4, .8, "ball", C(36, 36, 38, rough=.3), (.03, .08, .03), int(x)), x, -.7)
    f.lamp(0, -.4, 4.85, 4000, 70, (15, .2))


@shop("jewellery", 5.6, 6.0, 3.3)
def jewellery(f, w, d, h):
    marble = C(222, 212, 196, rough=.10, k="terrazzo")
    room(f, w, d, h, C(226, 216, 200, rough=.06, k="tile"), C(112, 92, 70, rough=.5), C(240, 232, 218))
    front(f, w, h, [("glass", 1.9), ("door", 1.2), ("glass", 1.9)], 2.9, BRASS, .4, C(206, 190, 164, rough=.14, k="tile"), .85, marble)
    f.box(-2.3, 2.3, -.10, -.06, 3.25, 4.05, C(40, 34, 30, rough=.2), .01)
    f.sign("jewel", 0, -.106, 3.65, 3.9, emit=2.6)
    f.sign("jewel", 0, -.104, 3.65, 3.9, emit=1.2)
    r = f.rng
    for s in (-1, 1):                                                        # window stages: busts in rows, rings in front
        x = s * 1.68
        for t in range(3):
            f.box(x - .85, x + .85, .20 + t * .20, .80, .85 + t * .20, .87 + t * .20 + .0, C(54, 44, 60, rough=.95), .004)
            f.box(x - .85, x + .85, .20 + t * .20, .22 + t * .20, .85, .87 + t * .20, C(54, 44, 60, rough=.95))
            for i in range(5 if t else 9):
                g = r.choice([(.90, .64, .24), (.90, .64, .24), (.84, .84, .86)])
                f.put("necklace" if t else r.choice(["ringbox", "watch"]), x - .68 + i * (.34 if t else .17), .32 + t * .20, .87 + t * .20, r.uniform(-.15, .15), 0, g if t else g, 1.25)
        f.box(x - .9, x + .9, .82, .85, .85, 2.75, C(74, 58, 48, rough=.6), .004)
        f.sign("jewel", x, .815, 2.10, 1.1)
        f.box(x - .85, x + .85, .16, .19, 2.70, 2.73, C(255, 224, 178, emit=18))
        f.lamp(x, .16, 2.68, 3000, 60, (1.6, .05), (0, .18, -1), 120)
    f.fit(cased(3.4, 1.05, .6, "jewel", 7, C(90, 66, 46, rough=.3, k="wood"), 10), -1.75 + .1, 3.2, .02, PI / 2)
    f.fit(cased(3.4, 1.05, .6, "jewel", 8, C(90, 66, 46, rough=.3, k="wood"), 10), 1.75 - .1, 3.2, .02, -PI / 2)
    f.person(-2.35, 3.0, -PI / 2, "wait", bag="none")
    f.person(-.8, 2.8, PI / 2, "look")
    f.person(2.35, 3.8, PI / 2, "look", bag="none")
    for k, (R, z) in enumerate(((.45, 2.55), (.28, 2.75))):
        for i in range(14 - 4 * k):
            t = i * 2 * PI / (14 - 4 * k)
            f.lathe([(0, -.10), (.012, -.05), (.010, .04), (0, .07)], C(255, 226, 180, emit=14), 7, (R * math.cos(t), 2.9 + R * math.sin(t), z))
        f.tube([(R * math.cos(t * .3491), 2.9 + R * math.sin(t * .3491), z - .02) for t in range(19)], .012, BRASS, 6, False)
    f.lamp(0, 2.9, h - .1, 3000, 230, (4, 4))
    for s in (-1, 1):
        f.lathe([(0, 0), (.16, 0), (.15, .03), (.025, .05), (.022, .95), (.04, .98), (0, 1.02)], BRASS, 18, (s * .85, -.75, 0))
    f.fit(planter(.26, .55, "ball", C(40, 38, 36, rough=.3), seed=2), -2.45, -.4)
    f.fit(planter(.26, .55, "ball", C(40, 38, 36, rough=.3), seed=3), 2.45, -.4)


@shop("dcafe", 9.0, 7.0, 3.6)
def dcafe(f, w, d, h):
    room(f, w, d, h, STONE, C(196, 170, 134, rough=.6), C(70, 54, 42, rough=.5, k="wood"))
    front(f, w, h, [("glass", 3), ("open", 2.4), ("glass", 3)], 3.2, C(60, 48, 40, rough=.35, metal=.6), .3, C(206, 190, 164, rough=.5, k="out"), .1)
    f.box(-w / 2 + .2, w / 2 - .2, -.14, -.07, 3.5, 4.5, C(60, 48, 40, rough=.4), .01)
    f.sign("dcafe", 0, -.146, 4.0, 5.6, emit=2.4)
    f.fit(counter(4.6, 1.1, .7, C(232, 226, 214, rough=.08), C(120, 84, 56, rough=.4, k="woodz")), -.8, 4.6, .02)
    f.fit(cased(1.7, 1.32, .7, "cake", 5, C(120, 84, 56, rough=.4, k="woodz"), 9), 2.45, 4.55, .02)
    f.box(-1.8, -.7, 4.75, 5.2, 1.12, 1.58, CHROME, .03)
    f.fit(shelves(4.4, 2.6, .3, (1.2, 1.6, 2.0), ("jar", "milk", "jar"), 3, None, wood=True, light=True, frame=WALNUT, back=C(120, 84, 56, k="wood")), -.8, d - .45, .02)
    f.person(-2.0, 5.7, 0, "wait", bag="none")
    f.person(.6, 5.7, 0, "look", bag="none")
    f.person(.4, 3.9, PI, "wait")
    wood = C(150, 104, 66, rough=.5, k="wood")
    cream = C(226, 212, 186, rough=.85)
    g = F(8)
    terrace(g, [(-3.4, -1.2, 2), (-1.6, -1.3, 2), (1.6, -1.2, 2), (3.4, -1.3, 2), (-2.5, -2.7, 4), (2.5, -2.7, 4)], cream, wood, C(230, 224, 212, rough=.12), kind="wicker", r=.36)
    terrace(g, [(-3.2, 1.6, 2), (3.2, 1.6, 2), (-3.2, 3.0, 2)], cream, wood, C(230, 224, 212, rough=.12), kind="wicker", r=.36)
    f.fit(g)
    f.fit(umbrella(1.45, 2.4, C(232, 220, 194, rough=.9, k="fabric"), wood, square=True), -2.5, -2.05)
    f.fit(umbrella(1.45, 2.4, C(232, 220, 194, rough=.9, k="fabric"), wood, square=True), 2.5, -2.05)
    f.person(-3.4, -1.9, PI, "phone", z=-.36, bag="none")
    f.person(1.6, -.5, 0, "chat", z=-.36, bag="none")
    f.person(1.6, -1.95, PI, "chat", z=-.36, bag="none")
    for x in (-4.2, -.9, .9, 4.2):
        f.fit(planter(.26, .6, "ball", C(70, 60, 52, rough=.5), (.05, .10, .03), int(x * 7)), x, -.42)
    pendants(f, (-2.6, -1.4, -.2, 1.0), 4.8, 2.3, 2700, 14, BRASS, .16, h)
    f.lamp(0, 2.6, h - .1, 3000, 260, (7, 3))
    soffit(f, w, -.35, 3.19, 6, watts=70, kelvin=3000)
    f.sign("dc_menu", 1.45, -.10, 1.5, .5, back=.03)


@shop("metro", 12.0, 9.0, 4.2)
def metro(f, w, d, h):
    """Street entrance of a metro station: curved gold-bronze shell, escalators going up behind glass, bilingual totem. No building on top."""
    shell = C(178, 142, 84, rough=.28, metal=.85, k="out")
    n = 26
    for layer, (R, H, t) in enumerate(((w / 2, 5.6, 0), (w / 2 - .22, 5.35, 1))):
        v = []
        for y in (-1.6, -.4, d):
            for i in range(n + 1):
                a = PI * i / n
                k = 1.0 + (.06 if y < -1 else 0)
                v.append((-R * k * math.copysign(abs(math.cos(a)) ** .62, math.cos(a)), y, H * k * max(0.0, math.sin(a)) ** .62))
        q = [(r * (n + 1) + i, r * (n + 1) + i + 1, (r + 1) * (n + 1) + i + 1, (r + 1) * (n + 1) + i) for r in range(2) for i in range(n)]
        f.add(v, [tuple(reversed(b)) for b in q] if layer == 0 else q, shell if layer == 0 else C(236, 230, 218, rough=.5))
        ring = v[: n + 1]
        if layer == 0:
            out = ring
        else:
            f.add(out + ring, [(i, i + 1, i + n + 2, i + n + 1) for i in range(n)], shell)
    f.box(-w / 2 + .1, w / 2 - .1, -1.4, d, -.1, .02, C(190, 180, 164, rough=.2, k="tile"))
    f.box(-w / 2 + .2, w / 2 - .2, d - .1, d, 0, 5.2, C(60, 74, 96, rough=.4))
    for x in (-3.6, -1.2, 1.2, 3.6):
        f.box(x - .04, x + .04, .5, .62, 0, 4.9, C(200, 202, 204, rough=.3, metal=.9), .008)
    for a, b in ((-5.2, -3.64), (3.64, 5.2), (-3.56, -1.24), (1.24, 3.56)):
        f.add([(a, .55, .05), (b, .55, .05), (b, .55, 4.1 if abs(a + b) > 7 else 4.7), (a, .55, 4.1 if abs(a + b) > 7 else 4.7)], [(0, 1, 2, 3)], "glass", tuv=[(a, .05, 0), (b, .05, 0), (b, 4.5, 0), (a, 4.5, 0)])
    f.box(-3.6, 3.6, .40, .60, 2.72, 3.42, C(20, 44, 92, rough=.3), .02)
    f.sign("metro", 0, .395, 3.07, 5.0, emit=2.0)
    for x in (-1.9, .0):                                                      # two escalators and a stair
        for i in range(16):
            f.box(x - .5, x + .5, 2.6 + i * .36, 3.0 + i * .36, .0 if i == 0 else i * .19, i * .19 + .19, C(120, 122, 126, rough=.35, metal=.9), .006)
        for s in (-1, 1):
            f.hexa([(x + s * .62 - .10, 2.2, 0), (x + s * .62 + .10, 2.2, 0), (x + s * .62 + .10, 8.4, 3.0), (x + s * .62 - .10, 8.4, 3.0), (x + s * .62 - .10, 2.2, .95), (x + s * .62 + .10, 2.2, .95), (x + s * .62 + .10, 8.4, 4.05), (x + s * .62 - .10, 8.4, 4.05)], C(176, 178, 180, rough=.25, metal=.9))
            f.tube([(x + s * .62, 2.05, .75), (x + s * .62, 2.2, 1.02), (x + s * .62, 8.4, 4.12)], .045, BLACK, 8)
    for i in range(17):
        f.box(1.4, 4.2, 2.6 + i * .34, 8.6, i * .18, i * .18 + .18, C(196, 188, 172, rough=.3), .008)
    f.lamp(0, 3.4, 5.0, 4000, 520, (8, 5))
    f.lamp(0, -.9, 5.2, 3500, 70, (7, .3))
    for i in range(7):
        a = PI * (i + 2) / 10
        f.box(-4.6 + i * 1.53 - .5, -4.6 + i * 1.53 + .5, 1.2, 1.28, 4.75, 4.79, C(250, 246, 236, emit=10))
    f.box(-5.9 - .9, -5.9 - .1, -1.9, -1.72, 0, 3.4, C(20, 44, 92, rough=.3), .03)      # totem
    f.sign("metro", -6.4, -1.905, 2.9, .74, emit=2.2)
    f.fit(bench(1.8, STEEL), 4.4, -1.35)
    for x, y, a, p in ((-1.9, 1.5, PI, "strap"), (.1, 1.2, 0, "phone"), (2.6, -.6, .3, "wait"), (-3.0, -.9, PI - .3, "strap"), (.0, 4.3, PI, "wait")):
        f.person(x, y, a, p, z=.02 if y < 3 else .95)
    f.fit(bin_(STEEL), 5.4, -.9)


# ---------------------------------------------------------------- Amalfi
def cotto(rough=.45):
    return C(186, 112, 76, rough=rough, k="tile")


def arch(f, w, h, head, clear, wall, z0=0.0, x=0.0, depth=.42, trim=None):
    """Thick plastered wall with one round-headed opening of width `clear`."""
    f.band = wall
    r = clear / 2
    n = 18
    zc = head - r * .55
    pts = [(x + r * math.cos(PI * i / n), zc + r * .55 * math.sin(PI * i / n)) for i in range(n + 1)]
    top = h + 1.25
    for s in (-1, 1):
        a, b = sorted((s * w / 2, x + s * r))
        f.box(a, b, -.05, depth, z0, zc, wall, .012)
        a, b = sorted((s * w / 2, x + s * r))
        f.box(a, b, -.05, depth, zc, top, wall)
    for (xa, za), (xb, zb) in zip(pts, pts[1:]):
        f.add([(xb, -.05, zb), (xa, -.05, za), (xa, -.05, top), (xb, -.05, top)], [(0, 1, 2, 3)], wall)
        f.add([(xa, -.05, za), (xb, -.05, zb), (xb, depth, zb), (xa, depth, za)], [(0, 1, 2, 3)], wall)
        if trim:
            k = 1.10
            q = lambda X, Z: (x + (X - x) * k, zc + (Z - zc) * k * 1.04)
            (c, e), (g, i) = q(xa, za), q(xb, zb)
            f.hexa([(xa, -.05, za), (c, -.05, e), (g, -.05, i), (xb, -.05, zb), (xa, -.085, za), (c, -.085, e), (g, -.085, i), (xb, -.085, zb)], trim)
    if trim:
        for s in (-1, 1):
            a, b = sorted((x + s * r, x + s * r * 1.10))
            f.box(a, b, -.085, -.05, z0, zc, trim, .006)


def shutters(f, x, w, h, col, y=-.09):
    """Pair of timber door leaves folded back against the wall."""
    for s in (-1, 1):
        a, b = sorted((x + s * (w / 2 + .04), x + s * (w / 2 + .04 + w * .40)))
        f.box(a, b, y - .04, y, .04, h, col, .006)
        for i in range(int((h - .3) / .055)):
            f.box(a + .06, b - .06, y - .052, y - .04, .16 + i * .055, .195 + i * .055, col)


@shop("ceramics", 6.0, 5.5, 2.9)
def ceramics(f, w, d, h):
    room(f, w, d, h, cotto(), C(244, 240, 230, rough=.8), C(236, 230, 216, rough=.8))
    arch(f, w, h, 2.6, 2.7, LIME, trim=C(196, 180, 150, rough=.8, k="out"))
    shutters(f, 0, 2.7, 2.05, C(40, 96, 130, rough=.6, k="woodz"))
    f.sign("ceramica", 0, -.075, 3.25, 3.0, back=.02)
    r = f.rng
    k = 0
    for s in (-1, 1):                                                         # plates hung all over the outside wall
        for i, (dx, z, sz) in enumerate(((2.78, 2.55, .34), (2.78, 2.95, .26), (2.42, 2.85, .30), (2.48, 2.45, .24), (2.80, 3.35, .30), (2.30, 3.30, .24), (2.40, 3.72, .30), (2.80, 3.78, .24))):
            f.put("disc", s * dx, -.075, z - sz / 2, 0, 192 + (k * 5) % 16, (1, 1, 1), (sz, .6, sz))
            k += 1
        for i in range(3):                                                    # stepped stands outside with vases, bowls, plates
            f.box(s * 2.35 - .52, s * 2.35 + .52, -1.0 + i * .28, -.12, 0, .22 + i * .24, C(214, 178, 120, rough=.7, k="wood"), .006)
            for j in range(4):
                X, Y, Z = s * 2.35 - .39 + j * .26, -.87 + i * .28, .22 + i * .24
                if (i + j) % 3 == 0:
                    f.put("disc", X, Y + .06, Z, 0, 192 + r.randrange(16), (1, 1, 1), (.24, .6, .24), pitch=-.22)
                elif (i + j) % 3 == 1:
                    f.put("vase", X, Y, Z, r.uniform(0, 6), 192 + r.randrange(16), (1, 1, 1), r.uniform(.75, 1.15))
                else:
                    for q in range(5):
                        f.put("plate", X, Y, Z + q * .014, 0, 0, r.choice([(.75, .60, .08), (.05, .16, .42), (.76, .74, .66)]), .85)
    for s in (-1, 1):
        for z in range(6):
            zz = .5 + z * .36
            a, b = sorted((s * (w / 2 - .1), s * (w / 2 - .42)))
            f.box(a, b, .6, d - .3, zz - .025, zz, C(214, 178, 120, rough=.7, k="wood"))
            for j in range(15):
                p = r.random()
                y = .78 + j * .29
                if p < .5:
                    f.put("disc", s * (w / 2 - .20), y, zz, -s * PI / 2 * -1 * -1, 192 + r.randrange(16), (1, 1, 1), (.27, .6, .27), pitch=-.12)
                else:
                    f.put("vase", s * (w / 2 - .26), y, zz, r.uniform(0, 6), 192 + r.randrange(16), (1, 1, 1), r.uniform(.8, 1.1))
    for i in range(11):
        for z in range(4):
            f.put("disc", -2.4 + i * .48, d - .14, .75 + z * .50, 0, 192 + r.randrange(16), (1, 1, 1), (.40, .6, .40))
    f.fit(table(.55, .78, C(214, 178, 120, rough=.6, k="wood"), WALNUT, True), 0, 2.2, .02)
    for i in range(7):
        f.put("vase", -.4 + (i % 4) * .27, 2.0 + .35 * (i // 4), .80, i, 192 + i * 2, (1, 1, 1), 1.25)
    f.fit(counter(1.8, .95, .55, OAK, OAK), .8, 4.1, .02)
    f.person(.9, 4.9, 0, "wait", bag="none")
    f.person(-.7, .9, PI, "look")
    f.lamp(0, 2.6, h - .1, 3000, 230, (4.4, 3.5))
    f.lamp(0, .2, 2.5, 3000, 34, (2, .3), (0, -.8, -1))
    pendants(f, (-1.1, 1.1), 2.2, 2.05, 2700, 12, C(40, 96, 130, rough=.4), .15, h)


@shop("lemons", 5.4, 5.0, 2.9)
def lemons(f, w, d, h):
    room(f, w, d, h, cotto(), C(246, 238, 214, rough=.8), C(236, 230, 216, rough=.8))
    arch(f, w, h, 2.6, 2.5, C(244, 214, 150, rough=.85, k="out"))
    shutters(f, 0, 2.5, 2.0, C(40, 96, 62, rough=.6, k="woodz"))
    awning(f, 4.4, 3.02, 1.35, .5, C(246, 240, 220, rough=.85, k="out"), None, .22)
    f.sign("limoni", 0, -.075, 3.55, 3.1, back=.02)
    wood = C(150, 108, 66, rough=.75, k="wood")
    f.fit(produce(["lemon", "lemon", "orange", "tomato", "lemon", "grapefruit", "peach", "lemon"], 2.1, 3, 3, cards=(7, 9), mat=wood), -1.72, -1.2)
    f.fit(produce(["tomato", "lemon", "plum", "lettuce", "lemon", "orange", "herbs", "avocado"], 1.6, 3, 4, cards=(7, 9), mat=wood), 1.85, -1.2)
    r = f.rng
    for i in range(7):                                                        # strings of lemons, garlic and chilli from the awning frame
        x = -2.0 + i * .66
        n = r.randint(5, 8)
        f.tube([(x, -.30, 2.42), (x, -.30, 2.42 - n * .095)], .004, OAK, 4)
        for q in range(n * 2):
            a, z = q * 2.2, 2.38 - q * .047
            kind = i % 3
            if kind == 0:
                f.put("lemon", x + .035 * math.cos(a), -.30 + .035 * math.sin(a), z - .05, a, 0, (.80, .56, .03), .8, pitch=.9)
            elif kind == 1:
                f.put("fruit", x + .025 * math.cos(a), -.30 + .025 * math.sin(a), z - .05, a, 0, (.72, .68, .56), .55)
            else:
                f.tube([(x, -.30, z), (x + .03 * math.cos(a), -.30 + .03 * math.sin(a), z - .03), (x + .035 * math.cos(a), -.30 + .035 * math.sin(a), z - .09)], [.007, .008, .002], C(190, 20, 16, rough=.2), 6)
    for s in (-1, 1):                                                         # bottles of limoncello, jars, pasta
        f.fit(shelves(3.6, 2.3, .32, (.5, .95, 1.4, 1.85), ("wine", "jar", "jar", "tin"), f"l{s}", None, wood=True, frame=wood, back=C(246, 238, 214, rough=.8)), s * (w / 2 - .44), 2.6, .02, -s * PI / 2)
    for i in range(26):
        f.put("glassbottle", -1.2 + (i % 13) * .2, d - .30 - .14 * (i // 13), 1.02 + .0, 0, 113, (.80, .62, .05), r.choice((.8, 1.0, 1.0)))
    f.fit(counter(2.8, 1.0, .6, OAK, wood), 0, d - .75, .02)
    f.person(.1, 3.4, 0, "wait", bag="none", hat="cap")
    f.person(-.35, -.95, PI, "look")
    f.sign("li_board", .55, -.30, 1.0, .5, pitch=.1, back=.02)
    f.lamp(0, 2.4, h - .1, 3000, 210, (4, 3))
    f.lamp(0, -.8, 2.42, 3000, 40, (3.6, .4))


@shop("gelateria", 5.4, 5.0, 2.9)
def gelateria(f, w, d, h):
    icecase(f, w, d, h, "gelato", "ge_menu", cotto(.3), C(248, 240, 224, rough=.25, k="tile10"), C(150, 90, 60, rough=.4, k="woodz"), C(240, 186, 150, rough=.85, k="out"), C(196, 80, 76, rough=.85, k="out"))
    f.sign("ge_menu", 1.98, -.075, 1.6, .5, back=.02)
    f.lathe([(0, 0), (.20, 0), (.20, .05), (.04, .08), (.04, .7), (0, .7)], C(120, 118, 112), 18, (-2.2, -1.0, 0))
    f.lathe([(.02, .65), (.17, 1.32), (.16, 1.33), (0, 1.33)], C(214, 160, 92, rough=.8), 18, (-2.2, -1.0, 0))   # giant cone
    for i, (z, r, c) in enumerate(((1.44, .20, (244, 226, 170)), (1.66, .18, (240, 150, 160)), (1.86, .15, (246, 242, 232)))):
        f.lathe(globe(z, r, .06), C(*c, rough=.45), 28, (-2.2, -1.0, 0))
    f.person(-.6, -1.1, PI, "wait")
    f.person(.1, -1.0, PI + .5, "chat")
    f.person(.2, -1.75, PI, "phone")
    f.lamp(0, -.7, 2.6, 3000, 46, (4, .4))


@shop("bar", 6.4, 5.5, 2.9)
def bar(f, w, d, h):
    """Bar with a terrace of small tables under parasols."""
    room(f, w, d, h, C(210, 196, 170, rough=.25, k="checker"), C(236, 214, 170, rough=.8), C(90, 62, 42, k="wood"))
    arch(f, w, h, 2.55, 2.4, C(232, 170, 120, rough=.85, k="out"), trim=LIME)
    f.sign("bar", 0, -.09, 3.25, 3.0, back=.02)
    f.fit(counter(4.2, 1.10, .6, C(196, 200, 204, rough=.2, metal=.8), WALNUT), 0, 3.2, .02)
    f.box(-1.7, -.6, 3.35, 3.8, 1.12, 1.55, CHROME, .03)
    f.lathe([(0, 1.55), (.12, 1.58), (.14, 1.72), (.04, 1.86), (0, 1.92)], BRASS, 20, (-1.15, 3.58, 0))
    f.fit(cased(1.2, .5, .5, "cake", 3, STEEL, 9), .9, 3.2, .62)
    f.fit(shelves(4.4, 2.5, .3, (1.0, 1.4, 1.8, 2.15), ("wine", "beer", "wine", "jar"), 6, None, wood=True, light=True, frame=WALNUT, back=C(200, 190, 170)), 0, d - .45, .02)
    f.person(-.2, 4.3, 0, "wait", bag="none", hat="none")
    f.person(.5, 2.7, PI, "coffee")
    f.person(-1.2, 2.7, PI + .3, "chat")
    rattan, green = C(206, 176, 120, rough=.7), C(30, 80, 70, rough=.5)
    terrace(f, [(-2.4, -1.0, 2), (2.4, -1.0, 2), (-1.9, -2.5, 4), (1.2, -2.6, 2), (2.9, -2.5, 2)], rattan, green, C(236, 232, 222, rough=.2), kind="wicker", r=.32, cloth=C(226, 96, 80, rough=.85))
    f.fit(umbrella(1.5, 2.3, C(240, 232, 208, rough=.9, k="fabric")), -2.1, -1.75)
    f.fit(umbrella(1.5, 2.3, C(240, 232, 208, rough=.9, k="fabric")), 2.1, -1.75)
    for x, y, a in ((-2.4, -.35, 0), (-2.4, -1.65, PI), (2.4, -1.65, PI)):
        f.person(x, y, a, "chat", z=-.36, bag="none")
    f.fit(sandwich("ba_menu", .55), .15, -1.0, 0, .1)
    for i, x in enumerate((-1.55, 1.55)):
        f.fit(planter(.24, .42, "ball", C(176, 104, 70, rough=.8), (.05, .11, .035), i + 3), x, -.36)
    f.lamp(0, 2.6, h - .1, 2700, 200, (4.5, 3))
    for i in range(15):                                                       # string of bulbs over the terrace
        t = i / 14
        x, z = -3.1 + 6.2 * t, 2.95 - .55 * 4 * t * (1 - t) * .55
        f.lathe([(0, z - .06), (.026, z - .035), (.012, z)], C(255, 200, 120, emit=16), 8, (x, -3.0, 0))
        if i:
            f.tube([p, (x, -3.0, z + .005)], .005, BLACK, 4, False)
        p = (x, -3.0, z + .005)
    for s in (-1, 1):
        f.tube([(s * 3.1, -3.0, 0), (s * 3.1, -3.0, 2.97)], .02, BLACK, 7)
    f.lamp(0, -2.6, 2.7, 2700, 60, (6, .3))


@shop("tabacchi", 4.2, 4.5, 2.8)
def tabacchi(f, w, d, h):
    room(f, w, d, h, C(210, 206, 196, rough=.25, k="tile"), C(240, 234, 220), WHITE)
    front(f, w, h, [("glass", 1.9), ("door", 1.0)], 2.45, C(90, 60, 40, rough=.45, k="woodz"), .42, C(238, 206, 160, rough=.85, k="out"), .55)
    f.sign("tabacchi", 0, -.075, 3.0, 3.5, emit=.8, back=.02)
    f.box(-2.05, -2.0, -.62, -.07, 2.72, 3.52, C(24, 34, 72, rough=.4), .01)      # projecting T sign
    for s in (-1, 1):
        f.sign("tb_T", -2.025 + s * .03, -.35, 3.12, .5, s * PI / 2, 1.8)
    f.lamp(-2.2, -.4, 3.0, 5000, 8, (.4, .5), (-1, 0, -.3), 170)
    f.fit(magrack(1.8, 1.2, 4, 2), -.62, .22, .5)
    r = f.rng
    for k, x in enumerate((1.72, -1.9)):                                      # postcard spinners, buckets and balls hanging outside
        f.tube([(x, -.45, 0), (x, -.45, 1.85)], .015, STEEL, 8)
        f.lathe([(0, 0), (.22, 0), (.2, .03), (.02, .05)], DARK, 18, (x, -.45, 0))
        for a in range(5):
            t = a * 2 * PI / 5 + .3
            for z in range(7):
                f.sign(f"postcard{(a * 3 + z + k) % 8}", x + .15 * math.sin(t), -.45 - .15 * math.cos(t), .62 + z * .17, .15, t, 0, .12)
    for i in range(4):
        f.lathe(globe(1.05 + i * .30, .135), C(*[(230, 60, 50), (60, 130, 200), (250, 200, 60), (70, 170, 100)][i], rough=.3), 22, (.55, -.22, 0))
    f.tube([(.55, -.22, .95), (.55, -.22, 2.3)], .01, OAK, 5)
    f.lamp(-.62, .12, 2.36, 4000, 34, (1.7, .05), (0, .16, -1), 160)
    f.fit(counter(2.6, 1.05, .55, OFF, C(90, 60, 40, k="wood")), .6, 2.7, .02)
    f.fit(shelves(3.6, 2.4, .28, (1.05, 1.3, 1.55, 1.8, 2.05), ("box",), 5, None), 0, d - .4, .02)
    f.fit(till(), .9, 2.8, 1.07)
    f.person(.3, 3.6, 0, "wait", bag="none")
    f.person(.9, 2.0, PI, "wait")
    for i in range(4):
        f.put("paper", -.95 + i * .42, -.38, .32, 0, 211, (1, 1, 1))
    f.fit(bench(1.75, WALNUT), -.35, -.60, -.15)
    f.sign("payment", 1.0, .035, 1.4, .2)
    panels(f, w, d, h, 2, 2, (1.0, .25), 4000, 130, 8)


# ---------------------------------------------------------------- Nocturne
@shop("bookshop", 6.4, 7.0, 3.2)
def bookshop(f, w, d, h):
    green = C(24, 52, 42, rough=.35, k="woodz")
    room(f, w, d, h, C(110, 74, 46, rough=.45, k="wood"), C(112, 88, 60, rough=.7), C(196, 180, 150, rough=.8))
    front(f, w, h, [("glass", 2.4), ("door", 1.05), ("glass", 2.4)], 2.85, green, .3, C(24, 52, 42, rough=.35, k="out"), .65, green, transom=2.35)
    f.sign("books", 0, -.075, 3.45, 5.2, back=.0)
    for x in (-2.0, 0, 2.0):
        f.tube([(x, -.08, 4.05), (x, -.30, 4.2), (x, -.52, 4.12), (x, -.55, 4.02)], .012, BRASS, 8)
        f.lathe([(.11, 3.93), (.04, 4.02), (0, 4.04)], BRASS, 18, (x, -.55, 0))
        f.lamp(x, -.5, 3.93, 2700, 24, (.14, .14), (0, .75, -1), 130)
    wood = C(82, 54, 34, rough=.5, k="wood")
    for s in (-1, 1):
        for i in range(4):
            f.fit(shelves(1.45, 2.7, .30, (.12, .44, .76, 1.08, 1.40, 1.72, 2.04, 2.36), ("oldbook",), f"b{s}{i}", None, wood, wood, 1, wood=True), s * (w / 2 - .42), 1.5 + i * 1.47, .02, -s * PI / 2)
        x = s * 1.75
        f.box(x - 1.1, x + 1.1, .2, .85, .02, .66, wood, .006)
        for i in range(4):                                                    # window: open books, stacks, a globe, a lamp
            f.put("bookstack", x - .85 + i * .56, .55, .66, f.rng.uniform(-.5, .5), 0, (1, 1, 1), 1.15)
            f.put("bookstack", x - .85 + i * .56, .57, .86, f.rng.uniform(-.7, .7), 0, (1, 1, 1), .95) if i % 2 else f.put("magazine", x - .85 + i * .56, .50, .85, f.rng.uniform(-.2, .2), 176 + i, (1, 1, 1), .9, pitch=-.2)
        for a, b, z in ((-.28, .10, .0), (.02, .13, .01), (.32, .10, .0)):
            pass
        f.lamp(x, .3, 2.7, 2700, 24, (1.8, .1), (0, .2, -1), 150)
    f.lathe([(0, .66), (.10, .67), (.02, .72), (.02, .80)], BRASS, 16, (-1.55, .40, 0))
    f.lathe([(0, .80), (.10, .84), (.145, .945), (.10, 1.05), (0, 1.09)], C(120, 140, 130, rough=.3), 24, (-1.55, .40, 0))
    f.fit(gondola(2.8, 1.35, ("oldbook", "book"), 4, None, frame=wood, back=wood, wood=False), 0, 3.6, .02, PI / 2)
    f.fit(counter(2.4, 1.0, .6, wood, wood), 0, d - 1.5, .02)
    f.lathe([(0, 1.02), (.09, 1.02), (.02, 1.05), (.02, 1.32)], BRASS, 16, (.5, d - 1.2, 0))
    f.box(.32, .68, d - 1.32, d - 1.08, 1.32, 1.42, C(20, 110, 70, rough=.2, emit=1.5), .03)
    f.lamp(.5, d - 1.2, 1.30, 2700, 10, (.3, .15))
    f.person(-.3, d - .8, 0, "look", bag="none", hat="none")
    f.person(-1.2, 2.4, PI, "look")
    f.person(1.3, 3.8, -PI / 2, "look", bag="none")
    pendants(f, (-1.3, 1.3), 1.6, 2.45, 2700, 22, C(20, 90, 60, rough=.25), .2, h)
    pendants(f, (-1.3, 1.3), 4.2, 2.45, 2700, 22, C(20, 90, 60, rough=.25), .2, h)
    f.lamp(0, 3.5, h - .1, 2700, 260, (4.5, 5))
    for i in range(3):
        f.fit(shelves(1.7, 2.7, .30, (.12, .44, .76, 1.08, 1.40, 1.72, 2.04, 2.36), ("oldbook",), f"bk{i}", None, wood, wood, 1, wood=True), -1.75 + i * 1.75, d - .40, .02)
    for i in range(2):                                                        # bargain trolleys outside
        x = (-1, 1)[i] * 2.0
        f.fit(shelves(1.3, 1.0, .35, (.28, .62), ("book", "oldbook"), f"t{i}", None, wood, wood, 1, wood=True), x, -.55)
        f.tile(224 + 5, x + .4, -.565, .98, .18, .11)
    f.sign("receipts", .1, .035, 1.6, .22)


@shop("pawnshop", 5.8, 6.5, 3.0)
def pawnshop(f, w, d, h):
    dark = C(44, 34, 28, rough=.45)
    room(f, w, d, h, C(96, 84, 70, rough=.5, k="tile"), C(150, 134, 100, rough=.8), C(170, 160, 136, rough=.8))
    front(f, w, h, [("glass", 2.0), ("door", 1.0), ("glass", 2.0)], 2.6, dark, .3, C(44, 38, 36, rough=.5, k="out"), .75, C(60, 52, 48, rough=.7, k="brick"))
    f.sign("pawn", 0, -.075, 3.32, 4.8, emit=.7, back=.02)
    f.tube([(-2.4, -.05, 3.95), (-2.4, -.9, 3.95)], .02, BRASS, 8)                 # three golden balls
    for x, y, z in ((0, -.80, 3.62), (-.14, -.62, 3.80), (.14, -.62, 3.80)):
        f.lathe(globe(z, .11), C(230, 170, 60, rough=.15, metal=1), 22, (-2.4 + x, y, 0))
        f.tube([(-2.4 + x, y, z + .1), (-2.4 + x * .2, y, 3.95)], .006, BRASS, 5)
    r = f.rng
    for s in (-1, 1):
        x = s * 1.6
        for t in range(3):
            z = .78 + t * .42
            f.box(x - .92, x + .92, .20 + t * .10, .70, z - .015, z, C(190, 204, 200, rough=.06) if t else C(70, 24, 28, rough=.95), .003)
            X = x - .84
            while X < x + .80:
                k = r.choice(("watch", "camera", "ringbox", "necklace", "watch", "camera")) if t < 2 else r.choice(("camera", "bagpack"))
                f.put(k, X + .06, .32 + t * .10 + r.uniform(0, .15), z, r.uniform(-.4, .4), 0, {"watch": (.8, .6, .25), "camera": (.03, .03, .032), "ringbox": (.86, .62, .24), "necklace": (.86, .62, .24), "bagpack": (.16, .07, .03)}[k], 1.15 if k != "bagpack" else .7)
                if r.random() < .5:
                    f.box(X + .03, X + .08, .24 + t * .10, .242 + t * .10, z, z + .03, C(250, 246, 226, rough=.8))
                X += .30 if k == "bagpack" else r.uniform(.13, .19)
        for i in range(3):                                                    # instruments hanging in the window
            f.put("guitar", x - .55 + i * .55, .62, 1.62 - .0, .1 * (i - 1), 0, ((.42, .16, .04), (.05, .02, .015), (.50, .30, .10))[i], .82)
        f.lamp(x, .16, 2.5, 3500, 26, (1.7, .06), (0, .2, -1), 160)
        for i in range(12):                                                   # folding grille behind the glass, drawn half aside
            X = x + s * (.92 - i * .05)
            f.box(X - .006, X + .006, .10, .115, .78, 2.5, DARK)
    f.fit(cased(3.6, 1.05, .6, "jewel", 4, dark, 7), -w / 2 + .7, 3.4, .02, PI / 2)
    for i in range(6):
        for z in range(2):
            f.put("guitar", -2.2 + i * .52, d - .22, 1.3 + z * .85, 0, 0, r.choice([(.42, .16, .04), (.05, .02, .015), (.50, .30, .10), (.45, .03, .02)]), .8)
    f.fit(shelves(4.5, 2.2, .4, (.3, .75, 1.2, 1.65), ("dry", "box"), 7, None, C(120, 110, 96), C(120, 110, 96)), w / 2 - .52, 3.4, .02, -PI / 2)
    f.person(-2.35, 3.4, -PI / 2, "look", bag="none")
    f.person(-.9, 3.1, PI / 2, "wait")
    panels(f, w, d, h, 2, 2, (1.2, .2), 4000, 120, 7)
    neon(f, "n_loans", -1.6, 2.42, .85)
    neon(f, "n_gold", 1.6, 2.42, 1.1, col=(1, .7, .15))
    neon(f, "n_open", 0, 2.42, .5)


@shop("courier", 9.0, 8.0, 3.6)
def courier(f, w, d, h):
    """Newspaper office at street level: reporters' desks, green lamps, wall of clocks and front pages, bundles on the pavement."""
    dark = C(46, 44, 42, rough=.35, metal=.6)
    room(f, w, d, h, C(120, 104, 82, rough=.4, k="wood"), C(186, 176, 150, rough=.75), C(200, 192, 170, rough=.8))
    front(f, w, h, [("glass", 3.4), ("door", 1.05), ("door", 1.05), ("glass", 2.6)], 3.0, C(140, 104, 60, rough=.35, metal=.9), .35, C(70, 72, 74, rough=.8, k="out"), .7, transom=2.4)
    f.box(-3.3, 3.3, -.12, -.06, 3.45, 4.30, C(22, 22, 26, rough=.4), .015)
    f.sign("courier", 0, -.126, 3.88, 6.2, emit=1.6)
    r = f.rng
    for i in range(3):
        for j in range(3):
            x, y = -3.1 + i * 2.7 + .3 * j, 1.7 + j * 1.75
            f.box(x - .75, x + .75, y, y + .75, .72, .77, C(96, 62, 38, rough=.4, k="wood"), .008)
            for a in (-.70, .34):
                f.box(x + a, x + a + .36, y + .05, y + .7, .02, .72, C(96, 62, 38, rough=.4, k="wood"), .006)
            f.fit(chair(C(70, 46, 30, rough=.5)), x, y + 1.1, .02, 0)
            f.lathe([(0, .77), (.09, .77), (.02, .80), (.02, 1.08)], BRASS, 14, (x + .5, y + .3, 0))
            f.box(x + .34, x + .66, y + .20, y + .40, 1.08, 1.17, C(20, 120, 74, rough=.2, emit=1.3), .03)
            f.lamp(x + .5, y + .3, 1.07, 2700, 9, (.28, .14))
            f.box(x - .22, x + .16, y + .28, y + .58, .77, .90, C(40, 44, 42, rough=.35), .02)     # typewriter with its sheet
            f.quad((x - .03, y + .50, 1.0), .2, .24, C(240, 236, 224, rough=.8), PI, -.2)
            for q in range(3):
                f.put("paper", x - .52 + .02 * q, y + .28, .77 + q * .0, r.uniform(-.3, .3), 208 + (i + j) % 3, (1, 1, 1), (.6, .7, .5 + .4 * r.random()))
            if (i + j) % 2 == 0:
                f.person(x, y + 1.05, 0, "look", z=-.34, bag="none", hat="none")
    for i in range(14):
        for z in range(2):
            f.tile(208 + r.choice((0, 1, 1, 2)), -3.9 + i * .52, d - .13, 1.35 + z * .62, .42, .54)
    for i in range(4):                                                        # city clocks
        x = -2.6 + i * 1.7
        f.quad((x, d - .16, 2.95), .44, .44, C(244, 240, 226, rough=.4, emit=.5))
        for k in range(12):
            t = k * PI / 6
            f.quad((x + .18 * math.sin(t), d - .165, 2.95 + .18 * math.cos(t)), .015, .035, BLACK, 0)
        for L, t in ((.11, (i * 2.1 + 1)), (.16, .8)):
            f.beam((x, d - .17, 2.95), (x + L * math.sin(t), d - .17, 2.95 + L * math.cos(t)), .012, .004, BLACK, (0, 1, 0))
    f.lamp(0, 4.2, h - .1, 3000, 240, (7, 5))
    pendants(f, (-2.8, 0, 2.8), 3.2, 2.7, 3000, 26, C(236, 232, 220, rough=.4), .22, h)
    neon(f, "n_press", -2.9, 2.68, 1.1)
    for i in range(4):
        f.tile(208 + (1, 1, 0, 1)[i], -3.6 + i * .85, .34, 1.45, .42, .56)
    f.lamp(-2.3, .12, 2.9, 3000, 40, (3, .05), (0, .16, -1), 160)
    f.lamp(0, 1.2, h - .15, 3000, 90, (7, .6))
    for i in range(7):                                                        # tied bundles waiting for the van
        f.put("paper", 2.7 + (i % 3) * .43, -.42, .14 * (i // 3), r.uniform(-.08, .08), 209, (1, 1, 1))
    f.person(2.9, -1.1, PI, "wait", hat="cap", bag="none")
    f.person(-.5, 1.0, 0, "strap")


# ---------------------------------------------------------------- Alps and Norway
@shop("bakery", 5.6, 5.5, 2.8)
def bakery(f, w, d, h):
    larch = C(150, 96, 56, rough=.55, k="woodz")
    room(f, w, d, h, C(150, 134, 112, rough=.4, k="tile"), C(240, 230, 208, rough=.8), C(170, 120, 74, k="wood"))
    front(f, w, h, [("glass", 2.7), ("door", 1.05)], 2.45, larch, .34, C(236, 226, 206, rough=.85, k="out"), .65, C(150, 146, 138, rough=.9, k="out"))
    f.sign("baecker", 0, -.075, 2.98, 4.2, back=.03)
    for x in (-1.6, 1.6):
        f.lamp(x, -.55, 3.4, 2700, 16, (.2, .2), (0, .8, -1), 130)
        f.lathe([(.10, 3.38), (.03, 3.47), (0, 3.48)], BLACK, 16, (x, -.55, 0))
        f.tube([(x, -.07, 3.40), (x, -.3, 3.55), (x, -.55, 3.48)], .012, BLACK, 7)
    wood = C(196, 150, 96, rough=.55, k="wood")
    r = f.rng
    for t in range(3):                                                        # window: baskets and boards of bread
        z = .68 + t * .30
        f.box(-2.3, .75, .22 + t * .10, .75, z - .025, z, wood, .004)
        x = -2.22
        while x < .68:
            p = r.choice(("loaf", "loaf", "bun", "croissant"))
            c = r.choice([(.60, .30, .10), (.46, .21, .07), (.74, .46, .20)])
            if p == "loaf":
                for q in range(2):
                    f.put("loaf", x + .14, .36 + t * .10 + q * .15, z, r.uniform(-.2, .2) + (PI / 2 if r.random() < .2 else 0), 0, c, r.uniform(.95, 1.2))
                x += .30
            else:
                for q in range(6):
                    f.put(p, x + .06 + .115 * (q % 2), .32 + t * .10 + .12 * (q // 2), z + .01, r.uniform(-.4, .4), 0, c)
                x += .27
            f.tile(224 + 10, x - .15, .235 + t * .10, z + .03, .09, .055, 0, .2)
    f.lamp(-.8, .14, 2.35, 2700, 75, (2.8, .06), (0, .22, -1), 160)
    f.fit(shelves(4.6, 2.2, .45, (.75, 1.1, 1.45, 1.8), ("loaf", "loaf", "bun"), 5, None, wood=True, light=True, frame=wood, back=wood), -.2, d - .6, .02)
    f.fit(counter(1.6, 1.0, .6, wood, wood), -1.6, 3.0, .02)
    f.fit(cased(2.2, 1.28, .7, "cake", 3, wood, 9), .4, 2.95, .02)
    f.fit(till(), -1.7, 3.1, 1.02)
    f.person(-.9, 4.1, 0, "wait", bag="none", hat="none")
    f.person(.9, 4.1, .2, "look", bag="none", hat="none")
    f.person(.6, 2.2, PI, "wait")
    f.fit(sandwich("bk_board", .6), 1.35, -.95, 0, -.1)
    f.fit(bench(1.6, wood), -1.4, -.55)
    f.lamp(0, 2.8, h - .1, 2700, 230, (4.5, 3.5))
    pendants(f, (-1.6, 0, 1.4), 2.8, 1.95, 2700, 12, BLACK, .15, h)


@shop("ski", 7.0, 6.5, 2.9)
def ski(f, w, d, h):
    larch = C(150, 96, 56, rough=.55, k="woodz")
    room(f, w, d, h, C(70, 72, 74, rough=.7), C(214, 178, 128, rough=.55, k="wood"), C(196, 158, 108, k="wood"))
    front(f, w, h, [("glass", 2.7), ("door", 1.1), ("glass", 2.2)], 2.6, larch, .3, larch, .35, C(150, 146, 138, rough=.9, k="out"))
    lightbox(f, "ski", 3.2, 5.4, emit=2.0, watts=50)
    pal = [(.72, .05, .04), (.05, .25, .55), (.80, .78, .74), (.03, .03, .035), (.85, .55, .05), (.10, .42, .28), (.60, .60, .62)]
    r = f.rng
    for s in (-1, 1):
        for i in range(15):
            f.put("ski", s * (w / 2 - .22), 1.2 + i * .30, .06, -s * PI / 2, 0, pal[r.randrange(7)], (1, 1, r.uniform(.92, 1.05)), pitch=-.06)
    for i in range(6):
        f.put("ski", -2.95 + i * .30, .32, .36, 0, 0, pal[(i * 2 + 1) % 7], pitch=-.06)
    for z in range(4):
        f.box(-2.4, 2.4, d - .5, d - .12, .45 + z * .45, .48 + z * .45, C(196, 158, 108, k="wood"))
        for i in range(17):
            f.put("skiboot", -2.28 + i * .285, d - .32, .48 + z * .45, r.uniform(-.06, .06), 0, pal[r.choice((0, 1, 2, 3, 3, 6))], .95)
    for i in range(6):                                                         # helmets on pegs in the right window
        for z in range(3):
            f.lathe([(.12, 0), (.135, .06), (.11, .15), (.05, .195), (0, .20)], C(*[(230, 60, 40), (40, 44, 48), (240, 240, 236), (40, 110, 190)][(i + z) % 4], rough=.2), 18, (1.55 + i * .30, .45, .75 + z * .42))
            if i % 3 == 0:
                f.box(1.40 + i * .30, 2.35 + i * .30 if i == 3 else 2.3, .30, .62, .72 + z * .42, .75 + z * .42, C(196, 158, 108, k="wood"))
    f.fit(rail(1.6, 1.5, 12, 3, pal), -.2, 2.8, .02)
    f.fit(counter(2.6, 1.0, .65, C(196, 158, 108, k="wood"), C(150, 96, 56, k="wood")), 1.2, 4.3, .02)
    f.fit(till(), .7, 4.4, 1.02)
    f.person(1.4, 5.3, 0, "wait", bag="none")
    f.person(1.2, 3.6, PI, "chat")
    f.person(-1.7, 3.2, 1.2, "look")
    f.fit(sandwich("sk_board", .65), 1.05, -.95, 0, .12)
    for i in range(9):                                                        # rack outside with skis and sledges
        f.put("ski", -2.9 + i * .26, -.35, .12, 0, 0, pal[(i * 3) % 7], (1, 1, r.uniform(.9, 1.04)), pitch=-.10)
    f.box(-3.1, -.6, -.52, -.46, .10, .16, larch, .006)
    f.box(-3.1, -.6, -.30, -.24, .95, 1.02, larch, .006)
    for i in range(2):
        for s in (-1, 1):
            f.tube([(2.5 + i * .34 + s * .13, -.30, .05), (2.5 + i * .34 + s * .13, -.24, .9), (2.5 + i * .34 + s * .13, -.34, 1.08)], .014, C(196, 158, 108), 7)
        for q in range(6):
            f.box(2.36 + i * .34, 2.64 + i * .34, -.30 + q * .006, -.27 + q * .006, .20 + q * .12, .26 + q * .12, C(214, 176, 120, k="wood"), .004)
    panels(f, w, d, h, 3, 3, (1.2, .2), 4000, 230, 8)
    f.lamp(0, .15, 2.5, 4000, 36, (5.6, .06), (0, .2, -1), 160)


@shop("grocery", 7.0, 7.0, 2.8)
def grocery(f, w, d, h):
    boards = C(196, 60, 44, rough=.7, k="out")
    room(f, w, d, h, C(196, 190, 178, rough=.3, k="tile"), C(236, 236, 230), WHITE)
    front(f, w, h, [("glass", 2.6), ("auto", 1.5), ("glass", 1.9)], 2.5, C(238, 236, 228, rough=.5), .3, boards, .45)
    lightbox(f, "grocer_no", 3.1, 5.4, emit=2.2, watts=50)
    c = (11, 12)
    for i in range(3):
        f.fit(gondola(3.0, 1.45, ("tin", "dry", "jar", "snack"), f"n{i}", c), -1.9 + i * 1.75, 3.4, .02, PI / 2)
    for i in range(4):
        f.fit(fridge(1.5, 2.05, .7, ("milk", "meal", "drink", "milk", "soda"), f"q{i}", cards=c), -2.35 + i * 1.53, d - .8, .02)
    f.fit(counter(2.0, .95, .6, OFF, C(20, 70, 110, rough=.4)), 2.7, 2.2, .02, -PI / 2)
    f.fit(till(), 2.75, 2.2, .97, -PI / 2)
    f.person(3.2, 1.9, PI / 2, "wait", bag="none")
    f.person(-.95, 2.6, PI, "look")
    f.fit(shelves(2.4, .75, .35, (.06, .32), ("tin", "dry"), 6, None), -1.85, .16, .46)
    f.fit(produce(["apple", "orange", "banana", "tomato", "lettuce", "lemon"], 1.6, 2, 3, cards=(11,), mat=C(238, 236, 228, rough=.6)), -2.35, -.95)
    for i in range(5):                                                        # firewood bags, gas bottles, a kick sled
        f.box(1.3 + (i % 3) * .42, 1.68 + (i % 3) * .42, -.45, -.12, .0 + (i // 3) * .45, .43 + (i // 3) * .45, C(214, 178, 124, rough=.9), .05)
    for i in range(3):
        f.lathe([(0, .02), (.13, .02), (.15, .06), (.15, .42), (.08, .52), (.07, .60), (0, .60)], C(120, 126, 130, rough=.4), 18, (2.7 + (i % 2) * .33, -.32 - .3 * (i // 2), 0))
    panels(f, w, d, h, 3, 3, (1.2, .2), 5000, 230, 9)
    f.sign("payment", -.52, .035, 1.4, .2)


@shop("harbourcafe", 6.0, 5.5, 2.7)
def harbourcafe(f, w, d, h):
    boards = C(222, 214, 196, rough=.7, k="out")
    room(f, w, d, h, C(176, 136, 90, rough=.5, k="wood"), C(120, 150, 160, rough=.6, k="wood"), C(230, 226, 214, k="wood"))
    front(f, w, h, [("glass", 1.8), ("door", 1.0), ("glass", 1.8)], 2.4, C(130, 34, 30, rough=.5), .35, boards, .75)
    f.sign("havn", 0, -.075, 2.98, 3.2, back=.03)
    for x in (-1.2, 1.2):
        f.lamp(x, -.5, 3.4, 2700, 14, (.2, .2), (0, .8, -1), 130)
    f.fit(counter(3.0, 1.0, .6, OAK, C(230, 226, 214, k="wood")), .3, 3.4, .02)
    f.fit(cased(1.1, .5, .5, "cake", 4, STEEL, 9), 1.1, 3.4, .52)
    f.fit(shelves(3.4, 2.1, .3, (1.0, 1.4, 1.75), ("jar", "tin", "jar"), 3, None, wood=True, light=True, frame=OAK, back=C(120, 150, 160, k="wood")), .2, d - .45, .02)
    f.box(-1.0, -.4, 3.55, 3.95, 1.02, 1.40, CHROME, .03)
    f.person(.2, 4.5, 0, "wait", bag="none", hat="none")
    g = F(5)
    terrace(g, [(-1.9, 1.1, 2), (1.9, 1.1, 2), (-1.9, 2.7, 2)], C(196, 158, 108, k="wood"), OAK, C(196, 158, 108, k="wood"), r=.36, square=True)
    terrace(g, [(-1.9, -1.0, 2), (1.9, -1.0, 2)], C(196, 158, 108, k="wood"), OAK, C(196, 158, 108, k="wood"), r=.36, square=True)
    f.fit(g)
    for x, y in ((-1.9, 1.1), (1.9, 1.1), (-1.9, -1.0)):                         # candles in jars
        f.lathe([(.035, .75), (.04, .82), (.038, .82)], C(250, 200, 130, rough=.1, emit=2.5), 12, (x + .15, y - .1, 0))
    f.person(-1.9, .42, PI, "chat", z=-.36, bag="none")
    f.person(-1.9, 1.78, 0, "coffee", z=-.36, bag="none")
    f.person(1.9, .45, PI, "phone", z=-.36, bag="none")
    f.fit(sandwich("ha_board", .55), .85, -1.0, 0, .15)
    for i, y in enumerate((2.0, 2.2, 1.95)):                                    # floats and rope on the wall outside
        f.lathe([(0, y - .14), (.09, y - .08), (.115, y), (.09, y + .08), (0, y + .14)], C(*[(240, 120, 30), (240, 240, 236), (210, 40, 34)][i], rough=.35), 16, (-2.86 + i * .11, -.17 - .05 * i, -.3 * i))
    f.lamp(0, 2.7, h - .1, 2700, 200, (4.8, 3.6))
    pendants(f, (-1.9, 1.9), 1.1, 1.75, 2700, 10, C(130, 34, 30, rough=.4), .15, h)


@shop("fuel", 16.0, 7.0, 3.2)
def fuel(f, w, d, h):
    """Small-town petrol station: shop at the back, canopy with two islands in front. Stands free; needs 9 m of forecourt."""
    white, teal, org = C(240, 242, 244, rough=.4, k="out"), C(10, 90, 120, rough=.4, k="out"), C(240, 120, 40, rough=.4, k="out")
    s = F("fuelshop")
    room(s, 10.0, 6.0, h, C(200, 198, 190, rough=.2, k="tile"), C(236, 238, 238), WHITE)
    front(s, 10.0, h, [("glass", 3.6), ("auto", 1.6), ("glass", 3.6)], 2.6, C(200, 204, 206, rough=.35, metal=.8), .3, white, .3)
    s.box(-5, 5, 0, 6.1, h + .1, h + 1.25, white, .02)
    s.box(-5.05, 5.05, -.12, -.06, h + .85, h + 1.25, org, .01)
    s.sign("fu_shop", 0, -.13, 3.45, 4.2, emit=1.0)
    panels(s, 10, 6, h, 3, 3, (1.2, .3), 5000, 300, 10)
    for i in range(2):
        s.fit(gondola(3.4, 1.35, ("snack", "dry", "soda", "snack"), f"s{i}", (11, 12)), -2.6 + i * 2.1, 2.7, .02, PI / 2)
    for i in range(4):
        s.fit(fridge(1.5, 2.1, .7, ("soda", "drink", "soda", "milk"), f"k{i}", cards=(11,)), -3.9 + i * 1.53, 5.2, .02)
    s.fit(counter(3.2, 1.0, .6, OFF, C(10, 90, 120, rough=.4)), 3.0, 2.8, .02, -PI / 2)
    s.fit(till(), 3.05, 2.3, 1.02, -PI / 2)
    s.fit(cased(1.0, 1.4, .5, "cake", 2, STEEL, 9), 3.0, 3.9, .02, -PI / 2)
    s.person(3.7, 2.4, PI / 2, "wait", bag="none")
    s.person(-.4, 3.2, .8, "look")
    for i in range(7):
        s.box(-4.6 + (i % 4) * .42, -4.22 + (i % 4) * .42, -.5, -.12, .44 * (i // 4), .42 + .44 * (i // 4), C(214, 178, 124, rough=.9), .05)
    s.fit(bin_(), 1.6, -.55)
    for i in range(6):
        s.put("bottle", 2.6 + (i % 6) * .16, -.3, 0, 0, 5, (.05, .25, .60), 1.5)
    f.fit(s, 0, 9.0)
    f.box(-8, 8, .4, 6.4, 4.45, 5.15, white, .02)                               # canopy with a lit edge
    f.box(-8.03, 8.03, .37, 6.43, 4.45, 4.60, org, .01)
    f.box(-7.95, 7.95, .45, 6.35, 4.42, 4.45, C(246, 246, 246, rough=.5))
    f.sign("fuel", 0, .385, 4.88, 5.2, emit=2.0)
    for i in range(5):
        for y in (1.7, 3.4, 5.1):
            f.box(-6 + i * 3 - .35, -6 + i * 3 + .35, y - .35, y + .35, 4.405, 4.425, C(250, 250, 255, emit=14))
    f.lamp(-4, 3.4, 4.38, 5000, 420, (6, 4))
    f.lamp(4, 3.4, 4.38, 5000, 420, (6, 4))
    for k, x in enumerate((-4.2, 4.2)):
        f.box(x - 2.1, x + 2.1, 2.85, 3.95, 0, .15, C(186, 184, 178, rough=.8, k="out"), .04)
        for a in (-1.8, 1.8):
            f.cyl(x + a, 3.4, .15, 4.42, .13, white, 20)
            f.lathe([(.20, .15), (.20, .95), (.16, 1.0)], C(240, 200, 50, rough=.5), 18, (x + a, 3.4, 0))
        for j, a in enumerate((-.75, .75)):
            px = x + a
            f.box(px - .42, px + .42, 3.12, 3.68, .15, 1.75, white, .03)
            f.box(px - .43, px + .43, 3.11, 3.69, 1.40, 2.0, teal, .03)
            for sd in (0, 1):
                yy, ya = (3.105, 0) if sd == 0 else (3.695, PI)
                f.quad((px, yy, 1.62), .56, .26, C(16, 26, 24, rough=.2, emit=.0), ya)
                f.quad((px, yy + (-.003 if sd == 0 else .003), 1.66), .42, .07, C(150, 230, 190, emit=1.8), ya)
                f.sign(f"fu_{k * 2 + j + 1}", px, yy, 1.88, .20, ya)
                for q, c in enumerate((C(20, 130, 70, rough=.4), C(20, 20, 22, rough=.4), C(240, 190, 40, rough=.4))):
                    X = px - .26 + q * .26
                    Y = yy + (-.04 if sd == 0 else .04)
                    f.box(X - .035, X + .035, min(yy, Y), max(yy, Y), 1.02, 1.24, c, .008)
                    f.tube([(X, Y, 1.05), (X, Y + (-.10 if sd == 0 else .10), .80), (X + .03, Y + (-.12 if sd == 0 else .12), .42), (X + .06, yy, .32)], .014, BLACK, 7)
        f.fit(bin_(teal), x, 3.2, .15)
        f.box(x - .16, x + .16, 3.45, 3.60, .15, .75, C(210, 40, 34, rough=.4), .03)
    f.box(-8.9, -7.4, -.75, -.60, 0, 4.6, teal, .03)                              # price pylon by the road
    f.sign("fu_price", -8.15, -.755, 2.9, 1.42, emit=1.6)
    f.sign("fu_price", -8.15, -.595, 2.9, 1.42, PI, 1.6)
    f.lamp(-8.15, -1.0, 2.9, 4000, 14, (1.2, 2.8), (0, -1, -.3), 170)
    f.person(-3.2, 2.5, 1.0, "wait", bag="none")
