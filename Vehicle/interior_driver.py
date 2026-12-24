"""Driver: suit, gloves, boots, full-face helmet, HANS collar, harness (owned by w06)."""
import math
import bpy
import numpy as np
from mathutils import Vector, Matrix
import interior_geo as g
from interior_env import DX, WC, WN, WU, WR, RIM_R, RIM_T, HEAD

A = np.array


def mirx(p, s):
    p = A(p, float).copy(); p[..., 0] = DX + s * p[..., 0]; return p


def ik(a, b, l1, l2, bend):
    d = b - a; L = np.linalg.norm(d); u = d / L; L = min(L, (l1 + l2) * .995)
    q = (l1 * l1 - l2 * l2 + L * L) / (2 * L); h = math.sqrt(max(l1 * l1 - q * q, 0))
    n = A(bend, float); n = n - u * (n @ u)
    return a + u * q + n / np.linalg.norm(n) * h


def rim(psi):
    """Rim centre point and local frame (tangent, outward) for angle psi (0=right, 90deg=top)."""
    o = math.cos(psi) * WR + math.sin(psi) * WU
    return WC + RIM_R * o, -math.sin(psi) * WR + math.cos(psi) * WU, o


GRIP = {'R': math.radians(8), 'L': math.radians(172)}


def wrist(side):
    P, t, o = rim(GRIP[side])
    return P + .030 * o + .092 * WN - .012 * WU


def skeleton():
    J = {}
    for side, s in (('R', 1), ('L', -1)):
        sh = mirx((.176, 1.000, .826), s)
        w = wrist(side)
        el = ik(sh, w, .292, .262, (s * .42, -.05, -1))
        J[side] = dict(sh=sh, el=el, wr=w)
        hip = mirx((.088, 1.165, .335), s); an = mirx((.115 if s > 0 else .105, 1.93, .235), s)
        J[side].update(hip=hip, kn=ik(hip, an, .435, .425, (s * .16, .1, 1)), an=an)
    return J


def torso_surface():
    # y, z, half width, half depth
    S = A([(1.205, .285, .150, .095), (1.175, .345, .176, .122), (1.140, .42, .170, .124), (1.100, .51, .160, .118), (1.062, .60, .168, .124),
           (1.032, .69, .180, .131), (1.012, .765, .183, .122), (1.002, .825, .150, .098), (1.003, .868, .098, .076), (1.008, .905, .070, .068), (1.014, .955, .064, .066)])
    P = np.stack([np.full(len(S), DX), S[:, 0], S[:, 1]], 1)
    return g.tube(P, S[:, 2:], seg=48, step=.02, up=(0, 1, 0), power=2.35)


