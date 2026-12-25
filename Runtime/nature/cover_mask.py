"""Tile masks for ground and grass (used by worldgen): mask(size_m, px, lawn=[polygons], wild=[polygons], hard=[polygons], trees=[(x, z, crown radius)]) -> RGBA uint8.
Polygons: lists of [x, z] metres from the tile corner (exterior ring). R lawn, G metres to the nearest hard edge / 4, B wild growth 0..1, A litter below crowns. Row 0 is z = 0.
beds: planted soil inside a lawn, R = BED: nearly no blades, soil instead of turf (ground.gdshader), a few weeds."""
import cv2, numpy as np
BED = 12
def _fill(n, k, polys):
    a = np.zeros((n, n), np.uint8); S = 16
    for p in polys: cv2.fillPoly(a, [np.round((np.asarray(p, float) * k - .5) * S).astype(np.int32)], 255, cv2.LINE_8, 4)
    return a
def mask(size, px, lawn=(), wild=(), hard=(), trees=(), beds=()):
    k = px / size; L, W = _fill(px, k, lawn), _fill(px, k, wild); soft = np.maximum(L, W)
    if len(hard): soft[_fill(px, k, hard) > 0] = 0
    L[(soft > 0) & (_fill(px, k, beds) > 0) & (W == 0)] = BED if len(beds) else 0; L[soft == 0] = 0; W[soft == 0] = 0; src = np.pad(soft, 1, mode="edge"); d = cv2.distanceTransform((src > 0).astype(np.uint8), cv2.DIST_L2, 5)[1:-1, 1:-1] / k
    T = np.zeros((px, px), np.float32)
    for tx, tz, r in trees:
        x0, x1, y0, y1 = (int(np.clip(q, 0, px)) for q in ((tx - 2.4 * r) * k, (tx + 2.4 * r) * k + 1, (tz - 2.4 * r) * k, (tz + 2.4 * r) * k + 1))
        if x1 > x0 and y1 > y0: y, x = np.mgrid[y0:y1, x0:x1] / k; T[y0:y1, x0:x1] = np.maximum(T[y0:y1, x0:x1], np.exp(-(((x - tx) ** 2 + (y - tz) ** 2) / (r * r))))
    return np.dstack([L, np.clip(d / 4 * 255, 0, 255), W, T * 255]).astype(np.uint8)
def save(path, m): cv2.imwrite(path, m[..., [2, 1, 0, 3]])
