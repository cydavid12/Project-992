"""Supercar mesh kernel (numpy only, no Blender).

Bodies are implicit surfaces (lofted superellipse sections blended with smooth unions) sampled by rays from a
spine, so every vertex carries the analytic surface normal: highlights stay clean whatever the triangle layout.
Panel gaps, glass, lamps, intakes and wheel arches are cut into that one surface by scalar fields (`Mesh.split`).
Units metres, Z up, +Y forward, +X right, origin on the road under the rear axle centre.
"""
import numpy as np

MATS = ["Paint", "Paint2", "Carbon", "TrimBlack", "Gap", "Glass", "GlassFrit", "LampLens", "LampHousing", "Chrome",
        "HeadEmit", "DRLEmit", "TailLens", "TurnLens", "ReverseLens", "BrakeEmit", "Grille", "Underbody", "Tyre",
        "Rim", "RimDark", "Disc", "Caliper", "Interior", "Seat", "Skin", "Helmet", "Visor", "Suit", "Glove", "Cap",
        "Exhaust", "ExhaustInner", "Roundel", "RoundelNum", "Plate", "TrimGloss", "Mesh", "TailGlass", "DiscCarbon", "TyreMark", "Marker", "Accent", "Hair", "Screen", "LensCracked", "Scuffed", "Vinyl", "Vinyl2", "Whitewall", "Shirt", "Shirt2"]
_ID = {n: i for i, n in enumerate(MATS)}
PI = np.pi


def mid(name):
    return _ID[name]


def unit(v):
    v = np.asarray(v, float)
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0., 1.)
    return t * t * (3. - 2. * t)


def smin(a, b, k):
    """Smooth union of two distances; k is roughly the fillet size in metres (C-infinity, so no highlight kink)."""
    kk = k * .25
    return -kk * np.logaddexp(-a / kk, -b / kk)


def smax(a, b, k):
    return -smin(-a, -b, k)


def spow(x, p):
    return np.sign(x) * np.abs(x) ** p


def rot(ax, ang):
    c, s = np.cos(ang), np.sin(ang)
    if ax == "x":
        return np.array([[1, 0, 0], [0, c, -s], [0, s, c]], float)
    if ax == "y":
        return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]], float)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]], float)


def bspline(ctrl, n, closed=False):
    """Uniform cubic B-spline through a control polygon (C2). Open curves start and end on the end points."""
    C = np.asarray(ctrl, float)
    C = np.concatenate([C, C[:3]]) if closed else np.concatenate([C[:1], C[:1], C, C[-1:], C[-1:]])
    m = len(C) - 3
    t = np.linspace(0, m, n, endpoint=not closed)
    i = np.minimum(t.astype(int), m - 1)
    u = (t - i)[:, None]
    return ((1 - u) ** 3 * C[i] + (3 * u ** 3 - 6 * u ** 2 + 4) * C[i + 1]
            + (-3 * u ** 3 + 3 * u ** 2 + 3 * u + 1) * C[i + 2] + u ** 3 * C[i + 3]) / 6.


class Guide:
    """Smooth function of y from control points (x increasing)."""

    def __init__(self, pts, n=20000):
        P = bspline(pts, n)
        self.x, self.y = P[:, 0], P[:, 1]

    def __call__(self, t):
        return np.interp(t, self.x, self.y)


def ev(g, y):
    return g(y) if callable(g) else g


class Loft:
    """Implicit lofted body: superellipse section, half width W(y) at height zm(y), top zt(y), bottom zb(y).
    capf/capr = (length, exponent) round the plan at nose/tail; sidef/sider do the same in side view."""

    def __init__(self, y0, y1, W, zt, zm, zb, pt=3., pb=4., capf=(.4, 2.5), capr=(.3, 2.5), sidef=None, sider=None):
        self.y0, self.y1, self.W, self.zt, self.zm, self.zb, self.pt, self.pb = y0, y1, W, zt, zm, zb, pt, pb
        self.capf, self.capr, self.sidef, self.sider = capf, capr, sidef or capf, sider or capr

    def _cap(self, y, f, r):
        u = np.clip((y - (self.y1 - f[0])) / f[0], 0, 1)
        v = np.clip(((self.y0 + r[0]) - y) / r[0], 0, 1)
        return (1 - u ** f[1]) ** (1. / f[1]) * (1 - v ** r[1]) ** (1. / r[1])

    def plan(self, y):
        return ev(self.W, y) * self._cap(y, self.capf, self.capr)

    def d(self, P):
        x, y, z = P[..., 0], P[..., 1], P[..., 2]
        W = np.maximum(self.plan(y), 1e-4)
        cs = self._cap(y, self.sidef, self.sider)
        zm = ev(self.zm, y)
        up = z >= zm
        H = np.maximum(np.where(up, ev(self.zt, y) - zm, zm - ev(self.zb, y)) * cs, 1e-4)
        p = np.where(up, ev(self.pt, y), ev(self.pb, y))
        r = ((np.abs(x) / W) ** p + (np.abs(z - zm) / H) ** p) ** (1. / p)
        return np.maximum((r - 1.) * np.minimum(W, H), np.maximum(y - self.y1, self.y0 - y))


