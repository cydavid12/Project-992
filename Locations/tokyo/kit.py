"""Mesh, material and instancing helpers for the Tokyo set (metres, Z up, +Y travel)."""
import itertools, json, math, os
import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.normpath(os.path.join(HERE, "..", "..", "cache", "tokyo"))
GEN = os.path.join(CACHE, "gen")
RECTS = {}


# ------------------------------------------------------------------ geometry
class B:
    """Accumulates polygons for one mesh. Materials are referenced by name."""

    def __init__(self):
        self.v, self.f, self.m, self.uv, self.s, self.mats, self.n = [], [], [], [], [], [], 0

    def _mi(self, mat):
        if mat not in self.mats:
            self.mats.append(mat)
        return self.mats.index(mat)

    def add(self, verts, faces, mat, uvs=None, smooth=False):
        o, mi = self.n, self._mi(mat)
        self.v.extend(tuple(p) for p in verts)
        self.n += len(verts)
        for i, f in enumerate(faces):
            self.f.append([a + o for a in f])
            self.m.append(mi)
            self.s.append(smooth)
            self.uv.append(uvs[i] if uvs else None)

    def quad(self, a, b, c, d, mat, rect=None):
        uv = None
        if rect:
            u0, v0, u1, v1 = rect[:4]
            uv = [[(u0, v0), (u1, v0), (u1, v1), (u0, v1)]]
        self.add([a, b, c, d], [(0, 1, 2, 3)], mat, uv)

    def box(self, lo, hi, mat, bev=.004):
        """Chamfered box. bev=0 gives a plain box."""
        x0, y0, z0 = (min(a, b) for a, b in zip(lo, hi))
        x1, y1, z1 = (max(a, b) for a, b in zip(lo, hi))
        b = min(bev, (x1 - x0) * .45, (y1 - y0) * .45, (z1 - z0) * .45)
        if b <= 0:
            v = [(x, y, z) for z in (z0, z1) for y in (y0, y1) for x in (x0, x1)]
            self.add(v, [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)], mat)
            return
        c = np.array([(x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2])
        h = np.array([(x1 - x0) / 2, (y1 - y0) / 2, (z1 - z0) / 2])
        self.add((CH_S * h + CH_B * b + c).tolist(), CH_F, mat)

    def cbox(self, c, s, mat, bev=.004):
        self.box([c[i] - s[i] / 2 for i in range(3)], [c[i] + s[i] / 2 for i in range(3)], mat, bev)

    def tube(self, pts, r, mat, seg=8, cap=True, smooth=True):
        pts = [Vector(p) for p in pts]
        rs = r if isinstance(r, (list, tuple)) else [r] * len(pts)
        V, F, up = [], [], None
        for i, p in enumerate(pts):
            t = (pts[min(i + 1, len(pts) - 1)] - p).normalized() + (p - pts[max(i - 1, 0)]).normalized()
            t = t.normalized() if t.length > 1e-6 else Vector((0, 0, 1))
            if up is None:
                up = t.orthogonal().normalized()
            up = (up - t * up.dot(t)).normalized()
            w = t.cross(up)
            for k in range(seg):
                a = 2 * math.pi * k / seg
                V.append(p + (up * math.cos(a) + w * math.sin(a)) * rs[i])
        for i in range(len(pts) - 1):
            for k in range(seg):
                a, b = i * seg + k, i * seg + (k + 1) % seg
                F.append((a, b, b + seg, a + seg))
        self.add(V, F, mat, smooth=smooth)
        if cap:
            self.add(V[:seg], [tuple(range(seg))[::-1]], mat)
            self.add(V[-seg:], [tuple(range(seg))], mat)

    def lathe(self, prof, mat, c=(0, 0, 0), seg=24, axis="z", smooth=True, uvrect=None):
        """Revolve prof [(r, h)] about an axis through c."""
        V, F, U = [], [], []
        for r, h in prof:
            for k in range(seg):
                a = 2 * math.pi * k / seg
                p = (r * math.cos(a), r * math.sin(a), h)
                p = {"z": p, "y": (p[0], p[2], p[1]), "x": (p[2], p[0], p[1])}[axis]
                V.append((p[0] + c[0], p[1] + c[1], p[2] + c[2]))
        h0, h1 = prof[0][1], prof[-1][1]
        rev = axis == "y"
        for i in range(len(prof) - 1):
            for k in range(seg):
                k2 = (k + 1) % seg
                f = (i * seg + k, i * seg + k2, (i + 1) * seg + k2, (i + 1) * seg + k)
                F.append(f[::-1] if rev else f)
                if uvrect:
                    u0, v0, u1, v1 = uvrect[:4]
                    a, b = u0 + (u1 - u0) * k / seg, u0 + (u1 - u0) * (k + 1) / seg
                    p, q = (v0 + (v1 - v0) * (prof[j][1] - h0) / ((h1 - h0) or 1) for j in (i, i + 1))
                    q4 = [(a, p), (b, p), (b, q), (a, q)]
                    U.append(q4[::-1] if rev else q4)
        self.add(V, F, mat, U or None, smooth)

    def grid(self, nu, nv, fn, mat, smooth=True, uv=None):
        V = [fn(i / nu, j / nv) for j in range(nv + 1) for i in range(nu + 1)]
        F, U = [], []
        for j in range(nv):
            for i in range(nu):
                a = j * (nu + 1) + i
                F.append((a, a + 1, a + nu + 2, a + nu + 1))
                if uv:
                    u0, v0, u1, v1 = uv[:4]
                    U.append([(u0 + (u1 - u0) * x / nu, v0 + (v1 - v0) * y / nv)
                              for x, y in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))])
        self.add(V, F, mat, U or None, smooth)

    def merge(self, o, T=None):
        off = self.n
        self.v.extend(o.v if T is None else [tuple(T @ Vector(p)) for p in o.v])
        self.n += o.n
        self.f.extend([[a + off for a in f] for f in o.f])
        mm = [self._mi(m) for m in o.mats]
        self.m.extend(mm[i] for i in o.m)
        self.s.extend(o.s)
        self.uv.extend(o.uv)

    def mesh(self, name):
        me = bpy.data.meshes.new(name)
        me.from_pydata(self.v, [], self.f)
        me.polygons.foreach_set("material_index", self.m)
        me.polygons.foreach_set("use_smooth", self.s)
        if any(u is not None for u in self.uv):
            L = me.uv_layers.new(name="UVMap")
            flat = []
            for f, u in zip(self.f, self.uv):
                for k in range(len(f)):
                    flat.extend(u[k] if u else (0., 0.))
            L.data.foreach_set("uv", flat)
        for m in self.mats:
            me.materials.append(M(m))
        me.update()
        return me

    def obj(self, name, coll, loc=(0, 0, 0), rot=0.):
        return inst(self.mesh(name), name, coll, loc, rot)


