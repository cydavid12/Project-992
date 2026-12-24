"""Exterior lamps of the 992 GT3 RS: headlamps, light bar, clusters, wordmark, fog/reflectors, stop and plate lamps.

build(ctx) -> dict of objects. Channels are independent:
    set_state(running, brake, high_stop, indicator_l, indicator_r, plate, head, frame=None)
Values are 0-1 (bools allowed); omitted channels keep their value. With frame=N the change is keyframed.
Positions are photo-measured defaults, overridden by outlines found in body_interface.json.
"""
import json
import math
import os
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
import lights_geo as g
import lights_mats as lm

IFACE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "body_interface.json")

# Headlamp (right side): front-view centre, half-axes, surface lean
HEAD = dict(x=0.690, z=0.700, a=0.124, b=0.115, y=2.946, sx=-0.51, sz=-1.40, bulge=0.026, shear=0.16)
# Rear light bar, plan curve of the outer lens at z=0.740 and the edges of the opening against x
PLAN = [(0, -.900), (.12, -.8975), (.25, -.888), (.36, -.872), (.45, -.850), (.53, -.813), (.60, -.760), (.66, -.697),
        (.71, -.625), (.75, -.560), (.785, -.493), (.815, -.435), (.835, -.392), (.850, -.352)]
Z_TOP = [(0, .772), (.30, .7712), (.50, .768), (.62, .7645), (.72, .760), (.78, .7545), (.82, .7480), (.828, .7440)]
Z_BOT = [(0, .704), (.424, .704), (.431, .7025), (.437, .698), (.442, .691), (.448, .6845), (.456, .680), (.470, .6775), (.60, .676),
         (.70, .677), (.745, .6805), (.775, .689), (.80, .706), (.815, .7215), (.828, .7425)]
X_JOINT, X_TIP = .447, .827
OWN_OPENINGS = bool(os.environ.get("P992_LIGHTS_OWN"))  # preview against the photo-solved openings instead of the body's


def interface():
    try:
        with open(IFACE) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def body_curves():
    """Exact trim curves of the body skin (denser than the interface outlines)."""
    try:
        with open(os.path.join(os.path.dirname(IFACE), "body_data.json")) as f:
            return json.load(f).get("curves", {})
    except (OSError, ValueError):
        return {}


# --- headlamp ---------------------------------------------------------------------------------------------------------

class HeadSurface:
    """Outer lens surface over the front view (u right-outboard, v up), fitted through the opening outline."""

    def __init__(self, outline=None):
        th = np.linspace(0, 2 * math.pi, 145)[:-1]
        if outline is not None and len(outline) >= 8:
            P = np.asarray(outline, float)
            if P[:, 0].mean() < 0:
                P = P * (-1, 1, 1)
            self.x0, self.z0 = (P[:, 0].min() + P[:, 0].max()) / 2, (P[:, 2].min() + P[:, 2].max()) / 2
            u, v = P[:, 0] - self.x0, P[:, 2] - self.z0
            A = np.c_[u, v, np.ones(len(u))]
            self.sx, self.sz, self.y0 = np.linalg.lstsq(A, P[:, 1], rcond=None)[0]
            a = np.arctan2(v, u) % (2 * math.pi)
            o = np.argsort(a)
            f = lambda q: np.interp(th, a[o], q[o], period=2 * math.pi)
            self.R = f(np.hypot(u, v))
            self.res = f(P[:, 1] - A @ (self.sx, self.sz, self.y0))
        else:
            h = HEAD
            self.x0, self.z0, self.y0, self.sx, self.sz = h["x"], h["z"], h["y"], h["sx"], h["sz"]
            # Sheared ellipse: the crown leans inboard, like the photo
            t = np.linspace(0, 2 * math.pi, 721)
            v = h["b"] * np.sin(t)
            u = h["a"] * np.cos(t) - h["shear"] * v
            a = np.unwrap(np.arctan2(v, u)) % (2 * math.pi)
            o = np.argsort(a)
            self.R = np.interp(th, a[o], np.hypot(u, v)[o], period=2 * math.pi)
            self.res = 0 * th
        # Low-pass both rim functions: a sampled outline must not ripple the lens highlight
        def lp(q, k):
            F = np.fft.rfft(q)
            F[k + 1:] = 0
            return np.fft.irfft(F, len(q))
        self.R, self.res = lp(self.R, 9), lp(self.res, 7)
        self.th = th
        self.bulge = HEAD["bulge"]
        F = np.fft.rfft(self.res) / len(self.res) * 2
        F[0] /= 2
        self.Fr = F[:8]
        self.a, self.b = self.R[[0, 72]].mean(), self.R[[36, 108]].mean()

    def rim(self, th, inset=0.0):
        return np.interp(th, self.th, self.R, period=2 * math.pi) - inset

    def loop(self, k=1.0, n=144, inset=0.0):
        t = np.linspace(0, 2 * math.pi, n + 1)[:-1]
        r = self.rim(t, inset) * k
        return np.c_[r * np.cos(t), r * np.sin(t)]

    def rho(self, uv):
        uv = np.asarray(uv, float)
        return np.hypot(uv[:, 0], uv[:, 1]) / self.rim(np.arctan2(uv[:, 1], uv[:, 0]))

    def y(self, uv):
        uv = np.asarray(uv, float)
        r = self.rho(uv)
        # harmonic extension of the rim residual: order n decays as r^n, so rim detail never dents the lens
        w = r * np.exp(1j * np.arctan2(uv[:, 1], uv[:, 0]))
        res = sum((self.Fr[n] * w ** n).real for n in range(8))
        return self.y0 + self.sx * uv[:, 0] + self.sz * uv[:, 1] + res + self.bulge * (1 - r ** 2)

    def P(self, uv, d=0.0):
        """Point at depth d behind the lens, measured along Y."""
        uv = np.asarray(uv, float)
        return np.c_[self.x0 + uv[:, 0], self.y(uv) - d, self.z0 + uv[:, 1]]

    def normal(self, uv):
        uv, e = np.asarray(uv, float), 1e-4
        gu = (self.y(uv + (e, 0)) - self.y(uv - (e, 0))) / (2 * e)
        gv = (self.y(uv + (0, e)) - self.y(uv - (0, e))) / (2 * e)
        n = np.c_[-gu, np.ones(len(uv)), -gv]
        return n / np.linalg.norm(n, axis=1)[:, None]

    def Pn(self, uv, d):
        """Offset along the lens normal (true thickness)."""
        return self.P(uv) - self.normal(uv) * np.reshape(d, (-1, 1))


