"""Tokyo and New York hero stores. Each function fills an F: front on y=0, room behind it, pavement in front (y<0), x right seen from the street."""
import math

from stores import ALU, BLACK, BRASS, C, CHROME, DARK, F, GREY, OAK, OFF, PINE, STEEL, TUBE, WALNUT, WARM, WHITE, shop, size
from stores_fit import (bench, bin_, cased, chair, counter, fill, flowers, fridge, gondola, magrack, panels, pendants, planter, produce, rail, sandwich, setting, shelves, stool, table, till, tracks, umbrella)

PI = math.pi


# ---------------------------------------------------------------- shell
def room(f, w, d, h, floor, wall, ceil=WHITE, outer=C(120, 116, 110, rough=.8, k="out")):
    f.box(-w / 2, w / 2, 0, d, -.12, .02, floor)
    f.box(-w / 2, w / 2, 0, d, h, h + .1, ceil)
    f.box(-w / 2, w / 2, d, d + .12, 0, h, wall)
    for s in (-1, 1):
        a, b = sorted((s * w / 2, s * (w / 2 - .10)))
        f.box(a, b, .02, d, 0, h, wall)
        f.box(s * w / 2 - .004, s * w / 2 + .004, 0, d + .12, -1.0, h + .1, outer)


def front(f, w, h, segs, head=2.65, frame=ALU, pier=.28, band=C(210, 208, 200, rough=.5, k="out"), riser=.12, base=None, y=.06, transom=None):
    """Shop front between two piers. segs: [(kind, width)] left to right as shares of the clear width; kind glass, door (hinged), auto (sliding pair), open, wall."""
    f.band = band
    f.box(-w / 2, w / 2, -.07, .28, head, h + 1.25, band, .012)             # sign band: also hides the footing of the building above
    for s in (-1, 1):
        a, b = sorted((s * w / 2, s * (w / 2 - pier)))
        f.box(a, b, -.05, .28, 0, head, band, .012)
    x0, W = -w / 2 + pier, w - 2 * pier
    tot = sum(q[1] for q in segs)
    f.box(x0, x0 + W, y - .04, y + .04, head - .07, head, frame, .006)
    for kind, share in segs:
        sw = W * share / tot
        x1 = x0 + sw
        if kind != "open":
            for x in (x0, x1):
                f.box(x - .025, x + .025, y - .045, y + .045, 0, head, frame, .006)
        if kind == "glass":
            f.box(x0, x1, y - .06, y + .10, 0, riser, base or frame, .006)
            n = max(1, round(sw / 2.0))
            for i in range(n):
                a, b = x0 + i * sw / n, x0 + (i + 1) * sw / n
                pane(f, a, b, riser, head - .07, y)
                if i:
                    f.box(a - .02, a + .02, y - .035, y + .035, riser, head, frame, .005)
            if transom:
                f.box(x0, x1, y - .035, y + .035, transom - .025, transom + .025, frame, .005)
        elif kind in ("door", "auto"):
            dh = min(2.25, head - .1)
            f.box(x0, x1, y - .035, y + .035, dh, dh + .05, frame, .005)
            pane(f, x0, x1, dh + .05, head - .07, y)
            f.box(x0, x1, y - .10, y + .3, .018, .026, C(70, 70, 72, rough=.45, metal=.6), .003)
            if kind == "auto":                                             # both leaves half open: somebody has just walked in
                for s, k in ((-1, .30), (1, .30)):
                    c = (x0 + x1) / 2 + s * sw * (.25 + k * .5)
                    leaf(f, c - sw / 4, c + sw / 4, dh, y + .07, frame, .035, False)
            else:
                leaf(f, x0 + .03, x1 - .03, dh, y, frame, .07, True)
        elif kind == "wall":
            f.box(x0, x1, y - .06, y + .1, 0, head, base or band, .006)
        x0 = x1


def pane(f, a, b, z0, z1, y):
    f.add([(a, y, z0), (b, y, z0), (b, y, z1), (a, y, z1)], [(0, 1, 2, 3)], "glass", tuv=[(a, z0, 0), (b, z0, 0), (b, z1, 0), (a, z1, 0)])


def leaf(f, a, b, h, y, frame, t, bar):
    for q in ((a, a + t, .03, h), (b - t, b, .03, h), (a, b, .03, .03 + t * 1.6), (a, b, h - t, h)):
        f.box(q[0], q[1], y - .02, y + .02, q[2], q[3], frame, .005)
    pane(f, a + t, b - t, .03 + t * 1.6, h - t, y)
    if bar:
        for s in (-1, 1):
            f.tube([(b - t - .05, y + s * .065, .85), (b - t - .05, y + s * .065, 1.35)], .011, STEEL, 8)
            for z in (.88, 1.32):
                f.tube([(b - t - .05, y, z), (b - t - .05, y + s * .065, z)], .007, STEEL, 6)


def lightbox(f, name, z, w, x=0.0, emit=2.6, d=.22, y=-.07, side=DARK, watts=60, kelvin=5000, h=None):
    """Lit fascia: a real box with a printed face, end caps, and a lamp that puts its light on the pavement."""
    W, H = size(name)
    h = h or H * w / W
    f.box(x - w / 2 - .02, x + w / 2 + .02, y - d, y, z - h / 2 - .02, z + h / 2 + .02, side, .008)
    f.sign(name, x, y - d - .003, z, w, emit=emit * .42, h=h)
    f.lamp(x, y - d - .05, z, kelvin, watts, (w * .9, h * .8), (0, -1, -.75), 170)
    return h


def awning(f, w, z, d=1.3, drop=.55, col=C(18, 84, 52, rough=.8, k="out"), name=None, val=.62, ends=True, y=-.06, lamp=0):
    """Canvas awning on a frame with a straight valance; name = sign printed on the valance."""
    v = [(-w / 2, y, z), (w / 2, y, z), (w / 2, y - d, z - drop), (-w / 2, y - d, z - drop)]
    f.add(v + [(a, b, c - .012) for a, b, c in v], [(0, 3, 2, 1), (4, 5, 6, 7)], col)
    if name:
        f.sign(name, 0, y - d - .004, z - drop - val / 2, w, h=val)
        f.add([(-w / 2, y - d, z - drop - val), (w / 2, y - d, z - drop - val), (w / 2, y - d, z - drop), (-w / 2, y - d, z - drop)], [(3, 2, 1, 0)], col)
    else:
        n = int(w / .22)
        for i in range(n):                                                 # scalloped edge
            a, b = -w / 2 + i * w / n, -w / 2 + (i + 1) * w / n
            f.add([(a, y - d, z - drop), (a, y - d, z - drop - val * .7), ((a + b) / 2, y - d - .004, z - drop - val), (b, y - d, z - drop - val * .7), (b, y - d, z - drop)], [(0, 1, 2, 3, 4)], col)
    if ends:
        for s in (-1, 1):
            f.add([(s * w / 2, y, z), (s * w / 2, y - d, z - drop), (s * w / 2, y - d, z - drop - (val if name else 0)), (s * w / 2, y, z - drop - (val if name else 0))], [(0, 1, 2, 3) if s < 0 else (3, 2, 1, 0)], col)
    for s in (-1, 0, 1):
        f.tube([(s * (w / 2 - .05), y, z - drop - .02), (s * (w / 2 - .05), y - d + .02, z - drop - .02)], .014, GREY, 6)
    if lamp:
        f.lamp(0, y - d * .5, z - drop + .05, 3500, lamp, (w * .8, .1), (0, -.1, -1), 170)


def neon(f, name, x, z, w=None, y=.13, emit=4.5, watts=4, col=(1, .25, .15)):
    f.sign(name, x, y, z, w, emit=emit)
    f.sign(name, x, y + .002, z, w, emit=emit)
    f.lamp(x, y - .10, z, col, watts, (.4, .2), (0, -1, 0), 160)


def poster(f, name, x, z, w=.5, yaw=0.0, y=.045):
    f.sign(name, x, y, z, w, yaw)


