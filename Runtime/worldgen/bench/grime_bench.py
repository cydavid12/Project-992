"""The invented street of test_grime.py: houses, kerbs and barriers built by the real code of the factory, no city needed. Pictures: wall_shot.gd."""
import os, sys, types
import numpy as np
from shapely.geometry import LineString, Polygon, box
HERE = os.path.dirname(os.path.abspath(__file__)); WG = os.path.dirname(HERE); ROOT = os.path.normpath(os.path.join(WG, "..", "..")); sys.path.insert(0, WG)
import wg_common as C
import wg_buildings as WB
import wg_grime as GR
#        x from, width, depth, side of the street (1 north), height, floors
HOUSES = [(0, 21, 16, 1, 10.4), (24, 13, 14, 1, 7.4), (39, 27, 15, 1, 13.5), (69, 16, 13, 1, 7.6), (88, 24, 18, 1, 34.0), (0, 17, 14, -1, 7.2), (20, 25, 15, -1, 10.6), (48, 12, 12, -1, 4.6), (63, 22, 16, -1, 13.2), (88, 19, 14, -1, 10.1)]


class Link:
    def __init__(self, name, p): self.name, self.kind, self.p = name, "secondary", np.array(p, float); self.length = LineString(p).length
    def at(self, s, u=0.0): return np.array(LineString(self.p).interpolate(s).coords[0])


def ground():
    D = {**C.district("miami"), "detail_box": [-500, -500, 500, 500], "commercial_zones": [], "commercial_streets": ["Shop Street"], "slug": "miami"}; D.pop("skyline", None); D.pop("glass_zone", None)
    g = types.SimpleNamespace(D=D, bridges=[])
    B = []
    for i, (x, w, d, s, h) in enumerate(HOUSES):
        y = (10.2, 10.2 + d) if s > 0 else (-10.2 - d, -10.2)
        B.append(dict(id="bench-%02d" % i, rings=[list(box(x, y[0], x + w, y[1]).exterior.coords)], height=h, kind="building", height_from="height", has_parts=False, floors=None, ground=[0.0] * 5))
    g.links = [Link("Quiet Street", [(-60, 0), (62, 0)]), Link("Shop Street", [(62, 0), (180, 0)])]
    g.P = types.SimpleNamespace(buildings=B); g.car = box(-80, -6, 200, 6); g.bridge_poly = Polygon(); g.urban = box(-500, -500, 500, 500); g.paved = Polygon(); g.kerbed = lambda: g.urban
    g.H = lambda q: 0.0 if np.ndim(q) == 1 else np.zeros(len(q)); g.kerb_h = lambda q: np.full(len(q), .15)
    return g


def city():
    keep, C.measured = C.measured, lambda slug: ({}, {})
    try: return WB.City(ground())
    finally: C.measured = keep


def sweep(m, mat, a, b, n, prof, h=1.0, **kw):
    """A profile [(outwards, up)] drawn along points a -> b, like wg_ground.kerbs and barriers."""
    s = np.r_[0, np.cumsum(np.hypot(*(b - a).T))]
    for (o0, h0), (o1, h1) in zip(prof, prof[1:]):
        P = lambda q, o, z: np.c_[q + n * o, np.full(len(q), z)]
        m.quads(mat, np.stack([P(b, o0, h0), P(a, o0, h0), P(a, o1, h1), P(b, o1, h1)], 1), uv=np.stack([np.c_[s[1:], 0 * s[1:] + h0], np.c_[s[:-1], 0 * s[1:] + h0], np.c_[s[:-1], 0 * s[1:] + h1], np.c_[s[1:], 0 * s[1:] + h1]], 1), **kw)


def street(m, r):
    x = np.arange(-60, 150, 3.7)
    K = [(0, 0), (.012, .0825), (.03, .129), (.06, .147), (.09, .15), (.15, .15)]
    for s in (1, -1):
        a = np.c_[x[:-1], np.full(len(x) - 1, 6.0 * s)] if s < 0 else np.c_[x[1:], np.full(len(x) - 1, 6.0)]
        b = np.c_[x[1:], np.full(len(x) - 1, 6.0 * s)] if s < 0 else np.c_[x[:-1], np.full(len(x) - 1, 6.0)]
        if s > 0: a, b = a[::-1], b[::-1]
        sweep(m, "kerb", a, b, np.array([0.0, s]), K)
    P = [(.35, -.15), (.35, .08), (.52, .33), (.58, 1.0), (.76, 1.0), (.99, .33), (1.0, -.3)]
    x = np.arange(-60, -14, 3.4); a, b = np.c_[x[1:], np.full(len(x) - 1, 5.0)][::-1], np.c_[x[:-1], np.full(len(x) - 1, 5.0)][::-1]
    sweep(m, "barrier", a, b, np.array([0.0, 1.0]), P, col=(.62, .60, .55, .8), uv2=(1.4, 0))
    GR.edges(m, r, m)
