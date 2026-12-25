"""The shore as a physical model: waves of the same sea run over the real depth map, so shoaling, refraction, sheltering behind stacks, breaking,
run-up, backwash, drying sand and drifting foam are results, not drawings. Needs numba (system Python, not Blender's).

Depth-integrated Boussinesq equations (Peregrine dispersion), finite volumes with hydrostatic reconstruction and HLL fluxes, wetting and drying,
hybrid breaking (dispersion is switched off in a breaking front, which then travels as a bore). Grid [iy, ix]: x runs toward the shore, y along it."""
import math
import os

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")            # two thread pools on the same cores wait for each other
import numpy as np
from numba import njit, prange

G = 9.81
DRY = 1e-3


@njit(inline="always")
def _lim(a, b):                                                    # van Leer: keeps crests, no new extremes
    return 2 * a * b / (a + b) if a * b > 0 else 0.0


@njit(inline="always")
def _hll(hl, ul, vl, hr, ur, vr):
    cl, cr = math.sqrt(G * hl), math.sqrt(G * hr)
    if hl <= DRY and hr <= DRY:
        return 0.0, 0.0, 0.0
    us, cs = .5 * (ul + ur) + cl - cr, .5 * (cl + cr) + .25 * (ul - ur)
    sl = (ur - 2 * cr) if hl <= DRY else min(ul - cl, us - cs); sr = (ul + 2 * cl) if hr <= DRY else max(ur + cr, us + cs)
    ql, qr = hl * ul, hr * ur
    if sl >= 0:
        return ql, ql * ul + .5 * G * hl * hl, ql * vl
    if sr <= 0:
        return qr, qr * ur + .5 * G * hr * hr, qr * vr
    i = 1 / (sr - sl); m = (sr * ql - sl * qr + sl * sr * (hr - hl)) * i
    return m, (sr * (ql * ul + .5 * G * hl * hl) - sl * (qr * ur + .5 * G * hr * hr) + sl * sr * (qr - ql)) * i, m * (vl if m > 0 else vr)


@njit(inline="always")
def _face(hA, zA, uA, vA, hB, zB, uB, vB, hC, zC, uC, vC, hD, zD, uD, vD):
    """Flux through the face between cells B and C: (mass, momentum for the B side, for the C side, transverse), bed terms included."""
    if hB <= DRY and hC <= DRY:
        return 0.0, 0.0, 0.0, 0.0
    wB, wC = hB + zB, hC + zC; hl, wl, hr, wr = hB, wB, hC, wC; m = hB > DRY and hC > DRY
    if m and hA > DRY:
        hl += .5 * _lim(hB - hA, hC - hB); wl += .5 * _lim(wB - hA - zA, wC - wB)
    if m and hD > DRY:
        hr -= .5 * _lim(hC - hB, hD - hC); wr -= .5 * _lim(wC - wB, hD + zD - wC)
    zl, zr = wl - hl, wr - hr; zs = max(zl, zr); a, b = max(0.0, wl - zs), max(0.0, wr - zs)
    f1, f2, f3 = _hll(a, uB + .5 * _lim(uB - uA, uC - uB), vB + .5 * _lim(vB - vA, vC - vB), b, uC - .5 * _lim(uC - uB, uD - uC), vC - .5 * _lim(vC - vB, vD - vC))
    return f1, -f2 - .5 * G * (hl * hl - a * a) - .5 * G * (hl + hB) * (zl - zB), f2 + .5 * G * (hr * hr - b * b) + .5 * G * (hr + hC) * (zr - zC), f3


