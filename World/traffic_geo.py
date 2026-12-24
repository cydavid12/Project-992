"""Mesh kernel for background traffic (w27). numpy only, no Blender.

Vehicles are lofted B-spline surfaces. Windows, lamps, shutlines and arches are cut into the
surface along signed-distance outlines while the smooth surface normals are carried through every
cut, so reflections stay continuous across panel detail at any level of detail.
"""
import numpy as np

EPS = 3e-4


def unit(v):
    v = np.asarray(v, float)
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


class Mesh:
    """Triangle mesh with per-vertex shading normals and a material name per face."""

    def __init__(self, V=None, N=None, F=None, M=None):
        self.V = np.zeros((0, 3)) if V is None else np.asarray(V, float)
        self.N = np.zeros((0, 3)) if N is None else np.asarray(N, float)
        self.F = np.zeros((0, 3), int) if F is None else np.asarray(F, int)
        self.M = np.zeros(0, object) if M is None else np.asarray(M, object)

    # -- assembly ---------------------------------------------------------------------------
    def add(self, *others):
        for o in others:
            if o is None or not len(o.F):
                continue
            k = len(self.V)
            self.V = np.vstack([self.V, o.V])
            self.N = np.vstack([self.N, o.N])
            self.F = np.vstack([self.F, o.F + k])
            self.M = np.concatenate([self.M, o.M])
        return self

    def copy(self):
        return Mesh(self.V.copy(), self.N.copy(), self.F.copy(), self.M.copy())

    def moved(self, t=(0, 0, 0), R=None, scale=None):
        m = self.copy()
        if scale is not None:
            s = np.broadcast_to(np.asarray(scale, float), 3)
            m.V = m.V * s
            m.N = unit(m.N / s)
            if np.prod(s) < 0:
                m.F = m.F[:, ::-1]
        if R is not None:
            m.V, m.N = m.V @ R.T, m.N @ R.T
        m.V = m.V + np.asarray(t, float)
        return m

    def mirrored(self):
        return self.moved(scale=(-1, 1, 1))

    def both(self):
        """This mesh plus its mirror image across x=0."""
        return self.copy().add(self.mirrored())

    def sub(self, mask, mat=None):
        F = self.F[mask]
        used, inv = np.unique(F, return_inverse=True)
        M = self.M[mask].copy()
        if mat:
            M[:] = mat
        return Mesh(self.V[used], self.N[used], inv.reshape(-1, 3), M)

    def drop(self, mask):
        m = self.sub(~mask)
        self.V, self.N, self.F, self.M = m.V, m.N, m.F, m.M

    def centres(self):
        return self.V[self.F].mean(1)

    def fnormals(self):
        return unit(self.N[self.F].sum(1))

    # -- cutting ----------------------------------------------------------------------------
    def cut(self, field):
        """Split triangles along field(P)==0. Returns a mask of faces on the negative side."""
        d = field(self.V)
        s = np.sign(d) * (np.abs(d) > EPS)
        sf = s[self.F]
        cross = (sf.max(1) > 0) & (sf.min(1) < 0)
        if cross.any():
            F, sc = self.F[cross], sf[cross]
            E = np.sort(np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), 1)
            hit = np.concatenate([sc[:, 0] * sc[:, 1], sc[:, 1] * sc[:, 2], sc[:, 2] * sc[:, 0]]) < 0
            U, inv = np.unique(E[hit], axis=0, return_inverse=True)
            inv = inv.reshape(-1)
            ids = np.full(len(E), -1)
            ids[hit] = inv + len(self.V)
            ids = ids.reshape(3, -1).T
            a, b = self.V[U[:, 0]], self.V[U[:, 1]]
            lo, hi, dlo, dhi = np.zeros(len(U)), np.ones(len(U)), d[U[:, 0]], d[U[:, 1]]
            t = dlo / (dlo - dhi)
            for _ in range(4):
                dm = field(a + (b - a) * t[:, None])
                same = np.sign(dm) == np.sign(dlo)
                lo, dlo = np.where(same, t, lo), np.where(same, dm, dlo)
                hi, dhi = np.where(same, hi, t), np.where(same, dhi, dm)
                den = dlo - dhi
                t = np.where(np.abs(den) > 1e-12, lo + (hi - lo) * dlo / np.where(den == 0, 1, den), t)
            t = np.clip(t, 1e-4, 1 - 1e-4)[:, None]
            NV = a + (b - a) * t
            NN = unit(self.N[U[:, 0]] * (1 - t) + self.N[U[:, 1]] * t)
            out, mats, M = [], [], self.M[cross]
            for k in range(3):
                i, j, l = k, (k + 1) % 3, (k + 2) % 3
                # lone vertex i: edges ij and li cut
                q = (sc[:, i] * sc[:, j] < 0) & (sc[:, i] * sc[:, l] < 0)
                if q.any():
                    A, B, C, p, r = F[q, i], F[q, j], F[q, l], ids[q, i], ids[q, l]
                    out += [np.stack([A, p, r], 1), np.stack([p, B, C], 1), np.stack([p, C, r], 1)]
                    mats += [M[q]] * 3
                # vertex i on the line: edge jl cut
                q = (sc[:, i] == 0) & (sc[:, j] * sc[:, l] < 0)
                if q.any():
                    A, B, C, p = F[q, i], F[q, j], F[q, l], ids[q, j]
                    out += [np.stack([A, B, p], 1), np.stack([A, p, C], 1)]
                    mats += [M[q]] * 2
            self.V = np.vstack([self.V, NV])
            self.N = np.vstack([self.N, NN])
            self.F = np.vstack([self.F[~cross]] + out)
            self.M = np.concatenate([self.M[~cross]] + mats)
            s = np.concatenate([s, np.zeros(len(NV))])
        tot = s[self.F].sum(1)
        flat = (s[self.F] == 0).all(1)
        if flat.any():
            tot = np.where(flat, field(self.centres()), tot)
        return tot < 0

    def paint(self, field, mat, only=None):
        """Cut along field and give the inside a material. `only`: restrict to these materials."""
        m = self.cut(field)
        if only is not None:
            m &= np.isin(self.M, only)
        self.M[m] = mat
        return m

    def border(self, mask):
        """Directed edges of the masked region that touch faces outside it or open boundary."""
        F = self.F[mask]
        E = np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
        key = np.sort(E, 1) @ np.array([len(self.V), 1])
        _, first, cnt = np.unique(key, return_index=True, return_counts=True)
        return E[first[cnt == 1]]

    def wall(self, E, vec, mat, keep_normals=False):
        """Extrude directed edges E by vec (3-vector, or per-vertex offsets for all of V)."""
        if not len(E):
            return
        vec = np.asarray(vec, float)
        A, B = self.V[E[:, 0]], self.V[E[:, 1]]
        va, vb = (vec, vec) if vec.ndim == 1 else (vec[E[:, 0]], vec[E[:, 1]])
        fn = np.cross(B - A, (va + vb) / 2)
        n = len(self.V)
        acc = np.zeros((n, 3))
        np.add.at(acc, E[:, 0], fn)
        np.add.at(acc, E[:, 1], fn)
        na, nb = unit(acc[E[:, 0]]), unit(acc[E[:, 1]])
        f = unit(fn)
        na = np.where((na * f).sum(1, keepdims=True) > .6, na, f)
        nb = np.where((nb * f).sum(1, keepdims=True) > .6, nb, f)
        k = len(E)
        i = n + np.arange(k)
        self.V = np.vstack([self.V, A, B, B + vb, A + va])
        self.N = np.vstack([self.N, na, nb, nb, na])
        self.F = np.vstack([self.F, np.stack([i, i + k, i + 2 * k], 1), np.stack([i, i + 2 * k, i + 3 * k], 1)])
        self.M = np.concatenate([self.M, np.full(2 * k, mat, object)])

    def recess(self, mask, vec, wall_mat):
        """Sink a face region by vec (constant or function of (V,N)) with proper side walls."""
        if not mask.any():
            return mask
        E = self.border(mask)
        used = np.unique(self.F[mask])
        off = np.zeros_like(self.V)
        off[used] = vec(self.V[used], self.N[used]) if callable(vec) else np.asarray(vec, float)
        remap = np.arange(len(self.V))
        remap[used] = len(self.V) + np.arange(len(used))
        newV, newN = self.V[used] + off[used], self.N[used]
        nF = len(self.F)
        off = np.vstack([off, np.zeros_like(newV)])
        self.V, self.N = np.vstack([self.V, newV]), np.vstack([self.N, newN])
        self.F = self.F.copy()
        self.F[mask] = remap[self.F[mask]]
        self.wall(E, off, wall_mat)
        return np.concatenate([mask, np.zeros(len(self.F) - nF, bool)])

    def groove(self, field, w=.0025, depth=.007, mat="Gap", only=None):
        """V groove (panel gap) of half width w along field==0."""
        for o in (w, -w):
            self.cut(lambda P: field(P) - o)
        self.cut(field)
        d = field(self.V)
        dc = np.abs(field(self.centres())) < w
        if only is not None:
            dc &= np.isin(self.M, only)
        self.M[dc] = mat
        mid = np.zeros(len(self.V), bool)
        mid[np.unique(self.F[dc])] = True
        mid &= np.abs(d) < w * .4
        self.V[mid] -= self.N[mid] * depth

    def weld(self):
        """Drop degenerate faces and unused vertices."""
        a, b, c = (self.V[self.F[:, i]] for i in range(3))
        ar = np.linalg.norm(np.cross(b - a, c - a), axis=1)
        self.drop(ar < 1e-10)
        return self


