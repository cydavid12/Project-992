"""Crash physics for World/incidents.py. numpy only, no Blender. Every result is a cached, deterministic trajectory that can be read at any time t,
so a frame can be rendered alone. Metres, seconds, radians, kg. Event frame: +Y along the road, +X right, Z up. Heading 0 = +Y, positive = left turn."""
import math
import numpy as np

G = 9.81


def smooth(a, b, x):
    x = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)  # b < a gives a falling step
    return x * x * (3 - 2 * x)


def rot2(h):
    c, s = math.cos(h), math.sin(h)
    return np.array([[c, -s], [s, c]])


# ------------------------------------------------------------------------------------------------ cars
class Car:
    """Four-tyre planar car with friction circle, spring-damped roll and pitch that move the wheel loads, and a crushable outline.
    pos is the rear-axle centre (project convention). control(t, car) returns dict(steer, brake 0..1, drive m/s2, lock: tuple of 4 bools FR FL RR RL)."""

    def __init__(self, pos, heading, speed, control=None, L=4.72, W=1.84, WB=2.8, y0=-1.05, R=.335, mass=1450., cg=.47, h=.53, crush_k=650e3, name="car", yaw_rate=0.):
        self.name, self.L, self.W, self.WB, self.y0, self.R, self.m, self.h = name, L, W, WB, y0, R, mass, h
        self.b = cg * WB                                    # rear axle to centre of mass
        self.I = mass * (L * L + W * W) / 12 * .92
        self.control = control or (lambda t, c: {})
        self.hd, self.w = float(heading), float(yaw_rate)
        self.v = rot2(self.hd) @ [0., speed]
        self.p = np.asarray(pos, float)[:2] + rot2(self.hd) @ [0., self.b]
        self.roll = self.pitch = self.rollv = self.pitchv = 0.
        tr = W / 2 - .14
        self.wheels = np.array([[tr, WB - self.b], [-tr, WB - self.b], [tr, -self.b], [-tr, -self.b]])      # FR FL RR RL, about the centre of mass
        self.spin = np.zeros(4)
        # outline points every ~0.3 m with outward normals; corners rounded by 0.22 m in plan
        x, ya, yb, r = W / 2, y0 - self.b, y0 + L - self.b, .28
        P, N = [], []
        for (cx, cy), a0 in (((x - r, yb - r), 0.), ((-x + r, yb - r), math.pi / 2), ((-x + r, ya + r), math.pi), ((x - r, ya + r), 1.5 * math.pi)):
            for a in np.linspace(a0, a0 + math.pi / 2, 4):
                n = [math.cos(a), math.sin(a)]; P.append([cx + r * n[0], cy + r * n[1]]); N.append(n)
        Q, M = [], []
        for i in range(len(P)):
            a, b = np.array(P[i]), np.array(P[(i + 1) % len(P)]); k = max(1, int(np.linalg.norm(b - a) / .3))
            for j in range(k):
                Q.append(a + (b - a) * j / k); n = np.array(N[i]) * (1 - j / k) + np.array(N[(i + 1) % len(P)]) * j / k; M.append(n / np.linalg.norm(n))
        self.rim, self.rim_n = np.array(Q), np.array(M)
        self.k = crush_k / 3.                               # about three outline points share a corner hit
        self.dmax = np.zeros(len(Q)); self.a = np.zeros(2); self.hits = []
        self.log = []

    def world(self, q):
        return self.p + q @ rot2(self.hd).T

    def vel(self, r):
        return self.v + self.w * np.stack([-r[..., 1], r[..., 0]], -1)

    def step(self, t, dt, mu, F, T):
        """mu(points)->friction. F, T: contact force and torque already found for this step."""
        R = rot2(self.hd); c = self.control(t, self)
        steer, brake, drive, lock = c.get("steer", 0.), c.get("brake", 0.), c.get("drive", 0.), c.get("lock", (False,) * 4)
        W, kphi = self.m * G, self.h / G
        # loads follow the body motion, not the instantaneous acceleration
        ab = R.T @ self.a
        # body leans out of the turn and dives under braking: 1.5 Hz, 30 % damped
        for ax, key, gain in ((ab[0], "roll", -.055), (ab[1], "pitch", .030)):      # roll + = top to the right, pitch + = nose up
            x, v = getattr(self, key), getattr(self, key + "v"); wn = 2 * math.pi * 1.5
            v += dt * (wn * wn * (gain * ax / G - x) - 2 * .30 * wn * v); setattr(self, key, x + dt * v); setattr(self, key + "v", v)
        ay = np.clip(self.pitch / .030, -1.2, 1.2) * G; ax = np.clip(-self.roll / .055, -1.2, 1.2) * G
        fz = self.b / self.WB; lon = self.h / self.WB * ay / G; lat = self.h / self.W * ax / G
        N = np.array([(fz - lon) * (.5 - lat), (fz - lon) * (.5 + lat), (1 - fz + lon) * (.5 - lat), (1 - fz + lon) * (.5 + lat)]).clip(.02) * W
        r = self.wheels @ R.T; pw = self.p + r; vw = self.vel(r); m = mu(pw, t)
        slip = np.zeros(4); Fw = np.zeros((4, 2))
        for i in range(4):
            d = steer if i < 2 else 0.; Rw = rot2(self.hd + d); vx, vy = Rw.T @ vw[i]          # across, along the wheel
            s = math.hypot(vx, vy); cap = m[i] * N[i]
            if lock[i]:
                f = -cap * .88 * np.array([vx, vy]) / (s + .08); slip[i] = s
            else:
                al = math.atan2(vx, abs(vy) + .35); fy = -cap * math.tanh(11. / max(m[i], .15) * al * .9)
                share = drive * self.m / (2 if i > 1 else 1e9) if drive else 0.
                fl = share - brake * 1.05 * N[i] * math.tanh(vy / .25) - .012 * N[i] * math.tanh(vy / .2)
                q = math.hypot(fl, fy)
                if q > cap:
                    fl, fy = fl * cap / q, fy * cap / q
                f = np.array([fy, fl]); slip[i] = abs(vx) if abs(al) > .12 else 0.; self.spin[i] += vy / self.R * dt
            Fw[i] = Rw @ f
        tot = Fw.sum(0) + F - .45 * self.v * np.linalg.norm(self.v)
        self.a += (tot / self.m - self.a) * min(1, dt * 60)
        self.v = self.v + tot / self.m * dt
        self.w += (float(np.sum(r[:, 0] * Fw[:, 1] - r[:, 1] * Fw[:, 0])) + T) / self.I * dt
        self.p = self.p + self.v * dt; self.hd += self.w * dt
        return dict(slip=slip, N=N, pw=pw, vw=vw, steer=steer, brake=brake, lock=lock)

    def push(self, i, depth, k):
        """Crushing force of outline point i: stiff while it deepens, almost no spring-back."""
        if depth > self.dmax[i]:
            self.dmax[i] = depth; return k * depth
        d = self.dmax[i]; return k * d * max(0., 1 - (d - depth) / (.025 * d + 1e-4))


