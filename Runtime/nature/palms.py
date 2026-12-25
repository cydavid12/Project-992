"""The four palms of Miami as meshes for plants.py: palm(name, variant, lod) -> vegetation_mesh.Mesh (Z up, metres). plants.py exports them, species.py holds their colours, palm_rules.py says which one stands in which street.
Variants. coconut: 0 kept for a hotel street (no nuts, no brown fronds), 1 tall and natural with nuts, 2 young, 3 old, crooked, thin, brown fronds hanging. royal: 0, 1 full grown, 2 young, 3 very tall. sabal: 0 clad in old leaf bases, 1 bare trunk, 2 young, 3 tall, cut hard before the storm season. date: 0, 1 (with fruit) as planted in medians, 2 short, 3 tall.
One material carries all that is leaf: the tone of a vertex runs 0 dead (tan grey) .. .25 yellowing .. .45 old .. .7 full .. 1 newest, so stalks and brown fronds need no draw of their own.
Levels: 0 near, 1 to 30 m, 2 to the card, 3 shadow. All have the same fronds; GROW keeps the outline's area (check: python3 Runtime/nature/test/palm_check.py)."""
import math, zlib
import numpy as np, vegetation_mesh as vm, vegetation_plants as vp
from vegetation_mesh import Mesh, Z, TAU, unit
lerp = lambda a, b, t: a + (b - a) * t
S = {   # H height of the trunk, r its radius, lean how far the top stands from the foot, n fronds, L their length, dead brown fronds, el elevation of the newest and the oldest frond in degrees; one number per variant. arc: bend of a frond in radians, newest and oldest; pairs of leaflets per level, K joints along one; leaflet and width in metres; hang: how far leaflets droop, newest and oldest frond; vee: angle above the frond's plane; ranks: leaflets stand in several planes; twist of a frond toward its tip; comb: how far the trade wind lays the crown toward local +X
    "palm_coconut": dict(H=(9.2, 12.6, 3.6, 13.8), r=(.150, .145, .135, .130), lean=(1.0, 2.5, .25, 3.6), n=(25, 29, 17, 20), L=(4.3, 4.5, 3.7, 3.8), dead=(0, 2, 0, 4), el=((84, -14), (84, -42), (86, 8), (80, -48)), arc=(.45, 1.20), pairs=(74, 48, 30, 12), K=(3, 2, 1, 1), leaflet=.98, width=.050, hang=(.45, 1.7), vee=.12, ranks=0, twist=.75, comb=.20, gap=(.05, .10, .04, .17), petiole=.20, stalk=.042, sway=.075, wild=.15),
    "palm_royal": dict(H=(10.5, 13.2, 5.2, 16.0), r=(.235, .245, .20, .255), lean=(.10, .22, .05, .30), n=(15, 16, 11, 14), L=(3.9, 4.0, 3.2, 3.7), dead=(0, 1, 0, 0), el=((84, -4), (84, -14), (86, 12), (82, -20)), arc=(.55, 1.35), pairs=(96, 60, 38, 12), K=(3, 2, 1, 1), leaflet=.84, width=.042, hang=(.5, 1.25), vee=.22, ranks=.48, twist=.35, comb=.07, gap=(.03, .05, .02, .08), petiole=.09, stalk=.040, sway=.06, wild=.11),
    "palm_date": dict(H=(6.4, 8.2, 2.8, 10.6), r=(.25, .24, .27, .22), lean=(.08, .25, .03, .45), n=(40, 42, 30, 34), L=(3.5, 3.6, 3.0, 3.2), dead=(0, 1, 0, 3), el=((87, -14), (87, -24), (87, 4), (86, -34)), arc=(.30, .95), pairs=(66, 38, 27, 12), K=(2, 1, 1, 1), leaflet=.42, width=.030, hang=(.05, .35), vee=.50, ranks=.30, twist=.25, comb=.03, gap=(.04, .06, .03, .12), petiole=.12, stalk=.034, sway=.03, wild=.10),
    "palm_sabal": dict(H=(5.6, 8.4, 2.0, 10.4), r=(.17, .165, .18, .155), lean=(.25, .8, .1, 1.4), n=(34, 30, 24, 15), dead=(5, 7, 0, 1))}
