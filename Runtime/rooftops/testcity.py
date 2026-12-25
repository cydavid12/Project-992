"""Stand-in for buildings.json where no city is built: roofs that the repository itself knows. Never for the app."""
import os
import struct
import sys

import numpy as np
from shapely.geometry import Polygon
from shapely.ops import unary_union


def towers(root):
    """Flat roofs of Runtime/skyline/pack.bin, as outlines."""
    f = open(os.path.join(root, "Runtime/skyline/pack.bin"), "rb").read()
    assert f[:4] == b"SKY1"
    ns = struct.unpack_from("<I", f, 8)[0]
    o, out = 4 + 4 * 8, {}
    for _ in range(ns):
        nv, ni = struct.unpack_from("<II", f, o)
        o += 8
        if not nv:
            continue
        V = np.frombuffer(f, "<f4", nv * 12, o).reshape(-1, 12)
        o += nv * 48
        I = np.frombuffer(f, "<u4", ni, o).reshape(-1, 3)
        o += ni * 4
        for t in V[I]:
            if (t[:, 4] > .95).all():
                p = Polygon(np.c_[t[:, 0], -t[:, 2]])
                if p.area > .5:
                    out.setdefault(round(float(t[0, 1]), 1), []).append(p)
    for z, q in out.items():
        g = unary_union([p.buffer(.01) for p in q])
        for p in getattr(g, "geoms", [g]):
            p = p.simplify(.3)
            if p.area > 90 and z > 8:
                yield p, z


def city(root, scan):
    B, n = [], 0
    for id_, s in scan.items():
        for i, v in enumerate(s.get("vol", [])):
            if "poly" in v:
                p = Polygon(v["poly"]).buffer(0)
                if p.geom_type == "Polygon" and p.area > 40:
                    H = v["z"] - 1.5
                    B.append(dict(id="%s#%d" % (id_, i), footprint=np.asarray(p.exterior.coords).round(2).tolist(), base=1.5, roof=v["z"], top=round(v["z"] + max(.18, s.get("par", .5)), 2), style="condo" if H > 26 else "deco" if p.centroid.x > 2000 else "apart"))
    for p, z in towers(root):
        if -4200 < p.centroid.x < 3900 and -5700 < p.centroid.y < 5700:
            n += 1
            B.append(dict(id="t%d" % n, footprint=np.asarray(p.exterior.coords).round(2).tolist(), base=1.5, roof=z, top=round(z + .9, 2), style="glass" if n % 5 < 2 and p.centroid.x < 0 else "condo"))
    return B