# Module openings in the bezel, front view metres from the projector centre
PROJ_C = (0.0, 0.007)
MOD = (1.20, 1.06)  # opening scale solved against direkte_front
_m = lambda *c: [(x / 1000, y / 1000, r / 1000) for x, y, r in c]
MODULES = {
    "DRL_UO": _m((32, 27, 2.5), (40, 19.5, 3), (71, 20.5, 4), (75, 34, 6), (62, 51, 4), (55, 48, 5)),
    "DRL_LO": _m((33, -25, 2.5), (45, -15.5, 3), (73, -16.5, 4), (74, -31, 6), (62, -40, 4), (52, -38, 5)),
    "TOP": _m((-23, 36, 4), (23, 36, 4), (35, 56, 5), (32, 61, 3), (-32, 61, 3), (-35, 56, 5)),
    "LOW": _m((-29, -53, 5), (29, -53, 5), (20, -38, 4), (-20, -38, 4)),
    "PROJ": _m((-35, -33, 21), (35, -33, 21), (35, 33, 21), (-35, 33, 21)),
}
for _k in ("UO", "LO"):
    MODULES["DRL_" + _k[0] + "I"] = [(-x, y, r) for x, y, r in MODULES["DRL_" + _k]][::-1]


def build_headlamp(ctx, S, side, M, out):
    mir = side == "L"
    pre = "P992_Lights_Head"
    kx, kz = S.a / .124, S.b / .115
    C = np.array([PROJ_C[0], PROJ_C[1]]) * (kx, kz)

    names_drl = [n for n in MODULES if n.startswith("DRL")]

    def corners(name):
        return [(x * kx * MOD[0] + C[0], y * kz * MOD[1] + C[1], r * MOD[0]) for x, y, r in MODULES[name]]

    def face(uv):
        """Depth behind the lens where the module faces sit: near the lens at the crown, far behind it low down."""
        uv = np.asarray(uv, float)
        main = 0.070 - 0.55 * uv[:, 1] / kz - 0.26 * uv[:, 0] / kx
        return 0.017 + np.logaddexp(0, (main - 0.017) / 0.008) * 0.008

    def depth(uv):
        """Housing bowl: steep walls from the trim ring, a floor well behind the modules, a ramp carrying the light curtain."""
        uv = np.asarray(uv, float)
        t = g.smoothstep(-0.050, -0.104, uv[:, 1] / kz)
        d = (face(uv) + .034) * (1 - t) + .036 * t
        return .0225 + (d - .0225) * g.smoothstep(.888, .790, S.rho(uv))

    def slope_normal(uv):
        fy, e = lambda q: S.y(q) - depth(q), 3e-4
        gu, gv = [(fy(uv + d) - fy(uv - d)) / (2 * e) for d in (np.array((e, 0)), np.array((0, e)))]
        n = np.c_[-gu, 0 * gu + 1, -gv]
        return n / np.linalg.norm(n, axis=1)[:, None]

    def add(name, mesh, mats, **k):
        ob = mesh.build(ctx, f"{pre}{name}_{side}", mats, mirror=mir, **k)
        out[ob.name] = ob
        return ob

    # Outer lens: 3 mm polycarbonate shell, closed solid with a rolled edge
    nr, nt = 30, 144
    rr = np.sin(np.linspace(0.0, math.pi / 2, nr + 1)[1:]) ** 0.9
    t = np.linspace(0, 2 * math.pi, nt + 1)[:-1]
    R = S.rim(t, 0.0016)
    polar = lambda k: np.c_[k * R * np.cos(t), k * R * np.sin(t)]
    m = g.Mesh()
    shell = [S.Pn(polar(k), 0.0) for k in rr[:-1]]
    e = [(1 - .0016 / .12 * (1 - math.sin(a)), .0015 * (1 - math.cos(a))) for a in np.linspace(0, math.pi / 2, 5)]
    shell += [S.Pn(polar(k), d) for k, d in e] + [S.Pn(polar(.9995), .0030)]
    shell += [S.Pn(polar(k), 0.0030) for k in rr[::-1][1:]]
    A = m.grid(np.array(shell), cv=True)
    n0, n1 = len(m.v), len(m.v) + 1
    m.v += [tuple(S.Pn(np.zeros((1, 2)), 0)[0]), tuple(S.Pn(np.zeros((1, 2)), .003)[0])]
    last = A + (len(shell) - 1) * nt
    for i in range(nt):
        j = (i + 1) % nt
        m.f += [(n0, A + i, A + j), (n1, last + j, last + i)]
        m.m += [0, 0]
    add("Lens", m, M["lens"], smooth=60)

    # Rubber gasket in the panel gap
    m = g.Mesh()
    o = S.loop(1.0, 144)
    nrm = S.normal(o * .985)
    tube_path = S.P(o) - nrm * .0012
    sec = [(0.0013 * math.cos(a), 0.0013 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 9)[:-1]]
    T = np.roll(tube_path, -1, 0) - np.roll(tube_path, 1, 0)
    T /= np.linalg.norm(T, axis=1)[:, None]
    B = np.cross(T, nrm)
    m.grid(np.array([[p + a * b + c * n for a, c in sec] for p, b, n in zip(tube_path, B, nrm)]), cu=True, cv=True)
    add("Gasket", m, M["rubber"])

    # Printed black frit on the inside of the lens, a deep smoked collar, then the bright trim ring
    m = g.Mesh()
    m.grid(np.array([S.Pn(S.loop(k), .0034) for k in np.linspace(.992, .962, 4)]), 0, cv=True)
    prof = [(.962, .0064, 0), (.957, .0110, 0), (.952, .0135, 2), (.930, .0160, 2), (.906, .0190, 2), (.9035, .0192, 2), (.9020, .0176, 1),
            (.8990, .0165, 1), (.8950, .0163, 1), (.8915, .0172, 1), (.8895, .0192, 1), (.8885, .0230, 1)]
    for (k0, d0, _), (k1, d1, mt) in zip(prof, prof[1:]):
        m.grid(np.array([S.P(S.loop(k), d) for k, d in ((k0, d0), (k1, d1))]), mt, cv=True)
    add("Trim", m, [M["gloss"], M["trim"], M["collar"]], smooth=40)

    # Housing back shell, closes the opening behind the lens
    m = g.Mesh()
    m.grid(np.array([S.P(S.loop(k), d) for k, d in ((.996, .004), (.985, .05), (.95, .13), (.80, .17), (.4, .185), (.02, .19))]), cv=True)
    add("Housing", m, M["matte"], recalc=False)

    # Gloss-black housing bowl behind the modules
    m = g.Mesh()
    m.grid(np.array([S.P(S.loop(k), depth(S.loop(k))) for k in np.r_[np.linspace(.8885, .78, 26), np.linspace(.77, .012, 56)]]), 0, cv=True)
    add("Bezel", m, M["bowl"], smooth=60)

    # Every module is its own pod standing in the bowl. Faces are more upright than the lens and keep clear of it.
    def plane(name):
        c = np.array([(p[0], p[1]) for p in corners(name)])
        o = c.mean(0)
        y = S.P([o])[0, 1] - face([o])[0]
        co = np.array([S.sx + .28, -.62])
        y -= max(0.0, float(np.max(y + (c - o) @ co - (S.P(c)[:, 1] - .0150))))
        return lambda uv, h=0.0: np.c_[S.x0 + np.asarray(uv)[:, 0], y + (np.asarray(uv) - o) @ co + h, S.z0 + np.asarray(uv)[:, 1]]

    def pod(m, cs, fr, lip, wall, back=-.060, inner=.0024):
        """Hollow moulded pod: outer skin, rolled front lip, inner wall down to the light source."""
        skin = [(lip + .0016, back), (lip, -.0016), (lip - .0004, -.0006), (lip - .0011, 0), (.0007, 0), (.0001, -.0004), (-.0002, -.0012)]
        for (a, ha), (b, hb) in zip(skin, skin[1:]):
            m.grid(np.array([fr(g.fillet(cs, a, 6), ha), fr(g.fillet(cs, b, 6), hb)]), 0, cv=True)
        m.grid(np.array([fr(g.fillet(cs, -.0002 - inner * q, 6), -.0012 - (wall - .0012) * q) for q in np.linspace(0, 1, 5)]), 1, cv=True)

    def crowned(m, cs, fr, off, h0, crown, thick, k0=1.0):
        """Closed optic with a convex front and flat back; genuinely refracts what lies behind it."""
        L = g.fillet(cs, off, 6)
        cen = L.mean(0)
        ks = np.r_[1, .985, .95, np.linspace(.88, .06, 9)]
        fz = lambda k: h0 + crown * (1 - k ** 2) - (.0009 * (1 - math.sqrt(max(0, 1 - ((k - .95) / .05) ** 2))) if k > .95 else 0)
        A = [fr(cen + (L - cen) * k, fz(k)) for k in ks]
        K = [fr(cen + (L - cen) * k, h0 - thick) for k in ks[::-1]]
        m.grid(np.array(A + K), cv=True)
        m.grid(np.array([K[-1], A[0]]), cv=True)
        m.cap(A[-1])
        m.cap(K[0], 0, True)

    shell, m, glass = g.Mesh(), g.Mesh(), g.Mesh()
    for n in names_drl:
        cs, fr = corners(n), plane(n)
        pod(shell, cs, fr, .0034, .0165)
        # light engine: a hot moulded optic at the wide outer end throws its light along a fluted reflector that rises
        # towards the projector, so the module fades inward as the real one does
        L = g.fillet(cs, -.0026, 6)
        ax = np.array([sum(p[0] for p in cs) / len(cs) - C[0], sum(p[1] for p in cs) / len(cs) - C[1]]) * (1, .55)
        ax /= np.linalg.norm(ax)
        q = L @ ax
        q0, q1 = q.min(), q.max()
        fall = lambda P: -.0165 + .0085 * np.clip((q1 - P @ ax) / (q1 - q0), 0, 1) ** 1.4
        VV, FF = g.triangulate(L, (), .0016)
        VV = np.asarray(VV)
        side_ = VV @ np.array([-ax[1], ax[0]])
        m.add(fr(VV, fall(VV) + .0004 * np.sin(side_ * 2 * math.pi / .0034)), FF, 1)
        o = L.mean(0)
        hot = lambda k: o + ax * (q1 - o @ ax) * .40 + (L - o) * (.56, .66) * k
        rows_ = [(1, -.0162), (1, -.0128), (.94, -.0112), (.80, -.0101), (.55, -.0094), (.25, -.0091)]
        G = [fr(hot(k), h) for k, h in rows_]
        m.grid(np.array(G), 0, cv=True)
        m.cap(G[-1], 0)
        crowned(glass, cs, fr, -.0007, -.0062, .0036, .0030)
    add("DRL", m, [M["drl"], M["drl_face"]], smooth=40)

    # Upper and lower auxiliary modules: twin smoked parabolas split by a post, behind a clear optic
    m = g.Mesh()
    for n in ("TOP", "LOW"):
        cs, fr = corners(n), plane(n)
        pod(shell, cs, fr, .0030, .0040, inner=.0008)
        c = np.array([(p[0], p[1]) for p in cs])
        lo, hi = c.min(0), c.max(0)
        mid = (lo + hi) / 2
        for sg in (-1, 1):
            us = np.linspace(mid[0], hi[0] if sg > 0 else lo[0], 19)
            ws = np.linspace(lo[1], hi[1], 17)
            s_, q_ = np.linspace(-1, 1, 19), np.linspace(-1, 1, 17)
            m.grid(np.array([fr(np.c_[np.full(17, a), ws], -.0215 + .0125 * np.minimum(1, .55 * sa * sa + .75 * q_ * q_)) for a, sa in zip(us, s_)]), 0)
            chip = [(us[9] + dx, mid[1] + dy, .0006) for dx, dy in ((-.0026, -.0014), (.0026, -.0014), (.0026, .0014), (-.0026, .0014))]
            g.extrude(m, chip, [], lambda p, h: fr(p, h - .0205), .0016, bevel=.0003, mat=2)
        post = [(mid[0] + dx, mid[1] + dy, .0008) for dx, dy in ((-.0013, -.0085), (.0013, -.0085), (.0013, .0085), (-.0013, .0085))]
        g.extrude(m, post, [], lambda p, h: fr(p, h - .0085), .012, bevel=.0004, mat=1)
        crowned(glass, cs, fr, -.0007, -.0035, .0012, .0022)
    add("AuxReflector", m, [M["reflector_dark"], M["bowl"], M["low_beam"]], smooth=40)
    add("Pods", shell, [M["bowl"], M["reflector"]], smooth=40)
    add("Covers", glass, M["optic_clear"], smooth=40)

    # Projector: barrel, retaining ring, thick aspheric lens, reflector bowl and LED chips
    pc = corners("PROJ")
    fy = float((S.P([C])[:, 1] - face([C]))[0]) + .012
    fr = lambda p, h=0.0: np.c_[S.x0 + np.asarray(p)[:, 0], np.full(len(p), fy) + h, S.z0 + np.asarray(p)[:, 1]]
    m = g.Mesh()
    pr = [(.0004, -.062, 0), (-.0016, .010, 0), (-.0020, .0112, 0), (-.0030, .0116, 0), (-.0040, .0112, 0), (-.0046, .0100, 1),
          (-.0052, .0092, 1), (-.0060, .0090, 1), (-.0066, .0080, 1), (-.0070, .0, 0), (-.0078, -.004, 0), (-.0078, -.010, 0),
          (-.0090, -.0105, 0), (-.0090, -.020, 0), (-.0110, -.056, 0)]
    for (o0, h0, _), (o1, h1, mt) in zip(pr, pr[1:]):
        m.grid(np.array([fr(g.fillet(pc, o0, 10), h0), fr(g.fillet(pc, o1, 10), h1)]), mt, cv=True, flip=True)
    add("Barrel", m, [M["bowl"], M["collar"]], smooth=35)

    m = g.Mesh()
    # Aspheric lens: sag depends only on the distance from the axis; the barrel crops it to its flat-sided outline
    edge = g.fillet(pc, -.0066, 10)
    sag = lambda q: (np.sum((q - C) ** 2, 1) / (2 * .052) * (1 + np.sum((q - C) ** 2, 1) / (4 * .052 ** 2)))
    ks = np.linspace(1, 0, 25)[:-1] ** .8
    lay = [C + (edge - C) * k for k in ks]
    front = [fr(q, .0200 - sag(q)) for q in lay]
    back = [fr(q, -.0060 + 0 * q[:, 0]) for q in lay[::-1]]
    m.grid(np.array(front + back), cv=True)
    m.cap(front[-1])
    m.cap(back[0], 0, True)
    m.grid(np.array([back[-1], front[0]]), cv=True)
    add("Projector", m, M["optic"], smooth=50)

    m = g.Mesh()
    bowl = g.fillet(pc, -.0082, 10)
    m.grid(np.array([fr(q, -.052 + np.minimum(np.sum((q - C) ** 2, 1) / .040, .040)) for q in (C + (bowl - C) * k for k in np.linspace(1, .04, 24))]), 0, cv=True)
    add("ProjBowl", m, M["reflector"], smooth=60)
    # Matrix light source: two staggered rows of LED chips on a dark carrier with a cut-off edge between them
    m = g.Mesh()
    for row, nchip in ((-.0052, 11), (.0052, 9)):
        for i in range(nchip):
            u = C[0] + (i - (nchip - 1) / 2) * .0042
            q = [(u + dx, C[1] + row + dy, .0003) for dx, dy in ((-.0016, -.0019), (.0016, -.0019), (.0016, .0019), (-.0016, .0019))]
            g.extrude(m, q, [], lambda p, h: fr(p, h - .038), .004, bevel=.0003)
    q = [(C[0] - .027, C[1] - .0011, .0004), (C[0] + .027, C[1] - .0011, .0004), (C[0] + .027, C[1] + .0011, .0004), (C[0] - .027, C[1] + .0011, .0004)]
    g.extrude(m, q, [], lambda p, h: fr(p, h - .028), .012, bevel=.0004, mat=1)
    add("LowBeam", m, [M["low_beam"], M["trim"]])

    # Light curtain on the ramp: staggered dashes fanning outward
    m = g.Mesh()
    v_top, v_bot = -.0640 * kz, -.0985 * kz
    ncol, nrow = 25, 7
    sec = [(.00058 * math.cos(w), .00058 * math.sin(w)) for w in np.linspace(0, 2 * math.pi, 7)[:-1]]
    for i in range(ncol):
        a = (i - (ncol - 1) / 2) / ((ncol - 1) / 2)
        for j in range(nrow):
            f0 = (j + (.5 if i % 2 else 0)) / (nrow + .5)
            ff = f0 + np.linspace(0, .56 / (nrow + .5), 5)
            pts = np.c_[C[0] * .6 + a * (.036 + .013 * ff) * kx, v_top + (v_bot - v_top) * ff - .004 * (1 - a * a)]
            if S.rho(pts).max() < .835:
                g.tube(m, S.P(pts, depth(pts) - .0003), slope_normal(pts), sec, np.array([.5, 1, 1, 1, .5]))
    add("Curtain", m, M["curtain"], smooth=60)

    # Small wordmark on the inboard housing wall (reads normally on both sides)
    m = g.Mesh()
    sg = -1 if mir else 1
    cu, cv = -.074 * kx, -.010 * kz
    sc = .00012
    for i, ch in enumerate("PORSCHE"):
        o_, h_ = g.letter(ch, sc)
        off = (i - 3) * .0066
        # viewer in front looks along -Y, so reading direction is -X
        def fr2(p, h, off=off):
            p = np.asarray(p)
            uv = np.c_[cu - sg * (p[:, 0] + off), p[:, 1] + cv]
            q = S.P(uv, depth(uv) - .0006)
            q[:, 1] += h
            return q
        g.extrude(m, o_, h_, fr2, .0008, bevel=.00008, seg=2, bseg=1)
    add("Script", m, M["print"])

    # Beam used only when head > 0
    L = bpy.data.lights.new(f"{pre}Beam_{side}", "SPOT")
    L.spot_size, L.spot_blend, L.shadow_soft_size, L.energy = math.radians(84), .6, .03, 0.0
    L.color = (.93, .965, 1.0)
    ob = bpy.data.objects.new(L.name, L)
    sx = -1 if mir else 1
    ob.location = (sx * (S.x0 + C[0]), float(S.y([C])[0]) + .06, S.z0 + C[1])
    ob.rotation_euler = Vector((sx * .035, 1, -.075)).to_track_quat("-Z", "Y").to_euler()
    lm.beam_pattern(L, math.degrees(math.atan(-.075)), float(bpy.context.scene.get("P992_lamp_gain", 1.0)))
    ob.visible_camera = False                               # only its light; the lamp's look is the modelled optics
    ctx.collection.objects.link(ob)
    ob.parent = ctx.root
    out[ob.name] = ob


