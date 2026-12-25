"""Lamp materials and channel control for lights.py. Uses ctx.mat for shared surfaces, own nodes for emitters."""
import bpy

SH = "ShaderNode"
# channel -> materials driven by it, with emission radiance at level 1 (scene-linear)
EMIT = {
    "P992_Lamp_DRL": ("running", 16.0), "P992_Lamp_DRLFace": ("running", .10),
    "P992_Lamp_Curtain": ("running", 1.0),
    "P992_Lamp_LineGlow": ("running", .03), "P992_Lamp_FrontBar": ("running", .30), "P992_Lamp_Line": ("running", .95), "P992_Lamp_LineOut": ("running", 2.2), "P992_Lamp_Fog": ("fog", 0.0),
    "P992_Lamp_LineBrake": ("brake", 3.0), "P992_Lamp_Brake": ("brake", 2.3), "P992_Lamp_HighStop": ("high_stop", 4.5),
    "P992_Lamp_IndL": ("indicator_l", 2.8), "P992_Lamp_IndR": ("indicator_r", 2.8), "P992_Lamp_BladeL": ("indicator_l", .8),
    "P992_Lamp_BladeR": ("indicator_r", .8), "P992_Lamp_Plate": ("plate", 5.0), "P992_Lamp_LowBeam": ("head", 40.0),
}
BEAM_W = 50000.0                # peak intensity of the pattern below = this / (4 pi); lights a dark road at the exposure of the sky library's nights
CUT = -.57                      # degrees: the dipped beam's horizontal cut-off
RED, AMBER, WHITE = (1.0, .006, .022), (1.0, .215, .002), (.88, .945, 1.0)


def _new(name):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    if m.node_tree is None:
        m.use_nodes = True
    m.node_tree.nodes.clear()
    return m, m.node_tree


def _principled(t, color, rough, **kw):
    p = t.nodes.new(SH + "BsdfPrincipled")
    p.inputs["Base Color"].default_value = (*color, 1)
    p.inputs["Roughness"].default_value = rough
    for k, v in kw.items():
        p.inputs[k.replace("_", " ")].default_value = v
    return p


def surface(name, color, rough, view=None, **kw):
    m, t = _new(name)
    o = t.nodes.new(SH + "OutputMaterial")
    t.links.new(_principled(t, color, rough, **kw).outputs[0], o.inputs[0])
    m.diffuse_color = (*(view or color), 1)
    m.roughness = rough
    return m


def emitter(name, body, glow, rough=.22, ribs=0.0, trans=0.0, floor=.35, depth=.05):
    """Moulded optic with an emission lobe that dims at grazing angles; ribs = flutes per metre along object X."""
    m, t = _new(name)
    N, L = t.nodes, t.links
    p = _principled(t, body, rough, Coat_Weight=.6, Coat_Roughness=.05, IOR=1.49, Transmission_Weight=trans)
    lw = N.new(SH + "LayerWeight")
    lw.inputs[0].default_value = .5
    r = N.new(SH + "MapRange")
    r.inputs[1].default_value, r.inputs[2].default_value = 0.0, 1.0
    r.inputs[3].default_value, r.inputs[4].default_value = 1.0, floor
    L.new(lw.outputs["Facing"], r.inputs[0])
    mul = N.new(SH + "Math")
    mul.operation = "MULTIPLY"
    lev = N.new(SH + "Value")
    lev.name = lev.label = "Level"
    lev.outputs[0].default_value = 0.0
    L.new(r.outputs[0], mul.inputs[0])
    L.new(lev.outputs[0], mul.inputs[1])
    s = mul.outputs[0]
    if ribs:
        tc, sep = N.new(SH + "TexCoord"), N.new(SH + "SeparateXYZ")
        L.new(tc.outputs["Object"], sep.inputs[0])
        a = N.new(SH + "Math")
        a.operation = "MULTIPLY"
        a.inputs[1].default_value = ribs * 6.28318
        L.new(sep.outputs[0], a.inputs[0])
        c = N.new(SH + "Math")
        c.operation = "SINE"
        L.new(a.outputs[0], c.inputs[0])
        k = N.new(SH + "Math")
        k.operation = "MULTIPLY_ADD"
        k.inputs[1].default_value, k.inputs[2].default_value = depth, 1 - depth
        L.new(c.outputs[0], k.inputs[0])
        q = N.new(SH + "Math")
        q.operation = "MULTIPLY"
        L.new(s, q.inputs[0])
        L.new(k.outputs[0], q.inputs[1])
        s = q.outputs[0]
        b = N.new(SH + "Bump")
        b.inputs["Strength"].default_value, b.inputs["Distance"].default_value = .15, .0002
        L.new(c.outputs[0], b.inputs["Height"])
        L.new(b.outputs[0], p.inputs["Normal"])
    e = N.new(SH + "Emission")
    e.inputs[0].default_value = (*glow, 1)
    L.new(s, e.inputs[1])
    add, o = N.new(SH + "AddShader"), N.new(SH + "OutputMaterial")
    L.new(p.outputs[0], add.inputs[0])
    L.new(e.outputs[0], add.inputs[1])
    L.new(add.outputs[0], o.inputs[0])
    m.diffuse_color = (*glow, 1)
    return m


