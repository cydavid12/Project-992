"""Things that stand in the Swiss Alps scene: ploughed snowbanks, forest, cable car, hamlet, oncoming traffic, snow on the car."""
import math
import numpy as np
import place as P
from place import smooth


# ---------------------------------------------------------------- snow
def snow_material(name="P992_AlpsSnow", packed=False):
    """Clean snow, dirt and ice by the vertex attribute `dirt`; grains and crust by noise."""
    import bpy
    from terrain_mat import NT
    m = bpy.data.materials.get(name)
    if m: return m
    m = bpy.data.materials.new(name); m.use_nodes = True; t = m.node_tree; t.nodes.clear(); nt = NT(t)
    p = nt("ShaderNodeTexCoord", "Object"); dirt = nt.attr("dirt")
    N = lambda s, d=4., r=.6: nt("ShaderNodeTexNoise", 0, None, Vector=p, Scale=s, Detail=d, Roughness=r)
    if packed:
        big, fine, grit = N(28), N(170, 3.), N(420, 2.)
    else:
        big, fine, grit = N(1.7, 5.), N(14, 5., .68), N(75, 3., .7)
    f = nt.ramp(nt.add(dirt, nt.mul(nt.sub(nt.add(nt.mul(big, .6), nt.mul(fine, .4)), .5), 1.3)), .18, .95)
    c = nt.col(f, (.80, .835, .88), (.36, .335, .30))
    speck = nt.mul(nt.ramp(grit, .60, .70), nt.ramp(dirt, .05, .5)); c = nt.col(nt.mul(speck, .8), c, (.085, .078, .07))
    h = nt.add(nt.add(nt.mul(big, .05 if not packed else .004), nt.mul(fine, .022 if not packed else .0016)), nt.mul(grit, .004 if not packed else .0005))
    b = nt("ShaderNodeBump", 0, None, Strength=.8, Distance=1.0, Height=h)
    s = nt("ShaderNodeBsdfPrincipled", None, None, Base_Color=c, Roughness=nt.lerp(f, .58, .82), IOR=1.31, Normal=b)
    s.inputs["Specular IOR Level"].default_value = .4
    s.inputs["Subsurface Weight"].default_value = .22 if not packed else .0
    s.inputs["Subsurface Radius"].default_value = (.35, .6, 1.0); s.inputs["Subsurface Scale"].default_value = .05
    nt("ShaderNodeOutputMaterial", None, None, Surface=s.outputs[0]); return m


def bank_height(side, s, L):
    """Height of the ploughed bank: tall on the hill side, low where the lake should stay in sight."""
    import terrain_core as C
    s = np.asarray(s, float) % L; a = 2 * np.pi * s / L; q = 5.5
    n = C.fbm(q * np.cos(a) * 2.2 + 9 * side, q * np.sin(a) * 2.2, 4, seed=61 + side)
    n2 = C.fbm(L / (2 * np.pi) / 3.2 * np.cos(a), L / (2 * np.pi) / 3.2 * np.sin(a) + 40 * side, 3, seed=71 + side)
    inner = side > 0                                                     # right-hand side = inside of the circuit
    leg_b = smooth(255, 300, s) * smooth(520, 470, s); leg_a = smooth(600, 660, s) + smooth(100, 60, s)
    base = (.92 - .22 * leg_a - .50 * leg_b) if inner else (.36 + .85 * leg_b + .75 * smooth(172, 190, s) * smooth(300, 255, s))
    return np.clip(base * (1 + .42 * n) + .16 * n2 * base, .20, 2.0)


