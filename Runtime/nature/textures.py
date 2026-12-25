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
    a = rgba.astype(np.float32); h, w = a.shape[:2]; c = lin(a[..., :3]) if colour else a[..., :3]; al = a[..., 3]; ref = (al > cut).mean() if cut else 0; n = int(np.log2(max(w, h))) + 1; blob = []
    for k in range(n):
        q = al
        if cut and k:
            lo, hi = .3, 6.
            for _ in range(14): m = (lo + hi) / 2; lo, hi = (m, hi) if (al * m > cut).mean() < ref else (lo, m)
            q = np.clip(al * hi, 0, 1)
        blob.append((np.dstack([srgb(np.clip(c, 0, 1)) if colour else c, q]).clip(0, 1) * 255 + .5).astype(np.uint8).tobytes())
        if k < n - 1:
            fy, fx = (2 if v_ > 1 else 1 for v_ in al.shape); even = lambda v: v[:max(1, v.shape[0] // 2 * 2), :max(1, v.shape[1] // 2 * 2)]; c4 = lambda v: (lambda v: (v[0::fy, 0::fx] + v[fy - 1::fy, 0::fx] + v[0::fy, fx - 1::fx] + v[fy - 1::fy, fx - 1::fx]) / 4)(even(v)); c, al = c4(c), c4(al)
    os.makedirs(OUT, exist_ok=True); open(f"{OUT}/{name}.rgba", "wb").write(np.array([w, h, n], "<i4").tobytes() + b"".join(blob)); return name
def twig(n):
    a, b = (cv2.imread(f"{C}/twigs/{n}_{s}.png", -1)[..., [2, 1, 0, 3]] / 255. for s in "an"); write(f"twig_{n}_a", a, True, .5); return write(f"twig_{n}_n", b, False)
BARK = {   # material: scan, mean colour (daylight photographs), contrast kept, metres per tile, normal strength
    "oak": ("Bark014", "6e6458", 1, 1.0), "smooth": ("bark_brown_01" if os.path.exists(f"{SRC}/ph/bark_brown_01") else "Bark006", "857a6a", .5, .9), "plane": ("bark_platanus", "a29a80", 1, 1.0), "gumbo": ("bark_platanus", "9c6446", .8, 1.1), "fig": ("Bark006", "8f887c", .6, 1.2), "slab": ("coral_gravel", "a8a298", .35, 1.2), "birch": ("Bark012", "cfc9bd", .55, .8), "birch_twig": ("Bark012", "5b4a40", .6, .5),
    "spruce": ("pine_bark", "6b5a4c", .9, 1.0), "larch": ("pine_bark", "7a624f", 1, 1.0), "pine": ("pine_bark", "86644b", 1.1, 1.3), "cypress": ("japanese_cedar_bark", "75685a", 1, 1.0), "sugi": ("japanese_cedar_bark", "7b5d49", 1, 1.0), "twig": ("Bark006", "574838", .5, .4),
    "palm_ring": ("palm_tree_bark", "a39c90", .8, 1.1), "palm_royal": ("palm_tree_bark", "bab5aa", .45, 1.6), "palm_date": ("palm_bark", "6f5c45", 1, .8), "palm_boot": ("palm_bark", "8a765c", .9, .6), "pit": ("forest_ground_04", "5d4c3b", 1, 1.0)}
def bark(k):
    i, hue, con, _ = BARK[k]; c = lin(cv2.resize(src(i, "Color"), (1024, 1024), interpolation=cv2.INTER_AREA)); t = lin(np.array([int(hue[j:j + 2], 16) for j in (0, 2, 4)]) / 255.); m = c.mean((0, 1)); c = t * np.exp(con * np.log(np.maximum(c, .003) / m).clip(-2.5, 2)); c *= t / c.mean((0, 1))
    n = cv2.resize(src(i, "NormalGL"), (1024, 1024), interpolation=cv2.INTER_AREA); r = src(i, "Roughness", True); r = cv2.resize(r, (1024, 1024)) if r is not None else np.full((1024, 1024), .85, np.float32); write(f"bark_{k}", np.dstack([srgb(np.clip(c, 0, 1)), r])); return write(f"bark_{k}_n", np.dstack([n, np.ones((1024, 1024))]), False)
GROUND = {  # layer: scan, mean colour in daylight, contrast kept, metres per tile. The order is the index in the texture array.
    "lawn": ("Grass004", "5f7c36", .9, 1.6), "lawn_dry": ("withered_grass", "a3925f", .8, 2.0), "soil": ("forest_ground_04", "77654c", .9, 1.8), "sand": ("coast_sand_01", "bfae8c", .7, 2.4), "beach": ("aerial_beach_01", "d2c3a4", 1, 6.0),
    "gravel": ("gravel_ground_01", "968c7b", .9, 2.0), "stones": ("Gravel022", "8b857b", .8, 1.2), "litter": ("forrest_sand_01", "705a45", .9, 2.0), "meadow": ("Grass001", "66763a", .8, 2.0), "moss": ("Moss002", "69732f", .9, 2.6), "heath": ("aerial_grass_rock", "77703c", .8, 9.0),
    "alpine": ("rocky_terrain_02", "727540", .8, 7.0), "rock_alps": ("rock_face_03", "8c877d", 1, 9.0), "rock_lime": ("marble_cliff_05", "b3a893", 1, 8.0), "rock_lava": ("dark_rock", "46413c", 1, 4.0), "rock_gneiss": ("Rock051", "7b7971", 1, 7.0), "scree": ("aerial_rocks_01", "8a857b", .8, 5.0),
    "strata": ("cliff_side", "8f7f6a", 1, 12.0), "snow": ("Snow010A", "e4e9f0", .8, 3.0), "snow_crust": ("Snow006", "d9dfe8", 1, 5.0)}
def ground(k):
    i, hue, con, _ = GROUND[k]; n = 1024; rs = lambda v: cv2.resize(v, (n, n), interpolation=cv2.INTER_AREA); c = lin(rs(src(i, "Color"))); t = lin(np.array([int(hue[j:j + 2], 16) for j in (0, 2, 4)]) / 255.); m = c.mean((0, 1)); low = cv2.GaussianBlur(c, (0, 0), 170, borderType=cv2.BORDER_WRAP) if False else m
    lum = c.mean(2, keepdims=True) / m.mean(); ch = c / np.maximum(c.mean(2, keepdims=True), 1e-4) * m.mean() / m; c = t * np.exp(con * np.log(np.clip(lum, .05, 8))) * np.clip(ch, .4, 2.5) ** .8; c *= t / c.mean((0, 1))
    h = src(i, "Displacement", True); h = rs(h) if h is not None else rs(src(i, "Color").mean(2)); lo, hi = np.percentile(h, [1, 99]); h = np.clip((h - lo) / (hi - lo + 1e-4), 0, 1); r = src(i, "Roughness", True); r = rs(r) if r is not None else np.full((n, n), .85, np.float32); nm = rs(src(i, "NormalGL")); ao = src(i, "AmbientOcclusion", True); ao = rs(ao) if ao is not None else np.clip(.55 + .6 * h, 0, 1)
    write(f"ground_{k}_a", np.dstack([srgb(np.clip(c, 0, 1)), h])); return write(f"ground_{k}_n", np.dstack([nm[..., 0], nm[..., 1], r, ao]), False)
def small():
    for n, i, hue in (("leaves", "ScatteredLeaves001", None), ("leaves2", "ScatteredLeaves007", None)):
        c, o = src(i, "Color"), src(i, "Opacity", True); write(f"litter_{n}", np.dstack([cv2.resize(c, (1024, 1024), interpolation=cv2.INTER_AREA), cv2.resize(o, (1024, 1024), interpolation=cv2.INTER_AREA)]), True, .5)
    return "small"
def imp(f):       # impostor atlas: object-space normal + occlusion are linear values that went through the picture's sRGB curve
    d = f"{C}/imp/"; a, n, o, s4, w4 = (cv2.imread(d + f + "_" + k + ".png", -1).astype(np.float32) / 255 for k in "anosw"); al = a[..., 3]; hs = lambda v: cv2.resize(v, None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA); m = hs(al); rgb = lambda v: v[..., 2::-1]
    un = lambda v, linear: hs((lin(rgb(v)) if linear else rgb(v)) * al[..., None]) / np.maximum(m, .004)[..., None]
    def fill(v):
        w = (m > .1).astype(np.float32); acc, ww = v * w[..., None], w.copy()
        for s_ in (1.5, 4, 12): b, bw = cv2.GaussianBlur(v * w[..., None], (0, 0), s_), cv2.GaussianBlur(w, (0, 0), s_); k = np.clip(1 - ww * 3, 0, 1); acc += b * k[..., None]; ww += bw * k
        return acc / np.maximum(ww, 1e-5)[..., None]
    c = fill(un(a, True)); nn = fill(un(n, True)); oo = fill(un(o, True))[..., :1]; nn = np.dstack([nn, oo]); write("imp_" + f + "_a", np.dstack([srgb(np.clip(c, 0, 1)), m]), True, .5); px = m.shape[1] // 16; write("imp_" + f + "_n", hs(nn) if px >= 256 else nn, False); op = np.dstack([fill(un(s4, True)), fill(un(w4, True))[..., :1]]); write("imp_" + f + "_s", hs(op) if px >= 256 else op, False)
    # outline of the plant over all views, as half widths of level bands from top to bottom: the card is cut to it, so that empty corners cost no pixels
    q = (m > .1).reshape(-1, px, 16, px).any((0, 2)); half = np.array([np.abs(np.nonzero(r)[0] + .5 - px / 2).max() / px + .015 if r.any() else 0. for r in q]); n = 32; h = [float(half[max(0, i * px // n - 2):(i + 1) * px // n + 2].max()) for i in range(n)]; B = [[i / n, (i + 1) / n, h[i]] for i in range(n)]
    while len(B) > 6: j = min(range(len(B) - 1), key=lambda i: (max(B[i][2], B[i + 1][2]) - B[i][2]) * (B[i][1] - B[i][0]) + (max(B[i][2], B[i + 1][2]) - B[i + 1][2]) * (B[i + 1][1] - B[i + 1][0])); B[j:j + 2] = [[B[j][0], B[j + 1][1], max(B[j][2], B[j + 1][2])]]
    return f, [[round(float(x), 4) for x in b] for b in B if b[2] > 0]
if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True); want = sys.argv[1:] or ["twigs", "bark", "ground", "small"]; jobs = []
    if "twigs" in want: jobs += [(twig, n) for n in json.load(open(f"{C}/twigs/twigs.json"))]
    if "bark" in want: jobs += [(bark, k) for k in BARK]
    if "ground" in want: jobs += [(ground, k) for k in GROUND]; json.dump({k: dict(i=n, tile=v[3]) for n, (k, v) in enumerate(GROUND.items())}, open(f"{OUT}/ground.json", "w"))
    if "imp" in want: J = json.load(open(f"{C}/imp/imp.json")); jobs += [(imp, f"{s_}_{v}") for s_ in J for v in range(4)]
    if "small" in want: jobs += [(small,)]
    with cf.ThreadPoolExecutor(4) as ex: R = [f.result() for f in [ex.submit(*j) for j in jobs]]; print(len(R), "textures")
    if "imp" in want:
        for f, b in (r for r in R if isinstance(r, tuple)): J[f[:-2]][int(f[-1])]["bands"] = b
        json.dump(J, open(f"{C}/imp/imp.json", "w"))
    json.dump({k: v[3] for k, v in BARK.items()}, open(f"{OUT}/bark_scale.json", "w"))
