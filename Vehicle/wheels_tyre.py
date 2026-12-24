"""275/35 ZR 20 and 335/30 ZR 21 semi-slick tyres (w02). Local frame: +X outboard, x=0 mid-section."""
import bpy
import numpy as np
import wheels_sdf as S

MM = 1e-3
PITCHES = 46
SPEC = {
    # hw = half section width, rl/xl = rim lip radius / axial position of the lip face
    'F': dict(R=.350, hw=.1375, rl=.2735, xl=.1300, text='275/35 ZR 20', grooves=[(-.052, 9), (.016, 9)], tw=.118),
    'R': dict(R=.367, hw=.1675, rl=.2870, xl=.1600, text='335/30 ZR 21', grooves=[(-.074, 10), (.012, 10)], tw=.147),
}


def side_profile(sp):
    """Outer sidewall from the bead (hidden) to the tread edge, as (x, r)."""
    R, hw, rl, xl = sp['R'], sp['hw'], sp['rl'], sp['xl']
    H = R - rl
    k = [(xl - .012, rl - .012), (xl - .0045, rl - .0035), (xl - .0012, rl + .0012), (xl + .0022, rl + .0030),
         (xl + .0046, rl + .0050), (xl + .0062, rl + .0085), (xl + .0062, rl + .0105),   # rim protector
         (xl + .0044, rl + .0130), (xl + .0036, rl + .0150)]
    body = S.pchip([rl + .0150, rl + .36 * H, rl + .52 * H, rl + .70 * H, rl + .84 * H],
                   [xl + .0036, hw - .0008, hw - .0002, hw - .0052, hw - .0135])
    rr = np.linspace(rl + .0150, rl + .84 * H, 34)[1:]
    b = np.stack([body(rr), rr], 1)
    # two hairline mould ribs
    for c, h in ((rl + .0195, .55 * MM), (rl + .67 * H, .5 * MM)):
        i = np.argmin(abs(b[:, 1] - c))
        q = b[i]
        ins = np.array([q + [0, -.7 * MM], q + [h, -.35 * MM], q + [h, .35 * MM], q + [0, .7 * MM]])
        b = np.concatenate([b[:i], ins, b[i + 1:]])
    return np.concatenate([S.rounded(k, [0, 1e-3, 1e-3, 1.5e-3, 2e-3, 2e-3, 2e-3, 2e-3, 0], 2), b])


def tread_profile(sp, x0, r0):
    """Tread surface from outer edge (x0, r0) to the crown; returns r(x) for |x|<=x0."""
    R, tw = sp['R'], sp['tw']
    crown = lambda x: R - .0042 * (np.abs(x) / tw) ** 2.6
    return S.pchip([0, .35 * tw, .7 * tw, .90 * tw, tw, tw + .55 * (x0 - tw), x0],
                   [R, crown(.35 * tw), crown(.7 * tw), crown(.90 * tw), crown(tw) - .0006, None or (crown(tw) + r0) / 2 + .0022, r0])


def profile(key):
    sp = SPEC[key]
    side = side_profile(sp)
    x0, r0 = side[-1]
    f = tread_profile(sp, x0, r0)
    xs = [np.linspace(x0, sp['tw'], 9), np.linspace(sp['tw'], -sp['tw'], 30), np.linspace(-sp['tw'], -x0, 9)]
    gx = []
    for c, w in sp['grooves']:
        h = w / 2 * MM
        gx += [c - h - 1 * MM, c - h, c - h + .9 * MM, c - h + 1.7 * MM, c, c + h - 1.7 * MM, c + h - .9 * MM, c + h, c + h + 1 * MM]
    x = np.concatenate(xs)
    x = np.array([v for v in x if all(abs(v - c) > (w / 2 + 2.2) * MM for c, w in sp['grooves'])] + gx)
    x = np.unique(np.round(x, 6))[::-1][1:-1]
    r = f(np.abs(x))
    for c, w in sp['grooves']:
        t = np.abs(x - c) / (w / 2 * MM)
        r = r - np.interp(t, [0, 1 - 1.7 / (w / 2), 1 - .9 / (w / 2), 1.0], [5.2 * MM, 5.2 * MM, 4.3 * MM, 0])
    tread = np.stack([x, r], 1)
    inner = side[::-1] * [-1, 1]
    P = np.concatenate([side, tread, inner])
    tag = np.r_[np.zeros(len(side)), np.ones(len(tread)), np.zeros(len(inner))]
    return P, tag, side


