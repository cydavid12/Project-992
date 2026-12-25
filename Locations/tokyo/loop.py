"""The drivable 60 s Tokyo lap: everything exists once and is carried one LAP ahead when the car has passed it.

    L = loop.Lap(track_dir, quality, car=<car library loader>)     # builds, needs Motion's exported track
    L.frame(f)                                                     # f = 0..1799, sets the whole scene for that picture
World-space textures are wrapped to one lap in the shaders, random windows belong to objects, and rain, ripples, people,
traffic, train, signals and lights are functions of f that return to their start after 1800 frames. See lap.py for the plan.
"""
import ctypes, functools, gc, json, math, os, random, sys
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
for p in (HERE, ROOT + "/Effects", ROOT + "/Vehicle", ROOT + "/Motion", ROOT + "/World"):
    if p not in sys.path:
        sys.path.append(p)
import set as tk, kit, street, buildings, rail, props, lighting, weather_fx, wet_road, surface, spray, links, lap as plan  # noqa: E402
from kit import B, M, inst  # noqa: E402

P, MID, B0, T = plan.LAP, plan.MID, plan.B0, plan.FRAMES / plan.FPS
BEHIND, AHEAD_PEOPLE, SMALL = 25., 150., 130.
DETAIL = ("TK_exterior", "TK_potted", "TK_security", "TK_plastic", "TK_cardboard", "TK_Bike", "TK_trash", "TK_utility", "TK_Vending", "TK_Tactile")
wrap = lambda t, period: (t + period / 2) % period - period / 2
SEC_A = dict(street.SEC, lap=P, flat=None, road=[(-30, 1.), (-12, .5), (32, .2), (62, .5), (MID, 1.)], lines=((-75., 4.7), (25., MID)), median=((-75., 6.5), (25.5, MID)),
             ground=False, ghost=())
_e = MID - B0      # local start of stretch B: the tunnel centre; local x = plan.EXIT - B0 is the exit portal
_x, _z = plan.EXIT - B0, P - 75. - B0
SEC_B = dict(SEC_A, dy=B0, road=[(-12, .5), (32, .25), (_z, .5)], pave=(_x, _z), lines=((_e, 4.7), (25., _z)), median=((_e, 6.5), (25.5, _z)), posts=(_x + 2, _z),
             bars=((_x + 48, 6.), (27., _z)), plots=((_x, 9.95), (23.05, _z)), yard=False, prefix="B", seed=23,
             manholes=((.4, -21.), (-.5, 3.1), (4.1, -8.5), (.3, 14.2), (4.6, 18.4), (.1, 33.), (4.3, 52.), (-.4, 71.), (.5, -61.), (4.5, -88.), (.2, 104.)),
             gullies=(-94, -78, -60, -43, -26, -5.2, 5.9, 27.2, 44, 61, 79, 97, 115, 132),
             rails=((-96, -84), (-80, -62), (-57, -39), (-35, -15), (-10, 4), (27.5, 45.5), (50, 70), (74, 92), (97, 117), (121, 137)),
             retain=((_x, _x + 34.),), poles_l=(-124, -98, -70, -41, -13.2, 25.9, 52., 78., 104., 129.), poles_r=(-111, -84, -56, -27, 5.2, 29.5, 56., 83., 110., 135.),
             ghost=(P - 66 - B0, P - 53 - B0), spans=((4, 3), (4, 4), (5, 5), (7, 7), (1, 1)), extra=((-.85, -78., 1.7, 5., 1), (-.85, 62., 1.7, 5., 1), (-.85, 112., 1.7, 5., 1)))


def trim():
    """Give freed heap back to the system: most of the building memory is only needed once."""
    bpy.data.batch_remove([m for m in bpy.data.meshes if m.users == 0]); gc.collect()
    for im in bpy.data.images:
        if im.source == "FILE" and im.has_data and not im.is_dirty and not im.packed_file:
            im.buffers_free()                             # Cycles holds its own copy while it renders
    try:                                                   # Blender for Linux allocates through TBB, which keeps freed pages
        ctypes.CDLL("libtbbmalloc.so.2").scalable_allocation_command(0, None)
    except (OSError, AttributeError):
        pass


def share_slots():
    """Cycles copies the whole mesh for every object that overrides a material on the object. So the faces that carry the override
    (the wall colour of a window module or shop) become one small mesh per colour, and everything else in the module stays one
    shared mesh for all of them, on a second object at the same place."""
    import bmesh
    made, halves, n = {}, {}, 0

    def part(me, slots, keep):
        k = me.name, slots, keep
        if k not in halves:
            c = me.copy(); bm = bmesh.new(); bm.from_mesh(c)
            bmesh.ops.delete(bm, geom=[f for f in bm.faces if (f.material_index in slots) != keep], context="FACES")
            bm.to_mesh(c); bm.free(); halves[k] = c
        return halves[k]

    for o in list(bpy.data.objects):
        if o.type != "MESH" or not o.name.startswith("TK_") or not any(q.link == "OBJECT" for q in o.material_slots):
            continue
        mats = tuple(q.material for q in o.material_slots)
        slots = tuple(i for i, q in enumerate(o.material_slots) if q.link == "OBJECT")
        for q in o.material_slots:
            q.link = "DATA"
        me = o.data
        if len(me.polygons) > 300 and len(slots) < len(mats) and o.parent is None:
            r = o.copy(); r.data = part(me, slots, False); r["p992_of"] = o.name
            for c in o.users_collection:
                c.objects.link(r)
            me = part(me, slots, True)
        k = me.name, tuple(m.name if m else "" for m in mats)
        if k not in made:
            c = made[k] = me.copy()
            for i, m in enumerate(mats):
                c.materials[i] = m
        o.data = made[k]; n += 1
    return n, len(made), len(halves)


def mem(label):
    if os.environ.get("P992_MEM"):
        q = {l.split(":")[0]: int(l.split()[1]) / 2**20 for l in open("/proc/self/status") if l.startswith(("VmRSS", "VmHWM"))}
        print("MEM %-10s now %.2f GB, peak %.2f" % (label, q["VmRSS"], q["VmHWM"]), flush=True)


