"""Geometry toolkit for the cabin (owned by w06). Pure numpy + bpy, deterministic."""
import math
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

A = np.asarray


def unit(v):
    v = A(v, float)
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def pchip(xs, ys):
    """Monotone cubic interpolator; ys may be (n,) or (n,k). Clamps outside."""
    xs, ys = A(xs, float), A(ys, float)
    flat = ys.ndim == 1
    if flat:
        ys = ys[:, None]
    h = np.diff(xs)[:, None]
    dl = np.diff(ys, axis=0) / h
    m = np.zeros_like(ys)
    m[0], m[-1] = dl[0], dl[-1]
    for i in range(1, len(xs) - 1):
        a, b = dl[i - 1], dl[i]
        w1, w2 = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]
        ok = a * b > 0
        m[i] = np.where(ok, (w1 + w2) / np.where(ok, w1 / np.where(ok, a, 1) + w2 / np.where(ok, b, 1), 1), 0)

    def f(x):
        x = np.clip(A(x, float), xs[0], xs[-1])
        i = np.clip(np.searchsorted(xs, x, side='right') - 1, 0, len(xs) - 2)
        t = ((x - xs[i]) / h[i, 0])[..., None]
        H = h[i]
        r = ((1 + 2 * t) * (1 - t) ** 2 * ys[i] + t * (1 - t) ** 2 * H * m[i]
             + t * t * (3 - 2 * t) * ys[i + 1] + t * t * (t - 1) * H * m[i + 1])
        return r[..., 0] if flat else r
    return f


def spline(pts, n=None, step=None, closed=False):
    """Centripetal-ish Catmull-Rom through rows of pts, resampled evenly by the first 3 columns."""
    P = A(pts, float)
    if closed:
        Q = np.vstack([P[-1:], P, P[:2]])
    else:
        Q = np.vstack([2 * P[0] - P[1], P, 2 * P[-1] - P[-2]])
    out = []
    t = np.linspace(0, 1, 25)[:-1, None]
    for i in range(1, len(Q) - 2):
        p0, p1, p2, p3 = Q[i - 1:i + 3]
        d = [max(np.linalg.norm((b - a)[:3]), 1e-6) ** .5 for a, b in ((p0, p1), (p1, p2), (p2, p3))]
        m1 = ((p1 - p0) / d[0] - (p2 - p0) / (d[0] + d[1]) + (p2 - p1) / d[1]) * d[1]
        m2 = ((p2 - p1) / d[1] - (p3 - p1) / (d[1] + d[2]) + (p3 - p2) / d[2]) * d[1]
        out.append((2 * t**3 - 3 * t**2 + 1) * p1 + (t**3 - 2 * t**2 + t) * m1 + (-2 * t**3 + 3 * t**2) * p2 + (t**3 - t**2) * m2)
    C = np.vstack(out + [Q[-2:-1]])
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(C[:, :3], axis=0), axis=1))]
    if step:
        n = max(3, int(round(s[-1] / step)) + 1)
    if n is None:
        return C[:-1] if closed else C
    q = np.linspace(0, s[-1], n + 1)[:-1] if closed else np.linspace(0, s[-1], n)
    return np.stack([np.interp(q, s, C[:, k]) for k in range(C.shape[1])], 1)


