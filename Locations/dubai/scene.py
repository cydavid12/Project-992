"""Dubai: a divided city highway at the end of a hazy winter day, heading south-west. See Tools/SCENE_API.md and layout.py.

Nothing here runs on import. The lap is built once and copied ahead; the tallest tower and the far skyline ride with the car
(they are 2.6 km and more away), tower lights come on floor by floor as each block draws nearer, traffic and train are functions of the frame.
"""
import contextlib, gc, math, os, sys

SCENE = {"api": 1, "weather": ["clear"], "light": ["golden"], "events": "render_events.json",
         "movers_note": "traffic, one metro train and the far skyline, which keeps its distance from the car"}

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
AHEAD, BEHIND = 1150., 60.
EV_OUT, EV_IN, LAMPS = 1.05, 1.5, .75        # exposure in the open and under a roof; strength of the tunnel lamps at that exposure
# same-direction traffic. Lane offset, swing (m), then (gap to the car at frame 0, kind). A lane moves as one: gap + swing * (1 - cos).
# At frame 0 the next 180 m are empty, because the departure clip drives that stretch into a single-lane bore.
LANES = [(-7.30, 66., [(-128, "suv"), (-84, "sedan"), (-26, "suv"), (205, "sedan"), (262, "suv"), (330, "taxi_cream"), (420, "suv"), (540, "sedan"), (660, "suv")]),
         (-3.65, 48., [(-112, "sedan"), (-58, "taxi_cream"), (190, "suv"), (246, "sedan"), (318, "suv"), (402, "suv"), (505, "sedan"), (620, "suv")]),
         (0., 58., [(-152, "suv"), (-58, "sedan"), (187, "sedan"), (232, "suv"), (300, "van"), (372, "sedan"), (455, "suv"), (560, "taxi_cream"), (690, "suv")]),
         (3.65, -73., [(-30, "suv"), (186, "suv"), (243, "taxi_cream"), (310, "suv"), (392, "sedan"), (480, "suv"), (610, "sedan")]),
         (7.30, -80., [(-46, "van"), (184, "sedan"), (226, "coach"), (292, "suv"), (352, "box_truck"), (440, "sedan"), (555, "coach"), (680, "suv")])]
PALE = {"van": (.62, .62, .60), "box_truck": (.60, .59, .55), "coach": (.55, .56, .57)}
OPP_KINDS = ("suv", "sedan", "suv", "taxi_cream", "sedan", "van", "suv", "coach", "sedan", "suv", "box_truck")


def _path():
    for p in (HERE, ROOT + "/World", ROOT + "/Motion", ROOT + "/Vehicle", ROOT + "/Effects"):
        if p not in sys.path:
            sys.path.insert(0, p)


def prepare(track_dir):
    _path(); import layout
    layout.tracks(track_dir)
    import json
    with open(os.path.join(track_dir, "spec.json"), "w") as f:
        json.dump(layout.spec(), f)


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


@contextlib.contextmanager
def _dash_origin(rm, at):
    keep = rm.stripe
    rm.stripe = lambda surf, g, m, u_of, width, mat, runs, dash=0, gap=0, origin=0., holes=(): keep(surf, g, m, u_of, width, mat, runs, dash, gap, origin + at, holes)
    try:
        yield
    finally:
        rm.stripe = keep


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


def _chase_only():
    """The chase camera never sees the front, the wheel faces or most of the cabin: leave them out of the render (about half of the car's faces).
    Large hidden panels stay as coarse copies, because they still hold back light and cast the shadow. List: chase_hidden.json (ray test, 30 loop poses)."""
    import bpy, json
    for n in json.load(open(os.path.join(HERE, "chase_hidden.json"))):
        o = bpy.data.objects.get(n)
        if o is None or o.type != "MESH":
            continue
        if any(k in n for k in ("Wheels_Tyre", "Body_Door_", "Bumper_Front", "Seat_Shell", "Closing_Front")):
            m = o.modifiers.new("chase", "DECIMATE"); m.ratio = .12
        else:
            o.hide_render = True


