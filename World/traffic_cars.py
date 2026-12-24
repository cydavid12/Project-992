"""Passenger car, taxi, van and exotic stand-in generators (w27). numpy only."""
import numpy as np
from traffic_geo import (Mesh, Guide, grid, blob, lathe, tube, rot, unit, smoothstep, rounded, sdf, side_field,
                         front_field, wrap_field, top_field, smooth_line, fix_out)

NC = 16  # control points on the half section
# per LOD: samples per section interval, station spacing, cap rings
LODS = {0: (5, .035, 9), 1: (2, .11, 4), 2: (1, .30, 2)}


def smax(a, b, k=.01):
    h = np.clip(.5 + .5 * (a - b) / k, 0, 1)
    return b + (a - b) * h + k * h * (1 - h)


class Shell:
    """Closed lofted body. Section is a periodic cubic B-spline over 2*(NC-1) control points."""

    def __init__(self, s, lod=0, mat="Paint"):
        self.s, self.lod = s, lod
        g = self.g = {k: Guide(s[k], s.get("soft", .08)) for k in ("zf", "wb", "zs", "ws", "zh", "wh", "zr", "wr", "zc")}
        self.y0, self.y1 = s["y0"], s["y1"]
        kv, dy, nr = LODS[lod]
        dy = dy * max(1, (self.y1 - self.y0) / 5.5)
        R0, R1 = s.get("r_tail", .10), s.get("r_nose", .10)
        n = max(6, int(round((self.y1 - self.y0 - R0 - R1) / dy)))
        ph = np.linspace(0, 1, nr + 1)[:-1] * np.pi / 2
        q = .85   # exponent below 1 squares the corner a little: closer to curvature-continuous
        ins, off = 1 - np.sin(ph) ** (q * 1.0), 1 - np.cos(ph) ** 1.0
        face = np.linspace(0, 1, nr + 2)[:-1] ** .8
        Y = np.concatenate([np.full(len(face), self.y0), self.y0 + R0 * off, np.linspace(self.y0 + R0, self.y1 - R1, n),
                            (self.y1 - R1 * off)[::-1], np.full(len(face), self.y1)])
        inset = np.concatenate([np.full(len(face), R0), R0 * ins, np.zeros(n), (R1 * ins)[::-1], np.full(len(face), R1)])
        k = np.concatenate([face, np.ones(2 * nr + n), face[::-1]])
        # drop the duplicated rim ring (ph=0 equals face k=1), keep k=1 from caps
        C = self.ctrl(Y)
        t = np.arange((2 * NC - 2) * kv) / kv
        S = self.section(C, t)
        zm = (S[..., 1].max(1) + S[..., 1].min(1)) / 2
        hh, hw = (S[..., 1].max(1) - S[..., 1].min(1)) / 2, S[..., 0].max(1)
        fx, fz = (1 - inset / hw) * k, (1 - inset / hh) * k
        P = np.stack([S[..., 0] * fx[:, None], np.broadcast_to(Y[:, None], S.shape[:2]),
                      zm[:, None] + (S[..., 1] - zm[:, None]) * fz[:, None]], 2)
        self.P = self.warp(P)
        self.Y, self.t = Y, t
        self.mesh = grid(self.P, mat, closed_v=True)
        fix = self.mesh
        if (fix.N[:, 2] * (fix.V[:, 2] - .8)).sum() < 0:
            fix.N, fix.F = -fix.N, fix.F[:, ::-1]
        self.mesh = fix_out(fix)

    def ctrl(self, y):
        g = {k: f(y) for k, f in self.g.items()}
        s = self.s
        zf, wb, zs, ws, zh, wh, zr, wr, zc = (g[k] for k in ("zf", "wb", "zs", "ws", "zh", "wh", "zr", "wr", "zc"))
        tuck, bulge = s.get("tuck", .035), s.get("bulge", .02)
        cr = s.get("crease", .5)
        L = lambda a, b, f: a + (b - a) * f
        xb, zbt = wh - .02, zh + .02
        pts = [(0 * y, zf), (.5 * wb, zf), (wb - .07, zf), (wb - .005, zf + .015), (wb + .01, zf + .10),
               (ws - tuck, L(zf + .10, zs, .52)), (ws - tuck * .3, zs - .085), (ws, zs - .012), (ws - .006, zs + .03 + .03 * (1 - cr)),
               (L(ws, wh, .75), L(zs, zh, .8)), (xb, zbt),
               (L(xb, wr, .45) + bulge, L(zbt, zr, .5)), (wr + .025, zr - .055 * np.clip((zr - zh) / .25, .1, 1)),
               (wr - .05, zr + .01), (wr * .55, L(zr, zc, .80)), (0 * y, zc)]
        return np.stack([np.stack(np.broadcast_arrays(*p), -1) for p in pts], 1)

    @staticmethod
    def section(C, t):
        full = np.concatenate([C, C[:, -2:0:-1] * [-1, 1]], 1)
        n = full.shape[1]
        i = np.floor(t).astype(int)
        f = t - i
        w = np.stack([(1 - f) ** 3, 3 * f ** 3 - 6 * f ** 2 + 4, -3 * f ** 3 + 3 * f ** 2 + 3 * f + 1, f ** 3], 0) / 6
        return sum(full[:, (i + k - 1) % n] * w[k][None, :, None] for k in range(4))

    def warp(self, P):
        """Plan curvature and side profile of nose and tail, screen curvature, arch flares."""
        s, P = self.s, P.copy()
        x, y, z = P[..., 0], P[..., 1].copy(), P[..., 2]
        W = s["W"] / 2
        for end, sg, key in ((self.y1, 1, "nose"), (self.y0, -1, "tail")):
            c = s[key]
            w = smoothstep(0, 1, 1 - np.clip((end - y) * sg / c.get("reach", .8), 0, 1))
            a = np.abs(x) / W
            plan = c["plan"] * (.30 * a ** 2 + .70 * a ** c.get("pow", 4.))
            P[..., 1] -= sg * w * (plan + Guide(c["prof"], c.get("soft", .05))(z))
        for yc, half, amp in s.get("screens", []):
            w = np.exp(-((y - yc) / half) ** 2) * smoothstep(s["zh"][0][1] - .1, s["zh"][0][1] + .25, z)
            P[..., 1] -= amp * w * (np.abs(x) / W) ** 2
        y = P[..., 1]
        for (yw, zw, Ra, fl) in s.get("arches", []):
            r = np.hypot(y - yw, z - zw)
            f = np.where(r < Ra, 1, np.exp(-(np.maximum(r - Ra, 0) / s.get("flare_w", .07)) ** 2))
            f = f * smoothstep(.55 * W, .8 * W, np.abs(x)) * smoothstep(zw - Ra * .9, zw - Ra * .2, z)
            P[..., 0] += np.sign(x) * fl * f
        return P

    def iso(self, t, ya, yb, n=60):
        """Surface curve at section parameter t between stations ya..yb, warped. Returns [n,3]."""
        Y = np.linspace(ya, yb, n)
        S = self.section(self.ctrl(Y), np.array([t]))[:, 0]
        return self.warp(np.stack([S[:, 0], Y, S[:, 1]], 1)[None])[0]


# -- wheels -----------------------------------------------------------------------------------
def wheel(R=.33, w=.205, rim=.215, style="five", lod=0, disc=True, col="Rim", deep=.0):
    """Wheel with tyre, axis x, outer face +x, centred on its hub."""
    m = Mesh()
    n = {0: 96, 1: 40, 2: 18}[lod]
    h, sw = R - rim, w / 2
    if lod < 2:
        prof = [(-sw * .72, rim - .012), (-sw * .80, rim + .004), (-sw * .93, rim + h * .28), (-sw, rim + h * .52),
                (-sw * .965, R - h * .20), (-sw * .84, R - .010), (-sw * .66, R - .002), (0, R), (sw * .66, R - .002),
                (sw * .84, R - .010), (sw * .965, R - h * .20), (sw, rim + h * .52), (sw * .93, rim + h * .28), (sw * .80, rim + .004), (sw * .72, rim - .012)]
        P = smooth_line(prof, 43 if lod == 0 else 21)
        if lod == 0:   # circumferential tread grooves
            keep = []
            for q in P:
                keep.append(q)
            P = np.array(keep)
            gv = []
            for x0 in (-.42 * sw, -.14 * sw, .14 * sw, .42 * sw):
                gv += [(x0 - .0045, R - .0008), (x0 - .0035, R - .007), (x0 + .0035, R - .007), (x0 + .0045, R - .0008)]
            mid = np.abs(P[:, 0]) < sw * .60
            P = np.vstack([P[(P[:, 0] < 0) & ~mid], gv, P[(P[:, 0] >= 0) & ~mid]])
    else:
        P = np.array([(-sw * .75, rim), (-sw, rim + h * .5), (-sw * .8, R), (sw * .8, R), (sw, rim + h * .5), (sw * .75, rim)])
    m.add(_out(lathe(P, "Tyre", n)))
    if lod == 0:  # subtle sidewall ridge
        m.add(tube([(sw * .985, (rim + h * .36) * np.cos(a), (rim + h * .36) * np.sin(a)) for a in np.linspace(0, 2 * np.pi, 72, endpoint=False)], .0018, "Tyre", 5, closed=True))
    face = sw * .62
    if style == "steel":
        d = [(0, .035), (.03, .034), (.055, .028), (.075, .006), (.55 * rim, -.004), (.72 * rim, .012), (.86 * rim, .004), (.93 * rim, .010), (rim, .016)]
    else:
        d = [(0, .0), (.03, .001), (.06, -.004), (.5 * rim, -.004 - deep), (.85 * rim, .004 - deep * .5), (.95 * rim, .012), (rim, .015)]
    rr = np.linspace(.004, rim - .004, {0: 26, 1: 10, 2: 4}[lod])
    dz = np.interp(rr, *np.array(d).T)
    if lod == 0:
        dz = np.convolve(np.pad(dz, 1, "edge"), [.25, .5, .25], "valid")
    th = np.linspace(0, 2 * np.pi, n, endpoint=False)
    G = np.stack([np.broadcast_to((face + dz)[:, None], (len(rr), n)), rr[:, None] * np.cos(th), rr[:, None] * np.sin(th)], 2)
    f = grid(G, col, closed_v=True)
    if f.N[:, 0].sum() < 0:
        f.N, f.F = -f.N, f.F[:, ::-1]
    f = fix_out(f)
    if lod < 2:
        ns, sp, split, inr, tw = {"five": (5, .034, 0, .075, 0), "ten": (10, .013, 0, .07, 0), "twin": (5, .036, .010, .075, 0), "turbine": (12, .012, 0, .08, .55),
                                  "steel": (8, .030, 0, .55, 0), "multi": (15, .0085, 0, .068, 0), "blade": (7, .020, 0, .07, .3)}[style]
        inr = inr if inr < .3 else inr * rim
        ro = rim * (.88 if style != "steel" else .70)

        def win(P):
            r, a = np.hypot(P[:, 1], P[:, 2]), np.arctan2(P[:, 2], P[:, 1])
            a = a - tw * (r / rim)
            seg = 2 * np.pi / ns
            u = np.abs((a + seg / 2) % seg - seg / 2) * r
            d1 = sp * (1.25 - .35 * r / rim) - u
            if split:
                d1 = np.minimum(d1, -split + u + np.where(r < rim * .45, 1, 0)) if False else d1
            return smax(smax(inr - r, r - ro, .012), d1, .012)
        if lod == 0:
            k = f.cut(win)
            k = f.recess(k, (-.022, 0, 0), col)
            f.drop(k)
            if split:
                def slot(P):
                    r, a = np.hypot(P[:, 1], P[:, 2]), np.arctan2(P[:, 2], P[:, 1])
                    seg = 2 * np.pi / ns
                    u = np.abs((a + seg / 2) % seg - seg / 2) * r
                    return smax(smax(rim * .46 - r, r - rim * .84, .01), u - split, .01)
                f.recess(f.cut(slot), (-.018, 0, 0), "RimDark")
        else:
            f.M[win(f.centres()) < 0] = "RimDark"
    m.add(f)
    # barrel, back plate, brake disc and calliper-free hub
    m.add(_out(lathe([(face + .012, rim - .003), (face + .017, rim + .003), (face + .010, rim + .009), (sw * .74, rim - .002)], col, n)))
    if lod < 2:
        b = lathe([(face + .010, rim - .008), (.2 * sw, rim - .022), (-.6 * sw, rim - .024)], "RimDark", n)
        b = fix_out(b)
        if (b.N[:, 1] * b.V[:, 1]).sum() > 0:
            b.N, b.F = -b.N, b.F[:, ::-1]
        m.add(b)
        if disc:
            rd = rim * .80
            m.add(_out(lathe([(-.012, .02), (-.0121, rd - .001), (-.016, rd), (-.034, rd), (-.036, .02)][::-1], "Disc", n), axial=True))
        m.add(_disc(-.045, rim - .02, "RimDark", n))
    if lod == 0:
        for i in range(5):
            a = 2 * np.pi * (i + .5) / 5
            m.add(blob((face - .003 + (.026 if style == "steel" else 0), .036 * np.cos(a), .036 * np.sin(a)), (.007, .0085, .0085), "Chrome", 3, (6, 10)))
        m.add(blob((face + .001, 0, 0), (.006, .024, .024), "RimDark", 2.5, (8, 20), e2=2.5))
    return m


