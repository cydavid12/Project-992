"""Loop-closing traffic planning (w27). numpy only, no Blender.

Everything repeats after T = 60 s: at time T the set of (vehicle look, position, wheel phase) equals the set at time 0.
Two cases:
  Stream  a finite stretch (side street, crossing, fixed view). Vehicles enter at s=0 and leave at s=length, both out of
          sight, obey signals and never overlap. Vehicle copy k at time T is copy k+1 at time 0.
  Lap     the ego road, whose scenery repeats every `lap` metres. Oncoming cars cover whole laps per loop; cars travelling with the
          ego keep station with a slow periodic drift.
"""
import math
import numpy as np

T = 60.
# kind weights, body colours (linear), side of the road, usual dirt; colour names index PAINTS
PAINTS = {"white": (.62, .62, .60), "pearl": (.55, .54, .50), "silver": (.36, .37, .38), "grey": (.085, .09, .095), "graphite": (.035, .037, .04), "black": (.008, .008, .009),
          "navy": (.010, .022, .060), "blue": (.02, .075, .22), "red": (.26, .012, .012), "maroon": (.075, .010, .014), "green": (.018, .05, .032), "sand": (.32, .26, .18),
          "cream": (.60, .52, .36), "taxi_yellow": (.72, .33, .012), "bus_blue": (.02, .10, .20), "bus_green": (.05, .16, .07), "orange": (.62, .13, .01), "teal": (.02, .12, .13)}
COMMON = dict(white=.25, silver=.16, grey=.17, graphite=.12, black=.15, navy=.05, blue=.04, red=.04, green=.01, sand=.01)
MIXES = {
    "tokyo": dict(side="left", dirt=.08, kinds=dict(taxi_black=.26, kei=.18, compact=.14, sedan=.14, estate=.06, suv=.07, van=.08, box_truck=.05, city_bus=.02), paints=dict(COMMON, white=.34, pearl=.10)),
    "newyork": dict(side="right", dirt=.22, kinds=dict(taxi_yellow=.26, sedan=.20, suv=.30, van=.10, box_truck=.07, city_bus=.04, compact=.03), paints=COMMON),
    "miami": dict(side="right", dirt=.05, kinds=dict(suv=.34, sedan=.28, compact=.10, exotic_gt=.05, exotic_mid=.04, van=.07, estate=.02, taxi_yellow=.04, city_bus=.03, box_truck=.03), paints=dict(COMMON, white=.36, red=.07, blue=.06)),
    "dubai": dict(side="right", dirt=.14, kinds=dict(suv=.44, sedan=.26, taxi_cream=.12, exotic_mid=.04, exotic_gt=.05, van=.05, coach=.02, box_truck=.02), paints=dict(COMMON, white=.48, pearl=.12, sand=.05)),
    "amalfi": dict(side="right", dirt=.16, kinds=dict(compact=.56, kei=.0, estate=.10, sedan=.08, suv=.10, van=.10, coach=.04, box_truck=.02), paints=dict(COMMON, red=.10, blue=.08, sand=.04)),
    "alps": dict(side="right", dirt=.40, kinds=dict(estate=.30, suv=.32, compact=.16, van=.10, coach=.06, box_truck=.03, snowplough=.03), paints=COMMON),
    "norway": dict(side="right", dirt=.42, kinds=dict(estate=.32, suv=.30, compact=.14, van=.12, box_truck=.07, coach=.05), paints=COMMON),
    "iceland": dict(side="right", dirt=.55, kinds=dict(suv=.52, compact=.16, estate=.10, van=.10, coach=.07, box_truck=.05), paints=COMMON),
    "elysium": dict(side="right", dirt=.0, kinds=dict(sedan=.4, exotic_gt=.2, exotic_mid=.2, suv=.2), paints=dict(white=.5, pearl=.3, silver=.2)),
    "nocturne": dict(side="right", dirt=.10, kinds=dict(taxi_white=.20, sedan=.34, suv=.18, compact=.10, van=.08, city_bus=.05, box_truck=.05), paints=dict(COMMON, black=.34, graphite=.2, white=.10)),
}
MIXES["new-york"], MIXES["swiss-alps"] = MIXES["newyork"], MIXES["alps"]
FIXED = {"taxi_yellow": "taxi_yellow", "taxi_cream": "cream", "snowplough": "orange", "taxi_suv": "taxi_yellow"}
LENGTH = dict(sedan=4.72, compact=4.08, estate=4.74, suv=4.64, kei=3.4, van=5.95, exotic_mid=4.55, exotic_gt=4.7, taxi_yellow=4.72, taxi_white=4.74, taxi_cream=4.72,
              taxi_black=4.4, box_truck=7.5, city_bus=12., coach=12., snowplough=8.4, hatch=4.08, suv_large=4.72, kei_van=3.4, delivery_van=5.95, taxi_suv=4.64, ski_bus=12.5, three_wheeler=2.75, scooter=1.95, scooter_box=1.95, motorcycle=2.15)
