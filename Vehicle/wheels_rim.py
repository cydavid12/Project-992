"""Forged centre-lock wheel: 7 forked spokes (14 tips), star centre, stepped rim (w02).

Outline knots were traced from a 7-fold averaged photo of the front wheel; unit = lip radius.
Local frame: +X outboard, x=0 at the lip face. One 1/7 sector is meshed and repeated.
"""
import numpy as np
import wheels_sdf as S

NS = 7
BETA = np.pi / NS
MM = 1e-3
NUT_R = .0490        # nut plate radius
RING_R = .0546       # raised hub ring

SPEC = {
    'F': dict(R=.2735, x_in=-.232,
              F=([0, .16, .205, .235, .30, .40, .55, .80, .95, 1.0],
                 [-44, -44, -43, -43, -33, -22.5, -12, -3.5, 0, 0]),
              B=([0, .28, .40, .52, .62, .90, 1.0], [-84, -82, -62, -53, -50, -52, -52]),
              ring=-39.5, barrel_drop=.795),
    'R': dict(R=.2870, x_in=-.318,
              F=([0, .16, .205, .235, .30, .40, .55, .80, .95, 1.0],
                 [-70, -70, -69, -68.5, -55, -38.5, -21.5, -6.5, 0, 0]),
              B=([0, .28, .40, .52, .62, .90, 1.0], [-112, -110, -84, -68, -62, -60, -60]),
              ring=-65.0, barrel_drop=.80),
}

_WIN = [(1.12, .3315), (.95, .2465), (.90, .2215), (.85, .1965), (.80, .1715), (.75, .1470), (.70, .1230),
        (.65, .0985), (.60, .0755), (.56, .0585), (.53, .0465), (.505, .0385), (.48, .0350), (.455, .0355),
        (.43, .0445), (.40, .0595), (.37, .0760), (.345, .0905), (.325, .1040), (.308, .1200), (.2935, .1413)]
_FORK = [(1.12, .3035), (.95, .2215), (.90, .1965), (.85, .1712), (.80, .1450), (.75, .1175), (.70, .0900),
         (.65, .0630), (.62, .0470), (.595, .0345), (.575, .0245), (.561, .0140), (.5545, .0050)]
_TEAR = [(.3975, .0040), (.391, .0125), (.375, .0190), (.35, .0275), (.32, .0400), (.29, .0540), (.265, .0645),
         (.245, .0685), (.228, .0655), (.216, .0540), (.210, .0350), (.2075, .0120)]


def _sym(half):
    h = np.asarray(half, float)
    return np.concatenate([h, (h * [1, -1])[::-1]])


def _window_poly():
    """Reflect the half window about the ray at angle BETA."""
    h = np.asarray(_WIN, float)
    c, s = np.cos(2 * BETA), np.sin(2 * BETA)
    m = np.stack([h[:, 0] * c + h[:, 1] * s, h[:, 0] * s - h[:, 1] * c], 1)[::-1]
    return S.smooth_closed(np.concatenate([h, m]), 2)


WIN = _window_poly()
FORK = S.smooth_closed(_sym(_FORK), 2)
TEAR = S.smooth_closed(_sym(_TEAR), 2)


def rim_inner(sp):
    """Visible inner contour (x, r) from the lip inwards."""
    R, m = sp['R'], MM
    return [(-6.0 * m, .968 * R), (-7.0 * m, .953 * R), (-12.5 * m, .927 * R), (-16.5 * m, .9155 * R),
            (-31 * m, .9105 * R), (-38 * m, .898 * R), (-100 * m, .852 * R)]


