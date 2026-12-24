"""Everything built by hand in the Norway lap: cabins, quay, crane, racks, lamps, boats and the wake. Placed by station and side."""
import math, random
import bpy
import numpy as np
from mathutils import Matrix, Vector
import layout as P
import buildings as B

WARM, WARMER = (1., .56, .24), (1., .47, .17)
RED, OCHRE, WHITE = (.27, .028, .019), (.44, .245, .052), (.55, .53, .48)
# station, metres left of the middle line (negative = land side), width, depth, stilts, seed, lit, style, colour. Rorbuer stand on poles over the water along the road.
CABINS = [(651, 20, 6.2, 8.6, 3.1, 3, 1.5, "rorbu", RED), (665, 20.5, 6.0, 8.8, 3.1, 4, 1.5, "rorbu", OCHRE), (679, 20, 6.6, 9.0, 3.1, 5, 1.4, "rorbu", RED), (694, 20.5, 6.0, 8.8, 3.1, 16, 1.5, "rorbu", RED), (709, 20, 6.4, 9.2, 3.1, 17, 1.3, "rorbu", OCHRE), (724, 20.5, 6.2, 9.0, 3.1, 6, 1.4, "rorbu", RED),
          (657, 34, 6.0, 9.0, 3.0, 8, 1.5, "rorbu", RED), (672, 35, 6.4, 9.4, 3.0, 10, 1.4, "rorbu", RED), (701, 36, 6.2, 9.0, 3.0, 11, 1.5, "rorbu", OCHRE), (716, 37, 6.0, 8.6, 3.0, 18, 1.2, "rorbu", RED), (664, 49, 6.6, 9.6, 3.0, 19, 1.5, "rorbu", RED), (679, 51, 6.0, 9.0, 3.0, 20, 1.3, "rorbu", WHITE),
          (668, -16.5, 7.4, 10., .5, 7, 1.4, "farmhouse", OCHRE), (736, -17, 7.2, 10., .5, 9, 1.2, "farmhouse", RED), (768, 28, 6.4, 9.0, .5, 21, 1.3, "farmhouse", WHITE),
          (548, -96, 6.2, 9., 2.6, 13, 1.4, "rorbu", RED), (566, -106, 6.0, 8.6, 2.6, 14, 1.2, "rorbu", RED), (588, -101, 6.6, 9.4, 2.6, 15, 1.4, "rorbu", OCHRE)]
LAMPS = [(640, 7.6), (686, 7.6), (732, 7.6), (778, 7.6), (650, 14.6), (672, 14.6), (701, 14.6), (725, 14.6), (688, 32), (688, 47), (686, 62), (548, -84), (580, -88)]
BAKERY = (702, -17.5)


def at(surf, s, left):
    f = surf.frame(s); p, r = np.asarray(f["pos"], float).ravel(), np.asarray(f["right"], float).ravel()
    return p[0] - r[0] * left, p[1] - r[1] * left, float(np.squeeze(f["yaw"]))


