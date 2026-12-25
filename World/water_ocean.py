"""Wind sea and swell from a real wave spectrum. numpy only (numba, when present, makes the point sums faster). Units metres, seconds, radians.

    sea = Sea(wind=9, wind_to=0.3, fetch=300e3, depth=12, swell=[dict(hs=2.0, tp=11, to=0.1, spread=16)], seed=4)
    sea.long       explicit components (wavelength >= split): the shore model, the far surface and buoyancy queries use the same ones
    sea.tiles      three periodic FFT patches for everything shorter; sizes without a common divisor
    sea.surface(x, y, t) -> dict(z, dx, dy, nx, ny, fold)

JONSWAP growth with fetch, the TMA depth factor, Hasselmann (1980) directional spread, omega^2 = g k tanh(k d), horizontal (choppy) displacement and
its Jacobian, which marks breaking crests. API: World/WATER_OCEAN_API.md."""
import math

import numpy as np

G = 9.81
TAU = 2 * math.pi
try:
    from numba import njit, prange
except ImportError:                                  # Blender's own Python has no numba: slower, same numbers
    njit = None


def wavenumber(w, d):
    """k of omega^2 = g k tanh(k d); Newton from Eckart's guess."""
    w = np.asarray(w, float); a = w * w * d / G; kd = a / np.sqrt(np.tanh(np.maximum(a, 1e-9)))
    for _ in range(6):
        th = np.tanh(kd); kd = kd - (kd * th - a) / np.maximum(th + kd * (1 - th * th), 1e-9)
    return kd / d


def group_factor(k, d):
    kd = np.minimum(k * d, 300.0); return .5 * (1 + 2 * kd / np.sinh(2 * kd))


def jonswap(w, wind, fetch, gamma=3.3):
    """Wave energy density over angular frequency (m^2 s) and the peak frequency."""
    U = max(wind, .5); x = G * fetch / U ** 2; wp = max(22 * (G / U) * x ** (-1 / 3), .855 * G / U); al = min(.076 * x ** -.22, .02) if x < 2.2e4 else .0081
    s = np.where(w <= wp, .07, .09); r = np.exp(-(w - wp) ** 2 / (2 * s * s * wp * wp)); g = 1 + (gamma - 1) * min(1.0, max(0.0, (wp / (G / U) - .855) / .6))
    return al * G * G / w ** 5 * np.exp(-1.25 * (wp / w) ** 4) * g ** r, wp


def swell_spectrum(w, hs, tp, gamma=5.0):
    wp = TAU / tp; s = np.where(w <= wp, .07, .09); S = w ** -5.0 * np.exp(-1.25 * (wp / w) ** 4) * gamma ** np.exp(-(w - wp) ** 2 / (2 * s * s * wp * wp))
    q = np.linspace(.4 * wp, 5 * wp, 4000); sq = np.where(q <= wp, .07, .09); Q = q ** -5.0 * np.exp(-1.25 * (wp / q) ** 4) * gamma ** np.exp(-(q - wp) ** 2 / (2 * sq * sq * wp * wp))
    return S * (hs * hs / 16) / (Q.sum() * (q[1] - q[0])), wp


def tma(w, d):
    """Kitaigorodskii depth factor: what the bottom leaves of a deep-water spectrum."""
    q = w * math.sqrt(d / G); return np.where(q <= 1, .5 * q * q, np.where(q < 2, 1 - .5 * (2 - q) ** 2, 1.0))


def spread_power(w, wp, wind):
    """Exponent s of cos^2s((th - th0)/2): narrow at the peak, wide for short waves."""
    age = max(wind * wp / G, .83); r = w / wp
    return np.clip(np.where(r < 1, 6.97 * r ** 4.06, 9.77 * r ** (-2.33 - 1.45 * (age - 1.17))), .8, 60)


def _dir(th, s):
    from math import lgamma
    s = np.asarray(s, float); n = np.array([math.exp(lgamma(q + 1) - lgamma(q + .5)) for q in np.ravel(s)]).reshape(s.shape) / (2 * math.sqrt(math.pi))
    return n * np.abs(np.cos((th + np.pi) % TAU / 2 - np.pi / 2)) ** (2 * s)


