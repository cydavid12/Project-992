#!/usr/bin/env python3
"""Rooms and window displays for ordinary shop fronts (fronts.py), path-traced once with Blender's Cycles and kept as pictures.
    python3 Runtime/venue/front_rooms.py bake [name ...]     needs the bpy module (or: blender -b -P ... -- bake [name ...]); 1 to 4 minutes each -> cache/venue/fronts/<name>.npz
    python3 Runtime/venue/front_rooms.py sheets              -> Handoff/renders/shops/atlas/rooms.webp and shows.webp (committed, so nobody has to bake again). Rooms that Runtime/worldgen/bake_shops.py has made are taken from there
Rooms: the camera stands CAM metres before the middle of the front at eye height and its picture plane is the front itself, so that a shader can follow any ray back into the picture.
Shows: goods standing right behind the glass, cut out (alpha), same camera, 3 m wide and 2.25 m high at a depth of SHOW_AT.
Fittings, goods and figures are the project's own (World/stores*.py, World/people*.py); nothing is a photograph."""
import math, os, sys, time
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.normpath(os.path.join(HERE, "..", "..")); sys.path.insert(0, os.path.join(ROOT, "World"))
if "bake" not in sys.argv: sys.path.insert(0, HERE); import bpyless                                                      # noqa: E401,F401,E702
from stores import ALU, BLACK, BRASS, C, CHROME, DARK, OAK, OFF, PINE, SHOPS, SIZE, WALNUT, WHITE, shop                      # noqa: E402
from stores_fit import bench, chair, counter, panels, pendants, planter, rail, setting, shelves, stool, table, till, tracks   # noqa: E402
from stores_shops import neon, room                                                                                       # noqa: E402
OUT = os.path.join(ROOT, "cache", "venue", "fronts"); SRC = os.path.join(ROOT, "Handoff", "renders", "shops", "atlas"); BAKED = os.path.join(ROOT, "cache", "worldgen", "shared", "shops")
CAM, EYE, H, PX, SPX = 4.0, 1.6, 3.0, (1024, 512), (1024, 768)
SHOW_W, SHOW_H, SHOW_AT = 3.0, 2.25, 0.45
ROOMS = ["surf", "icecream", "ventanita", "deli", "diner", "pizza", "pharmacy", "sneaker", "electronics", "bookshop", "bakery", "boutique", "salon", "gallery", "laundry", "bistro"]
SHOWS = ["w_dresses", "w_men", "w_surf", "w_shoes", "w_cakes", "w_bottles", "w_phones", "w_plants", "w_jewels", "w_books", "w_souvenirs", "w_fruit"]
PI = math.pi
LINEN = [(.78, .74, .64), (.80, .34, .24), (.12, .36, .42), (.70, .66, .56), (.10, .13, .24), (.82, .60, .50), (.36, .42, .26), (.80, .72, .34)]


# ---------------------------------------------------------------- rooms the library does not have
@shop("boutique", 7.0, 7.0, 3.2)
def boutique(f, w, d, h):
    room(f, w, d, h, C(206, 198, 184, rough=.25, k="terrazzo"), C(238, 234, 226), C(242, 240, 236))
    f.box(-w / 2 + .1, w / 2 - .1, d - .06, d - .01, 0, h, C(176, 146, 116, rough=.6, k="woodz"))
    for i, (x, y, yaw) in enumerate(((-2.9, 2.0, PI / 2), (-2.9, 4.6, PI / 2), (2.9, 2.2, PI / 2), (2.9, 4.8, PI / 2))): f.fit(rail(2.0, 1.55, 20, i, LINEN), x, y, .02, yaw)
    f.fit(rail(1.5, 1.4, 12, 9, LINEN[2:5]), -.9, 3.3, .02, .2)
    f.fit(table(.55, .78, C(236, 232, 224, rough=.2), BRASS, True), .9, 2.4)
    for i in range(3):
        for z in range(5): f.box(.55 + i * .28, .78 + i * .28, 2.2, 2.5, .8 + z * .03, .826 + z * .03, C(*[(226, 214, 190), (196, 110, 84), (60, 96, 104)][i], rough=.85), .006)
    f.fit(counter(1.9, 1.0, .6, C(232, 226, 214, rough=.15), C(176, 146, 116, rough=.6, k="woodz")), .6, d - 1.6, .02); f.fit(till(), 1.1, d - 1.6, 1.02)
    f.lathe([(.55, 0), (.55, .012), (0, .012)], C(210, 222, 226, rough=.02, metal=1), 40, (-1.6, d - .3, 1.2)); f.fit(planter(.26, .5, "tree", C(70, 70, 68, rough=.7), (.045, .11, .03), 5), 2.4, 6.2)
    pendants(f, (-.2, .6, 1.4), d - 1.6, 2.1, 2700, 14, BRASS); tracks(f, 6.0, 1.4, h - .2, 7, (0, .4, -1), 3000, 16); tracks(f, 6.0, 4.0, h - .2, 7, (0, .4, -1), 3000, 14)
    f.person(1.0, 5.9, 0, "wait", bag="none"); f.person(-1.7, 2.6, 1.9, "look")


