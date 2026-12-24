#!/usr/bin/env python3
"""Project 992 original sound synthesis (numpy only, deterministic).

All loops are circular by construction: noise is shaped in the FFT domain over the whole
loop, periodic parts complete an integer number of cycles, and grains wrap around the end.
The seam is therefore an ordinary sample step; no crossfade is baked in.

  python3 Audio/synth.py [--only ID ...] [--out DIR]     (default out: cache/audio)
"""
import argparse, hashlib, json, sys, time, wave
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
RECIPE = json.loads((HERE / "recipe.json").read_text())
SR = RECIPE["sample_rate_hz"]
CEIL = RECIPE["true_peak_ceiling_dbtp"]


def rng_for(name):
    h = hashlib.sha256(f"{RECIPE['seed']}:{name}".encode()).digest()
    return np.random.default_rng(int.from_bytes(h[:8], "little"))


# ---------- circular building blocks ----------
def shape(x, gain):
    """Circular filter: gain(f) may be real or complex."""
    n = x.shape[-1]
    f = np.fft.rfftfreq(n, 1 / SR)
    H = np.asarray(gain(f), dtype=complex)
    H[0] = 0
    return np.fft.irfft(np.fft.rfft(x) * H, n)


def lp(fc, n=2):
    return lambda f: 1 / np.sqrt(1 + (f / fc) ** (2 * n))


def hp(fc, n=2):
    return lambda f: (f / fc) ** n / np.sqrt(1 + (f / fc) ** (2 * n))


def bp(fc, q):
    """Causal second-order resonance with unit peak."""
    return lambda f: (1j * f * fc / q) / (fc * fc - f * f + 1j * f * fc / q)


def mul(*g):
    def h(f):
        r = 1
        for k in g:
            r = r * k(f)
        return r
    return h


def tilt(db_oct, ref=1000):
    return lambda f: (np.maximum(f, 15) / ref) ** (db_oct / 6.0206)


def noise(r, n, gain):
    x = shape(r.standard_normal(n), gain)
    return x / x.std()


def stereo_noise(r, n, gain, width):
    """width 0 = mono, 1 = uncorrelated. Low end stays near mono."""
    m, s = noise(r, n, gain), noise(r, n, gain)
    s = shape(s, hp(180, 1))
    return np.stack([m + width * s, m - width * s]) / np.sqrt(1 + width ** 2)


def lfo(r, n, max_hz, depth_db):
    """Slow circular random gain drift: random low harmonics of the loop."""
    dur, t = n / SR, np.arange(n) / n
    k = np.arange(1, max(2, int(max_hz * dur)) + 1)
    x = sum(r.normal() / np.sqrt(j) * np.cos(2 * np.pi * (j * t + r.random())) for j in k)
    return 10 ** (depth_db * x / np.abs(x).max() / 20)


def add_wrapped(buf, pos, g):
    n = buf.shape[-1]
    idx = (int(pos) + np.arange(g.shape[-1])) % n
    np.add.at(buf, idx, g)


def pan(x, p):
    a = (p + 1) * np.pi / 4
    return np.stack([x * np.cos(a), x * np.sin(a)])


def pan_wrapped(buf, pos, g, p):
    s = pan(g, p)
    add_wrapped(buf[0], pos, s[0])
    add_wrapped(buf[1], pos, s[1])


