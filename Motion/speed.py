"""Forward speed planning with bounded jerk.

Every 0.1 s the planner chooses one constant jerk. It takes the smooth pace controller's wish and lowers it
until a complete jerk-limited stop from the resulting state would still respect every limit, red signal and
vehicle ahead. A safe stop therefore always exists, so positions are never clipped at a stop line.
"""
import math, random
import numpy as np
from constants import C, DRV, DT, V, gauss, smoothstep, window_extreme

KN = DRV["knot_steps"]
TK = KN * DT


class Plan:
    """Jerk-limited stop from (s, v, a): ramp to -b, hold, ramp back to zero exactly as speed reaches zero."""

    def __init__(self, s, v, a, b, J):
        if v < 1e-9:
            ph = []
        elif a < 0 and a * a / (2 * J) >= v:  # already landing; release a little faster if needed
            ph = [(-2 * v / a, a * a / (2 * v))]
        elif a < -b:
            t1 = (-b - a) / J
            v1 = v + a * t1 + J * t1 * t1 / 2
            ph = [(t1, J), (max(0.0, (v1 - b * b / (2 * J)) / b), 0.0), (b / J, J)]
        else:
            p = min(b, math.sqrt(J * v + a * a / 2))
            hold = (v - (2 * p * p - a * a) / (2 * J)) / p
            ph = [((p + a) / J, -J), (max(0.0, hold), 0.0), (p / J, J)]
        self.k, t = [], 0.0
        for d, j in ph:
            self.k.append((t, s, v, a, j))
            s, v, a, t = s + v * d + a * d * d / 2 + j * d ** 3 / 6, v + a * d + j * d * d / 2, a + j * d, t + d
        self.k.append((t, s, 0.0, 0.0, 0.0))
        self.T, self.end = t, s
        self.arr = np.array(self.k)

    def eval(self, t):
        t = np.atleast_1d(np.asarray(t, float))
        t0, s, v, a, j = self.arr[np.clip(np.searchsorted(self.arr[:, 0], t, "right") - 1, 0, len(self.arr) - 1)].T
        d = t - t0
        return s + v * d + a * d * d / 2 + j * d ** 3 / 6, np.maximum(0, v + a * d + j * d * d / 2), a + j * d


class Signal:
    """Either `phases` [[start time, state], ...] or a cycle {green, yellow, red, offset} that opens with green."""

    def __init__(self, d):
        self.id, self.station, self.clear, self.d = d["id"], float(d["s"]), float(d.get("clearance", 0.0)), d
        self.phases = d.get("phases")
        if self.phases and [p[0] for p in self.phases] != sorted(p[0] for p in self.phases):
            raise ValueError("signal %s phases are out of order" % self.id)

    def state(self, t):
        if self.phases:
            cur = self.phases[0][1]
            for t0, st in self.phases:
                if t0 <= t:
                    cur = st
            return cur
        g, y, r = self.d["green"], self.d["yellow"], self.d["red"]
        u = (t + self.d.get("offset", 0.0)) % (g + y + r)
        return "green" if u < g else "yellow" if u < g + y else "red"


class Other:
    """Finished trajectory of another vehicle in station coordinates (reference = rear axle)."""

    def __init__(self, d, t, st, v, off, a=None):
        self.id, self.kind, self.d = d["id"], d.get("kind", "sedan"), d
        self.tail, self.nose, self.width = d.get("tail", 0.9), d.get("nose", 3.6), d.get("width", 1.85)
        self.t, self.st, self.v, self.off = t, st, v, off
        self.a = np.gradient(v, t) if a is None else a
        still = np.abs(v) < 0.01
        self.next_still = np.full(len(v), -1)  # index of the next standstill at or after each step
        self.leaves = np.zeros(len(v), int)    # last index of the standstill containing each step
        nxt, end = -1, len(v) - 1
        for i in range(len(v) - 1, -1, -1):
            if still[i]:
                nxt = i
            else:
                end = i
            self.next_still[i], self.leaves[i] = nxt, end

    def i(self, t):
        return min(len(self.t) - 1, max(0, int(round(t / DT))))


