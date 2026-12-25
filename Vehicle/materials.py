"""Project 992 material library. build_all() returns {name: material} for every name in Shared/CONTRACT.md.

Everything is procedural and driven by object space in metres, so parts need no UVs but must have applied scale.
  * Lamps: material.node_tree.nodes['Emission'].inputs['Strength'], or set_lamp(name, strength).
  * Residue: set_residue(wetness, dirt, snow), 0-1, whole car. Per-material inputs sit on the 'Residue' node.
  * Glass works as a closed solid (preferred) or as one sheet with outward normals.
  * Tyres and rotors expect their object origin on the wheel axis, with the axis along local X.
"""
import bpy
from materials_nodes import G, SH, build_residue, build_twill, set_residue  # noqa: F401

SILVER = (0.552, 0.638, 0.708)  # sRGB #C4D1DB
LAMP_ON = {"LampRed": 1.2, "LampRedOff": 0.0, "LampWhite": 10.0, "LampAmber": 0.0}
MATERIALS = {}


def material(view, metallic=0.0, rough=0.5):
    """Register a builder and its solid-view colour."""
    def deco(fn):
        MATERIALS[fn.__name__] = (fn, view, metallic, rough)
        return fn
    return deco


def bsdf(g, color, rough, metallic=0.0, coat=0.0, coat_rough=0.1, normal=None, coat_normal=None, porosity=0.0,
         residue=True, dirt=0.0, **extra):
    """Principled surface routed through the shared residue group."""
    p = g.node("BsdfPrincipled", out=None)
    vals = {"Color": color, "Roughness": rough, "Metallic": metallic, "Coat Weight": coat,
            "Coat Roughness": coat_rough, "Normal": normal or g.n, "Coat Normal": coat_normal or g.n}
    if residue:
        r = g.t.nodes.new(SH + "Group")
        r.node_tree = bpy.data.node_groups["P992_Residue"]
        r.name = r.label = "Residue"
        for k, v in vals.items():
            g.set(r.inputs[k], v)
        r.inputs["Porosity"].default_value = porosity
        r.inputs["Dirt"].default_value = dirt          # a car in use is never quite clean; set_residue() adds to this
        vals = {k: r.outputs[k] for k in vals}
    for k, v in vals.items():
        g.set(p.inputs["Base Color" if k == "Color" else k], v)
    for k, v in extra.items():
        g.set(p.inputs[k.replace("_", " ")], v)
    return p.outputs[0]


# --- exterior paint and carbon -------------------------------------------------------------------------------------

@material(SILVER, 0.8, 0.35)
def Paint(g):
    near = g.near(1.2, 9.0)
    mid = g.near(3.0, 11.0)
    # Two flake populations. Each Voronoi cell is one flake with its own lean and brightness.
    lean, spark = None, 1.0
    for sc, amt in ((3600.0, 0.20), (7000.0, 0.15)):
        c = g.node("TexVoronoi", {"Vector": g.co, "Scale": sc}, out=1)
        v = g.scale(g.v("SUBTRACT", c, (0.5, 0.5, 0.5)), amt)
        lean = v if lean is None else g.v("ADD", lean, v)
        spark = g.sep(c)[1]
    # Clusters of flakes that lean together: the faint cloudiness of sprayed metallic, still readable from the chase camera.
    cloud = g.noise(330.0, 2.0, 0.7, color=True)
    n = g.norm(g.v("ADD", g.n, g.v("ADD", g.scale(lean, near), g.scale(g.v("SUBTRACT", cloud, (0.5, 0.5, 0.5)), g.mul(mid, 0.045)))))
    dens = g.noise(2.2, 4.0, 0.55)
    fl = g.lerp(1.0, g.lerp(0.82, 1.16, spark), near)
    # Flop: flakes lie flat, so the base darkens and cools as the view moves off the normal.
    flop = g.m("POWER", g.one_minus(g.facing), 1.7)
    col = g.mix((0.585, 0.665, 0.730), (0.335, 0.400, 0.460), flop)
    col = g.v("SCALE", col, scale=g.mul(fl, g.lerp(0.965, 1.035, dens)))
    # Flakes that fade out hand their spread over to roughness, so tone does not jump with distance.
    rough = g.lerp(0.37, 0.34, near)
    # Clear coat: orange peel (4 to 20 mm) over the long, shallow waves every pressed and sprayed panel has (0.1 to 0.3 m).
    peel = g.v("SUBTRACT", g.noise(210.0, 1.0, color=True), (0.5, 0.5, 0.5))
    wave = g.v("SUBTRACT", g.noise(45.0, 1.0, color=True), (0.5, 0.5, 0.5))
    swell = g.v("SUBTRACT", g.noise(5.5, 1.0, color=True), (0.5, 0.5, 0.5))
    cn = g.norm(g.v("ADD", g.n, g.v("ADD", g.scale(swell, 0.007), g.v("ADD", g.scale(peel, g.mul(near, 0.010)), g.scale(wave, 0.003)))))
    # In the open, silver is mostly a picture of its surroundings: a soft metal lobe carries sky above road, the clear coat
    # adds the crisp horizon. The small diffuse share stands for light scattered between the flakes.
    return bsdf(g, col, rough, metallic=0.84, coat=1.0, coat_rough=g.vary(0.010, 0.006, 9.0), normal=n, coat_normal=cn, dirt=0.10,
                Coat_IOR=1.5, Specular_IOR_Level=0.4)


