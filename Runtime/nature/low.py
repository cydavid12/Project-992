"""Low plants of Miami for plants.py: clipped hedges, flower beds, ground cover, bougainvillea, thickets, planted pots, fallen fronds. Atlases: low_leaf.py.
A bush is a closed, lumpy body wearing cell 3 of its atlas (foliage without holes) and a coat of leafy shoots that break its outline; far levels keep the body and few shoots.
So most of its pixels are drawn once, where the old hedge laid 170 cut-out cards over each other, and one material makes one draw per kind and level.
Every mesh brings its own soft normals, occlusion and light-through terms (dress), because a hedge is made of modules and must not show where they meet."""
import numpy as np
import vegetation_plants as vp
from vegetation_mesh import Mesh, Z, TAU, GOLDEN, unit
lerp = lambda a, b, t: a + (b - a) * t
SIZE = {"hedge": .30, "ixora": .40, "croton": .46, "wedelia": .36, "bougain": .40}          # metres across a shoot of the atlas (low_leaf.py T.m)
new = lambda: (lambda m: (setattr(m, "own", []), m)[1])(Mesh())
def own(m, start, n, ao, op): m.own.append((start, n, ao, op))
def solid(n, ao): return np.c_[n * .55, .30 + .30 * ao]          # how far light from a direction gets in: open on the sunny side, closed on the other
def tri(u): return np.abs((np.asarray(u) + 1) % 2 - 1)          # 0 1 0 1 ...: the closed cell is mirrored, so it has no seam; the turning points must be vertices
def cell3(u, v): return np.stack([.515 + .47 * tri(u), .515 + .47 * tri(v)], -1)
def wave(p, seed, f=1.): x, y, z = np.moveaxis(p * f, -1, 0); return (np.sin(5.1 * x + 1.7 * seed + 2.3 * z) + np.sin(7.9 * z + 3.1 * seed + 1.1 * y) + np.sin(6.7 * y - 2.9 * x + seed)) / 3
def skin(m, P, u, v, mat, tone, ao, nrm, sway=.01):
    """Grid of points (rows x columns) as closed foliage."""
    r, c = P.shape[:2]; i = np.arange((r - 1) * c).reshape(r - 1, c)[:, :-1].ravel(); f = np.stack([i, i + 1, i + c + 1, i + c], 1); uv = cell3(u, v).reshape(-1, 2); w = np.zeros((r * c, 3)); w[:, 0] = sway * np.maximum(P[..., 2].ravel(), 0); w[:, 1] = .5
    s = m.n; m.add(P.reshape(-1, 3), f, uv[f], mat, tone.ravel(), w); own(m, s, nrm.reshape(-1, 3), ao.ravel(), solid(nrm.reshape(-1, 3), ao.ravel()))
