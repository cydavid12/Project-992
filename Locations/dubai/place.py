"""Everything that stands still in the Dubai lap. Built once around lap 0 and repeated as linked copies."""
import math, os, random, sys
import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
for p in (HERE, ROOT + "/World"):
    if p not in sys.path:
        sys.path.append(p)
import layout as L  # noqa: E402
import buildings as B  # noqa: E402

rail_z = lambda q: L.RAIL_Z + 5.4 * L._bump(np.asarray(q, float) % L.LAP, 130., 560., 150.)   # climbs over the flyover


class Geo:
    """One mesh, many materials. Vertices are world metres of lap 0."""

    def __init__(self):
        self.v, self.f, self.m, self.uv, self.names, self.k = [], [], [], [], [], 0

    def mat(self, n):
        if n not in self.names:
            self.names.append(n)
        return self.names.index(n)

    def grid(self, P, mat, uv=None, flip=False):
        """P (rows, cols, 3). Faces up when rows run along the road and columns to the right."""
        a, b = P.shape[:2]; i = np.arange(a * b).reshape(a, b) + self.k
        q = np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], -1).reshape(-1, 4)
        if flip:
            q = q[:, ::-1]
        uv = np.zeros((a, b, 2)) if uv is None else uv
        self.v.append(P.reshape(-1, 3)); self.f.append(q); self.m.append(np.full(len(q), self.mat(mat))); self.uv.append(uv.reshape(-1, 2)); self.k += a * b

    def sweep(self, q, prof, mat, z=None, closed=True, caps=True):
        """Profile [(u, z)...] (clockwise seen along the road) carried along stations q. z(q) lifts it."""
        prof = list(prof) + [prof[0]] if closed else list(prof)
        lift = np.zeros(len(q)) if z is None else np.asarray(z(q) if callable(z) else z, float) * np.ones(len(q))
        for (u0, z0), (u1, z1) in zip(prof, prof[1:]):
            P = np.stack([L.at(q, u0, z0 + lift), L.at(q, u1, z1 + lift)], 1); w = math.hypot(u1 - u0, z1 - z0)
            self.grid(P, mat, np.stack([np.stack([np.zeros(len(q)), q], -1), np.stack([np.full(len(q), w), q], -1)], 1))
        if closed and caps:
            for e, fl in ((0, False), (-1, True)):
                self.poly([L.at(q[e], u, z + lift[e]) for u, z in prof[:-1]], mat, fl)

    def poly(self, pts, mat, flip=False):
        P = np.array(pts, float).reshape(-1, 3); c = P.mean(0); n = len(P)
        self.v.append(np.vstack([P, c])); i = np.arange(n) + self.k
        f = np.stack([i, np.roll(i, -1), np.full(n, self.k + n), np.full(n, self.k + n)], -1)
        self.f.append(f[:, ::-1] if flip else f); self.m.append(np.full(n, self.mat(mat))); self.uv.append(np.zeros((n + 1, 2))); self.k += n + 1

    def box(self, c, size, mat, yaw=0., taper=1.):
        x, y, z = (s / 2 for s in size); ca, sa = math.cos(yaw), math.sin(yaw)
        P = np.array([(a * x * (taper if h > 0 else 1), b * y * (taper if h > 0 else 1), h * z) for h in (-1, 1) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
        P = P @ np.array([[ca, sa, 0], [-sa, ca, 0], [0, 0, 1]]) + np.asarray(c, float)
        for f in ((3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)):
            self.grid(P[[f[0], f[1], f[3], f[2]]].reshape(2, 2, 3), mat)

    def tube(self, pts, rad, mat, n=14, caps=True):
        """Round bar through points; rad a number or one per point."""
        P = np.asarray(pts, float); r = np.broadcast_to(np.asarray(rad, float), (len(P),)); rows = []
        for i, p in enumerate(P):
            t = P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]; t = t / np.linalg.norm(t)
            a = np.cross(t, (0, 0, 1) if abs(t[2]) < .9 else (0, 1, 0)); a /= np.linalg.norm(a); b = np.cross(t, a)
            th = np.linspace(0, 2 * math.pi, n + 1); rows.append(p + r[i] * (np.cos(th)[:, None] * a + np.sin(th)[:, None] * b))
        self.grid(np.array(rows), mat, flip=False)
        if caps:
            self.poly(rows[0][:-1], mat, True); self.poly(rows[-1][:-1], mat)

    def object(self, name, col, mats, smooth=0.):
        me = bpy.data.meshes.new("DXB_" + name); V = np.concatenate(self.v); F = np.concatenate(self.f)
        me.from_pydata(V.tolist(), [], [tuple(dict.fromkeys(f)) for f in F.tolist()])
        for n in self.names:
            me.materials.append(mats[n])
        me.polygons.foreach_set("material_index", np.concatenate(self.m).astype(np.int32))
        uv = np.concatenate(self.uv); li = np.zeros(len(me.loops), np.int32); me.loops.foreach_get("vertex_index", li)
        me.uv_layers.new(name="UVMap").data.foreach_set("uv", uv[li].astype(np.float32).ravel())
        if smooth:
            me.polygons.foreach_set("use_smooth", [True] * len(me.polygons)); me.set_sharp_from_angle(angle=smooth)
        me.validate(); o = bpy.data.objects.new("DXB_" + name, me); col.objects.link(o)
        return o


PART = [0., L.LAP]                              # stations being built; the arrival clip builds the lap in two parts


def inside(q):
    return PART[0] <= q < PART[1]


def runs(step, a=None, b=None):
    a, b = max(PART[0], a or 0.), min(PART[1], b or L.LAP)
    return np.linspace(a, b, max(2, int(round((b - a) / step)) + 1))


# ------------------------------------------------------------------------------------------------ ground
def ground(col, M):
    g, q = Geo(), runs(10.)
    strip = lambda qs, us, zs, mat: g.grid(np.stack([L.at(qs, u, z) for u, z in zip(us, zs)], 1), mat, np.stack([np.stack([np.full(len(qs), u), qs], -1) for u in us], 1))
    R, W = L.WALL_R, L.WALL_L
    # right of the carriageway: planted verge, service road, pavement, plaza
    strip(q, (R + .3, 18.6), (.0, .02), "Gravel"); strip(q, (18.9, 26.7), (.02, .02), "Service"); strip(q, (27., 34.5), (.14, .16), "Paving"); strip(q, (34.5, 90.), (.16, .16), "Paving")
    strip(q, (90., 700., 5000.), (.16, 0, 0), "Sand")
    for u in (18.75, 26.85):
        g.sweep(q, [(u - .15, 0), (u - .15, .13), (u - .12, .16), (u + .12, .16), (u + .15, .13), (u + .15, 0)], "Kerb", closed=False)
    strip(q, (-62., -44., W - .3), (.0, .05, .0), "Gravel"); strip(q, (-110., -62.), (.1, .1), "Paving"); strip(q, (-5000., -700., -110.), (0, 0, .1), "Sand")
    fine = runs(5.); zr = L.z_at(fine)
    fall = lambda u: -.02 * min(abs(u), abs(u - L.OPP))                     # the carriageways drain outwards, so their edges lie lower
    m0, m1 = (PART[0], L.BORE) if L.VARIANT[0] else (L.MOUTH, L.EXIT)       # covered stretch
    e0, e1 = np.searchsorted(fine, m0, "right"), np.searchsorted(fine, m1, "left"); open_air = [(i, j) for i, j in ((0, e0), (max(e1 - 1, 0), len(fine))) if j - i > 1]
    low = lambda u: L.at(fine, u, zr + fall(u) - .045)
    a, b = 9.125 + 2.8 + .25, 9.125 + 1.2 - .05
    for u0, u1 in ((a, R), (L.OPP + b, -b), (W, L.OPP - a)):               # between the paved edges and the walls, and the median
        for i, j in open_air:
            g.grid(np.stack([low(u0), low(u1)], 1)[i:j], "Gravel" if u1 != -b else "Concrete")
    for u, s in ((R, 1), (W, -1)):                                          # retaining walls, coping and parapet
        top = 1.0 * L.smooth((-zr - .02) / .5)
        P = lambda uu, zz: L.at(fine, uu, zz)
        for i, j in open_air:
            g.grid(np.stack([P(u, zr - .6), P(u, top)], 1)[i:j], "Panel", flip=s > 0)
        g.grid(np.stack([P(u, top), P(u + s * .3, top)], 1), "Concrete", flip=s < 0)
        g.grid(np.stack([P(u + s * .3, top), P(u + s * .3, top * 0 - .1)], 1), "Wall", flip=s > 0)
    lid = runs(5., m0 + .2, m1 - .2)
    if len(lid) > 1 and lid[-1] > lid[0]:
        strip(lid, (W, -22., 0., R), (0., .0, .0, .0), "Paving")
    for e, s in ((m0, -1), (m1, 1)):                               # parapet over each portal
        if not PART[0] < e < PART[1]:
            continue
        qq = np.array([e - .5, e + .5]); g.sweep(qq + s * -.6, [(W - .3, -.75), (W - .3, 1.05), (R + .3, 1.05), (R + .3, -.75)], "Wall")
    # drifted sand against the median barrier and the kerb foot
    rng = np.random.default_rng(4); w = np.convolve(rng.random(len(fine) + 8), np.ones(9) / 9, "valid"); w[-1] = w[0]; w = np.clip((w - .40) * 5, 0.05, 1.)
    for u, s in ((-9.98, 1), (12.95, -1)):
        for i, j in open_air:
            g.grid(np.stack([L.at(fine, u, zr + fall(u) + .02 + .11 * w), L.at(fine, u + s * .16 * w, zr + fall(u) + .02 + .06 * w), L.at(fine, u + s * .8 * w, zr + fall(u) - .03)], 1)[i:j], "Sand", flip=s < 0)
    o = g.object("Ground", col, M); return [o]


def ribbon(col, M, surf):
    q = runs(5.); us = np.linspace(-10.4, 10.9, 11); g = Geo()
    P = np.stack([surf.point(q % L.LAP, np.full(len(q), u)) for u in us], 1); P[..., 2] += .012
    if PART[0] == 0.:
        P[-1] = P[0] + L.STEP
    else:
        P[-1] = np.stack([surf.point(0., u) for u in us]) + L.STEP; P[-1, :, 2] += .012
    g.grid(P, "Ribbon", np.stack([np.stack([np.full(len(q), u + 10.4), q], -1) for u in us], 1))
    o = g.object("Ribbon", col, M); o.visible_shadow = False; return [o]


def wear(col, M, surf):
    """What years of heavy traffic leave on the asphalt: skid pairs, sealed joints, dug-up and refilled strips, sand in the gutters. Thin skins above the road,
    placed one by one, so a lap repeats exactly. None under the roof, where the road is a joining segment in two of the clips."""
    g, rng = Geo(), np.random.default_rng(23); sh = L.EXIT + 6
    ok = lambda a, b: PART[0] <= a and b < PART[1] and (b < L.MOUTH - 30 or a > sh)

    def skin(q, u0, u1, mat, z=.007, along=None):
        """u0, u1 per station. UV: 0..1 across, metres along; the material fades the ends from the second UV value's fraction."""
        n = len(q); U = np.stack([u0 * np.ones(n), u1 * np.ones(n)], 1); P = np.stack([surf.point(q, U[:, k]) for k in (0, 1)], 1); P[..., 2] += z
        t = np.linspace(0, 1, n) if along is None else along; g.grid(P, mat, np.stack([np.stack([np.full(n, float(k)), t], -1) for k in (0, 1)], 1))
    for i in range(46):                                                    # braking marks, most in pairs, some with a swerve
        a = rng.uniform(0, L.LAP - 40); n = rng.uniform(7, 30); lane = (rng.integers(0, 5) - 2) * L.LANE + rng.uniform(-.35, .35); s = rng.normal(0, .35); two = rng.random() < .75; q = np.linspace(a, a + n, 14)
        if ok(a, a + n):
            mid = lane + s * np.linspace(0, 1, 14) ** 2
            for d in ((-.78, .78) if two else (rng.choice((-.78, .78)),)):
                skin(q, mid + d - .11, mid + d + .11, "Skid", .008)
    for a in np.arange(14., L.LAP, 37.):                                   # sealed joints across all lanes
        a += rng.uniform(-9, 9); us = np.linspace(-10.2, 11.6, 50); j = np.cumsum(rng.normal(0, .018, 50)); w = .035 + .02 * rng.random(50)
        if ok(a - 1, a + 1):
            P = np.stack([surf.point(a + j + s * w, us) for s in (-1, 1)], 0); P[..., 2] += .006
            g.grid(P, "Tar", np.stack([np.stack([np.full(50, float(k)), np.full(50, .5)], -1) for k in (0, 1)], 0))
    for i in range(30):                                                    # sealed cracks that wander along a wheel path or lane seam
        a = rng.uniform(0, L.LAP - 70); n = rng.uniform(14, 60); m = int(n / .7); q = np.linspace(a, a + n, m); u = (rng.integers(-2, 3)) * L.LANE + rng.choice((-1.82, -.6, .5, 1.8)) + np.convolve(np.cumsum(rng.normal(0, .035, m + 4)), np.ones(5) / 5, "valid")
        if ok(a, a + n) and np.all(np.abs(u) < 10):
            skin(q, u - .028 - .012 * rng.random(m), u + .028 + .012 * rng.random(m), "Tar", .006, np.full(m, .5))
    for i in range(15):                                                    # trenches cut and refilled: newer, finer, darker mix with a sealed edge
        a = rng.uniform(0, L.LAP - 40); n = rng.choice((2.4, 5., 11., 24.)); u = (rng.integers(0, 5) - 2) * L.LANE + rng.uniform(-.5, .5); w = rng.uniform(.6, 1.65)
        if ok(a, a + n):
            q = np.linspace(a, a + n, max(2, int(n / 3) + 1)); full = np.full(len(q), .5); skin(q, u - w, u + w, "Refill", .004, full)
            for e in (-w, w):
                skin(q, u + e - .035, u + e + .035, "Tar", .006, full)
            for e in (a, a + n):
                skin(np.array([e - .035, e + .035]), u - w, u + w, "Tar", .006, np.full(2, .5))
    q = runs(5.)
    for lo, hi in ((9.7, 12.05), (-10.45, -9.2)):                          # blown sand gathers along both edges
        for a, b in ((0., L.MOUTH - 25), (sh + 4, L.LAP)):
            k = (q >= a) & (q <= b)
            if k.sum() > 1:
                e = [lo, hi] if lo > 0 else [hi, lo]; n = int(k.sum()); P = np.stack([surf.point(q[k] % L.LAP + 0., np.full(n, u)) for u in (min(e), max(e))], 1); P[..., 2] += .009
                if q[k][-1] >= L.LAP:
                    P[-1] = P[0] + L.STEP if q[k][0] == 0 else np.stack([surf.point(0., u) for u in (min(e), max(e))]) + L.STEP; P[-1, :, 2] = np.stack([surf.point(0., u)[2] for u in (min(e), max(e))]) + .009
                g.grid(P, "Gutter", np.stack([np.stack([np.full(n, x), q[k]], -1) for x in ((0., 1.) if lo > 0 else (1., 0.))], 1))
    o = g.object("Wear", col, M); o.visible_shadow = False; return [o]


# ------------------------------------------------------------------------------------------------ elevated line
def viaduct(col, M):
    g, u0 = Geo(), L.RAIL_U; q = runs(5.); W = 4.7
    sec = [(-W, 1.2), (-W, -.3), (-3.1, -1.15), (-1.7, -1.9), (1.7, -1.9), (3.1, -1.15), (W, -.3), (W, 1.2), (W - .22, 1.2), (W - .22, -.25), (-W + .22, -.25), (-W + .22, 1.2)]
    g.sweep(q, [(u0 + a, b) for a, b in sec], "Deck", rail_z, caps=False)
    for t in (-2.1, 2.1):
        for r in (-.72, .72):
            g.sweep(q, [(u0 + t + r - .04, -.25), (u0 + t + r - .04, 0), (u0 + t + r + .04, 0), (u0 + t + r + .04, -.25)], "Steel", rail_z, closed=False)
    for i in range(40):                                                    # a pier every 30 m, flared head
        qq = 15. + 30 * i; p = L.at(qq, u0, 0.); h = float(rail_z(qq)) - 1.9; a = float(L.yaw(qq))
        if 332 < qq < 358 or not inside(qq):
            continue
        t = np.linspace(0, 1, 9); ring = [(0, .95), (h - 2.6, .95)] + [(h - 2.6 + 2.6 * k, .95 + 1.15 * k ** 2.4) for k in t[1:]]
        th = np.linspace(0, 2 * math.pi, 25); c, s = math.cos(a), math.sin(a)
        rows = np.array([[(p[0] + r * (1 + .0 * h) * math.cos(x) * c - r * .8 * math.sin(x) * s, p[1] + r * math.cos(x) * s + r * .8 * math.sin(x) * c, z) for x in th] for z, r in ring])
        g.grid(rows, "Concrete")
        for d in (-1.85, 1.85):                                            # precast joint shadows at the span ends
            pass
    return [g.object("Viaduct", col, M, .6)]


def station(col, M, q0=935.):
    """Original station: an elongated shell of overlapping brushed-metal scales over the line, with a glazed footbridge across the road."""
    g, u0 = Geo(), L.RAIL_U; z0 = float(rail_z(q0)); n, k = 60, 28; ln, wd, ht = 62., 14.5, 11.
    t = np.linspace(-1, 1, n + 1); a = np.linspace(-.10, math.pi + .10, k + 1); rows, uv = [], []
    for x in t:
        r = max(1 - abs(x) ** 2.6, 0.0004) ** .5; lip = .22 * max(0, abs(x) - .72) / .28
        rows.append([L.at(q0 + x * ln, u0 + math.cos(b) * wd * (.42 + .58 * r) , z0 + .6 + math.sin(b) * ht * (.40 + .60 * r + lip)) for b in a]); uv.append([(b * 13., x * ln) for b in a])
    g.grid(np.array(rows), "Shell", np.array(uv), flip=True)
    for i in range(0, n + 1, 6):
        g.tube(np.array(rows[i]) - (0, 0, .25), .22, "Alu", 8)
    for e in (0, -1):                                                      # glazed end walls behind the lips
        x = t[e] * .93; r = (1 - abs(x) ** 2.6) ** .5
        g.poly([L.at(q0 + x * ln, u0 + math.cos(b) * wd * (.40 + .56 * r), z0 + .6 + math.sin(b) * ht * (.40 + .55 * r)) for b in a], "Warm" if e else "Glass", e == 0)
    q = np.linspace(q0 - 54, q0 + 54, 28)
    g.sweep(q, [(u0 - 12.6, -1.6), (u0 - 12.6, .9), (u0 - 5, .9), (u0 - 5, -1.6)], "Deck", z0); g.sweep(q, [(u0 + 5, -1.6), (u0 + 5, .9), (u0 + 12.6, .9), (u0 + 12.6, -1.6)], "Deck", z0)
    for s in (-1, 1):                                                      # glass flanks between platform and roof, lit from inside
        g.grid(np.stack([L.at(q, u0 + s * 12.4, z0 + .9), L.at(q, u0 + s * 12.4, z0 + 3.6)], 1), "Warm", flip=s > 0)
        for x in q[::2]:
            g.box(L.at(x, u0 + s * 12.55, z0 + 2.2), (.12, .12, 2.9), "Alu", float(L.yaw(x)))
    for x in (-40, -20, 0, 20, 40):
        for s in (-9.5, 9.5):
            p = L.at(q0 + x, u0 + s, 0.); g.tube([p, p + (0, 0, z0 - 1.6)], .7, "Concrete", 18)
    g.box(L.at(q0, u0 + 9, 3.6), (9, 34, 7.2), "Glass", 0.)
    # footbridge: glazed tube with roof, floor, mullions and a warm ceiling line
    qa, qb, z1, z2 = q0 - 2.6, q0 + 2.6, 6.9, 10.4; A, Z = u0 + 12, 37.; us = np.arange(A, Z + .1, 3.)
    bar = lambda qq, ua, ub, za, zb, w, mat: g.box(L.at(qq, (ua + ub) / 2, (za + zb) / 2), (ub - ua, w, zb - za), mat, float(L.yaw(qq)))
    bar(q0, A, Z, z1 - .75, z1, 5.4, "Deck"); bar(q0, A, Z, z2, z2 + .35, 6.0, "Alu")
    for y in (qa, qb):
        bar(y, A, Z, z1, z2, .04, "Glass"); bar(y, A, Z, z1 + 1.05, z1 + 1.12, .14, "Alu"); bar(y, A, Z, z1, z1 + .12, .16, "Alu")
        for u in us:
            bar(y, u - .05, u + .05, z1, z2, .16, "Alu")
    for y in (q0 - 1.3, q0 + 1.3):
        bar(y, A, Z, z2 - .1, z2 - .03, .12, "Line")
    for u in (-37.2, -11.5, 17.0, 35.):
        g.tube([L.at(q0, u, -.2), L.at(q0, u, z1 - 2.), L.at(q0, u, z1 - .75)], [.62, .62, 1.05], "Concrete", 20)
    return [g.object("Station", col, M, .6)]


# ------------------------------------------------------------------------------------------------ flyovers
def flyover(col, M, name, pts, width, depth=1.55, piers=()):
    """Curved box-girder ramp through (q, u, top z) points."""
    from scipy_free import spline
    P = np.array([[*L.at(q, u, 0.)[:2], z] for q, u, z in pts]); C = spline(P, 4.)
    T = np.gradient(C[:, :2], axis=0); T /= np.linalg.norm(T, axis=1)[:, None]; R = np.column_stack([T[:, 1], -T[:, 0], 0 * T[:, 0]])
    g, w = Geo(), width / 2; d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))]
    sec = [(-w, 1.0), (-w, -.28), (-w + 1.9, -.5), (-w * .52, -depth), (w * .52, -depth), (w - 1.9, -.5), (w, -.28), (w, 1.0), (w - .25, 1.0), (w - .35, 0), (-w + .35, 0), (-w + .25, 1.0)]
    sec.append(sec[0])
    for i, ((a, za), (b, zb)) in enumerate(zip(sec, sec[1:])):
        pt = lambda u, z: C + R * u + [0, 0, 1] * np.full((len(C), 1), z)
        g.grid(np.stack([pt(a, za), pt(b, zb)], 1), "Service" if i == 9 else "Deck", np.stack([np.column_stack([0 * d + a, d]), np.column_stack([0 * d + b, d])], 1))
    for s in (-1, 1):                                                      # rail on the parapet
        g.tube(C + R * s * (w - .12) + [0, 0, 1.28], .045, "Steel", 6)
        for i in range(0, len(C), 1):
            g.box(C[i] + R[i] * s * (w - .12) + [0, 0, 1.13], (.06, .06, .3), "Steel")
    lows = C[:, 2] < 3.2
    if lows.any():                                                         # earth ramp between walls
        for s in (-1, 1):
            e = C + R * s * (w - .3); f = e.copy(); f[:, 2] = -.1; e[:, 2] = np.where(lows, e[:, 2] - .3, -.1)
            g.grid(np.stack([f, e], 1), "Panel", flip=s < 0)
    for q, u in piers:
        assert min(abs(u + 11.5), abs(u - 14.) - 1.) < 1.2 or u > 13.5 or u < L.WALL_L + .5, (name, q, u)      # never in a lane
        p = L.at(q, u, 0.); i = int(np.argmin(((C[:, :2] - p[:2]) ** 2).sum(1))); top = C[i, 2] - depth; base = float(L.z_at(q)) - .2 if L.WALL_L < u < L.WALL_R else -.2
        a = math.atan2(R[i, 1], R[i, 0])
        g.tube([(p[0], p[1], base), (p[0], p[1], top - 1.7), (p[0], p[1], top - .9)], [.95, .95, 1.15], "Concrete", 24)
        g.box((p[0], p[1], top - .5), (width * .62, 2.0, 1.02), "Concrete", a)
    return [g.object(name, col, M, .6)]


