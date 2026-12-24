"""Surface kernel for the P992 body (w01): subdivision, crease displacement, curve trimming with
rolled panel edges. Pure numpy. Triangle meshes carry analytic-quality normals so trims never disturb shading."""
import numpy as np


def nrm(a):
    return a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-12)


def smooth01(t):
    t = np.clip(t, 0, 1)
    return t * t * t * (t * (6 * t - 15) + 10)


# ---------------------------------------------------------------- subdivision
def _acc(idx, val, n):
    return np.stack([np.bincount(idx, val[:, c], n) for c in range(3)], 1)


def catmull_clark(V, F):
    nv, nf = len(V), len(F)
    e = np.stack([F, np.roll(F, -1, 1)], -1).reshape(-1, 2)
    es = np.sort(e, 1)
    key = es[:, 0].astype(np.int64) * nv + es[:, 1]
    uk, inv, cnt = np.unique(key, return_inverse=True, return_counts=True)
    inv = inv.ravel()
    ue = np.stack([uk // nv, uk % nv], 1)
    ne = len(ue)
    fp = V[F].mean(1)
    mid = V[ue].mean(1)
    b = cnt == 1
    fs = _acc(inv, np.repeat(fp, 4, 0), ne)
    ep = np.where(b[:, None], mid, .5 * mid + .25 * fs)
    val = np.bincount(ue.ravel(), minlength=nv).astype(float)[:, None]
    fc = np.bincount(F.ravel(), minlength=nv).astype(float)[:, None]
    Q = _acc(F.ravel(), np.repeat(fp, 4, 0), nv) / fc
    R = _acc(ue.ravel(), np.repeat(mid, 2, 0), nv) / val
    P = Q / val + 2 * R / val + (val - 3) / val * V
    be = ue[b]
    bv = np.zeros(nv, bool); bv[be.ravel()] = True
    nb = _acc(be.ravel(), V[be[:, ::-1].ravel()], nv)
    P[bv] = .75 * V[bv] + .125 * nb[bv]
    ei = inv.reshape(nf, 4) + nv
    c = np.arange(nf) + nv + ne
    nF = np.stack([np.stack([F[:, k], ei[:, k], c, ei[:, k - 1]], 1) for k in range(4)], 1).reshape(-1, 4)
    return np.vstack([P, ep, fp]), nF


def quad_normals(V, F):
    n = np.cross(V[F[:, 2]] - V[F[:, 0]], V[F[:, 3]] - V[F[:, 1]])
    return nrm(sum(_acc(F[:, k], n, len(V)) for k in range(4)))


def base_surface(verts, quads, levels):
    """Subdivide the mirrored cage, return the right half as triangles with normals."""
    V = np.asarray(verts, float); F = np.asarray(quads)
    n = len(V); cen = np.abs(V[:, 0]) < 1e-3
    V[cen, 0] = 0
    mp = np.arange(n); mp[~cen] = n + np.arange((~cen).sum())
    VV = np.vstack([V, V[~cen] * [-1, 1, 1]]); FF = np.vstack([F, mp[F][:, ::-1]])
    for _ in range(levels):
        VV, FF = catmull_clark(VV, FF)
    N = quad_normals(VV, FF)
    keep = VV[FF][:, :, 0].min(1) > -1e-9
    FF = FF[keep]
    used, inv = np.unique(FF, return_inverse=True)
    F2 = inv.reshape(-1, 4); V2 = VV[used]; N2 = N[used]
    c = np.abs(V2[:, 0]) < 1e-7
    V2[c, 0] = 0; N2[c, 0] = 0
    return Mesh(V2, nrm(N2), np.vstack([F2[:, [0, 1, 2]], F2[:, [0, 2, 3]]]))


# ---------------------------------------------------------------- smoothing spline
def bspline(x, k0, h, n, der=0):
    """uniform cubic B-spline basis (or a derivative) as a dense matrix"""
    t = (np.asarray(x) - k0) / h; i = np.clip(np.floor(t).astype(int), 0, n - 4); u = t - i; o = 0 * u + 1
    P = {0: [(1 - u) ** 3 / 6, (3 * u ** 3 - 6 * u * u + 4) / 6, (-3 * u ** 3 + 3 * u * u + 3 * u + 1) / 6, u ** 3 / 6],
         1: [-(1 - u) ** 2 / 2, (3 * u * u - 4 * u) / 2, (-3 * u * u + 2 * u + 1) / 2, u * u / 2],
         2: [1 - u, 3 * u - 2, 1 - 3 * u, u], 3: [-o, 3 * o, -3 * o, o]}[der]
    A = np.zeros((len(u), n)); r = np.arange(len(u))
    for k in range(4):
        A[r, i + k] = P[k] / h ** der
    return A


def side_sheet(M, box, Ly, Lz, weight):
    """Flank as one smoothing spline x = f(y, z) that minimises the change of curvature: waves shorter than about Ly along the
    car and Lz up it disappear. weight(V, N) says how firmly the sheet holds to the present surface."""
    y0, y1, z0, z1 = box; hy, hz = .05, .035; ny, nz = int(round((y1 - y0) / hy)) + 3, int(np.ceil((z1 - z0) / hz)) + 3
    V, F = M.V, M.F; y, z = V[:, 1], V[:, 2]
    w = weight(V, M.N) * smooth01((M.N[:, 0] - .25) / .3) * ((y > y0) & (y < y1) & (z > z0) & (z < z1) & (V[:, 0] > .45))
    f = .5 * np.linalg.norm(np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]), axis=1)
    w = w * sum(np.bincount(F[:, c], f / 3, len(V)) for c in range(3)); k = w > 1e-9
    A = (bspline(y[k], y0, hy, ny)[:, :, None] * bspline(z[k], z0, hz, nz)[:, None, :]).reshape(k.sum(), -1)
    H = A.T @ (A * w[k][:, None]); b = A.T @ (w[k] * V[k, 0])

    def gram(a0, a1, h, n):
        q = np.arange(a0, a1, h / 4) + h / 8
        return [(lambda B: B.T @ B * h / 4)(bspline(q, a0, h, n, d)) for d in range(4)]
    G, K = gram(y0, y1, hy, ny), gram(z0, z1, hz, nz); a, c = (Ly / 2 / np.pi) ** 2, (Lz / 2 / np.pi) ** 2
    H += a ** 3 * np.kron(G[3], K[0]) + 3 * a * a * c * np.kron(G[2], K[1]) + 3 * a * c * c * np.kron(G[1], K[2]) + c ** 3 * np.kron(G[0], K[3])
    C = np.linalg.solve(H + 1e-10 * np.eye(ny * nz), b).reshape(ny, nz)
    return C


