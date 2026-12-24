"""Numpy geometry kernel for people and creatures: distance fields, dual meshing, lofts, transforms.

No bpy. Shapes are blended implicit fields meshed with surface nets and reprojected on the
isosurface, which gives smooth fused organic quads at any LOD.
"""
import numpy as np

F = np.float32


# ---------- maths ----------
def smoothstep(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def rot(axis, a):
    """Right-handed rotation matrix about 'x','y','z'."""
    c, s = np.cos(a), np.sin(a)
    if axis == "x":
        return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])
    if axis == "y":
        return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])


def unit(v):
    v = np.asarray(v, float)
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def frame(y, up=(0, 0, 1)):
    """Orthonormal matrix with column Y = y and Z as close as possible to up."""
    y = unit(y)
    x = np.cross(y, up)
    if np.linalg.norm(x) < 1e-6:
        x = np.cross(y, (0, 1, 0))
    x = unit(x)
    return np.stack([x, y, np.cross(x, y)], axis=1)


def between(a, b):
    """Shortest rotation taking direction a to direction b."""
    a, b = unit(a), unit(b)
    v, c = np.cross(a, b), float(a @ b)
    if c < -0.999999:
        p = unit(np.cross(a, (1, 0, 0) if abs(a[0]) < .9 else (0, 1, 0)))
        return 2 * np.outer(p, p) - np.eye(3)
    k = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + k + k @ k / (1 + c)


def quat(m):
    """Matrices (...,3,3) to wxyz quaternions."""
    m = np.asarray(m, float)
    w = np.stack([1 + m[..., 0, 0] + m[..., 1, 1] + m[..., 2, 2],
                  1 + m[..., 0, 0] - m[..., 1, 1] - m[..., 2, 2],
                  1 - m[..., 0, 0] + m[..., 1, 1] - m[..., 2, 2],
                  1 - m[..., 0, 0] - m[..., 1, 1] + m[..., 2, 2]], -1)
    i = np.argmax(w, -1)
    s = np.sqrt(np.maximum(np.take_along_axis(w, i[..., None], -1), 1e-12))
    a, b, c = m[..., 2, 1] - m[..., 1, 2], m[..., 0, 2] - m[..., 2, 0], m[..., 1, 0] - m[..., 0, 1]
    d, e, f = m[..., 0, 1] + m[..., 1, 0], m[..., 0, 2] + m[..., 2, 0], m[..., 1, 2] + m[..., 2, 1]
    rows = np.stack([np.stack([w[..., 0], a, b, c], -1), np.stack([a, w[..., 1], d, e], -1),
                     np.stack([b, d, w[..., 2], f], -1), np.stack([c, e, f, w[..., 3]], -1)], -2)
    q = np.take_along_axis(rows, i[..., None, None], -2)[..., 0, :] / (2 * s)
    return q / np.linalg.norm(q, axis=-1, keepdims=True)


def quat_track(m):
    """Quaternions along axis 0 with sign continuity."""
    q = quat(m)
    flip = np.ones(q.shape[:-1])
    flip[1:] = np.cumprod(np.where((q[1:] * q[:-1]).sum(-1) < 0, -1.0, 1.0), axis=0)
    return q * flip[..., None]


def spline(xs, ys, x):
    """Monotone cubic (PCHIP) interpolation, clamped at the ends."""
    xs, ys = np.asarray(xs, float), np.asarray(ys, float)
    if xs[0] > xs[-1]:
        xs, ys = xs[::-1], ys[::-1]
    h, d = np.diff(xs), np.diff(ys) / np.diff(xs)
    m = np.zeros_like(ys)
    m[0], m[-1] = d[0], d[-1]
    if len(d) > 1:
        same = d[:-1] * d[1:] > 0
        w1, w2 = 2 * h[1:] + h[:-1], h[1:] + 2 * h[:-1]
        with np.errstate(divide="ignore", invalid="ignore"):
            m[1:-1] = np.where(same, (w1 + w2) / (w1 / d[:-1] + w2 / d[1:]), 0)
    x = np.clip(x, xs[0], xs[-1])
    i = np.clip(np.searchsorted(xs, x, "right") - 1, 0, len(h) - 1)
    t = (x - xs[i]) / h[i]
    return ((2*t**3 - 3*t*t + 1) * ys[i] + (t**3 - 2*t*t + t) * h[i] * m[i]
            + (3*t*t - 2*t**3) * ys[i+1] + (t**3 - t*t) * h[i] * m[i+1])


