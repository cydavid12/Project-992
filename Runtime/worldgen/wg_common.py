"""Shared helpers of the city factory: paths, district files, stable random numbers, mesh buffers, glTF writer. numpy only."""
import hashlib
import json
import os
import struct
import sys

import numpy as np
import shapely

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
CACHE = os.environ.get("P992_WORLDGEN", os.path.join(ROOT, "cache", "worldgen"))
if os.path.join(ROOT, "World") not in sys.path:
    sys.path.append(os.path.join(ROOT, "World"))


def district(slug):
    return json.load(open(os.path.join(HERE, "districts", slug + ".json")))


def measured(slug):
    """Laser measurements of a district, made by Runtime/data/lidar: (bridges and raised approaches from districts/<slug>_measured.json, houses by id from roofs_<slug>.json.gz). Empty where a place has none."""
    import gzip
    a, b = measured_files(slug)
    return json.load(open(a)) if os.path.exists(a) else {}, json.loads(gzip.open(b).read())["houses"] if os.path.exists(b) else {}


def measured_files(slug):
    return os.path.join(HERE, "districts", slug + "_measured.json"), os.path.join(ROOT, "Runtime", "data", "lidar", "roofs_%s.json.gz" % slug)


def place_file(slug, name):
    return os.path.join(ROOT, "Runtime", "places", slug, name)


def place_module(slug, name):
    """Optional module of a place, Runtime/places/<slug>/<name>.py, or None."""
    p = place_file(slug, name + ".py")
    if not os.path.exists(p):
        return None
    import importlib.util
    s = importlib.util.spec_from_file_location("place_" + slug.replace("-", "_") + "_" + name, p)
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


def region(q):
    """One polygon or a list of polygons from a district file."""
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    return Polygon(q) if not isinstance(q[0][0], (list, tuple)) else unary_union([Polygon(p) for p in q])


def path_tiles(d, reach=1):
    """Tiles within `reach` of the place's set path; None when it has none yet."""
    p = os.path.join(ROOT, d.get("path") or "Runtime/director/paths/%s.json" % d["slug"])
    if not os.path.exists(p):
        return None
    t = json.load(open(p))["tiles"]
    return {(x + a, y + b) for x, y in t for a in range(-reach, reach + 1) for b in range(-reach, reach + 1)}


def path_line(d):
    """The set path as a line, x east, y north; None when the place has none yet."""
    from shapely.geometry import LineString
    p = os.path.join(ROOT, d.get("path") or "Runtime/director/paths/%s.json" % d["slug"])
    return LineString([(q[0], -q[2]) for q in json.load(open(p))["line"]]) if os.path.exists(p) else None


class Local:
    """A city-sized polygon cut into cells, for many small questions. distance() is exact up to `reach` metres and never less than `reach` beyond."""

    def __init__(self, g, cell=128.0, reach=12.0):
        import shapely
        self.s, self.c, self.r, self.parts, self.known = shapely, cell, reach, [shapely.make_valid(q) for q in getattr(g, "geoms", [g])], {}
        self.tree = shapely.STRtree(self.parts)

    def _at(self, p):
        k = (int(p.x // self.c), int(p.y // self.c))
        if k not in self.known:
            b = self.s.box(k[0] * self.c - self.r, k[1] * self.c - self.r, (k[0] + 1) * self.c + self.r, (k[1] + 1) * self.c + self.r)
            q = [self.parts[i].intersection(b) for i in self.tree.query(b)]
            g = self.s.union_all(q) if q else None
            self.known[k] = None if g is None or g.is_empty else g
            if self.known[k] is not None:
                self.s.prepare(self.known[k])
        return self.known[k]

    def distance(self, p):
        g = self._at(p)
        return self.r if g is None else min(self.r, g.distance(p))

    def contains(self, p):
        g = self._at(p)
        return g is not None and g.contains(p)


def out(slug, *p):
    q = os.path.join(CACHE, slug, *p)
    os.makedirs(os.path.dirname(q), exist_ok=True)
    return q


def rng(*key):
    """Random generator that depends only on the key (place, object id, purpose): a rebuild is identical and local edits stay local."""
    return np.random.Generator(np.random.PCG64(int.from_bytes(hashlib.sha256(repr(key).encode()).digest()[:8], "little")))


def srgb(h):
    c = np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)]) / 255.0
    return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)


