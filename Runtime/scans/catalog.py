"""catalog.py find [WORDS...] [--kind K] [--place P] [--max-size M]   search the library (also imported by build.py catalog)"""
import csv, json, os, sys
from common import HERE, ROOT
CAT, CSV = os.path.join(HERE, "catalog.json"), os.path.join(ROOT, "Runtime", "ASSETS.csv")
HEAD = ["id", "track", "source", "creator", "licence", "attribution", "changes", "texture_px", "triangles", "lods", "size_mb"]


def reviews():
    p = os.path.join(HERE, "review.tsv"); return {c[0]: (c[1], c[2] if len(c) > 2 else "") for c in (l.rstrip("\n").split("\t") for l in open(p)) if len(c) > 1 and c[0][0] != "#"} if os.path.exists(p) else {}


def write(P, OUT, RAW, attribution):
    old = {e["id"]: e for e in json.load(open(CAT))["assets"]} if os.path.exists(CAT) else {}; R = reviews(); E = {i: e for i, e in old.items() if e.get("type") == "surface" or (R.get(i, ("",))[0] == "yes" and i in P)}
    for i, p in P.items():
        rp, sp = f"{OUT}/{i}/report.json", f"{RAW}/{i}/source.json"
        if R.get(i, ("",))[0] != "yes" or not os.path.exists(rp): continue
        r, s = json.load(open(rp)), json.load(open(sp))
        E[i] = dict(id=i, type="object", made="modelled" if p["source"][:4] == "abo:" or p.get("modelled") else "scan" if p["source"][:3] in ("sf:", "gso", "si:") else "scan-based or modelled (Poly Haven)", kind=p["kind"], tags=p["tags"], places=p["places"], size_m=r["size"], triangles=r["tris"], texture_px=r["tex"], texture_far_px=r["tex_far"], texels_per_m=r["texels_per_m"], collision_hulls=r["hulls"], mb=r["glb_mb"],
                    open_back=bool(p.get("open") or p.get("wall")), scale="estimated" if p["dim"][0] != "unit" else "as authored", licence=s["licence"], author=s["author"], source=s["page"], raw_sha256=s["sha256"], attribution=attribution(p, s), note=R[i][1], checks=r["flags"])
    A = sorted(E.values(), key=lambda e: (e["type"], e["kind"], e["id"]))
    open(CAT, "w").write('{"note": "Files: cache/scans/out/<id>/ (objects) and cache/scans/surfaces/<id>/ ; see API.md. size_m is x, y (up), z.",\n"assets": [\n' + ",\n".join(json.dumps(e, ensure_ascii=False) for e in A) + "\n]}\n")
    rows = [r for r in csv.DictReader(open(CSV)) if r.get("track") != "scans"] if os.path.exists(CSV) else []; head = list(rows[0]) if rows else HEAD
    M = dict(source="source", creator="author", licence="licence", attribution="attribution", texture_px="texture_px", size_mb="mb")
    with open(CSV, "w", newline="") as f:
        w = csv.DictWriter(f, head, extrasaction="ignore", restval=""); w.writeheader(); w.writerows(rows)
        for e in A:
            w.writerow(dict(id=e["id"], track="scans", changes="cleaned, rescaled, reduced, re-textured, compressed" if e["type"] == "object" else "packed, resized, compressed", triangles="/".join(map(str, e.get("triangles", []))), lods=len(e.get("triangles", [])) or "", **{k: e.get(v, "") for k, v in M.items()}))
    print(len(A), "assets in the catalogue;", sum(e["type"] == "object" for e in A), "objects")


def main(a):
    o = {}
    for k in ("--kind", "--place", "--max-size"):
        if k in a: i = a.index(k); o[k] = a[i + 1]; del a[i:i + 2]
    for e in json.load(open(CAT))["assets"]:
        t = " ".join([e["id"], e["kind"]] + e["tags"]).lower()
        if all(w.lower() in t for w in a) and o.get("--kind", e["kind"]) == e["kind"] and (o.get("--place") in (None, *e["places"]) or "all" in e["places"]) and max(e["size_m"]) <= float(o.get("--max-size", 1e9)):
            print(f"{e['id']:26}{e['kind']:11}{' x '.join(f'{v:g}' for v in e['size_m']):24}{'/'.join(map(str, e.get('triangles', []))):24}{e['texture_px']:5} px  {e['licence']:10} {' '.join(e['tags'])}")


if __name__ == "__main__":
    if sys.argv[1:2] == ["ids"]:  # ids object|surface PLACE|all
        print(*[e["id"] for e in json.load(open(CAT))["assets"] if e["type"] == sys.argv[2] and (sys.argv[3] in ("all", *e["places"]) or "all" in e["places"])]); sys.exit()
    main(sys.argv[2:]) if sys.argv[1:2] == ["find"] else sys.exit(__doc__)
