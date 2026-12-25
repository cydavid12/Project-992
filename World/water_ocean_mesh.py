"""The sea surface as one mesh seen from one camera: fine near the shore, coarser with distance, out to the horizon. System Python (numba); Blender loads the file.

    S = surface(sea, t, cam=(x, y, z), heading=yaw, half=0.75, state=shore_state, zb=bed, quality=1.0); np.savez(path, **S)
Waves longer than the local mesh step are geometry; shorter ones are passed on as slope textures, so no wave energy is lost with distance."""
import math

import numpy as np

from terrain_core import fbm, smooth
from water_ocean import TAU, sample


def grid(cam, heading, half, near, far, quality=1.0, fine=.30):
    """Fan of vertices around the camera foot, spacing max(fine, r / 420) metres (times 1 / quality)."""
    r = [near]
    while r[-1] < far:
        r.append(r[-1] + max(fine, min(r[-1] / 420, 1e9)) / quality)
    r = np.array(r); a = np.arange(-half, half, .00062 / quality); R, A = np.meshgrid(r, a, indexing="ij"); d = heading + A; return cam[0] + R * np.cos(d), cam[1] + R * np.sin(d), np.gradient(r), len(r), len(a)


def _cub(img, x, y, per=True):
    """Cubic sample of img[iy, ix] (cell centres), periodic or clamped along y."""
    ny, nx = img.shape[:2]; x, y = x - .5, y - .5; i, j = np.floor(x).astype(np.int64), np.floor(y).astype(np.int64); a, b = (x - i).astype("f4"), (y - j).astype("f4")
    W = lambda q: (((-.5 * q + 1) * q - .5) * q, (1.5 * q - 2.5) * q * q + 1, ((-1.5 * q + 2) * q + .5) * q, (.5 * q - .5) * q * q); wa, wb = W(a), W(b); f = (lambda k: k % ny) if per else (lambda k: np.clip(k, 0, ny - 1))
    return sum(wa[p] * wb[q] * img[f(j + q - 1), np.clip(i + p - 1, 0, nx - 1)] for p in range(4) for q in range(4))


def _lin(img, x, y, per=True):
    ny, nx = img.shape[:2]; x, y = x - .5, y - .5; i, j = np.floor(x).astype(np.int64), np.floor(y).astype(np.int64); a, b = (x - i).astype("f4"), (y - j).astype("f4"); f = (lambda k: k % ny) if per else (lambda k: np.clip(k, 0, ny - 1)); I, I1 = np.clip(i, 0, nx - 1), np.clip(i + 1, 0, nx - 1)
    return (img[f(j), I] * (1 - a) + img[f(j), I1] * a) * (1 - b) + (img[f(j + 1), I] * (1 - a) + img[f(j + 1), I1] * a) * b


