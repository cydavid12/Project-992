"""Rear carbon roll cage: hoop, X brace, gusset frames, rear stays (owned by w06)."""
import numpy as np
import interior_geo as g

A = np.array
Y0 = .630


def build(ctx, env, rig):
    r = .0205; obs = []; b = g.Bag(); st = .012
    tx = .405; tz = float(env.top(tx, Y0, .018)) - r - .010
    cz = float(env.top(0, Y0, .018)) - r - .012
    zs = A([.20, .45, .70, .86]); xs = np.minimum(env.side(np.full(4, Y0), np.clip(zs, .86, 1.2), .02) - r - .012, A([.60, .61, .62, .64]))
    x105 = float(env.side(Y0, 1.05, .02)) - r - .010
    R = [(xs[0], zs[0]), (xs[1], zs[1]), (xs[2], zs[2]), (xs[3], zs[3]), (x105, 1.05), ((x105 + tx) / 2 + .030, tz - .032), (tx, tz), (.20, (tz + cz) / 2 + .003)]
    hoop = [(x, Y0, z) for x, z in R] + [(0, Y0, cz)] + [(-x, Y0, z) for x, z in R[::-1]]
    b.add(g.tube(hoop, r, seg=24, step=st))
    X0 = A([0, Y0 - .012, .915])                       # crossing of the X
    top = lambda s: A([s * .372, Y0, tz - .004]); bot = lambda s: A([s * .43, Y0 - .02, .46])
    xb = []
    for s in (-1, 1):
        d = -s
        xb.append(g.tube([top(s), X0, bot(d)], r * .95, seg=28, step=st, smooth_path=False))
        for e in (top(s), bot(d)):                                   # laminate wrap thickening into the crossing
            k = g.unit(e - X0); xb.append(g.tube([X0, X0 + k * .035, X0 + k * .085, X0 + k * .15], r * A([1.32, 1.24, 1.08, .93]), seg=28, step=st))
        b.add(g.tube([(s * .200, Y0, cz - .006), (s * .196, Y0 - .004, X0[2] + (tz - X0[2]) * .55)], r * .72, seg=18, step=st))          # upper struts
        # rear stays to the strut towers
        y2 = .20; z2 = .800; x2 = .485
        P = [A([s * (tx + .035), Y0 - .01, tz - .012])] + [A([s * x, y, z]) for x, y, z in ((.450, .50, 1.045), (.468, .34, .925), (x2, y2, z2))]
        for p in P[1:]:
            p[2] = min(p[2], float(env.top(p[0], p[1], .02)) - r)
        b.add(g.tube(P, r * .95, seg=22, step=st))
    b.add(g.tube([(-.60, Y0, .60), (.60, Y0, .60)], r * .9, seg=22, step=st))        # harness bar / cross member
    b.add(g.tube([(-.45, .36, .93), (.10, .50, .80), (.60, Y0 - .02, .66)], r * .6, seg=16, step=st))
    V, F = g.fuse(xb, .0045 if ctx.quality == 'final' else .006, 7)
    obs.append(g.make(ctx, 'P992_Cage_XBrace', V, F, 'Carbon', sharp=None))
    obs.append(b.make(ctx, 'P992_Cage_Tubes', 'Carbon', sharp=50))
    # bonded gusset frames either side of the crossing, with triangular windows
    f = g.plane((0, Y0 - .012, 0), (-1, 0, 0), (0, 0, 1)); w = g.Bag()
    for s in (-1, 1):
        q = A([(.012, .930), (.128, 1.035), (.158, 1.030), (.160, .80), (.160, .700), (.135, .695), (.010, .895)]) * [s, 1]
        h = A([(.052, .915), (.128, .988), (.132, .90), (.132, .800)]) * [s, 1]
        if s < 0:
            q, h = q[::-1], h[::-1]
        w.add(g.panel(g.domain(g.poly(q, 2), [g.poly(h, 2)]), f, .0095, .0095, .008, .0055))
        q = A([(.23, 1.095), (.36, tz + .002), (.205, tz + .010), (.196, 1.09)]) * [s, 1]; h = A([(.232, 1.125), (.300, tz - .020), (.222, tz - .016)]) * [s, 1]
        if s < 0:
            q, h = q[::-1], h[::-1]
        w.add(g.panel(g.domain(g.poly(q, 1), [g.poly(h, 2)]), f, .007, .007, .006, .005))
    obs.append(w.make(ctx, 'P992_Cage_Gussets', 'Carbon', sharp=None))
    c, m = g.Bag(), g.Bag()                              # node collars and bolts
    for s in (-1, 1):
        for p, q in ((top(s), X0),):
            u = g.unit(q - p); c.add(g.tube([p + u * .05, p + u * .105], r * 1.10, seg=22, step=.008, smooth_path=True))
        for z in (.72, .79):
            m.add(g.lathe([(0, .008), (.006, .008), (.0085, .0065), (.0092, .001), (.0092, -.004)], (s * .147, Y0 - .004, z), (0, 1, 0), 20))
            m.add(g.lathe([(0, .008), (.006, .008), (.0085, .0065), (.0092, .001), (.0092, -.004)], (s * .147, Y0 - .020, z), (0, -1, 0), 20))
    obs += [c.make(ctx, 'P992_Cage_Nodes', 'CarbonMatte', sharp=50), m.make(ctx, 'P992_Cage_Bolts', 'BoltMetal')]
    return obs
