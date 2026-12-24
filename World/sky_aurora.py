"""Auroral curtains as a dome picture. numpy only.

Each curtain is a thin sheet hanging from about 300 km down to a sharp hem near 100 km. On the map the sheet is a line that meanders and
doubles back, so from the ground its folds overlap, brighten where they are seen edge-on, and leave gaps. sky_blender moves the picture.
Columns run 360 degrees with the centre at the aurora's azimuth; rows run from 0 to EL degrees. R, G: green light of the near and far curtains. B: red crowns."""
import hashlib
import os

import numpy as np

EL, VERSION = 62.0, 4
# distance km, brightness, fold strength rad, fold length km, half length km
CURTAINS = ((215, .80, 1.55, 95, 620), (390, 1.0, 1.75, 150, 1000), (700, .55, 1.5, 210, 1500))


def _noise1(s, wl, rng):
    """Smooth 1-D noise, about -1..1."""
    k = s / wl; k = k - k.min(); i = k.astype(int); f = k - i; f = f * f * (3 - 2 * f)
    v = rng.uniform(-1, 1, i.max() + 2)
    return v[i] * (1 - f) + v[i + 1] * f


def _step(a, b, x):
    x = np.clip((x - a) / (b - a), 0, 1)
    return x * x * (3 - 2 * x)


def _splat(img, u, v, w):
    """Bilinear accumulation; columns wrap."""
    H, W = img.shape
    x = u * W - .5; y = v * H - .5; i, j = np.floor(x).astype(np.int64), np.floor(y).astype(np.int64); fx, fy = x - i, y - j
    for a, wa in ((0, 1 - fx), (1, fx)):
        for b, wb in ((0, 1 - fy), (1, fy)):
            jj = j + b; ok = (jj >= 0) & (jj < H)
            img += np.bincount((jj[ok] * W + (i[ok] + a) % W), (w * wa * wb)[ok], H * W).reshape(H, W)


def _blur(a, px, axis):
    n = int(np.ceil(px * 3)); k = np.exp(-.5 * (np.arange(-n, n + 1) / px) ** 2); k /= k.sum()
    return sum(w * (np.roll(a, q, 1) if axis else np.pad(a, ((n, n), (0, 0)), "edge")[n - q:n - q + len(a)]) for q, w in zip(range(-n, n + 1), k))


def picture(seed, width=4096):
    W, H = width, int(width * EL / 360 * 1.5)
    rng = np.random.default_rng(seed); out = np.zeros((H, W, 3))
    for n, (D, amp, bend, wl, half) in enumerate(CURTAINS):
        ds = D * 2 * np.pi / W * .45; s = np.arange(-half * 2.2, half * 2.2, ds)
        a = bend * _noise1(s, wl, rng) + .75 * _noise1(s, wl * .30, rng) + .22 * _noise1(s, wl * .09, rng)
        x, y = np.cumsum(np.cos(a)) * ds, np.cumsum(np.sin(a)) * ds
        y -= np.interp(s, s[::max(1, int(wl * 3 / ds))], y[::max(1, int(wl * 3 / ds))])      # folds stay, slow wandering goes
        x -= x[len(x) // 2]; y = D * (1 + .16 * _noise1(s, wl * 2.5, rng)) + y * .8
        glow = _step(-.45, .35, _noise1(s, wl * 1.1, rng) + .35 * _noise1(s, wl * .35, rng)) * np.exp(-(x / half) ** 4)
        ray = .5 + .5 * np.clip(.55 * _noise1(s, wl * .10, rng) + .45 * _noise1(s, wl * .035, rng) + .35 * _noise1(s, wl * .014, rng), -1, 1)
        hem = 101 + 7 * _noise1(s, wl * .8, rng) + 2 * _noise1(s, wl * .15, rng)
        d = np.maximum(np.hypot(x, y), 60.0); u = np.arctan2(x, y) / (2 * np.pi) + .5
        near = np.zeros((H, W)); red = np.zeros((H, W)); h = 0.0
        while h < 260:
            dh = max(.5, d.min() * np.radians(EL) / H * .8) * (1 + h / 90); z = hem + h + dh * rng.uniform(0, 1, len(s)); up = z - hem
            low = np.exp(-up / (9 + 9 * ray)) * (.55 + .45 * ray)                               # the crisp bright border
            veil = np.exp(-up / (24 + 75 * ray ** 1.5)) * (.10 + .55 * ray ** 1.6)              # rays standing on it
            e = _step(0, 5, up) * (low + veil) * glow * (1 - _step(90, 255, up)); g = _step(160, 300, z)
            el = np.degrees(np.arctan((z - d * d / 12742) / d)); r2 = d * d + z * z
            w = e * ds * dh / r2 / np.maximum(np.cos(np.radians(el)), .2); v = el / EL
            _splat(near, u, v, w * (1 - .8 * g)); _splat(red, u, v, w * (g + .012)); h += dh
        k = np.degrees(1.6 / D) / 360 * W                                                        # sheets are a few km thick
        near, red = (_blur(_blur(q, max(k, .8), 1), .9, 0) for q in (near, red))
        t = np.percentile(near[near > near.max() * .02], 90)
        out[..., min(n, 1)] += near / t * amp; out[..., 2] += red / t * amp
    return np.minimum(out, 3.0).astype(np.float32)


def cooked(seed, folder, write_exr, width=4096):
    """Path of the cached picture."""
    p = os.path.join(folder, "aurora_%s.exr" % hashlib.sha1(repr((VERSION, int(seed), width)).encode()).hexdigest()[:12])
    if not os.path.exists(p):
        os.makedirs(folder, exist_ok=True); write_exr(p, picture(int(seed), width))
    return p
