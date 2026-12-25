"""Fetch the CC0 scans in assets.json and pack them for the shaders.  python3 -I Runtime/streets/fetch.py [--res 2k]
raw -> cache/streets/raw, packed PNG -> cache/streets/pack:  <set>_<nn>_ah.png  rgb = albedo (mean linear luminance 0.18, hue softened), a = height
                                                             <set>_<nn>_nra.png r,g = normal (OpenGL), b = roughness, a = occlusion;  road and pave also as .mip: the same with its own mipmaps
The shader multiplies by the regional albedo / 0.18, so every scan can stand for a dark or a pale road. Writes sources.json (sha256)."""
import argparse, concurrent.futures as cf, hashlib, io, json, os, urllib.request, zipfile
import numpy as np
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); OUT = os.path.join(ROOT, "cache", "streets")
RAW, PACK = os.path.join(OUT, "raw"), os.path.join(OUT, "pack")
PH = "https://api.polyhaven.com/"

def get(u):
    for i in range(4):
        try: return urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "streets-fetch/1.0"}), timeout=120).read()
        except Exception:
            if i == 3: raise

def save(rel, fn):
    p = os.path.realpath(os.path.join(RAW, rel)); assert p.startswith(os.path.realpath(RAW) + os.sep)
    if not os.path.exists(p):
        b = fn(); os.makedirs(os.path.dirname(p), exist_ok=True); open(p + ".part", "wb").write(b); os.replace(p + ".part", p)
    return p

def fetch(src, res):
    k, n = src.split(":"); d = {}
    man = os.path.join(RAW, n + ".json")
    if os.path.exists(man): return json.load(open(man))
    if k == "ph":
        F = json.loads(get(PH + "files/" + n))
        for m, names in {"color": ("Diffuse", "diffuse"), "normal": ("nor_gl",), "rough": ("Rough", "rough"), "ao": ("AO", "ao"), "height": ("Displacement", "displacement")}.items():
            key = next((x for x in names if x in F), None)
            if key: f = F[key][res]["jpg"]; d[m] = save(f"{n}/{m}.jpg", lambda: get(f["url"]))
        who, page = ", ".join(json.loads(get(PH + "info/" + n))["authors"]), "https://polyhaven.com/a/" + n
    else:
        z = zipfile.ZipFile(io.BytesIO(get(f"https://ambientcg.com/get?file={n}_{res.upper()}-JPG.zip")))
        for m, suf in {"color": "Color", "normal": "NormalGL", "rough": "Roughness", "ao": "AmbientOcclusion", "height": "Displacement", "alpha": "Opacity", "metal": "Metalness"}.items():
            f = next((x for x in z.namelist() if x.endswith(f"_{suf}.jpg")), None)
            if f: d[m] = save(f"{n}/{m}.jpg", lambda: z.read(f))
        who, page = "Lennart Demes", "https://ambientcg.com/view?id=" + n
    d["_"] = dict(author=who, page=page); json.dump(d, open(man, "w")); return d

def lin(a): return np.where(a <= .04045, a / 12.92, ((a + .055) / 1.055) ** 2.4)
def srgb(a): a = np.clip(a, 0, 1); return np.where(a <= .0031308, a * 12.92, 1.055 * a ** (1 / 2.4) - .055)
def grey(p, n): return np.asarray(Image.open(p).convert("L").resize((n, n), Image.LANCZOS), np.float32) / 255

def heal(size, n, *maps):
    """Patch the wide cracks of a scan with clean stone from elsewhere in the same tile, so that only the masks draw cracks (a crack inside a 3 m tile repeats)."""
    from scipy.ndimage import gaussian_filter as G, binary_dilation as D
    L = maps[0] @ np.array([.2126, .7152, .0722], np.float32); k = n / size; m = G(L, .006 * k, mode="wrap") < .66 * G(L, .15 * k, mode="wrap"); m = G(m.astype(np.float32), .012 * k, mode="wrap") > .16
    for step in range(12):
        if not m.any(): break
        best = min(((float((m & np.roll(m, q, (0, 1))).sum()), q) for q in [(int(n * a), int(n * b)) for a, b in np.random.default_rng(step).random((24, 2))]), key=lambda t: t[0])[1]
        w = np.clip(G(m.astype(np.float32), .010 * k, mode="wrap") * 2.4, 0, 1)[..., None]; maps = [x * (1 - w) + np.roll(x, best, (0, 1)) * w for x in maps]; m &= np.roll(m, best, (0, 1))
    return maps

