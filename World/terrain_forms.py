"""Macro landforms. Each generator returns a Field (regular height grid plus named layers)."""
import functools, hashlib, inspect, os, tempfile
import numpy as np
from terrain_core import (TAU, Drainage, blur, cell_rand, erode, fbm, grad, perlin, polyline_query, rand2, relax,
                          resample, smax, smin, smooth, upsample, worley)

VERSION = 1            # bump to invalidate cached fields


class Field:
    def __init__(self, x0, y0, cell, z, layers=None):
        self.x0, self.y0, self.cell = float(x0), float(y0), float(cell)
        self.z = np.asarray(z, float)
        self.layers = {k: np.asarray(v, np.float32) for k, v in (layers or {}).items()}

    @property
    def size(self):
        return (self.z.shape[1] - 1) * self.cell, (self.z.shape[0] - 1) * self.cell

    @property
    def bounds(self):
        return self.x0, self.y0, self.x0 + self.size[0], self.y0 + self.size[1]

    def coords(self):
        ny, nx = self.z.shape
        return np.meshgrid(self.x0 + np.arange(nx) * self.cell, self.y0 + np.arange(ny) * self.cell)

    def copy(self):
        return Field(self.x0, self.y0, self.cell, self.z.copy(), {k: v.copy() for k, v in self.layers.items()})

    def _bspline(self, a, x, y, want_grad):
        ny, nx = a.shape
        u = np.clip((np.asarray(x, float) - self.x0) / self.cell, 0, nx - 1.000001)
        v = np.clip((np.asarray(y, float) - self.y0) / self.cell, 0, ny - 1.000001)
        i, j = u.astype(np.int64), v.astype(np.int64); fu, fv = u - i, v - j

        def w(t):
            return (1-t)**3 / 6, (3*t**3 - 6*t*t + 4) / 6, (-3*t**3 + 3*t*t + 3*t + 1) / 6, t**3 / 6

        def dw(t):
            return -(1-t)**2 / 2, (3*t*t - 4*t) / 2, (-3*t*t + 2*t + 1) / 2, t*t / 2
        wu, wv = w(fu), w(fv); du, dv = (dw(fu), dw(fv)) if want_grad else (None, None)
        z = 0.0; gx = 0.0; gy = 0.0; flat = a.ravel()
        for b in range(4):
            jj = np.clip(j + b - 1, 0, ny - 1) * nx
            r = 0.0; rg = 0.0
            for c in range(4):
                s = flat[jj + np.clip(i + c - 1, 0, nx - 1)]
                r = r + wu[c] * s
                if want_grad:
                    rg = rg + du[c] * s
            z = z + wv[b] * r
            if want_grad:
                gx = gx + wv[b] * rg; gy = gy + dv[b] * r
        return (z, gx / self.cell, gy / self.cell) if want_grad else z

    def sample(self, x, y, want_grad=False):
        """Cubic B-spline: smooth curvature, no overshoot, slightly rounds single-cell peaks."""
        x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float))
        return self._bspline(self.z, x, y, want_grad)

    def sample_layer(self, name, x, y):
        x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float))
        a = self.layers.get(name)
        if a is None:
            return np.zeros(x.shape)
        ny, nx = a.shape
        u = np.clip((x - self.x0) / self.cell, 0, nx - 1.000001); v = np.clip((y - self.y0) / self.cell, 0, ny - 1.000001)
        i, j = u.astype(np.int64), v.astype(np.int64); u, v = u - i, v - j
        return (a[j, i] * (1-u) + a[j, i+1] * u) * (1-v) + (a[j+1, i] * (1-u) + a[j+1, i+1] * u) * v

    def __add__(self, o):
        f = self.copy()
        f.z += o.sample(*self.coords()) if isinstance(o, Field) else o
        return f

    def blend(self, other, weight):
        """weight 0..1 (scalar, or array on this grid): 1 = other."""
        f = self.copy()
        f.z = f.z * (1 - weight) + other.sample(*self.coords()) * weight
        return f


