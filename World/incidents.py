"""Crash events for other vehicles (never the Porsche). Plans are numpy only; build() needs Blender. See INCIDENTS_API.md."""
import math
import numpy as np
import incidents_sim as S

NONE = (False,) * 4
ALL = (True,) * 4
_cache = {}


class Event:
    """One planned incident. Times are seconds from the event start; the road direction of the event is +Y, right is +X."""

    def __init__(self, name, T, run, cars, **k):
        self.name, self.T, self.run, self.cars = name, T, run, cars
        self.pieces, self.puffs, self.ground, self.props, self.lights = [], [], [], [], []
        self.space, self.ego, self.reaction, self.lamps, self.side, self.places, self.form, self.rarity = {}, None, "", None, 1, (), "patch", "rare"
        self.__dict__.update(k)

    def lamp(self, car, t):
        """Lamp channels of a car at t: brake from the pedal, hazards some time after the hit."""
        c = self.cars[car]; p = self.run.pose(car, t); hz = c.get("hazard")
        on = float(hz is not None and t > hz and ((t - hz) * 1.5) % 1 < .55); turn = c.get("turn"); q = dict(brake=float(p["brake"] > .05), turn_l=on, turn_r=on)
        if turn and turn[1] < t < turn[2]:
            q["turn_" + turn[0]] = float((t * 1.5) % 1 < .55)
        return q

    def check(self, step=.05):
        """Smallest gap between the Porsche and any car or any piece larger than 0.12 m, with its time."""
        if self.ego is None:
            return None
        best = (1e9, 0, ""); big = [(n, p, np.nonzero(p.half.max(1) > .06)[0]) for n, p, *_ in self.pieces]
        for t in np.arange(0, self.T, step):
            f = self.ego.footprint(t)
            for c in self.cars:
                best = min(best, (S.quad_gap(f, self.run.footprint(c, t)), round(float(t), 2), c))
            for n, p, k in big:
                if len(k):
                    P, _, _, on = p.at(t); q = P[k][on[k]]
                    if len(q):
                        c0, h = f.mean(0), (f[1] - f[0]); L = np.linalg.norm(h); h = h / L; r = q[:, :2] - c0; a = np.abs(r @ h) - L / 2; b = np.abs(r @ [-h[1], h[0]]) - 1.014
                        g = np.hypot(a.clip(0), b.clip(0)) - p.half[k][on[k]].max(1); best = min(best, (float(max(g.min(), 0)), round(float(t), 2), n))
        return best


def _smoke(run, name, seed, rate=70., gain=1., vmin=2.5, surface=None, life=4.5, rows=None):
    """Smoke rows from sliding tyres: amount follows slip speed x load, as heat does. surface(p) scales it (0 on wet, 1 on dry)."""
    g = np.random.default_rng([seed, 31]); t, sl, N, P, V = run.slips(name); rows = [] if rows is None else rows
    for i in range(4):
        w = np.clip(sl[:, i] - vmin, 0, 14) * N[:, i] / 3500.; w = w * (surface(P[:, i]) if surface else 1.); acc = np.cumsum(w * run.keep) * rate / 10; k = np.nonzero(np.diff(np.floor(acc)) > 0)[0]
        for j in k:
            rows.append([t[j], P[j, i, 0], P[j, i, 1], .12, *(V[j, i] * .32 + g.normal(0, .5, 2)), g.uniform(.2, .8), gain * g.uniform(.5, 1.3), g.uniform(.16, .28)])
    return rows


def _trim(run, name, n, seed, **k):
    return S.spray(run, name, n, seed, side_speed=1.5, up=2.2, size=((.08, .32), (.05, .14), (.004, .012)), z=(.3, .7), share=.45, rest=.22, mu=.45, area_mass=.05, T=7., **k)


def _glass(run, name, n, seed, **k):
    return S.spray(run, name, n, seed, side_speed=2.4, up=2.6, size=(.0035, .009), z=(.55, 1.05), share=.4, rest=.30, mu=.6, area_mass=.22, T=4., **k)


