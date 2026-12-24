"""Shared base of World/ambient*.py: one clock, one wind, light meshes rebuilt per frame. See AMBIENT_API.md.

Everything is a function of the scene time t (seconds) and closes over LOOP = 60 s. Meshes that move carry a `velocity` attribute, which Cycles
uses for motion blur. Materials are named AMB_*, objects AMB_*.
"""
import math, os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (HERE, os.path.join(os.path.dirname(HERE), "Effects")):
    if _p not in sys.path:
        sys.path.append(_p)
from vegetation_wind import Wind                       # noqa: E402,F401

LOOP, TAU = 60.0, 2 * math.pi


# ------------------------------------------------------------------ maths (no Blender)
def rng(*k):
    return np.random.default_rng([int(a) & 0xFFFFFFFF for a in k])


def smooth(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


def snap(hz):
    """Frequency rounded to whole cycles per loop, so that it closes."""
    return np.maximum(1, np.round(np.asarray(hz, float) * LOOP)) / LOOP


def wave(t, hz, phase=0.):
    return np.sin(TAU * (snap(hz) * t + phase))


def flutter(t, phase, hz=1.):
    """Irregular -1..1 signal that closes over the loop. phase may be an array."""
    return (wave(t, hz, phase) + .6 * wave(t, 1.63 * hz, 2.7 * phase + .2) + .35 * wave(t, 2.71 * hz, 5.1 * phase + .6)) / 1.6


def since(t, t0):
    """Seconds since the last t0, 0..60."""
    return (np.asarray(t, float) - t0) % LOOP


def rot(axis, a):
    axis = np.asarray(axis, float); a = np.asarray(a, float); axis = axis / np.maximum(np.linalg.norm(axis, axis=-1, keepdims=True), 1e-9)
    x, y, z = np.broadcast_to(axis, a.shape + (3,)).transpose(-1, *range(a.ndim)); o = 0 * x
    K = np.stack([np.stack([o, -z, y], -1), np.stack([z, o, -x], -1), np.stack([-y, x, o], -1)], -2)
    return np.eye(3) + np.sin(a)[..., None, None] * K + (1 - np.cos(a))[..., None, None] * (K @ K)


def rz(a):
    return rot((0, 0, 1.), a)


class Track:
    """Where a vehicle is over the loop. pos (n,3), v (n,) sampled evenly over 60 s without the repeated last sample; step = world shift per lap."""

    def __init__(self, pos, v, yaw=None, step=(0, 0, 0)):
        self.p, self.v, self.step = np.asarray(pos, float), np.asarray(v, float), np.asarray(step, float); self.n = len(self.p); self.hz = self.n / LOOP
        d = np.diff(np.vstack([self.p, self.p[:1] + self.step]), axis=0); self.d = d / np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-9)
        self.yaw = np.arctan2(-self.d[:, 0], self.d[:, 1]) if yaw is None else np.asarray(yaw, float)

    @classmethod
    def from_npz(cls, path, t0=0., keys=("x", "y", "z")):
        """The Porsche (or its camera, keys cam_x...) from Motion's loop.npz."""
        d = np.load(path); f = d["frame"]; q = np.arange(0, 1800, 2.); I = lambda k: np.interp(q, f, d[k]); E = lambda k: float(np.interp(1800, f, d[k]) - np.interp(0, f, d[k]))
        return cls(np.stack([I(k) for k in keys], 1), I("v"), I("yaw"), [E(k) for k in keys])

    def at(self, t):
        u = np.asarray(t, float) * self.hz; k = np.floor(u).astype(int); w = (u - k)[..., None]; P = lambda i: self.p[i % self.n] + (i // self.n)[..., None] * self.step
        return P(k) * (1 - w) + P(k + 1) * w

    def passes(self, pts):
        """For each point: time of closest approach, signed offset (+ right of travel), speed, travel direction."""
        pts = np.atleast_2d(np.asarray(pts, float)); best = np.full(len(pts), 1e18); out = [np.zeros(len(pts)) for _ in range(3)] + [np.zeros((len(pts), 3))]
        for k in ((0,) if not self.step.any() else (-1, 0, 1, 2)):
            for a in range(0, len(pts), 2000):
                q = pts[a:a + 2000, None, :2] - (self.p + k * self.step)[None, :, :2]; D = (q ** 2).sum(-1); i = D.argmin(1); m = D[np.arange(len(i)), i]; j = np.nonzero(m < best[a:a + 2000])[0]
                if len(j):
                    d = self.d[i[j]]; best[a + j] = m[j]; w = q[j, i[j]]; out[0][a + j] = i[j] / self.hz; out[1][a + j] = w[:, 0] * d[:, 1] - w[:, 1] * d[:, 0]; out[2][a + j] = self.v[i[j]]; out[3][a + j] = d
        return out


# ------------------------------------------------------------------ templates: (verts, faces)
def grid(nu, nv):
    i = np.arange((nu - 1) * (nv - 1)); a = i // (nv - 1) * nv + i % (nv - 1); return np.stack([a, a + nv, a + nv + 1, a + 1], 1)


def join(parts):
    V, F, k = [], [], 0
    for v, f in parts:
        V.append(v); F += [tuple(int(i) + k for i in q) for q in f]; k += len(v)
    return np.concatenate(V), F


def box(c, s):
    s = np.asarray(s, float) / 2; v = np.array([(x, y, z) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]) * s + np.asarray(c, float)
    return v, [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]


def tube(path, r, n=8, cap=True):
    p = np.asarray(path, float); r = np.broadcast_to(np.asarray(r, float), (len(p),)); d = np.gradient(p, axis=0); d /= np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-9)
    s = np.cross(d, np.where(np.abs(d[:, 2:]) > .95, [[1., 0, 0]], [[0, 0, 1.]])); s /= np.linalg.norm(s, axis=1, keepdims=True); u = np.cross(s, d); a = np.arange(n) * TAU / n
    v = (p[:, None] + r[:, None, None] * (np.cos(a)[None, :, None] * s[:, None] + np.sin(a)[None, :, None] * u[:, None])).reshape(-1, 3); f = []
    for i in range(len(p) - 1):
        f += [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for j in range(n)]
    if cap:
        f += [tuple(range(n))[::-1], tuple(range((len(p) - 1) * n, len(p) * n))]
    return v, f