def _disc(x, r, mat, n):
    a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    rr = np.array([.001, r])[:, None]
    m = grid(np.stack([np.full((2, n), x), rr * np.cos(a), rr * np.sin(a)], 2), mat, closed_v=True)
    m.N[:] = (1, 0, 0)
    return fix_out(m)


def _out(m, axial=False):
    """Orient a lathe about x so normals point away from its axis."""
    c, n = m.centres(), m.fnormals()
    if (c[:, 1:] * n[:, 1:]).sum() < 0:
        m.N, m.F = -m.N, m.F[:, ::-1]
    return fix_out(m)


# -- detail builders --------------------------------------------------------------------------
def arches(sh, liner=True):
    m, s = sh.mesh, sh.s
    W = s["W"] / 2
    for (yw, zw, Ra, fl) in s.get("arches", []):
        xi = W - s.get("arch_in", .32)
        if sh.lod == 2:
            q = (np.hypot(m.centres()[:, 1] - yw, m.centres()[:, 2] - zw) < Ra) & (np.abs(m.centres()[:, 0]) > xi)

        def f(P):
            d = np.hypot(P[:, 1] - yw, (P[:, 2] - zw)) - Ra
            return np.where((np.abs(P[:, 0]) < xi) | (P[:, 2] > zw + Ra * 1.1), .3, d)
        k = m.cut(f)
        E = m.border(k)
        P = m.V
        if sh.lod < 2:
            c = m.V[E].mean(1)
            side = np.abs(np.hypot(c[:, 1] - yw, c[:, 2] - zw) - Ra) < .01
            off = np.zeros_like(P)
            off[:, 0] = -np.sign(P[:, 0]) * .035
            lip = m.M[k][0] if k.any() else "Paint"
            m.wall(E[side], off, s.get("lip_mat", lip))
        m.drop(np.concatenate([k, np.zeros(len(m.F) - len(k), bool)]))
        if liner:
            a = np.linspace(-.05 * np.pi, 1.05 * np.pi, {0: 36, 1: 16, 2: 8}[sh.lod])
            for sg in (1, -1):
                xo = W - .075
                G = np.stack([np.stack([np.full(len(a), sg * x), yw + (Ra + .004) * np.cos(a), zw + (Ra + .004) * np.sin(a)], 1) for x in (xi - .03, xo)])
                L = grid(G, "Liner")
                rad = L.V - [0, yw, zw]
                rad[:, 0] = 0
                L.N = -unit(rad)
                m.add(fix_out(L))
                D = grid(np.stack([np.stack([np.full(len(a), sg * (xi - .03)), yw + r * np.cos(a), zw + r * np.sin(a)], 1) for r in (.001, Ra + .004)]), "Liner")
                D.N[:] = (sg, 0, 0)
                m.add(fix_out(D))


def side_glass(sh, y0, y1, pillars=(), t0=10.45, t1=12.05, r=.05, glass="Glass", rear_dark=None, seal=.012, chrome=False, belt=None):
    """Side daylight opening between stations y0<y1. pillars: (y_at_belt, y_at_top, half width)."""
    m = sh.mesh
    lo, hi = sh.iso(t0, y0, y1), sh.iso(t1, y0, y1)
    poly = np.vstack([lo[:, 1:], hi[::-1, 1:]])
    keep = np.ones(len(poly), bool)
    gap = np.abs(lo[:, 2] - hi[:, 2]) > .045
    ok = np.concatenate([gap, gap[::-1]])
    poly = poly[ok & keep]
    if r:
        # round only true corners of the outline
        q = [poly[0], poly[gap.sum() - 1], poly[gap.sum()], poly[-1]]
        poly = _round_poly(poly, q, r)
    sh.dlo = poly
    f = side_field(poly, .25)
    if sh.lod == 2:
        k = (f(m.centres()) < 0) & (np.abs(m.fnormals()[:, 0]) > .4)
        m.M[k] = "GlassDark"
        return
    fo = lambda P: f(P) - seal
    m.paint(fo, "Chrome" if chrome else "Trim", only=("Paint", "Paint2"))
    k = m.cut(f)
    m.M[k] = "Frit"
    zone = m.M == "Frit"
    # individual panes
    edges = [(y0 - 9, y0 - 9)] + [p[:2] for p in pillars] + [(y1 + 9, y1 + 9)]
    zc = (poly[:, 1].min(), poly[:, 1].max())

    def pane(P):
        u = np.clip((P[:, 2] - zc[0]) / (zc[1] - zc[0]), 0, 1)
        d = f(P) + .010
        for a, b, hw in pillars:
            d = np.maximum(d, hw - np.abs(P[:, 1] - (a + (b - a) * u)))
        return np.where(np.abs(P[:, 0]) < .25, .3, d)
    k = m.cut(pane) & (np.append(zone, np.zeros(0, bool)) if len(zone) == len(m.F) else m.M == "Frit")
    c = m.centres()
    g = np.where(c[:, 1] < rear_dark, "GlassDark", glass) if rear_dark is not None else np.full(len(c), glass, object)
    m.M[k] = g[k]
    if sh.lod == 0:
        gm = np.isin(m.M, ("Glass", "GlassDark")) & k
        m.recess(gm, lambda V, N: -N * .005, "Rubber")


def _round_poly(poly, corners, r):
    """Resample a dense polygon keeping it exact except near given corners, which get arcs."""
    q = [np.argmin(((poly - c) ** 2).sum(1)) for c in corners]
    n = len(poly)
    seg = np.linalg.norm(np.roll(poly, -1, 0) - poly, axis=1)
    s = np.concatenate([[0], np.cumsum(seg)])
    L = s[-1]
    P = np.vstack([poly, poly[:1]])
    at = lambda t: np.stack([np.interp(t % L, s, P[:, i]) for i in (0, 1)], -1)
    cuts = sorted(set(q))
    out = []
    for i, c in enumerate(cuts):
        a, b = s[c], s[cuts[(i + 1) % len(cuts)]]
        if b <= a:
            b += L
        prev = (s[c] - s[cuts[i - 1]]) % L or L
        rr = min(r, (b - a) * .45, prev * .45)
        nxt = cuts[(i + 1) % len(cuts)]
        nn = (s[cuts[(i + 2) % len(cuts)]] - s[nxt]) % L or L
        r2 = min(r, (b - a) * .45, nn * .45)
        t = np.linspace(0, 1, 7)[:, None]
        p0, p2 = at(a - rr), at(a + rr)
        out.append((1 - t) ** 2 * p0 + 2 * t * (1 - t) * poly[c] + t * t * p2)
        out.append(at(np.linspace(a + rr, b - r2, 40)[1:-1]))
    return np.vstack(out)


def screen(sh, ya, yb, t=13.1, z0=0, z1=0, frit=.035, rear=False, glass="Glass", r=.06, ylim=None):
    """Windscreen or rear screen on the top surface between stations ya (base) and yb (header)."""
    m = sh.mesh
    e = sh.iso(t, ya, yb, 40)
    c0, c1 = sh.iso(15., ya, yb, 40)[[0, -1], 2]
    base, top = e[0, 2] + z0, e[-1, 2] + z1
    poly = np.vstack([[(-.6, base)], [(q[0], q[2]) for q in e if base <= q[2] <= top + .001], [(-.6, top)]])
    if len(poly) < 4:
        return
    poly = _round_poly(poly, [poly[1], poly[-2]], r)
    # crown: centre of a screen sits higher than its corners at the same station
    cr0, cr1 = max(0, c0 - e[0, 2]) * .35, max(0, c1 - e[-1, 2]) * .8
    lo, hi = ylim if ylim else (min(ya, yb) - .25, max(ya, yb) + .25)
    zspan = max(top - base, .05)

    def f(P):
        x = np.abs(P[:, 0])
        u = np.clip((P[:, 2] - base) / zspan, 0, 1.2)
        crown = (cr0 + (cr1 - cr0) * u) * (1 - np.clip(x / .7, 0, 1) ** 2)
        d = sdf(poly, np.stack([x, P[:, 2] - crown], 1))
        return np.where((P[:, 1] < lo) | (P[:, 1] > hi), .3, d)
    if sh.lod == 2:
        m.M[(f(m.centres()) < 0) & (m.fnormals()[:, 2] > -.1)] = "GlassDark"
        return
    if sh.lod == 0:
        m.groove(lambda P: f(P) - .004, .003, .006)
    m.paint(f, "Frit")
    k = m.cut(lambda P: f(P) + frit)
    m.M[k] = "GlassDark" if rear and glass != "Glass" else glass
    return f