def mat(name, col, rough=.7, metal=0., emit=0., noise=0., snow=False):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name); m.use_nodes = True; t = m.node_tree; b = t.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*col, 1); b.inputs["Roughness"].default_value = rough; b.inputs["Metallic"].default_value = metal
    if emit:
        b.inputs["Emission Color"].default_value = (*col, 1); b.inputs["Emission Strength"].default_value = emit
    if noise or snow:
        tc = t.nodes.new("ShaderNodeTexCoord"); n = t.nodes.new("ShaderNodeTexNoise"); mp = t.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (7, 7, 1.3); t.links.new(tc.outputs["Object"], mp.inputs[0]); t.links.new(mp.outputs[0], n.inputs["Vector"])
        n.inputs["Detail"].default_value = 6
        r = t.nodes.new("ShaderNodeMapRange"); r.inputs[3].default_value, r.inputs[4].default_value = 1 - noise, 1 + noise; t.links.new(n.outputs[0], r.inputs[0])
        x = t.nodes.new("ShaderNodeVectorMath"); x.operation = "SCALE"; x.inputs[0].default_value = col; t.links.new(r.outputs[0], x.inputs["Scale"]); out = x.outputs[0]
        if snow:
            g = t.nodes.new("ShaderNodeNewGeometry"); z = t.nodes.new("ShaderNodeSeparateXYZ"); t.links.new(g.outputs["Normal"], z.inputs[0])
            q = t.nodes.new("ShaderNodeMapRange"); q.inputs[1].default_value, q.inputs[2].default_value = .55, .8; t.links.new(z.outputs[2], q.inputs[0])
            k = t.nodes.new("ShaderNodeMix"); k.data_type = "RGBA"; k.inputs[7].default_value = (.72, .76, .82, 1); t.links.new(q.outputs[0], k.inputs[0]); t.links.new(out, k.inputs[6]); out = k.outputs[2]
        t.links.new(out, b.inputs["Base Color"])
    return m


class Beams:
    """Square timbers between points, bevelled by a modifier-free chamfer: 8-sided section."""

    def __init__(self):
        self.V, self.F = [], []

    def add(self, a, b, w=.12, h=None):
        a, b, h = Vector(a), Vector(b), h or w; d = (b - a).normalized(); up = Vector((0, 0, 1)) if abs(d.z) < .95 else Vector((0, 1, 0))
        x = d.cross(up).normalized(); y = x.cross(d); c = .16 * min(w, h); n = len(self.V)
        sec = [(w / 2 - c, h / 2), (w / 2, h / 2 - c), (w / 2, -h / 2 + c), (w / 2 - c, -h / 2), (-w / 2 + c, -h / 2), (-w / 2, -h / 2 + c), (-w / 2, h / 2 - c), (-w / 2 + c, h / 2)]
        for p in (a, b):
            self.V += [tuple(p + x * i + y * j) for i, j in sec]
        self.F += [(n + i, n + (i + 1) % 8, n + 8 + (i + 1) % 8, n + 8 + i) for i in range(8)] + [tuple(range(n + 7, n - 1, -1)), tuple(range(n + 8, n + 16))]

    def obj(self, name, col, m):
        me = bpy.data.meshes.new(name); me.from_pydata(self.V, [], self.F); me.materials.append(m); o = bpy.data.objects.new(name, me); col.objects.link(o); return o


def quay(surf, col, rnd):
    wood = mat("NOR_Timber", (.10, .085, .068), .85, noise=.6, snow=True); out = []
    for s0, w0, s1, w1, wide in ((642, 14.6, 734, 14.6, 2.6), (687, 15, 687, 58, 2.6), (656, 27, 718, 28, 1.8), (676, 62, 700, 62, 7.0)):
        a, b = Vector((*at(surf, s0, w0)[:2], 0)), Vector((*at(surf, s1, w1)[:2], 0)); d = (b - a).normalized(); n = Vector((-d.y, d.x, 0)); L = (b - a).length; g = Beams()
        for i in range(int(L / .22)):
            p = a + d * (i * .22 + .1) + Vector((0, 0, 1.75 + rnd.uniform(-.008, .008))); g.add(p - n * wide / 2, p + n * (wide / 2 + rnd.uniform(-.04, .05)), .19, .05)
        for e in (-.45, 0, .45):
            g.add(a + n * wide * e + Vector((0, 0, 1.6)), b + n * wide * e + Vector((0, 0, 1.6)), .2, .24)
        for i in range(int(L / 3) + 1):
            for e in (-.45, .45):
                p = a + d * min(i * 3, L) + n * wide * e; g.add(p + Vector((0, 0, -4)), p + Vector((0, 0, 2.5 if i % 2 else 1.7)), .26)
        out.append(g.obj(f"NOR_Quay_{s0}", col, wood))
    for j, (s, w) in enumerate(((752, 17), (756, 25), (776, 17))):                       # stockfish drying racks, empty in December
        x, y, yaw = at(surf, s, w); g = Beams(); z = 1.4
        for i in range(6):
            for e in (-1, 1):
                g.add((e * 2.3, i * 2.6, z - .6), (-e * .22, i * 2.6, z + 4.7), .13)
        for h in (1.6, 2.6, 3.6, 4.4):
            for e in (-1, 1):
                k = 2.3 * (1 - (h + .6) / 5.3) + .1; g.add((e * k, -.6, z + h), (e * k, 13.6, z + h), .10)
        o = g.obj(f"NOR_Rack_{j}", col, wood); o.location = (x, y, 0); o.rotation_euler.z = yaw + .2 * j; out.append(o)
    return out


