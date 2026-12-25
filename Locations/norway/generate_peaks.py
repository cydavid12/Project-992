"""Bakes the ranges across the fjord: uplift, river erosion and rock-slope limits on a 24 km grid -> peaks.npz (committed). Needs numba; never run by the pipeline.
Lofoten in shape, not a survey: granite pyramids and blades of 500-1000 m that stand straight out of the sea, cirques bitten into them, a narrow shelf of flat shore."""
import os, sys
import numpy as np
from numba import njit

N, CELL, X0, Y0 = 1200, 20., -19000., -7000.          # x west to east, y along the lap frame; the road is near x = 0


def noise(x, y, seed, oct=5, gain=.5):
    out = 0; a = 1.
    for o in range(oct):
        r = np.random.default_rng(seed * 131 + o); g = r.standard_normal((256, 256)); i, j = np.floor(x).astype(int), np.floor(y).astype(int); u, v = x - i, y - j
        u, v = u * u * u * (u * (6 * u - 15) + 10), v * v * v * (v * (6 * v - 15) + 10); G = lambda a_, b_: g[(j + b_) % 256, (i + a_) % 256]
        out = out + a * ((G(0, 0) * (1 - u) + G(1, 0) * u) * (1 - v) + (G(0, 1) * (1 - u) + G(1, 1) * u) * v); a *= gain; x, y = x * 2.03 + 17.1, y * 2.03 + 5.7
    return out


@njit(cache=False)
def flow(z, dx, sea):
    n, m = z.shape; rec = np.empty(n * m, np.int64); d = np.ones(n * m)
    for i in range(n):
        for j in range(m):
            k = i * m + j; rec[k] = k; best = 0.
            if sea[i, j]:
                continue
            for a in (-1, 0, 1):
                for b in (-1, 0, 1):
                    p, q = i + a, j + b
                    if (a or b) and 0 <= p < n and 0 <= q < m:
                        l = dx * (1.41421356 if a and b else 1.); s = (z[i, j] - z[p, q]) / l
                        if s > best:
                            best = s; rec[k] = p * m + q; d[k] = l
    return rec, d


@njit(cache=False)
def erode(z, order, rec, d, K, m_, dt, cell):
    A = np.full(z.size, cell * cell); f = z.ravel()
    for k in order[::-1]:
        if rec[k] != k:
            A[rec[k]] += A[k]
    for k in order:
        r = rec[k]
        if r != k:
            c = K[k] * dt * A[k] ** m_ / d[k]; f[k] = (f[k] + c * f[r]) / (1 + c)
    return A


@njit(cache=False)
def slump(z, lim, dx, n_it):
    n, m = z.shape
    for _ in range(n_it):
        for i in range(1, n - 1):
            for j in range(1, m - 1):
                for a, b, l in ((0, 1, 1.), (1, 0, 1.), (1, 1, 1.41421356), (1, -1, 1.41421356)):
                    h = z[i, j] - z[i + a, j + b]; t = lim[i, j] * dx * l
                    if h > t:
                        e = (h - t) * .25; z[i, j] -= e; z[i + a, j + b] += e
                    elif h < -t:
                        e = (-h - t) * .25; z[i, j] += e; z[i + a, j + b] -= e
    return z


