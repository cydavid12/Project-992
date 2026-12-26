#!/usr/bin/env python3
"""Rules of the light plans, tubes and the picture of their light, without a built city: python3 Runtime/facades/bench/test_neon.py"""
import json, os, random, sys, tempfile
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
from fx import neon as N
from fx.mesh import Mesh, Plan, lin
bad = 0; done = 0


def ok(c, what):
    global bad, done
    done += 1
    if not c: bad += 1; print("FAIL", what)


street = []
for i in range(400): street.append(N.lights(random.Random(i * 7 + 1), street))
ok(all(street[i]["n"] not in {q["n"] for q in street[max(0, i - 3):i]} for i in range(400)), "no light plan comes again within three houses")
ok(not any(a["mode"] == b["mode"] == "dark" for a, b in zip(street, street[1:])), "never two dark houses side by side")
share = {m: sum(q["mode"] == m for q in street) / 400 for m in ("both", "tubes", "wash", "dark")}
ok(0.02 < share["dark"] < 0.2 and share["both"] + share["tubes"] > 0.7, "most houses carry tubes, a few are dark %s" % share)
ok(all((q["storeys"] is None) == (q["mode"] in ("wash", "dark")) and (q["power"] > 0.2) == (q["mode"] in ("both", "wash")) for q in street), "a plan does what its name says")
wide = [N.lights(random.Random(i), street[:i % 9], 40.0) for i in range(200)]; ok(all(q["mode"] == "both" and q["n"] < len(N.SCHEMES) - 2 for q in wide), "a wide front carries tubes and a coloured wash")
ok(N.lights(random.Random(5), street[:3]) == N.lights(random.Random(5), street[:3]), "the same house gets the same plan in every build")

plan = Plan([(0, 0), (20, 0), (20, -10), (0, -10)], [2, 2, 0, 0]); m = Mesh(); pts = N.crown_line(plan, 10, 6, 12, 2.4, ((1.0, 0.45), (0.68, 0.75), (0.36, 1.0)))
ok(all(abs((pts[i] + pts[-1 - i])[0] - 20) < 1e-6 for i in range(len(pts))) and max(p[1] for p in pts) < 14.6, "the crown's outline is even on both sides")
N.tube(m, pts, lin("#ff2f86"), 0.4); tri = sum(len(p[7]) for p in m.parts); ok(tri == 2 * (len(pts) - 1), "a tube costs two triangles a piece (%d)" % tri)
ok(len(m.lamps) and all(q[9] > 0 for q in m.lamps) and len(N.strongest(m)) == 28, "a tube notes its light for wall and ground")
with tempfile.TemporaryDirectory() as d:
    info = dict(lamps=[[0, 4, 1, 10, 4, 1, 1.0, 0.0, 0.2, 26.0, 0, 0, 1, 0]], panels=[], yaw=0.0, origin=[100.0, 0.0, 100.0]); t = N.bake([info], d); from PIL import Image
    a = np.asarray(Image.open(os.path.join(d, "%d_%d.png" % tuple(t[0]))), float); ok(t == [[0, 0]] and a.shape == (256, 512, 3), "one picture of 256 m")
    ok(a[103, 105, 0] > 40 and a[103, 105, 0] > a[115, 105, 0] > a[95, 105, 0] == 0 and a[103, 105, 2] < a[103, 105, 0], "bright and red before the wall, weaker farther out, nothing behind it")
    ok(a[115, 256 + 105, 1] < 60, "the light comes from the side of the wall")
print("test_neon: %d checks, %d failed" % (done, bad)); sys.exit(1 if bad else 0)