# --- light bar and side clusters -----------------------------------------------------------------------------------------

class Bar:
    """Curved strip coordinates: R(x, z, d) = point at lateral x, height z, depth d behind the outer lens."""

    def __init__(self, outline=None):
        P = np.array(PLAN, float)
        top, bot = np.array(Z_TOP, float), np.array(Z_BOT, float)
        self.slope = .45
        self.tip = X_TIP
        if outline is not None and len(outline) >= 12:
            q = np.asarray(outline, float)
            q[:, 0] = abs(q[:, 0])
            tip = int(np.argmax(q[:, 0]))
            q = np.roll(q, -tip, 0)
            c = int(np.argmin(q[:, 0]))
            a, b = q[:c + 1][::-1], q[c:]
            if a[:, 2].mean() < b[:, 2].mean():
                a, b = b, a
            f = lambda s: s[np.argsort(s[:, 0], kind="stable")]
            a, b = f(np.vstack([a, q[:1]])), f(np.vstack([b, q[:1]]))
            top, bot = a[:, [0, 2]], b[:, [0, 2]]
            xs = np.linspace(0, q[0, 0], 60)
            yt, yb = np.interp(xs, a[:, 0], a[:, 1]), np.interp(xs, b[:, 0], b[:, 1])
            zt, zb = np.interp(xs, *top.T), np.interp(xs, *bot.T)
            w = np.clip((zt - .74) / np.maximum(zt - zb, 1e-4), 0, 1)
            P = np.c_[xs, yt + (yb - yt) * w]
            self.slope = float(np.median(((yt - yb) / np.maximum(zt - zb, .01))[:40]))
            self.tip = q[0, 0] - .001
        X = np.linspace(0, P[-1, 0], 400)
        Q = np.vstack([P[::-1] * (-1, 1), P[P[:, 0] > 0]])
        k = g.smooth_path(Q, 900)
        for _ in range(160):  # fair the plan curve so lens reflections stay unbroken (shift < 0.4 mm)
            k[1:-1] = .5 * k[1:-1] + .25 * (k[:-2] + k[2:])
        self.yf = lambda x: np.interp(x, k[:, 0], k[:, 1])
        self.top = lambda x: np.interp(np.abs(x), *top.T)
        self.bot = lambda x: np.interp(np.abs(x), *bot.T)
        # LED line centre solved from direct_back; follows the lid edge more gently outboard
        self.line = lambda x: self.top(x) - .0148
        o_t, o_b = np.array(Z_TOP, float), np.array(Z_BOT, float)
        self.old = lambda x: (np.interp(np.clip(x, .48, .82), *o_b.T), np.interp(np.clip(x, .48, .82), *o_t.T))

    def adapt(self, pts):
        """Cluster guides are drawn for the nominal opening (x .459-.827); carry them over to the body's opening."""
        P = np.array(pts, float)
        x = P[:, 0].copy()
        P[:, 0] = .486 + (x - .459) * (self.tip - .486) / (X_TIP - .459)
        lo, hi = self.old(x)
        a, b = self.bot(np.maximum(P[:, 0], .507)), self.top(P[:, 0])
        P[:, 1] = a + (P[:, 1] - lo) / (hi - lo) * (b - a)
        return P

    def n(self, x):
        x = np.asarray(x, float)
        e = 2e-3
        s = (self.yf(x + e) - self.yf(x - e)) / (2 * e)
        v = np.stack([s, -np.ones_like(s), 0 * s], -1)
        return v / np.linalg.norm(v, axis=-1, keepdims=True)

    def R(self, x, z, d):
        x, z, d = np.broadcast_arrays(np.asarray(x, float), z, d)
        p = np.stack([x, self.yf(x), z], -1)
        return p + self.n(x) * (self.slope * (.740 - z) - d)[..., None]


