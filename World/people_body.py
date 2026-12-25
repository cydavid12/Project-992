"""Original anonymous people: seeded variants and their layered, skinned meshes. Pure numpy."""
import numpy as np
import people_core as K
from people_hair import hair_fields, locks
from people_motion import BONES, SIDES, skeleton
from people_wear import E_OUT, KINDS, SEASONS, SHAPES, lin, shape_key, variant

CELL = {0: dict(cloth=.0165, head=.0062, hand=.0076, shoe=.0105, bag=.018, hair=.0100),
        1: dict(cloth=.026, head=.0125, hand=.0125, shoe=.017, bag=.028, hair=.018),
        2: dict(cloth=.040, head=.024, hand=.022, shoe=.028, bag=.038, hair=.026)}


# ---------- fields ----------
def fields(v, detail=True):
    H = v["height"]; S = skeleton(v); f, wt = v["fem"], v["weight"]; ch = v["kind"] == "child"
    k = H/1.75; leg = S["thigh_R"][2]
    zc = leg-.055*H                                       # crotch
    zsh = S["uarm_R"][2]; zn = S["neck"][2]; sw = v["shoulder"]
    zs = [zc-.03*H, zc, leg-.005*H, leg+.045*H, .615*H if not ch else .60*H, .665*H, .725*H, zsh-.015*H, zsh+.012*H, zn+.012*H]
    ax = np.array([.070, .088, .094+.010*f, .088+.005*f, .080-.010*f, .084-.008*f, .095*sw-.004*f, .089*sw, .062*sw, .035])*H
    by = np.array([.050, .058, .064+.004*f, .058, .053-.003*f, .057, .066, .058, .046, .034])*H
    cy = np.array([-.008, -.010, -.012, -.006, .000, .000, .000, -.007, -.012, -.014])*H
    fat = np.array([.2, .5, .8, 1, 1.25, 1.05, .7, .3, .15, .12])*wt*.021*H
    ax, by, cy = ax+fat, by+fat*(1.45-.35*f), cy+fat*(.62-.3*f)
    trunk = lambda e, lo=None: K.trunk(zs, ax+e, by+e, cy, 2.35)
    bust = []
    if f > .5 and not ch:
        bust = [K.ellipsoid((s*.042*H, .040*H, .720*H), (.042*H, .034*H-.004*H*(v["outer"] != "none"), .040*H)) for s in (1, -1)]
    R = {}

    def wave(p, amp, lam, seed=0.):
        q = p*(2*np.pi/lam)
        return amp*(np.sin(q[:, 0]*.9+1.7*np.sin(q[:, 2]*.31+seed)+seed)*np.cos(q[:, 1]*.8+seed*2)
                    + .6*np.sin(q[:, 2]*.55+q[:, 0]*.5+q[:, 1]*.7+seed*3))

    def cuffwrinkle(p, z, spread, amp, lam):
        return amp*np.exp(-((p[:, 2]-z)/spread)**2)*np.sin((p[:, 2]+.35*p[:, 1]+.12*np.sin(p[:, 0]*40))*2*np.pi/lam)

    # arms: upper and forearm share a continuous radius profile
    def sleeve(e, end=1.0, cuff=0.):
        fs = []
        for n, s in SIDES:
            a, b, c = S[f"uarm_{n}"], S[f"farm_{n}"], S[f"hand_{n}"]
            m = (1-.16*f+.12*wt)*H
            fs.append(K.limb(a, b, (0, .3, .65, 1), (.0310*m+e, .0290*m+e, .0265*m+e, .0245*m+e)))
            fs.append(K.limb(b, b+(c-b)*end, (0, .25, .8, 1), (.0245*m+e, .0258*m+e, .0190*m+e+cuff*.6, .0178*m+e+cuff)))
            fs.append(K.ellipsoid(a+np.array([-s*.014*H, 0, -.006*H]), np.array([.030, .033, .029])*H*(1-.1*f)+e*.8))
            fs.append(K.limb((s*.020*H, -.016*H, zn-.002*H), a+np.array([-s*.01*H, -.002*H, .006*H]),
                             (0, 1), (.027*H+e*.7, .023*H+e*.8)))
        return K.union(fs, .030*k)

    def legs(e, zend, hem=0.):
        fs = []
        for n, s in SIDES:
            a, b, c = S[f"thigh_{n}"], S[f"shin_{n}"], S[f"foot_{n}"]
            m = (1+.18*wt+.03*f)*H
            a2 = a+np.array([s*.002*H, -.004*H, -.012*H])
            fs.append(K.limb(a2, b, (0, .25, .7, 1), (.0530*m+e, .0490*m+e, .0365*m+e, .0310*m+e), bow=(s*.004*H, .008*H, 0)))
            t = (b[2]-zend)/(b[2]-c[2])
            fs.append(K.limb(b, b+(c-b)*t, (0, .28, .75, 1), (.0310*m+e, .0330*m+e, .0225*m+e+hem*.6, .0200*m+e+hem), bow=(0, -.010*H, 0)))
        return fs

    # ----- skin
    top = H; h = (.158 if ch else .1315)*H; hc = np.array([0, .012*H, top-h/2])
    P = lambda *q: hc+np.array(q)*h
    r_ = lambda *q: np.array(q)*h
    fa = v.get('face', [0]*6); wide = 1-.05*f+.05*min(wt, 1)+.025*fa[0]
    head = [K.ellipsoid(P(0, -.06, .14), r_(.335*wide, .42, .36)), K.ellipsoid(P(0, .10, -.12), r_(.262*wide, .285, .335)),
            K.ellipsoid(P(0, .30-.02*f+.012*fa[1], -.41-.012*fa[2]), r_(.095-.02*f+.012*fa[3], .08, .07))]
    for s in (1, -1):
        head += [K.limb(P(s*.235*wide, -.02, -.20), P(s*.05, .27, -.40), (0, 1), (.075*h, .07*h)),
                 K.ellipsoid(P(s*.175, .245, -.05), r_(.10, .10, .085)),
                 K.limb(P(s*.05, .345, .125), P(s*.21, .275, .115), (0, 1), (.042*h, .035*h))]
    headf = K.union(head, .085*h)
    nose = K.union([K.limb(P(0, .365, .06), P(0, .462+.016*fa[4], -.105-.012*fa[5]), (0, 1), (.026*h, (.043+.004*fa[3])*h)),
                    K.ellipsoid(P(.045, .41, -.12), r_(.036, .045, .03)), K.ellipsoid(P(-.045, .41, -.12), r_(.036, .045, .03))], .04*h)
    sock = K.union([K.ellipsoid(P(s*.137, .43, .028), r_(.085, .085, .052)) for s in (1, -1)], .02*h)
    lids = K.union([K.ellipsoid(P(s*.137, .298, .03), r_(.074, .068, .062)) for s in (1, -1)], .02*h)
    slit = K.union([K.ellipsoid(P(s*.137, .385, .022), r_(.052, .055, .019)) for s in (1, -1)], .01*h)
    lips = K.union([K.ellipsoid(P(0, .365, -.236), r_(.092, .040, .021)), K.ellipsoid(P(0, .358, -.278), r_(.078, .042, .024))], .012*h)
    ears = K.union([K.ellipsoid(P(s*.335*wide, -.045, -.02), r_(.032, .085, .125),
                                K.rot("z", -s*.35) @ K.rot("x", -.15)) for s in (1, -1)], .01*h)
    neck = K.limb((0, -.014*H, zn-.035*H), P(0, -.10, -.22), (0, .35, 1), ((.043-.004*f)*H, (.0335-.005*f)*H, (.034-.004*f)*H))
    neckf = K.smin

    def skin_head(p):
        d = headf(p); d = K.smin(d, nose(p), .05*h); d = K.smax(d, -sock(p), .06*h)
        if detail:
            d = K.smin(d, lids(p), .018*h); d = K.smax(d, -slit(p), .012*h)
            d = K.smin(d, lips(p), .022*h)
        d = K.smin(d, ears(p), .025*h)
        return K.smin(d, neck(p), .09*h)
    R["head"] = (skin_head, "Skin", "head", (-.11*H, -.10*H, zn-.045*H), (.11*H, .12*H, H))
    eye = K.union([K.ellipsoid(P(s*.137, .300, .026), r_(.058, .058, .058)) for s in (1, -1)], .001)
    if detail:
        R["eyes"] = (eye, "Eye", "head", P(-.22, .22, -.06), P(.22, .38, .10))

    # ----- hands
    for n, s in SIDES:
        w = S[f"hand_{n}"]; d = K.unit(w-S[f"farm_{n}"]); fw = np.array([0, 1., 0]); q = np.cross(d, fw)*s
        # palm faces the thigh: q is the palm normal (inward), fingers curl toward it
        if q[0]*s > 0:
            q = -q
        g = H*(1-.09*f)*(1.05 if ch else 1)
        X = lambda a, b, c: w+(d*a+fw*b+q*c)*g
        hs = [K.limb(X(-.014, 0, 0), X(.012, 0, 0), (0, 1), (.0162*g, .0165*g), .82, q),
              K.limb(X(.012, .001, 0), X(.047, .001, .003), (0, .6, 1), (.0205*g, .0238*g, .0215*g), .50, q)]
        for i, (y, ln) in enumerate(((.0175, .040), (.006, .0445), (-.0055, .041), (-.0165, .033))):
            c0, c1, c2 = X(.045, y, .003), X(.045+ln*.52, y*.98, .008), X(.045+ln*.93, y*.95, .022)
            hs += [K.capsule(c0, c1, .0059*g, .0054*g), K.capsule(c1, c2, .0054*g, .0044*g)]
        hs += [K.capsule(X(.014, .013, .003), X(.034, .029, .010), .0090*g, .0068*g),
               K.capsule(X(.034, .029, .010), X(.053, .031, .017), .0066*g, .0052*g)]
        hf = K.union(hs, .0050*g)
        gl = .0035 if v["season"] == "winter" else 0
        lo = np.minimum(X(-.03, 0, 0), X(.10, 0, 0))-.055*g; hi = np.maximum(X(-.03, 0, 0), X(.10, 0, 0))+.055*g
        R[f"hand_{n}"] = ((lambda p, hf=hf, gl=gl: hf(p)-gl), "Accent" if gl and v["shape"] % 3 else "Skin", f"hand_{n}", lo, hi)
    if v["sleeves"] == "short":
        af = sleeve(0)
        for n, s in SIDES:
            a, b = S[f"uarm_{n}"], S[f"hand_{n}"]; d = K.unit(b-a); cut = a+d*.075*H
            lo, hi = np.minimum(cut, b)-.05*H, np.maximum(cut, b)+.05*H
            end = float((b-a)@d)+.004*H
            R[f"arm_{n}"] = ((lambda p, a=a, d=d, e=end: K.smax(af(p), np.maximum(.06*H-(p-a) @ d, (p-a) @ d-e), .006)),
                             "Skin", f"arm_{n}", lo, hi)
    zt = S["foot_R"][2]
    if v["bottom"] in ("shorts", "skirt"):
        lf = K.union(legs(0, zt-.012*H), .02*k)
        R["legs"] = (lambda p: K.smax(lf(p), p[:, 2]-.40*H, .01), "Skin" if v["season"] == "summer" else "Accent2", "legs",
                     (-.13*H, -.10*H, .02*H), (.13*H, .10*H, .40*H))

    # ----- bottoms
    zw = leg+.080*H; fit = v.get("fit", .4); seed = 1.+v["shape"]*1.7
    ridge = lambda u: np.abs(np.sin(u))**.8-.68                       # sharp valley, round crest: how cloth buckles
    nz = lambda p, s, q=0.: np.sin(p[:, 0]*s*1.1+q+1.3*np.sin(p[:, 2]*s*.7+q))*np.cos(p[:, 1]*s*.9+q*2)+.5*np.sin(p[:, 2]*s*1.7+p[:, 0]*s*.8+q*3)
    gauss = lambda x, c, w: np.exp(-((x-c)/w)**2)
    zkn, zan, pants = S["shin_R"][2], S["foot_R"][2], v["bottom"] in ("trousers", "shorts")
    zend = (zan-.012*H) if v["bottom"] == "trousers" else (.30+.02*(v["shape"] % 3))*H

    def legfold(p):
        """Buckles behind the knee, a stack over the shoe, drag lines out of the crotch, slack down the leg."""
        x, z = np.abs(p[:, 0])-.050*H, p[:, 2]; th = np.arctan2(x, p[:, 1]); sd = seed+1.9*(p[:, 0] > 0); n = nz(p, 9., sd)
        o = (.0036+.0022*fit)*gauss(z, zkn+.01*H, .075*H)*ridge(z*np.pi/.058+1.1*np.cos(th+sd)+.8*n)*(1-.35*np.cos(th))
        if v["bottom"] == "trousers":
            o = o+(.0048+.0030*fit)*gauss(z, zend+.035*H, .055*H)*ridge(z*np.pi/.047+1.5*np.sin(th+sd)+.7*n)
        rr = np.hypot(p[:, 0], z-zc-.01*H); ph = np.arctan2(np.abs(p[:, 0]), zc+.03*H-z)
        o = o+.0042*np.exp(-((rr-.05*H)/(.07*H))**2)*ridge(ph*4.2+.5*n+sd)
        return (o+(.0024+.0030*fit)*ridge(z*np.pi/.19+1.35*th*np.sign(p[:, 0]+1e-9)+1.1*n+sd)*(z < zc+.02*H)+.0022*n)*k*1.45
    FD = {}                                                           # fold height per part, for the shading in the creases
    if pants:
        ease = (.0055+.0075*fit)*k; lg = K.union(legs(ease, zend, (.004+.026*fit)*k), .010*k); tr = trunk(.005*k)

        def bot(p):
            d = K.smin(lg(p), K.smax(tr(p), p[:, 2]-zw, .01), .035*k)
            d = d+legfold(p)*(.35+.65*K.smoothstep(zend, zend+.035*H, p[:, 2])) if detail else d
            return K.smax(d, zend-p[:, 2], .003)
        R["bottom"] = (bot, "Bottom", "bottom", (-.19*H, -.16*H, zend), (.19*H, .18*H, zw+.02)); FD["bottom"] = legfold
    else:
        zh = (.23+.075*(v["shape"] % 3))*H; nf = 8+v["shape"] % 5
        zz = [zh-.02*H, zh, leg-.05*H, leg+.02*H, zw, zw+.04*H]; fl = .108+.014*(v["shape"] % 4)
        a_ = np.array([fl+.004, fl, .107, .104, .086, .083])*H+wt*.018*H; b_ = np.array([fl*.88+.004, fl*.88, .082, .074, .062, .06])*H+wt*.022*H
        sk = K.trunk(zz, a_, b_, [0, 0, -.006*H, -.01*H, -.004*H, 0], 2.1)

        def skirtfold(p):
            th = np.arctan2(p[:, 0], p[:, 1]); g = np.clip((leg+.03*H-p[:, 2])/(leg-zh), 0, 1)
            return k*(.013*g*(ridge(nf*th/2+.9*np.sin(2*th+seed)+.5*np.sin(p[:, 2]*9+seed)))+.0022*nz(p, 8., seed))

        def skirt(p):
            d = sk(p)+(skirtfold(p) if detail else 0)
            return K.smax(d, np.maximum(zh-p[:, 2], p[:, 2]-zw), .003)
        R["bottom"] = (skirt, "Bottom", "skirt", (-.18*H, -.17*H, zh), (.18*H, .17*H, zw+.02)); FD["bottom"] = skirtfold

    # ----- shoes: upper and sole are separate pieces, so the edge stays crisp
    boot = v["season"] == "winter" or v["kind"] == "hiker"
    for n, s in SIDES:
        a = S[f"foot_{n}"]; x = a[0]; g = H*(1-.05*f)*(1.08 if ch else 1)
        Y = lambda y, z, o=0.: np.array([x+s*o*g, y*g, z*H])
        up = K.union([K.limb(Y(-.024, .024), Y(.060, .020, .002), (0, .5, 1), (.0215*g, .0205*g, .0215*g), .86),
                      K.limb(Y(.055, .0175, .002), Y(.098, .0140, -.001), (0, .55, 1), (.0225*g, .0205*g, .0135*g)),
                      K.limb(Y(-.012, .026), Y(-.010, .085 if boot else .046), (0, 1), (.0200*g, .0245*g if boot else .0195*g))], .016*k)
        ht = (.020 if boot else .015)*k
        R[f"shoe_{n}"] = ((lambda p, up=up: K.smax(up(p), ht*.5-p[:, 2], .003)), "Shoe", f"shoe_{n}", (x-.035*H, -.052*H, 0), (x+.035*H, .125*H, .115*H if boot else .075*H))

    # ----- tops
    hoodup, outer, topk = v["hat"] == "hood", v["outer"], v.get("top", "shirt")
    has_outer = outer != "none"; tee = v["sleeves"] == "short"; bare = topk == "sleeveless" and not has_outer
    e_in = (.007 if tee else .009)*k
    collar_r = lambda e: K.limb((0, -.016*H, zn-.012*H), (0, -.010*H, zn+.012*H), (0, 1), (.046*H+e, .041*H+e))
    innertr = trunk(e_in); neckhole = K.ellipsoid((0, .014*H, zn+.018*H), (.038*H, .046*H, .024*H))
    opened = has_outer and not v["scarf"] and v.get("front", "vee") != "closed" and not hoodup and outer != "puffer" or (outer == "puffer" and v.get("front") == "open")
    wideopen = opened and v.get("front") == "open"
    e = E_OUT[outer]*k if has_outer else {"sweater": .013, "hoodie": .015}.get(topk, .0085)*k
    hem = {"none": leg+(.030 if topk in ("sweater", "hoodie", "shirt") else .012)*H, "jacket": leg+.012*H, "blazer": leg-.040*H, "coat": (.37+.05*(v["shape"] % 2))*H, "longcoat": (.23+.03*(v["shape"] % 3))*H,
           "puffer": (leg-.02*H) if v["shape"] % 3 else .36*H, "raincoat": .40*H}[outer]
    tucked = not has_outer and topk in ("shirt", "sleeveless", "tee") and (v["bottom"] == "skirt" or v["shape"] % 3 == 0)
    if tucked:
        hem = zw-.012*H
    if has_outer:
        zi = leg+(.02 if v["shape"] % 2 else .035)*H if wideopen else .64*H

        def inner(p):
            d = K.union([innertr]+bust, .03*k)(p)+(.0030*k*nz(p, 14., seed)+.0025*k*ridge(p[:, 2]*np.pi/.07+2*p[:, 0]/.05+seed)*gauss(p[:, 2], .61*H, .06*H) if detail else 0)
            if topk in ("shirt", "sweater", "hoodie"):
                c_ = K.smax(collar_r((.004 if topk != "hoodie" else .010)*k)(p), p[:, 2]-(zn+.012*H-.3*np.maximum(p[:, 1], 0)), .004); d = K.smin(d, c_, .010*k)
            return K.smax(K.smax(K.smax(d, -neckhole(p), .005), zi-p[:, 2], .006), np.abs(p[:, 0])-.058*H, .004)
        R["inner"] = (inner, "Top", "torso", (-.15*H, -.13*H, zi), (.15*H, .15*H, zn+.04*H))
    slv = sleeve(e*.62+(.005*k if tee else 0), .985, (.002 if topk == "sweater" and not has_outer else .005)*k); ot = trunk(e); ext = None
    if hem < zc+.03*H:
        zz = [hem-.03*H, hem, zc, leg+.02*H, leg+.08*H]; fl = (.010+.016*(v["shape"] % 3 == 0))*H*(zc-hem)/(.2*H); wb = max(wt, 0)*.02*H
        ext = K.trunk(zz, [.108*H+wb+e*.5+fl, .108*H+wb+e*.5+fl, .103*H+wb+e*.6, ax[2]+e, ax[3]+e], [.090*H+wb*1.3+e*.5+fl, .090*H+wb*1.3+e*.5+fl, .080*H+wb*1.3+e*.6, by[2]+e, by[3]+e], [0, 0, -.008*H, cy[2], cy[3]], 2.3)
    vz = (hem-.05*H if wideopen else {"blazer": .625, "coat": .655}.get(outer, .70)*H); nf = 7+v["shape"] % 4
    adir = {n: K.unit(S[f"farm_{n}"]-S[f"uarm_{n}"]) for n, _ in SIDES}; ael = .172*H
    stiff = {"Wool": .8, "Shell": 1.05, "Knit": .7}.get(v.get("fabric", {}).get("Outer" if has_outer else "Top"), 1.15)*1.45

    def arm_coords(p):
        """Distance down the nearer arm, angle round it, and how much a point belongs to the sleeve."""
        s = np.where(p[:, 0] > 0, 1., -1.); q = np.stack([np.abs(p[:, 0]), p[:, 1], p[:, 2]], 1)-np.asarray(S["uarm_R"], K.F); d = adir["R"]
        al = q @ d; u = q[:, 0]*d[2]*-1+q[:, 2]*d[0]; return al, np.arctan2(q[:, 1], u), (1-K.smoothstep(.042*H+e, .062*H+e, np.hypot(u, q[:, 1])))*K.smoothstep(.02*H, .07*H, al), s

    def topfold(p):
        z = p[:, 2]; al, th, arm, s = arm_coords(p); n = nz(p, 10., seed+s)
        if outer == "puffer":                                         # stitched channels, softly crumpled
            along = arm*al+(1-arm)*(zsh-z); pi = (.052+.012*(v["shape"] % 3))*k
            return -.0105*k*(np.abs(np.sin(along*np.pi/pi))**.55-.62)+.0028*k*nz(p, 22., seed)
        a = .0038*ridge(al*np.pi/.060+1.25*np.sin(th+seed)+.8*n)*(.45+1.1*gauss(al, ael, .055*H))+.0040*ridge(al*np.pi/.040+.9*np.cos(th+seed))*gauss(al, .315*H, .035*H)
        ph = np.arctan2(z-.745*H, np.abs(p[:, 0])-.088*H); r = np.hypot(z-.745*H, np.abs(p[:, 0])-.088*H)
        t = .0042*ridge(ph*3.2+.7*n+seed)*np.exp(-r/(.075*H))+.0034*gauss(z, .605*H, .05*H)*ridge(z*np.pi/.062+1.6*np.sin(p[:, 0]/(.05*H)+seed)+.7*n)+.0022*n
        if not has_outer:
            t = t*(.3+.7*K.smoothstep(hem, hem+.05*H, z))+.0028*gauss(z, hem+.03*H, .03*H)*ridge(z*np.pi/.045+1.8*np.sin(p[:, 0]/(.045*H)+seed+np.sign(p[:, 1]))+.6*n)
        return k*stiff*(arm*a+(1-arm)*t)

    def extfold(p):
        th = np.arctan2(p[:, 0], p[:, 1]); g = np.clip((leg-p[:, 2])/(leg-hem), 0, 1)
        return k*(.010*g*ridge(nf*th/2+.8*np.sin(3*th+seed)+.4*np.sin(p[:, 2]*7+seed))+.0030*nz(p, 7., seed))

    def topf(p, cut=True):
        z = p[:, 2]; fold = topfold(p) if detail else 0
        if bare:
            d = ot(p); w_ = .072*H
            d = K.smax(d, np.where(z > .765*H, np.abs(p[:, 0])-w_-.12*np.maximum(.80*H-z, 0), -1.), .006)
        else:
            sl = slv(p)
            if tee:                                                   # short sleeve ends above the elbow
                al = (np.abs(p[:, 0])-S["uarm_R"][0])*adir["R"][0]+(z-S["uarm_R"][2])*adir["R"][2]
                sl = np.where(np.abs(p[:, 0]) > .02, K.smax(sl, al-.088*H, .003), sl)
            d = K.smin(ot(p), sl, .026*k)
        for b in bust:
            d = K.smin(d, b(p)-e, .04*k)
        d = d+fold
        if ext is not None:
            d = K.smin(d, ext(p)+(extfold(p) if detail else 0), .03*k)
        if outer in ("coat", "longcoat", "jacket", "raincoat") or (not has_outer and topk == "shirt"):     # standing collar
            c = collar_r(((.012 if has_outer else .004)+(.004 if outer == "jacket" else 0))*k)(p); d = K.smin(d, K.smax(c, z-(zn+(.024 if has_outer else .014)*H-.40*np.maximum(p[:, 1], 0)), .006), .012*k)
        elif outer == "puffer":
            d = K.smin(d, K.smax(collar_r(.020*k)(p), z-(zn+.030*H-.2*np.maximum(p[:, 1], 0)), .012), .018*k)
        elif topk in ("sweater", "hoodie") and not has_outer:
            d = K.smin(d, K.smax(collar_r(.003*k)(p), z-(zn+.004*H-.35*np.maximum(p[:, 1], 0)), .004), .010*k)
        if (topk == "hoodie" and not has_outer or outer == "raincoat") and not hoodup:                      # hood lying on the back
            hd = K.smax(K.ellipsoid((0, -.055*H, zn-.012*H), (.070*H, .044*H, .040*H))(p), -K.ellipsoid((0, -.030*H, zn+.016*H), (.050*H, .042*H, .034*H))(p), .010*k); d = K.smin(d, hd, .016*k)
        if opened and cut:                                            # the opening shows the layer beneath
            t = (z-vz)/(zn-vz); half = (.012+.030*np.clip(t, 0, 1.2)+.008*np.sin(3*t+seed))*H if wideopen else np.clip(t, 0, 1.3)*.034*H
            d = K.smax(d, -np.maximum(np.maximum(np.abs(p[:, 0])-half, vz-z), -p[:, 1]), .004*k)
        d = K.smax(d, -neckhole(p), .005*k)
        d = K.smax(d, hem-z, .004*k)
        return d
    hx = S["hand_R"][0]+.06*H
    R["top"] = (topf, "Outer" if has_outer else "Top", "top", (-hx, -.19*H, min(hem, S["hand_R"][2]-.04*H)), (hx, .20*H, zn+.05*H)); FD["top"] = lambda p: topfold(p)+(extfold(p)*(p[:, 2] < leg) if ext is not None else 0)
    if bare:
        af = sleeve(0)
        for n, s in SIDES:
            q = S[f"uarm_{n}"]; o = S[f"hand_{n}"]; d_ = K.unit(o-q); end = float((o-q) @ d_)+.004*H; lo, hi = np.minimum(q, o)-.06*H, np.maximum(q, o)+.06*H
            R[f"arm_{n}"] = ((lambda p, q=q, d_=d_, E=end, s=s: K.smax(af(p), np.maximum(.045*H-p[:, 0]*s, (p-q) @ d_-E), .006)), "Skin", f"arm_{n}", lo, hi)

    # ----- headwear and hair (people_hair)
    R.update(hair_fields(v, H, h, hc, wide, zn, detail))
    if v["scarf"]:
        def scarf(p):
            q = p-np.array([0, -.002*H, zn+.004*H], K.F); th = np.arctan2(q[:, 0], q[:, 1]); a = np.hypot(q[:, 0], q[:, 1]*.95)
            d = np.hypot(a-.052*H, (q[:, 2]+.10*q[:, 1]+.004*np.sin(2*th+1))*.72)-.0215*H
            d2 = K.limb((.018*H, .062*H+e, zn-.01*H), (.026*H, .090*H+e, .68*H), (0, 1), (.020*H, .024*H), .40, (0, 1, 0))(p)
            d = K.smin(d, d2, .012*k)
            return d+(.0045*ridge(3.5*th+q[:, 2]*95+seed) if detail else 0)
        R["scarf"] = (scarf, "Knit", "torso", (-.085*H, -.09*H, .65*H), (.085*H, .16*H, zn+.05*H))

    # ----- bags
    if v["bag"] == "backpack":
        g = 1.25 if v["kind"] == "hiker" else .92+.05*(v["shape"] % 4)
        yb = float(np.max(-cy[4:8]+by[4:8]))+e; c = np.array([0, -yb-.043*H*g, .70*H])
        pk = [K.rbox(c, (.080*H, .046*H*g, .125*H*g), .040*H), K.rbox(c+np.array([0, -.045*H*g, -.045*H]), (.060*H, .020*H, .058*H), .018*H)]
        if v["kind"] == "hiker":
            pk.append(K.limb(c+np.array([-.10*H, 0, .150*H]), c+np.array([.10*H, 0, .150*H]), (0, 1), (.032*H, .032*H)))
        pf = K.union(pk, .012*H)
        R["bag"] = (lambda p: K.smax(pf(p)+(.003*k*nz(p, 16., seed) if detail else 0), -(ot(p)-.002), .004), "Bag", "bag_chest", c-np.array([.16, .12, .17])*H, c+np.array([.16, .10, .21])*H)
    elif v["bag"] in ("tote", "cross"):
        zb = leg+.03*H; cr = v["bag"] == "cross"; hb = np.array([.024, .072 if cr else .085, .052 if cr else .082])*H*[1, 1, 1] if cr else np.array([.017, .078, .082])*H
        xb = float(np.interp(zb-.03*H, zs, ax))+e+hb[0]*.9+(.012*H if ext is not None else 0); c = np.array([-xb, .012*H, zb-(.02 if cr else .05)*H]); bf = K.rbox(c, hb, .014*H, K.rot("y", .08))
        R["bag"] = (lambda p: bf(p)+(.0060*k*nz(p, 15., seed) if detail else 0), "Bag", "bag_hip", c-hb-.03*H, c+hb+.03*H)
    I = dict(body=lambda p: topf(p, False), trunk=ot, h=h, hc=hc, hem=hem, zn=zn, e=e, vz=vz, openf=opened, S=S, zw=zw, zend=zend, FD=FD, ridge=ridge, k=k, has_outer=has_outer, wideopen=wideopen, outer=outer, topk=topk, tucked=tucked, arm=arm_coords, ext=ext)
    f0, _m, _t, lo_, hi_ = R["bottom"]; under = (.024 if v["bottom"] == "skirt" else .007)*k*(not tucked)
    R["bottom"] = ((lambda p: f0(p)+under*K.smoothstep(hem+.02*H, hem+.06*H, p[:, 2])), _m, _t, lo_, hi_)      # slimmer where the top covers it
    return R, S, I


