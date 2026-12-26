"""Self-proof without a city: wg_paint.clear() keeps double lines whole beside the set path, cuts them square where the path crosses, and wg_laid.py finds planted faults.

    python3 Runtime/worldgen/test_lines.py
"""
import os
import sys

import numpy as np
import shapely
from shapely.geometry import LineString, Polygon

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wg_decks                                                            # noqa: E402
import wg_laid                                                             # noqa: E402
import wg_net                                                              # noqa: E402
import wg_paint                                                            # noqa: E402

BAD = []


def ok(what, good, val=""):
    print("ok  " if good else "BAD ", what, val)
    if not good:
        BAD.append(what)


class Road:
    kind, bridge, name, oneway = "tertiary", False, "Test", 0
    at, heading, strip = wg_net.Link.at, wg_net.Link.heading, wg_net.Link.strip

    def __init__(self, id, a, b):
        self.id, n = id, 41
        self.p = np.linspace(a, b, n)
        self.length = float(np.hypot(*np.subtract(b, a)))
        self.s = np.linspace(0, self.length, n)
        d = np.subtract(b, a) / self.length
        self.t = np.tile(d, (n, 1))
        self.r = np.tile([d[1], -d[0]], (n, 1))
        self.prof = [(0.0, self.length, {"lanes": [(-1.55, 3.1, -1), (1.55, 3.1, 1)], "n": 2}, False)]


class Town:
    D = {"slug": "none"}
    juncs = []
    H = staticmethod(lambda p: np.zeros(np.shape(p)[:-1]))


def run(u, edge=False):
    """Clears the double line of two roads in a row along which the path runs u(y) metres right of the middle."""
    L = [Road("a", (0, 0), (0, 200)), Road("b", (0, 200), (0, 400))]
    g = Town()
    g.links = L
    y = np.arange(0, 400, 2.0)
    P = np.c_[u(y), y, 0 * y]
    t = np.gradient(P[:, :2], axis=0)
    import wg_drive
    keep, wg_drive.path = wg_drive.path, lambda slug, step=.5: (y, P, t / np.hypot(*t.T)[:, None])
    try:
        solid = [(l.strip(o - .06, o + .06, 0, l.length), (.8, .5, .06), .2, l) for l in L for o in (-.13, .13)]
        solid += [(l.strip(2.975, 3.125, 0, l.length), (.7, .7, .7), .2, l) for l in L] if edge else []
        return wg_paint.clear(g, solid, []), wg_paint.Lanes(g)
    finally:
        wg_drive.path = keep


def across(R, y):
    """Middles of the lines met at height y."""
    x = shapely.union_all([r[0] for r in R]).intersection(LineString([(-9, y), (9, y)]))
    return [q.centroid.x for q in getattr(x, "geoms", [x]) if q.length > .05]


