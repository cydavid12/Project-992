"""Hair and headwear: a soft inner mass plus loose tapered locks that break the outline. Pure numpy."""
import numpy as np
import people_core as K

LOCK = {"crop": (.010, .3), "short": (.022, .6), "wavy": (.036, .9), "bald": (.010, .2), "curly": (.024, 1.), "bob": (.045, .30), "long": (.085, .30), "bun": (.026, .5), "pony": (.034, .5)}      # length m, looseness


def hair_fields(v, H, h, hc, wide, zn, detail):
    P = lambda *q: hc+np.array(q)*h
    r_ = lambda *q: np.array(q)*h
    st, hat = v["hair"], v["hat"]; covered = hat in ("beanie", "hood", "helmet", "moto"); sd = v["shape"]*1.3; out = {}
    cap = K.union([K.ellipsoid(P(0, -.06, .14), r_(.335*wide, .42, .36)), K.ellipsoid(P(0, -.12, -.05), r_(.31*wide, .33, .33))], .1*h)
    fc = .47+.02*np.sin(sd); face = K.ellipsoid(P(0, fc, -.20), r_(.285+.015*np.sin(sd*2), .40, .47+.03*np.cos(sd)))
    ha = .010 if covered or hat in ("cap", "sunhat") else {"crop": .020, "short": .040, "wavy": .070, "bald": .010, "curly": .11, "bob": .045, "long": .040, "bun": .030, "pony": .028}[st]
    extra = []
    if st == "bob":
        extra = [K.ellipsoid(P(0, -.10, -.06), r_(.375, .40, .42))]
    elif st == "long":
        ln = -.75-.13*(v["shape"] % 4)
        extra = [K.ellipsoid(P(0, -.11, -.04), r_(.365, .39, .42)), K.limb(P(0, -.24, -.05), P(0, -.43, ln), (0, .5, 1), (.31*h, .27*h, .15*h), .55, (0, 1, 0))]
    elif st == "bun":
        extra = [K.ellipsoid(P(0, -.47, .24-.25*(v["shape"] % 2)), r_(.16, .14, .15))]
    elif st == "pony":
        extra = [K.limb(P(0, -.40, .20), P(0, -.60, -.62), (0, .12, .5, 1), (.055*h, .10*h, .095*h, .03*h), bow=(0, -.08*h, 0))]
    elif st == "curly" and v["fem"] > .5:
        extra = [K.ellipsoid(P(0, -.10, .02), r_(.44, .47, .46))]
    if covered and st in ("bun", "curly"):
        extra = []
    low = {"bob": -.36, "long": -1.15}.get(st, -.34 if st == "curly" and v["fem"] > .5 else -.24); ex = K.union(extra, .06*h) if extra else None; part = .10*(1 if v["shape"] % 2 else -1)

    def clump(q):
        th = np.arctan2(q[:, 0]-part, q[:, 1]+.10); a = np.sin(9*th+2.0*np.sin(q[:, 2]*7+sd)+sd)+.6*np.sin(17*th+3*np.sin(q[:, 2]*5)+q[:, 1]*6)
        return a*(.030 if st in ("curly", "wavy") else .008 if st in ("crop", "bald") else .017)+(.03*np.sin(q[:, 0]*21+sd)*np.sin(q[:, 1]*23)*np.sin(q[:, 2]*22+sd) if st == "curly" else 0)

    def hairf(p):
        q = (p-hc)/h; d = cap(p)-ha*h*(.7+.6*K.smoothstep(-.1, .4, q[:, 2])+.25*K.smoothstep(.1, .4, q[:, 1]))
        d = K.smax(d, (-.27-q[:, 2]+.25*np.maximum(q[:, 1], 0))*h, .03*h)
        if ex is not None:
            d = K.smin(d, ex(p), .06*h)
        c = clump(q) if detail else 0; d = d+c*h
        d = K.smax(d, -face(p)+c*h*.8, .012*h)
        if st == "bald":
            d = K.smax(d, (q[:, 2]-.16-.25*np.maximum(-q[:, 1]-.1, 0))*h, .03*h)
        if st not in ("bob", "long") and not (st == "curly" and v["fem"] > .5):          # clear the ears
            d = K.smax(d, -K.ellipsoid(P(0, .05, -.10), r_(.9, .13, .17))(p), .02*h)
        d = K.smax(d, (low-q[:, 2]+(.05*np.sin(q[:, 0]*24+sd) if detail else 0))*h, .02*h)
        return K.smax(d, (q[:, 2]-.20-.10*q[:, 1])*h, .02*h) if hat in ("cap", "sunhat", "helmet", "moto", "beanie") else d
    if hat != "moto" or st in ("long", "bob", "pony"):
        out["hair"] = (hairf, "Hair", "hair", P(-.60, -.95, min(low, -.72 if st == "pony" else low)-.08), P(.60, .56, .70))
    head = lambda f, mat, lo, hi, tag="head": out.__setitem__("hat", (f, mat, tag, P(*lo), P(*hi)))
    if hat == "beanie":
        sl = .05*(v["shape"] % 3)

        def bean(p):
            q = (p-hc)/h; c = K.smin(cap(p)-.050*h, K.ellipsoid(P(0, -.14-sl, .34+sl*.5), r_(.27, .29, .20+sl))(p), .1*h); d = K.smax(c, (.13+.12*q[:, 1]-q[:, 2])*h, .02*h)
            d = K.smin(d, K.smax(cap(p)-.078*h, (np.abs(q[:, 2]-.12*q[:, 1]-.18)-.075)*h, .025*h), .010*h)
            return d+(h*(.005*np.sin(34*np.arctan2(q[:, 0], q[:, 1]))+.008*np.sin(q[:, 0]*13+sd)*np.sin(q[:, 1]*12)*np.sin(q[:, 2]*14)) if detail else 0)
        head(bean, "Knit", (-.5, -.75, -.05), (.5, .5, .72))
    elif hat in ("cap", "sunhat"):
        wdb = hat == "sunhat"

        def capf(p):
            q = (p-hc)/h; d = K.smax(cap(p)-.045*h, (.17-q[:, 2])*h, .02*h)
            if wdb:
                a = np.hypot(q[:, 0], q[:, 1]+.05); br = np.hypot(np.maximum(a-.74, 0), q[:, 2]-.20+.10*np.maximum(a-.42, 0)+.03*np.sin(2*np.arctan2(q[:, 0], q[:, 1])+sd))-.018; return K.smin(d, np.maximum(br, .33-a)*h, .02*h)
            brim = np.maximum(np.hypot(q[:, 0]/.30, (q[:, 1]-.30)/.40)-1, 0)*.3; br = np.hypot(brim, q[:, 2]-.215+.35*q[:, 0]**2+.10*np.maximum(q[:, 1]-.3, 0))-.016
            return K.smin(d, np.maximum(br, .2-q[:, 1])*h, .02*h)
        head(capf, "Knit", (-.85, -.9, .02) if wdb else (-.5, -.6, .02), (.85, .82, .66))
    elif hat == "hood":
        hd = K.union([K.ellipsoid(P(0, -.09, .08), r_(.41, .48, .46)), K.limb(P(0, -.12, -.2), P(0, -.12, -.62), (0, 1), (.38*h, .42*h))], .1*h); op = K.ellipsoid(P(0, .56, -.10), r_(.29, .50, .44))
        head(lambda p: K.smax(K.smax(hd(p)+(.010*h*np.sin(p[:, 2]*70+3*np.sin(p[:, 0]*30)) if detail else 0), -(hd(p)+.05*h), .01*h), -op(p), .02*h), "Outer", (-.62, -.75, -.95), (.62, .55, .66), "hair")
    elif hat in ("helmet", "moto"):
        full = hat == "moto"

        def helm(p):
            q = (p-hc)/h; d = cap(p)-(.13 if full else .095)*h; lowz = np.where(q[:, 1] > .12, .20 if not full else .19, -.30 if full else .02+.1*q[:, 1])
            d = K.smax(d, (lowz-q[:, 2])*h, .05*h)
            return d if full else K.smax(d, (.030-np.abs(np.abs(q[:, 0])-.13)-.4*np.maximum(.34-q[:, 2], 0))*h, .02*h)         # vents
        head(helm, "Paint", (-.6, -.75, -.35), (.6, .6, .75))
    return out


