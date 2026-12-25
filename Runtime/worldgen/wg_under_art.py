"""Eight original paintings for the columns under the Overtown viaducts -> cache/worldgen/shared/tex/under_a.png (2048 x 2048, two across, four down).
Each goes once round a column (left and right edge join) and up to 3.6 m. alpha = share of paint, 0 where the concrete shows. Own drawings made by this code; no photographs, no artwork of others.

    python3 Runtime/worldgen/wg_under_art.py [--sheet out.jpg]
"""
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wg_common as C                                                      # noqa: E402

W, H, K = 1024, 512, 2                      # one painting; drawn K times as large. 1024 px = 4 m round, 512 px = 3.6 m up
SX, SY = W * K / 4.0, H * K / 3.6
hexa = lambda s: tuple(int(s[i:i + 2], 16) for i in (0, 2, 4))
PAL = {"kente": "d8a020 1f5d3a a8281e 151515 e9dcc0", "quilt": "2a4a7a d9b24a b8452c ece0c8 1c2430 5f8f86", "leaf": "0f4d43 1f7a5a 63a35c d9743c f0c9a0 e35d6a", "wave": "0d4f6c 1c86a0 7cc4c4 f3dfb0 e8893a c23b2e",
       "arc": "3a2350 7a3f7f d3622f f0b23c f3e6cf 1b1b22", "scale": "124a4a 2f8f83 a7c957 f2e8cf bc4749 386641", "bird": "f1ddb8 d4553a 14323f 2b7f8c f0a83a f7f1e3", "stripe": "202733 e4572e f3a712 a8c686 669bbc f4ecdc"}
PAL = {k: [hexa(c) for c in v.split()] for k, v in PAL.items()}


class Board:
    """Metres: x round the column (wraps at 4), y up from the ground."""

    def __init__(self, bg):
        self.im = Image.new("RGB", (W * K, H * K), bg)
        self.d = ImageDraw.Draw(self.im)

    def poly(self, p, c):
        for o in (-4, 0, 4):
            self.d.polygon([((x + o) * SX, H * K - y * SY) for x, y in p], fill=c)

    def line(self, p, c, w):
        for o in (-4, 0, 4):
            q = [((x + o) * SX, H * K - y * SY) for x, y in p]
            self.d.line(q, fill=c, width=max(1, int(w * SY)), joint="curve")
            for x, y in (q[0], q[-1]):
                r = w * SY / 2
                self.d.ellipse([x - r, y - r, x + r, y + r], fill=c)

    def disc(self, x, y, r, c, a0=0, a1=360):
        self.poly([(x, y)] * (a1 - a0 < 360) + [(x + r * math.cos(math.radians(a)), y + r * math.sin(math.radians(a))) for a in np.arange(a0, a1 + .1, 3)], c)


def kente(r):
    c = PAL["kente"]
    b = Board(c[3])
    bw = .5
    for i in range(8):
        y, k = 0.0, i % 2
        while y < 3.6:
            h = (.45, .3, .45)[k % 3]
            x = i * bw
            p = (k + i) % 4
            f, g = c[(k * 2 + i) % 5], c[(k * 2 + i + 1 + (k % 2)) % 5]
            b.poly([(x, y), (x + bw, y), (x + bw, y + h), (x, y + h)], f)
            if p == 0:
                for j in range(4):
                    b.poly([(x + bw * j / 4, y), (x + bw * (j + .5) / 4, y + h), (x + bw * (j + 1) / 4, y)], g)
            elif p == 1:
                for j in range(0, 5, 2):
                    b.poly([(x, y + h * j / 5), (x + bw, y + h * j / 5), (x + bw, y + h * (j + 1) / 5), (x, y + h * (j + 1) / 5)], g)
            elif p == 2:
                b.poly([(x + bw / 2, y), (x + bw, y + h / 2), (x + bw / 2, y + h), (x, y + h / 2)], g)
                b.poly([(x + bw / 2, y + h * .28), (x + bw * .72, y + h / 2), (x + bw / 2, y + h * .72), (x + bw * .28, y + h / 2)], c[0])
            else:
                for u in range(5):
                    for v in range(3):
                        if (u + v) % 2:
                            b.poly([(x + bw * u / 5, y + h * v / 3), (x + bw * (u + 1) / 5, y + h * v / 3), (x + bw * (u + 1) / 5, y + h * (v + 1) / 3), (x + bw * u / 5, y + h * (v + 1) / 3)], g)
            y += h
            k += 1
        b.line([(i * bw, 0), (i * bw, 3.6)], c[3], .025)
    return b


