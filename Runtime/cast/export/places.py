#!/usr/bin/env python3
"""Where people can be in a place built by Runtime/worldgen: python3 places.py <slug> -> cache/worlds/<slug>/cast.p9ca (read by the app beside world.json)
walks: lines on the pavement, 2 m between points, clear of furniture; spots: standing places by doors and walls (yaw faces the street); seats: benches; bays: parked cars.
Godot axes, metres from the origin of the place. Nothing here knows which city it is."""
import gc, glob, math, os, sys, time, zlib
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", "..", "..")); sys.path[:0] = [HERE] + [os.path.join(ROOT, *p) for p in (("Runtime", "worldgen"), ("Runtime", "streets"), ("World",))]
import shapely  # noqa: E402
import shapely.errors  # noqa: E402
from shapely.geometry import LineString, Point, box  # noqa: E402
from shapely.ops import linemerge, unary_union  # noqa: E402
import stages  # noqa: E402
import store  # noqa: E402
SIZE = dict(bus_shelter=2.2, bench=1.0, planter=.8, cabinet=.9, mailbox=.6, news_boxes=.9, trash_bags=.9, bike_rack=1.0, sandwich_board=.6)
FLAT = ("stud", "stud_white")


def main(slug):
    import wg_state, wg_props
    t0 = time.time(); G, Kc = wg_state.load(slug); P = wg_props.Props(G, Kc); d = G.D["detail_box"]; T = 256.
    obst = [(p[0], p[1], SIZE.get(a, .42)) for a, p, *_ in P.items if a not in FLAT]; O = np.array(obst); tree = shapely.STRtree(shapely.points(O[:, :2])); walks, spots = [], []
    houses = [h for h in Kc.houses if h.near]; ht = shapely.STRtree([h.poly for h in houses])
    height = lambda xy, k="pave": G.H(np.atleast_2d(xy)) + G.offset(k, np.atleast_2d(xy))
    for i in range(math.floor(d[0] / T), math.ceil(d[2] / T)):
        for j in range(math.floor(-d[3] / T), math.ceil(-d[1] / T)):
            B = box(i * T, -(j + 1) * T, (i + 1) * T, -j * T); cl = G.classes(B)
            if "pave" not in cl or "road" not in cl:
                continue
            pave = unary_union([cl["pave"]] + [cl[k] for k in ("plaza",) if k in cl]).buffer(.05); area = pave.buffer(-.42); road = cl["road"]
            for off in (1.45, 2.35, 3.3):                                       # lanes of walkers beside the kerb, round every corner
                g = shapely.intersection(road.buffer(off, quad_segs=6).boundary.simplify(.05), area).intersection(B); g = linemerge(g) if g.geom_type == "MultiLineString" else g
                for l in getattr(g, "geoms", [g]):
                    if l.geom_type != "LineString" or l.length < 12:
                        continue
                    n = int(l.length / 2) + 1; q = shapely.get_coordinates(shapely.line_interpolate_point(l, np.arange(n) * 2.)); nrm = np.gradient(q, axis=0) if n > 1 else q; nrm = np.stack([-nrm[:, 1], nrm[:, 0]], 1); nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-9); shift = np.zeros(n)
                    a, b = tree.query(shapely.points(q), predicate="dwithin", distance=2.6)
                    for u, v in zip(a, b):                                       # step round posts and benches in good time
                        e = q[u] - O[v, :2]; s = float(e @ nrm[u]); along = abs(float(e @ [nrm[u][1], -nrm[u][0]])); need = O[v, 2] + .34 - abs(s)
                        if need > 0:
                            w = need * max(0., 1 - along / 2.6) ** .6 * (1 if s >= 0 else -1); shift[u] = w if abs(w) > abs(shift[u]) else shift[u]
                    q = q + nrm * np.convolve(np.pad(shift, 1, "edge"), [.2, .6, .2], "valid")[:, None]; ok = shapely.contains_xy(pave, q[:, 0], q[:, 1]); run = []
                    for k in range(n + 1):
                        if k < n and ok[k]:
                            run.append(k); continue
                        if len(run) >= 7:
                            walks.append(np.c_[q[run], height(q[run])])
                        run = []
            for hi in ht.query(B):                                               # standing places in front of houses on the pavement
                h = houses[hi]; c = np.asarray(h.poly.exterior.coords)[:, :2]; ccw = h.poly.exterior.is_ccw
                for a, b in zip(c[:-1], c[1:]):
                    L = float(np.linalg.norm(b - a)); m = int(L // 3.2)
                    if L < 3.4:
                        continue
                    n = np.array([(b - a)[1], -(b - a)[0]]) / L * (1 if ccw else -1); r = np.random.default_rng(zlib.crc32(repr((slug, round(a[0], 1), round(a[1], 1))).encode()))
                    for k in range(m):
                        p = a + (b - a) * ((k + r.uniform(.25, .75)) / m) + n * r.uniform(.45, .8)
                        if B.contains(Point(p)) and area.contains(Point(p)) and road.distance(Point(p)) < 14 and not len(tree.query(Point(p), predicate="dwithin", distance=.9)):
                            spots.append([*p, float(height(p)[0]), math.atan2(-n[0], n[1]), float(getattr(h, "on_shop_street", 0) or 0), r.random()])
    seats = []
    for a, p, yaw, *_ in P.items:
        if a == "bench":
            seats.append([p[0], p[1], p[2], yaw])
    bays = []; links = {l.id: l for l in G.links}
    for b in G.bays:
        x = np.array(b["xy"]); a = b["yaw"]; f = np.array([-math.sin(a), math.cos(a)]); r = np.array([f[1], -f[0]]); h = G.H(np.stack([x, x + f * 1.35, x - f * 1.35, x + r * .8, x - r * .8]))
        q = np.stack([x, x + f * 1.35, x - f * 1.35, x + r * .8, x - r * .8]); l = links.get(b["link"])
        if l is not None and l.bridge: line_ = LineString(l.p); h = np.interp([line_.project(Point(v)) for v in q], l.s, l.z)      # on a deck: its height, not the ground below
        else: h = h - .35 * shapely.contains_xy(G.low, q[:, 0], q[:, 1])                                                          # strips the city lays 0.35 m lower
        bays.append([x[0], x[1], float(h[1:].mean()), a, math.atan((h[1] - h[2]) / 2.7), math.atan((h[3] - h[4]) / 1.6)])      # height, pitch and roll of the ground under the four tyres
    # water: points of open water within 2.5 km of the built area, at least 45 m from the shore; ledges: roof edges over a street
    x0, y0, x1, y1 = d; land = G.shore.buffer(45); shapely.prepare(land); gx, gy = np.meshgrid(np.arange(x0 - 2500, x1 + 2500, 60.), np.arange(y0 - 2500, y1 + 2500, 60.)); q = np.stack([gx.ravel(), gy.ravel()], 1); ext = shapely.box(*G.shore.bounds); wet = q[~shapely.contains_xy(land, q[:, 0], q[:, 1])] if not G.shore.is_empty else q[:0]
    if len(wet):
        dist = shapely.distance(shapely.points(wet), G.shore)
        D_ = G.D["box"]; wet = wet[(dist < 2500) & (wet[:, 0] > D_[0]) & (wet[:, 0] < D_[2]) & (wet[:, 1] > D_[1]) & (wet[:, 1] < D_[3])]      # outside the map data nobody knows
    ledges = []; roads = G.car; shapely.prepare(roads)
    for h in houses:
        if not 5.5 < h.roof_z - h.base < 60:
            continue
        c = np.asarray(h.poly.exterior.coords)[:, :2]; ccw = h.poly.exterior.is_ccw; best = None
        for a, b in zip(c[:-1], c[1:]):
            L = float(np.linalg.norm(b - a))
            if L < 6:
                continue
            n = np.array([(b - a)[1], -(b - a)[0]]) / L * (1 if ccw else -1); m = (a + b) / 2; g = float(roads.distance(Point(m + n * 2)))
            if g < 26 and h.poly.distance(Point(m + n * 3)) > 2 and (best is None or g < best[0]):
                best = (g, m, n)
        if best:
            g, m, n = best; ledges.append([*m, float(h.roof_z + h.par), math.atan2(-n[0], n[1]), float(h.base)])
    way = stages.route(slug, ROOT); SP, SA = np.zeros((0, 3)), np.zeros((0, 4), np.float32)                # open places for street.gd: only where a set route is
    if way is not None:
        try:
            SP, SA = stages.find(G.classes, way, np.vstack([O.reshape(-1, 3), stages.plants(slug, ROOT)]), np.concatenate(walks)[:, :2] if walks else np.zeros((0, 2)), [h.poly for h in houses], lambda k, q: G.H(q) + G.offset(k, q))
            print(slug, "stages:", {n: int((SA[:, 0] == k).sum()) for n, k in stages.KIND.items()})
        except shapely.errors.GEOSException as e:                                    # the rest of the place is worth more than the stages
            print(slug, "no stages:", e)
    W = np.concatenate(walks) if walks else np.zeros((0, 3)); S = np.array(spots).reshape(-1, 6); g3 = lambda q: np.stack([q[:, 0], q[:, 2], -q[:, 1]], 1).astype(np.float32); A = np.array(seats).reshape(-1, 4); Y = np.array(bays).reshape(-1, 6)
    E_ = np.array(ledges).reshape(-1, 5); out = os.path.join(ROOT, "cache", "worlds", slug, "cast.p9ca")
    A_ = dict(walk_n=np.array([len(w) for w in walks], np.int32), walk_p=g3(W), spot_p=g3(S), spot_a=S[:, 3:].astype(np.float32), seat_p=g3(A), seat_yaw=A[:, 3].astype(np.float32), bay_p=g3(Y), bay_yaw=Y[:, 3].astype(np.float32), bay_tilt=Y[:, 4:].astype(np.float32).ravel(), water_xz=(wet * [1, -1]).astype(np.float32), ledge_p=g3(E_), ledge_a=E_[:, 3:].astype(np.float32), stage_p=g3(SP), stage_a=SA.reshape(-1).astype(np.float32))
    free = glob.glob(os.path.join(ROOT, "cache", "worldgen", slug, "tiles", "*_lod0.glb")) != [] and way is not None      # the lines above know only the map; now through the city as it was built
    if free:
        import ways
        del G, Kc, P, tree, ht, houses, links; gc.collect(); A_ = ways.fit(slug, A_)
    else: print(slug, "is not built yet or has no set drive: people may walk through porches and posts; run places.py again after Runtime/worldgen/build.sh and Runtime/facades/install.sh")
    store.save(out, dict(slug=slug, walks=len(A_["walk_n"]), metres=int(A_["walk_n"].sum() * 2), **(dict(free=1) if free else {})), A_)
    print(slug, len(walks), "walks,", round(len(W) * 2 / 1000, 1), "km;", len(S), "spots;", len(A), "seats;", len(Y), "bays;", len(wet), "water points;", len(E_), "ledges;", round(time.time() - t0), "s")


if __name__ == "__main__":
    main(sys.argv[1])
