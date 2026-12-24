"""Weather/vehicle state shared by every effect. All effects are pure functions of (state, frame)."""
import json, math, os
from dataclasses import dataclass, field, replace
from typing import Optional, Sequence

HERE = os.path.dirname(os.path.abspath(__file__))
G = 9.81


def settings():
    with open(os.path.join(HERE, "settings.json")) as f:
        return json.load(f)


_S = settings()


@dataclass(frozen=True)
class FXState:
    wetness: float = 0.0            # 0 dry .. 1 saturated with standing water in low spots
    precip: float = 0.0             # rain rate, mm/h (light 2, moderate 8, heavy 25)
    wind: tuple = (0.0, 0.0)        # world x,y m/s
    speed: float = 0.0              # car forward speed m/s when no track is given
    speed_track: Optional[Sequence[float]] = None  # m/s per frame, index 0 == track_start
    track_start: int = 1
    air_temp: float = 14.0          # deg C
    humidity: float = 0.85
    engine: float = 1.0             # 0 off, 1 running
    throttle: float = 0.0
    fog: float = 0.15               # 0 clear .. 1 dense
    fps: float = _S["timing"]["fps"]
    shutter_frames: float = _S["motion_blur"]["shutter_frames"]
    seed: int = 992
    reduce_motion: bool = False
    loop_frames: int = 0            # above 0: every effect repeats after this many frames
    lap: float = 0.0                # m the camera moves along +Y in one repeat
    # True when the car stays at the origin and the road is moved past it.
    treadmill: bool = False
    disabled: tuple = field(default=())   # layer ids switched off for this segment

    def with_(self, **k):
        return replace(self, **k)

    @property
    def exposure(self):
        return self.shutter_frames / self.fps

    def speed_at(self, frame):
        tr = self.speed_track
        if tr is None or len(tr) == 0:
            return float(self.speed)
        i = frame - self.track_start
        if self.loop_frames:
            i %= self.loop_frames
            a = int(math.floor(i)); u = i - a
            return float(tr[a] * (1 - u) + tr[(a + 1) % self.loop_frames] * u)
        if i <= 0:
            return float(tr[0])
        if i >= len(tr) - 1:
            return float(tr[-1])
        a = int(math.floor(i)); u = i - a
        return float(tr[a] * (1 - u) + tr[a + 1] * u)

    def distance_at(self, frame):
        """Odometer in metres since track_start (trapezoid integral, so a resumed render matches)."""
        tr = self.speed_track
        if tr is None or len(tr) == 0:
            return self.speed * (frame - self.track_start) / self.fps
        n = frame - self.track_start
        if self.loop_frames:
            k, n = divmod(n, self.loop_frames)
            a = int(math.floor(n)); q = [*tr[:self.loop_frames], tr[0]]
            return k * self.lap + (sum((q[i] + q[i + 1]) * .5 for i in range(a)) + (n - a) * (q[a] + self.speed_at(frame)) * .5) / self.fps
        if n <= 0:
            return tr[0] * n / self.fps
        a = min(int(math.floor(n)), len(tr) - 1)
        d = sum((tr[i] + tr[i + 1]) * 0.5 for i in range(a))
        d += (n - a) * (tr[a] + self.speed_at(frame)) * 0.5
        return d / self.fps

    def birth(self, frame):
        """Random-stream key of a frame; frames one repeat apart share it."""
        return ((frame - self.track_start) % self.loop_frames if self.loop_frames else frame) + 100000

    def on(self, layer):
        return layer not in self.disabled


# --- rain physics -----------------------------------------------------------
def terminal_velocity(d_mm):
    """Atlas et al. 1973, m/s, for diameter in mm."""
    import numpy as np
    return np.maximum(9.65 - 10.3 * np.exp(-0.6 * np.asarray(d_mm, float)), 0.4)


def marshall_palmer(rate, dmin=0.5, dmax=5.0):
    """Returns (slope per mm, number of drops per m^3 between dmin and dmax)."""
    lam = 4.1 * max(rate, 0.05) ** -0.21
    n = 8000.0 / lam * (math.exp(-lam * dmin) - math.exp(-lam * dmax))
    return lam, n


def sample_diameters(u, rate, dmin=0.5, dmax=5.0):
    import numpy as np
    lam, _ = marshall_palmer(rate, dmin, dmax)
    a, b = math.exp(-lam * dmin), math.exp(-lam * dmax)
    return -np.log(a + (b - a) * u) / lam


def smooth(a, b, x):
    t = min(1.0, max(0.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)
