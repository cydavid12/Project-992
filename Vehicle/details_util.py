"""Mesh and projection helpers for the P992 detail parts."""
import json
import math
import os

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import delaunay_2d_cdt

HERE = os.path.dirname(os.path.abspath(__file__))


def interface():
    try:
        with open(os.path.join(HERE, "body_interface.json")) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def body_curve(name):
    """Named curve of the body part's data file (right side points), or [] when unavailable."""
    try:
        with open(os.path.join(HERE, "body_data.json")) as f:
            return json.load(f)["curves"].get(name, [])
    except (OSError, ValueError, KeyError):
        return []


# --- projection ----------------------------------------------------------------------------------------------
class Skin:
    """Ray target made of the finished body meshes; every query takes a fallback for a missing body."""

    def __init__(self, ctx, prefixes=("P992_Body_",), skip=()):
        V, F, dg = [], [], None
        obs = [o for o in ctx.collection.all_objects if o.type == "MESH" and o.name.startswith(prefixes)
               and not any(s.lower() in o.name.lower() for s in skip)]
        if obs:
            bpy.context.view_layer.update()
            dg = bpy.context.evaluated_depsgraph_get()
        for o in obs:
            e = o.evaluated_get(dg)
            m = e.to_mesh()
            n = len(V)
            V.extend(e.matrix_world @ v.co for v in m.vertices)
            F.extend(tuple(n + i for i in p.vertices) for p in m.polygons)
            e.to_mesh_clear()
        self.tree = BVHTree.FromPolygons(V, F) if F else None

    def ray(self, origin, direction, dist=3.0):
        """(point, normal facing the ray origin) or (None, None)."""
        if not self.tree:
            return None, None
        d = Vector(direction).normalized()
        p, n, _, _ = self.tree.ray_cast(Vector(origin), d, dist)
        if p is None:
            return None, None
        return p, (-n if n.dot(d) > 0 else n)


# --- meshes --------------------------------------------------------------------------------------------------
def add(ctx, name, verts, faces, mat, parent=None, smooth=35, normals=None, uvs=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    me.validate()
    return add_mesh(ctx, name, me, mat, parent, smooth, normals, uvs)


def add_mesh(ctx, name, me, mat, parent=None, smooth=35, normals=None, uvs=None):
    for m in (mat if isinstance(mat, (list, tuple)) else [mat]):
        me.materials.append(ctx.mat(m))
    if smooth is None:
        me.shade_flat()
    else:
        me.shade_smooth()
        if smooth < 180:
            me.set_sharp_from_angle(angle=math.radians(smooth))
    if uvs is not None:
        layer = me.uv_layers.new(name="UVMap")
        for lp in me.loops:
            layer.data[lp.index].uv = uvs[lp.vertex_index]
    if normals is not None:
        me.normals_split_custom_set_from_vertices([tuple(n) for n in normals])
    ob = bpy.data.objects.new(name, me)
    ctx.collection.objects.link(ob)
    ob.parent = parent or ctx.root
    return ob


def add_bm(ctx, name, bm, mat, parent=None, smooth=35, recalc=True):
    if recalc:
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    return add_mesh(ctx, name, me, mat, parent, smooth)


def empty(ctx, name, matrix, parent=None, size=0.05):
    ob = bpy.data.objects.new(name, None)
    ob.empty_display_size = size
    ctx.collection.objects.link(ob)
    ob.parent = parent or ctx.root
    ob.matrix_basis = matrix if isinstance(matrix, Matrix) else Matrix.Translation(matrix)
    return ob


def frame(origin, right, up):
    """4x4 with local X=right, Y=up (orthogonalised), Z=out of the surface."""
    x = Vector(right).normalized()
    z = x.cross(Vector(up)).normalized()
    y = z.cross(x)
    m = Matrix((x, y, z)).transposed().to_4x4()
    m.translation = Vector(origin)
    return m


def loft(rings, closed=True, caps=(False, False)):
    """Quads between equally long rings. Returns verts, faces."""
    n, V, F = len(rings[0]), [], []
    for r in rings:
        V.extend(r)
    for i in range(len(rings) - 1):
        for j in range(n if closed else n - 1):
            k = (j + 1) % n
            F.append((i * n + j, i * n + k, (i + 1) * n + k, (i + 1) * n + j))
    if caps[0]:
        F.append(tuple(reversed(range(n))))
    if caps[1]:
        F.append(tuple((len(rings) - 1) * n + j for j in range(n)))
    return V, F


def lathe(profile, seg=96):
    """profile [(radius, along)], axis local +Z. Closed in the angular direction only."""
    return loft([[Vector((r * math.cos(a), r * math.sin(a), h)) for a in
                  (2 * math.pi * k / seg for k in range(seg))] for r, h in profile])


def rounded_rect(w, h, r, seg=8):
    out = []
    for cx, cy, a0 in ((w/2-r, h/2-r, 0), (-w/2+r, h/2-r, 90), (-w/2+r, -h/2+r, 180), (w/2-r, -h/2+r, 270)):
        for k in range(seg + 1):
            a = math.radians(a0 + 90 * k / seg)
            out.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return out


def slab(outline, z0, z1, bevel, seg=3):
    """Solid with a rounded top edge from a CCW outline. Bevel uses the averaged vertex normal."""
    P = [Vector(p) for p in outline]
    n = len(P)
    N = []
    for i in range(n):
        t = (P[(i + 1) % n] - P[i - 1]).normalized()
        N.append(Vector((t.y, -t.x)))
    rings = [[Vector((p.x, p.y, z0)) for p in P]]
    for k in range(seg + 1):
        a = math.pi / 2 * k / seg
        ins, z = bevel * (1 - math.cos(a)), z1 - bevel * (1 - math.sin(a))
        rings.append([Vector((p.x - m.x * ins, p.y - m.y * ins, z)) for p, m in zip(P, N)])
    return loft(rings, caps=(True, True))


def sweep(profiles, path, normals):
    """Sweep 2D profiles (side, up) along path; one profile or one per path point. Capped."""
    if not isinstance(profiles[0][0], (list, tuple)):
        profiles = [profiles] * len(path)
    rings = []
    for i, p in enumerate(path):
        t = (path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]).normalized()
        s = t.cross(normals[i]).normalized()
        u = s.cross(t)
        rings.append([p + s * a + u * b for a, b in profiles[i]])
    return loft(rings, caps=(True, True))


