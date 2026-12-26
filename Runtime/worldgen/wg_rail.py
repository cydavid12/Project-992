"""The elevated railways of a district: where they run, how high, what carries them, and their concrete.

    python3 Runtime/worldgen/wg_rail.py miami layout      map + laser heights + the prepared city -> districts/rail_miami.json (kept in git) and Runtime/director/paths/miami.guideway.json (the trains' lines)
    python3 Runtime/worldgen/wg_rail.py miami off         takes all of it out (git brings it back)
    python3 Runtime/worldgen/wg_rail.py miami check       no column in a lane, on the drive or in a house; 5 m of air over every road; every train line lies on a guideway. Exit code 1 when not. build.sh runs it, and `layout` when it fails.

True: every track and platform in plan (OpenStreetMap, both tracks mapped one by one, ODbL). Measured: heights, as far as they go: rt/nature's tree finder took the guideway in the laser scan for a row of trees, so its
"trees" beside a track are the top of the real structure; a chain of heights with a limited slope follows them. Between them: 5.2 m of air over streets and decks, 9 % (people mover) or 4 % (railway), level stations.
Ours: where each column stands (real spans, moved until the foot is free) and all shapes.
"""
import gzip
import json
import math
import os
import sys

import numpy as np
import shapely
from scipy.ndimage import gaussian_filter1d
from scipy.sparse import coo_matrix, diags, vstack
from scipy.sparse.linalg import spsolve
from scipy.spatial import cKDTree
from shapely.geometry import LineString, Point

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wg_common as C                                                      # noqa: E402

STEP = 3.0
AIR = 5.2                                                                  # metres kept free over a road; the check asks for 5.0
# depth: running surface to underside. car: height of a train. over, least: usual and lowest running surface above the ground. deck: half width of one track's deck. r: column
KIND = {"mover": dict(depth=1.35, car=3.5, grade=.09, over=7.0, least=6.2, span=25.0, longest=44.0, deck=1.45, r=.60),
        "metrorail": dict(depth=2.05, car=3.9, grade=.04, over=8.6, least=7.4, span=29.0, longest=52.0, deck=1.85, r=.92)}
RIVER = (-770.0, -705.0, -3500.0, -2990.0, 20.5)                           # Miami River: y from, to, x from, to, least height of the underside over the ship channel
NAMES = {"Wilkie D. Ferguson, Jr.": "STATE PLAZA", "Adrienne Arsht Center": "OMNI"}      # signs carry no persons
FAR = 900.0                                                                # what is farther from the drive than this is not built


# ---------------------------------------------------------------- lines
def arc(q):
    return np.r_[0, np.cumsum(np.hypot(*np.diff(q[:, :2], axis=0).T))]


def resample(q, closed=False, st=STEP):
    if closed:
        q = np.r_[q, q[:1]]
    s = arc(q)
    k = np.r_[True, np.diff(s) > .01]
    q, s = q[k], s[k]
    t = np.linspace(0, s[-1], max(int(round(s[-1] / st)), 2) + 1)
    o = np.stack([np.interp(t, s, q[:, k]) for k in range(q.shape[1])], -1)
    return o[:-1] if closed else o


def soft(q, sig, closed=False):
    """Gaussian smoothing that keeps the ends of an open line."""
    f = lambda a, mode: np.stack([gaussian_filter1d(a[:, k], sig / STEP, mode=mode) for k in range(a.shape[1])], -1)
    if closed:
        return f(q, "wrap")
    k = min(len(q) - 1, int(4 * sig / STEP))
    return f(np.r_[2 * q[0] - q[k:0:-1], q, 2 * q[-1] - q[-2:-k - 2:-1]], "nearest")[k:k + len(q)]


def tangents(q, closed=False):
    q = q[:, :2]
    d = np.roll(q, -1, 0) - np.roll(q, 1, 0) if closed else np.gradient(q, axis=0)
    return d / np.maximum(np.hypot(*d.T), 1e-9)[:, None]


# ---------------------------------------------------------------- the map
def read_map(slug):
    """Tracks, stations and platforms of the elevated railways: {way: (tags, node numbers, points)}, [(name, kind, point)], [platform]."""
    import osmium
    from pyproj import Transformer
    D = C.district(slug)
    la, lo = D["origin"]
    T = Transformer.from_crs(4326, "+proj=tmerc +lat_0=%s +lon_0=%s +k=1 +x_0=0 +y_0=0 +datum=WGS84 +units=m" % (la, lo), always_xy=True)
    import geo
    pbf = os.path.join(geo.CACHE, "_dl", "miami.osm.pbf")
    drive, ways, st, pf = C.path_line(D), {}, [], []

    class H(osmium.SimpleHandler):
        def way(self, o):
            t = {k.k: k.v for k in o.tags}
            r = t.get("railway")
            if r not in ("monorail", "subway", "platform", "rail"):
                return
            n = [(a.ref, *T.transform(a.lon, a.lat)) for a in o.nodes if a.location.valid()]
            q = np.array([a[1:] for a in n], float)
            if len(q) < 2 or LineString(q).distance(drive) > FAR + 600:
                return
            if r == "platform":
                pf.append(q)
            elif t.get("name") in ("Metromover", "Metrorail") and t.get("service") in (None, "crossover"):
                ways[o.id] = (t, [a[0] for a in n], q)

        def node(self, o):
            if o.tags.get("railway") == "station" and o.tags.get("station") in ("monorail", "subway"):
                p = np.array(T.transform(o.location.lon, o.location.lat))
                if Point(p).distance(drive) < FAR + 300:
                    st.append((o.tags.get("name", ""), "mover" if o.tags["station"] == "monorail" else "metrorail", p))
    H().apply_file(pbf, locations=True)
    return ways, st, pf


def follow(ways, first, stop=None):
    """Chain of ways in the direction trains use: at a fork the straightest one, or the one named in `first` (a list of ways that must be passed, in order)."""
    out = {}
    for i, (t, n, q) in ways.items():
        if t.get("service") is None:
            out.setdefault(n[0], []).append(i)
    first = list(first)
    w = first.pop(0)
    r = [w]
    while True:
        e = out.get(ways[w][1][-1], [])
        e = [i for i in e if i != w]
        if not e:
            return r
        d = np.subtract(ways[w][2][-1], ways[w][2][-2])
        want = [i for i in e if i in first]
        w = want[0] if want else max(e, key=lambda i: d @ np.subtract(ways[i][2][1], ways[i][2][0]) / np.hypot(*np.subtract(ways[i][2][1], ways[i][2][0])))
        if w in first:
            first = first[first.index(w) + 1:]
        if w == r[0] or w == stop or len(r) > 400:
            return r
        r.append(w)


def tracks(slug):
    """The running lines of the place. Miami: two services of the people mover that turn at their ends, the inner ring, and both tracks of the railway."""
    ways, st, pf = read_map(slug)
    line = lambda r: np.concatenate([ways[r[0]][2]] + [ways[i][2][1:] for i in r[1:]])
    T = []
    # School Board - west and south side of the ring - Third Street - Bayfront - back
    omni = follow(ways, [907910073, 907910007, 113693130, 907910061])
    # Financial District - Bayfront - north and west side of the ring - back; its last piece is a stump where the train turns round
    bric = follow(ways, [907910045, 11111067, 38962054, 38937031, 11112721])
    ring = follow(ways, [907909992])
    q = line(bric[1:] if bric[0] == 11112721 else bric)
    k = int(np.argmin(np.hypot(*(ways[11112721][2] - line([907910045])[0]).T)))
    stump = ways[11112721][2] if k == len(ways[11112721][2]) - 1 else ways[11112721][2][::-1]      # from its closed end to the points
    if bric[-1] == 11112721:
        q = line(bric[:-1])
    T.append(dict(name="omni", kind="mover", closed=True, q=line(omni)))
    T.append(dict(name="brickell", kind="mover", closed=False, q=np.r_[stump, q[1:], stump[::-1][1:]]))
    T.append(dict(name="ring", kind="mover", closed=True, q=line(ring)))
    # the railway: undirected in the map; both tracks followed from the piece over the river to either side along the straightest way
    main = {i: v for i, v in ways.items() if v[0]["railway"] == "subway" and v[0].get("service") is None}
    ends = {}
    for i, (t, n, q) in main.items():
        ends.setdefault(n[0], []).append((i, 0))
        ends.setdefault(n[-1], []).append((i, 1))
    for name, i0 in (("rail_a", 38921982), ("rail_b", 38921986)):
        side = []
        for fwd in (1, 0):
            q, n = main[i0][2], main[i0][1]
            q, n = (q, n) if fwd else (q[::-1], n[::-1])
            used = {i0}
            while True:
                d, best = q[-1] - q[-2], None
                for i, e in ends.get(n[-1], []):
                    if i in used:
                        continue
                    b = main[i][2] if e == 0 else main[i][2][::-1]
                    v = b[1] - b[0]
                    c = d @ v / np.hypot(*d) / np.hypot(*v)
                    if c > .8 and (best is None or c > best[0]):
                        best = c, i, b, main[i][1] if e == 0 else main[i][1][::-1]
                if not best:
                    break
                used.add(best[1])
                q, n = np.r_[q, best[2][1:]], best[3]
            side.append(q)
        q = np.r_[side[1][::-1], side[0][len(main[i0][2]):]]
        if q[0, 1] > q[-1, 1]:
            q = q[::-1]                                                    # from the south to the north
        T.append(dict(name=name, kind="metrorail", closed=False, q=q))
    drive = C.path_line(C.district(slug))
    for t in T:
        q = resample(t["q"], t["closed"])
        if t["kind"] == "metrorail":                                       # the stretch that can matter
            k = np.nonzero(shapely.distance(shapely.points(q), drive) < FAR)[0]
            q = q[k[0]:k[-1] + 1]
        s = 6.0 if t["kind"] == "mover" else 12.0
        t["q"] = resample(soft(q, s, t["closed"]), t["closed"])
    # opposite directions keep to their own track; the second line of a pair runs the other way
    d = T[4]["q"]
    T[4]["q"] = d[::-1]
    return T, st, pf, ways