def _calm_near_haze():
    """The haze takes its colour from the sky behind a surface. Beside the low sun that is so bright that 150 m of air painted dark glass solid orange.
    Close by it now takes a third of it, greyer; from 900 m on, where the golden skyline is, nothing changes."""
    import bpy
    t = bpy.data.node_groups["P992_Sky_Haze"]; em = next(n for n in t.nodes if n.type == "EMISSION"); src = em.inputs[0].links[0].from_socket; new = t.nodes.new
    cam = new("ShaderNodeCameraData"); k = new("ShaderNodeMapRange"); k.interpolation_type = "SMOOTHSTEP"; t.links.new(cam.outputs["View Distance"], k.inputs[0])
    for i, v in zip(k.inputs[1:5], (120., 900., 0., 1.)):
        i.default_value = v
    h = new("ShaderNodeHueSaturation"); h.inputs["Saturation"].default_value, h.inputs["Value"].default_value = .45, .34; t.links.new(src, h.inputs["Color"])
    m = new("ShaderNodeMix"); m.data_type = "RGBA"; t.links.new(k.outputs[0], m.inputs[0]); t.links.new(h.outputs[0], m.inputs[6]); t.links.new(src, m.inputs[7]); t.links.new(m.outputs[2], em.inputs[0])


@contextlib.contextmanager
def _phase_of(rb, loop, start):
    """Anchor the asphalt and wear textures of a joining segment to the lap's own, so that stone, cracks and paint continue across the join."""
    keep = rb._phase; R = keep(loop)[0]
    rb._phase = lambda surf: (R, -start) if surf.seg.id.startswith("dxb_") and not surf.seg.id.endswith("beyond") else keep(surf)
    try:
        yield
    finally:
        rb._phase = keep


def _drive(track_dir, clip, name):
    import car_weather_drive as D, numpy as np
    if name == clip:
        return D.Drive.from_track(track_dir, clip)
    z = np.load(os.path.join(track_dir, name + ".npz")); k = np.arange(int(z["frame"].max())); g = lambda q: np.interp(k, z["frame"], z[q]); yaw = np.interp(np.arange(-1, len(k) + 1), z["frame"], np.unwrap(z["yaw"]))
    return D.Drive(g("v"), a=g("a"), bend=(yaw[2:] - yaw[:-2]) * 15 / np.maximum(g("v"), 1), brake=(g("brake") > .5).astype(float), rpm=g("rpm"), loop_frames=len(k))


