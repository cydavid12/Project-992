"""Continuous lane path sampled by travelled distance.

Curvature is positive for a left turn, bank positive with the right side lower, grade positive uphill.
`station` is distance along the road centreline; `s` is distance along the path the rear axle travels.
"""
import json, os
import numpy as np
from constants import gauss

DS = 0.25


def _spline(x, y):
    """Natural cubic spline second derivatives (Thomas algorithm), y is (n, k)."""
    n, h = len(x), np.diff(x)
    m = np.zeros_like(y)
    if n < 3:
        return m
    d = 6 * np.diff(np.diff(y, axis=0) / h[:, None], axis=0)
    diag, up = 2 * (h[:-1] + h[1:]), h[1:-1]
    c, r = np.zeros(n - 2), np.zeros_like(d)
    for i in range(n - 2):
        lo = h[i] if i else 0.0
        den = diag[i] - lo * (c[i - 1] if i else 0)
        c[i] = up[i] / den if i < n - 3 else 0
        r[i] = (d[i] - lo * (r[i - 1] if i else 0)) / den
    for i in range(n - 3, -1, -1):
        m[i + 1] = r[i] - c[i] * m[i + 2]
    return m


def _spline_eval(x, y, m, q):
    i = np.clip(np.searchsorted(x, q, "right") - 1, 0, len(x) - 2)
    h, a = (x[i + 1] - x[i])[:, None], (q - x[i])[:, None]
    b = h - a
    return (m[i] * b ** 3 + m[i + 1] * a ** 3) / (6 * h) + (y[i] / h - m[i] * h / 6) * b + (y[i + 1] / h - m[i + 1] * h / 6) * a


def _hermite5(x, p, d, dd, q):
    """Quintic Hermite: position, first and second derivative at every knot."""
    i = np.clip(np.searchsorted(x, q, "right") - 1, 0, len(x) - 2)
    h = (x[i + 1] - x[i])[:, None]
    u = (q - x[i])[:, None] / h
    u3, u4, u5 = u ** 3, u ** 4, u ** 5
    return ((1 - 10 * u3 + 15 * u4 - 6 * u5) * p[i] + (10 * u3 - 15 * u4 + 6 * u5) * p[i + 1]
            + h * ((u - 6 * u3 + 8 * u4 - 3 * u5) * d[i] + (-4 * u3 + 7 * u4 - 3 * u5) * d[i + 1])
            + h * h * ((u * u - 3 * u3 + 3 * u4 - u5) / 2 * dd[i] + (u3 - 2 * u4 + u5) / 2 * dd[i + 1]))


def _dense(points, seg=None):
    """Centreline (n,3) sampled about every 5 cm, plus each sample's control-point coordinate."""
    p = np.asarray(points, float)
    if seg and all(k in seg for k in ("station_m", "heading_rad", "curvature")) and len(seg["station_m"]) == len(p):
        x, th, k = (np.asarray(seg[n], float) for n in ("station_m", "heading_rad", "curvature"))
        g = np.asarray(seg["grade"], float) if "grade" in seg else np.gradient(p[:, 2], x)
        d = np.stack([-np.sin(th), np.cos(th), g], 1)
        dd = np.stack([-np.cos(th) * k, -np.sin(th) * k, np.gradient(g, x)], 1)
        q = np.linspace(x[0], x[-1], max(2, int((x[-1] - x[0]) / 0.05) + 1))
        return _hermite5(x, p, d, dd, q), np.interp(q, x, np.arange(len(p)))
    x = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
    q = np.linspace(0, x[-1], max(2, int(x[-1] / 0.05) + 1))
    return _spline_eval(x, p, _spline(x, p), q), np.interp(q, x, np.arange(len(p)))


def _profile(value, u, n, default):
    """Scalar or one-value-per-control-point attribute, evaluated at control-point coordinate u."""
    a = np.atleast_1d(np.asarray(default if value is None else value, float))
    return np.interp(u, np.arange(n), a) if len(a) == n and n > 1 else np.full(len(u), a[0])


def _first(seg, *names):
    return next((seg[n] for n in names if seg.get(n) is not None), None)


