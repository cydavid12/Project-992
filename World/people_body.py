"""Original anonymous people: seeded variants and their layered, skinned meshes. Pure numpy."""
import numpy as np
import people_core as K
from people_motion import BONES, SIDES, skeleton

SHAPES = 24                       # distinct bodies per season and kind; colours vary per person
KINDS = ("adult", "senior", "child", "hiker")
SEASONS = ("spring", "summer", "autumn", "winter")
CELL = {0: dict(cloth=.011, head=.0052, hand=.0052, shoe=.0075, bag=.011),
        1: dict(cloth=.020, head=.0115, hand=.0095, shoe=.014, bag=.020),
        2: dict(cloth=.036, head=.024, hand=.019, shoe=.026, bag=.034)}


def lin(hexs):
    c = np.array([int(hexs[i:i+2], 16) for i in (0, 2, 4)])/255
    return tuple(float(x) for x in np.where(c <= .04045, c/12.92, ((c+.055)/1.055)**2.4))


SKIN = [lin(c) for c in ("EBC3A5", "DDAA86", "C98F68", "AC7550", "8A5A3C", "67412B", "472C1F", "F0D0B8")]
HAIR = [lin(c) for c in ("17120F", "241A14", "3A281C", "5A3F28", "8A6A44", "6E3A22", "8D8A86", "C9C5BF")]
CLOTH = {"dark": ("1D2026", "2B2E33", "23303F", "3A3431", "2E3B34", "4A2F2F", "44474C"),
         "mid": ("5C6470", "7A6A58", "6B705C", "8A5B46", "4F6272", "76525A", "8C8577"),
         "light": ("C9C2B4", "D8D5CE", "B7BFC4", "CDB9A0", "A9B4A6", "D9C7C0"),
         "accent": ("A63A2E", "C08A2E", "2F6E73", "3F5B8C", "7E8F3C", "B35C6A", "D07A3A")}
UMB = ("16181C", "16181C", "1D2A3D", "3B1F26", "2F4A44", "8C2F2A", "C6B48A", "4A5560")