def reference_speed(path, scn, multiplier, surface, visibility=None):
    """(soft reference, hard ceiling, feed-forward deceleration) on the path's s grid."""
    ds = path.s[1] - path.s[0]
    k = np.abs(path.kappa) + 1e-9
    b = surface["decel"]
    sight = 1e9
    if visibility:  # stop inside what the driver can see, reaction included
        r = DRV["reaction"]
        sight = b * (math.sqrt(r * r + 2 * max(1.0, visibility - DRV["standstill_gap"]) / b) - r)
    cap = np.minimum(path.elimit, sight)
    for z in scn.get("speed_zones", []):
        cap = np.where((path.st >= z["s0"]) & (path.st <= z["s1"]), np.minimum(cap, z["speed"]), cap)
    hard = np.minimum(cap, np.sqrt(1.15 * surface["lateral"] / k))
    ref = np.minimum(cap * multiplier, np.sqrt(surface["lateral"] / k))
    end = scn.get("end", {})
    if "speed" in end:
        s_end = path.to_s(end.get("s", path.st[-1]))
        ref = np.where(path.s >= s_end - 3, np.minimum(ref, max(end["speed"], 1.0)), ref)
    n = max(1, int(round(6 / ds)))
    e = window_extreme(ref, 3 * n, np.minimum) ** 2
    soft = 2 * 0.6 * b * ds
    for i in range(len(e) - 2, -1, -1):
        e[i] = min(e[i], e[i + 1] + soft)
    ref = np.sqrt(np.maximum(gauss(e, n), 0.25))
    return ref, hard, np.minimum(0, ref * np.gradient(ref, ds))


