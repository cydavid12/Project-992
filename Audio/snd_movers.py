"""Things that move through Miami, as dry loops: the app places them in the world and adds distance, direction and Doppler itself.
All loops are circular (whole turns, whole cycles), so they have no seam. Reference distance: `distance_m`."""
from snd_core import *

ROOM = dict(kind="mover", bus="road", loop=True)


def _street(r, x, wet, rt):
    """House fronts answer: circular, so the loop stays closed."""
    n = x.size; m = secs(rt)
    g = r.standard_normal(m) * np.exp(-6.9 * np.arange(m) / m) * np.clip(np.arange(m) / secs(.05), 0, 1)
    w = np.fft.irfft(np.fft.rfft(x) * np.fft.rfft(g, n) * lp(1900, 1)(np.fft.rfftfreq(n, 1 / SR)), n)
    return x / x.std() + wet * w / w.std()


def siren(name, seconds, tones, horn, wet):
    """Electronic siren through a horn speaker in the grille. tones: (seconds of one sweep, share of it going up, low Hz, high Hz, how many)."""
    def job():
        r, n = rng_for(name), secs(seconds)
        f = np.concatenate([np.where((c := (np.arange(secs(T)) / secs(T))) < up, lo + (hi - lo) * np.sin(np.pi / 2 * c / up),
                                     lo + (hi - lo) * np.cos(np.pi / 2 * np.clip((c - up) / (1 - up), 0, 1)) ** 1.35) for T, up, lo, hi, k in tones for _ in range(k)])
        f = np.interp(np.linspace(0, 1, n, endpoint=False), np.linspace(0, 1, f.size, endpoint=False), f)
        f = f.mean() + shape(f, lp(9, 1))                                    # the oscillator glides, it does not jump (shape() takes the mean out)
        ph = np.cumsum(f) / SR; ph = ph * round(ph[-1]) / ph[-1]
        x = np.tanh(2.4 * (np.sin(2 * np.pi * ph) + .22 * np.sin(4 * np.pi * ph + .6)))
        x = shape(x, lambda q: (bp(horn, .9)(q) + .55 * bp(horn * 1.9, 1.6)(q)) * hp(480, 2)(q) * lp(3600, 2)(q)) * lfo(r, n, 1.5, .8)
        return level(_street(r, x, wet, 1.3)[None], -26), dict(ROOM, distance_m=25)
    return job


def helicopter():
    """Two-blade light helicopter: rotor slap, tail rotor, turbine."""
    r, T, hz = rng_for("heli_loop"), 8, 13.0
    n = secs(T); t = np.arange(n) / SR; k = int(T * hz); u = np.arange(secs(.06)) / SR
    G = np.stack([(-np.exp(-((u - .016) / w) ** 2) * np.sign(u - .016 + w * .25) * np.abs((u - .016) / w) ** .4 + .5 * r.standard_normal(u.size) * np.exp(-((u - .02) / .008) ** 2)) * a
                  for w, a in zip(r.uniform(.0030, .0044, k), np.where(np.arange(k) % 2, 1, .82) * r.uniform(.88, 1.12, k))])
    slap = shape(scatter(n, (np.arange(k) + r.normal(0, .006, k)) / k * n, G), curve((20, -6), (45, 0), (160, 0), (500, -8), (1500, -18), (5000, -36)))
    wash = noise(r, n, curve((40, -8), (120, 0), (400, -4), (1500, -14), (6000, -34))) * (1 + .5 * np.cos(2 * np.pi * hz * t))
    tail = sum(np.sin(2 * np.pi * 86 * q * t + r.uniform(0, 6)) / q ** .7 for q in range(1, 12)) * (1 + .2 * drift(r, n, 5))
    x = slap / slap.std() + .5 * wash + .13 * tail + .08 * noise(r, n, lambda f: bp(3100, 25)(f) + .6 * bp(5200, 30)(f))
    return level(shape(x, air(90))[None], -27), dict(ROOM, distance_m=120)


