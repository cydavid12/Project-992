"""Plants, grass masks and heights for worldgen's tiles: python3 Runtime/nature/place.py miami [--only x0,y0,x1,y1] [--out cache/worlds/miami/nature]
Per tile: <out>/<x>_<y>.json {"corner": [x, y, z], "plants": {"species|variant": [x, y, z, yaw, scale, hue, dry, ...]}, "wild": species}, <x>_<y>.png mask (cover_mask.py), <x>_<y>.h heights (float32, 129 x 129, 2 m).
Rules come from the photographs (Runtime/recon/FACTS_miami.md): palms in broken groups with gaps and mixed ages, never on a grid; sea grape in masses, not balls; hedges with holes.
Where trees_lidar.py has read a laser scan, palms and trees stand where they really stand, with their measured height and crown width, and hedges and shrubs where the scan found low planting; the species is a choice by kind, size and street, because a scan does not name it. Elsewhere the rules place them.
hue carries the crown width too: 100 x (width / height scale) in its whole part, hue 0 to .99 behind the point; a whole part below 20 means 1."""
import argparse, json, math, multiprocessing as mp, os, sys
import numpy as np, shapely
from shapely.geometry import box, Point, LineString
from shapely.ops import unary_union
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.path[:0] = [os.path.join(ROOT, "Runtime", "worldgen"), os.path.join(ROOT, "World"), os.path.dirname(os.path.abspath(__file__))]
import cover_mask as cm, canopy
T = 256; G = K = LAMPS = OCEAN = ROYAL = DATE = LINE = None; SCAN, VAR = {}, {}; DATE_ROWS = False          # off: date palms cost 68,000 triangles each up close, and with them Brickell needs 1.78 M; first a lighter mesh (API.md, Left to do)
TALL = ('palm_coconut', 'palm_royal', 'palm_sabal', 'palm_date', *canopy.S)
def noise(x, y, s, seed=0):
    x, y = np.asarray(x) / s + seed * 17.3, np.asarray(y) / s - seed * 9.1; i, j = np.floor(x), np.floor(y); f, g = x - i, y - j; f, g = f * f * (3 - 2 * f), g * g * (3 - 2 * g); h = lambda a, b: (np.sin(a * 127.1 + b * 311.7 + seed) * 43758.5453) % 1; return (h(i, j) * (1 - f) + h(i + 1, j) * f) * (1 - g) + (h(i, j + 1) * (1 - f) + h(i + 1, j + 1) * f) * g
