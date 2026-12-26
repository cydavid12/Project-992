"""Keeps the Porsche's path and the driving lanes free: trunks, posts, furniture, walls, low branches. build.sh runs it after the road graph and before the pack, and again at the end.

    python3 Runtime/worldgen/wg_clear.py miami            turns, moves or drops offenders in the built files, then checks again
    python3 Runtime/worldgen/wg_clear.py miami --check    changes nothing
    python3 Runtime/worldgen/wg_clear.py miami --test     things put on the path must be found
Exit 1 when something is left on the path. Results: cache/worldgen/<slug>/clear.json
Rules: nothing solid within 1.4 m of the path; no trunk or furniture in a driving lane (studs, cycle-track humps, litter excepted); no branch lower than 2.6 m over the path or a lane, and 4.2 m where turning the plant or up to 2 m of moving gives it.
Not looked at: finished fronts of rt/facades, moving things of other tracks, parked cars.
"""
import collections
import functools
import glob
import hashlib
import json
import math
import os
import sys

import numpy as np
import shapely
import shapely.ops
from shapely.geometry import LineString, MultiPoint, Point

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wg_common as C                                                      # noqa: E402
import wg_drive                                                            # noqa: E402
import wg_rail                                                             # noqa: E402

T = 256
FREE, CAR, HEAD, AIR = 1.4, 1.6, 2.6, 4.2                                            # half width kept free, height of the car with air above it, free height under branches; AIR: what a kept street has. A crown lower than AIR is turned or moved, never dropped for it
HALF = 1.1                                                                 # of a car in a turn, a hand of air on each side
MAY = ("stud", "hump", "litter", "cover")                                  # belong on the road
MESH = os.path.join(C.ROOT, "cache", "nature", "mesh")


@functools.lru_cache(None)
def points(name):
    """Vertices (x, y up, z) of a plant's nearest level."""
    sp, _, v = name.partition("|")
    p = os.path.join(MESH, "%s_%s_0.bin" % (sp, v or 0))
    if not os.path.exists(p):
        return None
    b = open(p, "rb").read()
    n = int.from_bytes(b[:4], "little")
    at, out = 4 + n, []
    for q in json.loads(b[4:4 + n])["parts"]:
        out.append(np.frombuffer(b, "<f4", q["nv"] * 3, at).reshape(-1, 3))
        at += q["nv"] * 56 + q["ni"] * 4 + (4 * q["nv"] if q.get("side") else 0) + (4 * q["nv"] if q.get("open") else 0)
    return np.concatenate(out)


@functools.lru_cache(None)
def low(name, h):
    """Plan outline of everything of a plant below h metres (steps of 0.2 m), as corner points x, z."""
    v = points(name)
    if v is None:
        return np.zeros((1, 2))
    q = v[v[:, 1] < h][:, [0, 2]]
    if len(q) < 1:
        return None
    g = MultiPoint(q).convex_hull
    return np.array(g.exterior.coords) if g.geom_type == "Polygon" else np.array(g.coords)


def shape(xy, yaw, scale, pts):
    """Plan outline in metres east and north. Engine axes: x' = c x + s z, z' = c z - s x; north = -z."""
    c, s = math.cos(yaw) * scale, math.sin(yaw) * scale
    q = np.stack([xy[0] + c * pts[:, 0] + s * pts[:, 1], xy[1] - (c * pts[:, 1] - s * pts[:, 0])], 1)
    return shapely.convex_hull(shapely.multipoints(q))


