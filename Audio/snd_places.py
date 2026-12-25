"""One 60 s bed per place. Beds hold steady texture only: anything a listener would recognise on its second
pass (horn, bell, gull, train) is a separate event. Beds are free of season, hour and weather."""
from snd_core import *

N = secs(RECIPE["loop_seconds"]["place"])


def wash(r, fc, width=.6, breathe=1.5):
    """Many vehicles far away: rolling noise with the top taken off by distance."""
    return stereo_noise(r, N, curve((25, -8), (55, 0), (125, -2), (300, -6), (fc, -11), (fc * 2, -23), (fc * 5, -44)), width) * lfo(r, N, .25, breathe)


def passes(r, count, lo, hi, fc, gain, tone=.0):
    """Single far vehicles: bell-shaped swell drifting across, tyres plus an optional soft engine note."""
    out = np.zeros((2, N))
    for q in (np.arange(count) + r.uniform(-.4, .4, count)) / count * N:
        L = secs(r.uniform(lo, hi))
        u = np.linspace(-1, 1, L)
        e = 1 / (1 + (u * r.uniform(2.5, 4.5)) ** 2) * np.cos(u * np.pi / 2) ** 2
        c = fc * r.uniform(.7, 1.4)
        x = noise(r, L, curve((50, -4), (120, 0), (400, -5), (c, -7), (c * 2, -18), (c * 6, -45)))
        if tone:
            f = r.uniform(48, 85) * (1 - .035 * np.tanh(3 * u))
            ph = 2 * np.pi * np.cumsum(f + .7 * drift(r, L, 6)) / SR
            x = x + tone * sum(np.sin(k * ph + r.uniform(0, 6)) / k ** .8 for k in (1, 2, 3, 4, 6))
        add_wrapped(out, q, gain * r.uniform(.4, 1) * pan(x * e, np.clip(u * r.choice([-1, 1]) * .8, -1, 1)))
    return out


def hum(r, base, amps, width=.3, wobble=.4):
    """Machinery hum: partials complete whole cycles in the loop, each with its own slow breathing."""
    t, out = np.arange(N) / N, np.zeros((2, N))
    for f, a in zip(base, amps):
        out += pan(a * np.sin(2 * np.pi * round(f * N / SR) * t + r.uniform(0, 6)) * lfo(r, N, wobble, 3), r.uniform(-width, width))
    return out


def surf(r, period, gain, hf, drain=0.0, width=.8):
    """Waves arriving unevenly; every one swells, breaks and drains, brighter while it breaks."""
    k = int(round(N / SR / period))
    out = np.zeros((2, N))
    for q in (np.arange(k) + r.uniform(-.28, .28, k)) / k * N:
        L = secs(period * 1.7)
        u = np.arange(L) / SR
        rise, fall, a, p = r.uniform(1.0, 1.9), r.uniform(1.6, 2.8), r.uniform(.45, 1), r.uniform(-.5, .5)
        e = np.where(u < rise, (u / rise) ** 2.5, np.exp(-(u - rise) / fall)) * np.cos(np.clip((u / u[-1] - .8) / .2, 0, 1) * np.pi / 2) ** 2
        body = noise(r, L, curve((40, -8), (100, 0), (300, -4), (800, -12), (2500, -28))) * e
        foam = noise(r, L, curve((200, -18), (600, -5), (1500, 0), (hf, -6), (hf * 2.5, -26))) * e ** 1.7
        x = body + .8 * foam
        if drain:                                             # pebbles rolling back
            m = noise(r, L, curve((800, -20), (2200, 0), (5000, -4), (11000, -24))) * (1 + .8 * noise(r, L, lp(45, 1)))
            x = x + drain * m * np.exp(-((u - rise - 2.0) / .9) ** 2)
        add_wrapped(out, q, gain * a * pan(x, p + .15 * width * np.sin(u)))
    return out


