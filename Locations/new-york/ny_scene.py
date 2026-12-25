"""Assembles the New York lap: static set in two copies one LAP apart, light rig that follows the camera, life, weather, car."""
import functools, math, os, sys
import bpy
import numpy as np
import ny_kit as nk
import ny_plan as plan
import ny_street as street
import ny_places as places
import ny_life as life
from ny_kit import Matrix, Vector
import buildings as W
import apply, common, car_wet, weather_fx, wet_road, fog, lights
import state as fxs

LAP, MID, MOUTH, EXIT, FPS, N = plan.LAP, plan.MID, plan.MOUTH, plan.EXIT, plan.FPS, plan.FRAMES
EV = float(os.environ.get("NY_EV", "1.05"))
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
    trees = [m.node_tree for m in bpy.data.materials if m.node_tree and m.name.startswith(("TK_", "NY_", "BLD_"))]
    trees += [g for g in bpy.data.node_groups if g.bl_idname == "ShaderNodeTree" and g.name.startswith(("TK_", "NY_", "BLD_"))]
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
    def __init__(self, clip, track_dir, quality="final"):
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
        if clip == "departure":
            street.tunnel(col["tunnel"], MOUTH, MID + 104., (MOUTH, 148.)); street.stop_wall(col["tunnel"], MID + 104.)
        elif clip == "arrival":
            street.tunnel(col["tunnel"], 30., EXIT, (124., EXIT)); street.stop_wall(col["tunnel"], 30.)
        else:
            street.tunnel(col["tunnel"])
        if clip != "loop":                               # the far end keeps the ordinary profile so the next mouth looks the same
            nk.FLAT.mode = None; c2 = col["tunnel2"] = bpy.data.collections.new("NY_tunnel2"); sc.collection.children.link(c2)
            keep = list(nk.LIGHTS); street.tunnel(c2, tag="B"); nk.LIGHTS[:] = keep; nk.FLAT.mode = {"departure": "after", "arrival": "before"}[clip]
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
        self.fx = weather_fx.Weather(fxs.FXState(seed=1912, track_start=1, speed_track=v, shutter_frames=shutter, loop_frames=N if clip == "loop" else 0, lap=LAP if clip == "loop" else 0., disabled=("exhaust",), **WET), quality)
        self.fx.road_film = self._film
        bd = weather_fx.beads; bd.DMIN, bd.PER_M2, bd.CAP = .9, dict(bd.PER_M2, final=4200), dict(bd.CAP, final=60000)
        self.fx.setup(cars, [], self.cam, body=body)
        fog.install(sc, HAZE)
        car_wet.apply(body)
        sc.view_settings.exposure = EV
        sc.render.use_motion_blur, sc.render.motion_blur_shutter, sc.render.motion_blur_position = True, shutter, "CENTER"
        W.set_env(hour=20.4, wet=.65, grime=.6, gain=1.1, pixel=2 * math.tan(self.cam.data.angle / 2) / 2560)
        wrap_materials()
        self.lights(); self.copies()

    def _film(self, y):
        y = (y + 75.) % LAP - 75.; s = fxs.smooth
        return 1 - s(62., 100., y) * (1 - s(200., 214., y))

    # ------------------------------------------------------------------------------------------------ static set
    def copies(self):
        """Street and tunnel exist twice, one lap apart, as linked objects; only the needed copy is rendered."""
        bpy.context.view_layer.update(); self.static = []
        def add(names, shift, group):
            for o in [o for c in names if c in self.col for o in self.col[c].objects if o.type != "EMPTY"]:
                m = o.matrix_world.copy(); q = o.copy(); q.parent = None; q.matrix_world = Matrix.Translation((0, shift, 0)) @ m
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
        for c in ("street", "tunnel", "tunnel2"):
            if c in self.col:
                self.sc.collection.children.unlink(self.col[c])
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
        # the eye opens a little under the river and closes again on the way up, over about 35 m each way
        yy = (cy + 75.) % LAP - 75.
        sc.view_settings.exposure = EV + .28 * s(MOUTH - 12., MOUTH + 24., yy) * (1. - s(EXIT - 26., EXIT + 14., yy))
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
        life.fly(self.heli, bf, t % 60., cy, v)
        sc.frame_set(bf); bpy.context.view_layer.update()
        self.fx.update(bf)
        return dict(cam_y=round(cy, 3), car_y=round(y, 3), v=round(v, 1), static=shown, lights=lit, people=n, signals=ph)

    def scene_object(self):
        self.movers = self.traffic.roots
        return self
