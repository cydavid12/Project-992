"""City life: windows, television, shutters, pigeons, signals, emergency light on facades, lifts, mast lamps, window glints. See AMBIENT_API.md."""
import math
import numpy as np
from ambient_core import *                                     # noqa: F401,F403
from ambient_core import Dyn, Fixed, Swarm
from ambient import effect


def _glow_mat(name, look):
    """Lamp surface whose brightness is the point attribute lum. look: flat, room (curtain, ceiling lamp), screen (light of a television on a wall), lens."""
    from nodes import S, xyz, combine, noise
    m, t = material("Glow" + name)
    if not t: return m
    lum, col = attr(t, "lum")[0], attr(t, "Col")[1]; sd = attr(t, "seed")[0]; x, y, _ = xyz(t, t.nodes.new("ShaderNodeUVMap").outputs[0]); f = 1.0
    if look == "room":
        cur = (x * 58.0 + sd * 40)._op("SINE") * .10 + .9; open_ = 1.0 - ((x - .5).abs() - (sd * .22 + .16)).smooth(0, .015); lamp = (-(((x - sd * .6 - .2) ** 2.0) * 9.0 + ((y - .78) ** 2.0) * 7.0)).exp()
        furn = 1.0 - (y - .12 - noise(t, combine(t, (x * 5.0)._op("FLOOR") + sd * 77, 0, 0), 1., 0.) * .5).smooth(-.01, .02) * -1.0 - 1.0; f = (lamp * 1.3 + .28) * (open_ * (furn * .75 + .25) + (1.0 - open_) * cur * .55)
    elif look == "screen": f = (-(((x - .5) ** 2.0) * 3.0 + ((y - .35) ** 2.0) * 3.5)).exp() * (.75 + (x * 46.0)._op("SINE") * .12)
    elif look == "lens": r = ((x - .5) ** 2.0 + (y - .5) ** 2.0).sqrt() * 2.0; f = (1.0 - r.smooth(.86, 1.)) * (1.15 - r * .45) * ((x * 60.0)._op("SINE") * (y * 60.0)._op("SINE") * .12 + .9)
    elif look == "spot": r = ((x - .5) ** 2.0 + (y - .5) ** 2.0) * 4.0; f = (-(r * 5.0)).exp()
    e = node(t, "ShaderNodeEmission", (0, col), (1, lum * f)).outputs[0]; out = t.nodes.new("ShaderNodeOutputMaterial")
    if look == "spot": t.links.new(node(t, "ShaderNodeAddShader", (0, e), (1, t.nodes.new("ShaderNodeBsdfTransparent").outputs[0])).outputs[0], out.inputs[0])
    else: t.links.new(node(t, "ShaderNodeAddShader", (0, e), (1, pbr(t, (.012, .013, .015), .12))).outputs[0], out.inputs[0])
    m.cycles.emission_sampling = "NONE"; return m


class _Quads:
    """Lit panes in one mesh; lum(t) gives the brightness of each. rows of x, y, z (centre), yaw (front faces local -Y), width, height."""

    def __init__(self, A, name, rows, colors, look, lum, off=.002, moving=None, seed=0):
        self.r = np.atleast_2d(np.asarray(rows, float)); n = len(self.r); self.A, self.lum, self.moving = A, lum, moving; c = np.array([(-.5, -.5), (.5, -.5), (.5, .5), (-.5, .5)]); self.c, self.off = c, off
        self.f = Fixed(name, self._v(self.r), np.arange(4 * n).reshape(-1, 4), A.col, [_glow_mat(name, look)], A.copies, uv=np.tile(c + .5, (n, 1)), color=np.repeat(np.broadcast_to(np.asarray(colors, float), (n, 3)), 4, 0), lum=0., seed=np.repeat(rng(seed, 8).random(n), 4))
        self.obs, self.mats = self.f.obs, list(self.f.me.materials)

    def _v(self, r):
        n = len(r); L = np.zeros((n, 4, 3)); L[..., 0] = self.c[None, :, 0] * r[:, 4:5]; L[..., 2] = self.c[None, :, 1] * r[:, 5:6]; L[..., 1] = -self.off; return (np.einsum("nij,nkj->nki", rz(r[:, 3]), L) + r[:, None, :3]).reshape(-1, 3)

    def pose(self, t):
        put(self.f.me, "lum", np.repeat(np.asarray(self.lum(t), float), 4))
        if self.moving is not None: self.f.me.vertices.foreach_set("co", self._v(self.moving(t)).astype(np.float32).ravel())
        self.f.me.update()


