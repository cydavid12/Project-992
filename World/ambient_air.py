"""Air and light: haze layers, sun shafts, mirage, cloud shadows, motes and ice crystals, smoke, steam, breath, insects. See AMBIENT_API.md."""
import math
import numpy as np
from ambient_core import *                                     # noqa: F401,F403
from ambient_core import Dyn, Fixed, Swarm
from ambient import effect


def _world(t):
    return t.nodes.new("ShaderNodeNewGeometry").outputs["Position"]


@effect("haze", "air")
class Haze:
    """Broken sheets of thin haze standing round `centre`: rings of (radius, base z, height, density 0..1)."""

    def __init__(self, A, centre, rings, color=(.6, .7, .85), arc=(0, TAU), cell=90., gap=.42):
        from nodes import S, xyz
        self.A, self.mats, self.obs = A, [], []
        for i, (r, z, h, dens) in enumerate(rings):
            m, t = material("Haze", True); a = np.linspace(*arc, 97); V = np.stack([np.stack([centre[0] + r * np.cos(a), centre[1] + r * np.sin(a), 0 * a + z + q * h], -1) for q in (0, 1)], 1).reshape(-1, 3)
            u = np.stack([np.repeat(np.linspace(0, 1, 97), 2), np.tile([0., 1.], 97)], 1); ux, uy, _ = xyz(t, t.nodes.new("ShaderNodeUVMap").outputs[0])
            n = drift(t, _world(t), 1 / cell, 4., .55, (1., 1., 3.2)); edge = uy.smooth(0, .22) * (1.0 - uy.smooth(.35, 1.)) * (ux.smooth(0, .06) * (1.0 - ux.smooth(.94, 1.)) if arc[1] - arc[0] < 6.2 else 1.0)
            surface(t, node(t, "ShaderNodeEmission", (0, color), (1, 1.)).outputs[0], (n.smooth(gap, gap + .30) * edge * dens).sat())
            f = Fixed("Haze", V, grid(97, 2), A.col, [m], A.copies, uv=u); [only_camera(o) for o in f.obs]; self.obs += f.obs; self.mats.append(m)

    def pose(self, t):
        for m in self.mats: flow(m, t, self.A.air[:2])


@effect("shafts", "air")
class Shafts:
    """Beams of low sun. at = where each beam meets the ground; they lean towards the sun and turn round their axis to face the camera."""

    def __init__(self, A, at, length=26., width=1.5, strength=.10, color=(1., .80, .55), seed=0):
        from nodes import xyz
        g = rng(seed, 31); self.A, self.p, self.w = A, np.atleast_2d(np.asarray(at, float)), None; n = len(self.p); self.w = width * g.uniform(.5, 1.6, n); self.l = length * g.uniform(.7, 1.15, n); self.s = np.asarray(A.sun, float)
        m, t = material("Shaft", True); ux, uy, _ = xyz(t, t.nodes.new("ShaderNodeUVMap").outputs[0]); q = attr(t, "seed")[0]; k = drift(t, _world(t), .35, 3., .6); x = (ux - .5) * 2.0
        prof = (-(x * x) * 4.5).exp() * uy.smooth(0, .12) * (1.0 - uy.smooth(.45, 1.)) * (k.smooth(.2, .8) * .7 + .3) * (q * .7 + .3)
        add = node(t, "ShaderNodeAddShader", (0, node(t, "ShaderNodeEmission", (0, color), (1, prof * strength)).outputs[0]), (1, t.nodes.new("ShaderNodeBsdfTransparent").outputs[0])).outputs[0]; surface(t, add)
        F = np.arange(4 * n).reshape(-1, 4); self.d = Dyn("Shaft", self._v, F, A.col, [m], A.copies, uv=np.tile([(0, 0), (1, 0), (1, 1), (0, 1)], (n, 1)), seed=np.repeat(g.random(n), 4)); self.obs, self.mats = self.d.obs, [m]; [only_camera(o) for o in self.obs]

    def _v(self, t):
        c = self.A.eye(t) if self.A.eye else np.zeros(3); side = np.cross(self.s, self.p + self.s * 6 - c); side /= np.maximum(np.linalg.norm(side, axis=1, keepdims=True), 1e-6); w = side * self.w[:, None]; e = self.p + self.s * self.l[:, None]
        return np.stack([self.p - w, self.p + w, e + w * 1.25, e - w * 1.25], 1).reshape(-1, 3)

    def pose(self, t):
        self.d.pose(t); flow(self.mats[0], t, self.A.air[:2])