# -- grids and primitives ---------------------------------------------------------------------
def grid(P, mat, closed_u=False, closed_v=False, flip=False, N=None):
    """Mesh from a point grid P[nu,nv,3] with finite-difference normals."""
    P = np.asarray(P, float)
    nu, nv = P.shape[:2]

    def diff(ax, closed):
        if closed:
            return np.roll(P, -1, ax) - np.roll(P, 1, ax)
        return np.gradient(P, axis=ax)
    if N is None:
        du, dv = diff(0, closed_u), diff(1, closed_v)
        N = np.cross(du, dv)
        ln = np.linalg.norm(N, axis=2)
        # poles: borrow the mean normal of the next ring
        for r, q in ((0, 1), (-1, -2)):
            if ln[r].max() < 1e-9 and nu > 2:
                N[r] = unit(N[q]).mean(0)
        for r, q in ((0, 1), (-1, -2)):
            if ln[:, r].max() < 1e-9 and nv > 2:
                N[:, r] = unit(N[:, q]).mean(0)
        N = unit(N)
    if flip:
        N = -N
    iu = np.arange(nu if closed_u else nu - 1)
    iv = np.arange(nv if closed_v else nv - 1)
    I, J = np.meshgrid(iu, iv, indexing="ij")
    I2, J2 = (I + 1) % nu, (J + 1) % nv
    a, b, c, d = (I * nv + J).ravel(), (I2 * nv + J).ravel(), (I2 * nv + J2).ravel(), (I * nv + J2).ravel()
    F = np.vstack([np.stack([a, b, c], 1), np.stack([a, c, d], 1)])
    if flip:
        F = F[:, ::-1]
    m = Mesh(P.reshape(-1, 3), N.reshape(-1, 3), F, np.full(len(F), mat, object))
    return m.weld()


