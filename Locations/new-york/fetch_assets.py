"""Download and verify the CC0 textures and OFL fonts of the New York set into cache/new-york (gitignored).

    python3 Locations/new-york/fetch_assets.py
sources.json pins every file by sha256 once it exists; delete it to change the list. Standard library only."""
import concurrent.futures as cf, hashlib, json, os, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.normpath(os.path.join(HERE, "..", "..", "cache", "new-york"))
SRC = os.path.join(HERE, "sources.json")
UA = {"User-Agent": "asset-fetch/1.0"}
API = "https://api.polyhaven.com"
TEXTURES = {"clean_asphalt": "2k", "asphalt_02": "2k", "concrete_pavement": "2k", "concrete_wall_006": "1k", "concrete_wall_008": "1k",
            "long_white_tiles": "1k", "stone_block_wall": "2k", "granite_tile_03": "1k", "painted_metal_shutter": "1k"}
MODELS = ["fire_hydrant", "metal_trash_can", "trashbag", "cardboard_box_01"]
FONTS = {"Oswald.ttf": "oswald/Oswald%5Bwght%5D.ttf", "Limelight.ttf": "limelight/Limelight-Regular.ttf", "Monoton.ttf": "monoton/Monoton-Regular.ttf",
         "Pacifico.ttf": "pacifico/Pacifico-Regular.ttf", "Bungee.ttf": "bungee/Bungee-Regular.ttf"}
KEYS = {"d": "Diffuse", "n": "nor_gl", "r": "Rough"}


def get(url):
    for i in range(4):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60).read()
        except Exception:
            if i == 3:
                raise


def jget(path):
    return json.loads(get(API + path))


def jobs():
    for aid, res in TEXTURES.items():
        info, files = jget("/info/" + aid), jget("/files/" + aid)
        for m, k in KEYS.items():
            yield dict(asset=aid, author=", ".join(info["authors"]), url=files[k][res]["jpg"]["url"], page="https://polyhaven.com/a/" + aid, licence="CC0-1.0", file=f"tex/{aid}_{m}.jpg")
    for aid in MODELS:
        info, files = jget("/info/" + aid), jget("/files/" + aid)
        g = files["gltf"]["1k"]["gltf"]; base = dict(asset=aid, author=", ".join(info["authors"]), page="https://polyhaven.com/a/" + aid, licence="CC0-1.0")
        yield dict(base, url=g["url"], file=f"mdl/{aid}/{aid}.gltf")
        for rel, inc in g["include"].items():
            yield dict(base, url=inc["url"], file=f"mdl/{aid}/{rel}")
    for f, p in FONTS.items():
        yield dict(asset=f, author="see page", url="https://raw.githubusercontent.com/google/fonts/main/ofl/" + p, page="https://github.com/google/fonts/tree/main/ofl/" + p.split("/")[0], licence="OFL-1.1", file="font/" + f)


def fetch(j, want):
    p = os.path.normpath(os.path.join(CACHE, j["file"]))
    if not p.startswith(CACHE + os.sep):
        raise SystemExit("unsafe path " + j["file"])
    if not os.path.exists(p):
        os.makedirs(os.path.dirname(p), exist_ok=True)
        b = get(j["url"])
        if want and hashlib.sha256(b).hexdigest() != want:
            raise SystemExit("checksum mismatch: " + j["file"])
        with open(p + ".part", "wb") as f:
            f.write(b)
        os.replace(p + ".part", p)
    b = open(p, "rb").read(); h = hashlib.sha256(b).hexdigest()
    if want and want != h:
        raise SystemExit("checksum mismatch: " + j["file"])
    return dict(j, sha256=h, size=len(b))


if __name__ == "__main__":
    old = json.load(open(SRC))["assets"] if os.path.exists(SRC) else []
    todo = [{k: v for k, v in a.items() if k not in ("sha256", "size")} for a in old] or list(jobs())
    known = {a["file"]: a["sha256"] for a in old}
    with cf.ThreadPoolExecutor(8) as ex:
        out = list(ex.map(lambda j: fetch(j, known.get(j["file"])), todo))
    if not old:
        json.dump({"note": "All signs, boards and street furniture not listed here are original project geometry. Assets are graded and blended in shaders only.", "assets": out}, open(SRC, "w"), indent=1, ensure_ascii=False)
    print(len(out), "files", sum(a["size"] for a in out) // 2 ** 20, "MB")
