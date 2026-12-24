"""Buses, coaches, trucks and ploughs (w27). numpy only. All original, unbranded."""
import itertools
import numpy as np
from traffic_geo import Mesh, grid, blob, tube, rot, unit, smoothstep, rounded, side_field, front_field, fix_out
from traffic_cars import arches, lamp, occupant, plate, wheel, _slab

STEP = {0: .10, 1: .24, 2: .42}


class Body:
    """Rounded coach-built box. Duck-types traffic_cars.Shell for the shared lamp, arch and plate builders."""

    def __init__(self, s, lod=0, mat="Paint"):
        self.s, self.lod, self.y0, self.y1 = s, lod, s["y0"], s["y1"]
        d, W, z0, z1 = STEP[lod], s["W"] / 2, s["z0"], s["z1"]
        rt, rb, nr = s.get("r_top", .12), .05, {0: 7, 1: 3, 2: 2}[lod]
        o = [(W, z0), (W, z1), (-W, z1), (-W, z0)]
        o = rounded(o, [rb, rt, rt, rb], {0: 9, 1: 5, 2: 3}[lod])
        # resample long edges so that windows can be cut
        out = []
        for a, b in zip(o, np.roll(o, -1, 0)):
            k = max(1, int(np.ceil(np.linalg.norm(b - a) / d)))
            out += [a + (b - a) * i / k for i in range(k)]
        S = np.array(out)
        L = self.y1 - self.y0
        R0, R1 = s.get("r_tail", .06), s.get("r_nose", .14)
        ph = np.linspace(0, 1, nr + 1)[:-1] * np.pi / 2
        n = max(3, int((L - R0 - R1) / d))
        ncap = max(3, int(W / d))
        k = np.linspace(0, 1, ncap + 1)[:-1]
        Y = np.concatenate([np.full(ncap, self.y0), self.y0 + R0 * (1 - np.cos(ph)), np.linspace(self.y0 + R0, self.y1 - R1, n),
                            (self.y1 - R1 * (1 - np.cos(ph)))[::-1], np.full(ncap, self.y1)])
        ins = np.concatenate([np.full(ncap, R0), R0 * (1 - np.sin(ph)), np.zeros(n), (R1 * (1 - np.sin(ph)))[::-1], np.full(ncap, R1)])
        K = np.concatenate([k, np.ones(n + 2 * nr), k[::-1]])
        zm, hh = (z0 + z1) / 2, (z1 - z0) / 2
        P = np.stack([S[None, :, 0] * ((1 - ins / W) * K)[:, None], np.broadcast_to(Y[:, None], (len(Y), len(S))),
                      zm + (S[None, :, 1] - zm) * ((1 - ins / hh) * K)[:, None]], 2)
        self.mesh = m = fix_out(grid(self.warp(P), mat, closed_v=True))
        c = m.V[m.F].mean(1) - [0, (self.y0 + self.y1) / 2, zm]
        if (m.fnormals() * c).sum() < 0:
            m.N, m.F = -m.N, m.F[:, ::-1]
        # finite differences break down where the cap grid closes to a point: take the face normals there
        near = (np.hypot(m.V[:, 0] / W, (m.V[:, 2] - zm) / hh) < .55) & (np.abs(m.V[:, 1] - (self.y0 + self.y1) / 2) > L / 2 - 1.0)
        a, b, c = (m.V[m.F[:, i]] for i in range(3))
        fn = np.cross(b - a, c - a); s_ = np.where(np.abs(fn[:, 1:2]) > 0, np.sign(fn[:, 1:2]) * np.sign(a[:, 1:2] - (self.y0 + self.y1) / 2), 1)
        flip = (s_[:, 0] < 0) & near[m.F].all(1); m.F[flip] = m.F[flip][:, ::-1]; fn[flip] *= -1
        acc = np.zeros_like(m.V)
        key = np.unique(np.round(m.V, 5), axis=0, return_inverse=True)[1].reshape(-1)
        for i in range(3):
            np.add.at(acc, key[m.F[:, i]], fn)
        m.N[near] = unit(acc[key][near])
        # one shared vertex at each cap centre, so that recessed panes get no stray walls there
        first = np.full(key.max() + 1, len(m.V)); np.minimum.at(first, key, np.arange(len(m.V)))
        m.F = np.where(near[m.F], first[key[m.F]], m.F)

    def warp(self, P):
        s, P = self.s, P.copy()
        a = np.abs(P[..., 0]) / (s["W"] / 2)
        for end, sg, key in ((self.y1, 1, "nose"), (self.y0, -1, "tail")):
            c = s.get(key)
            if not c:
                continue
            w = 1 - np.clip((end - P[..., 1]) * sg / c.get("reach", .9), 0, 1)
            w = w * w * (3 - 2 * w)
            zz, dy = np.array(c["prof"], float).T
            z = P[..., 2]
            prof = (np.interp(z, zz, dy) + np.interp(z - .06, zz, dy) + np.interp(z + .06, zz, dy)) / 3
            P[..., 1] -= sg * w * (c["plan"] * a ** 2.6 + prof)
        return P