def tail_glass(sh, poly, frit=.03, glass="GlassDark", nose=False):
    """Screen in a flat end cap: outline in front view."""
    m = sh.mesh
    f = front_field(poly, ymin=sh.y1 - 1.3) if nose else front_field(poly, ymax=sh.y0 + .8)
    if sh.lod == 2:
        m.M[(f(m.centres()) < 0) & (np.abs(m.fnormals()[:, 0]) < .8)] = "GlassDark"
        return
    m.paint(f, "Frit")
    if sh.lod == 0:
        m.groove(lambda P: f(P) - .004, .003, .005)
    k = m.cut(lambda P: f(P) + frit)
    m.M[k] = glass


def lamp(sh, poly, end, bits, lens="LensClear", depth=.05, bowl="LampBowl", reach=.8, sides=(1, -1)):
    """Recessed lamp cluster wrapped round a corner, with a lens on the body surface.
    bits: list of (material, outline) or (material, inset0, inset1) contour light guides."""
    m = sh.mesh
    yend, sg = (sh.y1, 1) if end == "nose" else (sh.y0, -1)
    for sd in sides:
        f = wrap_field(poly, yend, sg, reach, sd)
        if sh.lod == 2:
            k = f(m.centres()) < 0
            if not k.any():
                m.cut(f)
                k = f(m.centres()) < 0
            m.M[k] = "Head2" if end == "nose" else "Tail"
            continue
        k = m.cut(f)
        if not k.any():
            continue
        L = m.sub(k, lens)
        m.M[k] = bowl
        fix = lambda name: name + ("R" if sd > 0 else "L") if name == "Turn" else name
        for b in bits:
            if len(b) == 3:
                a0, a1 = b[1], b[2]
                q = m.cut(lambda P: np.maximum(f(P) + a0, -(f(P) + a1)))
            else:
                q = m.cut(wrap_field(b[1], yend, sg, reach, sd))
            q &= np.isin(m.M, (bowl,)) & (f(m.centres()) < 0)
            m.M[q] = fix(b[0])
        k = f(m.centres()) < 1e-5
        k &= np.isin(m.M, (bowl, "Drl", "Tail", "Brake", "TurnL", "TurnR", "Reverse", "Head", "Chrome", "LampBowl"))
        m.recess(k, (-sd * depth * .45, -sg * depth, 0), "LampBowl")
        if sh.lod == 0:
            g = Mesh().add(L)
            g.recess(np.ones(len(g.F), bool), lambda V, N: -N * .0015, "Gap")
            m.add(g)
        else:
            m.add(L)


def surf_point(sh, x, z, end):
    """Point and normal on the nose or tail nearest front-view position (x,z)."""
    m = sh.mesh
    yy = m.V[:, 1] * (1 if end == "nose" else -1)
    d = np.hypot(m.V[:, 0] - x, m.V[:, 2] - z) - .15 * (yy - yy.max())
    i = np.argmin(d)
    return m.V[i], m.N[i]


def projector(sh, x, z, r, end="nose", mat="Head", back=.028):
    """Lens and bezel inside a headlamp, both sides."""
    if sh.lod == 2:
        return
    p, _ = surf_point(sh, x, z, end)
    n = 28 if sh.lod == 0 else 12
    out = Mesh()
    out.add(_out(lathe([(-.012, r * 1.22), (.006, r * 1.24), (.010, r * 1.16), (.002, r * 1.02)], "Chrome", n)))
    out.add(blob((0, 0, 0), (r * .5, r, r), mat, 2, (12, n)))
    out = out.moved(R=np.array([[0, -1, 0], [1, 0, 0], [0, 0, 1.]]))   # +x axis to +y
    if end == "tail":
        out = out.moved(R=rot("z", np.pi))
    sg = 1 if end == "nose" else -1
    sh.mesh.add(out.moved((x, p[1] - sg * back, z)).both())


def grille(sh, poly, end="nose", bars=None, bar_mat="Trim", depth=.045, back="Mesh", rim=None, reach=.35):
    """Opening with depth, dark core and optional slats. bars=(pitch, duty, angle)."""
    m = sh.mesh
    f = front_field(poly, ymin=sh.y1 - reach) if end == "nose" else front_field(poly, ymax=sh.y0 + reach)
    if sh.lod == 2:
        k = m.cut(f)
        m.M[k] = "Trim"
        return
    if rim:
        m.paint(lambda P: f(P) - rim[1], rim[0])
    k = m.cut(f)
    slats = m.sub(k, bar_mat) if bars and sh.lod == 0 else None
    m.M[k] = back
    sg = 1 if end == "nose" else -1
    m.recess(k, (0, -sg * depth, 0), "Trim")
    if slats is not None:
        pitch, duty, ang = bars

        def g(P):
            if ang == "hex":
                a = [(P[:, 0] * np.cos(q) + P[:, 2] * np.sin(q)) for q in (0, np.pi / 3, 2 * np.pi / 3)]
                h = [np.abs((v / pitch + .5 * (i != 0)) % 1 - .5) * pitch for i, v in enumerate(a)]
                return np.minimum(np.minimum(h[0], h[1]), h[2]) - pitch * duty / 2
            v = P[:, 2] * np.cos(ang) + np.abs(P[:, 0]) * np.sin(ang)
            return np.abs((v / pitch) % 1 - .5) * pitch - pitch * duty / 2
        q = slats.cut(g)
        slats.drop(~q)
        slats.V[:, 1] -= sg * .012
        q = np.ones(len(slats.F), bool)
        E = slats.border(q)
        slats.wall(E, (0, -sg * .018, 0), bar_mat)
        w = slats.M.copy()
        # walls of a proud strip face outward
        n = len(q)
        slats.F[n:] = slats.F[n:, ::-1]
        slats.N[slats.F[n:].ravel()] *= 1
        idx = np.unique(slats.F[n:])
        slats.N[idx] = -slats.N[idx]
        m.add(slats)


def handles(sh, spots, mat="Paint", length=.19):
    if sh.lod == 2:
        return
    m = sh.mesh
    for y, z in spots:
        c = m.V[(np.abs(m.V[:, 1] - y) < .08) & (np.abs(m.V[:, 2] - z) < .05) & (m.V[:, 0] > .3)]
        x = c[:, 0].max()
        if sh.lod == 0:
            f = side_field(rounded([(y - .055, z - .022), (y + .045, z - .022), (y + .045, z + .026), (y - .055, z + .026)], .022), .3)
            k = m.cut(f)
            m.recess(k, lambda V, N: -N * .016, "Paint")
        a = np.linspace(-1, 1, 9)
        path = [(x + .020 - .020 * abs(q) ** 3, y + q * length / 2, z + .004) for q in a]
        m.add(tube(path, [.007] + [.0115] * 7 + [.007], mat, 10 if sh.lod == 0 else 6, e=2.6, flat=.62).both())


def mirror(sh, y, z, x, size=(.115, .055, .068), mat="Paint", arm=True):
    """Door mirrors: tapered housing, glass, foot and repeater."""
    m = sh.mesh
    n = {0: (22, 32), 1: (10, 14), 2: (5, 8)}[sh.lod]
    h = blob((0, 0, 0), size, mat, 2.7, n, e2=2.3)
    h.V[:, 1] += np.where(h.V[:, 1] > 0, .35 * h.V[:, 1], 0)          # streamlined front
    h.V[:, 2] -= .10 * h.V[:, 0]
    out = Mesh()
    if sh.lod < 2:
        k = h.cut(lambda P: np.maximum(P[:, 1] + size[1] * .55, sdf(np.array([(size[0] * .86 * np.cos(a), size[2] * .80 * np.sin(a) - .1 * size[0] * .86 * np.cos(a)) for a in np.linspace(0, 6.283, 40, endpoint=False)]), P[:, [0, 2]])))
        h.M[k] = "Mirror"
        if sh.lod == 0:
            h.recess(k, (0, .010, 0), "Trim")
            t = h.cut(lambda P: np.maximum(np.abs(P[:, 2] + .012) - .005, .02 - P[:, 1] + .0 * P[:, 0]))
            t &= h.V[h.F].mean(1)[:, 0] > .02
            h.M[t] = "TurnR"
    out.add(h.moved((x + size[0] * .92, y, z), rot("z", -.10)))
    if arm and sh.lod < 2:
        out.add(tube([(x - .03, y + .015, z - .075), (x + .02, y + .01, z - .062), (x + .07, y, z - .04)], [.026, .021, .02], "Trim", 10, k=8, flat=1.0, e=2.4))
    L = out.mirrored()
    L.M[L.M == "TurnR"] = "TurnL"
    m.add(out, L)


def wipers(sh, ybase, zbase, half=.55, n=2):
    if sh.lod:
        return
    # laid along the screen base, sampled on the real surface
    m = sh.mesh
    sel = m.N[:, 2] > .25
    V, N = m.V[sel], m.N[sel]

    def on(x, y):
        w = np.exp(-((V[:, 0] - x) ** 2 + (V[:, 1] - y) ** 2) / .03 ** 2) + 1e-30
        n = unit((N * w[:, None]).sum(0))
        # fit a local plane so the blade lies on the curved glass
        return np.array([x, y, 0]) + [0, 0, ((V[:, 2] + (N[:, 0] * (V[:, 0] - x) + N[:, 1] * (V[:, 1] - y)) / N[:, 2]) * w).sum() / w.sum()] + n * .014
    for x0, x1 in ((half * .95, -.02), (.02, -half * .90)):
        pts = [on(x0 + (x1 - x0) * t, ybase + .02 - .07 * t) for t in np.linspace(0, 1, 7)]
        m.add(tube(pts, .0055, "Trim", 6, k=14))
        m.add(tube([on(x0 * .75 + x1 * .25 - .12, ybase + .08), pts[3] + [0, 0, .010]], .007, "Trim", 6))


