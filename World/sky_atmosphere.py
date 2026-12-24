"""Clear-air sky radiance (kcd/m2, linear Rec.709) from a spherical atmosphere: Rayleigh, aerosol, ozone, multiple scattering, Earth's shadow.
numpy only. Method after Hillaire 2020 (transmittance and multiple-scattering tables, then one marched sky view)."""
import math

import numpy as np

SUN_KLUX = 128.0
RG, RT = 6360e3, 6460e3
RAY, HR = np.array([5.802, 13.558, 33.1]) * 1e-6, 8000.0
OZ = np.array([.650, 1.881, .085]) * 1e-6
EL0, EL1 = -6.0, 90.0   # dome rows run from EL0 (row 0) to EL1 degrees


def air(state):
    """Aerosol of the day from visibility. Thick haze hugs the ground, so the sky above sees less of it."""
    vis = max(11000.0, 1.6 * state["fog"]["visibility_m"] if state["fog"]["visibility_m"] < 20000 else state["fog"]["visibility_m"])
    ext = max(3.912 / vis - RAY[1], 3e-6)
    h = 1300.0 if vis > 25000 else 750.0
    dust = state.get("weather") == "dust"
    tint = np.array([1.0, .86, .62]) if dust else np.array([.97, 1.0, 1.04])
    return {"ext": ext * np.ones(3), "sca": ext * tint * .93, "h": h, "g": .76 if vis > 20000 else .7, "r0": RG + max(2.0, state.get("alt_m", 0))}


def _coef(h, a):
    r, m = np.exp(-h / HR)[..., None], np.exp(-h / a["h"])[..., None]
    o = np.clip(1 - np.abs(h - 25000) / 15000, 0, None)[..., None]
    sr, sm = RAY * r, a["sca"] * m
    return sr, sm, sr + a["ext"] * m + OZ * o


def _exit(r, mu):
    return -r * mu + np.sqrt(np.maximum(0, r * r * (mu * mu - 1) + RT * RT))


def _hits(r, mu):
    return (mu < 0) & (r * r * (mu * mu - 1) + RG * RG > 0)


def transmittance(r, mu, a, n=40):
    r, mu = np.broadcast_arrays(np.asarray(r, float), np.asarray(mu, float))
    D, t = _exit(r, mu)[..., None], ((np.arange(n) + .5) / n) ** 2   # denser near the start
    w = np.diff((np.arange(n + 1) / n) ** 2)
    s = t * D
    h = np.sqrt(r[..., None] ** 2 + s * s + 2 * r[..., None] * mu[..., None] * s) - RG
    ext = _coef(np.maximum(h, 0), a)[2]
    return np.exp(-(ext * (w * D)[..., None]).sum(-2)) * (~_hits(r, mu))[..., None]


def transmittance_to_space(state, sin_alt):
    a = air(state)
    # The disc is half a degree wide, so it fades across the horizon instead of switching off.
    s = np.clip(math.asin(max(-1, min(1, sin_alt))) + np.linspace(-.0046, .0046, 9), -1.5, 1.5)
    return transmittance(np.full(9, a["r0"]), np.sin(s), a, 80).mean(0)


class _Lut:
    def __init__(self, a, nh=32, nm=128):
        self.h = np.linspace(0, 1, nh) ** 2 * (RT - RG - 1)
        x = np.linspace(-1, 1, nm)
        self.nh, self.nm = nh, nm
        self.mu = np.sign(x) * np.abs(x) ** 2
        R, M = np.meshgrid(RG + self.h + 1, self.mu, indexing="ij")
        self.T = transmittance(R, M, a)
        # Multiple scattering: second order gathered over the sphere, higher orders as a geometric series.
        k = 48
        i = np.arange(k) + .5
        ph, th = math.pi * (1 + 5 ** .5) * i, np.arccos(1 - 2 * i / k)
        V = np.stack([np.sin(th) * np.cos(ph), np.sin(th) * np.sin(ph), np.cos(th)], -1)
        S = np.stack([np.sqrt(1 - self.mu ** 2), 0 * self.mu, self.mu], -1)
        self.M = np.zeros((nh, nm, 3))
        for j, h0 in enumerate(self.h):
            r = RG + h0 + 1
            hit = _hits(r, V[:, 2])
            D = np.where(hit, -r * V[:, 2] - np.sqrt(np.maximum(0, r * r * (V[:, 2] ** 2 - 1) + RG * RG)), _exit(r, V[:, 2]))
            L, F, T = 0, 0, np.ones((k, 3))
            for q in range(20):
                P = np.array([0, 0, r]) + V * (D * (q + .5) / 20)[:, None]
                rr = np.linalg.norm(P, axis=1)
                sr, sm, e = _coef(np.maximum(rr - RG, 0), a)
                st = np.exp(-e * (D / 20)[:, None])
                g = T * (1 - st) / np.maximum(e, 1e-12)
                ms = (P / rr[:, None]) @ S.T
                L = L + (g * (sr + sm))[:, None] * self.at(self.T, np.repeat((rr - RG)[:, None], nm, 1), ms) / (4 * math.pi)
                F = F + g * (sr + sm)
                T = T * st
            gm = np.where(hit[:, None], np.maximum(0, S[None, :, 2]), 0)[..., None] * T[:, None] * .15 / math.pi * self.T[0]
            self.M[j] = (L + gm).mean(0) / (1 - np.minimum(.97, F.mean(0)))

    def at(self, tab, h, mu):
        y = np.sqrt(np.clip(h / self.h[-1], 0, 1)) * (self.nh - 1)
        x = (np.sign(mu) * np.sqrt(np.abs(np.clip(mu, -1, 1))) + 1) / 2 * (self.nm - 1)
        i, j = np.minimum(y.astype(int), self.nh - 2), np.minimum(x.astype(int), self.nm - 2)
        f, g = (y - i)[..., None], (x - j)[..., None]
        return (tab[i, j] * (1 - g) + tab[i, j + 1] * g) * (1 - f) + (tab[i + 1, j] * (1 - g) + tab[i + 1, j + 1] * g) * f


