"""Dubai: a divided city highway at the end of a hazy winter day, heading south-west. See Tools/SCENE_API.md and layout.py.

Nothing here runs on import. The lap is built once and copied ahead; the tallest tower and the far skyline ride with the car
(they are 2.6 km and more away), tower lights come on floor by floor as each block draws nearer, traffic and train are functions of the frame.
"""
import gc, math, os, sys

SCENE = {"api": 1, "weather": ["clear"], "light": ["dusk"],
         "movers_note": "traffic, one metro train and the far skyline, which keeps its distance from the car"}

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
AHEAD, BEHIND = 1150., 60.
# same-direction traffic: lane offset, slow swing (m, phase) shared by the lane, then (gap to the car, kind) at rest
LANES = [(-7.30, 46., .2, [(-52, "sedan"), (26, "suv"), (78, "sedan"), (131, "suv"), (204, "taxi_cream"), (262, "suv"), (355, "sedan"), (470, "suv"), (590, "van")]),
         (-3.65, 30., 1.3, [(-34, "suv"), (33, "taxi_cream"), (92, "suv"), (150, "sedan"), (228, "suv"), (322, "sedan"), (430, "suv"), (560, "sedan")]),
         (0., 20., 2.6, [(-45, "sedan"), (24, "sedan"), (70, "suv"), (142, "van"), (215, "sedan"), (300, "suv"), (395, "taxi_cream"), (530, "suv")]),
         (3.65, 5., .6, [(-30, "suv"), (54, "suv"), (112, "taxi_cream"), (178, "suv"), (268, "sedan"), (372, "suv"), (500, "sedan")]),
         (7.30, 38., 4.0, [(-58, "van"), (17, "sedan"), (64, "coach"), (128, "suv"), (196, "box_truck"), (290, "sedan"), (410, "coach"), (545, "suv")])]
OPP_KINDS = ("suv", "sedan", "suv", "taxi_cream", "sedan", "van", "suv", "coach", "sedan", "suv", "box_truck")


def _path():
    for p in (HERE, ROOT + "/World", ROOT + "/Motion", ROOT + "/Vehicle", ROOT + "/Effects"):
        if p not in sys.path:
            sys.path.insert(0, p)


def prepare(track_dir):
    _path(); import layout
    layout.tracks(track_dir)


def _car(quality):
    """P992_CAR_CACHE may name a .blend with the finished car (previews only); otherwise it is built here."""
    import bpy, common
    c = os.environ.get("P992_CAR_CACHE")
    if c and os.path.exists(c):
        with bpy.data.libraries.load(c) as (src, dst):
            dst.collections = ["P992"]
        bpy.context.scene.collection.children.link(dst.collections[0]); return
    common.build_car(quality, strict=True)


def _copies(objs, col, ks, step):
    import bpy
    for k in ks:
        for o in objs:
            if o.parent:
                continue
            n = o.copy(); n.location = o.location + _v(step * k); col.objects.link(n)
            if "org" in o:
                n["org"] = [float(a + b * k) for a, b in zip(o["org"], step)]


def _v(a):
    from mathutils import Vector
    return Vector([float(x) for x in a])


def _late_lights():
    """Give the tower facade shader a per-building time offset, so blocks light up as they come nearer."""
    import bpy
    for m in bpy.data.materials:
        if not m.name.startswith("BLD_") or not m.node_tree:
            continue
        t = m.node_tree
        for n in list(t.nodes):
            if n.type == "GROUP" and n.node_tree and n.node_tree.name.endswith("Env") and n.outputs["hour"].links:
                a, s = t.nodes.new("ShaderNodeAttribute"), t.nodes.new("ShaderNodeMath"); a.attribute_type, a.attribute_name, s.operation = "OBJECT", "hour_add", "ADD"
                to = [l.to_socket for l in n.outputs["hour"].links]; t.links.new(n.outputs["hour"], s.inputs[0]); t.links.new(a.outputs["Fac"], s.inputs[1])
                for q in to:
                    t.links.new(s.outputs[0], q)


