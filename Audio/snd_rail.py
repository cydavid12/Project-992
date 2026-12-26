"""Trains, the bell of a level crossing and sliding tyres, as dry circular loops; placed by the app like those of snd_movers."""
from snd_core import *

KEEP = dict(kind="mover", bus="road", loop=True)


def train_engine():
    """Diesel-electric locomotive under load: sixteen cylinders at 800 turns a minute, turbo, cooling fans."""
    r, T = rng_for("train_engine"), 6
    n = secs(T); cyc = 40; k = cyc * 16; u = np.arange(secs(.03)) / SR; own = np.tile(1 + r.normal(0, .3, 16), cyc)
    x = scatter(n, (np.arange(k) + np.tile(r.normal(0, .12, 16), cyc) + r.normal(0, .03, k)) / k * n % n, (1 - np.exp(-u / .001)) * np.exp(-u / .005) * (own * (1 + r.normal(0, .08, k)))[:, None])
    x = shape(x - x.mean(), lambda f: (.4 + 1.2 * bp(62, 1)(f) + .9 * bp(150, 1)(f) + .5 * bp(420, 1.2)(f)) * lp(1500, 1)(f) * hp(28, 1)(f))
    fan = noise(r, n, curve((80, -9), (250, 0), (900, -3), (3000, -14), (9000, -34))); t = np.arange(n) / SR
    return level((x / x.std() + .8 * fan + .06 * np.sin(2 * np.pi * 1650 * t + 3 * drift(r, n, 2)))[None], -25), dict(KEEP, distance_m=30)


def wheels(name, seconds, joints, roar, whine):
    """Steel on steel. joints: pairs of axles over a joint each second, 0 on welded track."""
    def job():
        r, n = rng_for(name), secs(seconds); t = np.arange(n) / SR
        x = noise(r, n, roar) * lfo(r, n, 3, 2)
        if whine: x = x + whine * sum(np.sin(2 * np.pi * f * t + 4 * drift(r, n, 1.5)) for f in (412, 618, 830)) * (1 + .4 * drift(r, n, 4))
        for i in range(int(joints * seconds)):
            for late in (0, .098):
                g = strikes(r, 4, .16, np.array([170., 390., 910., 2100.]) * r.uniform(.97, 1.03, 4), np.array([.024, .015, .007, .003]), .0004) * np.array([[1], [.9], [.6], [.2]])
                add_wrapped(x, secs(i / joints + late + r.normal(0, .004)), 1.5 * r.uniform(.8, 1.2) * g.sum(0))
        return level(x[None], -26), dict(KEEP, distance_m=25)
    return job


def bell():
    """Electronic crossing bell, 200 strokes a minute."""
    r, n = rng_for("crossing_bell"), secs(6); x = np.zeros(n)
    for i in range(20): add_wrapped(x, i * n / 20, strikes(r, 1, .9, 742., .20, .0008, partials=((1, 1), (2.42, .55), (3.9, .25), (5.3, .1)))[0])
    return level(shape(x, mul(lp(3500, 1), hp(300, 1)))[None], -29), dict(KEEP, distance_m=20)


def skid():
    """A sliding tyre on dry asphalt: several squeals that slip against each other, over scrubbing rubber."""
    r, n = rng_for("skid_loop"), secs(5); out = .55 * noise(r, n, curve((150, -12), (500, -3), (1100, 0), (2600, -6), (7000, -22)))
    for f in (790, 905, 1130, 1385):
        ph = np.cumsum(f * (1 + .03 * drift(r, n, 5) + .008 * drift(r, n, 40))) / SR; ph = ph * round(ph[-1]) / ph[-1]
        out = out + r.uniform(.4, .8) * np.clip(.35 + drift(r, n, 4), 0, 1) * sum(np.sin(2 * np.pi * k * ph) / k ** 1.5 for k in (1, 2, 3))
    return level(shape(out, hp(350, 1))[None], -25), dict(KEEP, distance_m=15)


JOBS = {"train_engine": train_engine, "train_wheels": wheels("train_wheels", 8, 1.0, curve((35, -8), (80, -3), (250, -4), (700, 0), (1500, -3), (4000, -14), (12000, -36)), 0),
        "metro_loop": wheels("metro_loop", 8, 0, curve((60, -10), (200, -3), (600, 0), (1200, -5), (4000, -20)), .10), "crossing_bell": bell, "skid_loop": skid}