def tinted_glass(name, tint, ior=1.49, rough=.0):
    """Clear moulded cover: straight-through transmission plus Fresnel reflection, so lamps behind stay lit and clean."""
    m, t = _new(name)
    N, L = t.nodes, t.links
    tr, gl, fr = N.new(SH + "BsdfTransparent"), N.new(SH + "BsdfAnisotropic"), N.new(SH + "Fresnel")
    tr.inputs[0].default_value = (*tint, 1)
    gl.inputs[0].default_value = (1, 1, 1, 1)
    gl.inputs["Roughness"].default_value = .012 + rough
    fr.inputs[0].default_value = ior
    mx, o, geo, sw = N.new(SH + "MixShader"), N.new(SH + "OutputMaterial"), N.new(SH + "NewGeometry"), N.new(SH + "Math")
    # reflect on the outer face only; the back face would otherwise see total internal reflection
    sw.operation = "MULTIPLY"
    inv = N.new(SH + "Math")
    inv.operation = "SUBTRACT"
    inv.inputs[0].default_value = 1.0
    L.new(geo.outputs["Backfacing"], inv.inputs[1])
    L.new(fr.outputs[0], sw.inputs[0])
    L.new(inv.outputs[0], sw.inputs[1])
    L.new(sw.outputs[0], mx.inputs[0])
    L.new(tr.outputs[0], mx.inputs[1])
    L.new(gl.outputs[0], mx.inputs[2])
    L.new(mx.outputs[0], o.inputs[0])
    m.diffuse_color = (*tint, 1)
    return m


