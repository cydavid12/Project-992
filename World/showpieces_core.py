"""Showpieces, plain numpy: envelopes, noise, billowing volumes, ballistic particles, mesh parts, rigid roll. No Blender here."""
import math

import numpy as np

G = 9.81


def rng(*k):
    return np.random.default_rng([int(q) & 0xffffffff for q in k])


def smooth(a, b, x):
    q = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1); return q * q * (3 - 2 * q)


def window(t, a, b, c, d):
    """0 before a, 1 from b to c, 0 after d."""
    return smooth(a, b, t) * (1 - smooth(c, d, t))


# ------------------------------------------------------------------------------------------------ noise
_N = {}


def noise3(n=96, seed=1, billow=False):
    """Periodic smooth fractal noise on n^3, mean 0, about -1..1. billow = creased, cauliflower-like."""
    k = (n, seed, billow)
    if k not in _N:
        g = rng(seed, 77); f = np.fft.fftfreq(n) * n; r = np.sqrt(f[:, None, None] ** 2 + f[None, :, None] ** 2 + f[None, None, :] ** 2); out = np.zeros((n, n, n))
        for i, c in enumerate((3., 6., 12., 24.)):
            x = np.fft.ifftn(np.fft.fftn(g.normal(size=(n, n, n))) * np.exp(-((r - c) / (c * .35)) ** 2)).real; x /= x.std(); x = (.8 - np.abs(x)) * 1.3 if billow else x * .55; out += x * .56 ** i
        out -= out.mean(); _N[k] = (out / (2.2 * out.std())).astype(np.float32)
    return _N[k]


def sample_axes(N, x, y, z):
    """Trilinear lookup of periodic noise on a regular grid given by three coordinate axes (in noise cells)."""
    n = N.shape[0]
    for ax, c in enumerate((x, y, z)):
        i = np.floor(c).astype(int); f = (c - i).astype(np.float32); s = [1, 1, 1]; s[ax] = -1; f = f.reshape(s); N = np.take(N, i % n, ax) * (1 - f) + np.take(N, (i + 1) % n, ax) * f
    return N


# ------------------------------------------------------------------------------------------------ volumes
class Billow:
    """Cloud made of puffs. field(t) -> (P (n,3), R (n,), D (n,), glow (n,) or None). Edges are carved by creased noise that rides with `flow(t)`."""

    def __init__(self, field, scale, edge=.35, rough=.55, floor=None, flow=(0, 0, 0), limit=2.2e6, voxel=.2, seed=0, stretch=(1, 1, 1)):
        self.field, self.scale, self.edge, self.rough, self.floor, self.flow, self.limit, self.voxel, self.seed, self.stretch = field, scale, edge, rough, floor, flow if callable(flow) else (lambda t, f=np.asarray(flow, float): f * t), limit, voxel, seed, stretch

    def grid(self, t):
        P, R, D, W = (tuple(self.field(t)) + (None,))[:4]; k = (D > 1e-4) & (R > 1e-3); P, R, D = P[k], R[k], D[k]; W = W[k] if W is not None else None
        if not len(P):
            return None
        lo, hi = (P - 1.35 * R[:, None]).min(0), (P + 1.35 * R[:, None]).max(0)
        if self.floor is not None:
            lo[2] = max(lo[2], self.floor)
        if (hi <= lo).any():
            return None
        h = max(self.voxel, (np.prod(hi - lo) / self.limit) ** (1 / 3)); lo = np.floor(lo / h) * h; n = np.ceil((hi - lo) / h).astype(int) + 1; ax = [lo[i] + np.arange(n[i]) * h for i in range(3)]; F = np.full(n, -1., np.float32); A = np.zeros(n, np.float32); Q = np.zeros(n, np.float32) if W is not None else None
        for j in range(len(P)):
            p, r = P[j], R[j] * 1.35; a = np.clip(((p - r - lo) / h).astype(int), 0, n); b = np.clip(((p + r - lo) / h).astype(int) + 2, 0, n)
            if (b <= a).any():
                continue
            d = [((ax[i][a[i]:b[i]] - p[i]) / R[j]).astype(np.float32) ** 2 for i in range(3)]; f = 1 - np.sqrt(d[0][:, None, None] + d[1][None, :, None] + d[2][None, None, :]); s = np.s_[a[0]:b[0], a[1]:b[1], a[2]:b[2]]; w = np.clip(f + .35, 0, 1.35) ** 2 + 1e-6; m = f > -.35
            F[s] = np.maximum(F[s], f); A[s] += np.where(m, w * D[j], 0)
            if Q is None:
                Q_ = None
            else:
                Q[s] += np.where(m, w * W[j], 0)
            if j == 0:
                S = np.zeros(n, np.float32)
            S[s] += np.where(m, w, 0)
        if (S <= 0).all():
            return None
        o = self.flow(t); N = noise3(billow=True); M = noise3(seed=5); c = 32. / self.scale; q = [(ax[i] - o[i]) * c / self.stretch[i] + self.seed * 13.7 * (i + 1) for i in range(3)]; nz = sample_axes(N, *q) * .75 + sample_axes(M, *(x * 3.1 for x in q)) * .32
        X = F + self.rough * nz - .12; B = smooth(0, self.edge, X).astype(np.float32); S = np.maximum(S, 1e-5); V = B * A / S * (1 + .35 * nz)
        V = np.maximum(V, 0).astype(np.float32); return lo, h, V, (B * Q / S * np.clip(1 + 1.1 * nz, .12, 2.6)).astype(np.float32) if Q is not None else None


