"""Scanned CC0 stone, brick and ironwork of Nocturne (Poly Haven): python3 Locations/nocturne/fetch_assets.py
Files go to cache/nocturne/ (ignored by git); sources.json pins address and sha256, and every run checks all files."""
import concurrent.futures as cf, hashlib, json, os, sys, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__)); CACHE = os.path.join(HERE, "..", "..", "cache", "nocturne"); SRC = os.path.join(HERE, "sources.json")
WANT = {"medieval_blocks_03": "2k", "church_bricks_03": "1k", "rusty_metal_04": "2k", "cobblestone_floor_08": "1k", "precast_stone_paving": "1k", "roof_slates_02": "1k"}
KEYS = {"d": "Diffuse", "n": "nor_gl", "r": "Rough"}


def get(url):
    for i in range(4):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "asset-fetch/1.0"}), timeout=60).read()
        except OSError:
            if i == 3: raise


def plan(a):
    info, files = (json.loads(get(f"https://api.polyhaven.com/{k}/{a}")) for k in ("info", "files"))
    return [dict(file=f"{a}_{m}.jpg", url=files[k][WANT[a]]["jpg"]["url"], page="https://polyhaven.com/a/" + a, author=", ".join(info["authors"]), licence="CC0-1.0") for m, k in KEYS.items()]


def fetch(j):
    p = os.path.join(CACHE, j["file"])
    if os.path.exists(p):
        with open(p, "rb") as f: b = f.read()
        if j.get("sha256") == hashlib.sha256(b).hexdigest(): return j
    b = get(j["url"]); h = hashlib.sha256(b).hexdigest()
    if j.get("sha256") not in (None, h): raise SystemExit("checksum mismatch: " + j["file"])
    with open(p + ".part", "wb") as f: f.write(b)
    os.replace(p + ".part", p); return dict(j, sha256=h, size=len(b))


if __name__ == "__main__":
    os.makedirs(CACHE, exist_ok=True)
    with cf.ThreadPoolExecutor(6) as ex:
        if os.path.exists(SRC):
            with open(SRC) as f: jobs = json.load(f)
        else: jobs = [j for r in ex.map(plan, WANT) for j in r]
        done = list(ex.map(fetch, jobs))
    if not os.path.exists(SRC):
        with open(SRC, "w") as f: json.dump(done, f, indent=1)
    print(len(done), "of", len(done), "Nocturne textures ready,", round(sum(j["size"] for j in done) / 1e6, 1), "MB")
