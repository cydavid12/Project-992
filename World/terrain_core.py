"""Numpy building blocks for World/terrain*.py and water.py: noise, polylines, river erosion, talus.
No Blender imports. Every function is deterministic for a given seed."""
import heapq
import numpy as np

TAU = 2 * np.pi
U32 = np.uint32


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def smin(a, b, k):
    """Polynomial smooth minimum; k is the blend size in output units (k=0 is a hard min)."""
    k = np.maximum(k, 1e-6)
    h = np.maximum(k - np.abs(a - b), 0) / k
    return np.minimum(a, b) - h * h * k * 0.25


def smax(a, b, k):
    return -smin(-a, -b, k)


@np.errstate(over="ignore")
def hash2(ix, iy, seed=0):
    h = (np.asarray(ix).astype(np.int64) & 0xFFFFFFFF).astype(U32) * U32(0x8DA6B343)
    h = h ^ ((np.asarray(iy).astype(np.int64) & 0xFFFFFFFF).astype(U32) * U32(0xD8163841))
    h = h ^ U32((int(seed) * 0x9E3779B1 + 0x7F4A7C15) & 0xFFFFFFFF)
    h = (h ^ (h >> U32(15))) * U32(0x2C1B3C6D)
    h = (h ^ (h >> U32(12))) * U32(0x297A2D39)
    return h ^ (h >> U32(15))


def rand2(ix, iy, seed=0):
    """Uniform 0..1 per integer lattice point."""
    return hash2(ix, iy, seed).astype(np.float64) * (1.0 / 4294967296.0)


_ANG = np.arange(64) * TAU / 64
_GX, _GY = np.cos(_ANG).astype(np.float32), np.sin(_ANG).astype(np.float32)


def perlin(x, y, seed=0):
    """Gradient noise, roughly -1..1, C2 continuous."""
    x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float))
    fx, fy = np.floor(x), np.floor(y)
    ix, iy = fx.astype(np.int64), fy.astype(np.int64)
    u, v = (x - fx).astype(np.float32), (y - fy).astype(np.float32)

    def corner(dx, dy):
        g = (hash2(ix + dx, iy + dy, seed) >> U32(26)).astype(np.intp)
        return _GX[g] * (u - dx) + _GY[g] * (v - dy)
    su, sv = u * u * u * (u * (u * 6 - 15) + 10), v * v * v * (v * (v * 6 - 15) + 10)
    a, b, c, d = corner(0, 0), corner(1, 0), corner(0, 1), corner(1, 1)
    ab = a + su * (b - a)
    return 1.5 * (ab + sv * (c + su * (d - c) - ab))


_RC, _RS = np.cos(0.63), np.sin(0.63)


def fbm(x, y, octaves=5, gain=0.5, lac=2.03, seed=0, ridged=False):
    x, y = np.asarray(x, float), np.asarray(y, float)
    out, amp, norm = 0.0, 1.0, 0.0
    for o in range(octaves):
        n = perlin(x, y, seed + o * 17)
        if ridged:
            n = 1 - 2 * np.minimum(np.abs(n) * 1.6, 1.0)
        out = out + amp * n
        norm += amp
        amp *= gain
        x, y = (x * _RC - y * _RS) * lac + 13.7, (x * _RS + y * _RC) * lac - 7.1
    return out / norm


def worley(x, y, seed=0, jitter=0.95):
    """Returns F1, F2, cell id hash (uint32), offset from the nearest site (dx, dy). Unit cells."""
    x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float))
    fx, fy = np.floor(x), np.floor(y)
    ix, iy = fx.astype(np.int64), fy.astype(np.int64)
    u, v = x - fx, y - fy
    f1 = np.full(x.shape, 9.0); f2 = f1.copy()
    cid = np.zeros(x.shape, U32); ox = np.zeros(x.shape); oy = np.zeros(x.shape)
    for j in (-1, 0, 1):
        for i in (-1, 0, 1):
            h = hash2(ix + i, iy + j, seed)
            px = i + 0.5 + jitter * ((h & U32(0xFFFF)).astype(float) / 65535 - 0.5) - u
            py = j + 0.5 + jitter * ((h >> U32(16)).astype(float) / 65535 - 0.5) - v
            d = np.sqrt(px * px + py * py)
            near = d < f1
            f2 = np.where(near, f1, np.minimum(f2, d))
            f1 = np.where(near, d, f1)
            cid = np.where(near, h, cid)
            ox, oy = np.where(near, -px, ox), np.where(near, -py, oy)
    return f1, f2, cid, ox, oy


