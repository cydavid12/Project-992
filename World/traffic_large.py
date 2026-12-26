"""Buses, coaches, trucks and ploughs (traffic2). numpy only. All original, unbranded."""
import itertools
import numpy as np
from traffic_geo import Mesh, grid, blob, tube, rot, unit, smoothstep, rounded, side_field, front_field, fix_out, lathe
from traffic_shell import CarBody, Skin
from traffic_parts import arches, lamp, strip, occupant, plate, wheel, pane, grille, wipers, _slab, _out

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


def undertray(sh, z, mat="Under"):
    m = sh.mesh; m.M[(m.fnormals()[:, 2] < -.7) & (m.centres()[:, 2] < z)] = mat


def side_glass(sh, field, glass="GlassTint", frit=.030):
    """Flush bonded side pane with a black border."""
    pane(sh, field, glass, frit, .006, "Rubber")


def mirrors(sh, y, z, x, reach=.24, h=.20, hang=False):
    """Coach or truck mirrors: a deep housing with main and wide-angle glass on a bent arm."""
    n = {0: (18, 30), 1: (8, 12), 2: (5, 8)}[sh.lod]; m = sh.mesh
    for s in (1, -1):
        c = np.array([s * (x + reach), y + (.06 if not hang else .36), z]); b = blob((0, 0, 0), (.125, .075, h), "TrimGloss", 3.2, n, e2=5); f = b.V[:, 1] < 0; b.V[f, 1] *= .35; b.N = unit(b.N * np.where(f, 1 / .35, 1)[:, None] ** np.array([0, 1, 0]))
        m.add(b.moved(c, rot("z", s * .12)))
        top = np.array([s * (x - .03), y - (.05 if not hang else -.02), z + h * (1.05 if not hang else 1.35)])
        m.add(tube([top, [s * (x + reach * .55), y + .05, z + h * (1.22 if not hang else 1.55)], c + [0, 0, h * .85]], .020, "Trim", 8, k=12))
        if not hang:
            m.add(tube([(s * (x - .03), y - .04, z - h * .9), c + [0, 0, -h * .7]], .014, "Trim", 6))
        if sh.lod < 2:
            for dz, hh in ((h * .26, h * .58), (-h * .62, h * .24)):
                m.add(_slab(.100, hh, .003, "Mirror").moved(c + [0, -.028, dz], rot("z", np.pi + s * .12)))


def seats(sh, y0, y1, floor, pitch=.80, people=.35, seed=1, w=.44):
    """Rows of seats with some passengers."""
    m, r, W = sh.mesh, np.random.default_rng(seed), sh.s["W"] / 2; q = (7, 10) if sh.lod == 0 else (5, 8)
    for y in np.arange(y0, y1, pitch):
        for x in (W - .36, W - .82, -W + .36, -W + .82):
            m.add(blob((x, y, floor + .42), (.21, .21, .06), "SeatBus", 4, q), blob((x, y - .22, floor + .82), (.205, .045, .38), "SeatBus", 4, q, R=rot("x", .16)))
            if sh.lod == 0:
                m.add(tube([(x - .15, y - .30, floor + 1.18), (x, y - .30, floor + 1.225), (x + .15, y - .30, floor + 1.18)], .012, "Chrome2", 6, k=8))
            if r.random() < people:
                m.add(occupant((x, y + .02, floor + .54), sh.lod, cloth=str(r.choice(["Cloth", "ClothDark", "Cloth2", "Cloth3"]))))


def marker(sh, x, y, z, mat, r=(.012, .045, .016)):
    sh.mesh.add(blob((x, y, z), r, mat, 3.5, (6, 12)))


