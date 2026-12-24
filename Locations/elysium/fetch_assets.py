"""Extra CC0 Poly Haven scans for Elysium, md5 checked, into cache/polyhaven. No arguments; exit 0 when complete."""
import json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "Tools"))
MODELS = ("rock_moss_set_01", "rock_moss_set_02", "boulder_01", "rock_face_01", "rock_face_02", "fern_02", "moss_01")


def main():
    import fetch_polyhaven as F
    known = json.load(open(F.SRC)) if os.path.exists(F.SRC) else {}
    bad = 0
    for i in MODELS:
        _, _, rows, msg = F.fetch("models", i, "2k", 150, known); bad += rows is None; print(i, msg)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
