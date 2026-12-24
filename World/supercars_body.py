"""Feature-line body kernel for the modern supercars (numpy only).

A body is made the way a studio makes it: side, top, front and rear surfaces, each a section through named feature
lines (`pl`: straight segments whose corners have a chosen radius, every line a smooth curve along the car), trimmed
against each other with small radii, then cut by wheel arches and real pockets (`Solid`). `mesh` samples it with
surface nets, puts vertices on every trim edge and refines by curvature, so highlights run clean and edges stay crisp.
Only the half x >= 0 is meshed; the other half is its mirror image.
"""
import numpy as np
import supercars_geo as G
from supercars_geo import Mesh, Guide, smin, smax, mid, unit


def pl(q, xs, ys, rs):
    """Smooth polyline through (xs[k], ys[k]) evaluated at q; rs[k] = corner softness (about a quarter of the
    rounded width). xs, ys, rs may be arrays like q (feature lines that move along the car)."""
    s = [(ys[k + 1] - ys[k]) / (xs[k + 1] - xs[k]) for k in range(len(xs) - 1)]
    v = ys[0] + s[0] * (q - xs[0])
    for k in range(1, len(s)):
        r = rs[k]
        v = v + (s[k] - s[k - 1]) * r * np.logaddexp(0., (q - xs[k]) / r)
    return v


def lines(q, t, ctrl, rs):
    """pl whose points are Guides (or numbers) of t: ctrl = [(xline, yline), ...]."""
    ev = lambda g: g(t) if callable(g) else g
    return pl(q, [ev(a) for a, _ in ctrl], [ev(b) for _, b in ctrl], [ev(r) for r in rs])


def bump(q, c, w):
    """Smooth hump: 1 at c, 0 beyond w."""
    u = np.clip(np.abs(q - c) / w, 0, 1)
    return (1 - u * u) ** 3


class Solid:
    """Ordered trims of an implicit body. Fields take points (n, 3) with x >= 0 and are negative inside."""

    def __init__(self, base):
        self.base, self.ops = base, []

    def cut(self, f, k=.006, mat=None, crease=(0.,)):
        self.ops.append(("cut", f, k, mat, crease, None, None))
        return self

    def add(self, f, k=.006, mat=None, crease=(0.,)):
        self.ops.append(("add", f, k, mat, crease, None, None))
        return self

    def pocket(self, s, depth, k=.006, wall="TrimBlack", floor="TrimBlack", draft=.12, axis=None):
        """Sink the outline s > 0 by depth (number or function of points) below the surface made so far. axis: outward
        direction of the walls (about the surface normal; default: along the view the outline is drawn in)."""
        if axis is not None:
            ax, s0 = unit(np.array(axis, float)), s
            s = lambda P, d: s0(P - ax * np.clip(d, -.3, .1)[:, None])
            s.along = True
        self.ops.append(("pocket", s, k, wall, (0.,), depth, (floor, draft)))
        return self

    @staticmethod
    def _s(f, P, d):
        return f(P, d) if getattr(f, "along", False) else f(P)

    def _step(self, d, op, P):
        kind, f, k, mat, cr, depth, fl = op
        if kind == "add":
            return smin(d, f(P), k), None, None
        if kind == "cut":
            return smax(d, f(P), k), None, None
        D = depth(P) if callable(depth) else depth
        s = self._s(f, P, d) + fl[1] * d
        return smax(d, smin(s, d + D, .008), k), s, d + D

    def __call__(self, P, upto=None):
        P = np.asarray(P, float)
        P = np.stack([np.abs(P[..., 0]), P[..., 1], P[..., 2]], -1)
        sh = P.shape[:-1]
        P = P.reshape(-1, 3)
        d = self.base(P)
        for op in self.ops[:upto]:
            d = self._step(d, op, P)[0]
        return d.reshape(sh)

    def pair(self, i, P):
        """The two surfaces that meet at trim i: (body so far, cutter)."""
        P = np.stack([np.abs(P[:, 0]), P[:, 1], P[:, 2]], 1)
        d, op = self(P, i), self.ops[i]
        if op[0] == "pocket":
            return d, self._s(op[1], P, d) + op[6][1] * d
        return d, op[1](P)

    def fields(self, i, P):
        """(trim field > 0 on the cut face, floor field > 0 on a pocket floor) of op i."""
        P = np.stack([np.abs(P[:, 0]), P[:, 1], P[:, 2]], 1)
        d, op = self(P, i), self.ops[i]
        if op[0] == "pocket":
            D = op[5](P) if callable(op[5]) else op[5]
            s = self._s(op[1], P, d) + op[6][1] * d
            return np.minimum(s - d, D), s - (d + D)
        g = op[1](P) - d
        return (g if op[0] == "cut" else -g), None


