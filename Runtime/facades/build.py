#!/usr/bin/env python3
"""Hand-finished fronts -> cache/facades/<slug>/<id>_lod<n>.glb + <id>.json + signs.png, and Runtime/facades/replace_<slug>.json (ids worldgen leaves out).
  python3 Runtime/facades/build.py miami [id-prefix ...]  (--list: only the list of replaced houses, in seconds; --few: only the houses named, for a test bench)       then: godot --headless --path Runtime/app --script Runtime/facades/godot/pack.gd -- miami
Needs worldgen's cache/worldgen/<slug>/buildings.json and network.json (Runtime/worldgen/build.sh)."""
import importlib, json, math, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); sys.path.insert(0, HERE)
from fx.mesh import Mesh, Plan, write_glb
from fx.street import Signs
from fx import neon
from fx import ground
from fx.roads import ROADS, WIDE      # carriageways with 1.5 m beside them, filled by main()


def _ring(q): q = np.array(q, float); return q[:-1] if np.allclose(q[0], q[-1]) else q


def off_the_road(fp, c, t, n, u0, u1, v0, v1):
    """A front is drawn on the rectangle about its house. A house with slanting sides does not fill it: at Ocean Drive and 6th Street the corner stood in the middle of the road and the car drove through it.
    The sides move in until no part of the rectangle that is not the house lies on a road."""
    if not ROADS: return u0, u1, v0, v1
    import shapely
    house = shapely.Polygon(fp).buffer(.3); box = lambda q: shapely.Polygon([c + t * a + n * b for a, b in ((q[0], q[2]), (q[1], q[2]), (q[1], q[3]), (q[0], q[3]))]); q = [u0, u1, v0, v1]
    road = shapely.union_all([ROADS[0][i] for i in ROADS[1].query(box(q))]).difference(house); w, d = u1 - u0, v1 - v0
    left = box(q).intersection(road).area
    while left > .05:                                         # whichever side frees most road for each metre
        tries = [(left - box([x + (g if i in (0, 2) else -g) * (i == k) for k, x in enumerate(q)]).intersection(road).area) / g for i in range(4) for g in (.1, .5, 2.0, 5.0)]; k = int(np.argmax(tries)); i, g = k // 4, (.1, .5, 2.0, 5.0)[k % 4]
        if tries[k] <= 1e-4: break
        q[i] += g if i in (0, 2) else -g; left = box(q).intersection(road).area if q[1] > q[0] and q[3] > q[2] else 0
        if q[1] - q[0] < .5 * w or q[3] - q[2] < .5 * d: return u0, u1, v0, v1
    if q != [u0, u1, v0, v1]: print("   off the road:", [round(float(abs(a - b)), 1) for a, b in zip(q, (u0, u1, v0, v1))], "m taken from left, right, back, front")
    return tuple(q)


class Site:
    """One building's place: local frame on its front wall (x along the front, z out to the street), sizes from the map."""
    def __init__(self, b, street, spec, signs):
        fp = np.array(b["footprint"], float)
        if np.allclose(fp[0], fp[-1]): fp = fp[:-1]
        c = fp.mean(0); k = int(np.argmin(np.linalg.norm(street - c, axis=1)))
        near = street[np.linalg.norm(street - street[k], axis=1) < 70.0]; t = np.linalg.svd(near - near.mean(0))[2][0]; n = np.array([t[1], -t[0]])      # street direction: best line through its points nearby
        if n @ (street[k] - c) < 0: n = -n
        t = np.array([-n[1], n[0]])                       # along the front, to the right as seen from the street
        u = (fp - c) @ t; v = (fp - c) @ n
        u0, u1, v0, v1 = u.min(), u.max(), v.min(), v.max()
        if getattr(spec.get("make"), "__module__", "") != "fx.coast": u0, u1, v0, v1 = off_the_road(fp, c, t, n, u0, u1, v0, v1)      # that kit follows the true outline
        self.W = float(u1 - u0); self.D = float(v1 - v0); self.set_back = float(spec.get("set_back", 0.0))
        o = c + t * u0 + n * (v1 - self.set_back)
        self.gap = float((street[k] - c) @ n - v1) + self.set_back     # wall to the middle of the road
        self.base = float(b["base"]); self.local = lambda q: [(float((p - c) @ t - u0), float(v1 - (p - c) @ n) * -1.0 + self.set_back) for p in _ring(q)]; self.fp = self.local(fp)      # true outline in the front's frame, used by fx/coast.py
        self.origin = [float(o[0]), float(b["base"]) + spec.get("lift", 0.0), float(-o[1])]; self.yaw = math.atan2(t[1], t[0])
        self.H = float(spec.get("height") or b["top"] - b["base"]); self.id = b["id"]; self.key = b["id"][:8]; self.tile = b["tile"]; self.spec = spec; self.signs = signs
        self.objects = []; self.flood = [0, 0, 0, 0]; self.flood_geo = [3.6, 3.2, 5.0, 0]; self.m = Mesh()
        self.flat = Plan([(0, 0), (self.W, 0), (self.W, -(self.D - self.set_back)), (0, -(self.D - self.set_back))])      # the same without rounded corners: for what stands in front
        self.plan = Plan([(0, 0), (self.W, 0), (self.W, -(self.D - self.set_back)), (0, -(self.D - self.set_back))], spec.get("corners", [0, 0, 0, 0]))

    def obj(self, name, p, yaw=0.0, scale=1.0): self.objects.append([name, float(p[0]), float(p[1]), float(p[2]), float(yaw), float(scale)])