LEAF = {   # colours of the leaf material at tone 0 dead, .5 full grown, 1 newest (photographs' averages of whole crowns), then dry tips, roughness, light let through: leathery blades let through far less than a tree's leaf, which kept backlit crowns neon yellow
    "palm_coconut": ("7b6448", "55692f", "76913f", dict(dry=.14, rough=.42, through=.34)), "palm_royal": ("7a6248", "46602f", "628043", dict(dry=.08, rough=.45, through=.32)), "palm_date": ("7c6a4c", "5f6b4e", "7b8a66", dict(dry=.10, rough=.5, through=.20)), "palm_fan": ("7f7259", "52683f", "72894e", dict(dry=.16, rough=.5, through=.28))}
GROW = {"palm_coconut": (1, 1.36, 1.80, 2.5), "palm_royal": (1, 1.52, 2.05, 3.8), "palm_date": (1, 1.9, 2.1, 4.2), "palm_sabal": (1, 1.16, 1.65, 1.9)}          # leaflet width beyond "the same area", per level
FLAT = [.25, .25]          # texture place of stalks: no dry tip, no midrib, and the shader keeps their width

def spare(m, br, sides, mat, tone):
    """tubes() with one texture place for every corner: stalks in the leaf material."""
    k = len(m.f); vm.tubes(m, br, sides, mat, tone)
    for q in range(k, len(m.f)): a, uv, s, sm = m.f[q]; m.f[q] = (a, np.broadcast_to(np.float32(FLAT), uv.shape).copy(), s, sm)

def trunk(m, c, r, lod, mat, tile, high, sides, rings, foot, lobes, var):
    """One tube whose texture goes exactly once round (no seam) and `high` metres up; foot swells it at the ground, lobed like a root mass."""
    n, j = sides[lod], np.arange(sides[lod]); z = c[:, 2]; K = len(c); q = np.unique(np.r_[np.searchsorted(z, (0, .12, .35, .8)[:(4, 3, 2, 1)[lod]]), np.linspace(0, K - 1, rings[lod]).astype(int)]); c, r, z = c[q], r[q], z[q]; a = j / n * TAU
    f = foot[0] * np.exp(-np.maximum(z, 0) / foot[1]); R = r[:, None] * (1 + f[:, None] * (1 + lobes * np.sin(3 * a + var) + lobes * .6 * np.sin(5 * a + 2 * var)))
    v = c[:, None] + R[..., None] * np.stack([np.cos(a), np.sin(a), 0 * a], 1); K = len(q); s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))]; k, i = (x.ravel() for x in np.meshgrid(np.arange(K - 1), j, indexing="ij")); i2 = (i + 1) % n
    F = np.stack([k * n + i, k * n + i2, (k + 1) * n + i2, (k + 1) * n + i], 1); u0, u1, v0, v1 = i / n * tile, (i + 1) / n * tile, s[k] / high * tile + .37 * var, s[k + 1] / high * tile + .37 * var
    m.add(v.reshape(-1, 3), F, np.stack([np.stack([u0, v0], 1), np.stack([u1, v0], 1), np.stack([u1, v1], 1), np.stack([u0, v1], 1)], 1), mat, .5, None)
    t = (K - 1) * n; m.add(np.r_[v[-1], c[-1:]], np.stack([j, (j + 1) % n, np.full(n, n)], 1), np.zeros((n, 3, 2)), mat, .3)