def quilt(r):
    c = PAL["quilt"]
    b = Board(c[3])
    s = .8
    for i in range(5):
        for j in range(5):
            x, y = i * s, j * s
            f = c[(i + j) % 3]
            g = c[4 if (i * 2 + j) % 3 else 5]
            m = [(x + s / 2, y + s / 2)]
            for k in range(4):                                              # flying geese round a star
                q = lambda u, v: ((x + s / 2 + (u * [1, 0, -1, 0][k] - v * [0, 1, 0, -1][k]) * s), (y + s / 2 + (u * [0, 1, 0, -1][k] + v * [1, 0, -1, 0][k]) * s))
                b.poly([q(.5, -.5), q(.5, .5), q(.25, .25), q(.25, -.25)], f if k % 2 else g)
                b.poly([q(.5, -.25), q(.5, .25), q(.25, 0)], c[3])
                b.poly([q(0, 0), q(.25, -.25), q(.25, .25)], c[1] if k % 2 else c[2])
            b.poly([(m[0][0] + .11 * a, m[0][1] + .11 * e) for a, e in ((1, 0), (0, 1), (-1, 0), (0, -1))], c[3])
    return b


def leaves(r):
    c = PAL["leaf"]
    b = Board(c[4])
    b.disc(1.0, 2.5, .62, c[3])
    b.disc(3.1, 2.75, .34, c[5])
    for k in range(46):
        d = k / 46
        x, y = r.uniform(0, 4), r.uniform(-.3, 2.6 * (1 - d) + .3)
        a, n = math.pi / 2 + r.uniform(-.8, .8), r.uniform(.7, 1.35)
        f = c[(0, 1, 1, 2, 0)[k % 5]]
        g = c[(1, 0, 2, 1, 2)[k % 5]]
        bend = r.uniform(-.5, .5)
        t = np.linspace(0, 1, 24)
        px, py = x + n * np.cumsum(np.cos(a + bend * t)) / 24, y + n * np.cumsum(np.sin(a + bend * t)) / 24
        nx, ny = -np.sin(a + bend * t), np.cos(a + bend * t)
        wd = .20 * n * np.sin(np.pi * t ** .75) ** .8
        L, R_ = [(px[i] + nx[i] * wd[i], py[i] + ny[i] * wd[i]) for i in range(24)], [(px[i] - nx[i] * wd[i], py[i] - ny[i] * wd[i]) for i in range(24)]
        b.poly(L + R_[::-1], f)
        if k % 3:
            b.poly(L + list(zip(px, py))[::-1], tuple(int(v * .82 + w * .18) for v, w in zip(f, g)))
        for i in range(4, 21, 3):                                           # veins, painted in one stroke each
            for s in (1, -1):
                j = min(23, i + 3)
                b.line([(px[i], py[i]), (px[j] + s * nx[j] * wd[j] * .85, py[j] + s * ny[j] * wd[j] * .85)], g, .012)
        b.line(list(zip(px, py)), g, .022)
    return b


def waves(r):
    c = PAL["wave"]
    b = Board(c[3])
    for k in range(24):
        a = k * 15
        q = [(2, 1.7)] + [(2 + 4 * math.cos(math.radians(e)), 1.7 + 4 * math.sin(math.radians(e))) for e in (a - 3.75, a + 3.75)]
        b.d.polygon([(x * SX, H * K - y * SY) for x, y in q], fill=c[4] if k % 2 else (240, 176, 92))      # not wrapped: the rays mirror at the join
    b.disc(2, 1.7, .72, c[5])
    b.disc(2, 1.7, .56, c[4])
    for j in range(9):
        y0 = 1.95 - j * .24
        x = np.linspace(0, 4, 200)
        y = y0 + .11 * np.sin(2 * np.pi * (x / (4 / (2 + j % 2)) + j * .37)) + .035 * np.sin(2 * np.pi * (x / .8 + j * .2))
        f = c[(2, 1, 0)[j % 3]]
        b.poly([(0, -1), *zip(x, y), (4, -1)], f)
        b.line(list(zip(x, y)), c[3] if j % 3 == 0 else c[2], .022)
    return b


