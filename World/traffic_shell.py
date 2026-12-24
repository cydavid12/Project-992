"""Vehicle body surfaces (traffic2). numpy only.

A body is the smooth intersection of the surfaces a designer would draw: flank, bonnet and deck, nose, tail, floor, and a
glasshouse of side glass, roof, windscreen and rear screen. Every edge has its own radius, so shoulders and creases stay crisp.
Points are found by casting rays from a spine; shading normals come from the exact gradient of the field.
"""
import numpy as np
from traffic_geo import Guide, grid, unit, fix_out

# stations per metre along the body, points on the half ring, steps in each end cap
DENS = {0: (30, 116, 40), 1: (9, 34, 13), 2: (2.6, 11, 4)}


class Tab:
    """Guide sampled to a table."""

    def __init__(self, pts, soft=.08):
        if np.isscalar(pts):
            pts = [(0, pts), (1, pts)]
        pts = sorted(pts, key=lambda q: q[0]); g = Guide(pts, soft)
        self.x = np.linspace(pts[0][0] - 1.2, pts[-1][0] + 1.2, 1600); self.v = g(self.x)

    def __call__(self, x):
        return np.interp(x, self.x, self.v)


def smax(a, b, k):
    h = np.maximum(k - np.abs(a - b), 0.)
    return np.maximum(a, b) + h * h / (4 * k)


def smin(a, b, k):
    return -smax(-a, -b, k)


def ramp(u, r):
    """max(u, 0) with a rounded corner."""
    return .5 * (u + np.sqrt(u * u + r * r)) - r * .0


def sstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


class CarBody:
    """Implicit surface of a passenger vehicle; negative inside. See traffic_cars.body for the parameters."""

    def __init__(self, s):
        self.s = s; W = self.w = s["W"] / 2
        T = lambda k, soft=.08: Tab(s[k], soft)
        self.pw, self.zu, self.zl, self.zt, self.fl = T("pw", .2), T("zu", .15), T("zl", .15), T("zt"), T("floor", .1)
        self.scal = Tab(s.get("scallop", 0.), .15)
        self.yn, self.yt = Tab(s["nose"], .022), Tab(s["tail"], .022)
        self.g = "zr" in s
        if self.g:
            self.zb, self.gb, self.zr = T("zb", .15), T("gb", .2), T("zr", .18)

    # ---- pieces
    def plan(self, ax, c):
        a = ax / self.w
        return c[0] * a ** 2 + c[1] * a ** (c[2] if len(c) > 2 else 5)

    def half(self, y, z):
        """Half width of the flank."""
        s = self.s; zu, zl = self.zu(y), self.zl(y)
        u = np.clip((zu - z) / np.maximum(zu - zl, .05), 0, 1)
        X = self.pw(y) - s.get("tumble", .45) * ramp(z - zu, .026) - .25 * np.maximum(z - zu - .06, 0) ** 1.5
        X = X - self.scal(y) * 6.75 * u * (1 - u) ** 2
        k = s.get("kick", .012)
        X = X + k * ramp(1 - np.abs(z - zl) / .085, .12) - s.get("tuck", .38) * ramp(self.fl(y) + s.get("tuck_z", .15) - z, .035)
        for yw, zw, Ra, f in s.get("arches", ()):
            r = np.hypot(y - yw, z - zw)
            X = X + f * (1 - sstep(.0, s.get("flare_w", .115), r - Ra)) * sstep(zw - .32, zw - .05, z)
        return X

    def ytop(self, y):
        return self.zt(y)

    def lower(self, ax, y, z):
        s = self.s; X = self.half(y, z); a = ax / self.w
        Z = self.zt(y) - s.get("crown", .055) * a ** 2
        if "bon" in s:                                       # raised centre of the bonnet between two feature lines
            xb, h, ya = s["bon"]; e = xb - .10 * (y - ya) / max(self.s["y1"] - ya, .1)
            Z = Z + h * (1 - sstep(e - .035, e + .035, ax)) * sstep(ya - .25, ya + .2, y) * (1 - sstep(s["y1"] - .45, s["y1"] - .12, y))
        d = smax((ax - X) * .95, (z - Z) * .97, s.get("k_top", .07))
        n = y - (s["y1"] - self.yn(z) - self.plan(ax, s["nose_plan"]))
        t = (s["y0"] + self.yt(z) + self.plan(ax, s["tail_plan"])) - y
        d = smax(d, n * .94, s.get("k_nose", .055)); d = smax(d, t * .95, s.get("k_tail", .05))
        return smax(d, self.fl(y) - z, .05)

    def wsy(self, z):
        """Windscreen centreline y at height z, slightly convex."""
        (yc, zc), (yh, zh) = self.s["ws"]; t = np.maximum((z - zc) / (zh - zc), 0)     # upright below its base
        return yc + (yh - yc) * t + self.s.get("ws_bow", .035) * 4 * t * (1 - t)

    def rsy(self, z):
        (yb, zb), (yt, zt) = self.s["rs"]; t = np.maximum((z - zb) / (zt - zb), 0)
        return yb + (yt - yb) * t - self.s.get("rs_bow", .03) * 4 * t * (1 - t)

    def gx(self, y, z):
        """Half width of the side glass surface."""
        u = np.maximum(z - self.zb(y), -.1)
        return self.gb(y) - self.s["lean"] * u - self.s.get("lean2", .10) * u * u

    def upper(self, ax, y, z):
        s = self.s; X = self.gx(y, z)
        d = smax((ax - X) * .93, (z - self.zr(y) + s.get("crown_r", .045) * (ax / .6) ** 2) * .99, s.get("k_roof", .10))
        (yc, zc), (yh, zh) = s["ws"]; cf = abs(zh - zc) / np.hypot(yh - yc, zh - zc)
        d = smax(d, (y + s.get("kw", .20) * ax ** 2 - self.wsy(z)) * cf, s.get("k_ws", .055))
        (yb, zb), (yt, zt) = s["rs"]; cr = abs(zt - zb) / np.hypot(yt - yb, zt - zb)
        d = smax(d, (self.rsy(z) - (y - s.get("kr", .12) * ax ** 2)) * cr, s.get("k_rs", .055))
        return smax(d, self.zb(y) - .16 - z, .02)

    def __call__(self, P):
        ax, y, z = np.sqrt(P[..., 0] ** 2 + 1e-10), P[..., 1], P[..., 2]
        d = self.lower(ax, y, z)
        return smin(d, self.upper(ax, y, z), self.s.get("k_belt", .055)) if self.g else d

    def grad(self, P, h=.0025):
        return unit(np.stack([self(P + e) - self(P - e) for e in np.eye(3) * h], -1))


