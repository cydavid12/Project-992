"""PCCB-style discs, bells, monobloc calipers, uprights and visible suspension (w02).
Local frame of rotating/hub parts: +X outboard, x=0 at the disc mid plane, +Y = caliper centre line."""
import numpy as np
from mathutils.geometry import delaunay_2d_cdt
from mathutils import Vector
import wheels_sdf as S

MM = 1e-3
# caliper frame: y radial, z tangential (+z = lower end of the front caliper), measured from the side photos
SPEC = {
    'F': dict(ro=.204, ri=.133, t=.036, bolts=10, rb=.1185, hat=.021, cal=dict(
        yin=.137, ro=.2262, z0=-.163, z1=.150, xo=.0560, dome=[(-.043, .0215), (.007, .0225), (.057, .0235)], dy=.196,
        land=(-.052, .072), ly=.1605, bolt=[(.1435, -.083), (.1480, .106)], nip=(.166, -.122), pad=(.119, .058, .012))),
    'R': dict(ro=.190, ri=.130, t=.032, bolts=10, rb=.1155, hat=.030, cal=dict(
        yin=.121, ro=.2170, z0=-.126, z1=.126, xo=.0540, dome=[(-.030, .0265), (.031, .0275)], dy=.183,
        land=(-.045, .045), ly=.1460, bolt=[(.1275, -.0795), (.1275, .0795)], nip=(.150, -.098), pad=(.108, .048, 0.))),
}


# ---- disc -------------------------------------------------------------------
def _face(ro, ri, n_sec, x, segs):
    """Flat friction face for one sector with real drilled holes; returns 2-D CDT + hole list."""
    a = 2 * np.pi / n_sec
    span = ro - ri
    holes = [(ri + span * f, a * g) for f, g in ((.17, .20), (.34, .80), (.51, .36), (.68, .92 - .02), (.84, .50))]
    na = 14
    P, E = [], []

    def poly(pts, closed=True):
        o = len(P)
        P.extend(pts)
        m = len(pts)
        E.extend([(o + i, o + (i + 1) % m) for i in range(m if closed else m - 1)])
    bd = [(ro * np.cos(t), ro * np.sin(t)) for t in np.linspace(0, a, na + 1)]
    bd += [(r * np.cos(a), r * np.sin(a)) for r in np.linspace(ro, ri, 5)[1:-1]]
    bd += [(ri * np.cos(t), ri * np.sin(t)) for t in np.linspace(a, 0, na + 1)]
    bd += [(r, 0.) for r in np.linspace(ri, ro, 5)[1:-1]]
    poly(bd)
    rings = []
    hr = 3.1 * MM
    for r, t in holes:
        c = np.array([r * np.cos(t), r * np.sin(t)])
        rings.append(c)
        poly([tuple(c + hr * np.array([np.cos(q), np.sin(q)])) for q in 2 * np.pi * np.arange(segs) / segs])
    v, _, f, *_ = delaunay_2d_cdt([Vector(p) for p in P], E, [], 1, 1e-7)
    v = np.array([tuple(q) for q in v])
    f = np.array([t for t in f if len(t) == 3])
    c = v[f].mean(1)
    keep = np.ones(len(f), bool)
    for h in rings:
        keep &= np.linalg.norm(c - h, axis=1) > hr * .97
    return v, f[keep], rings, hr