def banks(surf, land, col, mat, quality, s0=None, s1=None, name="P992_AlpsBank", shift=0., lap=None, ends=(1, 1)):
    """Both banks from s0 to s1 (stations may pass the lap end). Returns objects."""
    import terrain_core as C, terrain_mesh as M
    L = surf.length if surf.seg.loop else 1e9; HL = lap or L; s0 = P.EXIT + .6 if s0 is None else s0; s1 = L + P.MOUTH - .6 if s1 is None else s1
    ds = .16 if quality == "final" else .3; out = []
    t = np.array([0, .03, .06, .10, .15, .21, .28, .36, .45, .55, .66, .80, 1.0, 1.25, 1.55, 1.9, 2.3, 2.8, 3.4, 4.1, 4.9, 5.8])
    prof = np.interp(t, [0, .06, .28, .55, .80, 1.9, 3.4, 4.9, 5.8], [-.06, .14, .66, .93, 1.0, .97, .62, .15, -.12])
    for side in (-1, 1):
        s = np.arange(s0, s1 + ds / 2, ds); f = surf.frame(s % L); pos, right = np.asarray(f["pos"]), np.asarray(f["right"])
        edge = np.abs(np.asarray(surf.side("right" if side > 0 else "left", s % L)["shoulder"], float)) * np.ones(len(s)); r2 = right[:, :2] / np.linalg.norm(right[:, :2], axis=1, keepdims=True)
        H = bank_height(side, s + shift, HL) * (smooth(s0 - 2, s0 + 9, s) if ends[0] else 1) * (smooth(s1 + 2, s1 - 9, s) if ends[1] else 1) + .04
        S, T = np.meshgrid(s, t, indexing="ij"); 
        X0, Y0 = pos[:, 0:1] + r2[:, 0:1] * side * edge[:, None], pos[:, 1:2] + r2[:, 1:2] * side * edge[:, None]
        nz = lambda wl, sd, o=3, k=1., rid=False: C.fbm((X0 + 3.1 * T * k + 7 * side) / wl, (Y0 - 2.3 * T * k) / wl, o, seed=sd, ridged=rid)
        wob = .24 * nz(5.5, 5) + .11 * nz(1.1, 6)                           # the plough edge wanders
        cut = smooth(0, .12, T) * smooth(.95, .3, T)
        led = nz(2.1, 41, 3, .4); chunk = cut * (.20 * np.abs(nz(.62, 8, 4, 2.4)) + .08 * nz(.17, 9, 3, 3.) + .07 * np.round(3 * (T * 2.2 + led)) % .14)
        D = .10 + T * (1 + .12 * nz(8, 12)) + (wob + chunk) * smooth(5.5, 1.5, T) + .10
        U = side * (edge[:, None] + D); x, y = pos[:, 0:1] + r2[:, 0:1] * U, pos[:, 1:2] + r2[:, 1:2] * U
        ze = (pos[:, 2:3] - np.tan(np.asarray(f["bank"]))[:, None] * side * edge[:, None]) * np.ones_like(T)
        zl = np.concatenate([land.height(x[i:i + 4000].ravel(), y[i:i + 4000].ravel()) for i in range(0, len(x), 4000)]).reshape(x.shape)
        w = smooth(.6, 4.2, T); z = ze * (1 - w) + np.maximum(zl, ze - 3) * w
        lump = (.13 * nz(1.6, 21, 4) + .05 * nz(.4, 22, 3)) * smooth(.12, .6, T) * smooth(5.6, 3.5, T)
        z = z + H[:, None] * prof * (1 + .10 * nz(2.4, 23)) + lump * np.minimum(1, H[:, None] / .6)
        strata = .5 + .5 * np.sin(z * 17 + 3 * nz(6, 31))                     # layers of earlier clearings
        dirt = np.clip(1.0 * smooth(.26, .02, T + .12 * nz(.8, 35)) + cut * (.50 * strata ** 3 + .30 * nz(.9, 33)) + .08 * smooth(1.6, .4, T) + .10 * nz(2.2, 34), 0, 1)
        n, m = T.shape; i, j = np.meshgrid(np.arange(n - 1), np.arange(m - 1), indexing="ij"); q = (i * m + j).ravel()
        F = np.stack([q, q + m, q + m + 1, q + 1], 1); F = F if side < 0 else F[:, ::-1]; F = F[:, ::-1]
        md = M.MeshData(np.stack([x, y, z], -1).reshape(-1, 3), [F], {"dirt": dirt.ravel()}); assert np.isfinite(md.verts).all(), "bank left the road"
        out.append(md.build(col, f"{name}_{'R' if side > 0 else 'L'}", mat))
        out.append(clods(surf, col, mat, s0 + 4, s1 - 4, side, edge.mean(), 9 if quality == "final" else 5, f"{name}_clods{'R' if side > 0 else 'L'}"))
    return out


