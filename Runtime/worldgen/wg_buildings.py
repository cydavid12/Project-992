"""Step 4: buildings from footprints. Class by place, use, height and street; then walls, openings, frames, panes, balconies, eyebrows, parapets, roofs.

Levels: 0 real openings with reveals, frames and panes; 1 flat walls whose windows are drawn by the facade shader on the SAME grid, balconies and copings kept; 2 shell only; 3 shell of tall or large houses.
Everything is chosen by wg_common.rng(place, building id, purpose), so a rebuild is identical.
"""
import math

import numpy as np
import shapely
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union
from shapely.strtree import STRtree

import wg_common as C
import wg_grime
from wg_ground import ear, polys

S = C.srgb
PASTEL = ["f4efe4", "f7f3ea", "f1e7d3", "f3dcc8", "f2cfc4", "cfe4da", "bfdcd9", "f3e6b8", "e9d9c0", "dfe6e2", "f5d9a8", "e6c6b4", "ffffff", "f6f1e7", "efeae0"]
CONDO = ["f3f1ec", "eeebe4", "e8e4da", "f6f5f2", "e2ddd2", "dcd8d0"]
VILLA = ["f5f2ea", "f0e6d4", "ead7bd", "e8cfae", "f7f6f3", "e3c7a6"]
SHOP = ["f1ede4", "e8dcc7", "dcd5c8", "efd9c4", "d9e2dd", "f5f3ee", "e7c9b0", "cdd6d6"]
ACCENT = ["7fb0b0", "d79a86", "dcb98a", "a3b8c4", "cf9aa6", "9db8a4", "f2f0ea", "5f7f92", "e3cf9c", "f5f3ee", "c9b79a"]     # sun-bleached
CANVAS = ["2f4f45", "7c2a28", "24344a", "e8e2d2", "c9a45a", "2b2b2c", "8c4a34", "d8d4c8", "35606a", "e9e6dc"]
SHOPS = ["surf", "icecream", "ventanita", "deli", "diner", "pizza", "pharmacy", "sneaker", "electronics", "bookshop", "bakery", "hotel"]
FRAME = ["f2f2ee", "e9e9e4", "3a3d40", "6b7072", "d8d6cd", "2b2f33"]

#             storey, ground, bay, window w, h, sill, features
STYLES = {
    "deco": dict(fh=3.05, gh=3.7, bay=2.9, w=1.55, h=1.4, sill=.85, wall=PASTEL, par=.9, frame="slider"),
    "apart": dict(fh=2.9, gh=3.0, bay=3.3, w=1.7, h=1.3, sill=.9, wall=PASTEL, par=.6, frame="slider"),
    "shop": dict(fh=3.3, gh=4.0, bay=3.6, w=1.7, h=1.5, sill=.9, wall=SHOP, par=1.0, frame="casement"),
    "condo": dict(fh=3.0, gh=5.0, bay=3.9, w=3.1, h=2.35, sill=.05, wall=CONDO, par=1.2, frame="slider3"),
    "glass": dict(fh=3.7, gh=6.0, bay=1.6, w=1.5, h=2.75, sill=.45, wall=["8f979b", "a9afb1", "7c868c", "c2c5c4"], par=1.6, frame="fixed"),
    "villa": dict(fh=3.3, gh=3.5, bay=3.7, w=2.0, h=1.9, sill=.35, wall=VILLA, par=.5, frame="casement"),
    "garage": dict(fh=3.05, gh=3.6, bay=6.0, w=5.4, h=1.5, sill=1.05, wall=["d9d5cb", "e6e2d8", "c9c6be"], par=1.0, frame="open"),
    "shed": dict(fh=6.0, gh=6.0, bay=9.0, w=4.2, h=4.4, sill=.0, wall=["c9cdcc", "dcdcd6", "b9c4c9", "e2dfd6"], par=.4, frame="roller"),
}


OWN = {}


def own(slug):
    """Building rules of a place, Runtime/places/<slug>/style.py, or None. Hooks, all optional: STYLES, classify(city, h) -> (family, style key) or None, finish(city, h),
    facade(city, m, h, w, lod, top, foot, seed) -> True when the place drew the wall itself, dress(city, m, h, w, rows, lod, rk, wc, top), shop_dress(city, m, h, w, row, lod, rk), roof(city, m, h, deck, lod), built(city, m, h, lod) when a house is finished, tile(city, m, i, j, lod). The family is one of the styles above or "masonry" (plain punched windows)."""
    if slug not in OWN:
        OWN[slug] = C.place_module(slug, "style")
    return OWN[slug]


class Wall:
    """Outer wall a -> b with the outside on the right. Points by (u along, v up, w outwards)."""

    def __init__(self, a, b, z0):
        self.a, self.b = np.asarray(a, float), np.asarray(b, float)
        self.L = float(np.hypot(*(self.b - self.a)))
        self.t = (self.b - self.a) / self.L
        self.n = np.array([self.t[1], -self.t[0]])
        self.z0 = z0

    def p(self, u, v, w=0.0):
        u, v, w = np.broadcast_arrays(np.asarray(u, float), np.asarray(v, float), np.asarray(w, float))
        return np.concatenate([self.a + self.t * u[..., None] + self.n * w[..., None], (self.z0 + v)[..., None]], -1)

    def rect(self, u0, u1, v0, v1, w=0.0):
        """Outward facing rectangles (k, 4, 3)."""
        return np.stack([self.p(u0, v0, w), self.p(u1, v0, w), self.p(u1, v1, w), self.p(u0, v1, w)], -2).reshape(-1, 4, 3)

    def box(self, m, mat, u0, u1, v0, v1, w0, w1, col, faces="flrtb", c0=None, scale=1.0):
        """Boxes in front of the wall. faces: f front, l left, r right, t top, b bottom, k back."""
        u0, u1, v0, v1, w0, w1 = [np.atleast_1d(np.asarray(x, float)) for x in np.broadcast_arrays(u0, u1, v0, v1, w0, w1)]
        P = self.p
        q = {"f": [(u0, v0, w1), (u1, v0, w1), (u1, v1, w1), (u0, v1, w1)], "l": [(u0, v0, w0), (u0, v0, w1), (u0, v1, w1), (u0, v1, w0)],
             "r": [(u1, v0, w1), (u1, v0, w0), (u1, v1, w0), (u1, v1, w1)], "t": [(u0, v1, w1), (u1, v1, w1), (u1, v1, w0), (u0, v1, w0)],
             "b": [(u0, v0, w0), (u1, v0, w0), (u1, v0, w1), (u0, v0, w1)], "k": [(u1, v0, w0), (u0, v0, w0), (u0, v1, w0), (u1, v1, w0)]}
        for f in faces:
            c = q[f]
            uv = np.stack([np.stack([(x[0] if f in "ftbk" else x[2]), (x[1] if f in "flrk" else x[2])], -1) for x in c], 1)
            m.quads(mat, np.stack([P(*x) for x in c], 1), uv=uv, col=col, c0=c0)


class House:
    pass


def clean(ring, tol=.12):
    """Footprint without tiny steps; nearly straight corners removed so that window bays run through."""
    p = Polygon(ring).buffer(0)
    p = max(polys(p), key=lambda q: q.area, default=None)
    if p is None or p.area < 8:
        return None
    p = p.simplify(tol)
    q = np.asarray(shapely.geometry.polygon.orient(p).exterior.coords)[:-1, :2]
    ch = True
    while ch and len(q) > 3:
        ch = False
        d = np.roll(q, -1, 0) - q
        L = np.hypot(*d.T)
        i = int(np.argmin(L))
        if L[i] < .35:
            q = np.delete(q, i, 0)
            ch = True
            continue
        t = d / L[:, None]
        k = np.roll(t, 1, 0)
        sn = np.abs(k[:, 0] * t[:, 1] - k[:, 1] * t[:, 0])
        i = int(np.argmin(sn))
        if sn[i] < .03 and (k[i] @ t[i]) > 0:
            q = np.delete(q, i, 0)
            ch = True
    p = Polygon(q)
    return p if p.is_valid and p.area > 8 else None


