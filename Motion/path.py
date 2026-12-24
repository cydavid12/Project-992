"""Seamless driving path. `s` is plan distance in metres; yaw = Blender rotation_euler.z (0 faces +Y);
left turns, uphill and "right side lower" are positive, as in World/ROAD_API.md.

A loop is described by control points whose LAST point is the image of the FIRST one. Either they coincide (a real
circuit) or the last is one period further on, and the world there must repeat (`yaw_step`, normally 0).
"""
import json, math
import numpy as np
from constants import smoothstep

DS = 0.25


def ring_gauss(y, sigma):
    """Periodic Gaussian filter, sigma in samples."""
    w = np.fft.rfftfreq(len(y)) * 2 * np.pi
    return np.fft.irfft(np.fft.rfft(y) * np.exp(-0.5 * (w * sigma) ** 2), len(y))


def cubic(a, q):
    """Catmull-Rom lookup in a padded uniform array at fractional index q."""
    i = np.floor(q).astype(int)
    if len(q) and (i.min() < 1 or i.max() > len(a) - 3):
        raise ValueError("path sampled outside its range")
    u = q - i
    p0, p1, p2, p3 = a[i - 1], a[i], a[i + 1], a[i + 2]
    return p1 + 0.5 * u * (p2 - p0 + u * (2 * p0 - 5 * p1 + 4 * p2 - p3 + u * (3 * (p1 - p2) + p3 - p0)))


def _spline(x, y, q):
    """Natural cubic spline through (x, y[n,k]) evaluated at q."""
    n, h = len(x), np.diff(x)
    A, r = np.eye(n), np.zeros_like(y)
    k = np.arange(1, n - 1)
    A[k, k - 1], A[k, k], A[k, k + 1] = h[:-1], 2 * (h[:-1] + h[1:]), h[1:]
    r[1:-1] = 6 * np.diff(np.diff(y, axis=0) / h[:, None], axis=0)
    m = np.linalg.solve(A, r)
    i = np.clip(np.searchsorted(x, q, "right") - 1, 0, n - 2)
    H, a = h[i][:, None], (q - x[i])[:, None]
    b = H - a
    return (m[i] * b ** 3 + m[i + 1] * a ** 3) / (6 * H) + (y[i] / H - m[i] * H / 6) * b + (y[i + 1] / H - m[i + 1] * H / 6) * a


class LoopPath:
    FIELDS = ("x", "y", "z", "yaw", "kappa", "grade", "bank")

    def __init__(self, points, yaw_step=None, bank=0.0, smooth=4.0):
        p = np.asarray(points, float)
        circuit = np.linalg.norm(p[-1, :2] - p[0, :2]) < 0.05
        p = np.column_stack([p, np.zeros(len(p))]) if p.shape[1] == 2 else p.copy()
        if circuit and abs(p[-1, 2] - p[0, 2]) > 1e-6:
            raise ValueError("a circuit must return to its starting height")
        c = p[:, 0] + 1j * p[:, 1]
        psi = 0.0 if yaw_step is None else float(yaw_step)
        n = len(p) - 1
        # One wrapped copy on each side, so the spline cannot tell where the loop starts.
        r = np.exp(1j * psi)
        img = lambda q: c[-1] + (q - c[0]) * r
        inv = lambda q: c[0] + (q - c[-1]) / r
        cc = np.concatenate([inv(c[:-1]), c, img(c[1:])])
        rise = p[-1, 2] - p[0, 2]
        zz = np.concatenate([p[:-1, 2] - rise, p[:, 2], p[1:, 2] + rise])
        u = np.concatenate([[0], np.cumsum(np.abs(np.diff(cc)))])
        q = np.linspace(u[n], u[2 * n], max(64, int((u[2 * n] - u[n]) / 0.02)) + 1)
        d = _spline(u, np.column_stack([cc.real, cc.imag, zz]), q)
        plan = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(d[:, :2], axis=0).T))])
        self.length = float(plan[-1])
        self.n = int(round(self.length / DS))
        self.ds = self.length / self.n
        s = np.arange(self.n) * self.ds
        x, y, z = (np.interp(s, plan, d[:, k]) for k in range(3))
        yaw = np.unwrap(np.arctan2(-np.gradient(d[:, 0], plan), np.gradient(d[:, 1], plan)))
        if yaw_step is None:
            psi = float(2 * np.pi * np.round((yaw[-1] - yaw[0]) / (2 * np.pi)))
        self.seam_yaw_error = float(yaw[-1] - yaw[0] - psi)  # 0 when yaw_step describes the points correctly
        self.yaw_step, self.rise = psi, float(rise)
        t = s / self.length
        sig = smooth / self.ds
        yaw = ring_gauss(np.interp(s, plan, yaw) - psi * t, sig) + psi * t
        # Rebuild position from the smoothed heading, then spread the tiny closing error over the whole loop.
        dz = ring_gauss(z - rise * t, sig) + rise * t
        mid = yaw + np.diff(np.append(yaw, yaw[0] + psi)) / 2
        step = 1j * np.exp(1j * mid) * self.ds
        goal = c[-1] - c[0]
        pos = c[0] + np.concatenate([[0], np.cumsum(step)])
        self.closing_fix = float(abs(pos[-1] - c[0] - goal))
        pos = pos[:-1] + (goal - (pos[-1] - c[0])) * t
        if psi % (2 * np.pi) and self.closing_fix > 1.0:
            raise ValueError("smoothing cannot close this path; reduce `smooth`")
        self.step = goal, np.exp(1j * psi), c[0]
        f = dict(x=pos.real, y=pos.imag, z=dz, yaw=yaw)
        ext = lambda a, jump: np.append(a, a[0] + jump)
        f["kappa"] = (np.roll(ext(yaw, psi)[:-1], -1) + np.where(np.arange(self.n) == self.n - 1, psi, 0)
                      - np.roll(yaw, 1) + np.where(np.arange(self.n) == 0, psi, 0)) / (2 * self.ds)
        zt = dz - rise * t
        f["grade"] = (np.roll(zt, -1) - np.roll(zt, 1)) / (2 * self.ds) + rise / self.length
        f["bank"] = ring_gauss(self.profile(bank, s), 5 / self.ds)
        self._pad = {}
        for k, a in f.items():
            if k in ("x", "y"):
                continue
            j = {"yaw": psi, "z": rise}.get(k, 0.0)
            self._pad[k] = np.concatenate([a[-3:] - j, a, a[:4] + j])
        z0 = pos - 0
        self._pad["c"] = np.concatenate([self._shift(z0[-3:], -1), z0, self._shift(z0[:4], 1)])
        self.f = f

    def profile(self, value, s):
        """Number, or [[s, value], ...] interpolated periodically."""
        if np.ndim(value) == 0:
            return np.full(len(s), float(value))
        k = np.asarray(value, float)
        return np.interp(s, k[:, 0], k[:, 1], period=self.length)

    def _shift(self, c, k):
        goal, r, c0 = self.step
        for _ in range(abs(k)):
            c = c0 + goal + (c - c0) * r if k > 0 else c0 + (c - c0 - goal) / r
        return c

    def at(self, s):
        """All fields at unwrapped distance s."""
        s = np.asarray(s, float)
        lap = np.floor(s / self.length).astype(int)
        q = (s - lap * self.length) / self.ds + 3
        o = {k: cubic(a, q) for k, a in self._pad.items() if k != "c"}
        c = cubic(self._pad["c"], q)
        for k in np.unique(lap):
            if k:
                c = np.where(lap == k, self._shift(c, int(k)), c)
        o["x"], o["y"] = c.real, c.imag
        o["yaw"], o["z"] = o["yaw"] + lap * self.yaw_step, o["z"] + lap * self.rise
        return o