def driven(slug):
    """Lanes and turns of the road graph as the traffic drives them: points x, y north, z. Nothing without a graph."""
    f = os.path.join(C.ROOT, "cache", "director", slug + ".p9g")
    if not os.path.exists(f):
        return
    b = open(f, "rb").read()
    n = int.from_bytes(b[8:12], "little")
    M = json.loads(b[12:12 + n])
    if M.get("network", {}).get("md5") != hashlib.md5(open(C.out(slug, "network.json"), "rb").read()).hexdigest():
        print("note: the road graph is of another city, its lanes are not looked at")
        return
    G = {e[0]: np.frombuffer(b, {"f": "<f4", "i": "<i4"}[e[1]], int(e[2]), 12 + n + int(e[3])) for e in M["layout"] if e[0] in ("px", "py", "pz", "lane_p0", "lane_pn")}
    for l in range(len(G["lane_p0"])):
        k = slice(G["lane_p0"][l], G["lane_p0"][l] + G["lane_pn"][l])
        c = np.stack([G["px"][k], -G["pz"][k], G["py"][k]], 1).astype(float)
        if len(c) > 1 and np.hypot(*np.diff(c[:, :2], axis=0).T).sum() > .5:
            yield c


class Roads:
    """Path and lanes with their heights."""

    def __init__(self, slug):
        q = wg_drive.path(slug)
        self.s, self.p = (q[0], q[1]) if q else (np.zeros(0), np.zeros((0, 3)))
        g, z, self.kind = [], [], []
        for a in range(0, len(self.p), 20):                                # pieces of 10 m, so that a height belongs to each
            c = self.p[a:a + 21]
            if len(c) > 1:
                g.append(LineString(c[:, :2]).buffer(FREE, cap_style="flat"))
                z.append(float(c[:, 2].mean()))
                self.kind.append(a / 2000)                                 # route km
        self.n = len(g)
        for l in json.load(open(C.out(slug, "network.json")))["links"]:
            if l["kind"] == "service":
                continue
            X = np.array(l["xyz"], float)
            t = np.r_[0, np.cumsum(np.hypot(*np.diff(X[:, :2], axis=0).T))]
            for w in l["lanes"]:
                for a in np.arange(w["s0"], min(w["s1"], t[-1]) - .5, 10):
                    b = min(a + 10, w["s1"], t[-1])
                    k = np.r_[a, t[(t > a) & (t < b)], b]
                    c = np.stack([np.interp(k, t, X[:, i]) for i in range(3)], 1)
                    ln = LineString(c[:, :2]).offset_curve(-w["u"])        # u counts to the right
                    if ln.is_empty:
                        continue
                    g.append(ln.buffer(w["width"] / 2 - .1, cap_style="flat"))
                    z.append(float(c[:, 2].mean()))
                    self.kind.append(None)
        self.t0 = len(g)                                                   # from here on: as the traffic drives
        for c in driven(slug):                                             # turns run between the lanes of the network, and the graph rounds where roads join: palms stood in such a lane at km 5.8
            t = np.r_[0, np.cumsum(np.hypot(*np.diff(c[:, :2], axis=0).T))]
            for a in np.arange(0, t[-1] - .5, 10):
                k = np.r_[a, t[(t > a) & (t < a + 10)], min(a + 10, t[-1])]
                q = np.stack([np.interp(k, t, c[:, i]) for i in range(3)], 1)
                g.append(LineString(q[:, :2]).buffer(HALF, cap_style="flat"))
                z.append(float(q[:, 2].mean()))
                self.kind.append(None)
        self.g, self.z = np.array(g, object), np.array(z)
        shapely.prepare(self.g)
        self.tree = shapely.STRtree(self.g)

    def hits(self, geom, bottom, top, path_only=False):
        """Pieces the outline touches between these heights: [(index, km or None)]."""
        k = self.tree.query(geom, predicate="intersects")
        return [(i, self.kind[i]) for i in k if (i < self.n or not path_only) and bottom < self.z[i] + CAR and top > self.z[i] + .12]


def plant(R, name, x, y, z, yaw, scale, head=HEAD):
    """Hits of one plant: its trunk or leaves below the free height over the road beside it."""
    near = R.tree.query(Point(x, y).buffer(9))
    if not len(near):
        return []
    out = []
    for road in {round(float(v) * 5) / 5 for v in R.z[near]}:
        if not z - 1.5 < road + head or z > road + 3:
            continue
        pts = low(name, round((road + head - z) / scale * 5) / 5)
        if pts is None:
            continue
        g = shape((x, y), yaw, scale, pts)
        out += [(i, R.kind[i]) for i in near if abs(R.z[i] - road) < .11 and g.intersects(R.g[i])]
    return out


