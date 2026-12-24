"""What the car is doing, and the small movements that follow from it: wipers, wing blade, discs, exhaust. Numpy only: no Blender.

Everything is indexed by LOOP FRAME: departure frame f is loop frame f, arrival frame f is loop frame 360 + f (it joins at 720)."""
import json, math, os
import numpy as np
from car_weather_state import JOIN

FPS = 30
WING_FAST, WING_AIR = .16, .45     # rad above the flat position: normal running, braking
WIPE_TIME = 1.15                   # s for one double stroke


def _lag(x, up, down, start=None, wrap=False):
    """First-order follow with separate rise and fall times (s). wrap: periodic steady state."""
    y, v = np.empty(len(x)), float(x[0] if start is None else start)
    ku, kd = 1 - math.exp(-1 / (FPS * up)), 1 - math.exp(-1 / (FPS * down))
    for _ in range(6 if wrap else 1):
        for i, t in enumerate(x):
            v += (t - v) * (ku if t > v else kd); y[i] = v
    return y


class Drive:
    """Per-frame arrays of one clip. v m/s, a m/s2, bend 1/m (signed), l / r indicator 0..1 or None (then the scene owns the lamps)."""

    def __init__(self, v, a=None, bend=None, clip="loop", loop=None, l=None, r=None, brake=None, rpm=None, loop_frames=1800):
        n = len(v)
        self.clip, self.n, self.v = clip, n, np.asarray(v, float)
        self.loop_frames = loop_frames
        wrap = clip == "loop"
        if a is None:
            a = (np.roll(self.v, -1) - np.roll(self.v, 1)) * FPS / 2 if wrap else np.gradient(self.v) * FPS
        self.a = np.asarray(a, float)
        self.bend = np.zeros(n) if bend is None else np.asarray(bend, float)
        self.brake = (self.a < -.45).astype(float) if brake is None else np.asarray(brake, float)
        self.rpm = 1000 + 180 * self.v if rpm is None else np.asarray(rpm, float)
        self.l, self.r = l, r
        self.loop = self if wrap else loop
        if self.loop is None:
            raise ValueError("a departure or arrival needs the Drive of its loop")
        self.j0 = JOIN[clip]
        nxt = np.roll(self.v, -1) if wrap else np.append(self.v[1:], self.v[-1])
        self.dist = np.concatenate([[0], np.cumsum((self.v + nxt) / 2 / FPS)])
        self.lap = float(self.loop.dist[self.loop_frames]) if not wrap else float(self.dist[-1])
        if clip == "arrival":                               # odometer agrees with the loop where the clips join
            self.dist += self.loop.dist[720] - self.dist[min(720 - self.j0, n)]
        self._wing(wrap); self._heat(wrap); self._pops()

    # --- constructors
    @classmethod
    def from_track(cls, track_dir, clip="loop"):
        """Reads Motion's npz files. The lamps stay with Motion/apply.py, which already keys them."""
        def arrays(c):
            z = np.load(os.path.join(track_dir, c + ".npz"))
            f, n = z["frame"], {"loop": 1800}.get(c, 360)
            k = np.arange(n)
            g = lambda q: np.interp(k, f, z[q])
            v = g("v"); yaw = np.interp(np.arange(-1, n + 1), f, np.unwrap(z["yaw"]))
            return dict(v=v, a=g("a"), bend=(yaw[2:] - yaw[:-2]) * FPS / 2 / np.maximum(v, 1), brake=(g("brake") > .5).astype(float), rpm=g("rpm"))
        lp = cls(**arrays("loop"))
        return lp if clip == "loop" else cls(**arrays(clip), clip=clip, loop=lp)

    @classmethod
    def steady(cls, v=20.0, frames=1800):
        return cls(np.full(frames, float(v)), loop_frames=frames)

    @classmethod
    def demo(cls, lane_changes=((600, "l"), (900, "r"))):
        """A made-up minute: cruise, full stop, pull away, long straight, hard braking. For tests and sheets only."""
        k = [0, 200, 330, 420, 700, 1100, 1180, 1500, 1800]
        s = [17, 17, 0, 0, 22, 31, 14, 17, 17]
        x = np.interp(np.arange(1800), k, s)
        w = np.hanning(31); w /= w.sum()
        v = np.convolve(np.concatenate([x[-15:], x, x[:15]]), w, "valid")
        v[v < 1e-3] = 0
        l, r = indicators(1800, lane_changes)
        return cls(v, l=l, r=r)

    # --- lookup
    def _at(self, arr, f):
        f = f % self.n if self.clip == "loop" else min(max(f, 0), len(arr) - 1)
        i = int(math.floor(f)); u = f - i
        j = (i + 1) % self.n if self.clip == "loop" else min(i + 1, len(arr) - 1)
        return float(arr[i] * (1 - u) + arr[j] * u)

    def speed(self, f): return self._at(self.v, f)
    def wing(self, f): return self._at(self.w, f)
    def heat(self, f): return self._at(self.hf, f), self._at(self.hr, f)

    def distance(self, f):
        """Metres on the loop's odometer."""
        if self.clip == "loop":
            q, f = divmod(f, self.n)
            i = int(f); return q * self.lap + float(self.dist[i] + (f - i) * (self.dist[i + 1] - self.dist[i]))
        return float(np.interp(f, np.arange(len(self.dist)), self.dist))

    # --- movements
    def _join(self, x, field):
        """End of an arrival: slide onto the loop's value so that the cut is invisible."""
        if self.clip == "arrival":
            i = np.arange(self.n); u = np.clip((i - self.n + 91) / 90, 0, 1); u = u * u * (3 - 2 * u)
            x = x * (1 - u) + getattr(self.loop, field)[(self.j0 + i) % self.loop_frames] * u
        return x

    def _start(self, field):
        return float(getattr(self.loop, field)[0]) if self.clip == "departure" else None

    def _wing(self, wrap):
        """Blade angle above flat, rad: flat on fast straights, raised a little otherwise, high under braking, still when parked."""
        t = np.full(self.n, WING_FAST)
        t[(self.v > 19) & (np.abs(self.bend) < .0022) & (self.a > -.35)] = 0
        t[(self.v > 8) & (self.a < -1.3)] = WING_AIR
        w = _lag(t, .16, .42, self._start("w"), wrap)
        self.w = self._join(_lag(w, .07, .12, self._start("w"), wrap), "w")

    def _heat(self, wrap):
        """0..1 disc heat. The gain is artistic: road braking alone would not make a real disc glow."""
        p = np.clip(-self.a - 1.2, 0, None) * self.v * (self.v > 4)
        out = []
        for name, share in (("hf", 1.0), ("hr", .62)):
            h = 0.0 if self._start(name) is None else self._start(name)
            y = np.empty(self.n)
            for _ in range(4 if wrap else 1):
                for i in range(self.n):
                    h += (p[i] * share / 26.0 * (1 - h) - h * (.16 + .006 * self.v[i])) / FPS
                    y[i] = h
            out.append(np.clip(y, 0, 1))
        self.hf, self.hr = out
        self.hf, self.hr = self._join(self.hf, "hf"), self._join(self.hr, "hr")

    def _pops(self):
        """Frames of the crackle after a sharp lift: [(frame, strength)]."""
        self.pops, last = [], -999
        n = self.n
        for i in range(n):
            before = self.a[(i - 20) % n] if self.clip == "loop" else self.a[max(i - 20, 0)]
            if before > .4 and self.a[i] < -.1 and self.rpm[i] > 2600 and i - last > 150 and not (i < 20 and self.clip != "loop"):
                r = np.random.default_rng([992, self.j0 + i])
                g = i
                for s in (1.0, .55, .8)[:2 + int(r.random() < .5)]:
                    self.pops.append((g, s * r.uniform(.8, 1))); g += int(r.integers(4, 9))
                last = i

    def flash(self, f):
        """Exhaust flash 0..1: up at once, gone in three frames."""
        d = [(f - g) % self.n if self.clip == "loop" else f - g for g, _ in self.pops]
        return max([s * (1.0, .38, .10)[int(k)] for k, (_, s) in zip(d, self.pops) if 0 <= k < 3], default=0.0)


