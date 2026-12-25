"""Fetch the CC0 photographs and scans the gold frame uses into cache/gold/ (never committed) and record them in sources.json.

python3 Benchmarks/gold/fetch.py hdri ID RES [exr|hdr]     Poly Haven panorama, e.g. hdri wide_street_01 16k
python3 Benchmarks/gold/fetch.py tex ID RES                Poly Haven texture set (diffuse, normal, roughness, displacement)
python3 Benchmarks/gold/fetch.py model ID RES              Poly Haven model (glTF)
python3 Benchmarks/gold/fetch.py all                       everything listed in sources.json, verified by sha256
"""
import hashlib, json, os, sys, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
OUT, SRC = os.path.join(ROOT, "cache", "gold"), os.path.join(HERE, "sources.json")
HOSTS = ("https://api.polyhaven.com/", "https://dl.polyhaven.org/")
TEX = {"d": ("Diffuse", "diffuse"), "n": ("nor_gl",), "r": ("Rough", "rough"), "h": ("Displacement", "displacement")}


def get(url):
    if not url.startswith(HOSTS):
        raise ValueError("unexpected host: " + url)
    for i in range(4):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "asset-fetch/1.0"}), timeout=600).read()
        except Exception:
            if i == 3:
                raise


def items(kind, aid, res, fmt="hdr"):
    F = json.loads(get(HOSTS[0] + "files/" + aid))
    if kind == "hdri":
        return [(f"hdris/{aid}_{res}.{fmt}", F["hdri"][res][fmt])]
    if kind == "model":
        g = F["gltf"][res]["gltf"]
        return [(f"models/{aid}/{aid}.gltf", g)] + [(f"models/{aid}/{rel}", x) for rel, x in g["include"].items()]
    out = []
    for m, names in TEX.items():
        key = next((n for n in names if n in F), None)
        if key:
            out.append((f"textures/{aid}_{res}_{m}.jpg", F[key][res]["jpg"]))
    return out


def fetch(kind, aid, res, fmt="hdr"):
    known = json.load(open(SRC)) if os.path.exists(SRC) else {}
    info = json.loads(get(HOSTS[0] + "info/" + aid))
    for rel, x in items(kind, aid, res, fmt):
        p = os.path.join(OUT, rel)
        if not (os.path.exists(p) and os.path.getsize(p) == x["size"]):
            os.makedirs(os.path.dirname(p), exist_ok=True)
            open(p, "wb").write(get(x["url"]))
        sha = hashlib.sha256(open(p, "rb").read()).hexdigest()
        old = known.get(rel)
        if old and old["sha256"] != sha:
            raise SystemExit(f"{rel}: checksum differs from sources.json")
        known[rel] = {"asset": aid, "kind": kind, "res": res, "fmt": fmt, "authors": sorted(info["authors"]), "licence": "CC0-1.0",
                      "page": "https://polyhaven.com/a/" + aid, "bytes": x["size"], "sha256": sha}
        print("ready", rel, round(x["size"] / 1e6, 1), "MB")
    json.dump(known, open(SRC, "w"), indent=1, sort_keys=True)


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[0] == "all":
        seen = set()
        for rel, v in json.load(open(SRC)).items():
            k = (v["kind"], v["asset"], v["res"], v.get("fmt", "hdr"))
            if k not in seen:
                seen.add(k); fetch(*k)
    else:
        fetch(*a)
