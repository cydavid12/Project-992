"""One-shot events at stated distances. Moving sources are computed from their path, so Doppler, level, air
absorption, delay and the ground reflection belong to each other. Still sources carry distance_m and delay_s."""
from snd_core import *
import snd_engine as eng


def still(d, rms=None, peak=None, sync=0.0, bus="environment", law=True, **k):
    m = dict(kind="event", bus=bus, loop=False, distance_m=d, delay_s=round(d / C, 3), sync_s=sync, **k)
    if law:
        m["gain_law"] = f"{d}/metres, clamped 0.3-2"
    return m


def moving(facts, **k):
    return dict(kind="event", bus="environment", loop=False, **facts, use="start sync_s before the closest approach is seen", **k)


def line(p0, v):
    p0, v = np.array(p0, float)[:, None], np.array(v, float)[:, None]
    return lambda t: p0 + v * t


HEAD = np.array([0, 0, 1.5])


# ---------- trains ----------
def train_pass():
    """Six cars, 24 m/s, 35 m away on a viaduct: wheel roar from every bogie, axles hitting one rail joint."""
    r, T, v = rng_for("evt_train_pass"), 9.0, 24.0
    out, n = np.zeros((2, secs(T))), secs(T + 1.2)
    roar = curve((40, -14), (90, -7), (250, -5), (600, 0), (1200, 0), (2500, -7), (6000, -20), (14000, -40))
    ear = line(HEAD, (0, 0, 0))
    for c in range(6):
        for end in (2.4, 17.6):
            y0 = -v * 4.5 + 58 - (c * 20 + end)
            x = noise(r, n, roar) * (1 + .12 * np.sin(2 * np.pi * v / 2.7 * np.arange(n) / SR + r.uniform(0, 6)))
            s, facts = passby(x, T, line((-35, y0, 6), (0, v, 0)), ear, 1.0, ref=35, ground=.2)
            out += s * r.uniform(.75, 1.2)
    t = np.arange(secs(T)) / SR
    axle = [(-(-v * 4.5 + 58 - (c * 20 + e + a)) + 0) / v for c in range(6) for e in (2.4, 17.6) for a in (-1.15, 1.15)]
    for q in axle:                                            # the joint is straight across from the camera
        g = strikes(r, 4, .16, np.array([190., 420., 980., 2300.]) * r.uniform(.98, 1.02, 4), np.array([.022, .014, .007, .003]), .0004) * np.array([[1], [.9], [.6], [.25]])
        i = secs(q + 35 / C)
        if 0 < i < t.size - g.shape[1]:
            out[:, i:i + g.shape[1]] += pan(filt(g.sum(0), air(35), .02), -.75) * r.uniform(1.2, 1.7)
    rumble = noise(r, t.size, curve((25, -4), (45, 0), (80, -6), (160, -20))) * env(t, (0, 0), (2.6, 1), (6.3, 1), (9, 0))
    out = out + .5 * rumble
    return level(fade_ends(out, .35, .6), -32), dict(kind="event", bus="environment", loop=False, distance_m=35, speed_mps=v, sync_s=round(T / 2, 2), delay="included in the file")


def horn(r, n, tones, on, off, buzz, wob=.002):
    """Air horn: many harmonics that lock while the pressure builds, a slight fall at the end, breath noise."""
    t = np.arange(n) / SR
    e = env(t, (0, 0), (on, 1), (off, 1), (off + .16, 0), (t[-1] + 1, 0))
    x = np.zeros(n)
    for f0 in tones:
        f = f0 * (1 - .05 * np.exp(-t / .05) - .03 * np.clip((t - off) / .16, 0, 1)) * (1 + wob * drift(r, n, 6))
        ph = 2 * np.pi * np.cumsum(f) / SR
        for k in range(1, int(min(40, 11000 / f0)) + 1):
            x += np.sin(k * ph + r.uniform(0, 6)) * k ** -buzz * e ** (1 + .10 * k) * (1 + .15 * drift(r, n, 9))
    return x + .05 * x.std() * noise(r, n, bp(1800, .8)) * e