def project(dist, P, n=4, h=4e-4):
    """Newton steps onto dist = 0. The gradient is taken twice (first step, end); in between only the distance."""
    def gr(P):
        g = np.empty_like(P)
        for a in range(3):
            e = np.zeros(3)
            e[a] = h
            g[:, a] = (dist(P + e) - dist(P - e)) / (2 * h)
        return g
    P = np.array(P, float)
    if not len(P):
        return P, P.copy()
    g = gr(P)
    for it in range(n):
        d = dist(P)
        st = g * (d / np.maximum((g * g).sum(1), .04))[:, None]
        ln = np.linalg.norm(st, axis=1, keepdims=True)
        P = P - st * np.minimum(1., .03 / np.maximum(ln, 1e-9))
        k = np.abs(d) > 2e-3
        if it < n - 1 and k.any():
            g[k] = gr(P[k])
    return P, unit(gr(P))


def to_edge(m, ids, ab, solid, tol, c=0.):
    """Move vertices onto the crest of the rounded edge where two surfaces meet (a = b = c), if it is nearer than tol."""
    if not len(ids):
        return np.zeros(0, bool)
    P0, h = m.V[ids], 4e-4
    P = P0.copy()
    for _ in range(5):
        a, b = ab(P)
        a, b = a - c, b - c
        J = np.empty((len(P), 2, 3))
        for q in range(3):
            e = np.zeros(3)
            e[q] = h
            a1, b1 = ab(P + e)
            a0, b0 = ab(P - e)
            J[:, 0, q], J[:, 1, q] = (a1 - a0) / (2 * h), (b1 - b0) / (2 * h)
        A = J @ J.transpose(0, 2, 1) + 1e-4 * np.eye(2)
        st = (J.transpose(0, 2, 1) @ np.linalg.solve(A, np.stack([a, b], 1)[..., None]))[..., 0]
        ln = np.linalg.norm(st, axis=1, keepdims=True)
        P -= st * np.minimum(1., .02 / np.maximum(ln, 1e-9))
    P[P0[:, 0] == 0, 0] = 0.
    a, b = ab(P)
    a, b = a - c, b - c
    ok = (np.linalg.norm(P - P0, axis=1) < tol) & (np.abs(a) < 5e-4) & (np.abs(b) < 5e-4) & (np.abs(solid(P)) < .003)
    if ok.any():
        Q, N = P[ok], G.grad(solid, P[ok], 4e-4)
        i = ids[ok]
        m.V[i], m.N[i] = Q, N
        m.keep = np.union1d(getattr(m, "keep", np.zeros(0, int)), i)
    return ok


