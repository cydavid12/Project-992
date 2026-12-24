"""Dashboard, instrument hood, console and steering wheel (owned by w06)."""
import math
import numpy as np
import interior_geo as g
from interior_env import DX, WC, WN, WU, WR, RIM_R, RIM_T

A = np.array


def mv(v):
    return v[0], v[1]


def dash_surface(env):
    k = A([0, .10, .22, .32, .37, .405, .44, .475, .52, .60, .72, .86, 1.0])
    prof = g.pchip(k, A([(1, .846), (.80, .862), (.45, .874), (.12, .882), (.03, .879), (0, .862), (.02, .836), (.06, .805), (.06, .770), (0, .725), (.06, .640), (.22, .54), (.48, .42)]))

    def fn(P):
        """u: -1..1 across, v: 0 windscreen .. 1 knee."""
        u, v = P[:, 0], P[:, 1]
        q = prof(np.clip(v, 0, 1)); x0 = u * .66
        yf = 1.995 - .235 * np.abs(u) ** 2.4; ye = 1.600 + .012 * np.cos(u * 3)
        y = ye + (yf - ye) * q[:, 0]; z = q[:, 1] + .006 * (1 - u * u)
        hx = (x0 - DX) / .185                                   # instrument hood
        hb = np.exp(-np.abs(hx) ** 3.2); fr = np.clip(1 - np.abs(v - .33) / .30, 0, 1); fr = fr * fr * (3 - 2 * fr)
        z = z + .036 * hb * fr; y = y - .055 * hb * np.exp(-((v - .355) / .085) ** 2) + .035 * hb * np.exp(-((v - .47) / .055) ** 2)
        side = env.side(np.clip(y, 1.1, 1.78), np.clip(z, .86, .95), .012) - .24 * np.clip(y - 1.78, 0, 1)
        x = u * np.minimum(side, .705)
        z = np.minimum(z, env.top(x, y, .022))
        return np.stack([x, y, z], 1)
    return fn


def on(fn, off=0.):
    s = g.param(lambda P: fn(P), 1e-3)
    def f(P):
        X, N = s(P); N = np.where((N[:, 2:] < 0) & (P[:, 1:] < .36), -N, N); return X + N * off, N
    return f