LAMPS = np.array([(1., .62, .30), (1., .68, .38), (1., .78, .55), (.92, .95, 1.), (1., .55, .24)])


@effect("windows", "city")
class Windows(_Quads):
    """Windows whose light goes on or off: at night a few people come and go. lit = share alight, busy = share that changes once in the minute (and back)."""

    def __init__(self, A, rows, lit=.45, busy=.10, strength=1.0, shops=False, seed=0):
        n = len(np.atleast_2d(rows)); g = rng(seed, 81); on = g.random(n) < lit; ch = g.random(n) < busy; t0, d = g.uniform(0, LOOP, n), g.uniform(9, 45, n); b = strength * A.gain * g.lognormal(0, .35, n); warm = LAMPS[g.integers(0, 3 if not shops else 4, n)]; stutter = g.random(n) < .25

        def lum(t):
            w = since(t, t0); inside = w < d; tube = np.where(stutter & (w < .9), (np.sin(w * 47) > .2) * .7 * (w > .15), 1.); return b * np.where(ch, np.where(on, 1. - inside, inside * tube), on)
        super().__init__(A, "Window", rows, warm, "room", lum, seed=seed)


@effect("television", "city")
class Television(_Quads):
    """Rooms lit by a television: cuts every 1.5 to 7 s, slow drift inside a shot, mostly blue-grey, sometimes warm."""

    def __init__(self, A, rows, strength=.9, seed=0):
        n = len(np.atleast_2d(rows)); g = rng(seed, 82); cuts = [np.sort(g.uniform(0, LOOP, g.integers(11, 22))) for _ in range(n)]; lev = [g.uniform(.15, 1., len(c)) ** 1.3 for c in cuts]; ph = g.random((n, 2)); b = strength * A.gain * g.uniform(.6, 1.3, n); col = np.where(g.random((n, 1)) < .75, [[.42, .60, 1.]], [[.85, .80, .95]])

        def lum(t):
            i = np.array([(np.searchsorted(c, t) - 1) % len(c) for c in cuts]); return b * np.array([l[k] for l, k in zip(lev, i)]) * (1 + .22 * flutter(t, ph[:, 0], 1.3))
        super().__init__(A, "Television", rows, col, "screen", lum, seed=seed)


@effect("lifts", "city")
class Lifts(_Quads):
    """Lift cars seen as a small light climbing a tower. rows of x, y, z of the shaft's foot at the facade, yaw, width, height of the shaft."""

    def __init__(self, A, rows, strength=2.5, speed=3.5, cab=2.3, color=(1., .80, .52), seed=0):
        r = np.atleast_2d(np.asarray(rows, float)); g = rng(seed, 83); n = len(r); K = []
        for q in r:                                                # stops: time, floor; first = last
            T, z = [0.], [g.uniform(.05, .9) * q[5]]
            while T[-1] < 48:
                to = g.uniform(.02, .95) * q[5]; T += [T[-1] + g.uniform(2, 6)]; z += [z[-1]]; T += [T[-1] + abs(to - z[-1]) / speed + 1.2]; z += [to]
            T += [T[-1] + 2.5, 0]; z += [z[-1], z[0]]; T[-1] = T[-2] + abs(z[-1] - z[-2]) / speed + 1.2; T = np.array(T) * LOOP / T[-1]; K.append((T, np.array(z)))
        b = strength * A.gain * g.uniform(.7, 1.2, n)

        def at(t):
            q = r.copy(); q[:, 5] = cab
            for i, (T, z) in enumerate(K): k = min(np.searchsorted(T, t, "right") - 1, len(T) - 2); w = (t - T[k]) / max(T[k + 1] - T[k], 1e-6); q[i, 2] = r[i, 2] + z[k] + (z[k + 1] - z[k]) * float(smooth(0, 1, w)) + cab / 2
            return q
        super().__init__(A, "Lift", at(0.), color, "flat", lambda t: b, moving=at, seed=seed)