def nets(dist, lo, hi, h, half=True, coarse=4, band=2.4):
    """Surface-nets mesh of dist = 0 in a box. half: only x >= 0 (dist symmetric), with vertices exactly on x = 0."""
    lo, hi = np.array(lo, float), np.array(hi, float)
    if half:
        lo[0] = -h / 2
    n = (np.ceil((hi - lo) / (h * coarse)).astype(int)) * coarse
    ax = [lo[a] + h * np.arange(n[a] + 1) for a in range(3)]
    ca = [x[::coarse] for x in ax]
    C = np.stack(np.meshgrid(*ca, indexing="ij"), -1)
    dc = dist(C.reshape(-1, 3)).reshape(C.shape[:3])
    near = np.abs(dc) < band * h * coarse
    act = np.zeros([m // coarse for m in n], bool)
    s = dc < 0
    for i in (0, 1):
        for j in (0, 1):
            for k in (0, 1):
                sl = tuple(slice(o, None if o else -1) for o in (i, j, k))
                act |= near[sl] | (s[sl] != s[:-1, :-1, :-1])
    fine = np.repeat(np.repeat(np.repeat(act, coarse, 0), coarse, 1), coarse, 2)
    nodes = np.zeros(n + 1, bool)
    for i in (0, 1):
        for j in (0, 1):
            for k in (0, 1):
                nodes[i:n[0] + i, j:n[1] + j, k:n[2] + k] |= fine
    I = np.argwhere(nodes)
    d = np.full(n + 1, np.nan)
    d[nodes] = np.concatenate([dist(np.stack([ax[a][q[:, a]] for a in range(3)], 1)) for q in np.array_split(I, max(1, len(I) // 200000))])
    d[d == 0] = 1e-9
    acc, cnt = np.zeros([*n, 3]), np.zeros(n, np.int16)
    faces = []
    cid = np.arange(np.prod(n)).reshape(n)
    for a in range(3):
        b, c = (a + 1) % 3, (a + 2) % 3
        s0 = [slice(None)] * 3
        s1 = [slice(None)] * 3
        s0[a], s1[a] = slice(0, -1), slice(1, None)
        d0, d1 = d[tuple(s0)], d[tuple(s1)]
        with np.errstate(invalid="ignore"):
            X = np.argwhere(d0 * d1 < 0)
        v0, v1 = d0[tuple(X.T)], d1[tuple(X.T)]
        p = X.astype(float)
        p[:, a] += v0 / (v0 - v1)
        quad = []
        for ob, oc in ((0, 0), (-1, 0), (-1, -1), (0, -1)):
            q = X.copy()
            q[:, b] += ob
            q[:, c] += oc
            ok = ((q >= 0) & (q < n)).all(1)
            t = tuple(q[ok].T)
            np.add.at(acc, t, p[ok])
            np.add.at(cnt, t, 1)
            quad.append(np.where(ok, cid[tuple(np.clip(q, 0, n - 1).T)], -1))
        Q = np.stack(quad, 1)
        faces.append(Q[(Q >= 0).all(1)])
    Q = np.vstack(faces)
    used, inv = np.unique(Q, return_inverse=True)
    Q = inv.reshape(-1, 4)
    u = np.unravel_index(used, n)
    V = lo + h * acc[u] / cnt[u][:, None]
    P, N = project(dist, V, 5)
    bad = np.linalg.norm(P - V, axis=1) > 1.6 * h
    P[bad] = V[bad]
    if half:
        P[np.abs(V[:, 0]) < 1e-9, 0] = 0.
    d1, d2 = np.linalg.norm(P[Q[:, 0]] - P[Q[:, 2]], axis=1), np.linalg.norm(P[Q[:, 1]] - P[Q[:, 3]], axis=1)
    s = d1 < d2
    F = np.vstack([Q[s][:, [0, 1, 2]], Q[s][:, [0, 2, 3]], Q[~s][:, [0, 1, 3]], Q[~s][:, [1, 2, 3]]])
    m = Mesh(P, N, F, None)
    m.M = np.full(len(F), mid("Paint"), np.int16)
    return m.clean().fix_winding()


def refine(m, dist, deg=20., lmin=.0075, lmax=9., iters=3, h=4e-4):
    """Split edges whose end normals differ by more than deg (down to lmin) or longer than lmax, on the surface."""
    cosd, cosr = np.cos(np.radians(deg)), np.cos(np.radians(2.2 * deg))
    for _ in range(iters):
        F, V = m.F, m.V
        E = np.stack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]], 1)
        ln = np.linalg.norm(V[E[..., 0]] - V[E[..., 1]], axis=2)
        c = (m.N[E[..., 0]] * m.N[E[..., 1]]).sum(2)
        mk = ((c < cosd) & (ln > 2 * lmin)) | (ln > lmax)
        Es = np.sort(E, 2)
        key = Es[..., 0] * (len(V) + 1) + Es[..., 1]
        shown = np.isin(m.M, [mid("Paint"), mid("Carbon")])[:, None]        # ducts and floors need less
        soft = np.unique(key[mk & shown])
        mk &= np.isin(key, soft) | ((c < cosr) & (ln > 3 * lmin))
        if not mk.any():
            break
        uk, inv = np.unique(key[mk], return_inverse=True)
        i0, i1 = uk // (len(V) + 1), uk % (len(V) + 1)
        P0 = (V[i0] + V[i1]) / 2
        P, N = project(dist, P0, 3)
        bad = np.linalg.norm(P - P0, axis=1) > .5 * np.linalg.norm(V[i0] - V[i1], axis=1)
        P[bad], N[bad] = P0[bad], unit(m.N[i0] + m.N[i1])[bad]
        P[(V[i0, 0] == 0) & (V[i1, 0] == 0), 0] = 0.
        mi = np.full(key.shape, -1, np.int64)
        mi[mk] = len(V) + inv
        m.V, m.N = np.vstack([V, P]), np.vstack([m.N, N])
        _retile(m, mk, mi)
    return m


def snap_split(m, f, dist, iso=0., tol=.12):
    """Split along f = iso, first moving vertices that almost lie on the line onto it (no slivers); new vertices are
    put back on the surface."""
    n0 = len(m.V)
    m.split(f(m.V), iso)
    if len(m.V) > n0:
        P, N = project(dist, m.V[n0:], 3)
        ok = np.linalg.norm(P - m.V[n0:], axis=1) < .006
        z = m.V[n0:, 0] == 0
        m.V[n0:][ok], m.N[n0:][ok] = P[ok], N[ok]
        m.V[n0:][z, 0] = 0.
    return m


def trim_edge(m, solid, i, h):
    """Mesh edges exactly along trim i: near vertices slide onto it, crossing edges are split on it."""
    g = solid.fields(i, m.V)[0]
    ab = lambda P: solid.pair(i, P)
    kind, _, k = solid.ops[i][:3]
    c = (.25 if kind == "add" else -.25) * np.log(2.) * k
    near = np.where(np.abs(g) < .45 * h)[0]
    on = to_edge(m, near, ab, solid, .32 * h + abs(c), c)
    g = solid.fields(i, m.V)[0]
    g[near[on]] = 0.
    n0 = len(m.V)
    # vertices on the curve carry 0: only edges with ends on both sides are cut
    F = m.F
    s = np.sign(np.where(np.abs(g) < 1e-9, 0., g))
    lo, hi = s[F].min(1), s[F].max(1)
    if not ((lo < 0) & (hi > 0)).any():
        return
    split0(m, g)
    new = np.arange(n0, len(m.V))
    left = new[~to_edge(m, new, ab, solid, 1.3 * h + abs(c), c)]
    P, N = project(solid, m.V[left], 3)
    ok = np.linalg.norm(P - m.V[left], axis=1) < .5 * h
    P[m.V[left, 0] == 0, 0] = 0.
    m.V[left[ok]], m.N[left[ok]] = P[ok], N[ok]


def split0(m, g):
    """Split every edge whose end values have opposite signs; zero-valued vertices are left alone."""
    F, V = m.F, m.V
    g = np.where(np.abs(g) < 1e-9, 0., g)
    E = np.stack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]], 1)
    mk = g[E[..., 0]] * g[E[..., 1]] < 0
    Es = np.sort(E, 2)
    key = Es[..., 0] * (len(V) + 1) + Es[..., 1]
    uk, inv = np.unique(key[mk], return_inverse=True)
    i0, i1 = uk // (len(V) + 1), uk % (len(V) + 1)
    t = (g[i0] / (g[i0] - g[i1]))[:, None]
    mi = np.full(key.shape, -1, np.int64)
    mi[mk] = len(V) + inv
    m.V, m.N = np.vstack([V, V[i0] + t * (V[i1] - V[i0])]), np.vstack([m.N, unit(m.N[i0] + t * (m.N[i1] - m.N[i0]))])
    _retile(m, mk, mi)


