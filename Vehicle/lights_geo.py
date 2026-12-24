"""Procedural mesh helpers for lights.py (owned by the lights worker)."""
import math
import bpy
import numpy as np
from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt


class Mesh:
    """Accumulates vertices/faces with per-face material slots; optional X mirror on output."""

    def __init__(self):
        self.v, self.f, self.m = [], [], []

    def add(self, verts, faces, mat=0):
        o = len(self.v)
        self.v.extend(tuple(map(float, p)) for p in verts)
        self.f.extend(tuple(i + o for i in f) for f in faces)
        self.m.extend([mat] * len(faces))
        return o

    def grid(self, P, mat=0, cu=False, cv=False, flip=False):
        """P: (nu, nv, 3). cu/cv close the grid along u/v."""
        P = np.asarray(P, float)
        nu, nv = P.shape[:2]
        F = []
        for i in range(nu if cu else nu - 1):
            for j in range(nv if cv else nv - 1):
                a, b = i * nv + j, ((i + 1) % nu) * nv + j
                c, d = ((i + 1) % nu) * nv + (j + 1) % nv, i * nv + (j + 1) % nv
                F.append((a, d, c, b) if flip else (a, b, c, d))
        return self.add(P.reshape(-1, 3), F, mat)

    def cap(self, loop, mat=0, flip=False):
        n = len(loop)
        self.add(loop, [tuple(range(n))[::-1] if flip else tuple(range(n))], mat)

    def build(self, ctx, name, mats, mirror=False, smooth=40.0, weighted=False, recalc=True):
        import bmesh
        s = -1.0 if mirror else 1.0
        me = bpy.data.meshes.new(name)
        f = [x[::-1] for x in self.f] if mirror else self.f
        me.from_pydata([(s * x, y, z) for x, y, z in self.v], [], f)
        for m in (mats if isinstance(mats, (list, tuple)) else [mats]):
            me.materials.append(m)
        me.polygons.foreach_set("material_index", self.m)
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=2e-6)
        bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-7)
        if recalc:
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(me)
        bm.free()
        me.shade_smooth()
        me.set_sharp_from_angle(angle=math.radians(smooth))
        ob = bpy.data.objects.new(name, me)
        ctx.collection.objects.link(ob)
        ob.parent = ctx.root
        if weighted:
            w = ob.modifiers.new("WN", "WEIGHTED_NORMAL")
            w.keep_sharp = True
        return ob


# --- 2D polygons ---------------------------------------------------------------------------------------------------

def area(p):
    p = np.asarray(p)
    x, y = p[:, 0], p[:, 1]
    return 0.5 * float(np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y))


def fillet(corners, off=0.0, seg=5):
    """corners: CCW [(x, y, r)]. off < 0 shrinks the polygon. Constant vertex count for any off."""
    c = np.array([(p[0], p[1]) for p in corners], float)
    r = [p[2] if len(p) > 2 else 0.0 for p in corners]
    if area(c) < 0:
        c, r = c[::-1], r[::-1]
    n, out = len(c), []
    q = np.zeros_like(c)
    turn = []
    for i in range(n):
        e0, e1 = c[i] - c[i - 1], c[(i + 1) % n] - c[i]
        e0, e1 = e0 / np.linalg.norm(e0), e1 / np.linalg.norm(e1)
        n0, n1 = np.array([e0[1], -e0[0]]), np.array([e1[1], -e1[0]])
        q[i] = c[i] + off * (n0 + n1) / (1.0 + n0 @ n1)
        turn.append(e0[0] * e1[1] - e0[1] * e1[0])
    for i in range(n):
        rad = max(r[i] + (off if turn[i] > 0 else -off), 1e-5)
        a, b = q[i - 1] - q[i], q[(i + 1) % n] - q[i]
        la, lb = np.linalg.norm(a), np.linalg.norm(b)
        a, b = a / la, b / lb
        half = math.acos(max(-1.0, min(1.0, a @ b))) / 2
        t = min(rad / math.tan(half), 0.49 * la, 0.49 * lb)
        rad = t * math.tan(half)
        bis = (a + b) / np.linalg.norm(a + b)
        cen = q[i] + bis * rad / math.sin(half)
        p0, p1 = q[i] + a * t - cen, q[i] + b * t - cen
        a0 = math.atan2(p0[1], p0[0])
        da = (math.atan2(p1[1], p1[0]) - a0 + math.pi) % (2 * math.pi) - math.pi
        for k in range(seg + 1):
            w = a0 + da * k / seg
            out.append(cen + rad * np.array([math.cos(w), math.sin(w)]))
    return np.array(out)


