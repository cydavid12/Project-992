"""Edge and centre lines end where another road's lanes begin. Every road paints its own lines from node to node; where two roads part or join, their carriageways overlap, and without this the lines of one run slantwise over the lanes of the other.

plan_marks() calls clear(); wg_check.py calls faults(), which measures the finished plan again."""

import numpy as np
import shapely
from shapely.geometry import LineString
from shapely.strtree import STRtree

SKEW = .6                                                                  # sine of the steepest angle at which roads part or join; steeper ones cross, their lines end at the junction
LEVEL = 1.5                                                                # metres: more than this apart, one road passes over the other
CAR = 1.15                                                                 # half the width kept free of lines along the set path
YIELD = .6                                                                 # a line that comes closer to the set path than CAR by less than this steps aside instead of being cut
TAPER = 24.0                                                               # metres over which it does so, before and behind


def height(G, l, xy):
    return float(np.interp(shapely.line_locate_point(LineString(l.p), shapely.points(xy)), l.s, l.z)) if l.bridge else float(G.H(np.array([xy]))[0])


class Lanes:
    """The driven lanes of every road, without their outermost strips, and the set path."""

    def __init__(self, G, margin=.3):
        self.G, self.L, Q = G, [], []
        for l in G.links:
            if l.kind == "service":
                continue
            for a, b, p, rev in l.prof:
                e = [((-u if rev else u) - w / 2, (-u if rev else u) + w / 2) for u, w, _ in p["lanes"]]
                q = l.strip(min(x[0] for x in e) + margin, max(x[1] for x in e) - margin, a, b)
                if not q.is_empty:
                    Q.append(q)
                    self.L.append((l, p["n"]))
        self.Q, self.tree = Q, STRtree(Q)
        self.way = []
        import wg_drive
        w = wg_drive.path(G.D["slug"], 2.0)
        if w is not None:
            self.p, self.t = w[1], w[2]
            self.s = w[0]
            c = [LineString(self.p[k:k + 11, :2]) for k in range(0, len(self.p) - 1, 10)]
            self.way = [x.buffer(CAR, cap_style=2, join_style=2) if x.length > .1 else x for x in c]
        self.wt = STRtree(self.way)

    def others(self, g, l, lesser=False):
        """Lanes of other roads that this line runs over at a small angle on the same level. lesser: only of roads that rank higher, so that one set of lane dashes stays."""
        out = []
        c = np.asarray(g.representative_point().coords[0])
        for i in self.tree.query(g, predicate="intersects"):
            o, n = self.L[i]
            if o is l:
                continue
            x = np.asarray(g.intersection(self.Q[i]).representative_point().coords[0])
            h, k = (q.heading(float(shapely.line_locate_point(LineString(q.p), shapely.points(x)))) for q in (l, o))
            if abs(h[0] * k[1] - h[1] * k[0]) > SKEW * np.hypot(*h) * np.hypot(*k):
                continue
            if lesser and self.rank(l) >= self.rank(o):
                continue
            if abs(height(self.G, l, x) - height(self.G, o, x)) < LEVEL:
                out.append(self.Q[i])
        return out

    def rank(self, l):
        return (not l.kind.endswith("_link"), max(p["n"] for _, _, p, _ in l.prof), l.length, l.id)

    def path(self, g, l):
        out = []
        for i in self.wt.query(g, predicate="intersects"):
            x = np.asarray(g.intersection(self.way[i]).representative_point().coords[0])
            k = i * 10 + int(np.hypot(*(self.p[i * 10:i * 10 + 11, :2] - x).T).argmin())
            if abs(self.p[k, 2] - height(self.G, l, x)) < LEVEL:
                out.append(self.way[i])
        return out


def aside(A, solid, step=2.0):
    """Lines the set path only grazes step aside: the driver keeps his lane, but the drawn path leans over the line by a hand's breadth here and there, and cutting the line there tore holes of some metres into one of two
    yellow lines. Returns f(polygon, link) -> polygon. How far is worked out along the path, not along the road, so a line stays whole where two roads of the map meet. Where the path really crosses a line, nothing moves."""
    if not A.way:
        return lambda g, l: g
    from scipy.spatial import cKDTree
    kt = cKDTree(A.p[:, :2])
    r = np.stack([A.t[:, 1], -A.t[:, 0]], 1)
    n = len(A.p)

    def beside(xy):
        d, k = kt.query(xy)
        return d, k, ((xy - A.p[k, :2]) * r[k]).sum(1)

    lean = np.zeros((2, n))
    for g, c, w, l in solid:
        if len(A.wt.query(g, predicate="intersects")):
            v = shapely.get_coordinates(shapely.segmentize(g, .5))
            d, k, u = beside(v)
            o = d < CAR + .04
            if o.any() and abs(A.p[k[o][0], 2] - height(A.G, l, v[o][0])) < LEVEL:
                np.maximum.at(lean, ((u[o] > 0).astype(int), k[o]), CAR + .04 - np.abs(u[o]))
    both = lean.max(0) > 0
    e = np.flatnonzero(np.diff(np.r_[0, (both | np.roll(both, 1) | np.roll(both, -1)).astype(int), 0]))
    for a, b in zip(e[::2], e[1::2]):                                      # one place where path and line touch
        if lean[:, a:b].max() > YIELD:
            lean[:, a:b] = 0
    m = int(TAPER / step)
    h = np.cos(np.arange(-m, m + 1) / (m + 1) * np.pi / 2) ** 2
    far = np.max([np.roll(lean, i, 1) * q for i, q in zip(range(-m, m + 1), h)], 0)

    def move(g, l):
        c = shapely.get_coordinates(g)
        d, k, u = beside(c)
        near = d < 3.2 + 6                                                 # corners of a long straight line lie far apart
        if not near.any() or not far[:, np.unique(np.clip(k[:, None] + np.arange(-m, m + 1), 0, n - 1))].any():
            return g
        q = shapely.segmentize(g, 1.0)
        c = shapely.get_coordinates(q)
        d, k, u = beside(c)
        s = far[(u > 0).astype(int), k] * np.clip((3.2 - d) / 1.2, 0, 1)
        if s.max() < .004 or abs(A.p[k[s.argmax()], 2] - height(A.G, l, c[s.argmax()])) >= LEVEL:
            return g
        q = shapely.set_coordinates(q, c + r[k] * (np.sign(u) * s)[:, None])
        q = q if q.is_valid else q.buffer(0)
        return q.simplify(.004)
    return move


