"""Wear that a road collects over the years, as thin geometry on the road mesh. numpy only (no bpy).
Every piece carries the SAME asphalt material as the road below it plus one feathered attribute (tar, crack, rub, tone), so the texture runs
through without an edge, nothing is transparent and a material that ignores the attributes simply shows none of it.
Pieces stay sharp at any distance, are placed once per lap (no repetition) and never enter the shared link section."""
import math
import numpy as np

# height above the road (m). Paint lies at .002, patches at PATCH_H.
Z = dict(panel=.0005, rub=.0009, tar=.0027, crack=.0031, edge=.0022)

# pieces per 100 m of road (cracks, tar, spots: per lane). litter: stones, leaves, weeds per metre of edge.
BASE = dict(tar_long=.9, tar_cross=.8, crack_long=.8, crack_cross=.8, net=.45, cut=.5, panel=.45, cover=0.0, skid=.6, spot=3.0,
            stones=5.0, leaves=.6, weeds=.8, spill=1.0)
DENSITY = dict(
    amalfi=dict(tar_long=.5, tar_cross=.4, crack_long=1.3, crack_cross=1.1, net=.9, cut=1.1, panel=.7, cover=.5, skid=.9, stones=6, leaves=1.2, weeds=1.4),
    miami=dict(tar_long=1.0, tar_cross=.9, crack_long=.6, crack_cross=.7, net=.3, cut=.6, panel=.5, cover=.6, skid=1.0, spot=5, stones=2, leaves=.8, weeds=.4),
    dubai=dict(tar_long=.35, tar_cross=.35, crack_long=.2, crack_cross=.2, net=.05, cut=.25, panel=.5, cover=.2, skid=1.8, spot=4, stones=1.5, leaves=0, weeds=0),
    alps=dict(tar_long=1.7, tar_cross=1.5, crack_long=.7, crack_cross=.6, net=.4, cut=.3, panel=.5, stones=6, leaves=.3, weeds=.7),
    norway=dict(tar_long=1.2, tar_cross=1.2, crack_long=.9, crack_cross=.9, net=.6, cut=.3, panel=.6, stones=7, leaves=.2, weeds=.6),
    iceland=dict(tar_long=.5, tar_cross=.6, crack_long=.7, crack_cross=.7, net=.4, cut=.15, panel=.6, skid=.4, stones=10, leaves=0, weeds=.3, spill=1.5),
    elysium=dict(tar_long=.5, tar_cross=.4, crack_long=.7, crack_cross=.5, net=.3, cut=.1, panel=.3, skid=.4, spot=1.5, stones=5, leaves=1.0, weeds=1.6),
    nocturne=dict(tar_long=1.4, tar_cross=1.2, crack_long=.9, crack_cross=.9, net=.6, cut=1.2, panel=.6, cover=1.0, skid=1.4, spot=6, stones=2, leaves=.8, weeds=.2),
    newyork=dict(tar_long=1.4, tar_cross=1.3, crack_long=1.0, crack_cross=1.0, net=.8, cut=1.6, panel=.7, cover=1.4, skid=1.4, spot=7, stones=2, leaves=.6, weeds=.1),
    tokyo=dict(tar_long=.5, tar_cross=.4, crack_long=.3, crack_cross=.3, net=.1, cut=1.0, panel=.7, cover=1.2, skid=.6, spot=3, stones=1, leaves=.4, weeds=.1))


def _wander(rng, n, step, amp, corr):
    """Smooth random line: n values `step` metres apart, `amp` high, octaves from `corr` downwards."""
    x, y = np.arange(n) * step, np.zeros(n)
    while corr > step * 2.5 and amp > .002:
        k = max(4, int(x[-1] / corr) + 4)
        y += np.interp(x / corr + rng.random(), np.arange(k), rng.uniform(-amp, amp, k))
        corr, amp = corr * .42, amp * .55
    return y