def plate(sh, z, end="tail", w=.26, h=.055, y=None):
    """Blank registration plate (no characters) with a frame."""
    if sh.lod == 2:
        return
    p, _ = surf_point(sh, 0, z, end)
    sg = 1 if end == "nose" else -1
    m = blob((0, 0, 0), (w, .008, h), "Plate", 12, (10, 48) if sh.lod == 0 else (6, 16), R=rot("x", np.pi / 2), e2=6) if False else _slab(w, h, .006, "Plate")
    m.add(_slab(w + .012, h + .012, .003, "Trim"))
    sh.mesh.add(m.moved((0, p[1] + sg * .012, z), rot("z", 0 if sg > 0 else np.pi)))


def _slab(w, h, t, mat, r=.012, n=5):
    """Thin rounded plate facing +y with a bevelled edge."""
    o = rounded([(-w, -h), (w, -h), (w, h), (-w, h)], r, n)
    rings = [(o * 0, t), (o * (1 - .003 / np.array([w, h])), t), (o, t - .002), (o, -t)]
    G = np.stack([np.stack([q[:, 0], np.full(len(q), y), q[:, 1]], 1) for q, y in rings])
    g = grid(G, mat, closed_v=True)
    flat = np.arange(len(g.V)) < 2 * len(o)
    g.N[flat[:len(g.N)]] = (0, 1, 0)
    if g.N[:, 1].sum() < 0:
        g.N = -g.N
    g.N[:, 1] = np.abs(g.N[:, 1])
    side = ~flat[:len(g.N)]
    g.N[side] = unit(g.V[side] * [1 / w, 0, 1 / h] + [0, .3, 0])
    return fix_out(g)


def cabin(sh, floor=.30, dash=(1.55, .86), seats=(), roof=1.40, driver=True, lhd=True, cloth="Seat"):
    """Simple upholstered interior. seats: (x, y, scale)."""
    if sh.lod == 2:
        return
    q = (14, 20) if sh.lod == 0 else (7, 10)
    m = Mesh()
    W = sh.s["W"] / 2 - .13
    m.add(blob((0, dash[0], dash[1] - .10), (W, .24, .14), "Dash", 5, q, e2=2.6))
    m.add(blob((0, (dash[0] + sh.y0) / 2 + .3, floor), (W, 1.35, .05), "Dash", 6, (6, 16)))
    for x, y, w in seats:
        m.add(blob((x, y + .18, floor + .24), (w, .27, .11), cloth, 4, q, e2=2.6))
        m.add(blob((x, y - .13, floor + .55), (w * .96, .085, .34), cloth, 3.5, q, R=rot("x", .28), e2=3))
        for hx in ((0,) if w < .4 else (-w * .55, w * .55)):
            m.add(blob((x + hx, y - .235, floor + .93), (.12, .042, .075), cloth, 3, q, e2=2.6))
    d = -1 if lhd else 1
    if seats:
        sx = d * abs(seats[0][0])
        c = np.array([sx, dash[0] - .33, dash[1] + .0])
        ring = [(c + [.18 * np.cos(a), -.18 * np.sin(a) * .42 * -1 * -1, .18 * np.sin(a) * .9]) for a in np.linspace(0, 6.283, 28, endpoint=False)]
        m.add(tube(ring, .014, "Trim", 8, closed=True))
        m.add(blob(c, (.17, .02, .03), "Trim", 2.6, q))
        if driver:
            m.add(occupant((sx, seats[0][1], floor + .30), sh.lod, hands=c))
    sh.mesh.add(m)


def occupant(hip, lod=0, hands=None, cloth="Cloth"):
    """Seated background figure, softly modelled; reads as a person through glass, not a hero character."""
    q, n = ((16, 22), 12) if lod == 0 else ((8, 10), 7)
    h = np.asarray(hip, float)
    m = Mesh()
    m.add(tube([h + [0, .02, .02], h + [0, -.03, .18], h + [0, -.09, .35], h + [0, -.09, .43]], [.150, .145, .160, .09], cloth, n + 6, k=12, flat=1.18))
    m.add(tube([h + [0, -.085, .43], h + [0, -.07, .52]], .050, "Skin", n))
    m.add(blob(h + [0, -.045, .615], (.073, .090, .110), "Skin", 2.1, q))
    m.add(blob(h + [0, -.062, .640], (.081, .093, .103), "Hair", 2.1, q))
    for s in (1, -1):
        sh_ = h + [s * .185, -.07, .38]
        e = h + [s * .25, .14, .22]
        w = (np.asarray(hands) + [s * .165, -.02, .05]) if hands is not None else h + [s * .13, .38, .08]
        m.add(tube([sh_, e, w], [.056, .046, .032], cloth, n, k=12))
        m.add(blob(w, (.035, .05, .04), "Skin", 2.2, (8, 10)))
        m.add(tube([h + [s * .09, .03, .0], h + [s * .13, .42, .08], h + [s * .12, .55, -.25]], [.085, .068, .05], "ClothDark", n, k=12))
    return m


def exhausts(sh, xs, z, r=.032, y=None):
    if sh.lod == 2:
        return
    p, _ = surf_point(sh, xs[0], z + .06, "tail")
    y = p[1] - .005 if y is None else y
    t = lathe([(.16, r * .9), (0, r), (-.003, r * .97), (0, r * .9), (.14, r * .85)], "Chrome", 24 if sh.lod == 0 else 10, "y")
    a = fix_out(t)
    c = _disc(0, r, "Gap", 20).moved((0, .06, 0), rot("z", -np.pi / 2))
    for x in xs:
        sh.mesh.add(a.moved((x, y, z)), c.moved((x, y, z)))


def taxi_sign(sh, y, col="Sign", w=.20):
    m = sh.mesh
    z = m.V[(np.abs(m.V[:, 1] - y) < .15) & (np.abs(m.V[:, 0]) < .1), 2].max()
    q = {0: (20, 36), 1: (8, 14), 2: (5, 8)}[sh.lod]
    b = blob((0, 0, .075), (w, .062, .062), col, 4.5, q, e2=3)
    b.V[:, 1] *= 1 - .35 * np.clip(b.V[:, 2] / .13, 0, 1)
    m.add(b.moved((0, y, z)), blob((0, y, z + .008), (w * .9, .07, .014), "Trim", 4, q))
    if sh.lod:
        return
    # generic word TAXI as strokes on both faces, readable from each side
    S = {"T": [[(-1, 1), (1, 1)], [(0, 1), (0, -1)]], "A": [[(-1, -1), (0, 1), (1, -1)], [(-.55, -.25), (.55, -.25)]],
         "X": [[(-1, -1), (1, 1)], [(-1, 1), (1, -1)]], "I": [[(0, 1), (0, -1)]]}
    for side in (1, -1):
        x = -.125
        for ch, adv in (("T", .075), ("A", .08), ("X", .075), ("I", .04)):
            for st in S[ch]:
                pts = [(x + p[0] * .025, .0535 + .004 - .0135 * (p[1] * .03 + .075) / .13 * 1.0, .073 + p[1] * .030) for p in st]
                t = tube(pts, .0052, "Dash", 6, flat=1)
                m.add(t.moved((0, y, z), rot("z", 0 if side > 0 else np.pi)))
            x += adv


def roof_rails(sh, ya, yb):
    if sh.lod == 2:
        return
    e = sh.iso(13.35, ya, yb, 14)
    p = e + [0, 0, .042]
    p[0, 2] -= .036
    p[-1, 2] -= .036
    sh.mesh.add(tube(p, .013, "Chrome" if sh.s.get("rail_chrome") else "Trim", 10 if sh.lod == 0 else 6, k=30 if sh.lod == 0 else 12, e=2.5).both())


def fin(sh, y):
    if sh.lod:
        return
    i = sh.iso(15., y, y + .01, 2)[0]
    f = blob((0, 0, 0), (.022, .085, .06), "Paint", 2, (16, 24))
    f.V[:, 1] -= .9 * np.clip(f.V[:, 2], 0, 1)
    sh.mesh.add(f.moved(i + [0, 0, -.004]))


def finish_lower(sh, zs, mat="Trim", under=True):
    """Dark sill/bumper base following a height, plus the underside."""
    m = sh.mesh
    g = Guide(zs, .05)
    if zs:
        m.paint(lambda P: P[:, 2] - g(P[:, 1]), mat, only=("Paint",))
    if under:
        c = m.centres()
        k = (m.fnormals()[:, 2] < -.75) & (c[:, 2] < g(c[:, 1]) + .12) & np.isin(m.M, (mat, "Paint"))
        m.M[k] = "Under"


def cladding(sh, width=.055):
    """Unpainted arch surrounds."""
    for (yw, zw, Ra, fl) in sh.s["arches"]:
        sh.mesh.paint(lambda P: np.where(np.abs(P[:, 0]) < .5 * sh.s["W"] / 2, .3, np.hypot(P[:, 1] - yw, P[:, 2] - zw) - Ra - width), "Trim", only=("Paint",))


# -- the cars ---------------------------------------------------------------------------------
def spec(L, W, H, WB, R, fo, prof, belt, waist, floor=.19, roof_w=.61, belt_w=None, sill_w=None, crown=.055, hood_w=.72,
         a_shift=.24, c_shift=.10, taper=(.94, .95), arch=.052, flare=.012, tw=.205, **kw):
    """Compact car description to guide curves.
    prof: dict nose, hood, cowl, header, peak, rear (roof end), deck, tail as (y, z) centreline points."""
    y1, y0 = WB + fo, WB + fo - L
    p, hw = prof, W / 2
    bw = belt_w or hw - .095
    zc = [(y1, p["nose"]), *p["hood"], p["cowl"], p["header"], p["peak"], p["rear"], *p["deck"]]
    cy, cz = p["cowl"][:2]
    hy, hz = p["header"][:2]
    ry, rz = p["rear"][:2]
    zr = [(y1, p["nose"] - .02), *[(q[0], q[1] - .03) for q in p["hood"]], (cy + .05, cz - .055), (cy - a_shift, cz - .015, .05), (hy - a_shift * .55, hz - crown, .07),
          (p["peak"][0], p["peak"][1] - crown), (ry + c_shift, rz - crown), *[(q[0], q[1] - .035) for q in p["deck"]]]
    wr = [(y1, hw * hood_w), (cy + .1, hw * (hood_w + .06), .1), (cy - a_shift, hw * .80, .08), (hy - a_shift * .5, hw * (roof_w + .02), .12), (p["peak"][0], hw * roof_w, .3),
          (ry + c_shift, hw * (roof_w - .02), .15), (min(p["deck"][0][0], ry - .02), hw * kw.pop("deck_w", .66), .1), (y0 - .2, hw * kw.pop("tail_w", .60))]
    S = lambda pts: sorted(pts, key=lambda q: q[0])
    ymid = WB / 2
    s = dict(L=L, W=W, H=H, WB=WB, R=R, y0=y0, y1=y1, tw=tw, zc=S(zc), zr=S(zr), wr=S(wr),
             zf=[(y0, floor + .07), (y0 + .45, floor), (y1 - .5, floor), (y1, floor + .03)],
             ws=[(y0, hw * taper[0], .25), (y0 + .9, hw - .004, .3), (ymid, hw, .4), (WB - .1, hw - .002, .3), (y1, hw * taper[1], .25)],
             wh=[(y0, bw * .93, .2), (.1, bw * .99, .3), (ymid, bw, .4), (cy, bw * 1.0, .3), (y1, bw * .92, .2)],
             wb=[(y0, (sill_w or hw - .06) * .93, .2), (.4, sill_w or hw - .06, .3), (WB - .4, sill_w or hw - .06, .3), (y1, (sill_w or hw - .06) * .93, .2)],
             zh=belt, zs=waist, arches=[(0, R, R + arch, flare), (WB, R, R + arch, flare)], screens=[(cy - .35, .55, .16)], tyre_w=tw)
    s.update(kw)
    return s



