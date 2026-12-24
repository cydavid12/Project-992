"""Speed over time. The loop plan closes exactly: whole period, exact distance, no clipping at a stop line.

A plan with constant acceleration limits is averaged with two moving windows. Averaging keeps the distance and the
period, lands exactly on a stop, bounds jerk by the window length and leaves acceleration continuous.
"""
import numpy as np
from constants import DT, DRV


def _box(y, n):
    """Centred periodic moving average over an odd number of samples."""
    k = np.zeros(len(y))
    k[:n // 2 + 1] = 1
    k[len(y) - n // 2:] = 1
    return np.fft.irfft(np.fft.rfft(y) * np.fft.rfft(k / n), len(y))


def _ring_diff(y):
    return (np.roll(y, -1) - np.roll(y, 1)) / (2 * DT)


def _plan(path, cap, stops, up, down):
    """Fastest plan under `cap`; returns (time nodes, distance nodes) with the holds inserted."""
    n, ds, e = path.n, path.ds, cap ** 2
    idx = {int(round(st["s"] / ds)) % n: st["hold"] for st in stops}  # stop accuracy is half a grid step, 0.13 m
    for i in idx:
        e[i] = 0
    for _ in range(2):
        for i in range(n - 1, -1, -1):
            e[i] = min(e[i], e[(i + 1) % n] + 2 * down * ds)
        for i in range(n):
            e[i] = min(e[i], e[i - 1] + 2 * up * ds)
    v = np.sqrt(e)
    t, T, S = 0.0, [], []
    for i in range(n):
        T.append(t), S.append(i * ds)
        if i in idx:
            t += idx[i]
            T.append(t), S.append(i * ds)
        t += 2 * ds / (v[i] + v[(i + 1) % n])
    return np.append(T, t), np.append(S, path.length)


def loop_speed(path, spec, surface, up, duration):
    """Dict of 120 Hz arrays s, v, a, j over one period. A stop's `hold` is the time the car is truly still."""
    window = 2.5
    for _ in range(6):
        r = _loop_speed(path, spec, surface, up, duration, window)
        if abs(r["window"] - window) < 0.06 or not spec.get("stops"):
            return r
        window = r["window"]
    return r


def _loop_speed(path, spec, surface, up, duration, window):
    N = int(round(duration / DT))
    base = path.profile(spec["speed_limit"], np.arange(path.n) * path.ds)
    curve = np.sqrt(surface["lateral"] / (np.abs(path.f["kappa"]) + 1e-9))
    stops = [dict(q, hold=q["hold"] + window) for q in spec.get("stops", [])]
    down = surface["decel"]
    run = lambda m: _plan(path, np.minimum(base * m, 0.97 * curve), stops, up, down)
    t_fast = run(1.0)[0][-1]
    if t_fast > duration:
        raise ValueError("%.0f m needs %.1f s at the limit; shorten the loop or a hold" % (path.length, t_fast))
    lo, hi = 0.35, 1.0
    if run(lo)[0][-1] < duration:
        raise ValueError("%.0f m is too short for %.0f s" % (path.length, duration))
    for _ in range(45):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if run(mid)[0][-1] > duration else (lo, mid)
    T, S = run(hi)
    T = T * duration / T[-1]
    t = np.arange(N) * DT
    drift = path.length * t / duration
    raw = np.interp(t, T, S) - drift
    n2 = 49  # 0.4 s
    for n1 in range(61, 721, 6):
        s = _box(_box(raw, n1), n2)
        v = _ring_diff(s) + path.length / duration
        a = _ring_diff(v)
        j = _ring_diff(a)
        if j.max() <= DRV["jerk_drive"] and -j.min() <= DRV["jerk_brake"]:
            break
    else:
        raise ValueError("no smoothing window meets the jerk limits")
    v[np.abs(v) < 1e-7] = 0.0
    return dict(s=s + drift, v=v, a=a, j=j, pace=hi, window=(n1 + n2) * DT)


def join_speed(v0, a0, j0, v1, T, distance=None):
    """Quintic speed from the loop state to steady tunnel speed; optional exact distance. Returns s,v,a,j(t)."""
    A = np.array([[T ** 3, T ** 4, T ** 5], [3 * T ** 2, 4 * T ** 3, 5 * T ** 4], [6 * T, 12 * T ** 2, 20 * T ** 3]])
    c = np.concatenate([[v0, a0, j0 / 2], np.linalg.solve(A, [v1 - v0 - a0 * T - j0 * T * T / 2, -a0 - j0 * T, -j0])])
    p = np.polynomial.Polynomial(c)
    if distance is not None:
        bump = np.polynomial.Polynomial([0, 0, 0, 1]) * np.polynomial.Polynomial([T, -1]) ** 3
        p = p + bump * ((distance - p.integ()(T)) / bump.integ()(T))
    return p.integ(), p, p.deriv(), p.deriv(2)
