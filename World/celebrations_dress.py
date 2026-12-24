"""Street dressing for Halloween, winter holidays, New Year and lantern festivals: city, village and mountain. Generic, original props without words or brands.
dress(theme, place, anchors) puts props on facades and streets; Dress.pose(frame) sways and flickers them (closes over 60 s)."""
import math
import numpy as np
from traffic_geo import Mesh, blob, grid, rot, tube, unit
from traffic_large import box, boxes

MATS = {"CPumpkin": ((.62, .16, .012), .42), "CStem": ((.16, .14, .05), .8), "CNeedle": ((.018, .050, .020), .6), "CBark": ((.09, .06, .04), .9), "CCable": ((.012, .014, .012), .6), "CRed": ((.38, .010, .012), .35), "CGold": ((.75, .46, .14), .22), "CBat": ((.006, .006, .007), .9),
        "CStraw": ((.52, .37, .15), .9), "CBamboo": ((.12, .26, .06), .4), "CWood": ((.17, .10, .055), .75), "CGauze": ((.62, .62, .60), .95), "CSnow": ((.86, .89, .93), .6)}
# emissive: colour, strength. Bulbs are bright small sources; paper glows softly.
GLOWS = {"CBulbWarm": ((1., .52, .17), 8.), "CBulbOrange": ((1., .22, .015), 6.), "CBulbCool": ((.62, .80, 1.), 8.), "CBulbRed": ((1., .05, .02), 18.), "CFlame": ((1., .50, .14), 30.), "CPumpkinIn": ((1., .36, .05), 3.6), "CPaperWarm": ((1., .44, .12), 1.1), "CPaperRed": ((1., .07, .02), .9), "CPaperWhite": ((1., .62, .30), .75),
         "CSkyPaper": ((1., .36, .07), 1.2), "CStar": ((1., .46, .15), 1.0)}


def register_materials():
    import incidents_fx as X
    for k, (c, r) in MATS.items():
        m, n = X._new("Traffic_" + k)
        if n:
            q = n("TexNoise", Vector=n("TexCoord", _out="Object"), Scale=11., Detail=5.); f = n.ramp(q, .3, .75); n.out(n("BsdfPrincipled", Base_Color=n.mix(n.m("MULTIPLY", f, .55), c, tuple(x * .45 for x in c)), Roughness=r, Metallic=.9 if k == "CGold" else 0.))
    for k, (c, s) in GLOWS.items():
        m, n = X._new("Traffic_" + k)
        if n:
            a = n.attr("glow"); paper = "Paper" in k or k in ("CSkyPaper", "CStar", "CPumpkinIn")
            if paper:                                        # brighter low down where the flame or lamp sits, darker over ribs and folds
                z = n("SeparateXYZ", _out="Z", Vector=n("TexCoord", _out="Generated")); g = n.m("ADD", .45, n.m("MULTIPLY", n.ramp(z, 1.05, .05), .9)); t = n("TexNoise", Vector=n("TexCoord", _out="Object"), Scale=6., Detail=5.); a = n.m("MULTIPLY", a, n.m("MULTIPLY", g, n.m("ADD", .72, n.m("MULTIPLY", t, .55))))
            n.out(n("BsdfPrincipled", Base_Color=tuple(x * .55 + .08 for x in c) if paper else (.35, .33, .30), Roughness=.6 if paper else .25, Emission_Color=c, Emission_Strength=n.m("MULTIPLY", a, s)))
            m.cycles.emission_sampling = "FRONT" if paper else "NONE"