def car(c, lod=0):
    """Assemble one passenger vehicle from its data sheet."""
    s = c["spec"]()
    sh = Shell(s, lod)
    m = sh.mesh
    fine = lod == 0
    finish_lower(sh, c["lower"])
    side_glass(sh, *c["dlo"], c.get("pillars", ()), **c.get("dlo_kw", {}))
    screen(sh, *c["screen"], **c.get("screen_kw", {}))
    if "rear_screen" in c:
        screen(sh, *c["rear_screen"], rear=True, **c.get("rear_kw", {}))
    if "tail_glass" in c:
        tail_glass(sh, rounded(*c["tail_glass"]), glass=c.get("tail_tint", "GlassDark"))
    if c.get("cladding"):
        cladding(sh, c["cladding"])
    for poly, r, bits in c["head"]:
        lamp(sh, rounded(poly, r), "nose", bits, depth=c.get("head_depth", .05))
    for x, z, r in c.get("proj", ()):
        projector(sh, x, z, r)
    for poly, r, bits in c["tail"]:
        lamp(sh, rounded(poly, r), "tail", bits, lens="LensRed", depth=.035)
    for g in c.get("grilles", ()):
        g = dict(g)
        grille(sh, rounded(g.pop("poly"), g.pop("r", .03)), **g)
    if fine:
        for poly, r, z in c.get("top_gaps", ()):
            m.groove(top_field(rounded(poly, r, 10), z), only=("Paint", "Trim"))
        for ya, yb, zsill, fr, rr in c.get("doors", ()):
            m.groove(side_field(door_outline(sh, ya, yb, zsill, fr, rr), .3), only=("Paint", "Trim"))
        for poly, r, end in c.get("cap_gaps", ()):
            f = front_field(rounded(poly, r), ymax=s["y0"] + .75) if end == "tail" else front_field(rounded(poly, r), ymin=s["y1"] - .5)
            m.groove(f, only=("Paint", "LensRed", "Trim"))
        for y, z, a, b in c.get("fuel", ()):
            m.groove(side_field(rounded([(y - a, z - b), (y + a, z - b), (y + a, z + b), (y - a, z + b)], .03), .3, side=1), .0015, .004, only=("Paint",))
    arches(sh)
    handles(sh, c.get("handles", ()), c.get("handle_mat", "Paint"))
    if "mirror" in c:
        mirror(sh, *c["mirror"], mat=c.get("mirror_mat", "Paint"))
    if "wipers" in c:
        wipers(sh, *c["wipers"])
    for p in c.get("plates", ()):
        plate(sh, *p)
    if "exhaust" in c:
        exhausts(sh, *c["exhaust"])
    if "rails" in c:
        roof_rails(sh, *c["rails"])
    if "fin" in c:
        fin(sh, c["fin"])
    if "cabin" in c:
        cabin(sh, *c["cabin"], lhd=c.get("lhd", True))
    if "sign" in c:
        taxi_sign(sh, *c["sign"])
    for fn in c.get("extra", ()):
        fn(sh)
    if "livery" in c:
        c["livery"](sh)
    return sh


def door_outline(sh, ya, yb, zs, front, rear):
    """Closed shutline ya..yb (rear, front): sill, front edge points, over the glass, rear edge points."""
    up = sh.iso(12.75, ya - .3, yb + .3, 80)[:, 1:]
    top = [q for q in up[::-1] if ya + .012 < q[0] < (front[-1][0] if front else yb) - .02 and q[1] > (front[-1][1] if front else 0) + .03]
    if rear:
        top = [q for q in top if q[1] > rear[0][1] + .03]
    pts = [(ya if not rear else rear[-1][0] + .22, zs), (yb, zs), *front, *top, *rear]
    r = [.07, .07] + [.10] * len(front) + [0] * len(top) + [.08] * len(rear)
    return rounded(pts, r)


def _bar(a, b, z0, z1, r=.01):
    return rounded([(a, z0), (b, z0), (b, z1), (a, z1)], r)


# ---- data sheets ----
SEDAN = dict(
    spec=lambda: spec(4.72, 1.84, 1.45, 2.80, .335, .87,
        dict(nose=.70, hood=[(3.50, .80, .06), (2.9, .925, .15)], cowl=(2.08, 1.005, .07), header=(1.26, 1.385, .10), peak=(.62, 1.462, .2), rear=(-.14, 1.385, .14), deck=[(-.70, 1.115, .06), (-1.05, 1.085, .04)]),
        belt=[(-1.05, .985), (.3, .955), (2.0, .915), (3.0, .84), (3.67, .69)], waist=[(-1.05, .80), (1.2, .735), (2.9, .70), (3.67, .60)],
        nose=dict(plan=.27, prof=[(.2, .05), (.33, .0), (.60, .012), (.80, .09)], reach=.85, pow=3.4),
        tail=dict(plan=.20, prof=[(.25, .07), (.42, .0), (.70, .02), (.95, .035), (1.1, .02)], reach=.8, pow=4), r_tail=.075),
    lower=[(-1.1, .33), (-.5, .24), (.4, .235), (2.4, .235), (3.2, .23), (3.7, .27)],
    dlo=(-.60, 1.93), pillars=[(.84, .74, .042), (-.13, -.22, .022)], dlo_kw=dict(chrome=True), screen=(2.06, 1.24), rear_screen=(-.66, -.10), rear_kw=dict(r=.05),
    head=[([(.50, .615), (.86, .600), (1.24, .665), (1.29, .735), (.92, .725), (.55, .675)], [.02, .05, .03, .02, .06, .02],
           [("Drl", .007, .019), ("Turn", _bar(.98, 1.14, .665, .690))])], proj=[(.60, .645, .025), (.70, .652, .025)],
    tail=[([(.36, .80), (.80, .775), (1.20, .80), (1.20, .90), (.82, .93), (.36, .895)], [.02, .05, .04, .03, .05, .02],
           [("Tail", .007, .020), ("Turn", _bar(.80, 1.0, .81, .843)), ("Brake", _bar(.52, .78, .81, .85)), ("Reverse", _bar(.40, .50, .82, .86))])],
    grilles=[dict(poly=[(-.5, .47), (.40, .47), (.475, .62), (.44, .665), (-.5, .675)], r=[0, .05, .04, .03, 0], bars=(.030, .42, 0), rim=("Chrome", .010)),
             dict(poly=[(-.6, .275), (.58, .285), (.52, .385), (-.6, .395)], bars=(.032, .35, 0)), dict(poly=[(.66, .30), (.84, .32), (.82, .43), (.72, .42)], depth=.05)],
    top_gaps=[([(-.6, 2.16), (.70, 2.13), (.745, 2.6), (.70, 3.25), (.55, 3.475), (-.6, 3.52)], [0, .06, .2, .3, .1, 0], .70)],
    doors=[(.80, 1.95, .30, [(2.02, .55), (1.965, .90)], []), (-.02, .785, .30, [], [(-.45, .93), (-.40, .78), (-.27, .60)])],
    cap_gaps=[([(-.6, .68), (.34, .68), (.62, .74), (.64, 1.2), (-.6, 1.2)], [0, .05, .05, 0, 0], "tail")], fuel=[(-.52, .875, .08, .075)],
    handles=[(.98, .845), (.0, .865)], mirror=(1.74, 1.03, .80), wipers=(2.0, 1.0), plates=[(.74, "tail"), (.435, "nose")], exhaust=((.55, -.55), .30, .030),
    fin=-.02, cabin=(.22, (1.66, .93), [(.36, .72, .25), (-.36, .72, .25), (0, -.18, .60)]))