# ---------- crisp pieces laid on the garment ----------
def details(I, v, S, lod):
    """Lapels, collar wings, zips, buttons, pocket flaps: thin panels projected on the surface, sharper than any field."""
    H, k, zn, vz, hem = v["height"], I["k"], I["zn"], I["vz"], I["hem"]; out = []; zt = zn-.012*H
    half = lambda z: np.clip((z-vz)/(zn-vz), 0, 1.3)*.034*H

    def panel(X, Z, lift, mat, tone, back=False, t=.0035):
        X, Z = np.broadcast_arrays(np.asarray(X, float), np.asarray(Z, float)); n = X.shape
        P = np.stack([X.ravel(), np.zeros(X.size), Z.ravel()], 1); V = _wrap(I["body"], P, np.tile([0, -1. if back else 1., 0], (X.size, 1)), lift, .26*H); Q = K.grid_faces(*n)
        V, Q = K.thicken(V, Q, t); Q = Q[:, ::-1] if K.volume(V, Q) < 0 else Q; T = np.ones((len(V), 3))*tone
        out.append((V, Q, mat, dict(w=skin(V, "top", S, H), tint=T)))
    o, main = I["outer"], "Outer" if I["has_outer"] else "Top"
    u = np.linspace(0, 1, 4)[None]
    if I["has_outer"] and I["openf"] and not I["wideopen"]:
        z = np.linspace(zt, vz, 9); q = (zt-z)/(zt-vz); w = H*np.interp(q, [0, .10, .20, .26, .34, .7, 1], [.020, .034, .040, .030, .044, .026, .001])
        for s in (1, -1):
            x0 = half(z)-.002*H; panel(s*(x0[:, None]+w[:, None]*u), z[:, None]-.012*H*u*(1-q[:, None]), .006, main, .86 if o != "blazer" else .92)
        for zb in [vz-.012*H-i*.055*H for i in range(3 if o != "blazer" else 2) if vz-.012*H-i*.055*H > hem+.03*H]:
            for x in ((.0,) if o == "blazer" or v["shape"] % 2 else (-.022*H, .022*H)):
                a = .0075*k; panel(x+np.array([[-a, a]]), zb+np.array([[a], [-a]]), .004, "Sole", .25, t=.004)
        z = np.linspace(vz, hem+.006*H, 9); panel(.010*H+np.array([[-.0035, .0035]])*k, z[:, None], .0012, main, .35, t=.0016)
    elif I["has_outer"] and I["wideopen"]:
        z = np.linspace(zt, hem+.004*H, 12); tt = (z-vz)/(zn-vz); x0 = (.012+.030*np.clip(tt, 0, 1.2)+.008*np.sin(3*tt+1.+v["shape"]*1.7))*H
        for s in (1, -1):
            wd = (.030 if o in ("coat", "longcoat") else .012)*H*(.35+.65*K.smoothstep(hem, zn, z)); panel(s*(x0[:, None]-.002*H+wd[:, None]*u), z[:, None], .004, main, .80)
    elif I["has_outer"]:
        z = np.linspace(zt-.01*H, hem+.006*H, 14); a = (.013 if o != "jacket" else .006)*k
        panel(np.array([[-a, a]]), z[:, None], .003, main, .72, t=.003); panel(np.array([[-.0035, .0035]])*k+(a if o != "jacket" else 0), z[:, None], .0055 if o == "jacket" else .001, "Metal" if o == "jacket" else main, .8 if o == "jacket" else .3, t=.002)
    if I["topk"] == "shirt":
        for s in (1, -1):
            if not I["has_outer"]:
                panel(s*np.array([[.004, .022, .040], [.010, .026, .044], [.022, .030, .040]])*H, zn+np.array([[-.010, -.002, .006], [-.026, -.022, -.012], [-.042, -.030, -.020]])*H, .005, main, 1.08)
        if not I["has_outer"]:
            z = np.linspace(zn-.03*H, hem+.006*H, 12); panel(np.array([[-.009, .009]])*k, z[:, None], .0022, main, 1.05, t=.002)
            for zb in np.arange(zn-.06*H, hem+.02*H, -.05*H):
                a = .005*k; panel(np.array([[-a, a]]), zb+np.array([[a], [-a]]), .004, main, .55, t=.002)
    zp = S["pelvis"][2]+(.020 if o != "jacket" else .055)*H
    if o in ("coat", "longcoat", "blazer", "jacket", "raincoat") and zp > hem+.03*H:
        for s in (1, -1):
            x = np.array([.040, .058, .078])*H; panel(s*x[None], zp+np.array([[.006], [-.014]])*H-.10*(x[None]-.04*H), .0045, main, .84)
    if I["topk"] == "hoodie" and not I["has_outer"]:
        panel(np.array([[-.055, -.03, 0, .03, .055], [-.075, -.04, 0, .04, .075]])*H, np.array([[.600], [.545]])*H, .007, main, .92, t=.005)
        for s in (1, -1):
            z = np.linspace(zn-.02*H, zn-.085*H, 5); panel(s*.016*H+np.array([[-.0025, .0025]])*k, z[:, None], .006, "Sole", .9, t=.004)
    return out