# ---------------------------------------------------------------- the city it stands in
class Site:
    """Questions to the prepared city: ground, what passes below, where a foot can stand."""

    def __init__(self, slug, G, K):
        self.slug, self.G = slug, G
        self.way = G.way                                                   # x, y, z of the set path
        self.wt = cKDTree(G.way[:, :2])
        P = [np.c_[l.at(np.linspace(0, l.length, max(int(l.length / 3), 2)), 0.0), np.interp(np.linspace(0, l.length, max(int(l.length / 3), 2)), l.s, l.z), np.full(max(int(l.length / 3), 2), max(np.abs(l.ul).max(), np.abs(l.ur).max()))] for l in G.links]
        self.road = np.concatenate(P)
        self.rt = cKDTree(self.road[:, :2])
        near = shapely.box(self.way[:, 0].min() - FAR, self.way[:, 1].min() - FAR, self.way[:, 0].max() + FAR, self.way[:, 1].max() + FAR)
        self.lanes = [p for p in getattr(G.car, "geoms", [G.car]) if p.intersects(near)] + [l.poly for l in G.bridges]
        self.ltree = shapely.STRtree(self.lanes)
        self.houses = [h for h in K.houses if h.near]
        self.htree = shapely.STRtree([h.poly for h in self.houses])

    def ground(self, q):
        return np.maximum(self.G.H(np.asarray(q, float)[:, :2]), 0.0)

    def scanned(self, Q):
        """Tops the laser scan saw near the line: place, height of the running surface."""
        d = json.load(gzip.open(os.path.join(C.HERE, "districts", "trees_%s.json.gz" % self.slug)))["tiles"]
        X = np.array([t[:3] for v in d.values() for t in v["trees"]], float)
        r, _ = cKDTree(Q).query(X[:, :2])
        f = r < 6.5
        river = (X[:, 1] > RIVER[0] - 30) & (X[:, 1] < RIVER[1]) & (X[:, 0] < RIVER[3])
        return X[f, :2], (X[:, 2] + np.where(river, 0.3, self.ground(X[:, :2])) - .35)[f]

    def under(self, q, high):
        """Highest road within reach that lies below `high` (else -99), and the lowest one above it (else 99)."""
        lo, hi = np.full(len(q), -99.0), np.full(len(q), 99.0)
        high = np.broadcast_to(high, (len(q),))
        for i, k in enumerate(self.rt.query_ball_point(q, 16.0)):
            k = np.array(k, int)
            if not len(k):
                continue
            k = k[np.hypot(*(self.road[k, :2] - q[i]).T) < self.road[k, 3] + 2.4]
            z = self.road[k, 2]
            a, b = z[z < high[i]], z[z >= high[i]]
            if len(a):
                lo[i] = a.max()
            if len(b):
                hi[i] = b.min()
        return lo, hi

    def free(self, p, r):
        """Which feet of radius r stand clear of every lane, of the drive and of the houses."""
        p = np.atleast_2d(np.asarray(p, float))
        ok = self.wt.query(p)[0] > 3.4 + r
        c = shapely.points(p)
        ok[np.unique(self.ltree.query(c, predicate="dwithin", distance=r + .35)[0])] = False
        ok[np.unique(self.htree.query(c, predicate="dwithin", distance=r + .15)[0])] = False
        return ok & shapely.contains_xy(self.G.land, *p.T)


# ---------------------------------------------------------------- heights
def chain(q, closed, low, top, usual, X, Z, grade):
    """Best chain of heights through the scanned tops along one line (dynamic programming, 12 m by 0.15 m): most tops within half a metre, no slope over the limit."""
    m = 4
    n = len(q) // m
    bins = np.arange(4.0, 36.0, .15)
    at = np.arange(n) * m
    r, i = cKDTree(q).query(X)
    f = r < 6.0
    node = np.minimum(np.round(i[f] / m).astype(int), n - 1)
    c = np.zeros((n, len(bins)))
    np.add.at(c, node, -np.exp(-((bins[None] - Z[f][:, None]) / .55) ** 2))
    c = np.maximum(c, -4.0)
    c += .12 * np.abs(bins[None] - usual[at][:, None]) ** .5 + 50.0 * np.maximum(low[at][:, None] - bins[None], 0) + 50.0 * np.maximum(bins[None] - top[at][:, None], 0)
    k = int(grade * m * STEP / .15)
    d0, back = c[0].copy(), np.zeros((n, len(bins)), int)
    for a in range(1, n):
        best = np.full(len(bins), 1e9)
        for d in range(-k, k + 1):
            v = np.full(len(bins), 1e9)
            v[max(d, 0):len(bins) + min(d, 0)] = d0[max(-d, 0):len(bins) - max(d, 0)] + .012 * abs(d)
            g = v < best
            best[g] = v[g]
            back[a][g] = d
        d0 = best + c[a]
    j = int(np.argmin(d0))
    z = np.zeros(n)
    for a in range(n - 1, -1, -1):
        z[a] = bins[j]
        j -= back[a][j]
    return np.interp(np.arange(len(q)), at, z)


def heights(T, S, stations):
    """One height for every track point: least squares with one-sided limits, tightened in rounds. Tracks beside each other share their height."""
    for kind in ("mover", "metrorail"):
        k = KIND[kind]
        tt = [t for t in T if t["kind"] == kind]
        at = np.cumsum([0] + [len(t["q"]) for t in tt])
        Q = np.concatenate([t["q"] for t in tt])
        n = len(Q)
        g = S.ground(Q)
        low, usual = g + k["least"], g + k["over"]
        sx, sz = S.scanned(Q)
        # the mover keeps its usual height away from the river and I-395: taller things beside it there are trees and the railway
        town = (kind == "mover") & ((Q[:, 1] > -480) | (Q[:, 1] < -1100)) & ~((Q[:, 0] > -2580) & (Q[:, 1] > 1030) & (Q[:, 1] < 1330))
        u, top = S.under(Q, g + 9.5 if kind == "mover" else 99.0)
        low = np.maximum(low, np.where(u > -90, u + AIR + k["depth"], -99))
        top = np.where(top < 90, top - 1.6 - k["car"] - .15, 99.0)
        top = np.where(town, np.minimum(top, np.maximum(usual + 1.6, low + .6)), top)
        w = (Q[:, 1] > RIVER[0]) & (Q[:, 1] < RIVER[1]) & (Q[:, 0] > RIVER[2]) & (Q[:, 0] < RIVER[3])
        low[w] = np.maximum(low[w], RIVER[4] + k["depth"])
        if kind == "metrorail":                                            # the railway passes over the mover
            M = np.concatenate([np.c_[t["q"], t["z"]] for t in T if t["kind"] == "mover"])
            d, i = cKDTree(M[:, :2]).query(Q)
            f = d < 5.0
            low[f] = np.maximum(low[f], M[i[f], 2] + KIND["mover"]["car"] + .9 + k["depth"])
        A = lambda i, j, v, m: coo_matrix((v, (i, j)), (m, n))
        E, g2 = [], []
        for a, t in zip(at, tt):
            i = np.arange(len(t["q"])) + a
            if t["closed"]:
                E.append(np.c_[np.roll(i, 1), i, np.roll(i, -1)])
                g2.append(np.c_[i, np.roll(i, -1)])
            else:
                E.append(np.c_[i[:-2], i[1:-1], i[2:]])
                g2.append(np.c_[i[:-1], i[1:]])
        E, g2 = np.concatenate(E), np.concatenate(g2)
        m = len(E)
        bend = A(np.tile(np.arange(m), 3), E.T.ravel(), np.r_[np.ones(m), -2 * np.ones(m), np.ones(m)], m) * 45.0
        tan = np.concatenate([tangents(t["q"], t["closed"]) for t in tt])
        pr = np.array(sorted(cKDTree(Q).query_pairs(5.4)))
        pr = pr[np.abs(pr[:, 0] - pr[:, 1]) > 6]
        far = np.abs(((Q[pr[:, 0]] - Q[pr[:, 1]]) * tan[pr[:, 0]]).sum(1))
        pr, far = pr[far < 1.6], far[far < 1.6]
        m = len(pr)
        tie = A(np.tile(np.arange(m), 2), pr.T.ravel(), np.r_[np.ones(m), -np.ones(m)], m) * 3.0
        lev = []
        for s in stations:
            if s["kind"] == kind:
                i = np.nonzero(np.hypot(*(Q - s["at"]).T) < s["half"] + 4)[0]
                lev += [(i[0], j) for j in i[1:]]
        lev = np.array(lev)
        m = len(lev)
        flat = A(np.tile(np.arange(m), 2), lev.T.ravel(), np.r_[np.ones(m), -np.ones(m)], m) * 2.0
        for lim, sg, r in ((low, 1, .9), (top, -1, .85)):                  # a limit reaches as far along the line as the slope allows
            up = np.maximum if sg > 0 else np.minimum
            for _ in range(900):
                old = lim.copy()
                f = k["grade"] * r * STEP * sg
                for i, j in ((g2[:, 0], g2[:, 1]), (g2[:, 1], g2[:, 0])):
                    up.at(lim, j, lim[i] - f)
                if sg > 0:
                    for i, j in ((pr[:, 0], pr[:, 1]), (pr[:, 1], pr[:, 0])):
                        up.at(lim, j, lim[i] - far * k["grade"])
                    for i, j in ((lev[:, 0], lev[:, 1]), (lev[:, 1], lev[:, 0])):
                        up.at(lim, j, lim[i])
                if np.abs(lim - old).max() < 1e-4:
                    break
        top = np.maximum(top, low + .1)                                    # the road below comes first
        way = np.concatenate([gaussian_filter1d(chain(Q[a:b], t["closed"], low[a:b], top[a:b], usual[a:b], sx, sz, k["grade"]), 9.0, mode="wrap" if t["closed"] else "nearest") for a, b, t in zip(at, at[1:], tt)])
        want = np.minimum(np.maximum(low, way), top - .1)
        base = vstack([bend, tie, flat, diags(np.full(n, .5))]).tocsr()
        rhs = np.r_[np.zeros(base.shape[0] - n), want * .5]
        N0, b0 = base.T @ base, base.T @ rhs
        z, hold, cap, steep, sg = low.copy(), np.zeros(n), np.zeros(n), np.zeros(len(g2)), np.ones(len(g2))
        D = A(np.tile(np.arange(len(g2)), 2), g2.T.ravel(), np.r_[-np.ones(len(g2)), np.ones(len(g2))], len(g2)).tocsr()
        lim = k["grade"] * STEP
        for _ in range(70):
            hold = np.minimum(np.where(z < low + .02, np.maximum(hold * 1.5, 1.0), hold * .5), 4e3)
            cap = np.where(z > top, np.minimum(np.maximum(cap * 1.5, 1.0), 4e3), cap * .5)
            dz = z[g2[:, 1]] - z[g2[:, 0]]
            steep = np.minimum(np.where(np.abs(dz) > lim * .97, np.maximum(steep * 1.4, 4.0), steep * .6), 1e4)
            sg = np.sign(dz)
            z = spsolve((N0 + diags(hold + cap) + D.T @ diags(steep) @ D).tocsc(), b0 + hold * (low + .05) + cap * np.minimum(top, 90) + D.T @ (steep * sg * lim * .95))
        r, i = cKDTree(Q).query(sx)
        e = np.abs(z[i[r < 2.4]] - sz[r < 2.4])
        print("%s: %d of %d scanned tops within 1 m of the running surface, their median difference %.2f m" % (kind, (e < 1).sum(), len(e), np.median(e[e < 1])))
        for a, b, t in zip(at, at[1:], tt):
            t.update(z=z[a:b], g=g[a:b], low=low[a:b], top=top[a:b])