def _carbon(g, coat, coat_rough, tow=0.002, relief=0.24, gain=1.0):
    tw = g.t.nodes.new(SH + "Group")
    tw.node_tree = bpy.data.node_groups["P992_Twill"]
    tw.name = "Twill"
    tw.inputs["Tow"].default_value = tow
    tw.inputs["Relief"].default_value = relief
    tw.inputs["Near"].default_value, tw.inputs["Far"].default_value = 3.0, 15.0
    o = tw.outputs
    lum = g.mul(g.mul(o["Tone"], 0.058 * gain), g.lerp(1.0, 0.30, o["Gap"]))
    col = g.v("SCALE", (0.95, 0.985, 1.03), scale=lum)
    peel = g.v("SUBTRACT", g.noise(120.0, 1.0, color=True), (0.5, 0.5, 0.5))
    # Metallic fibre lobe, long across the tow and tight along it, under a smooth resin coat.
    return bsdf(g, col, g.lerp(0.50, 0.46, o["Fade"]), metallic=0.82, coat=coat, coat_rough=coat_rough,
                normal=o["Normal"], coat_normal=g.tilt(0.010, peel), Tangent=o["Tangent"],
                Anisotropic=g.mul(o["Fade"], 0.82), Coat_IOR=1.52)


@material((0.03, 0.03, 0.033), 0.5, 0.2)
def Carbon(g):
    return _carbon(g, 1.0, g.vary(0.045, 0.012, 8.0))


@material((0.03, 0.03, 0.033), 0.3, 0.45)
def CarbonMatte(g):
    return _carbon(g, 0.75, g.vary(0.33, 0.03, 8.0), gain=0.8)


@material((0.03, 0.03, 0.033), 0.4, 0.3)
def SeatCarbon(g):
    return _carbon(g, 1.0, g.vary(0.12, 0.02, 8.0), gain=0.9)


@material((0.006, 0.006, 0.007), 0.0, 0.35)
def DecalBlack(g):
    return bsdf(g, (0.0065, 0.0067, 0.0072), 0.38, coat=0.45, coat_rough=0.22, normal=g.grain(500.0, 0.03, (0.8, 3.0)))


# --- wheels, brakes, tyres -----------------------------------------------------------------------------------------

@material((0.018, 0.018, 0.02), 0.2, 0.33)
def WheelBlack(g):
    # Satin lacquer over a dark base with a trace of metal, so spokes keep form in shadow.
    return bsdf(g, (0.0185, 0.0188, 0.0200), g.vary(0.35, 0.03, 14.0), metallic=0.25, coat=0.55,
                coat_rough=g.vary(0.31, 0.02, 14.0), normal=g.grain(900.0, 0.05, (0.8, 3.0)), dirt=0.20)


@material((0.012, 0.012, 0.013), 0.0, 0.2)
def CaliperBlack(g):
    return bsdf(g, (0.0125, 0.0125, 0.0135), 0.34, coat=1.0, coat_rough=g.vary(0.14, 0.02, 20.0),
                coat_normal=g.grain(170.0, 0.03, (1.0, 4.0)))


