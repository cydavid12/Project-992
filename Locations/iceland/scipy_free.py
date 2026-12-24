"""Convex outline of 2D points, counter-clockwise (Blender's Python has no scipy)."""
import numpy as np


def hull(p):
    p = np.unique(np.round(np.asarray(p, float), 3), axis=0)

    def half(q):
        h = []
        for a in q:
            while len(h) > 1 and (h[-1][0] - h[-2][0]) * (a[1] - h[-2][1]) - (h[-1][1] - h[-2][1]) * (a[0] - h[-2][0]) <= 0:
                h.pop()
            h.append(a)
        return h[:-1]
    return np.array(half(p) + half(p[::-1]))