def sheet_eval(C, box, y, z):
    """x = f(y, z) of the coefficients returned by side_sheet for the same box"""
    y0, y1, z0, z1 = box; C = np.asarray(C)
    B, D = bspline(np.clip(y, y0, y1 - 1e-6), y0, .05, C.shape[0]), bspline(np.clip(z, z0, z1 - 1e-6), z0, .035, C.shape[1])
    return np.sum((B @ C) * D, 1)


# ---------------------------------------------------------------- curves
def resample(P, step, closed=False):
    P = np.asarray(P, float)
    if closed:
        P = np.vstack([P, P[:1]])
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
    n = max(int(round(s[-1] / step)), 2)
    t = np.linspace(0, s[-1], n + 1)
    Q = np.stack([np.interp(t, s, P[:, i]) for i in range(3)], 1)
    return Q[:-1] if closed else Q


def fillet(P, r, closed=False, ang=22):
    P = np.asarray(P, float); out = []; n = len(P)
    for i in range(n):
        if not closed and i in (0, n - 1):
            out.append(P[i]); continue
        a, b, c = P[i - 1], P[i], P[(i + 1) % n]
        u, v = a - b, c - b; lu, lv = np.linalg.norm(u), np.linalg.norm(v)
        if lu < 1e-9 or lv < 1e-9:
            continue
        if np.degrees(np.arccos(np.clip(-(u @ v) / (lu * lv), -1, 1))) < ang:
            out.append(b); continue
        d = min(r, lu * .49, lv * .49); p0, p1 = b + u / lu * d, b + v / lv * d
        for t in np.linspace(0, 1, 9):
            out.append((1 - t) ** 2 * p0 + 2 * t * (1 - t) * b + t * t * p1)
    return np.array(out)