def disc(key, final):
    sp = SPEC[key]
    ro, ri, h = sp['ro'], sp['ri'], sp['t'] / 2
    nsec, segs, nl = 20, (18 if final else 10), (280 if final else 140)
    na = 14 * nsec
    ch = .9 * MM
    v, f, rings, hr = _face(ro - ch, ri + ch, nsec, h, segs)
    parts = []
    wall = 9 * MM
    V = np.stack([np.full(len(v), h), v[:, 0], v[:, 1]], 1)
    N = np.tile([1., 0, 0], (len(v), 1))
    tri = V[f]
    nx = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])[:, 0]
    f = np.where((nx < 0)[:, None], f[:, ::-1], f)
    sec = [(V, N, np.concatenate([f, f[:, :1] * 0 - 1], 1), 0)]
    # chamfered drill walls
    q = 2 * np.pi * np.arange(segs) / segs
    for c in rings:
        rr = [(h, hr), (h - .5 * MM, hr - .5 * MM), (h - wall, hr - .5 * MM)]
        VV, NN = [], []
        for (x, r), nn in zip([rr[0], rr[1], rr[1], rr[2]], [(.7, -.7), (.7, -.7), (0, -1), (0, -1)]):
            VV.append(np.stack([np.full(segs, x), c[0] + r * np.cos(q), c[1] + r * np.sin(q)], 1))
            NN.append(np.stack([np.full(segs, nn[0]), nn[1] * np.cos(q), nn[1] * np.sin(q)], 1))
        i = np.arange(segs)
        j = (i + 1) % segs
        ff = np.concatenate([np.stack([b + i, b + j, b + segs + j, b + segs + i], 1) for b in (0, 2 * segs)])
        sec.append((np.concatenate(VV), np.concatenate(NN), ff[:, ::-1], 0))
    Vs, Ns, Fs, o = [], [], [], 0
    for a, b, g, _ in sec:
        g = np.where(g >= 0, g + o, -1)
        Vs.append(a)
        Ns.append(b)
        Fs.append(g)
        o += len(a)
    V, N, F = np.concatenate(Vs), np.concatenate(Ns), np.concatenate(Fs)
    for side in (0, 1):
        for k in range(nsec):
            A, B = S.rot_x(V, 2 * np.pi * k / nsec), S.rot_x(N, 2 * np.pi * k / nsec)
            if side:
                A, B = A * [-1, 1, 1], B * [-1, 1, 1]
            parts.append((A, B, F, side))
    # rims of the two plates (vent gap between) and dark vent channel
    p = 10.5 * MM
    for s in (1, -1):
        prof = [(s * h, ro - ch), (s * (h - ch), ro), (s * (h - p + 1 * MM), ro), (s * (h - p), ro - 1 * MM), (s * (h - p), ro - .02)]
        parts.append((*S.lathe(prof if s > 0 else prof[::-1], na), 0))
        prof = [(s * h, ri + ch), (s * (h - ch), ri), (s * (h - p), ri), (s * (h - p), ri + .02)]
        parts.append((*S.lathe(prof[::-1] if s > 0 else prof, na), 0))
    # curved vanes
    nv = 60
    t = np.linspace(0, 1, 7)
    rr = ro - 3 * MM + (ri + 3 * MM - ro + 3 * MM) * t
    aa = .32 * t
    g = h - p + .5 * MM
    pts = np.stack([rr * np.cos(aa), rr * np.sin(aa)], 1)
    d = np.gradient(pts, axis=0)
    nrm = np.stack([-d[:, 1], d[:, 0]], 1) / np.linalg.norm(d, axis=1, keepdims=True) * 1.8 * MM
    loop = np.concatenate([pts + nrm, (pts - nrm)[::-1]])
    m = len(loop)
    nn = np.concatenate([nrm, -nrm[::-1]]) / (1.8 * MM)
    VA = np.concatenate([np.c_[np.full(m, x), loop] for x in (-g, g)])
    NA = np.concatenate([np.c_[np.zeros(m), nn]] * 2)
    i = np.arange(m)
    j = (i + 1) % m
    FA = np.stack([i, j, m + j, m + i], 1)
    if np.cross(VA[FA[0, 1]] - VA[FA[0, 0]], VA[FA[0, 3]] - VA[FA[0, 0]]) @ NA[0] < 0:
        FA = FA[:, ::-1]
    for k in range(nv):
        parts.append((S.rot_x(VA, 2 * np.pi * k / nv), S.rot_x(NA, 2 * np.pi * k / nv), FA, 0))
    out = []
    for a, b, g, side in parts:
        if side:
            g = np.where(g[:, 3:] < 0, np.c_[g[:, [2, 1, 0]], g[:, 3]], g[:, ::-1])
        out.append((a, b, g, 0))
    return _join_mixed(out)


def _join_mixed(parts):
    Vs, Ns, Fs, Ms, o = [], [], [], [], 0
    for V, N, F, m in parts:
        F = np.asarray(F)
        if F.shape[1] == 3:
            F = np.c_[F, -np.ones(len(F), int)]
        Fs += [tuple(i + o for i in q if i >= 0) for q in F.tolist()]
        Vs.append(V)
        Ns.append(N)
        Ms.append(np.full(len(F), m))
        o += len(V)
    return np.concatenate(Vs), np.concatenate(Ns), Fs, np.concatenate(Ms)