# ------------------------------------------------------------------------------------------------ prop meshes
def pumpkin(r=.17, carved=True, seed=0):
    """Ribbed pumpkin; the cut face (-Y) glows from inside with a thick rind edge."""
    g = np.random.default_rng([seed, 2]); n, m = (150, 80); a = np.linspace(0, 2 * np.pi, n, endpoint=False); v = np.linspace(-np.pi / 2, np.pi / 2, m); k = 9 + seed % 3; A, W = np.meshgrid(a, v, indexing="ij"); rib = 1 - .085 * (1 - np.abs(np.sin(A * k / 2))) ** 2 * np.cos(W) - .10 * np.exp(-((W - np.pi / 2) / .35) ** 2) - .05 * np.exp(-((W + np.pi / 2) / .4) ** 2); sq = g.uniform(.78, .92); R = r * rib * (1 + .02 * np.sin(A * 2 + seed)); P = np.stack([R * np.cos(W) * np.cos(A), R * np.cos(W) * np.sin(A), R * np.sin(W) * sq + r * sq * .9], -1); q = grid(P, "CPumpkin", closed_u=True); c0 = np.array([0, 0, r * sq * .9])
    if ((q.fnormals() * (q.centres() - c0)).sum(1) < 0).mean() > .5:
        q.F = q.F[:, ::-1]; q.N = np.where((q.N * (q.V - c0)).sum(1, keepdims=True) < 0, -q.N, q.N)
    if carved:
        style = seed % 3; c = q.centres(); x, z, f = c[:, 0] / r, (c[:, 2] - c0[2]) / r, c[:, 1] < 0
        tri = lambda cx, cz, w, h, lean: (np.abs(x - cx - lean * (z - cz)) < w * np.clip(1 - (z - cz + h / 2) / h, 0, 1)) & (z > cz - h / 2) & (z < cz + h / 2); eyes = tri(-.36, .22, .19, .30, .35) | tri(.36, .22, .19, .30, -.35) if style != 1 else (np.hypot((x + .34) / .14, (z - .22) / .19) < 1) | (np.hypot((x - .34) / .14, (z - .22) / .19) < 1); nose = tri(0, -.02, .09, .15, 0)
        mid = -.30 + .38 * x ** 2; teeth = .045 * np.sign(np.sin(x * 17)); mouth = (np.abs(x) < .58) & (np.abs(z - mid + teeth) < .10 * np.sqrt(np.clip(1 - (x / .60) ** 2, 0, 1)) + .015); cut = f & (eyes | nose | mouth); q.M[cut] = "CPumpkinIn"
        w = np.zeros(len(q.V)); np.add.at(w, q.F[cut].ravel(), 1); use = np.zeros(len(q.V)); np.add.at(use, q.F.ravel(), 1); q.V = q.V - (q.V - c0) * (.10 * (w >= use) * (use > 0))[:, None]
    q.add(tube([(0, 0, r * sq * 1.72), (.01, .01, r * sq * 1.95), (.04 * r / .17, 0, r * sq * 2.15)], .017 * r / .17, "CStem", 8, k=6)); return q


def _needles(P, T, n, L, r0, g, mat="CNeedle", w=.0016):
    """n thin needles around a path P with tangents T."""
    i = g.integers(0, len(P) - 1, n); u = g.random(n)[:, None]; c = P[i] * (1 - u) + P[i + 1] * u; t = unit(T[i]); d = g.normal(0, 1, (n, 3)); d = unit(d - (d * t).sum(1, keepdims=True) * t); tip = c + (d * g.uniform(.6, 1., (n, 1)) + t * g.uniform(.2, .8, (n, 1))) * L; s = unit(np.cross(t, d)) * w; V = np.stack([c + d * r0 - s, c + d * r0 + s, tip], 1).reshape(-1, 3); F = np.arange(3 * n).reshape(-1, 3); N = np.repeat(unit(d + [0, 0, .4]), 3, 0); return Mesh(V, N, F, np.full(n, mat, object))


def _join(parts):
    """Many small meshes at once (Mesh.add copies everything for each part)."""
    k = np.cumsum([0] + [len(q.V) for q in parts[:-1]]); return Mesh(np.concatenate([q.V for q in parts]), np.concatenate([q.N for q in parts]), np.concatenate([q.F + i for q, i in zip(parts, k)]), np.concatenate([q.M for q in parts]))


def _bulbs(m, C, mat, r=.016, n=(6, 8)):
    b = blob((0, 0, 0), (r, r, r * 1.5), mat, 2., n); C = np.asarray(C, float).reshape(-1, 3); k = len(C)
    if k:
        m.add(Mesh((b.V[None] + C[:, None]).reshape(-1, 3), np.tile(b.N, (k, 1)), (b.F[None] + len(b.V) * np.arange(k)[:, None, None]).reshape(-1, 3), np.tile(b.M, k)))


def garland(p0, p1, sag=.25, thick=.09, bulbs="CBulbWarm", balls=True, seed=0, dense=1.):
    """Evergreen swag with lights and a few baubles."""
    g = np.random.default_rng([seed, 3]); p0, p1 = np.array(p0, float), np.array(p1, float); L = np.linalg.norm(p1 - p0); u = np.linspace(0, 1, max(8, int(L * 8))); P = p0 + (p1 - p0) * u[:, None]; P[:, 2] -= sag * 4 * u * (1 - u); T = np.gradient(P, axis=0); m = _needles(P, T, int(L * 1500 * dense), thick, .01, g, w=.0030 / dense ** .5); m.add(tube(P, .012, "CBark", 6, k=8))
    k = np.linspace(.02, .98, max(3, int(L / .22))); Q = np.stack([np.interp(k, u, P[:, i]) for i in range(3)], 1) + g.normal(0, thick * .45, (len(k), 3)) + [0, -thick * .5, 0]; _bulbs(m, Q, bulbs, .010)
    if balls:
        for q in Q[::4]:
            m.add(blob(q + [0, -.02, -.05], (.034,) * 3, "CRed" if g.random() < .6 else "CGold", 2., (10, 14)))
    return m


