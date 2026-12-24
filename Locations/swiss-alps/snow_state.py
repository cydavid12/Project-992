"""Snow carried by the car, and tyre-track refill on the road. Standard library only, deterministic.

The state is continuous: it is stepped with whatever weather applies, a tunnel only changes the inputs (no
precipitation, little loose snow, slightly warmer air), and nothing ever resets at a location join.
Zones are 0..1 cover values. Anchors are in the car frame of CONTRACT.md.
"""
from dataclasses import dataclass, field, asdict
import math

ZONES = {
    "arch_front": {"anchors": [(s*0.93, 2.457 + a*0.36, 0.60 + 0.10*(1-abs(a))) for s in (-1, 1) for a in (-1, 0, 1)],
                   "kick": 1.0, "fall": 0.25, "max_depth_mm": 22, "material": "packed grey-white, wet inner edge"},
    "arch_rear": {"anchors": [(s*0.94, a*0.38, 0.62 + 0.11*(1-abs(a))) for s in (-1, 1) for a in (-1, 0, 1)],
                  "kick": 1.15, "fall": 0.25, "max_depth_mm": 26, "material": "packed grey-white"},
    "lower_bumper": {"anchors": [(s*x, 3.36 - 0.18*x, 0.20) for s in (-1, 1) for x in (0.30, 0.62, 0.86)] +
                                [(s*0.80, -0.93, 0.33) for s in (-1, 1)],
                     "kick": 0.8, "fall": 0.45, "max_depth_mm": 18, "material": "fine rime over packed base"},
    "behind_rear_wheels": {"anchors": [(s*0.84, -0.50, z) for s in (-1, 1) for z in (0.24, 0.34)],
                           "kick": 1.3, "fall": 0.05, "max_depth_mm": 30, "material": "small sheltered clumps 8-30 mm"},
}
# Axis-aligned hot zone around the central tailpipes (car frame) plus the plume behind it. No snow and no clumps inside.
EXHAUST_EXCLUSION = ((-0.42, -1.60, 0.08), (0.42, -0.62, 0.62))


def in_exhaust_exclusion(p):
    return all(a <= q <= b for a, q, b in zip(EXHAUST_EXCLUSION[0], p, EXHAUST_EXCLUSION[1]))


@dataclass(frozen=True)
class Weather:
    snowfall_cm_h: float = 0.0   # fresh depth rate
    loose: float = 0.0           # loose snow on the road that tyres can throw, 0..1
    air_c: float = -3.0
    rain_mm_h: float = 0.0
    sun: float = 0.0             # 0..1 direct sun on the body
    wet: float = 0.0             # road wetness; cold slush sticks, warm water washes


PRESETS = {
    "sun_snowbanks": Weather(0.0, 0.10, -2.0, 0, 0.8, 0.25),
    "light_snow": Weather(0.8, 0.65, -4.0, 0, 0.0, 0.30),
    "cloud": Weather(0.0, 0.20, -2.5, 0, 0.0, 0.30),
    "valley_fog": Weather(0.0, 0.15, -1.0, 0, 0.0, 0.45),
    "summer_rain": Weather(0.0, 0.0, 9.0, 2.5, 0.0, 0.9),
    "gallery": Weather(0.0, 0.08, -2.0, 0, 0.0, 0.25),
    "tunnel": Weather(0.0, 0.0, 4.0, 0, 0.0, 0.15),
    "amalfi_sun": Weather(0.0, 0.0, 16.0, 0, 0.8, 0.05),
}


@dataclass
class SnowState:
    arch_front: float = 0.0
    arch_rear: float = 0.0
    lower_bumper: float = 0.0
    behind_rear_wheels: float = 0.0
    melt_wet: float = 0.0        # drip water produced by melting, 0..1, for Effects surface water
    schema: int = field(default=1, compare=False)

    def as_dict(self):
        return asdict(self)

    @classmethod
    def from_dict(cls, d):
        if d.get("schema", 1) != 1:
            raise ValueError("unsupported snow state schema")
        s = cls(**{k: float(d[k]) for k in (*ZONES, "melt_wet") if k in d})
        if not all(math.isfinite(getattr(s, k)) and 0 <= getattr(s, k) <= 1 for k in (*ZONES, "melt_wet")):
            raise ValueError("snow state outside 0..1")
        return s

    @staticmethod
    def deposit_rate(w, speed):
        """Per second, before saturation. Thrown snow needs loose snow and speed, and sticks best near freezing."""
        stick = max(0.0, min(1.0, (1.5 - w.air_c)/2.0)) * (1.0 if w.air_c > -8 else 0.6)
        thrown = w.loose * min(speed/14.0, 1.6)
        return {k: stick*(z["kick"]*thrown/420.0 + z["fall"]*w.snowfall_cm_h/900.0) for k, z in ZONES.items()}

    @staticmethod
    def loss_rate(w, speed):
        """Fraction per second. Melt by air (faster with airflow), sun and rain; slight sublimation when cold."""
        warm = max(0.0, w.air_c)
        return warm*(1 + speed/20.0)/4200.0 + max(0.0, w.sun)*max(0.0, w.air_c + 4)/6000.0 + w.rain_mm_h/500.0 + 1/40000.0

    def step(self, w, speed, dt):
        dep, loss, lost = self.deposit_rate(w, speed), self.loss_rate(w, speed), 0.0
        for k in ZONES:
            c = getattr(self, k); r = dep[k] + loss
            n = c if r == 0 else dep[k]/r + (c - dep[k]/r)*math.exp(-r*dt)      # exact for constant input: step-size free
            lost += c*(1 - math.exp(-loss*dt)); setattr(self, k, min(1.0, max(0.0, n)))
        dry = 1/90.0*(1 + speed/15.0)
        self.melt_wet = min(1.0, max(0.0, self.melt_wet*math.exp(-dry*dt) + 1.5*lost))

    def run(self, w, speed, seconds, dt=1.0):
        n = max(1, int(round(seconds/dt)))
        for _ in range(n):
            self.step(w, speed, seconds/n)
        return self


@dataclass
class TrackRefill:
    """Dark tyre tracks: 1 = bare asphalt just after a tyre, falling to 0 as fresh snow covers it."""
    exposed: float = 1.0
    cover_depth_cm: float = 0.16
    def run(self, snowfall_cm_h, seconds):
        self.exposed *= math.exp(-snowfall_cm_h*seconds/3600.0/self.cover_depth_cm); return self.exposed
    def passed(self, strength=0.85):
        self.exposed += (1 - self.exposed)*strength; return self.exposed


if __name__ == "__main__":
    s = SnowState(); s.run(PRESETS["light_snow"], 14, 700); print("after 700 s light snow", s.as_dict())
    s.run(PRESETS["tunnel"], 21, 55); print("tunnel exit", s.as_dict())
    for t in (30, 120, 300): s.run(PRESETS["amalfi_sun"], 14, 30 if t == 30 else 90 if t == 120 else 180); print("Amalfi +%d s" % t, s.as_dict())