def train_horn():
    r, n = rng_for("train_horn"), secs(2.6)
    x = filt(horn(r, n, (311, 392), .09, .95, .75), mul(lambda f: .4 + bp(900, 1)(f), air(300)))
    return level(fade_ends(echoes(r, x, .35, 2.2, .12, .5, 1500), .004, .4), -27), still(300)


def car_horn():
    r, n = rng_for("car_horn"), secs(1.1)
    x = filt(horn(r, n, (402, 499), .018, .34, .45), mul(lambda f: .25 + bp(2300, 1.1)(f) + .6 * bp(900, 1.2)(f), air(60)))
    return level(echoes(r, x, .30, 1.0, .03, .15, 2200).mean(0)[None] * fade_ends(np.ones(n), .001, .25), -27), still(60, use="traffic, always distant and short")


def ship_horn():
    r, n = rng_for("ship_horn"), secs(5)
    x = filt(horn(r, n, (92, 116.5), .45, 2.7, .55, .001), mul(lambda f: .5 + bp(280, 1)(f), air(1500), lp(1400, 1)))
    return level(fade_ends(echoes(r, x, .55, 4.5, .35, 1.4, 600).mean(0)[None], .01, .7), -28), still(1500)


# ---------- aircraft and boats ----------
def helicopter():
    """Two-blade light helicopter, 150 m up, 45 m/s: rotor slap at 13 Hz, tail rotor, turbine."""
    r, T, pre = rng_for("helicopter_pass"), 10.0, 2.2
    n = secs(T + pre + .4)
    t = np.arange(n) / SR
    ph = np.cumsum(13.0 * (1 + .004 * drift(r, n, 1))) / SR
    fires = np.arange(1, int(ph[-1]))
    pos = np.interp(fires, ph, np.arange(n))
    u = np.arange(secs(.06)) / SR
    G = np.stack([(-np.exp(-((u - .016) / w) ** 2) * np.sign(u - .016 + w * .25) * np.abs((u - .016) / w) ** .4 + .5 * r.standard_normal(u.size) * np.exp(-((u - .02) / .008) ** 2)) * a
                  for w, a in zip(r.uniform(.0028, .0042, fires.size), np.where(fires % 2, 1, .82) * r.uniform(.85, 1.15, fires.size))])
    slap = filt(scatter(n, pos, G), curve((20, -6), (45, 0), (160, 0), (500, -8), (1500, -18), (5000, -36)))
    wash = noise(r, n, curve((40, -8), (120, 0), (400, -4), (1500, -14), (6000, -34))) * (1 + .5 * np.cos(2 * np.pi * ph))
    q = 2 * np.pi * np.cumsum(np.full(n, 86.0)) / SR
    tail = sum(np.sin(k * q + r.uniform(0, 6)) / k ** .7 for k in range(1, 12)) * (1 + .2 * drift(r, n, 5))
    turb = noise(r, n, lambda f: bp(3100, 25)(f) + .6 * bp(5200, 30)(f)) + .3 * noise(r, n, curve((500, -10), (2000, 0), (6000, -6)))
    x = slap / slap.std() + .45 * wash + .14 * tail + .10 * turb
    s, facts = passby(x, T, line((130, -45 * 4.6, 150), (0, 45, 0)), line(HEAD, (0, 0, 0)), pre, ref=200, ground=.6)
    return level(fade_ends(s, .9, 1.2), -31), moving(facts, distance_m=facts["closest_m"], speed_mps=45)