class Wall:
    """Barrier as a half plane: point p0, outward normal n (towards the road). soft: snow (force grows with depth and speed, no spring-back)."""

    def __init__(self, p0, n, mu=.32, soft=False, k=1., top=.81):
        self.p0, self.n = np.asarray(p0, float), np.asarray(n, float) / np.linalg.norm(n); self.mu, self.soft, self.k, self.top = mu, soft, k, top

    def act(self, car, t):
        q = car.world(car.rim); d = (self.p0 - q) @ self.n; F, T = np.zeros(2), 0.
        for i in np.nonzero(d > 0)[0]:
            r = q[i] - car.p; v = car.vel(r); vn = v @ self.n; tn = np.array([-self.n[1], self.n[0]]); vt = v @ tn
            if self.soft:
                # packed snow: resists being pushed in, hardly springs back, and grips whatever is buried in it
                f = (2e3 * d[i] + 250. * abs(vn) * min(1, d[i] * 4)) * self.k * smooth(.15, -.25, vn)
                g = self.n * f - v / (np.linalg.norm(v) + .25) * (6500. * min(d[i], .8) + 1500. * np.linalg.norm(v) * min(1, d[i] * 1.6)) * self.k
                car.dmax[i] = max(car.dmax[i], min(d[i] * .05, .05))
            else:
                f = car.push(i, d[i], car.k * self.k); g = f * self.n - self.mu * f * math.tanh(vt / .3) * tn
                if f > 2e3:
                    car.hits.append((t, i, *q[i], *(v - self.n * min(0, vn)), f))
            F += g; T += r[0] * g[1] - r[1] * g[0]
        return F, T