def box(c, h, mat, b=.012):
    """Bevelled box: centre c, half size h, flat-shaded faces and narrow bevels that catch light."""
    c, h = np.asarray(c, float), np.asarray(h, float)
    b = min(b, h.min() * .6)
    V, N, F = [], [], []

    def face(pts, n):
        k = len(V)
        V.extend(pts); N.extend([n] * len(pts))
        F.extend([(k, k + i, k + i + 1) for i in range(1, len(pts) - 1)])
    for ax in range(3):
        u, v = [i for i in range(3) if i != ax]
        for s in (1, -1):
            n = np.zeros(3); n[ax] = s
            q = []
            for a, d in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                p = np.zeros(3); p[ax], p[u], p[v] = s * h[ax], a * (h[u] - b), d * (h[v] - b)
                q.append(p)
            face(q, n)
        for su, sv in itertools.product((1, -1), repeat=2):     # bevel along ax
            n = np.zeros(3); n[u], n[v] = su, sv
            q = []
            for a, on_u in ((-1, 1), (1, 1), (1, 0), (-1, 0)):
                p = np.zeros(3); p[ax] = a * (h[ax] - b)
                p[u], p[v] = su * (h[u] - (0 if on_u else b)), sv * (h[v] - (b if on_u else 0))
                q.append(p)
            face(q, unit(n))
    return fix_out(Mesh(np.array(V) + c, np.array(N), np.array(F), np.full(len(F), mat, object)))


def boxes(m, items):
    for it in items:
        m.add(box(*it))


def rect(a, b, z0, z1, r=.05):
    return rounded([(a, z0), (b, z0), (b, z1), (a, z1)], r)


def window(sh, field, glass="Glass", frit=.03, seal=.012):
    """Bonded window: rubber seal, black border, pane set slightly inboard."""
    m = sh.mesh
    if sh.lod == 2:
        m.M[field(m.centres()) < 0] = "GlassDark"
        return
    m.paint(lambda P: field(P) - seal, "Rubber")
    m.paint(field, "Frit")
    k = m.cut(lambda P: field(P) + frit)
    m.M[k] = glass
    if sh.lod == 0:
        m.recess(k, lambda V, N: -N * .006, "Rubber")


def lamps(sh, tail, head=(), z_marker=None):
    for poly, bits in head:
        lamp(sh, np.asarray(poly, float), "nose", bits, depth=.06)
    for poly, bits in tail:
        lamp(sh, np.asarray(poly, float), "tail", bits, lens="LensRed", depth=.03)
    if z_marker and sh.lod < 2:
        for s in (1, -1):
            sh.mesh.add(blob((s * (sh.s["W"] / 2 - .22), sh.y0 - .004, z_marker), (.055, .012, .018), "Tail", 3, (6, 12)))
            for y in np.arange(sh.y0 + 1.6, sh.y1 - 1.5, 2.6):
                sh.mesh.add(blob((s * (sh.s["W"] / 2 + .002), y, .92), (.010, .05, .018), "Marker", 3, (6, 12)))


def big_mirror(sh, y, z, x, reach=.26, h=.20):
    n = {0: (14, 22), 1: (8, 12), 2: (5, 8)}[sh.lod]
    for s in (1, -1):
        c = np.array([s * (x + reach), y + .10, z])
        sh.mesh.add(blob(c, (.115, .065, h), "Trim", 4, n, e2=5), tube([(s * (x - .04), y - .05, z + h * 1.1), (s * (x + reach * .6), y + .1, z + h * 1.18), c + [0, 0, h * .8]], .018, "Trim", 8, k=10))
        if sh.lod < 2:
            sh.mesh.add(_slab(.092, h * .86, .003, "Mirror").moved(c + [0, -.066, 0], rot("z", np.pi)))