def jet():
    """Airliner on approach, 600 m up: roar that turns from hiss to rumble as the tailpipes face the listener."""
    r, T, pre, v = rng_for("jet_pass"), 11.0, 4.6, 95.0
    n = secs(T + pre + .4)
    t = np.arange(n) / SR - pre
    y = v * (t - 4.2)
    ang = np.arctan2(y, 620)                                  # -90 deg ahead of the listener .. +90 past
    fan = noise(r, n, lambda f: curve((200, -16), (700, -4), (1500, 0), (3500, -6), (9000, -22))(f)) + .5 * sum(np.sin(2 * np.pi * f * t + 2 * drift(r, n, 3)) for f in (1180, 2360)) * (1 + .4 * drift(r, n, 8))
    core = noise(r, n, curve((30, -9), (80, -1), (180, 0), (500, -6), (1500, -17), (5000, -36))) * (1 + .15 * noise(r, n, lp(12, 1)))
    x = .55 * fan * np.exp(-((ang + .5) / .55) ** 2) + core * (.35 + 1.1 * np.exp(-((ang - .75) / .55) ** 2))
    s, facts = passby(x, T, line((-160, -v * 4.2, 600), (0, v, 0)), line(HEAD, (0, 0, 0)), pre, ref=600, ground=.6)
    return level(fade_ends(s, 1.4, 1.8), -32), moving(facts, distance_m=facts["closest_m"], speed_mps=v)


def boat():
    """Twin-engined speedboat, 17 m/s, 55 m off: uneven V8 burble under water, hull slapping the chop."""
    r, T, pre = rng_for("boat_pass"), 8.0, .8
    n = secs(T + pre + .3)
    t = np.arange(n) / SR
    x = np.zeros(n)
    for f0, p in ((3480 / 60 / 2, 0), (3530 / 60 / 2, .4)):   # one cycle = two turns; the banks fire unevenly
        ph = np.cumsum(f0 * (1 + .008 * drift(r, n, 2))) / SR + p
        k = np.arange(1, int(ph[-1]) * 8)
        late = np.array([0, .12, -.10, .06, .02, -.12, .10, -.05])[k % 8]
        pos = np.interp(k / 8 + late / 8, ph, np.arange(n))
        pos = pos[(pos > 2) & (pos < n - 2)]
        u = np.arange(secs(.02)) / SR
        G = (1 - np.exp(-u / .0005)) * np.exp(-u / .0022) * r.normal(1, .12, (pos.size, 1))
        x += scatter(n, pos, G)
    x = filt(x - x.mean(), lambda f: (.4 + 1.2 * bp(118, 1.3)(f) + .9 * bp(260, 1.6)(f) + .5 * bp(640, 1.8)(f)) * (1j * f / 500) / (1 + 1j * f / 500) * lp(2600, 1)(f))
    x /= x.std()
    wash = noise(r, n, curve((100, -14), (400, -4), (1200, 0), (3500, -6), (10000, -26)))
    slap = np.zeros(n)
    for q in np.cumsum(r.uniform(.22, .62, 40)):
        m = secs(.22)
        if secs(q) + m < n:
            slap[secs(q):secs(q) + m] += r.uniform(.4, 1.3) * noise(r, m, curve((60, -4), (140, 0), (500, -6), (2500, -18))) * np.exp(-np.arange(m) / SR / .045) * (1 - np.exp(-np.arange(m) / SR / .003))
    s, facts = passby(x + .5 * wash * (1 + .35 * noise(r, n, lp(8, 1))) + .9 * slap, T, line((55, -17 * 3.9, .6), (0, 17, 0)), line(HEAD, (0, 0, 0)), pre, ref=55, ground=.8)
    return level(fade_ends(s, .5, .8), -30), moving(facts, distance_m=facts["closest_m"], speed_mps=17)


