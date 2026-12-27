"""The plants of a district: placed by rt/nature (Runtime/nature/place.py, the only planter), completed and cleaned here, and stored where the app's own loader (res://nature/nature_world.gd) reads them: cache/worlds/<slug>/nature.

    python3 Runtime/worldgen/wg_nature.py miami place    place.py, tiles near the path -> cache/worldgen/<slug>/nature_raw, then the rules below -> cache/worldgen/<slug>/plants.json
    python3 Runtime/worldgen/wg_nature.py miami write    without the plants that wg_seen.py never saw -> cache/worlds/<slug>/nature
What is added or changed: palm rows in causeway medians where the laser scan knows no tree, the sea grape mass between a causeway barrier and the water, open views of the water ("water_views" of the district), nothing on a road.
"""
import json
import math
import os
import shutil
import sys

import numpy as np
import shapely
from shapely.geometry import LineString, Point

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wg_common as C                                                      # noqa: E402

T = 256
TALL = ("palm_coconut", "palm_royal", "palm_sabal", "palm_date", "liveoak")


def sizes():
    f = os.path.join(C.ROOT, "cache", "nature", "built", "species.json")
    return {k: (v["height"], v["radius"]) for k, v in json.load(open(f)).items() if "height" in v} if os.path.exists(f) else {}


def rows(slug):
    """[name, x east, y north, z, scale] of every plant after `place`."""
    f = C.out(slug, "plants.json")
    return [(q[0], q[1], q[2], q[3], q[5]) for q in json.load(open(f))] if os.path.exists(f) else []


def view_strips(G):
    """Ground between road and water, on the driver's right, that stays open."""
    v = G.D.get("water_views")
    line = C.path_line(G.D)
    if not v or line is None:
        return shapely.Polygon()
    from shapely.ops import substring
    out = []
    for a, b in v["km"]:
        s = substring(line, a * 1000, b * 1000)
        out.append(s.buffer(-v.get("reach", 45), single_sided=True))        # negative: right of the line
    return shapely.union_all(out)


def lanes(slug):
    """Mark of the roads the plants were placed for (they already give way to the set path; wg_clear.py looks at the path itself)."""
    import hashlib
    import wg_state
    G, _ = wg_state.load(slug)
    h = hashlib.md5(shapely.to_wkb(shapely.set_precision(G.car, .05).normalize()))
    return h.hexdigest()


def fresh(slug):
    f = C.out(slug, "plants.for")
    if not (os.path.exists(f) and os.path.exists(C.out(slug, "plants.json")) and open(f).read() == lanes(slug)):
        print("plants: the roads have changed, they are placed again")
        sys.exit(1)