@effect("mirage", "air")
class Mirage:
    """Hot road: far asphalt mirrors the sky at a grazing angle (the 'water' that is never there). A clear sheet 2 cm over the road, invisible from nearby.
    The trembling of the air itself is `shimmer=` in Effects/camera_look.py."""

    def __init__(self, A, surf, s0, s1, u0, u1, angle=1.0, amount=.55, step=4.):
        from nodes import S, xyz
        s = np.arange(s0, s1 + .1, step); V = np.stack([[np.asarray(surf.point(float(a), u), float) + (0, 0, .02) for u in np.linspace(u0, u1, 7)] for a in s]).reshape(-1, 3)
        m, t = material("Mirage", True); g = t.nodes.new("ShaderNodeNewGeometry"); dot = S(t, node(t, "ShaderNodeVectorMath", (0, g.outputs["Incoming"]), (1, g.outputs["Normal"]), operation="DOT_PRODUCT").outputs["Value"]).abs()
        n = drift(t, _world(t), .22, 3., .6); a = math.radians(angle); near = S(t, t.nodes.new("ShaderNodeLightPath").outputs["Is Camera Ray"])
        surface(t, node(t, "ShaderNodeBsdfAnisotropic", (0, (1., 1., 1.)), ("Roughness", .10)).outputs[0], ((1.0 - (dot + (n - .5) * a * 1.1).smooth(a * .35, a)) * amount * near).sat())
        f = Fixed("Mirage", V, grid(len(s), 7), A.col, [m], A.copies); self.A, self.obs, self.mats = A, f.obs, [m]; [only_camera(o) for o in self.obs]

    def pose(self, t):
        flow(self.mats[0], t, (self.A.air[0] * .5, self.A.air[1] * .5))