# ------------------------------------------------------------------------------------------------ road furniture
def furniture(col, M):
    g = Geo()
    for q in np.arange(20., L.LAP, 40.):
        if abs(q - 345) < 14 or abs(q - 935) < 8 or not inside(q) or (PART[0] - 9 if L.VARIANT[0] else L.MOUTH - 6) < q < (L.BORE if L.VARIANT[0] else L.EXIT) + 6:
            continue
        z = float(L.z_at(q)); b = L.at(q, -11.5, z); a = float(L.yaw(q)); r = np.array([math.cos(a), math.sin(a), 0])
        g.box(b + (0, 0, .5), (.7, .7, 1.1), "Concrete", a); g.tube([b, b + (0, 0, 7), b + (0, 0, 14.2)], [.17, .13, .085], "Steel", 12)
        for s in (-1, 1):
            t = np.linspace(0, 1, 7); g.tube([b + r * s * 3.2 * k + (0, 0, 13.6 + .9 * math.sin(k * math.pi / 2)) for k in t], .05, "Steel", 8)
            c = b + r * s * 3.6 + (0, 0, 14.5); g.box(c, (1.0, .36, .13), "Alu", a); g.box(c - (0, 0, .075), (.72, .26, .03), "Lamp", a)
    for q in np.arange(8., L.LAP, 25.):                                    # low lamps on the pavement
        if abs(q - 345) < 14 or not inside(q):
            continue
        b = L.at(q, 27.6, 0.); g.tube([b, b + (0, 0, 5.)], .06, "Dark", 8); g.box(b + (0, 0, 5.), (.5, .5, .10), "Dark", 0); g.box(b + (0, 0, 4.93), (.36, .36, .03), "Lamp", 0)
    return [g.object("Furniture", col, M, .6)]