def spin_barrier(surface="wet", side=1, seed=0):
    """A supercar steps out on a wet or dusty patch, spins and ends against the barrier. side=1: barrier on the right."""
    kick, t1, cs, t2, tb, mu = (.082, .472, -.183, .871, 2.335, .32) if surface == "wet" else (-.078, .793, .144, .801, 1.992, .45)
    lane, wall, dry = 3.5 * side, 7.3 * side, .8; y0, y1 = -54, -8; k_ = side

    def ctl(t, c):
        if t < .4:
            return dict(drive=.4)
        if t < .4 + t1:
            return dict(steer=k_ * kick, drive=2., lock=(0, 0, 1, 1))          # the rear lets go
        if t < .4 + t1 + t2:
            return dict(steer=k_ * cs)                                          # driver catches it too late
        if t < tb:
            return dict(steer=-k_ * cs * .4)
        return dict(brake=1., lock=ALL)
    car = S.Car((lane, -62), 0, 25, ctl, L=4.56, W=1.97, WB=2.65, y0=-.93, R=.345, cg=.42, h=.46, name="car")
    inside = lambda p: (p[:, 1] > y0) & (p[:, 1] < y1)
    run = S.Run([car], [S.Wall((wall, 0), (-side, 0))], mu=lambda p, t: np.where(inside(p), mu, dry), T=10, dt=1 / 450)
    rest = run.rest_time("car"); e = Event("spin_barrier", 10., run, {"car": dict(kind="exotic_gt", paint=(.50, .085, .008), damage=True, hazard=rest + 1.1, dark=("head",))}, side=side, form="branch", rarity="rare")
    e.surface = surface; h = run.hit_time("car")
    e.pieces = [("glass", _glass(run, "car", 260, seed + 1), "glass"), ("trim", _trim(run, "car", 11, seed + 2), "trim")]
    grip = lambda p: np.where(inside(p), 0., 1.)
    if surface == "wet":
        e.puffs = [("smoke", S.Puffs(_smoke(run, "car", seed, gain=.11, surface=grip), life=2.6), dict(color=(.80, .81, .83), density=1.)),
                   ("spray", S.Puffs(_smoke(run, "car", seed + 5, gain=.07, vmin=.5, surface=lambda p: 1 - grip(p)), life=1.0, rise=.1, heavy=2.0, grow=.5), dict(color=(.86, .88, .90), density=1.))]
    else:
        e.puffs = [("dust", S.Puffs(_smoke(run, "car", seed, gain=.07, vmin=.6, surface=lambda p: 1 - grip(p) + .1), life=4.2, rise=.16, grow=.62), dict(color=(.62, .47, .32), density=1.)),
                   ("smoke", S.Puffs(_smoke(run, "car", seed + 5, gain=.12, surface=grip), life=2.6), dict(color=(.80, .80, .80), density=1.))]
    e.ground = [("patch", dict(kind=surface, x=(lane - 1.9, lane + 1.9) if side > 0 else (lane - 1.9, lane + 1.9), y=(y0, y1)))]
    e.props = [("rail", dict(x=wall, y0=-60, y1=60, side=side, hit="car"))]
    e.ego = S.Ego(20, 78, t_react=1.0, decel=3.4, v_min=8.5, lane=0, shift=-.9 * side, t_shift=2.4, shift_s=2.6, resume=6.6)
    e.space = dict(lanes="two lanes the same way", length_m=150, width_m=9.5, note="origin 62 m past the point where the supercar is first seen; barrier 7.3 m from the Porsche's lane centre")
    e.reaction = "The supercar has just overtaken. Lift at 1.0 s, brake at 3.4 m/s2 (inside Motion's 3.5 limit) down to 8.5 m/s, move 0.9 m away inside its own lane from 2.4 s, pass slowly, accelerate from 6.6 s."
    return e