def edge_stones(surf, col, rnd):
    """Rough granite blocks along the sea edge, six shapes, each with its own cap of snow."""
    rock, snow = mat("NOR_EdgeStone", (.17, .168, .165), .85, noise=.45), mat("NOR_SnowCap", (.78, .82, .88), .6); kinds, out = [], []
    from terrain_core import perlin
    for k in range(6):
        n = 15; g = np.linspace(-1, 1, n); V, F, M = [], [], []; hx, hy, hz = rnd.uniform(.17, .25), rnd.uniform(.20, .32), rnd.uniform(.40, .56)
        for ax in range(3):
            for sg in (-1, 1):
                a, b = np.meshgrid(g, g, indexing="ij"); p = np.empty((n, n, 3)); p[..., ax] = sg; p[..., (ax + 1) % 3] = a; p[..., (ax + 2) % 3] = b
                q = p / (np.sum(np.abs(p) ** 3.4, -1, keepdims=True) ** (1 / 3.4)); q = q.reshape(-1, 3); cut = np.random.default_rng(40 + k); nn = cut.normal(size=(15, 3)) * (1, 1, .55); nn /= np.linalg.norm(nn, axis=1, keepdims=True); of = cut.uniform(.74, 1.02, 15)
                q = q * np.minimum(1, np.min(of / np.maximum(q @ nn.T, 1e-3), 1))[:, None]
                q = q * (1 + .07 * perlin(q[:, 0] * 2.1 + 5 * k, q[:, 1] * 2.1 + q[:, 2] * 1.7, k) + .035 * perlin(q[:, 0] * 6 + q[:, 2] * 5, q[:, 1] * 6 - q[:, 2] * 4 + 9 * k, k + 9))[:, None]
                o = len(V); V += (q * (hx, hy, hz) * (1 - .34 * (q[:, 2:] + 1) / 2)).tolist(); i, j = np.meshgrid(np.arange(n - 1), np.arange(n - 1), indexing="ij"); c = (i * n + j).ravel() + o
                F += (np.c_[c, c + n, c + n + 1, c + 1] if sg > 0 else np.c_[c, c + 1, c + n + 1, c + n]).tolist(); M += [0] * len(c)
        a, b = np.meshgrid(g, g, indexing="ij"); e = np.clip(1.15 - (np.abs(a) ** 5 + np.abs(b) ** 5), 0, 1) ** .5; o = len(V)
        V += np.c_[(a * hx * .60).ravel(), (b * hy * .60).ravel(), (hz * .80 + (.13 + .02 * k) * e * (1 + .3 * perlin(a * 2 + k, b * 2, 4)) - .05).ravel()].tolist(); i, j = np.meshgrid(np.arange(n - 1), np.arange(n - 1), indexing="ij"); c = (i * n + j).ravel() + o
        F += np.c_[c, c + n, c + n + 1, c + 1].tolist(); M += [1] * len(c)
        me = bpy.data.meshes.new(f"NOR_EdgeStone_{k}"); me.from_pydata(V, [], F); me.materials.append(rock); me.materials.append(snow); me.polygons.foreach_set("material_index", M); me.polygons.foreach_set("use_smooth", [i > 0 for i in M]); kinds.append(me)
    for a, b in P.STONES:
        for s in np.arange(a, b, 3.7):
            if rnd.random() < .07:
                continue
            s = s + rnd.uniform(-.35, .35)
            w = 5.05 + rnd.uniform(-.07, .07); x, y, yaw = at(surf, s, w); z = float(surf.point(s, -w)[2])
            o = bpy.data.objects.new("NOR_Edge", rnd.choice(kinds)); o.location = (x, y, z + .24 + rnd.uniform(-.06, .05)); o.rotation_euler = (rnd.uniform(-.09, .09), rnd.uniform(-.10, .10), yaw + rnd.uniform(-.14, .14) + rnd.choice((0, math.pi))); col.objects.link(o); out.append(o)
    return out