ARABIC = {"Abu Dhabi": "\ufef2\ufe92\ufec7\ufeee\ufe91\ufe83", "Al Ain": "\ufee6\ufef4\ufecc\ufedf\ufe8d"}      # shaped letters in visual order


def gantry(col, M, q, panels):
    """Steel portal over the driver's side. panels: (middle u, width, latin, note, arrow, colour)."""
    g = Geo(); a = float(L.yaw(q)); z = float(L.z_at(q)); out = []; at = lambda u, h, dq=0.: L.at(q + dq, u, z + h)
    for u in (-11.5, 13.9):
        g.tube([at(u, 0), at(u, 8.4)], .21, "Steel", 16); g.box(at(u, .35), (.8, .8, .9), "Concrete", a)
    for h in (6.9, 8.2):
        for d in (-.45, .45):
            g.tube([at(-11.5, h, d), at(13.9, h, d)], .07, "Steel", 8)
    us = np.linspace(-11.5, 13.9, 18)
    for i, (u, v) in enumerate(zip(us, us[1:])):
        for d in (-.45, .45):
            g.tube([at(u, 6.9 if i % 2 else 8.2, d), at(v, 8.2 if i % 2 else 6.9, d)], .035, "Steel", 6)
        g.tube([at(u, 6.9, -.45), at(u, 6.9, .45)], .035, "Steel", 6)

    def text(s, u, h, size, align="CENTER"):
        c = bpy.data.curves.new("DXB_text", "FONT"); c.body, c.size, c.align_x, c.align_y, c.extrude = s, size, align, "CENTER", .002
        o = bpy.data.objects.new("DXB_text", c); o.data.materials.append(M["SignWhite"]); o.location = at(u, h, -.612); o.rotation_euler = (math.pi / 2, 0, a); col.objects.link(o); out.append(o)
    for u, w, latin, note, arrow, colour in panels:
        h0, h1 = 6.0, 9.1; c = (h0 + h1) / 2
        g.box(at(u, c, -.56), (w, .06, h1 - h0), "SignWhite", a); g.box(at(u, c, -.595), (w - .14, .02, h1 - h0 - .14), colour, a)
        for x in np.arange(u - w / 2 + .5, u + w / 2, 1.4):
            g.box(at(x, c, -.50), (.07, .07, h1 - h0), "Steel", a)
        text(ARABIC[latin], u, c + .85, .85); text(latin, u, c - .02, .78); text(note, u + (.7 if arrow else 0), c - .95, .55)
        if arrow:
            x0 = u - .9; pts = [(-.10, -.38), (.10, -.38), (.10, .06), (.30, .06), (0, .42), (-.30, .06), (-.10, .06)]; t = -.7 if arrow == "right" else 0.
            pts = [(x * math.cos(t) - y * math.sin(t), x * math.sin(t) + y * math.cos(t)) for x, y in pts]
            g.poly([at(x0 + x, c - .93 + y, -.612) for x, y in pts], "SignWhite")
    return [g.object(f"Gantry_{q:.0f}", col, M, .6), *out]