# ---------------------------------------------------------------- mesh creation
def make(ctx, name, V, F, mat, parent=None, uv=None, sharp=35, smooth=True, mats=None, fmat=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata(A(V, float).tolist(), [], [list(map(int, f)) for f in F])
    me.validate()
    n = len(me.polygons)
    me.polygons.foreach_set('use_smooth', [smooth] * n)
    if smooth and sharp:
        me.set_sharp_from_angle(angle=math.radians(sharp))
    vi = np.empty(len(me.loops), int)
    me.loops.foreach_get('vertex_index', vi)
    lay = me.uv_layers.new(name='UVMap')
    if uv is None:  # metric box projection by face normal
        co = np.empty(len(me.vertices) * 3); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3)
        nr = np.empty(n * 3); me.polygons.foreach_get('normal', nr); nr = nr.reshape(-1, 3)
        ls = np.empty(n, int); me.polygons.foreach_get('loop_total', ls)
        ax = np.repeat(np.argmax(np.abs(nr), 1), ls)
        c = co[vi]
        UV = np.stack([np.where(ax == 0, c[:, 1], c[:, 0]), np.where(ax == 2, c[:, 1], c[:, 2])], 1)
    else:
        UV = A(uv, float)[vi]
    lay.data.foreach_set('uv', UV.astype(np.float32).ravel())
    for m in (mats or [mat]):
        me.materials.append(ctx.mat(m))
    if fmat is not None and len(fmat) == n:
        me.polygons.foreach_set('material_index', A(fmat, int))
    me.update()
    ob = bpy.data.objects.new(name, me)
    ctx.collection.objects.link(ob)
    place(ob, parent or ctx.root)
    return ob


def world(ob):
    M = ob.matrix_local.copy()
    p = ob.parent
    while p:
        M = p.matrix_local @ M
        p = p.parent
    return M


def place(ob, parent):
    """Parent keeping world-space vertex coordinates."""
    ob.parent = parent
    if parent and parent.name != 'P992_Body':
        ob.matrix_parent_inverse = world(parent).inverted()


class Bag:
    """Accumulates sub-meshes that share one material."""
    def __init__(self):
        self.V, self.F, self.U, self.n = [], [], [], 0

    def add(self, vfu):
        V, F, U = vfu
        self.V.append(A(V, float)); self.U.append(A(U, float))
        self.F += [[i + self.n for i in f] for f in F]
        self.n += len(V)
        return self

    def make(self, ctx, name, mat, parent=None, sharp=35):
        return make(ctx, name, np.vstack(self.V), self.F, mat, parent, np.vstack(self.U), sharp)


def grid_faces(nu, nv, cu=False, cv=False, flip=False):
    F = []
    for i in range(nu if cu else nu - 1):
        for j in range(nv if cv else nv - 1):
            a, b, c, d = i * nv + j, ((i + 1) % nu) * nv + j, ((i + 1) % nu) * nv + (j + 1) % nv, i * nv + (j + 1) % nv
            F.append((d, c, b, a) if flip else (a, b, c, d))
    return F


def tube(path, r, seg=16, step=.012, caps=True, up=None, power=2.0, closed=False, smooth_path=True):
    """Swept tube. path (n,3); r scalar, (n,) or (n,2) [side, up]. Rounded end caps."""
    P = A(path, float)
    R = np.broadcast_to(A(r, float).reshape((-1, 1) if A(r).ndim == 1 else (1, -1) if A(r).ndim == 0 else A(r).shape), (len(P), 2)) if A(r).ndim < 2 else A(r, float)
    Q = np.hstack([P, R])
    if smooth_path:
        Q = spline(Q, step=step, closed=closed) if not closed else spline(Q, n=int(np.linalg.norm(np.diff(np.vstack([P, P[:1]]), axis=0), axis=1).sum() / step) + 8, closed=True)
    C, R = Q[:, :3], np.maximum(Q[:, 3:], 1e-4)
    T = unit(np.roll(C, -1, 0) - np.roll(C, 1, 0)) if closed else unit(np.gradient(C, axis=0))
    if caps and not closed:  # hemispherical-ish ends
        k = np.sin(np.linspace(0, math.pi / 2, 6))[:-1]
        def cap(c, t, rr, sgn):
            m = rr.min() * .6
            return [(c + sgn * t * m * (1 - 0) * math.sqrt(max(0, 1 - q * q)), rr * max(q, .02)) for q in k]
        a = cap(C[0], T[0], R[0], -1); b = cap(C[-1], T[-1], R[-1], 1)[::-1]
        C = np.vstack([[c for c, _ in a], C, [c for c, _ in b]])
        R = np.vstack([[q for _, q in a], R, [q for _, q in b]])
        T = np.vstack([[T[0]] * len(a), T, [T[-1]] * len(b)])
    U = np.empty_like(C)
    u = A(up if up is not None else ((0, 0, 1) if abs(T[0][2]) < .9 else (0, 1, 0)), float)
    for i, t in enumerate(T):
        if up is not None:
            u = A(up, float)
        u = u - t * (u @ t); u = u / max(np.linalg.norm(u), 1e-9); U[i] = u
    S = np.cross(T, U)
    a = np.linspace(0, 2 * math.pi, seg, endpoint=False)
    ca, sa = np.cos(a), np.sin(a)
    e = 2 / power
    ca, sa = np.sign(ca) * np.abs(ca) ** e, np.sign(sa) * np.abs(sa) ** e
    V = C[:, None] + S[:, None] * (ca[None, :, None] * R[:, 0, None, None]) + U[:, None] * (sa[None, :, None] * R[:, 1, None, None])
    n = len(C)
    F = grid_faces(n, seg, cu=closed, cv=True, flip=True)
    if not closed:
        F += [tuple(range(seg)), tuple(range((n - 1) * seg, n * seg))[::-1]]
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))]
    uv = np.stack(np.broadcast_arrays(a[None] * R.mean(1)[:, None], s[:, None]), -1).reshape(-1, 2)
    return V.reshape(-1, 3), F, uv