def spow(x, p):
    return np.sign(x) * np.abs(x) ** p


def rot(ax, ang):
    c, s = np.cos(ang), np.sin(ang)
    return {"x": np.array([[1, 0, 0], [0, c, -s], [0, s, c]]), "y": np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]]),
            "z": np.array([[c, -s, 0], [s, c, 0], [0, 0, 1.]])}[ax]


def blob(c, r, mat, e=2.0, n=(20, 32), R=None, e2=None):
    """Superellipsoid; e=2 ellipsoid, larger e gives a soft rounded block."""
    e2 = e2 or e
    u = np.linspace(-np.pi / 2, np.pi / 2, n[0])
    v = np.linspace(0, 2 * np.pi, n[1], endpoint=False)
    U, W = np.meshgrid(u, v, indexing="ij")
    cu, su, cv, sv = np.cos(U), np.sin(U), np.cos(W), np.sin(W)
    cu = np.maximum(cu, 0)
    P = np.stack([spow(cu, 2 / e2) * spow(cv, 2 / e), spow(cu, 2 / e2) * spow(sv, 2 / e), spow(su, 2 / e2)], 2)
    # normals of the implicit superellipsoid
    N = np.stack([spow(P[..., 0], e - 1) / r[0], spow(P[..., 1], e - 1) / r[1], spow(P[..., 2], e2 - 1) / r[2]], 2)
    rad = (np.abs(P[..., 0]) ** e + np.abs(P[..., 1]) ** e) ** (1 / e)
    N[..., :2] *= np.maximum(rad, 1e-9)[..., None] ** (e2 - e)
    m = grid(P * np.asarray(r, float), mat, closed_v=True, N=unit(N), flip=False)
    return fix_out(m).moved(c, R)