def snow_banks(surf, col):
    """The ridge a plough leaves on both verges: lumpy, thrown outwards, dirty on the road side. Closes over the lap; absent on the bridge and in the tunnel."""
    from terrain_core import fbm, smooth
    m = mat("NOR_PloughSnow", (.60, .64, .70), .75, noise=.35); t = m.node_tree; b = t.nodes["Principled BSDF"]
    n = t.nodes.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value, n.inputs["Detail"].default_value = 9, 6; u = t.nodes.new("ShaderNodeBump"); u.inputs["Distance"].default_value = .05; tc = t.nodes.new("ShaderNodeTexCoord")
    t.links.new(tc.outputs["Object"], n.inputs["Vector"]); t.links.new(n.outputs[0], u.inputs["Height"]); t.links.new(u.outputs[0], b.inputs["Normal"])
    base = b.inputs["Base Color"].links[0].from_socket; da = t.nodes.new("ShaderNodeAttribute"); da.attribute_name = "dirt"; g = t.nodes.new("ShaderNodeTexNoise"); g.inputs["Scale"].default_value, g.inputs["Detail"].default_value = 26, 5; t.links.new(tc.outputs["Object"], g.inputs["Vector"]); q = t.nodes.new("ShaderNodeMath"); q.operation = "MULTIPLY_ADD"; q.inputs[1].default_value = .75; t.links.new(da.outputs[2], q.inputs[0]); t.links.new(g.outputs[0], q.inputs[2])
    r = t.nodes.new("ShaderNodeMapRange"); r.inputs[1].default_value, r.inputs[2].default_value, r.inputs[4].default_value = .62, 1.35, .86; t.links.new(q.outputs[0], r.inputs[0]); mx = t.nodes.new("ShaderNodeMix"); mx.data_type = "RGBA"; mx.inputs[7].default_value = (.105, .092, .078, 1); t.links.new(r.outputs[0], mx.inputs[0]); t.links.new(base, mx.inputs[6]); t.links.new(mx.outputs[2], b.inputs["Base Color"])      # grit and salt grime the plough throws up
    L = surf.length; ns = int(L / .22); s = np.linspace(0, L, ns + 1); R = L / 2 / np.pi; out = []; c, d = R * np.cos(s / R), R * np.sin(s / R)
    on = lambda a, b_: smooth(a - 3, a + 4, s) * smooth(b_ + 3, b_ - 4, s)
    clear = (1 - on(P.M0 - 3, P.M1 + 3)) * (1 - on(P.BR[0] - 2, P.BR[1] + 2))
    for sd in (1, -1):
        q = np.linspace(0, 1, 19) ** 1.15; k = 10 * (sd > 0); big = fbm(c / 5, d / 5 + k, 4, seed=81); H = (.62 if sd > 0 else .22) * (1 + .55 * big) * clear; W = (1.75 if sd > 0 else 1.0) * (1 + .25 * fbm(c / 9, d / 9 + k, 3, seed=82))
        S, Q = np.meshgrid(np.arange(ns + 1), q, indexing="ij"); wid = 4.28 + .10 * fbm(c / 1.6, d / 1.6 + k, 3, seed=83)[S] + Q * W[S]; prof = np.sin(np.pi * Q ** .62) ** .62
        lump = fbm(c[S] / .55 + Q * 3, d[S] / .55 + k + Q * 2, 4, seed=84); z = -.05 + H[S] * prof * (1 + .50 * lump) + H[S] * .20 * np.clip(fbm(c[S] / .23 + Q * 5, d[S] / .23 + k, 2, seed=86), 0, 1) * (Q < .5) - .10 * (Q > .95) - .25 * (1 - clear[S])
        p = np.asarray(surf.point(s[S].ravel(), (sd * wid).ravel())).reshape(-1, 3); p[:, 2] += z.ravel(); i, j = np.meshgrid(np.arange(ns), np.arange(18), indexing="ij"); a = (i * 19 + j).ravel(); f = np.c_[a, a + 19, a + 20, a + 1]
        f = f[(clear[i.ravel()] > .02)]; f = f if sd < 0 else f[:, ::-1]
        me = bpy.data.meshes.new(f"NOR_Bank_{sd}"); me.from_pydata(p.tolist(), [], f.tolist()); me.materials.append(m); me.polygons.foreach_set("use_smooth", [True] * len(f)); me.attributes.new("dirt", "FLOAT", "POINT").data.foreach_set("value", (smooth(.42, .0, Q) * (.75 + .5 * lump)).ravel().astype(np.float32)); me.validate(); o = bpy.data.objects.new(me.name, me); col.objects.link(o); out.append(o)
    return out