def mark_sides(p, v):
    """How a road mark may be widened far away (Runtime/streets/godot/streets/thin.gdshaderinc): for every point v of the polygon p the way from the middle of the mark to it,
    (n, 4): across x, y and along x, y in metres. Dashes, bars and straight lines have both; curved lines only across; arrows, letters and areas 0 = never widened."""
    v = np.asarray(v, float)[:, :2]
    out = np.zeros((len(v), 4), np.float32)
    if p.is_empty or p.geom_type != "Polygon" or not len(v):
        return out
    box = shapely.minimum_rotated_rectangle(p)
    if box.geom_type == "Polygon" and p.area > .9 * box.area:
        c = np.asarray(box.exterior.coords)[:4]
        a, b = c[1] - c[0], c[2] - c[1]
        a, b = (a, b) if a @ a <= b @ b else (b, a)
        d = v - c.mean(0)
        for k, e in ((0, a), (2, b)):
            e = e / max(np.hypot(*e), 1e-9)
            out[:, k:k + 2] = (d @ e)[:, None] * e
        return out
    w = 2 * p.area / p.length                                            # a long strip: this is its width
    if w > .7 or p.area < 6 * w * w or len(p.interiors):
        return out
    ring, q = p.exterior, shapely.points(v)
    s = shapely.line_locate_point(ring, q)
    t = shapely.get_coordinates(shapely.line_interpolate_point(ring, (s + .03) % ring.length)) - shapely.get_coordinates(shapely.line_interpolate_point(ring, (s - .03) % ring.length))
    n = np.c_[t[:, 1], -t[:, 0]] / np.maximum(np.hypot(*t.T), 1e-9)[:, None]
    n *= 1 if ring.is_ccw else -1                                        # outward
    out[:, :2] = n * np.clip(w / 2 - shapely.distance(ring, q), 0, None)[:, None]
    return out


class Mesh:
    """Triangle soup per material, frame x east, y north, z up. Attributes: uv (metres unless noted), uv2, col (rgba linear), c0 (4 floats, TEXCOORD_2 + _3)."""

    def __init__(self):
        self.parts = {}

    def add(self, mat, v, f, n=None, uv=None, uv2=None, col=None, c0=None):
        v = np.asarray(v, np.float64).reshape(-1, 3)
        f = np.asarray(f, np.int64).reshape(-1, 3)
        k = len(v)
        if not k or not len(f):
            return
        full = lambda a, w, d: np.broadcast_to(np.asarray(d if a is None else a, np.float32), (k, w)).copy()
        if n is None:
            t = v[f]
            fn = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
            n = np.zeros((k, 3))
            for i in range(3):
                np.add.at(n, f[:, i], fn)
            n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
        col = np.asarray((1, 1, 1, 1) if col is None else col, np.float32)
        if col.shape[-1] == 3:
            col = np.concatenate([col, np.ones(col.shape[:-1] + (1,), np.float32)], -1)
        self.parts.setdefault(mat, []).append((v, f, full(n, 3, (0, 0, 1)), full(uv, 2, (0, 0)), full(uv2, 2, (0, 0)), full(col, 4, (1, 1, 1, 1)), full(c0, 4, (0, 0, 0, 0))))

    def quads(self, mat, p, n=None, uv=None, uv2=None, col=None, c0=None):
        """p: (k, 4, 3) corners, counter-clockwise seen from outside. Attributes per quad (k, w) or per corner (k, 4, w)."""
        p = np.asarray(p, float).reshape(-1, 4, 3)
        k = len(p)
        if not k:
            return
        if n is None:
            n = np.cross(p[:, 1] - p[:, 0], p[:, 3] - p[:, 0])
            n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)

        def ex(a, corner=False):
            if a is None:
                return None
            a = np.asarray(a, float)
            if a.ndim == 2 and corner:                       # one pattern of four corners for every quad
                a = np.broadcast_to(a[None], (k, 4, a.shape[1]))
            elif a.ndim == 1:
                a = np.broadcast_to(a, (k, 4, a.shape[0]))
            elif a.ndim == 2:
                a = np.broadcast_to(a[:, None], (k, 4, a.shape[1]))
            return a.reshape(k * 4, -1)
        f = (np.arange(k)[:, None] * 4 + np.array([[0, 1, 2, 0, 2, 3]])).reshape(-1, 3)
        self.add(mat, p.reshape(-1, 3), f, ex(n), ex(uv, True), ex(uv2), ex(col), ex(c0))

    def merge(self, o):
        for k, l in o.parts.items():
            self.parts.setdefault(k, []).extend(l)

    def joined(self):
        r = {}
        for m in sorted(self.parts):
            l = self.parts[m]
            off = np.cumsum([0] + [len(p[0]) for p in l[:-1]])
            r[m] = (np.concatenate([p[0] for p in l]), np.concatenate([p[1] + o for p, o in zip(l, off)]), *[np.concatenate([p[i] for p in l]) for i in range(2, 7)])
        return r

    def tris(self):
        return sum(len(p[1]) for l in self.parts.values() for p in l)