def merge_touch(side=1, seed=0):
    """Two ordinary cars touch where a lane ends: front corner against rear door, both stop with hazards on."""
    k = side

    def through(t, c):
        h = getattr(c, "t_hit", None)
        return dict(brake=.62 if t > 2.35 else 0., steer=k * (.012 if 2.0 < t < 2.5 else -.007 if 2.5 <= t < 3.3 else 0.))

    def merging(t, c):
        s = .036 if .35 < t < 1.30 else -.030 if 1.95 < t < 2.70 else 0.
        return dict(steer=k * s, brake=.55 if t > 2.5 else 0.)
    a = S.Car((0, -30), 0, 14.2, through, name="through"); b = S.Car((3.4 * k, -25.4), 0, 12.0, merging, name="merging", L=4.25, W=1.78, WB=2.6, y0=-.85, mass=1250)
    run = S.Run([a, b], mu=lambda p, t: np.full(len(p), .85), T=9, dt=1 / 600)
    h = run.hit_time("through") or 2.
    e = Event("merge_touch", 9., run, {"through": dict(kind="sedan", paint=(.012, .03, .085), damage=True, hazard=h + 2.6), "merging": dict(kind="compact", paint=(.36, .37, .38), damage=True, hazard=h + 3.4, turn=("l" if k > 0 else "r", 0., h))}, side=side, form="patch", rarity="rare")
    e.pieces = [("glass", _glass(run, "through", 200, seed + 3), "glass"), ("trim", _trim(run, "merging", 9, seed + 4), "trim")]
    e.puffs = [("smoke", S.Puffs(_smoke(run, "through", seed, gain=.4) + _smoke(run, "merging", seed + 1, gain=.4) + [[h, 1.7 * k, run.pose("through", h)["pos"][1] + 3, .6, 0, 4, .5, .25, .3]]), dict(color=(.80, .80, .80), density=1.))]
    e.ego = S.Ego(16, 62, t_react=2.2, decel=1.6, v_min=11, lane=-5.6 * k, resume=5., oncoming=True)
    e.space = dict(lanes="two merging lanes on the opposite carriageway (build with the Porsche's heading + pi) or in a side street", length_m=75, width_m=7.5, note="nothing of it comes closer than 1.5 m to the next lane")
    e.reaction = "Lift only (1.6 m/s2 to 11 m/s), hold the lane, carry on. The pair is oncoming; Porsche lane 5.6 m to the side."
    return e


