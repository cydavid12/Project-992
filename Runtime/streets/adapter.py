"""Shader channels for road meshes that were not made by streetmesh.Leg (e.g. rt/worldgen polygons on a height lattice).
Cut the carriageway polygon by lane_strips() first, triangulate each piece by itself (no shared vertices between pieces), then call channels()."""
import numpy as np
from streetmesh import SURF, style, KIND

def project(xy, line, s=None):
    """Station and offset (+ right) of points on a polyline (n, 2)."""
    a, d = line[:-1], np.diff(line, axis=0); L2 = np.maximum((d ** 2).sum(1), 1e-9); s = np.r_[0, np.cumsum(np.sqrt(L2))] if s is None else s; S, U = np.empty(len(xy)), np.empty(len(xy))
    for i in range(0, len(xy), 4096):
        q = xy[i:i + 4096, None] - a; t = np.clip((q * d).sum(-1) / L2, 0, 1); e = q - t[..., None] * d; k = (e ** 2).sum(-1).argmin(1); r = np.arange(len(k)); S[i:i + 4096] = s[k] + t[r, k] * np.sqrt(L2[k]); n = d[k] / np.sqrt(L2[k])[:, None]; U[i:i + 4096] = e[r, k, 0] * n[:, 1] - e[r, k, 1] * n[:, 0]
    return S, U
def lane_strips(u0, widths): b = u0 + np.r_[0, np.cumsum(widths)]; return list(zip(b[:-1], b[1:]))
def channels(xy, line, strip, left="none", right="none", use=.7, kind="asphalt", edge=None):
    """xy (n, 2) of one piece -> dict(uv, uv2, color) for road.gdshader. strip = (u left, u right) or None for junctions and plain asphalt.
    edge: distance of every vertex to the nearest kerb line in metres (shapely.distance(points, kerb)); None = far away."""
    n = len(xy); e = np.full(n, 2.) if edge is None else np.minimum(edge, 2.)
    if strip is None: return dict(uv=np.asarray(xy, float), uv2=np.c_[np.full(n, 2.), e], color=np.tile([0, 0, round(use * 255), SURF["plain"]], (n, 1)).astype(np.uint8))
    s, u = project(np.asarray(xy, float), np.asarray(line, float)[:, :2]); return dict(uv=np.c_[s, u - strip[0]], uv2=np.c_[np.full(n, strip[1] - strip[0]), e], color=np.tile([style(left), style(right), round(use * 255), SURF[kind]], (n, 1)).astype(np.uint8))
def mark_channels(xy, origin, direction, size, kind="box", variant=0, param=0., seed=0.):
    """CUSTOM0, CUSTOM1 for marks.gdshader. origin = corner at the start and left of the mark, direction = unit vector along it, size = (width, length)."""
    d = np.asarray(xy, float) - origin; t = np.asarray(direction, float); n = len(d); return np.c_[d[:, 0] * t[1] - d[:, 1] * t[0], d @ t, np.full(n, size[0]), np.full(n, size[1])], np.tile([KIND[kind], variant, param, seed], (n, 1)).astype(float)
if __name__ == "__main__":   # self test against Leg
    from streetmesh import Leg, Mesh
    L = Leg([[0, 0, 0], [30, 40, 0], [60, 60, 0]], [dict(w=3.2)] * 2, ["solid", "dash", "solid"], step=1.); M = Mesh(); L.road(M); V, _ = M.arrays(); k = np.abs(V[:, 8] - 3.2) < 1e-3; V = V[k & (V[:, 7] >= 0)]; first = V[(V[:, 10] * 255).round() == 1]
    s, u = project(first[:, :2].astype(float), L.P[:, :2]); inner = np.abs(first[:, 6] - 50) > 4; assert np.abs(s - first[:, 6])[inner].max() < .02 and np.abs(u - L.b[0] - first[:, 7])[inner].max() < .02; print("adapter ok")