class Post:
    """Street post or hydrant of radius r that shears off after `give` metres of push at `force` newtons."""

    def __init__(self, p, r=.15, force=70e3, give=.10):
        self.p, self.r, self.force, self.give, self.broke, self.used, self.top = np.asarray(p, float), r, force, give, None, 0., .75

    def act(self, car, t):
        F, T = np.zeros(2), 0.
        if self.broke is not None:
            return F, T
        l = (self.p - car.p) @ rot2(car.hd); q = l - car.rim; j = np.linalg.norm(q, axis=1).argmin(); d = self.r - float(q[j] @ car.rim_n[j])
        if d <= 0 or np.linalg.norm(q[j]) > .5:
            return F, T
        f = min(self.force, 1.5e6 * d); n = -(rot2(car.hd) @ car.rim_n[j]); r = car.world(car.rim[j]) - car.p; v = car.vel(r); g = f * n
        car.dmax[j] = max(car.dmax[j], .55 * d); car.hits.append((t, j, *(car.p + r), *v, f))
        self.used += max(0., -(v @ n)) / 900.
        if self.used > self.give:
            self.broke = t; self.v = v
        return g, r[0] * g[1] - r[1] * g[0]


def pair(a, b, t):
    """Outline points of each car inside the other's rectangle; crush is shared, momentum is conserved by construction."""
    out = [np.zeros(2), 0., np.zeros(2), 0.]
    if np.linalg.norm(a.p - b.p) > (a.L + b.L) / 2 + 1:
        return out
    for A, B, ia, ib in ((a, b, 0, 2), (b, a, 2, 0)):
        RB = rot2(B.hd); q = A.world(A.rim); l = (q - B.p) @ RB; ya, yb = B.y0 - B.b, B.y0 - B.b + B.L
        D = np.stack([B.W / 2 - l[:, 0], B.W / 2 + l[:, 0], yb - l[:, 1], l[:, 1] - ya], 1); j = D.argmin(1); d = D[np.arange(len(D)), j]
        nn = np.array([[1, 0], [-1, 0], [0, 1], [0, -1]], float) @ RB.T
        for i in np.nonzero(d > 0)[0]:
            n = nn[j[i]]; tn = np.array([-n[1], n[0]]); ra, rb = q[i] - A.p, q[i] - B.p; va, vb = A.vel(ra), B.vel(rb); vt = (va - vb) @ tn
            f = A.push(i, d[i] * .5, A.k * .5); g = f * n - .35 * f * math.tanh(vt / .3) * tn
            k = np.linalg.norm(B.rim - l[i], axis=1).argmin(); B.dmax[k] = max(B.dmax[k], d[i] * .5)
            if f > 2e3:
                A.hits.append((t, i, *q[i], *va, f)); B.hits.append((t, int(k), *q[i], *vb, f))
            out[ia] += g; out[ia + 1] += ra[0] * g[1] - ra[1] * g[0]; out[ib] -= g; out[ib + 1] -= rb[0] * g[1] - rb[1] * g[0]
    return out