def loft(rows, flip=False, close_v=False, caps=False):
    """rows (nu,nv,3) grid -> mesh with metric uv."""
    G = A(rows, float)
    nu, nv = G.shape[:2]
    du = np.linalg.norm(np.diff(G, axis=0), axis=2).mean(1); dv = np.linalg.norm(np.diff(G, axis=1), axis=2).mean(0)
    u, v = np.r_[0, np.cumsum(du)], np.r_[0, np.cumsum(dv)]
    uv = np.stack(np.meshgrid(u, v, indexing='ij'), -1).reshape(-1, 2)
    F = grid_faces(nu, nv, cv=close_v, flip=flip)
    if caps:
        a, b = tuple(range(nv)), tuple(range((nu - 1) * nv, nu * nv))
        F += [a[::-1], b] if not flip else [a, b[::-1]]
    return G.reshape(-1, 3), F, uv


# ---------------------------------------------------------------- 2-D domains
def poly(pts, r=2, closed=True):
    """Chaikin rounded polygon."""
    P = A(pts, float)
    for _ in range(r):
        Q = np.roll(P, -1, 0)
        P = np.stack([.75 * P + .25 * Q, .25 * P + .75 * Q], 1).reshape(-1, 2)
    return P


def rrect(cx, cy, w, h, r, n=6):
    r = min(r, w / 2 - 1e-5, h / 2 - 1e-5)
    out = []
    for k, (sx, sy) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
        a = np.linspace(k * math.pi / 2, (k + 1) * math.pi / 2, n)
        out.append(np.stack([cx + sx * (w / 2 - r) + r * np.cos(a), cy + sy * (h / 2 - r) + r * np.sin(a)], 1))
    return np.vstack(out)


def sd(P, Q):
    """Signed distance of points P (n,2) to polygon Q, negative inside."""
    a, b = Q, np.roll(Q, -1, 0)
    e = b - a
    out = np.empty(len(P)); ins = np.empty(len(P), bool)
    L = np.maximum((e * e).sum(1), 1e-18)
    ey = np.where(np.abs(e[:, 1]) < 1e-15, 1e-15, e[:, 1])
    for k in range(0, len(P), 8000):
        p = P[k:k + 8000]
        w = p[:, None] - a[None]
        t = np.clip((w * e).sum(2) / L, 0, 1)
        out[k:k + 8000] = np.sqrt(((w - t[..., None] * e) ** 2).sum(2).min(1))
        c = (a[None, :, 1] > p[:, None, 1]) != (b[None, :, 1] > p[:, None, 1])
        x = a[None, :, 0] + w[..., 1] / ey * e[:, 0]
        ins[k:k + 8000] = (c & (p[:, None, 0] < x)).sum(1) % 2 == 1
    return np.where(ins, -out, out)


def domain(outer, holes=()):
    def f(P):
        d = sd(P, outer)
        for h in holes:
            d = np.maximum(d, -sd(P, h))
        return d
    f.box = (outer.min(0), outer.max(0))
    return f