def _normals2(P):
    d = np.gradient(P, axis=0)
    n = np.stack([d[:, 1], -d[:, 0]], 1)
    return n / np.linalg.norm(n, axis=1, keepdims=True)


def carcass(key, half_cols):
    sp = SPEC[key]
    P, tag, side = profile(key)
    N = _normals2(P)
    R = sp['R']
    pitch = 2 * np.pi * R / PITCHES
    g = np.array([-1.9, -1.35, -.55, .55, 1.35, 1.9]) * MM                  # lateral groove section
    gd = np.array([0, .82, 1, 1, .82, 0])
    rest = np.linspace(1.9 * MM, pitch - 1.9 * MM, half_cols + 2)[1:-1]
    col = np.concatenate([g, rest])
    cd = np.concatenate([gd, np.zeros(len(rest))])
    x = P[:, 0]
    tw = sp['tw']
    o0, i0 = sp['grooves'][1][0] + .020, sp['grooves'][0][0] - .012
    # depth of the lateral cuts along the section: outer shoulder, inner shoulder
    dep = np.where(x > 0, 3.0 * MM * S.sstep(o0, o0 + .010, x) * (1 - S.sstep(tw + .006, tw + .012, x)),
                   3.8 * MM * S.sstep(-i0, -i0 + .008, -x) * (1 - S.sstep(tw + .008, tw + .013, -x))) * (tag > 0)
    # gentle curved slant, blended to zero before the circumferential grooves
    so, si = np.clip(x - o0, 0, tw - o0 + .010), np.clip(-x + i0, 0, tw + i0 + .010)
    shear = np.where(x > 0, .16 * so + .30 * so ** 2 / tw, -.14 * si - .22 * si ** 2 / tw) / R
    th = (np.arange(PITCHES)[:, None] * 2 * np.pi / PITCHES + col[None] / R).ravel()
    D = np.tile(cd, PITCHES)
    M = len(P)
    T = th[:, None] + shear[None]
    q = P[None] - N[None] * (D[:, None] * dep[None])[..., None]
    V = np.stack([q[..., 0], q[..., 1] * np.cos(T), q[..., 1] * np.sin(T)], -1).reshape(-1, 3)
    n = len(th)
    i = np.arange(n)[:, None]
    j = (i + 1) % n
    k = np.arange(M - 1)[None]
    F = np.stack([i * M + k, i * M + k + 1, j * M + k + 1, j * M + k], 2).reshape(-1, 4)
    a = V[F[:, 2]] - V[F[:, 0]]
    b = V[F[:, 3]] - V[F[:, 1]]
    c = np.cross(a, b)[0:M]
    mid = V[F[M // 2, 0]]
    if c[M // 2] @ [0, mid[1], mid[2]] < 0:
        F = F[:, ::-1]
    return V, F, side


def _surf(side):
    """Arc-length map along the sidewall: s -> (x, r, nx, nr)."""
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(side, axis=0), axis=1))]
    N = _normals2(side)

    def at(q):
        a = [np.interp(q, s, side[:, i]) for i in (0, 1)]
        n = [np.interp(q, s, N[:, i]) for i in (0, 1)]
        return a[0], a[1], n[0], n[1]
    return s, at


