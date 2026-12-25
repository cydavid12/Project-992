"""Build bills_a.png and ink_a.png (Runtime/posters/art.py) into cache/worldgen/miami/tex. wg_textures.place runs this with the tex folder as argv[1]; pictures newer than the script are only copied."""
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "Runtime", "posters"))
import art                                                               # noqa: E402

if __name__ == "__main__":
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    made = [os.path.join(art.CACHE, f) for f in ("bills_a.png", "ink_a.png")]
    if not all(os.path.exists(f) and os.path.getmtime(f) >= os.path.getmtime(art.__file__) for f in made):
        art.main(art.CACHE)
    for f in made:
        shutil.copyfile(f, os.path.join(out, os.path.basename(f)))
