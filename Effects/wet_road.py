"""Turns a dry Principled ground material into a wet one: pore darkening below, a separate water film (coat) above.
Lamp reflections are real reflections in that film, so no screen-space streaks may be added elsewhere."""
import math
import bpy
from nodes import S, value, set_values, xyz, combine, noise
import ripples

# porosity darkens when soaked; fill = how far a film hides the texture; hold = how much standing water it keeps; grit = what stands
# out of the film. Road paint is raised and full of glass beads: water runs off it and the wet film stays broken, never a mirror.
TAGS = {"asphalt": (1.0, .48, 1.0, 0.0), "concrete": (.8, .55, .7, 0.0), "paint_line": (.25, .30, 0.0, 1.0), "tile": (.10, .85, .5, 0.0),
        "tunnel": (.5, .6, 0.0, 0.0)}
GROUP = "P992_FX_Weather"


def globals_group():
    """One node group of named values shared by every wet material, so a state change is one write."""
    g = bpy.data.node_groups.get(GROUP)
    if g is None:
        g = bpy.data.node_groups.new(GROUP, "ShaderNodeTree")
        out = g.nodes.new("NodeGroupOutput")
        for n in ("Wetness", "Rain", "Travel"):
            g.interface.new_socket(n, in_out="OUTPUT", socket_type="NodeSocketFloat")
            g.links.new(value(g, n, 0).s, out.inputs[n])
    return g


def set_state(state, frame):
    set_values(globals_group(), Wetness=state.wetness if state.on("wet_road") else 0.0,
               Rain=1.0 if state.precip > 0 and state.on("ripples") else 0.0,
               Travel=state.distance_at(frame) if state.treadmill else 0.0)


def _shelter(t, x, y, boxes):
    """1 in the open, 0 under a deck; edges soften over about a metre because wind carries rain inward."""
    s = None
    for x0, x1, y0, y1 in boxes:
        inside = x.smooth(x0 - .3, x0 + .5) * (1.0 - x.smooth(x1 - .5, x1 + .3)) * y.smooth(y0 - .4, y0 + 1.4) * (1.0 - y.smooth(y1 - 1.4, y1 + .4))
        s = inside if s is None else s.max(inside)
    return None if s is None else 1.0 - s


def _ripple_vec(t, x, y):
    """Two rotated copies of the slope tile, swapped by a slow noise so the 1 m repeat never shows."""
    im = bpy.data.images.get(ripples.IMAGE) or bpy.data.images.new(ripples.IMAGE, 384, 384, float_buffer=True, is_data=True)
    res = []
    for ang, off in ((0.0, 0.0), (.64, .37)):
        c, s = math.cos(ang), math.sin(ang)
        tex = t.nodes.new("ShaderNodeTexImage"); tex.image = im; tex.interpolation = "Cubic"
        t.links.new(combine(t, (x * c + y * s) / ripples.TILE + off, (y * c - x * s) / ripples.TILE + off, 0), tex.inputs[0])
        sx, sy, _ = xyz(t, tex.outputs[0])
        res.append((sx * c - sy * s, sx * s + sy * c))
    k = noise(t, combine(t, x, y, 3.0), .7, 0).smooth(.46, .54)
    return [a * (1.0 - k) + b * k for a, b in zip(*res)]


