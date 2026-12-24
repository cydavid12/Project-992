"""Signed-distance helpers and a surface-nets mesher used by the wheel/brake parts (w02).

Shapes are described as numpy SDFs, meshed with surface nets, projected back on the exact
iso-surface and given analytic normals, so highlights stay smooth at moderate density.
"""
import bpy
import numpy as np


# ---- operators -----------------------------------------------------------
def rmax(a, b, r):
    """Intersection with a true circular edge radius r."""
    return np.minimum(np.maximum(a, b), -r) + np.sqrt(np.maximum(a + r, 0) ** 2 + np.maximum(b + r, 0) ** 2)


def rmin(a, b, r):
    """Union with a true circular fillet radius r."""
    return -rmax(-a, -b, r)


def sstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def poly_sdf(pts, x, y):
    """Exact signed distance to a closed polygon (negative inside)."""
    shp = np.broadcast(x, y).shape
    px = np.broadcast_to(x, shp).ravel().astype(np.float64)
    py = np.broadcast_to(y, shp).ravel().astype(np.float64)
    out = np.empty(px.size)
    P = np.asarray(pts, float)
    Q = np.roll(P, -1, 0)
    e = Q - P
    ee = (e ** 2).sum(1) + 1e-18
    for s in range(0, px.size, 20000):
        X, Y = px[s:s + 20000, None], py[s:s + 20000, None]
        wx, wy = X - P[:, 0], Y - P[:, 1]
        t = np.clip((wx * e[:, 0] + wy * e[:, 1]) / ee, 0, 1)
        d2 = ((wx - t * e[:, 0]) ** 2 + (wy - t * e[:, 1]) ** 2).min(1)
        cond = (P[:, 1] <= Y) != (Q[:, 1] <= Y)
        with np.errstate(divide='ignore', invalid='ignore'):
            xi = P[:, 0] + (Y - P[:, 1]) * e[:, 0] / np.where(e[:, 1] == 0, 1e-18, e[:, 1])
        inside = ((cond & (X < xi)).sum(1) % 2) == 1
        d = np.sqrt(d2)
        out[s:s + 20000] = np.where(inside, -d, d)
    return out.reshape(shp)


class Field2D:
    """Polygon distance baked to a grid and read back with C1 cubic interpolation."""

    def __init__(self, pts, lo, hi, h):
        self.lo, self.h = np.asarray(lo, float) - 2 * h, h
        n = [int(np.ceil((hi[i] - lo[i]) / h)) + 5 for i in (0, 1)]
        gx, gy = [self.lo[i] + h * np.arange(n[i]) for i in (0, 1)]
        self.n, self.T = n, poly_sdf(pts, gx[:, None], gy[None]).ravel()

    @staticmethod
    def _w(t):
        t2, t3 = t * t, t * t * t
        return (-.5 * t3 + t2 - .5 * t, 1.5 * t3 - 2.5 * t2 + 1, -1.5 * t3 + 2 * t2 + .5 * t, .5 * t3 - .5 * t2)

    def __call__(self, x, y):
        a = np.clip((x - self.lo[0]) / self.h, 1, self.n[0] - 2.001)
        b = np.clip((y - self.lo[1]) / self.h, 1, self.n[1] - 2.001)
        i, j = a.astype(np.int64), b.astype(np.int64)
        wa, wb = self._w(a - i), self._w(b - j)
        k = (i - 1) * self.n[1] + j - 1
        out = 0.
        for p in range(4):
            row = 0.
            for q in range(4):
                row = row + wb[q] * self.T[k + p * self.n[1] + q]
            out = out + wa[p] * row
        return out


def smooth_closed(pts, it=3):
    """Chaikin corner cutting, closed."""
    P = np.asarray(pts, float)
    for _ in range(it):
        Q = np.roll(P, -1, 0)
        P = np.stack([.75 * P + .25 * Q, .25 * P + .75 * Q], 1).reshape(-1, 2)
    return P