def wreath(R=.32, seed=0, bow=True):
    g = np.random.default_rng([seed, 4]); a = np.linspace(0, 2 * np.pi, 40); P = np.stack([R * np.cos(a), 0 * a, R * np.sin(a)], 1); m = _needles(P, np.gradient(P, axis=0), 2600, .10, .02, g, w=.0024); b = np.arange(0, 2 * np.pi, .42); _bulbs(m, np.stack([R * np.cos(b), -.07 + 0 * b, R * np.sin(b)], 1), "CBulbWarm", .009)
    for b in np.arange(.2, 6.2, 1.05):
        m.add(blob((R * math.cos(b), -.08, R * math.sin(b)), (.028,) * 3, "CRed", 2., (9, 12)))
    if bow:
        for s in (1, -1):
            m.add(blob((s * .075, -.10, -R + .01), (.075, .022, .045), "CRed", 2.6, (10, 14), R=rot("y", s * .3)), blob((s * .045, -.09, -R - .12), (.022, .008, .10), "CRed", 4., (8, 12), R=rot("y", -s * .25)))
        m.add(blob((0, -.115, -R), (.026,) * 3, "CRed", 2.6, (8, 10)))
    return m


def spruce(h=5., lights="CBulbWarm", seed=0, snow=0., star=True):
    """Cut or standing spruce with drooping whorls and wound lights."""
    g = np.random.default_rng([seed, 5]); m = tube([(0, 0, 0), (0, 0, h * .5), (0, 0, h)], .055 * h / 5, "CBark", 8, k=8); parts = []; z = .09 * h
    while z < h * .97:
        R = (h - z) * .33 * g.uniform(.9, 1.08) + .05; n = int(np.clip(7 + 5 * R, 6, 13))
        for i in range(n):
            a = 2 * np.pi * (i + g.uniform(-.25, .25)) / n + z * 3.1; r = R * g.uniform(.84, 1.08); s = np.linspace(0, 1, 7); d = np.array([math.cos(a), math.sin(a)]); P = np.stack([d[0] * r * s, d[1] * r * s, z - .22 * r * s + .16 * r * s ** 3], 1); T = np.gradient(P, axis=0); parts.append(_needles(P, T, int(150 + 330 * r), .055 + .055 * min(r, 1.2), .004, g, w=.0055)); parts.append(tube(P[::3], .007, "CBark", 4, k=2))
            for sg in (1, -1):                               # side twigs make the flat sprays of a real spruce
                for q in (.35, .55, .75):
                    c = np.array([np.interp(q, s, P[:, j]) for j in range(3)]); L = r * .42 * (1.1 - q); e = c + np.array([d[0] * .7 - sg * d[1] * .8, d[1] * .7 + sg * d[0] * .8, -.18]) * L; Q = np.linspace(c, e, 4); parts.append(_needles(Q, np.gradient(Q, axis=0), int(60 + 150 * L), .06, .003, g, w=.0055))
            if snow:
                parts.append(blob(P[4] + [0, 0, .03], (r * .20, r * .16, .035 * snow + .015), "CSnow", 2.2, (6, 10), R=rot("z", a)))
        z += .055 * h * g.uniform(.85, 1.15) * (1 - .4 * z / h)
    m.add(_join(parts)); k = np.linspace(0, 1, int(46 * h)); zz = h * (.10 + .86 * k ** .85); rr = (h - zz) * .33 * .97 + .04; a = k * 2 * np.pi * (3.2 + h * 1.4); _bulbs(m, np.stack([rr * np.cos(a), rr * np.sin(a), zz - .2 * rr], 1) + g.normal(0, .03, (len(k), 3)), lights, .013)
    if star:
        for i in range(5):
            b = i * 2 * np.pi / 5 + np.pi / 2; m.add(blob((.07 * math.cos(b), 0, h + .10 + .07 * math.sin(b)), (.075, .018, .024), "CGold", 1.4, (6, 10), R=rot("y", -b)))
    return m


def string(p0, p1, sag=.5, step=.35, mat="CBulbWarm", r=.024, drop=.05, extra=None, seed=0):
    """Cable with bulbs; extra='bats' hangs paper bats between them."""
    p0, p1 = np.array(p0, float), np.array(p1, float); L = np.linalg.norm(p1 - p0); u = np.linspace(0, 1, 26); f = lambda q: p0 + (p1 - p0) * q[:, None] - np.array([0, 0, 1.]) * (sag * 4 * q * (1 - q))[:, None]; m = tube(f(u), .006, "CCable", 5, k=24); q = np.linspace(0, 1, int(L / step) + 1)[1:-1]; C = f(q) - [0, 0, drop]
    _bulbs(m, C, mat, r); boxes(m, [((c[0], c[1], c[2] + drop * .75), (.010, .010, drop * .35), "CCable", .003) for c in C])
    if extra == "bats":
        d = unit((p1 - p0)[None])[0]
        for i, c in enumerate(C[::3]):
            b = bat(.20 + .05 * (i % 3)).moved((0, 0, 0), rot("z", math.atan2(d[1], d[0]))); m.add(b.moved(c - [0, 0, .16 + .04 * (i % 2)]))
    return m