def soffit(f, w, y, z, n, d=.9, kelvin=4000, watts=30):
    """Downlights in the overhang: they make the bright strip of pavement in front of a shop at night."""
    for i in range(n):
        x = -w / 2 + (i + .5) * w / n
        f.lathe([(.055, z - .002), (.05, z + .01), (0, z + .012)][::-1], C(255, 240, 216, emit=22), 14, (x, y, 0))
        f.lathe([(.055, z - .003), (.07, z - .003), (.07, z)], WHITE, 14, (x, y, 0))
    f.lamp(0, y, z - .02, kelvin, watts, (w * .85, .15), (0, -.25, -1), 150)


# ---------------------------------------------------------------- Tokyo
@shop("konbini", 11.0, 8.5, 2.85)
def konbini(f, w, d, h):
    room(f, w, d, h, C(216, 214, 206, rough=.16, k="tile"), C(236, 236, 230), WHITE)
    band = C(228, 228, 224, rough=.35, k="out")
    front(f, w, h, [("glass", 5.6), ("auto", 1.9), ("glass", 2.9)], 2.55, ALU, .22, band, .10)
    lightbox(f, "konbini", 3.18, w - .3, h=.95, emit=3.0, watts=150)
    panels(f, w, d, h, 4, 4, (1.3, .24), 5000, 330, 10)
    # magazine rack along the window, seen from behind in every real one: here the covers of the back tier face the street
    for i in range(3):
        f.fit(magrack(1.75, 1.10, 3, f"m{i}"), -4.25 + i * 1.8, .24, .02, 0)
    f.person(-3.1, 1.15, 0, "phone", bag="none")
    f.person(-1.5, 1.2, .1, "look")
    # islands
    for i, y in enumerate((2.7, 4.6)):
        for j in range(2):
            f.fit(gondola(2.4, 1.35, [("snack", "snack", "box", "tin"), ("dry", "jar", "tin", "box")][(i + j) % 2], f"g{i}{j}", (0, 1, 15)), -3.6 + j * 2.75, y, .02)
    # chillers across the back wall, open multideck for meals on the left
    for i in range(5):
        f.fit(fridge(1.5, 2.1, .75, seed=f"f{i}", kinds=("drink", "drink", "milk", "soda", "drink") if i < 3 else ("beer", "soda", "drink"), levels=5), -2.2 + i * 1.53, d - .80, .02)
    f.sign("k_drink", .9, d - .84, 2.36, 3.4, emit=2.0)
    for i in range(3):
        f.fit(fridge(1.5, 1.9, .8, seed=f"o{i}", kinds=("oni", "meal", "meal", "oni", "milk"), levels=5, open_=True, glow=7), -w / 2 + .92, 2.2 + i * 1.55, .02, PI / 2)
    f.sign("k_tray", -w / 2 + .14, 3.8, 2.15, 4.2, PI / 2, 2.0)
    # counter on the right with till, hot cabinet, coffee machine, tobacco wall
    f.fit(counter(4.6, .98, .62, OFF, C(232, 230, 224, rough=.3)), 3.55, 3.2, .02, -PI / 2)
    for y in (2.2, 3.7):
        f.fit(till(), 3.62, y, 1.0, -PI / 2)
    f.fit(cased(.95, 1.52, .5, "cake", "hot", STEEL, 9), 3.55, 5.05, .02, -PI / 2)
    f.sign("k_hot", 3.52, 5.05, 1.68, .9, -PI / 2, 2.0)
    f.fit(shelves(4.2, 2.1, .30, (.98, 1.22, 1.46, 1.70, 1.94), ("box",), "tob", None, DARK, DARK, 1), w / 2 - .42, 3.4, .02, -PI / 2)
    f.box(3.4, 3.95, .75, 1.35, .02, .92, C(80, 60, 50, rough=.4), .01)        # self-service coffee
    f.box(3.45, 3.90, .80, 1.25, .92, 1.62, C(40, 38, 38, rough=.25), .02)
    f.box(3.55, 3.80, .795, .80, 1.35, 1.52, C(110, 170, 220, emit=1.6))
    poster(f, "k_coffee", 3.68, 1.9, .36, 0, .8)
    f.person(4.35, 2.3, PI / 2 + .1, "wait", hat="none", bag="none")
    f.person(2.75, 2.35, -PI / 2, "strap")
    f.person(-.2, d - 1.6, PI, "look")
    f.fit(umbrella_bin(), 1.05, .55, .02)
    # on the glass and outside
    for i, n in enumerate(("k_onigiri", "k_nikuman", "k_nenga", "k_coffee", "k_job")):
        poster(f, n, (-4.9, -4.25, .15, 4.35, 4.95)[i], 1.95 if i < 3 else 1.55, .5)
    f.sign("k_push", 1.62, .05, 1.35, .24)
    f.sign("k_camera", 2.45, .045, 1.9, .24)
    f.sign("payment", 2.45, .045, 1.5, .24)
    f.sign("k_services", 3.7, .045, 2.32, 1.5)
    for i, c in enumerate((C(200, 60, 50, rough=.5), C(50, 90, 160, rough=.5), C(60, 130, 80, rough=.5))):
        f.fit(bin_(C(206, 208, 206, rough=.4)), 3.45 + i * .46, -.50, 0)
        f.box(3.45 + i * .46 - .17, 3.45 + i * .46 + .17, -.503, -.49, .55, .66, c)
    f.sign("k_trash", 3.91, -.56, 1.02, 1.3, back=.03)
    f.fit(planter(.2, .35, "box", C(120, 118, 114, rough=.8), seed=3), -5.0, -.32)
    f.lathe([(0, 0), (.14, 0), (.13, .02), (.03, .03), (.03, .85), (.10, .87), (.10, .95), (0, .95)], STEEL, 16, (2.7, -.35, 0))
    soffit(f, w, -.22, 2.545, 7, watts=60, kelvin=5000)


def umbrella_bin():
    f = F(4)
    f.box(-.32, .32, 0, .30, 0, .04, DARK, .005)
    for x in (-.31, .31):
        for y in (.01, .29):
            f.tube([(x, y, 0), (x, y, .55)], .008, STEEL, 6)
    for z in (.3, .55):
        f.tube([(-.31, .01, z), (.31, .01, z), (.31, .29, z), (-.31, .29, z), (-.31, .01, z)], .006, STEEL, 5, False)
    for i in range(9):
        x, y = -.24 + .06 * i, .08 + .14 * (i % 2)
        c = f.rng.choice([C(226, 232, 234, rough=.12), C(226, 232, 234, rough=.12), C(28, 34, 52, rough=.6), C(30, 30, 32, rough=.6)])
        f.lathe([(0, .05), (.012, .12), (.026, .62), (.012, .70), (.007, .72), (.007, .84)], c, 8, (x, y, 0))
        f.tube([(x, y, .82), (x, y, .88), (x + .03, y, .90), (x + .035, y, .86)], .008, BLACK if i % 2 else WHITE, 6)
    return f


def steam(f, x, y, z, w=.7, h=1.2, seed=0.0, n=3):
    for i in range(n):
        a = i * PI / n + seed
        c, s = math.cos(a) * w / 2, math.sin(a) * w / 2
        f.add([(x - c, y - s, z), (x + c, y + s, z), (x + c * 1.5, y + s * 1.5, z + h), (x - c * 1.5, y - s * 1.5, z + h)], [(0, 1, 2, 3)], "steam", tuv=[(-1, 0, seed + i), (1, 0, seed + i), (1, 1, seed + i), (-1, 1, seed + i)])


