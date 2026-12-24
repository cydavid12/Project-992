"""Smooth curve through points without scipy (Blender's Python has only numpy)."""
import numpy as np


def spline(P, step):
    """Centripetal Catmull-Rom through P, resampled about every `step` metres."""
    P = np.asarray(P, float); Q = np.vstack([2 * P[0] - P[1], P, 2 * P[-1] - P[-2]]); out = []
    for i in range(1, len(Q) - 2):
        p0, p1, p2, p3 = Q[i - 1:i + 3]; t = np.r_[0, np.cumsum([max(np.linalg.norm(b - a), 1e-6) ** .5 for a, b in ((p0, p1), (p1, p2), (p2, p3))])]
        u = np.linspace(t[1], t[2], 40, endpoint=False)[:, None]
        l = lambda a, b, ta, tb: (tb - u) / (tb - ta) * a + (u - ta) / (tb - ta) * b
        a1, a2, a3 = l(p0, p1, t[0], t[1]), l(p1, p2, t[1], t[2]), l(p2, p3, t[2], t[3])
        out.append(l(l(a1, a2, t[0], t[2]), l(a2, a3, t[1], t[3]), t[1], t[2]))
    C = np.vstack([*out, P[-1:]]); d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))]
    s = np.linspace(0, d[-1], int(d[-1] / step) + 2)
    return np.column_stack([np.interp(s, d, C[:, i]) for i in range(3)])
