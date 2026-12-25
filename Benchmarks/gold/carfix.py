"""In-scene corrections to the shared car that the gold frame needed. Nothing in Vehicle/ is edited: each item is a request to the car library
(see Shared/GOLD_RECIPE.md, "What must change").

paint(): silver metallic without per-flake normals. At 6 m one pixel covers about 3 mm of body, 100 flakes: single flakes cannot be seen,
         but their random normals turn the sun into salt-and-pepper sparkle that no sample count cleans up. Their spread is carried by roughness.
dust():  a thin, uneven road film: lower body dustier, clear coat a little duller in patches.
"""
import bpy


def _N(tree):
    def N(kind, **kw):
        n = tree.nodes.new(kind)
        for k, v in kw.items():
            if k.startswith("i_"):
                n.inputs[k[2:].replace("_", " ")].default_value = v
            else:
                setattr(n, k, v)
        return n
    return N, tree.links.new


def paint(dust_amount=0.22):
    old = bpy.data.materials.get("Paint")
    m = bpy.data.materials.new("GoldPaint"); m.use_nodes = True; t = m.node_tree
    for n in list(t.nodes):
        t.nodes.remove(n)
    N, L = _N(t)
    out = N("ShaderNodeOutputMaterial"); p = N("ShaderNodeBsdfPrincipled"); L(p.outputs[0], out.inputs["Surface"])
    lw = N("ShaderNodeLayerWeight"); lw.inputs["Blend"].default_value = 0.35
    flop = N("ShaderNodeMix", data_type="RGBA"); L(lw.outputs["Facing"], flop.inputs["Factor"])
    flop.inputs["A"].default_value = (0.66, 0.67, 0.68, 1); flop.inputs["B"].default_value = (0.40, 0.41, 0.43, 1)      # face / flop tone of a neutral silver
    geo = N("ShaderNodeNewGeometry"); xyz = N("ShaderNodeSeparateXYZ"); L(geo.outputs["Position"], xyz.inputs[0])
    # dust: strongest below 0.45 m and behind the wheels, broken up by two noise scales
    hz = N("ShaderNodeMapRange"); hz.inputs["From Min"].default_value = 0.75; hz.inputs["From Max"].default_value = 0.12; L(xyz.outputs["Z"], hz.inputs["Value"])
    n1 = N("ShaderNodeTexNoise"); n1.inputs["Scale"].default_value = 2.2; n1.inputs["Detail"].default_value = 6; n1.inputs["Roughness"].default_value = 0.65
    n2 = N("ShaderNodeTexNoise"); n2.inputs["Scale"].default_value = 60.0; n2.inputs["Detail"].default_value = 3
    L(geo.outputs["Position"], n1.inputs["Vector"]); L(geo.outputs["Position"], n2.inputs["Vector"])
    a = N("ShaderNodeMath", operation="MULTIPLY"); L(hz.outputs[0], a.inputs[0]); L(n1.outputs["Fac"], a.inputs[1])
    b = N("ShaderNodeMath", operation="MULTIPLY"); L(a.outputs[0], b.inputs[0]); b.inputs[1].default_value = 2.0 * dust_amount
    c = N("ShaderNodeMath", operation="ADD"); L(b.outputs[0], c.inputs[0]); c.inputs[1].default_value = 0.03                 # film everywhere
    d = N("ShaderNodeMath", operation="MULTIPLY"); L(c.outputs[0], d.inputs[0])
    n2r = N("ShaderNodeMapRange"); n2r.inputs["To Min"].default_value = 0.6; n2r.inputs["To Max"].default_value = 1.3; L(n2.outputs["Fac"], n2r.inputs["Value"]); L(n2r.outputs[0], d.inputs[1])
    col = N("ShaderNodeMix", data_type="RGBA"); L(d.outputs[0], col.inputs["Factor"]); L(flop.outputs["Result"], col.inputs["A"]); col.inputs["B"].default_value = (0.30, 0.27, 0.23, 1)
    L(col.outputs["Result"], p.inputs["Base Color"])
    met = N("ShaderNodeMapRange"); met.inputs["To Min"].default_value = 0.88; met.inputs["To Max"].default_value = 0.0; met.inputs["From Max"].default_value = 0.6; L(d.outputs[0], met.inputs["Value"]); L(met.outputs[0], p.inputs["Metallic"])
    p.inputs["Roughness"].default_value = 0.37; p.inputs["Specular IOR Level"].default_value = 0.4
    p.inputs["Coat Weight"].default_value = 1.0; p.inputs["Coat IOR"].default_value = 1.5
    cr = N("ShaderNodeMapRange"); cr.inputs["To Min"].default_value = 0.018; cr.inputs["To Max"].default_value = 0.30; cr.inputs["From Max"].default_value = 0.5; L(d.outputs[0], cr.inputs["Value"]); L(cr.outputs[0], p.inputs["Coat Roughness"])
    # clear coat: orange peel and panel waviness as a bump on the coat only
    pe = N("ShaderNodeTexNoise"); pe.inputs["Scale"].default_value = 210.0; pe.inputs["Detail"].default_value = 1
    wa = N("ShaderNodeTexNoise"); wa.inputs["Scale"].default_value = 6.0; wa.inputs["Detail"].default_value = 1
    L(geo.outputs["Position"], pe.inputs["Vector"]); L(geo.outputs["Position"], wa.inputs["Vector"])
    s = N("ShaderNodeMath", operation="MULTIPLY_ADD"); L(wa.outputs["Fac"], s.inputs[0]); s.inputs[1].default_value = 12.0; L(pe.outputs["Fac"], s.inputs[2])
    bump = N("ShaderNodeBump"); bump.inputs["Strength"].default_value = 1.0; bump.inputs["Distance"].default_value = 0.00006; L(s.outputs[0], bump.inputs["Height"])
    L(bump.outputs[0], p.inputs["Coat Normal"])
    for o in bpy.data.objects:
        if o.type == "MESH":
            for sl in o.material_slots:
                if sl.material == old:
                    sl.material = m
    return m


