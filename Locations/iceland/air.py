"""What moves in the air of the Iceland lap: steam, fog banks and a flock of gulls. One wind drives all of them. Everything closes over 60 s."""
import math

import bpy
import numpy as np

WIND = np.array([-.93, .37]) * 7.0          # m/s, towards; from the sea across the road and slightly ahead
T = 60.0


class Nodes:
    def __init__(self, tree):
        self.t = tree

    def new(self, kind, out=0, props=None, **ins):
        n = self.t.nodes.new("ShaderNode" + kind)
        for k, v in (props or {}).items():
            setattr(n, k, v)
        for k, v in ins.items():
            s = n.inputs[int(k[1:])] if k[0] == "i" and k[1:].isdigit() else n.inputs[k.replace("_", " ")]
            if isinstance(v, bpy.types.NodeSocket):
                self.t.links.new(v, s)
            else:
                s.default_value = v
        return n.outputs[out]

    def m(self, op, *a, clamp=False):
        return self.new("Math", props=dict(operation=op, use_clamp=clamp), **{f"i{i}": v for i, v in enumerate(a)})

    def step(self, a, b, x):
        return self.new("MapRange", props=dict(interpolation_type="SMOOTHSTEP"), i0=x, i1=a, i2=b)


def vapour_material(name, colour, kind, seed=0.0):
    """Thin vapour on a card. UV: x across (0..1), y up (0..1). `kind` steam: a leaning, widening column; bank: a low layer with a torn top.
    The pattern scrolls along the wind; two copies half a period apart cross-fade, so 60 s closes exactly."""
    mt = bpy.data.materials.new(name); mt.use_nodes = True; t = mt.node_tree; t.nodes.clear(); N = Nodes(t)
    clock = N.new("Value"); clock.node.name = "Clock"                       # 0..1 over the loop
    uv = N.new("TexCoord", 2); sx = N.new("SeparateXYZ", 0, i0=uv); x, y = sx.node.outputs[0], sx.node.outputs[1]
    rnd = N.new("ObjectInfo", 0); rnd = rnd.node.outputs["Random"]
    layers, w = [], []
    cyc = 5.0 if kind == "steam" else 2.0
    for h in (0.0, .5):
        f = N.m("FRACT", N.m("ADD", N.m("MULTIPLY", clock, cyc), h)); g = N.m("SUBTRACT", f, .5)
        cell = N.m("MULTIPLY", N.m("ADD", N.m("FLOOR", N.m("ADD", N.m("MULTIPLY", clock, cyc), h)), 0.0), 0.0)
        if kind == "steam":
            px = N.m("SUBTRACT", N.m("MULTIPLY", x, 2.6), N.m("MULTIPLY", g, .5)); py = N.m("SUBTRACT", N.m("MULTIPLY", y, 3.4), N.m("MULTIPLY", g, 1.7))
        else:
            px = N.m("SUBTRACT", N.m("MULTIPLY", x, 9.0), N.m("MULTIPLY", g, -1.1)); py = N.m("MULTIPLY", y, 1.5)
        v = N.new("CombineXYZ", 0, i0=px, i1=py, i2=N.m("ADD", N.m("MULTIPLY", rnd, 37.0), h * 9 + seed))
        layers.append(N.new("TexNoise", 0, Vector=v, Scale=1.7, Detail=6.0, Roughness=.58, Distortion=.35))
        w.append(N.step(.0, .42, N.m("SUBTRACT", .5, N.m("ABSOLUTE", g))))
    n = N.m("DIVIDE", N.m("ADD", N.m("MULTIPLY", layers[0], w[0]), N.m("MULTIPLY", layers[1], w[1])), N.m("ADD", w[0], w[1]))
    if kind == "steam":
        # the column leaves the vent near x = .80 and bends down the wind (to the left on the card)
        mid = N.m("SUBTRACT", .84, N.m("MULTIPLY", N.m("POWER", y, 1.35), .56)); half = N.m("ADD", .03, N.m("MULTIPLY", N.m("POWER", y, .8), .30))
        d = N.m("ABSOLUTE", N.m("DIVIDE", N.m("SUBTRACT", x, mid), half))
        body = N.m("SUBTRACT", N.m("SUBTRACT", 1.18, d), N.m("MULTIPLY", N.m("SUBTRACT", 1.0, n), 1.35))
        a = N.m("MULTIPLY", N.step(-.12, .62, body), N.m("MULTIPLY", N.step(1.0, .30, y), N.step(.0, .02, y)))
        a = N.m("MULTIPLY", a, .88)
    else:
        top = N.m("ADD", N.m("MULTIPLY", n, 1.5), -.05)
        a = N.m("MULTIPLY", N.step(.0, .5, N.m("SUBTRACT", top, y)), N.m("MULTIPLY", N.step(0, .16, x), N.step(1, .84, x)))
        a = N.m("MULTIPLY", N.m("MULTIPLY", a, N.step(0, .12, y)), .72)
    em = N.new("Emission", 0, Color=(*colour, 1), Strength=1.0); tr = N.new("BsdfTransparent", 0)
    out = N.new("MixShader", 0, i0=a, i1=tr, i2=em)
    o = t.nodes.new("ShaderNodeOutputMaterial"); t.links.new(out, o.inputs[0])
    return mt