class Run:
    """Integrates cars, walls and pair contacts, then answers pose(car, t), crush(car, t) and marks(car)."""

    def __init__(self, cars, walls=(), mu=None, T=10., dt=1 / 900., keep=1 / 60.):
        self.cars, self.T, self.dt = cars, T, dt
        mu = mu or (lambda p, t: np.full(len(p), .95)); n = int(round(T / dt)); every = max(1, int(round(keep / dt))); self.keep = every * dt
        self.rows = {c.name: [] for c in cars}
        for s in range(n + 1):
            t = s * dt; FT = {id(c): [np.zeros(2), 0.] for c in cars}
            for c in cars:
                for w in walls:
                    f, q = w.act(c, t); FT[id(c)][0] += f; FT[id(c)][1] += q
            for i in range(len(cars)):
                for j in range(i + 1, len(cars)):
                    o = pair(cars[i], cars[j], t); FT[id(cars[i])][0] += o[0]; FT[id(cars[i])][1] += o[1]; FT[id(cars[j])][0] += o[2]; FT[id(cars[j])][1] += o[3]
            for c in cars:
                k = c.step(t, dt, mu, *FT[id(c)])
                if s % every == 0:
                    back = c.p - rot2(c.hd) @ [0, c.b]
                    self.rows[c.name].append([t, *back, c.hd, c.pitch, c.roll, *c.spin, k["steer"], k["brake"], float(np.linalg.norm(c.v)), c.w, c.dmax.sum(), *k["slip"], *k["N"], *k["pw"].ravel(), *k["vw"].ravel()])
        self.rows = {k: np.array(v) for k, v in self.rows.items()}
        self.by = {c.name: c for c in cars}
        for c in cars:                                      # hits arrive in step order; keep the hard ones
            c.hits = np.array(c.hits, float).reshape(-1, 7)

    def _at(self, name, t, cols):
        a = self.rows[name]; x = float(np.clip(t, 0, a[-1, 0])) / self.keep; i = min(int(x), len(a) - 2); f = x - i
        return a[i, cols] * (1 - f) + a[i + 1, cols] * f

    def pose(self, name, t):
        x, y, h, p, r, w0, w1, w2, w3, st, br, sp, w, cr = self._at(name, t, slice(1, 15))
        return dict(pos=(x, y, 0.), heading=h, pitch=p, roll=r, spin=(w0, w1, w2, w3), steer=st, brake=br, speed=sp, yaw_rate=w)

    def crush(self, name, t):
        end = self.rows[name][-1, 14]
        return float(self._at(name, t, slice(14, 15))[0] / end) if end > 1e-4 else 0.

    def hit_time(self, name):
        h = self.by[name].hits
        return float(h[0, 0]) if len(h) else None

    def rest_time(self, name, v=.15):
        a = self.rows[name]; k = np.nonzero(a[:, 12] > v)[0]
        return float(a[min(k[-1] + 1, len(a) - 1), 0]) if len(k) else 0.

    def slips(self, name):
        """t, slip speed (n,4), load (n,4), contact point (n,4,2), contact velocity (n,4,2)."""
        a = self.rows[name]; n = len(a)
        return a[:, 0], a[:, 15:19], a[:, 19:23], a[:, 23:31].reshape(n, 4, 2), a[:, 31:39].reshape(n, 4, 2)

    def footprint(self, name, t):
        q = self.pose(name, t); c = self.by[name]; x = c.W / 2
        return np.array(q["pos"][:2]) + np.array([[x, c.y0], [x, c.y0 + c.L], [-x, c.y0 + c.L], [-x, c.y0]]) @ rot2(q["heading"]).T


# ------------------------------------------------------------------------------------------------ loose pieces
def qmul(a, b):
    w, x, y, z = np.moveaxis(a, -1, 0); W, X, Y, Z = np.moveaxis(b, -1, 0)
    return np.stack([w * W - x * X - y * Y - z * Z, w * X + x * W + y * Z - z * Y, w * Y - x * Z + y * W + z * X, w * Z + x * Y - y * X + z * W], -1)


def qmat(q):
    w, x, y, z = np.moveaxis(q, -1, 0)
    return np.stack([np.stack([1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)], -1), np.stack([2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)], -1),
                     np.stack([2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)], -1)], -2)