def darken(name, k):
    """Multiply a material's base colour (black plastic trim renders mid-grey in full sun: measured black plastics are 0.03 to 0.05)."""
    m = bpy.data.materials.get(name)
    if not m:
        return
    for p in [n for n in m.node_tree.nodes if n.bl_idname == "ShaderNodeBsdfPrincipled"]:
        i = p.inputs["Base Color"]
        if i.is_linked:
            src = i.links[0].from_socket
            mx = m.node_tree.nodes.new("ShaderNodeMix"); mx.data_type, mx.blend_type = "RGBA", "MULTIPLY"; mx.inputs["Factor"].default_value = 1.0
            mx.inputs["B"].default_value = (k, k, k, 1); m.node_tree.links.new(src, mx.inputs["A"]); m.node_tree.links.new(mx.outputs["Result"], i)
        else:
            i.default_value = [c * k for c in i.default_value[:3]] + [1]


def floor(car_y):
    """Closed underbody for shadows only: the model's floor has slits that let a line of sun through to the road."""
    me = bpy.data.meshes.new("GoldFloor"); z = 0.15
    me.from_pydata([(-0.8, car_y - 0.95, z), (0.8, car_y - 0.95, z), (0.8, car_y + 3.3, z), (-0.8, car_y + 3.3, z)], [], [(0, 1, 2, 3)])
    o = bpy.data.objects.new("GoldFloor", me); bpy.context.scene.collection.objects.link(o)
    o.visible_camera = o.visible_glossy = o.visible_diffuse = o.visible_transmission = False
    return o


def apply(what="paint", car_y=0.0):
    if "paint" in what:
        paint()
    if "trim" in what:
        darken("TrimBlack", 0.45); darken("UnderbodyBlack", 0.6)
    if "floor" in what:
        floor(car_y)
    if "noblade" in what:                      # test only: is the rear tyre visible without the vertical blades behind the wheel?
        for o in bpy.data.objects:
            if o.name.startswith("P992_Aero_SideBladeRear"):
                o.hide_render = True