def mesh2d(dom, cell):
    """Clean triangulated/quad mesh of dom<0. Returns points, faces, inside distance."""
    lo, hi = dom.box[0] - cell * 1.5, dom.box[1] + cell * 1.5
    n = np.ceil((hi - lo) / cell).astype(int) + 1
    X = np.stack(np.meshgrid(lo[0] + np.arange(n[0]) * cell, lo[1] + np.arange(n[1]) * cell, indexing='ij'), -1).reshape(-1, 2)
    d = dom(X)
    near = np.abs(d) < cell * .42
    for _ in range(2):  # snap close vertices onto the boundary
        Y = X[near]; e = cell * .02
        g = np.stack([dom(Y + [e, 0]) - dom(Y - [e, 0]), dom(Y + [0, e]) - dom(Y - [0, e])], 1) / (2 * e)
        X[near] = Y - g * (dom(Y) / np.maximum((g * g).sum(1), .25))[:, None]
    d = dom(X); d[near] = 0
    P, D, F, cut = [*X], [*d], [], {}
    N1 = n[1]

    def mid(a, b):
        k = (min(a, b), max(a, b))
        if k not in cut:
            t = d[a] / (d[a] - d[b]); cut[k] = len(P); P.append(X[a] + t * (X[b] - X[a])); D.append(0.)
        return cut[k]
    inside = d <= 1e-12
    I, J = np.meshgrid(np.arange(n[0] - 1), np.arange(N1 - 1), indexing='ij')
    base = (I * N1 + J).ravel()
    quads = np.stack([base, base + N1, base + N1 + 1, base + 1], 1)
    cnt = inside[quads].sum(1)
    F += [tuple(q) for q in quads[cnt == 4].tolist() if not all(near[i] for i in q) or dom(X[q].mean(0)[None])[0] < 0]
    for q in quads[(cnt > 0) & (cnt < 4)].tolist():
        out = []
        for a, b in zip(q, q[1:] + q[:1]):
            if inside[a]:
                out.append(a)
            if inside[a] != inside[b] and d[a] != 0 and d[b] != 0:
                out.append(mid(a, b))
        if len(out) >= 3 and any(D[i] < 0 for i in out):
            F.append(tuple(out))
    used = sorted({i for f in F for i in f}); mp = {o: i for i, o in enumerate(used)}
    return A(P)[used], [tuple(mp[i] for i in f) for f in F], -np.minimum(A(D)[used], 0)


def panel(dom, surf, front=.004, back=0., r=.004, cell=.006, rb=None, bump=None):
    """Closed rounded slab over a 2-D domain mapped by surf(P)->(xyz, normal).
    front/back: thickness each side; r: edge rounding radius; bump(P,d) adds to front."""
    P, F, d = mesh2d(dom, cell)
    X, N = surf(P)
    rnd = lambda q, rr: np.sqrt(np.maximum(1 - (1 - np.clip(q / rr, 0, 1)) ** 2, 0))
    f = front * rnd(d, r)
    if bump is not None:
        f = f + bump(P, d)
    b = back * rnd(d, rb or r)
    e = {}
    for q in F:
        for a, c in zip(q, q[1:] + q[:1]):
            e[(a, c)] = 1
    bd = [(a, c) for (a, c) in e if (c, a) not in e]
    n = len(P)
    # share boundary vertices between front and back
    on = {i for s in bd for i in s}
    idx, k = {}, n
    keep = []
    for i in range(n):
        if i in on:
            idx[i] = i
        else:
            idx[i] = k; k += 1; keep.append(i)
    V = np.vstack([X + N * f[:, None], (X - N * b[:, None])[keep]])
    F2 = F + [tuple(idx[i] for i in q[::-1]) for q in F]
    return V, F2, np.vstack([P, P[keep]])


def plane(o, u, v):
    """Planar surf: P -> o + P.x u + P.y v."""
    o, u, v = A(o, float), unit(u), A(v, float)
    v = unit(v - u * (v @ u)); n = np.cross(u, v)
    return lambda P: (o + P[:, :1] * u + P[:, 1:] * v, np.broadcast_to(n, (len(P), 3)))


