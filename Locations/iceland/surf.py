"""The black shore: swells that stand up, break and run in as white water, wash that slides up the sand and drains back leaving foam
lines, a wet mirror strip, and spray thrown up at the sea stacks. Everything closes over 60 s and over the lap."""
import math

import bpy
import numpy as np

import air
import layout as L
from air import Nodes
from terrain_core import fbm, smooth

SETS, PERIOD = 5, 12.0             # waves under way at once; seconds from one landing to the next (divides 60)
TRAVEL = PERIOD * 2.6              # seconds from first rise to the end of the run
REACH = 96.0                       # m to sea of the waterline where a swell starts to stand up
X = np.array([-3.2, -2.2, -1.4, -.8, -.35, -.05, .12, .3, .6, 1.0, 1.6, 2.4, 3.6, 5.2, 7.5, 10.5, 14, 18, 23, 29])      # section, m: front (shoreward) to back
NC, NW = len(X), 46


def waterline(near, at, n):
    """Offset of the sea's edge from the road, by station: the first crossing of sea level seen from the sea."""
    s = np.arange(n + 1) * (L.LENGTH / n); u = np.arange(22, 240, 2.0); P = at(np.repeat(s, len(u)), np.tile(u, n + 1))
    z = near.ground(P[:, 0], P[:, 1]).reshape(n + 1, len(u)); wet = z < .1
    dry = len(u) - 1 - np.argmax(~wet[:, ::-1], axis=1); w = u[np.minimum(dry + 1, len(u) - 1)]
    w[-1] = w[0]; e = np.r_[w[-13:-1], w, w[1:13]]; k = np.hanning(15); k /= k.sum(); return s, np.convolve(e, k, "same")[12:-12]


def _foam(N, vec, f):
    """Coverage of foam 0..1: solid where young, then torn into lace, then streaks."""
    warp = N.new("TexNoise", 1, Vector=vec, Scale=.55, Detail=3.0); v = N.new("VectorMath", 0, props=dict(operation="MULTIPLY_ADD"), i0=warp, i1=(1.5, 1.5, 0), i2=vec)
    n1 = N.new("TexNoise", 0, Vector=vec, Scale=.85, Detail=9.0, Roughness=.72); a = N.new("TexVoronoi", 0, props=dict(feature="DISTANCE_TO_EDGE"), Vector=v, Scale=.9); b = N.new("TexVoronoi", 0, props=dict(feature="DISTANCE_TO_EDGE"), Vector=v, Scale=2.7)
    lace = N.m("ADD", N.m("MULTIPLY", N.step(.16, .0, a), .30), N.m("MULTIPLY", N.step(.18, .0, b), .20)); h = N.m("ADD", N.m("ADD", N.m("MULTIPLY", n1, 1.35), -.36), lace)
    return N.step(.0, .22, N.m("SUBTRACT", N.m("ADD", h, N.m("MULTIPLY", f, .98)), 1.0)), n1