def suit(ctx, J, seat_hits=None):
    parts = [torso_surface()]
    for side, s in (('R', 1), ('L', -1)):
        j = J[side]
        sh, el, wr = j['sh'], j['el'], j['wr']
        neck = mirx((.055, 1.005, .885), s)
        parts.append(g.tube([neck, (neck + sh) / 2 + [0, 0, .010], sh + [0, 0, .004]], A([.052, .060, .066]), step=.02))      # trapezius
        parts.append(g.ellipsoid(sh + A([s * .006, .004, -.004]), (.070, .070, .074)))                                       # deltoid
        parts.append(g.ellipsoid(mirx((.095, 1.075, .735), s), (.085, .055, .075)))                                          # pectoral
        u = el - sh; f = wr - el
        parts.append(g.tube([sh, sh + u * .3, sh + u * .62, el - u * .06, el + f * .10, el + f * .35, el + f * .68, wr - f * .02],
                            A([.064, .0600, .0535, .0475, .0480, .0465, .0385, .0335]), step=.012))
        hip, kn, an = j['hip'], j['kn'], j['an']; a = kn - hip; c = an - kn
        parts.append(g.ellipsoid(hip + A([s * .02, -.02, -.01]), (.105, .115, .098)))
        parts.append(g.tube([hip, hip + a * .3, hip + a * .7, kn - a * .02, kn + c * .1, kn + c * .32, kn + c * .7, an],
                            A([.094, .089, .073, .064, .061, .060, .049, .046]), step=.015))
    vox = .0062 if ctx.quality == 'final' else .0085
    V, F = g.fuse(parts, vox, smooth=int(round(16 * (.0062 / vox) ** 2)) + 6)
    N = g.normals(V, F)
    disp = np.zeros(len(V))
    # cloth: compression folds packed at joints, tension folds elsewhere
    for side, s in (('R', 1), ('L', -1)):
        j = J[side]
        for (a, b, c, amp, rad) in ((j['sh'], j['el'], j['wr'], .0050, .10), (j['hip'], j['kn'], j['an'], .0062, .14)):
            u1, u2 = g.unit(b - a), g.unit(c - b)
            inner = g.unit(u2 - u1)                     # crook side of the joint
            rel = V - b
            t = rel @ g.unit(u1 + u2); r = np.linalg.norm(rel, axis=1)
            w = np.exp(-(r / rad) ** 2)
            wob = .010 * g.noise(V, 5 + s, 26, 2)
            fold = np.sin((t + wob) * 2 * math.pi / .030) + .45 * np.sin((t * 1.7 + 2 * wob) * 2 * math.pi / .030 + 1.3)
            crook = np.clip((N @ inner) * .9 + .30, 0, 1)
            disp += amp * w * fold * crook
        # spiral drape along limbs
        for a, b, rad in ((j['sh'], j['el'], .085), (j['el'], j['wr'], .06), (j['hip'], j['kn'], .11), (j['kn'], j['an'], .08)):
            u = b - a; L = np.linalg.norm(u); u = u / L
            rel = V - a; t = rel @ u; r = np.linalg.norm(rel - t[:, None] * u, axis=1)
            w = np.exp(-(r / rad) ** 4) * np.clip(t / .05, 0, 1) * np.clip((L - t) / .05, 0, 1)
            e1 = g.unit(np.cross(u, (0, 0, 1))); e2 = np.cross(u, e1)
            an = np.arctan2(rel @ e2, rel @ e1)
            ph = t * 2 * math.pi / .075 + an * (1 if s > 0 else -1) + 2.4 * g.noise(V, 9, 14, 2)
            disp += .0026 * w * (np.maximum(np.sin(ph), -.35))
    tor = np.exp(-(np.abs(V[:, 0] - DX) / .19) ** 6) * np.clip((V[:, 2] - .36) / .06, 0, 1) * np.clip((.84 - V[:, 2]) / .08, 0, 1)
    waist = np.exp(-((V[:, 2] - .47) / .085) ** 2)
    ph = (V[:, 2] + .014 * g.noise(V, 3, 12, 2)) * 2 * math.pi / .042
    disp += tor * (waist * .0055 * np.sin(ph) + .0030 * g.noise(V, 4, 24, 3))
    sp = np.abs(V[:, 0] - DX)                                                     # armpit radiating creases
    ap = np.exp(-(((sp - .135) / .05) ** 2 + ((V[:, 2] - .755) / .07) ** 2)) * (V[:, 1] > 1.0)
    disp += ap * .0038 * np.sin((V[:, 2] * .8 - sp) * 2 * math.pi / .028 + 1.5 * g.noise(V, 12, 20, 2))
    V = V + N * disp[:, None]
    V = V + .5 * g.lap(V, g.edges(F))
    # settle the back and seat into the shell instead of through it
    return V, F


def hook(ob, target, name, weights):
    vg = ob.vertex_groups.new(name=name)
    q = np.round(weights * 100).astype(int)
    for k in range(1, 101):
        idx = np.nonzero(q == k)[0]
        if len(idx):
            vg.add(idx.tolist(), k / 100, 'REPLACE')
    m = ob.modifiers.new('Hook_' + name, 'HOOK'); m.object = target; m.vertex_group = name; m.strength = 1; m.falloff_type = 'NONE'
    m.matrix_inverse = g.world(target).inverted() @ g.world(ob)
    return m