# ---------- supercars ----------
def supercar(name, T, tp, rp, load, start, v, cam, rms, note):
    def job():
        r, pre = rng_for(name), .75
        n = T + pre + .3
        parts, rpm = eng.running(r, n, np.array(tp) + pre, rp, load, .03, start=2)
        ex, inn, knock, ticks, hiss = parts
        roll = noise(r, secs(n), curve((60, -16), (200, -9), (600, -1), (1000, 0), (2000, -7), (5000, -20), (12000, -40)))
        rush = noise(r, secs(n), curve((80, -6), (250, 0), (900, -6), (3000, -18), (9000, -36)))
        x = ex + .35 * inn + .05 * knock + .02 * hiss + (.55 * roll + .20 * rush) * (abs(v) / 35)
        s, facts = passby(x, T, line(start, (0, v, 0)), line(HEAD, (0, cam, 0)), pre, ref=8, ground=.5)
        return level(fade_ends(s, .35, .6), rms), moving(facts, speed_mps=v, camera_mps=cam, note=note, rpm_range=[int(min(rp)), int(max(rp))])
    return job


supercar_oncoming = supercar("supercar_oncoming", 5.0, (0, 5), (6300, 6900), .9, (-5.5, 51 * 2.3, .5), -35.0, 16.0, -26, "other carriageway, full load")
supercar_overtake = supercar("supercar_overtake", 6.5, (0, 2.6, 2.72, 6.5), (5600, 7900, 6100, 7900), 1.0, (3.6, -14 * 2.9, .5), 30.0, 16.0, -25, "same direction, one upshift just before it passes")


# ---------- animals ----------
def gulls():
    """Three far calls: a voice that jumps up and falls, rich in harmonics, shaped by a small throat."""
    r, n = rng_for("gulls_distant"), secs(3.2)
    x = np.zeros((2, n))
    q = .05
    for i, (f0, d) in enumerate(((980, .34), (1060, .30), (1010, .26), (930, .30), (1090, .24), (900, .42))):
        m = secs(d)
        u = np.arange(m) / m
        f = f0 * (.72 + .42 * np.sin(np.pi * np.clip(u * 1.25, 0, 1)) ** .7 - .22 * u) * (1 + .012 * noise(r, m, lp(70, 1)))
        ph = 2 * np.pi * np.cumsum(f) / SR
        g = sum(np.sin(k * ph + r.uniform(0, 6)) * np.exp(-((np.log2(k * f / 2300)) / .9) ** 2) for k in range(1, 9)) + .15 * noise(r, m, bp(2600, 1.5))
        g = filt(g * np.sin(np.pi * u) ** .6 * np.exp(-.6 * u), air(90), .05)
        x[:, secs(q):secs(q) + m] += pan(g, -.5 + .22 * i) * r.uniform(.5, 1)
        q += d + r.uniform(.08, .32)
    return level(fade_ends(echoes(r, x.mean(0), .12, .9, .05, .2, 2500), .004, .3), -35), still(90, aliases=["gulls_distant"])


def whale():
    r, n = rng_for("whale_breath"), secs(3.4)
    t = np.arange(n) / SR
    blow = noise(r, n, lambda f: curve((80, -14), (250, -2), (600, 0), (1500, -6), (4000, -17), (9000, -32))(f) * (1 + .9 * bp(310, 3)(f) + .5 * bp(870, 4)(f))) * env(t, (0, 0), (.05, 1), (.28, .7), (1.15, 0), (4, 0))
    draw = noise(r, n, lambda f: curve((100, -20), (500, -3), (1100, 0), (2500, -10), (7000, -28))(f) * (.4 + bp(620, 3)(f))) * env(t, (0, 0), (1.25, 0), (1.6, .26), (2.0, .20), (2.25, 0), (4, 0))
    mist = rain_of(r, n, 700, .008, 2000, 6000, .0012, .8, 0)[0] * env(t, (0, 0), (.3, 0), (.8, .10), (2.6, 0), (4, 0))
    x = filt(blow + draw + mist, air(180))
    return level(fade_ends(echoes(r, x, .22, 2.4, .25, .7, 900).mean(0)[None], .003, .5), -34), still(180)