@shop("salon", 6.0, 7.0, 3.0)
def salon(f, w, d, h):
    room(f, w, d, h, C(60, 58, 56, k="checker"), C(226, 220, 210), C(240, 238, 234))
    for i in range(3):
        y = 1.7 + i * 1.7
        for s in (-1, 1):
            x = s * (w / 2 - .12); f.box(min(x, x - s * .03), max(x, x - s * .03), y - .45, y + .45, .95, 2.15, C(206, 214, 218, rough=.03, metal=1)); f.box(min(x, x - s * .34), max(x, x - s * .34), y - .55, y + .55, .82, .87, WALNUT)
            for k in (-.48, .48): f.box(min(x, x - s * .05), max(x, x - s * .05), y + k - .02, y + k + .02, .95, 2.15, C(255, 232, 200, emit=9))
            cx = x - s * 1.05; f.cyl(cx, y, 0, .06, .30, CHROME, 24); f.cyl(cx, y, .06, .44, .05, CHROME, 16); f.box(cx - .27, cx + .27, y - .27, y + .27, .44, .58, C(120, 30, 28, rough=.3), .03)
            f.box(min(cx - s * .22, cx - s * .32), max(cx - s * .22, cx - s * .32), y - .25, y + .25, .56, 1.12, C(120, 30, 28, rough=.3), .03)
            for k in range(5): f.put("bottle", x - s * .2, y - .3 + k * .09, .87, 0, 20 + k * 7, LINEN[k])
    f.lamp(0, 2.5, h - .08, 3500, 120, (4.5, .3)); f.lamp(0, 5.0, h - .08, 3500, 90, (4.5, .3))
    f.box(-1.6, 1.6, 2.4, 2.5, h - .05, h - .01, C(255, 240, 220, emit=8)); f.box(-1.6, 1.6, 4.9, 5.0, h - .05, h - .01, C(255, 240, 220, emit=8))
    f.fit(counter(1.5, 1.05, .55, WALNUT, C(38, 60, 58, rough=.5)), .2, d - 1.0, .02); f.person(-1.0, 3.4, PI / 2, "phone", bag="none"); f.person(1.2, 5.0, 2.6, "chat", bag="none")


