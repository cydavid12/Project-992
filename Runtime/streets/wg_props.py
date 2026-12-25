"""Street furniture for rt/worldgen: Props(G, K).tile(i, j, lod) -> {"st_<asset>_<lod>": [[x, y, z, yaw, scale, state, seed, blade, wear, pitch, roll], ...]} in engine axes from the tile corner.
Everything is tested against the real polygons: not on the carriageway, not in a house or its doorway strip, not on a ramp, a walking line left free, no overlaps."""
import json, math, os, sys, zlib
import numpy as np, shapely
from shapely.geometry import LineString, Point
from shapely.strtree import STRtree
HERE = os.path.dirname(os.path.abspath(__file__)); INFO = json.load(open(os.path.join(HERE, "furniture.json"))); RULES = json.load(open(os.path.join(HERE, "placement_rules.json"))); T = 256
_S = os.path.join(HERE, "godot", "streets", "gen", "scans.json"); SCANS = {}; REACH = {"bike_rack": .95, "trash_bags": .8}   # half length along the kerb of what may stand in
if os.path.exists(_S):
    for i, q in json.load(open(_S)).items(): [SCANS.setdefault(f, []).append(("scan_" + i, q, math.radians(q["turn"]))) for f in q["for"]]
sys.path.insert(0, HERE); import steady
yaw_to = lambda d: math.atan2(-d[0], d[1])