def ball(r=1., n=1):
    """Octahedron split n times."""
    v = [(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)]; f = [(0, 2, 4), (2, 1, 4), (1, 3, 4), (3, 0, 4), (2, 0, 5), (1, 2, 5), (3, 1, 5), (0, 3, 5)]; v = [np.array(q, float) for q in v]
    for _ in range(n):
        g = []
        for a, b, c in f:
            k = len(v); v += [v[a] + v[b], v[b] + v[c], v[c] + v[a]]; g += [(a, k, k + 2), (k, b, k + 1), (k + 2, k + 1, c), (k, k + 1, k + 2)]
        f = g; v = [q / np.linalg.norm(q) for q in v]
    return np.array(v) * r, f


def leaf(kind="leaf", curl=.25):
    """Unit length, lies in XY, thin. Kinds leaf, long (plane or willow), petal, paper, cup, bag."""
    if kind == "paper":
        u, v = np.meshgrid(np.linspace(-.5, .5, 5), np.linspace(-.36, .36, 4), indexing="ij"); z = curl * (.5 * u * u + .35 * np.sin(5 * u + 3 * v) * v)
        return np.stack([u, v, z - z.min()], -1).reshape(-1, 3), grid(5, 4)
    if kind == "cup":
        a, b = tube([(-.5, 0, .24), (.5, 0, .30)], (.24, .34), 12, False); return a, b + [tuple(range(12))[::-1]]
    if kind == "bag":
        v, f = ball(.5, 2); q = 1 + .28 * np.sin(9 * v[:, 0] + 4 * v[:, 2]) * np.cos(7 * v[:, 1]); v = v * q[:, None] * [1, .75, .45]; return v - [0, 0, v[:, 2].min()], f
    w = dict(leaf=.32, long=.17, petal=.40)[kind]; u = np.linspace(0, 1, 6); h = w * np.sin(np.pi * u ** .8) ** .8 + .004
    if kind == "leaf": h *= 1 + .18 * np.cos(u * 21)
    z = curl * (u - .5) ** 2; V = np.stack([np.stack([u - .5, s * h, z + abs(s) * h * .5 * curl], -1) for s in (-1, 0, 1)], 1).reshape(-1, 3); return V - [0, 0, V[:, 2].min()], grid(6, 3)


