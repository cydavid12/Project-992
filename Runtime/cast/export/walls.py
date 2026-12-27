#!/usr/bin/env python3
"""The built city as a walker meets it: every real triangle between knee and head (houses, the fronts of Runtime/facades, street furniture, trunks and bushes, cars in their bays) and the ground his feet are on.
places.py plans with it, tests/walls.py measures with it. Axes and metres of the engine (x east, y up, z south).
A body is an upright cylinder, 0.25 m in radius, from 0.3 to 1.7 m over the ground: World.clear(points) = metres from its axis to the nearest triangle at that height (0: inside), exact, no raster."""
import collections, glob, json, math, os, pickle, re, struct, sys
import numba
import numpy as np
import shapely
from shapely.geometry import LineString, Polygon, box
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
CACHE = os.environ.get("P992_CACHE", os.path.join(ROOT, "cache"))                # the built city; may lie in another checkout
T, CELL, LOW, HIGH, BODY, FAR = 256., 1., .30, 1.70, .25, 1.45
GROUND = {"asphalt": 1, "road_concrete": 2, "asphalt_lot": 3, "gutter": 4, "pavement": 5, "plaza": 6, "concrete_lot": 7, "grass": 8, "pitch": 8, "dune": 9, "sand": 9, "concrete": 10, "kerb": 11}      # what somebody can stand on
FLAT = ("stud", "leaf_litter", "hump")                                          # one steps on or over these
KINDS = ["house", "front", "furniture", "plant", "parked car", "inside a house"]


def _glb(path):
    """[(mesh name, material, positions, triangles)]"""
    b = open(path, "rb").read(); n = struct.unpack("<I", b[12:16])[0]; j = json.loads(b[20:20 + n]); d = memoryview(b)[28 + n:]; ty = {5126: np.float32, 5125: np.uint32, 5123: np.uint16, 5121: np.uint8}; w = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}; out = []

    def acc(i):
        a = j["accessors"][i]; v = j["bufferViews"][a["bufferView"]]; o = v.get("byteOffset", 0) + a.get("byteOffset", 0); t = np.dtype(ty[a["componentType"]]); c = w[a["type"]]
        if v.get("byteStride", t.itemsize * c) != t.itemsize * c:
            return np.stack([np.frombuffer(d, t, c, o + k * v["byteStride"]) for k in range(a["count"])])
        return np.frombuffer(d, t, a["count"] * c, o).reshape(-1, c)
    for m in j["meshes"]:
        for p in m["primitives"]:
            out.append((m["name"], j["materials"][p["material"]].get("name", "") if "material" in p else "", acc(p["attributes"]["POSITION"]), acc(p["indices"]).reshape(-1, 3).astype(np.int64)))
    return out


def _slice(tri, lo, hi):
    """Outline seen from above of what lies between two heights: polygon (x, z) or None."""
    t = tri[(tri[..., 1].min(1) < hi) & (tri[..., 1].max(1) > lo)]
    if not len(t):
        return None
    out = []
    for q in t:
        for h, s in ((lo, 1), (hi, -1)):
            r = []
            for a, b in zip(q, np.roll(q, -1, 0)):
                u, v = (a[1] - h) * s, (b[1] - h) * s
                if u >= 0:
                    r.append(a)
                if (u < 0) != (v < 0):
                    r.append(a + (b - a) * (u / (u - v)))
            q = np.array(r).reshape(-1, 3)
            if len(q) < 1:
                break
        if len(q):
            out.append(shapely.MultiPoint(q[:, [0, 2]]).convex_hull.buffer(.004, 1))
    g = shapely.union_all(out).buffer(.03, 2).buffer(-.03, 2).simplify(.012) if out else None
    return None if g is None or g.is_empty else g


def _flat(g, y=0.):
    """Triangles (n, 3, 3) of a polygon lying at height y."""
    import mapbox_earcut as ec
    out = []
    for p in getattr(g, "geoms", [g]):
        if p.geom_type != "Polygon" or p.is_empty:
            continue
        r = [np.asarray(q.coords)[:-1, :2] for q in (p.exterior, *p.interiors)]; v = np.concatenate(r); i = ec.triangulate_float64(v, np.cumsum([len(q) for q in r]).astype(np.uint32)).reshape(-1, 3); out.append(np.stack([v[:, 0], np.full(len(v), y), v[:, 1]], 1)[i])
    return np.concatenate(out) if out else np.zeros((0, 3, 3))