@shop("gallery", 8.0, 8.0, 3.6)
def gallery(f, w, d, h):
    room(f, w, d, h, C(150, 148, 144, rough=.28), C(240, 239, 236), C(236, 236, 234)); g = f.rng
    def canvas(c, W, H_, yaw):
        f.quad(c, W + .06, H_ + .06, C(30, 30, 30, rough=.4), yaw); e = (math.sin(yaw), -math.cos(yaw)); base = [g.uniform(20, 235) for _ in range(3)]; f.quad((c[0] + e[0] * .012, c[1] + e[1] * .012, c[2]), W, H_, C(*base, rough=.7), yaw)
        for k in range(9):
            q = g.uniform(.12, .5); u, v = g.uniform(-.5 + q / 2, .5 - q / 2) * W, g.uniform(-.5 + q / 2, .5 - q / 2) * H_; t = .013 + k * .001
            f.quad((c[0] + e[0] * t + u * math.cos(yaw), c[1] + e[1] * t + u * math.sin(yaw), c[2] + v), W * q, H_ * g.uniform(.05, q), C(*[g.uniform(10, 245) for _ in range(3)], rough=.7), yaw)
    canvas((-1.9, d - .03, 1.65), 2.4, 1.7, 0); canvas((1.7, d - .03, 1.6), 1.5, 1.9, 0)
    for i in range(3): canvas((-w / 2 + .13, 1.8 + i * 2.1, 1.6), 1.4, 1.3 + .2 * i, PI / 2); canvas((w / 2 - .13, 1.8 + i * 2.1, 1.6), 1.3, 1.6 - .2 * i, -PI / 2)
    f.fit(bench(1.6, OAK), .1, 4.6, .02); f.box(-.3, .3, 2.3, 2.9, 0, 1.0, WHITE, .004); f.lathe([(.16, 1.0), (.2, 1.2), (.05, 1.36), (.19, 1.52), (.02, 1.75)], C(186, 90, 52, rough=.3), 30, (0, 2.6, 0))
    for y in (1.6, 4.2, 6.2): tracks(f, 7.0, y, h - .15, 7, (0, .55, -1), 3500, 15)
    f.person(-1.0, 5.6, PI, "look"); f.person(.9, 6.0, PI, "look")


@shop("laundry", 7.0, 6.5, 3.0)
def laundry(f, w, d, h):
    room(f, w, d, h, C(206, 208, 206, rough=.3, k="tile"), C(214, 226, 226), C(238, 240, 240))
    def machine(x, y, yaw, z, c):
        q = type(f)(1); q.box(-.34, .34, 0, .7, 0, .96, c, .015); q.box(-.33, .33, -.012, 0, .80, .95, DARK, .004); q.lathe([(.235, 0), (.25, .02), (.21, .05), (.19, .03)], CHROME, 32); m = q.m; v = m.arrays()[0]
        p = type(f)(1); p.box(-.34, .34, 0, .7, 0, .96, c, .015); p.box(-.33, .33, -.012, 0, .80, .95, DARK, .004); a = [2 * PI * i / 28 for i in range(28)]
        for r0, r1, y0, mat in ((0, .185, -.004, C(18, 22, 26, rough=.04)), (.185, .25, -.02, CHROME)):
            vv = [(r * math.cos(t), y0, .45 + r * math.sin(t)) for r in (max(r0, .001), r1) for t in a]; p.add(vv, [(i, (i + 1) % 28, (i + 1) % 28 + 28, i + 28) for i in range(28)], mat)
        p.box(.1, .28, -.016, -.01, .85, .90, C(90, 220, 160, emit=3)); f.fit(p, x, y, z, yaw)
    for i in range(6):
        for z in (0, 1.0): machine(-w / 2 + .85, 1.2 + i * .78, PI / 2, .05 + z, C(226, 228, 228, rough=.3)); machine(w / 2 - .85, 1.2 + i * .78, -PI / 2, .05 + z, C(196, 200, 204, rough=.25, metal=.7))
    f.fit(table(.5, .85, WHITE, ALU, True), -.1, 2.4); f.fit(table(.5, .85, WHITE, ALU, True), -.1, 3.4); f.fit(bench(1.6, PINE), 0, 5.6, .02); f.put("bagpack", .2, 5.5, .47, .3, 0, (.2, .3, .6))
    panels(f, w, d, h, 2, 3, (1.2, .3), 5000, 200, 9.0); f.person(-.9, 2.9, PI / 2, "look", bag="none"); f.person(.5, 5.2, 0, "phone", bag="none")