class use:
    """Point the street builders at one stretch while it is built."""

    def __init__(self, sec, y0, y1):
        self.new = (sec, y0, y1)

    def __enter__(self):
        self.old = street.SEC, street.Y0, street.Y1
        street.SEC, street.Y0, street.Y1 = self.new

    def __exit__(self, *a):
        street.SEC, street.Y0, street.Y1 = self.old


# ------------------------------------------------------------------------------------------------ stretch B
SHOPS = {"izakaya": ("h00", "h05", "h11", "h12"), "cafe": ("h04",), "ramen": ("h01", "h07"), "drug": ("h02",), "bar": ("h03", "h13"), "books": ("h06",),
         "flower": ("h10",), "shutter": ("h08", "h09", "h14", "h15", None), "lobby": (None,)}
WALLS = ("TK_W_white", "TK_W_tilegrey", "TK_W_plaster", "TK_W_mosaic", "TK_W_sheet", "TK_Concrete", "TK_W_tilebrown", "TK_W_panel")


def shared_shops():
    """Shopfronts of the same kind, width and sign share one mesh; three furnishings of each keep neighbours different."""
    make = buildings.shop.__wrapped__ if hasattr(buildings.shop, "__wrapped__") else buildings.shop

    @functools.lru_cache(None)
    def mesh(kind, w, h, seed, sign, D):
        return make(kind, w, h, seed, sign, D).mesh(f"TK_shopmesh_{kind}_{len(bpy.data.meshes)}")

    class Shop:
        def __init__(self, *k):
            self.me = mesh(*k)

        def obj(self, name, coll, loc=(0, 0, 0), rot=0.):
            return inst(self.me, name, coll, loc, rot)

    def shop(kind, w, h, seed, sign, D=4.5):
        return Shop(kind, round(w, 2), h, seed % 3, sign, D)
    shop.__wrapped__ = make
    buildings.shop = shop


def plots(rnd, y0, y1):
    """Frontages that fill y0..y1 with no gap wider than 30 cm."""
    out, y, last = [], y0, None
    while y1 - y > 1.:
        left = y1 - y
        w = rnd.choice((5.6, 6.4, 7.2, 8., 9.6))
        if left - w < 5.6:
            w = left if left < 11. else round(left / 2, 2)
        style = rnd.choice(("zakkyo", "zakkyo", "office", "mansion", "old"))
        fl = rnd.choice({"old": (3, 4), "office": (6, 7, 8, 9), "mansion": (5, 6, 7, 8), "zakkyo": (4, 5, 6, 7)}[style])
        wall = rnd.choice([q for q in WALLS if q != last and (q != "TK_W_sheet" or style == "old")]); last = wall
        kinds = [k for k in SHOPS if k != "lobby"]
        a = rnd.choice(kinds)
        shops = [(a, 1., rnd.choice(SHOPS[a]))]
        if w > 7. and style != "old":
            b = "lobby" if rnd.random() < .5 else rnd.choice([k for k in kinds if k != a])
            shops = [(a, .5, shops[0][2]), (b, .5, rnd.choice(SHOPS[b]))]
        out.append([y, w - .02, fl, wall, style, shops])
        y += w
    return out