def bat(w=.22):
    """Flat paper bat, own outline."""
    P = np.array([(0, .16), (.05, .26), (.09, .17), (.22, .30), (.62, .40), (1., .14), (.80, .10), (.66, -.06), (.50, .05), (.34, -.14), (.18, -.02), (0, -.30)]); P = np.concatenate([P, (P * [-1, 1])[::-1][1:-1]]) * w; V, F = [[0, 0, 0]] + [[a, 0, b] for a, b in P], [[0, i + 1, (i + 1) % len(P) + 1] for i in range(len(P))]; V = np.array(V, float); return Mesh(np.concatenate([V, V]), np.concatenate([np.tile([0, -1., 0], (len(V), 1)), np.tile([0, 1., 0], (len(V), 1))]), np.concatenate([F, np.array(F)[:, ::-1] + len(V)]), np.full(2 * len(F), "CBat", object))


def paper_lantern(r=.21, h=.30, mat="CPaperRed", tall=False):
    """Ribbed paper lantern on a cord, origin at the hook."""
    from incidents_props import _turn
    n = 14; z = np.linspace(-1, 1, 2 * n + 1); R = (r * (1 - np.abs(z) ** 2.6 * .55) if not tall else r * (1 - np.abs(z) ** 8 * .25)) * (1 - .028 * (np.arange(2 * n + 1) % 2)); m = _turn(list(zip(R, z * h / 1. * .5 - h * .5 - .10)), mat, 28)
    for s in (0., 1.):
        m.add(_turn([(R[0] * .99, -.10 - s * h - .012), (R[0] * 1.02, -.10 - s * h + .012), (R[0] * .55, -.10 - s * h + .014)], "CWood", 24))
    m.add(tube([(0, 0, 0), (0, 0, -.05), (0, 0, -.10)], .004, "CCable", 5, k=3), tube([(0, 0, -.10 - h), (0, 0, -.14 - h), (0, 0, -.24 - h)], .012, "CGold" if mat == "CPaperRed" else "CWood", 6, k=4)); return m


def sky_lantern():
    """Open paper balloon about 0.95 m tall, flame in its mouth, origin at the mouth."""
    from incidents_props import _turn
    m = _turn([(.27, 0), (.31, .12), (.37, .36), (.40, .60), (.37, .78), (.26, .91), (.10, .97), (0, .98)], "CSkyPaper", 20); m.V[:, :2] *= (1 + .035 * np.sin(np.arctan2(m.V[:, 1], m.V[:, 0]) * 4))[:, None]; m.add(blob((0, 0, .06), (.05, .05, .08), "CFlame", 2., (8, 10)), tube([(-.27, 0, 0), (0, 0, .01), (.27, 0, 0)], .004, "CCable", 4, k=3)); return m


def star_lamp(R=.24):
    """Folded paper star with seven points, for windows and porches."""
    m = Mesh(); V, F, N = [], [], []
    for i in range(7):
        a = np.pi / 2 + i * 2 * np.pi / 7; tip = np.array([R * math.cos(a), 0, R * math.sin(a)])
        for s in (1, -1):
            b = a + s * np.pi / 7; q = np.array([R * .42 * math.cos(b), 0, R * .42 * math.sin(b)])
            for y in (-.07, .07):
                k = len(V); tri = [np.array([0, y, 0]), tip, q]; n = np.cross(tri[1] - tri[0], tri[2] - tri[0]); n = n / np.linalg.norm(n); n = n if n[1] * y > 0 else -n; V += tri; N += [n] * 3; F.append([k, k + 1, k + 2])
    m.add(Mesh(np.array(V), np.array(N), np.array(F), np.full(len(F), "CStar", object)), tube([(0, 0, R), (0, 0, R + .1), (0, 0, R + .2)], .003, "CCable", 4, k=3)); return m


def candle_arch():
    """Seven electric candles on a wooden arch for a window sill, 0.5 m wide."""
    m = tube([(-.24, 0, .02), (-.15, 0, .13), (0, 0, .19), (.15, 0, .13), (.24, 0, .02)], .009, "CWood", 6, k=16); boxes(m, [((0, 0, .008), (.26, .035, .008), "CWood")])
    for x in np.linspace(-.21, .21, 7):
        z = .19 - .17 * (abs(x) / .24) ** 1.7; boxes(m, [((x, 0, z + .035), (.007, .007, .035), "CGauze", .003)]); m.add(blob((x, 0, z + .085), (.008, .008, .018), "CFlame", 2., (6, 8)))
    return m