class Breakers:
    def __init__(self, col, near, at, laps, step, seed=8):
        self.n = n = int(L.LENGTH / 1.3); self.at = at; self.s, self.w = waterline(near, at, n); m = n + 1
        # noise that repeats with the lap: sampled on a circle
        a = self.a = self.s / L.LENGTH * 2 * math.pi; R = self.R = L.LENGTH / (2 * math.pi)
        self.nz = [fbm(R * np.cos(a) / q + 7.3 * i, R * np.sin(a) / q - 3.1 * i, 4, seed=seed + i) for i, q in enumerate([150, 55, 21, 7] * 5)]; self.chop = [fbm(R * np.cos(a) / q + 5.1 * i, R * np.sin(a) / q + 2.7 * i, 3, seed=seed + 50 + i) for i, q in enumerate([2.6, 3.4, 4.6])]
        quads = lambda rows, cols, o: (o + (np.arange(rows - 1)[:, None] * cols + np.arange(cols - 1)).ravel()[:, None] + np.array([0, 1, cols + 1, cols]))
        # wash grid: from the last white water to the top of the run-up, lying on the sand
        self.xw = np.linspace(-13.5, 11.0, NW); U = self.w[:, None] - self.xw[None]; P = at(np.repeat(self.s, NW), U.ravel()); g = near.height(P[:, 0], P[:, 1]).reshape(m, NW); g = (g + np.roll(g, 1, 1) + np.roll(g, -1, 1)) / 3; self.P, self.g = P, g
        self.waves = self._object(col, "P992_Ice_Surf", np.concatenate([quads(m, NC, k * m * NC) for k in range(SETS)]), SETS * m * NC, self._water()); self.wash = self._object(col, "P992_Ice_Wash", quads(m, NW, 0)[:, ::-1], m * NW, self._sheet())
        c = self._coords(np.tile(self.xw, m), np.repeat(a, NW), 50.0); self.wash.data.attributes["sv"].data.foreach_set("vector", c.astype("f").ravel()); self.ob = self.waves; self.update(0.0)
        for k in laps:
            for o in (self.waves, self.wash):
                c = bpy.data.objects.new(f"{o.name}_l{k}", o.data); c.location = step * k; col.objects.link(c)

    def _object(self, col, name, F, nv, mat):
        me = bpy.data.meshes.new(name); me.from_pydata(np.zeros((nv, 3)).tolist(), [], F.tolist()); me.polygons.foreach_set("use_smooth", np.ones(len(F), bool)); me.attributes.new("foam", "FLOAT", "POINT"); me.attributes.new("body", "FLOAT", "POINT"); me.attributes.new("sv", "FLOAT_VECTOR", "POINT")
        me.materials.append(mat); o = bpy.data.objects.new(name, me); col.objects.link(o); return o

    def _coords(self, x, a, z):
        return np.c_[(self.R + x) * np.cos(a), (self.R + x) * np.sin(a), np.full(len(a), z) if np.ndim(z) == 0 else z]

    def _base(self, name):
        m = bpy.data.materials.new(name); m.use_nodes = True; t = m.node_tree; N = Nodes(t); at_ = lambda q, o: N.new("Attribute", o, props=dict(attribute_name=q)); return m, t, N, t.nodes["Principled BSDF"], at_("sv", 1), at_("foam", 2), at_("body", 2)

    def _water(self):
        m, t, N, b, vec, f, body = self._base("P992_Ice_Surf"); fo, n1 = _foam(N, vec, f); mix = lambda k, a, c: N.new("MixRGB", 0, i0=k, i1=a, i2=c); z = N.new("SeparateXYZ", 2, i0=N.new("TexCoord", 3))
        c = mix(N.step(.3, 1.9, z), (.030, .052, .056, 1), (.085, .150, .140, 1)); t.links.new(mix(fo, c, (.78, .81, .83, 1)), b.inputs["Base Color"])      # thin crests let green light through
        t.links.new(N.m("ADD", .10, N.m("MULTIPLY", fo, .75)), b.inputs["Roughness"]); b.inputs["IOR"].default_value = 1.333; t.links.new(N.m("MAXIMUM", fo, body), b.inputs["Alpha"])
        rip = N.new("TexNoise", 0, Vector=vec, Scale=1.9, Detail=5.0); h = N.m("ADD", N.m("MULTIPLY", rip, .35), N.m("MULTIPLY", N.m("MULTIPLY", n1, fo), 1.4)); t.links.new(N.new("Bump", 0, Height=h, Distance=.32, Strength=.8), b.inputs["Normal"]); return m

    def _sheet(self):
        """Wash: foam lace over a film of water; where it has drained the sand stays a mirror for a while."""
        m, t, N, b, vec, f, body = self._base("P992_Ice_Wash"); fo, n1 = _foam(N, vec, f); mix = lambda k, a, c: N.new("MixRGB", 0, i0=k, i1=a, i2=c); pat = N.new("TexNoise", 0, Vector=vec, Scale=.35, Detail=4.0)
        t.links.new(mix(fo, (.010, .011, .012, 1), (.76, .79, .81, 1)), b.inputs["Base Color"]); t.links.new(N.m("ADD", .035, N.m("MULTIPLY", fo, .8)), b.inputs["Roughness"]); b.inputs["IOR"].default_value = 1.333
        film = N.step(.0, .35, N.m("SUBTRACT", N.m("ADD", body, N.m("MULTIPLY", pat, .5)), .5)); t.links.new(N.m("MAXIMUM", fo, N.m("MULTIPLY", film, .93)), b.inputs["Alpha"])
        t.links.new(N.new("Bump", 0, Height=N.m("ADD", N.m("MULTIPLY", N.new("TexNoise", 0, Vector=vec, Scale=1.1, Detail=3.0), .12), N.m("MULTIPLY", fo, .5)), Distance=.05, Strength=.6), b.inputs["Normal"]); return m

    def shapes(self, idx, k):
        g = [np.roll(q[:-1], 131 * k) for q in self.nz[4 * idx:4 * idx + 4]]; return [np.r_[q, q[:1]] for q in g]

    def points(self, t):
        m = self.n + 1; V, A, B, C = [], [], [], []; self.wet = np.full((m, NW), 0.0); self.fo = np.zeros((m, NW))
        for k in range(SETS):
            # five waves make up the minute, one landing every PERIOD; each has its own shape and returns after 60 s
            age = (t - k * PERIOD) % (SETS * PERIOD); idx = k; g = self.shapes(idx, k); q = age / TRAVEL
            life = np.clip(q + .07 * g[0], 0, 1.4); lf = np.minimum(life, 1)
            d = REACH * (1 - lf) ** 1.12 + 7 * g[0] * (1 - lf) + 2.2 * g[1] + .9 * g[2] + .55 * g[3] - 2.0          # front to sea of the waterline
            size = 1.25 * smooth(-.30, .55, 1.15 * g[1] + .75 * g[2] + .4 * g[0] + .10) + .03; start = .17 - .10 * g[1] - .06 * g[2]; br = smooth(start, start + .16, lf)      # breaks first where the bank is shallow, then peels along
            h = size * (.25 + 1.05 * smooth(.04, .34, lf)) * smooth(0, .12, lf) * (1 - .50 * br) * (1 - .90 * smooth(.40, .82, lf)) * smooth(1.0, .95, lf); st = (.25 * smooth(.05, .30, lf) + .75 * smooth(start - .06, start + .04, lf)) * (1 - .55 * smooth(.6, .9, lf))
            # unbroken: a rounded swell that steepens in front; broken: a tumbling front with a long low back
            fr = np.where(X[None] < 0, np.exp(-(X[None] / (2.6 - 2.05 * st + 1.3 * br)[:, None]) ** 2 * 1.2), np.exp(-(X[None] / (4.6 - 1.7 * st)[:, None]) ** 1.5)); rough = (.05 + .16 * g[3] + .10 * g[2])[:, None] * br[:, None] * (np.abs(X)[None] < 5)
            lump = 1 + br[:, None] * (.95 * np.stack([np.roll(self.chop[j % 3][:-1], 37 * j + int(age * 1.5)) for j in range(NC)], 1)[np.r_[0:m - 1, 0]]); h = h * (.42 + .58 * smooth(start - .10, start + .05, lf)); y = h[:, None] * np.maximum(fr * np.clip(lump, .15, 2.0) + rough, 0); over = -(.55 * h * st * (1 - .6 * br))[:, None] * smooth(.72, 1.0, fr)                                         # crest leans over the front
            off = d[:, None] + X[None] + over; u = self.w[:, None] + off; P = self.at(np.repeat(self.s, NC), u.ravel()); ends = smooth(0, .12, np.minimum(np.arange(NC), NC - 1 - np.arange(NC)) / NC)[None]
            P[:, 2] = L.SEA + .06 + y.ravel() - .30 * (1 - ends).repeat(m, 0).ravel() + .09 * np.clip(-off.ravel(), 0, 14); V.append(P)
            tail = np.exp(-np.maximum(X, 0)[None] / (3 + 26 * smooth(start, .95, lf))[:, None]); lip = smooth(start - .10, start + .02, lf)[:, None] * np.exp(-(X[None] / .5) ** 2); fo = np.maximum(br[:, None] * np.where(X[None] < 0, 2.3 * smooth(-3.1, -2.0, X)[None], np.maximum(.10 + .70 * tail ** 1.5, 2.0 * np.exp(-X / 1.6))), .85 * lip) * smooth(1.0, .96, lf)[:, None]
            A.append((fo * np.clip(.45 + .75 * size, 0, 1.15)[:, None] * smooth(0, .10, ends)).ravel()); B.append((ends * smooth(.05, .2, lf)[:, None] * smooth(1.0, .93, lf)[:, None]).ravel()); C.append(self._coords(np.tile(X, m) - (age * .35), np.repeat(self.a, NC), 11.0 * idx))
            # wash: arrives as the white water dies, slides up, hangs, drains
            for lag in (0, SETS * PERIOD):
                a2 = (age + lag) / TRAVEL + .07 * g[0] - .93; p = a2 * TRAVEL / 9.0; top = np.clip(5.6 + 3.8 * g[1] + 1.6 * g[2] + .7 * g[3], 1.5, 10.5); run = -8 + (top + 8) * np.where(p < .42, np.sin(np.clip(p / .42, 0, 1) * math.pi / 2), 1 - smooth(.5, 1.25, p)); on = smooth(0, .06, p) * smooth(1.35, 1.1, p)
                e = run[:, None] - self.xw[None]; young = smooth(1.1, .2, p)[:, None]; edge = np.exp(-(np.maximum(e, 0) / (.55 + 1.2 * np.clip(p, 0, 1))[:, None]) ** 2) * (e > -.12); left = np.exp(-((top[:, None] - self.xw[None]) / .22) ** 2) * smooth(.4, .5, p)[:, None] * smooth(3.4, 1.4, p)[:, None]
                self.fo = np.maximum(self.fo, np.maximum(on[:, None] * (e > -.12) * np.maximum(.92 * edge, .40 * young + .04), .50 * left * (p > 0)[:, None]))
                self.wet = np.maximum(self.wet, np.where(self.xw[None] < top[:, None] + .1, (p > 0)[:, None] * np.where(self.xw[None] < run[:, None], 1.0, np.clip(1.0 - .16 * np.maximum(p - .4, 0)[:, None] - .035 * self.xw[None], 0, 1)), 0))
        return np.concatenate(V), np.concatenate(A), np.concatenate(B), np.concatenate(C)

    def update(self, t):
        v, fo, bo, c = self.points(t % 60.0); put = lambda o, k, a, w="value": o.data.attributes[k].data.foreach_set(w, a.astype("f").ravel()); self.waves.data.vertices.foreach_set("co", v.astype("f").ravel()); put(self.waves, "foam", fo); put(self.waves, "body", bo); put(self.waves, "sv", c, "vector"); self.waves.data.update()
        fade = smooth(0, 3, self.xw + 13.5)[None]; z = np.maximum(self.g + .012 + .05 * self.wet * (self.fo > .02), L.SEA + .03); w = self.P.copy(); w[:, 2] = z.ravel(); self.wash.data.vertices.foreach_set("co", w.astype("f").ravel()); put(self.wash, "foam", self.fo * fade); put(self.wash, "body", np.maximum(self.wet, smooth(1.0, -1.0, self.xw)[None]) * fade); self.wash.data.update()


