"""Open places beside the route where something can go on (street.gd): sand, grass, squares, hard shoulders. find() is called by places.py; python3 stages.py tests it on a drawn street.
A stage is a level circle clear of trees, posts, houses, water and walkers' lines, seen from the road. Out: p [x, north, height], a [kind, radius, yaw to the road, metres along the route]."""
import json, math, os
import numpy as np
import shapely
import shapely.errors
from shapely.geometry import LineString, Point, box
from shapely.ops import unary_union
KIND = dict(sand=0, grass=1, plaza=2, shoulder=3); NEAR = {0: 7., 1: 6.5, 2: 5.}; FAR = {0: 76., 1: 46., 2: 46.}; MOST = 10.5; APART = {0: 34., 1: 38., 2: 30., 3: 90.}


def route(slug, root):
    f = os.path.join(root, "Runtime", "director", "paths", slug + ".json")
    if not os.path.exists(f):
        return None
    q = np.array(json.load(open(f))["line"], float); return np.c_[q[:, 0], -q[:, 2], q[:, 1]]


def plants(slug, root):
    """[x, y, radius] of what grows there; low grass and ground cover do not count."""
    f = os.path.join(root, "cache", "worldgen", slug, "plants.json")
    if not os.path.exists(f):
        return np.zeros((0, 3))
    return np.array([[q[1], q[2], (.55 if "palm" in q[0] else 1.5) * max(float(q[5]), .4)] for q in json.load(open(f)) if not any(w in q[0] for w in ("grass", "cover", "vine", "weed", "tree_pit"))], float).reshape(-1, 3)


def _classes(classes, L):
    """The ground classes round a piece of the route. The real city holds a few corners at which one box cannot be cut; a box a little larger can. None: that piece has no stages."""
    for more in (12, 15.7, 9.1):
        try:
            return classes(box(*L.buffer(FAR[0] + more).bounds))
        except shapely.errors.GEOSException:
            pass
    print("stages: the ground at", [round(x) for x in L.centroid.coords[0]], "cannot be cut; no places there"); return None


def find(classes, line, posts, walks, houses, height, step=160.):
    """classes(box) -> {name: polygon}; line [n x (x, north, height)] every 5 m; posts [n x (x, y, r)]; walks [n x 2] points; houses [polygon]; height(kind, xy) -> m"""
    P, A = [], []; n = len(line); road_line = LineString(line[:, :2]); ht = shapely.STRtree(houses) if len(houses) else None; pt = shapely.STRtree(shapely.points(posts[:, :2])) if len(posts) else None; wt = shapely.STRtree(shapely.points(walks)) if len(walks) else None
    done = {k: np.zeros((0, 2)) for k in KIND.values()}; k_ = int(step / 5)
    for a in range(0, n, k_):
        seg = line[a:a + k_ + 1]; L = LineString(seg[:, :2]) if len(seg) > 1 else None
        if L is None:
            continue
        cl = _classes(classes, L)
        if cl is None:
            continue
        car = unary_union([g for k, g in cl.items() if k in ("road", "shoulder", "lane", "mark", "bridge")]) if any(k in cl for k in ("road", "shoulder", "lane", "bridge")) else L.buffer(4)
        for name, kind in KIND.items():
            if name not in cl or cl[name].is_empty:
                continue
            if kind == 3:                                                       # a car has to stand clear of the lane: middle of the shoulder, to the right of the way
                for i in range(a, min(a + k_, n - 1), 6):
                    d = line[i + 1, :2] - line[i, :2]; d /= max(np.linalg.norm(d), 1e-6); r = np.array([d[1], -d[0]]); ray = LineString([line[i, :2] + r * .5, line[i, :2] + r * 12]); hit = ray.intersection(cl[name])
                    for h in getattr(hit, "geoms", [hit]):
                        if h.geom_type != "LineString" or not 2.3 <= h.length <= 6.:
                            continue
                        c = np.array(h.interpolate(.5, normalized=True).coords[0]); long = LineString([c - d * 11, c + d * 8]).buffer(1.05, cap_style=2)
                        if cl[name].buffer(.05).covers(long) and (not len(done[3]) or np.linalg.norm(done[3] - c, axis=1).min() > APART[3]):
                            done[3] = np.vstack([done[3], c]); P.append([*c, float(height(name, c[None])[0])]); A.append([3, h.length / 2, math.atan2(-d[0], d[1]), i * 5.]); break
                continue
            free = cl[name].buffer(0).intersection(L.buffer(FAR[kind], cap_style=2)).difference(car.buffer(1.2))
            if free.is_empty:
                continue
            edge = free.boundary
            x0, y0, x1, y1 = free.bounds; gx, gy = np.meshgrid(np.arange(x0, x1, 3.), np.arange(y0, y1, 3.)); q = np.stack([gx.ravel(), gy.ravel()], 1); q = q[shapely.contains_xy(free, q[:, 0], q[:, 1])]
            if not len(q):
                continue
            pts = shapely.points(q); rad = np.minimum(shapely.distance(pts, edge), MOST + 1)
            if pt is not None:
                u, v = pt.query(pts, predicate="dwithin", distance=MOST + 3); np.minimum.at(rad, u, np.hypot(*(q[u] - posts[v, :2]).T) - posts[v, 2])
            if wt is not None:
                u, v = wt.query(pts, predicate="dwithin", distance=MOST + 1); np.minimum.at(rad, u, np.hypot(*(q[u] - walks[v]).T) - .5)
            if ht is not None:
                near = ht.query(pts, predicate="dwithin", distance=MOST + 2); np.minimum.at(rad, near[0], shapely.distance(pts[near[0]], ht.geometries[near[1]]) - 1.)
            s = shapely.line_locate_point(road_line, pts); on = shapely.get_coordinates(shapely.line_interpolate_point(road_line, s)); off = np.hypot(*(q - on).T)
            score = np.minimum(rad, 9.5) - off * .08; order = np.argsort(-score)
            for i in order:
                if rad[i] < 3. or off[i] < NEAR[kind] or off[i] - rad[i] > FAR[kind] - 8:
                    continue
                if len(done[kind]) and np.linalg.norm(done[kind] - q[i], axis=1).min() < APART[kind]:
                    continue
                r = float(min(rad[i], MOST)); t = np.linspace(0, 2 * math.pi, 9)[:-1]; ring = q[i] + np.stack([np.cos(t), np.sin(t)], 1) * r * .9; z = height(name, np.vstack([q[i][None], ring]))
                if np.ptp(z) > .03 * r + .12:
                    continue
                if ht is not None and len(ht.query(LineString([q[i], on[i]]), predicate="intersects")):
                    continue
                m = int(min(s[i] / 5, n - 1)); v = on[i] - q[i]
                if abs(line[m, 2] - z[0]) > 4.:                                 # the route is on a bridge over it
                    continue
                done[kind] = np.vstack([done[kind], q[i]]); P.append([*q[i], float(z.max()) if kind == 2 else float(z[0])]); A.append([kind, r, math.atan2(-v[0], v[1]), float(s[i])])
    return np.array(P, float).reshape(-1, 3), np.array(A, np.float32).reshape(-1, 4)