def street_b(col, quality, y0=None):
    """y0: lap coordinate where the road begins, when a link tunnel lies before it."""
    rnd = random.Random(565)
    rec = lambda: set(bpy.data.objects)
    before = rec()
    y0 = _e if y0 is None else y0 - B0
    sec = dict(SEC_B, lines=((y0, 4.7), (25., _z)), median=((y0 + (links.NOSE if y0 > _e else 0.), 6.5), (25.5, _z)))
    with use(sec, y0, _z):
        street.build(col["road"], quality)
        for side in "LR":
            run = plots(rnd, _x + 2., 9.6) + plots(rnd, 23.4, _z - .1)
            deck = ["v%02d" % i for i in (0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18)]
            rnd.shuffle(deck)
            for i, (y, w, fl, wall, style, shops) in enumerate(run):
                L = side == "L"
                def flank(k):          # storey from which this side stands above its neighbour
                    n = run[k] if 0 <= k < len(run) and abs((run[k][0] + run[k][1] if k < i else run[k][0]) - (y if k < i else y + w)) < 1. else None
                    return 0 if n is None else n[2] if n[2] < fl else None
                a, b = flank(i - 1), flank(i + 1)
                corner = None
                if abs(y + w - 9.6) < .2 or abs(y - 23.4) < .2:
                    far = abs(y - 23.4) < .2              # flank on the side road, counted in the building's own direction
                    k = rnd.choice(("cafe", "ramen", "books", "izakaya"))
                    corner = (int(far != L), [(k, 4.4, SHOPS[k][0]), ("shutter", 2.8, None)], [(rnd.choice(("h12", "g1")), 2.8, 1)])
                n = rnd.choice((1, 1, 2)) if style != "old" else rnd.choice((0, 1))
                yy = .45 if L else w - .45
                buildings.building(col["buildings"], rnd, f"B{side}{i}", (street.FL, y, street.pave_h(y + w / 2)) if L else (street.FR, y + w, street.pave_h(y + w / 2)), 0. if L else math.pi, w, fl,
                                   wall=wall, style=style, shops=shops, blades=[(deck[(i * 2 + q) % len(deck)], yy, rnd.choice((.7, .75, .8))) for q in range(n)],
                                   sides=(a, b) if L else (b, a), detail=True, corner=corner)
        for i, (x, y, rot, w) in enumerate(((-14.4, 9.8, 1, 8.), (-22.6, 9.8, 1, 9.), (-31.8, 9.8, 1, 9.), (-22.6, 23.4, -1, 8.), (-31., 23.4, -1, 8.), (-39., 23.4, -1, 8.),
                                            (26.8, 9.8, 1, 8.), (35., 9.8, 1, 8.), (43., 9.8, 1, 8.), (18.6, 23.4, -1, 8.), (27., 23.4, -1, 8.), (35., 23.4, -1, 8.))):
            k = rnd.choice(("cafe", "ramen", "drug", "shutter"))
            buildings.building(col["buildings"], rnd, f"BS{i}", (x, y, .03), rot * math.pi / 2, w, rnd.randint(4, 9), wall=rnd.choice(WALLS[:4]), style=rnd.choice(("zakkyo", "office", "mansion")),
                               shops=[(k, 1., SHOPS[k][0])], detail=False, sides=(0, 0))
        for i, (x, rot) in enumerate(((-56., 0.), (60., math.pi))):
            buildings.building(col["buildings"], rnd, f"BE{i}", (x, 6. if i == 0 else 26., .03), rot, 20., 8, wall="TK_W_white", style="mansion", shops=[("drug", .5, "h02"), ("cafe", .5, "h04")], detail=False)
        # street furniture from the same kit, in its own order
        h = street.pave_h
        vm = [bpy.data.meshes.get(f"TK_Vending{i}") for i in range(3)]
        spots = [(y, s) for y in (-98, -83, -66, -52, -37, -24, -13, 2., 28.5, 41, 55, 68, 82, 96, 109, 124) for s in "LR" if rnd.random() < .8]
        for i, (y, s) in enumerate(spots):
            x, r, d = (street.FL + .82, 0., 1) if s == "L" else (street.FR - .82, math.pi, -1)
            y += rnd.uniform(-3., 3.) if y > 30 or y < -12 else 0.
            q = rnd.random()
            if q < .4:
                for j in range(rnd.choice((1, 2))):
                    inst(vm[(i + j) % 3], f"TK_VendingB_{i}{j}", col["props"], (x, y + j * 1.07, h(y)), r)
                    kit.lamp(col["props"], f"vendingB_{i}{j}", "vending", (x + d * .06, y + j * 1.07 + d * .5, h(y) + 1.2), (.9, .95), (d, 0, -.12))
            elif q < .65:
                for j in range(rnd.randint(2, 4)):
                    inst(bpy.data.meshes["TK_Bicycle"], f"TK_BikeB_{i}{j}", col["props"], (-3.35 if s == "L" else 7.1, y + j * .62, h(y)), (0, .1, 1.4 + rnd.uniform(-.1, .1)))
            elif q < .8:
                kit.place("trashbag", col["props"], (-3.0 if s == "L" else 7., y, h(y)), rnd.uniform(0, 6))
                kit.place("cardboard_box_01", col["props"], (-3.3 if s == "L" else 7.3, y + .7, h(y)), rnd.uniform(0, 3))
            else:
                kit.place("utility_box_02", col["props"], (street.FL + .35 if s == "L" else street.FR - .35, y, h(y)), r + math.pi / 2)
                kit.place("potted_plant_01", col["props"], (street.FL + .45 if s == "L" else street.FR - .45, y + 1.4, h(y)), rnd.uniform(0, 6), scale=.8)
        props.roadworks(col["props"], plan.WORKS[1] - 2. - B0, plan.WORKS[2] - 2. - B0)
    new = rec() - before
    for o in new:
        if o.parent is None:
            o.location.y += B0
    for n in ("Red", "Amber", "Green"):                 # junction B has its own lamp phases
        for o in new:
            if o.name.startswith("TK_Signal_"):
                for s in o.material_slots:
                    if s.material and s.material.name == "TK_Sig" + n:
                        s.link = "OBJECT"; s.material = own("TK_Sig" + n)
            if o.name.startswith("TK_PedSignal"):
                for s in o.material_slots:
                    if s.material and s.material.name in ("TK_Ped" + n, "TK_Ped" + n + "2"):
                        k = s.material.name; s.link = "OBJECT"; s.material = own(k)
    for n in ("TK_SigRed", "TK_SigAmber", "TK_SigGreen", "TK_PedRed", "TK_PedGreen", "TK_PedRed2", "TK_PedGreen2"):
        own(n)
    return new


def own(name):
    m = bpy.data.materials.get(name + "_B")
    if m is None:
        m = M(name).copy(); m.name = name + "_B"
    return m


def tunnel(col, clip="loop"):
    """The lap's tunnel, lit end to end. A smoke curtain at its low point hides the far mouth. In a link clip the bore of
    links.py takes over at links.CUT; the arrival also needs the whole tunnel that lies one lap ahead."""
    out = []

    def bore(cut, mirrored):
        old = rail.TUN, rail.LAMPS, rail.OPEN
        end = cut or MID
        rail.TUN, rail.OPEN = (60., end, end, end), bool(cut)
        rail.LAMPS = [y for y in [61.5 + 6. * i for i in range(4)] + [91.5, 103.5, 115.5, 127.5] if y < end - 2.]
        before = set(bpy.data.objects)
        with use(dict(SEC_A), -75., end):
            rail.tunnel(col)
            if cut:
                links.lip(clip, col, street.road_z)
            else:
                b = B(); z = street.road_z(MID)
                for x in np.arange(-3., 6.5, 1.2):
                    b.box((x + .02, MID - .02, z + 4.75), (min(x + 1.18, 6.5), MID + .02, z + 6.3), "TK_Galv", .004)
                b.box((-3.05, MID - .05, z + 4.68), (6.55, MID + .05, z + 4.76), "TK_Tactile", .01)
                b.obj("TK_SmokeCurtain", col)
        rail.TUN, rail.LAMPS, rail.OPEN = old
        new = [o for o in bpy.data.objects if o not in before]
        far = []
        if mirrored:
            for o in new:
                if o.type == "MESH" and "SmokeCurtain" not in o.name:
                    far.append(inst(o.data, o.name + "_out", col, (o.location.x, 2 * MID - o.location.y, o.location.z), 0., (1, -1, 1)))
                elif o.type == "EMPTY":
                    e = kit.lamp(col, o.name[8:] + "_out", o["p992_light"], (o.location.x, 2 * MID - o.location.y, o.location.z), o["p992_size"])
                    e.rotation_quaternion = o.rotation_quaternion
                    far.append(e)
        return new, far

    if clip == "loop":
        a, b = bore(None, True); return a + b
    if clip == "departure":
        return bore(links.CUT[clip], False)[0]
    a, _ = bore(None, False)
    entry, exit_ = bore(2 * MID - links.CUT[clip], True)
    for o in entry:                                        # only the mirror image is wanted here
        bpy.data.objects.remove(o)
    return a + exit_