def variant(seed, season="autumn", kind=None, umbrella=False):
    """Deterministic person. Shape comes from a small shared pool, colours from the full seed."""
    if season not in SEASONS:
        raise ValueError(f"unknown season {season!r}")
    seed = int(seed)
    c = np.random.default_rng([seed, 1])
    if kind is None:
        kind = c.choice(["adult", "senior", "child"], p=[.84, .11, .05])
    if kind not in KINDS:
        raise ValueError(f"unknown kind {kind!r}")
    if umbrella and kind == "child":
        kind = "adult"
    b = seed % SHAPES
    r = np.random.default_rng([b, SEASONS.index(season), KINDS.index(kind), 2])
    fem = b % 2; f = float(np.clip((.8 if fem else .2) + r.normal(0, .12), 0, 1))
    H = {"adult": 1.76-.125*fem, "senior": 1.70-.12*fem, "hiker": 1.75-.10*fem, "child": 1.24}[kind]
    H *= float(1 + np.clip(r.normal(0, .035), -.07, .07)) if kind != "child" else r.uniform(.88, 1.15)
    ch = lambda items, p: str(r.choice(items, p=p))
    if kind == "hiker":
        outer, bottom, hat = "jacket", "trousers", ch(["beanie", "cap", "none"], [.5, .3, .2])
    elif season == "winter":
        outer = ch(["coat", "longcoat", "puffer", "jacket"], [.36, .24, .26, .14]); bottom = "trousers"
        hat = ch(["beanie", "none", "hood"], [.34, .54, .12])
    elif season == "summer":
        outer = ch(["none", "jacket"], [.92, .08])
        bottom = ch(["trousers", "shorts", "skirt"], [.45, .25, .30] if fem else [.6, .4, 0]); hat = ch(["none", "cap"], [.86, .14])
    else:
        outer = ch(["coat", "jacket", "none", "longcoat"], [.34, .38, .16, .12])
        bottom = ch(["trousers", "skirt"], [.8, .2] if fem else [1, 0]); hat = ch(["none", "beanie", "cap"], [.84, .08, .08])
    if kind == "child":
        outer = "puffer" if season == "winter" else "jacket" if season != "summer" else "none"
        bottom = "trousers" if season != "summer" else "shorts"
    hair = ch(["bob", "long", "bun", "pony", "short"], [.24, .32, .18, .16, .10]) if fem else ch(["short", "crop", "wavy"], [.5, .25, .25])
    bag = "backpack" if kind == "hiker" else ch(["none", "cross", "tote", "backpack"], [.46, .2, .16, .18])
    pick = lambda g: lin(str(c.choice(CLOTH[g])))
    tone = "light" if season == "summer" else "mid"
    age = kind == "senior"
    v = dict(seed=seed, shape=b, season=season, kind=str(kind), height=float(H), fem=f,
             weight=float(np.clip(r.normal(.25, .3), -.2, 1.0)), shoulder=1.05-.10*f,
             outer=outer, bottom=bottom, hat=hat, hair=hair, bag=bag, scarf=bool(season == "winter" and r.random() < .5),
             bulk={"puffer": 1., "coat": .5, "longcoat": .5, "jacket": .35}.get(outer, 0.),
             sleeves="short" if season == "summer" and outer == "none" else "long",
             umbrella=bool(umbrella), clear_umbrella=bool(umbrella and c.random() < .3), hold=1.0 if c.random() < .8 else -1.0,
             colours=dict(skin=SKIN[c.integers(len(SKIN))], hair=HAIR[c.choice([6, 7])] if age else HAIR[c.integers(6)],
                          top=pick(str(c.choice([tone, "light", "accent"], p=[.5, .35, .15]))), bottom=pick(str(c.choice(["dark", "mid"], p=[.75, .25]))),
                          outer=pick(str(c.choice(["dark", "mid", "accent" if kind in ("hiker", "child") else "light"], p=[.55, .27, .18]))),
                          shoe=pick(str(c.choice(["dark", "light"], p=[.72, .28]))), accent=pick("accent"),
                          bag=pick(str(c.choice(["dark", "mid"]))), umb=lin(str(c.choice(UMB)))))
    if v["colours"]["skin"] in SKIN[3:7] and not age:      # dark complexions keep dark hair
        v["colours"]["hair"] = HAIR[seed % 3 % 2]
    return v


def shape_key(v):
    return f"{v['kind']}_{v['season']}_{v['shape']:02d}"