class Pieces:
    """Tumbling boxes (or balls) thrown at time t0, one row each: air drag, bounces and Coulomb friction at the lowest corners, then sleep.
    half (n,3) half sizes; ball: radius taken from half[:,0]. ground(x, y)->z optional. carry: f(t)->(pos, velocity) for pieces still riding a truck."""

    def __init__(self, t0, pos, vel, half, omega=None, rest=.25, mu=.55, area_mass=.06, ball=False, T=8., dt=1 / 600., keep=1 / 60., seed=0, ground=None, q0=None, hold=.0):
        g = np.random.default_rng([seed, 77]); n = len(pos); self.n = n
        self.t0 = np.broadcast_to(np.asarray(t0, float), (n,)).copy(); p = np.array(pos, float); v = np.array(vel, float); self.half = h = np.broadcast_to(np.asarray(half, float), (n, 3)).copy()
        w = np.zeros((n, 3)) if omega is None else np.array(omega, float); q = np.tile([1., 0, 0, 0], (n, 1)) if q0 is None else np.array(q0, float)
        q /= np.linalg.norm(q, axis=1, keepdims=True); rest = np.broadcast_to(rest, (n,)); ground = ground or (lambda x, y: np.zeros_like(x)); self.keep = keep
        sg = np.array([[a, b, c] for a in (1, -1) for b in (1, -1) for c in (1, -1)], float); eps = .06 if not ball else 0
        sg = sg * (1 + eps * g.normal(0, 1, (n, 8, 3)).clip(-1.5, 1.5) * .5)
        Ii = 3. / np.stack([h[:, 1] ** 2 + h[:, 2] ** 2, h[:, 0] ** 2 + h[:, 2] ** 2, h[:, 0] ** 2 + h[:, 1] ** 2], 1) if not ball else np.repeat(2.5 / h[:, :1] ** 2, 3, 1)
        cd = np.broadcast_to(area_mass, (n,)); every = int(round(keep / dt)); steps = int(round(T / dt)); P, Q = [], []; asleep = np.zeros(n, bool); quiet = np.zeros(n)
        t_rel = 0.
        for s in range(steps + 1):
            if s % every == 0:
                P.append(p.astype(np.float32)); Q.append(q.astype(np.float32))
            live = ~asleep
            if not live.any():
                continue
            v[live, 2] -= G * dt; v[live] -= (cd[:, None] * np.linalg.norm(v, axis=1, keepdims=True) * v)[live] * dt
            p[live] += v[live] * dt
            dq = np.concatenate([np.zeros((n, 1)), w], 1); q[live] += (.5 * dt * qmul(dq, q))[live]; q /= np.linalg.norm(q, axis=1, keepdims=True)
            R = qmat(q); touched = np.zeros(n, bool)
            for _ in range(3 if not ball else 1):
                if ball:
                    r = np.zeros((n, 3)); r[:, 2] = -h[:, 0]
                else:
                    C = np.einsum("nij,nkj->nki", R, sg * h[:, None]); k = C[..., 2].argmin(1) if _ == 0 else (C[..., 2] + 1e3 * (np.arange(8)[None] == last[:, None])).argmin(1); last = k; r = C[np.arange(n), k]
                gz = ground(p[:, 0] + r[:, 0], p[:, 1] + r[:, 1]); pen = gz - (p[:, 2] + r[:, 2]); u = v + np.cross(w, r); on = (pen > 0) & live; touched |= on
                hit = on & (u[:, 2] < 0)
                if hit.any():
                    iw = lambda x: np.einsum("nij,nj->ni", R, Ii * np.einsum("nji,nj->ni", R, x))
                    zn = np.tile([0., 0, 1], (n, 1)); kn = 1 + np.einsum("ni,ni->n", np.cross(iw(np.cross(r, zn)), r), zn); e = np.where(u[:, 2] < -.6, rest, 0.); jn = -(1 + e) * u[:, 2] / kn
                    ut = u * [1, 1, 0]; st = np.linalg.norm(ut, axis=1); d = -ut / (st[:, None] + 1e-9); kt = 1 + np.einsum("ni,ni->n", np.cross(iw(np.cross(r, d)), r), d); jt = np.minimum(mu * jn, st / kt)
                    J = zn * jn[:, None] + d * jt[:, None]; J[~hit] = 0; v += J; w += iw(np.cross(r, J))
                p[on, 2] += pen[on] * .5
            near = touched & (np.linalg.norm(v, axis=1) < .5)
            w[touched] *= 1 - dt * (1.6 if ball else 5.); 
            if ball:
                v[touched, :2] *= 1 - dt * .45
            quiet = np.where(near & (np.linalg.norm(v, axis=1) + np.linalg.norm(w, axis=1) * h.max(1) < .22), quiet + dt, 0); asleep |= quiet > .12
        self.P, self.Q = np.array(P), np.array(Q); self.slept = asleep

    def at(self, t):
        """Positions, rotation matrices, velocities and mask of pieces already released."""
        x = (float(t) - self.t0) / self.keep; on = x >= 0; m = len(self.P) - 1; x = np.clip(x, 0, m - 1e-4); i = x.astype(int); f = (x - i)[:, None]; k = np.arange(self.n)
        a, b = self.P[i, k], self.P[i + 1, k]; qa, qb = self.Q[i, k], self.Q[i + 1, k]; qb = np.where((qa * qb).sum(1, keepdims=True) < 0, -qb, qb)
        q = qa * (1 - f) + qb * f; q /= np.linalg.norm(q, axis=1, keepdims=True)
        return a * (1 - f) + b * f, qmat(q), (b - a) / self.keep, on