FRONT = dict(city_bus=8.7, coach=8.8, box_truck=5.6, snowplough=7.1, van=4.8, kei=3.1, kei_van=3.1, delivery_van=4.8, ski_bus=8.8, three_wheeler=2.1, scooter=1.55, scooter_box=1.55, motorcycle=1.8)     # rear axle to nose
HEAVY = ("city_bus", "coach", "box_truck", "snowplough", "ski_bus")


# Regional variants drawn after the main choice, from the vehicle's own seed, so older plans keep their timing: kind -> ((variant, share), ...)
VARIANTS = {"": {"compact": (("hatch", .5),), "van": (("delivery_van", .5),)},
            "tokyo": {"kei": (("kei_van", .35),), "compact": (("hatch", .3), ("scooter_box", .15)), "van": (("delivery_van", .5),)},
            "newyork": {"taxi_yellow": (("taxi_suv", .5),), "van": (("delivery_van", .65),), "compact": (("hatch", .3), ("scooter_box", .3))},
            "amalfi": {"compact": (("hatch", .30), ("scooter", .18), ("three_wheeler", .10), ("motorcycle", .06)), "van": (("delivery_van", .4),)},
            "dubai": {"suv": (("suv_large", .45),), "van": (("delivery_van", .5),)}, "iceland": {"suv": (("suv_large", .40),), "compact": (("hatch", .5),)},
            "alps": {"coach": (("ski_bus", .7),), "compact": (("hatch", .5),), "suv": (("suv_large", .12),)}, "elysium": {}}
VARIANTS["new-york"], VARIANTS["swiss-alps"] = VARIANTS["newyork"], VARIANTS["alps"]


def variant(region, kind, seed):
    q = np.random.default_rng([int(seed), 6]).random()
    for k, p in VARIANTS.get(region, VARIANTS[""]).get(kind, ()):
        if q < p:
            return k
        q -= p
    return kind


def look(region, r, light_only=False):
    """One vehicle's appearance: kind, paint, seed, dirt."""
    m = MIXES[region]
    k = {a: b for a, b in m["kinds"].items() if b > 0 and not (light_only and a in HEAVY)}
    kind = str(r.choice(list(k), p=np.array(list(k.values())) / sum(k.values())))
    p = m["paints"]
    name = FIXED.get(kind) or str(r.choice(list(p), p=np.array(list(p.values())) / sum(p.values())))
    if kind == "taxi_black" and region == "tokyo":
        name = str(r.choice(["graphite", "navy", "black"]))
    if kind == "taxi_white":
        name = "white"
    if kind == "box_truck":
        name = str(r.choice(["white", "blue", "silver", "teal"], p=[.6, .15, .15, .1]))
    if kind in ("city_bus", "coach"):
        name = str(r.choice(["bus_blue", "bus_green", "white", "silver"] if kind == "city_bus" else ["white", "silver", "maroon", "graphite"]))
    seed = int(r.integers(1 << 30)); kind = variant(region, kind, seed)
    return dict(kind=kind, paint=PAINTS[name], seed=seed, dirt=float(np.clip(m["dirt"] * r.uniform(.5, 1.6), 0, 1)))


class Path:
    """Arc-length polyline; lane offset is positive to the right of travel."""

    def __init__(self, points, offset=0., closed=False):
        P = np.asarray(points, float)
        if closed and np.linalg.norm(P[0] - P[-1]) > 1e-6:
            P = np.vstack([P, P[:1]])
        g = np.gradient(P, axis=0)
        if closed:
            g[0] = g[-1] = P[1] - P[-2]
        g[:, 2] = 0; g /= np.linalg.norm(g, axis=1, keepdims=True)
        self.P = P + offset * np.stack([g[:, 1], -g[:, 0], 0 * g[:, 0]], 1)
        self.u = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(self.P, axis=0), axis=1))])
        self.length, self.closed = float(self.u[-1]), closed

    def pos(self, s):
        if self.closed:
            s = s % self.length
        q = np.array([np.interp(s, self.u, self.P[:, i]) for i in range(3)])
        if s < 0:
            q = q + s * _unit(self.P[1] - self.P[0])
        if s > self.length:
            q = q + (s - self.length) * _unit(self.P[-1] - self.P[-2])
        return q

    def pose(self, s, wheelbase=2.7):
        """Rear-axle position, heading and pitch: both axles sit on the path, so bodies follow bends and crests."""
        a, b = self.pos(s), self.pos(s + wheelbase)
        d = b - a
        return a, math.atan2(-d[0], d[1]), math.atan2(d[2], math.hypot(d[0], d[1]))


