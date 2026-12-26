"""What lies on the road, measured in the built tiles (.glb): paint, gutters, warning plates, kerb feet and tile borders against the triangles under them, and centre lines with a piece missing. Reads only, about a minute.

    python3 Runtime/worldgen/wg_laid.py miami [--km 2.0 2.5] [--lod 0 1] [--dir /path/of/tiles] [--list]
Heights are taken inside the triangles too, every 40 cm, not only at their corners. Metres are counted in squares of one metre. Prove it: --test plants the faults it must find.
"""
import argparse
import collections
import json
import os
import struct
import sys

import numpy as np
import shapely

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wg_common as C                                                      # noqa: E402
import wg_drive                                                            # noqa: E402

T = 256
ROAD = ("asphalt", "road_concrete", "asphalt_lot", "concrete_lot", "grating")
PAVE = ("pavement", "plaza", "grass", "pitch")
CLOSE = .003                                                               # metres a layer needs: positions are 32 bit floats in the tile (0.02 mm), the depth buffer is 32 bit reversed; seen 1.3 m above the road, 3 mm are 1.4 m along the ray at 600 m
HIGH = .02                                                                 # more than this above the road casts a gap one can see
REACH = 40.0                                                               # metres to each side of the set path


SOME = {*ROAD, *PAVE, "paint", "gutter", "kerb"}


def read(path, only=None):
    b = open(path, "rb").read()
    n = struct.unpack("<I", b[12:16])[0]
    j = json.loads(b[20:20 + n])
    d = memoryview(b)[28 + n:]

    def acc(i):
        a = j["accessors"][i]
        v = j["bufferViews"][a["bufferView"]]
        return np.frombuffer(d[v["byteOffset"]:v["byteOffset"] + v["byteLength"]], {5126: np.float32, 5125: np.uint32, 5123: np.uint16}[a["componentType"]]).reshape(-1, {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[a["type"]])
    out = {}
    for m in j["meshes"]:
        if m["name"] in ("ground", "bridges"):
            for p in m["primitives"]:
                if only and j["materials"][p["material"]]["name"] not in only:
                    continue
                f = acc(p["indices"]).reshape(-1, 3).astype(int)
                v = acc(p["attributes"]["POSITION"]).astype(float)
                if j["materials"][p["material"]]["name"] == "kerb" and "TEXCOORD_1" in p["attributes"]:
                    x = np.abs(acc(p["attributes"]["TEXCOORD_1"])[f][..., 0])
                    f = f[~((np.abs(x - .55) < .01) | (x > 19)).all(1)]          # the gap of a street drain and its chamber: open on purpose
                out[m["name"], j["materials"][p["material"]]["name"]] = np.stack([v[..., 0], -v[..., 2], v[..., 1]], 1)[f], acc(p["attributes"]["COLOR_0"])[f[:, 0], :3] / 65535.
    return out


class Top:
    """Heights of triangles (n, 3, xyz) over points in the plan."""

    def __init__(self, t):
        u, v = t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]
        a = u[:, 0] * v[:, 1] - u[:, 1] * v[:, 0]
        k = np.abs(a) > 1e-6
        self.t, self.a = t[k], a[k]
        self.tree = shapely.STRtree(shapely.box(*self.t[..., :2].min(1).T, *self.t[..., :2].max(1).T))

    def near(self, p, reach=1.0):
        """Height of the topmost of these triangles within reach of z, else nan."""
        out = np.full(len(p), -np.inf)
        if len(p) and len(self.t):
            n, k = self.tree.query(shapely.points(p[:, :2]))
            t, q = self.t[k], p[n]
            e = lambda i, j: ((t[:, i, 0] - q[:, 0]) * (t[:, j, 1] - q[:, 1]) - (t[:, i, 1] - q[:, 1]) * (t[:, j, 0] - q[:, 0])) / self.a[k]
            w = np.stack([e(1, 2), e(2, 0), e(0, 1)], 1)
            z = (w * t[..., 2]).sum(1)
            o = (w > -1e-4).all(1) & (np.abs(z - q[:, 2]) < reach)
            np.maximum.at(out, n[o], z[o])
        return np.where(np.isfinite(out), out, np.nan)