# ------------------------------------------------------------------------------------------------ shaders
def wrap_materials():
    """World position in every set material becomes a position inside one lap, so the copy of a wall one lap on is the same wall.
    The jump of the wrap lies under the smoke curtain."""
    w0 = MID - P
    g = kit._worldbox()
    far = g.copy(); far.name = "TK_FarBox"              # distant towers travel with the camera: their windows are fixed to them
    ge = next(n for n in far.nodes if n.type == "NEW_GEOMETRY")
    tc = far.nodes.new("ShaderNodeTexCoord")
    for l in list(far.links):
        if l.from_node == ge and l.from_socket.name == "Position":
            far.links.new(tc.outputs["Object"], l.to_socket)
    trees = [g]
    for m in bpy.data.materials:
        if not m.name.startswith("TK_") or not m.node_tree:
            continue
        if m.name.startswith("TK_Tower"):
            for n in m.node_tree.nodes:
                if n.type == "GROUP" and n.node_tree == g:
                    n.node_tree = far
            continue
        trees.append(m.node_tree)
    for t in trees:
        if t.get("p992_lap"):
            continue
        t["p992_lap"] = 1
        links = [l for l in t.links if l.from_node.type == "NEW_GEOMETRY" and l.from_socket.name == "Position"]
        if not links:
            continue
        geo = t.nodes.new("ShaderNodeNewGeometry"); s = t.nodes.new("ShaderNodeSeparateXYZ"); c = t.nodes.new("ShaderNodeCombineXYZ")
        w = t.nodes.new("ShaderNodeMath"); w.operation = "WRAP"
        w.inputs[1].default_value, w.inputs[2].default_value = w0 + P, w0
        t.links.new(geo.outputs["Position"], s.inputs[0]); t.links.new(s.outputs[1], w.inputs[0])
        for a, b in ((s.outputs[0], 0), (w.outputs[0], 1), (s.outputs[2], 2)):
            t.links.new(a, c.inputs[b])
        for sock in [l.to_socket for l in links]:
            t.links.new(c.outputs[0], sock)


# ------------------------------------------------------------------------------------------------ traffic
CAR_MATS = {"Glass": ((.01, .012, .013), .03, 0.), "GlassDark": ((.004, .004, .005), .03, 0.), "Chrome": ((.6, .6, .6), .12, 1.), "Mirror": ((.8, .8, .8), .03, 1.), "Rim": ((.32, .33, .34), .3, 1.),
            "RimDark": ((.03, .03, .03), .4, .5), "Disc": ((.25, .25, .25), .35, 1.), "Tyre": ((.012, .012, .012), .75, 0.), "Plate": ((.5, .5, .46), .4, 0.), "LensClear": ((.35, .36, .37), .05, .4),
            "LampBowl": ((.5, .5, .5), .15, 1.), "LensRed": ((.12, .004, .004), .08, 0.), "Skin": ((.3, .17, .11), .5, 0.), "Seat": ((.03, .03, .03), .8, 0.), "Cloth": ((.04, .045, .05), .85, 0.)}
CAR_GLOW = {"Head": ((.92, .96, 1.), 160.), "Drl": ((.9, .95, 1.), 14.), "Tail": ((1., .02, .01), 6.), "Sign": ((1., .72, .3), 3.)}


def car_mat(n, paint):
    k = "TV_" + n + (paint[0] if n == "Paint" else "")
    m = bpy.data.materials.get(k)
    if m:
        return m
    m = bpy.data.materials.new(k); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    col, r, me = (paint[1], .3, .3) if n == "Paint" else CAR_MATS.get(n, ((.012, .012, .013), .55, 0.))
    if n in CAR_GLOW:
        col = CAR_GLOW[n][0]
        b.inputs["Emission Color"].default_value = (*col, 1); b.inputs["Emission Strength"].default_value = CAR_GLOW[n][1]
    b.inputs["Base Color"].default_value = (*col, 1); b.inputs["Roughness"].default_value = r; b.inputs["Metallic"].default_value = me
    if n == "Paint":
        b.inputs["Coat Weight"].default_value = 1.; b.inputs["Coat Roughness"].default_value = .03
    return m


def np_mesh(name, m, paint):
    me = bpy.data.meshes.new(name)
    me.from_pydata(m.V.tolist(), [], m.F.tolist())
    names = sorted(set(m.M))
    for n in names:
        me.materials.append(car_mat(n, paint))
    me.polygons.foreach_set("material_index", [names.index(n) for n in m.M])
    me.polygons.foreach_set("use_smooth", [True] * len(m.F))
    me.normals_split_custom_set_from_vertices(m.N.tolist())
    return me


class Vehicle:
    def __init__(self, col, name, kind, paint):
        import traffic_cars as tc
        sh = tc.CARS[kind](1); s = sh.s
        self.R, self.root = s["R"], bpy.data.objects.new("TV_" + name, None)
        col.objects.link(self.root)
        self.obs = [inst(np_mesh("TV_" + name, sh.mesh, paint), "TV_body_" + name, col, parent=self.root)]
        wm = np_mesh("TV_wheel_" + name, tc.wheel(R=s["R"], w=s["tw"], rim=s["R"] * .62, lod=1), paint)
        tr = s["W"] / 2 - s["tw"] / 2 - .035
        self.wheels = [inst(wm, "TV_whl_" + name, col, (x, y, s["R"]), 0., (1 if x > 0 else -1, 1, 1), parent=self.root) for x in (-tr, tr) for y in (0., s["WB"])]
        self.obs += self.wheels
        self.beam = []
        for x in (-.62, .62):
            d = bpy.data.lights.new("TV_beam_" + name, "SPOT"); d.energy, d.spot_size, d.spot_blend, d.shadow_soft_size, d.color = 420., 1.15, .8, .06, (.92, .96, 1.)
            o = bpy.data.objects.new("TV_beam_" + name, d); col.objects.link(o)
            o.parent, o.location, o.rotation_euler = self.root, (x, s["y1"] + .06, .64), (math.radians(82), 0, 0)
            o.visible_camera = o.visible_glossy = False
            self.beam.append(o)

    def pose(self, bf, at):
        """at(q) -> (x, y, z, heading, pitch, metres rolled) at q frames from now; keyed around the frame for real motion blur."""
        for q in (-1, 0, 1):
            x, y, z, h, p, d = at(q)
            self.root.location, self.root.rotation_euler = (x, y, z), (p, 0, h)
            self.root.keyframe_insert("location", frame=bf + q)
            for w in self.wheels:
                w.rotation_euler = (-d / self.R, 0, 0); w.keyframe_insert("rotation_euler", index=0, frame=bf + q)
        for o in (self.root, *self.wheels):
            straight(o)

    def show(self, on):
        for o in (*self.obs, *self.beam):
            o.hide_render = not on


