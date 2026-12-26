"""Nothing upright may stand where a car drives: every wall, parapet, pier, kerb stone or house front of the finest tiles against the set path (1.15 m to either side)
and against every driving lane (1.0 m to either side of its middle), from 0.25 to 2 m above the road there. wg_check.py reports it as "wall in the road".

    python3 Runtime/worldgen/wg_walls.py miami            every place where one does, exit 1 when there is any
    python3 Runtime/worldgen/wg_walls.py --test           proves the measuring itself on a made-up road; needs no city
"""
import collections
import glob
import json
import os
import sys

import numpy as np
from scipy.spatial import cKDTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wg_common as C                                                      # noqa: E402

T = 256
PATH, LANE = 1.15, 1.0                                                     # half a GT3 RS with its mirrors is 1.03 m
LOW, HIGH = .25, 2.0                                                       # a kerb is 0.15 m; at 2 m the bent-in top of a car
GRID = .4


class Way:
    """Points along the path every half metre and along the lanes every metre: x, y, z, half width, route km (nan on a lane), name."""

    def __init__(self, slug):
        P, self.name = [], []
        import wg_drive
        q = wg_drive.path(slug)
        if q:
            self.add(P, q[1], PATH, "the set path", q[0] / 1000)
        for l in json.load(open(C.out(slug, "network.json")))["links"]:
            if l["kind"] == "service":
                continue
            X = np.array(l["xyz"], float)
            t = np.r_[0, np.cumsum(np.hypot(*np.diff(X[:, :2], axis=0).T))]
            for w in l["lanes"]:
                a, b = w["s0"], min(w["s1"], t[-1])
                if b - a < 1:
                    continue
                s = np.linspace(a, b, int(b - a) + 1)
                c = np.stack([np.interp(s, t, X[:, i]) for i in range(3)], 1)
                k = np.stack([np.interp(np.clip(s + e, 0, t[-1]), t, X[:, i]) for e in (-1, 1) for i in (0, 1)], 1)
                d = k[:, 2:] - k[:, :2]
                d /= np.maximum(np.hypot(*d.T), 1e-9)[:, None]
                c[:, :2] += np.stack([d[:, 1], -d[:, 0]], 1) * w["u"]                  # u counts to the right
                self.add(P, c, LANE, l["name"] or l["id"])
        self.done(P)

    def add(self, P, c, half, name, km=np.nan):
        P.append(np.c_[c, np.full(len(c), half), np.broadcast_to(km, len(c)), np.full(len(c), len(self.name))])
        self.name.append(name)

    def done(self, P):
        self.p = np.concatenate(P)
        self.tree = cKDTree(self.p[:, :2])

    def hits(self, q):
        """Triangles (n, 3, xyz north up): index of the way point and the point in the wall, for everything that stands in the way."""
        n = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])
        q = q[np.abs(n[:, 2]) < .8 * np.maximum(np.linalg.norm(n, axis=1), 1e-12)]
        if len(q):                                                         # first a coarse look, then points on what is near
            c = q.mean(1)
            r = np.linalg.norm(q - c[:, None], axis=2).max(1)
            big = r > 12
            near = np.zeros(len(q), bool)
            near[~big] = self.tree.query(c[~big][:, :2], distance_upper_bound=12 + PATH)[0] < r[~big] + PATH
            q = q[near | big]
        W = []
        side = np.linalg.norm(q - np.roll(q, 1, 1), axis=2).max(1) if len(q) else np.zeros(0)
        n = np.clip(np.ceil(side / GRID), 1, 400).astype(int)
        for k in np.unique(n):
            a, b = np.meshgrid(np.arange(k + 1), np.arange(k + 1))
            u = np.stack([a[a + b <= k], b[a + b <= k]], 1) / k
            u = np.c_[1 - u.sum(1), u]
            W.append(np.einsum("ka,nad->nkd", u, q[n == k]).reshape(-1, 3))
        if not W:
            return np.zeros(0, int), np.zeros((0, 3))
        W = np.concatenate(W)
        W = W[np.unique(np.round(W / .2).astype(np.int64), axis=0, return_index=True)[1]]
        d, k = self.tree.query(W[:, :2], k=16, workers=-1, distance_upper_bound=PATH)                  # the ways may cross and lie over each other
        i, c = np.nonzero(d < PATH)
        d, k = d[i, c], k[i, c]
        h = W[i, 2] - self.p[k, 2]
        o = (d < self.p[k, 3]) & (h > LOW) & (h < HIGH)
        return k[o], W[i[o]]


