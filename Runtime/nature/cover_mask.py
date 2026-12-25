"""Tile masks for ground and grass (used by worldgen): mask(size_m, px, lawn=[polygons], wild=[polygons], hard=[polygons], trees=[(x, z, crown radius)]) -> RGBA uint8.
Polygons: lists of [x, z] metres from the tile corner (exterior ring). R lawn, G metres to the nearest hard edge / 4, B wild growth 0..1, A litter below crowns. Row 0 is z = 0."""
import cv2, numpy as np
def _fill(n, k, polys):
    a = np.zeros((n, n), np.uint8); S = 16
    for p in polys: cv2.fillPoly(a, [np.round((np.asarray(p, float) * k - .5) * S).astype(np.int32)], 255, cv2.LINE_8, 4)
    return a
def mask(size, px, lawn=(), wild=(), hard=(), trees=()):
    k = px / size; L, W = _fill(px, k, lawn), _fill(px, k, wild); soft = np.maximum(L, W)
    if len(hard): soft[_fill(px, k, hard) > 0] = 0
    L[soft == 0] = 0; W[soft == 0] = 0; src = np.pad(soft, 1, mode="edge"); d = cv2.distanceTransform((src > 0).astype(np.uint8), cv2.DIST_L2, 5)[1:-1, 1:-1] / k
    y, x = np.mgrid[0:px, 0:px] / k; T = np.zeros((px, px), np.float32)
    for tx, tz, r in trees: T = np.maximum(T, np.exp(-(((x - tx) ** 2 + (y - tz) ** 2) / (r * r))))
    return np.dstack([L, np.clip(d / 4 * 255, 0, 255), W, T * 255]).astype(np.uint8)
def save(path, m): cv2.imwrite(path, m[..., [2, 1, 0, 3]])