class Blob:
    """Implicit superellipsoid; sym=True mirrors it to both sides."""

    def __init__(self, c, r, e=2.4, sym=True, R=None):
        self.c, self.r, self.e, self.sym, self.R = np.array(c, float), np.array(r, float), e, sym, R

    def d(self, P):
        q = np.array(P, float)
        if self.sym:
            q[..., 0] = np.abs(q[..., 0])
        q = q - self.c
        if self.R is not None:
            q = q @ self.R
        return ((np.abs(q / self.r) ** self.e).sum(-1) ** (1. / self.e) - 1.) * self.r.min()


def grad(dist, P, h=1e-3):
    g = np.empty_like(P)
    for a in range(3):
        e = np.zeros(3)
        e[a] = h
        g[:, a] = dist(P + e) - dist(P - e)
    return unit(g)


def bisect(dist, lo, hi, n=28):
    """lo inside (dist<0), hi outside: arrays of points. Returns surface points."""
    lo, hi = np.array(lo, float), np.array(hi, float)
    for _ in range(n):
        m = (lo + hi) * .5
        ins = dist(m) < 0
        lo[ins] = m[ins]
        hi[~ins] = m[~ins]
    return (lo + hi) * .5


def project(dist, P, n=8, h=1e-3):
    """Newton steps onto dist=0; returns points and unit normals."""
    P = np.array(P, float)
    for it in range(n + 1):
        g = np.empty_like(P)
        for a in range(3):
            e = np.zeros(3)
            e[a] = h
            g[:, a] = (dist(P + e) - dist(P - e)) / (2 * h)
        if it == n:
            break
        st = g * (dist(P) / np.maximum((g * g).sum(1), 1e-6))[:, None]
        ln = np.linalg.norm(st, axis=1, keepdims=True)
        P = P - st * np.minimum(1., .06 / np.maximum(ln, 1e-9))
    return P, unit(g)


def refine(m, dist, L, iters=14):
    """Split every edge longer than L (longest first) and put the new vertex on the surface: fills in the
    places the spine rays only graze."""
    for _ in range(iters):
        F, V = m.F, m.V
        E = np.stack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]], 1)
        ln = np.linalg.norm(V[E[..., 0]] - V[E[..., 1]], axis=2)
        Es = np.sort(E, 2)
        key = Es[..., 0] * (len(V) + 1) + Es[..., 1]
        big = ln.max(1) > L
        if not big.any():
            break
        mk = np.isin(key, np.unique(key[big, ln.argmax(1)[big]]))
        uk, inv = np.unique(key[mk], return_inverse=True)
        i0, i1 = uk // (len(V) + 1), uk % (len(V) + 1)
        P0 = (V[i0] + V[i1]) / 2
        P, N = project(dist, P0)
        bad = (np.abs(dist(P)) > 2e-4) | (np.linalg.norm(P - P0, axis=1) > .6 * np.linalg.norm(V[i0] - V[i1], axis=1))
        P[bad], N[bad] = P0[bad], unit(m.N[i0] + m.N[i1])[bad]  # never snap to another sheet of the surface
        mi = np.full(key.shape, -1, np.int64)
        mi[mk] = len(V) + inv
        m.V, m.N = np.vstack([V, P]), np.vstack([m.N, N])
        code = mk[:, 0] + 2 * mk[:, 1] + 4 * mk[:, 2]
        nF, nM = [F[code == 0]], [m.M[code == 0]]
        pat = {1: "a0c 0bc", 2: "ab1 a1c", 4: "ab2 2bc", 3: "0b1 a01 a1c", 6: "1c2 ab1 a12", 5: "a02 0bc 0c2",
               7: "a02 0b1 21c 012"}
        for k, tris in pat.items():
            s = code == k
            if not s.any():
                continue
            src = dict(a=F[s, 0], b=F[s, 1], c=F[s, 2])
            src.update({"0": mi[s, 0], "1": mi[s, 1], "2": mi[s, 2]})
            for t in tris.split():
                nF.append(np.stack([src[ch] for ch in t], 1))
                nM.append(m.M[s])
        m.F, m.M = np.vstack(nF), np.concatenate(nM)
    return m