def bus(lod=0, coach=False, ski=False):
    """12 m low-floor city bus, or a high-floor touring coach, or the same coach fitted for a ski resort. Doors on the right (+X)."""
    H, floor = (3.62, 1.20) if coach else (3.05, .38); L, WB, fo, R = 12.0, 6.0 if coach else 5.9, 2.75, .50; y1, y0 = WB + fo, WB + fo - L
    s = dict(L=L, W=2.55, H=H, WB=WB, R=R, tw=.30, y1=y1, y0=y0, spine=(1.55, .9, 1.1), twin=(True, False), arches=[(0, R, .585, .0), (WB, R, .585, .0)], arch_in=.62, gather=.16, snap=(),
             pw=1.275, zu=H - (.95 if coach else .75), tumble=.10 if coach else .06, zl=.8, kick=0., tuck=.25, tuck_z=.10, zt=[(y0, H - .03), (y0 + .8, H), (y1 - 1.6, H), (y1, H - (.10 if coach else .04))], crown=.05, k_top=.30 if coach else .20, floor=.29,
             nose=[(.2, .07), (.34, .02), (.50, .0), (.85, .0), (1.05, .015), (1.5, .06), (2.4, .22 if coach else .10), (3.0, .42 if coach else .19), (3.6, .75)], nose_plan=(.055, .150, 6), k_nose=.22, tail=[(.2, .05), (.5, .0), (1.2, .0), (2.4, .03), (H, .13)], tail_plan=(.02, .05, 7), k_tail=.13)
    sh = Skin(s, CarBody(s), lod); m = sh.mesh; W = 1.275
    m.paint(lambda P: P[:, 2] - .43, "Trim", only=("Paint",))
    zl, zh = (1.08, 2.46) if not coach else (1.70, 3.02); doors = [(y1 - 1.62, y1 - .46), (2.35, 3.60)] if not coach else [(y1 - 1.42, y1 - .54)]
    # one long band of dark glazing per side; the panes are only separated by thin joints
    d0 = doors[0][0] - .06; band = {1: [(y0 + .45, d0)] if coach else [(y0 + .45, doors[1][0] - .07), (doors[1][1] + .07, d0)], -1: [(y0 + .45, y1 - 1.60)]}
    if lod < 2 and not coach:
        m.paint(side_field(rect(y0 - .2, y1 - .7, .92, .965, .001), .6), "Accent", only=("Paint",)); m.paint(side_field(rounded([(y0 - .2, .50), (y0 + 3.2, .50), (y0 + 4.6, .90), (y0 - .2, .90)], [0, .1, .1, 0]), .6), "Accent", only=("Paint",))
    if lod < 2 and coach:
        for i in range(3):                                   # sweeping stripes
            a = y0 + 1.2 + i * .75; m.paint(side_field(np.array([(a, .44), (a + .42, .44), (a + 1.75, 1.62), (a + 1.33, 1.62)]), .6), "Accent", only=("Paint",))
    for sd, segs in band.items():
        for a, b in segs:
            f = side_field(rect(a, b, zl, zh, .07), .6, side=sd)
            if lod == 2:
                pane(sh, f); continue
            m.paint(f, "TrimGloss", only=("Paint", "Accent")); n = max(1, int(round((b - a) / 1.48))); e = np.linspace(a + .02, b - .02, n + 1)
            for p, q in zip(e[:-1], e[1:]):
                pane(sh, side_field(rect(p + .018, q - .018, zl + .035, zh - .035, .055), .6, side=sd), "GlassTint" if not coach else "GlassDark2", .012, .0, only=("TrimGloss",))
                if lod == 0 and not coach:                   # opening top light
                    m.groove(side_field(rect(p + .02, q - .02, zh - .36, zh - .345, .001), .6, side=sd), .003, .004, only=("Glass", "GlassTint"))
    side_glass(sh, side_field(rounded([(y1 - 1.54, zl + (.02 if not coach else -.25)), (y1 - .50, zl - (.06 if not coach else .35)), (y1 - .62, zh - .12), (y1 - 1.54, zh - .10)], .08), .6, side=-1), "Glass")
    for a0, b0 in doors:
        mid = (a0 + b0) / 2; top = 2.40
        for a, b in ((a0, mid), (mid, b0)) if not coach else ((a0, b0),):
            side_glass(sh, side_field(rect(a + .030, b - .030, .50, top, .06), .6, side=1), "Glass", .030)
            if lod < 2:
                for z in (.95, 1.55):
                    P, N = sh.side(np.array([a + .10, b - .10]), np.array([z, z])); m.add(tube(P - N * .06, .016, "Tape" if not coach else "Chrome", 7))
        if lod == 0:
            m.groove(side_field(rect(a0, b0, .36, top + .10, .05), .6, side=1), .005, .014)
            if not coach:
                m.groove(side_field(rect(mid - .003, mid + .003, .40, top + .06, .001), .6, side=1), .003, .012)
    # front: windscreen under a black mask, destination box behind the same glass
    zt = 2.52 if not coach else 3.02; zb = 1.00 if not coach else 1.12
    mask = front_field(rounded([(-.2, zb - .04), (1.12, zb - .04), (1.20, zb + .3), (1.17, zt + .42), (-.2, zt + .46)], [0, .14, .1, .16, 0], 8), ymin=y1 - 1.15)
    if lod < 2:
        m.paint(mask, "TrimGloss", only=("Paint",)); pane(sh, front_field(rounded([(-.2, zb), (1.10, zb), (1.155, zb + .3), (1.13, zt), (-.2, zt)], [0, .12, .1, .10, 0], 8), ymin=y1 - 1.15), "Glass", .030, .0, only=("TrimGloss",))
        d = front_field(rect(-.98, .98, zt + .06, zt + .34, .04) if not coach else rect(-.62, .62, zt + .08, zt + .27, .03), ymin=y1 - 1.3); k = m.cut(d) & np.isin(m.M, ("TrimGloss", "Paint")); m.M[k] = "Led"
    else:
        pane(sh, mask)
    if not coach and lod < 2:                                # kerb-side destination panel
        k = m.cut(side_field(rect(d0 - 1.05, d0 - .08, zh - .30, zh - .10, .02), .6, side=1)) & np.isin(m.M, ("GlassTint", "Frit", "TrimGloss")); m.M[k] = "TrimGloss"
    pane(sh, front_field(rect(-1.0, 1.0, 1.62 if not coach else 2.15, 2.42 if not coach else 2.98, .10), ymax=y0 + .5), "GlassDark", .04, .006, "Rubber")
    if lod == 0:
        g = dict(w=.004, depth=.010, only=("Paint", "Accent", "Trim")); m.groove(front_field(rect(-.98, .98, .55, 1.48, .06), ymax=y0 + .5), **g); m.groove(front_field(rect(-.74, .74, .48, .90, .05), ymin=y1 - .6), **g)
        m.groove(side_field(rect(y0 - 1, y1 + 1, -1, .985 if not coach else 1.60, .001), .6), .003, .006, only=("Paint", "Accent"))
        for a in np.arange(y0 + .7, y1 - 1.9, 1.35):
            m.groove(side_field(rect(a, a + 1.33, .46, .93 if not coach else 1.52, .03), .6), .003, .009, only=("Paint", "Accent", "Trim"))
            if coach:
                m.add(blob((W + .002, a + .66, .62), (.010, .055, .018), "Trim", 4, (6, 10)).both())
        for z in np.arange(1.02, 1.42, .05):                 # engine grille louvres
            strip(sh, [(-.62, z), (.62, z)], .012, "Trim", "tail", -.004)
    if lod < 2:
        grille(sh, rounded([(-.6, .50), (.52, .50), (.48, .66), (-.6, .66)], .03), bars=(.036, .4, 0), depth=.05)
    lamp(sh, rounded([(1.00, .72), (1.22, .72), (1.22, 1.46), (1.00, 1.46)], .05), "tail", depth=.04, zones=[("Brake", rect(1.04, 1.18, 1.02, 1.16, .03)), ("Turn", rect(1.04, 1.18, 1.22, 1.32, .03)), ("Reverse", rect(1.04, 1.18, .88, .97, .03))],
         guides=[("Tail", [(1.03, 1.42), (1.11, 1.43), (1.19, 1.42)], .010), ("Tail", [(1.03, .76), (1.11, .75), (1.19, .76)], .010), ("Tail", [(1.195, 1.40), (1.195, .78)], .008)])
    lamp(sh, rounded([(.70, .60), (1.18, .56), (1.40, .66), (1.42, .86), (1.10, .84), (.76, .74)], [.04, .08, .08, .06, .1, .05]), "nose", depth=.07, units=[(.88, .670, .045, "Head"), (1.03, .690, .045, "Head"), (1.17, .710, .034, "Head2")],
         guides=[("Drl", [(.77, .715), (.95, .775), (1.15, .810), (1.36, .830)], .008), ("Turn", [(1.28, .66), (1.35, .72), (1.36, .78)], .009)])
    arches(sh); undertray(sh, .36); plate(sh, .56, "tail"); plate(sh, .42, "nose")
    if lod == 2:
        return sh
    for x in (-.95, -.32, .32, .95):                         # clearance lamps
        p = sh.top(abs(x), y0 + .14)[0][0]; marker(sh, x, p[1], p[2] + .008, "Tail", (.045, .018, .014)); p = sh.top(abs(x), y1 - .62)[0][0]; marker(sh, x, p[1], p[2] + .010, "Marker", (.045, .018, .014))
    for y in np.arange(y0 + 1.6, y1 - 1.5, 2.6):
        for sd in (1, -1):
            marker(sh, sd * (W + .001), y, .80, "Marker")
    mirrors(sh, y1 - .28 if not coach else y1 - .42, 2.10 if not coach else 2.42, 1.22, .22, .20, hang=coach); wipers(sh, y1 - .05, sweep=((1.0, .10), (-.05, -.98)), kw=.10) if False else None
    for x0, x1 in ((1.02, .08), (-.02, -.98)):
        t = np.linspace(0, 1, 11); x = x0 + (x1 - x0) * t; P, N = sh.front(np.abs(x), zb + .10 + .13 * t); P[:, 0] = x; m.add(tube(P + N * .012, .008, "Trim", 6)); Q, M_ = sh.front(np.abs(np.array([x0 * .6 + x1 * .4, (x0 + x1) / 2])), np.array([zb - .01, zb + .165])); Q[:, 0] = [x0 * .6 + x1 * .4, (x0 + x1) / 2]; m.add(tube(Q + M_ * .022, .010, "Trim", 6))
    boxes(m, [((0, (y0 + y1) / 2 - .4, floor), (1.17, L / 2 - .7, .02), "Dash"), ((0, y1 - .70, .92 + (floor - .38) * .55), (1.02, .22, .16), "Dash", .05)]); fl = floor + .02
    seats(sh, y0 + 1.1, y1 - 3.0, fl, .82, .34, 5); dx = -.68
    m.add(occupant((dx, y1 - 1.45, fl + .62), sh.lod, hands=np.array([dx, y1 - 1.05, fl + 1.0]), cloth="Cloth"), box((dx, y1 - 1.72, fl + .72), (.24, .06, .50), "Seat", .05), blob((dx, y1 - 1.42, fl + .46), (.24, .24, .08), "Seat", 4, (8, 14)))
    ring = [np.array([dx, y1 - 1.02, fl + .98]) + rot("x", -.95) @ np.array([.23 * np.cos(a), 0, .23 * np.sin(a)]) for a in np.linspace(0, 2 * np.pi, 28, endpoint=False)]; m.add(tube(ring, .016, "Trim", 8, closed=True))
    for x in (-.62, .62):                                    # ceiling light strips and grab rails
        boxes(m, [((x, y0 + 5.6, H - .24), (.05, 5.0, .012), "Interior")]); m.add(tube([(x * .75, y0 + 1.2, H - .55), (x * .75, y1 - 2.2, H - .55)], .016, "Chrome", 6))
    if not coach:
        for y in (2.2, 3.8, y1 - 2.0, .4, -1.4):
            m.add(tube([(.42, y, fl), (.42, y, H - .3)], .017, "Tape", 6))
    if not coach:
        boxes(m, [((0, 1.2, H + .10), (.86, 1.45, .13), "Paint", .07), ((0, y0 + 1.6, H + .07), (.88, .95, .10), "Paint", .06), ((0, 4.6, H + .05), (.45, .45, .06), "Trim", .04)]); boxes(m, [((x, y, H + .235), (.24, .24, .010), "Mesh", .004) for x in (-.4, .4) for y in (.6, 1.8)])
    else:
        boxes(m, [((0, 2.5, H + .06), (.80, 1.05, .10), "Paint", .07)]); boxes(m, [((0, .2, H + .02), (.36, .36, .04), "Trim", .03)])
    if ski:
        _ski_fit(sh, y0, y1, H)
    return sh


