"""Trunks of palms, drawn over the scan by textures.py: a tile goes once round the trunk (1024 px) and 2.4 m up it (palms.py, trunk()). Leaf scars at uneven distances, wavy, broken, never a hoop; royal palms are smooth as cast concrete with lichen, and take nothing of the scan."""
import cv2, numpy as np
N = 1024
def _noise(g, a, b, n=N):          # smooth noise, a cells up, b round, seamless both ways
    v = g.random((a, b)).astype(np.float32); v = np.pad(v, 2, mode="wrap"); k = cv2.resize(v, None, fx=n // b, fy=n // a, interpolation=cv2.INTER_CUBIC); return k[2 * (n // a):2 * (n // a) + n, 2 * (n // b):2 * (n // b) + n]
def _scars(g, count, wave, broken, width):
    """Two pictures: the groove of each scar and the worn lip above it."""
    y = (np.arange(N) + .5)[:, None] / N; x = np.arange(N)[None] / N * 2 * np.pi; gap = g.uniform(.6, 1.45, count); at = np.cumsum(gap) / gap.sum(); groove, lip = np.zeros((N, N), np.float32), np.zeros((N, N), np.float32)
    for q in at:
        line = q + wave * (np.sin(x + g.uniform(0, 6.3)) + .5 * np.sin(2 * x + g.uniform(0, 6.3)) + .22 * np.sin(5 * x + g.uniform(0, 6.3)) + .1 * np.sin(11 * x + g.uniform(0, 6.3))); d = (y - line + .5) % 1 - .5; s = np.clip(1 - broken + broken * (np.sin(2 * x + g.uniform(0, 6.3)) + .7 * np.sin(3 * x + g.uniform(0, 6.3))), .12, 1) * g.uniform(.6, 1); w = width * g.uniform(.7, 1.5)
        groove = np.maximum(groove, np.exp(-(d / w) ** 2) * s); lip = np.maximum(lip, np.exp(-np.abs(d - 2.4 * w) / (2.2 * w)) * (d > 0) * s)
    return groove, lip
def _normal(h, up, round_):
    x, y = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) / 2 / (round_ / N), (np.roll(h, -1, 0) - np.roll(h, 1, 0)) / 2 / (up / N); return np.dstack([-x, -y, np.ones_like(h)])
def dress(k, c, n, r):
    """c linear colour, n normal 0..1, r roughness of the scan -> the same for palm k."""
    if k not in ("palm_ring", "palm_royal"): return c, n, r
    g = np.random.default_rng(len(k)); mean = c.mean((0, 1)); big, mid, small = _noise(g, 4, 4), _noise(g, 16, 16), _noise(g, 128, 128); fibre = _noise(g, 16, 256)
    if k == "palm_royal":
        groove, lip = _scars(g, 14, .0022, .45, .0011); lichen = np.clip((_noise(g, 8, 8) * .3 + _noise(g, 32, 32) * .4 + small * .3 - .56) * 6, 0, 1); algae = np.clip((_noise(g, 4, 8) * .7 + mid * .3 - .60) * 5, 0, 1); streak = np.clip(_noise(g, 2, 64) - .62, 0, 1)
        tone = (.86 + .16 * big + .10 * mid + .06 * small + .05 * fibre) * (1 - .30 * groove) * (1 + .07 * lip) * (1 - .35 * streak); c = mean * tone[..., None]; c = c * (1 - .17 * lichen[..., None] * np.array([.9, .92, 1.05])) * (1 - .24 * algae[..., None] * np.array([1.0, .88, 1.08])); h = -.0014 * groove + .0007 * lip + .0005 * mid + .00025 * small; r = .78 + .10 * mid + .05 * lichen; m = _normal(h, 2.4, 1.5)
    else:
        groove, lip = _scars(g, 25, .0055, .32, .0026); crack = np.clip(_noise(g, 8, 128) - .80, 0, 1) * 5 * np.clip(_noise(g, 32, 64) * 2 - .5, 0, 1); lichen = np.clip((_noise(g, 8, 8) * .6 + _noise(g, 64, 64) * .4 - .60) * 6, 0, 1)
        c = c / np.maximum(cv2.GaussianBlur(c, (0, 0), 90, borderType=cv2.BORDER_REFLECT), 1e-3) * mean          # the scan's own large marks would show its repeat
        c = np.clip(c, mean * .45, mean * 1.7) * ((.80 + .26 * big + .16 * mid) * (1 - .52 * groove) * (1 + .20 * lip) * (1 - .55 * np.clip(crack, 0, 1)))[..., None]; c = c * (1 - lichen[..., None] * .30) + lichen[..., None] * .30 * mean * np.array([1.25, 1.27, 1.22]); h = -.006 * groove + .0035 * lip - .003 * np.clip(crack, 0, 1) + .001 * small; m = _normal(h, 2.4, .95); s = n * 2 - 1; m = np.dstack([m[..., 0] + s[..., 0] * .8, m[..., 1] + s[..., 1] * .8, np.ones_like(h)]); r = np.clip(r + .06 * mid, 0, 1)
    c = c * (mean.mean() / c.mean()); m = m / np.linalg.norm(m, axis=2, keepdims=True); return np.clip(c, 0, 1), (m * .5 + .5).astype(np.float32), np.clip(r, 0, 1).astype(np.float32)
