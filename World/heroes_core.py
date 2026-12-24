"""heroes_core: maths, rig and Blender helpers shared by heroes*.py and creatures_fx*.py (see HEROES_API.md).

Everything is a pure function of event time: plans are numpy arrays sampled per frame and written as
per-frame keys, so any frame renders alone. Local frame: +Y travel, +X right, +Z up, metres, seconds.
Only functions that receive a Ctx (or are named bl_*) import bpy.
"""
import math
import numpy as np

G = 9.81
UP = np.array([0.0, 0.0, 1.0])
EVENTS = {}


def register(name, plan, build, test=None, doc=""):
    EVENTS[name] = dict(plan=plan, build=build, test=test or {}, doc=doc)


# ---------------------------------------------------------------- maths
def h01(seed, *k):
    x = (int(seed) * 374761393 + sum((int(a) + 1) * p for a, p in zip(k, (668265263, 2246822519, 3266489917, 40503)))) & 0xFFFFFFFF
    x = ((x ^ (x >> 13)) * 1274126177) & 0xFFFFFFFF
    x ^= x >> 16
    return x / 4294967296.0


def hr(seed, k, a, b):
    return a + (b - a) * h01(seed, k)


def sstep(x, a=0.0, b=1.0):
    x = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return x * x * (3 - 2 * x)


def bump(x, a, b, c, d):
    return sstep(x, a, b) * (1 - sstep(x, c, d))


def noise(t, seed, freq=1.0, octaves=3):
    """Smooth 1D noise, about -1..1, pure function of t."""
    t = np.asarray(t, float)
    out = np.zeros_like(t)
    amp, tot = 1.0, 0.0
    for o in range(octaves):
        f = freq * 1.93 ** o
        out += amp * (np.sin(6.2832 * f * t + 6.2832 * h01(seed, o, 1)) + 0.6 * np.sin(6.2832 * f * 1.618 * t + 6.2832 * h01(seed, o, 2))) / 1.6
        tot += amp
        amp *= 0.5
    return out / tot


def unit(v):
    v = np.asarray(v, float)
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def rot(axis, ang):
    ang = np.asarray(ang, float)
    a = np.broadcast_to(unit(axis), ang.shape + (3,))
    c = np.cos(ang)[..., None, None]
    s = np.sin(ang)[..., None, None]
    x, y, z = a[..., 0], a[..., 1], a[..., 2]
    o = np.zeros_like(x)
    K = np.stack([np.stack([o, -z, y], -1), np.stack([z, o, -x], -1), np.stack([-y, x, o], -1)], -2)
    return c * np.eye(3) + s * K + (1 - c) * (a[..., :, None] * a[..., None, :])


def rx(a): return rot((1, 0, 0), a)
def ry(a): return rot((0, 1, 0), a)
def rz(a): return rot((0, 0, 1), a)


def align(a, b):
    """Minimal rotation taking unit vector a (3,) onto b (...,3)."""
    a = unit(a)
    b = unit(b)
    ab = np.broadcast_to(a, b.shape)
    ax = np.cross(ab, b)
    s = np.linalg.norm(ax, axis=-1)
    c = (ab * b).sum(-1)
    alt = np.cross(a, UP) if abs(a[2]) < 0.9 else np.cross(a, (1.0, 0, 0))
    ax = np.where(s[..., None] < 1e-6, alt, ax)
    return rot(ax, np.arctan2(s, c))


def frame(up, right):
    """Rotation with columns (right, forward, up); `up` is exact, `right` is a hint."""
    z = unit(up)
    right = np.broadcast_to(np.asarray(right, float), z.shape)
    x = unit(right - (right * z).sum(-1, keepdims=True) * z)
    return np.stack([x, np.cross(z, x), z], -1)


def frame_fwd(fwd, up=UP, bank=0.0):
    """Rotation whose +Y is `fwd`, +Z close to `up`, rolled by bank (rad, + = right wing down)."""
    y = unit(fwd)
    up = np.broadcast_to(np.asarray(up, float), y.shape)
    z = unit(up - (up * y).sum(-1, keepdims=True) * y)
    R = np.stack([np.cross(y, z), y, z], -1)
    return R @ ry(bank) if np.any(bank) else R