def pinnate(m, g, base, d, ln, arc, C, lod, grow, mat, tone, hang, gap, leaflet=1.):
    """Feather fronds. Everything per frond is drawn before anything per leaflet, so that all levels have the same fronds."""
    B, K = len(base), (11, 7, 4, 4)[lod]; h = unit(d * [1, 1, 0] + 1e-6); side = np.cross(h, Z); el = np.arcsin(np.clip(d[:, 2], -1, 1)); lat = g.normal(0, 1.4 * C["wild"], B); roll0, roll1 = g.normal(0, .25, B), g.normal(0, C["twist"], B); ph = g.random(B); soft = g.uniform(.8, 1.25, B); gl = np.random.default_rng(int(g.integers(1 << 30)))
    pts = np.empty((B, K, 3)); pts[:, 0] = base; fine = 24; p = base.copy(); T = np.linspace(0, 1, K); at = np.round(T * fine).astype(int)          # the arc is walked in 24 steps for every level, or coarse levels would hang differently
    for k in range(1, fine + 1):
        t = (k - .5) / fine; e = np.maximum(el - arc * t ** 1.6, -1.5); p = p + (np.cos(e)[:, None] * unit(h + side * (lat * t)[:, None]) + np.sin(e)[:, None] * Z) * (ln / fine)[:, None]
        for q in np.nonzero(at == k)[0]: pts[:, q] = p
    rad = C["stalk"] * (.16 + .84 * (1 - T) ** 1.1) * (1 + .7 * np.exp(-T / .05)); br = vm.Branches(pts, rad[None] * np.ones((B, 1)), C["sway"] * ln[:, None] * T[None] ** 2, ph, ln, np.zeros(B, int), np.zeros(B)); sd0 = unit(np.cross(h, Z)); live = np.minimum(tone, .38) * .9
    if lod < 2: spare(m, br, (5, 3)[lod], mat, live)
    elif lod == 2:       # the stalk is one narrow strip
        w = np.outer(np.ones(B), [.045, .034, .020, .007]); o = unit(sd0 + .8 * Z); P = np.stack([pts - o[:, None] * w[..., None], pts + o[:, None] * w[..., None]], 2).reshape(-1, 3); F = (np.arange(B)[:, None] * 8 + np.arange(3) * 2).reshape(-1, 1) + [0, 1, 3, 2]; sw = np.zeros((len(P), 3)); sw[:, 0] = np.repeat(br.sway.ravel(), 2); sw[:, 1] = np.repeat(ph, 8); m.add(P, F, np.tile([[0, .3], [1, .3], [1, .3], [0, .3]], (len(F), 1, 1)), mat, np.repeat(live, 8), sw)
    n, K1 = C["pairs"][lod], C["K"][lod]; full = C["K"][0]; i, k = np.repeat(np.arange(B), 2 * n), np.tile(np.arange(2 * n), B); sg = np.where(k % 2 == 0, 1., -1.); pair = k // 2; x = (pair + gl.uniform(.15, .85, len(i))) / n
    torn = np.sin(x * 23 + i * 2.1) * np.sin(x * 9.1 + i * 4.7 + sg); keep = (gl.random(len(i)) > gap[i]) & (torn < 1.02 - 1.6 * gap[i]); i, sg, pair, x = i[keep], sg[keep], pair[keep], x[keep]          # single leaflets missing, and whole stretches torn out by the wind
    pet = C["petiole"]; p, tan, _, sw = br.at(i, pet + (1 - pet) * x); sd, up = vm.side_up(tan); a = roll0[i] + roll1[i] * x ** 1.4; sd, up = np.cos(a)[:, None] * sd + np.sin(a)[:, None] * up, np.cos(a)[:, None] * up - np.sin(a)[:, None] * sd
    prof = np.clip(.42 + 1.9 * x, 0, 1) * np.clip(np.sqrt(np.maximum(1.0 - x, 0) * 2.3), .22, 1); L_ = C["leaflet"] * leaflet * prof * gl.uniform(.84, 1.08, len(i)); ang = 1.12 - .74 * x ** 1.5 + gl.normal(0, .07, len(i)); v = C["vee"] + gl.normal(0, .10, len(i)) + C["ranks"] * np.array([1., -.75, .35, -1.])[(pair + (sg > 0)) % 4] * np.clip(1.2 - .5 * x, 0, 1)
    dr = np.cos(ang)[:, None] * tan + np.sin(ang)[:, None] * (sg[:, None] * np.cos(v)[:, None] * sd + np.sin(v)[:, None] * up); cover = {3: .63, 2: .55, 1: .225}          # part of length x width that a leaflet of so many joints covers
    W = C["width"] * (.62 + .38 * np.sin(np.pi * np.clip(.15 + .75 * x, 0, 1))) * (C["pairs"][0] / n) * cover[full] / cover[K1] * grow
    vp._ribbons(m, p, dr, L_, np.minimum(W, (.5, .6, 1.3, 2.)[lod] * L_), hang[i] * soft[i] * gl.uniform(.7, 1.3, len(i)) * (1. if K1 > 1 else .8), K1, mat, np.clip(tone[i] + gl.normal(0, .06, len(i)), 0, 1), sw, ph[i], False)

