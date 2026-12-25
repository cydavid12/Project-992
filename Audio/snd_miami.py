"""Miami's own sounds: surf by distance, bay night, crowd, clubs through walls, laughing gulls, a deck overhead,
other people's engines, a distant siren. Loops are circular, so they have no seam."""
from snd_core import *
from snd_events import still, moving, line, HEAD


def beach(name, seconds, period, metres, rms):
    """Breakers of a low Atlantic swell on a flat sand beach. Each wave folds over a short stretch at a time (so it runs along the shore),
    then hisses back. `metres`: air already in the file."""
    def job():
        r, n = rng_for(name), secs(seconds)
        out, k = np.zeros((2, n)), int(round(seconds / period))
        for q in (np.arange(k) + r.uniform(-.3, .3, k)) / k * n:
            a, side, run = r.lognormal(-.2, .45), r.uniform(-.6, .6), r.choice([-1, 1]) * r.uniform(.3, .8)
            for part in range(5):                                          # five stretches of the same crest, one after the other
                L, late = secs(r.uniform(4.5, 7.5)), secs(part * r.uniform(.25, .7))
                u = np.arange(L) / SR
                rise, fall = r.uniform(.35, .9), r.uniform(.9, 1.7)
                e = np.where(u < rise, (u / rise) ** 2, np.exp(-(u - rise) / fall)) * np.cos(np.clip((u / u[-1] - .7) / .3, 0, 1) * np.pi / 2) ** 2
                thud = noise(r, L, curve((30, -7), (70, 0), (180, -3), (500, -14), (1500, -30))) * e
                roar = noise(r, L, curve((150, -14), (400, -2), (900, 0), (2500, -7), (7000, -20))) * e ** 1.4
                hiss = noise(r, L, curve((900, -22), (2500, -5), (5000, 0), (9000, -5), (15000, -16))) * np.exp(-((u - rise - 2.2) / 1.3) ** 2) * (1 + .25 * noise(r, L, lp(25, 1)))
                add_wrapped(out, q + late, a * r.uniform(.5, 1) * pan(.8 * thud + roar + .22 * hiss, np.clip(side + run * (part / 4 - .5), -1, 1)))
        x = out / out.std() + .28 * stereo_noise(r, n, curve((40, -8), (120, 0), (500, -5), (1500, -12), (5000, -28)), .9) * lfo(r, n, .3, 1.5)
        return level(shape(x, mul(air(metres), hp(35, 1))), rms), dict(kind="ambience", bus="environment", loop=True, distance_m=metres)
    return job


def deck_above():
    """Under an elevated road: the low roar of wheels through concrete, and joints struck now and then overhead."""
    r, n = rng_for("deck_above"), secs(12)
    x = stereo_noise(r, n, curve((25, -10), (45, -2), (75, 0), (140, -4), (320, -10), (900, -20), (3000, -38)), .5) * lfo(r, n, .5, 2.5)
    x /= x.std()
    for q in np.sort(r.uniform(0, n, 11)):
        for lag, a in ((0, 1.0), (secs(2.9 / r.uniform(24, 31)), .85)):       # two axles
            m = secs(.28)
            g = strikes(r, 4, .28, np.array([46., 71., 118., 205.]) * r.uniform(.94, 1.06, 4), np.array([.07, .055, .03, .018]), .002) * np.array([[1], [.9], [.45], [.18]])
            add_wrapped(x, q + lag, pan((g.sum(0)[:m]) * a * r.lognormal(0, .5) * 1.1, r.uniform(-.6, .6)))
    return level(shape(x, hp(28, 2)), -33), dict(kind="ambience", bus="environment", loop=True)


