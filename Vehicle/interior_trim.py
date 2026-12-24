"""Floor, doors, headliner, pillars, mirror and rear deck (owned by w06)."""
import numpy as np
import interior_geo as g

A = np.array


def mv(v):
    return v[0], v[1]


def shell(ctx, env):
    obs = []
    # tub: floor, tunnel sides, firewall, rear wells, bulkhead in one continuous loft
    P = g.spline([(1.97, 0, .80), (1.97, 0, .55), (1.93, 0, .30), (1.80, 0, .195), (1.50, 0, .185), (1.00, 0, .185), (.74, 0, .19), (.66, 0, .28), (.62, 0, .46), (.52, 0, .53), (.38, 0, .545), (.29, 0, .60), (.25, 0, .75), (.235, 0, .895)], n=80)
    us = np.linspace(-1, 1, 41)
    G = A([[(u * (.72 if z < .5 else min(.72, float(env.side(y, max(z, .86), .02)))), y, z) for u in us] for y, _, z in P])
    obs.append(g.make(ctx, 'P992_Floor_Tub', *mv(g.loft(G, flip=True)), mat='InteriorBlack', sharp=None))
    # headliner
    ys = np.linspace(1.375, .35, 48); hw = env.side(ys, np.full(48, 1.165), .016)
    G = A([[(u * w, y, float(env.top(u * w, y, .013))) for u in np.linspace(-1, 1, 41)] for y, w in zip(ys, hw)])
    obs.append(g.make(ctx, 'P992_Headliner', *mv(g.loft(G, flip=False)), mat='InteriorAlcantara', sharp=None))
    # pillar and cant-rail trims
    b = g.Bag()
    def rail(yz, w, t):
        yz = g.spline(np.c_[A(yz), np.zeros(len(yz))], step=.03)[:, :2]
        x = env.side(yz[:, 0], np.maximum(yz[:, 1], .86), .014) - t
        for s in (-1, 1):
            C = np.stack([s * x, yz[:, 0], yz[:, 1]], 1)
            for i, c in enumerate(C):
                C[i, 2] = min(c[2], float(env.top(abs(c[0]), c[1], .013)) - t * .8)
            b.add(g.tube(C, A([[t, w]] * len(C)), seg=20, step=.02, up=np.cross((s, 0, 0), g.unit(C[-1] - C[0])), power=2.6))
    rail([(1.735, .845), (1.62, .955), (1.50, 1.055), (1.40, 1.125), (1.30, 1.165)], .026, .013)
    rail([(1.32, 1.160), (1.10, 1.185), (.90, 1.180), (.70, 1.160), (.50, 1.110)], .022, .012)
    rail([(.700, .840), (.690, .92), (.665, 1.03), (.640, 1.135)], .044, .012)
    rail([(.50, 1.110), (.32, 1.055), (.14, .985), (.02, .930)], .024, .011)
    obs.append(b.make(ctx, 'P992_Pillar_Trims', 'InteriorAlcantara', sharp=None))
    return obs


def doors(ctx, env):
    obs = []; pad, alc, pl, me = g.Bag(), g.Bag(), g.Bag(), g.Bag()
    for s in (-1, 1):
        n = 60; ys = np.linspace(1.70, .73, n)
        t = np.linspace(0, 1, 40)
        prof = g.pchip([0, .06, .13, .22, .36, .46, .54, .62, .8, 1], A([(.004, .852), (.028, .862), (.046, .846), (.048, .805), (.030, .72), (.030, .645), (.078, .612), (.066, .575), (.040, .42), (.030, .23)]))(t)
        G = []
        for y in ys:
            w0 = float(env.side(y, .86, .016)); arm = np.exp(-((y - 1.16) / .33) ** 4)
            row = []
            for o, z in prof:
                e = o if z > .70 or z < .5 else .034 + (o - .034) * arm
                row.append((s * (w0 + .0 - e), y, z))
            G.append(row)
        pad.add(g.loft(A(G), flip=s > 0))
        w0 = float(env.side(1.2, .86, .016))
        f = g.plane((s * (w0 - .030), 1.2, .69), (0, s, 0), (0, 0, 1))          # inset panel, handle, pull strap
        alc.add(g.panel(g.domain(g.poly([(-.36, -.045), (.32, -.045), (.40, .03), (.36, .06), (-.38, .06)], 3)), f, .008, .02, .010, .010))
        x = s * (w0 - .085)
        pl.add(g.tube([(s * (w0 - .045), 1.42, .640), (x, 1.40, .690), (x, 1.36, .745), (s * (w0 - .048), 1.33, .780)], A([(.013, .020), (.012, .019), (.012, .018), (.012, .018)]), seg=18, up=(0, 1, 0)))
        q = g.spline([(s * (w0 - .035), 1.30, .765), (s * (w0 - .066), 1.27, .768), (s * (w0 - .066), 1.20, .766), (s * (w0 - .035), 1.17, .765)], n=24)
        me.add(g.ribbon(q, np.repeat(A([[-s, 0, 0.]]), 24, 0) + 1e-3, .026, .003))
    obs += [pad.make(ctx, 'P992_Door_Cards', 'InteriorBlack', sharp=None), alc.make(ctx, 'P992_Door_Inserts', 'InteriorAlcantara', sharp=None),
            pl.make(ctx, 'P992_Door_Handles', 'PlasticBlack', sharp=None), me.make(ctx, 'P992_Door_PullStraps', 'InteriorBlack')]
    return obs


