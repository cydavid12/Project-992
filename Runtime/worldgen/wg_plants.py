"""Where trees and shrubs stand: mapped trees, kerb-side gaps found by rt/streets, planted medians, causeway shoulders, dunes, gardens. Species follow the place.

Plants(G, K, props).tile(i, j) -> {"species|variant": [x, y, z, yaw, scale, hue, dry, ...]}, seven numbers per plant from the tile corner in engine axes, for NatureField of rt/nature.
"""
import math

import numpy as np
import shapely
from shapely.geometry import Point
from shapely.strtree import STRtree

import wg_common as C
from wg_ground import polys

T = 256
WIDE = {"palm_coconut": .35, "palm_royal": .4, "palm_sabal": .4, "palm_date": .5, "liveoak": .6, "seagrape": 1.4, "hedge": .8, "plane": .5, "locust": .35, "ginkgo": .3, "zelkova": .4}


class Plants:
    def __init__(self, G, K, props=None):
        self.G, self.K = G, K
        self.rows, self.count, self.grid = [], {}, {}
        self.r = C.rng(G.seed, "plants")
        self.hard, self.decks, self.land, self.town = C.Local(G.car), C.Local(G.bridge_poly), C.Local(G.land), C.Local(G.urban)
        self.paint = STRtree([l.strip(-40, 40, max(0, s - 3), min(l.length, s + 3)).intersection(l.poly.buffer(3)) for l, s, _ in G.cross] or [Point(1e9, 1e9)])
        self.items = {}
        for it in (props.items if props else []):
            self.items.setdefault((int(it[1][0] // 4), int(it[1][1] // 4)), []).append((it[1][0], it[1][1]))
        P = G.P
        from wg_buildings import own
        place = own(G.D["slug"])
        if place and hasattr(place, "plants"):                             # the place knows its own trees (city survey, own species)
            place.plants(self, props)
            return
        for q in P.points:
            if q["tags"].get("natural") == "tree":
                g = q["tags"].get("leaf_type", "") + q["tags"].get("genus", "") + q["tags"].get("species", "")
                r = C.rng(G.seed, "tree", q["id"])
                east = q["xy"][0] > 2380
                if "palm" in g or "Cocos" in g or not g:
                    s = r.choice(["palm_coconut", "palm_royal", "palm_sabal", "palm_date", "liveoak"], p=[.62, .10, .13, .07, .08] if not g else [.72, .12, .10, .06, 0])
                else:
                    s = r.choice(["liveoak", "liveoak"], p=[.7, .3])
                if east and Point(q["xy"]).distance(G.beach) < 90:
                    s = "palm_coconut"
                self.put(str(s), q["xy"], r, near=1.4)
        if props:
            for t in props.trees:
                r = C.rng(G.seed, "kerb", round(t[0], 1), round(t[1], 1))
                if r.random() < .8:
                    self.put(str(r.choice(["palm_coconut", "palm_royal", "palm_sabal", "liveoak"], p=[.45, .2, .15, .2])), t[:2], r, near=5)
        self.medians()
        self.shoulders()
        self.gardens()

    def put(self, sp, p, r, near=3.0, scale=None, wall=1.2, road=.55):
        if sp not in WIDE or not shapely.contains_xy(self.box(), *p):
            return False
        w = WIDE[sp]
        q = Point(p)
        if not self.land.contains(q) or self.hard.distance(q) < min(road, w) + .15 or self.decks.distance(q) < 3:
            return False
        if len(self.paint.query(q.buffer(.8), predicate="intersects")):
            return False
        k = self.K.tree.query_nearest(q, max_distance=6, return_distance=True)
        if len(k[1]) and k[1][0] < (wall + (.8 if sp in ("liveoak", "liveoak") else 0)):
            return False
        c = (int(p[0] // 4), int(p[1] // 4))
        n = int(near // 4) + 1
        for a in range(-n, n + 1):
            for b in range(-n, n + 1):
                if any(math.hypot(x - p[0], y - p[1]) < near for x, y in self.grid.get((c[0] + a, c[1] + b), ())):
                    return False
                if any(math.hypot(x - p[0], y - p[1]) < w + .5 for x, y in self.items.get((c[0] + a, c[1] + b), ())):
                    return False
        self.grid.setdefault(c, []).append((p[0], p[1]))
        z = float(self.G.H(np.array([p]))[0] + self.G.kerb_h(np.array([p]))[0] * float(self.town.contains(q))) - .04
        s = scale if scale is not None else float(np.clip(r.normal(1.0, .17), .62, 1.4))
        self.rows.append((sp, int(r.integers(4)), p[0], p[1], z, float(r.uniform(0, math.tau)), s, float(r.uniform(0, 1)), float(r.beta(1.6, 5))))
        self.count[sp] = self.count.get(sp, 0) + 1
        return True

    def box(self):
        if not hasattr(self, "_b"):
            self._b = shapely.box(*self.G.D["detail_box"])
            shapely.prepare(self._b)
        return self._b

    def scatter(self, g, per100, key):
        """Uneven points in a polygon: clumps and gaps."""
        r = C.rng(self.G.seed, key, round(g.centroid.x), round(g.centroid.y))
        x0, y0, x1, y1 = g.bounds
        n = int(g.area / 100 * per100 * 1.6)
        if n < 1:
            n = int(r.random() < g.area / 100 * per100)
        shapely.prepare(g)
        out = []
        while len(out) < n and (x1 - x0) * (y1 - y0) > 0:
            q = np.stack([r.uniform(x0, x1, 400), r.uniform(y0, y1, 400)], 1)
            q = q[shapely.contains_xy(g, q[:, 0], q[:, 1])]
            if not len(q):
                if g.area < 1:
                    break
                continue
            d = .5 + .5 * np.sin(q[:, 0] * .11 + 1.7 * np.sin(q[:, 1] * .07)) * np.cos(q[:, 1] * .09)
            out += q[r.random(len(q)) < .25 + .75 * d].tolist()
        return out[:n], r

    def medians(self):
        for g in polys(self.G.median):
            w = 2 * g.area / max(g.length, 1)
            inn = g.buffer(-min(.8, w * .33))
            for p in polys(inn):
                q, r = self.scatter(p, 1.1 if w < 6 else 1.5, "median")
                for x in q:
                    self.put(str(r.choice(["palm_coconut", "palm_royal", "palm_sabal"], p=[.5, .35, .15])), x, r, near=4.5)

    def shoulders(self):
        """Causeway: a dense green mass of sea grape behind the barrier, single palms above it (Runtime/recon/FACTS_miami.md)."""
        G = self.G
        side = shapely.unary_union([l.poly.buffer(16) for l in G.links if l.kind in ("trunk", "motorway", "trunk_link", "motorway_link") and not l.urban and not l.bridge])
        side = side.intersection(G.land).difference(G.car.buffer(1.9)).difference(G.shoulder.buffer(1.3)).difference(G.median).difference(G.paved).difference(G.urban)
        paths = shapely.unary_union([ln.buffer(w / 2 + 1.2) for ln, w in G.paths if ln.distance(side) < 1])
        side = side.difference(paths)
        for l in G.links:                                                  # palm row in the median, every 15 to 20 m (aerial photographs, rt/streets)
            if l.name in G.D.get("concrete_streets", []) and not l.bridge and l.oneway:
                r = C.rng(G.seed, l.id, "row")
                s = r.uniform(2, 15)
                while s < l.length:
                    for back in (2.2, 1.5, 3.2):
                        p = l.at(s, float(np.interp(s, l.s, l.ul)) - back)
                        if G.median.contains(Point(p)) and self.put(str(r.choice(["palm_coconut", "palm_royal", "palm_sabal"], p=[.55, .3, .15])), p, r, near=11):
                            break
                    s += r.uniform(15, 20)
        for g in polys(side):
            if g.area < 25:
                continue
            q, r = self.scatter(g, 19, "grape")
            for x in q:
                if math.sin(x[0] * .0131 + 1.3 * math.sin(x[1] * .009)) > .72:      # openings with a view of the water
                    continue
                self.put("seagrape", x, r, near=1.3, road=1.5, scale=float(np.clip(r.normal(.95, .25), .5, 1.6)), wall=2)
            q, r = self.scatter(g, .9, "palm")
            for x in q:
                self.put(str(r.choice(["palm_coconut", "palm_royal"], p=[.85, .15])), x, r, near=2.6)

    def gardens(self):
        G = self.G
        for g in polys(G.lay["dune"].intersection(G.beach.buffer(80)).intersection(self.box())):
            q, r = self.scatter(g, 3.0, "dune")
            for x in q:
                self.put("seagrape", x, r, near=2.4, scale=float(r.uniform(.4, 1.0)))
        for h in self.K.houses:                                              # yards: a hedge piece, a shrub, now and then a tree by the wall
            if not h.near or h.area < 80 or h.style in ("shed", "canopy", "garage", "hut", "glass"):
                continue
            r = C.rng(G.seed, h.id, "yard")
            ring = h.poly.buffer(1.9).exterior
            for _ in range(int(min(9, ring.length / 11))):
                p = ring.interpolate(r.uniform(0, ring.length))
                xy = (p.x, p.y)
                if G.lay["parking"].contains(p) or G.commercial.contains(p) and r.random() < .6 or shapely.contains_xy(G.main.buffer(3.8), *xy) if False else G.lay["parking"].contains(p):
                    continue
                a = r.random()
                self.put("hedge" if a < .12 else "seagrape" if a < .55 else "palm_sabal" if a < .75 else "palm_coconut", xy, r, near=2.6, scale=float(r.uniform(.35, .7) if a < .55 else r.uniform(.7, 1.1)), wall=1.5, road=2.2)

    def tile(self, i, j):
        if not hasattr(self, "by"):
            self.by = {}
            xy = np.array([q[2:4] for q in self.rows]).reshape(-1, 2)
            on = shapely.contains_xy(self.G.car, xy[:, 0], xy[:, 1])          # last word: nothing stands on the road
            self.rows = [q for q, o in zip(self.rows, on) if not o]
            for q in self.rows:
                self.by.setdefault((math.floor(q[2] / T), math.floor(-q[3] / T)), []).append(q)
        o = {}
        for sp, v, x, y, z, a, s, hue, dry in self.by.get((i, j), []):
            o.setdefault(f"{sp}|{v}", []).extend([round(x - i * T, 3), round(z, 3), round(-y - j * T, 3), round(a, 3), round(s, 3), round(hue, 3), round(dry, 3)])
        return o