def lamps(surf, col, land, gain):
    steel, glow = mat("NOR_Galv", (.36, .37, .38), .45, .9), mat("NOR_LampGlow", (1., .60, .28), .4, emit=34 * gain); out = []
    for i, (s, w) in enumerate(LAMPS):
        x, y, yaw = at(surf, s, w); z = max(float(land.height(x, y)), 1.6 if abs(w) > 10 else .5); g = Beams(); r = Vector((math.cos(yaw), math.sin(yaw), 0)); H = 7. if w < 10 else 5.
        g.add((0, 0, -.5), (0, 0, H), .13); g.add((0, 0, H - .05), tuple(r * 1.3 + Vector((0, 0, H + .22))), .07); g.add(tuple(r * 1.2 + Vector((0, 0, H + .25))), tuple(r * 1.85 + Vector((0, 0, H + .28))), .24, .10)
        o = g.obj(f"NOR_Pole_{i}", col, steel); o.location = (x, y, z); out.append(o)
        b = Beams(); b.add(tuple(r * 1.3 + Vector((0, 0, H + .185))), tuple(r * 1.75 + Vector((0, 0, H + .21))), .17, .03); o = b.obj(f"NOR_Glow_{i}", col, glow); o.location = (x, y, z); out.append(o)
        if 0 < w < 10:
            l = bpy.data.lights.new(f"NOR_Lamp_{i}", "SPOT"); l.energy, l.color, l.spot_size, l.spot_blend, l.shadow_soft_size = 700 * gain, WARM, 2.5, .8, .12
        else:                                                   # open harbour lanterns: they shine along the water, which carries them to the viewer
            l = bpy.data.lights.new(f"NOR_Lamp_{i}", "POINT"); l.energy, l.color, l.shadow_soft_size = 260 * gain, WARM, .15
        o = bpy.data.objects.new(f"NOR_Lamp_{i}", l); o.location = Vector((x, y, z)) + r * 1.5 + Vector((0, 0, H + .1)); o.visible_camera = False; col.objects.link(o); out.append(o)
    return out