def wrap(V, side, r_mid, ang, sign_base=0.):
    """Map flat (x right, y up, z height) art onto the sidewall around angle ang (baseline inwards)."""
    s, at = _surf(side)
    s0 = np.interp(r_mid, side[:, 1], s)
    x, r, nx, nr = at(s0 + V[:, 1])
    x, r = x + nx * V[:, 2], r + nr * V[:, 2]
    # seen from outboard (+X looking to -X) +Y is to the right, so text runs clockwise = decreasing angle
    a = ang - V[:, 0] / r_mid
    return np.stack([x, r * np.cos(a), r * np.sin(a)], 1)


def text_flat(txt, size, h):
    cu = bpy.data.curves.new('tmp', 'FONT')
    cu.body, cu.size = txt, size
    cu.align_x, cu.align_y = 'CENTER', 'CENTER'
    cu.offset = size * .018
    cu.extrude = h / 2
    cu.bevel_depth, cu.bevel_resolution = .22 * MM, 1
    cu.resolution_u = 4
    cu.space_character = 1.12
    ob = bpy.data.objects.new('tmp', cu)
    bpy.context.scene.collection.objects.link(ob)
    dg = bpy.context.evaluated_depsgraph_get()
    dg.update()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    V = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get('co', V)
    F = [tuple(p.vertices) for p in me.polygons]
    bpy.data.objects.remove(ob)
    bpy.data.curves.remove(cu)
    bpy.data.meshes.remove(me)
    return V.reshape(-1, 3), F


def bars(side, r0, r1, a0, sgn, h, n=9, na=5, ns=6):
    """Original decor: slanted matt flashes that shrink away from the size mark."""
    s, at = _surf(side)
    s0, s1 = np.interp([r0, r1], side[:, 1], s)
    Vs, Fs, o, a = [], [], 0, a0
    for k in range(n):
        w = .0195 * (1 - .085 * k)
        top = s0 + (s1 - s0) * (1 - .055 * k)
        u = np.linspace(0, 1, na + 2)
        v = np.linspace(0, 1, ns + 2)
        U, Q = np.meshgrid(u, v, indexing='ij')
        edge = (U == 0) | (U == 1) | (Q == 0) | (Q == 1)
        # outermost row sits below the surface so the raised patch has a real edge
        cu = np.clip((U - u[1] * .97) / (1 - 2 * u[1] * .97), 0, 1)
        cv = np.clip((Q - v[1] * .97) / (1 - 2 * v[1] * .97), 0, 1)
        x, r, nx, nr = at(s0 + (top - s0) * cv)
        hh = np.where(edge, -.25 * MM, h)
        an = a + sgn * (w * cu + .010 * cv) / ((r0 + r1) / 2)
        X, Y = x + nx * hh, r + nr * hh
        Vs.append(np.stack([X, Y * np.cos(an), Y * np.sin(an)], -1).reshape(-1, 3))
        i, j = np.meshgrid(np.arange(na + 1), np.arange(ns + 1), indexing='ij')
        q = np.stack([i * (ns + 2) + j, i * (ns + 2) + j + 1, (i + 1) * (ns + 2) + j + 1, (i + 1) * (ns + 2) + j], -1).reshape(-1, 4)
        Fs.append((q if sgn < 0 else q[:, ::-1]) + o)
        o += (na + 2) * (ns + 2)
        a += sgn * (w + .0062) / ((r0 + r1) / 2)
    return np.concatenate(Vs), np.concatenate(Fs)


def tyre_mesh(name, key, mats, final):
    sp = SPEC[key]
    V, F, side = carcass(key, 6 if final else 3)
    Vs, Fs, o = [V], F.tolist(), len(V)

    def add(v, f):
        nonlocal o
        Vs.append(v)
        Fs.extend([[i + o for i in q] for q in (f if isinstance(f, list) else f.tolist())])
        o += len(v)
    H = sp['R'] - sp['rl']
    rm = sp['rl'] + .44 * H
    tv, tf = text_flat(sp['text'], .0185, .9 * MM)
    ext = np.ptp(tv[:, 0]) / 2 / rm + .035
    for c in (np.radians(62), np.radians(242)):
        add(wrap(tv, side, rm, c), tf)
    nt = len(Fs)
    for c in (np.radians(62), np.radians(242)):
        for sgn in (-1, 1):
            add(*bars(side, rm - .0085, rm + .0085, c + sgn * (ext + .02), sgn, .45 * MM, ns=6 if final else 3))
    me = S.make_mesh(name, np.concatenate(Vs), Fs, None, mats, np.r_[np.zeros(nt), np.ones(len(Fs) - nt)])
    me.set_sharp_from_angle(angle=np.radians(32))
    return me