def spray(run, name, n, seed, side_speed=2.2, up=2.4, size=(.004, .009), z=(.35, .85), share=.55, window=.35, **kw):
    """Pieces thrown from the real contact points: contact velocity plus a random burst, weighted by contact force."""
    g = np.random.default_rng([seed, n]); H = run.by[name].hits
    if not len(H):
        return None
    H = H[H[:, 0] < H[0, 0] + window]; k = g.choice(len(H), n, p=H[:, 6] / H[:, 6].sum()); h = H[k]
    pos = np.column_stack([h[:, 2:4] + g.normal(0, .10, (n, 2)), g.uniform(*z, n)])
    vel = np.column_stack([h[:, 4:6] * g.uniform(share, 1.05, (n, 1)) + g.normal(0, side_speed, (n, 2)), g.gamma(2., up / 2, n)])
    s = g.uniform(*size, n) if np.isscalar(size[0]) else np.column_stack([g.uniform(*q, n) for q in size]); half = np.column_stack([s, s * g.uniform(.6, 1, n), s * .6]) if s.ndim == 1 else s
    kw.setdefault("area_mass", .16)
    return Pieces(h[:, 0], pos, vel, half, omega=g.normal(0, 14, (n, 3)) / (1 + 6 * half.max(1, keepdims=True)), q0=g.normal(0, 1, (n, 4)), seed=seed, **kw)


# ------------------------------------------------------------------------------------------------ smoke, dust, powder, spray
_noise = {}


def noise3(n=64, seed=3):
    """Tileable cloud noise, mean 0, about unit range."""
    if (n, seed) not in _noise:
        g = np.random.default_rng(seed); f = np.fft.fftfreq(n) * n; k = np.sqrt(f[:, None, None] ** 2 + f[None, :, None] ** 2 + f[None, None, :] ** 2); k[0, 0, 0] = 1
        a = np.fft.ifftn(np.fft.fftn(g.normal(size=(n, n, n))) * k ** -1.75 * (k > 1.5)).real; _noise[n, seed] = (a / a.std()).astype(np.float32)
    return _noise[n, seed]


class Puffs:
    """Expanding, drifting puffs, closed form in t. Rows: t0, x, y, z, vx, vy, vz, amount (extinction x m3), size0."""

    def __init__(self, rows, wind=(.6, .3), rise=.35, grow=.55, life=5., drag=1.6, floor=True, heavy=0.):
        self.r = np.asarray(rows, float).reshape(-1, 9); self.wind = np.array([*wind, 0.]); self.rise, self.grow, self.life, self.drag, self.floor, self.heavy = rise, grow, life, drag, floor, heavy

    def at(self, t):
        r = self.r; a = t - r[:, 0]; k = (a > 0) & (a < self.life * 2.6); r, a = r[k], a[k]; e = (1 - np.exp(-self.drag * a)) / self.drag
        p = r[:, 1:4] + r[:, 4:7] * e[:, None] + self.wind * (a - e)[:, None]; s = r[:, 8] + self.grow * np.sqrt(a + .02)
        p[:, 2] += self.rise * a / (1 + .25 * a) - self.heavy * .5 * a * a / (1 + 1.2 * a)
        if self.floor:
            p[:, 2] = np.maximum(p[:, 2], s * .55)
        return p, s, r[:, 7] * np.exp(-(a / self.life) ** 1.4) * smooth(0, .06, a)

    def grid(self, t, voxel=.14, limit=1.6e6, detail=1., seed=0):
        """(origin, voxel, density array) or None. Detail noise drifts with the wind and boils slowly."""
        p, s, m = self.at(t); k = m > 1e-4; p, s, m = p[k], s[k], m[k]
        if not len(p):
            return None
        lo, hi = (p - 2.1 * s[:, None]).min(0), (p + 2.1 * s[:, None]).max(0); lo[2] = max(lo[2], 0.) if self.floor else lo[2]
        voxel = max(voxel, (np.prod(hi - lo) / limit) ** (1 / 3)); n = np.ceil((hi - lo) / voxel).astype(int) + 1; D = np.zeros(n, np.float32)
        ax = [lo[i] + np.arange(n[i]) * voxel for i in range(3)]
        for q, sg, a in zip(p, s, m):
            i0 = np.maximum(((q - 2.1 * sg - lo) / voxel).astype(int), 0); i1 = np.minimum(((q + 2.1 * sg - lo) / voxel).astype(int) + 2, n)
            if (i1 <= i0).any():
                continue
            g = [np.exp(-.5 * ((ax[i][i0[i]:i1[i]] - q[i]) / (sg * .72)) ** 2) for i in range(3)]
            D[i0[0]:i1[0], i0[1]:i1[1], i0[2]:i1[2]] += (a / (5.9 * sg ** 3)) * g[0][:, None, None] * g[1][None, :, None] * g[2][None, None, :]
        if detail:
            N = noise3(); d = self.wind * t; f = 0.
            for sc, w in ((9., .55), (3.6, .40), (1.5, .24)):
                ix = [(((ax[i] - d[i]) / sc + seed * .37 + t * .05 * (i == 2)) * 64 % 64) for i in range(3)]; ii = [np.floor(x).astype(int) % 64 for x in ix]
                f = f + w * N[np.ix_(*ii)]
            # noise carves the edges and thickens the cores instead of simply multiplying
            D *= np.clip(1 + detail * 1.15 * f, 0, 3.2).astype(np.float32); D = np.maximum(D - .012, 0)
        return lo, voxel, D


