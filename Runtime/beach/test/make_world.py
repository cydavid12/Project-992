#!/usr/bin/env python3
"""A stand-in for the built city, for pictures of the beach alone: heights as nature writes them (invented profile, NOT the measured ground) and the trees of the scan.   make_world.py <folder>"""
import gzip, json, os, sys
import numpy as np
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(H)); import bake
out = sys.argv[1]; os.makedirs(out + "/nature", exist_ok=True); L = np.array(json.load(open(f"{bake.ROOT}/Runtime/director/paths/miami.json"))["line"]); L = np.r_[L[-25:], L[:260]]; T = np.array([(a[0], a[1]) for a in bake.TOWERS])
def height(x, z):
    e = bake.edge(z); t = np.interp(z, T[:, 0], T[:, 1]); d = x - e; w = np.minimum(abs(z[..., None] - np.array(bake.WALKS)).min(-1) / 9, 1)
    dune = 1.15 * np.exp(-((d - 23) / 8.5) ** 2) * (.25 + .75 * w) * (1 + .25 * np.sin(z / 11.) + .2 * np.sin(z / 5.3 + d / 6)); return np.where(d < 0, 1.95 + .3 * np.clip((d + 60) / 60, 0, 1), 2.25 + dune - np.clip(x - t - 5, 0, 60) * .055 + .05 * np.sin(x / 2.1 + np.sin(z / 3.7)) * (d > 3))
for i in range(11, 15):
    for j in range(-6, 2): X, Z = np.meshgrid(np.linspace(i * 256, i * 256 + 256, 129), np.linspace(j * 256, j * 256 + 256, 129)); height(X, Z).astype("<f4").tofile(f"{out}/nature/{i}_{j}.h")
t = json.load(gzip.open(f"{bake.ROOT}/Runtime/worldgen/districts/trees_miami.json.gz"))["tiles"]; z = np.arange(-1290., 260, 2)
json.dump(dict(trees=[[r[0], -r[1], r[2], r[3], r[4] == "palm"] for v in t.values() for r in v["trees"] if 2990 < r[0] < 3600 and -1300 < -r[1] < 260], line=L.round(2).tolist(), edge=np.c_[z, bake.edge(z)].round(2).tolist(), walks=bake.WALKS), open(out + "/scene.json", "w"))