def relax(P, it, closed=False):
    P = np.array(P, float)
    for _ in range(it):
        if closed:
            P = .5 * P + .25 * (np.roll(P, 1, 0) + np.roll(P, -1, 0))
        else:
            P[1:-1] = .5 * P[1:-1] + .25 * (P[:-2] + P[2:])
    return P


def closest(P, N, C, closed=False, margin=.05):
    """signed in-surface distance to polyline C. returns phi (nan if beyond margin), end flag, offset vector."""
    C = np.asarray(C, float)
    A = C; B = np.roll(C, -1, 0) if closed else C[1:]
    if not closed:
        A = C[:-1]
    n = len(P); phi = np.full(n, np.nan); end = np.zeros(n, bool); off = np.zeros((n, 3))
    lo, hi = C.min(0) - margin, C.max(0) + margin
    ids = np.where(np.all((P > lo) & (P < hi), 1))[0]
    T = nrm(B - A); L = np.linalg.norm(B - A, axis=1)
    # averaged tangents at the curve vertices give a consistent sign at corners
    Tv = np.zeros_like(C)
    if closed:
        Tv = nrm(T + np.roll(T, 1, 0))
    else:
        Tv[0], Tv[-1] = T[0], T[-1]; Tv[1:-1] = nrm(T[1:] + T[:-1])
    for k in range(0, len(ids), 4000):
        i = ids[k:k + 4000]; p = P[i]
        d = p[:, None] - A[None]
        s = np.clip(np.einsum('ijk,jk->ij', d, T), 0, L)
        q = A[None] + s[..., None] * T[None]
        D = np.linalg.norm(p[:, None] - q, axis=2)
        j = D.argmin(1); r = np.arange(len(i))
        dm = D[r, j]; ok = dm < margin
        ss = s[r, j]; w = p - q[r, j]
        t = T[j].copy()
        at0 = ss <= 1e-9; at1 = ss >= L[j] - 1e-9
        j1 = (j + 1) % len(C)
        t[at0] = Tv[j[at0]]; t[at1] = Tv[j1[at1]]
        Ni = N[i]
        wt = w - np.sum(w * Ni, 1)[:, None] * Ni
        sg = np.sum(wt * np.cross(t, Ni), 1)
        f = np.where(sg >= 0, 1., -1.) * np.linalg.norm(wt, axis=1)
        e = np.zeros(len(i), bool)
        if not closed:
            e = ((j == 0) & at0) | ((j == len(T) - 1) & at1)
        phi[i[ok]] = f[ok]; end[i[ok]] = e[ok]; off[i[ok]] = wt[ok]
    return phi, end, off