def clods(surf, col, mat, s0, s1, side, edge, per_m, name):
    """Broken lumps along the foot of a bank, a few on the shoulder."""
    import terrain_mesh as M
    g = np.random.default_rng(91 + side); n = int((s1 - s0) * per_m); L = surf.length if surf.seg.loop else 1e9
    s = np.sort(g.uniform(s0, s1, n)); keep = g.random(n) < .25 + .75 * (np.sin(s / 7.3 + side) + np.sin(s / 2.9) > .1); s = s[keep]; n = len(s)
    size = np.clip(.028 * (1 / np.maximum(g.random(n), .012)) ** .55, .02, .26); u = side * (edge + .16 + g.normal(0, .13, n) - .05 * (size < .06))
    f = surf.frame(s % L); p, r = np.asarray(f["pos"]), np.asarray(f["right"]); c = p + r * u[:, None]; c[:, 2] += size * .22
    protos = [M.boulder(1.0, 400 + k, 1, .45) for k in range(8)]; k = g.integers(0, 8, n); V, F, A, o = [], [], [], 0
    for a in range(n):
        q = protos[k[a]]; th = g.uniform(0, 6.283); R = np.array([[math.cos(th), -math.sin(th), 0], [math.sin(th), math.cos(th), 0], [0, 0, 1]])
        v = (q.verts * size[a] * g.uniform(.75, 1.2, 3)) @ R.T + c[a]; V.append(v); F.append(q.triangles() + o); A.append(np.full(len(v), g.uniform(.1, .75))); o += len(v)
    return M.MeshData(np.concatenate(V), [np.concatenate(F)], {"dirt": np.concatenate(A)}).build(col, name, mat)


# ---------------------------------------------------------------- forest
def forest(surf, land, quality, wind, cam, col, keep=()):
    import vegetation as veg, terrain_core as C
    g = np.random.default_rng(37); c = P.centreline(4.0); lib = veg.Library(quality=quality, season="winter", snow=.55, wind=wind, seed=5, collection=col)

    def pts(n, r0, r1, dens, seed):
        r = np.sqrt(g.uniform(r0 * r0, r1 * r1, n)); a = g.uniform(0, 2 * np.pi, n); x, y = 50 + r * np.cos(a), 20 + r * np.sin(a)
        z = land.ground(x, y); gx, gy = land.ground(x + 6, y) - z, land.ground(x, y + 6) - z; sl = np.hypot(gx, gy) / 6
        d = np.min(np.hypot(x[:, None] - c[None, ::3, 0], y[:, None] - c[None, ::3, 1]), 1)
        f = C.fbm(x / 190, y / 190, 4, seed=seed) + .5 * C.fbm(x / 40, y / 40, 3, seed=seed + 1)
        line = 330 + 130 * C.fbm(x / 500, y / 500, 3, seed=9)
        ok = (z > P.LAKE_Z + 3) & (sl < .95) & (f > dens) & (g.random(n) < smooth(line + 60, line - 120, z)) & (d > 11)
        west = (x < 8) & (x > -330) & (np.abs(y - 60) < 520); ok &= ~west | ((g.random(n) < .10) & (d > 26))      # the reservoir stays in view
        inner = (d < 60) & (x > 0) & (x < 110) & (y > -125) & (y < 165); stand = C.fbm(x / 55, y / 55, 3, seed=77); ok &= ~inner | ((g.random(n) < .5) & (stand > .22))
        sunny = (x > 100) & (x < 420) & (y > -260) & (y < 130); ok &= ~sunny | ((g.random(n) < .8) & (stand > np.where(x < 200, .16, -.05)))           # gaps that let the low sun reach the road
        for kx, ky, kr in keep: ok &= np.hypot(x - kx, y - ky) > kr
        return np.stack([x, y, z - .25], 1)[ok]
    near, mid, far = pts(16000, 0, 420, -.06, 11), pts(70000, 420, 1300, -.03, 11), pts(260000, 1300, 4300, .0, 11)
    out = []
    guard = veg.RoadGuard([(c, 4.0)], clearance=2.2)
    for nm, p, lod in (("near", near, None), ("mid", mid, None), ("far", far, 3)):
        n = len(p); sp = np.where(g.random(n) < .05, "larch", "spruce").astype(object)
        q = veg.Placements(sp, g.integers(0, 12, n), p, g.uniform(0, 6.283, n), np.clip(g.normal(.82, .24, n), .32, 1.35), np.abs(g.normal(0, .02, n)), g.uniform(0, 6.283, n))
        if nm == "near": q = guard.apply(q)
        away = np.min(np.hypot(q.pos[:, None, 0] - cam[None, :, 0], q.pos[:, None, 1] - cam[None, :, 1]), 1) if nm == "near" else np.full(len(q), 1e3)
        q.variant %= 6                                                    # few source trees: yaw, size and lean hide the repeats
        for lv, (d0, d1) in enumerate(((0, 0), (0, 42), (42, 170), (170, 1e9))):
            m = (away >= d0) & (away < d1)
            if m.any(): out += lib.place(q.filter(m), name=f"{nm}{lv}", lod=lv, cull=False)
        print("forest", nm, len(q), flush=True)
    return out, lib


