"""Shared supercar parts (numpy only): wheels, brakes, cabin, driver, wing, lamps, exhausts.
Wheel parts are built about the hub at the origin with the outer face towards +X."""
import numpy as np
import supercars_geo as G
from supercars_geo import Mesh, PI


def tyre(R, w, Rr, lod=0):
    hw, h = w / 2., R - Rr
    side = G.bspline([(-.80 * hw, Rr - .004), (-.93 * hw, Rr + .012), (-1.02 * hw, Rr + .45 * h),
                      (-1.0 * hw, R - .035), (-.90 * hw, R - .008), (-.78 * hw, R - .001)], 14)
    tread = []
    for g in ([-.44, -.15, .15, .44] if lod == 0 else []):
        c = g * hw
        tread += [(c - .007, R), (c - .007, R), (c - .0055, R - .007), (c + .0055, R - .007), (c + .007, R), (c + .007, R)]
    prof = np.vstack([side] + ([np.array(tread)] if tread else []) + [side[::-1] * [-1, 1]])
    return G.lathe(prof, "Tyre", 84 if lod == 0 else 28, "x")


def wheel(R, w, Rr, style="twin5", mat="Rim", lod=0, dish=.05, Rd=None):
    """Tyre, rim, spokes, hub and brake disc as one spinning mesh."""
    hw = w / 2.
    ao = .78 * hw + .012
    n = 64 if lod == 0 else 24
    m = tyre(R, w, Rr, lod)
    bm = "Chrome" if style == "wire" else mat
    m.add(G.lathe([(ao - .004, Rr + .012), (ao + .006, Rr + .008), (ao + .007, Rr - .004), (ao - .012, Rr - .016),
                   (ao - .05, Rr - .024), (-ao + .05, Rr - .03), (-ao + .012, Rr - .016), (-ao - .004, Rr + .010)], bm, n, "x"))
    af = ao - .014
    ah = af - dish
    ns = 12 if lod == 0 else 4
    r1 = Rr - .014

    def spoke(alpha, off0=0., off1=0., sweep=0., rad=.014, flat=1.15, fork=False, r0=.055):
        s = np.linspace(0, 1, ns)
        r = r0 + (r1 - r0) * s
        a = ah + dish * s ** 1.7
        off = off1 * G.smoothstep(.3, 1., s) if fork else off0 + (off1 - off0) * s
        ang = alpha + sweep * s + np.arctan2(off, r)
        path = np.stack([a, r * np.cos(ang), r * np.sin(ang)], 1)
        m.add(G.tube(path, rad * (1 - .25 * s), mat, n=8 if lod == 0 else 5, flat=flat, up=(1, 0, 0), cap=False))
    if style == "twin5":
        for i in range(5):
            al = 2 * PI * i / 5
            spoke(al, -.020, -.046, rad=.0115)
            spoke(al, .020, .046, rad=.0115)
    elif style == "ten":
        for i in range(10):
            spoke(2 * PI * i / 10, rad=.0125, flat=1.3)
    elif style == "turbine":
        for i in range(15):
            spoke(2 * PI * i / 15, sweep=.32, rad=.0095, flat=1.5)
    elif style == "ystar":
        for i in range(5):
            al = 2 * PI * i / 5
            spoke(al, 0, -.075, rad=.015, fork=True)
            spoke(al, 0, .075, rad=.015, fork=True)
    elif style == "wire":
        k = 36 if lod == 0 else 12
        for row, (a0, a1, rh) in enumerate(((af - .005, af - .03, .05), (af - .11, af - .05, .062))):
            for i in range(k):
                al = 2 * PI * (i + .5 * row) / k
                lace = .55 if i % 2 else -.55
                p = [(a0, rh * np.cos(al), rh * np.sin(al)), (a1, (r1 - .006) * np.cos(al + lace), (r1 - .006) * np.sin(al + lace))]
                m.add(G.tube(p, .0022, "Chrome", n=4, cap=False))
        m.add(G.lathe([(af - .13, .066), (af - .10, .066), (af - .02, .052), (af + .0, .052), (af + .012, .04),
                       (af + .03, .03), (af + .045, .012), (af + .047, 0.)], "Chrome", 24, "x"))
        for i in range(3):
            m.add(G.blob((af + .03, 0, 0), (.008, .075, .016), "Chrome", e=2.5, n=(8, 12), R=G.rot("x", 2 * PI * i / 3)))
    if style != "wire":
        m.add(G.lathe([(ah - .04, .082), (ah + .004, .078), (ah + .014, .060), (ah + .014, .036), (ah + .014, .036),
                       (ah + .032, .032), (ah + .035, .022), (ah + .035, 0.)], mat, 32, "x"))
        if lod == 0:
            for i in range(5):
                al = 2 * PI * (i + .5) / 5
                c = np.array([ah + .008, .048 * np.cos(al), .048 * np.sin(al)])
                m.add(G.tube([c, c + [.014, 0, 0]], .009, "Chrome", n=6))
    Rd = Rd or min(Rr - .04, .205)
    ad = ao - .115
    m.add(G.lathe([(ad - .016, .10), (ad - .016, Rd), (ad - .016, Rd), (ad + .016, Rd), (ad + .016, Rd),
                   (ad + .016, .10), (ad + .016, .10), (ad + .05, .092), (ad + .056, .05)], "Disc", n, "x"))
    return m, dict(Rd=Rd, ad=ad)