def _chamfer():
    V, idx = [], {}
    for s in itertools.product((-1, 1), repeat=3):
        for ax in range(3):  # vertex on face `ax`, inset along the other two axes
            idx[s, ax] = len(V)
            V.append((s, [0 if a == ax else -s[a] for a in range(3)]))
    F, ring = [], ((-1, -1), (1, -1), (1, 1), (-1, 1))
    for ax in range(3):
        o = [a for a in range(3) if a != ax]
        for sg in (-1, 1):
            q = []
            for p in ring:
                s = [0] * 3
                s[ax], s[o[0]], s[o[1]] = sg, p[0], p[1]
                q.append(idx[tuple(s), ax])
            F.append(q)
        for p in ring:  # chamfer strips parallel to ax
            a, b = [0] * 3, [0] * 3
            a[ax], b[ax] = -1, 1
            for t in (a, b):
                t[o[0]], t[o[1]] = p
            a, b = tuple(a), tuple(b)
            F.append([idx[a, o[0]], idx[b, o[0]], idx[b, o[1]], idx[a, o[1]]])
    for s in itertools.product((-1, 1), repeat=3):
        F.append([idx[s, a] for a in range(3)])
    S, I = np.array([v[0] for v in V], float), np.array([v[1] for v in V], float)
    P, out = S + I * .2, []
    for f in F:  # orient outward
        n = np.cross(P[f[1]] - P[f[0]], P[f[2]] - P[f[1]])
        out.append(tuple(f) if n @ P[f].mean(0) > 0 else tuple(f[::-1]))
    return S, I, out


CH_S, CH_B, CH_F = _chamfer()


def inst(me, name, coll, loc=(0, 0, 0), rot=0., scale=None, slots=None, parent=None):
    """Linked-data instance. slots={index: material name} overrides per object without copying the mesh."""
    o = bpy.data.objects.new(name, me)
    o.location = loc
    o.rotation_euler = rot if isinstance(rot, (tuple, list)) else (0, 0, rot)
    if scale:
        o.scale = scale if isinstance(scale, (tuple, list)) else (scale,) * 3
    coll.objects.link(o)
    if parent:
        o.parent = parent
    for i, m in (slots or {}).items():
        o.material_slots[i].link = "OBJECT"
        o.material_slots[i].material = M(m)
    return o


def lamp(coll, name, kind, loc, size, direction=(0, 0, -1), parent=None):
    """Marker empty read by lighting.py: local -Z is the emission direction."""
    e = bpy.data.objects.new("TK_Lamp_" + name, None)
    e.empty_display_size = .2
    e.location = loc
    e.rotation_mode = "QUATERNION"
    e.rotation_quaternion = Vector(direction).to_track_quat("-Z", "Y")
    e["p992_light"], e["p992_size"] = kind, list(size)
    coll.objects.link(e)
    e.parent = parent
    return e


def sag(a, b, drop, n=14):
    a, b = Vector(a), Vector(b)
    return [a.lerp(b, i / n) - Vector((0, 0, 4 * drop * (i / n) * (1 - i / n))) for i in range(n + 1)]


def rects():
    if not RECTS:
        with open(os.path.join(GEN, "signs.json")) as f:
            RECTS.update(json.load(f))
    return RECTS


# ----------------------------------------------------------------- materials
class NT:
    """Terse node-tree builder."""

    def __init__(self, tree):
        self.t = tree

    def n(self, typ, _props=None, **inp):
        nd = self.t.nodes.new(typ)
        for k, v in (_props or {}).items():
            setattr(nd, k, v)
        for k, v in inp.items():
            s = nd.inputs[int(k[1:])] if k[0] == "i" and k[1:].isdigit() else nd.inputs[k.replace("_", " ")]
            self.set(s, v)
        return nd

    def set(self, sock, v):
        if isinstance(v, bpy.types.NodeSocket):
            self.t.links.new(v, sock)
        elif isinstance(v, bpy.types.Node):
            self.t.links.new(v.outputs[0], sock)
        else:
            if sock.type == "RGBA" and isinstance(v, (tuple, list)) and len(v) == 3:
                v = (*v, 1)
            sock.default_value = v

    def math(self, op, a, b=0., clamp=False):
        nd = self.t.nodes.new("ShaderNodeMath")
        nd.operation, nd.use_clamp = op, clamp
        self.set(nd.inputs[0], a)
        self.set(nd.inputs[1], b)
        return nd.outputs[0]

    def vm(self, op, a, b=(0, 0, 0), scale=None):
        nd = self.t.nodes.new("ShaderNodeVectorMath")
        nd.operation = op
        self.set(nd.inputs[0], a)
        if scale is not None:
            self.set(nd.inputs["Scale"], scale)
        else:
            self.set(nd.inputs[1], b)
        return nd.outputs[0]

    def mix(self, f, a, b, blend="MIX"):
        nd = self.t.nodes.new("ShaderNodeMix")
        nd.data_type, nd.blend_type = "RGBA", blend
        self.set(nd.inputs[0], f)
        self.set(nd.inputs[6], a)
        self.set(nd.inputs[7], b)
        return nd.outputs[2]

    def ramp(self, f, a, b, lo=0., hi=1.):
        nd = self.t.nodes.new("ShaderNodeMapRange")
        self.set(nd.inputs[0], f)
        for i, v in enumerate((a, b, lo, hi)):
            nd.inputs[i + 1].default_value = v
        return nd.outputs[0]

    def noise(self, vec, scale, detail=3., rough=.55):
        return self.n("ShaderNodeTexNoise", Vector=vec, Scale=scale, Detail=detail, Roughness=rough).outputs[0]

    def grey(self, v):
        return self.n("ShaderNodeCombineColor", Red=v, Green=v, Blue=v).outputs[0]

    def pos(self):
        return self.n("ShaderNodeNewGeometry").outputs["Position"]