def build(clip, track_dir, quality, events=()):
    _path()
    import bpy, numpy as np
    name, clip = clip, clip if clip in ("departure", "arrival") else "loop"     # a branch event drives through the loop's own world
    import tunnel_build, tunnel_mouth, car_weather, car_weather_drive
    import apply, layout as L, place, mats, road, road_build, traffic, sky_blender, buildings as B
    bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene
    col = {}
    for n in ("Road", "Set", "City", "Plants", "Traffic", "Far"):
        col[n] = bpy.data.collections.new("DXB_" + n); sc.collection.children.link(col[n])
    M = mats.build()
    # roads
    road_build.TONES["AsphaltWorn"] = (.062, .28, .62, .0095)            # Gulf mix: denser binder, polished by heavy traffic
    S = {w: road.Surface(road.Segment(L.segment(w))) for w in ("ego", "opp")}
    q0 = L.START - 80; ends = (q0, L.START + L.LAP + 2000.)
    for w, s in S.items():
        tunnel_build.build_link(s, quality=quality, s_range=ends, collection=col["Road"], state="dry", light_scale=LAMPS)
    if clip != "loop":                                              # swap the lap's own stretch for the joining bore
        grid = np.arange(0, 3 * L.LAP, 5.); gy = L.at(grid, 0.)[:, 1]; bpy.context.view_layer.update()
        for o in list(col["Road"].objects):
            q = float(np.interp(o.matrix_world.translation.y, gy, grid))
            if (clip == "departure" and "dxb_ego" in o.name and 400 < q < 601) or (clip == "arrival" and q < 800):
                bpy.data.objects.remove(o)
        extra = [L.link(track_dir, clip)]
        if clip == "arrival":
            with L.variant("arrival"):
                o = L.segment("opp"); qs = np.linspace(560, 800, 14)
                extra.append(dict(o, id="dxb_opp_in", loop=False, patches=[], control_points=L.at(qs, L.OPP).round(5).tolist(), tunnels=[dict(o["tunnels"][0], id="opp_in", s0=0., s1=L.BORE - 560.)]))
        for g in extra:
            g = road.Surface(road.Segment(g)); start = {"dxb_departure": 400., "dxb_arrival": 800. - g.length, "dxb_opp_in": 560.}.get(g.seg.id, 0.)
            e = 0. if clip == "departure" else g.length; p = g.point(e, 0.); s0 = float(S["opp" if "opp" in g.seg.id else "ego"].project(p[0], p[1])[0]) - e
            with _dash_origin(road_build.rm, -start % 12.), _phase_of(road_build, S["ego"], s0):         # lane dashes keep the lap's own rhythm across the join
                tunnel_build.build_link(g, quality=quality, collection=col["Road"], state="dry", light_scale=LAMPS, continuation=g.seg.id != "dxb_opp_in")
            if "opp" not in g.seg.id:
                S["link"] = g
    mats.polish(["W992_AsphaltWorn", "W992_PatchAsphalt"], .38)
    # fixed set
    P = place
    strip = lambda: P.ground(col["Set"], M) + P.viaduct(col["Set"], M) + P.furniture(col["Set"], M) + P.street(col["Set"], M) + P.towers(col["City"])[0] + P.plants(col["Plants"])[0]
    objs = P.station(col["Set"], M)
    objs += P.flyover(col["Set"], M, "Flyover", [(345, 210, .1), (345, 150, 1.6), (345, 90, 5.2), (345, 50, 7.4), (345, 0, 8.3), (345, -50, 8.1), (345, -90, 6.2), (345, -150, 2.), (345, -210, .1)], 12.,
                      piers=[(345, u) for u in (62, 34, 15.4, -11.5, -38.5, -66)])
    objs += P.flyover(col["Set"], M, "Ramp", [(-90, 30.6, .1), (-20, 30.6, 2.4), (90, 30.6, 9.), (180, 30.6, 15.2), (236, 21., 19.), (290, -4., 21.4), (322, -29., 21.9), (352, -66, 21.), (376, -112, 18.), (390, -170, 14.), (394, -230, 10.), (394, -290, 6.)], 8.6, 1.7,
                      piers=[(20, 30.6), (58, 30.6), (96, 30.6), (134, 30.6), (172, 30.6), (211, 27.8), (250, 15.8), (301, -11.5), (331, -38.2), (366, -90), (388, -150), (394, -210)])
    objs += P.gantry(col["Set"], M, 190., [(-4.6, 7.2, "Abu Dhabi", "E 11", "up", "SignBlue"), (6.2, 6.4, "Al Ain", "1 km", "right", "SignGreen")])
    objs += P.gantry(col["Set"], M, 1085., [(-3.0, 8.0, "Abu Dhabi", "E 11", "up", "SignBlue")])
    objs += P.portal(col["Set"], M, L.MOUTH, -1) + P.portal(col["Set"], M, L.EXIT, 1)
    lap = strip(); rib = P.ribbon(col["Set"], M, S["ego"]) + P.wear(col["Set"], M, S["ego"])
    for o in objs + lap + rib:
        _copies([o], o.users_collection[0], (1, 2) if clip == "arrival" else (-1, 1, 2, 3), L.STEP)
    if clip == "arrival":                                           # lap 0 in two parts: straight out of the bore, then the usual road from frame 720 on
        for o in lap + rib:
            bpy.data.objects.remove(o)
        P.PART[:] = [L.JOIN720, L.LAP]; strip(); P.ribbon(col["Set"], M, S["ego"]); P.wear(col["Set"], M, S["ego"])
        P.PART[:] = [560., L.JOIN720]
        with L.variant("arrival"):
            strip(); P.portal(col["Set"], M, L.BORE, 1)
        P.PART[:] = [0., L.LAP]
    far, fkit = P.far_city(col["Far"]); shops = P.shops(col["Set"], M, {"loop": (1, 2), "departure": (1,), "arrival": (1,)}[clip])
    # car, motion, light
    _car(quality)
    info = apply.apply(track_dir, name, frame0=1, running=1); cam = info["camera"]
    lp = np.load(os.path.join(track_dir, clip + ".npz")); qy = np.interp(np.arange(360), lp["frame"], lp["y"])
    gate = int(np.argmin(abs(qy - (L.at(L.MOUTH)[1] if clip == "departure" else L.at(L.JOIN720)[1] + L.BORE - L.JOIN720)))) if clip != "loop" else 180
    dust = car_weather.CarWeather(bpy.data.objects["P992_Body"], _drive(track_dir, clip, name), "dubai", quality=quality, mouth=gate,
                                  layers=("film", "wing", "lamps", "discs"))        # no "spray": its grit draws dark blotches on a lit tunnel floor and nearly doubles the render time; _chase_only()
    import sky as skies
    st = skies.sky_state("dubai", L.WHEN, L.WEATHER, seed=3, north_deg=L.NORTH); st["fog"]["density_per_m"] *= .5      # high haze: thin at street level, thick towards the skyline
    sky = sky_blender.apply(sc, st, camera=cam, width=4096)
    h = int(L.WHEN[11:13]) + int(L.WHEN[14:]) / 60
    B.set_env(hour=min(h, 16.93), grime=.8, gain=.3, pixel=36 / cam.data.lens / 2560); _late_lights(); shops.set_env(gain=.4)
    sc.view_settings.view_transform, sc.view_settings.look = "AgX", "AgX - Medium High Contrast"; sc.view_settings.exposure = .8
    d = cam.data.dof; d.use_dof, d.focus_distance, d.aperture_fstop = True, 6.2, 5.6
    c = sc.cycles; c.max_bounces, c.diffuse_bounces, c.glossy_bounces, c.transmission_bounces, c.transparent_max_bounces = 8, 3, 4, 6, 24
    c.volume_bounces = 2; c.sample_clamp_indirect, c.caustics_reflective, c.caustics_refractive = 6., False, False
    _calm_near_haze()
    s = Scene(name, track_dir, S, far, col, M, quality, traffic, L, cam)
    sky_blender.apply_haze([m for m in bpy.data.materials if m.node_tree and not m.name.startswith(("P992_", "W992_Lining", "W992_Lamp"))])
    s.sky, s.kits, s.dust, s.extra, s.shops = sky, (fkit,), dust, [], shops
    if events:
        import dubai_events as ev; s.extra = ev.add(s, tuple(events), quality)
    bpy.data.orphans_purge(do_recursive=True); gc.collect()       # meshes of the stretches that a joining clip replaced
    if clip == name:
        import ambient_places
        ambient_places.dress(s, "dubai", clip, track_dir, off=("skids", "seams", "covers", "oil"))      # place.wear() already lays these
    return s


