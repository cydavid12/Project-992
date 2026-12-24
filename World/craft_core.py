"""Craft kernel: mesh builder, materials, lamps, paths, wakes and drifting vapour. See CRAFT_API.md.
Local frame of every craft: +Y ahead, +X right, Z up, metres. All motion is a pure function of the second t."""
import math, os
import numpy as np
import traffic_geo as tg

TAU, G = 2 * math.pi, 9.81
HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.normpath(os.path.join(HERE, "..", "cache", "craft"))


def smooth(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


def rrect(a, b, c, d, r=.08, n=5):
    """Rounded rectangle outline a..b by c..d, counter-clockwise."""
    return tg.rounded([(a, c), (b, c), (b, d), (a, d)], r, n)


# ------------------------------------------------------------------ geometry
class Shape:
    """Collects polygons for one mesh. Material names are explained at `mat`."""

    def __init__(self):
        self.V, self.F, self.M, self.N, self.n = [], [], [], [], 0

    def add(self, V, F, mat, N=None):
        V = np.asarray(V, float).reshape(-1, 3); o = self.n; self.V.append(V); self.n += len(V)
        self.F += [[int(i) + o for i in f] for f in F]; self.M += [mat] * len(F) if isinstance(mat, str) else list(mat)
        self.N.append(np.zeros((len(V), 3)) if N is None else N); return self

    def tg(self, *ms):
        for m in ms:
            self.add(m.V, m.F, list(m.M), m.N)
        return self

    def merge(self, o, T=None, mirror=False):
        """Append another shape, moved by a 4x4 matrix (numpy) and optionally mirrored across x = 0."""
        V = np.concatenate(o.V); N = np.concatenate(o.N); F = o.F
        if mirror:
            V, N, F = V * (-1, 1, 1), N * (-1, 1, 1), [f[::-1] for f in F]
        if T is not None:
            T = np.asarray(T, float); V, N = V @ T[:3, :3].T + T[:3, 3], N @ T[:3, :3].T
        k = self.n; self.V.append(V); self.N.append(N); self.n += len(V); self.F += [[i + k for i in f] for f in F]; self.M += o.M; return self

    def box(self, lo, hi, mat, bev=.01):
        lo, hi = np.minimum(lo, hi).astype(float), np.maximum(lo, hi).astype(float); c, h = (lo + hi) / 2, (hi - lo) / 2; b = min(bev, *(h * .45))
        if b <= 0:
            s = np.array([(x, y, z) for z in (-1, 1) for y in (-1, 1) for x in (-1, 1)]); return self.add(c + s * h, [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)], mat)
        V, F, idx = [], [], {}
        for sx in (-1, 1):
            for sy in (-1, 1):
                for sz in (-1, 1):
                    s = np.array([sx, sy, sz])
                    for a in range(3):
                        e = np.full(3, b); e[a] = 0; idx[sx, sy, sz, a] = len(V); V.append(c + s * (h - e))
        for a in range(3):
            u, w = (a + 1) % 3, (a + 2) % 3
            for s in (-1, 1):
                q = []
                for p, r in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                    k = [0] * 3; k[a], k[u], k[w] = s, p, r; q.append(idx[(*k, a)])
                F.append(q if s > 0 else q[::-1])
            for p in (-1, 1):
                for r in (-1, 1):
                    k = [0] * 3; k[u], k[w] = p, r; k0, k1 = list(k), list(k); k0[a], k1[a] = -1, 1; q = [idx[(*k0, u)], idx[(*k1, u)], idx[(*k1, w)], idx[(*k0, w)]]; F.append(q[::-1] if p * r > 0 else q)
        for sx in (-1, 1):
            for sy in (-1, 1):
                for sz in (-1, 1):
                    q = [idx[sx, sy, sz, a] for a in range(3)]; F.append(q if sx * sy * sz > 0 else q[::-1])
        return self.add(V, F, mat)

    def tube(self, pts, r, mat, n=8, cap=True):
        """Round bar along points; r scalar or one per point."""
        P = np.asarray(pts, float); r = np.broadcast_to(np.asarray(r, float), len(P)); T = tg.unit(np.gradient(P, axis=0)); up = np.array([0, 0, 1.]) if abs(T[0][2]) < .9 else np.array([0, 1., 0]); V = []
        a = np.arange(n) * TAU / n
        for i, p in enumerate(P):
            up = up - T[i] * (up @ T[i]); up = up / max(np.linalg.norm(up), 1e-9); w = np.cross(T[i], up); V.append(p + r[i] * (np.cos(a)[:, None] * up + np.sin(a)[:, None] * w))
        F = [(i * n + k, i * n + (k + 1) % n, (i + 1) * n + (k + 1) % n, (i + 1) * n + k) for i in range(len(P) - 1) for k in range(n)]; m = len(P) - 1
        if cap:
            F += [tuple(range(n))[::-1], tuple(m * n + k for k in range(n))]
        return self.add(np.concatenate(V), F, mat)

    def lathe(self, prof, mat, c=(0, 0, 0), axis="z", n=24, cap=True):
        """Revolve [(height along axis, radius)] about an axis through c. cap closes the ends unless the profile itself is a loop."""
        cap = cap and tuple(prof[0]) != tuple(prof[-1])
        a = np.arange(n) * TAU / n; h, r = np.asarray(prof, float).T; A = np.repeat(h, n); X = (r[:, None] * np.cos(a)).ravel(); Y = (r[:, None] * np.sin(a)).ravel()
        V = {"z": (X, Y, A), "x": (A, X, Y), "y": (Y, A, X)}[axis]; F = []
        s = 1 if h[-1] >= h[0] else -1
        for i in range(len(prof) - 1):
            for k in range(n):
                q = (i * n + k, i * n + (k + 1) % n, (i + 1) * n + (k + 1) % n, (i + 1) * n + k)
                if r[i] < 1e-6:
                    q = (q[0], q[2], q[3])
                elif r[i + 1] < 1e-6:
                    q = (q[0], q[1], q[2])
                F.append(q if s > 0 else q[::-1])
        if cap and r[0] > 1e-6:
            F.append(tuple(range(n))[::-s])
        if cap and r[-1] > 1e-6:
            F.append(tuple((len(prof) - 1) * n + k for k in range(n))[::s])
        return self.add(np.stack(V, 1) + np.asarray(c, float), F, mat)

    def prism(self, poly, lo, hi, mat, plane="yz"):
        """Extrude a counter-clockwise outline. plane names the two outline axes; the third runs lo..hi."""
        i, j = ("xyz".index(q) for q in plane); k = 3 - i - j; P = np.asarray(poly, float); m = len(P); V = np.zeros((2 * m, 3))
        V[:m, i] = V[m:, i] = P[:, 0]; V[:m, j] = V[m:, j] = P[:, 1]; V[:m, k], V[m:, k] = lo, hi
        F = [tuple(range(m))[::-1], tuple(range(m, 2 * m))] + [(q, (q + 1) % m, m + (q + 1) % m, m + q) for q in range(m)]
        ar = np.sum(P[:, 0] * np.roll(P[:, 1], -1) - np.roll(P[:, 0], -1) * P[:, 1])
        if ar * (1 if (i, j) in ((0, 1), (1, 2), (2, 0)) else -1) * (hi - lo) < 0:
            F = [f[::-1] for f in F]
        return self.add(V, F, mat)

    def loft(self, secs, mat, caps=True, closed=True, flip=False):
        """Skin over sections [k, m, 3]."""
        S = np.asarray(secs, float); k, m = S.shape[:2]; F = []
        for i in range(k - 1):
            for j in range(m if closed else m - 1):
                F.append((i * m + j, i * m + (j + 1) % m, (i + 1) * m + (j + 1) % m, (i + 1) * m + j))
        if caps:
            F += [tuple(range(m))[::-1], tuple((k - 1) * m + j for j in range(m))]
        return self.add(S.reshape(-1, 3), [f[::-1] for f in F] if flip else F, mat)

    def panel(self, at, outer, holes, mat, glass="Glass", depth=.035, seal=.03, seal_mat="Rubber", back=None):
        """Flat sheet with real openings. at(u, v, d) -> xyz arrays, d = depth inwards. Each hole gets a seal, a reveal and a recessed pane.
        `back`: pane material per hole, None leaves it open."""
        from mathutils.geometry import tessellate_polygon
        rings = [np.asarray(outer, float)]; big = []
        for h in holes:
            h = np.asarray(h, float); c = h.mean(0); s = (np.ptp(h, axis=0) / 2 + seal) / (np.ptp(h, axis=0) / 2); big.append(c + (h - c) * s); rings.append(big[-1][::-1])
        P = np.concatenate(rings); T = tessellate_polygon([[(*q, 0) for q in r] for r in rings]); put = lambda q, d: np.stack(np.broadcast_arrays(*at(q[:, 0], q[:, 1], d)), 1)
        probe = put(np.array([(0., 0.), (1., 0.), (0., 1.)]), 0.); inn = put(np.array([(0., 0.)]), 1.)[0] - probe[0]; hand = np.dot(np.cross(probe[1] - probe[0], probe[2] - probe[0]), inn) < 0

        def fix(f, q):                                                 # anticlockwise in (u, v) must face outwards
            a, b, c = q[f[0]], q[f[1]], q[f[2]]; ccw = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]) > 0; return f if ccw == hand else f[::-1]
        self.add(put(P, 0), [fix(f, P) for f in T], mat)
        for i, (h, b) in enumerate(zip(holes, big)):
            h = np.asarray(h, float); m = len(h); V = np.concatenate([put(b, 0), put(b, -.004), put(h, -.004), put(h, depth)]); F = []
            for r in range(3):
                for k in range(m):
                    q = (r * m + k, r * m + (k + 1) % m, (r + 1) * m + (k + 1) % m, (r + 1) * m + k); F.append(q if hand else q[::-1])
            self.add(V, F, seal_mat); g = back[i] if isinstance(back, (list, tuple)) else (back or glass)
            if g:
                self.add(put(h, depth), [fix(tuple(range(m)), h)], g)
        return self

    def mesh(self, name, angle=32):
        import bpy
        me = bpy.data.meshes.new(name); V, N = np.concatenate(self.V), np.concatenate(self.N); me.from_pydata(V.tolist(), [], self.F); mats = list(dict.fromkeys(self.M)); ix = {m: i for i, m in enumerate(mats)}
        for m in mats:
            me.materials.append(mat(m))
        me.polygons.foreach_set("material_index", [ix[m] for m in self.M]); me.polygons.foreach_set("use_smooth", [True] * len(self.F)); me.set_sharp_from_angle(angle=math.radians(angle))
        if np.abs(N).sum() > 0 and len(me.polygons) == len(self.F):
            li = np.empty(len(me.loops), int); me.loops.foreach_get("vertex_index", li); me.normals_split_custom_set(N[li].tolist())
        me.update(); return me

    def obj(self, name, coll, parent=None, at=(0, 0, 0), light=None):
        import bpy
        o = bpy.data.objects.new(name, self.mesh(name)); coll.objects.link(o); o.parent = parent; o.location = at
        if light is not None:
            o["craft_light"] = float(light)
        return o