# ------------------------------------------------------------------------------------------------ towers and plants
def towers(col, name="dxb"):
    """Two rows on each side. The left side is lower and set back, so the tallest tower stays in view ahead."""
    kit = B.Kit(name, seed=2917, route=[tuple(p) for p in L.at(np.arange(-60, L.LAP + 60, 30.), 4.)]); rng = random.Random(77)
    forms = ["slab", "taper", "setback", "twist", "round", "chamfer", "lens", "soft"]
    TINT = [(.30, .42, .46), (.22, .34, .42), (.40, .42, .40), (.29, .32, .33), (.18, .22, .26), (.48, .53, .55), (.33, .37, .37)]
    last, at_q = [None], []

    def put(q, u, w, h, side):
        at_q.append(q)
        if side > 0 and u < 60 and any(abs(q - s) < 20 for s in (891, 988)):      # these two stand back behind the shops
            u += 13
        p = L.at(q, u, .15); yw = float(L.yaw(q)) + (-math.pi / 2 if side > 0 else math.pi / 2)
        r = rng.random(); d = rng.uniform(30, 44)
        if r < .74:
            f = rng.choice([x for x in forms if x != last[0]]); last[0] = f
            kit.add("glass_tower", at=p, yaw=yw, width=w, depth=d, height=h, form=f, tint=rng.choice(TINT), trim=rng.choice([(.58, .58, .57), (.12, .12, .13), (.55, .42, .22), (.62, .58, .50)]), lit=rng.uniform(.4, 1.0))
        else:
            kit.add("condo", at=p, yaw=yw, width=w, depth=d * .7, height=min(h, 190), lit=rng.uniform(.5, .95))
    for side, u, lo, hi, gap, w0, w1, skip in ((1, 47, 95, 245, (5, 15), 28, 42, (322, 368)), (1, 108, 190, 320, (14, 40), 32, 46, (322, 368)),
                                               (-1, -92, 55, 135, (10, 30), 28, 44, (318, 462)), (-1, -165, 100, 190, (24, 60), 30, 46, (380, 470))):
        q = 6.
        while q < L.LAP - 24:
            w = rng.uniform(w0, w1); m = q + w / 2
            if skip[0] < m + w / 2 and m - w / 2 < skip[1]:
                q = skip[1] + 1; continue
            if m + w / 2 > L.LAP + 2:
                break
            h = lo + (hi - lo) * rng.random() ** 1.5
            put(m, side * (abs(u) + rng.uniform(-4, 7)), w, h, side); q += w + rng.uniform(*gap)
    objs = []
    for o in kit.build(col).values():                                       # the full lap is always planned, so both parts of it agree
        k = o.name[len(f"BLD_{name}_"):][:3]
        if "org" in o and not inside(at_q[int(k)]):
            bpy.data.objects.remove(o)
        else:
            objs.append(o)
    return objs, kit


