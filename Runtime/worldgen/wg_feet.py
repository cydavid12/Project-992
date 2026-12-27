"""Does every wall beside the drive reach the ground that is really drawn, along its whole foot, not only at the corners?

    python3 Runtime/worldgen/wg_feet.py miami [--from <cache>] [--reach 60] [--fronts <folder>] [--json out.json]     exit 1 when a wall ends more than 3 cm above the ground
Reads the built files: tiles at level 0 and 1 (worldgen's houses) and the fronts of Runtime/facades, one tile after the other (under 1 GB, about a minute). Every 25 cm along the lower edge of every upright face that ends
0.03 to 1.6 m above the ground, a ray at half that height looks through under it: it is open when nothing of the house stands within 60 cm.
"""
import argparse
import collections
import glob
import json
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wg_common as C                                                      # noqa: E402

T = 256
WALL = {"wall", "facade", "mural", "dd_skin", "concrete", "corrugated", "stucco", "coast", "tower_solid", "tower_face"}
LOOSE = {"paint", "grime"}
TOL, HIGH, NEAR = .03, 1.6, .6


def scene(t):
    from embreex import rtcore_scene
    from embreex.mesh_construction import TriangleMesh
    s = rtcore_scene.EmbreeScene()
    TriangleMesh(s, np.asarray(t, np.float32))
    return s


def shoot(s, o, d, far):
    r = s.run(np.asarray(o, np.float32), np.asarray(np.broadcast_to(d, o.shape), np.float32).copy(), dists=np.full(len(o), far, np.float32), query="INTERSECT", output=True)
    return np.where(r["primID"] < 0, np.nan, r["tfar"])


def feet(tri):
    """Samples on the lower edges of upright faces: points, outward directions (n, 3)."""
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    a = np.linalg.norm(n, axis=1)
    k = (np.abs(n[:, 1]) < .2 * a) & (a > .02) & (np.ptp(tri[..., 1], axis=1) > .12)
    tri, n = tri[k], n[k] / a[k, None]
    P, N = [], []
    for i, j in ((0, 1), (1, 2), (2, 0)):
        p, q = tri[:, i], tri[:, j]
        k = (np.abs(p[:, 1] - q[:, 1]) < .02) & (np.maximum(p[:, 1], q[:, 1]) < tri[..., 1].min(1) + .03)
        for u, v, m in zip(p[k], q[k], n[k]):
            L = np.linalg.norm(v - u)
            if L > .4:
                t = (np.arange(max(1, int(L / .25))) + .5) / max(1, int(L / .25))
                P.append(u + (v - u) * t[:, None]); N.append(np.repeat(m[None], len(t), 0))
    return (np.concatenate(P), np.concatenate(N)) if P else (np.zeros((0, 3)), np.zeros((0, 3)))


def gaps(tri, all_, ground):
    """(points, metres of air) of open feet. tri: walls; all_: everything of the house and its neighbours, a scene; ground: a scene."""
    p, n = feet(tri)
    if not len(p):
        return p, np.zeros(0)
    n = n * [1, 0, 1]
    n /= np.maximum(np.linalg.norm(n, axis=1), 1e-9)[:, None]
    o = p + n * .06
    g = shoot(ground, o + [0, .02, 0], [0, -1, 0], HIGH + .1) - .02        # nan: no ground so near below, or the foot is in it
    own = shoot(all_, o + [0, .02, 0], [0, -1, 0], HIGH + .1) - .02        # it may stand on a step or a slab of the house
    g = np.where(np.isnan(g), np.nan, np.fmin(g, own))
    k = (g > TOL) & (g < HIGH)
    p, n, o, g = p[k], n[k], o[k], g[k]
    if not len(p):
        return p, g
    q = o + n * .1 - [0, 1, 0] * (g[:, None] / 2)
    hit = shoot(all_, q, -n, NEAR + .16)
    k = np.isnan(hit)
    return p[k], g[k]