def _unit(v):
    return v / np.linalg.norm(v)


class Unit:
    """One vehicle on a path. s(t) metres for any t; visible(t); phase-safe rolled distance."""

    def __init__(self, look, path, s, visible, advance):
        self.look, self.path, self.s, self.visible, self.advance = look, path, s, visible, advance

    def braking(self, t):
        h = .15
        a = (self.s(t + h) - 2 * self.s(t) + self.s(t - h)) / h ** 2
        v = abs(self.s(t + h) - self.s(t - h)) / (2 * h)
        return bool(a < -.7 or v < .15)

    def speed(self, t):
        return (self.s(t + .05) - self.s(t - .05)) / .1

    def rolled(self, t, R):
        """Wheel angle in radians, adjusted by under half a turn per loop so that it closes."""
        n = round(self.advance / (2 * math.pi * R))
        return self.s(t) * (2 * math.pi * n / self.advance if self.advance and n else 1 / R)


def stream(path, region, speed, count, seed=0, stops=(), t_period=T, light_only=False, looks=None):
    """`count` vehicles enter per period. stops: [(s_line, t_red, t_green)] with 0 <= t_red < t_green <= T + t_red.
    Car following is Newell's rule (each car repeats its leader's path, delayed and set back), which keeps the plan periodic.
    Raises ValueError if the queue cannot clear within one period."""
    r = np.random.default_rng([seed, 21])
    looks = looks or [look(region, r, light_only) for _ in range(count)]
    count = len(looks)
    dt = .05; m = int(round(t_period / dt)); n_per = 5 + int(path.length / speed / t_period)
    slots = (np.arange(count) + r.uniform(-.28, .28, count)) * t_period / count
    vf = speed * r.uniform(.94, 1.06, count)
    tt = np.arange(-2 * m, n_per * m) * dt                        # common clock
    lead, rows, L_lead = None, {}, 0.
    for q in range(-2 * count, (n_per - 1) * count):
        i, p = q % count, q // count
        nose = FRONT.get(looks[i]["kind"], 3.7)
        free = vf[i] * (tt - slots[i] - p * t_period)
        x = free.copy()
        for line, red, green in stops:
            lim = line - nose - .6
            for j in range(-3, n_per + 1):
                a, b = red + j * t_period, green + j * t_period
                # the car stops if it has not yet passed the line when the light turns red
                now = np.interp(a, tt, x)
                if now < lim:
                    held = np.where(tt < b, np.minimum(x, lim), x)
                    k = np.searchsorted(tt, b); late = max(0., np.interp(b, tt, x) - lim)
                    if late > 0:
                        go = tt >= b
                        held[go] = np.minimum(x[go], lim + vf[i] * np.maximum(tt[go] - b - .8, 0))
                    x = held
        if lead is not None:
            tau, gap = 1.25, L_lead + nose + 2.2
            x = np.minimum(x, np.interp(tt - tau, tt, lead) - gap)
        x = np.maximum.accumulate(x)
        lead, L_lead = x, LENGTH[looks[i]["kind"]] - nose       # tail overhang behind the rear axle
        rows[(i, p)] = x
    units = []
    ker = np.exp(-.5 * (np.arange(-140, 141) * dt / 1.7) ** 2); ker /= ker.sum()
    P0 = n_per - 3
    for i in range(count):
        a, b = rows[(i, P0 - 1)], rows[(i, P0)]
        inside = (b > -30) & (b < path.length + 30)
        err = np.abs(np.interp(tt - t_period, tt, a) - b)[inside & (tt > tt[0] + t_period + 5) & (tt < tt[-1] - 5)]
        if len(err) and err.max() > .02:
            raise ValueError(f"traffic does not settle into a {t_period:.0f} s cycle (drift {err.max():.2f} m): fewer vehicles or a longer green")
        x = np.convolve(np.pad(b, 140, mode="reflect", reflect_type="odd"), ker, "valid")
        t_in, t_out = tt[np.searchsorted(x, 0.)], tt[min(len(tt) - 1, np.searchsorted(x, path.length))]
        base = P0 * t_period
        # clock tau: scene time t shows this vehicle's life at base + t + k*T
        for k in range(math.floor((t_in - base - t_period) / t_period), math.ceil((t_out - base) / t_period) + 1):
            sh = base + k * t_period
            if t_out < sh or t_in > sh + t_period:
                continue
            f = lambda t, x=x, sh=sh: float(np.interp(t + sh, tt, x))
            units.append(Unit(looks[i], path, f, lambda t, f=f: 0. <= f(t) <= path.length, 0.))
            units[-1].chain = (i, k)
    return units