def plan(surf, slug=""):
    """All pieces of one segment or lap: list of dicts with s0, s1 (extent) and what `build` needs. Deterministic in the segment's seed."""
    seg, L = surf.seg, surf.length
    if hasattr(surf, "_wear_plan"):
        return surf._wear_plan
    out, own = [], getattr(seg, "wear", None)
    lv = own if isinstance(own, dict) else dict(level=1.0 if own is None else float(own))
    D = dict(BASE, **DENSITY.get(slug, {}))
    D.update({k: v for k, v in lv.items() if k in D})
    g = 2.0 * float(lv.get("level", 1.0))
    rng = np.random.default_rng(int(seg.seed) * 7 + 991)
    lat = surf.c.lerp
    lanes = [q for q in surf.strips if q["kind"] == "lane"]
    conc = seg.surface == "concrete"
    N = lambda k, m=1: int(rng.poisson(D[k] * g * L / 100 * m))
    pick = lambda n: rng.uniform(0, L, n) if seg.loop else rng.uniform(3, max(4, L - 3), n)
    lo, hi = surf.strips[0], surf.strips[-1]

    def line(kind, S, U, w, **kw):
        out.append(dict(kind=kind, s=np.asarray(S, float), u=np.asarray(U, float), w=w, s0=float(np.min(S)) - .3, s1=float(np.max(S)) + .3, **kw))

    def along(kind, s, u, n, w, amp, corr):
        k = max(8, int(n / .09))
        S = s + np.arange(k) * .09
        main = u + _wander(rng, k, .09, amp, corr)
        line(kind, S, main, w)
        for _ in range(rng.poisson(n / 14)):                # side branches leave at a flat angle and turn across
            i, m = int(rng.integers(k)), int(rng.integers(6, 26))
            t = np.arange(m) * .07
            line(kind, S[i] + t * rng.uniform(-.7, .7), main[i] + rng.choice([-1, 1]) * t + _wander(rng, m, .07, .05, .7), w * .8)

    def across(kind, s, w):
        a, b = float(lat(lo["L"], s)) - .2, float(lat(hi["R"], s)) + .2
        if b - a < 2:
            return
        part = rng.random()                                 # most cracks end somewhere in the road
        if part < .35:
            a = rng.uniform(a, b - 1.2)
        elif part < .7:
            b = rng.uniform(a + 1.2, b)
        k = max(6, int((b - a) / .07))
        U = np.linspace(a, b, k)
        line(kind, s + (U - a) * rng.normal(0, .10) + _wander(rng, k, .07, .20, 2.6), U, w)

    for q in lanes:
        edge = lambda s: (float(lat(q["L"], s)), float(lat(q["R"], s)))
        for kind, key, w in (("tar", "tar_long", .075), ("crack", "crack_long", .022)):
            for s in pick(N(key) if not conc else 0):
                l, r = edge(s)
                if r - l < 2:
                    continue
                where = rng.random()                        # paving joint at the lane edge, or outside of a wheel track
                m = (l + r) / 2
                u = l + rng.uniform(.03, .16) if where < .45 else m + rng.choice([-1.08, -.45, .45, 1.08]) + rng.normal(0, .08)
                along(kind, s, u, float(np.clip(rng.lognormal(2.7, .7), 4, 70)), w * rng.uniform(.75, 1.3), .035 if where < .45 else .13, 3.5)
        for s in pick(N("net")):                            # crazed area in a wheel track: jittered grid with missing edges
            l, r = edge(s)
            if r - l < 2 or conc:
                continue
            c, n, m = rng.uniform(.10, .17), int(rng.integers(10, 34)), int(rng.integers(4, 7))
            gs, gu = np.meshgrid(np.arange(n) * c, np.arange(m) * c, indexing="ij")
            gs = s + gs + rng.uniform(-.42, .42, gs.shape) * c
            gu = (l + r) / 2 + rng.choice([-.8, .8]) + gu - m * c / 2 + rng.uniform(-.42, .42, gu.shape) * c
            f = np.sin(np.linspace(0, np.pi, n))[:, None] * np.sin(np.linspace(.5, np.pi - .5, m))[None] ** .5
            E = [((i, j), (i + di, j + dj)) for i in range(n) for j in range(m) for di, dj in ((1, 0), (0, 1))
                 if i + di < n and j + dj < m and rng.random() < .25 + .75 * f[i, j]]
            out.append(dict(kind="net", s0=float(gs.min()) - .1, s1=float(gs.max()) + .1, w=.013,
                            a=np.array([[gs[p], gu[p]] for p, _ in E]).reshape(-1, 2), b=np.array([[gs[p], gu[p]] for _, p in E]).reshape(-1, 2)))
        for s in pick(N("spot")):                           # oil drops where cars wait: small, in the middle of the lane
            l, r = edge(s)
            if r - l > 2:
                out.append(dict(kind="spot", s=s, u=(l + r) / 2 + rng.normal(0, .22), r=float(np.clip(rng.lognormal(-2.4, .6), .03, .32)),
                                k=rng.uniform(.35, .95), seed=int(rng.integers(1 << 30)), s0=s - 1, s1=s + 1))
        # tyre marks: more in bends and before stop lines
        x = np.linspace(0, L, 400, endpoint=False)
        p = .25 + 60 * np.abs(lat(surf.c.kappa, x))
        for mk in seg.marks if isinstance(getattr(seg, "marks", None), list) else []:
            if mk.get("type") in ("stop_line", "crosswalk") and "s" in mk:
                p = p + 6 * np.exp(-((x - mk["s"] + 9 * q["dir"]) / 9) ** 2)
        for s in rng.choice(x, N("skid"), p=p / p.sum()) + rng.uniform(0, L / 400, 1):
            l, r = edge(s)
            if r - l < 2.2:
                continue
            n = float(np.clip(rng.lognormal(2.5, .6), 4, 42))
            S = s + np.arange(int(n / .35)) * .35
            dr = _wander(rng, len(S), .35, .16, 11.0) + (S - s) * rng.normal(0, .007)
            m, k = (l + r) / 2 + rng.normal(0, .16), rng.uniform(.35, 1.0)
            for o in ((-.79, .79) if rng.random() < .75 else (rng.choice([-.79, .79]),)):
                line("rub", S, m + o + dr, rng.uniform(.19, .27), k=k * rng.uniform(.6, 1))
    for key, kind, w in (("tar_cross", "tar", .07), ("crack_cross", "crack", .022)):
        for s in pick(N(key) if not conc else 0):
            across(kind, s, w * rng.uniform(.75, 1.25))
    if conc:                                                # sawn joints with rubbery filler; some have been sealed again
        p = surf.period(4.6)
        for i in range(int(L / p)):
            s = (i + .5) * p
            a, b = float(lat(lo["L"], s)) - .3, float(lat(hi["R"], s)) + .3
            U = np.arange(a, b, .12)
            line("tar" if rng.random() < .3 else "crack", s + 0 * U + _wander(rng, len(U), .12, .004, 1.0), U, .05 if rng.random() < .3 else .024)
    taken = [(p["s0"] - .5, p["s1"] + .5) for p in surf.patches]
    free = lambda a, b: not any(a < y and b > x for x, y in taken)
    for s in pick(N("cut")):                                # trench across the road or one lane, filled and sealed
        w = rng.choice([.45, .6, .9])
        a, b = float(lat(lo["L"], s)) - .25, float(lat(hi["R"], s)) + .25
        if rng.random() < .5 and len(lanes) > 1:
            q = lanes[int(rng.integers(len(lanes)))]
            a, b = float(lat(q["L"], s)) + .05, float(lat(q["R"], s)) - .05
        if b - a > 1.5 and free(s, s + w) and 1 < s < L - 2:
            taken.append((s - .5, s + w + .5))
            out.append(dict(kind="panel", s0=s, s1=s + w, a=a, b=b, lane=None, fresh=rng.random() < .55, tone=rng.uniform(-.30, .22), seal=.05))
    for s in pick(N("panel")):                              # one lane resurfaced for a while
        q, n = lanes[int(rng.integers(len(lanes)))], float(np.clip(rng.lognormal(3.4, .7), 9, 130))
        if s + n < L - 2 and s > 1 and free(s, s + n):
            taken.append((s - .5, s + n + .5))
            out.append(dict(kind="panel", s0=s, s1=s + n, lane=q, inset=rng.uniform(.0, .10), fresh=rng.random() < .30, tone=rng.choice([-1, 1]) * rng.uniform(.12, .32), seal=.035))
    for s in pick(N("cover")):
        q = lanes[int(rng.integers(len(lanes)))]
        l, r = float(lat(q["L"], s)), float(lat(q["R"], s))
        if r - l > 2 and free(s - .6, s + .6):
            big = rng.random() < .7
            out.append(dict(kind="cover", s=s, u=(l + r) / 2 + rng.normal(0, .35), r=.33 if big else .11, s0=s - .6, s1=s + .6, turn=rng.uniform(0, 6.28)))
    if seg.loop:                                            # a piece that runs over the seam is drawn at both ends of the lap
        out += [dict(q, lap=1) for q in out if q["s1"] > L] + [dict(q, lap=-1) for q in out if q["s0"] < 0]
    surf._wear_plan, surf._wear_density = out, D
    return out