# ---------- skinning ----------
def _capsules(S, H):
    seg = {"pelvis": ((-.045*H, 0, S["pelvis"][2]-.005*H), (.045*H, 0, S["pelvis"][2]-.005*H), .070*H),
           "spine": ((-.03*H, 0, .640*H), (.03*H, 0, .640*H), .065*H),
           "chest": ((-.055*H, 0, .745*H), (.055*H, 0, .745*H), .064*H),
           "neck": (S["neck"], S["head"]-[0, 0, .012*H], .034*H), "head": (S["head"]+[0, .01*H, .045*H], (0, .01*H, .95*H), .055*H)}
    for n, s in SIDES:
        a, e, w = S[f"uarm_{n}"], S[f"farm_{n}"], S[f"hand_{n}"]; d = K.unit(w-e)
        seg.update({f"uarm_{n}": (a+.022*H*K.unit(e-a), e, .030*H), f"farm_{n}": (e, w, .024*H), f"hand_{n}": (w+d*.004*H, w+d*.1*H, .020*H),
                    f"thigh_{n}": (S[f"thigh_{n}"]-[0, 0, .035*H], S[f"shin_{n}"], .048*H),
                    f"shin_{n}": (S[f"shin_{n}"], S[f"foot_{n}"]+[0, 0, .012*H], .030*H),
                    f"foot_{n}": (S[f"foot_{n}"]-[0, .02*H, .018*H], S[f"toe_{n}"]-[0, .012*H, 0], .024*H),
                    f"toe_{n}": (S[f"toe_{n}"], S[f"toe_{n}"]+[0, .03*H, 0], .020*H)})
    return seg