# ---------------------------------------------------------------- cable car
CABLE = dict(a=(-300., -40.), b=(760., -92.), speed=5.0, n=9, gauge=2.9)


def cable_line(land):
    a, b = np.array(CABLE["a"]), np.array(CABLE["b"]); L = np.hypot(*(b - a)); d = (b - a) / L
    u = np.array([0, 215, 520, 800, L]); xy = a + u[:, None] * d; top = land.ground(xy[:, 0], xy[:, 1]) + np.array([9, 20, 21, 24, 10])
    q = np.linspace(0, L, 500); k = np.clip(np.searchsorted(u, q) - 1, 0, 3); f = (q - u[k]) / (u[k + 1] - u[k]); z = top[k] * (1 - f) + top[k + 1] * f - 4 * .022 * (u[k + 1] - u[k]) * f * (1 - f)
    return dict(L=L, d=d, a=a, u=u, xy=xy, top=top, q=q, z=z)


def _mat(name, col, rough=.5, metal=0., **k):
    import bpy
    m = bpy.data.materials.get(name)
    if m: return m
    m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*col, 1); b.inputs["Roughness"].default_value = rough; b.inputs["Metallic"].default_value = metal
    for a, v in k.items(): b.inputs[a.replace("_", " ")].default_value = v
    return m


def _box(bm, c, s, mat=0, bevel=0.):
    import bmesh
    from mathutils import Matrix, Vector
    r = bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation(c) @ Matrix.Diagonal((*s, 1)))
    for f in {f for v in r["verts"] for f in v.link_faces}: f.material_index = mat
    if bevel:
        e = list({e for v in r["verts"] for e in v.link_edges}); q = bmesh.ops.bevel(bm, geom=e, offset=bevel, segments=3, profile=.5, affect="EDGES")
        for f in q["faces"]: f.material_index = mat


def _tube(bm, a, b, r0, r1=None, mat=0, n=14):
    import bmesh
    from mathutils import Matrix, Vector
    a, b = Vector(a), Vector(b); d = b - a
    q = bmesh.ops.create_cone(bm, cap_ends=True, segments=n, radius1=r0, radius2=r1 if r1 is not None else r0, depth=d.length, matrix=Matrix.Translation((a + b) / 2) @ d.to_track_quat("Z", "Y").to_matrix().to_4x4())
    for f in {f for v in q["verts"] for f in v.link_faces}: f.material_index = mat; f.smooth = len(f.verts) == 4


def _object(bm, name, mats, col):
    import bpy
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    for m in mats: me.materials.append(m)
    o = bpy.data.objects.new(name, me); col.objects.link(o); return o