def leaves(r, g, lo, hi, gain):
    """Foliage: noise whose loudness follows the gust, slightly behind the wind."""
    return gain * stereo_noise(r, N, curve((lo / 4, -26), (lo, -4), ((lo * hi) ** .5, 0), (hi, -5), (min(hi * 2.5, 20000), -26)), .85) * np.roll(g, secs(.35)) ** 1.3 * (1 + .25 * noise(r, N, mul(hp(1, 1), lp(8, 1))))


def breeze(r, g, dark, bright):
    low = stereo_noise(r, N, curve((25, -6), (50, 0), (120, -4), (300, -13), (900, -27), (3000, -46)), .5)
    mid = stereo_noise(r, N, curve((60, -16), (180, -3), (400, 0), (900, -6), (2200, -17), (6000, -34)), .75)
    return dark * low * (.35 + .8 * g) + bright * mid * (.12 + g)


def water(r, per_s, f_lo, f_hi, gain, hiss):
    """Running or lapping water: overlapping bubbles over a little hiss."""
    x = rain_of(r, N, per_s, .05, f_lo, f_hi, .008, .8, .8, attack=.0012, glide=.10)
    return gain * (x + hiss * stereo_noise(r, N, curve((200, -14), (700, -3), (1800, 0), (5000, -10), (12000, -30)), .8)) * lfo(r, N, .6, 1.5)


def falls(r, gain, near=.0):
    return gain * stereo_noise(r, N, curve((30, -6), (70, 0), (200, -2), (600, -6), (1800, -13 + 8 * near), (5000, -28 + 16 * near), (12000, -50 + 22 * near)), .8) * lfo(r, N, .8, .8)


def new_york(r):
    x = wash(r, 900, .65) + passes(r, 13, 4, 9, 1100, .8, .25)                      # avenues between towers
    x += .10 * hum(r, (59.4, 60.2, 119.2, 178.7, 239), (1, .8, .6, .3, .15))        # rooftop fans
    x += .10 * stereo_noise(r, N, curve((150, -14), (400, 0), (1000, -4), (3000, -20)), .8)
    e = sum(np.exp(-(((np.arange(N) / N - c + .5) % 1 - .5) / .05) ** 2) for c in (.27, .74))
    return x + .7 * e * noise(r, N, curve((28, -3), (45, 0), (90, -4), (200, -18), (800, -42))), -34   # trains under the street


def tokyo(r):
    x = .8 * wash(r, 750, .6, 1) + passes(r, 9, 4, 8, 1000, .6)
    t = np.arange(N) / SR                                                           # expressway deck: far double thumps
    for q in r.uniform(0, N, 26):
        s = strikes(r, 1, .3, r.uniform(70, 95), .035, .006)[0] * r.uniform(.3, 1)
        p = r.uniform(-.7, .7)
        add_wrapped(x, q, .5 * pan(s, p)); add_wrapped(x, q + r.uniform(.12, .17) * SR, .4 * pan(s, p))
    x += .05 * hum(r, (100, 200, 300, 400, 600, 800), (1, .7, .6, .3, .2, .12), .7, .2)   # 50 Hz mains in signs
    x += .06 * hum(r, (47, 94, 141), (1, .6, .3), .4)                               # vending machines
    return x + .05 * stereo_noise(r, N, curve((250, -12), (500, 0), (1100, -3), (2500, -18)), .9) * lfo(r, N, 3, 3), -36


def nocturne(r):
    g = gusts(r, N, .22)
    x = .7 * wash(r, 420, .6, 2) + breeze(r, g, .7, .30)
    for f, q, p in ((92, 16, -.6), (138, 20, .5), (207, 24, -.2), (311, 28, .7)):    # wind in girders, not quite in tune
        y = noise(r, N, bp(f, q)) * g ** 1.5
        x += .20 * pan(y, p)
    x += .30 * passes(r, 4, 9, 14, 500, 1, .5)                                      # freight yards beyond the river
    return x + .10 * stereo_noise(r, N, curve((900, -16), (2500, 0), (6000, -3), (12000, -18)), .7) * gusts(r, N, .15) ** 2, -36   # steam