class Branch:
    """The loop with one end replaced by a tunnel lead: departure leaves at s_join, arrival enters there.

    The branch starts on the loop's own curvature, grade and bank and fades them to straight and level over `blend`
    metres. `kappa` and `grade` are optional extra profiles [[metres from the join, value], ...].
    """

    def __init__(self, loop, s_join, distance, side, blend=40.0, kappa=(), grade=()):
        self.loop, self.s0, self.side = loop, s_join, side
        reach, du = distance + 700.0, 0.05  # straight extension covers filter history and look-ahead
        n = int(reach / du) + 1
        u = np.arange(n) * du
        w = 1 - smoothstep(0, blend, u)
        near = loop.at(s_join + side * np.minimum(u, blend))
        add = lambda k: np.interp(u, *np.asarray(k, float).T) if len(k) else 0 * u
        kap, gr, bank = near["kappa"] * w + add(kappa), near["grade"] * w + add(grade), near["bank"] * w
        cum = lambda a: np.concatenate([[0], np.cumsum((a[1:] + a[:-1]) / 2)]) * du * side
        o = loop.at(np.array([s_join]))
        yaw = o["yaw"][0] + cum(kap)
        half = (yaw[1:] + yaw[:-1]) / 2
        c = o["x"][0] + 1j * o["y"][0] + np.concatenate([[0], np.cumsum(1j * np.exp(1j * half))]) * du * side
        self.u = u
        self.f = dict(x=c.real, y=c.imag, z=o["z"][0] + cum(gr), yaw=yaw, kappa=kap, grade=gr, bank=bank)

    def at(self, s):
        s = np.asarray(s, float)
        u = (s - self.s0) * self.side
        a = self.loop.at(np.where(u > 0, self.s0, s))
        return {k: np.where(u > 0, np.interp(u, self.u, self.f[k]), a[k]) for k in LoopPath.FIELDS}


def load_points(spec, base):
    """Control points from the spec, or chained from a p992.route/1 file: {"file", "segments": [ids]}."""
    if "points" in spec:
        return spec["points"]
    import os
    with open(os.path.join(base, spec["file"])) as f:
        segs = {s["id"]: s for s in json.load(f)["segments"]}
    pts = []
    for i in spec["segments"]:
        p = segs[i]["control_points"]
        if pts and math.dist(pts[-1], p[0]) > 0.05:
            raise ValueError("gap before segment " + i)
        pts += p[1:] if pts else p
    return pts