class Path:
    """Centreline plus the ego path offset from it."""

    def __init__(self, segments, ego_offset=None, traffic_side="right", manoeuvres=(), bank_sign=1.0):
        parts, self.warnings, self.segment_spans, last = [], [], [], None
        chain = len(segments) > 1 and all("heading_rad" not in s for s in segments)
        if chain:  # one spline through every segment keeps curvature continuous at joins
            pts, first = [], []
            for i, s in enumerate(segments):
                p = [list(map(float, q)) for q in s["control_points"]]
                if pts:
                    if np.linalg.norm(np.subtract(pts[-1], p[0])) < 0.05:
                        p = p[1:]
                    else:
                        self.warnings.append("position gap before segment %s" % s.get("id", i))
                first.append(max(0, len(pts) - 1))
                pts += p
            dense, u = _dense(pts)
            own = np.searchsorted(np.array(first), u, "right") - 1
        for i, s in enumerate(segments):
            n = len(s["control_points"])
            if chain:
                xyz = dense[own == i]
                uu = np.linspace(0, n - 1, len(xyz))
            else:
                xyz, uu = _dense(s["control_points"], s)
                if last is not None:
                    gap = float(np.linalg.norm(xyz[0] - last))
                    if gap > 0.05:
                        self.warnings.append("position gap %.3f m before segment %s" % (gap, s.get("id", i)))
                    xyz, uu = xyz[1:], uu[1:]
            last = xyz[-1]
            parts.append((xyz, _profile(_first(s, "bank_rad", "bank"), uu, n, 0.0) * bank_sign,
                          _profile(_first(s, "speed_limit_mps", "speed_limit"), uu, n, 22.0),
                          _profile(_first(s, "lane_width_profile_m", "lane_width_m", "lane_widths", "lane_width"), uu, n, 3.5),
                          np.full(len(xyz), i)))
        xyz, bank, limit, lane, seg = (np.concatenate([p[k] for p in parts]) for k in range(5))
        d = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(xyz[:, :2], axis=0), axis=1))])
        keep = np.concatenate([[True], np.diff(d) > 1e-9])
        d, xyz, bank, limit, lane, seg = (a[keep] for a in (d, xyz, bank, limit, lane, seg))
        self.length = float(d[-1])
        self.station = np.arange(0, self.length, DS)
        f = lambda a: np.interp(self.station, d, a)
        self.cx, self.cy, self.cz = f(xyz[:, 0]), f(xyz[:, 1]), gauss(f(xyz[:, 2]), 1 / DS)
        self.bank, self.limit, self.lane = gauss(f(bank), 3 / DS), f(limit), gauss(f(lane), 5 / DS)
        for i, s in enumerate(segments):
            w = d[seg == i]
            if len(w):
                self.segment_spans.append({"id": s.get("id", str(i)), "station0": float(w[0]), "station1": float(w[-1])})
        self.ctheta = np.unwrap(np.arctan2(-np.gradient(self.cx), np.gradient(self.cy)))
        side = 1.0 if traffic_side == "right" else -1.0
        base = side * self.lane / 2 if ego_offset is None else np.full(len(self.station), float(ego_offset))
        self.offset, self.changes = self._offsets(base, manoeuvres)
        self._ego()

    def _offsets(self, base, manoeuvres):
        off, changes = base.copy(), []
        for m in sorted((m for m in manoeuvres if m["type"] == "lane_change"), key=lambda m: m["s"]):
            u = np.clip((self.station - m["s"]) / m["length"], 0, 1)
            w = u ** 4 * (35 - 84 * u + 70 * u ** 2 - 20 * u ** 3)  # C3 blend: curvature and steering stay smooth
            before = float(np.interp(m["s"], self.station, off))
            off = off + (m["to"] - off) * w
            changes.append(dict(m, s1=m["s"] + m["length"], direction="right" if m["to"] > before else "left"))
        return off, changes

    def _ego(self):
        nx, ny = np.cos(self.ctheta), np.sin(self.ctheta)  # right-hand normal
        x, y = self.cx + nx * self.offset, self.cy + ny * self.offset
        z = self.cz - self.offset * np.tan(self.bank)
        step = np.diff(x) * -np.sin(self.ctheta[:-1]) + np.diff(y) * np.cos(self.ctheta[:-1])
        if np.any(step < DS * 0.2):
            raise ValueError("ego offset folds the path: bend radius is smaller than the lane offset")
        s = np.concatenate([[0], np.cumsum(np.hypot(np.diff(x), np.diff(y)))])
        self.s = np.arange(0, s[-1], DS)
        f = lambda a: np.interp(self.s, s, a)
        # A 1 m Gaussian removes resampling noise, far below the wheelbase scale.
        self.x, self.y, self.z = gauss(f(x), 1 / DS), gauss(f(y), 1 / DS), gauss(f(z), 1 / DS)
        self.st = f(self.station)
        self.yaw = np.unwrap(np.arctan2(-np.gradient(self.x), np.gradient(self.y)))
        self.kappa = gauss(np.gradient(self.yaw, DS), 1 / DS)
        self.grade = np.arctan(np.gradient(self.z, DS))
        self.ebank, self.elimit, self.eoffset = f(self.bank), f(self.limit), f(self.offset)

    def to_s(self, station):
        return np.interp(station, self.st, self.s)

    def to_station(self, s):
        return np.interp(s, self.s, self.st)

    def at(self, name, s):
        """Any ego array at distance s; positions extrapolate linearly off the ends."""
        a = getattr(self, name)
        r = np.interp(s, self.s, a)
        if name in ("x", "y", "z", "st"):
            s = np.asarray(s, float)
            r = r + np.maximum(s - self.s[-1], 0) * (a[-1] - a[-2]) / DS + np.minimum(s - self.s[0], 0) * (a[1] - a[0]) / DS
        return r


def load_route(scn, base):
    """Resolve a scenario's route block to (segments, traffic side, bank sign)."""
    r = scn["route"]
    if "points" in r:
        seg = {k: v for k, v in r.items() if k != "points"}
        return [dict(seg, id=r.get("id", "inline"), control_points=r["points"])], r.get("traffic_side", "right"), 1.0
    with open(os.path.join(base, r["file"])) as f:
        doc = json.load(f)
    segs = {s["id"]: s for s in doc["segments"]}
    # Contract sign (World/TERRAIN_API.md): positive lowers the right side. Some packs document the opposite.
    text = str(doc.get("sign_conventions", {}).get("bank_rad", "")).lower()
    flip = any(k in text for k in ("raises the right", "right edge higher", "right side higher"))
    side = r.get("traffic_side", doc.get("traffic_side", scn.get("traffic_side", "right")))
    return [segs[i] for i in r["segments"]], side, r.get("bank_sign", -1.0 if flip else 1.0)