def coat(m, g, p, n, mat, size, ao, bloom=.2, out=.42, up=.45, wild=.45, h=1., flutter=.02, droop=0.):
    """Leafy shoots standing out of a surface."""
    N = len(p); d = unit(n * .6 + g.normal(0, wild, (N, 3)) + (up - droop) * Z); x = unit(np.cross(d, n + g.normal(0, .5, (N, 3)))); W = SIZE[mat[5:]] * size * g.uniform(.75, 1.2, N); cell = np.where(g.random(N) < bloom, 2, g.integers(0, 2, N)); u, v = np.array([0, 1, 1, 0.]), np.array([0, 0, 1, 1.])
    P = (p - d * (W * (1 - out))[:, None])[:, None] + W[:, None, None] * ((u - .5)[None, :, None] * x[:, None] + v[None, :, None] * d[:, None]); P[..., 2] = np.maximum(P[..., 2], -.08); F = np.arange(N * 4).reshape(-1, 4); uv = np.stack([(cell % 2)[:, None] * .5 + u[None] * .5, (cell // 2)[:, None] * .5 + (1 - v[None]) * .5], -1); w = np.zeros((N, 4, 3)); w[..., 0] = .012 * h * np.clip(p[:, 2:] / h, 0, 1); w[..., 1] = g.random(N)[:, None]; w[..., 2] = flutter * v
    cn = np.cross(x, d); cn *= np.where((cn * n).sum(1, keepdims=True) < 0, -1, 1); nn = np.repeat(unit(n * .78 + cn * .35), 4, 0); a = (ao[:, None] * lerp(.62, 1.08, v[None])).clip(.1, 1).ravel(); s = m.n; m.add(P.reshape(-1, 3), F, uv, mat, np.repeat(np.clip(g.normal(.56, .16, N), 0, 1), 4), w.reshape(-1, 3)); own(m, s, nn, a, solid(nn, a))
rise = lambda z, h: .42 + .58 * np.clip(z / h, 0, 1) ** .75          # dark at the foot, where neighbours and ground take the sky

def hedge(name, var, lod):
    """Clipped ficus hedge, 1 m along X, .64 deep, 1.08 high. Ends of all variants are alike, so modules join; between them it swells, dips and has rounded, uneven shoulders. Variant 3 is thin and sunken."""
    g = np.random.default_rng([41, var]); m = new(); mat = "twig.hedge"; un = np.arange(0, 5.01, (.5, 1, 1)[lod]); xs = np.linspace(-.5, .5, (5, 5, 3)[lod]); h = 1.06
    def at(x, t):
        y = np.interp(t, [0, .5, 1, 1.5, 2, 2.5, 3, 3.5, 4, 4.5, 5], [-.27, -.31, -.325, -.315, -.235, 0, .235, .315, .325, .31, .27]); z = np.interp(t, [0, .5, 1, 1.5, 2, 2.5, 3, 3.5, 4, 4.5, 5], [-.06, .28, .56, .85, 1.03, h, 1.03, .85, .56, .28, -.06])
        n = unit(np.stack([0 * x, np.interp(t, [0, 1.5, 2, 2.5, 3, 3.5, 5], [-1, -1, -.7, 0, .7, 1, 1]), np.interp(t, [0, 1.5, 2, 2.5, 3, 3.5, 5], [.05, .25, .8, 1, .8, .25, .05])], -1)); p = np.stack([x, y, z], -1); win = np.cos(np.pi * x).clip(0) ** .7
        q = win * (.055 * wave(p, var * 2.3 + 1, 1.3) - (.10 * np.exp(-((x - .1) / .22) ** 2) * (z > .5) if var == 3 else 0)); return p + n * q[..., None], unit(n + np.stack([-1.2 * win * wave(p + .3, var, 1.) * .25, 0 * x, 0 * x], -1))
    X, U = np.meshgrid(xs, un); P, N_ = at(X.ravel(), U.ravel()); P, N_ = P.reshape(*X.shape, 3), N_.reshape(*X.shape, 3); win = np.cos(np.pi * X).clip(0) ** .7; tone = .50 + win * .16 * wave(P, var + 7., 1.6); k = 1 if lod < 2 else 2; u = (X + .5) * 2 if lod < 2 else (X + .5) * 2
    skin(m, P[..., :] * [1.02, 1, 1], u, U, mat, tone, rise(P[..., 2], h), N_)
    for sx in (-1, 1):          # closed ends, hidden inside the next module
        r = P[:, 0 if sx < 0 else -1]; c = np.array([sx * .5, 0, .5]); V = np.r_[r + [sx * .03, 0, 0], [c + [sx * .06, 0, 0]]]; f = np.array([[i, i + 1, len(r)][::sx] for i in range(len(r) - 1)]); nn = unit(V - c + [sx * .8, 0, .1]); a = rise(V[:, 2], h); uv = np.stack([.75 + V[:, 1] * .7, .515 + .47 * np.clip(V[:, 2] / 1.1, 0, 1)], 1); s = m.n; m.add(V, f, uv[f], mat, .5, np.zeros((len(V), 3))); own(m, s, nn, a, solid(nn, a))
    n = (150, 46, 12)[lod]; t = np.abs(g.random(n) * 5); t = np.where((t > 0) & (t < .25) | (t > 4.75), 2 + g.random(n), t); p, nr = at(g.uniform(-.52, .52, n), t); bare = np.sin(p[:, 0] * 7 + 1) * np.sin(p[:, 2] * 5 + 2) < .45 if var == 3 else np.ones(n, bool); p, nr = p[bare], nr[bare]
    coat(m, g, p, nr, mat, (.62, .92, 1.6)[lod], rise(p[:, 2], h), bloom=.06 + .20 * (nr[:, 2] > .5), out=(.34, .34, .26)[lod], h=h, flutter=.012); return m

def dome(m, g, c, rx, ry, h, mat, lod, seed, n, size, prof=(.80, 1., .74), bloom=.25, lump=.12, up=.45, wild=.45, droop=0., out=.42, total=None):
    """One bush: a lumpy body on the ground at c and its coat."""
    col, st = ((12, .5), (8, .5), (4, 1.))[lod]; rows = ((0, .5, 1, 1.5, 2), (0, 1, 2), (0, 1, 2))[lod]; H = total or h
    def at(a, t):
        z = np.interp(t, [0, .5, 1, 1.5, 2], [-.05, .30, .62, .90, 1.]); r = np.interp(t, [0, .5, 1, 1.5, 2], [prof[0], prof[1], lerp(prof[1], prof[2], .5), prof[2] * .72, .05]); d = np.stack([np.cos(a), np.sin(a), 0 * a], -1); q = np.stack([d[..., 0] * r, d[..., 1] * r, z], -1); k = 1 + lump * 1.6 * wave(q * [1.3, 1.3, 1.], seed, .8)
        nz = np.interp(t, [0, .5, 1, 1.5, 2], [-.05, .15, .45, .9, 1.4]); return q * k[..., None] * [rx, ry, h] + c, unit(d * [1 / rx, 1 / ry, 0] * min(rx, ry) * np.interp(t, [0, 1.5, 2], [1, .8, .02])[..., None] + nz[..., None] * Z)
    A, U = np.meshgrid(np.arange(col + 1) / col * TAU, rows); P, N_ = at(A, U.astype(float)); P[:, -1] = P[:, 0]; skin(m, P, np.arange(col + 1)[None] * st + 0 * U, U, mat, .5 + .22 * wave(P, seed + 5., 1.4), rise(P[..., 2], H), N_)
    k = int(n * (1, .32, .09)[lod]); t = 2 * g.random(k) ** .8 * .97 + .12 * (g.random(k) > .5); p, nr = at(g.uniform(0, TAU, k), np.minimum(t, 1.95)); coat(m, g, p, nr, mat, size * (1, 1.42, 2.3)[lod], rise(p[:, 2], H), bloom=bloom, out=out * (1, 1, .8)[lod], up=up, wild=wild, h=H, droop=droop)

def bed(name, var, lod):
    """Flower bed module about 1.3 m long: ixora (low, rounded, red heads) or croton (upright, yellow to dark red)."""
    g = np.random.default_rng([43, var, len(name)]); m = new()
    if name == "bed_ixora":
        for i, x in enumerate(((-.42, .02, .44), (-.36, .30, .5), (-.45, .1, .55), (-.25, .4))[var]): r = g.uniform(.30, .40); dome(m, g, np.array([x, g.normal(0, .07), 0]), r, r * .92, g.uniform(.46, .66), "twig.ixora", lod, var * 5 + i, 52, .62, bloom=.42, total=.6)
    else:
        for i, x in enumerate(((-.45, 0., .45), (-.4, .05, .5), (-.3, .3), (-.42, .1, .46))[var]): r = g.uniform(.24, .33); dome(m, g, np.array([x, g.normal(0, .08), 0]), r, r, g.uniform(.62, .95), "twig.croton", lod, var * 7 + i, 34, .82, prof=(.55, .92, .95), up=.9, wild=.35, out=.5, bloom=.12, total=.85)
    return m
def bougain(name, var, lod):
    """bougainvillea: a free, sprawling mound; bougain_wall: 1.3 m of a hedge of it that leans on a wall or fence and spills over."""
    g = np.random.default_rng([47, var, len(name)]); m = new(); mat = "twig.bougain"; a = dict(bloom=.55, lump=.22, up=.25, wild=.7, droop=.35, out=.62)
    if name == "bougain_wall": dome(m, g, np.array([g.normal(0, .05), 0, 0]), .74, .34, (2.2, 1.9, 1.5, 2.4)[var], mat, lod, var + 11, 120, 1.05, prof=(.72, .88, 1.12), total=2.2, **a); return m
    for i in range((4, 3, 2, 4)[var]): t = i * 2.4 + var; r = g.uniform(.55, .8); dome(m, g, np.array([np.cos(t), np.sin(t), 0]) * (.0, .5, .55, .62)[i], r, r, (1.9, 1.5, 1.2, 1.1)[i] * g.uniform(.85, 1.1), mat, lod, var * 3 + i, 78, 1.15, prof=(.7, 1., .95), total=1.9, **a)
    return m
def thicket(name, var, lod):
    """2.6 m of dense green belt, buttonwood and sea grape grown into each other, 1.6 to 2.8 m high: the dark mass behind a causeway's barrier."""
    g = np.random.default_rng([53, var]); m = new()
    for i, x in enumerate((-1.0, -.25, .45, 1.05)[:4]): r = g.uniform(.62, .95); dome(m, g, np.array([x, g.normal(0, .28), 0]), r, r * .9, g.uniform(1.4, (2.3, 2.7, 1.8, 2.5)[var]), "twig.hedge", lod, var * 4 + i, 74, 1.7, prof=(.9, 1., .85), lump=.26, bloom=.10, wild=.6, out=.55, total=2.3)
    return m
def cover(name, var, lod):
    """Ground cover, 1.5 m across: creeping wedelia with yellow daisies. Its rim runs out into the soil in tongues, never in a line."""
    g = np.random.default_rng([59, var]); m = new(); k = (8, 4, 2)[lod]; st = (.5, 1., 1.)[lod]; q = np.linspace(-1, 1, k + 1); X, Y = np.meshgrid(q, q)
    def z(x, y): a, r = np.arctan2(y, x), np.hypot(x, y); R = .80 + .13 * np.sin(3 * a + var) + .08 * np.sin(7 * a + 2.1 * var); return .20 * np.clip(1 - (r / R) ** 4, -.7, 1) * (1 + .35 * np.sin(4.7 * x + var) * np.sin(5.3 * y + 2 * var)) - .02
    H = z(X, Y); P = np.stack([X * .78, Y * .78, H], -1); N_ = unit(np.stack([X * .3, Y * .3, 0 * X + 1], -1)); skin(m, P, (X + 1) / 2 * k * st, (Y + 1) / 2 * k * st, "twig.wedelia", .5 + .2 * wave(P, var, 3.), np.clip(.55 + 2 * H, .4, 1), N_, 0.)
    n = (95, 34, 8)[lod]; a, r = g.uniform(0, TAU, n), np.sqrt(g.random(n)) * .92; x, y = np.cos(a) * r, np.sin(a) * r; h = z(x, y); ok = h > -.06; p = np.stack([x * .78, y * .78, np.maximum(h, 0)], -1)[ok]; nr = unit(np.stack([x * .8, y * .8, 0 * x + 1], -1)[ok]); coat(m, g, p, nr, "twig.wedelia", (.46, .66, 1.3)[lod], np.clip(.65 + 1.6 * p[:, 2], .4, 1), bloom=.4, out=.5, up=.1, wild=.75, h=.2); return m

def tufted(m, g, c, n, L, W, hang, lean, mat, tone, lod, K, grow, folded=False, sway=.0, wide=.03):
    """A clump of blades out of one foot."""
    k = max(5, int(n * (1, .42, .16)[lod])); a = np.arange(k) * GOLDEN + g.normal(0, .3, k); q = (np.arange(k) + g.random(k)) / k; e = lerp(lean[0], lean[1], q); d = np.stack([np.cos(a) * np.sin(e), np.sin(a) * np.sin(e), np.cos(e)], 1); b = c + np.stack([np.cos(a), np.sin(a), 0 * a], 1) * wide * (.3 + q)[:, None] - .01 * Z
    vp._ribbons(m, b, d, L * g.uniform(.72, 1.12, k), np.full(k, W * (1, 1.8, 3.8)[lod] ** grow), hang * g.uniform(.6, 1.4, k), K[lod], mat, np.clip(tone(q) + g.normal(0, .10, k), 0, 1), np.full(k, sway), g.random(k), folded and lod == 0); return q
def blades(name, var, lod):
    """Edging of liriope (1 m strip), muhly grass (pink haze over a fine tuft), agave, a patch of bromeliads: plain blades, no cut-out texture."""
    g = np.random.default_rng([61, var, len(name)]); m = Mesh()
    if name == "bed_liriope":
        for x in np.linspace(-.42, .42, 5) + g.normal(0, .03, 5): tufted(m, g, np.array([x, g.normal(0, .05), 0]), 38, g.uniform(.30, .42), .011, 1.25, (.08, .95), "leaf.liriope", lambda q: .62 - .35 * q, lod, (3, 2, 1), 1., wide=.05)
    elif name == "bed_muhly":
        s = (1., 1.12, .72, .95)[var]; tufted(m, g, np.zeros(3), 150, .72 * s, .0048, 1.0, (.05, .85), "leaf.muhly", lambda q: .6 - .3 * q, lod, (4, 2, 1), 1., sway=.02, wide=.09); tufted(m, g, np.array([0, 0, .25 * s]), 130, .72 * s, .010, .55, (.03, .62), "leaf.plume", lambda q: .4 + .3 * q, lod, (3, 2, 1), 1., sway=.05, wide=.10)
    elif name == "bed_agave":
        s = (1., .8, .6, 1.15)[var]; tufted(m, g, np.array([0, 0, .03]), (34, 30, 22, 38)[var] * (1, 2.0, 3.6)[lod], .62 * s, .125 * s * (1, 1 / 1.8, 1 / 3.8 * 1.3)[lod], -.10, (.10, 1.42), "leaf.agave", lambda q: .7 - .5 * q, lod, (4, 3, 2), 1., folded=True, wide=.06 * s)
    else:
        for i in range((5, 4, 4, 6)[var]): t = i * GOLDEN; tufted(m, g, np.array([np.cos(t), np.sin(t), 0]) * .24 * np.sqrt(i + .3), 20 * (1, 1.6, 2.4)[lod], g.uniform(.24, .34), .046 * (1, .72, .5)[lod], .85, (.12, 1.15), "leaf.bromeliad", lambda q: .98 - .95 * q ** .6, lod, (4, 2, 2), 1., folded=True, wide=.03)
    return m
def frond(name, var, lod):
    """A shed coconut or royal palm frond on the ground, brown, half of its leaflets folded."""
    g = np.random.default_rng([67, var]); m = Mesh(); L = (3.2, 2.7, 2.2, 3.6)[var]; k = (7, 4, 3)[lod]; s = np.linspace(0, 1, k); bend = g.uniform(-.5, .5); P = np.stack([np.sin(bend * s) * L * .5 * s, (s - .5) * L, .05 + .16 * np.sin(s * np.pi) * g.uniform(.4, 1)], 1); w = lerp(.055, .010, s)[:, None]
    V = np.stack([P - [1, 0, 0] * w, P + [0, 0, .8] * w, P + [1, 0, 0] * w], 1).reshape(-1, 3); f = np.array([[3 * i + c, 3 * i + c + 1, 3 * i + c + 4, 3 * i + c + 3] for i in range(k - 1) for c in (0, 1)]); m.add(V, f, np.full(f.shape + (2,), .3), "leaf.dead", .75, np.zeros((len(V), 3)))
    n = (76, 40, 18)[lod]; q = .16 + .84 * (np.arange(n) + g.random(n)) / n; sg = np.where(np.arange(n) % 2, 1., -1.); p = np.stack([np.interp(q, s, P[:, c]) for c in range(3)], 1); a = 1.15 - .6 * q; d = np.stack([sg * np.sin(a), np.cos(a), g.normal(.06, .12, n)], 1); vp._ribbons(m, p, d, L * .24 * np.sin(np.pi * (.16 + .8 * q)) ** .6 * g.uniform(.6, 1.1, n), np.full(n, .040 * (1, 1.6, 3.)[lod]), np.maximum(.25, p[:, 2] * 1.1) * g.uniform(.5, 1.1, n), (3, 2, 1)[lod], "leaf.dead", np.clip(g.normal(.5, .2, n), 0, 1), 0 * q, g.random(n), False)
    for v in m.v: v[:, 2] = np.maximum(v[:, 2], .012)
    return m
def lathe(m, prof, n, mat, square=False, sx=1., sy=1.):
    if n <= 8: r = max(range(len(prof)), key=lambda i: prof[i][0] + prof[i][1] * .01); prof = [prof[0], prof[r], prof[-1]]          # far: foot, rim, soil
    a = (np.arange(n) + .5) / n * TAU; k = np.minimum(1 / np.maximum(abs(np.cos(a)), 1e-3), 1 / np.maximum(abs(np.sin(a)), 1e-3)) if square else np.ones(n); V = np.concatenate([np.stack([np.cos(a) * k * r * sx, np.sin(a) * k * r * sy, 0 * a + z], 1) for r, z in prof]); i = np.arange(n); f = np.concatenate([np.stack([i + j * n, (i + 1) % n + j * n, (i + 1) % n + (j + 1) * n, i + (j + 1) * n], 1) for j in range(len(prof) - 1)])
    uv = np.stack([np.arctan2(V[:, 1], V[:, 0]) / TAU * 2, V[:, 2]], 1); m.add(V, f, uv[f], mat, .5, smooth=not square)
def potted(name, var, lod):
    """Planted pots for doors and wide pavements: concrete bowl with an agave, dark square tub with a clipped ball, clay pot with croton, long trough with ixora."""
    g = np.random.default_rng([71, var]); m = new(); n = (24, 14, 8)[lod]
    if var == 0: lathe(m, [(.26, 0), (.30, .04), (.48, .34), (.50, .40), (.45, .41), (.42, .36), (0., .37)], n, "pit.rim"); s = m.n; q = blades("bed_agave", 1, lod)
    elif var == 1: lathe(m, [(.25, 0), (.25, .03), (.29, .52), (.29, .56), (.25, .56), (.25, .50), (0., .51)], (12, 4, 4)[lod], "pot.dark", True); dome(m, g, np.array([0, 0, .50]), .36, .36, .66, "twig.hedge", lod, 3, 70, .62, prof=(.72, 1., .8), lump=.05, total=1.1, out=.34, bloom=.1); return m
    elif var == 2: lathe(m, [(.18, 0), (.20, .03), (.29, .40), (.33, .41), (.33, .48), (.28, .48), (.26, .43), (0., .44)], n, "pot.clay"); dome(m, g, np.array([0, 0, .42]), .30, .30, .72, "twig.croton", lod, 9, 34, .82, prof=(.5, .92, .95), up=.9, wild=.35, out=.5, total=1.1); return m
    else:
        lathe(m, [(.26, 0), (.26, .03), (.28, .42), (.28, .46), (.24, .46), (.24, .41), (0., .42)], (12, 4, 4)[lod], "pit.rim", True, 2.1, .85); [dome(m, g, np.array([x, 0, .40]), .30, .23, g.uniform(.34, .46), "twig.ixora", lod, i, 40, .60, bloom=.42, total=.85) for i, x in enumerate((-.34, .05, .36))]; return m
    m.add(q.v[0] + [0, 0, .36], q.f[0][0], q.f[0][1], "leaf.agave", q.tone[0], q.wind[0])
    return m

def dress(m, vn, ao, op):
    """Own normals (Z up), occlusion and light-through terms instead of those of a free-standing crown."""
    for s, n, a, o in getattr(m, "own", []): k = slice(s, s + len(n)); vn[k] = n; ao[k] = a; op[k] = o
BUILD = {"hedge": hedge, "bed_ixora": bed, "bed_croton": bed, "bougainvillea": bougain, "bougain_wall": bougain, "thicket": thicket, "bed_wedelia": cover, "bed_liriope": blades, "bed_muhly": blades, "bed_agave": blades, "bed_bromeliad": blades, "fallen_frond": frond, "potted": potted}
# far limits of the three levels in metres at detail 1; none but bougainvillea has a far picture, they sink away over the last fifth
LOD = {"hedge": [12, 34, 140, 0], "bed_ixora": [9, 24, 85, 0], "bed_croton": [9, 24, 95, 0], "bougain_wall": [12, 32, 150, 0], "thicket": [16, 45, 300, 0], "bed_wedelia": [7, 18, 60, 0], "bed_liriope": [6, 16, 55, 0], "bed_muhly": [8, 22, 85, 0], "bed_agave": [9, 24, 75, 0], "bed_bromeliad": [6, 16, 50, 0], "fallen_frond": [9, 24, 60, 0], "potted": [9, 25, 90, 0]}
def materials(ramp, plain): return {"leaf.liriope": ramp("4a5a2a", "3c5526", "56733a", dry=.10, rough=.42, through=.4), "leaf.muhly": ramp("a08d58", "76813f", "8a9a50", dry=.35, rough=.6, through=.5), "leaf.plume": ramp("a8707c", "c08894", "d0a4a8", dry=.0, rough=.8, through=.7), "leaf.agave": ramp("6f8270", "7f9482", "9aa98f", dry=.06, rough=.5, through=.1), "leaf.bromeliad": ramp("3f5a2a", "6d6a34", "b0323a", dry=.03, rough=.32, through=.35), "pot.clay": plain("a05c3c"), "pot.dark": plain("3a3b3c")}