@effect("glints", "city")
class Glints(_Quads):
    """The low sun caught by distant panes as the car moves: each pane flares for a moment when its reflection meets the camera.
    rows of panes as above; tilt = how much real panes lean out of true, radians."""

    def __init__(self, A, rows, strength=60., tilt=.012, width=.010, color=(1., .72, .42), seed=0):
        r = np.atleast_2d(np.asarray(rows, float)); g = rng(seed, 84); n = len(r); N = np.stack([np.sin(r[:, 3]), -np.cos(r[:, 3]), 0 * r[:, 3]], 1) + g.normal(0, tilt, (n, 3)); N /= np.linalg.norm(N, axis=1, keepdims=True); s = np.asarray(A.sun, float); R = 2 * (N @ s)[:, None] * N - s; front = (N @ s) > .01; k = strength * g.uniform(.4, 1.3, n)

        def lum(t):
            v = A.eye(t) - r[:, :3]; v /= np.linalg.norm(v, axis=1, keepdims=True); a = np.arccos(np.clip((v * R).sum(1), -1, 1)); return k * front * np.exp(-(a / width) ** 2)
        super().__init__(A, "Glint", r, color, "spot", lum, off=.05, seed=seed); [only_camera(o) for o in self.obs]


def _point(name, col, p, color, size=.12):
    import bpy
    l = bpy.data.lights.new("AMB_" + name, "POINT"); l.color, l.shadow_soft_size, l.energy = color, size, 0.; o = bpy.data.objects.new("AMB_" + name, l); o.location = p; col.objects.link(o); return o


@effect("masts", "city")
class Masts:
    """Red obstruction lamps on masts, cranes and towers: 30 slow flashes a minute, together on one structure. rows of x, y, z, group."""

    def __init__(self, A, rows, radius=.22, strength=30., per_minute=30, steady=False, seed=0):
        r = np.atleast_2d(np.asarray(rows, float)); n = len(r); T = ball(1., 2); self.A = A; m = _glow_mat("Mast", "flat"); V, F = join([(T[0] * radius + p[:3], T[1]) for p in r]); k = len(T[0]); ph = rng(seed, 85).random(64); grp = r[:, 3].astype(int) if r.shape[1] > 3 else np.zeros(n, int); self.ph, self.k, self.b, self.hz, self.steady = ph[grp % 64], k, strength * max(A.gain, .15), round(per_minute) / 60, steady
        f = Fixed("Mast", V, F, A.col, [m], A.copies, shade=True, uv=np.zeros((len(V), 2)), color=(1., .035, .012), lum=0., seed=.5); self.me, self.obs, self.mats = f.me, f.obs, [m]

    def pose(self, t):
        q = (t * self.hz + self.ph) % 1.; b = np.ones(len(q)) if self.steady else smooth(0, .10, q) * (1 - smooth(.34, .62, q)); put(self.me, "lum", np.repeat(self.b * (.02 + b), self.k)); self.me.update()


@effect("shutters", "city")
class Shutters:
    """Roller shutters at closing or opening time. rows of x, y, z of the sill centre, yaw, width, height, second it starts, +1 opens or -1 closes; it returns unseen half a loop later."""

    def __init__(self, A, rows, color=(.30, .31, .32), speed=.35, seed=0):
        self.A, self.r = A, np.atleast_2d(np.asarray(rows, float)); self.sp = speed; m, t = material("Shutter")
        if t: surface(t, pbr(t, color, .42, Metallic=.75))
        F, UV, k, self.n = [], [], 0, []
        for r in self.r: n = int(r[5] / .085) * 4 + 1; F.append(grid(n, 2) + k); k += 2 * n; self.n.append(n)
        self.d = Dyn("Shutter", self.verts, np.concatenate(F), A.col, [m], A.copies, shade=False); V, Q = join([(v @ rz(r[3]).T + r[:3], f) for r in self.r for v, f in (box((0, -.03, r[5] + .16), (r[4] + .16, .30, .32)), box((-r[4] / 2 - .04, -.05, r[5] / 2), (.07, .08, r[5])), box((r[4] / 2 + .04, -.05, r[5] / 2), (.07, .08, r[5])))]); f = Fixed("ShutterBox", V, Q, A.col, [plain("DarkSteel", (.05, .05, .055), .5, .7)], A.copies); self.obs, self.mats = self.d.obs + f.obs, [m] + list(f.me.materials)

    def verts(self, t):
        out = []
        for r, n in zip(self.r, self.n):
            w = float(since(t, r[6])); T = r[5] / self.sp; k = np.clip(w / T, 0, 1) * (w < 45) + (1 - np.clip((w - 45) / 3, 0, 1)) * (w >= 45); up = k if r[7] > 0 else 1 - k; z = np.arange(n) * .085 / 4 + up * (r[5] - .12); z = np.minimum(z, r[5] + .05); y = -.05 - .012 * np.array([0, 1, 1, 0])[np.arange(n) % 4]
            out.append(np.stack([np.stack([np.full(n, s * r[4] / 2), y, z], 1) for s in (-1, 1)], 1).reshape(-1, 3) @ rz(r[3]).T + r[:3])
        return np.concatenate(out)

    def pose(self, t):
        self.d.pose(t)