def build_materials(ctx):
    M = {}
    lens = ctx.mat("GlassLamp")
    if "GlassLamp" in ctx.missing:
        lens = tinted_glass("P992_Lamp_ClearCover", (.96, .97, .975))
    shared = lambda n, own: own() if (ctx.mat(n), n in ctx.missing)[1] else ctx.mat(n)
    M["lens"] = lens
    M["lens_smoke"] = tinted_glass("P992_Lamp_SmokeCover", (.30, .305, .315), ior=1.20)
    M["lens_tail"] = tinted_glass("P992_Lamp_TailCover", (.88, .875, .872), ior=1.20)   # low-glare smoked cover
    M["red_lens"] = tinted_glass("P992_Lamp_RedCover", (.86, .032, .026))
    M["optic"] = surface("P992_Lamp_Optic", (.985, .99, 1.0), .012, Transmission_Weight=1.0, IOR=1.50, Thin_Film_Thickness=290.0, Thin_Film_IOR=1.45)
    M["gloss"] = surface("P992_Lamp_GlossBlack", (.0045, .0047, .0052), .10, Specular_IOR_Level=.22)
    M["bowl"] = surface("P992_Lamp_Bowl", (.020, .021, .0235), .24, Coat_Weight=.6, Coat_Roughness=.06)
    M["collar"] = surface("P992_Lamp_Collar", (.17, .168, .165), .20, Metallic=1.0)
    M["optic_clear"] = surface("P992_Lamp_OpticClear", (.985, .99, 1.0), .010, Transmission_Weight=1.0, IOR=1.49)
    M["matte"] = shared("PlasticBlack", lambda: surface("P992_Lamp_Matte", (.010, .010, .011), .55))
    M["rubber"] = shared("Rubber", lambda: surface("P992_Lamp_Rubber", (.012, .012, .012), .7))
    M["trim"] = surface("P992_Lamp_Trim", (.70, .71, .73), .18, Metallic=1.0)
    M["reflector"] = surface("P992_Lamp_Aluminised", (.80, .81, .83), .09, Metallic=1.0)
    M["reflector_dark"] = surface("P992_Lamp_SmokeChrome", (.36, .365, .375), .16, Metallic=1.0)
    M["glow"] = emitter("P992_Lamp_LineGlow", (.010, .0010, .0011), RED, .22, floor=.6)
    M["prism"] = surface("P992_Lamp_Prism", (.95, .90, .90), .06, Metallic=1.0)
    M["script"] = surface("P992_Lamp_Script", (.050, .0505, .052), .36, Metallic=.15, Coat_Weight=.30, Coat_Roughness=.16)
    M["print"] = surface("P992_Lamp_Print", (.55, .56, .58), .5)
    clear = (.30, .31, .32)
    M["drl"] = emitter("P992_Lamp_DRL", (.70, .72, .74), WHITE, floor=.25)
    M["drl_face"] = emitter("P992_Lamp_DRLFace", (.74, .76, .78), WHITE, .24)
    M["curtain"] = emitter("P992_Lamp_Curtain", (.40, .42, .45), (.80, .91, 1.0))
    M["front_bar"] = emitter("P992_Lamp_FrontBar", clear, WHITE, trans=.5)
    M["line"] = emitter("P992_Lamp_Line", (.16, .004, .004), RED, .20, ribs=900.0, floor=.45)
    M["line_out"] = emitter("P992_Lamp_LineOut", (.16, .004, .004), RED, .20, ribs=900.0, floor=.45)   # behind the smoked cover
    M["line_dark"] = surface("P992_Lamp_LineSide", (.030, .0012, .0012), .25)
    M["brake_line"] = emitter("P992_Lamp_LineBrake", (.10, .10, .105), RED, .16, ribs=400.0, trans=.5)
    M["brake"] = emitter("P992_Lamp_Brake", (.52, .525, .535), RED, .14, trans=.35, floor=.12)
    M["fog"] = emitter("P992_Lamp_Fog", (.25, .01, .01), RED)
    M["high_stop"] = emitter("P992_Lamp_HighStop", (.45, .46, .48), RED, .12, trans=.5)
    for c in "lr":
        M["ind_" + c] = emitter("P992_Lamp_Ind" + c.upper(), (.45, .455, .465), AMBER, .15, trans=.45)
        M["blade_" + c] = emitter("P992_Lamp_Blade" + c.upper(), (.38, .376, .375), AMBER, .10, trans=.55)
    M["plate"] = emitter("P992_Lamp_Plate", (.6, .6, .58), (1.0, .95, .88))
    M["low_beam"] = emitter("P992_Lamp_LowBeam", (.30, .29, .25), WHITE)
    no_spill(M["low_beam"])
    return M


