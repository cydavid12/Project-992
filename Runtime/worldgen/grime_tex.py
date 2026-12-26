"""Own decal atlas of leaks, rust, peeled paint, foot dirt, salt and tyre marks -> grime_decals_a.png. Everything is grown by small simulations (drops that run, merge and leave dirt); no photograph, no other source.

    python3 Runtime/worldgen/grime_tex.py [out folder]
4 x 4 cells. rgb: what the wall behind is multiplied by, halved (128 in linear light = nothing happens, more = lighter: salt, bare render), stored as sRGB. alpha: 255 where the paint is gone; the mesh colour says what lies under it.
Every cell fades to "nothing" at its border, so mipmaps never bleed.
"""
import os
import sys

import numpy as np
from numba import njit
from scipy import ndimage as nd

N, K = 512, 4
CELLS = ["sill", "sill_ends", "sill_side", "sill_few", "cooler", "rust", "rust_row", "gutter", "splash", "tide", "peel", "peel_low", "spall", "scuff", "ground", "coping"]
DIRT, SOOT, ALGAE, RUST, OXIDE = [np.array(q) for q in ((.80, .95, 1.25), (1.05, 1.08, 1.12), (1.12, .92, 1.45), (.22, .95, 2.2), (.75, 1.6, 2.4))]      # light swallowed per unit of dirt


def noise(seed, px, py=None, n=N):
    """Even histogram 0..1, blobs of about px by py pixels, tileable."""
    g = np.random.Generator(np.random.PCG64(seed)).standard_normal((n, n))
    z = nd.gaussian_filter(g, (py or px, px), mode="wrap") + .5 * nd.gaussian_filter(np.roll(g, 77, 1), ((py or px) / 2.6, px / 2.6), mode="wrap") / 2.6
    return (np.argsort(np.argsort(z.ravel())) / (n * n - 1.0)).reshape(n, n)


@njit(cache=True)
def run(starts, load, keep, wander, seed, grip, n):
    """Drops start at the top edge and run down. Each leaves dirt, prefers the wet track of an earlier one, slows on rough spots and dies when it is dry."""
    np.random.seed(seed)
    wet = np.zeros((n, n))
    out = np.zeros((n, n))
    for k in range(len(starts)):
        x, y, q = starts[k][0], starts[k][1], load[k]
        w = .7 + 1.5 * np.random.random()
        while q > .012 and y < n - 1 and 2 < x < n - 3:
            i, j = int(y), int(x)
            pull = wet[i + 1, j + 1] + .6 * wet[i + 1, j + 2] - wet[i + 1, j - 1] - .6 * wet[i + 1, j - 2]
            x += np.random.normal(0, wander) + max(-.6, min(.6, pull * .8))
            r = grip[i, j]
            left = q * (1 - keep) * (.4 + 1.7 * r)
            for d in range(-4, 5):
                a = j + d
                if 0 <= a < n:
                    e = (a + .5 - x) / w
                    out[i, a] += left * np.exp(-e * e) / w
                    wet[i, a] += .05 * np.exp(-e * e)
            q -= left * .75
            if np.random.random() < .0012:                       # it stops and dries out in place
                break
            y += 1
    return out


def streaks(seed, xs, load, keep=.990, wander=.16, top=26, drop=9):
    """xs, load: where the water leaves the edge and how much of it."""
    g = np.random.Generator(np.random.PCG64(seed))
    s = np.stack([np.clip(np.asarray(xs) * N, 24, N - 24), top + g.uniform(0, drop, len(xs))], 1)
    return run(s, np.asarray(load, float), keep, wander, seed, noise(seed + 1, 2.2, 5), N)


def soft(a, k):
    return 1 - np.exp(-a * k)


def edge(a, l=22, r=22, t=22, b=22):
    """Fades a cell out at its border (pixels)."""
    x, y = np.arange(N) + .5, np.arange(N) + .5
    f = lambda q, w: np.clip((q - 6) / max(w, 1), 0, 1) ** 1.5
    return a * (np.minimum(f(x, l), f(N - x, r))[None] * np.minimum(f(y, t), f(N - y, b))[:, None])