def main():
    a = argparse.ArgumentParser()
    a.add_argument("slug")
    a.add_argument("--from", dest="src", default=os.path.join(C.ROOT, "cache"))
    a.add_argument("--fronts")
    a.add_argument("--reach", type=float, default=60)
    a.add_argument("--json")
    a.add_argument("--only", help="first letters of a front, or i_j of a tile")
    a = a.parse_args()
    import shapely
    from wg_check import read
    line = C.path_line(dict(slug=a.slug))
    shapely.prepare(line)
    F = collections.defaultdict(list)
    for f in glob.glob(os.path.join(a.fronts or os.path.join(a.src, "facades", a.slug), "*.json")):
        q = json.load(open(f))
        if "origin" in q:
            F[tuple(q["tile"])].append((f[:-5], q))
    d = os.path.join(a.src, "worldgen", a.slug, "tiles")
    B = json.load(open(os.path.join(a.src, "worldgen", a.slug, "buildings.json")))["buildings"]
    tree = shapely.STRtree([shapely.Polygon(b["footprint"]) for b in B])
    out, looked = [], collections.Counter()
    cache, here = {}, None

    def tile(i, j):
        if (i, j) not in cache:
            f = os.path.join(d, "tile_%d_%d_lod0.glb" % (i, j))
            cache[i, j] = None
            if os.path.exists(f):
                cache[i, j] = {k: (v[0] + np.float32([i * T, 0, j * T]))[v[1]] for k, v in read(f)[0].items() if not k[0].endswith(("_body", "_plain")) and k[1] not in LOOSE and ((i, j) == here or not k[0].startswith("houses"))}
        return cache[i, j]
    for i, j in sorted(C.path_tiles(dict(slug=a.slug))):
        if a.only and a.only != "%d_%d" % (i, j) and not any(os.path.basename(f).startswith(a.only) for f, _ in F[i, j]):
            continue
        for k in [k for k in cache if max(abs(k[0] - i), abs(k[1] - j)) > 1]:
            del cache[k]
        here = (i, j)
        cache.pop(here, None)                                              # houses only of this tile, of its neighbours the ground
        M = tile(i, j)
        if M is None or shapely.distance(line, shapely.box(i * T, -(j + 1) * T, (i + 1) * T, -j * T)) > a.reach:
            continue
        round_ = [t for x in (-1, 0, 1) for y in (-1, 0, 1) for t in [tile(i + x, j + y)] if t]
        G = np.concatenate([v for t in round_ for (n, m), v in t.items() if n in ("ground", "bridges", "verge")])
        G = scene(G)
        house = {}
        for (n, m), v in M.items():
            if n.startswith("houses") and not (n.endswith("_far")):
                house.setdefault("near", []).append((m, v))
            if n.endswith("_far"):
                house.setdefault("far", []).append((m, v))
        for f, q in F[i, j]:
            c, s = math.cos(q["yaw"]), math.sin(q["yaw"])
            R = np.array([[c, 0, -s], [0, 1, 0], [s, 0, c]])
            for l in (0, 1):
                L = [(k[1], (v[0] @ R + q["origin"])[v[1]]) for g in ([f + "_lod0.glb", f + "_near.glb"] if l == 0 else [f + "_lod1.glb"]) if os.path.exists(g) for k, v in read(g)[0].items()]
                house.setdefault("near" if l == 0 else "far", []).extend(L)
                house.setdefault((os.path.basename(f), q.get("name") or "", l), []).extend(L)
        every = {k: scene(np.concatenate([v for _, v in house[k]])) for k in ("near", "far") if house.get(k)}
        for k, L in house.items():
            if k in ("near", "far"):
                L = [(m, v) for (n, m), v in M.items() if n.startswith("houses") and n.endswith("_far") == (k == "far")]
            W = [v for m, v in L if m in WALL]
            if not W:
                continue
            W = np.concatenate(W)
            c = W.mean(1)
            W = W[shapely.distance(line, shapely.points(c[:, 0], -c[:, 2])) < a.reach]
            if not len(W):
                continue
            p, g = gaps(W, every[k if k in every else "near" if k[2] == 0 else "far"], G)
            w = k if isinstance(k, tuple) else None
            looked["fronts" if w else "worldgen"] += 1
            if not len(p):
                continue
            who = np.array([w[0]] * len(p)) if w else np.array([B[h[0]]["id"] if len(h) else "?" for h in (tree.query(shapely.Point(x[0], -x[2]), predicate="dwithin", distance=.8) for x in p)])
            for h in np.unique(who):
                s = who == h
                x = p[s][g[s].argmax()]
                out.append(dict(house=str(h), name=w[1] if w else "", kit=bool(w), level=(w[2] if w else 0 if k == "near" else 1), metres=round(float(s.sum()) * .25, 1), air=round(float(g[s].max()), 3), km=round(line.project(shapely.Point(x[0], -x[2])) / 1000, 2),
                                from_drive=round(float(shapely.distance(line, shapely.Point(x[0], -x[2]))), 1), at=[round(float(v), 2) for v in x]))
    out.sort(key=lambda r: -r["metres"] * min(r["air"], .5))
    if a.json:
        json.dump(out, open(a.json, "w"), indent=0)
    n = lambda k: (sum(r["kit"] == k for r in out), sum(r["metres"] for r in out if r["kit"] == k))
    print("feet more than %d cm above the drawn ground: %d kit fronts (%.0f m of wall), %d of worldgen (%.0f m)" % (TOL * 100, *n(True), *n(False)))
    for r in out[:30]:
        print(r)
    return bool(out)


if __name__ == "__main__":
    sys.exit(main())