def village(surf, col, land, step, laps, gain):
    """Buildings once, then moved copies for the other laps (their shaders need the shifted origin as well)."""
    c = surf.c.pos(np.arange(0, surf.length, 10.)); kit = B.Kit("norway", seed=68, route=[list(map(float, p)) for p in c]); info = []
    for s, w, W, D, st, seed, lit, style, tint in CABINS:
        x, y, yaw = at(surf, s, w); tx, ty, _ = at(surf, s - (34 if abs(w) < 60 else 0), w * .1 if abs(w) < 60 else -20)
        g = min(float(land.ground(x + a, y + b)) for a in (-3, 3) for b in (-3, 3)); z = max(g - .1, .15) if st < 1.6 else .15 - .2
        k = dict(width=W, depth=D, lit=lit, seed=seed, tint=tint)
        if style == "rorbu":
            k["stilts"], k["wall"] = st, "timber_red"
        else:
            k["wall"], k["use"] = "timber_red", "home"
        b = kit.add(style, at=(x, y, z), yaw=B.face(x, y, tx, ty), **k); info.append((s, w, x, y, z, b))
    x, y, yaw = at(surf, *BAKERY)                                                        # the bakery: early shift, the brightest window here
    bz = max(float(land.ground(x, y)), 1.); tx, ty, _ = at(surf, 672, 0)
    kit.add("farmhouse", at=(x, y, bz), yaw=B.face(x, y, tx, ty), width=8.4, depth=11, seed=21, lit=1.5, use="shop", wall="precast_white")
    d = Vector((tx - x, ty - y, 0)).normalized()
    x, y, yaw = at(surf, 694, 62); kit.part("dock_crane", at=(x, y, 1.75), yaw=yaw + 1.1, height=13.0, gauge=3.6)
    objs = list(kit.build(col).values()); B.set_env(hour=P_HOUR, wet=.15, snow=.9, grime=.45, gain=.6 * gain, pixel=.0004)
    extra = []
    l = bpy.data.lights.new("NOR_Bakery", "AREA"); l.energy, l.color, l.shape, l.size, l.size_y = 130 * gain, WARMER, "RECTANGLE", 5., 1.6
    o = bpy.data.objects.new("NOR_Bakery", l); o.location = (*(Vector((*at(surf, *BAKERY)[:2], bz)) + d * .5)[:2], bz + 2.); o.rotation_euler = (d + Vector((0, 0, -.35))).to_track_quat("-Z", "Y").to_euler(); o.visible_camera = o.visible_glossy = False
    col.objects.link(o); extra.append(o)
    bulb = mat("NOR_Bulb", (1., .62, .30), .4, emit=60 * gain); me = bpy.data.meshes.new("NOR_Bulb"); import bmesh
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=10, v_segments=6, radius=.09); bm.to_mesh(me); bm.free(); me.materials.append(bulb)
    for i, (s, w, x, y, z, b) in enumerate(info):                                        # one porch bulb per cabin, real light on the wall and the water
        f = Vector((math.sin(b.yaw), -math.cos(b.yaw), 0)); p = Vector((x, y, 0)) + f * .38 + Vector((b.width * .30 * math.cos(b.yaw), b.width * .30 * math.sin(b.yaw), z + CABINS[i][4] + 2.45))
        o = bpy.data.objects.new(f"NOR_Bulb_{i}", me); o.location = p; col.objects.link(o); extra.append(o)
        l = bpy.data.lights.new(f"NOR_Porch_{i}", "POINT"); l.energy, l.color, l.shadow_soft_size = 110 * gain, WARM, .12
        o = bpy.data.objects.new(f"NOR_Porch_{i}", l); o.location = p + f * .1; o.visible_camera = False; col.objects.link(o); extra.append(o)
    for k in range(laps[0], laps[1] + 1):
        if not k:
            continue
        v = Vector((*(np.asarray(step[:2]) * k), 0))
        for o in objs:
            c = o.copy(); col.objects.link(c)
            if o.modifiers:                                                             # a cloud of points: positions and shader origins both move
                c.data = me = o.data.copy(); n = len(me.vertices); a = np.empty(n * 3, np.float32); me.vertices.foreach_get("co", a); me.vertices.foreach_set("co", (a.reshape(-1, 3) + np.array(v)).ravel())
                q = me.attributes["org"].data; q.foreach_get("vector", a); q.foreach_set("vector", (a.reshape(-1, 3) + np.array(v)).astype(np.float32).ravel())
            else:
                c.location = o.location + v
                if "org" in o:
                    c["org"] = [float(i + j) for i, j in zip(o["org"], v)]
    return extra


