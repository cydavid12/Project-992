"""Loads constants.json (the single source of numbers) and shared math helpers."""
import json, os
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(HERE, "constants.json")) as f:
    C = json.load(f)
V, SUS, DRV, CAM, GBX, CH = (C[k] for k in ("vehicle", "suspension", "driving", "camera", "gearbox", "channels"))
DT = 1.0 / C["sim_hz"]
G = C["gravity"]
L = V["wheelbase"]
WHEELS = ("FL", "FR", "RL", "RR")
WHEEL_X = np.array([-V["track_front"], V["track_front"], -V["track_rear"], V["track_rear"]]) / 2
WHEEL_Y = np.array([L, L, 0.0, 0.0])
ROLL_R = np.array([V["tyre_radius_front"]] * 2 + [V["tyre_radius_rear"]] * 2) - V["contact_deflection"]


def smoothstep(e0, e1, x):
    u = np.clip((np.asarray(x, float) - e0) / (e1 - e0), 0, 1)
    return u * u * (3 - 2 * u)


def gauss(y, sigma):
    """Centred Gaussian filter, sigma in samples, edges extended linearly so slopes survive."""
    y = np.asarray(y, float)
    if sigma < 0.3 or len(y) < 3:
        return y.copy()
    n = int(np.ceil(4 * sigma))
    k = np.exp(-0.5 * (np.arange(-n, n + 1) / sigma) ** 2)
    k /= k.sum()
    i = np.arange(1, n + 1)
    pad = np.concatenate([y[0] - (y[1] - y[0]) * i[::-1], y, y[-1] + (y[-1] - y[-2]) * i])
    return np.convolve(pad, k, "valid")


def window_extreme(y, n, op):
    """Running min or max over +-n samples (op = np.minimum or np.maximum)."""
    out, done = np.asarray(y, float).copy(), 0
    while done < n:
        step = min(max(done, 1), n - done)
        p = np.pad(out, step, mode="edge")
        out = op(op(p[:-2 * step], p[2 * step:]), out)
        done += step
    return out


def rot(axis, a):
    """Stack of rotation matrices, shape (..., 3, 3)."""
    a = np.asarray(a, float)
    m = np.zeros(a.shape + (3, 3))
    i, j = {"x": (1, 2), "y": (2, 0), "z": (0, 1)}[axis]
    k = 3 - i - j
    m[..., k, k] = 1
    m[..., i, i] = m[..., j, j] = np.cos(a)
    m[..., i, j], m[..., j, i] = -np.sin(a), np.sin(a)
    return m


def quat(m):
    """Rotation matrices (N,3,3) to sign-continuous quaternions (w,x,y,z)."""
    m = np.asarray(m)
    t = np.stack([1 + m[:, 0, 0] + m[:, 1, 1] + m[:, 2, 2], 1 + m[:, 0, 0] - m[:, 1, 1] - m[:, 2, 2],
                  1 - m[:, 0, 0] + m[:, 1, 1] - m[:, 2, 2], 1 - m[:, 0, 0] - m[:, 1, 1] + m[:, 2, 2]], 1)
    a, b, c = m[:, 2, 1] - m[:, 1, 2], m[:, 0, 2] - m[:, 2, 0], m[:, 1, 0] - m[:, 0, 1]
    d, e, f = m[:, 0, 1] + m[:, 1, 0], m[:, 0, 2] + m[:, 2, 0], m[:, 1, 2] + m[:, 2, 1]
    cand = np.stack([np.stack([t[:, 0], a, b, c], 1), np.stack([a, t[:, 1], d, e], 1),
                     np.stack([b, d, t[:, 2], f], 1), np.stack([c, e, f, t[:, 3]], 1)], 1)
    q = cand[np.arange(len(m)), t.argmax(1)]
    q /= np.linalg.norm(q, axis=1, keepdims=True)
    flip = np.cumprod(np.where((q[1:] * q[:-1]).sum(1) < 0, -1.0, 1.0))
    q[1:] *= flip[:, None]
    return q


def pace(minute):
    """(speed multiplier, mood) for a minute of day, blended across band boundaries."""
    bands, half = C["pace"]["bands"], C["pace"]["blend_minutes"] / 2
    minute = minute % 1440
    i = max(k for k, b in enumerate(bands) if b["start_minute"] <= minute)
    m = bands[i]["multiplier"]
    since, until = minute - bands[i]["start_minute"], (bands[i + 1]["start_minute"] if i + 1 < len(bands) else 1440) - minute
    if since < half:
        p = bands[i - 1]["multiplier"]
        m = p + (m - p) * float(smoothstep(-half, half, since))
    elif until < half:
        n = bands[(i + 1) % len(bands)]["multiplier"]
        m = n + (m - n) * float(smoothstep(-half, half, until))
    return m, bands[i]["mood"]
