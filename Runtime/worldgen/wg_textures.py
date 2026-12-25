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
#        scan (Poly Haven id), pixels, amount of large-scale colour kept. Pixels / metres per tile in godot/pack.gd must stay above 512 for all that stands within 10 m of the car (tests/run.gd checks it)
SETS = {"asphalt": ("asphalt_04", 2048, .35), "concrete": ("concrete_floor_worn_001", 2048, .5), "cwall": ("concrete_wall_008", 2048, .5), "plaster": ("painted_plaster_wall", 2048, .3),
        "grime": ("white_plaster_02", 1024, 1.0), "grass": ("leafy_grass", 2048, .5), "dry": ("sparse_grass", 1024, .5), "sand": ("coast_sand_01", 2048, .4), "tiles": ("clay_roof_tiles_02", 1024, .8),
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


NAMES = ["CASA MARISOL", "Palmetto Deli", "OCEAN & CO", "La Brisa", "SUNRAY OPTICS", "Coral Café", "BAHIA SWIM", "Mango Lane", "SEVENTH WAVE", "El Farolito", "PEARL DRUGS", "Tide & Thread", "LUMA GALLERY", "Café Azul", "ROYAL PALM", "Flamingo Books",
         "THE LANTERN", "Isla Verde", "NOVA VAPE", "Saltline", "CITRUS BAR", "Costa Nails", "BISCAYNE BIKES", "Panadería Sol", "HARBOR TAN", "Little Heron", "DEL MAR", "Moonlite", "SOUTH CAY", "Gelato Riva", "BLUE CRAB", "Vista Rental"]
FONT = ["BebasNeue-Regular", "Lobster-Regular", "Limelight-Regular", "Pacifico-Regular", "Oswald", "Yellowtail-Regular", "JosefinSans", "DMSerifDisplay-Regular"]
BOARD = [("f4f1e8", "1d2a33"), ("1c2b36", "f2efe6"), ("9d2f2a", "fff4e2"), ("0f5f63", "f7f2e4"), ("e9c46a", "2b2320"), ("ffffff", "b13a4e"), ("2a2a2c", "e8b84c"), ("f3d9cf", "3a3f5c")]


def signs(names=None, out=None):
    W, H = 1536, 256                                                       # a board is about 6 m x 1 m: 256 px per metre
    S = Image.new("RGB", (4 * W, 8 * H))
    d = ImageDraw.Draw(S)
    for k, n in enumerate(names or NAMES):
        x, y = k % 4 * W, k // 4 * H
        bg, fg = BOARD[(k * 5 + k // 8) % 8]
        d.rectangle([x, y, x + W, y + H], fill="#" + bg)
        p = os.path.join(C.ROOT, "cache", "stores", "font", FONT[(k * 3 + k // 5) % 8] + ".ttf")
        z = 184
        while True:
            f = ImageFont.truetype(p, z)
            b = d.textbbox((0, 0), n, font=f)
            if b[2] - b[0] < W * .86 and b[3] - b[1] < H * .66:
                break
            z -= 4
        d.text((x + W / 2, y + H / 2), n, font=f, fill="#" + fg, anchor="mm")
        d.rectangle([x + 10, y + 10, x + W - 12, y + H - 12], outline="#" + fg, width=4)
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
        place(sys.argv[1])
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