P_HOUR = 6.2          # the window timetable: a few early risers, more light than at 03:00


def repeat(objs, step, laps):
    for k in range(laps[0], laps[1] + 1):
        if k:
            new = {}
            for o in objs:
                c = new[o] = o.copy(); o.users_collection[0].objects.link(c)
                if o.parent in new:
                    c.parent = new[o.parent]
                else:
                    c.location = o.location + Vector((*(np.asarray(step[:2]) * k), 0))


def wake(col, length=150., speed=4.):
    """The boat's own surface: diverging and transverse waves inside the Kelvin wedge, a foam trail on the axis. Sinks under the sea at its rim."""
    q = np.r_[np.arange(-4, 40, .4), np.geomspace(40, length, 150)]; v = np.linspace(-1, 1, 151); Q, V = np.meshgrid(q, v, indexing="ij")
    half = 1.6 + np.clip(Q + 3, 0, None) * .37; X = V * half; r = np.clip(Q, .1, None); e = np.abs(V)
    fade = np.exp(-np.clip(Q, 0, None) / 75) * np.clip((Q + 4) / 5, 0, 1); lam = 2 * np.pi * speed ** 2 / 9.81
    arm = np.exp(-((e - .80) / .11) ** 2); z = .26 * fade * arm * np.cos(2 * np.pi * (Q * .60 + np.abs(X) * .85) / (lam * .62)) + .05 * fade * np.exp(-(e / .6) ** 4) * np.cos(2 * np.pi * r / lam)
    rim = np.clip((1 - e) / .12, 0, 1) * np.clip((length - Q) / 40, 0, 1) * np.clip((Q + 4) / 3, 0, 1); rim = rim * rim * (3 - 2 * rim); z = (z + .09) * rim - .16 * (1 - rim)
    n, m = Q.shape; i, j = np.meshgrid(np.arange(n - 1), np.arange(m - 1), indexing="ij"); a = (i * m + j).ravel()
    me = bpy.data.meshes.new("NOR_Wake"); me.from_pydata(np.c_[X.ravel(), -Q.ravel(), z.ravel()].tolist(), [], np.c_[a, a + m, a + m + 1, a + 1].tolist()); me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    foam = np.exp(-(X / (.8 + .035 * r)) ** 2) * np.exp(-r / 60) + .75 * arm * np.exp(-r / 40); me.attributes.new("foam", "FLOAT", "POINT").data.foreach_set("value", foam.astype(np.float32).ravel())
    mt = bpy.data.materials.new("NOR_WakeWater"); mt.use_nodes = True; t = mt.node_tree; b = t.nodes["Principled BSDF"]; b.inputs["Roughness"].default_value = .07; b.inputs["IOR"].default_value = 1.333
    at_ = t.nodes.new("ShaderNodeAttribute"); at_.attribute_name = "foam"; tc = t.nodes.new("ShaderNodeTexCoord"); no = t.nodes.new("ShaderNodeTexNoise"); no.inputs["Scale"].default_value = 1.7; no.inputs["Detail"].default_value = 7
    ad = t.nodes.new("ShaderNodeMath"); ad.operation = "MULTIPLY_ADD"; ad.inputs[1].default_value = 1.; mr = t.nodes.new("ShaderNodeMapRange"); mr.inputs[1].default_value, mr.inputs[2].default_value = .72, 1.15
    mx = t.nodes.new("ShaderNodeMix"); mx.data_type = "RGBA"; mx.inputs[6].default_value, mx.inputs[7].default_value = (.004, .021, .024, 1), (.6, .66, .68, 1); bu = t.nodes.new("ShaderNodeBump"); bu.inputs["Distance"].default_value = .05; bu.inputs["Strength"].default_value = .5
    for a_, b_ in ((tc.outputs["Object"], no.inputs["Vector"]), (at_.outputs[2], ad.inputs[0]), (no.outputs[0], ad.inputs[2]), (ad.outputs[0], mr.inputs[0]), (mr.outputs[0], mx.inputs[0]), (mx.outputs[2], b.inputs["Base Color"]), (no.outputs[0], bu.inputs["Height"]), (bu.outputs[0], b.inputs["Normal"])):
        t.links.new(a_, b_)
    me.materials.append(mt); o = bpy.data.objects.new("NOR_Wake", me); col.objects.link(o); return o


