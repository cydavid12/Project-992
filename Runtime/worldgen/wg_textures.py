"""Shared surface textures from CC0 scans (Poly Haven) and own drawings -> cache/worldgen/shared/tex/*.png. Same for every district.

Colour maps are divided by their own large-scale average, so the shader sets the albedo from measured values (aged asphalt about 0.13 and so on) and tiling shows less. alpha = roughness.
"""
import concurrent.futures as cf
import hashlib
import json
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wg_common as C                                                      # noqa: E402

SRC = os.path.join(C.ROOT, "cache", "polyhaven", "textures")
OUT = os.path.join(C.CACHE, "shared", "tex")
#        scan (Poly Haven id), pixels, amount of large-scale colour kept
SETS = {"asphalt": ("asphalt_04", 2048, .35), "concrete": ("concrete_floor_worn_001", 1024, .5), "cwall": ("concrete_wall_008", 1024, .5), "plaster": ("painted_plaster_wall", 1024, .3),
        "grime": ("white_plaster_02", 1024, 1.0), "grass": ("leafy_grass", 1024, .5), "dry": ("sparse_grass", 1024, .5), "sand": ("coast_sand_01", 1024, .4), "tiles": ("clay_roof_tiles_02", 1024, .8),
        "gravel": ("tarred_gravel", 1024, .4), "plaza": ("rectangular_paving", 1024, .7), "bark": ("palm_tree_bark", 1024, .6)}


def fetch(i):
    sys.path.insert(0, os.path.join(C.ROOT, "Tools"))
    import fetch_polyhaven as F
    r = []
    for rel, x in F.files_for("textures", i, "2k"):
        p = os.path.join(C.ROOT, "cache", "polyhaven", rel)
        if not os.path.exists(p):
            d = F.get(x["url"])
            assert hashlib.md5(d).hexdigest() == x["md5"], rel
            os.makedirs(os.path.dirname(p), exist_ok=True)
            open(p, "wb").write(d)
        r.append(p)
    return i, ", ".join(json.loads(F.get("https://api.polyhaven.com/info/" + i))["authors"])


def lin(a):
    return np.where(a <= .04045, a / 12.92, ((a + .055) / 1.055) ** 2.4)


def enc(a):
    a = np.clip(a, 0, 1)
    return np.where(a <= .0031308, a * 12.92, 1.055 * a ** (1 / 2.4) - .055)


def one(name, sets=None, out=None):
    i, px, keep = (sets or SETS)[name]
    out = out or OUT
    im = lambda k: Image.open(os.path.join(SRC, f"{i}_{k}.jpg"))
    d = lin(np.asarray(im("d").convert("RGB").resize((px, px), Image.LANCZOS), float) / 255)
    r = np.asarray(im("r").convert("L").resize((px, px), Image.LANCZOS), float)
    m = d.mean((0, 1))
    f = np.fft.rfftfreq(px)[None, :] ** 2 + np.fft.fftfreq(px)[:, None] ** 2
    low = np.stack([np.fft.irfft2(np.fft.rfft2(d[..., c]) * np.exp(-f * (px * .16) ** 2 * 20), (px, px)) for c in range(3)], -1)     # periodic blur
    d = d / np.maximum(low, 1e-4) * (low * keep + m * (1 - keep)) / m * .4
    Image.fromarray(np.dstack([(enc(d) * 255 + .5), r]).clip(0, 255).astype(np.uint8), "RGBA").save(os.path.join(out, name + "_a.png"))
    n = im("n").convert("RGB").resize((px, px), Image.LANCZOS)
    n.save(os.path.join(out, name + "_n.png"))
    return name, [round(float(x), 3) for x in m]


NAMES = ["CASA MARISOL", "Palmetto Deli", "OCEAN & CO", "La Brisa", "SUNRAY OPTICS", "Coral Café", "BAHIA SWIM", "Mango Lane", "SEVENTH WAVE", "El Farolito", "PEARL DRUGS", "Tide & Thread", "LUMA GALLERY", "Café Azul", "GRAY PELICAN", "Flamingo Books",
         "THE LANTERN", "Isla Verde", "NOVA VAPE", "Saltline", "CITRUS BAR", "Costa Nails", "BISCAYNE BIKES", "Panadería Sol", "HARBOR TAN", "Little Heron", "DEL MAR", "Moonlite", "SOUTH CAY", "Gelato Riva", "BLUE CRAB", "Vista Rental"]