@shop("bistro", 8.0, 8.0, 3.2)
def bistro(f, w, d, h):
    room(f, w, d, h, C(120, 84, 56, rough=.4, k="wood"), C(58, 86, 78, rough=.7), C(222, 214, 198)); cl = C(244, 240, 232, rough=.85)
    for i, (x, y) in enumerate(((-2.6, 1.3), (0, 1.5), (2.6, 1.3), (-2.7, 3.4), (.1, 3.6), (2.7, 3.4))):
        f.fit(table(.4, .75, OAK, BLACK, False, cl if i % 2 else None), x, y); setting(f, x, y, .76, 2, .2, i % 2 == 0)
        for a in (0, PI): f.fit(chair(WALNUT, C(150, 60, 44, rough=.6)), x + .72 * math.cos(a), y, 0, a + PI / 2)
    f.fit(counter(5.0, 1.1, .6, WALNUT, C(40, 58, 54, rough=.4, k="tile10")), .4, d - 1.9, .02)
    for i in range(5): f.fit(stool(C(176, 112, 60, rough=.5), .74), -1.6 + i * 1.0, d - 2.35)
    f.box(-2.2, 3.0, d - .3, d - .04, .9, .94, WALNUT); f.box(-2.2, 3.0, d - .05, d - .02, .9, 2.6, C(200, 206, 208, rough=.05, metal=1))
    for z in (.95, 1.42, 1.9):
        f.box(-2.2, 3.0, d - .28, d - .05, z - .03, z, WALNUT)
        for i in range(38): f.put("glassbottle", -2.1 + i * .135, d - .16, z, 0, (i * 7) % 40, [(.05, .12, .05), (.35, .16, .04), (.55, .5, .4), (.2, .03, .03)][(i * 3 + int(z * 9)) % 4])
    pendants(f, (-2.6, 0, 2.6), 1.4, 1.95, 2400, 16, BRASS, .16); pendants(f, (-1.4, .4, 2.2), d - 1.9, 2.05, 2400, 14, BLACK, .15); f.lamp(0, 4.0, h - .1, 2700, 150, (6, 4)); f.lamp(.4, d - .5, 2.7, 2700, 30, (5, .1), (0, .4, -1))
    f.person(1.0, d - 1.2, 0, "wait", bag="none"); f.person(-1.8, 5.4, PI, "chat", bag="none"); f.person(1.9, 5.5, PI, "wait", bag="none"); f.person(-1.2, 2.4, 0, "wait", bag="none")


# ---------------------------------------------------------------- window displays, front at y = 0, goods from y = .15 to .75
def show(fn): SHOPS[fn.__name__] = lambda f, w, d, h: fn(f, f.rng); SIZE[fn.__name__] = (3.0, .8, 2.25); return fn


def dummy(f, x, y, yaw, seed, bottom, top, outer="none", fem=True, cols=None):
    """Shop figure: a body of World/people at rest, white, without hair and face, on a steel plate."""
    import people_body, people_wear
    v = people_wear.variant(seed, "summer", kind="adult", hat="none", hair="short", bag="none", glasses=0, bottom=bottom, outer=outer, scarf=False)
    yaw += PI; M = people_body.build(v, 0); V = np.array(M["v"], float); c, s = math.cos(yaw), math.sin(yaw); V = np.stack([x + V[:, 0] * c - V[:, 1] * s, y + V[:, 0] * s + V[:, 1] * c, V[:, 2] + .03], 1)
    names = list(M["mats"]); F_ = np.asarray(M["f"]); mt = np.asarray(M["mat"]); pal = dict(zip(("top", "bottom", "outer", "shoe"), cols or ((226, 214, 190), (60, 96, 104), (40, 50, 80), (120, 80, 50))))
    for i, n in enumerate(names):
        q = F_[mt == i]
        if not len(q) or n in ("Hair", "Eyes", "Lens"): continue
        k = n.lower(); body = any(t in k for t in ("skin", "hand", "head", "lip", "nail", "ear"))
        m = C(232, 230, 226, rough=.35) if body else C(*pal["shoe" if "sho" in k or "sole" in k else "bottom" if any(t in k for t in ("bottom", "trouser", "denim", "skirt", "leg", "short")) else "outer" if "outer" in k or "jacket" in k else "top"], rough=.85)
        u, inv = np.unique(q, return_inverse=True); f.m.add([tuple(p) for p in V[u]], [tuple(r) for r in inv.reshape(q.shape)], m)
    f.cyl(x, y, 0, .012, .19, ALU, 28)


def plinth(f, x, y, w, d, z, c=WHITE): f.box(x - w / 2, x + w / 2, y - d / 2, y + d / 2, 0, z, c, .006)