def through(*pairs):
    """Light that is left after dirt layers: Beer and Lambert, so thick places turn darker and richer, not greyer."""
    d = sum(a[..., None] * c for a, c in pairs)
    return np.exp(-d)


def sills():
    y = np.arange(N)[:, None] / N
    out = []
    for k, name in enumerate(CELLS[:4]):
        g = np.random.Generator(np.random.PCG64(40 + k))
        if name == "sill":                                       # the lip lets go at a few weak places, not everywhere
            c = g.uniform(.08, .92, 9)
            xs = np.r_[(c[g.integers(0, 9, 260)] + g.normal(0, .022, 260)), g.uniform(.06, .94, 60), g.normal(.07, .012, 60), g.normal(.93, .012, 70)]
        elif name == "sill_ends":
            xs = np.r_[g.normal(.085, .02, 190), g.normal(.915, .015, 260), g.normal(.60, .05, 40), g.uniform(.1, .9, 30)]
        elif name == "sill_side":
            xs = np.r_[.94 - np.abs(g.normal(0, .16, 330)), g.normal(.9, .012, 120), g.uniform(.1, .6, 14)]
        else:
            c = np.array([.17, .44, .52, .86])
            xs = np.r_[c[g.integers(0, 4, 150)] + g.normal(0, .009, 150), g.uniform(.1, .9, 10)]
        xs = np.clip(xs, .055, .945)
        L = g.gamma(1.3, .55, len(xs)) * (1.6 if name == "sill_few" else 1.0)
        a = streaks(60 + k, xs, L, keep=.9945 if name in ("sill_ends", "sill_few") else .991)
        a = nd.gaussian_filter(a, (1.4, .55)) * 26 + nd.gaussian_filter(a, (9, 4.5)) * 15
        band = np.exp(-np.maximum(y * N - 26, 0) / 13) * (.25 + .75 * noise(70 + k, 26, 9)) * (y * N > 25)      # dirt that stays wet under the lip
        m = (.55 + .75 * noise(80 + k, 1.3, 2.4)) * (.7 + .5 * noise(90 + k, 30, 60))
        d = edge(soft(a * m, .85) * 1.0 + band * .42, b=130, t=1)
        out.append((through((d * .92, DIRT), (d * d * .55, SOOT)), None))
    return out


def cooler():
    """Condensation under an air conditioner: a pale mineral run with dark, green-black banks, rust from the bracket."""
    g = np.random.Generator(np.random.PCG64(7))
    a = streaks(8, .5 + g.normal(0, .03, 420), g.gamma(2, .55, 420), keep=.9965, wander=.22)
    w = nd.gaussian_filter(a, (3, 1.6)) * 14
    core = soft(w, 1.3)
    bank = np.clip(soft(nd.gaussian_filter(a, (8, 11)) * 60, 1.0) - core * .75, 0, 1) * (.35 + .65 * noise(9, 5, 14))
    r = streaks(10, np.r_[g.normal(.30, .012, 60), g.normal(.71, .012, 80)], g.gamma(1.5, .5, 140), keep=.988)
    r = soft(nd.gaussian_filter(r, (2, 1.1)) * 22, 1.2)
    y = np.arange(N)[:, None] / N
    f = through((edge(bank, b=150, t=1) * 1.35, ALGAE * .6 + SOOT * .4), (edge(r, b=80, t=1), RUST))
    return f * (1 + edge(core * (.2 + .6 * noise(11, 2, 7)) * np.clip(1.25 - y * 1.1, 0, 1), b=150, t=1)[..., None] * np.array([.24, .23, .19])), None