def mirror(ctx, env):
    obs = []; y = 1.405; z = float(env.top(0, y, .02)) - .075; c = A([0, y - .035, z])
    n = g.unit(A([-.10, -1, -.03])); r = g.unit(np.cross((0, 0, 1), -n)); u = np.cross(n, r)
    if u[2] < 0:
        r, u = -r, -u
    f = g.plane(c, r, u); f = f if f(A([[0., 0]]))[1][0] @ n > 0 else g.plane(c, -r, u)
    ol = g.poly([(-.118, -.022), (-.06, -.034), (.06, -.034), (.118, -.022), (.124, .015), (.085, .031), (-.085, .031), (-.124, .015)], 3)
    obs.append(g.make(ctx, 'P992_Mirror_Shell', *mv(g.panel(g.domain(ol), f, .004, .034, .004, .005, rb=.030)), mat='PlasticBlack', sharp=None))
    obs.append(g.make(ctx, 'P992_Mirror_Glass', *mv(g.panel(g.domain(ol * .955), f, .0052, .001, .002, .012)), mat='MirrorGlass'))
    b = g.Bag()
    zt = float(env.top(0, 1.44, .012))
    b.add(g.tube([c - n * .025, c - n * .045 + [0, 0, .03], (0, 1.435, zt - .012)], A([.011, .012, .016]), seg=20))
    f = g.param(lambda P: np.stack([-P[:, 0], P[:, 1], env.top(P[:, 0], P[:, 1], .013)], 1), 2e-3)      # sensor pod on screen, overhead console
    def dn(P):
        X, N = f(P); return X, np.where(N[:, 2:] > 0, -N, N)
    pod = g.panel(g.domain(g.poly([(-.10, 1.36), (.10, 1.36), (.085, 1.44), (.05, 1.505), (-.05, 1.505), (-.085, 1.44)], 3)), dn, .034, 0, .035, .008)
    con = g.panel(g.domain(g.rrect(0, 1.275, .235, .15, .035)), dn, .022, 0, .022, .009)
    for q in (pod, con):
        b.add(q)
    obs.append(b.make(ctx, 'P992_Overhead_Console', 'PlasticBlack', sharp=None))
    v = g.Bag()
    for s in (-1, 1):
        v.add(g.panel(g.domain(g.rrect(s * .315, 1.315, .30, .115, .02)), dn, .016, 0, .010, .011))
    obs.append(v.make(ctx, 'P992_Sun_Visors', 'InteriorAlcantara', sharp=None))
    return obs


