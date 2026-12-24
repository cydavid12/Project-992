"""Road truth: skid marks, oil, repair seams, covers, kerb litter, salt lines, tyre crumbs, reflectors that answer the headlamps. See AMBIENT_API.md.

All of it lies on a road.Surface (station s, offset u, + to the right) a few millimetres above the asphalt."""
import math
import numpy as np
from ambient_core import *                                     # noqa: F401,F403
from ambient_core import Dyn, Fixed, Swarm
from ambient import effect


def _pt(surf, s, u, lift=.004):
    return np.asarray(surf.point(float(s), float(u)), float) + (0, 0, lift)


def _strips(surf, paths, lift, across=3):
    """paths: (s (n,), u (n,), width, seed). -> verts, faces, uv (metres along, 0..1 across), end fade, seed."""
    V, F, UV, E, SD, k = [], [], [], [], [], 0
    for s, u, w, sd in paths:
        s, u = np.asarray(s, float), np.asarray(u, float); d = np.gradient(np.stack([s, u], 1), axis=0); d /= np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-9); L = np.concatenate([[0], np.cumsum(np.hypot(np.diff(s), np.diff(u)))]); c = np.linspace(-.5, .5, across)
        S, U = s[:, None] - d[:, 1:2] * c * w, u[:, None] + d[:, :1] * c * w; V.append(np.stack([_pt(surf, a, b, lift) for a, b in zip(S.ravel(), U.ravel())])); F.append(grid(len(s), across) + k); k += len(s) * across
        UV.append(np.stack([np.repeat(L, across), np.tile(c + .5, len(s))], 1)); q = np.minimum(L, L[-1] - L) / max(L[-1], 1e-6) * 2; E.append(np.repeat(q, across)); SD.append(np.full(len(s) * across, sd))
    return np.concatenate(V), np.concatenate(F), np.concatenate(UV), np.concatenate(E), np.concatenate(SD)


class _Decal:
    def __init__(self, A, surf, name, paths, mat, lift=.004, across=3):
        V, F, uv, e, sd = _strips(surf, paths, lift, across); f = Fixed(name, V, F, A.col, [mat], A.copies, uv=uv, end=e, seed=sd); self.obs, self.mats = f.obs, [mat]; [setattr(o, "visible_shadow", False) for o in self.obs]

    def pose(self, t):
        pass


def _uv(t):
    from nodes import xyz
    return xyz(t, t.nodes.new("ShaderNodeUVMap").outputs[0])


def _worldnoise(t, scale, detail=4., rough=.6):
    from nodes import noise
    return noise(t, t.nodes.new("ShaderNodeTexCoord").outputs["Object"], scale, detail, rough)


@effect("skids", "road")
class Skids(_Decal):
    """Old braking marks: pairs of dark bands, some with a tail where the wheels locked late. lanes = u of the lane centres."""

    def __init__(self, A, surf, s0, s1, lanes, per_km=14, strength=.55, seed=0):
        g = rng(seed, 91); P = []
        for _ in range(max(1, int((s1 - s0) * per_km / 1000))):
            u, L, a, q = g.choice(lanes) + g.normal(0, .35), g.uniform(6, 30), g.uniform(s0, s1 - 30), g.random(); s = np.arange(a, a + L, .7); sw = g.normal(0, .35) * smooth(0, 1, (s - a) / L) ** 2; w = g.choice([.17, .21, .24])
            for side in (-1, 1):
                k = slice(int(g.integers(0, 5)), None)
                if len(s[k]) > 3: P.append((s[k], (u + side * .76 + sw)[k], w, q))
        m, t = material("Skid")
        if t:
            x, y, _ = _uv(t); q, e = attr(t, "seed")[0], attr(t, "end")[0]; rib = ((y * 31.4)._op("SINE") * .5 + .5).smooth(.05, .5) * .45 + .55; n = _worldnoise(t, 70., 3., .7); big = _worldnoise(t, 1.6, 3.); a = e.smooth(0, .55) * rib * n.smooth(.30, .62) * (big.smooth(.25, .6) * .6 + .4) * (y.smooth(0, .12) * (1.0 - y.smooth(.88, 1.))) * (q * .6 + .4) * strength
            surface(t, pbr(t, (.012, .012, .013), .8, Specular_IOR_Level=.15), a.sat())
        super().__init__(A, surf, "Skid", P, m)