def cell_rand(cid, k=0):
    """0..1 value from a worley id; different k gives independent values."""
    return rand2(cid.astype(np.int64), np.full(cid.shape, k, np.int64), 911)


def facets(x, y, seed=0, tilt=0.5):
    """Broken-rock relief: every joint block has its own tilted plane and offset. About -0.7..0.7, unit cells."""
    f1, f2, cid, ox, oy = worley(x, y, seed)
    a = cell_rand(cid, 1) * TAU
    s = tilt * cell_rand(cid, 2)
    h = (cell_rand(cid, 3) - 0.5) * 0.7 + s * (np.cos(a) * ox + np.sin(a) * oy)
    return h - 0.35 * (1 - smooth(0.0, 0.09, f2 - f1))


def gullies(x, y, gx, gy, wavelengths, weight, seed=0, strength=1.0):
    """Slope-aligned branching gullies that add drainage between the macro cells.
    gx, gy macro gradient. weight(wl) -> 0..1 array. Returns dz."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    gx, gy = gx.copy(), gy.copy()
    dz = np.zeros(x.shape)
    for o, wl in enumerate(wavelengths):
        w = weight(wl)
        if not np.any(w > 0):
            continue
        sl = np.hypot(gx, gy) + 1e-9
        sx, sy = -gy / sl, gx / sl                       # along the contour: stripes run downhill
        px, py = x / (wl * 1.15), y / (wl * 1.15)
        fx, fy = np.floor(px), np.floor(py)
        ix, iy = fx.astype(np.int64), fy.astype(np.int64)
        c = np.zeros(x.shape); s = np.zeros(x.shape); tot = np.full(x.shape, 1e-9)
        for j in (-1, 0, 1):
            for i in (-1, 0, 1):
                h = hash2(ix + i, iy + j, seed + 71 * o)
                qx = px - fx - i - 0.15 - 0.7 * (h & U32(0xFFFF)).astype(float) / 65535
                qy = py - fy - j - 0.15 - 0.7 * (h >> U32(16)).astype(float) / 65535
                g = np.maximum(0, 1 - (qx * qx + qy * qy) / 1.3) ** 3
                ph = TAU * 1.15 * (qx * sx + qy * sy)
                c += g * np.cos(ph); s += g * np.sin(ph); tot += g
        c /= tot; s /= tot
        act = np.minimum(sl, 1.3) * smooth(0.05, 0.35, sl)
        a = strength * 0.105 * wl * act * w
        dz += a * (c - 0.25 * c * c)                     # sharp-ish interfluves, flatter beds
        k = -a * s * TAU / wl
        gx = gx + k * sx; gy = gy + k * sy
    return dz


# ---------------------------------------------------------------- polylines

def arclen(p):
    p = np.asarray(p, float)
    return np.r_[0, np.cumsum(np.linalg.norm(np.diff(p[:, :2], axis=0), axis=1))]


def resample(points, step, max_linear=6.5):
    """Centreline at about `step` metres. Dense input is kept linear; sparse control points get
    a chord-length Hermite curve. Returns points (n, dims) and stations measured on the curve."""
    p = np.asarray(points, float)
    p = p[np.r_[True, np.linalg.norm(np.diff(p[:, :2], axis=0), axis=1) > 1e-6]]
    if len(p) < 2:
        raise ValueError("polyline needs two distinct points")
    s = arclen(p)
    if np.max(np.diff(s)) > max_linear and len(p) > 2:
        ds = np.diff(s)[:, None]
        d = np.diff(p, axis=0) / ds
        m = np.empty_like(p)
        m[1:-1] = (d[:-1] * ds[1:] + d[1:] * ds[:-1]) / (ds[1:] + ds[:-1])
        m[0], m[-1] = 1.5 * d[0] - 0.5 * m[1], 1.5 * d[-1] - 0.5 * m[-2]
        q = np.arange(0, s[-1] - 1e-6, min(step, 2.0)); q = np.r_[q, s[-1]]
        i = np.clip(np.searchsorted(s, q, "right") - 1, 0, len(ds) - 1)
        h = ds[i]; t = (q - s[i])[:, None] / h
        p = ((2*t**3 - 3*t**2 + 1) * p[i] + (t**3 - 2*t**2 + t) * h * m[i]
             + (-2*t**3 + 3*t**2) * p[i + 1] + (t**3 - t**2) * h * m[i + 1])
        s = arclen(p)
    n = max(1, int(np.ceil(s[-1] / step)))
    q = np.linspace(0, s[-1], n + 1)
    return np.stack([np.interp(q, s, p[:, k]) for k in range(p.shape[1])], 1), q


def polyline_query(x, y, pts, chunk=300_000):
    """Nearest point on a polyline. Returns distance, station, side (+1 right of travel), index, t."""
    x, y = np.asarray(x, float).ravel(), np.asarray(y, float).ravel()
    a, b = pts[:-1, :2], pts[1:, :2]
    d = b - a; L2 = np.maximum((d * d).sum(1), 1e-12); s = arclen(pts)
    out = [np.empty(x.shape) for _ in range(5)]
    step = max(1, chunk // len(a))
    for k in range(0, len(x), step):
        X, Y = x[k:k+step, None] - a[:, 0], y[k:k+step, None] - a[:, 1]
        t = np.clip((X * d[:, 0] + Y * d[:, 1]) / L2, 0, 1)
        D = (X - t * d[:, 0]) ** 2 + (Y - t * d[:, 1]) ** 2
        i = D.argmin(1); r = np.arange(len(i)); ti = t[r, i]
        sd = X[r, i] * d[i, 1] - Y[r, i] * d[i, 0]
        for o, v in zip(out, (np.sqrt(D[r, i]), s[i] + ti * np.sqrt(L2[i]), np.where(sd >= 0, 1.0, -1.0), i, ti)):
            o[k:k+step] = v
    out[3] = out[3].astype(int)
    return out


# ---------------------------------------------------------------- grids

def upsample(z, shape):
    """Cubic (Catmull-Rom) resize where corner samples stay on the corners."""
    def axis(a, n):
        m = a.shape[0]
        t = np.linspace(0, m - 1, n); i = np.minimum(t.astype(int), m - 2); f = (t - i)[:, None]
        p0, p1, p2, p3 = (a[np.clip(i + k, 0, m - 1)] for k in (-1, 0, 1, 2))
        return p1 + 0.5*f*(p2 - p0 + f*(2*p0 - 5*p1 + 4*p2 - p3 + f*(3*(p1 - p2) + p3 - p0)))
    return axis(axis(z, shape[0]).T, shape[1]).T


def blur(z, n=1):
    for _ in range(n):
        p = np.pad(z, 1, mode="edge")
        z = (p[:-2] + 2 * p[1:-1] + p[2:]) / 4
        z = (z[:, :-2] + 2 * z[:, 1:-1] + z[:, 2:]) / 4
    return z


NB = [(-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)]


def fill_pits(z, outlet, eps=1e-3):
    """Priority flood (Barnes): every cell drains to an outlet."""
    ny, nx = z.shape
    W = nx + 2
    done = np.pad(outlet, 1, constant_values=True).ravel().tolist()
    f = np.pad(z, 1, constant_values=-np.inf).ravel().tolist()
    heap = [(f[i], i) for i in np.flatnonzero(np.pad(outlet, 1, constant_values=False).ravel()).tolist()]
    if not heap:
        raise ValueError("drainage needs at least one outlet cell")
    heapq.heapify(heap)
    off = [dy * W + dx for dy, dx in NB]
    pop, push = heapq.heappop, heapq.heappush
    while heap:
        h, i = pop(heap)
        h += eps
        for o in off:
            j = i + o
            if not done[j]:
                done[j] = True
                if f[j] < h:
                    f[j] = h
                push(heap, (f[j], j))
    return np.array(f).reshape(ny + 2, W)[1:-1, 1:-1]


class Drainage:
    """Single-receiver flow tree with cells grouped by depth, so passes are vectorised."""
    def __init__(self, z, outlet, cell, rng=None):
        ny, nx = z.shape; n = ny * nx
        f = fill_pits(z, outlet, eps=1e-4 * cell)
        p = np.pad(f, 1, constant_values=np.inf)
        idx = np.arange(n).reshape(ny, nx)
        best = np.zeros((ny, nx)); rec = idx.copy(); dist = np.full((ny, nx), cell, float)
        for dy, dx in NB:
            L = cell * np.hypot(dx, dy)
            s = (f - p[1+dy:1+dy+ny, 1+dx:1+dx+nx]) / L
            if rng is not None:                          # breaks the 45 degree grid bias
                s = s * rng.uniform(0.72, 1.28, s.shape)
            m = s > best
            best = np.where(m, s, best); rec = np.where(m, idx + dy * nx + dx, rec); dist = np.where(m, L, dist)
        rec = np.where(outlet, idx, rec).ravel()
        self.rec, self.dist, self.shape = rec, dist.ravel(), z.shape
        depth = (rec != np.arange(n)).astype(np.int64); r = rec.copy()
        while True:                                      # pointer jumping
            nd = depth + depth[r]
            if np.array_equal(nd, depth):
                break
            depth, r = nd, r[r]
        order = np.argsort(depth, kind="stable")
        cuts = np.searchsorted(depth[order], np.arange(1, depth.max() + 2))
        self.levels = [order[a:b] for a, b in zip(cuts[:-1], cuts[1:])]
        A = np.full(n, cell * cell, float)
        for lv in reversed(self.levels):
            np.add.at(A, rec[lv], A[lv])
        self.area = A

    def carry_up(self, mask, value):
        """For each cell, `value` at the first downstream cell in mask (itself included), else nan."""
        v = np.where(mask.ravel(), np.asarray(value, float).ravel(), np.nan)
        for lv in self.levels:
            q = lv[np.isnan(v[lv])]
            v[q] = v[self.rec[q]]
        return v.reshape(self.shape)


def erode(z, uplift, outlet, cell, relief, steps, seed=0, m=0.48, k=1.0, max_slope=None, ref=99.5):
    """Uplift against river incision (implicit stream power), rescaled to `relief`, with a threshold hillslope.
    z is height above the local base level; outlets keep their height."""
    rng = np.random.default_rng(seed)
    U = uplift.ravel().copy(); fixed = outlet.ravel()
    cap = None if max_slope is None else (np.zeros(z.size) + np.ravel(max_slope))
    d = None
    for _ in range(steps):
        d = Drainage(z, outlet, cell, rng)
        F = k * (d.area / 1e6) ** m / (d.dist / 1000.0)
        z0 = z.ravel(); q = np.where(fixed, z0, z0 + U * 0.25)
        for lv in d.levels:
            r = d.rec[lv]; f = F[lv]
            v = (q[lv] + f * q[r]) / (1 + f)
            q[lv] = v if cap is None else np.minimum(v, q[r] + cap[lv] * d.dist[lv])
        top = np.percentile(q[~fixed], ref)
        if top > 1e-6:
            q = np.where(fixed, q, q * (relief / top))
            U = U * np.clip(relief / top, 0.5, 2.0)
        z = q.reshape(z.shape)
    return z, d


def relax(z, cell, max_slope, steps=30, rate=0.22, keep=None):
    """Talus: material steeper than max_slope slides to lower neighbours."""
    ny, nx = z.shape; z = z.copy(); z0 = z.copy()
    for _ in range(steps):
        dz = np.zeros_like(z)
        for dy, dx in ((0, 1), (1, 0), (1, 1), (1, -1)):
            L = cell * np.hypot(dx, dy)
            a = (slice(0, ny - dy), slice(max(0, -dx), nx - max(0, dx)))
            b = (slice(dy, ny), slice(max(0, dx), nx - max(0, -dx)))
            d = z[a] - z[b]
            lim = max_slope * L if np.isscalar(max_slope) else 0.5 * (max_slope[a] + max_slope[b]) * L
            f = np.where(np.abs(d) > lim, (d - np.sign(d) * lim) * rate * (cell / L), 0)
            dz[a] -= f; dz[b] += f
        z += dz if keep is None else dz * keep
    return z, z - z0


def grad(z, cell):
    gy, gx = np.gradient(z, cell)
    return gx, gy