# ---------------------------------------------------------------- stations, columns, what can be seen
def stations(T, S, st, pf):
    """The map's stations with the houses the city would put there: a platform hall mapped as a building becomes our station with its outline and its measured roof, not a closed block across the track."""
    out = []
    for name, kind, p in st:
        tt = [t for t in T if t["kind"] == kind]
        Q = np.concatenate([np.c_[t["q"], t["z"]] for t in tt])
        U = np.concatenate([tangents(t["q"], t["closed"]) for t in tt])
        k = int(np.argmin(np.hypot(*(Q[:, :2] - p).T)))
        if np.hypot(*(Q[k, :2] - p)) > 14 or S.wt.query(p)[0] > 620:
            continue
        u, z = U[k], float(Q[k, 2])
        r = np.array([u[1], -u[0]])
        d = Q[:, :2] - Q[k, :2]
        lat = (d @ r)[(np.abs(d @ u) < 4) & (np.abs(d @ r) < 12) & (np.abs(Q[:, 2] - z) < 1)]
        c = Q[k, :2] + r * (lat.min() + lat.max()) / 2
        way = shapely.union_all([LineString(t["q"]).buffer(KIND[kind]["deck"]) for t in tt])
        hs = [S.houses[i] for i in S.htree.query(Point(c).buffer(48))]
        hs = [h for h in hs if h.area < 1300 and h.roof_z > z - 1.5 and h.roof_z < z + 14 and h.poly.intersection(way).area > 8 and np.hypot(*(h.c - c)) < 48]
        plan, roof = None, 0.0
        if hs:
            plan = shapely.union_all([h.poly for h in hs]).buffer(.6, join_style=2).buffer(-.6, join_style=2)
            plan = max(getattr(plan, "geoms", [plan]), key=lambda g: g.area)
            roof = max(h.roof_z for h in hs)
        half = 17.0 if kind == "mover" else 45.0
        if plan is None or plan.area < 150 or roof < z + 3.6:              # not mapped, or only a stair: the usual platforms
            w = (lat.max() - lat.min()) / 2
            gap = 2 * w - 2 * KIND[kind]["deck"]
            side = w + KIND[kind]["deck"] + (.4 if gap > 2.6 else 3.2)
            q = [c + u * a + r * b for a, b in ((-half, -side), (half, -side), (half, side), (-half, side))]
            plan, roof = shapely.Polygon(q), z + 5.4
        parts = {h.id.split("#")[0] for h in hs}
        out.append(dict(name=NAMES.get(name, name.split("/")[0].upper()), kind=kind, at=c, u=u, half=half, z=z, g=float(S.ground(c[None])[0]), plan=plan.simplify(.15), roof=float(roof),
                        skip=sorted(h.id for h in S.houses if h.id.split("#")[0] in parts and (h in hs or h.area < 700 and Point(h.c).distance(plan) < 3)), near=float(S.wt.query(c)[0])))
    return out


def halls(st, T, S):
    """Columns below each hall and the place of its lift tower, where the ground is free."""
    for s in st:
        way = shapely.union_all([LineString(t["q"]).buffer(KIND[s["kind"]]["deck"] + .5) for t in T if t["kind"] == s["kind"]])
        free = s["plan"].difference(way)
        g = free.buffer(-.7)
        feet = []
        for p in getattr(g, "geoms", [g]):
            if p.is_empty or p.area < 2:
                continue
            for c in np.arange(0, p.exterior.length, 2.0):
                q = np.array(p.exterior.interpolate(c).coords[0])
                if all(np.hypot(*(q - f)) > 8.5 for f in feet) and S.free(q, .34)[0]:
                    feet.append(q)
        z = S.ground(np.array(feet)) if feet else []
        s["feet"] = [[*map(float, f), float(a)] for f, a in zip(feet, z)]
        r = np.array([s["u"][1], -s["u"][0]])
        c = np.array(s["plan"].centroid.coords[0])
        best = None
        for a in np.arange(-26, 26.1, 1.0):                                # 4 m by 3.1 m, beside or inside the hall, clear of tracks and lanes
            for b in np.arange(-14, 14.1, .5):
                q = c + s["u"] * a + r * b
                d = s["plan"].distance(Point(q))
                if d > 1.2 or way.distance(Point(q)) < 2.3 or any(np.hypot(*(q - f)) < 2.6 for f in feet):
                    continue
                v = d + .02 * abs(abs(a) - 14)
                if (best is None or v < best[0]) and S.free([q + s["u"] * x + r * y for x in (-2, 2) for y in (-1.6, 1.6)], .05).all():
                    best = (v, q)
        if best:
            s["tower"] = [*map(float, best[1]), float(S.ground(best[1][None])[0]), 2.0]


def runs_of(k):
    d = np.diff(np.r_[0, np.asarray(k).astype(int), 0])
    return list(zip(np.nonzero(d == 1)[0], np.nonzero(d == -1)[0] - 1))


def pieces(T):
    """What is built: every stretch once, although several services share it. [(line, first, last point)]"""
    done, out = [], []
    for i, t in enumerate(T):
        ok = np.ones(len(t["q"]), bool)
        for d in done:
            if d["kind"] == t["kind"]:
                r, k = cKDTree(d["q"]).query(t["q"])
                ok &= (r > .7) | (np.abs(d["z"][k] - t["z"]) > 1.2)
        if t["name"] == "brickell":                                        # out of the stump and back into it
            r, k = cKDTree(t["q"]).query(t["q"], k=8)
            ok &= ~((np.where((r < .7) & (np.abs(k - np.arange(len(k))[:, None]) > 20), k, 1 << 30).min(1)) < np.arange(len(ok)))
        out += [(i, max(a - 1, 0), min(b + 1, len(ok) - 1)) for a, b in runs_of(ok) if b - a > 2]
        done.append(t)
    return out