def bell(key, final):
    """Aluminium hat with bobbin carriers. Materials: 0 hat, 1 washers/bolts."""
    sp = SPEC[key]
    h, ri, rb, hat = sp['t'] / 2, sp['ri'], sp['rb'], sp['hat']
    n = 200 if final else 96
    x1 = h - 1.0 * MM
    prof = [(x1 - 9 * MM, ri - 1.2 * MM), (x1 - .8 * MM, ri - 1.2 * MM), (x1, ri - 2 * MM), (x1, rb - .0125), (x1 + 2.5 * MM, rb - .0155),
            (x1 + hat - 6 * MM, rb - .0225), (x1 + hat, rb - .030), (x1 + hat, .034)]
    parts = [(*S.lathe(S.rounded(prof[::-1], [0, 4e-3, 4e-3, 2e-3, 2e-3, 4e-4, 4e-4, 0], 4), n), 0)]
    w = [(x1 + 3.2 * MM, 5.4 * MM), (x1 + 3.2 * MM, 9.4 * MM), (x1 + 2.6 * MM, 10 * MM), (x1 - 1 * MM, 10 * MM)]
    W = S.lathe(S.rounded(w, .4 * MM, 2)[::-1], 32)
    b = [(x1 + 3.2 * MM, 5.5 * MM), (x1 + 6.6 * MM, 5.5 * MM), (x1 + 7.2 * MM, 4.9 * MM), (x1 + 7.2 * MM, 3.0 * MM), (x1 + 6.8 * MM, 2.7 * MM),
         (x1 + 4.2 * MM, 2.7 * MM), (x1 + 4.0 * MM, 1e-5)]
    Bl = S.lathe(b[::-1], 20)
    for k in range(sp['bolts']):
        a = 2 * np.pi * (k + .5) / sp['bolts']
        for (V, N, F) in (W, Bl):
            parts.append((S.rot_x(V + [0, rb, 0], a), S.rot_x(N, a), F, 1))
    # hub nose and drive flange behind the wheel
    parts.append((*S.lathe([(x1 + hat + 14 * MM, 1e-5), (x1 + hat + 14 * MM, .030), (x1 + hat + 12 * MM, .034), (x1 + hat - 1 * MM, .034)][::-1], 48), 1))
    return S.join(parts)