class Driver:
    """One vehicle following a path. Used for the hero car and for simulated traffic."""

    def __init__(self, path, scn, duration, others=(), signals=(), stops=(), nose=V["nose_y"], width=V["width"],
                 multiplier=1.0, mood="flow", surface="dry", seed=0, visibility=None, name="ego"):
        self.p, self.others, self.signals, self.duration, self.name = path, others, signals, duration, name
        self.nose, self.width = nose, width
        self.sf = C["surfaces"][surface]
        self.b, self.head = self.sf["decel"], self.sf["headway"]
        self.amax = DRV["accel"][mood] * self.sf["accel_scale"]
        self.JD, self.JB = DRV["jerk_drive"], DRV["jerk_brake"]
        self.ref, self.hard, self.ff = reference_speed(path, scn, multiplier, self.sf, visibility)
        self.stops = [dict(x, done=False, since=None) for x in stops]
        rng = random.Random("%s:%s" % (seed, name))
        self.delay = {g.id: rng.uniform(0.7, 1.3) + g.clear for g in signals}
        self.latch, self.green_since, self.log, self.emergency = {}, {}, [], 0

    # -- constraints ---------------------------------------------------------------------------------------
    def _wall_s(self, station, gap):
        return float(self.p.to_s(station)) - self.nose - gap

    def _overlap(self, off_a, off_b, o):
        return np.abs(off_a - off_b) < (self.width + o.width) / 2 + 0.3

    def walls(self, t, s, v, a):
        """Positions the rear axle must not pass now: sorted [(s, id)]."""
        out, back = [], Plan(s, v, a, self.b, self.JB)
        for g in self.signals:
            w = self._wall_s(g.station, DRV["stop_line_gap"])
            if s > w + 0.5:
                continue
            if g.state(t) == "red":
                self.latch[g.id], self.green_since[g.id] = "red", None
            elif self.latch.get(g.id) == "red":
                if self.green_since[g.id] is None:
                    self.green_since[g.id] = t
                if v > 0.5 or t - self.green_since[g.id] >= self.delay[g.id]:
                    self.latch[g.id] = None  # rolling cars continue; stopped cars check clearance first
            elif self.latch.get(g.id) != "stop":
                line = w + DRV["stop_line_gap"] - s
                if line < back.end - s + 4 * v + 5 and back.end <= w + 0.1:
                    arrive = t + line / max(v, 1.0)
                    if "red" in (g.state(arrive), g.state(arrive + 1.0)):
                        self.latch[g.id] = "stop"
            if self.latch.get(g.id):
                out.append((w, g.id))
        for x in self.stops:
            w = self._wall_s(x["s"], DRV["stop_line_gap"])
            if x["done"] or s > w + 0.5:
                continue
            if v < 0.01 and w - s < DRV["restart_distance"]:
                x["since"] = t if x["since"] is None else x["since"]
                if t - x["since"] >= x["hold"] - 1e-6:
                    x["done"] = True
                    continue
            out.append((w, x.get("id", "stop")))
        for o in self._leads(t, s):
            i = o.next_still[o.i(t)]
            if i < 0 or o.t[i] > t + 15 or o.t[o.leaves[i]] < t + back.T:
                continue
            w = self._wall_s(o.st[i] - o.tail, DRV["standstill_gap"])
            if w > s - 0.5 and self._overlap(self.p.at("eoffset", w), o.off[i], o):
                out.append((w, o.id))
        return sorted(out)

    def _leads(self, t, s):
        st = float(self.p.to_station(s)) + self.nose
        return [o for o in self.others if st < o.st[o.i(t)] - o.tail < st + 250]

    def ok(self, t, x, b, walls, leads):
        s, v, a = x
        if v < -1e-9:
            return False
        q = Plan(s, max(v, 0), a, b, self.JB)
        if walls and q.end > walls[0][0] + 0.02:
            return False
        tt = np.linspace(0, q.T, max(2, int(q.T / 0.15) + 1))
        S, VV, _ = q.eval(tt)
        if np.any(VV > np.interp(S, self.p.s, self.hard) + 0.05):
            return False
        for o in leads:
            idx = np.clip(((t + tt) / DT).astype(int), 0, len(o.t) - 1)
            gap = o.st[idx] - o.tail - np.interp(S, self.p.s, self.p.st) - self.nose
            lat = self._overlap(np.interp(S, self.p.s, self.p.eoffset), o.off[idx], o)
            if np.any(lat & (gap < 0.8 * DRV["standstill_gap"])):
                return False
        return True

    def wish(self, t, s, v, a, walls, leads):
        """Acceleration a relaxed driver would like: pace, headway, early lift."""
        look = s + 0.4 * v
        want = float(np.interp(look, self.p.s, self.ff)) + (float(np.interp(look, self.p.s, self.ref)) - v) / 1.2
        want = max(-0.9 * self.b, min(want, self.amax * (1 - 0.35 * float(smoothstep(12, 35, v)))))
        st = float(self.p.to_station(s)) + self.nose
        blocked = {w[1] for w in walls}
        near = self.p.at("eoffset", s + np.array([0, 1.5 * v, 3 * v]))
        for o in leads:
            i = o.i(t)
            if not np.any(self._overlap(near, o.off[i], o)):
                continue
            gap = o.st[i] - o.tail - st
            f = 0.14 * (gap - DRV["standstill_gap"] - self.head * v) + 0.8 * (o.v[i] - v) + 0.5 * o.a[i]
            if o.id in blocked:
                f = max(f, -0.8) if v > 5 else 0.0
            want = min(want, max(f, -1.2 * self.b))
        if walls:
            D = walls[0][0] - s
            q = Plan(s, v, a, self.b, self.JB)
            if D < q.end - s + 2.5 * v + 1.5:
                want = min(want, 0.0)
            need = v * v / (2 * max(0.5, D - 0.5 * v))
            lift = float(smoothstep(0.35, 0.8, need) * smoothstep(3, 7, v))
            want = min(want, want + (-0.6 - want) * lift)
        return want

    def _queue_ahead(self, t, s, leads):
        st, off = float(self.p.to_station(s)) + self.nose, float(self.p.at("eoffset", s))
        return any(o.st[o.i(t)] - o.tail - st < DRV["standstill_gap"] + 1.0 and self._overlap(off, o.off[o.i(t)], o) for o in leads)

    # -- simulation ----------------------------------------------------------------------------------------
    def run(self, s0=0.0, v0=0.0, a0=0.0, s_end=None):
        """Returns t, s, v, a sampled every 1/120 s."""
        s_end = self.p.s[-1] - 0.5 if s_end is None else s_end
        out = [np.array([[s0], [v0], [a0]])]
        s, v, a, plan, held = s0, v0, a0, None, v0 < 0.01
        tt = np.arange(1, KN + 1) * DT
        for k in range(int(math.ceil(self.duration / TK))):
            t = k * TK
            walls, leads = self.walls(t, s, v, a), self._leads(t, s)
            if plan and plan[2] not in {w[1] for w in walls}:
                plan = None  # released while still rolling
            if v < 0.01 and abs(a) < 0.02:
                v = a = 0.0
                near = [w for w in walls if w[0] - s < DRV["restart_distance"]]
                if near or self._queue_ahead(t, s, leads):
                    if not held:
                        self.log.append({"t": round(t, 3), "event": "stopped", "at": near[0][1] if near else "queue", "s": round(s, 3)})
                    held, plan = True, None
                    out.append(np.array([[s], [0.0], [0.0]]).repeat(KN, 1))
                    continue
                if held and k:
                    self.log.append({"t": round(t, 3), "event": "moved off", "s": round(s, 3)})
                held = False
            if plan is None and walls and v > 0.05:
                w, wid = walls[0]
                if -0.3 <= w - Plan(s, v, a, self.b, self.JB).end <= 0.5:  # commit to landing exactly on the mark
                    lo, hi = 0.5 * self.b, 1.35 * self.b
                    for _ in range(40):
                        mid = (lo + hi) / 2
                        lo, hi = (mid, hi) if Plan(s, v, a, mid, self.JB).end > w else (lo, mid)
                    q = Plan(s, v, a, hi, self.JB)
                    if abs(q.end - w) < 0.6:
                        plan = (q, t, wid)
            if plan:
                tr = np.array(plan[0].eval(t - plan[1] + tt))
            else:
                j = self._jerk(t, s, v, a, walls, leads)
                tr = np.array([s + v * tt + a * tt ** 2 / 2 + j * tt ** 3 / 6, v + a * tt + j * tt ** 2 / 2, a + j * tt])
                if tr[1].min() < 0:
                    h = int(np.argmax(tr[1] < 0))
                    tr[0, h:] = tr[0, h - 1] if h else s
                    tr[1:, h:] = 0.0
            out.append(tr)
            s, v, a = (float(q) for q in tr[:, -1])
            if s >= s_end:
                break
        S, Vv, A = np.concatenate(out, 1)
        n = int(np.argmax(S > s_end)) if np.any(S > s_end) else len(S)
        return np.arange(n) * DT, S[:n], Vv[:n], A[:n]

    def _jerk(self, t, s, v, a, walls, leads):
        up = min(self.JD, max(-self.JB, (self.wish(t, s, v, a, walls, leads) - a) / 0.35))
        if a < 0:  # never let a gentle slow-down reach zero speed with brake still applied
            need = a * a / (2 * max(v, 1e-3))
            if need >= 0.8 * self.JB:
                up = max(up, min(need, 6.0))
        step = lambda j: (s + v * TK + a * TK ** 2 / 2 + j * TK ** 3 / 6, v + a * TK + j * TK ** 2 / 2, a + j * TK)
        for b in (self.b, 1.12 * self.b, 1.3 * self.b, max(1.3 * self.b, DRV["decel_max"])):
            if self.ok(t + TK, step(up), b, walls, leads):
                return up
            lo = -self.JB
            if a + lo * TK < -b:
                lo = min(up, max(lo, (-b - a) / TK))
            if self.ok(t + TK, step(lo), b, walls, leads):
                hi = up
                for _ in range(9):
                    mid = (lo + hi) / 2
                    lo, hi = (mid, hi) if self.ok(t + TK, step(mid), b, walls, leads) else (lo, mid)
                return lo
        self.emergency += 1
        return max(-self.JB, (-DRV["decel_max"] - a) / TK)