def arclen_path(points, n=None):
    """Catmull-Rom through points; returns (s, pos) densely resampled by arc length."""
    p = np.asarray(points, float)
    if len(p) < 2:
        raise ValueError("path needs at least two points")
    if len(p) > 2:
        q = np.vstack([2*p[0]-p[1], p, 2*p[-1]-p[-2]])
        t = np.linspace(0, 1, 24, endpoint=False)[:, None]
        seg = [0.5 * (2*q[i] + (q[i+1]-q[i-1])*t + (2*q[i-1]-5*q[i]+4*q[i+1]-q[i+2])*t*t
                      + (3*q[i]-q[i-1]-3*q[i+1]+q[i+2])*t**3) for i in range(1, len(q)-2)]
        p = np.vstack(seg + [p[-1:]])
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    if s[-1] <= 0:
        raise ValueError("path has zero length")
    u = np.linspace(0, s[-1], n or max(8, int(s[-1] / .5) + 1))
    return u, np.stack([np.interp(u, s, p[:, k]) for k in range(3)], 1)


# ---------- distance fields: each returns f(P[N,3]) -> d[N] ----------
def smin(a, b, k):
    h = np.maximum(k - np.abs(a - b), 0) / k
    return np.minimum(a, b) - h * h * k * .25


def smax(a, b, k):
    return -smin(-a, -b, k)


def union(fs, k=.02):
    def f(p):
        d = fs[0](p)
        for g in fs[1:]:
            d = smin(d, g(p), k)
        return d
    return f


def ellipsoid(c, r, R=None):
    c, r = np.asarray(c, F), np.asarray(r, F)

    def f(p):
        q = p - c
        if R is not None:
            q = q @ np.asarray(R, F)
        k0 = np.linalg.norm(q / r, axis=1)
        k1 = np.linalg.norm(q / (r * r), axis=1)
        return np.where(k0 < 1e-3, -r.min(), k0 * (k0 - 1) / np.maximum(k1, 1e-6))
    return f


def limb(a, b, ts, rs, flat=1.0, side=(1, 0, 0), bow=(0, 0, 0)):
    """Tapered limb with a radius profile over t in 0..1. flat scales the radius along `side`."""
    a, b = np.asarray(a, F), np.asarray(b, F)
    ax = b - a
    L2 = float(ax @ ax)
    bow = np.asarray(bow, F)
    sd = np.asarray(side, float) - np.dot(side, ax) / L2 * ax
    sd = unit(sd).astype(F)
    tt = np.linspace(0, 1, 65)
    rr = spline(ts, rs, tt)

    def f(p):
        t = np.clip((p - a) @ ax / L2, 0, 1)
        q = p - a - t[:, None] * ax - (4 * t * (1 - t))[:, None] * bow
        if flat != 1.0:
            q = q + ((q @ sd) * (1 / flat - 1))[:, None] * sd
        return (np.linalg.norm(q, axis=1) - np.interp(t, tt, rr)) * min(1, flat)
    return f


def capsule(a, b, ra, rb=None):
    return limb(a, b, (0, 1), (ra, ra if rb is None else rb))


def trunk(zs, ax, by, cy, power=2.3, cx=0.0):
    """Upright superelliptic loft: half widths ax, half depths by, centre offset cy against height zs."""
    zz = np.linspace(min(zs), max(zs), 160)
    A, B, C = (spline(zs, v, zz) for v in (ax, by, cy))
    lo, hi = zz[0], zz[-1]

    def f(p):
        z = p[:, 2]
        a, b, c = np.interp(z, zz, A), np.interp(z, zz, B), np.interp(z, zz, C)
        k = ((np.abs(p[:, 0]-cx) / a) ** power + (np.abs(p[:, 1] - c) / b) ** power) ** (1/power)
        r = np.hypot(p[:, 0]-cx, p[:, 1] - c)
        d = np.where(k < .2, -np.minimum(a, b) * (1 - k), r - r / np.maximum(k, 1e-6))
        return smax(d, np.maximum(lo - z, z - hi), .02)
    return f


