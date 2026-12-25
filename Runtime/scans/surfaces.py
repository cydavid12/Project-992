"""Scanned tileable surfaces and decals. surfaces.py make [-j 2] | sheet OUT.jpg | catalog
Files: cache/scans/surfaces/<id>/{albedo,normal,orm,height}.ktx2 (+ .png). orm = AO, roughness, metal. Normals are OpenGL style (Y up). Decals carry opacity in albedo alpha."""
import concurrent.futures as cf, io, json, os, re, subprocess, sys, zipfile
import numpy as np
from PIL import Image, ImageDraw
from common import *
SUR = os.path.join(CACHE, "surfaces"); PX = 2048


def picks():
    for l in open(HERE + "/surfaces.tsv"):
        if l.strip() and l[0] != "#": c = l.rstrip("\n").split("\t"); yield dict(source=c[0], id=c[0].split(":")[1].lower() if c[0][:2] == "ph" else "acg_" + c[0][4:].lower(), kind=c[1], places=c[2].split(), tags=c[3].split(), **(json.loads(c[4]) if len(c) > 4 else {}))


ACG = {}


def fetch(p):
    k, i = p["source"].split(":"); d = os.path.join(RAW, "surf_" + p["id"])
    if k == "ph":
        F, I = cached_json("https://api.polyhaven.com/files/" + i, f"phf_{i}.json"), cached_json("https://api.polyhaven.com/info/" + i, f"phi_{i}.json"); g = lambda n: cached((F[n].get("2k") or F[n]["1k"])["jpg"]["url"], f"{d}/{n}.jpg") if n in F else None
        m = dict(albedo=g("Diffuse") or g("diffuse"), normal=g("nor_gl"), arm=g("arm"), rough=g("Rough"), ao=g("AO"), height=g("Displacement")); dm = [x / 1000 for x in I["dimensions"][:2]]
        return m, dict(title=I["name"], author=", ".join(I["authors"]), source="https://polyhaven.com/a/" + i, licence="CC0-1.0"), dm
    if not ACG: ACG.update({a["assetId"]: a for a in json.load(open(INDEX + "/ambientcg.json"))})
    a = ACG[i]; z = cached(f"https://ambientcg.com/get?file={i}_2K-JPG.zip" if not p.get("png") else f"https://ambientcg.com/get?file={i}_2K-PNG.zip", d + "/a.zip"); Z = zipfile.ZipFile(z); m = {}
    for n in Z.namelist():
        for k_, s in dict(albedo="_Color", normal="_NormalGL", rough="_Roughness", ao="_AmbientOcclusion", metal="_Metalness", height="_Displacement", alpha="_Opacity").items():
            if re.search(s + r"\.(jpg|png)$", n): q = inside(d, os.path.basename(n)); open(q, "wb").write(Z.read(n)); m[k_] = q
    dm = p.get("size") or [a["dimensionX"] / 100, a["dimensionY"] / 100]
    return m, dict(title=a["displayName"], author="ambientCG (Lennart Demes)", source="https://ambientcg.com/a/" + i, licence="CC0-1.0"), dm