class _Lane:
    """Centreline-with-offset view of a Path so traffic can use Driver unchanged (s == station)."""

    def __init__(self, path, offset):
        self.s = self.st = path.station
        self.eoffset = np.full(len(self.s), float(offset))
        self.elimit = path.limit
        self.kappa = gauss(np.gradient(path.ctheta, self.s), 4)

    def to_s(self, x):
        return x

    to_station = to_s

    def at(self, name, s):
        return np.interp(s, self.s, getattr(self, name))


def build_traffic(path, scn, duration, signals, surface, seed):
    """Front-to-back simulation of the scenario's traffic, all on the shared clock."""
    done, n = [], int(math.ceil(duration / DT)) + 1
    t = np.arange(n) * DT
    for d in sorted(scn.get("traffic", []), key=lambda d: -d["s"]):
        off, sgn = np.full(n, float(d["offset"])), d.get("direction", 1)
        if d.get("mode", "driver") == "driver" and sgn > 0:
            zones = list(scn.get("speed_zones", []))
            if "speed" in d:
                zones.append({"s0": -1e9, "s1": 1e9, "speed": d["speed"]})
            ahead = [o for o in done if o.d.get("direction", 1) > 0]
            drv = Driver(_Lane(path, d["offset"]), {"speed_zones": zones}, duration, ahead, signals, d.get("stops", ()),
                         d.get("nose", 3.6), d.get("width", 1.85), d.get("pace", 0.9), "calm", surface, seed,
                         scn.get("visibility_m"), d["id"])
            _, s, v, a = drv.run(d["s"], d.get("v0", 0.0))
            if len(s) < n:  # leaves the modelled road; keeps rolling out of view at constant speed
                m = np.arange(1, n - len(s) + 1) * DT
                s, v, a = np.append(s, s[-1] + v[-1] * m), np.append(v, 0 * m + v[-1]), np.append(a, 0 * m)
            done.append(Other(d, t, s[:n], v[:n], off, a[:n]))
        else:  # scripted: speed keyframes [[t, v], ...] with rounded corners, or one constant speed
            keys = np.asarray(d.get("speed_keys", [[0, d.get("speed", 0.0)]]), float)
            v = np.maximum(0, gauss(np.interp(t, keys[:, 0], keys[:, 1]), 60))
            v[v < 0.02] = 0.0
            s = d["s"] + sgn * np.concatenate([[0], np.cumsum((v[1:] + v[:-1]) / 2 * DT)])
            done.append(Other(d, t, s, sgn * v, off))
    return done