def make_sdf(key):
    sp = SPEC[key]
    R = sp['R']
    F = S.pchip(np.array(sp['F'][0]) * R, np.array(sp['F'][1]) * MM)
    B = S.pchip(np.array(sp['B'][0]) * R, np.array(sp['B'][1]) * MM)
    inner = rim_inner(sp)
    poly = S.rounded(inner, [0, 1.8 * MM, 3 * MM, 3 * MM, 5 * MM, 9 * MM, 0], 4)
    poly = np.concatenate([poly, [(-.100, .88 * R + .012), (-.030, R - .016), (-.0135, R - .0145), (-.0095, R - .0012),
                                  (-.004, R - .0012)]])

    def f(p):
        x, y, z = p
        r = np.sqrt(y * y + z * z)
        ph = np.arctan2(z, y)
        ph = np.abs(ph - 2 * BETA * np.round(ph / (2 * BETA)))
        u, v = r * np.cos(ph) / R, r * np.sin(ph) / R
        dw, dv, dt = (S.poly_sdf(q, u, v) * R for q in (WIN, FORK, TEAR))
        lip = r - .955 * R
        W, V = S.rmax(dw, lip, 5.5 * MM), S.rmax(dv, lip, 5.5 * MM)
        fr, bk, t = F(r), B(r), r / R
        dep = np.maximum(fr - x, 0)
        # upper layer: thin machined face
        s1 = np.maximum(np.maximum(-W, -V), -dt)
        s1 = np.maximum(s1, r - R)
        top = S.rmax(s1 - .035 * dep, x - fr, 1.5 * MM)
        # lower layer: flange that sweeps out from the star and dies into the spokes
        off = (1.5 + 6.3 * (1 - S.sstep(.50, .70, t))) * MM
        off = off * (1 - .55 * S.sstep(.40, .33, t) * 0)
        s2 = np.maximum(np.maximum(-(W + off), -(V + 1.2 * MM)), -(dt + .8 * MM)) - .06 * dep
        s2 = np.maximum(s2, r - .94 * R)
        step = (13.5 - 1.5 * S.sstep(.5, .8, t)) * MM
        low = S.rmax(s2, x - fr + step, 3.0 * MM)
        spk = S.rmin(top, low, 2.5 * MM)
        # cone that closes the pockets towards the hub flange
        cone = S.rmax((r - .2055 * R - .95 * np.maximum(dep - 9 * MM, 0)) * .72, x - fr, 3 * MM)
        spk = S.rmin(spk, cone, 3 * MM)
        spk = S.rmax(spk, bk - x, 4 * MM)
        spk = S.rmax(spk, (-.012 - .55 * (R - r)) * 0 + (bk - x), 4 * MM)
        rm = S.poly_sdf(poly, x, r) if np.ndim(x) == 1 else _poly_grid(poly, x, r)
        d = S.rmin(spk, rm, 3.0 * MM)
        # raised hub ring with nut bore
        ring = S.rmax(r - RING_R, x - sp['ring'] * MM, 1.3 * MM)
        d = S.rmin(d, S.rmax(ring, bk - x, 2 * MM), 3.0 * MM)
        bore = S.rmax(r - NUT_R - .0004, sp['ring'] * MM - 7 * MM - x, .5 * MM)
        return S.rmax(d, -bore, .7 * MM)
    return f


def _poly_grid(poly, x, r):
    """(x, r) polygon distance on a broadcast grid via a dense lookup table."""
    gx = np.arange(-.125, .0055, .0004)
    gr = np.arange(0.0, .30, .0004)
    T = S.poly_sdf(poly, gx[:, None], gr[None])
    i = np.clip((x - gx[0]) / .0004, 0, len(gx) - 1.001)
    j = np.clip(r / .0004, 0, len(gr) - 1.001)
    a, b = i.astype(int), j.astype(int)
    fa, fb = i - a, j - b
    return (T[a, b] * (1 - fa) * (1 - fb) + T[a + 1, b] * fa * (1 - fb)
            + T[a, b + 1] * (1 - fa) * fb + T[a + 1, b + 1] * fa * fb)


def spokes(key, step):
    """Full wheel face as (V, N, F). Rear of the rim is open at x=-85 mm; barrel() continues it."""
    sp = SPEC[key]
    f = make_sdf(key)
    ax = np.arange(sp['B'][1][0] * MM - .004, .004, step * .9)
    # the rim runs on past the spokes: extend to the seam plane
    ar = np.arange(.040, sp['R'] + .004, step)
    nph = int(round(sp['R'] * .8 * 2 * BETA / step))
    ap = -BETA + 2 * BETA * np.arange(nph) / nph
    to = lambda a, b, c: (a, b * np.cos(c), b * np.sin(c))
    V, Q, W = S.surface_nets(f, (ax, ar, ap), to, periodic=True)
    a, b, c = V.T
    P = np.stack([a, b * np.cos(c), b * np.sin(c)], 1)
    n = len(P)
    # replicate connectivity over all sectors
    Fs = [((Q + n * ((k + W) % NS))) for k in range(NS)]
    F = np.concatenate(Fs)
    # one sector is projected/relaxed with ghost copies through full tiling of positions
    P = S.project(f, P)
    for _ in range(3):
        N = S.normals(f, P)
        full = np.concatenate([S.rot_x(P, 2 * BETA * k) for k in range(NS)])
        fn = np.concatenate([S.rot_x(N, 2 * BETA * k) for k in range(NS)])
        bm = S.boundary_mask(F, len(full))
        full = S.relax(full, F, fn, bm, 1)
        P = np.where(bm[:n, None], P, full[:n])
        P = np.where(bm[:n, None], P, S.project(f, P, 2))
    N = S.normals(f, P)
    full = np.concatenate([S.rot_x(P, 2 * BETA * k) for k in range(NS)])
    fn = np.concatenate([S.rot_x(N, 2 * BETA * k) for k in range(NS)])
    return full, fn, F