def _slab(m, B, xs, z0, z1, d0, thick, mat=0, edge=.0014, nz=12):
    """Closed curved lens solid between z0(x) and z1(x) with rolled edges."""
    xs = np.asarray(xs, float)
    z0, z1 = np.broadcast_to(z0, xs.shape), np.broadcast_to(z1, xs.shape)
    e = np.minimum(edge, (z1 - z0) * .3)
    f = np.linspace(0, 1, nz)
    A = []
    for a in np.linspace(0, math.pi / 2, 5):
        A.append((z0 + e * (1 - math.cos(math.pi / 2 - a)) * 0 + e * (1 - math.sin(a)) * 1, d0 + e * (1 - math.cos(a)), a))
    # lower roll (back to front), face, upper roll, back face
    ring = []
    for a in np.linspace(math.pi / 2, 0, 5):
        ring.append((z0 + e * (1 - math.sin(a)), d0 + e * (1 - math.cos(a))))
    ring += [(z0 + e + (z1 - z0 - 2 * e) * k, d0 + 0 * e) for k in f[1:-1]]
    for a in np.linspace(0, math.pi / 2, 5):
        ring.append((z1 - e * (1 - math.sin(a)), d0 + e * (1 - math.cos(a))))
    ring += [(z1, d0 + thick + 0 * e), (z0, d0 + thick + 0 * e)]
    P = np.stack([B.R(xs, z, d) for z, d in ring], 1)
    m.grid(P, mat, cv=True)
    m.cap(P[0], mat)
    m.cap(P[-1], mat, True)


