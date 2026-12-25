"""CC0 sources for nature: python3 Runtime/nature/fetch.py [group ...]   -> cache/nature/src/{acg,ph}/<id>/  (repeatable; skips what is there).
Writes cache/nature/src/sources.json (id, author, page, licence, bytes, sha256 of each file). ambientCG and Poly Haven are CC0."""
import concurrent.futures as cf, hashlib, io, json, os, sys, time, urllib.request, zipfile
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.path.join(ROOT, "cache", "nature", "src")
ACG = {
    "leaf": "LeafSet001 LeafSet002 LeafSet003 LeafSet010 LeafSet013 LeafSet014 LeafSet018 LeafSet019 LeafSet022 LeafSet023 LeafSet024 LeafSet007 LeafSet011 LeafSet030 Foliage001 Foliage002 Foliage006 Foliage008 ScatteredLeaves001 ScatteredLeaves006 ScatteredLeaves007",
    "ground": "Grass004 Grass007 Grass001 Ground037 Ground054 Ground080 Gravel022 Moss002 Snow010A Snow006",
    "bark": "Bark012 Bark014 Bark006",
    "rock": "Rock030 Rock035 Rock051 Rock058",
}
PH_TEX = {
    "ground": "aerial_beach_01 coast_sand_01 sparse_grass withered_grass forest_ground_04 aerial_grass_rock sandy_gravel gravel_ground_01 brown_mud_leaves_01 forrest_sand_01 rocky_terrain_02 snow_02 snow_field_aerial",
    "bark": "palm_bark palm_tree_bark bark_platanus bark_brown_02 pine_bark japanese_cedar_bark",
    "rock": "cliff_side rock_face_03 aerial_rocks_02 marble_cliff_05 dark_rock lichen_rock mossy_rock rock_face aerial_rocks_01 coral_gravel",
}
PH_MODEL = {
    "plant": "shrub_01 shrub_02 shrub_03 shrub_04 weed_plant_02 grass_medium_02 grass_bermuda_01 dandelion_01 periwinkle_plant crystalline_iceplant fir_sapling",
    "stone": "boulder_01 rock_moss_set_01 rock_moss_set_02 rock_07 rock_09 namaqualand_boulder_02 namaqualand_boulder_05 namaqualand_cliff_02 rock_face_01 rock_face_02 mountainside stone_01",
}
def get(u):
    for i in range(5):
        try: return urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "asset-fetch/1.0"}), timeout=180).read()
        except Exception:
            if i == 4: raise
            time.sleep(2 * (i + 1))
def acg(i):
    d = os.path.join(SRC, "acg", i)
    if os.path.isdir(d) and os.listdir(d): return i, None
    z = zipfile.ZipFile(io.BytesIO(get(f"https://ambientcg.com/get?file={i}_2K-JPG.zip")))
    os.makedirs(d, exist_ok=True); out = {}
    for n in z.namelist():
        b = os.path.basename(n)
        if b.lower().endswith(".jpg") and "NormalDX" not in b or b == f"{i}.png" and False:
            data = z.read(n); b = b.replace("_2K-JPG", ""); open(os.path.join(d, b), "wb").write(data); out[b] = hashlib.sha256(data).hexdigest()
    return i, dict(source="ambientCG", author="Lennart Demes", page=f"https://ambientcg.com/a/{i}", licence="CC0-1.0", files=out)
def ph_tex(i, res="2k"):
    d = os.path.join(SRC, "ph", i)
    if os.path.isdir(d) and len(os.listdir(d)) >= 3: return i, None
    F = json.loads(get("https://api.polyhaven.com/files/" + i)); info = json.loads(get("https://api.polyhaven.com/info/" + i)); os.makedirs(d, exist_ok=True); out = {}
    for k, names in {"Color": ("Diffuse", "diffuse"), "NormalGL": ("nor_gl",), "Roughness": ("Rough", "rough"), "Displacement": ("Displacement", "disp"), "AmbientOcclusion": ("AO", "ao")}.items():
        for n in names:
            if n in F and res in F[n]:
                data = get(F[n][res]["jpg"]["url"]); b = f"{i}_{k}.jpg"; open(os.path.join(d, b), "wb").write(data); out[b] = hashlib.sha256(data).hexdigest(); break
    return i, dict(source="Poly Haven", author=", ".join(info["authors"]), page=f"https://polyhaven.com/a/{i}", licence="CC0-1.0", files=out, size_m=[x / 1000 for x in info.get("dimensions", [])])
def ph_model(i, res="1k"):
    d = os.path.join(SRC, "phm", i)
    if os.path.exists(os.path.join(d, i + ".gltf")): return i, None
    F = json.loads(get("https://api.polyhaven.com/files/" + i)); info = json.loads(get("https://api.polyhaven.com/info/" + i)); g = F["gltf"][res]["gltf"]; out = {}
    for p, u in [*((p, v["url"]) for p, v in g["include"].items()), (i + ".gltf", g["url"])]:
        f = os.path.normpath(os.path.join(d, p)); assert f.startswith(d + os.sep), p
        os.makedirs(os.path.dirname(f), exist_ok=True); data = get(u); open(f, "wb").write(data); out[p] = hashlib.sha256(data).hexdigest()
    return i, dict(source="Poly Haven", author=", ".join(info["authors"]), page=f"https://polyhaven.com/a/{i}", licence="CC0-1.0", files=out)
def main(groups):
    path = os.path.join(SRC, "sources.json"); os.makedirs(SRC, exist_ok=True); idx = json.load(open(path)) if os.path.exists(path) else {}
    jobs = [(f, i) for T, f in ((ACG, acg), (PH_TEX, ph_tex), (PH_MODEL, ph_model)) for g, s in T.items() if not groups or g in groups for i in s.split()]
    with cf.ThreadPoolExecutor(5) as ex:
        for fu, (f, i) in [(ex.submit(f, i), (f, i)) for f, i in jobs]:
            try:
                k, r = fu.result()
                if r: idx[k] = r
            except Exception as e: print("FAILED", i, repr(e)[:120])
    json.dump(idx, open(path, "w"), indent=0); print(len(jobs), "wanted,", len(idx), "recorded")
main(sys.argv[1:])
