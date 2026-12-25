"""Road finish after the wet film is on: worn, coarse and drained places break the reflection, so that the avenue reads as old asphalt and not as glass."""
import bpy
import ny_kit as nk


def rough_up(name, amount=1.):
    m = bpy.data.materials.get(name)
    if m is None or m.get("ny_rough"):
        return
    t = m.node_tree; k = nk.kit.NT(t); bs = next(n for n in t.nodes if n.type == "BSDF_PRINCIPLED"); pos = k.pos()
    src = lambda s: s.links[0].from_socket if s.links else s.default_value
    pud = k.n("ShaderNodeAttribute", {"attribute_name": "p992_puddle"}).outputs["Fac"]
    dry = k.math("SUBTRACT", 1., k.ramp(pud, .55, .85))                                               # nothing below touches standing water
    mid = k.noise(pos, 5.5, 7., .72); big = k.noise(pos, .62, 5., .6); fine = k.noise(pos, 38., 4., .7)
    x = k.n("ShaderNodeSeparateXYZ", i0=pos).outputs[0]                                               # tyre tracks: polished, .8 m each side of every lane centre
    q = k.math("ABSOLUTE", k.math("SUBTRACT", k.math("ABSOLUTE", k.math("SUBTRACT", k.math("MULTIPLY", k.math("FRACT", k.math("DIVIDE", k.math("ADD", x, 17.6), 3.2)), 3.2), 1.6)), .8))
    track = k.ramp(q, .10, .42, 1., 0.)
    ravel = k.ramp(k.math("ADD", k.math("MULTIPLY", mid, .6), k.math("MULTIPLY", big, .55)), .52, .70)   # stones standing proud of the binder
    r = k.math("ADD", src(bs.inputs["Coat Roughness"]), k.math("MULTIPLY", dry, k.math("ADD", k.math("MULTIPLY", ravel, .26 * amount), k.math("MULTIPLY", k.math("SUBTRACT", 1., track), .07 * amount))), clamp=True)
    k.set(bs.inputs["Coat Roughness"], r)
    w = k.math("MULTIPLY", src(bs.inputs["Coat Weight"]), k.math("SUBTRACT", 1., k.math("MULTIPLY", dry, k.math("MULTIPLY", ravel, .62 * amount))), clamp=True)
    k.set(bs.inputs["Coat Weight"], w)
    h = k.math("MULTIPLY", dry, k.math("ADD", k.math("MULTIPLY", mid, .0075), k.math("MULTIPLY", fine, .0016)))
    k.set(bs.inputs["Coat Normal"], k.n("ShaderNodeBump", Strength=.75 * amount, Distance=1., Height=h, Normal=src(bs.inputs["Coat Normal"])).outputs[0])
    c = src(bs.inputs["Base Color"]); tone = k.math("MULTIPLY", k.ramp(big, .3, .7, .62, 1.35), k.ramp(mid, .3, .7, .7, 1.3))
    if not isinstance(c, bpy.types.NodeSocket):
        c = tuple(c)[:3]
    k.set(bs.inputs["Base Color"], k.mix(1., c, k.grey(tone), "MULTIPLY"))
    m["ny_rough"] = 1
