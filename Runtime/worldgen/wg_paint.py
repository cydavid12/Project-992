"""Edge and centre lines end where another road's lanes begin. Every road paints its own lines from node to node; where two roads part or join, their carriageways overlap, and without this the lines of one run slantwise over the lanes of the other.

plan_marks() calls clear(); wg_check.py calls faults(), which measures the finished plan again."""

import numpy as np
import shapely
from shapely.geometry import LineString, Polygon
from shapely.strtree import STRtree

SKEW = .6                                                                  # sine of the steepest angle at which roads part or join; steeper ones cross, their lines end at the junction
LEVEL = 1.5                                                                # metres: more than this apart, one road passes over the other
TAIL = 14.0                                                                # the last metres of a ramp
CAR = 1.15                                                                 # half the width kept free of lines along the set path
YIELD = .6                                                                 # a line that comes closer to the set path than CAR by less than this steps aside instead of being cut
EDGE = 2.7                                                                 # the same for a line at the edge of the road, which has no lane behind it
TAPER = 24.0                                                               # metres over which it does so, before and behind


def height(G, l, xy):
    return float(np.interp(shapely.line_locate_point(LineString(l.p), shapely.points(xy)), l.s, l.z)) if l.bridge else float(G.H(np.array([xy]))[0])


class Lanes:
    """The driven lanes of every road, without their outermost strips, and the set path. short: metres left out at both ends of a road, where several roads fan out from one point of the map."""

    def __init__(self, G, margin=.3, short=0.0):
        self.G, self.L, Q = G, [], []
        for l in G.links:
            if l.kind == "service":
                continue
            for a, b, p, rev in l.prof:
                e = [((-u if rev else u) - w / 2, (-u if rev else u) + w / 2) for u, w, _ in p["lanes"]]
                q = l.strip(min(x[0] for x in e) + margin, max(x[1] for x in e) - margin, max(a, short), min(b, l.length - short))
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

    def others(self, g, l, lesser=False, ramps=False):
        """Lanes of other roads that this line runs over at a small angle on the same level. ramps: only those of ramps. lesser: only of roads that rank higher, so that one set of lane dashes stays."""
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
            if o.oneway and not l.oneway:                                  # a ramp's map line runs to the middle of the street it joins, its cars do not
                q = shapely.line_locate_point(LineString(o.p), shapely.points(x))
                e = 0 if q < TAIL else -1 if q > o.length - TAIL else None
                if e is not None and LineString(l.p).distance(shapely.Point(o.p[e])) < 1:
                    continue
            if abs(height(self.G, l, x) - height(self.G, o, x)) < LEVEL:
                if not ramps or o.kind.endswith("_link"):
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


def edge_of(g, l):
    """-1 for a line at the left edge of all lanes of its road, 1 at the right edge, 0 between lanes."""
    c = shapely.get_coordinates(g)
    s = shapely.line_locate_point(LineString(l.p), shapely.points(c))
    m = float(np.median(s))
    for a, b, p, rev in l.prof:
        if a <= m <= b:
            break
    o = l.at(m)
    k = np.argsort(np.abs(s - m))[:2]
    u = float(((c[k] - o) @ np.array([np.interp(m, l.s, l.r[:, i]) for i in (0, 1)])).mean())
    e = [((-x if rev else x) - w / 2, (-x if rev else x) + w / 2) for x, w, _ in p["lanes"]]
    return 1 if u > max(x[1] for x in e) - .5 else -1 if u < min(x[0] for x in e) + .5 else 0


