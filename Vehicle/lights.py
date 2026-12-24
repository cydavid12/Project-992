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
X_JOINT, X_TIP = .432, .827


def interface():
    try:
        with open(IFACE) as f:
            return json.load(f)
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
        self.th = th
        self.bulge = HEAD["bulge"]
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
        res = np.interp(np.arctan2(uv[:, 1], uv[:, 0]), self.th, self.res, period=2 * math.pi)
        return self.y0 + self.sx * uv[:, 0] + self.sz * uv[:, 1] + res * r ** 2 + self.bulge * (1 - r ** 2)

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
_m = lambda *c: [(x / 1000, y / 1000, r / 1000) for x, y, r in c]
MODULES = {
    "DRL_UO": _m((33, 21, 2.5), (47, 13, 3), (64, 17, 3), (61, 47, 5), (52, 45, 5)),
    "DRL_LO": _m((33, -20, 2.5), (47, -13, 3), (65, -13, 3), (62, -36, 5), (50, -38, 5)),
    "TOP": _m((-23, 36, 4), (23, 36, 4), (35, 56, 5), (32, 61, 3), (-32, 61, 3), (-35, 56, 5)),
    "LOW": _m((-29, -53, 5), (29, -53, 5), (20, -38, 4), (-20, -38, 4)),
    "PROJ": _m((-37, -29, 17), (37, -29, 17), (37, 30, 17), (-37, 30, 17)),
}
for _k in ("UO", "LO"):
    MODULES["DRL_" + _k[0] + "I"] = [(-x, y, r) for x, y, r in MODULES["DRL_" + _k]][::-1]