ARM = ("uarm", "farm", "hand")
ALLOW = {"head": ("neck", "head"), "hand": ("farm", "hand"), "arm": ARM, "legs": ("thigh", "shin", "foot"),
         "bottom": ("pelvis", "spine", "thigh", "shin"), "shoe": ("shin", "foot", "toe"),
         "torso": ("spine", "chest", "neck"), "top": ("pelvis", "spine", "chest", "neck")+ARM[:2]}


def skin(V, tag, S, H):
    """[N,B] weights, at most four influences."""
    W = np.zeros((len(V), len(BONES))); ix = {b: i for i, b in enumerate(BONES)}
    grp, side = (tag[:-2], tag[-1]) if tag[-2:] in ("_R", "_L") else (tag, None)
    x, z = V[:, 0], V[:, 2]
    if grp == "bag_chest":
        W[:, ix["chest"]] = 1; return W
    if grp == "bag_hip":
        W[:, ix["pelvis"]] = 1; return W
    if grp in ("hair",):
        t = K.smoothstep(S["neck"][2]-.02*H, S["head"][2]+.01*H, z)
        W[:, ix["head"]] = t; W[:, ix["chest"]] = 1-t; return W
    cap = _capsules(S, H); allow = ALLOW["bottom" if grp == "skirt" else grp]
    names = [b for b in BONES if b != "prop" and b.split("_")[0] in allow and (side is None or b[-2] != "_" or b[-1] == side)]
    D = np.stack([np.linalg.norm(V-(lambda a, b, t: a+t[:, None]*(b-a))(np.asarray(cap[n][0], float), np.asarray(cap[n][1], float),
                  np.clip((V-cap[n][0]) @ (np.asarray(cap[n][1], float)-cap[n][0]) /
                          np.sum((np.asarray(cap[n][1], float)-cap[n][0])**2), 0, 1)), axis=1)-cap[n][2] for n in names], 1)
    for j, n in enumerate(names):                          # no cross-body influence
        if n[-2] == "_":
            s = 1 if n[-1] == "R" else -1
            D[:, j] += 40*np.maximum(-s*x-.004, 0)**1.0*(.15 if n.startswith("thigh") else 1)
    w = np.exp(-(D-D.min(1, keepdims=True))/(.017*H))
    w /= w.sum(1, keepdims=True)
    for j, n in enumerate(names):
        W[:, ix[n]] = w[:, j]
    if grp in ("skirt", "top"):                            # hanging cloth follows the thighs, softly
        zl = S["thigh_R"][2]
        g = K.smoothstep(zl+.005*H, zl-.10*H, z) if False else 1-K.smoothstep(zl-.10*H, zl+.005*H, z)
        g = g*(np.abs(x) < .17*H) if grp == "top" else g
        lower = 1-K.smoothstep(.20*H, .30*H, z)
        r = K.smoothstep(-.075*H, .075*H, x)
        C = np.zeros_like(W)
        for n, m in (("R", r), ("L", 1-r)):
            C[:, ix[f"thigh_{n}"]] = m*(.74-.32*lower); C[:, ix[f"shin_{n}"]] = m*.32*lower
        C[:, ix["pelvis"]] = .26
        W = W*(1-g[:, None])+C*g[:, None]
    o = np.argsort(-W, 1)[:, 4:]
    np.put_along_axis(W, o, 0, 1)
    return W/W.sum(1, keepdims=True)


