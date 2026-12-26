"""Wheels, tyres, seats, driver and cabin for the modern supercars (numpy only), sculpted as implicit solids."""
import numpy as np
import supercars_geo as G
import supercars_body as B
import supercars_parts as P
from supercars_geo import Mesh, smin, smax, mid, PI
from supercars_body import pl


def rbox(P_, c, r, k=.02, R=None):
    """Rounded box distance."""
    q = P_ - np.asarray(c, float)
    if R is not None:
        q = q @ R
    q = np.abs(q) - (np.asarray(r, float) - k)
    return np.linalg.norm(np.maximum(q, 0), axis=-1) + np.minimum(q.max(-1), 0) - k


def cap(P_, a, b, ra, rb=None, flat=None):
    """Tapered capsule from a to b."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    rb = ra if rb is None else rb
    ab = b - a
    t = np.clip(((P_ - a) @ ab) / (ab @ ab), 0, 1)
    d = P_ - a - t[:, None] * ab
    if flat is not None:
        d = d * np.asarray(flat, float)
    return np.linalg.norm(d, axis=1) - (ra + (rb - ra) * t)


def ell(P_, c, r, R=None):
    q = P_ - np.asarray(c, float)
    if R is not None:
        q = q @ R
    r = np.asarray(r, float)
    k = np.linalg.norm(q / r, axis=1)
    return (k - 1.) * k / np.maximum(np.linalg.norm(q / r ** 2, axis=1), 1e-6)


def sculpt(parts, h, k=.02, deg=20., refine=True):
    """One skin over [(field, material)], smoothly joined; every face takes the material of its nearest part."""
    fs = [f for f, _ in parts]

    def d(Q):
        v = fs[0](Q)
        for f in fs[1:]:
            v = smin(v, f(Q), k)
        return v
    lo, hi = sculpt.box
    m = B.nets(d, lo, hi, h, half=False, band=2.)
    if refine:
        B.refine(m, d, deg, h * .3, iters=2)
    D = np.stack([f(m.V) for f in fs], 1)
    mats = np.array([mid(q) for _, q in parts], np.int16)
    names = np.unique(mats)
    if len(names) > 1:
        E = np.stack([D[:, mats == n].min(1) for n in names], 1)
        m.M = names[E[m.F].mean(1).argmin(1)]
    else:
        m.M[:] = names[0]
    return m


def _sculpt(parts, lo, hi, h, **k):
    sculpt.box = (lo, hi)
    return sculpt(parts, h, **k)


def tyre(R, w, Rr, lod=0, flat=0.):
    """Low-profile tyre: rim guard, stepped sidewall, square shoulder. flat 0..1: sagged onto the road."""
    hw, h = w / 2., R - Rr
    side = np.array([(-.86, -.08), (-.985, .02), (-1.03, .10), (-1.03, .10), (-1.03, .17), (-1.0, .21), (-1.0, .21), (-1.018, .40), (-1.015, .60), (-1.008, .61),
                     (-1.008, .66), (-1.012, .67), (-.995, .82), (-.96, .925), (-.90, .98), (-.82, .997), (-.78, 1.)]) * [hw, h] + [0, Rr]
    tread = []
    for g in ([-.52, -.18, .18, .52] if lod == 0 else []):
        c = g * hw
        tread += [(c - .008, R), (c - .008, R), (c - .0065, R - .007), (c + .0065, R - .007), (c + .008, R), (c + .008, R)]
    m = G.lathe(np.vstack([side] + ([np.array(tread)] if tread else []) + [side[::-1] * [-1, 1]]), "Tyre", 96 if lod == 0 else 32, "x")
    if flat:
        z, s = m.V[:, 2], flat * (R - Rr) * .72
        lim = -(R - s)
        k = np.clip((-z - (Rr - .03)) / (R - Rr + .03), 0, 1)
        z2 = np.maximum(z, lim + .004 * np.abs(m.V[:, 0]) / hw)
        rr = np.hypot(m.V[:, 1], z)
        sq = np.clip((lim + .11 - z) / .11, 0, 1) * np.clip((rr - Rr) / h, 0, 1)
        m.V[:, 0] += np.sign(m.V[:, 0]) * .038 * flat * np.sin(PI * np.clip((rr - Rr) / h, 0, 1)) * sq ** .7
        m.V[:, 2] = np.where(k > 0, z2, z)
        m.renormal()
    return m


def rim(Rr, w, style, mat, lod=0, dish=.05):
    """Forged face on a deep barrel with a centre-lock nut. Outer face towards +X."""
    hw = w / 2.
    ao = .86 * hw + .008
    n = 72 if lod == 0 else 24
    m = G.lathe([(ao - .002, Rr + .010), (ao + .006, Rr + .008), (ao + .006, Rr + .008), (ao + .006, Rr - .001), (ao + .001, Rr - .008), (ao - .02, Rr - .013),
                 (ao - .06, Rr - .022), (-ao + .05, Rr - .03), (-ao + .012, Rr - .016), (-ao - .004, Rr + .010)], mat, n, "x")
    af, re = ao - .004, Rr - .008
    N, fork, sweep, h0, h1, t0, t1 = dict(twin5=(5, .058, 0., .0125, .0135, .052, .030), ystar=(7, .040, 0., .012, .0115, .048, .028), ten=(10, 0., 0., .015, .0125, .050, .030),
                                          turbine=(9, .026, .20, .010, .0095, .050, .028), blade=(6, .034, .10, .013, .012, .05, .03))[style]

    def face(r):
        return af - dish + pl(r, [0., .06, .11, re - .035, re], [-.004, -.002, .004, dish * .82, dish], [.008, .008, .02, .014, .01])

    def d(Q):
        a, r = Q[:, 0], np.hypot(Q[:, 1], Q[:, 2])
        th = np.arctan2(Q[:, 2], Q[:, 1]) + sweep * (r / re) ** 1.3
        ph = np.mod(th + PI / N, 2 * PI / N) - PI / N
        u = np.clip((r - .05) / (re - .05), 0, 1)
        lat = r * np.sin(ph)
        hwid = h0 + (h1 - h0) * u
        if fork:
            lat = np.abs(lat) - fork * G.smoothstep(.05, 1., u) * 1. - .010 * u
        L = np.abs(lat)
        A = face(r) - .0045 * G.smoothstep(.0035, .007, hwid - L) * (u > .12) * G.smoothstep(1., .9, u)
        th_ = t0 + (t1 - t0) * u
        sp = smax(smax(a - A, face(r) - th_ - a, .004), (L - hwid - .25 * (face(r) - a)) * .95, .006)
        hub = smax(smax(r - .076, a - face(.05) - .002, .008), face(0.) - .06 - a, .004)
        v = smin(sp, hub, .018)
        ring = smax(np.abs(r - re + .004) - .011, smax(a - af - .001, af - .035 - a, .003), .004)
        return smax(smin(v, ring, .012), r - re - .004, .002)
    f = B.nets(d, (af - dish - .07, -re - .01, -re - .01), (af + .012, re + .01, re + .01), .0052 if lod == 0 else .013, half=False, band=2.)
    if lod == 0:
        B.refine(f, d, 24., .003, iters=2)
    f.setmat(mat)
    m.add(f)
    c = float(face(0.))
    m.add(G.lathe([(c - .01, .046), (c + .014, .043), (c + .014, .043), (c + .016, .036), (c + .016, .036), (c + .034, .033), (c + .034, .033), (c + .036, .026), (c + .024, .022), (c + .024, 0.)], "Accent", 6 * 6 if lod == 0 else 12, "x"))
    if lod == 0:
        for i in range(6):
            t = 2 * PI * i / 6
            m.add(G.blob((c + .024, .036 * np.cos(t), .036 * np.sin(t)), (.010, .006, .006), "Accent", e=5., n=(6, 10)))
    return m, ao


def brake(Rd, ad, lod=0):
    """Vented disc: two faces, dark gap, bell."""
    n = 72 if lod == 0 else 24
    m = G.lathe([(ad + .017, .125), (ad + .017, .125), (ad + .017, Rd - .003), (ad + .015, Rd), (ad + .015, Rd), (ad + .006, Rd), (ad + .006, Rd), (ad + .004, Rd - .02),
                 (ad - .004, Rd - .02), (ad - .006, Rd), (ad - .006, Rd), (ad - .015, Rd), (ad - .017, Rd - .003), (ad - .017, .125)], "DiscCarbon", n, "x")
    m.add(G.lathe([(ad + .012, .128), (ad + .020, .124), (ad + .020, .124), (ad + .040, .112), (ad + .048, .098), (ad + .048, .098), (ad + .048, .04)], "RimDark", n, "x"))
    if lod == 0:
        for i in range(10):
            t = 2 * PI * i / 10
            m.add(G.lathe([(ad + .018, .0075), (ad + .026, .0065), (ad + .027, 0.)], "Chrome", 8, "x").moved(t=(0, .1185 * np.cos(t), .1185 * np.sin(t))))
    return m


def caliper(Rd, ad, ang, lod=0):
    """Six-piston monobloc with bridge windows and rounded edges."""
    ca, sa = np.cos(ang), np.sin(ang)

    def d(Q):
        r, t = np.hypot(Q[:, 1], Q[:, 2]), np.arctan2(-Q[:, 1] * sa + Q[:, 2] * ca, Q[:, 1] * ca + Q[:, 2] * sa)
        a = Q[:, 0] - ad - .004
        arc = (np.abs(t) - .56) * Rd * .8
        out = smax(smax(np.abs(a) - .052 + .35 * np.maximum(r - Rd + .03, 0), np.abs(r - Rd + .022) - .043, .010), arc, .012)
        slot = smax(np.abs(a) - .021, r - Rd - .008, .003)
        win = smax(smax(np.abs(np.abs(t) - .22) * Rd - .024, np.abs(a) - .022, .006), Rd - .02 - r, .004)
        rib = smax(np.abs(np.abs(np.abs(t) - .19) - .19) * Rd - .0035, .049 - np.abs(a), .003)
        return smax(smax(out, -slot, .003), smax(-win, -rib, .002), .004)
    h = .0055 if lod == 0 else .014
    e = Rd + .035
    m = B.nets(d, (ad - .07, -e, -e), (ad + .075, e, e), h, half=False, band=2.)
    if lod == 0:
        B.refine(m, d, 25., .003, iters=1)
    return m.setmat("Caliper")


def wheelset(R, w, Rr, style, mat, lod, dish, ang):
    """(tyre + rim + disc mesh, caliper mesh, flat tyre mesh, rim only mesh)."""
    r, ao = rim(Rr, w, style, mat, lod, dish)
    Rd, ad = min(Rr - .042, .212), ao - dish - .075
    r.add(brake(Rd, ad, lod))
    whole = tyre(R, w, Rr, lod).add(r)
    return whole, caliper(Rd, ad, ang, lod), tyre(R, w, Rr, lod, flat=1.), r


def whitewall(R, w, Rr, lod):
    """Wheel of the cruiser: tall tyre with a white band, full bright cover over a painted rim, drum behind. Same parts as wheelset."""
    n, hw = 64 if lod == 0 else 24, w / 2
    def rubber(flat):
        m = tyre(R, w, Rr, lod, flat)
        q = m.V[m.F].mean(1); r = np.hypot(q[:, 1], q[:, 2]); out = q[:, 0] > hw * .86
        m.M[out & (r > Rr + .012) & (r < Rr + .30 * (R - Rr) + .012)] = mid("Whitewall")
        return m
    r = G.lathe([(hw * .84, Rr + .010), (hw * .93, Rr + .008), (hw * .93, Rr + .008), (hw * .90, Rr - .010), (hw * .72, Rr - .020), (hw * .66, Rr - .040), (-hw * .86, Rr - .03), (-hw * .9, Rr + .010)], "Paint", n, "x")
    c, k = hw * .70, Rr - .026
    r.add(G.lathe([(c - .010, k), (c + .012, k - .004), (c + .014, k - .012), (c + .004, k * .80), (c + .002, k * .66), (c + .010, k * .60), (c + .010, k * .60), (c + .026, k * .50), (c + .040, k * .28), (c + .044, 0.)], "Chrome", n, "x"))
    if lod == 0:
        for i in range(24):
            a = 2 * PI * i / 24
            r.add(G.tube([(c + .008, k * .86 * np.cos(a), k * .86 * np.sin(a)), (c + .006, k * .68 * np.cos(a), k * .68 * np.sin(a))], .0055, "Chrome", n=6, flat=.6))
    drum = G.lathe([(-hw * .55, .12), (-hw * .5, .145), (hw * .35, .145), (hw * .35, .145), (hw * .40, .05)], "Disc", n // 2, "x")
    return rubber(0.).add(r), drum, rubber(1.), r


def bench(ys, zs, w, lod=0, lean=.30):
    """Sofa of an old car: two broad cushions with pleats and a bright rail behind."""
    R = G.rot("x", lean)
    up = lambda s, d=0.: np.array([0., ys - .13 - np.sin(lean) * s + np.cos(lean) * d, zs - .05 + np.cos(lean) * s + np.sin(lean) * d])
    pleat = lambda Q: .004 * np.abs(np.sin(Q[:, 0] * PI / .075)) ** .5 * (np.abs(Q[:, 0]) < w - .09)
    f = [(lambda Q: rbox(Q, (0, ys + .15, zs - .085), (w, .27, .075), .055, G.rot("x", .12)) - pleat(Q), "Vinyl"),
         (lambda Q: rbox(Q, up(.24), (w, .060, .24), .05, R) - pleat(Q), "Vinyl"),
         (lambda Q: rbox(Q, up(.45), (w, .052, .035), .034, R), "Vinyl2")]
    return _sculpt(f, (-w - .04, ys - .50, zs - .24), (w + .04, ys + .48, zs + .50), .014 if lod == 0 else .04, k=.010, refine=False)


def seat(x, ys, zs, lod=0, lean=.42):
    """Carbon-backed bucket seat; (ys, zs) = hip point."""
    h = .021 if lod == 0 else .04
    R = G.rot("x", lean)
    up = lambda s, d=0.: np.array([x, ys - .13 - np.sin(lean) * s + np.cos(lean) * d, zs - .05 + np.cos(lean) * s + np.sin(lean) * d])
    f = [(lambda Q: rbox(Q, (x, ys + .16, zs - .075), (.17, .25, .045), .04, G.rot("x", .16)), "Seat"),
         (lambda Q: rbox(Q, up(.27), (.17, .040, .28), .04, R), "Seat"),
         (lambda Q: rbox(Q, up(.62), (.105, .035, .10), .035, R), "Seat")]
    for s in (-1, 1):
        f += [(lambda Q, s=s: cap(Q, (x + s * .205, ys - .02, zs - .03), (x + s * .195, ys + .36, zs - .03), .045, .04), "Interior"),
              (lambda Q, s=s: cap(Q, up(.10, .06) + [s * .195, 0, 0], up(.34, .065) + [s * .20, 0, 0], .045, .045), "Interior"),
              (lambda Q, s=s: cap(Q, up(.42, .02) + [s * .185, 0, 0], up(.52, .02) + [s * .13, 0, 0], .045, .04), "Interior")]
    return _sculpt(f, (x - .30, ys - .55, zs - .17), (x + .30, ys + .48, zs + .75), h, k=.018, refine=False)


def figure(x, ys, zs, hands, look="cap", lod=0, lean=.40):
    """Seated driver: hips at (x, ys, zs), hands = (left, right) grip points."""
    h = .0135 if lod == 0 else .03
    S, C = np.sin(lean), np.cos(lean)
    at = lambda s, d=0., dx=0.: np.array([x + dx, ys - S * s + C * d, zs + .03 + C * s + S * d])
    neck = at(.50, .0)
    hd = neck + [0, .035, .155]
    f = [(lambda Q: ell(Q, at(.04, .0), (.170, .115, .12)), "Suit"),
         (lambda Q: ell(Q, at(.20, .01), (.155, .108, .17), G.rot("x", lean)), "Suit"),
         (lambda Q: ell(Q, at(.36, .01), (.178, .112, .15), G.rot("x", lean)), "Suit"),
         (lambda Q: cap(Q, at(.44, -.01, -.14), at(.44, -.01, .14), .060), "Suit"),
         (lambda Q: cap(Q, neck + [0, -.01, -.04], neck + [0, .015, .09], .056, .052), "Skin" if look != "helmet" else "Suit")]
    for s, hand in zip((-1, 1), hands):
        hand = np.asarray(hand, float)
        sh = at(.435, .0, s * .185)
        wr = hand + [s * .012, -.065, -.012]
        el = (sh + wr) / 2 + [s * .055, -.02, -.105]
        f += [(lambda Q, a=sh, b=el: cap(Q, a, b, .058, .046), "Suit"), (lambda Q, a=el, b=wr: cap(Q, a, b, .045, .033), "Suit"),
              (lambda Q, a=wr, b=hand: cap(Q, a, b + [0, -.012, 0], .031, .037), "Glove"),
              (lambda Q, b=hand, s=s: cap(Q, b + [-s * .002, .016, -.035], b + [-s * .002, .016, .032], .020), "Glove"),
              (lambda Q, s=s: cap(Q, (x + s * .085, ys + .02, zs + .01), (x + s * .115, ys + .44, zs + .12), .082, .062), "Suit"),
              (lambda Q, s=s: cap(Q, (x + s * .115, ys + .44, zs + .12), (x + s * .09, ys + .84, zs - .06), .060, .045), "Suit")]
    m = _sculpt(f, (x - .36, ys - .42, zs - .16), (x + .36, ys + .95, zs + .72), h, k=.022, refine=False)
    if look == "helmet":
        def d(Q):
            v = ell(Q, hd + [0, -.012, .022], (.128, .150, .140))
            v = smin(v, ell(Q, hd + [0, .055, -.055], (.092, .095, .068)), .05)
            return v
        g = B.nets(d, hd - .24, hd + .24, .010 if lod == 0 else .025, half=False)
        g.setmat("Helmet")
        q = lambda V, N: np.where(V[:, 1] > hd[1], .040 - np.abs(V[:, 2] - hd[2] - .022 + .10 * (hd[1] + .13 - V[:, 1])), -.05)
        if lod == 0:
            B.refine(g, d, 14., .004, iters=2)
            g.region(q, "Visor", only=("Helmet",))
            g.groove(q, w=.004, depth=.002, only=("Helmet", "Visor"))
        return m.add(g)
    f = [(lambda Q: ell(Q, hd + [0, -.005, .035], (.076, .096, .090)), "Skin"),
         (lambda Q: ell(Q, hd + [0, .036, -.040], (.055, .062, .068)), "Skin"),
         (lambda Q: cap(Q, hd + [0, .092, .018], hd + [0, .108, -.012], .010, .014), "Skin"),
         (lambda Q: ell(Q, hd + [0, .088, -.055], (.026, .018, .013)), "Skin")]
    for s in (-1, 1):
        f.append((lambda Q, s=s: ell(Q, hd + [s * .079, -.004, .004], (.010, .020, .032)), "Skin"))
    if look == "cap":
        f += [(lambda Q: np.maximum(ell(Q, hd + [0, -.008, .052], (.086, .106, .088)), hd[2] + .050 - Q[:, 2]), "Cap"),
              (lambda Q: rbox(Q, hd + [0, .128, .056], (.066, .055, .006), .005, G.rot("x", -.16)), "Cap")]
    else:
        f.append((lambda Q: np.maximum(ell(Q, hd + [0, -.018, .040], (.086, .104, .098)), (Q[:, 1] - hd[1] - .055) * .6 - (Q[:, 2] - hd[2] - .06) * .6), "Hair"))
    if look == "long":                          # to the shoulders, blown back a little by the wind
        f += [(lambda Q: ell(Q, hd + [0, -.070, -.045], (.094, .062, .125), G.rot("x", .30)), "Hair"), (lambda Q: ell(Q, hd + [0, -.105, -.135], (.082, .050, .085), G.rot("x", .55)), "Hair")]
    g = _sculpt(f, hd - .20, hd + .22, .0085 if lod == 0 else .02, k=.012, refine=False)
    if lod == 0:   # sunglasses
        for s in (-1, 1):
            g.add(G.blob(hd + [s * .034, .086, .024], (.027, .010, .018), "Visor", e=2.8, n=(8, 14), R=G.rot("z", -s * .22)))
            g.add(G.tube([hd + [s * .062, .076, .028], hd + [s * .079, .0, .024]], .003, "Visor", n=5))
        g.add(G.tube([hd + [-.012, .098, .028], hd + [.012, .098, .028]], .003, "Visor", n=5))
    return m.add(g)


def dressed(m, zs, top="Shirt"):
    """Driver or passenger of an open car in summer clothes: bare hands, a light top, dark trousers."""
    z = m.V[m.F].mean(1)[:, 2]
    m.M[m.M == mid("Glove")] = mid("Skin")
    m.M[(m.M == mid("Suit")) & (z > zs + .06)] = mid(top)
    return m


def passenger(x, ys, zs, look="long", top="Shirt2", lod=0, arm=None, lean=.40):
    """Somebody who does not drive: hands in the lap, or one arm on the door (arm = the point it rests on)."""
    s = np.sign(x)
    lap = [(x - .085, ys + .30, zs + .155), (x + .085, ys + .31, zs + .155)]
    if arm is not None:
        lap[1 if s > 0 else 0] = arm
    return dressed(figure(x, ys, zs, lap, look, lod, lean), zs, top)


def cabin(sx, ys, zs, yd, zd, wd, driver="cap", lod=0, passenger=None, sofas=()):
    """Two bucket seats, dash with cowl and screen, console, steering wheel, driver on the left. sofas: hip points (y, z) of old benches
    in their place; then there is no console and no screen either."""
    m = Mesh()
    for y, z in sofas:
        m.add(bench(y, z, wd, lod))
    for s in () if sofas else (-1, 1):
        m.add(seat(s * sx, ys, zs, lod))
    f = [(lambda Q: rbox(Q, (0, yd + .10, zd - .05), (wd, .20, .07), .06, G.rot("x", .10)), "Interior"),
         (lambda Q: rbox(Q, (0, yd - .10, zd - .15), (wd - .04, .08, .07), .05), "Interior"),
         (lambda Q: ell(Q, (-sx, yd - .06, zd + .0), (.17, .13, .055)), "Interior"),
         (lambda Q: rbox(Q, (0, (ys + yd) / 2 - .08, zs - .04), (.085, (yd - ys) / 2 + .16, .10), .04, G.rot("x", .16)), "Interior")]
    f = f[:3] if sofas else f
    m.add(_sculpt(f, (-wd - .05, ys - .3, zs - .30), (wd + .05, yd + .4, zd + .14), .018 if lod == 0 else .04, k=.04, refine=False))
    c = np.array([-sx, yd - .33, zd - .055])
    u, v = np.array([1., 0, 0]), np.array([0, np.sin(.38), np.cos(.38)])
    nrm = np.cross(u, v)
    if lod == 0 and not sofas:
        m.add(G.blob((0, yd - .135, zd - .045), (.13, .006, .055), "Screen", e=8., n=(8, 16), R=G.rot("x", -.35)))
        m.add(G.blob((-sx, yd - .12, zd - .015), (.115, .005, .035), "Screen", e=6., n=(8, 16), R=G.rot("x", -.35)))
    a = np.linspace(0, 2 * PI, 32 if lod == 0 else 16, endpoint=False)[:, None]
    rs = .172
    ring = c + rs * (G.spow(np.cos(a), .9) * u + np.where(np.sin(a) < 0, .86, 1.) * np.sin(a) * v)
    m.add(G.tube(ring, .011 if sofas else .0155, "Vinyl2" if sofas else "Interior", n=8 if lod == 0 else 5, closed=True))
    m.add(G.blob(c, (.055, .022, .045), "Interior", e=3., n=(8, 14), R=G.rot("x", -.38)))
    for e in ((-1, .02), (1, .02), (0, -.86)):
        m.add(G.tube([c, c + rs * (e[0] * u + e[1] * v)], .016, "RimDark", n=6, flat=.4))
    m.add(G.tube([c, c + [0, .26, -.08]], .03, "Interior", n=8))
    hands = [c + rs * (s * np.cos(.12) * u + np.sin(.12) * v) + [s * .006, -.006, 0] for s in (-1, 1)]
    return m, figure(-sx, ys, zs, hands, driver, lod)


def mirror(p, base, mat="Carbon", r=(.095, .040, .052), lod=0):
    """Slim mirror pod on a thin blade stalk, glass facing back; right side (mirror it for the left)."""
    p, base = np.asarray(p, float), np.asarray(base, float)

    def d(Q):
        q = (Q - p) @ G.rot("z", -.16)
        v = np.where(q[:, 1] > 0, q[:, 1] / (r[1] * 2.0), 0 * q[:, 1])
        s = np.sqrt(np.maximum(1 - np.clip(v, 0, .999) ** 2, 1e-3))
        side = ((np.abs(q[:, 0]) / (r[0] * s)) ** 3.2 + (np.abs(q[:, 2] + .012 * q[:, 0] / r[0]) / (r[2] * s)) ** 3.2) ** (1 / 3.2)
        pod = smax((side - 1) * r[2] * s, np.maximum(-q[:, 1] - .012, q[:, 1] - 2. * r[1]), .010)
        return smax(pod, -smax((side - .90) * r[2] * s, q[:, 1] + .006, .001), .002)
    m = B.nets(d, p - [.14, .06, .09], p + [.14, .12, .09], .008 if lod == 0 else .016, half=False)
    if lod == 0:
        B.refine(m, d, 24., .004, iters=1)
    m.setmat(mat)
    q = (m.V - p) @ G.rot("z", -.16)
    m.M[(q[m.F][:, :, 1].mean(1) < -.003) & (np.abs(m.N[m.F].mean(1) @ G.rot("z", -.16)[:, 1]) > .8) & (np.abs(q[m.F][:, :, 0].mean(1)) < r[0] * .88)] = mid("Chrome")
    path = G.bspline([base, base + (p - base) * [.35, .3, .9], p + [-.03, .02, -.045]], 10)
    m.add(G.tube(path, np.linspace(.020, .013, 10), "TrimBlack", n=10, flat=.38, up=(0, 1, 0)))
    return m.both()