@effect("pigeons", "city")
class Pigeons:
    """Pigeons that walk, peck and stand; when the Porsche comes within `scare` metres they lift off and fly away from the road. areas = rows of x, y, z, radius.
    For a planned flock over a street use heroes' pigeon_flock."""

    def __init__(self, A, areas, per=9, scare=9., passers=(), fly=True, seed=0):
        g = rng(seed, 86); a = np.repeat(np.atleast_2d(np.asarray(areas, float)), per, 0); self.n = n = len(a); self.A, self.a = A, a; ang, r = g.uniform(0, TAU, (n, 6)), np.sqrt(g.random((n, 6))) * a[:, 3:4]; self.w = np.stack([a[:, :1] + r * np.cos(ang), a[:, 1:2] + r * np.sin(ang)], -1); self.z = a[:, 2]
        d = np.linalg.norm(np.roll(self.w, -1, 1) - self.w, axis=-1); T = d / .32; rest = g.random((n, 6)) + .15; rest *= np.maximum(LOOP - T.sum(1, keepdims=True), 6) / rest.sum(1, keepdims=True); full = (T + rest).sum(1, keepdims=True); T, rest = T * LOOP / full, rest * LOOP / full; self.t0 = np.concatenate([np.zeros((n, 1)), np.cumsum(T + rest, 1)], 1); self.T = T; self.ph = g.random((n, 4)); self.up = np.full(n, 1e9)
        tr = list(passers) + ([A.track] if A.track else [])
        if tr and fly:
            tp, dd, v, u = tr[0].passes(np.stack([a[:, 0], a[:, 1], a[:, 2]], 1)); near = np.abs(dd) < 25; self.up = np.where(near, (tp - scare / np.maximum(v, 2) - .25 + .5 * g.random(n)) % LOOP, 1e9); side = np.sign(dd)[:, None] * np.stack([u[:, 1], -u[:, 0]], 1); self.dir = side * .8 + u[:, :2] * g.uniform(.1, 1.1, (n, 1)) + g.normal(0, .22, (n, 2)); self.dir /= np.linalg.norm(self.dir, axis=1, keepdims=True)
        else: self.dir = np.tile([[1., 0]], (n, 1))
        self._mesh(); pal = np.array([(.13, .14, .16), (.09, .10, .12), (.22, .22, .23), (.16, .10, .08)])[g.integers(0, 4, n)]; C = (self.C[None] * 0 + pal[:, None]) * self.K[None, :, None] + self.C[None] * (1 - self.K[None, :, None]); m, t = material("Pigeon")
        if t: surface(t, pbr(t, attr(t, "Col")[1], .6, Sheen_Weight=.3))
        k = len(self.V); self.d = Dyn("Pigeon", self.verts, [tuple(i + k * j for i in f) for j in range(n) for f in self.F], A.col, [m], A.copies, shade=True, color=C.reshape(-1, 3)); self.obs, self.mats = self.d.obs, [m]

    def _mesh(self):
        """33 cm bird facing +Y, feet at z = 0. part: 0 body, 1 head and neck, 2 and 3 legs, 4 and 5 wings."""
        P, part, C, K = [], [], [], []

        def add(v, f, p, c, k): P.append((v, f)); part.append(np.full(len(v), p)); C.append(np.tile(c, (len(v), 1))); K.append(np.full(len(v), k))
        b = tube([(0, -.21, .115), (0, -.13, .125), (0, -.08, .135), (0, 0, .145), (0, .06, .155), (0, .10, .170)], (.012, .030, .050, .062, .055, .034), 12); b[0][:12] *= [3.2, 1, 1]; add(*b, 0, (0, 0, 0), 1.)
        add(*tube([(0, .075, .160), (0, .105, .195), (0, .118, .225), (0, .128, .245), (0, .142, .250)], (.040, .027, .021, .021, .010), 10), 1, (.05, .10, .09), .35); add(*tube([(0, .145, .249), (0, .168, .243)], (.006, .002), 5), 1, (.25, .22, .20), 0.)
        for s, p in ((-1, 2), (1, 3)): add(*tube([(s * .022, .0, .095), (s * .024, .004, .008), (s * .024, .035, .004)], (.005, .003, .003), 5), p, (.45, .10, .08), 0.)
        for s, p in ((-1, 4), (1, 5)):
            u, c = np.meshgrid(np.linspace(0, 1, 7), np.linspace(0, 1, 4), indexing="ij"); ch = .13 * (1 - .75 * u ** 2.6); V = np.stack([s * (.035 + .29 * u), .06 - .05 * u ** 2 - c * ch, .168 + .01 * np.sin(np.pi * c)], -1).reshape(-1, 3); add(V, grid(7, 4), p, (.05, .05, .055), .6)
        self.V, self.F = join(P); self.part, self.C, self.K = np.concatenate(part), np.concatenate(C), np.concatenate(K)

    def verts(self, t):
        out = np.zeros((self.n, len(self.V), 3)); V0, part = self.V, self.part
        for i in range(self.n):
            V = V0.copy(); w = float(since(t, self.up[i])) if self.up[i] < 1e8 else 0.; tt = float(self.up[i]) if self.up[i] < 1e8 and w < 14 else t; k = min(int(np.searchsorted(self.t0[i], tt, "right")) - 1, 5); a, b = self.w[i, k], self.w[i, (k + 1) % 6]; q = min((tt - self.t0[i, k]) / max(self.T[i, k], 1e-3), 1.); walk = q < 1; p = a + (b - a) * q; dv = b - a; yaw = math.atan2(-dv[0], dv[1])
            fly = self.up[i] < 1e8 and w < 14; hidden = self.up[i] < 1e8 and 9 < w < 46; s = 1.; z = 0.; R = np.eye(3); L = np.linalg.norm(dv)
            if fly:
                T = max(w - .06, 0); run = 9.5 * (T - .8 * (1 - math.exp(-T / .8))); z = 3.4 * (T - .35 * (1 - math.exp(-T / .35))) * (1 / (1 + .10 * T)); curl = .22 * (self.ph[i, 0] - .5) * T; c, sn = math.cos(curl), math.sin(curl); d = self.dir[i]; d = np.array([d[0] * c - d[1] * sn, d[0] * sn + d[1] * c]); p = p + d * run; y1 = math.atan2(-d[0], d[1]); yaw = yaw + ((y1 - yaw + math.pi) % TAU - math.pi) * float(smooth(0, .3, T)); R = rot((1., 0, 0), np.array(.75 * math.exp(-T / .7) + .12))
                fl = math.sin(TAU * (8.0 * t + self.ph[i, 1])) * (1.05 if T < 2.5 else .7) + .12
                for s_, p_ in ((-1, 4), (1, 5)):
                    m = part == p_; x = np.abs(V[m, 0]) - .035; an = fl * (.75 + 1.1 * x); r = x; V[m, 0] = s_ * (.035 + r * np.cos(an)); V[m, 2] += r * np.sin(an)
                m = part >= 2; m &= part <= 3; V[m, 2] = V[m, 2] * .35 + .09; V[m, 1] -= .05
            else:
                for s_, p_ in ((-1, 4), (1, 5)):                    # folded along the body
                    m = part == p_; x = np.abs(V[m, 0]) - .035; c = (.06 - V[m, 1]); V[m, 0] = s_ * (.050 - .035 * x / .29 + .006); V[m, 1] = .055 - .75 * x - .12 * c; V[m, 2] = .185 - .55 * c - .05 * x / .29
                if walk:
                    st = 2.6 * L * q / .16 if L > 0 else 0; h = st % 1.; bob = (.024 * (1 - 2 * h / .4) if h < .4 else -.024 + .048 * smooth(.4, .6, h)) * (1 if h < .6 else 1); m = part == 1; V[m, 1] += float(bob) * np.clip((V[m, 2] - .16) / .06, 0, 1)
                    for p_, o in ((2, 0.), (3, .5)): m = part == p_; h = (st / 2 + o) % 1.; f = .045 * math.cos(TAU * h); V[m, 1] += f * (1 - V[m, 2] / .1); V[m, 2] += .018 * max(-math.sin(TAU * h), 0) * (1 - V[m, 2] / .1)
                else:
                    e = float(wave(t, .55, self.ph[i, 2])); m = part == 1
                    if self.ph[i, 3] < .65 and e > .1:              # pecking
                        an = -1.9 * float(smooth(.1, .75, e)); pv = np.array([0, .07, .155]); V[m] = (V[m] - pv) @ rot((1., 0, 0), np.array(an)).T + pv; R = rot((1., 0, 0), np.array(an * .16))
                    else: V[m] = (V[m] - (0, .11, 0)) @ rz(np.array(.9 * float(np.sign(e)) * float(smooth(.2, .35, abs(e))))).T + (0, .11, 0)
            if hidden: s = 0.
            out[i] = (V @ R.T @ rz(np.array(yaw)).T) * s + (p[0], p[1], self.z[i] + z)
        return out.reshape(-1, 3)

    def pose(self, t):
        self.d.pose(t)