def indicators(frames, changes, hz=1.5, lead=2.6, hold=1.6):
    """changes: [(frame at which the car starts to move over, "l" | "r")]. Flashes begin `lead` s before. Returns (l, r) arrays."""
    out = {"l": np.zeros(frames), "r": np.zeros(frames)}
    for f0, side in changes:
        a = f0 - round(lead * FPS)
        for i in range(a, f0 + round(hold * FPS)):
            if ((i - a) * hz / FPS) % 1 < .5:
                out[side][i % frames] = 1.0
    return out["l"], out["r"]


def wiper_period(air):
    """Seconds between strokes, or None when parked."""
    if air.snowfall > .05:
        return 2.4
    if air.precip < .2:
        return None
    return 6.0 if air.precip < 1 else 2.6 if air.precip < 5 else 1.8 if air.precip < 12 else 1.2


def wiper(loop_frame, air_at, loop_air, loop_frames=1800):
    """Sweep 0 parked .. 1 top. air_at(loop_frame) says whether it rains when a stroke begins, so that a stroke is never cut short."""
    p = wiper_period(loop_air)
    if p is None:
        return 0.0
    n = max(1, round(loop_frames / FPS / p)); period = loop_frames / n
    k = math.floor(loop_frame / period); t = (loop_frame / period - k) * period / FPS
    if t >= WIPE_TIME or wiper_period(air_at(k * period)) is None:
        return 0.0
    u = t / WIPE_TIME
    return .5 - .5 * math.cos(2 * math.pi * u)