def moved(x=0, y=0, z=0, rz=0, rx=0, ry=0, s=1):
    T = np.eye(4); T[:3, :3] = tg.rot("z", rz) @ tg.rot("y", ry) @ tg.rot("x", rx) * s; T[:3, 3] = x, y, z; return T


# ------------------------------------------------------------------ materials
BASE = {  # colour, metallic, roughness, coat, dirt, noise scale
    "Steel": ((.55, .56, .57), 1, .32, 0, .25), "Rail": ((.62, .60, .57), 1, .22, 0, .1), "Iron": ((.075, .062, .052), .3, .72, 0, .5), "Under": ((.028, .027, .026), .1, .78, 0, .6),
    "Alu": ((.70, .71, .72), 1, .30, 0, .15), "Galv": ((.42, .44, .45), .7, .48, 0, .35), "Rubber": ((.018, .018, .019), 0, .65, 0, .15), "Black": ((.016, .016, .017), 0, .38, 0, .1),
    "Brass": ((.70, .46, .16), 1, .26, 0, .3), "Copper": ((.72, .36, .22), 1, .35, 0, .4), "Interior": ((.52, .50, .46), 0, .6, 0, .1), "Seat": ((.035, .07, .13), 0, .85, 0, .1), "Floor": ((.12, .12, .125), 0, .6, 0, .2),
    "Cloth": ((.05, .052, .065), 0, .9, 0, .1), "Cloth2": ((.24, .19, .15), 0, .9, 0, .1), "Skin": ((.42, .25, .17), 0, .55, 0, 0), "Wood": ((.19, .085, .035), 0, .42, .35, .4), "Deck": ((.33, .235, .15), 0, .7, 0, .5),
    "Rope": ((.40, .34, .25), 0, .9, 0, .2), "Concrete": ((.36, .35, .33), 0, .82, 0, .7), "Stone": ((.26, .245, .22), 0, .88, 0, .8), "Ballast": ((.19, .175, .16), 0, .95, 0, .9), "Sleeper": ((.31, .30, .28), 0, .85, 0, .5),
    "Net": ((.05, .13, .10), 0, .9, 0, .4), "White": ((.74, .75, .74), 0, .28, .5, .3), "Orange": ((.72, .13, .02), 0, .45, 0, .2)}


