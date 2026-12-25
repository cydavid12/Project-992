"""Extra CC0 Poly Haven scans for Amalfi: the lining of the link towards Elysium. Checked against World/assets_sources.json. No arguments; exit 0 when complete."""
import json, os, sys

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "Tools"))
TEXTURES = ("mossy_rock", "rock_face_03", "white_sandstone_bricks")


def main():
    import fetch_polyhaven as F
    known = json.load(open(F.SRC)) if os.path.exists(F.SRC) else {}; bad = 0
    for i in TEXTURES:
        _, _, rows, msg = F.fetch("textures", i, "2k", 150, known); bad += rows is None; print(i, msg)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