def wings():
    r, n = rng_for("wing_flap_far"), secs(1.8)
    x = np.zeros(n)
    for i, q in enumerate(np.cumsum([.03, .27, .28, .30, .33, .37])):   # a large bird: strong down-stroke, soft return
        for lag, a, d in ((0, 1, .10), (.13, .35, .07)):
            m = secs(d)
            if secs(q + lag) + m >= n:
                continue
            u = np.arange(m) / m
            x[secs(q + lag):secs(q + lag) + m] += a * (1 - .10 * i) * np.sin(np.pi * u ** .6) ** 2 * noise(r, m, curve((60, -6), (160, 0), (450, -3), (1200, -11), (4000, -24), (9000, -40)))
    return level(fade_ends(filt(x, air(25)), .003, .1)[None], -40), still(25, aliases=["wing_beats"])


# ---------- large and violent ----------
def avalanche():
    r, n = rng_for("avalanche_rumble"), secs(9)
    t = np.arange(n) / SR
    e = env(t, (0, 0), (1.0, .25), (3.2, 1), (5.2, .9), (9, 0))
    low = noise(r, n, curve((16, -4), (30, 0), (60, -2), (120, -9), (300, -24), (900, -50))) * (1 + .5 * noise(r, n, lp(3, 1)))
    rush = noise(r, n, curve((80, -8), (220, 0), (600, -8), (1500, -24), (4000, -50))) * env(t, (0, 0), (2.0, .1), (4.2, 1), (6, .6), (9, 0))
    x = e * low + .28 * rush
    m = secs(.5)
    for q in r.uniform(.5, 6.5, 22):                          # blocks and slabs giving way
        x[secs(q):secs(q) + m] += e[secs(q)] * r.uniform(.4, 1.6) * noise(r, m, curve((25, -2), (55, 0), (120, -8), (300, -25))) * np.exp(-np.arange(m) / SR / .09) * (1 - np.exp(-np.arange(m) / SR / .008))
    return level(fade_ends(echoes(r, filt(x, air(1500)), .35, 4, .4, 1.5, 300).mean(0)[None], .2, 1.2), -28), still(1500, aliases=["powder_rumble"])


def firework(name, d, secs_, stars, rms):
    def job():
        r, n = rng_for(name), secs(secs_)
        x = np.zeros(n)
        L = secs(.0055)
        x[secs(.004):secs(.004) + L] = 1 - 2 * np.arange(L) / L     # shell burst: one clean pressure wave
        m = secs(.35)
        x[secs(.008):secs(.008) + m] += .20 * noise(r, m, curve((40, -2), (120, 0), (500, -8), (2500, -22))) * np.exp(-np.arange(m) / SR / .05)
        q = r.gamma(3, .22, stars) + .25                      # crackling stars
        q = q[q < secs_ - .3]
        G = strikes(r, q.size, .006, r.uniform(1200, 4200, q.size), .0006, .00004) * r.lognormal(-1.7, .6, (q.size, 1))
        x += scatter(n, q * SR, G)
        x = filt(x, mul(air(d), hp(25, 1)))
        s = echoes(r, x, .22 if d < 500 else .35, secs_ * .7, .10, .5, 700)
        return level(fade_ends(s.mean(0)[None], .001, .5), rms), still(d, sync=.004)
    return job


def screech():
    """Sliding tyre: tread blocks stick and slip in near-unison, so the pitch smears, wanders and breaks."""
    r, n = rng_for("tyre_screech"), secs(2.4)
    t = np.arange(n) / SR
    x = np.zeros(n)
    for f0, a in ((742, 1), (803, .8), (968, .45)):
        f = f0 * np.interp(t, [0, .15, 1.2, 1.9, 2.4], [1.12, 1.05, 1.0, .90, .74]) * (1 + .022 * drift(r, n, 14, .2) + .012 * noise(r, n, lp(120, 1)))
        ph = 2 * np.pi * np.cumsum(f) / SR
        hold = np.clip(.65 + .6 * drift(r, n, 18, .15), 0, 1)
        x += a * hold * sum(np.sin(k * ph + r.uniform(0, 6)) / k ** 1.15 for k in range(1, 9))
    rub = noise(r, n, curve((250, -12), (700, 0), (1600, -3), (4000, -12), (10000, -28)))
    x = (x + .75 * rub) * env(t, (0, 0), (.06, .8), (.5, 1), (1.6, .75), (2.25, 0), (3, 0)) * (1 + .12 * noise(r, n, bp(17, 2)))
    return level(fade_ends(echoes(r, filt(x, air(30)), .18, .9, .03, .15, 2500).mean(0)[None], .004, .2), -26), still(30)


