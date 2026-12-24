"""Height haze from the depth and position passes, plus restrained lens glow. One compositor chain, linear light, before the view transform."""
import bpy
from nodes import S, value, set_values, xyz

GROUP = "P992_FX_Comp"
FAR = 1500.0         # sky and anything past this gets the same haze


def extinction(state):
    """1/m. Mist state plus the rain's own extinction, 0.365 R^0.63 per km."""
    rain = .365e-3 * max(state.precip, 0) ** .63 if state.precip > 0 else 0.0
    return rain + 3.912 / (12000.0 * (1 - state.fog) ** 3 + 120.0) if state.fog > 0 else rain


def install(scene, haze_color=(.010, .0125, .017), scale_height=60.0, bloom=.045):
    """Create the chain once. Colour must be the in-scattered sky glow of the location, not a grade."""
    vl = scene.view_layers[0]
    vl.use_pass_z = vl.use_pass_position = True
    g = bpy.data.node_groups.get(GROUP)
    if g is None:
        g = bpy.data.node_groups.new(GROUP, "CompositorNodeTree")
        g.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
        N, L = g.nodes, g.links.new
        rl = N.new("CompositorNodeRLayers"); rl.scene = scene
        d = S(g, rl.outputs["Depth"]).min(FAR)
        beta, H, camz = value(g, "beta", 0), value(g, "H", scale_height), value(g, "cam_z", 1.3)
        pz = xyz(g, rl.outputs["Position"])[2]
        sky = S(g, rl.outputs["Depth"]).gt(FAR * 4)
        dz = (pz - camz) * (1.0 - sky) + sky * 220.0
        # exact optical depth through an exponential atmosphere; the small offset avoids 0/0 on level rays
        q = (dz + (dz.abs().lt(.02)) * .05) / H
        tau = beta * d * (-(camz / H)).exp() * ((1.0 - (-q).exp()) / q)
        tr = (-(tau.max(0.0))).exp()
        mix = N.new("ShaderNodeMix"); mix.data_type = "RGBA"
        ci = [s for s in mix.inputs if s.type == "RGBA"]
        L((1.0 - tr).s, mix.inputs[0]); L(rl.outputs["Image"], ci[0])
        ci[1].default_value = (*haze_color, 1); ci[1].name
        mix.name = "haze"
        out = next(s for s in mix.outputs if s.type == "RGBA")
        gl = N.new("CompositorNodeGlare"); gl.name = "bloom"
        for k, v in (("Type", "Fog Glow"), ("Quality", "Medium"), ("Threshold", 2.5), ("Size", .35), ("Strength", bloom)):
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
    set_values(g, beta=extinction(state) if state.on("fog") else 0.0, cam_z=cam.matrix_world.translation.z)
    if "Strength" in g.nodes["bloom"].inputs and not state.on("bloom"):
        g.nodes["bloom"].inputs["Strength"].default_value = 0.0
    return g