def weld(v, f, attrs, tol=1e-4):
    """Merge equal vertices (position and all attributes)."""
    key = np.round(np.concatenate([v / tol] + [a / 1e-3 for a in attrs], 1)).astype(np.int64)
    key = np.ascontiguousarray(key).view(np.dtype((np.void, key.dtype.itemsize * key.shape[1]))).ravel()
    _, first, inv = np.unique(key, return_index=True, return_inverse=True)
    order = np.argsort(first, kind="stable")                             # keep original order: stable files and good vertex cache use
    rank = np.empty(len(order), np.int64)
    rank[order] = np.arange(len(order))
    keep = first[order]
    f = rank[inv.ravel()][f]
    f = f[(f[:, 0] != f[:, 1]) & (f[:, 1] != f[:, 2]) & (f[:, 0] != f[:, 2])]
    return v[keep], f, [a[keep] for a in attrs]


def write_glb(path, meshes, origin=(0, 0, 0), extras=None):
    """meshes: {node name: Mesh}. Written Y up (x, z, -y), relative to origin. UV in glTF orientation (v grows downward is NOT applied: uv are metres)."""
    j = {"asset": {"version": "2.0", "generator": "p992 worldgen"}, "scene": 0, "scenes": [{"nodes": []}], "nodes": [], "meshes": [], "materials": [], "accessors": [], "bufferViews": [], "buffers": []}
    blob, mats = [], {}
    size = 0

    def acc(a, typ, ct, target, mm=False):
        nonlocal size
        b = a.tobytes()
        b += b"\0" * (-len(b) % 4)
        j["bufferViews"].append({"buffer": 0, "byteOffset": size, "byteLength": a.nbytes, "target": target})
        e = {"bufferView": len(j["bufferViews"]) - 1, "componentType": ct, "count": len(a) if typ != "SCALAR" else a.size, "type": typ}
        if mm:
            e["min"], e["max"] = a.min(0).tolist(), a.max(0).tolist()
        j["accessors"].append(e)
        blob.append(b)
        size += len(b)
        return len(j["accessors"]) - 1
    tris = 0
    for name, m in meshes.items():
        prims = []
        for mat, (v, f, n, uv, uv2, col, c0) in m.joined().items():
            v, f, (n, uv, uv2, col, c0) = weld(v - np.asarray(origin), f, [n, uv, uv2, col, c0])
            if not len(f):
                continue
            tris += len(f)
            y = lambda a: np.stack([a[:, 0], a[:, 2], -a[:, 1]], 1).astype(np.float32)
            at = {"POSITION": acc(y(v), "VEC3", 5126, 34962, True), "NORMAL": acc(y(n), "VEC3", 5126, 34962), "TEXCOORD_0": acc(uv.astype(np.float32), "VEC2", 5126, 34962)}
            if np.any(uv2) or np.any(c0):
                at["TEXCOORD_1"] = acc(uv2.astype(np.float32), "VEC2", 5126, 34962)
            if np.any(c0):
                at["TEXCOORD_2"] = acc(c0[:, :2].astype(np.float32), "VEC2", 5126, 34962)
                at["TEXCOORD_3"] = acc(c0[:, 2:].astype(np.float32), "VEC2", 5126, 34962)
            at["COLOR_0"] = acc((np.clip(col, 0, 1) * 65535 + .5).astype(np.uint16), "VEC4", 5123, 34962)
            j["accessors"][-1]["normalized"] = True
            ix = f.astype(np.uint32 if len(v) > 65535 else np.uint16).ravel()
            i = acc(ix, "SCALAR", 5125 if len(v) > 65535 else 5123, 34963)
            if mat not in mats:
                mats[mat] = len(mats)
                j["materials"].append({"name": mat})
            prims.append({"attributes": at, "indices": i, "material": mats[mat]})
        if prims:
            j["meshes"].append({"name": name, "primitives": prims})
            j["nodes"].append({"name": name, "mesh": len(j["meshes"]) - 1})
            j["scenes"][0]["nodes"].append(len(j["nodes"]) - 1)
    if extras:
        j["asset"]["extras"] = extras
    b = b"".join(blob)
    j["buffers"] = [{"byteLength": len(b)}] if b else []
    s = json.dumps(j, separators=(",", ":")).encode()
    s += b" " * (-len(s) % 4)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(struct.pack("<III", 0x46546C67, 2, 12 + 8 + len(s) + (8 + len(b) if b else 0)) + struct.pack("<II", len(s), 0x4E4F534A) + s)
        if b:
            fh.write(struct.pack("<II", len(b), 0x004E4942) + b)
    return tris