def crown(g, n, el, wild, comb):
    """Fronds in the golden spiral: directions and age 0 (spear) .. 1 (oldest)."""
    q = (np.arange(n) + g.uniform(0, 1, n)) / n; a = np.arange(n) * vm.GOLDEN + g.normal(0, 1.2 * wild, n); e = np.radians(el[0] + (el[1] - el[0]) * q ** 1.15 + g.normal(0, 45 * wild, n)); d = np.stack([np.cos(a) * np.cos(e), np.sin(a) * np.cos(e), np.sin(e)], 1); return unit(d + np.array([1., .2, .04]) * comb * (.35 + .65 * q)[:, None]), q
def hanging(g, n, lo=-84, hi=-58): a, e = g.uniform(0, TAU, n), np.radians(g.uniform(lo, hi, n)); return np.stack([np.cos(a) * np.cos(e), np.sin(a) * np.cos(e), np.sin(e)], 1)

def stem(name, var, P):
    """Middle line and radius of the trunk, 121 points from 20 cm below the ground."""
    g = np.random.default_rng([zlib.crc32(name.encode()), var, 5]); H, r = P["H"][var], P["r"][var]; z = np.linspace(-.2, H, 121); u = np.clip(z / H, 0, 1); az = g.uniform(0, TAU); s = 3.2 if name == "palm_coconut" else 1.2; off = P["lean"][var] * (1 - np.exp(-s * u)) / (1 - math.exp(-s))          # a coconut leans from the foot and grows back up to the light
    c = np.stack([np.cos(az) * off, np.sin(az) * off, z], 1); w = .012 * P["lean"][var] + .02; c[:, 0] += w * np.sin(u * 7 + var) * u; c[:, 1] += w * np.sin(u * 5.3 + 2 * var) * u
    r = r * {"palm_coconut": 1 - .20 * u + .10 * np.clip((z - H + .5) / .5, 0, 1), "palm_royal": .88 + .17 * np.exp(-((u - (.40, .55, .3, .5)[var]) / .28) ** 2) - .20 * u ** 5, "palm_date": 1 - .06 * u + .12 * np.clip((z - H + .7) / .7, 0, 1), "palm_sabal": 1 + .06 * np.sin(u * 5 + var) + .10 * np.clip((z - H + .6) / .6, 0, 1)}[name]; return g, c, r

def bunches(m, g, top, n, k, lod, size, mat, reach, drop):
    """Fruit on hanging stalks below the crown: n bunches of about k."""
    a = np.arange(n) * TAU / n + g.normal(0, .35, n); i = np.repeat(np.arange(n), k); o = np.stack([np.cos(a), np.sin(a), 0 * a], 1); q = g.normal(0, 1, (len(i), 3)); keep = g.random(len(i)) < .85; ripe = np.clip(g.random(n)[i] + g.normal(0, .12, len(i)), 0, 1)
    p = top + o[i] * reach + unit(q) * g.uniform(.5, 1, (len(i), 1)) * [drop * .5, drop * .5, drop] - Z * (drop * 1.25); vm.stamp(m, vm.ellipsoid(.42, .42, .5, *(((8, 6), (6, 4)) if size > .1 else ((4, 2), (4, 2)))[lod]), p[keep], np.tile(np.eye(3), (int(keep.sum()), 1, 1)), size * g.uniform(.72, 1.08, int(keep.sum())) * (1, 1.1)[lod], mat, ripe[keep], .01, 0., 0., True)
def sprays(m, g, top, n, L_, tone, mat, lod, down):
    """Flower stalks: brushes of thin strips."""
    k = (12, 6)[lod]; a = np.repeat(g.uniform(0, TAU, n), k) + g.normal(0, .22, n * k); e = down + g.normal(0, .28, n * k); d = np.stack([np.cos(a) * np.cos(e), np.sin(a) * np.cos(e), np.sin(e)], 1); vp._ribbons(m, np.tile(top, (n * k, 1)), d, L_ * g.uniform(.6, 1.1, n * k), np.full(n * k, .022 * 12 / k), np.full(n * k, 1.1), 2, mat, np.clip(g.normal(tone, .05, n * k), 0, 1), np.full(n * k, .02), g.random(n * k), False)