def build(clip, track_dir, quality):
    _path()
    import bpy, numpy as np
    import apply, layout as L, place, mats, road, road_build, traffic, sky_blender, buildings as B
    bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene
    col = {}
    for n in ("Road", "Set", "City", "Plants", "Traffic", "Far"):
        col[n] = bpy.data.collections.new("DXB_" + n); sc.collection.children.link(col[n])
    M = mats.build()
    # roads
    S = {w: road.Surface(road.Segment(L.segment(w))) for w in ("ego", "opp")}
    q0 = L.START - 80; ends = (q0, L.START + L.LAP + AHEAD + 200)
    for w, s in S.items():
        road_build.build_road(s, quality=quality, s_range=ends, collection=col["Road"], state="dry")
    # fixed set
    P = place; objs = P.ground(col["Set"], M) + P.ribbon(col["Set"], M, S["ego"]) + P.viaduct(col["Set"], M) + P.station(col["Set"], M) + P.furniture(col["Set"], M)
    objs += P.flyover(col["Set"], M, "Flyover", [(345, 210, .1), (345, 150, 1.6), (345, 90, 5.2), (345, 50, 7.4), (345, 0, 8.3), (345, -50, 8.1), (345, -90, 6.2), (345, -150, 2.), (345, -210, .1)], 12.,
                      piers=[(345, u) for u in (62, 34, 15.4, -11.5, -38.5, -66)])
    objs += P.flyover(col["Set"], M, "Ramp", [(-90, 30.6, .1), (-20, 30.6, 2.4), (90, 30.6, 9.), (190, 30.6, 15.4), (262, 27., 19.6), (318, 8., 21.6), (362, -26, 21.8), (396, -72, 20.), (416, -130, 16.), (424, -200, 11.), (424, -270, 6.)], 8.6, 1.7,
                      piers=[(20, 30.6), (58, 30.6), (96, 30.6), (134, 30.6), (172, 30.6), (210, 30.6), (248, 28.2), (283, 22.), (326, 3.2), (358, -20.), (402, -84), (418, -140)])
    objs += P.gantry(col["Set"], M, 190., [(-4.6, 7.2, "Abu Dhabi", "E 11", "up", "SignBlue"), (6.2, 6.4, "Al Ain", "1 km", "right", "SignGreen")])
    objs += P.gantry(col["Set"], M, 1085., [(-3.0, 8.0, "Abu Dhabi", "E 11", "up", "SignBlue")])
    ks = (-1, 1, 2)
    _copies(objs, col["Set"], ks, L.STEP)
    bl, kit = P.towers(col["City"]); _copies(bl, col["City"], ks, L.STEP)
    pl, veg = P.plants(col["Plants"]); _copies(pl, col["Plants"], (1, 2), L.STEP)
    far, fkit = P.far_city(col["Far"])
    # car, motion, light
    _car(quality); mats.car_dust()
    info = apply.apply(track_dir, clip, frame0=1, running=1); cam = info["camera"]
    sky = sky_blender.ready("dubai", L.WHEN, L.WEATHER, sc, seed=3, north_deg=L.NORTH, camera=cam, width=4096)
    h = int(L.WHEN[11:13]) + int(L.WHEN[14:]) / 60
    B.set_env(hour=h, grime=.55, gain=.8); _late_lights()
    sc.view_settings.view_transform, sc.view_settings.look = "AgX", "AgX - Medium High Contrast"; sc.view_settings.exposure = .35
    cam.data.dof.use_dof = False
    c = sc.cycles; c.max_bounces, c.diffuse_bounces, c.glossy_bounces, c.transmission_bounces, c.transparent_max_bounces = 8, 3, 4, 6, 16
    c.sample_clamp_indirect, c.caustics_reflective, c.caustics_refractive = 6., False, False
    s = Scene(clip, track_dir, S, far, col, M, quality, traffic, L, cam)
    sky_blender.apply_haze([m for m in bpy.data.materials if m.node_tree and not m.name.startswith("P992_")])
    s.sky, s.kits = sky, (kit, fkit); gc.collect()
    return s