def _test():
    line = np.c_[np.arange(0, 1201, 5.), np.zeros(241), np.full(241, 2.)]; cl = dict(road=box(-50, -4, 1300, 4), shoulder=box(-50, -7, 1300, -4), pave=box(-50, 4, 1300, 9), grass=box(-50, 9, 600, 26), sand=box(-50, 26, 1300, 90), plaza=box(620, 9, 700, 24))
    rng = np.random.default_rng(4); posts = np.c_[rng.uniform(0, 1200, 60), rng.uniform(10, 25, 60), np.full(60, 1.2)]; walks = np.c_[np.arange(0, 1200, 2.), np.full(600, 6.)]; house = [box(800, 10, 1000, 25)]
    H = lambda k, xy: 2. + np.where(np.atleast_2d(xy)[:, 0] > 1100, .2 * (np.atleast_2d(xy)[:, 0] - 1100), 0.)
    P, A = find(lambda B: {k: g.intersection(B) for k, g in cl.items() if g.intersects(B)}, line, posts, walks, house, H); kinds = A[:, 0].astype(int); bad = 0
    for p, a in zip(P, A):
        k = [x for x, i in KIND.items() if i == int(a[0])][0]; c = Point(p[:2]); r = float(a[1])
        if k == "shoulder":
            ok = abs(p[1] + 5.5) < .2 and abs(a[2] - math.atan2(-1, 0)) < .01
        else:
            ok = cl[k].buffer(.01).covers(c.buffer(r * .99)) and (np.hypot(*(posts[:, :2] - p[:2]).T) - posts[:, 2]).min() > r - .02 and house[0].distance(c) > r and r >= 3 and not (800 < p[0] < 1000) and p[0] < 1125 and abs(abs(a[2]) - math.pi) < .01
        if not ok:
            bad += 1; print("BAD", k, p, a)
    print("stages.py:", {k: int((kinds == i).sum()) for k, i in KIND.items()}, "of them r >= 8.5 on sand:", int(((kinds == 0) & (A[:, 1] >= 8.5)).sum()), "| wrong:", bad); assert bad == 0 and all((kinds == i).any() for i in range(4)) and ((kinds == 0) & (A[:, 1] >= 8.5)).sum() > 8


if __name__ == "__main__":
    _test()
