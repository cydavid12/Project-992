"""Things people carry, ride or stand behind. Original designs, no brands. Each mesh is rigid: v, f, mat, mats, tint, and hangs on one named part. Pure numpy."""
import functools
import numpy as np
import people_core as K


def _box(c, half, R=None):
    s = np.array([(x, y, z) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)], float)*half; V = (s if R is None else s @ np.asarray(R).T)+np.asarray(c, float)
    return V, np.array([(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)])


def _pack(parts):
    M = K.merge([(V, Q, m, dict(tint=np.ones((len(V), 3))*t)) for V, Q, m, t in parts]); M["tint"] = M["tint"].astype(K.F); return M


def _lathe(prof, n, c=(0, 0, 0), axis="z"):
    a = np.arange(n)*2*np.pi/n; V = np.array([(r*np.cos(t), r*np.sin(t), z) for r, z in prof for t in a]); Q = K.grid_faces(len(prof), n, True)
    if axis == "x":
        V = V[:, [2, 0, 1]]
    return V+np.asarray(c, float), (Q if K.volume(V, Q) >= 0 else Q[:, ::-1])


def _smooth(f, lo, hi, cell, mat, t=1.):
    V, Q = K.mesh_field(f, lo, hi, cell); return V, Q, mat, t


@functools.lru_cache(None)
def phone():
    """Held in the right or left hand: origin at the hand, screen toward -Y (the face), top along +Z."""
    return _pack([(*_box((0, 0, 0), (.036, .0040, .075)), "Rubber", 1.), (*_box((0, -.0044, .001), (.033, .0006, .070)), "Screen", 1.)])


@functools.lru_cache(None)
def cup():
    return _pack([(*_lathe([(.001, -.055), (.028, -.055), (.039, .045), (.040, .048)], 12), "Paper", 1.), (*_lathe([(.042, .046), (.042, .054), (.036, .060), (.001, .060)], 12), "Rubber", 1.)])


@functools.lru_cache(None)
def cane():
    return _pack([(*K.tube([(0, 0, .02), (0, 0, -.45), (0, 0, -.80)], [.010, .009, .008], 6), "Rubber", 1.), (*K.tube([(0, -.05, .025), (0, .01, .03), (0, .06, .02)], .012, 6), "Leather", 1.)])


@functools.lru_cache(None)
def pole():
    """Trekking pole: grip at the origin, tip 1.12 m below."""
    return _pack([(*K.tube([(0, 0, .06), (0, 0, -.12)], .014, 6), "Rubber", 1.), (*K.tube([(0, 0, -.10), (0, 0, -1.12)], [.008, .005], 6), "Metal", 1.), (*_lathe([(.001, -1.05), (.032, -1.05), (.032, -1.044), (.001, -1.04)], 8), "Rubber", 1.)])


def _wheel(r, tyre, spokes, lod, rim="Metal"):
    n = {0: 40, 1: 24, 2: 14}[lod]; a = np.arange(n)*2*np.pi/n; ring = lambda q: np.stack([0*a, q*np.cos(a), q*np.sin(a)], 1); up = (1, 0, 0)
    P = [(*K.tube(ring(r-tyre), tyre, 6 if lod < 2 else 4, closed=True, caps=False, up=up), "Rubber", 1.), (*K.tube(ring(r-2.3*tyre), tyre*.62, 4, closed=True, caps=False, up=up), rim, 1.),
         (*K.tube([(-.045, 0, 0), (.045, 0, 0)], .018, 6, up=(0, 1, 0)), "Metal", 1.)]
    for i in range(spokes if lod < 2 else 0):
        t = i*2*np.pi/spokes; s = .030*(-1)**i; P.append((*K.tube([(s, .016*np.cos(t+.9), .016*np.sin(t+.9)), (0, (r-2.3*tyre)*np.cos(t), (r-2.3*tyre)*np.sin(t))], .0011, 4), "Metal", 1.))
    return P


BIKE = dict(rear=(0, -.52, .335), front=(0, .55, .335), bb=(0, -.09, .285), head=(0, .37, .84), grip=(.265, .27, 1.03), wheel=.335, crank=.170, pedal=.115, dev=5.4)
SCOOT = dict(rear=(0, -.60, .225), front=(0, .66, .225), head=(0, .46, .88), grip=(.290, .33, 1.02), wheel=.225, foot=(.095, .16, .300), seat=.775, dev=1.41)