def road_material():
    """Salted winter asphalt: dark wet wheel tracks, thin grey ice and trodden snow where tyres do not reach, grit at the edges. Closes over the lap."""
    m = bpy.data.materials.get("NOR_Road")
    if m:
        return m
    from road_build import N
    m = bpy.data.materials.new("NOR_Road"); m.use_nodes = True; m.node_tree.nodes.clear(); n = N(m.node_tree) if N.__init__.__code__.co_argcount == 2 else N(m); wear, plow = n.attr("wear"), n.attr("plow"); cam = n.node("ShaderNodeCameraData").outputs[2]; near = n.step(26., 5., cam)
    big, mid, lng, fine = n.noise(.09, 3.), n.noise(.75, 6., .62), n.noise(1., 5., .62, n.rc(.16, 2.4)), n.noise(13., 5., .68); v = n.voronoi(105.); r1 = n.split(v.outputs["Color"]); ruts = n.step(.18, .62, n.add(wear, n.mul(n.m("SUBTRACT", lng, .5), .55)))
    off = n.inv(ruts); snow = n.step(.60, .74, n.add(n.mul(off, .34), n.mul(plow, .62), n.mul(n.m("SUBTRACT", mid, .5), .85), n.mul(n.m("SUBTRACT", big, .5), .75), n.mul(n.m("SUBTRACT", fine, .5), .30), .08)); snow = n.mul(snow, n.lerp(1., .16, ruts)); ice = n.mul(n.step(.46, .60, n.add(lng, n.mul(big, .55), n.mul(off, .22), -.30)), n.lerp(1., .45, ruts)); salt = n.mul(n.step(.45, .72, n.noise(.4, 5., .65, n.rc(.5, 1.6))), n.lerp(.8, .25, ruts))
    col = n.gain((.040, .041, .043), n.lerp(.55, 1.55, r1[0])); col = n.mix(col, (.165, .168, .172), n.mul(salt, .34)); wet = n.m("MAXIMUM", n.mul(ruts, n.step(.30, .56, big)), n.mul(n.step(.50, .62, mid), .7)); col = n.gain(col, n.lerp(1., .55, wet)); col = n.mix(col, (.135, .158, .172), n.mul(ice, .55)); col = n.mix(col, n.mix((.66, .70, .76), (.30, .285, .27), n.step(.35, .75, fine)), n.mul(snow, .93))
    rough = n.lerp(n.lerp(n.lerp(.74, .24, wet), .13, n.mul(ice, .85)), .78, snow); h = n.add(n.mul(n.inv(v.outputs["Distance"]), n.mul(near, n.lerp(.0022, .0007, n.m("MAXIMUM", wet, ice)))), n.mul(fine, n.lerp(.0012, .010, snow)), n.mul(snow, .012)); n.out(Base_Color=col, Roughness=rough, IOR=1.33, Normal=n.bump(h, 1., .8)); return m
