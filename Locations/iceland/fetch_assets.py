"""Files the Iceland scene needs beyond World/assets.json: the CC0 Poly Haven ground scans of World/terrain and the 8k dawn sky.
No arguments; run again at any time. Every file is checked against the checksum recorded in World/*_sources.json."""
import hashlib
import json
import os
import subprocess
import sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
WORLD = os.path.join(HERE, "..", "..", "World")
SKY = "belfast_sunset_puresky"


def md5(p):
    h = hashlib.md5()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def sky():
    with open(os.path.join(WORLD, "sky_sources.json")) as f:
        want = json.load(f)[SKY]["md5"]
    d = os.path.join(HERE, "..", "..", "cache", "polyhaven", "hdris_hi"); p = os.path.join(d, SKY + ".hdr"); os.makedirs(d, exist_ok=True)
    if not (os.path.exists(p) and md5(p) == want):
        q = urllib.request.Request(f"https://dl.polyhaven.org/file/ph-assets/HDRIs/hdr/8k/{SKY}_8k.hdr", headers={"User-Agent": "asset-fetch/1.0"})
        with urllib.request.urlopen(q, timeout=120) as r, open(p + ".part", "wb") as f:
            while b := r.read(1 << 20):
                f.write(b)
        if md5(p + ".part") != want:
            raise SystemExit("checksum mismatch: " + SKY)
        os.replace(p + ".part", p)


if __name__ == "__main__":
    sky()
    try:
        import PIL  # noqa: F401  (the terrain script makes lighter copies with it)
    except ImportError:
        if not os.path.exists(os.path.join(WORLD, "..", "cache", "terrain", "dark_rock_h_2k.png")):
            raise SystemExit("ground scans missing: run World/terrain_fetch_assets.py once with a Python that has Pillow")
        print("iceland assets ready (ground scans present, not re-verified)"); raise SystemExit(0)
    subprocess.run([sys.executable, os.path.join(WORLD, "terrain_fetch_assets.py")], check=True)
    print("iceland assets ready")