@functools.lru_cache(None)
def bicycle(seat, lod=0):
    """City bicycle, rigid parts by name. seat = saddle height."""
    B = {k: np.array(v, float) for k, v in BIKE.items() if k in ("rear", "front", "bb", "head")}; s = 8 if lod == 0 else 6 if lod == 1 else 4
    t = lambda pts, r, m="Paint", k=1.: (*K.tube(pts, r, s), m, k); top = np.array([0, -.265, seat-.05]); low = B["head"]-[0, -.02, .10]; se = np.array([0, -.215, .70])
    fr = [t([se-[0, 0, .02], B["head"]], .0145), t([B["bb"], low], .0175), t([B["bb"], se+[0, -.01, .04]], .0150), t([se, top], .0125, "Metal"), t([low-[0, -.02, .05], B["head"]+[0, -.005, .04]], .019)]
    for x in (.055, -.055):
        fr += [t([B["bb"]+[x*.5, 0, 0], B["rear"]+[x, 0, 0]], .0085), t([se+[x*.3, 0, -.01], B["rear"]+[x, 0, 0]], .0075)]
    sad = K.union([K.ellipsoid((0, -.325, seat-.012), (.072, .085, .030)), K.limb((0, -.29, seat-.008), (0, -.135, seat-.006), (0, 1), (.034, .016), .8)], .03)
    fr.append(_smooth(sad, (-.09, -.42, seat-.05), (.09, -.11, seat+.03), .016 if lod == 0 else .026, "Leather"))
    g = lambda c, a0, a1, r: np.array([(0, c[1]+r*np.cos(a), c[2]+r*np.sin(a)) for a in np.linspace(a0, a1, 9)])
    for c, a0, a1, w in ((BIKE["rear"], .15*np.pi, 1.05*np.pi, "f"),):
        p = g(c, a0, a1, .358); V = np.concatenate([p+[x, 0, 0] for x in (-.024, 0, .024)]).reshape(3, 9, 3).transpose(1, 0, 2).reshape(-1, 3); V[1::3, :] += K.unit(p-c)*.010; fr.append((*K.thicken(V, K.grid_faces(9, 3), .002), "Paint", 1.))
    fr += [t([(-.075, -.60, .72), (-.075, -.27, .70)], .006, "Rubber"), t([(.075, -.60, .72), (.075, -.27, .70)], .006, "Rubber"), t([(-.075, -.60, .72), (.075, -.60, .72)], .006, "Rubber"), t([(.07, -.58, .72), (.045, -.52, .335)], .005, "Rubber"), t([(-.07, -.58, .72), (-.045, -.52, .335)], .005, "Rubber"),
           (*_box((0, -.615, .70), (.030, .012, .018)), "TailLamp", 1.), (*_box((.052, -.28, .33), (.006, .24, .034)), "Rubber", 1.)]
    st = [t([B["head"]+[0, -.01, .02], B["head"]+[0, -.035, .17]], .012, "Metal")]
    for x in (.048, -.048):
        st.append(t([low-[-x*.4, -.02, .06], low+[x, .055, -.18], B["front"]+[x, 0, 0]], .0095))
    gx, gy, gz = BIKE["grip"]; st.append(t([(-gx-.05, gy-.06, gz), (-gx*.62, gy+.03, gz+.01), (-.05, .335, gz-.02), (.05, .335, gz-.02), (gx*.62, gy+.03, gz+.01), (gx+.05, gy-.06, gz)], .0115, "Metal"))
    for x in (1, -1):
        st.append(t([(x*(gx-.06), gy-.005, gz+.002), (x*(gx+.055), gy-.064, gz)], .0165, "Rubber"))
    p = g(BIKE["front"], .30*np.pi, .95*np.pi, .358); V = np.concatenate([p+[x, 0, 0] for x in (-.024, 0, .024)]).reshape(3, 9, 3).transpose(1, 0, 2).reshape(-1, 3); st.append((*K.thicken(V, K.grid_faces(9, 3), .002), "Paint", 1.))
    st.append((*_box((0, .47, .87), (.028, .030, .028)), "HeadLamp", 1.))
    cr = [(*_lathe([(.001, .044), (.095, .044), (.095, .048), (.001, .048)], 20 if lod < 2 else 10, axis="x"), "Metal", .6), t([(.062, 0, 0), (.070, 0, -BIKE["crank"])], .010, "Metal"), t([(-.062, 0, 0), (-.070, 0, BIKE["crank"])], .010, "Metal"), t([(-.062, 0, 0), (.062, 0, 0)], .014, "Metal")]
    ped = _pack([(*_box((0, 0, 0), (.045, .040, .010)), "Rubber", 1.)]); w = _pack(_wheel(BIKE["wheel"], .017, 28 if lod == 0 else 14, lod))
    return dict(veh=_pack(fr), steer=_pack(st), wheelF=w, wheelR=w, crank=_pack(cr), pedR=ped, pedL=ped)