def card(name, col, mat, w, h, at, yaw):
    me = bpy.data.meshes.get(f"{name}_mesh_{w}_{h}")
    if me is None:
        me = bpy.data.meshes.new(f"{name}_mesh_{w}_{h}")
        me.from_pydata([(-w / 2, 0, 0), (w / 2, 0, 0), (w / 2, 0, h), (-w / 2, 0, h)], [], [(0, 1, 2, 3)])
        uv = me.uv_layers.new(name="UVMap")
        for i, q in enumerate(((0, 0), (1, 0), (1, 1), (0, 1))):
            uv.data[i].uv = q
        me.materials.append(mat)
    o = bpy.data.objects.new(name, me); col.objects.link(o); o.location = at; o.rotation_euler[2] = yaw
    for k in ("visible_shadow", "visible_diffuse"):
        setattr(o, k, False)
    return o


# ---------------------------------------------------------------- gulls
def _wing(side, flap, span=.62):
    """Inner and outer panels of one wing, leading and trailing edges; flap in radians. Large gull, 1.35 m across."""
    a, b = flap, flap * .55 - .22 - .25 * abs(flap); c, s = math.cos, math.sin
    j = np.array([side * .30 * c(a), .03, .30 * s(a)]); tip = j + [side * .40 * c(b), -.13, .40 * s(b)]
    r0, r1 = np.array([side * .045, .13, .02]), np.array([side * .045, -.10, .015])
    return np.array([r0, r1, j + [0, .10, 0], j + [0, -.11, -.005], tip + [0, .03, 0], tip + [0, -.035, 0]])


BODY = np.array([(0, .33, 0), (.05, .22, .01), (0, .22, .065), (-.05, .22, .01), (0, .22, -.04), (.075, .02, 0), (0, .02, .075), (-.075, .02, 0), (0, .02, -.07),
                 (.02, -.2, .01), (0, -.2, .03), (-.02, -.2, .01), (0, -.2, -.01), (.075, -.36, .01), (-.075, -.36, .01)])
BFACE = [(0, 1, 2), (0, 2, 3), (0, 3, 4), (0, 4, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 8, 4), (4, 8, 5, 1), (5, 9, 10, 6), (6, 10, 11, 7), (7, 11, 12, 8), (8, 12, 9, 5), (9, 13, 14, 11), (9, 11, 14, 13)]
WFACE = [(0, 2, 3, 1), (2, 4, 5, 3)]