def aside(A, solid, step=2.0):
    """Lines the set path only grazes step aside: the driver keeps his lane, but the drawn path leans over the line by a hand's breadth here and there, and cutting the line there tore holes of some metres into one of two
    yellow lines. Returns f(polygon, link) -> polygon. How far is worked out along the path, not along the road, so a line stays whole where two roads of the map meet. Where the path really crosses a line between lanes, nothing moves.
    A line at the edge of the road goes outwards, also when the path runs on it or a little beyond: there is no lane behind it."""
    if not A.way:
        move = lambda g, l, e=0: g
        move.inside = lambda M: {}
        return move
    from scipy.spatial import cKDTree
    kt = cKDTree(A.p[:, :2])
    r = np.stack([A.t[:, 1], -A.t[:, 0]], 1)
    n = len(A.p)

    def beside(xy):
        d, k = kt.query(xy)
        return d, k, ((xy - A.p[k, :2]) * r[k]).sum(1)

    def out(l, xy, k, e):
        """Side of the path (1 right) on which the outside of an edge line lies."""
        h = np.array([l.heading(float(q)) for q in shapely.line_locate_point(LineString(l.p), shapely.points(xy))])
        return np.sign((h * A.t[k]).sum(1)) * e

    lean, rim = np.zeros((2, n)), np.zeros((2, n))
    for g, c, w, l, e in solid:
        if A.wt.query(g, predicate="dwithin", distance=.3 if not e else EDGE - CAR).size:
            v = shapely.get_coordinates(shapely.segmentize(g, .5))
            d, k, u = beside(v)
            o = d < (CAR + .04 if not e else EDGE)
            if o.any() and abs(A.p[k[o][0], 2] - height(A.G, l, v[o][0])) < LEVEL:
                if e:
                    x = u[o] * (sg := out(l, v[o], k[o], e))
                    q = (x > CAR + .04 - EDGE) & (sg != 0) & (x < CAR + .04)
                    np.maximum.at(rim, ((sg[q] > 0).astype(int), k[o][q]), CAR + .04 - x[q])
                else:
                    np.maximum.at(lean, ((u[o] > 0).astype(int), k[o]), CAR + .04 - np.abs(u[o]))
    both = lean.max(0) > 0
    e = np.flatnonzero(np.diff(np.r_[0, (both | np.roll(both, 1) | np.roll(both, -1)).astype(int), 0]))
    for a, b in zip(e[::2], e[1::2]):                                      # one place where path and line touch
        if lean[:, a:b].max() > YIELD:
            lean[:, a:b] = 0
    m = int(TAPER / step)
    h = np.cos(np.arange(-m, m + 1) / (m + 1) * np.pi / 2) ** 2
    spread = lambda x: np.max([np.roll(x, i, 1) * q for i, q in zip(range(-m, m + 1), h)], 0)
    far, wide = spread(lean), spread(rim)

    def move(g, l, e=0):
        c = shapely.get_coordinates(g)
        d, k, u = beside(c)
        near = d < 3.2 + 6                                                 # corners of a long straight line lie far apart
        F = wide if e else far
        if not near.any() or not F[:, np.unique(np.clip(k[:, None] + np.arange(-m, m + 1), 0, n - 1))].any():
            return g
        q = shapely.segmentize(g, 1.0)
        c = shapely.get_coordinates(q)
        d, k, u = beside(c)
        sg = out(l, c, k, e) if e else np.sign(u)
        x = u * sg
        if e:                                                              # as far as the car needs and no farther: the parapet is near
            a = shapely.line_locate_point(LineString(l.p), shapely.points(c))
            w = ((c - l.at(a)) * np.stack([np.interp(a, l.s, l.r[:, i]) for i in (0, 1)], 1)).sum(1) * e      # both sides of the line go equally far, or it would lose its width
            y = CAR + .04 - x + np.where(w > (w.min() + w.max()) / 2, np.ptp(w), 0)
            s = .5 * (y + np.hypot(y, .15)) * (F[(sg > 0).astype(int), k] > 0) * (d < 6) * (x > CAR - EDGE - .1)
        else:
            s = F[(sg > 0).astype(int), k] * np.clip((3.2 - np.abs(x)) / 1.2, 0, 1) * (d < 6)
        if s.max() < .004 or abs(A.p[k[s.argmax()], 2] - height(A.G, l, c[s.argmax()])) >= LEVEL:
            return g
        q = shapely.set_coordinates(q, c + r[k] * (sg * s)[:, None])
        q = q if q.is_valid else q.buffer(0)
        return q.simplify(.004)

    def inside(M):
        """Where a ramp runs in, two roads draw their edge beside the car. Only the outer one stays: {number of the line: [(from, to)] to take out}."""
        top, seen = np.zeros((2, n)), []
        for i, (g, c, w, l, e) in enumerate(M):
            if not e or not A.wt.query(g, predicate="dwithin", distance=3.0).size:
                continue
            v = shapely.get_coordinates(shapely.segmentize(g, .5))
            d, k, u = beside(v)
            sg = out(l, v, k, e)
            x = u * sg
            o = (d < 4.2) & (x > .4) & (sg != 0)
            if o.any() and abs(A.p[k[o][0], 2] - height(A.G, l, v[o][0])) < LEVEL:
                np.maximum.at(top, ((sg[o] > 0).astype(int), k[o]), x[o])
                seen.append((i, l, v[o], k[o], (sg[o] > 0).astype(int), x[o]))
        r = {}
        for i, l, v, k, side, x in seen:
            o = x < np.minimum(np.minimum(top[side, k], top[side, (k + 1) % n]), top[side, k - 1]) - .45
            if o.any():
                s = np.unique(np.round(shapely.line_locate_point(LineString(l.p), shapely.points(v[o])), 1))
                for q in np.split(s, np.flatnonzero(np.diff(s) > 1.5) + 1):
                    if q[-1] - q[0] > 1:
                        r.setdefault(i, []).append([q[0] - .3, q[-1] + .3])
        return r
    move.inside = inside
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