@effect("oil", "road")
class Oil:
    """Drip spots along the middle of the lanes, thicker where cars wait. stops = stations of stop lines."""

    def __init__(self, A, surf, s0, s1, lanes, per_100m=26, stops=(), strength=.7, seed=0):
        g = rng(seed, 92); n = int((s1 - s0) * per_100m / 100); s = np.concatenate([g.uniform(s0, s1, n), *[q - g.gamma(2., 2.2, 40) for q in stops]]); n = len(s); u = np.asarray(lanes, float)[g.integers(0, len(lanes), n)] + g.normal(0, .16, n); r = np.clip(g.lognormal(-2.6, .75, n), .02, .42); c = np.array([(-1, -1), (1, -1), (1, 1), (-1, 1)]); V = np.stack([_pt(surf, a + x * k * 1.4, b + y * k, .0035) for a, b, k in zip(s, u, r) for y, x in c])
        m, t = material("Oil")
        if t:
            from nodes import noise, combine
            x, y, _ = _uv(t); q = attr(t, "seed")[0]; nn = noise(t, combine(t, x * 1.4 + q * 90, y * 1.4, q * 33), 1.3, 4., .6); a = (1.0 - (x * x + y * y).sqrt() + (nn - .5) * 1.1).smooth(.22, .62) * (q * .65 + .35) * strength; surface(t, pbr(t, (.010, .010, .011), .75, Specular_IOR_Level=.12), a.sat())
        f = Fixed("Oil", V, np.arange(4 * n).reshape(-1, 4), A.col, [m], A.copies, uv=np.tile(c, (n, 1)), seed=np.repeat(g.random(n), 4)); self.obs, self.mats = f.obs, [m]; [setattr(o, "visible_shadow", False) for o in self.obs]

    def pose(self, t):
        pass


@effect("seams", "road")
class Seams(_Decal):
    """Cracks sealed with bitumen: shiny black lines that wander along and across the lanes."""

    def __init__(self, A, surf, s0, s1, u0, u1, per_100m=5, seed=0):
        g = rng(seed, 93); P = []
        for _ in range(max(2, int((s1 - s0) * per_100m / 100))):
            a, w, sd = g.uniform(s0, s1), g.uniform(.045, .10), g.random()
            if g.random() < .5: n = int(g.uniform(14, 60)); s = a + np.arange(n) * .35; u = g.uniform(u0 + .3, u1 - .3) + np.cumsum(g.normal(0, .035, n))
            else: b, c = sorted(g.uniform(u0, u1, 2)); c = max(c, b + 1.2); u = np.arange(b, min(c, u1), .22); s = a + np.cumsum(g.normal(0, .045, len(u)))
            if len(s) > 3 and s.min() > s0 and s.max() < s1: P.append((s, u, w, sd))
        m, t = material("Seam")
        if t:
            x, y, _ = _uv(t); n = _worldnoise(t, 26., 3.); a = (1.0 - ((y - .5).abs() * 2.0 + (n - .5) * .7).smooth(.70, .86)) * attr(t, "end")[0].smooth(0, .02); surface(t, pbr(t, (.011, .011, .012), n * .25 + .60, Specular_IOR_Level=.3), a)
        super().__init__(A, surf, "Seam", P, m, .005)


@effect("salt", "road")
class Salt(_Decal):
    """Dried road salt: pale tide lines beside the wheel tracks and along the edge. lines = offsets u."""

    def __init__(self, A, surf, s0, s1, lines, width=.5, strength=.5, seed=0):
        g = rng(seed, 94); P = [(np.arange(s0, s1, 1.5), u + .12 * np.sin(np.arange(s0, s1, 1.5) * .21 + 6 * g.random()), width, g.random()) for u in lines]; m, t = material("Salt")
        if t:
            from nodes import noise, combine
            x, y, _ = _uv(t); q = attr(t, "seed")[0]; n = noise(t, combine(t, x * .35 + q * 50, y * 2.2, q * 9), 1.7, 5., .68); n2 = _worldnoise(t, 45., 3.); edge = (1.0 - ((y - .5).abs() * 2.0).smooth(.35, 1.)); tide = (1.0 - ((n - .5).abs() * 14.0).sat()) * .8 + n.smooth(.52, .8) * .55
            surface(t, pbr(t, (.62, .63, .64), .9), (tide * edge * (n2 * .9 + .35) * attr(t, "end")[0].smooth(0, .04) * strength).sat())
        super().__init__(A, surf, "Salt", P, m, .003, 5)