class Mesh:
    def __init__(self, V=None, N=None, F=None, M=None):
        self.V = np.zeros((0, 3)) if V is None else np.asarray(V, float)
        self.N = np.zeros((0, 3)) if N is None else np.asarray(N, float)
        self.F = np.zeros((0, 3), np.int64) if F is None else np.asarray(F, np.int64)
        self.M = np.zeros(0, np.int16) if M is None else np.asarray(M, np.int16)

    def add(self, *others):
        for o in others:
            if o is None or len(o.F) == 0:
                continue
            self.F = np.vstack([self.F, o.F + len(self.V)])
            self.V = np.vstack([self.V, o.V])
            self.N = np.vstack([self.N, o.N])
            self.M = np.concatenate([self.M, o.M])
        return self

    def copy(self):
        return Mesh(self.V.copy(), self.N.copy(), self.F.copy(), self.M.copy())

    def moved(self, t=(0, 0, 0), R=None, scale=None):
        V, N = self.V.copy(), self.N.copy()
        if scale is not None:
            V = V * scale
            N = unit(N / np.asarray(scale, float))
        if R is not None:
            V, N = V @ R.T, N @ R.T
        return Mesh(V + np.asarray(t, float), N, self.F.copy(), self.M.copy())

    def mirrored(self):
        s = np.array([-1., 1., 1.])
        return Mesh(self.V * s, self.N * s, self.F[:, ::-1].copy(), self.M.copy())

    def both(self):
        return self.copy().add(self.mirrored())

    def setmat(self, mat):
        self.M[:] = mid(mat)
        return self

    def fmean(self, f):
        return f[self.F].mean(1)

    def clean(self):
        F = self.F
        a, b, c = self.V[F[:, 0]], self.V[F[:, 1]], self.V[F[:, 2]]
        ok = (np.linalg.norm(np.cross(b - a, c - a), axis=1) > 1e-11)
        ok &= (F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 0] != F[:, 2])
        self.F, self.M = F[ok], self.M[ok]
        return self

    def fix_winding(self):
        F = self.F
        g = np.cross(self.V[F[:, 1]] - self.V[F[:, 0]], self.V[F[:, 2]] - self.V[F[:, 0]])
        flip = (g * self.N[F].sum(1)).sum(1) < 0
        F[flip] = F[flip][:, ::-1]
        return self

    def sub(self, fm):
        """Faces fm as a new compact mesh, plus the old vertex ids it uses."""
        vid, inv = np.unique(self.F[fm], return_inverse=True)
        return Mesh(self.V[vid].copy(), self.N[vid].copy(), inv.reshape(-1, 3), self.M[fm].copy()), vid

    def compact(self):
        m, _ = self.sub(np.ones(len(self.F), bool))
        self.V, self.N, self.F, self.M = m.V, m.N, m.F, m.M
        return self

    def renormal(self):
        F = self.F
        g = np.cross(self.V[F[:, 1]] - self.V[F[:, 0]], self.V[F[:, 2]] - self.V[F[:, 0]])
        N = np.zeros_like(self.V)
        for k in range(3):
            np.add.at(N, F[:, k], g)
        self.N = unit(N)
        return self

    def split(self, f, iso=0.):
        """Insert vertices where the per-vertex field crosses iso (all faces kept). Returns the field with new vertices."""
        f = np.asarray(f, float) - iso
        f = np.where(np.abs(f) < 1e-9, 1e-9, f)
        F = self.F
        sg = f[F] > 0
        cnt = sg.sum(1)
        cross = (cnt == 1) | (cnt == 2)
        if not cross.any():
            return f + iso
        Fc, sgc, Mc = F[cross], sg[cross], self.M[cross]
        lone = np.where(cnt[cross] == 1, sgc.argmax(1), (~sgc).argmax(1))
        T = np.take_along_axis(Fc, (lone[:, None] + np.arange(3)) % 3, 1)
        a, b, c = T[:, 0], T[:, 1], T[:, 2]
        n = len(a)
        E = np.concatenate([np.stack([a, b], 1), np.stack([a, c], 1)])
        Es = np.sort(E, 1)
        key = Es[:, 0] * (len(self.V) + 1) + Es[:, 1]
        uk, first, inv = np.unique(key, return_index=True, return_inverse=True)
        i, j = Es[first, 0], Es[first, 1]
        t = (f[i] / (f[i] - f[j]))[:, None]
        base = len(self.V)
        self.V = np.vstack([self.V, self.V[i] + t * (self.V[j] - self.V[i])])
        self.N = np.vstack([self.N, unit(self.N[i] + t * (self.N[j] - self.N[i]))])
        ab, ac = base + inv[:n], base + inv[n:]
        self.F = np.vstack([F[~cross], np.stack([a, ab, ac], 1), np.stack([ab, b, c], 1), np.stack([ab, c, ac], 1)])
        self.M = np.concatenate([self.M[~cross], Mc, Mc, Mc])
        return np.concatenate([f, np.zeros(len(uk))]) + iso

    def _only(self, sel, only):
        if only:
            sel = sel & np.isin(self.M, [mid(o) for o in only])
        return sel

    def region(self, fn, mat, only=None, iso=0.):
        f = self.split(fn(self.V, self.N), iso)
        self.M[self._only(self.fmean(f) > iso, only)] = mid(mat)
        return f

    def drop(self, fn):
        f = self.split(fn(self.V, self.N), 0.)
        keep = self.fmean(f) <= 0
        self.F, self.M = self.F[keep], self.M[keep]

    def groove(self, fn, w=.004, depth=.004, mat="Gap", only=("Paint",), where=None, flat=False):
        """V-groove panel gap along the zero line of fn (flat=True only paints the line)."""
        h = w / 2.
        f = self.split(fn(self.V, self.N), -h)
        f = self.split(f, h)
        if not flat:
            f = self.split(f, 0.)
        sel = self._only(np.abs(self.fmean(f)) < h, only)
        if where is not None:
            sel &= where(self.V[self.F].mean(1), self.N[self.F].mean(1))
        if not flat:
            vs = np.unique(self.F[sel])
            c = vs[np.abs(f[vs]) < h * 1e-3]
            self.V[c] -= self.N[c] * depth
        self.M[sel] = mid(mat)

    def recess(self, fn, depth, dirn, wall=.012, mat="Grille", wall_mat="TrimBlack", only=None):
        """Sink the region fn>0 by depth along dirn (vector or callable(V)), leaving a crisp edge and a wall."""
        f = self.split(fn(self.V, self.N), 0.)
        f = self.split(f, wall)
        sel = self._only(self.fmean(f) > 0, only)
        if not sel.any():
            return
        part, vid = self.sub(sel)
        pf = f[vid]
        self.F, self.M = self.F[~sel], self.M[~sel]
        d = dirn(part.V) if callable(dirn) else np.asarray(dirn, float)
        part.V = part.V + d * (depth * smoothstep(0., wall, pf))[:, None]
        floor = (pf[part.F] >= wall - 1e-7).all(1)
        A, _ = part.sub(floor)
        B, _ = part.sub(~floor)
        A.setmat(mat)
        B.setmat(wall_mat).renormal()
        self.add(A, B)


