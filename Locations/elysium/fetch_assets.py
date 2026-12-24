"""Extra CC0 Poly Haven scans for Elysium, md5 checked, into cache/polyhaven. No arguments; exit 0 when complete."""
import json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "Tools"))
MODELS = ("rock_moss_set_01", "rock_moss_set_02", "boulder_01", "rock_face_01", "rock_face_02", "fern_02", "moss_01")
TEXTURES = ("dark_rock", "mossy_rock", "rock_face_03", "rock_face_04", "white_sandstone_bricks")            # linings of the themed link tunnels (World/tunnel_build.py)
SKY = "kloofendal_48d_partly_cloudy_puresky"
PLANTS = ("moss_01", "shrub_01", "shrub_02", "fern_02", "grass_medium_01")


def main():
    import fetch_polyhaven as F
    known = json.load(open(F.SRC)) if os.path.exists(F.SRC) else {}
    bad = 0
    for kind, i in [("models", m) for m in MODELS] + [("textures", t) for t in TEXTURES]:
        _, _, rows, msg = F.fetch(kind, i, "2k", 150, known); bad += rows is None; print(i, msg)
    bad += sky() + cook()
    return 1 if bad else 0


def sky():
    """Partly cloudy high-sun sky at 8k, beside the shared ones."""
    import hashlib
    import fetch_polyhaven as F
    p = os.path.join(ROOT, "cache", "polyhaven", "hdris_hi", SKY + ".hdr")
    if not os.path.exists(p):
        f = json.loads(F.get(F.HOSTS[0] + "files/" + SKY))["hdri"]["8k"]["hdr"]; data = F.get(f["url"])
        if hashlib.md5(data).hexdigest() != f["md5"]:
            return 1
        os.makedirs(os.path.dirname(p), exist_ok=True); open(p + ".part", "wb").write(data); os.replace(p + ".part", p)
    print(SKY, os.path.getsize(p) // 10 ** 6, "MB"); return 0


def cook():
    """Small plant scans for World/vegetation: download, texture copies, packed parts in cache/vegetation (made by World's own tool)."""
    import subprocess
    tool, rec = os.path.join(ROOT, "World", "vegetation_scans.py"), os.path.join(ROOT, "World", "vegetation_sources.json"); keep = open(rec, "rb").read(); out = os.path.join(ROOT, "cache", "vegetation"); bad = 0
    try:
        for i in PLANTS:
            if os.path.exists(os.path.join(out, f"parts_{i}.npz")) and os.path.exists(os.path.join(out, i + "_alpha.png")):
                continue
            for step in ("fetch", "tex", "parts"):              # `tex` needs Pillow, as World's tool does
                bad += subprocess.run([sys.executable, tool, step, i], stdout=subprocess.DEVNULL).returncode != 0
    finally:
        open(rec, "wb").write(keep)                             # the shared record belongs to World
    return bad


if __name__ == "__main__":
    sys.exit(main())
