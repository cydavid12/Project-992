"""Textures for the engine: python3 Runtime/nature/textures.py [twigs bark ground small]
Writes raw RGBA8 with its own mip chain (cutout textures keep the share of covered pixels at every level, so crowns do not thin out with distance)
to cache/nature/tex/<name>.rgba (int32 width, height, levels, then pixels), and materials.json."""
import concurrent.futures as cf, json, os, sys
import cv2, numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); C = os.path.join(ROOT, "cache", "nature"); SRC, OUT = f"{C}/src", f"{C}/tex"
lin = lambda c: np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4); srgb = lambda c: np.where(c <= .0031308, c * 12.92, 1.055 * np.maximum(c, 0) ** (1 / 2.4) - .055)
def src(i, k, gray=False):
    for d in ("acg", "ph"):
        p = f"{SRC}/{d}/{i}/{i}_{k}.jpg"
        if os.path.exists(p): a = cv2.imread(p, 0 if gray else 1); return (a if gray else a[..., ::-1]).astype(np.float32) / 255
    return None
def write(name, rgba, colour=True, cut=0.0):
    a = rgba.astype(np.float32); h, w = a.shape[:2]; c = lin(a[..., :3]) if colour else a[..., :3]; al = a[..., 3]; ref = (al > cut).mean() if cut else 0; n = int(np.log2(min(w, h))) + 1; blob = []
    for k in range(n):
        q = al
        if cut and k:
            lo, hi = .3, 6.
            for _ in range(14): m = (lo + hi) / 2; lo, hi = (m, hi) if (al * m > cut).mean() < ref else (lo, m)
            q = np.clip(al * hi, 0, 1)
        blob.append((np.dstack([srgb(np.clip(c, 0, 1)) if colour else c, q]).clip(0, 1) * 255 + .5).astype(np.uint8).tobytes())
        if k < n - 1:
            c4 = lambda v: (v[0::2, 0::2] + v[1::2, 0::2] + v[0::2, 1::2] + v[1::2, 1::2]) / 4; c, al = c4(c), c4(al)
    os.makedirs(OUT, exist_ok=True); open(f"{OUT}/{name}.rgba", "wb").write(np.array([w, h, n], "<i4").tobytes() + b"".join(blob)); return name
def twig(n):
    a, b = (cv2.imread(f"{C}/twigs/{n}_{s}.png", -1)[..., [2, 1, 0, 3]] / 255. for s in "an"); write(f"twig_{n}_a", a, True, .5); return write(f"twig_{n}_n", b, False)
BARK = {   # material: scan, mean colour (daylight photographs), contrast kept, metres per tile, normal strength
    "oak": ("Bark014", "6e6458", 1, 1.0), "smooth": ("bark_brown_01" if os.path.exists(f"{SRC}/ph/bark_brown_01") else "Bark006", "857a6a", .5, .9), "plane": ("bark_platanus", "a29a80", 1, 1.0), "birch": ("Bark012", "cfc9bd", .55, .8), "birch_twig": ("Bark012", "5b4a40", .6, .5),
    "spruce": ("pine_bark", "6b5a4c", .9, 1.0), "larch": ("pine_bark", "7a624f", 1, 1.0), "pine": ("pine_bark", "86644b", 1.1, 1.3), "cypress": ("japanese_cedar_bark", "75685a", 1, 1.0), "sugi": ("japanese_cedar_bark", "7b5d49", 1, 1.0), "twig": ("Bark006", "574838", .5, .4),
    "palm_ring": ("palm_tree_bark", "93897a", .85, 1.1), "palm_royal": ("palm_tree_bark", "b4aea2", .45, 1.6), "palm_date": ("palm_bark", "6f5c45", 1, .8), "palm_boot": ("palm_bark", "8a765c", .9, .6)}
def bark(k):
    i, hue, con, _ = BARK[k]; c = lin(cv2.resize(src(i, "Color"), (1024, 1024), interpolation=cv2.INTER_AREA)); t = lin(np.array([int(hue[j:j + 2], 16) for j in (0, 2, 4)]) / 255.); m = c.mean((0, 1)); c = t * np.exp(con * np.log(np.maximum(c, .003) / m).clip(-2.5, 2)); c *= t / c.mean((0, 1))
    n = cv2.resize(src(i, "NormalGL"), (1024, 1024), interpolation=cv2.INTER_AREA); r = src(i, "Roughness", True); r = cv2.resize(r, (1024, 1024)) if r is not None else np.full((1024, 1024), .85, np.float32); write(f"bark_{k}", np.dstack([srgb(np.clip(c, 0, 1)), r])); return write(f"bark_{k}_n", np.dstack([n, np.ones((1024, 1024))]), False)
if __name__ == "__main__":
    want = sys.argv[1:] or ["twigs", "bark"]; jobs = []
    if "twigs" in want: jobs += [(twig, n) for n in json.load(open(f"{C}/twigs/twigs.json"))]
    if "bark" in want: jobs += [(bark, k) for k in BARK]
    with cf.ThreadPoolExecutor(4) as ex: print(len([f.result() for f in [ex.submit(*j) for j in jobs]]), "textures")
    json.dump({k: v[3] for k, v in BARK.items()}, open(f"{OUT}/bark_scale.json", "w"))