def fix_out(m):
    """Make face winding agree with the shading normals."""
    a, b, c = (m.V[m.F[:, i]] for i in range(3))
    bad = (np.cross(b - a, c - a) * m.N[m.F].sum(1)).sum(1) < 0
    m.F[bad] = m.F[bad][:, ::-1]
    return m


def lathe(prof, mat, n=64, axis="x", closed=False):
    """Revolve (axial, radius) profile about an axis. Profile runs so that normals face its left."""
    prof = np.asarray(prof, float)
    a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    A, Rr = prof[:, 0][:, None], prof[:, 1][:, None]
    P = np.stack([np.broadcast_to(A, (len(prof), n)), Rr * np.cos(a), Rr * np.sin(a)], 2)
    m = grid(P, mat, closed_u=closed, closed_v=True)
    if axis == "z":
        m = m.moved(R=np.array([[0, 1, 0], [0, 0, 1], [1, 0, 0.]]))
    if axis == "y":
        m = m.moved(R=np.array([[0, 0, 1], [1, 0, 0], [0, 1, 0.]]))
    return m


def smooth_line(P, n, closed=False):
    """Centripetal-like Catmull-Rom resample of control points to n points."""
    P = np.asarray(P, float)
    from_ = np.arange(len(P) + (1 if closed else 0))
    t = np.linspace(0, len(P) - (0 if closed else 1), n, endpoint=not closed)
    i = np.minimum(t.astype(int), len(P) - (1 if closed else 2))
    f = (t - i)[:, None]
    g = (lambda k: P[k % len(P)]) if closed else (lambda k: P[np.clip(k, 0, len(P) - 1)])
    p0, p1, p2, p3 = g(i - 1), g(i), g(i + 1), g(i + 2)
    return .5 * (2 * p1 + (p2 - p0) * f + (2 * p0 - 5 * p1 + 4 * p2 - p3) * f ** 2 + (3 * p1 - p0 - 3 * p2 + p3) * f ** 3)


