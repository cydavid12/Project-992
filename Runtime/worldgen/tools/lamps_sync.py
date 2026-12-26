"""One text decides which rooms have light: the LAMPS block of roomfn.inc. The facade kits load their shaders without includes, so they carry a copy.
    python3 Runtime/worldgen/tools/lamps_sync.py            copies it into them       --check: only compares, exit 1 when one is different"""
import os
import re
import sys

R = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
B = re.compile(r"// LAMPS .*?// END LAMPS\n", re.S)
KITS = ["facades/godot/shaders/window.gdshader", "facades/godot/shaders/tower_face.gdshader"]
text = B.search(open(os.path.join(R, "worldgen/godot/shaders/roomfn.inc")).read()).group(0)
bad = 0
for k in KITS:
    p = os.path.join(R, k)
    s = open(p).read()
    assert len(B.findall(s)) == 1, k + ": no LAMPS block"
    t = B.sub(lambda m: text, s)
    if t != s:
        bad += 1
        print("different: " + k)
        if "--check" not in sys.argv:
            open(p, "w").write(t)
print("lamps:", len(KITS) - bad, "of", len(KITS), "the same" + ("" if "--check" in sys.argv or not bad else ", the others written"))
sys.exit(1 if bad and "--check" in sys.argv else 0)