def quat(R):
    R = np.asarray(R, float)
    m = lambda i, j: R[..., i, j]
    t = m(0, 0) + m(1, 1) + m(2, 2)
    q = np.empty(R.shape[:-2] + (4,))
    c0 = t > 0
    c1 = ~c0 & (m(0, 0) >= m(1, 1)) & (m(0, 0) >= m(2, 2))
    c2 = ~c0 & ~c1 & (m(1, 1) >= m(2, 2))
    c3 = ~(c0 | c1 | c2)
    sq = lambda v: np.sqrt(np.maximum(v, 1e-12)) * 2
    for c, f in ((c0, lambda s: (.25 * s, (m(2, 1) - m(1, 2)) / s, (m(0, 2) - m(2, 0)) / s, (m(1, 0) - m(0, 1)) / s)),
                 (c1, lambda s: ((m(2, 1) - m(1, 2)) / s, .25 * s, (m(0, 1) + m(1, 0)) / s, (m(0, 2) + m(2, 0)) / s)),
                 (c2, lambda s: ((m(0, 2) - m(2, 0)) / s, (m(0, 1) + m(1, 0)) / s, .25 * s, (m(1, 2) + m(2, 1)) / s)),
                 (c3, lambda s: ((m(1, 0) - m(0, 1)) / s, (m(0, 2) + m(2, 0)) / s, (m(1, 2) + m(2, 1)) / s, .25 * s))):
        s = sq((t + 1, 1 + m(0, 0) - m(1, 1) - m(2, 2), 1 + m(1, 1) - m(0, 0) - m(2, 2), 1 + m(2, 2) - m(0, 0) - m(1, 1))[[c0 is c, c1 is c, c2 is c, c3 is c].index(True)])
        q[c] = np.stack(f(s), -1)[c]
    q = unit(q)
    if q.ndim == 2 and len(q) > 1:
        sg = np.sign((q[1:] * q[:-1]).sum(-1))
        sg[sg == 0] = 1
        q[1:] *= np.cumprod(sg)[:, None]
    return q


def deriv(P, dt):
    return np.gradient(P, dt, axis=0)


def smooth_t(A, n):
    """Box filter along time with edge padding (n samples)."""
    n = int(n)
    if n < 2:
        return A
    k = np.ones(n) / n
    pad = np.concatenate([np.repeat(A[:1], n, 0), A, np.repeat(A[-1:], n, 0)], 0)
    out = np.stack([np.convolve(pad[:, i], k, mode="same") for i in range(A.shape[1])], 1) if A.ndim == 2 else np.convolve(pad, k, mode="same")
    return out[n:-n]


def delayed(A, shift):
    """A (T,...) sampled `shift` frames earlier (fractional, clamped)."""
    T = len(A)
    idx = np.clip(np.arange(T) - shift, 0, T - 1)
    i0 = np.floor(idx).astype(int)
    i1 = np.minimum(i0 + 1, T - 1)
    f = (idx - i0).reshape((-1,) + (1,) * (A.ndim - 1))
    return A[i0] * (1 - f) + A[i1] * f


def trail_chain(root, vel, t, n, dl, seed, tau=0.05, drag=0.02, weight=1.0, flutter=0.25, wind=(0, 0, 0), fl_freq=2.2, bias=None):
    """Cloth/ribbon chain: each link points where drag (relative wind, delayed along the chain) and weight pull it.
    root, vel (T,3). Returns nodes (n+1,T,3) and link directions (n,T,3). bias (3,) or (T,3) is added to the pull."""
    dtf = t[1] - t[0]
    nodes = [root]
    dirs = []
    for k in range(n):
        vr = np.asarray(wind, float) - delayed(vel, k * tau / dtf)
        sp = np.linalg.norm(vr, axis=1, keepdims=True)
        d = vr * sp * drag + np.array([0, 0, -weight])
        if bias is not None:
            d = d + bias
        d = unit(d)
        side = unit(np.cross(d, UP + 1e-3))
        up2 = np.cross(side, d)
        a = flutter * (k + 1) / n * np.clip(sp / 8.0, 0.15, 1.5)
        d = unit(d + a * (noise(t * fl_freq - k * 0.11, seed * 7 + 1)[:, None] * side + noise(t * fl_freq * 1.3 - k * 0.13, seed * 7 + 2)[:, None] * up2))
        dirs.append(d)
        nodes.append(nodes[-1] + dl * d)
    return np.stack(nodes), np.stack(dirs)