class City:
    """All houses of a district, classified, with neighbours known."""
    wall_class = Wall

    def __init__(self, ground):
        self.g, self.D = ground, ground.D
        P = ground.P
        seed = self.D["seed"]
        raw = [b for b in P.buildings if len(b["rings"][0]) > 3]
        if "open_ground" in self.D:                                  # places kept free of houses: those with their middle in there are left out
            q = [Polygon(p) for p in self.D["open_ground"]]
            raw = [b for b in raw if not any(p.contains(Polygon(b["rings"][0]).centroid) for p in q)]
        if "skyline" in self.D:                                      # [metres from the detail box, height]: farther away only what rises above the roofs is kept
            q, x = self.D["skyline"], self.D["detail_box"]
            raw = [b for b in raw if b["height"] >= q[1] or max(x[0] - b["rings"][0][0][0], b["rings"][0][0][0] - x[2], x[1] - b["rings"][0][0][1], b["rings"][0][0][1] - x[3]) < q[0]]
        parts = {}
        for b in raw:
            if b.get("part_of"):
                parts.setdefault(b["part_of"], []).append(b)
        items = []
        for b in raw:
            if b["has_parts"] and b["id"] in parts:
                a = Polygon(b["rings"][0]).buffer(0)
                u = unary_union([Polygon(q["rings"][0]).buffer(0) for q in parts[b["id"]]])
                if u.intersection(a).area > .55 * a.area:
                    continue
            items.append(b)
        items.sort(key=lambda b: (-b["height"], b["id"]))
        self.houses = []
        self.roofs = C.measured(self.D["slug"])[1]                  # laser scan: roof, parapet, volumes and plant by house (Runtime/data/lidar/roofs.py)
        dbox = box(*self.D["detail_box"])
        car = ground.car.buffer(.35)
        shapely.prepare(car)
        decks = ground.bridge_poly.buffer(.6)
        placed, geoms = [], []
        grid = {}
        zone = [Polygon(q) for q in self.D.get("commercial_zones", [])]      # every street in here has shops
        com = [(l.name, LineString(l.p)) for l in ground.links if l.kind != "service" and (l.name in self.D.get("commercial_streets", []) or any(z.contains(Point(l.at(l.length / 2))) for z in zone))]
        self.ctree = STRtree([c[1] for c in com])
        self.com = com
        streets = [LineString(l.p) for l in ground.links if l.kind != "service"]
        self.stree = STRtree(streets)
        self.streets = streets
        for b in items:
            p = clean(b["rings"][0])
            if p is None:
                continue
            near = dbox.contains(p)
            if near:
                if car.intersects(p):
                    p = max(polys(p.difference(car)), key=lambda q: q.area, default=None)
                    p = clean(list(p.exterior.coords)) if p is not None and p.area > 12 else None
                if p is not None and decks.intersects(p) and b["height"] > 3:
                    p = max(polys(p.difference(decks)), key=lambda q: q.area, default=None)
                    p = clean(list(p.exterior.coords)) if p is not None and p.area > 12 else None
                if p is None:
                    continue
            c = p.centroid
            cells = {(int(x // 60), int(y // 60)) for x in np.arange(p.bounds[0], p.bounds[2] + 60, 60) for y in np.arange(p.bounds[1], p.bounds[3] + 60, 60)}
            hit = {k for q in cells for k in grid.get(q, ())}
            bad = False
            for k in sorted(hit):
                o = self.houses[k]
                if o.poly.intersects(p) and not (b.get("min_height") or o.z_min):
                    i = o.poly.intersection(p).area
                    if i > .5 * p.area:
                        bad = True
                        break
                    if i > .05:                                  # the taller house was placed first and keeps its ground
                        q = max(polys(p.difference(o.poly.buffer(.14, join_style=2))), key=lambda q: q.area, default=None)
                        p = clean(list(q.exterior.coords)) if q is not None else None
                        if p is None:
                            bad = True
                            break
            if bad or p is None:
                continue
            h = House()
            h.id, h.poly, h.kind, h.src = b["id"], p, b["kind"], b["height_from"]
            h.data, h.part_of = b.get("extra") or {}, b.get("part_of")
            h.r = C.rng(seed, h.id, "house")
            h.near = near
            h.area = p.area
            h.z_min = b.get("min_height") or 0.0
            H = float(b["height"])
            if b["floors"] and b["height_from"] == "height":
                H = max(H, b["floors"] * 3.0)
            if b["height_from"] == "estimate":
                H = float(h.r.choice([4.2, 7.2, 7.4, 10.3], p=[.25, .4, .25, .1])) if h.area > 60 else 3.6
            h.H, h.floors = max(H, 2.8), b["floors"] if self.D.get("use_floors") else None
            h.scan = self.roofs.get(h.id) or {}
            if "roof" not in h.scan:
                h.scan = None
            q = np.asarray(p.exterior.coords)[:-1]
            zg = ground.H(q) if near else np.array(b["ground"])
            h.zg = zg
            h.base = min(float(np.max(zg)), float(np.min(zg)) + 1.0) + (.15 if near else 0)      # on uneven ground the uphill side stands in it
            h.foot = float(np.min(zg)) - 2.0                                       # 0.6 was too little: heights are known at the corners only, and the street falls between them (km 18.97: 66 m of wall 1 m in the air)
            h.c = np.array([c.x, c.y])
            if h.scan and h.scan["roof"] - h.base < 2.2 + h.z_min:   # lower than a door: not this house
                h.scan = None
            if h.scan:
                h.src = "scan"
                h.H = h.scan["roof"] - h.base + (0 if h.z_min else min(h.scan.get("par", .6), 1.5))
            elif self.roofs:
                h.src = "estimate"                                  # not in the scan, or not clear there: the map's height stands
            self.classify(h)
            k = len(self.houses)
            self.houses.append(h)
            for q in cells:
                grid.setdefault(q, []).append(k)
            self.volumes(h)
        self.tree = STRtree([h.poly for h in self.houses])

    def volumes(self, h):
        """Upper volumes of a house with steps or setbacks in the scan: houses of their own, id "<house>#1" ..., that stand on the roof below."""
        h.above = []
        for i, v in enumerate((h.scan or {}).get("vol", [])[1:], 1):
            p = Polygon(v["poly"]).buffer(0).intersection(h.poly)
            p = max(polys(p), key=lambda q: q.area, default=None)
            p = clean(list(p.buffer(-.02, join_style=2).exterior.coords)) if p is not None and p.area > 14 else None      # 2 cm back: never in the plane of the wall below
            if p is None or v["z"] - v["z0"] < 1.5:
                continue
            o = House()
            o.id, o.poly, o.kind, o.src, o.data, o.part_of = "%s#%d" % (h.id, i), p, h.kind, "scan", h.data, h.id
            o.r, o.near, o.area, o.zg, o.foot, o.c, o.floors, o.above = C.rng(self.D["seed"], h.id, "house"), h.near, p.area, h.zg, h.foot, h.c, None, []
            base = h.base - (h.z_min or 0)
            o.base, o.z_min, o.H = base, v["z0"] - base, v["z"] - base
            o.scan = {"roof": v["z"], **{k: h.scan[k] for k in ("par", "plant", "axis") if k in h.scan}}
            self.classify(o)
            if not hasattr(h, "seed"):
                h.seed = float(h.r.random())
            o.seed = h.seed
            for k in ("trim", "accent", "wall", "age"):
                setattr(o, k, getattr(h, k))
            if o.style == h.style:
                o.st, o.frame, o.glass = h.st, h.frame, h.glass
            h.above.append(o)
            self.houses.append(o)

    # ---------------------------------------------------------------- class
    def classify(self, h):
        g, r = self.g, h.r
        x, y = h.c
        urban = g.urban.contains(Point(h.c))
        paved = g.paved.contains(Point(h.c))
        city = "glass_zone" in self.D and C.region(self.D["glass_zone"]).contains(Point(h.c))
        i = self.ctree.nearest(h.poly) if len(self.com) else None
        h.street, d = (self.com[i][0], self.com[i][1].distance(h.poly)) if i is not None else (None, 1e9)
        h.on_shop_street = d < 17
        o = own(self.D["slug"])
        q = o.classify(self, h) if o and hasattr(o, "classify") else None
        if q:
            s = q[0]
        elif h.kind in ("roof", "shelter", "carport"):
            s = "canopy"
        elif h.kind == "parking":
            s = "garage"
        elif paved:
            s = "shed" if h.H < 25 else "condo"
        elif h.H > 26:
            s = "glass" if ((not urban or city) and r.random() < (.62 if h.area > 900 else .3)) else "condo"
        elif not urban:
            s = "villa" if x > -2100 and h.H < 14 else ("shop" if h.H < 16 else "condo")
        elif h.area < 45:
            s = "hut"
        elif h.on_shop_street and h.street in ("Ocean Drive", "Collins Avenue") and h.H < 24:
            s = "deco"
        elif h.on_shop_street:
            s = "shop" if h.H < 20 else "condo"
        elif city and h.H < 17:
            s = "shop" if r.random() < .6 else "apart"
        elif h.H < 17:
            s = "apart" if r.random() < .62 else "deco"
        else:
            s = "condo"
        h.style = s
        if q:
            q = dict(o.STYLES[q[1]])
        else:
            q = STYLES.get(s if s in STYLES else "apart")
            q = dict(q)                                              # no two houses share the same window
            if s in ("deco", "apart", "shop", "villa", "hut", "condo"):
                q["bay"] *= r.uniform(.88, 1.22)
                q["w"] *= r.uniform(.72, 1.28)
                q["h"] *= r.uniform(.9, 1.18) if s != "condo" else 1
                if s != "condo":
                    q["sill"] = float(np.clip(2.28 - q["h"] + r.uniform(-.1, .05), .55, 1.15))      # heads line up at door height
                    q["frame"] = str(r.choice(["slider", "casement", "slider3", "sash"], p=[.4, .2, .18, .22]))
        h.st = q
        w = S(q["wall"][int(r.integers(len(q["wall"])))])
        h.wall = np.clip(w * r.uniform(.86, .98), 0, .86)
        h.trim = np.clip(S("f6f5f0") * r.uniform(.85, .97), 0, .86) if r.random() < .75 else h.wall * .8
        h.accent = S(ACCENT[int(r.integers(len(ACCENT)))])
        h.frame = S(FRAME[int(r.integers(len(FRAME)))]) if s != "glass" else S(["3b4146", "8b9196", "23282c"][int(r.integers(3))])
        h.age = float(r.uniform(*q["age"])) if "age" in q else float(r.uniform(.15, 1.0)) if s not in ("glass", "condo") else float(r.uniform(.05, .45))
        h.glass = float(r.integers(0, 4)) if s == "glass" else 0.0
        par = q["par"] * r.uniform(.8, 1.25)
        h.pitched = r.random() < q["pitched"] if "pitched" in q else s == "villa" and r.random() < .6 or s == "apart" and h.area < 260 and h.H < 8 and r.random() < .3
        if h.pitched:
            par = 0
        if h.scan:                                                # measured: slope or parapet as seen, wall height so that the roof lies where the scan has it
            h.pitched = "pitch" in h.scan and not h.z_min
            par = 0.0 if h.pitched else max(.18, h.scan["par"]) if "par" in h.scan else min(par or .3, .6)
        h.par = par
        body = max(2.6, h.H - par - (1.4 if h.pitched else 0)) if not h.scan or h.z_min else max(2.2, h.scan["roof"] - h.base)
        gh = min(q["gh"], body) if body > q["gh"] + 2.4 else (body if body < 5.2 or s == "shed" else body / 2)
        n = max(0, int(round((body - gh) / q["fh"])))
        if h.floors and h.floors > 1 and 2.6 < (body - gh) / (h.floors - 1) < 5.2:      # storeys counted by the survey
            n = h.floors - 1
        if n:
            h.fh = (body - gh) / n
            if h.fh < 2.65:                                      # low storeys: take the height from the ground floor, else drop one
                gh2 = body - 2.7 * n
                if gh2 >= 2.7:
                    gh, h.fh = gh2, 2.7
                elif n > 1:
                    n -= 1
                    h.fh = (body - gh) / n
                else:
                    n, gh, h.fh = 0, body, q["fh"]
            elif h.fh > 4.4 and n:                               # one more storey fits better than one very high one
                if (body - gh) / (n + 1) >= 2.65:
                    n += 1
                else:
                    gh = body - 3.4 * n
                h.fh = (body - gh) / n
        else:
            gh, h.fh = body, q["fh"]
        h.gh, h.n = gh, n                                         # n = floors above the ground floor
        h.roof_z = h.base + gh + n * h.fh
        if h.z_min:
            h.gh, h.n = 0.0, max(1, int(round((h.H - h.z_min) / q["fh"])))
            if h.scan:                                            # storeys of a believable height
                while h.n > 1 and (h.H - h.z_min) / h.n < 2.6:
                    h.n -= 1
                while (h.H - h.z_min) / h.n > 5.0:
                    h.n += 1
            h.fh = (h.H - h.z_min) / h.n
            low = h.H - h.z_min < (2.55 if h.scan else 2.3)                             # a ledge or a roof edge, not a storey: no windows
            rise = h.H - h.z_min
            if low:
                h.n = 0
            h.base += h.z_min
            h.foot = h.base
            h.roof_z = h.base + rise
        if o and hasattr(o, "finish"):
            o.finish(self, h)

    # ---------------------------------------------------------------- walls
    def walls(self, h):
        """Walls with: hide (height up to which a neighbour stands against it), front (faces a street), shop (faces a shopping street)."""
        q = np.asarray(h.poly.exterior.coords)[:-1]
        out = []
        near = [self.houses[i] for i in self.tree.query(h.poly.buffer(1.6)) if self.houses[i] is not h] if h.near else []
        for k, (a, b) in enumerate(zip(q, np.roll(q, -1, 0))):
            w = Wall(a, b, h.base)
            w.k = k
            if w.L < .05:
                continue
            w.hide = 0.0
            probes = [w.a + w.t * w.L * f + w.n * d for f in (.12, .5, .88) for d in (.12, 1.3)]
            for o in near:
                if o.z_min > h.z_min + 2:                         # it hangs over this wall, it does not stand against it
                    continue
                hits = sum(o.poly.contains(Point(p)) for p in probes)
                if hits >= 3 and o.roof_z - h.base > .05:       # an upper volume stands on the roof beside it, to the rounding error: that hides nothing
                    w.hide = max(w.hide, o.roof_z - h.base)
                    w.gapless = True
            m = w.a + w.t * w.L / 2
            w.front = w.shop = False
            if h.near and w.hide <= 0 and w.L > 3:
                ray = LineString([m + w.n * .3, m + w.n * self.D.get("front_reach", 24)])
                k = self.stree.query(ray, predicate="intersects")
                if len(k):
                    s = min(self.streets[i].intersection(ray).distance(Point(m)) for i in k)
                    blk = [o for o in (self.houses[i] for i in self.tree.query(LineString([m + w.n * .3, m + w.n * max(s - 1, .5)]))) if o is not h and (h.part_of or "") != o.id and o.poly.intersects(LineString([m + w.n * .3, m + w.n * max(s - 1, .5)]))]
                    if not blk:
                        w.front = True
                        c = self.ctree.query(ray, predicate="intersects")
                        w.shop = len(c) > 0
                        w.sname = self.com[c[0]][0] if len(c) else None
            if h.st.get("faces"):                                     # a place may know better which sides face its streets
                own(self.D["slug"]).faces(self, h, w)
            elif w.front and not w.shop and hasattr(own(self.D["slug"]), "shop_side"):      # a street the map does not call a shopping street can still have shops
                own(self.D["slug"]).shop_side(self, h, w)
            out.append(w)
        return out

    # ---------------------------------------------------------------- one house
    def build(self, h, lod):
        m = C.Mesh()
        seen = None if getattr(self, "seen", None) is None else self.seen.get(h.id, {})      # visibility list (wg_seen.py); None: a place without one, everything in full
        if h.style == "canopy":
            if seen is None or seen:
                self.canopy(m, h, lod)
            return m
        W = self.walls(h)
        n = len(h.poly.exterior.coords) - 1
        for w in W:
            d = lod if seen is None else self.detail(seen, w.k, n, lod)
            if d is None:                                         # never seen: closed, so that shadows are right and no hole can show
                w.hide, w.front, w.shop = 0.0, False, False
                self.facade(m, h, w, 9)
            else:
                self.facade(m, h, w, d)
                if w.hide > 0:                                    # what a neighbour hides is closed all the same: he may cover half of it, be lower than the map says, stand as a hand-finished front, or not be built at this level
                    lo, foot = min(w.hide - 2.5, h.roof_z - h.base + (h.par if not h.pitched else 0) - .2), h.foot - h.base
                    if lo > foot:
                        mat = h.st.get("mat") or {"shed": "corrugated", "garage": "concrete"}.get(h.style, "wall")
                        m.quads(mat, w.rect(np.zeros(1), np.full(1, w.L), np.full(1, foot), np.full(1, lo), 0.0), uv=np.array([[[0, foot], [w.L, foot], [w.L, lo], [0, lo]]]), col=np.array([*h.wall, .25 + .7 * h.age]),
                                c0=(getattr(h, "seed", .5) * 97, h.base, 0, 0), uv2=(h.roof_z - h.base, w.L if mat == "wall" else 0.0))
        if h.pitched and (seen is None or seen):
            self.hip(m, h, lod)
        else:
            self.flat_roof(m, h, lod if seen is None or "roof" in seen or "top" in seen else 2)
        o = own(self.D["slug"])
        if o and hasattr(o, "built"):
            o.built(self, m, h, lod)
        return m

    @staticmethod
    def detail(seen, k, n, lod):
        """Level at which side k of a house with n sides is built in a tile of level `lod`, by its share of the picture and its nearest distance; None = never seen."""
        r = seen.get(str(k))
        if r is None:
            side = [seen.get(str((k + d) % n)) for d in (-1, 1)]
            return max(lod, 1) if any(q and q[0] >= 100 for q in side) else None      # round the corner from a prominent side: balconies and ledges show in profile
        if r[2] > 700 or r[0] < 10:                               # beyond level 1, or under 0.01 % of the picture
            return max(lod, 2)
        if r[2] > 190 or r[0] < 40:
            return max(lod, 1)
        return lod

    def grid(self, h, w):
        """Openings of one wall: rows of (floor, v0, v1, cells, cw, half width, kind). Used unchanged by all levels."""
        q = h.st
        L = w.L
        rows = []
        n = int((L - .5) // q["bay"]) if L >= 1.9 else 0
        if h.style == "glass":
            n = max(1, int(round(L / q["bay"])))
        if n < 1 and L > 2.4:
            n = 1
        if n < 1:
            return rows
        cw = (L - .5) / n if h.style != "glass" else L / n
        off = .25 if h.style != "glass" else 0.0
        back = not w.front and h.near
        ww = min(q["w"] * (1 if not back else .82), cw - .3) if h.style not in ("glass", "condo", "garage") else (cw - (.1 if h.style == "glass" else .55 if h.style == "garage" else .7))
        for f in range(h.n + 1):
            v0 = 0.0 if f == 0 else h.gh + (f - 1) * h.fh
            fh = h.gh if f == 0 else h.fh
            if fh <= 0 or v0 + .6 * fh < w.hide:
                continue
            kind, a, b, hw, nn, cc = q["frame"], q["sill"], q["sill"] + q["h"], ww / 2, n, cw
            if f == 0 and h.gh > 0:
                shop = (w.shop and h.st.get("shops", h.style in ("shop", "deco", "condo")) and fh > 2.9)
                if shop:
                    kind = "shopfront" if (h.style != "deco" or w.sname != "Ocean Drive") else "lobby"
                    nn = max(1, int(round((L - .6) / 3.4)))
                    cc = (L - .5) / nn
                    a, b, hw = .0, min(fh - .75, 3.0), (cc - .45) / 2
                    if kind == "lobby":
                        b, hw = min(fh - .7, 2.75), min(cc - .8, 2.5) / 2
                elif h.style in ("condo", "glass"):
                    kind, a, b = "lobby", .1, fh - .7
                elif h.style == "shed":
                    kind, a, b = "roller", 0.0, min(4.4, fh - 1)
                elif h.style == "garage":
                    a, b = 1.0, fh - .7
                else:
                    a, b = min(a + (fh - h.fh) * .3, fh * .4), min(a + q["h"], fh - .45)
            b = min(b, fh - .22)
            if b - a < .5 or hw < .25:
                continue
            rows.append((f, v0 + a, v0 + b, nn, cc, hw, kind, v0, fh))
        w.off = off
        return rows

    def facade(self, m, h, w, lod):
        q, L = h.st, w.L
        top = h.roof_z - h.base + (h.par if not h.pitched else 0)
        foot = h.foot - h.base
        wc = np.array([*h.wall, .25 + .7 * h.age])
        seed = float(h.r.random()) if not hasattr(h, "seed") else h.seed
        h.seed = seed
        o = own(self.D["slug"])
        if lod < 9 and o and hasattr(o, "facade") and o.facade(self, m, h, w, lod, top, foot, seed):
            return
        wmat = h.st.get("mat") or {"shed": "corrugated", "garage": "concrete"}.get(h.style, "wall")
        uvs = lambda k: k[..., :]
        rows = self.grid(h, w) if lod < 9 else []
        lo = max(foot, min(w.hide - 2.5, top - .2)) if w.hide > 0 else foot
        rk = C.rng(self.D["seed"], h.id, round(float(w.a[0]), 1), round(float(w.a[1]), 1))

        def wallq(u0, u1, v0, v1, d=0.0, ledge=0.0):
            u0, u1, v0, v1 = [np.atleast_1d(np.asarray(x, float)) for x in np.broadcast_arrays(u0, u1, v0, v1)]
            k = (u1 - u0 > 1e-4) & (v1 - v0 > 1e-4)
            if k.any():
                u0, u1, v0, v1 = u0[k], u1[k], v0[k], v1[k]
                uv = np.stack([np.stack(x, -1) for x in ((u0, v0), (u1, v0), (u1, v1), (u0, v1))], 1)
                # UV2.y is the wall length (corner wear). CUSTOM0.z is the sill above this quad. Both stay 0 on any other material, and 0 meant "not set" on every older mesh.
                span = L if wmat == "wall" else 0.0
                le = np.broadcast_to(np.asarray(ledge if wmat == "wall" else 0.0, float), k.shape)[k]
                m.quads(wmat, w.rect(u0, u1, v0, v1, d), uv=uv, col=wc, c0=np.c_[0 * le + seed * 97, 0 * le + h.base, le, 0 * le], uv2=(top, span))
        limit = self.D.get("real_openings_to", 1e9)               # tall cities: real openings only near the street, the shader's windows above
        v, e = lo, None
        i = -1
        while i + 1 < len(rows):
            i += 1
            f, a, b, n, cw, hw, kind, v0, fh = rows[i]
            if lod >= 1 or v0 + h.z_min > limit or (limit < 1e9 and not w.front and self.D.get("flat_sides", True)):  # flat: the shader draws the windows on the same grid
                if e is not None:
                    wallq(e[:-1], e[1:], v, max(v0, v))
                    e = None
                else:
                    wallq(0, L, v, max(v0, v))
                s0 = max(v0, lo)
                kd = {"shopfront": 2., "lobby": 2., "roller": 3., "open": 4.}.get(kind, 1. if h.style != "glass" else 5.)
                u0, u1 = w.off, L - w.off
                wallq(0, u0, s0, v0 + fh)
                wallq(u1, L, s0, v0 + fh)
                t0 = (s0 - v0) / fh
                k = 1
                while limit < 1e9 and i + 1 < len(rows) and rows[i + 1][3] == n and rows[i + 1][6] == kind and abs(rows[i + 1][8] - fh) < 1e-6 and abs(rows[i + 1][1] - rows[i + 1][7] - a + v0) < 1e-6:
                    i, k = i + 1, k + 1                           # equal floors in one piece: the shader counts them
                if k > 1:
                    wallq(0, u0, v0 + fh, v0 + k * fh)
                    wallq(u1, L, v0 + fh, v0 + k * fh)
                crown = top - v0 + f * fh                             # the coping in the shader's own metres (floors times height): water marks hang from it, the same as on the near wall
                hang = round(crown * 10) * 100 if "far" not in h.st and crown < 40 and h.style != "glass" else 0
                m.quads(h.st.get("far", "facade"), w.rect(u0, u1, s0, v0 + k * fh), uv=np.array([[[0, f + t0], [n, f + t0], [n, f + k], [0, f + k]]], float), uv2=(2 * hw / cw, (b - a) / fh), col=wc,
                        c0=((a - v0) / fh, kd + (h.glass * .1), hang + math.floor(seed * 97) + round(rk.random() * .99, 2), cw + math.floor(fh * 10) * 100))
                v = v0 + k * fh
            else:
                sill = float(a)
                a = max(a, lo)
                c = w.off + cw * (np.arange(n) + .5)
                e = np.r_[0, np.sort(np.r_[c - hw, c + hw]), L]
                wallq(e[:-1], e[1:], v, a, ledge=np.where(np.arange(len(e) - 1) % 2 == 1, sill if a <= sill + 1e-3 else 0.0, 0.0))   # only under a window, and only when this top is the real sill
                wallq(e[:-1:2], e[1::2], a, b)
                v = b
                self.openings(m, h, w, c, hw, a, b, kind, f, v0, fh, rk, wc, wmat)
        if e is None:
            wallq(0, L, v, top)
        else:
            wallq(e[:-1], e[1:], v, top)
        if lod < 9:
            self.dress(m, h, w, rows, lod, C.rng(self.D["seed"], h.id, "dress", round(float(w.a[0]), 1), round(float(w.a[1]), 1)), wc, top)      # its own numbers: the windows of each level use up a different many, and signs would change with distance
        if lod == 0 and wmat in ("wall", "concrete"):
            wg_grime.wall(self, m, h, w, rows, top)               # leaks, rust, peeled paint

    def tenants(self, h, w, n):
        """Shops behind a shopfront of n bays: (first bay, bays, room, colour, awning, sign). One to three bays each."""
        r = C.rng(self.D["seed"], h.id, "tenant", round(float(w.a[0]), 1), round(float(w.a[1]), 1))
        sea = getattr(w, "sname", None) == "Ocean Drive"
        p = np.array([.12, .10, .08, .12, .10, .08, .09, .08, .06, .07, .10, .0]) if not sea else np.array([.12, .16, .08, .02, .30, .08, .0, .0, .0, .0, .08, .16])
        out, i = [], 0
        while i < n:
            k = min(int(r.integers(1, 4)), n - i)
            c = S(CANVAS[int(r.integers(len(CANVAS)))]) * r.uniform(.8, 1.1)
            out.append((i, k, int(r.choice(12, p=p / p.sum())), c, r.random() < (.8 if sea else .5), r.random() < .7, int(r.integers(32)), float(r.uniform(1.0, 1.7)), r.random() < .3))
            i += k
        return out

    # ---------------------------------------------------------------- openings
    def openings(self, m, h, w, c, hw, a, b, kind, f, v0, fh, rk, wc, wmat):
        n = len(c)
        d = h.st.get("reveal") or {"glass": .04, "condo": .12, "garage": .35, "shed": .15}.get(h.style, .17)
        if kind in ("shopfront", "lobby"):
            d = .22
        u0, u1 = c - hw, c + hw
        P = w.p
        o = np.ones(n)
        A, Bv = a * o, b * o
        rv = np.array([*(h.trim if kind != "roller" else h.wall), wc[3] * .7])
        # reveals: left, right, head, sill
        for q in ([P(u0, A, 0 * o), P(u0, A, -d * o), P(u0, Bv, -d * o), P(u0, Bv, 0 * o)], [P(u1, A, -d * o), P(u1, A, 0 * o), P(u1, Bv, 0 * o), P(u1, Bv, -d * o)],
                  [P(u0, Bv, -d * o), P(u1, Bv, -d * o), P(u1, Bv, 0 * o), P(u0, Bv, 0 * o)], [P(u0, A, 0 * o), P(u1, A, 0 * o), P(u1, A, -d * o), P(u0, A, -d * o)]):
            m.quads(wmat, np.stack(q, 1), uv=np.array([[0, 0], [d, 0], [d, 1], [0, 1]]), col=rv, c0=(h.seed * 97, h.base, 0, 0), uv2=(b + 9, 0))
        if kind == "open":                                        # parking deck: dark inside, rail below is the wall itself
            m.quads("deck_inside", w.rect(u0, u1, A, Bv, -d), uv=np.array([[0, 0], [1, 0], [1, 1], [0, 1]]) * [2 * hw, b - a], uv2=(2 * hw, b - a), c0=(rk.random() * 9, 0, 14, 0))
            return
        if kind == "roller":
            m.quads("roller", w.rect(u0, u1, A, Bv, -d), uv=np.array([[0, 0], [1, 0], [1, 1], [0, 1]]) * [2 * hw, b - a], col=S(["b8bcbc", "8a9aa3", "d6d4cc"][int(rk.integers(3))]))
            return
        o = own(self.D["slug"])
        if kind == "shopfront" and o and hasattr(o, "shop_open") and o.shop_open(self, m, h, w, c, hw, a, b, v0, fh):      # the place fills its shop fronts itself (Runtime/venue/fronts.py)
            return
        fr = np.array([*h.frame, .3])
        fw = {"glass": .05, "condo": .055}.get(h.style, .06)
        zf = -d + .045
        W = 2 * hw
        ht = b - a
        bars_v, bars_h = [], []                                   # positions as offsets from the left edge / from the sill
        if kind == "slider":
            bars_v = [W / 2]
        elif kind == "hung":                                      # sash window: meeting rail in the middle
            bars_h = [ht * .5]
        elif kind == "slider3":
            bars_v = [W / 3, 2 * W / 3] if W > 2.6 else [W / 2]
        elif kind == "sash":
            bars_h = [ht * .5]
        elif kind == "casement":
            bars_v = [W / 2]
            bars_h = [ht * .68]
        elif kind == "shopfront":
            k = max(2, int(round(W / 1.35)))
            bars_v = [W * i / k for i in range(1, k)]
            bars_h = [2.25] if ht > 2.6 else []
        elif kind == "lobby":
            k = max(2, int(round(W / 1.15)))
            bars_v = [W * i / k for i in range(1, k)]
            bars_h = [2.3] if ht > 2.7 else []
        T = lambda x0, x1, y0, y1, z=zf, mat="trim", col=fr, faces="flrtb": w.box(m, mat, x0, x1, y0, y1, -d, z, col, faces)
        T(u0, u0 + fw, A, Bv, faces="fr")
        T(u1 - fw, u1, A, Bv, faces="fl")
        T(u0 + fw, u1 - fw, A, A + fw, faces="ft")
        T(u0 + fw, u1 - fw, Bv - fw, Bv, faces="fb")
        for x in bars_v:
            T(u0 + x - fw * .45, u0 + x + fw * .45, A + fw, Bv - fw, z=zf - .012, faces="flr")
        for y in bars_h:
            T(u0 + fw, u1 - fw, A + y - fw * .45, A + y + fw * .45, z=zf - .016, faces="ftb")
        # pane: uv metres from the lower left corner of the room, room size in uv2
        shop = kind in ("shopfront", "lobby")
        side = .3 if shop else .7
        sill = a - v0
        sd = rk.random(n)
        k = 1.0 if not shop else (2.0 if kind == "shopfront" else 3.0)
        if h.style == "glass":
            k = 4.0 + h.glass * .1
        depth = {1.0: 4.2, 2.0: 6.0, 3.0: 7.0}.get(k, 8.0)
        uv = np.array([[side, sill], [side + W, sill], [side + W, sill + ht], [side, sill + ht]])
        cur = np.array([S(["e9e4d8", "f2f0ea", "cdc4b2", "b9c0c2", "ded2bf"][int(i)]) for i in rk.integers(0, 5, n)])
        uv, uv2, c0 = np.tile(uv, (n, 1, 1)), np.tile([W + 2 * side, fh - .3], (n, 1)).astype(float), np.c_[np.floor(sd * 997), np.full(n, k), np.full(n, depth), rk.random(n)]
        if shop:                                                 # one room runs through all bays of a tenant
            cw = (c[1] - c[0]) if n > 1 else W + .4
            for i0, nb, room, *_ in (self.tenants(h, w, n) if kind == "shopfront" else [(i, min(3, n - i), 11) for i in range(0, n, 3)]):
                for q in range(i0, i0 + nb):
                    uv[q, :, 0] += (q - i0) * cw
                    uv2[q, 0] = nb * cw - (cw - W) + 2 * side
                    c0[q, 0] = room
        m.quads("pane", w.rect(u0, u1, A, Bv, -d + .012), uv=uv.reshape(-1, 2) if False else uv, uv2=uv2, col=np.c_[cur, rk.random(n)], c0=c0)
        if h.style in ("apart", "deco", "shop") and not shop and not w.shop and h.seed > .35:      # air conditioners hang out of some windows
            q = np.nonzero(rk.random(n) < .13)[0]
            if len(q):
                x = u0[q] + W * .27
                g = np.array([*S("cfcdc4") * .9, .5])
                w.coolers = getattr(w, "coolers", []) + [(float(c), a) for c in x]
                w.box(m, "roof_unit", x - .3, x + .3, A[q] + .02, A[q] + .42, -d, .28, g, "flrtb")
        if kind == "shopfront":                                   # stall riser and a door in every second bay
            i = np.arange(n) % 2 == 0
            if i.any():
                T(u0[i] + fw, u1[i] - fw, A[i], A[i] + .42, z=zf - .01, faces="ft", col=np.array([*h.accent * .7, .4]))
        elif not shop and h.style not in ("glass", "condo"):      # sill stone
            w.box(m, "wall", u0 - .06, u1 + .06, A - .07, A, 0, .06, rv, "flrtb", c0=(h.seed * 97, h.base, 0, 0))

    # ---------------------------------------------------------------- dressing
    def dress(self, m, h, w, rows, lod, rk, wc, top):
        L = w.L
        tc = np.array([*h.trim, wc[3] * .8])
        ac = np.array([*h.accent, wc[3] * .8])
        up = [r for r in rows if r[0] > 0]
        s = h.style
        vis = w.hide <= 0
        if lod <= 1 and s == "deco" and vis and w.front:
            if up:
                k = int(h.seed * 3)
                for f, a, b, n, cw, hw, kind, v0, fh in up:
                    c = w.off + cw * (np.arange(n) + .5)
                    if k == 0:                                    # one long eyebrow per floor
                        w.box(m, "wall", .25, L - .25, b + .1, b + .22, 0, .55, tc)
                    elif k == 1:                                  # grouped
                        g0 = c[::2] - hw - .2
                        g1 = np.minimum(c[::2] + cw + hw + .2, L - .1)
                        w.box(m, "wall", g0, g1, b + .1, b + .21, 0, .5, tc)
                    else:
                        w.box(m, "wall", c - hw - .18, c + hw + .18, b + .1, b + .2, 0, .42, tc)
            for i in range(3):                                    # speed lines below the parapet
                w.box(m, "wall", 0, L, top - .28 - i * .2, top - .2 - i * .2, 0, .045, ac if i % 2 else tc, "ftb")
            if L > 9 and w is max((x for x in [w]), key=lambda x: x.L):
                self.fin(m, h, w, top, tc, ac, lod, rk)
        if lod <= 1 and s in ("apart", "shop") and vis and h.par:
            w.box(m, "wall", 0, L, top - .22, top - .02, 0, .1 if s == "apart" else .22, tc, "ftb")
            if s == "shop" and w.front and h.n:
                w.box(m, "wall", 0, L, h.gh - .32, h.gh - .08, 0, .14, tc, "ftb")
        if lod <= 1 and s == "apart" and up and w.front and h.seed < .55:   # eyebrows of the plain blocks
            for f, a, b, n, cw, hw, kind, v0, fh in up:
                c = w.off + cw * (np.arange(n) + .5)
                w.box(m, "wall", c - hw - .15, c + hw + .15, b + .08, b + .17, 0, .4, tc)
        if s == "condo" and up and L > 6 and lod <= 2 and (w.front or L > 14):
            self.balconies(m, h, w, up, lod, rk, tc)
        if s == "garage" and lod <= 1:
            for f, a, b, n, cw, hw, kind, v0, fh in rows:
                w.box(m, "concrete", 0, L, v0 + .0, a, .0, .12, np.array([*h.wall, .5]), "ftb")
        if w.shop and rows and rows[0][0] == 0 and rows[0][6] == "shopfront" and lod <= 1:
            self.shop_dress(m, h, w, rows[0], lod, rk)
        o = own(self.D["slug"])
        if o and hasattr(o, "dress"):
            o.dress(self, m, h, w, rows, lod, rk, wc, top)

    def fin(self, m, h, w, top, tc, ac, lod, rk):
        """Central pylon of an Art Deco front: stepped parapet and vertical fins."""
        c, L = w.L / 2, w.L
        k = int(rk.integers(4))
        if k != 1 or rk.random() < .5:
            ac = tc
        hh = float(rk.uniform(1.0, 2.6))
        wc = np.array([*h.wall, .4])
        if k == 3 and L < 14:
            return
        for i, (hw, up) in enumerate(((2.6, .55), (1.7, 1.0))):
            w.box(m, "wall", c - hw, c + hw, top - .02, top + hh * up, -.28, .0 + .012 * i, wc, "flrtk")
        n = 3 if k != 1 else 1
        fw = .22 if n == 3 else .9
        off = (np.arange(n) - (n - 1) / 2) * .62
        z0 = h.gh + .25
        w.box(m, "wall", c + off - fw / 2, c + off + fw / 2, z0, top + hh * (1.12 if n == 1 else 1.05), -.05, .38, ac if k != 2 else tc, "flrtb")
        if w.shop and top > 7 and rk.random() < .6:              # blade sign, lettering turned upwards
            hs = min(top + hh - z0 - 1.0, 6.0)
            D = hs / 6
            u, z1 = c + off[-1] + fw / 2 + .3, z0 + .5
            w.box(m, "trim", u - .09, u + .09, z1, z1 + hs, .3, .3 + D, np.array([*S("3a3d40"), .4]), "flrtbk")
            q = int(rk.integers(32))
            x, y = q % 4, q // 4
            P = w.p
            for s, e in ((1, .094), (-1, -.094)):
                g = [P(u + e, z1, .3), P(u + e, z1, .3 + D), P(u + e, z1 + hs, .3 + D), P(u + e, z1 + hs, .3)]
                uv = np.array([[x, y], [x, y + 1], [x + 1, y + 1], [x + 1, y]]) / [4, 8] if s < 0 else np.array([[x, y + 1], [x, y], [x + 1, y], [x + 1, y + 1]]) / [4, 8]
                if s > 0:
                    g, uv = g[::-1], uv[::-1]
                m.quads("sign", np.stack(g)[None], uv=uv[None], c0=(q, 0, 0, 0))

    def balconies(self, m, h, w, up, lod, rk, tc):
        L = w.L
        k = int(h.seed * 4)
        D = 1.5
        f0 = np.array([r[7] for r in up])
        n, cw = up[0][3], up[0][4]
        if k in (0, 1):                                           # full-length slabs
            u0, u1 = np.array([.2]), np.array([L - .2])
        else:                                                     # pairs of bays
            i = np.arange(0, n - 1, 3)
            u0, u1 = w.off + i * cw + .1, w.off + np.minimum(i + 2, n) * cw - .1
        U0, F = np.meshgrid(u0, f0)
        U1, _ = np.meshgrid(u1, f0)
        U0, U1, F = U0.ravel(), U1.ravel(), F.ravel()
        w.box(m, "wall", U0, U1, F - .2, F, 0, D, tc, "flrtb")
        if lod == 2:
            return
        if k == 1:                                                # solid parapet
            w.box(m, "wall", U0, U1, F, F + 1.0, D - .12, D, np.array([*h.wall, tc[3]]), "flrtk")
            return
        gc = np.array([.62, .74, .74, .5])
        for a, b, d0, d1 in ((U0, U1, D - .03, D - .015),):
            w.box(m, "rail_glass", a, b, F + .08, F + 1.02, d0, d1, gc, "f")
        w.box(m, "rail_glass", U0, U0 + .015, F + .08, F + 1.02, 0, D - .03, gc, "l")
        w.box(m, "rail_glass", U1 - .015, U1, F + .08, F + 1.02, 0, D - .03, gc, "r")
        if lod == 0:
            t = np.array([*S("d5d8d8"), .3])
            w.box(m, "trim", U0, U1, F + 1.02, F + 1.07, D - .05, D, t, "ftk")
            for a, b, z in zip(U0, U1, F):
                x = np.arange(a, b + .01, max((b - a) / max(1, round((b - a) / 1.6)), .5))
                w.box(m, "trim", x - .02, x + .02, z, z + 1.02, D - .05, D - .01, t, "flr")

    def shop_dress(self, m, h, w, row, lod, rk):
        o = own(self.D["slug"])
        if o and hasattr(o, "shop_dress"):                        # the place dresses its own shops: awnings, signs, shutters
            return o.shop_dress(self, m, h, w, row, lod, rk)
        self.shop_dress_plain(m, h, w, row, lod, rk)

    def shop_dress_plain(self, m, h, w, row, lod, rk):
        f, a, b, n, cw, hw, kind, v0, fh = row
        c = w.off + cw * (np.arange(n) + .5)
        for i, k, room, col, awn, sig, name, D, stripe in self.tenants(h, w, n):
            u0, u1 = c[i] - hw, c[i + k - 1] + hw
            P = w.p
            if awn:                                               # canvas awning
                H0, H1 = b - .25, b + .5
                q = np.stack([P(u0, H0, D), P(u1, H0, D), P(u1, H1, .02), P(u0, H1, .02)])[None]
                uv = np.array([[0, 0], [u1 - u0, 0], [u1 - u0, 1], [0, 1]])
                sc = np.array([*col, float(stripe)])
                m.quads("awning", q, uv=uv, col=sc)
                m.quads("awning", np.stack([P(u0, H0 - .24, D), P(u1, H0 - .24, D), P(u1, H0, D), P(u0, H0, D)])[None], uv=uv * [1, .24], col=sc)
                for u, s in ((u0, 1), (u1, -1)):
                    t = np.stack([P(u, H0, D), P(u, H1, .02), P(u, H0, .02)])
                    m.add("awning", t, [[0, 1, 2]] if s < 0 else [[0, 2, 1]], uv=[[0, 0], [1, 1], [1, 0]], col=sc)
            room_up = v0 + fh - b
            if sig and room_up > .45:                             # sign board with an invented name from the atlas
                sh = min((u1 - u0) * .8 / 6, room_up - .14, .62)
                z = b + (.55 if awn else .1)
                sh = min(sh, v0 + fh - z - .03)
                if sh > .2:
                    m0 = (u0 + u1) / 2
                    w.box(m, "trim", m0 - sh * 3, m0 + sh * 3, z, z + sh, 0, .09, np.array([*col * .5, .4]), "lrtb")
                    self.sign(m, w, m0 - sh * 3, m0 + sh * 3, z, z + sh, .092, name)
        if getattr(w, "sname", None) == "Ocean Drive" or h.seed < .18:
            self.terrace(m, h, w, lod)

    def terrace(self, m, h, w, lod, spans=None):
        """Tables, chairs and umbrellas on the pavement in front of a restaurant. A walking line and the furniture of rt/streets stay free.
        spans: [(from, to, umbrella colour or None = an awning hangs there, tables stand under it)] along the wall; without it the whole front."""
        r = C.rng(self.D["seed"], h.id, "terrace", round(float(w.a[0]), 1))
        if not hasattr(self, "near_road"):
            self.near_road = C.Local(self.g.car)
        car, fur = self.near_road, getattr(self, "furniture", None)
        col = S(CANVAS[int(r.integers(len(CANVAS)))]) if r.random() < .5 else S("f2efe6") * .9
        for x, end, own_col in spans or [(1.6, w.L - 1.4, col)]:
            while x < end:
                step = r.uniform(2.6, 3.1) if own_col is not None else r.uniform(1.75, 2.1)
                if r.random() < .1:
                    x += step
                    continue
                o = w.a + w.t * x + w.n * ((2.25 if own_col is not None else 1.05) + r.uniform(-.1, .1))
                z = float(self.g.H(o)) + float(self.g.kerb_h(o[None])[0])
                if car.distance(Point(o)) > 3.0 and not (fur is not None and len(fur.query_ball_point(o, 1.7))) and all(self.houses[i].poly.distance(Point(o)) > (1.2 if own_col is not None else .8) for i in self.tree.query(Point(o).buffer(1.3))):
                    self.table(m, o, z, r, col if own_col is None else own_col, lod, own_col is not None)
                x += step

    def table(self, m, o, z, r, col, lod, umbrella=True):
        a = r.uniform(0, math.tau)
        R, zt = r.uniform(1.25, 1.45), z + 2.55
        k = 8
        t = a + np.arange(k) * math.tau / k
        rim = np.c_[o[0] + R * np.cos(t), o[1] + R * np.sin(t), np.full(k, zt - .42)]
        cc = np.array([*np.clip(col, 0, .85), 0.0])
        for i in range(k if umbrella else 0):
            j = (i + 1) % k
            m.add("awning", [[*o, zt], rim[i], rim[j]], [[0, 1, 2]], uv=[[0, 1], [0, 0], [1, 0]], col=cc)
        if umbrella:
            m.quads("awning", np.stack([rim - [0, 0, .16], np.roll(rim, -1, 0) - [0, 0, .16], np.roll(rim, -1, 0), rim], 1), col=cc)
        if lod:
            return

        def bx(c, s, z0, z1, mat, cl, ang=0.0):
            q = np.array([[-1, -1], [1, -1], [1, 1], [-1, 1]]) * np.array(s) / 2
            q = c + q @ np.array([[math.cos(ang), math.sin(ang)], [-math.sin(ang), math.cos(ang)]])
            f = [[[*u, z0], [*v, z0], [*v, z1], [*u, z1]] for u, v in zip(q, np.roll(q, -1, 0))] + [[[*u, z1] for u in q], [[*u, z0] for u in q[::-1]]]
            m.quads(mat, np.array(f), uv=np.array([[0, 0], [1, 0], [1, 1], [0, 1.]]), col=cl)
        steel, wood = np.array([*S("8d8f8e"), .4]), np.array([*S(["d9d4c8", "5a4636", "2c2c2c", "8a3b2c", "3f5a52", "b08a54"][int(float(np.sum(col)) * 997) % 6]), .5])
        bx(o, (.05, .05), z, zt - .05 if umbrella else z + .7, "trim", steel)
        bx(o, (.45, .45), z, z + .06, "trim", steel)
        bx(o, (.75, .75), z + .70, z + .74, "trim", np.array([*S("efece4"), .3]), a)
        for i in range(4):
            if r.random() < .12:
                continue
            g = a + i * math.tau / 4 + r.uniform(-.15, .15)
            u = np.array([math.cos(g), math.sin(g)])
            c = o + u * r.uniform(.68, .85)
            bx(c, (.42, .42), z + .42, z + .46, "trim", wood, g)
            bx(c + u * .19, (.025, .40), z + .64, z + .88, "trim", wood, g)
            n = np.array([-u[1], u[0]])
            for p in ((-.18, -.18), (.18, -.18), (-.18, .18), (.18, .18)):
                bx(c + u * p[0] + n * p[1], (.03, .03), z, z + (.42 if p[0] < 0 else .88), "trim", wood, g)

    def sign(self, m, w, u0, u1, v0, v1, d, k):
        """Atlas cell k of 4 x 8 horizontal boards (each 6:1)."""
        x, y = k % 4, k // 4
        uv = np.array([[x, y + 1], [x + 1, y + 1], [x + 1, y], [x, y]]) / [4, 8]
        m.quads("sign", w.rect(u0, u1, v0, v1, d), uv=uv[None], c0=(k, 0, 0, 0))

    # ---------------------------------------------------------------- roofs
    def flat_roof(self, m, h, lod):
        z, top = h.roof_z, h.roof_z + h.par
        p = h.poly
        inn = p.buffer(-.24, join_style=2) if h.par > .15 and lod <= 1 else None
        inn = max(polys(inn), key=lambda q: q.area, default=None) if inn is not None else None
        deck = inn if inn is not None and inn.area > .5 * p.area else p
        v, f = ear(deck)
        rc = np.array([*S(["d8d6cf", "b9b7b0", "c9c4b8", "8f8f8c", "e6e5e0"][int(h.seed * 5)]), .4])
        zz = z if deck is not p else top
        m.add("roof", np.c_[v, np.full(len(v), zz)], f, n=np.tile([0, 0, 1.], (len(v), 1)), uv=v, col=rc)
        if deck is p:
            return
        ring = p.difference(deck)
        wmat = h.st.get("mat", "wall")
        cc = np.array([*h.trim, .5])
        for q in polys(ring):
            v, f = ear(q)
            m.add("wall", np.c_[v, np.full(len(v), top)], f, n=np.tile([0, 0, 1.], (len(v), 1)), uv=v, col=cc)
        q = np.asarray(shapely.geometry.polygon.orient(deck).exterior.coords)[:, :2]
        a, b = q[:-1], q[1:]
        o = np.ones(len(a))
        L = np.hypot(*(b - a).T)
        m.quads(wmat, np.stack([np.c_[b, z * o], np.c_[a, z * o], np.c_[a, top * o], np.c_[b, top * o]], 1), uv=np.stack([np.c_[0 * L, 0 * o], np.c_[L, 0 * o], np.c_[L, h.par * o], np.c_[0 * L, h.par * o]], 1), col=np.array([*h.wall * .9, .6]))
        if lod <= 1 and h.area > 60:
            self.roof_plant(m, h, deck, lod)
        o = own(self.D["slug"])
        if o and hasattr(o, "roof"):
            o.roof(self, m, h, deck, lod)

    def roof_plant(self, m, h, deck, lod):
        """Stair house and air conditioning, always fully inside the parapet."""
        r = C.rng(self.D["seed"], h.id, "roof")
        safe = deck.buffer(-1.1)
        if getattr(h, "above", None):                             # not where a higher volume stands
            safe = safe.difference(unary_union([o.poly for o in h.above]).buffer(.8))
        if safe.is_empty:
            return
        x0, y0, x1, y1 = safe.bounds
        a = self.angle(h)
        used = []

        def put(wx, wy, hh, mat, col, tries=14):
            for _ in range(tries):
                c = np.array([r.uniform(x0, x1), r.uniform(y0, y1)])
                q = c + np.array([[-wx, -wy], [wx, -wy], [wx, wy], [-wx, wy]]) / 2 @ np.array([[math.cos(a), math.sin(a)], [-math.sin(a), math.cos(a)]])
                p = Polygon(q)
                if safe.contains(p) and all(p.distance(o) > .5 for o in used):
                    used.append(p)
                    z = h.roof_z
                    s = []
                    for u, v in zip(q, np.roll(q, -1, 0)):
                        s.append([[*u, z], [*v, z], [*v, z + hh], [*u, z + hh]])
                    uv = np.array([[[0, 0], [w, 0], [w, hh], [0, hh]] for w in (wx, wy, wx, wy)])
                    m.quads(mat, np.array(s), uv=uv, col=col)
                    m.quads(mat, np.array([[[*u, z + hh] for u in q]]), uv=np.array([[[0, 0], [wx, 0], [wx, wy], [0, wy]]]), col=col)
                    return
        seen = [t for t in (h.scan or {}).get("plant", []) if deck.contains(Point(t[:2])) and not any(o.poly.contains(Point(t[:2])) for o in getattr(h, "above", []))]
        for cx, cy, wx, wy, hh, z in seen:                        # stair houses, lift rooms and coolers where the scan has them
            t = h.scan["axis"]
            q = np.array([[-wx, -wy], [wx, -wy], [wx, wy], [-wx, wy]]) / 2 @ np.array([[math.cos(t), math.sin(t)], [-math.sin(t), math.cos(t)]]) + [cx, cy]
            q = max(polys(Polygon(q).intersection(deck.buffer(-.1))), key=lambda g: g.area, default=None)
            if q is None or q.area < 3:
                continue
            used.append(q)
            q = np.asarray(shapely.geometry.polygon.orient(q).exterior.coords)[:-1, :2]
            mat, col = ("wall", np.array([*h.wall, .6])) if hh > 2.1 else ("roof_unit", np.array([*S("bfc2c0"), .5]))
            z = h.roof_z
            u, v = q, np.roll(q, -1, 0)
            L = np.hypot(*(v - u).T)
            m.quads(mat, np.stack([np.c_[u, 0 * L + z], np.c_[v, 0 * L + z], np.c_[v, 0 * L + z + hh], np.c_[u, 0 * L + z + hh]], 1), uv=np.stack([np.c_[0 * L, 0 * L], np.c_[L, 0 * L], np.c_[L, 0 * L + hh], np.c_[0 * L, 0 * L + hh]], 1), col=col)
            w, f = ear(Polygon(q))
            m.add(mat, np.c_[w, np.full(len(w), z + hh)], f, n=np.tile([0, 0, 1.], (len(w), 1)), uv=w, col=col)
        if h.area > 180 and h.n >= 1 and not h.scan:
            put(3.2, 4.4, 2.6, "wall", np.array([*h.wall, .6]))
        n = int(min(14, h.area / 55)) if lod == 0 and not h.scan else int(min(6, h.area / 110)) if lod == 0 else int(min(5, h.area / 160))
        for _ in range(n):
            s = r.uniform(.9, 1.5)
            put(s, s, r.uniform(.8, 1.2), "roof_unit", np.array([*S("c9cbc8") * r.uniform(.7, 1), .5]))
        if h.area > 700 and not h.scan:
            put(4.5, 2.4, 2.0, "roof_unit", np.array([*S("bfc2c0"), .5]))

    def angle(self, h):
        q = np.asarray(h.poly.minimum_rotated_rectangle.exterior.coords)
        d = q[1] - q[0] if np.hypot(*(q[1] - q[0])) > np.hypot(*(q[2] - q[1])) else q[2] - q[1]
        return math.atan2(d[1], d[0])

    def hip(self, m, h, lod):
        """Tiled hip roof: height grows with the distance from the eaves (straight skeleton through nested offsets)."""
        p, z = h.poly, h.roof_z
        ov = .55 if lod <= 1 else 0
        pit = h.scan["pitch"] if h.scan and "pitch" in h.scan else .42
        eave = p.buffer(ov, join_style=2, mitre_limit=2.5) if ov else p
        eave = max(polys(eave), key=lambda q: q.area)
        col = np.array([*S(["b5653f", "a85a3c", "c27a50", "9a8f82"][int(h.seed * 4)]), .5])
        rings = [eave]
        s = .9 if lod == 0 else 1.6
        while True:
            q = rings[-1].buffer(-s, join_style=2, mitre_limit=8)
            if q.is_empty or q.area < .4:
                break
            rings.append(q)
            if len(rings) > 40:
                break
        z0 = z - ov * pit
        for i, q in enumerate(rings):
            nxt = rings[i + 1] if i + 1 < len(rings) else None
            for r in polys(q if nxt is None else q.difference(nxt)):
                v, f = ear(r)
                if not len(f):
                    continue
                d = s * i + np.minimum(shapely.distance(shapely.points(v), q.boundary), s)      # from this ring's own edge: measured from the eaves, the two sides of a ring's edge lay at two heights wherever the outline turns inwards, and the roof stood open there
                P = np.c_[v, z0 + d * pit]
                t = P[f]
                n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
                n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
                dn = n[:, :2] / np.maximum(np.hypot(*n[:, :2].T)[:, None], 1e-6)
                fl = np.hypot(*n[:, :2].T) < .02
                dn[fl] = (1, 0)
                uv = np.stack([(t[..., 0] * -dn[:, None, 1] + t[..., 1] * dn[:, None, 0]), -(t[..., 0] * dn[:, None, 0] + t[..., 1] * dn[:, None, 1]) * math.hypot(1, pit)], -1)
                m.add("roof_tile", t.reshape(-1, 3), np.arange(len(t) * 3).reshape(-1, 3), n=np.repeat(n, 3, 0), uv=uv.reshape(-1, 2), col=col)
        if ov:                                                    # soffit and fascia
            for r in polys(eave.difference(p)):
                v, f = ear(r)
                m.add("wall", np.c_[v, np.full(len(v), z0 - .12)], f[:, ::-1], n=np.tile([0, 0, -1.], (len(v), 1)), uv=v, col=np.array([*h.trim, .4]))
            q = np.asarray(shapely.geometry.polygon.orient(eave).exterior.coords)[:, :2]
            a, b = q[:-1], q[1:]
            o = np.ones(len(a))
            m.quads("wall", np.stack([np.c_[a, (z0 - .12) * o], np.c_[b, (z0 - .12) * o], np.c_[b, (z0 + .02) * o], np.c_[a, (z0 + .02) * o]], 1), col=np.array([*h.trim, .4]))

    def canopy(self, m, h, lod):
        """Free-standing roof (bus shelter, filling station): slab on posts."""
        z = h.base + max(2.5, h.H - .35)
        v, f = ear(h.poly)
        col = np.array([*S("e8e8e4"), .4])
        o = np.ones(len(v))
        m.add("wall", np.c_[v, (z + .3) * o], f, uv=v, col=col, n=np.tile([0, 0, 1.], (len(v), 1)))
        m.add("wall", np.c_[v, z * o], f[:, ::-1], uv=v, col=col, n=np.tile([0, 0, -1.], (len(v), 1)))
        q = np.asarray(shapely.geometry.polygon.orient(h.poly).exterior.coords)[:, :2]
        for a, b in zip(q[:-1], q[1:]):
            w = Wall(a, b, z)
            m.quads("wall", w.rect(0, w.L, 0, .3), col=col)
        if lod <= 1:
            inn = h.poly.buffer(-.4, join_style=2)
            for p in polys(inn):
                for c in np.asarray(p.minimum_rotated_rectangle.exterior.coords)[:-1]:
                    if h.poly.contains(Point(c)):
                        t = Wall(c - [.08, 0], c + [.08, 0], 0)
                        t.box(m, "trim", 0, .16, float(self.g.H(c)), z, -.08, .08, np.array([.5, .5, .5, .3]), "flrk")


if __name__ == "__main__":
    import collections
    import sys
    import time

    import wg_ground
    t = time.time()
    g = wg_ground.Ground(sys.argv[1])
    c = City(g)
    print(len(c.houses), "houses", round(time.time() - t, 1), "s", collections.Counter(h.style for h in c.houses if h.near), collections.Counter(h.style for h in c.houses if not h.near))
    for a in sys.argv[2:]:
        i, j = map(int, a.split(","))
        B = box(i * 256, -(j + 1) * 256, (i + 1) * 256, -j * 256)
        for lod in range(3):
            t = time.time()
            m = C.Mesh()
            hs = [h for h in c.houses if B.contains(Point(h.c))]
            for h in hs:
                m.merge(c.build(h, lod))
            print(a, "level", lod, len(hs), "houses", m.tris(), {k: sum(len(p[1]) for p in v) for k, v in m.parts.items()}, round(time.time() - t, 1), "s")