def plants(R, slug, fix, log):
    d = os.path.join(C.ROOT, "cache", "worlds", slug, "nature")
    houses = shapely.STRtree([shapely.Polygon(b["footprint"]) for b in json.load(open(C.out(slug, "buildings.json")))["buildings"]])
    rail = wg_rail.Rail(slug)                                              # the scan took the elevated railways for rows of trees
    for f in sorted(glob.glob(d + "/*_*.json")):
        i, j = map(int, os.path.basename(f)[:-5].split("_"))
        J = json.load(open(f))
        changed = False
        for name, v in list(J["plants"].items()):
            if name.startswith("tree_pit"):
                continue
            keep = []
            for s in range(0, len(v), 7):
                r = v[s:s + 7]
                x, y, z, yaw, sc = r[0] + i * T, -(r[2] + j * T), r[1], r[3], r[4]
                if fix and rail.J and rail.zone().contains(Point(x, y)) and rail.in_way((x, y), z + (float(points(name)[:, 1].max()) if points(name) is not None else 6.0) * sc):
                    changed = True
                    log.append({"what": name.split("|")[0], "how": "guideway", "path": False, "km": None, "at": [round(x, 1), round(y, 1)], "did": "dropped"})
                    continue
                h = plant(R, name, x, y, z, yaw, sc)
                bad = bool(h)
                h = h or (plant(R, name, x, y, z, yaw, sc, AIR) if fix else [])
                if not h:
                    keep += r
                    continue
                solid = R.hits(Point(x, y).buffer(.25 * sc), z, z + 3)
                did = "left"
                if fix:
                    did, new = "dropped", None
                    for head in ((AIR, HEAD) if bad else (AIR,)) if not solid else ():      # only branches: turn it, then step back from the road, at most 2 m
                        c = np.mean([shapely.get_coordinates(R.g[q].centroid)[0] for q, _ in h], 0)
                        near = np.mean([shapely.get_coordinates(shapely.ops.nearest_points(R.g[q], Point(x, y))[0])[0] for q, _ in h], 0)
                        o = np.array([x, y]) - near
                        o = o / max(np.hypot(*o), 1e-6)
                        for back in (0, .7, 1.4, 2):
                            p = np.array([x, y]) + o * back
                            if back and len(houses.query(Point(p).buffer(.4), predicate="intersects")):
                                break
                            for turn in range(0, 360, 45):
                                if (back or turn) and not plant(R, name, *p, z, yaw + math.radians(turn), sc, head):
                                    new = [round(p[0] - i * T, 2), r[1], round(-p[1] - j * T, 2), round((yaw + math.radians(turn)) % math.tau, 3), *r[4:]]
                                    did = "moved" if back else "turned"
                                    break
                            if new:
                                break
                        if new:
                            break
                    if not new and not bad:                                # as before: free to HEAD, and there is no better place
                        keep += r
                        continue
                    keep += new or []
                    changed = True
                km = [k for _, k in h if k is not None]
                log.append({"what": name.split("|")[0], "how": "trunk" if solid else "branch", "path": bool(km), "km": round(min(km), 2) if km else None, "at": [round(x, 1), round(y, 1)], "did": did})
            J["plants"][name] = keep
        if changed:
            J["plants"] = {k: v for k, v in J["plants"].items() if v}
            json.dump(J, open(f, "w"))
    f = d + "/index.json"
    if fix and os.path.exists(f):
        I = json.load(open(f))
        I["tiles"] = [[a, b, sum(map(len, json.load(open("%s/%d_%d.json" % (d, a, b)))["plants"].values())) // 7] for a, b, _ in I["tiles"]]
        json.dump(I, open(f, "w"))


def bodies(M, kind):
    """[(bottom, top, outline points x, z)] of a piece of furniture; its own axes have z up and y north."""
    n = kind[3:] if kind.startswith("st_") else kind
    m = M.get(n) or M.get(n.rsplit("_", 1)[0])
    if not m:
        return []
    out = []
    for c in m["collision"]:
        a = c["a"]
        if c["shape"] == "cyl":
            t = np.linspace(0, math.tau, 9)[:-1]
            out.append((a[2], a[2] + a[3], np.stack([a[0] + a[4] * np.cos(t), -a[1] + a[4] * np.sin(t)], 1)))
        elif c["shape"] == "box":
            out.append((a[2] - a[5] / 2, a[2] + a[5] / 2, np.array([(a[0] + p * a[3] / 2, -a[1] + q * a[4] / 2) for p, q in ((-1, -1), (1, -1), (1, 1), (-1, 1))])))
    if not out and m["max"][2] > .12:
        out.append((m["min"][2], m["max"][2], np.array([(x, -y) for x in (m["min"][0], m["max"][0]) for y in (m["min"][1], m["max"][1])])))
    return out


def furniture(R, slug, fix, log):
    M = json.load(open(os.path.join(C.ROOT, "Runtime", "streets", "furniture.json")))
    B, unknown = {}, set()
    for f in sorted(glob.glob(C.out(slug, "tiles", "tile_*_lod*.json"))):
        i, j, lod = os.path.basename(f)[5:-5].split("_")
        i, j = int(i), int(j)
        I = json.load(open(f))
        changed = False
        for k, rows in I.items():
            if k == "plants" or any(q in k for q in MAY):
                continue
            if k not in B:
                B[k] = bodies(M, k)
                if not B[k]:
                    unknown.add(k)
            keep, moved = [], False
            for r in rows:
                x, y = r[0] + i * T, -(r[2] + j * T)
                touch = lambda p: [q for a, b, pts in B[k] for q in R.hits(shape(p, r[3], r[4], pts), r[1] + a * r[4], r[1] + b * r[4])]      # noqa: B023, E731
                h = touch((x, y))
                if h and all(q >= R.t0 for q, _ in h):                     # only a turn or a join cuts the corner it stands on: it steps back, up to 1.6 m; a signal that cannot stays, the junction needs it
                    near = shapely.get_coordinates(shapely.ops.nearest_points(shapely.union_all(R.g[[q for q, _ in h]]).boundary, Point(x, y))[0])[0]
                    o = near - [x, y]
                    if np.hypot(*o) < .05:
                        o = np.array([x, y]) - shapely.get_coordinates(R.g[h[0][0]].centroid)[0]
                    o = o / max(np.hypot(*o), 1e-6)
                    p = next((p for p in (np.array([x, y]) + o * b for b in (.3, .6, .9, 1.2, 1.6)) if not touch(p)), None)
                    if p is not None or "signal" in k:
                        if lod == "lod0":
                            log.append({"what": k, "how": "furniture", "path": False, "km": None, "at": [round(x, 1), round(y, 1)], "did": "left" if p is None or not fix else "moved"})
                        if p is not None and fix:
                            r = [round(p[0] - i * T, 3), r[1], round(-p[1] - j * T, 3), *r[3:]]
                            moved = True
                        keep.append(r)
                        continue
                if h and lod == "lod0":
                    km = [q for _, q in h if q is not None]
                    log.append({"what": k, "how": "furniture", "path": bool(km), "km": round(min(km), 2) if km else None, "at": [round(x, 1), round(y, 1)], "did": "dropped" if fix else "left"})
                if not h:
                    keep.append(r)
            if fix and (moved or len(keep) < len(rows)):
                I[k] = keep
                changed = True
        if changed:
            json.dump({k: v for k, v in I.items() if len(v)}, open(f, "w"))
    if unknown:
        print("furniture of unknown size, not checked:", ", ".join(sorted(unknown)))


def walls(R, slug, log):
    """Upright faces of the built meshes beside the path, at the height of the car."""
    from wg_check import read
    from scipy.spatial import cKDTree
    line, near = (shapely.union_all(R.g[:R.n]), cKDTree(R.p[:, :2])) if R.n else (None, None)
    for f in sorted(glob.glob(C.out(slug, "tiles", "tile_*_lod0.glb"))) if R.n else []:
        i, j = map(int, os.path.basename(f)[5:-9].split("_"))
        if not line.intersects(shapely.box(i * T, -(j + 1) * T, (i + 1) * T, -j * T).buffer(2)):
            continue
        for (node, mat), (v, t, _, _) in read(f)[0].items():
            if not len(t):
                continue
            q = v[t].astype(float) + [i * T, 0, j * T]
            n = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])
            q = q[np.abs(n[:, 1]) < .7 * np.maximum(np.linalg.norm(n, axis=1), 1e-12)]
            if not len(q):
                continue
            g = shapely.convex_hull(shapely.multipoints(np.stack([q[..., 0], -q[..., 2]], -1).reshape(-1, 2), indices=np.repeat(np.arange(len(q)), 3)))
            a, b = R.tree.query(g, predicate="intersects")
            # Height of the drive beside each face, not of its 20 m piece: on a ramp of 9 % (km 13.90) girders below the car stood 0.5 m over the piece's mean. .30: kerbs are lower
            c = q[a].mean(1)
            z = R.p[near.query(np.c_[c[:, 0], -c[:, 2]])[1], 2] if len(a) else np.zeros(0)
            k = (b < R.n) & (q[a][..., 1].min(1) < z + CAR) & (q[a][..., 1].max(1) > z + .30)
            for w in {(R.kind[p]) for p in b[k]}:
                o = a[k][[R.kind[p] == w for p in b[k]]][0]
                log.append({"what": mat, "how": "wall", "path": True, "km": round(w, 2), "at": [round(float(q[o, 0, 0]), 1), round(float(-q[o, 0, 2]), 1)], "did": "left"})


