"""Breakers rolling on to the black shore: white fronts, a torn trail of foam behind, swash that dies on the sand. Closes over 60 s."""
import math

import bpy
import numpy as np

import layout as L
from air import Nodes
from terrain_core import fbm, smooth

SETS, PERIOD = 4, 12.0             # wave fronts under way at once; seconds from one landing to the next (divides 60)
REACH = 62.0                       # m from the line where a wave starts to break to the waterline
NC = 14


def waterline(near, at, n):
    """Offset of the sea's edge from the road, by station: the first crossing of sea level seen from the sea."""
    s = np.arange(n + 1) * (L.LENGTH / n); u = np.arange(22, 240, 2.0); P = at(np.repeat(s, len(u)), np.tile(u, n + 1))
    z = near.ground(P[:, 0], P[:, 1]).reshape(n + 1, len(u)); wet = z < .1
    dry = len(u) - 1 - np.argmax(~wet[:, ::-1], axis=1); w = u[np.minimum(dry + 1, len(u) - 1)]
    w[-1] = w[0]; e = np.r_[w[-13:-1], w, w[1:13]]; k = np.hanning(15); k /= k.sum(); return s, np.convolve(e, k, "same")[12:-12]


class Breakers:
    def __init__(self, col, near, at, laps, step, seed=8):
        self.n = n = int(L.LENGTH / 1.6); self.at = at; self.s, self.w = waterline(near, at, n)
        # noise that repeats with the lap: sampled on a circle
        a = self.s / L.LENGTH * 2 * math.pi; R = L.LENGTH / (2 * math.pi)
        self.nz = [fbm(R * np.cos(a) / q + 7.3 * i, R * np.sin(a) / q - 3.1 * i, 4, seed=seed + i) for i, q in enumerate([150, 60, 24, 9] * 5)]
        F = []
        for k in range(SETS):
            for i in range(n):
                o = (k * (n + 1) + i) * NC; F += [(o + j, o + j + 1, o + j + 1 + NC, o + j + NC) for j in range(NC - 1)]
        self.me = me = bpy.data.meshes.new("P992_Ice_Surf"); v, fo = self.points(0.0); me.from_pydata(v.tolist(), [], F); me.polygons.foreach_set("use_smooth", np.ones(len(F), bool))
        me.attributes.new("foam", "FLOAT", "POINT"); uv = me.attributes.new("sv", "FLOAT_VECTOR", "POINT"); self.uv = uv.name
        m = bpy.data.materials.new("P992_Ice_Surf"); m.use_nodes = True; t = m.node_tree; N = Nodes(t); b = t.nodes["Principled BSDF"]
        at_ = lambda q, o: N.new("Attribute", o, props=dict(attribute_name=q)); vec = at_("sv", 1)
        n1 = N.new("TexNoise", 0, Vector=vec, Scale=.8, Detail=8.0, Roughness=.72); n2 = N.new("TexVoronoi", 0, props=dict(feature="DISTANCE_TO_EDGE"), Vector=vec, Scale=2.3)
        lace = N.m("ADD", N.m("ADD", N.m("MULTIPLY", n1, 1.7), -.35), N.m("MULTIPLY", N.step(.16, .0, n2), .16)); f = at_("foam", 2)
        al = N.step(.0, .11, N.m("SUBTRACT", N.m("ADD", lace, N.m("MULTIPLY", f, .95)), 1.0))
        t.links.new(al, b.inputs["Alpha"]); b.inputs["Base Color"].default_value = (.80, .83, .85, 1); b.inputs["Roughness"].default_value = .85
        t.links.new(N.new("Bump", 0, Height=n1, Distance=.25, Strength=.7), b.inputs["Normal"]); b.inputs["Subsurface Weight"].default_value = 0
        me.materials.append(m); self.ob = bpy.data.objects.new("P992_Ice_Surf", me); col.objects.link(self.ob); self.update(0.0)
        for k in laps:
            c = bpy.data.objects.new(f"P992_Ice_Surf_l{k}", me); c.location = step * k; col.objects.link(c)

    def points(self, t):
        V, A = [], []
        for k in range(SETS):
            # each front belongs to one of 5 waves in the minute, so its shape is its own yet returns after 60 s
            life = (t / PERIOD + k * .27) % 1.0; idx = int((t / PERIOD + k * .27) // 1) % 5
            g = self.nz[4 * idx:4 * idx + 4]; g = [np.roll(q[:-1], 131 * k) for q in g]; g = [np.r_[q, q[:1]] for q in g]
            d = REACH * (1 - life) ** 1.25 - 5.0 * math.sin(math.pi * min(1, life * 1.02)) * life + 13 * g[0] + 5 * g[1] + 1.6 * g[2]      # front to sea of the waterline
            grow = smooth(0, .3, life) * smooth(1, .86, life); size = np.clip(.62 + 1.1 * g[1] + .5 * g[0], .12, 1.25); br = smooth(.04, .26, life + .33 * g[0])
            h = 1.5 * size * grow * smooth(1.0, .45, life)
            # section from the foot of the front back over the crest into the trailing foam
            x = np.array([-1.4, -.9, -.35, .0, .35, .8, 1.5, 2.6, 4.2, 6.5, 9.5, 13, 17, 22]); y = np.array([.0, .16, .62, .95, 1.0, .86, .60, .36, .20, .10, .05, .03, .02, .0])
            fo = np.array([.0, .78, .95, 1.0, .98, .80, .60, .50, .43, .37, .31, .24, .14, .0])
            off = d[:, None] + x[None] * (.8 + .5 * size[:, None]); u = self.w[:, None] + off
            P = self.at(np.repeat(self.s, NC), u.ravel()); P[:, 2] = L.SEA + .05 + (h[:, None] * y[None]).ravel() + .015 * k + .10 * np.clip(-off.ravel(), 0, 8)
            V.append(P); A.append(((br * grow * np.clip(.62 + .9 * size, 0, 1.15))[:, None] * fo[None]).ravel())
        return np.concatenate(V), np.concatenate(A)

    def update(self, t):
        v, fo = self.points(t); self.me.vertices.foreach_set("co", v.astype("f").ravel()); self.me.attributes["foam"].data.foreach_set("value", fo.astype("f"))
        # foam pattern rides with the water: metres along the shore (closed over the lap) and back from the front
        n = (self.n + 1); a = np.repeat(self.s / L.LENGTH * 2 * np.pi, NC); R = L.LENGTH / (2 * np.pi); x = np.tile(np.array([0, .5, 1.0, 1.4, 1.8, 2.3, 3, 4.1, 5.7, 8, 11, 14.5, 18.5, 23.5]), n)
        w = np.concatenate([np.c_[(R + x) * np.cos(a) + 31 * k, (R + x) * np.sin(a), np.full(len(a), 7.7 * (int((t / PERIOD + k * .27) // 1) % 5))] for k in range(SETS)])
        self.me.attributes[self.uv].data.foreach_set("vector", w.astype("f").ravel()); self.me.update()