class Scene:
    def __init__(self, clip, track_dir, S, far, col, M, quality, traffic, L, cam):
        import bpy, numpy as np, random, place
        self.bpy, self.np, self.clip, self.S, self.far, self.L, self.cam = bpy, np, clip, S, far, L, cam
        self.shift = {"loop": 0, "departure": 0, "arrival": 360}[clip]      # loop frame shown by clip frame 0
        lp = np.load(os.path.join(track_dir, "loop.npz")); self.lf, self.ls = lp["frame"], lp["s"]
        me = np.load(os.path.join(track_dir, clip + ".npz")); self.mf, self.my, self.mx = me["frame"], me["y"], me["x"]
        lib = traffic.Library(collection=col["Traffic"], region="dubai", quality=quality, gain=.55); self.cars = []; rng = random.Random(9)
        for li, (u, amp, ph, row) in enumerate(LANES):
            for i, (gap, kind) in enumerate(row):
                near = abs(gap) - amp if abs(gap) > amp else 0
                v = lib.spawn(kind, f"S{li}{i}", seed=li * 20 + i + 3, lod=max(traffic.lod_for(max(4., near)), quality == "draft"))
                self.cars.append((v, "same", u, gap, amp, ph, rng.uniform(1.5, 4.), rng.uniform(0, 6.28), rng.uniform(-.25, .25)))
        n = 0
        for li in range(5):
            u = L.OPP + (li - 2) * L.LANE; q = rng.uniform(0, 40)
            while q < L.LAP - 24:
                k = OPP_KINDS[(n * 7 + li) % len(OPP_KINDS)] if li < 4 else rng.choice(("suv", "sedan", "suv"))
                v = lib.spawn(k, f"O{n:02d}", seed=200 + n, lod=1); self.cars.append((v, "opp", u, q, 0, 0, rng.uniform(1., 3.), rng.uniform(0, 6.28), rng.uniform(-.25, .25))); n += 1
                q += rng.uniform(62, 128)
        for v, *_ in self.cars:
            v.set_lamps(drl=1., head=1., tail=1., sign=1., interior=.4)
        self.train = place.train(col["Traffic"], M)
        self.blocks = [o for o in col["City"].objects if o.name.startswith("BLD_")]
        self.blocks = [(o, tuple(o["org"])[:2]) for o in self.blocks if "org" in o]
        self.phase = M["Ribbon"].node_tree.nodes["phase"].outputs[0]
        self.objs = []

    # -- where things are at loop time f (frames, any real number) -------------------------------------
    def ego_q(self, f):
        k = math.floor(f / self.L.FRAMES)
        return self.L.START + float(self.np.interp(f - k * self.L.FRAMES, self.lf, self.ls)) + k * self.L.LAP

    def _where(self, c, f):
        v, way, u, gap, amp, ph, wob, wp, du = c; w = 2 * math.pi * f / self.L.FRAMES; L = self.L
        if way == "same":
            q = self.ego_q(f) + gap + amp * (math.sin(w + ph)) + wob * math.sin(2 * w + wp); s, sg, roll = self.S["ego"], 0., q
        else:                                                       # one lap per loop, the other way
            q = gap - L.LAP * f / L.FRAMES + wob * math.sin(w + wp); s, sg, roll = self.S["opp"], math.pi, -q
        return q, u + du + .12 * math.sin(3 * w + wp), s, sg, roll

    def _pose(self, q, u, sg):
        L, np = self.L, self.np
        p = L.at(q, u); g = (float(L.z_at(q + 1.3)) - float(L.z_at(q - 1.3))) / 2.6; local = u if sg == 0 else u - L.OPP
        p[2] += -.02 * abs(local) + self.crown0[sg]
        return p, float(L.yaw(q)) + sg, math.atan(g) * (1 if sg == 0 else -1)

    @property
    def crown0(self):
        if not hasattr(self, "_c0"):
            self._c0 = {}
            for sg, w in ((0., "ego"), (math.pi, "opp")):
                s = self.S[w]; self._c0[sg] = float(s.point(100., 3.65)[2]) + .02 * 3.65 - float(self.L.z_at(100.))
        return self._c0

    def frame(self, f):
        bpy, np, L = self.bpy, self.np, self.L; sc = bpy.context.scene; bf, t = f + 1, f + self.shift; eq = self.ego_q(t)
        for c in self.cars:
            v = c[0]; q0 = self._where(c, t)[0]; base = 0.
            if c[1] == "opp":                                       # the copy inside the window around the car
                base = math.ceil((eq - BEHIND - q0) / L.LAP) * L.LAP
            on = -BEHIND - 40 < q0 + base - eq < AHEAD - 15; v.show(on)
            for o in (v.root, *v.wheels):
                o.animation_data_clear()
            if not on:
                continue
            for d in (-1, 0, 1):
                q, u, s, sg, roll = self._where(c, t + d); p, h, pt = self._pose(q + base, u, sg)
                v.drive(bf + d, p, h, distance=roll % 1e5, pitch=pt)
            v.set_lamps(brake=1. if c[1] == "same" and (self._where(c, t + 8)[0] - 2 * q0 + self._where(c, t - 8)[0]) * (30 / 8) ** 2 < -.75 else 0.)
        self.train.animation_data_clear()
        k = (t % L.FRAMES) / L.FRAMES; rel = lambda x: 1650. - 2250. * x      # meets the car once per loop, starts and ends out of sight
        on = 0. < k < 1. and rel(k) < 1500
        for o in self.train.children:
            o.hide_render = not on
        for d in (-1, 0, 1):
            q = self.ego_q(t + d) + rel(k + d / L.FRAMES); import place
            p = L.at(q, L.RAIL_U + 2.1, 0.); p[2] = float(place.rail_z(q)); self.train.location = p; self.train.rotation_euler = (0, 0, float(L.yaw(q)))
            self.train.keyframe_insert("location", frame=bf + d); self.train.keyframe_insert("rotation_euler", frame=bf + d)
        self.far.animation_data_clear()
        for d in (-1, 0, 1):
            self.far.location = (float(np.interp(f + d, self.mf, self.mx)), float(np.interp(f + d, self.mf, self.my)), 0.); self.far.keyframe_insert("location", frame=bf + d)
        for o in (self.train, self.far):
            for cu in o.animation_data.action.layers[0].strips[0].channelbags[0].fcurves:
                for kp in cu.keyframe_points:
                    kp.interpolation = "LINEAR"
        ex, ey = (float(np.interp(f, self.mf, a)) for a in (self.mx, self.my))
        for o, (x, y) in self.blocks:                               # dark at a kilometre, evening by the time we pass
            r = min(max(1 - (y - ey) / 950., 0.), 1.2); o["hour_add"] = -1.4 + 2.5 * r; o.update_tag()
        self.phase.default_value = (t % L.FRAMES) / L.FRAMES
        sc.frame_set(bf)

    def movers(self):
        return [c[0].root for c in self.cars] + [self.train, self.far]