def propeller():
    """One piston engine with a two-blade propeller, 2,350 turns a minute: seaplane, banner plane, airboat."""
    r, T = rng_for("prop_loop"), 6
    n = secs(T); t = np.arange(n) / SR; hz = round(2350 / 60 * T) / T
    wob = .010 * drift(r, n, 1.2)
    x = sum(np.sin(2 * np.pi * (2 * hz * k * t + k * wob * 9) + r.uniform(0, 6)) / k ** .85 for k in range(1, 16)) * (1 + .12 * drift(r, n, 6))
    fires = int(round(3 * hz * T)); u = np.arange(secs(.02)) / SR; own = np.tile(1 + r.normal(0, .16, 6), fires // 6 + 1)[:fires]
    ex = scatter(n, (np.arange(fires) + r.normal(0, .02, fires)) / fires * n, (1 - np.exp(-u / .0006)) * np.exp(-u / .003) * (own * (1 + r.normal(0, .08, fires)))[:, None])
    ex = shape(ex - ex.mean(), lambda f: (.4 + bp(120, 1.2)(f) + .7 * bp(420, 1.4)(f)) * lp(1800, 1)(f) * hp(40, 1)(f))
    x = x / x.std() + .9 * ex / ex.std() + .30 * noise(r, n, curve((100, -10), (400, 0), (1500, -4), (6000, -24)))
    return level(shape(x, mul(air(120), lp(2600, 1)))[None], -28), dict(ROOM, distance_m=150)


def boat():
    """Twin V8 speedboat: uneven burble under water, hull slapping the chop."""
    r, T = rng_for("boat_loop"), 8
    n = secs(T); x = np.zeros(n); u = np.arange(secs(.02)) / SR
    for turns in (232, 235):                                              # cycles in the loop: the two engines beat against each other
        k = np.arange(turns * 8); late = np.array([0, .12, -.10, .06, .02, -.12, .10, -.05])[k % 8]
        x += scatter(n, ((k + late) / (turns * 8) * n) % n, (1 - np.exp(-u / .0005)) * np.exp(-u / .0022) * r.normal(1, .12, (k.size, 1)))
    x = shape(x - x.mean(), lambda f: (.4 + 1.2 * bp(118, 1.3)(f) + .9 * bp(260, 1.6)(f) + .5 * bp(640, 1.8)(f)) * hp(45, 1)(f) * lp(2600, 1)(f))
    wash = noise(r, n, curve((100, -14), (400, -4), (1200, 0), (3500, -6), (10000, -26))) * lfo(r, n, 1.2, 2.5); slap = np.zeros(n)
    for q in np.cumsum(r.uniform(.3, .75, 40)):
        if q < T: m = secs(.22); add_wrapped(slap, secs(q), r.uniform(.4, 1.3) * noise(r, m, curve((60, -4), (140, 0), (500, -6), (2500, -18))) * np.exp(-np.arange(m) / SR / .045) * (1 - np.exp(-np.arange(m) / SR / .003)))
    return level(shape(x / x.std() + .5 * wash + .8 * slap, air(50))[None], -28), dict(ROOM, distance_m=55)


def jet():
    """Airliner low overhead: broad roar, a little fan."""
    r, n = rng_for("jet_loop"), secs(10); t = np.arange(n) / SR
    x = noise(r, n, curve((30, -9), (80, -1), (180, 0), (500, -5), (1500, -15), (5000, -34))) * lfo(r, n, 9, 2.2) + .25 * noise(r, n, curve((200, -16), (700, -4), (1500, 0), (3500, -6), (9000, -22)))
    x = x + .05 * np.sin(2 * np.pi * 1180 * t + 2 * drift(r, n, 3))
    return level(shape(x, air(300))[None], -27), dict(ROOM, distance_m=350)


def speaker_music():
    """A loudspeaker on the beach or in the square: own beat of eight bars at 104, nobody's tune."""
    r, n = rng_for("speaker_music"), secs(32 * 60 / 104); beat, x = n / 32, np.zeros(n)
    tone = lambda f, d, m: sum(np.sin(2 * np.pi * f * q * np.arange(m) / SR) / q ** 1.4 for q in range(1, 7)) * np.exp(-np.arange(m) / SR / d) * (1 - np.exp(-np.arange(m) / SR / .002))
    chords = [(220.0, 261.6, 329.6), (174.6, 220.0, 261.6), (196.0, 246.9, 293.7), (164.8, 207.7, 246.9)]; hit = lambda k: r.standard_normal(k)
    for i in range(32):
        m = secs(.25); u = np.arange(m) / SR
        add_wrapped(x, i * beat, 1.1 * np.sin(2 * np.pi * (52 * u + 90 * .025 * (1 - np.exp(-u / .025)))) * np.exp(-u / .09) * (1 - np.exp(-u / .001)))
        c = chords[(i // 4) % 4]
        for e in (0, .75, 1.5, 2.0, 2.75, 3.25) if i % 4 == 0 else ():
            for f in c: add_wrapped(x, (i + e) * beat, .16 * tone(f, .16, secs(.5)) * r.uniform(.8, 1))
        for e in (0, .75): add_wrapped(x, (i + e) * beat, .42 * tone(c[0] / 4, .22, secs(.4)))
        if i % 2: m = secs(.15); add_wrapped(x, i * beat, .35 * filt(hit(m), bp(1700, .9), .01) * np.exp(-np.arange(m) / SR / .05))
        for e in (.25, .5, .75): m = secs(.05); add_wrapped(x, (i + e) * beat, r.uniform(.05, .11) * filt(hit(m), hp(5500, 1), .01) * np.exp(-np.arange(m) / SR / .014))
    for i in (0, 1.5, 3, 5, 6):                                           # three-two clave
        for bar in range(4): add_wrapped(x, (bar * 8 + i) * beat, .16 * strikes(r, 1, .08, 2350., .012, .0002)[0])
    return level(_street(r, shape(x, mul(hp(95, 2), lp(5500, 1))), .3, .5)[None], -28), dict(ROOM, distance_m=10)


JOBS = {
    # wail, wail, wail, yelp: what a driver switches through in traffic
    "siren_police": siren("siren_police", 21.0, ((4.5, .36, 650, 1500, 4), (.30, .5, 700, 1450, 10)), 1350, .35),
    "siren_ambulance": siren("siren_ambulance", 19.2, ((5.4, .42, 560, 1260, 2), (.40, .55, 620, 1250, 21)), 1100, .35),
    "heli_loop": helicopter, "prop_loop": propeller, "boat_loop": boat, "jet_loop": jet, "speaker_music": speaker_music,
}
