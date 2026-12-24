"""Tyres by surface, wind, rain, wipers, thunder, tunnel responses."""
from snd_core import *

LEN = RECIPE["loop_seconds"]
WHEELBASE = 2.457
# Rolling noise of a wide tyre on dense asphalt: broad hump at 700-1200 Hz, steep fall above.
DRY = curve((40, -26), (80, -17), (160, -14), (315, -10), (630, -3), (900, 0), (1250, -1.5), (2000, -8), (4000, -18), (8000, -30), (16000, -46))


def road_meta(ref, law, speeds, **k):
    return dict(kind="road", bus="environment", ref_speed_mps=ref, gain_law=law, rate_law="0.85 + 0.15 v/ref, 0.8-1.25", speed_range_mps=speeds, loop=True, **k)


def tyres(r, n, gain, v, uneven=1.0):
    """Four tyres a little apart: slow level drift, and a trace of modulation once per wheel turn."""
    out, T = np.zeros((2, n)), n / SR
    t = np.arange(n) / n
    for p in (-.45, .45, -.3, .3):
        turn = round(v / (2 * np.pi * .35) * T * r.uniform(.98, 1.02))
        m = 1 + uneven * (.05 * np.sin(2 * np.pi * turn * t + r.uniform(0, 6)) + .03 * np.sin(4 * np.pi * turn * t + r.uniform(0, 6)))
        out += pan(noise(r, n, gain) * m * lfo(r, n, 2, .8), p)
    return out / out.std()


def road_dry():
    r, n = rng_for("road_dry"), secs(LEN["road"])
    # Tread blocks are pitched unevenly on purpose: a smeared hump near 560 Hz, never a whine.
    tread = tyres(r, n, lambda f: bp(560, 3.5)(f) + .5 * bp(1120, 4)(f), 22, 2)
    return level(tyres(r, n, DRY, 22) + .22 * tread, -28), road_meta(22, "(v/ref)^1.5, silent at 0", [8, 60])


def road_dry_slow():
    r, n = rng_for("road_dry_slow"), secs(8)
    grit = rain_of(r, n, 120, .006, 1500, 6000, .0007, .9, .6, attack=.00005)
    patter = tyres(r, n, curve((40, -14), (90, -8), (200, -4), (450, 0), (900, -4), (2000, -14), (5000, -26), (12000, -42)), 7, 3)
    return level(patter + .16 * grit, -33), road_meta(7, "(v/ref)^1.2, fades out by 13 m/s, silent at 0", [0, 13])


def road_wet():
    r, n = rng_for("road_wet"), secs(LEN["road"])
    # Film squeezed out of the tread: hiss that rises to 3-6 kHz, spray in bursts, water drumming in the arches.
    hiss = tyres(r, n, curve((200, -34), (700, -14), (1500, -5), (3000, 0), (6000, -1), (10000, -7), (16000, -18)), 22, 1.5)
    burst = np.abs(noise(r, n, mul(hp(5, 1), lp(60, 1))))
    spray = rain_of(r, n, 700, .012, 900, 5200, .0016, .8, .8)
    arch = tyres(r, n, curve((60, -12), (150, -3), (350, 0), (700, -4), (1500, -16), (4000, -34)), 22)
    return level(hiss * (.72 + .3 * burst) + .28 * spray + .42 * arch, -28), road_meta(22, "wetness * (v/ref)^1.8, silent at 0", [3, 60])


def road_snow():
    r, n = rng_for("road_snow"), secs(8)
    # Packed snow swallows the high end; what is left is a soft roar and thousands of small fractures.
    roar = tyres(r, n, curve((40, -10), (90, -3), (200, 0), (420, -3), (900, -13), (2000, -24), (6000, -40)), 12, 2)
    crunch = rain_of(r, n, 900, .02, 700, 3800, .0022, 1.1, .5, attack=.0004)
    squeak = noise(r, n, lambda f: bp(1250, 9)(f) + .6 * bp(1900, 12)(f)) * np.clip(drift(r, n, 9, .1), .25, 1) ** 2
    return level(roar + .45 * crunch * lfo(r, n, 6, 3) + .10 * squeak[None], -31), road_meta(12, "snow cover * (v/ref)^1.3, silent at 0", [1, 30], aliases=["snow_crunch"])