def barrel(key, n):
    """Lathed drop-centre barrel, inner flange and bead seats."""
    sp = SPEC[key]
    R, xi = sp['R'], sp['x_in']
    x0 = sp['B'][1][0] * MM - .001
    r0 = np.interp(-x0, [.038, .100], [.898 * R, .852 * R]) if -x0 < .1 else .852 * R
    rd = sp['barrel_drop'] * R
    rd = .845 * R
    prof = [(x0, r0), (-.105, .8505 * R), (-.130, rd), (xi + .055, rd), (xi + .020, .895 * R),
            (xi + .006, .925 * R), (xi + .002, .950 * R), (xi, .985 * R), (xi + .004, R - .001),
            (xi + .010, R - .002), (xi + .013, R - .017), (xi + .05, R - .021), (xi + .07, .87 * R + .006),
            (-.09, .87 * R + .006), (-.05, R - .024), (-.012, R - .018)]
    prof = S.rounded(prof[::-1], [0, 6e-3, .02, .02, 6e-3, 3e-3, 2e-3, 2e-3, 2e-3, 4e-3, .01, .02, .04, .03, .02, 0], 6)
    return S.lathe(prof, n)


# ---- centre-lock nut --------------------------------------------------------
TEETH = 15


def nut_sdf(p):
    """x=0 at the hub ring crest."""
    x, y, z = p
    r = np.sqrt(y * y + z * z)
    a = np.arctan2(z, y)
    th = 2 * np.pi / TEETH
    a = np.abs(a - th * np.round(a / th))
    plate = S.rmax(r - NUT_R, x + 1.2 * MM, .8 * MM)
    core = S.rmax(r - .0318, x - 10.5 * MM, 1.5 * MM)
    ty, tz = r * np.cos(a), r * np.sin(a)
    lobe = np.maximum(np.abs(tz) - 5.1 * MM + .10 * (ty - .030), ty - .0362)
    lobe = S.rmax(S.rmax(np.abs(tz) - 5.0 * MM + .12 * (ty - .030), r - .0364, 1.6 * MM), x - 8.6 * MM, 1.6 * MM)
    lobe = np.maximum(lobe, .026 - r)
    d = S.rmin(S.rmin(plate, core, 1.2 * MM), lobe, .9 * MM)
    cap = S.rmax(r - .0262, x - 14.0 * MM, 1.1 * MM)
    d = np.minimum(S.rmax(d, -S.rmax(r - .0268, 9.3 * MM - x, .3 * MM), .4 * MM), cap)
    # shallow turned recess in the cap face, turned line on the plate
    d = S.rmax(d, -S.rmax(r - .0226, 13.3 * MM - x, .25 * MM), .3 * MM)
    d = np.maximum(d, -(np.sqrt((r - .0384) ** 2 + (x + 1.2 * MM) ** 2) - .45 * MM))
    return S.rmax(d, -10 * MM - x, .5 * MM)


def nut(step):
    """One tooth sector meshed and repeated."""
    th = 2 * np.pi / TEETH
    ax = np.arange(-6 * MM, 16 * MM, step)
    ar = np.arange(.0004, .0515, step)
    n = max(12, int(.036 * th / step))
    ap = -th / 2 + th * np.arange(n) / n
    to = lambda a, b, c: (a, b * np.cos(c), b * np.sin(c))
    V, Q, W = S.surface_nets(nut_sdf, (ax, ar, ap), to, periodic=True)
    P = np.stack([V[:, 0], V[:, 1] * np.cos(V[:, 2]), V[:, 1] * np.sin(V[:, 2])], 1)
    P = S.project(nut_sdf, P, 3, 6e-4)
    N = S.normals(nut_sdf, P, 1e-4)
    m = len(P)
    F = np.concatenate([Q + m * ((k + W) % TEETH) for k in range(TEETH)])
    return (np.concatenate([S.rot_x(P, th * k) for k in range(TEETH)]),
            np.concatenate([S.rot_x(N, th * k) for k in range(TEETH)]), F)


def valve():
    """Rubber-black metal valve, base at origin pointing +X."""
    m = MM
    prof = [(-4 * m, 5.5 * m), (0, 5.5 * m), (1.5 * m, 5.2 * m), (2.2 * m, 4.1 * m), (13 * m, 4.0 * m), (13.6 * m, 3.3 * m),
            (14.6 * m, 3.3 * m), (15 * m, 4.6 * m), (25 * m, 4.6 * m), (26.4 * m, 3.4 * m), (26.6 * m, 1e-5)]
    return S.lathe(S.rounded(prof[::-1], .5 * m, 3), 28)
