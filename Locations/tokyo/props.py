"""Vending machines, bicycles, umbrellas, pedestrians and pavement clutter."""
import json, math, os, random, sys
import bpy
import numpy as np
from kit import B, HERE, M, inst, lamp, place, rects, sag, Matrix, Vector
from street import FL, FR, XL, XR, pave_h, road_z
import buildings as bl


def vending(seed, body="TK_White"):
    """1.0 x 0.75 x 1.83 m drinks machine; front faces +X, width along +Y, real cans behind the window."""
    b, rnd = B(), random.Random(seed)
    w, d, h = 1.0, .72, 1.83
    for lo, hi in (((-d, 0, .08), (-.16, w, h)), ((-.16, 0, .08), (0, w, .74)), ((-.16, 0, 1.70), (0, w, h)), ((-.16, 0, .74), (0, .06, 1.7)), ((-.16, .94, .74), (0, w, 1.7))):
        b.box(lo, hi, body, .012)
    b.box((-d + .04, .04, 0), (-.05, w - .04, .08), "TK_Black", 0)
    b.box((-.155, .06, .74), (-.15, .94, 1.7), "TK_InnerWhite", 0)
    for r in range(3):
        z = .8 + r * .295
        b.box((-.15, .06, z - .03), (-.02, .94, z), "TK_InnerWhite", .003)
        b.box((-.155, .07, z + .235), (-.12, .93, z + .255), "TK_TubeCool", 0)
        b.box((-.019, .06, z - .05), (-.012, .94, z + .002), "TK_White", 0)
        n = 9 if r else 8
        c = None
        for i in range(n):
            if c is None or rnd.random() < .7:
                c = bl.goods_cell(rnd)
            y = .115 + i * .77 / (n - 1)
            tall = r == 2 or rnd.random() < .2
            R, H = (.032, .205) if tall else (.029, .125)
            b.lathe([(R * .9, z), (R, z + .008), (R, z + H * .8), (R * (.5 if tall else .88), z + H * .95), (R * (.45 if tall else .85), z + H)], "TK_GoodsLit", (-.075, y, 0), 14, uvrect=c)
            b.box((-.014, y - .025, z - .04), (-.004, y + .025, z - .012), rnd.choice(["TK_PedGreen2", "TK_Alu"]), .003)
    b.quad((-.008, .06, .74), (-.008, .94, .74), (-.008, .94, 1.7), (-.008, .06, 1.7), "TK_Glass")
    b.box((-.01, .1, .2), (.012, .66, .42), "TK_Black", .012)  # delivery flap
    b.box((-.005, .74, .42), (.012, .93, .7), "TK_Alu", .008)
    b.box((.01, .79, .62), (.016, .88, .66), "TK_Black", .002)
    b.lathe([(.022, .012), (.022, .022), (0, .024)], "TK_Alu", (0, .8, .5), 14, "x")
    bl.poster(b, .12, .46, .22, f"p{rnd.randrange(5) * 2}", .006, "TK_SignDim")
    return b