class Tile:
    def __init__(s, i, j):
        s.i, s.j = i, j; s.B = box(i * T, -(j + 1) * T, (i + 1) * T, -j * T); s.g = np.random.default_rng([992, i + 5000, j + 5000]); s.cl = G.classes(s.B); s.P = {}; s.spots = np.zeros((0, 3)); s.trees = []; q = SCAN.get(f"{i}_{j}"); s.scan = q["trees"] if q else []; s.low = np.array(q.get("low", []), float).reshape(-1, 3) if q else np.zeros((0, 3)); s.lowseen = LINE.buffer(43) if q and "low" in q and LINE is not None else None; s.cov = np.array([[c == "1" for c in f"{r:016b}"] for r in q["cover"]]) if q else np.zeros((16, 16), bool); E = shapely.Polygon()
        s.flat = s.cl.get("pave", E).union(s.cl.get("plaza", E)); s.near = []
        E = shapely.Polygon(); s.soft = unary_union([s.cl.get(k, E) for k in ("lawn", "grass", "median", "dune")]); s.hard = unary_union([s.cl.get(k, E) for k in ("road", "pave", "parking", "plaza", "concrete", "pooldeck", "pool", "pond", "pitch")]); s.houses = [K.houses[k] for k in K.tree.query(s.B.buffer(10))]; s.bl = unary_union([h.poly for h in s.houses]) if s.houses else E
    def z(s, x, y): p = np.array([[x, y]]); return float(G.H(p)[0])
    def free(s, x, y, r): return not len(s.spots) or np.min(np.hypot(s.spots[:, 0] - x, s.spots[:, 1] - y) - s.spots[:, 2] - r) > 0
    def covered(s, x, y): c, r = int((x - s.i * T) // 16), int((-y - s.j * T) // 16); return 0 <= c < 16 and 0 <= r < 16 and bool(s.cov[r, c])
    def pit(s, x, y, yaw, kh, sp="", grown=0.):          # grown: crown width in metres; old broad-leaved trees have lifted the paving, young ones and palms stand in a neat opening
        p = Point(x, y); u = canopy.frac(round(x, 1), round(y, 1), "root")
        if sp in canopy.S and grown > 6.5 and u < min(.85, (grown - 5) * .14) and s.flat.contains(p) and (s.bl.is_empty or s.bl.distance(p) > 2.0):
            a = shapely.ops.nearest_points(G.car, p)[0]; far = a.distance(p); yaw = math.atan2(y - a.y, x - a.x) - math.pi / 2 if .1 < far < 9 else yaw
            if far > .9 and s.flat.contains(LineString([(x, y), (x - 1.2 * math.sin(yaw), y + 1.2 * math.cos(yaw))])): s.put("root_heave", x, y, v=int(canopy.draw({0: 4, 1: 3, 2: 2, 3: 2 if grown > 11 else .3}, u * 7 % 1)), r=.1, yaw=yaw, check=False, raised=kh + .03, dry=0); return
        if s.flat.contains(Point(x, y)): s.put("tree_pit", x, y, scale=1., r=.1, yaw=yaw, check=False, raised=kh + .03, dry=0)
    def link(s, p):          # the named street a tree belongs to
        if not hasattr(s, "ways"): s.ways = [l for l in G.links if l.name and l.kind != "service" and l.poly.intersects(s.B.buffer(30))]
        return min(s.ways, key=lambda l: l.poly.distance(p), default=None)
    def side(s, l, p):
        if l is None: return 0
        a, b = np.ravel(l.at(0., 0))[:2], np.ravel(l.at(l.length, 0))[:2]; return int((b[0] - a[0]) * (p.y - a[1]) > (b[1] - a[1]) * (p.x - a[0]))
    def heading(s, p):       # of the nearest street, for the opening in the paving
        if not s.near: s.near = [LineString([np.ravel(l.at(q, 0))[:2] for q in np.linspace(0, l.length, max(2, int(l.length / 8)))]) for l in G.links if l.length > 2 and l.poly.intersects(s.B.buffer(30))] or [LineString([(0, 0), (1, 0)])]
        l = min(s.near, key=p.distance); q = l.project(p); a, b = l.interpolate(max(0, q - 1)), l.interpolate(min(l.length, q + 1)); return math.atan2(b.y - a.y, b.x - a.x)
    def measured(s):         # the scan's trees: place, height and crown width are real; species by kind, height and street
        last = []
        for x, y, h, w, kind, _ in s.scan:
            p = Point(x, y); flat = s.flat.contains(p); need = .95 if flat else .55; d = G.car.distance(p)
            if d < need:         # room for the trunk and its opening behind the kerb
                a = shapely.ops.nearest_points(G.car.intersection(p.buffer(6)).buffer(need + .02).boundary, p)[0]
                if a.distance(p) > 2: continue
                p = a
            if LAMPS is not None:
                e, k = LAMPS.query([p.x, p.y])
                if e < .9: v = (np.array([p.x, p.y]) - LAMPS.data[k]) / max(e, .01) if e > .05 else np.array([1., 0]); a = Point(LAMPS.data[k] + v * .95); p = a if G.car.distance(a) > .5 else p
            wall = s.bl.distance(p) if not s.bl.is_empty else 99.; x, y = p.x, p.y
            if G.car.contains(p) or wall < .8: continue
            g, n = s.g, float(noise(x, y, 45, 5)) + s.g.normal(0, .10)
            if kind == "broad": l = s.link(p); sp = canopy.choose(l.name if l else "", s.side(l, p), x, y, h, w, VAR, OCEAN.contains(p), not flat)
            elif OCEAN.contains(p): sp = "palm_coconut" if g.random() < (.93 if h > 6 else .75) else "palm_sabal"
            elif ROYAL.contains(p) and h > 7: sp = "palm_royal"          # Biscayne Boulevard: rows of royal palms in the photographs of 2015 and 2019
            elif DATE_ROWS and DATE.contains(p) and w > 4: sp = "palm_date" if n < .62 else "palm_sabal"          # Brickell Avenue's median: date palms among the trees (photograph of 2019)
            else: sp = ("palm_sabal" if n > .42 else "palm_coconut") if h < 7.5 else "palm_royal" if n > .60 and h > 8.5 else "palm_sabal" if n > .40 and h < 12 else "palm_coconut"
            V = VAR[sp]; sc = np.array([h / v[0] for v in V]); f = np.exp(-(np.log(sc) / .16) ** 2 - (np.log(np.clip(sc, .6, 1.45) * [v[1] for v in V] / max(w, 1)) / (.35 if kind == "broad" else .6)) ** 2) * ([1, 1, .3 if h > 6.5 else 1, .8]) + 1e-9      # nearest in height, then in crown width; the same model rarely twice side by side
            for a, b, v, q in last[-40:]: f[v] *= .3 if q == sp and math.hypot(a - x, b - y) < 11 else 1
            v = int(g.choice(4, p=f / f.sum())); k = float(np.clip(sc[v], .5, 1.8 if kind == "broad" else 1.5)); room = min(w, 2 * wall + (2. if kind == "broad" else 3.5)); wide = float(np.clip(room / (V[v][1] * k), *((.55, 1.7) if kind == "broad" else (.8, 1.25)))); last.append((x, y, v, sp)); kh = float(np.ravel(G.kerb_h(np.array([[x, y]])))[0])
            if s.put(sp, x, y, v=v, scale=k, wide=wide, r=1.4 if kind == "palm" else 2.2, crown=min(6., w / 2), raised=kh, check=False, yaw=g.normal(0, .7) if sp == "palm_coconut" else None, dry=max(0., g.normal(.06, .16)), real=True): s.pit(x, y, s.heading(p), kh, sp, V[v][1] * k * wide)
    def put(s, sp, x, y, scale=1., v=None, r=1.2, yaw=None, check=True, dry=None, raised=0., crown=0., real=False, wide=1.):
        if not real and s.lowseen is not None and sp not in TALL and sp not in ("tree_pit", "root_heave") and s.covered(x, y) and s.lowseen.contains(Point(x, y)): return False       # the scan knows the low planting beside the path
        if not real and s.covered(x, y):
            if sp in TALL: return False                    # the scan knows every tree here
            if sp == "seagrape": scale = min(scale, .65)      # what the scan did not see is low
        if not s.B.contains(Point(x, y)) or check and not s.free(x, y, r): return False
        g = s.g; v = int(g.choice(4, p=[.34, .3, .2, .16])) if v is None else v
        if yaw is None: yaw = g.normal(0, .5) if sp in ("palm_coconut",) else g.uniform(0, 2 * math.pi)          # the trade wind blows from the east: coconut crowns comb toward the west
        if sp == "palm_coconut": yaw += math.pi
        s.P.setdefault(f"{sp}|{v}", []).extend([round(x - s.i * T, 2), round(s.z(x, y) + raised - .03, 3), round(-y - s.j * T, 2), round(yaw, 3), round(scale, 3), round((round(wide * 100) if wide != 1 else 0) + min(.99, float(g.random())), 2), round(float(max(0, g.normal(.04, .13)) if dry is None else dry), 2)]); s.spots = np.vstack([s.spots, [x, y, r]])
        if crown: s.trees.append((x - s.i * T, -y - s.j * T, crown))
        return True
    def pick(s, mix): k = list(mix); w = np.array([mix[a] for a in k], float); return k[int(s.g.choice(len(k), p=w / w.sum()))]
    def scatter(s, poly, per_ha, mix, r, clump=22., cut=.45, scale=(.8, 1.2), crown=3.):       # clumped by noise: groups and clearings
        if poly.is_empty: return
        n = s.g.poisson(poly.area / 1e4 * per_ha * 2.2); b = poly.bounds; q = s.g.uniform([b[0], b[1]], [b[2], b[3]], (int(n * max(1, (b[2] - b[0]) * (b[3] - b[1]) / max(poly.area, 1))) + 1, 2)); q = q[shapely.contains_xy(poly, q[:, 0], q[:, 1])][:n]
        for x, y in q:
            if noise(x, y, clump, 3) > cut + .18 * s.g.normal(): sp = s.pick(mix); sp = s.broad("", (int(x // 70), int(y // 70))) if sp == "liveoak" else sp; s.put(sp, x, y, s.g.uniform(*scale), r=r, crown=crown, raised=.12)
    def broad(s, street, key): k = canopy.draw(canopy.street(street), canopy.frac(street, *key)); return k if not VAR or k in VAR else "liveoak"
    def rows(s):         # street trees: along the pavement behind the kerb, in runs of unequal length with gaps, two to four species mixed
        for l in G.links:
            if l.kind == "service" or getattr(l, "bridge", False) or not l.poly.intersects(s.B): continue
            nm = l.name or ""; ocean = "Ocean" in nm; g = np.random.default_rng([abs(hash_(l.id)), 7]); urban = getattr(l, "urban", True)
            mix = {"palm_coconut": 6, "palm_sabal": 1.2, "palm_royal": .3} if ocean else {"palm_royal": 3, "palm_coconut": 2, "liveoak": 1} if "5th" in nm or "Washington" in nm else {"palm_coconut": 2, "palm_sabal": 1.6, "liveoak": 2.2, "palm_royal": .8}
            for side in (-1, 1):
                q = 4 + g.uniform(0, 8); run = 0; sp = s.pick(mix)
                while q < l.length - 5:
                    if run <= 0:
                        run = int(g.integers(2, 9)); q += g.choice([0, 0, 9, 22]); k = list(mix); w = np.array([mix[a] for a in k], float); sp = k[int(g.choice(len(k), p=w / w.sum()))]; shade = sp == "liveoak"
                        if shade: sp = s.broad(nm, (l.id, side)); run = max(run, int(g.integers(6, 16)))          # shade trees were planted by the block: one kind, crowns that touch
                    st = canopy.SPACE[sp] * g.uniform(.88, 1.16) if sp in canopy.S else {"palm_royal": 9}.get(sp, 7.5) * g.uniform(.7, 1.45); q += st; run -= 1
                    if q >= l.length - 5 or g.random() < (.05 if sp in canopy.S else .10): continue
                    u = float(np.interp(q, l.s, l.ul if side < 0 else l.ur)); p = np.asarray(l.at(q, u + side * (1.05 + abs(g.normal(0, .12))))).ravel()[:2]
                    if not s.B.contains(Point(p)) or G.car.contains(Point(p)) or s.bl.distance(Point(p)) < (1.5 if sp.startswith("palm") else 3.2) or any(j["area"].distance(Point(p)) < 5 for j in s.junc): continue
                    kh = float(np.ravel(G.kerb_h(p[None]))[0])
                    if LAMPS is not None and LAMPS.query(p)[0] < 1.3: continue
                    if s.put(sp, *p, v=int(g.choice(4, p=[.42, .36, .0, .22])), scale=float(g.uniform(.84, 1.2)), r=2.4, crown=2.5 if sp not in canopy.S else 4, raised=kh): s.pit(*p, float(math.atan2(*(np.asarray(l.at(min(q + 1, l.length), u)).ravel()[:2] - np.asarray(l.at(q, u)).ravel()[:2])[::-1])), kh, sp, VAR[sp][0][1] if sp in VAR else 0.)
    def lowly(s):        # hedges, shrubs and high ground cover, square metre by square metre from the scan: clipped hedge to 1.35 m, sea grape above
        if not len(s.low): return
        from scipy.spatial import cKDTree
        k = s.low; t = cKDTree(k[:, :2]); done = np.zeros(len(k), bool)
        for i in np.argsort(-k[:, 2]):
            if done[i]: continue
            x, y, h = k[i]; q = np.array(t.query_ball_point([x, y], 3.2)); a = k[q, :2] - k[q, :2].mean(0); yaw = 0. if len(q) < 3 else float(math.atan2(*np.linalg.eigh(a.T @ a)[1][:, 1][::-1])); p = Point(x, y)
            if G.car.distance(p) < .35 or s.bl.distance(p) < .3: continue
            if h > 1.35:
                near = np.array(t.query_ball_point([x, y], 1.3 + .3 * h)); done[near] = True; V = VAR["seagrape"]; v = int(s.g.choice(4, p=[.4, .3, .05, .25])); c = h * 1.05 / V[v][0]; s.put("seagrape", x, y, v=v, scale=c, wide=float(np.clip(2 * (1.3 + .3 * h) / (V[v][1] * c), .8, 1.7)), check=False, r=.5, crown=1.2, real=True, raised=.1)
            else:
                near = np.array(t.query_ball_point([x, y], .8)); done[near] = True; c = max(.28, h * 1.04 / 1.18); s.put("hedge", x + s.g.normal(0, .06), y + s.g.normal(0, .06), v=int(s.g.choice(4, p=[.36, .34, .24, .06])), scale=round(c, 3), wide=round(1.12 / c, 2), yaw=yaw, check=False, r=.4, dry=0, real=True, raised=.1)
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
        s.junc = [j for j in G.juncs if j["area"].intersects(s.B.buffer(20))]; E = shapely.Polygon(); s.measured(); s.lowly(); s.rows(); grass, lawn = s.cl.get("grass", E).difference(s.bl.buffer(2.5)).buffer(-1.0), s.cl.get("lawn", E).difference(s.bl.buffer(2.2)).buffer(-1.0)
        s.scatter(grass, 135, {"palm_coconut": 7, "palm_sabal": 1.8, "liveoak": .9, "seagrape": 1.6}, 1.9, clump=24, cut=.40); s.scatter(lawn, 85, {"liveoak": 1.6, "palm_coconut": 1.8, "palm_sabal": 1.6, "palm_royal": .7, "seagrape": 1, "bougainvillea": .5}, 1.6, clump=18); s.scatter(s.cl.get("median", E).buffer(-.7), 150, {"palm_royal": 2, "palm_sabal": 2.5, "palm_coconut": 1}, 2.0, clump=30, cut=.35)
        d = s.cl.get("dune", E).buffer(-.5); s.scatter(d, 420, {"seagrape": 5, "maquis": 1, "palm_sabal": .3}, .9, clump=12, cut=.55, scale=(.4, .95), crown=1.5); s.tufts()
        R = lambda g: [[[x - s.i * T, -y - s.j * T] for x, y in p.exterior.coords] for p in getattr(g, "geoms", [g]) if p.geom_type == "Polygon" and not p.is_empty]; H = lambda g: [[[x - s.i * T, -y - s.j * T] for x, y in h.coords] for p in getattr(g, "geoms", [g]) if p.geom_type == "Polygon" for h in p.interiors]
        L = unary_union([s.cl.get(k, E) for k in ("lawn", "grass", "median")]); m = cm.mask(T, 1024, lawn=R(L), wild=R(s.cl.get("dune", E)), hard=R(s.hard) + R(s.bl.intersection(s.B)) + H(L.union(s.cl.get("dune", E))), trees=s.trees)
        xs = np.linspace(s.i * T, (s.i + 1) * T, 129); ys = -np.linspace(s.j * T, (s.j + 1) * T, 129); X, Y = np.meshgrid(xs, ys); q = np.stack([X.ravel(), Y.ravel()], 1); z = np.asarray(G.H(q)) + 0.; inurb = shapely.contains_xy(s.soft.difference(s.cl.get("dune", E)).buffer(.5), q[:, 0], q[:, 1]) if not s.soft.is_empty else np.zeros(len(q), bool); 
        if inurb.any(): z[inurb] += np.asarray(G.kerb_h(q[inurb]))
        return s.P, m, z.reshape(129, 129).astype("<f4")
def hash_(v): import zlib; return zlib.crc32(str(v).encode())
def one(a):
    (i, j), out, grass = a; t = Tile(i, j); P, m, z = t.run(); P = {} if grass else P; n = sum(len(v) for v in P.values()) // 7
    if not n and not m[..., 0].any() and not m[..., 2].any(): return None
    cm.save(f"{out}/{i}_{j}.png", m); z.tofile(f"{out}/{i}_{j}.h"); json.dump(dict(corner=[i * T, 0, j * T], plants=P, wild="g_dune"), open(f"{out}/{i}_{j}.json", "w")); return [i, j, n]
def scan(slug):              # measured trees, sizes of the plant models and the lamps that stand already; each may be missing
    global SCAN, VAR, LAMPS, OCEAN, ROYAL, DATE, LINE
    import trees_lidar; f = f"{ROOT}/cache/nature/built/species.json"; VAR = {k: v["var"] for k, v in json.load(open(f)).items() if "var" in v} if os.path.exists(f) else {}; SCAN = trees_lidar.load(slug) if VAR else {}
    print(sum(len(q["trees"]) for q in SCAN.values()), "trees from the laser scan" if SCAN else "no laser scan trees: python3 Runtime/nature/trees_lidar.py " + slug)
    along = lambda name, r: unary_union([l.poly for l in G.links if name in (l.name or "")] or [shapely.Polygon()]).buffer(r); OCEAN, ROYAL, DATE = along("Ocean Drive", 150), along("Biscayne Boulevard", 16), along("Brickell Avenue", 9); [shapely.prepare(q) for q in (OCEAN, ROYAL, DATE)]
    f = f"{ROOT}/{G.D.get('path', '')}"; LINE = LineString([(v[0], -v[2]) for v in json.load(open(f))["line"]]) if os.path.isfile(f) else None; shapely.prepare(G.car)
    if os.path.exists(f"{ROOT}/cache/worldgen/{slug}/props.pkl"):      # planned once by the street track; not worth a minute when it is not there
        sys.path.append(f"{ROOT}/Runtime/streets"); import wg_props; from scipy.spatial import cKDTree
        q = [i[1][:2] for i in wg_props.Props(G, K).items if i[0].startswith(("lamp", "signal", "sign_", "street_names", "bus_shelter", "cabinet", "hydrant"))]; LAMPS = cKDTree(np.array(q)) if q else None
def main():
    global G, K
    p = argparse.ArgumentParser(); p.add_argument("slug"); p.add_argument("--only"); p.add_argument("--out"); p.add_argument("--grass", action="store_true", help="masks, heights and litter only: the tiles bring their own plants");  a = p.parse_args(); import wg_state; G, K = wg_state.load(a.slug); scan(a.slug); out = a.out or f"{ROOT}/cache/worlds/{a.slug}/nature"; os.makedirs(out, exist_ok=True); d = G.D["detail_box"]
    todo = [(i, j) for i in range(math.floor(d[0] / T), math.ceil(d[2] / T)) for j in range(math.floor(-d[3] / T), math.ceil(-d[1] / T))]
    if a.only: x0, y0, x1, y1 = map(int, a.only.split(",")); todo = [q for q in todo if x0 <= q[0] <= x1 and y0 <= q[1] <= y1]
    with mp.get_context("fork").Pool(4) as pool: R = [r for r in pool.imap_unordered(one, [(q, out, a.grass) for q in todo]) if r]
    f = f"{out}/index.json"; old = json.load(open(f))["tiles"] if a.only and os.path.exists(f) else []; k = {(r[0], r[1]) for r in R}; json.dump(dict(tile=T, wear=.6, tiles=sorted(R + [r for r in old if (r[0], r[1]) not in k])), open(f, "w")); print(len(R), "tiles,", sum(r[2] for r in R), "plants; most in one tile", max((r[2] for r in R), default=0))
if __name__ == "__main__": main()
