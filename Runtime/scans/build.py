"""Scan library builder. Everything lands in cache/scans/out/<id>/ and can be rebuilt on any machine from picks.tsv.
build.py setup                 tools: Blender at /opt/blender, Python packages in /opt/scanpy, KTX2 encoder in cache/scans/node
build.py make [-j 3] [ID...]   fetch, bake, pack, preview (skips finished assets; --force rebuilds; --from bake|pack|view)
build.py sheet OUT.jpg [ID...] contact sheet of finished previews
build.py catalog               writes catalog.json and the rows in Runtime/ASSETS.csv (only assets with a yes in review.tsv)
"""
import threading, concurrent.futures as cf, csv, glob, gzip, json, os, re, subprocess, sys, time
from common import *
NODE, SITE = os.path.join(CACHE, "node"), None
# kind: triangles in LOD0, plausible largest side in metres, default roughness
KIND = dict(meter=(7000, .8, 2, .5), signal=(9000, .4, 4, .5), parasol=(9000, 1.5, 5, .8), bollard=(4000, .4, 1.5, .85), hydrant=(9000, .5, 1.3, .6), bin=(9000, .4, 1.6, .7), dumpster=(12000, 1.2, 7.5, .75), trashbag=(6000, .3, 1.3, .4), trashpile=(20000, 1, 6, .75), bench=(14000, .9, 4, .75), bicycle=(24000, 1.1, 2.6, .5),
            scooter=(24000, 1.3, 2.3, .4), planter=(12000, .3, 3, .9), pot=(9000, .1, 1, .85), cone=(4000, .3, 1.1, .6), cabinet=(8000, .4, 2.6, .6), wallbox=(5000, .15, 1.4, .6), wallpart=(22000, .5, 9, .85), mailbox=(9000, .4, 2, .55),
            aircon=(9000, .4, 2, .55), ground=(20000, 1, 14, .92), manhole=(7000, .4, 2, .6), barrier=(7000, .8, 5, .9), sign=(6000, .3, 4, .7), trunk=(14000, .4, 12, .95), small=(4000, .02, .8, .7), plant=(18000, .1, 6, .7), furniture=(12000, .3, 4, .6),
            driftwood=(16000, .3, 14, .9), pallet=(12000, .5, 2.5, .9), box=(5000, .15, 1.6, .85), tyre=(8000, .4, 1.3, .8), payphone=(9000, .3, 2.6, .5), rock=(12000, .2, 12, .92), cliff=(32000, 2, 90, .93), statue=(24000, .3, 14, .8), food=(3500, .02, .7, .55),
            goods=(4000, .03, 1.2, .5), door=(16000, 1.2, 8, .75), facade=(34000, 2, 40, .85), wall=(20000, .8, 20, .92), boat=(28000, 1.2, 30, .6), machine=(26000, .4, 14, .65), lamp=(9000, .2, 12, .5), tree=(34000, 1, 25, .92), litter=(2500, .03, .8, .7), landmark=(60000, 3, 200, .88))


def picks():
    P = {}
    for l in open(os.path.join(HERE, "picks.tsv")):
        if l.strip() and l[0] != "#":
            c = l.rstrip("\n").split("\t"); ax, m = c[3].split(); P[c[0]] = dict(id=c[0], source=c[1], kind=c[2], dim=[ax, float(m)], places=c[4].split(), tags=c[5].split(), **(json.loads(c[6]) if len(c) > 6 and c[6] else {}))
    return P


_full, _lk = {}, threading.Lock()


def full(prefix):
    if len(prefix) == 32: return prefix
    with _lk:
      if not _full:
          for l in open(os.path.join(INDEX, "obja.jsonl")): _full.setdefault(l[2:10], []).append(l[2:34])
    h = [u for u in _full.get(prefix[:8], []) if u.startswith(prefix)]
    if len(h) != 1: raise ValueError(f"{prefix}: {len(h)} matches")
    return h[0]


_paths = {}