def new_mat(name, keep=True):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    k = NT(m.node_tree)
    bs = m.node_tree.nodes["Principled BSDF"]
    if not keep:
        m.node_tree.nodes.remove(bs)
        bs = None
    return m, k, bs


def output(m, k, shader):
    k.set(m.node_tree.nodes["Material Output"].inputs[0], shader)


def image(path, data=False):
    im = bpy.data.images.load(path, check_existing=True)
    im.colorspace_settings.name = "Non-Color" if data else "sRGB"
    return im


def _worldbox():
    """Axis-aligned world projection in metres, returning UV plus world tangent and bitangent."""
    g = bpy.data.node_groups.get("TK_WorldBox")
    if g:
        return g
    g = bpy.data.node_groups.new("TK_WorldBox", "ShaderNodeTree")
    for nm in ("UV", "T", "B"):
        g.interface.new_socket(nm, in_out="OUTPUT", socket_type="NodeSocketVector")
    k = NT(g)
    ge = k.n("ShaderNodeNewGeometry")
    p = k.n("ShaderNodeSeparateXYZ", i0=ge.outputs["Position"]).outputs
    n = k.n("ShaderNodeSeparateXYZ", i0=ge.outputs["True Normal"]).outputs
    isx = k.math("GREATER_THAN", k.math("ABSOLUTE", n[0]), .7)
    isz = k.math("GREATER_THAN", k.math("ABSOLUTE", n[2]), .7)
    xz, yz, xy = (k.n("ShaderNodeCombineXYZ", X=a, Y=b).outputs[0] for a, b in ((p[0], p[2]), (p[1], p[2]), (p[0], p[1])))
    out = k.n("NodeGroupOutput")
    k.set(out.inputs[0], k.mix(isz, k.mix(isx, xz, yz), xy))
    k.set(out.inputs[1], k.mix(isx, (1, 0, 0), (0, 1, 0)))
    k.set(out.inputs[2], k.mix(isz, (0, 0, 1), (0, 1, 0)))
    return g


def pbr(name, tex, size, tint=(1, 1, 1), sat=1., gain=1., nrm=1., rough=(0., 1.), grime=.5, streak=.5, wet=None, layer=None, coat=0., agg=0., panel=None, storey=False, runs=9.):
    """Scanned texture set in world space with procedural dirt. rough=(add, mul); layer=(tex, size, threshold).
    panel=(width, height, tone spread): cast or replaced panels with dark joints. storey: soot and drips under each floor course."""
    m, k, bs = new_mat(name)
    wb, pos = k.n("ShaderNodeGroup", {"node_tree": _worldbox()}), k.pos()

    def sample(tx, sz):
        uv = k.vm("SCALE", wb.outputs[0], scale=1 / sz)
        return [k.n("ShaderNodeTexImage", {"image": image(f"{CACHE}/tex/{tx}_{c}.jpg", c != "d")}, Vector=uv).outputs[0] for c in "dnr"]

    c, nn, r = sample(tex, size)
    if layer:
        c2, n2, r2 = sample(layer[0], layer[1])
        f = k.ramp(k.noise(pos, .55, 5.), layer[2], layer[2] + .05)
        c, nn, r = k.mix(f, c, c2), k.mix(f, nn, n2), k.mix(f, r, r2)
    c = k.n("ShaderNodeHueSaturation", Saturation=sat, Value=gain, Color=c).outputs[0]
    c = k.mix(1., c, tint, "MULTIPLY")
    c = k.mix(1., c, k.grey(k.ramp(k.noise(pos, .35, 5.), .3, .7, 1 - .35 * grime, 1.08)), "MULTIPLY")
    run = k.noise(k.vm("MULTIPLY", pos, (3.2, 3.2, .1)), 1.3, 6., .68)  # rain runs, gathered in broad patches
    patch = k.ramp(k.noise(k.vm("MULTIPLY", pos, (1., 1., .35)), .33, 3.), .42, .68)
    dirt = k.math("MULTIPLY", k.math("MULTIPLY", k.ramp(run, .46, .8), patch), streak)
    if panel:
        br = k.n("ShaderNodeTexBrick", {"offset": .0 if storey else .5, "squash": 1.}, Vector=wb.outputs[0], Color1=k.grey(1. - panel[2]), Color2=k.grey(1. + panel[2] * .35), Mortar=k.grey(.22),
                 **{"Scale": 1., "Mortar Size": .009, "Mortar Smooth": .4, "Bias": 0., "Brick Width": panel[0], "Row Height": panel[1]})
        c = k.mix(1., c, br.outputs[0], "MULTIPLY")
    sheen = None
    if storey:
        z = k.n("ShaderNodeSeparateXYZ", i0=pos).outputs[2]
        fl = k.math("FRACT", k.math("DIVIDE", k.math("SUBTRACT", z, .72), 3.05))      # 1 just under a floor course
        thin = k.noise(k.vm("MULTIPLY", pos, (runs, runs, .12)), 1., 4., .62)
        drip = k.math("MULTIPLY", k.ramp(fl, .25, .98), k.ramp(thin, .42, .66))
        foot = k.math("MULTIPLY", k.ramp(z, .15, 1.5, .9, 0.), k.ramp(k.noise(pos, 2.4, 5., .7), .3, .6))
        dirt = k.math("MAXIMUM", dirt, k.math("MAXIMUM", k.math("MULTIPLY", drip, .8), foot))
        sheen = k.math("MULTIPLY", k.ramp(thin, .52, .62), k.ramp(k.noise(pos, .45, 3.), .4, .6))
        k.set(bs.inputs["Coat Weight"], k.math("MULTIPLY", sheen, .7))
        bs.inputs["Coat Roughness"].default_value = .16
        bs.inputs["Coat IOR"].default_value = 1.33
    k.set(bs.inputs["Base Color"], k.mix(dirt, c, (.03, .026, .022)))
    rr = k.math("ADD", k.math("MULTIPLY", k.n("ShaderNodeSeparateColor", Color=r).outputs[0], rough[1]), rough[0], clamp=True)
    k.set(bs.inputs["Roughness"], k.math("ADD", rr, k.math("MULTIPLY", dirt, .2), clamp=True))
    if coat:
        bs.inputs["Coat Weight"].default_value = coat
        bs.inputs["Coat Roughness"].default_value = .08
    d = k.n("ShaderNodeSeparateXYZ", i0=k.vm("SUBTRACT", k.vm("SCALE", nn, scale=2.), (1, 1, 1))).outputs
    t = k.vm("ADD", k.vm("SCALE", wb.outputs[1], scale=k.math("MULTIPLY", d[0], nrm)),
             k.vm("SCALE", wb.outputs[2], scale=k.math("MULTIPLY", d[1], nrm)))
    nv = k.vm("NORMALIZE", k.vm("ADD", k.n("ShaderNodeNewGeometry").outputs["Normal"], t))
    if agg:  # exposed 6-10 mm stone, partly bitumen-filled; gives wet reflections their broken grain
        vo = k.n("ShaderNodeTexVoronoi", {"feature": "SMOOTH_F1"}, Vector=pos, Scale=115., Smoothness=.35)
        fill = k.ramp(k.noise(pos, 2.3, 5., .7), .35, .65, .35, 1.)
        ht = k.math("MULTIPLY", k.math("SUBTRACT", 1., vo.outputs[0]), fill)
        nv = k.n("ShaderNodeBump", Strength=1., Distance=agg, Height=ht, Normal=nv).outputs[0]
        ston = k.mix(.55, bs.inputs["Base Color"].links[0].from_socket, k.n("ShaderNodeHueSaturation", Saturation=.12, Value=.55, Color=vo.outputs[1]), "OVERLAY")
        k.set(bs.inputs["Base Color"], ston)
    k.set(bs.inputs["Normal"], nv)
    if wet:
        m["p992_wet"] = wet
    return m


