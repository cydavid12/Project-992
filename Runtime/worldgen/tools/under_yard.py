"""Test yard for bridges seen from below, without the built city: the decks of the laser scan over a plain road and pavement along the set path, made by the real wg_decks.py, piers() and wg_under.py.

    python3 Runtime/worldgen/tools/under_yard.py miami OUT_DIR      OUT_DIR/<km>.glb (frame of the world), OUT_DIR/under.json
Houses, trees, kerbs and other roads are missing on purpose. Pictures: under_yard.gd.
"""
import json
import os
import sys

import numpy as np
import shapely
from shapely.geometry import LineString, box
from shapely.ops import unary_union

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import wg_common as C                                                      # noqa: E402
import wg_decks                                                            # noqa: E402
import wg_ground                                                           # noqa: E402
import wg_net as N                                                         # noqa: E402
import wg_under as U                                                       # noqa: E402

slug, out = sys.argv[1], sys.argv[2]
k, way = U.way_of(slug, 2.0)
near = LineString(way[:, :2])


def link(p, z, lo, hi, **kw):
    L = N.Link()
    n = max(4, int(LineString(p).length / 3))
    s = np.linspace(0, 1, n)
    ln = LineString(p)
    q = np.array([ln.interpolate(t, normalized=True).coords[0] for t in s])
    L.p, L.s = q, np.r_[0, np.cumsum(np.hypot(*np.diff(q, axis=0).T))]
    L.length = float(L.s[-1])
    L.t = N.tangents(q)
    L.r = np.stack([L.t[:, 1], -L.t[:, 0]], 1)
    L.z = None if z is None else np.interp(s * ln.length, np.r_[0, np.cumsum(np.hypot(*np.diff(np.asarray(p), axis=0).T))], z)
    L.ul, L.ur = np.full(n, float(lo)), np.full(n, float(hi))
    L.poly = L.strip(L.ul, L.ur)
    L.ramp, L.rail, L.pier, L.scanned, L.urban, L.layer, L.oneway, L.ways, L.name = False, [None, None], None, True, True, 1, 1, [kw["id"]], None
    for a, b in kw.items():
        setattr(L, a, b)
    return L


g = wg_ground.Ground.__new__(wg_ground.Ground)
g.D, g.seed, g.by_scan, g.way = {"slug": slug}, 1, True, way
tree = shapely.STRtree(shapely.points(way[:, :2]))
g.H = lambda q: way[tree.nearest(shapely.points(np.asarray(q, float).reshape(-1, 2))), 2] if np.asarray(q).ndim > 1 else float(way[tree.nearest(shapely.points(q)), 2])
g.links = []
for i, (a, b) in enumerate(((3250, 3560), (8850, 9130), (14640, 14940), (16280, 16660))):
    m = (k >= a) & (k <= b)
    g.links.append(link(way[m][:, :2], way[m][:, 2], -7.2, 7.2, id="road%d" % i, bridge=False, kind="primary"))
for i, b in enumerate(C.measured(slug)[0]["bridges"]):
    if "line" not in b or len(b["line"]) < 3 or LineString(np.array(b["line"])[:, :2]).distance(unary_union([shapely.LineString(l.p) for l in g.links[:4]])) > 60:
        continue
    q = np.array(b["line"], float)
    w, o = float(b.get("clear_width") or 9) / 2, float(b.get("offset") or 0)
    if (q[:, 2] - g.H(q[:, :2])).max() < 2:
        continue
    g.links.append(link(q[:, :2], q[:, 2], o - w, o + w, id="b%d" % i, bridge=True, kind=b["kind"], rail=b.get("rail") or [None, None]))
g.bridges = [l for l in g.links if l.bridge]
g.bridge_poly = unary_union([l.poly for l in g.bridges])
g.land = g.shore = box(-6000, -6000, 6000, 6000)
g.car = g.car0 = unary_union([l.poly for l in g.links if not l.bridge])
g.crossings()
for l in g.bridges:
    g.depth(l)
g.near_car = g.car.buffer(.5)
g.deck = wg_decks.Decks(g, way)
os.makedirs(out, exist_ok=True)
for i, r in enumerate(g.links[:4]):
    c = r.at(r.length / 2)
    B = box(c[0] - 200, c[1] - 200, c[0] + 200, c[1] + 200)
    m = C.Mesh()
    g.decks(m, B, 0)
    t = {a: sum(len(p[1]) for p in b) for a, b in m.parts.items()}
    gr = C.Mesh()
    s = np.arange(0, r.length, 4.0)
    for lo, hi, mat, dz in ((-7.2, 7.2, "asphalt", 0), (-12, -7.2, "pavement", .15), (7.2, 12, "pavement", .15), (-95, -12, "soil", .1), (12, 95, "soil", .1)):
        A, D = r.at(s, lo), r.at(s, hi)
        z = np.interp(s, r.s, r.z) + dz
        gr.quads(mat, np.stack([np.c_[A[:-1], z[:-1]], np.c_[D[:-1], z[:-1]], np.c_[D[1:], z[1:]], np.c_[A[1:], z[1:]]], 1), uv=np.stack([np.c_[0 * s[1:] + lo, s[:-1]], np.c_[0 * s[1:] + hi, s[:-1]], np.c_[0 * s[1:] + hi, s[1:]], np.c_[0 * s[1:] + lo, s[1:]]], 1))
    for x in np.arange(6, r.length - 6, 12.0):                              # lane dashes
        q = r.strip(-.07, .07, x, x + 3)
        v = np.array(q.exterior.coords)[:4]
        gr.add("paint", np.c_[v, np.full(4, float(np.interp(x, r.s, r.z)) + .012)], [[0, 1, 2], [0, 2, 3]], n=np.tile([0, 0, 1.], (4, 1)))
    print(i, t, C.write_glb(os.path.join(out, "site%d.glb" % i), {"ground": gr, "bridges": m}), "triangles")
json.dump({"schema": "p992.under/1", "slug": slug, "from": "test yard", "sites": U.table(slug, U.plates_built(g))}, open(os.path.join(out, "under.json"), "w"))
