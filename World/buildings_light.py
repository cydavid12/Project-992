"""Lit-window timetables (owner w25). Pure Python.

Times are hours after local noon (0..24) so that an evening that runs past midnight is one interval.
Row: chance lit in the evening, on mean/spread, off mean/spread, chance of a night owl,
     chance lit early morning, on mean/spread, off mean/spread, colour temperature low/high in kelvin.
"""
import functools
import random

USES = {
    "home":     (0.74, 6.3, 0.9, 11.1, 1.2, 0.05, 0.42, 18.6, 0.6, 20.2, 0.6, 2500, 3300),
    "office":   (0.62, 4.2, 1.0, 7.6, 1.8, 0.07, 0.35, 19.0, 0.6, 21.5, 0.8, 3500, 4600),
    "hotel":    (0.62, 6.2, 1.0, 11.6, 1.3, 0.08, 0.38, 18.4, 0.8, 20.4, 0.8, 2600, 3100),
    "shop":     (0.95, 3.8, 0.5, 10.0, 1.0, 0.18, 0.55, 19.4, 0.6, 21.8, 0.5, 2900, 4200),
    "industry": (0.28, 4.6, 0.8, 8.5, 2.5, 0.12, 0.25, 17.8, 0.8, 20.8, 0.8, 3600, 5000),
    "vacant":   (0.02, 6.0, 1.0, 9.0, 1.0, 0.00, 0.00, 18.0, 0.5, 19.0, 0.5, 2700, 3000),
}


def window(use, rng, lit=1.0):
    """-> (on, off, seed), (on, off, kelvin). An unlit interval is (99, 99)."""
    pe, a, sa, b, sb, owl, pm, c, sc, d, sd, k0, k1 = USES[use]
    seed, kelvin = rng.random(), rng.uniform(k0, k1)
    r = [rng.random() for _ in range(3)]
    g = [max(-2.0, min(2.0, rng.gauss(0, 1))) for _ in range(4)]
    eve = mor = (99.0, 99.0)
    if r[0] < pe * lit:
        on = a + sa * g[0]
        eve = (on, rng.uniform(16.5, 19.5) if r[1] < owl else max(on + 0.4, b + sb * g[1]))
    if r[2] < pm * lit:
        on = c + sc * g[2]
        mor = (on, max(on + 0.3, d + sd * g[3]))
    return (*eve, seed), (*mor, kelvin)


def is_lit(win, hour):
    t = (hour - 12.0) % 24.0
    return any(w[0] <= t < w[1] for w in win)


@functools.lru_cache(None)
def _sample(use):
    rng = random.Random(992)
    return [window(use, rng) for _ in range(3000)]


def lit_fraction(use, hour):
    s = _sample(use)
    return sum(is_lit(w, hour) for w in s) / len(s)


def far_params(use, lit=1.0):
    """Shader timetable for LOD 3 cells: (on mean, off mean, chance), kelvin."""
    u = USES[use]
    return (u[1], u[3], u[0] * lit), (u[11] + u[12]) / 2