def paint(rgb, rough=.3, dirt=.3, coat=.4):
    """Material name for a paint: use it wherever a material is asked for."""
    return "paint|%s|%g|%g|%g" % (",".join("%.3g" % c for c in rgb), rough, dirt, coat)


def lamp(rgb, strength):
    """Emitter scaled by the object's "craft_light" value (0 day .. 1 night, or a blink)."""
    return "lamp|%s|%g" % (",".join("%.3g" % c for c in rgb), strength)


WARM, COOL, HEAD, RED, GREEN, AMBER, STROBE = (1, .66, .34), (.86, .95, 1), (1, .90, .74), (1, .02, .008), (.01, 1, .25), (1, .36, .02), (.95, .97, 1)


def mat(name):
    import bpy
    full = "P992_Craft_" + name
    if full in bpy.data.materials:
        return bpy.data.materials[full]
    m = bpy.data.materials.new(full); m.use_nodes = True; t = m.node_tree; t.nodes.clear(); L = t.links

    def nd(kind, _attrs=None, **ins):
        n = t.nodes.new("ShaderNode" + kind)
        for k, v in (_attrs or {}).items():
            setattr(n, k, v)
        for k, v in ins.items():
            s = n.inputs[int(k[1:])] if k[0] == "_" else n.inputs[k.replace("_", " ")]
            if hasattr(v, "is_output"):
                L.new(v, s)
            else:
                s.default_value = (*v, 1) if s.type == "RGBA" and len(v) == 3 else v
        return n

    def math_(op, a, b=0., c=0.):
        return nd("Math", {"operation": op}, _0=a, _1=b, _2=c).outputs[0]
    out = nd("OutputMaterial"); lit = lambda: nd("Attribute", {"attribute_type": "OBJECT", "attribute_name": "craft_light"}).outputs["Fac"]
    if name.startswith("lamp|"):
        _, c, s = name.split("|"); c = tuple(map(float, c.split(",")))
        e = nd("Emission", Color=c, Strength=math_("MULTIPLY", lit(), float(s))); g = nd("BsdfPrincipled", Base_Color=tuple(.10 + .35 * q for q in c), Roughness=.12); L.new(nd("AddShader", _0=e.outputs[0], _1=g.outputs[0]).outputs[0], out.inputs[0]); return m
    if name in ("Glass", "GlassDark", "GlassClear"):
        col = {"Glass": (.42, .50, .50), "GlassDark": (.07, .08, .085), "GlassClear": (.80, .86, .86)}[name]
        b = nd("Bump", Strength=.04, Distance=.05, Height=nd("TexNoise", Vector=nd("TexCoord").outputs["Object"], Scale=1.3).outputs[0]).outputs[0]
        L.new(nd("MixShader", _0=nd("Fresnel", IOR=1.62, Normal=b).outputs[0], _1=nd("BsdfTransparent", Color=col).outputs[0], _2=nd("BsdfGlossy", Color=(1, 1, 1), Roughness=.015, Normal=b).outputs[0]).outputs[0], out.inputs[0]); return m
    if name in ("Sail", "SailRed", "Envelope"):                                    # thin cloth that glows with light from behind
        c = {"Sail": (.80, .79, .74), "SailRed": (.36, .05, .035), "Envelope": (.6, .6, .6)}[name]; col = nd("Attribute", {"attribute_name": "tone"}).outputs["Color"] if name == "Envelope" else c
        weave = nd("Bump", Strength=.25, Distance=.02, Height=nd("TexNoise", Vector=nd("TexCoord").outputs["Object"], Scale=1.1, Detail=3.).outputs[0]).outputs[0]
        L.new(nd("MixShader", _0=.36, _1=nd("BsdfDiffuse", Color=col, Normal=weave).outputs[0], _2=nd("BsdfTranslucent", Color=col, Normal=weave).outputs[0]).outputs[0], out.inputs[0]); return m
    if name.startswith("paint|"):
        _, c, r, d, coat = name.split("|"); col, metal, rough, coat, dirt = tuple(map(float, c.split(","))), 0, float(r), float(coat), float(d)
    else:
        col, metal, rough, coat, dirt = BASE[name]
    # weather: broad blotches, vertical run-off streaks and fine grain, different on every instance
    co = nd("TexCoord").outputs["Object"]; rnd = nd("ObjectInfo").outputs["Random"]
    big = nd("TexNoise", {"noise_dimensions": "4D"}, Vector=co, W=math_("MULTIPLY", rnd, 40.), Scale=.9, Detail=5., Roughness=.62).outputs[0]
    st = nd("TexNoise", {"noise_dimensions": "4D"}, Vector=nd("Mapping", Vector=co, Scale=(5., 5., .35)).outputs[0], W=math_("MULTIPLY", rnd, 31.), Scale=1., Detail=3.).outputs[0]
    grain = nd("TexNoise", Vector=co, Scale=22., Detail=3.).outputs[0]
    f = math_("MULTIPLY", nd("MapRange", {"interpolation_type": "SMOOTHSTEP"}, _0=math_("MULTIPLY_ADD", big, .6, math_("MULTIPLY", st, .4)), _1=.42, _2=.68).outputs[0], dirt)
    soil = (.10, .082, .062) if sum(col) > .25 else (.085, .075, .065)
    c = nd("Mix", {"data_type": "RGBA"}, _0=f, _6=col, _7=tuple(.45 * a + .55 * b for a, b in zip(col, soil))).outputs[2]
    if name in ("Stone", "Concrete", "Ballast", "Sleeper", "Deck", "Iron"):
        c = nd("Mix", {"data_type": "RGBA", "blend_type": "MULTIPLY"}, _0=.8, _6=c, _7=nd("ValToRGB", Fac=grain).outputs[0]).outputs[2]; c.node.inputs[7].links[0].from_node.color_ramp.elements[0].color = (.35, .35, .35, 1)
        c.node.inputs[7].links[0].from_node.color_ramp.elements[0].position = .3; c.node.inputs[7].links[0].from_node.color_ramp.elements[1].position = .65
    p = nd("BsdfPrincipled", Base_Color=c, Metallic=float(metal), Roughness=math_("ADD", math_("MULTIPLY_ADD", f, .35, rough), math_("MULTIPLY", math_("SUBTRACT", grain, .5), .12)), Coat_Weight=float(coat), Coat_Roughness=.08)
    h = math_("MULTIPLY", grain, {"Stone": .03, "Concrete": .008, "Ballast": .05, "Deck": .004}.get(name, .0008)); L.new(nd("Bump", Strength=.6, Distance=1., Height=h).outputs[0], p.inputs["Normal"]); L.new(p.outputs[0], out.inputs[0]); return m