def whitecaps(sea, x, y, t, cover=None, lags=(0, .7, 1.5, 2.5, 3.8)):
    """Foam left by folding crests, now and in the last seconds. Coverage follows Monahan and O'Muircheartaigh's law for the wind."""
    cover = cover if cover is not None else min(.25, 3.84e-6 * max(sea.wind, .1) ** 3.41); out = np.zeros(len(x), "f4"); thr = None
    if cover < 2e-5:
        return out
    for q in lags:
        J = sea.long_at(x, y, t - q)[5] - 1
        for i in (0, 1):
            f = sea.tile_fields(i, t - q); L = sea.tiles[i]["L"]; J = J + sample(f["J"] - 1, L, x, y)
        if thr is None:
            thr = np.quantile(J[:: max(1, len(J) // 200000)], cover * .7); sd = J.std()
        out = np.maximum(out, smooth(thr + .10 * sd, thr - .35 * sd, J) * math.exp(-q / 2.6))
    return out


def surface(sea, t, cam, heading, half=.75, state=None, zb=None, near=30.0, far=30000.0, quality=1.0, fine=.30, level=0.0, periodic=True, cover=None, lumps=1.0, runup=60.0):
    X, Y, dr, nr, na = grid(cam, heading, half, near, far, quality, fine); shape = X.shape; x, y = X.ravel(), Y.ravel(); n = len(x); step = np.repeat(np.maximum(dr, .0), na)
    # keep what can hold water: outside the shore box everything is open sea on its deep side, nothing on its land side
    ws = np.zeros(n, "f4"); keep = np.ones(n, bool)
    if state is not None:
        c, s = math.cos(float(state["angle"])), math.sin(float(state["angle"])); dx = float(state["dx"]); o = state["origin"]; ny, nx = state["h"].shape; fine_n = int(state["fine"]); xs = ((x - o[0]) * c + (y - o[1]) * s) / dx; ys = (-(x - o[0]) * s + (y - o[1]) * c) / dx
        keep = xs < nx - 1.5
        if not periodic:
            ins = (ys > 1) & (ys < ny - 1); keep &= ins | (xs < nx * .5); ws = np.minimum(smooth(1, 30, ys), smooth(ny - 1, ny - 30, ys))
        else:
            ws = np.ones(n, "f4")
        ws = (ws * smooth(6, 40, xs)).astype("f4")
        bed = np.full(n, -99.0, "f4"); k = keep & (xs > -1); bed[k] = _lin(np.asarray(state["zb"] if zb is None else zb, "f4"), xs[k], ys[k], periodic); dry_ = np.full(n, 0.0, "f4"); dry_[k] = _lin(np.minimum(state["dry"], 400), xs[k], ys[k], periodic); keep &= ~((bed > .3) & (dry_ > 300))
    idx = np.full(n, -1, np.int64); m = np.flatnonzero(keep); idx[m] = np.arange(len(m)); x, y, ws, step = x[m], y[m], ws[m], step[m]; n = len(m); out = {}
    L = sea.long_at(x, y, t); q = 1 - ws; z = L[0] * q; ox, oy = L[1] * q, L[2] * q; foam = whitecaps(sea, x, y, t, cover) * (1 - ws); fresh = np.zeros(n, "f4"); depth = np.full(n, sea.depth, "f4"); dry = np.zeros(n, "f4"); B = np.zeros(n, "f4"); loc = np.c_[x, y].astype("f8"); pc = np.c_[loc, np.ones(n)]; pc2 = np.c_[loc + 37.1, np.zeros(n)]; damp = np.ones(n, "f4"); bz = np.full(n, -99.0, "f4")
    if state is not None:
        xs, ys = xs[m], ys[m]; k = np.flatnonzero(ws > 0); a, b = xs[k], ys[k]; W = ws[k]; zz = _cub(state["z"], a, b, periodic); bz[k] = _lin(np.asarray(state["zb"], "f4"), a, b, periodic); h = np.maximum(_lin(state["h"], a, b, periodic), 0); zz = np.maximum(zz, bz[k]); z[k] += zz * W
        depth[k] = h; dry[k] = _lin(np.minimum(state["dry"], 400), a, b, periodic); B[k] = _lin(state["B"].astype("f4"), a, b, periodic); f = state["F"].astype("f4"); fresh[k] = _lin(f[0], a * fine_n, b * fine_n, periodic) * W; foam[k] = np.maximum(foam[k], _lin(f[1], a * fine_n, b * fine_n, periodic) * W)
        wc = whitecaps(sea, x[k], y[k], t, cover) * smooth(1.5, 4, h); foam[k] = np.maximum(foam[k], wc * W); damp[k] = smooth(.12, 2.4, h) * W + (1 - W)
        # pattern clocks: position minus the drift since the last renewal, a new random offset at every renewal
        D = state["D"].astype("f4"); T = float(state["period"])
        for i, P in enumerate((pc, pc2)):
            ph = float(state["t"]) / T + i / 2; cyc, fr = math.floor(ph), ph - math.floor(ph); P[k, 0] = a * dx - _lin(D[2 * i], a, b, periodic) + 13.7 * (cyc % 9) + 5.1 * i; P[k, 1] = b * dx - _lin(D[2 * i + 1], a, b, periodic) + 7.3 * (cyc % 11); P[k, 2] = 1 - abs(2 * fr - 1); P[ws <= 0, 2] = 1 - i
    # wind waves: geometry where the mesh can hold them, slope texture otherwise
    gust = np.clip(1 + .55 * fbm(x / 210, y / 210, 4, seed=5) + .35 * fbm(x / 38, y / 38, 3, seed=6), .35, 1.7)
    for i, lim in ((0, (2.0, 4.0)), (1, (.45, .9))):
        g = smooth(lim[1], lim[0], step); out["det%d" % i] = ((1 - g) * damp).astype("f4"); k = np.flatnonzero(g * damp > .003); f = sea.tile_fields(i, t); S = lambda v: sample(f[v], sea.tiles[i]["L"], x[k], y[k]) * g[k] * damp[k]; z[k] += S("z"); ox[k] += S("dx"); oy[k] += S("dy")
    out["det2"] = (np.maximum(damp, .25 * smooth(.01, .2, depth)) * gust).astype("f4")
    # white water is lumpy: the roller and the churned water behind it, carried with the foam
    e = np.maximum(np.minimum(1.0, B * 1.4), .55 * fresh) * np.minimum(depth, 1.3); k = np.flatnonzero(e > .02)
    if len(k) and lumps:
        def lump(P):
            u, v = P[k, 0], P[k, 1]; a = 1 - np.abs(fbm(u / 1.5, v / 1.5, 3, seed=21)) * 2; b = fbm(u / 4.2, v / 4.2, 3, seed=22); c = 1 - np.abs(fbm(u / .55, v / .55, 2, seed=23)) * 2; return .38 * a + .42 * b + .16 * c - .28
        l = lump(pc) * pc[k, 2] + lump(pc2) * pc2[k, 2]; z[k] += lumps * e[k] * l * .95; c, s = math.cos(float(state["angle"])), math.sin(float(state["angle"])); f = lumps * .35 * e[k] * np.maximum(l + .2, 0) * B[k]; ox[k] += f * c; oy[k] += f * s
    film = depth < .02; z = np.where(ws > .5, np.maximum(z, bz + np.where(film, .012, .0)), z)
    out.update(co=np.c_[x + ox, y + oy, z + level].astype("f4"), fresh=fresh, foam=foam.astype("f4"), depth=depth, dry=dry, roll=B, pc=pc.astype("f4"), pc2=pc2.astype("f4"), rest=np.c_[x, y, 0 * x].astype("f4"), crest=(z / max(.5 * sea.hs(), .02)).astype("f4"))
    I = idx.reshape(shape); q = np.stack([I[:-1, :-1], I[1:, :-1], I[1:, 1:], I[:-1, 1:]], -1).reshape(-1, 4); out["quads"] = q[(q >= 0).all(1)].astype("i4")
    for i in (0, 1, 2):
        f = sea.tile_fields(i, t); out["slope%d" % i] = np.stack([f["sx"], f["sy"]], -1).astype("f4"); out["L%d" % i] = sea.tiles[i]["L"]
    out["mss"] = sea.slope_variance(sea.tiles[-1]["lo"]); return out