def paint(name, col, rough=.45, metal=0., grime=.35, coat=0., bump=0., var=0., wet=None, local=False, worn=0.):
    """Painted or cast surface with drifting dirt so parts never look freshly extruded."""
    m, k, bs = new_mat(name)
    pos = k.n("ShaderNodeTexCoord").outputs["Object"] if local else k.pos()
    c = col
    if var:
        oi = k.n("ShaderNodeObjectInfo").outputs["Random"]
        c = k.n("ShaderNodeHueSaturation", Hue=k.ramp(oi, 0, 1, .5 - var * .3, .5 + var * .3),
                Value=k.ramp(k.math("FRACT", k.math("MULTIPLY", oi, 7.3)), 0, 1, 1 - var, 1 + var), Color=col).outputs[0]
    d = k.math("MULTIPLY", k.ramp(k.noise(k.vm("MULTIPLY", pos, (3., 3., .5)), 1.7, 5., .65), .45, .75), grime)
    if worn:  # street furniture: chips to the dark core, tyre scuffs, and road splash climbing from the foot
        chip = k.ramp(k.math("ADD", k.noise(pos, 21., 7., .72), k.math("MULTIPLY", k.noise(pos, 2.6, 2.), .35)), .74, .79)
        scuff = k.math("MULTIPLY", k.ramp(k.noise(k.vm("MULTIPLY", pos, (7., 7., 34.)), 1., 4., .6), .54, .68), k.ramp(k.noise(pos, 1.9, 2.), .42, .6))
        foot = k.math("MULTIPLY", k.ramp(k.n("ShaderNodeSeparateXYZ", i0=pos).outputs[2], .14, .62, 1., .0), k.ramp(k.noise(pos, 14., 5., .7), .25, .6))
        film = k.ramp(k.noise(pos, 4.3, 6., .7), .35, .7, .15, .6)
        d = k.math("MULTIPLY", k.math("MAXIMUM", k.math("MAXIMUM", k.math("MAXIMUM", chip, k.math("MULTIPLY", scuff, .85)), k.math("MULTIPLY", foot, .9)), k.math("MAXIMUM", d, film)), worn, clamp=True)
    k.set(bs.inputs["Base Color"], k.mix(d, c, (.03, .026, .022)))
    r = k.ramp(k.noise(pos, 6., 4.), .3, .7, rough * .8, rough * 1.2)
    k.set(bs.inputs["Roughness"], k.math("ADD", r, k.math("MULTIPLY", d, .3), clamp=True))
    bs.inputs["Metallic"].default_value = metal
    bs.inputs["Coat Weight"].default_value = coat
    if bump:
        k.set(bs.inputs["Normal"], k.n("ShaderNodeBump", Strength=.35, Distance=bump, Height=k.noise(pos, 45., 3.)))
    if wet:
        m["p992_wet"] = wet
    return m


def glow(name, col, strength, sample=True, tex=None, paper=False):
    """Emissive face; tex is an image path sampled through UVs."""
    m, k, bs = new_mat(name)
    c = col
    bs.inputs["Base Color"].default_value = (.5, .5, .5, 1)
    if tex:
        c = k.mix(1., k.n("ShaderNodeTexImage", {"image": image(tex)}).outputs[0], col, "MULTIPLY")
        k.set(bs.inputs["Base Color"], k.mix(.75, c, (0, 0, 0)))
    k.set(bs.inputs["Emission Color"], c)
    bs.inputs["Emission Strength"].default_value = strength
    bs.inputs["Roughness"].default_value = .25
    if paper:  # a bulb behind paper: bright towards the viewer, falling off round the sides
        k.set(bs.inputs["Emission Strength"], k.ramp(k.n("ShaderNodeLayerWeight", Blend=.5).outputs[1], .0, .8, strength, strength * .12))
        bs.inputs["Roughness"].default_value = .7
    m.cycles.emission_sampling = "AUTO" if sample else "NONE"
    return m


def printed(name, tex, rough=.5, emis=0., trans=0.):
    m, k, bs = new_mat(name)
    c = k.n("ShaderNodeTexImage", {"image": image(tex)}).outputs[0]
    k.set(bs.inputs["Base Color"], c)
    bs.inputs["Roughness"].default_value = rough
    if emis:
        k.set(bs.inputs["Emission Color"], c)
        bs.inputs["Emission Strength"].default_value = emis
    m.cycles.emission_sampling = "NONE"
    if trans:
        tr = k.n("ShaderNodeBsdfTranslucent", Color=c)
        output(m, k, k.n("ShaderNodeMixShader", i0=trans, i1=bs, i2=tr))
    return m