def bicycle(kid=False):
    """City bicycle with step-through frame, basket, mudguards and stand. Travels along +Y."""
    b = B()
    R, wb = .33, 1.08
    f = "TK_BikePaint"
    for y in (0, wb):
        n = 40
        P = [(0, y + R * math.cos(6.2832 * i / n), R + R * math.sin(6.2832 * i / n)) for i in range(n + 1)]
        b.tube(P, .018, "TK_Rubber", 8, False)
        b.tube([(0, y + (p[1] - y) * .945, R + (p[2] - R) * .945) for p in P], .009, "TK_Alu", 6, False)
        for i in range(18):
            a, s = 6.2832 * i / 18, .025 if i % 2 else -.025
            b.tube([(s, y, R), (0, y + .31 * math.cos(a), R + .31 * math.sin(a))], .0012, "TK_Alu", 4, False)
        b.tube([(-.05, y, R), (.05, y, R)], .018, "TK_Alu", 10)
        a0, a1 = (.2, 3.0) if y == 0 else (.5, 3.5)
        G = [(math.cos(a0 + (a1 - a0) * i / 16), math.sin(a0 + (a1 - a0) * i / 16)) for i in range(17)]
        b.add([(x, y + .365 * c, R + .365 * s) for c, s in G for x in (-.026, .026)], [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(16)], "TK_Alu", smooth=True)
    bb, seat, head = (0, .42, .28), (0, .27, .78), (0, .93, .82)
    b.tube([bb, (0, .62, .32), (0, .8, .5), (0, .9, .68)], .021, f, 12)
    b.tube([bb, seat], .016, f, 12)
    b.tube([seat, (0, .25, .9)], .013, "TK_Alu", 10)
    b.tube([(0, .9, .66), head, (0, .89, 1.0)], .018, f, 12)
    for s in (-.045, .045):
        b.tube([(s, 0, R), (s * .6, .4, .28)], .009, f, 8)
        b.tube([(s, 0, R), (s * .4, .3, .68)], .008, f, 8)
        b.tube([(s, wb, R), (s, .97, .64), (0, .93, .68)], .011, f, 8)
        b.tube([(s, wb, R), (s * 2.4, wb + .02, .72)], .005, "TK_Alu", 6)
    b.tube([(-.28, .72, 1.0), (-.25, .84, 1.04), (-.06, .89, 1.02), (.06, .89, 1.02), (.25, .84, 1.04), (.28, .72, 1.0)], .011, "TK_Alu", 10)
    for s in (-1, 1):
        b.tube([(s * .28, .73, 1.0), (s * .285, .61, .985)], .017, "TK_Rubber", 10)
        b.tube([(s * .27, .74, 1.0), (s * .24, .66, .965)], .005, "TK_Alu", 6)
    b.lathe([(0, .9), (.06, .905), (.1, .93), (.09, .965), (0, .975)], "TK_Black", (0, .2, 0), 16)
    b.box((-.05, .2, .915), (.05, .42, .955), "TK_Black", .018)
    b.lathe([(.085, -.006), (.09, 0), (.085, .006), (.075, 0)], "TK_Alu", (.045, .42, .28), 24, "x")
    b.box((.05, .02, .29), (.062, .44, .35), f, .005)
    for s, a in ((1, .8), (-1, 3.94)):
        b.tube([(s * .06, .42, .28), (s * .075, .42 + .17 * math.cos(a), .28 + .17 * math.sin(a))], .008, "TK_Alu", 8)
        b.box((s * .08, .42 + .17 * math.cos(a) - .04, .27 + .17 * math.sin(a)), (s * .17, .42 + .17 * math.cos(a) + .04, .295 + .17 * math.sin(a)), "TK_Black", .006)
    z0, z1, y0 = .74, .98, 1.02  # wire basket
    ring = lambda k, z: [(s1 * .17 * k, y0 + (.12 + s2 * .12) * k, z) for s1, s2 in ((-1, -1), (1, -1), (1, 1), (-1, 1), (-1, -1))]
    for i in range(6):
        b.tube(ring(.82 + .18 * i / 5, z0 + (z1 - z0) * i / 5), .0025 if i < 5 else .004, "TK_Alu", 4, False)
    lo, hi = ring(.82, z0), ring(1., z1)
    for k in range(4):
        for i in range(9):
            t = i / 8
            b.tube([Vector(lo[k]).lerp(Vector(lo[k + 1]), t), Vector(hi[k]).lerp(Vector(hi[k + 1]), t)], .0018, "TK_Alu", 4, False)
    for i in range(6):
        t = i / 5
        b.tube([Vector(lo[0]).lerp(Vector(lo[1]), t), Vector(lo[3]).lerp(Vector(lo[2]), t)], .0018, "TK_Alu", 4, False)
    b.box((-.07, -.2, .70), (.07, .2, .712), "TK_Alu", .004)  # carrier
    for s in (-1, 1):
        b.tube([(s * .06, -.12, .7), (s * .05, 0, R)], .005, "TK_Alu", 6)
        b.tube([(s * .05, .02, .3), (s * .14, -.08, .01)], .008, "TK_Alu", 8)
    b.box((-.025, -.385, .5), (.025, -.36, .54), "TK_RedPaint", .008)
    b.lathe([(0, 0), (.028, .005), (.03, .05), (0, .07)], "TK_Alu", (0, 1.27, .68), 12, "y")
    return b