def upsampled_peak(x, k=4):
    """Inter-sample peak from circular band-limited interpolation, processed per channel."""
    pk = 0.0
    for c in np.atleast_2d(x):
        n = c.size
        X = np.fft.rfft(c)
        Y = np.zeros(n * k // 2 + 1, complex)
        Y[: X.size] = X
        pk = max(pk, float(np.abs(np.fft.irfft(Y, n * k)).max() * k))
    return pk


def db(v):
    return 20 * np.log10(max(float(v), 1e-12))


def level(x, rms_db, ceil=CEIL):
    """Set RMS, then tame peaks. Soft knee first, plain gain for whatever is left."""
    x = x * 10 ** (rms_db / 20) / max(np.sqrt(np.mean(x ** 2)), 1e-9)
    lim = 10 ** (ceil / 20)
    if np.abs(x).max() > lim * 0.7:
        x = lim * np.tanh(x / lim)
    pk = upsampled_peak(x)
    return x * min(1.0, lim * 0.995 / pk)


# ---------- engine ----------
def engine(layer):
    r = rng_for(layer["id"])
    rpm, cyc, load = layer["rpm"], layer["cycles"], layer["load"]
    lift = layer["throttle"] == "off"
    n = int(round(cyc * 120 / rpm * SR))      # one four-stroke cycle = two crank revolutions
    fires = cyc * 6
    step = n / fires                          # samples between firings: SR / (3 * rev/s)
    rev = rpm / 60

    # Fixed per-cylinder character plus cycle-to-cycle combustion variation.
    cyl_amp = 1 + r.normal(0, 0.05, 6)
    cyl_t = r.normal(0, 0.012, 6)
    ja, jt = layer["jitter_amp"], layer["jitter_time"]
    walk = np.repeat(r.normal(0, 1, cyc), 6) * 0.5 + r.normal(0, 1, fires) * 0.85
    amp = np.clip(np.tile(cyl_amp, cyc) + ja * walk, 0.25, 1.8)
    pos = (np.arange(fires) + np.tile(cyl_t, cyc) + jt * r.normal(0, 1, fires)) * step
    if lift:                                  # unloaded cylinders fire weakly now and then
        amp *= np.where(r.random(fires) < 0.12, 0.45, 1)

    def train(positions, amps, rise, fall):
        """Blow-down pulse: fast rise, exponential fall, sub-sample placement, wrapped."""
        L = int((rise * 4 + fall * 8) * SR) + 8
        base = np.floor(positions).astype(int)
        t = (np.arange(L)[None, :] - (positions - base)[:, None]) / SR
        g = np.where(t > 0, (1 - np.exp(-np.maximum(t, 0) / rise)) * np.exp(-np.maximum(t, 0) / fall), 0)
        out = np.zeros(n)
        np.add.at(out, (base[:, None] + np.arange(L)) % n, g * amps[:, None])
        return out

    period = 1 / (3 * rev)
    rise = (0.00035 - 0.00023 * load) * (1.6 if lift else 1)
    fall = min(0.0036, period * 0.24) * (1.0 - 0.25 * load)
    bank = [slice(0, None, 2), slice(1, None, 2)]
    flow = noise(r, n, mul(hp(300, 1), lp(6500, 1)))
    sides = []
    for b in range(2):
        p = train(pos[bank[b]], amp[bank[b]], rise, fall)
        # turbulent gas noise rides on each blow-down
        p = p + (0.06 + 0.10 * load) * flow * p
        # header + collector: primaries reflect with inverted sign, muffler chambers give formants
        d1, d2 = 0.0031 + 0.00012 * b, 0.0088 + 0.0004 * b
        def pipe(f, d1=d1, d2=d2, b=b):
            loss = np.exp(-f / 2600)
            comb = 1 / (1 + 0.42 * loss * np.exp(-2j * np.pi * f * d1)) / (1 - 0.28 * loss * np.exp(-2j * np.pi * f * d2))
            form = 0.55 + 1.1 * bp(118 + 5 * b, 1.3)(f) + 0.9 * bp(265 + 9 * b, 2.2)(f) \
                + (0.35 + 0.55 * load) * bp(610 + 18 * b, 2.6)(f) + (0.15 + 0.6 * load) * bp(1320 + 30 * b, 2.8)(f) \
                + 0.45 * load * bp(2650, 2.4)(f)
            # Outlet radiation lifts overtones about 5 dB/octave, so the note is never a bare fundamental.
            rad = (np.maximum(f, 20) / 300) ** 0.85 / (1 + (f / 2600) ** 2) ** 0.6
            # The right bank crosses over through a longer, lossier path: this leaves the 1.5x-crank half orders audible.
            far = 0.80 * np.exp(-2j * np.pi * f * 0.00074) * np.exp(-f / 9000) if b else 1.0
            return comb * form * rad * far * hp(32, 2)(f) * lp(2400 + 6200 * load, 1)(f)
        sides.append(shape(p, pipe))
    m = max(np.std(s) for s in sides)
    drive = 0.35 + 0.75 * load
    sides = [np.tanh(drive * s / m / 1.6 + 0.22) for s in sides]
    # Central twin outlets: banks mix in the crossover, a little separation survives.
    ex = np.stack([0.74 * sides[0] + 0.52 * sides[1], 0.52 * sides[0] + 0.74 * sides[1]])
    ex -= ex.mean(axis=1, keepdims=True)
    ex /= ex.std()

    # Intake: valve-opening suction pulses, individual throttles, plenum + trumpet resonances.
    ip = train((np.arange(fires) + 0.5 + jt * r.normal(0, 1, fires)) * step, 0.9 + 0.1 * amp, rise * 3, fall * 1.2)
    ip = -ip * (1 + 0.35 * noise(r, n, bp(1700, 0.8)))
    def intake(f):
        return (0.9 * bp(205, 2.4)(f) + 1.1 * bp(430, 3.2)(f) + 0.9 * bp(870, 3.0)(f) + 0.5 * bp(1850, 2.6)(f)) * lp(5200, 1)(f)
    it = shape(ip, intake)
    it /= it.std()

    # Mechanical: valve gear ticks (6 per cycle side), chain/gear whine locked to crank, bearing hiss.
    ticks = train((np.arange(fires * 2) + 0.23 + r.normal(0, 0.02, fires * 2)) * step / 2,
                  1 + r.normal(0, 0.3, fires * 2), 0.00003, 0.00022)
    ticks = shape(ticks, lambda f: bp(3400, 3)(f) + 0.7 * bp(5700, 4)(f))
    ticks /= ticks.std()
    t = np.arange(n) / n
    revs = cyc * 2                             # integer orders stay periodic in the loop
    wob = 0.15 * np.sin(2 * np.pi * (cyc // 7) * t)
    whine = sum(a * np.sin(2 * np.pi * o * revs * t + wob * o / 13 + r.random() * 6.283)
                for o, a in ((13, 1.0), (26, 0.4), (19, 0.35)) if o * rev < 9000)
    hiss = noise(r, n, mul(hp(1500, 1), lp(7000, 1))) * (0.75 + 0.25 * (ex[0] + ex[1]) / 2)

    gi = 0.10 + 0.62 * load ** 1.3
    gm = 0.10 if rpm < 1500 else 0.055
    mono = gi * it + gm * ticks + 0.022 * whine + 0.035 * hiss
    out = ex + mono[None]
    out *= lfo(r, n, 1.2, 0.5 if rpm > 1500 else 1.0)
    fire_hz = SR / step
    return level(out, layer["rms_db"]), {
        "kind": "engine", "bus": "engine", "rpm": rpm, "load": load, "throttle": layer["throttle"],
        "firing_hz": fire_hz, "crank_rev_s": rev, "blend_rpm": layer["blend_rpm"], "loop": True}


# ---------- road / wind ----------
def road_dry():
    r, n = rng_for("road_dry"), RECIPE["loop_seconds"]["road"] * SR
    body = stereo_noise(r, n, lambda f: tilt(-5, 200)(f) * hp(35)(f) * lp(1800, 1)(f) + 0.5 * bp(225, 3)(f), 0.25)
    tread = stereo_noise(r, n, lambda f: bp(820, 1.6)(f) + 0.35 * bp(1650, 2)(f), 0.35)
    return level(body * lfo(r, n, 1.5, 1.2) + 0.30 * tread * lfo(r, n, 2, 2), -28), dict(
        kind="road", bus="environment", ref_speed_mps=22, gain_law="(v/ref)^1.5, silent at 0", loop=True)


def road_wet():
    r, n = rng_for("road_wet"), RECIPE["loop_seconds"]["road"] * SR
    hiss = stereo_noise(r, n, mul(hp(900, 1), lp(7500, 1), tilt(-1.5)), 0.45)
    grain = np.abs(noise(r, n, mul(hp(8, 1), lp(90, 1))))
    body = stereo_noise(r, n, mul(tilt(-5, 200), hp(45), lp(700, 1)), 0.2)
    return level(hiss * (0.7 + 0.35 * grain) * lfo(r, n, 1.2, 1.5) + 0.55 * body, -28), dict(
        kind="road", bus="environment", ref_speed_mps=22, gain_law="wetness * (v/ref)^1.8, silent at 0", loop=True)


def wind():
    r, n = rng_for("wind"), RECIPE["loop_seconds"]["road"] * SR
    a = stereo_noise(r, n, mul(tilt(-6, 200), hp(45), lp(900, 1)), 0.4)
    b = stereo_noise(r, n, bp(520, 1.2), 0.5) * lfo(r, n, 0.5, 5)
    return level(a * lfo(r, n, 0.4, 2.5) + 0.25 * b, -31), dict(
        kind="wind", bus="environment", ref_speed_mps=22, gain_law="(v/ref)^2.2 + ambient wind", loop=True)


# ---------- rain ----------
def drops(r, n, count, f_lo, f_hi, decay, amp_sigma, width):
    out = np.zeros((2, n))
    L = int(decay * 7 * SR)
    t = np.arange(L) / SR
    att = 1 - np.exp(-t / 0.00025)
    for _ in range(count):
        f = np.exp(r.uniform(np.log(f_lo), np.log(f_hi)))
        d = decay * r.uniform(0.5, 1.3)
        glide = 1 + r.uniform(0, 0.25) * t / d
        g = np.sin(2 * np.pi * f * t * glide + r.random() * 6.283) * np.exp(-t / d) * att
        pan_wrapped(out, r.integers(n), g * r.lognormal(0, amp_sigma), r.uniform(-width, width))
    return out / out.std()


def rain(name, bed_hz, density, plinks, rms):
    r, n = rng_for(name), RECIPE["loop_seconds"]["rain"] * SR
    bed = stereo_noise(r, n, mul(hp(bed_hz, 1), lp(9500, 1), tilt(-2.5)), 0.6) * lfo(r, n, 0.4, 1.2)
    patter = drops(r, n, int(density * n / SR), 1800, 7500, 0.0016, 0.7, 0.9)
    plink = drops(r, n, int(plinks * n / SR), 700, 2600, 0.012, 0.5, 0.8)
    low = stereo_noise(r, n, mul(tilt(-4, 200), hp(70), lp(500, 1)), 0.3)
    return level(bed + 0.8 * patter + 0.16 * plink + 0.35 * low, rms), dict(
        kind="rain", bus="weather", loop=True, exposure="mute to 0 under a tunnel roof")


# ---------- ambience ----------
def distant_pass(r, n, seconds, fc):
    """Tyre/engine wash of one far vehicle: smooth bell envelope and slow pan, no horn."""
    L = int(seconds * SR)
    e = np.sin(np.pi * np.arange(L) / L) ** 4
    x = noise(r, L, mul(tilt(-5, 200), hp(60), lp(fc, 1))) * e
    a = (np.linspace(-0.8, 0.8, L) * r.choice([-1, 1]) + 1) * np.pi / 4
    return np.stack([x * np.cos(a), x * np.sin(a)])


def amb_city():
    r, n = rng_for("amb_city"), RECIPE["loop_seconds"]["ambience"] * SR
    out = stereo_noise(r, n, mul(tilt(-6, 200), hp(40), lp(1400, 1)), 0.55) * lfo(r, n, 0.3, 1.5)
    for _ in range(7):
        p = distant_pass(r, n, r.uniform(4, 8), r.uniform(700, 1800))
        q = r.integers(n)
        for c in (0, 1):
            add_wrapped(out[c], q, 0.7 * p[c] * r.uniform(0.5, 1))
    t = np.arange(n) / n                                  # HVAC hum: integer cycles in the loop
    hum = sum(a * np.sin(2 * np.pi * round(f * n / SR) * t) for f, a in ((58, 1), (117, .5), (175, .25)))
    return level(out + 0.12 * hum, -34), dict(kind="ambience", bus="environment", loop=True, places=["tokyo", "nocturne", "new-york", "miami", "dubai"])


def amb_nature():
    r, n = rng_for("amb_nature"), RECIPE["loop_seconds"]["ambience"] * SR
    a = stereo_noise(r, n, mul(tilt(-5, 200), hp(60), lp(1100, 1)), 0.7) * lfo(r, n, 0.35, 5)
    leaves = stereo_noise(r, n, mul(hp(1800, 1), lp(6000, 1), tilt(-3)), 0.8) * lfo(r, n, 0.6, 7)
    return level(a + 0.22 * leaves, -36), dict(kind="ambience", bus="environment", loop=True, places=["norway", "iceland", "swiss-alps", "elysium"])


def amb_coast():
    r, n = rng_for("amb_coast"), RECIPE["loop_seconds"]["ambience"] * SR
    out = 0.5 * stereo_noise(r, n, mul(tilt(-5, 200), hp(50), lp(900, 1)), 0.6)
    t = np.arange(n) / SR
    dur = n / SR
    for k, start in enumerate((0.6, 6.9, 12.1, 18.7)):    # uneven swell spacing
        ph = (t - start) % dur
        e = (ph / 2.2) ** 2 * np.exp(2 * (1 - ph / 2.2))
        e = np.where(ph < dur - 1.0, e, e * (dur - ph))
        out += r.uniform(0.6, 1.0) * e * stereo_noise(r, n, mul(hp(220, 1), lp(3800, 1), tilt(-3)), 0.7)
    return level(out, -35), dict(kind="ambience", bus="environment", loop=True, places=["amalfi", "norway", "iceland", "miami"])


def amb_tunnel():
    r, n = rng_for("amb_tunnel"), RECIPE["loop_seconds"]["ambience"] * SR
    t = np.arange(n) / n
    x = stereo_noise(r, n, lambda f: tilt(-6, 200)(f) * hp(38)(f) * lp(700, 1)(f) + 0.35 * bp(142, 7)(f) + 0.25 * bp(214, 8)(f), 0.4)
    fan = sum(a * np.sin(2 * np.pi * round(f * n / SR) * t + p) for f, a, p in ((49, 1, 0), (98, .6, 1), (147, .35, 2), (294, .12, 3)))
    return level(x * lfo(r, n, 0.3, 1) + 0.18 * fan * lfo(r, n, 0.5, 2), -33), dict(kind="ambience", bus="environment", loop=True, places=["tunnel"])


# ---------- one-shots ----------
def fade_ends(x, a=0.004, b=0.05):
    n = x.shape[-1]
    na, nb = int(a * SR), int(b * SR)
    e = np.ones(n)
    e[:na] = np.sin(np.linspace(0, np.pi / 2, na)) ** 2
    e[-nb:] = np.cos(np.linspace(0, np.pi / 2, nb)) ** 2
    return x * e


def train_pass():
    r, L = rng_for("evt_train_pass"), int(11 * SR)
    t = np.arange(L) / SR
    env = np.exp(-((t - 5.5) / 2.1) ** 4)
    x = noise(r, L, lambda f: tilt(-4, 250)(f) * hp(45)(f) * lp(2600, 1)(f) + 0.3 * bp(410, 4)(f))
    clack = np.zeros(L)
    g_t = np.arange(int(.09 * SR)) / SR
    k = 0.8
    while k < 10.0:                                        # bogie pairs over rail joints
        for off in (0, 0.105):
            g = noise(r, g_t.size, bp(260, 1.2)) * np.exp(-g_t / 0.018) * (1 - np.exp(-g_t / .001))
            add_wrapped(clack, (k + off) * SR, g)
        k += 0.93
    x = (x + 1.3 * clack) * env
    a = (np.tanh((t - 5.5) / 2.2) * 0.75 + 1) * np.pi / 4
    return level(fade_ends(np.stack([x * np.cos(a), x * np.sin(a)]), .3, .5), -32), dict(kind="event", bus="environment", loop=False)


def startup():
    """Starter whir, first catches, flare to 1500 rpm and settle to idle (2.8 s brief timing)."""
    r, L = rng_for("engine_startup"), int(4.0 * SR)
    t = np.arange(L) / SR
    rpm = np.interp(t, [0, .15, .62, .95, 1.25, 2.0, 2.8, 4.0], [0, 210, 240, 1100, 1550, 1180, 960, 960])
    phase = np.cumsum(rpm / 60) / SR * 3                   # firing count
    fires = np.arange(1, int(phase[-1]))
    pos = np.interp(fires, phase, np.arange(L))
    on = np.interp(pos / SR, [0, .55, .62, .8, 1.3, 4], [.05, .08, .7, 1.2, 1.0, .6])
    x = np.zeros(L + SR)
    for i, (p, a) in enumerate(zip(pos, on)):
        g_t = (np.arange(int(.03 * SR)) - p % 1) / SR
        g = np.where(g_t > 0, (1 - np.exp(-g_t / .0003)) * np.exp(-g_t / .0036), 0)
        x[int(p): int(p) + g.size] += g * a * (1 + r.normal(0, .16))
    x = x[:L]
    x = shape(x, lambda f: (0.5 + 1.1 * bp(118, 1.6)(f) + .9 * bp(265, 2.2)(f) + .4 * bp(610, 2.6)(f)) * hp(32)(f) * lp(3000, 1)(f))
    x /= x.std()
    sp = np.cumsum(np.interp(t, [0, .15, .62, .8], [0, 640, 700, 900])) / SR
    st = (np.sin(2 * np.pi * sp) + .5 * np.sin(4 * np.pi * sp) + .5 * noise(r, L, bp(1500, 1))) * np.interp(t, [0, .05, .6, .75], [0, 1, 1, 0])
    m = fade_ends(x + .35 * st, .01, .12)
    return level(np.stack([m, m]), -25), dict(kind="event", bus="engine", loop=False, joins="engine_idle by equal-power crossfade over the last 0.12 s")


def heat_ticks():
    r, L = rng_for("evt_heat_ticks"), int(6 * SR)
    out = np.zeros((2, L))
    t = np.arange(int(.05 * SR)) / SR
    p = .3
    while p < 5.7:
        f = r.uniform(2300, 4600)
        g = (np.sin(2 * np.pi * f * t) + .5 * np.sin(2 * np.pi * f * 1.51 * t)) * np.exp(-t / .006) * (1 - np.exp(-t / .0002))
        s = pan(g * r.uniform(.3, 1), r.uniform(-.2, .2))
        i = int(p * SR)
        out[:, i:i + t.size] += s
        p += r.exponential(.55) + .12
    return level(fade_ends(out), -48), dict(kind="event", bus="engine", loop=False, use="quiet, only after sustained load, never while moving fast")


def tunnel_ir():
    """Stereo IR for a two-lane concrete bore (9.5 x 5.6 m): image-source early part, diffuse tail."""
    r, L = rng_for("ir_tunnel"), int(2.6 * SR)
    out = np.zeros((2, L))
    W, H, c, src, ears = 9.5, 5.6, 343.0, (-1.8, .6), ((-1.9, 1.3), (-1.6, 1.3))
    for e, (ex, ez) in enumerate(ears):
        for i in range(-7, 8):
            for j in range(-7, 8):
                x = i * W + (src[0] if i % 2 == 0 else -src[0])
                z = j * H + (src[1] if j % 2 == 0 else H - src[1])
                order = abs(i) + abs(j)
                if order == 0:
                    continue                               # dry path is mixed at runtime
                d = np.sqrt((x - ex) ** 2 + (z - ez) ** 2 + 6.5 ** 2)
                s = (d - 6.6) / c * SR + 24
                k = np.arange(-16, 17)
                q = int(s)
                if 0 <= q - 16 and q + 17 < L:
                    out[e, q - 16:q + 17] += .82 ** order * 6.5 / d * np.sinc(k - (s - q)) * np.hanning(33)
    t = np.arange(L) / SR
    onset = np.clip((t - .015) / .05, 0, 1) ** 1.5
    for lo, hi, rt in ((60, 250, 2.3), (250, 900, 2.0), (900, 2800, 1.4), (2800, 8000, .75)):
        band = mul(hp(lo, 2), lp(hi, 2))
        # Shared low band plus independent part keeps mono compatibility without a hollow centre.
        cm = noise(r, L, band)
        for e in (0, 1):
            tail = .55 * cm + .83 * noise(r, L, band)
            out[e] += .032 * tail * onset * 10 ** (-3 * t / rt)
    out = np.stack([shape(ch, mul(hp(55), lp(7500, 1))) for ch in out])
    out[:, -int(.25 * SR):] *= np.cos(np.linspace(0, np.pi / 2, int(.25 * SR))) ** 2
    e = np.sqrt((out ** 2).sum(axis=1).mean())
    out = out / e                                          # unit energy per channel
    g = 10 ** (CEIL / 20) * .995 / upsampled_peak(out)
    k = min(1, g)
    return out * k, dict(kind="impulse_response", bus="tunnel_send", loop=False, energy_gain_db=round(db(k), 3), rt60_s={"low": 2.3, "mid": 2.0, "high": 1.4, "air": .75}, early_reflections="image source, 9.5 x 5.6 m bore")


JOBS = {l["id"]: (lambda l=l: engine(l)) for l in RECIPE["engine"]["layers"]}
JOBS |= {
    "engine_startup": startup, "evt_heat_ticks": heat_ticks, "evt_train_pass": train_pass,
    "road_dry": road_dry, "road_wet": road_wet, "wind": wind,
    "rain_light": lambda: rain("rain_light", 700, 160, 5, -34),
    "rain_heavy": lambda: rain("rain_heavy", 420, 650, 9, -29),
    "amb_city": amb_city, "amb_nature": amb_nature, "amb_coast": amb_coast, "amb_tunnel": amb_tunnel,
    "ir_tunnel": tunnel_ir,
}


def write_wav(path, x, seed):
    """24-bit PCM with TPDF dither."""
    r = np.random.default_rng(seed)
    d = (r.random(x.T.shape) - r.random(x.T.shape)) / 2 ** 23
    v = np.clip(np.rint((x.T + d) * (2 ** 23 - 1)), -(2 ** 23), 2 ** 23 - 1).astype("<i4")
    b = v.reshape(-1, 1).view(np.uint8).reshape(-1, 4)[:, :3]
    tmp = path.with_suffix(".part")
    with wave.open(str(tmp), "wb") as w:
        w.setnchannels(x.shape[0]); w.setsampwidth(3); w.setframerate(SR)
        w.writeframes(b.tobytes())
    tmp.replace(path)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--only", nargs="*", choices=list(JOBS))
    ap.add_argument("--out", type=Path, default=HERE.parent / "cache" / "audio")
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    mpath = HERE / "manifest.json"
    man = {"schema": "p992.audio.manifest/1", "generator": RECIPE["generator"],
           "recipe_sha256": hashlib.sha256((HERE / "recipe.json").read_bytes()).hexdigest(),
           "sample_rate_hz": SR, "origin": "Original synthesis for Project 992. No recordings or third-party samples.",
           "layers": {}}
    if a.only and mpath.exists():
        man["layers"] = json.loads(mpath.read_text())["layers"]
    for name in (a.only or JOBS):
        t0 = time.time()
        x, meta = JOBS[name]()
        if not np.isfinite(x).all():
            sys.exit(f"{name}: non-finite samples")
        pk = db(upsampled_peak(x))
        if pk > -2:
            sys.exit(f"{name}: true peak {pk:.2f} dBTP exceeds -2")
        path = a.out / f"{name}.wav"
        write_wav(path, x, int(rng_for(name + "/dither").integers(2 ** 31)))
        n = x.shape[1]
        entry = {"file": path.name, "status": "baked", **meta, "channels": int(x.shape[0]), "frames": n,
                 "duration_s": round(n / SR, 6), "true_peak_dbtp": round(pk, 2),
                 "rms_dbfs": round(db(np.sqrt(np.mean(x ** 2))), 2),
                 "bytes": path.stat().st_size, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
        if meta["loop"]:
            step = np.abs(np.diff(x, axis=1)).max()
            entry["loop_start_frame"], entry["loop_end_frame"] = 0, n       # end is exclusive
            entry["seam_step_ratio"] = round(float(np.abs(x[:, 0] - x[:, -1]).max() / step), 3)
        man["layers"][name] = entry
        print(f"{name:18s} {n/SR:6.2f}s  tp {pk:6.2f}  rms {entry['rms_dbfs']:6.1f}  seam {entry.get('seam_step_ratio','-')}  {time.time()-t0:.1f}s")
    man["layers"] = {k: man["layers"][k] for k in JOBS if k in man["layers"]}
    man["total_bytes"] = sum(v["bytes"] for v in man["layers"].values())
    mpath.write_text(json.dumps(man, indent=1) + "\n")


if __name__ == "__main__":
    main()