@functools.lru_cache(None)
def scooter(lod=0):
    """Small step-through motor scooter, original shape."""
    c = {0: .020, 1: .032, 2: .055}[lod]; s = 8 if lod == 0 else 6 if lod == 1 else 4; t = lambda pts, r, m="Paint", k=1.: (*K.tube(pts, r, s), m, k)
    tail = K.union([K.ellipsoid((0, -.45, .52), (.165, .43, .185)), K.ellipsoid((0, -.30, .60), (.130, .30, .13)), K.ellipsoid((0, -.75, .62), (.095, .17, .085))], .08)
    tail_ = lambda p: K.smax(K.smax(tail(p), -K.rbox((0, -.60, .20), (.085, .31, .27), .05)(p), .02), p[:, 2]-.715, .03)
    floor = K.rbox((0, .13, .275), (.155, .30, .036), .03); shield = K.union([K.limb((0, .40, .30), (0, .50, .92), (0, .4, 1), (.20, .205, .115), .26, (0, 1, 0)), K.ellipsoid((0, .455, .60), (.17, .055, .24))], .04)
    seat = lambda p: K.smax(K.union([K.ellipsoid((0, -.28, .735), (.135, .22, .055)), K.ellipsoid((0, -.58, .755), (.125, .20, .055))], .06)(p), .690-p[:, 2], .01)
    P = [_smooth(tail_, (-.19, -.95, .28), (.19, .05, .74), c, "Paint"), _smooth(K.union([floor, shield], .06), (-.23, -.20, .22), (.23, .60, 1.05), c, "Paint"), _smooth(seat, (-.16, -.80, .68), (.16, -.04, .83), c, "Leather"),
         (*_box((0, .12, .315), (.125, .26, .004)), "Rubber", 1.), (*_box((0, -.905, .63), (.052, .018, .030)), "TailLamp", 1.), (*_box((0, -.90, .47), (.085, .006, .055), K.rot("x", -.25)), "Paper", .8),
         t([(.13, -.18, .22), (.15, -.45, .22), (.15, -.82, .27)], .036, "Metal", .7), t([(-.09, -.15, .25), (-.10, -.60, .225)], .045, "Metal", .5), (*_box((0, -.86, .40), (.075, .05, .09)), "Rubber", 1.)]
    hd = K.union([K.ellipsoid((0, .47, .97), (.13, .10, .085)), K.limb((-.20, .37, 1.005), (.20, .37, 1.005), (0, .5, 1), (.030, .055, .030))], .05); fen = lambda p: K.smax(K.ellipsoid((0, .66, .30), (.085, .27, .20))(p), np.maximum(-K.ellipsoid((0, .66, .24), (.070, .25, .215))(p), .225-p[:, 2]), .01)
    st = [_smooth(hd, (-.25, .26, .86), (.25, .60, 1.08), c, "Paint"), _smooth(fen, (-.1, .37, .2), (.1, .95, .52), c*.8, "Paint"), t([(0, .47, .90), (0, .62, .45)], .026, "Metal"), t([(.055, .60, .44), (.065, .66, .225)], .016, "Metal"), t([(-.055, .60, .44), (-.065, .66, .225)], .016, "Metal"),
          (*_lathe([(.001, .585), (.050, .580), (.062, .560), (.062, .53)], 16), "HeadLamp", 1.)]
    st[-1] = (np.stack([st[-1][0][:, 0], st[-1][0][:, 2], st[-1][0][:, 1]+.965], 1), st[-1][1][:, ::-1], "HeadLamp", 1.); gx, gy, gz = SCOOT["grip"]
    for x in (1, -1):
        st += [t([(x*(gx-.07), gy+.02, gz), (x*(gx+.06), gy-.01, gz)], .0175, "Rubber"), t([(x*.17, .40, 1.03), (x*.23, .42, 1.17)], .005, "Metal"), (*_box((x*.255, .42, 1.20), (.055, .007, .036)), "Rubber", 1.), (*_box((x*.255, .4125, 1.20), (.048, .0010, .030)), "Glass", 1.)]
    w = _pack(_wheel(SCOOT["wheel"], .046, 0, lod)+[(*_lathe([(.001, -.030), (.13, -.022), (.13, .022), (.001, .030)], 16, axis="x"), "Metal", .8)])
    return dict(veh=_pack(P), steer=_pack(st), wheelF=w, wheelR=w)