def cable_car(land, col, frames, t0, fps=30):
    """Ropes, steel towers and cabins that advance three cabin spacings per 60 s loop. Returns the cabin roots."""
    import bpy, bmesh
    C = cable_line(land); L, d = C["L"], C["d"]; side = np.array([-d[1], d[0]]); ang = math.atan2(d[1], d[0])
    steel, dark = _mat("P992_AlpsGalv", (.42, .43, .44), .5, .85), _mat("P992_AlpsCableDark", (.03, .03, .032), .55, .6)
    red, glass, conc = _mat("P992_AlpsCabin", (.46, .022, .018), .28, 0., Coat_Weight=.6), _mat("P992_AlpsCabinGlass", (.025, .03, .035), .06, 0.), _mat("P992_AlpsFooting", (.38, .37, .35), .9)
    for sg in (-1, 1):
        cu = bpy.data.curves.new("P992_AlpsRope", "CURVE"); cu.dimensions = "3D"; cu.bevel_depth = .027; cu.bevel_resolution = 2; sp = cu.splines.new("POLY"); sp.points.add(len(C["q"]) - 1)
        xy = C["a"] + C["q"][:, None] * d + side * sg * CABLE["gauge"]; sp.points.foreach_set("co", np.c_[xy, C["z"], np.ones(len(xy))].ravel())
        o = bpy.data.objects.new("P992_AlpsRope", cu); cu.materials.append(dark); col.objects.link(o)
    for i in range(1, 4):
        g = float(land.ground(*[np.array([v]) for v in C["xy"][i]])[0]); h = C["top"][i] - g; bm = bmesh.new()
        _tube(bm, (0, 0, -3), (0, 0, h - .5), .62, .36, 0, 24); _box(bm, (0, 0, h + .32), (.42, 7.4, .45), 0, .04); _tube(bm, (0, 0, -3), (0, 0, .7), 1.25, 1.2, 2, 20)
        for sg in (-1, 1):
            _box(bm, (0, sg * CABLE["gauge"], h + .02), (3.6, .10, .20), 0, .02)
            for q in np.linspace(-1.6, 1.6, 8): _tube(bm, (q, sg * CABLE["gauge"] - .07, h - .16), (q, sg * CABLE["gauge"] + .07, h - .16), .16, .16, 1, 16)
            _tube(bm, (0, sg * 3.3, h + .5), (0, sg * 3.3, h + 1.4), .03, .03, 0, 8)
        for z in np.arange(1, h - .6, .32): _tube(bm, (.72, -.2, z), (.72, .2, z), .014, .014, 0, 6)
        for y in (-.2, .2): _tube(bm, (.72, y, .5), (.72, y, h - .5), .02, .02, 0, 6)
        o = _object(bm, f"P992_AlpsTower_{i}", [steel, dark, conc], col); o.location = (*C["xy"][i], g); o.rotation_euler.z = ang
    # cabin: origin on the rope
    bm = bmesh.new(); _box(bm, (0, 0, -3.35), (2.25, 1.95, .75), 0, .16); _box(bm, (0, 0, -2.35), (2.12, 1.82, 1.45), 1, .10); _box(bm, (0, 0, -1.58), (2.25, 1.95, .24), 0, .09)
    for x in (-1, 1):
        for y in (-1, 1): _box(bm, (x * 1.03, y * .88, -2.4), (.10, .10, 1.6), 0, .02)
    for y in (-1, 1): _box(bm, (0, y * .92, -2.4), (.06, .03, 1.6), 2); _box(bm, (.55, y * 1.02, -3.1), (.9, .06, 1.0), 2, .02)
    _tube(bm, (0, 0, -1.5), (0, 0, -.3), .05, .05, 2); _box(bm, (0, 0, -.08), (.9, .22, .28), 2, .04)
    proto = _object(bm, "P992_AlpsCabinProto", [red, glass, steel], col); me = proto.data; bpy.data.objects.remove(proto)
    roots, n = [], CABLE["n"]; step = L / n
    sp = 3 * step / 60.0                                                  # exactly three spacings per loop
    for sg in (-1, 1):
        for i in range(n):
            o = bpy.data.objects.new(f"P992_AlpsCabin_{'U' if sg > 0 else 'D'}{i}", me); col.objects.link(o); o.rotation_mode = "XYZ"; prev = None
            for f in np.arange(-6, frames + 7, 6):
                t = t0 + f / fps; u = ((i + (.18 if sg > 0 else .55)) * step + sg * sp * t) % L; hid = bool(u < 9 or u > L - 9)
                if prev is not None and abs(u - prev) > L / 2:                # recycled inside the station
                    for c in ("location",): o.keyframe_insert(c, frame=f - 5)
                xy = C["a"] + u * d + side * sg * CABLE["gauge"]; o.location = (*xy, float(np.interp(u, C["q"], C["z"])))
                o.rotation_euler = (.022 * math.sin(2 * math.pi * (6 * t / 60 + i * .31)), .012 * math.sin(2 * math.pi * (9 * t / 60 + i * .17)), ang)
                for c in ("location", "rotation_euler"): o.keyframe_insert(c, frame=f + 1)
                o.hide_render = hid; o.keyframe_insert("hide_render", frame=f + 1); prev = u
            _linear(o); roots.append(o)
    return roots


def _linear(o):
    for layer in o.animation_data.action.layers:
        for st in layer.strips:
            for bag in st.channelbags:
                for fc in bag.fcurves:
                    for k in fc.keyframe_points: k.interpolation = "LINEAR"


# ---------------------------------------------------------------- hamlet
HAMLET = None


