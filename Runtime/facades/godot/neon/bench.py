#!/usr/bin/env python3
"""Test street for signs and night light without a built city: seven hotels and a slab hotel in a straight row, sizes chosen here (not from the map).
  python3 Runtime/facades/godot/neon/bench.py [out, default cache/neon_bench]
Writes the meshes, the sign sheet, stand-in textures (made here, not scans) and world.json with the houses' places. Then pack.gd and bench.gd (see NEON.md)."""
import json, math, os, sys
import numpy as np
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__)); FAC = os.path.dirname(os.path.dirname(HERE)); ROOT = os.path.dirname(os.path.dirname(FAC)); sys.path.insert(0, FAC)
from build import Site, dump
from fx.street import Signs
from fx import neon
from places import miami

ROW = [("SEAGLASS", 14.0, 9.8), ("VESPER", 17.0, 16.2), ("SOLMARE", 18.5, 16.0), ("CALYPSO", 16.0, 7.6), ("HALCYON", 19.0, 16.0), ("LUMINA", 15.0, 10.4), ("TRADEWIND", 17.5, 16.4), ("AZALEA", 16.0, 13.6), ("ALCIONA", 26.0, 30.0)]
GAP = 13.0      # wall to the middle of the road; the porch stands 3 m in front of the wall


def noise(n, p, seed):
    g = np.random.Generator(np.random.PCG64(seed)); fx, fy = np.fft.rfftfreq(n)[None] * n, np.fft.fftfreq(n)[:, None] * n; k = np.hypot(fx, fy)
    z = np.fft.irfft2(np.fft.rfft2(g.standard_normal((n, n))) * np.where(k > 1, 1 / np.maximum(k, 1) ** p, 0), (n, n)); return np.argsort(np.argsort(z.ravel())).reshape(n, n) / (n * n - 1)


def main():
    out = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "cache/neon_bench")); src = os.path.join(out, "src/bench"); wd = os.path.join(out, "worlds/bench")
    for d in (src, os.path.join(wd, "shared")): os.makedirs(d, exist_ok=True)
    street = np.array([(0.0, y) for y in np.arange(-260.0, 260.0, 5.0)]); signs = Signs(ROOT); by = {v["name"]: v for v in miami.BUILDINGS.values()}; y = 84.0; tris = 0
    for i, (name, W, H) in enumerate(ROW):
        b = {"id": "%08x" % (i + 1), "footprint": [(-GAP + 3 - 24, y - W), (-GAP + 3, y - W), (-GAP + 3, y), (-GAP + 3 - 24, y)], "base": 0.12, "top": 0.12 + H, "tile": [0, 0]}
        spec = by[name]; s = Site(b, street, spec, signs); spec["make"](s, spec); t = dump(src, s, spec); y -= W + 1.2; tris += t[0] + t[4]
        print("%-10s triangles %s" % (name, t))
    print("sheet %d rows, %d triangles in all" % (signs.save(os.path.join(src, "signs.png")), tris))
    print("light of the signs:", neon.bake([json.load(open(os.path.join(src, "%08x.json" % (i + 1)))) for i in range(len(ROW))], os.path.join(src, "neon")))
    n = 512; a = [noise(n, p, k) for k, p in enumerate((1.9, 1.6, .6, 1.2))]; T = lambda k, q: Image.fromarray((np.clip(q, 0, 1) * 255 + .5).astype(np.uint8)).save(os.path.join(src, k + ".png"))
    T("noise_a", np.dstack(a)); g = noise(n, 0.7, 9); T("plaster_a", np.dstack([0.66 + 0.08 * (g - 0.5)] * 3)); T("grime_a", np.dstack([0.6 + 0.2 * (a[1] - 0.5)] * 3))
    T("plaster_n", np.dstack([0.5 + 2.0 * (np.roll(g, 1, 1) - g) * 0.2, 0.5 + 2.0 * (np.roll(g, 1, 0) - g) * 0.2, np.ones((n, n))]))
    json.dump({"schema": 1, "tile_size": 256, "tiles": []}, open(os.path.join(wd, "world.json"), "w"))


if __name__ == "__main__": main()
