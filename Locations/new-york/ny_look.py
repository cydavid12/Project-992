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
    r = k.math("ADD", src(bs.inputs["Coat Roughness"]), k.math("MULTIPLY", dry, k.math("ADD", k.math("MULTIPLY", ravel, .32 * amount), k.math("MULTIPLY", k.math("SUBTRACT", 1., track), .07 * amount))), clamp=True)
    k.set(bs.inputs["Coat Roughness"], r)
    w = k.math("MULTIPLY", src(bs.inputs["Coat Weight"]), k.math("SUBTRACT", 1., k.math("MULTIPLY", dry, k.math("MULTIPLY", ravel, .62 * amount))), clamp=True)
    k.set(bs.inputs["Coat Weight"], w)
    h = k.math("MULTIPLY", dry, k.math("ADD", k.math("MULTIPLY", mid, .011), k.math("MULTIPLY", fine, .0026)))
    k.set(bs.inputs["Coat Normal"], k.n("ShaderNodeBump", Strength=.75 * amount, Distance=1., Height=h, Normal=src(bs.inputs["Coat Normal"])).outputs[0])
    still = k.n("ShaderNodeMix", {"data_type": "VECTOR"}); g = k.n("ShaderNodeNewGeometry").outputs["Normal"]      # sheltered kerb water: 11 cm ripples would look like cobbles
    vi = [q for q in still.inputs if q.type == "VECTOR"]; t.links.new(k.math("MULTIPLY", k.ramp(pud, .55, .8), .9), still.inputs[0]); t.links.new(bs.inputs["Coat Normal"].links[0].from_socket, vi[0]); t.links.new(g, vi[1])
    t.links.new(next(q for q in still.outputs if q.type == "VECTOR"), bs.inputs["Coat Normal"])
    c = src(bs.inputs["Base Color"]); tone = k.math("MULTIPLY", k.ramp(big, .3, .7, .62, 1.35), k.ramp(mid, .3, .7, .7, 1.3))
    if not isinstance(c, bpy.types.NodeSocket):
        c = tuple(c)[:3]
    k.set(bs.inputs["Base Color"], k.mix(1., c, k.grey(tone), "MULTIPLY"))
    ks = k.ramp(pud, .60, .85, 1., .12)                                                               # under standing water the stones no longer glint, only the surface does
    k.set(bs.inputs["Specular IOR Level"], k.math("MULTIPLY", ks, .5)); k.set(bs.inputs["Base Color"], k.mix(1., bs.inputs["Base Color"].links[0].from_socket, k.grey(k.ramp(pud, .60, .85, 1., .45)), "MULTIPLY"))
    k.set(bs.inputs["Roughness"], k.math("MAXIMUM", src(bs.inputs["Roughness"]), k.ramp(pud, .60, .85, .30, .8)))
    m["ny_rough"] = 1