def crowd():
    """Restaurant terraces and pavement on a busy evening: thirty voices without words, laughter, glasses and cutlery."""
    r, n = rng_for("crowd_street"), secs(18)
    out = np.zeros((2, n))
    vowels = np.array([(320, 2200, 2900), (500, 1750, 2500), (720, 1200, 2500), (480, 900, 2400), (340, 850, 2300), (600, 1500, 2550)], float)
    for v in range(30):
        low = r.random() < .5
        f0, s = (r.uniform(100, 150), 1.0) if low else (r.uniform(175, 250), 1.16)
        f = f0 * (1 + .16 * drift(r, n, 1.4, .2) + .02 * drift(r, n, 9, .1))
        ph = np.cumsum(f) / SR
        ph = ph * round(ph[-1]) / ph[-1] + r.random()
        src = sum(np.sin(2 * np.pi * k * ph) / k ** 1.25 for k in range(1, 15)) + .30 * noise(r, n, hp(1500, 1))
        syl = np.clip(drift(r, n, 5.2, .05) * 1.7 + .1, 0, 1) ** .8 * np.clip(drift(r, n, .35, .1) * 2.4 + .3, 0, 1)
        w = np.stack([np.clip(drift(r, n, 4.4, .05), 0, 1) ** 2 + .02 for _ in vowels])
        w /= w.sum(0)
        S = np.fft.rfft(src); F = np.fft.rfftfreq(n, 1 / SR); x = 0
        for k, (a, b, c) in enumerate(vowels * s):
            x = x + w[k] * np.fft.irfft(S * (bp(a, 5)(F) + .55 * bp(b, 8)(F) + .3 * bp(c, 9)(F)), n)
        d = r.uniform(8, 45)
        out += pan(shape(x / x.std() * syl, mul(air(d), lp(2600 if d < 20 else 1800, 1), hp(130, 1))), r.uniform(-.95, .95)) * (12 / d) ** .8
    out /= out.std()
    for q in r.uniform(0, n, 5):                                              # laughter: a falling row of breathy bursts
        f, t = r.choice([190, 260, 310]) * r.uniform(.9, 1.1), 0.0
        side, a = r.uniform(-.8, .8), r.uniform(.5, 1.1)
        for h in range(int(r.integers(4, 8))):
            m = secs(.13); u = np.arange(m) / SR
            ph = 2 * np.pi * np.cumsum(f * (1.15 - .9 * u)) / SR
            g = (sum(np.sin(k * ph) / k for k in range(1, 9)) + .5 * r.standard_normal(m)) * np.sin(np.pi * np.arange(m) / m) ** 2
            g = filt(g, lambda F_: bp(780, 4)(F_) + .5 * bp(1350, 6)(F_) + .2 * bp(2700, 6)(F_), .02)
            add_wrapped(out, q + t * SR, pan(a * .87 ** h * g / max(g.std(), 1e-9) * .8, side))
            t += r.uniform(.17, .22); f *= .965
    for q in r.uniform(0, n, 26):                                             # glass and cutlery
        f = r.uniform(2300, 5200)
        g = strikes(r, 1, .25, f, r.uniform(.012, .05), .0003, partials=((1, 1), (2.32, .6), (3.9, .3)))[0]
        add_wrapped(out, q, pan(r.lognormal(-1.1, .5) * g, r.uniform(-1, 1)))
    k = r.standard_normal((2, secs(.6))) * np.exp(-np.arange(secs(.6)) / SR / .12)
    wet = np.stack([np.fft.irfft(np.fft.rfft(c) * np.fft.rfft(g, n), n) for c, g in zip(out, k)])
    return level(out + .55 * wet / wet.std() * out.std(), -36), dict(kind="ambience", bus="environment", loop=True, distance_m=15)