def columns(T, P, S, st):
    """One column per span under both tracks where they run side by side. Its place on the line and beside it is the cheapest one whose foot is free; where a road is too wide, two feet carry a beam."""
    out, why = [], []
    off = np.r_[0, np.ravel([(a, -a) for a in np.arange(.5, 16.6, .5)])]
    for kind in ("mover", "metrorail"):
        k = KIND[kind]
        b = [(T[i], a, e) for i, a, e in P if T[i]["kind"] == kind]
        A = np.concatenate([np.c_[t["q"][a:e + 1], t["z"][a:e + 1], t["g"][a:e + 1]] for t, a, e in b])
        U = np.concatenate([tangents(t["q"], t["closed"])[a:e + 1] for t, a, e in b])
        low = np.concatenate([np.c_[t["q"], t["z"]] for t in T if t["kind"] == "mover"]) if kind == "metrorail" else None
        lt = cKDTree(low[:, :2]) if low is not None else None
        tree, have, base = cKDTree(A[:, :2]), np.zeros(len(A), bool), 0
        for t, a, e in b:
            m = e - a + 1
            last = -1e9
            i = 0
            while i < m:
                if have[base + i]:
                    last = i
                    i += 1
                    continue
                if last >= 0:                                              # the other track's column is near enough
                    n = np.nonzero(have[base + i:base + min(m, last + int(1.3 * k["span"] / STEP) + 1)])[0]
                    if len(n):
                        i += int(n[0])
                        continue
                    if (m - 1 - last) * STEP < k["span"] * .7:             # the end of the line rests on the last one
                        break
                want = i if last < 0 else min(m - 1, last + int(round(k["span"] / STEP)))
                w = np.arange(max(last + 4 if last >= 0 else 0, want - 5), min(m, (last if last >= 0 else want) + int(k["longest"] / STEP) + 1))
                w = w[~have[base + w]]
                if not len(w):
                    i += 1
                    continue
                best = None
                for q in w[np.argsort(np.abs(w - want))]:
                    c0 = 1.0 * abs(q - want)
                    if best and best[0] <= c0:
                        break
                    p, u = A[base + q], U[base + q]
                    r = np.array([u[1], -u[0]])
                    mates = [x for x in tree.query_ball_point(p[:2], 7.0) if abs((A[x, :2] - p[:2]) @ u) < 1.6 and abs(U[x] @ u) > .93 and abs(A[x, 2] - p[2]) < .5]
                    lat = np.array([(A[x, :2] - p[:2]) @ r for x in mates] + [0.0])
                    mid, w2 = (lat.min() + lat.max()) / 2, (lat.max() - lat.min()) / 2
                    pos = p[:2] + r * (mid + off)[:, None]
                    ok = S.free(pos, k["r"])
                    if lt is not None:
                        d, x = lt.query(pos)
                        ok &= (d > 1.7 + k["r"]) | (low[x, 2] > p[2])
                    if ok[0]:
                        cand = (c0, [0.0])
                    else:
                        one = [(c0 + 1.5 + 2.2 * abs(o), [o]) for o, f in zip(off, ok) if f and abs(o) <= w2 + 3.2]
                        L, R = [-o for o, f in zip(off, ok) if f and -16.6 < o < -w2 - .5], [o for o, f in zip(off, ok) if f and w2 + .5 < o < 16.6]
                        two = [(c0 + 9 + .5 * (x + y), [-x, y]) for x in L[:3] for y in R[:3]]
                        cand = min(one + two, key=lambda v: v[0], default=None)
                    if cand and (best is None or cand[0] < best[0]):
                        best = (cand[0], q, mid, w2, cand[1], u, r)
                if best is None:
                    if len(S.htree.query(Point(A[base + min(m - 1, want), :2]), predicate="dwithin", distance=4.5)):      # through or along a house that carries it
                        last = want
                        i = want + 1
                        continue
                    why.append((kind, [round(float(v)) for v in A[base + min(m - 1, want), :2]]))
                    last = want                                            # a longer span: counted by the check
                    i = want + 1
                    continue
                _, q, mid, w2, foot, u, r = best
                p = A[base + q]
                o = p[:2] + r * mid
                f = np.array([o + r * v for v in foot])
                out.append(dict(kind=kind, at=o, u=u, w=float(w2), z=float(p[2] - k["depth"]), g=[float(v) for v in S.ground(f)], r=k["r"], feet=[float(v) for v in foot]))
                for x in tree.query_ball_point(o, w2 + 4.6):
                    if abs((A[x, :2] - o) @ u) < 4.6 and abs(A[x, 2] - p[2]) < 1.0:
                        have[x] = True
                last = q
                i = q + 1
            base += m
    return out, why


def visible(T, P, S):
    """Per point of each line: nearest distance in metres from which the drive's camera can see it (0 = never). Houses hide it, plants do not."""
    hd = np.gradient(S.way[:, :2], axis=0)
    hd /= np.maximum(np.hypot(*hd.T), 1e-9)[:, None]
    W, H = S.way[::3], hd[::3]
    wt = cKDTree(W[:, :2])
    top = np.array([h.roof_z + h.par for h in S.houses])
    cen = np.array([h.c for h in S.houses])
    rad = np.sqrt(np.array([h.area for h in S.houses])) / 2
    for t in T:
        t["near"] = np.zeros(len(t["q"]))
    own = np.array([getattr(h, "rail_skip", False) for h in S.houses])
    for i, a, e in P:
        t = T[i]
        for k in range(a, e + 1, 3):
            p = np.r_[t["q"][k], t["z"][k]]
            j = np.array(wt.query_ball_point(p[:2], FAR), int)
            d = p[:2] - W[j, :2]
            r = np.hypot(*d.T)
            f = ((d * H[j]).sum(1) > .55 * r) | (r < 30)
            j, r = j[f], r[f]
            o = np.argsort(r)
            j, r = j[o], r[o]
            for c in range(0, len(j), 24):                                 # nearest places first
                jj, rr = j[c:c + 24], r[c:c + 24]
                L = shapely.linestrings(np.stack([W[jj, :2], np.broadcast_to(p[:2], (len(jj), 2))], 1))
                l, h = S.htree.query(L, predicate="intersects")
                keep = ~own[h]
                l, h = l[keep], h[keep]
                x = np.clip((np.hypot(*(cen[h] - W[jj[l], :2]).T) + rad[h]) / np.maximum(rr[l], 1), 0, 1)
                line = W[jj[l], 2] + 2.3 + (p[2] + 1.2 - W[jj[l], 2] - 2.3) * x
                bad = np.zeros(len(jj), bool)
                bad[l[top[h] > line]] = True
                if not bad.all():
                    t["near"][k:k + 3] = max(rr[~bad][0], 1.0)
                    break
    for t in T:                                                            # services that share a stretch
        for i, a, e in P:
            if T[i] is not t:
                r, k = cKDTree(T[i]["q"][a:e + 1]).query(t["q"])
                f = (r < .7) & (np.abs(T[i]["z"][a:e + 1][k] - t["z"]) < 1.2)
                t["near"][f] = T[i]["near"][a:e + 1][k[f]]


def stops(T, st):
    """Where trains stand, metres along each line."""
    for t in T:
        s = []
        for q in st:
            if q["kind"] == t["kind"]:
                d = np.hypot(*(t["q"] - q["at"]).T)
                for a, b in runs_of(d < 13):
                    s.append(float((a + np.argmin(d[a:b + 1])) * STEP))
        t["stops"] = sorted(s)


def layout(slug):
    import wg_state
    G, K = wg_state.load(slug)
    make(slug, G, K)


def make(slug, G, K):
    S = Site(slug, G, K)
    T, names, pf, _ = tracks(slug)
    heights(T, S, [dict(kind=k, at=p, half=20 if k == "mover" else 45) for n, k, p in names])
    st = stations(T, S, names, pf)
    skip = {i for s in st for i in s["skip"]}
    for h in S.houses:
        h.rail_skip = h.id in skip
    keep = [h for h in S.houses if not h.rail_skip]
    all_ = S.houses, S.htree
    S.houses, S.htree = keep, shapely.STRtree([h.poly for h in keep])
    P = pieces(T)
    col, why = columns(T, P, S, st)
    print(len(P), "pieces,", len(col), "columns,", sum(len(c["feet"]) > 1 for c in col), "of them portals,", sum(len(c["feet"]) == 1 and c["feet"][0] != 0 for c in col), "beside the middle; no foot found at", why)
    halls(st, T, S)
    visible(T, P, S)
    S.houses, S.htree = all_
    stops(T, st)
    level = coast(slug, S, os.environ.get("P992_GATES"))
    r = lambda v, n=2: [round(float(x), n) for x in v]
    J = dict(schema="p992.rail/1", place=slug, axes="x east, y north, z up; z of a line is its running surface", credit="Tracks and stations (c) OpenStreetMap contributors, ODbL 1.0; heights from the USGS 3DEP laser scan, public domain", step=STEP,
             lines=[dict(name=t["name"], kind=t["kind"], closed=t["closed"], stops=r(t["stops"], 1), points=[r(p) for p in np.c_[t["q"], t["z"]]], near=[int(v) for v in t["near"]]) for t in T],
             pieces=[[int(v) for v in p] for p in P],
             columns=[dict(kind=c["kind"], at=r(c["at"]), u=r(c["u"], 4), w=round(c["w"], 2), z=round(c["z"], 2), g=r(c["g"]), r=c["r"], feet=r(c["feet"])) for c in col],
             stations=[dict(name=s["name"], kind=s["kind"], at=r(s["at"]), u=r(s["u"], 4), z=round(s["z"], 2), g=round(s["g"], 2), roof=round(s["roof"], 2), near=round(s["near"]), plan=[r(p) for p in np.asarray(s["plan"].exterior.coords)[:-1]], skip=s["skip"], feet=[r(f) for f in s["feet"]], **({"tower": r(s["tower"])} if "tower" in s else {})) for s in st], **({"level": level} if level else {}))
    json.dump(J, open(os.path.join(C.HERE, "districts", "rail_%s.json" % slug), "w"), separators=(",", ":"))
    json.dump(dict(schema="p992.guideway/1", place=slug, axes="x east, y north (as in the ambient file), third number: height of the running surface", credit=J["credit"],
                   lines=[dict(name=l["name"], kind="metromover" if l["kind"] == "mover" else "metrorail", raised=1, closed=l["closed"], stops=l["stops"], xy=l["points"] + (l["points"][:1] if l["closed"] else [])) for l in J["lines"]]),
              open(os.path.join(C.ROOT, "Runtime", "director", "paths", slug + ".guideway.json"), "w"), separators=(",", ":"))
    return J, S


# ---------------------------------------------------------------- the coast railway, at street level
BED, HEAVE = 1.95, .30                                                     # half width of the stones beside a track; how high the rail lies over the ground outside the streets
REACH = 420.0                                                              # metres of rails built to either side of the drive