def _place(tri, r, scale=True):
    """Flat triangles of one kind at the rows x, y, z, yaw, scale."""
    c, s = np.cos(r[:, 3]) * r[:, 4], np.sin(r[:, 3]) * r[:, 4]; x, z = tri[None, ..., 0], tri[None, ..., 2]; c, s = c[:, None, None], s[:, None, None]
    return np.stack([r[:, 0, None, None] + c * x + s * z, np.broadcast_to(r[:, 1, None, None] + tri[None, ..., 1], (len(r), *tri.shape[:2])), r[:, 2, None, None] + c * z - s * x], -1).reshape(-1, 3, 3)


@numba.njit(cache=True)
def _cells(tri, reach, x0, z0, nx, nz, cell, count, fill, at):
    """Lists the triangles of every cell: once to count, once to fill."""
    for k in range(len(tri)):
        a = tri[k]; lx = min(a[0, 0], a[1, 0], a[2, 0]) - reach; hx = max(a[0, 0], a[1, 0], a[2, 0]) + reach; lz = min(a[0, 2], a[1, 2], a[2, 2]) - reach; hz = max(a[0, 2], a[1, 2], a[2, 2]) + reach
        for i in range(max(int((lx - x0) / cell), 0), min(int((hx - x0) / cell), nx - 1) + 1):
            for j in range(max(int((lz - z0) / cell), 0), min(int((hz - z0) / cell), nz - 1) + 1):
                c = i * nz + j
                if fill:
                    at[count[c]] = k
                count[c] += 1


@numba.njit(cache=True)
def _dist(a, x, z, lo, hi):
    """Metres seen from above from (x, z) to the part of triangle a between the heights lo and hi; 1e9: none."""
    p = np.empty((8, 3)); q = np.empty((8, 3)); n = 3
    for i in range(3):
        for k in range(3):
            p[i, k] = a[i, k]
    for s in (0, 1):
        h, g = (lo, 1.) if s == 0 else (hi, -1.); m = 0
        for i in range(n):
            j = i + 1 if i + 1 < n else 0; u, v = (p[i, 1] - h) * g, (p[j, 1] - h) * g
            if u >= 0:
                q[m] = p[i]; m += 1
            if (u < 0) != (v < 0):
                f = u / (u - v)
                for k in range(3):
                    q[m, k] = p[i, k] + (p[j, k] - p[i, k]) * f
                m += 1
        if m == 0:
            return 1e9
        p, q = q, p; n = m
    best, pos, neg = 1e18, False, False
    for i in range(n):
        j = i + 1 if i + 1 < n else 0; ex, ez = p[j, 0] - p[i, 0], p[j, 2] - p[i, 2]; dx, dz = x - p[i, 0], z - p[i, 2]; L = ex * ex + ez * ez; f = 0. if L < 1e-12 else min(max((dx * ex + dz * ez) / L, 0.), 1.)
        rx, rz = dx - ex * f, dz - ez * f; best = min(best, rx * rx + rz * rz); c = ex * dz - ez * dx
        if c > 1e-9: pos = True
        elif c < -1e-9: neg = True
        elif L > 1e-12: pos = pos
    if pos != neg:                                                              # on the same side of every edge: under or over it. A wall seen edge-on has both signs or none
        ar = 0.
        for i in range(1, n - 1):
            ar += abs((p[i, 0] - p[0, 0]) * (p[i + 1, 2] - p[0, 2]) - (p[i, 2] - p[0, 2]) * (p[i + 1, 0] - p[0, 0]))
        if ar > 1e-5:
            return 0.
    return math.sqrt(best)


@numba.njit(cache=True, parallel=True)
def _clear(P, tri, first, item, x0, z0, nx, nz, cell, far, low, high, who, kind, skip):
    out = np.full(len(P), far)
    for k in numba.prange(len(P)):
        x, y, z = P[k]; i, j = int((x - x0) / cell), int((z - z0) / cell); who[k] = -1
        if not (y == y) or i < 0 or j < 0 or i >= nx or j >= nz:
            continue
        c = i * nz + j
        for m in range(first[c], first[c + 1]):
            a = tri[item[m]]
            if kind[item[m]] == skip:
                continue
            if max(a[0, 1], a[1, 1], a[2, 1]) < y + low or min(a[0, 1], a[1, 1], a[2, 1]) > y + high:
                continue
            d = _dist(a, x, z, y + low, y + high)
            if d < out[k]:
                out[k] = d; who[k] = item[m]
    return out


