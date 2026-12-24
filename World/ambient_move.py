"""Things that move: leaves and litter in the wake, scuttling paper, falling leaves and blossom, flags, awnings, laundry, hanging signs, cables,
puddles, spray of other vehicles, blowing snow and sand, snow slipping off trees. See AMBIENT_API.md."""
import math
import numpy as np
from ambient_core import *                                     # noqa: F401,F403
from ambient_core import Dyn, Fixed, Swarm
from ambient import effect

TINT = dict(autumn=[(.30, .13, .025), (.36, .20, .04), (.22, .08, .02), (.17, .10, .04), (.40, .27, .06)], green=[(.05, .11, .02), (.08, .14, .03), (.12, .14, .04)], dry=[(.20, .13, .07), (.26, .19, .11), (.15, .09, .05)],
            blossom=[(.86, .62, .67), (.90, .75, .78), (.88, .83, .83)], paper=[(.72, .70, .65), (.62, .58, .50), (.75, .74, .72)], litter=[(.70, .68, .62), (.45, .33, .20), (.60, .62, .64), (.30, .42, .50)])
SIZE = dict(leaf=.075, long=.10, petal=.013, paper=.27, cup=.10, bag=.30)


def _kit(kinds, tint, n, g):
    pal = np.asarray(TINT[tint] if isinstance(tint, str) else tint, float); T = [leaf(k, c) for k in kinds for c in (.12, .5, .9)]; pick = g.integers(0, len(T), n); size = np.array([SIZE[k] for k in kinds])[pick // 3] * g.uniform(.65, 1.3, n)
    return T, pick, size, pal[g.integers(0, len(pal), n)] * g.uniform(.65, 1.15, (n, 1))


@effect("leaves", "move")
class Leaves:
    """Loose things lying on road or kerb that the Porsche's wake throws up; they tumble, drag along and settle. kinds: leaf long petal paper cup bag.
    They return to their place unseen, 47 to 59 s after the car has passed."""

    def __init__(self, A, at, kinds=("leaf",), tint="autumn", lift=1., passers=(), seed=0, name="Leaves"):
        g = rng(seed, 71); self.A, self.p = A, np.atleast_2d(np.asarray(at, float)); n = len(self.p); T, pick, self.s, col = _kit(kinds, tint, n, g); tr = list(passers) + ([A.track] if A.track else [])
        self.k = []
        for q in tr:                                                                                       # one kick per vehicle that comes by
            tp, d, v, u = q.passes(self.p); e = np.clip(v / 22, 0, 1.4) * np.exp(-(np.maximum(np.abs(d) - .6, 0) / 1.9) ** 2) * g.uniform(.35, 1.2, n) * lift; e[e < .05] = 0; side = np.where(np.abs(d) < .9, g.choice([-1., 1.], n), np.sign(d))
            self.k.append((tp, v, u, np.stack([u[:, 1], -u[:, 0], 0 * d], 1) * side[:, None], e))
        self.g = g.random((n, 6)); self.yaw = rz(g.uniform(0, TAU, n)); self.ax = g.normal(size=(n, 3)) * [1, 1, .35]; self.turn = g.integers(1, 5, n)
        self.d = Swarm(name, T, pick, self.state, A.col, thin("Leaf"), col, A.copies); self.obs, self.mats = self.d.obs, [self.d.me.materials[0]]

    def state(self, t):
        n = len(self.p); P, S, ang = self.p.copy(), self.s.copy(), np.zeros(n); G = self.g; gust = self.A.wind.gust_at(P[:, 0], P[:, 1], t)
        for tp, v, u, side, e in self.k:
            w = since(t, tp - .0) - 1.2 / np.maximum(v, 3); on = (w > 0) & (e > 0); w = np.where(on, w, 0); gone = smooth(46, 47, w) * (1 - smooth(57.5, 58.3, w)); live = on & (w < 47); a = np.where(live, e, 0)
            run = 1 - np.exp(-w / (.45 + .5 * G[:, 0])); x = w / (.22 + .3 * G[:, 1]); h = 1.5 * a * np.maximum(x * np.exp(1 - x) - .012, 0) * (1 + .3 * np.sin(6 * w + 6 * G[:, 2])) + .25 * a * np.maximum(np.sin(2.6 * w + 5 * G[:, 3]), 0) * np.exp(-w / .9) * (w > .5)
            P += u * (.40 * v * a * run)[:, None] + side * (a * (1.3 * run + .35 * np.sin(4.5 * w + 6 * G[:, 4]) * np.exp(-w / .8) * np.minimum(w * 4, 1)))[:, None]; P[:, 2] += h; ang += np.where(a > .08, TAU * self.turn * (1 - np.exp(-w / .75)) * smooth(0, .1, w), 0); S = S * (1 - gone)
        rock = .10 * (gust - .35) * wave(t, 1.7, G[:, 5]) * min(self.A.wind.speed / 5, 1.5)
        return P + (0, 0, .004), rot(self.ax, ang + rock) @ self.yaw, S

    def pose(self, t):
        self.d.pose(t)


@effect("scuttle", "move")
class Scuttle:
    """Leaves, paper or cups that the wind itself drives over the ground in short runs. area = centre x, y, z, length down-wind, width."""

    def __init__(self, A, area, n=14, kinds=("leaf", "paper"), tint="dry", pace=.45, ground=None, seed=0):
        g = rng(seed, 72); self.A, self.a, self.ground = A, area, ground; T, pick, self.s, col = _kit(kinds, tint, n, g); U = max(A.wind.speed, .5) * pace; self.U = max(1, round(U * LOOP / area[3])) * area[3] / LOOP; self.g = g.random((n, 5)); self.y = g.uniform(-.5, .5, n) * area[4]
        self.d = Swarm("Scuttle", T, pick, self.state, A.col, thin("Leaf"), col, A.copies); self.obs, self.mats = self.d.obs, [self.d.me.materials[0]]

    def state(self, t):
        G, (cx, cy, cz, L, W) = self.g, self.a; q = self.U * t + L * G[:, 0] + .9 * self.U * flutter(t, G[:, 1], .11)                 # runs and pauses
        x = q % L; s = self.s * smooth(0, .06, x / L) * (1 - smooth(.94, 1, x / L)); h = self.A.wind.heading; c = np.array([math.cos(h), math.sin(h)]); y = self.y + .4 * flutter(t, G[:, 2], .2); hop = np.abs(np.sin(q * 2.2 + 6 * G[:, 3])) ** 3 * .10 * (.4 + G[:, 4])
        X = cx + c[0] * (x - L / 2) - c[1] * y; Y = cy + c[1] * (x - L / 2) + c[0] * y; Z = (np.array([self.ground(a, b) for a, b in zip(X, Y)]) if self.ground else cz) + hop + .004
        return np.stack([X, Y, Z], 1), rot((-c[1], c[0], 0), q * 2.2 + 6 * G[:, 3]) @ rz(TAU * G[:, 1]), s

    def pose(self, t):
        self.d.pose(t)


@effect("falling", "move")
class Falling:
    """Leaves, blossom or snow dust coming down round trees. trees = rows of x, y, ground z, crown radius, crown height."""

    def __init__(self, A, trees, per=14, kind="leaf", tint="autumn", rate=1.1, seed=0):
        g = rng(seed, 73); T0 = np.repeat(np.atleast_2d(np.asarray(trees, float)), per, 0); n = len(T0); self.A, self.T = A, T0; T, pick, self.s, col = _kit((kind,), tint, n, g); a, r = g.uniform(0, TAU, n), np.sqrt(g.random(n)) * T0[:, 3]
        self.o = np.stack([r * np.cos(a), r * np.sin(a)], 1); self.h = T0[:, 4] * g.uniform(.35, 1., n); self.v = rate * g.uniform(.7, 1.3, n); self.N = np.maximum(1, np.round(LOOP / (self.h / self.v + g.uniform(1, 9, n)))); self.g = g.random((n, 4)); self.ax = g.normal(size=(n, 3))
        self.d = Swarm("Falling", T, pick, self.state, A.col, thin("Leaf"), col, A.copies); self.obs, self.mats = self.d.obs, [self.d.me.materials[0]]

    def state(self, t):
        G, T = self.g, self.T; per = LOOP / self.N; w = ((t / per + G[:, 0]) % 1.) * per; fall = self.h / self.v; k = np.minimum(w, fall); air = 1 - smooth(-.4, .0, w - fall)
        x = self.o + self.A.air[None, :2] * .55 * k[:, None] + (.35 * np.stack([np.sin(2.4 * k + 6 * G[:, 1]), np.cos(1.9 * k + 6 * G[:, 2])], 1) * np.minimum(k, 1)[:, None]); z = np.maximum(self.h - self.v * k + .10 * np.sin(4.8 * k + 6 * G[:, 1]), 0) * (w < fall)
        s = self.s * smooth(0, .25, w) * (1 - smooth(per - .5, per - .05, w)); return np.stack([T[:, 0] + x[:, 0], T[:, 1] + x[:, 1], T[:, 2] + z + .004], 1), rot(self.ax, (3.1 * k + 6 * G[:, 3]) * air) @ rz(TAU * G[:, 3]), s

    def pose(self, t):
        self.d.pose(t)


# ------------------------------------------------------------------ cloth, signs, cables
def _cloth_mat(name="Cloth"):
    m, t = material(name)
    if t:
        c = attr(t, "Col")[1]; tr = node(t, "ShaderNodeBsdfTranslucent", (0, c)).outputs[0]; u = t.nodes.new("ShaderNodeUVMap").outputs[0]
        b = node(t, "ShaderNodeBump", ("Strength", .12), ("Distance", .002), ("Height", node(t, "ShaderNodeTexWave", ("Vector", u), ("Scale", 260.)).outputs["Fac"])).outputs[0]
        surface(t, node(t, "ShaderNodeMixShader", (0, .28), (1, pbr(t, c, .85, Specular_IOR_Level=.2, Sheen_Weight=.25, Normal=b)), (2, tr)).outputs[0])
    return m


@effect("flags", "move")
class Flags:
    """Flags and banners on poles, invented plain stripes. at = foot of each pole; height of pole; size = length, drop. They hang in light air and stream in wind."""

    def __init__(self, A, at, height=9., size=(2.4, 1.5), colors=((.45, .03, .04), (.75, .74, .70), (.05, .10, .28)), pole=True, seed=0):
        g = rng(seed, 74); self.A, self.p = A, np.atleast_2d(np.asarray(at, float)); n = len(self.p); self.n, self.h, self.size = n, height, size; self.ph = g.random((n, 4)); nu, nv = 26, 11; self.nu, self.nv = nu, nv; C = np.asarray(colors, float); band = np.minimum((np.arange(nv) * 3) // nv, 2)
        F = np.concatenate([grid(nu, nv) + k * nu * nv for k in range(n)]); col = np.concatenate([np.tile(C[(band + i * 0) % len(C)], (nu, 1)) for i in range(n)]); uv = np.tile(np.stack(np.meshgrid(np.linspace(0, size[0], nu), np.linspace(0, size[1], nv), indexing="ij"), -1).reshape(-1, 2), (n, 1))
        self.d = Dyn("Flag", self.verts, F, A.col, [_cloth_mat()], A.copies, shade=True, color=col, uv=uv); self.obs, self.mats = list(self.d.obs), list(self.d.me.materials)
        if pole:
            V, Q = join([tube([p, p + (0, 0, height * .5), p + (0, 0, height + .12)], (.055, .045, .032), 12) for p in self.p] + [(ball(.06, 2)[0] + p + (0, 0, height + .16), ball(.06, 2)[1]) for p in self.p]); f = Fixed("FlagPole", V, Q, A.col, [plain("PolePaint", (.62, .63, .64), .35, .6)], A.copies, shade=True); self.obs += f.obs; self.mats += [plain("PolePaint", (0, 0, 0))]

    def verts(self, t):
        W = self.A.wind; x = np.linspace(0, 1, self.nu); L, D = self.size; ds = L / (self.nu - 1); y = np.linspace(0, 1, self.nv); out = []
        for i, p in enumerate(self.p):
            ph = self.ph[i]; U = W.speed * (1 + W.gust * (2 * W.gust_at(p[0], p[1], t) - 1)); lean = math.atan2(U * U, 11.) ; hd = W.heading + .22 * flutter(t, ph[0], .12); f = max(U, 1.) * .42; k = TAU * 1.35; amp = (.35 + .35 * min(U / 9, 1)) * x ** .6
            a = hd + amp[:, None] * np.sin(k * x[:, None] - TAU * snap(f) * t + 6 * ph[1] + .9 * y[None, :]) + .35 * amp[:, None] * np.sin(2.3 * k * x[:, None] - TAU * snap(1.9 * f) * t + 6 * ph[2] - 1.7 * y[None, :]); dip = (math.pi / 2 - lean) * (.35 + .65 * x[:, None]) * (1 - .25 * y[None, :]) + .07 * np.sin(k * x[:, None] - TAU * snap(.8 * f) * t + 6 * ph[3])
            d = np.stack([np.cos(dip) * np.cos(a), np.cos(dip) * np.sin(a), -np.sin(dip)], -1) * ds; q = np.concatenate([0 * d[:1], np.cumsum(d[1:], 0)]); o = np.stack([0 * y, 0 * y, -y * D], -1); squeeze = 1 - .55 * (1 - lean / (math.pi / 2)) * x[:, None, None]
            out.append(p + (0, 0, self.h - .1) + q + o[None] * np.where([[[True, True, True]]], squeeze, 1))
        return np.stack(out).reshape(-1, 3)

    def pose(self, t):
        self.d.pose(t)


@effect("awnings", "move")
class Awnings:
    """Shop awnings whose canvas breathes and whose front valance flaps. rows of x, y, z of the wall mount centre, yaw (front faces local -Y), width."""

    def __init__(self, A, rows, depth=1.5, drop=.55, colors=((.10, .22, .16), (.70, .68, .60)), stripe=.28, seed=0):
        g = rng(seed, 75); self.A, self.r = A, np.atleast_2d(np.asarray(rows, float)); self.dp, self.dr = depth, drop; self.ph = g.random((len(self.r), 3)); self.nv = 11; F, C, UV, k = [], [], [], 0; pal = np.asarray(colors, float)
        for r in self.r:
            nu = max(12, int(r[4] / .07)); u = np.linspace(-.5, .5, nu) * r[4]; F.append(grid(nu, self.nv) + k); C.append(np.repeat(pal[(np.floor(u / stripe) % 2).astype(int)], self.nv, 0)); UV.append(np.stack([np.repeat(u, self.nv), np.tile(np.linspace(0, 1.8, self.nv), nu)], 1)); k += nu * self.nv
        self.d = Dyn("Awning", self.verts, np.concatenate(F), A.col, [_cloth_mat()], A.copies, shade=True, color=np.concatenate(C), uv=np.concatenate(UV)); V, Q = join([tube([self._w(r, (s * r[4] / 2, 0, -.62)), self._w(r, (s * r[4] / 2, -depth, -drop))], .014, 6) for r in self.r for s in (-1, 1)] + [tube([self._w(r, (-r[4] / 2, -depth, -drop)), self._w(r, (r[4] / 2, -depth, -drop))], .016, 6) for r in self.r])
        f = Fixed("AwningFrame", V, Q, A.col, [plain("DarkSteel", (.05, .05, .055), .5, .7)], A.copies); self.obs, self.mats = self.d.obs + f.obs, list(self.d.me.materials) + list(f.me.materials)

    def _w(self, r, p):
        return np.asarray(p, float) @ rz(r[3]).T + r[:3]

    def verts(self, t):
        W, out = self.A.wind, []
        for r, ph in zip(self.r, self.ph):
            nu = max(12, int(r[4] / .07)); u = np.linspace(-.5, .5, nu)[:, None] * r[4]; g = float(W.gust_at(r[0], r[1], t)); U = W.speed * (.5 + g); v = np.linspace(0, 1, 8)[None, :]; bay = np.abs(np.sin(math.pi * u / max(r[4] / round(r[4] / 1.3 + .5), .5)))
            z = -self.dr * v - .035 * bay * np.sin(math.pi * v) * (1 - .9 * min(U / 7, 1.4) * (1 + .25 * np.sin(TAU * snap(1.1) * t + 6 * ph[0] + u))); y = np.broadcast_to(-self.dp * v, z.shape); s = np.linspace(0, 1, 4)[1:][None, :] * .24 * (.80 + .20 * np.abs(np.sin(math.pi * u / .28)))
            a = min(U / 9, 1) * (.35 + .5 * np.sin(TAU * snap(1.6 + .1 * U) * t + 6 * ph[1] + 1.9 * u) + .25 * np.sin(TAU * snap(3.1) * t + 6 * ph[2] + 4.3 * u)); X = np.concatenate([np.broadcast_to(u, z.shape), np.broadcast_to(u, (nu, 3))], 1)
            Y, Z = np.concatenate([y, -self.dp - s * np.sin(a)], 1), np.concatenate([z, -self.dr - s * np.cos(a)], 1); out.append(self._w(r, np.stack([X, Y, Z], -1).reshape(-1, 3)))
        return np.concatenate(out)

    def pose(self, t):
        self.d.pose(t)


def _sag(a, b, sag, n):
    u = np.linspace(0, 1, n)[:, None]; return a + (b - a) * u - np.array([0, 0, 1.]) * (4 * sag * u * (1 - u))


@effect("laundry", "move")
class Laundry:
    """Washing on lines between balconies. lines = pairs of end points."""

    def __init__(self, A, lines, sag=.18, colors=((.75, .74, .72), (.62, .70, .78), (.70, .28, .22), (.80, .70, .45), (.20, .26, .36), (.72, .74, .70)), seed=0):
        g = rng(seed, 76); self.A, self.it = A, []; F, C, UV, T, k, pal = [], [], [], [], 0, np.asarray(colors, float); nu, nv = 9, 12; self.nu, self.nv = nu, nv
        for a, b in lines:
            a, b = np.asarray(a, float), np.asarray(b, float); L = np.linalg.norm(b - a); s = .25; T.append(tube(_sag(a, b, sag, 24), .003, 5))
            while s < L - .9:
                kind = ("sheet", "shirt", "towel", "shirt", "sheet")[g.integers(5)]; w, h = dict(sheet=(g.uniform(1.1, 1.5), g.uniform(1.0, 1.4)), shirt=(.78, .72), towel=(.5, .9))[kind]
                if s + w > L - .2: break
                q = grid(nu, nv); iu, iv = np.arange(len(q)) // (nv - 1), np.arange(len(q)) % (nv - 1)
                if kind == "shirt": q = q[~(((iu < 2) | (iu >= nu - 3)) & (iv > 3)) & ~((np.abs(iu - 3.5) < 1) & (iv < 1))]
                F.append(q + k); k += nu * nv; C.append(np.tile(pal[g.integers(len(pal))], (nu * nv, 1))); UV.append(np.stack(np.meshgrid(np.linspace(0, w, nu), np.linspace(0, h, nv), indexing="ij"), -1).reshape(-1, 2)); self.it.append((a, b, sag, s / L, (s + w) / L, h, g.random(4))); s += w + g.uniform(.05, .3)
        self.d = Dyn("Laundry", self.verts, np.concatenate(F), A.col, [_cloth_mat()], A.copies, shade=True, color=np.concatenate(C), uv=np.concatenate(UV)); V, Q = join(T); f = Fixed("LaundryLine", V, Q, A.col, [plain("Cord", (.35, .35, .33), .8)], A.copies); self.obs, self.mats = self.d.obs + f.obs, list(self.d.me.materials) + list(f.me.materials)

    def verts(self, t):
        W, out = self.A.wind, []; v = np.linspace(0, 1, self.nv)[None, :]
        for a, b, sag, s0, s1, h, ph in self.it:
            u = np.linspace(s0, s1, self.nu)[:, None]; e = (b - a) / np.linalg.norm(b - a); nrm = np.array([-e[1], e[0], 0]); nrm /= np.linalg.norm(nrm); top = a + (b - a) * u - np.array([0, 0, 1.]) * (4 * sag * u * (1 - u)); c = top.mean(0); U = W.speed * (.3 + 1.2 * float(W.gust_at(c[0], c[1], t))); push = U * float(np.cos(W.heading) * nrm[0] + np.sin(W.heading) * nrm[1])
            x = (u - s0) / (s1 - s0); an = math.atan(push * abs(push) / 22) + .10 * min(U / 5, 1.5) * flutter(t, ph[0], .55); th = an * (1 + .35 * v) + min(U / 8, 1) * .5 * v * np.sin(TAU * snap(.9 + .12 * W.speed) * t - 4.2 * v + 3.5 * x + 6 * ph[1]); dl = h / (self.nv - 1); o, z = np.cumsum(np.sin(th) * dl, 1) - np.sin(th) * dl, np.cumsum(np.cos(th) * dl, 1) - np.cos(th) * dl
            fold = .018 * np.sin(15 * x + 6 * ph[2]) * v; out.append((top[:, None] + (o + fold)[..., None] * nrm + z[..., None] * np.array([0, 0, -1.])).reshape(-1, 3))
        return np.concatenate(out)

    def pose(self, t):
        self.d.pose(t)


@effect("hanging_signs", "move")
class HangingSigns:
    """Boards that swing under an iron arm. rows of x, y, z of the arm end at the wall, yaw (arm points along local -Y). The emblem is a plain ring."""

    def __init__(self, A, rows, size=(.75, .55), color=(.05, .11, .09), rim=(.55, .42, .16), seed=0):
        self.A, self.r = A, np.atleast_2d(np.asarray(rows, float)); g = rng(seed, 77); self.ph = g.random((len(self.r), 2)); w, h = size; a = np.arange(32) * TAU / 32; P = [box((0, -.12 - w / 2, -.10 - h / 2), (.035, w, h))]; mi = [0] * 6
        for y in (-.10, -.14 - w): P.append(box((0, y, -.10 - h / 2), (.05, .035, h + .05))); mi += [1] * 6
        for z in (-.09, -.11 - h): P.append(box((0, -.12 - w / 2, z), (.05, w + .07, .035))); mi += [1] * 6
        for s in (-1, 1):
            c = np.stack([np.full(33, s * .02), -.12 - w / 2 + .17 * np.cos(np.r_[a, 0]), -.10 - h / 2 + .17 * np.sin(np.r_[a, 0])], 1); q = tube(c, .012, 6, False); P.append(q); mi += [1] * len(q[1])
        for y in (-.2, -.04 - w): q = tube([(0, y, 0), (0, y, -.09)], .006, 6); P.append(q); mi += [2] * len(q[1])
        V, F = join(P); k = len(V); self.V = V; FF = [tuple(i + k * j for i in f) for j in range(len(self.r)) for f in F]; mats = [plain("SignBoard", color, .45), plain("SignRim", rim, .35, .8), plain("DarkSteel", (.05, .05, .055), .5, .7)]
        self.d = Dyn("Sign", self.verts, FF, A.col, mats, A.copies, mi=mi * len(self.r)); V, Q = join([(v @ rz(r[3]).T + r[:3], f) for r in self.r for v, f in (tube([(0, .02, 0), (0, -.2 - w, 0)], .016, 8), tube([(0, .0, .38), (0, -.12, .30), (0, -.55 * w - .1, .02)], .010, 6), tube([(0, 0, -.12), (0, 0, .45)], .02, 6))]); f = Fixed("SignArm", V, Q, A.col, [mats[2]], A.copies); self.obs, self.mats = self.d.obs + f.obs, mats

    def verts(self, t):
        W, out = self.A.wind, []
        for r, ph in zip(self.r, self.ph):
            side = np.array([math.cos(r[3]), math.sin(r[3])]); g = float(W.gust_at(r[0], r[1], t)); U = W.speed * (.4 + g); push = U * abs(U) * float(side @ (math.cos(W.heading), math.sin(W.heading))); a = math.atan(push / 160) + min(U / 10, .9) * .16 * float(wave(t, .62, ph[0])) * (.4 + .6 * g)
            out.append(self.V @ rot((0, 1., 0), np.array(-a)).T @ rz(r[3]).T + r[:3])
        return np.concatenate(out)

    def pose(self, t):
        self.d.pose(t)


@effect("cables", "move")
class Cables:
    """Overhead wires that sway a little. spans = (a, b, sag) or (a, b)."""

    def __init__(self, A, spans, radius=.011, sag=.02, seed=0):
        g = rng(seed, 78); self.A = A; self.s = [(np.asarray(s[0], float), np.asarray(s[1], float), s[2] if len(s) > 2 else sag * math.dist(s[0], s[1])) for s in spans]; self.ph = g.random((len(self.s), 2)); self.r = radius; self.F = tube(np.zeros((18, 3)) + np.arange(18)[:, None], 1., 6)[1]
        n = 18 * 6; self.d = Dyn("Cable", self.verts, [tuple(i + n * k for i in f) for k in range(len(self.s)) for f in self.F], A.col, [plain("CableSkin", (.02, .02, .021), .55)], A.copies, shade=True); self.obs, self.mats = self.d.obs, list(self.d.me.materials)

    def verts(self, t):
        W, out = self.A.wind, []
        for (a, b, sag), ph in zip(self.s, self.ph):
            e = (b - a) / np.linalg.norm(b - a); n = np.array([-e[1], e[0], 0]); n /= max(np.linalg.norm(n), 1e-6); c = (a + b) / 2; U = W.speed * (.4 + float(W.gust_at(c[0], c[1], t))); an = math.atan(U * abs(U) * float(n[0] * math.cos(W.heading) + n[1] * math.sin(W.heading)) / 90) + .05 * min(U / 6, 2) * float(flutter(t, ph[0], .5 / math.sqrt(max(sag, .1))))
            u = np.linspace(0, 1, 18)[:, None]; dn = 4 * sag * u * (1 - u); out.append(tube(a + (b - a) * u + dn * (n * math.sin(an) - np.array([0, 0, 1.]) * math.cos(an)), self.r, 6)[0])
        return np.concatenate(out)

    def pose(self, t):
        self.d.pose(t)


# ------------------------------------------------------------------ water, spray, snow, sand
@effect("puddles", "move")
class Puddles:
    """Standing water with wind ripples, rings and a sheet of drops when the Porsche's wheels go through. rows of x, y, z, radius along, radius across, yaw."""

    def __init__(self, A, rows, drops=1800, seed=0):
        from nodes import S, xyz, value
        import bpy
        g = rng(seed, 79); self.A, self.r = A, np.atleast_2d(np.asarray(rows, float)); self.obs, self.mats, self.hit = [], [], []; m, t = material("Puddle")
        if t:
            x, y, _ = xyz(t, t.nodes.new("ShaderNodeUVMap").outputs[0]); sd = S(t, t.nodes.new("ShaderNodeObjectInfo").outputs["Random"]); from nodes import combine, noise
            e = noise(t, combine(t, x * 1.3 + sd * 40, y * 1.3, sd * 9), 1., 4., .6); al = (1.0 - (x * x + y * y).sqrt() + (e - .5) * .9).smooth(.18, .30); q = attr(t, "since", "OBJECT")[0]; amp = attr(t, "amp", "OBJECT")[0]
            rad = (x * x + y * y).sqrt() * attr(t, "size", "OBJECT")[0]; ring = ((rad - q * .9) * 38.0)._op("SINE") * (-(q * 1.1)).exp() * amp * (1.0 - ((rad - q * 1.1).max(0.0) * 6.0).sat())
            w = drift(t, t.nodes.new("ShaderNodeNewGeometry").outputs["Position"], 9., 3., .55); b = node(t, "ShaderNodeBump", ("Strength", 1.), ("Distance", .0022), ("Height", w * value(t, "breeze", .3) + ring * 1.5)).outputs[0]
            surface(t, node(t, "ShaderNodeBsdfPrincipled", ("Base Color", (.018, .017, .015)), ("Roughness", .02), ("IOR", 1.333), ("Normal", b)).outputs[0], al)
        self.m = m; self.mats.append(m); a = np.linspace(-1, 1, 9); U = np.stack(np.meshgrid(a, a, indexing="ij"), -1).reshape(-1, 2) * 1.05
        for r in self.r:
            V = np.stack([U[:, 0] * r[4], U[:, 1] * r[3], 0 * U[:, 0]], 1) @ rz(r[5]).T + r[:3] + (0, 0, .004); f = Fixed("Puddle", V, grid(9, 9), A.col, [m], A.copies, uv=U); self.obs += f.obs; h = (99., 0.)
            if A.track:
                tp, d, v, u = (q[0] for q in A.track.passes(r[:3])); w = abs(abs(d) - .80); h = (tp, float(np.clip(v / 14, 0, 1.6) * smooth(r[4] + .25, r[4] * .4, w)), d, v, u)
            self.hit.append(h)
            for o in f.obs: o["since"], o["amp"], o["size"] = 30., 0., float(max(r[3], r[4]))
        self.per = len(f.obs); on = [i for i, h in enumerate(self.hit) if h[1] > .05]; self.d = None
        if on and drops:
            I = np.repeat(on, drops); n = len(I); G = g.random((n, 6)); H = [self.hit[i] for i in I]; self.tp, e, d, v = (np.array([h[k] for h in H]) for k in range(4)); u = np.stack([h[4] for h in H]); lat = np.stack([u[:, 1], -u[:, 0], 0 * d], 1)
            side = np.where(G[:, 0] < .5, 1., -1.); R = self.r[I]; self.p = R[:, :3] + u * ((G[:, 1:2] - .5) * 1.4 * R[:, 3:4]) + lat * (side * .16)[:, None]; self.tp = self.tp + ((G[:, 1] - .5) * 1.4 * R[:, 3]) / v - 1.2 / v; sp = e * (.8 + 3.6 * G[:, 2]); el = .25 + .75 * G[:, 3]
            self.vel = lat * (side * sp * np.cos(el))[:, None] + u * (v * (.10 + .22 * G[:, 4]))[:, None]; self.vel[:, 2] = sp * np.sin(el); self.s = .0035 + .017 * G[:, 5] ** 4; wm, wt = material("Drops")
            if wt: surface(wt, node(wt, "ShaderNodeMixShader", (0, .55), (1, pbr(wt, (.75, .78, .80), .08, IOR=1.333, Specular_IOR_Level=.8)), (2, node(wt, "ShaderNodeBsdfTranslucent", (0, (.8, .84, .88))).outputs[0])).outputs[0])
            self.d = Swarm("Drops", [ball(.5, 1)], np.zeros(n, int), self.state, A.col, wm, copies=A.copies); self.obs += self.d.obs; self.mats.append(wm)

    def state(self, t):
        w = since(t, self.tp); dr = 1 / (1 + 1.2 * w); P = self.p + self.vel * (w * dr)[:, None]; P[:, 2] = self.p[:, 2] + self.vel[:, 2] * w - 4.905 * w * w; on = (w < 1.6) & (P[:, 2] > self.p[:, 2] - .002); return np.where(on[:, None], P, self.p - (0, 0, 40)), np.broadcast_to(np.eye(3), (len(P), 3, 3)), self.s * on

    def pose(self, t):
        from nodes import set_values
        flow(self.m, t, self.A.air[:2] * .25); set_values(self.m.node_tree, breeze=min(.08 + (self.A.wind.speed / 9) ** 1.5, 1.2))
        for i, h in enumerate(self.hit):
            for o in self.obs[i * self.per:(i + 1) * self.per]: o["since"], o["amp"] = float(since(t, h[0])), float(h[1]); o.update_tag()
        if self.d: self.d.pose(t)


@effect("vehicle_spray", "move")
class VehicleSpray:
    """Mist, powder or dust behind other vehicles, as a few sheets that turn to the camera. roots = their objects (+Y forward, origin on the road under the rear axle); speed m/s, number or list. kind: water snow dust sand.
    The Porsche has its own in Effects/car_weather.py."""
    LOOK = dict(water=((.80, .83, .86), 1.0), snow=((.92, .94, .98), 1.3), dust=((.56, .45, .33), .8), sand=((.66, .50, .33), 1.0))

    def __init__(self, A, roots, speed=20., kind="water", amount=1., half=.85, reach=9.):
        from nodes import S, xyz, combine
        import bpy
        self.A, self.v = A, np.broadcast_to(np.asarray(speed, float), (len(roots),)); self.V = float(self.v.mean()); c, d = self.LOOK[kind]; m, t = material("Mist" + kind.capitalize(), True); x, _, z = xyz(t, t.nodes.new("ShaderNodeTexCoord").outputs["Object"]); sd, am = attr(t, "sd", "OBJECT")[0], attr(t, "amount", "OBJECT")[0]
        n = drift(t, combine(t, x * 1.2 + sd * 60, z * 1.2, sd * 13), 1.6, 5., .64); u = z.max(0.0); al = (-(x * x * 2.6)).exp() * (-(u * u * 3.2)).exp() * z.smooth(-.04, .10) * n.smooth(.30, .74) * (1.0 - x.abs().smooth(.7, 1.)) * (1.0 - z.smooth(.7, 1.)); puff_shader(t, c, (1.0 - (-(al * am * d)).exp()).sat(), A.sun)
        self.m, self.mats, self.obs = m, [m], []; f = Fixed("Mist", [(-1, 0, 0), (1, 0, 0), (1, 0, 1), (-1, 0, 1)], np.array([[0, 1, 2, 3]]), A.col, [m]); A.col.objects.unlink(f.obs[0]); g = rng(len(roots), 89)
        for r, v in zip(roots, self.v):                             # sheets one behind the other, each wider, higher and thinner
            for k, q in enumerate(np.linspace(.06, 1., 6) ** 1.3):
                for s in ((-1, 1) if k < 3 else (0,)):
                    o = bpy.data.objects.new("AMB_Mist", f.me); A.col.objects.link(o); o.parent = r; o.location = (s * half, -.35 - q * reach, 0); w = (.30 + .9 * q) if s else half + .3 + .12 * reach * q; o.scale = (w, 1., .45 + .16 * reach * q); o["sd"], o["amount"] = float(g.random()), float(amount * min((v / 20) ** 1.5, 1.8) * (.95 - .72 * q)); only_camera(o); self.obs.append(o)

    def pose(self, t):
        flow(self.m, t, (0., self.V * .12))
        if self.A.eye:
            from mathutils import Vector
            e = Vector(self.A.eye(np.array(t)))
            for o in self.obs: face_camera(o, o.parent.matrix_world.inverted() @ e)


@effect("snakes", "move")
class Snakes:
    """Snow or sand that the wind drives across the road in low, winding streamers. Follows surf from s0 to s1 between offsets u0 and u1. kind: snow sand."""

    def __init__(self, A, surf, s0, s1, u0=-7., u1=7., kind="snow", amount=.75, layers=((.012, 1.), (.05, .75), (.12, .45)), scale=1., seed=0, step=2.):
        from nodes import S, xyz, combine
        col = dict(snow=(.86, .89, .93), sand=(.60, .43, .26))[kind]; s = np.arange(s0, s1 + .1, step); us = np.linspace(u0, u1, 9); P = np.stack([[np.asarray(surf.point(float(a), float(u)), float) for u in us] for a in s]); E = np.minimum(np.minimum(s - s0, s1 - s) / 12, 1)
        uv = np.stack([np.repeat(np.clip(E, 0, 1), 9), np.tile(np.linspace(0, 1, 9), len(s))], 1); h = A.wind.heading; ax, ay = math.cos(h), math.sin(h); self.A, self.obs, self.mats = A, [], []; self.v = max(A.wind.speed, 2.) * np.array([1.05, .85, .7])
        for i, (z, d) in enumerate(layers):
            m, t = material(f"Mist{kind}", True); x, y, _ = xyz(t, t.nodes.new("ShaderNodeNewGeometry").outputs["Position"]); a, c = x * ax + y * ay, y * ax - x * ay; from nodes import noise
            sway = noise(t, combine(t, a * .11, c * .11, i * 7.), 1., 2., .5); v = combine(t, a, c + (sway - .5) * 5.0, i * 3.1); n = drift(t, v, 1. * scale, 4., .62, (.16, 1.15, 1.)); big = drift(t, v, .14 * scale, 2., .5, (.6, 1., 1.)); q = xyz(t, t.nodes.new("ShaderNodeUVMap").outputs[0]); edge = q[0].smooth(0, 1) * q[1].smooth(0, .18) * (1.0 - q[1].smooth(.82, 1.))
            al = ((n - .5) * 1.0 + (big - .5) * 1.1).smooth(.0, .22) * edge * amount * d; surface(t, node(t, "ShaderNodeMixShader", (0, .45), (1, node(t, "ShaderNodeBsdfDiffuse", (0, col)).outputs[0]), (2, node(t, "ShaderNodeBsdfTranslucent", (0, col)).outputs[0])).outputs[0], al.sat())
            f = Fixed("Snakes", (P + (0, 0, z)).reshape(-1, 3), grid(len(s), 9), A.col, [m], A.copies, uv=uv); [only_camera(o) for o in f.obs]; self.obs += f.obs; self.mats.append(m)

    def pose(self, t):
        for m, v in zip(self.mats, self.v): flow(m, t, (v, 0.))


@effect("tree_snow", "move")
class TreeSnow:
    """A bough lets go of its snow: lumps, then a veil of powder that the wind carries. rows of x, y, ground z, height of the bough, second of the loop."""

    def __init__(self, A, rows, grains=700, seed=0):
        from nodes import S, xyz, value
        g = rng(seed, 80); self.A, self.r = A, np.atleast_2d(np.asarray(rows, float)); I = np.repeat(np.arange(len(self.r)), grains); n = len(I); G = g.random((n, 5)); self.I, self.G = I, G; big = G[:, 0] < .05; self.s = np.where(big, .05 + .10 * G[:, 1], .006 + .016 * G[:, 1] ** 2); self.vt = np.where(big, 7., 1.6 + 2.4 * G[:, 1]); a = TAU * G[:, 2]; self.o = np.stack([np.cos(a), np.sin(a), 0 * a], 1) * (.75 * np.sqrt(G[:, 3]))[:, None]
        m, t = material("SnowLump")
        if t: surface(t, pbr(t, (.86, .89, .93), .7, Subsurface_Weight=.2))
        v, f = ball(.5, 1); v = v * (1 + .3 * g.normal(size=(len(v), 1))); self.d = Swarm("TreeSnow", [(v, f)], np.zeros(n, int), self.state, A.col, m); pm, t = material("MistPowder", True); from nodes import combine
        p = t.nodes.new("ShaderNodeTexCoord").outputs["Object"]; x, _, z = xyz(t, p); sd = attr(t, "sd", "OBJECT")[0]; nn = drift(t, combine(t, x * 1.9 + sd * 30, z * .85, sd * 7), 1.6, 5., .66); q2 = drift(t, combine(t, x * .6 + sd * 9, z * .5, sd * 3), 1.3, 2., .5); wx = x + (q2 - .5) * 1.1; rr = (x * x + z * z).sqrt(); d = (-(wx * wx * 5.0 + z * z * 1.8)).exp() * nn.smooth(.36, .78) * (1.0 - rr.smooth(.55, .98)); puff_shader(t, (.93, .95, .98), (1.0 - (-(d * attr(t, "amount", "OBJECT")[0])).exp()).sat(), A.sun); self.veil = []
        for i, _ in enumerate(self.r): q = Fixed("Powder", [(-1, 0, -1), (1, 0, -1), (1, 0, 1), (-1, 0, 1)], np.array([[0, 1, 2, 3]]), A.col, [pm]).obs[0]; q["amount"], q["sd"] = 0., i * .37 + .1; only_camera(q); self.veil.append(q)
        self.pm, self.obs, self.mats = pm, self.d.obs + self.veil, [m, pm]

    def state(self, t):
        r = self.r[self.I]; w = since(t, r[:, 4]) - .8 * self.G[:, 4] * self.G[:, 1]; k = np.maximum(w, 0); tau = self.vt / 9.81; z = r[:, 3] - self.vt * (k - tau * (1 - np.exp(-k / tau))); on = (w > 0) & (z > 0); P = np.stack([r[:, 0], r[:, 1], r[:, 2] + z], 1) + self.o * (1 + .5 * k)[:, None] + self.A.air * (np.clip(1.6 / self.vt, 0, 1) * k * .8)[:, None]
        return np.where(on[:, None], P, r[:, :3] - (0, 0, 40)), np.broadcast_to(np.eye(3), (len(P), 3, 3)), self.s * on

    def pose(self, t):
        self.d.pose(t); flow(self.pm, t, (.0, -.25))
        for q, r in zip(self.veil, self.r):
            w = float(since(t, r[4])); q.hide_render = not .05 < w < 11; q["amount"] = 2.6 * float(smooth(0, .5, w) * math.exp(-w / 2.6) * (1 - smooth(8, 11, w))); s = 1.0 + .45 * w; q.scale = (s, s, 1. + min(1.1 * w, r[3] * .5)); q.location = r[:3] + self.A.air * .75 * w + (0, 0, max(r[3] - 1.15 * w, r[3] * .42)); q.update_tag()
            if self.A.eye: face_camera(q, self.A.eye(np.array(t)), True)