def crash_metal():
    """Two cars touch: bumper crush, panel modes, a second contact, loose parts settling."""
    r, n = rng_for("crash_metal"), secs(2.0)
    x = np.zeros(n)
    for q, a in ((.004, 1), (.017, .7), (.041, .55), (.074, .35), (.36, .28), (.43, .16)):
        k = 34
        f = np.exp(r.uniform(np.log(95), np.log(3800), k))
        g = (strikes(r, k, .5, f, .030 * (300 / f) ** .45 * r.uniform(.5, 1.6, k), .0006) * (f[:, None] / 300) ** -.35 * r.uniform(.2, 1, (k, 1))).sum(0) / 4
        m = secs(.12)
        g[:m] += 1.1 * noise(r, m, curve((60, -4), (180, 0), (900, -5), (3500, -13), (9000, -28))) * np.exp(-np.arange(m) / SR / .022)
        i = secs(q)
        x[i:i + g.size] += a * g
    for q in .5 + np.sort(r.gamma(2, .22, 14)):               # clips and trim landing
        if q < 1.8:
            g = strikes(r, 3, .05, r.uniform(900, 4200, 3), r.uniform(.004, .012, 3)).sum(0) * r.uniform(.02, .09)
            x[secs(q):secs(q) + g.size] += g
    return peak_level(fade_ends(echoes(r, filt(x, air(40)), .16, 1.0, .03, .2, 2000).mean(0)[None], .001, .3), -8), still(40, sync=.004)


def crash_glass():
    r, n = rng_for("crash_glass"), secs(2.0)
    x = np.zeros(n)
    m = secs(.09)
    x[secs(.004):secs(.004) + m] += 1.6 * noise(r, m, curve((400, -14), (1500, -3), (4000, 0), (9000, -4), (16000, -14))) * np.exp(-np.arange(m) / SR / .012)
    k = 420                                                   # tempered glass: a burst of small cubes, then a patter on the road
    q = np.concatenate([r.exponential(.05, 150), .30 + r.gamma(2.2, .14, k - 150)])
    f = np.exp(r.uniform(np.log(2600), np.log(12500), k))
    G = strikes(r, k, .05, f, r.uniform(.002, .010, k), .00005, partials=((1, 1), (1.47, .5), (2.09, .25))) * r.lognormal(-1.9, .7, (k, 1))
    ok = q < 1.85
    x += scatter(n, (q[ok] + .004) * SR, G[ok])
    return peak_level(fade_ends(filt(x, air(30)), .001, .25)[None], -10), still(30, sync=.004)