HOUSES = []        # outlines of the whole district, filled by main()


def free_sides(s):
    """(right, left): sides with nothing within 3 m of them for most of their length."""
    import shapely
    if not HOUSES: return False, False
    c, n = math.cos(s.yaw), math.sin(s.yaw); out = []
    for x in (s.W + 3.0, -3.0):
        q = [shapely.Point(s.origin[0] + x * c + z * n, -(s.origin[2] - x * n + z * c)) for z in (-(s.D - s.set_back) * np.array([.15, .35, .55, .75, .9]))]
        out.append(sum(any(HOUSES[1][k] != s.id for k in HOUSES[0].query(p, predicate="within")) for p in q) <= 1)
    q = [shapely.Point(s.origin[0] + x * c + z * n, -(s.origin[2] - x * n + z * c)) for z in (-(s.D - s.set_back) - 3.0,) for x in s.W * np.array([.15, .35, .55, .75, .9])]
    s.free_back = sum(any(HOUSES[1][k] != s.id for k in HOUSES[0].query(p, predicate="within")) for p in q) <= 2
    return tuple(out)


def lay_roads(links):
    import shapely
    def wide(l): lanes = l.get("lanes") or [{"u": 0.0, "width": 3.0}]; return max(abs(q["u"]) + q["width"] / 2 for q in lanes) + 1.5
    P = [shapely.LineString(np.array(l["xyz"])[:, :2]).buffer(wide(l), cap_style="flat") for l in links if l["kind"] != "service" and not l["bridge"] and len(l["xyz"]) > 1]; ROADS[:] = [P, shapely.STRtree(P)]