# --------------------------------------------------------------------- people
WORLD = os.path.join(HERE, "..", "..", "World")
if WORLD not in sys.path:
    sys.path.append(WORLD)
import people
import people_body as body
import people_motion as motion

FIGURES = {}                                               # object name -> what people.posed needs


def variant(seed, umbrella, clear=False, near=False):
    v = body.variant(seed, "winter", umbrella=umbrella)
    v["clear_umbrella"], v["near"] = clear, near
    c = v["colours"]  # a wet late-autumn night: mostly dark coats, now and then beige, grey, wine or navy
    dim = lambda q, top: [k * min(1., top / max(max(q), 1e-4)) for k in np.asarray(q, float)]
    mute = lambda q, s: [k * s + (1 - s) * float(np.mean(q)) for k in q]
    for part, top in (("outer", (.16, .03, .045, .02, .07)[seed % 5]), ("top", .09), ("bottom", (.022, .014, .03)[seed % 3]), ("shoe", .02), ("umb", .05), ("accent", .10), ("skin", .27)):
        c[part] = mute(dim(c[part], top), .6)
    return v


def figure(coll, name, actor, t=0.):
    """One person of World/people.py as an object of the set; pose() moves it."""
    crowd = people.Crowd([], coll, blur=True, lamps=12.)
    v = actor["variant"]
    q = crowd._figure(name, actor, 0, False, 0 if v["near"] else 1, .55)
    FIGURES[q["o"].name] = q
    pose(q["o"], t)
    return q["o"]


def pose(o, t):
    """World-space shape and limb speed at actor time t (seconds)."""
    q = FIGURES[o.name]; a, M, U = q["a"], q["M"], q["U"]
    P = [people.posed(a, t + h, M, U) for h in (-1 / 60, 0., 1 / 60)]
    me = o.data
    me.vertices.foreach_set("co", P[1].astype("f").ravel())
    me.attributes["velocity"].data.foreach_set("vector", ((P[2] - P[0]) * 30.).astype("f").ravel())
    me.update()


def where(actor, t):
    return people.Crowd._where(actor, t)


# signature actors: position at rest frame, heading from signature.json paths
def signature():
    with open(os.path.join(HERE, "signature.json")) as f:
        return json.load(f)


ACTORS = {}