def seats(sh, y0, y1, floor, pitch=.80, people=.35, seed=1, w=.44):
    """Rows of seats with a few seated passengers."""
    m, r, W = sh.mesh, np.random.default_rng(seed), sh.s["W"] / 2
    q = (8, 12) if sh.lod == 0 else (5, 8)
    for y in np.arange(y0, y1, pitch):
        for x in (W - .33, W - .80, -W + .33, -W + .80):
            m.add(blob((x, y, floor + .42), (.21, .21, .07), "Seat", 4, q), blob((x, y - .22, floor + .80), (.21, .05, .38), "Seat", 4, q, R=rot("x", .16)))
            if r.random() < people:
                m.add(occupant((x, y, floor + .52), 1, cloth=r.choice(["Cloth", "ClothDark"])).moved())


def undertray(sh, z, mat="Under"):
    m = sh.mesh
    m.M[(m.fnormals()[:, 2] < -.7) & (m.centres()[:, 2] < z)] = mat


def bus(lod=0, coach=False):
    """12 m low-floor city bus, or a high-floor touring coach. Doors on the right (+X)."""
    H, floor = (3.62, 1.20) if coach else (3.05, .38)
    L, WB, fo = 12.0, 6.0 if coach else 5.9, 2.75
    R = .50
    s = dict(L=L, W=2.55, H=H, WB=WB, R=R, tw=.30, y1=WB + fo, y0=WB + fo - L, z0=.30, z1=H, r_top=.16 if not coach else .24, r_nose=.20, r_tail=.09,
             arches=[(0, R, .60, .0), (WB, R, .60, .0)], arch_in=.62, twin=(True, False),
             nose=dict(plan=.16, prof=[(.3, .05), (.9, .0), (1.2, .02), (H, .34 if not coach else .62)], reach=1.1), tail=dict(plan=.05, prof=[(.3, .04), (.9, 0), (H, .07)], reach=.6))
    sh = Body(s, lod); m = sh.mesh
    y0, y1 = s["y0"], s["y1"]
    m.paint(lambda P: P[:, 2] - .47, "Trim", only=("Paint",))
    if lod < 2:
        m.paint(side_field(rect(y0 + .06, y1 - .9, .98 if not coach else 1.55, 1.01 if not coach else 1.58, .01), .6), "Chrome", only=("Paint",))
    zl, zh = (1.10, 2.42) if not coach else (1.72, 2.98)
    # side windows; the kerb side leaves room for two doors
    doors = [(y1 - 1.62, y1 - .42), (2.35, 3.60)] if not coach else [(y1 - 1.45, y1 - .55)]
    edges = np.linspace(y0 + .55, y1 - 1.72, 8 if not coach else 7)
    for a, b in zip(edges[:-1], edges[1:]):
        for sd in (1, -1):
            if sd == 1 and any(a < d1 + .03 and b > d0 - .03 for d0, d1 in doors):
                seg = [(a, min(b, doors[-1][0] - .05)), (max(a, doors[-1][1] + .05), b)] if not coach else [(a, b)]
                seg = [q for q in seg if q[1] - q[0] > .35]
            else:
                seg = [(a, b)]
            for q0, q1 in seg:
                window(sh, side_field(rect(q0 + .015, q1 - .015, zl, zh, .06), .6, side=sd), "GlassTint" if not coach else "GlassDark", .035)
    window(sh, side_field(rect(y1 - 1.62, y1 - .62, zl + .02, zh - .1, .08), .6, side=-1), "Glass", .03)
    for d0, d1 in doors:
        mid = (d0 + d1) / 2
        for a, b in ((d0, mid), (mid, d1)):
            window(sh, side_field(rect(a + .035, b - .035, .56, 2.38, .06), .6, side=1), "Glass", .035)
        if lod == 0:
            m.groove(side_field(rect(d0, d1, .40, 2.50, .05), .6, side=1), .005, .014)
            m.groove(side_field(rect(mid - .003, mid + .003, .42, 2.48, .001), .6, side=1), .003, .012)
    # windscreen, destination box
    zt = 2.46 if not coach else 3.05
    scr = front_field(rounded([(-.2, 1.02), (1.16, 1.02), (1.15, zt), (-.2, zt)], [0, .12, .12, 0], 8), ymin=y1 - .95)
    window(sh, scr, "Glass", .05)
    d = front_field(rect(-.95, .95, 2.56, 2.86, .05), ymin=y1 - .95) if not coach else front_field(rect(-.62, .62, 3.10, 3.28, .04), ymin=y1 - 1.1)
    m.paint(d, "Frit"); k = m.cut(lambda P: d(P) + .035); m.M[k] = "Led"
    window(sh, front_field(rect(-.95, .95, 1.55 if not coach else 2.1, 2.4 if not coach else 2.95, .08), ymax=y0 + .4), "GlassDark", .04)
    if lod == 0:
        for q in ([(.98, .50), (.98, 1.42)], ):
            m.groove(front_field(rect(-.98, .98, .55, 1.42, .06), ymax=y0 + .4), .004, .010, only=("Paint",))
        m.groove(front_field(rect(-.80, .80, .56, .92, .05), ymin=y1 - .6), .004, .010, only=("Paint",))
        for a in np.arange(y0 + .7, y1 - 1.9, 1.35):       # skirt flaps
            m.groove(side_field(rect(a, a + 1.33, .50, .93, .02), .6), .003, .009, only=("Paint",))
        m.paint(front_field(rounded([(-.6, 1.08), (.6, 1.08), (.6, 1.36), (-.6, 1.36)], .03), ymax=y0 + .4), "Mesh", only=("Paint",))
    lamps(sh, [([(1.05, .72), (1.21, .72), (1.21, 1.42), (1.05, 1.42)], [("Tail", rect(1.08, 1.18, .76, .92, .02)), ("Brake", rect(1.08, 1.18, .95, 1.08, .02)), ("Turn", rect(1.08, 1.18, 1.11, 1.24, .02)), ("Reverse", rect(1.08, 1.18, 1.27, 1.38, .02))])],
          [([(.78, .62), (1.22, .60), (1.36, .70), (1.34, .84), (.82, .82)], [("Drl", .008, .024), ("Head", rect(.88, .98, .67, .77, .045)), ("Head", rect(1.02, 1.12, .67, .77, .045)), ("Turn", rect(1.17, 1.28, .70, .76, .02))])], H - .16)
    arches(sh); undertray(sh, .36)
    plate(sh, .52, "tail"); plate(sh, .44, "nose")
    if lod < 2:
        big_mirror(sh, y1 - .35, 2.25 if not coach else 2.6, 1.18, .22, .19)
        boxes(m, [((0, y0 + 5.6, floor), (1.2, 5.4, .02), "Dash"), ((0, y1 - .62, .95 + (floor - .38) * .5), (1.05, .20, .16), "Dash")])
        fl = floor + .02
        seats(sh, y0 + 1.1, y1 - 3.0, fl, .82, .30, 5)
        m.add(occupant((-.68, y1 - 1.45, fl + .62), 1, hands=np.array([-.68, y1 - 1.05, fl + 1.0])), box((-.68, y1 - 1.68, fl + .7), (.24, .06, .48), "Seat"))
        for x in (-.62, .62):                                # ceiling light strips and grab rails
            boxes(m, [((x, y0 + 5.6, H - .22), (.05, 5.0, .012), "Interior")])
            m.add(tube([(x * .75, y0 + 1.2, H - .55), (x * .75, y1 - 2.2, H - .55)], .016, "Chrome", 6))
        if not coach:
            for y in (2.2, 3.8, y1 - 2.0, .4, -1.4):
                m.add(tube([(.42, y, fl), (.42, y, H - .3)], .017, "Chrome", 6))
        boxes(m, [((0, 1.0 if not coach else 2.5, H + .10), (.82, 1.05, .11), "Paint", .05), ((0, y0 + 1.9, H + .07), (.85, .7, .08), "Trim", .04)])
        for x0, x1 in ((-1.0, -.15), (-.05, .85)):
            c = [(x0 + (x1 - x0) * t, y1 + .010 - .16 * (abs(x0 + (x1 - x0) * t) / 1.275) ** 2.6 - .02 * (.05 + .1 * t), 1.06 + .16 * t) for t in np.linspace(0, 1, 5)]
            m.add(tube(c, .010, "Trim", 6, k=10))
    return sh