def coast(slug, S, gates=None):
    """Rails of the tracks that cross the drive on the level, and the masts of their crossings. Heights: flush in the street, on stones outside; written into Runtime/director/paths/<slug>.rails.json (y, masts), which the trains and the lamps read.
    gates: what Runtime/director/tests/rail_dump.gd wrote, needed only for new masts."""
    f = os.path.join(C.ROOT, "Runtime", "director", "paths", slug + ".rails.json")
    if not os.path.exists(f):
        return None
    J = json.load(open(f))
    G = S.G
    drive = LineString(S.way[:, :2])
    out = []
    for t in J["tracks"]:
        if t["usage"] != "main":
            continue
        q = np.array(t["xz"], float) * [1, -1]
        q = resample(q, st=4.0)
        s = arc(q)
        c = shapely.points(q)
        d = np.full(len(q), 99.0)
        i, k = S.ltree.query(c, predicate="dwithin", distance=14.0)
        np.minimum.at(d, i, shapely.distance(c[i], np.array(S.lanes, object)[k]))      # metres to the next street
        g = gaussian_filter1d(S.ground(q), 1.5)
        z = np.where(d < 1.6, S.ground(q) + .012, g + .012 + HEAVE * np.clip((d - 1.6) / 9.0, 0, 1))
        w = np.clip(d / 5, 0, 1)
        z = w * gaussian_filter1d(z, 1.2) + (1 - w) * z
        t["xz"] = [[round(float(a), 2), round(float(-b), 2)] for a, b in q]
        t["y"] = [round(float(v), 3) for v in z]
        t["up"] = [0] * len(q)
        t["s"] = round(float(LineString(q).project(shapely.intersection(LineString(q), drive).centroid)), 1)
        out.append(dict(points=[[round(float(v), 3) for v in p] for p in np.c_[q, z]], street=[int(v < 1.6) for v in d], keep=[int(abs(v - t["s"]) < REACH) for v in s]))
    if gates and os.path.exists(gates):
        J["masts"] = masts(S, [np.array(t["points"]) for t in out], json.load(open(gates)))
    J["masts"] = [m for m in J.get("masts", []) if S.free([[m["at"][0], -m["at"][2]]], .28)[0]]      # a road has moved onto it: rather no mast than one in a lane
    json.dump(J, open(f, "w"), separators=(",", ":"))
    return dict(tracks=out)


def masts(S, tracks, gates):
    """A mast with an arm on each side of a crossing: beside the outermost lane, off the street, at least 3.4 m from the rails; the arm reaches over the lanes that arrive there."""
    L = shapely.union_all([LineString(t[:, :2]) for t in tracks])
    out = []
    for n, g in enumerate(gates):
        rail = np.array([g["rail"][0], -g["rail"][1]])
        c = np.array([g["at"][0], -g["at"][1]])
        nor = np.array([rail[1], -rail[0]])
        for side in (1, -1):
            pos, dr = [], []
            for l in g["lanes"]:
                d = np.array([l["dir"][0], -l["dir"][1]])
                if (d @ nor) * side < .5:
                    continue
                p = np.array(l["line"], float).reshape(-1, 3)
                p = np.c_[p[:, 0], -p[:, 2]]
                a = arc(p)
                v = l["s"] * a[-1] / l["len"]
                pos.append([np.interp(v, a, p[:, i]) for i in (0, 1)])
                dr.append(d)
            if not pos:
                continue
            pos, dr = np.array(pos), np.array(dr)
            u = max(dr, key=lambda d: (dr @ d > .97).sum() + .01 * abs(d @ nor))      # the main stream, not the turns
            right = np.array([u[1], -u[0]])
            keep = dr @ u > .97
            pos = pos[keep]
            x = pos @ right
            a = pos[np.argmax(x)]                                          # stop place of the lane at the kerb
            best = None
            for o in np.arange(1.6, 14, .4):
                for b in np.arange(-6, 7, 1.0):
                    p = a + right * o + u * b
                    if S.free(p, .30)[0] and 3.3 < L.distance(Point(p)):
                        v = o + .8 * abs(b - 2.0)
                        if (best is None or v < best[0]) and (p - c) @ u < 0:
                            best = v, p, o
            if not best:
                print("no place for a mast at crossing", n, "side", side)
                continue
            _, p, o = best
            arm = float(np.clip((p - pos[np.argmin(x)]) @ right + 1.3, 3.0, 11.5))
            out.append(dict(gate=n, at=[round(float(p[0]), 2), round(float(S.ground(p[None])[0] + S.G.kerb_h(p[None])[0]), 2), round(float(-p[1]), 2)], dir=[round(float(u[0]), 4), round(float(-u[1]), 4)], arm=round(arm, 1), tracks=len(tracks)))
    return out


# ---------------------------------------------------------------- shapes
WHITE, STEEL, DARK, YELLOW = (.56, .57, .55, .42), (.30, .31, .31, .45), (.012, .012, .013, .7), (.58, .37, .035, .6)
SEC = {"mover": [(-.80, -.28), (-.54, -1.35), (.54, -1.35), (.80, -.28)], "metrorail": [(-1.30, -.30), (-.92, -2.05), (.92, -2.05), (1.30, -.30)]}      # the beam under one track, seen along it
SLAB = {"mover": .28, "metrorail": .30}
CURB = {"mover": .34, "metrorail": .75}                                    # edge wall above the running surface: the railway's hides wheels and noise