def glove(ctx, side, J, parent):
    s = 1 if side == 'R' else -1
    P, t, o = rim(GRIP[side])
    t = t * s                                    # t now points up the rim on both hands
    n = WN; k = .92
    L = lambda oo, nn, tt: P + o * oo + n * nn + t * tt
    at = lambda psi, r, tt: L(r * math.cos(psi), r * math.sin(psi), tt)
    D = math.radians
    fin, parts = [], []
    rr = (.0092, .0099, .0098, .0086)
    for i, r0 in enumerate(rr):                  # little .. index, bottom .. top
        tt = (-.0335, -.0115, .0115, .0335)[i]
        spread = (-.004, -.001, .001, .005)[i]
        c = RIM_T + r0 * .93
        pts = [at(D(72), .058, tt * .84), at(D(44), .046, tt * .95), at(D(12), c + .009, tt + spread * .5), at(D(-28), c + .0045, tt + spread),
               at(D(-72), c + .002, tt + spread), at(D(-118), c + .0005, tt + spread), at(D(-160), c + (.0015 if i else .001), tt + spread * .8)]
        if i == 0:
            pts = pts[:-1] + [at(D(-140), c, tt + spread)]
        rad = A([1.12, 1.18, 1.10, 1.12, 1.0, 1.04, .90][:len(pts)]) * r0
        parts.append(g.tube(pts, rad, seg=16, step=.004)); fin.append(np.array(pts))
    w = J['wr']
    pal = A([w + (P - w) * -.10, w + o * .002 + t * .002, L(.040, .066, .002), L(.043, .044, .001), L(.039, .024, 0)])
    parts.append(g.tube(pal, A([(.030, .0245), (.0315, .0235), (.0400, .0190), (.0440, .0165), (.0415, .0125)]), seg=28, step=.005, up=o))
    parts.append(g.tube([L(.030, .078, .012), L(.012, .058, .034), L(-.003, .043, .046), L(-.018, .030, .053), L(-.0275, .012, .055), L(-.0285, -.004, .054)],
                        A([.0175, .0180, .0145, .0122, .0112, .0098]), step=.004))
    parts.append(g.ellipsoid(L(.018, .058, .020), (.021, .021, .024)))
    vox = .0021 if ctx.quality == 'final' else .0028
    V, F = g.fuse(parts, vox, smooth=5)
    N = g.normals(V, F)
    # seams / knuckle creases / palm wrinkles
    q = V - P; qo, qn = q @ o, q @ n; psi = np.arctan2(qn, qo); qt = q @ t
    near = np.exp(-((np.hypot(qo, qn) - .036) / .016) ** 2)
    d = np.zeros(len(V))
    for a in (30, -8, -52, -98):
        d -= .0011 * near * np.exp(-((psi - D(a)) / .05) ** 2)
    kn = np.exp(-((psi - D(24)) / .16) ** 2) * near
    d += .0016 * kn * np.cos(qt * 2 * math.pi / .0225) ** 2
    d += .0007 * g.noise(V, 7 + s, 130, 2)
    fw = g.unit(J['el'] - w); al = (V - w) @ fw
    d += .0013 * np.exp(-((al - .0) / .022) ** 2) * np.sin(al * 2 * math.pi / .011)
    V = V + N * d[:, None]
    ob = g.make(ctx, f'P992_Glove_{side}', V, F, 'Gloves', parent, sharp=None)
    # gauntlet cuff with hem and strap
    ax = J['el'] - w; ax = ax / np.linalg.norm(ax)
    prof = [(.0335, -.006), (.0362, .000), (.0378, .010), (.0395, .035), (.0425, .062), (.0440, .070), (.0452, .0715), (.0452, .0755), (.0436, .0765), (.0420, .074), (.0405, .060)]
    b = g.Bag().add(g.lathe(prof, w, ax, 40))
    ob2 = g.make(ctx, f'P992_GloveCuff_{side}', np.vstack(b.V), b.F, 'Gloves', parent, np.vstack(b.U), sharp=50)
    st = [(.0388, .0145), (.0404, .0150), (.0408, .0165), (.0418, .0325), (.0416, .0340), (.0398, .0345)]
    b = g.Bag().add(g.lathe(st, w, ax, 40))
    ob3 = b.make(ctx, f'P992_GloveStrap_{side}', 'InteriorBlack', parent)
    return [ob, ob2, ob3]