def _wrap(field, pts, dirs, off, reach):
    """Slide points inward along -dirs onto the surface of field (bisection), then lift by off."""
    pts, dirs = np.asarray(pts, float), K.unit(dirs); a, b = np.zeros(len(pts)), np.full(len(pts), float(reach))
    for _ in range(22):
        m = .5*(a+b); ins = np.asarray(field((pts+dirs*m[:, None]).astype(K.F))).reshape(len(pts)) < off
        a, b = np.where(ins, m, a), np.where(ins, b, m)
    return pts+dirs*b[:, None]


def strap(I, v, S, bag):
    """Bag straps lying on the garment surface."""
    H = v["height"]; f = I["trunk"]; out = []; body = I["body"]
    if bag == "backpack":
        for s in (1, -1):
            a = np.linspace(-.34*np.pi, 1.05*np.pi, 26)
            c = np.array([s*.058*H, -.005*H, .755*H]); d = np.stack([s*1.0*K.smoothstep(-.02*np.pi, -.34*np.pi, a), np.cos(a), np.sin(a)], 1)
            out.append(("bag_chest", _wrap(body, np.tile(c, (len(a), 1)), d, .005, .22*H), .0098*H, d))
    else:
        zb = S["thigh_R"][2]+.03*H; sh = np.array([.062*H if bag == "cross" else -.085*H, -.010*H, S["uarm_R"][2]+.02*H])
        hip = np.array([-.10*H, 0, zb+.015*H]); u = hip-sh; m = .5*(sh+hip); n = K.unit(np.cross(u, (0, 1, 0)))
        a = np.linspace(-.5*np.pi+.2, 1.5*np.pi-.2, 44); L = np.linalg.norm(u)/2
        if bag == "tote":
            a = np.linspace(-.5*np.pi+.15, 1.5*np.pi-.15, 44)
        d = np.stack([np.sin(a)*(-K.unit(u)[i])+np.cos(a)*(0, 1., 0)[i] for i in range(3)], 1)
        q = _wrap(f, np.tile(m, (len(a), 1)), d, .006, .40*H)
        if bag == "cross":                                            # ride over bust, collar and folds, but never climb the arm
            q2 = _wrap(body, np.tile(m, (len(a), 1)), d, .005, .40*H); far = np.linalg.norm(q2-m, axis=1)-np.linalg.norm(q-m, axis=1); q = q+K.unit(d)*np.convolve(np.pad(np.clip(far, 0, .035), 2, mode="edge"), np.ones(5)/5, "valid")[:, None]
        out.append(("strap", q, .0085*H if bag == "cross" else .0075*H, d))
    return out