# ------------------------------------------------------------------ geometry on the road mesh
class _Sheet:
    """Fast lookup of points on the tessellated road (same surface as Grid.pts, for arrays of stations)."""

    def __init__(self, surf, g):
        self.surf, self.g = surf, g

    def pts(self, s, u, dz=0.0):
        g, s, u = self.g, np.ravel(s), np.ravel(u)
        i = np.clip(np.searchsorted(g.S, s, side="right") - 1, 0, len(g.S) - 2)
        t = ((s - g.S[i]) / (g.S[i + 1] - g.S[i]))[:, None]
        U = g.U[i] * (1 - t) + g.U[i + 1] * t
        j = np.clip((U <= u[:, None]).sum(1) - 1, 0, U.shape[1] - 2)
        k = np.arange(len(s))
        x = ((u - U[k, j]) / np.maximum(U[k, j + 1] - U[k, j], 1e-9))[:, None]
        P = lambda a: g.P[a, j] * (1 - x) + g.P[a, j + 1] * x
        out = P(i) * (1 - t) + P(i + 1) * t
        out[:, 2] += dz
        return out


def _base(surf, s):
    import road_mesh as rm
    b = rm.SURF_MAT.get(surf.seg.surface, "AsphaltWorn")
    return b


def _add(m, sh, S, U, dz, mat, at, flip=False):
    """Grid of points (S, U: ni x nj, i forward, j right)."""
    import road_mesh as rm
    surf = sh.surf
    P = sh.pts(S, U, dz).reshape(*S.shape, 3)
    A = rm.surface_attrs(surf, S, U)
    A.update(at)
    uv = np.stack([U, surf.dist(S.ravel()).reshape(S.shape)], -1)
    m.grid(P, uv, mat, A, surf.normal_su(S, U, patches=False), flip=flip)