def _cab(lod, y1, W=2.30, H=2.62, WB=4.4, deep=1.95, z0=.62):
    """Forward-control truck cab, floor at z0."""
    R = .46
    s = dict(W=W, H=H, WB=WB, R=R, tw=.27, y1=y1, y0=y1 - deep, z0=z0, z1=H, r_top=.15, r_nose=.18, r_tail=.05, arches=[(WB, R, .58, 0.)], arch_in=.5,
             nose=dict(plan=.13, prof=[(z0, .05), (1.0, .0), (1.45, .02), (H - .3, .30), (H, .42)], reach=.95))
    sh = Body(s, lod); m = sh.mesh
    window(sh, front_field(rounded([(-.2, 1.46), (1.06, 1.46), (1.02, H - .32), (-.2, H - .30)], [0, .10, .12, 0], 8), ymin=y1 - .75), "Glass", .045)
    w = [(y1 - 1.42, 1.50), (y1 - .30, 1.42), (y1 - .52, H - .34), (y1 - 1.42, H - .32)]
    window(sh, side_field(rounded(w, [.06, .10, .10, .06]), .6), "Glass", .03)
    f = front_field(rounded([(-.2, 1.12), (.78, 1.12), (.74, 1.34), (-.2, 1.34)], .03), ymin=y1 - .5)
    m.paint(f, "Mesh")
    m.paint(front_field(rect(-1.3, 1.3, z0 - .1, .98, .02), ymin=y1 - .8), "Trim", only=("Paint",))
    if lod == 0:
        m.groove(side_field(rounded([(y1 - 1.50, .98), (y1 - .72, .98), (y1 - .22, 1.30), (y1 - .46, H - .24), (y1 - 1.50, H - .22)], .06), .6), .003, .010, only=("Paint", "Trim"))
        m.groove(front_field(rounded([(-.2, 1.06), (.96, 1.06), (.98, 1.41), (-.2, 1.41)], .05), ymin=y1 - .5), .003, .009, only=("Paint",))
        for z in np.arange(1.145, 1.33, .045):
            m.add(box((0, y1 + .002, z), (.73, .012, .010), "Trim", .004))
    lamps(sh, [], [([(.66, .74), (1.02, .72), (1.24, .80), (1.22, .94), (.70, .93)], [("Drl", .008, .024), ("Head", rect(.76, .87, .78, .89, .05)), ("Head2", rect(.90, .99, .79, .88, .04)), ("Turn", rect(1.07, 1.18, .82, .90, .02))])])
    arches(sh); undertray(sh, z0 + .06)
    if lod < 2:
        big_mirror(sh, y1 - .42, 1.98, W / 2 - .04, .22, .22)
        for s_ in (1, -1):
            m.add(tube([(s_ * (W / 2 + .012), y1 - 1.36, 1.24), (s_ * (W / 2 + .022), y1 - 1.28, 1.24), (s_ * (W / 2 + .012), y1 - 1.18, 1.24)], .013, "Trim", 6, k=6))
            boxes(m, [((s_ * (W / 2 - .12), y1 - 1.02, .48), (.13, .22, .03), "Trim"), ((s_ * (W / 2 - .06), y1 - .98, .78), (.10, .22, .03), "Trim")])
        boxes(m, [((0, y1 - .55, 1.32), (1.0, .22, .10), "Dash"), ((-.52, y1 - 1.48, 1.45), (.24, .07, .42), "Seat"), ((.52, y1 - 1.48, 1.45), (.24, .07, .42), "Seat"), ((0, y1 - 1.62, 1.6), (1.05, .02, .6), "Dash")])
        m.add(occupant((-.52, y1 - 1.28, 1.12), min(lod, 1), hands=np.array([-.52, y1 - .88, 1.42])))
        for x0, x1 in ((-.92, -.05), (.02, .88)):
            m.add(tube([(x0 + (x1 - x0) * t, y1 + .012 - .13 * (abs(x0 + (x1 - x0) * t) / 1.15) ** 2.6 - .03 - .06 * t, 1.49 + .09 * t) for t in np.linspace(0, 1, 5)], .009, "Trim", 6, k=8))
    plate(sh, .72, "nose")
    return sh