def between(G):
    """Short map pieces inside a junction: {link id: [(from, to)] without lines}. The lines stop before the street that joins; what is left under nine metres goes."""
    at, out = {}, {}
    key = lambda p: (round(float(p[0]), 1), round(float(p[1]), 1))
    inner = {i for j in G.juncs for i in j["inner"]}
    if not inner:
        return out
    for l in G.links:
        if l.kind != "service":
            for e in (0, -1):
                at.setdefault(key(l.p[e]), []).append((l, e))
    for l in G.links:
        if l.id not in inner or l.bridge or l.kind == "service":
            continue
        lo, hi = 0.0, l.length
        for e in (0, -1):
            h = l.heading(l.s[e])
            w = [max(abs(float(o.ul[k])), abs(float(o.ur[k]))) + 1.2 for o, k in at.get(key(l.p[e]), ()) if o is not l and abs(h[0] * o.heading(o.s[k])[1] - h[1] * o.heading(o.s[k])[0]) > SKEW]
            if w:
                lo, hi = (max(w), hi) if e == 0 else (lo, l.length - max(w))
        out[l.id] = [(-1.0, l.length + 1)] if hi - lo < 9 else [q for q in ((-1.0, lo), (hi, l.length + 1)) if 0 < q[1] and q[0] < l.length and q[1] - q[0] > 1.01]
    return out