def ribbon(m, sh, s, u, w, name, dz, mat, k=1.0, taper=.5):
    """Feathered strip along a line. The attribute is 0 at both rims and `k` in the middle; the material finds the ragged edge."""
    if len(s) < 2:
        return
    ds, du = np.gradient(s), np.gradient(u)
    n = np.maximum(np.hypot(ds, du), 1e-6)
    x = np.array([-1.0, -.45, .45, 1.0])
    run = np.minimum(np.arange(len(s)), np.arange(len(s))[::-1]) * n
    f = np.clip(run / taper, 0, 1) ** .6
    hw = (w / 2 * (.35 + .65 * f))[:, None] * x
    S, U = s[:, None] - (du / n)[:, None] * hw, u[:, None] + (ds / n)[:, None] * hw
    S = np.clip(S, sh.g.a, sh.g.b)
    a = np.array([0, 1.0, 1.0, 0]) * (np.asarray(k) * f)[:, None]
    _add(m, sh, S, U, dz, mat, {name: a})


def _blocked(surf, s):
    """Stations where nothing is drawn: the shared link section, bridge joints and open grates look after themselves."""
    return surf.c.lerp(surf.link, s) > .001


def build(surf, g, m, slug=""):
    """Add every piece that touches this chunk's grid to Mesh m."""
    import road_mesh as rm
    sh, L, a, b = _Sheet(surf, g), surf.length, g.a, g.b
    base = _base(surf, a)
    joints = [s for s in rm.joint_list(surf) if a - 1 < s < b + 1]
    for q in plan(surf, slug):
        off = -q.get("lap", 0) * L
        s0, s1 = q["s0"] + off, q["s1"] + off
        if s1 <= a or s0 >= b or _blocked(surf, np.clip([s0, s1], 0, L)).any() or any(s0 < j + .1 and s1 > j - .1 for j in joints):
            continue
        kind = q["kind"]
        if kind in ("tar", "crack", "rub"):
            s = q["s"] + off
            ok = (s >= a) & (s <= b) & (q["u"] < surf.c.lerp(surf.side_t["right"]["cum"][1], s) - .02) & (q["u"] > -surf.c.lerp(surf.side_t["left"]["cum"][1], s) + .02)
            # sealed or dug-up places hide what was there before
            for p in surf.patches:
                ok &= ~((s > p["s0"] - .02) & (s < p["s1"] + .02) & (q["u"] > p["u0"] - .02) & (q["u"] < p["u1"] + .02))
            for i, j in _runs(ok):
                ribbon(m, sh, s[i:j], q["u"][i:j], q["w"], kind, Z[kind], base, q.get("k", 1.0), 2.5 if kind == "rub" else .25)
        elif kind == "net":
            A, B = q["a"] + [off, 0], q["b"] + [off, 0]
            ok = (np.minimum(A[:, 0], B[:, 0]) > a) & (np.maximum(A[:, 0], B[:, 0]) < b)
            A, B = A[ok], B[ok]
            if len(A):
                _segments(m, sh, A, B, q["w"], base)
        elif kind == "spot" and a < s0 + .5 and s1 - .5 < b:
            rng = np.random.default_rng(q["seed"])
            t = np.linspace(0, 2 * np.pi, 15)
            r = q["r"] * (1 + .25 * np.sin(t * 2 + rng.uniform(0, 6)) + .15 * np.sin(t * 3 + rng.uniform(0, 6)))
            rr = np.array([0.02, .55, 1.0])[:, None] * r
            _add(m, sh, q["s"] + off + np.cos(t) * rr * 1.5, q["u"] + np.sin(t) * rr, Z["rub"] + .0002, base,
                 dict(rub=np.array([1.0, .8, 0.0])[:, None] * q["k"] * np.ones(15), oil=np.ones(rr.shape)))
        elif kind == "panel":
            _panel(m, sh, q, max(s0, a), min(s1, b), s0 >= a, s1 <= b, base)
        elif kind == "cover" and s0 > a and s1 < b:
            _cover(m, sh, q, off, base)