# ---------- people and small street sounds ----------
def murmur():
    """Fourteen far voices without words: pitch, syllable rhythm and vowel colour change at random."""
    r, n = rng_for("indistinct_murmur"), secs(10)
    out = np.zeros((2, n))
    vowels = ((320, 2200, 2900), (500, 1750, 2500), (720, 1200, 2500), (480, 900, 2400), (340, 850, 2300))
    for v in range(14):
        f0 = r.choice([108, 122, 135, 190, 208, 226]) * r.uniform(.94, 1.06)
        f = f0 * (1 + .13 * drift(r, n, 1.6, .2) + .02 * drift(r, n, 9, .1))
        ph = np.cumsum(f) / SR
        ph = ph * round(ph[-1]) / ph[-1] + r.random()         # voices must not line up at the seam
        saw = np.sin(2 * np.pi * ph) - (ph % 1 - .5) * 1.6
        src = saw + .25 * noise(r, n, hp(900, 1))
        syl = np.clip(drift(r, n, 4.6, .05) * 1.5 + .15, 0, 1) ** .8 * np.clip(drift(r, n, .45, .1) * 2.2 + .5, 0, 1)
        w = np.stack([np.clip(drift(r, n, 4.0, .05), 0, 1) ** 2 + .03 for _ in vowels])
        w /= w.sum(0)
        x = 0
        for k, (a, b, c) in enumerate(vowels):
            s = 1.0 if f0 < 160 else 1.16
            x = x + w[k] * shape(src, lambda f: bp(a * s, 6)(f) + .5 * bp(b * s, 9)(f) + .25 * bp(c * s, 9)(f))
        x = x / x.std() * syl
        out += pan(shape(x, mul(air(40), lp(1900, 1), hp(130, 1))), r.uniform(-.8, .8)) * r.uniform(.35, 1)
    k = np.exp(-np.arange(secs(.5)) / SR / .11) * r.standard_normal(secs(.5))
    wet = np.stack([np.fft.irfft(np.fft.rfft(c) * np.fft.rfft(k, n), n) for c in out])   # street reflections, wrapped
    out = out + .8 * wet / wet.std() * out.std()
    return level(out.mean(0)[None], -38), dict(kind="ambience", bus="environment", loop=True, distance_m=40, aliases=["crowd_murmur", "street_murmur"])


def footsteps():
    r, n = rng_for("footsteps_wet"), secs(3.0)
    x = np.zeros(n)
    for q in np.arange(5) * .56 + .05 + r.normal(0, .015, 5):
        for lag, a in ((0, 1), (.085, .5)):
            m = secs(.10)
            i, u = secs(q + lag), np.arange(m) / SR
            x[i:i + m] += a * r.uniform(.7, 1) * (noise(r, m, curve((80, -4), (200, 0), (700, -8), (2500, -18))) * np.exp(-u / .010)
                                                 + .4 * noise(r, m, curve((900, -10), (3000, 0), (8000, -8))) * np.exp(-u / .022))
    return level(fade_ends(filt(x, air(15)), .002, .1)[None], -42), still(15)


def crossing_tone():
    r, n = rng_for("soft_crossing_tone"), secs(1.6)
    x = np.zeros(n)
    for q, f in ((.0, 784), (.42, 659.3)):
        g = strikes(r, 1, .9, f, .22, .006, partials=((1, 1), (2, .18), (3.01, .06)))[0]
        x[secs(q):secs(q) + g.size] += g[:n - secs(q)]
    return level(fade_ends(filt(x, air(25)), .002, .3)[None], -42), still(25)


def water_lap():
    r, n = rng_for("water_lap_soft"), secs(7)
    x = rain_of(r, n, 34, .09, 260, 950, .018, .8, 0, attack=.003, glide=.12)[0] * np.clip(.3 + drift(r, n, .9, .1), 0.05, 1)
    return level((x + .12 * noise(r, n, curve((100, -4), (300, 0), (900, -12), (3000, -34))) * lfo(r, n, .8, 4))[None], -42), dict(kind="ambience", bus="environment", loop=True)


def thuds(name, seconds, hits, rms, d, extra=None):
    def job():
        r, n = rng_for(name), secs(seconds)
        x = np.zeros(n)
        for q, a, fs, ds in hits:
            g = (strikes(r, len(fs), .35, np.array(fs, float), np.array(ds, float), .0008) * (np.arange(1, len(fs) + 1)[:, None] ** -.6)).sum(0) * a
            m = secs(.05)
            g[:m] += .5 * a * noise(r, m, curve((150, -3), (500, 0), (2500, -12), (8000, -30))) * np.exp(-np.arange(m) / SR / .008)
            i = secs(q)
            x[i:i + g.size] += g[:n - i]
        if extra:
            x += extra(r, n)
        return level(fade_ends(echoes(r, filt(x, air(d)), .15, .7, .02, .1, 1800).mean(0)[None], .002, .2), rms), still(d)
    return job


