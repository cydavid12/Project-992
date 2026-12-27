"""Shading normals for surfaces that mirror. The reduced car keeps its shape within half a millimetre, but its normals were those of whichever corner survived, up to a degree off, and between corners
they run straight across triangles centimetres long. A mirrored horizon or house edge moves by centimetres for a tenth of a degree, so it broke into splinters at every triangle edge (zebra picture: zebra.py).
refine() asks the finished car itself: every corner gets the normal of the nearest place on it, and an edge whose middle would still lean visibly wrong is halved. New points lie on the old
edges and take their texture coordinates from them, so nothing has to be baked again."""
import json, os
import numpy as np
from scipy.spatial import cKDTree
from mesh import klass


class Truth:
    """The finished car's surface of one class in one rig node: normal at the nearest place that faces the same way."""
    def __init__(self, d, node, cls, near=16):
        J = json.load(open(os.path.join(d, "raw.json"))); Z = np.load(os.path.join(d, "raw.npz")); k = node + "|"; ok = np.array([klass(m) == cls for m in J["materials"]])[Z[k + "M"]]
        self.A = Z[k + "V"][Z[k + "T"][ok]].astype(np.float32); self.N = Z[k + "N"][ok]; self.M = Z[k + "M"][ok]; self.near = near
        self.tree = cKDTree(self.A.mean(1)); self.size = np.linalg.norm(self.A - self.A.mean(1)[:, None], axis=2).max(1)

    def __call__(self, P, N, turn=30.0, close=.003):
        """Normals at P; where nothing within `close` metres looks the way of N (creases, cut edges), N stays."""
        out = N.copy(); lim = np.cos(np.radians(turn))
        for s in range(0, len(P), 20000):
            p, n = P[s:s + 20000], N[s:s + 20000]; _, j = self.tree.query(p, k=self.near, workers=-1); A = self.A[j].astype(float); a, b, c = A[:, :, 0], A[:, :, 1], A[:, :, 2]; q = p[:, None]
            w = _bary(q, a, b, c); at = (w[..., None] * A).sum(2); m = (w[..., None] * self.N[j]).sum(2); m /= np.maximum(np.linalg.norm(m, axis=2), 1e-9)[..., None]
            e = np.linalg.norm(at - q, axis=2) + 1.0 * ((m * n[:, None]).sum(2) < lim); i = e.argmin(1); r = np.arange(len(p)); good = e[r, i] < close; out[s:s + 20000][good] = m[r, i][good]
        return out


def _bary(p, a, b, c):
    """Weights of the nearest point of triangle abc (Ericson, closest point on a triangle), all at once."""
    ab, ac, ap = b - a, c - a, p - a; dot = lambda x, y: (x * y).sum(-1)
    d1, d2 = dot(ab, ap), dot(ac, ap); bp = p - b; d3, d4 = dot(ab, bp), dot(ac, bp); cp = p - c; d5, d6 = dot(ab, cp), dot(ac, cp)
    vc, vb, va = d1 * d4 - d3 * d2, d5 * d2 - d1 * d6, d3 * d6 - d5 * d4; s = np.where(np.abs(va + vb + vc) < 1e-18, 1e-18, va + vb + vc); div = lambda x, y: x / np.where(np.abs(y) < 1e-18, 1e-18, y)
    v, w = vb / s, vc / s; u = 1 - v - w
    def put(m, x, y, z):
        nonlocal u, v, w
        u, v, w = np.where(m, x, u), np.where(m, y, v), np.where(m, z, w)
    t = div(d4 - d3, (d4 - d3) + (d5 - d6)); put((va <= 0) & (d4 - d3 >= 0) & (d5 - d6 >= 0), 0, 1 - t, t)
    t = div(d2, d2 - d6); put((vb <= 0) & (d2 >= 0) & (d6 <= 0), 1 - t, 0, t)
    t = div(d1, d1 - d3); put((vc <= 0) & (d1 >= 0) & (d3 <= 0), 1 - t, t, 0)
    put((d6 >= 0) & (d5 <= d6), 0, 0, 1); put((d3 >= 0) & (d4 <= d3), 0, 1, 0); put((d1 <= 0) & (d2 <= 0), 1, 0, 0)
    return np.stack([u, v, w], -1)