# ---------------------------------------------------------------- helmet
def helmet_radius(lon, lat):
    """Outer shell radius; lon 0 = forward, lat up. Metres, helmet-centred."""
    cl, sl = np.cos(lat), np.sin(lat); cx, sx = np.cos(lon), np.sin(lon)
    front = .5 + .5 * np.tanh(cx * 3.0)
    a = .1235; bf = .1330; bb = .1440; ht = .1345; hb = .150
    b = bb * (1 - front) + bf * front
    h = np.where(sl > 0, ht, hb)
    n = 2.18
    q = (np.abs(cl * sx / a) ** n + np.abs(cl * cx / b) ** n + np.abs(sl / h) ** n) ** (-1 / n)
    # chin bar: projects forward and keeps a defined jaw line
    chin = np.exp(-((lat + .60) / .30) ** 2) * np.clip(cx, 0, 1) ** 2.2
    q = q + .0235 * chin
    q = q - .006 * np.exp(-((lat + .62) / .28) ** 2) * np.abs(sx) ** 6            # tucked cheeks
    q = q + .006 * np.exp(-((lat - .30) / .28) ** 2) * np.clip(-cx, 0, 1) ** 2    # occipital
    return q


def hdir(lon, lat):
    return np.stack([np.cos(lat) * np.sin(lon), np.cos(lat) * np.cos(lon), np.sin(lat)], -1)


HALF = math.radians(101)


def port(lon, grow=0.):
    """Lower/upper latitude of the eye port at longitude lon."""
    q = np.clip(np.abs(lon) / (HALF + grow * .9), 0, 1)
    e = (1 - q ** 5) ** .42
    mid = .135 - .055 * (1 - np.cos(lon)) * .5 + .02 * q ** 2
    up = (.335 - .02 * q * q + grow) * e; lo = (.365 - .08 * q ** 2 + grow) * e
    return mid - lo, mid + up