@effect("covers", "road")
class Covers:
    """Cast-iron manhole and valve covers with a cast pattern, set in a ring of newer asphalt. rows of s, u (or None for automatic places in the lanes)."""

    def __init__(self, A, surf, rows=None, s0=0, s1=100, lanes=(0,), per_km=22, radius=.32, seed=0):
        g = rng(seed, 95)
        if rows is None: rows = [(g.uniform(s0, s1), g.choice(lanes) + g.choice([-1, 1]) * g.uniform(.1, .9)) for _ in range(max(1, int((s1 - s0) * per_km / 1000)))]
        P, mi, uv = [], [], []; a = np.arange(40) * TAU / 40; ring = lambda r0, r1, z0, z1: (np.concatenate([np.stack([r * np.cos(a), r * np.sin(a), 0 * a + z], 1) for r, z in ((r0, z0), (r1, z1))]), [(i, (i + 1) % 40, 40 + (i + 1) % 40, 40 + i) for i in range(40)])
        for s, u in rows:
            f = surf.frame(float(s)); B = np.stack([f["right"], f["tangent"], f["up"]], 1); B /= np.linalg.norm(B, axis=0); o = _pt(surf, s, u, 0.); r = radius * g.choice([1., 1., .55]); parts = [(ring(r * 1.05, r * 1.42, .0055, .0035), 1), (ring(r, r * 1.05, .002, .0065), 2), (ring(0, r * .985, .0068, .0068), 0), (ring(r * .985, r, .0068, .002), 2)]
            for k in range(int(r / .035)):
                for j in range(max(4, int(TAU * (k + .6) * .035 / .062))):                # raised studs of the casting
                    rr, an = (k + .6) * .035, j * TAU / max(4, int(TAU * (k + .6) * .035 / .062)); c = np.array([rr * math.cos(an), rr * math.sin(an), .0085])
                    if rr < r * .93: q = box(c, (.030, .013, .004)); parts.append(((((q[0] - c) @ rz(np.array(an + (k % 2) * .8)).T) + c, q[1]), 0))
            for (v, fc), k in parts: P.append((v @ B.T + o, fc)); mi += [k] * len(fc)
        iron, t = material("CastIron")
        if t: n = _worldnoise(t, 30., 5.); surface(t, node(t, "ShaderNodeBsdfPrincipled", ("Base Color", (.030, .028, .026)), ("Metallic", .25), ("Roughness", n * .30 + .50)).outputs[0])
        patch, t = material("CoverPatch")
        if t: n = _worldnoise(t, 160., 3., .8); surface(t, pbr(t, (.030, .030, .031), .85), n.smooth(.2, .5))
        V, F = join(P); fx = Fixed("Cover", V, F, A.col, [iron, patch, plain("CoverGap", (.006, .006, .006), .9)], A.copies, mi=mi); self.obs, self.mats, self.rows = fx.obs, list(fx.me.materials), rows

    def pose(self, t):
        pass


@effect("kerb_leaves", "road")
class KerbLeaves:
    """Dead leaves gathered in drifts along the kerb at offset u. Still; add "leaves" for those the wake lifts."""

    def __init__(self, A, surf, s0, s1, u, per_m=14, width=.45, kinds=("leaf", "leaf", "long"), tint="dry", seed=0):
        from ambient_move import _kit
        g = rng(seed, 96); n = int((s1 - s0) * per_m); s = g.uniform(s0, s1, n); heap = .5 + .5 * np.sin(s * .37 + 2 * np.sin(s * .11)); s = s[g.random(n) < .15 + .85 * heap ** 2]; n = len(s); off = np.abs(g.normal(0, width * .5, n)); T, pick, size, col = _kit(kinds, tint, n, g); P = np.stack([_pt(surf, a, u - np.sign(u) * b, .004) for a, b in zip(s, off)]); P[:, 2] += g.random(n) * .035 * np.exp(-off / (width * .4)); R = rot(g.normal(size=(n, 3)) * [1, 1, .2], g.normal(0, .35, n)) @ rz(g.uniform(0, TAU, n))
        d = Swarm("KerbLeaves", T, pick, lambda t: (P, R, size), A.col, thin("Leaf"), col, A.copies); self.obs, self.mats = d.obs, list(d.me.materials)

    def pose(self, t):
        pass