def make(p):
    o = os.path.join(SUR, p["id"]); rj = o + "/surface.json"
    if os.path.exists(rj): return p["id"] + " ready"
    try:
        m, s, dm = fetch(p); os.makedirs(o, exist_ok=True); L = lambda q, mode, z=PX: np.asarray(Image.open(q).convert(mode).resize((z, z * H // W), Image.LANCZOS))
        W, H = Image.open(m["albedo"]).size; al = L(m["albedo"], "RGB"); nm = L(m["normal"], "RGB"); h = PX // 2; one = np.full((h * H // W, h), 255, np.uint8)
        if m.get("arm"): orm = L(m["arm"], "RGB", h)
        else: orm = np.dstack([L(m["ao"], "L", h) if m.get("ao") else one, L(m["rough"], "L", h) if m.get("rough") else one * .8, L(m["metal"], "L", h) if m.get("metal") else one * 0]).astype(np.uint8)
        im = Image.fromarray(al)
        if m.get("alpha"): im.putalpha(Image.fromarray(L(m["alpha"], "L")))
        im.save(o + "/albedo.png"); Image.fromarray(nm).save(o + "/normal.png"); Image.fromarray(orm).save(o + "/orm.png"); jobs = [("albedo", "srgb"), ("normal", "normal"), ("orm", "linear")]
        if m.get("height"): Image.fromarray(L(m["height"], "L", h)).save(o + "/height.png"); jobs.append(("height", "linear"))
        subprocess.run(["node", HERE + "/encode.mjs", CACHE + "/node"] + sum([[f"{o}/{a}.png", f"{o}/{a}.ktx2", k] for a, k in jobs], []), check=True, stdout=subprocess.DEVNULL)
        f = al.astype(np.float32) / 255; g = lambda a, b: float(np.abs(a - b).mean()); inner = (g(f[:, 100], f[:, 101]) + g(f[100], f[101])) / 2 + 1e-4; seam = (g(f[:, 0], f[:, -1]) + g(f[0], f[-1])) / 2 / inner; ml = float((f @ np.float32([.2126, .7152, .0722])).mean()); fl = []
        if seam > 2.5 and not m.get("alpha"): fl.append(f"tile edge step {seam:.1f}x")
        if not .03 < ml < .85: fl.append(f"albedo mean {ml:.2f}")
        if min(dm) <= 0: fl.append("real size not stated by the source")
        # preview: 2 x 2 tiles in raking light
        n = nm[::4, ::4].astype(np.float32) / 127.5 - 1; n /= np.linalg.norm(n, axis=2, keepdims=True) + 1e-6; sh = np.clip(n @ np.float32([-.55, .45, .7]), 0, 1)[..., None] * 1.05 + .22; q = np.clip((f[::4, ::4] ** 2.2 * sh) ** (1 / 2.2), 0, 1)
        if m.get("alpha"): al_ = L(m["alpha"], "L")[::4, ::4, None] / 255.; q = q * al_ + .42 * (1 - al_)
        else: q = np.tile(q, (2, 2, 1))[::2, ::2]
        Image.fromarray((q * 255).astype(np.uint8)).save(o + "/preview.jpg", quality=90)
        mb = sum(os.path.getsize(f"{o}/{a}.ktx2") for a, _ in jobs) / 1e6
        json.dump(dict(id=p["id"], type="surface", kind=p["kind"], tags=p["tags"], places=p["places"], size_m=[round(x, 3) for x in dm], texture_px=PX, texels_per_m=round(PX / dm[0]) if dm[0] > 0 else 0, mb=round(mb, 2), decal=bool(m.get("alpha")), height=bool(m.get("height")), **s, attribution=f"\"{s['title']}\" by {s['author']}, CC0 1.0, {s['source']}", scale="estimated" if p.get("size") else "stated by the source", checks=fl), open(rj, "w"), indent=1)
        return f"{p['id']} {dm} m, {mb:.1f} MB, {fl or 'ok'}"
    except Exception as e: return f"{p['id']} FAILED {type(e).__name__} {str(e)[:200]}"


if __name__ == "__main__":
    a = sys.argv[1:]; P = list(picks())
    if a[0] == "make":
        n = 2; ids = a[1:]; bad = 0
        if ids[:1] == ["-j"]: n = int(ids[1]); ids = ids[2:]
        with cf.ThreadPoolExecutor(n) as ex:
            for r in ex.map(make, [p for p in P if not ids or p["id"] in ids]): print(r, flush=True); bad += "FAILED" in r
        sys.exit(bool(bad))
    elif a[0] == "sheet":
        Q = [p for p in P if os.path.exists(f"{SUR}/{p['id']}/preview.jpg") and (len(a) < 3 or p["id"] in a[2:])]; c, s = 9, 200; im = Image.new("RGB", (c * s, (s + 26) * -(-len(Q) // c)), "white"); d = ImageDraw.Draw(im)
        for n, p in enumerate(Q):
            j = json.load(open(f"{SUR}/{p['id']}/surface.json")); x, y = n % c * s, n // c * (s + 26); t = Image.open(f"{SUR}/{p['id']}/preview.jpg"); t.thumbnail((s - 4, s)); im.paste(t, (x, y)); d.text((x + 2, y + s), f"{p['id'][:30]}\n{j['size_m']} {';'.join(j['checks'])[:30]}", fill="black")
        im.save(a[1], quality=86)
    elif a[0] == "catalog":
        import catalog; C = json.load(open(catalog.CAT))["assets"] if os.path.exists(catalog.CAT) else []; no = {k for k, v in catalog.reviews().items() if v[0] == "no"}
        S = [json.load(open(f"{SUR}/{p['id']}/surface.json")) for p in P if p["id"] not in no and os.path.exists(f"{SUR}/{p['id']}/surface.json")]; ids = {p["id"] for p in P}; have = {s["id"] for s in S}
        C = [e for e in C if e["type"] == "object" or (e["id"] in ids - have - no)] + S; open(catalog.CAT, "w").write('{"assets": [\n' + ",\n".join(json.dumps(e, ensure_ascii=False) for e in C) + "\n]}\n")