def contact_modifier(obj, root):
    """Flatten the tyre against z=0 of the car root, whatever the spin angle; adds a slight bulge."""
    ng = bpy.data.node_groups.get('P992_Wheels_Contact')
    if ng is None:
        ng = bpy.data.node_groups.new('P992_Wheels_Contact', 'GeometryNodeTree')
        ng.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
        ng.interface.new_socket('Ground', in_out='INPUT', socket_type='NodeSocketObject')
        ng.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
        nn, ln = ng.nodes.new, ng.links.new
        gi, go = nn('NodeGroupInput'), nn('NodeGroupOutput')
        oi = nn('GeometryNodeObjectInfo')
        oi.transform_space = 'RELATIVE'
        ln(gi.outputs['Ground'], oi.inputs['Object'])
        inv = nn('FunctionNodeInvertMatrix')
        ln(oi.outputs['Transform'], inv.inputs[0])
        pos = nn('GeometryNodeInputPosition')
        tp = nn('FunctionNodeTransformPoint')
        ln(pos.outputs[0], tp.inputs[0])
        ln(inv.outputs[0], tp.inputs[1])
        sep = nn('ShaderNodeSeparateXYZ')
        ln(tp.outputs[0], sep.inputs[0])

        def math(op, a, b=None, c=None):
            m = nn('ShaderNodeMath')
            m.operation = op
            for i, v in enumerate((a, b, c)):
                if v is None:
                    continue
                if isinstance(v, (int, float)):
                    m.inputs[i].default_value = v
                else:
                    ln(v, m.inputs[i])
            return m.outputs[0]
        z = sep.outputs[2]
        z2 = math('SMOOTH_MAX', z, 0.0, .003)
        # sidewall bulge near the ground: scale local x about mid-section
        k = nn('ShaderNodeMapRange')
        k.interpolation_type = 'SMOOTHSTEP'
        ln(z, k.inputs['Value'])
        k.inputs['From Min'].default_value, k.inputs['From Max'].default_value = .075, .012
        k.inputs['To Min'].default_value, k.inputs['To Max'].default_value = 0., .022
        cmb = nn('ShaderNodeCombineXYZ')
        ln(sep.outputs[0], cmb.inputs[0])
        ln(sep.outputs[1], cmb.inputs[1])
        ln(z2, cmb.inputs[2])
        tb = nn('FunctionNodeTransformPoint')
        ln(cmb.outputs[0], tb.inputs[0])
        ln(oi.outputs['Transform'], tb.inputs[1])
        s2 = nn('ShaderNodeSeparateXYZ')
        ln(tb.outputs[0], s2.inputs[0])
        x2 = math('MULTIPLY', s2.outputs[0], math('ADD', k.outputs['Result'], 1.0))
        c2 = nn('ShaderNodeCombineXYZ')
        ln(x2, c2.inputs[0])
        ln(s2.outputs[1], c2.inputs[1])
        ln(s2.outputs[2], c2.inputs[2])
        sp = nn('GeometryNodeSetPosition')
        ln(gi.outputs['Geometry'], sp.inputs['Geometry'])
        ln(c2.outputs[0], sp.inputs['Position'])
        ln(sp.outputs[0], go.inputs[0])
    m = obj.modifiers.new('Contact', 'NODES')
    m.node_group = ng
    sid = next(i.identifier for i in ng.interface.items_tree if i.name == 'Ground')
    m[sid] = root
