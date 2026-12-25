"""Build cache/worldgen/miami/tex/murals_a.png. wg_textures.place runs this with the tex folder as argv[1].

The pictures are made by Runtime/facades/murals.py. Skip the rebuild when that atlas is already newer than the script.
"""
import importlib.util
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


def main():
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    dst = os.path.join(out, "murals_a.png")
    fresh = os.path.exists(CACHE) and os.path.getmtime(CACHE) >= os.path.getmtime(SCRIPT)
    if not fresh:
        os.environ["P992_MURAL_TEX"] = out
        load().generate()
    elif os.path.abspath(CACHE) != os.path.abspath(dst):
        shutil.copyfile(CACHE, dst)


if __name__ == "__main__":
    main()