def road_cobbles():
    r, n, v = rng_for("road_cobbles"), secs(8), 9.0
    T = n / SR
    out = tyres(r, n, curve((40, -10), (100, -3), (250, 0), (700, -4), (1500, -12), (5000, -28)), v) * .55
    # The same stones pass under the front axle and, a wheelbase later, under the rear axle.
    k = int(v * T / .115)
    at = (np.arange(k) + r.normal(0, .16, k)) / k * T
    hard = r.lognormal(0, .45, k)
    for lag, side in ((0, -.4), (0, .4), (WHEELBASE / v, -.3), (WHEELBASE / v, .3)):
        q = hard * r.lognormal(0, .35, k)
        G = strikes(r, k, .07, r.uniform(68, 125, k), .016, .0012, partials=((1, 1), (2.6, .5), (5.3, .30), (9.7, .13))) * q[:, None]
        out += .8 * scatter(n, (at + lag) * SR, G, np.full(k, side))
    rattle = noise(r, n, curve((300, -20), (1200, -4), (2600, 0), (6000, -16))) * np.clip(drift(r, n, 14, .1), 0, 1) ** 2
    return level(out + .10 * rattle[None], -27), road_meta(9, "(v/ref)^1.4, silent at 0", [1, 16], stone_hz=round(v / .115, 1))


def road_coarse():
    r, n = rng_for("road_coarse"), secs(8)
    # Coarse chip seal: about 5 dB louder than dense asphalt, all of it at 300-800 Hz, with loose grit.
    x = tyres(r, n, curve((40, -14), (100, -8), (250, -3), (500, 0), (800, -1), (1250, -7), (2500, -17), (6000, -30), (14000, -46)), 22, 2)
    return level(x * lfo(r, n, 5, 1.2) + .09 * rain_of(r, n, 60, .005, 2500, 7000, .0005, 1, .8, attack=.00004), -25), road_meta(22, "(v/ref)^1.5, silent at 0", [5, 40], aliases=["tyre_coarse_chip"])


def deck_joint():
    r, n = rng_for("deck_joint_thump"), secs(.55)
    x = np.zeros(n)
    for at, a in ((.004, 1), (.004 + WHEELBASE / 20, .85)):
        for f, d, g in ((62, .030, 1), (118, .020, .8), (240, .011, .5), (560, .006, .28), (1300, .003, .14)):
            s = strikes(r, 1, .16, f * r.uniform(.96, 1.04), d, .0012)[0] * g * a
            x[secs(at):secs(at) + s.size] += s
        m = secs(.03)
        x[secs(at):secs(at) + m] += .35 * a * noise(r, m, curve((300, -6), (900, 0), (4000, -16))) * np.exp(-np.arange(m) / SR / .005)
    return peak_level(fade_ends(x, .001, .1)[None], -13), dict(kind="event", bus="environment", loop=False, sync_s=.004, ref_speed_mps=20,
        use="axle gap is right at 20 m/s; rate = v/20 clamped 0.6-1.5", aliases=["bridge_seam", "seam_thump"])


def wind():
    r, n = rng_for("wind"), secs(LEN["wind"])
    g = gusts(r, n, .8)
    # Gusts get louder and brighter together, as turbulent flow does.
    low = stereo_noise(r, n, curve((25, -6), (50, 0), (120, -4), (300, -13), (900, -26), (3000, -44)), .4)
    mid = stereo_noise(r, n, curve((60, -14), (200, -3), (450, 0), (900, -4), (2000, -13), (5000, -27), (12000, -45)), .55)
    buffet = 1 + .3 * noise(r, n, mul(hp(2, 1), lp(9, 1)))
    return level(low * (.6 + .5 * g) * buffet + mid * (.18 + .85 * g), -31), dict(kind="wind", bus="environment", ref_speed_mps=22,
        gain_law="(v/ref)^2.2 + ambient wind", loop=True)