def straight(o):
    for c in o.animation_data.action.layers[0].strips[0].channelbags[0].fcurves:
        for k in c.keyframe_points:
            k.interpolation = "LINEAR"


def unkey(o):
    if o.animation_data:
        o.animation_data_clear()


# ------------------------------------------------------------------------------------------------ rain shelter
def roof_tree(objs, least=.004):
    """World-space tree of the static roofs. Triangles thinner than a hand cannot keep a drop off and are left out."""
    V, T, n = [], [], 0
    for o in objs:
        me = o.data; me.calc_loop_triangles()
        v = np.empty(len(me.vertices) * 3, "f"); me.vertices.foreach_get("co", v)
        t = np.empty(len(me.loop_triangles) * 3, "i"); me.loop_triangles.foreach_get("vertices", t)
        M = np.array(o.matrix_world, "f"); v = v.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]; t = t.reshape(-1, 3)
        a, b, c = (v[t[:, i]] for i in range(3))
        t = t[np.linalg.norm(np.cross(b - a, c - a), axis=1) > least]
        used, t = np.unique(t, return_inverse=True)
        V.append(v[used]); T.append(t.reshape(-1, 3) + n); n += len(used)
    return BVHTree.FromPolygons(np.concatenate(V).tolist(), np.concatenate(T).tolist(), all_triangles=True)


class Shelter:
    """Roofs and ground of one lap plus the moving car, asked in world space at any lap."""

    def __init__(self, objs, car, ego):
        """car: a ready tree of the car's outside in world space, standing where ego stands now."""
        self.set, self.car = roof_tree(objs), car
        self.M0, self.ego = ego.matrix_world.copy(), ego
        self.sync()

    def sync(self):
        self.to = self.M0 @ self.ego.matrix_world.inverted(); self.back = self.to.inverted()

    def ray_cast(self, o, d, dist=1e4):
        k = math.floor((o.y + 75.) / P) * P
        a = self.set.ray_cast(Vector((o.x, o.y - k, o.z)), d, dist)
        c = self.car.ray_cast(self.to @ o, self.to.to_3x3() @ d, dist)
        if c[0] is not None and (a[0] is None or c[3] < a[3]):
            return self.back @ c[0], (self.back.to_3x3() @ c[1]).normalized(), c[2], c[3]
        return (None,) * 4 if a[0] is None else (a[0] + Vector((0, k, 0)), a[1], a[2], a[3])


class Weather(weather_fx.Weather):
    """The place's rain, wet road, splashes and haze. The car itself belongs to Effects/car_weather."""
    speed, air = 0., 0.                                    # m/s now; 0 open street .. 1 deep in a link bore, where the haze ends

    def setup(self, camera, body):
        self.cam, self.body = camera, body
        weather_fx.render_settings.apply(bpy.context.scene, self.quality)
        weather_fx.wet_road.apply_all(weather_fx.SHELTER)
        weather_fx.fog.install(bpy.context.scene, lighting.HAZE)
        for q, g in (("rain_near", 4.5), ("rain_mid", 7.), ("rain_far", 4.5)):    # a night exposure holds the streaks that cross a lamp or a sign
            weather_fx.rain.LAYERS[q]["gain"] = g

    def update(self, lf):
        st, sc = self.state, bpy.context.scene
        wet_road.set_state(st, lf)
        weather_fx.ripples.update(st, lf, self.quality)
        weather_fx.rain.update_all(st, lf, self.cam, shelter=self.shelter, cam_vel=(0., self.speed, 0.))
        if self.quality == "final":
            c, y = self.cam.matrix_world.translation.y, self.body.matrix_world.translation.y
            weather_fx.splash.update(st, lf, self.shelter, ((-5., 6.5, c + .8, c + 9., 6., .5), (-1.05, 1.05, y - 1.1, y + 3.5, 6., .15), (-6., 9., c + 9., c + 26., 6., .35)))
        weather_fx.fog.update(sc, st.with_(fog=st.fog * (1 - self.air)), self.cam)

    def road_film(self, y):
        """Tyres carry water into the tunnel and lose it; the ramp behind the exit is wet again."""
        s = weather_fx.fxs.smooth
        y = (y + 75.) % P - 75.
        return 1 - s(62., 100., y) * (1 - s(203., 214., y))