def arcs(r):
    c = PAL["arc"]
    b = Board(c[0])
    for j in range(6):
        for i in range(5):
            x, y = i * 1.0 + (j % 2) * .5, j * .62 - .1
            for k, q in enumerate((.56, .47, .38, .29, .20, .10)):
                b.disc(x, y, q, c[(k * 2 + i + j) % 6 if k % 2 else (4 if k == 0 else (i + j + k) % 4)], 0, 180)
    return b


def scales(r):
    c = PAL["scale"]
    b = Board(c[0])
    s = .5
    for j in range(11, -1, -1):
        for i in range(9):
            x, y = i * s + (j % 2) * s / 2, j * .33
            k = int(2.4 + 2.2 * math.sin(x * math.pi / 2 + j * .5) + r.uniform(0, 1)) % 6
            b.disc(x, y, s * .54, c[3])
            b.disc(x, y, s * .49, c[k])
            b.disc(x, y - .05, s * .30, tuple(int(v * .78) for v in c[k]))
            for a in (60, 90, 120):
                b.line([(x, y), (x + s * .44 * math.cos(math.radians(a)), y + s * .44 * math.sin(math.radians(a)))], c[3], .012)
    return b


def heron(r):
    c = PAL["bird"]
    b = Board(c[0])
    b.disc(3.05, 2.35, .7, c[4])
    b.poly([(0, 0), (4, 0), (4, .62), (0, .62)], c[3])
    for j in range(4):
        x = np.linspace(0, 4, 160)
        b.line(list(zip(x, .12 + j * .15 + .025 * np.sin(2 * np.pi * x * (1.5 + .5 * j)))), c[5], .018)
    for k in range(17):                                                    # reeds
        x = r.uniform(0, 4)
        h, q = r.uniform(.9, 2.1), r.uniform(-.25, .25)
        b.poly([(x - .035, .3), (x + .035, .3), (x + q, h)], c[2] if k % 3 else c[3])
    for x0, m, f in ((1.0, 1, c[2]), (3.1, -1, c[1])):
        P = lambda p: [(x0 + m * x, y) for x, y in p]
        neck = [(.20, 1.55), (.40, 1.72), (.42, 1.95), (.26, 2.12), (.22, 2.34), (.34, 2.50), (.44, 2.52)]
        t = np.linspace(0, 6, 60)
        nk = [(float(np.interp(u, range(7), [p[0] for p in neck])), float(np.interp(u, range(7), [p[1] for p in neck]))) for u in t]
        nk = [tuple(np.mean(nk[max(0, i - 5):i + 6], 0)) for i in range(60)]
        b.poly(P([(-.72, 1.02), (-.55, 1.30), (-.2, 1.55), (.12, 1.66), (.32, 1.55), (.28, 1.30), (.02, 1.13), (-.35, 1.06)]), f)
        b.poly(P([(-.78, .98), (-.45, 1.36), (-.05, 1.46), (.1, 1.33), (-.25, 1.14)]), c[3] if f == c[2] else c[4])
        for i in range(3):
            b.line(P([(-.62 + i * .16, 1.10 + i * .05), (-.2 + i * .12, 1.36 + i * .02)]), c[5], .014)
        b.line(P(nk), f, .085)
        b.poly(P([(.36, 2.44), (.40, 2.58), (.52, 2.58), (.96, 2.44), (.52, 2.46)]), f)
        b.poly(P([(.52, 2.555), (.98, 2.44), (.52, 2.475)]), c[4] if f == c[2] else c[2])
        b.poly(P([(.42, 2.57), (.16, 2.62), (-.02, 2.52), (.36, 2.53)]), c[2])
        b.disc(x0 + m * .45, 2.53, .016, c[5])
        b.line(P([(0, 1.16), (.06, .8), (0, .32)]), c[2], .028)
        b.line(P([(-.1, 1.14), (-.14, .82), (.02, .74)]), c[2], .028)
    return b