def grid(P, mat, closed_u=False, closed_v=False, N=None, orient=True):
    P = np.asarray(P, float)
    nu, nv = P.shape[:2]
    if N is None:
        def d(a, ax, closed):
            return np.roll(a, -1, ax) - np.roll(a, 1, ax) if closed else np.gradient(a, axis=ax)
        N = unit(np.cross(d(P, 0, closed_u), d(P, 1, closed_v)))
    V, Nf = P.reshape(-1, 3), np.array(N, float).reshape(-1, 3)
    if orient and ((V - V.mean(0)) * Nf).sum() < 0:
        Nf = -Nf
    idx = np.arange(nu * nv).reshape(nu, nv)
    if closed_u:
        idx = np.vstack([idx, idx[:1]])
    if closed_v:
        idx = np.hstack([idx, idx[:, :1]])
    a, b, c, d_ = idx[:-1, :-1].ravel(), idx[1:, :-1].ravel(), idx[1:, 1:].ravel(), idx[:-1, 1:].ravel()
    m = Mesh(V, Nf, np.vstack([np.stack([a, b, c], 1), np.stack([a, c, d_], 1)]), None)
    m.M = np.full(len(m.F), mid(mat), np.int16)
    return m.clean().fix_winding()


def _fan(ring, nrm, mat):
    k = len(ring)
    V = np.vstack([ring, ring.mean(0)])
    i = np.arange(k)
    m = Mesh(V, np.tile(np.asarray(nrm, float), (k + 1, 1)), np.stack([np.full(k, k), i, (i + 1) % k], 1), None)
    m.M = np.full(k, mid(mat), np.int16)
    return m.clean().fix_winding()


