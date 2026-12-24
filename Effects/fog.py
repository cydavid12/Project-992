"""Haze from the mist pass, plus restrained lens glow. One compositor chain, linear light, before the view transform."""
import bpy
from nodes import S, value, set_values

GROUP = "P992_FX_Comp"
RANGE = 420.0        # m; sky and anything past this gets the same haze


def extinction(state):
    """1/m. Mist state plus the rain's own extinction, 0.365 R^0.63 per km."""
    rain = .365e-3 * max(state.precip, 0) ** .63 if state.precip > 0 else 0.0
    return rain + 3.912 / (12000.0 * (1 - state.fog) ** 3 + 120.0) if state.fog > 0 else rain


def install(scene, haze_color=(.010, .0125, .017), bloom=.09):
    """Create the chain once. Colour must be the in-scattered sky glow of the location, not a grade."""
    vl = scene.view_layers[0]
    vl.use_pass_z = vl.use_pass_mist = True
    ms = scene.world.mist_settings
    ms.start, ms.depth, ms.falloff = 0.0, RANGE, "LINEAR"
    g = bpy.data.node_groups.get(GROUP)
    if g is None:
        g = bpy.data.node_groups.new(GROUP, "CompositorNodeTree")
        g.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
        N, L = g.nodes, g.links.new
        rl = N.new("CompositorNodeRLayers"); rl.scene = scene
        # The mist pass is averaged over every sample, so edges, rain and motion blur haze correctly (a depth value cannot).
        beta = value(g, "beta", 0)
        tau = beta * S(g, rl.outputs["Mist"]) * RANGE
        tr = (-(tau.max(0.0))).exp()
        mix = N.new("ShaderNodeMix"); mix.data_type = "RGBA"
        ci = [s for s in mix.inputs if s.type == "RGBA"]
        L((1.0 - tr).s, mix.inputs[0]); L(rl.outputs["Image"], ci[0])
        ci[1].default_value = (*haze_color, 1)
        mix.name = "haze"
        out = next(s for s in mix.outputs if s.type == "RGBA")
        gl = N.new("CompositorNodeGlare"); gl.name = "bloom"
        for k, v in (("Type", "Fog Glow"), ("Quality", "Medium"), ("Threshold", 1.6), ("Size", .35), ("Strength", bloom)):
            if k in gl.inputs:
                gl.inputs[k].default_value = v
        L(out, gl.inputs["Image"])
        L(gl.outputs["Image"], N.new("NodeGroupOutput").inputs[0])
    scene.compositing_node_group = g
    scene.render.use_compositing = True
    next(s for s in g.nodes["haze"].inputs if s.type == "RGBA" and s.identifier.startswith("B")).default_value = (*haze_color, 1)
    return g


def update(scene, state, cam):
    g = bpy.data.node_groups[GROUP]
    set_values(g, beta=extinction(state) if state.on("fog") else 0.0)
    if "Strength" in g.nodes["bloom"].inputs and not state.on("bloom"):
        g.nodes["bloom"].inputs["Strength"].default_value = 0.0
    return g
