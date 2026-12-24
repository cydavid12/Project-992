"""Download and verify the shared CC0 Poly Haven assets listed in World/assets.json.

python3 Tools/fetch_polyhaven.py [--use LOCATION] [--res 2k] [--max-mb 150]
Files: cache/polyhaven/{models/ID/ID.gltf, textures/ID_{d,n,r}.jpg, hdris/ID.hdr}. World/assets_sources.json records author, page,
licence and sha256; later runs check against it. An asset over --max-mb is skipped and reported, not hidden.
"""
import argparse, concurrent.futures as cf, hashlib, json, os, sys, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT, SRC = os.path.join(ROOT, "cache", "polyhaven"), os.path.join(ROOT, "World", "assets_sources.json")
HOSTS = ("https://api.polyhaven.com/", "https://dl.polyhaven.org/")
MAPS = {"d": ("Diffuse", "diffuse"), "n": ("nor_gl",), "r": ("Rough", "rough")}


def get(url):
    if not url.startswith(HOSTS):
        raise ValueError("unexpected host: " + url)
    for i in range(4):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "asset-fetch/1.0"}), timeout=120).read()
        except Exception:
            if i == 3:
                raise


def files_for(kind, aid, res):
    F = json.loads(get(HOSTS[0] + "files/" + aid))
    pick = lambda d: d.get(res) or d.get("2k") or d.get("1k") or next(iter(d.values()))
    if kind == "models":
        g = pick(F["gltf"])["gltf"]
        return [(f"models/{aid}/{aid}.gltf", g)] + [(f"models/{aid}/{rel}", x) for rel, x in g["include"].items()]
    if kind == "hdris":
        return [(f"hdris/{aid}.hdr", pick(F["hdri"])["hdr"])]
    out = []
    for m, names in MAPS.items():
        key = next((n for n in names if n in F), None)
        if key is None:
            raise KeyError(f"no {names[0]} map")
        out.append((f"textures/{aid}_{m}.jpg", pick(F[key])["jpg"]))
    return out


def fetch(kind, aid, res, cap, known):
    items = files_for(kind, aid, res)
    size = sum(x["size"] for _, x in items) / 1e6
    if size > cap:
        return kind, aid, None, f"skipped: {size:.0f} MB is over the cap"
    author = ", ".join(json.loads(get(HOSTS[0] + "info/" + aid))["authors"])
    rows = {}
    for rel, x in items:
        p = os.path.realpath(os.path.join(OUT, rel))
        if not p.startswith(os.path.realpath(OUT) + os.sep):
            raise ValueError("path leaves the cache: " + rel)
        if not os.path.exists(p):
            data = get(x["url"])
            if hashlib.md5(data).hexdigest() != x["md5"]:
                raise ValueError("md5 mismatch: " + rel)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            open(p + ".part", "wb").write(data); os.replace(p + ".part", p)
        sha = hashlib.sha256(open(p, "rb").read()).hexdigest()
        if known.get(rel, {}).get("sha256", sha) != sha:
            raise ValueError("sha256 differs from the record: " + rel)
        rows[rel] = dict(asset=aid, author=author, page="https://polyhaven.com/a/" + aid, licence="CC0-1.0", sha256=sha)
    return kind, aid, rows, f"{size:.1f} MB"


def main():
    a = argparse.ArgumentParser(); a.add_argument("--use"); a.add_argument("--res", default="2k"); a.add_argument("--max-mb", type=float, default=150)
    a = a.parse_args()
    cat = json.load(open(os.path.join(ROOT, "World", "assets.json")))
    known = json.load(open(SRC)) if os.path.exists(SRC) else {}
    jobs = [(k, i) for k in ("models", "textures", "hdris") for i, u in cat[k].items() if not a.use or a.use in u.split() or u == "all"]
    bad = 0
    with cf.ThreadPoolExecutor(4) as ex:
        fs = {ex.submit(fetch, k, i, a.res, a.max_mb, known): (k, i) for k, i in jobs}
        for f in cf.as_completed(fs):
            try:
                k, i, rows, msg = f.result(); known.update(rows or {}); bad += rows is None
            except Exception as e:
                (k, i), msg = fs[f], "FAILED: " + str(e); bad += 1
            print(k, i, msg)
    json.dump(dict(sorted(known.items())), open(SRC, "w"), indent=0)
    print(f"{len(jobs) - bad} of {len(jobs)} assets ready")
    sys.exit(bool(bad))


if __name__ == "__main__":
    main()