@material((0.022, 0.022, 0.023), 0.0, 0.7)
def Tire(g):
    side = g.smooth(g.m("ABSOLUTE", g.sep(g.ob_n)[0]), 0.35, 0.8)
    x, y, z = g.sep(g.co)
    rad = g.v("LENGTH", g.xyz(0.0, y, z), out=1)
    ring = g.noise(1.0, 2.0, vec=g.xyz(g.mul(rad, 700.0), g.mul(x, 500.0), 0.0))
    blot = g.noise(16.0, 5.0, 0.65)
    tone = g.mul(g.lerp(0.0300, 0.0215, side), g.lerp(0.75, 1.3, blot))   # measured tyre value 0.023 (physicallybased.info), scrubbed tread a little greyer
    col = g.v("SCALE", (1.0, 0.985, 0.965), scale=tone)
    rough = g.add(g.lerp(0.82, 0.60, side), g.add(g.mul(g.sub(blot, 0.5), 0.16),
                                                    g.mul(g.sub(ring, 0.5), g.mul(side, 0.12))))
    return bsdf(g, col, rough, normal=g.grain(950.0, 0.30, (0.7, 4.0), 3.0), porosity=0.8, dirt=0.34,
                Sheen_Weight=0.02, Sheen_Roughness=0.45, Specular_IOR_Level=0.36)


@material((0.13, 0.13, 0.13), 0.4, 0.4)
def RotorCeramic(g):
    # Carbon-silicon-carbide: dark ground face, fine craze lines, streaks from pad polish and faint fibre bundles.
    x, y, z = g.sep(g.co)
    rad = g.v("LENGTH", g.xyz(0.0, y, z), out=1)
    ring = g.noise(1.0, 3.0, 0.7, vec=g.xyz(g.mul(rad, 900.0), 0.0, 0.0))
    band = g.noise(1.0, 1.0, vec=g.xyz(g.mul(rad, 70.0), 0.0, 3.0))
    warp = g.v("ADD", g.co, g.scale(g.noise(120.0, 3.0, 0.65, color=True), 0.0045))
    near = g.near(0.9, 4.0)
    chip = g.smooth(g.noise(260.0, 3.0, 0.65, vec=warp), 0.30, 0.70)
    craze = None
    for sc, w in ((190.0, 0.030), (430.0, 0.045)):
        e = g.smooth(g.node("TexVoronoi", {"Vector": warp, "Scale": sc}, feature="DISTANCE_TO_EDGE"), 0.0, w, 1.0, 0.0)
        craze = e if craze is None else g.m("MAXIMUM", craze, g.mul(e, 0.6))
    # Craze lines come and go across the face.
    craze = g.mul(g.mul(craze, g.smooth(g.noise(28.0, 2.0), 0.35, 0.65)), near)
    tone = g.mul(g.lerp(0.066, 0.094, band), g.lerp(1.0, g.mul(g.lerp(0.80, 1.20, chip), g.lerp(0.80, 1.20, ring)), near))
    tone = g.mul(tone, g.sub(1.0, g.mul(craze, 0.6)))
    tang = g.world(g.norm(g.xyz(0.0, y, z)))  # radial: polish marks stretch the highlight across themselves
    return bsdf(g, g.v("SCALE", (0.985, 0.995, 1.02), scale=tone), g.add(g.lerp(0.38, 0.46, chip), g.mul(craze, 0.25)),
                metallic=0.65, normal=g.grain(700.0, 0.06, (0.8, 4.0)), Anisotropic=0.5, Tangent=tang)


@material((0.35, 0.35, 0.36), 1.0, 0.35)
def BoltMetal(g):
    return bsdf(g, (0.42, 0.41, 0.395), g.vary(0.33, 0.08, 60.0), metallic=1.0, normal=g.grain(1200.0, 0.10, (0.5, 3.0)))


@material((0.05, 0.05, 0.055), 0.8, 0.3)
def WheelNut(g):
    return bsdf(g, (0.052, 0.053, 0.057), g.vary(0.27, 0.05, 40.0), metallic=0.9, normal=g.grain(1500.0, 0.06, (0.5, 3.0)))


# --- trim ----------------------------------------------------------------------------------------------------------

@material((0.014, 0.014, 0.015), 0.0, 0.45)
def TrimBlack(g):
    return bsdf(g, (0.0235, 0.0239, 0.0250), g.vary(0.43, 0.05, 10.0), normal=g.grain(1100.0, 0.26, (0.8, 4.0)),
                porosity=0.15, dirt=0.09)