def rbox(c, half, r, R=None):
    c, h = np.asarray(c, F), np.asarray(half, F) - r

    def f(p):
        q = p - c
        if R is not None:
            q = q @ np.asarray(R, F)
        q = np.abs(q) - h
        return np.linalg.norm(np.maximum(q, 0), axis=1) + np.minimum(q.max(1), 0) - r
    return f


# ---------- meshing ----------
def mesh_field(f, lo, hi, cell, relax=2, slack=1.9):
    """Surface nets with isosurface reprojection. Returns verts[N,3], quads[M,4] (outward)."""
    lo, hi = np.asarray(lo, float) - 2*cell, np.asarray(hi, float) + 2*cell
    n = np.ceil((hi - lo) / cell).astype(int) + 1
    axes = [lo[i] + cell * np.arange(n[i]) for i in range(3)]
    # Coarse pass: one sample per 4x4x4 block of nodes; blocks clearly inside or outside keep that sign.
    B = 4; nb = -(-n // B); cen = [lo[i] + cell * (B * np.arange(nb[i]) + (B - 1) / 2) for i in range(3)]
    G = np.stack(np.meshgrid(*cen, indexing="ij"), -1).reshape(-1, 3).astype(F)
    C = np.asarray(f(G), F); near = np.abs(C) < cell * (B - 1) * .87 * slack
    D = np.repeat(np.repeat(np.repeat(C.reshape(nb), B, 0), B, 1), B, 2)
    if near.any():
        o = np.stack(np.meshgrid(*[np.arange(B)] * 3, indexing="ij"), -1).reshape(-1, 3)
        bi = np.stack(np.unravel_index(np.flatnonzero(near), nb), 1)
        for q in range(0, len(bi), 4000):
            I = (bi[q:q+4000, None] * B + o).reshape(-1, 3)
            D[tuple(I.T)] = f((lo + I * cell).astype(F))
    D = D[:n[0], :n[1], :n[2]]
    S = D < 0
    if not S.any():
        raise ValueError("empty field")
    m = n - 1
    corner = [(i, j, k) for i in (0, 1) for j in (0, 1) for k in (0, 1)]
    sl = lambda c, A: A[c[0]:c[0]+m[0], c[1]:c[1]+m[1], c[2]:c[2]+m[2]]
    cnt = sum(sl(c, S).astype(np.int8) for c in corner)
    idx = np.argwhere((cnt > 0) & (cnt < 8))
    ids = np.full(m, -1, np.int64)
    ids[tuple(idx.T)] = np.arange(len(idx))
    acc, num = np.zeros((len(idx), 3)), np.zeros(len(idx))
    for a in corner:
        for ax in range(3):
            if a[ax]:
                continue
            b = list(a); b[ax] = 1
            da = D[tuple((idx + a).T)].astype(float); db = D[tuple((idx + b).T)].astype(float)
            c = (da < 0) != (db < 0)
            t = np.where(c, da / np.where(c, da - db, 1), 0)
            q = np.tile(np.array(a, float), (len(idx), 1)); q[:, ax] = t
            acc += q * c[:, None]; num += c
    V = lo + (idx + acc / num[:, None]) * cell
    quads = []
    for ax in range(3):
        u, w = (ax + 1) % 3, (ax + 2) % 3
        s0 = [slice(1, m[i]) for i in range(3)]; s0[ax] = slice(0, m[ax])
        s1 = list(s0); s1[ax] = slice(1, m[ax] + 1)
        A, B = S[tuple(s0)], S[tuple(s1)]
        off = np.array([1, 1, 1]); off[ax] = 0
        for inside_first in (True, False):
            e = np.argwhere(A & ~B if inside_first else ~A & B) + off
            if not len(e):
                continue
            du, dw = np.eye(3, dtype=int)[u], np.eye(3, dtype=int)[w]
            q = [ids[tuple((e - o).T)] for o in (du + dw, dw, 0 * du, du)]
            quads.append(np.stack(q if inside_first else q[::-1], 1))
    Q = np.vstack(quads)
    if (Q < 0).any():
        raise ValueError("field touches grid boundary")
    for i in range(relax):
        s, c = np.zeros_like(V), np.zeros(len(V))
        for a, b in ((0, 1), (1, 2), (2, 3), (3, 0)):
            np.add.at(s, Q[:, a], V[Q[:, b]]); np.add.at(s, Q[:, b], V[Q[:, a]])
            np.add.at(c, Q[:, a], 1); np.add.at(c, Q[:, b], 1)
        V = V + .5 * (s / c[:, None] - V)
        g, d = grad(f, V, cell * .4)
        step = np.clip(d / np.maximum(np.linalg.norm(g, axis=1), .3), -.5*cell, .5*cell)
        V = V - unit(g) * step[:, None]
    return V, Q


def grad(f, V, h):
    P = V.astype(F)
    g = np.stack([f(P + F(h) * e) - f(P - F(h) * e) for e in np.eye(3, dtype=F)], 1) / (2*h)
    return g, f(P)


def merge(parts):
    """[(V,Q,mat,extra dict)] -> one mesh dict. extra arrays are per vertex."""
    V, Q, M, off, ex = [], [], [], 0, {}
    names, keys = [], sorted({k for p in parts for k in p[3]})
    for v, q, mat, e in parts:
        if mat not in names:
            names.append(mat)
        V.append(v); Q.append(q + off); M.append(np.full(len(q), names.index(mat), np.int32)); off += len(v)
        for k in keys:
            ex.setdefault(k, []).append(e[k])
    return dict(v=np.vstack(V).astype(F), f=np.vstack(Q).astype(np.int32), mat=np.concatenate(M),
                mats=names, **{k: np.concatenate(x) for k, x in ex.items()})


def tube(path, radii, sides=10, caps=True, closed=False, squash=1.0, up=(0, 0, 1)):
    """Quad tube along a path (parallel-transported). Caps are quad-degenerate-free fans of quads."""
    p = np.asarray(path, float); n = len(p)
    r = np.broadcast_to(np.asarray(radii, float), (n,))
    tan = unit(np.gradient(p, axis=0)) if not closed else unit(np.roll(p, -1, 0) - np.roll(p, 1, 0))
    R = frame(tan[0], up); a = np.arange(sides) * 2*np.pi / sides
    rows = []
    for i in range(n):
        if i:
            R = between(tan[i-1], tan[i]) @ R
        rows.append(p[i] + r[i] * (np.cos(a)[:, None] * R[:, 0] + squash * np.sin(a)[:, None] * R[:, 2]))
    V, q = np.vstack(rows), []
    m = n if closed else n - 1
    i, j = np.meshgrid(np.arange(m), np.arange(sides), indexing="ij")
    i2, j2 = (i + 1) % n, (j + 1) % sides
    q = np.stack([i*sides + j, i2*sides + j, i2*sides + j2, i*sides + j2], -1).reshape(-1, 4)
    if caps and not closed:
        if sides % 2:
            raise ValueError("capped tube needs an even side count")
        k = np.arange(sides // 2 - 1)
        c = np.stack([k, k + 1, sides - 2 - k, sides - 1 - k], 1)
        q = np.vstack([q, c, (c + (n-1)*sides)[:, ::-1]])
    return V, q


def grid_faces(nu, nv, wrap_v=False, flip=False):
    i, j = np.meshgrid(np.arange(nu-1), np.arange(nv if wrap_v else nv-1), indexing="ij")
    j2 = (j + 1) % nv
    q = np.stack([i*nv + j, i*nv + j2, (i+1)*nv + j2, (i+1)*nv + j], -1).reshape(-1, 4)
    return q[:, ::-1] if flip else q


def thicken(V, Q, t):
    """Give an open sheet real thickness with a closed rim."""
    a, b, c, d = (V[Q[:, i]] for i in range(4))
    fn = np.cross(c - a, d - b)
    N = np.zeros_like(V)
    for i in range(4):
        np.add.at(N, Q[:, i], fn)
    N = unit(N)
    e = np.vstack([Q[:, [i, (i+1) % 4]] for i in range(4)])
    key = {(int(x), int(y)) for x, y in e}
    rim = np.array([(x, y) for x, y in key if (y, x) not in key], int).reshape(-1, 2)
    n = len(V)
    side = np.stack([rim[:, 1], rim[:, 0], rim[:, 0] + n, rim[:, 1] + n], 1)
    return np.vstack([V + N*t/2, V - N*t/2]), np.vstack([Q, Q[:, ::-1] + n, side])


def volume(V, Q):
    """Signed volume: positive when faces wind outward."""
    a, b, c, d = (V[Q[:, i]].astype(float) for i in range(4))
    return float((np.einsum("ij,ij->i", a, np.cross(b, c)) + np.einsum("ij,ij->i", a, np.cross(c, d))).sum() / 6)