@effect("cloud_shadows", "air")
class CloudShadows:
    """Shadows of drifting clouds over land, road and car: a high sheet that only shadow rays see."""

    def __init__(self, A, centre=(0, 0, 0), radius=2500., cover=.35, dark=.7, size=420., height=2600., speed=None, soft=.10):
        s = np.asarray(A.sun, float); assert s[2] > .04, "cloud shadows need the sun above the horizon"
        m, t = material("CloudShade", True); n = drift(t, _world(t), 1 / size, 4., .5); lo = .5 + (.5 - cover) * .42
        d = n.smooth(lo - soft / 2, lo + soft) * dark
        c = node(t, "ShaderNodeCombineColor", (0, 1.0 - d), (1, 1.0 - d * .985), (2, 1.0 - d * .96)).outputs[0]; surface(t, node(t, "ShaderNodeBsdfTransparent", (0, c)).outputs[0])
        k = np.asarray(centre, float) + s * height / s[2]; r = radius; V = [(k[0] + x * r, k[1] + y * r, centre[2] + height) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        f = Fixed("CloudShade", V, np.array([[0, 1, 2, 3]]), A.col, [m]); o = f.obs[0]; self.obs, self.mats = f.obs, [m]
        o.visible_camera = o.visible_glossy = False; only_camera(o, True); h = A.wind.heading; v = max(6., 2.2 * A.wind.speed) if speed is None else speed; self.v = (v * math.cos(h), v * math.sin(h))

    def pose(self, t):
        flow(self.mats[0], t, self.v)


class _Field:
    """Specks that fill the box around the camera. They stand in the world and wrap round; the box fits the lap, so the loop closes."""

    def __init__(self, A, name, n, box, size, mat, vel, wobble, colors=None, seed=0, shape=0):
        g = rng(seed, 41); st = np.asarray(A.track.step if A.track else (0, 0, 0), float); L = np.linalg.norm(st[:2]); self.A = A
        self.f = np.array([st[0] / L, st[1] / L, 0]) if L > 1 else np.array([0, 1., 0]); self.r = np.array([self.f[1], -self.f[0], 0]); b = np.array(box, float)
        if L > 1: b[1] = L / max(1, round(L / b[1]))
        self.b = b; w = np.asarray(vel, float); w = np.array([w @ self.r, w @ self.f, w[2]]); self.w = np.round(w * LOOP / b) * b / LOOP
        self.p0, self.ph = g.random((n, 3)) * b, g.random((n, 3)); self.s = size * g.lognormal(0, .4, n); self.wob, self.R = wobble, rot(g.normal(size=(n, 3)), g.uniform(0, TAU, n)); self.up = st[2] / L if L > 1 else 0.
        T = [ball(.5, 0)] if shape == 0 else [(np.array([(-.5, 0, 0), (-.25, .43, 0), (.25, .43, 0), (.5, 0, 0), (.25, -.43, 0), (-.25, -.43, 0)]), [(0, 1, 2, 3, 4, 5)])]
        self.spin = g.uniform(.3, 1.5, n) if shape else None; self.ax = g.normal(size=(n, 3)); self.d = Swarm(name, T, np.zeros(n, int), self.state, A.col, mat, colors); self.obs = self.d.obs; self.mats = [mat]

    def state(self, t):
        c = self.A.eye(t); q = np.array([c @ self.r, c @ self.f + self.b[1] * .42, c[2]]); p = self.p0 + self.w * t + self.wob * np.stack([wave(t, h, self.ph[:, i]) for i, h in enumerate((.31, .23, .27))], 1)
        d = (p - q + self.b / 2) % self.b - self.b / 2; e = np.min(.5 - np.abs(d) / self.b, 1); p = q + d; P = p[:, :1] * self.r + p[:, 1:2] * self.f; P[:, 2] = p[:, 2]
        near = smooth(.5, 1.4, np.linalg.norm(P - c, axis=1)); R = self.R if self.spin is None else rot(self.ax, TAU * (snap(self.spin) * t + self.ph[:, 0])); return P, R, self.s * smooth(0, .08, e) * near

    def pose(self, t):
        self.d.pose(t)


@effect("motes", "air")
class Motes(_Field):
    """Dust specks in low sun around the camera. They read when the car is slow or stands; at speed they become faint short lines."""

    def __init__(self, A, n=700, box=(9, 12, 4), size=.0022, glow=1., color=(1., .82, .6), seed=0):
        m, t = material("Mote")
        if t: surface(t, node(t, "ShaderNodeAddShader", (0, pbr(t, color, 1.)), (1, node(t, "ShaderNodeEmission", (0, color), (1, glow)).outputs[0])).outputs[0])
        super().__init__(A, "Motes", n, box, size, m, A.air * .25 + (0, 0, -.02), .12, seed=seed)


@effect("crystals", "air")
class Crystals(_Field):
    """Diamond dust: thin ice plates that turn as they sink and flash when one mirrors the sun. For clear, very cold air."""

    def __init__(self, A, n=2600, box=(16, 26, 7), size=.0045, seed=0):
        m, t = material("Crystal")
        if t: surface(t, pbr(t, (.9, .95, 1.), .18, Specular_IOR_Level=1., Coat_Weight=1.))
        super().__init__(A, "Crystals", n, box, size, m, A.air * .8 + (0, 0, -.45), .25, seed=seed, shape=1)


# ------------------------------------------------------------------ smoke, steam, breath
def _plume_material(name, color, density, aniso, absorb=0.):
    """Bounded volume in object space: x down-wind, z up. Object properties r0 grow bend top amount."""
    from nodes import S, xyz, combine
    m, t = material(name)
    if not t: return m
    P = {k: attr(t, k, "OBJECT")[0] for k in ("r0", "grow", "bend", "top", "amount")}; x, y, z = xyz(t, t.nodes.new("ShaderNodeTexCoord").outputs["Object"]); h = z.max(0.0); r = P["r0"] + P["grow"] * h; sd = S(t, t.nodes.new("ShaderNodeObjectInfo").outputs["Random"])
    dx = x - P["bend"] * h * (h / P["top"] + .02) ** .25; k = r ** -1.0
    n = drift(t, combine(t, sd * 37.0 + dx, z, y + sd * 91.0), 1.0, 4., .62)                               # carried up the plume
    big = drift(t, combine(t, sd * 11.0 + dx * .3, z * 1.0, y * .3), .33, 1., .5)
    wx, wy = dx + (big - .5) * (r - P["r0"] * .6) * 3.4, y + (n - .5) * r * 1.5; q = (wx * wx + wy * wy) * k * k; body = (-(q * 1.9)).exp() * n.smooth(.34, .74) * big.smooth(.22, .62)
    life = (1.0 - (h / P["top"]).smooth(.10, .95)) * z.smooth(0., .05) * ((P["r0"] * k) ** 1.55)
    v = node(t, "ShaderNodeVolumePrincipled", ("Color", color), ("Density", body * life * P["amount"] * density), ("Anisotropy", aniso)); out = t.nodes.new("ShaderNodeOutputMaterial"); t.links.new(v.outputs[0], out.inputs["Volume"]); return m


class _Plumes:
    LOOK = dict(smoke=((.80, .80, .82), 9., .25), steam=((.97, .98, 1.), 13., .35), breath=((.97, .98, 1.), 16., .4))

    def __init__(self, A, kind, at, r0, grow, top, rise, amount, pulse=None, seed=0):
        import bpy
        g = rng(seed, 51); c, d, an = self.LOOK[kind]; self.m = _plume_material(kind.capitalize(), c, d, an); self.A, self.rise, self.obs, self.mats, self.pulse = A, rise, [], [self.m], pulse; self.g = []
        U = .62 * float(np.linalg.norm(A.air[:2])); bend = U / rise
        for p in np.atleast_2d(np.asarray(at, float)):
            f = g.uniform(.8, 1.25); T, R = top * f, r0 * g.uniform(.85, 1.2); e = R + grow * T; lo, hi = np.array([-e * 1.5, -e * 1.5, 0]), np.array([bend * T * 1.02 + e * 1.5, e * 1.5, T]); v, q = box((lo + hi) / 2, hi - lo)
            fx = Fixed(kind.capitalize(), v, q, A.col, [self.m]); o = fx.obs[0]; o.location = p; o.rotation_euler = (0, 0, A.wind.heading + g.uniform(-.12, .12)); ph = g.random()
            for k, w in dict(r0=R, grow=grow, bend=bend, top=T, amount=amount).items(): o[k] = float(w)
            o["_a"], o["_ph"] = float(amount), float(ph); self.obs.append(o)
            for cp in A.copies: b = o.copy(); b.location = p + cp; A.col.objects.link(b); self.obs.append(b)

    def pose(self, t):
        flow(self.m, t, (0., self.rise * .8))
        for o in self.obs:
            if self.pulse:
                q = (t * float(snap(1 / self.pulse)) + o["_ph"]) % 1.; o["amount"] = o["_a"] * float(smooth(0, .12, q) * (1 - smooth(.25, .62, q))); o.hide_render = o["amount"] < .01
            else:
                o["amount"] = o["_a"] * float(.85 + .15 * flutter(t, o["_ph"], .15))
            o.update_tag()


@effect("chimney", "air")
class Chimney(_Plumes):
    """Wood smoke from chimneys, leaning with the wind. at = chimney tops."""
    def __init__(self, A, at, top=16., rise=1.6, amount=.55, seed=0): super().__init__(A, "smoke", at, .16, .22, top, rise, amount, seed=seed)


@effect("steam", "air")
class Steam(_Plumes):
    """Steam from street vents, kitchens or hot springs. at = openings, radius in m."""
    def __init__(self, A, at, radius=.30, top=4.5, rise=1.5, amount=.8, seed=0): super().__init__(A, "steam", at, radius, .38, top, rise, amount, seed=seed)


@effect("breath", "air")
class Breath(_Plumes):
    """Breath of people or animals below about 5 degrees C. at = mouths (standing people)."""
    def __init__(self, A, at, amount=.55, every=3.4, seed=0): super().__init__(A, "breath", at, .035, .30, .85, .5, amount, every, seed)


@effect("insects", "air")
class Insects:
    """Moths and midges round lamps on warm nights. lamps = lamp heads; the lamp lights them, glow adds what the lens sees."""

    def __init__(self, A, lamps, per=16, radius=.55, size=.011, glow=1.5, color=(1., .88, .66), seed=0):
        g = rng(seed, 61); L = np.repeat(np.atleast_2d(np.asarray(lamps, float)), per, 0); n = len(L); self.L, self.f, self.p = L, g.uniform(.25, 1.1, (n, 3, 3)), g.random((n, 3, 3)); self.r = radius * g.lognormal(0, .45, (n, 1)) * [1, 1, .7]; self.s = size * g.lognormal(0, .45, n); self.ax = g.normal(size=(n, 3)); self.q = g.random(n)
        m, t = material("Insect")
        if t: surface(t, node(t, "ShaderNodeAddShader", (0, pbr(t, color, .9)), (1, node(t, "ShaderNodeEmission", (0, color), (1, glow * A.gain)).outputs[0])).outputs[0])
        self.d = Swarm("Insects", [(np.array([(-.5, -.2, .15), (0, -.25, 0), (0, .25, 0), (-.5, .3, .15), (.5, -.2, .15), (.5, .3, .15)]), [(0, 1, 2, 3), (1, 4, 5, 2)])], np.zeros(n, int), self.state, A.col, m, copies=A.copies); self.obs, self.mats = self.d.obs, [m]; [only_camera(o) for o in self.obs]

    def state(self, t):
        w = np.array([1., .6, .4]); P = sum(w[k] * np.sin(TAU * (snap(self.f[:, :, k] * (1 + k)) * t + self.p[:, :, k])) for k in range(3)) * self.r / 1.4; return self.L + P + (0, 0, -.12), rot(self.ax, TAU * (snap(2.3) * t + self.q)), self.s

    def pose(self, t):
        self.d.pose(t)
