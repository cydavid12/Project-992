"""Things only Tokyo has: the railway bridges over Yasukuni-dori (Shinjuku O-guard), elevated walkways of the city model, clipped median hedges."""
import numpy as np
import shapely
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union

import wg_common as C
from wg_ground import ear, polys

_c = {}


def rails(G):
    """Merged decks of the railway bridges that cross a carriageway: [(polygon, underside, top)]."""
    if "r" not in _c:
        L = [LineString(l["xy"]) for l in G.P.lines if l["tags"].get("railway") == "rail" and l["tags"].get("bridge") and len(l["xy"]) > 1]
        L = [l for l in L if l.intersects(G.car)]
        out = []
        for p in polys(unary_union([l.buffer(2.35, cap_style=2, join_style=2) for l in L]).buffer(.35, join_style=2).buffer(-.35, join_style=2)):
            under = p.intersection(G.car)
            if under.is_empty:
                continue
            q = np.array(under.representative_point().coords)
            r = np.concatenate([np.asarray(g.exterior.coords)[:, :2] for g in polys(under)] + [q])
            z = float(G.H(r).max()) + 4.8                        # signed clearance 4.7 m
            out.append((p, z, z + 1.7))
        _c["r"] = out
    return _c["r"]


def slab(m, mat, p, z0, z1, col, top="ballast"):
    v, f = ear(p)
    o = np.ones(len(v))
    m.add(top, np.c_[v, (z1 - .5) * o], f, n=np.tile([0, 0, 1.], (len(v), 1)), uv=v)
    m.add(mat, np.c_[v, z0 * o], f[:, ::-1], n=np.tile([0, 0, -1.], (len(v), 1)), uv=v, col=col)
    for r in [p.exterior, *p.interiors]:
        q = np.asarray(shapely.geometry.polygon.orient(p).exterior.coords)[:, :2] if r is p.exterior else np.asarray(r.coords)[:, :2]
        a, b = q[:-1], q[1:]
        L = np.hypot(*(b - a).T)
        k = L > .02
        a, b, L = a[k], b[k], L[k]
        o = np.ones(len(a))
        s = np.stack([np.c_[a, z0 * o], np.c_[b, z0 * o], np.c_[b, z1 * o], np.c_[a, z1 * o]], 1)
        uv = np.stack([np.c_[0 * L, 0 * o], np.c_[L, 0 * o], np.c_[L, (z1 - z0) * o], np.c_[0 * L, (z1 - z0) * o]], 1)
        m.quads(mat, s, uv=uv, col=col)
        m.quads(mat, s[:, [1, 0, 3, 2]], uv=uv, col=col)          # inside of the plate girder


def ribs(m, p, z0, z1, col):
    """Vertical stiffeners and flanges of the plate girders."""
    from wg_buildings import Wall
    q = np.asarray(shapely.geometry.polygon.orient(p).exterior.coords)[:, :2]
    for a, b in zip(q[:-1], q[1:]):
        if np.hypot(*(b - a)) < 1.5:
            continue
        w = Wall(a, b, 0)
        u = np.arange(.4, w.L, 1.25)
        w.box(m, "trim", u - .02, u + .02, z0 + .05, z1 - .05, 0, .16, col, "flr")
        for z in (z0, z1 - .05):
            w.box(m, "trim", 0, w.L, z, z + .05, 0, .24, col, "ftb")


def city_bridges(G):
    """Walkways and road decks of the city model: triangles with their centres."""
    if "b" not in _c:
        import geo
        P = geo.Place(G.D["geo_slug"]) if G.P._npz is None else G.P
        T = []
        for k in P.meshes:
            if k.startswith("brid"):
                v, f, _ = P.mesh(k)
                T.append(v[f].astype(float))
        t = np.concatenate(T) if T else np.zeros((0, 3, 3))
        n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
        L = np.linalg.norm(n, axis=1)
        k = L > 1e-6
        _c["b"] = t[k], n[k] / L[k, None]
    return _c["b"]