@shop("ramen", 5.2, 7.0, 2.75)
def ramen(f, w, d, h):
    dark = C(62, 38, 24, rough=.5, k="wood")
    darkv = C(62, 38, 24, rough=.5, k="woodz")
    room(f, w, d, h, C(74, 70, 66, rough=.4, k="tile"), C(206, 178, 130, rough=.7), C(70, 48, 32, rough=.6, k="wood"))
    front(f, w, h, [("glass", 2.7), ("open", 1.2), ("wall", .5)], 2.35, darkv, .22, dark, .75, darkv)
    lightbox(f, "ramen", 3.05, 4.3, emit=2.4, side=dark, watts=70, kelvin=3000)
    for i in range(7):                                                     # timber lattice in the window
        x = -2.3 + i * .16
        f.box(x, x + .035, -.01, .03, .75, 2.28, darkv, .004)
    f.tube([(.35, -.10, 2.26), (1.75, -.10, 2.26)], .014, PINE, 8)
    for i in range(4):                                                     # split curtain: four cloths, each with one letter, waving slightly
        x0 = .40 + i * .33
        n = 6
        v = []
        for a in range(n + 1):
            for b in range(5):
                X, Z = a / n, b / 4
                v.append((x0 + .315 * X, -.10 - .035 * math.sin(X * 5 + i) * Z - .03 * Z, 2.25 - .60 * Z))
        f.add(v, [(a * 5 + b, a * 5 + b + 1, (a + 1) * 5 + b + 1, (a + 1) * 5 + b) for a in range(n) for b in range(4)], "sign@noren", tuv=[((i + a / n) / 4, 1 - b / 4, 0) for a in range(n + 1) for b in range(5)])
    # counter with a raised shelf, stools, kitchen behind
    f.fit(counter(5.3, .98, .55, C(150, 100, 60, rough=.25, k="wood"), dark), -.35, 3.75, .02, -PI / 2)
    f.box(-.02, .28, 1.1, 6.4, 1.0, 1.18, dark, .006)
    for i in range(6):
        y = 1.5 + i * .85
        f.fit(stool(C(150, 26, 22, rough=.4), .70), -.95, y, .02)
        if i in (0, 1, 3, 4):
            f.person(-.98, y, -PI / 2, "chat" if i % 2 else "wait", z=-.12, bag="none")
            f.put("bowl", -.55, y, 1.0, i, 0, (.55, .06, .04) if i % 2 else (.08, .10, .26))
            f.put("glassware", -.50, y + .22, 1.0, 0, 0, (.62, .66, .66))
        for q, c in enumerate(((.10, .03, .01), (.55, .05, .03), (.70, .62, .5))):
            f.put("jar", -.12, y - .1 + q * .09, 1.0, 0, 119 + q, c, .7)
        f.lathe([(0, 1.0), (.035, 1.0), (.035, 1.11)], C(80, 50, 30), 10, (-.14, y + .25, 0))
        for q in range(7):
            f.tube([(-.14 + .012 * math.cos(q), y + .25 + .012 * math.sin(q), 1.02), (-.14 + .028 * math.cos(q), y + .25 + .028 * math.sin(q), 1.21)], .003, PINE, 4)
    f.box(1.55, 2.2, .9, 6.6, .02, .9, STEEL, .008)
    f.box(1.0, 2.45, 1.5, 6.0, 2.0, 2.4, STEEL, .02)
    for i, y in enumerate((1.7, 2.45, 3.2)):
        f.lathe([(0, .9), (.27, .9), (.28, 1.36), (.29, 1.37), (.27, 1.37), (.26, 1.30), (0, 1.30)], STEEL, 26, (1.87, y, 0))
        steam(f, 1.6, y, 1.34, .7, 1.2, i * 1.7, 4)
    for i in range(24):
        f.put("bowl", 2.35, 3.9 + .22 * (i % 8), .92 + .055 * (i // 8), 0, 0, (.55, .06, .04))
    f.person(1.15, 1.9, PI / 2 + .3, "wait", hat="none", bag="none")
    f.person(1.15, 3.3, -PI / 2, "look", bag="none")
    for i in range(8):
        f.sign(f"r_slip{i}", 1.0 - .003, 1.65 + i * .20, 2.2, .13, PI / 2 + PI)
    f.sign("r_menu", -w / 2 + .11, 2.6, 1.75, .8, PI / 2)
    f.sign("r_photo", -w / 2 + .11, 3.7, 1.75, .6, PI / 2)
    pendants(f, (-.55,), 1.7, 1.95, 2700, 45, C(150, 26, 22, rough=.4), .17, h)
    pendants(f, (-.55,), 3.2, 1.95, 2700, 45, C(150, 26, 22, rough=.4), .17, h)
    pendants(f, (-.55,), 4.7, 1.95, 2700, 45, C(150, 26, 22, rough=.4), .17, h)
    f.lamp(1.6, 3.5, 1.98, 4000, 130, (.4, 3.6))
    f.lamp(-1.2, 3.4, h - .05, 2700, 110, (1.6, 4.5))
    for i in range(6):                                                     # sake bottles and jars on a wall shelf, seen from the street
        f.box(-w / 2 + .10, -w / 2 + .32, 4.4, 6.6, 1.25 + (i % 2) * .45, 1.28 + (i % 2) * .45, dark) if i < 2 else None
    for i in range(18):
        f.put("glassbottle", -w / 2 + .21, 4.5 + (i % 9) * .24, 1.28 + (i // 9) * .45, PI / 2, 24 + i % 8, (.03, .05, .02), 1.15)
    # ticket machine, lantern, menu, crates outside
    f.box(1.98, 2.36, -.42, -.07, .1, 1.62, C(226, 226, 220, rough=.35), .012)
    for i in range(20):
        f.quad((2.05 + .08 * (i % 4), -.425, 1.42 - .10 * (i // 4)), .066, .07, C(*[(250, 240, 200), (250, 180, 170), (200, 230, 250)][i // 7], emit=1.4))
    f.sign("r_ticket", 2.17, -.424, 1.55, .36, emit=1.2)
    f.box(2.08, 2.26, -.43, -.41, .35, .45, BLACK, .004)
    for z, k in ((0, 0),):
        f.lathe([(.10, 1.52), (.17, 1.56), (.215, 1.70), (.225, 1.86), (.215, 2.02), (.17, 2.16), (.10, 2.20)], C(206, 40, 24, rough=.6, emit=2.2), 26, (-2.42, -.36, 0))
        for i in range(11):
            zz = 1.56 + i * .06
            r = .226 - .9 * (zz - 1.86) ** 2 * .55
            f.tube([(-2.42 + r * math.cos(t * .5236), -.36 + r * math.sin(t * .5236), zz) for t in range(13)], .003, C(150, 30, 20), 4, False)
        f.sign("r_lantern", -2.42, -.592, 1.86, .30, emit=2.2)
        for z0, z1 in ((1.48, 1.54), (2.18, 2.24)):
            f.cyl(-2.42, -.36, z0, z1, .115, BLACK, 20)
        f.box(-2.44, -2.40, -.38, .0, 2.26, 2.30, BLACK)
        f.lamp(-2.42, -.62, 1.8, (1, .22, .10), 10, (.3, .5), (0, -1, -.3), 170)
    f.sign("r_menu", -.72, -.075, .40, .44, back=.03)
    f.sign("r_open", 1.86, -.02, 1.62, .22)
    for i in range(3):
        f.put("crate", -2.2, -.35, .165 * i, 1.57, 0, (1, 1, 1), .85)
    f.fit(planter(.17, .3, "ball", seed=5), 1.62, -.30)
    soffit(f, w, -.2, 2.345, 3, watts=16, kelvin=2700)


@shop("arcade", 8.4, 8.0, 3.2)
def arcade(f, w, d, h):
    room(f, w, d, h, C(60, 56, 74, rough=.12, k="tile"), C(60, 40, 110, rough=.5), C(36, 34, 46))
    front(f, w, h, [("open", 1)], 3.0, ALU, .3, C(240, 60, 130, rough=.3, k="out"), .1)
    lightbox(f, "arcade", 3.75, w - .3, emit=3.6, h=1.15, watts=160)
    for i in range(int(w / .16)):                                          # chaser bulbs round the opening
        x = -w / 2 + .1 + i * .16
        f.lathe([(0, 0), (.022, .01), (.022, .03), (0, .045)], C(255, 214, 140, emit=16), 8, (x, -.12, 3.02))
    pals = [(.85, .10, .30), (.10, .45, .85), (.90, .70, .10), (.25, .70, .35), (.60, .25, .80), (.92, .88, .82)]
    body = [C(240, 60, 130, rough=.25), C(40, 120, 220, rough=.25), C(250, 200, 40, rough=.25), C(250, 250, 250, rough=.25)]
    r = f.rng
    k = 0
    for row, (y, n) in enumerate(((.75, 5), (2.9, 5), (5.2, 5))):
        for i in range(n):
            x = -3.35 + i * 1.62 + (.0 if row != 1 else .1)
            if row == 0 and i == 2:
                continue
            m = F(k)
            b = body[(k * 3) % 4]
            m.box(-.55, .55, 0, .95, 0, .80, b, .02)
            m.box(-.55, .55, 0, .95, 1.90, 2.12, b, .02)
            for a in (-.53, .53):
                for c in (.02, .93):
                    m.box(a - .02, a + .02, c - .02, c + .02, .8, 1.9, CHROME, .005)
            m.quad((0, .01, 1.35), 1.04, 1.1, "vitrine")
            for s in (-1, 1):
                m.quad((s * .54, .475, 1.35), .9, 1.1, "vitrine", s * PI / 2)
            m.quad((0, .945, 1.35), 1.0, 1.1, C(236, 240, 250, emit=.25))
            m.sign("a_ufo", 0, -.004, 2.01, 1.06, emit=1.3)
            m.box(-.5, .5, .05, .9, 1.88, 1.898, C(250, 250, 255, emit=8))
            m.box(-.42, .42, -.20, .0, .74, .82, C(40, 40, 46, rough=.3), .01)
            for a, c in ((-.2, C(250, 60, 40, emit=4)), (0, C(60, 200, 90, emit=4))):
                m.lathe([(.035, .82), (.032, .842), (0, .846)], c, 14, (a, -.10, 0))
            m.tube([(0, .45, 1.88), (0, .45, 1.62)], .012, CHROME, 8)       # claw
            m.cyl(0, .45, 1.55, 1.63, .05, CHROME, 14)
            for q in range(3):
                t = q * 2.094
                m.tube([(.045 * math.cos(t), .45 + .045 * math.sin(t), 1.56), (.12 * math.cos(t), .45 + .12 * math.sin(t), 1.49), (.07 * math.cos(t), .45 + .07 * math.sin(t), 1.40)], .008, CHROME, 6)
            c = pals[r.randrange(6)]
            c2 = pals[r.randrange(6)]
            for q in range(26):
                lay = q // 12
                m.put("plush", r.uniform(-.40, .40), r.uniform(.15, .85), .80 + lay * .11, r.uniform(-1, 1), 0, c if q % 2 else c2, r.uniform(.85, 1.15), pitch=r.uniform(-.5, .5), roll=r.uniform(-.5, .5))
            m.lamp(0, .45, 1.86, 5000, 2.6, (.8, .7))
            m.lamp(0, -.02, 2.0, (1, .35, .6), 4, (.9, .15), (0, -1, -.4), 160)
            f.fit(m, x, y, .02, 0)
            k += 1
    for i, x in enumerate((-2.55, .7, 2.3)):
        f.person(x, .28, PI, ("wait", "look", "chat")[i])
    f.person(-.2, 2.3, 0, "phone")
    for i in range(4):
        f.box(-w / 2, w / 2, 1.0 + i * 1.8, 1.05 + i * 1.8, h - .06, h - .03, C(*[(255, 70, 170), (60, 200, 255)][i % 2], emit=14))
    f.lamp(0, 3.5, h - .1, 5000, 160, (w * .8, 5))
    f.lamp(0, 1.5, h - .1, (1, .30, .65), 45, (w * .8, .4))
    for i in range(2):                                                     # capsule machines by the pier
        for z in range(3):
            x = 3.55 + (i - .5) * .34
            f.box(x - .16, x + .16, -.42, -.09, .10 + z * .46, .54 + z * .46, [C(240, 240, 240, rough=.3), C(220, 40, 50, rough=.3)][(i + z) % 2], .01)
            f.quad((x, -.425, .41 + z * .46), .27, .2, "print", third=32 + 5 * z + i)
            f.lathe([(.035, 0), (.03, .02), (0, .022)], CHROME, 12, (x, -.45, .20 + z * .46))
    f.sign("a_floors", -3.75, -.38, 1.35, .62, back=.08, emit=1.4)
    f.box(-4.06, -3.44, -.36, -.28, 0, .7, DARK, .01)
    poster(f, "a_new", 3.98, 2.3, .34, y=-.06)
    soffit(f, w, -.2, 2.99, 6, watts=40, kelvin=5000)


@shop("drugstore", 8.2, 8.0, 2.85)
def drugstore(f, w, d, h):
    room(f, w, d, h, C(222, 220, 212, rough=.15, k="tile"), C(240, 238, 230), WHITE)
    front(f, w, h, [("glass", 2.0), ("open", 4.2), ("glass", 1.3)], 2.6, ALU, .2, C(250, 208, 50, rough=.4, k="out"), .1)
    lightbox(f, "drug", 3.25, w - .3, emit=2.8, h=1.05, watts=130)
    panels(f, w, d, h, 3, 4, (1.3, .24), 5000, 300, 10)
    r = f.rng
    for i in range(3):
        for j in range(2):
            f.fit(gondola(2.4, 1.65, [("care", "box", "box", "care"), ("box", "care", "dry", "box")][(i + j) % 2], f"d{i}{j}", "red"), -2.6 + i * 2.55, 2.9 + j * 2.7, .02, PI / 2)
    f.fit(shelves(7.6, 2.3, .4, (.12, .5, .88, 1.26, 1.64, 2.0), ("box", "care", "dry", "box"), "back", "red"), 0, d - .42, .02)
    f.sign("d_rx", 1.8, d - .46, 2.55, 2.0, emit=2.2)
    # wagons and towers of boxes on the pavement, hand-lettered price boards everywhere
    for i, (x, k) in enumerate(((-3.2, "dry"), (-1.9, "care"), (2.75, "snack"))):
        g = shelves(1.2, 1.35, .5, (.35, .62, .89, 1.12), (k, "box", k), f"w{i}", (0, 1, 15), C(250, 210, 50, rough=.4), C(250, 226, 80, rough=.5), 2)
        for a in (-.5, .5):
            for b in (.08, .42):
                g.lathe([(0, 0), (.04, .02), (.04, .06), (0, .08)], BLACK, 10, (a, b, 0))
        g.sign(f"d_pop{i}", -.32, .02, 1.58, .5, back=.01)
        g.sign(f"d_pop{i + 3}", .32, .02, 1.58, .5, back=.01)
        g.tube([(-.32, .04, 1.3), (-.32, .04, 1.45)], .006, STEEL)
        g.tube([(.32, .04, 1.3), (.32, .04, 1.45)], .006, STEEL)
        f.fit(g, x, -.78 if i < 2 else -.72, 0)
    for i in range(5):                                                     # stacked tissue and detergent cartons
        for z in range(4 - i % 2):
            f.put("bigbox", -.75 + (i % 3) * .21, -.42 - .08 * (i // 3), z * .27, r.uniform(-.05, .05), 74 + (i * 3) % 20, (.75, .74, .7))
    for i in range(6):
        f.sign(f"d_pop{i}", -1.7 + i * .66, .02, 2.38 + .05 * (i % 2), .55, r.uniform(-.06, .06))
    f.sign("d_sale", 0, -.32, 2.42, 2.6)
    f.sign("d_tax", -3.05, .045, 2.2, 1.3)
    f.sign("d_rx", 3.35, .045, 2.2, .95)
    f.fit(counter(2.6, .98, .6, OFF, C(12, 128, 80, rough=.35)), 3.0, 5.0, .02, -PI / 2)
    f.fit(till(), 3.05, 4.7, 1.0, -PI / 2)
    f.person(3.65, 4.8, PI / 2, "wait", bag="none")
    f.person(.2, 1.5, PI + .3, "look")
    f.person(-1.2, 1.9, 1.2, "phone")
    f.person(1.6, -.75, PI - .3, "look")
    soffit(f, w, -.2, 2.595, 5, watts=50, kelvin=5000)


# ---------------------------------------------------------------- New York
@shop("deli", 7.0, 9.0, 3.0)
def deli(f, w, d, h):
    room(f, w, d, h, C(196, 188, 170, rough=.3, k="checker"), C(230, 224, 206, rough=.5), C(214, 212, 204, rough=.6, k="tile"))
    front(f, w, h, [("glass", 2.3), ("door", 1.05), ("glass", 2.9)], 2.75, C(150, 152, 152, rough=.35, metal=.8), .26, C(90, 48, 36, rough=.8, k="brick"), .55, C(130, 132, 132, rough=.4, metal=.7), transom=2.3)
    awning(f, w - .1, 3.35, 1.25, .40, AWN, "deli", .66, lamp=90)
    f.fit(produce(["orange", "apple", "banana", "lemon", "lime", "tomato", "avocado", "plum", "mango", "grapefruit", "peach", "lettuce"], 2.6, 3, 1, cards=(3, 4, 5)), 1.75, -1.18, 0)
    f.sign("d_fruit", 2.6, -1.22, .22, .5)
    f.fit(flowers(1.9, 3, 2, (6, 5)), -2.25, -1.05, 0)
    f.sign("d_flower", -2.9, -.12, 1.62, .5)
    f.box(-3.42, -3.0, -.75, -.2, 0, 1.0, C(230, 234, 236, rough=.3), .02)      # ice chest
    f.sign("d_ice", -3.21, -.753, .75, .4)
    panels(f, w, d, h, 2, 4, (1.2, .3), 4000, 210, 8)
    f.fit(counter(4.6, 1.05, .6, STEEL, C(120, 40, 34, rough=.4)), -2.05, 3.6, .02, PI / 2)
    f.fit(cased(2.2, 1.35, .7, "cake", 3, STEEL, 8), -2.0, 4.9, .02, PI / 2)
    f.fit(till(), -2.05, 2.1, 1.07, PI / 2)
    f.sign("d_board", -w / 2 + .12, 3.9, 2.35, 2.6, PI / 2, 1.8)
    f.person(-2.9, 2.2, -PI / 2, "wait", bag="none")
    f.person(-2.9, 4.4, -PI / 2, "look", bag="none")
    f.person(-1.3, 2.2, PI / 2, "coffee")
    f.fit(gondola(2.4, 1.5, ("snack", "tin", "jar", "dry"), 5, (4, 5)), .55, 3.4, .02, PI / 2)
    f.fit(gondola(2.4, 1.5, ("dry", "snack", "tin", "snack"), 6, (4, 5)), .55, 5.9, .02, PI / 2)
    for i in range(4):
        f.fit(fridge(1.5, 2.1, .75, ("beer", "soda", "drink", "soda", "beer"), f"b{i}", 2, BLACK, 5, (4, 5)), w / 2 - .86, 2.4 + i * 1.53, .02, -PI / 2)
    for i in range(3):
        f.fit(fridge(1.5, 2.1, .75, ("soda", "drink", "beer"), f"c{i}", 2, BLACK, 5, (4, 5)), -1.5 + i * 1.53, d - .85, .02)
    f.fit(shelves(2.6, .80, .35, (.10, .36, .62), ("snack", "soda", "tin"), 9, None), 1.7, .16, .5)
    f.lamp(0, .13, 2.6, 4000, 30, (5.6, .05), (0, .12, -1), 170)
    f.fit(shelves(1.9, .80, .35, (.10, .36, .62), ("dry", "jar", "tin"), 10, None), -2.1, .16, .5)
    neon(f, "n_open", 2.75, 2.05, .62)
    neon(f, "n_beer", 1.1, 2.05, .8, col=(.2, .8, 1))
    neon(f, "n_deli", -2.1, 2.05, 1.0, col=(1, .5, .1))
    f.sign("d_atm", -1.35, .045, 1.75, .34)
    f.sign("payment", -.62, .035, 1.45, .2)
    f.sign("receipts", -.25, .035, 1.6, .22)
    f.sign("d_push", .10, .035, 1.05, .14)
    f.person(.45, -1.75, PI, "look")
    f.person(-2.0, -1.65, PI + .3, "strap")
    for i in range(3):
        f.put("paper", .55 + (i % 2) * .0, -.38, .0 + i * .135, .05 * i, 208, (1, 1, 1))


AWN = C(18, 84, 52, rough=.8, k="out")


@shop("diner", 9.0, 6.5, 3.0)
def diner(f, w, d, h):
    steel = C(188, 190, 192, rough=.22, metal=1, k="out")
    room(f, w, d, h, C(226, 220, 206, rough=.2, k="checker"), C(216, 226, 220, rough=.3, k="tile10"), C(232, 230, 222))
    front(f, w, h, [("glass", 3.7), ("door", 1.1), ("glass", 3.7)], 2.65, STEEL, .3, steel, .85, steel)
    for z in (.30, .42, .54, 2.86, 2.95, 4.05, 4.14):                      # fluted stainless bands and a red enamel stripe
        f.tube([(-w / 2, -.075, z), (w / 2, -.075, z)], .035, STEEL, 8)
    f.box(-w / 2, w / 2, -.085, -.07, .60, .72, C(186, 24, 30, rough=.18, k="out"))
    lightbox(f, "diner", 3.5, 5.8, emit=1.5, y=-.07, side=STEEL, watts=50, kelvin=4000)
    neon(f, "n_eat", 3.6, 3.52, .5, -.30, 4.5, 10, (.4, 1, .8))
    f.box(3.45, 3.75, -.29, -.07, 3.1, 3.94, DARK, .01)
    f.fit(counter(7.6, 1.02, .6, C(230, 226, 214, rough=.12), C(186, 24, 30, rough=.2)), 0, 3.5, .02)
    for i in range(9):
        f.fit(stool(), -3.5 + i * .88, 3.05, .02)
        f.box(-3.5 + i * .88 - .05, -3.5 + i * .88 + .05, 3.62, 3.70, 1.04, 1.16, CHROME, .01)
        if i in (1, 2, 5, 7):
            f.person(-3.5 + i * .88, 3.02, PI, ("coffee", "chat", "wait", "phone")[i % 4], z=-.12, bag="none")
            f.put("plate", -3.5 + i * .88, 3.72, 1.04, 0, 0, (.80, .79, .76))
            f.put("cup", -3.35 + i * .88, 3.70, 1.04, 0, 0, (.80, .79, .76))
    for x in (-2.6, -.9, .9, 2.6):                                         # booths in the window
        for s in (-1, 1):
            f.box(x + s * .62 - .24, x + s * .62 + .24, .35, 1.65, .05, .46, C(170, 24, 30, rough=.3), .04)
            f.box(x + s * .80 - .07, x + s * .80 + .07, .35, 1.65, .30, 1.12, C(170, 24, 30, rough=.3), .04)
            f.box(x + s * .80 - .075, x + s * .80 + .075, .34, 1.66, 1.12, 1.15, CHROME, .008)
        f.box(x - .34, x + .34, .32, 1.6, .72, .76, C(232, 228, 218, rough=.14), .008)
        f.box(x - .345, x + .345, .315, 1.605, .725, .752, CHROME)
        f.tube([(x, .95, .02), (x, .95, .72)], .035, CHROME, 10)
        setting(f, x, .95, .765, 2, .24)
        f.put("jar", x + .05, .44, .765, 0, 116, (.55, .03, .02), .9)
    f.person(-3.2, 1.05, PI / 2 - PI, "chat", z=-.35, bag="none")
    f.person(-2.0, 1.0, PI / 2, "chat", z=-.35, bag="none")
    f.person(1.5, 1.0, PI / 2, "phone", z=-.35, bag="none")
    f.person(-.6, 4.6, 0, "wait", bag="none")
    f.person(2.4, 4.7, .3, "look", bag="none")
    f.box(-4.2, 4.2, d - .6, d - .05, .02, .95, STEEL, .01)
    f.box(-1.8, 1.8, d - .12, d - .06, 1.05, 1.75, C(30, 28, 28))
    f.lamp(0, d - .2, 1.7, 4000, 25, (3.2, .2), (0, -.4, -1))
    f.sign("di_menu", -2.9, d - .13, 2.4, 2.1, emit=1.8)
    f.sign("di_menu", 2.9, d - .13, 2.4, 2.1, emit=1.8)
    f.fit(cased(1.1, .72, .5, "cake", 4, STEEL, 9), 3.0, d - .62, .75)
    for x in (-3.3, -2.9):                                                 # coffee urns
        f.lathe([(0, .95), (.13, .95), (.14, 1.35), (.10, 1.45), (0, 1.47)], CHROME, 22, (x, d - .3, 0))
    for x in (-3.4, -1.7, 0, 1.7, 3.4):
        f.lathe([(.18, 2.35), (.20, 2.44), (.12, 2.56), (.02, 2.58), (0, 2.58)], C(255, 236, 204, rough=.3, emit=5), 22, (x, 2.95, 0))
        f.tube([(x, 2.95, 2.56), (x, 2.95, h)], .006, CHROME, 5)
    f.lamp(0, 2.7, 2.5, 3000, 230, (7.5, 1.0))
    f.lamp(0, .95, 2.75, 3000, 90, (7.5, .5))
    neon(f, "n_diner", -2.55, 2.2, 1.9)
    neon(f, "n_open", 2.5, 2.25, .6)
    f.sign("payment", .35, .035, 1.4, .2)
    f.fit(planter(.24, .45, "ball", C(60, 62, 64), seed=1), -4.1, -.34)
    f.fit(planter(.24, .45, "ball", C(60, 62, 64), seed=2), 4.1, -.34)


@shop("pizza", 5.0, 7.0, 2.95)
def pizza(f, w, d, h):
    room(f, w, d, h, C(150, 60, 44, rough=.35, k="tile"), C(236, 232, 220, rough=.25, k="tile10"), C(210, 208, 200, k="tile", rough=.6))
    front(f, w, h, [("open", 2.4), ("door", 1.05), ("glass", 1.1)], 2.6, C(120, 26, 24, rough=.4), .22, C(108, 52, 38, rough=.85, k="brick"), .5, C(120, 26, 24, rough=.4))
    lightbox(f, "pizza", 3.3, 4.5, emit=2.6, watts=70, kelvin=4000)
    x0, x1 = -2.28, .02
    f.box(x0, x1, -.02, .75, 0, 1.0, STEEL, .01)                           # hatch counter with slices under glass
    f.box(x0 - .02, x1 + .02, -.34, .02, .98, 1.02, STEEL, .008)
    for i in range(3):
        f.put("pizza", x0 + .42 + i * .73, .34, 1.03, i * 1.3, 0, (.62, .33, .12), 1.05)
        f.put("pizza", x0 + .42 + i * .73, .55, 1.27, i * 2.1, 0, (.62, .33, .12), 1.05)
        f.cyl(x0 + .42 + i * .73, .34, 1.01, 1.03, .25, ALU, 28)
        f.cyl(x0 + .42 + i * .73, .55, 1.25, 1.27, .25, ALU, 28)
        f.tile(224 + 5, x0 + .42 + i * .73, .03, 1.10, .11, .08)
    f.box(x0, x1, .30, .80, 1.24, 1.25, C(200, 220, 218, rough=.05))
    f.quad(((x0 + x1) / 2, .01, 1.28), x1 - x0, .52, "vitrine")
    f.box(x0, x1, 0, .8, 1.54, 1.56, STEEL, .004)
    f.box(x0 + .1, x1 - .1, .1, .14, 1.51, 1.535, C(255, 214, 160, emit=16))
    f.lamp((x0 + x1) / 2, .3, 1.5, 2700, 14, (1.8, .2))
    f.box(-2.3, .6, d - 2.0, d - .7, .5, 1.75, STEEL, .02)                    # deck ovens
    for z in (.62, 1.15):
        f.box(-2.1, .4, d - 2.03, d - 1.99, z, z + .34, C(60, 58, 56, rough=.3, metal=1), .01)
        f.quad((-.85, d - 2.034, z + .17), 1.6, .10, C(255, 120, 30, emit=5))
        f.tube([(-1.9, d - 2.09, z + .30), (.2, d - 2.09, z + .30)], .014, CHROME, 8)
    for i in range(12):
        f.box(-1.95 + (i % 3) * .5, -1.5 + (i % 3) * .5, d - 1.9, d - 1.45, 1.78 + (i // 3) * .05, 1.825 + (i // 3) * .05, C(224, 214, 196, rough=.8), .004)
    f.sign("pz_menu", -.9, d - .75, 2.35, 2.9, emit=1.8)
    f.box(-2.3, 2.4, d - .74, d - .72, 1.75, h, C(150, 26, 24, rough=.5))
    f.person(-1.5, 1.35, 0, "wait", bag="none", hat="cap")
    f.person(-.3, 3.6, PI, "look", bag="none", hat="cap")
    f.person(-1.25, -.72, PI, "wait")
    f.person(-.2, -.95, PI + .4, "phone")
    f.fit(fridge(1.0, 2.0, .7, ("soda", "drink", "soda"), 3, 1, C(180, 24, 28, rough=.3), 5, None), 1.85, 3.4, .02, -PI / 2)
    for y in (1.3, 2.3):
        f.fit(table(.33, 1.05, C(40, 38, 36, rough=.3)), 1.6, y, .02)
    panels(f, w, d, h, 2, 3, (1.2, .3), 4000, 170, 8)
    neon(f, "n_pizza", 1.85, 2.1, .85)
    neon(f, "n_open", .72, 2.38, .42)
    f.sign("payment", .95, .035, 1.4, .2)
    f.fit(bin_(C(70, 80, 70, rough=.5)), 2.2, -.55)
    for i in range(3):
        f.box(1.3, 1.75, -.40, -.08, i * .11, i * .11 + .10, C(188, 150, 104, rough=.85), .004)
    soffit(f, 3.0, -.2, 2.59, 3, watts=18, kelvin=3000)


@shop("newsstand", 3.6, 1.7, 2.5)
def newsstand(f, w, d, h):
    """Free-standing kiosk: stand it on the kerb side of a pavement; its own roof, no building on top."""
    st = C(66, 84, 78, rough=.35, k="out")
    f.box(-w / 2, w / 2, 0, d, 0, .10, DARK, .01)
    f.box(-w / 2, w / 2, d - .05, d, .1, h, st, .01)
    for s in (-1, 1):
        f.box(s * w / 2 - .04, s * w / 2 + .04, 0, d, .1, h, st, .01)
    f.box(-w / 2 - .25, w / 2 + .25, -.75, d + .15, h, h + .07, st, .02)
    f.box(-w / 2 - .27, w / 2 + .27, -.80, -.72, h - .22, h + .20, st, .02)
    f.sign("news", 0, -.803, h - .01, w * .98, emit=1.8)
    f.box(-w / 2 + .04, w / 2 - .04, .55, d, .1, .92, st, .008)
    f.box(-w / 2 + .1, w / 2 - .1, -.60, .55, .10, .14, DARK)
    for i in range(8):                                                     # today's papers
        f.put("paper", -1.5 + (i % 4) * .42, -.42 + .33 * (i // 4), .14 + .10 * (i // 4), 0, (208, 210, 209, 211, 208, 213, 210, 214)[i], (1, 1, 1), (1, 1, 1.0 + .5 * (i % 2)))
    f.fit(magrack(1.65, 1.5, 5, 21), .85, .0, .14)
    r = f.rng
    for i in range(3):
        z = 1.0 + i * .13
        f.box(-1.7, -.05, .50 + i * .12, .62 + i * .12, z - .02, z, st)
        fill(f, -1.68, -.08, .50 + i * .12, z, .1, "box", 1)
    for z in (1.5, 1.85):                                                  # covers clipped along the back and the side
        for i in range(7):
            f.put("magazine", -1.55 + i * .235, d - .09, z, 0, 128 + r.randrange(32))
    for i in range(5):
        for z in (.75, 1.10, 1.45, 1.80):
            f.put("magazine", w / 2 + .055, .25 + i * .26, z, PI / 2, 128 + r.randrange(32))
    f.person(-.6, 1.05, 0, "look", z=.1, bag="none", hat="beanie")
    f.person(.7, -1.2, PI, "look")
    f.box(-1.5, 1.5, .2, .26, h - .05, h - .02, TUBE)
    f.box(-1.5, 1.5, -.5, -.46, h - .03, h - .01, TUBE)
    f.lamp(0, .3, h - .06, 5000, 34, (3.0, .3), (0, -.25, -1))
    f.lamp(0, -.5, h - .06, 5000, 22, (3.0, .2), (0, .3, -1))


@shop("sneaker", 7.6, 8.0, 3.3)
def sneaker(f, w, d, h):
    room(f, w, d, h, C(150, 148, 144, rough=.25), C(30, 30, 33, rough=.5), C(24, 24, 26))
    front(f, w, h, [("glass", 2.7), ("door", 1.3), ("glass", 2.7)], 2.95, BLACK, .25, C(26, 26, 28, rough=.4, k="out"), .1)
    f.sign("sneaker", 0, -.075, 3.62, 5.6, emit=2.2)
    f.lamp(0, -.2, 3.6, 5000, 40, (5, .4), (0, -1, -1), 170)
    pal = [(.80, .78, .74), (.03, .03, .035), (.62, .05, .04), (.04, .12, .45), (.75, .72, .68), (.08, .30, .14), (.85, .40, .06), (.35, .33, .32), (.55, .40, .70), (.10, .45, .50)]
    r = f.rng
    for side in (-1, 1):                                                   # shoe walls: single shoes on lit ledges
        for z in range(6):
            zz = .55 + z * .38
            x = side * (w / 2 - .10)
            a, b = sorted((x, x - side * .30))
            f.box(a, b, .9, d - .4, zz - .02, zz, C(238, 236, 230, rough=.3))
            f.box(a, b, .9, d - .4, zz - .032, zz - .021, C(255, 244, 226, emit=5))
            for i in range(17):
                f.put("shoe", x - side * .15, 1.15 + i * .37, zz, -side * PI / 2 + PI + r.uniform(-.12, .12), 0, r.choice(pal), 1.05)
        f.lamp(side * (w / 2 - .7), 4.2, h - .1, 4000, 150, (.3, 6), (side * .8, 0, -1), 140)
    for z in range(5):
        zz = .6 + z * .45
        f.box(-2.6, 2.6, d - .45, d - .12, zz - .02, zz, C(238, 236, 230, rough=.3))
        for i in range(14):
            f.put("shoe", -2.4 + i * .37, d - .28, zz, PI / 2 + r.uniform(-.1, .1), 0, r.choice(pal), 1.05)
    f.sign("sn_drop", 0, d - .47, 2.0, 1.3, emit=2.0, back=.03)
    for x in (-2.4, 2.4):                                                  # window plinths with the week's pairs
        for i in range(4):
            hh = (.35, .7, .5, .9)[i]
            X = x - .9 + i * .6
            f.box(X - .2, X + .2, .30, .72, .02, hh, C(236, 234, 230, rough=.35), .006)
            f.put("shoe", X - .06, .50, hh, .5 * (1 if x < 0 else -1), 0, pal[(i * 3 + int(x)) % 10], 1.15)
            f.put("shoe", X + .08, .54, hh, .2, 0, pal[(i * 3 + int(x)) % 10], 1.15)
        tracks(f, 2.4, .35, h - .35, 5, (0, .25, -1), 4000, 16)
        f.lamp(x, .45, h - .4, 4000, 60, (2.2, .2), (0, .2, -1), 140)
    for x in (-.9, .9):
        f.fit(bench(1.5, C(60, 58, 56, rough=.5)), x, 3.8, .02)
        for i in range(4):
            f.box(x - .16, x + .16, 4.6, 4.8, .02 + i * .125, .14 + i * .125, C(*[(230, 90, 40), (30, 30, 32), (240, 238, 232)][i % 3], rough=.6), .004)
    f.fit(rail(1.6, 1.5, 20, 3, [(.02, .02, .025), (.75, .74, .7), (.35, .34, .33), (.5, .05, .04)]), 0, 5.4, .02)
    f.lamp(0, 3.5, h - .1, 4000, 160, (4, 4))
    f.person(-.9, 3.2, 1.2, "look")
    f.person(1.0, 2.2, -1.3, "phone")
    f.person(2.1, 5.5, .3, "wait", bag="none")
    neon(f, "n_open", 3.05, 2.5, .5)
    poster(f, "sn_drop", -3.05, 1.75, .8)
    soffit(f, w, -.25, 2.945, 6, watts=36, kelvin=4000)


@shop("electronics", 6.4, 7.0, 2.95)
def electronics(f, w, d, h):
    room(f, w, d, h, C(170, 166, 158, rough=.3, k="tile"), C(232, 230, 222), WHITE)
    front(f, w, h, [("glass", 2.3), ("door", 1.1), ("glass", 2.3)], 2.7, C(140, 142, 142, rough=.35, metal=.8), .22, C(250, 210, 30, rough=.4, k="out"), .5)
    lightbox(f, "elec", 3.3, w - .3, emit=2.6, watts=90)
    r = f.rng
    for s in (-1, 1):                                                      # crammed glass shelves in both windows
        for z in range(4):
            zz = .55 + z * .42
            f.box(s * 1.75 - 1.15, s * 1.75 + 1.15, .22 + .06 * z, .62, zz - .012, zz, C(200, 220, 216, rough=.05))
            x = s * 1.75 - 1.08
            while x < s * 1.75 + 1.05:
                k = r.choice(["camera", "phone", "phone", "camera", "watch", "box"]) if z else "suitcase"
                if k == "suitcase":
                    f.put(k, x + .18, .45, .52, r.uniform(-.2, .2), 0, r.choice([(.02, .02, .025), (.35, .03, .03), (.05, .10, .30), (.5, .5, .5)]), .72)
                    x += .34
                else:
                    f.put(k, x + .05, .34 + .06 * z, zz, r.uniform(-.25, .25), r.randrange(76, 80), {"phone": r.choice([(.10, .35, .75), (.6, .15, .4), (.05, .05, .06), (.7, .6, .2)]), "camera": r.choice([(.02, .02, .022), (.35, .35, .36)])}.get(k, (.6, .6, .6)), 1.1)
                    f.tile(224 + r.choice((2, 5, 6)), x + .05, .24 + .06 * z, zz + .02, .07, .045, 0, .25)
                    x += r.uniform(.13, .20)
        f.box(s * 1.75 - 1.15, s * 1.75 + 1.15, .20, .24, 2.45, 2.48, TUBE)
        f.lamp(s * 1.75, .24, 2.43, 5000, 26, (2.1, .06), (0, .25, -1), 170)
    from stores_fit import _monitor
    for i in range(5):                                                     # wall of screens, all on the same film
        for z in range(2):
            f.fit(_monitor(1.05, .62), -2.4 + i * 1.18, d - .14, 1.25 + z * .74)
            f.sign(f"tv{(i * 2 + z) % 4}", -2.4 + i * 1.18, d - .146, 1.25 + z * .74, 1.01, emit=1.3)
    f.fit(cased(3.0, 1.0, .6, "jewel", 5, STEEL, 9), -w / 2 + .15 + .6, 3.6, .02, PI / 2)
    f.fit(till(), -2.0, 5.2, 1.0, PI / 2)
    f.fit(shelves(4.5, 2.2, .35, (.5, .85, 1.2, 1.55, 1.9), ("box", "dry"), 4, None), w / 2 - .5, 3.8, .02, -PI / 2)
    panels(f, w, d, h, 2, 3, (1.2, .3), 5000, 130, 7)
    f.person(-2.75, 3.6, -PI / 2, "wait", bag="none")
    f.person(-1.2, 3.4, PI / 2, "phone")
    f.sign("el_unlock", 1.75, .04, 2.56, 1.7)
    neon(f, "n_open", -.95, 2.42, .5)
    f.sign("payment", .32, .035, 1.4, .2)
    f.sign("receipts", -.3, .035, 1.6, .25)
    f.person(1.9, -.9, PI, "look")


@shop("pharmacy", 7.6, 8.0, 3.0)
def pharmacy(f, w, d, h, night=False):
    room(f, w, d, h, C(214, 212, 204, rough=.18, k="tile"), C(232, 236, 232), WHITE)
    fr = C(120, 124, 126, rough=.35, metal=.8) if not night else C(150, 118, 70, rough=.35, metal=.9)
    front(f, w, h, [("glass", 3.0), ("auto" if not night else "door", 1.6 if not night else 1.1), ("glass", 2.4)], 2.75, fr, .28, C(20, 60, 110, rough=.35, k="out") if not night else C(52, 56, 58, rough=.7, k="out"), .45)
    lightbox(f, "pharm" if not night else "nightrx", 3.4, 5.8 if not night else 5.2, emit=2.4, watts=70)
    panels(f, w, d, h, 3, 4, (1.2, .3), 5000 if not night else 4000, 280 if not night else 170, 9)
    c = (4, 5, 6)
    for i in range(3):
        f.fit(gondola(3.6, 1.5, ("box", "care", "box", "dry"), f"p{i}", c), -2.2 + i * 1.9, 3.5, .02, PI / 2)
    f.fit(counter(5.6, 1.15, .5, OFF, C(20, 60, 110, rough=.4) if not night else C(70, 44, 28, rough=.4, k="wood")), .2, d - 1.9, .02)
    f.fit(till(), -1.0, d - 1.8, 1.17)
    f.fit(shelves(6.6, 2.4, .35, (.6, .9, 1.2, 1.5, 1.8, 2.1), ("box",), "rx", None), 0, d - .4, .02)
    f.person(.6, d - 1.1, 0, "look", bag="none")
    f.person(-.9, d - 2.6, PI, "wait")
    f.person(2.6, 2.1, PI - .4, "look")
    f.fit(shelves(2.8, .8, .35, (.06, .32, .56), ("care", "dry", "box"), 7, None), -1.9, .18, .47)
    f.fit(shelves(2.2, .8, .35, (.06, .32, .56), ("dry", "care", "box"), 8, None), 2.2, .18, .47)
    f.lamp(0, .14, 2.65, 5000, 40, (6, .05), (0, .12, -1), 170)
    neon(f, "n_rx", 2.6, 2.15, .6, col=(.2, 1, .5))
    if not night:
        poster(f, "ph_flu", -2.95, 1.75, .6)
        f.sign("d_atm", 1.35, .045, 1.8, .34)
    else:
        neon(f, "n_open", -2.4, 2.2, .62)
        for i, cc in enumerate(((.02, .25, .10), (.45, .04, .02), (.05, .12, .45))):       # apothecary show globes
            f.lathe([(0, 0), (.05, .0), (.03, .05), (.02, .10), (.10, .16), (.15, .28), (.13, .40), (.03, .48), (.025, .58), (.045, .60), (0, .66)], C(*[(30, 170, 90), (200, 40, 30), (40, 90, 200)][i], rough=.05, emit=.9), 24, (1.4 + i * .55, .33, 1.29))
        f.box(1.0, 3.2, .14, .55, 1.24, 1.28, C(70, 44, 28, rough=.4, k="wood"))
    f.sign("payment", .55, .035, 1.4, .2)
    f.fit(bin_(), 3.35, -.52)


@shop("nightpharmacy", 7.6, 8.0, 3.0)
def nightpharmacy(f, w, d, h):
    pharmacy(f, w, d, h, True)


@shop("theatre", 9.0, 7.5, 3.6)
def theatre(f, w, d, h):
    """Foyer front: brass doors, poster cases, box office, bulb-lit canopy, chandelier and stair behind."""
    red = C(120, 18, 26, rough=.85, k="fabric")
    marble = C(196, 184, 166, rough=.12, k="terrazzo")
    room(f, w, d, h, C(120, 18, 26, rough=.9, k="fabric"), C(206, 180, 130, rough=.5), C(226, 212, 180, rough=.5))
    front(f, w, h, [("wall", 1.5), ("door", 1.05), ("door", 1.05), ("door", 1.05), ("door", 1.05), ("wall", 1.5)], 2.9, BRASS, .3, C(60, 20, 22, rough=.25, k="out"), .15, marble)
    f.box(-w / 2 - .1, w / 2 + .1, -2.3, -.05, 3.12, 3.85, C(110, 14, 22, rough=.4, k="out"), .02)
    f.box(-w / 2 - .12, w / 2 + .12, -2.32, -.05, 3.10, 3.16, BRASS, .01)
    f.box(-w / 2 - .12, w / 2 + .12, -2.32, -.05, 3.82, 3.88, BRASS, .01)
    f.sign("theatre", 0, -2.325, 3.49, 5.0, emit=2.2)
    for i in range(12):                                                    # bulbs under the canopy and along its edge
        for j in range(4):
            f.lathe([(0, -.07), (.03, -.05), (.034, -.025), (.018, 0)], C(255, 206, 130, emit=20), 10, (-4.1 + i * .745, -2.0 + j * .56, 3.10))
    for i in range(38):
        f.lathe([(0, -.05), (.022, -.03), (.012, 0)], C(255, 206, 130, emit=16), 8, (-4.55 + i * .246, -2.35, 3.16))
    f.lamp(0, -1.15, 3.02, 2700, 260, (8, 1.8))
    for s in (-1, 1):
        f.box(s * 3.72 - .55, s * 3.72 + .55, -.03, .0, .62, 2.36, BRASS, .012)
        f.sign(("th_play", "th_music")[s > 0], s * 3.72, -.034, 1.49, .98, emit=.9)
        f.quad((s * 3.72, -.05, 1.49), 1.04, 1.62, "vitrine")
    f.box(-1.0, 1.0, d - 2.6, d - 2.0, .02, 1.05, C(70, 40, 26, rough=.25, k="wood"), .01)      # box office
    f.sign("th_box", 0, d - 2.62, 2.45, 1.7, emit=2.0, back=.05)
    f.box(-1.0, 1.0, d - 2.55, d - 2.53, 2.2, 2.7, C(20, 16, 14))
    for i in range(9):
        f.tube([(-.9 + i * .225, d - 2.35, 1.05), (-.9 + i * .225, d - 2.35, 2.2)], .010, BRASS, 6)
    f.person(0, d - 1.7, 0, "wait", bag="none", hat="none")
    for s in (-1, 1):                                                      # grand stair on both sides
        for i in range(9):
            f.box(s * 2.9 - .9, s * 2.9 + .9, d - 3.4 + i * .30, d, .02 + i * .165, .185 + i * .165, C(130, 20, 28, rough=.9, k="fabric"), .01)
        f.tube([(s * 1.95, d - 3.4, 1.0), (s * 1.95, d - .8, 2.45)], .035, BRASS, 10)
        for i in range(9):
            f.tube([(s * 1.95, d - 3.3 + i * .3, .18 + i * .165), (s * 1.95, d - 3.3 + i * .3, 1.05 + i * .165)], .012, BRASS, 6)
    for k, (R, z) in enumerate(((.55, 2.75), (.36, 2.98), (.18, 3.18))):     # chandelier
        for i in range(16 - k * 4):
            t = i * 2 * PI / (16 - k * 4)
            f.lathe([(0, -.05), (.014, -.02), (.010, .05), (0, .07)], C(255, 220, 160, emit=18), 7, (R * math.cos(t), 2.6 + R * math.sin(t), z))
            f.lathe([(0, -.14), (.012, -.10), (0, -.05)], C(230, 236, 240, rough=.03), 6, (R * math.cos(t), 2.6 + R * math.sin(t), z))
        f.tube([(R * math.cos(t), 2.6 + R * math.sin(t), z - .03) for t in [i * .3491 for i in range(19)]], .012, BRASS, 6, False)
    f.tube([(0, 2.6, 2.7), (0, 2.6, h)], .02, BRASS, 8)
    f.lamp(0, 2.6, 3.0, 2700, 260, (3.5, 2.5))
    f.lamp(0, d - 1.5, h - .1, 2700, 130, (6, 1.0))
    for x in (-2.35, 2.35):
        for y in (-.8, -1.7):
            f.lathe([(0, 0), (.16, 0), (.15, .03), (.025, .05), (.022, .95), (.04, .98), (0, 1.02)], BRASS, 18, (x, y, 0))
        f.tube([(x, -.8 - .9 * t, .92 - .30 * math.sin(PI * t)) for t in [i / 8 for i in range(9)]], .022, C(120, 18, 30, rough=.8), 8, False)
    f.person(-1.2, -1.2, 1.3, "chat")
    f.person(-.35, -1.3, -1.6, "chat")
    f.person(1.3, 1.6, .2, "look")
    f.person(1.5, -.9, PI, "phone")