def run(slug, fix):
    R, log = Roads(slug), []
    plants(R, slug, fix, log)
    furniture(R, slug, fix, log)
    walls(R, slug, log)
    return log


def test(slug):
    """Things put on the path on purpose must be found, the same things well beside it must not."""
    R = Roads(slug)
    M = json.load(open(os.path.join(C.ROOT, "Runtime", "streets", "furniture.json")))
    ok = True
    for i in range(1000, len(R.p), len(R.p) // 7):
        x, y, z = R.p[i]
        for what, h in (("palm", lambda a, b, c: plant(R, "palm_royal|0", a, b, c, 0., 1.)), ("lamp", lambda a, b, c: R.hits(shape((a, b), 0., 1., bodies(M, "st_lamp_acorn_0")[0][2]), c, c + 3.4))):
            on, up, off = h(x, y, z), h(x, y, z + 12), h(x + 1e5, y, z)
            good = any(k is not None for _, k in on) and not up and not off
            ok &= good
            print("km %.1f %s:" % (R.s[i] / 1000, what), "ok" if good else "NOT AS EXPECTED")
    sys.exit(not ok)


def main():
    slug, fix = sys.argv[1], "--check" not in sys.argv
    if "--test" in sys.argv:
        test(slug)
    log = run(slug, fix)
    left = log
    if fix:
        for (how, did), n in sorted(collections.Counter((q["how"], q["did"]) for q in log).items()):
            print("%5d %s %s" % (n, how, did))
        km = sorted({round(q["km"], 1) for q in log if q["path"]})
        print("on the Porsche's path before:", sum(q["path"] for q in log), "at km", ", ".join("%.1f" % k for k in km) or "-")
        for _ in range(3):                                                 # what was moved must be clear itself
            left = run(slug, False)
            if not left or not any(q["did"] == "dropped" or q["how"] != "wall" for q in left):
                break
            run(slug, True)
        import wg_settle
        wg_settle.settle(slug)
    json.dump({"found": log, "left": left}, open(C.out(slug, "clear.json"), "w"))
    bad = [q for q in left if q["path"]]
    print("left in lanes: %d; left on the path: %d" % (len(left) - len(bad), len(bad)))
    for q in bad[:20]:
        print("  km %.2f %s %s at %.1f, %.1f" % (q["km"], q["how"], q["what"], *q["at"]))
    sys.exit(bool(bad))


if __name__ == "__main__":
    main()
