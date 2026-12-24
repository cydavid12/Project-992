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
              ring=-39.5),
    'R': dict(R=.2870, x_in=-.318,
              F=([0, .16, .205, .235, .30, .40, .55, .80, .95, 1.0],
                 [-70, -70, -69, -68.5, -55, -38.5, -21.5, -6.5, 0, 0]),
              B=([0, .28, .40, .52, .62, .90, 1.0], [-112, -110, -84, -68, -62, -60, -60]),
              ring=-65.0),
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
_FIELDS = []


def _fields():
    if not _FIELDS:
        _FIELDS.extend(S.Field2D(q, (.10, 0.), (1.06, .47), .0022) for q in (WIN, FORK, TEAR))
    return _FIELDS


def rim_inner(sp):
    """Visible inner contour (x, r) from the lip inwards."""
    R, m = sp['R'], MM
    return [(-6.0 * m, .968 * R), (-8.5 * m, .953 * R), (-13.5 * m, .927 * R), (-18.5 * m, .9165 * R),
            (-31 * m, .9105 * R), (-38 * m, .898 * R), (-100 * m, .852 * R)]


def make_sdf(key):
    sp = SPEC[key]
    R = sp['R']
    F = S.pchip(np.array(sp['F'][0]) * R, np.array(sp['F'][1]) * MM)
    B = S.pchip(np.array(sp['B'][0]) * R, np.array(sp['B'][1]) * MM)
    inner = rim_inner(sp)
    poly = S.rounded(inner, [0, 1.8 * MM, 3 * MM, 2 * MM, 5 * MM, 9 * MM, 0], 4)
    poly = np.concatenate([poly, [(-.100, .88 * R + .012), (-.030, R - .016), (-.0135, R - .0145), (-.0095, R - .0012),
                                  (-.004, R - .0012)]])
    prof = S.Field2D(poly, (-.125, .10), (.006, .295), .0005)

    def f(p):
        x, y, z = p
        r = np.sqrt(y * y + z * z)
        ph = np.arctan2(z, y)
        ph = np.abs(ph - 2 * BETA * np.round(ph / (2 * BETA)))
        u, v = r * np.cos(ph) / R, r * np.sin(ph) / R
        dw, dv, dt = (q(u, v) * R for q in _fields())
        lip = r - .955 * R
        W, V = S.rmax(dw, lip, 5.5 * MM), S.rmax(dv, lip, 5.5 * MM)
        fr, bk, t = F(r), B(r), r / R
        dep = np.maximum(fr - x, 0)
        # upper layer: thin machined face
        s1 = np.maximum(np.maximum(-W, -V), -dt)
        s1 = np.maximum(s1, r - R)
        top = S.rmax(s1 - .035 * dep, x - fr, 1.2 * MM)
        # lower layer: flange that sweeps out from the star and dies into the spokes
        off = (1.5 + 6.3 * (1 - S.sstep(.50, .70, t))) * MM
        s2 = np.maximum(np.maximum(-(W + off), -(V + 1.2 * MM)), -(dt + .8 * MM)) - .06 * dep
        s2 = np.maximum(s2, r - .94 * R)
        step = (13.5 - 1.5 * S.sstep(.5, .8, t)) * MM
        low = S.rmax(s2, x - fr + step, 3.0 * MM)
        spk = S.rmin(top, low, 2.5 * MM)
        # cone that closes the pockets towards the hub flange
        cone = S.rmax((r - .2055 * R - .95 * np.maximum(dep - 9 * MM, 0)) * .72, x - fr, 3 * MM)
        spk = S.rmin(spk, cone, 3 * MM)
        spk = S.rmax(spk, bk - x, 4 * MM)
        rm = prof(x, r)
        d = S.rmin(spk, rm, 3.0 * MM)
        # raised hub ring with nut bore
        ring = S.rmax(r - RING_R, x - sp['ring'] * MM, 1.3 * MM)
        d = S.rmin(d, S.rmax(ring, bk - x, 2 * MM), 3.0 * MM)
        bore = S.rmax(r - NUT_R - .0004, sp['ring'] * MM - 7 * MM - x, .5 * MM)
        return S.rmax(d, -bore, .7 * MM)
    return f