class Rail:
    """The layout of a place, ready to be cut into tiles."""

    def __init__(self, slug, G=None):
        f = os.path.join(C.HERE, "districts", "rail_%s.json" % slug)
        self.J = json.load(open(f)) if os.path.exists(f) else None
        if not self.J:
            self.skip = frozenset()
            return
        self.skip = frozenset(i for s in self.J["stations"] for i in s["skip"])
        self.L = [dict(kind=l["kind"], closed=l["closed"], p=np.array(l["points"], float), near=np.array(l["near"])) for l in self.J["lines"]]
        for l in self.L:
            l["t"] = tangents(l["p"], l["closed"])
            l["dz"] = np.gradient(l["p"][:, 2]) / STEP
        self.run = []                                                      # stretches that can be seen, or throw a shadow on the drive
        for i, a, b in self.J["pieces"]:
            l = self.L[i]
            see = l["near"][a:b + 1] > 0
            see = np.convolve(see, np.ones(9), "same") > 0                 # 12 m more at each end
            self.run += [(l["kind"], l["p"][a + c:a + d + 1], l["t"][a + c:a + d + 1]) for c, d in runs_of(see) if d - c > 1]
        self.deck, self.tree, self.at = {}, {}, {}
        for k in KIND:
            q = [r for r in self.run if r[0] == k]
            if not q:
                continue
            g = shapely.union_all([LineString(r[1][:, :2]).buffer(KIND[k]["deck"], cap_style=2, quad_segs=3) for r in q])
            self.deck[k] = g.buffer(.80, quad_segs=2).buffer(-.80, quad_segs=2).simplify(.02)      # the walkway between two tracks closes the gap
            P, U = np.concatenate([r[1] for r in q]), np.concatenate([r[2] for r in q])
            Z = np.concatenate([np.gradient(r[1][:, 2]) / STEP for r in q])
            self.at[k], self.tree[k] = (P, U, Z), cKDTree(P[:, :2])
        self.col = [c for c in self.J["columns"] if c["kind"] in self.tree and self.tree[c["kind"]].query(c["at"])[0] < 6]
        self.st = [dict(s, poly=shapely.Polygon(s["plan"])) for s in self.J["stations"] if s["kind"] in self.tree and self.tree[s["kind"]].query(s["at"])[0] < 12]
        self.G, self.flat = G, None
        if G is not None:
            self.ground = lambda q: G.H(np.asarray(q, float))
            self.level(G)

    def z(self, kind, xy):
        """Height of the running surface beside its line."""
        P, U, Z = self.at[kind]
        _, k = self.tree[kind].query(xy)
        return P[k, 2] + ((xy - P[k, :2]) * U[k]).sum(1) * Z[k]

    def zone(self):
        """Everything within reach of a deck, a column or a hall, in plan."""
        if not hasattr(self, "_zone"):
            r = lambda c: np.array([c["u"][1], -c["u"][0]])
            self._zone = shapely.union_all([g.buffer(1.2) for g in self.deck.values()] + [s["poly"].buffer(.6) for s in self.st] + [Point(np.array(c["at"]) + r(c) * f).buffer(c["r"] + .8) for c in self.col for f in c["feet"]])
            shapely.prepare(self._zone)
        return self._zone

    def in_way(self, p, top=99.0):
        """Would a thing at p (x, y) whose top is at height `top` stand in a deck, a column or a station?"""
        if not self.J or not self.zone().contains(Point(p[0], p[1])):
            return False
        q = Point(p[0], p[1])
        for k, g in self.deck.items():
            if g.distance(q) < .9 and top > self.z(k, np.array([p[:2]], float))[0] - KIND[k]["depth"] - .4:
                return True
        for c in self.col:
            if abs(c["at"][0] - p[0]) < 16 and abs(c["at"][1] - p[1]) < 16:
                r = np.array([c["u"][1], -c["u"][0]])
                if any(np.hypot(*(np.array(c["at"]) + r * f - p[:2])) < c["r"] + .7 for f in c["feet"]):
                    return True
        return any(s["poly"].distance(q) < .5 and top > s["z"] for s in self.st)

    HIGH = {"acorn": 4.8, "lamp": 10.0, "signal": 7.5, "mast": 7.5, "pole": 9.5, "sign": 3.2}      # tops of street furniture, metres; everything else stays below the decks

    def clear(self, PR):
        """Takes out the furniture that would stand in a column or reach into a deck."""
        if not self.J:
            return
        top = lambda n: next((v for k, v in self.HIGH.items() if k in n), 2.0)
        gone = [i for i, it in enumerate(PR.items) if self.in_way(it[1], it[1][2] + top(it[0]))]
        gone = {id(PR.items[i]) for i in gone if "signal" not in PR.items[i][0]}      # a signal is never taken away: its mast ends below the deck
        PR.items = [it for it in PR.items if id(it) not in gone]
        for k, v in PR.by.items():
            PR.by[k] = [it for it in v if id(it) not in gone]
        print(len(gone), "lamps, posts and seats give way to the guideways")

    def level(self, G):
        """The strip of the tracks at street level belongs to the stones: no lawn, pavement or kerb stands in it. Changes only how this run cuts the ground, not the prepared city."""
        if not self.J or not self.J.get("level"):
            return
        self.flat = []
        for t in self.J["level"]["tracks"]:
            p, k, w = np.array(t["points"], float), np.array(t["keep"]) > 0, np.array(t["street"]) > 0
            self.flat.append((p[k], tangents(p[k]), w[k]))
        g = shapely.union_all([LineString(p[:, :2]).buffer(BED + .5, cap_style=2) for p, _, _ in self.flat])
        self.strip = g.buffer(.6).buffer(-.6)
        rim = self.strip.intersection(G.car.boundary)
        pts = [q for l in getattr(rim, "geoms", [rim]) if not l.is_empty and l.geom_type == "LineString" for q in np.asarray(shapely.segmentize(l, .8).coords)[:, :2]]
        if pts:                                                            # the kerb sinks to 2 cm where the rails run through it
            G.ramps = np.r_[np.asarray(G.ramps).reshape(-1, 2), np.array(pts)]
            G.__dict__.pop("_rk", None)
        was = G.classes

        def classes(B, pad=20):
            out = was(B, pad)
            if self.strip.intersects(B):
                for k in [k for k in out if k not in ("road", "pool", "pond")]:
                    out[k] = out[k].difference(self.strip)
                    if out[k].is_empty:
                        del out[k]
            return out
        G.classes = classes

    def rails(self, m, B, lod):
        """Stones, sleepers and rails; in the street concrete panels with the rails flush in them."""
        import wg_bridge as W
        x0, y0, x1, y1 = B.bounds
        G = self.G
        for p, t, w in self.flat:
            mid = (p[1:] + p[:-1]) / 2
            own = (mid[:, 0] >= x0) & (mid[:, 0] < x1) & (mid[:, 1] >= y0) & (mid[:, 1] < y1)
            if not own.any():
                continue
            r = np.c_[t[:, 1], -t[:, 0]]
            s = arc(p)
            st = w[1:] | w[:-1]                                            # this step lies in the street
            at = lambda u, z: np.c_[p[:, :2] + r * u, p[:, 2] + z]
            def band(mat, a, b, k, col=None, uvw=1.0, **kw):
                if (k & own).any():
                    q = np.stack([a[:-1], b[:-1], b[1:], a[1:]], 1)[k & own]
                    n = np.cross(q[:, 1] - q[:, 0], q[:, 3] - q[:, 0])
                    q[n[:, 2] < -1e-6] = q[n[:, 2] < -1e-6][:, ::-1]
                    m.quads(mat, q, uv=q[..., :2] * uvw, **({} if col is None else {"col": col}), **kw)
            foot = np.maximum(np.minimum(self.ground(at(BED + .75, 0)[:, :2]), self.ground(at(-BED - .75, 0)[:, :2])) - p[:, 2] - .10, -1.5)
            band("roof", at(-BED, -.15), at(BED, -.15), ~st)
            band("roof", at(-BED - .85, foot), at(-BED, -.15), ~st)
            band("roof", at(BED, -.15), at(BED + .85, foot), ~st)
            for u0, u1 in ((-1.55, -.80), (-.635, .635), (.80, 1.55)):      # panels; the gap beside each rail is for the wheel flange
                x = r[:-1][st & own]
                band("road_concrete", at(u0, .0), at(u1, .0), st, uv2=np.c_[x[:, 0], -x[:, 1]])      # a road surface: the lanes go across the rails
            for u in (-.7175, .7175):
                band("trim", at(u - .085, -.045), at(u + .085, -.045), st, col=DARK)
                band("trim", at(u - .036, .0), at(u + .036, .0), np.ones(len(st), bool), col=(.42, .41, .39, .28))
                if not lod:
                    for sg in (-1, 1):                                     # web and foot, rusty
                        a, b = at(u + sg * .036, .0), at(u + sg * .036, -.05)
                        c, d = at(u + sg * .02, -.05), at(u + sg * .07, -.15)
                        for A, D in ((a, b), (c, d)):
                            k = ~st & own
                            if k.any():
                                q = np.stack([A[:-1], D[:-1], D[1:], A[1:]], 1)[k]
                                n = np.cross(q[:, 1] - q[:, 0], q[:, 3] - q[:, 0])[:, :2]
                                f = (n * r[:-1][k]).sum(1) * sg < 0
                                q[f] = q[f][:, ::-1]
                                m.quads("trim", q, col=(.105, .055, .032, .85))
            if lod:
                continue
            q = np.arange(.3, s[-1], .60)                                   # concrete sleepers
            k = np.clip(np.searchsorted(s, q) - 1, 0, len(s) - 2)
            q, k = q[own[k] & ~st[k]], k[own[k] & ~st[k]]
            f = ((q - s[k]) / (s[k + 1] - s[k]))[:, None]
            c, d, n = p[k] + (p[k + 1] - p[k]) * f, t[k], r[k]
            z = c[:, 2] - .125
            for (a0, b0), (a1, b1) in (((-.13, -1.28), (.13, 1.28)),):
                P = lambda a, b, h: np.c_[c[:, :2] + d * a + n * b, z + h]
                m.quads("concrete", np.stack([P(a0, b1, 0), P(a1, b1, 0), P(a1, b0, 0), P(a0, b0, 0)], 1)[:, ::-1], uv=np.array([[0, 0], [2.5, 0], [2.5, .26], [0, .26]]))
                for a, sg in ((a0, -1), (a1, 1)):
                    x = np.stack([P(a, b0, -.05), P(a, b1, -.05), P(a, b1, 0), P(a, b0, 0)], 1)
                    m.quads("concrete", x if sg < 0 else x[:, ::-1], uv=np.array([[0, 0], [2.5, 0], [2.5, .05], [0, .05]]))

    # ------------------------------------------------------------ one tile
    def tile(self, nodes, B, lod):
        if not self.J:
            return
        if getattr(self, "flat", None) and self.strip.intersects(B):
            m = C.Mesh()
            self.rails(m, B, lod)
            if m.parts:
                nodes.setdefault("ground", C.Mesh()).merge(m)
        if not any(g.intersects(B) for g in self.deck.values()) and not any(s["poly"].intersects(B) for s in self.st):
            return
        m = C.Mesh()
        for k in self.deck:
            self.slab(m, k, B, lod)
        for kind, p, t in self.run:
            self.beam(m, kind, p, t, B, lod)
        for c in self.col:
            if B.contains(Point(c["at"])):
                self.column(m, c, lod)
        for s in self.st:
            if B.contains(Point(s["at"])):
                self.station(m, s, lod)
        if m.parts:
            nodes.setdefault("bridges", C.Mesh()).merge(m)

    def slab(self, m, kind, B, lod):
        """The deck: top, underside between the beams, edge walls with their stains, hand rails."""
        from wg_ground import ear, polys
        import wg_bridge as W
        g = self.deck[kind].intersection(B)
        x0, y0, x1, y1 = B.bounds
        h = SLAB[kind]
        for p in polys(g):
            p = shapely.segmentize(p, 9.0 if not lod else 24.0)
            v, f = ear(p)
            z = self.z(kind, v)
            m.add("concrete", np.c_[v, z - .02], f, uv=v)
            m.add("concrete", np.c_[v, z - h], f[:, ::-1], uv=v)
            for hole, ring in enumerate((p.exterior, *p.interiors)):
                q = np.asarray(ring.coords)[:, :2]
                if not ring.is_ccw:
                    q = q[::-1]
                if hole:
                    q = q[::-1]
                a, b = q[:-1], q[1:]
                e = b - a
                w = np.hypot(*e.T)
                on = lambda i, v0: (np.abs(a[:, i] - v0) < 1e-6) & (np.abs(b[:, i] - v0) < 1e-6)
                k = (w > .02) & ~(on(0, x0) | on(0, x1) | on(1, y0) | on(1, y1))      # not where the next tile goes on
                if not k.any():
                    continue
                n = np.c_[e[:, 1], -e[:, 0]] / np.maximum(w, 1e-9)[:, None]
                # smooth over the corners of a bend
                s = np.r_[0, np.cumsum(w)]
                za, zb = self.z(kind, a), self.z(kind, b)
                up, lo = CURB[kind], h + .12
                a, b, n, za, zb, sa, sb = a[k], b[k], n[k], za[k], zb[k], s[:-1][k], s[1:][k]
                H = up + lo
                Q = lambda A, B_, z0, z1: np.stack([np.c_[A, za + z0], np.c_[B_, zb + z0], np.c_[B_, zb + z1], np.c_[A, za + z1]], 1)
                uv = lambda v0, v1: np.stack([np.c_[sa, 0 * sa + v0], np.c_[sb, 0 * sa + v0], np.c_[sb, 0 * sa + v1], np.c_[sa, 0 * sa + v1]], 1)
                look = dict(col=W.PALE, uv2=(H, 0), c0=(0, -30, 0, 0))
                m.quads("barrier", Q(a, b, -lo, up), uv=uv(0, H), **look)
                d = n * .20
                m.quads("barrier", np.stack([np.c_[a, za + up], np.c_[b, zb + up], np.c_[b - d, zb + up], np.c_[a - d, za + up]], 1), uv=uv(H - .2, H), **look)
                m.quads("barrier", np.stack([np.c_[b - d, zb], np.c_[a - d, za], np.c_[a - d, za + up], np.c_[b - d, zb + up]], 1), uv=uv(0, up), **look)
                m.quads("concrete", np.stack([np.c_[a - d, za - lo], np.c_[b - d, zb - lo], np.c_[b, zb - lo], np.c_[a, za - lo]], 1), uv=uv(0, .2))      # the drip edge
                m.quads("concrete", np.stack([np.c_[a - d, za - lo], np.c_[a - d, za - h], np.c_[b - d, zb - h], np.c_[b - d, zb - lo]], 1), uv=uv(0, .2))
                if lod or kind == "metrorail":
                    if not lod:
                        self.rail(m, a - d / 2, b - d / 2, n, za + up, zb + up, .32, w[k], (.30,))
                    continue
                self.rail(m, a - d / 2, b - d / 2, n, za + up, zb + up, .78, w[k], (.76, .38))

    def rail(self, m, a, b, n, za, zb, high, w, bars):
        """Galvanised hand rail: square tubes on posts."""
        o = n * .025
        for h in bars:
            for sg in (1, -1):
                A, B_ = (a, b) if sg > 0 else (b, a)
                zA, zB = (za, zb) if sg > 0 else (zb, za)
                m.quads("trim", np.stack([np.c_[A + o * sg, zA + h - .025], np.c_[B_ + o * sg, zB + h - .025], np.c_[B_ + o * sg, zB + h + .025], np.c_[A + o * sg, zA + h + .025]], 1), col=STEEL)
            m.quads("trim", np.stack([np.c_[a - o, za + h - .025], np.c_[b - o, zb + h - .025], np.c_[b + o, zb + h - .025], np.c_[a + o, za + h - .025]], 1), col=STEEL)
        r = np.concatenate([np.c_[np.full(max(1, int(round(l / 2.2))), i), (np.arange(max(1, int(round(l / 2.2)))) + .5) / max(1, int(round(l / 2.2)))] for i, l in enumerate(w)] or [np.zeros((0, 2))])
        i, f = r[:, 0].astype(int), r[:, 1:]
        p, z, nn = a[i] + (b[i] - a[i]) * f, za[i] + (zb[i] - za[i]) * f[:, 0], n[i]
        t = np.c_[-nn[:, 1], nn[:, 0]]
        for sg in (1, -1):
            A, D = p - t * .025 * sg + nn * .025 * sg, p + t * .025 * sg + nn * .025 * sg
            m.quads("trim", np.stack([np.c_[A, z], np.c_[D, z], np.c_[D, z + high], np.c_[A, z + high]], 1), col=STEEL)
            A, D = p - nn * .025 * sg - t * .025 * sg, p + nn * .025 * sg - t * .025 * sg
            m.quads("trim", np.stack([np.c_[A, z], np.c_[D, z], np.c_[D, z + high], np.c_[A, z + high]], 1), col=STEEL)

    def beam(self, m, kind, p, t, B, lod):
        """The concrete beam under one track, a cable pipe along it."""
        import wg_bridge as W
        keep = [0]                                                         # fewer steps on straights
        for i in range(1, len(p) - 1):
            j = keep[-1]
            if abs(t[i] @ [-t[j][1], t[j][0]]) > (.02 if not lod else .06) or i - j >= (4 if not lod else 8):
                keep.append(i)
        k = np.r_[keep, len(p) - 1]
        p, t = p[k], t[k]
        mid = (p[1:] + p[:-1]) / 2
        x0, y0, x1, y1 = B.bounds
        own = (mid[:, 0] >= x0) & (mid[:, 0] < x1) & (mid[:, 1] >= y0) & (mid[:, 1] < y1)
        if not own.any():
            return
        s = np.r_[0, np.cumsum(np.hypot(*np.diff(p[:, :2], axis=0).T))]
        r = np.c_[t[:, 1], -t[:, 0]]
        S = [np.c_[p[:, :2] + r * u, p[:, 2] + z] for u, z in SEC[kind]]
        nrm = lambda u0, z0, u1, z1: np.c_[r * (z1 - z0) * -1, np.full(len(p), u1 - u0)] * -1
        H = SEC[kind][0][1] - SEC[kind][1][1]
        for e, mat in ((0, "barrier"), (1, "concrete"), (2, "barrier")):
            P, Q = S[e], S[e + 1]
            (u0, z0), (u1, z1) = SEC[kind][e], SEC[kind][e + 1]
            l = math.hypot(u1 - u0, z1 - z0)
            nn = np.c_[r * (z1 - z0) / l, np.full(len(p), -(u1 - u0) / l)]      # outwards
            q = np.stack([P[:-1], Q[:-1], Q[1:], P[1:]], 1)[own]
            n4 = np.stack([nn[:-1], nn[:-1], nn[1:], nn[1:]], 1)[own]
            va, vb = (H, 0) if e == 0 else (0, l) if e == 1 else (0, H)
            uv = np.stack([np.c_[s[:-1], 0 * s[1:] + va], np.c_[s[:-1], 0 * s[1:] + vb], np.c_[s[1:], 0 * s[1:] + vb], np.c_[s[1:], 0 * s[1:] + va]], 1)[own]
            if e == 1:
                uv = q[..., :2]
            c = np.cross(q[:, 1] - q[:, 0], q[:, 3] - q[:, 0])
            if (c * n4[:, 0]).sum() < 0:
                q, n4, uv = q[:, ::-1], n4[:, ::-1], uv[:, ::-1]
            f = (np.arange(len(q))[:, None] * 4 + [[0, 1, 2, 0, 2, 3]]).reshape(-1, 3)
            kw = dict(col=W.PALE, uv2=(H, 0), c0=(0, -30, 0, 0)) if mat == "barrier" else {}
            m.add(mat, q.reshape(-1, 3), f, n=n4.reshape(-1, 3), uv=uv.reshape(-1, 2), **kw)
        for i, sg in ((0, 1), (len(p) - 1, -1)):                           # closed ends
            if x0 <= p[i, 0] < x1 and y0 <= p[i, 1] < y1:
                q = np.array([S[0][i], S[3][i], S[2][i], S[1][i]])
                m.quads("barrier", (q if sg > 0 else q[::-1])[None], col=W.PALE, uv2=(H, 0), c0=(0, -30, 0, 0), uv=np.array([[[0, H], [1.6, H], [1.6, 0], [0, 0]]]))
        if lod:
            return
        d = .055                                                           # power and signal cables in a pipe on brackets
        u, z = SEC[kind][3][0] * .5 + SEC[kind][2][0] * .5 + .10, (SEC[kind][3][1] + SEC[kind][2][1]) / 2 + .18
        R = [np.c_[p[:, :2] + r * (u + a), p[:, 2] + z + b] for a, b in ((-d, d), (d, d), (d, -d), (-d, -d))]
        for A, D in ((R[0], R[1]), (R[1], R[2]), (R[2], R[3])):
            q = np.stack([A[:-1], D[:-1], D[1:], A[1:]], 1)[own]
            m.quads("trim", q, col=(.26, .265, .26, .55))

    def column(self, m, c, lod):
        """Column with a hammer head, or two legs and a beam; bearings, joints of the beams above it, a rain pipe."""
        import wg_bridge as W
        fr = W.Frame(c["at"], c["u"])
        r, w, zt, big = c["r"], c["w"], c["z"], c["kind"] == "metrorail"
        zc = zt - .12
        n = 20 if not lod else 8
        half = SEC[c["kind"]][2][0]
        u0, u1 = -w - half - .28, w + half + .28
        feet = c["feet"]
        ws = 1.35 if not big else 2.0
        h0 = (.95 if not big else 1.35) + (.25 if len(feet) > 1 else 0)
        u0, u1 = min(u0, min(feet) - r - .15), max(u1, max(feet) + r + .15)
        W.cap(fr, m, u0, u1, zc, ws, h0, r)
        for f, g in zip(feet, c["g"]):
            p = fr.at(0, f)
            top = zc - h0 - .2 + (.30 if abs(f) > (u1 - u0) * .3 else 0)
            W.prism(m, "barrier", p, g - .5, top + .25, r, n=n, cap=False, col=W.PALE, top=zc, base=g)
            if not lod:
                W.prism(m, "barrier", p, g - .3, g + .16, r + .28, r + .24, n=n, col=(.50, .48, .43, .9), top=g + .16, base=g)      # footing
                a = fr.at(.0, f + (r + .05) * (1 if f >= 0 else -1))
                W.prism(m, "trim", a, g + .1, top, .055, n=6, cap=False, col=(.33, .33, .32, .6))      # rain water
        if lod:
            return
        for x in sorted({round(-w, 2), round(w, 2)}):
            for o in (-.30, .30):
                for e in (-1, 1):
                    fr.box(m, "trim", o - .16, o + .16, x + e * half * .62 - .17, x + e * half * .62 + .17, zc - .01, zt + .005, col=(.03, .03, .032, .8))
            self.joint(m, c["kind"], fr, x, zt)

    def joint(self, m, kind, fr, x, zt):
        """Where two spans meet: a dark gap round the beam."""
        S = SEC[kind]
        z = zt - S[1][1]
        for (ua, za), (ub, zb) in zip(S, S[1:]):
            l = math.hypot(ub - ua, zb - za)
            nu, nz = (zb - za) / l * .006, -(ub - ua) / l * .006
            q = np.array([[*fr.at(s, x + u + nu), z + zz + nz] for s, u, zz in ((-.03, ua, za), (-.03, ub, zb), (.03, ub, zb), (.03, ua, za))])
            d = np.r_[fr.r * nu, nz]
            if np.cross(q[1] - q[0], q[3] - q[0]) @ d < 0:
                q = q[::-1]
            m.quads("trim", q[None], col=DARK)

    def station(self, m, s, lod):
        """Open hall over the tracks: platforms beside them, posts, a light roof at its measured height, lamps under it, a lift tower, columns below."""
        from wg_ground import ear, polys
        import wg_bridge as W
        kind, z, roof = s["kind"], s["z"], s["roof"]
        plan = s["poly"]
        zp = z + (1.02 if kind == "mover" else 1.10)
        way = self.deck[kind].buffer(.06, join_style=2)
        plat = plan.difference(way).buffer(-.35, join_style=2).buffer(.35, join_style=2)
        u = np.array(s["u"])
        for p in polys(plat):
            if p.area < 14:
                continue
            p = p.simplify(.05)
            v, f = ear(p)
            m.add("concrete", np.c_[v, np.full(len(v), zp)], f, uv=v)
            zb = z - .75
            m.add("concrete", np.c_[v, np.full(len(v), zb)], f[:, ::-1], uv=v)
            q = np.asarray(p.exterior.coords)[:, :2]
            q = q if p.exterior.is_ccw else q[::-1]
            a, b = q[:-1], q[1:]
            e = b - a
            w = np.hypot(*e.T)
            n = np.c_[e[:, 1], -e[:, 0]] / np.maximum(w, 1e-9)[:, None]
            quad = lambda A, D, z0, z1: np.stack([np.c_[A, np.full(len(A), z0)], np.c_[D, np.full(len(A), z0)], np.c_[D, np.full(len(A), z1)], np.c_[A, np.full(len(A), z1)]], 1)
            uv = np.stack([np.c_[0 * w, 0 * w], np.c_[w, 0 * w], np.c_[w, 0 * w + zp - zb], np.c_[0 * w, 0 * w + zp - zb]], 1)
            m.quads("barrier", quad(a, b, zb, zp), uv=uv, col=W.PALE, uv2=(zp - zb, 0), c0=(0, -30, 0, 0))
            track = np.array([way.distance(Point(c)) < .3 for c in (a + b) / 2 + n * .1])
            k = track & (w > .5)
            if k.any():                                                    # the warning strip along the train
                x = quad(a[k], b[k], zp + .006, zp + .006)
                x[:, 2:, :2] -= (n[k] * .6)[:, None]
                m.quads("trim", x, col=YELLOW)
            k = ~track & (w > .5)
            if k.any():
                A, D = a[k] - n[k] * .12, b[k] - n[k] * .12
                za = np.full(k.sum(), zp)
                if not lod:
                    self.rail(m, A, D, n[k], za, za, 1.08, w[k], (1.05, .55, .12))
                x = quad(A, D, zp + .12, zp + 1.0)                         # wired glass between the posts, drawn as pale sheet
                y = x[:, ::-1].copy()
                y[..., :2] -= n[k][:, None] * .03
                m.quads("wyn_bits", np.concatenate([x, y]), col=(.36, .40, .41, .28), c0=(0, .2, 0, 0))
            line = p.buffer(-.9, join_style=2)
            for g in polys(line):                                          # posts of the roof
                L = g.exterior.length
                for c in np.linspace(0, L, max(3, int(L / 6.5)), endpoint=False):
                    x = np.array(g.exterior.interpolate(c).coords[0])
                    W.prism(m, "wyn_bits", x, zp, roof - .45, .11, n=8 if not lod else 5, cap=False, col=WHITE)
        for g in polys(plan.buffer(.55, join_style=2)):                    # roof: thin plate, deeper edge
            v, f = ear(g)
            m.add("trim", np.c_[v, np.full(len(v), roof)], f, uv=v, col=(.50, .51, .50, .5))
            m.add("wyn_bits", np.c_[v, np.full(len(v), roof - .30)], f[:, ::-1], uv=v, col=(.60, .60, .57, .6), c0=(1.6, 0, 0, 0))      # lit from the lamps below it at night
            q = np.asarray(g.exterior.coords)[:, :2]
            q = q if g.exterior.is_ccw else q[::-1]
            a, b = q[:-1], q[1:]
            k = np.hypot(*(b - a).T) > .02
            x = np.stack([np.c_[a[k], np.full(k.sum(), roof - .48)], np.c_[b[k], np.full(k.sum(), roof - .48)], np.c_[b[k], np.full(k.sum(), roof + .04)], np.c_[a[k], np.full(k.sum(), roof + .04)]], 1)
            y = x[:, ::-1].copy()
            e = (b - a)[k] / np.hypot(*(b - a)[k].T)[:, None]
            y[..., :2] -= np.c_[e[:, 1], -e[:, 0]][:, None] * .04
            m.quads("wyn_bits", np.concatenate([x, y]), col=(.10, .27, .30, .4), c0=(0, .1, .15, 0))
        for p in polys(plat):                                              # light strips along the platforms
            g = p.buffer(-1.5)
            for h in polys(g if not g.is_empty else p.buffer(-.8)):
                c = np.asarray(h.centroid.coords[0])
                x = np.asarray(h.exterior.coords)[:, :2]
                a, b = ((x - c) @ u).min() + 1, ((x - c) @ u).max() - 1
                if b - a < 4:
                    continue
                fr = W.Frame(c, u)
                for q in np.arange(a, b - 1.4, 3.6):
                    if plan.contains(Point(fr.at(q + .7, 0))):
                        fr.box(m, "wyn_bits", q, q + 1.5, -.09, .09, roof - .40, roof - .33, col=(1.0, .93, .80, .4), under=True)
                        m.parts["wyn_bits"][-1][6][:, 0] = 900.0                 # cd/m2 of a tube lamp's cover
        for f in s.get("feet", []):
            W.prism(m, "barrier", np.array(f[:2]), f[2] - .4, z - .75, .34, n=14 if not lod else 7, cap=False, col=W.PALE, top=z - .75, base=f[2])
        t = s.get("tower")
        if t:                                                              # lift and stairs
            fr = W.Frame(t[:2], u)
            fr.box(m, "barrier", -t[3], t[3], -1.55, 1.55, t[2] - .4, roof + 1.1, col=(.62, .60, .55, .5), base=t[2])
            for sg in (-1, 1):
                fr.box(m, "wyn_bits", -.7, .7, *sorted((sg * 1.50, sg * 1.58)), t[2] + 2.6, roof - .8, col=(.05, .07, .075, .1))
                m.parts["wyn_bits"][-1][6][:, 0] = 14.0
                fr.box(m, "wyn_bits", -.62, .62, *sorted((sg * 1.50, sg * 1.575)), t[2] + .02, t[2] + 2.2, col=(.22, .23, .23, .35))