def build_bar(ctx, B, M, out):
    def add(name, mesh, mats, **k):
        ob = mesh.build(ctx, "P992_Lights_" + name, mats, **k)
        out[ob.name] = ob
        return ob

    tip = B.tip
    xh = np.unique(np.r_[np.linspace(0, .42, 50), np.linspace(.42, .475, 34), np.linspace(.475, tip, 90)])
    xf = np.r_[-xh[::-1][:-1], xh]

    # Housing: recess walls, light-guide shelf, then lower fascia (centre) or cluster floor (sides)
    zt, zb = B.top(xf), B.bot(xf)
    side = g.smoothstep(.429, .433, abs(xf))
    h = zt - zb
    shelf = np.minimum(B.line(xf) - .0108, zb + h * .70)
    pinch = g.smoothstep(tip + .004, tip - .06, abs(xf))
    D = lambda c, s: (c * (1 - side) + s * side) * np.maximum(pinch, .12)
    rows = [(zt + .006, D(.004, .006)), (zt + .0004, D(.0006, .001)), (zt - .0004, D(.0012, .002)), (zt - .0012, D(.034, .040)),
            (shelf + .0010, D(.034, .040)), (shelf, D(.033, .038)), (shelf - .0002, D(.0062, .026)), (shelf - .0016, D(.0046, .024)),
            (shelf * .5 + zb * .5 + .001, D(.0052, .030)), (shelf * .5 + zb * .5, D(.0066, .031)),
            (zb + .0016, D(.0050, .040)), (zb + .0005, D(.0052, .003)), (zb - .0004, D(.006, .0014)), (zb - .006, D(.010, .006))]
    P = np.stack([B.R(xf, z, d) for z, d in rows], 1)
    m = g.Mesh()
    m.grid(P)
    add("BarHousing", m, M["gloss"], smooth=32)

    # Continuous LED light guide: two diffusing bands with a fine groove, tapering at both ends
    xe = min(.734, tip - .082)
    xs = np.linspace(-xe, xe, 420)
    zc = B.line(xs)
    path = B.R(xs, zc, .0125)
    fade = np.clip((xe - abs(xs)) / .035, 0, 1)
    sc = .42 + .58 * np.sin(fade * math.pi / 2)
    hw = .0053
    sec = [(-hw, -.0080), (hw, -.0080), (hw, .0012), (hw - .0005, .0026), (hw - .0016, .0034), (.0014, .0040), (.0004, .0036),
           (.0002, .0014), (-.0006, .0014), (-.0008, .0036), (-.0016, .0040), (-hw + .0016, .0034), (-hw + .0005, .0026), (-hw, .0012)]
    mats = [1, 1, 0, 0, 0, 0, 1, 1, 1, 0, 0, 0, 0, 1]
    m = g.Mesh()
    g.tube(m, path, B.n(xs), sec, sc, mat=1, mats=mats)
    ob = add("LineLED", m, [M["line"], M["line_dark"], M["line_out"]], smooth=60)
    for q in ob.data.polygons:      # the ends shine through the smoked cluster covers and are driven harder to match
        if q.material_index == 0 and abs(q.center.x) > X_JOINT:
            q.material_index = 2

    # Red scatter tray behind the guide: the glow the real lens block spreads across its recess
    m = g.Mesh()
    P = np.stack([B.R(xs, zc + h * (.35 + .65 * np.sin(fade * math.pi / 2)), d) for h, d in
                  ((-.0068, .019), (-.0060, .0225), (-.003, .0245), (.003, .0245), (.0060, .0225), (.0068, .019))], 1)
    m.grid(P)
    add("LineGlow", m, M["glow"], smooth=70)

    # Third function: narrow ribbed brake segments directly below the line, flanking centre
    m = g.Mesh()
    xs = np.linspace(-xe + .01, xe - .01, 360)
    zz = B.line(xs) - .0082
    g.tube(m, B.R(xs, zz, .0150), B.n(xs), g.rrect(.0030, .006, .0010, 3))
    add("LineBrake", m, M["brake_line"], smooth=50)

    # Outer lenses: centre strip and the two clusters, split at the real joint
    m = g.Mesh()
    xs = np.linspace(-X_JOINT + .0015, X_JOINT - .0015, 180)
    _slab(m, B, xs, np.maximum(B.line(xs) - .0112, B.bot(xs) + .010), B.top(xs) - .0022, .0006, .0028)
    add("LensCentre", m, M["lens"], smooth=60)
    for s, tag in ((1, "R"), (-1, "L")):
        m = g.Mesh()
        xs = np.unique(np.r_[np.linspace(X_JOINT, .475, 40), np.linspace(.475, tip - .0035, 110)])
        z0, z1 = B.bot(xs) + .0020, B.top(xs) - .0022
        _slab(m, B, xs, z0, np.maximum(z1, z0 + .0006), .0004, .0030)
        add("LensCluster_" + tag, m, M["lens_tail"], mirror=s < 0, smooth=60)
        build_cluster(ctx, B, M, tag, s, add)

    # PORSCHE wordmark: deep satin graphite extrusions standing off the fascia
    m = g.Mesh()
    pitch, zl = .0808, .7513
    for i, ch in enumerate("PORSCHE"):
        xc = (i - 3) * pitch - .0004
        c = B.R(xc, zl, 0.0)
        n = Vector(B.n(xc))
        ex = Vector((-n.y, n.x, 0)).normalized()
        ez = Vector((0, 0, 1))
        o_, h_ = g.letter(ch, .001)
        fr = lambda p, h, c=c, n=n, ex=ex: np.asarray(c) + np.outer(np.asarray(p)[:, 0], ex) + np.outer(np.asarray(p)[:, 1], ez) \
            + np.outer(np.broadcast_to(h + .0135, len(p)), n)
        g.extrude(m, o_, h_, fr, .021, bevel=.0013, seg=5, bseg=4)
    add("Wordmark", m, M["script"], smooth=38, weighted=True)