def _runs(ok):
    d = np.diff(np.r_[0, ok.astype(int), 0])
    return [(i, j) for i, j in zip(np.where(d == 1)[0], np.where(d == -1)[0]) if j - i > 2]


def _segments(m, sh, A, B, w, mat):
    import road_mesh as rm
    d = B - A
    n = np.stack([-d[:, 1], d[:, 0]], 1) / np.maximum(np.linalg.norm(d, axis=1), 1e-6)[:, None] * w / 2
    x = np.array([-1, 0, 1.0])
    P = np.stack([A[:, None] + n[:, None] * x[:, None], B[:, None] + n[:, None] * x[:, None]], 1).reshape(-1, 2)
    k = len(A)
    V = sh.pts(P[:, 0], P[:, 1], Z["crack"])
    at = rm.surface_attrs(sh.surf, P[:, 0], P[:, 1])
    at["crack"] = np.tile([0, 1.0, 0], 2 * k)
    i = np.arange(k)[:, None] * 6
    F = np.concatenate([i + [0, 1, 4, 3], i + [1, 2, 5, 4]])
    m.add(V, np.stack([P[:, 1], sh.surf.dist(P[:, 0])], -1), F, mat, at, sh.surf.normal_su(P[:, 0], P[:, 1], patches=False))