# ------------------------------------------------------------------------------------------------ the Porsche's reaction
class Ego:
    """Longitudinal and lateral plan for the Porsche. y(t) in the event frame; gap0 = distance from its rear axle to the event origin at t = 0."""

    def __init__(self, v0, gap0, t_react=1., decel=0., v_min=0., lane=0., shift=0., t_shift=0., shift_s=3., lift=.8, resume=None, accel=2.4, oncoming=False):
        self.sign = -1. if oncoming else 1.             # oncoming: the Porsche drives towards -Y of the event frame
        self.v0, self.gap0, self.k = v0, gap0, dict(t_react=t_react, decel=decel, v_min=v_min, lane=lane, shift=shift, t_shift=t_shift, shift_s=shift_s, lift=lift, resume=resume, accel=accel)
        dt = .01; T = np.arange(0, 40, dt); v, y, V, Y, A = v0, -gap0, [], [], []; a = 0.
        for t in T:
            want = 0.
            if t >= t_react and v > v_min:
                want = -lift if t < t_react + .35 else -decel
            elif t < t_react:
                want = 0.
            if resume is not None and t > resume:
                want = accel if v < v0 else 0.
            a += np.clip(want - a, -14 * dt, 14 * dt); V.append(v); Y.append(y); A.append(a); v = max(v + a * dt, 0.); y += v * dt
        self.T, self.V, self.Y, self.A = T, np.array(V), np.array(Y), np.array(A)

    def at(self, t):
        k = self.k; f = lambda a: float(np.interp(t, self.T, a)); x = (t - k["t_shift"]) / k["shift_s"]; u = np.clip(x, 0, 1); lat = k["lane"] + k["shift"] * u ** 3 * (10 - 15 * u + 6 * u * u)
        return dict(x=float(lat), y=self.sign * f(self.Y), heading=0. if self.sign > 0 else math.pi, speed=f(self.V), accel=f(self.A), brake=bool(f(self.A) < -1.1))

    def footprint(self, t):
        p = self.at(t); q = self.at(t + .05); dy = q["y"] - p["y"]; h = -math.atan2(q["x"] - p["x"], self.sign * max(self.sign * dy, .2)); x = 1.014
        return np.array([p["x"], p["y"]]) + np.array([[x, -1.06], [x, 3.51], [-x, 3.51], [-x, -1.06]]) @ rot2(h).T


def quad_gap(a, b):
    """Distance between two convex outlines, 0 when they overlap."""
    def sep(p, q):
        e = np.roll(p, -1, 0) - p; n = np.stack([e[:, 1], -e[:, 0]], 1); n /= np.linalg.norm(n, axis=1, keepdims=True)
        return max(float(((q - p[i]) @ n[i]).min()) for i in range(len(p)))
    if max(sep(a, b), sep(b, a)) <= 0:
        return 0.
    def pt(p, q):
        e = np.roll(q, -1, 0) - q; w = p[:, None] - q[None]; u = np.clip((w * e).sum(-1) / (e * e).sum(-1), 0, 1); return float(np.linalg.norm(w - u[..., None] * e, axis=-1).min())
    return min(pt(a, b), pt(b, a))
