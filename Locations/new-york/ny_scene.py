"""Assembles the New York lap: static set in two copies one LAP apart, light rig that follows the camera, life, weather, car."""
import functools, math, os, sys
import bpy
import numpy as np
import ny_kit as nk
import ny_plan as plan
import ny_street as street
import ny_places as places
import ny_life as life
import ny_tunnel as tunnel
import ny_look as look
from ny_kit import Matrix, Vector
import buildings as W
import apply, common, car_wet, weather_fx, wet_road, fog, lights
import state as fxs

LAP, MID, MOUTH, EXIT, FPS, N = plan.LAP, plan.MID, plan.MOUTH, plan.EXIT, plan.FPS, plan.FRAMES
EV = float(os.environ.get("NY_EV", "1.05"))
TUBE_EV = .3                                             # the tunnel library sets its lamps for this exposure
CAR_WEATHER = os.environ.get("NY_CW", "0") == "1"
HAZE = (.0190, .0200, .0235)
WET = dict(wetness=.60, precip=0., fog=.50, wind=(1.2, .4), air_temp=6., humidity=.88)


def world():
    """Late dusk under broken cloud: cool blue overhead, city glow at the horizon, faint lit undersides."""
    w = bpy.data.worlds.new("NY_Sky"); w.use_nodes = True; w.node_tree.nodes.clear(); k = nk.kit.NT(w.node_tree)
    d = k.n("ShaderNodeTexCoord").outputs["Generated"]; z = k.n("ShaderNodeSeparateXYZ", i0=d).outputs
    r = k.n("ShaderNodeValToRGB", i0=z[2]); e = r.color_ramp.elements
    e[0].position, e[0].color = 0., (.060, .049, .047, 1); e[1].position, e[1].color = 1., (.0065, .0105, .025, 1)
    for p, c in ((.10, (.040, .040, .050, 1)), (.32, (.017, .024, .046, 1))):
        e.new(p).color = c
    up = k.math("MAXIMUM", z[2], .05)
    q = k.n("ShaderNodeCombineXYZ", X=k.math("DIVIDE", z[0], up), Y=k.math("DIVIDE", z[1], up)).outputs[0]
    c = k.math("MULTIPLY", k.ramp(k.noise(q, .55, 6., .62), .47, .74), k.ramp(z[2], .04, .22))
    col = k.mix(k.math("MULTIPLY", c, .75), r.outputs[0], (.050, .042, .044))
    k.n("ShaderNodeOutputWorld", i0=k.n("ShaderNodeBackground", Color=col))
    bpy.context.scene.world = w


def load_car(quality):
    lib = os.environ.get("P992_CAR_BLEND")                # look development only: reuse a saved car
    if lib and os.path.exists(lib):
        with bpy.data.libraries.load(lib) as (_, dst):
            dst.collections = ["P992"]
        bpy.context.scene.collection.children.link(dst.collections[0])
        return bpy.data.objects["P992_Body"], dst.collections[0]
    ctx, _, err = common.build_car(quality)
    if err:
        raise RuntimeError(f"car parts failed: {err}")
    return ctx.root, ctx.collection


def wrap_materials():
    """World position inside every set material becomes a position within one lap, so both copies of the street look the same."""
    lo = MID - LAP
    PRE = ("TK_", "NY_", "BLD_", "ST_", "STP_", "VEG_", "LM_")
    trees = [m.node_tree for m in bpy.data.materials if m.node_tree and m.name.startswith(PRE)]
    trees += [g for g in bpy.data.node_groups if g.bl_idname == "ShaderNodeTree" and g.name.startswith(PRE)]
    for t in trees:
        ls = [l for l in t.links if l.from_node.type == "NEW_GEOMETRY" and l.from_socket.name == "Position"]
        if not ls:
            continue
        n = t.nodes.new; g, s, c, m = n("ShaderNodeNewGeometry"), n("ShaderNodeSeparateXYZ"), n("ShaderNodeCombineXYZ"), n("ShaderNodeMath")
        m.operation = "WRAP"; m.inputs[1].default_value, m.inputs[2].default_value = lo + LAP, lo
        to = [l.to_socket for l in ls]
        t.links.new(g.outputs["Position"], s.inputs[0]); t.links.new(s.outputs[1], m.inputs[0])
        for a, i in ((s.outputs[0], 0), (m.outputs[0], 1), (s.outputs[2], 2)):
            t.links.new(a, c.inputs[i])
        for q in to:
            t.links.new(c.outputs[0], q)


