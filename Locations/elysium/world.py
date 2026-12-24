"""Elysium land: the mountain under the road, floating masses, far peaks, cloud sea, falling water, birds. Blender + numpy."""
import math, os, sys
import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
for p in (HERE, ROOT + "/World"):
    if p not in sys.path:
        sys.path.append(p)
import terrain as T  # noqa: E402
import layout  # noqa: E402
from terrain_core import fbm, facets, perlin, polyline_query, smooth, worley  # noqa: E402
from terrain_forms import Field  # noqa: E402

TAU = 2 * np.pi
CLOUD = layout.CLOUD


def noise3(p, w, seed=0, octaves=4):
    x, y, z = (p / w).T
    return (fbm(x + .31 * z, y, octaves, seed=seed) + fbm(y + .57 * x, z, octaves, seed=seed + 5) + fbm(z, x, octaves, seed=seed + 9)) / 1.8


def facet3(p, n, w, seed=0):
    """Joint blocks on a surface of any slope: blended from the two vertical planes and the plan."""
    a = np.abs(n) ** 3 + 1e-6; a /= a.sum(1, keepdims=True); x, y, z = (p / w).T; z = z / 1.6
    return a[:, 0] * facets(y, z, seed) + a[:, 1] * facets(x, z, seed + 3) + a[:, 2] * facets(x, y, seed + 6)