class Trail:
    """Puffs released along time: birth times b, start X, start velocity U, size0, growth, density, life; drag towards wind plus buoyant rise."""

    def __init__(self, b, X, U, r0, grow, dens, life, wind=(0, 0, 0), drag=.8, rise=0., fall=0., power=.5, thin=1.5, floor=None):
        n = len(b); f = lambda q: np.broadcast_to(np.asarray(q, float), (n,)).copy(); self.b, self.X, self.U, self.r0, self.grow, self.dens, self.life = np.asarray(b, float), np.asarray(X, float), np.asarray(U, float), f(r0), f(grow), f(dens), f(life); self.wind, self.drag, self.rise, self.fall, self.power, self.thin, self.floor = np.asarray(wind, float), drag, rise, fall, power, thin, floor

    def __call__(self, t):
        a = t - self.b; k = (a > 0) & (a < self.life); a = a[k]; e = (1 - np.exp(-self.drag * a)) / self.drag; P = self.X[k] + self.U[k] * e[:, None] + self.wind * (a - e)[:, None]; P[:, 2] += self.rise * a - .5 * self.fall * a * a / (1 + a * .8); r0 = self.r0[k]; R = r0 + self.grow[k] * a ** self.power
        if self.floor is not None:
            P[:, 2] = np.maximum(P[:, 2], (self.floor(P[:, 0], P[:, 1]) if callable(self.floor) else self.floor) + R * .35)
        u = a / self.life[k]; D = self.dens[k] * (r0 / R) ** self.thin * smooth(0, .08, u) * (1 - smooth(.45, 1., u)); return P, R, D


# ------------------------------------------------------------------------------------------------ particles
def fly(P, U, a, wind=(0, 0, 0), k=.0, g=G):
    """Position and velocity after `a` seconds with linear drag k towards the wind."""
    a = np.asarray(a, float)[:, None]; w = np.asarray(wind, float); ga = np.array([0, 0, -g])
    if k < 1e-4:
        return P + U * a + .5 * ga * a * a, U + ga * a
    vt = w + ga / k; e = np.exp(-k * a); return P + vt * a + (U - vt) * (1 - e) / k, vt + (U - vt) * e