@material((0.02, 0.02, 0.021), 0.0, 0.6)
def PlasticBlack(g):
    # Moulded grain: rounded cells, coarser than TrimBlack.
    vo = g.node("TexVoronoi", {"Vector": g.co, "Scale": 1000.0}, out=None, feature="SMOOTH_F1")
    off = g.world(g.scale(g.v("SUBTRACT", g.co, vo.outputs["Position"]), 1000.0))
    n = g.tilt(g.mul(g.near(0.8, 4.0), 0.30), off)
    return bsdf(g, (0.0255, 0.0258, 0.0268), g.vary(0.55, 0.05, 8.0), normal=n, porosity=0.3, dirt=0.18)


@material((0.015, 0.015, 0.015), 0.0, 0.7)
def Rubber(g):
    return bsdf(g, (0.0175, 0.0172, 0.0168), g.vary(0.62, 0.05, 20.0), normal=g.grain(1400.0, 0.18, (0.6, 3.0)), dirt=0.15,
                porosity=0.6, Sheen_Weight=0.05, Sheen_Roughness=0.5)


@material((0.018, 0.018, 0.018), 0.0, 0.8)
def UnderbodyBlack(g):
    return bsdf(g, (0.017, 0.0168, 0.0165), g.vary(0.74, 0.08, 9.0), normal=g.grain(420.0, 0.40, (1.0, 6.0), 4.0), dirt=0.30,
                porosity=0.5)


@material((0.012, 0.012, 0.013), 0.3, 0.45)
def MeshGrille(g):
    return bsdf(g, (0.0135, 0.0137, 0.0145), g.vary(0.42, 0.06, 30.0), metallic=0.2, normal=g.grain(1300.0, 0.12, (0.6, 3.0)))


@material((0.008, 0.008, 0.008), 0.0, 0.7)
def PlateBlack(g):
    return bsdf(g, (0.0085, 0.0085, 0.009), g.vary(0.68, 0.03, 12.0), normal=g.grain(1300.0, 0.14, (0.6, 3.0)))


@material((0.6, 0.61, 0.62), 0.9, 0.3)
def PlateSilver(g):
    return bsdf(g, (0.74, 0.75, 0.765), g.vary(0.36, 0.04, 30.0), metallic=0.35, normal=g.grain(1500.0, 0.05, (0.5, 3.0)))


@material((0.7, 0.7, 0.7), 1.0, 0.06)
def Chrome(g):
    return bsdf(g, (0.60, 0.61, 0.615), g.vary(0.055, 0.025, 12.0), metallic=1.0)


# --- exhaust -------------------------------------------------------------------------------------------------------

@material((0.3, 0.28, 0.26), 1.0, 0.28)
def ExhaustTip(g):
    blot = g.noise(28.0, 4.0, 0.6)
    col = g.mix((0.335, 0.315, 0.295), (0.275, 0.245, 0.215), g.smooth(blot, 0.40, 0.90))
    return bsdf(g, col, g.add(0.21, g.mul(blot, 0.10)), metallic=1.0,
                normal=g.tilt(g.mul(g.near(0.6, 4.0), 0.05), g.v(
                    "SUBTRACT", g.noise(1.0, 2.0, color=True, stretch=(160.0, 2600.0, 160.0)), (0.5, 0.5, 0.5))))


@material((0.06, 0.05, 0.05), 0.7, 0.55)
def ExhaustInner(g):
    # Generated Y runs from the rear lip (0) to the deep end (1): straw, purple, blue, then soot.
    t = g.add(g.sep(g.gen)[1], g.mul(g.sub(g.noise(30.0, 4.0, 0.6), 0.5), 0.30))
    ramp = g.node("ValToRGB", {0: t}, out=None)
    e = ramp.color_ramp.elements
    stops = [(0.0, (0.24, 0.205, 0.17)), (0.16, (0.25, 0.155, 0.075)), (0.30, (0.13, 0.055, 0.085)),
             (0.43, (0.05, 0.065, 0.13)), (0.60, (0.028, 0.028, 0.031)), (1.0, (0.007, 0.0065, 0.006))]
    e[0].position, e[1].position = stops[0][0], stops[-1][0]
    for p, _ in stops[1:-1]:
        e.new(p)
    for el, (_, c) in zip(e, stops):
        el.color = (*c, 1.0)
    soot = g.smooth(g.add(t, g.mul(g.sub(g.noise(140.0, 4.0, 0.7), 0.5), 0.5)), 0.25, 0.75)
    return bsdf(g, ramp.outputs[0], g.lerp(0.34, 0.86, soot), metallic=g.lerp(0.95, 0.15, soot),
                normal=g.grain(500.0, 0.25, (0.8, 4.0), 3.0))


# --- glass and mirrors ---------------------------------------------------------------------------------------------