def refine(P, N, I, M, U, truth, tol=.15, shift=.005, short=.005, rounds=5, where=None, turn=30.0, close=.003):
    """Same surface, true normals, more corners where the normal bends: where a mirrored edge would stand more than `shift` metres beside its place (in a tight bend even two degrees do not move it a millimetre).
    where(P, N): which points deserve it (None: all)."""
    P, N, U, I = P.astype(float), N.astype(float), U.astype(float), I.astype(int); N /= np.maximum(np.linalg.norm(N, axis=1), 1e-9)[:, None]; ask = truth; truth = lambda p, n: ask(p, n, turn, close); N = truth(P, N)
    for _ in range(rounds):
        _, w = np.unique(np.rint(P * 1e6).astype(np.int64), axis=0, return_inverse=True); w = w.ravel()          # both sides of a seam in the texture must split alike, or a crack opens
        E = np.sort(np.stack([I[:, [0, 1]], I[:, [1, 2]], I[:, [2, 0]]], 1).reshape(-1, 2), 1); E = np.unique(E, axis=0); a, b = E.T; mid = (P[a] + P[b]) / 2; h = N[a] + N[b]; h /= np.maximum(np.linalg.norm(h, axis=1), 1e-9)[:, None]
        far = np.linalg.norm(P[a] - P[b], axis=1) > 2 * short
        if where is not None:
            far &= where(mid, h)
        t = h.copy(); t[far] = truth(mid[far], h[far]); angle = lambda x, y: np.degrees(np.arccos(np.clip((x * y).sum(1), -1, 1))); e = angle(t, h)
        bad = far & (e > tol) & (e * np.linalg.norm(P[a] - P[b], axis=1) > shift * np.maximum(angle(N[a], N[b]), 1e-3))
        if not bad.any():
            break
        place = np.sort(w[E], 1); key = place[:, 0] * (w.max() + 1) + place[:, 1]; bad = np.isin(key, key[bad]); E, mid, t = E[bad], mid[bad], t[bad]; n = len(P)
        P, N, U, M = np.concatenate([P, mid]), np.concatenate([N, t]), np.concatenate([U, (U[E[:, 0]] + U[E[:, 1]]) / 2]), np.concatenate([M, M[E[:, 0]]])
        code = E[:, 0] * (n + 1) + E[:, 1]; o = np.argsort(code); code = code[o]
        def middle(x, y):
            c = np.minimum(x, y) * (n + 1) + np.maximum(x, y); i = np.searchsorted(code, c).clip(0, len(code) - 1); return np.where(code[i] == c, n + o[i], -1)
        I = _split(I, np.stack([middle(I[:, i], I[:, (i + 1) % 3]) for i in range(3)], 1), P)
    return P, N, I, M, U


def _split(I, m, P):
    """Triangles with 0 to 3 halved sides (m: number of the new point on side 01, 12, 20, or -1)."""
    c = (m >= 0).sum(1); out = [I[c == 0]]; k = c == 3; i, q = I[k], m[k]
    out += [np.stack(x, 1) for x in ((i[:, 0], q[:, 0], q[:, 2]), (q[:, 0], i[:, 1], q[:, 1]), (q[:, 2], q[:, 1], i[:, 2]), (q[:, 0], q[:, 1], q[:, 2]))]
    for s in range(3):                                      # turned so that the one halved side (or the one whole side) comes first
        r = [s, (s + 1) % 3, (s + 2) % 3]
        k = (c == 1) & (m[:, s] >= 0); i, q = I[k][:, r], m[k][:, s]; out += [np.stack(x, 1) for x in ((i[:, 0], q, i[:, 2]), (q, i[:, 1], i[:, 2]))]
        k = (c == 2) & (m[:, s] < 0); i, x, y = I[k][:, r], m[k][:, (s + 1) % 3], m[k][:, (s + 2) % 3]; out.append(np.stack((x, i[:, 2], y), 1))
        one = np.linalg.norm(P[i[:, 0]] - P[x], axis=1) < np.linalg.norm(P[i[:, 1]] - P[y], axis=1); one = one[:, None]          # the shorter diagonal of what is left
        out += [np.where(one, np.stack((i[:, 0], i[:, 1], x), 1), np.stack((i[:, 0], i[:, 1], y), 1)), np.where(one, np.stack((i[:, 0], x, y), 1), np.stack((i[:, 1], x, y), 1))]
    return np.concatenate(out)
