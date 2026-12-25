"""Step-by-step replacement of the photographed surroundings by 3D. build(sc, stage, car_y, res) adds everything up to `stage`:
 2 road surface (scanned asphalt, measured albedo)   3 lane paint   4 concrete barrier (scan)   5 kerb and verge   6 lamp posts
Every 3D layer cross-fades into the photographic layer at its far end and edges, so the join is never a line."""
import math, os, bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); CACHE = os.path.join(ROOT, "cache", "gold")

# Kerb lines of the photographed road in scene metres (x at stations of y), read from the top-down map (measure.py).
KERB_Y = [-12, 0, 12, 20, 40, 60, 100]
KERB_L = [-14.5, -14.0, -12.0, -10.4, -9.6, -8.8, -8.5]
KERB_R = [12.5, 10.4, 8.2, 6.0, 4.8, 4.0, 3.6]


# Road look, calibrated against the photographed road with compare.py (mean display value per region within 2 %).
ROAD = dict(tint=(0.80, 0.75, 0.69), contrast=1.5, dust=0.25, rubber=0.30, stain=0.25, spec=0.35)


LANES = (-5.4, -1.8, 1.8)      # lane lines for 3.6 m lanes; the car runs in the lane centred on x = 0


def N_(tree):
    def N(kind, **kw):
        n = tree.nodes.new(kind)
        for k, v in kw.items():
            setattr(n, k, v)
        return n
    return N, tree.links.new


def img(name, data=False):
    im = bpy.data.images.load(os.path.join(CACHE, name), check_existing=True)
    if data:
        im.colorspace_settings.name = "Non-Color"
    return im