def caliper(Rd, ad, ang, lod=0):
    t = np.linspace(0, 2 * PI, 20, endpoint=False)
    prof = np.stack([ad + .006 + .05 * G.spow(np.cos(t), .5), (Rd - .034) + .054 * G.spow(np.sin(t), .5)], 1)
    return G.lathe(prof, "Caliper", 10 if lod == 0 else 5, "x", a0=ang - .55, a1=ang + .55, closed=True, cap=True)


def cabin(sx, ys, zs, yd, zd, wd, driver="helmet", lod=0, passenger_seat=True):
    """Two seats, dash, tunnel, steering wheel and a driver (left-hand drive). ys/zs = hip point of the seats."""
    m = Mesh()
    nb = (12, 20) if lod == 0 else (7, 10)
    for side in ((-1, 1) if passenger_seat else (-1,)):
        x = side * sx
        m.add(G.blob((x, ys + .20, zs - .05), (.23, .27, .07), "Seat", e=3., n=nb))
        m.add(G.blob((x, ys - .17, zs + .27), (.22, .07, .34), "Seat", e=3., n=nb, R=G.rot("x", .33)))
        m.add(G.blob((x, ys - .30, zs + .60), (.11, .05, .09), "Seat", e=2.6, n=nb))
    m.add(G.blob((0, yd, zd), (wd, .20, .10), "Interior", e=3., n=nb))
    m.add(G.blob((0, ys + .25, zs + .0), (.09, .6, .12), "Interior", e=4., n=nb))
    x = -sx
    c = np.array([x, yd - .27, zd + .0])
    u, v = np.array([1., 0, 0]), np.array([0, np.sin(.4), np.cos(.4)])
    a = np.linspace(0, 2 * PI, 24, endpoint=False)[:, None]
    m.add(G.tube(c + .165 * (np.cos(a) * u + np.sin(a) * v), .014, "Interior", n=6, closed=True))
    m.add(G.tube([c, c + [0, .26, -.07]], .028, "Interior", n=8))
    m.add(G.tube([c - .15 * u, c + .15 * u], .012, "Interior", n=6))
    if not driver:
        return m
    m.add(G.blob((x, ys - .09, zs + .26), (.185, .12, .29), "Suit", e=2.6, n=nb, R=G.rot("x", .30)))
    for sgn in (-1, 1):
        m.add(G.tube([(x + sgn * .09, ys - .02, zs + .03), (x + sgn * .12, ys + .42, zs + .09)], .075, "Suit", n=8))
        sh = np.array([x + sgn * .19, ys - .17, zs + .47])
        hand = c + .165 * (sgn * np.cos(.3) * u + np.sin(.3) * v) + [0, -.02, 0]
        el = (sh + hand) / 2 + [sgn * .05, -.02, -.10]
        m.add(G.tube(G.bspline([sh, el, hand], 7), np.linspace(.05, .036, 7), "Suit", n=8))
        m.add(G.blob(hand, (.04, .045, .04), "Glove", n=(6, 10)))
    hc = np.array([x, ys - .19, zs + .64])
    m.add(G.tube([hc + [0, .0, -.16], hc + [0, .0, -.04]], .052, "Suit" if driver == "helmet" else "Skin", n=8))
    if driver == "helmet":
        m.add(G.blob(hc, (.122, .138, .128), "Helmet", n=nb))
        m.add(G.blob(hc + [0, .05, .012], (.108, .10, .055), "Visor", e=2.6, n=nb))
    else:
        m.add(G.blob(hc, (.082, .098, .108), "Skin", n=nb))
        m.add(G.blob(hc + [0, -.004, .05], (.089, .104, .066), "Cap", e=2.4, n=nb))
        m.add(G.blob(hc + [0, .115, .052], (.072, .06, .007), "Cap", e=2.6, n=(6, 12)))
        m.add(G.blob(hc + [0, .082, .012], (.074, .022, .021), "Visor", e=3., n=(6, 12)))
    return m