def _cached(fn):
    @functools.wraps(fn)
    def run(*a, **k):
        b = inspect.signature(fn).bind(*a, **k); b.apply_defaults()
        key = repr([fn.__name__, VERSION] + [(n, v if isinstance(v, (str, type(None))) else np.asarray(v, float).round(4).tolist())
                                             for n, v in b.arguments.items()])
        d = os.environ.get("P992_TERRAIN_CACHE") or os.path.join(tempfile.gettempdir(), "p992_terrain_cache")
        path = os.path.join(d, f"{fn.__name__}_{hashlib.sha1(key.encode()).hexdigest()[:16]}.npz")
        try:
            with np.load(path) as f:
                return Field(*f["head"], f["z"], {n[2:]: f[n] for n in f.files if n[:2] == "L_"})
        except Exception:
            pass
        r = fn(*a, **k)
        try:
            os.makedirs(d, exist_ok=True)
            tmp = f"{path}.{os.getpid()}.npz"
            np.savez(tmp, head=[r.x0, r.y0, r.cell], z=r.z, **{"L_" + n: v.astype(np.float32) for n, v in r.layers.items()})
            os.replace(tmp, path)
        except OSError:
            pass
        return r
    return run


def _grid(size, center, cell, n=384):
    size = (float(size), float(size)) if np.isscalar(size) else (float(size[0]), float(size[1]))
    cell = cell or max(size) / n
    nx, ny = (max(8, int(round(s / cell))) + 1 for s in size)
    x0, y0 = center[0] - (nx - 1) * cell / 2, center[1] - (ny - 1) * cell / 2
    X, Y = np.meshgrid(x0 + np.arange(nx) * cell, y0 + np.arange(ny) * cell)
    return x0, y0, cell, X, Y