def _ski_fit(sh, y0, y1, H):
    """Resort coach: ski box on the tail, skis standing in it, roof box and snow on the roof edges."""
    m = sh.mesh; r = np.random.default_rng(4); y = y0 - .22
    boxes(m, [((0, y0 - .20, .74), (1.02, .22, .035), "Alu", .01), ((0, y0 - .39, .98), (1.02, .014, .22), "Accent", .008), *[((s * 1.02, y0 - .20, .98), (.014, .20, .22), "Accent", .008) for s in (1, -1)], *[((0, y0 - .06, z), (.95, .012, .02), "Alu", .005) for z in (1.35, 1.75)]])
    for i, x in enumerate(np.linspace(-.92, .92, 15)):
        if r.random() < .15:
            continue
        h = r.uniform(1.62, 1.86); yy = y + r.uniform(-.06, .06); mat = ("Trim", "Accent", "Cargo", "Cloth3", "Tape", "Cloth")[int(r.integers(6))]; a = r.normal(0, .025)
        for d in (0., .018):                                 # a pair of skis: flat sole, shovel bent forward
            z = np.linspace(.76, .76 + h, 12); b = .09 * np.clip((z - z[-1] + .20) / .20, 0, 1) ** 2; m.add(tube(np.stack([x + a * (z - .76), yy + d * 1.0 + (b if d else -b), z], 1), [.045] * 11 + [.028], mat, 8, flat=1., e=2.4).moved() if False else _ski(x, yy + d, a, h, mat, 1 if d else -1))
        m.add(tube([(x + .055, yy + .05, .78), (x + .055 + a, yy + .05, 2.02)], .007, "Alu", 5))
    boxes(m, [((0, 5.2, H + .10), (.62, .95, .14), "Trim", .08)])