# ------------------------------------------------------------------------------------------------ the mountain under the road
class Land:
    def __init__(self, surf):
        self.surf = surf; self.L = surf.length
        s = np.arange(0, self.L, 2.); self.P = np.array([surf.c.pos(a) for a in s]).reshape(-1, 3); self.S = s
        self.closed = np.r_[self.P, self.P[:1]]

    def seg(self, a, b):
        return self.P[(self.S >= a) & (self.S <= b)]

    def field(self, cell=3., half=520.):
        c = self.P[:, :2].mean(0); n = int(2 * half / cell) + 1
        g = np.arange(n) * cell - half; X, Y = np.meshgrid(c[0] + g, c[1] + g); sh = X.shape
        x, y = X.ravel(), Y.ravel(); d, s, side, _, _ = polyline_query(x, y, self.closed); s = s % self.L; r = d * side
        # plateau height from all of the road, so that no crease runs along the middle of the lap
        Q = self.P[::4]; z = np.zeros(len(x)); W = np.zeros(len(x))
        for q in Q:
            w = 1 / ((x - q[0]) ** 2 + (y - q[1]) ** 2 + 30.) ** 2; z += w * q[2]; W += w
        z /= W; zn = np.interp(s, np.r_[self.S, self.L], self.closed[:, 2]); z = zn + (z - zn) * smooth(12, 70, d)
        n1, n2, n3 = fbm(x / 95, y / 95, 4, seed=3), fbm(x / 34, y / 34, 4, seed=8), fbm(x / 210, y / 210, 3, seed=21)
        z = z + 9. * smooth(24, 85, d) * (n1 + .35) * np.where(side > 0, .15, 1.) + 1.6 * smooth(8, 26, d) * n2 - 1.2 * smooth(6, 20, d)
        # rock mass over the passage and the cavern, open to the outside
        dt, st, sd, _, _ = polyline_query(x, y, self.seg(68, 162)); rt = np.where((s > 66) & (s < 175), dt * sd, r)
        hill = 58 * smooth(78, 16, dt) * (1 + .5 * n1) + 34 * smooth(96, 30, dt) * (1 + .9 * fbm(x / 60, y / 60, 5, seed=5, ridged=True))
        z = z + hill * smooth(2.5, -21., rt) ** 1.25                # second pass: a slope of rock steps, not a stretched wall
        # how far the ground reaches on the outer side before it falls away
        ks = np.array([0, 44, 64, 80, 150, 168, 196, 220, 244, 280, 322, 336, 438, 446, 462, 500, 545, 590, 640, self.L])
        kw = np.array([34, 24, 9, 7.6, 7.6, 14, 24, 10, 24, 11, 15, 14, 14, 15, 12, 17, 30, 46, 44, 34.])
        reach = np.interp(s, ks, kw) + 7 * n2 * smooth(9, 16, np.interp(s, ks, kw)) + 10 * n1 * smooth(16, 30, np.interp(s, ks, kw))
        t = np.where(side > 0, d - reach, -1.)
        # cloud basin under the bridge, cut in from the outside to 95 m inside the lap
        b = self.seg(layout.B_IN, layout.B_OUT); m = b[len(b) // 2]; e = b[-1] - b[0]; e = e[:2] / np.hypot(*e[:2])
        al = (x - m[0]) * e[0] + (y - m[1]) * e[1]; left = -(x - m[0]) * -e[1] * -1 * -1; left = (x - m[0]) * -e[1] + (y - m[1]) * e[0]
        half_w = (layout.B_OUT - layout.B_IN) / 2 - 4.5
        q1, q2 = np.abs(al) - half_w * np.clip(1 - .55 * smooth(10, 100, left) + .25 * smooth(20, 120, -left), .2, 1.4) - 7 * n2 * smooth(9, 30, np.abs(left)), left - 92 - 14 * n2
        sdf = np.minimum(np.maximum(q1, q2), 0) + np.hypot(np.maximum(q1, 0), np.maximum(q2, 0)) * 1.; t = np.maximum(t, -sdf)
        # cliff: benches and steep steps, then a long hidden slope
        t = np.maximum(t, 0); bench = 1 + .35 * fbm(x / 26, y / 26, 3, seed=31)
        fall = 210 * (1 - np.exp(-t * bench / 46)) + .5 * t
        fall = fall + 5.5 * np.sin(fall / 6.8 + 3 * n1) * smooth(0, 14, t)
        self.basin = dict(mid=m, along=e, left=np.array([-e[1], e[0]]), half=half_w)
        return Field(c[0] - half, c[1] - half, cell, (z - fall).reshape(sh))

    def terrain(self):
        land = T.Terrain(self.field(), "floating", 18)
        land.carve_surface(self.surf, cut_deg=74, fill_deg=42, ditch=.25, bridge_drop=26)
        return land


# ------------------------------------------------------------------------------------------------ floating masses
def mass(radius, up, down, seed, nu=460, nt=70, nb=230, fine=False):
    """A torn-off piece of mountain: cliffed rim, uneven top, underside of hanging ribs. Top of the rim is about z=0."""
    a = np.arange(nu) * TAU / nu; ca, sa = np.cos(a)[:, None], np.sin(a)[:, None]
    R = radius * (1 + .46 * fbm(ca * 1.1 + 3, sa * 1.1, 4, seed=seed) + .10 * fbm(ca * 5, sa * 5, 4, seed=seed + 1))
    r = np.linspace(0, 1, nt)[None, 1:] ** .8; x, y = R * r * ca * 1.25, R * r * sa
    rid = fbm(x / radius * 1.7, y / radius * 1.7, 6, seed=seed + 2, ridged=True); soft = fbm(x / radius * 1.2, y / radius * 1.2, 4, seed=seed + 3)
    top = up * (.75 * np.maximum(rid + .25, 0) ** 1.3 + .5 * (soft + .2)) * (1 - r ** 3) - .05 * radius * r ** 5
    q = np.linspace(0, 1, nb)[None, 1:]                                # 0 rim .. 1 lowest point
    p = np.clip(.62 + .75 * fbm(ca * 1.3 + 9, sa * 1.3, 3, seed=seed + 4), .28, 1.25); rho = (1 - q) ** p + 1e-3; g_ = np.random.default_rng(seed); lean = g_.uniform(-.55, .55, 2) * radius
    X, Y = R * rho * ca * 1.25, R * rho * sa; X0, Y0 = X, Y; X, Y = X + lean[0] * q ** 1.6, Y + lean[1] * q ** 1.6
    ribs = fbm(X0 / radius * 2.4, Y0 / radius * 2.4, 6, seed=seed + 6, ridged=True); lump = fbm(X0 / radius * 1.05, Y0 / radius * 1.05, 4, seed=seed + 7)
    Z = top[:, -1:] * (1 - q) - down * (q ** .92) * (.62 + .55 * lump + .34 * ribs * smooth(.08, .45, q))
    v = np.concatenate([np.stack([x, y, top], -1), np.stack([X, Y, Z], -1)], 1); m = v.shape[1]; v = v.reshape(-1, 3)
    v = np.r_[v, [[0, 0, top[:, 0].mean()], [0, 0, Z[:, -1].mean()]]]; k = np.arange(nu) * m; k2 = np.roll(k, -1); c, b = len(v) - 2, len(v) - 1
    F = [np.concatenate([np.stack([k, k2, np.full(nu, c)], 1)[:, [2, 0, 1]], np.stack([k2 + m - 1, k + m - 1, np.full(nu, b)], 1)])]
    i = np.arange(nu)[:, None]; j = np.arange(m - 1)[None]; g = lambda p, w: ((p % nu) * m + w + 0 * (i + j)).ravel()
    F.append(np.stack([g(i, j), g(i, j + 1), g(i + 1, j + 1), g(i + 1, j)], 1))
    md = T.MeshData(v, F); n = md.normals()
    if n[len(v) - 2, 2] < 0:
        F = [f[:, ::-1] for f in F]; md = T.MeshData(v, F); n = md.normals()
    steep = smooth(.85, .5, n[:, 2]); g = 0
    for w, amp in ((radius / 2.6, .13), (radius / 6, .15), (radius / 15, .16), (radius / 34, .15)) + (((radius / 75, .15), (radius / 160, .13)) if fine else ()):   # fine: for the masses shown several times larger
        g = g + amp * w * facet3(v, n, w, seed + int(w))
    g = g + .035 * radius * noise3(v, radius / 3., seed + 40, 5)
    v = v + n * (g * (.12 + .88 * steep))[:, None]; md = T.MeshData(v, F); n = md.normals()
    up_ = smooth(.62, .86, n[:, 2]); green = up_ * smooth(-.25, .2, noise3(v, radius / 5., seed + 50) + .25)
    md.attrs = dict(rock=1 - green, grass=green * .75, moss=green * .25, scree=0 * green, snow=0 * green, sand=0 * green, wet=.35 * smooth(.1, .5, noise3(v, radius / 4., seed + 60)) * steep)
    md.uv = None
    return md


# x, y offset from the lap's middle, height of the rim, shape, scale, turn. Sizes are metres of radius for scale 1 = 100.
MASSES = [
    # ahead of the bridge, first the near one on the right
    (-215, -640, 118, 0, 1.05, .3), (260, -1250, 205, 1, 2.1, 1.9), (-760, -1500, 300, 2, 2.6, .7), (-1050, -520, 150, 3, 1.25, 4.2),
    (900, -2900, 520, 3, 4.6, 2.2), (-1900, -3300, 640, 1, 5.2, 5.1), (-300, -4600, 720, 2, 6.2, 3.6),
    # beyond the forest (looking along -x) and beyond the start straight (+y)
    (-900, 230, 135, 1, 1.0, 3.0), (-1900, 520, 330, 0, 2.9, 1.1), (-3600, -300, 610, 3, 5., .4), (-720, 1250, 240, 2, 1.7, 2.7), (650, 1750, 330, 0, 2.6, 4.4),
    # beside the meadow (+x)
    (820, 160, 150, 2, 1.15, 5.5), (1750, -450, 330, 0, 2.5, 2.4), (3300, 700, 560, 1, 4.4, 1.0)]

TONES = ((.62, .62, .63), (.85, .82, .78), (.50, .51, .54))      # basalt, granite, dark basalt


def masses(col, land, quality):
    from cave import tint
    mat = tint(T.material("floating"), "ELY_MassRock", (1, 1, 1)); c = land.P[:, :2].mean(0); objs = []; t = mat.node_tree      # colour per object, so that all copies share one mesh in memory
    x = next(n for n in t.nodes if n.type == "BSDF_PRINCIPLED").inputs["Base Color"].links[0].from_node; t.links.new(t.nodes.new("ShaderNodeObjectInfo").outputs["Color"], x.inputs[1])
    n = dict(nu=380, nt=56, nb=190) if quality == "final" else dict(nu=300, nt=40, nb=150)
    big = dict(nu=520, nt=48, nb=250, fine=True) if quality == "final" else dict(nu=420, nt=40, nb=200, fine=True)      # the far ones are 2.5 to 6 times larger: their own meshes with two finer sizes of joint
    shapes = ((46, 120, 11), (38, 95, 23), (62, 140, 37), (30, 150, 58)); data, meshes = {}, {}
    for i, (x, y, z, k, sc, a) in enumerate(MASSES):
        key = (k, sc > 2.3)
        if key not in data:
            u, d, sd = shapes[k]; data[key] = mass(250., u * 2.5, d * 2.5, sd, **big) if key[1] else mass(100., u, d, sd, **n)      # built 2.5 times larger: the rock texture follows the object's own size
            ob = data[key].build(col, f"ELY_mass{k}{'big' if key[1] else ''}", mat, sharp_deg=32); meshes[key] = ob.data; bpy.data.objects.remove(ob)
        ob = bpy.data.objects.new(f"ELY_Mass_{i:02d}", meshes[key]); ob.location = (c[0] + x, c[1] + y, z); ob.scale = (sc / 2.5 if key[1] else sc,) * 3; ob.rotation_euler.z = a
        col.objects.link(ob); objs.append((ob, data[key])); ob.color = (*TONES[i % 3], 1)
    return objs


def far_peaks(col, land):
    """Ordinary mountains that stand in the cloud, 5 to 14 km away: they give the floating ones their scale."""
    c = land.P[:, :2].mean(0)
    f = T.mountains(size=(30000, 30000), center=tuple(c), relief=2300, base=-900, seed=6, glacial=.2)
    X, Y = f.coords(); r = np.hypot(X - c[0], Y - c[1]); z = f.z - 2600 * smooth(7600, 4300, r); rock = np.ones(z.size)
    ny, nx = z.shape; i = np.arange((ny - 1) * nx).reshape(ny - 1, nx)[:, :-1].ravel(); F = np.stack([i, i + 1, i + nx + 1, i + nx], 1)
    keep = z.ravel()[F].max(1) > CLOUD - 120
    md = T.MeshData(np.c_[X.ravel(), Y.ravel(), z.ravel()], [F[keep]]); n = md.normals(); g = smooth(.80, .92, n[:, 2]) * .8
    md.attrs = dict(rock=1 - g, grass=g, moss=0 * g, scree=0 * g, snow=0 * g, sand=0 * g, wet=0 * g)
    return md.build(col, "ELY_FarPeaks", T.material("floating"))


# ------------------------------------------------------------------------------------------------ cloud sea
def billow(x, y, seed):
    """Rounded heads with creases between them."""
    f1, f2, cid, _, _ = worley(x, y, seed)
    return np.sqrt(np.maximum(1 - (f1 / .95) ** 2, 0)) * (.55 + .45 * (cid % 997) / 997)


def cloud_height(x, y):
    wx, wy = 90 * fbm(x / 420, y / 420, 3, seed=71), 90 * fbm(x / 420, y / 420, 3, seed=72)
    X, Y = x + wx, y + wy
    big, mid = fbm(X / 2600, Y / 2600, 4, seed=73), fbm(X / 700, Y / 700, 4, seed=74)
    lift = smooth(-.25, .55, mid + .5 * big)
    h = 40 * big + 34 * mid + lift * (52 * billow(X / 330, Y / 330, 75) + 38 * billow(X / 135 + .3 * mid, Y / 135, 76)) + 30 * billow(X / 56, Y / 56, 77) * (.35 + .65 * lift) + 14 * billow(x / 23 + .4 * mid, y / 23 + .5 * big, 82) + 6 * billow(x / 9.5 + .6 * mid, y / 9.5, 83) * smooth(900, 400, np.hypot(x + 90, y))
    return h - 46


def cloud_sea(col, land, quality):
    c = land.P[:, :2].mean(0); na, nr = (1360, 640) if quality == "final" else (1100, 560)
    a = np.arange(na) * TAU / na; r = 30 * np.exp(np.linspace(0, np.log(26000 / 30), nr)); A, Rr = np.meshgrid(a, r)
    x, y = c[0] + (Rr * np.cos(A)).ravel(), c[1] + (Rr * np.sin(A)).ravel(); rr = Rr.ravel()
    near = smooth(210, 700, rr); h = cloud_height(x, y); cell = rr * TAU / na
    fine = 6.5 * fbm(x / 24, y / 24, 4, seed=78) * smooth(9, 4, cell) + 1.8 * fbm(x / 6, y / 6, 3, seed=79) * smooth(2.5, 1.2, cell)
    z = CLOUD + h * (.42 + .58 * near) - 5 * (1 - near) + fine
    # cap what could reach the road
    top = CLOUD + 24 + 20 * smooth(500, 1500, rr); z = top - 9 * np.log1p(np.exp((top - z) / 9))
    z = z - rr ** 2 / (2 * 6.371e6)
    i = (np.arange(nr - 1)[:, None] * na + np.arange(na)[None]).ravel(); j = (np.arange(nr - 1)[:, None] * na + (np.arange(na)[None] + 1) % na).ravel()
    md = T.MeshData(np.c_[x, y, z], [np.stack([i, j, j + na, i + na], 1)]); n = md.normals()
    if n[:, 2].mean() < 0:
        md.faces = [f[:, ::-1] for f in md.faces]; n = -n
    # swell: every head creeps round a small orbit, so that the sea works without travelling; closes after one lap
    amp = 5 * np.clip(rr / 900, .35, 3.); ph = TAU * fbm(x / 1500, y / 1500, 2, seed=80) * 1.3
    lift = 3.5 * perlin(x / 110, y / 110, 81) * np.clip(rr / 500, .4, 2.)
    md.attrs = {"deep": smooth(-55, 40, h).astype("f4")}
    ob = md.build(col, "ELY_CloudSea", cloud_material()); co = md.verts
    ob.shape_key_add(name="Basis")
    for nm, (u, v, w) in dict(A=(np.cos(ph), np.sin(ph), 1.), B=(-np.sin(ph), np.cos(ph), .4)).items():
        k = ob.shape_key_add(name=nm); k.slider_min, k.slider_max = -1, 1
        k.data.foreach_set("co", (co + np.c_[amp * u, amp * v * .6, lift * w]).astype("f4").ravel())
    return ob


def cloud_material():
    m = bpy.data.materials.new("ELY_Cloud"); m.use_nodes = True; t = m.node_tree; N, ln = t.nodes, t.links.new
    b = N["Principled BSDF"]; b.inputs["Base Color"].default_value = (.86, .87, .89, 1); b.inputs["Roughness"].default_value = 1; b.inputs["Specular IOR Level"].default_value = 0
    b.subsurface_method = "BURLEY"; b.inputs["Subsurface Weight"].default_value = 1; b.inputs["Subsurface Radius"].default_value = (1, 1, 1.05); b.inputs["Subsurface Scale"].default_value = 4.5
    # light that has wandered through the cloud: brighter heads, blue-grey creases
    at = N.new("ShaderNodeAttribute"); at.attribute_name = "deep"
    e = N.new("ShaderNodeMix"); e.data_type = "RGBA"; ln(at.outputs["Fac"], e.inputs[0]); e.inputs[6].default_value = (.012, .018, .030, 1); e.inputs[7].default_value = (.045, .050, .058, 1)
    ln(e.outputs[2], b.inputs["Emission Color"]); b.inputs["Emission Strength"].default_value = 1.
    tc = N.new("ShaderNodeNewGeometry"); bump = None
    for sc, d, w in ((.022, 14., 6.), (.085, 5., 6.), (.30, 1.6, 4.)):
        q = N.new("ShaderNodeTexNoise"); q.inputs["Scale"].default_value = sc; q.inputs["Detail"].default_value = w; q.inputs["Roughness"].default_value = .55; ln(tc.outputs["Position"], q.inputs["Vector"])
        k = N.new("ShaderNodeBump"); k.inputs["Distance"].default_value = d; k.inputs["Strength"].default_value = .8; ln(q.outputs[0], k.inputs["Height"])
        if bump:
            ln(bump.outputs[0], k.inputs["Normal"])
        bump = k
    ln(bump.outputs[0], b.inputs["Normal"])
    return m


def cloud_fringe(col, sea):
    """Thin torn layers just above the cloud surface take the hard edge off every head. They are instances of the sea itself;
    its material tells them apart by their height."""
    src = bpy.data.collections.new("ELY_CloudSource"); src.objects.link(sea); [c.objects.unlink(sea) for c in list(sea.users_collection) if c is not src]
    for i, dz in enumerate((0., 3., 7., 12.5, 20.)):
        o = bpy.data.objects.new(f"ELY_CloudLayer_{i}", None); o.instance_type = "COLLECTION"; o.instance_collection = src; o.location.z = dz; col.objects.link(o)
        if i:
            o.visible_shadow = o.visible_diffuse = o.visible_glossy = False
    m = sea.data.materials[0]; t = m.node_tree; N, ln = t.nodes, t.links.new; solid = N["Principled BSDF"]; out = t.get_output_node("CYCLES"); g = N.new("ShaderNodeNewGeometry"); f = []

    def ramp(x, a, b_, lo, hi, kind="LINEAR"):
        r = N.new("ShaderNodeMapRange"); r.interpolation_type = kind
        for k, q in zip(("Value", "From Min", "From Max", "To Min", "To Max"), (x, a, b_, lo, hi)):
            if isinstance(q, (int, float)): r.inputs[k].default_value = q
            else: ln(q, r.inputs[k])
        return r.outputs[0]

    def mth(op, a, b_):
        r = N.new("ShaderNodeMath"); r.operation = op
        for k, q in enumerate((a, b_)):
            if isinstance(q, (int, float)): r.inputs[k].default_value = q
            else: ln(q, r.inputs[k])
        return r.outputs[0]
    for sc, de in ((.0125, 5.), (.0032, 3.)):
        q = N.new("ShaderNodeTexNoise"); q.inputs["Scale"].default_value = sc; q.inputs["Detail"].default_value = de; q.inputs["Roughness"].default_value = .62; q.inputs["Distortion"].default_value = .6; ln(g.outputs["Position"], q.inputs["Vector"]); f.append(q.outputs[0])
    v = mth("ADD", mth("MULTIPLY", f[0], .65), mth("MULTIPLY", f[1], .35)); oi = N.new("ShaderNodeObjectInfo"); sp = N.new("ShaderNodeSeparateXYZ"); ln(oi.outputs["Location"], sp.inputs[0]); h = sp.outputs[2]
    lo = ramp(h, 3., 20., .38, .55); a = ramp(v, lo, mth("ADD", lo, .22), 0., ramp(h, 3., 20., .60, .24), "SMOOTHSTEP")
    d, l, e = N.new("ShaderNodeBsdfDiffuse"), N.new("ShaderNodeBsdfTranslucent"), N.new("ShaderNodeMixShader"); d.inputs[0].default_value = l.inputs[0].default_value = (.88, .89, .91, 1); e.inputs[0].default_value = .35; ln(d.outputs[0], e.inputs[1]); ln(l.outputs[0], e.inputs[2])
    # opacity 1 at the sea itself, noise above it; solid shader only at the sea
    is_sea = mth("LESS_THAN", h, 1.); body, x, tr = N.new("ShaderNodeMixShader"), N.new("ShaderNodeMixShader"), N.new("ShaderNodeBsdfTransparent"); ln(is_sea, body.inputs[0]); ln(e.outputs[0], body.inputs[1]); ln(solid.outputs[0], body.inputs[2])
    cd = N.new("ShaderNodeCameraData"); a = mth("MULTIPLY", a, ramp(cd.outputs["View Distance"], 450., 1700., 1., 0., "SMOOTHSTEP")); ln(mth("MAXIMUM", a, is_sea), x.inputs[0])      # far off the layers would show as contour lines; ln(tr.outputs[0], x.inputs[1]); ln(body.outputs[0], x.inputs[2]); ln(x.outputs[0], out.inputs["Surface"])


# ------------------------------------------------------------------------------------------------ moving cloud shadow
def tile_noise(ny, nx, beta, seed, lo=1, aspect=1.):
    """Noise image that wraps in both directions."""
    g = np.random.default_rng(seed); f = np.fft.fft2(g.standard_normal((ny, nx)))
    ky, kx = np.fft.fftfreq(ny)[:, None] * ny * aspect, np.fft.fftfreq(nx)[None] * nx; k = np.hypot(kx, ky); k[0, 0] = 1
    a = k ** -beta * (k >= lo); a[0, 0] = 0; z = np.fft.ifft2(f * a).real
    return (z - z.mean()) / z.std()


def image(name, arr, rgba=None):
    ny, nx = arr.shape; im = bpy.data.images.new(name, nx, ny, float_buffer=False, is_data=True); a = np.ones((ny, nx, 4), "f4"); a[..., :3] = arr[..., None]
    if rgba is not None:
        a[..., 3] = rgba
    im.pixels.foreach_set(a.ravel()); im.update(); im.pack()
    return im


def shadow_layer(col, land, phase=0.):
    """Broken cloud high above, seen only by shadow rays: soft patches of shade that cross the land once per lap."""
    c = land.P[:, :2].mean(0); z = tile_noise(768, 256, 1.75, 5, aspect=1 / 3.)
    im = image("ELY_shade", np.clip(smooth(.15, 1.05, z), 0, 1))
    S = 12000.; me = bpy.data.meshes.new("ELY_Shade"); me.from_pydata([(-S, -S, 0), (S, -S, 0), (S, S, 0), (-S, S, 0)], [], [(0, 1, 2, 3)])
    ob = bpy.data.objects.new("ELY_Shade", me); ob.location = (c[0], c[1], 1500); col.objects.link(ob)
    ob.visible_camera = ob.visible_diffuse = ob.visible_glossy = ob.visible_transmission = ob.visible_volume_scatter = False
    m = bpy.data.materials.new("ELY_Shade"); m.use_nodes = True; m["no_haze"] = 1; t = m.node_tree; t.nodes.clear(); N, ln = t.nodes, t.links.new
    g = N.new("ShaderNodeNewGeometry"); mp = N.new("ShaderNodeMapping"); mp.name = "Drift"; mp.inputs["Scale"].default_value = (1 / 900., 1 / 2700., 1); mp.inputs["Rotation"].default_value = (0, 0, .5)
    i = N.new("ShaderNodeTexImage"); i.image = im; i.interpolation = "Cubic"; r = N.new("ShaderNodeMapRange"); r.inputs["To Min"].default_value = 1; r.inputs["To Max"].default_value = .10
    tr = N.new("ShaderNodeBsdfTransparent"); o = N.new("ShaderNodeOutputMaterial")
    ln(g.outputs["Position"], mp.inputs[0]); ln(mp.outputs[0], i.inputs[0]); ln(i.outputs[0], r.inputs["Value"]); ln(r.outputs[0], tr.inputs[0]); ln(tr.outputs[0], o.inputs[0]); me.materials.append(m)
    def at(f):
        mp.inputs["Location"].default_value = (phase + f / 1800., .37 * phase, 0)
    at(0)
    return at


# ------------------------------------------------------------------------------------------------ falling water
class Falls:
    """Sheets of falling water torn into veils by the wind. All motion closes over 1800 frames."""

    def __init__(self, col):
        self.col = col; self.maps = []
        ny, nx = 1024, 256
        a = tile_noise(ny, nx, 1.25, 41, lo=2, aspect=5.); b = tile_noise(ny, nx, 1.5, 42, lo=1, aspect=2.6)
        self.im = image("ELY_water", np.clip(.5 + .22 * a, 0, 1)); self.im2 = image("ELY_veil", np.clip(.5 + .22 * b, 0, 1))

    def add(self, name, top, width, height, facing, wind, seed=0, speed=17., layers=3):
        """top: lip centre; facing: yaw of the sheet's width axis; wind: sideways drift in metres at the foot."""
        g = np.random.default_rng(seed); nv, nu = 90, 9; V, F, UV, K = [], [], [], []
        ax = np.array([math.cos(facing), math.sin(facing)]); out = np.array([-ax[1], ax[0]])
        for l in range(layers):
            v = np.linspace(0, 1, nv)[:, None]; u = np.linspace(-1, 1, nu)[None]; o = len(V) and sum(len(q) for q in V)
            w = width * (1 + (.9 + .5 * l) * v ** 1.1) * (.8 + .25 * l); sway = np.interp(v[:, 0], np.linspace(0, 1, 7), np.r_[0, g.uniform(-.5, .5, 6) * np.linspace(.2, 1.4, 6)])[:, None] * width
            off = u * w / 2 + sway + wind * v ** 2.0 * (.8 + .3 * l); dep = (l - 1) * (.25 + .06 * width) + .9 * v ** .6 * (2 + .1 * width) + .10 * wind * v ** 2
            z = top[2] - height * v ** 1.05 + 0 * u; X = top[0] + off * ax[0] + dep * out[0]; Y = top[1] + off * ax[1] + dep * out[1]
            V.append(np.stack([X + 0 * z, Y + 0 * z, z], -1).reshape(-1, 3)); UV.append(np.stack([u * .5 + .5 + 0 * v, v * height / 64. + 0 * u], -1).reshape(-1, 2) + [g.random() * 7, g.random() * 7])
            K.append(np.stack([(1 - np.abs(u) ** 2.2) + 0 * v, v + 0 * u], -1).reshape(-1, 2))
            i = (np.arange(nv - 1)[:, None] * nu + np.arange(nu - 1)[None]).ravel() + o; F.append(np.stack([i, i + 1, i + nu + 1, i + nu], 1))
        V, F, UV, K = map(np.concatenate, (V, F, UV, K)); me = bpy.data.meshes.new(name); me.from_pydata(V.tolist(), [], F.tolist()); me.polygons.foreach_set("use_smooth", [True] * len(F))
        li = np.empty(len(me.loops), int); me.loops.foreach_get("vertex_index", li); me.uv_layers.new(name="UVMap").data.foreach_set("uv", UV[li].astype("f4").ravel())
        me.attributes.new("edge", "FLOAT", "POINT").data.foreach_set("value", K[:, 0].astype("f4")); me.attributes.new("drop", "FLOAT", "POINT").data.foreach_set("value", K[:, 1].astype("f4"))
        ob = bpy.data.objects.new(name, me); self.col.objects.link(ob); me.materials.append(self.material(max(1, round(speed * 60 / 64.)))); return ob

    def material(self, turns):
        nm = f"ELY_Water_{turns}"; m = bpy.data.materials.get(nm)
        if m:
            return m
        m = bpy.data.materials.new(nm); m.use_nodes = True; t = m.node_tree; t.nodes.clear(); N, ln = t.nodes, t.links.new

        def math_(op, a, b=0., c=None):
            q = N.new("ShaderNodeMath"); q.operation = op
            for i, s in enumerate((a, b) if c is None else (a, b, c)):
                if isinstance(s, (int, float)): q.inputs[i].default_value = s
                else: ln(s, q.inputs[i])
            return q.outputs[0]

        def rng(x, a, b, lo=0., hi=1.):
            q = N.new("ShaderNodeMapRange"); q.interpolation_type = "SMOOTHSTEP"
            for k, s in zip(("Value", "From Min", "From Max", "To Min", "To Max"), (x, a, b, lo, hi)):
                if isinstance(s, (int, float)): q.inputs[k].default_value = s
                else: ln(s, q.inputs[k])
            return q.outputs[0]
        uv = N.new("ShaderNodeUVMap"); at = {}
        for k in ("edge", "drop"):
            q = N.new("ShaderNodeAttribute"); q.attribute_name = k; at[k] = q.outputs["Fac"]
        tx = []
        for im, sc, n in ((self.im, (1, 1, 1), turns), (self.im2, (.5, 1, 1), max(1, turns - 3)), (self.im2, (1, 1, 1), max(1, turns // 2))):
            mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = sc; ln(uv.outputs[0], mp.inputs[0]); i = N.new("ShaderNodeTexImage"); i.image = im; ln(mp.outputs[0], i.inputs[0]); tx.append(i.outputs[0]); self.maps.append((mp, n))
        s = math_("ADD", math_("MULTIPLY", tx[0], .55), math_("ADD", math_("MULTIPLY", tx[1], .3), math_("MULTIPLY", tx[2], .35)))
        lo = rng(at["drop"], 0., .9, .36, .62); a = rng(s, lo, math_("ADD", lo, rng(at["drop"], 0, .8, .16, .34)))
        a = math_("MULTIPLY", a, rng(at["edge"], 0., .75)); a = math_("MULTIPLY", a, rng(at["drop"], .5, 1., .8, 0.)); a = math_("MULTIPLY", a, rng(at["drop"], 0., .02))
        d, l, tr = N.new("ShaderNodeBsdfDiffuse"), N.new("ShaderNodeBsdfTranslucent"), N.new("ShaderNodeBsdfTransparent")
        d.inputs[0].default_value = (.86, .89, .92, 1); l.inputs[0].default_value = (.86, .89, .92, 1)
        x = N.new("ShaderNodeMixShader"); x.inputs[0].default_value = .5; ln(d.outputs[0], x.inputs[1]); ln(l.outputs[0], x.inputs[2])
        y = N.new("ShaderNodeMixShader"); ln(a, y.inputs[0]); ln(tr.outputs[0], y.inputs[1]); ln(x.outputs[0], y.inputs[2]); o = N.new("ShaderNodeOutputMaterial"); ln(y.outputs[0], o.inputs[0])
        return m

    def at(self, f):
        for mp, n in self.maps:
            mp.inputs["Location"].default_value[1] = n * f / 1800. % 1. if f != 1800 else 0.
