"""Fits the three-channel scattering numbers to a spectral sky (12 wavelengths, CIE 1931 colours). numpy only, about a minute.
Prints RAY, OZ and the sun's colour above the air for atmo_common.glslinc and light_rig.gd."""
import os, sys, math, numpy as np
from concurrent.futures import ProcessPoolExecutor
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../../World"))
import sky_atmosphere as A
LAM = np.linspace(400, 700, 12)
g = lambda x, m, a, b: np.exp(-.5 * ((x - m) * np.where(x < m, a, b)) ** 2)   # Wyman, Sloan, Shirley 2013
X = 1.056 * g(LAM, 599.8, .0264, .0323) + .362 * g(LAM, 442., .0624, .0374) - .065 * g(LAM, 501.1, .0490, .0382)
Y = .821 * g(LAM, 568.8, .0213, .0247) + .286 * g(LAM, 530.9, .0613, .0322); Z = 1.217 * g(LAM, 437., .0845, .0278) + .681 * g(LAM, 459., .0385, .0725)
M = np.array([[3.2406, -1.5372, -.4986], [-.9689, 1.8758, .0415], [.0557, -.2040, 1.0570]]) @ np.stack([X, Y, Z])
B = 1 / (LAM ** 5 * (np.exp(1.4388e7 / LAM / 5778) - 1)); B = B / (B * Y).sum()               # sunlight above the air, close to a 5778 K body
RAYL = 1.241e-6 * (LAM / 1000.) ** -4 * (1 + .0117 * (LAM / 1000.) ** -2); RAYL = RAYL * 13.558e-6 / np.interp(550, LAM, RAYL)
O3 = np.interp(LAM, [400, 450, 480, 500, 520, 550, 575, 600, 620, 650, 680, 700], np.array([.01, .16, .7, 1.2, 1.75, 3.3, 4.7, 5.0, 4.0, 2.4, 1.3, .85])) * 1.881 / 3.3 * 1e-6
ALTS = (43., 19., 7., 2.)
def run(job):
    ray, oz, alt, vis = job; A.RAY, A.OZ = np.array(ray), np.array(oz); A._cache.clear(); L = A._Lut.__init__.__defaults__
    A._Lut.__init__.__defaults__ = (16, 64); st = {"fog": {"visibility_m": vis}, "alt_m": 20, "weather": "clear"}; s = math.radians(alt)
    # Aerosol follows the air() of the day; it subtracts RAY[1], so hold that at the green value.
    air = A.air; keep = np.array([5.802, 13.558, 33.1]) * 1e-6
    A.air = lambda q: (setattr(A, "RAY", keep), air(q), setattr(A, "RAY", np.array(ray)))[1]
    D = A.sky_dome(st, [0, math.cos(s), math.sin(s)], 32, 24, 32); T = A.transmittance_to_space(st, math.sin(s)); A.air = air; A._Lut.__init__.__defaults__ = L
    return A.irradiance(D) / A.SUN_KLUX, T
def rgb(pool, ray, oz, sun):
    r = list(pool.map(run, [(ray, oz, a, 40000.) for a in ALTS])); return np.array([np.concatenate([k * sun, t * sun]) for k, t in r])
if __name__ == "__main__":
    with ProcessPoolExecutor(4) as p:
        jobs = [(tuple(RAYL[i:i + 3]), tuple(O3[i:i + 3]), a, 40000.) for a in ALTS for i in range(0, 12, 3)]; r = list(p.map(run, jobs)); T = []
        for k in range(len(ALTS)):
            c = r[k * 4:k * 4 + 4]; T.append(np.concatenate([M @ (np.concatenate([q[j] for q in c]) * B) for j in (0, 1)]))
        T = np.array(T); sun = M @ B; x = np.log(np.concatenate([[5.802, 13.558, 33.1], [.65, 1.881, .085]])); f = lambda x: rgb(p, np.exp(x[:3]) * 1e-6, np.exp(x[3:]) * 1e-6, sun)
        wt = np.array([1, 1, 1, .7, .7, .7]) * np.array([1, 1, 1, .5])[:, None]; res = lambda y: ((np.log(np.maximum(y, 1e-6)) - np.log(np.maximum(T, 1e-6))) * wt).ravel()
        y = f(x); print("before, stops error sky|sun by altitude", ALTS, "\n", (np.log2(y / T)).round(2))
        for it in range(3):
            J = np.stack([(res(f(x + .05 * np.eye(6)[k])) - res(y)) / .05 for k in range(6)], 1); d = np.linalg.solve(J.T @ J + .02 * np.eye(6), -J.T @ res(y)); x = x + np.clip(d, -.5, .5); y = f(x)
        print("after\n", (np.log2(y / T)).round(2)); print("RAY", np.exp(x[:3]).round(3), "OZ", np.exp(x[3:]).round(3), "SUN", sun.round(4)); print("spectral sky B/R", (T[:, 2] / T[:, 0]).round(2), "fitted", (y[:, 2] / y[:, 0]).round(2))