def rear_deck(ctx, env):
    """Parcel shelf and engine-side panel seen through the rear window."""
    obs = []; yy = g.pchip([0, .10, .30, .42, .55, 1], [.235, .20, .02, -.10, -.19, -.555])
    design = g.pchip([-.6, -.12, -.02, .10, .20, .235], [2, 2, .965, .952, .925, .90])
    def fn(P):
        """u -1..1, v 0 front .. 1 rear."""
        y = yy(P[:, 1]); w = np.interp(y, [-.6, -.3, 0, .24], [.435, .465, .505, .575]); x = P[:, 0] * w
        z = np.minimum(design(y), env.top(x, y, .055)); z = np.minimum(z, .985 + 0 * z)
        # soften the crest
        z2 = np.minimum(design(y + .02), env.top(x, y - .02, .055)); z = np.minimum(z, .4 * z + .6 * np.minimum(z2 + .01, z + .0))
        return np.stack([-x, y, z], 1)
    nu, nv = 90, 70
    U, V = np.meshgrid(np.linspace(-1, 1, nu), np.linspace(0, 1, nv), indexing='ij')
    pocket = lambda P: np.clip((.030 - np.maximum(np.abs(np.abs(P[:, 0]) - .37) - .22, np.abs(P[:, 1] - .72) * 1.6 - .115)) / .03, 0, 1)
    sf0 = g.param(fn, 2e-3)
    def up(P):
        X, N = sf0(P); return X, np.where(N[:, 2:] < 0, -N, N)
    P = np.stack([U.ravel(), V.ravel()], 1); X, N = up(P); X = X - N * (.016 * np.clip(pocket(P), 0, 1) ** 1.5)[:, None]
    obs.append(g.make(ctx, 'P992_RearDeck_Panel', *mv(g.loft(X.reshape(nu, nv, 3), flip=False)), mat='InteriorBlack', sharp=None))
    M = g.Bag(); rb = g.Bag(); W = lambda u, v, o=0.: (lambda q: q[0][0] + q[1][0] * o)(up(A([[u, v]])))
    for s in (-1, 1):
        q = g.rrect(s * .37, .715, .42, .115, .04)
        M.add(_strip(up, s * .37, .715, .43, .11, -.010))
        for u in (.24, .37, .50):
            rb.add(g.tube([W(s * u, v, o) for v, o in ((.56, -.006), (.60, .010), (.72, .012), (.86, .012), (.97, .004))], A([(.0055, .012)] * 5), seg=14, step=.012, up=(0, 0, 1)))
        # frame around the grille
        lp = A([W(a, b, .001) for a, b in g.rrect(s * .37, .72, .50, .205, .05, 8)]); rb.add(g.tube(lp, .004, seg=10, step=.01, closed=True))
        lid = A([W(a, b, .001) for a, b in g.rrect(s * .80, .75, .25, .36, .05, 8)]); rb.add(g.tube(lid, .0028, seg=8, step=.01, closed=True))
    obs += [M.make(ctx, 'P992_RearDeck_Mesh', 'MeshGrille', sharp=None), rb.make(ctx, 'P992_RearDeck_Ribs', 'PlasticBlack', sharp=None)]
    # weave strands give the mesh real relief
    wv = g.Bag()
    for s in (-1, 1):
        for i in range(17):
            u = s * (.165 + i * .0257)
            wv.add(g.tube([W(u + q, v, -.0085) for q, v in ((-.012, .665), (.012, .775))], .0011, seg=5, step=.02)); wv.add(g.tube([W(u + q, v, -.0085) for q, v in ((.012, .665), (-.012, .775))], .0011, seg=5, step=.02))
    obs.append(wv.make(ctx, 'P992_RearDeck_Weave', 'PlasticBlack', sharp=None))
    # central air-filter housing with clear twin cover, pull tabs
    a, c = W(0, .56), W(0, .97); d = g.unit(c - a); n = np.cross((1, 0, 0), d); n = n if n[2] > 0 else -n
    hs, cl = g.Bag(), g.Bag(); o = (a + c) / 2 + n * .002; L = np.linalg.norm(c - a)
    f = g.plane(o, np.cross(d, n), d); nn = f(A([[0., 0]]))[1][0]; f = f if nn @ n > 0 else g.plane(o, -np.cross(d, n), d)
    hs.add(g.panel(g.domain(g.rrect(0, 0, .148, L * .96, .022), [g.rrect(0, .012, .112, L * .74, .014)]), f, .024, .03, .014, .005))
    hs.add(g.panel(g.domain(g.rrect(0, .012, .114, L * .75, .014)), f, -.004, .02, .004, .012))
    for s in (-1, 1):
        cl.add(g.tube([o + np.cross(d, n) * s * .030 + d * t * L * .36 + d * .012 + n * .010 for t in (-1, -.5, 0, .5, 1)], .0215, seg=28, step=.012))
    hs.add(g.lathe([(0, .016), (.016, .016), (.019, .013), (.020, .004)], o + n * .002, n, 32))
    obs += [hs.make(ctx, 'P992_RearDeck_FilterHousing', 'PlasticBlack', sharp=45), cl.make(ctx, 'P992_RearDeck_FilterCover', 'GlassClear', sharp=None)]
    tb = g.Bag()
    for s in (-1, 1):
        q = A([W(s * .80, v, o) for v, o in ((.56, .003), (.60, .010), (.68, .011), (.75, .004))]); q = g.spline(q, n=20)
        tb.add(g.ribbon(q, np.repeat(n[None], 20, 0), .024, .003))
    obs.append(tb.make(ctx, 'P992_RearDeck_Tabs', 'InteriorAlcantara'))
    return obs


def _strip(up, uc, vc, w, h, off):
    U, V = np.meshgrid(np.linspace(uc - w / 2, uc + w / 2, 30), np.linspace(vc - h / 2, vc + h / 2, 8), indexing='ij')
    X, N = up(np.stack([U.ravel(), V.ravel()], 1)); return g.loft((X + N * off).reshape(30, 8, 3))


def build(ctx, env, rig):
    return shell(ctx, env) + doors(ctx, env) + mirror(ctx, env) + rear_deck(ctx, env)