# ------------------------------------------------------------------ Blender side
def mesh(name, V, F, mats=(), mi=None, shade=False, uv=None, color=None, **attrs):
    import bpy
    V = np.asarray(V, np.float32).reshape(-1, 3); me = bpy.data.meshes.new("AMB_" + name); me.vertices.add(len(V)); me.vertices.foreach_set("co", V.ravel())
    if isinstance(F, np.ndarray):
        n, k = F.shape; flat, start = F.ravel(), np.arange(0, n * k, k)
    else:
        c = np.array([len(f) for f in F]); flat = np.fromiter((i for f in F for i in f), int, c.sum()); start = np.concatenate([[0], np.cumsum(c)[:-1]]); n = len(F)
    me.loops.add(len(flat)); me.loops.foreach_set("vertex_index", flat.astype(np.int32)); me.polygons.add(n); me.polygons.foreach_set("loop_start", start.astype(np.int32)); me.update(calc_edges=True)
    me.polygons.foreach_set("use_smooth", np.full(n, shade))
    for m in mats: me.materials.append(m)
    if mi is not None: me.polygons.foreach_set("material_index", np.asarray(mi, np.int32))
    if uv is not None: me.uv_layers.new(name="UVMap").data.foreach_set("uv", np.asarray(uv, np.float32)[flat].ravel())
    if color is not None:
        a = me.attributes.new("Col", "FLOAT_COLOR", "POINT"); c = np.ones((len(V), 4), np.float32); c[:, :3] = color; a.data.foreach_set("color", c.ravel())
    for k, v in attrs.items(): me.attributes.new(k, "FLOAT", "POINT").data.foreach_set("value", np.broadcast_to(np.asarray(v, np.float32), (len(V),)).copy())
    return me


def put(me, k, a):
    me.attributes[k].data.foreach_set("value", np.asarray(a, np.float32).ravel())


class Dyn:
    """Mesh whose vertices come from verts(t). Any effect may return one; `pose(t)` writes the frame."""
    DT = 1 / 120

    def __init__(self, name, verts, F, col, mats, copies=(), **k):
        import bpy
        self.verts = verts; self.me = mesh(name, verts(0.), F, mats, **k); self.me.attributes.new("velocity", "FLOAT_VECTOR", "POINT"); self.obs = [bpy.data.objects.new("AMB_" + name, self.me)]
        for o in copies:
            q = bpy.data.objects.new("AMB_" + name, self.me); q.location = [float(a) for a in o]; self.obs.append(q)
        for o in self.obs: col.objects.link(o)

    def pose(self, t):
        a, b, c = (np.asarray(self.verts(x % LOOP), np.float32) for x in (t - self.DT, t, t + self.DT)); v = (c - a) / (2 * self.DT); v[np.linalg.norm(v, axis=1) > 90] = 0
        self.me.vertices.foreach_set("co", b.ravel()); self.me.attributes["velocity"].data.foreach_set("vector", v.ravel()); self.me.update()


class Fixed:
    """A mesh that stands still (its copies ride on `copies`)."""
    def __init__(self, name, V, F, col, mats, copies=(), **k):
        import bpy
        self.me = mesh(name, V, F, mats, **k); self.obs = []
        for o in [(0, 0, 0), *copies]:
            q = bpy.data.objects.new("AMB_" + name, self.me); q.location = [float(a) for a in o]; col.objects.link(q); self.obs.append(q)

    def pose(self, t):
        pass


class Swarm(Dyn):
    """Many small pieces in one mesh. state(t) -> positions (n,3), rotations (n,3,3), sizes (n,) or (n,3)."""

    def __init__(self, name, templates, pick, state, col, mat, colors=None, copies=(), shade=True):
        L, own, F, uv, k = [], [], [], [], 0; T = [(np.asarray(v, float), [tuple(map(int, f)) for f in q]) for v, q in templates]
        for i, j in enumerate(pick):
            v, f = T[int(j)]; L.append(v); own.append(np.full(len(v), i)); F += [tuple(a + k for a in q) for q in f]; k += len(v)
        L, own = np.concatenate(L), np.concatenate(own); self.state = state

        def verts(t):
            P, R, S = state(t); S = np.asarray(S, float); S = S[:, None] if S.ndim == 1 else S
            return np.einsum("nij,nj->ni", R[own], L * S[own]) + P[own]
        super().__init__(name, verts, F, col, [mat], copies, shade=shade, uv=L[:, :2], color=None if colors is None else np.asarray(colors)[own], seed=rng(len(pick), 5).random(len(pick))[own]); self.own = own


# ------------------------------------------------------------------ materials
def material(name, own=False):
    """(material, tree) or (material, None) when it exists already. own: always a new one, for effects whose settings differ per use."""
    import bpy
    from nodes import fresh_material
    if own: name = bpy.data.materials.new("AMB_" + name).name[4:]; return fresh_material("AMB_" + name)
    m = bpy.data.materials.get("AMB_" + name)
    return (m, None) if m else fresh_material("AMB_" + name)


def node(t, kind, *sockets, **props):
    n = t.nodes.new(kind)
    for k, v in props.items(): setattr(n, k, v)
    for k, v in sockets:
        s = n.inputs[k]
        if hasattr(v, "s"): v = v.s
        if hasattr(v, "is_output"): t.links.new(v, s)
        elif isinstance(v, (tuple, list)) and len(v) == 3 and s.type == "RGBA": s.default_value = (*v, 1)
        else: s.default_value = v
    return n