def wing(span, chord, thick=.11, camber=.05, mat="Carbon", endplate=(.20, .075), lod=0, bow=0.):
    """Inverted aerofoil about its hinge (30 % chord) at the origin, leading edge towards +Y."""
    nt = 40 if lod == 0 else 14
    t = np.linspace(0, 2 * PI, nt)
    xc = .5 * (1 + np.cos(t))
    yt = 5 * thick * (.2969 * np.sqrt(xc) - .126 * xc - .3516 * xc ** 2 + .2843 * xc ** 3 - .1036 * xc ** 4)
    z = (-camber * 4 * xc * (1 - xc) + np.where(t < PI, 1, -1) * yt) * chord
    y = (.3 - xc) * chord
    u = np.linspace(-1, 1, 25 if lod == 0 else 7)
    P = np.stack([np.broadcast_to(u[:, None] * span / 2, (len(u), nt)), np.broadcast_to(y, (len(u), nt)),
                  z[None] + bow * (u[:, None] ** 2)], -1)
    m = G.grid(P, mat)
    if endplate:
        for sgn in (-1, 1):
            m.add(G.blob((sgn * span / 2, -.2 * chord, bow + .01), (.006, endplate[0], endplate[1]), mat, e=5., n=(10, 20)))
    return m


def mirror(p, base, mat="Paint", r=(.085, .05, .055)):
    """Right-hand mirror at p on a stalk from base (mirror the mesh for the left)."""
    m = G.blob(p, r, mat, e=2.6, n=(10, 16))
    m.add(G.tube(G.bspline([base, (np.array(base) + p) / 2 + [0, 0, -.01], np.array(p) - [.02, 0, .02]], 6), .013, "TrimBlack", n=6))
    return m.both()


def lamp_unit(p, r, front=True, emit="HeadEmit", ring="Chrome", depth=.03):
    """Round lamp at p looking along +Y (front) or -Y: bezel ring and domed lens."""
    m = G.lathe([(-depth, r * 1.16), (.004, r * 1.16), (.008, r * 1.08), (.002, r)], ring, 24, "y")
    m.add(G.lathe([(.002, r), (.002 + .22 * r, .82 * r), (.002 + .36 * r, .5 * r), (.002 + .42 * r, 0.)], emit, 24, "y"))
    if not front:
        m = m.moved(R=G.rot("z", PI))
    return m.moved(t=p)


def exhaust(p, r=.045, L=.22, out=.03):
    """Tailpipe ending at p (opening faces -Y)."""
    y = p[1] - out
    m = G.lathe([(y + L, r * .92), (y + .012, r), (y, r - .003), (y, r - .003), (y, r - .008)], "Exhaust", 24, "y")
    m.add(G.lathe([(y, r - .008), (y + L * .7, r - .008), (y + L * .7, r - .008), (y + L * .7, 0.)], "ExhaustInner", 24, "y"))
    return m.moved(t=(p[0], 0, p[2]))


def slab(ys, half, z0, z1, mat, b=.006):
    """Flat plate following a plan outline: stations ys with half widths half (splitters, diffuser floors)."""
    ys, half = np.asarray(ys, float), np.maximum(np.asarray(half, float), 1e-4)
    bb = np.minimum(b, half * .45)
    loop = lambda w, q: np.array([(-w + q, z0), (-w, z0 + b), (-w, z1 - b), (-w + q, z1), (w - q, z1), (w, z1 - b), (w, z0 + b), (w - q, z0)])
    P = np.stack([np.column_stack([l[:, 0], np.full(8, y), l[:, 1]]) for y, l in ((y, loop(w, q)) for y, w, q in zip(ys, half, bb))])
    return G.grid(P, mat, closed_v=True)