# ---------------------------------------------------------------- mesh
class Mesh:
    def __init__(s, V, N, F):
        s.V, s.N, s.F = V, N, F

    def copy(s):
        return Mesh(s.V.copy(), s.N.copy(), s.F.copy())

    def edges(s):
        e = np.stack([s.F, np.roll(s.F, -1, 1)], -1).reshape(-1, 2); es = np.sort(e, 1)
        k = es[:, 0].astype(np.int64) * len(s.V) + es[:, 1]
        u, first, inv, cnt = np.unique(k, return_index=True, return_inverse=True, return_counts=True)
        return e, es[first], inv.ravel(), cnt

    def compact(s, keep):
        F = s.F[keep]; used, inv = np.unique(F, return_inverse=True)
        return Mesh(s.V[used], s.N[used], inv.reshape(-1, 3))

    def refine(s, fn, h, it=4):
        """red-green split of edges longer than h where fn(points)->bool"""
        for _ in range(it):
            e, ue, inv, cnt = s.edges()
            m = .5 * (s.V[ue[:, 0]] + s.V[ue[:, 1]])
            L = np.linalg.norm(s.V[ue[:, 0]] - s.V[ue[:, 1]], axis=1)
            mark = L > h
            mark[mark] = fn(m[mark])
            if not mark.any():
                return s
            s._split_edges(ue, inv, mark, np.full(len(ue), .5))
        return s

    def _split_edges(s, ue, inv, mark, t):
        nid = np.full(len(ue), -1); nid[mark] = len(s.V) + np.arange(mark.sum())
        a, b = ue[mark].T; tt = t[mark][:, None]
        # quadratic (PN) correction keeps inserted points on the curved surface
        pa, pb, na, nb = s.V[a], s.V[b], s.N[a], s.N[b]
        d = pb - pa
        lin = pa + tt * d
        ca = np.sum(d * na, 1)[:, None]; cb = np.sum(-d * nb, 1)[:, None]
        bulge = -(ca * na + cb * nb) * .5 * tt * (1 - tt)
        bl = np.linalg.norm(bulge, axis=1, keepdims=True); lim = .02 * np.linalg.norm(d, axis=1, keepdims=True)
        bulge *= np.minimum(1, lim / np.maximum(bl, 1e-12))
        n = nrm((1 - tt) * na + tt * nb)
        p = lin + bulge
        cx = (np.abs(pa[:, 0]) < 1e-9) & (np.abs(pb[:, 0]) < 1e-9); p[cx, 0] = 0; n[cx, 0] = 0
        s.V = np.vstack([s.V, p]); s.N = np.vstack([s.N, nrm(n)])
        M = nid[inv].reshape(-1, 3); F = s.F
        c = (M >= 0).sum(1); out = [F[c == 0]]
        for r in range(3):
            f = np.roll(F, -r, 1); m = np.roll(M, -r, 1)
            q = (c == 1) & (m[:, 0] >= 0)
            f1, m1 = f[q], m[q]
            out += [np.stack([f1[:, 0], m1[:, 0], f1[:, 2]], 1), np.stack([m1[:, 0], f1[:, 1], f1[:, 2]], 1)]
            q = (c == 2) & (m[:, 2] < 0)
            f1, m1 = f[q], m[q]
            out += [np.stack([m1[:, 0], f1[:, 1], m1[:, 1]], 1), np.stack([f1[:, 0], m1[:, 0], m1[:, 1]], 1), np.stack([f1[:, 0], m1[:, 1], f1[:, 2]], 1)]
        f, m = F[c == 3], M[c == 3]
        out += [np.stack([f[:, 0], m[:, 0], m[:, 2]], 1), np.stack([m[:, 0], f[:, 1], m[:, 1]], 1), np.stack([m[:, 2], m[:, 1], f[:, 2]], 1), m]
        s.F = np.vstack(out)

    def split(s, phi_fn, snap=3e-4):
        """insert the zero set of phi_fn into the mesh. phi_fn(V,N)->(phi, valid, off)"""
        phi, ok, off = phi_fn(s.V, s.N)
        near = ok & (np.abs(phi) < snap)
        near &= np.abs(s.V[:, 0]) > 1e-9
        s.V[near] -= off[near]; phi = phi.copy(); phi[near] = 0
        sg = np.sign(phi)
        e, ue, inv, cnt = s.edges()
        a, b = ue.T
        mark = ok[a] & ok[b] & (sg[a] * sg[b] < 0)
        pa, pb = np.where(ok[a], phi[a], 0), np.where(ok[b], phi[b], 0)
        with np.errstate(all='ignore'):
            t = np.where(mark, pa / (pa - pb), .5)
        n0 = len(s.V)
        s._split_edges(ue, inv, mark, np.clip(t, .001, .999))
        return n0

    def gap(s, C, w, closed=False, margin=.045):
        """remove a band of half-width w around curve C."""
        def f0(V, N):
            p, e, o = closest(V, N, C, closed, margin); return p, ~np.isnan(p) & ~e, o
        s.split(f0)

        def f1(V, N):
            p, e, o = closest(V, N, C, closed, margin); d = np.abs(p) - w
            with np.errstate(all='ignore'):
                oo = o * (d / np.maximum(np.abs(p), 1e-9))[:, None]
            return d, ~np.isnan(p), oo
        s.split(f1, snap=2.5e-4)
        cen = s.V[s.F].mean(1)
        p, e, o = closest(cen, nrm(s.N[s.F].sum(1)), C, closed, margin)
        q = np.nan_to_num(np.abs(p), nan=9.) < w
        for a, b in ((0, 1), (1, 2), (2, 0)):
            p, e, o = closest(.5 * (s.V[s.F[:, a]] + s.V[s.F[:, b]]), nrm(s.N[s.F[:, a]] + s.N[s.F[:, b]]), C, closed, margin)
            q |= np.nan_to_num(np.abs(p), nan=9.) < w - 4e-4
        # guard: a kept triangle must not contain band vertices
        s.F = s.F[~q]
        return s

    def components(s):
        n = len(s.V); lab = np.arange(n); e = np.vstack([s.F[:, [0, 1]], s.F[:, [1, 2]]])
        while True:
            m = np.minimum(lab[e[:, 0]], lab[e[:, 1]]); new = lab.copy()
            np.minimum.at(new, e[:, 0], m); np.minimum.at(new, e[:, 1], m)
            new = new[new]
            if (new == lab).all():
                return lab
            lab = new

    def pick(s, seeds):
        """split into named components using nearest-triangle seeds."""
        lab = s.components(); cen = s.V[s.F].mean(1); out = {}
        fl = lab[s.F[:, 0]]
        for k, p in seeds.items():
            i = np.argmin(np.sum((cen - np.asarray(p)) ** 2, 1)); out[k] = (fl[i], s.compact(fl == fl[i]))
        ids = {}
        for k, (l, m) in out.items():
            ids.setdefault(l, []).append(k)
        s.merged = [v for v in ids.values() if len(v) > 1]
        done = set(ids)
        rest = [(int((fl == l).sum()), cen[fl == l].mean(0).round(3).tolist()) for l in np.unique(fl) if l not in done]
        s.rest = sorted(rest, reverse=True)
        return {k: m for k, (l, m) in out.items()}

    def displace(s, fn, h=2e-4):
        """V += fn(V)[...,None]*dir ; normals follow from finite differences. fn(V,N)->vector displacement"""
        N = s.N; ref = np.where(np.abs(N[:, 2:3]) < .8, [[0, 0, 1.]], [[0, 1., 0]])
        t1 = nrm(np.cross(ref, N)); t2 = np.cross(N, t1)
        D = fn(s.V, N)
        act = np.zeros(len(D), bool)
        d1 = (fn(s.V + h * t1, N) - fn(s.V - h * t1, N)) / (2 * h); d2 = (fn(s.V + h * t2, N) - fn(s.V - h * t2, N)) / (2 * h)
        act = (np.abs(D).max(1) + np.abs(d1).max(1) + np.abs(d2).max(1)) > 0
        n = nrm(np.cross(t1 + d1, t2 + d2))
        c = np.abs(s.V[:, 0]) < 1e-9
        s.V = s.V + D; s.N[act] = n[act]
        s.V[c, 0] = 0; s.N[c, 0] = 0; s.N = nrm(s.N)

    def fair(s, weight, sigma=.08, limit=.004):
        """Moving least-squares fairing: each point moves along its normal onto a local cubic fitted over a few sigma, and takes
        that cubic's normal. Removes highlight swirl shorter than about 3 sigma; the shift is softly limited."""
        w = weight(s.V); ids = np.where(w > 1e-3)[0]; V, N = s.V, s.N; r = 2.6 * sigma
        W2, W3 = np.vstack([V, V[V[:, 0] > 1e-7] * [-1, 1, 1]]), np.vstack([N, N[V[:, 0] > 1e-7] * [-1, 1, 1]])
        nV, nN = V.copy(), N.copy(); key = np.floor(V[ids] / .12).astype(int)
        ids = ids[np.lexsort(key.T)]; key = np.floor(V[ids] / .12).astype(int)
        cuts = np.r_[0, np.where(np.any(np.diff(key, axis=0), 1))[0] + 1, len(ids)]
        for a, b in zip(cuts[:-1], cuts[1:]):
            i = ids[a:b]; near = np.all((W2 > V[i].min(0) - r) & (W2 < V[i].max(0) + r), 1); Q, QN = W2[near], W3[near]
            for j in i:
                d = Q - V[j]; n = N[j]; e2 = np.sum(d * d, 1); k = (e2 < r * r) & (QN @ n > .35)
                if k.sum() < 30:
                    continue
                d = d[k]; t1 = nrm(np.cross([0, 0, 1.] if abs(n[2]) < .8 else [0, 1., 0], n)); t2 = np.cross(n, t1)
                u, v, h = d @ t1 / sigma, d @ t2 / sigma, d @ n; g = np.exp(-.25 * e2[k] / sigma ** 2)
                A = np.stack([1 + 0 * u, u, v, u * u, u * v, v * v, u ** 3, u * u * v, u * v * v, v ** 3], 1) * g[:, None]
                c = np.linalg.solve(A.T @ A + 1e-9 * np.eye(10), A.T @ (h * g))
                nV[j] = V[j] + n * limit * np.tanh(c[0] / limit) * w[j]
                m = nrm(n - (c[1] * t1 + c[2] * t2) / sigma); nN[j] = nrm(N[j] * (1 - w[j]) + m * w[j])
        s.V, s.N = nV, nN; z = np.abs(V[:, 0]) < 1e-7; s.V[z, 0] = 0; s.N[z, 0] = 0; s.N = nrm(s.N)
        return s

    # ------------------------------------------------------------ edges
    def loops(s, seam=None):
        e, ue, inv, cnt = s.edges()
        b = e[cnt[inv] == 1]
        cen = (np.abs(s.V[b[:, 0], 0]) < 1e-7) & (np.abs(s.V[b[:, 1], 0]) < 1e-7)
        if seam is not None:
            cen |= (np.abs(s.V[b[:, 0], 0] - seam) < 1e-5) & (np.abs(s.V[b[:, 1], 0] - seam) < 1e-5)
        b = b[~cen]; nx = {}
        for a, c in b:
            nx.setdefault(int(a), []).append(int(c))
        ends = set(int(x) for x in b[:, 1]); starts = [a for a in nx if a not in ends]
        out = []
        def walk(a):
            L = [a]
            while nx.get(L[-1]):
                q = nx[L[-1]].pop()
                if q == L[0]:
                    return L, True
                L.append(q)
            return L, False
        for a in starts:
            out.append(walk(a))
        for a in list(nx):
            while nx[a]:
                out.append(walk(a))
        return out

    def lip(s, r=.0012, depth=.010, steps=4, back=0., flare=0., only=None, seam=None):
        """rolled edge plus return flange round every boundary loop."""
        nV, nN, nF = [s.V], [s.N], [s.F]; base = len(s.V)
        for L, closed in s.loops(seam):
            if len(L) < 3:
                continue
            i = np.array(L); P = s.V[i]; N = s.N[i]
            if only is not None and not only(P.mean(0)):
                continue
            # merge very short steps for direction estimates
            if closed:
                T = np.roll(P, -1, 0) - np.roll(P, 1, 0)
            else:
                T = np.empty_like(P); T[1:-1] = P[2:] - P[:-2]; T[0] = P[1] - P[0]; T[-1] = P[-1] - P[-2]
            o = nrm(np.cross(T, N))
            seg = np.linalg.norm(np.diff(np.vstack([P, P[:1]]), axis=0), axis=1)
            for _ in range(3):
                if closed:
                    o = nrm(o + .5 * (np.roll(o, 1, 0) + np.roll(o, -1, 0)))
                else:
                    q = o.copy(); q[1:-1] = nrm(o[1:-1] + .5 * (o[:-2] + o[2:])); o = q
            o = nrm(o - np.sum(o * N, 1)[:, None] * N)
            cx = np.abs(P[:, 0]) < 1e-7
            if seam is not None:
                cx |= np.abs(P[:, 0] - seam) < 1e-5
            o[cx, 0] = 0; o = nrm(o)
            rows = []
            for k in range(1, steps + 1):
                a = .5 * np.pi * k / steps
                rows.append((P + o * r * np.sin(a) - N * r * (1 - np.cos(a)), nrm(N * np.cos(a) + o * np.sin(a))))
            pe = P + o * r - N * r
            rows.append((pe - N * depth + o * flare, nrm(o + N * flare / max(depth, 1e-6))))
            if back:
                q = pe - N * depth + o * flare
                rows.append((q, -N)); rows.append((q - o * back, -N))
            prev = i; n = len(i)
            for kk, (p, nn) in enumerate(rows):
                cur = base + np.arange(n); nV.append(p); nN.append(nn); base += n
                if not (back and kk == steps + 1):
                    a = np.arange(n if closed else n - 1); b = (a + 1) % n
                    nF += [np.stack([prev[a], cur[a], cur[b]], 1), np.stack([prev[a], cur[b], prev[b]], 1)]
                prev = cur
        return Mesh(np.vstack(nV), np.vstack(nN), np.vstack(nF))

    def offset(s, d):
        m = s.copy(); m.V = m.V + m.N * d
        c = np.abs(s.V[:, 0]) < 1e-7; m.V[c, 0] = 0
        return m

    def mirrored(s, weld=True):
        c = np.abs(s.V[:, 0]) < 1e-7; n = len(s.V)
        mp = np.arange(n) + n
        if weld:
            mp = np.where(c, np.arange(n), np.cumsum(~c) - 1 + n)
            V2, N2 = s.V[~c] * [-1, 1, 1], s.N[~c] * [-1, 1, 1]
        else:
            V2, N2 = s.V * [-1, 1, 1], s.N * [-1, 1, 1]
        return Mesh(np.vstack([s.V, V2]), np.vstack([s.N, N2]), np.vstack([s.F, mp[s.F][:, ::-1]]))

    def left(s):
        return Mesh(s.V * [-1, 1, 1], s.N * [-1, 1, 1], s.F[:, ::-1])