def oncoming(path, region, count, seed=0, laps=1, repeat=1, s_shift=0., light_only=False, looks=None, min_gap=35.):
    """Opposite-lane cars on the ego lap. `path` runs in THEIR direction and repeats (closed circuit or repeating straight).
    Speed = laps*length/(repeat*T); with repeat > 1 the same look appears every length/repeat metres."""
    if laps < 1 or repeat < 1:
        raise ValueError("laps and repeat must be at least 1")
    r = np.random.default_rng([seed, 22]); L = path.length; seg = L / repeat; v = laps * seg / T
    if seg / count < min_gap:
        raise ValueError(f"{count} cars per {seg:.0f} m leaves under {min_gap} m each")
    looks = looks or [look(region, r, light_only) for _ in range(count)]
    slot = seg / len(looks); jit = max(0., (slot - min_gap) / slot) * .5
    out = []
    for i, k in enumerate(looks):
        s0 = s_shift + (i + r.uniform(-jit, jit)) * slot
        for c in range(repeat):
            out.append(Unit(k, path, lambda t, s0=s0 + c * seg: s0 + v * t, lambda t: True, laps * seg))
    return out


def companions(path, region, ego_s, offsets, seed=0, drift=3., advance=None, light_only=True, looks=None):
    """Cars travelling with the ego: ego_s(t) + offset + slow periodic drift. ego_s must advance one lap in T."""
    r = np.random.default_rng([seed, 23]); out = []
    adv = advance if advance is not None else ego_s(T) - ego_s(0.)
    for i, o in enumerate(offsets):
        k = looks[i] if looks else look(region, r, light_only)
        n, a, ph = int(r.integers(1, 3)), drift * r.uniform(.6, 1.), r.uniform(0, 2 * math.pi)
        out.append(Unit(k, path, lambda t, o=o, n=n, a=a, ph=ph: ego_s(t) + o + a * math.sin(2 * math.pi * n * t / T + ph), lambda t: True, adv))
    return out


def check(units, step=.25, closure=.03):
    """Raise if any two vehicles on the same path overlap, or if the set of poses at T differs from t = 0. Returns statistics."""
    paths = {}
    for u in units:
        paths.setdefault(id(u.path), []).append(u)
    worst = 1e9; amax = 0.
    for us in paths.values():
        L = us[0].path.length
        for t in np.arange(0, T, step):
            x = sorted((u.s(t) % L if u.path.closed else u.s(t), u.look["kind"]) for u in us if u.visible(t))
            pairs = list(zip(x[:-1], x[1:])) + ([(x[-1], (x[0][0] + L, x[0][1]))] if us[0].path.closed and len(x) > 1 else [])
            for (a, ka), (b, kb) in pairs:
                gap = (b - (LENGTH[kb] - FRONT.get(kb, 3.7))) - (a + FRONT.get(ka, 3.7))
                worst = min(worst, gap)
        key = lambda t: sorted((u.look["seed"], round((u.s(t) % L if u.path.closed else u.s(t)) + 1e-9, 3)) for u in us if u.visible(t))
        A, B = key(0.), key(T)
        if [a[0] for a in A] != [b[0] for b in B] or any(min(abs(a[1] - b[1]), abs(abs(a[1] - b[1]) - L)) > closure for a, b in zip(A, B)):
            raise ValueError(f"track does not close: {A} / {B}")
        for u in us:
            for t in np.arange(0, T, .5):
                if u.visible(t):
                    amax = max(amax, abs(u.s(t + .2) - 2 * u.s(t) + u.s(t - .2)) / .04)
    if worst < .8:
        raise ValueError(f"vehicles come within {worst:.2f} m")
    return dict(units=len(units), min_gap=round(worst, 2), max_accel=round(amax, 2))


if __name__ == "__main__":
    st = Path([(0, 0, 0), (0, 160, 0)])
    print("street", check(stream(st, "newyork", 11., 9, seed=3, stops=[(90, 20., 38.)])))
    print("free", check(stream(st, "tokyo", 11., 14, seed=4)))
    a = np.linspace(0, 2 * np.pi, 400)
    lap = Path(np.stack([200 * np.cos(a), 200 * np.sin(a), 0 * a], 1), closed=True)
    print("oncoming", check(oncoming(lap, "alps", 5, seed=1)), check(oncoming(lap, "miami", 4, seed=1, laps=3, repeat=4, light_only=True)))
    print("with ego", check(companions(lap, "dubai", lambda t: lap.length * t / T, (-40, 45, 90), seed=2)))