def param(fn, e=1e-4):
    """surf from a vectorised position function, with numeric normals."""
    def s(P):
        X = fn(P)
        du = fn(P + [e, 0]) - fn(P - [e, 0]); dv = fn(P + [0, e]) - fn(P - [0, e])
        return X, unit(np.cross(du, dv))
    return s


def box(c, size, r=.004, axes=None, cell=None):
    """Rounded box through a subdivided cube pushed to a rounded-box surface."""
    h = A(size, float) / 2; r = min(r, h.min() * .98)
    k = 4
    def ax(q):
        a = r * (1 - np.cos(np.linspace(0, math.pi / 2, k)))
        return np.unique(np.round(np.r_[-q + a, q - a[::-1]], 7))
    V, F = [], []
    for w in range(3):
        for sg in (-1, 1):
            i, j = (w + 1) % 3, (w + 2) % 3
            a, b = ax(h[i]), ax(h[j])
            G = np.zeros((len(a), len(b), 3)); G[..., i] = a[:, None]; G[..., j] = b[None]; G[..., w] = sg * h[w]
            q = sum(map(len, V))
            F += [tuple(x + q for x in f) for f in grid_faces(len(a), len(b), flip=sg < 0)]
            V.append(G.reshape(-1, 3))
    V = np.vstack(V)
    core = np.clip(V, -(h - r), h - r)
    V = core + unit(V - core) * r
    _, first, inv = np.unique(np.round(V, 6), axis=0, return_index=True, return_inverse=True)
    V = V[first]; inv = inv.ravel(); G = []
    for f in F:
        g = list(dict.fromkeys(int(inv[i]) for i in f))
        if len(g) > 2:
            G.append(g)
    U = V[:, :2] + V[:, 2:]
    if axes is not None:
        V = V @ A(axes, float)
    return V + A(c, float), G, U


def lathe(profile, c, axis=(0, 0, 1), seg=40):
    """profile rows (radius, height)."""
    p = A(profile, float); ax = unit(axis)
    u = unit(np.cross(ax, (1, 0, 0) if abs(ax[0]) < .9 else (0, 1, 0))); v = np.cross(ax, u)
    a = np.linspace(0, 2 * math.pi, seg, endpoint=False)
    ring = np.cos(a)[:, None] * u + np.sin(a)[:, None] * v
    G = A(c, float) + ring[:, None] * p[None, :, :1] + ax * p[None, :, 1:]
    V = G.reshape(-1, 3); m = len(p)
    F = [(i * m + j, ((i + 1) % seg) * m + j, ((i + 1) % seg) * m + j + 1, i * m + j + 1) for i in range(seg) for j in range(m - 1)]
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    uv = np.stack(np.broadcast_arrays(a[:, None] * p[:, 0].mean(), s[None]), -1).reshape(-1, 2)
    return V, F, uv


