"""Bridge decks of a district with laser measurements: one continuous surface where decks split, join or change their width, and parapets only along its real edges.

Every link used to build its own slab between its own two walls. Where two slabs overlap, one's wall stood across the other's lanes; where the lane count changes the edge jumped sideways and left a hole.
"""
import math
import os
import sys

import numpy as np
import shapely
from scipy.spatial import cKDTree
from shapely.geometry import LineString, Point
from shapely.ops import linemerge, substring, unary_union
from shapely.strtree import STRtree

import wg_bridge
import wg_common as C
from wg_bridge import SLAB

sys.path.append(os.path.join(C.ROOT, "Runtime", "streets"))
import lane_uv                                                             # noqa: E402  rt/streets

LEVEL = .6                                 # a lane this close in height to the foot of a parapet lies on the same surface
NEAR, SAME = 8.0, .9                       # metres to the side and in height within which two decks influence each other
SLOT = 1.2                                 # half the width of a slot between two joined decks that is closed
EDGE = .42                                 # width of a parapet
# F-shape barrier: metres outwards from the edge of the road, share of the height (values above .5) or metres
PROFILE = {0: [(0, 0), (0, .075), (.13, .33), (.19, .985), (.21, 1.0), (.40, 1.0), (EDGE, .985)], 1: [(0, 0), (.19, 1.0), (EDGE, 1.0)]}
PALE = (.62, .60, .55, .8)                 # the same concrete as the barriers on the ground
ease = lambda x: (lambda c: c * c * (3 - 2 * c))(np.clip(x, 0, 1))
key = lambda p: (round(float(p[0]), 1), round(float(p[1]), 1))


def lines(g):
    return [q for q in getattr(g, "geoms", [g]) if q.geom_type == "LineString" and q.length > 1e-3]


def polygons(g, least=1e-3):
    return [q for q in getattr(g, "geoms", [g]) if q.geom_type == "Polygon" and q.area > least]


def widen(links):
    """At a joint a deck takes the width of the road it continues and tapers to its own. Returns the same for ground roads that meet a wider deck, as polygons."""
    flare = []
    at, own = {}, {id(l): (l.ul.copy(), l.ur.copy()) for l in links}
    for l in links:
        if l.kind != "service":
            for i in (0, -1):
                at.setdefault(key(l.p[i]), []).append((l, i))
    for l in links:
        if l.kind == "service" or not l.bridge and not any(o.bridge for i in (0, -1) for o, _ in at[key(l.p[i])]):
            continue
        ul, ur = own[id(l)]
        ul, ur = np.broadcast_to(ul, l.s.shape).astype(float), np.broadcast_to(ur, l.s.shape).astype(float)
        nl, nr = ul.copy(), ur.copy()
        for i in (0, -1):
            x = l.s if i == 0 else l.length - l.s
            for o, k in at.get(key(l.p[i]), ()):
                if o is l or not (l.bridge or o.bridge):
                    continue
                c = float(l.t[i] @ o.t[k]) * (1 if i != k else -1)           # both seen in the direction of travel through the joint
                if c < .9:
                    continue
                a, b = (float(np.broadcast_to(q, o.s.shape)[k]) for q in own[id(o)])
                b = max(b, getattr(o, "wall", b))                            # paved up to its wall
                if i == k:                                                   # drawn the other way round
                    a, b = -b, -a
                for new, old, e, sg in ((nr, ur, b, 1), (nl, ul, a, -1)):
                    d = min(4.5, sg * (e - old[i]))
                    if d > .02:
                        w = min(max(10.0, 8 * d), max(l.length, 6.0))
                        v = old + sg * d * (1 - ease(x / w))
                        new[:] = np.maximum(new, v) if sg > 0 else np.minimum(new, v)
        q = l.strip(nl, nr)
        if not l.bridge:
            if np.any(nl < ul - .02) or np.any(nr > ur + .02):
                flare.append(q)
        elif not q.is_empty:
            l.ul, l.ur, l.poly = nl, nr, q
    return flare