COMPACT = dict(
    spec=lambda: spec(4.08, 1.76, 1.47, 2.56, .315, .80,
        dict(nose=.74, hood=[(3.22, .86, .06), (2.75, .96, .12)], cowl=(2.10, 1.05, .08), header=(1.20, 1.415, .10), peak=(.60, 1.475, .2), rear=(-.35, 1.415, .14), deck=[(-.72, 1.35, .05)]),
        belt=[(-.75, 1.03), (.3, .97), (1.9, .925), (2.8, .86), (3.4, .72)], waist=[(-.75, .82), (1.2, .74), (2.6, .72), (3.4, .62)], roof_w=.635,
        nose=dict(plan=.25, prof=[(.2, .05), (.35, .0), (.62, .012), (.85, .09)], reach=.8, pow=3.2), deck_w=.63, tail_w=.62,
        tail=dict(plan=.13, prof=[(.25, .07), (.42, .0), (.72, .01), (.95, .055), (1.35, .27)], reach=.75, pow=3.2, soft=.06), r_tail=.07, taper=(.93, .95)),
    lower=[(-.8, .33), (-.4, .24), (.4, .235), (2.2, .235), (3.0, .23), (3.5, .28)],
    dlo=(-.42, 1.92), pillars=[(.78, .70, .04), (-.12, -.19, .02)], screen=(2.08, 1.20), tail_glass=([(-.7, .98), (.62, .98), (.54, 1.335), (-.7, 1.36)], [0, .06, .06, 0]),
    head=[([(.42, .69), (.82, .655), (1.10, .72), (1.13, .83), (.88, .815), (.48, .745)], [.02, .06, .04, .02, .06, .02], [("Drl", .007, .020), ("Turn", _bar(.90, 1.02, .73, .757))])],
    proj=[(.60, .715, .030)],
    tail=[([(.52, .80), (.86, .77), (1.10, .82), (1.06, .985), (.80, .945), (.56, .90)], [.03, .05, .04, .03, .05, .03],
           [("Tail", .008, .022), ("Brake", _bar(.62, .82, .81, .86)), ("Turn", _bar(.84, .96, .83, .875)), ("Reverse", _bar(.64, .78, .88, .90, .006))])],
    grilles=[dict(poly=[(-.5, .60), (.36, .605), (.42, .66), (-.5, .69)], r=[0, .02, .02, 0], bars=(.022, .4, 0)), dict(poly=[(-.6, .30), (.55, .30), (.46, .47), (-.6, .48)], r=[0, .05, .05, 0], bars=(.034, .3, 0)),
             dict(poly=[(.64, .33), (.80, .35), (.78, .47), (.70, .46)])],
    top_gaps=[([(-.6, 2.18), (.68, 2.15), (.71, 2.5), (.66, 2.98), (.50, 3.17), (-.6, 3.21)], [0, .06, .2, .25, .1, 0], .74)],
    doors=[(.74, 1.86, .30, [(1.90, .55), (1.86, .92)], []), (-.0, .725, .30, [], [(-.30, .98), (-.30, .82), (-.22, .62)])],
    cap_gaps=[([(-.6, .60), (.50, .60), (.56, .75), (.62, .96), (.66, 1.40), (-.6, 1.405)], [0, .07, .04, .04, .06, 0], "tail")], fuel=[(-.40, .91, .07, .07)],
    handles=[(.92, .855), (.0, .88)], mirror=(1.72, 1.05, .765), wipers=(2.0, 1.0), plates=[(.70, "tail"), (.54, "nose")], fin=-.25,
    cabin=(.23, (1.66, .96), [(.35, .72, .24), (-.35, .72, .24), (0, -.02, .57)]))

ESTATE = {**SEDAN, **dict(
    spec=lambda: spec(4.74, 1.84, 1.48, 2.82, .335, .86,
        dict(nose=.70, hood=[(3.50, .80, .06), (2.9, .925, .15)], cowl=(2.10, 1.005, .07), header=(1.27, 1.39, .10), peak=(.62, 1.475, .2), rear=(-.50, 1.435, .16), deck=[(-1.02, 1.375, .05)]),
        belt=[(-1.05, 1.0), (.3, .955), (2.0, .915), (3.0, .84), (3.68, .69)], waist=[(-1.05, .80), (1.2, .735), (2.9, .70), (3.68, .60)], roof_w=.625, deck_w=.62, tail_w=.61,
        nose=dict(plan=.27, prof=[(.2, .05), (.33, .0), (.60, .012), (.80, .09)], reach=.85, pow=3.4),
        tail=dict(plan=.16, prof=[(.25, .07), (.42, .0), (.74, .015), (.95, .06), (1.40, .37)], reach=.95, pow=3.6, soft=.06), r_tail=.07),
    dlo=(-.72, 1.95), pillars=[(.84, .74, .042), (-.13, -.22, .035)], screen=(2.08, 1.26), tail_glass=([(-.7, .985), (.64, .985), (.55, 1.35), (-.7, 1.37)], [0, .06, .06, 0]),
    tail=[([(.44, .80), (.80, .775), (1.24, .82), (1.22, .945), (.82, .935), (.46, .90)], [.02, .05, .04, .03, .05, .02],
           [("Tail", .007, .020), ("Turn", _bar(.84, 1.02, .82, .855)), ("Brake", _bar(.56, .82, .81, .85)), ("Reverse", _bar(.54, .72, .868, .888, .006))])],
    cap_gaps=[([(-.6, .60), (.60, .60), (.64, .78), (.66, .96), (.66, 1.42), (-.6, 1.425)], [0, .07, .04, .04, .06, 0], "tail")], fuel=[(-.55, .90, .075, .07)],
    rails=(-.60, 1.0), fin=-.45, plates=[(.70, "tail"), (.435, "nose")])}
del ESTATE["rear_screen"]

SUV = dict(
    spec=lambda: spec(4.64, 1.88, 1.68, 2.70, .365, .92,
        dict(nose=.90, hood=[(3.40, 1.03, .06), (2.85, 1.12, .12)], cowl=(2.12, 1.195, .07), header=(1.28, 1.60, .10), peak=(.62, 1.682, .2), rear=(-.45, 1.63, .16), deck=[(-.95, 1.565, .05)]),
        belt=[(-1.02, 1.185), (.3, 1.125), (2.0, 1.075), (2.9, 1.03), (3.62, .87)], waist=[(-1.02, .95), (1.2, .86), (2.7, .87), (3.62, .74)], floor=.24, roof_w=.63, deck_w=.63, tail_w=.62, arch=.06, flare=.018, tw=.235,
        nose=dict(plan=.24, prof=[(.25, .09), (.42, .01), (.70, .0), (.98, .07)], reach=.85, pow=3.8),
        tail=dict(plan=.15, prof=[(.28, .10), (.48, .0), (.86, .01), (1.12, .055), (1.6, .29)], reach=.85, pow=3.8, soft=.06), r_tail=.08, r_nose=.10, taper=(.945, .955)),
    lower=[(-1.1, .47), (-.6, .40), (.4, .375), (2.3, .375), (3.1, .38), (3.7, .42)], cladding=.05,
    dlo=(-.68, 1.97), pillars=[(.82, .72, .045), (-.10, -.19, .04)], dlo_kw=dict(rear_dark=.75, chrome=True), screen=(2.10, 1.27), tail_glass=([(-.7, 1.17), (.65, 1.17), (.56, 1.535), (-.7, 1.555)], [0, .06, .06, 0]),
    head=[([(.46, .865), (.86, .835), (1.18, .875), (1.22, .945), (.90, .945), (.50, .925)], [.02, .05, .03, .02, .06, .02], [("Drl", .007, .020), ("Turn", _bar(.98, 1.10, .885, .905))])],
    proj=[(.59, .893, .026), (.70, .892, .026)],
    tail=[([(.42, .97), (.84, .95), (1.20, .975), (1.18, 1.10), (.84, 1.09), (.42, 1.05)], [.02, .05, .04, .03, .05, .02],
           [("Tail", .008, .022), ("Brake", _bar(.54, .80, .985, 1.02)), ("Turn", _bar(.84, 1.0, .99, 1.03)), ("Reverse", _bar(.54, .74, 1.033, 1.05, .006))])],
    grilles=[dict(poly=[(-.6, .60), (.36, .60), (.44, .82), (.42, .90), (-.6, .915)], r=[0, .06, .05, .03, 0], bars=(.055, .26, "hex"), rim=("Chrome", .011)),
             dict(poly=[(-.6, .43), (.56, .43), (.50, .52), (-.6, .53)], bars=(.034, .3, 0)), dict(poly=[(.66, .47), (.84, .49), (.80, .66), (.72, .65)])],
    top_gaps=[([(-.6, 2.20), (.74, 2.17), (.78, 2.6), (.74, 3.15), (.58, 3.41), (-.6, 3.45)], [0, .06, .2, .3, .1, 0], .90)],
    doors=[(.78, 1.93, .40, [(1.98, .70), (1.95, 1.07)], []), (.0, .765, .40, [], [(-.42, 1.12), (-.40, .96), (-.30, .74)])],
    cap_gaps=[([(-.6, .70), (.60, .70), (.64, .93), (.68, 1.13), (.68, 1.60), (-.6, 1.605)], [0, .07, .04, .04, .06, 0], "tail")], fuel=[(-.55, 1.07, .075, .075)],
    handles=[(.96, .985), (.0, 1.01)], mirror=(1.76, 1.20, .83, (.120, .06, .082)), wipers=(2.04, 1.2), plates=[(.83, "tail"), (.555, "nose")], rails=(-.55, 1.0), fin=-.38,
    exhaust=((.60, -.60), .40, .034), cabin=(.38, (1.66, 1.12), [(.37, .70, .255), (-.37, .70, .255), (0, -.12, .62)]))

KEI = dict(
    spec=lambda: spec(3.395, 1.475, 1.78, 2.52, .285, .46,
        dict(nose=.83, hood=[(2.86, .97, .05), (2.62, 1.03, .06)], cowl=(2.36, 1.08, .06), header=(1.70, 1.665, .09), peak=(.90, 1.782, .3), rear=(-.05, 1.765, .2), deck=[(-.39, 1.735, .05)]),
        belt=[(-.4, 1.04), (.3, 1.02), (2.0, .985), (2.6, .95), (2.98, .82)], waist=[(-.4, .84), (1.2, .80), (2.4, .79), (2.98, .70)], floor=.18, roof_w=.80, belt_w=.685, sill_w=.69, deck_w=.80, tail_w=.79, arch=.045, flare=.006, tw=.155, crown=.045,
        nose=dict(plan=.16, prof=[(.2, .03), (.35, .0), (.70, .01), (.95, .06)], reach=.45, pow=4), a_shift=.20, hood_w=.80,
        tail=dict(plan=.07, prof=[(.25, .03), (.42, .0), (.95, .005), (1.7, .075)], reach=.35, pow=5, soft=.08), r_tail=.055, r_nose=.08, taper=(.97, .95), bulge=.008, tuck=.018, arch_in=.24),
    lower=[(-.5, .28), (.4, .235), (2.2, .235), (3.1, .27)],
    dlo=(-.27, 2.26), pillars=[(1.92, 1.72, .022), (1.02, .98, .045), (.12, .10, .04)], dlo_kw=dict(rear_dark=1.0, r=.06), screen=(2.35, 1.69), tail_glass=([(-.7, 1.06), (.60, 1.06), (.565, 1.62), (-.7, 1.635)], [0, .07, .07, 0]),
    head=[([(.38, .72), (.60, .69), (.82, .74), (.84, .91), (.62, .90), (.42, .855)], [.05, .06, .05, .03, .06, .05], [("Drl", .008, .021), ("Turn", _bar(.66, .74, .76, .80))])], proj=[(.52, .79, .036)],
    tail=[([(.585, .74), (.74, .74), (.76, 1.12), (.70, 1.18), (.60, 1.12)], [.03, .03, .03, .03, .03],
           [("Tail", .009, .022), ("Brake", _bar(.625, .705, .99, 1.09)), ("Turn", _bar(.625, .705, .88, .97)), ("Reverse", _bar(.625, .705, .79, .86))])],
    grilles=[dict(poly=[(-.5, .72), (.32, .72), (.32, .755), (-.5, .755)], r=.012, bars=None), dict(poly=[(-.5, .32), (.48, .32), (.42, .47), (-.5, .47)], r=[0, .05, .05, 0], bars=(.034, .3, 0))],
    top_gaps=[([(-.5, 2.44), (.60, 2.42), (.62, 2.6), (.56, 2.80), (-.5, 2.86)], [0, .05, .1, .15, 0], .88)],
    doors=[(1.02, 2.10, .27, [(2.12, .60), (2.10, .98)], []), (.24, 1.005, .27, [], [])],
    cap_gaps=[([(-.6, .52), (.575, .52), (.585, 1.18), (.60, 1.70), (-.6, 1.705)], [0, .05, 0, .06, 0], "tail"), ([(-.6, .69), (.36, .69), (.36, 1.2), (-.6, 1.2)], 0, "nose")],
    handles=[(1.14, .93), (.90, .93)], mirror=(2.02, 1.10, .675, (.095, .05, .088)), wipers=(2.28, 1.1, .46), plates=[(.80, "tail", .165, .0825), (.56, "nose", .165, .0825)],
    lhd=False, cabin=(.36, (1.98, 1.06), [(.31, 1.12, .22), (-.31, 1.12, .22), (0, .30, .50)]))


