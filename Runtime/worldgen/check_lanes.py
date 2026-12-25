"""Do the director's lanes lie on our carriageways? python3 Runtime/worldgen/check_lanes.py miami miami-core   (needs cache/director/<place>/net.xml)"""
import os
import sys
import xml.etree.ElementTree as ET

import numpy as np
import shapely

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wg_common as C                                                      # noqa: E402
import wg_state                                                            # noqa: E402
from scipy.spatial import cKDTree                                          # noqa: E402
from shapely.geometry import Polygon                                       # noqa: E402

g, _ = wg_state.load(sys.argv[1])
P, D, K = [], [], []
for l in g.links:
    if l.kind == "service":
        continue
    for a, b, p, rev in l.prof:
        for u, w, d in p["lanes"]:
            s = np.arange(a, b, 1.0)
            if d and len(s):
                P.append(l.at(s, -u if rev else u))
                t = np.stack([np.interp(s, l.s, l.t[:, i]) for i in (0, 1)], 1) * (-d if rev else d)
                D.append(t)
P, D = np.concatenate(P), np.concatenate(D)
tree = cKDTree(P)
road = g.car.union(g.bridge_poly)
shapely.prepare(road)
B = Polygon.from_bounds(*g.D["detail_box"])
R = ET.parse(os.path.join(C.ROOT, "cache", "director", sys.argv[2], "net.xml")).getroot()
rows, off = [], []
for e in R.findall("edge"):
    if e.get("function") == "internal":
        continue
    for l in e.findall("lane"):
        q = np.array([[float(v) for v in p.split(",")[:2]] for p in l.get("shape").split()])
        s = np.r_[0, np.cumsum(np.hypot(*np.diff(q, axis=0).T))]
        t = np.arange(5, s[-1] - 5, 4.0)
        if not len(t):
            continue
        x = np.stack([np.interp(t, s, q[:, i]) for i in (0, 1)], 1)
        h = np.gradient(x, axis=0) if len(x) > 1 else np.zeros_like(x)
        ok = shapely.contains_xy(B, x[:, 0], x[:, 1])
        d, i = tree.query(x, k=12)
        same = (D[i] * h[:, None]).sum(-1) > 0
        d = np.where(same, d, 9).min(1)
        rows.append(np.c_[d, ok])
        out = ok & ~shapely.contains_xy(road, x[:, 0], x[:, 1])
        if out.any():
            off.append((int(out.sum()), l.get("id"), x[out][0].round().tolist()))
r = np.concatenate(rows)
r = r[r[:, 1] > 0, 0]
print(f"{len(r)} points on the director's lanes: distance to our nearest lane centre in the same direction, median {np.median(r):.2f} m, 90 % {np.percentile(r, 90):.2f} m, over 1 m {100 * np.mean(r > 1):.1f} %")
print("points off our carriageway:", sum(o[0] for o in off), sorted(off, reverse=True)[:8])