# ---------------------------------------------------------------- organic forms
def ellipsoid(c, r, axes=None, n=24):
    th = np.linspace(0, math.pi, n // 2 + 1); ph = np.linspace(0, 2 * math.pi, n, endpoint=False)
    G = np.stack([np.sin(th)[:, None] * np.cos(ph), np.sin(th)[:, None] * np.sin(ph), np.cos(th)[:, None] * np.ones(n)], -1) * A(r)
    if axes is not None:
        G = G @ A(axes, float)
    m = n // 2 + 1
    F = grid_faces(m, n, cv=True)
    return G.reshape(-1, 3) + A(c, float), F, np.zeros((m * n, 2))


def fuse(parts, voxel, smooth=8, keep=.5):
    """Union closed parts by voxel remesh, then volume-preserving smoothing. -> V, F."""
    b = Bag()
    for p in parts:
        b.add(p)
    me = bpy.data.meshes.new('_f'); me.from_pydata(np.vstack(b.V).tolist(), [], b.F); me.validate()
    ob = bpy.data.objects.new('_f', me); bpy.context.scene.collection.objects.link(ob)
    m = ob.modifiers.new('r', 'REMESH'); m.mode = 'VOXEL'; m.voxel_size = voxel; m.adaptivity = 0
    dg = bpy.context.evaluated_depsgraph_get()
    r = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    V = np.empty(len(r.vertices) * 3); r.vertices.foreach_get('co', V); V = V.reshape(-1, 3)
    F = [tuple(p.vertices) for p in r.polygons]
    bpy.data.objects.remove(ob); bpy.data.meshes.remove(me); bpy.data.meshes.remove(r)
    V, F = biggest(V, F)
    return relax(V, F, smooth), F


def biggest(V, F):
    n = len(V); lab = np.arange(n)
    E = np.unique(np.sort(np.vstack([np.stack([A(F)[:, i], A(F)[:, (i + 1) % 4]], 1) for i in range(4)]), 1), axis=0)
    while True:
        m = np.minimum(lab[E[:, 0]], lab[E[:, 1]]); new = lab.copy()
        np.minimum.at(new, E[:, 0], m); np.minimum.at(new, E[:, 1], m); new = new[new]
        if (new == lab).all():
            break
        lab = new
    big = np.bincount(lab).argmax(); k = lab == big
    mp = np.cumsum(k) - 1
    return V[k], [tuple(mp[list(f)]) for f in F if k[f[0]]]


def edges(F):
    e = np.array([(a, b) for f in F for a, b in zip(f, f[1:] + f[:1])])
    return np.unique(np.sort(e, 1), axis=0)


def lap(V, E, w=None):
    s = np.zeros_like(V); c = np.zeros(len(V))
    np.add.at(s, E[:, 0], V[E[:, 1]]); np.add.at(s, E[:, 1], V[E[:, 0]])
    np.add.at(c, E.ravel(), 1)
    return s / np.maximum(c, 1)[:, None] - V


def relax(V, F, it):
    E = edges(F)
    for _ in range(it):
        V = V + .55 * lap(V, E)
        V = V - .57 * lap(V, E)
    return V + .4 * lap(V, E)


def normals(V, F):
    f = A([(q[0], q[1], q[2], q[3] if len(q) > 3 else q[2]) for q in F])
    n = np.cross(V[f[:, 2]] - V[f[:, 0]], V[f[:, 3]] - V[f[:, 1]])
    bad = f[:, 2] == f[:, 3]
    n[bad] = np.cross(V[f[bad, 1]] - V[f[bad, 0]], V[f[bad, 2]] - V[f[bad, 0]])
    N = np.zeros_like(V)
    for i in range(4):
        np.add.at(N, f[:, i], n)
    return unit(N)


def bvh(V, F):
    return BVHTree.FromPolygons([Vector(v) for v in V], [tuple(map(int, f)) for f in F])


def noise(P, seed=0, scale=1., oct=3):
    """Smooth deterministic pseudo noise from incommensurate sines, ~[-1,1]."""
    rng = np.random.default_rng(seed); out = 0; a = 1.; tot = 0
    for o in range(oct):
        for _ in range(4):
            k = rng.normal(size=3); k = k / np.linalg.norm(k) * scale * 2 ** o
            out = out + a * np.sin(P @ k + rng.uniform(0, 6.28)); tot += a * .7
        a *= .5
    return out / tot


def ribbon(C, N, w, t=.0022, taper=None):
    """Flat webbing along centreline C with surface normals N."""
    C = A(C, float); T = unit(np.gradient(C, axis=0)); N = unit(N - T * (N * T).sum(1, keepdims=True)); S = np.cross(T, N)
    w = np.broadcast_to(w, len(C))
    u = A([-.5, -.485, -.44, -.2, 0, .2, .44, .485, .5]); h = A([0, .7, 1, 1, 1, 1, 1, .7, 0]) * t / 2
    prof = [(a, b) for a, b in zip(u, h)] + [(a, -b) for a, b in zip(u[-2:0:-1], h[-2:0:-1])]
    G = np.stack([C + S * (a * w)[:, None] + N * (b + t * .5) for a, b in prof], 1)
    return loft(G, close_v=True, caps=True)
