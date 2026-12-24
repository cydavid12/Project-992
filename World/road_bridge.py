"""Bridges with decks, supports, abutments and rails. numpy only. See ROAD_API.md `bridges`."""
import math
import numpy as np
from road import keyed, smooth
from road_mesh import Mesh, placement, stations, barrier

FASCIA = .28


def ground_fn(surf, b, ground=None):
    """z of the ground below station s, offset u."""
    g = ground if ground is not None else b.get("ground")
    if callable(g):
        def f(s, u):
            x, y, _ = surf.plan(np.float64(s), np.float64(u))
            return float(g(float(x), float(y)))
        return f
    if g is None:
        low = min(float(surf.c.pos(b["s0"])[2]), float(surf.c.pos(b["s1"])[2])) - max(6.0, (b["s1"] - b["s0"]) * .08)
        return lambda s, u: low
    return lambda s, u: float(keyed(g, np.array(float(s)), ease=False))


def member(m, a, b, w, h, mat, bevel=.01):
    """Rectangular bar from a to b; h is measured in the vertical plane."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    y = b - a
    L = np.linalg.norm(y)
    if L < 1e-3:
        return
    y /= L
    x = np.cross(y, [0, 0, 1.0])
    x = np.array([1.0, 0, 0]) if np.linalg.norm(x) < 1e-3 else x / np.linalg.norm(x)
    M = np.eye(4)
    M[:3, 0], M[:3, 1], M[:3, 2], M[:3, 3] = x, y, np.cross(x, y), (a + b) / 2
    m.box(M, (w, L, h), mat, bevel)


class Deck:
    def __init__(self, surf, b):
        self.surf, self.b = surf, b
        lat = surf.c.lerp
        self.L = lambda s: lat(surf.side_t["left"]["cum"][5], s)
        self.R = lambda s: lat(surf.side_t["right"]["cum"][5], s)

    def pt(self, s, u, dz):
        """Point dz above the straight chord between the two deck edges."""
        s, u, dz = np.broadcast_arrays(np.asarray(s, float), np.asarray(u, float), np.asarray(dz, float))
        l, r = self.L(s), self.R(s)
        zl, zr = self.surf.point(s, -l, patches=False)[..., 2], self.surf.point(s, r, patches=False)[..., 2]
        x, y, _ = self.surf.plan(s, u)
        return np.stack([x, y, zl + (zr - zl) * (u + l) / (l + r) + dz], -1)

    def outline(self, m, S, soffit, mat="Concrete"):
        """Deck shell. soffit = [(k, z)] from right to left, k = fraction of the half width (+ right)."""
        l, r = self.L(S)[:, None], self.R(S)[:, None]
        one = np.ones((len(S), 1))
        right = [(r, -.02), (r, .11), (r + .015, .125), (r + FASCIA - .015, .125), (r + FASCIA, .11), (r + FASCIA, -.40),
                 (r + FASCIA - .05, -.40), (r + FASCIA - .05, -.37)]         # last step is the drip groove
        left = [(-l - (u - r), z) for u, z in right][::-1]
        mid = [(np.where(k > 0, r, l) * k, z) for k, z in soffit]
        pts = right + mid + left
        U = np.concatenate([u * one for u, _ in pts], 1)
        Z = np.array([z for _, z in pts])
        P = self.pt(S[:, None], U, Z)
        per = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P[0], axis=0), axis=1))]
        uv = np.stack(np.broadcast_arrays(per[None], self.surf.dist(S)[:, None]), -1)
        m.grid(P, uv, mat)

    def girder(self, m, S, u_of, depth, mat, top=-.36, flange=.5, web=.05):
        f, w, t = flange / 2, web / 2, .035
        o = [(-f, top), (f, top), (f, top - t), (w, top - t), (w, top - depth + t), (f, top - depth + t),
             (f, top - depth), (-f, top - depth), (-f, top - depth + t), (-w, top - depth + t), (-w, top - t), (-f, top - t), (-f, top)]
        u0 = u_of(S)[:, None]
        P = self.pt(S[:, None], u0 + np.array([x for x, _ in o]), np.array([z for _, z in o]))
        per = np.r_[0, np.cumsum(np.hypot(*np.diff(np.array(o), axis=0).T))]
        m.grid(P, np.stack(np.broadcast_arrays(per[None], self.surf.dist(S)[:, None]), -1), mat)


def _pier(d, m, s, under, g, wide=1.4, mat="Concrete", cap=True):
    """Two round columns with a cross-head and bearings. under = depth of the soffit below the deck chord."""
    sf = d.surf
    l, r = float(d.L(s)), float(d.R(s))
    yaw = float(sf.c.lerp(sf.c.yaw, s))
    top = d.pt(s, 0.0, -under)
    gz = g(s, 0.0)
    if top[2] - gz < 1.2:
        return
    half = (l + r) / 2 * .62
    mid = (r - l) / 2
    c = d.pt(s, mid, -under)
    slope = float(d.pt(s, r, 0)[2] - d.pt(s, -l, 0)[2]) / (l + r)
    R = placement(c, yaw, 0, -math.atan(slope))
    if cap:
        for k in (-.7, .7):
            Q = R.copy()
            Q[:3, 3] = c + R[:3, 0] * half * k - R[:3, 2] * .06
            m.box(Q, (.55, .55, .12), "Rubber", .01)
        Q = R.copy()
        Q[:3, 3] = c - R[:3, 2] * (.12 + .55)
        m.box(Q, (half * 2, wide, 1.1), mat, .05)
    n = 1 if half < 2.6 else 2
    for k in ([0.0] if n == 1 else [-.55, .55]):
        p = c + R[:3, 0] * half * k - R[:3, 2] * (1.1 if cap else 0)
        zb = g(s, mid + half * k)
        rad = min(1.1, max(.45, (p[2] - zb) * .035 + .3))
        m.cylinder((p[0], p[1], zb - 1.2), p, rad, rad, mat, 32, cap=False)
        m.cylinder((p[0], p[1], zb - 1.0), (p[0], p[1], zb + .25), rad * 1.9, rad * 1.9, mat, 32)


def _abutment(d, m, s, sign, under, g, mat="Concrete"):
    """Wall below the deck end plus wing walls holding the approach fill. sign +1 = fill is ahead."""
    sf = d.surf
    l, r = float(d.L(s)), float(d.R(s))
    yaw = float(sf.c.lerp(sf.c.yaw, s))
    mid = (r - l) / 2
    c = d.pt(s, mid, -under - .05)
    zb = min(g(s, -l), g(s, r), c[2] - 1.0) - 1.2
    f = np.array([-math.sin(yaw), math.cos(yaw), 0]) * sign
    M = placement(c + f * .45, yaw)
    M[2, 3] = (c[2] + zb) / 2
    m.box(M, (l + r + 2 * FASCIA, 1.1, c[2] - zb), mat, .04)
    N = placement(d.pt(s, mid, -.42) + f * .75, yaw)         # back wall closes the gap behind the bearings
    h = under
    if h > .5:
        N[2, 3] -= h / 2 - .02
        m.box(N, (l + r + 2 * FASCIA, .45, h), mat, .02)
    for e, w in ((-1, l), (1, r)):
        n = 6
        run = max(3.0, min(9.0, (c[2] - zb) * .8))
        S = np.clip(s + sign * np.linspace(.9, run, n), 0, sf.length)
        if abs(S[-1] - S[0]) < .5:
            continue
        S = np.sort(S)
        for a, b in zip(S, S[1:]):
            pa, pb = d.pt(a, e * (w + .16), -.05), d.pt(b, e * (w + .16), -.05)
            dep = lambda q: (c[2] - zb) * (1 - .65 * abs(q - s) / run) + 1
            pa, pb = np.array(pa), np.array(pb)
            za, zc = pa[2] - dep(a), pb[2] - dep(b)
            x = np.array([pb[1] - pa[1], pa[0] - pb[0], 0])
            x = x / np.linalg.norm(x) * .17
            top = [pa - x, pa + x, pb + x, pb - x]
            bot = [np.array([*q[:2], z]) for q, z in zip(top, (za, za, zc, zc))]
            V = top + bot
            L = np.linalg.norm(pb - pa)
            F = [[0, 1, 2, 3], [1, 5, 6, 2], [4, 0, 3, 7], [3, 2, 6, 7], [1, 0, 4, 5]]
            for q in F:
                P = np.array([V[i] for i in q])
                m.add(P, [[0, 0], [.34, 0], [.34, L], [0, L]], np.array([[0, 1, 2, 3]]), mat)


def _supports(a, b, pitch):
    n = max(1, int(round((b - a) / pitch)))
    return np.linspace(a, b, n + 1)


def bridge(surf, b, m, inst, ground=None, s_range=None, lod=0):
    """Add one whole bridge to mesh m. Build it once, not per road chunk."""
    d, g = Deck(surf, b), ground_fn(surf, b, ground)
    a, e = b["s0"], b["s1"]
    if e - a < 1:
        return
    kind = b.get("type", "beam")
    S = stations(surf, a, e, min(lod + 1, 2))
    span = b.get("pier_spacing") or dict(beam=24, box=40, masonry=16).get(kind, 30)
    depth = float(b.get("depth") or dict(beam=1.3, box=max(1.6, span / 20), masonry=.9, arch=.7, suspension=2.4, truss=.9)[kind])
    under = .37
    if kind == "beam":
        d.outline(m, S, [(1, -.37), (-1, -.37)])
        w = float((d.L(S) + d.R(S)).mean())
        n = max(2, int(round(w / 2.6)))
        for k in range(n):
            f = (k + .5) / n
            d.girder(m, S, lambda s, f=f: -d.L(s) + (d.L(s) + d.R(s)) * f, depth, "Steel")
        under = .36 + depth
        for s in np.arange(a + 3, e - 2, 6.0):              # cross frames between girders
            for k in range(n - 1):
                u = [-d.L(s) + (d.L(s) + d.R(s)) * (k + q) / n for q in (.5, 1.5)]
                member(m, d.pt(s, u[0], -.5), d.pt(s, u[1], -.24 - depth), .08, .08, "Steel", .008)
                member(m, d.pt(s, u[1], -.5), d.pt(s, u[0], -.24 - depth), .08, .08, "Steel", .008)
    elif kind == "box":
        d.outline(m, S, [(.98, -.36), (.66, -.62), (.58, -.72), (.47, -depth + .08), (.44, -depth), (-.44, -depth),
                         (-.47, -depth + .08), (-.58, -.72), (-.66, -.62), (-.98, -.36)])
        under = depth
    elif kind in ("arch", "truss", "suspension"):
        d.outline(m, S, [(1, -.37), (-1, -.37)] if kind != "suspension" else
                  [(1, -.37), (.7, -depth + .1), (.64, -depth), (-.64, -depth), (-.7, -depth + .1), (-1, -.37)])
        under = depth if kind == "suspension" else .37
    if kind in ("beam", "box"):
        for s in _supports(a, e, span)[1:-1]:
            _pier(d, m, float(s), under, g)
    elif kind == "arch":
        _arch(d, m, a, e, depth, g)
        under = depth
    elif kind == "truss":
        _truss(d, m, a, e, depth, g, b)
        under = depth
    elif kind == "suspension":
        _suspension(d, m, a, e, g)
    elif kind == "masonry":
        _masonry(d, m, a, e, span, g, float(b.get("pier", 2.2)))
        under = 1.0
    ab = "Stone" if kind == "masonry" else "Concrete"
    _abutment(d, m, a, -1, under, g, ab)
    _abutment(d, m, e, 1, under, g, ab)
    if "rail" not in b or b["rail"]:
        t = b.get("rail") or ("stone" if kind == "masonry" else "rail")
        for side in ("left", "right"):
            own = [q for q in surf.seg.barriers if q.get("side", "right") == side and q.get("s0", 0) < e and q.get("s1", surf.length) > a]
            if own and "rail" not in b:
                continue                                    # the pack already placed a barrier here
            barrier(surf, dict(type=t, side=side, s0=a, s1=e, at="path", offset=0.0 if t == "stone" else .22, sink=False), a, e, m, inst, lod)


def _arch(d, m, a, e, depth, g):
    """Two parabolic concrete ribs, spandrel columns, transverse struts."""
    mid, half = (a + e) / 2, (e - a) / 2
    crown = float(d.pt(mid, 0.0, -depth - .9)[2])
    foot = max(g(a, 0), g(e, 0)) + .8
    lo = max(crown - (e - a) * .32, min(foot, crown - (e - a) * .12))
    S = np.linspace(a, e, max(16, int((e - a) / 1.5)))
    zc = lambda s: crown - (crown - lo) * ((s - mid) / half) ** 2
    for k in (-.62, .62):
        U = np.where(k > 0, d.R(S), d.L(S)) * k
        w = .55
        x0, y0, _ = d.surf.plan(S, U - w)
        x1, y1, _ = d.surf.plan(S, U + w)
        t = .75 + .35 * ((S - mid) / half) ** 2             # rib deepens toward the springing
        zt, zb = zc(S) + t, zc(S) - t
        c = [(x0, y0, zt), (x1, y1, zt), (x1, y1, zb), (x0, y0, zb), (x0, y0, zt)]
        P = np.stack([np.stack(q, -1) for q in c], 1)
        uv = np.stack(np.broadcast_arrays(np.array([0, 1.1, 2.6, 3.7, 5.2])[None], d.surf.dist(S)[:, None]), -1)
        m.grid(P, uv, "Concrete")
        for s in _supports(a, e, 8.0)[1:-1]:
            u = float(np.interp(s, S, U))
            top = d.pt(s, u, -.37)
            z = float(zc(s)) + .7
            if top[2] - z > .5:
                M = placement(((top[0]), top[1], (top[2] + z) / 2), float(d.surf.c.lerp(d.surf.c.yaw, s)))
                m.box(M, (.7, .55, top[2] - z), "Concrete", .03)
    for s in _supports(a, e, 16.0)[1:-1]:
        for dz in ((float(d.pt(s, 0, -.37)[2]) - .3), float(zc(s))):
            p, q = [np.array(d.pt(s, k * float(d.L(s) if k < 0 else d.R(s)), 0)) for k in (-.62, .62)]
            p[2] = q[2] = dz
            member(m, p, q, .5, .6, "Concrete", .03)


def _truss(d, m, a, e, depth, g, b):
    seams = b.get("seams_s") or _supports(a, e, b.get("pier_spacing") or 48)
    for s in seams[1:-1]:
        _pier(d, m, float(s), depth, g)
    H = float(b.get("height", 6.4))
    for s0, s1 in zip(seams, seams[1:]):
        n = max(4, 2 * int(round((s1 - s0) / 12)))
        s = np.linspace(s0 + .15, s1 - .15, n + 1)
        for k in (-1, 1):
            u = np.array([k * (float(d.R(x) if k > 0 else d.L(x)) + .55) for x in s])
            lo, hi = d.pt(s, u, -.55), d.pt(s, u, H)
            for i in range(n):
                member(m, lo[i], lo[i + 1], .32, .42, "Steel")
                if 0 < i < n - 1:
                    member(m, hi[i], hi[i + 1], .32, .36, "Steel")
                # inclined end posts, then Warren diagonals
                p, q = (lo[i], hi[i + 1]) if i % 2 == 0 else (hi[i], lo[i + 1])
                member(m, p, q, .28 if i in (0, n - 1) else .22, .34 if i in (0, n - 1) else .24, "Steel")
                if i:
                    member(m, lo[i], hi[i], .18, .2, "Steel")
                    f = hi[i + 1] - hi[i] if i < n else hi[i] - hi[i - 1]
                    yaw = math.atan2(-f[0], f[1])
                    for P in (lo[i], hi[i]):                # gusset plates
                        for o in (-.17, .17):
                            M = placement(P, yaw)
                            M[:3, 3] = P + M[:3, 0] * o
                            m.box(M, (.014, .9, .7), "Steel", .004)
        for i in range(n + 1):                              # floor beams and top laterals
            l, r = -float(d.L(s[i])) - .55, float(d.R(s[i])) + .55
            member(m, d.pt(s[i], l, -.62), d.pt(s[i], r, -.62), .25, .5, "Steel")
            if 0 < i < n:
                member(m, d.pt(s[i], l, H), d.pt(s[i], r, H), .2, .28, "Steel")
                if i < n - 1:
                    l1, r1 = -float(d.L(s[i + 1])) - .55, float(d.R(s[i + 1])) + .55
                    member(m, d.pt(s[i], l, H), d.pt(s[i + 1], r1, H), .12, .12, "Steel")
                    member(m, d.pt(s[i], r, H), d.pt(s[i + 1], l1, H), .12, .12, "Steel")


def _suspension(d, m, a, e, g):
    t0, t1 = a + (e - a) * .22, e - (e - a) * .22
    H = max(18.0, (t1 - t0) * .11 + 6)
    for s in (t0, t1):
        yaw = float(d.surf.c.lerp(d.surf.c.yaw, s))
        for k in (-1, 1):
            u = k * (float(d.R(s) if k > 0 else d.L(s)) + 1.6)
            top, z0 = d.pt(s, u, H), g(s, u) - 1.5
            for f0, f1, w in ((0, .5, 2.6), (.5, .82, 2.2), (.82, 1, 1.9)):
                za, zb = z0 + (top[2] - z0) * f0, z0 + (top[2] - z0) * f1
                m.box(placement((top[0], top[1], (za + zb) / 2), yaw), (w * .8, w, zb - za), "Concrete", .12)
            m.box(placement((top[0], top[1], top[2] + .35), yaw), (1.9, 2.4, .7), "Steel", .06)
            m.box(placement((top[0], top[1], z0 + 1.6), yaw), (5.0, 6.0, 3.2), "Concrete", .15)
        for z in (-3.4, H * .55, H - 2):
            l, r = float(d.L(s)) + 1.6, float(d.R(s)) + 1.6
            member(m, d.pt(s, -l, z), d.pt(s, r, z), 1.4, 1.8, "Concrete", .1)
    for k in (-1, 1):
        def cable(s):
            mid = (t0 + t1) / 2
            c = np.where((s >= t0) & (s <= t1), 2.4 + (H - 2.0) * ((s - mid) / (t1 - mid)) ** 2,
                         np.where(s < t0, .3 + (H + .1) * ((s - a) / (t0 - a)) ** 1.25, .3 + (H + .1) * ((e - s) / (e - t1)) ** 1.25))
            return c
        S = np.linspace(a, e, max(40, int((e - a) / 5)))
        U = k * (np.where(k > 0, d.R(S), d.L(S)) + .75)
        C = d.pt(S, U, cable(S))
        T = np.gradient(C, axis=0)
        T /= np.linalg.norm(T, axis=1)[:, None]
        X = np.cross(T, [0, 0, 1.0])
        X /= np.linalg.norm(X, axis=1)[:, None]
        Yv = np.cross(X, T)
        an = np.linspace(0, -2 * np.pi, 17)
        P = C[:, None] + .24 * (np.cos(an)[None, :, None] * X[:, None] + np.sin(an)[None, :, None] * Yv[:, None])
        m.grid(P, np.stack(np.broadcast_arrays(-an[None] * .24, d.surf.dist(S)[:, None]), -1), "Steel")
        for s in np.arange(a + 8, e - 6, 8.0):
            if min(abs(s - t0), abs(s - t1)) < 3:
                continue
            u = k * (float(d.R(s) if k > 0 else d.L(s)) + .75)
            p, q = d.pt(s, u, -.3), d.pt(s, u, float(cable(np.array(s))) - .15)
            if q[2] - p[2] > .6:
                m.cylinder(p, q, .035, .035, "Steel", 8, cap=False)
                m.box(placement(p, 0), (.3, .3, .35), "Steel", .02)


def _masonry(d, m, a, e, span, g, pier):
    """Round-arched stone viaduct: spandrel walls, barrel soffits, projecting ring stones, piers with imposts."""
    sup = _supports(a, e, span)
    d.outline(m, stations(d.surf, a, e, 1), [(1, -.37), (-1, -.37)], "Stone")
    lat = d.surf
    for i, (s0, s1) in enumerate(zip(sup, sup[1:])):
        p0, p1 = s0 + pier / 2, s1 - pier / 2
        r = (p1 - p0) / 2
        c = (p0 + p1) / 2
        lim = float(d.pt(c, 0.0, -1.05)[2])
        low = min(g(p0, 0), g(p1, 0))
        rise = min(r, max(r * .35, (lim - low) * .6))
        spring = lim - rise
        th = np.linspace(np.pi, 0, 33)
        S = c + r * np.cos(th)
        Z = spring + rise * np.sin(th)
        l, rr = d.L(S), d.R(S)
        xl, yl, _ = lat.plan(S, -l - .1)
        xr, yr, _ = lat.plan(S, rr + .1)
        P = np.stack([np.stack([xl, yl, Z], -1), np.stack([xr, yr, Z], -1)], 1)
        arc = np.r_[0, np.cumsum(np.hypot(np.diff(S), np.diff(Z)))]
        W = (l + rr)[:, None] * np.array([0, 1.0])
        m.grid(P, np.stack(np.broadcast_arrays(W, arc[:, None]), -1), "Stone", flip=True)
        for k in (-1, 1):
            o = (rr if k > 0 else l) + .1
            top = d.pt(S, k * o, -.36)
            x, y, _ = lat.plan(S, k * o)
            wall = np.stack([top, np.stack([x, y, Z], -1)], 1)
            uvw = np.stack([np.broadcast_to(lat.dist(S)[:, None], (33, 2)), wall[..., 2]], -1)
            m.grid(wall, uvw, "Stone", flip=k < 0)
            # ring stones stand 5 cm proud
            nS, nZ = np.cos(th) * rise, np.sin(th) * r      # outward normal of the ellipse
            q = np.hypot(nS, nZ)
            So, Zo = S + nS / q * .55, Z + nZ / q * .55
            Zo = np.minimum(Zo, top[:, 2] - .02)
            def ring(sv, zv, out):
                X, Yv, _ = lat.plan(sv, k * (o + out))
                return np.stack([X, Yv, zv], -1)
            P = np.stack([ring(So, Zo, -.01), ring(So, Zo, .05), ring(S, Z, .05), ring(S, Z, -.01)], 1)
            uvr = np.stack(np.broadcast_arrays(np.array([0, .06, .61, .67])[None], arc[:, None]), -1)
            m.grid(P, uvr, "Stone", flip=k < 0)
        for s, on in ((s0, i > 0),):                        # pier shared with the previous arch
            if on:
                _stone_pier(d, m, s, pier, spring, g)
        for s, x in ((s0, p0), (s1, p1)):                   # wall above each half pier
            lo, hi = sorted((s, x))
            q = np.array([lo, hi])
            for k in (-1, 1):
                o = (d.R(q) if k > 0 else d.L(q)) + .1
                top = d.pt(q, k * o, -.36)
                bot = top.copy()
                bot[:, 2] = spring - .01
                w = np.stack([top, bot], 1)
                m.grid(w, np.stack([np.broadcast_to(lat.dist(q)[:, None], (2, 2)), w[..., 2]], -1), "Stone", flip=k < 0)


def _stone_pier(d, m, s, pier, spring, g):
    l, r = float(d.L(s)), float(d.R(s))
    mid, w = (r - l) / 2, l + r + .2
    yaw = float(d.surf.c.lerp(d.surf.c.yaw, s))
    c = d.pt(s, mid, 0.0)
    zb = min(g(s, -l), g(s, r)) - 1.0
    if spring - zb < .3:
        return
    m.box(placement((c[0], c[1], (spring + zb) / 2), yaw), (w, pier, spring - zb), "Stone", .03)
    m.box(placement((c[0], c[1], spring - .16), yaw), (w + .24, pier + .24, .30), "Stone", .04)
    m.box(placement((c[0], c[1], zb + .8), yaw), (w + .7, pier + .7, 1.6), "Stone", .06)