# ---------------------------------------------------------------- the check
def check(slug, G, K, S=None):
    """Faults of the layout against the prepared city, as lines of text."""
    R = Rail(slug, G)
    if not R.J:
        return []
    S = S or Site(slug, G, K)
    bad = []
    tree = {}
    skip = R.skip
    S.houses = [h for h in S.houses if h.id not in skip]
    S.htree = shapely.STRtree([h.poly for h in S.houses])
    for c in R.J["columns"]:                                               # feet
        r = np.array([c["u"][1], -c["u"][0]])
        p = np.array([np.array(c["at"]) + r * f for f in c["feet"]])
        for q, ok in zip(p, S.free(p, c["r"] - .02)):
            if not ok:
                bad.append("column in a lane, on the drive, in a house or in water at %.0f %.0f" % tuple(q))
    for s in R.J["stations"]:
        for f in s.get("feet", []):
            if not S.free([f[:2]], .32)[0]:
                bad.append("station column in a lane at %.0f %.0f" % tuple(f[:2]))
    f = os.path.join(C.ROOT, "Runtime", "director", "paths", slug + ".rails.json")
    for q in json.load(open(f)).get("masts", []) if os.path.exists(f) else []:
        if not S.free([[q["at"][0], -q["at"][2]]], .28)[0]:
            bad.append("mast of a level crossing in a lane at %.0f %.0f" % (q["at"][0], -q["at"][2]))
    P = {k: np.concatenate([np.array(R.J["lines"][i]["points"])[a:b + 1] for i, a, b in R.J["pieces"] if R.J["lines"][i]["kind"] == k]) for k in KIND}
    for k, p in P.items():                                                 # air over streets and decks
        lo, _ = S.under(p[:, :2], p[:, 2] - KIND[k]["depth"] + .6)
        air = p[:, 2] - KIND[k]["depth"] - lo
        for i in np.nonzero(air < 5.0)[0][::5]:
            bad.append("only %.2f m of air under the %s at %.0f %.0f" % (air[i], k, *p[i, :2]))
        d, i = cKDTree(p[:, :2]).query(S.way[:, :2])
        f = (d < 3) & (p[i, 2] > S.way[:, 2])
        if f.any() and (p[i[f], 2] - KIND[k]["depth"] - S.way[f, 2]).min() < 5.0:
            bad.append("less than 5 m of air over the drive")
        tree[k] = cKDTree(p)
        c = np.array([q["at"] for q in R.J["columns"] if q["kind"] == k])      # spans; a house beside the track carries it
        far = cKDTree(c).query(p[:, :2])[0]
        far[np.unique(S.htree.query(shapely.points(p[:, :2]), predicate="dwithin", distance=4.5)[0])] = 0
        see = np.concatenate([np.array(R.J["lines"][i]["near"])[a:b + 1] for i, a, b in R.J["pieces"] if R.J["lines"][i]["kind"] == k]) > 0
        for i in np.nonzero(see & (far > .5 * KIND[k]["longest"] + 6))[0][::8]:
            bad.append("%s without a column for %.0f m at %.0f %.0f" % (k, 2 * far[i], *p[i, :2]))
    f = os.path.join(C.ROOT, "Runtime", "director", "paths", slug + ".guideway.json")
    for l in json.load(open(f))["lines"] if os.path.exists(f) else []:     # every train has a guideway below it
        k = "mover" if l["kind"] == "metromover" else "metrorail"
        if l.get("ground"):
            continue
        d = tree[k].query(np.array(l["xy"], float))[0]
        if d.max() > 1.0:
            bad.append("trains of %s leave the guideway by %.1f m" % (l["name"], d.max()))
    return bad


if __name__ == "__main__":
    if sys.argv[2] == "off":                                               # no guideways, no coast railway, no trains
        for f_ in (os.path.join(C.HERE, "districts", "rail_%s.json" % sys.argv[1]), *(os.path.join(C.ROOT, "Runtime", "director", "paths", sys.argv[1] + e) for e in (".guideway.json", ".rails.json"))):
            if os.path.exists(f_):
                os.remove(f_)
        sys.exit(0)
    if sys.argv[2] == "layout":
        layout(sys.argv[1])
    import wg_state
    g_, k_ = wg_state.load(sys.argv[1])
    B_ = check(sys.argv[1], g_, k_)
    print("\n".join(B_) or "guideways: every column stands free, every road has its air, every train its guideway")
    sys.exit(1 if B_ else 0)