# ------------------------------------------------------------------------------------------------ meshes
class Mesh:
    """Triangle soup with material names and a smooth flag per triangle."""

    def __init__(self):
        self.V, self.F, self.M, self.S, self.n = [], [], [], [], 0

    def raw(self, V, F, mat, smooth_=False, T=None):
        V = np.asarray(V, float)
        if T is not None:
            V = V @ np.asarray(T)[:3, :3].T + np.asarray(T)[:3, 3]
        F = np.asarray(F, int); F = np.concatenate([F[:, :3], F[:, [0, 2, 3]]]) if F.shape[1] == 4 else F; self.V.append(V); self.F.append(F + self.n); self.M += [mat] * len(F); self.S.append(np.full(len(F), smooth_)); self.n += len(V); return self

    def add(self, o, T=None, mat=None):
        V = np.concatenate(o.V); V = V @ T[:3, :3].T + T[:3, 3] if T is not None else V; self.V.append(V); self.F.append(np.concatenate(o.F) + self.n); self.M += [mat] * len(o.M) if mat else o.M; self.S.append(np.concatenate(o.S)); self.n += len(V); return self

    def box(self, c, s, mat, b=None, T=None, taper=(1, 1), shear=(0, 0)):
        """Chamfered box, centre c, full size s. taper = top scale in x, y; shear = top offset."""
        h = np.asarray(s, float) / 2; b = min(h) * .18 if b is None else min(b, min(h) * .9); V, ix = [], {}
        for sx in (-1, 1):
            for sy in (-1, 1):
                for sz in (-1, 1):
                    for a in range(3):
                        q = h - b; q = q.copy(); q[a] = h[a]; ix[sx, sy, sz, a] = len(V); V.append(q * (sx, sy, sz))
        F = []; g = lambda *k: ix[k]
        for a in range(3):
            u, v = [(1, 2), (2, 0), (0, 1)][a]
            for s_ in (-1, 1):
                k = []
                for p, q in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                    e = [0, 0, 0]; e[a], e[u], e[v] = s_, p, q; k.append(ix[(*e, a)])
                F.append(k if s_ > 0 else k[::-1])
            for p in (-1, 1):                                # edge chamfers along axis a
                for q in (-1, 1):
                    k = []
                    for w, m in ((-1, u), (1, u), (1, v), (-1, v)):
                        e = [0, 0, 0]; e[a], e[u], e[v] = w, p, q; k.append(ix[(*e, m)])
                    F.append(k if p * q > 0 else k[::-1])
        V = np.array(V); T3 = []
        for sx in (-1, 1):
            for sy in (-1, 1):
                for sz in (-1, 1):
                    k = [g(sx, sy, sz, a) for a in range(3)]; T3.append(k if sx * sy * sz > 0 else k[::-1])
        z = (V[:, 2] / h[2] + 1) / 2; V[:, 0] = V[:, 0] * (1 + (taper[0] - 1) * z) + shear[0] * z; V[:, 1] = V[:, 1] * (1 + (taper[1] - 1) * z) + shear[1] * z; V = V + np.asarray(c, float); self.raw(V, F, mat, False, T); return self.raw(V, T3, mat, False, T)

    def tube(self, P, R, mat, n=14, caps=True, up=(0, 0, 1), T=None, smooth_=True, power=2.):
        """Swept section along P. R: (m,), or (m,2) half axes across and along `up`. power > 2 squares the section."""
        P = np.asarray(P, float); m = len(P); R = np.asarray(R, float); R = np.broadcast_to(R, (m,)) if R.ndim < 2 else R; R = np.stack([R, R], 1) if R.ndim == 1 else R; D = np.gradient(P, axis=0); D /= np.linalg.norm(D, axis=1, keepdims=True) + 1e-12; U = np.tile(np.asarray(up, float), (m, 1)); X = np.cross(D, U); bad = np.linalg.norm(X, axis=1) < .15; X[bad] = np.cross(D[bad], [0, 1., .02]); X /= np.linalg.norm(X, axis=1, keepdims=True); Z = np.cross(X, D); a = np.arange(n) / n * 2 * np.pi; c, s = np.cos(a), np.sin(a); e = 2 / power; c, s = np.sign(c) * np.abs(c) ** e, np.sign(s) * np.abs(s) ** e
        V = P[:, None] + X[:, None] * (R[:, :1] * c)[..., None] + Z[:, None] * (R[:, 1:] * s)[..., None]; i = np.arange(m * n).reshape(m, n); j = np.roll(i, -1, 1); self.raw(V.reshape(-1, 3), np.stack([i[:-1], j[:-1], j[1:], i[1:]], -1).reshape(-1, 4)[:, ::-1], mat, smooth_, T)
        if caps:
            for q, r in ((0, 1), (m - 1, -1)):
                self.raw(np.vstack([P[q], V[q]]), [[0, 1 + k, 1 + (k + 1) % n][::r] for k in range(n)], mat, False, T)
        return self

    def cyl(self, a, b, r0, r1, mat, n=20, bev=.0, T=None):
        a, b = np.asarray(a, float), np.asarray(b, float); d = b - a; L = np.linalg.norm(d); e = min(bev / L, .3) if bev else 0
        return self.tube([a, a + d * e, b - d * e, b], [r0 - bev, r0, r1, r1 - bev], mat, n, True, T=T, smooth_=n > 10) if bev else self.tube([a, b], [r0, r1], mat, n, True, T=T, smooth_=n > 10)

    def ball(self, c, r, mat, n=16, T=None):
        th = np.linspace(-np.pi / 2, np.pi / 2, n // 2 + 1); a = np.arange(n) / n * 2 * np.pi; V = np.stack([np.cos(th)[:, None] * np.cos(a), np.cos(th)[:, None] * np.sin(a), np.repeat(np.sin(th)[:, None], n, 1)], -1) * np.asarray(r, float) + np.asarray(c, float); i = np.arange(V.shape[0] * n).reshape(-1, n); j = np.roll(i, -1, 1); return self.raw(V.reshape(-1, 3), np.stack([i[:-1], j[:-1], j[1:], i[1:]], -1).reshape(-1, 4), mat, True, T)

    def grid(self, V, mat, smooth_=True, flip=False):
        a, b = V.shape[:2]; i = np.arange(a * b).reshape(a, b); F = np.stack([i[:-1, :-1], i[1:, :-1], i[1:, 1:], i[:-1, 1:]], -1).reshape(-1, 4); return self.raw(V.reshape(-1, 3), F[:, ::-1] if flip else F, mat, smooth_)

    def mirror(self, axis=0):
        o = Mesh(); V = np.concatenate(self.V); V[:, axis] *= -1; o.V, o.F, o.M, o.S, o.n = [V], [np.concatenate(self.F)[:, ::-1]], list(self.M), [np.concatenate(self.S)], self.n; return o


def pose(at=(0, 0, 0), rot=(0, 0, 0)):
    """4x4 from position and x, y, z rotations (applied in that order)."""
    (a, b, c) = rot; X = np.array([[1, 0, 0], [0, math.cos(a), -math.sin(a)], [0, math.sin(a), math.cos(a)]]); Y = np.array([[math.cos(b), 0, math.sin(b)], [0, 1, 0], [-math.sin(b), 0, math.cos(b)]]); Z = np.array([[math.cos(c), -math.sin(c), 0], [math.sin(c), math.cos(c), 0], [0, 0, 1]]); T = np.eye(4); T[:3, :3] = Z @ Y @ X; T[:3, 3] = at; return T


# ------------------------------------------------------------------------------------------------ vehicle roll
def roll_sim(half=(1.15, 1.25), mass=5200., v=17., spin=2.2, z0=None, mu=.62, T=9., dt=1 / 1200., trip=60.):
    """Side-on rigid box after it trips: plane y (travel) and z (up). Returns t, y, z, angle (radians, forward roll positive) at 120 Hz."""
    hw, hh = half; C = np.array([[sx * hw * a, sz * hh * b] for sx in (-1, 1) for sz in (-1, 1) for a, b in ((1, .72), (.8, 1.))]); I = mass * (hw * hw + hh * hh) / 3 * .9; y, z, a, vy, vz, w = 0., z0 or hh, 0., v, 1.0, spin; k, c = mass * 900., mass * 26.; out = []; n = int(T / dt)
    for i in range(n):
        if i % 10 == 0:
            out.append((i * dt, y, z, a))
        s, q = math.sin(a), math.cos(a); ry = C[:, 0] * q + C[:, 1] * s; rz = -C[:, 0] * s + C[:, 1] * q; pz = z + rz; d = np.maximum(-pz, 0); on = d > 0; fy = np.zeros(8); fz = np.zeros(8)
        if on.any():
            uy = vy + w * rz; uz = vz - w * ry; fz = np.where(on, np.maximum(k * d - c * uz, 0), 0); fy = -mu * fz * np.tanh(uy / .25)
        vy += dt * fy.sum() / mass; vz += dt * (fz.sum() / mass - G); w += dt * float((rz * fy - ry * fz).sum()) / I; w *= 1 - .12 * dt; y += dt * vy; z += dt * vz; a += dt * w
    return np.array(out)
