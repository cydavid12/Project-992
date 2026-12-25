"""Auroral curtains as a dome picture. numpy only.

Each curtain is a thin sheet hanging from about 300 km down to a sharp hem near 100 km. On the map the sheet is a line that meanders and
doubles back, so from the ground its folds overlap, brighten where they are seen edge-on, and leave gaps. The sheet is a few km thick, its light
fades along the line over tens of km (short dim rays at the ends, never a cut), and rays follow the inclined magnetic field, so they fan out
from a point near the zenith. sky_blender moves the picture.
Columns run 360 degrees with the centre at the aurora's azimuth; rows run from 0 to EL degrees. R, G: green light of the near and far curtains. B: red crowns."""
import hashlib
import os

import numpy as np

EL, VERSION = 62.0, 5
LEAN = np.array([.05, -.21])              # km sideways, km towards the viewer per km of height: field lines 12 degrees off the vertical
# distance km, brightness, fold strength rad, fold length km, half length km
CURTAINS = ((215, .80, 1.55, 95, 620), (390, 1.0, 1.75, 150, 1000), (700, .55, 1.5, 210, 1500))


def _waves(s, lo, hi, n, rng, slope=0.):
    """Sum of sines with wavelengths lo..hi km, deviation 1. No plateaus or kinks, which would show as blocks in the curtain."""
    lam = np.geomspace(lo, hi, n) * rng.uniform(.92, 1.08, n); a = (lam / hi) ** slope; ph = rng.uniform(0, 2 * np.pi, n); out = np.zeros(len(s))
    for l, k, p in zip(lam, a / np.sqrt(.5 * np.sum(a * a)), ph):
        out += k * np.sin(2 * np.pi * s / l + p)
    return out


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
        ds = D * 2 * np.pi / W * .9; s = np.arange(-half * 2.2, half * 2.2, ds); m = len(s)
        a = .46 * bend * _waves(s, wl * 1.2, wl * 3.2, 6, rng, .5) + .30 * _waves(s, wl * .28, wl * .8, 7, rng, .6) + .08 * _waves(s, wl * .07, wl * .2, 7, rng, .5)
        x, y = np.cumsum(np.cos(a)) * ds, np.cumsum(np.sin(a)) * ds
        q = max(1, int(wl * 3 / ds)); y -= np.interp(s, s[::q], y[::q])                          # folds stay, slow wandering goes
        x -= x[m // 2]; y = D * (1 + .07 * _waves(s, wl * 2, wl * 6, 5, rng)) + y * .8
        glow = _step(-2.0, 1.4, _waves(s, wl * 1.2, wl * 5, 8, rng, .4)) * np.exp(-(x / half) ** 2)
        ray = np.exp(.34 * _waves(s, wl * .03, wl * .25, 26, rng, .45) + .16 * _waves(s, max(wl * .008, 1.2), wl * .03, 22, rng, .25)); ray = np.clip(ray / 1.9, .12, 1.25)
        hem = 101 + 3.5 * _waves(s, wl * .5, wl * 1.6, 5, rng) + .8 * _waves(s, wl * .1, wl * .3, 6, rng) + 9 * (1 - glow) ** 2
        nx, ny = -np.sin(a), np.cos(a); tall = .30 + .70 * np.sqrt(glow); thick = 3.0 + D / 90
        near = np.zeros((H, W)); red = np.zeros((H, W)); h = 0.0; bag = []
        while h < 260:
            dh = max(.5, max(np.percentile(np.hypot(x, y), 1), 60.) * np.radians(EL) / H * 1.1) * (1 + h / 90); z = hem + h + dh * rng.uniform(0, 1, m); up = z - hem
            low = np.exp(-up / (tall * (8 + 9 * ray))) * (.50 + .50 * ray)                      # the bright border
            veil = np.exp(-up / (tall * (22 + 72 * ray ** 1.4))) * (.08 + .55 * ray ** 1.5)     # rays standing on it
            e = _step(0, 9, up) * (low + veil) * glow ** 1.3 * (1 - _step(90, 255, up)); g = _step(160, 300, z)
            q = np.flatnonzero(e > 2e-4); X, Y, zz = x[q] + LEAN[0] * (z[q] - 100), y[q] + LEAN[1] * (z[q] - 100), z[q]
            for o in (-1.5, -.9, -.4, 0., .4, .9, 1.5):                                         # sheets that share the light: soft folds instead of edges
                px, py = X + nx[q] * o * thick, Y + ny[q] * o * thick; d = np.maximum(np.hypot(px, py), 60.); el = np.degrees(np.arctan((zz - d * d / 12742) / d))
                w = np.exp(-o * o / 1.1) * e[q] * ds * dh / (d * d + zz * zz) / np.maximum(np.cos(np.radians(el)), .2); u = np.arctan2(px, py) / (2 * np.pi) + .5
                bag.append((u, el / EL, w, g[q]))
            h += dh
            if h >= 260 or sum(len(b[0]) for b in bag) > 4e6:
                u, v, w, g = (np.concatenate(b) for b in zip(*bag)); bag = []; _splat(near, u, v, w * (1 - .8 * g)); _splat(red, u, v, w * (g + .012))
        k = np.degrees(1.2 / D) / 360 * W                                                         # smooths the sampling; the thickness is in the sheet
        near, red = (_blur(_blur(q, max(k, .8), 1), 1.4, 0) for q in (near, red))
        t = np.percentile(near[near > np.percentile(near, 99.5) * .05], 90)
        out[..., min(n, 1)] += near / t * amp; out[..., 2] += red / t * amp
    return (out / (1 + (out / 3.0) ** 2) ** .5).astype(np.float32)                                # folds seen edge-on glow, they never clip to a flat block


def cooked(seed, folder, write_exr, width=4096):
    """Path of the cached picture."""
    p = os.path.join(folder, "aurora_%s.exr" % hashlib.sha1(repr((VERSION, int(seed), width)).encode()).hexdigest()[:12])
    if not os.path.exists(p):
        os.makedirs(folder, exist_ok=True); write_exr(p, picture(int(seed), width))
    return p