def pedestrians(coll, t=5.0):
    """Signature crossing group plus standing and walking people on the pavements. t = signature time in seconds."""
    for i, a in enumerate(signature()["pedestrian_clearance"]["actors"]):
        (x0, y0, _), (x1, y1, _) = a["path"]
        s = 1 if x1 > x0 else -1
        lead = 2.4  # walk on from the pavement and off again
        act = motion.make_actor(variant(41 + 7 * i, True, a["umbrella"] == "clear", True), [(x0 - s * lead, y0, .035), (x0, y0, .03), (0, (y0 + y1) / 2, .0), (x1, y1, .03), (x1 + s * lead, y1, .035)],
                                a["speed_mps"], a["start_s"] - lead / a["speed_mps"], phase0=.23 * i)
        ACTORS[a["id"]] = act
    walk = lambda seed, x, y, d, v, clear: motion.make_actor(variant(seed, True, clear, False), [(x, y + d * q, pave_h(y + d * q)) for q in range(-14, 36, 2)], v, -14. / v, phase0=seed * .37 % 1)
    for i, (x, y, d, v, clear) in enumerate(((-4.2, -1.0, -1, 1.1, False), (-3.7, 4.6, -1, 1.15, True), (7.5, 5.0, -1, 1.2, True), (8.0, -10.5, -1, 1.05, True), (-4.3, -21., 1, 1.1, True),
                                             (-4.1, 31., 1, 1.1, False), (8.2, 30.5, 1, 1.2, True), (8.1, -24., 1, 1.1, False))):
        ACTORS[f"TK_Ped_{i:02d}"] = walk(120 + 11 * i, x, y, d, v, clear)
    idle = lambda seed, x, y, h, clear, pose, near=False: motion.idle_actor(variant(seed, True, clear, near), (x, y, pave_h(y)), h, pose, seed * .37 % 1)
    for i, (x, y, h, clear, pose) in enumerate(((-3.7, 24.4, 3.2, True, "wait"), (-4.4, 24.9, 3.0, False, "phone"), (7.5, 24.5, 3.1, True, "wait"), (8.3, 24.9, 3.3, False, "chat"), (-4.45, 7.6, -1.2, True, "phone"), (8.5, 9.6, 1.4, False, "wait"))):
        ACTORS[f"TK_Wait_{i:02d}"] = idle(310 + 13 * i, x, y, h, clear, pose)
    return {n: figure(coll, n, a, t) for n, a in ACTORS.items()}


def animate(t):
    """Re-pose every pedestrian at signature time t (seconds). Call once per rendered frame."""
    for n in ACTORS:
        pose(bpy.data.objects[n], t)


