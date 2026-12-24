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
            a = np.linspace(-.12 * np.pi, 1.12 * np.pi, {0: 36, 1: 16, 2: 8}[sh.lod])
            for sg in (1, -1):
                xo = W - .055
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
        i = np.argmin((V[:, 0] - x) ** 2 + (V[:, 1] - y) ** 2)
        return V[i] + N[i] * .012
    for x0, x1 in ((half * .95, -.02), (.02, -half * .90)):
        pts = [on(x0 + (x1 - x0) * t, ybase + .02 - .07 * t) for t in np.linspace(0, 1, 7)]
        m.add(tube(pts, .0055, "Trim", 6, k=14))
        m.add(tube([on(x1 * .25 + x0 * .75 - .1, ybase + .07) , pts[3] + [0, 0, .008]], .008, "Trim", 6))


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
            m.add(blob((x + hx, y - .24, floor + .98), (.125, .045, .085), cloth, 3, q, e2=2.6))
    d = -1 if lhd else 1
    if seats:
        sx = d * abs(seats[0][0])
        c = np.array([sx, dash[0] - .33, dash[1] + .0])
        ring = [(c + [.18 * np.cos(a), -.18 * np.sin(a) * .42 * -1 * -1, .18 * np.sin(a) * .9]) for a in np.linspace(0, 6.283, 28, endpoint=False)]
        m.add(tube(ring, .014, "Trim", 8, closed=True))
        m.add(blob(c, (.17, .02, .03), "Trim", 2.6, q))
        if driver:
            m.add(occupant((sx, seats[0][1], floor + .33), sh.lod, hands=c))
    sh.mesh.add(m)


def occupant(hip, lod=0, hands=None, cloth="Cloth"):
    """Seated background figure, softly modelled; reads as a person through glass, not a hero character."""
    q, n = ((16, 22), 12) if lod == 0 else ((8, 10), 7)
    h = np.asarray(hip, float)
    m = Mesh()
    m.add(tube([h + [0, .02, .02], h + [0, -.03, .20], h + [0, -.09, .40], h + [0, -.09, .50]], [.155, .150, .165, .09], cloth, n + 6, k=12, flat=1.18))
    m.add(tube([h + [0, -.085, .50], h + [0, -.07, .60]], .052, "Skin", n))
    m.add(blob(h + [0, -.045, .70], (.076, .094, .115), "Skin", 2.1, q))
    m.add(blob(h + [0, -.062, .725], (.084, .097, .108), "Hair", 2.1, q))
    for s in (1, -1):
        sh_ = h + [s * .19, -.07, .44]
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


SEDAN = lambda **k: {**spec(4.72, 1.84, 1.45, 2.80, .335, .87,
    dict(nose=.70, hood=[(3.50, .80, .06), (2.9, .925, .15)], cowl=(2.08, 1.005, .07), header=(1.26, 1.385, .10), peak=(.62, 1.452, .2), rear=(-.14, 1.375, .14), deck=[(-.70, 1.115, .06), (-1.05, 1.085, .04)]),
    belt=[(-1.05, .985), (.3, .955), (2.0, .915), (3.0, .84), (3.67, .69)], waist=[(-1.05, .80), (1.2, .735), (2.9, .70), (3.67, .60)],
    nose=dict(plan=.27, prof=[(.2, .05), (.33, .0), (.60, .012), (.80, .09)], reach=.85, pow=3.4),
    tail=dict(plan=.20, prof=[(.25, .07), (.42, .0), (.70, .02), (.95, .035), (1.1, .02)], reach=.8, pow=4), r_tail=.075), **k}


def _common(sh, ladder=True):
    arches(sh)


def _front_axis(sh):
    return sh.y1