def glasses(I, v, sun):
    h, hc = I["h"], I["hc"]; out = []; P = lambda *q: hc+np.array(q)*h
    for s in (1, -1):
        a = np.linspace(0, 2*np.pi, 14, endpoint=False); X = s*.137+.088*np.sign(np.cos(a))*np.abs(np.cos(a))**.8; Z = .022+.066*np.sign(np.sin(a))*np.abs(np.sin(a))**.8
        ring = P(0, 0, 0)+np.stack([X, .405-.25*np.maximum(np.abs(X)-.13, 0), Z], 1)*h; out.append((*K.tube(ring, .0016, 4, closed=True, caps=False), "Grip"))
        out.append((*K.tube([P(s*.22, .37, .04), P(s*.33, .10, .05), P(s*.335, -.10, .02)], .0016, 4), "Grip"))
        if sun:
            i = np.arange(6); out.append((ring, np.stack([i, i+1, 12-i, 13-i], 1), "Grip"))
    out.append((*K.tube([P(-.05, .41, .035), P(0, .425, .045), P(.05, .41, .035)], .0016, 4), "Grip")); return out


def build(v, lod=0):
    """Rest-pose mesh dict: v, f, mat, mats, w (skin weights: bone index and weight, 4 each), tint[N,3]."""
    if lod not in CELL:
        raise ValueError(f"lod must be 0, 1 or 2, got {lod}")
    H = v["height"]; F, S, I = fields(v, detail=lod < 2); C = CELL[lod]; parts = []; k = H/1.75 if v["kind"] != "child" else .80; ex = lambda V, tag, T: dict(w=skin(V, tag, S, H), tint=T)
    legv, tag_legs = None, v["bottom"] in ("skirt", "shorts") and "legs" in F
    for name, (f, mat, tag, lo, hi) in F.items():
        kind = "hair" if name in ("hair", "hat") else "head" if name in ("head", "eyes") else "hand" if name[:4] == "hand" else "shoe" if name[:4] in ("shoe", "sole") else "bag" if name == "bag" else "cloth"
        c = C[kind]*k*(.75 if name[:3] == "arm" or name in ("legs", "scarf") else .8 if name == "hat" and v["hat"] == "beanie" else 1)
        try:
            V, Q = K.mesh_field(f, lo, hi, c)
        except ValueError as e:
            if "empty" in str(e) and name in ("hair", "hat", "inner", "scarf", "eyes"):
                continue                                              # a cap can hide all of the hair at low detail
            raise ValueError(f"{name}: {e} ({shape_key(v)}, lod {lod})") from e
        parts.append((V, Q, mat, ex(V, tag, tint(name, V, v, I, f))))
        if name == "top" or tag == "skirt":
            parts[-1][3]["drape"] = np.full(len(V), .006+.010*(name == "top" and v["bottom"] == "skirt"))
        if name == ("legs" if tag_legs else "bottom"):
            legv = V
        if name == "hair":
            L = locks(v, V, f, I["hc"], I["h"], lod)
            if L:
                parts.append((L[0], L[1], "Hair", ex(L[0], tag, np.repeat(L[2][:, None], 3, 1))))
    for n, s in SIDES:                                                # soles: thin slabs, so the edge stays crisp
        x = S[f"foot_{n}"][0]; g = H*(1-.05*v["fem"])*(1.08 if v["kind"] == "child" else 1); ht = (.020 if v["season"] == "winter" or v["kind"] == "hiker" else .015)*k
        y = np.array([-.052, -.046, -.030, 0, .035, .065, .092, .110, .119]); w = np.array([.007, .0145, .0205, .0215, .0225, .0275, .0245, .0165, .006]); sh = np.array([0, 0, 0, 0, .001, .001, -.001, -.002, -.003])
        X = x+s*(sh[:, None]*g-0)+w[:, None]*g*np.array([-1, 0, 1.]); V = np.stack([X, np.repeat(y[:, None]*g, 3, 1), ht/2+.10*np.maximum(y[:, None]-.085, 0)*g*np.ones(3)], -1).reshape(-1, 3)
        V, Q = K.thicken(V, K.grid_faces(9, 3), ht); Q = Q[:, ::-1] if K.volume(V, Q) < 0 else Q; parts.append((V, Q, "Sole", ex(V, f"shoe_{n}", np.ones((len(V), 3)))))
    if lod < 2:
        D = details(I, v, S, lod); parts += D
        for V, _, _, e in D:                                          # pockets, zips and buttons keep their height above the cloth
            e["drape"] = .006+.010*(v["bottom"] == "skirt")+np.clip(I["body"](V.astype(K.F)), -.004, .02)
        for V, Q, m in glasses(I, v, v["glasses"] == 2) if v.get("glasses") and v["hat"] != "moto" else []:
            parts.append((V, Q, m, ex(V, "head", np.ones((len(V), 3)))))
    if v["bag"] != "none" and lod < 2:
        for tag, p, r, d in strap(I, v, S, v["bag"]):
            nrm = K.unit(d); tan = K.unit(np.gradient(p, axis=0)); wd = K.unit(np.cross(tan, nrm)); t = .0028; ring = [(-1, -.4), (-.85, 1), (.85, 1), (1, -.4), (.6, -1), (-.6, -1)]
            V = np.stack([p+wd*r*a+nrm*t*b for a, b in ring], 1).reshape(-1, 3); n = len(ring); caps = np.array([[0, 1, 2, 3], [0, 3, 4, 5]])
            Q = np.vstack([K.grid_faces(len(p), n, True), caps[:, ::-1], caps+(len(p)-1)*n]); Q = Q[:, ::-1] if K.volume(V, Q) < 0 else Q
            parts.append((V, Q, "Bag", ex(V, "top" if tag == "strap" else tag, np.ones((len(V), 3))*.8)))
    for i, (V, Q, m, e) in enumerate(parts):                          # keep the four strongest influences only
        o = np.argsort(-e["w"], 1)[:, :4]; e.setdefault("drape", np.full(len(V), -1.)); e["wi"], e["ww"] = o.astype(np.uint8), np.take_along_axis(e["w"], o, 1).astype(K.F); del e["w"]
    M = K.merge(parts); M["tint"] = M["tint"].astype(K.F); M["ww"] /= M["ww"].sum(1, keepdims=True)
    M["drape"] = np.where(M["v"][:, 2] < S["thigh_R"][2]+.01*H, M["drape"], -1.); M["legr"] = _leg_radii(legv, S) if legv is not None else None
    return M


