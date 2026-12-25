"""Near land of the Iceland lap as a macro field: moss-grown lava, a black shore, the basalt headland; and the far mountains."""
import numpy as np

import layout as L
import terrain as T
from terrain_core import fbm, polyline_query, smooth

# distance from the road centre to the waterline on the right, by station
SHORE = [(0, 175), (100, 190), (190, 170), (260, 125), (340, 92), (430, 58), (500, 41), (590, 42), (660, 60), (740, 92), (820, 140), (890, 175)]


def _per(table, s):
    a, b = np.array(table, float).T
    return np.interp(np.mod(s, L.LENGTH), a, b)


def axis(surf, laps=3):
    n = 178; s = np.arange(-laps * n, (laps + 1) * n + 1) * (surf.length / n)
    return surf.c.pos(s), s


def road_coords(surf, x, y, laps=3):
    """Station (any lap) and signed offset, + = right of the road, for points of any shape."""
    p, s = axis(surf, laps); q = np.asarray(x, float).ravel(), np.asarray(y, float).ravel()
    d, st, side, _, _ = polyline_query(*q, p[:, :2])
    t = np.r_[0, np.cumsum(np.hypot(*np.diff(p[:, :2], axis=0).T))]
    return np.interp(st, t, s).reshape(np.shape(x)), (d * side).reshape(np.shape(x)), np.interp(st, t, p[:, 2]).reshape(np.shape(x))


def near_field(surf, seed=11):
    """Heights from one lap before the start to two laps after it."""
    c = 5.0; st = L.lap_step(); lo = np.minimum(-st * 1.1, 0) - 1900; hi = np.maximum(st * 2.1, 0) + 1900
    x0, y0 = np.floor(lo[0] / c) * c, np.floor(-st[1] * 1.1 / c) * c - 200; nx, ny = int((hi[0] - x0) / c) + 1, int((st[1] * 2.1 + 400 - y0) / c) + 1
    X, Y = np.meshgrid(x0 + np.arange(nx) * c, y0 + np.arange(ny) * c)
    s, u, zr = road_coords(surf, X, Y)
    warp = 17 * fbm(X / 95, Y / 95, 4, seed=seed) + 5 * fbm(X / 26, Y / 26, 3, seed=seed + 1)
    sh = _per(SHORE, s) + warp * smooth(20, 60, _per(SHORE, s))
    e = sh - u                                                             # metres inland of the waterline
    lava = T.lava_field((nx * c + 200, ny * c + 200), (X.mean(), Y.mean()), 3.4, 30, 0, .8, None, c, seed + 2)
    lob = lava.sample(X, Y); lob = lob - np.median(lob); edge = lava.sample_layer("lobe_edge", X, Y)
    off = np.abs(u)
    plain = zr + np.clip(lob, -2.2, 3.4) * (.22 + .78 * smooth(8, 60, off)) - .8 * smooth(0, 30, u) + 2.6 * fbm(X / 210, Y / 210, 4, seed=seed + 3) * smooth(30, 200, off)
    left = np.maximum(-u, 0)
    plain = plain + 9 * smooth(200, 1300, left) + 12 * smooth(260, 900, left) * (.5 + fbm(X / 420, Y / 420, 4, seed=seed + 4))
    # where the road runs above the beach the land falls away beside it, so the surf is in sight
    open_ = np.interp(np.mod(s, L.LENGTH), [330, 420, 660, 790], [0, 1, 1, 0])
    plain = plain * (1 - open_ * smooth(6.5, 17, u)) + open_ * smooth(6.5, 17, u) * (2.6 + .8 * fbm(X / 18, Y / 18, 3, seed=seed + 13))
    # low bluff of broken lava, black sand below it
    bluff = 1.9 + 1.0 * fbm(X / 40, Y / 40, 3, seed=seed + 5) + (plain - 1.9) * smooth(15, 32, e + 7 * fbm(X / 21, Y / 21, 3, seed=seed + 6))
    beach = np.minimum(e * .085, 3.0)
    land = np.where(e < 15, np.minimum(bluff, beach + .15), np.minimum(bluff, beach + np.maximum(e - 13, 0) * 1.1))
    # rocks standing in the wash
    skerry = 3.6 * smooth(.18, .5, fbm(X / 30, Y / 22, 4, seed=seed + 7)) * smooth(-70, -14, e) * smooth(12, -6, e)
    sea = -.05 * np.maximum(-e, 0) - 14 * smooth(40, 500, -e) + skerry
    z = np.where(e > 0, land + skerry, sea)
    # the headland: a flat-topped basalt ridge with steep ends, running from the hills into the sea
    sl = np.mod(s, L.LENGTH); w = 6 * fbm(u / 60, s / 60, 3, seed=seed + 8) * smooth(6, 30, off)
    prof = smooth(L.MOUTH - 9, L.MOUTH + 9, sl + w) * smooth(L.TUNNEL_END + 12, L.TUNNEL_END - 12, sl - w)
    top = 23 + 7 * smooth(6, 60, left) - 9 * smooth(90, 260, left) + 5 * fbm(X / 55, Y / 55, 4, seed=seed + 9) - 9 * smooth(60, 200, u)
    reach = smooth(-55, 5, e + 12 * fbm(X / 28, Y / 28, 3, seed=seed + 10)) * smooth(330, 150, left)
    k = prof * reach; hill = k * (top + np.maximum(zr, 0)) - (1 - k) * 40
    # its flanks: lava flows one on another, cut by gullies, with turf on every ledge
    flank = smooth(9, 26, off) * smooth(.02, .25, k) * smooth(1.0, .80, k); gul = fbm(X / 34, Y / 34, 3, seed=seed + 20, ridged=True); hill = hill - flank * (15 * (gul - .30) + 4 * fbm(X / 13, Y / 13, 3, seed=seed + 21))
    f = hill / 6.5 + .45 * fbm(X / 45, Y / 45, 3, seed=seed + 22); step = 6.5 * (np.floor(f) + smooth(.30, .80, f - np.floor(f)) - f); hill = hill + step * smooth(9, 26, off) * smooth(.02, .2, k) * .85
    z = np.maximum(z, hill)
    sand = smooth(34, 14, e + 6 * fbm(X / 24, Y / 24, 3, seed=seed + 12)) * (1 - prof)
    zero = np.zeros_like(z)
    return T.Field(x0, y0, c, z, dict(sand=sand, shore=e, lobe_edge=edge * (e > 20), sediment=zero, curv=zero, flow=zero, age=zero + .8))


