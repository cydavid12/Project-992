"""Fixed viewpoints for godot/view.gd: python3 Runtime/places/new-york/shots.py out.json [name ...] [--time=2026-06-21T17:30] [--wet]. Points in the street frame of Times Square (X west, Y south)."""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", "..", "data", "new-york"), os.path.join(HERE, "..", "..", "..", "World")]
import geo                                                                # noqa: E402
from place_loader import Street                                           # noqa: E402

#        eye (X, Y, height), target (X, Y, height), field of view
VIEW = {"ts_south": ((1, -185, 2.3), (-4, -20, 9), 62), "ts_north": ((2, 60, 2.3), (12, -120, 12), 62), "duffy": ((3, -95, 2.0), (28, -150, 6), 65),
        "42nd": ((0, 175, 2.3), (-3, 330, 10), 60), "street46": ((-60, -82, 2.0), (-190, -82, 6), 60), "face_e": ((4, -30, 1.8), (-16, -52, 8), 62), "face_w": ((-2, 128, 1.8), (22, 100, 9), 62), "row44": ((60, 78, 1.8), (90, 88, 7), 62),
        "above": ((60, -330, 95), (-10, 40, 10), 55)}
a = [q for q in sys.argv[2:] if not q.startswith("--")] or list(VIEW)
t = next((q[7:] for q in sys.argv if q.startswith("--time=")), "2026-06-21T17:30")
s, P = Street(), geo.Place("wg-new-york")


def world(p):
    e = s.to_en([p[:2]])[0]
    return [round(float(e[0]), 2), round(float(e[1]), 2), round(float(P.height(e[None])[0]) + p[2], 2)]


json.dump([{"name": n, "eye": world(VIEW[n][0]), "at": world(VIEW[n][1]), "fov": VIEW[n][2], "time": t, "ev": 0.0 if int(t[11:13]) > 19 else 1.6, "weather": {"cloud": .8, "rain": .5, "wetness": 1.0} if "--wet" in sys.argv else {"cloud": .25}} for n in a], open(sys.argv[1], "w"))