def glass(name, tint=(.86, .9, .88), rough=.02, frost=0., dirt=.12):
    """Thin architectural glazing: straight-through transparency plus Fresnel reflection, no refraction noise."""
    m, k, _ = new_mat(name, False)
    pos = k.pos()
    warp = k.n("ShaderNodeBump", Strength=.06, Distance=.02, Height=k.noise(pos, 1.6, 2.)).outputs[0]
    t = k.n("ShaderNodeBsdfTransparent", Color=tint)
    if frost:
        t = k.n("ShaderNodeMixShader", i0=frost, i1=t, i2=k.n("ShaderNodeBsdfTranslucent", Color=tint))
    df = k.math("MULTIPLY", k.ramp(k.noise(pos, 2.5, 6., .7), .4, .8), dirt)
    t = k.n("ShaderNodeMixShader", i0=df, i1=t, i2=k.n("ShaderNodeBsdfDiffuse", Color=(.3, .3, .28)))
    g = k.n("ShaderNodeBsdfGlossy", Color=(1, 1, 1), Roughness=rough, Normal=warp)
    fr = k.math("MULTIPLY", k.n("ShaderNodeFresnel", IOR=1.5, Normal=warp).outputs[0], 1.6, clamp=True)
    output(m, k, k.n("ShaderNodeMixShader", i0=fr, i1=t, i2=g))
    return m


def room(name, lit=.8, curtain=False, gain=1.7):
    """Window interior. Random per window: occupied or dark, lamp colour and level. Not sampled as a light."""
    m, k, _ = new_mat(name, False)
    rnd = k.n("ShaderNodeObjectInfo").outputs["Random"]
    fr = lambda s: k.math("FRACT", k.math("MULTIPLY", rnd, s))
    tc = k.n("ShaderNodeTexCoord").outputs["Object"]
    xyz = k.n("ShaderNodeSeparateXYZ", i0=tc).outputs
    lev = k.math("MULTIPLY", k.math("LESS_THAN", rnd, lit), k.ramp(fr(91.3), 0, 1, .10, .75 if curtain else 1.05))
    if curtain:
        wob = k.math("MULTIPLY", k.noise(tc, 3., 2.), 9.)
        pleat = k.math("SINE", k.math("ADD", k.math("MULTIPLY", xyz[1], 62.), wob))
        lev = k.math("MULTIPLY", lev, k.ramp(pleat, -1, 1, .10, .55))
        lev = k.math("MULTIPLY", lev, k.ramp(xyz[2], .6, 2.4, .55, 1.15))
        # a lamp somewhere behind the cloth, the shadow of the middle overlap and the hem
        ly, lz = k.math("ADD", .5, fr(23.9)), k.math("ADD", 1.1, k.math("MULTIPLY", fr(51.7), .9))
        far = k.math("SQRT", k.math("ADD", k.math("POWER", k.math("SUBTRACT", xyz[1], ly), 2.), k.math("POWER", k.math("SUBTRACT", xyz[2], lz), 2.)))
        lev = k.math("MULTIPLY", lev, k.ramp(far, .1, 1.1, 2.4, .45))
        lev = k.math("MULTIPLY", lev, k.ramp(k.math("ABSOLUTE", k.math("SUBTRACT", xyz[1], 1.)), .015, .06, .3, 1.))
        alb = k.mix(k.ramp(fr(13.1), .4, .6), k.mix(fr(77.1), (.75, .52, .32), (.62, .30, .20)), k.mix(fr(77.1), (.42, .56, .48), (.40, .46, .62)))
    else:
        lev = k.math("MULTIPLY", lev, k.ramp(xyz[2], .2, 2.7, .28, 1.))
        # cupboards, shelving and frames against the back wall, laid out differently in every room, under a bright ceiling fitting
        seed = k.n("ShaderNodeCombineXYZ", X=k.math("MULTIPLY", rnd, 57.), Y=k.math("MULTIPLY", rnd, 31.)).outputs[0]
        def blocks(size):
            q = k.vm("FLOOR", k.vm("ADD", k.vm("MULTIPLY", tc, (.01, *size)), seed))
            return k.n("ShaderNodeTexWhiteNoise", {"noise_dimensions": "3D"}, Vector=q).outputs[0]
        low = k.math("MULTIPLY", k.ramp(blocks((1.7, 1.1)), .45, .5, .14, .8), k.ramp(blocks((6.5, 3.4)), 0, 1, .3, 1.15))
        # upper wall and ceiling, all that the street sees of most rooms: one fitting lights them and the corners stay dim
        sq = lambda a, b: k.math("POWER", k.math("SUBTRACT", a, b), 2.)
        ly, lx = k.math("ADD", .45, fr(23.9)), k.math("SUBTRACT", -.7, k.math("MULTIPLY", fr(51.7), 1.2))
        far = k.math("SQRT", k.math("ADD", sq(xyz[2], 2.45), k.math("ADD", sq(xyz[1], ly), sq(xyz[0], lx))))
        high = k.math("MULTIPLY", k.ramp(far, .1, .8, 1.7, .55), k.ramp(far, .8, 2.3, 1., .22))
        for a, c in ((1.9, .012), (2.52, .02)):                                          # picture rail and cornice
            high = k.math("MULTIPLY", high, k.ramp(k.math("ABSOLUTE", k.math("SUBTRACT", xyz[2], a)), c * .6, c, .35, 1.))
        high = k.math("MULTIPLY", high, k.ramp(k.noise(tc, 2.2, 3.), .3, .7, .75, 1.15))
        lev = k.math("MULTIPLY", lev, k.mix(k.ramp(xyz[2], 1.85, 1.9), low, high))
        alb = k.mix(k.ramp(blocks((6.5, 3.4)), .55, .6), (.62, .56, .46), k.mix(fr(63.3), (.50, .22, .12), (.16, .30, .36)))
    col = k.mix(k.ramp(fr(37.7), .62, .64), (1., .58, .24), (.72, .9, 1.))
    e = k.n("ShaderNodeEmission", Color=k.mix(1., col, alb, "MULTIPLY"), Strength=k.math("MULTIPLY", lev, gain))
    output(m, k, k.n("ShaderNodeAddShader", i0=e, i1=k.n("ShaderNodeBsdfDiffuse", Color=(.12, .11, .1))))
    m.cycles.emission_sampling = "NONE"
    return m