# ---------------------------------------------------------------- skeleton
class Skel:
    """Bones with rest head/tail. Posing: give every bone a global rotation G[name] (T,3,3) meaning
    'rest-pose vectors of this bone are rotated by G'; joints follow parents; parentless bones take J from roots."""

    def __init__(s):
        s.n, s.par, s.h, s.tl = [], [], [], []

    def add(s, name, parent, head, tail):
        s.n.append(name)
        s.par.append(s.n.index(parent) if parent else -1)
        s.h.append(np.array(head, float))
        s.tl.append(np.array(tail, float))
        return s

    def i(s, name): return s.n.index(name)
    def dir(s, name): return unit(s.tl[s.i(name)] - s.h[s.i(name)])
    def length(s, name): return float(np.linalg.norm(s.tl[s.i(name)] - s.h[s.i(name)]))

    def solve(s, roots, Gd):
        J = {}
        for k, name in enumerate(s.n):
            if name not in Gd:
                continue
            p = s.par[k]
            J[name] = roots[name] if p < 0 else J[s.n[p]] + np.einsum("tij,j->ti", Gd[s.n[p]], s.h[k] - s.h[p])
        return J

    def pt(s, name, Gd, J, p):
        return J[name] + np.einsum("tij,j->ti", Gd[name], np.asarray(p, float) - s.h[s.i(name)])

    def tip(s, name, Gd, J):
        return s.pt(name, Gd, J, s.tl[s.i(name)])

    def chain(s, prefix, nodes, right, Gd, roots):
        """Free chain bones prefix0..n-1 following nodes (n+1,T,3); rest direction of each bone maps onto its link."""
        for k in range(len(nodes) - 1):
            nm = f"{prefix}{k}"
            d = unit(nodes[k + 1] - nodes[k])
            rd = s.dir(nm)
            # rest frame: up = -rest dir, right = +X ; posed frame: up = -d, right = hint
            R0 = frame(-rd, np.array([1.0, 0, 0]) if abs(rd[0]) < 0.9 else np.array([0, 1.0, 0]))
            Gd[nm] = frame(-d, right) @ R0.T
            roots[nm] = nodes[k]


# ---------------------------------------------------------------- mesh parts (numpy)
def tube(path, rx_, ry_=None, right=(1, 0, 0), seg=12, cap=True):
    path = np.asarray(path, float)
    n = len(path)
    rx_ = np.broadcast_to(np.asarray(rx_, float), (n,))
    ry_ = rx_ if ry_ is None else np.broadcast_to(np.asarray(ry_, float), (n,))
    tg = unit(np.gradient(path, axis=0))
    right = np.asarray(right, float)
    x = unit(right - (tg @ right)[:, None] * tg)
    y = np.cross(tg, x)
    a = np.linspace(0, 2 * np.pi, seg, endpoint=False)
    V = (path[:, None] + rx_[:, None, None] * np.cos(a)[None, :, None] * x[:, None] + ry_[:, None, None] * np.sin(a)[None, :, None] * y[:, None]).reshape(-1, 3)
    F = [(i * seg + j, i * seg + (j + 1) % seg, (i + 1) * seg + (j + 1) % seg, (i + 1) * seg + j) for i in range(n - 1) for j in range(seg)]
    if cap:
        V = np.vstack([V, path[0], path[-1]])
        c0, c1 = n * seg, n * seg + 1
        F += [(c0, (j + 1) % seg, j) for j in range(seg)] + [(c1, (n - 1) * seg + j, (n - 1) * seg + (j + 1) % seg) for j in range(seg)]
    return V, F


def ellipsoid(c, r, R=None, nu=14, nv=9):
    th = np.linspace(0, np.pi, nv + 1)[1:-1]
    ph = np.linspace(0, 2 * np.pi, nu, endpoint=False)
    P = np.stack([np.outer(np.sin(th), np.cos(ph)), np.outer(np.sin(th), np.sin(ph)), np.outer(np.cos(th), np.ones(nu))], -1).reshape(-1, 3)
    P = np.vstack([P, [0, 0, 1], [0, 0, -1]]) * np.asarray(r, float)
    if R is not None:
        P = P @ np.asarray(R).T
    V = P + np.asarray(c, float)
    m = nv - 1
    F = [(i * nu + j, (i + 1) * nu + j, (i + 1) * nu + (j + 1) % nu, i * nu + (j + 1) % nu) for i in range(m - 1) for j in range(nu)]
    t, b = m * nu, m * nu + 1
    F += [(t, j, (j + 1) % nu) for j in range(nu)] + [(b, (m - 1) * nu + (j + 1) % nu, (m - 1) * nu + j) for j in range(nu)]
    return V, F