def helmet(ctx, head):
    H = Vector(HEAD); obs = []
    pitch = Matrix.Rotation(math.radians(-5), 3, 'X')
    R = np.array(pitch)
    W = lambda X: X @ R.T + HEAD
    hi = ctx.quality == 'final'
    nu = 220 if hi else 150
    lon = np.linspace(-math.pi, math.pi, nu, endpoint=False)
    lo, up = port(lon)
    BOT = lambda l: -1.02 + .12 * np.cos(l) ** 2 * (np.cos(l) < 0) - .02 * np.cos(l)
    b = g.Bag()
    pos = lambda l, t, off=0.: hdir(l, t) * (helmet_radius(l, t) + off)[..., None]
    # upper shell: crown to port edge (or to the seam line behind the port), with rolled lip
    m1, m2 = (54, 44) if hi else (36, 30)
    lip = A([(0, 0), (-.0010, .0012), (-.0030, .0020), (-.007, .0015), (-.014, .0005)])
    seam = np.clip((np.abs(lon) - HALF) / .02, 0, 1)
    def shell(edge, far, m, sgn):
        t = np.linspace(0, 1, m) ** .9
        LA = far[:, None] + (edge - far)[:, None] * t[None]
        LO = np.repeat(lon[:, None], m, 1)
        G = pos(LO, LA)
        ex = []
        for off, dl in lip[1:]:
            la = edge + sgn * dl / .13 * (1 - seam)
            ex.append(pos(lon, la, off * (1 - seam) - .0 * seam))
        return np.concatenate([G, np.stack(ex, 1)], 1)
    top = shell(up, np.full(nu, math.pi / 2 - .012), m1, -1)
    bot = shell(lo, BOT(lon), m2, 1)
    # fair the two halves together behind the port: identical edge curve there
    nv = top.shape[1]
    b.add((top.reshape(-1, 3), g.grid_faces(nu, nv, cu=True, flip=False), np.stack([np.repeat(lon * .13, nv), np.tile(np.linspace(0, .2, nv), nu)], 1)))
    pole = pos(A([0.]), A([math.pi / 2]))[0]
    b.add((np.vstack([top[:, 0], pole]), [((i + 1) % nu, i, nu) for i in range(nu)], np.zeros((nu + 1, 2))))
    nv = bot.shape[1]
    b.add((bot.reshape(-1, 3), g.grid_faces(nu, nv, cu=True, flip=True), np.stack([np.repeat(lon * .13, nv), np.tile(np.linspace(-.2, 0, nv), nu)], 1)))
    Vv = W(np.vstack(b.V))
    # weld coincident seam and pole rings
    key = np.round(Vv, 5); _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True); inv = inv.ravel()
    F = []
    for f in b.F:
        q = list(dict.fromkeys(int(inv[i]) for i in f))
        if len(q) > 2:
            F.append(q)
    obs.append(g.make(ctx, 'P992_Helmet_Shell', Vv[first], F, 'Helmet', head, np.vstack(b.U)[first], sharp=48))
    # neck roll: rubber edge + padding closing the bottom
    rb = pos(lon, BOT(lon)); c0 = rb.mean(0)
    ring = W(rb + (c0 - rb) * .02)
    obs.append(g.make(ctx, 'P992_Helmet_EdgeTrim', *_v(g.tube(ring, .0046, seg=10, step=.008, closed=True)), mat='Rubber', parent=head))
    rows = [W(c0 + (rb - c0) * k + A([0, 0, z])) for k, z in ((.985, 0), (.93, -.006), (.84, -.007), (.74, .004), (.66, .03), (.60, .07))]
    obs.append(g.make(ctx, 'P992_Helmet_NeckRoll', *_v(g.loft(np.stack(rows, 1).transpose(1, 0, 2)[:, list(range(nu)) + [0]])), mat='InteriorBlack', parent=head))
    # port gasket
    ln = np.linspace(-HALF * .9995, HALF * .9995, 90)
    l0, u0 = port(ln)
    loop = np.vstack([pos(ln, u0, .0004), pos(ln[::-1], l0[::-1], .0004)[1:-1]])
    obs.append(g.make(ctx, 'P992_Helmet_Gasket', *_v(g.tube(W(loop), .0024, seg=8, step=.006, closed=True)), mat='Rubber', parent=head))
    # visor: separate curved lens overlapping the port, 3 mm proud, with real thickness
    n1, n2 = (120, 34) if hi else (90, 24)
    hv = HALF + .085
    ln = np.sin(np.linspace(-1, 1, n1) * math.pi / 2) * hv * .9999
    l1, u1 = port(ln, .085)
    tt = .5 - .5 * np.cos(np.linspace(0, 1, n2) * math.pi)
    LA = l1[:, None] + (u1 - l1)[:, None] * tt[None]; LO = np.repeat(ln[:, None], n2, 1)
    def sm(l, t):  # visor is smoother than the shell: cylinder-like section
        r = helmet_radius(l, t)
        r2 = helmet_radius(l, np.clip(t, .05, .3)) * np.cos(np.clip(t, .05, .3) - t) ** -.35
        return np.maximum(r, .55 * r + .45 * r2)
    O = hdir(LO, LA) * (sm(LO, LA) + .0042)[..., None]; I = hdir(LO, LA) * (sm(LO, LA) + .0016)[..., None]
    f1 = g.grid_faces(n1, n2, flip=True); k = n1 * n2
    rimi = [i * n2 for i in range(n1)] + [(n1 - 1) * n2 + j for j in range(1, n2)] + [i * n2 + n2 - 1 for i in range(n1 - 2, -1, -1)] + [j for j in range(n2 - 2, 0, -1)]
    F = f1 + [tuple(i + k for i in f[::-1]) for f in f1] + [(a, c, c + k, a + k) for a, c in zip(rimi, rimi[1:] + rimi[:1])]
    obs.append(g.make(ctx, 'P992_Helmet_Visor', W(np.vstack([O.reshape(-1, 3), I.reshape(-1, 3)])), F, 'HelmetVisor', head, sharp=40))
    # dark face / balaclava volume behind the visor so it never reads hollow
    fc = np.stack([LO, LA], -1)
    obs.append(g.make(ctx, 'P992_Helmet_Liner', *_v(g.ellipsoid(W(A([0, -.012, .0])), (.101, .108, .112), n=32)), mat='Suit', parent=head))
    # hardware
    hw, bl = g.Bag(), g.Bag()
    for s in (-1, 1):
        d = hdir(A(s * math.radians(93)), A(.105)); r = float(sm(A(s * math.radians(93)), A(.105))) + .003
        c = W(d * r); ax = g.unit(d * [1, .35, .2]) @ R.T
        bl.add(g.lathe([(0, .0075), (.012, .0074), (.0165, .0062), (.0185, .003), (.0190, -.004)], c, ax, 36))
        hw.add(g.lathe([(0, .0088), (.0042, .0088), (.0052, .0080), (.0054, .0070)], c, ax, 20))
        d = hdir(A(s * math.radians(128)), A(-.42)); r = float(helmet_radius(A(s * math.radians(128)), A(-.42)))   # HANS post
        c = W(d * r); ax = d @ R.T
        hw.add(g.lathe([(0, .0105), (.0055, .0100), (.0070, .0080), (.0055, .0065), (.0050, .0030), (.0100, .0022), (.0112, .0005), (.0114, -.003)], c, ax, 24))
    obs.append(hw.make(ctx, 'P992_Helmet_Hardware', 'BoltMetal', head)); obs.append(bl.make(ctx, 'P992_Helmet_Pivots', 'PlasticBlack', head))
    # aero: rear lip spoiler, crown vents, chin vent - all conforming shells
    def patch(lonlat, off=0.):
        def fn(P):
            l, t = P[:, 0], P[:, 1]
            return W(hdir(l, t) * (helmet_radius(l, t) + off)[:, None])
        return g.param(lambda P: fn(P), 1e-3)
    ae = g.Bag()
    dom = g.domain(g.poly([(-1.05, .06), (1.05, .06), (1.0, .28), (.55, .40), (0, .43), (-.55, .40), (-1.0, .28)], 3))
    sf = patch(None)
    def rear(P):
        X, N = sf(np.stack([P[:, 0] + math.pi, P[:, 1]], 1)); return X, N
    flare = lambda P, d: .012 * np.clip(1 - (P[:, 1] - .06) / .33, 0, 1) ** 1.8 * np.clip(d / .05, 0, 1) ** .5
    ae.add(g.panel(dom, rear, .0025, .003, .02, .035, bump=flare))
    dirs = []
    for c0 in (-.36, .36):   # brow intakes above the visor
        dom = g.domain(g.poly(A([(-.15, 0), (.15, 0), (.12, .13), (-.12, .13)]) + [c0, .665], 2), [g.rrect(c0, .70, .17, .034, .016)])
        ae.add(g.panel(dom, sf, .0035, .002, .02, .012))
    dom = g.domain(g.poly([(-.34, -.62), (.34, -.62), (.40, -.46), (-.40, -.46)], 2), [g.rrect(x, -.54, .19, .055, .025) for x in (-.22, 0, .22)])
    ae.add(g.panel(dom, sf, .0035, .002, .02, .011))
    obs.append(ae.make(ctx, 'P992_Helmet_Aero', 'CarbonMatte', head, 40))
    gr = g.Bag()
    for q in ([(-.33, -.60), (.33, -.60), (.35, -.48), (-.35, -.48)],):
        gr.add(g.panel(g.domain(A(q, float)), sf, .0012, .001, .01, .03))
    for c0 in (-.36, .36):
        gr.add(g.panel(g.domain(g.rrect(c0, .70, .18, .045, .02)), sf, .0012, .001, .01, .02))
    obs.append(gr.make(ctx, 'P992_Helmet_VentMesh', 'MeshGrille', head))
    # visor tab
    ln = A(-.52); t = port(A([-.52]), .075)[0][0]
    c = W(hdir(ln, A(t + .012)) * (float(sm(ln, A(t))) + .0055)); nrm = hdir(ln, A(t)) @ R.T; sx = g.unit(np.cross((0, 0, 1), nrm))
    obs.append(g.make(ctx, 'P992_Helmet_VisorTab', *_v(g.box(c, (.026, .010, .006), .0028, np.stack([sx, np.cross(nrm, sx), nrm]))), mat='PlasticBlack', parent=head))
    return obs