def build_headlamp(ctx, S, side, M, out):
    mir = side == "L"
    pre = "P992_Lights_Head"
    kx, kz = S.a / .124, S.b / .115
    C = np.array([PROJ_C[0], PROJ_C[1]]) * (kx, kz)

    def corners(name):
        return [(x * kx + C[0], y * kz + C[1], r) for x, y, r in MODULES[name]]

    def depth(uv):
        """Bezel depth behind the lens: bowl walls at the rim, upright module plane, ribbed floor running forward."""
        uv = np.asarray(uv, float)
        u, v = uv[:, 0] / kx, uv[:, 1] / kz
        main = 0.070 - 0.55 * v - 0.26 * u
        main = 0.017 + np.logaddexp(0, (main - 0.017) / 0.008) * 0.008
        floor = 0.022 + 0.0 * v
        t = g.smoothstep(-0.046, -0.104, v)
        d = main * (1 - t) + floor * t
        w = g.smoothstep(0.885, 0.80, S.rho(uv))
        return 0.0115 + (d - 0.0115) * w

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

    # Printed black frit on the inside of the lens, then the stepped trim ring
    m = g.Mesh()
    ring = lambda k, d: S.Pn(S.loop(k), d)
    m.grid(np.array([ring(k, .0034) for k in np.linspace(.992, .915, 5)]), 0, cv=True)
    prof = [(.915, .0034, 0), (.913, .0062, 0), (.903, .0066, 0), (.901, .0082, 0), (.893, .0086, 0), (.890, .0082, 1),
            (.8855, .0078, 1), (.882, .0084, 1), (.880, .0105, 1)]
    for (k0, d0, _), (k1, d1, mt) in zip(prof, prof[1:]):
        m.grid(np.array([ring(k0, d0), ring(k1, d1)]), mt, cv=True)
    add("Trim", m, [M["gloss"], M["trim"]], smooth=30)

    # Housing back shell, closes the opening behind the lens
    m = g.Mesh()
    m.grid(np.array([S.P(S.loop(k), d) for k, d in ((.996, .004), (.985, .05), (.95, .13), (.80, .17), (.4, .185), (.02, .19))]), cv=True)
    add("Housing", m, M["matte"], recalc=False)

    # Bezel with real module openings and rounded, walled edges
    outer = S.loop(.888, 144)
    names = list(MODULES)
    f = .0011
    holes = [g.fillet(corners(n), f, 6) for n in names]
    V, F = g.triangulate(outer, holes, .0032)
    m = g.Mesh()
    m.add(S.P(V, depth(V)), F, 0)
    for n in names:
        cs = corners(n)
        rings = [(f * (1 - math.sin(a)), f * (1 - math.cos(a))) for a in np.linspace(0, math.pi / 2, 5)]
        wall = [(-.0012, .012), (-.0022, .022)] if n != "PROJ" else [(0, .014), (0, .034)]
        G = []
        base = S.P(g.fillet(cs, f, 6), depth(g.fillet(cs, f, 6)))[:, 1]
        for off, dd in rings + wall:
            L = g.fillet(cs, off, 6)
            p = S.P(L)
            p[:, 1] = base - dd
            G.append(p)
        k = len(rings)
        m.grid(np.array(G[:k]), 0, cv=True, flip=True)
        m.grid(np.array(G[k - 1:]), 1 if n != "PROJ" else 0, cv=True, flip=True)
    add("Bezel", m, [M["bezel"], M["reflector"]], smooth=42)

    # Module interiors sit on planes that follow the bezel lean at each opening
    def plane(name, dd):
        c = np.array([(p[0], p[1]) for p in corners(name)])
        y = S.P(c)[:, 1] - depth(c)
        co = np.linalg.lstsq(np.c_[c, np.ones(len(c))], y, rcond=None)[0]
        return lambda uv, h=0.0: np.c_[S.x0 + np.asarray(uv)[:, 0], np.asarray(uv) @ co[:2] + co[2] - dd + h, S.z0 + np.asarray(uv)[:, 1]]

    m, glass = g.Mesh(), g.Mesh()
    for n in names:
        if not n.startswith("DRL"):
            continue
        cs = corners(n)
        fr = plane(n, .0105)
        cen = np.mean([(p[0], p[1]) for p in cs], 0)
        L = lambda off, k=1.0: cen + (g.fillet(cs, off, 6) - cen) * k
        # faceted light guide: bright core, sloped dimmer flanks
        m.grid(np.array([fr(L(-.0012), -.004), fr(L(-.0030), .000), fr(L(-.0030, .80), .0012)]), 1, cv=True, flip=True)
        VV, FF = g.triangulate(L(-.0030, .80), (), .004)
        m.add(fr(VV, .0012), FF, 0)
        # clear cover block, real 2.4 mm thickness
        g.extrude(glass, [(x, y, r) for x, y, r in [(cen[0] + (p[0] - cen[0]) * .955, cen[1] + (p[1] - cen[1]) * .955, p[2]) for p in cs]], [],
                  lambda p, h: fr(p, h + .0068), .0024, bevel=.0005, back=True)
    add("DRL", m, [M["drl"], M["drl_edge"]], smooth=30)

    # Upper and lower auxiliary modules: faceted reflector behind a clear cover, dark when unlit
    m = g.Mesh()
    for n, nf in (("TOP", 7), ("LOW", 6)):
        cs, fr = corners(n), plane(n, 0.0)
        c = np.array([(p[0], p[1]) for p in cs])
        lo, hi = c.min(0), c.max(0)
        xs = np.linspace(lo[0], hi[0], nf + 1)
        for i in range(nf):
            u = np.linspace(xs[i], xs[i + 1], 9)
            w = np.linspace(lo[1], hi[1], 13)
            s, q = np.linspace(-1, 1, 9), np.linspace(-1, 1, 13)
            gridp = []
            for a, sa in zip(u, s):
                gridp.append(fr(np.c_[np.full(13, a), w], 0) - np.c_[0 * w, .019 - .006 * sa * sa - .009 * q * q, 0 * w])
            m.grid(np.array(gridp), 0)
        g.extrude(glass, [(p[0] * .975 + c[:, 0].mean() * .025, p[1] * .96 + c[:, 1].mean() * .04, p[2]) for p in cs], [],
                  lambda p, h: fr(p, h - .0022), .0026, bevel=.0006, back=True)
        # chip carrier with a horizontal cut-off bar
        z = lo[1] + (hi[1] - lo[1]) * .30
        bar = [(c[:, 0].mean() - .015, z - .0016, .0008), (c[:, 0].mean() + .015, z - .0016, .0008),
               (c[:, 0].mean() + .015, z + .0016, .0008), (c[:, 0].mean() - .015, z + .0016, .0008)]
        g.extrude(m, bar, [], lambda p, h: fr(p, h - .010), .004, bevel=.0004, mat=1)
    add("AuxReflector", m, [M["reflector"], M["trim"]], smooth=25)
    add("Covers", glass, M["optic"], smooth=40, weighted=True)

    # Projector: barrel, retaining ring, thick aspheric lens, reflector bowl and LED chips
    pc = corners("PROJ")
    fy = float((S.P([C])[:, 1] - depth([C]))[0])
    fr = lambda p, h=0.0: np.c_[S.x0 + np.asarray(p)[:, 0], np.full(len(p), fy) + h, S.z0 + np.asarray(p)[:, 1]]
    m = g.Mesh()
    pr = [(-.0016, -.034, 0), (-.0016, .010, 0), (-.0020, .0112, 0), (-.0030, .0116, 0), (-.0040, .0112, 0), (-.0046, .0100, 1),
          (-.0052, .0092, 1), (-.0060, .0090, 1), (-.0066, .0080, 1), (-.0070, .0, 0), (-.0078, -.004, 0), (-.0078, -.010, 0),
          (-.0090, -.0105, 0), (-.0090, -.020, 0), (-.0110, -.036, 0)]
    for (o0, h0, _), (o1, h1, mt) in zip(pr, pr[1:]):
        m.grid(np.array([fr(g.fillet(pc, o0, 10), h0), fr(g.fillet(pc, o1, 10), h1)]), mt, cv=True, flip=True)
    add("Barrel", m, [M["bezel"], M["trim"]], smooth=35)

    m = g.Mesh()
    edge = g.fillet(pc, -.0068, 10)
    ks = np.sin(np.linspace(math.pi / 2, 0.02, 18))
    dome = [fr(C + (edge - C) * k, .0045 + .0135 * (1 - k ** 2) ** .85) for k in ks]
    back = [fr(C + (edge - C) * k, -.0035 - .004 * (1 - k * k)) for k in ks[::-1]]
    m.grid(np.array(dome + back), cv=True)
    m.cap(dome[-1])
    m.cap(back[0], 0, True)
    m.grid(np.array([back[-1], dome[0]]), cv=True)
    add("Projector", m, M["optic"], smooth=50)

    m = g.Mesh()
    bowl = g.fillet(pc, -.0100, 10)
    m.grid(np.array([fr(C + (bowl - C) * k, -.012 - .034 * math.sqrt(max(0, 1 - k ** 2))) for k in np.linspace(1, .05, 12)]), 0, cv=True)
    add("ProjBowl", m, M["reflector"], smooth=60)
    m = g.Mesh()
    for row, zz in enumerate((-.0075, .0045)):
        for i in range(6):
            x = (i - 2.5) * .0058
            q = [(C[0] + x - .0022, C[1] + zz - .0022, .0004), (C[0] + x + .0022, C[1] + zz - .0022, .0004),
                 (C[0] + x + .0022, C[1] + zz + .0022, .0004), (C[0] + x - .0022, C[1] + zz + .0022, .0004)]
            g.extrude(m, q, [], lambda p, h: fr(p, h - .034), .004, bevel=.0003, seg=2, bseg=2)
    add("LowBeam", m, M["low_beam"])

    # Ribbed light curtain on the bezel floor: staggered capsules fanning outward
    m = g.Mesh()
    v_top, v_bot = -.060 * kz, -.0965 * kz
    ncol, nrow = 25, 5
    for i in range(ncol):
        a = (i - (ncol - 1) / 2) / ((ncol - 1) / 2)
        for j in range(nrow):
            f0 = (j + (.5 if i % 2 else 0)) / (nrow + .5)
            f1 = f0 + .66 / (nrow + .5)
            pts = []
            for ff in np.linspace(f0, f1, 7):
                vv = v_top + (v_bot - v_top) * ff - .004 * (1 - a * a)
                pts.append((C[0] * .6 + a * (.040 + .010 * ff) * kx, vv))
            pts = np.array(pts)
            if S.rho(pts).max() > .855:
                continue
            path = S.P(pts, depth(pts) - .0003)
            nn = S.normal(pts)
            ends = np.array([.35, .85, 1, 1, 1, .85, .35])
            sec = [(.00062 * math.cos(w), .00062 * math.sin(w)) for w in np.linspace(0, 2 * math.pi, 7)[:-1]]
            g.tube(m, path, nn, sec, ends)
    add("Curtain", m, M["curtain"], smooth=60)

    # Small wordmark on the inboard housing wall (reads normally on both sides)
    m = g.Mesh()
    sg = -1 if mir else 1
    cu, cv = -.074 * kx, -.012 * kz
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
    L.spot_size, L.spot_blend, L.shadow_soft_size, L.energy = math.radians(62), .75, .03, 0.0
    L.color = (.93, .965, 1.0)
    ob = bpy.data.objects.new(L.name, L)
    sx = -1 if mir else 1
    ob.location = (sx * (S.x0 + C[0]), float(S.y([C])[0]) + .06, S.z0 + C[1])
    ob.rotation_euler = Vector((sx * .035, 1, -.075)).to_track_quat("-Z", "Y").to_euler()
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
        self.yf = lambda x: np.interp(x, k[:, 0], k[:, 1])
        self.top = lambda x: np.interp(np.abs(x), *top.T)
        self.bot = lambda x: np.interp(np.abs(x), *bot.T)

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
    shelf = np.minimum(.7355, zb + h * .62)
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
    xe = min(.716, tip - .11)
    xs = np.linspace(-xe, xe, 420)
    zc = .7472 + (B.top(xs) - B.top(0.0)) * .72
    zc = zc - .0
    path = B.R(xs, zc, .0125)
    fade = np.clip((xe - abs(xs)) / .035, 0, 1)
    sc = .42 + .58 * np.sin(fade * math.pi / 2)
    hw = .0063
    sec = [(-hw, -.0080), (hw, -.0080), (hw, .0012), (hw - .0007, .0026), (hw - .0020, .0034), (.0014, .0040), (.0004, .0036),
           (.0002, .0014), (-.0006, .0014), (-.0008, .0036), (-.0018, .0040), (-hw + .0018, .0034), (-hw + .0006, .0026), (-hw, .0012)]
    mats = [1, 1, 0, 0, 0, 0, 1, 1, 1, 0, 0, 0, 0, 1]
    m = g.Mesh()
    g.tube(m, path, B.n(xs), sec, sc, mat=1, mats=mats)
    add("LineLED", m, [M["line"], M["line_dark"]], smooth=60)

    # Third function: narrow ribbed brake segments directly below the line, flanking centre
    m = g.Mesh()
    xs = np.linspace(-xe + .01, xe - .01, 360)
    zz = .7376 + (B.top(xs) - B.top(0.0)) * .78
    g.tube(m, B.R(xs, zz, .0150), B.n(xs), g.rrect(.0036, .006, .0010, 3))
    add("LineBrake", m, M["brake_line"], smooth=50)

    # Outer lenses: centre strip and the two clusters, split at the real joint
    m = g.Mesh()
    xs = np.linspace(-X_JOINT + .0015, X_JOINT - .0015, 180)
    _slab(m, B, xs, .7350 + 0 * xs, B.top(xs) - .0022, .0006, .0028)
    add("LensCentre", m, M["lens"], smooth=60)
    for s, tag in ((1, "R"), (-1, "L")):
        m = g.Mesh()
        xs = np.unique(np.r_[np.linspace(X_JOINT, .475, 40), np.linspace(.475, tip - .0035, 110)])
        z0, z1 = B.bot(xs) + .0020, B.top(xs) - .0022
        _slab(m, B, xs, z0, np.maximum(z1, z0 + .0006), .0004, .0030)
        add("LensCluster_" + tag, m, M["lens"], mirror=s < 0, smooth=60)
        build_cluster(ctx, B, M, tag, s, add)

    # PORSCHE wordmark: deep satin-black extrusions standing off the fascia
    m = g.Mesh()
    pitch, zl = .0826, .7185
    for i, ch in enumerate("PORSCHE"):
        xc = (i - 3) * pitch - .0004
        c = B.R(xc, zl, 0.0)
        n = Vector(B.n(xc))
        ex = Vector((-n.y, n.x, 0)).normalized()
        ez = Vector((0, 0, 1))
        o_, h_ = g.letter(ch, .001)
        fr = lambda p, h, c=c, n=n, ex=ex: np.asarray(c) + np.outer(np.asarray(p)[:, 0], ex) + np.outer(np.asarray(p)[:, 1], ez) \
            + np.outer(np.broadcast_to(h + .0135, len(p)), n)
        g.extrude(m, o_, h_, fr, .021, bevel=.0007, seg=5, bseg=4)
    add("Wordmark", m, M["script"], smooth=38, weighted=True)