class Bursts:
    """Spray at the foot of the stacks: each swell throws up a plume that falls back down the wind."""

    def __init__(self, col, spots, yaw, lap):
        """spots: (xyz of the foot, height m, delay s)."""
        self.items = []
        for i, (p, h, lag) in enumerate(spots):
            m = bpy.data.materials.new(f"P992_Ice_Burst{i}"); m.use_nodes = True; t = m.node_tree; t.nodes.clear(); N = Nodes(t); q = N.new("Value"); q.node.name = "Age"; uv = N.new("SeparateXYZ", 0, i0=N.new("TexCoord", 2)); x, y = uv.node.outputs[0], uv.node.outputs[1]
            rise = N.m("MULTIPLY", N.m("MULTIPLY", q, N.m("SUBTRACT", 1.0, q)), 3.7); px = N.m("ADD", N.m("SUBTRACT", x, .62), N.m("MULTIPLY", N.m("MULTIPLY", q, y), .42))                                    # leans to the left of the card, with the wind
            n = N.new("TexNoise", 0, Vector=N.new("CombineXYZ", 0, i0=N.m("MULTIPLY", px, 5.0), i1=N.m("SUBTRACT", N.m("MULTIPLY", y, 3.2), N.m("MULTIPLY", rise, 2.2)), i2=N.m("ADD", N.m("MULTIPLY", q, .8), 5.0 * i)), Scale=1.6, Detail=8.0, Roughness=.68)
            top = N.m("MULTIPLY", rise, N.m("SUBTRACT", 1.0, N.m("MULTIPLY", N.m("POWER", N.m("ABSOLUTE", N.m("MULTIPLY", px, 1.9)), 1.6), .9))); a = N.step(.0, .45, N.m("ADD", N.m("SUBTRACT", top, y), N.m("MULTIPLY", N.m("SUBTRACT", n, .56), 1.7)))
            a = N.m("MULTIPLY", N.m("MULTIPLY", a, N.step(.0, .10, q)), N.m("MULTIPLY", N.step(1.0, .55, q), .85)); a = N.m("MULTIPLY", a, N.m("MULTIPLY", N.step(0, .12, x), N.step(1, .88, x)))
            out = t.nodes.new("ShaderNodeOutputMaterial"); t.links.new(N.new("MixShader", 0, i0=a, i1=N.new("BsdfTransparent", 0), i2=N.new("Emission", 0, Color=(.62, .57, .58, 1), Strength=.9)), out.inputs[0]); o = air.card(f"P992_Ice_Burst{i}", col, m, h * 2.6, h * 1.25, p, yaw); self.items.append((m, o, lag)); lap(o)

    def update(self, t):
        for m, o, lag in self.items:
            q = ((t - lag) % PERIOD) / 4.2; m.node_tree.nodes["Age"].outputs[0].default_value = min(q, 1.0)