class City:
    def __init__(self, clip, track_dir, quality="final", events=()):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        self.clip, self.sc = clip, bpy.context.scene
        sc = self.sc; nk.LIGHTS.clear()
        for f in (nk.glyphs, nk._font):
            f.cache_clear()
        nk.kit._MODELS.clear(); nk.kit.RECTS.clear(); places.BOARDS.clear(); street.R.seed(1912)
        col = self.col = {}
        for n in ("street", "tunnel", "far", "life", "lamps"):
            col[n] = bpy.data.collections.new("NY_" + n); sc.collection.children.link(col[n])
        nk.FLAT.mode = None
        street.build(col["street"]); places.build(col["street"]); places.far(col["far"])
        # tunnel: the loop's own, or the long dark-ended one of a departure or arrival
        nk.FLAT.mode = {"departure": "after", "arrival": "before"}.get(clip)
        self.surf, _ = tunnel.build(clip, col["tunnel"])
        if clip == "loop":
            tunnel.second(col["tunnel"], MOUTH, MOUTH + 72.)
        if clip == "arrival":                            # the next mouth stands at the far end of the avenue
            nk.FLAT.mode = None; c2 = col["tunnel2"] = bpy.data.collections.new("NY_tunnel2"); sc.collection.children.link(c2)
            keep = list(nk.LIGHTS); tunnel.build("loop", c2); tunnel.second(c2, MOUTH, MOUTH + 72., False, "B"); nk.LIGHTS[:] = keep; nk.FLAT.mode = "before"
        import road_build; road_build.set_state(wet=.55)                       # damp carried in from the street
        # ---- car, motion, camera
        d = self.d = dict(np.load(os.path.join(track_dir, clip + ".npz")))
        self.i0 = int(np.argmin(np.abs(d["frame"])))
        n = N if clip == "loop" else 360
        lp = d if clip == "loop" else dict(np.load(os.path.join(track_dir, "loop.npz")))
        j0 = int(np.argmin(np.abs(lp["frame"]))); fr = lp["frame"][j0:j0 + 2 * N + 1] / FPS; ys = lp["y"][j0:j0 + 2 * N + 1]
        self.lap_error = float(ys[-1] - ys[0] - LAP)
        self.loop_y = lambda t: float(np.interp(t % 60., fr, ys)) + LAP * math.floor(t / 60.)
        self.y_at = lambda f: float(np.interp(f, d["frame"], d["y"]))
        self.t0 = {"loop": 0., "departure": 0., "arrival": 12.}[clip]     # loop second shown at clip frame 0
        body, ccol = load_car(quality); self.body = body
        self.cw = None
        if CAR_WEATHER:                                  # before Motion: it measures the body as it stands
            import car_weather, car_weather_drive
            fy = [self.y_at(f) for f in range(n)]; m = MOUTH if clip == "departure" else EXIT; hit = [f for f in range(1, n) if fy[f - 1] < m <= fy[f]]
            self.cw = car_weather.CarWeather(body, car_weather_drive.Drive.from_track(track_dir, clip), "new-york", quality=quality, weather="wet", previous="clear", mouth=hit[0] if hit and clip != "loop" else 180)
        info = apply.apply(track_dir, clip, frame0=1, lamps=False)
        self.cam, self.ego = info["camera"], info["ego"]
        self.cam.data.dof.use_dof = True; self.cam.data.dof.focus_distance, self.cam.data.dof.aperture_fstop = 6.8, 5.6
        self.cam.data.clip_end = 4000.
        shutter = sc.render.motion_blur_shutter
        sc.frame_set(1); bpy.context.view_layer.update()
        cars = [o for o in ccol.all_objects if o.type == "MESH"]
        # ---- life
        self.cab = life.parked(col["street"], life.traffic.Library(col["life"], region="newyork", gain=life.GAIN))
        self.traffic = life.Traffic(col["life"], self.loop_y)
        self.traffic.clip_rules(clip, self.t0, self.y_at(0) - 7.4)
        self.people = life.People(col["life"], lambda t: self.loop_y(t) - 7.4)
        tt = np.arange(0, 60, .1); yy = np.array([self.loop_y(t) for t in tt])
        self.steam = life.Steam(lambda y: float(np.interp((y + 7. - yy[0]) % LAP, yy - yy[0], tt)))
        self.heli = life.aircraft(col["life"])
        # ---- weather on road and car
        world()
        weather_fx.SHELTER = ((-15., 6., 60., MID + 20.), (-15., 6., MID - LAP - 20., EXIT - LAP))
        v = tuple(float(q) for q in d["v"][self.i0:self.i0 + 2 * n:2])
        self.fx = weather_fx.Weather(fxs.FXState(seed=1912, track_start=1, speed_track=v, shutter_frames=shutter, loop_frames=N if clip == "loop" else 0, lap=LAP if clip == "loop" else 0., disabled=("exhaust", "spray") if self.cw else ("exhaust",), **WET), quality)
        self.fx.road_film = self._film
        bd = weather_fx.beads; bd.DMIN, bd.PER_M2, bd.CAP = .9, dict(bd.PER_M2, final=4200), dict(bd.CAP, final=60000)
        self.fx.setup([] if self.cw else cars, [], self.cam, body=body)
        fog.install(sc, HAZE); self.haze = next(q for q in bpy.data.node_groups[fog.GROUP].nodes["haze"].inputs if q.type == "RGBA" and not q.links)
        if not self.cw:
            car_wet.apply(body)
        look.rough_up("NY_Asphalt"); look.rough_up("NY_Patch", .7); look.rough_up("TK_Seal", .9)
        sc.cycles.volume_bounces, sc.cycles.transparent_max_bounces = 2 if self.cw else sc.cycles.volume_bounces, max(32, sc.cycles.transparent_max_bounces)
        sc.view_settings.exposure = EV
        sc.render.use_motion_blur, sc.render.motion_blur_shutter, sc.render.motion_blur_position = True, shutter, "CENTER"
        W.set_env(hour=20.4, wet=.65, grime=.6, gain=1.1, pixel=2 * math.tan(self.cam.data.angle / 2) / 2560)
        wrap_materials()
        self.lights(); self.copies()
        self.living(track_dir)
        self.events = []
        if events:
            import ny_events; self.events = [ny_events.EVENTS[e](self) for e in events]

    def _film(self, y):
        y = (y + 75.) % LAP - 75.; s = fxs.smooth
        return 1 - s(62., 100., y) * (1 - s(200., 214., y))

    # ------------------------------------------------------------------------------------------------ static set
    def copies(self):
        """Street and tunnel exist twice, one lap apart, as linked objects; only the needed copy is rendered."""
        self.static, self.fixed = [], []
        st, self.shopkit = places.HERO; self.shops = [z for z in st if z.crowd]
        for z in self.shops:                             # staff and customers are posed, so there is one set that follows the visible copy
            for q in z.crowd.items:
                for c in list(q["o"].users_collection):
                    c.objects.unlink(q["o"])
                self.col["life"].objects.link(q["o"])
        bpy.context.view_layer.update()
        def add(names, shift, group):
            for o in [o for c in names if c in self.col for o in self.col[c].objects if o.type != "EMPTY"]:
                m = o.matrix_world.copy()
                if o.type == "LIGHT":                    # shop and tunnel lamps: own data, so that each copy can fade by distance
                    q = o.copy(); q.data = o.data.copy(); q.parent = None; q.matrix_world = Matrix.Translation((0, shift, 0)) @ m; self.sc.collection.objects.link(q)
                    q.name = f"{o.name}_{group}"; self.fixed.append((q, group, m.translation.y + shift, o.data.energy, group[0] == "t")); continue
                if o.type != "MESH" or not len(o.data.vertices):
                    continue
                if group == "t0" and (o.parent or o.animation_data):
                    continue                             # turning parts keep their own object
                q = o.copy(); q.parent = None; q.matrix_world = Matrix.Translation((0, shift, 0)) @ m
                self.sc.collection.objects.link(q)
                v = np.empty(len(o.data.vertices) * 3, "f"); o.data.vertices.foreach_get("co", v)
                e = np.array(m); yy = v.reshape(-1, 3) @ e[1, :3] + e[1, 3] + shift; solid = len(o.data.polygons) > 0
                bb = [float(yy.min()) - (0. if solid else 6.), float(yy.max()) + (0. if solid else 6.)]      # kit pieces are points that carry instances
                small = solid and max(o.dimensions) < 1.3
                q.name = f"{o.name}_{group}"; self.static.append((q, group, min(bb), max(bb), small))
        street_, tun = ["street"], ["tunnel"]
        add(street_, -LAP, "s0"); add(street_, 0., "s1")
        if self.clip == "loop":
            add(tun, 0., "t0"); add(tun, LAP, "t1")
        else:
            add(tun, 0., "t0"); add(["tunnel2"], LAP, "t1")
        turning = [o for o in self.col["tunnel"].objects if o.type == "MESH" and (o.parent or o.animation_data)] if self.clip != "loop" else []
        for o in turning:
            self.sc.collection.objects.link(o)
        for c in ("street", "tunnel", "tunnel2"):
            if c in self.col:
                self.sc.collection.children.unlink(self.col[c])
        for q in [q for q, *_ in self.static] + [q for q, *_ in self.fixed]:
            q.hide_viewport = True                       # only the render needs them: saves the second evaluated copy (0.3 GB)
        self.cabs = [q for q, *_ in self.static if q.name.startswith("TV_dropoff_body")]
        self.farbase = [(o, o.location.copy()) for o in self.col["far"].objects]

    def lights(self):
        c = self.col["lamps"]; self.lamps = []
        for i, l in enumerate(nk.LIGHTS):
            q = bpy.data.lights.new(f"NY_L_{l['kind']}_{i}", "AREA"); q.shape, q.size, q.size_y = "RECTANGLE", l["size"][0], l["size"][1]
            q.color, q.energy, q.spread = l["color"], l["watts"], math.radians(l["spread"])
            o = bpy.data.objects.new(q.name, q); c.objects.link(o); at = Vector(l["at"])
            o.matrix_world = Matrix.Translation(at) @ (Vector(l["aim"]) - at).to_track_quat("-Z", "Y").to_matrix().to_4x4()
            o.visible_camera = False; o.visible_glossy = l["gloss"]
            self.lamps.append((o, l, at.y))
        import lighting                                  # brake and tail glow on the wet road, shared with Tokyo
        self.lighting = lighting
        g = lighting.brake_glow(self.body)
        for nm, col, w, size, at, aim in (("Top", (.86, .93, 1.), 60., (2.2, 4.), (0., -2.5, 6.5), (0., .2, .8)), ("L", (.75, .87, 1.), 75., (1., 3.4), (-6.5, -7.5, 4.2), (-.3, -.4, .8)), ("R", (1., .70, .42), 55., (1., 3.0), (6.4, -6.5, 2.8), (.4, -.4, .8))):
            q = bpy.data.lights.new("NY_Fill" + nm, "AREA"); q.shape, q.size, q.size_y, q.color, q.energy = "RECTANGLE", *size, col, w
            o = bpy.data.objects.new(q.name, q); c.objects.link(o); o.parent = self.ego
            o.matrix_local = lighting._aim(at, aim); o.visible_camera = False
            r = bpy.data.collections.get("NY_CarOnly")
            if r is None:
                r = bpy.data.collections.new("NY_CarOnly")
                for m in self.body.children_recursive:
                    if m.type == "MESH":
                        r.objects.link(m)
            o.light_linking.receiver_collection = r

    def living(self, track_dir):
        """Litter that the car's wake lifts, house flags, and the camera look that all ten places share."""
        import ambient, camera_look
        from vegetation_wind import Wind
        loop = os.path.join(track_dir, "loop.npz"); r = np.random.default_rng(7); c = bpy.data.collections.new("NY_Ambient"); self.sc.collection.children.link(c)
        self.ambient = A = ambient.Ambient(c, wind=Wind(speed=2.2, heading=.5, loop=60), track=loop, eye=loop, gain=1., copies=((0., -LAP, 0.),), t0=self.t0)
        A.add("flags", at=[(8.5, 281.4, .15), (-18.1, 300.2, .15), (-18.1, 387.4, .15)], height=7.6, size=(1.9, 1.2))
        ys = np.r_[r.uniform(268., 345., 26), r.uniform(376., 560., 44)]; ys = ys[[all(abs(y - j) > 9. for j in (plan.J0, plan.J1, plan.J2)) for y in ys]]
        A.add("leaves", at=[(float(r.choice((r.uniform(1.5, 3.7), r.uniform(-4.9, -4.5)))), float(y), -.015) for y in ys], kinds=("paper", "cup", "leaf"), tint="autumn", lift=.8)
        self.look = camera_look.CameraLook(self.sc, self.cam, os.path.join(track_dir, self.clip + ".npz"), t0=int(self.t0 * FPS), bloom=0.)   # bloom stays with the haze chain

    # ------------------------------------------------------------------------------------------------ one frame
    def frame(self, f):
        sc, bf = self.sc, f + 1; t = self.t0 + f / FPS
        i = self.i0 + 2 * f; d = self.d
        sc.frame_set(bf); bpy.context.view_layer.update()
        cy = self.cam.matrix_world.translation.y; y = self.ego.matrix_world.translation.y; v = float(d["v"][i])
        dep = self.clip == "departure"
        on = {"s0": cy < MOUTH + 25., "s1": cy > MOUTH + 2. and not dep, "t0": -120. < cy < EXIT + 25., "t1": cy > EXIT + 30.}
        shown = 0
        for o, g, lo, hi, small in self.static:
            vis = on[g] and hi > cy - 34. and not (small and lo - cy > 130.)
            o.hide_render = not vis; shown += vis
        s = fxs.smooth; lit = 0
        for o, g, y0, w, tube in self.fixed:             # shop lamps fade out far ahead; tunnel lamps never change while they can be seen
            q = y0 - cy; e = (1. if tube else 1. - s(95., 125., q)) * s(-42., -30., q) * on[g]
            o.hide_render = e <= 0.; o.data.energy = w * e; lit += e > 0
        for o, l, y0 in self.lamps:
            k = math.ceil((cy - 24. - y0) / LAP) * LAP
            if l["group"].startswith("tunnel") and self.clip != "loop":
                k = 0.
            q = y0 + k - cy; far = l["far"]
            e = (1 - s(far * .72, far, q)) * s(-24., -15., q)
            if l["kind"] in ("flood", "tower"):          # the bridge belongs to the street copy in view
                k = -LAP if cy < MOUTH + 25. else 0.; q = y0 + k - cy; e = float(q > -20.) * (1 - s(330., 420., q) if l["kind"] == "flood" else 1.)
            if dep and y0 + k > EXIT - 40. and not l["group"].startswith("tunnel"):
                e = 0.
            o.location.y, o.hide_render = y0 + k, e <= 0.; o.data.energy = l["watts"] * e; lit += e > 0
        # the eye settles to the lamps of the tube and opens again on the way up: 14 m before the mouth to 52 m inside, as tunnel_mouth.exposure
        yy = (cy + 75.) % LAP - 75.; far_in = 1e3
        deep = min(yy - MOUTH if self.clip != "arrival" or yy > EXIT else far_in, EXIT - yy if not dep else far_in); u = min(max((deep + 14.) / 66., 0.), 1.); u = u * u * (3 - 2 * u)
        sc.view_settings.exposure = EV + (TUBE_EV - EV) * u
        self.haze.default_value = (*(h * (1. - .92 * u) for h in HAZE), 1.)
        # signals, boards, car lamps
        ph = street.set_signals(t)
        for o, l, _ in self.lamps:
            if l["kind"] == "signal":
                o.data.color = {"red": (1., .03, .02), "amber": (1., .4, .03), "green": (.03, 1., .42)}[ph[l["junction"]]]
        for m, turns in places.BOARDS.items():
            bpy.data.materials[m].node_tree.nodes["phase"].outputs[0].default_value = (turns * t / 60.) % 1.
        b = float(d["brake"][i]); self.lighting.update(1., b, "red")
        lights.set_state(indicator_l=float(d["indicator_l"][i]), indicator_r=float(d["indicator_r"][i]), head=.3)
        life.blink(self.cabs, t % 60.)
        # things that move
        self.traffic.pose(bf, t, cy); n = self.people.pose(int(round(t * FPS)) % N + 1, cy); self.steam.pose(t % 60., cy)
        for o, p in self.farbase:
            o.location = (p.x, p.y + cy, p.z)
            if "org" in o:
                a = list(o["org"]); a[1] = p.y; o["org"] = a
        for z in self.shops:
            z.pose(int(round(t * FPS)) % N + 1); base = -LAP if cy < MID else 0.
            for q in z.crowd.items:
                q["o"].location.y += base; yq = q["o"].location.y
                if not -9. < yq - cy < 95.:
                    q["o"].hide_render = True
        life.fly(self.heli, bf, t % 60., cy, v)
        self.ambient.set(f); self.look.set(f)
        for e in self.events:
            e(f, cy)
        sc.frame_set(bf); bpy.context.view_layer.update()
        self.fx.update(bf)
        if self.cw:
            self.cw.set(int(f))
        return dict(cam_y=round(cy, 3), car_y=round(y, 3), v=round(v, 1), static=shown, lights=lit, people=n, signals=ph)

    def scene_object(self):
        self.movers = lambda: self.traffic.roots() + [r for e in self.events for r in getattr(e, "movers", ())]
        return self