def tower(name, seed, lit=.33, bay=(1.6, 3.6), warm=.35, gain=1.):
    """Distant high-rise facade: spandrels, mullions and occupied floors from world position."""
    m, k, bs = new_mat(name)
    uv = k.n("ShaderNodeSeparateXYZ", i0=k.n("ShaderNodeGroup", {"node_tree": _worldbox()}).outputs[0]).outputs
    a, b = k.math("DIVIDE", uv[0], bay[0]), k.math("DIVIDE", uv[1], bay[1])
    fa, fb, ia, ib = k.math("FRACT", a), k.math("FRACT", b), k.math("FLOOR", a), k.math("FLOOR", b)
    mul = lambda *q: q[0] if len(q) == 1 else k.math("MULTIPLY", q[0], mul(*q[1:]))
    w = mul(k.math("GREATER_THAN", fa, .12), k.math("GREATER_THAN", fb, .34), k.math("LESS_THAN", fb, .9))
    wn = lambda x, y, s: k.n("ShaderNodeTexWhiteNoise", Vector=k.n("ShaderNodeCombineXYZ", X=x, Y=y, Z=seed + s)).outputs[0]
    zone = k.noise(k.n("ShaderNodeCombineXYZ", X=k.math("MULTIPLY", ia, .16), Y=ib, Z=seed), .5, 1.)
    on = k.math("LESS_THAN", wn(ia, ib, 0.), mul(k.ramp(zone, .35, .65, .1, 1.5), k.ramp(wn(0., ib, 3.), 0, 1, .4, 1.5), lit))
    k.set(bs.inputs["Base Color"], k.mix(w, (.045, .047, .05), (.012, .014, .017)))
    k.set(bs.inputs["Roughness"], k.math("SUBTRACT", .6, k.math("MULTIPLY", w, .45)))
    k.set(bs.inputs["Emission Color"], k.mix(k.math("LESS_THAN", wn(ia, ib, 7.), warm), (.75, .92, 1.), (1., .66, .34)))
    k.set(bs.inputs["Emission Strength"], mul(w, on, k.ramp(wn(ia, ib, 5.), 0, 1, .3, 1.3), k.ramp(fb, .34, .9, .5, 1.), gain))
    m.cycles.emission_sampling = "NONE"
    return m


def vcol(name, rough=.8, coat=0., sheen=0., sss=0., folds=0.):
    """Vertex-coloured surface for people."""
    m, k, bs = new_mat(name)
    k.set(bs.inputs["Base Color"], k.n("ShaderNodeVertexColor", {"layer_name": "col"}).outputs[0])
    bs.inputs["Roughness"].default_value = rough
    bs.inputs["Coat Weight"].default_value = coat
    bs.inputs["Sheen Weight"].default_value = sheen
    if sss:
        bs.inputs["Subsurface Weight"].default_value = sss
        bs.inputs["Subsurface Scale"].default_value = .012
    if folds:  # drape: long creases down the cloth, broken by short diagonal pulls, darker in the hollows
        p = k.pos()
        warp = k.vm("ADD", p, k.vm("SCALE", k.n("ShaderNodeTexNoise", Vector=p, Scale=3.2, Detail=2.).outputs[1], scale=.22))
        a = k.noise(k.vm("MULTIPLY", warp, (15., 15., 3.6)), 1., 3., .5)
        c = k.noise(k.vm("MULTIPLY", warp, (6., 6., 13.)), 1., 2., .5)
        h = k.math("ADD", k.math("MULTIPLY", k.math("ABSOLUTE", k.math("SUBTRACT", a, .5)), 1.7), k.math("MULTIPLY", c, .45))
        k.set(bs.inputs["Base Color"], k.mix(1., k.n("ShaderNodeVertexColor", {"layer_name": "col"}).outputs[0], k.grey(k.ramp(h, .16, .5, .38, 1.15)), "MULTIPLY"))
        k.set(bs.inputs["Roughness"], k.ramp(k.noise(p, 5., 3.), .35, .65, rough * .55, rough))   # rain-darkened, half-shiny patches
        k.set(bs.inputs["Normal"], k.n("ShaderNodeBump", Strength=.9, Distance=folds, Height=h))
    elif sheen:
        k.set(bs.inputs["Normal"], k.n("ShaderNodeBump", Strength=.4, Distance=.002, Height=k.noise(k.pos(), 260., 3.)))
    return m


def road_paint(name, col=(.62, .62, .58), stencil=False):
    """Thermoplastic marking worn through to the asphalt by an alpha mask."""
    m, k, bs = new_mat(name)
    pos = k.pos()
    a = k.ramp(k.math("ADD", k.noise(pos, 9., 7., .72), k.math("MULTIPLY", k.noise(pos, .8, 3.), .55)), .655, .79)
    if stencil:
        a = k.math("MULTIPLY", a, k.n("ShaderNodeTexImage", {"image": image(f"{GEN}/stencil.png", True)}).outputs[0])
    k.set(bs.inputs["Alpha"], a)
    tyre = k.ramp(k.noise(k.vm("MULTIPLY", pos, (2.4, .12, 1.)), 1.5, 4.), .35, .7, .4, 1.)
    tyre = k.math("MULTIPLY", tyre, k.ramp(k.noise(pos, 26., 6., .75), .36, .6, .45, 1.))
    k.set(bs.inputs["Base Color"], k.mix(1., col, k.grey(tyre), "MULTIPLY"))
    bs.inputs["Roughness"].default_value = .55
    k.set(bs.inputs["Normal"], k.n("ShaderNodeBump", Strength=.5, Distance=.002, Height=k.noise(pos, 160., 2.)))
    m["p992_wet"] = "paint_line"
    return m