def join(ms):
    k = 0; V = []; N = []; F = []
    for m in ms:
        V.append(m.V); N.append(m.N); F.append(m.F + k); k += len(m.V)
    return Mesh(np.vstack(V), np.vstack(N), np.vstack(F))


def grid(P, closed_u=False, closed_v=False, flip=False):
    """smooth quad grid P[u,v,3] -> Mesh"""
    P = np.asarray(P, float); nu, nv = P.shape[:2]
    du = np.gradient(P, axis=0) if not closed_u else np.roll(P, -1, 0) - np.roll(P, 1, 0)
    dv = np.gradient(P, axis=1) if not closed_v else np.roll(P, -1, 1) - np.roll(P, 1, 1)
    N = nrm(np.cross(du, dv))
    a, b = np.meshgrid(np.arange(nu if closed_u else nu - 1), np.arange(nv if closed_v else nv - 1), indexing='ij')
    a, b = a.ravel(), b.ravel(); a1, b1 = (a + 1) % nu, (b + 1) % nv
    q = lambda x, y: x * nv + y
    F = np.vstack([np.stack([q(a, b), q(a1, b), q(a1, b1)], 1), np.stack([q(a, b), q(a1, b1), q(a, b1)], 1)])
    if flip:
        N = -N; F = F[:, ::-1]
    return Mesh(P.reshape(-1, 3), N.reshape(-1, 3), F)