def light_arch(width=8., h=3.2, mat="CBulbWarm", mat2="CBulbCool"):
    """Street-wide festoon frame: scalloped arcs and a rosette outlined in bulbs on slim painted battens. Origin mid-street at the springing."""
    m = Mesh(); W = width / 2; arcs = [np.stack([W * np.cos(t), 0 * t, h * np.sin(t)], 1) for t in [np.linspace(0, np.pi, 70)]] + [np.stack([W * .84 * np.cos(t), 0 * t, h * .80 * np.sin(t)], 1) for t in [np.linspace(0, np.pi, 60)]]
    for i in range(9):
        a = np.pi * (i + .5) / 9; c = np.array([W * .92 * math.cos(a), 0, h * .90 * math.sin(a)]); t = np.linspace(0, 2 * np.pi, 15); arcs.append(c + np.stack([.09 * W * np.cos(t), 0 * t, .09 * W * np.sin(t)], 1))
    for q in range(3):
        t = np.linspace(0, 2 * np.pi, 12 + 12 * q); arcs.append(np.array([0, 0, h * .42]) + np.stack([(.16 + .24 * q) * np.cos(t), 0 * t, (.16 + .24 * q) * np.sin(t)], 1))
    for i, P in enumerate(arcs):
        m.add(tube(P, .013, "CGauze", 5, k=len(P))); L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]); u = np.arange(0, L[-1], .16); _bulbs(m, np.stack([np.interp(u, L, P[:, j]) for j in range(3)], 1) + [0, -.03, 0], mat if i < 2 or i > 10 else mat2, .017, (5, 6))
    return m


def corn_stook(seed=0):
    g = np.random.default_rng([seed, 6]); m = Mesh()
    for i in range(16):
        a = g.uniform(0, 6.28); r = g.uniform(.02, .16); b = np.array([r * math.cos(a), r * math.sin(a)]); h = g.uniform(1.6, 2.0); P = np.array([[b[0] * 1.7, b[1] * 1.7, 0], [b[0] * .6, b[1] * .6, .9], [b[0] * 2.2, b[1] * 2.2, h]]); m.add(tube(P, .010, "CStraw", 5, k=8))
        for _ in range(4):
            z = g.uniform(.3, h * .95); q = np.array([np.interp(z, P[:, 2], P[:, j]) for j in (0, 1)] + [z]); d = g.uniform(0, 6.28); u = np.linspace(0, 1, 7); C = q + np.stack([np.cos(d) * .42 * u, np.sin(d) * .42 * u, .30 * u - .75 * u ** 2], 1); w = .026 * np.sin(np.pi * np.clip(u * .9 + .1, 0, 1)); s = np.array([-math.sin(d), math.cos(d), 0]); G_ = grid(np.stack([C - s * w[:, None], C + s * w[:, None]]), "CStraw"); m.add(G_); H = G_.copy(); H.N = -H.N; H.F = H.F[:, ::-1]; m.add(H)
    m.add(tube([(.17 * math.cos(a), .17 * math.sin(a), .92) for a in np.linspace(0, 2 * np.pi, 12)], .012, "CRed", 5, k=16)); return m


def pine_bamboo(h=1.35):
    """New Year gate pair piece: three slanted bamboo stems in pine and straw matting."""
    from incidents_props import _turn
    m = _turn([(.0, 0), (.19, 0), (.20, .34), (.17, .36), (0, .36)], "CStraw", 24); g = np.random.default_rng(1)
    for a, r, k in ((0, .06, 1.), (2.1, .06, .82), (4.2, .06, .68)):
        x, y = r * math.cos(a), r * math.sin(a); T = _turn([(.045, .2), (.045, h * k), (.036, h * k), (.036, h * k - .05), (0, h * k - .05)], "CBamboo", 18); hi = T.V[:, 2] > h * k - .06; T.V[hi, 2] += T.V[hi, 1] * -1.7; m.add(T.moved((x, y, 0)))
        for z in np.arange(.45, h * k - .1, .24):
            m.add(_turn([(.045, z - .006), (.049, z), (.045, z + .006)], "CStem", 18).moved((x, y, 0)))
    for i in range(16):
        a = i * 2.4; P = np.array([[.08 * math.cos(a), .08 * math.sin(a), .3], [.16 * math.cos(a), .16 * math.sin(a), .5], [.24 * math.cos(a), .24 * math.sin(a), .62 + .1 * (i % 3)]]); m.add(_needles(P, np.gradient(P, axis=0), 160, .11, .004, g, w=.0026))
    for z in (.12, .24):
        m.add(tube([(.20 * math.cos(a), .20 * math.sin(a), z) for a in np.linspace(0, 2 * np.pi, 16)], .011, "CStem", 5, k=20))
    return m