SHOPS = (("jewellery", 878.2, 38.6, {}), ("showroom", 892.6, 38.6, dict(cars=(("hyper", "silver"), ("gt", "burgundy")))), ("dcafe", 990., 40.2, {}), ("metro", 951., 37.6, {}))


def shops(col, M, laps):
    """Stocked shops with staff in low pavilions before two of the towers, and the metro entrance at the foot of the footbridge. Lap 0 is real, the others are instances."""
    import stores
    own = bpy.data.collections.new("DXB_ShopsLap0"); col.children.link(own); st = stores.Street("dxb_row", seed=5); g = Geo()
    for k, q, u, kw in SHOPS:
        s = st.add(k, tuple(L.at(q, u, .16)), float(L.yaw(q)) - math.pi / 2, **kw)
        if k == "metro":
            continue
        w, d, top, a = *s["size"][:2], s["top"], float(L.yaw(q)); at = lambda dq, du, z: L.at(q + dq, u + du, .16 + z)      # stone-clad pavilion: fins on the sides, deep eaves with a lit reveal, parapet, plant
        g.box(at(0, d / 2 - .35, top + .22), (d + 1.9, w + 1.5, .44), "Stone", a); g.box(at(0, d / 2 - .35, top - .03), (d + 1.5, w + 1.1, .05), "Alu", a); g.box(at(0, -.95, top - .075), (.05, w + .7, .035), "Line", a)
        for e in (-1, 1):
            for i in range(int(d / .6)):
                g.box(at(e * (w / 2 + .09), .32 + i * .6, top / 2), (.565, .14, top), "Stone", a)
        g.box(at(0, d * .62, top + .44 + .55), (2.6, min(w * .6, 5.), 1.1), "Alu", a); g.box(at(w * .28, d * .5, top + .44 + .3), (1.1, 1.1, .6), "Dark", a)
    g.object("Pavilions", own, M, .6); st.build(own, camera=tuple(L.at(890., L.EGO_U, 1.4)), season="spring")
    for n in laps:
        e = bpy.data.objects.new(f"DXB_Shops_{n}", None); e.instance_type, e.instance_collection, e.location = "COLLECTION", own, Vector([float(x) for x in L.STEP * n]); col.objects.link(e)
    return st


