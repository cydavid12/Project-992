"""Shared numpy signal blocks for Audio/synth.py. 48 kHz, deterministic, no other packages. Python 3.9+.

Loops are circular by construction: noise is shaped over the whole loop, periodic parts complete whole cycles,
grains wrap around the end. The seam is an ordinary sample step, so no crossfade is needed.
"""
import hashlib, json
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
RECIPE = json.loads((HERE / "recipe.json").read_text())
SR = RECIPE["sample_rate_hz"]
CEIL = RECIPE["true_peak_ceiling_dbtp"]
C = 340.0                                     # m/s, about 14 C


def rng_for(name):
    h = hashlib.sha256(f"{RECIPE['seed']}:{name}".encode()).digest()
    return np.random.default_rng(int.from_bytes(h[:8], "little"))


def secs(s):
    return int(round(s * SR))


# ---------- filters (functions of frequency) ----------
def shape(x, gain):
    """Circular filter along the last axis: gain(f) may be real or complex."""
    n = x.shape[-1]
    H = np.asarray(gain(np.fft.rfftfreq(n, 1 / SR)), dtype=complex)
    H[0] = 0
    return np.fft.irfft(np.fft.rfft(x) * H, n)


def filt(x, gain, pad=0.4):
    """Same filter for a one-shot: padded, so nothing wraps round to the start."""
    n = x.shape[-1]
    y = np.concatenate([x, np.zeros(x.shape[:-1] + (secs(pad),))], axis=-1)
    return shape(y, gain)[..., :n]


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


def curve(*pts):
    """Magnitude through (Hz, dB) points, straight lines on a log-frequency axis."""
    lf, d = np.log([p[0] for p in pts]), np.array([p[1] for p in pts], float)
    last = (d[-1] - d[-2]) / (lf[-1] - lf[-2])               # keep falling past the last point: no hiss floor

    def h(f):
        q = np.log(np.maximum(f, 1))
        return 10 ** ((np.interp(q, lf, d) + min(last, 0) * np.maximum(q - lf[-1], 0)) / 20)
    return h


_AIR = np.array([(31, .02), (63, .1), (125, .4), (250, 1.0), (500, 1.9), (1000, 3.7), (2000, 9.7), (4000, 33), (8000, 117), (16000, 360)])


def air(metres):
    """Atmospheric absorption over a distance (ISO 9613-1, about 10 C and 70% humidity, dB per km)."""
    return lambda f: 10 ** (-np.exp(np.interp(np.log(np.maximum(f, 20)), np.log(_AIR[:, 0]), np.log(_AIR[:, 1]))) * metres / 1000 / 20)


# ---------- noise ----------
def noise(r, n, gain):
    x = shape(r.standard_normal(n), gain)
    return x / x.std()


def stereo_noise(r, n, gain, width):
    """width 0 = mono, 1 = uncorrelated. The low end stays near mono."""
    m, s = noise(r, n, gain), shape(noise(r, n, gain), hp(180, 1))
    return np.stack([m + width * s, m - width * s]) / np.sqrt(1 + width ** 2)


