"""Step 3: terrain, water edge, road surfaces, kerbs, pavements, markings, bridges, barriers of one tile.

Heights are one triangulated surface (8 m lattice, shared by every class of ground): a polygon cut by the same triangles lies exactly on it, so road, kerb, pavement
and paint can never cross or leave cracks. Frame x east, y north, z up.
"""
import json
import math
import os
import sys

import numpy as np
import shapely
from scipy import ndimage
from shapely.geometry import LineString, MultiPolygon, Point, Polygon, box
from shapely.ops import polygonize, unary_union
from shapely.strtree import STRtree

import wg_common as C
import wg_bridge
import wg_decks
import wg_paint
import wg_net as N

sys.path.append(os.path.join(C.ROOT, "Runtime", "streets"))
import steady                                                              # noqa: E402  rt/streets
import lane_uv                                                             # noqa: E402  rt/streets
import street_paint                                                        # noqa: E402  rt/streets

G = 8.0                                   # lattice, metres; 256 / 8 = 32 cells per tile
KERB = 0.15
MARK = 0.010                              # paint above the asphalt
SLAB = 1.524                              # pavement slabs, five feet; a kerb stone is two of them long, so its joints meet those of the pavement and the gutter
STONES = 64 * SLAB                        # length along the kerb is written modulo this: small numbers for the shader, joints still in step
EMPTY = Polygon()


def polys(g):
    return [p for p in getattr(g, "geoms", [g]) if p.geom_type == "Polygon" and p.area > 1e-4] if not g.is_empty else []


def robust(op, a, b):
    """intersection, difference or union; overlay on a 0.1 mm grid when the exact one fails on nearly touching edges."""
    try:
        return op(a, b)
    except shapely.errors.GEOSException:
        return op(shapely.make_valid(a), shapely.make_valid(b), grid_size=1e-4)


def cut_(g, B, by=6):
    return robust(shapely.intersection, g, B.buffer(by, join_style=2))


def runs(k):
    """First and last index of every run of True."""
    d = np.diff(np.r_[0, np.asarray(k).astype(int), 0])
    return list(zip(np.nonzero(d == 1)[0], np.nonzero(d == -1)[0] - 1))


def ear(p):
    import mapbox_earcut as me
    rings = [np.asarray(p.exterior.coords)[:-1, :2]] + [np.asarray(h.coords)[:-1, :2] for h in p.interiors]
    v = np.concatenate(rings)
    f = me.triangulate_float64(v, np.cumsum([len(r) for r in rings]).astype(np.uint32)).reshape(-1, 3).astype(np.int64)
    a = (v[f[:, 1], 0] - v[f[:, 0], 0]) * (v[f[:, 2], 1] - v[f[:, 0], 1]) - (v[f[:, 2], 0] - v[f[:, 0], 0]) * (v[f[:, 1], 1] - v[f[:, 0], 1])
    f[a < 0] = f[a < 0][:, ::-1]
    return v, f[np.abs(a) > 1e-7]


class Height:
    """Piecewise linear surface on right triangles of size G. Every cell is split from its south-west to its north-east corner."""

    def __init__(self, x0, y0, z):
        self.x0, self.y0, self.z = x0, y0, z

    def __call__(self, xy):
        xy = np.asarray(xy, float)
        c = np.clip((xy[..., 0] - self.x0) / G, 0, self.z.shape[1] - 1.0001)
        r = np.clip((xy[..., 1] - self.y0) / G, 0, self.z.shape[0] - 1.0001)
        i, j = r.astype(int), c.astype(int)
        v, u = r - i, c - j
        z = self.z
        a, b, d, e = z[i, j], z[i, j + 1], z[i + 1, j], z[i + 1, j + 1]
        return np.where(u >= v, a + (b - a) * u + (e - b) * v, a + (d - a) * v + (e - d) * u)


def lattice(b, g=G):
    """The lattice triangles that cover a box."""
    x0, y0, x1, y1 = math.floor(b[0] / g) * g, math.floor(b[1] / g) * g, math.ceil(b[2] / g) * g, math.ceil(b[3] / g) * g
    X, Y = np.meshgrid(np.arange(x0, x1 - .5 * g, g), np.arange(y0, y1 - .5 * g, g))
    X, Y = X.ravel(), Y.ravel()
    t = []
    for q in (((0, 0), (1, 0), (1, 1)), ((0, 0), (1, 1), (0, 1))):
        t.append(np.stack([np.stack([X + a * g, Y + b2 * g], -1) for a, b2 in q + (q[0],)], 1))
    return shapely.polygons(np.concatenate(t))