def _ski(x, y, a, h, mat, side):
    z = np.linspace(0, h, 14); w = np.interp(z / h, [0, .05, .5, .93, 1], [.030, .050, .034, .055, .012]); b = .085 * np.clip((z / h - .88) / .12, 0, 1) ** 2 * side
    G = np.stack([np.stack([x + a * z + sx * w, y + b + sy * .006, .76 + z], 1) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))], 1); g = grid(G, mat, closed_v=True); c = np.stack([x + a * z, y + b, .76 + z], 1)
    n = g.fnormals(); q = g.V[g.F]; fn = unit(np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])); cc = q.mean(1); o = np.stack([np.interp(cc[:, 2], c[:, 2], c[:, i]) for i in (0, 1)], 1); bad = ((cc[:, :2] - o) * fn[:, :2]).sum(1) < 0; fn[bad] *= -1; q[bad] = q[bad][:, ::-1]
    return Mesh(q.reshape(-1, 3), np.repeat(fn, 3, 0), np.arange(3 * len(q)).reshape(-1, 3), g.M)


def _cab(lod, y1, W=2.30, H=2.62, WB=4.4, deep=1.95, z0=.62):
    """Forward-control truck cab."""
    R = .46; y0 = y1 - deep
    s = dict(W=W, H=H, WB=WB, R=R, tw=.27, y1=y1, y0=y0, L=deep, spine=(1.25, .8, .75), arches=[(WB, R, .57, .0)], arch_in=.5, gather=.14, pw=[(y0, W / 2), (y1 - .5, W / 2), (y1, W / 2 - .03)], zu=1.50, tumble=.075, zl=1.0, kick=.006, tuck=.05, tuck_z=.1,
             zt=[(y0, H), (y1 - .9, H), (y1, H - .10)], crown=.05, k_top=.22, floor=[(y0, z0), (y1 - .75, z0), (y1 - .55, .36), (y1, .34)], nose=[(.3, .06), (.40, .015), (.52, .0), (.82, .0), (.90, .022), (1.32, .035), (1.45, .055), (2.30, .30), (H, .44)], nose_plan=(.05, .125, 5.5), k_nose=.10, tail=0., tail_plan=(.0, .0), k_tail=.06, snap=())
    sh = Skin(s, CarBody(s), lod); m = sh.mesh; g = dict(w=.0026, depth=.010, only=("Paint", "Trim", "TrimGloss"))
    if lod < 2:
        m.paint(front_field(rounded([(-.2, 1.36), (1.10, 1.36), (1.10, 1.55), (1.05, H - .26), (-.2, H - .23)], [0, .05, .05, .12, 0], 8), ymin=y1 - .8), "TrimGloss", only=("Paint",))
    pane(sh, front_field(rounded([(-.2, 1.44), (1.07, 1.44), (1.02, H - .31), (-.2, H - .28)], [0, .10, .12, 0], 8), ymin=y1 - .8), "Glass", .035, .006, "Rubber")
    pane(sh, side_field(rounded([(y1 - 1.44, 1.48), (y1 - .24, 1.36), (y1 - .55, H - .33), (y1 - 1.44, H - .31)], [.06, .08, .10, .06]), .6), "Glass", .022, .008, "Rubber")
    m.paint(front_field(rect(-1.3, 1.3, .2, .86, .02), ymin=y1 - .72), "Trim", only=("Paint",))
    if lod < 2:
        grille(sh, rounded([(-.2, 1.00), (.70, 1.00), (.74, 1.25), (-.2, 1.25)], .03), bars=(.052, .42, 0), bar_mat="TrimGloss", depth=.05); grille(sh, rounded([(-.2, .47), (.50, .47), (.46, .62), (-.2, .62)], .03), bars=(.036, .35, 0), depth=.05)
    if lod == 0:
        m.groove(side_field(rounded([(y1 - 1.52, .92), (y1 - .74, .92), (y1 - .20, 1.26), (y1 - .47, H - .23), (y1 - 1.52, H - .21)], .06), .6), **g)
        m.groove(front_field(rounded([(-.2, .955), (.99, .955), (1.01, 1.32), (-.2, 1.32)], .05), ymin=y1 - .5), **g)
    lamp(sh, rounded([(.62, .600), (1.02, .580), (1.26, .640), (1.27, .800), (1.02, .800), (.66, .770)], [.05, .06, .05, .04, .06, .05]), "nose", depth=.06, units=[(.775, .690, .046, "Head"), (.915, .690, .040, "Head2")], guides=[("Drl", [(.68, .750), (.85, .768), (1.05, .775), (1.22, .770)], .008), ("Turn", [(1.10, .660), (1.16, .690), (1.18, .735)], .009)])
    arches(sh); undertray(sh, z0 + .06)
    if lod < 2:
        mirrors(sh, y1 - .34, 1.92, W / 2 - .04, .20, .22)
        for s_ in (1, -1):
            P, N = sh.side(np.array([y1 - 1.40, y1 - 1.32, y1 - 1.18]), 1.20); m.add(tube((P + N * np.array([.004, .028, .024])[:, None]) * [s_, 1, 1], .013, "Trim", 7, k=8))
            boxes(m, [((s_ * (W / 2 - .06), y1 - .62, .40), (.07, .10, .015), "Alu", .006), ((s_ * (W / 2 - .05), y1 - .60, .66), (.07, .09, .015), "Alu", .006)])
        boxes(m, [((0, y1 - .62, 1.28), (1.0, .24, .10), "Dash", .06), ((0, y1 - deep + .06, 1.6), (1.05, .02, .75), "Dash")])
        for x in (-.52, .52):
            m.add(blob((x, y1 - 1.30, 1.02), (.25, .25, .10), "Seat", 4, (8, 14)), blob((x, y1 - 1.56, 1.46), (.24, .07, .40), "Seat", 4, (8, 14), R=rot("x", .12)))
        m.add(occupant((-.52, y1 - 1.32, 1.20), lod, hands=np.array([-.52, y1 - .93, 1.48]), cloth="Cloth"))
        ring = [np.array([-.52, y1 - .90, 1.44]) + rot("x", -.95) @ np.array([.21 * np.cos(a), 0, .21 * np.sin(a)]) for a in np.linspace(0, 2 * np.pi, 24, endpoint=False)]; m.add(tube(ring, .015, "Trim", 7, closed=True))
        for x0, x1 in ((.92, .05), (-.02, -.88)):
            t = np.linspace(0, 1, 9); x = x0 + (x1 - x0) * t; P, N = sh.front(np.abs(x), 1.49 + .07 * t); P[:, 0] = x; m.add(tube(P + N * .012, .008, "Trim", 6)); q = np.array([x0 * .7 + x1 * .3, (x0 + x1) / 2]); Q, M_ = sh.front(np.abs(q), np.array([1.40, 1.525])); Q[:, 0] = q; m.add(tube(Q + M_ * .020, .009, "Trim", 6))
        for x in (-.8, -.28, .28, .8):
            p = sh.top(abs(x), y1 - .62)[0][0]; marker(sh, x, p[1], p[2] + .010, "Marker", (.042, .018, .014))
        for s_ in (1, -1):
            P, _ = sh.side(y1 - .50, 1.12); marker(sh, s_ * P[0, 0], y1 - .50, 1.12, _side_turn(s_), (.012, .030, .014))
    plate(sh, .42, "nose"); return sh