def gauze_ghost():
    from incidents_props import _turn
    m = _turn([(0, 0), (.09, -.02), (.12, -.09), (.115, -.16), (.15, -.35), (.19, -.60), (.21, -.80)], "CGauze", 40); a = np.arctan2(m.V[:, 1], m.V[:, 0]); d = np.clip((-m.V[:, 2] - .15) / .6, 0, 1); m.V[:, :2] *= (1 + .22 * d * np.sin(a * 7))[:, None]; m.V[:, 2] -= .06 * d * np.sin(a * 5 + 1); q = m.copy(); q.N = -q.N; q.F = q.F[:, ::-1]; m.add(q)
    for s in (1, -1):
        m.add(blob((s * .040, -.118, -.085), (.014, .008, .021), "CBat", 2., (6, 8)))
    return m


# ------------------------------------------------------------------------------------------------ placing
THEMES = ("halloween", "winter", "newyear", "lanterns")


class Dress:
    """anchors: dicts
      facade  {tag, pos (centre of the front at pavement), yaw (front faces -Y at 0, as World/buildings), width, height}
      street  {tag, a, b}: two points above the street, one on each side; strings, arches or lantern rows go between them
      square  {tag, pos}: free ground for a tree or pumpkins
    place: city | village | mountain. About a third of the facades stay bare. lights: number of real lamps for the nearest props."""

    def __init__(self, theme, place, anchors, seed=0, density=.7, collection=None, gain=1., eye=(0, 0, 0), lights=10, fps=30, frame0=1):
        import bpy
        import traffic
        import incidents_fx as X
        if theme not in THEMES:
            raise ValueError(f"unknown theme {theme!r}; known: {THEMES}")
        register_materials(); self.X, self.tr, self.col, self.fps, self.f0, self.gain = X, traffic, collection, fps, frame0, gain; self.root = X.obj(f"CEL_dress_{theme}", None, None, collection); self.cache, self.swing, self.flick, self.lamps = {}, [], [], []; self.g = g = np.random.default_rng([seed, 31]); self.eye = np.asarray(eye, float)
        for i, a in enumerate(anchors):
            if a["tag"] == "facade" and g.random() < density:
                self._facade(theme, place, a, i)
            elif a["tag"] == "street":
                self._street(theme, place, np.array(a["a"], float), np.array(a["b"], float), i)
            elif a["tag"] == "square":
                self._square(theme, place, a, i)
        self.lamps.sort(key=lambda q: np.linalg.norm(np.array(q[0]) - self.eye)); self.real = []
        for i, (p, c, w) in enumerate(self.lamps[:lights]):
            d = bpy.data.lights.new(f"CEL_L{i}", "POINT"); d.color, d.energy, d.shadow_soft_size = c, w * gain, .25; o = X.obj(f"CEL_L{i}", d, self.root, collection); o.location = p; o.visible_camera = o.visible_glossy = False; self.real.append((d, w, i))

    def put(self, key, make, pos, yaw=0., s=1., swing=0., flicker=0., lamp=None):
        if key not in self.cache:
            self.cache[key] = self.tr._mesh("CEL_" + str(key), make())
        o = self.X.obj("CEL_" + str(key), self.cache[key], self.root, self.col); o.location, o.rotation_euler, o.scale = tuple(map(float, pos)), (0, 0, float(yaw)), (float(s),) * 3; o["glow"] = float(self.gain); i = len(self.swing) + len(self.flick)
        if swing:
            self.swing.append((o, swing, i, yaw))
        if flicker:
            self.flick.append((o, flicker, i))
        if lamp:
            self.lamps.append((np.array(pos, float) + lamp[0], lamp[1], lamp[2]))
        return o

    def once(self, name, mesh):
        """One-off mesh in world coordinates (swags, strings)."""
        o = self.X.obj("CEL_" + name, self.tr._mesh("CEL_" + name, mesh), self.root, self.col); o["glow"] = float(self.gain); return o

    def _facade(self, theme, place, a, i):
        g = self.g; p, y, W, H = np.array(a["pos"], float), a["yaw"], a["width"], a.get("height", 8.); R = np.array([[math.cos(y), -math.sin(y), 0], [math.sin(y), math.cos(y), 0], [0, 0, 1]]); at = lambda x, out, z: p + R @ [x, -out, z]; z1 = a.get("eave", 3.6 if place == "city" else min(H * .5, 3.0)); orange, warm = (1., .36, .06), (1., .62, .28)
        if theme == "halloween":
            n = int(g.integers(3, 7)); x0 = g.uniform(-W * .3, W * .1)
            for j in range(n):
                s = g.uniform(.75, 1.7); k = int(g.integers(0, 6)); carved = j < 3 or g.random() < .4; self.put(("pumpkin", k, carved), lambda k=k, c=carved: pumpkin(.17, c, k), at(x0 + (j - n / 2) * .52 + g.normal(0, .05), .45 + .30 * (j % 2), 0), y + g.normal(0, .35), s, flicker=.25 if carved else 0, lamp=([0, 0, .2], orange, 14.) if carved and j < 2 else None)
            if g.random() < .6:
                self.put("stook", lambda: corn_stook(1), at(x0 - W * .22, .4, 0), g.uniform(0, 6))
            if place == "city" or g.random() < .5:
                self.once(f"hw_{i}", string(at(-W * .46, .25, z1), at(W * .46, .25, z1), .30, .30, "CBulbOrange", .020, extra="bats", seed=i)); self.lamps.append((at(0, .7, z1 - .3), orange, 60.))
            if place != "city" and g.random() < .5:
                for q in range(2):
                    self.put("ghost", gauze_ghost, at(W * (.28 + .1 * q), .5, 2.5), y, 1., swing=.12)
        elif theme in ("winter", "newyear"):
            gold = theme == "newyear"; m = garland(at(-W * .47, .16, z1), at(0, .16, z1), .22, .10, "CBulbWarm", not gold, i, .7); m.add(garland(at(0, .16, z1), at(W * .47, .16, z1), .22, .10, "CBulbWarm", not gold, i + 50, .7)); self.once(f"swag_{i}", m); self.lamps.append((at(0, .7, z1 - .2), warm, 16.))
            if gold:
                for x in np.arange(-W * .42, W * .43, .55):      # icicle curtains of cool and warm lights
                    self.once(f"ice_{i}_{x:.1f}", string(at(x, .20, z1 + 1.6), at(x + .01, .20, z1 + .15 + .5 * abs(math.sin(x * 5 + i))), 0, .16, "CBulbCool" if int(abs(x) * 10) % 3 else "CBulbWarm", .012, .0))
            else:
                self.put("wreath", lambda: wreath(.30), at(g.uniform(-.2, .2) * W, .10, z1 - 1.0 if place != "city" else z1 + 1.1), y, 1.15)
                if place != "city":
                    self.put("star", star_lamp, at(-W * .28, .18, z1 - .9), y, 1.2, swing=.05, lamp=([0, 0, 0], warm, 5.)); self.put("arch7", candle_arch, at(W * .25, .06, 1.25), y, 1.3)
            if g.random() < .55:
                k = int(g.integers(0, 3)); self.put(("spruce", k, place), lambda k=k: spruce(2.1, "CBulbWarm" if not gold else "CBulbCool", k, .8 if place == "mountain" else 0., False), at(W * (.38 if g.random() < .5 else -.38), .75, 0), g.uniform(0, 6), 1., lamp=([0, 0, 1.2], warm, 8.))
            if gold and place == "city" and g.random() < .5:
                for s in (1, -1):
                    self.put("pinebamboo", pine_bamboo, at(s * .95, .5, 0), y)
        else:
            mat = "CPaperRed" if i % 2 else "CPaperWhite"
            for x in np.arange(-W * .4, W * .41, .62):
                self.put(("lantern", mat), lambda q=mat: paper_lantern(.19, .30, q), at(x, .55, z1), y, 1., swing=.10, flicker=.04)
            self.once(f"cord_{i}", tube([at(-W * .45, .55, z1), at(0, .55, z1 + .01), at(W * .45, .55, z1)], .008, "CCable", 5, k=4)); self.lamps.append((at(0, .9, z1 - .3), (1., .30, .12) if i % 2 else (1., .6, .3), 14.))

    def _street(self, theme, place, a, b, i):
        mid, W, d = (a + b) / 2, np.linalg.norm(b - a), b - a; y = math.atan2(d[1], d[0])
        if theme == "halloween":
            self.once(f"st_{i}", string(a, b, .75, .5, "CBulbOrange", .030, extra="bats", seed=i)); self.lamps.append((mid - [0, 0, 1.2], (1., .36, .06), 130.))
        elif theme == "winter" and place == "village":
            self.put("arch", lambda: light_arch(W, W * .36), [mid[0], mid[1], mid[2] - W * .18], y, lamp=([0, 0, .5], (1., .66, .32), 90.))
        elif theme == "winter":
            m = string(a, b, .55, .32, "CBulbWarm", .026, seed=i); m.add(garland(a, mid - [0, 0, .5], .12, .11, "CBulbWarm", True, i, .5), garland(mid - [0, 0, .5], b, .12, .11, "CBulbWarm", True, i + 9, .5)); self.once(f"st_{i}", m); self.put("star", star_lamp, mid - [0, 0, 1.05], y, 2.6, swing=.05); self.lamps.append((mid - [0, 0, 1.2], (1., .62, .28), 60.))
        elif theme == "newyear":
            for j in range(5):                               # shallow canopy of champagne lights
                o = np.array([-d[1], d[0], 0]) / W * (j - 2) * 1.1; self.once(f"st_{i}_{j}", string(a + o, b + o * .6, .9 - .1 * abs(j - 2), .26, "CBulbWarm" if j % 2 else "CBulbCool", .020, .02, seed=j))
            self.lamps.append((mid - [0, 0, 1.4], (1., .74, .45), 80.))
        else:
            self.once(f"st_{i}", string(a, b, .7, 9., "CBulbWarm")); n = int(W / .85)
            for j in range(1, n):
                u = j / n; q = a + d * u - [0, 0, .7 * 4 * u * (1 - u)]; mat = ("CPaperRed", "CPaperWhite", "CPaperWarm")[(j + i) % 3]; self.put(("lantern", mat, 1), lambda k=mat: paper_lantern(.24, .36, k), q, y, 1.15, swing=.12, flicker=.04)
            self.lamps.append((mid - [0, 0, 1.3], (1., .42, .16), 60.))

    def _square(self, theme, place, a, i):
        p, g = np.array(a["pos"], float), self.g
        if theme in ("winter", "newyear"):
            h = a.get("size", {"city": 9., "village": 6.5, "mountain": 7.5}[place]); self.put(("tree", place), lambda: spruce(h, "CBulbWarm" if theme == "winter" else "CBulbCool", 7, 1. if place == "mountain" else 0.), p, 0., lamp=([1.2, -1.2, h * .4], (1., .64, .3), 90.))
        elif theme == "halloween":
            for j in range(16):
                k = int(g.integers(0, 6)); r = .55 * math.sqrt(j); self.put(("pumpkin", k, j % 2 == 0), lambda k=k, c=j % 2 == 0: pumpkin(.17, c, k), p + [r * math.cos(j * 2.4), r * math.sin(j * 2.4), 0], g.normal(0, .5) + a.get("yaw", 0), g.uniform(.8, 2.1), flicker=.25, lamp=([0, -.2, .25], (1., .36, .06), 16.) if j % 5 == 0 else None)
        else:
            m = Mesh(); H = 4.2
            for s in (1, -1):
                m.add(tube([p + [s * 2., 0, 0], p + [s * 2., 0, H / 2], p + [s * 2., 0, H]], .05, "CWood", 8, k=4))
            self.once(f"frame_{i}", m)
            for r in range(4):
                for c in range(6):
                    self.put(("lantern", "CPaperWhite", 2), lambda: paper_lantern(.26, .46, "CPaperWhite", True), p + [-1.6 + c * .64, 0, H - .1 - r * .85], 0, 1., swing=.03, flicker=.03)
            self.lamps.append((p + [0, -1., 2.4], (1., .6, .3), 70.))

    def pose(self, frame):
        t = (frame - self.f0) / self.fps; w = 2 * math.pi / 60
        for o, a, i, y in self.swing:
            o.rotation_euler = (a * (.5 * math.sin(w * 17 * t + i * 1.3) + .3 * math.sin(w * 29 * t + i)), a * .6 * math.sin(w * 13 * t + i * .7), y)
        for o, a, i in self.flick:
            o["glow"] = self.gain * (1 - a * (.5 + .3 * math.sin(w * 97 * t + i * 2.1) + .2 * math.sin(w * 151 * t + i))); o.update_tag()


def anchors_from_kit(kit, street_every=0., line=None, height=6.2, half=6.):
    """Facade anchors from a buildings.Kit, plus street anchors every N metres along a centre line [[x,y,z],...]."""
    out = []
    for b in kit.buildings:
        if b.style != "part" and b.width:
            q, _ = b.world((0, 0, 0)); out.append(dict(tag="facade", pos=tuple(q), yaw=b.yaw, width=b.width, height=b.height))
    if street_every and line is not None:
        L = np.array(line, float); s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(L, axis=0), axis=1))])
        for q in np.arange(street_every / 2, s[-1], street_every):
            p = np.array([np.interp(q, s, L[:, i]) for i in range(3)]); e = np.array([np.interp(min(q + 1, s[-1]), s, L[:, i]) for i in range(3)]) - np.array([np.interp(max(q - 1, 0), s, L[:, i]) for i in range(3)]); n = np.array([e[1], -e[0], 0]) / np.hypot(e[0], e[1]); up = np.array([0, 0, height]); out.append(dict(tag="street", a=p - n * half + up, b=p + n * half + up))
    return out