def far_city(col, ego_xy=(0., 0.)):
    """What never comes closer: the tallest tower 2.6 km ahead and the skyline behind it. Parented to an empty that rides with the car."""
    kit, rng = B.Kit("far", seed=41, route=[(0, 0, 0), (0, 10, 0)]), random.Random(12)
    kit.add("super_tower", at=(-318, 2600 - 50, 0), yaw=.5, lit=.9)
    for i in range(64):
        a = math.radians(rng.uniform(-34, 34)); d = rng.uniform(2750, 5200); x, y = d * math.sin(a), d * math.cos(a)
        if abs(math.degrees(a) + 7) < 1.4:
            continue
        h = rng.uniform(90, 230) if rng.random() < .8 else rng.uniform(240, 360)
        kit.add("glass_tower", at=(x, y, 0), yaw=B.face(x, y, 0, 0) + rng.uniform(-.5, .5), height=h, width=rng.uniform(32, 52), depth=rng.uniform(32, 46), form=rng.choice(["slab", "taper", "setback", "chamfer", "round"]), lod=3, lit=.7)
    e = bpy.data.objects.new("DXB_FarCity", None); col.objects.link(e)
    for o in kit.build(col).values():
        o.parent = e
    return e, kit


def plants(col, name="Palms", wind_loop=60.):
    import vegetation as veg
    lib = veg.Library(quality="draft", season="winter", dust=.55, wind=veg.Wind(speed=2.5, heading=-.4, loop=wind_loop), seed=5, collection=col)
    q = np.arange(0, L.LAP + 1, 10.); keep = np.arange(L.START - 60, L.START + L.LAP + 1, 30.); cam = L.at(keep, L.EGO_U) + [0, 0, 1.4]; P = None; beds = []
    line = L.at(q, 0., 0.); H = lambda x, y: np.zeros_like(np.asarray(x, float))
    for sp, step, off, side, sc, jit in (("palm_date", 12., 16., "right", (.70, 1.10), 1.1), ("palm_date", 15., 30.8, "right", (.58, .98), .7), ("palm_date", 15., 40.5, "left", (.62, 1.04), 1.1), ("scrub_salt", 3.6, 14.6, "right", (.45, .95), 1.6),
                                         ("bougainvillea", 6., 17.6, "right", (.55, .85), .8), ("scrub_salt", 7., 42.5, "left", (.6, 1.), 1.5), ("bougainvillea", 11., 55.5, "left", (.6, .9), 1.5)):
        r = veg.scatter_row(line, sp, spacing=step, offset=off, side=side, jitter=jit, gap=.13, scale=sc, height_fn=H, seed=len(sp) + int(off))
        s = r.pos[:, 1] + L.START if not L.VARIANT[0] else r.pos[:, 1] - L.at(0., 0.)[1]; r = r.filter((s >= PART[0]) & (s < PART[1]) & (np.abs(s - 345) > 13) & (np.abs(s - 935) > (8 if side == "right" else 62)))      # near enough to the station for these gaps
        P = r if P is None else P + r
        if off in (30.8, 40.5):
            beds.append(r.pos)
    g, yaw = Geo(), lambda p: float(L.yaw(p[1] + L.START))                 # palms in the pavement stand in sanded pits with a steel edge and two uplights
    for p in np.concatenate(beds):
        a = yaw(p); c, s = math.cos(a), math.sin(a); at = lambda x, y, z: np.array([p[0] + x * c - y * s, p[1] + x * s + y * c, z])
        z = .17 if p[0] > 0 or True else .1; g.box(at(0, 0, z - .012), (1.7, 1.7, .03), "Sand", a)
        for d in (-1, 1):
            g.box(at(d * .87, 0, z), (.05, 1.79, .05), "Steel", a); g.box(at(0, d * .87, z), (1.79, .05, .05), "Steel", a); g.tube([at(d * .6, .55 * d, z), at(d * .6, .55 * d, z + .05)], .075, "Dark", 12)
    pits = [g.object("Pits", col, {k: bpy.data.materials["DXB_" + k] for k in ("Sand", "Steel", "Dark")}, .6)] if beds and g.v else []
    return lib.place(P, camera_path=cam, name=name, cull=False) + pits, lib