def inside(pts, poly):
    pts, poly = np.asarray(pts), np.asarray(poly)
    x, y = pts[:, 0], pts[:, 1]
    r = np.zeros(len(pts), bool)
    for i in range(len(poly)):
        (x1, y1), (x2, y2) = poly[i - 1], poly[i]
        if y1 == y2:
            continue
        r ^= ((y1 > y) != (y2 > y)) & (x < (x2 - x1) * (y - y1) / (y2 - y1) + x1)
    return r


def triangulate(outer, holes=(), step=None):
    """Constrained Delaunay fill of outer minus holes with optional interior lattice. Returns (pts, tris)."""
    loops = [np.asarray(outer)] + [np.asarray(h) for h in holes]
    pts, edges = [], []
    for L in loops:
        o = len(pts)
        pts += [Vector(p) for p in L]
        edges += [(o + i, o + (i + 1) % len(L)) for i in range(len(L))]
    if step:
        lo, hi = loops[0].min(0), loops[0].max(0)
        g = [(x + (step / 2 if j % 2 else 0), y) for j, y in enumerate(np.arange(lo[1], hi[1], step * 0.866))
             for x in np.arange(lo[0], hi[0], step)]
        g = np.array(g)
        ok = inside(g, loops[0])
        for h in loops[1:]:
            ok &= ~inside(g, h)
        bd = np.concatenate(loops)
        g = g[ok]
        g = g[[np.min(np.sum((bd - p) ** 2, 1)) > (0.55 * step) ** 2 for p in g]] if len(g) else g
        pts += [Vector(p) for p in g]
    V, _, F, *_ = delaunay_2d_cdt(pts, edges, [], 0, 1e-7)
    V = np.array([(p.x, p.y) for p in V])
    F = np.array([f for f in F if len(f) == 3])
    c = V[F].mean(1)
    ok = inside(c, loops[0])
    for h in loops[1:]:
        ok &= ~inside(c, h)
    return V, [tuple(int(i) for i in f) for f in F[ok]]


def extrude(M, corners, holes, frame, depth, bevel=0.0006, seg=4, bseg=3, mat=0, back=False):
    """Bevelled solid from a filleted polygon. frame(p2 (n,2), h) -> (n,3); h=0 is the front face."""
    rings = [(-bevel * (1 - math.sin(a)), -bevel * (1 - math.cos(a)))
             for a in np.linspace(0, math.pi / 2, bseg + 1)] + [(0.0, -depth)]
    fronts = []
    for k, C in enumerate([corners] + list(holes)):
        sgn = 1 if k == 0 else -1
        L = [fillet(C, sgn * o, seg) for o, _ in rings]
        fronts.append(L[0])
        M.grid(np.array([frame(l, h) for l, (_, h) in zip(L, rings)]), mat, cv=True, flip=(k > 0))
        if back and k == 0 and not holes:
            M.cap(frame(L[-1], -depth), mat, True)
    V, F = triangulate(fronts[0], fronts[1:])
    M.add(frame(V, 0.0), F, mat)


# --- curves and sweeps ---------------------------------------------------------------------------------------------

def smooth_path(P, n):
    """Centripetal-ish Catmull-Rom resample, uniform arclength."""
    P = np.asarray(P, float)
    Q = np.vstack([2 * P[0] - P[1], P, 2 * P[-1] - P[-2]])
    out = []
    for i in range(1, len(Q) - 2):
        p0, p1, p2, p3 = Q[i - 1:i + 3]
        t0, t1 = 0.0, np.linalg.norm(p1 - p0) ** 0.5
        t2 = t1 + np.linalg.norm(p2 - p1) ** 0.5
        t3 = t2 + np.linalg.norm(p3 - p2) ** 0.5
        for t in np.linspace(t1, t2, 24, endpoint=False):
            a1 = (t1 - t) / (t1 - t0) * p0 + (t - t0) / (t1 - t0) * p1
            a2 = (t2 - t) / (t2 - t1) * p1 + (t - t1) / (t2 - t1) * p2
            a3 = (t3 - t) / (t3 - t2) * p2 + (t - t2) / (t3 - t2) * p3
            b1 = (t2 - t) / (t2 - t0) * a1 + (t - t0) / (t2 - t0) * a2
            b2 = (t3 - t) / (t3 - t1) * a2 + (t - t1) / (t3 - t1) * a3
            out.append((t2 - t) / (t2 - t1) * b1 + (t - t1) / (t2 - t1) * b2)
    out = np.array(out + [P[-1]])
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(out, axis=0), axis=1))]
    u = np.linspace(0, s[-1], n)
    return np.stack([np.interp(u, s, out[:, k]) for k in range(out.shape[1])], 1)