def cables(G, K, PR):
    """Spans between neighbouring concrete poles of the side streets and drops to the houses: [(a, b, radius, sag)]."""
    from scipy.spatial import cKDTree
    p = np.array([it[1] for it in PR.items if it[0] == "pole_concrete"])
    out = []
    if len(p) > 1:
        t = cKDTree(p[:, :2])
        r = np.random.default_rng(992)
        done = set()
        for i in range(len(p)):
            d, k = t.query(p[i, :2], 4)
            n = 0
            for dd, j in zip(d[1:], k[1:]):
                if n == 2 or not 12 < dd < 42 or (min(i, j), max(i, j)) in done:
                    continue
                l = LineString([p[i, :2], p[j, :2]])
                if any(K.houses[q].poly.intersects(l) for q in K.tree.query(l)):
                    continue
                done.add((min(i, j), max(i, j)))
                n += 1
                x = (p[j, :2] - p[i, :2]) / dd
                s = np.array([-x[1], x[0]])
                for z, o, rad, sag in ((10.2, -.7, .011, .35), (10.2, 0, .011, .4), (10.2, .7, .011, .33), (8.4, .12, .016, .5), (6.4, .15, .035, .6), (5.9, .1, .022, .7), (5.6, .2, .016, .85)):
                    out.append((np.r_[p[i, :2] + s * o, p[i, 2] + z], np.r_[p[j, :2] + s * o, p[j, 2] + z], rad, sag * dd / 30))
            q = K.tree.query_nearest(Point(p[i, :2]), max_distance=9)
            for h in q[:1]:
                h = K.houses[h]
                e = np.array(h.poly.exterior.interpolate(h.poly.exterior.project(Point(p[i, :2]))).coords[0])
                for _ in range(int(r.integers(1, 4))):
                    a = r.uniform(5.4, 8.6)
                    out.append((p[i] + [0, 0, a], np.r_[e + r.uniform(-.8, .8, 2) * .4, h.base + min(h.H - .4, r.uniform(3.6, 6.5))], .009, .25))
    _c["w"] = out


def wires(m, B, lod):
    x0, y0, x1, y1 = B.bounds
    for a, b, rad, sag in _c.get("w", ()):
        c = (a + b) / 2
        if not (x0 <= c[0] < x1 and y0 <= c[1] < y1) or lod and rad < .012:
            continue
        n = 8 if lod == 0 else 4
        t = np.linspace(0, 1, n + 1)[:, None]
        q = a + (b - a) * t - np.array([0, 0, 1.]) * sag * 4 * t * (1 - t)
        d = b[:2] - a[:2]
        s = np.array([-d[1], d[0], 0]) / max(np.hypot(*d), 1e-6)
        R = [s * rad, -s * rad * .5 + [0, 0, rad * .87], -s * rad * .5 - [0, 0, rad * .87]]
        for i in range(3):
            u, v = R[i], R[(i + 1) % 3]
            m.quads("trim", np.stack([q[:-1] + u, q[1:] + u, q[1:] + v, q[:-1] + v], 1), col=np.array([.02, .02, .022, .6]))


def tile(G, K, m, B, lod):
    if lod > 2:
        return
    x0, y0, x1, y1 = B.bounds
    if lod < 2:
        wires(m, B, lod)
    green = np.array([*C.srgb("6f8f86"), .7])
    for i, (p, z0, z1) in enumerate(rails(G)):
        c = p.representative_point()
        if not (x0 <= c.x < x1 and y0 <= c.y < y1):
            continue
        col = green if i % 2 else np.array([*C.srgb("a9aca6"), .7])
        slab(m, "trim", p, z0, z1, col)
        if lod == 0:
            ribs(m, p, z0, z1, col)
    t, n = city_bridges(G)
    if len(t):
        c = t.mean(1)
        k = (c[:, 0] >= x0) & (c[:, 0] < x1) & (c[:, 1] >= y0) & (c[:, 1] < y1)
        # the model also holds the railway bridges: ours are finer there
        r = unary_union([p.buffer(1.5) for p, _, _ in rails(G)]) if rails(G) else Polygon()
        k &= ~shapely.contains_xy(r, c[:, 0], c[:, 1])
        t, n = t[k], n[k]
        if len(t):
            a = np.where(np.abs(n[:, None, 2:]) > .7, t[..., :2], np.stack([t[..., 0] * -n[:, None, 1] + t[..., 1] * n[:, None, 0], t[..., 2]], -1))
            m.add("concrete", t.reshape(-1, 3), np.arange(len(t) * 3).reshape(-1, 3), n=np.repeat(n, 3, 0), uv=a.reshape(-1, 2))
