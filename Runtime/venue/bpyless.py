"""Lets World/*.py modules that import Blender be used for their numpy parts only (no Blender installed or started)."""
import os, sys, types
from unittest.mock import MagicMock
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "World"))
for n in ("bpy", "bmesh", "mathutils", "mathutils.noise", "mathutils.geometry", "bpy_extras", "bpy_extras.object_utils"):
    sys.modules.setdefault(n, MagicMock(name=n))
OUT = os.path.join(ROOT, "cache", "venue")


def write_mesh(path, surfaces, meta=None):
    """surfaces: {material: dict(v, n, uv, uv2, col (N,4 floats 0..1) or None, i)}. One raw file plus a JSON header, read by godot/pack_*.gd."""
    import json, numpy as np
    head, off = [], 0
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".bin", "wb") as f:
        for name, s in surfaces.items():
            h = dict(material=name, vertices=len(s["v"]), indices=len(s["i"]), at={})
            for k, t in (("v", "<f4"), ("n", "<f4"), ("uv", "<f4"), ("uv2", "<f4"), ("col", "u1"), ("base", "u1"), ("i", "<i4")):
                if s.get(k) is None:
                    continue
                a = np.asarray(s[k])
                a = np.round(np.clip(a, 0, 1) * 255) if k in ("col", "base") else a
                b = np.ascontiguousarray(a, t).tobytes()
                f.write(b); h["at"][k] = [off, len(b)]; off += len(b)
            head.append(h)
    json.dump(dict(surfaces=head, **(meta or {})), open(path + ".json", "w"))


def triangles(faces):
    """[(index array K x M, material)] -> {material: T x 3}, fans."""
    import numpy as np
    out = {}
    for q, m in faces:
        if isinstance(m, str) and m and len(q):
            for k in range(1, q.shape[1] - 1):
                out.setdefault(m, []).append(q[:, [0, k, k + 1]])
    return {m: np.concatenate(t) for m, t in out.items()}


def vertex_normals(v, tri, given=None):
    import numpy as np
    a, b, c = v[tri[:, 0]], v[tri[:, 1]], v[tri[:, 2]]
    fn = np.cross(b - a, c - a)
    n = np.zeros_like(v)
    for k in range(3):
        for x in range(3):
            n[:, x] += np.bincount(tri[:, k], fn[:, x], len(v))
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    if given is not None:
        has = np.linalg.norm(given, axis=1) > .5
        n[has] = given[has]
    return n