def _chassis(m, y0, y1, W, tanks=True):
    boxes(m, [((s * .42, (y0 + y1) / 2, .80), (.04, (y1 - y0) / 2, .11), "Under") for s in (1, -1)])
    boxes(m, [((0, 0, .50), (.95, .09, .09), "Under"), ((0, 2.2, .62), (.07, 2.1, .07), "Under")])
    boxes(m, [((0, y0 + .06, .50), (W / 2 - .06, .05, .06), "Chrome2"), *[((s * .45, y0 + .10, .66), (.03, .04, .16), "Under") for s in (1, -1)]])
    if tanks:
        boxes(m, [((-.86, 2.30, .66), (.26, .48, .24), "Chrome2", .05), ((.86, 2.55, .68), (.24, .28, .20), "Trim", .04)])
    for s in (1, -1):                                        # side guards, mudguards and flaps
        boxes(m, [((s * (W / 2 - .05), 1.62, z), (.016, .92, .05), "Chrome2") for z in (.52, .78)])
        a = np.linspace(.12 * np.pi, .92 * np.pi, 14)
        G = np.stack([np.stack([np.full(14, s * x), .56 * np.cos(a), .46 + .56 * np.sin(a)], 1) for x in (.62, W / 2 - .04)])
        g = grid(G, "Trim"); g.N = unit(g.V * [0, 1, 1] - [0, 0, .46]); m.add(fix_out(g))
        boxes(m, [((s * .90, -.62, .46), (.26, .008, .20), "Trim", .004)])


