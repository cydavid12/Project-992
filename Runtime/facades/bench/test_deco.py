#!/usr/bin/env python3
"""python3 Runtime/facades/bench/test_deco.py: rules of the stepped Art Deco houses, on a made-up block (no built city needed)."""
import os, random, sys, zlib
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.join(HERE, "..")]
import bench
import wg_buildings as WB
import wg_common as C
from places import miami as M

city = WB.City(bench.ground()); by = {h.id[:8] + h.id[36:]: h for h in city.houses}; bad = []
def ok(c, t): print(("ok    " if c else "FAIL  ") + t); None if c else bad.append(t)

own = WB.own("miami"); B = own.beach()
ok(all(B.ours(h) for h in city.houses), "every house beside km 0 to 3.5 gets a beach style, also south of the district's urban outline (they were villas)")
ok(all(h.trim.max() <= 1 and h.wall.max() - h.wall.min() < .6 for h in city.houses), "colours are albedos")
h = by["1c0d36c2"]; W = {w.k: w for w in city.walls(h)}; e = B.corners(city, h); n = len(W); gap = 0.0
for k in range(n):      # the front edge of a ledge meets the next one's
    a, b = W[k], W[(k + 1) % n]
    if e[k][1] is None: continue
    gap = max(gap, float(np.hypot(*(a.p(a.L + e[k][1] * .5, 0, .5) - b.p(-e[(k + 1) % n][0] * .5, 0, .5))[:2])))
ok(gap < .02, "ledges meet at every corner of a curved house (largest gap %.4f m)" % gap)
for lod in (0, 1, 2, 3):
    m = C.Mesh(); [m.merge(city.build(h, lod)) for h in city.houses]; J = m.joined()
    ok(all(np.isfinite(p[0]).all() and np.isfinite(p[2]).all() for p in J.values()), "level %d: finite, %d triangles" % (lod, m.tris()))
    z = {h.id: h for h in city.houses}; ok(J["wall"][0][:, 2].max() < max(h.roof_z + h.par for h in city.houses) + 3, "level %d: nothing above the roofs" % lod)
import pickle
m0 = city.build(h, 0); h.st = pickle.loads(pickle.dumps(h.st)); m1 = city.build(h, 0)      # what wg_tiles.py builds is the city read back from its file
ok(m0.tris() == m1.tris() and set(m0.parts) == set(m1.parts), "a city read back from its file is built the same: %d and %d triangles" % (m0.tris(), m1.tris()))
import bare as BW
left = [(round(x), round(l), g.id[:8] + g.id[36:]) for g in city.houses for r, l, H, x in BW.bare(city, g) if x > 9.9]; ok(sum(q[0] for q in left) < 60, "no wall of 12 m stays bare (bench/bare.py): %s" % left)
a, b = C.Mesh(), C.Mesh(); a.merge(city.build(h, 0)); b.merge(city.build(h, 0))
ok(all(np.array_equal(a.joined()[k][0], b.joined()[k][0]) for k in a.parts), "a second build is the same")
ok(set(city.build(h, 0).parts) <= {"wall", "trim", "pane", "roof", "roof_unit", "rail_glass", "facade", "sign", "awning", "keystone"}, "one new surface (keystone), the rest the city already has")

# fronts and upper volumes
fp = lambda x0, x1, y0, y1: [[x0, y0], [x1, y0], [x1, y1], [x0, y1], [x0, y0]]
street = np.array([(20.0, float(y)) for y in range(-900, 1080, 5)])
def house(i, x0, x1, y, w, z0, z1, st): return {"id": i, "footprint": fp(x0, x1, y, y + w), "base": z0, "top": z1, "roof": z1 - .9, "storeys": st, "style": "masonry", "tile": [0, 0]}
L = [house("aaaaaaaa-1", -20, 8, 0, 20, 2, 9, 2), house("aaaaaaaa-1#1", -20, 7.9, 1, 18, 9, 15, 2),        # flush: part of the front
     house("bbbbbbbb-1", -20, 8, 30, 20, 2, 9, 2), house("bbbbbbbb-1#1", -20, 0, 31, 18, 9, 30, 6),          # tower that stands back
     house("cccccccc-1", -20, 8, 60, 20, 2, 9, 2), house("cccccccc-1#1", -20, 8, 61, 18, 9, 40, 10)]         # flush tower: over seven storeys, not ours
s = M._ocean({b["id"]: b for b in L}, street, [], random, zlib, np)
ok(set(s) == {"aaaaaaaa-1", "bbbbbbbb-1"}, "no hotel stands on a roof, high flush towers stay the city's")
ok(s["aaaaaaaa-1"]["storeys"] >= 4 and s["aaaaaaaa-1"]["absorbed"] == ["aaaaaaaa-1#1"], "flush upper floors belong to the front")
ok(s["bbbbbbbb-1"]["storeys"] == 2 and not s["bbbbbbbb-1"]["absorbed"], "a tower that stands back is kept behind the front")
import pickle
try: pickle.dumps(city.houses); good = callable(own.faces)
except Exception as e: good = False; print(e)
ok(good, "the houses can be kept in the city's cache (no functions in their styles)")
print("%d failed" % len(bad)); sys.exit(bool(bad))