def _v(vfu):
    return vfu[0], vfu[1]


def hans(ctx, tree):
    """Carbon head-and-neck restraint: tall collar behind the helmet, legs down the chest."""
    a = np.linspace(-1, 1, 61)
    obs = []
    # yoke centreline: behind neck, over trapezius, down chest
    def cl(t):
        s = np.sign(t); q = np.abs(t)
        X = g.pchip([0, .22, .45, .62, .8, 1], [(0, .892, .900), (.062, .905, .895), (.098, .962, .893), (.104, 1.040, .872), (.098, 1.112, .812), (.088, 1.158, .725)])(q)
        X[:, 0] = DX + s * X[:, 0]; return X
    C = cl(a); T = g.unit(np.gradient(C, axis=0))
    pts, nrm = [], []
    for c in C:
        h = tree.find_nearest(Vector(c)); n = np.array(h[1]); p = np.array(h[0])
        pts.append(p); nrm.append(n)
    P, N = A(pts), A(nrm)
    leg = np.clip((np.abs(a) - .45) / .2, 0, 1)[:, None]
    for _ in range(6):
        P[1:-1] = (P[:-2] + 2 * P[1:-1] + P[2:]) / 4; N[1:-1] = (N[:-2] + N[1:-1] + N[2:]) / 3
    N = g.unit(N)
    base = np.where(leg > 0, P + N * .013, C) * leg + (C + [0, 0, -.004]) * (1 - leg)
    out = g.unit(np.stack([C[:, 0] - DX, C[:, 1] - 1.0, 0 * a], 1))
    upv = g.unit(np.stack([0 * a, -.28 * (1 - np.abs(a)), np.ones_like(a)], 1))
    across = g.unit(np.cross(T, N))
    # section: collar wall rising behind, morphing to a flat leg
    hgt = .105 * np.clip(1 - (np.abs(a) / .50) ** 2.6, 0, 1)
    sec = []
    for u in np.linspace(0, 1, 9):
        wall = base + upv * (hgt[:, None] * u) + out * (.016 * u * (1 - leg))
        flat = base + across * ((u - .5) * .046) * 1.0
        k = np.clip((np.abs(a) - .40) / .16, 0, 1)[:, None]; k = k * k * (3 - 2 * k)
        sgn = np.where(a < 0, 1, 1)[:, None]
        sec.append(wall * (1 - k) + flat * k)
    G = np.stack(sec, 1)
    n = np.cross(np.gradient(G, axis=0), np.gradient(G, axis=1)); n = g.unit(n)
    t = .0032
    th = np.sin(np.linspace(0, math.pi, 9)) ** .35 * t
    ring = np.concatenate([G + n * th[None, :, None], (G - n * th[None, :, None])[:, ::-1][:, 1:-1]], 1)
    obs.append(g.make(ctx, 'P992_HANS_Yoke', *_v(g.loft(ring, close_v=True, caps=True)), mat='Carbon'))
    return obs