def _retile(m, mk, mi):
    F = m.F
    code = mk[:, 0] + 2 * mk[:, 1] + 4 * mk[:, 2]
    nF, nM = [F[code == 0]], [m.M[code == 0]]
    pat = {1: "a0c 0bc", 2: "ab1 a1c", 4: "ab2 2bc", 3: "0b1 a01 a1c", 6: "1c2 ab1 a12", 5: "a02 0bc 0c2", 7: "a02 0b1 21c 012"}
    for k, tris in pat.items():
        s = code == k
        if s.any():
            src = dict(a=F[s, 0], b=F[s, 1], c=F[s, 2])
            src.update({"0": mi[s, 0], "1": mi[s, 1], "2": mi[s, 2]})
            for t in tris.split():
                nF.append(np.stack([src[ch] for ch in t], 1))
                nM.append(m.M[s])
    m.F, m.M = np.vstack(nF), np.concatenate(nM)


def unfold(m, solid, h, iters=6):
    """Collapse folded or needle triangles left where trims cross; vertices on trim edges stay."""
    for _ in range(iters):
        F, V = m.F, m.V
        gn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
        L = np.stack([np.linalg.norm(V[F[:, a]] - V[F[:, (a + 1) % 3]], axis=1) for a in range(3)], 1)
        c = (unit(gn)[:, None] * m.N[F]).sum(2)
        area = np.linalg.norm(gn, axis=1) / np.maximum(L.max(1) ** 2, 1e-12)
        bad = np.where(((c.max(1) < .45) | (area < .03)) & (L.min(1) < .75 * h))[0]
        if not len(bad):
            break
        k = L[bad].argmin(1)
        a, b = F[bad, k], F[bad, (k + 1) % 3]
        kept = np.zeros(len(V), int)
        kept[getattr(m, "keep", np.zeros(0, int))] = 1
        kept[V[:, 0] == 0] += 2
        sw = kept[a] > kept[b]
        a, b = np.where(sw, b, a), np.where(sw, a, b)      # a moves onto b
        ok = ~((kept[a] == 3) | ((kept[a] >= 2) & (kept[b] < 2)))
        a, b = a[ok], b[ok]
        o = L[bad][ok].min(1).argsort()
        a, b = a[o], b[o]
        used = np.zeros(len(V), bool)
        to = np.arange(len(V))
        for x, y in zip(a.tolist(), b.tolist()):
            if not used[x] and not used[y] and x != y:
                used[x] = used[y] = True
                to[x] = y
        m.F = to[F]
        q = (m.F[:, 0] != m.F[:, 1]) & (m.F[:, 1] != m.F[:, 2]) & (m.F[:, 0] != m.F[:, 2])
        m.F, m.M = m.F[q], m.M[q]
    return m