def hamlet_sites(land):
    """A sunny shelf that the chase camera sees over the low bank on the west leg. Found from the land itself."""
    g = np.random.default_rng(12); eye = np.array([1.6, 0., 1.4]); r = []; x, y = np.meshgrid(np.arange(-620, 60, 15.), np.arange(520, 1500, 15.)); x, y = x.ravel(), y.ravel(); z = land.ground(x, y)
    sl = np.hypot(land.ground(x + 10, y) - land.ground(x - 10, y), land.ground(x, y + 10) - land.ground(x, y - 10)) / 20; br = np.degrees(np.arctan2(x, y)); dist = np.hypot(x, y)
    seen = np.ones(len(x), bool)
    for t in np.linspace(.04, .97, 60): seen &= land.ground(eye[0] + (x - eye[0]) * t, y * t) < eye[2] + (z + 5 - eye[2]) * t
    ok = seen & (br < 2) & (br > -40) & (z > P.LAKE_Z + 4) & (sl < .7); score = sl + dist / 2600 - .004 * np.clip(z + 30, 0, 70)
    if not ok.any(): return r
    best = max(np.flatnonzero(ok), key=lambda i: -score[i] + .35 * (ok & (np.hypot(x - x[i], y - y[i]) < 90) & (sl < .5)).sum() / 40); c = x[best], y[best]
    print("hamlet at", c, z[best], "slope", round(float(sl[best]), 2), flush=True)
    for i in range(400):
        a, b = c[0] + g.normal(0, 60), c[1] + g.normal(0, 45); h = float(land.ground(np.array([a]), np.array([b]))[0])
        if h > P.LAKE_Z + 4 and all(math.hypot(a - p, b - q) > 21 for p, q, _ in r): r.append((a, b, h))
        if len(r) == 14: break
    return r


def hamlet(land, col, sites=None):
    import buildings as B
    sites = sites or hamlet_sites(land); g = np.random.default_rng(4); kit = B.Kit("alps", seed=16, route=P.centreline().tolist())
    for i, (x, y, z) in enumerate(sites):
        yaw = B.face(x, y, 0, 0) + g.normal(0, .3)
        kit.add("clock_tower" if i == 0 else "alpine_hotel" if i in (3, 8) else "chalet", at=(x, y, z - .6), yaw=yaw, **(dict(height=24) if i == 0 else {}))
    o = kit.build(col); B.set_env(hour=9.1, wet=.1, snow=1.0, grime=.35); return o


# ---------------------------------------------------------------- oncoming traffic
def traffic(surf, col, frames, t0, hide=None, fps=30):
    """Two vehicles that lap the circuit the other way once per loop; each meets the car twice."""
    import traffic as TR
    lib = TR.Library(collection=col, quality="final"); L = surf.length; u = float(surf.lane_center("L1", 0.0)); out = []
    for kind, s_at0, seed, paint in (("suv", 667., 5, (.035, .055, .075)), ("coach", 397., 8, (.62, .36, .02))):
        v = lib.spawn(kind, name="Alps_" + kind, seed=seed, lod=0, paint=paint, dirt=.55, wet=.15); v.set_lamps(head=.7, drl=1, tail=.5)
        for f in np.arange(-6, frames + 7, 6):
            t = t0 + f / fps; dist = L * t / 60; s = (s_at0 - dist) % L; q = surf.frame(s); p = np.asarray(surf.point(s, u)); wb = v.WB
            ah = surf.frame((s - wb) % L); pa = np.asarray(surf.point((s - wb) % L, u)); dv = pa - p
            v.drive(f + 1, p.tolist(), _unwrap(v, math.atan2(-dv[0], dv[1])), dist, steer=-float(ah["kappa"]) * wb, pitch=math.atan2(dv[2], np.hypot(*dv[:2])), roll=-float(q["bank"]))
            if hide:
                h = any(a < s < b for a, b in hide)
                for o in v.obs: o.hide_render = h; o.keyframe_insert("hide_render", frame=f + 1)
        out.append(v.root)
    return out


_yaw = {}


def _unwrap(v, a):
    p = _yaw.get(v.name, a); a = p + (a - p + math.pi) % (2 * math.pi) - math.pi; _yaw[v.name] = a; return a