def train(col, M, cars=5, ln=17.2):
    """Original five-car metro set, travelling towards -Y in its own frame; origin at rail height under the leading nose."""
    root = bpy.data.objects.new("DXB_Train", None); col.objects.link(root)
    w, h = 1.36, 3.35; prof = [(-w, .35), (-w - .03, 1.2), (-w, 2.3), (-w + .22, 3.0), (-w + .7, h), (w - .7, h), (w - .22, 3.0), (w, 2.3), (w + .03, 1.2), (w, .35)]
    for c in range(cars):
        g = Geo(); y0 = c * (ln + .5); ys = np.linspace(y0, y0 + ln, 24); end = c == 0 or c == cars - 1
        def squeeze(y):
            d = (y - y0) if c == 0 else (y0 + ln - y) if c == cars - 1 else 9.
            return min(1., max(0., d / 2.6)) ** .45 if d < 2.6 else 1.
        rows = np.array([[(x * (.62 + .38 * squeeze(y)), y, .35 + (z - .35) * (.42 + .58 * squeeze(y))) for x, z in prof] for y in ys])
        g.grid(rows, "Alu", flip=False)
        g.poly(rows[0], "Glass" if c == 0 else "Dark"); g.poly(rows[-1], "Glass" if c == cars - 1 else "Dark", True)
        for s in (-1, 1):                                              # window band, doors, waist line
            a, b = y0 + (2.7 if c == 0 else .5), y0 + ln - (2.7 if c == cars - 1 else .5)
            g.box((s * (w + .012), (a + b) / 2, 1.78), (.03, b - a, .98), "Glass")
            for k in range(7):
                ya = a + (b - a) * (k + .5) / 7; g.box((s * (w + .03), ya, 1.80), (.012, (b - a) / 7 - .28, .78), "Window")
            for k in (1, 3, 5):
                for e in (-.68, .68):
                    g.box((s * (w + .036), a + (b - a) * (k + .5) / 7 + e, 1.45), (.012, .035, 2.05), "Dark")
            g.box((s * (w + .035), (a + b) / 2, .86), (.012, b - a, .10), "Stripe")
        g.box((0, y0 + ln / 2, .2), (2.2, ln - 2, .5), "Dark"); g.box((0, y0 + ln / 2, h + .12), (1.7, ln * .5, .26), "Dark")
        if c == 0:
            for s in (-1, 1):
                g.box((s * .55, y0 - .01, .82), (.30, .05, .10), "HeadLamp")
        o = g.object(f"TrainCar{c}", col, M, .7); o.parent = root
    return root


def portal(col, M, q, face):
    """Local surround of an underpass mouth: limestone cladding, lane signals, a height bar and planted parapet. face -1 looks back at the driver."""
    g = Geo(); a = float(L.yaw(q)); z = float(L.z_at(q)); out = q + face * .75; at = lambda u, h, d=0.: L.at(out + face * d, u, h)
    soffit = z + 5.35; top = .95
    for u in np.arange(L.WALL_L + .6, L.WALL_R - .4, 1.2):                  # stone fins across the whole mouth, 30 mm joints
        g.box(at(u, (soffit + top) / 2), (1.17, .16, top - soffit), "Stone", a)
    g.box(at((L.WALL_L + L.WALL_R) / 2, top + .09), (L.WALL_R - L.WALL_L, .55, .18), "Concrete", a)
    g.box(at((L.WALL_L + L.WALL_R) / 2, soffit - .04, .10), (L.WALL_R - L.WALL_L - .6, .10, .24), "Alu", a)
    for i in range(5):                                                     # signals over the driver's lanes
        c = at((i - 2) * L.LANE, soffit + .62, .22); g.box(c, (.86, .16, .86), "Black", a)
        r = np.array([math.cos(a), math.sin(a), 0]); f = np.array([-math.sin(a), math.cos(a), 0]) * face
        for pts in ([(-.07, .28), (.07, .28), (.07, -.05), (-.07, -.05)], [(-.25, -.02), (.25, -.02), (0, -.31)]):
            g.poly([c + f * .09 + r * x + (0, 0, y) for x, y in pts], "Go")
    for u in np.arange(-8.8, 12., .9):                                     # hanging height bar ahead of the mouth
        g.box(at(u, soffit - .16, 14.), (.45, .05, .20), "Yellow", a); g.box(at(u + .45, soffit - .16, 14.), (.45, .05, .20), "Black", a)
    for u in (-10.9, 12.9):
        g.tube([at(u, z - .3, 14.), at(u, soffit + .3, 14.)], .10, "Steel", 10)
    g.box(at(1., soffit + .3, 14.), (23.9, .16, .2), "Steel", a)
    return [g.object(f"Portal_{q:.0f}", col, M, .6)]


def cabinet(g, c, yaw, rng):
    """Telecom or power cabinet as found on city pavements: concrete plinth, two doors, louvres, hinges, lock, rain cap, labels, a dented corner of dust."""
    ca, sa = math.cos(yaw), math.sin(yaw); w, h, d = 1.24, rng.choice((1.18, 1.36)), .46
    P = lambda x, y, z: c + np.array([x * ca - y * sa, x * sa + y * ca, z]); b = lambda x, y, z, sx, sy, sz, m: g.box(P(x, y, z), (sx, sy, sz), m, yaw)
    b(0, 0, .06, d + .12, w + .14, .16, "Concrete"); b(0, 0, .15 + h / 2, d, w, h, "Cabinet"); b(0, 0, .15 + h + .025, d + .09, w + .09, .05, "Cabinet"); b(0, 0, .15 + h + .06, d - .06, w - .06, .025, "Cabinet")
    for s in (-1, 1):                                                      # both long faces: door leaves proud of the frame, shadow gap between
        x = s * (d / 2 + .009)
        for e in (-1, 1):
            b(x, e * w * .247, .15 + h / 2, .018, w * .47, h - .10, "Cabinet")
            for k in range(7):
                b(x + s * .013, e * w * .247, .30 + k * .032, .014, w * .30, .011, "Dark"); b(x + s * .013, e * w * .247, h - .18 + k * .032, .014, w * .30, .011, "Dark")
            for z in (.34, h * .55 + .1, h - .02):
                b(x + s * .008, e * w * .478, z, .022, .03, .07, "Steel")
        b(x + s * .022, .055, .15 + h * .52, .030, .028, .15, "Steel"); b(x + s * .014, .055, .15 + h * .52, .012, .06, .21, "Dark")
        b(x + s * .0105, -w * .25, .15 + h * .66, .002, .15, .13, "Yellow"); b(x + s * .0105, w * .30, .15 + h * .62, .002, .11, .16, "SignWhite")
    g.tube([P(.0, w / 2 + .10, -.02), P(0, w / 2 + .10, .62), P(0, w / 2 - .02, .70)], .028, "Steel", 10)