def _tail_bar(sh, y, z, W):
    m = sh.mesh
    for s in (1, -1):
        t = "R" if s > 0 else "L"
        boxes(m, [((s * (W / 2 - .26), y + .03, z), (.23, .035, .075), "Trim")])
        for dx, mat in ((.36, "Reverse"), (.27, "Brake"), (.18, "Tail"), (.09, "Turn" + t)):
            m.add(blob((s * (W / 2 - dx), y - .006, z), (.038, .012, .052), mat, 4, (6, 14) if sh.lod == 0 else (4, 8)))


def box_truck(lod=0):
    """7.6 m rigid delivery truck with a plain box body."""
    WB, W = 4.2, 2.40
    y1, y0 = WB + 1.32, -1.95
    sh = _cab(lod, y1, WB=WB)
    b = Body(dict(W=W, y0=y0, y1=y1 - 2.05, z0=1.02, z1=3.38, r_top=.035, r_nose=.035, r_tail=.03), lod, "Cargo"); m = b.mesh
    if lod < 2:
        for s in (1, -1):                                    # corner posts, top and bottom rails, reflective tape
            boxes(m, [((s * (W / 2 + .004), (y0 + b.y1) / 2, z), (.012, (b.y1 - y0) / 2, .05), "Alu") for z in (1.07, 3.33)])
            boxes(m, [((s * (W / 2 - .03), y0 - .003, 2.2), (.045, .014, 1.18), "Alu")])
            boxes(m, [((s * (W / 2 + .018), y, 1.07), (.002, .20, .022), "Tape", .001) for y in np.arange(y0 + .4, b.y1 - .2, .62)])
        boxes(m, [((0, y0 - .003, 3.30), (W / 2 - .04, .014, .07), "Alu"), ((0, y0 - .003, 1.08), (W / 2 - .04, .014, .06), "Alu")])
        if lod == 0:                                         # rear doors, hinges, locking bars; riveted side panels
            m.groove(front_field(rect(-.004, .004, 1.15, 3.22, .001), ymax=y0 + .1), .004, .012, only=("Cargo",))
            for y in np.arange(y0 + .60, b.y1 - .3, .60):
                m.groove(side_field(rect(y - .002, y + .002, 1.13, 3.27, .001), .9), .003, .003, mat="Cargo", only=("Cargo",))
        for x in (-.62, -.25, .25, .62):
            m.add(tube([(x, y0 - .035, 1.10), (x, y0 - .035, 3.26)], .013, "Alu", 7))
            boxes(m, [((x, y0 - .03, z), (.035, .012, .03), "Alu") for z in (1.2, 2.2, 3.15)])
        for s in (1, -1):
            boxes(m, [((s * .44, y0 - .045, 1.62), (.19, .008, .014), "Alu")])
            m.add(*[box((s * (W / 2 - .05), y0 - .02, z), (.05, .012, .03), "Alu") for z in (1.35, 1.95, 2.55, 3.1)])
            m.add(blob((s * 1.0, y0 - .02, 3.30), (.05, .012, .02), "Tail", 3, (6, 10)))
    sh.mesh.add(m); _chassis(sh.mesh, y0 + .1, y1 - .8, W)
    sh.y0 = y0; _tail_bar(sh, y0 - .01, .84, W)
    if lod < 2:
        sh.mesh.add(_slab(.26, .055, .006, "Plate").moved((0, y0 - .02, .66), rot("z", np.pi)), box((0, y0 + .01, .66), (.29, .02, .075), "Trim"))
    sh.s.update(L=y1 - y0, H=3.4, y0=y0, twin=(True, False), arches=[(0, .46, .6, 0), (WB, .46, .58, 0)])
    return sh


