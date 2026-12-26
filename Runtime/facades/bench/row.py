#!/usr/bin/env python3
"""A made-up hotel row on the real line of Ocean Drive south of 5th Street, built by the hotel kit exactly as build.py does: cache/bench/deco/front_<n>_<lod>.glb and fronts.txt (arguments for preview.py).
Sizes vary as the map's do (11 to 24 m wide, 7 to 16 m high). For looking at the kit without the built city."""
import os, random, sys, zlib
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.join(HERE, "..")]
import bench, build
from fx.mesh import write_glb
from fx.street import Signs
from places import miami as M
s = bench.path(1565, 2260); street = np.array(sorted({(round(x, 1), round(y, 1)) for x, y in s}, key=lambda p: p[1])); B = {}; r = random.Random(4); y = -330.0; i = 0
while y > -560:
    w = r.uniform(12, 24); x = float(np.interp(y - w / 2, street[:, 1], street[:, 0])) - 14.7; h = r.choice([7.2, 9.8, 12.6, 12.9, 15.8]); d = 34.0; bid = "%08x-row" % (zlib.crc32(b"row%d" % i))
    B[bid] = {"id": bid, "footprint": [[x - d, y - w], [x, y - w], [x, y], [x - d, y]], "base": 1.9, "top": 1.9 + h, "storeys": int((h - .9) / 3), "style": "masonry", "tile": [0, 0]}; y -= w + r.choice([.3, 1.8, 3.2]); i += 1
specs = M._ocean(B, street, [], random, zlib, np); sg = Signs(bench.ROOT); out = []; T = [0, 0]
for n, (bid, q) in enumerate(specs.items()):
    S = build.Site(B[bid], street, q, sg); q["make"](S, q)
    for lod in (0, 1): write_glb(os.path.join(bench.OUT, "front_%d_%d.glb" % (n, lod)), g := S.m.collect(lod, None)); T[lod] += sum(len(v[5]) for v in g.values())
    out.append("%s/front_%d_0.glb@%f,%f,%f,%f" % (bench.OUT, n, *S.origin, S.yaw)); print(q["name"], q["storeys"], q["body"], q["centre"], q.get("style", ""), round(S.W, 1), round(S.H, 1))
open(bench.OUT + "/fronts.txt", "w").write(" ".join(out)); print(len(specs), "fronts, triangles level 0 and 1:", T)
