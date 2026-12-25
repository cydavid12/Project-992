"""Plants, grass masks and heights for worldgen's tiles: python3 Runtime/nature/place.py miami [--only x0,y0,x1,y1] [--out cache/worlds/miami/nature]
Per tile: <out>/<x>_<y>.json {"corner": [x, y, z], "plants": {"species|variant": [x, y, z, yaw, scale, hue, dry, ...]}, "wild": species}, <x>_<y>.png mask (cover_mask.py), <x>_<y>.h heights (float32, 129 x 129, 2 m).
Rules come from the photographs (Runtime/recon/FACTS_miami.md): palms in broken groups with gaps and mixed ages, never on a grid; sea grape in masses, not balls; hedges with holes."""
import argparse, json, math, multiprocessing as mp, os, sys
import numpy as np, shapely
from shapely.geometry import box, Point, LineString
from shapely.ops import unary_union
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.path[:0] = [os.path.join(ROOT, "Runtime", "worldgen"), os.path.join(ROOT, "World"), os.path.dirname(os.path.abspath(__file__))]
import cover_mask as cm
T = 256; G = K = STREETS = BUILT = TREES = None
def noise(x, y, s, seed=0):
    x, y = np.asarray(x) / s + seed * 17.3, np.asarray(y) / s - seed * 9.1; i, j = np.floor(x), np.floor(y); f, g = x - i, y - j; f, g = f * f * (3 - 2 * f), g * g * (3 - 2 * g); h = lambda a, b: (np.sin(a * 127.1 + b * 311.7 + seed) * 43758.5453) % 1; return (h(i, j) * (1 - f) + h(i + 1, j) * f) * (1 - g) + (h(i, j + 1) * (1 - f) + h(i + 1, j + 1) * f) * g