def tube(M, path, normals, section, scale=None, mat=0, caps=True, mats=None):
    """Sweep a closed 2D section (a: along side axis, b: along outward normal) over a 3D path.
    mats: optional material slot per section edge."""
    path, N = np.asarray(path, float), np.asarray(normals, float)
    T = np.gradient(path, axis=0)
    T /= np.linalg.norm(T, axis=1)[:, None]
    S = np.cross(T, N)
    S /= np.linalg.norm(S, axis=1)[:, None]
    N = np.cross(S, T)
    sec = np.asarray(section, float)
    sc = np.ones(len(path)) if scale is None else np.asarray(scale)
    P = np.array([p + k * (sec[:, :1] * s + sec[:, 1:] * n) for p, s, n, k in zip(path, S, N, sc)])
    if mats is None:
        M.grid(P, mat, cv=True)
    else:
        n = len(sec)
        for j in range(n):
            M.grid(P[:, [j, (j + 1) % n]], mats[j])
    if caps:
        M.cap(P[0], mat)
        M.cap(P[-1], mat, True)
    return P


def rrect(w, h, r, seg=4):
    return fillet([(-w / 2, -h / 2, r), (w / 2, -h / 2, r), (w / 2, h / 2, r), (-w / 2, h / 2, r)], 0, seg)


def smoothstep(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


# --- PORSCHE wordmark, millimetres, 43 x 24.5 cell --------------------------------------------------------------------
W, H = 43.0, 24.5
_r = lambda x0, y0, x1, y1, r: [(x0, y0, r), (x1, y0, r), (x1, y1, r), (x0, y1, r)]
LETTERS = {
    "P": ([(0, 0, .8), (6.2, 0, .8), (6.2, 5.4, .6), (W, 5.4, 6), (W, H, 6), (0, H, .8)], [_r(6.2 + 1.6, 11, 36.8, 18.9, 1.6)]),
    "O": ([(0, 0, 6), (W, 0, 6), (W, H, 6), (0, H, 6)], [_r(6.2, 5.6, 36.8, 18.9, 1.8)]),
    "R": ([(0, 0, .8), (6.2, 0, .8), (6.2, 6.6, .6), (32.5, 6.6, 4), (35, 0, 1), (42.6, 0, 1), (41.8, 7.6, 3), (W, 10, 3),
           (W, H, 6), (0, H, .8)], [_r(6.2 + 1.6, 12.2, 36.8, 18.9, 1.6)]),
    "S": ([(0, 0, .8), (W, 0, 6), (W, 15.1, 6), (6.2, 15.1, .9), (6.2, 18.9, .9), (42, 18.9, .6), (42, H, .8), (0, H, 6),
           (0, 9.4, 6), (36.8, 9.4, .9), (36.8, 5.6, .9), (0, 5.6, .6)], []),
    "C": ([(0, 0, 6), (42, 0, .8), (42, 5.7, .8), (6.2, 5.7, 1.6), (6.2, 18.8, 1.6), (42, 18.8, .8), (42, H, .8), (0, H, 6)], []),
    "H": ([(0, 0, .8), (6.2, 0, .8), (6.2, 9.4, .6), (35.8, 9.4, .6), (35.8, 0, .8), (42, 0, .8), (42, H, .8), (35.8, H, .8),
           (35.8, 15.1, .6), (6.2, 15.1, .6), (6.2, H, .8), (0, H, .8)], []),
    "E": ([(0, 0, 3), (42, 0, .8), (42, 5.6, .8), (6.2, 5.6, .8), (6.2, 9.6, .8), (41, 9.6, .8), (41, 14.9, .8), (6.2, 14.9, .8),
           (6.2, 18.9, .8), (42, 18.9, .8), (42, H, .8), (0, H, 3)], []),
}


def letter(ch, scale):
    """Corner lists for a letter centred on its cell, in metres."""
    f = lambda C: [((x - W / 2) * scale, (y - H / 2) * scale, r * scale) for x, y, r in C]
    o, hs = LETTERS[ch]
    return f(o), [f(h) for h in hs]
