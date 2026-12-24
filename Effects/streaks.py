"""Water drops integrated over the shutter: one thin tube per drop, length = relative speed x exposure."""
import math
import numpy as np
from nodes import fresh_material, set_mesh


def water_streak_material(name="P992_FX_Streak", glow=0.35):
    m, t = fresh_material(name)
    N = t.nodes
    out = N.new("ShaderNodeOutputMaterial")
    mix = N.new("ShaderNodeMixShader")
    a = N.new("ShaderNodeAttribute"); a.attribute_name = "cover"
    # A moving drop is a wide-angle lens: rough refraction stands in for its spread and lets lamps light it directly.
    refr = N.new("ShaderNodeBsdfRefraction"); refr.inputs["IOR"].default_value = 1.333; refr.inputs["Roughness"].default_value = 0.35
    gl = N.new("ShaderNodeBsdfAnisotropic"); gl.inputs["Roughness"].default_value = 0.12
    tr = N.new("ShaderNodeBsdfTranslucent"); tr.inputs["Color"].default_value = (.9, .93, .95, 1)
    m1 = N.new("ShaderNodeMixShader"); m1.inputs[0].default_value = glow
    m2 = N.new("ShaderNodeMixShader"); m2.inputs[0].default_value = 0.06
    L = t.links.new
    L(refr.outputs[0], m1.inputs[1]); L(tr.outputs[0], m1.inputs[2])
    L(m1.outputs[0], m2.inputs[1]); L(gl.outputs[0], m2.inputs[2])
    L(a.outputs["Fac"], mix.inputs[0])
    L(N.new("ShaderNodeBsdfTransparent").outputs[0], mix.inputs[1]); L(m2.outputs[0], mix.inputs[2])
    L(mix.outputs[0], out.inputs[0])
    return m


def coverage(d_m, length_m, gain=1.0):
    """Mean fraction of the exposure during which a point inside the streak is behind the drop."""
    return np.clip(math.pi / 4 * d_m / np.maximum(length_m, d_m) * gain, 0.0, 0.85)


def build(obj, centre, vec, d_m, cover, sides=3, taper=0.35):
    """centre (N,3) mid-exposure position; vec (N,3) travel during the exposure, both in object space."""
    n = len(centre)
    if n == 0:
        obj.data.clear_geometry(); return obj
    L = np.linalg.norm(vec, axis=1)
    u = vec / np.maximum(L, 1e-9)[:, None]
    half = np.maximum(L, d_m)[:, None] * 0.5
    ref = np.where(np.abs(u[:, 2:3]) < .9, [[0, 0, 1.]], [[1., 0, 0]])
    e1 = np.cross(u, ref); e1 /= np.maximum(np.linalg.norm(e1, axis=1), 1e-9)[:, None]
    e2 = np.cross(u, e1)
    rings = []                                   # three rings: tapered ends, full middle
    for off, rad in ((-1.0, taper), (0.0, 1.0), (1.0, taper)):
        for k in range(sides):
            an = 2 * math.pi * k / sides
            rings.append(centre + u * half * off + (e1 * math.cos(an) + e2 * math.sin(an)) * (d_m * .5 * rad)[:, None])
    V = np.stack(rings, 1).reshape(-1, 3)
    f = [[r * sides + k, r * sides + (k + 1) % sides, (r + 1) * sides + (k + 1) % sides, (r + 1) * sides + k]
         for r in range(2) for k in range(sides)]
    F = (np.asarray(f)[None] + (np.arange(n) * 3 * sides)[:, None, None]).reshape(-1, 4)
    set_mesh(obj.data, V, F, [("cover", "POINT", np.repeat(cover, 3 * sides))])
    return obj


def finish(obj, mat):
    if not obj.data.materials:
        obj.data.materials.append(mat)
    obj.visible_shadow = False
    obj.visible_diffuse = False
    obj.visible_glossy = False
    obj.visible_transmission = False