def feather(name, var, lod):
    P = S[name]; m = Mesh(); g, c, r = stem(name, var, P); mat = "leaf." + name; top = c[-1]; sides, rings = ((20, 11, 7, 5), {"palm_coconut": (22, 11, 7, 5)}.get(name, (13, 8, 5, 4)))
    if lod == 3: r = r * 1.06          # a five-sided shadow is thinner than a round trunk
    trunk(m, c, r, lod, "bark." + {"palm_coconut": "palm_ring"}.get(name, name), {"palm_coconut": 1.1, "palm_royal": 1.6, "palm_date": .8}[name], 2.4, sides, rings, {"palm_coconut": (.85, .30), "palm_royal": (.30, .35), "palm_date": (.22, .3)}[name], {"palm_coconut": .16, "palm_royal": .03, "palm_date": .10}[name], var)
    if name == "palm_royal":       # the green shaft: rolled leaf bases, full below, narrow where the fronds leave it
        k = (11, 7, 4, 3)[lod]; q = np.linspace(0, 1, k); H = (1.65, 1.75, 1.25, 1.8)[var]; b = vm.Branches((top + Z * (q * H - .03)[:, None])[None], (r[-1] * (1.22 + .10 * np.sin(q * 3) - .66 * q ** 1.5) * (1 - .16 * np.exp(-q * 16)))[None], np.zeros((1, k)), np.zeros(1), np.array([H]), np.zeros(1, int), np.zeros(1)); vm.tubes(m, b, (18, 11, 7, 5)[lod], "palm.shaft", .55); foot = top; top = top + Z * H * .93
        if lod < 2 and var in (0, 3): sprays(m, np.random.default_rng(var + 60), foot - Z * .02 + 0 * Z, 2, .75, .16, mat, lod, -.55)
    if name == "palm_date" and lod < 2:       # stubs of cut fronds in their spiral: the diamond trunk
        gb = np.random.default_rng(var + 70); n = int(P["H"][var] / (.0145, .024)[lod]); z = P["H"][var] * (np.arange(n) + .5) / n; a = np.arange(n) * vm.GOLDEN; o = np.stack([np.cos(a), np.sin(a), 0 * a], 1); cc = np.stack([np.interp(z, c[:, 2], c[:, j]) for j in range(3)], 1); rr = np.interp(z, c[:, 2], r); R = np.stack([np.stack([-np.sin(a), np.cos(a), 0 * a], 1), unit(Z + .30 * o), unit(o - .30 * Z)], -1)
        young = np.clip((z - P["H"][var] + .9) / .9, 0, 1); boot = vm.Leaf([[-.5, 0, -.1], [.5, 0, -.1], [.36, .85, .10], [-.36, .85, .10], [0, .12, .20], [.20, .95, .36], [-.20, .95, .36]], [[0, 1, 4], [4, 1, 5], [1, 2, 5], [4, 5, 6], [0, 4, 6], [0, 6, 3], [6, 5, 2], [6, 2, 3]] if lod == 0 else [[0, 1, 4], [1, 5, 4], [4, 5, 6], [0, 4, 6]])
        vm.stamp(m, boot, cc + o * (rr * .93)[:, None], R, .17 * (1, 1.30)[lod] * gb.uniform(.88, 1.12, n) * (1 + .9 * young), "bark.palm_boot", gb.random(n), 0., 0., 0.)
    n = P["n"][var]; d, q = crown(g, n, P["el"][var], P["wild"], P["comb"]); ln = P["L"][var] * (.60 + .40 * np.minimum(1, q * 3.4 + .02)) * g.uniform(1 - 1.2 * P["wild"], 1.05, n)
    tone = np.clip(.88 - .36 * q ** 1.3 + g.normal(0, .045, n), .42, 1); old = (q > .86) & (g.random(n) < (.25 if var in (0, 2) else .7)); tone = np.where(old, g.uniform(.24, .40, n), tone); arc = (P["arc"][0] + (P["arc"][1] - P["arc"][0]) * q) * g.uniform(1 - 1.6 * P["wild"], 1 + 1.6 * P["wild"], n)
    out = {"palm_coconut": .12, "palm_royal": .10, "palm_date": .16}[name]; low = {"palm_coconut": .42, "palm_royal": .16, "palm_date": .55}[name]
    pinnate(m, g, top + d * out - Z * (low * q)[:, None], d, ln, arc, P, lod, GROW[name][lod], mat, tone, P["hang"][0] + (P["hang"][1] - P["hang"][0]) * q ** 1.3, P["gap"][var] * (.5 + q))
    n = P["dead"][var]
    if n: gd = np.random.default_rng([var, 80, len(name)]); d = hanging(gd, n); pinnate(m, gd, (top if name != "palm_royal" else foot + Z * .25) + d * (out if name != "palm_royal" else .26) - Z * low, d, P["L"][var] * gd.uniform(.62, .9, n), gd.uniform(.1, .45, n), P, lod, GROW[name][lod], mat, gd.uniform(.02, .13, n), np.full(n, 2.2), np.full(n, .34), .8)
    if lod < 2:
        gf = np.random.default_rng([var, 90])
        if name == "palm_coconut" and var in (1, 3): bunches(m, gf, top - Z * .25, (4, 3)[var == 3], 6, lod, .25, "fruit.coconut", .27, .22)
        if name == "palm_coconut" and var != 2: sprays(m, gf, top - Z * .1, 2, .8, .30, mat, lod, .1)
        if name == "palm_date" and var == 1: sprays(m, gf, top - Z * .2, 5, 1.0, .27, mat, lod, .0); bunches(m, gf, top - Z * .35, 5, 46, lod, .055, "fruit.date", .85, .26)
    return m

