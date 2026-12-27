"""Brings a finished front down to the ground of its place. The kits draw on a level pavement at the height of the house's floor, but streets fall: hotels on Ocean Drive ended up to 90 cm above the pavement and shoes showed under their walls."""
import math
import numpy as np

UNDER = 0.25                      # metres every foot goes into the lowest ground round the house


class Ground:
    """Terrain and kerbs of worldgen's prepared district without the rest of it."""
    def __init__(self, G): self.H, self.car, self.kerb, self.ramps = G.H, G.car, G.kerbed(), np.asarray(G.ramps)
    def kerbed(self): return self.kerb
    def kerb_h(self, xy):
        from wg_ground import Ground as W
        return W.kerb_h(self, xy)


def world(s, x, z):
    c, n = math.cos(s.yaw), math.sin(s.yaw)
    return np.stack([s.origin[0] + np.asarray(x) * c + np.asarray(z) * n, -(s.origin[2] - np.asarray(x) * n + np.asarray(z) * c)], -1)      # east, north


def lowest(s, G):
    """Lowest ground under the outline, its porch and 1.5 m round them, in the front's own heights."""
    if getattr(s, "fp", None) is not None and getattr(s, "own_far", False): P = np.asarray(s.fp, float)
    else: P = np.asarray(s.flat.pts, float)
    x0, z0 = P.min(0) - 1.5; x1, z1 = P.max(0) + 1.5; X, Z = np.meshgrid(np.linspace(x0, x1, max(2, int(x1 - x0) + 1)), np.linspace(z0, z1 + 3.5, max(2, int(z1 + 3.5 - z0) + 1)))
    return float(G.H(world(s, X.ravel(), Z.ravel())).min()) - s.origin[1]


def settle(s, m, G, front=0.0, objects=False):
    """m: a mesh of the front. Lower edges of upright faces go down to the lowest ground; what stands loose on the pavement (farther out than `front`) follows the ground below it, wholly at its foot and not at all above 2.2 m."""
    foot = min(lowest(s, G) - UNDER, -0.3); own = getattr(s, "own_far", False)
    def drawn(x, z): q = world(s, x, z); return G.H(q) + np.where(_on(G.car, q), 0.0, G.kerb_h(q)) - s.origin[1]
    for k, p in enumerate(m.parts):
        mat, lod, V, N, UV, U2, C, F = p; y = V[:, 1]; lo = float(y.min())
        if not own and V[:, 2].min() > front + 0.3 and lo < 1.0:
            d = drawn(V[:, 0], V[:, 2]); d = d * (1 if y.max() < 0.05 else np.clip(1 - y / 2.2, 0, 1)); keep = V.copy(); keep[:, 1] = y + d
            if mat not in ("shade", "glow") and lo < 0.05: keep[y < lo + 0.005, 1] -= 0.03      # a table's feet stand in the paving, not a hair above it
        elif -1.0 < lo <= 0.02 and foot < lo:
            q = (y < lo + 0.005) & (abs(N[:, 1]) < 0.3)
            if not q.any(): continue
            keep = V.copy(); keep[q, 1] = foot; UV = UV.copy(); same = q & (abs(UV[:, 1] - y) < 1e-3); UV[same, 1] = foot; U2 = U2.copy(); same = q & (abs(U2[:, 1] - y) < 1e-3); U2[same, 1] = foot
        else: continue
        m.parts[k] = (mat, lod, keep, N, UV, U2, C, F)
    if objects:
        for o in s.objects:
            if o[2] < 0.1 and o[3] > front + 0.3: o[2] += float(drawn(np.array([o[1]]), np.array([o[3]]))[0])


def _on(car, q):
    import shapely
    return shapely.contains_xy(car, q[:, 0], q[:, 1])