class Tile:
    def __init__(s, i, j):
        s.i, s.j = i, j; s.B = box(i * T, -(j + 1) * T, (i + 1) * T, -j * T); s.g = np.random.default_rng([992, i + 5000, j + 5000]); s.cl = G.classes(s.B); s.P = {}; s.spots = np.zeros((0, 3)); s.trees = []
        E = shapely.Polygon(); s.soft = unary_union([s.cl.get(k, E) for k in ("lawn", "grass", "median", "dune")]); s.hard = unary_union([s.cl.get(k, E) for k in ("road", "pave", "parking", "plaza", "concrete", "pooldeck", "pool", "pond", "pitch")]); s.houses = [K.houses[k] for k in K.tree.query(s.B.buffer(10))]; s.bl = unary_union([h.poly for h in s.houses]) if s.houses else E
    def z(s, x, y): p = np.array([[x, y]]); return float(G.H(p)[0])
    def free(s, x, y, r): return not len(s.spots) or np.min(np.hypot(s.spots[:, 0] - x, s.spots[:, 1] - y) - s.spots[:, 2] - r) > 0
    def put(s, sp, x, y, scale=1., v=None, r=1.2, yaw=None, check=True, dry=None, raised=0., crown=0.):
        if not s.B.contains(Point(x, y)) or check and not s.free(x, y, r): return False
        g = s.g; v = int(g.choice(4, p=[.34, .3, .2, .16])) if v is None else v
        if yaw is None: yaw = g.normal(0, .5) if sp in ("palm_coconut",) else g.uniform(0, 2 * math.pi)          # the trade wind blows from the east: coconut crowns comb toward the west
        if sp == "palm_coconut": yaw += math.pi
        s.P.setdefault(f"{sp}|{v}", []).extend([round(x - s.i * T, 2), round(s.z(x, y) + raised - .03, 3), round(-y - s.j * T, 2), round(yaw, 3), round(scale, 3), round(float(g.random()), 2), round(float(max(0, g.normal(.04, .13)) if dry is None else dry), 2)]); s.spots = np.vstack([s.spots, [x, y, r]])
        if crown: s.trees.append((x - s.i * T, -y - s.j * T, crown))
        return True
    def pick(s, mix): k = list(mix); w = np.array([mix[a] for a in k], float); return k[int(s.g.choice(len(k), p=w / w.sum()))]
    def scatter(s, poly, per_ha, mix, r, clump=22., cut=.45, scale=(.8, 1.2), crown=3.):       # clumped by noise: groups and clearings
        if poly.is_empty: return
        n = s.g.poisson(poly.area / 1e4 * per_ha * 2.2); b = poly.bounds; q = s.g.uniform([b[0], b[1]], [b[2], b[3]], (int(n * max(1, (b[2] - b[0]) * (b[3] - b[1]) / max(poly.area, 1))) + 1, 2)); q = q[shapely.contains_xy(poly, q[:, 0], q[:, 1])][:n]
        for x, y in q:
            if noise(x, y, clump, 3) > cut + .18 * s.g.normal(): sp = s.pick(mix); s.put(sp, x, y, s.g.uniform(*scale), r=r, crown=crown, raised=.12)
    def rows(s):         # street trees: along the pavement behind the kerb, in runs of unequal length with gaps, two to four species mixed
        for l in G.links:
            if l.kind == "service" or getattr(l, "bridge", False) or not l.poly.intersects(s.B): continue
            nm = l.name or ""; ocean = "Ocean" in nm; g = np.random.default_rng([abs(hash_(l.id)), 7]); urban = getattr(l, "urban", True)
            mix = {"palm_coconut": 6, "palm_sabal": 1.2, "palm_royal": .3} if ocean else {"palm_royal": 3, "palm_coconut": 2, "liveoak": 1} if "5th" in nm or "Washington" in nm else {"palm_coconut": 2, "palm_sabal": 1.6, "liveoak": 2.2, "palm_royal": .8}
            for side in (-1, 1):
                q = 4 + g.uniform(0, 8); run = 0; sp = s.pick(mix)
                while q < l.length - 5:
                    if run <= 0: run = int(g.integers(2, 9)); q += g.choice([0, 0, 9, 22]); k = list(mix); w = np.array([mix[a] for a in k], float); sp = k[int(g.choice(len(k), p=w / w.sum()))]
                    st = {"liveoak": 11, "palm_royal": 9}.get(sp, 7.5) * g.uniform(.7, 1.45); q += st; run -= 1
                    if q >= l.length - 5 or g.random() < .10: continue
                    u = float(np.interp(q, l.s, l.ul if side < 0 else l.ur)); p = np.asarray(l.at(q, u + side * (1.05 + abs(g.normal(0, .12))))).ravel()[:2]
                    if not s.B.contains(Point(p)) or G.car.contains(Point(p)) or s.bl.distance(Point(p)) < (1.5 if sp.startswith("palm") else 3.2) or any(j["area"].distance(Point(p)) < 5 for j in s.junc): continue
                    kh = float(np.ravel(G.kerb_h(p[None]))[0])
                    if s.put(sp, *p, v=int(g.choice(4, p=[.42, .36, .0, .22])), scale=float(g.uniform(.84, 1.2)), r=2.4, crown=2.5 if sp != "liveoak" else 4, raised=kh) and s.cl.get("pave", shapely.Polygon()).union(s.cl.get("plaza", shapely.Polygon())).contains(Point(p)): s.put("tree_pit", *p, scale=1., r=.1, yaw=float(math.atan2(*(np.asarray(l.at(min(q + 1, l.length), u)).ravel()[:2] - np.asarray(l.at(q, u)).ravel()[:2])[::-1])), check=False, raised=kh + .03, dry=0)
    def tufts(s):       # hedges and shrubs against houses, sea grape along open edges
        E = shapely.Polygon(); yard = unary_union([s.cl.get("lawn", E), s.cl.get("grass", E)]).buffer(-.35)
        for h in s.houses:
            ring = h.poly.exterior.buffer(0) if False else LineString(h.poly.buffer(1.5, join_style=2).exterior.coords); L = ring.length; q = s.g.uniform(0, 6); kind = s.g.choice(["hedge", "mix", "none"], p=[.38, .42, .20])
            while q < L and kind != "none":
                n = int(s.g.integers(4, 15)); q += s.g.uniform(1, 9)
                for _ in range(n):
                    if kind == "hedge":
                        a, b = ring.interpolate(q), ring.interpolate(min(L, q + 1)); q += 1.0; m = ((a.x + b.x) / 2, (a.y + b.y) / 2)
                        if q < L and s.g.random() < .95 and a.distance(b) > .9 and yard.contains(Point(m)): s.put("hedge", *m, scale=float(s.g.uniform(.94, 1.06)), yaw=math.atan2(b.y - a.y, b.x - a.x), check=False, r=.4, dry=0, raised=.10)
                    else:
                        q += s.g.uniform(.9, 2.6); a = ring.interpolate(min(q, L))
                        if yard.contains(a): s.put(s.pick({"seagrape": 2, "bougainvillea": 1.3, "maquis": 1.6, "palm_sabal": .35}), a.x + s.g.normal(0, .25), a.y + s.g.normal(0, .25), scale=float(s.g.uniform(.35, .75)), r=.5, raised=.10)
        edge = s.soft.difference(s.soft.buffer(-4.5)) if not s.soft.is_empty else E; road = G.main.buffer(24).intersection(s.B) if not G.main.is_empty else E; urban = G.urban
        cause = edge.difference(urban).buffer(0)
        s.scatter(cause, 520, {"seagrape": 6, "maquis": 2, "palm_sabal": .5}, 1.0, clump=15, cut=.42, scale=(.6, 1.25), crown=2)        # the dark green mass behind the causeway barrier
    def run(s):
        s.junc = [j for j in G.juncs if j["area"].intersects(s.B.buffer(20))]; E = shapely.Polygon(); s.rows(); grass, lawn = s.cl.get("grass", E).difference(s.bl.buffer(2.5)).buffer(-1.0), s.cl.get("lawn", E).difference(s.bl.buffer(2.2)).buffer(-1.0)
        s.scatter(grass, 135, {"palm_coconut": 7, "palm_sabal": 1.8, "liveoak": .9, "seagrape": 1.6}, 1.9, clump=24, cut=.40); s.scatter(lawn, 85, {"liveoak": 1.6, "palm_coconut": 1.8, "palm_sabal": 1.6, "palm_royal": .7, "seagrape": 1, "bougainvillea": .5}, 1.6, clump=18); s.scatter(s.cl.get("median", E).buffer(-.7), 150, {"palm_royal": 2, "palm_sabal": 2.5, "palm_coconut": 1}, 2.0, clump=30, cut=.35)
        d = s.cl.get("dune", E).buffer(-.5); s.scatter(d, 420, {"seagrape": 5, "maquis": 1, "palm_sabal": .3}, .9, clump=12, cut=.55, scale=(.4, .95), crown=1.5); s.tufts()
        R = lambda g: [[[x - s.i * T, -y - s.j * T] for x, y in p.exterior.coords] for p in getattr(g, "geoms", [g]) if p.geom_type == "Polygon" and not p.is_empty]; H = lambda g: [[[x - s.i * T, -y - s.j * T] for x, y in h.coords] for p in getattr(g, "geoms", [g]) if p.geom_type == "Polygon" for h in p.interiors]
        L = unary_union([s.cl.get(k, E) for k in ("lawn", "grass", "median")]); m = cm.mask(T, 1024, lawn=R(L), wild=R(s.cl.get("dune", E)), hard=R(s.hard) + R(s.bl.intersection(s.B)) + H(L.union(s.cl.get("dune", E))), trees=s.trees[:900])
        xs = np.linspace(s.i * T, (s.i + 1) * T, 129); ys = -np.linspace(s.j * T, (s.j + 1) * T, 129); X, Y = np.meshgrid(xs, ys); q = np.stack([X.ravel(), Y.ravel()], 1); z = np.asarray(G.H(q)) + 0.; inurb = shapely.contains_xy(s.soft.difference(s.cl.get("dune", E)).buffer(.5), q[:, 0], q[:, 1]) if not s.soft.is_empty else np.zeros(len(q), bool); 
        if inurb.any(): z[inurb] += np.asarray(G.kerb_h(q[inurb]))
        return s.P, m, z.reshape(129, 129).astype("<f4")