def build_cluster(ctx, B, M, tag, s, add):
    """Dark side cluster: nested clear light guides sweeping from the tail tip into the lower arm."""
    mir = s < 0

    def guide(pts, n=70, clear=.0098):
        P = g.smooth_path(B.adapt(pts), n)
        # stay clear of the opening edge, whatever outline the body publishes
        k = np.log1p(np.exp(np.clip((B.bot(P[:, 0]) + clear - P[:, 1]) / .0015, -40, 40))) * .0015
        P[:, 1] += k * (P[:, 0] < .72)
        return B.R(P[:, 0], P[:, 1], P[:, 2]), B.n(P[:, 0])

    arm = [(.459, .6875, .012), (.52, .6868, .012), (.60, .6866, .012), (.68, .6872, .012), (.724, .6882, .012), (.749, .6935, .012),
           (.762, .7045, .012), (.769, .7190, .012), (.7725, .7330, .012), (.7745, .7400, .012)]
    m = g.Mesh()
    p, n = guide(arm, 130)
    g.tube(m, p, n, g.rrect(.0112, .0085, .0034, 6))
    add("ClusterBrake_" + tag, m, M["brake"], mirror=mir, smooth=50)
    # reflector tray behind the arm
    m = g.Mesh()
    p, n = guide([(x, z, .0205) for x, z, _ in arm], 90)
    g.tube(m, p, n, [(-.0078, .004), (-.0064, .0004), (-.0056, 0), (.0056, 0), (.0064, .0004), (.0078, .004), (.0078, -.002), (-.0078, -.002)])
    add("ClusterTray_" + tag, m, M["reflector_dark"], mirror=mir, smooth=35)

    m = g.Mesh()
    p, n = guide([(.462, .7065, .0165), (.54, .7068, .0165), (.62, .7076, .0165), (.69, .7092, .0165), (.722, .7125, .0165)], 80, clear=.0245)
    g.tube(m, p, n, g.rrect(.0078, .0075, .0022, 5))
    add("ClusterIndicator_" + tag, m, M["ind_r" if s > 0 else "ind_l"], mirror=mir, smooth=50)

    # Outer blades: parallel offsets of the arm's sweep, so they nest without crossing
    m = g.Mesh()
    q0 = g.smooth_path(B.adapt(arm), 160)
    t = np.gradient(q0[:, :2], axis=0)
    t /= np.linalg.norm(t, axis=1)[:, None]
    for k in range(5):
        q = q0.copy()
        q[:, :2] += np.c_[t[:, 1], -t[:, 0]] * (.0098 + .0056 * k)
        q[:, 2] = .011 - .0006 * k
        q = q[(q[:, 0] > .735) & (q[:, 0] < B.tip - .006) & (q[:, 1] < B.top(q[:, 0]) - .0045) & (q[:, 1] > B.bot(q[:, 0]) + .0035)]
        if len(q) < 8:
            continue
        g.tube(m, B.R(q[:, 0], q[:, 1], q[:, 2]), B.n(q[:, 0]), g.rrect(.0026, .0085, .0009, 3))
    add("ClusterBlades_" + tag, m, M["blade_r" if s > 0 else "blade_l"], mirror=mir, smooth=50)

    # Clear end piece of the light line
    m = g.Mesh()
    xe = min(.734, B.tip - .082)
    x = np.linspace(xe + .0008, xe + .020, 24)
    z = B.line(x)
    sc = np.interp(x, [x[0], x[-1]], [.42, .25])
    g.tube(m, B.R(x, z, .0125), B.n(x), g.rrect(.0106, .010, .003, 4), sc)
    add("LineEnd_" + tag, m, M["optic"], mirror=mir, smooth=50)


# --- lower lamps ----------------------------------------------------------------------------------------------------------