_cache = {}


def _lut(a):
    k = (round(float(a["ext"][0]), 9), a["h"], tuple(a["sca"]))
    if k not in _cache:
        _cache.clear(); _cache[k] = _Lut(a)
    return _cache[k]


def dome_dirs(w, h):
    az = ((np.arange(w) + .5) / w - .5) * 2 * math.pi
    el = np.radians(EL0 + (np.arange(h) + .5) / h * (EL1 - EL0))
    return az, el


def sky_dome(state, body_dir, w=512, h=136, steps=48):
    """(h, w, 3) radiance for unit top-of-atmosphere illuminance SUN_KLUX from body_dir. Row 0 is the lowest elevation."""
    a = air(state); lut = _lut(a)
    saz = math.atan2(body_dir[0], body_dir[1])
    mu_s = body_dir[2]; ss = math.sqrt(max(0, 1 - mu_s * mu_s))
    # The clear sky is symmetric about the sun's vertical plane, so march half of it on a grid that is dense near the horizon.
    ne, na = 110, 64
    ge = np.radians(np.linspace(0, 1, ne) ** 2 * 89.9 + .05)
    ga = np.linspace(0, 1, na) ** 1.5 * math.pi
    E, A = np.meshgrid(ge, ga, indexing="ij")
    V = np.stack([np.cos(E) * np.cos(A), np.cos(E) * np.sin(A), np.sin(E)], -1)
    r0 = a["r0"]; D = _exit(r0, V[..., 2]); cg = V[..., 0] * ss + V[..., 2] * mu_s
    pr = 3 / (16 * math.pi) * (1 + cg * cg)
    g = a["g"]; hg = lambda g: (1 - g * g) / (4 * math.pi * (1 + g * g - 2 * g * cg) ** 1.5)
    pm = .92 * hg(g) + .08 * hg(-.3)
    L, T = np.zeros(V.shape), np.ones(V.shape)
    e = (np.arange(steps + 1) / steps) ** 2.2
    for q in range(steps):
        dt = (D * (e[q + 1] - e[q]))[..., None]
        P = V * (D * (e[q] + e[q + 1]) / 2)[..., None]; P[..., 2] += r0
        rr = np.linalg.norm(P, axis=-1)
        sr, sm, x = _coef(np.maximum(rr - RG, 0), a)
        ms = (P[..., 0] * ss + P[..., 2] * mu_s) / rr
        src = lut.at(lut.T, rr - RG, ms) * (sr * pr[..., None] + sm * pm[..., None]) + lut.at(lut.M, rr - RG, ms) * (sr + sm)
        st = np.exp(-x * dt)
        L += T * src * (1 - st) / np.maximum(x, 1e-12)
        T *= st
    az, el = dome_dirs(w, h)
    d = np.abs((az - saz + math.pi) % (2 * math.pi) - math.pi)
    y = np.interp(np.maximum(el, ge[0]), ge, np.arange(ne)); x = np.interp(d, ga, np.arange(na))
    i, j = np.minimum(y.astype(int), ne - 2), np.minimum(x.astype(int), na - 2)
    f, k = (y - i)[:, None, None], (x - j)[None, :, None]
    I, J = i[:, None], j[None, :]
    return SUN_KLUX * ((L[I, J] * (1 - k) + L[I, J + 1] * k) * (1 - f) + (L[I + 1, J] * (1 - k) + L[I + 1, J + 1] * k) * f)


def irradiance(dome):
    """Horizontal illuminance (klux, rgb) of a dome in kcd/m2."""
    h, w, _ = dome.shape
    _, el = dome_dirs(w, h)
    wt = np.where(el > 0, np.sin(el) * np.cos(el), 0) * math.radians((EL1 - EL0) / h) * 2 * math.pi / w
    return (dome * wt[:, None, None]).sum((0, 1))


def white_balance(kelvin):
    """Rec.709 gains that make light of this colour temperature neutral (luminance kept)."""
    x = -4.6070e9 / kelvin ** 3 + 2.9678e6 / kelvin ** 2 + .09911e3 / kelvin + .244063
    y = -3 * x * x + 2.87 * x - .275
    X, Z = x / y, (1 - x - y) / y
    rgb = np.array([[3.2406, -1.5372, -.4986], [-.9689, 1.8758, .0415], [.0557, -.2040, 1.0570]]) @ np.array([X, 1, Z])
    return 1 / rgb