def hash_(v): import zlib; return zlib.crc32(str(v).encode())
def one(a):
    (i, j), out, grass = a; t = Tile(i, j); P, m, z = t.run(); P = {} if grass else P; n = sum(len(v) for v in P.values()) // 7
    if not n and not m[..., 0].any() and not m[..., 2].any(): return None
    cm.save(f"{out}/{i}_{j}.png", m); z.tofile(f"{out}/{i}_{j}.h"); json.dump(dict(corner=[i * T, 0, j * T], plants=P, wild="g_dune"), open(f"{out}/{i}_{j}.json", "w")); return [i, j, n]
def main():
    global G, K
    p = argparse.ArgumentParser(); p.add_argument("slug"); p.add_argument("--only"); p.add_argument("--out"); p.add_argument("--grass", action="store_true", help="masks, heights and litter only: the tiles bring their own plants");  a = p.parse_args(); import wg_state; G, K = wg_state.load(a.slug); out = a.out or f"{ROOT}/cache/worlds/{a.slug}/nature"; os.makedirs(out, exist_ok=True); d = G.D["detail_box"]
    todo = [(i, j) for i in range(math.floor(d[0] / T), math.ceil(d[2] / T)) for j in range(math.floor(-d[3] / T), math.ceil(-d[1] / T))]
    if a.only: x0, y0, x1, y1 = map(int, a.only.split(",")); todo = [q for q in todo if x0 <= q[0] <= x1 and y0 <= q[1] <= y1]
    with mp.get_context("fork").Pool(4) as pool: R = [r for r in pool.imap_unordered(one, [(q, out, a.grass) for q in todo]) if r]
    f = f"{out}/index.json"; old = json.load(open(f))["tiles"] if a.only and os.path.exists(f) else []; k = {(r[0], r[1]) for r in R}; json.dump(dict(tile=T, wear=.6, tiles=sorted(R + [r for r in old if (r[0], r[1]) not in k])), open(f, "w")); print(len(R), "tiles,", sum(r[2] for r in R), "plants; most in one tile", max((r[2] for r in R), default=0))
if __name__ == "__main__": main()