@effect("signals", "city")
class Signals:
    """Traffic lights and pedestrian signals with visors and real light, so that a wet street mirrors them. rows of x, y, z (foot), yaw (faces local -Y), offset s.
    cycle seconds: green, amber, red; it repeats a whole number of times in 60 s. phase(t, offset) gives the state for traffic logic."""
    COL = dict(red=(1., .035, .015), amber=(1., .36, .02), green=(.03, 1., .42), walk=(.75, 1., .85), stop=(1., .10, .02))

    def __init__(self, A, rows, cycle=(26, 3, 31), height=3.3, walk=True, strength=14., arm=0., seed=0):
        self.A, self.r = A, np.atleast_2d(np.asarray(rows, float)); g, a, r = cycle; n = max(1, round(LOOP / (g + a + r))); k = LOOP / n / (g + a + r); self.cy = (g * k, a * k, r * k); self.per = LOOP / n; P, L, mi = [], [], []; self.which = []; self.b = strength * max(A.gain, .25); self.li = []

        def put_(q, r, mat): P.append((q[0] @ rz(r[3]).T + r[:3], q[1])); mi.extend([mat] * len(q[1]))
        for i, r in enumerate(self.r):
            put_(tube([(0, 0, 0), (0, 0, height + 1.05)], .055, 12), r, 0); put_(tube([(0, 0, 0), (0, 0, .5)], .09, 12), r, 0); hx = -arm
            if arm: put_(tube([(0, 0, height + 1.9), (-arm, 0, height + 2.1)], .05, 10), r, 0); put_(tube([(0, 0, height), (0, 0, height + 1.9)], .055, 12), r, 0)
            z0 = height + (1.7 if arm else .52); put_(box((hx, -.13, z0), (.32, .18, .98)), r, 1); put_(box((hx, -.035, z0), (.56, .012, 1.22)), r, 1)
            for j, c in enumerate(("red", "amber", "green")):
                z = z0 + (1 - j) * .31; an = np.linspace(-.35, math.pi + .35, 15); v = np.concatenate([np.stack([hx + .125 * np.cos(an), np.full(15, y), z + .125 * np.sin(an)], 1) for y in (-.22, -.42)]); put_((v, [(q, q + 1, q + 16, q + 15) for q in range(14)]), r, 1); L.append((*(np.array([hx, -.226, z]) @ rz(r[3]).T + r[:3]), r[3], .215, .215)); self.which.append((i, c))
            if walk:
                for j, c in enumerate(("stop", "walk")): z = 2.35 + (1 - j) * .25; put_(box((.0, -.13, z), (.25, .16, .245)), (*r[:3], r[3] + math.pi / 2), 1); L.append((*(np.array([0, -.212, z]) @ rz(r[3] + math.pi / 2).T + r[:3]), r[3] + math.pi / 2, .17, .19)); self.which.append((i, c))
            h = np.array([hx, -.62, z0]) @ rz(r[3]).T + r[:3]; self.li.append(_point("SignalLight", A.col, h, (1, 0, 0), .10)); self.li[-1]['z0'] = float(h[2])
        V, F = join(P); f = Fixed("Signal", V, F, A.col, [plain("SignalPole", (.16, .17, .17), .45, .6), plain("SignalBlack", (.012, .012, .013), .55)], A.copies, mi=mi); self.q = _Quads(A, "Signal", L, [self.COL[c] for _, c in self.which], "lens", self.lum, off=0.); self.obs, self.mats = f.obs + self.q.obs + self.li, list(f.me.materials) + self.q.mats

    def phase(self, t, offset=0.):
        w = (t - offset) % self.per; return "green" if w < self.cy[0] else "amber" if w < self.cy[0] + self.cy[1] else "red"

    def lum(self, t):
        out = []
        for i, c in self.which:
            s = self.phase(t, self.r[i, 4]); w = (t - self.r[i, 4]) % self.per; end = self.per - 7
            on = c == s if c in ("red", "amber", "green") else ((s == "red" and w > sum(self.cy[:2]) + 1.5 and w < end) == (c == "walk"))
            if c == "stop" and end <= w < self.per - 2: on = (w * 1.0) % 1. < .5
            out.append(self.b * (1. if on else .0015))
        return np.array(out)

    def pose(self, t):
        self.q.pose(t)
        for l, r in zip(self.li, self.r): c = self.COL[self.phase(t, r[4])]; l.data.color = c; l.data.energy = 9. * max(self.A.gain, .05); l.location.z = l['z0'] + dict(red=.31, amber=0., green=-.31)[self.phase(t, r[4])]