def apply(mat, tag=None, shelter_boxes=()):
    """Wrap one material once. Returns False when it has no Principled BSDF to wrap."""
    if mat.get("p992_wet_applied"):
        return True
    t = mat.node_tree
    b = next((n for n in t.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if b is None:
        return False
    por, fill, hold, grit = TAGS.get(tag or mat.get("p992_wet", "asphalt"), TAGS["asphalt"])
    g = t.nodes.new("ShaderNodeGroup"); g.node_tree = globals_group()
    wet, rain, travel = (S(t, g.outputs[n]) for n in ("Wetness", "Rain", "Travel"))
    geo = t.nodes.new("ShaderNodeNewGeometry")
    x, y, z = xyz(t, geo.outputs["Position"]); y = y + travel
    nz = xyz(t, geo.outputs["Normal"])[2].abs().smooth(.55, .95)       # walls and kerb faces shed water
    sh = _shelter(t, x, y, shelter_boxes)
    if sh is not None:
        # traffic drags a little water under the deck
        wet = wet * (sh * .7 + .3); rain = rain * sh
    if (tag or mat.get("p992_wet")) == "tunnel":
        rain = rain * 0.0
    p = combine(t, x, y, 0.0)
    at = t.nodes.new("ShaderNodeAttribute"); at.attribute_name = "p992_puddle"
    level = noise(t, p, .55, 4, .55) * .75 + noise(t, p, 3.1, 2, .5) * .25
    low = ((level - .36) * 2.2).sat() * .8                            # procedural low spots
    height = low.max(S(t, at.outputs["Fac"]))                         # authored drains and ruts win
    thr = 1.02 - wet * .50
    pud = height.smooth(thr - .10, thr + .10) * hold * nz * wet.gt(.35)
    damp = (wet * 2.2).sat()                                           # pores fill first
    film = ((wet - .18) * 1.7).sat() * (.45 + .55 * nz)
    # --- body under water
    col = t.nodes.new("ShaderNodeMix"); col.data_type = "RGBA"; col.blend_type = "MULTIPLY"
    ci = [s for s in col.inputs if s.type == "RGBA"]; co = next(s for s in col.outputs if s.type == "RGBA")
    _feed(t, b.inputs["Base Color"], ci[0])
    dk = 1 - .62 * por
    ci[1].default_value = (dk * .97, dk, dk * 1.02, 1)
    t.links.new((damp * (1.0 - pud * .15)).s, col.inputs[0]); t.links.new(co, b.inputs["Base Color"])
    rs = b.inputs["Roughness"]; r0 = _sock(t, rs)
    t.links.new((r0 * (1.0 - damp * .35)).s, rs)
    # --- water film
    t.links.new((film * .92).max(pud).s, b.inputs["Coat Weight"])
    b.inputs["Coat IOR"].default_value = 1.333
    patch = noise(t, p, 1.7, 3, .6)
    rough = .30 - film * .19 + (patch - .5) * .20                      # reflections break over worn and coarse patches
    if grit:
        rough = rough + .13 * grit
    t.links.new((rough * (1.0 - pud) + pud * .012).max(.01).s, b.inputs["Coat Roughness"])
    # film normal: aggregate shows through a thin film, disappears under a puddle
    base_n = b.inputs["Normal"]
    src = base_n.links[0].from_socket if base_n.links else geo.outputs["Normal"]
    k = (film * fill).max(pud)
    mx = t.nodes.new("ShaderNodeMix"); mx.data_type = "VECTOR"
    vi = [s for s in mx.inputs if s.type == "VECTOR"]; vo = next(s for s in mx.outputs if s.type == "VECTOR")
    t.links.new(k.s, mx.inputs[0]); t.links.new(src, vi[0]); t.links.new(geo.outputs["Normal"], vi[1])
    sx, sy = _ripple_vec(t, x, y)
    amt = rain * (pud + film * .40 * (1.0 - pud)) * nz
    # wind and drainage keep even a calm puddle from being a perfect mirror
    wa = (noise(t, p, 9.0, 1) - .5) * .012 * pud
    bx = by = 0.0
    if grit:
        bx, by = ((noise(t, combine(t, x + o, y, z), 330.0, 1) - .5) * (.22 * grit) * film for o in (0.0, 7.3))
    add = t.nodes.new("ShaderNodeVectorMath"); add.operation = "ADD"
    t.links.new(vo, add.inputs[0]); t.links.new(combine(t, wa - sx * amt + bx, wa - sy * amt + by, 0.0), add.inputs[1])
    nm = t.nodes.new("ShaderNodeVectorMath"); nm.operation = "NORMALIZE"
    t.links.new(add.outputs[0], nm.inputs[0]); t.links.new(nm.outputs[0], b.inputs["Coat Normal"])
    mat["p992_wet_applied"] = 1
    return True


def _feed(t, src_input, dst):
    if src_input.links:
        t.links.new(src_input.links[0].from_socket, dst)
    else:
        dst.default_value = src_input.default_value


def _sock(t, inp):
    if inp.links:
        return S(t, inp.links[0].from_socket)
    v = t.nodes.new("ShaderNodeValue"); v.outputs[0].default_value = inp.default_value
    return S(t, v.outputs[0])


def apply_all(shelter_boxes=()):
    done, failed = [], []
    for m in bpy.data.materials:
        if m.get("p992_wet"):
            (done if apply(m, shelter_boxes=shelter_boxes) else failed).append(m.name)
    return done, failed