def attr(t, name, kind="GEOMETRY"):
    from nodes import S
    n = node(t, "ShaderNodeAttribute", attribute_name=name, attribute_type=kind); return S(t, n.outputs["Fac"]), n.outputs["Color"]


def surface(t, shader, alpha=None):
    out = t.nodes.new("ShaderNodeOutputMaterial")
    if alpha is not None:
        shader = node(t, "ShaderNodeMixShader", (0, alpha), (1, t.nodes.new("ShaderNodeBsdfTransparent").outputs[0]), (2, shader)).outputs[0]
    t.links.new(shader, out.inputs["Surface"])


def pbr(t, color, rough=.7, **k):
    return node(t, "ShaderNodeBsdfPrincipled", ("Base Color", color), ("Roughness", rough), *[(a.replace("_", " "), b) for a, b in k.items()]).outputs[0]


def plain(name, color, rough=.6, metal=0., **k):
    m, t = material(name)
    if t: surface(t, pbr(t, color, rough, Metallic=metal, **k))
    return m


def thin(name, through=.35, rough=.75):
    """Leaves, petals, paper and cloth: colour from the Col attribute, some light passes through."""
    m, t = material(name)
    if t:
        c = attr(t, "Col")[1]; tr = node(t, "ShaderNodeBsdfTranslucent", (0, c)).outputs[0]
        surface(t, node(t, "ShaderNodeMixShader", (0, through), (1, pbr(t, c, rough, Specular_IOR_Level=.3)), (2, tr)).outputs[0])
    return m


def drift(t, vec, scale, detail=3., rough=.55, stretch=None):
    """Noise carried by the air that closes exactly: two copies one loop apart, cross-faded. Its value nodes are written by `flow`."""
    from nodes import S, value, noise
    import bpy
    names = [n.name for n in t.nodes]
    V = {k: (S(t, t.nodes[k].outputs[0]) if k in names else value(t, k, d)) for k, d in dict(ax=0, ay=0, bx=0, by=0, w=0, norm=1).items()}; out = []
    for x, y in (("ax", "ay"), ("bx", "by")):
        c = node(t, "ShaderNodeCombineXYZ", (0, V[x]), (1, V[y])).outputs[0]; v = node(t, "ShaderNodeVectorMath", (0, vec), (1, c), operation="SUBTRACT").outputs[0]
        if stretch: v = node(t, "ShaderNodeVectorMath", (0, v), (1, stretch), operation="MULTIPLY").outputs[0]
        out.append(noise(t, v, scale, detail, rough))
    return ((out[0] - .5) * (1.0 - V["w"]) + (out[1] - .5) * V["w"]) / V["norm"] + .5


def flow(mat, t, vel):
    """Move the `drift` noise of a material to time t; vel = (vx, vy) in the units of its coordinates per second."""
    from nodes import set_values
    t = t % LOOP; w = t / LOOP; set_values(mat.node_tree, ax=vel[0] * t, ay=vel[1] * t, bx=vel[0] * (t - LOOP), by=vel[1] * (t - LOOP), w=w, norm=math.sqrt(w * w + (1 - w) ** 2))


def only_camera(o, shadow=False):
    """Cards and glows: seen by the camera (and mirrors), never part of the light of the scene."""
    o.visible_diffuse = o.visible_transmission = o.visible_volume_scatter = False; o.visible_shadow = shadow


def puff_shader(t, color, alpha, sun, glow=0.):
    """Thin smoke or powder on a camera-facing sheet, lit as if it were round: the shading normal looks towards the sun and the sky, not at the camera."""
    n = np.asarray(sun, float) * .75 + (0, 0, .45); n = tuple(float(a) for a in n / np.linalg.norm(n)); m = tuple(-a for a in n); N = lambda v: node(t, "ShaderNodeCombineXYZ", (0, v[0]), (1, v[1]), (2, v[2])).outputs[0]
    a, b = node(t, "ShaderNodeBsdfDiffuse", (0, color), ("Normal", N(n))).outputs[0], node(t, "ShaderNodeBsdfTranslucent", (0, color), ("Normal", N(m))).outputs[0]; surface(t, node(t, "ShaderNodeMixShader", (0, .5), (1, a), (2, b)).outputs[0], alpha)


def face_camera(o, eye, full=False):
    """Turn a sheet (local X right, Z up) to the point eye; only about the vertical unless full."""
    d = np.asarray(eye, float) - np.array(o.location); o.rotation_mode = "XYZ"; o.rotation_euler = (-math.atan2(d[2], math.hypot(d[0], d[1])) if full else 0., 0., math.atan2(d[0], -d[1]))