def snowplough(lod=0):
    """Road-service truck: angled front blade, salt hopper, beacons."""
    WB = 4.2; y1, y0 = WB + 1.32, -1.75
    sh = _cab(lod, y1, WB=WB); m = sh.mesh
    a = np.linspace(-.25, 1.45, 14 if lod < 2 else 6)       # curved mouldboard, throwing to +X
    xs = np.linspace(-1.5, 1.5, 16 if lod < 2 else 5)
    G = np.stack([np.stack([np.full(len(a), x), .62 * np.cos(a) - .62 * 0, .60 - .62 * np.sin(.78 - a)], 1) for x in xs])
    p = grid(G, "Accent"); q = p.copy(); q.V[:, 1] -= .03; q.N = -q.N
    bl = Mesh().add(fix_out(p), fix_out(q))
    boxes(bl, [((x, .42, .52), (.02, .10, .40), "Trim") for x in np.linspace(-1.3, 1.3, 6)])
    bl.add(box((0, .60, .06), (1.5, .012, .05), "Trim"))
    m.add(bl.moved((0, y1 + .30, .02), rot("z", -.38)))
    boxes(m, [((s * .4, y1 + .28, .52), (.05, .40, .05), "Trim") for s in (1, -1)])
    prof = [(.55, .98), (1.08, 1.75), (1.14, 2.35), (1.06, 2.42)]
    hop = grid(np.stack([np.stack([np.concatenate([[x for x, _ in prof], [-x for x, _ in prof[::-1]]]), np.full(8, y), np.concatenate([[z for _, z in prof], [z for _, z in prof[::-1]]])], 1) for y in (y0 + .35, y0 + .36, y1 - 2.15, y1 - 2.14)]), "Accent")
    n = hop.fnormals(); hop = Mesh(hop.V[hop.F].reshape(-1, 3), np.repeat(n, 3, 0), np.arange(3 * len(hop.F)).reshape(-1, 3), hop.M)
    c = hop.V - [0, 1.2, 1.8]; hop.N = np.where((hop.N * c).sum(1, keepdims=True) < 0, -hop.N, hop.N); m.add(fix_out(hop))
    boxes(m, [((s * 1.12, y, 2.0), (.03, .03, .40), "Accent") for s in (1, -1) for y in np.arange(y0 + .5, y1 - 2.2, .75)])
    boxes(m, [((0, (y0 + y1) / 2 - .9, 2.42), (1.06, 2.15, .03), "Tarp", .02), ((0, y0 + .30, 1.7), (1.0, .03, .72), "Accent"), ((0, y0 + .05, .72), (.45, .22, .16), "Trim")])
    _chassis(m, y0 + .1, y1 - .8, 2.3); _tail_bar(sh, y0 - .01, .90, 2.3)
    for x in (-.8, .8):
        m.add(blob((x, y1 - .95, 2.70), (.075, .075, .085), "Beacon", 3, (10, 16)), blob((x, y1 - .95, 2.61), (.09, .09, .02), "Trim", 4, (6, 14)))
    sh.s.update(L=y1 - y0 + 1.0, H=2.8, y0=y0, twin=(True, False))
    return sh


LARGE = {"city_bus": bus, "coach": lambda lod=0: bus(lod, True), "box_truck": box_truck, "snowplough": snowplough}


def truck_wheel(R, w, lod, twin, front):
    """Ten-hole steel wheel; outer face +x. Rear axles carry two tyres."""
    m = wheel(R=R, w=w * (.98 if not twin else .9), rim=R * .58, style="steel", lod=lod, disc=False, col="Steel")
    if twin:
        m.V[:, 0] -= 0
        m.add(wheel(R=R, w=w * .9, rim=R * .58, style="steel", lod=min(2, lod + 1), disc=False, col="Steel").moved((-w * 1.08, 0, 0)))
    if lod < 2:
        m.add(blob((w * .30 + (.05 if front else -.01), 0, 0), (.06 if front else .10, .075, .075), "Steel", 3, (10, 18)))
    return m