# ------------------------------------------------------------------ paths
class Path:
    """Smooth line through points [[x, y, z], ...], measured by length. Before the start and after the end it goes on straight; `closed` repeats."""

    def __init__(self, pts, closed=False, fine=1.0):
        P = np.asarray(pts, float); P = np.c_[P, np.zeros(len(P))] if P.shape[1] == 2 else P; L = np.linalg.norm(np.diff(P, axis=0), axis=1).sum(); n = int(np.clip(L / fine, 64, 20000))
        Q = tg.smooth_line(P, n, closed) if len(P) > 2 else P[0] + (P[1] - P[0]) * np.linspace(0, 1, n)[:, None]; Q = np.r_[Q, Q[:1]] if closed else Q
        self.s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(Q, axis=0), axis=1))]; self.P, self.closed, self.length = Q, closed, self.s[-1]

    def at(self, s):
        s = np.asarray(s, float); q = s % self.length if self.closed else np.clip(s, 0, self.length); p = np.stack([np.interp(q, self.s, self.P[:, k]) for k in range(3)], -1)
        if not self.closed:
            p = p + (s - q)[..., None] * np.where((s < 0)[..., None], tg.unit(self.P[1] - self.P[0]), tg.unit(self.P[-1] - self.P[-2]))
        return p

    def tangent(self, s, d=1.5):
        return tg.unit(self.at(np.asarray(s, float) + d) - self.at(np.asarray(s, float) - d))


class Motion:
    """Distance along a path: start + speed * t, or a table [(t, speed), ...] integrated between its knots."""

    def __init__(self, path, speed=10., start=0.):
        self.path, self.start = path if isinstance(path, Path) else Path(path), float(start)
        self.tab = np.asarray(speed, float) if np.ndim(speed) else np.array([[0, speed], [1, speed]], float)
        t = np.linspace(self.tab[0, 0], self.tab[-1, 0], 2000); v = np.interp(t, *self.tab.T); self.t, self.v, self.d = t, v, np.r_[0, np.cumsum((v[1:] + v[:-1]) / 2 * np.diff(t))]; self.d -= np.interp(0, t, self.d) if t[0] <= 0 <= t[-1] else 0

    def s(self, t):
        t = np.asarray(t, float); q = np.clip(t, self.t[0], self.t[-1]); return self.start + np.interp(q, self.t, self.d) + (t - q) * np.where(t < q, self.v[0], self.v[-1])

    def speed(self, t):
        return np.interp(t, self.t, self.v)

    def when(self, s):
        """Second at which the craft passed s (speed must stay above zero)."""
        s = np.asarray(s, float) - self.start; q = np.clip(s, self.d[0], self.d[-1]); return np.interp(q, self.d, self.t) + (s - q) / np.maximum(np.where(s < q, self.v[0], self.v[-1]), .05)

    def pos(self, t):
        return self.path.at(self.s(t))

    def dir(self, t, d=1.5):
        return self.path.tangent(self.s(t), d)


def heading(d):
    return math.atan2(-d[0], d[1])


# ------------------------------------------------------------------ craft
class Craft:
    """One vehicle: `root`, `steps` (functions of t), `glow` (objects that follow the light level), `blink` (object, f(t)), `lights` (lamp object, watts, f(t) or None)."""

    def __init__(self, name, coll, near, length):
        import bpy
        self.name, self.coll, self.near, self.length = name, coll, near, length; self.steps, self.glow, self.blink, self.lights, self.level = [], [], [], [], 1.
        self.root = bpy.data.objects.new(name, None); self.root.rotation_mode = "XYZ"; coll.objects.link(self.root)

    def part(self, shape, tag, parent=None, at=(0, 0, 0), glow=True, blink=None):
        import bpy
        k = f"{self.name}_{tag}"
        o = shape.obj(k, self.coll, parent or self.root, at) if isinstance(shape, Shape) else bpy.data.objects.new(k, shape)
        if not isinstance(shape, Shape):
            self.coll.objects.link(o); o.parent = parent or self.root; o.location = at
        o["craft_light"] = 1.0
        if blink:
            self.blink.append((o, blink))
        elif glow:
            self.glow.append(o)
        return o

    def empty(self, tag, parent=None, at=(0, 0, 0)):
        import bpy
        o = bpy.data.objects.new(f"{self.name}_{tag}", None); self.coll.objects.link(o); o.parent = parent or self.root; o.location = at; return o

    def light(self, tag, at, watts, rgb=HEAD, aim=None, angle=30, size=.1, parent=None, blink=None):
        """Real lamp: a point light, or a spot looking along `aim`."""
        import bpy
        from mathutils import Vector
        d = bpy.data.lights.new(f"{self.name}_{tag}", "SPOT" if aim else "POINT"); d.color = rgb; d.shadow_soft_size = size
        if aim:
            d.spot_size = math.radians(angle); d.spot_blend = .6
        o = bpy.data.objects.new(d.name, d); self.coll.objects.link(o); o.parent = parent or self.root; o.location = at
        if aim:
            o.rotation_euler = Vector(aim).to_track_quat("-Z", "Y").to_euler()
        self.lights.append((o, watts, blink)); return o

    def set_lights(self, level):
        """0 = day (lamps off, cabin dark), 1 = night. Values between suit dusk."""
        self.level = float(level); return self

    def pose(self, t):
        for f in self.steps:
            f(t)
        for o in self.glow:
            if o.get("craft_light") != self.level:
                o["craft_light"] = self.level; o.update_tag()
        for o, f in self.blink:
            o["craft_light"] = float(f(t)) * (.12 + .88 * self.level); o.update_tag()
        for o, w, f in self.lights:
            o.data.energy = w * self.level * (float(f(t)) if f else 1.); o.hide_render = o.data.energy < 1e-4
        return self