# ---------- fields ----------
def fields(v, detail=True):
    H = v["height"]; S = skeleton(v); f, wt = v["fem"], v["weight"]; ch = v["kind"] == "child"
    k = H/1.75; leg = S["thigh_R"][2]
    zc = leg-.055*H                                       # crotch
    zsh = S["uarm_R"][2]; zn = S["neck"][2]; sw = v["shoulder"]
    zs = [zc-.03*H, zc, leg-.005*H, leg+.045*H, .615*H if not ch else .60*H, .665*H, .725*H, zsh-.015*H, zsh+.012*H, zn+.012*H]
    ax = np.array([.070, .088, .095+.008*f, .088+.004*f, .078-.008*f, .083-.006*f, .096*sw, .100*sw, .078*sw, .036])*H
    by = np.array([.050, .058, .064+.004*f, .058, .053-.003*f, .057, .066, .058, .046, .034])*H
    cy = np.array([-.008, -.010, -.012, -.006, .000, .000, .000, -.007, -.012, -.014])*H
    fat = np.array([.2, .5, .8, 1, 1.2, 1., .7, .3, .2, .15])*wt*.022*H
    ax, by, cy = ax+fat, by+fat*1.25, cy+fat*.45
    trunk = lambda e, lo=None: K.trunk(zs, ax+e, by+e, cy, 2.35)
    bust = []
    if f > .5 and not ch:
        bust = [K.ellipsoid((s*.044*H, .044*H, .722*H), (.040*H, .034*H, .038*H)) for s in (1, -1)]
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
            fs.append(K.ellipsoid(a+np.array([-s*.012*H, 0, .002*H]), np.array([.036, .036, .034])*H*(1-.1*f)+e))
            fs.append(K.limb((s*.020*H, -.016*H, zn-.002*H), a+np.array([-s*.01*H, -.002*H, .006*H]),
                             (0, 1), (.026*H+e*.7, .026*H+e*.8)))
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
    wide = 1-.05*f+.05*wt
    head = [K.ellipsoid(P(0, -.06, .14), r_(.335*wide, .42, .36)), K.ellipsoid(P(0, .10, -.12), r_(.262*wide, .285, .335)),
            K.ellipsoid(P(0, .30-.02*f, -.41), r_(.095-.02*f, .08, .07))]
    for s in (1, -1):
        head += [K.limb(P(s*.235*wide, -.02, -.20), P(s*.05, .27, -.40), (0, 1), (.075*h, .07*h)),
                 K.ellipsoid(P(s*.175, .245, -.05), r_(.10, .10, .085)),
                 K.limb(P(s*.05, .345, .125), P(s*.21, .275, .115), (0, 1), (.042*h, .035*h))]
    headf = K.union(head, .085*h)
    nose = K.union([K.limb(P(0, .365, .06), P(0, .462, -.105), (0, 1), (.026*h, .043*h)),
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
    zw = leg+.075*H
    if v["bottom"] in ("trousers", "shorts"):
        ease = (.006+.004*(v["shape"] % 3))*k; zend = zt-.004*H if v["bottom"] == "trousers" else .30*H
        lg = K.union(legs(ease, zend, .010*k), .012*k); tr = trunk(.005*k)

        def bot(p):
            d = K.smin(lg(p), K.smax(tr(p), p[:, 2]-zw, .01), .035*k)
            d = K.smax(d, zend-p[:, 2], .005)
            if detail:
                d = d+cuffwrinkle(p, S["shin_R"][2], .07*k, .0045, .046)+cuffwrinkle(p, zend+.05*k, .05*k, .0055, .036)+wave(p, .0032, .16, 1.+v["shape"])
            return d
        R["bottom"] = (bot, "Bottom", "bottom", (-.17*H, -.14*H, zend), (.17*H, .15*H, zw+.02))
    else:
        zh = (.24+.07*(v["shape"] % 3))*H; nf = 9+v["shape"] % 5
        zz = [zh-.02*H, zh, leg-.05*H, leg+.02*H, zw, zw+.04*H]
        fl = .112+.012*(v["shape"] % 4)
        a_ = np.array([fl+.004, fl, .107, .104, .088, .085])*H+wt*.018*H; b_ = np.array([fl*.88+.004, fl*.88, .082, .074, .062, .06])*H+wt*.02*H
        sk = K.trunk(zz, a_, b_, [0, 0, -.006*H, -.01*H, -.004*H, 0], 2.1)

        def skirt(p):
            th = np.arctan2(p[:, 0], p[:, 1]); g = np.clip((leg+.02*H-p[:, 2])/(leg-zh), 0, 1)
            d = sk(p)+(.012*k*g*np.cos(nf*th+1.3*np.sin(2*th)) if detail else 0)
            d = K.smax(d, np.maximum(zh-p[:, 2], p[:, 2]-zw), .004)
            return K.smax(d, -np.maximum(d+.017, p[:, 2]-zh-.10*H), .003)
        R["bottom"] = (skirt, "Bottom", "skirt", (-.18*H, -.16*H, zh), (.18*H, .16*H, zw+.02))

    # ----- shoes
    boot = v["season"] == "winter" or v["kind"] == "hiker"
    for n, s in SIDES:
        a = S[f"foot_{n}"]; x = a[0]; g = H*(1-.05*f)*(1.08 if ch else 1)
        Y = lambda y, z, o=0.: np.array([x+s*o*g, y*g, z*H])
        up = K.union([K.limb(Y(-.024, .024), Y(.060, .020, .002), (0, .5, 1), (.0215*g, .0205*g, .0215*g), .86),
                      K.limb(Y(.055, .0175, .002), Y(.098, .0140, -.001), (0, .55, 1), (.0225*g, .0205*g, .0135*g)),
                      K.limb(Y(-.012, .026), Y(-.010, .085 if boot else .046), (0, 1), (.0200*g, .0245*g if boot else .0195*g))], .016*k)
        sole = lambda p, x=x, g=g, s=s: np.hypot((p[:, 0]-x)/(np.interp(p[:, 1], np.array([-.047, -.02, .02, .065, .10, .118])*g,
                np.array([.0165, .0215, .0195, .0275, .0235, .010])*g)), np.maximum(np.maximum(-.030*g-p[:, 1], p[:, 1]-.100*g), 0)/(.019*g))

        def shoe(p, up=up, sole=sole):
            d = K.smax(up(p), -p[:, 2]+.002, .004)
            sl = K.smax((sole(p)-1)*.019*H, np.abs(p[:, 2]-.0085*k)-.0085*k, .006*k)
            return K.smin(d, sl, .0025)
        R[f"shoe_{n}"] = (shoe, "Shoe", f"shoe_{n}", (x-.035*H, -.052*H, 0), (x+.035*H, .125*H, .115*H if boot else .075*H))

    # ----- tops
    hoodup = v["hat"] == "hood"
    e_in = (.006 if v["sleeves"] == "short" else .010)*k
    has_outer = v["outer"] != "none"
    tee = v["sleeves"] == "short"
    collar_r = lambda e: K.limb((0, -.016*H, zn-.012*H), (0, -.010*H, zn+.012*H), (0, 1), (.047*H+e, .043*H+e))
    innertr = trunk(e_in)
    neckhole = K.ellipsoid((0, .012*H, zn+.018*H), (.040*H, .046*H, .026*H))
    if has_outer:
        def inner(p):
            d = K.union([innertr, collar_r(0)]+bust, .03*k)(p)
            return K.smax(d, .66*H-p[:, 2], .01)
        R["inner"] = (inner, "Top", "torso", (-.13*H, -.10*H, .66*H), (.13*H, .12*H, zn+.03*H))
    e = {"none": e_in, "jacket": .018*k, "coat": .020*k, "longcoat": .021*k, "puffer": .034*k}[v["outer"]]
    hem = {"none": leg+.015*H, "jacket": leg-.010*H, "coat": (.36+.05*(v["shape"] % 2))*H, "longcoat": .235*H, "puffer": leg-.03*H}[v["outer"]]
    slv = sleeve(e*.72+(.004*k if tee else 0), .97, .004*k)
    ot = trunk(e)
    ext = None
    if hem < zc+.02*H:
        zz = [hem-.03*H, hem, zc, leg+.02*H, leg+.08*H]
        fl = .012*H*(zc-hem)/(.2*H)
        ew = ax[3]+e
        ext = K.trunk(zz, [.112*H+wt*.02*H+e*.5+fl, .112*H+wt*.02*H+e*.5+fl, .103*H+wt*.02*H+e*.6, ax[2]+e, ew],
                      [.094*H+wt*.02*H+e*.5+fl, .094*H+wt*.02*H+e*.5+fl, .080*H+wt*.02*H+e*.6, by[2]+e, by[3]+e],
                      [0, 0, -.008*H, cy[2], cy[3]], 2.3)
    openf = has_outer and v["outer"] != "puffer" and v["shape"] % 4 != 0 and not v["scarf"]
    vz = (.70 if v["shape"] % 2 else .665)*H
    nf = 7+v["shape"] % 4
    armcut = .078*H if tee else None

    def topf(p):
        z = p[:, 2]
        parts = [ot(p), slv(p)]
        if tee:                                           # short sleeve ends above the elbow
            sl = parts[1]
            for n, s in SIDES:
                a = S[f"uarm_{n}"]; d_ = K.unit(S[f"farm_{n}"]-a)
                sl = np.where(p[:, 0]*s > .02, K.smax(sl, (p-a) @ d_-armcut, .004), sl)
            parts[1] = sl
        d = K.smin(parts[0], parts[1], .034*k)
        for b in bust:
            d = K.smin(d, b(p)-e, .04*k)
        if ext is not None:
            x = ext(p)
            if detail:
                th = np.arctan2(p[:, 0], p[:, 1]); g = np.clip((leg-z)/(leg-hem), 0, 1)
                x = x+.007*k*g*np.cos(nf*th+1.1*np.sin(3*th))
            d = K.smin(d, x, .03*k)
        if v["outer"] in ("coat", "longcoat", "jacket"):  # raised collar
            c = collar_r(.013*k)(p)
            c = K.smax(c, z-(zn+.020*H-.35*np.maximum(p[:, 1], 0)), .008)
            d = K.smin(d, c, .014*k)
        elif v["outer"] == "puffer":
            d = K.smin(d, collar_r(.018*k)(p), .02*k)
            if detail:
                along = np.where(np.abs(p[:, 0]) < .115*H, z, np.linalg.norm(p-S["uarm_R"]*np.where(p[:, :1] > 0, 1, [-1, 1, 1]), axis=1)+zsh)
                d = d+.0075*k*(1-np.abs(np.sin(along*np.pi/(.062*k)))**.55*1.0)
        if openf:                                         # lapel opening shows the layer beneath
            half = np.clip((z-vz)/(zn-vz), 0, 1.3)*.030*H
            cut = np.maximum(np.maximum(np.abs(p[:, 0])-half, vz-z), .0-p[:, 1])
            d = K.smax(d, -cut, .006*k)
        else:
            d = K.smax(d, -neckhole(p), .006*k)
        d = K.smax(d, hem-z, .006*k)
        cav = np.maximum(d+(.016 if detail else .03), z-hem-(.09*H if ext is not None else .02*H))
        d = K.smax(d, -cav, .003)
        if detail and v["outer"] != "puffer":
            ex = np.abs(p[:, 0])-np.abs(S["farm_R"][0]); ez = z-S["farm_R"][2]
            al = (ex*np.sin(.61)-ez*np.cos(.61))
            arm = K.smoothstep(.13*H, .16*H, np.abs(p[:, 0]))
            d = d+arm*.0045*np.exp(-(al/(.09*k))**2)*np.sin(al*2*np.pi/.032+p[:, 1]*30)
            d = d+(1-arm)*cuffwrinkle(p, .635*H, .05*k, .0022, .045)+wave(p, .0042, .21, 2.+v["shape"])+wave(p*[1.6, 1.6, .55], .0022, .10, 5.+v["shape"])
        return d
    hx = S["hand_R"][0]+.05*H
    R["top"] = (topf, "Outer" if has_outer else "Top", "top", (-hx, -.16*H, min(hem, S["hand_R"][2]-.04*H)), (hx, .17*H, zn+.05*H))

    # ----- hair and headwear
    cap = K.union([K.ellipsoid(P(0, -.06, .14), r_(.335*wide, .42, .36)), K.ellipsoid(P(0, -.12, -.05), r_(.31*wide, .33, .33))], .1*h)
    face = K.ellipsoid(P(0, .47, -.20), r_(.285, .40, .47))
    st = v["hair"]; hat = v["hat"]
    ha = .010 if hat in ("beanie", "hood") else {"crop": .030, "short": .058, "wavy": .085}.get(st, .055)

    def strands(p, a, n):
        q = p-hc; th = np.arctan2(q[:, 0], q[:, 1]+.06*h)
        return a*h*np.sin(n*th+2.2*np.sin(q[:, 2]*9/h)+3*np.sin(q[:, 1]*5/h))
    extra = []
    if st == "bob":
        extra = [K.ellipsoid(P(0, -.09, -.06), r_(.40, .42, .44))]
    elif st == "long":
        extra = [K.ellipsoid(P(0, -.10, -.02), r_(.39, .42, .42)),
                 K.limb(P(0, -.24, -.05), P(0, -.44, -1.02), (0, .5, 1), (.32*h, .30*h, .15*h), .62, (0, 1, 0))]
    elif st == "bun":
        extra = [K.ellipsoid(P(0, -.47, .24), r_(.17, .15, .16))]
    elif st == "pony":
        extra = [K.limb(P(0, -.42, .22), P(0, -.58, -.55), (0, .15, .5, 1), (.07*h, .12*h, .11*h, .04*h), bow=(0, -.07*h, 0))]
    low = {"bob": -.40, "long": -1.15}.get(st, -.27)
    ex = K.union(extra, .06*h) if extra else None

    def hairf(p):
        q = (p-hc)/h
        d = cap(p)-ha*h*(.75+.5*K.smoothstep(-.1, .4, q[:, 2]))
        d = K.smax(d, (-.27-q[:, 2]+.25*np.maximum(q[:, 1], 0))*h, .03*h)
        if ex is not None:
            d = K.smin(d, ex(p), .06*h)
        d = d+(strands(p, .010, 19) if detail else 0)
        d = K.smax(d, -face(p), .03*h)
        if st not in ("bob", "long"):                      # clear the ears
            er = K.ellipsoid(P(0, .05, -.10), r_(.9, .13, .17))
            d = K.smax(d, -er(p), .03*h)
        d = K.smax(d, (low-q[:, 2])*h, .03*h)
        return d
    lo, hi = P(-.55, -.85, min(low, -.62 if st == "pony" else low)-.05), P(.55, .50, .66)
    R["hair"] = (hairf, "Hair", "hair", lo, hi)
    if hat == "beanie":
        def bean(p):
            q = (p-hc)/h
            d = K.smax(cap(p)-.075*h, (.13+.12*q[:, 1]-q[:, 2])*h, .02*h)
            rim = np.abs(q[:, 2]-.12*q[:, 1]-.19)-.065
            d = K.smin(d, K.smax(cap(p)-.105*h, rim*h, .03*h), .015*h)
            return d+(.006*h*np.sin(30*np.arctan2(q[:, 0], q[:, 1])) if detail else 0)
        R["hat"] = (bean, "Knit", "head", P(-.5, -.6, -.05), P(.5, .5, .66))
    elif hat == "cap":
        def capf(p):
            q = (p-hc)/h
            d = K.smax(cap(p)-.075*h, (.17-q[:, 2])*h, .02*h)
            brim = np.maximum(np.hypot(q[:, 0]/.30, (q[:, 1]-.30)/.40)-1, 0)*.3
            br = np.hypot(brim, q[:, 2]-.215+.35*q[:, 0]**2+.10*np.maximum(q[:, 1]-.3, 0))-.017
            return K.smin(d, np.maximum(br, .2-q[:, 1])*h, .02*h)
        R["hat"] = (capf, "Knit", "head", P(-.5, -.6, .02), P(.5, .82, .66))
    elif hoodup:
        hd = K.union([K.ellipsoid(P(0, -.09, .08), r_(.43, .50, .47)), K.limb(P(0, -.12, -.2), P(0, -.12, -.62), (0, 1), (.40*h, .44*h))], .1*h)
        op = K.ellipsoid(P(0, .56, -.10), r_(.30, .50, .45))
        R["hat"] = (lambda p: K.smax(K.smax(hd(p), -(hd(p)+.05*h), .01*h), -op(p), .03*h), "Outer", "hair", P(-.62, -.75, -.95), P(.62, .55, .66))
    if v["scarf"]:
        def scarf(p):
            q = p-np.array([0, -.002*H, zn+.004*H], K.F); th = np.arctan2(q[:, 0], q[:, 1]); a = np.hypot(q[:, 0], q[:, 1]*.95)
            d = np.hypot(a-.052*H, (q[:, 2]+.10*q[:, 1]+.004*np.sin(2*th+1))*.72)-.0215*H
            d2 = K.limb((.018*H, .062*H, zn-.01*H), (.026*H, .088*H, .69*H), (0, 1), (.020*H, .024*H), .45, (0, 1, 0))(p)
            d = K.smin(d, d2, .012*k)
            return d+(.0022*np.sin(7*th+q[:, 2]*160) if detail else 0)
        R["scarf"] = (scarf, "Knit", "torso", (-.085*H, -.09*H, .66*H), (.085*H, .13*H, zn+.05*H))

    # ----- bags
    body = lambda p: K.smin(topf(p), ot(p), .001)
    zb = leg+.03*H
    if v["bag"] == "backpack":
        g = 1.25 if v["kind"] == "hiker" else 1.
        yb = float(np.max(-cy[4:8]+by[4:8]))+e
        c = np.array([0, -yb-.045*H*g, .715*H])
        pk = [K.rbox(c, (.082*H, .046*H*g, .125*H*g), .038*H), K.rbox(c+np.array([0, -.045*H*g, -.045*H]), (.062*H, .020*H, .062*H), .018*H)]
        if v["kind"] == "hiker":
            pk.append(K.limb(c+np.array([-.10*H, 0, .150*H]), c+np.array([.10*H, 0, .150*H]), (0, 1), (.032*H, .032*H)))
        pf = K.union(pk, .012*H)
        R["bag"] = (lambda p: K.smax(pf(p), -(ot(p)-.002), .004), "Bag", "bag_chest", c-np.array([.16, .12, .17])*H, c+np.array([.16, .10, .21])*H)
    elif v["bag"] in ("tote", "cross"):
        sd = -1.
        c = np.array([sd*(.125*H+e+wt*.02*H), .0, zb-.03*H]); hb = np.array([.024, .075, .062 if v["bag"] == "cross" else .095])*H
        bf = K.rbox(c, hb, .014*H, K.rot("y", -sd*.10))
        R["bag"] = (bf, "Bag", "bag_hip", c-hb-.03*H, c+hb+.03*H)
    return R, S, dict(body=topf, trunk=ot, h=h, hc=hc, hem=hem, zn=zn, e=e, vz=vz, openf=openf, S=S)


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
            C[:, ix[f"thigh_{n}"]] = m*(.80-.35*lower); C[:, ix[f"shin_{n}"]] = m*.35*lower
        C[:, ix["pelvis"]] = .20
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
            a = np.linspace(-.45*np.pi, 1.05*np.pi, 26)
            c = np.array([s*.058*H, -.005*H, .755*H]); d = np.stack([np.zeros_like(a), np.cos(a-np.pi/2+np.pi/2), np.sin(a)], 1)
            out.append(("bag_chest", _wrap(body, np.tile(c, (len(a), 1)), d, .005, .22*H), .0125*H, d))
    else:
        zb = S["thigh_R"][2]+.03*H; sh = np.array([.062*H if bag == "cross" else -.085*H, -.010*H, S["uarm_R"][2]+.02*H])
        hip = np.array([-.10*H, 0, zb+.015*H]); u = hip-sh; m = .5*(sh+hip); n = K.unit(np.cross(u, (0, 1, 0)))
        a = np.linspace(-.5*np.pi+.2, 1.5*np.pi-.2, 44); L = np.linalg.norm(u)/2
        if bag == "tote":
            a = np.linspace(-.5*np.pi+.15, 1.5*np.pi-.15, 44)
        d = np.stack([np.sin(a)*(-K.unit(u)[i])+np.cos(a)*(0, 1., 0)[i] for i in range(3)], 1)
        q = _wrap(f, np.tile(m, (len(a), 1)), d, .006, .40*H)
        out.append(("strap", q, .0085*H if bag == "cross" else .010*H, d))
    return out


def build(v, lod=0):
    """Rest-pose mesh dict: v, f, mat, mats, w[N,B], tint[N,3]."""
    if lod not in CELL:
        raise ValueError(f"lod must be 0, 1 or 2, got {lod}")
    H = v["height"]; F, S, I = fields(v, detail=lod == 0); C = CELL[lod]; parts = []
    k = H/1.75 if v["kind"] != "child" else .85
    for name, (f, mat, tag, lo, hi) in F.items():
        kind = ("head" if name in ("head", "eyes", "hair", "hat") else "hand" if name[:4] == "hand" else
                "shoe" if name[:4] == "shoe" else "bag" if name == "bag" else "cloth")
        c = C[kind]*k*(1.25 if name == "hair" else 1)
        if name[:3] == "arm" or name == "legs":
            c *= .8
        V, Q = K.mesh_field(f, lo, hi, c)
        parts.append((V, Q, mat, dict(w=skin(V, tag, S, H), tint=tint(name, V, v, I, f))))
    if v["bag"] != "none" and lod < 2:
        for tag, p, r, d in strap(I, v, S, v["bag"]):
            nrm = K.unit(d); tan = K.unit(np.gradient(p, axis=0)); wd = K.unit(np.cross(tan, nrm)); t = .0028
            ring = [(-1, -.4), (-.85, 1), (.85, 1), (1, -.4), (.6, -1), (-.6, -1)]
            V = np.stack([p+wd*r*a+nrm*t*b for a, b in ring], 1).reshape(-1, 3); n = len(ring)
            Q = K.grid_faces(len(p), n, True)
            caps = np.array([[0, 1, 2, 3], [0, 3, 4, 5]])
            Q = np.vstack([Q, caps[:, ::-1], caps+(len(p)-1)*n])
            if K.volume(V, Q) < 0:
                Q = Q[:, ::-1]
            w = skin(V, "top" if tag == "strap" else tag, S, H)
            parts.append((V, Q, "Bag", dict(w=w, tint=np.ones((len(V), 3)))))
    M = K.merge(parts); M["w"] = M["w"].astype(K.F); M["tint"] = M["tint"].astype(K.F)
    return M


def tint(name, V, v, I, f):
    """Per-vertex colour multiplier: contact shading in seams plus facial colour."""
    T = np.ones((len(V), 3)); H = v["height"]
    if name in ("head", "eyes"):
        q = (V-I["hc"])/I["h"]; ax = np.abs(q[:, 0])
        g = lambda cx, cy, cz, r: np.exp(-(((ax-cx)/r[0])**2+((q[:, 1]-cy)/r[1])**2+((q[:, 2]-cz)/r[2])**2))
        if name == "eyes":
            iris = K.smoothstep(.034, .026, 0) if False else 1-K.smoothstep(.022, .032, np.hypot(ax-.137, q[:, 2]-.022))
            return T*(1-.90*iris[:, None])
        mix = lambda T, m, c: T*(1-m[:, None])+T*np.array(c)*m[:, None]
        T = mix(T, np.clip(1.15*g(0, .39, -.256, (.085, .06, .036)), 0, 1), (.80, .52, .50))
        T = mix(T, .6*g(0, .41, -.256, (.075, .06, .008)), (.35, .25, .25))
        brow = np.exp(-((ax-.135)/.085)**4-((q[:, 2]-.125-.10*(ax-.135)*(ax < .15))/.022)**2)*(q[:, 1] > .2)
        T = mix(T, .80*brow, (.25, .20, .17))
        T = mix(T, .35*g(.2, .27, -.09, (.08, .1, .07)), (1.0, .72, .68))
        T = mix(T, .35*g(.137, .36, .03, (.08, .08, .05)), (.62, .52, .50))
        if v["fem"] < .5 and v["shape"] % 3 == 0 and v["kind"] != "child":
            b = K.smoothstep(-.10, -.26, 0) if False else (1-K.smoothstep(-.30, -.12, q[:, 2]))*K.smoothstep(-.02, .12, q[:, 1])*(q[:, 2] > -.52)
            T = mix(T, .55*b*(1-g(0, .39, -.256, (.09, .07, .04))), (.45, .40, .38))
        T = mix(T, .45*(1-K.smoothstep(-.62, -.46, q[:, 2])), (.6, .52, .5))
    elif name == "top" and v["outer"] != "none":
        z = V[:, 2]; zz = I["vz"] if I["openf"] else I["zn"]
        seam = np.exp(-((V[:, 0]-.012*H)/.006)**2)*(V[:, 1] > .02*H)*(z < zz)
        T *= (1-.45*seam)[:, None]
        pk = np.exp(-((z-(I["S"]["pelvis"][2]+.012*H))/.006)**2)*(np.abs(np.abs(V[:, 0])-.062*H) < .028*H)*(V[:, 1] > .03*H)
        T *= (1-.35*pk)[:, None]
    elif name == "inner":
        T *= (1-.25*K.smoothstep(.02*H, .05*H, np.abs(V[:, 0])))[:, None]
    elif name[:4] == "shoe":
        T *= np.where(V[:, 2:3] < .0165*H/1.75, .35, 1)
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
    out = np.zeros_like(M["v"], dtype=float)
    for i, b in enumerate(BONES):
        w = M["w"][:, i]; m = w > 0
        if m.any():
            out[m] += w[m, None]*((M["v"][m]-S[b]) @ np.asarray(q_R[b]).T+J[b])
    return out
