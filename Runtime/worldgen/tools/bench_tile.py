#!/usr/bin/env python3
"""A small street of real houses without any map data, to measure and look at walls, cells and shadow bodies.
    python3 Runtime/worldgen/tools/bench_tile.py <cache folder> [--old]      then godot/pack.gd -- bench <cache folder> <out>
The houses come from wg_buildings.py as in the city; only their footprints are made up: 5 x 5 tiles, a street of shops and hotels along x = 0, blocks behind, towers at the far end.
--test: no files; checks cells and shadow bodies of these houses (exit code 1 on a fault).
--old: one mesh per tile and no shadow bodies, as before the cells, to compare."""
import json, os, sys, types

import numpy as np
import shapely
from shapely.geometry import LineString, Polygon, box

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import wg_buildings as WB, wg_common as C, wg_tiles as W                      # noqa: E402

out = os.path.join(sys.argv[1], "bench"); old = "--old" in sys.argv; os.makedirs(out + "/tiles", exist_ok=True)
D = {"slug": "bench", "seed": 992, "detail_box": [-640, -640, 640, 640], "commercial_streets": ["Collins Avenue", "Ocean Drive"], "real_openings_to": 24, "flat_sides": False}
link = lambda n, a, b: types.SimpleNamespace(name=n, kind="secondary", p=np.array([a, b], float), length=float(np.hypot(*np.subtract(b, a))), at=lambda s, u=0, a=np.array(a, float), b=np.array(b, float): a + (b - a) * np.clip(s / np.hypot(*(b - a)), 0, 1), poly=LineString([a, b]).buffer(6))
links = [link("Collins Avenue", (0, -640), (0, 640))] + [link("Side %d" % k, (-640, y), (640, y)) for k, y in enumerate(range(-560, 640, 120))] + [link("Back %d" % x, (x, -640), (x, 640)) for x in (-220, -110, 110, 220)]
r = np.random.default_rng(7); B = []
for x0, x1 in ((-212, -118), (-102, -12), (12, 102), (118, 212)):
    for y in range(-552, 560, 120):
        for s in (0, 1):                                                        # two rows back to back
            a, b = (x0, (x0 + x1) / 2 - 3) if s == 0 else ((x0 + x1) / 2 + 3, x1); q = y
            while q < y + 100:
                w = min(float(r.uniform(11, 30)), y + 104 - q)
                if w > 7:
                    H = float(r.choice([5, 8, 11, 14, 20])) if abs(y) < 400 else float(r.uniform(20, 90))
                    B.append({"id": "b%04d" % len(B), "rings": [[(a, q), (b, q), (b, q + w), (a, q + w), (a, q)]], "height": H, "height_from": "height", "floors": 0, "has_parts": False, "kind": "yes", "ground": [0, 0, 0, 0], "min_height": 0})
                q += w + float(r.choice([0.02, 3.0]))
g = types.SimpleNamespace(D=D, P=types.SimpleNamespace(buildings=B), links=links, car=shapely.union_all([l.poly for l in links]), bridge_poly=Polygon(), urban=box(-700, -700, 700, 700), paved=Polygon(), kerbed=lambda: Polygon(),
                          H=lambda p: np.zeros(len(np.atleast_2d(p))) if np.ndim(p) > 1 else 0.0, kerb_h=lambda p: np.zeros(len(p)))
K = WB.City(g); W.G, W.K = g, K; tiles, part = [], {}
def crossed(v, f, o, d):
    """Distances at which the ray o + t d meets the triangles, from either side."""
    a, e, g = v[f[:, 0]], v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]]; h = np.cross(d, g); k = (e * h).sum(1); ok = np.abs(k) > 1e-9; k = np.where(ok, k, 1)
    s = o - a; u = (s * h).sum(1) / k; q = np.cross(s, e); w = q @ d / k; t = (g * q).sum(1) / k
    return t[ok & (u >= -1e-6) & (w >= -1e-6) & (u + w <= 1 + 1e-6) & (t > 0)]


if "--test" in sys.argv:                                                        # a shadow body lets no sun through a house and never stands in front of its wall
    bad, rays = [], 0
    for h in K.houses[::9]:
        for part, lod in (("body", 0), ("plain", 1)):
            N = W.houses([h], 0, 0, 0); m = next(q for k, q in N.items() if k.endswith(part)); v, f = m.joined()["shade"][:2]; see = [q for q in K.build(h, lod).joined().items() if q[0] not in ("rail_glass", "sign")]
            x0, y0, x1, y1 = h.poly.bounds; c = h.poly.representative_point()
            for z in np.linspace(.15, h.H - .3, 9):
                for y in np.linspace(y0 + .35, y1 - .35, 13):                    # level rays from the street through the whole house
                    o = np.array([x0 - 9, y, float(np.max(h.zg)) + z]); t = crossed(v, f, o, np.array([1., 0, 0])); first = min([crossed(q[0], q[1], o, np.array([1., 0, 0])).min(initial=99) for _, q in see]); rays += 1
                    if not len(t): bad.append((h.id, part, "light passes", round(y - y0, 2), round(z, 2)))
                    elif t.min() < first - .02: bad.append((h.id, part, "stands out", round(y - y0, 2), round(z, 2), round(first - t.min(), 2)))
    ids = [k for k in W.houses(K.houses, 0, 0, 0)]; cells = sorted(k for k in ids if not k.endswith(C.EXTRA)); short = [k for k in cells if k + "_body" not in ids or k + "_plain" not in ids]
    print(rays, "rays,", len(bad), "faults", bad[:8], "cells", len(cells), "without a body", short); sys.exit(bool(bad or short))

for i in range(-3, 3):
    for j in range(-3, 3):
        hs = [h for h in K.houses if i * 256 <= h.c[0] < (i + 1) * 256 and -(j + 1) * 256 <= h.c[1] < -j * 256]; rec = {"x": i, "y": j, "lods": []}
        for lod in range(4):
            if old:
                m = C.Mesh(); [m.merge(K.build(h, lod)) for h in hs if not (lod == 3 and h.H < 14 and h.area < 900)]; N = {"houses": m} if m.parts else {}
            else:
                N = {k: m for k, m in W.houses(hs, lod, i, j).items() if m.parts}
            if lod < 2:
                gm = C.Mesh(); X, Y = i * 256, -(j + 1) * 256; gm.quads("asphalt_lot", np.array([[[X, Y, 0], [X + 256, Y, 0], [X + 256, Y + 256, 0], [X, Y + 256, 0]]]), uv=np.array([[[0, 0], [256, 0], [256, 256], [0, 256]]])); N["ground"] = gm
            if not N: continue
            f = f"tile_{i}_{j}_lod{lod}"; C.write_glb(f"{out}/tiles/{f}.glb", N, (i * 256, -j * 256, 0)); json.dump({}, open(f"{out}/tiles/{f}.json", "w"))
            for k, m in N.items():
                for mat, l in m.parts.items(): key = (lod, k.split("_")[-1] if k.endswith(C.EXTRA) else k.split("_")[0], mat); part[key] = part.get(key, 0) + sum(len(q[1]) for q in l)
            rec["lods"].append({"file": f, "level": lod, "triangles": sum(m.tris() for k, m in N.items() if not k.endswith(C.EXTRA))})
        if rec["lods"]: tiles.append(rec)
json.dump({"slug": "bench", "tile": 256, "origin": [25.77, -80.13], "utc": -5, "credits": [], "network_md5": "bench", "tiles": tiles}, open(out + "/tiles.json", "w"))
print(len(K.houses), "houses, triangles by level, node and material:")
for k in sorted(part): print(*k, part[k])