def stripes(r):
    c = PAL["stripe"]
    b = Board(c[5])
    for k in range(-10, 14):
        x = k * .5
        b.poly([(x, 0), (x + .5, 0), (x + 2.0, 1.8), (x + 1.5, 1.8)], c[k % 5])
        b.poly([(x + 1.5, 1.8), (x + 2.0, 1.8), (x + .5, 3.6), (x, 3.6)], tuple(int(v * .8 + 40) for v in c[(k + 1) % 5]))
    for i, (x, y, q) in enumerate(((.5, 1.8, .40), (1.5, 1.8, .40), (2.5, 1.8, .40), (3.5, 1.8, .40))):
        for k, e in enumerate((1, .76, .5, .24)):
            b.disc(x, y, q * e, c[(i + k * 2) % 6])
    return b


def hand(b, r):
    """From a clean drawing to a wall painted by hand: soft wandering edges, thin places, roller marks, faded colour, an uneven foot."""
    a = np.asarray(b.im, float) / 255
    n = lambda f, s: np.asarray(Image.fromarray(r.standard_normal((max(2, int(H * K / f)), max(2, int(W * K / f)))).astype(np.float32)).resize((W * K, H * K), Image.BICUBIC)) * s
    y, x = np.mgrid[0:H * K, 0:W * K]
    edge = np.clip(np.minimum(x, W * K - 1 - x) / 60, 0, 1)                 # the join stays a join
    a = a[np.clip(y + (n(40, 1.6) * edge), 0, H * K - 1).astype(int), np.clip(x + n(40, 1.6) * edge, 0, W * K - 1).astype(int)]
    a = np.asarray(Image.fromarray((a * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(.7 * K)).resize((W, H), Image.LANCZOS), float) / 255
    s = lambda f, k: np.asarray(Image.fromarray(r.standard_normal((max(2, int(H / f[0])), max(2, int(W / f[1])))).astype(np.float32)).resize((W, H), Image.BICUBIC)) * k
    a = a ** 1.0 * (1 + s((30, 4), .035) + s((60, 60), .04) + s((3, 3), .012))[..., None]      # strokes up and down
    g = a.mean(-1, keepdims=True)
    a = g + (a - g) * .80
    a = a * .86 + .05                                                       # years of sun and dust
    v = np.linspace(3.6, 0, H)[:, None]
    thin = np.clip(.97 + s((90, 90), .05) + s((5, 5), .05), 0, 1)
    chip = (s((9, 9), 1) + s((3, 3), .7) > 2.55 - 1.5 * np.exp(-v * 2.2)).astype(float)
    top = 1 / (1 + np.exp((v - 3.50 - s((400, 40), .012)) * 90))
    al = np.clip(thin * top * (1 - .9 * chip), 0, 1)
    al = np.asarray(Image.fromarray((al * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(.6)))
    return np.dstack([(np.clip(a, 0, 1) * 255 + .5).astype(np.uint8), al])


def sheet():
    S = np.zeros((4 * H, 2 * W, 4), np.uint8)
    for k, f in enumerate((kente, quilt, leaves, waves, arcs, scales, heron, stripes)):
        r = np.random.Generator(np.random.PCG64(992 + k))
        S[k // 2 * H:(k // 2 + 1) * H, k % 2 * W:(k % 2 + 1) * W] = hand(f(r), r)
    return S


if __name__ == "__main__":
    S = sheet()
    p = os.path.join(C.CACHE, "shared", "tex", "under_a.png")
    os.makedirs(os.path.dirname(p), exist_ok=True)
    Image.fromarray(S, "RGBA").save(p)
    if "--sheet" in sys.argv:
        a = S[..., 3:] / 255
        Image.fromarray((S[..., :3] * a + 120 * (1 - a)).astype(np.uint8)).resize((1400, 1260)).save(sys.argv[sys.argv.index("--sheet") + 1], quality=90)
    print(p, os.path.getsize(p))