def tile(slug, i, j, read):
    """{(node, material): triangles} of the finest level in metres, z up."""
    f = C.out(slug, "tiles", f"tile_{i}_{j}_lod0.glb")
    for (node, mat), (v, t, *_) in (read(f)[0] if os.path.exists(f) else {}).items():
        if len(t) and mat != "paint":
            q = v[t].astype(float) + [i * T, 0, j * T]
            yield node, mat, np.stack([q[..., 0], -q[..., 2], q[..., 1]], -1)


def check(slug, tiles, read, fault, way=None):
    """Reports every stretch of path or lane with something in it; returns how many metres of way were looked at and how many are blocked."""
    R = way or Way(slug)
    blocked = {}
    for i, j in tiles:
        for node, mat, q in tile(slug, i, j, read):
            k, w = R.hits(q)
            for a, b in zip(k.tolist(), w):
                blocked.setdefault(a, (node, mat, b))
    group = collections.defaultdict(list)
    for a in sorted(blocked):
        c = int(R.p[a, 5])
        l = group[c]
        if l and a - l[-1][-1] < 24:                                       # one place, not one line per half metre
            l[-1].append(a)
        else:
            l.append([a])
    for c, l in group.items():
        for x in l:
            node, mat, b = blocked[x[0]]
            km = "" if np.isnan(R.p[x[0], 4]) else " km %.3f to %.3f" % (R.p[x[0], 4], R.p[x[-1], 4])
            fault("wall in the road", [round(float(b[0]), 1), round(float(b[1]), 1)], f"{R.name[c]}{km}: {node}/{mat}, {len(x)} points")
    return {"points of the ways": len(R.p), "of them blocked": len(blocked), "on the set path": int(sum(not np.isnan(R.p[a, 4]) for a in blocked))}


def test():
    """A path and a lane 3.5 m beside it that climbs 5 %: walls where they must be found and where they must not."""
    R, P = Way.__new__(Way), []
    R.name = []
    y = np.arange(0, 200, .5)
    R.add(P, np.c_[0 * y, y, y * .05], PATH, "path", y / 1000)
    R.add(P, np.c_[0 * y + 3.5, y, y * .05], LANE, "lane")
    R.done(P)

    def wall(x0, y0, x1, y1, lo=0.0, hi=.81):
        a, b = np.array([x0, y0, y0 * .05 + lo]), np.array([x1, y1, y1 * .05 + lo])
        u = [0, 0, hi - lo]
        return np.array([[a, b, b + u], [a, b + u, a + u]])
    want = [("along the path", wall(0, 50, 0, 90), "path"), ("half a metre beside its middle", wall(.5, 50, .5, 90), "path"), ("at the wheel, 1.1 m", wall(-1.1, 60, -1.1, 61), "path"),
            ("across both", wall(-4, 70, 6, 70), "path"), ("a thin post", wall(.9, 100, .95, 100.0, 0, 2.5), "path"), ("in the lane beside", wall(3.0, 50, 3.0, 90), "lane"),
            ("one long triangle pair", wall(-30, 0, 30, 199), "path"),
            ("between the two", wall(1.8, 0, 1.8, 199), None), ("a kerb", wall(0, 50, 0, 90, 0, .15), None), ("a bridge over the road", wall(0, 50, 0, 90, 5, 6), None), ("a wall under the bridge", wall(0, 50, 0, 90, -6, -.3), None),
            ("the level road itself", np.array([[[-5, 0, 0], [5, 0, 0], [0, 199, 9.95]]], float), None)]
    bad = 0
    for what, q, who in want:
        k = R.hits(q)[0]
        got = {R.name[int(c)] for c in R.p[k, 5]}
        good = who in got if who else not got
        bad += not good
        print("ok  " if good else "FAIL", what, sorted(got) or "nothing")
    sys.exit(bool(bad))


if __name__ == "__main__":
    if "--test" in sys.argv:
        test()
    from wg_check import read
    slug, out = sys.argv[1], []
    cells = sorted(tuple(map(int, os.path.basename(f)[5:-9].split("_"))) for f in glob.glob(C.out(slug, "tiles", "tile_*_lod0.glb")))
    r = check(slug, cells, read, lambda *a: out.append(a))
    for a in out:
        print(*a)
    print(r, "in", len(cells), "tiles")
    sys.exit(bool(out) or not cells)