# ---- caliper ------------------------------------------------------------------
def caliper_sdf(key):
    sp = SPEC[key]
    c = sp['cal']
    hd, ro_d = sp['t'] / 2, sp['ro']
    yin, ro, xo = c['yin'], c['ro'], c['xo']
    zm, L = (c['z0'] + c['z1']) / 2, (c['z1'] - c['z0']) / 2
    xi = hd + 2.2 * MM

    def f(p):
        x, y, z = p
        r = np.sqrt(y * y + z * z)
        ax = np.abs(x)
        t = np.abs(z - zm) / L
        e = S.sstep(.55, 1., t)
        # plan outline: chord inside, barrel arc outside, horn-shaped ends
        plan = S.rmax(yin + .012 * e - y, r - ro, 9 * MM)
        plan = S.rmax(plan, np.abs(z - zm) - L, 17 * MM)
        # half blocks: a slim body that carries the domes and the land
        xs = xo - .0125 - .0085 * e - .010 * S.sstep(ro - .028, ro, r)
        arms = S.rmax(S.rmax(plan, ax - xs, 5 * MM), xi - ax, 2 * MM)
        # bridge over the disc with pad windows either side of a centre bar
        br = S.rmax(S.rmax(plan, ro_d + 3.0 * MM - r, 2 * MM), ax - xs, 5 * MM)
        win = S.rmax(np.abs(np.abs(z - zm - .004) - .23 * L) - .16 * L, ax - hd - 11 * MM, 5 * MM)
        d = S.rmin(arms, S.rmax(br, -win, 2.5 * MM), 3 * MM)
        # piston domes: radial humps that roll over the outer shoulder, crisp valleys between
        for zc, rp in c['dome']:
            w = z - zc * (1 + (y - c['dy']) * 3.0)
            rad = np.sqrt(np.minimum(y - c['dy'], 0) ** 2 + w * w)
            top = xo - 2.0 * MM - 5.0 * MM * (rad / rp) ** 2 - .009 * S.sstep(ro - .026, ro, r)
            b = np.maximum(S.rmax(rad - rp, (ax - top) * .9, 4 * MM), xi + .004 - ax)
            d = S.rmin(d, S.rmax(b, r - ro + .0004, 4 * MM), 2.2 * MM)
            # cylinder bore bosses peeping out inboard of the land
            b = S.rmax(np.sqrt((y - c['ly'] + .010) ** 2 + (z - zc) ** 2) - .0185, ax - xo + 6.0 * MM, 2 * MM)
            d = S.rmin(d, np.maximum(b, xi + .003 - ax), 2.2 * MM)
        # smooth land with round ends (plain, no lettering), following the pad arc slightly
        yl = c['ly'] + .9 * (z - zm) ** 2 * -1.
        zz = np.clip(z, *c['land'])
        q = S.rmax(np.sqrt((y - yl) ** 2 + (z - zz) ** 2) - .0150, ax - xo + 2.2 * ((y - yl) * (y - yl)), 1.6 * MM)
        d = S.rmin(d, np.maximum(q, xi + .003 - ax), 1.5 * MM)
        # screw bosses with counterbores
        for cy, cz in c['bolt']:
            rr = np.sqrt((y - cy) ** 2 + (z - cz) ** 2)
            d = S.rmin(d, np.maximum(S.rmax(rr - .0135, ax - xo + 7 * MM, 2 * MM), xi - ax), 4 * MM)
            d = S.rmax(d, -S.rmax(rr - .0092, xo - 9.5 * MM - ax, .5 * MM), .7 * MM)
        # bleed-nipple boss
        ny, nz = c['nip']
        g = S.capsule((ax, y, z), (xi + .012, ny - .004, nz - .006), (xo - .017, ny, nz), .0125, .0085)
        d = S.rmin(d, g, 5 * MM)
        return d
    return f


def caliper(key, final):
    """Materials: 0 caliper, 1 metal, 2 trim (pads, caps)."""
    sp = SPEC[key]
    c = sp['cal']
    f = caliper_sdf(key)
    xo, yin, ro, z0, z1 = c['xo'], c['yin'], c['ro'], c['z0'], c['z1']
    V, N, F = S.solid(f, (-xo - .005, yin - .010, z0 - .006), (xo + .006, ro + .004, z1 + .006),
                      1.25 * MM if final else 2.4 * MM, 44000 if final else 24000)
    parts = [(V, N, F, 0)]
    # splined screw heads
    head = [(-3 * MM, 8.0 * MM), (1.6 * MM, 8.0 * MM), (2.4 * MM, 7.2 * MM), (2.4 * MM, 4.4 * MM), (2.0 * MM, 4.0 * MM), (-1.5 * MM, 4.0 * MM), (-1.5 * MM, 1e-5)]
    H = S.lathe(head, 32)
    for cy, cz in c['bolt']:
        parts.append((H[0] + [xo - 9 * MM, cy, cz], H[1], H[2], 1))
    # bleed nipple with rubber cap, tilted outwards
    ny, nz = c['nip']
    d = np.array([.80, .42, -.42])
    d /= np.linalg.norm(d)
    nb = np.array([xo - .012, ny, nz])
    parts.append((*rod(nb, nb + d * .02, [(0, 4.6 * MM), (3 * MM, 4.6 * MM), (3.4 * MM, 3 * MM), (7 * MM, 3 * MM)], 18), 1))
    parts.append((*rod(nb, nb + d * .02, S.rounded([(6 * MM, 3 * MM), (6 * MM, 4.6 * MM), (12 * MM, 4.4 * MM), (12.5 * MM, 3.6 * MM), (15 * MM, 3.4 * MM),
                 (15.6 * MM, 1e-5)], .6 * MM, 2), 18), 2))
    # hard line joining the halves round the lower end
    zl = z1
    path = [[xo - .024, yin + .030, zl - .030], [xo - .014, yin + .028, zl - .018], [xo - .013, yin + .020, zl - .004], [xo - .020, yin + .010, zl + .008],
            [xo - .034, yin + .006, zl + .013], [0, yin + .006, zl + .014], [-xo + .02, yin + .012, zl + .004]]
    parts.append((*tube(path, 2.4 * MM, 10, 40), 0))
    for k in (1, 5):
        a, b = np.array(path[k - 1]), np.array(path[k])
        parts.append((*rod(a, b, [(0, 5 * MM), (.008, 5 * MM), (.0085, 4.4 * MM), (.0085, 2 * MM)], 6), 1))
    # pads and backing plates reaching inboard of the caliper body
    hd = sp['t'] / 2
    py, pz, po = c['pad']
    for s in (-1, 1):
        x0 = s * (hd + 7 * MM)

        def g(p):
            q = S.rmax(S.box(p, (x0, (py + sp['ro']) / 2, po), (6.4 * MM, (sp['ro'] - py) / 2, pz), 1.6 * MM),
                       py + .010 + .010 * np.cos((p[2] - po) / pz * 2 * np.pi) * -1. - p[1], 6 * MM)
            return S.rmax(q, np.sqrt(p[1] ** 2 + p[2] ** 2) - sp['ro'], 2 * MM)
        v, n, q = S.solid(g, (x0 - .010, py - .012, po - pz - .008), (x0 + .010, sp['ro'] + .003, po + pz + .008), 2.4 * MM, 3000)
        parts.append((v, n, q, 2))
    return S.join(parts)