def flash(period, on=.08, phase=0., soft=.04):
    """Repeating pulse with soft edges, for beacons. Pick a period that divides 60 when the clip loops."""
    return lambda t: float(smooth(0, soft, (t + phase) % period) * smooth(on + soft, on, (t + phase) % period))


_LIVE = []


def animate(*things, fps=30):
    """Pose craft, wakes and plumes from the frame number (frame 0 = second 0). Call it in the process that renders, after water.animate."""
    import bpy
    _LIVE.extend(things)

    @bpy.app.handlers.persistent
    def craft_step(scene, *_):
        for c in things:
            c.pose(scene.frame_current / fps)
    bpy.app.handlers.frame_change_pre.append(craft_step); craft_step(bpy.context.scene); return craft_step


# ------------------------------------------------------------------ sea
def sea(ocean, x, y, t, cell):
    """Displacement (dx, dy, dz) and fold of World/water.py's sea at rest points x, y, holding only the waves a grid of `cell` can show."""
    kx, ky, w, A, ph = ocean.wave; x, y = np.asarray(x, float), np.asarray(y, float); out = np.zeros((4, len(x))); cell = np.broadcast_to(cell, len(x)); p0 = -w * (t % ocean.loop) + ph
    for i in np.flatnonzero(A > 1e-5):
        f = smooth(3, 7, ocean.lam[i] / cell); m = np.flatnonzero(f > .002)
        if len(m):
            p = kx[i] * x[m] + ky[i] * y[m] + p0[i]; a = A[i] * f[m]; K = math.hypot(kx[i], ky[i]) + 1e-12; s, c = np.sin(p), np.cos(p); out[0, m] -= .72 * a * s * kx[i] / K; out[1, m] -= .72 * a * s * ky[i] / K; out[2, m] += a * c; out[3, m] += .72 * a * K * c
    return out


def wind_to(ocean):
    """Vector towards which the wind blows, m/s."""
    if hasattr(ocean, "wind_deg"):
        a = math.radians(ocean.wind_deg)
    else:                                                               # water.py keeps only the waves: their energy-weighted mean direction is the wind's, within a few degrees
        kx, ky, _, A, _ = ocean.wave; K = np.hypot(kx, ky); a = math.atan2((ky / K * A ** 2).sum(), (kx / K * A ** 2).sum())
    return np.array([math.cos(a), math.sin(a)]) * ocean.wind


def ride(craft, ocean, motion, L, B, level=0., draft=0., trim=None, heel=None, stiff=.55):
    """Adds a floating pose: the hull averages the sea over its own length and beam. trim(t), heel(t) in radians add to it."""
    u, v = (q.ravel() for q in np.meshgrid(np.linspace(-.46, .46, 7) * L, np.linspace(-.4, .4, 3) * B)); A = np.linalg.pinv(np.c_[np.ones(len(u)), u, v])

    def step(t):
        p = motion.pos(t); d = motion.dir(t, max(1.5, L * .4)); d = d[:2] / np.hypot(*d[:2]); r = np.array([d[1], -d[0]])
        z = sea(ocean, p[0] + u * d[0] + v * r[0], p[1] + u * d[1] + v * r[1], t, max(.3, L / 14))[2]; h, sy, sx = A @ z; o = craft.root
        o.location = (p[0], p[1], level + p[2] + h - draft); o.rotation_euler = (math.atan(sy) + (trim(t) if trim else 0), -math.atan(sx) * stiff + (heel(t) if heel else 0), heading(d))
    craft.steps.insert(0, step); return craft