def clutter(coll):
    rnd = random.Random(4)
    vm = [vending(i, m).mesh(f"TK_Vending{i}") for i, m in enumerate(("TK_White", "TK_RedPaint", "TK_White"))]
    for i, (x, y, r) in enumerate(((FL + .82, 1.25, 0), (FL + .82, 2.32, 0), (FL + .82, 26.6, 0), (FR - .82, 4.45, math.pi), (FR - .82, 3.38, math.pi), (FR - .82, 28.2, math.pi), (FL + .82, -21.5, 0))):
        h = pave_h(y)
        inst(vm[i % 3], f"TK_Vending_{i}", coll, (x, y, h), r)
        s = 1 if r == 0 else -1
        lamp(coll, f"vending_{i}", "vending", (x + s * .06, y + s * .5, h + 1.2), (.9, .95), (s, 0, -.12))
    bike = bicycle().mesh("TK_Bicycle")
    for i, (x, y, r) in enumerate(((-2.98, -9.2, .06), (-2.96, -8.6, -.04), (-3.0, -8.02, .1), (-3.35, 28.6, 1.35), (-3.4, 29.2, 1.42), (-3.3, 29.8, 1.3), (6.98, -3.4, 3.1), (7.0, -4.6, 3.2), (8.55, 26.6, 1.5), (-4.75, -14.4, .05), (7.05, 31.2, .05))):
        inst(bike, f"TK_Bike_{i}", coll, (x, y, pave_h(y)), (0, .1, r))
    g = lambda y: pave_h(y)
    for x, y, r in ((FL + .35, -5.4, 0.), (FR - .35, -7.5, 3.14), (FL + .35, 32.6, 0)):
        place("utility_box_02", coll, (x, y, g(y)), r + math.pi / 2)
    for x, y in ((FL + .3, -4.7), (FR - .35, 1.0), (FL + .4, 24.0), (FR - .3, 26.0)):
        for q in range(rnd.randint(2, 4)):
            place("plastic_crate_02", coll, (x + rnd.uniform(-.03, .03), y, g(y) + q * .245), rnd.uniform(-.1, .1) + math.pi / 2)
    for x, y in ((-2.95, 1.9), (-3.1, 2.45), (7., -8.4), (FL + .4, 30.8)):
        place("trashbag", coll, (x, y, g(y)), rnd.uniform(0, 6))
    place("cardboard_box_01", coll, (-3.35, 2.1, g(2)), .4)
    place("cardboard_box_01", coll, (FR - .5, 1.7, g(1)), 1.2)
    for x, y, z, r in ((FL + .3, 3.9, 3.4, 0.), (FR - .3, 9.0, 3.5, 2.6), (XL - .5, 25.8, 4.2, 1.0)):
        place("security_camera_01", coll, (x, y, z), r)
    for x, y in ((FL + .45, -2.1), (FR - .4, 3.1), (FL + .4, 33.2)):
        place("potted_plant_01", coll, (x, y, g(y)), rnd.uniform(0, 6), scale=.8)
    b = B()  # traffic cones, umbrella stand, bollards, mirror
    for x, y in ((-2.75, -3.4), (6.75, 30.2), (6.72, 31.0)):
        z = g(y)
        b.box((x - .18, y - .18, z), (x + .18, y + .18, z + .03), "TK_Black", .015)
        b.lathe([(.135, z + .03), (.13, z + .05), (.03, z + .68), (.02, z + .7), (0, z + .7)], "TK_Orange", (x, y, 0), 22)
        b.lathe([(.098, z + .25), (.074, z + .38)], "TK_White", (x, y, 0), 22)
    for x, y in ((FL + .3, -.4), (FR - .3, -.6)):  # umbrella stands
        z = g(y)
        b.box((x - .12, y - .3, z), (x + .12, y + .3, z + .05), "TK_Galv", .01)
        for zz in (.5,):
            for q in range(5):
                b.tube([(x - .12, y - .3 + q * .15, z + zz), (x + .12, y - .3 + q * .15, z + zz)], .006, "TK_Galv", 6)
        for q in range(6):
            p = Vector((x + rnd.uniform(-.06, .06), y - .24 + q * .09, z + .06))
            t = p + Vector((rnd.uniform(-.1, .1), rnd.uniform(-.06, .06), .78))
            b.tube([p, p.lerp(t, .25), p.lerp(t, .8), t], [.006, .022, .018, .006], rnd.choice(["TK_Vinyl", "TK_Cloth", "TK_Black"]), 10)
            b.tube([t, t + Vector((0, 0, .09)), t + Vector((.03, 0, .12)), t + Vector((.055, 0, .09))], .009, rnd.choice(["TK_White", "TK_Wood"]), 7)
    x, y, z = XR + .5, 13.0 - .9, 2.7  # convex traffic mirror
    b.tube([(x, y, .03), (x, y, z + .5)], .038, "TK_Orange", 14)
    b.lathe([(0, -.05), (.15, -.045), (.29, -.02), (.3, 0)], "TK_Mirror", (x - .02, y - .1, z), 32, "y")
    b.lathe([(.3, 0), (.33, -.03), (.33, .03), (0, .06)], "TK_Orange", (x - .02, y - .1, z), 32, "y")
    b.obj("TK_Clutter", coll)