def truck_spill(load="boxes", side=1, seed=0):
    """An open truck swerves; the straps on the outer row fail and part of the load slides off. It pulls over with hazards on."""
    k, v = side, 16.
    s = lambda t: k * (-.026 * math.sin(math.pi * (t - .2) / 1.) if .2 < t < 1.2 else .062 * math.sin(math.pi * (t - 1.2) / 1.05) if 1.2 <= t < 2.25 else -.040 * math.sin(math.pi * (t - 2.25) / 1.1) if 2.25 <= t < 3.35 else -.012 if 4. < t < 5.2 else .012 if 5.2 <= t < 6.4 else 0.)   # drifts out, snatches it back
    tr = S.Car((0, -38), 0, v, lambda t, c: dict(steer=s(t), brake=.0 if t < 3.4 else .34), L=7.47, W=2.3, WB=4.2, y0=-1.95, R=.46, mass=7200, cg=.45, h=1.25, name="truck")
    run = S.Run([tr], mu=lambda p, t: np.full(len(p), .8), T=11, dt=1 / 450); g = np.random.default_rng([seed, 9]); R = run.rows["truck"]
    ay = np.gradient(np.convolve(R[:, 13], np.ones(5) / 5, "same") * 0 + R[:, 3], R[:, 0]) * R[:, 12] * k          # + = turning away from the spill side
    t_fail = float(R[np.nonzero((ay > 2.6) & (R[:, 0] > 1.2))[0][0], 0])                      # friction (0.27 g) no longer holds the outer row
    hs = dict(boxes=(.30, .24, .21), hay=(.23, .46, .18), lemons=(.20, .28, .13))[load]; nx, ny, nz = dict(boxes=(3, 7, 3), hay=(4, 4, 4), lemons=(5, 7, 4))[load]; P0, Q0 = [], []
    for iz in range(nz):
        for iy in range(ny):
            for ix in range(nx):
                if iz == nz - 1 and g.random() < .3:
                    continue
                P0.append([(ix - (nx - 1) / 2) * hs[0] * 2.12, -1.35 + (iy + .5) * (4.6 / ny), 1.16 + hs[2] + iz * hs[2] * 2.02]); a = g.normal(0, .03); Q0.append([math.cos(a / 2), 0, 0, math.sin(a / 2)])
    P0, Q0 = np.array(P0), np.array(Q0); outer = P0[:, 0] * k; row = outer > outer.max() - .1; second = (outer > outer.max() - hs[0] * 2.4) & ~row; high = P0[:, 2] > 1.16 + hs[2] * 2.4; back = P0[:, 1] < 1.2
    go = (row & high & back) | (row & (g.random(len(P0)) < .45) & back) | (second & high & back & (g.random(len(P0)) < .4))

    def state(t0, p):
        q = run.pose("truck", t0); M = S.rot2(q["heading"]); w = run.pose("truck", min(t0 + .02, run.T)); u = (np.array(w["pos"][:2]) - q["pos"][:2]) / .02; r = M @ p[:2]
        return np.array([*(np.array(q["pos"][:2]) + r), p[2]]), np.array([*(u + q["yaw_rate"] * np.array([-r[1], r[0]])), 0.]), q["heading"]
    t0 = np.full(len(P0), 1e9); pos, vel, om, q0 = np.zeros_like(P0), np.zeros_like(P0), np.zeros_like(P0), Q0.copy()
    for i in range(len(P0)):
        if go[i]:
            t0[i] = t_fail + g.uniform(0, .30) + .22 * (P0[:, 2].max() - P0[i, 2]) + .12 * abs(P0[i, 1]); pp = P0[i].copy(); pos[i], vel[i], h = state(t0[i], pp)
            push = g.uniform(1.4, 2.6); r = S.rot2(h) @ [k, 0.]; vel[i, :2] += r * push; om[i] = [0, k * g.uniform(1.5, 3.5), g.normal(0, .8)]; q0[i] = S.qmul(np.array([math.cos(h / 2), 0, 0, math.sin(h / 2)]), Q0[i])
    pc = S.Pieces(t0, pos, vel, hs, omega=om, q0=q0, rest=.12 if load != "hay" else .2, mu=.5 if load != "hay" else .7, area_mass=.03, T=8., dt=1 / 500, seed=seed)
    pc.home, pc.home_q, pc.go = P0, Q0, go
    e = Event("truck_spill", 11., run, {"truck": dict(kind="inc_flatbed", hazard=5.0)}, side=side, form="patch", rarity="rare"); e.load, e.t_fail = load, t_fail; e.pieces = [(load, pc, load)]
    if load == "lemons":                                    # each fallen crate throws its fruit where it first lands
        rows = []
        for i in np.nonzero(go)[0]:
            z = pc.P[:, i, 2]; j = int(np.nonzero(z < .33)[0][0]) if (z < .33).any() else 20; vv = (pc.P[min(j, len(z) - 1), i] - pc.P[max(j - 3, 0), i]) / (min(3, max(j, 1)) * pc.keep)
            for _ in range(26):
                rows.append([t0[i] + j * pc.keep, *(pc.P[j, i] + g.normal(0, .12, 3) + [0, 0, .05]), *(vv * [1, 1, 0] * g.uniform(.6, 1.02) + g.normal(0, .8, 3) + [0, 0, 1.3])])
        r = np.array(rows); r[:, 3] = r[:, 3].clip(.06); e.pieces.append(("fruit", S.Pieces(r[:, 0], r[:, 1:4], r[:, 4:7], .032, ball=True, rest=.42, mu=.5, area_mass=.02, T=8., dt=1 / 400, seed=seed + 1), "lemon"))
    if load == "hay":
        rows = []
        for i in np.nonzero(go)[0]:
            for j in range(4, 100, 6):
                z = pc.P[j, i]; u = (pc.P[j + 1, i] - pc.P[j, i]) / pc.keep
                if z[2] < .6 and np.linalg.norm(u) > 2:
                    rows.append([t0[i] + j * pc.keep, *z, *(u * .4), .10, .22])
        e.puffs = [("chaff", S.Puffs(rows, life=2.6, rise=.15, grow=.5), dict(color=(.72, .58, .30), density=1.))]
    e.ego = S.Ego(18, 84, t_react=1.9, decel=2.2, v_min=12, lane=-4.6 * k, shift=-.4 * k, t_shift=2.4, resume=5.5, oncoming=True)
    e.space = dict(lanes="the opposite carriageway: the event drives towards the Porsche: build with the Porsche's heading + pi", length_m=150, width_m=9., note="load falls to the truck's outer side, away from the Porsche; needs 5 m of road or verge there")
    e.reaction = "Lift, brake gently (2.2 m/s2 to 12 m/s), move 0.4 m away from the centre line, carry on from 5.5 s."
    return e