def club():
    """Dance music as it leaves a building: only the bottom octaves get through the wall. Own beat, eight bars at 120, nobody's tune."""
    r, n = rng_for("club_far"), secs(16)
    beat, x = secs(.5), np.zeros(n)
    bass = [55.0, 0, 55.0, 65.4, 0, 55.0, 49.0, 0] * 2 + [43.65, 0, 43.65, 55.0, 0, 49.0, 41.2, 0] * 2
    for i in range(32):
        m = secs(.32); u = np.arange(m) / SR
        add_wrapped(x, i * beat, np.sin(2 * np.pi * (47 * u + 95 * .028 * (1 - np.exp(-u / .028)))) * np.exp(-u / .11) * (1 - np.exp(-u / .0015)))
        for half in (0, 1):
            f = bass[(2 * i + half) % 32]
            if f:
                m = secs(.21); u = np.arange(m) / SR
                add_wrapped(x, i * beat + half * beat // 2 + secs(.012), .55 * (np.sin(2 * np.pi * f * u) + .5 * np.sin(4 * np.pi * f * u) + .25 * np.sin(6 * np.pi * f * u)) * np.sin(np.pi * np.arange(m) / m) ** .5)
        if i % 2:
            add_wrapped(x, i * beat, .16 * noise(r, secs(.16), bp(900, 1.2)) * np.exp(-np.arange(secs(.16)) / SR / .05))
    s = np.stack([shape(x, lambda f: (bp(58, 1.1)(f) + .5 * bp(120, 1.5)(f) + .12 * lp(1000, 2)(f)) * lp(420, 1)(f)), np.roll(shape(x, lambda f: (bp(62, 1.2)(f) + .5 * bp(108, 1.6)(f) + .10 * lp(900, 2)(f)) * lp(400, 1)(f)), secs(.004))])
    return level(shape(s, hp(32, 2)), -34), dict(kind="ambience", bus="environment", loop=True, distance_m=60)


def insects():
    """A warm night in the gardens: snowy tree crickets, a few ground crickets, a far katydid. Rates and pitches of about 22 C."""
    r, n = rng_for("insects_night"), secs(20)
    t, out = np.arange(n) / SR, np.zeros((2, n))
    for i in range(11):
        f, rate, d = r.uniform(2700, 3300), round(r.uniform(2.2, 2.9) * 20) / 20, r.uniform(8, 60)
        ph = (t * rate + r.random()) % 1
        chirp = np.clip(np.sin(np.pi * np.clip(ph / .42, 0, 1)), 0, 1) ** .6 * (.5 + .5 * np.sin(2 * np.pi * round(46 * 20) / 20 * t + r.uniform(0, 6))) ** 1.5
        out += pan(np.sin(2 * np.pi * round(f * 20) / 20 * t + 1.2 * drift(r, n, 7)) * chirp * lfo(r, n, .4, 3), r.uniform(-1, 1)) * (10 / d) ** .8
    for i in range(6):
        f, d = r.uniform(4300, 5600), r.uniform(15, 70)
        on = np.clip(drift(r, n, .5, .1) * 3 + .4, 0, 1)
        out += pan(shape(noise(r, n, bp(f, 55)) * (.55 + .45 * np.sin(2 * np.pi * round(r.uniform(30, 58) * 20) / 20 * t)) * on, air(d)), r.uniform(-1, 1)) * (10 / d) ** .8 * .8
    return level(out + .05 * stereo_noise(r, n, curve((2000, -10), (5000, 0), (9000, -8)), 1), -44), dict(kind="ambience", bus="environment", loop=True, distance_m=20)


def laughing_gull(name, calls, metres):
    """The common gull of Miami: a quick nasal 'ha-ha-ha', then long falling notes."""
    def job():
        r, n = rng_for(name), secs(4.2)
        x, q, p = np.zeros((2, n)), .04, r.uniform(-.7, .7)
        for i in range(calls):
            long_ = i >= calls - 2
            d, f0 = (r.uniform(.30, .42), 1230) if long_ else (r.uniform(.085, .12), 1330)
            m = secs(d); u = np.arange(m) / m
            f = f0 * r.uniform(.97, 1.03) * (.80 + .30 * np.sin(np.pi * np.clip(u * 1.5, 0, 1)) - .26 * u) * (1 + .010 * noise(r, m, lp(90, 1)))
            ph = 2 * np.pi * np.cumsum(f) / SR
            g = sum(np.sin(k * ph + r.uniform(0, 6)) * np.exp(-((np.log2(k * f0 / 2700)) / .75) ** 2) for k in range(1, 9)) * (1 + .3 * np.sin(2 * np.pi * 82 * u * d)) + .22 * noise(r, m, bp(3000, 1.2))
            g = filt(g * np.sin(np.pi * u) ** .5, air(metres), .03)
            if secs(q) + m < n:
                x[:, secs(q):secs(q) + m] += pan(g, np.clip(p + .08 * i, -1, 1)) * r.uniform(.7, 1)
            q += d + (r.uniform(.07, .12) if not long_ else r.uniform(.12, .2))
        return level(fade_ends(echoes(r, x.mean(0), .10, .7, .05, .2, 2600) * .4 + x, .004, .3), -37), still(metres)
    return job


# ---------- other people's vehicles ----------
def motor(name, seconds, cylinders, rpm, uneven, body, bright, clatter, roar, rms, kind="traffic"):
    """A closed car heard from outside: firing pulses softened by a big silencer, the engine's own rattle, fan and intake air."""
    def job():
        r, n = rng_for(name), secs(seconds)
        cyc = round(seconds * rpm / 120)
        fires = cyc * cylinders
        own = 1 + r.normal(0, uneven, cylinders)
        pos = (np.arange(fires) + np.tile(r.normal(0, .03, cylinders), cyc) + r.normal(0, .008, fires)) / fires * n
        gap = n / fires / SR
        u = np.arange(secs(min(3.5 * gap, .09))) / SR
        amp = np.tile(own, cyc) * (1 + r.normal(0, .07, fires))
        x = scatter(n, pos, ((1 - np.exp(-u / .0012)) * np.exp(-u / (.32 * gap)))[None] * amp[:, None])
        x = shape(x - x.mean(), lambda f: (.35 + sum(a * bp(c, q)(f) for c, q, a in body)) * lp(bright, 1)(f) * hp(28, 1)(f))
        x /= x.std()
        if clatter:
            m = secs(.012)
            G = noise(r, fires * m, curve((500, -12), (1100, 0), (2600, -2), (5000, -10), (9000, -22))).reshape(fires, m) * np.exp(-np.arange(m) / SR / .0022) * amp[:, None] * r.lognormal(0, .3, (fires, 1))
            c = scatter(n, pos + .002 * SR, G)
            x += clatter * c / c.std()
        x += roar * noise(r, n, curve((80, -10), (250, -2), (700, 0), (1800, -5), (5000, -18), (12000, -34)))
        return level(shape(x, mul(hp(30, 2), air(10)))[None] * lfo(r, n, 1.0, .6), rms), dict(kind=kind, bus="road", loop=True, rpm=round(cyc * 120 / seconds), distance_m=10)
    return job


def siren():
    """An American patrol car on call: electronic wail, horn speaker, passing at 22 m/s; early and late it comes off the house fronts."""
    r, T, pre = rng_for("siren_pass"), 12.0, .9
    n = secs(T + pre + .3)
    t = np.arange(n) / SR
    c = (t % 4.6) / 4.6                                                         # 1.7 s up, 2.9 s down
    f = 640 + 800 * np.where(c < .37, np.sin(np.pi / 2 * c / .37), np.exp(-(c - .37) / .28) * (1 - ((c - .37) / .63) ** 3))
    ph = np.cumsum(f) / SR
    x = np.tanh(2.2 * (np.sin(2 * np.pi * ph) + .25 * np.sin(4 * np.pi * ph)))
    x = filt(x, lambda q: (bp(1300, .9)(q) + .5 * bp(2600, 1.5)(q)) * hp(450, 2)(q) * lp(4500, 1)(q))
    x = x / x.std() + .25 * noise(r, n, curve((80, -8), (300, 0), (1000, -2), (4000, -18)))
    s, facts = passby(x, T, line((-7, -22 * 6.6, 1.5), (0, 22, 0)), line(HEAD, (0, 0, 0)), pre, ref=30, ground=.5)
    s = s / (1 + (np.abs(s) / (3 * s.std())) ** 2) ** .5                          # the pass itself must not startle anybody
    s = s + .8 * echoes(r, s.mean(0), .5, 1.1, .06, .25, 2200) * .5
    return level(fade_ends(s, 1.5, 2.5), -36), moving(facts, speed_mps=22)


JOBS = {
    "surf_near": beach("surf_near", 40, 7.5, 40, -31), "surf_far": beach("surf_far", 32, 6.5, 260, -36),
    "deck_above": deck_above, "crowd_street": crowd, "club_far": club, "insects_night": insects, "siren_pass": siren,
    "gull_laugh_a": laughing_gull("gull_laugh_a", 9, 60), "gull_laugh_b": laughing_gull("gull_laugh_b", 5, 35), "gull_laugh_c": laughing_gull("gull_laugh_c", 12, 130),
    "veh_petrol": motor("veh_petrol", 6, 4, 1500, .10, ((75, 1.5, 1.2), (180, 1.5, .8), (420, 1.5, .4)), 700, .10, .55, -30),
    "veh_diesel": motor("veh_diesel", 6, 6, 1300, .14, ((50, 1.3, 1.2), (120, 1.4, 1.0), (330, 1.4, .6)), 900, .55, .6, -28),
    "veh_moto": motor("veh_moto", 6, 2, 3000, .16, ((110, 1.4, 1.0), (260, 1.5, 1.1), (700, 1.4, .8)), 2200, .15, .25, -28),
    "veh_exotic": motor("veh_exotic", 6, 10, 3200, .07, ((140, 1.3, .9), (300, 1.3, 1.1), (640, 1.3, 1.0), (1400, 1.4, .6)), 3200, .05, .22, -27),
}