# ---------- rain ----------
def rain(name, bed_db, drops, bubbles, rms):
    def job():
        r, n = rng_for(name), secs(LEN["rain"])
        bed = stereo_noise(r, n, curve((100, -26), (400, -13), (1200, -6), (3000, -1), (6000, 0), (10000, -5), (18000, -16)), .75) * lfo(r, n, .6, 1.0)
        tick = rain_of(r, n, drops, .008, 2200, 9000, .0007, .9, .95, attack=.00005)
        ring = rain_of(r, n, bubbles, .05, 1100, 6500, .006, .6, .85, attack=.0004, glide=.05)      # bubbles singing in puddles
        far = stereo_noise(r, n, curve((60, -10), (200, 0), (600, -6), (2000, -22)), .5)
        return level(10 ** (bed_db / 20) * bed + .8 * tick + .30 * ring + .22 * far, rms), dict(kind="rain", bus="weather", loop=True, exposure="mute to 0 under a tunnel roof")
    return job


def rain_glass():
    r, n = rng_for("rain_glass"), secs(8)
    # Laminated glass: a dull, very damped knock with a small wet tick on top.
    a = rain_of(r, n, 95, .035, 380, 1500, .0035, .8, .7, attack=.0002, partials=((1, 1), (2.3, .5), (4.1, .25)))
    b = rain_of(r, n, 160, .006, 3000, 8000, .0006, .8, .8, attack=.00005)
    run = stereo_noise(r, n, curve((300, -20), (900, -6), (2200, 0), (5000, -6), (12000, -22)), .4) * lfo(r, n, 1, 3)
    return level(a + .35 * b + .18 * run, -32), dict(kind="rain", bus="weather", loop=True, exposure="mute under a roof", use="close views; add at rain intensity")


def rain_roof():
    r, n = rng_for("rain_roof"), secs(8)
    # Thin, damped roof panel: a soft drum, lower and longer than glass.
    a = rain_of(r, n, 80, .09, 190, 560, .011, .8, .5, attack=.0005, partials=((1, 1), (1.72, .6), (2.9, .35), (5.2, .18)))
    b = rain_of(r, n, 130, .01, 1200, 3600, .0012, .8, .6)
    return level(a + .30 * b, -32), dict(kind="rain", bus="weather", loop=True, exposure="mute under a roof", use="close views; add at rain intensity")


def rain_steel():
    r, n = rng_for("rain_steel_drum"), secs(6)
    a = rain_of(r, n, 55, .30, 230, 1400, .038, .8, .6, attack=.0003, partials=((1, 1), (1.59, .7), (2.92, .5), (4.3, .3)))
    b = rain_of(r, n, 140, .012, 2000, 6000, .0014, .8, .8)
    return level((a + .35 * b + .2 * stereo_noise(r, n, curve((200, -8), (800, 0), (3000, -10)), .5)).mean(0)[None], -32), dict(kind="rain", bus="weather", loop=True, use="under a steel bridge while it rains")


def drip():
    r, n = rng_for("drip_sparse"), secs(6)
    x, k = np.zeros(n), 11
    for q in (np.arange(k) + r.uniform(-.38, .38, k)) / k * n:
        a, f = r.lognormal(-.3, .5), r.uniform(1100, 2900)
        add_wrapped(x, q, a * .5 * strikes(r, 1, .01, 4200, .0008, .00005)[0])
        add_wrapped(x, q + r.uniform(.006, .02) * SR, a * strikes(r, 1, .12, f, .016, .0008, glide=.06)[0])
    return level(x[None], -44), dict(kind="weather", bus="weather", loop=True, use="after rain, under eaves and bridges")