class Sea:
    def __init__(self, wind=9.0, wind_to=0.0, fetch=300e3, depth=12.0, swell=(), seed=1, split=26.0, chop=1.0, loop=None, lap=None, axis=0.0, n_long=220, tiles=((167.0, 256), (39.7, 256), (9.13, 256)), gain=1.0):
        """wind_to, swell `to`: direction the waves travel to. lap: every long wave repeats after `lap` metres along `axis` (a road lap).
        loop: seconds after which everything repeats (off by default: a real sea does not)."""
        self.wind, self.wind_to, self.fetch, self.depth, self.swell, self.chop, self.loop, self.split, self.gain = float(wind), wind_to, fetch, float(depth), list(swell), chop, loop, split, gain
        self.rng = np.random.default_rng(seed); self.long = self._long(n_long, lap, axis); self.tiles = []
        hi = split
        for i, (L, n) in enumerate(tiles):
            lo = tiles[i + 1][0] / 5.0 if i + 1 < len(tiles) else 2.4 * L / n; self.tiles.append(self._tile(L, n, lo, hi)); hi = lo

    # ---- energy
    def density(self, w, th):
        """Directional energy density, m^2 / (rad/s) / rad."""
        S, wp = jonswap(w, self.wind, self.fetch); E = S * self.gain * tma(w, self.depth) * _dir(th - self.wind_to, spread_power(w, wp, self.wind))
        for s in self.swell:
            Q, wq = swell_spectrum(w, s["hs"], s["tp"]); sd = math.radians(s.get("spread", 14)) * np.clip(w / wq, .8, 2.0); a = (th - s["to"] + np.pi) % TAU - np.pi
            E = E + Q * np.exp(-a * a / (2 * sd * sd)) / (sd * math.sqrt(TAU))
        return E

    def hs(self):
        w = np.linspace(.25, 8, 600); th = np.linspace(-np.pi, np.pi, 97)[:-1]; W, T = np.meshgrid(w, th)
        return 4 * math.sqrt(self.density(W, T).sum() * (w[1] - w[0]) * (th[1] - th[0]))

    def _long(self, n, lap, axis):
        r = self.rng; w1 = math.sqrt(G * TAU / self.split * math.tanh(TAU / self.split * self.depth)); peaks = [TAU / s["tp"] for s in self.swell] + [jonswap(np.array([1.0]), self.wind, self.fetch)[1]]
        w0 = max(.6 * min(peaks), .2)
        if w0 >= w1 * .98:
            z = np.zeros(0); return dict(kx=z, ky=z, w=z, a=z, p=z)
        # equal-energy sampling: every component carries the same energy, so groups come out irregular as in a real sea
        w = np.linspace(w0, w1, 700); th = np.linspace(-np.pi, np.pi, 181)[:-1]; W, T = np.meshgrid(w, th, indexing="ij"); E = self.density(W, T); dw, dt = w[1] - w[0], th[1] - th[0]
        tot = E.sum() * dw * dt; c = np.cumsum(E.ravel()) / E.sum(); q = (np.arange(n) + r.random(n)) / n; i = np.minimum(np.searchsorted(c, q), c.size - 1)
        om = W.ravel()[i] + (r.random(n) - .5) * dw; an = T.ravel()[i] + (r.random(n) - .5) * dt; a = np.full(n, math.sqrt(2 * tot / n)) * np.sqrt(r.exponential(1, n)) * 1.0
        a *= math.sqrt(2 * tot / max((a * a).sum(), 1e-12))
        if self.loop:
            om = np.maximum(1, np.round(om * self.loop / TAU)) * TAU / self.loop
        k = wavenumber(om, self.depth); kx, ky = k * np.cos(an), k * np.sin(an)
        if lap:
            cx, cy = math.cos(axis), math.sin(axis); al = np.round((kx * cx + ky * cy) * lap / TAU) * TAU / lap; al = np.where(np.abs(al) > k, np.sign(al) * np.floor(k * lap / TAU) * TAU / lap, al)
            b = -kx * cy + ky * cx; b = np.where(b < 0, -1, 1) * np.sqrt(np.maximum(k * k - al * al, 0)); kx, ky = al * cx - b * cy, al * cy + b * cx
        return dict(kx=kx, ky=ky, w=om, a=a, p=r.uniform(0, TAU, n))

    def _tile(self, L, n, lo, hi):
        f = np.fft.fftfreq(n, 1 / n) * TAU / L; KX, KY = np.meshgrid(f, f, indexing="ij"); K = np.hypot(KX, KY); K[0, 0] = 1; w = np.sqrt(G * K * np.tanh(np.minimum(K * self.depth, 50)) * (1 + (K / 370.0) ** 2))
        cg = group_factor(K, self.depth) * w / K; band = 1 / (1 + (K * lo / TAU) ** 24) * (1 - 1 / (1 + (K * hi / TAU) ** 24)); P = self.density(w, np.arctan2(KY, KX)) * cg / K * (TAU / L) ** 2 * band; P[0, 0] = 0; P[n // 2] = 0; P[:, n // 2] = 0
        a = np.sqrt(P / 2) * (self.rng.normal(size=K.shape) + 1j * self.rng.normal(size=K.shape))
        if self.loop:
            w = np.round(w * self.loop / TAU) * TAU / self.loop
        return dict(L=L, n=n, kx=KX, ky=KY, k=K, w=w, a=a, lo=lo, hi=hi)

    def tile_fields(self, i, t):
        """z, dx, dy, slopes and the Jacobian on patch i at time t, arrays [ix, iy]."""
        q = self.tiles[i]; h = q["a"] * np.exp(-1j * q["w"] * t); H = lambda m: np.real(np.fft.ifft2(h * m)) * q["n"] ** 2
        # Re(sum a e^{i(k x - w t)}): waves travel with +k only, so nothing stands still
        ux, uy = q["kx"] / q["k"], q["ky"] / q["k"]; c = self.chop; z = H(1); dx, dy = H(1j * ux) * c, H(1j * uy) * c; sx, sy = H(1j * q["kx"]), H(1j * q["ky"])
        jxx, jyy, jxy = -H(q["kx"] * ux) * c, -H(q["ky"] * uy) * c, -H(q["kx"] * uy) * c
        return dict(z=z, dx=dx, dy=dy, sx=sx, sy=sy, J=(1 + jxx) * (1 + jyy) - jxy ** 2)

    def slope_variance(self, below):
        """Mean square slope of all waves shorter than `below` metres (Cox and Munk's total for the wind, less what longer waves hold)."""
        tot = .003 + .00512 * self.wind; k = np.geomspace(.02, TAU / below, 200); w = np.sqrt(G * k * np.tanh(k * self.depth)); S, _ = jonswap(w, self.wind, self.fetch); s = S * w / (2 * k) * k * k
        return max(tot - float((.5 * (s[1:] + s[:-1]) * np.diff(k)).sum()), .15 * tot)

    # ---- points
    def long_at(self, x, y, t, amp=None):
        """z, dx, dy, z_x, z_y, J of the long waves at points (flat arrays)."""
        q = self.long; x, y = np.ascontiguousarray(x, float).ravel(), np.ascontiguousarray(y, float).ravel(); out = np.zeros((6, len(x)))
        if len(q["a"]):
            _sum(x, y, q["kx"], q["ky"], q["a"], q["p"] - q["w"] * t, self.chop, out)
        return out


def _sum_np(x, y, kx, ky, a, ph, chop, out):
    jx = np.zeros(len(x)); jy = np.zeros(len(x)); jc = np.zeros(len(x))
    for i in range(len(a)):
        f = kx[i] * x + ky[i] * y + ph[i]; c, s = np.cos(f), np.sin(f); k = math.hypot(kx[i], ky[i]); ux, uy = kx[i] / k, ky[i] / k; A = a[i]
        out[0] += A * c; out[1] -= A * ux * s * chop; out[2] -= A * uy * s * chop; out[3] -= A * kx[i] * s; out[4] -= A * ky[i] * s; jx -= A * kx[i] * ux * c * chop; jy -= A * ky[i] * uy * c * chop; jc -= A * kx[i] * uy * c * chop
    out[5] = (1 + jx) * (1 + jy) - jc * jc


if njit:
    @njit(parallel=True, fastmath=True, cache=True)
    def _sum(x, y, kx, ky, a, ph, chop, out):
        for p in prange(len(x)):
            z = dx = dy = sx = sy = jx = jy = jc = 0.0
            for i in range(len(a)):
                f = kx[i] * x[p] + ky[i] * y[p] + ph[i]; c = math.cos(f) * a[i]; s = math.sin(f) * a[i]; k = math.sqrt(kx[i] ** 2 + ky[i] ** 2); ux = kx[i] / k; uy = ky[i] / k
                z += c; dx -= ux * s; dy -= uy * s; sx -= kx[i] * s; sy -= ky[i] * s; jx -= kx[i] * ux * c; jy -= ky[i] * uy * c; jc -= kx[i] * uy * c
            out[0, p] = z; out[1, p] = dx * chop; out[2, p] = dy * chop; out[3, p] = sx; out[4, p] = sy; out[5, p] = (1 + jx * chop) * (1 + jy * chop) - (jc * chop) ** 2
else:
    _sum = _sum_np


def sample(tile, L, x, y):
    """Periodic Catmull-Rom sample of a patch [ix, iy] at world points."""
    n = tile.shape[0]; u, v = np.asarray(x) / L * n, np.asarray(y) / L * n; i, j = np.floor(u).astype(int), np.floor(v).astype(int); a, b = u - i, v - j
    W = lambda q: (((-.5 * q + 1) * q - .5) * q, (1.5 * q - 2.5) * q * q + 1, ((-1.5 * q + 2) * q + .5) * q, (.5 * q - .5) * q * q)
    wa, wb = W(a), W(b); return sum(wa[p] * wb[q] * tile[(i + p - 1) % n, (j + q - 1) % n] for p in range(4) for q in range(4))


if __name__ == "__main__":                            # python3 World/water_ocean.py : statistics against theory
    s = Sea(9, .3, 300e3, 12, [dict(hs=2, tp=11, to=.1)], seed=3); v = [((s.long["a"] ** 2).sum() / 2)] + [s.tile_fields(i, 3.3)["z"].var() for i in range(3)]
    print("Hs theory %.2f  realised %.2f" % (s.hs(), 4 * math.sqrt(sum(v))), "variance by band", np.round(v, 5))
    f0, f1 = s.tile_fields(1, 0), s.tile_fields(1, .4); c = np.real(np.fft.ifft2(np.conj(np.fft.fft2(f0["z"])) * np.fft.fft2(f1["z"]))); i = np.unravel_index(c.argmax(), c.shape); L, n = s.tiles[1]["L"], 256
    d = [((q + n // 2) % n - n // 2) * L / n / .4 for q in i]; print("patch 1 travels %.2f m/s toward %.2f rad (wind to %.2f)" % (math.hypot(*d), math.atan2(d[1], d[0]), s.wind_to)); print("crest folds J<0.4: %.3f %%" % (100 * (f0["J"] < .4).mean()))