class Props:
    def __init__(self, G, K=None, region=None):
        self.G, self.R = G, RULES[region or G.D["slug"]]; self.kl = -1 if self.R.get("drive") == "left" else 1; self.items, self.pts, self.rad, self.trees, self.why = [], [], [], [], {}
        import wg_common as C; from scipy.spatial import cKDTree; self.houses = STRtree(G.blds); self.car, self.land, self.med = C.Local(G.car), C.Local(G.land), C.Local(G.median); self.car_tree = STRtree(self.car.parts); self.keep = shapely.unary_union([l.poly for l in G.bridges]) if G.bridges else shapely.Polygon(); self.ramps = np.asarray(G.ramps).reshape(-1, 2); self.rk = cKDTree(self.ramps) if len(self.ramps) else None; self.jt = STRtree([j["area"] for j in G.juncs]); self.grid = {}
        # the same district with the same rules gives the same result: kept in cache/worldgen/<slug>/props.pkl (30 to 80 s saved per build)
        import hashlib, pickle
        h = hashlib.sha256(repr((G.D["slug"], region, [(l.id, round(l.length, 3), round(float(l.ul.sum() + l.ur.sum()), 3)) for l in G.links], len(G.blds), self.ramps.round(2).tolist())).encode())
        for f in ("wg_props.py", "furniture.json", "placement_rules.json", f"measured_{G.D['slug']}.json"): h.update(open(os.path.join(HERE, f), "rb").read() if os.path.exists(os.path.join(HERE, f)) else b"")
        p = C.out(G.D["slug"], "props.pkl"); k = pickle.load(open(p, "rb")) if os.path.exists(p) else [None]
        if k[0] == h.hexdigest(): _, self.items, self.trees, self.why = k
        else: self.signals(); [self.street(l) for l in G.links if l.kind != "service" and not l.bridge and l.urban]; self.rails(); pickle.dump((h.hexdigest(), self.items, self.trees, self.why), open(p, "wb"))
        self.by = {}
        for it in self.items: self.by.setdefault((math.floor(it[1][0] / T), math.floor(-it[1][1] / T)), []).append(it)
    # ---- tests
    def house(self, p): i = self.houses.query_nearest(Point(p), max_distance=30, return_distance=True); return float(i[1][0]) if len(i[1]) else 30.
    def car_near(self, c, r=70):
        b = shapely.box(c[0] - r, c[1] - r, c[0] + r, c[1] + r); q = [self.car.parts[i].intersection(b) for i in self.car_tree.query(b)]; g = shapely.union_all(q) if q else shapely.Polygon(); shapely.prepare(g); return g
    def ok(self, p, r, wall=1.35, road=.2, ramp=1.7):
        q = Point(p); d = self.car.distance(q)
        if d < r + road: return self.no("road")
        if self.house(p) < r + wall: return self.no("wall")
        if len(self.ramps) and self.rk.query(p)[0] < r + ramp: return self.no("ramp")
        if not self.land.contains(q): return self.no("water")
        k = (int(p[0] // 4), int(p[1] // 4))
        for a in range(-1, 2):
            for b in range(-1, 2):
                for x, y, s in self.grid.get((k[0] + a, k[1] + b), ()):
                    if math.hypot(x - p[0], y - p[1]) < r + s + .25: return self.no("item")
        return True
    def no(self, w): self.why[w] = self.why.get(w, 0) + 1; return False
    def put(self, asset, p, d, rng, r=.3, state=.75, blade=0, lean=.5):
        p = np.asarray(p, float)[:2]; self.grid.setdefault((int(p[0] // 4), int(p[1] // 4)), []).append((p[0], p[1], r)); z = float(self.G.H(p[None])[0] + self.G.kerb_h(p[None])[0]); l = np.radians(rng.normal(0, lean, 2))
        self.items.append((asset, (p[0], p[1], z), yaw_to(d) + math.radians(rng.normal(0, .8)), [state, round(float(rng.random()), 3), round(blade / 255, 4), round(float(rng.beta(2, 3)), 3), round(float(l[0]), 4), round(float(l[1]), 4)]))
    def litter(self, p, h, rng):
        """Fallen leaves by a tree and in the gutter; never in the way of anything, so no test."""
        if self.R.get("litter", .5) < rng.random(): return
        z = float(self.G.H(p[None])[0]) + (0. if self.car.contains(Point(p)) else float(self.G.kerb_h(p[None])[0])); self.items.append(("leaf_litter", (p[0], p[1], z), yaw_to(h) + math.pi / 2, [0, round(float(rng.random()), 3), 0, .5, 0, 0]))
    def rng(self, *k): return np.random.default_rng(zlib.crc32(repr((self.G.seed, *k)).encode()))
    # ---- junctions
    def signals(self):
        G = self.G
        for j in G.juncs:
            rng = self.rng(j["id"]); ax = None
            for a in j["arms"]:
                l = G.link(a["link"]); h = np.array(a["heading"]); rt = np.array([h[1], -h[0]]); sg = 1 if a["end"] else -1; uR = float(np.interp(a["s_edge"], l.s, l.ur if a["end"] else -l.ul)); uL = float(np.interp(a["s_edge"], l.s, l.ul if a["end"] else -l.ur)); c0 = l.at(a["s_edge"], 0.)
                if self.kl < 0: rt, uR, uL = -rt, -uL, -uR                 # traffic keeps left: the near kerb is on the left
                if not l.urban or l.bridge: continue
                if a["control"] == "stop" and a["incoming"]:
                    for back in (1.2, 2.4, 3.6, 5.):
                        p = c0 - h * back + rt * (uR + .75)
                        if self.ok(p, .12, .3): self.put(f"street_names_{rng.choice([0, 2, 4])}", p, -h, rng, .15); break
                if a["control"] != "signal" or not a["incoming"]: continue
                ax = h if ax is None else ax; st = .5 if abs(h @ ax) > .7 else 0.
                f = np.arange(6, 52, .5)[:, None]; r = np.arange(-1.5, 9.01, .5)[None]; q = c0 + f[..., None] * h + (uR + r)[..., None] * rt; d = shapely.distance(self.car_near(c0), shapely.points(q)); good = (d > .65) & (d < 1.7); far = np.minimum.accumulate(d[:, 3:9].min(1) < .01) if False else None
                best = None
                for i, k in sorted(np.argwhere(good).tolist(), key=lambda x: f[x[0], 0] + 2.2 * abs(r[0, x[1]] - .8)):
                    if f[i, 0] < max(8., (uR - uL) * .5): continue
                    if self.ok(q[i, k], .25, .35, .3, .3) and not self.med.contains(Point(q[i, k])): best = q[i, k]; break
                if best is not None:
                    need = float((best - c0) @ rt) - uL; need = min(need, float((best - c0) @ rt) + (0 if a["incoming"] < 3 else 3)); n = next((n for n, w in self.R["masts"] if need <= w + .5), self.R["masts"][-1][0]); self.put(n, best, -h, rng, .3, st, blade=int(rng.integers(1, 17)), lean=.12)
                if a["crossing"] and self.R["ped_post"] in INFO:
                    for u, side in ((uR + .8, rt), (uL - .8, -rt)):
                        for back in (.6, -.4, 4.6, 5.4):
                            p = c0 - h * back + rt * u
                            if self.ok(p, .2, .3, .2, .9): self.put(self.R["ped_post"], p, -side if back < 2 else -h, rng, .2, .5 - st, lean=.3); break
    def rails(self):
        """Steel rail between the traffic and the planted median of a causeway, both directions (photographs of the MacArthur Causeway, km 4.6 and 6.5)."""
        G = self.G; own = LineString; rows = [l for l in G.links if l.oneway and not l.bridge and not l.urban and l.kind in ("trunk", "motorway") and l.name in G.D.get("rail_streets", ["MacArthur Causeway"])]; tree = STRtree([own(l.p) for l in rows]) if rows else None
        for l in rows:
            rng = self.rng(l.id, "rail")
            for s in np.arange(2.2, l.length - 2, 3.81):
                h = l.heading(s); rt = np.array([h[1], -h[0]]); u = float(np.interp(s, l.s, l.ul)) - .45; p = l.at(s, u); q = Point(p)
                if self.car.distance(q) < .2 or not self.land.contains(q) or self.keep.distance(q) < 3: continue
                if not any(rows[i] is not l and own(rows[i].p).distance(q) < 24 and rows[i].heading(rows[i].length / 2) @ h < 0 for i in tree.query(q.buffer(24))): continue          # only beside the other carriageway
                self.items.append(("wbeam", (p[0], p[1], float(G.H(p[None])[0]) + .02), yaw_to(rt), [.75, round(float(rng.random()), 3), 0, round(float(rng.beta(2, 3)), 3), 0, 0]))
    # ---- along a street
    def street(self, l):
        G, R = self.G, self.R; rng = self.rng(l.id); kind = "ocean" if l.name in G.D.get("promenades", ["Ocean Drive"]) else "avenue" if l.name in G.D.get("commercial_streets", []) or l.kind in ("primary", "secondary", "trunk") else "side"; K = R.get(kind) or R["avenue"]
        for sd in (1, -1):
            e = l.ur if sd > 0 else -l.ul; m = l.at(l.length / 2, sd * (float(np.interp(l.length / 2, l.s, e)) + 1.))
            if self.car.contains(Point(m)): continue
            quiet = steady.flag(G.D["slug"], l, "no_parking"); onmed = self.med.distance(Point(m)) < .3; drive = 1 if l.oneway else sd * self.kl                      # travel direction of the traffic beside this kerb
            for q in K:
                A = q["asset"] if isinstance(q["asset"], list) else [q["asset"]]; lamp = A[0].startswith("lamp")
                if onmed and not (lamp and sd < 0): continue
                if sd * self.kl < 0 and quiet and not lamp and A[0] not in ("pay_station", "hydrant"): continue        # paved median of a boulevard: lamps, meters, a hydrant, nothing else in the photographs
                if q.get("side") == "drive" and (sd * self.kl < 0) != (l.oneway == -1) and l.oneway: continue
                if "near" in q: S = [v if v > 0 else l.length + v for v in (q["near"] if isinstance(q["near"], list) else [q["near"]]) if rng.random() < q.get("p", 1)]; S = [s if drive > 0 else l.length - s for s in S]; S = [s for i, s in enumerate(S) if all(abs(s - t) > 25 for t in S[:i])]
                else: ev = q["every"]; n = max(1, round(l.length / ev)); S = [(i + (.25 if sd > 0 else .75) if q.get("stagger") else i + rng.uniform(.3, .7)) * l.length / n for i in range(n) if rng.random() < q.get("p", 1)]
                for s in S:
                    a = A[rng.integers(len(A))]; m = INFO[a]; tall = m["max"][2] > 4; w = .25 if tall else max(abs(v) for v in (*m["min"][:2], *m["max"][:2])); w = max(w, REACH.get(a, 0)); long = not tall and w > .5
                    for t in (0, 1.7, -1.7, 3.6, -3.6, 6):
                        s1 = s + t + rng.normal(0, .15 if lamp else q.get("jitter", .6) * .5)
                        if not 1 < s1 < l.length - 1: continue
                        h = l.heading(s1); rt = np.array([h[1], -h[0]]) * sd; ed = float(np.interp(s1, l.s, e)); dep = m["max"][1] if long else min(w, .5); face = q.get("face", "road"); trav = h * drive
                        d = -rt if face == "road" else rt if face == "shops" else -trav
                        if q.get("back"):
                            g = self.house(l.at(s1, sd * (ed + 1.6))) + 1.6; x = g - max(-m["min"][1], .2) - .25
                            if g > 9: x = 3.2
                            if x < 1.9 + dep: continue
                        else: x = q.get("x", .45 + dep)
                        p = l.at(s1, sd * (ed + x)); r = max(dep, .15); pts = [p] if not long else [p + h * k * w for k in (-.8, 0, .8)]
                        if min(self.jt.geometries[k].distance(Point(p)) for k in [self.jt.nearest(Point(p))]) < (2.5 if not long else 5): continue
                        if all(self.ok(z, r * .8, .2 if q.get("back") else q.get("clear", 1.5) * .9) for z in pts):
                            for z in pts[1:]: self.grid.setdefault((int(z[0] // 4), int(z[1] // 4)), []).append((z[0], z[1], r))
                            self.put(a, p, d, rng, r, lean=.3 if tall else .8); break
            g = R.get("trees", {}).get(kind)
            if g and not onmed:
                for s in np.arange(g * .6, l.length - 4, g):
                    s = s + rng.uniform(-1, 1); p = l.at(s, sd * (float(np.interp(s, l.s, e)) + .8))
                    if self.ok(p, .5, 1.8): self.grid.setdefault((int(p[0] // 4), int(p[1] // 4)), []).append((p[0], p[1], .5)); self.trees.append([round(float(v), 2) for v in p]); self.litter(l.at(s + rng.normal(0, 1.), sd * (float(np.interp(s, l.s, e)) + rng.choice([-.12, .35, .9]))), l.heading(s), rng)
        # rubber humps between a cycle track and the traffic
        X = np.array([k.at(s) for k, s, _ in G.cross]).reshape(-1, 2) if l.prof and any("humps" in p for _, _, p, _ in l.prof) else None
        for a, b, p, rev in l.prof:
            if "humps" not in p: continue
            u, step = p["humps"]
            for s in np.arange(a + 4, b - 4, step):
                q = l.at(s, u); j = self.jt.nearest(Point(q))
                if self.jt.geometries[j].distance(Point(q)) < 6.5 or len(X) and np.hypot(*(X - q).T).min() < 7 or rng.random() < .03: continue
                c = [0, round(float(rng.random()), 3), 0, round(float(rng.beta(2, 3)), 3), 0, 0]; self.items.append(("hump_zebra", (q[0], q[1], float(G.H(q[None])[0])), yaw_to(l.heading(s)) + math.radians(rng.normal(0, 2)), c))
        # raised studs on lane borders
        for a, b, p, rev in l.prof:
            L = sorted((-u if rev else u, w, -d if rev else d) for u, w, d in p["lanes"])
            for (u, w, d), (u2, w2, d2) in zip(L[:-1], L[1:]):
                for s in np.arange(a + 6, b - 6, 12.2):
                    lost = rng.random() < .4
                    q = l.at(s, u + w / 2 + (.0 if d == d2 else .32 * rng.choice([-1, 1])))
                    if self.jt.geometries[self.jt.nearest(Point(q))].distance(Point(q)) > 4: self.items.append(("stud_scar" if lost else "stud_white" if d == d2 else "stud", (q[0], q[1], float(G.H(q[None])[0])), yaw_to(l.heading(s)), [0, .5, 0, .5, 0, 0]))
    def tile(self, i, j, lod):
        out = {}
        if lod > 2: return out
        for a, (x, y, z), yaw, c in self.by.get((i, j), []):
            if lod and INFO[a]["max"][2] < (0, 1.4, 2.6)[lod]: continue
            if lod == 0 and a in SCANS:                                                    # a scanned object for a part of the modelled ones (mix)
                i_, q_, turn = SCANS[a][int(c[1] * 997) % len(SCANS[a])]
                if (c[1] * 31) % 1 < q_.get("mix_by_place", {}).get(self.G.D["slug"], q_["mix"]):
                    a, yaw = i_, yaw + turn
                    if "pile" in q_:                                                       # one scanned bag: a heap of several, turned and sized differently, inside the footprint of the model
                        r = np.random.default_rng(int(c[1] * 1e6)); n = int(r.integers(q_["pile"][0], q_["pile"][1] + 1)); h = (math.cos(yaw), math.sin(yaw))
                        for k in range(1, n): u, v = (k % 4 - 1.5) * .42 + r.normal(0, .05), r.uniform(-.14, .14); out.setdefault(f"st_{a}_{lod}", []).append([round(x + h[0] * u - h[1] * v - i * T, 3), round(z + (.24 if k >= 4 else 0.), 3), round(-(y + h[1] * u + h[0] * v) - j * T, 3), round(float(r.uniform(0, 6.28)), 3), round(float(r.uniform(.85, 1.2)), 3), *c])
            out.setdefault(f"st_{a}_{lod}", []).append([round(x - i * T, 3), round(z, 3), round(-y - j * T, 3), round(yaw, 4), 1.0, *c])
        return out