class Ground:
    def __init__(self, slug):
        self.D, self.P, self.links, self.juncs, self.blds, self.btree = N.build(slug)
        D, P = self.D, self.P
        self.seed = D["seed"]
        self.box = D["detail_box"]
        X = box(*self.box).buffer(300)
        # land: coastline ways cut the area into faces, the terrain decides which side is land
        cl = [LineString(l["xy"]) for l in P.lines if l["tags"].get("natural") == "coastline"]
        t0 = P.terrain[0]
        faces = [f for f in polygonize(unary_union([*[c.intersection(X) for c in cl], X.exterior]))]
        land = []
        for f in faces:
            q = f.buffer(-6)
            q = q if not q.is_empty else f
            b = q.bounds
            g = np.stack(np.meshgrid(np.linspace(b[0], b[2], 60), np.linspace(b[1], b[3], 60)), -1).reshape(-1, 2)
            g = g[shapely.contains_xy(q, g[:, 0], g[:, 1])]
            if len(g) and np.median(P.height(g)) > .3:
                land.append(f)
        beach = unary_union([Polygon(a["rings"][0]).buffer(0) for a in P.areas if a["tags"].get("natural") == "beach"])
        self.beach = beach.buffer(1)
        self.surf = beach.buffer(70).intersection(Polygon(D["ocean_side"])) if "ocean_side" in D else EMPTY       # sand continues under the sea
        self.land = unary_union(land).buffer(0)
        inland = [Polygon(w["rings"][0]).buffer(0) for w in P.water if Polygon(w["rings"][0]).area > 40]
        self.ponds = unary_union(inland) if inland else EMPTY
        self.shore = unary_union([self.land, self.surf]).buffer(0)
        # surfaces
        self.main, car = N.carriageways(self.links, self.juncs, bed=N.bed_of(P, X))
        raw = unary_union([l.poly for l in self.links if not l.bridge and l.kind != "service"] + [j["area"].buffer(-.8) for j in self.juncs] + [l.poly for l in self.links if l.kind == "service"])
        J = unary_union([j["area"].buffer(1.0) for j in self.juncs])
        self.median = unary_union([p for p in (q.buffer(-.45, quad_segs=3).buffer(.45, quad_segs=3) for q in polys(car.difference(raw).difference(J))) for p in polys(p) if p.area > 22 and p.length > 26]).buffer(0)
        self.bridges = [l for l in self.links if l.bridge]
        self.bridge_poly = unary_union([l.poly for l in self.bridges])
        self.car = car.difference(self.median).intersection(self.shore.buffer(1.5)).buffer(0)
        self.median = self.median.intersection(self.shore)
        isl = (getattr(P, "extra", None) or {}).get("islands")
        if isl:                                                  # planted islands of the survey
            self.median = unary_union([self.median, *[Polygon(q[0], [h for h in q[1:] if len(h) > 3]).buffer(-.02) for q in isl]]).buffer(0).difference(self.car).intersection(self.shore)
        self.urban = C.region(D["urban"]) if "urban" in D else X
        if D.get("rural_kinds"):
            self.urban = self.urban.difference(unary_union([l.poly.buffer(D.get("rural_edge", 6.0)) for l in self.links if l.kind in D["rural_kinds"]])).buffer(0)
        self.slab = unary_union([l.poly.buffer(14) for l in self.links if not l.bridge and (l.name in D.get("concrete_streets", []) or (l.kind.endswith("_link") and l.name is None and not l.urban and any(l.poly.distance(o.poly) < 1 for o in self.links if o.name in D.get("concrete_streets", []))))] or [EMPTY]).difference(self.urban)
        self.slab = self.slab.union(unary_union([l.poly for l in self.links if not l.bridge and steady.flag(D["slug"], l, "concrete")] or [EMPTY])).buffer(0)      # rt/streets: concrete streets of the town
        self._heights()
        self._layers()
        M = C.measured(slug)[0]
        self.by_scan = bool(M)                                   # places without a measured file stay as they were
        self.scan = {}                                           # measured decks by map way (Runtime/data/lidar/decks.py)
        for r in M.get("bridges", []):
            if "line" in r:
                for w in r["ways"]:
                    self.scan.setdefault(w, []).append(r)
        self.shoulder = EMPTY                                    # paved strip between the lanes and a barrier whose place and height were measured
        self.wall_top = []
        for w in M.get("walls", []):
            for l in self.links:
                if not l.bridge and l.kind != "service" and set(l.ways) & set(w["ways"]) and l.name == w["name"]:
                    l.wall = np.maximum(w["face"], l.ur + .1)    # follows the turn lanes
                    self.wall_top.append((LineString(l.p).buffer(float(l.wall.max()) + 2), w["top"]))
                    self.shoulder = self.shoulder.union(l.strip(l.ur - .3, l.wall))
        if not self.shoulder.is_empty:
            self.shoulder = self.shoulder.difference(self.median).difference(self.bridge_poly.buffer(.5)).intersection(self.shore).buffer(-.05).buffer(.05)
        shapely.prepare(self.shoulder)
        if self.by_scan:
            self.flare = wg_decks.widen(self.links)
            self.bridge_poly = unary_union([l.poly for l in self.bridges])
        self.joints = self.bridge_joints()
        self.deck_heights()
        self.deck = None
        if self.by_scan:
            self.drive_room()
            self.deck = wg_decks.Decks(self, self.way)

    def drive_room(self):
        """The set path always has a road under it: corners and medians it cuts are taken back, and the road runs on under the ends of the decks, so that no kerb or pavement shows at a joint."""
        f = os.path.join(C.ROOT, "Runtime", "director", "paths", self.D["slug"] + ".json")
        self.way = None
        if os.path.exists(f):
            q = np.array(json.load(open(f))["line"], float)
            self.way = np.c_[q[:, 0], -q[:, 2], q[:, 1]]
        self.car = unary_union([self.car, *[q.intersection(self.shore) for q in self.flare]]).buffer(0)
        self.median = self.median.difference(unary_union(self.flare or [EMPTY]))
        self.car0 = self.car
        self.low_wide = self.low.buffer(.3)
        shapely.prepare(self.low_wide)
        shapely.prepare(self.car0)
        under = unary_union([l.poly.intersection(self.low).buffer(.02) for l in self.bridges if l.poly.intersects(self.low)] or [EMPTY]).intersection(self.shore)
        more = []
        if self.way is not None:
            on = np.abs(self.way[:, 2] - self.H(self.way[:, :2])) < .5
            line = [LineString(self.way[k:k + 2, :2]) for k in np.nonzero(on[:-1] & on[1:])[0]]
            room = unary_union(line).buffer(1.6, quad_segs=6).intersection(self.shore)
            for p in polys(room.difference(self.car).difference(self.low)):
                if p.area > .05:                                 # a cut corner gets a curve of its own, not a notch
                    b = p.buffer(14).bounds
                    c = shapely.clip_by_rect(self.car, *b).buffer(0).union(shapely.clip_by_rect(room, *b).buffer(0))
                    more.append(c.buffer(4, quad_segs=6).buffer(-4, quad_segs=6).intersection(p.buffer(7)))
        new = unary_union([under, *more])
        self.car = unary_union([self.car, new.buffer(.03)]).intersection(self.shore.buffer(1.5)).buffer(0)
        old = {id(q): q for q in polys(self.median)}
        cut = {k: q for k, q in old.items() if q.intersects(new)}
        m = unary_union(list(cut.values()) or [EMPTY]).difference(self.car)
        keep = unary_union([p for p in polys(m.buffer(-.35, quad_segs=3).buffer(.35, quad_segs=3)) if p.area > 6] or [EMPTY]).difference(self.car).buffer(0)
        rest = m.difference(keep)                                # what is left of an island is road
        self.median = unary_union([q for k, q in old.items() if k not in cut] + [keep]).buffer(0)
        self.car = unary_union([self.car, *[q.buffer(.01) for q in polys(rest)]]).difference(keep).buffer(0)

    # ------------------------------------------------------------ heights
    def _heights(self):
        P, D = self.P, self.D
        x0, y0, x1, y1 = [math.floor(v / 256) * 256 - 256 if i < 2 else math.ceil(v / 256) * 256 + 256 for i, v in enumerate(self.box)]
        st = 2.0
        X, Y = np.meshgrid(np.arange(x0, x1 + st, st), np.arange(y0, y1 + st, st))
        z = P.height(np.stack([X, Y], -1))
        from rasterio.features import rasterize
        from rasterio.transform import from_origin
        tr = from_origin(x0 - st / 2, y1 + st + st / 2 - st / 2, st, st)
        ras = lambda g: np.zeros(X.shape, np.uint8) if g.is_empty else rasterize([(g, 1)], X.shape, transform=from_origin(x0 - st / 2, Y[-1, 0] + st / 2, st, st), fill=0)[::-1]
        land = ras(self.land).astype(bool)
        ok = land & (z > .25)
        def norm(s):
            w = ndimage.gaussian_filter(ok.astype(float), s)
            return ndimage.gaussian_filter(np.where(ok, z, 0), s) / np.maximum(w, 1e-6), w
        a, wa = norm(2.5)
        b, wb = norm(6.0)
        far, _ = norm(25)
        a = np.where(wa > .02, a, np.where(wb > .02, b, far))
        b = np.where(wb > .02, b, far)
        road = ndimage.gaussian_filter(ras(self.car.buffer(3)).astype(float), 2.0)
        h = a * (1 - road) + b * road
        bay = land & ~ras(self.beach.buffer(4)).astype(bool)
        h = np.where(bay, np.maximum(h, D.get("min_land", .9)), h)
        # outside: hold the shore height for the wall (bay) or slope into the sea (beach)
        d, ix = ndimage.distance_transform_edt(~land, sampling=st, return_indices=True)
        edge = h[ix[0], ix[1]]
        sea = ras(self.surf.buffer(20)).astype(bool)
        h = np.where(land, h, np.where(sea, np.minimum(edge, .35) - .045 * d, edge))
        k = int(G / st)
        self.H = Height(x0, y0, ndimage.gaussian_filter(h, .8)[::k, ::k].astype(np.float64))
        if C.measured(D["slug"])[0]:
            self.level()

    def level(self):
        """Fast roads outside the town are level across: the ground of an embankment beside them must not tilt the lanes. Along the road nothing changes."""
        H = self.H
        ls = [l for l in self.links if not l.bridge and not l.urban and l.kind.replace("_link", "") in ("trunk", "motorway")]
        if not ls:
            return
        want = [ndimage.gaussian_filter1d(H(l.p), 1.5, mode="nearest") for l in ls]
        near = []
        for l in ls:
            b = l.poly.bounds
            j0, j1, i0, i1 = int((b[0] - H.x0) / G) - 2, int((b[2] - H.x0) / G) + 3, int((b[1] - H.y0) / G) - 2, int((b[3] - H.y0) / G) + 3
            j0, i0, j1, i1 = max(j0, 0), max(i0, 0), min(j1, H.z.shape[1] - 1), min(i1, H.z.shape[0] - 1)
            X, Y = np.meshgrid(H.x0 + G * np.arange(j0, j1 + 1), H.y0 + G * np.arange(i0, i1 + 1))
            pt = shapely.points(X, Y)
            d = shapely.distance(l.poly, pt)
            near.append((np.s_[i0:i1 + 1, j0:j1 + 1], np.clip(1.6 - d / G, 0, 1) / (1 + d) ** 3, shapely.line_locate_point(LineString(l.p), pt)))
        base = H.z.copy()
        for turn in range(5):                                    # first level, then the rest that a road's middle is still off
            w, t = np.zeros(H.z.shape), np.zeros(H.z.shape)
            for l, z, (at, a, s) in zip(ls, want, near):
                w[at] += a
                t[at] += a * np.interp(s, l.s, z - H(l.p) if turn else z)
            k = np.minimum(w * 60, 1)                            # fades out over the last metres
            t = t / np.maximum(w, 1e-9)
            H.z = np.where(w > 0, H.z + t * k if turn else base * (1 - k) + t * k, H.z)

    def bridge_joints(self):
        """Heights where bridge pieces meet each other in the air: an even slope between the points where the bridge touches the ground."""
        key = lambda p: (round(float(p[0]), 1), round(float(p[1]), 1))
        ground = {key(l.p[i]) for l in self.links if not l.bridge and l.kind != "service" for i in (0, -1)}
        near, use = {}, {}
        for l in self.bridges:
            a, b = key(l.p[0]), key(l.p[-1])
            near.setdefault(a, []).append((b, l.length))
            near.setdefault(b, []).append((a, l.length))
            use[a], use[b] = l.p[0], l.p[-1]
        z = {k: float(self.H(p)) for k, p in use.items()}
        air = [k for k in near if k not in ground and len(near[k]) > 1]
        for _ in range(400):
            for k in air:
                w = [1 / max(d, 1.0) for _, d in near[k]]
                z[k] = sum(z[o] * v for (o, _), v in zip(near[k], w)) / sum(w)
        return z

    def link_z(self, l):
        """Height along a link: terrain, or for a bridge the measured deck, else the district's profile, else a guess between its ends."""
        z = self.H(l.p)
        if not l.bridge:
            return z
        q = self.scanned(l)
        l.scanned = q is not None
        if l.scanned:
            return q
        for f in self.D.get("bridges", []):
            if set(f["ways"]) & set(l.ways):
                if "axis" in f:                                  # hump along a line; both carriageways share it
                    a, b = np.array(f["axis"][0], float), np.array(f["axis"][1], float)
                    t = np.clip((l.p - a) @ (b - a) / ((b - a) @ (b - a)), 0, 1)
                    base = f["ends"][0] * (1 - t) + f["ends"][1] * t
                    return base + f["rise"] * np.sin(np.pi * t) ** 2
                t = l.s / l.length
                k, v = np.array(f["profile"], float).T
                e = t if k[-1] <= 1 else l.s
                q = np.interp(e, k, v)
                w = 7
                return np.convolve(np.pad(q, w, mode="edge"), np.ones(2 * w + 1) / (2 * w + 1), "valid") if len(q) > 20 else q
        t = l.s / l.length
        a, b = (self.joints.get((round(float(p[0]), 1), round(float(p[1]), 1)), h) for p, h in ((l.p[0], z[0]), (l.p[-1], z[-1])))
        return a * (1 - t) + b * t + min(3.2, l.length * .018) * np.sin(np.pi * t) ** 2

    def scanned(self, l):
        """Measured heights at the points of a link, or None; also its measured railings and pier spacing."""
        R = {id(r): r for w in l.ways for r in self.scan.get(w, [])}.values()
        z, best = np.full(len(l.p), np.nan), np.full(len(l.p), 6.0)
        l.rail = [None, None]
        l.pier = None
        l.guess = any("note" in r for r in R)                   # partly or wholly estimated
        for r in R:
            q = np.array(r["line"], float)
            s = np.r_[0, np.cumsum(np.hypot(*np.diff(q[:, :2], axis=0).T))]
            ln = LineString(q[:, :2])
            pt = shapely.points(l.p)
            d = shapely.distance(ln, pt)
            k = d < best
            z[k], best[k] = np.interp(shapely.line_locate_point(ln, pt[k]), s, q[:, 2]), d[k]
            if k.sum() > .5 * len(z):
                l.rail, l.pier = r.get("rail") or l.rail, r.get("pier")
                l.pier0 = float(LineString(l.p).project(Point(r["pier_at"]))) if l.pier else None
        ok = np.isfinite(z)
        return np.interp(l.s, l.s[ok], z[ok]) if ok.mean() > .6 else None

    CLEAR = 5.05                                                 # metres kept free under a deck over a road
    THIN = .55                                                   # least depth of a deck over a road

    def deck_heights(self):
        """Heights of all links. Deck ends meet the ground or each other without a step; decks over roads keep their clearance."""
        key = lambda p: (round(float(p[0]), 1), round(float(p[1]), 1))
        ground = {key(l.p[i]) for l in self.links if not l.bridge and l.kind != "service" for i in (0, -1)}
        at = {}
        for l in self.links:
            l.z = np.asarray(self.link_z(l), float)
            if l.bridge:
                for i in (0, -1):
                    at.setdefault(key(l.p[i]), []).append((l, i))
        self.low, self.end_gap, self.node_z, self.near_car = EMPTY, [], {}, EMPTY      # end_gap: what had to be bent: (link, end, metres)
        self.crossings()
        if not self.by_scan:
            for l in self.bridges:
                l.depth = np.full(len(l.s), min(1.5, max(.7, l.length / 180)))
            return
        for k, a in at.items():
            m = [float(l.z[i]) for l, i in a if l.scanned]
            self.node_z[k] = float(self.H(a[0][0].p[a[0][1]])) if k in ground or len(a) == 1 and not m else float(np.mean(m)) if m else float(np.mean([l.z[i] for l, i in a]))
        for l in self.bridges:
            z0 = l.z.copy()
            for i in (0, -1):
                d = self.node_z[key(l.p[i])] - float(z0[i])
                if abs(d) > .3:
                    self.end_gap.append((l.id, i, round(d, 2)))
                x = l.s if i == 0 else l.length - l.s
                w = min(max(12.0, 63 * abs(d)), l.length)        # at most 2.5 % added to the slope
                l.z = l.z + d * (.5 + .5 * np.cos(np.pi * np.clip(x / w, 0, 1)))
        for _ in range(6):
            if not self.lift(key, ground, at):
                break
        for l in self.bridges:
            self.depth(l)
        low = []
        for l in self.bridges:                                   # where a deck lies on the ground, the ground must not show through it
            g = l.z - self.H(l.p) < .6
            for a, b in runs(g):
                low.append(l.strip(l.ul - .45, l.ur + .45, l.s[max(a - 1, 0)], l.s[min(b + 1, len(l.s) - 1)]))
        self.low = unary_union(low).buffer(0) if low else EMPTY
        shapely.prepare(self.low)
        self.near_car = unary_union([l.poly.buffer(.5) for l in {id(o): o for l in self.bridges for _, o, _, _ in l.over}.values() if not l.bridge and l.kind != "service"] or [EMPTY])

    def crossings(self):
        """Places where the centre line of a road or of another deck passes under a deck: l.over = [(s along the deck, other link, s along it)]."""
        ln = [LineString(l.p) for l in self.links]
        tree = STRtree(ln)
        key = lambda p: (round(float(p[0]), 1), round(float(p[1]), 1))
        for l in self.bridges:
            l.over = []
            q = l.poly.buffer(.3)
            ends = {key(l.p[0]), key(l.p[-1])}
            for i in tree.query(q, predicate="intersects"):
                o = self.links[i]
                if o is l or ends & {key(o.p[0]), key(o.p[-1])}:
                    continue
                for g in getattr(ln[i].intersection(q), "geoms", [ln[i].intersection(q)]):
                    if g.geom_type != "LineString" or g.length < 2:
                        continue
                    a, b = np.array(g.coords[0]), np.array(g.coords[-1])
                    t = l.heading(LineString(l.p).project(g.interpolate(.5, normalized=True)))
                    if g.length > 40 and abs((b - a) @ t) > .94 * np.hypot(*(b - a)):      # runs beside or right under it, does not cross
                        beside = True
                    else:
                        beside = False
                    for f in np.linspace(0, 1, max(3, int(g.length / 4))):
                        p = g.interpolate(f, normalized=True)
                        l.over.append((float(LineString(l.p).project(p)), o, float(ln[i].project(p)), beside))

    def lift(self, key, ground, at):
        """Raises decks that come too low over a road, spread so far along the bridge that no slope grows by more than 3 %. True when something moved."""
        moved = False
        if not hasattr(self, "to_ground"):                       # metres along the decks from every joint to where they reach the ground
            D = {k: 0.0 if k in ground else 1e9 for k in at}
            for _ in range(len(self.bridges)):
                old = dict(D)
                for l in self.bridges:
                    a, b = key(l.p[0]), key(l.p[-1])
                    D[a], D[b] = min(D[a], D[b] + l.length), min(D[b], D[a] + l.length)
                if D == old:
                    break
            self.to_ground = D
        for l in self.bridges:
            need = [(s, float(np.interp(q, o.s, o.z)) + self.CLEAR + self.THIN - float(np.interp(s, l.s, l.z))) for s, o, q, beside in l.over if o.kind != "service" and not (beside and np.interp(s, l.s, l.z) - np.interp(q, o.s, o.z) < 2.5)]
            need = [(s, d) for s, d in need if .01 < d < 3.6]    # more than that: the other deck lies above this one, or this one is on the ground
            if not need:
                continue
            up = max(d for _, d in need)
            l.wanted = getattr(l, "wanted", None) or up
            l.lifted = getattr(l, "lifted", 0.0)
            if l.lifted > 1.3 * l.wanted + .05:                  # held down by its end on the ground: more lift elsewhere does not help
                continue
            moved = True
            l.lifted += up
            c = float(np.mean([s for s, _ in need]))
            flat = max(abs(s - c) for s, _ in need) + 4
            reach = flat + max(20.0, 52 * up)
            todo, seen = [(l, c, 0.0)], {}
            while todo:                                          # along the bridge and on into the decks that join it
                m, s, far = todo.pop(0)
                x = np.abs(m.s - s) + far
                g = np.where(x < flat, 1.0, .5 + .5 * np.cos(np.pi * np.clip((x - flat) / (reach - flat), 0, 1)))
                seen[id(m)] = (m, np.maximum(seen[id(m)][1], g) if id(m) in seen else g)
                for i in (0, -1):
                    k, e = key(m.p[i]), float(x[i])
                    if e < reach and k not in ground:
                        todo += [(n, float(n.s[j]), e) for n, j in at[k] if id(n) not in seen]
            for m, g in seen.values():                           # towards the ground the lift has to end
                x = np.minimum(m.s + self.to_ground[key(m.p[0])], m.length - m.s + self.to_ground[key(m.p[-1])])
                w = np.minimum(g * up, np.interp(x, [0, 6, 6 + max(20.0, 30 * up)], [0, .02, up]))
                m.z = m.z + w
        return moved

    def depth(self, l):
        """Depth of the deck: by length, thinner over roads so that they keep their clearance."""
        T = np.full(len(l.s), min(1.5, max(.7, l.length / 180)))
        for s, o, q, beside in l.over:
            d = float(np.interp(s, l.s, l.z)) - float(np.interp(q, o.s, o.z))
            if d > 1.5:
                k = np.abs(l.s - s) < 13
                T[k] = np.minimum(T[k], max(.5, d - self.CLEAR))
        l.depth = T

    # ------------------------------------------------------------ land use
    def _layers(self):
        P = self.P
        tag = lambda *kv: [Polygon(a["rings"][0], [h for h in a["rings"][1:] if len(h) > 3]).buffer(0) for a in P.areas if len(a["rings"][0]) > 3 and any(a["tags"].get(k) == v for k, v in kv)]
        U = lambda l: unary_union(l) if l else EMPTY
        self.lay = {"pool": U([p for p in tag(("leisure", "swimming_pool")) if p.area < 3000]), "sand": U([self.beach, self.surf, *tag(("natural", "sand"), ("golf", "bunker"))]),
                    "dune": U(tag(("natural", "heath"), ("natural", "dune"), ("landuse", "dune"))), "pitch": U(tag(("leisure", "pitch"))), "playground": U(tag(("leisure", "playground"))),
                    "parking": U(tag(("amenity", "parking"))), "grass": U(tag(("landuse", "grass"), ("leisure", "park"), ("leisure", "garden"), ("natural", "scrub"), ("natural", "wood"), ("leisure", "golf_course"), ("landuse", "recreation_ground"))),
                    "plaza": U(tag(("highway", "pedestrian"), ("place", "square"))), "ballast": U(tag(("landuse", "railway")))}
        self.paths = [(LineString(r["xy"]), r["width"] or (2.4 if r["kind"] in ("cycleway", "pedestrian") else 1.9)) for r in P.roads if r["kind"] in ("footway", "cycleway", "pedestrian", "path") and not r["tunnel"] and not r["bridge"] and len(r["xy"]) > 1]
        self.ptree = STRtree([p[0] for p in self.paths])
        self.paved = U([Polygon(q) for q in self.D.get("paved_zones", [])])
        shop = [LineString(l.p).buffer(34) for l in self.links if l.kind != "service" and l.name in self.D.get("commercial_streets", [])]
        self.commercial = U(shop)
        self.mtree = STRtree([LineString(l.p) for l in self.links])
        # kerb ramps: where a crossing meets the kerb
        self.ramps = []
        self.cross = []
        for j in self.juncs:
            for a in j["arms"]:
                if a["crossing"]:
                    l = self.link(a["link"])
                    cl = self.D.get("marks", {}).get("cross_len", 3.0)
                    s = a["s_edge"] + (-1.1 - cl / 2 if a["end"] else 1.1 + cl / 2)
                    if 0 < s < l.length:
                        self.cross.append((l, s, self.D.get("marks", {}).get("cross_len", 3.0)))
        zeb = [q["xy"] for q in P.points if q["tags"].get("highway") == "crossing" and q["tags"].get("crossing") not in ("unmarked", "no") and q["tags"].get("crossing:markings") != "no"]
        for q in zeb:
            i = int(self.mtree.nearest(Point(q)))
            l = self.links[i]
            ln = LineString(l.p)
            if l.kind != "service" and ln.distance(Point(q)) < 2 and l.urban:
                s = ln.project(Point(q))
                if all(l2 is not l or abs(s2 - s) > 12 for l2, s2, _ in self.cross) and all(j["area"].distance(Point(q)) > 9 for j in self.juncs):
                    self.cross.append((l, s, self.D.get("marks", {}).get("cross_len", 3.0)))
        for l, s, w in self.cross:
            for u in (float(np.interp(s, l.s, l.ul)), float(np.interp(s, l.s, l.ur))):
                self.ramps.append(l.at(s, u))
        self.ramps = np.array(self.ramps).reshape(-1, 2)
        self.rdisc = unary_union([Point(p).buffer(r, quad_segs=3) for p in self.ramps for r in (1.3,)]) if len(self.ramps) else EMPTY

    def link(self, i):
        if not hasattr(self, "_by"):
            self._by = {l.id: l for l in self.links}
        return self._by[i]

    def kerb_h(self, xy):
        """Height of a kerb top above the road: 15 cm, 2 cm at the ramps, none outside the town."""
        xy = np.asarray(xy, float)
        h = np.full(xy.shape[:-1], KERB)
        if len(self.ramps):
            if not hasattr(self, "_rk"):
                from scipy.spatial import cKDTree
                self._rk = cKDTree(self.ramps)
            d, _ = self._rk.query(xy)
            h = .02 + (KERB - .02) * np.clip((d - 1.25) / 1.1, 0, 1)
        out = ~shapely.contains_xy(self.kerbed(), xy[..., 0], xy[..., 1])
        return np.where(out, .0, h)

    def kerbed(self):
        if not hasattr(self, "_kz"):
            z = [self.urban, *[Polygon(q) for q in self.D.get("kerb_zones", [])]]
            self._kz = unary_union(z)
            shapely.prepare(self._kz)
        return self._kz

    def standing(self, M):
        """Footprints of the houses that are really built (after trimming at roads and neighbours), as soon as they are known."""
        if getattr(self, "houses", None):
            if getattr(self, "fronts", None) is None:                # a hand-finished front is a rectangle, seldom the whole outline: the ground goes on under it, or a trench shows beside it
                f = os.path.join(C.HERE, "..", "facades", "replace_%s.json" % self.D["slug"])
                self.fronts = set(json.load(open(f))["skip"]) if os.path.exists(f) else set()
            h = [self.houses.houses[i] for i in self.houses.tree.query(M)]
            return [q.poly for q in h if not (q.z_min or q.style == "canopy" or q.id in self.fronts)]
        return [self.blds[i] for i in self.btree.query(M)]

    # ------------------------------------------------------------ one tile
    def classes(self, B, pad=20):
        """Ground classes inside box B: disjoint polygons that together cover the land."""
        M = B.buffer(pad, join_style=2)
        cut = lambda g: robust(shapely.intersection, g, M)
        shore, car, med = cut(self.shore), cut(self.car), cut(self.median)
        out = {}
        rest = shore.difference(car)
        take = lambda g: (robust(shapely.intersection, rest, g), robust(shapely.difference, rest, g))
        out["median"], rest = take(med)
        if not self.shoulder.is_empty:
            out["shoulder"], rest = take(cut(self.shoulder))
        near = self.standing(M)
        bl = unary_union(near) if near else EMPTY
        main = cut(self.main)
        if self.by_scan:                                         # no pavement along motorway ramps
            main = main.difference(unary_union([l.poly.buffer(.5) for l in self.links if l.kind.startswith("motorway") and l.poly.intersects(M)] or [EMPTY])).buffer(-.3).buffer(.3)
        ring = main.buffer(self.D.get("pavement", 4.3), join_style=1, quad_segs=4).intersection(self.urban) if not main.is_empty else EMPTY
        com = cut(self.commercial)
        # shops pave the ground in front of their doors, not all of the 34 m beside a shopping street: where no house stands near, the leftover land was one pale slab without verge, walk or anything on it (Alton Road at 2nd Street).
        # It is what the district names as "rest" now (Miami: grass), so a mapped walk lies between a verge and a lawn as it does there. Strips under 2 m stay paved
        front = unary_union([p.buffer(4.5, join_style=2) for p in near] + [p.buffer(12, join_style=2).intersection(self.urban) for p in near]) if near else EMPTY
        com = com.difference(robust(shapely.difference, com, front).difference(out["median"]).buffer(-1.0).buffer(1.0, join_style=2))
        beach_side = cut(unary_union([self.lay["grass"], self.lay["sand"], self.lay["dune"]]))
        strip = ring.difference(beach_side.buffer(-1.2))
        foot = [self.paths[i][0].intersection(M).buffer(self.paths[i][1] / 2, cap_style=2) for i in self.ptree.query(M)]
        foot = unary_union(foot) if foot else EMPTY
        pool = cut(self.lay["pool"]).difference(bl)
        out["pool"], rest = take(pool)
        inner = rest.difference(bl.buffer(-.25))
        rest = inner
        out["pave"], rest = take(unary_union([strip, foot]))
        gap = out["pave"].buffer(1.0, join_style=2).buffer(-1.0, join_style=2).difference(out["pave"])     # close slots between pavement and house
        g2, rest = take(gap)
        out["pave"] = unary_union([out["pave"], g2])
        out["pooldeck"], rest = take(pool.buffer(2.6, join_style=2))
        out["parking"], rest = take(cut(self.lay["parking"]))
        out["pitch"], rest = take(cut(self.lay["pitch"]))
        out["dune"], rest = take(cut(self.lay["dune"]))
        out["pond"], rest = take(cut(self.ponds))
        out["sand"], rest = take(cut(self.lay["sand"]))
        out["grass"], rest = take(cut(self.lay["grass"]))
        out["plaza"], rest = take(unary_union([cut(self.lay["plaza"]), com, bl.buffer(1.4, join_style=2).intersection(self.urban)]))
        out["concrete"], rest = take(cut(self.paved))
        if self.D.get("ballast"):                                # railway land
            out["ballast"], rest = take(cut(self.lay["ballast"]))
        k = self.D.get("rest", "lawn")                            # what covers the ground where the map says nothing: gardens, or paving in a dense city
        out[k] = unary_union([out[k], rest]) if k in out else rest
        out["road"] = car
        lost = shore.difference(bl.buffer(-.25)).difference(unary_union([q.buffer(1e-4) for g in out.values() for q in polys(g)]))      # slivers that fell between two classes
        out["plaza"] = unary_union([out["plaza"], *[q for q in polys(lost) if q.area > .02]])
        r = {}
        for k, g in out.items():
            g = shapely.set_precision(g, 1e-4) if not g.is_empty else g
            g = robust(shapely.intersection, g, B)
            if not g.is_empty:
                r[k] = g
        return r

    def drape(self, g, tri=None):
        """Triangles of a polygon on the lattice: (xy, faces)."""
        V, F, n = [], [], 0
        for p in polys(g):
            t = lattice(p.bounds)
            shapely.prepare(p)
            t = t[shapely.intersects(p, t)]
            inside = shapely.contains_properly(p, t)
            for c in t[inside]:
                V.append(np.asarray(c.exterior.coords)[:3])
                F.append(np.array([[n, n + 1, n + 2]]))
                n += 3
            for q in shapely.intersection(p, t[~inside]):
                for w in polys(q):
                    v, f = ear(w)
                    if len(f):
                        V.append(v)
                        F.append(f + n)
                        n += len(v)
        if not n:
            return np.zeros((0, 2)), np.zeros((0, 3), int)
        return np.concatenate(V), np.concatenate(F)

    MAT = {"shoulder": "road_concrete", "ballast": "ballast", "slab": "road_concrete", "road": "asphalt", "median": "grass", "pave": "pavement", "pooldeck": "plaza", "parking": "asphalt_lot", "pitch": "pitch", "sand": "sand", "dune": "dune", "grass": "grass", "plaza": "plaza", "concrete": "concrete_lot", "lawn": "grass", "pond": "pool", "pool": "pool"}
    RAISED = ("median", "pave", "pooldeck", "grass", "plaza", "lawn", "pitch", "dune", "sand")

    def offset(self, k, xy):
        if k in ("road", "slab", "parking", "concrete", "shoulder"):
            return np.zeros(len(xy))
        if k in ("pool", "pond"):
            return np.full(len(xy), .02)
        if k in ("sand", "dune"):
            return np.zeros(len(xy))
        return self.kerb_h(xy)

    def tile_mesh(self, i, j, T=256.0, lod=0):
        """Ground of tile (i, j) in Godot tile numbers: x from i*T, z = -north from j*T."""
        B = box(i * T, -(j + 1) * T, (i + 1) * T, -j * T)
        m = C.Mesh()
        cl = self.classes(B)
        if lod:
            cl = {k: g.simplify(.25) if k != "road" else g for k, g in cl.items()}
        parts2 = dict(cl)
        if "road" in cl and self.slab.intersects(B):              # the pale concrete of the causeway
            c = robust(shapely.intersection, cl["road"], self.slab)
            parts2["road"], parts2["slab"] = robust(shapely.difference, cl["road"], self.slab), c
        if not lod and "road" in cl:                             # what lies behind a kerb begins under the stone: up to the road's edge it stuck out of the rounded nose as a thin line
            nose = robust(shapely.intersection, robust(shapely.intersection, cut_(self.car, B), cut_(self.kerbed(), B)), cut_(self.shore, B))
            nose = (robust(shapely.difference, nose, cut_(self.low_wide, B)) if self.deck else nose).buffer(.10, quad_segs=2)
            parts2 = {k: robust(shapely.difference, g, nose) if k in self.RAISED and k not in ("sand", "dune") else g for k, g in parts2.items()}
        for k, g in [(k, q) for k, g in parts2.items() for q in (self.banded(g, B) if k == "pave" and not lod else [g])]:
            if k in self.RAISED and k not in ("sand", "dune") and not lod and not self.rdisc.is_empty:
                parts = [g.difference(self.rdisc), g.intersection(self.rdisc)]
            else:
                parts = [g]
            if self.low.intersects(B):
                parts = [(w, 0.0) for q in parts for w in [robust(shapely.difference, q, self.low)]] + [(w, -.35) for q in parts for w in [robust(shapely.intersection, q, self.low)]]
            else:
                parts = [(q, 0.0) for q in parts]
            for q, dip in parts:
                if q.is_empty:
                    continue
                xy, f = self.drape(q)
                if not len(f):
                    continue
                z = self.H(xy) + self.offset(k, xy) + dip
                if dip and self.deck:                            # 35 cm are not enough where the ground rises beside the road: the deck wins
                    z = np.minimum(z, self.deck.lowest(xy) - .2)
                if k == "pave" and not lod:
                    self.paving(m, xy, f, z)
                    continue
                a = self.grain(xy)
                uv = np.stack([xy[:, 0] * np.cos(a) + xy[:, 1] * np.sin(a), -xy[:, 0] * np.sin(a) + xy[:, 1] * np.cos(a)], 1)
                if k in ("road", "slab", "shoulder"):            # soup: every triangle keeps its own lane direction
                    xy, z, n = xy[f].reshape(-1, 2), z[f].ravel(), self.normal(xy)[f].reshape(-1, 3)
                    uv, uv2 = lane_uv.ground(self, xy)
                    m.add(self.MAT[k], np.c_[xy, z], np.arange(len(xy)).reshape(-1, 3), n=n, uv=uv, uv2=uv2)
                    continue
                m.add(self.MAT[k], np.c_[xy, z], f, n=self.normal(xy), uv=uv)
        if "road" in cl:
            self.kerbs(m, cl, B, lod)
        self.steps(m, cl, B)
        self.verge_mesh = C.Mesh()
        if not lod:
            self.verges(self.verge_mesh, cl, B)
            self.tactile(m, cl, B)
        if "road" in cl or self.bridge_poly.intersects(B):       # decks over open water have lines too
            self.markings(m, B, lod)
        self.water_edge(m, B, lod)
        self.bridge_mesh = C.Mesh()
        self.decks(self.bridge_mesh, B, lod)
        if "road" in cl:
            self.barriers(m, cl, B, lod)
        if not lod:
            self.pool_walls(m, cl, B)
        self.cl = cl
        return m

    def lane_dir(self, xy):
        """Direction of the lane at every corner of a triangle soup, as a unit vector in engine axes (x, z). An axis without a sense: the three corners of a triangle agree in sign, so it can be interpolated."""
        if not hasattr(self, "_dirs"):
            l = [l for l in self.links if not l.bridge]
            self._dirs = [q for q in l if q.kind != "service"], [q for q in l if q.kind == "service"]
            self._dirs = [(q, STRtree([LineString(o.p) for o in q])) for q in self._dirs]
        d, best = np.tile([1.0, 0.0], (len(xy), 1)), np.full(len(xy), 1e9)
        pt = shapely.points(xy)
        for ls, tree in self._dirs:                              # streets first; a driveway only where no street is near
            if not ls:
                continue
            (a, b), r = tree.query_nearest(pt, return_distance=True, all_matches=False)
            half = np.array([max(float(np.max(np.abs(ls[i].ul))), float(np.max(np.abs(ls[i].ur)))) for i in b])
            use = (best[a] > 0) & (r - half < best[a] - 1)
            for i in np.unique(b[use]):
                k = a[use & (b == i)]
                t = np.gradient(ls[i].p, axis=0)
                t /= np.maximum(np.hypot(*t.T), 1e-9)[:, None]
                s = shapely.line_locate_point(LineString(ls[i].p), pt[k])
                d[k] = np.stack([np.interp(s, ls[i].s, t[:, 0]), -np.interp(s, ls[i].s, t[:, 1])], 1)
                best[k] = np.maximum(r[np.isin(a, k)] - half[np.isin(a, k)], 0)
        t = d.reshape(-1, 3, 2)
        t = t * np.where((t * t[:, :1]).sum(-1, keepdims=True) < 0, -1, 1)
        t = t.reshape(-1, 2)
        return t / np.maximum(np.hypot(*t.T), 1e-6)[:, None]

    def grain(self, xy):
        """Direction of the paving pattern: that of the street grid of the town, so slabs line up with the kerbs."""
        return np.full(len(xy), math.radians(self.D.get("street_angle", 0.0)))

    def normal(self, xy):
        e = 4.0
        gx = (self.H(xy + [e, 0]) - self.H(xy - [e, 0])) / (2 * e)
        gy = (self.H(xy + [0, e]) - self.H(xy - [0, e])) / (2 * e)
        n = np.stack([-gx, -gy, np.ones(len(xy))], 1)
        return n / np.linalg.norm(n, axis=1, keepdims=True)

    def edges(self, g, B, step=8.0):
        """Boundary pieces of polygon g strictly inside box B, cut at the lattice, with the outside on the right: (a, b) arrays."""
        A, Z = [], []
        x0, y0, x1, y1 = B.bounds
        for p in polys(shapely.geometry.polygon.orient(p) for p in polys(g)) if False else [shapely.geometry.polygon.orient(p) for p in polys(g)]:
            for r in (p.exterior, *p.interiors):
                q = np.asarray(r.coords)[:, :2]
                a, b = q[:-1], q[1:]
                on = lambda c, v: (np.abs(a[:, c] - v) < 2e-3) & (np.abs(b[:, c] - v) < 2e-3)
                keep = ~(on(0, x0) | on(0, x1) | on(1, y0) | on(1, y1)) & (np.hypot(*(b - a).T) > 1e-3)
                for u, v in zip(a[keep], b[keep]):
                    t = [0.0, 1.0]
                    for c in (u / G, v / G), :
                        pass
                    for fu, fv in ((u[0] / G, v[0] / G), (u[1] / G, v[1] / G), ((u[0] - u[1]) / G, (v[0] - v[1]) / G)):
                        if abs(fv - fu) > 1e-9:
                            lo, hi = sorted((fu, fv))
                            for n in range(math.ceil(lo), math.floor(hi) + 1):
                                t.append((n - fu) / (fv - fu))
                    t = np.unique(np.clip(np.round(t, 9), 0, 1))
                    w = u + (v - u) * t[:, None]
                    A.append(w[:-1])
                    Z.append(w[1:])
        return (np.concatenate(A), np.concatenate(Z)) if A else (np.zeros((0, 2)), np.zeros((0, 2)))

    def along(self, xy):
        """Nearest point on the kerb line of the whole town: length along its ring, distance, ring, direction (road on the left). The same in every tile, so joints run on across tile borders."""
        if not hasattr(self, "_kr"):
            A, Z, S, R, W = [], [], [], [], []
            for p in polys(self.car):
                p = shapely.geometry.polygon.orient(p)
                for r in (p.exterior, *p.interiors):
                    q = np.asarray(r.coords)[:, :2]
                    q = q[np.r_[True, np.hypot(*np.diff(q, axis=0).T) > 1e-6]]
                    s = np.r_[0, np.cumsum(np.hypot(*np.diff(q, axis=0).T))]
                    A.append(q[:-1]), Z.append(q[1:]), S.append(s[:-1]), R.append(np.full(len(q) - 1, len(W))), W.append(s[-1])
            A, Z = np.concatenate(A), np.concatenate(Z)
            self._kr = A, Z, np.concatenate(S), np.concatenate(R), np.array(W), STRtree(shapely.linestrings(np.stack([A, Z], 1)))
        A, Z, S, R, W, tree = self._kr
        i = tree.query_nearest(shapely.points(xy), all_matches=False)[1]
        d = Z[i] - A[i]
        L = np.hypot(*d.T)
        d = d / L[:, None]
        t = np.clip(((xy - A[i]) * d).sum(1), 0, L)
        return S[i] + t, np.hypot(*(xy - A[i] - d * t[:, None]).T), R[i], d

    def banded(self, g, B):
        """The pavement in two parts: the row of slabs along the kerb, whose joints follow it round every corner, and the rest, laid in the street grid."""
        c = robust(shapely.intersection, self.car, B.buffer(6)).buffer(SLAB, quad_segs=3)
        return [q for q in (robust(shapely.intersection, g, c), robust(shapely.difference, g, c)) if not q.is_empty]

    def paving(self, m, xy, f, z):
        """Pavement triangles, corners not shared. UV2 = (distance to the kerb, 1) with UV = (along the kerb, across it) in the row beside the kerb; (9, 0) with UV in the street grid elsewhere."""
        t, z, n = xy[f], z[f], self.normal(xy)[f]
        s, d, r, _ = (a.reshape(len(f), 3, *a.shape[1:]) for a in self.along(t.reshape(-1, 2)))
        w = self._kr[4][r]
        ds = (s - s[:, :1] + w / 2) % w - w / 2                    # a ring closes somewhere
        far = np.hypot(*(t - t[:, :1]).transpose(2, 0, 1))
        band = (r == r[:, :1]).all(1) & (d < SLAB + .02).all(1) & (np.abs(ds) < 1.3 * far + .25).all(1)
        cr = lambda u, v: np.abs((u[:, 1] - u[:, 0]) * (v[:, 2] - v[:, 0]) - (u[:, 2] - u[:, 0]) * (v[:, 1] - v[:, 0]))
        band &= cr(ds, d) > .3 * cr(t[..., 0], t[..., 1])          # inside a sharp corner the nearest kerb is one point: a slab squeezed to nothing would be all joint
        a = self.grain(xy)[0]
        g = np.stack([t[..., 0] * np.cos(a) + t[..., 1] * np.sin(a), -t[..., 0] * np.sin(a) + t[..., 1] * np.cos(a)], -1)
        s = s[:, :1] - np.floor(s[:, :1] / STONES) * STONES + ds
        uv = np.where(band[:, None, None], np.stack([s, d], -1), g)
        uv2 = np.where(band[:, None, None], np.stack([d, np.ones_like(d)], -1), [9., 0.])
        m.add(self.MAT["pave"], np.c_[t.reshape(-1, 2), z.ravel()], np.arange(3 * len(f)).reshape(-1, 3), n=n.reshape(-1, 3), uv=uv.reshape(-1, 2), uv2=uv2.reshape(-1, 2))

    def tactile(self, m, cl, B):
        """Warning plate with studs on every kerb ramp: 1.5 by 0.61 m, just behind the kerb stone. In the kerb's material: it lies over the pavement and is no ground of its own."""
        if not len(self.ramps):
            return
        p = self.ramps[shapely.contains_xy(B, *self.ramps.T) & shapely.contains_xy(self.kerbed(), *self.ramps.T)]
        if not len(p):
            return
        _, off, _, d = self.along(p)
        p, d = p[off < .4], d[off < .4]
        o = np.stack([d[:, 1], -d[:, 0]], 1)
        q = np.stack([p + d * u + o * v for u, v in ((.75, .17), (-.75, .17), (-.75, .78), (.75, .78))], 1)
        side = shapely.contains_xy(self.car, *(p + o * .3).T)      # a crossing of two carriageways has no kerb here
        soft = unary_union([cl[k] for k in ("median", "grass", "lawn") if k in cl] or [EMPTY])
        q = q[~side & ~shapely.contains_xy(soft, *(p + o * .5).T)]      # nor does one lie in the grass of a median
        if len(q):
            z = (self.H(q) + self.kerb_h(q)).max(1, keepdims=True) * .5 + (self.H(q) + self.kerb_h(q)) * .5 + .008
            m.quads("kerb", np.dstack([q, z]), n=np.tile([0, 0, 1.], (len(q), 1)), uv=np.array([[1.5, 0], [0, 0], [0, .61], [1.5, .61]]), uv2=np.tile([.5, 3.], (len(q), 1)))

    VERGE = 16.0                                                   # metres from the set path; beyond, nobody sees a tuft of grass

    def verges(self, m, cl, B):
        """Where grass meets a kerb or a slab: the turf stands a little higher than the stone, creeps over it here and there, and single blades hang out. Real triangles, no cut-out pictures."""
        soft = unary_union([cl[k] for k in ("median", "grass", "lawn") if k in cl] or [EMPTY])
        if not hasattr(self, "_way"):
            self._way = C.path_line(self.D)
            if self._way is not None:
                shapely.prepare(self._way)
        if soft.is_empty or self._way is None or self._way.distance(B) > self.VERGE:
            return
        shapely.prepare(soft)
        E = []
        for k, x0 in (("road", .15), ("pave", .0)):
            if k not in cl:
                continue
            a, b = self.edges(cl[k], B)
            if not len(a):
                continue
            L = np.hypot(*(b - a).T)
            d = (b - a) / L[:, None]
            o = np.stack([d[:, 1], -d[:, 0]], 1)
            mid = (a + b) / 2
            u = (L > .02) & shapely.contains_xy(soft, *(mid + o * (x0 + .12)).T) & shapely.contains_xy(self.kerbed(), *mid.T)
            u[u] = shapely.dwithin(self._way, shapely.points(mid[u]), self.VERGE)
            E.append((a[u], b[u], o[u], np.full(u.sum(), x0)))
        a, b, o, x0 = (np.concatenate(q) for q in zip(*E)) if E else (np.zeros((0, 2)),) * 4
        if not len(a):
            return
        n = np.maximum(1, np.ceil(np.hypot(*(b - a).T) / .42)).astype(int)
        i = np.repeat(np.arange(len(a)), n)
        j = np.arange(len(i)) - np.repeat(np.cumsum(n) - n, n)
        at = lambda t: a[i] + (b - a)[i] * t[:, None]
        v = lambda p, k: np.modf(np.abs(np.sin(np.round(p[:, 0], 2) * (12.9898 + k) + np.round(p[:, 1], 2) * (78.233 + 3 * k))) * 43758.5453)[0]     # by place: neighbours agree without knowing each other
        h = lambda q, up: np.c_[q, self.H(q) + self.kerb_h(q) + up]
        rows = []
        for p in (at(j / n[i]), at((j + 1) / n[i])):
            r, c = v(p, 0), np.clip(v(p, 1) * 1.6 - .75, 0, 1)      # creeping out in some places only
            x = x0[i] + .035 * r - .10 * c * (.4 + .6 * r)
            rows.append([h(p + o[i] * w[:, None], z) for w, z in ((x, .003 + 0 * r), (x + .025, .016 + .014 * r), (x0[i] + .14 + .08 * r, .028 + .016 * v(p, 2)), (x0[i] + .26 + .24 * v(p, 3), -.02 + 0 * r))])
        for k in range(3):
            q = np.stack([rows[1][k], rows[0][k], rows[0][k + 1], rows[1][k + 1]], 1)
            nn = np.cross(q[:, 1] - q[:, 0], q[:, 3] - q[:, 0])
            nn /= np.maximum(np.linalg.norm(nn, axis=1, keepdims=True), 1e-9)
            nn = nn * np.where(nn[:, 2:] < 0, -1, 1) + [0, 0, 1.2]      # grass is lit softly: single steep pieces stood out black
            nn /= np.linalg.norm(nn, axis=1, keepdims=True)
            m.quads("verge", q, n=nn, uv=np.array([[0, k], [0, k], [0, k + 1], [0, k + 1]], float) / 3, col=(.5, .5, .5, 1))
        g = C.rng(self.seed, "verge", *[round(w) for w in B.bounds])
        L = np.hypot(*(b - a).T)
        N = g.poisson(L * 10)
        i = np.repeat(np.arange(len(a)), N)
        t = g.random(len(i))
        p = a[i] + (b - a)[i] * t[:, None]
        c = np.clip(v(np.round(p / .42) * .42, 1) * 1.6 - .5, 0, 1)
        p = p + o[i] * (x0[i] + .06 * g.random(len(i)) - .07 * c)[:, None]
        w = g.uniform(0, 2 * math.pi, len(i))
        e = np.stack([np.cos(w), np.sin(w)], 1) * g.uniform(.0035, .0065, (len(i), 1))
        tip = np.c_[-o[i] * g.uniform(-.02, .09, (len(i), 1)) + g.normal(0, .02, (len(i), 2)), g.uniform(.025, .085, len(i))]
        z = h(p, .008)
        t = np.stack([np.c_[p - e, z[:, 2]], np.c_[p + e, z[:, 2]], z + tip], 1).reshape(-1, 3)
        col = np.zeros((len(i), 3, 4))                             # how far a point must go back to its root when the blade is too thin to be drawn, and a shade of its own
        col[:, 2, :3] = tip
        col = np.dstack([col[..., :3] / .4 + .5, np.broadcast_to(g.random(len(i))[:, None], (len(i), 3))])
        lean = np.c_[-o[i] * .35, np.ones(len(i))]
        lean /= np.linalg.norm(lean, axis=1, keepdims=True)
        m.add("verge", t, np.arange(len(t)).reshape(-1, 3), n=np.repeat(lean, 3, 0), uv=np.tile([[1, .15], [1, .15], [1, 1.]], (len(i), 1)), col=col.reshape(-1, 4))

    def inlets(self, a, b, mid):
        """Kerb pieces (by index) that hold a street drain, one every 45 m or so, away from ramps, with the place of its middle on the piece."""
        L = np.hypot(*(b - a).T)
        s = self.along(mid)[0]
        c = np.floor(s / 45.)
        t = (c + .5) * 45. + 15. * np.sin(c * 91.7) - (s - L / 2)
        k = (t > .8) & (t < L - .8)
        k[k] = self.kerb_h((a + (b - a) * (t / L)[:, None])[k]) > KERB - .002
        return np.nonzero(k)[0], t[k]

    def steps(self, m, cl, B):
        """Upright faces where raised ground (pavement, plaza, lawn: 15 cm) borders a car park or yard at road level: without them one looked in under the raised slab."""
        low = [cl[k] for k in ("parking", "concrete", "shoulder", "ballast") if k in cl]
        up = [cl[k] for k in self.RAISED if k in cl and k not in ("sand", "dune")]
        if not low or not up:
            return
        a, b = self.edges(unary_union(low), B)
        if not len(a):
            return
        d = (b - a) / np.maximum(np.hypot(*(b - a).T), 1e-9)[:, None]
        out = np.stack([d[:, 1], -d[:, 0]], 1)
        up = unary_union(up)
        shapely.prepare(up)
        k = shapely.contains_xy(up, *((a + b) / 2 + out * .06).T)
        a, b, out = a[k], b[k], out[k]
        ha, hb = self.kerb_h(a), self.kerb_h(b)
        k = np.maximum(ha, hb) > .01
        a, b, out, ha, hb = a[k], b[k], out[k], ha[k], hb[k]
        if len(a):
            za, zb, L = self.H(a), self.H(b), np.hypot(*(b - a).T)
            z = np.zeros(len(a))
            m.quads("kerb", np.stack([np.c_[b, zb - .02], np.c_[a, za - .02], np.c_[a, za + ha], np.c_[b, zb + hb]], 1), n=np.c_[-out, z],
                    uv=np.stack([np.c_[L, z], np.c_[z, z], np.c_[z, z + .15], np.c_[L, z + .15]], 1), uv2=np.array([9., 1.]), col=np.ones(4))

    def kerbs(self, m, cl, B, lod):
        a, b = self.edges(cl["road"], B)
        if not len(a):
            return
        d = (b - a) / np.hypot(*(b - a).T)[:, None]
        out = np.stack([d[:, 1], -d[:, 0]], 1)                   # polygon is counter-clockwise: outside is on the right
        mid = (a + b) / 2
        keep = shapely.contains_xy(self.kerbed(), mid[:, 0], mid[:, 1]) & shapely.contains_xy(self.shore, *(mid + out * .3).T)
        if self.deck:                                            # under a deck there is no kerb
            keep &= ~shapely.contains_xy(self.low_wide, mid[:, 0], mid[:, 1])
        a, b, d, out = a[keep], b[keep], d[keep], out[keep]
        if not len(a):
            return
        hole = np.zeros(len(a), bool)
        if not lod:                                              # street drains: a gap of 1.1 m in the face, a grate before it
            i, t = self.inlets(a, b, mid[keep])
            u = np.ones(len(a), bool)
            u[i] = False
            c, d1 = a[i] + d[i] * t[:, None], d[i] * .55
            hole = np.r_[np.zeros(u.sum() + 2 * len(i), bool), np.ones(len(i), bool)]
            a, b, out = np.concatenate([a[u], a[i], c + d1, c - d1]), np.concatenate([b[u], c - d1, b[i], c + d1]), np.concatenate([out[u], *[out[i]] * 3])
        col = street_paint.kerb(self, (a + b) / 2)
        za, zb, ha, hb = self.H(a), self.H(b), self.kerb_h(a), self.kerb_h(b)
        P = lambda q, z: np.c_[q, z]
        L = np.hypot(*(b - a).T)
        s0 = self.along((a + b) / 2)[0] - L / 2
        s0 -= np.floor(s0 / STONES) * STONES
        s1 = s0 + L
        uv = lambda v0, v1: np.stack([np.c_[s0, np.full(len(L), v0)], np.c_[s1, np.full(len(L), v0)], np.c_[s1, np.full(len(L), v1)], np.c_[s0, np.full(len(L), v1)]], 1)
        x = np.where(hole, .55, 9.)                              # UV2 = (metres from the middle of a drain or 9, height of the kerb as a share of the full one)
        at = np.stack([np.c_[np.where(hole, -x, x), ha / KERB], np.c_[x, hb / KERB]], 1)
        nr = np.c_[-out, np.zeros(len(out))]
        flat = [cl[k] for k in ("parking", "concrete", "shoulder", "ballast") if k in cl]      # behind it the ground lies as low as the road: the stone needs a back, or one looks through it from the far side
        if flat:
            u = shapely.contains_xy(unary_union(flat), *((a + b) / 2 + out * .3).T)
            if u.any():
                o = out[u] * (0 if lod else .15)
                q0, q1 = a[u] + o, b[u] + o
                m.quads("kerb", np.stack([P(q0, za[u]), P(q1, zb[u]), P(q1, zb[u] + hb[u]), P(q0, za[u] + ha[u])], 1), uv=uv(0, .15)[u], uv2=at[u], col=col[u])
        # face towards the road, seen from the road: from b to a
        if lod:
            m.quads("kerb", np.stack([P(b, zb), P(a, za), P(a, za + ha), P(b, zb + hb)], 1), n=nr, uv=uv(0, .15)[:, [1, 0, 3, 2]], uv2=at[:, [1, 0, 0, 1]], col=col)
        else:                                                    # battered face, rounded nose, 15 cm stone on top, 4 mm proud of the pavement; corners mitred by their overlap
            K = np.array([[0, 0], [.012, .55], [.03, .86], [.06, .98], [.09, 1.], [.15, 1.]])
            A = np.r_[0, np.cumsum(np.hypot(np.diff(K[:, 0]), np.diff(K[:, 1]) * .15))]
            g = np.c_[np.diff(K[:, 1]) * .15, np.diff(K[:, 0])]
            g /= np.hypot(*g.T)[:, None]
            NK = np.concatenate([g[:1], g[:-1] + g[1:], g[-1:]])     # rounded: the light runs over the nose without steps
            NK /= np.hypot(*NK.T)[:, None]
            for k in range(len(K) - 1):
                (x0, h0), (x1, h1) = K[k], K[k + 1]
                u = ~hole if k == 0 else np.ones(len(a), bool)   # over a drain only the upper part of the stone is left, as a beam
                n0, n1 = (np.c_[-out * w[0], np.full(len(out), w[1])] for w in (NK[k], NK[k + 1]))
                m.quads("kerb", np.stack([P(b + out * x0, zb + hb * h0 + .004 * h0), P(a + out * x0, za + ha * h0 + .004 * h0), P(a + out * x1, za + ha * h1 + .004 * h1), P(b + out * x1, zb + hb * h1 + .004 * h1)], 1)[u],
                        n=np.stack([n0, n0, n1, n1], 1)[u], uv=uv(A[k], A[k + 1])[:, [1, 0, 3, 2]][u], uv2=at[:, [1, 0, 0, 1]][u], col=col[u])
            if hole.any():                                       # the chamber behind the gap: floor, back, two cheeks
                a1, b1, o1, z1, z2 = a[hole], b[hole], out[hole], za[hole], zb[hole]
                a2, b2, dk = a1 + o1 * .34, b1 + o1 * .34, np.tile([20., 1.], (len(a1), 1))
                for q in ([P(b1, z2 - .01), P(b2, z2 - .01), P(a2, z1 - .01), P(a1, z1 - .01)], [P(b2, z2 - .01), P(b2, z2 + .1), P(a2, z1 + .1), P(a2, z1 - .01)], [P(a1, z1 - .01), P(a2, z1 - .01), P(a2, z1 + .1), P(a1, z1 + .1)], [P(b2, z2 - .01), P(b1, z2 - .01), P(b1, z2 + .1), P(b2, z2 + .1)]):
                    m.quads("kerb", np.stack(q[::-1], 1), uv=np.array([[0, .05]] * 4), uv2=dk)
            # concrete gutter pan, 45 cm, on the road side; its inner edge follows the road's cross fall, or the asphalt comes through where it rises towards the middle
            w = -out * .45
            q = np.stack([P(a, za), P(b, zb), P(b + w, self.H(b + w)), P(a + w, self.H(a + w))], 1)
            t = np.array([[.5, 0, .5, 0], [.75, 0, .25, 0], [.25, 0, .75, 0], [.3, .4, .3, 0], [.3, 0, .3, .4], [0, .5, .5, 0], [.5, 0, 0, .5]])      # points in both triangles
            r = np.einsum("pc,qcx->qpx", t, q)
            bent = np.abs(self.H(r[..., :2]) - r[..., 2]).max(1) > .0008
            G1, G2 = uv(0, .45), at[:, [0, 1, 1, 0]]
            m.quads("gutter", (q + [0, 0, .004])[~bent], n=np.tile([0, 0, 1.], ((~bent).sum(), 1)), uv=G1[~bent], uv2=G2[~bent])
            for c, g1, g2 in zip(q[bent], G1[bent], G2[bent]):               # it runs over a crease of the road: cut there, or the asphalt comes through
                e, f = c[1, :2] - c[0, :2], c[3, :2] - c[0, :2]
                for p in polys(shapely.GeometryCollection(list(shapely.intersection(Polygon(c[:, :2]), lattice(Polygon(c[:, :2]).bounds))))):
                    v, k = ear(p)
                    if len(k):
                        x, y = ((v - c[0, :2]) @ e / (e @ e))[:, None], ((v - c[0, :2]) @ f / (f @ f))[:, None]
                        m.add("gutter", np.c_[v, self.H(v) + .004], k, n=np.tile([0, 0, 1.], (len(v), 1)), uv=g1[0] + (g1[1] - g1[0]) * x + (g1[3] - g1[0]) * y, uv2=g2[0] + (g2[1] - g2[0]) * x)

    def barriers(self, m, cl, B, lod):
        """Chest-high concrete barrier along the outer edges of the causeway (Runtime/recon/FACTS_miami.md), 35 cm outside the carriageway."""
        paved = cl["road"] if "shoulder" not in cl else unary_union([cl["road"], cl["shoulder"]]).buffer(.03).buffer(-.03)
        a, b = self.edges(paved, B)
        if not len(a):
            return
        d = (b - a) / np.hypot(*(b - a).T)[:, None]
        out = np.stack([d[:, 1], -d[:, 0]], 1)
        mid = (a + b) / 2
        far = mid + out * 1.6
        keep = shapely.contains_xy(self.slab, mid[:, 0], mid[:, 1]) & ~shapely.contains_xy(self.median.buffer(.3), far[:, 0], far[:, 1]) & ~shapely.contains_xy(self.kerbed(), mid[:, 0], mid[:, 1])
        for o in (.6, 1.6):
            keep &= ~shapely.contains_xy(self.car, *(mid + out * o).T) & ~shapely.contains_xy(self.bridge_poly.buffer(.8), *(mid + out * o).T)
        if not keep.any():
            return
        nrm = {}                                                  # one normal per corner point, so that the pieces meet
        for p, n in zip(np.r_[a, b], np.r_[out, out]):
            k = (round(p[0], 2), round(p[1], 2))
            nrm[k] = nrm.get(k, 0) + n
        N2 = lambda p: np.array([nrm[(round(x, 2), round(y, 2))] for x, y in p])
        a, b = a[keep], b[keep]
        na, nb = (q / np.maximum(np.hypot(*q.T)[:, None], .3) for q in (N2(a), N2(b)))
        hgt, shift = np.ones(len(a)), np.zeros(len(a))
        s = np.r_[0, np.cumsum(np.hypot(*(b - a).T))]
        if self.wall_top:                                        # measured height; the wall stands at the edge of the paved shoulder
            on = shapely.dwithin(self.shoulder, shapely.points((a + b) / 2), .1)
            for poly, top in self.wall_top:
                poly = poly.intersection(B.buffer(5))
                k = shapely.contains_xy(poly, *((a + b) / 2).T) if not poly.is_empty else np.zeros(len(a), bool)
                hgt[k] = top
            shift[on] = .33
        if self.wall_top:                                        # at tight inner corners the outer face would fold over itself
            k = (((a + na * .67) - (b + nb * .67)) * (a - b)).sum(1) > 0
            a, b, na, nb, hgt, shift, s = a[k], b[k], na[k], nb[k], hgt[k], shift[k], np.r_[s[:-1][k], s[-1]]
        prof = [(.35, -.15), (.35, .08), (.52, .33), (.58, 1.0), (.76, 1.0), (.99, .33), (1.0, -.3)] if lod == 0 else [(.35, -.15), (.56, 1.0), (.78, 1.0), (1.0, -.3)]
        za, zb = self.H(a), self.H(b)
        run = 0.0
        for (o0, h0), (o1, h1) in zip(prof, prof[1:]):
            l = math.hypot(o1 - o0, h1 - h0)
            f0, f1 = (o - shift[:, None] for o in (o0, o1))
            t0, t1 = (np.where(h > .5, h * hgt, h) for h in (h0, h1))
            q = np.stack([np.c_[b + nb * f0, zb + t0], np.c_[a + na * f0, za + t0], np.c_[a + na * f1, za + t1], np.c_[b + nb * f1, zb + t1]], 1)
            uv = np.stack([np.c_[s[1:], 0 * s[1:] + run], np.c_[s[:-1], 0 * s[1:] + run], np.c_[s[:-1], 0 * s[1:] + run + l], np.c_[s[1:], 0 * s[1:] + run + l]], 1)
            m.quads("barrier", q, uv=uv, col=(.62, .60, .55, .8), uv2=(1.4, 0), c0=np.c_[np.zeros(len(a)), (za + zb) / 2, np.zeros(len(a)), np.zeros(len(a))])
            run += l

    # ------------------------------------------------------------ paint
    def paint(self, m, B, g, col, wear=0.0, link=None):
        """Any polygon as road paint; on bridges it lies on the deck."""
        g = g.intersection(B)
        if g.is_empty:
            return
        if link is not None and link.bridge:
            return self.deck_paint(m, g, col, link)
        xy, f = self.drape(g)
        if len(f):
            xy = xy[f].reshape(-1, 2)
            uv, uv2 = lane_uv.ground(self, xy)                   # the paint wears where the tyres run
            m.add("paint", np.c_[xy, self.H(xy) + MARK], np.arange(len(xy)).reshape(-1, 3), n=np.tile([0, 0, 1.], (len(xy), 1)), uv=uv, uv2=uv2, col=(*col, 1 - wear))

    def deck_paint(self, m, g, col, l):
        if self.deck:
            return self.deck.paint(m, g, col, l)
        ln = LineString(l.p)
        for p in polys(g):
            for c in range(int(ln.project(Point(p.centroid)) // 1) * 0 + 1):
                v, f = ear(p)
                if len(f):
                    s = np.array([ln.project(Point(q)) for q in v])
                    m.add("paint", np.c_[v, np.interp(s, l.s, l.z) + MARK], f, n=np.tile([0, 0, 1.], (len(v), 1)), uv=v, col=(*col, 1))

    def line(self, l, u, s0, s1, w=.12, dash=None):
        """Polygons of a line at offset u (number or array over l.s). dash = (on, period)."""
        u = np.broadcast_to(np.asarray(u, float), l.s.shape)
        if s1 - s0 < .4:
            return []
        if dash is None:
            seg = [(s0, s1)]
        else:
            n = np.arange(math.ceil(s0 / dash[1]) * dash[1], s1, dash[1])
            seg = [(x, min(x + dash[0], s1)) for x in n if s1 - x > .6]
        if l.bridge and not self.deck:                           # follow the hump; on measured decks the paint is cut from the deck's triangles
            seg = [(p, min(p + 4, b)) for a, b in seg for p in np.arange(a, b, 4.0)]
        return [l.strip(u - w / 2, u + w / 2, a, b) for a, b in seg]

    def plan_marks(self):
        """All paint of the district once: list of (polygon, colour, wear, link)."""
        M = {"white": (.78, .78, .74), "yellow": (.80, .52, .06), "dash": None, "lane_w": .12, "solid_before_stop": 22.0, "stop_w": .55, "centre": "double_yellow", "centre_wide": "double_yellow",
             "edge": ["trunk", "motorway", "trunk_link", "motorway_link"], "edge_names": ["5th Street"], "edge_left": "yellow", "no_centre": [], "cross_bar": .6, "cross_gap": .6, "cross_len": 3.0, **self.D.get("marks", {})}
        W, Y = tuple(M["white"]), tuple(M["yellow"])
        R, firm, dashes, stops = [], [], [], []                  # arrows and the like; edge and centre lines; lane borders
        arm = {}
        inner = {i for j in self.juncs for i in j["inner"]} if M.get("clear_junctions") else ()      # no lane lines on the short pieces inside a crossing
        for j in self.juncs:
            for a in j["arms"]:
                arm[(a["link"], a["end"])] = (a, j)
        for l in self.links:
            if l.kind == "service" or l.id in inner:
                continue
            dash = tuple(M["dash"]) if M["dash"] else (3.05, 12.2) if l.kind in ("trunk", "motorway") else (3.0, 9.0)
            lo, hi = 0.0, l.length
            solid = [0.0, l.length]
            for e in (0, 1):
                k = arm.get((l.id, e))
                if not k:
                    continue
                a, _ = k
                back = 2.4 + M["cross_len"] if a["crossing"] else 1.2
                sg = -1 if e else 1
                q = a["s_edge"] + sg * back
                if e:
                    hi = min(hi, q)
                    solid[1] = q - M["solid_before_stop"]
                else:
                    lo = max(lo, q)
                    solid[0] = q + M["solid_before_stop"]
                if a["incoming"] and a["control"] != "none":
                    pf = l.prof[-1 if e else 0]
                    d = 1 if e else -1
                    us = [(-u if pf[3] else u, w) for u, w, dr in pf[2]["lanes"] if (-dr if pf[3] else dr) == d]
                    if us and 0 < q < l.length:
                        stops.append((l.strip(min(u - w / 2 for u, w in us), max(u + w / 2 for u, w in us), min(q, q - sg * M["stop_w"]), max(q, q - sg * M["stop_w"])), W, .1, l))
            for a, b, p, rev in l.prof:
                x0, x1 = max(lo, a), min(hi, b)
                if x1 - x0 < 1:
                    continue
                if len(l.prof) > 1:                              # keep clear of the widening
                    same = lambda q: q is not None and q[2]["n"] == p["n"]
                    i = [q[0] for q in l.prof].index(a)
                    still = lambda k: abs(steady.fixed_line(l.prof[k][2], l.prof[k][3]) - steady.fixed_line(l.prof[k + 1][2], l.prof[k + 1][3])) < .05      # three lanes stay three, but the turning lane changes sides: _across() draws the bend, a second straight line lay over it
                    y0, y1 = x0, x1
                    x0 += 0 if a <= 0 or same(l.prof[i - 1]) and still(i - 1) else steady.pad(l.prof, i - 1)
                    x1 -= 0 if b >= l.length - .1 or same(l.prof[i + 1] if i + 1 < len(l.prof) else None) and still(i) else steady.pad(l.prof, i)
                    y0 += 0 if a <= 0 or same(l.prof[i - 1]) else steady.pad(l.prof, i - 1)      # the parking bays stay where the director has them
                    y1 -= 0 if b >= l.length - .1 or same(l.prof[i + 1] if i + 1 < len(l.prof) else None) else steady.pad(l.prof, i)
                    if y1 - y0 < 3:
                        continue
                    x1 = x1 if x1 - x0 > 3 else x0                       # too short for a line of its own
                else:
                    y0, y1 = x0, x1
                ln = sorted([(-u if rev else u, w, -d if rev else d) for u, w, d in p["lanes"]])
                for (u, w, d), (u2, w2, d2) in zip(ln, ln[1:]):
                    e = u + w / 2
                    if d == d2 and d != 0:
                        s0, s1 = x0, x1
                        for k, g in enumerate(solid):
                            on = arm.get((l.id, k))
                            if on and on[0]["incoming"] and on[0]["control"] == "signal" and l.length > 60:
                                if k == 1 and s1 > g and (d == 1):
                                    R += [(q, W, .15, l) for q in self.line(l, e, max(g, s0), s1, M["lane_w"])]
                                    s1 = max(g, s0)
                                if k == 0 and s0 < g and (d == -1):
                                    R += [(q, W, .15, l) for q in self.line(l, e, s0, min(g, s1), M["lane_w"])]
                                    s0 = min(g, s1)
                        dashes += [(q, W, .15, l) for q in self.line(l, e, s0, s1, M["lane_w"], dash=dash)]
                    elif d == -d2:
                        c = "none" if l.kind in M["no_centre"] else M["centre_wide" if len(ln) > 2 else "centre"]
                        if c == "double_yellow":
                            for o in (-.13, .13):
                                firm += [(q, Y, .2, l) for q in self.line(l, e + o, x0, x1)]
                        elif c != "none":                        # one line: "solid_white", "dash_white", "solid_yellow"
                            firm += [(q, Y if "yellow" in c else W, .15, l) for q in self.line(l, e, x0, x1, .15, dash=(5.0, 10.0) if "dash" in c else None)]
                    else:
                        o = .13 if d2 == 0 else -.13
                        firm += [(q, Y, .2, l) for q in self.line(l, e - o, x0, x1)] + [(q, Y, .2, l) for q in self.line(l, e + o, x0, x1, dash=(3.0, 9.0))]
                if l.kind in M["edge"] or l.name in M["edge_names"] or steady.flag(self.D["slug"], l, "edge_lines"):
                    eu = np.full(len(l.s), ln[0][0] - ln[0][1] / 2)
                    firm += [(q, Y if l.oneway and M["edge_left"] == "yellow" else W, .15, l) for q in self.line(l, eu + .05, x0, x1, .15)]
                    firm += [(q, W, .15, l) for q in self.line(l, ln[-1][0] + ln[-1][1] / 2 - .05, x0, x1, .15)]
                for u, st in p.get("lines", ()):                 # measured extra lines, for example a cycle track (rt/streets)
                    R += [(q, Y if st.startswith("yellow") else W, .25, l) for q in self.line(l, u, x0, x1, dash=(.9, 3.6) if st.endswith("dash") else (2.7, 3.66) if st.endswith("bike") else None)]
                for side, on in ((-1, p["pr"] if rev else p["pl"]), (1, p["pl"] if rev else p["pr"])):
                    if on:
                        e = ln[0][0] - ln[0][1] / 2 if side < 0 else ln[-1][0] + ln[-1][1] / 2
                        p0, p1 = y0 + 7, y1 - 7
                        n = int((p1 - p0) / 6.7)
                        for q in p0 + 6.7 * np.arange(n + 1) if n > 0 else []:
                            R.append((l.strip(min(e, e + side * 2.1), max(e, e + side * 2.1), q - .05, q + .05), W, .25, l))
                            R.append((l.strip(e - .05, e + .05, q - .45, q + .45), W, .25, l))
                            if q < p1 - 6.7 and abs(q - y0) > 8:
                                pos = l.at(q + 3.35, e + side * 1.12)
                                self.bays.append({"xy": pos.round(2).tolist(), "yaw": round(float(math.atan2(*(-l.heading(q) * np.array([1, -1]) * (1 if (l.oneway or side > 0) else -1)))), 4), "link": l.id})
            street_paint.along(self, R, l, lo, hi, W)            # rt/streets: cycle tracks, survey marks
            for q in self._across(l, lo, hi, dash, W, Y):
                (firm if q[1] == Y else dashes).append(q)
        kept = wg_paint.clear(self, firm, dashes, stops)               # no line runs over the lanes of a road that parts or joins
        self.solid = [q[:4] for q in kept if q[4]]
        R += [q[:4] for q in kept]
        for l, s, w in self.cross:                               # ladder crossings
            u0, u1 = float(np.interp(s, l.s, l.ul)) + .5, float(np.interp(s, l.s, l.ur)) - .5
            n = max(2, int(round((u1 - u0) / (M["cross_bar"] + M["cross_gap"]))))
            st = (u1 - u0) / n
            for k in range(n):
                c = u0 + (k + .5) * st
                R.append((l.strip(c - M["cross_bar"] / 2, c + M["cross_bar"] / 2, max(0, s - w / 2), min(l.length, s + w / 2)), W, .2, l))
        self._arrows(R, arm, W)
        own = C.place_module(self.D["slug"], "marks")
        if own:                                                  # paint that only this country has: extra(ground, list, arms, white, yellow)
            own.extra(self, R, arm, W, Y)
        return [(g, c, w, l) for g, c, w, l in R if not g.is_empty]

    ARROW = {"through": [[(-.08, 0), (.08, 0), (.08, 1.9), (.32, 1.75), (0, 3.0), (-.32, 1.75), (-.08, 1.9)]],
             "right": [[(-.08, 0), (.08, 0), (.08, 1.45), (.42, 1.75), (.36, 1.42), (.95, 1.95), (.42, 2.5), (.44, 2.12), (-.08, 1.75)]]}

    def _across(self, l, lo, hi, dash, W, Y):
        """Lines through the places where the lane count changes: the centre line runs on in a smooth curve, lane borders that continue do too."""
        R = []
        for i, ((a, m, p, r0), (_, b, q, r1)) in enumerate(zip(l.prof, l.prof[1:])):
            g = steady.pad(l.prof, i) + .1
            s0, s1 = max(lo, a, m - g), min(hi, b, m + g)        # what plan_marks() leaves free on both sides
            if s1 - s0 < 1:
                continue
            bd = []
            for f, rev in ((p, r0), (q, r1)):
                ln = sorted([(-u if rev else u, w, -d if rev else d) for u, w, d in f["lanes"]])
                bd.append([(u + w / 2, d != d2) for (u, w, d), (_, _, d2) in zip(ln, ln[1:])])
            k = np.clip((l.s - s0) / (s1 - s0), 0, 1)
            k = k * k * (3 - 2 * k)
            for e0, c0 in bd[0]:
                same = [e for e, c in bd[1] if c == c0]
                if not same:
                    continue
                e1 = min(same, key=lambda e: abs(e - e0))
                if c0:
                    for o in (-.13, .13):
                        R += [(g, Y, .2, l) for g in self.line(l, e0 + (e1 - e0) * k + o, s0, s1)]
                elif abs(e1 - e0) < .5:
                    R += [(g, W, .15, l) for g in self.line(l, e0 + (e1 - e0) * k, s0, s1, dash=dash)]
        return R

    def _arrows(self, R, arm, W):
        for (lid, e), (a, j) in arm.items():
            l = self.link(lid)
            if not a["incoming"] or l.length < 40 or l.kind == "service":
                continue
            pf = l.prof[-1 if e else 0]
            d = 1 if e else -1
            us = sorted([(-u if pf[3] else u) * d for u, w, dr in pf[2]["lanes"] if (-dr if pf[3] else dr) == d])
            tl = (l.turn or "").split("|")
            if len(tl) != len(us) or not any(tl):
                continue
            for u, t in zip(us, tl):
                shape = []
                for k in t.split(";"):
                    if k in ("left", "slight_left"):
                        shape += [[(-x, y) for x, y in q] for q in self.ARROW["right"]]
                    elif k in ("right", "slight_right"):
                        shape += self.ARROW["right"]
                    elif k == "through":
                        shape += self.ARROW["through"]
                for back in (11, 34):
                    s = a["s_edge"] - d * back
                    if not 3 < s < l.length - 3:
                        continue
                    o, h = l.at(s, u * d), l.heading(s) * d
                    r = np.array([h[1], -h[0]])
                    for q in shape:
                        R.append((Polygon([o + r * x * 1.35 + h * y for x, y in q]).buffer(0), W, .2, l))

    def markings(self, m, B, lod):
        if not hasattr(self, "_marks"):
            self.bays = []
            self._marks = self.plan_marks()
            self._mt = STRtree([x[0] for x in self._marks])
        self.mark_lod = min(lod, 1)                              # paint on a deck is cut from the triangles of the same level
        by = {}
        for i in sorted(self._mt.query(B)):
            g, c, w, l = self._marks[i]
            if lod and g.area < .35:
                continue
            if l.bridge:
                self.paint(m, B, g, c, w, l)
            else:
                by.setdefault((c, w), []).append(g)
        lim = self.car.intersection(B.buffer(1))
        if self.deck and self.low.intersects(B):                 # the ground is lowered under and just beside a deck that lies on it: its lines hung 36 cm over the gap
            lim = lim.difference(self.low)
        for (c, w), gs in sorted(by.items(), key=lambda q: not street_paint.under(q[0][0])):     # wide coloured areas first: lines lie on them
            self.paint(m, B, MultiPolygon([q for g in gs for q in polys(g)]).buffer(0).intersection(lim), c, w)

    # ------------------------------------------------------------ water edge, bridges
    def water_edge(self, m, B, lod):
        g = self.shore.intersection(B)
        if g.is_empty:
            return
        a, b = self.edges(g, B)
        if not len(a):
            return
        d = (b - a) / np.hypot(*(b - a).T)[:, None]
        out = np.stack([d[:, 1], -d[:, 0]], 1)
        mid = (a + b) / 2
        keep = ~shapely.contains_xy(self.surf.buffer(4), mid[:, 0], mid[:, 1]) if not self.surf.is_empty else np.ones(len(a), bool)
        a, b, d, out, mid = a[keep], b[keep], d[keep], out[keep], mid[keep]
        if not len(a):
            return
        under = np.full(len(a), 1e9)                             # where a deck crosses the shore the wall ends below it: its rim must not stand across the lanes
        L = shapely.linestrings(np.stack([a, b], 1))
        new = []
        lies = lambda l: lambda p: float(np.interp(LineString(l.p).project(Point(p)), l.s, l.z) - np.interp(LineString(l.p).project(Point(p)), l.s, l.depth))
        decks = [(l.poly.buffer(.6), lies(l)) for l in self.bridge_runs(B)]
        if self.deck:                                            # pieces between and beside the decks carry cars too
            for k in self.deck.ftree.query(B.buffer(3)):
                f, own = self.deck.fill[int(k)]
                decks.append((f.buffer(.6), lambda p, own=own: float(self.deck.fill_z(own, p)[0]) - .5))
        for deck, low in decks:
            for k in np.nonzero(shapely.intersects(L, deck))[0]:
                new.append((int(k), low, deck))
        if new:
            seg = {}
            for k, low, deck in new:
                out2 = []
                for q, u in seg.get(k, [(L[k], 1e9)]):
                    for g, on in ((q.intersection(deck), True), (q.difference(deck), False)):
                        for w in getattr(g, "geoms", [g]):
                            if w.geom_type != "LineString" or w.length < .01:
                                continue
                            out2.append((w, min(u, low(w.interpolate(.5, normalized=True).coords[0]) - .05) if on else u))
                seg[k] = out2
            A, B2, D2, O2, M2, U = [], [], [], [], [], []
            for k in range(len(a)):
                for w, u in seg.get(k, [(L[k], 1e9)]):
                    c = np.asarray(w.coords)[[0, -1]]
                    c = c if (c[1] - c[0]) @ d[k] > 0 else c[::-1]
                    A.append(c[0]), B2.append(c[1]), D2.append(d[k]), O2.append(out[k]), M2.append(c.mean(0)), U.append(u)
            a, b, d, out, mid, under = (np.array(x) for x in (A, B2, D2, O2, M2, U))
        za, zb = self.H(a) + self.kerb_h(a), self.H(b) + self.kerb_h(b)
        if self.by_scan:                                         # outside the town the scan shows a bank that falls to the water, no wall rising above the ground
            lip = np.where(shapely.contains_xy(self.kerbed(), mid[:, 0], mid[:, 1]), 0, .24)
            za, zb = za - lip, zb - lip
        za, zb = np.minimum(za, under - .25), np.minimum(zb, under - .25)
        s = np.r_[0, np.cumsum(np.hypot(*(b - a).T))]
        L = lambda v0, v1: np.stack([np.c_[s[:-1], np.full(len(a), v0)], np.c_[s[1:], np.full(len(a), v0)], np.c_[s[1:], np.full(len(a), v1)], np.c_[s[:-1], np.full(len(a), v1)]], 1)
        P = lambda q, z: np.c_[q, z]
        z = 1.0 * np.ones(len(a))
        n = np.c_[out, 0 * z]
        m.quads("seawall", np.stack([P(a, -2.5 * z), P(b, -2.5 * z), P(b, zb + .25), P(a, za + .25)], 1), n=n, uv=L(0, 4))
        if not lod:
            w = -out * .45
            m.quads("seawall", np.stack([P(a, za + .25), P(b, zb + .25), P(b + w, zb + .25), P(a + w, za + .25)], 1), n=np.tile([0, 0, 1.], (len(a), 1)), uv=L(4, 4.45))
            m.quads("seawall", np.stack([P(b + w, zb - .1), P(a + w, za - .1), P(a + w, za + .25), P(b + w, zb + .25)], 1), n=-n, uv=L(4.45, 4.8))

    def bridge_runs(self, B):
        for l in self.bridges:
            if l.poly.intersects(B):
                yield l

    def decks(self, m, B, lod):
        """Bridge decks: girder box, parapets and piers. A station belongs to the tile that holds its middle."""
        x0, y0, x1, y1 = B.bounds
        if self.deck:
            no = {id(l): i for i, l in enumerate(self.deck.L)}
            self.deck.pier_at = {no[id(l)]: wg_bridge.piers(self, m, l, B, lod) for l in self.bridge_runs(B)}
            self.deck.mesh(m, B, lod)
            for b in wg_bridge.bascules(self):
                wg_bridge.walkways(self, m, b, B, lod)
            return
        for l in self.bridge_runs(B):
            st = np.unique(np.r_[l.s[::2 if not lod else 6], l.s[-1]])
            c = l.at((st[:-1] + st[1:]) / 2)
            if not ((c[:, 0] >= x0) & (c[:, 0] < x1) & (c[:, 1] >= y0) & (c[:, 1] < y1)).any():
                continue
            z = np.interp(st, l.s, l.z)
            T = np.interp(st, l.s, l.depth)
            gr = self.H(l.at(st))
            wall = self.by_scan & (z - T - gr < 1.9) & shapely.contains_xy(self.land, *l.at(st).T) | l.ramp      # abutments and raised approaches stand on walls
            for s0, o, q0, beside in l.over:
                if not beside and float(np.interp(s0, l.s, l.z)) - float(np.interp(q0, o.s, o.z)) > 3:
                    wall &= np.abs(st - s0) > 7
            i = np.nonzero(wall[1:] != wall[:-1])[0]             # a wall ends upright: two stations 2 cm apart
            st, k = np.r_[st, np.where(wall[i], st[i] + .02, st[i + 1] - .02)], np.r_[wall, np.zeros(len(i), bool)]
            k = k[np.argsort(st, kind="stable")]
            st = np.sort(st, kind="stable")
            wall, z, T, gr = k, np.interp(st, l.s, l.z), np.interp(st, l.s, l.depth), self.H(l.at(st))
            ul, ur = np.interp(st, l.s, l.ul), np.interp(st, l.s, l.ur)
            c = l.at((st[:-1] + st[1:]) / 2)
            own = (c[:, 0] >= x0) & (c[:, 0] < x1) & (c[:, 1] >= y0) & (c[:, 1] < y1)
            bot = np.where(wall, np.maximum(z - gr + .6, T), T)
            nb = [o for o in self.bridges if o is not l]
            shared = [any(o.poly.distance(Point(l.at(l.length / 2, u))) < 1.2 for o in nb) for u in (float(np.interp(l.length / 2, l.s, l.ul)) - .4, float(np.interp(l.length / 2, l.s, l.ur)) + .4)]
            e = .42
            prof = [("concrete", [(ul - e, -bot), (ul - e, 0)]), ("road_concrete", [(ul, 0), (ur, 0)]), ("concrete", [(ur + e, 0), (ur + e, -bot)]), ("concrete", [(ur + e, -bot), (ul - e, -bot)])]
            rail = [r if r and .4 < r < 1.7 else None for r in getattr(l, "rail", (None, None))]
            h = rail[0] or (1.07 if not shared[0] else .82)
            prof += [("concrete", [(ul - e, 0), (ul - e, h), (ul - .1, h), (ul, 0)])]
            h = rail[1] or (1.07 if not shared[1] else .82)
            prof += [("concrete", [(ur, 0), (ur + .1, h), (ur + e, h), (ur + e, 0)])]
            for mat, pts in prof:
                for (u0, h0), (u1, h1) in zip(pts, pts[1:]):
                    u0, u1 = np.broadcast_to(u0, st.shape), np.broadcast_to(u1, st.shape)
                    A, D2 = np.c_[l.at(st, u0), z + h0], np.c_[l.at(st, u1), z + h1]
                    q = np.stack([A[:-1], D2[:-1], D2[1:], A[1:]], 1)[own][:, ::-1][:, [3, 0, 1, 2]]
                    w = float(np.mean(np.hypot(u1 - u0, h1 - h0)))
                    uv = np.stack([np.c_[u0[:-1] if mat == "road_concrete" else 0 * st[:-1], st[:-1]], np.c_[u0[1:] if mat == "road_concrete" else 0 * st[1:], st[1:]], np.c_[u1[1:] if mat == "road_concrete" else 0 * st[1:] + w, st[1:]], np.c_[u1[:-1] if mat == "road_concrete" else 0 * st[:-1] + w, st[:-1]]], 1)[own]
                    n = np.cross(q[:, 1] - q[:, 0], q[:, 3] - q[:, 0])
                    mid = l.at((st[:-1] + st[1:]) / 2 + .5) - l.at((st[:-1] + st[1:]) / 2 - .5)
                    mid = mid / np.maximum(np.hypot(*mid.T), 1e-9)[:, None]
                    uv2 = None
                    if mat == "road_concrete" and len(q):
                        uv, k = lane_uv.on_link(self, l, q[..., :2])
                        uv2 = np.c_[mid[:, 0], -mid[:, 1]][own][:, None] * (1 + k[..., None])
                    m.quads(mat, q, n=None, uv=uv, uv2=uv2)
            if self.by_scan:                                     # closed ends of the parapets
                for k, on in ((0, own[0]), (-1, own[-1])):
                    for (mat, pts) in prof[4:] if on else ():
                        q = np.array([[*l.at(st[k], float(np.broadcast_to(u, st.shape)[k])), z[k] + v] for u, v in pts])
                        m.quads(mat, np.stack([q, q[::-1]]), uv=np.array([[0, 0], [0, 1], [.3, 1], [.4, 0]], float))
            self.piers(m, l, B, st, wall)

    def piers(self, m, l, B, st, wall):
        x0, y0, x1, y1 = B.bounds
        nb = [o for o in self.bridges if o is not l]
        if st is None:
            st = l.s
            wall = self.by_scan & (l.z - l.depth - self.H(l.p) < 1.9) & shapely.contains_xy(self.land, *l.p.T) | l.ramp
        step = l.pier if getattr(l, "pier", None) else 24.0
        for p in np.arange(min(18, step * .75) if not getattr(l, "pier", None) else l.pier0 % step + (step if l.pier0 % step < 4 else 0), l.length - min(12, step / 2), step):         # piers down into the water, never in a road
            for o in (0,) if not self.by_scan else (0, 2, -2, 4, -4, 6, -6, 8, -8, 10, -10):
                q = l.strip(l.ul + .3, l.ur - .3, max(0, p + o - 1.4), min(l.length, p + o + 1.4))
                if not self.by_scan or not q.is_empty and not self.near_car.intersects(q) and not any(n is not l and n.poly.intersects(q) and float(np.interp(p, l.s, l.z)) > float(np.interp(LineString(n.p).project(Point(l.at(p))), n.s, n.z)) + 2 for n in nb):
                    break
            else:
                continue
            p = p + o
            o = l.at(p)
            if x0 <= o[0] < x1 and y0 <= o[1] < y1:
                zt = float(np.interp(p, l.s, l.z) - np.interp(p, l.s, l.depth))
                zb = min(float(self.H(o)), -.0) - 3 if not self.land.contains(Point(o)) else float(self.H(o)) - .5
                if zt - zb < 1 or np.interp(p, st, wall) > .1:
                    continue
                a, b = float(np.interp(p, l.s, l.ul)), float(np.interp(p, l.s, l.ur))
                self.boxm(m, "concrete", l, p, (a + b) / 2, (b - a) - .6, 1.3, zt - 1.1, zt)
                for u in np.linspace(a + 1.6, b - 1.6, max(2, int((b - a) / 5))):
                    self.boxm(m, "concrete", l, p, u, 1.0, 1.0, zb, zt - 1.1)

    def boxm(self, m, mat, l, s, u, wu, ws, z0, z1):
        o, t = l.at(s, u), l.heading(s)
        r = np.array([t[1], -t[0]])
        c = [o + r * a * wu / 2 + t * b * ws / 2 for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        q = []
        for a, b in zip(c, c[1:] + c[:1]):
            q.append([[*a, z0], [*b, z0], [*b, z1], [*a, z1]])
        q.append([[*x, z1] for x in c])
        q.append([[*x, z0] for x in c[::-1]])
        m.quads(mat, np.array(q), uv=np.tile(np.array([[0, 0], [1, 0], [1, 1], [0, 1]], float) * [wu, z1 - z0], (6, 1, 1)))

    def pool_walls(self, m, cl, B):
        pass


if __name__ == "__main__":
    import sys
    import time
    t = time.time()
    g = Ground(sys.argv[1])
    print("prepared", round(time.time() - t, 1))
    for a in sys.argv[2:]:
        t = time.time()
        i, j = map(int, a.split(","))
        m = g.tile_mesh(i, j)
        n = C.write_glb(C.out(sys.argv[1], "test", f"g_{i}_{j}.glb"), {"ground": m}, origin=(i * 256, -j * 256, 0))
        print(a, n, "triangles", {k: sum(len(p[1]) for p in v) for k, v in m.parts.items()}, {k: round(v.area) for k, v in g.cl.items()}, round(time.time() - t, 1), "s")