def tube(pts, r, seg=12, n=40):
    """Round tube along a Catmull-Rom path."""
    P = np.asarray(pts, float)
    P = np.concatenate([[2 * P[0] - P[1]], P, [2 * P[-1] - P[-2]]])
    m = len(P) - 3
    t = np.linspace(0, m - 1e-6, n)
    i = t.astype(int)
    u = (t - i)[:, None]
    a, b, c, d = P[i], P[i + 1], P[i + 2], P[i + 3]
    C = .5 * (2 * b + (c - a) * u + (2 * a - 5 * b + 4 * c - d) * u ** 2 + (3 * b - a - 3 * c + d) * u ** 3)
    T = np.gradient(C, axis=0)
    T /= np.linalg.norm(T, axis=1, keepdims=True)
    ref = np.array([0, 0, 1.]) if abs(T[0][2]) < .9 else np.array([1., 0, 0])
    nn = np.cross(T[0], ref)
    Ns = []
    for k in range(n):
        nn = nn - T[k] * (nn @ T[k])
        nn = nn / np.linalg.norm(nn)
        Ns.append(nn)
    Ns = np.array(Ns)
    B = np.cross(T, Ns)
    q = 2 * np.pi * np.arange(seg) / seg
    N = Ns[:, None] * np.cos(q)[None, :, None] + B[:, None] * np.sin(q)[None, :, None]
    V = C[:, None] + N * r
    i = np.arange(n - 1)[:, None]
    j = np.arange(seg)[None]
    F = np.stack([i * seg + j, i * seg + (j + 1) % seg, (i + 1) * seg + (j + 1) % seg, (i + 1) * seg + j], 2).reshape(-1, 4)
    return V.reshape(-1, 3), N.reshape(-1, 3), F


# ---- upright and links -----------------------------------------------------------
def upright(key, step):
    """Forged hub carrier, x=0 at the disc mid plane, z up, steering arm towards -y."""
    front = key == 'F'

    def f(p):
        x, y, z = p
        d = S.cyl(p, (-.105, 0, 0), (-.022, 0, 0), .058, 4 * MM)
        top, bot = ((-.085, .0, .205), (-.070, .012, -.150)) if front else ((-.110, .0, .165), (-.090, .0, -.150))
        for e in (top, bot):
            d = S.rmin(d, S.capsule(p, (-.075, 0, 0), e, .040, .017), .018)
        arm = (-.095, -.135, -.055) if front else (-.100, .125, -.060)
        d = S.rmin(d, S.capsule(p, (-.075, 0, -.01), arm, .030, .015), .015)
        # caliper mounts
        s = -1 if front else 1
        for zz in (.075, -.10):
            d = S.rmin(d, S.capsule(p, (-.075, 0, zz * .4), (-.052, s * .150, zz - .03), .020, .015), .012)
        return S.rmax(d, -.200 - x, .002)
    return S.solid(f, (-.135, -.185, -.180), (-.012, .185, .235), step)