def join(G, A, F, R, reach=45.0):
    """Ends of solid lines that face each other with no junction between them are tied together in a smooth bend: where the map cuts a road in two pieces with other lanes, a line used to stop and go on up to four metres beside. R: list of
    [polygon, colour, wear, link, edge], changed in place; only near the set path. F: the lanes a bend may not run over. Returns the number of places."""
    if not A.way:
        return 0
    way = shapely.STRtree(A.way)
    area = STRtree([j["area"] for j in G.juncs]) if G.juncs else None
    E, near = [], [i for i, x in enumerate(R) if way.query(x[0], predicate="dwithin", distance=26).size]
    yellow = lambda c: c[2] < .1
    tree = STRtree([R[i][0] for i in near])

    def band(g, l, s):
        q = g.intersection(l.strip(-40, 40, max(0, s - .1), min(l.length, s + .1)))
        return None if q.is_empty else np.asarray(q.centroid.coords[0])

    for n, i in enumerate(near):
        g, c, w, l, e = R[i]
        x = shapely.get_coordinates(g)
        s = shapely.line_locate_point(LineString(l.p), shapely.points(x))
        for sg, s0 in ((-1, s.min()), (1, s.max())):
            if s.max() - s.min() < 6:
                continue
            p, q = band(g, l, s0 - sg * .1), band(g, l, s0 - sg * 3.0)
            if p is None or q is None:
                continue
            d = (p - q) / max(np.hypot(*(p - q)), 1e-9)
            t = shapely.Point(p + d * .25).buffer(.06)
            if any(near[k] != i and yellow(R[near[k]][1]) == yellow(c) for k in tree.query(t, predicate="intersects")):       # goes on
                continue
            E.append([i, p, d, sg, float(s0), l, yellow(c), e])
    U, used = [], set()                                                      # the two of a double line go together
    for a, x in enumerate(E):
        if a in used:
            continue
        o = [b for b in range(a + 1, len(E)) if b not in used and x[6] and E[b][6] and E[b][5] is x[5] and E[b][3] == x[3] and abs(E[b][4] - x[4]) < .8 and .18 < np.hypot(*(E[b][1] - x[1])) < .4]
        m = [a] + o[:1]
        used.update(m)
        r = np.array([x[2][1], -x[2][0]])
        m.sort(key=lambda k: float(E[k][1] @ r))                                # from left to right, looking outwards
        U.append((m, np.mean([E[k][1] for k in m], 0), x[2], x[6], x[7]))
    best = {}
    for a, (m, p, d, y, e) in enumerate(U):
        c = []
        for b, (m2, p2, d2, y2, e2) in enumerate(U):
            v = p2 - p
            L = np.hypot(*v)
            if a == b or len(m) != len(m2) or y != y2 or not .15 < L < reach or d @ d2 > -.7:
                continue
            side = abs(d[0] * v[1] - d[1] * v[0])
            if (d @ v > .5 * L or L < 2.5) and side < 4.2 and d @ v > -1:
                x = LineString([p, p2])
                if area is None or all(x.intersection(area.geometries[k]).length < .3 for k in area.query(x, predicate="intersects")):
                    c.append((L + 3 * side, b))
        if c:
            best[a] = min(c)[1]
    n, old = 0, len(R)
    car = getattr(G, "car", None)

    def tarmac(x):
        return x if car is None else shapely.clip_by_rect(car, *x.buffer(2).bounds).buffer(-.12)
    for a, b in best.items():
        if best.get(b) != a or b < a:
            continue
        (m, p, d, y, e), (m2, p2, d2, _, _) = U[a], U[b]
        ends = [[E[k] for k in q] for q in (m, m2)]
        room = [min(E[k][4] if E[k][3] > 0 else E[k][5].length - E[k][4] for k in q) for q in (m, m2)]
        span = [min(np.ptp(shapely.line_locate_point(LineString(E[k][5].p), shapely.points(shapely.get_coordinates(R[E[k][0]][0])))) for k in q) for q in (m, m2)]
        pick = None
        for ta in (0, 5, 10, 16, 24, 32):
            for tb in (0, 5, 10, 16, 24, 32):
                if ta > min(span[0], room[0]) - 4 or tb > min(span[1], room[1]) - 4:
                    continue
                P = []
                for q, t in ((ends[0], ta), (ends[1], tb)):
                    k = [band(R[x[0]][0], x[5], x[4] - x[3] * (t + .05)) for x in q]
                    i = [band(R[x[0]][0], x[5], x[4] - x[3] * (t + 2.5)) for x in q]
                    if any(z is None for z in k + i):
                        break
                    k, i = np.mean(k, 0), np.mean(i, 0)
                    P.append((k, (k - i) / np.hypot(*(k - i))))
                if len(P) < 2:
                    continue
                (p0, h0), (p1, h1) = P
                L = np.hypot(*(p1 - p0))
                f = np.linspace(0, 1, max(3, int(L) + 1))[:, None]
                c = (2 * f ** 3 - 3 * f ** 2 + 1) * p0 + (f ** 3 - 2 * f ** 2 + f) * h0 * L + (-2 * f ** 3 + 3 * f ** 2) * p1 - (f ** 3 - f ** 2) * h1 * L
                k = np.argmin(np.hypot(*(c[:, None] - A.p[None, :, :2]).transpose(2, 0, 1)), 1)      # keep the car off it: the bend gives way like any line
                u = ((c - A.p[k, :2]) * np.stack([A.t[k, 1], -A.t[k, 0]], 1)).sum(1)
                far = np.hypot(*(c - A.p[k, :2]).T) > 6
                want = CAR + .06 + .13 * (len(m) > 1) + .04
                level = abs(A.p[k[0], 2] - height(G, ends[0][0][5], p0)) < LEVEL
                push = np.where(far, 0, np.maximum(want - np.abs(u), 0)) * level
                hit = level and (~far).any() and (np.abs(u[~far]).min() < .35 or np.ptp(np.sign(u[~far])) > 0)
                if push.max() > 0:
                    b = np.arange(len(c))
                    x = np.max(push[None, :] * np.cos(np.clip(np.abs(b[:, None] - b[None, :]) / 9, 0, 1) * np.pi / 2) ** 2, 1) * np.minimum(1, np.minimum(b, b[::-1]) / 3)
                    c = c + np.stack([A.t[k, 1], -A.t[k, 0]], 1) * (np.sign(u) * x)[:, None]
                    u = ((c - A.p[k, :2]) * np.stack([A.t[k, 1], -A.t[k, 0]], 1)).sum(1)
                    hit = hit or (np.abs(u[~far]) < want - .1).any()
                t = np.gradient(c, axis=0)
                t /= np.maximum(np.hypot(*t.T), 1e-9)[:, None]
                bend = float(np.max(np.abs(t[:, 0] * h0[1] - t[:, 1] * h0[0])))
                clear_ = LineString(c)
                off = 0 if ends[0][0][5].bridge or ends[1][0][5].bridge else clear_.difference(tarmac(clear_)).length      # over the kerb it would be cut off
                run = clear_.buffer(.05)
                over = max([run.intersection(z).length / 2 for x in (ends[0][0], ends[1][0]) for z in F.others(run, x[5])] + [0])
                cost = (1000 if hit or over > .4 else 0) + 20 * off + max(bend, .06) * 160 + .15 * (ta + tb)
                if pick is None or cost < pick[0]:
                    pick = cost, ta, tb, c, t
        if pick is None or pick[0] > 75:
            continue
        _, ta, tb, c, t = pick
        n += 1
        r = np.stack([t[:, 1], -t[:, 0]], 1)
        for q, cut in ((ends[0], ta), (ends[1], tb)):
            if cut:
                for x in q:
                    lo, hi = sorted((x[4] - x[3] * cut, x[4] + x[3] * .5))
                    z = R[x[0]][0].difference(x[5].strip(-40, 40, max(0, lo), min(x[5].length, hi)))
                    R[x[0]][0] = z
        for k, x in enumerate(ends[0]):
            z = ((k - .5) * .26 if len(ends[0]) > 1 else 0.0)
            g0 = R[x[0]]
            w = .12 if len(ends[0]) > 1 else .15
            q = Polygon(np.r_[c + r * (z - w / 2), (c + r * (z + w / 2))[::-1]])
            R.append([q if q.is_valid else q.buffer(0), g0[1], g0[2], g0[3], g0[4]])
        x = LineString(c).buffer(1.6)
        for i in near:                                                      # crumbs of the old lines beside the new one
            if R[i][0].length < 28 and R[i][0].within(x) and yellow(R[i][1]) == y and i not in [q[0] for z in ends for q in z]:
                R[i][0] = shapely.Polygon()
    return n