class Flock:
    """Gulls that work along the surf at the car's average pace, so the flock keeps station ahead of the camera and closes after one lap."""

    def __init__(self, col, path, n=17, seed=5, lap=890.0):
        """path(s, u) -> xyz arrays on the shore frame. lap: metres flown in 60 s."""
        r = np.random.default_rng(seed); self.n, self.path, self.lap = n, path, lap
        self.ds = np.r_[r.uniform(68, 140, n - 5), r.uniform(44, 64, 5)]; self.u = np.r_[r.uniform(0, 34, n - 5), r.uniform(-4, 8, 5)]; self.h = r.uniform(7, 20, n)
        self.ph = r.uniform(0, 2 * math.pi, (n, 6)); self.k = r.integers(1, 4, (n, 3)); self.rate = r.integers(150, 185, n)
        self.size = r.uniform(1.15, 1.4, n); self.glide = r.integers(4, 8, n)
        F = []
        for i in range(n):
            o = i * (len(BODY) + 12); F += [tuple(q + o for q in f) for f in BFACE]
            for w in (0, 1):
                F += [tuple(q + o + len(BODY) + 6 * w for q in (f if w else f[::-1])) for f in WFACE]
        self.me = bpy.data.meshes.new("P992_Ice_Gulls"); v, _ = self.points(0.0); self.me.from_pydata(v.tolist(), [], F); self.me.update()
        at = self.me.attributes.new("tone", "FLOAT", "POINT"); one = np.r_[np.ones(len(BODY)), [.55, .55, .5, .5, .06, .06] * 2]; at.data.foreach_set("value", np.tile(one, n).astype("f"))
        m = bpy.data.materials.new("P992_Ice_Gull"); m.use_nodes = True; N = Nodes(m.node_tree); b = m.node_tree.nodes["Principled BSDF"]
        tone = N.new("Attribute", 2, props=dict(attribute_name="tone")); c = N.new("CombineColor", 0, i0=tone, i1=tone, i2=tone)
        m.node_tree.links.new(N.new("MixRGB", 0, props=dict(blend_type="MULTIPLY"), i0=1.0, i1=c, i2=(.60, .61, .63, 1)), b.inputs["Base Color"]); b.inputs["Roughness"].default_value = .7
        self.me.materials.append(m); self.ob = bpy.data.objects.new("P992_Ice_Gulls", self.me); col.objects.link(self.ob)

    def points(self, t):
        """World vertices at loop time t, relative to the flock's reference point (returned second)."""
        w = 2 * math.pi * t / T; out = []; ref = self.path(np.array([self.lap * t / T + 120]), np.array([35.0]))[0]
        for i in range(self.n):
            p, k = self.ph[i], self.k[i]
            def at(tt):
                q = 2 * math.pi * tt / T
                s = self.lap * tt / T + self.ds[i] + 9 * math.sin(k[0] * q + p[0]) + 3 * math.sin((k[0] + 3) * q + p[4]); u = self.u[i] + 5 * math.sin(k[1] * q + p[1])
                return s, u, self.h[i] + 2.6 * math.sin((k[2] + 2) * q + p[2])
            s0, u0, h0 = at(t); s1, u1, h1 = at(t + .2)
            a, b = self.path(np.array([s0, s1]), np.array([u0, u1])); a = a + [0, 0, h0]; b = b + [0, 0, h1]
            v = (b - a) / .2 - [*WIND, 0]                                     # nose along the airspeed: the birds crab into the wind
            yaw = math.atan2(-v[0], v[1]); pitch = math.atan2(v[2], math.hypot(v[0], v[1])); bank = .30 * math.sin(k[1] * w + p[3])
            beat = max(0.0, math.sin(self.glide[i] * w + p[5]) + .55) / 1.55
            flap = .16 + .62 * min(1, beat * 1.6) * math.sin(self.rate[i] * w + p[0])
            L = np.r_[BODY, _wing(-1, flap), _wing(1, flap)] * self.size[i]
            cb, sb = math.cos(bank), math.sin(bank); L = np.c_[L[:, 0] * cb + L[:, 2] * sb, L[:, 1], -L[:, 0] * sb + L[:, 2] * cb]
            cp, sp = math.cos(pitch), math.sin(pitch); L = np.c_[L[:, 0], L[:, 1] * cp - L[:, 2] * sp, L[:, 1] * sp + L[:, 2] * cp]
            cy, sy = math.cos(yaw), math.sin(yaw); out.append(np.c_[L[:, 0] * cy - L[:, 1] * sy, L[:, 0] * sy + L[:, 1] * cy, L[:, 2]] + a - ref)
        return np.concatenate(out), ref

    def update(self, frame, t):
        """Shape at the instant; travel as keys on both sides of the shutter so the blur is relative to the moving camera."""
        v, _ = self.points(t); self.me.vertices.foreach_set("co", v.astype("f").ravel()); self.me.update()
        self.ob.animation_data_clear()
        for d in (-1, 0, 1):
            self.ob.location = self.points(t + d / 30)[1]; self.ob.keyframe_insert("location", frame=frame + d)
        for c in self.ob.animation_data.action.layers[0].strips[0].channelbags[0].fcurves:
            for k in c.keyframe_points:
                k.interpolation = "LINEAR"