@numba.njit(cache=True, parallel=True)
def _ground(P, tri, first, item, x0, z0, nx, nz, cell, up, down, who):
    out = np.full(len(P), np.nan)
    for k in numba.prange(len(P)):
        x, y, z = P[k]; i, j = int((x - x0) / cell), int((z - z0) / cell); who[k] = -1; best = 1e9
        if not (y == y) or i < 0 or j < 0 or i >= nx or j >= nz:
            continue
        c = i * nz + j
        for m in range(first[c], first[c + 1]):
            a = tri[item[m]]; ex, ez, fx, fz = a[1, 0] - a[0, 0], a[1, 2] - a[0, 2], a[2, 0] - a[0, 0], a[2, 2] - a[0, 2]; D = ex * fz - ez * fx
            if abs(D) < 1e-9:
                continue
            dx, dz = x - a[0, 0], z - a[0, 2]; u, v = (dx * fz - dz * fx) / D, (ex * dz - ez * dx) / D
            if u < -1e-4 or v < -1e-4 or u + v > 1.0002:
                continue
            h = a[0, 1] + u * (a[1, 1] - a[0, 1]) + v * (a[2, 1] - a[0, 1])
            if h <= y + up and h >= y - down and (out[k] != out[k] or h > out[k]):      # the highest surface within reach is the one that is seen
                out[k] = h; who[k] = item[m]
    return out


@numba.njit(cache=True)
def _reach(w, g):
    """Which triangles lie at the height of a person who stands on any ground within 8 m of them."""
    C = 8.; x0, z0, x1, z1 = 1e9, 1e9, -1e9, -1e9
    for t in range(len(g)):
        for i in range(3):
            x0, z0, x1, z1 = min(x0, g[t, i, 0]), min(z0, g[t, i, 2]), max(x1, g[t, i, 0]), max(z1, g[t, i, 2])
    nx, nz = int((x1 - x0) / C) + 3, int((z1 - z0) / C) + 3; lo, hi = np.full((nx, nz), 1e9), np.full((nx, nz), -1e9); out = np.zeros(len(w), np.bool_)
    for t in range(len(g)):
        a = g[t]; l, h = min(a[0, 1], a[1, 1], a[2, 1]), max(a[0, 1], a[1, 1], a[2, 1])
        for i in range(int((min(a[0, 0], a[1, 0], a[2, 0]) - x0) / C), int((max(a[0, 0], a[1, 0], a[2, 0]) - x0) / C) + 3):
            for j in range(int((min(a[0, 2], a[1, 2], a[2, 2]) - z0) / C), int((max(a[0, 2], a[1, 2], a[2, 2]) - z0) / C) + 3):
                if i < nx and j < nz:
                    lo[i, j] = min(lo[i, j], l); hi[i, j] = max(hi[i, j], h)
    for t in range(len(w)):
        a = w[t]; l, h = min(a[0, 1], a[1, 1], a[2, 1]), max(a[0, 1], a[1, 1], a[2, 1])
        for i in range(max(int((min(a[0, 0], a[1, 0], a[2, 0]) - x0) / C) + 1, 0), min(int((max(a[0, 0], a[1, 0], a[2, 0]) - x0) / C) + 1, nx - 1) + 1):
            for j in range(max(int((min(a[0, 2], a[1, 2], a[2, 2]) - z0) / C) + 1, 0), min(int((max(a[0, 2], a[1, 2], a[2, 2]) - z0) / C) + 1, nz - 1) + 1):
                if h > lo[i, j] + LOW and l < hi[i, j] + HIGH:
                    out[t] = True
    return out


class Hash:
    def __init__(self, tri, reach, cell=CELL):
        self.tri = tri = tri.astype(np.float32); lo, hi = tri.reshape(-1, 3).min(0) - reach - 1, tri.reshape(-1, 3).max(0) + reach + 1; self.x0, self.z0, self.cell = float(lo[0]), float(lo[2]), cell
        self.nx, self.nz = int((hi[0] - lo[0]) / cell) + 1, int((hi[2] - lo[2]) / cell) + 1; n = np.zeros(self.nx * self.nz + 1, np.int64); a = (self.x0, self.z0, self.nx, self.nz, cell)
        _cells(self.tri, reach, *a, n, False, np.zeros(1, np.int32)); self.first = np.r_[0, np.cumsum(n[:-1])]; item = np.zeros(self.first[-1], np.int32); _cells(self.tri, reach, *a, self.first.copy(), True, item); self.item = item; self.a = a