def inside(t, step=.4):
    """Points spread over the triangles, with the number of the triangle."""
    n = np.clip(np.ceil(np.linalg.norm(t - np.roll(t, 1, 1), axis=2).max(1) / step), 2, 24).astype(int)
    P, K = [], []
    for m in np.unique(n):
        a, b = np.meshgrid(np.arange(m + 1), np.arange(m + 1))
        a, b = a[a + b <= m] / m, b[a + b <= m] / m
        w = np.stack([a, b, 1 - a - b], 1) * .98 + .02 / 3                   # a hair inside: a point on an edge has two neighbours
        k = np.nonzero(n == m)[0]
        P.append(np.einsum("pc,tcx->tpx", w, t[k]).reshape(-1, 3))
        K.append(np.repeat(k, len(w)))
    return (np.concatenate(P), np.concatenate(K)) if P else (np.zeros((0, 3)), np.zeros(0, int))


def measure(slug, lods=(0, 1), km=None, where=None, spoil=None):
    """{lod: {fault: {km (tenth): metres}}}, list of single places."""
    q, way, head = wg_drive.path(slug, 1.0)
    if km:
        k = (q >= km[0] * 1000) & (q <= km[1] * 1000)
        q, way, head = q[k], way[k], head[k]
    from scipy.spatial import cKDTree
    kt = cKDTree(way[:, :2])
    where = where or C.out(slug, "tiles")
    tiles = sorted({(int((x + a) // T), int((-y + b) // T)) for x, y in way[::4, :2] for a in (-REACH, 0, REACH) for b in (-REACH, 0, REACH)})
    out, spots, total, missing = {}, [], {}, []
    import wg_tiles
    seen = (wg_tiles.load_seen(slug) or (0, None))[1]

    def both(p, ax):
        """Are the cells on both sides of a tile's border built? What the camera never sees is left out on purpose."""
        if seen is None:
            return True
        r = []
        for e in (-1, 1):
            x, y = (p[0] + e * (ax == 0)) // 16, (-p[1] + e * (ax == 1)) // 16
            c = seen.get((int(x // 16), int(y // 16)), {}).get("ground")
            r.append(c is not None and bool(c[int(y % 16), int(x % 16)]))
        return all(r)
    for lod in lods:
        cells = collections.defaultdict(set)
        rim, yellow = {}, []

        def note(what, p, val=None):
            d, i = kt.query(p[:, :2])
            o = d < REACH
            for x, s, z in zip(p[o], q[i[o]], (np.zeros(len(p)) if val is None else val)[o]):
                c = (int(x[0] // 1), int(x[1] // 1))
                if c not in cells[what, round(s // 100 / 10, 1)]:
                    cells[what, round(s // 100 / 10, 1)].add(c)
                    spots.append((lod, what, round(s / 1000, 3), round(float(x[0]), 2), round(float(x[1]), 2), round(float(z) * 1000, 1)))
        have, deck = {}, {}
        for i, j in tiles:                                                     # a cell of a deck belongs to the tile of its middle and hangs over the border
            f = os.path.join(where, f"tile_{i}_{j}_lod{lod}.glb")
            if os.path.exists(f):
                have[i, j] = f                                                 # only the decks stay in memory
                deck[i, j] = np.concatenate([t + [i * T, -j * T, 0] for (n, mat), (t, _) in read(f, ROAD).items() if n == "bridges"] or [np.zeros((0, 3, 3))])
            elif not lod:
                missing.append((i, j))
        for (i, j), f in have.items():
            M = {k: (t + [i * T, -j * T, 0], c) for k, (t, c) in read(f, SOME).items()}
            if spoil:
                spoil(M, lod)
            get = lambda *mats: np.concatenate([M[k][0] for k in M if k[1] in mats] or [np.zeros((0, 3, 3))])
            flat = lambda t: np.abs(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])[:, 2]) > .7 * np.linalg.norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), axis=1)
            road, gut, pave = get(*ROAD), get("gutter"), get(*PAVE)
            own = np.concatenate([M[k][0] for k in M if k[0] == "ground" and k[1] in ROAD] or [road[:0]])
            hang = [deck[i + a, j + b] for a in (-1, 0, 1) for b in (-1, 0, 1) if (a or b) and len(deck.get((i + a, j + b), ()))]
            hang = [t[(t[..., 0].max(1) > i * T) & (t[..., 0].min(1) < (i + 1) * T) & (t[..., 1].max(1) > -(j + 1) * T) & (t[..., 1].min(1) < -j * T)] for t in hang]
            road = np.concatenate([road, *hang])
            road = road[flat(road)] if len(road) else road
            if not len(road):
                continue
            R0, R, RG, A = Top(own), Top(road), Top(np.concatenate([road, gut])), Top(np.concatenate([road, gut, pave]))
            OVER = Top(np.concatenate([pave, get("kerb")]))
            for name, t, on in (("paint", get("paint"), RG), ("gutter", gut, R)):
                if not len(t):
                    continue
                p, _ = inside(t)
                p = p[kt.query(p[:, :2])[0] < REACH]
                h = p[:, 2] - on.near(p, .15)
                far = p[:, 2] - on.near(p)                                       # nothing within 15 cm: hangs over the road, or a road runs under a deck and is out of sight
                h = np.where(np.isnan(h) & (far > 0), far, h)
                k = ~(np.isnan(h) & (far < 0))
                p, h = p[k], h[k]
                total[lod, name] = total.get((lod, name), 0) + len(np.unique(np.floor(p[:, :2]), axis=0))
                k = np.isnan(h)
                if name == "gutter" and k.any():                               # in a tight corner a pan runs on under the kerb stone, out of sight
                    k[k] = ~(OVER.near(p[k], .3) > p[k][:, 2])
                note(name + " with no road under it", p[k])
                note(name + " sunk", p[h < 0], h[h < 0])
                k = (h >= 0) & (h < CLOSE)
                note(name + " too close", p[k], h[k])
                k = h > HIGH
                note(name + " floats", p[k], h[k])
            for n in ("ground", "bridges"):
                if (n, "paint") in M:
                    t, c = M[n, "paint"]
                    yellow.append(t[(c[:, 2] < .1) & (c[:, 0] > .6)])
            t = get("kerb")
            if len(t):                                                     # feet: the lowest edges of the upright faces, 1 cm before the stone
                n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
                n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
                k = np.abs(n[:, 2]) < .5
                t, n = t[k], n[k]
                a, b, n = t.reshape(-1, 3), np.roll(t, -1, 1).reshape(-1, 3), np.repeat(n, 3, 0)      # all their edges; of those over one spot the lowest counts
                l = np.hypot(*(b - a)[:, :2].T)
                k = (np.abs(a[:, 2] - b[:, 2]) < .08 * l) & (l > .05)
                m, n = (a + b)[k] / 2, n[k]
                low = cKDTree(m[:, :2]).query_pairs(.045, output_type="ndarray") if len(m) else np.zeros((0, 2), int)      # of all faces of one stone only the lowest
                z = m[:, 2].copy()
                np.minimum.at(z, low[:, 0], m[low[:, 1], 2])
                np.minimum.at(z, low[:, 1], m[low[:, 0], 2])
                k = m[:, 2] < z + .002
                m, n = m[k], n[k]
                for sg in (1, -1):                                             # the side where the road is
                    p = m + np.c_[n[:, :2], 0 * n[:, 2]] * .01 * sg
                    z = p[:, 2] - RG.near(p, .1)
                    note("kerb foot above the road", p[z > .006], z[z > .006])
                plate = get("kerb")
                plate = plate[flat(plate)]
                e = np.linalg.norm(plate - np.roll(plate, 1, 1), axis=2)
                plate = plate[(np.abs(e.max(1) - 1.62) < .03) & (np.abs(e.min(1) - .61) < .02)]
                if len(plate):                                                 # warning plates of the kerb ramps
                    p, _ = inside(plate, .2)
                    h = p[:, 2] - A.near(p, .3)
                    note("plate sunk", p[h < 0], h[h < 0])
                    note("plate floats", p[h > .03], h[h > .03])
            for ax, v in ((0, i * T), (0, (i + 1) * T), (1, -j * T), (1, -(j + 1) * T)):       # the road along the tile's border, 2 mm inside
                u = np.arange(.25, T, .5) + ((-(j + 1) * T) if ax == 0 else i * T)
                p = np.zeros((len(u), 3))
                p[:, ax], p[:, 1 - ax] = v + (.002 if v == (i * T, -(j + 1) * T)[ax] else -.002), u
                d, w = kt.query(p[:, :2])
                p[:, 2] = way[w, 2]
                k = d < REACH
                rim.setdefault((ax, v), {}).setdefault((i, j), {}).update({float(x): (float(z), y) for x, z, y in zip(u[k], R0.near(p[k], 3.0), p[k])})
        for (ax, v), two in rim.items():
            if len(two) < 2:
                continue
            by = collections.defaultdict(list)
            for e in two.values():
                for u, z in e.items():
                    by[u].append(z)
            for u, z in by.items():
                if len(z) == 2:
                    a, b = z[0][0], z[1][0]
                    if np.isnan(a) != np.isnan(b):
                        if both(z[0][1], ax):
                            note("tile border: road ends", z[0][1][None])
                    elif abs(a - b) > .004:
                        note("tile border: step", z[0][1][None], np.array([abs(a - b)]))
        for x, s, side in [] if lod else broken(np.concatenate(yellow) if yellow else np.zeros((0, 3, 3)), q, way, head):
            note("double line with one line gone" if side else "double line gone", x[None])
        r = {}
        for (what, s), c in cells.items():
            r.setdefault(what, {})[s] = len(c)
        out[lod] = r
    return out, spots, total, missing


def broken(t, q, way, head, longest=14.0):
    """Points of the set path beside which a double yellow line breaks off and goes on within a few metres: (place, metre, one line only)."""
    if not len(t):
        return []
    Y = Top(t)
    u = np.arange(-3.6, 3.61, .055)
    from scipy.spatial import cKDTree
    k = cKDTree(way[:, :2]).query_ball_point(t[..., :2].mean(1), 14.0)       # only where such a line is near
    some = np.zeros(len(q), bool)
    some[np.unique(np.concatenate([np.asarray(x, int) for x in k]))] = True
    some = np.flatnonzero(some)
    r = np.stack([head[:, 1], -head[:, 0]], 1)
    n = np.zeros((len(q), 2), int)
    at = np.full((len(q), 2), np.nan)
    for a in range(0, len(some), 500):
        i = some[a:a + 500]
        p = np.concatenate([way[i, None, :2] + r[i, None] * u[None, :, None], np.repeat(way[i, None, 2:], len(u), 1)], 2)
        h = np.isfinite(Y.near(p.reshape(-1, 3))).reshape(-1, len(u))
        for k, row in zip(i, h):
            e = np.flatnonzero(np.diff(np.r_[0, row.astype(int), 0]))
            m = (u[e[::2]] + u[e[1::2] - 1]) / 2
            for side, x in ((0, m[m < 0][::-1]), (1, m[m >= 0])):             # the nearest line on each side
                if len(x):
                    n[k, side] = 1 + (len(x) > 1 and abs(x[1] - x[0]) < .45)
                    at[k, side] = x[:2].mean() if n[k, side] == 2 else x[0]
    out = []
    for side in (0, 1):
        two = np.flatnonzero(n[:, side] == 2)
        for a, b in zip(two, two[1:]):
            if 1 < b - a <= longest and abs(at[a, side] - at[b, side]) < .8:
                for k in range(a + 1, b):
                    w = at[a, side] + (at[b, side] - at[a, side]) * (k - a) / (b - a)
                    out.append((np.r_[way[k, :2] + r[k] * w, way[k, 2]], q[k], n[k, side] == 1 and abs(at[k, side] - w) < .6))
    return out


def show(out, total, missing, spots, lines=False):
    for lod, r in out.items():
        print(f"level {lod}: looked at", ", ".join(f"{v} m2 cells of {k[1]}" for k, v in total.items() if k[0] == lod))
        for what, d in sorted(r.items()):
            print(f"  {what}: {sum(d.values())} m |", ", ".join(f"km {k}: {v}" for k, v in sorted(d.items(), key=lambda x: -x[1])[:14]))
        if not r:
            print("  nothing found")
    if missing:
        print("tiles beside the path that are not built:", missing)
    if lines:
        for s in sorted(spots, key=lambda s: (s[1], s[2])):
            print("%d  %s  km %.3f  x %.2f north %.2f  %.1f mm" % s)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("slug")
    p.add_argument("--km", type=float, nargs=2)
    p.add_argument("--lod", type=int, nargs="+", default=[0, 1])
    p.add_argument("--dir")
    p.add_argument("--list", action="store_true")
    a = p.parse_args()
    o, s, t, m = measure(a.slug, a.lod, a.km, a.dir)
    show(o, t, m, s, a.list)


if __name__ == "__main__":
    main()