LEG = (("thigh", "shin"), ("shin", "foot"))


def _leg_radii(V, S):
    """How far trousers (or bare legs) reach from the bone line, in 8 steps along thigh and shin."""
    out = {}
    for n, s in SIDES:
        P = V[V[:, 0]*s > .012]
        for a, b in LEG:
            A, B = np.asarray(S[f"{a}_{n}"], float), np.asarray(S[f"{b}_{n}"], float); L = np.linalg.norm(B-A); d = (B-A)/L; q = (P-A) @ d; r = np.linalg.norm(P-A-q[:, None]*d, axis=1); x = np.clip(q/L*8, 0, 7.99).astype(int)
            out[a, n] = np.array([np.percentile(r[(x == i) & (q > 0) & (q < L)], 90) if ((x == i) & (q > 0) & (q < L)).sum() > 3 else 0. for i in range(8)])
    return out


def drape(V, M, q_R, J, S):
    """Coat tails and skirts hang by skin weights that follow the thighs only in part; here the legs push the cloth outward, so that a knee never
    comes through it. Each cloth vertex moves along its outward direction to the leg's surface; beside the leg the cloth falls off like a stretched sheet."""
    m = np.flatnonzero(M["drape"] > 0) if M.get("legr") else ()
    if not len(m):
        return V
    P, gap, R = V[m].astype(float), M["drape"][m], np.asarray(q_R["pelvis"], float); o = M["v"][m]*[1., 1.35, 0]; o = o-[0, float(np.mean(o[:, 1])), 0]; o = unit3(o) @ R.T; o[:, 2] = 0; o = unit3(o); push = np.zeros(len(m))
    for n, _ in SIDES:
        for a, b in LEG:
            A, B = np.asarray(J[f"{a}_{n}"], float), np.asarray(J[f"{b}_{n}"], float); L = np.linalg.norm(B-A); d = (B-A)/L; stand = float(K.smoothstep(.45, .75, np.array(-d[2]))) if a == "thigh" else stand
            q = (P-A) @ d; q = np.clip(q, 0, L); r = np.interp(q/L*8, np.arange(8)+.5, M["legr"][a, n])+gap; e = P-A-q[:, None]*d; on = np.einsum("ij,ij->i", e, o); side = np.sqrt(np.maximum(np.einsum("ij,ij->i", e, e)-on**2, 0))
            c = .8*r; t = np.where(side < c, np.sqrt(np.maximum(r*r-side**2, 0)), .6*r-(side-c)*1.333)-on
            push = np.maximum(push, t*stand*(r > gap+.01))
    z0 = S["thigh_R"][2]; top = K.smoothstep(z0+.01, z0-.07, M["v"][m][:, 2]) if False else 1-K.smoothstep(z0-.07, z0+.01, M["v"][m][:, 2]); out = V.copy(); out[m] += o*(np.minimum(push, .22)*top)[:, None]
    return out


def unit3(v):
    return v/np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-9)