SIGNS = f"{GEN}/signs.png"
GOODS = f"{GEN}/goods.png"
_P, _T = paint, pbr
LIB = {
    # ground
    "TK_Asphalt": lambda n: _T(n, "clean_asphalt", 2.4, sat=.35, gain=.75, nrm=1.8, rough=(.05, .95), grime=.8, streak=0., wet="asphalt", layer=("asphalt_02", 2.6, .54), agg=.0028),
    "TK_Patch": lambda n: _T(n, "asphalt_02", 1.9, sat=.3, gain=.38, nrm=1.2, grime=.7, streak=0., wet="asphalt", agg=.002),
    "TK_Seal": lambda n: _P(n, (.008, .008, .009), .35, bump=.002, wet="asphalt"),
    "TK_RoadPaint": lambda n: road_paint(n),
    "TK_RoadPaintYellow": lambda n: road_paint(n, (.6, .36, .05)),
    "TK_RoadStencil": lambda n: road_paint(n, stencil=True),
    "TK_Paving": lambda n: _T(n, "square_concrete_pavers", 2.4, tint=(.8, .84, .9), sat=.35, gain=.62, grime=.8, streak=0., wet="concrete"),
    "TK_Paving2": lambda n: _T(n, "rectangular_paving", 2.2, tint=(.85, .85, .88), sat=.45, gain=.55, grime=.8, streak=0., wet="concrete"),
    "TK_Kerb": lambda n: _T(n, "concrete_wall_006", 2., sat=.3, gain=1.5, grime=.8, streak=.1, wet="concrete"),
    "TK_Tactile": lambda n: _P(n, (.40, .25, .03), .6, grime=.7, worn=.8, bump=.002, wet="concrete"),
    "TK_Iron": lambda n: _P(n, (.06, .058, .055), .42, .85, grime=.6, bump=.003, wet="concrete"),
    # structure
    "TK_Concrete": lambda n: _T(n, "concrete_wall_008", 3.2, sat=.35, gain=.8, grime=1., streak=.95, panel=(1.8, .9, .3)),
    "TK_ConcreteDark": lambda n: _T(n, "concrete_wall_006", 2.6, sat=.4, gain=1.0, grime=1., streak=1., panel=(3., 1.5, .3)),
    "TK_Brick": lambda n: _T(n, "red_brick_03", 1.5, sat=.85, gain=.75, nrm=1.4, grime=1., streak=.6),
    "TK_Brick2": lambda n: _T(n, "factory_brick", 1.7, sat=.7, gain=.6, nrm=1.3, grime=.9, streak=.55),
    "TK_TunnelTile": lambda n: _T(n, "long_white_tiles", 1.3, sat=.6, gain=.55, rough=(-.12, .7), grime=1.4, streak=1., wet="tile", coat=.3, panel=(1.95, 1.3, .38)),
    "TK_PortalTile": lambda n: _T(n, "long_white_tiles", 1.3, sat=.6, gain=.62, grime=1.3, streak=1., panel=(1.95, 1.3, .4), storey=True, runs=3.2),
    "TK_W_tilegrey": lambda n: _T(n, "rectangular_facade_tiles", 1.6, sat=.6, gain=2.0, grime=1., streak=.9, panel=(2.0, 3.05, .3), storey=True),
    "TK_W_tilebrown": lambda n: _T(n, "rectangular_facade_tiles_02", 1.9, sat=.8, gain=1.6, grime=1., streak=.85, panel=(1.9, 3.05, .32), storey=True),
    "TK_W_mosaic": lambda n: _T(n, "rounded_square_tiled_wall", 1.5, tint=(1, .97, .92), sat=.6, gain=1.35, grime=1., streak=.9, panel=(2.0, 3.05, .28), storey=True),
    "TK_W_white": lambda n: _T(n, "long_white_tiles", 1.7, sat=.5, gain=.82, grime=1., streak=.9, panel=(2.4, 3.05, .25), storey=True),
    "TK_W_plaster": lambda n: _T(n, "grey_plaster_03", 3.5, tint=(.95, .97, 1.), sat=.35, gain=1.1, grime=1.2, streak=1., panel=(2.7, 3.05, .24), storey=True),
    "TK_W_panel": lambda n: _T(n, "concrete_tile_facade", 2.8, sat=.6, gain=2.2, grime=1., streak=.85, panel=(1.4, 1.02, .3), storey=True),
    "TK_W_sheet": lambda n: _T(n, "box_profile_metal_sheet", 2., tint=(.8, 1., 1.), sat=.12, gain=1.6, grime=.8, streak=.5),
    "TK_Shutter": lambda n: _T(n, "painted_metal_shutter", 1.6, sat=.5, gain=.7, grime=.9, streak=.65),
    # metal, plastic, cloth
    "TK_Girder": lambda n: _P(n, (.075, .12, .115), .42, grime=1., bump=.002),
    "TK_Alu": lambda n: _P(n, (.42, .42, .41), .38, .85, grime=.45),
    "TK_AluDark": lambda n: _P(n, (.05, .045, .04), .4, .5, grime=.35),
    "TK_Galv": lambda n: _P(n, (.30, .31, .32), .5, .8, grime=.7, worn=.6),
    "TK_RailPaint": lambda n: _P(n, (.30, .30, .285), .42, grime=.95, coat=.2, worn=.95),
    "TK_PoleConc": lambda n: _P(n, (.24, .235, .22), .85, grime=.6, bump=.003),
    "TK_Rubber": lambda n: _P(n, (.012, .012, .013), .55, grime=.1),
    "TK_White": lambda n: _P(n, (.56, .56, .53), .4, grime=.5, worn=.55),
    "TK_Beige": lambda n: _P(n, (.42, .39, .33), .5, grime=.55),
    "TK_Black": lambda n: _P(n, (.015, .015, .016), .4, grime=.15),
    "TK_LeafGold": lambda n: _P(n, (.34, .20, .018), .30, grime=.5, coat=.7, var=.12),
    "TK_LeafBrown": lambda n: _P(n, (.12, .055, .016), .32, grime=.5, coat=.7),
    "TK_LeafDark": lambda n: _P(n, (.035, .022, .012), .35, grime=.3, coat=.6),
    "TK_Orange": lambda n: _P(n, (.36, .06, .012), .5, grime=.85, worn=.95),
    "TK_RedPaint": lambda n: _P(n, (.45, .02, .02), .35, grime=.35, coat=.3),
    "TK_Wood": lambda n: _P(n, (.13, .06, .028), .5, grime=.5, bump=.002),
    "TK_WoodLight": lambda n: _P(n, (.4, .23, .11), .45, grime=.3, bump=.001),
    "TK_Inner": lambda n: _P(n, (.5, .45, .37), .7, grime=.3),
    "TK_InnerWhite": lambda n: _P(n, (.72, .73, .72), .55, grime=.1),
    "TK_Awning": lambda n: _P(n, (.05, .1, .08), .7, grime=.5, var=.5),
    "TK_Stainless": lambda n: _P(n, (.52, .53, .54), .3, 1., grime=.25, local=True),
    "TK_TrainStripe": lambda n: _P(n, (.02, .3, .32), .3, grime=.2, coat=.4, local=True),
    "TK_Ballast": lambda n: _P(n, (.12, .1, .085), .9, grime=.6, bump=.03),
    "TK_Cloth": lambda n: _P(n, (.07, .075, .09), .85, grime=.1, var=.6, local=True),
    "TK_ClothLight": lambda n: _P(n, (.32, .28, .22), .85, grime=.1, var=.5, local=True),
    "TK_Skin": lambda n: _P(n, (.45, .26, .17), .5, grime=0., local=True),
    "TK_Hair": lambda n: _P(n, (.01, .008, .007), .4, grime=0., local=True),
    "TK_PCloth": lambda n: vcol(n, .82, sheen=.12, folds=.035),
    "TK_PSkin": lambda n: vcol(n, .5, sss=.08),
    "TK_PHair": lambda n: vcol(n, .42),
    "TK_PShoe": lambda n: vcol(n, .35),
    "TK_PUmbrella": lambda n: vcol(n, .3, coat=.3),
    "TK_Leaf": lambda n: _P(n, (.03, .075, .02), .45, grime=.3, var=.2),
    "TK_BikePaint": lambda n: _P(n, (.12, .16, .2), .3, .3, grime=.2, coat=.6, var=.5, local=True),
    "TK_Mirror": lambda n: _P(n, (.85, .86, .87), .03, 1., grime=.1),
    "TK_CarBar": lambda n: glow(n, (1., .02, .012), 25.),
    "TK_Glass": lambda n: glass(n),
    "TK_GlassFrost": lambda n: glass(n, (.75, .8, .78), .25, frost=.75),
    "TK_Vinyl": lambda n: glass(n, (.88, .92, .93), .06, frost=.18, dirt=.05),
    # window interiors
    "TK_Room": lambda n: room(n),
    "TK_Curtain": lambda n: room(n, curtain=True),
    "TK_WorkLamp": lambda n: glow(n, (1., .22, .02), 9., False),
    "TK_Balloon": lambda n: glow(n, (1., .93, .80), 9., False),
    "TK_OfficeLamp": lambda n: glow(n, (.90, .96, 1.), 5., False),
    "TK_Screen": lambda n: glow(n, (.45, .68, 1.), .55, False),
    # printed and emissive
    "TK_Sign": lambda n: glow(n, (1, 1, 1), 2.4, True, SIGNS),
    "TK_SignDim": lambda n: glow(n, (1, .93, .82), .9, False, SIGNS),
    "TK_Print": lambda n: printed(n, SIGNS, .6),
    "TK_Noren": lambda n: printed(n, SIGNS, .85, trans=.45),
    "TK_Lantern": lambda n: glow(n, (1, .74, .52), 1.7, False, SIGNS, True),
    "TK_Goods": lambda n: printed(n, GOODS, .35),
    "TK_GoodsLit": lambda n: printed(n, GOODS, .35, .55),
    "TK_TubeCool": lambda n: glow(n, (.82, .95, 1.), 16.),
    "TK_TubeWarm": lambda n: glow(n, (1., .62, .3), 13.),
    "TK_LampCool": lambda n: glow(n, (.86, .95, 1.), 45.),
    "TK_LampWarm": lambda n: glow(n, (1., .7, .4), 30.),
    "TK_TunnelLamp": lambda n: glow(n, (1., .86, .66), 22.),
    "TK_TrainLight": lambda n: glow(n, (.93, .97, 1.), 9.),
    "TK_RedBeacon": lambda n: glow(n, (1., .02, .01), 30., False),
    "TK_MastWhite": lambda n: glow(n, (1., .55, .3), .55, False),
    "TK_MastDeck": lambda n: glow(n, (1., .8, .6), 1.4, False),
    "TK_SigRed": lambda n: glow(n, (1., .025, .012), 22.),
    "TK_SigAmber": lambda n: glow(n, (1., .4, .02), 0.),
    "TK_SigGreen": lambda n: glow(n, (.02, 1., .55), 0.),
    "TK_PedRed": lambda n: glow(n, (1., .04, .02), 0., False),
    "TK_PedGreen": lambda n: glow(n, (.03, 1., .6), 12., False),
    "TK_PedRed2": lambda n: glow(n, (1., .04, .02), 14., False),
    "TK_PedGreen2": lambda n: glow(n, (.03, 1., .6), 0., False),
}
for _i in range(5):  # skyline variants
    LIB[f"TK_Tower{_i}"] = lambda n, i=_i: tower(n, 11. * i, (.3, .22, .42, .3, .5)[i], ((1.6, 3.8), (3.2, 3.6), (.9, 4.1), (2.4, 3.2), (1.2, 3.9))[i], (.3, .75, .15, .6, .2)[i], (.5, .42, .4, .55, .35)[i])