def lathe(prof, mat, n=48, axis="x", a0=0., a1=2 * PI, closed=False, cap=False):
    """Revolve a profile of (axial, radius) points. Repeat a point to get a sharp corner."""
    p = np.asarray(prof, float)
    if closed:
        nxt, prv = np.roll(p, -1, 0) - p, p - np.roll(p, 1, 0)
    else:
        d = np.diff(p, axis=0)
        nxt, prv = np.vstack([d, d[-1:]]), np.vstack([d[:1], d])

    def nrm(d):
        L = np.hypot(d[:, 0], d[:, 1])
        return np.stack([-d[:, 1], d[:, 0]], 1) / np.maximum(L, 1e-12)[:, None] * (L > 1e-9)[:, None]
    nn = unit(nrm(prv) + nrm(nxt))
    full = abs(a1 - a0 - 2 * PI) < 1e-6
    th = np.linspace(a0, a1, n, endpoint=not full)
    c, s = np.cos(th)[None], np.sin(th)[None]
    one = np.ones_like(c)

    def asm(ax, rd):
        A, R1, R2 = ax[:, None] * one, rd[:, None] * c, rd[:, None] * s
        o = {"x": (A, R1, R2), "y": (R1, A, R2), "z": (R1, R2, A)}[axis]
        return np.stack(o, -1)
    P, N = asm(p[:, 0], p[:, 1]), asm(nn[:, 0], nn[:, 1])
    m = grid(P, mat, closed_u=closed, closed_v=full, N=N)
    if cap and not full:
        for j, sg in ((0, -1.), (n - 1, 1.)):
            t = asm(np.zeros(1), np.ones(1))[0]
            tang = {"x": (0, -s[0, j], c[0, j]), "y": (-s[0, j], 0, c[0, j]), "z": (-s[0, j], c[0, j], 0)}[axis]
            m.add(_fan(P[:, j], sg * np.array(tang), mat))
    return m


def tube(path, r, mat, n=10, closed=False, flat=1., up=(0, 0, 1), cap=True):
    p = np.asarray(path, float)
    k = len(p)
    T = unit(np.roll(p, -1, 0) - np.roll(p, 1, 0)) if closed else unit(np.gradient(p, axis=0))
    U = np.cross(np.asarray(up, float), T)
    bad = np.linalg.norm(U, axis=1) < 1e-6
    U[bad] = np.cross([1., 0., 0.], T[bad])
    bad = np.linalg.norm(U, axis=1) < 1e-6
    U[bad] = np.cross([0., 1., 0.], T[bad])
    U = unit(U)
    W = np.cross(T, U)
    r = np.broadcast_to(np.asarray(r, float), (k,))
    th = np.linspace(0, 2 * PI, n, endpoint=False)
    c, s = np.cos(th)[None, :, None], np.sin(th)[None, :, None]
    P = p[:, None] + r[:, None, None] * (c * U[:, None] + flat * s * W[:, None])
    N = unit(c * U[:, None] + s / flat * W[:, None])
    m = grid(P, mat, closed_u=closed, closed_v=True, N=N, orient=False)
    if cap and not closed:
        m.add(_fan(P[0], -T[0], mat), _fan(P[-1], T[-1], mat))
    return m