FONT = ["BebasNeue-Regular", "Lobster-Regular", "Limelight-Regular", "Pacifico-Regular", "Oswald", "Yellowtail-Regular", "JosefinSans", "DMSerifDisplay-Regular"]
BOARD = [("f4f1e8", "1d2a33"), ("1c2b36", "f2efe6"), ("9d2f2a", "fff4e2"), ("0f5f63", "f7f2e4"), ("e9c46a", "2b2320"), ("ffffff", "b13a4e"), ("2a2a2c", "e8b84c"), ("f3d9cf", "3a3f5c")]


def signs(names=None, out=None):
    W, H = 768, 128
    S = Image.new("RGB", (4 * W, 8 * H))
    d = ImageDraw.Draw(S)
    for k, n in enumerate(names or NAMES):
        x, y = k % 4 * W, k // 4 * H
        bg, fg = BOARD[(k * 5 + k // 8) % 8]
        d.rectangle([x, y, x + W, y + H], fill="#" + bg)
        p = os.path.join(C.ROOT, "cache", "stores", "font", FONT[(k * 3 + k // 5) % 8] + ".ttf")
        z = 92
        while True:
            f = ImageFont.truetype(p, z)
            b = d.textbbox((0, 0), n, font=f)
            if b[2] - b[0] < W * .86 and b[3] - b[1] < H * .66:
                break
            z -= 2
        d.text((x + W / 2, y + H / 2), n, font=f, fill="#" + fg, anchor="mm")
        d.rectangle([x + 5, y + 5, x + W - 6, y + H - 6], outline="#" + fg, width=2)
    S.save(os.path.join(out or OUT, "signs_a.png"))


def noise():
    """Tileable noise: R soft clouds, G finer clouds, B fine grain, A streaks that run down."""
    n = 512
    g = np.random.Generator(np.random.PCG64(5))

    def fbm(a, b, p):
        fx, fy = np.fft.rfftfreq(n)[None, :] * n, np.fft.fftfreq(n)[:, None] * n
        k = np.hypot(fx * a, fy * b)
        w = np.where(k > 0, 1 / np.maximum(k, 1) ** p, 0) * (k >= 2) * np.exp(-(k / 200) ** 2)
        z = np.fft.irfft2(np.fft.rfft2(g.standard_normal((n, n))) * w, (n, n))
        z = np.argsort(np.argsort(z.ravel())).reshape(n, n) / (n * n - 1)            # flat histogram
        return z
    a = [fbm(1, 1, 1.9), fbm(.35, .35, 1.6), fbm(.05, .05, .6), fbm(.18, 2.6, 1.2)]
    Image.fromarray((np.dstack(a) * 255 + .5).astype(np.uint8), "RGBA").save(os.path.join(OUT, "noise_a.png"))


# Walls of ordinary houses: one array texture, one reading a pixel. rg slope, b brightness (square root of 0.4 times the mean), a roughness. The hue is always the wall's paint.
#        scan, metres it shows, large-scale colour kept, contrast of the brightness, strength of the relief, depth of the hollows (its own shade, seen also without sun)
WALLS = [("white_stucco", 2.0, .0, 2.6, 3.0, 1.3), ("white_stucco_02", 1.8, .25, .8, 1.5, 1.1), ("painted_plaster_wall", 2.0, .2, 1.2, 2.4, .9), ("plastered_wall", 2.0, .1, 1.7, 2.2, 1.2),
         ("white_stucco_02", 2.0, .0, .5, .7, .8), ("painted_worn_brick", 1.8, .1, .65, 1.6, 1.1), ("concrete_wall_008", 2.71, .35, 1.0, 1.6, .7), ("clay_roof_tiles_02", 2.0, .8, 1.0, 1.4, .0)]
WALL_PX = 1024
BLOCK = 4                                                                          # this layer is painted concrete block: the grain of the scan, joints of 40 x 20 cm by us


def blur(a, metres_px):
    """Periodic Gaussian blur."""
    n, k = a.shape
    f = np.fft.rfftfreq(k)[None, :] ** 2 + np.fft.fftfreq(n)[:, None] ** 2
    return np.fft.irfft2(np.fft.rfft2(a) * np.exp(-2 * (np.pi * metres_px) ** 2 * f), (n, k))


# How far each layer is lifted towards the contrast a wall in the sun has between 4 mm and 25 cm. A scan is taken in flat light, and at the Mac's render size (0.58) a pixel is 6 mm at 10 m and
# 15 mm at 25 m: there the stucco had 5 to 9 % contrast and slopes of 0.03 to 0.07 left, a plain coloured surface. Block, brick and tiles (4, 5, 7) have joints and stay nearer the scan.
LIFT = {0: .75, 1: .5, 2: .75, 3: .8, 4: .6, 5: .5, 6: .8}


def lift(l, s, much):
    """Raise weak octaves of brightness l and slope s to a target, never lower a strong one; the picture stays the scan's own."""
    n = l.shape[0]; edge = [0, 1, 2, 4, 8, 16, 32, 64]; light = [.03, .035, .042, .042, .032, .022, .016]; lean = [.10, .11, .11, .08, .045, .025, .015]
    def octaves(x, want, size):
        low = [x] + [blur(x, e) for e in edge[1:]]; out = low[-1]
        for i, w in enumerate(want):
            b = low[i] - low[i + 1]; out = out + b * min(max(w * much / max(size(b), 1e-6), 1.0), 4.0)
        return out
    std = lambda b: float(b.std())
    x = octaves(np.log(np.clip(l, .05, 4)), light, std)
    return np.exp(x - x.mean()), np.dstack([octaves(s[..., i], lean, std) for i in (0, 1)])


def wall(k):
    """Layer k of the walls -> wall_<k>_p.png, ready for the packer."""
    i, metres, keep, contrast, relief, hollow = WALLS[k]
    n = WALL_PX
    im = lambda s: Image.open(os.path.join(SRC, f"{i}_{s}.jpg"))
    d = lin(np.asarray(im("d").convert("RGB").resize((n, n), Image.LANCZOS), float) / 255).mean(-1)
    r = np.asarray(im("r").convert("L").resize((n, n), Image.LANCZOS), float) / 255
    s = np.asarray(im("n").convert("RGB").resize((n, n), Image.LANCZOS), float)[..., :2] / 127.5 - 1
    s -= s.mean((0, 1))
    low = blur(d, n * .13)
    l = (d / low) ** contrast * (low / low.mean()) ** keep
    fx, fy = np.meshgrid(np.fft.rfftfreq(n) * n, np.fft.fftfreq(n) * n)              # height from the slopes: a hollow is darker, whatever the light does
    q = np.maximum(fx ** 2 + fy ** 2, 1e-6)
    h = np.fft.irfft2((1j * fx * np.fft.rfft2(s[..., 0]) - 1j * fy * np.fft.rfft2(s[..., 1])) / q * (q > 1), (n, n))      # n points towards falling ground
    c = h - blur(h, n * .02)
    if k == BLOCK:
        y, x = (np.mgrid[0:n, 0:n] + .5) * metres / n
        row = np.floor(y / .2).astype(int)
        q = x / .4 + .5 * (row % 2)
        g = np.random.Generator(np.random.PCG64(4))
        bed, head = np.abs((y / .2 + .5) % 1 - .5) * .2, np.abs((q + .5) % 1 - .5) * .4
        joint = lambda t: np.clip(1 - t / .0075, 0, 1) ** .7 * 1.0                  # raked round, paint has filled half of it
        deep = np.maximum(joint(bed), joint(head) * .8) * (.75 + .25 * np.clip(blur(g.standard_normal((n, n)), 30) * 60, -1, 1))
        deep = blur(deep, 1.2)
        s[..., 0] += np.clip((np.roll(deep, -1, 1) - np.roll(deep, 1, 1)) * 1.9, -.75, .75)
        s[..., 1] -= np.clip((np.roll(deep, -1, 0) - np.roll(deep, 1, 0)) * 1.9, -.75, .75)
        l = l * (1 - .34 * deep) * (.955 + .09 * g.random((10, 6))[row % 10, np.floor(q).astype(int) % 5])
    c = np.clip(c / (np.std(c) * 3), -1, .6)
    l = l * (1 + .28 * hollow * c)
    if k in LIFT: l, s = lift(l, s * relief, LIFT[k]); relief = 1.0
    l = np.clip(l / l.mean(), .05, 2.45)
    s = np.clip(s * relief, -.95, .95)
    if k != 7:                                                                       # gloss: the scans hold almost none (0.003 at a centimetre). Worn high places shine, hollows and dark spots are dull
        g = blur(np.log(l), 1.5); r = r - .085 * np.clip((g - g.mean()) / g.std(), -2, 2)
    r = np.clip(r + .82 - r.mean(), .3, 1) if k != 7 else r                          # paint outdoors is dull; the scans disagree wildly
    a = np.dstack([s * .5 + .5, np.sqrt(l / 2.5), r])
    Image.fromarray((a * 255 + .5).clip(0, 255).astype(np.uint8), "RGBA").save(os.path.join(OUT, f"wall_{k}_p.png"))
    return i, metres, round(float(l.std()), 3), round(float(np.hypot(*s.transpose(2, 0, 1)).mean()), 3)


def weather():
    """Large uneven dirt, 11 m wide (weather_g.png: r blotches of a real wall, g broad fading, b where algae and peeling start, a finer clouds),
    and where water ran (runs_g.png: 12 m wide, downwards from a ledge: r dirt, g the few that carry rust)."""
    n = 1024
    g = np.random.Generator(np.random.PCG64(11))
    flat = lambda z: np.argsort(np.argsort(z.ravel())).reshape(z.shape) / (z.size - 1)

    def fbm(p, lo=1, hi=200, n=n):
        k = np.hypot(np.fft.rfftfreq(n)[None, :] * n, np.fft.fftfreq(n)[:, None] * n)
        return np.fft.irfft2(np.fft.rfft2(g.standard_normal((n, n))) * np.where(k >= lo, 1 / np.maximum(k, 1) ** p, 0) * np.exp(-(k / hi) ** 2), (n, n))
    scan = lambda i, m: (lambda d: np.log(d / blur(d, m * .22)))(np.maximum(lin(np.asarray(Image.open(os.path.join(SRC, i + "_d.jpg")).convert("RGB").resize((m, m), Image.LANCZOS), float) / 255).mean(-1), .01))
    A, B = scan("plaster_grey_04", n), scan("painted_plaster_wall", n // 2)
    A, B = A / A.std(), np.tile(B, (2, 2)) / B.std()
    r = A * .75 + np.roll(B[:, ::-1], 311, 1) * .45 + 1.0 * fbm(1.7, 2) / fbm(1.7, 2).std()
    r = np.clip(r / r.std() / 6 + .5, 0, 1)
    big = fbm(2.2, 1, 14); a = fbm(1.6, 5)
    b = fbm(1.5, 3); b = b / b.std() + A * .8
    Image.fromarray((np.dstack([r, flat(big), flat(b), flat(a)]) * 255 + .5).astype(np.uint8), "RGBA").save(os.path.join(OUT, "weather_g.png"))
    W, H = 2048, 512
    dirt, rust = np.zeros((H, W)), np.zeros((H, W))
    v = (np.arange(H) + .5) / H
    soft = lambda m, k: np.convolve(g.standard_normal(m + 2 * k), np.hanning(2 * k + 1) / np.sqrt((np.hanning(2 * k + 1) ** 2).sum()), "valid")
    # clusters: water finds the same low spots of a ledge, between them the wall stays clean
    spots = np.cumsum(g.exponential(1.0, 9)); spots = spots / (spots[-1] + .5) * W
    for c in range(260):
        s = spots[int(g.integers(len(spots)))]; x0 = s + g.normal(0, 1) * W * g.choice([.008, .03, .09]) if g.random() < .8 else g.random() * W
        wide = float(np.clip(g.lognormal(1.3, .75), 1.5, 34)); long = float(np.clip(g.beta(1.3, 2.6) * (1.25 - wide / 60), .05, 1)); dark = float(g.uniform(.15, .75)) / (1 + wide / 14)
        x = x0 + np.cumsum(soft(H, 24)) * .045 + soft(H, 60) * .5                    # a drop wanders a little
        w = wide * (1 - .55 * np.clip(v / long, 0, 1)) * (1 + .18 * soft(H, 30))
        t = np.clip(1 - v / long, 0, 1) ** 1.3 * np.minimum(v / .012 + .35, 1) * np.clip(1 + .30 * soft(H, 14), .2, 1.7)
        u = np.arange(int(x0) - 90, int(x0) + 90)
        e = np.abs(u[None, :] - x[:, None]) / np.maximum(w[:, None], .8)
        q = np.clip(1.15 - e, 0, 1) ** .8 * (.72 + .5 * np.clip(e, 0, 1) ** 4)       # dirt gathers at the rim of a run
        q *= (dark * t)[:, None]
        k = u % W
        if c % 13 == 0: rust[:, k] = np.maximum(rust[:, k], q * 1.5)
        else: dirt[:, k] = 1 - (1 - dirt[:, k]) * (1 - q)
    # the black film of a wet parapet: broad, ragged below
    ed = np.interp(np.arange(W), np.linspace(0, W, 65), np.r_[(q := np.clip(g.gamma(1.1, .07, 64), 0, .5)), q[0]]) + .02 * np.interp(np.arange(W), np.linspace(0, W, 513), np.r_[(q := g.standard_normal(512)), q[0]])
    film = np.clip(1 - v[:, None] / np.maximum(ed, .004)[None], 0, 1) ** .8 * .55
    dirt = 1 - (1 - dirt) * (1 - film)
    fine = np.asarray(Image.fromarray(((A - A.min()) / np.ptp(A) * 255).astype(np.uint8)).resize((W, H)), float); fine = (fine - fine.mean()) / fine.std()
    dirt = dirt * np.clip(1 + .22 * fine, .3, 1.6); end = np.clip((1 - v) / .06, 0, 1)[:, None]
    Image.fromarray((np.dstack([np.clip(dirt, 0, 1) * end, np.clip(rust, 0, 1) * end, 0 * dirt]) * 255 + .5).astype(np.uint8), "RGB").save(os.path.join(OUT, "runs_g.png"))


def walls():
    os.makedirs(OUT, exist_ok=True)
    ids = sorted({w[0] for w in WALLS} | {"plaster_grey_04"})
    with cf.ThreadPoolExecutor(6) as ex:
        au = dict(ex.map(fetch, ids))
    for k in range(len(WALLS)):
        print("wall layer", k, *wall(k))
    weather()
    f = os.path.join(OUT, "authors.json")
    json.dump({**(json.load(open(f)) if os.path.exists(f) else {}), **au}, open(f, "w"), indent=1)


def place(slug):
    """Extra textures and shop names of one place: Runtime/places/<slug>/materials.json -> cache/worldgen/<slug>/tex/."""
    p = C.place_file(slug, "materials.json")
    if not os.path.exists(p):
        return
    d = json.load(open(p))
    out = os.path.join(C.CACHE, slug, "tex")
    os.makedirs(out, exist_ok=True)
    t = {k: v for k, v in d.get("textures", {}).items() if not os.path.exists(os.path.join(out, k + "_n.png"))}
    with cf.ThreadPoolExecutor(6) as ex:
        au = dict(ex.map(fetch, sorted({v[0] for v in t.values()})))
    for k in t:
        one(k, t, out)
    for f in d.get("make", []):                                            # own drawings of the place: script <out folder>
        import subprocess
        subprocess.run([sys.executable, C.place_file(slug, f), out], check=True)
    if d.get("signs"):
        signs(d["signs"], out)
    f = os.path.join(out, "authors.json")
    json.dump({**(json.load(open(f)) if os.path.exists(f) else {}), **au}, open(f, "w"), indent=1)


if __name__ == "__main__":
    if len(sys.argv) > 1:
        walls() if sys.argv[1] == "--walls" else place(sys.argv[1])
        sys.exit()
    os.makedirs(OUT, exist_ok=True)
    ids = sorted({v[0] for v in SETS.values()})
    with cf.ThreadPoolExecutor(6) as ex:
        au = dict(ex.map(fetch, ids))
    with cf.ProcessPoolExecutor(4) as ex:
        for n, m in ex.map(one, SETS):
            print(n, SETS[n][0], "mean albedo of the scan", m)
    json.dump(au, open(os.path.join(OUT, "authors.json"), "w"), indent=1)
    noise()
    signs()
    walls()
