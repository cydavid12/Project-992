"""Norway for the render pipeline (Tools/SCENE_API.md): a moonlit polar-night coast road, clear sky, restrained aurora. Plan: layout.py."""
import math, os, random, sys

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
SCENE = {"api": 1, "weather": ["clear"], "light": ["night"], "samples": 96, "threshold": 0.012, "interpolate": True,
         "movers_note": "one oncoming car, one fishing boat with its wake; the far range travels with the car"}
OFFSET = {"loop": 0, "departure": 0, "arrival": 360}                  # clip frame 0 in loop frames
FRAMES, LAND_LAPS, LIFE_LAPS = 1800, (-1, 4), (-1, 2)
# Rare events as patches of the loop: f0 <= frame < f1, rect = x, y, width, height as fractions of the picture (origin top left). Build "loop", call start(id), render those frames.
EVENTS = {"two-whales": {"form": "patch", "loop": "loop", "f0": 560, "f1": 1040, "rect": (0., .42, .40, .26), "rarity": "rare", "at": (440., 150.), "t0": 18.7},
          "orca-pod": {"form": "patch", "loop": "loop", "f0": 580, "f1": 1000, "rect": (0., .42, .40, .26), "rarity": "rare", "at": (430., 95.), "t0": 19.4},
          "fireball": {"form": "patch", "loop": "loop", "f0": 640, "f1": 1060, "rect": (0., 0., 1., 1.), "rarity": "legendary", "t0": 22.}}


def _paths():
    for p in (HERE, ROOT + "/Vehicle", ROOT + "/Motion", ROOT + "/World", ROOT + "/Effects"):
        if p not in sys.path:
            sys.path.insert(0, p)


def prepare(track_dir):
    _paths(); import layout
    layout.tracks(track_dir)


def build(clip, track_dir, quality):
    _paths(); return Norway(clip, track_dir, quality)


