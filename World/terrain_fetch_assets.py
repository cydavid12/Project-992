"""Download and verify the CC0 Poly Haven textures used by terrain_mat.py.

Run with system python:  python3 World/terrain_fetch_assets.py
Files land in project-992/cache/terrain/ (gitignored). terrain_sources.json records provenance and the mean colour of
each map; on later runs every file is checked against the recorded sha256.
"""
import concurrent.futures as cf, hashlib, json, os, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, "..", "cache", "terrain")
SRC = os.path.join(HERE, "terrain_sources.json")
UA = {"User-Agent": "asset-fetch/1.0"}
TEX = ["forrest_ground_01", "aerial_grass_rock", "rock_face_03", "lichen_rock", "dark_rock", "marble_cliff_05",
       "rocks_ground_01", "aerial_rocks_01", "sand_01", "aerial_beach_01", "snow_02"]
KEYS = {"d": "Diffuse", "h": "Displacement"}


def get(url):
    for i in range(4):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=90).read()
        except Exception:
            if i == 3:
                raise


def jobs():
    for a in TEX:
        info, files = (json.loads(get(f"https://api.polyhaven.com/{q}/{a}")) for q in ("info", "files"))
        for m, k in KEYS.items():
            yield dict(asset=a, kind="texture", author=", ".join(info["authors"]), url=files[k]["2k"]["jpg"]["url"],
                       page="https://polyhaven.com/a/" + a, licence="CC0-1.0", size_m=round(info["dimensions"][0] / 1000, 3),
                       file=f"{a}_{m}.jpg")


def fetch(j):
    p = os.path.join(CACHE, j["file"])
    if not os.path.exists(p):
        os.makedirs(CACHE, exist_ok=True)
        with open(p + ".part", "wb") as f:
            f.write(get(j["url"]))
        os.replace(p + ".part", p)
    h = hashlib.sha256(open(p, "rb").read()).hexdigest()
    if j.get("sha256", h) != h:
        raise SystemExit("checksum mismatch: " + j["file"])
    j["sha256"] = h
    if "mean" not in j:                                     # linear mean, so that layers can be graded to any target colour
        import numpy as np
        from PIL import Image
        a = np.asarray(Image.open(p).convert("RGB"), np.float32) / 255
        if p.endswith("_d.jpg"):
            a = np.where(a <= .04045, a / 12.92, ((a + .055) / 1.055) ** 2.4)
        j["mean"] = [round(float(v), 4) for v in a.mean((0, 1))]
        j["std"] = round(float(a.mean(2).std()), 4)
    return j


if __name__ == "__main__":
    old = json.load(open(SRC))["assets"] if os.path.exists(SRC) else None
    with cf.ThreadPoolExecutor(6) as ex:
        out = list(ex.map(fetch, old or list(jobs())))
    json.dump({"assets": out}, open(SRC, "w"), indent=1)
    from PIL import Image                                    # lighter working copies: grey heights, half-size far scans
    for a in out:
        p = os.path.join(CACHE, a["file"]); im = Image.open(p)
        im.convert("L" if p.endswith("_h.jpg") else "RGB").resize((1024, 1024), Image.LANCZOS).save(p[:-4] + "_1k.png" if p.endswith("_h.jpg") else p[:-4] + "_1k.jpg", quality=94)
        if p.endswith("_h.jpg"):
            im.convert("L").save(p[:-4] + "_2k.png")
    print(len(out), "files verified")