def main():
    Y = np.arange(1, 399, .5)
    R, A = run(lambda y: 1.55 + 0 * y)
    ok("a path in the middle of its lane changes nothing", abs(sum(r[0].area for r in R) - 2 * 400 * .12) < .01 and all(abs(across(R, y)[1] - .13) < .002 for y in Y[::20]))
    R, A = run(lambda y: 1.55 - .45 * np.exp(-((y - 197) / 9) ** 2))
    X = [across(R, y) for y in Y]
    ok("a path that leans over the line leaves both lines whole, also over the joint of two roads", all(len(x) == 2 for x in X), {len(x) for x in X})
    X = np.array(X)
    ok("they keep their distance from each other", np.abs(X[:, 1] - X[:, 0] - .26).max() < .015, round(float(np.abs(X[:, 1] - X[:, 0] - .26).max()), 4))
    ok("they bend gently: at most 1 in 15", np.abs(np.diff(X[:, 1]) / .5).max() < 1 / 15, round(float(np.abs(np.diff(X[:, 1]) / .5).max()), 3))
    ok("the car no longer stands on them", all(r[0].distance(LineString(A.p[:, :2])) > wg_paint.CAR for r in R), round(min(r[0].distance(LineString(A.p[:, :2])) for r in R), 3))
    R, A = run(lambda y: 1.55 + 1.4 * np.exp(-((y - 190) / 30) ** 2), edge=True)      # the path runs over the edge of the road
    X = [across([r for r in R if r[1][0] == r[1][2]], y) for y in Y]
    W = [shapely.union_all([r[0] for r in R if r[1][0] == r[1][2]]).intersection(LineString([(0, y), (9, y)])).length for y in Y[20:-20:20]]
    ok("an edge line goes outwards and keeps its width", all(len(x) == 1 for x in X) and min(W) > .13 and all(x[0] - np.interp(y, A.p[:, 1], A.p[:, 0]) > 1.1 for x, y in zip(X, Y)), (round(min(W), 3), round(max(x[0] for x in X), 2)))
    R, A = run(lambda y: 1.55 - 3.1 / (1 + np.exp(-(y - 100) / 4)))
    n = [len(across(R, y)) for y in Y]
    ok("where the path crosses, both lines end at the same place", set(n) == {0, 2}, {k: n.count(k) for k in set(n)})
    t = lambda *q: np.array(q, float)
    road = np.array([[[0, 0, 0], [8, 0, 0], [8, 8, .2]], [[0, 0, 0], [8, 8, .2], [0, 8, 0]]], float)
    T = wg_laid.Top(road)
    p, _ = wg_laid.inside(np.array([[[1, 1, .035], [7, 1, .16], [7, 7, .165]]], float))       # corners all above the road
    ok("a triangle is measured inside, not only at its corners", len(p) > 50 and np.isfinite(T.near(p)).all())
    ok("heights between corners are right", abs(T.near(t([4, 2, 0]))[0] - .05) < 1e-9, T.near(t([4, 2, 0])))
    from shapely.strtree import STRtree
    X, Z = np.arange(0, 41, 4.), lambda x, y: .002 * x * x - .01 * y          # a humped deck with cross fall, cells of 4 m
    cell = [np.array([(x, y, Z(x, y)) for x, y in q]) for a in X[:-1] for b in (0, 4) for q in (((a, b), (a + 4, b), (a + 4, b + 4)), ((a, b), (a + 4, b + 4), (a, b + 4)))]
    cell = np.array(cell)
    deck, D = wg_laid.Top(cell), wg_decks.Decks.__new__(wg_decks.Decks)
    tree = STRtree(shapely.polygons(cell[..., :2]))
    for what, g in (("a long line on a humped deck", shapely.box(1, 2, 39, 2.12)), ("a slanting one", Polygon([(1, 1), (38, 6), (38, 6.12), (1, 1.12)]))):
        v, f, z = D._laid(g, cell, tree)
        a, _ = wg_laid.inside(np.c_[v, z + .01][f], .1)
        h = a[:, 2] - deck.near(a)
        ok(what + " lies 1 cm above it everywhere", abs(h.min() - .01) < .0021 and abs(h.max() - .01) < .0021, (round(h.min(), 4), round(h.max(), 4), len(f)))
        ok("  and nothing of it is lost", abs(shapely.area(shapely.polygons(v[f])).sum() - g.area) < 1e-6 * 38)
    flat = cell.copy()                                                     # no cross fall, a corner of the paint on every row of the deck: the outline always fits, the long triangles between far corners do not
    flat[..., 2] = .002 * flat[..., 0] ** 2
    x = np.arange(4, 37, 4.)
    v, f, z = D._laid(Polygon(np.c_[np.r_[x, x[::-1]], np.r_[0 * x + 2, 0 * x + 2.12]]), flat, tree)
    a, _ = wg_laid.inside(np.c_[v, z + .01][f], .1)
    h = a[:, 2] - wg_laid.Top(flat).near(a)
    ok("a line with many corners is right inside too", abs(h - .01).max() < .0021, (round(h.min(), 4), round(h.max(), 4), len(f)))
    v, f, z = D._laid(shapely.box(1, 1, 2, 1.12), cell, tree)
    ok("a short line keeps its two triangles", len(f) == 2, len(f))
    q, y = np.arange(0, 100.), np.arange(0, 100.)
    strip = lambda x, a, b: np.array([[[x - .06, a, 0], [x + .06, a, 0], [x + .06, b, 0]], [[x - .06, a, 0], [x + .06, b, 0], [x - .06, b, 0]]], float)
    way, head = np.c_[0 * y, y, 0 * y], np.tile([0., 1.], (100, 1))
    whole = np.concatenate([strip(x, a, a + 10) for x in (-1.6, -1.34) for a in range(0, 100, 10)])
    ok("no hole found in whole lines", not wg_laid.broken(whole, q, way, head))
    k = ~((whole[:, :, 0].mean(1) > -1.45) & (whole[:, :, 1].min(1) == 50))
    b = wg_laid.broken(whole[k], q, way, head)
    ok("a planted hole in one of two lines is found", b and all(x[2] and 49 < x[1] < 61 for x in b), len(b))
    print("all good" if not BAD else "%d BAD" % len(BAD))
    sys.exit(bool(BAD))


if __name__ == "__main__":
    main()