_side_turn = lambda s: "TurnR" if s > 0 else "TurnL"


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
        boxes(m, [((0, y0 - .001, 2.185), (.009, .006, 1.03), "Rubber", .002), *[((0, y0 - .001, z), (W / 2 - .08, .006, .008), "Rubber", .002) for z in (1.155, 3.215)], *[((s * (W / 2 - .085), y0 - .001, 2.185), (.007, .006, 1.03), "Rubber", .002) for s in (1, -1)]])      # seals round both doors
        boxes(m, [((x, y0 - .006, 1.235), (.14, .002, .025), "Tape", .001) for x in (-.93, -.435, .435, .93)] + [((s * (W / 2 - .19), y0 - .006, 3.17), (.075, .002, .018), "Tape", .001) for s in (1, -1)])      # reflective strips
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
    if lod < 2:                                              # trading name on both sides
        for s in (1, -1):
            Y, Z = np.meshgrid(np.linspace(y0 + .75, b.y1 - .55, 6), np.linspace(2.05, 2.75, 3), indexing="ij"); P = np.stack([np.full(Y.shape, s * (W / 2 + .004)), Y, Z], -1); N = np.zeros_like(P); N[..., 0] = s; m.add(fix_out(grid(P, "LiveryBox" + ("R" if s > 0 else "L"), N=N)))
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
    a = np.linspace(.02, 1.52, 14 if lod < 2 else 6)         # curved mouldboard, hollow side forward, throwing to +X
    xs = np.linspace(-1.5, 1.5, 16 if lod < 2 else 5)
    G = np.stack([np.stack([np.full(len(a), x), .62 * (1 - np.cos(a)), .08 + .92 * np.sin(a)], 1) for x in xs])
    p = grid(G, "Accent"); q = p.copy(); q.V[:, 1] -= .025; q.N = -q.N; q.M[:] = "Trim"
    bl = Mesh().add(fix_out(p), fix_out(q))
    boxes(bl, [((x, -.02, .42), (.018, .075, .32), "Trim") for x in np.linspace(-1.3, 1.3, 6)]); boxes(bl, [((0, -.07, .50), (1.35, .05, .06), "Trim"), ((0, .62, 1.0), (1.5, .012, .022), "Trim", .006)])
    bl.add(box((0, .0, .07), (1.5, .014, .055), "Steel")); boxes(bl, [((s * 1.47, .10, 1.18), (.014, .014, .26), "Tape", .005) for s in (1, -1)]); boxes(bl, [((x, .035, .13), (.05, .012, .05), "Marker", .006) for x in (-1.38, 1.38)])
    m.add(bl.moved((0, y1 + .42, .0), rot("z", -.38)))
    boxes(m, [((s * .4, y1 + .28, .52), (.05, .40, .05), "Trim") for s in (1, -1)])
    prof = [(.55, .98), (1.08, 1.75), (1.14, 2.35), (1.06, 2.42)]
    hop = grid(np.stack([np.stack([np.concatenate([[x for x, _ in prof], [-x for x, _ in prof[::-1]]]), np.full(8, y), np.concatenate([[z for _, z in prof], [z for _, z in prof[::-1]]])], 1) for y in (y0 + .35, y0 + .36, y1 - 2.15, y1 - 2.14)]), "Accent")
    n = hop.fnormals(); hop = Mesh(hop.V[hop.F].reshape(-1, 3), np.repeat(n, 3, 0), np.arange(3 * len(hop.F)).reshape(-1, 3), hop.M)
    c = hop.V - [0, 1.2, 1.8]; hop.N = np.where((hop.N * c).sum(1, keepdims=True) < 0, -hop.N, hop.N); m.add(fix_out(hop))
    boxes(m, [((s * 1.12, y, 2.0), (.03, .03, .40), "Accent") for s in (1, -1) for y in np.arange(y0 + .5, y1 - 2.2, .75)])
    boxes(m, [((0, (y0 + y1) / 2 - .9, 2.42), (1.06, 2.15, .03), "Tarp", .02), ((0, y0 + .05, .72), (.30, .22, .16), "Trim")])
    o = np.array([(x, z) for x, z in prof] + [(-x, z) for x, z in prof[::-1]])
    for y, sg in ((y0 + .35, -1), (y1 - 2.14, 1)):           # end walls in the shape of the hopper
        V = np.column_stack([o[:, 0], np.full(len(o), y), o[:, 1]]); m.add(fix_out(Mesh(V, np.tile([0., sg, 0], (len(V), 1)), np.array([(0, i, i + 1) for i in range(1, len(V) - 1)]), np.full(len(V) - 2, "Accent", object))))
        boxes(m, [((0, y + sg * .02, z), (w, .02, .025), "Accent", .006) for z, w in ((1.10, .60), (1.72, 1.02), (2.30, 1.10))])
    if lod < 2:                                              # gritting disc and its chute
        m.add(blob((0, y0 - .02, .40), (.24, .24, .018), "Steel", 2, (6, 24)), box((0, y0 + .02, .56), (.11, .09, .14), "Accent", .02))
    _chassis(m, y0 + .1, y1 - .8, 2.3); _tail_bar(sh, y0 - .01, .90, 2.3)
    if lod < 2:                                              # working lamps above the blade
        for s in (1, -1):
            P, N = sh.front(.80, 1.40); c = P[0] * [s, 1, 1] + [0, .10, .0]; m.add(tube([c + [0, -.12, -.02], c], .014, "Trim", 7), blob(c + [0, .01, .03], (.085, .055, .060), "Trim", 4, (10, 18)), blob(c + [0, .055, .03], (.070, .018, .046), "Head2", 4, (8, 16)))
    for x in (-.8, .8):
        m.add(blob((x, y1 - .95, 2.70), (.075, .075, .085), "Beacon", 3, (10, 16)), blob((x, y1 - .95, 2.61), (.09, .09, .02), "Trim", 4, (6, 14)))
    sh.s.update(L=y1 - y0 + 1.0, H=2.8, y0=y0, twin=(True, False))
    return sh


LARGE = {"city_bus": bus, "coach": lambda lod=0: bus(lod, True), "ski_bus": lambda lod=0: bus(lod, True, True), "box_truck": box_truck, "snowplough": snowplough}


def truck_wheel(R, w, lod, twin, front):
    """Ten-hole steel wheel; outer face +x. Rear axles carry two tyres."""
    m = wheel(R=R, w=w * (.98 if not twin else .9), rim=R * .58, style="steel", lod=lod, disc=False, col="Steel", fine=False)
    if twin:
        m.V[:, 0] -= 0
        m.add(wheel(R=R, w=w * .9, rim=R * .58, style="steel", lod=2 if lod else 1, disc=False, col="Steel").moved((-w * 1.08, 0, 0)))
    if lod < 2:
        m.add(blob((w * .30 + (.05 if front else -.01), 0, 0), (.06 if front else .10, .075, .075), "Steel", 3, (10, 18)))
    return m