def build_cluster(ctx, B, M, tag, s, add):
    """Dark side cluster: nested clear light guides sweeping from the tail tip into the lower arm."""
    mir = s < 0

    def guide(pts, n=70):
        P = g.smooth_path(np.array(pts, float), n)
        return B.R(P[:, 0], P[:, 1], P[:, 2]), B.n(P[:, 0])

    arm = [(.459, .6875, .012), (.52, .6868, .012), (.60, .6866, .012), (.68, .6872, .012), (.722, .6890, .012), (.744, .6945, .012),
           (.756, .7050, .012), (.762, .7200, .012), (.766, .7360, .012), (.768, .7470, .012)]
    m = g.Mesh()
    p, n = guide(arm, 130)
    g.tube(m, p, n, g.rrect(.0088, .0085, .0024, 5))
    add("ClusterBrake_" + tag, m, M["brake"], mirror=mir, smooth=50)
    # reflector tray behind the arm
    m = g.Mesh()
    p, n = guide([(x, z, .0205) for x, z, _ in arm], 90)
    g.tube(m, p, n, [(-.0066, .004), (-.0050, .0004), (-.0044, 0), (.0044, 0), (.0050, .0004), (.0066, .004), (.0066, -.002), (-.0066, -.002)])
    add("ClusterTray_" + tag, m, M["reflector_dark"], mirror=mir, smooth=35)

    m = g.Mesh()
    p, n = guide([(.462, .7065, .0165), (.54, .7068, .0165), (.62, .7076, .0165), (.69, .7092, .0165), (.722, .7125, .0165)], 80)
    g.tube(m, p, n, g.rrect(.0062, .0075, .0018, 5))
    add("ClusterIndicator_" + tag, m, M["ind_r" if s > 0 else "ind_l"], mirror=mir, smooth=50)

    # Outer nested blades
    m = g.Mesh()
    for k in range(5):
        o = .0088 * (k + 1)
        zlow = .6875 + .0032 * k + .0009 * k * k
        pts = [(.735 + o * .55, zlow, .013), (.756 + o * .8, zlow + .0060, .012), (.7665 + o, zlow + .0185, .011), (.7705 + o, zlow + .031, .010),
               (.7725 + o, zlow + .044, .0095)]
        q = g.smooth_path(np.array(pts), 40)
        q = q[(q[:, 1] < B.top(q[:, 0]) - .006) & (q[:, 1] > B.bot(q[:, 0]) + .0045)]
        if len(q) < 8:
            continue
        g.tube(m, B.R(q[:, 0], q[:, 1], q[:, 2]), B.n(q[:, 0]), g.rrect(.0024, .0085, .0009, 3))
    add("ClusterBlades_" + tag, m, M["blade_r" if s > 0 else "blade_l"], mirror=mir, smooth=50)

    # Clear end piece of the light line
    m = g.Mesh()
    xe = min(.716, B.tip - .11)
    x = np.linspace(xe + .0008, xe + .020, 24)
    z = .7472 + (B.top(x) - B.top(0.0)) * .72
    sc = np.interp(x, [x[0], x[-1]], [.42, .25])
    g.tube(m, B.R(x, z, .0125), B.n(x), g.rrect(.0126, .010, .003, 4), sc)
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