def spring(c0, c1, R, wire, turns, n=220):
    c0, c1 = np.asarray(c0, float), np.asarray(c1, float)
    ax = (c1 - c0) / np.linalg.norm(c1 - c0)
    a = np.cross(ax, [0, 1, 0])
    a /= np.linalg.norm(a)
    b = np.cross(ax, a)
    t = np.linspace(0, 1, n)[:, None]
    P = c0 + (c1 - c0) * t + R * (a * np.cos(2 * np.pi * turns * t) + b * np.sin(2 * np.pi * turns * t))
    return tube(P, wire, 10, n * 2)


def rod(a, b, prof, seg=24):
    """Lathe (distance along, radius) between two points."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    d = (b - a) / np.linalg.norm(b - a)
    V, N, F = S.lathe(np.asarray(prof, float), seg)
    u = np.cross(d, [0, 0, 1.] if abs(d[2]) < .9 else [0, 1., 0])
    u /= np.linalg.norm(u)
    M = np.stack([d, u, np.cross(d, u)], 1)
    return V @ M.T + a, N @ M.T, F


def link(a, b, r=.011, eye=.017):
    """Tubular link with rounded joint housings at both ends."""
    L = np.linalg.norm(np.asarray(b, float) - np.asarray(a, float))
    pr = [(-eye, 1e-5)] + [(-eye * np.cos(q), eye * np.sin(q)) for q in np.linspace(.15, 2.45, 9)] + [(eye * 1.7, r)]
    pr += [(L - x, y) for x, y in pr[::-1]]
    return rod(a, b, S.rounded(pr, .003, 2)[::-1], 20)


def links(key, hub):
    """Static arms in car coordinates for the right side; hub=(x, y, z) wheel centre.
    Materials: 0 black, 1 metal, 2 rubber."""
    hx, hy, hz = hub
    P = []
    up = lambda dx, dy, dz: (hx + dx, hy + dy, hz + dz)
    if key == 'F':
        top, bot = up(-.060, 0, .205), up(-.045, .012, -.150)
        for dy in (.16, -.17):
            P.append((*link(top, up(-.330, dy, .215), .012), 0))
            P.append((*link(bot, up(-.440, dy * 1.2, -.140), .015, .020), 0))
        P.append((*link(up(-.070, -.135, -.055), up(-.420, -.150, -.045), .009, .015), 1))
        d0, d1 = up(-.150, .005, -.120), up(-.215, -.01, .330)
        P.append((*link(up(-.045, .10, -.13), up(-.30, .19, -.10), .008, .012), 0))
    else:
        top, bot = up(-.085, 0, .165), up(-.065, 0, -.150)
        for dy, dz in ((.17, .02), (-.13, .03)):
            P.append((*link(top, up(-.360, dy, .150 + dz), .013), 0))
        P.append((*link(bot, up(-.440, .20, -.135), .016, .021), 0))
        P.append((*link(bot, up(-.440, -.14, -.130), .016, .021), 0))
        P.append((*link(up(-.075, .125, -.060), up(-.430, .150, -.050), .010, .015), 1))
        d0, d1 = up(-.170, .02, -.110), up(-.250, .02, .370)
        # drive shaft with CV boot
        P.append((*rod(up(-.030, 0, 0), up(-.56, 0, .015), [(0, .045), (.045, .046), (.050, .040), (.058, .042), (.066, .034), (.074, .037),
                 (.082, .028), (.090, .031), (.100, .019), (.105, .0155), (.53, .0155)][::-1], 28), 2))
    d0, d1 = np.array(d0), np.array(d1)
    L = np.linalg.norm(d1 - d0)
    P.append((*rod(d0, d1, S.rounded([(0, 1e-5), (0, .020), (.03, .024), (.34, .024), (.342, .012), (L, .012)][::-1], .002, 2), 28), 1))
    u = (d1 - d0) / L
    seat = [(0, .025), (0, .046), (.006, .047), (.008, .044), (.010, .025)]
    P.append((*rod(d0 + u * .15, d1, seat[::-1], 40), 1))
    P.append((*spring(d0 + u * .165, d0 + u * (L - .03), .041, .0062, 6.5), 0))
    return S.join(P)