def hydrant(side=1, seed=0):
    """A taxi drifts over the kerb, shears a hydrant and stops; water jets up."""
    k = side; post = S.Post((2.55 * k, 0.), r=.15, force=75e3, give=.12)
    ctl = lambda t, c: dict(steer=-k * .056 if .4 < t < 1.328 else k * .068 if 1.528 < t < 2.3 else 0., brake=0. if t < 2.05 else .8)
    c = S.Car((0, -22.5), 0, 10.5, ctl, name="taxi", mass=1600); run = S.Run([c], [post], mu=lambda p, t: np.full(len(p), .55), T=12, dt=1 / 600)
    if post.broke is None:
        raise RuntimeError("hydrant plan: the taxi missed the hydrant")
    e = Event("hydrant", 12., run, {"taxi": dict(kind="taxi_yellow", damage=True, hazard=run.rest_time("taxi") + 1.2)}, side=side, form="patch", rarity="rare", places=("new-york",)); e.t_break = post.broke
    v = post.v * .75; e.pieces = [("hydrant", S.Pieces([post.broke], [[2.55 * k, 0, .42]], [[v[0] + .8 * k, v[1], 2.4]], (.13, .13, .36), omega=[[-7., 1., 2.]], rest=.2, mu=.5, area_mass=.002, T=8., seed=seed), "hydrant"),
                                  ("glass", _glass(run, "taxi", 90, seed + 6), "glass"), ("trim", _trim(run, "taxi", 5, seed + 7), "trim")]
    e.jet = Jet((2.55 * k, 0., .12), post.broke, seed=seed); e.kerb = 1.75 * k
    e.props = [("hydrant", dict(x=2.55 * k, y=0., until=post.broke))]; e.ground = [("puddle", dict(center=(2.2 * k, -.5), t0=post.broke, speed=1.1, limit=6.5))]
    e.ego = S.Ego(12, 47, t_react=1.7, decel=3., v_min=5.5, lane=-3.4 * k, shift=-.7 * k, t_shift=2.4, shift_s=2.4, resume=6.5)
    e.space = dict(lanes="kerb lane plus a 3 m pavement kept empty of people", length_m=55, width_m=12, note="kerb 1.75 m from the taxi's lane centre; jet about 9 m high, drops fall within 6 m; keep awnings clear")
    e.reaction = "Lift at 1.7 s, brake at 3 m/s2 to 5.5 m/s, move 0.7 m away from the kerb, wipers on for two strokes, carry on from 6.5 s."
    return e


