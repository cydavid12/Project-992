"""Assembles the Iceland scene for one clip and sets it for any frame."""
import ctypes
import gc
import math
import os
import time

import bpy
import numpy as np

import air
import car
import land as L_
import layout as L
import scene as S

SNAP = {}


def _collection(name):
    c = bpy.data.collections.new(name); bpy.context.scene.collection.children.link(c); return c


def trim():
    bpy.data.batch_remove([m for m in bpy.data.meshes if m.users == 0]); gc.collect(); ctypes.CDLL("libc.so.6").malloc_trim(0) if os.path.exists("/proc") else None


class _Clock:
    def __init__(self):
        self.t, self.log = time.time(), {}

    def __call__(self, name):
        now = time.time(); self.log[name] = round(now - self.t, 1); self.t = now


class Scene:
    def __init__(self, clip, track_dir, quality, parts="all"):
        self.clip, self.quality = clip, quality
        self.offset = S.ENTER - 360 if clip == "arrival" else 0      # loop frame shown at clip frame 0
        self.step = L.lap_step(); self.line = L.surface(); self.water, self.clocks, self.cars = [], [], []
        want = lambda p: parts == "all" or p in parts
        bpy.ops.wm.read_factory_settings(use_empty=True)
        sc = self.sc = bpy.context.scene; self.col = _collection("P992_Iceland")
        self.sky()
        mark = self.mark = _Clock(); mark("sky")
        self.road(); mark("road"); self.land(); mark("land")
        for p in ("sea", "surf", "glacier", "columns", "rocks", "farm", "vapour", "stacks"):
            if want(p):
                getattr(self, p)(); mark(p)
        import sky_blender
        sky_blender.apply_haze([m for m in bpy.data.materials if m not in self.clocks])
        if want("gulls"):
            self.gulls()
        if want("traffic"):
            self.traffic(); mark("traffic")
        self.car(track_dir); mark("car")
        trim()

    # ------------------------------------------------------------ light
    def sky(self, when=S.WHEN, weather=S.WEATHER, seed=S.SEED, vis=14000.0):
        import sky, sky_blender
        sc = self.sc; st = sky.sky_state("iceland", when, weather, seed, L.NORTH_DEG)
        st["fog"].update(visibility_m=vis, density_per_m=3.912 / vis, height_m=130)
        for c in st["clouds"]:
            c["wind"] = [float(air.WIND[0]) * 1.4, float(air.WIND[1]) * 1.4]
        self.state = st
        self.sky_info = sky_blender.apply(sc, st, S.FRAMES, 1 - self.offset)
        sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Medium High Contrast"; sc.view_settings.exposure = .35
        cy = sc.cycles; cy.max_bounces, cy.diffuse_bounces, cy.glossy_bounces, cy.transmission_bounces, cy.transparent_max_bounces = 8, 2, 3, 6, 24
        cy.sample_clamp_indirect, cy.caustics_reflective, cy.caustics_refractive = 6, False, False
        cy.use_light_tree = True

    # ------------------------------------------------------------ ground
    def road(self):
        import road_build
        self.road_obs = road_build.build_road(self.line, self.quality, (-120, self.line.length + 900), collection=self.col, state="damp")
        road_build.set_state(wet=.62)

    def land(self):
        import terrain as T, water as W
        q = self.quality
        self.near = T.Terrain(L_.near_field(self.line), "lava", 11, loop=self.line)
        import terrain_mat
        terrain_mat.LOOK["lava"].update(moss=(.205, .222, .098), rock=(.034, .034, .036), sand=(.020, .020, .022), grass=(.17, .155, .07))
        self.near.p.update(moss=1.05, bare=.45, grass=.3)
        self.near.fit_to_route(self.line, 55); self.near.carve_surface(self.line); self.near.add_snow(.9, 560, 160, 200)
        W.wetness(self.near, L.SEA, 1.7)
        self.near.build(self.col, "P992_Ice_Land", q, band=1500, laps=(-1, 2))
        self.near.ground_cover(self.col, "P992_Ice_Cover", width=17, stones=5, grass=16, laps=(-1, 1))
        self.far = self.near.far_ring(self.col, "P992_Ice_Far", L_.far_field(), 1500, (-1, 2))
        self.far.animation_data_clear()

    def sea(self):
        import water as W
        w = W.ocean(land=self.near, band=9000, laps=(-1, 6), quality=self.quality, wind=9, wind_deg=math.degrees(math.atan2(air.WIND[1], air.WIND[0])), seed=3)
        o = w.build(self.col, "P992_Ice_Sea"); self.water.append((w, o))

    def surf(self):
        import surf
        self.breakers = surf.Breakers(self.col, self.near, self.at, (1, 2), self.step)

    def glacier(self):
        v, F, at = L_.glacier_mesh()
        me = bpy.data.meshes.new("P992_Ice_Glacier"); me.from_pydata(v.tolist(), [], F.tolist()); me.polygons.foreach_set("use_smooth", np.ones(len(F), bool))
        for k, a in at.items():
            me.attributes.new(k, "FLOAT", "POINT").data.foreach_set("value", a.astype("f"))
        m = bpy.data.materials.new("P992_Ice_GlacierIce"); m.use_nodes = True; t = m.node_tree; N = air.Nodes(t); b = t.nodes["Principled BSDF"]
        A = lambda k: N.new("Attribute", 2, props=dict(attribute_name=k)); mix = lambda f, a, c: N.new("MixRGB", 0, i0=f, i1=a, i2=c)
        geo = N.new("NewGeometry", 0); n = N.new("TexNoise", 0, Vector=geo, Scale=.02, Detail=7.0, Roughness=.62)
        c = mix(N.step(.35, .7, n), (.50, .62, .70, 1), (.72, .78, .82, 1)); c = mix(A("blue"), c, (.10, .34, .52, 1)); c = mix(A("high"), c, (.82, .85, .88, 1))
        c = mix(N.m("MULTIPLY", A("dirt"), N.step(.25, .65, n), clamp=True), c, (.055, .052, .050, 1))
        t.links.new(c, b.inputs["Base Color"]); b.inputs["Roughness"].default_value = .55
        bump = N.new("Bump", 0, Height=n, Distance=14.0, Strength=.8); t.links.new(bump, b.inputs["Normal"])
        me.materials.append(m); self.ice = bpy.data.objects.new("P992_Ice_Glacier", me); self.col.objects.link(self.ice)

    # ------------------------------------------------------------ rock
    def _lap(self, ob, laps=(-1, 0, 1, 2)):
        out = [ob]
        for k in laps:
            if k:
                c = bpy.data.objects.new(f"{ob.name}_l{k}", ob.data); c.matrix_world = ob.matrix_world.copy(); c.location = ob.location + type(ob.location)(self.step * k); self.col.objects.link(c); out.append(c)
        return out

    def at(self, s, u, dz=0.0):
        """World point at station s and offset u from the road centre, on the road plane."""
        f = self.line.frame(np.atleast_1d(np.asarray(s, float))); yaw = np.asarray(f["yaw"]); p = np.asarray(f["pos"], float).reshape(-1, 3)
        u = np.broadcast_to(np.asarray(u, float), yaw.shape)
        return np.c_[p[:, 0] + np.cos(yaw) * u, p[:, 1] + np.sin(yaw) * u, p[:, 2] + dz]

    def columns(self):
        """Columnar basalt in the cut and around the tunnel mouth."""
        import terrain as T
        m = L.MOUTH; md = []
        for side in (-1, 1):
            s = np.linspace(m - 34, m + 4, 6); q = self.at(s, side * np.array([13.5, 12.2, 11, 10.2, 9.6, 9.2])); q = q if side < 0 else q[::-1]
            md.append(T.basalt_columns(q[:, :2], height=9.5, depth=5, radius=.48, base_z=float(q[:, 2].mean()) - 1.0, seed=20 + side, broken=.8))
            u = np.linspace(8.0, 62, 5) * side; q = self.at(np.full(5, m + 2.0), np.sort(u))
            md.append(T.basalt_columns(q[:, :2], height=21, depth=7, radius=.62, base_z=float(q[:, 2].mean()) - 1.5, seed=30 + side, broken=.6))
        o = T.merge(md).build(self.col, "P992_Ice_Columns", T.material("lava")); self._lap(o)

    def stacks(self):
        """Sea stacks off the headland and beyond the surf."""
        import terrain as T
        md = []
        for i, (s, u, h, r) in enumerate(((760, 330, 46, 17), (800, 372, 31, 11), (700, 420, 22, 9), (1010, 290, 27, 13))):
            c = self.at(s, u)[0]; a = np.linspace(0, 2 * np.pi, 13)[:-1]; rng = np.random.default_rng(60 + i); k = r * rng.uniform(.72, 1.2, 12)
            p = np.c_[c[0] + np.cos(a) * k * 1.25, c[1] + np.sin(a) * k]
            md.append(T.cliff(p, height=h, base_z=-3.0, seed=70 + i, style="lava", cell=1.3, strata=.35, joints=.9, overhang=.1, lean_deg=13, closed=True, top_blend=9))
        self._lap(T.merge(md).build(self.col, "P992_Ice_Stacks", T.material("lava")))

    def rocks(self):
        g = (.30, .29, .28)
        self.near.scans(self.col, "P992_Ice_RockRoad", ["rock_moss_set_01", "rock_moss_set_02"], per_100m=16, gap=2.5, width=26, size=(.35, 1.0), gain=(.55, .55, .48), laps=(-1, 1))
        self.near.scans(self.col, "P992_Ice_RockShore", ["coast_rocks_01", "boulder_01"], where="shore", per_100m=26, width=75, size=(.5, 1.5), gain=g, laps=(-1, 1))

    # ------------------------------------------------------------ life
    def farm(self):
        """A lone farm on the rising ground, 500 to 700 m off: house, barn and a few lamps that give the distance."""
        import buildings as B
        kit = B.Kit("icefarm", seed=9)
        spots = [("barn", 735, -405, dict(width=22, depth=11)), ("barn", 752, -440, dict(width=16, depth=9))]
        self.lamp_points = []
        for style, s, u, kw in spots:
            p = self.at(s, u)[0]; z = float(self.near.ground(p[0], p[1])); a = self.at(s - 260, 0)[0]
            self.near.pad(p[0], p[1], z, 1)
            kit.add(style, (p[0], p[1], z - .4), yaw=B.face(p[0], p[1], a[0], a[1]), lod=1, **kw)
            self.lamp_points += [p * [1, 1, 0] + [0, 0, z] + np.array(o) for o in ((-7, -9, 4.4), (6, -9, 3.1))]
        for o in kit.build(self.col).values():
            self._lap(o, (1, 2))
        m = bpy.data.materials.new("P992_Ice_FarmLamp"); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]
        b.inputs["Emission Color"].default_value = (1, .62, .28, 1); b.inputs["Emission Strength"].default_value = 26; b.inputs["Base Color"].default_value = (0, 0, 0, 1)
        import bmesh
        me = bpy.data.meshes.new("P992_Ice_FarmLamps"); bm = bmesh.new()
        for p in self.lamp_points:
            from mathutils import Matrix
            bmesh.ops.create_icosphere(bm, subdivisions=1, radius=.32, matrix=Matrix.Translation(p))
        bm.to_mesh(me); bm.free(); me.materials.append(m); o = bpy.data.objects.new("P992_Ice_FarmLamps", me); self.col.objects.link(o); self._lap(o, (1, 2))

    def vapour(self):
        h = np.array(self.sky_info["horizon_color"][:3], float); h = h / max(h.max(), 1e-6) * min(float(h.max()), .8)
        steam = air.vapour_material("P992_Ice_Steam", tuple(np.clip(h * 1.12 + .02, 0, 1)), "steam"); bank = air.vapour_material("P992_Ice_Bank", tuple(np.clip(h * .95, 0, 1)), "bank", 4.0)
        self.clocks += [steam, bank]; yaw = math.atan2(-self.step[0], self.step[1])
        for i, (s, u, w, t) in enumerate(((520, -330, 75, 62), (575, -372, 52, 44), (300, -520, 95, 80), (905, -260, 46, 40))):
            p = self.at(s, u)[0]; p[2] = float(self.near.ground(p[0], p[1])) - .5; o = air.card(f"P992_Ice_Steam{i}", self.col, steam, w, t, p, yaw); self._lap(o)
        for i, (s, u, w, t) in enumerate(((640, -560, 700, 26), (330, -760, 800, 34), (880, -900, 900, 40), (450, 420, 700, 20))):
            p = self.at(s, u)[0]; p[2] = max(0.0, float(self.near.ground(p[0], p[1]))) - 5; o = air.card(f"P992_Ice_Bank{i}", self.col, bank, w, t, p, yaw); self._lap(o)
        self.far_banks = []
        for i, (x, y, w, t) in enumerate(((-900, 2900, 3600, 60), (-300, 3300, 2600, 45))):
            o = air.card(f"P992_Ice_FarBank{i}", self.col, bank, w, t, (x, y, -10), yaw); self.far_banks.append((o, np.array(o.location)))

    def gulls(self):
        def path(s, u):
            """Along the waterline, u metres to sea."""
            w = np.mean([L_._per(L_.SHORE, s + d) for d in np.linspace(-70, 70, 15)], 0); p = self.at(s, w * .62 + u - 8); p[:, 2] = 3.0; return p
        self.flock = air.Flock(self.col, path)

    def traffic(self):
        import traffic
        lib = traffic.Library(collection=self.col, region="iceland", quality=self.quality); v = L.LENGTH / 60.0; u = float(np.ravel(self.line.lane_center("L1", 0.0))[0])
        for kind, t_pass, s_pass, paint in (("suv", 27.0, 400.0, (.10, .115, .13)), ("coach", 57.0, 845.0, (.55, .56, .55))):
            # one vehicle per two laps of road: after 60 s each has moved two laps relative to the car
            for k in (-1, 0, 1):
                o = lib.spawn(kind, name=f"P992_Ice_{kind}_{k + 1}", seed=5, lod=0, paint=paint, dirt=.6, wet=.5); o.set_lamps(head=1, tail=1)
                self.cars.append((o, s_pass + v * t_pass + 2 * k * L.LENGTH, v, u))

    # ------------------------------------------------------------ the car
    def car(self, track_dir):
        import apply, car_wet
        body, col = car.load("draft" if self.quality == "draft" else "final", track_dir)
        car_wet.apply(body, .45)
        self.info = apply.apply(track_dir, self.clip, frame0=1, running=1)
        self.cam = self.info["camera"]; self.cam.data.clip_end = 40000; self.body = body
        if self.clip != "loop":
            import links
            q = np.load(os.path.join(track_dir, "loop.npz")); self.enter_s = float(q["s"][np.argmin(np.abs(q["frame"] - S.ENTER))])
            links.build(self)

    # ------------------------------------------------------------ time
    def movers(self):
        return [o.root for o, *_ in self.cars] + ([self.flock.ob] if hasattr(self, "flock") else [])

    def frame(self, f):
        F = f + 1; t = (f + self.offset) / 30.0; tl = t % 60.0
        for o, s0, v, u in self.cars:
            for d in (-1, 0, 1):
                s = s0 - v * (t + d / 30.0); p = self.at(s, u)[0]; fr = self.line.frame(np.array([s])); yaw = float(np.ravel(fr["yaw"])[0]); g = float(np.ravel(fr["grade"])[0])
                o.drive(F + d, tuple(p), yaw + math.pi, -(s - s0), pitch=-math.atan(g))
        if hasattr(self, "flock"):
            self.flock.update(F, t)
        self.sc.frame_set(F)
        for w, o in self.water:
            w.update(o, tl)
        if hasattr(self, "breakers"):
            self.breakers.update(tl)
        for m in self.clocks:
            m.node_tree.nodes["Clock"].outputs[0].default_value = tl / 60.0
        d = self.step * (t / 60.0)
        self.far.location = (d[0], d[1], 0)
        if hasattr(self, "ice"):
            self.ice.location = (d[0], d[1], 0)
        for o, p in getattr(self, "far_banks", []):
            o.location = p + [d[0], d[1], 0]
        bpy.context.view_layer.update()