@effect("sirens", "city")
class Sirens:
    """Blue (or red) light of an emergency vehicle out of sight, sweeping over facades. at = hidden source, 1 to 3 m above the ground and 8 m or more from the wall.
    A soft turning pulse, never a strobe. window = seconds of the loop when it is there (start, end), or None for always."""

    def __init__(self, A, at, colors=((.05, .16, 1.), (.05, .16, 1.)), watts=2600., window=(12, 40), turn=1.6, seed=0):
        p = np.asarray(at, float); self.A = A; self.o = [_point("Siren", A.col, p + (.5 * s, 0, 0), c, .25) for s, c in zip((-1, 1), colors)]; self.w, self.win, self.hz = watts * A.gain, window, float(snap(turn)); self.obs, self.mats = self.o, []; self.p = p

    def pose(self, t):
        e = 1. if self.win is None else float(smooth(0, 5, since(t, self.win[0])) * (1 - smooth(-6, 0, since(t, self.win[0]) - (self.win[1] - self.win[0]))))
        for o, k in zip(self.o, (0, .5)): o.data.energy = self.w * e * (.04 + max(0., math.cos(TAU * (self.hz * t + k))) ** 3); o.hide_render = e < 1e-3


def panes(at, yaw, width, height, w=1.4, h=1.5, dx=3., dz=3.2, base=3., keep=.6, seed=0):
    """Rows for windows, television and glints on a flat facade: centre of its foot, yaw (front faces local -Y), size of the facade."""
    g = rng(seed, 87); X, Z = np.meshgrid(np.arange(-width / 2 + dx / 2, width / 2, dx), np.arange(base + h / 2, height - h / 2, dz)); m = g.random(X.shape) < keep; X, Z = X[m], Z[m]; c, s = math.cos(yaw), math.sin(yaw)
    return np.stack([at[0] + X * c, at[1] + X * s, at[2] + Z, 0 * X + yaw, 0 * X + w, 0 * X + h], 1)


def panes_of(kit, near, reach=40., share=.3, lod=1, seed=0):
    """Rows that sit exactly on the glass of real windows of a buildings.Kit: a random share of those within `reach` m of the point near. They stay behind the glazing bars."""
    g, out = rng(seed, 88), []
    for b in kit.buildings:
        for name, lv, kw, pos, yaw, use in b.places:
            if name != "window" or lv > lod: continue
            k = dict(kw)
            if k.get("kind") in ("arched", "pointed", "segmental") or k.get("shutters") or g.random() > share: continue
            p, y = b.world(pos, yaw)
            if math.dist(p, near) > reach: continue
            w, h, d = k.get("w", 1.), k.get("h", 1.6), k.get("reveal", .16) + .046; out.append((p[0] - math.sin(y) * d, p[1] + math.cos(y) * d, p[2] + h / 2, y, w - .10, h - .10))
    return np.array(out).reshape(-1, 6)