def wiper():
    """One sweep and return, 1.5 s: motor, rubber on wet glass, a soft flop at each turn."""
    r, n = rng_for("wiper_sweep"), secs(1.5)
    t = np.arange(n) / SR
    v = np.abs(np.sin(2 * np.pi * t / 1.5))
    rub = noise(r, n, curve((250, -18), (700, -4), (1300, 0), (2600, -7), (6000, -20))) * v ** 1.5 * (1 + .25 * noise(r, n, bp(38, 2)))
    wet = noise(r, n, curve((1500, -14), (4000, 0), (9000, -6), (16000, -20))) * v ** 2
    ph = 2 * np.pi * np.cumsum(92 + 26 * v) / SR
    motor = (np.sin(ph) + .5 * np.sin(2 * ph + 1) + .35 * np.sin(5 * ph)) * (.4 + .6 * v)
    x = rub + .35 * wet + .30 * motor
    for q in (.012, .75):
        s = strikes(r, 4, .07, np.array([115., 260., 610., 1500.]), np.array([.014, .009, .005, .002])) * np.array([[1], [.7], [.4], [.2]])
        x[secs(q):secs(q) + s.shape[1]] += 1.3 * s.sum(0)
    return level(fade_ends(x, .01, .03)[None], -34), dict(kind="event", bus="weather", loop=False, period_s=1.5, sync_s=0.0, use="retrigger at each stroke; rate 0.8-1.3 for the interval")