def mesh(solid, lo, hi, h=.0125, lod=0, extra=()):
    """Half mesh of a Solid with materials. extra: more fields whose zero lines must be mesh edges."""
    m = nets(solid, lo, hi, h)
    if lod == 0:
        for i, op in enumerate(solid.ops):
            trim_edge(m, solid, i, h)
            unfold(m, solid, h, 3)
        for f in extra:
            snap_split(m, f, solid)
        unfold(m, solid, h)
    for i, op in enumerate(solid.ops):
        if not op[3]:
            continue
        if lod:
            m.split(solid.fields(i, m.V)[0], .0005)
        C = m.V[m.F].mean(1)
        g, fl = solid.fields(i, C)
        sel = g > .0012
        m.M[sel] = mid(op[3])
        if op[0] == "pocket" and op[6][0] != op[3]:
            m.M[sel & (fl > 0)] = mid(op[6][0])
    if lod == 0:
        refine(m, solid)
        unfold(m, solid, h, 2)
        m.fix_winding()
    return m


def defects(m, solid):
    """Numbers that should be near zero: vertices off the surface, folded triangles."""
    F = m.F
    g = unit(np.cross(m.V[F[:, 1]] - m.V[F[:, 0]], m.V[F[:, 2]] - m.V[F[:, 0]]))
    c = (g * unit(m.N[F].sum(1))).sum(1)
    off = np.abs(solid(m.V))
    return dict(tris=len(F), off=int((off > 1.5e-3).sum()), folded=int((c < .3).sum()), where=m.V[F[c < .3]].mean(1).round(2)[::max(1, int((c < .3).sum()) // 12)].tolist())