def _glass(g, front, back, f_scale=1.0, inner=0.0, rough=0.0):
    """Thin non-refracting glass. Transparent plus Fresnel reflection keeps shadows direct and nearly noise free.

    front/back are the tints for entering and leaving; a solid pane multiplies both, one sheet still looks right.
    Fresnel is evaluated by hand because the built-in node returns total internal reflection on back faces.
    """
    backf = g.geo.outputs["Backfacing"]
    fr = g.mul(g.add(0.042, g.mul(0.958, g.m("POWER", g.one_minus(g.facing), 5.0))), f_scale)
    fr = g.mul(fr, g.lerp(1.0, 0.30, backf), clamp=True)
    # Tint deepens at grazing angles because the path through the pane is longer.
    tint = g.mix(front, back, backf)
    deep = g.node("Gamma", {0: tint, 1: g.m("DIVIDE", 1.0, g.m("MAXIMUM", g.facing, 0.55))})
    trans = g.node("BsdfTransparent", {0: deep})
    wave = g.v("SUBTRACT", g.noise(9.0, 1.0, color=True), (0.5, 0.5, 0.5))
    wet = g.t.nodes.new(SH + "Group")  # rain beads and film come from the shared residue group
    wet.node_tree = bpy.data.node_groups["P992_Residue"]
    wet.name = wet.label = "Residue"
    n1 = g.tilt(0.004, wave)
    for k, v in (("Normal", n1), ("Coat Normal", n1), ("Color", (0.0, 0.0, 0.0)), ("Roughness", 0.0)):
        g.set(wet.inputs[k], v)
    refl = g.node("BsdfAnisotropic", {"Color": (1.0, 1.0, 1.0), "Roughness": rough, "Normal": wet.outputs["Coat Normal"]})
    out = g.node("MixShader", {0: fr, 1: trans, 2: refl})
    if inner:
        # Second, dimmer reflection from the laminate, slightly displaced.
        r2 = g.node("BsdfAnisotropic", {"Color": (0.75, 0.86, 0.90), "Roughness": 0.03, "Normal": g.tilt(0.022, wave)})
        out = g.node("MixShader", {0: g.mul(fr, inner), 1: out, 2: r2})
    # Dirt and snow cover the pane as an opaque layer. Its roughness output is 0 on clean glass.
    cover = g.mul(wet.outputs["Roughness"], 1.15, clamp=True)
    muck = g.node("BsdfDiffuse", {"Color": wet.outputs["Color"], "Normal": wet.outputs["Normal"]})
    return g.node("MixShader", {0: cover, 1: out, 2: muck})


@material((0.03, 0.035, 0.04), 0.0, 0.02)
def GlassTint(g):
    return _glass(g, (0.47, 0.490, 0.500), (0.76, 0.775, 0.785), inner=0.12)


@material((0.6, 0.62, 0.62), 0.0, 0.02)
def GlassClear(g):
    return _glass(g, (0.90, 0.925, 0.915), (0.97, 0.98, 0.975))


@material((0.7, 0.72, 0.73), 0.0, 0.02)
def GlassLamp(g):
    return _glass(g, (0.93, 0.945, 0.95), (0.97, 0.975, 0.98), f_scale=1.1, rough=0.015)


@material((0.5, 0.52, 0.55), 1.0, 0.02)
def MirrorGlass(g):
    return bsdf(g, (0.70, 0.745, 0.775), 0.012, metallic=1.0)


# --- lamps ---------------------------------------------------------------------------------------------------------

def _lamp(g, name, body, glow, trans=0.0):
    """Moulded lens plus a separate emission lobe, brighter face-on so lit parts keep shape."""
    # Moulded prisms, about 3 mm across, as on every reflector: each cell leans its own way and catches a different part of the scene.
    c = g.node("TexVoronoi", {"Vector": g.co, "Scale": 340.0}, out=1)
    seen = g.near(2.0, 12.0)
    body = g.v("SCALE", body, scale=g.lerp(1.0, g.lerp(0.35, 2.1, g.sep(c)[0]), seen))
    lens = bsdf(g, body, 0.16, coat=1.0, coat_rough=0.03, normal=g.tilt(g.mul(seen, 0.45), g.v("SUBTRACT", c, (0.5, 0.5, 0.5))),
                Transmission_Weight=trans, IOR=1.49)
    core = g.v("SCALE", glow, scale=g.lerp(0.45, 1.0, g.facing))
    g.node("Emission", {"Color": core, "Strength": LAMP_ON[name]}, name="Emission")
    return g.node("AddShader", {0: lens, 1: g.t.nodes["Emission"].outputs[0]})