@njit(parallel=True, fastmath=True, cache=True)
def _rhs(h, P, Q, zb, dx, per, dh, dP, dQ, u, v, W):
    """W: work space [4, ny + 1, nx] for the fluxes along y."""
    ny, nx = h.shape; r = 1 / dx
    for j in prange(ny):
        for i in range(nx):
            q = h[j, i]
            if q > DRY:
                q4 = q * q * q * q; f = 1.4142135 * q / math.sqrt(q4 + max(q4, 1e-7)); u[j, i] = P[j, i] * f; v[j, i] = Q[j, i] * f
            else:
                u[j, i] = 0; v[j, i] = 0
    for j_ in prange(ny):                                          # face j lies between rows j - 1 and j
        j = np.int64(j_)
        if per:
            A, B, C, D = (j - 2) % ny, (j - 1) % ny, j, (j + 1) % ny
        else:
            A, B, C, D = max(j - 2, 0), max(j - 1, 0), j, min(j + 1, ny - 1)
        for i in range(nx):
            W[0, j, i], W[1, j, i], W[2, j, i], W[3, j, i] = _face(h[A, i], zb[A, i], v[A, i], u[A, i], h[B, i], zb[B, i], v[B, i], u[B, i], h[C, i], zb[C, i], v[C, i], u[C, i], h[D, i], zb[D, i], v[D, i], u[D, i])
    if per:
        W[:, ny] = W[:, 0]
    else:
        for i in range(nx):
            k = ny - 1; q = .5 * G * h[k, i] ** 2; W[0, ny, i] = 0; W[1, ny, i] = -q; W[2, ny, i] = q; W[3, ny, i] = 0; q = .5 * G * h[0, i] ** 2; W[0, 0, i] = 0; W[1, 0, i] = -q; W[2, 0, i] = q; W[3, 0, i] = 0
    for j_ in prange(ny):
        j = np.int64(j_); q = .5 * G * h[j, 0] ** 2; m0, c0, t0 = 0.0, q, 0.0
        for i in range(nx):
            if i < nx - 1:
                a, d = max(i - 1, 0), min(i + 2, nx - 1); m1, b1, c1, t1 = _face(h[j, a], zb[j, a], u[j, a], v[j, a], h[j, i], zb[j, i], u[j, i], v[j, i], h[j, i + 1], zb[j, i + 1], u[j, i + 1], v[j, i + 1], h[j, d], zb[j, d], u[j, d], v[j, d])
            else:
                m1, b1, c1, t1 = 0.0, -.5 * G * h[j, i] ** 2, 0.0, 0.0
            dh[j, i] = (m0 - m1 + W[0, j, i] - W[0, j + 1, i]) * r; dP[j, i] = (c0 + b1 + W[3, j, i] - W[3, j + 1, i]) * r; dQ[j, i] = (t0 - t1 + W[2, j, i] + W[1, j + 1, i]) * r; m0, c0, t0 = m1, c1, t1


@njit(parallel=True, fastmath=True, cache=True)
def _solve_x(R, k, s, X):
    """(1 + 2k) X_i - (k - s) X_i-1 - (k + s) X_i+1 = R along x."""
    ny, nx = R.shape
    for j_ in prange(ny):
        j = np.int64(j_)
        c = np.empty(nx, R.dtype); d = np.empty(nx, R.dtype); c[0] = 0; d[0] = R[j, 0]
        for i in range(1, nx):
            a = -(k[j, i] - s[j, i]); b = 1 + 2 * k[j, i]; e = -(k[j, i] + s[j, i]) if i < nx - 1 else 0.0; m = 1 / (b - a * c[i - 1]); c[i] = e * m; d[i] = (R[j, i] - a * d[i - 1]) * m
        X[j, nx - 1] = d[nx - 1]
        for i in range(nx - 2, -1, -1):
            X[j, i] = d[i] - c[i] * X[j, i + 1]