def miami(r):
    g = gusts(r, N, .3)
    palm = rain_of(r, N, 260, .012, 1800, 6500, .0016, .9, .9) * np.roll(g, 9000) ** 2   # dry fronds clatter
    # No surf in here: the bed also plays downtown. The sea has its own loops (snd_miami), heard where it is near.
    return .75 * wash(r, 900, .6) + passes(r, 7, 4, 8, 1100, .5) + breeze(r, g, .35, .22) + .12 * palm + leaves(r, g, 1800, 5000, .14), -36


def dubai(r):
    x = wash(r, 1250, .55, .8) + passes(r, 20, 2.5, 5, 1700, .75)                   # twelve lanes at speed
    g = gusts(r, N, .35)
    x += .09 * hum(r, (49.6, 50.3, 99.5, 149, 298), (1, .8, .7, .3, .2), .5) + breeze(r, g, .35, .10)
    sand = stereo_noise(r, N, curve((1500, -24), (4000, -5), (7000, 0), (11000, -4), (18000, -20)), .9) * g ** 2.2 * (1 + .3 * noise(r, N, lp(12, 1)))
    return x + .08 * sand, -34


def amalfi(r):
    g = gusts(r, N, .3)
    x = surf(r, 5.2, .8, 3600, .22) + .35 * surf(r, 3.7, .6, 2400)
    x += .30 * stereo_noise(r, N, curve((40, -4), (90, 0), (250, -6), (900, -20), (4000, -46)), .7)
    x += .12 * water(r, 120, 350, 1500, 1, .1)                                      # water slapping in the rocks
    return x + breeze(r, g, .25, .12) + leaves(r, g, 1600, 5200, .10), -35


def swiss_alps(r):
    g = gusts(r, N, .28)
    x = breeze(r, g, .7, .45) + leaves(r, g, 500, 2200, .55)                        # conifers sigh low
    return x + .20 * water(r, 420, 500, 2600, 1, .5) + falls(r, .22), -37           # stream in the valley


def norway(r):
    g = gusts(r, N, .25)
    x = .8 * breeze(r, g, .7, .35) + falls(r, .55)
    lap = np.clip(drift(r, N, .55, .1), 0, 1) ** 1.5
    return x + .30 * water(r, 150, 280, 1200, 1, .15) * (.25 + lap) + leaves(r, g, 600, 2400, .25), -37


def iceland(r):
    g = gusts(r, N, .6)
    buffet = 1 + .35 * noise(r, N, mul(hp(2, 1), lp(10, 1)))
    x = breeze(r, g, 1.0, .75) * buffet + leaves(r, g, 2600, 7000, .10)             # moss and dry grass
    return x + .55 * surf(r, 9, 1, 1700, .10) + falls(r, .30), -34


def elysium(r):
    g = gusts(r, N, .2)
    x = .5 * breeze(r, g, .6, .3) + falls(r, .22, .8) + leaves(r, g, 1500, 5200, .16)
    for k, f in enumerate((146.8, 220, 293.7, 329.6, 440, 587.3)):                  # wind sounding in hollow stone, slow and breathy
        y = noise(r, N, mul(bp(f, 38), bp(f, 6))) * np.clip(drift(r, N, .12, .1), 0, 1) ** 1.6
        x += .22 / (1 + .18 * k) * pan(y, -.8 + .32 * k)
    dew = rain_of(r, N, 1.4, .5, 1500, 4200, .09, .6, .9, attack=.004, partials=((1, 1), (2.76, .2)))
    return x + .035 * dew, -36


BEDS = {"new-york": new_york, "tokyo": tokyo, "nocturne": nocturne, "miami": miami, "dubai": dubai, "amalfi": amalfi,
        "swiss-alps": swiss_alps, "norway": norway, "iceland": iceland, "elysium": elysium}


def bed(place):
    def job():
        x, rms = BEDS[place](rng_for("place_" + place))
        x = x - x.mean(1, keepdims=True)
        return level(shape(x, hp(28, 2)), rms), dict(kind="place_bed", bus="environment", loop=True, places=[place])
    return job