def thunder(name, across, seconds, rms):
    """A tortuous channel 5 km tall: every short segment sends its own pressure wave, heard when it arrives."""
    def job():
        r, n = rng_for(name), secs(seconds)
        m = 5200
        step = r.normal(0, 1, (m, 3)) * [1.5, 1.5, .6] + [0, 0, .95]
        bend = np.repeat(r.normal(0, 1.1, (m // 100, 3)) * [1, 1, .15], 100, axis=0)
        p = np.cumsum(step + bend, 0) + [0, across, 0]
        d = np.sqrt((p ** 2).sum(1))
        at = d / C
        t0 = at.min() - .03
        a = across / d * r.lognormal(0, .7, m) * np.repeat(r.lognormal(0, .7, m // 65), 65) * np.where(p[:, 2] > 0, 1, 0)
        out = np.zeros((2, n))
        side = np.clip(p[:, 0] / d * 1.6, -.9, .9)
        cut = np.quantile(d, np.linspace(0, 1, 9))
        for lo, hi in zip(cut[:-1], cut[1:]):                 # nearby parts keep their crack, distant ones only rumble
            s = (d >= lo) & (d <= hi) & (at - t0 < seconds - .1)
            if not s.any():
                continue
            L = (r.uniform(.004, .012) * SR) * (d[s].mean() / 300) ** .25
            u = np.arange(int(L))
            wave_ = 1 - 2 * u / L
            G = np.tile(wave_, (int(s.sum()), 1)) * a[s][:, None]
            out += filt(scatter(n, (at[s] - t0) * SR, G, side[s]), mul(air(d[s].mean()), hp(18, 1)))
        t = np.arange(n) / SR
        out = out / np.abs(out).max()
        tail = echoes(r, out.mean(0), .55, seconds * .55, .15, 1.2, 420, .9) - out.mean(0)
        x = np.tanh((out + tail) * 1.6)
        return level(fade_ends(x * env(t, (0, 1), (seconds * .55, 1), (seconds, 0)), .003, .5), rms), dict(kind="event", bus="weather", loop=False, sync_s=.03,
            distance_m=across, delay_s=round(float(at.min()), 2), use="start delay_s after the flash")
    return job


# ---------- tunnels ----------
# width, height m; reflection per bounce; share scattered; decay s for 60-250, 250-900, 900-2800, 2800-8000 Hz; tint
LININGS = {
    "concrete": (9.5, 5.6, .82, .45, (2.3, 2.0, 1.4, .75), None),
    "tiled":    (9.5, 5.6, .90, .28, (2.1, 2.3, 1.9, 1.05), curve((60, -3), (500, 0), (2500, 2), (8000, 1))),
    "rock":     (10.0, 6.4, .62, .95, (2.4, 1.6, .95, .45), curve((60, 2), (400, 0), (2000, -4), (8000, -9))),
    "brick":    (8.5, 5.2, .74, .65, (1.9, 1.6, 1.1, .55), curve((60, 0), (600, 0), (3000, -3), (8000, -7))),
    "steel":    (9.0, 5.0, .86, .35, (1.3, 1.7, 1.5, .9), lambda f: .8 + .9 * bp(187, 9)(f) + .8 * bp(263, 10)(f) + .6 * bp(410, 11)(f)),
    "gallery":  (8.5, 5.0, .55, .55, (.9, .75, .55, .35), lambda f: .8 + .8 * bp(122, 4)(f) + .5 * bp(205, 5)(f)),
    "timber":   (5.5, 4.5, .50, .85, (.45, .40, .32, .22), lambda f: .8 + .8 * bp(145, 4)(f) + .5 * bp(330, 4)(f)),
}


def tunnel_ir(kind):
    """Stereo response: image sources for the first bounces (6.5 m ahead of the camera), diffuse decay after them."""
    def job():
        W, H, wall, rough, rts, tint = LININGS[kind]
        name = "ir_tunnel" if kind == "concrete" else "ir_" + kind
        r, L = rng_for(name), secs(2.0 if max(rts) > 1 else 1.2)
        out = np.zeros((2, L))
        src, ears = (-W * .19, .6), ((-W * .19 - .1, 1.3), (-W * .19 + .1, 1.3))
        for e, (ex, ez) in enumerate(ears):
            for i in range(-7, 8):
                for j in range(-7, 8):
                    x = i * W + (src[0] if i % 2 == 0 else -src[0])
                    z = j * H + (src[1] if j % 2 == 0 else H - src[1])
                    o = abs(i) + abs(j)
                    if o == 0 or (kind == "gallery" and i > 0):   # the open side returns nothing
                        continue
                    d = np.sqrt((x - ex) ** 2 + (z - ez) ** 2 + 42.25) + r.normal(0, .12 * rough * o)
                    s = max((d - 6.6) / C * SR + 24, 17)
                    q = int(s)
                    if q + 17 < L:
                        out[e, q - 16:q + 17] += (wall * (1 - .35 * rough)) ** o * 6.5 / d * np.sinc(np.arange(-16, 17) - (s - q)) * np.hanning(33)
        t = np.arange(L) / SR
        onset = np.clip((t - .008) / (.05 - .025 * rough), 0, 1) ** 1.5
        for (lo, hi), rt in zip(((60, 250), (250, 900), (900, 2800), (2800, 8000)), rts):
            band = mul(hp(lo, 2), lp(hi, 2))
            cm = noise(r, L, band)
            for e in (0, 1):
                out[e] += .032 * (.8 + .5 * rough) * (.55 * cm + .83 * noise(r, L, band)) * onset * 10 ** (-3 * t / rt)
        out = np.stack([filt(ch, mul(lambda f: 1 / (1 + 1j * f / 9000), lambda f: 1j * f / 50 / (1 + 1j * f / 50), tint or (lambda f: 1.0)), .3) for ch in out])
        m = secs(.2)
        out[:, -m:] *= np.cos(np.linspace(0, np.pi / 2, m)) ** 2
        out = out / np.sqrt((out ** 2).sum(1).mean())
        k = min(1, 10 ** (CEIL / 20) * .995 / upsampled_peak(out))
        return out * k, dict(kind="impulse_response", bus="tunnel_send", loop=False, lining=kind, energy_gain_db=round(db(k), 3),
                             rt60_s=dict(zip(("low", "mid", "high", "air"), rts)), bore_m=[W, H])
    return job


def amb_tunnel():
    r, n = rng_for("amb_tunnel"), secs(LEN["tunnel"])
    t = np.arange(n) / n
    x = stereo_noise(r, n, lambda f: curve((30, -8), (60, 0), (140, -4), (400, -12), (1200, -24), (5000, -44))(f) * (1 + .8 * bp(142, 7)(f) + .6 * bp(214, 8)(f)), .5)
    # Two jet fans at slightly different speeds beat slowly; blades add a breathy band.
    fan = sum(a * np.sin(2 * np.pi * round(f * n / SR) * t + p) for f, a, p in ((48.6, 1, 0), (49.3, .8, 2), (97.2, .5, 1), (98.6, .4, 4), (146, .25, 2), (293, .1, 3)))
    air_ = stereo_noise(r, n, curve((150, -20), (500, -3), (900, 0), (2000, -9), (6000, -26)), .7)
    return level(x * lfo(r, n, .5, 1) + .15 * fan * lfo(r, n, .5, 2) + .10 * air_, -33), dict(kind="ambience", bus="environment", loop=True, places=["tunnel"])