class Jet:
    """Water from a sheared hydrant as a closed form: every drop is launched on a fixed clock and follows gravity with air drag."""

    def __init__(self, p, t0, speed=16.5, rate=13000, seed=0):
        self.p, self.t0, self.speed, self.rate, self.seed = np.array(p), t0, speed, rate, seed

    def _launch(self, j, spread):
        g = np.random.default_rng([self.seed, 4]); tab = getattr(self, "_tab", None)
        if tab is None:
            tab = self._tab = g.normal(0, 1, (8191, 5))
        r = tab[(j * 7) % 8191]; tj = j / self.rate; gust = 1 + .05 * np.sin(tj * 5.1) + .04 * np.sin(tj * 12.7 + 1)
        v = np.stack([r[:, 0] * spread * self.speed + .5 * np.sin(tj * 2.3), r[:, 1] * spread * self.speed + .5 * np.sin(tj * 1.7 + 2), self.speed * gust * (1 - .11 * np.abs(r[:, 2]))], 1)
        return tj, v, r

    def drops(self, t, spread=.050):
        """pos, vel, size of drops in the air."""
        x = t - self.t0
        if x <= 0:
            return np.zeros((0, 3)), np.zeros((0, 3)), np.zeros(0)
        j = np.arange(max(0, int((x - 3.4) * self.rate)), int(x * self.rate)); tj, v, r = self._launch(j, spread); a = x - tj; k = .22 + .55 * np.abs(r[:, 3]); e = np.exp(-k * a); wind = np.array([.8, .3, 0])
        vt = np.array([0, 0, -S.G]) / k[:, None] + wind; p = self.p + vt * a[:, None] + (v - vt) * ((1 - e) / k)[:, None]; u = vt + (v - vt) * e[:, None]; on = p[:, 2] > 0
        return p[on], u[on], (.0035 + .006 * np.abs(r[:, 4]))[on] * (1 + 1.2 * np.exp(-a[on] * 3))

    def mist(self, t):
        """Puffs (p, size, amount) of the white core, the broken crown and the splash at the ground."""
        x = t - self.t0
        if x <= 0:
            return np.zeros((0, 3)), np.zeros(0), np.zeros(0)
        n = 85.; j = np.arange(max(0, int((x - 3.) * n)), int(x * n)); tj, v, r = self._launch(j * 61, .035); tj = j / n; a = x - tj; k = .45; e = np.exp(-k * a); wind = np.array([.9, .35, 0]); vt = np.array([0, 0, -S.G / k]) + wind
        p = self.p + vt * a[:, None] + (v - vt) * ((1 - e) / k)[:, None]; on = p[:, 2] > .05; s = .06 + .17 * a; m = .020 + .010 * a
        q, ss, mm = p[on], s[on], (m * np.exp(-(a / 1.6) ** 2))[on]
        g = np.random.default_rng([self.seed, int(t * 30)]); f = min(1., max(0., (x - 1.6) / .8)); n2 = int(34 * f)
        if n2:
            th, rr = g.uniform(0, 6.283, n2), np.abs(g.normal(0, 1.5, n2)); q = np.concatenate([q, np.stack([self.p[0] + rr * np.cos(th) + .8, self.p[1] + rr * np.sin(th) + .3, g.uniform(.08, .28, n2)], 1)]); ss = np.concatenate([ss, g.uniform(.25, .50, n2)]); mm = np.concatenate([mm, np.full(n2, .008)])
        return q, ss, mm


class JetPuffs(S.Puffs):
    def __init__(self, jet):
        self.jet, self.wind, self.floor = jet, np.array([.9, .35, 6.]), True

    def at(self, t):
        return self.jet.mist(t)