@show
def w_dresses(f, g):
    dummy(f, -.95, .42, .2, 11, "skirt", "shirt", cols=((226, 120, 92), (226, 120, 92), (0, 0, 0), (180, 150, 110))); dummy(f, 0.02, .5, -.1, 5, "skirt", "shirt", cols=((240, 236, 224), (60, 120, 124), (0, 0, 0), (200, 170, 130))); dummy(f, .98, .42, -.3, 23, "trousers", "shirt", cols=((222, 190, 90), (236, 230, 214), (0, 0, 0), (120, 80, 50)))
    plinth(f, -.48, .3, .34, .34, .4); f.put("bagpack", -.48, .3, .4, .2, 0, (.62, .36, .18)); plinth(f, .52, .28, .3, .3, .26); f.put("shoe", .47, .28, .26, .3, 0, (.7, .3, .2)); f.put("shoe", .58, .28, .26, .2, 0, (.7, .3, .2))


@show
def w_men(f, g):
    dummy(f, -.9, .45, .25, 31, "trousers", "shirt", cols=((236, 238, 236), (196, 178, 146), (40, 50, 80), (92, 60, 40))); dummy(f, .75, .45, -.25, 44, "shorts", "shirt", cols=((70, 104, 120), (226, 218, 200), (40, 50, 80), (240, 240, 236)))
    plinth(f, -.1, .4, .8, .4, .55, OAK)
    for i in range(3):
        for z in range(6): f.box(-.45 + i * .25, -.24 + i * .25, .28, .52, .555 + z * .032, .583 + z * .032, C(*[(48, 70, 96), (232, 228, 218), (150, 60, 50), (120, 134, 100)][(i + z // 3) % 4], rough=.9), .008)
    f.put("bagpack", 1.3, .35, 0, -.4, 0, (.25, .2, .15))


@show
def w_surf(f, g):
    for i, x in enumerate((-1.3, -.9, .95, 1.33)): f.put("surfboard", x, .6, 0, 0, 0, LINEN[(i * 3 + 1) % 8], (1, 1, .98 + .04 * i), pitch=-.08)
    f.box(-.6, .6, .3, .62, 0, .5, C(200, 164, 116, k="woodz"), .006)
    for i in range(4):
        for z in range(5): f.box(-.55 + i * .28, -.31 + i * .28, .34, .58, .5 + z * .034, .53 + z * .034, C(*[(230, 120, 90), (80, 170, 176), (240, 214, 120), (240, 238, 230)][(i + z // 2) % 4], rough=.85), .008)
    for i in range(4): f.tube([(-.45 + i * .3, .45, .67), (-.45 + i * .3, .45, .95 + .12 * (i % 2))], .008, OAK, 6); f.lathe([(.17, 0), (.165, .012), (.09, .02), (.085, .10), (0, .12)], C(220, 190, 140, rough=.85), 22, (-.45 + i * .3, .45, .95 + .12 * (i % 2)))


@show
def w_shoes(f, g):
    for k, (y, z) in enumerate(((.25, .35), (.45, .62), (.62, .90))):
        f.box(-1.4, 1.4, y - .12, y + .12, 0, z, C(236, 234, 228, rough=.4), .006)
        for i in range(7 - k): f.put("shoe", -1.2 + i * 2.4 / (6 - k), y, z, g.uniform(-.5, .5) + (.9 if i % 2 else -.9), 0, LINEN[(i * 3 + k) % 8], 1.05)
    f.quad((0, .74, 1.75), 1.5, .7, C(206, 74, 52, rough=.6)); f.quad((.2, .735, 1.78), .8, .3, C(240, 232, 214, rough=.6))


@show
def w_cakes(f, g):
    f.box(-1.45, 1.45, .12, .72, 0, .82, C(214, 226, 214, rough=.4, k="woodz"), .01); f.box(-1.5, 1.5, .08, .76, .82, .86, C(240, 238, 234, rough=.12), .006)
    for i, x in enumerate((-1.15, -.55, .1, .75, 1.22)):
        z = (.12, .26, .16, .3, .1)[i]; f.cyl(x, .4, .86, .86 + z, .03, CHROME, 14); f.lathe([(.2, .86 + z), (.21, .87 + z), (0, .875 + z)], C(244, 242, 238, rough=.1), 30, (x, .4, 0))
        if i % 2 == 0: f.put("cake", x, .4, .875 + z, i, 0, [(.86, .72, .55), (.35, .16, .08), (.9, .5, .45)][i // 2], 1.35)
        else:
            for q in range(6): f.put("croissant", x + .1 * math.cos(q * 1.05), .4 + .1 * math.sin(q * 1.05), .875 + z, q, 0, (.72, .42, .16), 1.0)
    for i in range(11): f.put("bun" if i % 3 else "loaf", -1.3 + i * .25, .2, .86, i * .4, 0, (.74, .46, .2), 1.0)


@show
def w_bottles(f, g):
    for z in (.18, .62, 1.06, 1.5):
        f.box(-1.42, 1.42, .3, .62, z - .025, z, WALNUT)
        for i in range(21): f.put("glassbottle", -1.33 + i * .133, .42 + .06 * (i % 2), z, 0, (i * 5) % 48, [(.06, .14, .06), (.4, .2, .05), (.6, .55, .45), (.22, .03, .04), (.75, .7, .6)][(i // 2 + int(z * 7)) % 5], 1.0 + .06 * ((i * 7) % 3))
    for x in (-1.44, 0, 1.44): f.box(x - .02, x + .02, .3, .62, 0, 1.9, WALNUT)


@show
def w_phones(f, g):
    f.fit(shelves(1.35, 1.7, .4, (.12, .5, .88, 1.26), ("box", "box"), 3), -.72, .3); f.fit(shelves(1.35, 1.7, .4, (.12, .5, .88, 1.26), ("box", "box"), 8), .72, .3)
    for i in range(9): f.put("phone", -1.2 + i * .3, .22, .9, 0, i, (.1, .1, .12), 1.3, pitch=-.25)
    for i in range(3): f.put("suitcase", -1.0 + i * 1.0, .2, 0, .15 * (i - 1), 0, LINEN[i + 1], .8)


@show
def w_plants(f, g):
    for i, (x, k, r, z) in enumerate(((-1.15, "tree", .22, .42), (-.4, "ball", .16, .3), (.55, "ball", .19, .36), (1.2, "tree", .2, .45))): f.fit(planter(r, z, k, C(*[(176, 98, 64), (228, 224, 214), (70, 84, 82), (206, 160, 110)][i], rough=.8), (.04 + .01 * i, .12, .03), i + 2), x, .42)
    f.fit(table(.3, .74, OAK, BLACK), .08, .42); f.put("cup", .0, .4, .76, 0, 0, (.9, .88, .84)); f.put("vase", .16, .46, .76, 0, 0, (.2, .4, .42), .7)


@show
def w_jewels(f, g):
    f.box(-1.45, 1.45, .1, .74, 0, .8, C(36, 38, 46, rough=.5), .01); vel = C(30, 40, 62, rough=.95, k="fabric")
    for k, (y, z) in enumerate(((.22, .84), (.42, .98), (.6, 1.12))):
        f.box(-1.4, 1.4, y - .1, y + .1, .8, z, vel, .004)
        for i in range(12): f.put(("ringbox", "watch", "ringbox")[k], -1.28 + i * .233, y, z, 0, 0, [(.7, .1, .12), (.9, .88, .8), (.12, .14, .2)][i % 3], 1.25)
    for x in (-.9, 0, .9): f.lathe([(.09, 1.12), (.1, 1.2), (.13, 1.3), (.06, 1.42), (.05, 1.5), (0, 1.51)], C(226, 220, 208, rough=.7), 26, (x, .62, 0)); f.put("necklace", x, .55, 1.3, 0, 0, (.9, .7, .3), 1.1)


@show
def w_books(f, g):
    f.fit(table(.42, .7, OAK, OAK, True), -.75, .42); f.fit(table(.42, .7, OAK, OAK, True), .75, .42)
    for s in (-.75, .75):
        for i in range(4): f.put("bookstack", s - .28 + (i % 2) * .5, .3 + (i // 2) * .28, .71, g.uniform(-.3, .3), 40 + i, LINEN[i], 1.1)
    for i in range(7): f.put("magazine", -1.2 + i * .4, .2, .02 + .0, 0, 128 + i * 3, (1, 1, 1), 1.6, pitch=-.2)
    for i in range(5): f.put("magazine", -1.0 + i * .5, .45, 1.02, 0, 140 + i * 2, (1, 1, 1), 1.5, pitch=-.15)


@show
def w_souvenirs(f, g):
    f.box(-1.45, 1.45, .66, .70, .3, 2.2, C(180, 182, 184, rough=.5))
    for i in range(6):
        for j in range(2): f.put("shirt", -1.15 + i * .46, .58, 2.1 - j * .82, g.uniform(-.06, .06), 0, [(.85, .2, .25), (.1, .5, .6), (.9, .88, .8), (.95, .7, .1), (.9, .4, .6), (.08, .1, .2)][(i + j * 2) % 6])
    f.box(-1.3, 1.3, .2, .45, 0, .32, WHITE, .006)
    for i in range(9): f.put("plush" if i % 3 == 0 else "vase" if i % 3 == 1 else "cup", -1.15 + i * .29, .32, .32, g.uniform(-.4, .4), 0, LINEN[i % 8], 1.0)


@show
def w_fruit(f, g):
    f.box(-1.45, 1.45, .3, .72, 0, .7, C(70, 120, 76, rough=.7, k="woodz"), .01); ks = ("fruit", "lemon", "fruit", "banana", "fruit", "lemon"); cs = ((.75, .14, .06), (.9, .72, .08), (.9, .42, .04), (.9, .7, .1), (.35, .5, .1), (.35, .55, .08))
    for i in range(6):
        x = -1.2 + i * .48; f.box(x - .22, x + .22, .1, .7, .3, .36, PINE, .004)
        for a in range(5):
            for b in range(4 if ks[i] != "banana" else 2): f.put(ks[i], x - .17 + a * .085, .16 + b * (.15 if ks[i] != "banana" else .28), .37 + b * .1, g.uniform(0, 6), 0, cs[i], 1.0)
    for x in (-1.0, 0, 1.0): f.put("greens", x, .6, .70, 0, 0, (.1, .3, .06), 1.4)


# ---------------------------------------------------------------- Blender
def bake(names):
    import bpy, stores, stores_places, stores_shops                                                                      # noqa: F401,E401
    for mod in (stores_places, stores_shops):                                                                             # no shopfront, no awning: the city builds those itself, and behind them the sides towards the street would be cut open and black
        for n in ("front", "awning", "lightbox", "poster"): setattr(mod, n, lambda *a, **k: None)
    os.makedirs(OUT, exist_ok=True)
    for k in names or ROOMS + SHOWS:
        path = os.path.join(OUT, k + ".npz")
        if os.path.exists(path): continue
        t0 = time.time(); S = k in SHOWS; bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; w, d = SIZE[k][:2]; hh = SHOW_H if S else H; q = float(os.environ.get("SHRINK", .75)); px = tuple(int(v * q) for v in (SPX if S else PX))
        st = stores.Street("fr_" + k, seed=11); st.add(k, at=(0, 0, 0), people=not S); st.build(sc.collection, camera=(0, -CAM, EYE), season="summer"); st.set_env(hour=13, wet=0, grime=.2, gain=1.0)
        cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam; cam.location, cam.rotation_euler = (0, -CAM, EYE), (PI / 2, 0, 0); c = cam.data
        at = SHOW_AT if S else 0.0; c.clip_start, c.sensor_fit, c.sensor_width, c.lens = (.1 if S else CAM + (.06 if k in ("diner", "bakery") else -.05))      , "HORIZONTAL", 36, 36 * (CAM + at) / w; c.shift_y = (hh / 2 - EYE) / w      # the picture covers w x hh metres at depth `at`
        sc.render.resolution_x, sc.render.resolution_y = px; r = (hh / w) / (px[1] / px[0]); sc.render.pixel_aspect_y, sc.render.pixel_aspect_x = max(r, 1), max(1 / r, 1)
        world = bpy.data.worlds.new("w"); world.use_nodes = True; bg = world.node_tree.nodes["Background"].inputs; bg[0].default_value, bg[1].default_value = (.75, .85, 1, 1), 1.0; sc.world = world
        if S:
            for p, e in (((0, -1.6, 2.9), 60), ((-1.6, -.5, 2.6), 22)):
                l = bpy.data.lights.new("l", "AREA"); l.size, l.energy, l.color = 1.2, e, (1, .9, .78); o = bpy.data.objects.new("l", l); o.location = p; o.rotation_euler = (math.radians(35) if p[0] == 0 else .3, -.5 if p[0] else 0, 0); sc.collection.objects.link(o)
            sc.render.film_transparent = True
        sc.render.engine = "CYCLES"; cy = sc.cycles; cy.device = "CPU"; cy.samples, cy.use_adaptive_sampling, cy.adaptive_threshold, cy.use_denoising, cy.transparent_max_bounces, cy.max_bounces = int(os.environ.get("SPP", 12)), True, .08, True, 24, 4
        sc.view_settings.view_transform = "Standard"; sc.render.image_settings.file_format, sc.render.image_settings.color_depth, sc.render.image_settings.color_mode = "OPEN_EXR", "16", "RGBA"; tmp = sc.render.filepath = os.path.join(OUT, k + ".exr")
        bpy.ops.render.render(write_still=True); im = bpy.data.images.load(tmp); a = np.empty(px[0] * px[1] * im.channels, np.float32); im.pixels.foreach_get(a); a = a.reshape(px[1], px[0], im.channels)[::-1]
        np.savez_compressed(path, a=a.astype(np.float16)); os.remove(tmp); print("BAKED", k, w, d, round(time.time() - t0), "s", flush=True)


def sheets():
    from PIL import Image
    os.makedirs(SRC, exist_ok=True); enc = lambda A: np.where(A <= .0031308, A * 12.92, 1.055 * np.maximum(A, 1e-9) ** (1 / 2.4) - .055)
    def sheet(names, px, cols, cut):
        out = np.zeros((px[1] * (len(names) // cols), px[0] * cols, 4 if cut else 3), np.uint8)
        for i, k in enumerate(names):
            p, q_ = os.path.join(OUT, k + ".npz"), os.path.join(BAKED, k + ".npy")
            if not os.path.exists(p) and (cut or not os.path.exists(q_)): print("MISSING", k); continue
            a = np.maximum(np.nan_to_num((np.load(p)["a"] if os.path.exists(p) else np.load(q_)).astype(np.float32)), 0)
            if a.shape[1] != px[0]: a = np.stack([np.asarray(Image.fromarray(a[..., c]).resize(px, Image.LANCZOS)) for c in range(a.shape[2])], -1).clip(0)
            al = np.clip(a[..., 3:4], 0, 1) if cut else np.ones_like(a[..., :1]); rgb = a[..., :3] / np.maximum(al, .02) if cut else a[..., :3]
            m = rgb.mean(-1)[al[..., 0] > .5]; rgb = rgb * (.30 / max(float(np.median(m)), 1e-4)); rgb = np.clip(rgb * (1 + rgb / 6) / (1 + rgb), 0, 1)                    # one exposure for all, lamps roll off
            if cut:                                               # colour runs on past the cut edge: no dark seam when the picture is made smaller
                from scipy.ndimage import distance_transform_edt as edt
                j = edt(al[..., 0] < .6, return_distances=False, return_indices=True); rgb = np.where(al > .6, rgb, rgb[j[0], j[1]])
            y, x = i // cols * px[1], i % cols * px[0]; q = (enc(rgb) * 255 + .5).astype(np.uint8); out[y:y + px[1], x:x + px[0]] = np.dstack([q, (al * 255 + .5).astype(np.uint8)]) if cut else q
        return Image.fromarray(out)
    sheet(ROOMS, (768, 384), 4, False).save(os.path.join(SRC, "rooms.webp"), quality=86, method=6); sheet(SHOWS, (768, 576), 4, True).save(os.path.join(SRC, "shows.webp"), quality=86, method=6, exact=True)


if __name__ == "__main__":
    a = sys.argv[sys.argv.index("bake") + 1:] if "bake" in sys.argv else None
    bake(a) if a is not None else sheets()