def chain(b, ah, nra, slope=1 / 1.6):
    """Own mipmaps for the road set: colour averaged as light with a sharp filter, so the stones keep their contrast one level longer; normals that melt together make the surface rougher instead."""
    n = ah.shape[0]; c, h = lin(ah[..., :3].astype(np.float32)), ah[..., 3].astype(np.float32); half = lambda x, f=Image.LANCZOS: np.asarray(Image.fromarray(x.astype(np.float32), "F").resize((x.shape[1] // 2,) * 2, f), np.float32); each = lambda x, f=Image.LANCZOS: np.dstack([half(x[..., j], f) for j in range(x.shape[2])])
    xy = nra[..., :2].astype(np.float32) * 2 - 1; r = nra[..., 2].astype(np.float32); ao = nra[..., 3].astype(np.float32); sq = (xy ** 2).sum(-1); A, N = [], []; u8 = lambda x: (np.clip(x, 0, 1) * 255 + .5).astype(np.uint8).tobytes()
    while True:
        var = np.maximum(sq - (xy ** 2).sum(-1), 0) * slope ** 2; A.append(u8(np.dstack([srgb(c), h]))); N.append(u8(np.dstack([xy * .5 + .5, (r ** 4 + var) ** .25, ao])))
        if c.shape[0] == 1: break
        c, h, xy, r, ao, sq = np.maximum(each(c), 0), half(h), each(xy, Image.BOX), half(r, Image.BOX), half(ao, Image.BOX), half(sq, Image.BOX)
    open(b + "_ah.mip", "wb").write(b"".join(A)); open(b + "_nra.mip", "wb").write(b"".join(N))

def pack(sett, i, a, d, n, keep):
    c = lin(np.asarray(Image.open(d["color"]).convert("RGB").resize((n, n), Image.LANCZOS), np.float32) / 255)
    al = grey(d["alpha"], n) if "alpha" in d else None
    L = c @ np.array([.2126, .7152, .0722], np.float32); w = al if al is not None else np.ones_like(L); mean = float((L * w).sum() / w.sum())
    g = a.get("grey", .65 if sett in ("road", "macro") else 0); c = c * (1 - g) + L[..., None] * g
    c = c * (.18 / mean)
    if sett in ("road", "pave") and a.get("flat", .88 if sett == "road" else 0):   # keep the grain, drop blotches wider than about 15 cm: the shader adds its own large variation
        from scipy.ndimage import gaussian_filter as G
        lum = c @ np.array([.2126, .7152, .0722], np.float32); g = G(lum, a.get("keep", .028 if sett == "road" else .07) / a["size"] * n, mode="wrap"); c = c * ((.18 / np.maximum(g, .02)) ** a.get("flat", .88))[..., None]
    h = grey(d["height"], n) if "height" in d else L; lo, hi = np.percentile(h, [.5, 99.5]); h = np.clip((h - lo) / max(hi - lo, 1e-4), 0, 1)
    if al is not None: h = al
    nm = np.asarray(Image.open(d["normal"]).convert("RGB").resize((n, n), Image.LANCZOS), np.float32) / 255; r = grey(d["rough"], n); ao = grey(d["ao"], n) if "ao" in d else np.ones_like(r)
    if a.get("heal"): c, q = heal(a["size"], n, c, np.dstack([h, nm, r, ao])); h, nm, r, ao = q[..., 0], q[..., 1:4], q[..., 4], q[..., 5]; c = c * (.18 / float((c @ np.array([.2126, .7152, .0722], np.float32)).mean()))
    ah = np.dstack([srgb(c), h])
    b = os.path.join(PACK, f"{sett}_{i:02d}")
    Image.fromarray((ah * 255 + .5).astype(np.uint8), "RGBA").save(b + "_ah.png", compress_level=1)
    Image.fromarray((np.dstack([nm[..., 0], nm[..., 1], r, ao]) * 255 + .5).astype(np.uint8), "RGBA").save(b + "_nra.png", compress_level=1)
    if sett in ("road", "pave"): chain(b, ah, np.dstack([nm[..., 0], nm[..., 1], r, ao]), 1 / 1.6 if sett == "road" else .5)
    return dict(mean_albedo=round(mean, 4), rough=round(float(r.mean()), 3))

def model(n, res):
    F = json.loads(get(PH + "files/" + n))["gltf"]; g = F.get(res) or F["1k"]; g = g["gltf"]
    save(f"models/{n}/{n}.gltf", lambda: get(g["url"]))
    for rel, x in g["include"].items(): save(f"models/{n}/{rel}", lambda: get(x["url"]))
    return dict(author=", ".join(json.loads(get(PH + "info/" + n))["authors"]), page="https://polyhaven.com/a/" + n)

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--res", default="2k"); ap.add_argument("--only", default=""); ap.add_argument("--size", type=int, default=2048); A = ap.parse_args()
    os.makedirs(PACK, exist_ok=True); J = json.load(open(os.path.join(HERE, "assets.json"))); rows = {}
    jobs = [(s, i, a) for s in ("road", "pave", "macro", "decal") for i, a in enumerate(J[s])]
    def one(j):
        s, i, a = j; d = fetch(a["src"], A.res); st = pack(s, i, a, d, A.size if s != "decal" else 1024, 0)
        return f"{s}/{a['key']}", dict(src=a["src"], size_m=a["size"], **d["_"], **st, sha256=hashlib.sha256(open(d["color"], "rb").read()).hexdigest())
    with cf.ThreadPoolExecutor(4) as ex:
        for k, r in ex.map(one, [j for j in jobs if not A.only or j[0] in A.only.split(',')]): rows[k] = r; print(k, r["src"], r["mean_albedo"], r["rough"])
        for n, r in [] if A.only else zip(J["models"], ex.map(lambda n: model(n, "1k"), J["models"])): rows["model/" + n] = dict(src="phm:" + n, **r)
    sp = os.path.join(HERE, "sources.json"); rows = {**(json.load(open(sp)) if A.only else {}), **rows}
    json.dump(rows, open(sp, "w"), indent=1, sort_keys=True); print(len(rows), "sources")