def _erosion_stack(X, Y, cell, relief, seed, outlet_fn, uplift_fn, talus, steps=(45, 16, 5), m=0.48, k=1.0):
    """Coarse to fine erosion. Coarse passes set the drainage plan, fine passes sharpen it."""
    ny, nx = X.shape
    z = None
    for lvl, (div, n) in enumerate(zip((4, 2, 1), steps)):
        sh = (max(9, (ny - 1) // div + 1), max(9, (nx - 1) // div + 1))
        x = np.linspace(X[0, 0], X[0, -1], sh[1]); y = np.linspace(Y[0, 0], Y[-1, 0], sh[0])
        gx, gy = np.meshgrid(x, y); c = (x[-1] - x[0]) / (sh[1] - 1)
        out = outlet_fn(gx, gy); up = uplift_fn(gx, gy)
        w = max(X[0, -1] - X[0, 0], Y[-1, 0] - Y[0, 0])
        if z is None:
            z = relief * 0.05 * (1 + fbm(gx / w * 9, gy / w * 9, 5, seed=seed)) * up
        else:
            z = np.maximum(upsample(z, sh), 0)
        z[out] = 0
        cap = np.tan(np.radians(talus + 7 * fbm(gx / 700, gy / 700, 3, seed=seed + 5)))
        z, d = erode(z, up, out, c, relief, n, seed + lvl, m, k, cap)
    return z, d


def _edges(shape):
    e = np.zeros(shape, bool); e[0], e[-1], e[:, 0], e[:, -1] = True, True, True, True
    return e


def _strata(z, x, y, sl, spacing, amount, seed):
    """Resistant beds: step the profile on slopes steep enough to expose rock."""
    if amount <= 0:
        return z
    tilt = 0.06 * x * np.cos(seed) + 0.06 * y * np.sin(seed) + 0.35 * spacing * fbm(x / 900, y / 900, 3, seed=seed + 40)
    t = (z + tilt) / spacing
    i = np.floor(t); f = t - i
    hard = 0.35 + 0.3 * rand2(i, 0 * i, seed + 41)
    g = np.where(f < hard, f * 0.35, hard * 0.35 + (f - hard) * (1 - hard * 0.35) / (1 - hard))
    return z + (g - f) * spacing * amount * smooth(0.35, 0.8, sl)


def _trough(z, d, area, cell, strength, outlet):
    """Glacial valleys: rounded floors and steep sides around the larger streams."""
    if strength <= 0:
        return z
    A = area.reshape(z.shape)
    big = (A > (0.6e6)) | outlet
    if not big.any():
        return z
    yy, xx = np.indices(z.shape)
    zc = d.carry_up(big, z); xc = d.carry_up(big, xx); yc = d.carry_up(big, yy); Ac = d.carry_up(big, np.minimum(A, 3e7))
    dist = np.hypot(xx - xc, yy - yc) * cell
    w = 70 * (np.nan_to_num(Ac, nan=6e5) / 1e6) ** 0.36
    u = zc + 0.45 * w * (dist / w) ** 2.4
    lower = np.where(np.isnan(u), z, smin(z, u, 25))
    r = blur(np.where(np.isnan(u), z, z * (1 - strength) + np.minimum(lower, z) * strength), 1)
    return np.where(outlet, z, r)


def _finish(x0, y0, cell, z, d, X, Y, layers=None):
    gx, gy = grad(z, cell)
    curv = z - blur(z, 6)
    L = {"flow": np.clip(np.log10(np.maximum(d.area, 1) / cell ** 2).reshape(d.shape) / 4, 0, 1) if d is not None else 0 * z,
         "curv": np.clip(curv / (0.6 * cell), -1, 1)}
    L["flow"] = upsample(L["flow"], z.shape).clip(0, 1) if L["flow"].shape != z.shape else L["flow"]
    L.update(layers or {})
    return Field(x0, y0, cell, z, L)


def _double(X, Y, cell):
    sh = (2 * X.shape[0] - 1, 2 * X.shape[1] - 1)
    x = np.linspace(X[0, 0], X[0, -1], sh[1]); y = np.linspace(Y[0, 0], Y[-1, 0], sh[0])
    return (*np.meshgrid(x, y), cell / 2, sh)


def _axis_dist(axis, X, Y, cell):
    pts, _ = resample(axis, max(cell, 20))
    if pts.shape[1] == 2:
        pts = np.c_[pts, np.zeros(len(pts))]
    d, s, side, i, t = polyline_query(X, Y, pts)
    z = pts[i, 2] * (1 - t) + pts[i + 1, 2] * t
    return d.reshape(X.shape), z.reshape(X.shape), (d * side).reshape(X.shape), s.reshape(X.shape)


@_cached
def mountains(size=(8000, 8000), center=(0, 0), relief=1200, base=0, axis=None, axis_width=250, glacial=0.4,
              strata=0.3, talus_deg=38, cell=None, seed=0):
    x0, y0, c, X, Y = _grid(size, center, cell)
    w = max(np.ptp(X), np.ptp(Y))
    warp = lambda x, y: (x + 0.35 * axis_width * fbm(x / 1100, y / 1100, 3, seed=seed + 1),
                         y + 0.35 * axis_width * fbm(x / 1100, y / 1100, 3, seed=seed + 2))

    def outlet(x, y):
        if axis is None:
            return _edges(x.shape)
        d = _axis_dist(axis, *warp(x, y), c)[0]
        return d < max(axis_width * 0.5, 0.75 * abs(x[0, 1] - x[0, 0]))

    def uplift(x, y):
        u = 0.75 + 0.55 * fbm(x / w * 3.1, y / w * 3.1, 3, seed=seed + 3)
        if axis is not None:
            d = _axis_dist(axis, *warp(x, y), c)[0]
            u = u * (0.25 + 0.75 * smooth(axis_width * 0.5, axis_width * 0.5 + 0.18 * w, d))
        return np.maximum(u, 0.08)
    z, d = _erosion_stack(X, Y, c, relief, seed, outlet, uplift, talus_deg)
    out = outlet(X, Y)
    z = _trough(z, d, d.area, c, glacial, out)
    X2, Y2, c2, sh = _double(X, Y, c)
    z = np.maximum(upsample(z, sh), 0)
    gx, gy = grad(z, c2)
    z = _strata(z, X2, Y2, np.hypot(gx, gy), 65, strata, seed)
    z, moved = relax(z, c2, np.tan(np.radians(talus_deg + 14)), 8)
    floor = 0.0
    if axis is not None and np.asarray(axis).shape[1] > 2:   # follow the long profile of the valley, fading outwards
        da, za, _, _ = _axis_dist(axis, X2, Y2, c)
        za = blur(za, 12)
        floor = za - base
    z = z + base + floor + 3.0 * fbm(X2 / 240, Y2 / 240, 4, seed=seed + 9)
    return _finish(x0, y0, c2, z, d, X2, Y2, {"sediment": np.clip(moved / 2, 0, 1)})


@_cached
def hills(size=(4000, 4000), center=(0, 0), relief=80, base=0, cell=None, seed=0):
    x0, y0, c, X, Y = _grid(size, center, cell, 256)
    w = max(np.ptp(X), np.ptp(Y))
    z, d = _erosion_stack(X, Y, c, relief, seed, lambda x, y: _edges(x.shape),
                          lambda x, y: np.maximum(0.1, 0.8 + 0.6 * fbm(x / w * 4, y / w * 4, 3, seed=seed + 3)),
                          24, steps=(30, 10, 3), m=0.4)
    z = blur(z, 5) + 0.02 * relief * fbm(X / 130, Y / 130, 4, seed=seed + 8)
    return _finish(x0, y0, c, z + base, d, X, Y)


@_cached
def fjord(axis, size=(8000, 8000), center=(0, 0), half_width=450, wall=900, depth=250, relief=500, buttress=0.5,
          cell=None, seed=0):
    x0, y0, c, X, Y = _grid(size, center, cell)
    w = max(np.ptp(X), np.ptp(Y))
    # 1. river landscape on the old plateau, draining to the fjord line
    z, d = _erosion_stack(X, Y, c, relief + 0.55 * wall, seed,
                          lambda x, y: _axis_dist(axis, x, y, c)[0] < max(60, 0.8 * abs(x[0, 1] - x[0, 0])),
                          lambda x, y: np.maximum(0.15, 0.8 + 0.5 * fbm(x / w * 3, y / w * 3, 3, seed=seed + 3)), 34)
    out = _axis_dist(axis, X, Y, c)[0] < 60
    z = _trough(z, d, d.area, c, 0.8, out)
    X2, Y2, c2, sh = _double(X, Y, c)
    z = np.maximum(upsample(z, sh), 0)
    da, za, sd, st = _axis_dist(axis, X2, Y2, c)
    # lift into a plateau so that tributary valleys are left hanging above the trough
    up = 0.45 * wall * smooth(half_width * 0.6, half_width * 2.2, da) + z
    # 2. trough: the glacier removes everything below a U profile, spurs are planed but not erased
    side = np.where(sd >= 0, 0.0, 5000.0)
    spur = fbm(st / 620 + side, da / 2600, 4, seed=seed + 11)
    e = da - half_width * (1 + 0.16 * perlin(st / 1500, side, seed + 12)) + buttress * 150 * spur
    face = np.tan(np.radians(63 + 9 * perlin(st / 420, side + 3, seed + 13)))
    foot = 28 * np.tanh(np.maximum(e, 0) / 55)                             # talus apron and shore bench
    prof = np.where(e > 0, foot + np.maximum(e - 45, 0) * face * smooth(0, 160, e), 0)
    zz = smin(up, prof, 45)
    zz = np.where(e > 0, np.maximum(zz, 0.8 * np.tanh(np.maximum(e, 0) / 6)), zz)
    bed = -depth * (1 - np.clip(1 + e / np.maximum(half_width, 1), 0, 1) ** 2.6)
    zz = np.where(e <= 0, bed, zz)
    gx, gy = grad(zz, c2); sl = np.hypot(gx, gy)
    zz = np.where(e > 0, _strata(zz, X2, Y2, sl, 90, 0.35, seed), zz)
    zr, moved = relax(zz, c2, np.tan(np.radians(66)), 6)
    zz = np.where(e > 0, zr, zz) + 2.5 * fbm(X2 / 190, Y2 / 190, 4, seed=seed + 9) * smooth(10, 80, e)
    return _finish(x0, y0, c2, zz, d, X2, Y2, {"sediment": np.clip(moved / 2, 0, 1), "shore": e})


@_cached
def coast(shore, size=(5000, 5000), center=(0, 0), land_side="left", kind="cliff", cliff=60, relief=250, shelf=40,
          cell=None, seed=0):
    if kind not in ("cliff", "beach", "rocky"):
        raise ValueError("kind must be cliff, beach or rocky")
    x0, y0, c, X, Y = _grid(size, center, cell)
    w = max(np.ptp(X), np.ptp(Y)); sgn = -1.0 if land_side == "left" else 1.0
    # extend the shoreline past the map so the ends do not curl round
    p = np.asarray(shore, float)[:, :2]
    a, b = p[0] - p[1], p[-1] - p[-2]
    p = np.r_[[p[0] + a / np.linalg.norm(a) * 3 * w], p, [p[-1] + b / np.linalg.norm(b) * 3 * w]]
    pts = np.concatenate([p[:1], resample(p[1:-1], max(c, 20))[0], p[-1:]])

    def sdist(x, y):
        d, s, side, _, _ = polyline_query(x, y, pts)
        return (d * side * sgn).reshape(x.shape), s.reshape(x.shape)
    rough = {"cliff": 60, "rocky": 40, "beach": 10}[kind]
    z, d = _erosion_stack(X, Y, c, relief, seed, lambda x, y: sdist(x, y)[0] < 0.7 * abs(x[0, 1] - x[0, 0]),
                          lambda x, y: np.maximum(0.12, 0.7 + 0.6 * fbm(x / w * 4, y / w * 4, 3, seed=seed + 3))
                          * (0.3 + 0.7 * smooth(0, 0.25 * w, sdist(x, y)[0])), 33, steps=(32, 12, 4))
    X2, Y2, c2, sh = _double(X, Y, c)
    z = blur(np.maximum(upsample(z, sh), 0), 1)
    sd, st = sdist(X2, Y2)
    head = fbm(st / 330, 0 * st, 3, seed=seed + 20) + 0.45 * fbm(X2 / 90, Y2 / 90, 3, seed=seed + 21)
    valley = 1 - smooth(0.05, 0.3, blur(z, 14) / max(relief, 1))            # bays where streams reach the sea
    e = sd + rough * (head - 0.35 * valley * (kind != "beach"))
    if kind == "beach":
        berm = 2.6 * smooth(0, 34, e) + 3.2 * np.exp(-((e - 62) / 17) ** 2) * (0.7 + 0.5 * fbm(st / 45, e / 45, 3, seed=seed + 22))
        land = berm + z * smooth(45, 220, e)
        sea = -0.11 * np.maximum(-e, 0) ** (2 / 3) - 0.9 * np.exp(-((e + 75) / 16) ** 2) * -1 * smooth(0, 60, -e)
    elif kind == "cliff":
        top = z + cliff * (0.8 + 0.35 * fbm(X2 / 420, Y2 / 420, 3, seed=seed + 23)) * smooth(-60, 90, e)
        face = np.tan(np.radians(70 + 8 * perlin(st / 160, 0 * st, seed + 24)))
        land = smin(top, 1.2 * np.tanh(np.maximum(e, 0) / 8) + np.maximum(e - 14, 0) * face, 9)
        sea = -0.5 - 2.6 * smooth(0, 45, -e) + 1.1 * fbm(X2 / 24, Y2 / 24, 3, seed=seed + 25, ridged=True) * smooth(70, 5, -e)
    else:
        land = smin(z + 14 * smooth(0, 120, e), np.maximum(e, 0) * 0.62, 6)
        sea = -0.18 * np.maximum(-e, 0) + 1.5 * fbm(X2 / 30, Y2 / 30, 3, seed=seed + 25, ridged=True) * smooth(90, 0, -e)
    off = np.maximum(-e, 0)
    sea = sea - shelf * smooth(20, 900, off) - 0.018 * np.maximum(off - 900, 0) \
        + 0.06 * shelf * fbm(X2 / 300, Y2 / 300, 4, seed=seed + 26) * smooth(80, 400, off)
    # ease through the waterline: keeps z=0 exactly on e=0
    zz = np.where(e > 0, land, np.minimum(sea, 0) - 0.02)
    sand = smooth(-400, -5, e) * smooth(95, 45, e) if kind == "beach" else smooth(5, -60, e) * 0.6
    return _finish(x0, y0, c2, zz, d, X2, Y2, {"sand": sand, "shore": e})


def dunes(size=(4000, 4000), center=(0, 0), kind="transverse", height=25, spacing=260, wind_deg=20, base=0, cell=None, seed=0):
    x0, y0, c, X, Y = _grid(size, center, cell, 768)
    a = np.radians(wind_deg); u, v = X * np.cos(a) + Y * np.sin(a), -X * np.sin(a) + Y * np.cos(a)
    T33 = np.tan(np.radians(33))

    def train(L, H, s):                                                     # wavy transverse crests
        uu = u + 0.55 * L * fbm(v / (2.6 * L), u / (7 * L), 3, seed=s) + 0.12 * L * np.abs(perlin(v / (0.9 * L), u / (4 * L), s + 1))
        ph = uu / L; n = np.floor(ph); f = ph - n
        h = H * np.clip(0.72 + 0.75 * fbm(v / (2.2 * L) + 31.7 * n, 0 * v, 2, seed=s + 2), 0.12, 1.25)
        lee = h / (T33 * L); cr = 0.93 - lee
        wind = h * (0.5 - 0.5 * np.cos(np.pi * np.clip((f - 0.06) / (cr - 0.06), 0, 1))) ** 0.9
        return np.where(f < cr, wind, np.maximum(0, h - (f - cr) * L * T33))
    if kind == "transverse":
        z = train(spacing, height, seed)
    elif kind == "barchan":
        z = np.zeros_like(u)
        for lay in range(2):
            S = spacing * (1.0 if lay == 0 else 0.62); pu, pv = u / (1.5 * S), v / S + lay * 0.37
            iu, iv = np.floor(pu), np.floor(pv)
            for i in (-1, 0, 1):
                for j in (-1, 0, 1):
                    ci, cj = iu + i, iv + j; r = lambda k: rand2(ci, cj, seed + 7 * k + 100 * lay)
                    W = S * (0.24 + 0.22 * r(1)); H = height * (W / (0.46 * spacing)) * (r(2) < 0.72)
                    qu = (pu - ci - 0.2 - 0.6 * r(3)) * 1.5 * S; qv = (pv - cj - 0.2 - 0.6 * r(4)) * S / W
                    prof = np.maximum(1 - qv * qv, 0) ** 1.1
                    uc = 1.25 * W * qv * qv * (1 + 0.25 * np.sign(qv) * (r(5) - 0.5))
                    q = qu - uc; Lw = 1.9 * W * np.sqrt(prof + 0.02)
                    up = H * prof * np.maximum(1 - (np.minimum(q, 0) / Lw) ** 2, 0)
                    z = np.maximum(z, np.where(q < 0, up, np.maximum(H * prof - q * T33, 0)))
    elif kind == "linear":
        vv = v + 0.22 * spacing * fbm(u / (2.4 * spacing), v / (5 * spacing), 3, seed=seed)
        ph = vv / spacing; n = np.floor(ph); f = ph - n
        m = 0.5 + 0.13 * np.sin(TAU * (u / (1.5 * spacing) + rand2(n, 0 * n, seed + 1)))
        h = height * np.clip(0.8 + 0.5 * fbm(u / (1.8 * spacing) + 17 * n, 0 * u, 2, seed=seed + 2), 0.25, 1.2)
        t = np.where(f < m, f / m, (1 - f) / (1 - m)); z = h * smooth(0.12, 1.75, t) * 1.6
    elif kind == "star":
        S = spacing; pu, pv = u / S, v / S; iu, iv = np.floor(pu), np.floor(pv); z = np.zeros_like(u)
        for i in (-1, 0, 1):
            for j in (-1, 0, 1):
                ci, cj = iu + i, iv + j; r = lambda k: rand2(ci, cj, seed + 13 * k)
                qx, qy = (pu - ci - 0.25 - 0.5 * r(1)) * S, (pv - cj - 0.25 - 0.5 * r(2)) * S
                R = np.hypot(qx, qy); th = np.arctan2(qy, qx) + 0.8 * R / S; H = height * (0.55 + 0.45 * r(3))
                arms = np.abs(((th / TAU * 4 + r(4)) % 1) - 0.5) * 2 * TAU / 8 * R      # arc distance to an arm crest
                z = np.maximum(z, np.maximum(H * (1 - R / (0.72 * S)), 0) ** 1.05 - arms * 0.42)
    else:
        raise ValueError("kind must be transverse, barchan, linear or star")
    body = smooth(0.05 * height, 0.5 * height, z)
    if spacing / 7 > 3 * c:                                                 # smaller dunes ride on the windward side
        z = z + body * train(spacing / 7, height / 11, seed + 50)
    z, _ = relax(z, c, np.tan(np.radians(33.5)), 25)
    z = z + 0.05 * height * fbm(X / (3.5 * spacing), Y / (3.5 * spacing), 3, seed=seed + 60)
    f = _finish(x0, y0, c, z + base, None, X, Y, {"sand": np.ones_like(z)})
    return f


def lava_field(size=(3000, 3000), center=(0, 0), relief=5, lobe=55, base=0, age=0.5, hinter=None, cell=None, seed=0):
    x0, y0, c, X, Y = _grid(size, center, cell, 768)
    under = 0 * X + base + 0.8 * relief * fbm(X / (12 * lobe), Y / (12 * lobe), 4, seed=seed)
    if hinter is not None:
        under = under + hinter.sample(X, Y)
        gx, gy = grad(blur(hinter.sample(X, Y), 30), c); a = np.arctan2(-gy.mean(), -gx.mean())
    else:
        a = rand2(seed, 1) * TAU
    u, v = X * np.cos(a) + Y * np.sin(a), -X * np.sin(a) + Y * np.cos(a)
    z = np.zeros_like(X); edge_all = np.ones_like(X)
    for k, (S, T) in enumerate(((2.6, 0.5), (1.4, 0.33), (0.8, 0.22))):     # later flows lie over earlier ones
        L = lobe * S
        wu = u + 0.45 * L * fbm(u / L, v / L, 4, seed=seed + 10 * k + 1); wv = v + 0.45 * L * fbm(u / L, v / L, 4, seed=seed + 10 * k + 2)
        f1, f2, cid, _, _ = worley(wu / (1.9 * L), wv / L, seed + 10 * k + 3)
        inside = f2 - f1; pres = cell_rand(cid, 5) < 0.72
        m = 1 - np.exp(-np.maximum(inside, 0) * L / (0.09 * L + 2.0))         # steep rounded flow front
        z += pres * T * relief * m * (0.6 + 0.8 * cell_rand(cid, 6)); edge_all = np.minimum(edge_all, np.where(pres, m, 1))
    ridge = fbm(u / (0.32 * lobe), v / (1.1 * lobe), 3, seed=seed + 41, ridged=True)
    z += 0.13 * relief * ridge * edge_all
    f1, _, cid, ox, oy = worley(X / (3.1 * lobe), Y / (3.1 * lobe), seed + 50)   # tumuli: domes split along the crest
    r = f1 * 3.1 * lobe / (0.42 * lobe * (0.6 + 0.8 * cell_rand(cid, 1))); th = cell_rand(cid, 2) * np.pi
    split = np.abs(ox * np.cos(th) + oy * np.sin(th)) * 3.1 * lobe
    dome = np.sqrt(np.maximum(1 - r * r, 0)) * (cell_rand(cid, 3) < 0.6)
    z += 0.55 * relief * dome - 0.45 * relief * dome * np.exp(-(split / max(1.3, 0.7 * c)) ** 2)
    z = blur(z, int(round(2 * age)))
    z = under + z
    return _finish(x0, y0, c, z, None, X, Y, {"age": np.full_like(z, age), "lobe_edge": 1 - edge_all})


def snow_field(size=(3000, 3000), center=(0, 0), relief=30, base=0, wind_deg=20, cell=None, seed=0):
    x0, y0, c, X, Y = _grid(size, center, cell, 512)
    w = max(np.ptp(X), np.ptp(Y)); a = np.radians(wind_deg)
    u, v = X * np.cos(a) + Y * np.sin(a), -X * np.sin(a) + Y * np.cos(a)
    g = relief * (0.5 + 0.6 * fbm(X / w * 4, Y / w * 4, 5, gain=0.42, seed=seed))
    # drift tails: the surface follows hollows only as fast as wind can fill them
    s = blur(g, 14) * 0.7 + blur(g, 3) * 0.3
    ph = u / 85 + 0.8 * fbm(v / 190, u / 400, 3, seed=seed + 3); f = ph - np.floor(ph)
    drift = np.where(f < 0.78, smooth(0, 0.78, f), 1 - smooth(0.78, 1, f)) * np.clip(0.5 + fbm(u / 160, v / 160, 2, seed=seed + 4), 0, 1.2)
    return _finish(x0, y0, c, base + s + 0.7 * drift, None, X, Y, {"snowpack": np.ones_like(s)})


def plain(size=(3000, 3000), center=(0, 0), base=0, relief=1.5, cell=None, seed=0):
    x0, y0, c, X, Y = _grid(size, center, cell, 192)
    return _finish(x0, y0, c, base + relief * fbm(X / 420, Y / 420, 4, seed=seed), None, X, Y)