def street(col, M):
    """Service road and pavement on the right at eye level: bus shelter, bins, bollards, benches, cabinets, kerb signs, covers, patches."""
    g, rng = Geo(), random.Random(31); at = lambda q, u, h=0.: L.at(q, u, h + (.15 if u > 27 else .02))
    for q0 in (859.6, 1022.):                                              # one near each bus stop
        cabinet(g, at(q0, 32.9), float(L.yaw(q0)), rng)
    for q0 in (872., 1012.):                                               # shelter: posts, glass back, roof with light, bench
        a = float(L.yaw(q0))
        g.box(at(q0, 29.6, 2.75), (2.3, 11., .16), "Alu", a); g.box(at(q0, 29.6, 2.66), (.5, 10., .03), "Frost", a)
        for d in (-5.2, -1.8, 1.8, 5.2):
            g.box(at(q0 + d, 30.5, 1.35), (.10, .10, 2.7), "Alu", a)
        for d in (-3.5, 0, 3.5):
            g.box(at(q0 + d, 30.55, 1.35), (.02, 3.3, 2.0), "Glass", a)
        g.box(at(q0, 30.1, .46), (.42, 6., .06), "Steel", a); g.box(at(q0 + 5.1, 29.5, 1.35), (1.5, .14, 2.0), "Frost", a)
        for d in (-2.6, 0, 2.6):
            g.box(at(q0 + d, 30.1, .22), (.3, .07, .44), "Dark", a)
    for q in np.arange(6., L.LAP, 9.):
        if abs(q - 345) < 14 or not inside(q):
            continue
        k = rng.random(); c = at(q + rng.uniform(-1, 1), 27.45)
        if k < .5:
            g.tube([c, c + (0, 0, .85)], .075, "Alu", 12)
        elif k < .68:
            g.tube([c, c + (0, 0, .92)], .24, "Dark", 16); g.tube([c + (0, 0, .92), c + (0, 0, 1.0)], .26, "Steel", 16)
        elif k < .80:
            cabinet(g, at(q, 33.6), float(L.yaw(q)), rng)
        elif k < .9:
            g.tube([c, c + (0, 0, 2.7)], .035, "Steel", 8); g.box(c + (0, 0, 2.5), (.55, .03, .55), rng.choice(("SignBlue", "SignGreen")), float(L.yaw(q)))
        c = at(q + 3., rng.uniform(20.5, 25.5)); g.tube([c - (0, 0, .02), c + (0, 0, .006)], .34, "Dark", 20)
        if rng.random() < .4:
            c = at(q + 5., rng.uniform(20.6, 25)); g.box(c, (rng.uniform(.8, 2.2), rng.uniform(1.5, 5.), .008), "Black", float(L.yaw(q)))
    return [g.object("Street", col, M, .6)]


PEOPLE = [(866, 29.2, -1.6), (869, 29.4, -1.4), (870.2, 29.5, 1.7), (877, 29.1, -1.5), (1007, 29.3, -1.7), (1011, 29.2, 1.5), (1012.2, 29.3, -1.4), (948, 33., 2.6), (949.1, 33.2, -.6), (1064, 32.5, .3), (905, 33.4, 3.)]


def crowd(col, clip):
    """People at the shelters and walking the pavement between lobby doors; only near the stretch where the car passes them."""
    import people
    A = people.plan_idle([(*L.at(q, u, .16), float(L.yaw(q)) + h) for q, u, h in PEOPLE], seed=5, season="spring", poses=("wait", "phone", "chat"))
    W = lambda *k: [tuple(L.at(q, u, .16)) for q, u in k]
    A += people.loop_groups(W((985, 52.), (985, 36.), (1062, 36.), (1062, 52.)), n=2, seed=21, season="spring") + people.loop_groups(W((925, 52.), (925, 31.6), (846, 31.6), (846, 52.)), n=2, seed=24, season="spring")
    A += people.loop_walkers(W((1100, 52.), (1100, 32.), (1172, 32.), (1172, 52.)), width=2.4, per_100m=6, seed=33, season="spring") + people.loop_groups(W((60, 52.), (60, 33.), (150, 33.), (150, 52.)), n=2, seed=35, season="spring")
    A += people.loop_walkers(W((170, 52.), (170, 32.), (262, 32.), (262, 52.)), width=2.4, per_100m=5, seed=37, season="spring")
    A += people.chat_groups([(*L.at(q, u, .16), h, n) for q, u, h, n in ((897., 35.6, .4, 3), (1036., 31.4, 1.7, 3), (1118., 35.5, 2.2, 4), (212., 34.6, .9, 3))], seed=41, season="spring")
    for i, (a, b) in enumerate(((845, 925), (985, 1060))):                 # both ends of a path lie inside a tower lobby
        A += people.loop_walkers([tuple(L.at(q, u, .16)) for q, u in ((a, 52.), (a, 33.), (b, 33.), (b, 52.))], width=1.6, per_100m=5, seed=8 + i, season="spring")
    people.check(A)
    return people.add_actors(A, col, camera=lambda t: tuple(L.at(900., L.EGO_U, 1.4)), lod=2)


def parked(lib, laps):
    """Cars at the kerb of the service road, the same in every lap."""
    kinds, rng, out = ("suv", "sedan", "suv", "taxi_cream", "van", "sedan"), random.Random(4), []
    q = 24.
    while q < L.LAP - 12:
        k = rng.choice(kinds); seed = rng.randrange(900)
        if abs(q - 345) > 18 and abs(q - 872) > 16 and abs(q - 1012) > 16 and rng.random() < .62:
            for n in laps(q):
                v = lib.spawn(k, f"P{int(q)}_{n}", seed=seed, lod=1 if n < 1 else 2); v.place(tuple(L.at(q + n * L.LAP, 25.55, .03)), float(L.yaw(q))); v.set_lamps(drl=0.); out.append(v)
        q += rng.choice((6.6, 7.4, 13.5, 21.))
    return out