def main():
    x = X0 + (np.arange(N) + .5) * CELL; y = Y0 + (np.arange(N) + .5) * CELL; X, Y = np.meshgrid(x, y); r = np.random.default_rng(12)
    ss = lambda a, b, v: (lambda t: t * t * (3 - 2 * t))(np.clip((v - a) / (b - a), 0, 1)); wx, wy = X + 520 * noise(X / 2300, Y / 2300, 3), Y + 520 * noise(X / 2300, Y / 2300, 4)
    # islands: a broken wall across the fjord, arms of water between them, the far range behind
    shore = -2350 - 750 * noise(Y / 3600, 0 * Y + .5, 5, 3); land = ss(0, 500, shore - wx)
    for yc, w, bend in ((-3300, 420, .10), (1500, 360, -.12), (5200, 520, .18), (9600, 600, -.08)):
        c = yc + bend * (wx + 2300); land = land * (1 - ss(w * 1.7, w * .55, np.abs(wy - c)) * ss(-9500, -7600, wx))
    ahead = ss(6200, 7000, wy) * ss(-2100, -1100, wx) * ss(4600, 3800, wx); land = np.maximum(land, ahead)
    from scipy import ndimage as nd
    from scipy.spatial import cKDTree
    # horns and blades: each summit owns the ground between the troughs around it, and its height grows with the distance to the nearest trough or shore
    pk = []
    for _ in range(9000):
        a, b = r.uniform(X0 - 1500, X0 + N * CELL + 1500), r.uniform(Y0 - 1500, Y0 + N * CELL + 1500)
        if all((a - p[0]) ** 2 + (b - p[1]) ** 2 > (1250 * p[2]) ** 2 for p in pk):
            pk.append((a, b, r.uniform(.8, 1.5)))
    pk = np.array(pk); T = cKDTree(pk[:, :2]); sx, sy = X + 230 * noise(X / 900, Y / 900, 31, 4), Y + 230 * noise(X / 900, Y / 900, 32, 4); d, k = T.query(np.c_[sx.ravel(), sy.ravel()], k=3)
    sep = lambda i: np.hypot(*(pk[k[:, i], :2] - pk[k[:, 0], :2]).T); edge = np.minimum((d[:, 1] ** 2 - d[:, 0] ** 2) / (2 * sep(1)), (d[:, 2] ** 2 - d[:, 0] ** 2) / (2 * sep(2))).reshape(X.shape)
    sea = land < .25; coast = nd.distance_transform_edt(~sea) * CELL; tall = (.75 + .5 * r.random(len(pk)))[k[:, 0]].reshape(X.shape); pass_ = 90 + 70 * noise(X / 1500, Y / 1500, 33, 2)
    q = np.minimum(np.maximum(edge - 60, 0) + np.clip(pass_, 0, 300) * .8, np.maximum(coast - 60, 0)); z = tall * (q * .55 + 620 * (q / 640) ** 1.7); z = np.where(z > 800, 800 + (z - 800) * .55, z); z = np.where(sea, 0, z + 14 * noise(X / 260, Y / 260, 35, 5) + r.random(X.shape))
    hard = np.exp(.5 * noise(X / 420, Y / 420, 9, 4)); lim = np.tan(np.radians(np.clip(56 + 9 * noise(X / 420, Y / 420, 8, 3), 42, 72))); K = (1.6e-5 / hard).ravel()
    for it in range(26):
        z = np.where(sea, 0., np.maximum(z, 0)); rec, d = flow(z, CELL, sea); erode(z, np.argsort(z.ravel(), kind="stable"), rec, d, K, .46, 1.1e4, CELL); z = slump(z, lim, CELL, 1)
    print("summits", len(pk), "top %.0f" % z.max(), flush=True); z *= 1040 / np.percentile(z, 99.98)
    dist = nd.distance_transform_edt(~sea) * CELL; z = np.where(sea, -30., np.minimum(z, 2 + dist * .11 + np.maximum(0, dist - 70 - 110 * np.abs(noise(X / 700, Y / 700, 21, 3))) * 2.4))
    A = erode(z.copy(), np.argsort(z.ravel()), *flow(z, CELL, sea), K * 0, .46, 1., CELL).reshape(z.shape)
    np.savez_compressed(os.path.join(os.path.dirname(os.path.abspath(__file__)), "peaks.npz"), z=np.round(np.clip(z, -60, 2000) * 16).astype(np.int16), gully=np.round(np.clip(np.log2(A / CELL ** 2) * 16, 0, 255)).astype(np.uint8), grid=np.array([X0, Y0, CELL]))
    if len(sys.argv) > 1:                                                    # hillshade for looking at it
        from PIL import Image
        gy, gx = np.gradient(z, CELL); sh = np.clip((.5 * gx * -1 + .6 * gy + .6) / np.sqrt(1 + gx ** 2 + gy ** 2), 0, 1); im = np.where(sea, .12, .15 + .8 * sh); Image.fromarray((im[::-1] * 255).astype(np.uint8)).save(sys.argv[1])


main()