def fetch(p):
    """Download the raw model; returns raw path and licence facts. The licence is read again from the source page."""
    k, i = p["source"].split(":", 1); d = os.path.join(RAW, p["id"]); os.makedirs(d, exist_ok=True); rec = os.path.join(d, "source.json")
    if os.path.exists(rec): return json.load(open(rec))
    if k == "sf":
        u = full(i); s = cached_json("https://api.sketchfab.com/v3/models/" + u, f"sf_{u}.json"); lic = (s.get("license") or {}).get("slug")
        if lic not in ("by", "cc0"): raise ValueError(f"the source page now shows licence {lic}")
        with _lk:
          if not _paths: _paths.update(json.loads(gzip.open(cached("https://huggingface.co/datasets/allenai/objaverse/resolve/main/object-paths.json.gz", os.path.join(INDEX, "object-paths.json.gz"))).read()))
        raw = cached("https://huggingface.co/datasets/allenai/objaverse/resolve/main/" + _paths[u], os.path.join(d, "raw.glb"))
        r = dict(raw=raw, title=s["name"], author=s["user"].get("displayName") or s["user"]["username"], page=s["viewerUrl"], licence="CC-BY-4.0" if lic == "by" else "CC0-1.0")
    elif k == "ph":
        F = cached_json("https://api.polyhaven.com/files/" + i, f"phf_{i}.json"); I = cached_json("https://api.polyhaven.com/info/" + i, f"phi_{i}.json"); g = (F["gltf"].get("2k") or F["gltf"]["1k"])["gltf"]
        raw = cached(g["url"], inside(d, i + ".gltf"))
        for rel, x in g["include"].items():
            q = cached(x["url"], inside(d, rel))
            if hashlib.md5(open(q, "rb").read()).hexdigest() != x["md5"]: raise ValueError("md5 mismatch " + rel)
        r = dict(raw=raw, title=I["name"], author=", ".join(I["authors"]), page="https://polyhaven.com/a/" + i, licence="CC0-1.0")
    elif k == "si":  # Smithsonian Open Access, CC0: document path
        r = dict(raw=cached("https://3d-api.si.edu/content/document/" + i, os.path.join(d, "raw.glb")), title=p.get("title", p["id"]), author="Smithsonian Institution", page="https://3d.si.edu/object/3d/" + i.split("/")[0].replace("3d_package:", ""), licence="CC0-1.0")
    elif k == "gso":
        import io, zipfile
        s = cached_json(f"https://fuel.gazebosim.org/1.0/GoogleResearch/models/{i}", f"gso_{i}.json")
        if "Attribution 4.0" not in s["license_name"]: raise ValueError("licence " + s["license_name"])
        z = zipfile.ZipFile(io.BytesIO(open(cached(f"https://fuel.gazebosim.org/1.0/GoogleResearch/models/{i}.zip", os.path.join(d, "a.zip")), "rb").read()))
        for m in z.namelist():
            if m.endswith((".obj", ".mtl", ".png", ".jpg")): open(os.path.join(d, os.path.basename(m)), "wb").write(z.read(m))
        r = dict(raw=os.path.join(d, "model.obj"), title=i.replace("_", " "), author="Google Research (Google Scanned Objects)", page=f"https://app.gazebosim.org/GoogleResearch/fuel/models/{i}", licence="CC-BY-4.0")
    elif k == "abo":  # Amazon Berkeley Objects, CC BY 4.0: artist-made product models with real sizes (not scans)
        raw = cached("https://amazon-berkeley-objects.s3.amazonaws.com/3dmodels/original/" + i, os.path.join(d, "raw.glb"))
        r = dict(raw=raw, title="Amazon Berkeley Objects " + i.split("/")[1][:-4], author="Amazon.com (data and 3D models); dataset built by Matthieu Guillaumin, Thomas Dideriksen, Kenan Deng, Himanshu Arora (Amazon.com), Jasmine Collins and Jitendra Malik (UC Berkeley)", page="https://amazon-berkeley-objects.s3.amazonaws.com/index.html", licence="CC-BY-4.0")
    else: raise ValueError("unknown source " + k)
    r["sha256"] = sha(r["raw"]); r["checked"] = time.strftime("%Y-%m-%d"); json.dump(r, open(rec, "w"), indent=1); return r


def attribution(p, s):
    if s["licence"] == "CC0-1.0": return f"\"{s['title']}\" by {s['author']}, CC0 1.0, {s['page']}"
    return f"\"{s['title']}\" by {s['author']}, {s['page']}, licensed under CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/); simplified, rescaled and re-textured"