def rust(seed, at, load, keep=.9925):
    g = np.random.Generator(np.random.PCG64(seed))
    c = np.asarray(at)
    k = g.integers(0, len(c), 90 * len(c))
    a = streaks(seed, c[k] + g.normal(0, .009, len(k)), g.gamma(1.4, .5, len(k)) * np.asarray(load)[k], keep=keep, wander=.13, top=40, drop=5)
    core, halo = soft(nd.gaussian_filter(a, (1.5, .7)) * 20, 1.0), soft(nd.gaussian_filter(a, (7, 5)) * 34, 1.0)
    Y, X = np.mgrid[:N, :N] / N
    q = np.zeros((N, N))
    for x, l in zip(c, load):                                    # the bolt or bar itself
        q += np.exp(-(((X - x) / (.011 + .006 * l)) ** 2 + ((Y - .078) / .017) ** 2) ** 1.5) * l
    m = .6 + .6 * noise(seed + 2, 1.6, 3)
    return through((edge(halo * m, b=110, t=4) * .72, RUST), (edge(core * m, b=110, t=4) * .8, OXIDE), (np.clip(q, 0, 1.2) * 1.5, OXIDE)), None


def gutter():
    """A blocked roof drain: a broad sheet of water that has run for years. Black in the middle, green at the sides, clean lines where it runs hardest."""
    g = np.random.Generator(np.random.PCG64(21))
    a = streaks(22, .5 + np.r_[g.normal(0, .085, 420), g.normal(-.05, .02, 120), g.normal(.09, .015, 90)], g.gamma(2.2, .8, 630), keep=.9975, wander=.3)
    s = soft(nd.gaussian_filter(a, (4, 2)) * 12, 1.0)
    wide = soft(nd.gaussian_filter(a, (16, 13)) * 42, 1.0) * (.35 + .75 * noise(23, 9, 38))
    clean = streaks(24, .5 + g.normal(0, .06, 14), np.full(14, 3.0), keep=.998, wander=.2)
    d = edge(np.clip(wide * .85 + s * .5 * (.5 + .7 * noise(25, 1.6, 6)), 0, 1.4) * (1 - .55 * soft(nd.gaussian_filter(clean, (3, 1)) * 14, 1.0)), b=170, t=1)
    return through((d * .95, SOOT), (d * (1 - s * .6) * .38, ALGAE)), None