def pchip(xk, yk):
    """Smooth, overshoot-free 1-D profile through knots."""
    xk, yk = np.asarray(xk, float), np.asarray(yk, float)
    h, d = np.diff(xk), np.diff(yk) / np.diff(xk)
    m = np.zeros_like(yk)
    w1, w2 = 2 * h[1:] + h[:-1], h[1:] + 2 * h[:-1]
    ok = d[1:] * d[:-1] > 0
    m[1:-1][ok] = ((w1 + w2)[ok]) / (w1[ok] / d[:-1][ok] + w2[ok] / d[1:][ok])
    m[0], m[-1] = d[0], d[-1]

    def f(x):
        x = np.clip(x, xk[0], xk[-1])
        i = np.clip(np.searchsorted(xk, x, side='right') - 1, 0, len(h) - 1)
        t = (x - xk[i]) / h[i]
        t2, t3 = t * t, t * t * t
        return ((2 * t3 - 3 * t2 + 1) * yk[i] + (t3 - 2 * t2 + t) * h[i] * m[i]
                + (-2 * t3 + 3 * t2) * yk[i + 1] + (t3 - t2) * h[i] * m[i + 1])
    return f


# ---- primitives in xyz ----------------------------------------------------
def capsule(p, a, b, r0, r1=None):
    r1 = r0 if r1 is None else r1
    a, b = np.asarray(a, float), np.asarray(b, float)
    ab = b - a
    w = [p[i] - a[i] for i in range(3)]
    t = np.clip(sum(w[i] * ab[i] for i in range(3)) / (ab @ ab), 0, 1)
    return np.sqrt(sum((w[i] - t * ab[i]) ** 2 for i in range(3))) - (r0 + (r1 - r0) * t)


def cyl_x(p, c, r, x0, x1, rnd=.001):
    """Cylinder along X centred on (y, z)=c."""
    d = np.sqrt((p[1] - c[0]) ** 2 + (p[2] - c[1]) ** 2) - r
    return rmax(d, np.maximum(p[0] - x1, x0 - p[0]), rnd)


def cyl(p, a, b, r, rnd=.001):
    a, b = np.asarray(a, float), np.asarray(b, float)
    L = np.linalg.norm(b - a)
    n = (b - a) / L
    w = [p[i] - a[i] for i in range(3)]
    t = sum(w[i] * n[i] for i in range(3))
    rr = np.sqrt(np.maximum(sum((w[i] - t * n[i]) ** 2 for i in range(3)), 0))
    return rmax(rr - r, np.maximum(-t, t - L), rnd)


def box(p, c, h, rnd=.002):
    q = [np.abs(p[i] - c[i]) - h[i] + rnd for i in range(3)]
    o = np.sqrt(sum(np.maximum(k, 0) ** 2 for k in q))
    return o + np.minimum(np.maximum(np.maximum(q[0], q[1]), q[2]), 0) - rnd