@material((0.8, 0.02, 0.01), 0.0, 0.2)
def LampRed(g):
    return _lamp(g, "LampRed", (0.20, 0.004, 0.003), (1.0, 0.006, 0.002))


@material((0.12, 0.005, 0.005), 0.0, 0.2)
def LampRedOff(g):
    return _lamp(g, "LampRedOff", (0.115, 0.0035, 0.003), (1.0, 0.006, 0.002))


@material((0.9, 0.93, 1.0), 0.0, 0.2)
def LampWhite(g):
    return _lamp(g, "LampWhite", (0.62, 0.64, 0.66), (0.90, 0.95, 1.0))


@material((0.8, 0.25, 0.02), 0.0, 0.2)
def LampAmber(g):
    return _lamp(g, "LampAmber", (0.42, 0.115, 0.008), (1.0, 0.27, 0.015))


# --- cabin and driver ----------------------------------------------------------------------------------------------

@material((0.016, 0.016, 0.017), 0.0, 0.6)
def InteriorBlack(g):
    vo = g.node("TexVoronoi", {"Vector": g.co, "Scale": 620.0}, out=None, feature="SMOOTH_F1")
    off = g.world(g.scale(g.v("SUBTRACT", g.co, vo.outputs["Position"]), 620.0))
    return bsdf(g, (0.0165, 0.0165, 0.0172), g.vary(0.58, 0.05, 9.0), normal=g.tilt(g.mul(g.near(0.8, 3.5), 0.38), off),
                residue=False)


def _cloth(g, col, sheen, scale, tilt, rough=0.9):
    nap = g.noise(24.0, 4.0, 0.6)
    c = g.v("SCALE", col, scale=g.lerp(0.72, 1.3, nap))
    return bsdf(g, c, rough, normal=g.grain(scale, tilt, (0.7, 3.5), 3.0), residue=False, Sheen_Weight=sheen,
                Sheen_Roughness=0.42, Sheen_Tint=(0.55, 0.56, 0.58), Specular_IOR_Level=0.25)


@material((0.02, 0.02, 0.021), 0.0, 0.95)
def InteriorAlcantara(g):
    return _cloth(g, (0.019, 0.019, 0.020), 0.32, 1700.0, 0.75)


@material((0.03, 0.03, 0.032), 0.0, 0.9)
def Suit(g):
    return _cloth(g, (0.026, 0.026, 0.028), 0.16, 1100.0, 0.55, 0.86)


@material((0.02, 0.02, 0.02), 0.0, 0.8)
def Gloves(g):
    return _cloth(g, (0.017, 0.017, 0.0175), 0.12, 800.0, 0.5, 0.72)


@material((0.008, 0.008, 0.009), 0.0, 0.1)
def Helmet(g):
    return bsdf(g, (0.0075, 0.0076, 0.0082), 0.35, coat=1.0, coat_rough=0.05, coat_normal=g.grain(150.0, 0.012, (0.8, 4.0)),
                residue=False)


@material((0.02, 0.02, 0.025), 0.3, 0.05)
def HelmetVisor(g):
    edge = g.m("POWER", g.one_minus(g.facing), 2.0)
    col = g.mix((0.030, 0.034, 0.046), (0.075, 0.055, 0.050), edge)
    return bsdf(g, col, 0.06, metallic=0.75, coat=1.0, coat_rough=0.02, residue=False)


# -------------------------------------------------------------------------------------------------------------------

def set_lamp(name, strength):
    bpy.data.materials[name].node_tree.nodes["Emission"].inputs["Strength"].default_value = strength


def build_all():
    """Create or refresh every contract material and return them by name."""
    build_twill()
    build_residue()
    out = {}
    for name, (fn, view, metallic, rough) in MATERIALS.items():
        m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
        if m.node_tree is None:
            m.use_nodes = True
        m.node_tree.nodes.clear()
        g = G(m.node_tree)
        g.node("OutputMaterial", {0: fn(g)}, out=None)
        for i, n in enumerate(m.node_tree.nodes):
            n.location = (220 * (i % 14) - 3000, -260 * (i // 14))
        m.diffuse_color, m.metallic, m.roughness = (*view, 1.0), metallic, rough
        m.use_transparent_shadow = True
        m.use_fake_user = True
        out[name] = m
    return out