class Decks:
    def __init__(self, g, way):
        """g: wg_ground.Ground after its deck heights are known; way: the set path as (points x y z), or None."""
        self.g = g
        self.L = L = g.bridges
        self.line = {i: LineString(l.p) for i, l in enumerate(L)}
        self.tree = STRtree([l.poly for l in L])
        near = unary_union([shapely.box(*l.poly.bounds).buffer(12) for l in L if not l.poly.is_empty])
        cut = lambda q: q.intersection(near) if not q.is_empty else q
        self.car = cut(g.car0)
        self.car1 = self.car.buffer(.02)
        self.route = None if way is None else self._way(way)
        for q in (self.car, self.car1):
            shapely.prepare(q)
        self.touch = {i: {p for p in (0, -1) if key(l.p[p]) in self._ground()} for i, l in enumerate(L)}
        self.with_ = self._joined()
        order = sorted(range(len(L)), key=lambda i: (-L[i].poly.intersection(self.route).area > -5, -float(np.mean(L[i].ur - L[i].ul)), L[i].id)) if way is not None else sorted(range(len(L)), key=lambda i: -float(np.mean(L[i].ur - L[i].ul)))
        rank = {i: n for n, i in enumerate(order)}
        self.region, self.part = {}, {}
        for i in range(len(L)):
            o = [self._beside(k, i) for k in self.with_[i]]
            self.part[i] = unary_union(o) if o else shapely.Polygon()                                    # where a joined deck lies at the same height
            o = [self._beside(k, i) for k in self.with_[i] if rank[k] < rank[i]]
            self.region[i] = L[i].poly.difference(unary_union(o).buffer(-.04)) if o else L[i].poly     # 4 cm on top of each other: both edges are chords of a curve
        self._fills(way)
        self._ways(way)
        self._parapets()

    def _ground(self):
        if not hasattr(self, "_gk"):
            self._gk = {key(l.p[i]) for l in self.g.links if not l.bridge and l.kind != "service" for i in (0, -1)}
        return self._gk

    def _way(self, way):
        return LineString(way[:, :2]).buffer(.5)

    def _cut(self, g, by):
        b = by.bounds
        return shapely.clip_by_rect(g, b[0] - 3, b[1] - 3, b[2] + 3, b[3] + 3).buffer(0) if len(b) and not g.is_empty else g

    def _along(self, i, xy):
        return shapely.line_locate_point(self.line[i], shapely.points(xy))

    def _joined(self):
        """Per deck the others that run the same way beside or over it at the same height."""
        r = {i: set() for i in range(len(self.L))}
        for i, l in enumerate(self.L):
            for k in self.tree.query(l.poly.buffer(3)):
                if k == i or k in r[i]:
                    continue
                o = self.L[k]
                if l.poly.distance(o.poly) > 2 * SLOT:
                    continue
                q = np.concatenate([l.at(l.s, u) for u in (l.ul, l.ur, 0)])
                d = shapely.distance(o.poly, shapely.points(q))
                m = np.nonzero(d < 2 * SLOT)[0]
                if not len(m):
                    continue
                s, so = np.tile(l.s, 3)[m], self._along(k, q[m])
                inside = (so > .05) & (so < o.length - .05)
                dz = np.interp(s, l.s, l.z) - np.interp(so, o.s, o.z)
                c = np.array([l.heading(a) @ o.heading(b) for a, b in zip(s, so)])
                c = c if l.oneway and o.oneway else np.abs(c)
                if (inside & (np.abs(dz) < SAME) & (c > .75)).any():
                    r[i].add(int(k))
                    r[int(k)].add(i)
        return r

    def _beside(self, k, i):
        """The part of deck k that lies at the height of deck i."""
        o, l = self.L[k], self.L[i]
        s = self._along(i, o.p)
        ok = np.abs(np.interp(s, l.s, l.z) - o.z) < SAME
        near = shapely.distance(l.poly, shapely.points(o.p)) < 25
        ok &= near
        d = np.diff(np.r_[0, ok.astype(int), 0])
        q = [o.strip(o.ul, o.ur, o.s[max(a - 1, 0)], o.s[min(b, len(o.s) - 1)]) for a, b in zip(np.nonzero(d == 1)[0], np.nonzero(d == -1)[0])]
        return unary_union(q) if q else shapely.Polygon()

    def z(self, i, xy):
        """Height of deck i at any point near it: its own profile, drawn towards a deck that joins it, and with the cross fall of the ground where it meets it."""
        l = self.L[i]
        xy = np.asarray(xy, float).reshape(-1, 2)
        s = self._along(i, xy)
        z0 = np.interp(s, l.s, l.z)
        w, t = np.ones(len(xy)), z0.copy()
        pt = shapely.points(xy)
        for k in sorted(self.with_[i]):
            o = self.L[k]
            d = shapely.distance(o.poly, pt)
            n = d < NEAR
            if not n.any():
                continue
            so = self._along(k, xy[n])
            zo = np.interp(so, o.s, o.z)
            a = (1 - d[n] / NEAR) ** 3 * ease(np.minimum(so, o.length - so) / 6) * ease(2 - 2 * np.abs(zo - z0[n]) / SAME)
            w[n] += a
            t[n] += a * zo
        t = t / w
        for e in self.touch[i]:
            x = s if e == 0 else l.length - s
            f = 1 - ease(x / 18)
            n = f > 0
            if n.any():
                t[n] += f[n] * np.clip(self.g.H(xy[n]) - self.g.H(l.at(s[n])), -.6, .6)
        return t

    def lowest(self, xy):
        """Height of the lowest deck over each point (half a metre beside it counts), 1e9 where there is none."""
        out, pt = np.full(len(xy), 1e9), shapely.points(xy)
        for i in self.tree.query(shapely.MultiPoint(pt).buffer(.6)):
            k = shapely.dwithin(self.L[i].poly, pt, .5)
            if k.any():
                out[k] = np.minimum(out[k], self.z(int(i), xy[k]))
        return out

    def _level(self, k, way, r):
        """Does the set path inside area r run at the height of deck k?"""
        q = way[shapely.contains_xy(r.intersection(self.L[k].poly).buffer(2), way[:, 0], way[:, 1])]
        return len(q) > 0 and bool((np.abs(np.interp(self._along(k, q[:, :2]), self.L[k].s, self.L[k].z) - q[:, 2]) < SAME).any())

    def _fills(self, way):
        """Slots and notches between joined decks, and whatever the set path needs beyond the mapped lanes."""
        g, L = self.g, self.L
        seen, self.fill, self.group = set(), [], {}
        for i in range(len(L)):
            if i in seen:
                continue
            c, todo = set(), [i]
            while todo:
                k = todo.pop()
                if k in c:
                    continue
                c.add(k)
                e = {key(L[k].p[0]), key(L[k].p[-1])}
                todo += list(self.with_[k]) + [int(m) for m in self.tree.query(L[k].poly) if e & {key(L[m].p[0]), key(L[m].p[-1])}]
            seen |= c
            c = sorted(c)
            self.group.update({k: c[0] for k in c})
            U = unary_union([L[k].poly for k in c])
            add = []
            if way is not None:
                n = shapely.dwithin(U, shapely.points(way[:, :2]), 6.0)
                if n.any():
                    q = way[n]
                    zs, ds = np.full(len(q), 1e9), np.full(len(q), 1e9)
                    for k in c:
                        d = shapely.distance(L[k].poly, shapely.points(q[:, :2]))
                        dz = np.abs(np.interp(self._along(k, q[:, :2]), L[k].s, L[k].z) - q[:, 2])
                        m = d < ds
                        zs[m], ds[m] = dz[m], d[m]
                    m = np.zeros(len(way), bool)
                    m[np.nonzero(n)[0][zs < SAME]] = True
                    d = np.diff(np.r_[0, m.astype(int), 0])
                    add = [LineString(way[a:b, :2]).buffer(2.4, cap_style=2) for a, b in zip(np.nonzero(d == 1)[0], np.nonzero(d == -1)[0]) if b - a > 1]
                    r = unary_union(add) if add else None
                    e = [L[k].poly for k in (self.tree.query(r) if add else ()) if k not in c and abs(float(np.interp(self._along(k, q[:1, :2])[0], L[k].s, L[k].z)) - q[0, 2]) < 9 and self._level(k, way, r)]
                    add = [r.difference(unary_union(e)) if e else r] if add else []
            if add:                                                        # only where a real strip is missing, not a sliver along the edge
                add = [unary_union(add).difference(U).buffer(-.3).buffer(.32)]
            W = unary_union([U, *add]) if add else U
            F = W.buffer(SLOT, quad_segs=4).buffer(-SLOT, quad_segs=4).union(W).difference(U)
            F = F.difference(self._cut(self.car1, F)) if F.intersects(self.car1) else F
            for q in polygons(F.buffer(-.02).buffer(.02), .03):
                own = [k for k in c if L[k].poly.distance(q) < .3]
                if not own:
                    continue
                p = Point(q.representative_point())
                own.sort(key=lambda k: (L[k].poly.distance(p) + (3 if not .05 < self.line[k].project(p) < L[k].length - .05 else 0), k))
                if np.ptp([float(self.z(m, p.coords[0])[0]) for m in own]) < (2 * SAME if add and q.intersects(add[0]) else .45):      # decks at clearly different heights keep the slot and their parapets
                    self.fill.append((q, own))
        self.ftree = STRtree([f[0] for f in self.fill])

    def _ways(self, way):
        """Where cars drive: the set path and the middle of every lane, a point per metre, with the half width that has to stay free."""
        P = [np.c_[way[:, :3], np.full(len(way), 1.3)]] if way is not None else []
        for l in self.g.links:
            if l.kind == "service":
                continue
            for a, b, p, rev in l.prof:
                b = min(b, l.length)
                if b - a < 1:
                    continue
                s = np.linspace(a, b, int(b - a) + 1)
                z = np.interp(s, l.s, l.z)
                P += [np.c_[l.at(s, np.full(len(s), -u if rev else u)), z, np.full(len(s), 1.15)] for u, w, d in p["lanes"]]
        self.ways = np.concatenate(P) if P else np.zeros((0, 4))
        self.waytree = cKDTree(self.ways[:, :2]) if len(self.ways) else None

    def _free(self, c, z):
        """True where a parapet may stand: not in a lane that lies at the same height, there the two surfaces are one."""
        if self.waytree is None:
            return np.ones(len(c), bool)
        d, k = self.waytree.query(c, k=8, distance_upper_bound=1.3)
        k = np.minimum(k, len(self.ways) - 1)
        return ~((d < self.ways[k, 3]) & (np.abs(self.ways[k, 2] - z[:, None]) < LEVEL)).any(1)

    def _parapets(self):
        """Edges of the joined surface that need a parapet, as lines with the outside on the right."""
        g, L = self.g, self.L
        self.lip = []                                                      # edges without a parapet, where a lane crosses: (points, heights, ground)
        self.rail_of = []                                                  # the same with the number of the deck
        self.rail = []                                                     # (points, normals, heights, depth below, height of the rail, distance along)
        for i, l in enumerate(L):
            st = np.unique(np.r_[l.s[::2], l.s[-1]])
            rl = [max(r, .75) if r and .4 < r < 1.7 else None for r in getattr(l, "rail", (None, None))]
            nb = [o for o in g.bridges if o is not l]
            m = l.length / 2
            fills = [self.fill[k][0] for k in self.ftree.query(l.poly.buffer(.3)) if self.group[self.fill[k][1][0]] == self.group[i]]
            cover = unary_union([self.part[i]] + [f.buffer(.04) for f in fills])
            ends = [o for o in nb if {key(o.p[0]), key(o.p[-1])} & {key(l.p[0]), key(l.p[-1])}]
            after = unary_union([cover] + [o.poly.buffer(.5) for o in ends])
            for side, u in enumerate((l.ul, l.ur)):
                e = LineString(l.at(st, np.interp(st, l.s, u) + (.12 if side else -.12))).difference(cover)      # judged just outside the edge: where two edges cross at a small angle no hole stays open
                other = float(np.interp(m, l.s, u))
                h = rl[side] or (.82 if any(o.poly.distance(Point(l.at(m, other + (.4 if side else -.4)))) < 1.2 for o in ends + [L[k] for k in self.tree.query(Point(l.at(m, other)).buffer(2)) if L[k] is not l]) else 1.07)
                e = linemerge(e) if e.geom_type == "MultiLineString" else e
                for q in lines(e):
                    c = np.asarray(q.coords)
                    if q.length < .2:
                        continue
                    sd = self._along(i, c)
                    c = l.at(sd, np.interp(sd, l.s, u))
                    if (sd[-1] < sd[0]) == bool(side):                     # right side runs with the link, left side against it
                        c = c[::-1]
                    self._rail(i, c, h)
            for k in (0, -1):                                              # what stays open at an end: a wide deck before a narrow one
                e = LineString([l.at(l.s[k], l.ul[k]), l.at(l.s[k], l.ur[k])])
                e = e.difference(after)
                for q in lines(e):
                    if q.length > .6 and float(l.z[k]) - float(g.H(l.p[k])) > .5:
                        c = np.asarray(q.coords)
                        self._rail(i, c if (np.array([c[1][1] - c[0][1], c[0][0] - c[1][0]]) @ l.t[k]) * (-1 if k == 0 else 1) > 0 else c[::-1], 1.07)
        near = STRtree([l.poly for l in L])
        for f, own in self.fill:
            i = own[0]
            q = shapely.geometry.polygon.orient(f)
            solid = unary_union([L[k].poly.buffer(.05) for k in near.query(q.buffer(1)) if abs(float(np.interp(self._along(k, [q.representative_point().coords[0]])[0], L[k].s, L[k].z)) - float(self.fill_z(own, q.representative_point().coords[0])[0])) < SAME] + [o.buffer(.05) for o, _ in (self.fill[k] for k in self.ftree.query(q.buffer(.5))) if o is not f] + [self._cut(self.car1, q)])
            for r in (q.exterior, *q.interiors):
                e = LineString(r.coords).difference(solid)
                e = linemerge(e) if e.geom_type == "MultiLineString" else e
                for w in lines(e):
                    if w.length > .2:
                        self._rail(i, np.asarray(w.segmentize(3.0).coords), 1.07, own)

    def fill_z(self, own, xy):
        """Height of a filled piece: at every point that of the nearest of the decks around it."""
        xy = np.asarray(xy, float).reshape(-1, 2)
        pt = shapely.points(xy)
        d = []
        for k in own:
            s = self._along(k, xy)
            d.append(shapely.distance(self.L[k].poly, pt) + np.where((s < .05) | (s > self.L[k].length - .05), .5, 0))
        n, z = np.argmin(d, 0), np.zeros(len(xy))
        for a, k in enumerate(own):
            if (n == a).any():
                z[n == a] = self.z(k, xy[n == a])
        return z

    def _rail(self, i, c, h, own=None, free=False):
        g, l = self.g, self.L[i]
        c = np.asarray(c, float)[:, :2]
        keep = np.r_[True, np.hypot(*np.diff(c, axis=0).T) > .02]
        c = c[keep]
        if len(c) < 2:
            return
        if own:                                                            # on the deck of these it lies nearest to
            i = min(own, key=lambda k: self.L[k].poly.distance(LineString(c).interpolate(.5, normalized=True)))
            l = self.L[i]
        z, s = self.fill_z(own, c) if own else self.z(i, c), self._along(i, c)
        level = z - g.H(c) < .5                                            # a deck that lies on the ground beside a road of the same height has no edge there
        if level.any() and self.car.distance(LineString(c)) < .6:
            t = np.gradient(c, axis=0)
            out = c + np.stack([t[:, 1], -t[:, 0]], 1) / np.maximum(np.hypot(*t.T), 1e-9)[:, None] * .6
            on = level & shapely.contains_xy(self.car, out[:, 0], out[:, 1])
            d = np.diff(np.r_[0, (~on).astype(int), 0])
            for a, b in zip(np.nonzero(d == 1)[0], np.nonzero(d == -1)[0]):
                if b - a > 1 and (a, b) != (0, len(c)):
                    self._rail(i, c[a:b], h, own, free)
            for a, b in zip(*(np.nonzero(np.diff(np.r_[0, on.astype(int), 0]) == k)[0] for k in (1, -1))):
                a, b = max(a - 1, 0), min(b + 1, len(c))
                self.lip.append((c[a:b], z[a:b], g.H(c[a:b])))
            if on.any():
                return
        if not free:
            line = LineString(c)
            at = np.linspace(0, line.length, int(line.length / .5) + 2)    # a lane may cross between two corners
            q = shapely.get_coordinates(line.interpolate(at))
            ok = self._free(q, self.fill_z(own, q) if own else self.z(i, q))
            if not ok.all():
                d = np.diff(np.r_[0, ok.astype(int), 0])
                for a, b in zip(np.nonzero(d == 1)[0], np.nonzero(d == -1)[0]):
                    if b - a > 1:
                        self._rail(i, np.asarray(substring(line, at[a], at[b - 1]).coords), h, own, True)
                d = np.diff(np.r_[0, (~ok).astype(int), 0])
                for a, b in zip(np.nonzero(d == 1)[0], np.nonzero(d == -1)[0]):
                    p = q[max(a - 1, 0):b + 1:6] if b - a > 8 else q[[max(a - 1, 0), min(b, len(q) - 1)]]
                    self.lip.append((p, self.fill_z(own, p) if own else self.z(i, p), g.H(p)))
                return
        t = np.diff(c, axis=0)
        t /= np.hypot(*t.T)[:, None]
        c = np.r_[c[:1] - .1 * t[:1], c[1:-1], c[-1:] + .1 * t[-1:]]        # into the next piece: round the outside of a bend no slot opens
        n = np.stack([t[:, 1], -t[:, 0]], 1)
        m = np.r_[n[:1], n[:-1] + n[1:], n[-1:]]
        m = m / np.maximum((m * np.r_[n[:1], n]).sum(1), .6)[:, None]      # mitred corners
        T = np.interp(s, l.s, l.depth)
        gr = g.H(c)
        wall = shapely.contains_xy(g.land, c[:, 0], c[:, 1]) & (z - T - gr < 1.9) | bool(l.ramp)
        for s0, o, q0, beside in l.over:
            if not beside and float(np.interp(s0, l.s, l.z)) - float(np.interp(q0, o.s, o.z)) > 3:
                wall &= np.abs(s - s0) > 7
        a = np.r_[0, np.cumsum(np.hypot(*np.diff(c, axis=0).T))]
        self.rail.append((c, m, z, np.where(wall, np.maximum(z - gr + .6, T), T), h, a, gr, wall))
        self.rail_of.append((*self.rail[-1], i))

    # ------------------------------------------------------------ meshes
    def mesh(self, m, B, lod):
        x0, y0, x1, y1 = B.bounds
        mine = lambda c: (c[..., 0] >= x0) & (c[..., 0] < x1) & (c[..., 1] >= y0) & (c[..., 1] < y1)
        for i in sorted(self.tree.query(B)):
            self._top(m, int(i), mine, lod)
        for k in sorted(self.ftree.query(B)):
            self._plate(m, k, mine)
        for i in sorted(self.tree.query(B)) if not lod else ():
            wg_bridge.joints(self, m, int(i), self.pier_at.get(int(i), ()), mine)
        wg_bridge.abutments(self, m, mine)
        wg_bridge.lamp_feet(self.g, m, mine)
        for c, z, gr in getattr(self, "lip", ()):                                          # its low side: one looked in under the slab there (km 3.48)
            own = mine((c[1:] + c[:-1]) / 2)
            if own.any():
                lo = np.maximum(np.minimum(gr - .1, z - .02), z - SLAB - .02)
                q = np.stack([np.c_[c, z][1:], np.c_[c, z][:-1], np.c_[c, lo][:-1], np.c_[c, lo][1:]], 1)[own]
                w = np.r_[0, np.cumsum(np.hypot(*np.diff(c, axis=0).T))]
                m.quads("concrete", q, uv=np.stack([np.c_[w[1:], z[1:] * 0], np.c_[w[:-1], z[1:] * 0], np.c_[w[:-1], z[1:] * 0 + .3], np.c_[w[1:], z[1:] * 0 + .3]], 1)[own])
        P = PROFILE[min(lod, 1)]
        for c, n, z, bot, h, a, gr, wall in self.rail:
            mid = (c[1:] + c[:-1]) / 2
            own = mine(mid)
            if not own.any():
                continue
            up = [(o, v * h if v > .5 else v) for o, v in P]
            bot = np.where(wall, bot, SLAB)                                # beside a girder only the edge of the slab shows
            seg = wall[1:] & wall[:-1]
            rows = [(o, z + v, v) for o, v in up] + [(EDGE, z - bot, 0)]
            if not lod and h > .5:
                wg_bridge.cuts(m, c, n, z, a, h, own, up, wall, gr)
            run = 0.0
            for (o0, za, v0), (o1, zb, v1) in zip(rows, rows[1:]):
                A, D = np.c_[c + n * o0, za], np.c_[c + n * o1, zb]
                q = np.stack([A[1:], A[:-1], D[:-1], D[1:]], 1)
                if zb is rows[-1][1]:                                      # where a wall ends its face ends upright
                    q[~seg, 2, 2], q[~seg, 3, 2] = (z - SLAB)[:-1][~seg], (z - SLAB)[1:][~seg]
                q = q[own]
                w = math.hypot(o1 - o0, v1 - v0) if zb is not rows[-1][1] else 0
                g0, g1 = (np.full(len(c), v0), np.full(len(c), v1)) if w else (np.full(len(c), v0), -bot)
                uv = np.stack([np.c_[a[1:], g0[1:]], np.c_[a[:-1], g0[:-1]], np.c_[a[:-1], g1[:-1]], np.c_[a[1:], g1[1:]]], 1)[own]
                run += w
                base = np.where(wall[1:], gr[1:], z[1:]) if not w else z[1:]
                m.quads("barrier", q, uv=uv, col=PALE, uv2=(h, 0), c0=np.c_[0 * base, base, 0 * base, 0 * base][own])
            for e, k, sg in ((0, 1, -1), (-1, -2, 1)):                     # closed ends
                if not own[0 if e == 0 else -1]:
                    continue
                t = (c[e] - c[k]) / np.hypot(*(c[e] - c[k]))
                from wg_ground import ear
                pr = np.array([(o, v) for o, v in up] + [(EDGE, -min(bot[e], 1.5)), (0, -min(bot[e], 1.5))])
                v, f = ear(shapely.Polygon(pr))
                q = np.c_[c[e] + n[e] * v[:, :1], z[e] + v[:, 1]]
                m.add("barrier", q, f if sg < 0 else f[:, ::-1], n=np.tile([*t, 0], (len(q), 1)), uv=v, col=PALE, uv2=(h, 0), c0=(0, float(z[e]), 0, 0))

    def _grid(self, i, lod):
        """The top of deck i as it is drawn, tiles apart: stations, cells across, cells (n, 4, 2), which are whole, corner heights, direction, and the triangles of the cut ones [(cell, corners, faces, heights)]. Kept: paint is cut from the same triangles."""
        lod = min(lod, 1)
        if not hasattr(self, "_grids"):
            self._grids = {}
        if (i, lod) in self._grids:
            return self._grids[i, lod]
        l = self.L[i]
        st = np.unique(np.r_[l.s[::2 if not lod else 6], l.s[-1]])
        ul, ur = np.interp(st, l.s, l.ul), np.interp(st, l.s, l.ur)
        n = max(1, int(round(float(np.max(ur - ul)) / 4))) if not lod else 1
        U = ul[:, None] + (ur - ul)[:, None] * np.linspace(0, 1, n + 1)
        X = np.stack([l.at(st, U[:, k]) for k in range(n + 1)], 1)           # (stations, across, 2)
        for e, sg in ((0, -1), (-1, 1)):                                      # 16 cm into the next piece: where the road bends at a joint a hairline would stay open
            X[e] += sg * .16 * l.t[e]
        Q = np.stack([X[:-1, :-1], X[:-1, 1:], X[1:, 1:], X[1:, :-1]], 2).reshape(-1, 4, 2)
        g = shapely.polygons(np.concatenate([Q, Q[:, :1]], 1))
        area = lambda a, b, c: (Q[:, b, 0] - Q[:, a, 0]) * (Q[:, c, 1] - Q[:, a, 1]) - (Q[:, c, 0] - Q[:, a, 0]) * (Q[:, b, 1] - Q[:, a, 1])
        sound = (area(0, 1, 2) > 0) & (area(0, 2, 3) > 0)                    # in the inside of a tight bend a cell can fold over
        whole = sound.copy()
        if self.region[i] is not l.poly:
            r = self.region[i].union(l.poly.buffer(.2).difference(l.poly).difference(self.part[i])).buffer(.004)
            shapely.prepare(r)
            whole &= shapely.contains(r, g)
        d = l.at((st[:-1] + st[1:]) / 2 + .5) - l.at((st[:-1] + st[1:]) / 2 - .5)
        d = np.repeat(d / np.maximum(np.hypot(*d.T), 1e-9)[:, None], n, 0)
        z = self.z(i, Q.reshape(-1, 2)).reshape(-1, 4)
        from wg_ground import ear
        cut = []
        for k in np.nonzero(~whole)[0]:
            for q in polygons(shapely.intersection(g[k] if sound[k] else g[k].convex_hull, self.region[i])):
                v, f = ear(q)
                if len(f):
                    cut.append((k, v, f, self.z(i, v)))
        self._grids[i, lod] = st, n, Q, whole, z, np.c_[d[:, 0], -d[:, 1]], cut
        return self._grids[i, lod]

    def _tris(self, i, lod):
        """Triangles of the top of deck i, (n, 3, xyz), and a tree of them."""
        lod = min(lod, 1)
        if not hasattr(self, "_soup"):
            self._soup = {}
        if (i, lod) not in self._soup:
            _, _, Q, whole, z, _, cut = self._grid(i, lod)
            q = np.concatenate([Q, z[..., None]], 2)[whole]
            t = np.concatenate([q[:, [0, 1, 2]], q[:, [0, 2, 3]], *[np.c_[v, h][f] for _, v, f, h in cut]])
            t = t[(t[:, 1, 0] - t[:, 0, 0]) * (t[:, 2, 1] - t[:, 0, 1]) - (t[:, 1, 1] - t[:, 0, 1]) * (t[:, 2, 0] - t[:, 0, 0]) > 1e-5]
            self._soup[i, lod] = t, STRtree(shapely.polygons(t[..., :2]))
        return self._soup[i, lod]

    def _top(self, m, i, mine, lod):
        l = self.L[i]
        if self.region[i].is_empty:
            return
        st, n, Q, whole, z, d2, cut = self._grid(i, lod)
        own = np.repeat(mine(l.at((st[:-1] + st[1:]) / 2)), n)
        k = whole & own
        if k.any():
            uv, w = lane_uv.on_link(self.g, l, Q[k])
            m.quads("road_concrete", np.concatenate([Q, z[..., None]], 2)[k], uv=uv, uv2=d2[k][:, None] * (1 + w[..., None]))
        for k, v, f, h in cut:
            if own[k]:
                uv, w = lane_uv.on_link(self.g, l, v[None])
                m.add("road_concrete", np.c_[v, h], f, uv=uv[0], uv2=d2[k] * (1 + w[0][:, None]))
        if own.any():
            wg_bridge.under(self, m, i, mine, lod)

    def _plate(self, m, k, mine):
        from wg_ground import ear, lattice
        q, own = self.fill[k]
        i = own[0]
        q = q.buffer(.05, join_style=2)
        l = self.L[i]
        t = lattice(q.bounds, 4.0)
        for w in shapely.intersection(t[shapely.intersects(q, t)], q):
            for p in polygons(w, 1e-4):
                if not mine(np.array(p.representative_point().coords[0])):
                    continue
                v, f = ear(p)
                a = np.stack([v[f[:, k]] - v[f[:, k - 1]] for k in range(3)], 1)
                f = f[np.abs(a[:, 0, 0] * a[:, 1, 1] - a[:, 0, 1] * a[:, 1, 0]) > .004 * np.hypot(a[..., 0], a[..., 1]).max(1)]      # no needles
                if len(f):
                    z = self.fill_z(own, v)
                    h = l.heading(float(self._along(i, v[:1])[0]))
                    m.add("road_concrete", np.c_[v, z - .003], f, uv=lane_uv.on_link(self.g, l, v[None])[0][0], uv2=(h[0], -h[1]))
                    m.add("concrete", np.c_[v, z - SLAB], f[:, ::-1], uv=v)

    def paint(self, m, p, col, l):
        """Paint of link l, on its own part of the surface."""
        from wg_ground import ear, MARK
        if not hasattr(self, "_no"):
            self._no = {id(l): i for i, l in enumerate(self.L)}
        i = self._no[id(l)]
        T, tree = self._tris(i, getattr(self.g, "mark_lod", 0))
        Q = polygons(p.intersection(self.region[i]) if not p.within(self.region[i]) else p, 1e-3)
        for q in list(Q):                                                    # long lines in pieces of 4 m, or their triangles run lengthways through the hump
            a = self._along(i, shapely.get_coordinates(q))
            if np.ptp(a) > 5:
                e = np.r_[np.arange(a.min(), a.max() - 2, 4.0), a.max()]
                e[0], e[-1] = max(0, e[0] - .1), min(l.length, e[-1] + .1)
                n = [r for x in zip(e, e[1:]) for r in polygons(q.intersection(l.strip(-40, 40, *x)), 1e-5)]
                if sum(r.area for r in n) > .995 * q.area:
                    Q.remove(q)
                    Q += n
        for q in Q:
            v, f, z = self._laid(q, T, tree)
            if len(f):
                uv, w = lane_uv.on_link(self.g, l, v[None])
                m.add("paint", np.c_[v, z + MARK], f, n=np.tile([0, 0, 1.], (len(v), 1)), uv=uv[0], uv2=np.c_[1 + w[0], 0 * w[0]], col=(*col, 1))

    FLAT = .002                                                              # a line that leaves the deck's triangles by less than this keeps its few triangles

    def _laid(self, q, T, tree):
        """Polygon q laid on the triangles T that the deck is drawn with: corners, faces, heights. Heights worked out at the corners of the paint alone sank it up to 7 cm into the deck or left it hanging, because the deck is
        flat between corners of its own."""
        from wg_ground import ear
        k = tree.query(q, predicate="intersects")
        w = shapely.intersection(shapely.polygons(T[k][..., :2]), q) if len(k) else np.zeros(0, object)
        P = [(e, t) for t, g in zip(k, w) for e in polygons(g, 1e-6)]
        if not P:
            return np.zeros((0, 2)), np.zeros((0, 3), int), np.zeros(0)
        on = lambda t, c: t[0, 2] + ((c - t[0, :2]) @ np.linalg.solve(t[1:, :2] - t[0, :2], t[1:, 2] - t[0, 2]))
        c = [np.asarray(e.exterior.coords)[:-1, :2] for e, _ in P]
        h = [on(T[t], x) for x, (_, t) in zip(c, P)]
        v, f = ear(q)
        if len(f):
            C2, H2 = np.concatenate(c), np.concatenate(h)                    # the surface under the outline and at every edge of the deck's triangles that the paint crosses
            near = cKDTree(C2).query(v)
            if near[0].max() < 2e-3:
                z = H2[near[1]]
                t = v[f]
                a = (t[:, 1, 0] - t[:, 0, 0]) * (t[:, 2, 1] - t[:, 0, 1]) - (t[:, 1, 1] - t[:, 0, 1]) * (t[:, 2, 0] - t[:, 0, 0])
                e = lambda i, j: ((t[:, i, 0] - C2[:, None, 0]) * (t[:, j, 1] - C2[:, None, 1]) - (t[:, i, 1] - C2[:, None, 1]) * (t[:, j, 0] - C2[:, None, 0])) / a
                b = np.stack([e(1, 2), e(2, 0), e(0, 1)], 2)
                j = b.min(2).argmax(1)                                       # the paint's triangle over each of these points
                if np.abs((b[np.arange(len(C2)), j] * z[f][j]).sum(1) - H2).max() < self.FLAT:
                    x = np.r_[(t + np.roll(t, 1, 1)).reshape(-1, 2) / 2, t.mean(1)]      # and inside: a triangle between far corners of the outline can leave the deck though the outline fits
                    y = np.r_[(z[f] + np.roll(z[f], 1, 1)).ravel() / 2, z[f].mean(1)]
                    d = T[k]
                    e = lambda i, j: (d[None, :, i, 0] - x[:, None, 0]) * (d[None, :, j, 1] - x[:, None, 1]) - (d[None, :, i, 1] - x[:, None, 1]) * (d[None, :, j, 0] - x[:, None, 0])
                    b = np.stack([e(1, 2), e(2, 0), e(0, 1)], 2)
                    b = b / b.sum(2, keepdims=True)
                    j = b.min(2).argmax(1)
                    if np.abs((b[np.arange(len(x)), j] * d[j, :, 2]).sum(1) - y).max() < self.FLAT:
                        return v, f, z
        V, F, Z, n = [], [], [], 0
        for e, t in P:
            v, f = ear(e)
            if len(f):
                V.append(v), F.append(f + n), Z.append(on(T[t], v))
                n += len(v)
        return (np.concatenate(V), np.concatenate(F), np.concatenate(Z)) if V else (np.zeros((0, 2)), np.zeros((0, 3), int), np.zeros(0))