class Scene:
    def __init__(self, clip, track_dir, S, far, col, M, quality, traffic, L, cam):
        import bpy, numpy as np, random, place
        name, clip = clip, clip if clip in ("departure", "arrival") else "loop"
        self.bpy, self.np, self.clip, self.S, self.far, self.L, self.cam = bpy, np, clip, S, far, L, cam
        self.shift = {"loop": 0, "departure": 0, "arrival": 360}[clip]      # loop frame shown by clip frame 0
        if name != clip:
            import dubai_events; self.shift = dubai_events.table()[name]["exitFrame"]
        lp = np.load(os.path.join(track_dir, "loop.npz")); self.lf, self.lq = lp["frame"], L.station_of(lp["y"])
        me = np.load(os.path.join(track_dir, name + ".npz")); self.mf, self.my, self.mx = me["frame"], me["y"], me["x"]
        lib = traffic.Library(collection=col["Traffic"], region="dubai", quality=quality, gain=.55); self.cars = []; rng = random.Random(9)
        for li, (u, amp, row) in enumerate(LANES):
            for i, (gap, kind) in enumerate(row):
                far = gap + 2 * amp; near = 0 if gap * far < 0 else min(abs(gap), abs(far))
                v = lib.spawn(kind, f"S{li}{i}", seed=li * 20 + i + 3, paint=PALE.get(kind), lod=max(traffic.lod_for(max(4., near)), quality == "draft"))
                self.cars.append((v, "same", u, gap, amp, 0, rng.uniform(.8, 2.2), rng.uniform(0, 6.28), rng.uniform(-.25, .25)))
        n = 0
        for li in range(5):
            u = L.OPP + (li - 2) * L.LANE; q = rng.uniform(0, 40)
            while q < L.LAP - 24:
                k = OPP_KINDS[(n * 7 + li) % len(OPP_KINDS)] if li < 4 else rng.choice(("suv", "sedan", "suv"))
                v = lib.spawn(k, f"O{n:02d}", seed=200 + n, lod=1, paint=PALE.get(k)); self.cars.append((v, "opp", u, q, 0, 0, rng.uniform(1., 3.), rng.uniform(0, 6.28), rng.uniform(-.25, .25))); n += 1
                q += rng.uniform(62, 128)
        for v, *_ in self.cars:
            v.set_lamps(drl=1., head=1., tail=1., sign=1., interior=.4)
        first = L.JOIN720 if clip == "arrival" else 0.
        self.parked = place.parked(lib, lambda q: [n for n in (0, 1) if not (n == 0 and q < max(first, L.START - 20))])
        self.crowd = place.crowd(col["Traffic"], clip) if clip != "departure" else None
        self.train = place.train(col["Traffic"], M)
        self.blocks = [o for o in col["City"].objects if o.name.startswith("BLD_")]
        self.blocks = [(o, tuple(o["org"])[:2]) for o in self.blocks if "org" in o]
        self.phase = M["Ribbon"].node_tree.nodes["phase"].outputs[0]
        self.objs = []

    def cam_s(self, f, eq):
        """Station of the camera, 6 m behind the car, on the road segment that holds this clip's tunnel."""
        if self.clip == "loop":
            return (eq - 6.) % self.L.LAP
        x, y = (float(self.np.interp(f, self.mf, a)) for a in (self.mx, self.my))
        return float(self.S["link"].project(x, y - 6.)[0]) if self.clip == "arrival" or y > 106. else -40.

    # -- where things are at loop time f (frames, any real number) -------------------------------------
    def ego_q(self, f):
        k = math.floor(f / self.L.FRAMES)
        return float(self.np.interp(f - k * self.L.FRAMES, self.lf, self.lq)) + k * self.L.LAP

    def _where(self, c, f):
        v, way, u, gap, amp, ph, wob, wp, du = c; w = 2 * math.pi * f / self.L.FRAMES; L = self.L
        if way == "same":
            swing = 0. if self.clip == "departure" else amp * (1 - math.cos(w))
            q = self.ego_q(f) + gap + swing + wob * math.sin(2 * w + wp); s, sg = self.S["ego"], 0.
            if self.clip == "arrival":                              # whoever is ahead at the join has left the narrow part of the bore before us
                k = min(max((f - 360) / 358., 0.), 1.); g = gap + amp * (1 - math.cos(.8 * math.pi)) + wob * math.sin(1.6 * math.pi + wp)
                e = self.ego_q(f)
                if k < 1. and g > -12:
                    q = e + g + (q - e - g) * k * k + max(0., 122. - .5 * g) * (1 - k * k * (3 - 2 * k))
            roll = q
        else:                                                       # one lap per loop, the other way
            q = gap - L.LAP * f / L.FRAMES + wob * math.sin(w + wp); s, sg, roll = self.S["opp"], math.pi, -q
        return q, u + du + .12 * math.sin(3 * w + wp), s, sg, roll

    def _pose(self, q, u, sg):
        L, np = self.L, self.np
        local = u if sg == 0 else u - L.OPP
        with L.variant("arrival" if self.clip == "arrival" and q < L.JOIN720 else None):
            p = L.at(q, u); g = (float(L.z_at(q + 1.3)) - float(L.z_at(q - 1.3))) / 2.6; h = float(L.yaw(q)) + sg
        p[2] += -.02 * abs(local) + self.crown0[sg]
        return p, h, math.atan(g) * (1 if sg == 0 else -1)

    @property
    def crown0(self):
        if not hasattr(self, "_c0"):
            self._c0 = {}
            for sg, w in ((0., "ego"), (math.pi, "opp")):
                s = self.S[w]; self._c0[sg] = float(s.point(100., 3.65)[2]) + .02 * 3.65 - float(self.L.z_at(100.))
        return self._c0

    def frame(self, f):
        bpy, np, L = self.bpy, self.np, self.L; sc = bpy.context.scene
        bpy.data.batch_remove([x for x in bpy.data.actions if not x.users])     # keys of the last frame: 500 records a frame would add up to gigabytes
        bf, t = f + 1, f + self.shift; eq = self.ego_q(t)
        for c in self.cars:
            v = c[0]; q0 = self._where(c, t)[0]; base = 0.
            if c[1] == "opp":                                       # the copy inside the window around the car
                base = math.ceil((eq - BEHIND - q0) / L.LAP) * L.LAP
            on = -BEHIND - 40 < q0 + base - eq < AHEAD - 15
            if c[1] == "same" and self.clip != "loop":              # never inside the narrowing part of a joining bore
                on = on and (q0 < eq or f < 100 or q0 > L.LAP) if self.clip == "departure" else on and q0 > 650.
                on = on and not (self.clip == "departure" and q0 < eq and eq > L.MOUTH - 40)
            v.show(on)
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
        for o, (x, y) in self.blocks:                               # a few more offices light up as each block draws near. Never past 17:00: the sun is still up, and the shader brightens every lamp there in one step
            r = min(max(1 - (y - ey) / 950., 0.), 1.2); o["hour_add"] = -.75 + .6 * r; o.update_tag()
        self.shops.pose(t % L.FRAMES + 1)
        if self.crowd:
            self.crowd.pose(t % L.FRAMES + 1)
        import tunnel_mouth as tm                               # the eye adapts through each mouth
        g = self.S.get("link", self.S["ego"]); w = float(tm.exposure(g, g.seg.tunnels[0], self.cam_s(f, eq), 0., 1.))
        sc.view_settings.exposure = EV_OUT + (EV_IN - EV_OUT) * w
        st = self.dust.at(f)[0]                                 # the table's dust hides the silver; it thickens to the table's value in the dark, where New York takes over
        k = L.smooth((f - 250) / 90) if self.clip == "departure" else 0.
        self.dust.set(f, state=st.with_(dust=st.dust * (.28 + .72 * float(k))))
        for e in self.extra:
            e.pose(f)
        self.phase.default_value = (t % L.FRAMES) / L.FRAMES
        sc.frame_set(bf)

    def movers(self):
        return [c[0].root for c in self.cars] + [self.train, self.far] + [o for e in self.extra for o in e.movers()]
