"""Vending machines, bicycles, umbrellas, pedestrians and pavement clutter."""
import json, math, os, random, sys
import bpy
import numpy as np
from kit import B, HERE, M, inst, lamp, place, rects, sag, Vector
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
import people_body as body
import people_motion as motion

_REST = {}


def _rest(v):
    k = body.shape_key(v)
    if k not in _REST:
        _REST[k] = body.build(v, 0 if v["near"] else 1)
    return _REST[k]


def variant(seed, umbrella, clear=False, near=False):
    v = body.variant(seed, "winter", umbrella=umbrella)
    v["clear_umbrella"], v["near"] = clear, near
    c = v["colours"]  # a wet autumn night: dark coats and umbrellas, now and then a beige or grey one
    dim = lambda q, top: [k * min(1., top / max(max(q), 1e-4)) for k in np.asarray(q, float)]
    mute = lambda q, s: [k * s + (1 - s) * float(np.mean(q)) for k in q]
    for part, top in (("outer", .035 if seed % 5 == 0 else .018), ("top", .05), ("bottom", .014), ("shoe", .012), ("umb", .022), ("accent", .05), ("skin", .20)):
        c[part] = mute(dim(c[part], top), .45)
    v["bag"] = "none"  # the library's bag straps currently raise for some shapes
    return v


def _posed(actor, t):
    """World-space vertices of body and umbrella at time t."""
    v = actor["variant"]
    E = motion.evaluate(actor, [t, t + 1 / 60])
    J, R = {b: a[0] for b, a in E["J"].items()}, {b: a[0] for b, a in E["R"].items()}
    M = _rest(v)
    out = [body.deform(M, R, J, v["_skel"])]
    if v["umbrella"]:
        out.append(np.asarray(body.umbrella(0)["v"]) @ np.asarray(R["prop"]).T + J["prop"])
    return np.vstack(out)


def figure(coll, name, actor, t=0.):
    """One posed person as a single mesh with per-vertex colours."""
    v = actor["variant"]
    M, c = _rest(v), v["colours"]
    pal = dict(Skin=c["skin"], Hair=c["hair"], Bottom=c["bottom"], Shoe=c["shoe"], Bag=c["bag"], Top=c["outer"] if v["outer"] != "none" else c["top"], Umbrella=c["umb"])
    parts = [(M, len(M["v"]))]
    if v["umbrella"]:
        U = body.umbrella(0)
        parts.append((U, len(U["v"])))
    names, faces, idx, col, off = [], [], [], [], 0
    for P, n in parts:
        tn = P.get("tint", np.ones((n, 3)))
        vc = np.ones((n, 3)) * .5
        for q, m in zip(P["f"], P["mat"]):
            mn = P["mats"][m]
            if mn not in names:
                names.append(mn)
            idx.append(names.index(mn))
            vc[q] = pal.get(mn, c["accent"])
        faces += (np.asarray(P["f"]) + off).tolist()
        col.append(vc * tn)
        off += n
    me = bpy.data.meshes.new(name)
    me.from_pydata(_posed(actor, t).tolist(), [], faces)
    me.polygons.foreach_set("material_index", idx)
    me.polygons.foreach_set("use_smooth", [True] * len(faces))
    a = me.color_attributes.new("col", "FLOAT_COLOR", "POINT")
    a.data.foreach_set("color", np.hstack([np.vstack(col), np.ones((off, 1))]).ravel())
    for mn in names:
        me.materials.append(M_(mn, v))
    me.update()
    o = bpy.data.objects.new(name, me)
    coll.objects.link(o)
    return o


def M_(mn, v):
    if mn == "Umbrella":
        return M("TK_Vinyl" if v["clear_umbrella"] else "TK_PUmbrella")
    return M({"Skin": "TK_PSkin", "Hair": "TK_PHair", "Shoe": "TK_PShoe", "Metal": "TK_Alu", "Grip": "TK_Black"}.get(mn, "TK_PCloth"))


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
    for n, a in ACTORS.items():
        o = bpy.data.objects[n]
        o.data.vertices.foreach_set("co", _posed(a, t).astype("f").ravel())
        o.data.update()


def soften(t, frame, exposure=.05, shutter=.5):
    """Walkers and shifting bodies drawn with the drag of a night exposure (seconds). Real limb motion, through shape keys,
    around one still frame; animate() owns the vertices when a sequence is rendered."""
    dt = exposure / shutter
    for n, a in ACTORS.items():
        o = bpy.data.objects[n]
        o.shape_key_clear()
        o.shape_key_add(name="Basis")
        for q in (-1, 1):
            sk = o.shape_key_add(name="before" if q < 0 else "after")
            sk.data.foreach_set("co", _posed(a, t + q * dt).astype("f").ravel())
            for f, v in ((frame - 1, float(q < 0)), (frame, 0.), (frame + 1, float(q > 0))):
                sk.value = v
                sk.keyframe_insert("value", frame=f)
        for c in o.data.shape_keys.animation_data.action.layers[0].strips[0].channelbags[0].fcurves:
            for kp in c.keyframe_points:
                kp.interpolation = "LINEAR"


def clutter(coll):
    rnd = random.Random(4)
    vm = [vending(i, m).mesh(f"TK_Vending{i}") for i, m in enumerate(("TK_White", "TK_RedPaint", "TK_White"))]
    for i, (x, y, r) in enumerate(((FL + .82, 1.25, 0), (FL + .82, 2.32, 0), (FL + .82, 26.6, 0), (FR - .82, 4.45, math.pi), (FR - .82, 3.38, math.pi), (FR - .82, 28.2, math.pi), (FL + .82, -21.5, 0))):
        h = pave_h(y)
        inst(vm[i % 3], f"TK_Vending_{i}", coll, (x, y, h), r)
        s = 1 if r == 0 else -1
        lamp(coll, f"vending_{i}", "vending", (x + s * .06, y + s * .5, h + 1.2), (.9, .95), (s, 0, -.12))
    bike = bicycle().mesh("TK_Bicycle")
    for i, (x, y, r) in enumerate(((-2.98, -9.2, .06), (-2.96, -8.6, -.04), (-3.0, -8.02, .1), (-3.35, 28.6, 1.35), (-3.4, 29.2, 1.42), (-3.3, 29.8, 1.3), (6.98, -3.4, 3.1), (7.0, -4.6, 3.2), (8.55, 26.6, 1.5), (-4.75, -13.4, .05), (7.05, 31.2, .05))):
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


def build(coll, people_coll, quality):
    clutter(coll)
    return pedestrians(people_coll)