# ---- mesher ----------------------------------------------------------------
def surface_nets(f, axes, to_xyz=None, periodic=False):
    """f(xyz)->sdf on the grid axes. to_xyz maps grid params to xyz.
    periodic: last axis wraps (axes[2] is one period without its end point).
    Returns verts in param space, quads, wrap offset per quad corner."""
    A, B, C = [np.asarray(a, float) for a in axes]
    na, nb, nc = len(A), len(B), len(C)
    g = np.meshgrid(A, B, C, indexing='ij', sparse=True)
    to_xyz = to_xyz or (lambda a, b, c: (a, b, c))
    F = np.empty((na, nb, nc), np.float32)
    for s in range(0, na, 16):
        F[s:s + 16] = f(to_xyz(g[0][s:s + 16], g[1], g[2]))
    if periodic:
        F = np.concatenate([F, F[:, :, :1]], 2)
        C = np.append(C, C[-1] + (C[1] - C[0]))
    ins = F < 0
    n = F.shape
    cnt = np.zeros((n[0] - 1, n[1] - 1, n[2] - 1), np.uint8)
    for i in (0, 1):
        for j in (0, 1):
            for k in (0, 1):
                cnt += ins[i:n[0] - 1 + i, j:n[1] - 1 + j, k:n[2] - 1 + k]
    act = (cnt > 0) & (cnt < 8)
    base = np.nonzero(act)
    m0 = len(base[0])
    idx = -np.ones(act.shape, np.int64)
    idx[base] = np.arange(m0)
    acc, w, ax = np.zeros((m0, 3)), np.zeros(m0), (A, B, C)
    for d in range(3):
        o = [x for x in range(3) if x != d]
        for p in (0, 1):
            for q in (0, 1):
                i0 = list(base)
                i0[o[0]] = i0[o[0]] + p
                i0[o[1]] = i0[o[1]] + q
                i1 = list(i0)
                i1[d] = i1[d] + 1
                v0, v1 = F[tuple(i0)], F[tuple(i1)]
                x = (v0 < 0) != (v1 < 0)
                t = np.where(x, v0 / np.where(x, v0 - v1, 1), 0)
                pt = np.stack([ax[m][i0[m]] for m in range(3)], 1).astype(float)
                pt[:, d] += t * (ax[d][i1[d]] - ax[d][i0[d]])
                acc += pt * x[:, None]
                w += x
    V = acc / w[:, None]
    quads, wraps = [], []
    for d in range(3):
        o = [x for x in range(3) if x != d]
        a, b = [slice(None)] * 3, [slice(None)] * 3
        a[d], b[d] = slice(0, n[d] - 1), slice(1, n[d])
        s0, s1 = ins[tuple(a)], ins[tuple(b)]
        ed = np.array(np.nonzero(s0 != s1))
        flip = s0[tuple(ed)]
        keep = np.ones(ed.shape[1], bool)
        for m in o:
            keep &= ed[m] < act.shape[m]        # also drops the duplicated wrap plane
            if not (periodic and m == 2):
                keep &= ed[m] > 0
        ed, flip = ed[:, keep], flip[keep]
        cs, wr = [], []
        for (p, q) in ((1, 1), (0, 1), (0, 0), (1, 0)):
            e = ed.copy()
            e[o[0]] -= p
            e[o[1]] -= q
            wv = np.zeros(e.shape[1], int)
            if periodic:
                neg = e[2] < 0
                e[2][neg] += act.shape[2]
                wv[neg] = -1
            cs.append(idx[tuple(e)])
            wr.append(wv)
        cs, wr = np.stack(cs, 1), np.stack(wr, 1)
        if d == 1:
            flip = ~flip
        cs[~flip] = cs[~flip][:, ::-1]
        wr[~flip] = wr[~flip][:, ::-1]
        quads.append(cs)
        wraps.append(wr)
    Q, W = np.concatenate(quads), np.concatenate(wraps)
    ok = (Q >= 0).all(1)
    return V, Q[ok], W[ok]


def grad(f, P, h=2e-4):
    g = np.empty_like(P)
    for i in range(3):
        a, b = P.copy(), P.copy()
        a[:, i] += h
        b[:, i] -= h
        g[:, i] = (f(tuple(a.T)) - f(tuple(b.T))) / (2 * h)
    return g


def project(f, P, it=3, lim=.0015):
    for _ in range(it):
        g = grad(f, P)
        st = g * (f(tuple(P.T)) / np.maximum((g ** 2).sum(1), .05))[:, None]
        L = np.linalg.norm(st, axis=1, keepdims=True)
        P = P - st * np.minimum(1, lim / np.maximum(L, 1e-9))
    return P


def normals(f, P, h=2.5e-4):
    g = grad(f, P, h)
    return g / np.maximum(np.linalg.norm(g, axis=1, keepdims=True), 1e-9)


def quad_edges(Q):
    return np.concatenate([Q[:, [0, 1]], Q[:, [1, 2]], Q[:, [2, 3]], Q[:, [3, 0]]])


def relax(P, Q, N, fixed, it=2, lam=.5):
    """Tangential smoothing: evens out quads without moving the surface."""
    e, n = quad_edges(Q), len(P)
    k = np.maximum(np.bincount(e.ravel(), minlength=n), 1)[:, None]
    for _ in range(it):
        s = np.stack([np.bincount(e[:, 0], P[e[:, 1], c], n) + np.bincount(e[:, 1], P[e[:, 0], c], n)
                      for c in range(3)], 1)
        d = s / k - P
        d -= (d * N).sum(1, keepdims=True) * N
        d[fixed] = 0
        P = P + lam * d
    return P