def fan(name, var, lod):
    """Sabal, the cabbage palm: a round head of fans. A fan is a pleated plate to about 40 % of its reach, then split into drooping points; its stalk runs on into it and bends it down (costa)."""
    P = S[name]; m = Mesh(); g, c, r = stem(name, var, P); mat = "leaf.palm_fan"; top = c[-1]; H = P["H"][var]; trunk(m, c, r * (1.06 if lod == 3 else 1), lod, "bark.palm_ring", 1.1, 2.0, (18, 10, 6, 5), (15, 8, 5, 4), (.35, .25), .08, var)
    if lod < 2:       # split stubs of old leaves, crosswise: over the whole trunk or only below the head
        gb = np.random.default_rng(var + 50); n = int(((190, 70), (46, 24), (74, 34), (34, 18))[var][lod]); reach = (H * .86, 1.1, H * .9, .8)[var]; q = np.sqrt((np.arange(n) + .5) / n) if var in (1, 3) else (np.arange(n) + .5) / n; z = H - reach * (1 - q); a = np.arange(n) * vm.GOLDEN; o = np.stack([np.cos(a), np.sin(a), 0 * a], 1); cc = np.stack([np.interp(z, c[:, 2], c[:, j]) for j in range(3)], 1); ti = np.stack([-np.sin(a), np.cos(a), 0 * a], 1); R = np.stack([ti, unit(Z + .42 * o + ti * np.where(np.arange(n) % 2, .55, -.55)[:, None]), unit(o - .42 * Z)], -1)
        boot = vm.Leaf([[-.26, 0, .04], [.26, 0, .04], [.12, 1, .06], [-.12, 1, .06], [0, .1, .16], [0, 1, .15]], [[0, 1, 4], [4, 1, 2], [4, 2, 5], [0, 4, 5], [0, 5, 3], [5, 2, 3]]); vm.stamp(m, boot, cc + o * .15, R, .40 * (1, 1.35)[lod] * gb.uniform(.75, 1.15, n), "bark.palm_boot", gb.random(n), 0., 0., 0.)
    def fans(d, q, dead):
        n = len(d); ln = np.where(dead, .8, 1.15) * g.uniform(.85, 1.12, n) * (1 if var != 2 else 1.1); ph, tn, size, tilt = g.random(n), g.random(n), g.uniform(.86, 1.08, n), g.normal(0, .22, n); gl = np.random.default_rng(int(g.integers(1 << 30))); K = 5; h = unit(d * [1, 1, 0] + 1e-6); e0 = np.arcsin(np.clip(d[:, 2], -1, 1)); p = top + d * .12 - Z * (.35 * q)[:, None]; pts = [p]
        for k in range(1, K): e = np.maximum(e0 - (.10 if dead else .40) * (k / (K - 1)) ** 1.5, -1.5); p = p + (np.cos(e)[:, None] * h + np.sin(e)[:, None] * Z) * (ln / (K - 1))[:, None]; pts.append(p)
        ix = ([0, 1, 2, 3, 4], [0, 2, 4], [0, 4], [0, 4])[lod]; T = np.array(ix) / 4; tone = tn * .12 if dead else np.clip(.86 - .36 * q + .12 * (tn - .5), .42, 1); br = vm.Branches(np.stack(pts, 1)[:, ix], np.outer(np.ones(n), .021 - .010 * T), np.outer(ln, .045 * T ** 2), ph, ln, np.zeros(n, int), np.zeros(n)); lod < 3 and spare(m, br, (4, 3, 3)[lod], mat, np.minimum(tone, .5))
        s = (38, 24, 13, 5)[lod]; i, k = np.repeat(np.arange(n), s), np.tile(np.arange(s), n); x = (k + .5) / s * 2 - 1; t = np.radians(118 * x); p, tan, _, sw = br.at(i, np.ones(len(i))); sd, up = vm.side_up(tan); a = tilt[i]; sd, up = np.cos(a)[:, None] * sd + np.sin(a)[:, None] * up, np.cos(a)[:, None] * up - np.sin(a)[:, None] * sd
        o = p + tan * (.30 * np.cos(t * .76))[:, None] - up * (.10 * np.cos(t * .76))[:, None]          # where a segment leaves the costa
        dr = unit(np.cos(t)[:, None] * tan + np.sin(t)[:, None] * sd + ((.34 + .25 * abs(x)) * (1 - .7 * dead))[:, None] * up if not dead else np.cos(t)[:, None] * tan + (.45 * np.sin(t))[:, None] * sd + .1 * up)
        L_ = (.98 if not dead else .85) * size[i] * (.74 + .26 * np.cos(t * .72)) * gl.uniform(.92, 1.05, len(i)); ac = unit(np.cross(dr, up)); nr = np.cross(ac, dr); half = np.radians(118) / s * .42 * L_ * GROW[name][lod]; pl = np.where(k % 2, 1., -1.) * (.30 if lod < 2 else .18); hang = (1.4 if dead else .60) * gl.uniform(.6, 1.45, len(i)) * (1 + .5 * q[i])
        def row(f, w): return o + dr * (L_ * f)[:, None] - Z * (hang * L_ * f ** 2.2 * .42)[:, None], ac * (half * w)[:, None] + nr * (half * w * pl)[:, None]
        rows = ((.0, .0), (.42, 1.), (.74, .66), (1., 0.)) if lod < 2 else ((.0, .0), (.46, 1.25), (1., 0.)); V, U = [], []
        for f, w in rows:
            a, b = row(f, w)
            if w: V += [a - b, a + b]; U += [[0, f], [1, f]]
            else: V.append(a); U.append([.5, f])
        F = np.array([[0, 1, 2], [1, 3, 4], [1, 4, 2], [3, 5, 4]] if lod < 2 else [[0, 1, 2], [1, 3, 2]]); V = np.stack(V, 1); M = V.shape[1]; U = np.array(U, float); w = np.empty((len(i), M, 3)); w[..., 0], w[..., 1], w[..., 2] = sw[:, None], ph[i][:, None], .075 * U[None, :, 1] ** 2
        m.add(V.reshape(-1, 3), (F[None] + (np.arange(len(i)) * M)[:, None, None]).reshape(-1, 3), np.broadcast_to(U[F][None], (len(i), len(F), 3, 2)).reshape(-1, 3, 2), mat, np.repeat(np.clip(tone[i] + gl.normal(0, .05, len(i)), 0, 1), M), w.reshape(-1, 3))
    n = P["n"][var]; d, q = crown(g, n, ((84, -34), (84, -38), (86, 0), (84, 12))[var], .12, .03); fans(d, q, False); n = P["dead"][var]
    if n: fans(hanging(g, n, -84, -62), np.full(n, .9), True)
    if lod < 2 and var == 1: sprays(m, np.random.default_rng(97), top - Z * .1, 3, 1.5, .27, mat, lod, .35)
    return m
def palm(name, var, lod): return (fan if name == "palm_sabal" else feather)(name, var, lod)
