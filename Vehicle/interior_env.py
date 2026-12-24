"""Cabin envelope and shared layout constants (owned by w06)."""
import json, math, os
import numpy as np
import interior_geo as g

HERE = os.path.dirname(os.path.abspath(__file__))
DX = -.37                       # driver / steering centreline (left-hand drive)
WC = np.array([DX, 1.44, .770])  # steering wheel centre
TILT = math.radians(23)
WN = np.array([0, -math.cos(TILT), math.sin(TILT)])  # wheel axis, toward driver
WU = np.array([0, math.sin(TILT), math.cos(TILT)])   # wheel up, in plane
WR = np.array([1., 0, 0])
RIM_R, RIM_T = .1755, .0165
HEAD = np.array([DX, 1.022, 1.068])


class Env:
    """Inside surface of roof/glass. Defaults measured from direct_side; replaced by body data."""
    def __init__(self):
        self.src = 'measured defaults'
        yz = np.array([(-.60, .93), (-.35, 1.015), (-.1, 1.09), (.10, 1.137), (.305, 1.187), (.50, 1.226), (.70, 1.262), (.9, 1.285), (1.07, 1.292),
                       (1.25, 1.273), (1.44, 1.225), (1.65, 1.125), (1.85, 1.020), (2.11, .882), (2.2, .84)])
        self._z = g.pchip(yz[:, 0], yz[:, 1])
        hw = np.array([(-.6, .50), (-.35, .56), (.05, .62), (.4, .665), (.8, .69), (1.2, .70), (1.76, .70), (2.2, .66)])
        self._w = g.pchip(hw[:, 0], hw[:, 1])
        self.grid = self.sg = None
        p = os.path.join(HERE, 'body_interface.json')
        if os.path.exists(p):
            try:
                self._load(json.load(open(p)))
            except Exception as e:
                print('interior: body_interface.json not usable:', repr(e))

    def _load(self, j):
        c = j.get('cabin') or {}
        if 'roof_inner_z' in c:
            y, x = np.array(c['y'], float), np.abs(np.array(c['x'], float))
            Z = np.array([[np.nan if v is None else v for v in r] for r in c['roof_inner_z']], float)
            for r in Z:                          # continue the shoulder downward past the glass edge
                k = np.nonzero(~np.isnan(r))[0]
                if len(k):
                    e = k[-1]; m = max(.35, min(1.2, (r[e - 1] - r[e]) / (x[e] - x[e - 1]) * 1.4)) if e else .5
                    r[e + 1:] = np.maximum(r[e] - m * (x[e + 1:] - x[e]), .80)
            self.grid = (y, x, Z)
            if 'side_inner_x' in c:
                self.sg = (y, np.array(c['side_z'], float), np.array(c['side_inner_x'], float))
            self.src = 'body_interface.json'

    def top(self, x, y, m=.018):
        """Highest safe z at (x,y) with margin m."""
        x, y = np.broadcast_arrays(np.abs(np.asarray(x, float)), np.asarray(y, float))
        if self.grid is not None:
            gy, gx, Z = self.grid
            Zf = np.where(np.isnan(Z), .84, Z)
            i = np.clip(np.searchsorted(gy, y) - 1, 0, len(gy) - 2); k = np.clip(np.searchsorted(gx, x) - 1, 0, len(gx) - 2)
            a = np.clip((y - gy[i]) / (gy[i + 1] - gy[i]), 0, 1); b = np.clip((x - gx[k]) / (gx[k + 1] - gx[k]), 0, 1)
            return (Zf[i, k] * (1 - a) + Zf[i + 1, k] * a) * (1 - b) + (Zf[i, k + 1] * (1 - a) + Zf[i + 1, k + 1] * a) * b - m
        z = self._z(y); w = self._w(y); h = np.maximum(z - .86, .02)
        q = np.clip(x / w, 0, 1)
        return .86 + h * (1 - q ** 3.6) ** (1 / 1.9) - .012 - m

    def side(self, y, z, m=.015):
        """Inside half width at (y,z)."""
        y, z = np.broadcast_arrays(np.asarray(y, float), np.asarray(z, float))
        if self.sg is not None:
            gy, gz, S = self.sg
            i = np.clip(np.searchsorted(gy, y) - 1, 0, len(gy) - 2); k = np.clip(np.searchsorted(gz, z) - 1, 0, len(gz) - 2)
            a = np.clip((y - gy[i]) / (gy[i + 1] - gy[i]), 0, 1); b = np.clip((z - gz[k]) / (gz[k + 1] - gz[k]), 0, 1)
            return (S[i, k] * (1 - a) + S[i + 1, k] * a) * (1 - b) + (S[i, k + 1] * (1 - a) + S[i + 1, k + 1] * a) * b - m
        xs = np.linspace(.2, .80, 121)
        T = self.top(xs[None], y.reshape(-1, 1), 0)
        ok = T > z.reshape(-1, 1)
        i = np.where(ok.any(1), 120 - np.argmax(ok[:, ::-1], 1), 0)
        return np.minimum(xs[i], .73).reshape(y.shape) - m
