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
        for p in ("sea", "surf", "glacier", "columns", "portal", "film", "rocks", "farm", "vapour", "stacks"):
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
    def sky(self, when=S.WHEN, weather=S.WEATHER, seed=S.SEED, vis=20000.0):
        import sky, sky_blender
        sc = self.sc; st = sky.sky_state("iceland", when, weather, seed, L.NORTH_DEG)
        st["fog"].update(visibility_m=vis, density_per_m=3.912 / vis, height_m=130)
        for c in st["clouds"]:
            c["wind"] = [float(air.WIND[0]) * 1.4, float(air.WIND[1]) * 1.4]
        self.state = st
        self.sky_info = sky_blender.apply(sc, st, S.FRAMES, 1 - self.offset)
        # the haze group takes the colour of the low sky; the sea fog is a little cooler than that
        t = self.sky_info["haze"]; em = next(n for n in t.nodes if n.type == "EMISSION"); src = em.inputs[0].links[0].from_socket
        k = t.nodes.new("ShaderNodeVectorMath"); k.operation = "MULTIPLY"; k.inputs[1].default_value = (.84, .95, 1.10); t.links.new(src, k.inputs[0]); t.links.new(k.outputs[0], em.inputs[0])
        sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Medium High Contrast"; sc.view_settings.exposure = .05
        cy = sc.cycles; cy.max_bounces, cy.diffuse_bounces, cy.glossy_bounces, cy.transmission_bounces, cy.transparent_max_bounces = 8, 2, 3, 6, 24
        cy.sample_clamp_indirect, cy.caustics_reflective, cy.caustics_refractive = 6, False, False
        cy.use_light_tree = True

    # ------------------------------------------------------------ ground
    def road(self):
        import road_build
        self.road_obs = road_build.build_road(self.line, self.quality, (-120, self.line.length + 900), collection=self.col, state="damp")
        road_build.set_state(wet=.8)

    def land(self):
        import terrain as T, water as W
        q = self.quality
        self.near = T.Terrain(L_.near_field(self.line), "lava", 11, loop=self.line)
        import terrain_mat
        terrain_mat.LOOK["lava"].update(moss=(.205, .222, .098), rock=(.034, .034, .036), sand=(.020, .020, .022), grass=(.17, .155, .07))
        self.near.p.update(moss=1.05, bare=.45, grass=.3, waves=(20, 9, 3, 1), fac=.2)
        self.near.fit_to_route(self.line, 55); self.near.carve_surface(self.line); self.near.add_snow(.9, 560, 160, 200)
        W.wetness(self.near, L.SEA, 1.7)
        self.near.build(self.col, "P992_Ice_Land", q, band=1500, laps=(-1, 2))
        self.near.ground_cover(self.col, "P992_Ice_Cover", width=17, stones=5, grass=16, laps=(-1, 1))
        self._steady_random()
        self.far = self.near.far_ring(self.col, "P992_Ice_Far", L_.far_field(), 1500, (-1, 2))
        self.far.animation_data_clear()

    def _steady_random(self):
        """Plants and stones take their tint from Object Info > Random, which differs between lap copies. Use a hash of the place in the lap."""
        st = self.step[:2]; lap = float(np.hypot(*st)); e = st / lap
        for m in bpy.data.materials:
            t = m.node_tree
            for n in [n for n in (t.nodes if t else []) if n.type == "OBJECT_INFO" and n.outputs["Random"].links]:
                N = air.Nodes(t); loc = n.outputs["Location"]
                a = N.m("FRACT", N.new("VectorMath", 1, props=dict(operation="DOT_PRODUCT"), i0=loc, i1=(e[0] / lap, e[1] / lap, 0))); b = N.new("VectorMath", 1, props=dict(operation="DOT_PRODUCT"), i0=loc, i1=(-e[1], e[0], 0))
                r = N.new("TexWhiteNoise", 0, Vector=N.new("CombineXYZ", 0, i0=N.m("ROUND", N.m("MULTIPLY", a, lap * 4)), i1=N.m("ROUND", N.m("MULTIPLY", b, 4.0)), i2=0.0))
                for l in list(n.outputs["Random"].links):
                    t.links.new(r, l.to_socket)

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
            for i, (u0, u1, back, high) in enumerate(((7.4, 13, 2.0, 10.6), (12.4, 21, .6, 14.6), (20, 33, 2.8, 12.2), (32, 47, 1.2, 14.8), (46, 63, 3.2, 12.8))):
                u = np.sort(np.linspace(u0, u1, 3) * side); q = self.at(np.array([m + back, m + back - .8, m + back + .3]), u)
                md.append(T.basalt_columns(q[:, :2], height=high + side * .7, depth=7, radius=(.62, .5, .7, .56, .66)[i], base_z=float(q[:, 2].mean()) - 1.5, seed=30 + side + 7 * i, broken=.75))
        self._headwall(m)
        q = self.at(np.full(5, m + 3.2), np.linspace(-10, 10, 5)); c = T.basalt_columns(q[:, :2], height=4.2, depth=7, radius=.62, base_z=float(q[:, 2].mean()) + 8.4, seed=41, broken=.7); md.append(c)
        md = T.merge(md); from terrain_core import fbm, smooth
        g = smooth(.55, .85, md.normals()[:, 2]) * smooth(-.25, .15, fbm(md.verts[:, 0] / 3, md.verts[:, 1] / 3, 3, seed=17)); md.attrs.update(rock=1 - g, moss=g)
        o = md.build(self.col, "P992_Ice_Columns", T.material("lava")); self._lap(o)

    def _headwall(self, m):
        """Rough rock face behind the hood, cut to the hood's own outline, so that no sky shows between concrete and cliff."""
        from terrain_core import fbm
        import terrain as T
        from scipy_free import hull
        c = self.at(m, 0)[0]; f = self.line.frame(np.array([m])); yaw = float(np.ravel(f["yaw"])[0]); r = np.array([math.cos(yaw), math.sin(yaw), 0]); d = np.array([-math.sin(yaw), math.cos(yaw), 0]); pts = []
        bpy.context.view_layer.update()
        for n, o in self.road_obs.items():
            if o.type == "MESH" and "_Tunnel_" in n and not n.endswith(("_t1", "_t2")):
                v = np.empty(len(o.data.vertices) * 3, "f"); o.data.vertices.foreach_get("co", v); M = np.array(o.matrix_world); v = v.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3] - c
                k = (v @ d > -20) & (v @ d < 4) & (np.abs(v @ r) < 12); pts.append(np.c_[v[k] @ r, v[k, 2]])
        P = hull(np.concatenate(pts)) if pts and sum(map(len, pts)) else np.array([(-5.5, -1), (5.5, -1), (5.5, 4), (3, 7.4), (-3, 7.4), (-5.5, 4)]); mid = P.mean(0); P = mid + (P - mid) * .97
        self.hood = P; u = np.arange(-15, 15.1, .4); z = np.arange(-1.5, 10.6, .4); U, Z = np.meshgrid(u, z, indexing="ij"); a, b = P, np.roll(P, -1, 0)
        inside = np.all([(b[i, 0] - a[i, 0]) * (Z - a[i, 1]) - (b[i, 1] - a[i, 1]) * (U - a[i, 0]) > 0 for i in range(len(P))], 0)
        y = 3.0 + .9 * fbm(U / 2.2, Z / 5, 4, seed=5) + .5 * fbm(U / .7, Z / 2.5, 3, seed=6); V = c + U[..., None] * r + y[..., None] * d + Z[..., None] * np.array([0, 0, 1.0])
        n = len(z); i, j = np.meshgrid(np.arange(len(u) - 1), np.arange(n - 1), indexing="ij"); q = (i * n + j).ravel(); I = inside.ravel(); F = np.c_[q, q + n, q + n + 1, q + 1]; F = F[~I[F].all(1)]
        me = T.MeshData(V.reshape(-1, 3), [F], {"rock": np.ones(U.size)}); self._lap(me.build(self.col, "P992_Ice_Headwall", T.material("lava")))

    def portal(self):
        """Sets the mouth into the place: fallen columns at the foot of the cliff, dry-stone wing walls, weathered concrete with moss."""
        import terrain as T
        r = np.random.default_rng(77); m = L.MOUTH; lava = T.material("lava")
        n = 520; u = r.choice([-1, 1], n) * (7.6 + 40 * r.uniform(0, 1, n) ** 1.5); s = m + 1.2 - 9 * r.uniform(0, 1, n) ** 1.9; p = self.at(s, u); p[:, 2] = self.near.height(p[:, 0], p[:, 1]) - .06 + .9 * np.clip(1 - (m + 1.2 - s) / 3.5, 0, 1)
        fallen = T.boulder_set(8, 41, 3, 1.0)
        obs = list(T.instance(fallen, p[:430], self.col, "P992_Ice_Scree", scale=(.12, .55), seed=3, material=lava)); obs += list(T.instance(fallen, p[430:], self.col, "P992_Ice_Fallen", scale=(.6, 1.5), seed=4, material=lava))
        w = []
        for side in (-1, 1):                                          # wing walls: courses of rough basalt, rising towards the hood
            for k in range(8):
                x = np.arange(m - 30 + k * 3.4, m + .4, .43) + r.uniform(-.06, .06); q = self.at(x, side * (6.75 + .05 * k + r.uniform(-.05, .05, len(x)))); q[:, 2] += -.45 + .30 * k; w.append(q)
        obs += list(T.instance(T.boulder_set(7, 52, 3, .95), np.concatenate(w), self.col, "P992_Ice_Wing", scale=(.40, .56), seed=5, material=lava))
        for o in obs:
            self._lap(o, (-1, 1))
        self.weather_concrete(self.road_obs)

    def weather_concrete(self, obs):
        """Rust-brown run-off, soot and moss on the hood and lining concrete of the tunnels."""
        done = set()
        for n, o in obs.items():
            if "_Tunnel_" not in n or o.type != "MESH":
                continue
            for mt in o.data.materials:
                t = mt and mt.node_tree
                if not t or mt.name in done or "Concrete" not in mt.name or mt.get("p992_ice"):
                    continue
                done.add(mt.name); mt["p992_ice"] = 1; N = air.Nodes(t); b = next((k for k in t.nodes if k.type == "BSDF_PRINCIPLED"), None)
                if b is None:
                    continue
                i = b.inputs["Base Color"]; old = i.links[0].from_socket if i.links else tuple(i.default_value); v = N.new("Attribute", 1, props=dict(attribute_name="rc"))
                n1 = N.new("TexNoise", 0, Vector=v, Scale=1.6, Detail=6.0, Roughness=.65); n2 = N.new("TexNoise", 0, Vector=v, Scale=.45, Detail=4.0); up = N.new("SeparateXYZ", 2, i0=N.new("NewGeometry", 1))
                c = N.new("MixRGB", 0, props=dict(blend_type="MULTIPLY"), i0=N.step(.38, .66, n1), i1=old, i2=(.36, .33, .30, 1))
                moss = N.m("MULTIPLY", N.step(.15, .8, up), N.step(.42, .60, n2)); t.links.new(N.new("MixRGB", 0, i0=moss, i1=c, i2=(.085, .095, .040, 1)), i)

    def film(self):
        """Thin standing water left in the wheel tracks and hollows of the old asphalt, over the damp road. Outside the tunnel only."""
        n = 594; s = np.arange(n + 1) * (L.LENGTH / n); u = np.linspace(-3.25, 3.25, 14); m = len(u)
        S_, U = np.repeat(s, m), np.tile(u, n + 1); P = np.array(self.line.point(S_, U)).reshape(-1, 3); P[:, 2] += .004
        i = (np.arange(n)[:, None] * m + np.arange(m - 1)).ravel(); F = np.c_[i, i + 1, i + 1 + m, i + m]; mid = S_[F].mean(1); F = F[(mid < L.MOUTH + 34) | (mid > L.TUNNEL_END - 30)]
        me = bpy.data.meshes.new("P992_Ice_Film"); me.from_pydata(P.tolist(), [], F.tolist()); me.polygons.foreach_set("use_smooth", np.ones(len(F), bool))
        inn = np.maximum(0, np.minimum(S_ - L.MOUTH, L.TUNNEL_END - S_)); dry = np.clip(inn / 30, 0, 1)
        rut = sum(np.exp(-((np.abs(U - c) - .78) / .30) ** 2) for c in (-1.65, 1.65)); edge = np.clip((np.abs(U) - 2.7) / .5, 0, 1); me.attributes.new("low", "FLOAT", "POINT").data.foreach_set("value", (rut * (.8 + 1.5 * np.clip(inn / 4, 0, 1) * (1 - dry)) + edge * .75 * (1 - np.clip(inn / 5, 0, 1)) - 4.5 * dry - 1.1 * np.clip(inn / 6, 0, 1)).astype("f"))
        a = S_ / L.LENGTH * 2 * np.pi; R = L.LENGTH / (2 * np.pi); me.attributes.new("rc", "FLOAT_VECTOR", "POINT").data.foreach_set("vector", np.c_[(R + U) * np.cos(a + .3), (R + U) * np.sin(a + .3), U * 0 + 3.3].astype("f").ravel())
        mt = bpy.data.materials.new("P992_Ice_Film"); mt.use_nodes = True; t = mt.node_tree; N = air.Nodes(t); b = t.nodes["Principled BSDF"]
        vec = N.new("Attribute", 1, props=dict(attribute_name="rc")); low = N.new("Attribute", 2, props=dict(attribute_name="low"))
        big = N.new("TexNoise", 0, Vector=vec, Scale=.16, Detail=3.0, Roughness=.55); fine = N.new("TexNoise", 0, Vector=vec, Scale=2.6, Detail=5.0, Roughness=.65); grit = N.new("TexNoise", 0, Vector=vec, Scale=60.0, Detail=2.0)
        lev = N.m("ADD", N.m("ADD", N.m("MULTIPLY", big, 1.7), N.m("MULTIPLY", fine, .55)), N.m("ADD", N.m("MULTIPLY", low, .30), N.m("MULTIPLY", grit, .22)))
        al = N.m("MULTIPLY", N.step(1.34, 1.72, lev), .72); t.links.new(al, b.inputs["Alpha"]); b.inputs["Base Color"].default_value = (.012, .013, .015, 1); b.inputs["Roughness"].default_value = .06; b.inputs["IOR"].default_value = 1.33
        t.links.new(N.new("Bump", 0, Height=N.new("TexNoise", 0, Vector=vec, Scale=5.0, Detail=2.0), Distance=.004, Strength=.25), b.inputs["Normal"])
        me.materials.append(mt); o = bpy.data.objects.new("P992_Ice_Film", me); self.col.objects.link(o); o.visible_shadow = False; self._lap(o, (-1, 1))

    def stacks(self):
        """Sea stacks off the headland and beyond the surf."""
        import terrain as T
        md = []
        for i, (s, u, h, r) in enumerate(((760, 330, 47, 21), (806, 385, 29, 17), (690, 440, 17, 13), (1010, 300, 25, 17))):
            c = self.at(s, u)[0]; a = np.linspace(0, 2 * np.pi, 13)[:-1]; rng = np.random.default_rng(60 + i); k = r * rng.uniform(.72, 1.2, 12)
            p = np.c_[c[0] + np.cos(a) * k * 1.25, c[1] + np.sin(a) * k]
            md.append(T.cliff(p, height=h, base_z=-3.0, seed=70 + i, style="lava", cell=1.3, strata=.2, joints=.8, overhang=.0, lean_deg=17, closed=True, top_blend=9))
        self._lap(T.merge(md).build(self.col, "P992_Ice_Stacks", T.material("lava")))

    def rocks(self):
        g = (.30, .29, .28)
        self.near.scans(self.col, "P992_Ice_RockRoad", ["rock_moss_set_01", "rock_moss_set_02"], per_100m=20, gap=3.0, width=30, size=(.3, .85), gain=(.55, .55, .48), laps=(-1, 1))
        self.near.scans(self.col, "P992_Ice_RockShore", ["coast_rocks_01", "boulder_01"], where="shore", per_100m=22, width=75, size=(.10, .34), gain=g, laps=(-1, 1))

    # ------------------------------------------------------------ life
    def farm(self):
        """A lone farm on the rising ground, 500 to 700 m off: house, barn and a few lamps that give the distance."""
        import buildings as B
        kit = B.Kit("icefarm", seed=9)
        spots = [("barn", 868, -118, dict(width=19, depth=9)), ("barn", 893, -152, dict(width=13, depth=8))]
        self.lamp_points = []
        for style, s, u, kw in spots:
            p = self.at(s, u)[0]; z = float(self.near.ground(p[0], p[1])); a = self.at(s - 260, 0)[0]
            self.near.pad(p[0], p[1], z, 1)
            kit.add(style, (p[0], p[1], z - .9), yaw=B.face(p[0], p[1], a[0], a[1]), lod=1, **kw)
            self.lamp_points += [p * [1, 1, 0] + [0, 0, z] + np.array(o) for o in ((-7, -9, 4.4), (6, -9, 3.1))]
        for o in kit.build(self.col).values():
            self._lap(o, (1, 2))
        m = bpy.data.materials.new("P992_Ice_FarmLamp"); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]
        b.inputs["Emission Color"].default_value = (1, .62, .28, 1); b.inputs["Emission Strength"].default_value = 70; b.inputs["Base Color"].default_value = (0, 0, 0, 1)
        import bmesh
        me = bpy.data.meshes.new("P992_Ice_FarmLamps"); bm = bmesh.new()
        for p in self.lamp_points:
            from mathutils import Matrix
            bmesh.ops.create_icosphere(bm, subdivisions=1, radius=.32, matrix=Matrix.Translation(p))
        bm.to_mesh(me); bm.free(); me.materials.append(m); o = bpy.data.objects.new("P992_Ice_FarmLamps", me); self.col.objects.link(o); self._lap(o, (1, 2))

    def vapour(self):
        steam = air.vapour_material("P992_Ice_Steam", (.52, .50, .53), "steam"); bank = air.vapour_material("P992_Ice_Bank", (.40, .385, .41), "bank", 4.0)
        self.clocks += [steam, bank]; yaw = math.atan2(-self.step[0], self.step[1])
        for i, (s, u, w, t) in enumerate(((840, -235, 105, 80), (905, -330, 80, 62), (560, -460, 110, 90), (380, -330, 70, 60))):
            p = self.at(s, u)[0]; p[2] = float(self.near.ground(p[0], p[1])) - .5; o = air.card(f"P992_Ice_Steam{i}", self.col, steam, w, t, p, yaw); self._lap(o)
        for i, (s, u, w, t) in enumerate(((790, -330, 520, 15), (910, -420, 640, 24), (600, -560, 700, 20), (872, -245, 400, 8))):
            p = self.at(s, u)[0]; p[2] = max(0.0, float(self.near.ground(p[0], p[1]))) - 1.5; o = air.card(f"P992_Ice_Bank{i}", self.col, bank, w, t, p, yaw); self._lap(o)
        self.far_banks = []
        for i, (x, y, w, t) in enumerate(((-1100, 2950, 3400, 300), (650, 3150, 3000, 210), (-300, 3900, 2600, 330))):
            o = air.card(f"P992_Ice_FarBank{i}", self.col, bank, w, t, (x, y, -10), yaw); self.far_banks.append((o, np.array(o.location)))

    def gulls(self):
        def path(s, u):
            """Along the waterline, u metres to sea."""
            w = np.mean([L_._per(L_.SHORE, s + d) for d in np.linspace(-70, 70, 15)], 0); p = self.at(s, w * .62 + u - 8); p[:, 2] = 3.0; return p
        self.flock = air.Flock(self.col, path, lap=self.line.length)

    def traffic(self):
        import traffic
        lib = traffic.Library(collection=self.col, region="iceland", quality=self.quality); v = self.line.length / 60.0; u = float(np.ravel(self.line.lane_center("L1", 0.0))[0])
        for kind, t_pass, s_pass, paint in (("suv", 27.0, 400.0, (.10, .115, .13)), ("coach", 57.0, 845.0, (.55, .56, .55))):
            # one vehicle per two laps of road: after 60 s each has moved two laps relative to the car
            for k in (-1, 0, 1):
                o = lib.spawn(kind, name=f"P992_Ice_{kind}_{k + 1}", seed=5, lod=0, paint=paint, dirt=.6, wet=.5); o.set_lamps(head=1, tail=1)
                self.cars.append((o, s_pass + v * t_pass + 2 * k * self.line.length, v, u))

    # ------------------------------------------------------------ the car
    def car(self, track_dir):
        import apply, car_wet
        body, col = car.load("draft" if self.quality == "draft" else "final", track_dir)
        car_wet.apply(body, .45)
        self.info = apply.apply(track_dir, self.clip, frame0=1, running=1)
        self.cam = self.info["camera"]; self.cam.data.clip_end = 40000; self.body = body
        q = np.load(os.path.join(track_dir, "loop.npz")); cam = q["s"] - 6.8          # frames at which the camera passes the two mouths
        self.inside = [float(np.interp(v, cam, q["frame"])) for v in (L.MOUTH, L.TUNNEL_END)]
        if self.clip != "loop":
            import links
            self.enter_s = float(q["s"][np.argmin(np.abs(q["frame"] - S.ENTER))])
            links.build(self)

    # ------------------------------------------------------------ time
    def movers(self):
        return [o.root for o, *_ in self.cars] + ([self.flock.ob] if hasattr(self, "flock") else [])

    def adapt(self, f):
        """Extra stops while the eyes are inside a tunnel: opens over about 1.2 s after the mouth, closes a little before the light returns.
        The shared dark join itself is always shown at the outdoor setting, so departure and arrival meet."""
        ss = lambda a, b, x: (lambda q: q * q * (3 - 2 * q))(min(1.0, max(0.0, (x - a) / (b - a))))
        if self.clip == "departure":
            return .55 * ss(20, 125, f) * (1 - ss(285, 345, f)) + .85 * ss(178, 222, f) * (1 - ss(285, 345, f))
        if self.clip == "arrival":
            return 1.4 * ss(15, 70, f) * (1 - ss(130, 186, f))
        q = f % 1800; return (.55 * ss(20, 125, q) + .85 * ss(self.inside[0] - 4, self.inside[0] + 38, q)) * (1 - ss(self.inside[1] - 45, self.inside[1] + 6, q))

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
        if hasattr(self, "veil"):
            x = min(1.0, max(0.0, (f - 6) / 60.0)); self.veil.node_tree.nodes["Veil"].outputs[0].default_value = 1 - x * x * (3 - 2 * x); self.veil_ob.hide_render = x >= 1
        self.sc.view_settings.exposure = .05 + self.adapt(f)
        d = self.step * (t / 60.0)
        self.far.location = (d[0], d[1], 0)
        if hasattr(self, "ice"):
            self.ice.location = (d[0], d[1], 0)
        for o, p in getattr(self, "far_banks", []):
            o.location = p + [d[0], d[1], 0]
        bpy.context.view_layer.update()