def _ruled(outline, default, n=60):
    """Lower/upper edge curves for a slender lamp, from an outline loop or the defaults."""
    if outline is None or len(outline) < 6:
        lo, hi = default
        return g.smooth_path(np.array(lo), n), g.smooth_path(np.array(hi), n)
    q = np.asarray(outline, float).copy()
    q[:, 0] = abs(q[:, 0])
    c = np.r_[q, q[:1]]
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))]
    u = np.linspace(0, s[-1], 400)
    q = np.stack([np.interp(u, s, c[:, k]) for k in range(3)], 1)[:-1]
    xs = np.linspace(q[:, 0].min() + .004, q[:, 0].max() - .004, n)
    lo, hi = [], []
    for x in xs:
        i = np.where((q[:, 0] - x) * (np.roll(q[:, 0], -1) - x) <= 0)[0]
        pts = q[i]
        lo.append(pts[np.argmin(pts[:, 2])])
        hi.append(pts[np.argmax(pts[:, 2])])
    return np.array(lo), np.array(hi)


def _patch(lo, hi, nv):
    f = np.linspace(0, 1, nv)[None, :, None]
    return lo[:, None] * (1 - f) + hi[:, None] * f


def _normals(P, out):
    n = np.cross(np.gradient(P, axis=0), np.gradient(P, axis=1))
    n /= np.linalg.norm(n, axis=-1, keepdims=True) + 1e-12
    s = np.sign(np.sum(n * out, -1, keepdims=True))
    return n * np.where(s == 0, 1, s)


def _lens_slab(m, P, N, thick, crown=0.0, mat=0):
    """Closed lens over patch P with rounded rim and optional crown."""
    nu, nv = P.shape[:2]
    u, v = np.linspace(-1, 1, nu)[:, None], np.linspace(-1, 1, nv)[None]
    dome = (1 - u ** 8) * (1 - v ** 4)
    F = P + N * ((crown + .0012) * dome - .0012)[..., None]
    K = P - N * thick
    m.grid(F, mat)
    m.grid(K, mat, flip=True)
    for a, b in ((F[0], K[0]), (F[-1], K[-1]), (F[:, 0], K[:, 0]), (F[:, -1], K[:, -1])):
        m.grid(np.array([a, b]), mat)


# Triangulated from direct_back + direct_side + 3-4tel_Heck, and direkte_front + direct_side
FOG_DEFAULT = (
    [(.770, -.711, .3985), (.735, -.760, .4000), (.69, -.818, .4035), (.64, -.868, .4080), (.600, -.905, .4130), (.578, -.926, .4165)],
    [(.769, -.713, .4035), (.758, -.733, .4285), (.7316, -.7733, .4365), (.69, -.822, .4400), (.64, -.872, .4445), (.60, -.909, .4480),
     (.562, -.9305, .4498)])
FLB_DEFAULT = (
    [(.710, 3.2700, .3850), (.66, 3.309, .3840), (.61, 3.345, .3825), (.56, 3.374, .3800), (.516, 3.396, .3775)],
    [(.696, 3.278, .4060), (.65, 3.316, .4080), (.60, 3.349, .4045), (.56, 3.374, .4025), (.530, 3.390, .3995)])


def _seat(P, N, name="P992_Aero_RearValance", proud=.0050):
    """Seat the lamp in the pocket of the valance: a smooth shift along the normal, `proud` above the pocket floor."""
    ob = bpy.data.objects.get(name)
    if ob is None:
        return P
    T = BVHTree.FromPolygons([v.co for v in ob.data.vertices], [tuple(p.vertices) for p in ob.data.polygons])
    U, D = [], []
    for i in range(4, len(P) - 3, 4):
        for j in range(3, 10, 2):
            h = T.ray_cast(Vector(P[i, j] + N[i, j] * .08), Vector(-N[i, j]), .16)
            if h[0] is not None:
                U.append(i / (len(P) - 1))
                D.append(.08 - h[3])
    if len(D) < 8:
        return P
    k = np.polyfit(U, np.clip(D, np.median(D) - .010, np.median(D) + .010), 1)
    return P + N * (np.polyval(k, np.linspace(0, 1, len(P)))[:, None, None] + proud)


def build_fog(ctx, outline, M, side, add):
    lo, hi = _ruled(outline, FOG_DEFAULT)
    P = _patch(lo, hi, 13)
    N = _normals(P, np.array([.35, -1, .05]))
    P = _seat(P, N)
    mir = side == "L"
    m = g.Mesh()
    _lens_slab(m, P + N * .0004, N, .0030, .0012)
    add("ReflectorLens_" + side, m, M["red_lens"], mirror=mir, smooth=60)
    # Retro-reflective prism field: real cube-corner style pyramids, 3 mm pitch
    m = g.Mesh()
    L = np.linalg.norm(np.diff((lo + hi) / 2, axis=0), axis=1).sum()
    nu, nv = int(L / .0030), 13
    ui, vi = np.linspace(0, 59, nu + 1), np.linspace(0, 12, nv + 1)
    def samp(A, a, b):
        a, b = np.clip(a, 0, A.shape[0] - 1.001), np.clip(b, 0, A.shape[1] - 1.001)
        i, j = int(a), int(b)
        x, y = a - i, b - j
        return A[i, j] * (1 - x) * (1 - y) + A[i + 1, j] * x * (1 - y) + A[i, j + 1] * (1 - x) * y + A[i + 1, j + 1] * x * y
    for i in range(nu):
        for j in range(nv):
            sh = .5 * (ui[1] - ui[0]) if j % 2 else 0
            a0, a1 = ui[i] + sh, min(ui[i + 1] + sh, 59)
            q = [samp(P, a, b) - samp(N, a, b) * .0042 for a, b in ((a0, vi[j]), (a1, vi[j]), (a1, vi[j + 1]), (a0, vi[j + 1]))]
            am, bm = (a0 + a1) / 2, (vi[j] + vi[j + 1]) / 2
            apex = samp(P, am, bm) - samp(N, am, bm) * .0064
            m.add(q + [apex], [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)], 0)
    add("ReflectorPrisms_" + side, m, M["prism"], mirror=mir, smooth=1, recalc=False)
    # Inner third is the rear fog lamp guide
    k = P[34:57, 3:10]
    kn = N[34:57, 3:10]
    m = g.Mesh()
    _lens_slab(m, k - kn * .0034, kn, .0006)
    add("RearFog_" + side, m, M["fog"], mirror=mir)
    m = g.Mesh()
    rim = lambda A: np.concatenate([A[:, 0], A[-1, 1:], A[::-1, -1][1:], A[0, ::-1][1:-1]])
    r, rn = rim(P), rim(N)
    cen = P.mean((0, 1))
    grow = r + (r - cen) / np.linalg.norm(r - cen, axis=1)[:, None] * .0008
    m.grid(np.array([grow - rn * .0008, r - rn * .0014, r - rn * .012]), cv=True)
    m.add((P - N * .012).reshape(-1, 3), [(i * 13 + j, (i + 1) * 13 + j, (i + 1) * 13 + j + 1, i * 13 + j + 1) for i in range(59) for j in range(12)])
    add("ReflectorTub_" + side, m, M["matte"], mirror=mir)


