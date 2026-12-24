"""Scene-wide wind field (no bpy). Phase depends only on world position and absolute time."""
from dataclasses import dataclass
import math
import numpy as np

TAU = 2 * math.pi
# (wavelength m, travel speed as a fraction of wind speed, weight, direction offset rad)
GUST_WAVES = ((62.0, 1.0, 0.50, 0.0), (27.0, 0.9, 0.30, 0.42), (11.0, 0.8, 0.20, -0.35))


@dataclass
class Wind:
    speed: float = 3.0      # mean m/s at about 6 m
    heading: float = 0.0    # direction the air moves toward, radians CCW from +X
    gust: float = 0.5       # 0..1 share of the speed that varies
    t0: float = 0.0         # absolute time at frame 0
    loop: float = None      # seconds; snaps every frequency to whole cycles

    def __post_init__(self):
        if self.speed < 0 or not 0 <= self.gust <= 1 or (self.loop is not None and self.loop <= 0):
            raise ValueError("Wind: speed >= 0, 0 <= gust <= 1, loop > 0")

    def snap(self, hz):
        """Frequency rounded to a whole number of cycles per loop (at least one)."""
        return hz if not self.loop else max(1, round(hz * self.loop)) / self.loop

    def waves(self):
        """[(angular frequency, kx, ky, weight)]; phase = kx*x + ky*y - w*t."""
        out = []
        for lam, frac, wt, off in GUST_WAVES:
            a, k = self.heading + off, TAU / lam
            hz = self.snap(max(self.speed, 0.3) * frac / lam)
            out.append((TAU * hz, k * math.cos(a), k * math.sin(a), wt))
        return out

    def gust_at(self, x, y, t):
        s = sum(wt * np.sin(kx * np.asarray(x) + ky * np.asarray(y) - w * t) for w, kx, ky, wt in self.waves())
        return 0.5 + 0.5 * s

    def vector(self, x, y, t):
        v = self.speed * (1 + self.gust * (2 * self.gust_at(x, y, t) - 1))
        return np.stack([v * math.cos(self.heading), v * math.sin(self.heading), np.zeros_like(v)], -1)

    @property
    def strength(self):
        """0 calm .. 1 near gale; drives plant bend."""
        return min(1.0, (self.speed / 16.0) ** 1.2)