def _tall_black(sh):
    m = sh.mesh
    if sh.lod < 2:
        m.paint(side_field(rounded([(-.55, .60), (2.2, .60), (2.2, .625), (-.55, .625)], .01), .4), "Chrome", only=("Paint",))


TAXI_TALL = dict(   # tall wagon cab in the general proportions of modern urban taxis
    spec=lambda: spec(4.40, 1.695, 1.75, 2.75, .315, .82,
        dict(nose=.80, hood=[(3.36, .94, .06), (2.95, 1.03, .10)], cowl=(2.42, 1.10, .07), header=(1.66, 1.63, .10), peak=(.75, 1.752, .3), rear=(-.30, 1.72, .2), deck=[(-.80, 1.66, .05)]),
        belt=[(-.83, 1.06), (.3, 1.02), (2.2, .985), (3.0, .94), (3.58, .79)], waist=[(-.83, .86), (1.2, .80), (2.7, .79), (3.58, .68)], floor=.19, roof_w=.72, belt_w=.775, deck_w=.72, tail_w=.71, tw=.185, crown=.05,
        nose=dict(plan=.20, prof=[(.2, .05), (.35, .0), (.66, .01), (.90, .08)], reach=.75, pow=3.6),
        tail=dict(plan=.10, prof=[(.25, .06), (.42, .0), (.80, .005), (1.05, .04), (1.7, .20)], reach=.7, pow=4, soft=.07), r_tail=.07, bulge=.012),
    lower=[(-.9, .32), (.4, .235), (2.4, .235), (3.6, .28)],
    dlo=(-.50, 2.28), pillars=[(1.86, 1.68, .02), (1.04, .98, .045), (-.05, -.09, .04)], dlo_kw=dict(chrome=True), screen=(2.40, 1.65), tail_glass=([(-.7, 1.05), (.63, 1.05), (.57, 1.58), (-.7, 1.60)], [0, .06, .06, 0]),
    head=[([(.44, .74), (.74, .71), (1.04, .77), (1.06, .87), (.78, .865), (.48, .82)], [.03, .05, .04, .02, .06, .03], [("Drl", .007, .020), ("Turn", _bar(.84, .95, .79, .82))])], proj=[(.58, .775, .032)],
    tail=[([(.62, .78), (.86, .78), (.98, .82), (.95, 1.18), (.80, 1.20), (.66, 1.10)], .03,
           [("Tail", .008, .022), ("Brake", _bar(.70, .84, 1.00, 1.09)), ("Turn", _bar(.70, .84, .90, .97)), ("Reverse", _bar(.70, .84, .82, .87))])],
    grilles=[dict(poly=[(-.6, .56), (.40, .56), (.44, .69), (.42, .75), (-.6, .76)], r=[0, .03, .03, .02, 0], bars=(.028, .40, 0), bar_mat="Chrome", rim=("Chrome", .010)), dict(poly=[(-.6, .30), (.56, .30), (.50, .41), (-.6, .42)], bars=(.034, .3, 0))],
    top_gaps=[([(-.6, 2.50), (.66, 2.47), (.68, 2.8), (.62, 3.20), (-.6, 3.38)], [0, .06, .2, .2, 0], .86)],
    doors=[(1.06, 2.16, .29, [(2.20, .60), (2.17, .98)], []), (.12, 1.045, .29, [], [])],
    cap_gaps=[([(-.6, .56), (.60, .56), (.62, .76), (.64, 1.12), (.62, 1.66), (-.6, 1.665)], [0, .06, .03, .03, .06, 0], "tail")], fuel=[(-.42, .93, .07, .07)],
    handles=[(1.20, .92), (.94, .92)], mirror=(2.08, 1.11, .755), wipers=(2.34, 1.1), plates=[(.72, "tail", .165, .0825), (.485, "nose", .165, .0825)],
    lhd=False, cabin=(.36, (1.98, 1.06), [(.34, 1.10, .24), (-.34, 1.10, .24), (0, .05, .56)]), sign=(1.05,), extra=[_tall_black])


def _cream_roof(sh):
    m = sh.mesh
    e = sh.iso(12.9, sh.y0 + .15, 1.95, 40)
    z = Guide(e[:, [1, 2]][::1], .03)
    if sh.lod < 2:
        m.paint(lambda P: np.where((P[:, 1] > 1.9) | (P[:, 1] < -.62), .3, z(P[:, 1]) - .012 - P[:, 2]), "Accent", only=("Paint",))
    else:
        c = m.centres()
        m.M[(c[:, 2] > 1.3) & (m.M == "Paint")] = "Accent"


VAN = dict(
    spec=lambda: spec(5.95, 2.05, 2.52, 3.68, .355, 1.02,
        dict(nose=1.02, hood=[(4.45, 1.20, .07), (4.15, 1.30, .08)], cowl=(3.82, 1.42, .08), header=(2.92, 2.31, .14), peak=(2.2, 2.50, .2), rear=(-.6, 2.52, .2), deck=[(-1.2, 2.50, .05)]),
        belt=[(-1.25, 1.20), (2.4, 1.20), (3.6, 1.20), (4.2, 1.14), (4.72, .97)], waist=[(-1.25, .92), (2, .92), (3.7, .92), (4.72, .80)], floor=.24, roof_w=.80, belt_w=.965, sill_w=.98, deck_w=.80, tail_w=.79, hood_w=.78, arch=.06, flare=.012, tw=.225, crown=.05,
        nose=dict(plan=.22, prof=[(.25, .06), (.45, .0), (.85, .02), (1.2, .12)], reach=.85, pow=3.6), a_shift=.25,
        tail=dict(plan=.05, prof=[(.3, .02), (.5, .0), (1.2, .0), (2.5, .06)], reach=.3, pow=6, soft=.1), r_tail=.05, r_nose=.12, taper=(.985, .95), bulge=.012, tuck=.02),
    lower=[(-1.35, .46), (-.6, .42), (3.0, .42), (4.2, .50), (4.8, .56)], cladding=.045,
    dlo=(2.42, 3.62), pillars=[(3.30, 3.02, .018)], screen=(3.80, 2.91), tail_glass=([(.08, 1.42), (.70, 1.42), (.66, 2.02), (.08, 2.02)], .05), tail_tint="GlassDark",
    head=[([(.58, .93), (.90, .90), (1.24, 1.00), (1.28, 1.17), (1.00, 1.15), (.66, 1.04)], [.03, .05, .05, .03, .06, .03], [("Drl", .009, .025), ("Turn", _bar(1.02, 1.16, 1.04, 1.075))])], proj=[(.76, .975, .040)],
    tail=[([(.90, .92), (1.04, .92), (1.05, 1.52), (.90, 1.52)], .03, [("Tail", .010, .025), ("Brake", _bar(.935, 1.015, 1.32, 1.47)), ("Turn", _bar(.935, 1.015, 1.14, 1.29)), ("Reverse", _bar(.935, 1.015, .97, 1.10))])],
    grilles=[dict(poly=[(-.7, .72), (.52, .72), (.58, .88), (-.7, .94)], r=[0, .04, .03, 0], bars=(.045, .35, 0)), dict(poly=[(-.7, .42), (.62, .42), (.58, .52), (-.7, .52)], bars=(.034, .3, 0))],
    top_gaps=[([(-.7, 3.90), (.80, 3.86), (.84, 4.1), (.74, 4.42), (-.7, 4.56)], [0, .06, .1, .15, 0], 1.02)],
    doors=[(2.36, 3.42, .52, [(3.50, .80), (3.47, 1.20)], [])],
    cap_gaps=[([(-.7, .50), (.895, .50), (.895, 1.6), (.80, 2.42), (-.7, 2.43)], [0, .04, 0, .06, 0], "tail"), ([(-.01, .3), (-.0025, .3), (-.0025, 2.6), (-.01, 2.6)], 0, "tail")],
    handles=[(2.52, 1.10)], handle_mat="Trim", mirror=(3.30, 1.42, .965, (.105, .065, .165)), mirror_mat="Trim", wipers=(3.72, 1.4, .7), plates=[(.63, "tail"), (.60, "nose")],
    cabin=(.70, (3.30, 1.32), [(.48, 2.72, .25), (-.48, 2.72, .25)]))


def _van_side(sh):
    m = sh.mesh
    if sh.lod == 0:
        # sliding door on the right, its rail, and a pressed panel swage on the load bay
        m.groove(side_field(rounded([(1.02, .52), (2.32, .52), (2.32, 2.28), (1.02, 2.28)], .10), .4, side=1), only=("Paint", "Trim"))
        m.groove(side_field(rounded([(-1.12, 1.235), (1.0, 1.235), (1.0, 1.262), (-1.12, 1.262)], .01), .4, side=1), .003, .012, only=("Paint",))
        for a, b in ((-1.02, -.02), (.08, .96), (1.12, 2.24)):
            m.groove(side_field(rounded([(a, 1.36), (b, 1.36), (b, 2.14), (a, 2.14)], .09), .4), .006, .004, mat="Paint", only=("Paint",))
    if sh.lod < 2:
        m.paint(side_field(rounded([(-1.0, .78), (3.05, .78), (3.05, .86), (-1.0, .86)], .03), .4), "Trim", only=("Paint",))


VAN["extra"] = [_van_side]