def harness(ctx, tree, slots):
    """Six-point belts laid on the suit surface."""
    webs, hw = g.Bag(), g.Bag()
    def lay(pts, w, off=.004, free=()):
        C = g.spline(pts, step=.012); N = np.zeros_like(C); 
        for i, c in enumerate(C):
            h = tree.find_nearest(Vector(c)); p, n = np.array(h[0]), np.array(h[1])
            dd = (c - p) @ n
            N[i] = n
            if dd < off:
                C[i] = p + n * off
        for _ in range(5):
            C[1:-1] = (C[:-2] + 2 * C[1:-1] + C[2:]) / 4; N[1:-1] = (N[:-2] + N[1:-1] + N[2:]) / 3
        webs.add(g.ribbon(C, N, w)); return C, g.unit(N)
    B = np.array(tree.ray_cast(Vector((DX, 1.6, .455)), Vector((0, -1, 0)))[0]) + [0, .012, 0]
    for s in (1, -1):
        p = [mirx((.075, .845, .872), s), mirx((.085, .905, .905), s), mirx((.100, .975, .905), s), mirx((.100, 1.060, .872), s), mirx((.094, 1.125, .795), s),
             mirx((.080, 1.165, .69), s), mirx((.052, 1.185, .57), s), B + [s * .022, .004, .035]]
        C, N = lay(p, .050, .0175)
        k = int(len(C) * .72); T = g.unit(C[k + 1] - C[k - 1])                      # adjuster
        hw.add(g.box(C[k] + N[k] * .005, (.062, .034, .007), .003, np.stack([np.cross(T, N[k]), T, N[k]])))
        lay([mirx((.215, 1.10, .345), s), mirx((.185, 1.17, .400), s), mirx((.115, 1.235, .450), s), B + [s * .036, .002, .0]], .048, .006)
        lay([mirx((.030, 1.33, .300), s), mirx((.030, 1.30, .345), s), mirx((.018, 1.275, .40), s), B + [s * .012, .002, -.034]], .044, .006)
    ax = A([0, .92, .38])
    hw.add(g.lathe([(0, .021), (.017, .0205), (.0205, .018), (.022, .013), (.034, .0115), (.037, .008), (.0375, 0), (.036, -.006)], B + [0, .004, 0], ax, 40))
    return [webs.make(ctx, 'P992_Harness_Webbing', 'InteriorBlack'), hw.make(ctx, 'P992_Harness_Buckle', 'BoltMetal')]


