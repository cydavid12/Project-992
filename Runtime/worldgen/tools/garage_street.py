"""A made-up street with every kind of parking, built by the real City class without any geodata: bench for the pictures (garage_street.sh) and ground for test_garages.py.
x east, y north; carriageway -6..6, kerbs at y = 6 and -6, pavement 4 m, house fronts at y = 10 looking south and at y = -10 looking north."""
import os
import sys
from types import SimpleNamespace as NS

import numpy as np
from shapely.geometry import LineString, Polygon, box

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import wg_buildings as B                                                    # noqa: E402
import wg_common as C                                                      # noqa: E402
import wg_garages as W                                                     # noqa: E402

X0, X1 = -150, 260


class Link(NS):
    def at(self, s, u=0.0):
        return np.array([X0 + s, -u])


class Ground:
    def __init__(self, blds, over=None):
        self.D = dict(slug="bench", seed=992, detail_box=[X0, -200, X1, 200], commercial_streets=[], garages=dict(podium=1.0, carport=1.0, gate=1.0, valet=30), **(over or {}))
        p = np.array([[X0, 0.], [X1, 0.]])
        self.links = [Link(id="s", name=self.D.get("street", "A Street"), kind="secondary", p=p, length=float(X1 - X0))]
        self.car, self.shore, self.urban, self.paved, self.bridge_poly = box(X0, -6, X1, 6), box(X0 - 50, -300, X1 + 50, 300), box(X0, -200, X1, 200), Polygon(), Polygon()
        self.P = NS(buildings=blds, terrain=[None])
        self.ramps = np.zeros((0, 2))
        self.bays = [dict(xy=[float(x), s * 4.9], yaw=0.0, link="s") for x in np.arange(X0 + 5, X1 - 5, 6.7) for s in (1, -1)]

    def H(self, q):
        return np.zeros(np.shape(q)[:-1])

    def kerb_h(self, q):
        q = np.asarray(q)
        return np.where(np.abs(q[..., 1]) > 6, .15, 0.0)


def bld(i, x0, x1, y0, y1, height, kind="yes"):
    return dict(id=i, rings=[[(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)]], height=height, kind=kind, height_from="height", floors=None, min_height=None, has_parts=False, ground=[0.0], extra=None)


def city(blds, items=(), **over):
    g = Ground(blds, over)
    B.OWN["bench"] = None
    C.path_line, keep = (lambda d: LineString([(X0, 0), (X1, 0)])), C.path_line
    try:
        k = B.City(g)
        W.prepare(g, k, items, quiet=True)
    finally:
        C.path_line = keep
    return g, k


KINDS = ["solid", "cable", "fins", "sheet", "block", "louvre"]


def street():
    b = [bld("g%d" % i, i * 42 - 120, i * 42 - 120 + 38, 10, 44, 16.5 + (i % 3), "parking") for i in range(6)]
    b += [bld("tower", 135, 175, 10, 40, 120), bld("block", 178, 200, 10, 26, 10), bld("villa", 210, 226, 10, 24, 7.5)]
    b += [bld("o%d" % i, i * 30 - 130, i * 30 - 107, -30, -10, 10.5) for i in range(9)]
    g, k = city(b)
    for i in range(6):                                                     # one of each kind
        h = next(h for h in k.houses if h.id == "g%d" % i)
        h.deck.update(kind=i, sill=[1.07, .22, .3, .3, .3, .3][i], tint=C.srgb(["d9d5cb", "e6e2d8", "d9d8d2", "b9b2a4", "e4e0d6", "8e9291"][i]))
    return g, k


if __name__ == "__main__":
    out = sys.argv[1]
    g, k = street()
    for lod in (0, 1):
        m = C.Mesh()
        for h in k.houses:
            q = k.build(h, lod)
            if not lod or h.id[0] != "o":
                print(lod, h.id, h.style, "n", h.n, "tris", q.tris(), {a: sum(len(p[1]) for p in v) for a, v in q.parts.items()}, "way" if h.way else "", "gate" if h.gate else "", "valet" if h.valet else "")
            m.merge(q)
        r = C.Mesh()
        for a, y0, y1, z in (("road", -6, 6, 0), ("walk", 6, 60, .15), ("walk", -60, -6, .15)):
            r.quads(a, np.array([[[X0, y0, z], [X1, y0, z], [X1, y1, z], [X0, y1, z]]], float), uv=np.array([[X0, y0], [X1, y0], [X1, y1], [X0, y1]], float), col=(.13, .13, .125, .9) if a == "road" else (.42, .39, .36, .9))
        r.quads("walk", np.array([[[X0, 6, 0], [X1, 6, 0], [X1, 6, .15], [X0, 6, .15]]], float), col=(.42, .40, .36, .9))
        C.write_glb(os.path.join(out, "street_%d.glb" % lod), {"houses": m, "ground": r})