FOG_DEFAULT = (
    [(.748, -.708, .3775), (.735, -.738, .3785), (.705, -.785, .3815), (.665, -.840, .3860), (.62, -.888, .3905), (.578, -.922, .3950)],
    [(.746, -.710, .3830), (.733, -.741, .3965), (.703, -.788, .4120), (.665, -.843, .4215), (.62, -.891, .4280), (.590, -.915, .4310)])
FLB_DEFAULT = (
    [(.706, 3.283, .4180), (.66, 3.317, .4155), (.61, 3.345, .4115), (.56, 3.367, .4070), (.510, 3.385, .4030)],
    [(.706, 3.280, .4365), (.66, 3.314, .4340), (.61, 3.342, .4295), (.56, 3.364, .4245), (.524, 3.379, .4205)])


def build_fog(ctx, outline, M, side, add):
    lo, hi = _ruled(outline, FOG_DEFAULT)
    P = _patch(lo, hi, 13)
    N = _normals(P, np.array([.35, -1, .05]))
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
    grow = r + (r - cen) / np.linalg.norm(r - cen, axis=1)[:, None] * .0016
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


def build_high_stop(ctx, spec, M, add):
    """Twin vertical stop lamp blocks in the engine grille."""
    c = Vector(spec.get("center", (0, -.500, .905)))
    n = Vector(spec.get("normal", (0, -.74, .67))).normalized()
    ex = Vector((1, 0, 0))
    ey = n.cross(ex).normalized()
    if ey.z < 0:
        ey = -ey
    A = lambda p, h: np.asarray(c) + np.outer(np.asarray(p)[:, 0], ex) + np.outer(np.asarray(p)[:, 1], ey) + np.outer(np.broadcast_to(h, len(p)), n)
    lens, led, tub, dark = g.Mesh(), g.Mesh(), g.Mesh(), g.Mesh()
    ys = np.linspace(-.066, .066, 60)
    for s in (-1, 1):
        x0 = s * .0297
        w = .0145
        th = np.linspace(0, math.pi, 21)
        # half-round lobe, end rolled over at the crown
        def lobe(r, inset):
            G = []
            for y in ys:
                e = min(1.0, (.066 - y) / .012)
                q = math.sqrt(max(1 - (1 - e) ** 2, .0025))
                G.append(A(np.c_[x0 + r * np.cos(th), np.full(21, y - inset * (y > 0))], (r * .95 * q - .004 * (1 - q)) * np.sin(th) ** .8 + .001))
            return np.array(G)
        fo, fi = lobe(w, 0), lobe(w - .0024, .0024)
        k = 21
        for G_, mm in ((slice(0, k + 1), dark), (slice(k, 60), lens)):
            mm.grid(fo[G_])
            mm.grid(fi[G_], flip=True)
            for e in (0, -1):
                a, b = fo[G_], fi[G_]
                mm.grid(np.array([a[e], b[e]]))
                mm.grid(np.array([a[:, e], b[:, e]]))
        # LED column with twin rib guides
        for dx in (-.0036, .0036):
            p = A(np.c_[np.full(30, x0 + dx), np.linspace(-.014, .055, 30)], .0035)
            g.tube(led, p, np.tile(n, (30, 1)), g.rrect(.0050, .0050, .0014, 4))
        g.extrude(tub, [(x0 - .0135, -.066, .002), (x0 + .0135, -.066, .002), (x0 + .0135, .060, .008), (x0 - .0135, .060, .008)], [], A, .010, back=True)
    g.extrude(dark, [(-.0145, -.064, .001), (.0145, -.064, .001), (.0145, -.022, .001), (-.0145, -.022, .001)], [], lambda p, h: A(p, h + .003), .006)
    mid = g.Mesh()
    g.extrude(mid, [(-.0145, -.0215, .001), (.0145, -.0215, .001), (.0145, .054, .003), (-.0145, .054, .003)], [], lambda p, h: A(p, h + .0025), .005)
    add("HighStopLens", lens, M["lens"], smooth=50)
    add("HighStopLED", led, M["high_stop"], smooth=50)
    add("HighStopTub", tub, M["reflector_dark"], smooth=35)
    add("HighStopMirror", mid, M["reflector"], smooth=35)
    add("HighStopBase", dark, M["gloss"], smooth=50)


def build_plate(ctx, spec, M, add):
    c = np.array(spec.get("center", (0, -.945, .517)), float)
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

    S = HeadSurface(_pick(I, "headlamp_outline_R", "headlamp"))
    B = Bar(_pick(I, "taillight_outline_R", "taillight"))
    for side in "RL":
        build_headlamp(ctx, S, side, M, out)
        build_fog(ctx, _pick(I, "rear_reflector_outline_R"), M, side, add)
        build_front_lower(ctx, _pick(I, "front_lower_lamp_outline_R"), M, side, add)
    build_bar(ctx, B, M, out)
    build_high_stop(ctx, I.get("high_stop") or {}, M, add)
    build_plate(ctx, I.get("plate_lamp") or {}, M, add)
    set_state(running=1, brake=0, high_stop=0, indicator_l=0, indicator_r=0, plate=1, head=0)
    return out


def set_state(running=None, brake=None, high_stop=None, indicator_l=None, indicator_r=None, plate=None, head=None, frame=None):
    """Set lamp channels independently (0-1). None leaves a channel unchanged."""
    lm.set_levels(dict(running=running, brake=brake, high_stop=high_stop, indicator_l=indicator_l, indicator_r=indicator_r,
                       plate=plate, head=head), frame)