def M(name):
    return bpy.data.materials.get(name) or LIB[name](name)


# ------------------------------------------------------------- scanned models
_MODELS = {}


def model(aid):
    """Import a Poly Haven glTF once; returns [(part name, mesh, matrix)]."""
    if aid not in _MODELS:
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=f"{CACHE}/mdl/{aid}/{aid}.gltf")
        new = [o for o in bpy.data.objects if o not in before]
        bpy.context.view_layer.update()
        _MODELS[aid] = [(o.name.split(".")[0], o.data, o.matrix_world.copy()) for o in new if o.type == "MESH"]
        for o in new:
            bpy.data.objects.remove(o)
    return _MODELS[aid]


def _bb(me):
    co = np.empty(len(me.vertices) * 3, "f")
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    return list(itertools.product(*zip(co.min(0).tolist(), co.max(0).tolist())))


def place(aid, coll, loc, rot=0., pick=None, scale=1.):
    """Instance a scanned model (or the parts whose index is in pick) standing on loc."""
    parts = [p for i, p in enumerate(model(aid)) if pick is None or i in pick]
    pts = [mw @ Vector(c) for _, me, mw in parts for c in _bb(me)]
    lo, hi = [min(p[i] for p in pts) for i in range(3)], [max(p[i] for p in pts) for i in range(3)]
    ctr = Matrix.Translation((-(lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2, -lo[2]))
    T = Matrix.Translation(loc) @ Matrix.Rotation(rot, 4, "Z") @ Matrix.Scale(scale, 4)
    for nm, me, mw in parts:
        o = bpy.data.objects.new("TK_" + nm, me)
        o.matrix_world = T @ ctr @ mw
        coll.objects.link(o)