def road_material(lines=False):
    m = bpy.data.materials.new("GoldRoad"); m.use_nodes = True; t = m.node_tree
    for n in list(t.nodes):
        t.nodes.remove(n)
    N, L = N_(t)
    out = N("ShaderNodeOutputMaterial"); p = N("ShaderNodeBsdfPrincipled")
    geo = N("ShaderNodeNewGeometry")

    def mapped(scale, rot=0.0, off=(0, 0, 0)):
        mp = N("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (scale, scale, scale); mp.inputs["Rotation"].default_value = (0, 0, rot); mp.inputs["Location"].default_value = off
        L(geo.outputs["Position"], mp.inputs["Vector"]); return mp.outputs["Vector"]

    def tex(file, vec, data=False):
        n = N("ShaderNodeTexImage", image=img(file, data)); L(vec, n.inputs["Vector"]); return n.outputs["Color"]

    # Two copies of the 2.1 m scan at different angles, swapped by a 7 m noise: no visible repeat down the road.
    va, vb = mapped(1 / 2.1, 0.13), mapped(1 / 2.1, 2.3, (0.37, 0.71, 0))
    sw = N("ShaderNodeTexNoise"); sw.inputs["Scale"].default_value = 0.14; sw.inputs["Detail"].default_value = 2; L(geo.outputs["Position"], sw.inputs["Vector"])
    swr = N("ShaderNodeMapRange"); swr.inputs["From Min"].default_value = 0.42; swr.inputs["From Max"].default_value = 0.58; L(sw.outputs["Fac"], swr.inputs["Value"])

    def both(suffix, data):
        mx = N("ShaderNodeMix", data_type="RGBA"); L(swr.outputs[0], mx.inputs["Factor"])
        L(tex(f"textures/clean_asphalt_4k_{suffix}.jpg", va, data), mx.inputs["A"]); L(tex(f"textures/clean_asphalt_4k_{suffix}.jpg", vb, data), mx.inputs["B"])
        return mx.outputs["Result"]

    d, r, h, nrm = both("d", False), both("r", True), both("h", True), both("n", True)
    # Macro variation: a 30 m aerial scan (luminance only, +-10 %) and long streaks along the driving direction (paver passes, tyre lanes).
    aer = N("ShaderNodeRGBToBW"); L(tex("textures/aerial_asphalt_01_4k_d.jpg", mapped(1 / 30.0, 0.5)), aer.inputs[0])
    aerr = N("ShaderNodeMapRange"); aerr.inputs["From Min"].default_value = 0.05; aerr.inputs["From Max"].default_value = 0.30; aerr.inputs["To Min"].default_value = 0.90; aerr.inputs["To Max"].default_value = 1.10
    L(aer.outputs[0], aerr.inputs["Value"])
    st = N("ShaderNodeMapping"); st.inputs["Scale"].default_value = (1.1, 0.02, 1.0); L(geo.outputs["Position"], st.inputs["Vector"])
    stn = N("ShaderNodeTexNoise"); stn.inputs["Scale"].default_value = 1.0; stn.inputs["Detail"].default_value = 5; stn.inputs["Roughness"].default_value = 0.6; L(st.outputs[0], stn.inputs["Vector"])
    str_ = N("ShaderNodeMapRange"); str_.inputs["From Min"].default_value = 0.3; str_.inputs["From Max"].default_value = 0.7; str_.inputs["To Min"].default_value = 0.88; str_.inputs["To Max"].default_value = 1.12
    L(stn.outputs["Fac"], str_.inputs["Value"])
    mac = N("ShaderNodeMath", operation="MULTIPLY"); L(aerr.outputs[0], mac.inputs[0]); L(str_.outputs[0], mac.inputs[1])
    # Micro contrast: the scan is flatter than the photographed surface at this sun angle; stretch it about its mean (0.064).
    c0 = N("ShaderNodeVectorMath", operation="SUBTRACT"); L(d, c0.inputs[0]); c0.inputs[1].default_value = (0.0628, 0.0643, 0.0648)
    c1 = N("ShaderNodeVectorMath", operation="SCALE"); L(c0.outputs[0], c1.inputs[0]); c1.inputs["Scale"].default_value = ROAD["contrast"]
    c2 = N("ShaderNodeVectorMath", operation="ADD"); L(c1.outputs[0], c2.inputs[0]); c2.inputs[1].default_value = (0.0628, 0.0643, 0.0648)
    c3 = N("ShaderNodeVectorMath", operation="MAXIMUM"); L(c2.outputs[0], c3.inputs[0]); c3.inputs[1].default_value = (0.008, 0.008, 0.008)
    col = N("ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY"); col.inputs["Factor"].default_value = 1.0; L(c3.outputs[0], col.inputs["A"]); L(mac.outputs[0], col.inputs["B"])
    tint = N("ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY"); tint.inputs["Factor"].default_value = 1.0; L(col.outputs["Result"], tint.inputs["A"]); tint.inputs["B"].default_value = ROAD["tint"] + (1,)
    cur = tint.outputs["Result"]

    def over(mask, colour, amount):
        nonlocal cur
        f = N("ShaderNodeMath", operation="MULTIPLY"); L(mask, f.inputs[0]); f.inputs[1].default_value = amount
        mx = N("ShaderNodeMix", data_type="RGBA"); L(f.outputs[0], mx.inputs["Factor"]); L(cur, mx.inputs["A"]); mx.inputs["B"].default_value = colour + (1,)
        cur = mx.outputs["Result"]; return f.outputs[0]

    def noise(scale, detail=3, rough=0.55, lo=0.45, hi=0.65, stretch=None, seed=0.0):
        mp = N("ShaderNodeMapping"); mp.inputs["Scale"].default_value = stretch or (1, 1, 1); mp.inputs["Location"].default_value = (seed, seed * 1.7, seed * 0.3)
        L(geo.outputs["Position"], mp.inputs["Vector"])
        n = N("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = scale; n.inputs["Detail"].default_value = detail; n.inputs["Roughness"].default_value = rough; L(mp.outputs[0], n.inputs["Vector"])
        r_ = N("ShaderNodeMapRange"); r_.inputs["From Min"].default_value = lo; r_.inputs["From Max"].default_value = hi; L(n.outputs["Fac"], r_.inputs["Value"]); return r_.outputs[0]

    def times(a_, b_):
        f = N("ShaderNodeMath", operation="MULTIPLY"); L(a_, f.inputs[0]); L(b_, f.inputs[1]); return f.outputs[0]

    # 1 Dust: pale warm drifts, long in the driving direction, in ragged patches.
    dust = over(times(noise(1.0, 5, 0.6, 0.48, 0.72, (0.55, 0.035, 1), 3.0), noise(0.5, 4, 0.7, 0.3, 0.7, None, 9.0)), (0.150, 0.132, 0.105), ROAD["dust"])
    # 2 Tyre rubber: dark bands that wander slowly sideways, broken along their length.
    wob = N("ShaderNodeTexNoise"); wob.inputs["Scale"].default_value = 0.06; L(geo.outputs["Position"], wob.inputs["Vector"])
    xyz = N("ShaderNodeSeparateXYZ"); L(geo.outputs["Position"], xyz.inputs[0])
    wx = N("ShaderNodeMath", operation="MULTIPLY_ADD"); L(wob.outputs["Fac"], wx.inputs[0]); wx.inputs[1].default_value = 5.0; L(xyz.outputs["X"], wx.inputs[2])
    band = N("ShaderNodeTexWave", wave_type="BANDS", bands_direction="X", wave_profile="SIN"); band.inputs["Scale"].default_value = 0.52; band.inputs["Distortion"].default_value = 0.0
    cx = N("ShaderNodeCombineXYZ"); L(wx.outputs[0], cx.inputs["X"]); L(band.inputs["Vector"], cx.outputs[0]) if False else L(cx.outputs[0], band.inputs["Vector"])
    bm = N("ShaderNodeMapRange"); bm.inputs["From Min"].default_value = 0.90; bm.inputs["From Max"].default_value = 0.99; L(band.outputs["Fac"], bm.inputs["Value"])
    fine = noise(1.0, 2, 0.5, 0.35, 0.6, (14.0, 0.25, 1), 5.0)      # tread ribs along the track
    rub = over(times(times(bm.outputs[0], noise(0.09, 3, 0.6, 0.42, 0.62, None, 21.0)), fine), (0.022, 0.022, 0.024), ROAD["rubber"])
    # 3 Loose chips and grit: sparse pale specks 5 to 15 mm, sparser dark ones.
    def specks(scale, thr, colour, amount, seed):
        mp = N("ShaderNodeMapping"); mp.inputs["Location"].default_value = (seed, seed, 0); L(geo.outputs["Position"], mp.inputs["Vector"])
        vo = N("ShaderNodeTexVoronoi", feature="F1"); vo.inputs["Scale"].default_value = scale; L(mp.outputs[0], vo.inputs["Vector"])
        pick = N("ShaderNodeSeparateColor"); L(vo.outputs["Color"], pick.inputs[0])
        on = N("ShaderNodeMath", operation="GREATER_THAN"); on.inputs[1].default_value = thr; L(pick.outputs[0], on.inputs[0])
        size = N("ShaderNodeMapRange"); size.inputs["To Min"].default_value = 0.08; size.inputs["To Max"].default_value = 0.26; L(pick.outputs[1], size.inputs["Value"])
        near = N("ShaderNodeMath", operation="LESS_THAN"); L(vo.outputs["Distance"], near.inputs[0]); L(size.outputs[0], near.inputs[1])
        return over(times(on.outputs[0], near.outputs[0]), colour, amount)
    specks(70.0, 0.90, (0.15, 0.14, 0.12), 0.8, 1.3); specks(150.0, 0.85, (0.12, 0.115, 0.10), 0.7, 4.1); specks(45.0, 0.95, (0.02, 0.02, 0.02), 0.6, 7.7)
    # 4 Stains: oil and water marks, soft dark blotches.
    over(noise(0.9, 4, 0.75, 0.66, 0.80, None, 31.0), (0.030, 0.029, 0.028), ROAD["stain"])
    # 5 Paver joints: each 3.9 m mat has its own tone and a thin dark seam.
    jx = N("ShaderNodeMath", operation="MULTIPLY_ADD"); L(xyz.outputs["X"], jx.inputs[0]); jx.inputs[1].default_value = 1 / 3.9; jx.inputs[2].default_value = 0.37
    fl = N("ShaderNodeMath", operation="FLOOR"); L(jx.outputs[0], fl.inputs[0]); fr = N("ShaderNodeMath", operation="FRACT"); L(jx.outputs[0], fr.inputs[0])
    wn = N("ShaderNodeTexWhiteNoise", noise_dimensions="1D"); L(fl.outputs[0], wn.inputs["W"])
    mt = N("ShaderNodeMapRange"); mt.inputs["To Min"].default_value = 0.96; mt.inputs["To Max"].default_value = 1.04; L(wn.outputs["Value"], mt.inputs["Value"])
    mat_ = N("ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY"); mat_.inputs["Factor"].default_value = 1.0; L(cur, mat_.inputs["A"]); L(mt.outputs[0], mat_.inputs["B"]); cur = mat_.outputs["Result"]
    seam = N("ShaderNodeMath", operation="LESS_THAN"); L(fr.outputs[0], seam.inputs[0]); seam.inputs[1].default_value = 0.002
    over(times(seam.outputs[0], noise(3.0, 2, 0.5, 0.3, 0.6, (0.3, 1, 1), 2.0)), (0.03, 0.03, 0.03), 0.4)
    paint = None
    if lines:
        # Dashed lane lines 0.15 m wide, 3 m long every 12 m, ragged edge, worn off the high points of the aggregate, dirty.
        rag = N("ShaderNodeTexNoise"); rag.inputs["Scale"].default_value = 35.0; rag.inputs["Detail"].default_value = 2; L(geo.outputs["Position"], rag.inputs["Vector"])
        xr_ = N("ShaderNodeMath", operation="MULTIPLY_ADD"); L(rag.outputs["Fac"], xr_.inputs[0]); xr_.inputs[1].default_value = 0.012; L(xyz.outputs["X"], xr_.inputs[2])
        acc = None
        for xi in LANES:
            dd = N("ShaderNodeMath", operation="SUBTRACT"); L(xr_.outputs[0], dd.inputs[0]); dd.inputs[1].default_value = xi + 0.006
            ab = N("ShaderNodeMath", operation="ABSOLUTE"); L(dd.outputs[0], ab.inputs[0])
            lt = N("ShaderNodeMath", operation="LESS_THAN"); L(ab.outputs[0], lt.inputs[0]); lt.inputs[1].default_value = 0.075
            if acc is None:
                acc = lt.outputs[0]
            else:
                mx_ = N("ShaderNodeMath", operation="MAXIMUM"); L(acc, mx_.inputs[0]); L(lt.outputs[0], mx_.inputs[1]); acc = mx_.outputs[0]
        yy = N("ShaderNodeMath", operation="MULTIPLY_ADD"); L(xyz.outputs["Y"], yy.inputs[0]); yy.inputs[1].default_value = 1 / 12.0; yy.inputs[2].default_value = 0.31
        fy_ = N("ShaderNodeMath", operation="FRACT"); L(yy.outputs[0], fy_.inputs[0])
        dash = N("ShaderNodeMath", operation="LESS_THAN"); L(fy_.outputs[0], dash.inputs[0]); dash.inputs[1].default_value = 0.25
        hb = N("ShaderNodeRGBToBW"); L(h, hb.inputs[0])
        thr = noise(0.7, 3, 0.6, 0.25, 0.75, None, 13.0)
        thr2 = N("ShaderNodeMapRange"); thr2.inputs["To Min"].default_value = 0.42; thr2.inputs["To Max"].default_value = 0.72; L(thr, thr2.inputs["Value"])
        keep = N("ShaderNodeMath", operation="LESS_THAN"); L(hb.outputs[0], keep.inputs[0]); L(thr2.outputs[0], keep.inputs[1])
        paint = times(times(acc, dash.outputs[0]), keep.outputs[0])
        dirt = noise(4.0, 4, 0.7, 0.2, 0.9, None, 17.0)
        pc = N("ShaderNodeMix", data_type="RGBA"); L(dirt, pc.inputs["Factor"]); pc.inputs["A"].default_value = (0.24, 0.23, 0.21, 1); pc.inputs["B"].default_value = (0.44, 0.44, 0.41, 1)
        mx = N("ShaderNodeMix", data_type="RGBA"); L(paint, mx.inputs["Factor"]); L(cur, mx.inputs["A"]); L(pc.outputs["Result"], mx.inputs["B"]); cur = mx.outputs["Result"]
    L(cur, p.inputs["Base Color"])
    # Roughness: the scan's map; streaks polished by tyres are a little smoother.
    rr = N("ShaderNodeMath", operation="MULTIPLY"); L(r, rr.inputs[0]); L(str_.outputs[0], rr.inputs[1])
    r2 = N("ShaderNodeMath", operation="MULTIPLY_ADD"); L(dust, r2.inputs[0]); r2.inputs[1].default_value = 0.35; L(rr.outputs[0], r2.inputs[2])
    r3 = N("ShaderNodeMath", operation="MULTIPLY_ADD"); L(rub, r3.inputs[0]); r3.inputs[1].default_value = -0.25; L(r2.outputs[0], r3.inputs[2]); L(r3.outputs[0], p.inputs["Roughness"])
    p.inputs["Specular IOR Level"].default_value = ROAD["spec"]
    nm = N("ShaderNodeNormalMap"); nm.inputs["Strength"].default_value = 1.0; L(nrm, nm.inputs["Color"])
    bp = N("ShaderNodeBump"); bp.inputs["Strength"].default_value = 1.0; bp.inputs["Distance"].default_value = 0.008; L(h, bp.inputs["Height"]); L(nm.outputs[0], bp.inputs["Normal"])
    L(bp.outputs[0], p.inputs["Normal"])
    # cross-fade into the photograph
    at = N("ShaderNodeAttribute", attribute_name="fade"); tr = N("ShaderNodeBsdfTransparent"); mix = N("ShaderNodeMixShader")
    L(at.outputs["Fac"], mix.inputs["Fac"]); L(tr.outputs[0], mix.inputs[1]); L(p.outputs[0], mix.inputs[2]); L(mix.outputs[0], out.inputs["Surface"])
    return m


def road(sc, lines=False, y0=-12.0, y1=95.0, far0=60.0, inset=0.9, edge=1.2, z=0.004):
    ys = np.arange(y0, y1 + 0.01, 1.0); xl = np.interp(ys, KERB_Y, KERB_L) + inset; xr = np.interp(ys, KERB_Y, KERB_R) - inset
    cols = 14; vs, fade, faces = [], [], []
    for j, y in enumerate(ys):
        fy = min(1.0, (y1 - y) / (y1 - far0)) * min(1.0, (y - y0) / 3.0)
        for i in range(cols + 1):
            u = i / cols
            # two edge columns carry the side fade
            x = xl[j] + (0 if i == 0 else edge if i == 1 else None or 0) if i < 2 else (xr[j] - (0 if i == cols else edge) if i >= cols - 1 else xl[j] + edge + (xr[j] - xl[j] - 2 * edge) * (i - 1) / (cols - 2))
            vs.append((x, y, z)); fade.append(0.0 if i in (0, cols) else max(0.0, fy))
    for j in range(len(ys) - 1):
        for i in range(cols):
            a = j * (cols + 1) + i; faces.append((a, a + 1, a + cols + 2, a + cols + 1))
    me = bpy.data.meshes.new("GoldRoad"); me.from_pydata(vs, [], faces)
    at = me.attributes.new("fade", "FLOAT", "POINT"); at.data.foreach_set("value", [f * f * (3 - 2 * f) for f in fade])
    me.materials.append(road_material(lines))
    o = bpy.data.objects.new("GoldRoad", me); sc.collection.objects.link(o)
    return o


def gltf(name):
    """Import a Poly Haven model; returns its mesh objects joined into one, origin at the ground centre."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(CACHE, "models", name, name + ".gltf"))
    new = [o for o in bpy.data.objects if o not in before]; meshes = [o for o in new if o.type == "MESH"]
    extra = [o.name for o in new if o.type != "MESH"]
    bpy.ops.object.select_all(action="DESELECT")
    for o in meshes:
        o.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    if len(meshes) > 1:
        bpy.ops.object.join()
    o = bpy.context.view_layer.objects.active
    bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM"); bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    for nm in extra:
        if nm in bpy.data.objects:
            bpy.data.objects.remove(bpy.data.objects[nm])
    from mathutils import Vector
    bb = [Vector(c) for c in o.bound_box]; lo = [min(b[i] for b in bb) for i in range(3)]; hi = [max(b[i] for b in bb) for i in range(3)]
    print("GOLD model", name, "size", [round(hi[i] - lo[i], 3) for i in range(3)], "lo", [round(v, 3) for v in lo], "faces", len(o.data.polygons))
    return o, lo, hi


def barrier_row(sc, x=-9.2, y0=-6.0, y1=92.0, seed=4):
    """Scanned concrete barrier repeated as a median. Each copy is turned end for end or not, nudged and yawed a little: no two joints look alike."""
    import random
    rnd = random.Random(seed); src, lo, hi = gltf("concrete_road_barrier")
    sx, sy = hi[0] - lo[0], hi[1] - lo[1]; along_x = sx > sy; length = max(sx, sy)
    col = bpy.data.collections.new("GoldBarrier"); sc.collection.children.link(col)
    y = y0
    while y < y1:
        o = src.copy(); col.objects.link(o)
        yaw = (math.pi / 2 if along_x else 0.0) + (math.pi if rnd.random() < 0.5 else 0.0) + rnd.uniform(-0.012, 0.012)
        o.rotation_euler = (0, 0, yaw); o.location = (x + rnd.uniform(-0.03, 0.03) + (y - 20) * 0.011, y + length / 2, -lo[2])
        y += length + rnd.uniform(0.02, 0.06)
    for m in src.data.materials:                      # each copy a little lighter or darker, warmer or cooler
        t = m.node_tree; p = next(n for n in t.nodes if n.bl_idname == "ShaderNodeBsdfPrincipled"); i = p.inputs["Base Color"]
        if i.is_linked:
            srcs = i.links[0].from_socket; oi = t.nodes.new("ShaderNodeObjectInfo"); hsv = t.nodes.new("ShaderNodeHueSaturation")
            r1 = t.nodes.new("ShaderNodeMapRange"); r1.inputs["To Min"].default_value = 0.72; r1.inputs["To Max"].default_value = 1.12
            t.links.new(oi.outputs["Random"], r1.inputs["Value"]); t.links.new(r1.outputs[0], hsv.inputs["Value"]); t.links.new(srcs, hsv.inputs["Color"]); t.links.new(hsv.outputs[0], i)
    for c in list(src.users_collection):
        c.objects.unlink(src)
    return col


def galvanised():
    m = bpy.data.materials.new("GoldGalv"); m.use_nodes = True; t = m.node_tree; N, L = N_(t)
    p = t.nodes["Principled BSDF"]; geo = N("ShaderNodeNewGeometry")
    mp = N("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (9.0, 9.0, 0.5); L(geo.outputs["Position"], mp.inputs["Vector"])
    n = N("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = 1.0; n.inputs["Detail"].default_value = 5; n.inputs["Roughness"].default_value = 0.65; L(mp.outputs[0], n.inputs["Vector"])
    sp = N("ShaderNodeTexVoronoi"); sp.inputs["Scale"].default_value = 30.0; L(geo.outputs["Position"], sp.inputs["Vector"])        # zinc spangle
    c = N("ShaderNodeMix", data_type="RGBA"); L(n.outputs["Fac"], c.inputs["Factor"]); c.inputs["A"].default_value = (0.20, 0.20, 0.20, 1); c.inputs["B"].default_value = (0.46, 0.47, 0.48, 1)
    L(c.outputs["Result"], p.inputs["Base Color"])
    r = N("ShaderNodeMapRange"); r.inputs["To Min"].default_value = 0.38; r.inputs["To Max"].default_value = 0.7; L(sp.outputs["Distance"], r.inputs["Value"]); L(r.outputs[0], p.inputs["Roughness"])
    me = N("ShaderNodeMapRange"); me.inputs["To Min"].default_value = 0.35; me.inputs["To Max"].default_value = 0.9; L(n.outputs["Fac"], me.inputs["Value"]); L(me.outputs[0], p.inputs["Metallic"])
    return m


def lamp_posts(sc, x=-10.3, ys=(14.0, 49.0, 84.0), height=10.0):
    """Tapered steel column with a bevelled base plate, a curved arm and a flat LED head: real dimensions, bevelled edges, dull zinc."""
    import bmesh
    from mathutils import Vector, Matrix
    bm = bmesh.new()

    def tube(pts, radii, seg=20):
        rings = []
        for i, (pt, r) in enumerate(zip(pts, radii)):
            d = (Vector(pts[min(i + 1, len(pts) - 1)]) - Vector(pts[max(i - 1, 0)])).normalized()
            a = d.orthogonal().normalized(); b = d.cross(a)
            rings.append([bm.verts.new(Vector(pt) + r * (math.cos(2 * math.pi * k / seg) * a + math.sin(2 * math.pi * k / seg) * b)) for k in range(seg)])
        for r0, r1 in zip(rings, rings[1:]):
            for k in range(seg):
                bm.faces.new((r0[k], r0[(k + 1) % seg], r1[(k + 1) % seg], r1[k]))
        bm.faces.new(rings[-1])
    tube([(0, 0, z) for z in (0.0, 0.02, 0.6, 0.62, height)], [0.16, 0.16, 0.155, 0.11, 0.045])                 # base sleeve and tapered shaft
    arm = [(1.6 * (1 - math.cos(a)), 0, height + 0.9 * math.sin(a)) for a in [i * math.pi / 2 / 8 for i in range(9)]]
    tube(arm + [(2.3, 0, height + 0.93)], [0.045] * 9 + [0.035], 12)
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation((2.65, 0, height + 0.93)) @ Matrix.Diagonal((0.75, 0.28, 0.07, 1)))   # LED head
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation((0, 0, 0.012)) @ Matrix.Diagonal((0.42, 0.42, 0.024, 1)))             # base plate
    for bx in (-0.16, 0.16):
        for by in (-0.16, 0.16):
            bmesh.ops.create_cone(bm, cap_ends=True, segments=6, radius1=0.018, radius2=0.018, depth=0.05, matrix=Matrix.Translation((bx, by, 0.045)))
    me = bpy.data.meshes.new("GoldLamp"); bm.to_mesh(me); bm.free()
    for f in me.polygons:
        f.use_smooth = True
    me.materials.append(galvanised())
    for i, y in enumerate(ys):
        o = bpy.data.objects.new("GoldLamp", me); sc.collection.objects.link(o); o.location = (x + (y - 20) * 0.011, y, 0); o.rotation_euler = (0, 0.004 * (i - 1), 0.03 * i)
        mod = o.modifiers.new("b", "BEVEL"); mod.width, mod.segments, mod.limit_method, mod.angle_limit = 0.004, 2, "ANGLE", 0.6
        o.modifiers.new("n", "WEIGHTED_NORMAL")


def manhole(sc, x=3.1, y=13.5):
    o, lo, hi = gltf("water_manhole_cover"); o.location = (x - (lo[0] + hi[0]) / 2, y - (lo[1] + hi[1]) / 2, 0.004 - lo[2] - (hi[2] - lo[2]) * 0.8)
    return o


def buildings(sc):
    """Test only: library buildings set among the photographed ones at 110 and 190 m."""
    import sys
    sys.path.insert(0, os.path.join(ROOT, "World"))
    import buildings as B
    kit = B.Kit("gold", seed=7)
    kit.add("condo", at=(-34, 112, 0), yaw=B.face(-34, 112, 0, 60), height=58)
    kit.add("glass_tower", at=(30, 190, 0), yaw=B.face(30, 190, 0, 60), height=110, form="setback")
    col = bpy.data.collections.new("GoldBuildings"); sc.collection.children.link(col)
    kit.build(col); B.set_env(hour=13.0, wet=0.0, snow=0.0, grime=0.5, pixel=36 / 35 / 2560)


def build(sc, stage, car_y, res):
    if stage >= 2:
        road(sc, lines=stage >= 3)
    if stage >= 4:
        barrier_row(sc)
    if stage >= 5:
        lamp_posts(sc); manhole(sc)
    if stage == 6:
        buildings(sc)