class Wake:
    """Water patch behind a hull: Kelvin waves for its real speed and size, bow and stern foam, and foam drift with the wind.
    It carries the same sea as `ocean`, so its rim meets it; the coarse sea below is pushed down inside the patch."""

    def __init__(self, ocean, motion, L, B, height, reach=350, level=0., foam=1., life=22., seed=0, fine=.35, spray=0., ns=520, nn=130, gain=None):
        self.o, self.m, self.L, self.B, self.level, self.life, self.foam, self.gain, self.spray = ocean, motion, L, B, level, life, foam, gain, spray; U = float(motion.speed(0) if gain is None else motion.v.max()); self.U = U
        q = np.linspace(0, 1, ns); lead = .35 * L + 2; self.xi = -lead + (reach + lead) * (q * .22 + .78 * q ** 2.2); u = np.linspace(-1, 1, nn); u = np.sign(u) * (.45 * np.abs(u) + .55 * np.abs(u) ** 2)
        half = 1.6 * B + 2.5 + np.maximum(self.xi, 0) * math.tan(math.radians(22)); X, W = np.meshgrid(self.xi, u, indexing="ij"); Y = W * half[:, None]; self.X, self.Y, self.W = X.ravel(), Y.ravel(), W.ravel()
        self.cell = np.maximum(np.gradient(self.xi)[:, None], half[:, None] * 1.1 / (nn / 2) * (.45 + 1.1 * np.abs(W))).ravel(); self.z = self._kelvin(U, L, B, height)
        i, j = (g.ravel() for g in np.meshgrid(np.arange(ns - 1), np.arange(nn - 1), indexing="ij")); self.F = np.stack([i * nn + j, i * nn + j + 1, (i + 1) * nn + j + 1, (i + 1) * nn + j], 1); self.half = np.repeat(half, nn)
        self.rng = np.random.default_rng(seed); self.ob = None

    def _kelvin(self, U, L, B, H):
        """Linear ship waves of a smooth pressure patch of the hull's size, bow and stern counted separately. The cusp angle, and its narrowing at speed, follow from the integral."""
        k0 = G / U ** 2; n = 700; th = np.linspace(-1.45, 1.45, n); dt = th[1] - th[0]; c = np.cos(th); k = k0 / c ** 2; kx, ky = k * c, k * np.sin(th); amp = k0 ** 2 / c ** 4 * np.exp(-(kx * .16 * L) ** 2 / 2 - (ky * .30 * B) ** 2 / 2)
        z = np.zeros(len(self.X)); Yb = np.abs(self.Y)
        for off, sg in ((0., 1.), (.86 * L, -.7)):
            x = self.X - off; on = np.flatnonzero(x > .01)
            for a in range(0, len(on), 6000):
                m = on[a:a + 6000]; ph = np.outer(x[m], kx) + np.outer(Yb[m], ky); rate = np.abs(np.outer(x[m], np.gradient(kx, dt)) + np.outer(Yb[m], np.gradient(ky, dt))) * dt
                lim = 1 / (1 + (k * self.cell[m][:, None] / 1.7) ** 6)
                z[m] += sg * ((np.sin(ph) * amp) * smooth(2.4, 1.0, rate) * lim).sum(1) * dt * smooth(0, .5 * L, x[m])
        near = (self.X > .5 * L) & (self.X < 5 * L); z *= H / max(np.percentile(np.abs(z[near]), 98), 1e-9); z = np.clip(z, -1.3 * H, 1.5 * H)
        # bow mound that hugs the entry, and the hollow the hull leaves
        r = np.hypot(self.X / (.22 * L), (np.abs(self.Y) - .32 * B * smooth(-.05, .4, self.X / L)) / (.35 * B + .2)); return (z + .9 * H * np.exp(-r ** 2)) * smooth(1, .82, np.abs(self.W))

    def build(self, coll, ocean_ob=None, name=None):
        """`ocean_ob`: the object from ocean.build(); pass None to leave the sea mesh alone."""
        import water
        from terrain_mesh import MeshData
        self.sea_ob = ocean_ob; v, at = self.state(0.); n = len(v); at = {"depth": np.full(n, 200.), "lost": np.full(n, .05), "speed": np.zeros(n), **at}
        mt = ocean_ob.material_slots[0].material if ocean_ob else water.material(self.o.kind, self.o.tint, self.o.step, self.o.loop)
        self.ob = MeshData(v, [self.F], at, v[:, :2]).build(coll, name or "P992_Craft_Wake", mt); return self

    def state(self, t):
        s0 = float(self.m.s(t)); s = s0 + .45 * self.L - self.X; age = np.maximum(t - self.m.when(s), 0) * (self.X > 0); p = self.m.path.at(s); d = self.m.path.tangent(s, 3.)[:, :2]; d /= np.maximum(np.hypot(*d.T), 1e-9)[:, None]
        drift = .028 * wind_to(self.o) * age[:, None]; x = p[:, 0] + d[:, 1] * self.Y + drift[:, 0]; y = p[:, 1] - d[:, 0] * self.Y + drift[:, 1]
        g = np.ones(len(s)) if self.gain is None else self.gain(self.m.when(s)); q = sea(self.o, x, y, t, self.cell); X, a = self.X, np.abs(self.Y); L, B = self.L, self.B
        # foam: aerated centre strip that widens and dies, breaking crests on the arms close to the hull, and a line along the waterline
        Xs = np.maximum(X - .8 * L, 0); wide = B * (.42 + .20 * np.cbrt(Xs / L)); core = smooth(1.25, .55, a / wide) * np.exp(-age / self.life) * smooth(.75 * L, .95 * L, X)
        rail = np.exp(-((a - B * (.30 + .24 * smooth(-.02 * L, .45 * L, X) + .22 * np.maximum(X / L, 0))) / (.10 * B + .10 * np.maximum(X, 0) / L * B + .1)) ** 2) * smooth(-.04 * L, .05 * L, X) * np.exp(-np.maximum(X, 0) / (1.5 * L))
        steep = smooth(.45, 1.1, self.z / max(np.abs(self.z).max(), 1e-6)) * np.exp(-age / (.35 * self.life)) * (X > .1 * L)
        foam = np.clip(self.foam * g * np.maximum.reduce([.95 * core, .9 * rail, .8 * steep]), 0, 1); lim = .30 + .02 * max(0, 12 - self.o.wind); cap = smooth(lim, lim + .35, q[3]) * smooth(6.5, 10, self.o.wind)
        rim = smooth(1, .86, np.abs(self.W)) * smooth(self.X.min(), self.X.min() + 1.5, X) * smooth(self.X.max(), self.X.max() * .93, X); dz = self.z * g * rim * np.exp(-age / 90)
        z = self.level + q[2] * (1 - .35 * core) + dz + .05 * rim - .06 * (1 - rim); return np.c_[x + q[0], y + q[1], z], {"foam": np.maximum(foam * rim, cap), "rise": q[2] + dz}

    def pose(self, t):
        import water
        v, at = self.state(t); me = self.ob.data; me.vertices.foreach_set("co", v.astype(np.float32).ravel())
        for n, a in at.items():
            me.attributes[n].data.foreach_set("value", np.asarray(a, np.float32))
        me.update(); water.set_clock(self.ob, t, self.o.loop)
        if self.sea_ob is not None:                                      # sink the coarse sea well inside the patch, starting from its true state each time
            O = self.o; c0 = _SUNK.get(id(O)); c0 = c0 if c0 and c0[0] == t else (t, O.state(t)[0], np.zeros(len(O.x))); _SUNK[id(O)] = c0; _, base, low = c0; s0 = float(self.m.s(t)) + .45 * self.L; q = slice(None, None, 4); xi = self.xi[q]; pts = self.m.path.at(s0 - xi); H = self.half.reshape(len(self.xi), -1)[q, 0]
            c = pts[:, :2] + .028 * wind_to(O) * np.maximum(t - self.m.when(s0 - xi), 0)[:, None]; lo, hi = c.min(0) - H.max(), c.max(0) + H.max(); k = np.flatnonzero((O.x > lo[0]) & (O.x < hi[0]) & (O.y > lo[1]) & (O.y < hi[1])); d = tg.unit(np.gradient(c, axis=0))
            for a in range(0, len(k), 8000):
                m = k[a:a + 8000]; dx, dy = O.x[m][:, None] - c[None, :, 0], O.y[m][:, None] - c[None, :, 1]; i = np.hypot(dx, dy).argmin(1); j = np.arange(len(m)); side = np.abs(dx[j, i] * d[i, 1] - dy[j, i] * d[i, 0]); ends = np.minimum(xi[i] - xi[0], xi[-1] - xi[i]); low[m] = np.maximum(low[m], smooth(1.3, 2.4, np.minimum(H[i] * .86 - side, ends - 1.5) / O.cell[m]))
            sv = base.copy(); sv[:, 2] -= low * (1.2 + .1 * O.wind); self.sea_ob.data.vertices.foreach_set("co", (sv - O.origin).astype(np.float32).ravel()); self.sea_ob.data.update()
        return self


