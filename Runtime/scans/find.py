"""Find new source objects.
find.py index                      build cache/scans/index (Objaverse CC0 / CC BY list, 708k objects; about 1 minute)
find.py q [-a] [-n 12] REGEX...    search names and tags; only photogrammetry unless -a
find.py sheet OUT.jpg UID...       contact sheet of the source pages' own pictures (uid prefix, ph:ID, acg:ID); prints the licence the page shows today
"""
import concurrent.futures as cf, gzip, io, json, os, re, sys
from common import *
SCAN = re.compile(r"photogram|photoscan|\bscan(ned|s)?\b|3d-?scan|realitycapture|reality-?scan|metashape|agisoft|polycam|zephyr|meshroom|trnio|kiri|laser-?scan|lidar", re.I)
OBJ = os.path.join(INDEX, "obja.jsonl")


def build():
    def job(i):
        d = json.loads(gzip.decompress(get(f"https://huggingface.co/datasets/allenai/objaverse/resolve/main/metadata/000-{i:03d}.json.gz"))); out = []
        for k, v in d.items():
            if v.get("license") not in ("by", "cc0"): continue
            g = (v.get("archives") or {}).get("glb") or {}
            out.append([k, v["name"], v["license"], v["user"]["username"], v["user"].get("displayName"), v["viewerUrl"], [t["name"] for t in v["tags"]],
                        [c["name"] for c in v["categories"]], v["faceCount"], g.get("size"), g.get("textureCount"), g.get("textureMaxResolution"), v["likeCount"], (v.get("description") or "")[:400]])
        return out
    os.makedirs(INDEX, exist_ok=True)
    with cf.ThreadPoolExecutor(8) as ex, open(OBJ + ".part", "w") as f:
        for o in ex.map(job, range(160)):
            f.writelines(json.dumps(r) + "\n" for r in o)
    os.replace(OBJ + ".part", OBJ); A = []
    for o in range(0, 20000, 250):
        d = json.loads(get(f"https://ambientcg.com/api/v2/full_json?limit=250&offset={o}&include=tagData,displayData,dimensionsData"))["foundAssets"]; A += d
        if len(d) < 250: break
    json.dump(A, open(os.path.join(INDEX, "ambientcg.json"), "w"))


def rows(scans_only=True):
    for l in open(OBJ):
        r = json.loads(l)
        if (r[10] or 0) > 0 and (r[9] or 0) < 1.5e8 and (not scans_only or SCAN.search(" ".join([r[1], r[13]] + r[6]))): yield r


def query(pats, n, every):
    R = list(rows(not every))
    for q in pats:
        p = re.compile(q, re.I); h = [r for r in R if p.search(r[1]) or any(p.fullmatch(t) for t in r[6])]
        h.sort(key=lambda r: (-bool(p.search(r[1])), -r[12])); print(f"## {q}: {len(h)}")
        for r in h[:n]: print(" ", r[0][:8], r[1][:44], "|", r[2], r[3][:14], f"{r[8] // 1000}k f, {(r[9] or 0) / 1e6:.0f} MB, tex {r[10]}x{r[11]}, likes {r[12]}")


def thumb(u):
    if u.startswith("ph:"): return cached(f"https://cdn.polyhaven.com/asset_img/thumbs/{u[3:]}.png?height=256", os.path.join(META, f"ph_{u[3:]}.png")), u[3:], "cc0"
    d = cached_json("https://api.sketchfab.com/v3/models/" + u, f"sf_{u}.json")
    im = min(d["thumbnails"]["images"], key=lambda i: abs(i["width"] - 256))
    return cached(im["url"], os.path.join(META, f"sf_{u}.jpg")), d["name"], (d.get("license") or {}).get("slug", "NONE")


def sheet(out, uids, W=250, H=160, cols=7):
    from PIL import Image, ImageDraw
    full = {}
    want = {u for u in uids if ":" not in u}
    if want:
        for l in open(OBJ):
            if l[2:10] in {w[:8] for w in want}: full[l[2:10]] = l[2:34]
    def one(u):
        try: return thumb(full.get(u[:8], u))
        except Exception as e: return None, str(e)[:40], "?"
    with cf.ThreadPoolExecutor(6) as ex: T = list(ex.map(one, uids))
    im = Image.new("RGB", (W * cols, (H + 26) * -(-len(uids) // cols)), "white"); d = ImageDraw.Draw(im)
    for i, (u, (p, name, lic)) in enumerate(zip(uids, T)):
        x, y = i % cols * W, i // cols * (H + 26)
        if p:
            t = Image.open(p).convert("RGBA"); t.thumbnail((W - 4, H)); im.paste(t, (x, y), t)
        d.text((x + 2, y + H), f"{u[:11]} {lic}\n{name[:38].encode('ascii', 'replace').decode()}", fill="red" if lic not in ("by", "cc0") else "black")
    im.save(out, quality=85)


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a: sys.exit(__doc__)
    if a[0] == "index": build()
    elif a[0] == "q":
        a = a[1:]; ev = "-a" in a; n = 12
        if ev: a.remove("-a")
        if "-n" in a: i = a.index("-n"); n = int(a[i + 1]); del a[i:i + 2]
        query(a, n, ev)
    elif a[0] == "sheet": sheet(a[1], a[2:])