def no_spill(m):
    """The tiny LED chips stay visible, direct and in reflections, but light nothing: the beam lamps do that. Stray hits through the lens were specks."""
    t = m.node_tree; m.cycles.emission_sampling = "NONE"
    lp, k = t.nodes.new(SH + "LightPath"), t.nodes.new(SH + "Math")
    k.operation = "LESS_THAN"; k.inputs[1].default_value = .5; t.links.new(lp.outputs["Diffuse Depth"], k.inputs[0])
    for n in [n for n in t.nodes if n.type in ("EMISSION", "BSDF_PRINCIPLED")]:
        s = n.inputs["Strength" if n.type == "EMISSION" else "Emission Strength"]
        q = t.nodes.new(SH + "Math"); q.operation = "MULTIPLY"; t.links.new(k.outputs[0], q.inputs[1])
        if s.links:
            t.links.new(s.links[0].from_socket, q.inputs[0])
        else:
            q.inputs[0].default_value = s.default_value
        t.links.new(q.outputs[0], s)


def beam_pattern(light, pitch, gain=1.0):
    """Dipped-beam distribution on a spot lamp: sharp horizontal cut-off, hot band just below it, wide weak spread, dim foreground.
    pitch: degrees the lamp's axis points above the horizon (negative is down)."""
    light.use_nodes = True
    t = light.node_tree; t.nodes.clear(); N, ln = t.nodes, t.links.new

    def f(op, *a):
        n = N.new(SH + "Math"); n.operation = op
        for i, v in enumerate(a):
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            else:
                ln(v, n.inputs[i])
        return n.outputs[0]
    xyz = N.new(SH + "SeparateXYZ"); ln(N.new(SH + "TexCoord").outputs["Normal"], xyz.inputs[0])
    z = f("MAXIMUM", f("ABSOLUTE", xyz.outputs[2]), 1e-4); deg = 57.29578
    h = f("MULTIPLY", f("ARCTANGENT", f("DIVIDE", xyz.outputs[0], z)), deg)
    v = f("ADD", f("MULTIPLY", f("ARCTANGENT", f("DIVIDE", xyz.outputs[1], z)), deg), pitch - CUT)     # above the cut-off
    down = f("MAXIMUM", f("MULTIPLY", v, -1.0), 0.0)
    gauss = lambda w: f("EXPONENT", f("MULTIPLY", f("MULTIPLY", h, h), -1 / w ** 2))
    fall = lambda w: f("EXPONENT", f("MULTIPLY", down, -1 / w))
    wide = f("ADD", f("MULTIPLY", gauss(11.0), .7), f("MULTIPLY", gauss(27.0), .3))
    tall = f("ADD", f("MULTIPLY", fall(1.9), .94), f("MULTIPLY", fall(7.0), .06))
    edge = N.new(SH + "MapRange"); edge.interpolation_type = "SMOOTHSTEP"; ln(v, edge.inputs[0])
    edge.inputs[1].default_value, edge.inputs[2].default_value, edge.inputs[3].default_value, edge.inputs[4].default_value = -.25, .25, 1.0, .006
    lv = N.new(SH + "Value"); lv.name = "Gain"; lv.outputs[0].default_value = gain
    em, out = N.new(SH + "Emission"), N.new(SH + "OutputLight")
    ln(f("MULTIPLY", f("MULTIPLY", f("MULTIPLY", wide, tall), edge.outputs[0]), lv.outputs[0]), em.inputs["Strength"]); ln(em.outputs[0], out.inputs[0])


def set_levels(levels, frame=None):
    for name, (ch, gain) in EMIT.items():
        v, m = levels.get(ch), bpy.data.materials.get(name)
        if v is None or m is None:
            continue
        s = m.node_tree.nodes["Level"].outputs[0]
        s.default_value = max(0.0, float(v)) * gain
        if frame is not None:
            s.keyframe_insert("default_value", frame=frame)
    if levels.get("head") is not None:
        for side in "LR":
            ob = bpy.data.objects.get("P992_Lights_HeadBeam_" + side)
            if ob:
                ob.data.energy = max(0.0, float(levels["head"])) * BEAM_W
                if frame is not None:
                    ob.data.keyframe_insert("energy", frame=frame)