# Generic exotic silhouettes. STAND-INS: not based on, nor to be presented as, any real model.
def _exo_spec_mid():
    s = spec(4.56, 1.97, 1.17, 2.65, .345, .98,
        dict(nose=.52, hood=[(3.25, .66, .10), (2.75, .79, .12)], cowl=(2.12, .86, .10), header=(1.16, 1.125, .14), peak=(.72, 1.172, .2), rear=(.10, 1.11, .18), deck=[(-.55, .935, .15), (-.92, .905, .04)]),
        belt=[(-.95, .84), (-.1, .86), (.6, .78), (1.8, .74), (2.7, .715), (3.65, .50)], waist=[(-.95, .68), (.1, .66), (1.4, .55), (2.7, .60), (3.65, .42)],
        floor=.11, roof_w=.545, belt_w=.84, hood_w=.62, deck_w=.62, tail_w=.62, a_shift=.30, c_shift=.05, crown=.035, tw=.28, arch=.035, flare=.020, taper=(.955, .93),
        nose=dict(plan=.42, prof=[(.10, .0), (.22, .01), (.50, .10), (.60, .16)], reach=1.05, pow=2.6), tail=dict(plan=.18, prof=[(.12, .14), (.40, .05), (.70, .0), (.92, .03)], reach=.7, pow=3.5),
        r_tail=.05, r_nose=.08, tuck=.075, bulge=.012, flare_w=.13)
    s["ws"] = [(-.93, .955, .2), (0, .985, .3), (1.25, .93, .3), (2.65, .965, .3), (3.63, .90, .25)]
    s["wheel"] = dict(rim=.255, style="twin", deep=.02)
    return s


def _exo_mid_extra(sh):
    m = sh.mesh
    if sh.lod == 2:
        return
    # side intake ahead of the rear wheel
    f = side_field(rounded([(.42, .42), (.98, .50), (.66, .70), (.44, .74)], [.05, .10, .06, .05]), .5)
    k = m.cut(f)
    m.M[k] = "Trim"
    m.recess(k, lambda V, N: np.stack([-np.sign(V[:, 0]) * .085 * smoothstep(1.0, .55, V[:, 1]), 0 * V[:, 0], 0 * V[:, 0]], 1), "Paint")
    # engine cover louvres
    if sh.lod == 0:
        for i in range(5):
            y = -.10 - i * .105
            f = top_field(rounded([(-.5, y), (.36 - .02 * i, y - .015), (.36 - .02 * i, y - .045), (-.5, y - .03)], [0, .015, .015, 0]), .80)
            k = m.cut(f)
            m.M[k] = "Trim"
            m.recess(k, (0, 0, -.022), "Trim")
    _diffuser(sh, .13, .30)


def _diffuser(sh, z0, z1, n=5, w=.62):
    m = sh.mesh
    f = front_field(rounded([(-.8, z0), (w, z0), (w * .92, z1), (-.8, z1)], .03), ymax=sh.y0 + .4)
    k = m.cut(f)
    m.M[k] = "Trim"
    m.recess(k, (0, .10, 0), "Trim")
    if sh.lod == 0:
        p, _ = surf_point(sh, 0, z0 + .03, "tail")
        for i in range(n):
            x = (i - (n - 1) / 2) * 2 * w * .84 / (n - 1)
            m.add(blob((x, p[1] + .13, (z0 + z1) / 2 - .01), (.006, .16, (z1 - z0) * .52), "Trim", 6, (12, 20), e2=4))


EXOTIC_MID = dict(
    spec=_exo_spec_mid, lower=[(-1.1, .26), (-.5, .17), (.5, .20), (2.0, .19), (3.0, .13), (3.7, .13)],
    dlo=(.18, 1.88), pillars=[], dlo_kw=dict(r=.07), screen=(2.14, 1.15), rear_screen=(-.32, .10), rear_kw=dict(r=.05),
    head=[([(.74, .47), (1.04, .50), (1.42, .635), (1.44, .69), (1.12, .625), (.80, .52)], [.02, .08, .05, .02, .08, .02], [("Drl", .006, .016), ("Turn", _bar(1.20, 1.34, .60, .615, .006))])], head_depth=.035, proj=[],
    tail=[([(.40, .735), (.86, .72), (1.10, .735), (1.10, .79), (.86, .785), (.40, .775)], .015, [("Tail", .005, .013), ("Brake", _bar(.48, .72, .745, .765, .006)), ("Turn", _bar(.76, .92, .742, .766, .006))])],
    grilles=[dict(poly=[(-.6, .15), (.40, .15), (.34, .25), (-.6, .26)], r=[0, .04, .04, 0], bars=(.03, .25, 0)), dict(poly=[(.50, .15), (.86, .18), (.80, .33), (.56, .30)], r=.04, depth=.09),
             dict(poly=[(-.6, .50), (.60, .50), (.66, .68), (-.6, .69)], r=[0, .04, .04, 0], end="tail", bars=(.05, .22, "hex"), depth=.06)],
    top_gaps=[([(-.6, 2.24), (.60, 2.22), (.66, 2.55), (.56, 3.05), (.36, 3.24), (-.6, 3.28)], [0, .1, .2, .3, .1, 0], .55), ([(-.6, .06), (.56, .04), (.64, -.35), (.60, -.78), (-.6, -.80)], [0, .1, .2, .1, 0], .78)],
    doors=[(.66, 1.98, .25, [(2.02, .46), (1.90, .74)], [])], handles=[], mirror=(1.60, .90, .83, (.105, .06, .055)), wipers=(2.06, .88, .5), plates=[(.41, "tail")],
    exhaust=((.17, -.17), .44, .045), cabin=(.02, (1.72, .70), [(.36, .82, .25), (-.36, .82, .25)]), extra=[_exo_mid_extra])


def _exo_spec_gt():
    s = spec(4.70, 1.95, 1.27, 2.70, .350, .88,
        dict(nose=.62, hood=[(3.30, .78, .10), (2.6, .915, .2)], cowl=(1.62, .965, .08), header=(.80, 1.225, .12), peak=(.32, 1.272, .2), rear=(-.25, 1.195, .18), deck=[(-.80, 1.00, .10), (-1.10, .985, .04)]),
        belt=[(-1.12, .90), (-.1, .90), (.6, .85), (1.7, .83), (2.7, .80), (3.58, .61)], waist=[(-1.12, .74), (0, .72), (1.3, .62), (2.7, .67), (3.58, .50)],
        floor=.13, roof_w=.56, belt_w=.83, hood_w=.66, deck_w=.62, tail_w=.62, crown=.04, tw=.275, arch=.038, flare=.018, taper=(.95, .94), a_shift=.24,
        nose=dict(plan=.33, prof=[(.12, .03), (.28, .0), (.55, .03), (.72, .12)], reach=.95, pow=3), tail=dict(plan=.20, prof=[(.15, .13), (.45, .03), (.78, .0), (1.0, .03)], reach=.75, pow=3.5),
        r_tail=.05, r_nose=.09, tuck=.065, flare_w=.13)
    s["ws"] = [(-1.12, .93, .2), (0, .975, .3), (1.35, .925, .3), (2.70, .96, .3), (3.58, .90, .25)]
    s["wheel"] = dict(rim=.255, style="multi", deep=.015)
    return s


def _exo_gt_extra(sh):
    m = sh.mesh
    if sh.lod == 2:
        return
    k = m.cut(side_field(rounded([(2.02, .50), (2.24, .47), (2.20, .70), (2.08, .74)], .03), .5))
    m.M[k] = "Trim"
    m.recess(k, lambda V, N: np.stack([-np.sign(V[:, 0]) * .05, 0 * V[:, 0], 0 * V[:, 0]], 1), "Trim")
    _diffuser(sh, .15, .33)


EXOTIC_GT = dict(
    spec=_exo_spec_gt, lower=[(-1.2, .30), (-.5, .19), (.5, .19), (2.0, .19), (3.0, .16), (3.7, .17)],
    dlo=(-.30, 1.46), pillars=[], dlo_kw=dict(r=.06), screen=(1.62, .79), rear_screen=(-.74, -.22), rear_kw=dict(r=.05),
    head=[([(.62, .60), (.90, .585), (1.32, .70), (1.34, .765), (1.00, .72), (.66, .655)], [.02, .07, .05, .02, .08, .02], [("Drl", .006, .017), ("Turn", _bar(1.12, 1.24, .683, .70, .006))])], proj=[(.73, .632, .023)],
    tail=[([(.44, .80), (.86, .785), (1.12, .80), (1.10, .87), (.86, .87), (.44, .845)], .02, [("Tail", .006, .015), ("Brake", _bar(.52, .74, .815, .835, .006)), ("Turn", _bar(.78, .94, .815, .842, .006))])],
    grilles=[dict(poly=[(-.6, .27), (.42, .27), (.52, .42), (.40, .54), (-.6, .57)], r=[0, .06, .08, .08, 0], bars=(.045, .24, "hex"), depth=.07), dict(poly=[(.64, .20), (.86, .23), (.82, .36), (.70, .35)], r=.03, depth=.07)],
    top_gaps=[([(-.6, 1.74), (.66, 1.70), (.70, 2.3), (.64, 3.05), (.42, 3.33), (-.6, 3.38)], [0, .08, .2, .3, .1, 0], .66)],
    doors=[(.12, 1.48, .27, [(1.56, .52), (1.48, .83)], [])], handles=[(.28, .775)], mirror=(1.22, 1.00, .80, (.105, .055, .058)), wipers=(1.55, .98, .5), plates=[(.62, "tail")],
    cap_gaps=[([(-.6, .73), (.46, .73), (.58, .82), (.60, 1.1), (-.6, 1.1)], [0, .05, .05, 0, 0], "tail")],
    exhaust=((.56, .46, -.46, -.56), .30, .042), cabin=(.08, (1.26, .78), [(.36, .34, .25), (-.36, .34, .25)]), extra=[_exo_gt_extra])

SHEETS = {
    "sedan": SEDAN, "compact": COMPACT, "estate": ESTATE, "suv": SUV, "kei": KEI, "van": VAN, "exotic_mid": EXOTIC_MID, "exotic_gt": EXOTIC_GT,
    "taxi_yellow": {**SEDAN, "sign": (.72,)}, "taxi_white": {**ESTATE, "sign": (.62,)}, "taxi_cream": {**SEDAN, "sign": (.72,), "livery": _cream_roof}, "taxi_black": TAXI_TALL}
for k_ in ("taxi_yellow", "taxi_cream"):
    SHEETS[k_].pop("fin", None)
CARS = {k: (lambda lod=0, c=c: car(c, lod)) for k, c in SHEETS.items()}