# ------------------------------------------------------------------------------------------------ the lap
class Lap:
    def __init__(self, track_dir, quality="final", car=None, clip="loop", precip=9.0):
        import apply, common, car_weather, car_weather_drive
        bpy.ops.wm.read_factory_settings(use_empty=True)
        sc = self.sc = bpy.context.scene
        tk._assets(); shared_shops()
        self.clip, self.off = clip, {"arrival": 360}.get(clip, 0)      # clip frame f shows loop time f + off
        dep, arr = clip == "departure", clip == "arrival"
        cut = links.CUT.get(clip)
        top = bpy.data.collections.new("TK_Set"); sc.collection.children.link(top)
        col = self.col = {}
        for n in ("road", "buildings", "rail", "train", "tunnel", "props", "people", "far", "traffic"):
            col[n] = bpy.data.collections.new("TK_" + n); top.children.link(col[n])
        with use(dict(SEC_A, **(dict(lines=((-75., 4.7), (25., cut)), median=((-75., 6.5), (25.5, cut - links.NOSE))) if dep else {})), -75., cut if dep else MID):
            street.build(col["road"], quality)
            tk._buildings(col["buildings"], loop=True)
            rail.build_rail(col["rail"], quality)
            props.clutter(col["props"])
            rail.expressway(col["rail"])
            self.train = rail.train(col["train"])
        mem("street A"); lap_a = set(top.all_objects)
        tunnel(col["tunnel"], clip)
        if arr:                                            # of the loop's tunnel only the exit stands here, the rest is one lap on
            lap_a |= {o for o in col["tunnel"].objects if not o.name.rstrip("0123456789").rstrip(".").endswith("_out")}
        if not dep:
            street_b(col, quality, cut)
        self.ahead = {o.name for o in lap_a} if arr else set()
        self.link = []
        if cut:
            surf = links.surface(clip)
            c = bpy.data.collections.new("TK_link"); top.children.link(c)
            self.link = list(links.build(clip, c).values())
            self.opposing = links.Opposing(clip, surf)
        rail.skyline(col["far"], quality); mem("set")
        self.actors = {}
        # ---- motion, car, camera
        zero = lambda q: int(np.argmin(np.abs(q["frame"])))
        d = self.d = dict(np.load(os.path.join(track_dir, "loop.npz")))     # schedules always follow the loop
        self.i0 = zero(d)
        c = self.c = d if clip == "loop" else dict(np.load(os.path.join(track_dir, clip + ".npz")))
        self.c0 = zero(c)
        body, ccol, _ = car(common, quality)
        info = apply.apply(track_dir, clip, frame0=1, lamps=False)
        self.cam, self.ego, self.body = info["camera"], info["ego"], body
        self.cam.data.dof.use_dof = True; self.cam.data.dof.focus_distance, self.cam.data.dof.aperture_fstop = 6.6, 5.6
        shutter = sc.render.motion_blur_shutter
        sc.frame_set(1); bpy.context.view_layer.update()
        mem("car")
        cars = [o for o in ccol.all_objects if o.type == "MESH"]
        self.signals()
        self.people()
        self.vehicles()
        mem("actors")
        # ---- light rig
        self.lights(cars)
        # ---- weather
        tr = tuple(float(v) for v in d["v"][self.i0:self.i0 + 2 * plan.FRAMES:2])
        self.fx = Weather(weather_fx.fxs.FXState(air_temp=weather_fx.AIR_TEMP, humidity=.92, wetness=.92, precip=precip, fog=.60, wind=(-1.5, .5), disabled=("exhaust",), seed=992160,
                                                 track_start=1, speed_track=tr, shutter_frames=shutter, loop_frames=plan.FRAMES, lap=P), quality)
        # shelter boxes in wrapped shader coordinates: bridge, tunnel to the wrap, tunnel after it
        weather_fx.SHELTER = ((-8., 12., 36., 45.), (-12., 16., 60., MID + 20.), (-12., 16., MID - P - 20., plan.EXIT - P))
        roofs = [o for o in bpy.data.objects if o.type == "MESH" and o.name.startswith(("TK_body_", "TK_Road", "TK_Pavement", "TK_Median", "TK_RailDeck", "TK_Tunnel", "TK_Portal", "TK_Plots", "TK_Expressway", "TK_LinkLip"))] + [o for o in self.link if o.type == "MESH" and "_Tunnel_" in o.name]
        self.fx.setup(self.cam, body)
        sc.render.use_motion_blur, sc.render.motion_blur_shutter, sc.render.motion_blur_position = True, shutter, "CENTER"
        sc.frame_set(1)
        weather_fx.tail_beads(car_weather.geo, body)
        self.cw = car_weather.CarWeather(body, car_weather_drive.Drive.from_track(track_dir, clip), "tokyo", quality=quality,
                                         mouth=links.MOUTH_FRAME.get(clip, 180))
        sc.cycles.volume_bounces = 2
        car_weather.geo._cache.clear(); trim(); mem("carweather")     # its search tree of the whole car has done its work
        tree = roof_tree([o for o in cars if o.name.startswith(("P992_Body_", "P992_Glass", "P992_Aero_Wing"))], 0.)
        self.fx.shelter = self.shelter = Shelter(roofs, tree, self.ego)
        mem("shelter")
        wrap_materials()
        print("SHARED", *share_slots()); self.register(); mem("shaders")

    # -------------------------------------------------- schedules
    def signals(self):
        """Junction B turns red so that the car has to stop, junction A only while the car is far from it."""
        v = self.d["v"][self.i0:self.i0 + 2 * plan.FRAMES:2]
        st = np.nonzero(v < 1e-6)[0]
        self.stop = (st[0] / plan.FPS, st[-1] / plan.FPS) if len(st) else (33.9, 38.8)
        a, b = self.stop
        self.phase_b = lambda t: "red" if a - 5. <= t < b - .4 else "amber" if a - 8. <= t < a - 5. else "green"
        self.phase_a = lambda t: "red" if 17. <= t < 40. else "amber" if 14. <= t < 17. else "green"
        y = plan.START + self.d["s"][self.i0:self.i0 + 2 * plan.FRAMES:2]
        self.pass_time = lambda Y: float(np.interp((Y - plan.START) % P, y - y[0], np.arange(len(y)) / plan.FPS))

    def people(self):
        """Walkers keep a 60 s clock centred on the moment the car passes them, so their restart is never in view."""
        c = self.col["people"]
        with use(SEC_A, -75., MID):
            props.pedestrians(c)
        group = dict(props.ACTORS); props.ACTORS.clear()
        for n, act in group.items():
            sig = n.startswith("TK_SigPed")
            o = bpy.data.objects[n]
            self.actors[n] = dict(o=o, act=act, dy=B0 if sig else 0., t0=self.stop[0] - 5.2 if sig else self.pass_time(0.) - 3., wrap=T)
        if self.clip != "departure":                       # the guard beside the roadworks: rain cape, helmet, no umbrella
            v = props.variant(1337, False); v["hat"] = "cap"
            v["colours"].update(outer=[.42, .30, .02], top=[.42, .30, .02], bottom=[.03, .04, .08], accent=[.5, .5, .46])
            y = plan.WORKS[1] - 6. - B0
            with use(SEC_B, _e, _z):
                act = props.motion.idle_actor(v, (-2.95, y, street.pave_h(y)), 2.9, "wait", .4)
            self.actors["TK_Guard"] = dict(o=props.figure(c, "TK_Guard", act), act=act, dy=B0, t0=self.pass_time(plan.WORKS[1]), wrap=T)
        rnd = random.Random(88)
        if self.clip == "departure":
            return
        with use(SEC_B, _e, _z):
            for i, y in enumerate((-101., -82., -68., -49., -33., -19., -6., 1.5, 31., 38., 52., 66., 83., 97., 118., 131.)):
                left = rnd.random() < .5
                x, d, v, clear = (rnd.uniform(-4.4, -3.5) if left else rnd.uniform(7.2, 8.4)), rnd.choice((-1, 1)), rnd.uniform(1.0, 1.25), rnd.random() < .5
                lo, hi = -(14 if y < -90 else 26), 40
                pts = [(x, y + d * q, street.pave_h(y + d * q)) for q in range(lo, hi, 2)]
                act = props.motion.make_actor(props.variant(500 + 17 * i, True, clear, False), pts, v, lo / v, phase0=rnd.random())
                n = f"TK_WalkB_{i:02d}"
                self.actors[n] = dict(o=props.figure(c, n, act), act=act, dy=B0, t0=self.pass_time(B0 + y), wrap=T)
            for i, (x, y, h, pose) in enumerate(((-3.7, 24.6, 3.2, "wait"), (-4.4, 25.1, 3., "phone"), (7.6, 24.6, 3.1, "wait"), (8.4, 9.4, 1.4, "chat"), (-4.5, -43., -1.2, "phone"), (8.6, 72., 1.3, "phone"))):
                act = props.motion.idle_actor(props.variant(900 + 13 * i, True, i % 2 == 0, False), (x, y, street.pave_h(y)), h, pose, rnd.random())
                n = f"TK_WaitB_{i:02d}"
                self.actors[n] = dict(o=props.figure(c, n, act), act=act, dy=B0, t0=self.pass_time(B0 + y), wrap=T)

    def vehicles(self):
        """Oncoming cars cover exactly one lap in 60 s and cross junction B on green; one car crosses it on its own green."""
        c = self.col["traffic"]; v = P / T
        dark, white, silver, blue = ("a", (.012, .013, .015)), ("b", (.6, .6, .58)), ("c", (.3, .31, .32)), ("d", (.02, .035, .07))
        self.oncoming = []
        for i, (kind, paint, tb) in enumerate((("taxi_white", dark, 5.), ("kei", white, 11.5), ("sedan", silver, 20.), ("van", white, 47.), ("sedan", blue, 54.))):
            assert self.phase_b(tb) == "green", tb       # tb: second at which it passes the centre of junction B
            self.oncoming.append((Vehicle(c, f"on{i}", kind, paint), lambda t, tb=tb: B0 + 16. - v * (t - tb)))
        self.cross = Vehicle(c, "cross", "taxi_white", silver)
        self.v = v

    def lights(self, cars):
        sc = self.sc
        limit = lighting.CROWD_LIMIT; lighting.CROWD_LIMIT = {}
        bpy.context.view_layer.update()
        made = lighting.build()
        lighting.CROWD_LIMIT = limit
        for k, n in limit.items():                       # the same restraint as the still, once round each junction
            ls = made.get(k, [])
            good = {o for Y in (0., B0, B0 - 80., B0 + 80.) for o in sorted(ls, key=lambda o: (o.location - Vector((0, Y, 0))).length)[:n if Y in (0., B0) else 1]}
            made[k] = list(good)
            for o in ls:
                if o not in good:
                    bpy.data.objects.remove(o)
        for o in made.get("sign_crimson", []):           # beside a moving camera a full-strength red sign floods a whole facade
            if min(abs(o.location.y - Y) for Y in (14., B0 + 14.)) > 16.:
                o.data.energy *= .35
        lighting.facade_wash()
        for o in [o for o in lighting._collection().objects if o.name.startswith("TK_Wash_")]:
            q = o.copy(); q.data = o.data.copy(); q.location.y += B0; q["p992_kind"] = o["p992_kind"] = "wash"
            lighting._collection().objects.link(q)
        self.lamps = [(o, o.matrix_world.translation.copy() if o.parent else o.location.copy(), o.data.energy) for o in lighting._collection().objects if o.get("p992_kind")]
        ego = self.ego
        n0 = set(lighting._collection().objects)
        lighting.brake_glow(self.body)
        lighting.car_accents(self.body, cars, [o for o in cars if "Tyre" in o.name or "Rim" in o.name])
        self.accents = []
        for o in lighting._collection().objects:
            if o in n0 or o.name == "P992_BrakeGlow":
                continue
            m = o.matrix_world.copy() if o.matrix_world.translation.length else o.matrix_basis.copy()
            m = o.matrix_basis.copy()
            o.parent = ego; o.matrix_basis = m
            self.accents.append((o, m.translation.copy(), o.data.energy))

    def movers(self):
        return [v.root for v, _ in self.oncoming] + [self.cross.root, self.train]

    # -------------------------------------------------- bookkeeping
    def register(self):
        """Every static thing with its extent along the lap."""
        bpy.context.view_layer.update()
        self.static = []
        skip = {o for a in self.actors.values() for o in (a["o"],)}
        for n in ("road", "buildings", "rail", "tunnel", "props"):
            for o in self.col[n].objects:
                if o.type != "MESH" or o in skip:
                    continue
                ys = [(o.matrix_world @ Vector(c)).y for c in o.bound_box]
                self.static.append([o, o.location.y, min(ys), max(ys), o.name.startswith(DETAIL), None, P if o.get("p992_of", o.name) in self.ahead else 0.])

    def frame(self, f):
        """Everything for loop frame f. Blender's current frame is f + 1."""
        sc, bf, lf = self.sc, f + 1, f + self.off
        t = lf / plan.FPS
        for q in self.oncoming + [(self.cross, None)]:
            for o in (q[0].root, *q[0].wheels):
                unkey(o)
        unkey(self.train)
        sc.frame_set(bf); bpy.context.view_layer.update()
        cy = round(self.cam.matrix_world.translation.y, 2) + .0037      # clear of every limit below, so that both ends of the loop decide alike
        car_y = self.ego.matrix_world.translation.y
        k = math.floor((cy - 62.) / P)                   # the view is closed by the next low point of the road
        end = MID + 3. + (k + 1) * P
        dep, arr = self.clip == "departure", self.clip == "arrival"
        # a departure never sees the next lap
        shift = (lambda hi, lo=0.: 0. if hi > cy - BEHIND else -P) if dep else (lambda hi, lo=0.: max(math.ceil((cy - BEHIND - hi) / P) * P, lo))
        shown = 0
        for s in self.static:
            o, y0, lo, hi, small, was, least = s
            d = shift(hi, least)
            on = d >= 0 and lo + d < end and not (small and lo + d - cy > SMALL)
            if was != (d, on):
                o.location.y, o.hide_render, s[5] = y0 + d, not on, (d, on)
            shown += on
        for o in self.col["far"].objects:                # scale 2.5 keeps the picture of the still and pushes it behind the city
            b = o.get("p992_base")
            if b is None:
                b = o["p992_base"] = list(o.location)
            o.scale = (2.5,) * 3; o.location = (b[0] * 2.5, b[1] * 2.5 + cy + 7.4, b[2] * 2.5 - 2.2)
        s_ = weather_fx.fxs.smooth
        for o, p, e in self.lamps:
            y = p.y + shift(p.y - 6., P if arr and p.y < links.CUT["arrival"] else 0.)
            far = 130. if o["p992_kind"] in ("street", "tunnel", "wash") else 85.
            g = (1 - s_(far - 30., far, y - cy)) * s_(-BEHIND + 6., -12., y - cy)
            o.location.y, o.data.energy, o.hide_render = y, e * g, g <= 0
        # signs beside the car sweep past it: they stand on the street at a fixed pitch that divides the lap
        pitch = P / round(P / 22.)
        for o, p, e in self.accents:
            if "Tyre" in o.name:
                continue
            y = (p.y - car_y + 11.) % pitch - 11.
            o.location.y = y
            inside = s_(56., 66., (car_y + 75.) % P - 75.) * (1 - s_(200., 210., (car_y + 75.) % P - 75.))
            o.data.energy = e * 1.25 * s_(-11., -7., y) * (1 - s_(6., 11., y)) * (1 - inside) + 1e-6
        # signals and lamps
        a, b = self.phase_a(t), self.phase_b(t)
        ch = lambda n: float(self.c[n][self.c0 + 2 * f])
        lighting.update(1., ch("brake"), a, ch("indicator_l"), ch("indicator_r"))
        street.set_signal(a)
        if not dep:                                        # junction B is not built for the way out
            street.set_signal(b, suffix="_B")
        for o, p, e in self.lamps:
            if o["p992_kind"] == "signal":
                o.data.color = lighting.SIGNAL[a if p.y < 200. else b]
        M("TK_WorkLamp").node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 12. if lf % 30 < 15 else .4
        # traffic
        z = lambda y: plan.profile(y)
        for veh, Y in self.oncoming:
            y = Y(t); y += math.ceil((cy - 12. - y) / P) * P
            def at(q, y=y, Y=Y):
                yy = y - self.v * q / plan.FPS
                if self.link and self.opposing.inside(yy):
                    a, b = (self.opposing.at(yy + e) or (4.35, z(yy + e)) for e in (0., -2.7))
                    return a[0], yy, a[1], math.pi, math.atan2(b[1] - a[1], 2.7), -yy
                return 4.35, yy, z(yy), math.pi, math.atan2(z(yy - 2.7) - z(yy), 2.7), -yy
            seen = y < min(end, cy + 420.)
            if self.link and self.opposing.inside(y):
                seen = self.opposing.at(y) is not None
            elif dep and y > links.JOIN["departure"]:
                seen = False
            veh.show(seen); veh.pose(bf, at)
        tc = t - self.stop[0] + 2.4
        base = B0 + (P if cy > B0 + 40 else 0.)
        self.cross.show(0. < tc < 11.5)
        self.cross.pose(bf, lambda q: (-50. + 9. * (tc + q / plan.FPS), base + 18.4, .0, -math.pi / 2, 0., 9. * (tc + q / plan.FPS)))
        # train: 19 m/s across the bridge as the car comes up to it
        tt = wrap(t - .6, T)
        d = math.ceil((cy - BEHIND - 45.) / P) * P
        for q in (-1, 0, 1):
            self.train.location = (22. + 19. * (tt + q / plan.FPS), rail.TRACKS[0] + d, rail.RT)
            self.train.keyframe_insert("location", frame=bf + q)
        straight(self.train)
        x = 22. + 19. * tt
        for o in self.train.children_recursive:
            o.hide_render = not -62. < x < 150.
        # people
        near = 0
        for n, q in self.actors.items():
            tl = wrap(t - q["t0"], q["wrap"])
            o = q["o"]
            y = float(props.where(q["act"], tl)[1]) + q["dy"]
            d = math.ceil((cy - 8. - y) / P) * P
            on = y + d - cy < AHEAD_PEOPLE and not (dep and d > 0)
            o.hide_render = not on
            if on:
                near += 1
                o.location.y = q["dy"] + d
                props.pose(o, tl)
        sc.frame_set(bf); bpy.context.view_layer.update()
        self.shelter.sync()
        self.fx.speed = float(self.c["v"][self.c0 + 2 * f])
        self.fx.air = weather_fx.fxs.smooth(62., 92., cy) if dep else 1 - weather_fx.fxs.smooth(172., 202., cy) if arr else 0.
        self.fx.update(lf + 1)
        w, _ = self.cw.at(f)                               # steady heavy rain: more water runs than in the shared table
        self.cw.set(f, state=w.with_(beads=min(1., w.beads * 1.15), flow=min(1., w.flow * 1.4)))
        trim()
        return dict(cam_y=round(cy, 3), car_y=round(car_y, 3), shown=shown, people=near, signal_a=a, signal_b=b)