def tint(name, V, v, I, f):
    """Per-vertex colour multiplier: creases, seams, wear and facial colour."""
    T = np.ones((len(V), 3)); H = v["height"]; mix = lambda T, m, c: T*(1-m[:, None])+T*np.array(c)*m[:, None]; z = V[:, 2]
    if name in ("head", "eyes"):
        q = (V-I["hc"])/I["h"]; ax = np.abs(q[:, 0]); g = lambda cx, cy, cz, r: np.exp(-(((ax-cx)/r[0])**2+((q[:, 1]-cy)/r[1])**2+((q[:, 2]-cz)/r[2])**2))
        if name == "eyes":
            iris = 1-K.smoothstep(.026, .036, np.hypot(ax-.137, q[:, 2]-.022)); return T*(1-.93*iris[:, None])*(1-.45*K.smoothstep(.028, .044, q[:, 2]))[:, None]
        T = mix(T, np.clip((1.15 if v["fem"] > .5 else .9)*g(0, .39, -.256, (.085, .06, .036)), 0, 1), (.74, .46, .45) if v["fem"] > .5 else (.80, .60, .56))
        T = mix(T, .7*g(0, .41, -.256, (.075, .06, .009)), (.35, .25, .25))
        brow = np.exp(-((ax-.135)/.085)**4-((q[:, 2]-.125-.10*(ax-.135)*(ax < .15))/(.020 if v["fem"] > .5 else .027))**2)*(q[:, 1] > .2); T = mix(T, .85*brow, (.22, .18, .15))
        T = mix(T, .40*g(.2, .27, -.09, (.08, .1, .07)), (1.0, .70, .66)); T = mix(T, .30*g(0, .44, -.12, (.05, .06, .05)), (1., .74, .70))
        T = mix(T, .55*g(.137, .36, .045, (.085, .08, .040)), (.50, .40, .38)); T = mix(T, .30*g(.137, .36, -.03, (.07, .08, .03)), (.70, .58, .60))
        T = mix(T, .75*g(.032, .40, -.150, (.018, .06, .012)), (.25, .18, .17))
        b = v.get("beard", 0)
        if b:
            m = (1-K.smoothstep(-.30, -.13, q[:, 2]-.22*np.maximum(ax-.16, 0)*3))*K.smoothstep(.0, .12, q[:, 1])*(q[:, 2] > -.53); m = np.maximum(m, .9*g(0, .40, -.195, (.10, .08, .022)))
            hc_ = np.asarray(v["colours"]["hair"])/np.maximum(v["colours"]["skin"], 1e-3) if b == 2 else np.array([.55, .52, .52]); T = mix(T, (.92 if b == 2 else .55)*m*(1-g(0, .39, -.262, (.075, .07, .030))), np.minimum(hc_, 1.2))
        T = mix(T, .50*(1-K.smoothstep(-.62, -.44, q[:, 2])), (.6, .52, .5))
        return T
    if name == "hair":
        d = (V-I["hc"])/I["h"]; return T*(.80+.35*K.smoothstep(-.3, .45, d[:, 2])+.12*np.sin(60*np.arctan2(d[:, 0], d[:, 1]+.1)+4*np.sin(d[:, 2]*8)))[:, None]
    fold = I["FD"].get(name)
    if fold is not None:
        T = T*np.clip(1+fold(V.astype(K.F))*20/I["k"], .55, 1.10)[:, None]
    if name in ("bottom", "top"):                                     # looking up into a garment: dark
        low = I["hem"] if name == "top" else float(z.min()); nz_ = K.unit(K.grad(f, V, .004)[0])[:, 2]; T = T*np.where((nz_ < -.8) & (z < low+.012*H), .06, 1.)[:, None]
    fab = v.get("fabric", {})
    if name == "bottom":
        if fab.get("Bottom") == "Denim":                              # washed on the thighs and knees, dark in the seams
            x = np.abs(V[:, 0])-.055*H; w = np.exp(-(x/(.030*H))**2)*(V[:, 1] > 0)*(.55*np.exp(-((z-.42*H)/(.07*H))**2)+.40*np.exp(-((z-.29*H)/(.035*H))**2)); T = T*(1+.75*w)[:, None]
            T = T*(1-.35*np.exp(-((np.abs(V[:, 0])-.100*H+.18*np.maximum(.4*H-z, 0))/.005)**2)*(np.abs(V[:, 1]) < .02*H))[:, None]
        if I["tucked"]:
            T = np.where((z > I["zw"]-.034*H)[:, None], T*[.35, .30, .28], T)
        T = T*(.72+.28*K.smoothstep(I["zend"], I["zend"]+.05*H, z))[:, None] if v["bottom"] == "trousers" else T
    elif name == "top":
        T = T*(1-.30*np.exp(-((z-I["hem"]-.012*H)/.004)**2))[:, None]
        al, th, arm, s = I["arm"](V.astype(K.F)); T = T*(1-.45*arm*np.exp(-((al-.306*H)/.005)**2))[:, None]
        T = T*(1-.30*(1-arm)*np.exp(-((np.abs(V[:, 0])-.092*H)/(.012*H))**2)*(z < .755*H)*(z > I["hem"]))[:, None]         # shade under the arm
    elif name == "inner":
        T = T*(1-.45*K.smoothstep(.012*H, .05*H, np.abs(V[:, 0])))[:, None]
    elif name[:3] == "leg" or name[:3] == "arm" or name[:4] == "hand":
        T = T*(1+.05*np.sin(V[:, 2:3]*40)*[1, .6, .5])
    return T


def umbrella(lod=0, radius=.53):
    """Open umbrella around the grip origin, shaft +Z. mats: Umbrella, Metal, Grip."""
    nr, nt = {0: (15, 64), 1: (8, 32), 2: (5, 16)}[lod]; ribs = 8; top = .66; sag = .25; parts = []
    u = np.linspace(0, 1, nr+1)[1:]; th = np.arange(nt)*2*np.pi/nt
    U, TH = np.meshgrid(u, th, indexing="ij")
    c = np.cos(ribs*TH); g = .5-.5*c                      # 0 on a rib, 1 mid panel
    arc = np.sin(U*1.12)/np.sin(1.12)
    r = radius*arc*(1-.055*g*U**2); z = top-sag*(1-np.cos(U*1.12))/(1-np.cos(1.12))-.022*g*U*(1-.4*U)
    V = np.stack([r*np.cos(TH), r*np.sin(TH), z], -1).reshape(-1, 3); Q = K.grid_faces(nr, nt, True)
    ring = [0, nt//4, nt//2, 3*nt//4]                     # quad cap: collapse the first ring to a small disc
    V[:nt] = np.stack([.012*np.cos(th), .012*np.sin(th), np.full(nt, top)], 1)
    j = np.arange(nt//2-1); Q = np.vstack([Q, np.stack([j, j+1, nt-2-j, nt-1-j], 1)])
    if (lambda n: n[2])(np.cross(V[Q[nt*2, 1]]-V[Q[nt*2, 0]], V[Q[nt*2, 3]]-V[Q[nt*2, 0]])) < 0:
        Q = Q[:, ::-1]
    if lod < 2:
        V, Q = K.thicken(V, Q, .0016)
    parts.append((V, Q, "Umbrella", {}))
    s = {0: 8, 1: 6, 2: 4}[lod]
    parts.append((*K.tube([(0, 0, -.03), (0, 0, .3), (0, 0, top+.045)], [.0052, .0052, .0035], s), "Metal", {}))
    a = np.linspace(0, np.pi, 9 if lod == 0 else 5)
    grip = [(0, 0, .055), (0, 0, 0), (0, 0, -.075)]+[(0, -.030+.030*np.cos(x), -.085-.030*np.sin(x)) for x in a]
    parts.append((*K.tube(grip, .0105, s+2 if lod < 2 else 4), "Grip", {}))
    if lod < 2:
        for i in range(ribs):
            t = i*2*np.pi/ribs; d = np.array([np.cos(t), np.sin(t), 0]); x = np.linspace(0, 1, 7)
            p = d*(radius*np.sin(x*1.12)/np.sin(1.12)*.995)[:, None]; p[:, 2] = top-sag*(1-np.cos(x*1.12))/(1-np.cos(1.12))-.004
            parts.append((*K.tube(p, .0016, 4), "Metal", {}))
            parts.append((*K.tube([(d*.006)+[0, 0, top-.17], p[3]], .0014, 4), "Metal", {}))
    return K.merge(parts)


def deform(M, q_R, J, S):
    """Linear blend skinning. q_R: {bone:[3,3]}, J: {bone:[3]}. Returns posed vertices."""
    A = np.stack([np.asarray(q_R[b], float) for b in BONES]); T = np.stack([J[b]-A[i] @ S[b] for i, b in enumerate(BONES)])
    V, wi, ww = M["v"].astype(float), M["wi"], M["ww"]; out = np.zeros_like(V)
    for j in range(wi.shape[1]):
        out += ww[:, j, None]*(np.einsum("nij,nj->ni", A[wi[:, j]], V)+T[wi[:, j]])
    return out
