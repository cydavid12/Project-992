"""Carbon full bucket seats with cut-outs, pads and belts (owned by w06)."""
import numpy as np
import interior_geo as g

A = np.array
# centreline of the seat's occupant face, front of cushion -> headrest top (y, z)
PATH = A([(1.600, .335), (1.575, .372), (1.50, .372), (1.38, .345), (1.26, .308), (1.165, .288), (1.080, .318), (1.025, .400), (.985, .50), (.945, .62),
          (.905, .75), (.878, .86), (.862, .95), (.850, 1.03), (.832, 1.085), (.800, 1.112), (.770, 1.105)])
C = g.spline(np.c_[A(PATH), np.zeros(len(PATH))], step=.004)[:, :2]
S = np.r_[0, np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))]
T = np.gradient(C, S, axis=0); T = g.unit(T)


def s_at(z):
    """Arc length on the backrest for height z."""
    k = np.argmin(np.where(C[:, 0] < 1.10, np.abs(C[:, 1] - z), 9)); return S[k]


SB, SW, SN, SH, ST = s_at(.36), s_at(.50), s_at(.905), s_at(.90), S[-1]
PAN = S[np.argmin(np.abs(C[:, 0] - 1.36))]


def surf(cx):
    """(u, s) -> seat face incl. bolsters that rise toward the occupant."""
    bol = g.pchip([0, PAN * .4, PAN, SB, SW, s_at(.62), s_at(.74), s_at(.80), s_at(.86), s_at(.93), s_at(1.04), ST],
                  [.028, .046, .064, .060, .078, .098, .100, .070, .030, .020, .026, .012])
    flat = g.pchip([0, PAN, SB, SW, s_at(.74), s_at(.84), s_at(.93), ST], [.135, .13, .125, .125, .14, .10, .06, .05])

    def fn(P):
        u, s = P[:, 0], np.clip(P[:, 1], 0, S[-1])
        y, z = np.interp(s, S, C[:, 0]), np.interp(s, S, C[:, 1])
        ty, tz = np.interp(s, S, T[:, 0]), np.interp(s, S, T[:, 1])
        ny, nz = -tz, ty                                # rotate tangent: toward occupant is (+y on back, +z on pan)
        ny, nz = -ny, -nz
        a = np.maximum(np.abs(u) - flat(s), 0) / .125
        h = bol(s) * (a ** 1.8) / (.55 + .45 * np.maximum(a, 0) ** 1.8)
        ex = P[:, 1] - s
        over = np.maximum(np.abs(u) - .235, 0)          # wings curl back in, so width saturates
        return np.stack([cx - np.sign(u) * (np.abs(u) - .55 * over), y + ny * h + ex * ty, z + nz * h + ex * tz], 1)
    return g.param(fn)


def outline():
    R = [(0, -.004), (.175, -.002), (.225, .030), (.250, .12), (.262, PAN), (.262, SB - .10), (.262, SB), (.262, SW), (.268, s_at(.62)), (.272, s_at(.70)), (.262, s_at(.765)),
         (.215, s_at(.815)), (.182, s_at(.86)), (.166, s_at(.900)), (.148, s_at(.98)), (.128, s_at(1.055)), (.100, ST - .055), (.065, ST - .04), (0, ST - .036)]
    R = A(R, float)
    return g.poly(np.vstack([R, (R * [-1, 1])[::-1][1:-1]]), 3)


def sym(pts):
    q = A(pts, float); return [g.poly(q, 2), g.poly((q * [-1, 1])[::-1], 2)]


def cutouts():
    a, b = s_at(.795), s_at(.888)
    side = sym([(.052, a + .004), (.088, a - .010), (.150, a + .012), (.152, a + .040), (.138, b), (.060, b - .006), (.046, a + .045)])
    mid = [g.poly(A([(-.020, a - .012), (.020, a - .012), (.034, a + .040), (.036, b - .010), (.028, b), (-.028, b), (-.036, b - .010), (-.034, a + .040)]), 2)]
    belt = sym([(.055, s_at(.733)), (.125, s_at(.733)), (.13, s_at(.752)), (.05, s_at(.752))])
    return side, mid, belt


def quilting(P, d):
    s = P[:, 1]; out = 0
    for z in (.44, .54, .64):
        out = out - .0045 * np.exp(-((s - s_at(z)) / .0045) ** 2)
    return out * np.clip(d / .02, 0, 1)