van_door = thuds("van_door_soft", .9, ((.01, 1, (78, 134, 260, 610), (.030, .022, .012, .006)), (.05, .3, (900, 1900), (.006, .004))), -36, 25)
rail_clack = thuds("rail_joint_clack", .6, ((.005, 1, (190, 420, 980, 2300), (.022, .014, .007, .003)), (.101, .85, (192, 415, 990, 2280), (.022, .014, .007, .003))), -30, 15)


def _slats(r, n):
    x = np.zeros(n)
    for q in np.linspace(.05, 1.25, 26) + r.normal(0, .006, 26):
        g = strikes(r, 4, .06, r.uniform(500, 3600, 4), r.uniform(.004, .012, 4)).sum(0) * r.uniform(.12, .3)
        x[secs(q):secs(q) + g.size] += g
    return x


shutter = thuds("shutter_soft", 1.9, ((1.32, 1, (120, 310, 720, 1500), (.035, .025, .012, .006)),), -38, 30, _slats)


def cowbells():
    """Four beaten-iron bells at different walks: clanky partials, short ring, no tune."""
    r, n = rng_for("cowbells_far"), secs(5)
    x = np.zeros(n)
    for f, every in ((412, .83), (536, .61), (618, .97), (791, .72)):
        q = r.uniform(.05, .5)
        while q < 4.2:
            g = strikes(r, 1, .7, f * r.uniform(.997, 1.003), .16, .0006, partials=((1, 1), (1.31, .5), (2.17, .8), (2.93, .5), (4.4, .35), (6.1, .18)))[0]
            x[secs(q):secs(q) + g.size] += g[:n - secs(q)] * r.lognormal(-.6, .6)
            q += every * r.uniform(.45, 1.5)
    return level(fade_ends(echoes(r, filt(x, air(250)), .30, 1.8, .15, .5, 1500).mean(0)[None], .004, .5), -42), still(250)


def clock():
    r, n = rng_for("clock_strike"), secs(5.5)
    # Bell partials: hum, prime, minor third, fifth, nominal and above; the low ones ring longest.
    p, a, d = (.5, 1, 1.19, 1.5, 2, 2.67, 4.1, 5.4), (.6, .7, .8, .35, 1, .5, .35, .2), (3.2, 1.9, 1.6, 1.0, 1.0, .5, .25, .15)
    f0 = 262.0
    g = sum(ai * (strikes(r, 1, 5.4, f0 * pi, di, .0015)[0] + .7 * strikes(r, 1, 5.4, f0 * pi * 1.0022, di, .0015)[0]) for pi, ai, di in zip(p, a, d))
    x = np.zeros(n)
    x[:g.size] = g
    return level(fade_ends(echoes(r, filt(x, mul(air(300), lp(3500, 1))), .3, 2.5, .15, .6, 1200).mean(0)[None], .001, 1.5), -34), still(300, use="one strike; repeat every 2.4 s for the hour")


JOBS = {
    "evt_train_pass": train_pass, "train_horn": train_horn, "car_horn_far": car_horn, "ship_horn_far": ship_horn,
    "helicopter_pass": helicopter, "jet_pass": jet, "boat_pass": boat,
    "supercar_oncoming": supercar_oncoming, "supercar_overtake": supercar_overtake,
    "gulls_far": gulls, "whale_breath": whale, "wing_flap_far": wings, "avalanche_rumble": avalanche,
    "firework_near": firework("firework_near", 250, 2.8, 170, -28), "firework_far": firework("firework_far", 1500, 3.2, 60, -34),
    "tyre_screech": screech, "crash_metal": crash_metal, "crash_glass": crash_glass,
    "indistinct_murmur": murmur, "footsteps_wet": footsteps, "soft_crossing_tone": crossing_tone, "water_lap_soft": water_lap,
    "van_door_soft": van_door, "rail_joint_clack": rail_clack, "shutter_soft": shutter, "cowbells_far": cowbells, "clock_strike": clock,
}