def build_sedan(lod=0, taxi=None):
    s = SEDAN()
    sh = Shell(s, lod)
    m = sh.mesh
    finish_lower(sh, [(-1.1, .33), (-.5, .24), (.4, .235), (2.4, .235), (3.2, .23), (3.7, .27)])
    side_glass(sh, -.60, 1.93, [(.84, .74, .042), (-.13, -.22, .022)], chrome=True)
    screen(sh, 2.06, 1.24)
    screen(sh, -.66, -.10, rear=True, r=.05)
    lamp(sh, rounded([(.50, .615), (.86, .600), (1.24, .665), (1.29, .735), (.92, .725), (.55, .675)], [.02, .05, .03, .02, .06, .02]), "nose",
         [("Drl", .006, .017)])
    for x, z in ((.60, .645), (.70, .652)):
        projector(sh, x, z, .026)
    lamp(sh, rounded([(.36, .80), (.80, .775), (1.20, .80), (1.20, .90), (.82, .93), (.36, .895)], [.02, .05, .04, .03, .05, .02]), "tail",
         [("Tail", .007, .020), ("Turn", rounded([(.80, .81), (1.0, .81), (1.0, .845), (.80, .845)], .01)), ("Brake", rounded([(.52, .815), (.78, .81), (.78, .85), (.52, .855)], .01)),
          ("Reverse", rounded([(.40, .82), (.50, .82), (.50, .86), (.40, .86)], .01))], lens="LensRed", depth=.035)
    grille(sh, rounded([(-.5, .47), (.40, .47), (.475, .62), (.44, .665), (-.5, .675)], [0, .05, .04, .03, 0]), bars=(.030, .42, 0), bar_mat="Trim", rim=("Chrome", .010))
    grille(sh, rounded([(-.6, .275), (.58, .285), (.52, .385), (-.6, .395)], .03), bars=(.032, .35, 0))
    grille(sh, rounded([(.66, .30), (.84, .32), (.82, .43), (.72, .42)], .03), bars=None, depth=.05)
    if lod == 0:
        m.groove(top_field(rounded([(-.6, 2.16), (.70, 2.13), (.745, 2.6), (.70, 3.25), (.55, 3.475), (-.6, 3.52)], [0, .06, .2, .3, .1, 0], 10), .70), only=("Paint",))
        up = sh.iso(12.75, -.45, 1.88, 40)[:, 1:]
        door1 = np.vstack([[(.80, .30), (1.95, .30), (2.02, .55), (1.965, .90)], [q for q in up[::-1] if .82 < q[0] < 1.85]])
        m.groove(side_field(rounded(door1, [.05, .08, .1, .03] + [0] * (len(door1) - 5) + [.02]), .3), only=("Paint",))
        door2 = np.vstack([[(-.02, .30), (.785, .30)], [q for q in up[::-1] if -.42 < q[0] < .805], [(-.45, .93), (-.40, .78), (-.26, .60)]])
        m.groove(side_field(rounded(door2, [.10, .05] + [0] * (len(door2) - 5) + [.02, .05, .1]), .3), only=("Paint",))
        m.groove(front_field(rounded([(-.6, .68), (.34, .68), (.62, .74), (.64, 1.2), (-.6, 1.2)], [0, .05, .05, 0, 0]), ymax=-.72), only=("Paint", "LensRed"))
        m.groove(side_field(rounded([(-.60, .80), (-.44, .80), (-.44, .95), (-.60, .95)], .035), .3, side=1), .0015, .004, only=("Paint",))
        # bumper seams from arch to lamp
        for yy, zz in ((-.62, .70), (3.36, .60)):
            e = 1 if yy > 1 else -1
            m.groove(side_field(rounded([(yy, zz), (yy + e * 1.2, zz + .01), (yy + e * 1.2, zz + .8), (yy, zz + .8)], .03), .55), .0018, .004, only=("Paint",)) if False else None
    arches(sh)
    handles(sh, [(.98, .845), (.0, .865)])
    mirror(sh, 1.74, 1.03, .80)
    wipers(sh, 2.0, 1.0)
    plate(sh, .74, "tail")
    plate(sh, .435, "nose")
    exhausts(sh, (.55, -.55), .285)
    if not taxi:
        fin(sh, -.02)
    cabin(sh, .30, (1.66, .93), [(.36, .72, .25), (-.36, .72, .25), (0, -.18, .62)])
    if taxi:
        taxi_sign(sh, .75)
    return sh


CARS = {"sedan": build_sedan}