class Roads:
    """The driven roads of the district and its ground heights: a kit front is a rectangle, and on a crooked corner lot its side stood across the street (Ocean Drive and 1st Street: the Porsche drove through two of them)."""
    def __init__(self, slug):
        import pickle, shapely
        for p in ("Runtime/worldgen", "Runtime/streets", "World"): sys.path.append(os.path.join(ROOT, p))
        big, small = os.path.join(ROOT, "cache/worldgen", slug, "state.pkl"), os.path.join(ROOT, "cache/facades", slug + "_ground.pkl")      # the whole prepared district takes 2 GB of memory; heights, kerbs and roads 100 MB
        if os.path.exists(small) and os.path.getmtime(small) > os.path.getmtime(big): self.G, self.car, P = pickle.load(open(small, "rb"))
        else:
            try: _, G, K = pickle.load(open(big, "rb"))
            except (OSError, ImportError) as e: print("WARNING no state.pkl: fronts are not tested against the roads (%s)" % e); self.G = None; return
            L = [l.poly for l in G.links if l.kind != "service" and not l.bridge]; self.car = shapely.union_all(L).intersection(G.car); P = [l.buffer(1.5, quad_segs=3) for l in L]; self.G = ground.Ground(G); del G, K; pickle.dump((self.G, self.car, P), open(small, "wb"))
        self.edge = self.car.boundary; shapely.prepare(self.car); shapely.prepare(self.edge); shapely.prepare(self.G.car); shapely.prepare(self.G.kerb); WIDE[:] = [P, shapely.STRtree(P)]

    def depth(self, glb, s):
        """How far a wall, post or step between 0.4 and 3.5 m above the ground stands in a road, metres; 0 when only a thin edge does."""
        if self.G is None: return 0.0
        import shapely
        from wg_check import read
        c, n = math.cos(s.yaw), math.sin(s.yaw); R = np.array([[c, 0, -n], [0, 1, 0], [n, 0, c]]); P = [np.zeros((0, 2))]
        for v, t, *_ in read(glb)[0].values():
            w = (v @ R + s.origin)[t]; m = w.mean(1); y = w[..., 1] - self.G.H(np.c_[m[:, 0], -m[:, 2]])[:, None]; w = w[(y.min(1) < 3.5) & (y.max(1) > .4)]
            P += [(w[:, a] * (1 - u) + w[:, b] * u)[:, [0, 2]] * [1, -1] for a, b in ((0, 1), (1, 2), (2, 0)) for u in (0, .25, .5, .75)]
        p = shapely.points(np.concatenate(P)); p = p[shapely.contains(self.car, p)]
        return float(shapely.distance(self.edge, p[::max(1, len(p) // 4000)]).max()) if len(p) >= 60 else 0.0


GROUND = []        # the district's ground, filled by main(); without it a front stands on a level pavement


def levels(s, spec):
    """Meshes of the four distances (170, 620, 1500 m). Kits that paint their far levels made them themselves; a hotel of the other kits takes from 170 m on what was kept for 620 m, and is a painted box beyond that."""
    if "site" in spec or getattr(s, "own_far", False): return [s.m.collect(0, False)] + [s.m.collect(k) for k in (1, 2, 3)]
    from fx.coast import bare
    b = bare(s, spec)
    if GROUND: ground.settle(s, b, GROUND[0])
    return [s.m.collect(0, False), s.m.collect(2), b.collect(2), b.collect(3)]


def dump(out, s, spec):
    """One finished front to disk: four levels, the near parts, and what the engine side must know. Returns the triangles (levels 0 to 3, near parts)."""
    tr = []
    for lod, g in enumerate(levels(s, spec)): write_glb(os.path.join(out, "%s_lod%d.glb" % (s.id, lod)), g); tr.append(int(sum(len(v[5]) for v in g.values())))
    g = s.m.collect(0, True); write_glb(os.path.join(out, s.id + "_near.glb"), g); near = int(sum(len(v[5]) for v in g.values()))
    json.dump({"id": s.id, "name": spec.get("name", ""), "origin": s.origin, "yaw": s.yaw, "tile": s.tile, "flood": s.flood, "flood_geo": s.flood_geo, "cover": getattr(s, "cover", [0, 0, 0, 0]), "objects": s.objects,
               "lamps": getattr(s.m, "lamps", []), "panels": getattr(s, "panels", []), "wall_lamps": neon.strongest(s.m), "edges": getattr(s, "edges", [0] * 8),
               "triangles": tr, "near": near, "width": s.W, "height": s.H}, open(os.path.join(out, s.id + ".json"), "w"))
    return tr + [near]


def main():
    slug = sys.argv[1]; listing = "--list" in sys.argv; few = "--few" in sys.argv; only = [a for a in sys.argv[2:] if not a.startswith("--")]; src = os.path.join(ROOT, "cache/worldgen", slug); out = os.path.join(ROOT, "cache/facades", slug); os.makedirs(out, exist_ok=True)
    place = importlib.import_module("places." + slug.replace("-", "_"))
    B = {b["id"]: b for b in json.load(open(os.path.join(src, "buildings.json")))["buildings"]}
    links = json.load(open(os.path.join(src, "network.json")))["links"]; _st = {}
    lay_roads(links); import shapely; H = [b for b in B.values() if "#" not in b["id"]]; HOUSES[:] = [shapely.STRtree([shapely.Polygon(b["footprint"]) for b in H]), [b["id"] for b in H]]
    def street_of(name):       # points of a street's centre line, x east, y north
        if name not in _st: _st[name] = np.array(sorted({(round(p[0], 1), round(p[1], 1)) for l in links if l["name"] == name for p in l["xyz"]}, key=lambda p: p[1]))
        return _st[name]
    parts = {}      # upper volumes that the laser scan found on a house: entries "<id>#1" ... of their own
    for q in B.values():
        if "#" in q["id"]: parts.setdefault(q["id"].split("#")[0], []).append(q)
    keep = []; paint = {}; signs = Signs(ROOT); ids = []; specs = dict(place.BUILDINGS); rows = hasattr(place, "rows_load")
    if rows: place.rows_load(os.path.join(out, "tower_rows.bin") if only else "")
    if hasattr(place, "auto"): specs.update(place.auto(B, street_of, set(specs) | set(getattr(place, "REMOVE", []))))
    lst = os.path.join(HERE, "replace_%s.json" % slug); road = {}      # fronts left out because they stood in a road: worldgen's house, which has the true outline, stays
    if os.path.exists(lst): road = json.load(open(lst)).get("in_road", {})
    roads = None if listing else Roads(slug); stands = []; GROUND[:] = [roads.G] if roads and roads.G else []
    for pre, spec in specs.items():
        if listing and any(i.startswith(pre) for i in road): continue
        bid = next(i for i in B if i.startswith(pre)); ids.append(bid)
        if pre not in getattr(place, "BUILDINGS", {}):      # a kit-drawn front stands for the lowest volume; towers and set-back floors behind it stay worldgen's, in the front's colours. Hand specifications already hold the whole height
            if "site" not in spec: keep += [q["id"] for q in parts.get(bid, []) if q["id"] not in spec.get("absorbed", ())]
            if "site" not in spec: paint[bid] = [spec.get("body", "#f5f3ec"), spec.get("trim", "#f7f5ee"), spec.get("accent", "#b9c7cc")]
        if listing: continue
        if only and not any(pre.startswith(o) for o in only):
            if few or os.path.exists(os.path.join(out, bid + ".json")): continue
        s = spec["site"](B[bid], None, spec, signs) if "site" in spec else Site(B[bid], street_of(spec.get("street", place.STREET)), spec, signs)
        if "site" not in spec: s.free = free_sides(s)
        spec["make"](s, spec)
        if GROUND and "site" not in spec: ground.settle(s, s.m, GROUND[0], spec.get("porch_depth", 3.0) if spec["make"].__name__ == "deco_hotel" else 0.0, True)
        tr = dump(out, s, spec)
        if "site" not in spec:
            q = roads.depth(os.path.join(out, bid + "_lod0.glb"), s); road.pop(bid, None)
            if q > .9:
                road[bid] = round(q, 1); ids.remove(bid); keep = [k for k in keep if not k.startswith(bid)]; paint.pop(bid, None); print("%s %-10s left out: %.1f m into a road" % (bid[:8], spec.get("name", ""), q)); continue
        elif (q := roads.depth(os.path.join(out, bid + "_lod0.glb"), s)) > .9: stands.append("%s %.1f m (tile %s, %s)" % (bid, q, s.tile, "plan of Runtime/skyline/known.json, %s" % spec["num"] if "num" in spec else "%d houses" % len(spec.get("members", [1]))))      # km 12.65, 26 December: the camera was inside a tower for 60 % of the picture
        print("%s %-10s %.1f x %.1f m, gap %.1f, triangles %s, %d scanned objects" % (bid[:8], spec.get("name", ""), s.W, s.H, s.gap, tr[:4], len(s.objects)))
    if not listing: sh = signs.save(os.path.join(out, "signs.png")); print("%d fronts; sign sheet %d x %d px (limit %d), %d pieces" % (len(specs), signs.W, sh, signs.VH, len(signs.pieces)))
    done = [i for i in ids if os.path.exists(os.path.join(out, i + ".json"))]
    if not listing: print("light of the signs:", len(neon.bake([json.load(open(os.path.join(out, i + ".json"))) for i in done], os.path.join(out, "neon"))), "pictures")
    for f in os.listdir(out) if not listing else []:      # fronts of an earlier build that the map no longer has (pack.gd takes every .json it finds)
        if f not in ("signs.png", "neon") and not any(f.startswith(i + ".") or f.startswith(i + "_") for i in ids): os.remove(os.path.join(out, f))
    if rows and not listing: place.rows_save(os.path.join(out, "tower_rows.bin"))
    if stands: sys.exit("STANDS IN THE ROAD, the fronts are not finished:\n  " + "\n  ".join(stands) + "\nWhich part of which house: python3 Runtime/facades/bench/in_road.py <first eight letters>")
    if few: return      # the list of replaced houses belongs to a whole build
    ids += [next(i for i in B if i.startswith(p)) for p in getattr(place, "REMOVE", [])] + [i for s in specs.values() for i in s.get("also", [])]      # also: houses that share one mesh with the first of them
    json.dump({"schema": "p992.facades/1", "skip": sorted(ids), "keep": sorted(keep), "paint": dict(sorted(paint.items())), "in_road": {k: v for k, v in sorted(road.items()) if k in B}, "known": sorted(s["num"] for s in specs.values() if "num" in s)}, open(os.path.join(HERE, "replace_%s.json" % slug), "w"), indent=0)


if __name__ == "__main__": main()