def stall(seed=0, lod=0):
    """Fruit and flower cart with a striped awning. The vendor stands at the origin facing +Y; customers come from +Y."""
    r = np.random.default_rng([seed, 41]); P = []; box = lambda c, h, m, t=1., R=None: P.append((*_box(c, h, R), m, t)); y0, y1 = .36, 1.16; W = .95
    box((0, .76, .80), (W, .40, .022), "Wood"); box((0, 1.15, .62), (W, .012, .20), "Paint"); box((-W, .76, .62), (.012, .40, .20), "Paint"); box((W, .76, .62), (.012, .40, .20), "Paint"); box((0, .76, .43), (W, .39, .012), "Wood", .7)
    for x in (-W, W):
        for y in (y0, y1):
            P.append((*K.tube([(x, y, .42), (x, y, 2.24 if y == y0 else 2.02)], .016, 6), "Metal", .5))
    for x in (-.62, .62):
        for V, Q, m, t in _wheel(.30, .020, 12, max(lod, 1), "Wood"):
            P.append((V+[np.sign(x)*(W+.05), .78, .30], Q, m, t))
    n = 16; xs = np.linspace(-W-.10, W+.10, n+1)                       # awning: sagging stripes and a scalloped valance
    for i in range(n):
        x = np.array([xs[i], xs[i+1]]); ys = np.linspace(y0-.18, y1+.42, 7); q = (ys-ys[0])/(ys[-1]-ys[0]); z = 2.30-.42*q-.035*np.sin(np.pi*q); V = np.array([(a, b, c) for b, c in zip(ys, z) for a in x]); V = np.vstack([V, [(x[0], ys[-1]+.005, z[-1]-.15), (x[1], ys[-1]+.005, z[-1]-.15)]]); P.append((*K.thicken(V, K.grid_faces(8, 2), .003), "AwningA" if i % 2 else "AwningB", 1.))
    kinds = [("FruitA", .038), ("FruitB", .040), ("FruitC", .034), ("FruitD", .042)]; a = np.array([(np.cos(p)*np.cos(t), np.cos(p)*np.sin(t), np.sin(p)) for p in np.linspace(-1.5, 1.5, 6) for t in np.arange(8)*np.pi/4]); fq = K.grid_faces(6, 8, True); fq = fq if K.volume(a, fq) > 0 else fq[:, ::-1]
    for j in range(4):                                                # crates tipped toward the customer
        cx = -.70+.47*j; Rx = K.rot("x", -.22); m, rad = kinds[(j+seed) % 4]; o = np.array([cx, .84, .90])
        for c, h in (((0, 0, -.05), (.215, .26, .008)), ((0, .26, 0), (.215, .008, .055)), ((0, -.26, 0), (.215, .008, .055)), ((.215, 0, 0), (.008, .26, .055)), ((-.215, 0, 0), (.008, .26, .055))):
            box(o+Rx @ np.array(c, float), h, "Wood", 1.25, Rx)
        for u in range(5):
            for w in range(6):
                for l in range(1 if r.random() < .45 else 2):
                    c = np.array([-.165+.082*u+.02*(l), -.21+.082*w+.02*l, -.005+.052*l])+r.normal(0, .006, 3); P.append(((a*rad*r.uniform(.88, 1.08)) @ K.rot("z", r.uniform(0, 6))+o+Rx @ c, fq, m, float(r.uniform(.72, 1.2))))
    box((-.80, .47, .84), (.07, .05, .02), "Metal"); box((.72, .46, .86), (.10, .06, .04), "Paper", .8); box((.30, 1.172, .66), (.17, .006, .10), "Paper", .9)
    bulb = K.tube([(0, .72, 1.93), (0, .72, 1.85)], [.030, .034], 8); P += [(*K.tube([(0, .72, 2.18), (0, .72, 1.93)], .004, 4), "Rubber", 1.), (*bulb, "Bulb", 1.)]
    return _pack(P)