def make(p, start, force):
    t0 = time.time(); o = os.path.join(OUT, p["id"]); done = os.path.join(o, "preview.jpg")
    if os.path.exists(done) and not force: return p["id"], "ready", None
    try:
        s = fetch(p); os.makedirs(o, exist_ok=True); tris, lo, hi, ro = KIND[p["kind"]]; site = glob.glob("/opt/scanpy/lib/python3*/site-packages")[0]
        j = dict(tris=tris, range=[lo, hi]) | {k: v for k, v in p.items() if k not in ("tags", "places")} | dict(raw=s["raw"], out=o, site=site, node=NODE, attribution=attribution(p, s))
        jp = o + "/job.json"; json.dump(j | {"rough_default": ro}, open(jp, "w"))
        steps = [("bake", [os.path.join(ROOT, "Tools/bl"), "light", HERE + "/bake_bl.py", "--", jp]), ("pack", ["/opt/scanpy/bin/python", HERE + "/pack.py", jp]), ("view", [os.path.join(ROOT, "Tools/bl"), "light", HERE + "/view_bl.py", "--", jp]), ("finish", ["/opt/scanpy/bin/python", HERE + "/finish.py", NODE, o])]
        if p.get("leaf"): steps = [("bake", [os.path.join(ROOT, "Tools/bl"), "light", HERE + "/leaf_bl.py", "--", jp]), ("pack", ["node", HERE + "/leaf_pack.mjs", NODE, o + "/leaf_src.glb", f"{o}/{p['id']}.glb", attribution(p, s)]), ("finish", steps[-1][1])]
        for n, c in steps[[x[0] for x in steps].index(start):]:
            r = subprocess.run(c, capture_output=True, text=True, timeout=1500)
            open(f"{o}/{n}.log", "w").write(r.stdout + r.stderr)
            if r.returncode: return p["id"], f"FAILED in {n}: " + " | ".join((r.stderr or r.stdout).strip().splitlines()[-3:])[:300], None
        R = json.load(open(o + "/report.json")); R["glb_mb"] = round(os.path.getsize(f"{o}/{p['id']}.glb") / 1e6, 2); R["back"] = json.load(open(o + "/imp.json"))["back"]
        R["flags"] = [f for f in R["flags"] if not f.startswith("holes")] + ([f"holes: {R['back']:.1%} of visible pixels show the inside"] if R["back"] > .015 and not p.get("open") else []); json.dump(R, open(o + "/report.json", "w"), indent=1); return p["id"], f"{time.time() - t0:.0f} s, {R['size']} m, {R['tris']}, {R['tex']} px, {R['texels_per_m']}/m, {R['glb_mb']} MB, flags {R['flags']}", None
    except Exception as e:
        return p["id"], f"FAILED: {type(e).__name__} {e}"[:300], None




def sheet(out, ids, cols=2):
    from PIL import Image, ImageDraw
    ids = [i for i in ids if os.path.exists(f"{OUT}/{i}/preview.jpg")]; W, H = 790, 300; im = Image.new("RGB", (W * cols, (H + 14) * -(-len(ids) // cols)), "white"); d = ImageDraw.Draw(im)
    for n, i in enumerate(ids):
        R = json.load(open(f"{OUT}/{i}/report.json")); x, y = n % cols * W, n // cols * (H + 14); im.paste(Image.open(f"{OUT}/{i}/preview.jpg").resize((W - 4, H)), (x, y)); d.text((x + 2, y + H + 1), f"{i}  {R['size']} m  {R['tris']}  {R['texels_per_m']}/m  {'; '.join(R['flags'])}", fill="black")
    im.save(out, quality=86)


if __name__ == "__main__":
    a = sys.argv[1:]; P = picks(); cmd = a.pop(0) if a else ""
    if cmd == "setup":
        subprocess.run(["bash", HERE + "/setup.sh", NODE], check=True)
    elif cmd == "make":
        force = "--force" in a; start = "bake"; n = 3
        if force: a.remove("--force")
        if "--from" in a: i = a.index("--from"); start = a[i + 1]; force = start != "finish"; del a[i:i + 2]
        if "-j" in a: i = a.index("-j"); n = int(a[i + 1]); del a[i:i + 2]
        sel = [p for k, p in P.items() if not a or any(re.fullmatch(x, k) for x in a)]; bad = 0
        with cf.ThreadPoolExecutor(n) as ex:
            for f in cf.as_completed([ex.submit(make, p, start, force) for p in sel]):
                i, msg, _ = f.result(); bad += "FAILED" in msg; print(i, msg, flush=True)
        print(f"{len(sel) - bad} of {len(sel)} ready"); sys.exit(bool(bad))
    elif cmd == "sheet": sheet(a[0], a[1:] or list(P))
    elif cmd == "catalog":
        import catalog; catalog.write(P, OUT, RAW, attribution)
    else: sys.exit(__doc__)