def solve(F, O, D, far=3.2, n=40, it=22):
    """First crossing of F along O + t D."""
    lo, hi, done = np.zeros(O.shape[:-1]), np.full(O.shape[:-1], far), np.zeros(O.shape[:-1], bool)
    for t in np.linspace(far / n, far, n):
        out = F(O + D * t) > 0
        new = out & ~done; hi[new] = t; lo[new] = t - far / n; done |= out
        if done.all():
            break
    a, b = lo, hi
    for _ in range(it):
        m = (a + b) / 2; q = F(O + D * m[..., None]) > 0
        b = np.where(q, m, b); a = np.where(q, a, m)
    return O + D * ((a + b) / 2)[..., None]


class Skin:
    """Triangle skin of an implicit body, with solvers for points on it. Same interface as the older Shell: s, lod, y0, y1, mesh."""

    def __init__(self, s, F, lod=0, mat="Paint"):
        self.s, self.lod, self.F, self.y0, self.y1 = s, lod, F, s["y0"], s["y1"]
        dn, nt, nc = DENS[lod]; L = self.y1 - self.y0
        if L > 8:
            dn *= .42; nt = int(nt * (.85 if lod == 0 else 1))
        zs, c0, c1 = s["spine"]                              # spine height, inset of its ends from tail and nose
        ya, yb = self.y0 + c0, self.y1 - c1; far = max(s["W"], s["H"]) * 1.5
        ph = np.linspace(0, np.pi / 2, 61 if lod == 0 else 31)
        th = np.linspace(0, np.pi, 9)

        def fan(sg):
            Q = self.cast(np.full(len(ph), ya if sg < 0 else yb)[:, None], zs, sg * ph[:, None], th[None], far)
            e = np.linalg.norm(np.diff(Q, axis=0), axis=2).mean(1); turn = np.r_[0, np.cumsum(e)]
            return np.interp(np.linspace(0, turn[-1], nc + 1), turn, ph)
        p0, p1 = fan(-1), fan(1); mid = np.linspace(ya, yb, max(3, int((yb - ya) * dn)))
        oy = np.r_[np.full(nc, ya), mid, np.full(nc, yb)]; phi = np.r_[-p0[:0:-1], np.zeros(len(mid)), p1[1:]]
        # spread the points of each ring by length and turning, so that they gather on edges
        nd = 200 if lod == 0 else 90
        td = np.linspace(0, np.pi, nd); Q = self.cast(oy[:, None], zs, phi[:, None], td[None], far)
        e = np.linalg.norm(np.diff(Q, axis=1), axis=2); d = unit(np.diff(Q, axis=1) + 1e-12)
        an = np.arccos(np.clip((d[:, 1:] * d[:, :-1]).sum(2), -1, 1)); an = np.pad(an, ((0, 0), (1, 1)))
        wt = e + s.get("gather", .10) * np.minimum((an[:, 1:] + an[:, :-1]) / 2, .5) + 1e-6
        k = np.exp(-.5 * (np.arange(-6, 7) / 2.) ** 2); k /= k.sum()
        wt = np.apply_along_axis(lambda v: np.convolve(np.pad(v, 6, "edge"), k, "valid"), 1, wt)
        cu = np.concatenate([np.zeros((len(oy), 1)), np.cumsum(wt, 1)], 1); cu /= cu[:, -1:]
        TH = np.stack([np.interp(np.linspace(0, 1, nt), c, td) for c in cu])
        g = np.exp(-.5 * (np.arange(-4, 5) / 1.5) ** 2); g /= g.sum()
        TH = np.apply_along_axis(lambda v: np.convolve(np.pad(v, 4, "edge"), g, "valid"), 0, TH)
        P = self.cast(oy[:, None], zs, phi[:, None], TH, far)
        if lod == 0:                                         # put a row of points exactly on each feature line of the flank
            idx = np.arange(nt)
            for line in s.get("snap", (F.zu, F.zl)):
                g_ = P[..., 2] - line(P[..., 1]); j = np.argmax(g_ > 0, 1); ok = (j > 6) & (j < nt - 6) & (np.abs(phi) < 1.2); jj = np.maximum(j, 1); a = np.arange(len(j))
                q = np.clip(-g_[a, jj - 1] / np.where(np.abs(g_[a, jj] - g_[a, jj - 1]) < 1e-9, 1, g_[a, jj] - g_[a, jj - 1]), 0, 1); near = jj - 1 + (q > .5)
                tc = TH[a, jj - 1] + q * (TH[a, jj] - TH[a, jj - 1]); dl = np.where(ok, tc - TH[a, near], 0.)
                TH = TH + dl[:, None] * np.exp(-((idx[None] - near[:, None]) / 3.) ** 2)
            P = self.cast(oy[:, None], zs, phi[:, None], TH, far)
        P[:, 0, 0] = P[:, -1, 0] = 0.
        N = F.grad(P); N[:, 0, 0] = N[:, -1, 0] = 0.; N = unit(N)
        P = np.concatenate([P, P[:, -2:0:-1] * [-1, 1, 1]], 1); N = np.concatenate([N, N[:, -2:0:-1] * [-1, 1, 1]], 1)
        for i in (0, -1):                                    # poles
            P[i] = P[i].mean(0); N[i] = unit(N[i].mean(0))
        self.mesh = fix_out(grid(P, mat, closed_v=True, N=N))

    def cast(self, oy, zs, phi, th, far):
        oy, phi, th = np.broadcast_arrays(oy, phi, th)
        O = np.stack([np.zeros_like(oy, float), oy, np.full(oy.shape, zs)], -1)
        D = np.stack([np.cos(phi) * np.sin(th), np.sin(phi), -np.cos(phi) * np.cos(th)], -1)
        return solve(self.F, O, D, far)

    def _at(self, O, D, far=2.5):
        P = solve(self.F, np.atleast_2d(np.asarray(O, float)), np.atleast_2d(np.asarray(D, float)), far, 60, 26)
        return P, self.F.grad(P)

    def side(self, y, z):
        """Surface point and normal on the right flank."""
        y, z = np.broadcast_arrays(np.atleast_1d(np.asarray(y, float)), np.atleast_1d(np.asarray(z, float)))
        O = np.stack([np.full(y.shape, self.s["W"]), y, z], -1); D = np.tile([-1., 0, 0], (len(y), 1))
        return self._out(O, D)

    def end(self, a, z, end="nose"):
        """Point at wrap coordinate a = x + distance back from the end plane."""
        a, z = np.broadcast_arrays(np.atleast_1d(np.asarray(a, float)), np.atleast_1d(np.asarray(z, float)))
        sg, ye = (1, self.y1) if end == "nose" else (-1, self.y0)
        O = np.stack([a + .02, np.full(a.shape, ye + sg * .02), z], -1); D = np.tile([-1., -sg, 0], (len(a), 1))
        return self._out(O, D)

    def front(self, x, z, end="nose"):
        x, z = np.broadcast_arrays(np.atleast_1d(np.asarray(x, float)), np.atleast_1d(np.asarray(z, float)))
        sg, ye = (1, self.y1) if end == "nose" else (-1, self.y0)
        return self._out(np.stack([x, np.full(x.shape, ye + sg * .05), z], -1), np.tile([0., -sg, 0], (len(x), 1)))

    def top(self, x, y):
        x, y = np.broadcast_arrays(np.atleast_1d(np.asarray(x, float)), np.atleast_1d(np.asarray(y, float)))
        return self._out(np.stack([x, y, np.full(x.shape, self.s["H"] + .2)], -1), np.tile([0., 0, -1.], (len(x), 1)))

    def _out(self, O, D, far=2.2):
        G = lambda P: -self.F(P)
        P = solve(G, O, D, far, 160, 24)
        return P, self.F.grad(P)
