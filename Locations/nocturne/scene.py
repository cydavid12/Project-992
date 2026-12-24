"""Nocturne for the render pipeline (Tools/SCENE_API.md): riverside street, freight viaduct and harbour in steady night rain."""
import json, math, os, random, sys

SCENE = {"api": 1, "weather": ["rain"], "light": ["night"],
         "movers_note": "engine and wagons share one root; vans and cars are rigid; people only stand"}
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
EV, EV_IN = 1.3, .3


def _paths():
    for p in (HERE, ROOT + "/World", ROOT + "/Locations/tokyo", ROOT + "/Effects", ROOT + "/Vehicle", ROOT + "/Motion"):
        if p not in sys.path:
            sys.path.append(p)


def prepare(track_dir):
    _paths()
    import plan, track
    os.makedirs(track_dir, exist_ok=True)
    s = plan.spec(); clips, meta = track.build(s)
    with open(os.path.join(track_dir, "spec.json"), "w") as f:
        json.dump(s, f)
    track.export(clips, meta, track_dir)


CAR_LIB = None                                      # previews may point this at a saved car library; production builds the car


def build(clip, track_dir, quality):
    _paths()
    return Place(clip, track_dir, quality, CAR_LIB)


class Place:
    def __init__(self, clip, track_dir, quality, car=None):
        import bpy, numpy as np
        import plan, noc_mats, noc_place, kit, buildings, lighting, weather_fx, surface, car_wet, common, apply, traffic, people
        from mathutils import Vector
        self.bpy, self.np, self.plan, self.mats, self.clip, self.P = bpy, np, plan, noc_mats, clip, plan.LAP
        bpy.ops.wm.read_factory_settings(use_empty=True)
        sc = self.sc = bpy.context.scene; rnd = random.Random(1902)
        new = lambda n, up: (up.children.link(c := bpy.data.collections.new(n)), c)[1]
        self.lap = new("NOC_Lap", sc.collection); col = {n: new("NOC_" + n, self.lap) for n in ("road", "line", "street", "town")}
        self.front, self.inner = new("NOC_FrontWall", self.lap), new("NOC_Tunnels", sc.collection)
        self.live, self.rig = new("NOC_Live", sc.collection), new("NOC_Rig", sc.collection)
        lp = dict(np.load(os.path.join(track_dir, "loop.npz"))); self.d = d = dict(np.load(os.path.join(track_dir, clip + ".npz")))
        at = lambda q, f: int(np.nonzero(np.abs(q["frame"] - f) < 1e-6)[0][0])
        i0 = at(lp, 0); self.loopY = lp["y"][i0:i0 + 3601]; self.i0 = at(d, 0); self._br = lp["brake"][i0:i0 + 3601]
        for n, j in (("departure", 0), ("arrival", 1)):
            q = np.load(os.path.join(track_dir, n + ".npz")); noc_place.JOIN[j] = float(q["y"][at(q, 0 if j else 360)])
        # ---- the place
        noc_place.main_road(col["road"]); noc_place.slips(col["road"], self.inner, clip); noc_place.paving(col["road"])
        self.quay = noc_place.quay(col["street"]); noc_place.block(col["line"], self.front)
        bents, bay = noc_place.trestle(col["line"], plan.MOUTH_IN, 622.)
        k = noc_place.town(col["town"], rnd); self.arch = new("NOC_Arches", self.lap); k2 = buildings.Kit("arch", seed=7); arch = noc_place.arches(self.arch, k2); k2.build(self.arch); shops = noc_place.awnings(k, rnd); k.build(col["town"])
        posts = noc_place.post(col["street"]); noc_place.clutter(col["street"], rnd); noc_place.bridge(col["town"])
        buildings.set_env(hour=22.4, wet=.85, snow=0., grime=.75, gain=2.4)
        m = bpy.data.materials.get("BLD_lamp_dial")              # opal dial lit from behind, not a floodlight
        for q in (m.node_tree.nodes if m else ()):
            if q.type == "BSDF_PRINCIPLED" and q.inputs["Emission Strength"].links:
                t = m.node_tree; k_ = t.nodes.new("ShaderNodeMath"); k_.operation = "MULTIPLY"; k_.inputs[1].default_value = .16
                t.links.new(q.inputs["Emission Strength"].links[0].from_socket, k_.inputs[0]); t.links.new(k_.outputs[0], q.inputs["Emission Strength"])
            elif q.type in ("BSDF_PRINCIPLED", "EMISSION"):
                q.inputs["Emission Strength" if q.type != "EMISSION" else "Strength"].default_value *= .16
        for i, s in enumerate((-1, 1)):
            o = bpy.data.objects.new("NOC_LapCopy%d" % s, None); o.instance_type, o.instance_collection = "COLLECTION", self.lap; o.location.y = s * self.P; sc.collection.objects.link(o)
            if clip == "loop":                                   # the stub tunnels behind the portals repeat with the lap
                q = bpy.data.objects.new("NOC_TunnelCopy%d" % s, None); q.instance_type, q.instance_collection = "COLLECTION", self.inner; q.location.y = s * self.P; sc.collection.objects.link(q)
        # ---- car and camera
        body, ccol = self.load_car(common, quality, car)
        info = apply.apply(track_dir, clip, frame0=1, lamps=False)
        self.cam, self.ego, self.body = info["camera"], info["ego"], body
        self.cam.data.dof.use_dof = True; self.cam.data.dof.focus_distance, self.cam.data.dof.aperture_fstop = 6.6, 5.6; self.cam.data.clip_end = 760.
        shutter = sc.render.motion_blur_shutter
        sc.frame_set(1); bpy.context.view_layer.update()
        cars = [o for o in ccol.all_objects if o.type == "MESH"]
        # ---- life
        lib = traffic.Library(self.live, "nocturne", "final", gain=1.4); self.traffic = []
        v = self.P / 60.; final = quality == "final"
        for i, (kind, d_, y, lod) in enumerate((("sedan", -8.6, 96., 0), ("van", -12.0, 170., 0), ("taxi_white", -8.6, 262., 0), ("suv", -12.0, 372., 0), ("box_truck", -12.0, 486., 0), ("sedan", -8.6, 590., 0), ("taxi_white", -12.0, 655., 0), ("compact", -8.6, 748., 0))):
            q = lib.spawn(kind, "on%d" % i, seed=40 + i, lod=1 if final else 2, wet=1.); q.add_beams(60.); self.traffic.append((q, "on", d_, y - v * 0))
        for i, (kind, d_, tau, gap) in enumerate((("sedan", 0., 2.6, 14.), ("van", -3.4, 5.4, 10.), ("taxi_white", 0., 7.5, 20.))):
            self.traffic.append((lib.spawn(kind, "lead%d" % i, seed=70 + i, lod=1 if final else 2, wet=1.), "lead", d_, (tau, gap)))
        self.van = lib.spawn("van", "parked", seed=11, lod=0 if final else 2, wet=1., paint=(.30, .27, .20)); self.traffic.append((self.van, "parked", 0., plan.VAN))
        spots = []
        for x, y, sd in shops:
            for j in range(rnd.choice((0, 1, 1, 2, 2, 3))):
                spots.append((x - sd * rnd.uniform(1.35, 2.1), y - 1.3 + j * .95 + rnd.uniform(-.2, .2), noc_place.PH, sd * math.pi / 2 + rnd.uniform(-.6, .6) + (2.4 if j == 1 else 0)))
        spots = spots if final else spots[::7]
        poses = ("wait", "phone", "look", "umbrella", "wait", "chat")
        acts = [people.motion.idle_actor(people.variant(300 + 13 * i, season="autumn", umbrella=i % 3 == 0), p[:3], p[3], poses[i % 6], phase0=(i * .37) % 1) for i, p in enumerate(spots)]
        self.crowd = people.Crowd(acts, self.live, lod=1, wet=.8)
        walk = []
        if final:                                                # walkers and small groups keep to the pavements of the shopping street
            for j, x in enumerate((4.35, -16.25)):
                pts = [(x, y, noc_place.PH) for y in (283., 420., 556.)]
                walk += people.loop_walkers(pts, width=1.3, per_100m=2., seed=61 + j, season="autumn", umbrella=.6) + people.loop_groups(pts, n=1, seed=71 + j, season="autumn", umbrella=.5)
        self.walkers = people.Crowd(walk, self.live, lod=1, wet=.8) if walk else None
        self.train, self.trainL, tl = noc_place.train(self.live)
        # ---- light
        noc_mats.world(); self.lights(posts, bents, bay, arch, shops, tl, k)
        lighting.brake_glow(body); bpy.data.objects["P992_BrakeGlow"].light_linking.receiver_collection = col["road"]
        self.accents = []
        for i, (c, w, size, at_, aim) in enumerate((((1., .70, .42), 30., (.5, .5), (-2.6, -7., 7.6), (0., -.4, .8)), ((1., .70, .42), 26., (.5, .5), (3.4, -5., 6.6), (.3, -.2, .8)),
                                                   ((.55, .74, 1.), 34., (7., 3.), (0., -8.5, 4.6), (0., -.6, .8)), ((1., .62, .32), 16., (.5, 2.4), (5.4, -2., 1.8), (.9, .2, .7)), ((.7, .85, 1.), 12., (.5, 2.6), (-5.6, -1., 2.2), (-.9, .2, .7)),
                                                   ((.8, .9, 1.), 20., (.12, .7), (-1.55, -1.9, .30), (-.8, -.2, .12)), ((.8, .9, 1.), 20., (.12, .7), (1.55, -1.9, .30), (.8, -.2, .12)))):
            o = self.lamp(f"car{i}", "AREA", at_, c, w, size, aim=[b - a for a, b in zip(at_, aim)], parent=self.ego, shape="RECTANGLE"); o.visible_glossy = True
            o.light_linking.receiver_collection = self.car_only(cars); self.accents.append((o, i, w, at_))
        # ---- weather
        fxs = weather_fx.fxs; whole = d["v"][self.i0::2]
        n = plan.FRAMES if clip == "loop" else 361
        self.fx = Weather_(weather_fx)(fxs.FXState(air_temp=9., humidity=.95, wetness=.92, precip=10., fog=0., wind=(1.6, -.6), disabled=("exhaust", "fog"), seed=1902, track_start=1,
                           speed_track=tuple(float(q) for q in whole[:n]), shutter_frames=shutter, loop_frames=plan.FRAMES if clip == "loop" else 0, lap=self.P if clip == "loop" else 0.), quality)
        self.fx.film = self.film; a, b = plan.MOUTH_OUT, plan.MOUTH_IN
        weather_fx.SHELTER = ((-20.5, -11.5, a + 1, b + 130.), (-4.5, 4.5, noc_place.JOIN[1] - 60, b - 1)) if clip != "loop" else ((-20.5, -11.5, a + 1, 168.), (-4.5, 4.5, a + 1, b - 1))
        roofs = [o for o in list(self.lap.all_objects) + list(self.inner.objects) if o.type == "MESH" and o.name.startswith(("NOC_Deck", "NOC_Bent", "NOC_Block", "NOC_Portal", "NOC_Pavement", "NOC_Prom", "NOC_Median", "NOC_Gore", "NOC_Yard", "NOC_Plug", "W992_noc_Road", "W992_link", "W992_out", "W992_in"))]
        keep = surface.shelter_bvh; weather_fx.surface.shelter_bvh = lambda _: None
        bd = weather_fx.beads; bd.DMIN, bd.PER_M2, bd.CAP = .9, dict(bd.PER_M2, final=5000), dict(bd.CAP, final=80000)
        for m in bpy.data.materials:
            if m.name.startswith(("W992_Asphalt", "W992_Patch")): m["p992_wet"] = "asphalt"
            elif m.name.startswith("W992_Paint"): m["p992_wet"] = "paint_line"
            elif m.name.startswith(("W992_Gutter", "W992_Kerb", "W992_Path")): m["p992_wet"] = "concrete"
        import rain                                          # night rain is seen only against lamps: draw the lit streaks at full weight
        for n_, g_ in (("rain_near", 4.), ("rain_mid", 8.), ("rain_far", 7.)): rain.LAYERS[n_] = dict(rain.LAYERS[n_], gain=g_)
        self.fx.setup(cars, [], self.cam, body=body); weather_fx.surface.shelter_bvh = keep
        self.fx.shelter = self.shelter = Shelter(surface.shelter_bvh(roofs), surface.shelter_bvh(cars), self.ego, self.P)
        sc.render.use_motion_blur, sc.render.motion_blur_shutter, sc.render.motion_blur_position = True, shutter, "CENTER"
        car_wet.apply(body)
        self.waves = noc_mats.Waves(); n1, n2 = noc_mats.wrap(), noc_mats.haze(.0031)
        sc.view_settings.exposure = EV; self.lighting = lighting
        cy = sc.cycles; cy.max_bounces, cy.diffuse_bounces, cy.glossy_bounces, cy.transmission_bounces, cy.transparent_max_bounces = 7, 2, 3, 6, 20
        lib._m.clear(); self.fx.set_bvh = None; self.trim()
        print("PLACE", len(bpy.data.objects), "objects", len(self.lamps), "lamps; wrapped", n1, "hazed", n2, "people", len(acts), "train", round(self.trainL, 1), "wet", len(self.fx.wet_materials), flush=True)

    def trim(self):
        """Give build-time memory back: unused meshes, decoded pictures (Cycles keeps its own copy), freed heap."""
        import ctypes, gc
        bpy = self.bpy; bpy.data.batch_remove([m for m in bpy.data.meshes if m.users == 0]); gc.collect()
        for im in bpy.data.images:
            if im.source == "FILE" and im.has_data and not im.is_dirty and not im.packed_file: im.buffers_free()
        try:
            ctypes.CDLL("libc.so.6").malloc_trim(0)
        except OSError:
            pass

    def load_car(self, common, quality, path):
        bpy = self.bpy
        if path and os.path.exists(path):
            with bpy.data.libraries.load(path) as (src, dst):
                dst.collections = ["P992"]
            self.sc.collection.children.link(dst.collections[0])
            return bpy.data.objects["P992_Body"], dst.collections[0]
        ctx, _, err = common.build_car(quality)
        if err:
            raise RuntimeError(err)
        return ctx.root, ctx.collection

    # ------------------------------------------------------------------ light
    def lamp(self, name, kind, p, col, watts, size=.3, aim=(0, 0, -1), reach=130., spread=150, cone=None, gloss=True, parent=None, shape="DISK"):
        from mathutils import Vector
        bpy = self.bpy; d = bpy.data.lights.new("NOC_L_" + name, kind); d.color, d.energy = col, watts
        if kind == "AREA":
            d.shape = shape; d.spread = math.radians(spread)
            if shape == "RECTANGLE": d.size, d.size_y = size
            else: d.size = size
        else:
            d.shadow_soft_size = size
            if kind == "SPOT": d.spot_size, d.spot_blend = math.radians(cone or 100), .35
        o = bpy.data.objects.new("NOC_L_" + name, d); self.rig.objects.link(o)
        o.location = p; o.rotation_mode = "QUATERNION"; o.rotation_quaternion = Vector(aim).to_track_quat("-Z", "Y")
        o.visible_camera = False; o.visible_glossy = gloss
        if parent: o.parent = parent
        else: self.lamps.append((o, p[1], watts, reach))
        return o

    def lights(self, posts, bents, bay, arch, shops, train_lamps, k):
        import noc_place as N
        self.lamps = []; warm, amber, cool = (1., .67, .36), (1., .50, .20), (.76, .88, 1.)
        for i, p in enumerate(posts):
            self.lamp(f"post{i}", "AREA", p, warm, 720., .42, reach=150.)
        for i, (y, use) in enumerate(bents):
            if i % 2 == 0:                                       # pendants in the roadway bays
                self.lamp(f"pend{i}", "AREA", (self.plan.x_road(y) - 1.7, y, 4.85), amber, 420., .34, reach=120.)
            if i % 2 == 1:                                       # yard floodlights over the open deck: their light falls through the sleepers in bars
                self.lamp(f"flood{i}", "SPOT", (N.AX - 2.6, y + bay / 2, 14.2), cool, 19000., .03, aim=(.58, 0, -1), reach=115., cone=84)
        for i, p in enumerate(self.quay):
            self.lamp(f"quay{i}", "POINT", p, amber, 26., .13, reach=95.)
        for i, (x, y, z, v) in enumerate(arch):
            self.lamp(f"arch{i}", "AREA", (x, y, z), amber, 34. if v else 70., .25 if v else .5, aim=(-.45, 0, -1), reach=95.)
            if v in (0, 2):
                self.lamp(f"lock{i}", "AREA", (x - .1, y, 2.1), warm, 26., (2.6, 1.6), aim=(-1, 0, -.25), reach=80., gloss=False, shape="RECTANGLE")
        for i, (x, y, sd) in enumerate(shops):                   # window light under the awning
            self.lamp(f"shop{i}", "AREA", (x - sd * .3, y, 2.55), (1., .62, .32), 95., (2.8, 1.2), aim=(-sd, 0, -.7), reach=80., gloss=False, shape="RECTANGLE")
        for u in (.45, 9.75):
            self.lamp(f"abut{u}", "AREA", (N.WALL + u, 620., 3.7), amber, 110., .3, aim=(0, -.3, -1), reach=140.)
        self.lamp("towerdoor", "AREA", (9.4, 310., 4.), amber, 120., .3, aim=(-.3, 0, -1), reach=140.)
        for i, (x, y, s) in enumerate(((self.plan.EMB, self.plan.MOUTH_OUT, -1), (0., self.plan.MOUTH_IN, 1))):
            for u in (-1, 1):
                self.lamp(f"portal{i}{u}", "AREA", (x + u * (N.HALF + .97), y + s * .72, 3.8), amber, 75., .3, aim=(0, s * .3, -1), reach=170.)
        for i, (p, a, w, c) in enumerate((((8., 296., 9.), (13.5, 320., 36.), 9000., (1., .80, .56)), ((-39., 668., 1.5), (-47., 690., 19.), 7500., (1., .80, .55)), ((-38.5, 684., 1.5), (-46., 691., 19.), 5000., (1., .76, .48)), ((-56., 672., 1.), (-48., 690., 19.), 4500., (.85, .92, 1.)),
                                       ((-50., 268., 4.), (-62., 312., 36.), 11000., (1., .74, .46)), ((-82., 272., 4.), (-68., 312., 50.), 9000., (1., .80, .54)), ((-36., 290., 10.), (-58., 312., 66.), 7000., (1., .70, .42)))):
            o = self.lamp(f"flood_l{i}", "SPOT", p, c, w, .4, aim=[q - r for q, r in zip(a, p)], reach=620., cone=125 if 0 < i < 4 else 62, gloss=False)
        from mathutils import Matrix
        for i, p in enumerate(train_lamps):
            self.lamp(f"train{i}", "AREA", (p[0], p[1], p[2]), (1., .66, .34), 380., .35, aim=(-1, 0, -.55), parent=self.train)

    def car_only(self, cars):
        c = self.bpy.data.collections.get("NOC_CarReceivers")
        if c is None:
            c = self.bpy.data.collections.new("NOC_CarReceivers")
            for o in cars: c.objects.link(o)
        return c

    # ------------------------------------------------------------------ per frame
    def film(self, y):
        s = lambda a, b: min(1., max(0., (y - a) / (b - a)))
        if self.clip == "departure": return 1. - s(self.plan.MOUTH_OUT, self.plan.MOUTH_OUT + 45)
        if self.clip == "arrival": return s(self.plan.MOUTH_IN - 6, self.plan.MOUTH_IN + 6)
        return 1.

    def egoY(self, t):
        n, t = divmod(t, 60.); return n * self.P + float(self.np.interp(t * 60, self.np.arange(3601), self.loopY))

    def frame(self, f):
        bpy, np, P, plan = self.bpy, self.np, self.P, self.plan; sc, bf = self.sc, f + 1
        lf = f + 360 if self.clip == "arrival" else f; t = lf / 30.
        for q in self.traffic:
            for o in (q[0].root, *q[0].wheels): o.animation_data_clear()
        self.train.animation_data_clear()
        sc.frame_set(bf); bpy.context.view_layer.update()
        cx, cy, _ = self.cam.matrix_world.translation; cy = float(cy); ey = float(self.ego.matrix_world.translation.y)
        ahead = lambda y, back=34.: y + math.ceil((cy - back - y) / P) * P
        deep = (self.clip == "departure" and cy > plan.MOUTH_OUT + 12)
        self.lap.hide_render = deep; self.front.hide_render = self.clip == "arrival"; self.arch.hide_render = self.clip == "arrival" and cy < plan.MOUTH_OUT + 4
        for s in (-1, 1):
            far = (s < 0 and cy > 130.) or (s > 0 and cy < 20.)       # neither seen nor mirrored from here: saves memory
            for n_ in ("NOC_LapCopy%d", "NOC_TunnelCopy%d"):
                if n_ % s in bpy.data.objects: bpy.data.objects[n_ % s].hide_render = bool(deep or far)
        for o, y, e, reach in self.lamps:
            Y = ahead(y); g = (1. - _s(reach * .72, reach, Y - cy)) * _s(-34., -22., Y - cy) * (not deep)
            o.location.y, o.data.energy, o.hide_render = float(Y), float(e * g), bool(g <= 0)
        # lamp pools sweep along the car: the two street-lamp reflections run front to back once per 20 m of road
        y0 = plan.MOUTH_OUT if self.clip == "departure" else 1e9; inn = _s(y0, y0 + 14., ey) if self.clip == "departure" else 1. - _s(plan.MOUTH_IN - 14, plan.MOUTH_IN, ey) if self.clip == "arrival" else 0.
        for o, i, w, p in self.accents:
            if i < 2 or i in (3, 4):
                u = ((ey + (0., 10., 0., 4., 13.)[i]) / 20.) % 1.; o.location.y = p[1] + 7. - 14. * u; w *= .25 + .75 * _s(0., .25, u) * (1. - _s(.7, 1., u))
            o.data.energy = float(w * (1. - .92 * inn))
        # vehicles
        for v, kind, lane, a in self.traffic:
            def pose(tt):
                if kind == "on": y, roll = a - P * tt / 60., P * tt / 60.
                elif kind == "lead": y = roll = self.egoY(tt + a[0]) + a[1]
                else: y, roll = a, 0.
                yy = y
                x, yw = (self.lane(yy, lane))
                return x, yw, roll
            y0 = pose(t)[1]; sh = ahead(y0, 14.) - y0; on = y0 + sh - cy < 330. and not deep
            on = bool(on); v.show(on)
            if not on: continue
            for q in (-.5, 0, .5):
                x, y, roll = pose(t + q / 30.); x2, y2, _ = pose(t + q / 30. + (.05 if kind != "parked" else 0)); h = math.atan2(-(x2 - x), y2 - y) if kind != "parked" else -math.atan(plan.slope(a))
                v.drive(bf + q, (x, y + sh, 0.), h, distance=(roll % (2 * math.pi * v.R * 40)) if kind != "parked" else 0.)
            near = y0 + sh - cy < 120.
            for o in v.beams: o.hide_render = not bool(near)
            br = float(np.interp(((t + a[0]) % 60) * 60, np.arange(3601), self._br)) if kind == "lead" else 0.
            bl = float((t * 1.5) % 1 < .5)
            v.set_lamps(drl=1. if kind != "parked" else 0., head=float(kind != "parked"), tail=1., brake=br, turn_l=bl if kind == "parked" else 0., turn_r=bl if kind == "parked" else 0., sign=1., interior=0.)
        # train: overtakes along the arches while the car is on the embankment
        tt = (t - 44.5 + 30.) % 60. - 30.; Y0 = 598.
        for q in (-1, 0, 1):
            self.train.location = (AXIS - 2.05, Y0 + 21. * (tt + q / 30.) + (-P if t < 14.5 else 0.), 7.); self.train.keyframe_insert("location", frame=bf + q)
        import traffic; traffic._linear(self.train)
        y = Y0 + 21. * tt + (-P if t < 14.5 else 0.); ton = on = -30. < y - cy + 20 and y - self.trainL - cy < 330. and abs(tt) < 29. and not deep
        for o in self.train.children_recursive: o.hide_render = not bool(on)
        # people under the awnings
        self.crowd.pose(int(round(lf)) % plan.FRAMES, frame0=0)
        for q in self.crowd.items:
            o = q["o"]; y = float(q["a"]["path"][1][0][1]); Y = ahead(y, 9.); on = Y - cy < 100. and not deep; o.hide_render = not bool(on); o.location.y += Y - y
        if self.walkers:
            self.walkers.pose(int(round(lf)) % plan.FRAMES, frame0=0)
            for q in self.walkers.items:
                o = q["o"]; gap = o.location.y - cy
                if not o.hide_render: o.hide_render = bool(deep or gap < -4. or gap > 100.)
        import buildings; buildings.set_env(pixel=1.041 / sc.render.resolution_x)
        self.adapt(cy)
        self.lighting.update(1., float(self.d["brake"][self.i0 + 2 * f])); self.blink(float(self.d["indicator_l"][self.i0 + 2 * f]))
        self.waves.update(t); self.mats.set_phase(lf)
        sc.frame_set(bf); bpy.context.view_layer.update(); self.shelter.sync()
        self.fx.heading = (-math.sin(self.ego.rotation_euler.z), math.cos(self.ego.rotation_euler.z), 0.)
        self.fx.dry = self.clip != "loop" and self.film(ey) < .5
        self.fx.update(bf); self.trim()
        return dict(cam_y=round(cy, 2), car_y=round(ey, 2), train=round(self.train.location.y, 1) if ton else None)

    def lane(self, y, d):
        """Lane centre d metres from the kerb lane; the lane change of the ego path is shared by cars ahead in its lane."""
        s = self.plan.slope(y); n = math.hypot(1, s); x0 = self.plan.x_ego(y) if d == 0. and abs(y % self.P - self.plan.VAN) > .01 else self.plan.x_road(y)
        return x0 + d / n, y - d * s / n

    def adapt(self, cy):
        """The eye opens and closes gradually through a mouth; the shared dark middle always has the same exposure."""
        ev = EV
        if self.clip != "loop":
            import noc_place, tunnel_mouth
            surf, t, y0 = noc_place.LINKS["out" if self.clip == "departure" else "in"]; ev = float(tunnel_mouth.exposure(surf, t, cy - y0, EV, EV_IN))
        self.sc.view_settings.exposure = ev

    def blink(self, on):
        try:
            import lights_mats; lights_mats.set_levels(dict(indicator_l=on, head=1.))
        except (ImportError, KeyError):
            pass

    def movers(self):
        return [v.root for v, *_ in self.traffic] + [self.train]