def _panel(m, sh, q, a, b, start, end, base):
    if b - a < .05:
        return
    surf, g = sh.surf, sh.g
    S = np.unique(np.r_[a, g.S[(g.S > a + .003) & (g.S < b - .003)], b])
    if q["lane"] is not None:
        l, r = surf.c.lerp(q["lane"]["L"], S) + q["inset"], surf.c.lerp(q["lane"]["R"], S) - q["inset"]
    else:
        l, r = np.full(len(S), q["a"]), np.full(len(S), q["b"])
    if (r - l).min() < .5:
        return
    U = l[:, None] + (r - l)[:, None] * np.linspace(0, 1, max(4, int((r - l).max() / .125) + 1))
    SS = np.broadcast_to(S[:, None], U.shape)
    P = lambda dz: sh.pts(SS, U, dz)
    mat = "PatchAsphalt" if q["fresh"] and base != "RoadConcrete" else base
    _add(m, sh, SS, U, Z["panel"], mat, dict(tone=np.full(U.shape, 0.0 if mat == "PatchAsphalt" else q["tone"])))
    w = q["seal"]
    for e, uu in ((l, l), (r, r)):
        n = max(3, int((b - a) / .25))
        s = np.linspace(a, b, n)
        ribbon(m, sh, s, np.interp(s, S, uu) + _wander(np.random.default_rng(int(q["s0"] * 97)), n, (b - a) / (n - 1), .008, 1.5), w, "tar", Z["tar"], base, .9, .02)
    for on, s in ((start, a), (end, b)):
        if on:
            i = 0 if s == a else -1
            u = np.linspace(l[i], r[i], max(4, int((r[i] - l[i]) / .12)))
            ribbon(m, sh, np.clip(s + _wander(np.random.default_rng(int(s * 53)), len(u), .12, .01, 1.0), g.a, g.b), u, w * 1.5, "tar", Z["tar"], base, 1.0, .02)


def _cover(m, sh, q, off, base):
    """Cast cover with a cast pattern in its frame, inside a ring of darker fill."""
    s, u, r = q["s"] + off, q["u"], q["r"]
    t = np.linspace(0, 2 * np.pi, 33)
    ring = lambda rad: (s + np.cos(t) * rad[:, None], u + np.sin(t) * rad[:, None])
    S, U = ring(np.array([r * .9, r + .05, r + .12, r + .16]))
    _add(m, sh, S, U, Z["tar"], base, dict(tar=np.array([1.0, 1.0, .75, 0])[:, None] * np.ones(33)))
    for r0, r1, z in ((.004, r * .86, .0032), (r * .885, r, .0045)):
        S, U = ring(np.linspace(r0, r1, 3))
        _add(m, sh, S, U, z, "CastIron", {})
    o = sh.pts([s], [u], .0036)[0]
    X, Y = sh.pts([s], [u + .1])[0] - sh.pts([s], [u])[0], sh.pts([s + .1], [u])[0] - sh.pts([s], [u])[0]
    X, Y = X / np.linalg.norm(X), Y / np.linalg.norm(Y)
    c, d = math.cos(q["turn"]), math.sin(q["turn"])
    X, Y = X * c + Y * d, Y * c - X * d
    M = np.eye(4)
    M[:3, 0], M[:3, 1], M[:3, 2] = X, Y, np.cross(X, Y)
    p = r / 5.5
    for i in range(-5, 6):
        for j in range(-5, 6):
            if math.hypot(i, j) * p < r * .80:
                T = M.copy()
                T[:3, 3] = o + X * i * p + Y * j * p
                k = (p * .72, p * .28, .005) if (i + j) % 2 else (p * .28, p * .72, .005)
                m.box(T, k, "CastIron")