def litter(coll, name, y0, y1, seed=0):
    """Wet ginkgo and plane leaves, receipts, butts and a few cans: thick in the gutters and corners, thin where tyres and feet clear them."""
    from street import XL, XR, road_z, cross, JN
    r = random.Random(565 + seed); b = B()
    cols = ("TK_LeafGold", "TK_LeafGold", "TK_LeafBrown", "TK_LeafDark")

    def leaf(x, y, z, s, mat):
        a, n = r.uniform(0, 6.283), r.choice((5, 6, 7))
        lift = lambda q: r.uniform(.001, .006) if q else .001
        pts = [(x, y, z + .002)]
        for i in range(n + 1):                              # a fan on its stalk, notched in the middle, with one edge curled up
            t = a + (i / n - .5) * 2.5; q = s * (.62 if i == n // 2 else r.uniform(.88, 1.08))
            pts.append((x + q * math.cos(t), y + q * math.sin(t), z + lift(i) + (.012 * r.random() if i in (0, n) else 0)))
        b.add(pts, [(0, i, i + 1) for i in range(1, n + 1)], mat)
        e = a + math.pi; w = s * .035; dx, dy = -math.sin(e) * w, math.cos(e) * w; q = s * .7
        b.add([(x + dx, y + dy, z + .003), (x - dx, y - dy, z + .003), (x + q * math.cos(e), y + q * math.sin(e), z + .004)], [(0, 1, 2)], mat)

    y = y0
    while y < y1:
        junction = JN[0] - .5 < y < JN[1] + .5
        dense = .5 + .5 * math.sin(y * .37 + seed) * math.sin(y * .113 + 1.3)
        for side, kerb, face, sg in ((-1, XL, FL, 1), (1, XR, FR, -1)):
            if junction:
                continue
            for _ in range(int(r.random() * 7 * dense ** 2 + .35)):                                     # gutter, against the stone
                x = kerb + sg * abs(r.gauss(.03, .11)); yy = y + r.uniform(0, .5); leaf(x, yy, road_z(yy) + cross(x, yy) + .002, r.uniform(.022, .040), r.choice(cols))
            for _ in range(int(r.random() * 3.2 * dense + .2)):                                         # pavement: at the guard rail and the wall foot
                x = r.choice((kerb - sg * r.uniform(.05, .5), face + sg * abs(r.gauss(.06, .2)), r.uniform(min(kerb, face) + .2, max(kerb, face) - .2)))
                yy = y + r.uniform(0, .5); leaf(x, yy, pave_h(yy) + .003, r.uniform(.022, .038), r.choice(cols))
        if r.random() < .30 and not junction:                                                          # a few on the lanes, off the wheel tracks
            x, yy = r.choice((r.gauss(0., .22), r.gauss(1.55, .1), r.gauss(-1.75, .15), r.gauss(4.35, .3))), y + r.random() * .5
            leaf(x, yy, road_z(yy) + cross(x, yy) + .002, r.uniform(.022, .036), r.choice(cols))
        if r.random() < .16 and not junction:                                                          # butts, receipts, a can
            side = r.choice((-1, 1)); kerb, sg = (XL, 1) if side < 0 else (XR, -1); k = r.random(); yy = y + r.random() * .5
            x = kerb - sg * r.uniform(.12, .8); z = pave_h(yy) + .003; t = r.uniform(0, 6.28); c, q = math.cos(t), math.sin(t)
            if k < .6:
                b.tube([(x, yy, z + .004), (x + .02 * c, yy + .02 * q, z + .004)], .0038, "TK_White", 6); b.tube([(x + .02 * c, yy + .02 * q, z + .004), (x + .034 * c, yy + .034 * q, z + .004)], .0039, "TK_Orange", 6)
            elif k < .93:
                w, h = r.uniform(.02, .035), r.uniform(.05, .10); b.quad(*[(x + u * c - v * q, yy + u * q + v * c, z + r.uniform(0, .006)) for u, v in ((-w, -h), (w, -h), (w, h), (-w, h))], "TK_InnerWhite")
            else:
                b.tube([(x, yy, z + .033), (x + .11 * c, yy + .11 * q, z + .033)], .032, r.choice(("TK_RedPaint", "TK_Alu", "TK_Leaf")), 14)
        y += .5
    b.obj(name, coll)


def roadworks(coll, y0, y1):
    """Night works on the kerb side of the ego lane (local y0..y1, x -2.35 .. -1.15): cones and bars, steel plates over the trench,
    an arrow board at the head, a balloon light, a generator and a guard on the pavement."""
    r = random.Random(3); b = B(); g = street_ground
    xk, xl = -2.25, -1.2
    def cone(x, y):
        z = g(x, y); a = r.uniform(-.05, .05)
        c = B()
        c.box((-.18, -.18, 0), (.18, .18, .03), "TK_Black", .01)
        c.lathe([(.13, .03), (.035, .68), (.03, .70), (0, .70)], "TK_Orange", (0, 0, 0), 18)
        for h in (.26, .46):
            c.lathe([(.133 - .147 * h + .004, h), (.133 - .147 * (h + .10) + .004, h + .10)], "TK_White", (0, 0, 0), 18)
        b.merge(c, Matrix.Translation((x, y, z)) @ Matrix.Rotation(a, 4, "X") @ Matrix.Rotation(r.uniform(-.04, .04), 4, "Y"))
        return Vector((x, y, z + .62))
    row = [(xk + (xl - xk) * i / 4, y0 - 5. + 5. * i / 4) for i in range(5)] + [(xl, y0 + 2. * i) for i in range(1, int((y1 - y0) / 2) + 1)] + [(xk, y1 + 1.2)]
    tips = [cone(*q) for q in row]
    for i, (p, q) in enumerate(zip(tips[:-1], tips[1:])):     # striped bars from tip to tip
        n = 8
        for k in range(n):
            u, v = p.lerp(q, k / n), p.lerp(q, (k + 1) / n)
            b.tube([u, v], .017, "TK_Tactile" if k % 2 else "TK_Black", 8)
        if i % 2 == 0:
            b.lathe([(.045, .0), (.05, .03), (.045, .10), (.02, .13), (0, .13)], "TK_WorkLamp", tuple(p + Vector((0, 0, .08))), 14)
    for i in range(5):                                        # plates, lapped, with lifting eyes
        y = y0 + 3. + i * 2.45; z = g(-1.75, y)
        b.box((-2.3, y, z), (-1.32, y + 2.4, z + .022), "TK_Iron", .004)
        for x, d in ((-2.2, .15), (-1.42, 2.25)):
            b.lathe([(.03, z + .022), (.03, z + .026), (0, z + .026)], "TK_Black", (x, y + d, 0), 12)
    z = g(-1.75, y0 - 1.)                                     # board: three chevrons of lamps pointing right, seen by the traffic behind
    y = y0 - 1.6
    b.box((-2.28, y, z + .75), (-1.3, y + .06, z + 1.55), "TK_Black", .01)
    b.box((-2.31, y + .01, z + .72), (-1.27, y + .05, z + 1.58), "TK_Orange", .01)
    for x in (-2.2, -1.38):
        b.tube([(x, y + .05, z + .75), (x, y + .5, z)], .02, "TK_Galv", 8); b.tube([(x, y + .02, z + .75), (x, y - .2, z)], .02, "TK_Galv", 8)
    for c in range(3):
        for k in range(-3, 4):
            x, h = -2.08 + c * .27 + .16 * (1 - abs(k) / 3), z + 1.15 + k * .09
            b.box((x - .02, y - .008, h - .02), (x + .02, y, h + .02), "TK_WorkLamp", .004)
    x, yy = -2.0, y0 + 15.8; z = g(x, yy)                     # generator, mast and balloon
    b.box((x - .3, yy, z + .08), (x + .3, yy + .95, z + .72), "TK_Orange", .03)
    b.box((x - .31, yy + .1, z + .2), (x - .29, yy + .8, z + .6), "TK_Black", 0); b.box((x - .2, yy - .01, z + .3), (x + .2, yy, z + .6), "TK_Black", 0)
    b.tube([(x, yy + 1.1, z), (x, yy + 1.1, z + 3.3)], .025, "TK_Galv", 10)
    b.lathe([(0, 3.25), (.26, 3.33), (.40, 3.52), (.42, 3.66), (.36, 3.84), (.2, 3.97), (0, 4.0)], "TK_Balloon", (x, yy + 1.1, z), 28)
    b.obj("TK_Roadworks", coll)
    lamp(coll, "works", "works", (x, yy + 1.1, z + 3.2), (.8, .8), (.35, -.25, -1))


def street_ground(x, y):
    import street
    return street.ground(x, y)


def build(coll, people_coll, quality):
    clutter(coll)
    return pedestrians(people_coll)