class Norway:
    def __init__(self, clip, track_dir, quality):
        import bpy, numpy as np
        from mathutils import Vector
        import common, apply, lights, layout as P, land as shape, dress, terrain as T, water as W, road_build, tunnel, tunnel_build, sky, sky_blender, traffic, night, peaks, cliff, links, car_weather, car_weather_drive, boat
        self.bpy, self.np, self.off, self.clip = bpy, np, OFFSET[clip], clip
        common.clear_scene(); sc = self.sc = bpy.context.scene
        _, _, err = common.build_car(quality)
        if err:
            raise RuntimeError(f"car parts failed: {err}")
        self.info = apply.apply(track_dir, clip, frame0=1, running=1)
        lights.set_state(head=0., plate=.12)              # the glowing elements behind the lens glass only make specks; the beams are added below
        cam = self.info["camera"]; cam.data.clip_end = 4e5
        col = bpy.data.collections.new("Norway"); sc.collection.children.link(col)
        surf = self.surf = P.surface(); self.step = np.asarray(surf.c.step, float); f0 = 1 - self.off
        # sky first: it fixes the exposure that every lamp is matched to
        st = sky.sky_state("norway", P.WHEN, weather="clear", seed=7, north_deg=P.NORTH)
        st["aurora"]["intensity"] = 0.; st["stars"]["visibility"] = 0.        # night.py draws both
        r = sky_blender.apply(sc, st, frames=FRAMES, frame0=f0, width=8192 if quality == "final" else 4096, camera=cam)
        night.stars(sc.world, .16, None); self.aurora = night.Aurora(col, .30, quality); self.surge = 0.
        gain = st["exposure"]["lamp_gain"] * 5.
        r["moon"].data.energy *= 3.5; r["moon"].data.color = (.80, .89, 1.)
        # The car's own beam lamps sit behind the lens glass, where Cycles cannot sample them (only stray rays escape: flicker). Same aim, just ahead of the lens.
        for side, x in (("L", -1), ("R", 1)):
            old = bpy.data.objects["P992_Lights_HeadBeam_" + side]; old.data.energy = 0.; old.hide_render = True
            l = bpy.data.lights.new("NOR_Beam_" + side, "SPOT"); l.energy, l.color, l.spot_size, l.spot_blend, l.shadow_soft_size = BEAM, (.93, .965, 1.), math.radians(100), .3, .06; self.beam(l)
            o = bpy.data.objects.new("NOR_Beam_" + side, l); col.objects.link(o); o.parent = bpy.data.objects["P992_Body"]; o.location = (.70 * x, 3.62, .66); o.visible_camera = False
            o.rotation_euler = Vector((x * .02, 1, 0.)).to_track_quat("-Z", "Y").to_euler()
        # land and sea
        land = self.land = T.Terrain(shape.near_field(surf), "norway", 5, loop=surf); shape.carve(land, surf)
        land.add_snow(depth=.16, line=-400, band=200, wind_deg=60); W.wetness(land, 0., 1.1)
        land.build(col, "NOR_Land", quality, band=1350, laps=LAND_LAPS)
        far = peaks.build(col, quality)
        for o in (far, self.aurora.ob):                                    # what lies kilometres off rides along by exactly one lap per loop
            for i in range(2):
                o.driver_add("location", i).driver.expression = f"{float(self.step[i])!r}*(frame-{f0})/{FRAMES}"
        land.ground_cover(col, "NOR_Cover", stones=4, grass=5, laps=(-1, 1))
        land.scans(col, "NOR_Rocks", ["rock_moss_set_01", "boulder_01"], where="shore", per_100m=10, size=(.5, 1.6), gain=(.55, .56, .6), laps=(-1, 1))
        self.sea = W.ocean(land=land, band=7000, laps=(-4, 7), wind=2.3, wind_deg=70, kind="fjord", quality=quality, seed=3); self.sea_ob = self.sea.build(col, "NOR_Sea")
        t = self.sea_ob.data.materials[0].node_tree                        # a sheltered fjord on a still night: tighter mirror, longer light paths
        for n in [n for n in t.nodes if n.type in ("BSDF_PRINCIPLED", "BSDF_GLOSSY")]:
            k = n.inputs["Roughness"]
            if k.links:
                q = t.nodes.new("ShaderNodeMath"); q.operation = "MULTIPLY"; q.inputs[1].default_value = .70; t.links.new(k.links[0].from_socket, q.inputs[0]); t.links.new(q.outputs[0], k)
        # road
        snowy = dress.mat("NOR_VergeSnow", (.50, .53, .58), .8, noise=.5); road_mat = dress.road_material(); mats = {"Verge": snowy, "AsphaltWorn": road_mat, "PatchAsphalt": road_mat}
        rng = {"loop": (-120, 2 * surf.length + 300), "departure": (-120, P.M0), "arrival": (P.M1, 2 * surf.length + 300)}[clip]
        plain, tunnel.portal = tunnel.portal, lambda *a: None              # the mouths are cut into the rock by cliff.portal
        tunnel_build.build_link(surf, collection=col, materials=mats, s_range=rng, quality=quality, ground=None)
        if clip != "loop":
            d = np.load(os.path.join(track_dir, clip + ".npz")); k = np.argmin(np.abs(d["frame"] - (360 if clip == "departure" else 0))); links.build(clip, surf, {**self.info, "join": (d["x"][k], d["y"][k])}, col, mats)
        tunnel.portal = plain; road_build.set_state(wet=.5, snow=.55)
        # people's things
        rnd = random.Random(68); life = cliff.walls(surf, col, quality) + cliff.portal(surf, col, surf.seg.tunnels[0], quality) + dress.quay(surf, col, rnd) + dress.edge_stones(surf, col, rnd) + dress.snow_banks(surf, col) + dress.lamps(surf, col, land, gain) + dress.village(surf, col, land, self.step, LIFE_LAPS, gain)
        lib = traffic.Library(col, region="norway", quality=quality, gain=gain)
        for i, (s, w, a) in enumerate(((636, 24, .5), (708, 58, .4), (646, 44, -.3))):                    # moored
            x, y, yaw = dress.at(surf, s, w); v = boat.Boat(col, f"moored{i}", gain, lit=False, scale=.72); v.place((x, y, 0), yaw + a); life += [v.root, *v.obs]
        dress.repeat(life, self.step, LIFE_LAPS)
        self.life(lib, dress, P, col, gain)
        self.far_lights(col, far, dress, gain)
        self.cw = car_weather.CarWeather(bpy.data.objects["P992_Body"], car_weather_drive.Drive.from_track(track_dir, clip), "norway", weather="clear", quality=quality, mouth=186 if clip == "departure" else 165)
        self.fire = None; self.col = col
        sky_blender.apply_haze([m for m in bpy.data.materials if m.name.startswith(("P992_T", "P992_W", "W992", "BLD", "NOR", "TV_")) and m.name not in ("NOR_Aurora",)])
        # Windows, bulbs and lenses glow but are not sampled as lamps: real lights stand beside them. Measured: half the specks, a third less time.
        for m in bpy.data.materials:
            if m.name.startswith(("BLD", "NOR", "P992", "TV", "Traffic")):
                m.cycles.emission_sampling = "NONE"
        vs = sc.view_settings; vs.view_transform, vs.look, vs.exposure, vs.gamma = "AgX", "AgX - Medium High Contrast", EXPOSURE, 1.
        c = sc.cycles; c.max_bounces, c.diffuse_bounces, c.glossy_bounces, c.transmission_bounces, c.transparent_max_bounces, c.volume_bounces = 8, 2, 4, 6, 64, 2
        c.sample_clamp_indirect, c.sample_clamp_direct, c.use_light_tree, c.caustics_reflective, c.caustics_refractive = 4., 0., True, False, False
        cam.data.dof.use_dof = False
        self.frame(0)

    def beam(self, l):
        """Dipped-beam pattern on the lamp: a soft cut-off just under the horizon that climbs on the kerb side, a hot spot far out, a wide weak apron near the car."""
        import sky_blender as sb
        l.use_nodes = True; t = l.node_tree; e = next(n for n in t.nodes if n.type == "EMISSION"); x, y, z = sb._split(t, t.nodes.new("ShaderNodeTexCoord").outputs["Normal"]); z = z.fn("ABSOLUTE").fn("MAXIMUM", .05); az, el = x / z, y / z
        cut = 1 - (el - az.fn("MAXIMUM", 0.) * .13).step(-.022, .012); hot = ((az * az) * -9. + (el + .035) * (el + .035) * -420.).exp(); mid = ((az * az) * -3.2 + (el + .06) * (el + .06) * -90.).exp() * .30; wide = ((az * az) * -1.1 + el * el * -14.).exp() * .065
        t.links.new((cut * (hot + mid + wide) + .0012).s, e.inputs["Strength"])

    def start(self, event):
        """Adds a rare event of EVENTS to the built loop."""
        import dress, celebrations, heroes
        q = EVENTS[event]
        if event == "fireball":
            self.fire = celebrations.SkyFire(self.sc, self.info["camera"], fireball=celebrations.Fireball((-.50, .80, .42), (-.12, .97, .15), t0=0., dur=4.2, seed=5), collection=self.col, brightness=1.1, light=.30, frame0=1 - self.off, t0=q["t0"]); return self.fire
        s, w = q["at"]; x, y, yaw = dress.at(self.surf, s, w); names = {"two-whales": "two_whales", "orca-pod": "orca_pod"}
        return heroes.add_event(names[event], self.col, anchor=dict(pos=(x, y, 0.), heading=yaw + .25), t0=q["t0"], fps=30, frame_start=1 - self.off, seed=1)

    def life(self, lib, dress, P, col, gain):
        bpy, np = self.bpy, self.np
        # an oncoming car: leaves the next lap's tunnel, passes at 40 s, is gone into this lap's tunnel at 60 s
        L, v = self.surf.length, 15.6; car = self.car = lib.spawn("estate", name="oncoming", seed=4, lod=0, dirt=.6, lamps=dict(head=1., tail=1., drl=1.)); car.add_beams(9000.)
        self.car_on = (11.5, 60.)
        for f in range(int(11 * 30), 1802):
            s = 640. + v * (40. - f / 30); q = np.asarray(self.surf.point(s, -1.75)).ravel(); fr = self.surf.frame(s)
            car.drive(f + 1 - self.off, tuple(map(float, q)), float(np.squeeze(fr["yaw"])) + math.pi, v * f / 30)
        # the fishing boat comes home across the bay, seen broadside with its wake behind it; it jumps while the car is inside the headland
        import boat; b = self.boat = boat.Boat(col, "fishing", gain); self.boat_on = (9., 41.)
        x0, y0, _ = dress.at(self.surf, 606, 128); x1, y1, _ = dress.at(self.surf, 618, 44); h = math.atan2(-(x1 - x0), y1 - y0); n = math.hypot(x1 - x0, y1 - y0)
        for t in (6., 60.):
            k = (t - 17.) * 4.1 / n; b.place((x0 + (x1 - x0) * k, y0 + (y1 - y0) * k, 0.), h); b.root.keyframe_insert("location", frame=t * 30 + 1 - self.off)
        for c in b.root.animation_data.action.layers[0].strips[0].channelbags[0].fcurves:
            for k in c.keyframe_points:
                k.interpolation = "LINEAR"
        self.wake = dress.wake(col); self.wake.parent = b.root

    def far_lights(self, col, far, dress, gain):
        """Farms and quays on the far shore, one to five kilometres off, each a real small emitter that the water mirrors."""
        import bmesh
        from terrain_core import polyline_query  # noqa: F401
        bpy, np = self.bpy, self.np; rnd = random.Random(5); m = dress.mat("NOR_FarGlow", (1., .60, .27), .5, emit=210 * gain); co = np.empty(len(far.data.vertices) * 3, np.float32); far.data.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
        e = co[(co[:, 2] > 3) & (co[:, 2] < 22) & (co[:, 0] < -900) & (co[:, 1] > 300) & (co[:, 1] < 9000)]
        bm = bmesh.new()
        if len(e):
            for _ in range(7):
                a = e[rnd.randrange(len(e))]; near = e[np.hypot(e[:, 0] - a[0], e[:, 1] - a[1]) < 420]
                for _ in range(rnd.randint(3, 9)):
                    p = near[rnd.randrange(len(near))]; bmesh.ops.create_icosphere(bm, subdivisions=1, radius=rnd.uniform(.3, .7), matrix=__import__("mathutils").Matrix.Translation((p[0] + rnd.uniform(-14, 14), p[1] + rnd.uniform(-14, 14), p[2] + 3)))
        me = bpy.data.meshes.new("NOR_FarLights"); bm.to_mesh(me); bm.free(); me.materials.append(m); o = bpy.data.objects.new("NOR_FarLights", me); col.objects.link(o); o.parent = far

    def frame(self, f):
        g = f + self.off; t = g / 30.
        self.sc.frame_set(f + 1)
        self.sea.update(self.sea_ob, t % 60.)
        self.aurora.set((g % FRAMES) / FRAMES, self.surge); self.cw.set(f)
        if self.fire:
            self.fire.pose(f + 1)
        if self.clip != "loop":                                            # the beams ease down into the dark join that every place shares
            k = min(max(((355 - f) if self.clip == "departure" else (f - 4)) / 60., 0.), 1.); k = k * k * (3 - 2 * k)
            for side in "LR":
                self.bpy.data.objects["NOR_Beam_" + side].data.energy = BEAM * (.05 + .95 * k)
        self.car.show(self.car_on[0] <= t < self.car_on[1])
        on = self.boat_on[0] <= t < self.boat_on[1]; self.boat.show(on); self.wake.hide_render = not on

    def movers(self):
        return [self.car.root, self.boat.root]


EXPOSURE, BEAM = .75, 80000.