@njit(parallel=True, fastmath=True, cache=True)
def _solve_y(R, k, s, X, per, blocks=16):
    ny, nx = R.shape; o = 60 if per else 0; n = ny + 2 * o; w = (nx + blocks - 1) // blocks
    for b in prange(blocks):
        i0, i1 = b * w, min(nx, (b + 1) * w)
        if i0 >= i1:
            continue
        c = np.zeros((n, i1 - i0), R.dtype); d = np.zeros((n, i1 - i0), R.dtype)
        for q in range(n):
            j = (q - o) % ny
            for i in range(i0, i1):
                a = -(k[j, i] - s[j, i]) if q else 0.0; e = -(k[j, i] + s[j, i]) if q < n - 1 else 0.0; p = q - 1 if q else 0; m = 1 / (1 + 2 * k[j, i] - a * c[p, i - i0]); c[q, i - i0] = e * m; d[q, i - i0] = (R[j, i] - a * d[p, i - i0]) * m
        for q in range(n - 2, -1, -1):
            for i in range(i0, i1):
                d[q, i - i0] -= c[q, i - i0] * d[q + 1, i - i0]
            if o <= q < o + ny:
                X[q - o, i0:i1] = d[q]
        if not per:
            X[ny - 1, i0:i1] = d[n - 1]


@njit(parallel=True, fastmath=True, cache=True)
def _cross(A, d, br, dx, per, out):
    ny, nx = A.shape
    for j_ in prange(ny):
        j = np.int64(j_); a, b = (j - 1) % ny if per else max(j - 1, 0), (j + 1) % ny if per else min(j + 1, ny - 1)
        for i in range(1, nx - 1):
            out[j, i] = br[j, i] * d[j, i] ** 2 / 3 * (A[b, i + 1] - A[b, i - 1] - A[a, i + 1] + A[a, i - 1]) / (4 * dx * dx)


