"""Build cache/worldgen/miami/tex/murals_a.png. wg_textures.place runs this with the tex folder as argv[1].

The pictures are made by Runtime/facades/murals.py. Skip the rebuild when that atlas is already newer than the script.
"""
import importlib.util
import json
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
SCRIPT = os.path.join(ROOT, "Runtime", "facades", "murals.py")
CACHE = os.path.join(ROOT, "cache", "facades", "murals", "murals_a.png")


def load():
    spec = importlib.util.spec_from_file_location("p992_murals", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def size(p):
    b = open(p, "rb").read(24)
    return [int.from_bytes(b[16:20], "big"), int.from_bytes(b[20:24], "big")]


def main():
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    dst = os.path.join(out, "murals_a.png")
    d = os.path.dirname(SCRIPT)
    src = [SCRIPT] + [os.path.join(d, f) for f in ("mural_hands.py", "spray.py")]
    fresh = os.path.exists(CACHE) and os.path.getmtime(CACHE) >= max(map(os.path.getmtime, src)) and size(CACHE) == json.load(open(os.path.join(d, "murals.json")))["atlas_px"]      # an old sheet under the new table would put doors on the walls
    if not fresh:
        os.environ["P992_MURAL_TEX"] = out
        load().generate()
    elif os.path.abspath(CACHE) != os.path.abspath(dst):
        if not (os.path.exists(dst) and os.path.samefile(CACHE, dst)):                # a hard link made by a cache that shares files
            shutil.copyfile(CACHE, dst + ".part"); os.replace(dst + ".part", dst)     # never write into a file somebody else holds


if __name__ == "__main__":
    main()
