"""Plants of places that bring their own tree data (plants() in Runtime/places/<slug>/style.py: New York, Tokyo, Dubai). Everywhere else rt/nature plants and this file is not used: wg_nature.py.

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
WIDE = {"palm_coconut": .35, "palm_royal": .4, "palm_sabal": .4, "palm_date": .5, "liveoak": .6, "gumbo_limbo": .5, "banyan": 1.1, "seagrape_tree": .5, "flamboyant": .5, "seagrape": 1.4, "hedge": .8, "plane": .5, "locust": .35, "ginkgo": .3, "zelkova": .4}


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
        from wg_buildings import own
        own(G.D["slug"]).plants(self, props)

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
        if len(k[1]) and k[1][0] < (wall + (.8 if sp in ("liveoak", "gumbo_limbo", "banyan", "seagrape_tree", "flamboyant") else 0)):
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