def snowbank(side=1, seed=0):
    """A car runs wide on packed snow and slides nose first into the bank in a burst of powder."""
    k = side; bank = 3.6 * k
    ctl = lambda t, c: dict(steer=0. if t < .5 else -k * .105 if t < 1.24 else k * .084 if t < 2.0 else 0., brake=0. if t < 2.0 else 1., lock=(0, 0, 1, 1) if .8 < t < 1.22 else ALL if t >= 2.0 else NONE)
    c = S.Car((0, -28), 0, 12.2, ctl, name="car", L=4.75, W=1.86, WB=2.85, y0=-1.0, mass=1650); w = S.Wall((bank, 0), (-k, 0), soft=True, k=1.)
    run = S.Run([c], [w], mu=lambda p, t: np.full(len(p), .24), T=10, dt=1 / 600); g = np.random.default_rng([seed, 12])
    q = [run.footprint("car", t) for t in np.arange(0, 10, .02)]; dp = np.array([(f[:, 0] * k).max() - 3.6 for f in q]); i0 = int(np.nonzero(dp > .05)[0][0]) if (dp > .05).any() else None
    if i0 is None:
        raise RuntimeError("snowbank plan: the car never reached the bank")
    e = Event("snowbank", 10., run, {"car": dict(kind="estate", paint=(.16, .012, .010), hazard=run.rest_time("car") + 1.0, damage=False)}, side=side, form="patch", rarity="uncommon", places=("swiss-alps", "norway")); e.t_hit = i0 * .02; e.depth = float(dp.max()); rows, ch = [], []
    for i in range(i0, len(q)):
        sp = run.pose("car", i * .02)["speed"]; n = g.poisson(max(0, sp - .6) * .30)
        for _ in range(n):
            f = q[i]; j = np.argsort(-f[:, 0] * k)[:2]; u = g.random(); a = f[j[0]] * u + f[j[1]] * (1 - u); h = run.pose("car", i * .02)["heading"]; d = S.rot2(h) @ [0, 1.]
            rows.append([i * .02, a[0], a[1], g.uniform(.3, 1.1), d[0] * sp * .45 + g.normal(0, .9), d[1] * sp * .45 + g.normal(0, .9), g.uniform(.8, 3.2) * min(1, sp / 6), g.uniform(.25, .8), g.uniform(.16, .30)])
            for _ in range(3):
                ch.append([i * .02, a[0], a[1], g.uniform(.4, 1.1), d[0] * sp * .5 + g.normal(0, 1.1), d[1] * sp * .5 + g.normal(0, 1.1), g.uniform(.8, 3.6) * min(1, sp / 6), g.uniform(.015, .09)])
    e.puffs = [("powder", S.Puffs(rows + _smoke(run, "car", seed, gain=.10, vmin=.5), life=3.2, rise=.05, grow=.55, heavy=.5), dict(color=(.93, .95, .98), density=1.))]
    ch = np.array(ch); s = ch[:, 7]; e.pieces = [("chunks", S.Pieces(ch[:, 0], ch[:, 1:4], ch[:, 4:7], np.column_stack([s, s * .8, s * .65]), omega=g.normal(0, 5, (len(ch), 3)), rest=.02, mu=.8, area_mass=.12, T=5., dt=1 / 400, seed=seed), "snow")]
    e.bank = dict(x=bank, side=k, y0=-30, y1=30); e.ego = S.Ego(14, 52, t_react=1.3, decel=2.1, v_min=7.5, lane=-3.5 * k, shift=-.3 * k, t_shift=2.4, resume=6.5)
    e.space = dict(lanes="outside of a bend or a straight with a ploughed bank at least 1 m high", length_m=70, width_m=8, note="bank face 3.6 m from the car's lane centre, 3 m deep")
    e.reaction = "Lift at 1.3 s, brake softly (2.1 m/s2 to 7.5 m/s, ABS limit on snow is about 2.4), keep the wheel straight, carry on from 6.5 s."
    return e


EVENTS = {"spin_wet": lambda **k: spin_barrier("wet", **k), "spin_dust": lambda **k: spin_barrier("dust", **k), "merge_touch": merge_touch, "spill_boxes": lambda **k: truck_spill("boxes", **k),
          "spill_hay": lambda **k: truck_spill("hay", **k), "spill_lemons": lambda **k: truck_spill("lemons", **k), "hydrant": hydrant, "snowbank": snowbank}
AFTERMATH = ("spin_wet", "spin_dust", "merge_touch", "snowbank")


def plan(name, side=1, seed=0):
    """side=1 right-hand traffic layout, -1 mirrored. The physics is run once and cached."""
    if name not in EVENTS:
        raise ValueError(f"unknown incident {name!r}; known: {sorted(EVENTS)}")
    key = (name, side, seed)
    if key not in _cache:
        _cache[key] = EVENTS[name](side=side, seed=seed); _cache[key].key = name
    return _cache[key]


def build(event, **k):
    """Create the Blender objects. See incidents_fx.Scene."""
    import incidents_fx
    return incidents_fx.Scene(event, **k)


def aftermath(kind="barrier", **k):
    import incidents_fx
    return incidents_fx.Aftermath(kind, **k)
