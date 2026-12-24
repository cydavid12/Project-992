"""Procedural bounded volume used for tyre mist and exhaust vapour. No simulation cache: density is a function of time."""
import numpy as np
from nodes import fresh_material, value, xyz, combine, noise, set_mesh, object_for


def material(name, color=(.92, .95, 1.0), anisotropy=0.35):
    """Plume leaves the object origin along -Y.
    Values: amount 1/m, w0/h0 start half sizes, wg/hg growth per metre, rise, reach, drift m, stretch, base (1 = sits on ground)."""
    m, t = fresh_material(name)
    tc = t.nodes.new("ShaderNodeTexCoord")
    x, y, z = xyz(t, tc.outputs["Object"])
    V = {k: value(t, k, v) for k, v in dict(amount=0, w0=.1, h0=.1, wg=.2, hg=.2, rise=0, reach=2, drift=0,
                                            stretch=1, base=1, seed=0, freq=3).items()}
    s = (-y).max(0.0)
    n1 = noise(t, combine(t, x * V["freq"] + V["seed"], (y + V["drift"]) * V["freq"] / V["stretch"], z * V["freq"]), 1, 3, .6)
    n2 = noise(t, combine(t, x * V["freq"] * .4 + V["seed"] + 9.0, (y + V["drift"]) * V["freq"] * .4 / V["stretch"], z * .4 * V["freq"]), 1, 1)
    wob = (n2 - .5) * s * .35
    w = V["w0"] + V["wg"] * s
    h = V["h0"] + V["hg"] * s
    zz = z - V["rise"] * s * s
    qx = (x + wob) / w
    # base=1: ground-hugging layer; base=0: free jet around the axis
    qz = (zz / h).max(0.0) * V["base"] + ((zz + wob) / h) * (1.0 - V["base"])
    body = (-(qx * qx + qz * qz) * 1.4).exp()
    edge = n1.smooth(.36, .68)
    fall = (-(s / V["reach"])).exp() * (V["w0"] * V["h0"]) / (w * h)
    end = 1.0 - s.smooth(V["reach"] * 2.2, V["reach"] * 3.0)
    dens = V["amount"] * body * edge * fall * end * (-y).smooth(-.02, .08)
    vol = t.nodes.new("ShaderNodeVolumeScatter")
    vol.inputs["Color"].default_value = (*color, 1); vol.inputs["Anisotropy"].default_value = anisotropy
    t.links.new(dens.s, vol.inputs["Density"])
    t.links.new(vol.outputs[0], t.nodes.new("ShaderNodeOutputMaterial").inputs["Volume"])
    return m


def box(name, layer, parent, loc, half_w, length, height, mat, below=0.0):
    o = object_for(name, layer, parent)
    X, Y, Z = half_w, length, height
    v = np.array([[a, b, c] for a in (-X, X) for b in (-Y, .02) for c in (-below, Z)])
    f = np.array([[0, 1, 3, 2], [4, 6, 7, 5], [0, 4, 5, 1], [2, 3, 7, 6], [0, 2, 6, 4], [1, 5, 7, 3]])
    set_mesh(o.data, v, f, smooth=False)
    if not o.data.materials:
        o.data.materials.append(mat)
    o.location = loc
    o.visible_shadow = False
    o.visible_diffuse = False
    return o