@njit(parallel=True, fastmath=True, cache=True)
def _whiten(F, B, h, air, r, dt, k, ks, kd):
    """Breaking makes fresh foam, fresh foam ages to lace, lace dissolves (faster where it is stranded on sand)."""
    my, mx = B.shape; ny, nx = F.shape[1:]
    for j_ in prange(ny):
        j = np.int64(j_); y = (j + .5) / r - .5; j0 = int(math.floor(y)); b = y - j0; j1 = (j0 + 1) % my; j0 %= my
        for i in range(nx):
            x = min(max((i + .5) / r - .5, 0.0), mx - 1.001); i0 = int(x); a = x - i0; q = (B[j0, i0] * (1 - a) + B[j0, i0 + 1] * a) * (1 - b) + (B[j1, i0] * (1 - a) + B[j1, i0 + 1] * a) * b
            q = min(max(q - .12, 0.0) * max(1.15 + .55 * air[j, i], .15), 1.3); f = F[0, j, i]; w = h[j // r, i // r] > .004
            F[1, j, i] = min(F[1, j, i] * (ks if w else kd) + f * (1 - k) * .34 + q * dt * .22, .85); F[0, j, i] = min(f * (k if w else kd) + q * dt * 3.0, 1.0)


@njit(parallel=True, fastmath=True, cache=True)
def _coef(h, d, B, dx, br, k, s):
    ny, nx = h.shape
    for j_ in prange(ny):
        j = np.int64(j_)
        for i in range(nx):
            q = min(d[j, i], h[j, i]); b = max(0.0, 1 - 2.2 * B[j, i]) * min(1.0, max(0.0, (q - .15) / .4)); br[j, i] = b; k[j, i] = b * d[j, i] ** 2 / (3 * dx * dx)
            g = (d[j, min(i + 1, nx - 1)] - d[j, max(i - 1, 0)]) * b * d[j, i] / (12 * dx * dx); s[j, i] = min(max(g, -.9 * k[j, i]), .9 * k[j, i])


@njit(parallel=True, fastmath=True, cache=True)
def _add(a, b):
    for j in prange(a.shape[0]):
        a[j] += b[j]


@njit(parallel=True, fastmath=True, cache=True)
def _copy(a, b):
    for j in prange(a.shape[0]):
        b[j] = a[j]


@njit(parallel=True, fastmath=True, cache=True)
def _euler(h, P, Q, A, dt, h1, P1, Q1):
    for j in prange(h.shape[0]):
        for i in range(h.shape[1]):
            h1[j, i] = max(h[j, i] + dt * A[0, j, i], 0.0); w = h1[j, i] > DRY; P1[j, i] = P[j, i] + dt * A[1, j, i] if w else 0.0; Q1[j, i] = Q[j, i] + dt * A[2, j, i] if w else 0.0


@njit(parallel=True, fastmath=True, cache=True)
def _heun(h, P, Q, A, C, dt, zb, n2):
    """Second stage, then bed friction, a speed limit, and thin films sinking into the sand."""
    for j in prange(h.shape[0]):
        for i in range(h.shape[1]):
            q = max(h[j, i] + .5 * dt * (A[0, j, i] + C[0, j, i]), 0.0); p = P[j, i] + .5 * dt * (A[1, j, i] + C[1, j, i]); r = Q[j, i] + .5 * dt * (A[2, j, i] + C[2, j, i])
            if q <= DRY:
                p = 0.0; r = 0.0
            else:
                sp = math.sqrt(p * p + r * r) / max(q, .01); f = 1 + dt * G * n2 * sp / max(q, .01) ** 1.3333; lim = min(1.0, (1.5 + 2.2 * math.sqrt(G * q)) / max(sp, 1e-6)) / f; p *= lim; r *= lim
            if zb[j, i] > -.2 and q < .03:
                q = max(q - dt * .0012, 0.0)
            h[j, i] = q; P[j, i] = p; Q[j, i] = r


@njit(parallel=True, fastmath=True, cache=True)
def _force(h, P, Q, zb, inc, relax, d0, k, per):
    ny, nx = h.shape
    for j in prange(ny):
        for i in range(len(relax)):
            r = relax[i] * k; h[j, i] += r * (inc[0, j, i] - zb[j, i] - h[j, i]); P[j, i] += r * (inc[1, j, i] - P[j, i]); Q[j, i] += r * (inc[2, j, i] - Q[j, i])
        P[j, nx - 1] = 0
    if not per:
        Q[0] = 0; Q[ny - 1] = 0


@njit(parallel=True, fastmath=True, cache=True)
def _breaking(h, dh, zb, B, age, u, v, dt, dx, per, on, off):
    """B: strength 0..1 of the white roller. It starts where the surface rises faster than `on` sqrt(g h), lives while the front stays steep."""
    ny, nx = h.shape; N = np.empty_like(B)
    for j_ in prange(ny):
        j = np.int64(j_); a, b = (j - 1) % ny if per else max(j - 1, 0), (j + 1) % ny if per else min(j + 1, ny - 1)
        for i in range(nx):
            q = h[j, i]; near = max(B[j, i], B[a, i], B[b, i], B[j, max(i - 1, 0)], B[j, min(i + 1, nx - 1)])
            c = math.sqrt(G * max(q, .05)); r = dh[j, i] / c; o_ = min(on, .03 + .13 * q / dx); thr = o_ * (1 + (off / on - 1) * min(1.0, near * 1.6))          # a front is never steeper than the grid can show; a neighbour that breaks lowers the threshold: crests peel
            if q > .04 and r > thr:
                t = min(1.0, .35 + (r - thr) * 2.5); N[j, i] = B[j, i] + (t - B[j, i]) * min(1.0, dt / .12) if t > B[j, i] else B[j, i] + (t - B[j, i]) * dt / .5
            else:
                N[j, i] = B[j, i] * (1 - min(1.0, dt / .35))
            age[j, i] = 0.0 if N[j, i] > .3 else age[j, i] + dt
    B[:] = N


@njit(parallel=True, fastmath=True, cache=True)
def _advect(F, n, u, v, B, h, dt, dx, r, per, out):
    """Semi-Lagrangian transport of n fields [n, y, x] on a grid r times finer than the flow. In a roller the foam rides the front."""
    ny, nx = F.shape[1:]; my, mx = u.shape
    for j_ in prange(ny):
        j = np.int64(j_)
        for i in range(nx):
            y = (j + .5) / r - .5; x = (i + .5) / r - .5; uu, vv = _flow(u, v, B, h, x, y, per)
            xm, ym = x - .5 * dt * uu / dx, y - .5 * dt * vv / dx; uu, vv = _flow(u, v, B, h, xm, ym, per)
            a = i - dt * uu / dx * r; b = j - dt * vv / dx * r; a = min(max(a, 0.0), nx - 1.001); i0 = int(a); fa = a - i0; j0 = int(math.floor(b)); fb = b - j0
            if per:
                j1 = (j0 + 1) % ny; j0 %= ny
            else:
                j0 = min(max(j0, 0), ny - 1); j1 = min(j0 + 1, ny - 1)
            for k in range(n):
                out[k, j, i] = (F[k, j0, i0] * (1 - fa) + F[k, j0, i0 + 1] * fa) * (1 - fb) + (F[k, j1, i0] * (1 - fa) + F[k, j1, i0 + 1] * fa) * fb


@njit(inline="always")
def _flow(u, v, B, h, x, y, per):
    my, mx = u.shape; x = min(max(x, 0.0), mx - 1.001); i = int(x); a = x - i; j = int(math.floor(y)); b = y - j
    if per:
        k = (j + 1) % my; j %= my
    else:
        j = min(max(j, 0), my - 1); k = min(j + 1, my - 1)
    w0, w1, w2, w3 = (1 - a) * (1 - b), a * (1 - b), (1 - a) * b, a * b
    uu = u[j, i] * w0 + u[j, i + 1] * w1 + u[k, i] * w2 + u[k, i + 1] * w3; vv = v[j, i] * w0 + v[j, i + 1] * w1 + v[k, i] * w2 + v[k, i + 1] * w3
    s = 1 + .35 * B[j, i]                                          # surface water runs ahead of the depth mean in a breaker
    return uu * s, vv * s


class Shore:
    """zb[iy, ix]: bed height (m, sea level 0), x toward the land. sea: water_ocean.Sea in WORLD axes. origin, angle: grid point (0, 0) and the world
    direction of +x. periodic: the coast repeats after ny * dx along y (then build the Sea with lap=ny*dx, axis=direction of +y)."""

    FOAM = 4                                                       # fresh (thick, white), lace (thin, lingering), two pattern clocks' phase is in t

    def __init__(self, zb, dx, sea, origin=(0, 0), angle=0.0, periodic=False, zone=45.0, fine=3, seed=2, dt=None, swash_friction=.018, foam_life=(2.4, 20.0), drain=(7.0, 80.0), on=.42, off=.12):
        self.zb = zb.astype("f8"); self.dx, self.per, self.sea, self.origin, self.angle, self.fine = dx, periodic, sea, np.array(origin, float), angle, fine; ny, nx = zb.shape; self.ny, self.nx = ny, nx; self.nman, self.life, self.drain, self.on, self.off = swash_friction, foam_life, drain, on, off
        self.nz = nz = int(zone / dx); d0 = -float(np.median(zb[:, :nz])); self.d0 = d0; s = np.clip((np.arange(nx) - nz) / (.8 * nz), 0, 1); s = s * s * (3 - 2 * s); self.zb = -d0 * (1 - s) + self.zb * s; self.d = np.maximum(-self.zb, 0)
        f = lambda *k: np.zeros(k + (ny, nx), "f4"); self.h = np.maximum(-self.zb, 0).astype("f4"); self.t = -1e9; self.zb, self.d = self.zb.astype("f4"), self.d.astype("f4")
        for q in "P Q B Pt Qt h1 P1 Q1 R1 R2 u v br k s s0 c1 c2".split():
            setattr(self, q, f())
        self.age, self.A, self.C, self.W = f() + 99, f(3), f(3), np.zeros((4, ny + 1, nx), "f4")
        self.F = np.zeros((2, ny * fine, nx * fine), "f4"); self.D = np.zeros((4, ny, nx), "f4"); self.dry = np.full((ny, nx), 1e3, "f4"); self.stain = np.zeros((ny, nx), "f4")
        self.dt = dt or .42 * dx / (math.sqrt(G * (self.d.max() + 1.5)) + 1.5); r = np.random.default_rng(seed)
        # patchy air supply: breakers do not whiten evenly along the crest
        n = r.normal(size=(ny * fine, nx * fine)); K = np.hypot(*np.meshgrid(np.fft.fftfreq(ny * fine, dx / fine), np.fft.fftfreq(nx * fine, dx / fine), indexing="ij")); q = np.real(np.fft.ifft2(np.fft.fft2(n) * K ** .2 / (1 + (K * 3) ** 2) ** .8)); self.air = (q / q.std()).astype("f4")
        # incident waves: this sea's own long components, turned into the grid
        L = sea.long; c, s = math.cos(angle), math.sin(angle); self.kx, self.ky = L["kx"] * c + L["ky"] * s, -L["kx"] * s + L["ky"] * c; from water_ocean import wavenumber
        k = wavenumber(L["w"], d0); self.kx = np.sign(self.kx) * np.sqrt(np.maximum(k * k - self.ky ** 2, 1e-6)); ok = self.kx > .15 * k; self.sel = ok; self.kx, self.ky, self.w, self.a = self.kx[ok], self.ky[ok], L["w"][ok], L["a"][ok]; ph = L["p"][ok] + L["kx"][ok] * origin[0] + L["ky"][ok] * origin[1]
        self.ph = ph; x = (np.arange(nz + 1) + .5) * dx; y = (np.arange(ny) + .5) * dx; self.Ex = np.exp(1j * (np.outer(self.kx, x) + ph[:, None])).astype("c8"); self.Ey = np.exp(1j * np.outer(self.ky, y)).astype("c8"); kk = np.hypot(self.kx, self.ky); self.cx, self.cy = self.w * self.kx / kk ** 2, self.w * self.ky / kk ** 2
        z = 1 - np.arange(nz + 1) / nz; self.relax = (np.clip(z, 0, 1) ** 2 * (3 - 2 * np.clip(z, 0, 1))).astype("f4")

    def incident(self, t):
        """Surface and depth-mean flow of the arriving sea in the generation zone; exact every .16 s, linear between."""
        n = math.floor(t / .16)
        if getattr(self, "_iz", None) != n:
            f = lambda q: self._wave(q) if getattr(self, "_iz", None) != n - 1 or q != n else self._z1
            self._z0, self._z1 = f(n), self._wave(n + 1); self._iz = n
        k = np.float32(t / .16 - n); return self._z0 * (1 - k) + self._z1 * k

    def _wave(self, n):
        e = self.a * np.exp(-1j * self.w * n * .16); return np.stack([np.real((self.Ey * (e * m).astype("c8")[:, None]).T @ self.Ex) for m in (1, self.cx, self.cy)]).astype("f4")

    def _deriv(self, h, P, Q, o):
        _rhs(h, P, Q, self.zb, self.dx, self.per, o[0], self.R1, self.R2, self.u, self.v, self.W); _coef(h, self.d, self.B, self.dx, self.br, self.k, self.s)
        _cross(self.Qt, self.d, self.br, self.dx, self.per, self.c1); _cross(self.Pt, self.d, self.br, self.dx, self.per, self.c2); _add(self.R1, self.c1); _add(self.R2, self.c2)
        _solve_x(self.R1, self.k, self.s, o[1]); _solve_y(self.R2, self.k, self.s0, o[2], self.per); _copy(o[1], self.Pt); _copy(o[2], self.Qt)

    def step(self):
        dt = self.dt; A, C = self.A, self.C; self._deriv(self.h, self.P, self.Q, A); _euler(self.h, self.P, self.Q, A, dt, self.h1, self.P1, self.Q1); self._deriv(self.h1, self.P1, self.Q1, C)
        _heun(self.h, self.P, self.Q, A, C, dt, self.zb, self.nman ** 2); self.t += dt; _force(self.h, self.P, self.Q, self.zb, self.incident(self.t), self.relax, self.d0, min(1.0, dt / .12), self.per)
        _breaking(self.h, A[0], self.zb, self.B, self.age, self.u, self.v, dt, self.dx, self.per, self.on, self.off); self.n = getattr(self, "n", 0) + 1; self._acc = getattr(self, "_acc", 0) + dt
        if self._acc > .1:
            self._foam(self._acc)
            if getattr(self, "spray", None):
                self.spray.step(self, self._acc)
            self._acc = 0

    PERIOD = 14.0

    def _foam(self, dt):
        r = self.fine; o = np.empty_like(self.F); _advect(self.F, 2, self.u, self.v, self.B, self.h, dt, self.dx, r, self.per, o); _whiten(o, self.B, self.h, self.air, r, dt, math.exp(-dt / self.life[0]), math.exp(-dt / self.life[1]), math.exp(-dt / 5.0)); self.F = o
        # excursion of the surface since the last reset, for two clocks half a period apart: the foam pattern is carried, then renewed unseen
        q = np.empty_like(self.D); _advect(self.D, 4, self.u, self.v, self.B, self.h, dt, self.dx, 1, self.per, q); sp = 1 + .35 * self.B; q[0::2] += (self.u * sp * dt).astype("f4"); q[1::2] += (self.v * sp * dt).astype("f4"); self.D = q
        for c in (0, 1):
            a, b = (self.t + c * self.PERIOD / 2) / self.PERIOD, (self.t - dt + c * self.PERIOD / 2) / self.PERIOD
            if math.floor(a) != math.floor(b):
                self.D[2 * c:2 * c + 2] = 0
        wet = self.h > .003; self.dry = np.where(wet, 0, self.dry + dt).astype("f4")

    def run(self, t0, t1, spin=90.0, each=None, every=None):
        """Advance to t1; spin up first when starting. `each(self)` is called every `every` seconds from t0 on."""
        if self.t < -1e8:
            self.t = t0 - spin; self.h[:, :self.nz + 1] = self.incident(self.t)[0] - self.zb[:, :self.nz + 1]
        nxt = t0
        while self.t < t1 - 1e-9:
            self.step()
            if each and self.t >= nxt - .5 * self.dt:
                each(self); nxt += every
        return self

    def refine(self, coarse):
        """Take over a run on a grid twice as coarse: the long spin-up costs an eighth there."""
        from scipy import ndimage as ND
        def up(a, r=2):
            q = np.pad(a, 2, mode="wrap" if self.per else "edge"); q[:, :2] = q[:, 2:3]; q[:, -2:] = q[:, -3:-2]; y, x = [(np.arange(n * r) + .5) / r - .5 + 2 for n in a.shape]; o = ND.map_coordinates(q, np.meshgrid(y, x, indexing="ij"), order=1, output="f4"); return o[:Y, :X]
        Y, X = self.ny, self.nx; wet = up((coarse.h > .01).astype("f4")); z = up(np.where(coarse.h > .003, coarse.h + coarse.zb, np.minimum(coarse.zb, 1e9))); self.h = np.where(wet > .5, np.maximum(z - self.zb, 0), 0).astype("f4"); w = self.h > .02
        for k in ("P", "Q", "B", "Pt", "Qt"):
            setattr(self, k, np.ascontiguousarray((up(getattr(coarse, k)) * w).astype("f4")))
        self.D = np.stack([up(q) for q in coarse.D]); self.dry = np.where(self.h > .003, 0, up(coarse.dry)).astype("f4"); Y, X = Y * self.fine, X * self.fine; self.F = np.stack([up(q) for q in coarse.F]); self.t = coarse.t; return self

    def state(self):
        """What the picture needs, half precision, [iy, ix]: surface z (bed where dry), depth, breaking, flow, foam (fine grid), seconds since dry, pattern clocks."""
        q = lambda a: a.astype("f4"); return dict(t=self.t, z=q(self.h + self.zb), h=q(self.h), B=q(self.B), u=q(self.u), v=q(self.v), F=self.F.copy(), D=self.D.copy(), dry=self.dry.copy(), dx=self.dx, fine=self.fine, origin=self.origin, angle=self.angle, period=self.PERIOD)


class Spray:
    """Drops thrown up by breaking fronts and by water hitting rock; they fly free, slow down in the air, drift with the wind and fall back.
    Attach before running: shore.spray = Spray(shore, wind=(wx, wy)). Arrays: p [n, 3] grid metres, v, r (clump radius), a (age)."""

    def __init__(self, sh, wind=(0.0, 0.0), rate=1.0, cap=400000, seed=5):
        c, s = math.cos(sh.angle), math.sin(sh.angle); self.w = np.array([wind[0] * c + wind[1] * s, -wind[0] * s + wind[1] * c]); self.rate, self.cap, self.rng = rate, cap, np.random.default_rng(seed); self.p, self.v, self.r, self.a = np.zeros((0, 3), "f4"), np.zeros((0, 3), "f4"), np.zeros(0, "f4"), np.zeros(0, "f4")
        rock = sh.zb > 1.0; g = np.zeros(rock.shape, bool); deep = sh.zb < -.6
        for ax in (0, 1):
            for d in (-1, 1):
                g |= np.roll(rock, d, ax)
        self.foot = g & ~rock & (np.minimum.reduce([np.roll(sh.zb, d, 1) for d in (-2, 2)]) < -.6)

    def step(self, sh, dt):
        R = self.rng; rise = sh.A[0]; c = np.sqrt(G * np.maximum(sh.h, .05)); front = np.maximum(rise, 0) * (sh.B > .5) * (sh.h > .35); lam = front * 7.0; hit = np.where(self.foot & (sh.h > .4), np.clip(rise - .45, 0, 3), 0); lam = (lam + hit * 260) * self.rate * dt * sh.dx ** 2
        n = R.poisson(np.minimum(lam, 60)); j, i = np.nonzero(n); k = n[j, i]; j, i = np.repeat(j, k), np.repeat(i, k); m = len(j)
        if m:
            rock = hit[j, i] > 0; H = np.minimum(sh.h[j, i], 2.5); e = R.random(m); up = np.where(rock, (2.0 + 6.5 * np.minimum(hit[j, i], 1.6) ** .7) * e ** .6, 1.1 + 2.6 * np.sqrt(H) * e ** 2.2); a = R.normal(size=(m, 2)) * np.where(rock, .22 * up + .4, .7)[:, None]
            u = np.c_[sh.u[j, i], sh.v[j, i]] * np.where(rock, .1, 1.25)[:, None]; self.p = np.concatenate([self.p, np.c_[(i + R.random(m)) * sh.dx, (j + R.random(m)) * sh.dx, sh.zb[j, i] + sh.h[j, i]].astype("f4")]); self.v = np.concatenate([self.v, np.c_[u + a, up].astype("f4")]); self.r = np.concatenate([self.r, (.012 + .05 * R.random(m) ** 3).astype("f4")]); self.a = np.concatenate([self.a, np.zeros(m, "f4")])
        if not len(self.p):
            return
        q = np.minimum(1, dt * .022 / self.r)[:, None]; self.v[:, :2] += q * (self.w - self.v[:, :2]); self.v[:, 2] += -G * dt - q[:, 0] * self.v[:, 2]; self.p += self.v * dt; self.a += dt; ny, nx = sh.h.shape; i = np.clip((self.p[:, 0] / sh.dx).astype(int), 0, nx - 1); j = (self.p[:, 1] / sh.dx).astype(int) % ny; ok = (self.p[:, 2] > sh.zb[j, i] + sh.h[j, i] - .05) & (self.a < 6)
        if ok.sum() > self.cap:
            ok &= R.random(len(ok)) < self.cap / ok.sum()
        self.p, self.v, self.r, self.a = self.p[ok], self.v[ok], self.r[ok], self.a[ok]


def beach_profile(e, A=.15, bar=1.1, bar_at=105.0, bar_w=26.0, vary=0.0):
    """Bed height under water at e metres seaward of the waterline: Dean's equilibrium shape with one sand bar; vary shifts the bar along the coast."""
    e = np.maximum(e, 0); return -(A * e ** (2 / 3) * (1 - np.exp(-e / 3.0)) + .02 * np.minimum(e, 10)) + bar * np.exp(-((e - bar_at - 22 * vary) / bar_w) ** 2) * (1 + .6 * vary)
