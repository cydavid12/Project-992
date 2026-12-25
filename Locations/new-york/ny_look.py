"""Sky and colour of the New York night."""
import os
import bpy
import ny_kit as nk

EV = float(os.environ.get("NY_EV", "0.30"))


def world():
    """Low broken cloud lit from below by the square: warm-pink glow near the roofs, never black overhead."""
    w = bpy.data.worlds.new("NY_Sky"); w.use_nodes = True; w.node_tree.nodes.clear(); k = nk.kit.NT(w.node_tree)
    d = k.n("ShaderNodeTexCoord").outputs["Generated"]; z = k.n("ShaderNodeSeparateXYZ", i0=d).outputs
    r = k.n("ShaderNodeValToRGB", i0=z[2]); e = r.color_ramp.elements
    e[0].position, e[0].color = 0., (.24, .17, .155, 1); e[1].position, e[1].color = 1., (.040, .038, .050, 1)
    for p, c in ((.12, (.175, .13, .13, 1)), (.38, (.088, .072, .084, 1))):
        e.new(p).color = c
    up = k.math("MAXIMUM", z[2], .05); q = k.n("ShaderNodeCombineXYZ", X=k.math("DIVIDE", z[0], up), Y=k.math("DIVIDE", z[1], up)).outputs[0]
    c = k.math("MULTIPLY", k.ramp(k.noise(q, .55, 6., .62), .40, .72), k.ramp(z[2], .04, .22)); col = k.mix(k.math("MULTIPLY", c, .7), r.outputs[0], (.20, .145, .145))
    k.n("ShaderNodeOutputWorld", i0=k.n("ShaderNodeBackground", Color=col)); bpy.context.scene.world = w


def colour(sc):
    v = sc.view_settings; v.view_transform = "AgX"; v.look = "AgX - Medium High Contrast"; v.exposure = EV