AXIS = -5.2


def _s(a, b, x):
    t = min(1., max(0., (x - a) / (b - a))); return t * t * (3 - 2 * t)


class Shelter:
    """Roofs of one lap plus the moving car, asked in world space at any lap."""

    def __init__(self, place, car, ego, P):
        self.set, self.car, self.M0, self.ego, self.P = place, car, ego.matrix_world.copy(), ego, P; self.sync()

    def sync(self):
        self.to = self.M0 @ self.ego.matrix_world.inverted(); self.back = self.to.inverted()

    def ray_cast(self, o, d, dist=1e4):
        from mathutils import Vector
        k = math.floor((o.y + 40.) / self.P) * self.P
        a = self.set.ray_cast(Vector((o.x, o.y - k, o.z)), d, dist); c = self.car.ray_cast(self.to @ o, self.to.to_3x3() @ d, dist)
        if c[0] is not None and (a[0] is None or c[3] < a[3]):
            return self.back @ c[0], (self.back.to_3x3() @ c[1]).normalized(), c[2], c[3]
        return (None,) * 4 if a[0] is None else (a[0] + Vector((0, k, 0)), a[1], a[2], a[3])


def Weather_(wfx):
    class Weather(wfx.Weather):
        """The shared rain, beads and spray, with the camera's true heading and splash areas that follow it."""
        heading, dry = (0, 1, 0), False

        def update(self, frame):
            st = self.state; c = self.cam.matrix_world.translation; b = self.body.matrix_world.translation
            wfx.wet_road.set_state(st, frame); wfx.ripples.update(st, frame, self.quality)
            wfx.rain.update_all(st, frame, self.cam, shelter=self.shelter, heading=self.heading)
            if self.quality == "final":
                h = self.heading; X = lambda q: c.x + h[0] * q
                wfx.splash.update(st, frame, self.shelter, ((X(4) - 5.5, X(4) + 5.5, c.y + .8, c.y + 9., 5.4, .5), (b.x - 1.1, b.x + 1.1, b.y - 1.1, b.y + 3.5, 4., .15), (X(16) - 8., X(16) + 8., c.y + 9., c.y + 26., 5.4, .35)))
            wfx.spray.update(st.with_(wetness=st.wetness * self.film(b.y)), frame, self.body)
            if self.streams:
                self.streams.update(st, frame)
            wfx.fog.update(self.bpy_scene(), st, self.cam)

        def bpy_scene(self):
            import bpy
            return bpy.context.scene
    return Weather