def sheet(P):
    P = np.asarray(P, float)
    nu, nv = P.shape[:2]
    F = [(i * nv + j, (i + 1) * nv + j, (i + 1) * nv + j + 1, i * nv + j + 1) for i in range(nu - 1) for j in range(nv - 1)]
    return P.reshape(-1, 3), F


def join(parts):
    V, F, o = [], [], 0
    for v, f in parts:
        V.append(np.asarray(v, float))
        F += [tuple(i + o for i in q) for q in f]
        o += len(v)
    return np.vstack(V), F


def seg_dist(V, a, b):
    ab = b - a
    t = np.clip(((V - a) @ ab) / max(ab @ ab, 1e-12), 0, 1)
    return np.linalg.norm(V - (a + t[:, None] * ab), axis=1)


def bone_weights(V, sk, names=None, sigma=0.05, bias=None):
    names = list(names or sk.n)
    D = np.stack([seg_dist(V, sk.h[sk.i(n)], sk.tl[sk.i(n)]) - (bias or {}).get(n, 0.0) for n in names], 1)
    D = np.maximum(D, 0)
    W = np.exp(-((D - D.min(1, keepdims=True)) / sigma) ** 2)
    W[W < 0.03] = 0
    return names, W / W.sum(1, keepdims=True)


# ---------------------------------------------------------------- Blender helpers
class Ctx:
    def __init__(s, name, coll, root, frames, fps, seed):
        s.name, s.coll, s.root, s.frames, s.fps, s.seed, s.objs = name, coll, root, frames, fps, seed, []

    def obj(s, name, data, parent=None):
        import bpy
        ob = bpy.data.objects.new(f"{s.name}_{name}", data)
        s.coll.objects.link(ob)
        ob.parent = parent or s.root
        s.objs.append(ob)
        return ob


def bl_mesh(name, V, F, smooth=True):
    import bpy
    me = bpy.data.meshes.new(name)
    me.from_pydata(np.asarray(V, float).tolist(), [], [tuple(int(i) for i in f) for f in F])
    if smooth:
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.update()
    return me