@effect("crumbs", "road")
class Crumbs:
    """Rubber crumbs and grit swept to the sides of the wheel tracks. Only worth it where the car is slow: they are 2 to 9 mm."""

    def __init__(self, A, surf, s0, s1, lines, per_m=45, seed=0):
        g = rng(seed, 97); n = int((s1 - s0) * per_m); s, u = g.uniform(s0, s1, n), np.asarray(lines, float)[g.integers(0, len(lines), n)] + g.normal(0, .11, n); P = np.stack([_pt(surf, a, b, .002) for a, b in zip(s, u)]); z = .002 + .007 * g.random(n) ** 3; v, f = ball(.5, 0); T = [(v * [1, .6, .5], f), (v * [1.6, .4, .4], f)]; col = np.where(g.random((n, 1)) < .6, [[.015, .015, .016]], [[.16, .15, .14]]); m, t = material("Crumb")
        if t: surface(t, pbr(t, attr(t, "Col")[1], .85))
        R = rz(g.uniform(0, TAU, n)); d = Swarm("Crumbs", T, g.integers(0, 2, n), lambda t: (P, R, z), A.col, m, col, A.copies, shade=False); self.obs, self.mats = d.obs, [m]

    def pose(self, t):
        pass


@effect("reflectors", "road")
class Reflectors:
    """Road studs or roadside reflectors that light up in the Porsche's headlamps and fade as it passes. rows of x, y, z, yaw (glass faces local -Y), group colour index.
    Use `along` for a row beside a road. night 0..1 scales the lamps."""

    def __init__(self, A, rows, size=(.09, .045), colors=((1., .97, .90), (1., .55, .10), (1., .06, .03)), strength=9., night=1., body=True, seed=0):
        from ambient_city import _Quads
        r = np.atleast_2d(np.asarray(rows, float)); self.A = A; n = len(r); idx = r[:, 4].astype(int) if r.shape[1] > 4 else np.zeros(n, int); q = np.concatenate([r[:, :4], np.tile(size, (n, 1))], 1); tr, eye = A.track, A.eye; N = np.stack([np.sin(r[:, 3]), -np.cos(r[:, 3]), 0 * idx], 1); assert tr is not None, "reflectors need the Porsche's track"

        def lum(t):
            p = tr.at(np.array(t)); u = (t * tr.hz) % tr.n; y = tr.yaw[int(u)]; h = np.array([-math.sin(y), math.cos(y), 0]); out = np.zeros(n)
            for c in [np.zeros(3), *A.copies]:
                d = r[:, :3] + c - p - h * 3.3 - (0, 0, .65); D = np.linalg.norm(d, axis=1); u_ = d / D[:, None]; side = np.degrees(np.arctan2(u_[:, 0] * h[1] - u_[:, 1] * h[0], u_ @ h)); up = np.degrees(np.arcsin(np.clip(u_[:, 2], -1, 1))); beam = np.exp(-(side / 17) ** 2) * (.12 + .88 * (1 - smooth(-1.2, .8, up))) * ((u_ @ h) > 0)
                e = eye(np.array(t)) - r[:, :3] - c; e /= np.linalg.norm(e, axis=1, keepdims=True); obs = np.degrees(np.arccos(np.clip((-u_ * e).sum(1), -1, 1))); face = np.clip((-u_ * N).sum(1), 0, 1); out = np.maximum(out, 3000 / np.maximum(D, 8) ** 2 * beam * face ** .5 * (.03 + np.exp(-obs / .9)))
            return strength * night * np.minimum(out, 4.) / 4
        self.q = _Quads(A, "Reflector", q, np.asarray(colors, float)[idx], "lens" if size[0] == size[1] else "flat", lum, off=.004); self.obs, self.mats = list(self.q.obs), self.q.mats
        if body: V, F = join([(box((0, .055, 0), (size[0] + .03, .11, size[1] + .018))[0] @ rz(k[3]).T + k[:3], box((0, 0, 0), (1, 1, 1))[1]) for k in r]); f = Fixed("Stud", V, F, A.col, [plain("StudBody", (.42, .42, .41), .5)], A.copies); self.obs += f.obs; self.mats = self.mats + list(f.me.materials)

    @staticmethod
    def along(surf, s0, s1, u, step=12., lift=.02, colour=0):
        """Rows facing traffic that drives towards larger s."""
        return np.array([(*_pt(surf, s, u, lift), float(np.ravel(surf.frame(float(s))["yaw"])[0]), colour) for s in np.arange(s0, s1, step)])

    def pose(self, t):
        self.q.pose(t)