def holes(g, l, cut, step=.5):
    """Stations of link l where more than half of the width of line g lies on `cut`: [(from, to)]."""
    ln = LineString(l.p)
    x = g.intersection(cut)
    if x.is_empty:
        return []
    s = shapely.line_locate_point(ln, shapely.points(shapely.get_coordinates(x)))
    out = []
    n = max(1, int(np.ceil((s.max() - s.min()) / step)))
    e = np.linspace(s.min(), s.max(), n + 1)
    for a, b in zip(e, e[1:]):
        if b - a < .02:
            continue
        p = g.intersection(l.strip(-40, 40, a, b))
        if p.area > 0 and p.intersection(cut).area > .5 * p.area:
            if out and a - out[-1][1] < 1e-6:
                out[-1][1] = b
            else:
                out.append([a, b])
    return out


def clear(G, solid, dashes, stops=()):
    """The lines that may stay. solid: edge and centre lines, dashes: lane borders, stops: stop lines; all lists of (polygon, colour, wear, link)."""
    A, R = Lanes(G), []
    move = aside(A, solid)
    solid = [(move(g, l), c, w, l) for g, c, w, l in solid if not g.is_empty]
    gone = {}                                                               # solid lines end square, and the two of a double line at the same place
    for i, (g, c, w, l) in enumerate(solid):
        cut = A.others(g, l) + A.path(g, l)
        if cut:
            h = holes(g, l, shapely.union_all(cut))
            if h:
                gone[i] = h
    by = {}
    for i, x in enumerate(solid):
        by.setdefault(x[3].id, []).append(i)
    for i in list(gone):
        for j in by[solid[i][3].id]:
            if j != i and solid[j][0].distance(solid[i][0]) < .2:
                gone.setdefault(j, [])
                gone[j] = gone[j] + [h for h in gone[i] if h not in gone[j]]
    for i, (g, c, w, l) in enumerate(solid):
        if i in gone:
            n = g.difference(shapely.union_all([l.strip(-40, 40, a, b) for a, b in gone[i]]))
            R += [(p, c, w, l, True) for p in getattr(n, "geoms", [n]) if p.geom_type == "Polygon" and (p.length > 3.2 or p.area > .98 * g.area)]      # no crumbs, but a short piece that was not cut stays
        else:
            R.append((g, c, w, l, True))
    for kind, M in ((1, dashes), (2, stops)):
        for g, c, w, l in M:
            if g.is_empty:
                continue
            cut = A.others(g, l, kind)
            if cut:
                n = g.difference(shapely.union_all(cut))
                q = [p for p in getattr(n, "geoms", [n]) if p.geom_type == "Polygon" and p.length > (4.0 if kind == 1 else 3.2)]      # no crumbs: half a dash is none
                if kind == 1 and sum(p.area for p in q) < .7 * g.area:
                    q = []
                R += [(p, c, w, l, False) for p in q]
            else:
                R.append((g, c, w, l, False))
    return R


def faults(G, marks, fault, area=None):
    """Edge or centre paint on a lane that goes on, along the set path (60 m to each side) and under the car itself. Counted once per road and 100 m."""
    A = Lanes(G, .45)
    if not A.way:
        return {}
    near = LineString(A.p[:, :2]).buffer(60)
    shapely.prepare(near)
    seen, n = {}, 0
    for g, c, w, l in marks:
        if not near.intersects(g) or area is not None and not area.intersects(g):
            continue
        n += 1
        for kind, cut in (("line across a lane", A.others(g, l)), ("line under the car", [q.buffer(-.15) for q in A.path(g, l)])):
            if cut:
                q = g.intersection(shapely.union_all(cut))
                if q.length / 2 > .5:
                    x = np.asarray(q.representative_point().coords[0])
                    k = int(np.hypot(*(A.p[:, :2] - x).T).argmin())
                    f = seen.setdefault((kind, l.id, int(A.s[k] // 100)), [x, A.s[k], 0.0])
                    f[2] += q.length / 2
    for (kind, i, _), (x, s, m) in seen.items():
        fault(kind, x.round().tolist(), f"{G.link(i).name or i}: {m:.0f} m of edge or centre line at km {s / 1000:.2f}")
    return {"lines looked at": n, **{k: sum(q[0] == k for q in seen) for k in ("line across a lane", "line under the car")}}