def bl_fuse(name, parts, voxel, smooth=4):
    """Fuse closed parts into one skin with a voxel remesh; returns a new mesh."""
    import bpy
    V, F = join(parts)
    tmp = bpy.data.objects.new("hx_tmp", bl_mesh("hx_tmp", V, F))
    bpy.context.scene.collection.objects.link(tmp)
    m = tmp.modifiers.new("r", "REMESH"); m.mode = "VOXEL"; m.voxel_size = voxel; m.adaptivity = 0
    if smooth:
        sm = tmp.modifiers.new("s", "SMOOTH"); sm.factor = 0.5; sm.iterations = smooth
    me = bpy.data.meshes.new_from_object(tmp.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    me.name = name
    old = tmp.data
    bpy.data.objects.remove(tmp); bpy.data.meshes.remove(old)
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    return me


def bl_verts(me):
    v = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get("co", v)
    return v.reshape(-1, 3)


def bl_set_verts(me, V):
    me.vertices.foreach_set("co", np.asarray(V, float).ravel())
    me.update()


def bl_color(me, C, name="Col"):
    C = np.asarray(C, float)
    if C.shape[1] == 3:
        C = np.hstack([C, np.ones((len(C), 1))])
    a = me.color_attributes.new(name, "FLOAT_COLOR", "POINT")
    a.data.foreach_set("color", C.ravel())


def _setin(node, **kw):
    for k, v in kw.items():
        k = k.replace("_", " ")
        if k in node.inputs:
            node.inputs[k].default_value = v


def bl_mat(name, rough=0.6, sheen=0.0, metallic=0.0, coat=0.0, translucent=0.0, spec=0.5, color=None, grime=0.0):
    """Principled material reading the point colour attribute 'Col' (or a fixed colour)."""
    import bpy
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bs = nt.nodes["Principled BSDF"]
    _setin(bs, Roughness=rough, Metallic=metallic, Sheen_Weight=sheen, Coat_Weight=coat, Specular_IOR_Level=spec)
    if color is None:
        at = nt.nodes.new("ShaderNodeAttribute"); at.attribute_name = "Col"
        src = at.outputs["Color"]
    else:
        rgb = nt.nodes.new("ShaderNodeRGB"); rgb.outputs[0].default_value = (*color, 1)
        src = rgb.outputs[0]
    if grime:
        nz = nt.nodes.new("ShaderNodeTexNoise"); _setin(nz, Scale=grime, Detail=6.0, Roughness=0.6)
        mx = nt.nodes.new("ShaderNodeMix"); mx.data_type = "RGBA"; mx.blend_type = "MULTIPLY"; mx.inputs[0].default_value = 0.55
        nt.links.new(src, mx.inputs[6]); nt.links.new(nz.outputs[0], mx.inputs[7])
        src = mx.outputs[2]
    nt.links.new(src, bs.inputs["Base Color"])
    if translucent:
        tr = nt.nodes.new("ShaderNodeBsdfTranslucent"); nt.links.new(src, tr.inputs[0])
        mix = nt.nodes.new("ShaderNodeMixShader"); mix.inputs[0].default_value = translucent
        out = nt.nodes["Material Output"]
        nt.links.new(bs.outputs[0], mix.inputs[1]); nt.links.new(tr.outputs[0], mix.inputs[2]); nt.links.new(mix.outputs[0], out.inputs[0])
    return m


def bl_mat_soft(name, color=(1, 1, 1), noise_scale=0.6, emit=0.0):
    """Soft puff/trail surface: alpha = strength(object colour alpha) x edge fade x noise. For spray, breath, smoke, dust.
    Trails: attribute 'birth' (seconds) and node 'Now' (keyed event time) fade and widen the trail with age."""
    import bpy
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    N, L = nt.nodes, nt.links
    bs = N["Principled BSDF"]
    _setin(bs, Roughness=1.0, Specular_IOR_Level=0.0, Base_Color=(*color, 1), Subsurface_Weight=0.0)
    if emit:
        _setin(bs, Emission_Color=(*color, 1), Emission_Strength=emit)
    lw = N.new("ShaderNodeLayerWeight"); lw.inputs[0].default_value = 0.5
    oi = N.new("ShaderNodeObjectInfo")
    nz = N.new("ShaderNodeTexNoise"); _setin(nz, Scale=noise_scale, Detail=5.0, Roughness=0.65)
    tc = N.new("ShaderNodeTexCoord"); L.new(tc.outputs["Object"], nz.inputs["Vector"])
    now = N.new("ShaderNodeValue"); now.name = "Now"; now.outputs[0].default_value = 1e-3
    at = N.new("ShaderNodeAttribute"); at.attribute_name = "birth"
    life = N.new("ShaderNodeValue"); life.name = "Life"; life.outputs[0].default_value = 6.0

    def mth(op, a, b=None, clamp=False):
        n = N.new("ShaderNodeMath"); n.operation = op; n.use_clamp = clamp
        for i, v in enumerate((a, b)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            else:
                L.new(v, n.inputs[i])
        return n.outputs[0]
    age = mth("DIVIDE", mth("SUBTRACT", now.outputs[0], at.outputs["Fac"]), life.outputs[0])        # 0..1 over life
    born = mth("GREATER_THAN", age, 0.0)
    fade = mth("SUBTRACT", 1.0, age, clamp=True)
    facing = mth("SUBTRACT", 1.0, lw.outputs["Facing"])                                             # 1 centre, 0 rim
    widen = mth("ADD", 0.25, mth("MULTIPLY", age, 0.75, clamp=True))                                 # visible core grows with age
    core = mth("DIVIDE", mth("SUBTRACT", facing, mth("SUBTRACT", 1.0, widen)), widen, clamp=True)
    core = mth("MULTIPLY", core, core)
    nzc = mth("MULTIPLY", mth("SUBTRACT", nz.outputs["Fac"], 0.36, clamp=True), 3.0, clamp=True)
    a = mth("MULTIPLY", mth("MULTIPLY", core, nzc), mth("MULTIPLY", mth("MULTIPLY", born, fade), oi.outputs["Alpha"]), clamp=True)
    L.new(a, bs.inputs["Alpha"])
    return m


class Anim:
    """Fast per-frame keys on one ID (Blender 5 layered actions)."""

    def __init__(s, idb):
        import bpy
        ad = idb.animation_data or idb.animation_data_create()
        if ad.action is None:
            act = bpy.data.actions.new(idb.name + "_hx")
            ad.action = act
            ad.action_slot = act.slots.new(id_type=idb.id_type, name=idb.name)
            act.layers.new("L").strips.new(type="KEYFRAME")
        s.cb = ad.action.layers[0].strips[0].channelbag(ad.action_slot, ensure=True)

    def key(s, path, index, frames, vals, const=False):
        fc = s.cb.fcurves.new(path, index=index)
        n = len(frames)
        fc.keyframe_points.add(n)
        co = np.empty(n * 2)
        co[0::2] = frames
        co[1::2] = vals
        fc.keyframe_points.foreach_set("co", co)
        fc.keyframe_points.foreach_set("interpolation", np.full(n, 0 if const else 1, dtype=np.int32))
        fc.update()

    def vec(s, path, frames, A):
        A = np.asarray(A, float)
        for i in range(A.shape[1]):
            s.key(path, i, frames, A[:, i])


def bl_armature(ctx, name, sk):
    import bpy
    arm = bpy.data.armatures.new(f"{ctx.name}_{name}")
    ob = ctx.obj(name, arm)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode="EDIT")
    for k, n in enumerate(sk.n):
        b = arm.edit_bones.new(n)
        b.head, b.tail = sk.h[k], sk.tl[k]
    bpy.ops.object.mode_set(mode="OBJECT")
    return ob


def bl_key_armature(ob, sk, Gd, J, frames):
    an = Anim(ob)
    for k, n in enumerate(sk.n):
        Rr = np.array(ob.data.bones[n].matrix_local.to_3x3())
        q = quat(np.einsum("ji,tjk,kl->til", Rr, Gd[n], Rr))
        loc = (J[n] - sk.h[k]) @ Rr
        an.vec(f'pose.bones["{n}"].location', frames, loc)
        an.vec(f'pose.bones["{n}"].rotation_quaternion', frames, q)


def bl_skin(ob, arm, names, W):
    for b, n in enumerate(names):
        vg = ob.vertex_groups.new(name=n)
        idx = np.nonzero(W[:, b] > 0)[0]
        for i in idx:
            vg.add([int(i)], float(W[i, b]), "REPLACE")
    m = ob.modifiers.new("arm", "ARMATURE")
    m.object = arm


def bl_key_obj(ob, frames, loc=None, R=None, scale=None, alpha=None):
    an = Anim(ob)
    if loc is not None:
        an.vec("location", frames, loc)
    if R is not None:
        ob.rotation_mode = "QUATERNION"
        an.vec("rotation_quaternion", frames, quat(R))
    if scale is not None:
        scale = np.asarray(scale, float)
        an.vec("scale", frames, scale if scale.ndim == 2 else np.repeat(scale[:, None], 3, 1))
    if alpha is not None:
        an.key("color", 3, frames, alpha)


def bl_key_shape(me, frames, **vals):
    an = Anim(me.shape_keys)
    for k, v in vals.items():
        an.key(f'key_blocks["{k}"].value', 0, frames, np.clip(v, 0, 1))


def bl_shape(ob, name, V):
    if ob.data.shape_keys is None:
        ob.shape_key_add(name="Basis")
    k = ob.shape_key_add(name=name)
    k.data.foreach_set("co", np.asarray(V, float).ravel())
    return k


def bl_segments(ctx, name, nodes, radius, mat, frames, visible=None):
    """Thin line through nodes (K+1,T,3): K cylinders keyed per frame (taut lines, cables)."""
    K, T = nodes.shape[0] - 1, nodes.shape[1]
    V, F = tube([(0, 0, 0), (0, 0, 1)], 1.0, seg=6, cap=False)
    me = bl_mesh(f"{ctx.name}_{name}", V, F)
    me.materials.append(mat)
    for k in range(K):
        a, b = nodes[k], nodes[k + 1]
        ln = np.linalg.norm(b - a, axis=1)
        vis = (ln > 1e-3) if visible is None else (visible & (ln > 1e-3))
        sc = np.stack([np.full(T, radius), np.full(T, radius), ln], 1) * vis[:, None]
        ob = ctx.obj(f"{name}{k}", me)
        bl_key_obj(ob, frames, loc=a, R=align(UP, np.where(ln[:, None] > 1e-3, b - a, UP)), scale=sc)


def puff_mesh(name, r=1.0, layers=1):
    parts = [ellipsoid((0, 0, 0), np.array([1, 1, 1]) * r * (1 - 0.28 * i), nu=16, nv=10) for i in range(layers)]
    V, F = join(parts)
    return bl_mesh(name, V, F)


def bl_puffs(ctx, name, t, births, pos, vel, size0, size1, life, strength, mat, seed=1, stretch=(1, 1, 1), rise=0.0):
    """Soft puffs: puff i appears at births[i] at pos[i], drifts with vel[i], grows size0->size1, fades over life."""
    import bpy
    me = puff_mesh(f"{ctx.name}_{name}")
    me.materials.append(mat)
    out = []
    for i, tb in enumerate(births):
        age = (t - tb) / life
        on = (age >= 0) & (age <= 1)
        a = np.clip(age, 0, 1)
        sz = (size0 + (size1 - size0) * np.sqrt(a)) * on
        p = np.asarray(pos[i]) + np.asarray(vel[i]) * (t - tb)[:, None] * on[:, None] + np.array([0, 0, rise])[None] * (1 - np.exp(-3 * a))[:, None]
        ob = ctx.obj(f"{name}{i}", me)
        flat = min(stretch) < .2 * max(stretch)
        ob.rotation_euler = (0, 0, h01(seed, i, 7) * 6) if flat else (h01(seed, i, 5) * 6, h01(seed, i, 6) * 6, h01(seed, i, 7) * 6)
        bl_key_obj(ob, ctx.frames, loc=p, scale=sz[:, None] * np.asarray(stretch)[None], alpha=strength * (1 - a) ** 1.5 * sstep(a, 0, 0.08) * on)
        ob.visible_shadow = False
        out.append(ob)
    return out


def bl_hide_outside(objs, f0, f1):
    for ob in objs:
        if ob.type == "EMPTY":
            continue
        an = Anim(ob)
        for p in ("hide_render", "hide_viewport"):
            an.key(p, 0, [f0 - 1, f0, f1, f1 + 1], [1, 0, 0, 1], const=True)


def plan_event(name, seed=1, fps=30, **params):
    """Motion of an event as numpy (no Blender): dict with t, path (T,3) local, duration, bounds, cues, ..."""
    p = EVENTS[name]["plan"](seed=seed, fps=fps, **params)
    p.setdefault("cues", [])
    if "bounds" not in p:
        r = p.get("radius", 2.0)
        p["bounds"] = (p["path"].min(0) - r, p["path"].max(0) + r)
    return p


def add_event(name, collection, anchor=None, t0=0.0, fps=30, frame_start=1, seed=1, **params):
    """Build an event under `collection` (which must be linked to the scene). anchor = dict(pos=(x,y,z), heading=rad).
    Returns objects, duration, t_range (scene s), frames, path (world, T,3), t, cues (world pos), bounds (world AABB)."""
    import bpy
    anchor = anchor or {}
    pos = np.array(anchor.get("pos", (0, 0, 0)), float)
    hd = float(anchor.get("heading", 0.0))
    Rz = rz(hd)
    for k in ("wind", "sun"):
        if k in params:
            params[k] = tuple(np.asarray(params[k], float) @ Rz) if len(params[k]) == 3 else tuple((np.array([*params[k], 0.0]) @ Rz)[:2])
    plan = plan_event(name, seed=seed, fps=fps, **params)
    pre = f"HX_{name}_{seed}"
    root = bpy.data.objects.new(pre, None)
    collection.objects.link(root)
    root.location = pos
    root.rotation_euler = (0, 0, hd)
    frames = frame_start + (t0 + plan["t"]) * fps
    ctx = Ctx(pre, collection, root, frames, fps, seed)
    EVENTS[name]["build"](plan, ctx)
    bl_hide_outside(ctx.objs, float(frames[0]), float(frames[-1]))
    w = lambda P: np.asarray(P, float) @ Rz.T + pos
    b0, b1 = plan["bounds"]
    cs = np.array([[x, y, z] for x in (b0[0], b1[0]) for y in (b0[1], b1[1]) for z in (b0[2], b1[2])])
    cw = w(cs)
    return dict(objects=[root] + ctx.objs, duration=plan["duration"], t_range=(t0, t0 + plan["duration"]),
                frames=(float(frames[0]), float(frames[-1])), t=plan["t"], path=w(plan["path"]),
                cues=[dict(c, pos=tuple(w(c["pos"]))) for c in plan["cues"]], bounds=(cw.min(0), cw.max(0)), plan=plan)