GLACIER = dict(front=(330.0, 3500.0), head=(1450.0, 8200.0), z0=55.0, z1=960.0)      # tongue, metres from the car at loop frame 0


def far_field(seed=21):
    """Mountains 5 to 13 km out on the left and ahead, with an ice cap and a trough for the outlet glacier. The coast side is sea bed."""
    f = T.mountains(size=(26000, 26000), center=(-2000, 6000), relief=1150, base=20, axis=[[1100, -7000, 20], [700, 0, 20], [-800, 9000, 20], [-2600, 19000, 20]], axis_width=1500, glacial=.65, strata=.5, seed=seed)
    X, Y = f.coords(); st = L.lap_step(); b = np.arctan2(st[0], st[1])
    a, r = X * np.sin(b) + Y * np.cos(b), X * np.cos(b) - Y * np.sin(b)                # along the lap, right of it
    land = smooth(500, -900, r - 60 * 0 + 700 * fbm(X / 3500, Y / 3500, 4, seed=seed + 1) - 250)
    f.z = (f.z + 18) * land - 45 * (1 - land)
    f.z = np.where(f.z > 0, 70 * np.tanh(f.z / 260), f.z)            # foothills only: the ranges and the ice are mountains.py
    return f


def glacier_axis(n=60):
    (x0, y0), (x1, y1) = GLACIER["front"], GLACIER["head"]; t = np.linspace(0, 1, n)
    # the ice comes down ahead of the road, slightly to its left, and swings behind a ridge near the top
    x = -x0 + (-x1 + x0) * t - 420 * np.sin(np.pi * t) + 260 * np.sin(2 * np.pi * t); y = y0 + (y1 - y0) * t
    w = 1150 - 380 * smooth(0, .34, t) + 900 * smooth(.62, 1, t)
    return x, y, w


def glacier_len():
    x, y, _ = glacier_axis(); return float(np.hypot(np.diff(x), np.diff(y)).sum())


def ice_height(t):
    t = np.clip(t, 0, 1)
    return GLACIER["z0"] + (GLACIER["z1"] - GLACIER["z0"]) * (.55 * t + .45 * smooth(.25, .85, t)) + 45 * smooth(0, .05, t)