def polygons(g):
    return [p for p in getattr(g, "geoms", [g]) if p.geom_type == "Polygon" and p.area > 1e-3]


def clear(G, solid, dashes, stops=()):
    """The lines that may stay. solid: edge and centre lines, dashes: lane borders, stops: stop lines; all lists of (polygon, colour, wear, link)."""
    A, R = Lanes(G), []
    solid = [(g, c, w, l, edge_of(g, l)) for g, c, w, l in solid if not g.is_empty]
    move = aside(A, solid)
    solid = [(move(g, l, e), c, w, l, e) for g, c, w, l, e in solid]
    inner = between(G)
    gone, dots = {}, []                                                    # solid lines end square, and the two of a double line at the same place
    for i, (g, c, w, l, e) in enumerate(solid):
        h = []
        for k, cut in ((0, A.others(g, l)), (1, A.path(g, l))):
            if cut:
                x = holes(g, l, shapely.union_all(cut))
                h += x
                if k == 0 and e == 1 and c[2] > .5 and not l.kind.endswith("_link") and (y := A.others(g, l, ramps=True)):      # a ramp runs beside the lanes for a while: the edge line goes on as dots
                    dots += [(i, a, b) for a, b in holes(g, l, shapely.union_all(y)) if b - a > 12]
        if h:
            gone[i] = h
    for i, h in move.inside(solid).items():
        gone[i] = gone.get(i, []) + h
    by = {}
    for i, x in enumerate(solid):
        by.setdefault(x[3].id, []).append(i)
    for i in list(gone):
        for j in by[solid[i][3].id]:
            if j != i and solid[j][0].distance(solid[i][0]) < .2:
                gone[j] = gone.get(j, []) + [h for h in gone[i] if h not in gone.get(j, [])]
    for i, x in enumerate(solid):
        if inner.get(x[3].id):
            gone[i] = gone.get(i, []) + [list(q) for q in inner[x[3].id]]
    S = []
    for i, (g, c, w, l, e) in enumerate(solid):
        if i in gone:
            n = g.difference(shapely.union_all([l.strip(-40, 40, max(0, a), min(b, l.length)) for a, b in gone[i]]))
            S += [[p, c, w, l, e] for p in polygons(n) if p.length > 10 or p.area > .98 * g.area]      # no crumbs, but a short piece that was not cut stays
        else:
            S.append([g, c, w, l, e])
    F = Lanes(G, .45, 4.0)
    G.ties = join(G, A, F, S)
    for x in S:                                                             # what a line that moved still covers of a lane or of the car's track, by a corner
        cut = F.others(x[0], x[3]) + [q.buffer(-.15) for q in A.path(x[0], x[3])] if not x[0].is_empty else ()
        if cut and (q := x[0].intersection(shapely.union_all(cut))).length > .8:
            s = shapely.line_locate_point(LineString(x[3].p), shapely.points(shapely.get_coordinates(q)))
            if np.ptp(s) < 12:
                x[0] = x[0].difference(x[3].strip(-40, 40, max(0, s.min() - .05), min(x[3].length, s.max() + .05)))
    R += [(p, c, w, l, True) for g, c, w, l, *_ in S for p in polygons(g) if p.area > .1]
    if dots:
        way = shapely.union_all(A.way) if A.way else shapely.Polygon()
        shapely.prepare(way)
        for i, a, b in dots:
            g, c, w, l, _ = solid[i]
            q = [g.intersection(l.strip(-40, 40, s, s + .92)) for s in np.arange(np.ceil(a / 3.66) * 3.66, b - .9, 3.66)]
            q = [p for p in q if p.geom_type == "Polygon" and not p.is_empty and not way.intersects(p)]
            if len(q) > 4:                                                  # three dots alone say nothing
                R += [(p, c, w, l, False) for p in q]
    for kind, M in ((1, dashes), (2, stops)):
        for g, c, w, l in M:
            if g.is_empty:
                continue
            if kind == 1 and inner.get(l.id) and any(a < shapely.line_locate_point(LineString(l.p), g.centroid) < b for a, b in inner[l.id]):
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
    A = Lanes(G, .45, 4.0)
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
