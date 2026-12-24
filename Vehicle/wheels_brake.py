"""PCCB-style discs, bells, monobloc calipers, uprights and visible suspension (w02).
Local frame of rotating/hub parts: +X outboard, x=0 at the disc mid plane, +Y = caliper centre line."""
import numpy as np
from mathutils.geometry import delaunay_2d_cdt
from mathutils import Vector
import wheels_sdf as S

MM = 1e-3
SPEC = {
    'F': dict(ro=.204, ri=.133, t=.036, bolts=10, rb=.1185, hat=.030, cal=dict(yin=.137, ro=.2262, L=.150, xo=.0560,
              pist=[(-.082, .0195), (-.010, .0225), (.066, .0245)], pad=.079)),
    'R': dict(ro=.190, ri=.130, t=.032, bolts=10, rb=.1155, hat=.030, cal=dict(yin=.130, ro=.2170, L=.118, xo=.0520,
              pist=[(-.043, .0215), (.043, .0235)], pad=.062)),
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
    hd = sp['t'] / 2
    ro_d = sp['ro']
    yin, ro, L, xo = c['yin'], c['ro'], c['L'], c['xo']
    xi = hd + 2.2 * MM

    def f(p):
        x, y, z = p
        r = np.sqrt(y * y + z * z)
        ax = np.abs(x)
        az = np.abs(z)
        t = az / L
        # plan outline: chord inside, barrel arc outside, ends cut square to the arc
        plan = S.rmax(yin + .016 * S.sstep(.45, .9, t) - y, r - ro, 9 * MM)
        plan = S.rmax(plan, az * .93 + (y - .17) * .36 * np.sign(.5) * .55 - L * .93, 14 * MM)
        # half blocks, crowned across the outside
        xs = xo - .009 * S.sstep(.45, 1.0, t) - .006 * S.sstep(ro - .040, ro, r)
        arms = S.rmax(S.rmax(plan, ax - xs + .007, 6 * MM), xi - ax, 2 * MM)
        # bridge over the disc with pad windows
        br = S.rmax(S.rmax(plan, ro_d + 3.0 * MM - r, 2 * MM), ax - xs + .007, 6 * MM)
        win = S.rmax(np.abs(az - .034 * L / .15) - .026 * L / .15, ax - hd - 11 * MM, 5 * MM)
        br = S.rmax(br, -win, 2.5 * MM)
        d = S.rmin(arms, br, 4 * MM)
        # piston bosses
        for zc, rp in c['pist']:
            yc = yin + .033
            b = S.rmax(np.sqrt((y - yc) ** 2 + (z - zc) ** 2) - rp - 2.5 * MM, ax - xo, 6 * MM)
            b = np.maximum(b, xi + .004 - ax)
            d = S.rmin(d, S.rmax(b, r - ro + .001, 3 * MM), 5 * MM)
            # external rib from the boss up over the shoulder
            rb = S.rmax(S.rmax(np.abs(z - zc * 1.06) - 5.2 * MM, ax - xo + 2.6 * MM + 9 * MM * S.sstep(ro - .035, ro, r), 3 * MM), yc - y, 3 * MM)
            d = S.rmin(d, S.rmax(np.maximum(rb, xi + .004 - ax), r - ro + .0008, 3 * MM), 4 * MM)
        # flat nameplate land (plain, no lettering)
        q = S.box((ax, y, z), (xo - 5 * MM, yin + .0185, .004), (7 * MM, .0125, c['pad']), 2.2 * MM)
        d = S.rmin(d, q, 2.0 * MM)
        # end lugs with counterbores
        for s in (-1, 1):
            cz, cy = s * (L - .024), yin + .029
            lug = S.rmax(np.sqrt((y - cy) ** 2 + (z - cz) ** 2) - .0155, ax - xo + 9 * MM, 2.5 * MM)
            d = S.rmin(d, np.maximum(lug, xi - ax), 4 * MM)
            d = S.rmax(d, -S.rmax(np.sqrt((y - cy) ** 2 + (z - cz) ** 2) - .0098, xo - 12.5 * MM - ax, .5 * MM), .8 * MM)
        return d
    return f


def caliper(key, final):
    """Materials: 0 caliper, 1 metal, 2 trim (pads, caps, line)."""
    sp = SPEC[key]
    c = sp['cal']
    f = caliper_sdf(key)
    L, xo, yin, ro = c['L'], c['xo'], c['yin'], c['ro']
    # only the outboard half is close to camera; mesh both halves together
    st = 1.7 * MM if final else 2.6 * MM
    V, N, F = S.solid(f, (-xo - .005, yin - .008, -L - .012), (xo + .006, ro + .004, L + .012), st)
    parts = [(V, N, F, 0)]
    head = [(0, 1e-5), (0, 2.6 * MM), (3.2 * MM, 3.0 * MM), (3.4 * MM, 3.4 * MM), (3.4 * MM, 7.6 * MM), (2.6 * MM, 8.4 * MM), (-3 * MM, 8.4 * MM)]
    H = S.lathe(head[::-1], 28)
    for s in (-1, 1):
        off = [xo - 11 * MM, yin + .029, s * (L - .024)]
        parts.append((H[0] + off, H[1], H[2], 1))
    # bleed nipple with cap at the upper (+z) end, fluid line at the lower end
    nip = [(0, 5 * MM), (4 * MM, 5 * MM), (4.4 * MM, 3.4 * MM), (9 * MM, 3.2 * MM), (9 * MM, 4.4 * MM), (16 * MM, 4.2 * MM), (17.5 * MM, 3 * MM), (17.6 * MM, 1e-5)]
    A = S.lathe(S.rounded(nip[::-1], .5 * MM, 2), 20)
    a = np.radians(70)
    ca, sa = np.cos(a), np.sin(a)
    Rm = np.array([[ca, 0, sa], [0, 1, 0], [-sa, 0, ca]])
    parts.append((A[0] @ Rm.T * [1, 1, -1] + [xo - 17 * MM, yin + .056, L - .030], A[1] @ Rm.T * [1, 1, -1], A[2][:, ::-1], 2))
    line = tube(np.array([[xo - .020, yin + .040, -L + .034], [xo - .010, yin + .046, -L + .022], [xo - .012, yin + .040, -L + .006],
                          [xo - .025, yin + .036, -L - .004], [0, yin + .040, -L - .005], [-xo + .02, yin + .044, -L + .004]]), 2.4 * MM, 10, 30)
    parts.append((*line, 0))
    # pads and backing plates
    hd = sp['t'] / 2
    for s in (-1, 1):
        g = lambda p: S.rmax(S.box(p, (s * (hd + 6.5 * MM), (yin + sp['ro']) / 2 + .004, 0), (6 * MM, (sp['ro'] - yin) / 2 - .004, .52 * L), 3 * MM), np.sqrt(p[1] ** 2 + p[2] ** 2) - sp['ro'], 2 * MM)
        x0 = s * (hd + 6.5 * MM)
        v, n, q = S.solid(g, (x0 - .009, yin, -.56 * L), (x0 + .009, sp['ro'] + .003, .56 * L), 3 * MM)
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
        d0, d1 = up(-.150, .005, -.120), up(-.235, -.01, .400)
        P.append((*link(up(-.045, .10, -.13), up(-.30, .19, -.10), .008, .012), 0))
    else:
        top, bot = up(-.085, 0, .165), up(-.065, 0, -.150)
        for dy, dz in ((.17, .02), (-.13, .03)):
            P.append((*link(top, up(-.360, dy, .150 + dz), .013), 0))
        P.append((*link(bot, up(-.440, .20, -.135), .016, .021), 0))
        P.append((*link(bot, up(-.440, -.14, -.130), .016, .021), 0))
        P.append((*link(up(-.075, .125, -.060), up(-.430, .150, -.050), .010, .015), 1))
        d0, d1 = up(-.170, .02, -.110), up(-.260, .02, .430)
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