# ------------------------------------------------------------------ edges: gravel spill, stones, leaves, weeds
def edges(surf, g, m, slug=""):
    """What collects at the rim: soil that spills over a broken asphalt edge, grit, leaves and weeds. Skips bores, decks and the link section."""
    plan(surf, slug)
    D, sh, L = surf._wear_density, _Sheet(surf, g), surf.length
    lvl = getattr(surf.seg, "wear", None)
    lvl = float(lvl.get("level", 1)) if isinstance(lvl, dict) else 1.0 if lvl is None else float(lvl)
    if lvl <= 0:
        return
    rng = np.random.default_rng(int(surf.seg.seed) * 13 + int(g.a * 10) + 5)
    for side, sg in (("left", -1), ("right", 1)):
        t = surf.side_t[side]
        cum = lambda s: [surf.c.lerp(q, s) for q in t["cum"]]
        s = np.arange(g.a, g.b + 1e-6, .11)
        s = np.r_[s, g.b] if g.b - s[-1] > .02 else s
        lane, shd, gut, kerb, path, verge = cum(s)
        openair = (surf.c.lerp(surf.tunnel_w, s) < .3) & (surf.c.lerp(surf.link, s) < .001) & ~surf.bridge_mask(s)
        soft = (kerb - gut < .01) & (path - kerb < .05) & (verge - path > .2) & openair
        fade = np.clip(np.minimum(s - g.a, g.b - s) / .6, 0, 1)     # chunks meet on the clean edge line
        gap = np.maximum(shd - lane, 0) + np.maximum(gut - shd, 0)
        for i, j in _runs(soft):
            x = s[i:j]
            n = len(x)
            v = np.clip(.10 + _wander(rng, n, .11, .13, 7.0) + rng.normal(0, .010, n), .012, .42) * D["spill"] * min(lvl, 1.5)
            v = np.minimum(v, gap[i:j] * .8 + .015) * fade[i:j]
            e = gut[i:j]
            U = np.stack([e - v, e - v * .5, e + .02, e + .10], 1) * sg
            S = np.repeat(x[:, None], 4, 1)
            hump = np.array([.0, .010, .012, .0])
            if sg < 0:
                U, hump = U[:, ::-1], hump[::-1]
            P = sh.pts(S, U).reshape(n, 4, 3)
            P[..., 2] += Z["edge"] + hump * np.clip(v / .1, 0, 1)[:, None]
            m.grid(P, np.stack([U, surf.dist(S.ravel()).reshape(S.shape)], -1), "Verge", {})
        ok = openair & (verge - lane > .15)
        run = float(ok.sum()) * .11
        if run < 1:
            continue
        S_ok = s[ok]
        # stones: 5 to 25 mm, thick at the rim, thinning out over the shoulder
        n = rng.poisson(D["stones"] * lvl * run)
        q = rng.choice(S_ok, n) + rng.uniform(0, .1, n)
        c = cum(np.minimum(q, g.b))
        rim = np.where(c[2] - c[1] > .05, c[2] - .03, c[2])
        u = sg * (rim - np.abs(rng.normal(0, .16, n)) - rng.exponential(.06, n) + .04)
        _stones(m, sh, np.minimum(q, g.b), u, rng, .0045 + .009 * rng.random(n) ** 3)
        n = rng.poisson(D["leaves"] * lvl * run)
        q = rng.choice(S_ok, n) + rng.uniform(0, .1, n)
        c = cum(np.minimum(q, g.b))
        _leaves(m, sh, np.minimum(q, g.b), sg * (c[2] - .02 - rng.exponential(.12, n)), rng)
        n = rng.poisson(D["weeds"] * lvl * run / 7)          # weeds stand in groups
        q = np.clip(np.repeat(rng.choice(S_ok, n), 9) + rng.normal(0, .45, n * 9), g.a, g.b)
        n = len(q)
        c = cum(q)
        _weeds(m, sh, q, sg * (c[2] + np.where(c[3] - c[2] > .01, -.015, .03 + .05 * rng.random(n))), rng)