_SUNK = {}


# ------------------------------------------------------------------ vapour
class Plume:
    """Smoke, steam, spray or a contrail as a volume. Puffs leave `source(t)` (xyz arrays), move with `wind`, rise, grow and thin out.
    A cached OpenVDB file is written per frame, so any frame can be rendered alone."""

    def __init__(self, name, source, wind=(0, 0, 0), rate=8., life=14., r0=.35, grow=.9, power=.6, rise=1.5, density=1., voxel=.25, vel=None, on=None, colour=(.9, .9, .9), glow=None, seed=0, lumps=9, turb=.35, aniso=.35, start=-1e9, fade=.55, top=None):
        self.__dict__.update(name=name, source=source, wind=np.r_[wind, 0][:3].astype(float), rate=rate, life=life, r0=r0, grow=grow, power=power, rise=rise, density=density, voxel=voxel, vel=vel, on=on, colour=colour, glow=glow, seed=seed, lumps=lumps, turb=turb, aniso=aniso, start=start, fade=fade, top=top); self.ob = None

    def puffs(self, t):
        """Centres, radii and optical weights at second t."""
        n = np.arange(math.ceil(max(t - self.life, self.start) * self.rate), math.floor(t * self.rate) + 1); te = n / self.rate; age = t - te; k = (age >= 0) & (age < self.life); n, te, age = n[k], te[k], age[k]
        if not len(n):
            return np.zeros((0, 3)), np.zeros(0), np.zeros(0)
        H = lambda c: np.modf(np.abs(np.sin((n % 9973) * 12.9898 + self.seed * 7.13 + c * 78.233) * 43758.5453))[0]; r = self.r0 + self.grow * age ** self.power; p = np.asarray(self.source(te), float).reshape(-1, 3)
        p = p + self.wind * age[:, None]; p[:, 2] += self.rise * (1 - np.exp(-age / 2.5)) * 2.5; w = np.ones(len(n)) if self.on is None else np.asarray(self.on(te), float)
        if self.vel is not None:
            p = p + np.asarray(self.vel(te), float) * ((1 - np.exp(-age * 1.4)) / 1.4)[:, None]
        u = np.clip(age / self.life, 0, 1); w = w * (1 - smooth(self.fade, 1, u)) * smooth(0, .04, u) * (self.r0 / r) ** 2; P, R, Wt = [], [], []
        for q in range(self.lumps):                                      # lumps keep their place in the puff and roll slowly
            a, b, c = TAU * H(q), 2 * H(q + 50) - 1, H(q + 90); a = a + .5 * age * (H(q + 7) - .5); e = np.sqrt(1 - b * b); o = np.stack([np.cos(a) * e, np.sin(a) * e, b], 1) * (r * self.turb * 2.2 * c ** .5)[:, None]; P.append(p + o); R.append(r * (.28 + .34 * H(q + 130))); Wt.append(w * (.6 + .8 * H(q + 170)))
        return np.concatenate(P), np.concatenate(R), np.concatenate(Wt)

    def grid(self, t):
        P, R, W = self.puffs(t); k = W > 1e-6; P, R, W = P[k], R[k], W[k]
        if not len(P):
            return None
        lo, hi = (P - 2 * R[:, None]).min(0), (P + 2 * R[:, None]).max(0); h = max(self.voxel, (np.prod(hi - lo) / 3e7) ** (1 / 3)); n = np.ceil((hi - lo) / h).astype(int) + 2; D = np.zeros(n, np.float32); R = np.maximum(R, .8 * h)
        for p, r, w in zip((P - lo) / h, R / h, W):
            a = np.maximum((p - 2 * r).astype(int), 0); b = np.minimum((p + 2 * r).astype(int) + 2, n); g = [np.exp(-((np.arange(a[i], b[i]) - p[i]) / r) ** 2 * 1.3).astype(np.float32) for i in range(3)]; D[a[0]:b[0], a[1]:b[1], a[2]:b[2]] += w * g[0][:, None, None] * g[1][None, :, None] * g[2][None, None, :]
        D[D < 2e-5 * max(1., 400 / self.density)] = 0; return D, lo, h

    def build(self, coll):
        import bpy
        v = bpy.data.volumes.new(self.name); self.ob = bpy.data.objects.new(self.name, v); coll.objects.link(self.ob); v.materials.append(self._mat()); self.pose(0.); return self

    def _mat(self):
        import bpy
        m = bpy.data.materials.new(self.name); m.use_nodes = True; t = m.node_tree; t.nodes.clear(); N, L = t.nodes.new, t.links.new; o = N("ShaderNodeOutputMaterial"); p = N("ShaderNodeVolumePrincipled"); a = N("ShaderNodeAttribute"); a.attribute_name = "density"; ns = N("ShaderNodeTexNoise"); co = N("ShaderNodeTexCoord"); ns.inputs["Scale"].default_value = .42 / max(self.voxel * 4, .3); ns.inputs["Detail"].default_value = 5
        L(co.outputs["Object"], ns.inputs["Vector"]); mr = N("ShaderNodeMapRange"); mr.interpolation_type = "SMOOTHSTEP"; L(ns.outputs[0], mr.inputs[0]); mr.inputs[1].default_value, mr.inputs[2].default_value, mr.inputs[3].default_value, mr.inputs[4].default_value = .36, .64, .12, 1.7
        q = N("ShaderNodeMath"); q.operation = "MULTIPLY"; L(mr.outputs[0], q.inputs[0]); L(a.outputs["Fac"], q.inputs[1]); d = N("ShaderNodeMath"); d.operation = "MULTIPLY"; L(q.outputs[0], d.inputs[0]); d.inputs[1].default_value = self.density; L(d.outputs[0], p.inputs["Density"])
        p.inputs["Density Attribute"].default_value = ""; p.inputs["Color"].default_value = (*self.colour, 1); p.inputs["Anisotropy"].default_value = self.aniso
        if self.glow:
            p.inputs["Emission Color"].default_value = (*self.glow[0], 1); p.inputs["Emission Strength"].default_value = self.glow[1]
        L(p.outputs[0], o.inputs["Volume"]); return m

    def pose(self, t):
        import openvdb, zlib
        os.makedirs(CACHE, exist_ok=True); key = zlib.crc32(repr([(k, v if np.isscalar(v) or isinstance(v, tuple) else np.asarray(v).tolist() if isinstance(v, np.ndarray) else 0) for k, v in self.__dict__.items() if k != "ob"]).encode() + np.asarray(self.source(np.linspace(t - self.life, t, 9)), float).round(3).tobytes())
        f = os.path.join(CACHE, f"{self.name}_{key:08x}_{round(t * 1000):07d}.vdb"); g = None if os.path.exists(f) else self.grid(t)
        if g is None and not os.path.exists(f):
            self.ob.hide_render = True; return self
        self.ob.hide_render = False
        if g:
            D, lo, h = g; q = openvdb.FloatGrid(); q.copyFromArray(D, tolerance=0); q.name = "density"; q.gridClass = openvdb.GridClass.FOG_VOLUME; T = openvdb.createLinearTransform(voxelSize=float(h)); T.postTranslate(tuple(map(float, lo))); q.transform = T; openvdb.write(f, [q])
        self.ob.data.filepath = f; return self