def locks(v, V, f, hc, h, lod):
    """Tapered ribbons growing out of the hair surface. Returns verts[N,3], quads, tint[N]."""
    st = v["hair"]; ln, loose = LOCK[st]; n = {0: 620, 1: 170}.get(lod, 0)
    if not n or st in ("crop", "bald") and lod or len(V) < 40:
        return None
    if v["hat"] in ("beanie", "hood", "helmet", "moto", "cap", "sunhat"):
        n //= 2; ln = min(ln, .09)
    r = np.random.default_rng([v["shape"], 91]); q = (V-hc)/h; g, _ = K.grad(f, V, .003); N = K.unit(g)
    edge = (N[:, 2] < -.55)+(q[:, 1] > .15)*(np.abs(N[:, 1]) > .5); w = 1+3.*edge if st not in ("long", "bob") else 1+2.*(N[:, 2] < -.45)-.93*(q[:, 1] > .12)*(q[:, 2] < .22); w[N[:, 2] < -.9] = 0
    if v["hat"] != "none":
        w = w*(q[:, 2] < .05)
    if w.sum() < 5:
        return None
    ix = r.choice(len(V), n, p=w/w.sum()); p, nn, qq = V[ix], N[ix], q[ix]; crown = np.array([0, -.12, .45]); away = qq-crown
    dirs = np.stack([away[:, 0], away[:, 1]*(1-.4*(qq[:, 1] > 0)), -.25-1.6*np.clip(.25-qq[:, 2], 0, 1)], 1); dirs[qq[:, 2] > .2, 0] += .35*np.sign(v["shape"] % 2-.5)
    side = K.smoothstep(.36, .10, qq[:, 2])[:, None]; dirs = dirs*(1-side)+np.stack([.10*away[:, 0], .10*away[:, 1], -np.ones(n)], 1)*side      # past the crown everything hangs
    if st == "curly":
        dirs = r.normal(0, 1, dirs.shape)
    if st in ("bun", "pony"):
        dirs = np.stack([-qq[:, 0], -np.ones(n)*.8, .3-qq[:, 2]], 1) if st == "bun" else np.where(qq[:, 1:2] < -.42, [0, -.12, -1.], np.stack([-qq[:, 0], -np.ones(n)*.8, .2-qq[:, 2]], 1))
    d = K.unit(dirs)+r.normal(0, .16*loose+.05, dirs.shape); d = K.unit(d-(d*nn).sum(1, keepdims=True)*nn*.92); L = ln*r.uniform(.5, 1.25, n)*v["height"]/1.72; L = np.minimum(L, .04+np.maximum(p[:, 2]-hc[2]+1.2*h, 0))
    s = K.unit(np.cross(d, nn)+r.normal(0, .25, d.shape)); wd = (.0030 if lod == 0 else .0060)*r.uniform(.6, 1.4, n)*(1.5 if st in ("long", "bob", "wavy", "curly") else 1)
    rows = []; lift = r.uniform(.0, .16, n)*loose; curl = r.normal(0, .18, n)*(1 if st != "curly" else 3.)
    for i, (t, a) in enumerate(((0, .8), (.35, 1.), (.7, .75), (1., .12))):
        c = p-nn*.004+(d*t+nn*(lift*t*(1.4-t))[:, None]+s*(curl*t*t)[:, None]+np.array([0, 0, -1.])*(t*t*.45*(st != "curly"))) * L[:, None]
        rows += [c-s*(wd*a)[:, None], c+s*(wd*a)[:, None]]
    W = np.stack(rows, 1).reshape(-1, 3); b = np.arange(n)[:, None]*8; Q = np.concatenate([b+np.array([[i, i+1, i+3, i+2]]) for i in (0, 2, 4)])
    return W, Q, np.repeat(r.uniform(.72, 1.45, n), 8)*np.tile(np.repeat([.75, .95, 1.08, 1.15], 2), n)