# ---------------------------------------------------------------- snow on the car
def car_snow(root, seed=3):
    """Packed snow on arches, sills and the lower rear bumper, laid on the real surface. Nothing near the exhaust, plate or lamps."""
    import bpy, terrain_mesh as M, terrain_core as C
    dg = bpy.context.evaluated_depsgraph_get(); inv = root.matrix_world.inverted(); g = np.random.default_rng(seed); PT, NR, AR = [], [], []
    skip = ("Hub", "Spin", "Wheel", "Tire", "Tyre", "Exhaust", "Lamp", "Light", "Glass", "Plate", "Interior", "Seat", "Decal", "Wing", "Mirror", "Helmet", "Steering")
    for o in root.children_recursive:
        if o.type != "MESH" or o.hide_render or any(k in o.name for k in skip) or any("Spin" in (a.name if a else "") or "Hub" in (a.name if a else "") for a in _parents(o)): continue
        e = o.evaluated_get(dg); me = e.to_mesh(); me.calc_loop_triangles(); T = np.empty(len(me.loop_triangles) * 3, np.int32); me.loop_triangles.foreach_get("vertices", T)
        V = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get("co", V); W = np.array(inv @ o.matrix_world); V = V.reshape(-1, 3) @ W[:3, :3].T + W[:3, 3]; e.to_mesh_clear()
        if not len(T): continue
        q = V[T.reshape(-1, 3)]; n = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]); a = np.linalg.norm(n, axis=1) / 2; c = q.mean(1)
        out = np.sign((n * (c - [0, 1.2, .55])).sum(1)); n = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9) * np.where(out == 0, 1, out)[:, None]
        ok = (c[:, 2] < .80) & (c[:, 2] > .10) & (a > 0); PT.append(q[ok]); NR.append(n[ok]); AR.append(a[ok])
    Q, N, A = np.concatenate(PT), np.concatenate(NR), np.concatenate(AR); n = 900000; k = g.choice(len(A), n, p=A / A.sum()); b = g.dirichlet((1, 1, 1), n)
    p = (Q[k] * b[..., None]).sum(1); nr = N[k]; x, y, z = p.T; ax = np.abs(x)
    rear = smooth(-.55, -.80, y) * smooth(.52, .20, z) * smooth(.44, .74, ax) * smooth(.05, .5, -nr[:, 1] + .5 * np.abs(nr[:, 0]) + .3 * nr[:, 2])
    arch = lambda y0, r: smooth(r + .125, r + .012, np.hypot(y - y0, z - .36)) * smooth(r - .03, r + .0, np.hypot(y - y0, z - .36)) * smooth(.70, .84, ax) * smooth(-.35, .0, z - .36)
    behind = lambda y0: smooth(y0 - .85, y0 - .5, y) * smooth(y0 - .30, y0 - .42, y) * smooth(.62, .30, z) * smooth(.74, .86, ax)
    sill = smooth(.34, .16, z) * smooth(.75, .85, ax) * smooth(.3, .6, y) * smooth(2.0, 1.7, y)
    w = np.maximum.reduce([.95 * rear, arch(0, .39), .9 * arch(2.457, .38), .9 * behind(2.457), behind(0), .8 * sill])
    nse = C.fbm(x * 9 + 3 * z, y * 9 + 7 * z, 4, seed=8) + .5 * C.fbm(x * 31, (y + z) * 31, 3, seed=9)
    ex = (ax < .44) & (y < -.55) & (z < .64); plate = (ax < .34) & (y < -.8) & (z > .38)
    ok = (g.random(n) < np.clip(w ** 1.2 * (.62 + 1.0 * nse), 0, 1) * (w > .02)) & ~ex & ~plate; p, nr, w = p[ok], nr[ok], w[ok]
    m = min(len(p), 80000); p, nr, w = p[:m], nr[:m], w[:m]; size = np.clip(.0021 / np.maximum(g.random(m), .006) ** .5, .0022, .020) * (.6 + .6 * w)
    protos = [M.boulder(1.0, 700 + i, 0, .1) for i in range(6)]; V, F, D, o = [], [], [], 0; Tq = [q.triangles() for q in protos]
    for i in range(m):
        j = i % 6; u = np.cross(nr[i], [.3, .5, .8]); u /= np.linalg.norm(u); v = np.cross(nr[i], u); B = np.stack([u * g.uniform(1.0, 1.9), v * g.uniform(1.0, 1.7), nr[i] * .62])
        q = protos[j].verts * size[i] @ B + p[i] + nr[i] * size[i] * .12; V.append(q); F.append(Tq[j] + o); D.append(np.full(len(q), g.uniform(.0, .38))); o += len(q)
    ob = M.MeshData(np.concatenate(V), [np.concatenate(F)], {"dirt": np.concatenate(D)}).build(root.users_collection[0], "P992_AlpsCarSnow", snow_material("P992_AlpsPackedSnow", True)); ob.parent = root
    print("car snow", m, "clumps"); return ob