class Spray:
    """Ballistic water drops thrown from `source(t)` with `vel(t)`: thousands of short bright streaks, each a function of its own launch second."""

    def __init__(self, name, source, vel, rate=6000, life=1.1, wind=(0, 0), scatter=(1., 1., 1.4), length=(1.5, 0, .2), on=None, size=(.006, .026), level=0., seed=0, shutter=.012):
        self.__dict__.update(name=name, source=source, vel=vel, rate=rate, life=life, wind=np.r_[wind, 0][:3].astype(float), scatter=scatter, length=length, on=on, size=size, level=level, seed=seed, shutter=shutter); self.N = int(rate * life) + 1; self.ob = None

    def build(self, coll):
        import bpy
        O = np.array([(1, 0, 0), (0, 1, 0), (-1, 0, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)], float); F = np.array([(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4), (1, 0, 5), (2, 1, 5), (3, 2, 5), (0, 3, 5)]); me = bpy.data.meshes.new(self.name); me.from_pydata(np.zeros((self.N * 6, 3)).tolist(), [], (F[None] + 6 * np.arange(self.N)[:, None, None]).reshape(-1, 3).tolist()); self.O = O
        m = bpy.data.materials.get("P992_Craft_Drops") or bpy.data.materials.new("P992_Craft_Drops"); m.use_nodes = True; p = m.node_tree.nodes["Principled BSDF"]; p.inputs["Base Color"].default_value = (.86, .90, .92, 1); p.inputs["Roughness"].default_value = .25; p.inputs["Transmission Weight"].default_value = .35; me.materials.append(m); me.polygons.foreach_set("use_smooth", [True] * len(me.polygons)); self.ob = bpy.data.objects.new(self.name, me); coll.objects.link(self.ob); return self

    def pose(self, t):
        n = np.arange(math.floor(t * self.rate) - self.N + 1, math.floor(t * self.rate) + 1); te = n / self.rate; age = t - te; H = lambda c: np.modf(np.abs(np.sin((n % 99991) * 12.9898 + self.seed * 7.13 + c * 78.233) * 43758.5453))[0]; g = lambda c: np.sqrt(-2 * np.log(np.maximum(H(c), 1e-9))) * np.cos(TAU * H(c + 40)); src = np.asarray(self.source(te), float); v0 = np.broadcast_to(np.asarray(self.vel(te), float), src.shape); d = tg.unit(np.asarray(self.source(te + .05), float) - src)
        gust = .55 + .9 * np.modf(np.abs(np.sin(np.floor(te * 7) * 91.7 + self.seed) * 4375.85))[0]                                    # spray comes in bursts
        p = src - d * (H(1) * self.length[0])[:, None] + [0, 0, self.length[2] * 0]; v = v0 * (gust * (.45 + .75 * H(2)))[:, None] + np.stack([g(3) * self.scatter[0], g(4) * self.scatter[1], np.abs(g(5)) * self.scatter[2]], 1) * .6; k = 1.1; e = (1 - np.exp(-k * age)) / k; w = self.wind - np.array([0, 0, G / k]); x = p + w * age[:, None] + (v - w) * e[:, None]; now = w + (v - w) * np.exp(-k * age)[:, None]
        r = self.size[0] + (self.size[1] - self.size[0]) * H(6) ** 4; r = np.where((x[:, 2] < self.level - .1) | (age < 0) | (age > self.life), 0, r) * (1 if self.on is None else (H(9) < np.asarray(self.on(te)))); L = np.maximum(np.linalg.norm(now, axis=1) * self.shutter, r); a = tg.unit(now); b = tg.unit(np.cross(a, [.3, .1, 1.])); c = np.cross(a, b); O = self.O
        V = x[:, None] + (b[:, None] * O[None, :, :1] + c[:, None] * O[None, :, 1:2]) * r[:, None, None] + a[:, None] * O[None, :, 2:] * np.where(r > 0, L, 0)[:, None, None]; self.ob.data.vertices.foreach_set("co", V.astype(np.float32).ravel()); self.ob.data.update(); return self