def place(slug):
    import wg_state
    raw = C.out(slug, "nature_raw", "x")[:-2]
    G, K = wg_state.load(slug)
    sys.path.append(os.path.join(C.ROOT, "Runtime", "nature"))
    import multiprocessing as mp

    import place as planter
    planter.G, planter.K = G, K
    sys.path.append(os.path.join(C.ROOT, "Runtime", "streets"))
    import wg_props
    PR = wg_props.Props(G, K)                                              # lamps and signs are planned first: rt/nature keeps clear of them
    planter.scan(slug)
    line = C.path_line(G.D)
    b, sf = G.D["detail_box"], os.path.join(C.HERE, "seen_%s.json" % slug)
    todo = [(i, j) for i in range(math.floor(b[0] / T), math.ceil(b[2] / T)) for j in range(math.floor(-b[3] / T), math.ceil(-b[1] / T))]
    if line is not None and os.path.exists(sf):                             # the app loads plants up to 420 m away; no ground in sight, no plants
        ground = json.load(open(sf))["tiles"]
        todo = [q for q in todo if "%d_%d" % q in ground and line.distance(shapely.box(q[0] * T, -(q[1] + 1) * T, (q[0] + 1) * T, -q[1] * T)) < 430]
    since = max(os.path.getmtime(p) for p in (C.out(slug, "state.pkl"), planter.__file__))
    done = lambda q: os.path.exists("%s/%d_%d.json" % (raw, *q)) and os.path.getmtime("%s/%d_%d.json" % (raw, *q)) > since
    go = [q for q in todo if not done(q)]                                  # an interrupted run goes on where it was
    print(len(todo), "tiles for rt/nature,", len(go), "to do", flush=True)
    with mp.get_context("fork").Pool(4) as pool:
        for n, _ in enumerate(pool.imap_unordered(planter.one, [(q, raw, False) for q in go]), 1):
            if n % 20 == 0:
                print(n, "of", len(go), flush=True)
    todo = [[*q, 0] for q in todo if done(q)]
    json.dump(dict(tile=T, wear=.6, tiles=todo), open(raw + "/index.json", "w"))
    R = []
    for i, j, _ in json.load(open(raw + "/index.json"))["tiles"]:
        for k, v in json.load(open("%s/%d_%d.json" % (raw, i, j)))["plants"].items():
            for s in range(0, len(v), 7):
                R.append([k, v[s] + i * T, -(v[s + 2] + j * T), *[v[s + q] for q in (1, 3, 4, 5, 6)]])        # name, x, y, z, yaw, scale, hue, dry
    n0 = len(R)
    xy = np.array([q[1:3] for q in R])
    pit = np.array([q[0].startswith("tree_pit") for q in R])
    car = G.car.buffer(.12)
    shapely.prepare(car)
    decks = G.bridge_poly.buffer(1.0)
    shapely.prepare(decks)
    view = view_strips(G)
    shapely.prepare(view)
    H = sizes()
    high = np.array([H.get(q[0].split("|")[0], (2, 1))[0] * q[5] > .8 for q in R])
    on, deck, open_ = [shapely.contains_xy(g, xy[:, 0], xy[:, 1]) for g in (car, decks, view)]
    drop = on & ~pit | deck | open_ & high
    print("placed by rt/nature:", n0, "| on a road:", int((on & ~pit).sum()), "| on or under a deck:", int(deck.sum()), "| in the open views of the water:", int((open_ & high).sum()))
    R = [q for q, d in zip(R, drop) if not d]
    # ---- what rt/nature does not know
    from scipy.spatial import cKDTree
    tall = cKDTree([q[1:3] for q in R if q[0].split("|")[0] in TALL])
    low = cKDTree([q[1:3] for q in R if q[0].startswith("seagrape")] or [[1e9, 1e9]])
    f = os.path.join(C.ROOT, "cache", "nature", "trees", slug + ".json")
    scan = json.load(open(f))["tiles"] if os.path.exists(f) else {}

    def covered(p):
        i, j = math.floor(p[0] / T), math.floor(-p[1] / T)
        q = scan.get("%d_%d" % (i, j))
        return bool(q) and bool(q["cover"][int((-p[1] - j * T) // 16)] >> (15 - int((p[0] - i * T) // 16)) & 1)
    new = []

    def put(sp, p, r, scale):
        z = float(G.H(np.array([p]))[0]) - .04
        new.append([sp + "|%d" % r.integers(4), float(p[0]), float(p[1]), round(z, 3), round(float(r.uniform(0, math.tau)), 3), round(float(scale), 3), round(float(r.random()), 2), round(float(r.beta(1.6, 5)), 2)])
    known = 0
    for l in G.links:                                                      # palm row in the median, every 15 to 20 m (aerial photographs, rt/streets)
        if l.name in G.D.get("concrete_streets", []) and not l.bridge and l.oneway:
            r = C.rng(G.seed, l.id, "row")
            s = r.uniform(2, 15)
            while s < l.length:
                p = l.at(s, float(np.interp(s, l.s, l.ul)) - 2.2)
                s += r.uniform(15, 20)
                if not G.median.contains(Point(p)) or car.contains(Point(p)) or decks.contains(Point(p)):
                    continue
                if covered(p):                                             # the scan has seen this median: its palms are already there, its gaps are real
                    known += 1
                elif tall.query(p)[0] > 9:
                    put(str(r.choice(["palm_coconut", "palm_royal", "palm_sabal"], p=[.55, .3, .15])), p, r, np.clip(r.normal(1, .17), .62, 1.4))
    palms = len(new)
    # the dark mass of sea grape and mangrove behind the causeway barrier (Runtime/recon/FACTS_miami.md)
    L = [l for l in G.links if l.kind in ("trunk", "motorway", "trunk_link", "motorway_link") and not l.urban and not l.bridge]
    side = shapely.union_all([l.poly.buffer(16) for l in L]) if L else shapely.Polygon()
    for g in (G.car.buffer(1.9), G.shoulder.buffer(1.3), G.median, G.paved, G.urban, decks, view, shapely.union_all([K.houses[k].poly.buffer(2) for k in K.tree.query(side)] or [shapely.Polygon()])):
        side = side.difference(g)
    side = side.intersection(G.land)
    side = side.difference(shapely.union_all([ln.buffer(w / 2 + 1.2) for ln, w in G.paths if ln.distance(side) < 1] or [shapely.Polygon()]))
    for g in getattr(side, "geoms", [side]):
        if g.area < 25:
            continue
        shapely.prepare(g)
        r = C.rng(G.seed, "grape", round(g.centroid.x), round(g.centroid.y))
        x0, y0, x1, y1 = g.bounds
        q = np.stack([r.uniform(x0, x1, int((x1 - x0) * (y1 - y0) * .3)), r.uniform(y0, y1, int((x1 - x0) * (y1 - y0) * .3))], 1)
        q = q[shapely.contains_xy(g, q[:, 0], q[:, 1])]
        q = q[r.random(len(q)) < .25 + .75 * (.5 + .5 * np.sin(q[:, 0] * .11 + 1.7 * np.sin(q[:, 1] * .07)) * np.cos(q[:, 1] * .09))]
        grid = {}
        for p in q:
            c = (int(p[0] // 1.3), int(p[1] // 1.3))
            if low.query(p)[0] < 1.3 or any(math.hypot(x - p[0], y - p[1]) < 1.3 for a in (-1, 0, 1) for b in (-1, 0, 1) for x, y in grid.get((c[0] + a, c[1] + b), ())):
                continue
            grid.setdefault(c, []).append(p)
            put("seagrape", p, r, np.clip(r.normal(.62, .16), .35, 1) if covered(p) else np.clip(r.normal(.95, .25), .5, 1.6))      # what the scan does not list as a tree is low
    import wg_buildings
    style = wg_buildings.own(slug)
    if hasattr(style, "greens"):                                           # palms and shrubs in beds the place itself builds (Runtime/places/<slug>/style.py)
        mine = style.greens(K, PR)
        if mine:                                                           # wild plants give way to them
            t = cKDTree([p for _, p, _ in mine])
            R = [q for q in R if t.query(q[1:3])[0] > (2.6 if q[0].split("|")[0] in TALL else .8)]
        for sp, p, scale in mine:
            put(sp, p, C.rng(G.seed, "own green", round(float(p[0]), 1), round(float(p[1]), 1)), scale)
    print("added:", palms, "palms in medians (%d places left as scanned)," % known, len(new) - palms, "sea grape beside the causeways")
    R += new
    json.dump(R, open(C.out(slug, "plants.json"), "w"))
    open(C.out(slug, "plants.for"), "w").write(lanes(slug))
    return R


GAP = {"oo": 10.0, "op": 6.0, "pp": 5.0, "grape": 2.4}                     # least metres between two live oaks, an oak and a palm, two palms; sea grape: times its scale


def thin(R):
    """True for every plant that stays. The laser scan splits one crown into several trees and lists what stands in a private garden behind the row: planted as they are, crowns stood in each other, hid the city and cost the most time of all.
    The tallest is chosen first, then whoever has a real street's distance to all chosen before. A tree pit goes with its tree. The same input gives the same answer."""
    from scipy.spatial import cKDTree
    xy = np.array([q[1:3] for q in R], float).reshape(-1, 2)
    kind = np.array([q[0].split("|")[0] for q in R])
    sc = np.array([q[5] for q in R], float)
    keep = np.ones(len(R), bool)
    H = sizes()
    for group in (np.flatnonzero(np.isin(kind, TALL)), np.flatnonzero(kind == "seagrape")):
        if len(group) < 2:
            continue
        high = np.array([H.get(kind[i], (9, 3))[0] for i in group]) * sc[group]
        t = cKDTree(xy[group])
        oak = kind[group] == "liveoak"
        grape = kind[group[0]] == "seagrape"
        gone, chosen = np.zeros(len(group), bool), np.zeros(len(group), bool)
        for a in np.lexsort((xy[group, 1], xy[group, 0], -np.round(high, 1))):
            if gone[a]:
                continue
            chosen[a] = True
            for b in t.query_ball_point(xy[group[a]], 10.0 if not grape else 6.0):
                d = math.hypot(*(xy[group[a]] - xy[group[b]]))
                need = GAP["grape"] * (sc[group[a]] + sc[group[b]]) / 2 if grape else GAP["oo" if oak[a] and oak[b] else "op" if oak[a] or oak[b] else "pp"]
                if not chosen[b] and d < need:
                    gone[b] = True
        keep[group[gone]] = False
    left, out = np.flatnonzero(keep & np.isin(kind, TALL)), np.flatnonzero(~keep & np.isin(kind, TALL))
    pits = np.flatnonzero(kind == "tree_pit")
    if len(pits) and len(out):
        near = cKDTree(xy[left]).query(xy[pits])[0] if len(left) else np.full(len(pits), 1e9)
        keep[pits[(cKDTree(xy[out]).query(xy[pits])[0] < 1) & (near > 1)]] = False
    return keep


CAUSEWAY = ("trunk", "motorway", "trunk_link", "motorway_link")


def groom(R, G):
    """The green beside a causeway as a roads department keeps it. The sea grape stood there as one unbroken wall of one height, close behind the barrier, on both sides. Along the road now follow each other:
    left to grow (low in front, high behind), open (nothing but a bush here and there: the water shows), and cut (a clipped hedge along the barrier, bushes behind it). Other plants stay as they are.
    R: rows [name|variant, x, y, z, yaw, scale, hue, dry]. Returns the new rows. The same input gives the same answer."""
    from scipy.spatial import cKDTree
    L = [l for l in G.links if l.kind in CAUSEWAY and (not l.urban or l.kind.startswith("motorway")) and not l.bridge]          # the motorway through the town has the same barriers
    grape = np.array([i for i, q in enumerate(R) if q[0].startswith("seagrape")], int)
    if not L or not len(grape):
        return R
    from shapely.strtree import STRtree
    lines = [LineString(l.p) for l in L]
    tree = STRtree(lines)
    xy = np.array([R[i][1:3] for i in grape], float)
    pt = shapely.points(xy)
    a, b = tree.query_nearest(pt, max_distance=45, all_matches=False)
    far = shapely.distance(G.car, pt)
    # one course per place, not per link: links are split at every junction, and both sides of one road change at different places
    wave = lambda p, k: float(np.sin(p[0] / 23.0 + k) + np.sin(p[1] / 31.0 + 2.1 * k) + .8 * np.sin((p[0] + p[1]) / 13.0 + 4.7 * k)) / 2.8
    kind = lambda l, side, s: (lambda w: "open" if w > .30 else "cut" if w < -.33 else "wild")(wave(l.at(s, 0.0), 1.0 + 1.9 * side))
    out, rows, count = set(), {}, dict(open=0, cut=0, wild=0)
    for n, j in zip(a, b):
        if far[n] > 14:
            continue
        l = L[j]
        s = lines[j].project(pt[n])
        q = np.asarray(l.at(s, 1.0)) - np.asarray(l.at(s, 0.0))              # to the side of growing u
        side = int(np.dot(xy[n] - np.asarray(l.at(s, 0.0)), q) > 0)
        k, i, r = kind(l, side, s), int(grape[n]), C.rng(G.seed, "groom", round(xy[n][0] * 10), round(xy[n][1] * 10))
        count[k] += 1
        p = list(R[i])
        if k == "open" and r.random() < .88 or k == "cut" and far[n] < 4.2:
            out.add(i)
            continue
        top = np.interp(far[n], [1.5, 5, 10], [.42, .72, 1.25])              # the nearer to the barrier, the lower: 1.6 m in front, up to 4.5 m behind
        p[5] = round(float(min(p[5], top * r.uniform(.72, 1.1)) if k != "open" else p[5] * .55), 3)
        rows[i] = p
    new = []
    ok = cKDTree(xy)                                                        # a hedge only stands where the planting had already allowed a bush
    G_ = [G.car.buffer(.75), G.bridge_poly.buffer(1.0)]
    for g in G_:
        shapely.prepare(g)
    for l, line in zip(L, lines):
        for side in (0, 1):
            r = C.rng(G.seed, l.id, "hedge", side)
            for s in np.arange(.7, line.length, 1.34):
                if kind(l, side, s) != "cut":
                    continue
                u = float(np.interp(s, l.s, l.ur if side else l.ul)) + (1.9 if side else -1.9)
                p, t = np.asarray(l.at(s, u), float), np.asarray(l.at(min(s + .5, line.length), u), float) - np.asarray(l.at(max(s - .5, 0), u), float)
                if ok.query(p)[0] > 3.2 or any(shapely.contains_xy(g, *p) for g in G_):
                    continue
                new.append(["hedge|%d" % (3 if r.random() < .06 else r.integers(3)), float(p[0]), float(p[1]), round(float(G.H(np.array([p]))[0]) - .04, 3), round(math.atan2(t[1], t[0]) % math.tau, 3), round(float(r.uniform(.94, 1.0)), 3), 140 + round(float(r.random()) * .98, 2), .1])          # 140: crown width in per cent, a module 1.4 m long
    if new:                                                                 # links run beside each other: no hedge twice in one place
        h = np.array([q[1:3] for q in new])
        gone = set()
        for i, near in enumerate(cKDTree(h).query_ball_point(h, 1.0)):
            if i not in gone:
                gone.update(q for q in near if q > i)
        new = [q for i, q in enumerate(new) if i not in gone]
    print("beside the causeways:", count, "|", len(out), "sea grape out, height of", len(rows), "set,", round(len(new) * 1.34), "m of clipped hedge")
    return [rows.get(i, q) for i, q in enumerate(R) if i not in out] + new


def write(slug):
    R = json.load(open(C.out(slug, "plants.json")))
    f = C.out(slug, "seen_plants.npz")
    keep = np.ones(len(R), bool)
    if os.path.exists(f):
        S = np.load(f)
        if len(S["near"]) == len(R):
            keep = S["near"] < 1e8
            line = C.path_line(C.district(slug))                           # beside the road also what stands behind the picture: its shadow falls into it
            pt = shapely.points(np.array([q[1:3] for q in R]))
            keep |= shapely.distance(line, pt) < 30
        else:
            print("the visibility list belongs to other plants: all are kept")
    import wg_state
    G, K = wg_state.load(slug)
    inside = np.unique(K.tree.query(shapely.points(np.array([q[1:3] for q in R])), predicate="within")[0])
    keep[inside] = False
    i = np.flatnonzero(keep)
    slim = thin([R[a] for a in i])
    keep[i[~slim]] = False
    print(int((~slim).sum()), "of", len(i), "stood too close to a neighbour: out")
    print(len(inside), "stood in a house: out")
    raw, out = C.out(slug, "nature_raw", "x")[:-2], os.path.join(C.ROOT, "cache", "worlds", slug, "nature")
    by = {}
    kept = groom([q for q, k in zip(R, keep) if k], G)
    for q in kept:
        i, j = math.floor(q[1] / T), math.floor(-q[2] / T)
        by.setdefault((i, j), {}).setdefault(q[0], []).extend([round(q[1] - i * T, 2), q[3], round(-q[2] - j * T, 2), *q[4:8]])
    sf = os.path.join(C.HERE, "seen_%s.json" % slug)
    ground = {tuple(map(int, k.split("_"))) for k in json.load(open(sf))["tiles"]} if os.path.exists(sf) else None
    I = json.load(open(raw + "/index.json"))
    shutil.rmtree(out, ignore_errors=True)
    os.makedirs(out)
    tiles = []
    for i, j, _ in I["tiles"]:
        P = by.pop((i, j), {})
        if not P and ground is not None and (i, j) not in ground:
            continue
        n = "%d_%d" % (i, j)
        for e in (".png", ".h"):
            shutil.copy(raw + "/" + n + e, out + "/" + n + e)
        J = json.load(open(raw + "/" + n + ".json"))
        J["plants"] = P
        json.dump(J, open(out + "/" + n + ".json", "w"))
        tiles.append([i, j, sum(len(v) for v in P.values()) // 7])
    I["tiles"] = tiles
    json.dump(I, open(out + "/index.json", "w"))
    print(len(kept), "of", len(R), "plants in", len(tiles), "tiles;", sum(len(v) for t in by.values() for v in t.values()) // 7, "without a tile")


if __name__ == "__main__":
    for step in sys.argv[2:] or ["place", "write"]:
        {"place": place, "write": write, "fresh": fresh}[step](sys.argv[1])