def dashboard(ctx, env):
    hi = ctx.quality == 'final'; obs = []; fn = dash_surface(env)
    nu, nv = (220, 130) if hi else (140, 90)
    U, V = np.meshgrid(np.linspace(-1, 1, nu), np.linspace(0, 1, nv), indexing='ij')
    G = fn(np.stack([U.ravel(), V.ravel()], 1)).reshape(nu, nv, 3)
    flip = np.cross(G[nu // 2 + 1, 10] - G[nu // 2, 10], G[nu // 2, 11] - G[nu // 2, 10])[2] < 0
    obs.append(g.make(ctx, 'P992_Dash_Main', *g.loft(G, flip=flip)[:2], mat='InteriorBlack', sharp=None))
    # stitched seam following the hood edge
    us = np.linspace(-.97, .97, 260); st = g.Bag()
    for dv in (.292, .304):
        X = fn(np.stack([us, 0 * us + dv], 1)) + [0, 0, .0006]
        st.add(g.tube(X, .0011, seg=6, step=.006))
    obs.append(st.make(ctx, 'P992_Dash_Seams', 'TrimBlack', sharp=None))
    # top speaker / defroster grilles
    P0 = lambda x, y: A([x, y, float(np.interp(0, [0], [0]))])
    zt = lambda x, y: _height(fn, x, y)
    sl, mesh = g.Bag(), g.Bag()
    for s in (-1, 1):
        for i in range(13):
            x = s * (.070 + i * .0115); y0, y1 = 1.730 + .02 * abs(i - 6) / 6, 1.835 - .02 * abs(i - 6) / 6
            ys = np.linspace(y0, y1, 9); X = np.stack([0 * ys + x, ys, [zt(x, y) + .0012 for y in ys]], 1)
            sl.add(g.tube(X, A([[.0032, .0026]] * 9), seg=8, step=.014, up=(0, 0, 1)))
        xs = np.linspace(.055, .222, 14) * s; ys = np.linspace(1.722, 1.842, 8)
        Gm = A([[(x, y, zt(x, y) + .0006) for y in ys] for x in xs]); mesh.add(g.loft(Gm, flip=s < 0))
    for x0, x1 in ((-.52, -.10), (.10, .52)):
        xs = np.linspace(x0, x1, 40); ys = [1.915 - .22 * (abs(x) / .62) ** 2.3 for x in xs]
        for dy in (0, .012, .024):
            sl.add(g.tube([(x, y - dy, zt(x, y - dy) + .001) for x, y in zip(xs, ys)], A([[.0035, .0022]] * 40), seg=8, step=.02, up=(0, 0, 1)))
    obs += [sl.make(ctx, 'P992_Dash_TopGrille', 'PlasticBlack', sharp=None), mesh.make(ctx, 'P992_Dash_TopGrilleMesh', 'MeshGrille', sharp=None)]
    # stopwatch pod
    c = A([0, 1.735, zt(0, 1.735) - .004]); b = g.Bag()
    prof = [(.062, 0), (.060, .005), (.052, .010), (.046, .016), (.045, .024), (.0445, .034), (.041, .044), (.033, .052), (.020, .057), (.0, .0585)]
    b.add(g.lathe(prof, c, (0, .06, 1), 56)); obs.append(b.make(ctx, 'P992_Dash_StopwatchPod', 'InteriorBlack', sharp=None))
    ax = g.unit(A([0, -1, .42])); f = c + [0, -.024, .034]; b = g.Bag()
    b.add(g.lathe([(.0385, -.02), (.0385, .003), (.0372, .005), (.035, .0045), (.0345, .001)], f, ax, 56)); obs.append(b.make(ctx, 'P992_Dash_StopwatchBezel', 'BoltMetal'))
    b = g.Bag().add(g.lathe([(0, .0015), (.0345, .0015)], f, ax, 56)); obs.append(b.make(ctx, 'P992_Dash_StopwatchFace', 'DecalBlack'))
    # curved instrument displays with analogue tachometer
    q = A([DX, 1.625, .820]); up = g.unit(A([0, .26, 1])); pl = g.plane(q, (1, 0, 0), up)
    scr = g.panel(g.domain(g.rrect(0, 0, .33, .088, .012)), pl, .002, .012, .003, .012)
    obs.append(g.make(ctx, 'P992_Dash_Displays', *mv(scr), mat='DecalBlack'))
    n = np.cross((1, 0, 0), up); b = g.Bag().add(g.lathe([(.053, -.01), (.0535, .010), (.052, .013), (.049, .012), (.0465, .004)], q, n, 64))
    obs.append(b.make(ctx, 'P992_Dash_TachBezel', 'BoltMetal'))
    mk = g.Bag()
    for i in range(41):
        a = math.radians(225 - 270 * i / 40); d = A([math.cos(a), 0, 0]) + up * math.sin(a); L = .007 if i % 4 == 0 else .0035
        mk.add(g.box(q + d * (.0445 - L / 2) + n * .0035, (L, .0016 if i % 4 else .0024, .0006), .0002, np.stack([d, np.cross(n, d), n])))
    d = A([math.cos(1.9), 0, 0]) + up * math.sin(1.9); mk.add(g.tube([q + n * .006, q + d * .04 + n * .006], A([.0012, .0005]), seg=8))
    obs.append(mk.make(ctx, 'P992_Dash_TachMarks', 'PlateSilver'))
    # centre screen, carbon trim strip, toggles and vents
    up = g.unit(A([0, .12, 1])); f = g.plane((.115, 1.611, .824), (1, 0, 0), up)
    obs.append(g.make(ctx, 'P992_Dash_CentreScreen', *mv(g.panel(g.domain(g.rrect(0, 0, .285, .088, .010)), f, .003, .02, .003, .012)), mat='DecalBlack'))
    f = g.plane((.215, 1.588, .764), (1, 0, 0), up)
    obs.append(g.make(ctx, 'P992_Dash_TrimStrip', *mv(g.panel(g.domain(g.rrect(.0, 0, .84, .017, .007)), f, .0045, .02, .005, .006)), mat='Carbon'))
    b, w = g.Bag(), g.Bag()
    for i in range(5):
        b.add(g.box((.03 + i * .034, 1.575, .742), (.027, .028, .010), .003))
    for cx, wv in ((.03, .105), (.145, .105), (.52, .12), (-.57, .09)):
        fr = g.rrect(0, 0, wv, .050, .009); f = g.plane((cx, 1.580, .706), (1, 0, 0), up)
        w.add(g.panel(g.domain(fr, [g.rrect(0, 0, wv - .010, .040, .006)]), f, .005, .02, .003, .005))
        for k in range(4):
            w.add(g.box((cx, 1.590, .692 + k * .0095), (wv - .012, .022, .0022), .001))
    obs += [b.make(ctx, 'P992_Dash_Toggles', 'BoltMetal'), w.make(ctx, 'P992_Dash_Vents', 'PlasticBlack')]
    # column shroud and stalks (static)
    b = g.Bag().add(g.tube([WC - WN * .035, WC - WN * .10 + [0, 0, -.004], WC - WN * .20 + [0, 0, -.012]], A([(.050, .046), (.056, .056), (.060, .062)]), seg=32, up=WU, power=2.8))
    for s in (-1, 1):
        o = WC - WN * .062
        b.add(g.tube([o + WR * s * .04, o + WR * s * .09 + WU * .006, o + WR * s * .150 + WU * .016 + WN * .004], A([(.006, .008), (.0055, .007), (.0075, .0095)]), seg=14, up=WN))
    obs.append(b.make(ctx, 'P992_Dash_Column', 'PlasticBlack'))
    return obs


def _height(fn, x, y):
    """Dash height at (x, y): invert the parametrisation by a small search."""
    v = np.linspace(.02, .32, 61); u = np.full(61, x / .66)
    for _ in range(3):
        X = fn(np.stack([u, v], 1)); u = np.clip(u + (x - X[:, 0]) / .68, -1, 1)
    X = fn(np.stack([u, v], 1)); o = np.argsort(X[:, 1])
    return float(np.interp(y, X[o, 1], X[o, 2]))


def console(ctx, env):
    obs = []
    ys = g.spline([(1.62, .640), (1.50, .600), (1.36, .560), (1.20, .530), (1.02, .515), (.86, .512), (.74, .500)], n=60)
    sec = [(-1, -.30), (-1, -.05), (-.985, -.018), (-.93, -.004), (-.80, 0), (0, .002), (.80, 0), (.93, -.004), (.985, -.018), (1, -.05), (1, -.30)]
    w = g.pchip([0, .3, .6, 1], [.118, .108, .100, .095])(np.linspace(0, 1, 60))
    G = A([[(a * w[i], y, z + dz) for a, dz in g.spline(np.c_[A(sec), np.zeros(11)], n=40)[:, :2]] for i, (y, z) in enumerate(ys)])
    obs.append(g.make(ctx, 'P992_Console_Main', *mv(g.loft(G, flip=False)), mat='InteriorBlack', sharp=None))
    zc = lambda y: float(np.interp(y, ys[::-1, 0], ys[::-1, 1]))
    sf = g.param(lambda P: np.stack([P[:, 0], P[:, 1], np.interp(P[:, 1], ys[::-1, 0], ys[::-1, 1]) + .003], 1))
    obs.append(g.make(ctx, 'P992_Console_CarbonTrim', *mv(g.panel(g.domain(g.rrect(0, 1.28, .186, .56, .035), [g.rrect(0, 1.43, .125, .14, .018), g.rrect(0, 1.225, .125, .21, .022)]), sf, .0045, .003, .005, .007)), mat='Carbon'))
    obs.append(g.make(ctx, 'P992_Console_Gloss', *mv(g.panel(g.domain(g.rrect(0, 1.43, .124, .139, .018)), sf, .002, .003, .003, .012)), mat='DecalBlack'))
    obs.append(g.make(ctx, 'P992_Console_Tray', *mv(g.panel(g.domain(g.rrect(0, 1.225, .124, .209, .022)), sf, -.012, .02, .012, .008)), mat='Rubber'))
    b = g.Bag()                                                                      # shifter boot, stem, knob
    z = zc(1.41) + .004
    rings = []
    for t in np.linspace(0, 1, 12):
        r = .050 * (1 - t) ** 1.6 + .0165; a = np.linspace(0, 2 * np.pi, 48, endpoint=False); e = 2 / (2 + 3 * (1 - t))
        wr = 1 + .05 * np.sin(a * 6 + 5 * t) * np.sin(t * np.pi)
        rings.append(np.stack([r * wr * np.sign(np.cos(a)) * np.abs(np.cos(a)) ** e, 1.41 + r * wr * np.sign(np.sin(a)) * np.abs(np.sin(a)) ** e + .012 * t, z + .075 * t + 0 * a], 1))
    b.add(g.loft(A(rings), close_v=True)); obs.append(b.make(ctx, 'P992_Console_ShiftBoot', 'InteriorAlcantara', sharp=None))
    c = A([0, 1.424, z + .07]); b = g.Bag().add(g.lathe([(.0165, 0), (.017, .012), (.0185, .024), (.024, .034), (.0275, .047), (.0275, .060), (.024, .070), (.018, .0745), (0, .076)], c, (0, .10, 1), 40))
    obs.append(b.make(ctx, 'P992_Console_ShiftKnob', 'InteriorAlcantara', sharp=None))
    obs.append(g.make(ctx, 'P992_Console_Armrest', *mv(g.tube([(0, 1.07, .535), (0, .96, .552), (0, .80, .550)], A([(.075, .024), (.082, .030), (.080, .030)]), seg=32, up=(0, 0, 1), power=3.2)), mat='InteriorAlcantara', sharp=None))
    return obs


def wheel(ctx, sw):
    obs = []; L = lambda x, y, n=0.: WC + WR * x + WU * y + WN * n
    a = np.linspace(0, 2 * math.pi, 120, endpoint=False)
    path = A([L(RIM_R * math.cos(t), RIM_R * math.sin(t)) for t in a])
    grip = sum(np.exp(-((((a - c + math.pi) % (2 * math.pi)) - math.pi) / .28) ** 2) for c in (math.radians(32), math.radians(148)))
    r = np.stack([.0148 + .0013 * grip, .0172 + .0012 * grip], 1)       # [radial, axial]
    V = []
    seg = 24; ph = np.linspace(0, 2 * math.pi, seg, endpoint=False)
    for t, p, rr in zip(a, path, r):
        o = WR * math.cos(t) + WU * math.sin(t); V.append(p + np.outer(np.cos(ph) * rr[0], o) + np.outer(np.sin(ph) * rr[1], WN))
    G = A(V); obs.append(g.make(ctx, 'P992_Wheel_Rim', G.reshape(-1, 3), g.grid_faces(120, seg, cu=True, cv=True), 'InteriorAlcantara', sw, sharp=None))
    st = g.Bag()                                                           # inner cross-stitching and 12 o'clock band
    for i in range(150):
        t = i / 150 * 2 * math.pi; o = WR * math.cos(t) + WU * math.sin(t); tt = -WR * math.sin(t) + WU * math.cos(t); c = WC + o * (RIM_R - .0152)
        for q in (-1, 1):
            st.add(g.tube([c - WN * .0035 - tt * .0012 * q, c - o * .0006, c + WN * .0035 + tt * .0012 * q], .00045, seg=5, step=.004, caps=False))
    obs.append(st.make(ctx, 'P992_Wheel_Stitching', 'TrimBlack', sw, None))
    tb = np.linspace(math.pi / 2 - .036, math.pi / 2 + .036, 9); G = []
    for t in tb:
        o = WR * math.cos(t) + WU * math.sin(t); G.append(WC + o * RIM_R + np.outer(np.cos(ph) * .0153, o) + np.outer(np.sin(ph) * .0177, WN))
    obs.append(g.make(ctx, 'P992_Wheel_CentreBand', A(G).reshape(-1, 3), g.grid_faces(9, seg, cv=True), 'PlateSilver', sw, sharp=None))
    # dished spokes: single stamped form with openings
    def dish(P):
        rr = np.hypot(P[:, 0], P[:, 1]); d = -.030 + .030 * np.clip((rr - .055) / .115, 0, 1) ** 1.5
        return WC + P[:, :1] * WR + P[:, 1:] * WU + (d - .001)[:, None] * WN
    sf = g.param(dish, 1e-3)
    ang = np.linspace(-.17, .17, 8); R1 = RIM_R - .004
    right = [(R1 * math.cos(t) , R1 * math.sin(t) + .012) for t in ang]
    out = [(.055, -.040), (.105, -.040)] + right + [(.105, .045), (.060, .050)]
    lft = [(-x, y) for x, y in out][::-1]
    low = [(-.040, -.055), (-.034, -.115)] + [(R1 * math.sin(t), -R1 * math.cos(t)) for t in np.linspace(-.25, .25, 7)] + [(.034, -.115), (.040, -.055)]
    ol = A(low + out + [(.03, .062), (-.03, .062)] + lft)
    holes = [g.poly([(-.007, -.150), (.007, -.150), (.010, -.090), (-.010, -.090)], 2)]
    obs.append(g.make(ctx, 'P992_Wheel_Spokes', *mv(g.panel(g.domain(g.poly(ol, 2), holes), sf, .007, .007, .007, .0035)), mat='PlasticBlack', parent=sw, sharp=None))
    pad = g.panel(g.domain(g.poly([(-.046, -.052), (.046, -.052), (.066, -.020), (.066, .030), (.045, .052), (-.045, .052), (-.066, .030), (-.066, -.020)], 3)), g.plane(L(0, 0, -.027), WR, WU), .026, .02, .022, .0045)
    obs.append(g.make(ctx, 'P992_Wheel_Airbag', *mv(pad), mat='InteriorBlack', parent=sw, sharp=None))
    b, k = g.Bag(), g.Bag()
    for s in (-1, 1):
        f = lambda P, s=s: sf(P)
        b.add(g.panel(g.domain(g.rrect(s * .100, .022, .050, .030, .009)), f, .0105, 0, .003, .004))
        for x, y in ((.092, -.024), (.062, -.068)):
            X, N = sf(A([[s * x, y]])); k.add(g.lathe([(.0125, -.004), (.0125, .010), (.0118, .0125), (.0105, .0135), (0, .0135)], X[0], WN, 28))
    b.add(g.lathe([(.0160, .024), (.0165, .0265), (.0155, .0278), (0, .0285)], L(0, .004, -.029), WN, 32))
    obs += [b.make(ctx, 'P992_Wheel_Buttons', 'DecalBlack', sw), k.make(ctx, 'P992_Wheel_Knobs', 'BoltMetal', sw)]
    p = g.Bag()
    for s in (-1, 1):
        q = A([(.060, .000), (.120, -.018), (.142, .000), (.146, .045), (.132, .078), (.112, .070), (.090, .036), (.060, .026)])
        q[:, 0] *= s; q = q if s > 0 else q[::-1]
        p.add(g.panel(g.domain(g.poly(q, 3)), g.plane(L(0, 0, -.040), WR, WU), .002, .002, .002, .004))
    obs.append(p.make(ctx, 'P992_Wheel_Paddles', 'Carbon', sw))
    return obs


def build(ctx, env, rig):
    return dashboard(ctx, env) + console(ctx, env) + wheel(ctx, rig['SteeringWheel'])