def _parents(o):
    while o.parent: o = o.parent; yield o


# ---------------------------------------------------------------- tunnel mouths set into the hillside
def portal_surround(surf, t, s, d, col, snow, name):
    """Stone wing walls that hold back the slope beside a headwall, with settled snow on every ledge. d: +1 open air at larger stations."""
    import tunnel, road_build, terrain_mesh as M, terrain_core as C
    sp = tunnel.spec(surf, t); bore = tunnel.Bore(surf, sp); one = np.array([float(s)]); l, r, *_ = [float(np.asarray(x)[0]) for x in bore.dims(one)]
    top = float(bore.outline(one)[1][0].max()); cu, W = (r - l) / 2, (l + r) / 2; X0, X1, Y1 = cu - W - 5.0, cu + W + 5.0, top + 2.0
    stone = road_build.material("Stone", tunnel.slug_of(surf.seg.location)); out = []; n = 26; q = np.linspace(0, 1, n); run = 12.0 * q
    f = surf.frame(np.clip(s + d * run, 0, surf.length - 1e-3) if not surf.seg.loop else (s + d * run) % surf.length); pos, right = np.asarray(f["pos"]), np.asarray(f["right"])
    r2 = right[:, :2] / np.linalg.norm(right[:, :2], axis=1, keepdims=True); V, F, A, SV, SF, SA = [], [], [], [], [], []

    UV = []

    def strip(rings, closed, verts, faces, attrs, dirt):
        o = sum(len(v) for v in verts); k = rings.shape[1]; verts.append(rings.reshape(-1, 3)); attrs.append(np.full(rings.shape[0] * k, dirt))
        i, j = np.meshgrid(np.arange(rings.shape[0] - 1), np.arange(k if closed else k - 1), indexing="ij"); a = (i * k + j).ravel(); b = (i * k + (j + 1) % k).ravel()
        faces.append(np.stack([a, b, b + k, a + k], 1) + o)
    for e, u0 in ((-1, X0), (1, X1)):
        u = u0 + e * (.25 + 1.4 * q); h = 1.5 + (Y1 + .2 - 1.5) * (1 - q) ** .85; th = .8
        P3 = lambda uu, zz: np.c_[pos[:, :2] + r2 * np.asarray(uu)[:, None], pos[:, 2] + zz]
        wall = np.stack([P3(u - e * th / 2, -1.6 + 0 * q), P3(u - e * th / 2, h), P3(u + e * th / 2, h), P3(u + e * th / 2, -1.6 + 0 * q)], 1)
        strip(wall, True, V, F, A, 0.); UV.append(np.stack([np.stack([run, k * np.ones(n)], 1) for k in (-1.6 + 0 * q, h, h + th, -1.6 - th + 0 * q)], 1).reshape(-1, 2))
        lump = .30 + .12 * C.fbm(run / 1.3 + 5 * e, 0 * run, 3, seed=5) ; w = th / 2 + .14
        cap = np.stack([P3(u - e * w, h - .03), P3(u - e * w * 1.05, h + lump * .55), P3(u - e * w * .5, h + lump * .95), P3(u, h + lump), P3(u + e * w * .5, h + lump * .95), P3(u + e * w * 1.05, h + lump * .5), P3(u + e * w, h - .03)], 1)
        strip(cap, False, SV, SF, SA, .06)
    uu = np.linspace(X0 - .7, X1 + .7, 60); base = bore.world(one, uu[None], np.full((1, 60), Y1 + .25))[0]; tn = np.asarray(surf.frame(float(s))["tangent"]); tn = np.r_[tn[:2] / np.hypot(*tn[:2]), 0] * d
    lump = .34 + .16 * C.fbm(uu / 1.7, 0 * uu, 3, seed=9)
    cap = np.stack([base + tn * o + np.c_[0 * uu, 0 * uu, lump * k] for o, k in ((1.02, -.05), (1.10, .45), (.75, .92), (.2, 1.0), (-.3, .9), (-.42, 0.))], 1)
    strip(cap, False, SV, SF, SA, .05)
    out.append(M.MeshData(np.concatenate(V), [np.concatenate(F)], {}, np.concatenate(UV)).build(col, name + "_wings", stone, smooth_shade=False))
    out.append(M.MeshData(np.concatenate(SV), [np.concatenate(SF)], {"dirt": np.concatenate(SA)}).build(col, name + "_snow", snow))
    return out