def splash():
    """Foot of a wall: rain throws soil up in drops; dense at the ground, single spots higher up."""
    g = np.random.Generator(np.random.PCG64(31))
    y = (N - 1 - np.arange(N))[:, None] / N                      # 0 at the ground
    top = .16 + .26 * noise(32, 38)[N // 2][None] + .06 * noise(33, 9)[N // 2][None]
    d = 1.25 * np.clip(1 - y / top, 0, 1) ** 1.25 * (.45 + .75 * noise(34, 7, 5))
    z = np.zeros((N, N))
    h = np.minimum(g.exponential(.17, 5200), .9)
    np.add.at(z, ((N - 1 - h * (N - 1)).astype(int), g.integers(8, N - 8, 5200)), g.gamma(1.1, 1.0, 5200))
    d = d + soft(nd.gaussian_filter(z, 1.0) * 5, .9) * np.exp(-y / .30) * .62
    d = edge(d, 90, 90, 40, 0)
    return through((d * .95, DIRT), (d * np.clip(1 - y / .14, 0, 1) * .5, ALGAE)), None


def tide():
    """Rising damp: dark, green low down, ended by a ragged line of salt that lights the wall and lifts the paint."""
    y = (N - 1 - np.arange(N))[:, None] / N
    top = .30 + .34 * (noise(41, 48)[200][None] - .3) + .035 * noise(42, 6)[N // 2][None] + .03 * (noise(43, 5) - .5)
    t = y / np.maximum(top, .06)
    damp = np.clip(1.06 - t, 0, 1) ** .5 * (.55 + .55 * noise(44, 12))
    salt = np.exp(-((t - 1.02) / .10) ** 2) * np.clip(noise(45, 5) * 1.6 - .45, 0, 1) + np.exp(-((t - .72) / .2) ** 2) * np.clip(noise(46, 2.4) * 2.6 - 1.75, 0, 1) * .8
    damp, salt = edge(damp, 100, 100, 30, 0), edge(salt, 100, 100, 30, 0)
    bare = edge(np.clip((noise(47, 4.5) - .80) * 16, 0, 1) * np.exp(-((t - .8) / .3) ** 2), 100, 100, 30, 0)
    f = through((damp * .40, DIRT), (damp * np.clip(1 - t * 1.4, 0, 1) * .75, ALGAE)) * (1 + .42 * salt[..., None] * np.array([1.0, .99, .95]))
    return f, bare


def flaked(seed, mask, lip=.55):
    """mask > 0: paint gone. A lifted rim throws a thin shade from above and catches light below; the bare render is rougher and blotched."""
    m = nd.gaussian_filter((mask > 0).astype(float), .7)
    dy = nd.sobel(nd.gaussian_filter(m, 1.0), 0) / 4
    n = noise(seed, 1.2) * .5 + noise(seed + 1, 9) * .5
    f = 1 + m * (n - .55) * .34 - np.clip(dy, 0, 1) * lip * 1.5 + np.clip(-dy, 0, 1) * lip * .5
    f -= (nd.gaussian_filter(m, 5) - m).clip(0, 1) * .16         # the paint beside a hole is dirty and loose
    return f[..., None] * np.ones(3), m


def peel(low):
    s = 52 if low else 50
    Y, X = np.mgrid[:N, :N] / N
    n = .62 * noise(s, 34) + .26 * noise(s + 1, 11) + .12 * noise(s + 2, 3.2)
    if low:                                                      # comes off from the ground up
        r = 1.35 * (1 - Y) + .5 * np.abs(X - .5) ** 1.5
    else:
        r = 1.7 * np.hypot((X - .47), (Y - .52) * 1.12)
    v = n - .36 - r * .62
    v = np.where(np.hypot(X - .5, Y - .5) < .47, v, -1) if not low else np.where((np.abs(X - .5) < .46) & (Y > .04), v, -1)
    isl = noise(s + 5, 2.6) - .955 - .25 * np.clip(-v - .05, 0, 1)        # small flakes around it
    f, m = flaked(s + 7, np.maximum(v, np.where(v > -.22, isl, -1)))
    old = np.clip((noise(s + 9, 16) - .55) * 6, 0, 1) * m          # an older coat still sticks to part of it
    return f * (1 + .22 * old[..., None] * np.array([1, .96, .86])), m * (1 - .55 * old)


def spall():
    """Concrete burst open by a rusting bar."""
    Y, X = np.mgrid[:N, :N] / N
    n = .6 * noise(61, 22) + .4 * noise(62, 5)
    v = n - .34 - 1.1 * np.abs(X - .5) ** 1.3 * 1.05 - 3.1 * np.abs(Y - .30)
    v = np.where((np.abs(X - .5) < .45) & (np.abs(Y - .32) < .28), v, -1)
    f, m = flaked(63, v, .9)
    bar = np.exp(-((Y - .30 - .006 * np.sin(X * 60)) / .013) ** 4) * m
    g = np.random.Generator(np.random.PCG64(64))
    col = m[int(.33 * N)]
    xs = np.nonzero(col > .5)[0] / N
    a = streaks(65, np.clip(xs[g.integers(0, len(xs), 260)], .06, .94), g.gamma(1.2, .55, 260), keep=.992, top=int(.33 * N), drop=30)
    r = soft(nd.gaussian_filter(a, (2, 1)) * 20 + nd.gaussian_filter(a, (9, 7)) * 26, 1.0)
    f = f * (1 - .30 * m[..., None]) * through((edge(r, b=110) * .85, RUST), (bar * 1.3, OXIDE), (nd.gaussian_filter(bar, 7) * .7, RUST))
    return f, m * .6


def scuff():
    """Rubber of tyres: long, nearly level smears that begin hard and run out, and grit thrown on the foot."""
    g = np.random.Generator(np.random.PCG64(71))
    d = np.zeros((N, N))
    X = np.arange(N) / N
    for _ in range(34):
        x0, l, y0 = g.uniform(.05, .7), g.gamma(2.2, .11), g.normal(.52, .13)
        t = (X - x0) / max(l, .05)
        p = np.where((t > 0) & (t < 1), (1 - t) ** .8 * np.clip(t * 14, 0, 1), 0) * g.gamma(1.6, .4)
        c = (y0 + g.normal(0, .03) * t + .03 * t * t) * N
        w = g.gamma(2.0, 3.2) + 1.5
        d += p[None] * np.exp(-((np.arange(N)[:, None] - c[None]) / w) ** 4)
    d *= .35 + .85 * noise(72, 14, 1.3)
    y = (N - 1 - np.arange(N))[:, None] / N
    foot = np.clip(1 - y / (.12 + .16 * noise(73, 30)[99][None]), 0, 1) * (.4 + .8 * noise(74, 5, 3))
    return through((edge(soft(d, 1.0), 40, 60, 40, 12) * 1.25, SOOT), (edge(foot, 70, 70, 10, 0) * .8, DIRT)), None


def ground():
    """Pavement round the foot of a post: rust and dirt, darkest at the metal, drawn out to one side where the water leaves."""
    Y, X = np.mgrid[:N, :N] / N - .5
    a = np.arctan2(Y, X)
    n = noise(81, 24)
    r = np.hypot(X, Y) / (.30 + .13 * np.cos(a - .9) + .16 * (n - .5))
    d = np.exp(-(r / .62) ** 2) * (.5 + .7 * noise(82, 4)) + .55 * np.exp(-((r - .86) / .10) ** 2) * noise(83, 9)
    q = np.exp(-(r / .40) ** 2) * (.4 + .9 * noise(84, 6))
    return through((edge(d) * .75, DIRT), (edge(q) * .85, RUST)), None


def coping():
    """Under a parapet, about three metres wide: rows of short tears with gaps, a few long ones."""
    g = np.random.Generator(np.random.PCG64(91))
    c = np.sort(g.uniform(.05, .95, 26))
    c = c[(np.sin(c * 17 + 1.1) + .5 * np.sin(c * 41)) > -.45]
    k = g.integers(0, len(c), 520)
    big = g.gamma(.9, 1.0, len(c))
    a = streaks(92, c[k] + g.normal(0, .006, 520), g.gamma(1.4, .33, 520) * (.25 + big[k]), keep=.9915, wander=.10, top=20, drop=4)
    d = soft(nd.gaussian_filter(a, (2.2, .5)) * 22 + nd.gaussian_filter(a, (12, 4)) * 22, 1.0) * (.5 + .75 * noise(93, 1.2, 5))
    y = np.arange(N)[:, None]
    d += np.exp(-np.maximum(y - 20, 0) / 11) * (y > 19) * np.clip(noise(94, 30, 12) * 1.5 - .35, 0, 1) * .8
    d = edge(d, 40, 40, 1, 150)
    return through((d * .9, SOOT), (d * .35, DIRT)), None


def enc(a):
    a = np.clip(a, 0, 1)
    return np.where(a <= .0031308, a * 12.92, 1.055 * a ** (1 / 2.4) - .055)


def atlas():
    cells = [*sills(), cooler(), rust(12, [.5], [1.6], .995), rust(14, [.16, .31, .62, .84], [.7, 1.2, .5, 1.0]), gutter(), splash(), tide(), peel(False), peel(True), spall(), scuff(), ground(), coping()]
    A = np.zeros((N * K, N * K, 4))
    A[..., :3] = 1.0
    for i, (f, bare) in enumerate(cells):
        w = np.zeros((N, N))
        w[5:-5, 5:-5] = 1
        y, x = i // K * N, i % K * N
        A[y:y + N, x:x + N, :3] = 1 + (np.clip(f, 0, 2) - 1) * w[..., None]
        if bare is not None:
            A[y:y + N, x:x + N, 3] = bare * w
    return (np.dstack([enc(A[..., :3] / 2), A[..., 3]]).clip(0, 1) * 255 + .5).astype(np.uint8)


def write(out):
    from PIL import Image
    p = os.path.join(out, "grime_decals_a.png")
    Image.fromarray(atlas(), "RGBA").save(p)
    return p


if __name__ == "__main__":
    print(write(sys.argv[1] if len(sys.argv) > 1 else "."))