def tube(path, r, mat, n=12, closed=False, k=None, e=2.0, flat=1.0, up=(0, 0, 1)):
    """Sweep a superelliptic section along a path; ends are domed. r scalar or per control point."""
    path = np.asarray(path, float)
    rr = np.broadcast_to(np.asarray(r, float), len(path))[:, None]
    if k:
        Q = smooth_line(np.hstack([path, rr]), k, closed)
        path, rr = Q[:, :3], np.maximum(Q[:, 3:], 1e-4)
    if not closed:
        # domed ends
        t0, t1 = unit(path[0] - path[1]), unit(path[-1] - path[-2])
        c = np.array([1., .95, .75, .4])[:, None]
        q = np.sqrt(1 - np.minimum(c, 1) ** 2)
        path = np.vstack([path[0] + t0 * rr[0] * c, path, path[-1] + t1 * rr[-1] * c[::-1]])
        rr = np.vstack([rr[0] * np.maximum(q, 1e-3), rr, rr[-1] * np.maximum(q[::-1], 1e-3)])
        T = unit(np.gradient(path, axis=0))
    else:
        T = unit(np.roll(path, -1, 0) - np.roll(path, 1, 0))
    up = np.asarray(up, float)
    s = np.cross(T, up)
    weak = np.linalg.norm(s, axis=1) < .15
    s[weak] = np.cross(T[weak], [1, .01, 0]) if abs(up[0]) < .5 else np.cross(T[weak], [0, 1, .01])
    for i in range(1, len(s)):
        if s[i] @ s[i - 1] < 0:
            s[i] = -s[i]
    s = unit(s)
    b = np.cross(s, T)
    a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    ca, sa = spow(np.cos(a), 2 / e), spow(np.sin(a), 2 / e)
    P = path[:, None] + rr[:, None] * (ca[None, :, None] * s[:, None] * flat + sa[None, :, None] * b[:, None])
    return orient(grid(P, mat, closed_u=closed, closed_v=True), path)


def orient(m, path):
    """Flip a swept surface if its normals point at the spine."""
    c = m.centres()
    j = np.argmin(((c[::7, None] - path[None]) ** 2).sum(2), 1)
    if ((c[::7] - path[j]) * m.fnormals()[::7]).sum() < 0:
        m.N, m.F = -m.N, m.F[:, ::-1]
    return fix_out(m)


def bspline(ctrl, t):
    """Clamped-by-reflection uniform cubic B-spline basis. ctrl [..., nc, k]; t in 0..nc-1."""
    nc = ctrl.shape[-2]
    B = np.zeros((len(t), nc))
    i = np.minimum(np.floor(t).astype(int), nc - 2)
    f = t - i
    w = np.stack([(1 - f) ** 3, 3 * f ** 3 - 6 * f ** 2 + 4, -3 * f ** 3 + 3 * f ** 2 + 3 * f + 1, f ** 3], 1) / 6
    rows = np.arange(len(t))
    ex = []
    for k in range(4):
        j = i + k - 1
        lo, hi = j < 0, j > nc - 1
        jj = np.where(lo, 0, np.where(hi, nc - 1, j))
        np.add.at(B, (rows, jj), w[:, k])
        ex.append((lo, hi, w[:, k]))
    # reflect phantom points through the end points: p[-1] = 2 p0 - p1
    for lo, hi, wk in ex:
        np.add.at(B, (rows[lo], np.zeros(lo.sum(), int)), wk[lo])
        np.add.at(B, (rows[lo], np.ones(lo.sum(), int)), -wk[lo])
        np.add.at(B, (rows[hi], np.full(hi.sum(), nc - 1)), wk[hi])
        np.add.at(B, (rows[hi], np.full(hi.sum(), nc - 2)), -wk[hi])
    return np.einsum("ij,...jk->...ik", B, ctrl)


class Guide:
    """Polyline y -> value, rounded by a Gaussian whose width can vary per knot."""

    def __init__(self, pts, soft=.08):
        self.p = np.array([q[:2] for q in pts], float)
        self.s = np.array([(q[2] if len(q) > 2 else soft) for q in pts], float)

    def __call__(self, y):
        y = np.asarray(y, float)
        g = np.linspace(-2.5, 2.5, 41)
        w = np.exp(-g * g / 2)
        w /= w.sum()
        sg = np.interp(y, self.p[:, 0], self.s)
        x, v = self.p[:, 0], self.p[:, 1]
        yy = y[..., None] + sg[..., None] * g
        r = np.interp(yy, x, v)
        # linear extrapolation keeps the ends unshrunk
        k0, k1 = (v[1] - v[0]) / (x[1] - x[0]), (v[-1] - v[-2]) / (x[-1] - x[-2])
        r = np.where(yy < x[0], v[0] + k0 * (yy - x[0]), np.where(yy > x[-1], v[-1] + k1 * (yy - x[-1]), r))
        return r @ w


def smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


# -- outline fields ---------------------------------------------------------------------------
def rounded(poly, r=.03, n=6):
    """Round polygon corners with quadratic arcs. r scalar or per corner."""
    poly = np.asarray(poly, float)
    m = len(poly)
    r = np.broadcast_to(r, m)
    out = []
    for i in range(m):
        a, b, c = poly[i - 1], poly[i], poly[(i + 1) % m]
        la, lc = np.linalg.norm(a - b), np.linalg.norm(c - b)
        ra = min(r[i], la * .48, lc * .48)
        if ra < 1e-4:
            out.append(b[None])
            continue
        p, q = b + (a - b) / la * ra, b + (c - b) / lc * ra
        t = np.linspace(0, 1, n)[:, None]
        out.append((1 - t) ** 2 * p + 2 * t * (1 - t) * b + t * t * q)
    return np.vstack(out)


def sdf(poly, Q):
    """Signed distance (negative inside) from points Q[n,2] to a closed polygon."""
    out = np.empty(len(Q))
    A = poly
    B = np.roll(poly, -1, 0)
    e = B - A
    ee = np.maximum((e * e).sum(1), 1e-18)
    lo, hi = poly.min(0) - .12, poly.max(0) + .12
    far = ((Q < lo) | (Q > hi)).any(1)
    out[far] = np.maximum(np.maximum(lo - Q[far], Q[far] - hi).max(1), 0) + .12
    idx = np.nonzero(~far)[0]
    for s in range(0, len(idx), 20000):
        ii = idx[s:s + 20000]
        q = Q[ii][:, None]
        w = q - A
        t = np.clip((w * e).sum(2) / ee, 0, 1)
        d2 = ((w - t[..., None] * e) ** 2).sum(2).min(1)
        up = (A[:, 1] <= q[..., 1]) != (B[:, 1] <= q[..., 1])
        den = np.where(e[:, 1] == 0, 1, e[:, 1])
        xi = A[:, 0] + (q[..., 1] - A[:, 1]) / den * e[:, 0]
        inside = ((up & (q[..., 0] < xi)).sum(1) % 2).astype(bool)
        out[ii] = np.where(inside, -1, 1) * np.sqrt(d2)
    return out


def side_field(poly, min_x=.0, side=0):
    """Outline in side view (y,z), on both sides or only side=+1/-1."""
    def f(P):
        d = sdf(poly, P[:, 1:3])
        x = np.abs(P[:, 0]) if side == 0 else P[:, 0] * side
        return np.where(x < min_x, np.maximum(d, .3), d)
    return f


def front_field(poly, ymin=None, ymax=None, sym=True):
    """Outline in front view (|x| or x, z), limited to a y range."""
    def f(P):
        d = sdf(poly, np.stack([np.abs(P[:, 0]) if sym else P[:, 0], P[:, 2]], 1))
        if ymin is not None:
            d = np.where(P[:, 1] < ymin, .3, d)
        if ymax is not None:
            d = np.where(P[:, 1] > ymax, .3, d)
        return d
    return f


def wrap_field(poly, yend, sgn, reach=.9, side=0):
    """Outline in (a,z), a = |x| + distance back from the end plane, so it wraps the corner."""
    def f(P):
        back = (yend - P[:, 1]) * sgn
        x = np.abs(P[:, 0]) if side == 0 else P[:, 0] * side
        d = sdf(poly, np.stack([x + back, P[:, 2]], 1))
        return np.where((back > reach) | (x < 0), .3, d)
    return f


def top_field(poly, zmin):
    """Outline in plan (|x|,y) above zmin."""
    def f(P):
        d = sdf(poly, np.stack([np.abs(P[:, 0]), P[:, 1]], 1))
        return np.where(P[:, 2] < zmin, .3, d)
    return f