def boots(ctx, J):
    obs = []
    for side in 'RL':
        a = J[side]['an']; f = g.unit(A([0, .74, .52])); up = g.unit(np.cross((1, 0, 0), f))
        heel = a - up * .055
        P = [a + up * .05 - f * .008, a + up * .012, a - up * .028]
        parts = [g.tube(P, A([.050, .048, .046]), step=.01),
                 g.tube([heel - f * .035, heel + f * .02, heel + f * .09, heel + f * .16, heel + f * .205],
                        A([(.030, .028), (.035, .040), (.040, .034), (.046, .025), (.036, .017)]), seg=24, step=.01, up=up, power=2.4)]
        V, F = g.fuse(parts, .006, 8)
        obs.append(g.make(ctx, f'P992_Boot_{side}', V, F, 'Gloves', sharp=None))
    return obs


def build(ctx, rig):
    J = skeleton(); obs = []
    V, F = suit(ctx, J)
    tree = g.bvh(V, F)
    so = g.make(ctx, 'P992_Driver_Suit', V, F, 'Suit', sharp=None); obs.append(so)
    for side in 'RL':
        j = J[side]; ax = j['wr'] - j['el']; L = np.linalg.norm(ax); ax /= L
        rel = V - j['el']; t = rel @ ax; r = np.linalg.norm(rel - t[:, None] * ax, axis=1)
        q = np.clip(t / L, 0, 1); w = (q * q * (3 - 2 * q)) * (r < .085)
        hook(so, rig['Hand_' + side], 'Hand_' + side, w)
        obs += glove(ctx, side, j, rig['Hand_' + side])
    obs += helmet(ctx, rig['Head'])
    obs += hans(ctx, tree); obs += harness(ctx, tree, None); obs += boots(ctx, J)
    # stand-up suit collar
    pr = [(.066, -.022), (.0665, 0), (.0645, .022), (.0630, .026), (.0605, .0265), (.0590, .022), (.0590, -.01)]
    obs.append(g.make(ctx, 'P992_Driver_Collar', *_v(g.lathe(pr, (DX, 1.010, .912), (0, .10, 1), 48)), mat='Suit'))
    return obs