def boundary_mask(Q, n):
    e = np.sort(quad_edges(Q), 1)
    u, c = np.unique(e[:, 0] * n + e[:, 1], return_counts=True)
    b = u[c == 1]
    m = np.zeros(n, bool)
    m[b // n] = m[b % n] = True
    return m


def boundary_mask3(T, n):
    e = np.sort(np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), 1)
    u, c = np.unique(e[:, 0].astype(np.int64) * n + e[:, 1], return_counts=True)
    b = u[c == 1]
    m = np.zeros(n, bool)
    m[b // n] = m[b % n] = True
    return m


def decimate(V, F, target, lock=None):
    """Quadric collapse to ~target triangles; vertices flagged in lock do not move."""
    me = make_mesh('tmp_dec', V, F)
    ob = bpy.data.objects.new('tmp_dec', me)
    bpy.context.scene.collection.objects.link(ob)
    m = ob.modifiers.new('d', 'DECIMATE')
    m.ratio = min(1., target / (2 * len(F)))
    if lock is not None:
        g = ob.vertex_groups.new(name='free')
        g.add(np.nonzero(~lock)[0].tolist(), 1.0, 'REPLACE')
        m.vertex_group, m.vertex_group_factor = 'free', 1.0
    dg = bpy.context.evaluated_depsgraph_get()
    dg.update()
    e = ob.evaluated_get(dg)
    d = e.to_mesh()
    P = np.empty(len(d.vertices) * 3)
    d.vertices.foreach_get('co', P)
    d.calc_loop_triangles()
    T = np.empty(len(d.loop_triangles) * 3, np.int32)
    d.loop_triangles.foreach_get('vertices', T)
    e.to_mesh_clear()
    bpy.data.objects.remove(ob)
    bpy.data.meshes.remove(me)
    return P.reshape(-1, 3), T.reshape(-1, 3)


def solid(f, lo, hi, step, target=None):
    """Cartesian SDF -> (verts, normals, faces); target decimates to that many triangles."""
    ax = [np.arange(lo[i], hi[i] + step, step) for i in range(3)]
    V, Q, _ = surface_nets(f, ax)
    b = boundary_mask(Q, len(V))
    P = project(f, V)
    P = project(f, relax(P, Q, normals(f, P), b))
    if target:
        P, Q = decimate(P, Q, target)
        P = project(f, P, 2)
    return P, normals(f, P), Q


# ---- mesh creation -----------------------------------------------------------
def make_mesh(name, V, F, N=None, mats=(), mat_idx=None, smooth=True):
    me = bpy.data.meshes.new(name)
    V = np.asarray(V, np.float32)
    F = F if isinstance(F, list) else np.asarray(F)
    if isinstance(F, np.ndarray):
        k, m = F.shape[1], len(F)
        me.vertices.add(len(V))
        me.vertices.foreach_set('co', V.ravel())
        me.loops.add(k * m)
        me.loops.foreach_set('vertex_index', F.astype(np.int32).ravel())
        me.polygons.add(m)
        me.polygons.foreach_set('loop_start', np.arange(0, k * m, k, dtype=np.int32))
        me.update(calc_edges=True)
    else:
        me.from_pydata(V.tolist(), [], F)
        me.update()
    for mt in mats:
        me.materials.append(mt)
    if mat_idx is not None:
        me.polygons.foreach_set('material_index', np.asarray(mat_idx, np.int32))
    me.polygons.foreach_set('use_smooth', np.full(len(me.polygons), bool(smooth)))
    if N is not None:
        me.normals_split_custom_set_from_vertices(np.asarray(N, float).tolist())
    return me


def lathe(prof, n, a0=0., a1=2 * np.pi, sharp_deg=30):
    """Revolve an (x, r) polyline about X; corners over sharp_deg stay crisp.
    The outward side is to the LEFT of travel in the (x right, r up) plane."""
    P = np.asarray(prof, float)
    P = P[np.r_[True, np.linalg.norm(np.diff(P, axis=0), axis=1) > 1e-7]]
    d = np.diff(P, axis=0)
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    sn = np.stack([-d[:, 1], d[:, 0]], 1)
    pts, nrm, segs = [P[0]], [sn[0]], []
    for i in range(1, len(P)):
        segs.append((len(pts) - 1, len(pts)))
        pts.append(P[i])
        if i == len(P) - 1:
            nrm.append(sn[-1])
        elif d[i - 1] @ d[i] < np.cos(np.radians(sharp_deg)):
            nrm += [sn[i - 1], sn[i]]
            pts.append(P[i])
        else:
            m = sn[i - 1] + sn[i]
            nrm.append(m / np.linalg.norm(m))
    pts, nrm, S = np.array(pts), np.array(nrm), np.array(segs)
    full = abs((a1 - a0) - 2 * np.pi) < 1e-9
    th = np.linspace(a0, a1, n, endpoint=not full)
    c, s = np.cos(th)[:, None], np.sin(th)[:, None]
    one = np.ones_like(c)
    V = np.stack([pts[:, 0] * one, pts[:, 1] * c, pts[:, 1] * s], 2).reshape(-1, 3)
    N = np.stack([nrm[:, 0] * one, nrm[:, 1] * c, nrm[:, 1] * s], 2).reshape(-1, 3)
    M = len(pts)
    i = np.arange(n if full else n - 1)[:, None]
    j = (i + 1) % n
    F = np.stack([i * M + S[:, 0], j * M + S[:, 0], j * M + S[:, 1], i * M + S[:, 1]], 2).reshape(-1, 4)
    q = F[:len(S)]
    t = np.cross(V[q[:, 2]] - V[q[:, 0]], V[q[:, 3]] - V[q[:, 1]])
    if (t * N[q[:, 0]]).sum() < 0:
        F = F[:, ::-1]
    return V, N, F


def rounded(pts, r, n=5):
    """Fillet an open 2-D polyline; r scalar or per-vertex list."""
    P = np.asarray(pts, float)
    R = np.full(len(P), r) if np.isscalar(r) else np.asarray(r, float)
    out = [P[0]]
    for i in range(1, len(P) - 1):
        a, b = P[i - 1] - P[i], P[i + 1] - P[i]
        la, lb = np.linalg.norm(a), np.linalg.norm(b)
        a, b = a / la, b / lb
        ang = np.arccos(np.clip(a @ b, -1, 1))
        if R[i] <= 0 or ang > np.pi - .02:
            out.append(P[i])
            continue
        t = min(R[i] / np.tan(ang / 2), .48 * la, .48 * lb)
        rr = t * np.tan(ang / 2)
        c = P[i] + (a + b) / np.linalg.norm(a + b) * rr / np.sin(ang / 2)
        p0, p1 = P[i] + a * t - c, P[i] + b * t - c
        an = np.arccos(np.clip(p0 @ p1 / rr ** 2, -1, 1))
        for k in np.linspace(0, 1, n + 1):
            out.append(c + (np.sin((1 - k) * an) * p0 + np.sin(k * an) * p1) / np.sin(an))
    out.append(P[-1])
    return np.array(out)


def join(parts):
    """[(V, N, F, material index)] -> V, N, F, material indices."""
    Vs, Ns, Fs, Ms, o, tri = [], [], [], [], 0, False
    for V, N, F, m in parts:
        F = np.asarray(F) + o
        if F.shape[1] == 3:
            F = np.concatenate([F, -np.ones((len(F), 1), int)], 1)
            tri = True
        Vs.append(V)
        Ns.append(N)
        Fs.append(F)
        Ms.append(np.full(len(F), m))
        o += len(V)
    F = np.concatenate(Fs)
    if tri:
        F = [tuple(i for i in q if i >= 0) for q in F.tolist()]
    return np.concatenate(Vs), np.concatenate(Ns), F, np.concatenate(Ms)


def rot_x(V, a):
    c, s = np.cos(a), np.sin(a)
    return np.stack([V[:, 0], V[:, 1] * c - V[:, 2] * s, V[:, 1] * s + V[:, 2] * c], 1)


def ring_repeat(V, N, F, k, m=None):
    """k copies about X."""
    out = [(rot_x(V, 2 * np.pi * i / k), rot_x(N, 2 * np.pi * i / k), F, 0) for i in range(k)]
    V, N, F, _ = join(out)
    return V, N, F
