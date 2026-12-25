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


def road(sc, y0=-12.0, y1=95.0, far0=60.0, inset=0.9, edge=1.2, z=0.004):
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
    me.materials.append(road_material())
    o = bpy.data.objects.new("GoldRoad", me); sc.collection.objects.link(o)
    return o


def build(sc, stage, car_y, res):
    if stage >= 2:
        road(sc)