def drift(r, n, max_hz, slope=0.5):
    """Slow circular random curve, peak 1: random low harmonics of the loop."""
    k = np.arange(1, max(2, int(max_hz * n / SR)) + 1)
    X = np.zeros(n // 2 + 1, complex)
    X[k] = r.normal(size=k.size) / k ** slope * np.exp(2j * np.pi * r.random(k.size))
    x = np.fft.irfft(X, n)
    return x / np.abs(x).max()


def lfo(r, n, max_hz, depth_db):
    return 10 ** (depth_db * drift(r, n, max_hz) / 20)


def gusts(r, n, max_hz):
    """0..1 gust strength with long lulls and short peaks."""
    return np.clip(0.5 + 0.5 * drift(r, n, max_hz, 0.35) * 1.1, 0, 1) ** 1.6


# ---------- placing things ----------
def add_wrapped(buf, pos, g):
    """Add one grain; whatever passes the end continues at the start."""
    n, p, i = buf.shape[-1], int(pos) % buf.shape[-1], 0
    while i < g.shape[-1]:
        k = min(n - p, g.shape[-1] - i)
        buf[..., p:p + k] += g[..., i:i + k]
        p, i = 0, i + k


def pan(x, p):
    a = (np.asarray(p) + 1) * np.pi / 4
    return np.stack([x * np.cos(a), x * np.sin(a)])


def scatter(n, start, G, p=None):
    """Sum grain rows G[k] at fractional sample positions start[k] into a wrapped buffer (mono, or stereo with pan p)."""
    L = G.shape[1]
    idx = ((np.floor(start).astype(np.int64)[:, None] + np.arange(L)) % n).ravel()
    if p is None:
        return np.bincount(idx, G.ravel(), n)
    a = (p + 1)[:, None] * np.pi / 4
    return np.stack([np.bincount(idx, (G * np.cos(a)).ravel(), n), np.bincount(idx, (G * np.sin(a)).ravel(), n)])


def strikes(r, count, seconds, f, decay, attack=0.0002, glide=0.0, partials=((1, 1),)):
    """Rows of short damped tones. f and decay are arrays of `count`; partials are (ratio, amplitude)."""
    t = np.arange(secs(seconds)) / SR
    f, decay = np.broadcast_to(f, count)[:, None], np.broadcast_to(decay, count)[:, None]
    g = 0
    for q, a in partials:
        g = g + a * np.sin(2 * np.pi * f * q * t * (1 + glide * t / decay) + r.uniform(0, 6.283, (count, 1))) * np.exp(-t * q ** .5 / decay)
    return g * (1 - np.exp(-t / attack))


def rain_of(r, n, per_s, seconds, f_lo, f_hi, decay, sigma, width, **k):
    """Many small independent impacts over a loop, in blocks to bound the memory."""
    out, left = np.zeros((2, n)), int(per_s * n / SR)
    while left > 0:
        m = min(left, 4000)
        f = np.exp(r.uniform(np.log(f_lo), np.log(f_hi), m))
        G = strikes(r, m, seconds, f, decay * r.uniform(.5, 1.4, m), **k) * np.minimum(r.lognormal(0, sigma, (m, 1)), 4.0)
        out += scatter(n, r.uniform(0, n, m), G, r.uniform(-width, width, m))
        left -= m
    return out / max(out.std(), 1e-9)


def fade_ends(x, a=0.004, b=0.05):
    n, na, nb = x.shape[-1], secs(a), secs(b)
    e = np.ones(n)
    e[:na] = np.sin(np.linspace(0, np.pi / 2, na)) ** 2
    e[n - nb:] *= np.cos(np.linspace(0, np.pi / 2, nb)) ** 2
    return x * e


def env(t, *pts):
    """Smooth envelope through (second, level) points."""
    a = np.array(pts, float)
    i = np.clip(np.searchsorted(a[:, 0], t, "right") - 1, 0, len(a) - 2)
    u = np.clip((t - a[i, 0]) / (a[i + 1, 0] - a[i, 0]), 0, 1)
    return a[i, 1] + (a[i + 1, 1] - a[i, 1]) * u * u * (3 - 2 * u)


def echoes(r, x, wet, rt, first=0.02, spread=0.25, bright=2500, width=0.7):
    """Outdoor reflections: sparse arrivals thickening into a diffuse tail. Mono in, stereo out."""
    L = min(secs(rt * 1.3), x.shape[-1])
    t = np.arange(L) / SR
    out = np.zeros((2, x.shape[-1]))
    core = r.standard_normal(L)
    for c in (0, 1):
        g = (1 - width) * core + width * r.standard_normal(L)
        g *= 10 ** (-3 * t / rt) * np.clip((t - first) / spread, 0, 1) ** .7
        for _ in range(6):
            q = secs(first + r.exponential(spread))
            if q < L:
                g[q] += r.choice([-1, 1]) * 9 * 10 ** (-3 * q / SR / rt)
        n = x.shape[-1] + L
        w = np.fft.irfft(np.fft.rfft(x, n) * np.fft.rfft(g, n) * lp(bright, 1)(np.fft.rfftfreq(n, 1 / SR)), n)[:x.shape[-1]]
        out[c] = w
    k = wet * np.abs(x).max() / max(np.abs(out).max(), 1e-12)
    return x[None] + k * out


# ---------- moving sources ----------
def read_at(x, at):
    """Four-point read of x at fractional sample positions, from a 2x oversampled copy."""
    n = x.size
    X = np.fft.rfft(x, n)
    Y = np.zeros(n + 1, complex)
    Y[:X.size] = X
    y = np.fft.irfft(Y, 2 * n) * 2
    q = np.clip(at * 2, 1, 2 * n - 3)
    i = q.astype(np.int64)
    f = q - i
    a, b, c, d = y[i - 1], y[i], y[i + 1], y[i + 2]
    return ((.5 * (d - a) + 1.5 * (b - c)) * f + a - 2.5 * b + 2 * c - .5 * d) * f * f + .5 * (c - a) * f + b


def emission(t, src, ear):
    """Emission time and distance for sound heard at t: |ear(t) - src(te)| = c (t - te)."""
    te, R = t.copy(), ear(t)
    for _ in range(14):
        d = np.sqrt(((R - src(te)) ** 2).sum(0))
        te = t - d / C
    return te, d


def passby(x, seconds, src, ear, pre, ref=10.0, ground=0.55, width=0.85):
    """Hear mono signal x (sample 0 emitted at -pre s) from a moving source at a moving ear.

    src(t), ear(t) give metres [right, forward, up]. Doppler shift, 1/r level, air absorption, propagation delay
    and the ground reflection all follow from the geometry. Returns stereo and its measured facts.
    """
    t = np.arange(secs(seconds)) / SR
    out = np.zeros((2, t.size))
    marks = np.array([5.0, 50, 200, 600, 1500])
    for mirror in (1, -1):
        s = (lambda q: src(q) * np.array([1, 1, -1])[:, None]) if mirror < 0 else src
        te, d = emission(t, s, ear)
        if mirror > 0:
            te0, d0 = te, d
        at = (te + pre) * SR
        assert at.min() >= 0 and at.max() < x.size - 2, "source signal too short for this path"
        w = np.interp(np.log(d), np.log(marks), np.arange(marks.size))
        y = np.zeros(t.size)
        for k, m in enumerate(marks):
            g = np.clip(1 - np.abs(w - k), 0, 1)
            if g.any():
                y += g * read_at(filt(x, mul(air(m), lp(5000, 1) if mirror < 0 else lp(18000, 1)), .05), at)
        v = s(te) - ear(t)
        side = v[0] / np.sqrt(v[0] ** 2 + v[1] ** 2 + 1)
        out += (1 if mirror > 0 else ground) * pan(y * ref / np.maximum(d, 2), width * side)
    now = np.sqrt(((src(t) - ear(t)) ** 2).sum(0))
    k = np.gradient(te0, t)
    facts = dict(sync_s=round(float(t[now.argmin()]), 3), closest_m=round(float(now.min()), 1),
                 doppler_ratio=[round(float(k[0]), 4), round(float(k[-1]), 4)], delay="included in the file")
    return out, facts


# ---------- level ----------
def upsampled_peak(x, k=4):
    pk = 0.0
    for c in np.atleast_2d(x):
        X = np.fft.rfft(c)
        Y = np.zeros(c.size * k // 2 + 1, complex)
        Y[:X.size] = X
        pk = max(pk, float(np.abs(np.fft.irfft(Y, c.size * k)).max() * k))
    return pk


def db(v):
    return 20 * np.log10(max(float(v), 1e-12))


def level(x, rms_db, ceil=CEIL):
    """Set RMS, then tame peaks: a soft knee first, plain gain for whatever is left."""
    x = x * 10 ** (rms_db / 20) / max(np.sqrt(np.mean(x ** 2)), 1e-9)
    lim = 10 ** (ceil / 20)
    if np.abs(x).max() > lim * .7:
        x = lim * np.tanh(x / lim)
    return x * min(1.0, lim * .995 / upsampled_peak(x))


def peak_level(x, peak_db):
    """For one-shots: set the true peak, keep the shape."""
    return x * 10 ** (peak_db / 20) / upsampled_peak(x)