def build_front_lower(ctx, outline, M, side, add):
    lo, hi = _ruled(outline, FLB_DEFAULT, 70)
    P = _patch(lo, hi, 11)
    N = _normals(P, np.array([.4, 1, .1]))
    mir = side == "L"
    ch = "r" if side == "R" else "l"
    m = g.Mesh()
    _lens_slab(m, P, N, .0026, .0035)
    add("FrontBarLens_" + side, m, M["lens_smoke"], mirror=mir, smooth=60)
    mid = (lo + hi) / 2
    hgt = np.linalg.norm(hi - lo, axis=1)
    nm = N[:, 5]
    up = (hi - lo) / hgt[:, None]
    m = g.Mesh()
    s = slice(4, 64)
    g.tube(m, (mid + up * hgt[:, None] * .20 - nm * .009)[s], nm[s], g.rrect(.0042, .0060, .0014, 4))
    add("FrontBarDRL_" + side, m, M["front_bar"], mirror=mir)
    m = g.Mesh()
    g.tube(m, (mid - up * hgt[:, None] * .16 - nm * .010)[s], nm[s], g.rrect(.0058, .0060, .0014, 4))
    add("FrontIndicator_" + side, m, M["ind_" + ch], mirror=mir)
    m = g.Mesh()
    a, b = lo - up * .0014, hi + up * .0014
    prof = [(a, .0006), (lo + up * .0003, .0012), (lo + up * .0006, .020), (hi - up * .0006, .020), (hi - up * .0003, .0012), (b, .0006)]
    G = np.stack([q - nm * d for q, d in prof], 1)
    m.grid(G)
    m.cap(G[0])
    m.cap(G[-1])
    add("FrontBarTub_" + side, m, M["gloss"], mirror=mir, smooth=30)


# Engine-lid lamp: housing, reflector and ribbed lens belong to the details part; these LED guides sit between them.
LID = (-.00129, -.14861, .16545, 1.09658)   # height of the cover under the lamp against y


def build_high_stop(ctx, I, M, add):
    """Twin rib guides under each clear bulge of the grille lamp, lit over the clear upper two thirds."""
    z = np.poly1d(LID)
    y = np.linspace(-.4050, -.5650, 40)
    n = np.c_[0 * y, -np.polyder(z)(y), 1 + 0 * y]
    n /= np.linalg.norm(n, axis=1)[:, None]
    m = g.Mesh()
    for s in (-1, 1):
        for dx in (-.0052, .0052):
            p = np.c_[np.full(40, s * .0252 + dx), y, z(y)] + n * .0075
            g.tube(m, p, n, g.rrect(.0052, .0042, .0014, 4))
    add("HighStopLED", m, M["high_stop"], smooth=50)


def build_plate(ctx, spec, M, add):
    c = np.array(spec.get("center", (0, -1.010, .5405)), float)
    for s, tag in ((1, "R"), (-1, "L")):
        A = lambda p, h: np.c_[s * .118 + np.asarray(p)[:, 0], c[1] + np.asarray(p)[:, 1], np.full(len(p), c[2]) - h]
        r = lambda w, d, q: [(-w, -d, q), (w, -d, q), (w, d, q), (-w, d, q)]
        for name, w, d, q, h0, dep, mt in (("PlateLens_", .0165, .0058, .0024, .002, .0024, "lens"),
                                           ("PlateLED_", .0125, .0032, .0010, -.0015, .0015, "plate"),
                                           ("PlateFrame_", .0195, .0084, .0040, .0008, .009, "matte")):
            m = g.Mesh()
            g.extrude(m, r(w, d, q), [r(.0170, .0063, .0028)] if mt == "matte" else [], lambda p, h: A(p, h + h0), dep, bevel=.0005,
                      back=mt != "matte")
            add(name + tag, m, M[mt], smooth=40, weighted=mt == "matte")


# --- assembly ---------------------------------------------------------------------------------------------------------------

def _pick(I, *names):
    for n in names:
        v = I.get(n)
        if v:
            return v.get("points", v.get("outline")) if isinstance(v, dict) and ("points" in v or "outline" in v) else v
    return None


def build(ctx):
    I = interface()
    M = lm.build_materials(ctx)
    out = {}

    def add(name, mesh, mats, **k):
        ob = mesh.build(ctx, "P992_Lights_" + name, mats, **k)
        out[ob.name] = ob
        return ob

    cur = {} if OWN_OPENINGS else body_curves()
    if OWN_OPENINGS or not ("lamp" in cur or "headlamp_outline_R" in I):
        with open(os.path.join(os.path.dirname(IFACE), "lights_openings.json")) as f:
            q = json.load(f)
        cur = {"lamp": q["headlamp_outline_R"], "tailtop": q["tail_top_R"], "tailbot": q["tail_bottom_R"]}
    tail = None
    if "tailtop" in cur and "tailbot" in cur:
        side = [np.array([p for p in cur[k] if p[0] >= -1e-6], float) for k in ("tailtop", "tailbot")]
        side = [c if c[0, 0] < c[-1, 0] else c[::-1] for c in side]
        tail = np.vstack([side[0], side[1][::-1]])
    S = HeadSurface(cur.get("lamp") or _pick(I, "headlamp_outline_R", "headlamp"))
    B = Bar(tail if tail is not None else _pick(I, "taillight_outline_R", "taillight"))
    for side in "RL":
        build_headlamp(ctx, S, side, M, out)
        build_fog(ctx, _pick(I, "rear_reflector_outline_R"), M, side, add)
        build_front_lower(ctx, _pick(I, "front_lower_lamp_outline_R"), M, side, add)
    build_bar(ctx, B, M, out)
    build_high_stop(ctx, I, M, add)
    spec = dict(I.get("plate_lamp") or {})
    if "center" not in spec and "plate_recess" in I:
        q = I["plate_recess"]
        spec["center"] = (0, q["plate_center"][1] - .012, q["z_top"] - .0045)
    build_plate(ctx, spec, M, add)
    set_state(running=1, brake=0, high_stop=0, indicator_l=0, indicator_r=0, plate=1, head=0)
    return out


def set_state(running=None, brake=None, high_stop=None, indicator_l=None, indicator_r=None, plate=None, head=None, frame=None):
    """Set lamp channels independently (0-1). None leaves a channel unchanged."""
    lm.set_levels(dict(running=running, brake=brake, high_stop=high_stop, indicator_l=indicator_l, indicator_r=indicator_r,
                       plate=plate, head=head), frame)