def _stones(m, sh, s, u, rng, r):
    n = len(s)
    if not n:
        return
    O = np.array([[1, 0, 0], [0, 1, 0], [-1, 0, 0], [0, -1, 0], [0, 0, 1], [0, 0, -.4]], float)
    F = np.array([[0, 1, 4], [1, 2, 4], [2, 3, 4], [3, 0, 4]])
    V = O * (r[:, None, None] * rng.uniform(.6, 1.3, (n, 6, 1)))
    a = rng.uniform(0, 6.28, n)
    c, d = np.cos(a)[:, None], np.sin(a)[:, None]
    V = np.stack([V[..., 0] * c - V[..., 1] * d, V[..., 0] * d + V[..., 1] * c, V[..., 2] * .8], -1) + sh.pts(s, u, .003)[:, None]
    m.add(V, np.stack([np.repeat(u, 6), np.repeat(s, 6)], -1), (F + np.arange(n)[:, None, None] * 6).reshape(-1, 3), "Grit")


def _leaves(m, sh, s, u, rng):
    n = len(s)
    if not n:
        return
    x = np.array([[-1, 0, .10], [0, -.42, .02], [1, 0, .16], [0, .42, .04]]) * (rng.uniform(.016, .038, n)[:, None, None])
    a = rng.uniform(0, 6.28, n)
    c, d = np.cos(a)[:, None], np.sin(a)[:, None]
    V = np.stack([x[..., 0] * c - x[..., 1] * d, x[..., 0] * d + x[..., 1] * c, x[..., 2] * rng.uniform(.3, 2.0, (n, 1))], -1) + sh.pts(s, u, .004)[:, None]
    m.add(V, np.stack([np.repeat(u, 4), np.repeat(s, 4)], -1), np.arange(4 * n).reshape(n, 4), "Leaf")


def _weeds(m, sh, s, u, rng, blades=11):
    n = len(s)
    if not n:
        return
    o = np.repeat(sh.pts(s, u), blades, 0) + np.c_[rng.normal(0, .028, (n * blades, 2)), np.zeros(n * blades)]
    a, h = rng.uniform(0, 6.28, n * blades), np.repeat(rng.uniform(.035, .15, n), blades) * rng.uniform(.5, 1.1, n * blades)
    lean, w = h * rng.uniform(.2, .9, n * blades), .0022 + h * .018
    d, e = np.c_[np.cos(a), np.sin(a), 0 * a], np.c_[-np.sin(a), np.cos(a), 0 * a]
    up = np.array([0, 0, 1.0])
    V = np.stack([o - e * w[:, None], o + e * w[:, None], o + d * (lean * .35)[:, None] + up * (h * .62)[:, None] + e * (w * .7)[:, None],
                  o + d * (lean * .35)[:, None] + up * (h * .62)[:, None] - e * (w * .7)[:, None], o + d * lean[:, None] + up * h[:, None]], 1)
    i = np.arange(len(V))[:, None] * 5
    uv = np.zeros((len(V) * 5, 2))
    b = m.add(V, uv, (i + [0, 1, 2, 3]), "Weed")
    m.f.append((i + [3, 2, 4] + b, "Weed"))