def seat(ctx, cx, tag):
    hi = ctx.quality == 'final'; c = .0065 if hi else .0085
    F = surf(cx); obs = []; side, mid, belt = cutouts()
    ol = outline()
    dom = g.domain(ol, side + mid)
    down = lambda off: (lambda P: (F(P)[0] - F(P)[1] * off, F(P)[1]))
    V, Fc, uv = g.panel(dom, down(.012), .004, .011, .007, c, rb=.012)
    obs.append(g.make(ctx, f'P992_Seat_Shell_{tag}', V, Fc, 'SeatCarbon', uv=uv, sharp=None))
    # raised carbon frames around the cut-outs
    fr = g.Bag()
    for h in side + mid:
        ce = h.mean(0); q = h + g.unit(h - ce) * .0085
        fr.add(g.panel(g.domain(q, [h]), down(.009), .0055, .003, .0042, .0032))
    obs.append(fr.make(ctx, f'P992_Seat_CutoutFrames_{tag}', 'SeatCarbon', sharp=None))
    # headrest pad: thick leather cushion with twin seams
    q0 = s_at(.897)
    H = A([(0, q0 + .001), (.09, q0 + .004), (.150, q0 + .013), (.158, q0 + .035), (.151, s_at(.98)), (.135, s_at(1.05)), (.112, ST - .034), (.070, ST - .010), (0, ST - .006)])
    hd = g.domain(g.poly(np.vstack([H, (H * [-1, 1])[::-1][1:-1]]), 3))
    def seams(P, d):
        x = np.abs(P[:, 0]) - .114 + .10 * (P[:, 1] - q0)
        k = np.clip(d / .015, 0, 1)
        return k * (-.0022 * np.exp(-(x / .0022) ** 2) + .0010 * np.exp(-((np.abs(x) - .0075) / .0035) ** 2) + .004 * (1 - (P[:, 0] / .16) ** 2))
    obs.append(g.make(ctx, f'P992_Seat_Headrest_{tag}', *_mu(g.panel(hd, down(.010), .024, .030, .024, .0045 if hi else .006, bump=seams)), sharp=None, mat='InteriorBlack'))
    # upper back pad with wings, centre insert, side bolsters, cushion
    t0, t1 = s_at(.735), s_at(.783)
    W = A([(.10, SB - .03), (.232, SB - .055), (.247, SW), (.254, s_at(.62)), (.256, s_at(.70)), (.243, s_at(.755)), (.200, s_at(.788)), (.150, s_at(.775)), (.09, s_at(.762)), (0, s_at(.758))])
    ins = A([(0, SB - .05), (.105, SB - .05), (.128, SW - .03), (.133, s_at(.57)), (.120, s_at(.645)), (.075, s_at(.692)), (0, s_at(.704))])
    m = lambda R: np.vstack([R, (R * [-1, 1])[::-1][(1 if R[-1][0] == 0 else 0):(-1 if R[0][0] == 0 else None)]])
    wo = g.poly(m(W), 3); io = g.poly(m(ins), 3)
    obs.append(g.make(ctx, f'P992_Seat_BackPad_{tag}', *_mu(g.panel(g.domain(wo, [io] + belt), down(.008), .020, .002, .018, c)), sharp=None, mat='InteriorBlack'))
    io2 = io.mean(0) + (io - io.mean(0)) * .985
    obs.append(g.make(ctx, f'P992_Seat_BackInsert_{tag}', *_mu(g.panel(g.domain(io2), down(.008), .017, .001, .012, .0045 if hi else .006, bump=quilting)), sharp=None, mat='InteriorAlcantara'))
    pi = g.poly(m(A([(0, .012), (.122, .014), (.138, .05), (.136, PAN), (.115, SB - .11), (0, SB - .105)])), 3)
    po = g.poly(m(A([(0, .006), (.165, .008), (.212, .036), (.238, .12), (.246, PAN), (.236, SB - .075), (.120, SB - .062), (0, SB - .062)])), 3)
    pq = lambda P, d: -.004 * np.exp(-((P[:, 1] - PAN * .62) / .0045) ** 2) * np.clip(d / .02, 0, 1)
    obs.append(g.make(ctx, f'P992_Seat_Cushion_{tag}', *_mu(g.panel(g.domain(pi), down(.008), .026, .001, .020, c, bump=pq)), sharp=None, mat='InteriorAlcantara'))
    obs.append(g.make(ctx, f'P992_Seat_PanBolsters_{tag}', *_mu(g.panel(g.domain(po, [g.poly(pi, 0)]), down(.008), .022, .001, .018, c)), sharp=None, mat='InteriorBlack'))
    # rails and pedestal
    b = g.Bag()
    for s in (-1, 1):
        b.add(g.box((cx + s * .19, 1.30, .205), (.045, .62, .03), .006)); b.add(g.box((cx + s * .235, 1.27, .250), (.008, .42, .085), .003))
    obs.append(b.make(ctx, f'P992_Seat_Rails_{tag}', 'PlasticBlack'))
    return obs


def _mu(v):
    return v[0], v[1]


def loose_belt(ctx, cx):
    """Passenger shoulder belts hanging neatly over the empty seat."""
    F = surf(cx); w, h = g.Bag(), g.Bag()
    for s in (-1, 1):
        ss = np.linspace(s_at(.742), SB - .045, 70)
        u = np.interp(ss, [SB - .05, s_at(.55), s_at(.742)], [.055, .078, .090]) * s
        X, N = F(np.stack([u, ss], 1))
        w.add(g.ribbon(X + N * .017, N, .048))
        t = g.unit(X[26] - X[25]); h.add(g.box(X[25] + N[25] * .021, (.060, .034, .007), .003, np.stack([np.cross(t, N[25]), t, N[25]])))
        sq = np.linspace(-1, 1, 24)
        P = np.stack([s * (.04 + .19 * (sq * .5 + .5)), np.full(24, SB - .075) + .01 * sq], 1)
        X, N = F(P); w.add(g.ribbon(X + N * .018, N, .046))
        # from the slot back to the harness bar
        a = A([cx + s * .09, .888, .742]); w.add(g.ribbon(g.spline([a + [0, .012, 0], a + [0, -.05, .004], (cx + s * .088, .70, .755)], step=.015), A([[0, 0, 1.]] * len(g.spline([a + [0, .012, 0], a + [0, -.05, .004], (cx + s * .088, .70, .755)], step=.015))), .048))
    X, N = F(A([[0, SB - .07]])); h.add(g.lathe([(0, .021), (.017, .0205), (.0205, .018), (.022, .013), (.034, .0115), (.037, .008), (.0375, 0)], X[0] + N[0] * .016, N[0], 40))
    return [w.make(ctx, 'P992_Harness_Passenger', 'InteriorBlack'), h.make(ctx, 'P992_Harness_PassengerMetal', 'BoltMetal')]


def build(ctx, env, rig):
    return seat(ctx, -.37, 'L') + seat(ctx, .37, 'R') + loose_belt(ctx, .37)
