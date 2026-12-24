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
    ys = np.linspace(1.375, .35, 48); hw = env.side(ys, np.full(48, 1.165), .020)
    G = A([[(u * w, y, float(env.top(u * w, y, .013))) for u in np.linspace(-1, 1, 41)] for y, w in zip(ys, hw)])
    obs.append(g.make(ctx, 'P992_Headliner', *mv(g.loft(G, flip=False)), mat='InteriorAlcantara', sharp=None))
    # pillar and cant-rail trims
    b = g.Bag()
    def rail(yz, w, t):
        yz = g.spline(np.c_[A(yz), np.zeros(len(yz))], step=.03)[:, :2]
        x = env.side(yz[:, 0], np.maximum(yz[:, 1], .86), .020) - t
        for s in (-1, 1):
            C = np.stack([s * x, yz[:, 0], yz[:, 1]], 1)
            for i, c in enumerate(C):
                C[i, 2] = min(c[2], float(env.top(abs(c[0]), c[1], .013)) - w * .6 - .004)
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
        n = 72; ys = np.linspace(1.955, .73, n)
        t = np.linspace(0, 1, 40)
        prof = g.pchip([0, .06, .13, .22, .36, .46, .54, .62, .8, 1], A([(.004, .852), (.028, .862), (.046, .846), (.048, .805), (.030, .72), (.030, .645), (.078, .612), (.066, .575), (.040, .42), (.030, .23)]))(t)
        G = []
        for y in ys:
            w0 = float(env.side(min(y, 1.70), .86, .016)); arm = np.exp(-((y - 1.16) / .33) ** 4)
            row = []
            for o, z in prof:
                e = o if z > .70 or z < .5 else .034 + (o - .034) * arm
                row.append((s * (w0 - e), y, min(z, float(env.top(w0 - e, y, .030)))))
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
    f = g.param(lambda P: np.stack([-P[:, 0], P[:, 1], env.top(P[:, 0], P[:, 1], .017)], 1), 2e-3)      # sensor pod on screen, overhead console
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
    """Parcel shelf under the rear glass; the engine cover behind y=-0.34 belongs to details."""
    yy = np.linspace(.238, -.350, 46); us = np.linspace(-1, 1, 61)
    design = g.pchip([-.35, -.20, -.05, .08, .17, .215, .238], [.985, .985, .975, .960, .946, .932, .900])
    G = []
    for y in yy:
        w = float(np.interp(y, [-.35, -.1, .05, .24], [.500, .530, .560, .600])); x = us * w
        z = np.minimum(design(y) + .010 * (1 - us ** 2), env.top(x, y, .034)); G.append(np.stack([x, 0 * x + y, z], 1))
    G = A(G)
    for _ in range(3):
        G[1:-1] = (G[:-2] + 2 * G[1:-1] + G[2:]) / 4
    obs = [g.make(ctx, 'P992_RearDeck_Shelf', *mv(g.loft(G, flip=False)), mat='InteriorAlcantara', sharp=None)]
    st = g.Bag()                                                   # piped front edge and twin seam
    for k, r in ((3, .0035), (6, .0011), (8, .0011)):
        st.add(g.tube(G[k] + [0, 0, .0008], r, seg=8, step=.012))
    obs.append(st.make(ctx, 'P992_RearDeck_Piping', 'InteriorBlack', sharp=None))
    sp = g.Bag(); fr = g.Bag()                                       # speaker grilles in the shelf corners
    for s in (-1, 1):
        k = 15; c = G[k, 30 + s * 21]; e1 = g.unit(G[k, 30 + s * 21 + 2] - c); e2 = g.unit(G[k - 2, 30 + s * 21] - c); n = np.cross(e1, e2)
        if n[2] < 0:
            e1, n = -e1, -n
        f = g.plane(c + n * .001, e1, e2)
        fr.add(g.panel(g.domain(g.rrect(0, 0, .150, .100, .035), [g.rrect(0, 0, .136, .086, .029)]), f, .004, .003, .0035, .005))
        sp.add(g.panel(g.domain(g.rrect(0, 0, .137, .087, .029)), f, .0022, .002, .02, .008))
    return obs + [fr.make(ctx, 'P992_RearDeck_SpeakerRings', 'PlasticBlack'), sp.make(ctx, 'P992_RearDeck_SpeakerMesh', 'MeshGrille', sharp=None)]


def build(ctx, env, rig):
    return shell(ctx, env) + doors(ctx, env) + mirror(ctx, env) + rear_deck(ctx, env)