def blob(c, r, mat, e=2., n=(14, 24), R=None):
    """Superellipsoid mesh with analytic normals."""
    ph = np.linspace(-PI / 2, PI / 2, n[0])[:, None]
    th = np.linspace(0, 2 * PI, n[1], endpoint=False)[None]
    q = 2. / e
    U = np.stack([spow(np.cos(ph), q) * spow(np.cos(th), q), spow(np.cos(ph), q) * spow(np.sin(th), q),
                  spow(np.sin(ph), q) * np.ones_like(th)], -1)
    r = np.asarray(r, float)
    N = unit(spow(U, e - 1.) / r)
    P = U * r
    if R is not None:
        P, N = P @ R.T, N @ R.T
    return grid(P + np.asarray(c, float), mat, closed_v=True, N=N, orient=False)


def sdf_poly(poly, Q, margin=.08):
    """Signed distance to a closed 2D polygon, positive inside, clamped to -margin far outside."""
    a = np.asarray(poly, float)
    b = np.roll(a, -1, 0)
    e = b - a
    ee = np.maximum((e * e).sum(1), 1e-18)
    out = np.full(len(Q), -margin)
    sel = np.all((Q >= a.min(0) - margin) & (Q <= a.max(0) + margin), 1)
    q = Q[sel]
    res = np.empty(len(q))
    ey = np.where(np.abs(e[:, 1]) < 1e-30, 1e-30, e[:, 1])
    for i in range(0, len(q), 16000):
        qq = q[i:i + 16000]
        w = qq[:, None, :] - a[None]
        t = np.clip((w * e[None]).sum(-1) / ee[None], 0, 1)
        d2 = ((w - e[None] * t[..., None]) ** 2).sum(-1).min(1)
        qy = qq[:, 1:2]
        cond = (a[None, :, 1] > qy) != (b[None, :, 1] > qy)
        xint = a[None, :, 0] + (qy - a[None, :, 1]) * e[None, :, 0] / ey[None]
        ins = (cond & (qq[:, 0:1] < xint)).sum(1) % 2 == 1
        res[i:i + 16000] = np.where(ins, 1., -1.) * np.sqrt(d2)
    out[sel] = np.maximum(res, -margin)
    return out


def shell(dist, y0, y1, zc, nr=360, step=.0125, nf=72, mat="Paint", tmax=3., edge=None):
    """Mesh of the implicit surface dist=0 seen from a spine (0, y0..y1, zc); normals from the field gradient."""
    th = np.linspace(0, 2 * PI, nr, endpoint=False)
    ys = np.linspace(y0, y1, max(2, int(round((y1 - y0) / step))))
    ph = np.linspace(0, PI / 2, nf + 1)[1:-1]
    oy = np.concatenate([np.full(len(ph), y0), ys, np.full(len(ph), y1)])
    pp = np.concatenate([-ph[::-1], np.zeros(len(ys)), ph])
    nu = len(oy)
    O = np.zeros((nu, nr, 3))
    O[..., 1] = oy[:, None]
    O[..., 2] = zc
    D = np.stack([np.sin(th)[None] * np.cos(pp)[:, None], np.sin(pp)[:, None] * np.ones((1, nr)),
                  np.cos(th)[None] * np.cos(pp)[:, None]], -1)
    O = np.vstack([O.reshape(-1, 3), [[0, y0, zc], [0, y1, zc]]])
    D = np.vstack([D.reshape(-1, 3), [[0, -1, 0], [0, 1, 0]]])
    P = bisect(dist, O, O + D * tmax)
    N = grad(dist, P)
    idx = np.arange(nu * nr).reshape(nu, nr)
    a, b = idx[:-1].ravel(), np.roll(idx[:-1], -1, 1).ravel()
    c, d = np.roll(idx[1:], -1, 1).ravel(), idx[1:].ravel()
    p0, p1 = nu * nr, nu * nr + 1
    F = np.vstack([np.stack([a, b, c], 1), np.stack([a, c, d], 1),
                   np.stack([np.full(nr, p0), idx[0], np.roll(idx[0], -1)], 1),
                   np.stack([np.full(nr, p1), idx[-1], np.roll(idx[-1], -1)], 1)])
    m = Mesh(P, N, F, None)
    m.M = np.full(len(F), mid(mat), np.int16)
    m.clean().fix_winding()
    return refine(m, dist, edge or 3. * step).fix_winding()