def spokes(key, step, target=None):
    """Full wheel face as (V, N, F). Rear of the rim is open at the seam plane; barrel() continues it.
    One sector is meshed finely, decimated with its seams locked, re-projected and repeated."""
    sp = SPEC[key]
    f = make_sdf(key)
    ax = np.arange(sp['B'][1][0] * MM - .004, .004, step)
    ar = np.arange(.040, sp['R'] + .004, step)
    nph = int(round(sp['R'] * .8 * 2 * BETA / step))
    ap = -BETA + 2 * BETA * np.arange(nph) / nph
    to = lambda a, b, c: (a, b * np.cos(c), b * np.sin(c))
    V, Q, W = S.surface_nets(f, (ax, ar, ap), to, periodic=True)
    P = S.project(f, np.stack(to(*V.T), 1), 2)
    n = len(P)
    # wrapped corners become rotated duplicates, so the sector is a closed patch with matching seams
    w = W < 0
    src = np.unique(Q[w])
    new = -np.ones(n, int)
    new[src] = n + np.arange(len(src))
    Q = np.where(w, new[Q], Q)
    rot = lambda A: S.rot_x(A, -2 * BETA)
    P = np.concatenate([P, rot(P[src])])
    lock = np.zeros(len(P), bool)
    lock[src] = lock[n:] = True
    keep = lock | S.boundary_mask(Q, len(P))
    for _ in range(3):
        P = S.relax(P, Q, S.normals(f, P), keep, 1)
        P[~keep] = S.project(f, P[~keep], 2)
    if target:
        seam = P[lock]
        P, Q = S.decimate(P, Q, target // NS, lock)
        # the seam and the open rear edge stay put; everything else returns to the true surface
        key_ = lambda A: set(map(tuple, np.round(A * 1e6).astype(int).tolist()))
        ks = key_(seam)
        fixed = np.array([tuple(q) in ks for q in np.round(P * 1e6).astype(int).tolist()])
        if fixed.sum() < .98 * len(seam):
            print('wheels: seam moved', fixed.sum(), len(seam))
        fixed |= S.boundary_mask3(Q, len(P))
        P[~fixed] = S.project(f, P[~fixed], 2)
    N = S.normals(f, P)
    out = S.ring_repeat(P, N, Q, NS)
    return out


def barrel(key, n):
    """Lathed drop-centre barrel, inner flange and bead seats."""
    sp = SPEC[key]
    R, xi = sp['R'], sp['x_in']
    x0 = -.085 if key == 'F' else -.099
    r0 = np.interp(-x0, [.038, .100], [.898 * R, .852 * R]) if -x0 < .1 else .852 * R
    rd = .845 * R
    prof = [(x0, r0), (-.108, .8495 * R), (-.130, rd), (xi + .055, rd), (xi + .020, .895 * R),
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
    core = S.rmax(r - .0302, x - 9.0 * MM, 1.2 * MM)
    ty, tz = r * np.cos(a), r * np.sin(a)
    lobe = S.rmax(S.rmax(np.abs(tz) - 5.5 * MM + .10 * (ty - .030), r - .0364, 1.6 * MM), x - 10.2 * MM, 1.8 * MM)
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
    body = (np.concatenate([S.rot_x(P, th * k) for k in range(TEETH)]),
            np.concatenate([S.rot_x(N, th * k) for k in range(TEETH)]), F, 0)
    disc = S.lathe([(13.31 * MM, 1e-6), (13.31 * MM, .0020)][::-1], 24)
    return S.join([body, (*disc, 0)])[:3]


def valve():
    """Rubber-black metal valve, base at origin pointing +X."""
    m = MM
    prof = [(-4 * m, 5.5 * m), (0, 5.5 * m), (1.5 * m, 5.2 * m), (2.2 * m, 4.1 * m), (13 * m, 4.0 * m), (13.6 * m, 3.3 * m),
            (14.6 * m, 3.3 * m), (15 * m, 4.6 * m), (25 * m, 4.6 * m), (26.4 * m, 3.4 * m), (26.6 * m, 1e-5)]
    return S.lathe(S.rounded(prof[::-1], .5 * m, 3), 28)


def nut_marks():
    """Printed graduation on the nut plate: torque scale ticks and direction chevrons (no wording)."""
    V, F = [], []
    x = -1.2 * MM + .06 * MM

    def quad(p):
        o = len(V)
        V.extend([(x, r * np.cos(a), r * np.sin(a)) for r, a in p])
        F.append((o, o + 1, o + 2, o + 3))

    def bar(r0, r1, a, w):
        quad([(r0, a - w / r0 / 2), (r1, a - w / r1 / 2), (r1, a + w / r1 / 2), (r0, a + w / r0 / 2)])
    for i in range(25):
        a = np.radians(-32 + 2.1 * i)
        bar(.0432, .0462 if i % 6 else .0472, a, .28 * MM if i % 6 else .5 * MM)
    for c, s in ((118, 1), (128, 1), (138, 1), (222, -1), (232, -1), (242, -1)):
        a, d, w = np.radians(c), s * .045, s * .022
        quad([(.0430, a), (.0445, a + d), (.0445, a + d + w), (.0430, a + w)])
        quad([(.0445, a + d), (.0460, a), (.0460, a + w), (.0445, a + d + w)])
    V = np.array(V)
    F = np.array(F)
    n = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])[:, 0]
    F[n < 0] = F[n < 0][:, ::-1]
    return V, np.tile([1., 0, 0], (len(V), 1)), F