def city(slug, **how):
    """The city, kept in the file P992_WALLS for the next one who asks (2 GB; only while working on this)."""
    f = os.environ.get("P992_WALLS", "")
    if f and os.path.exists(f):
        return pickle.load(open(f, "rb"))
    W = World(slug, **how)
    if f:
        pickle.dump(W, open(f, "wb"), 4)
    return W


class World:
    def __init__(self, slug="miami", reach=170., bays=None, only=None, say=print):
        """bays: rows x, y, z, yaw of the parking bays (their cars count as walls). only: (x0, z0, x1, z1) for a piece of the city."""
        self.slug = slug; line = np.array(json.load(open(os.path.join(ROOT, "Runtime", "director", "paths", slug + ".json")))["line"], float); self.line = line; way = LineString(line[:, [0, 2]]); self.way = way
        self.zone = way.simplify(3).buffer(reach) if only is None else way.simplify(3).buffer(reach).intersection(box(*only)); shapely.prepare(self.zone); tiles = os.path.join(CACHE, "worldgen", slug, "tiles"); W, K, G, M = [], [], [], []

        def add(tri, kind):
            if len(tri):
                W.append(tri.astype(np.float32)); K.append(np.full(len(tri), kind, np.uint8))
        near = lambda q: shapely.contains_xy(self.zone, q[..., 0], q[..., 2])   # noqa: E731
        for f in sorted(glob.glob(os.path.join(tiles, "tile_*_lod0.glb"))):
            i, j = map(int, os.path.basename(f)[5:-9].split("_")); o = np.array([i * T, 0, j * T])
            if not self.zone.intersects(box(i * T - 10, j * T - 10, i * T + T + 10, j * T + T + 10)):
                continue
            for name, mat, v, t in _glb(f):
                if name == "verge" or name.endswith(("_body", "_plain", "_far")) or mat in ("paint", "grime", "shade"):
                    continue
                q = v[t] + o; q = q[near(q).any(1) | near(q.mean(1))]
                if not len(q):
                    continue
                n = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]); n = np.abs(n[:, 1]) / np.maximum(np.linalg.norm(n, axis=1), 1e-12)
                if mat in GROUND and not name.startswith("houses"):
                    k = n > .6; G.append(q[k].astype(np.float32)); M.append(np.full(k.sum(), GROUND[mat], np.uint8))
                add(q, 0)
            s = f[:-4] + ".json"
            for k, r in (json.load(open(s)) if os.path.exists(s) else {}).items():
                if k == "plants" or any(w in k for w in FLAT) or not r:
                    continue
                g = self._thing(k)
                if g is not None:
                    r = np.array(r, float)[:, :5] + [i * T, 0, j * T, 0, 0]; r = r[near(r)]; add(_place(g, r), 2)
        for f in sorted(glob.glob(os.path.join(CACHE, "facades", slug, "*.json"))):
            i = json.load(open(f)); x, y, z = i["origin"]; c, s = math.cos(i["yaw"]), math.sin(i["yaw"])
            for part in ("_lod0.glb", "_near.glb"):
                p = f[:-5] + part
                if not os.path.exists(p) or part == "_near.glb" and not i.get("near", 1):
                    continue
                for name, mat, v, t in _glb(p):
                    if mat in ("glow", "shade", "bulb"):                        # light, not matter
                        continue
                    q = np.stack([x + c * v[:, 0] + s * v[:, 2], y + v[:, 1], z + c * v[:, 2] - s * v[:, 0]], 1)[t]; q = q[(q[..., 1].min(1) < y + 25) & near(q).any(1)] if len(q) else q; add(q, 1)
        for f in sorted(glob.glob(os.path.join(CACHE, "worlds", slug, "nature", "*_*.json"))):
            i, j = map(int, os.path.basename(f)[:-5].split("_"))
            if not self.zone.intersects(box(i * T, j * T, i * T + T, j * T + T)):
                continue
            for k, r in json.load(open(f))["plants"].items():
                if k.startswith("tree_pit"):
                    continue
                r = np.array(r, float).reshape(-1, 7)[:, :5] + [i * T, 0, j * T, 0, 0]; r = r[near(r)]
                for size in np.unique(np.round(r[:, 4] * 10)) if len(r) else ():
                    g = self._plant(k, size / 10)
                    if g is not None:
                        add(_place(g, r[np.round(r[:, 4] * 10) == size]), 3)
        for b in json.load(open(os.path.join(CACHE, "worldgen", slug, "buildings.json")))["buildings"]:      # no triangle is near somebody in the middle of a room
            p = Polygon([(a[0], -a[1]) for a in b["footprint"]]).buffer(0)
            if "#" in b["id"] or not p.intersects(self.zone):
                continue
            g = _flat(p.buffer(-.45))
            for h in (.0, 1.3, 2.6):
                if b["base"] + h < b["top"]:
                    add(g + [0, b["base"] + h + .5, 0], 5)
        if bays is not None and len(bays):                                       # the longest car that parks there, with the faults its driver makes
            bays = bays[near(bays)]; g = _flat(box(-1.08, -2.95, 1.08, 2.95), 1.0); add(_place(g, np.c_[bays, np.ones(len(bays))]), 4)
        self.kind = np.concatenate(K); w = np.concatenate(W); g = np.concatenate(G); self.mat = np.concatenate(M); del W, G, K
        k = _reach(w, g); w, self.kind = w[k], self.kind[k]; self.w = Hash(w, FAR); self.g = Hash(g, .02)      # roofs and upper floors are in nobody's way
        say("walls: %d triangles in the way (%s), %d of ground" % (len(w), ", ".join("%s %d" % (KINDS[i], (self.kind == i).sum()) for i in range(6)), len(self.mat)))

    _things = {}

    def _thing(self, k):
        n = k[3:] if k.startswith("st_") else k; n = re.sub(r"_\d$", "", n)
        if n not in self._things:
            p = os.path.join(CACHE, "streets", "furniture", n + ".glb"); g = None
            if os.path.exists(p):
                q = [v[t] for name, _, v, t in _glb(p) if name.endswith("LOD0")]; g = _slice(np.concatenate(q), LOW - .02, HIGH + .02); g = _flat(g, 1.) if g is not None else None
            else:
                print("walls: no mesh of", n)
            self._things[n] = g
        return self._things[n]

    _plants = {}

    def _plant(self, k, size):
        if (k, size) not in self._plants:
            sp, _, v = k.partition("|"); p = os.path.join(CACHE, "nature", "mesh", "%s_%s_0.bin" % (sp, v or 0)); g = None
            if os.path.exists(p) and size > 0:
                b = open(p, "rb").read(); n = int.from_bytes(b[:4], "little"); at = 4 + n; q = []
                for m in json.loads(b[4:4 + n])["parts"]:
                    x = np.frombuffer(b, "<f4", m["nv"] * 3, at).reshape(-1, 3); i = np.frombuffer(b, "<u4", m["ni"], at + m["nv"] * 56).reshape(-1, 3); q.append(x[i]); at += m["nv"] * 56 + m["ni"] * 4 + (4 * m["nv"] if m.get("side") else 0) + (4 * m["nv"] if m.get("open") else 0)
                q = np.concatenate(q); g = _slice(q, (LOW - .02) / size, (HIGH + .02) / size)
                if g is not None:                                               # leaves: what looks closed from outside counts as closed
                    g = g.buffer(.12 / size, 2).buffer(-.12 / size, 2).simplify(.05 / size); g = _flat(shapely.union_all([Polygon(q.exterior) for q in getattr(g, "geoms", [g]) if q.geom_type == "Polygon"]), 1.)
            self._plants[k, size] = g
        return self._plants[k, size]

    def clear(self, p, who=False, skip=99):
        """Metres from the axis of a body whose feet are at p (n, 3) to the nearest triangle between knee and head, at most 1.45 (FAR). who: also the kind, 255 for none. skip: a kind that does not count."""
        p = np.asarray(p, np.float64).reshape(-1, 3); w = np.empty(len(p), np.int64); h = self.w; d = _clear(p, h.tri, h.first, h.item, *h.a, FAR, LOW, HIGH, w, self.kind, skip)
        return (d, np.where(w >= 0, self.kind[w], 255).astype(int)) if who else d

    def ground(self, p, up=.45, down=.8):
        """Height of the drawn ground under p, looked for from up above to down below it (nan: none), and its material (GROUND; 0: none)."""
        p = np.asarray(p, np.float64).reshape(-1, 3); w = np.empty(len(p), np.int64); h = self.g; y = _ground(p, h.tri, h.first, h.item, *h.a, up, down, w)
        return y, np.where(w >= 0, self.mat[w], 0).astype(int)