# --- flat vector art -------------------------------------------------------------------------------------------
def resample(ring, step):
    """Subdivide the straight runs of a closed outline."""
    out = []
    for a, b in zip(ring, ring[1:] + ring[:1]):
        m = max(1, math.ceil(math.dist(a, b) / step))
        out += [(a[0] + (b[0] - a[0]) * k / m, a[1] + (b[1] - a[1]) * k / m) for k in range(m)]
    return out


def strip(line, half):
    """Closed ring of the given half width around an open polyline."""
    P = [Vector(p) for p in line]
    N = []
    for i in range(len(P)):
        t = (P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]).normalized()
        N.append(Vector((-t.y, t.x)) * half)
    return [tuple(p + n) for p, n in zip(P, N)] + [tuple(p - n) for p, n in reversed(list(zip(P, N)))]


def triangulate(polys, grid, edge, cuts=()):
    """Triangulate [[outer, hole..]..] with interior grid points so that it can follow a curved surface."""
    P, E, segs = [], [], []
    for poly in polys:
        for ring in poly:
            pts = []
            for a, b in zip(ring, ring[1:] + ring[:1]):
                m = max(1, math.ceil(math.dist(a, b) / edge))
                pts += [(a[0] + (b[0] - a[0]) * k / m, a[1] + (b[1] - a[1]) * k / m) for k in range(m)]
            s = len(P)
            P += pts
            E += [(s + i, s + (i + 1) % len(pts)) for i in range(len(pts))]
    A = np.array(P)
    S = np.array([(*P[a], *P[b]) for a, b in E])
    cutsegs = []
    for ring in cuts:
        ring = resample(ring, edge)
        s = len(P)
        P += ring
        ce = [(s + i, s + (i + 1) % len(ring)) for i in range(len(ring))]
        E += ce
        cutsegs.append(np.array([(*P[a], *P[b]) for a, b in ce]))
    A = np.array(P)

    def inside(q, S=S):
        x, y = q[:, 0:1], q[:, 1:2]
        x0, y0, x1, y1 = S.T
        c = (y0 > y) != (y1 > y)
        with np.errstate(divide="ignore", invalid="ignore"):
            xi = x0 + (y - y0) * (x1 - x0) / (y1 - y0)
        return (np.sum(c & (x < xi), axis=1) % 2) == 1
    lo, hi = A.min(0), A.max(0)
    gx, gy = np.meshgrid(np.arange(lo[0], hi[0], grid), np.arange(lo[1], hi[1], grid))
    G = np.column_stack((gx.ravel(), gy.ravel()))
    G = G[inside(G)]
    if len(G):
        G = G[np.array([np.min(np.hypot(*(A - g).T)) for g in G]) > grid * .45]
    co = [Vector(p) for p in P] + [Vector(map(float, g)) for g in G]
    v, _, f, *_ = delaunay_2d_cdt(co, E, [], 0, 1e-7)
    q = np.array([tuple(p) for p in v])
    T = np.array(f)
    keep = inside(q[T].mean(1))
    for c in cutsegs:
        keep &= ~inside(q[T].mean(1), c)
    used = sorted(set(T[keep].ravel().tolist()))
    idx = {k: i for i, k in enumerate(used)}
    return [tuple(q[k]) for k in used], [tuple(idx[k] for k in t) for t in T[keep].tolist()]


def raised(ctx, name, polys, height, bevel, mat, matrix, parent=None):
    """Embossed vector art: extruded, bevelled top edge. Local XY = art, +Z = out."""
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions, cu.fill_mode = "2D", "BOTH"
    cu.extrude, cu.bevel_depth, cu.bevel_resolution, cu.offset = height / 2 - bevel, bevel, 3, -bevel
    for poly in polys:
        for ring in poly:
            sp = cu.splines.new("POLY")
            sp.points.add(len(ring) - 1)
            for p, q in zip(sp.points, ring):
                p.co = (q[0], q[1], 0, 1)
            sp.use_cyclic_u = True
    tmp = bpy.data.objects.new(name + "_tmp", cu)
    ctx.collection.objects.link(tmp)
    me = bpy.data.meshes.new_from_object(tmp.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(tmp)
    bpy.data.curves.remove(cu)
    me.name = name
    me.transform(matrix @ Matrix.Translation((0, 0, height / 2)))
    me.materials.clear()
    return add_mesh(ctx, name, me, mat, parent, smooth=40)
