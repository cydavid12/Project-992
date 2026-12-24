"""Crash props in the World/traffic mesh kernel (numpy only): open truck, recovery truck, police car, rail, cones, hydrant, load and debris pieces. Original, unbranded."""
import math
import numpy as np
import traffic_cars as tc
import traffic_flow as flow
import traffic_large as tl
from traffic_geo import Mesh, blob, fix_out, grid, lathe, rot, rounded, side_field, tube, unit
from traffic_large import box, boxes


def _light_bar(m, y, z, w, left, right, d=.13):
    """Roof bar with separate lamp modules under clear covers."""
    boxes(m, [((0, y, z), (w, d, .022), "Trim", .015), ((0, y, z + .05), (.09, d * .8, .03), "Trim", .012)])
    n = 4
    for i in range(n):
        for s, mat in ((1, right), (-1, left)):
            c = s * (.13 + (i + .5) * (w - .16) / n); boxes(m, [((c, y, z + .052), ((w - .16) / n / 2 - .008, d * .82, .032), mat, .014)])


def flatbed(lod=0):
    """Drop-side truck, 4.7 m bed, headboard, floor at 1.16 m."""
    WB = 4.2; y1, y0 = WB + 1.32, -1.95; sh = tl._cab(lod, y1, WB=WB); m = sh.mesh; b1 = y1 - 2.15
    boxes(m, [((0, (y0 + b1) / 2, 1.10), (1.15, (b1 - y0) / 2, .05), "Bed"), ((0, b1 - .03, 1.62), (1.13, .035, .50), "Accent")])
    for i in range(7):
        boxes(m, [((0, y0 + .4 + i * .72, 1.02), (1.1, .035, .04), "Under")])
    for s in (1, -1):
        for j in range(2):
            a, b = y0 + .03 + j * (b1 - y0) / 2, y0 + (j + 1) * (b1 - y0) / 2 - .03
            boxes(m, [((s * 1.135, (a + b) / 2, z), (.014, (b - a) / 2, .055), "Accent") for z in (1.21, 1.33)])
            boxes(m, [((s * 1.152, a + .12, 1.27), (.02, .03, .13), "Alu"), ((s * 1.152, b - .12, 1.27), (.02, .03, .13), "Alu")])
    boxes(m, [((0, y0 + .01, z), (1.12, .014, .055), "Accent") for z in (1.21, 1.33)])
    tl._chassis(m, y0 + .1, y1 - .8, 2.30); sh.y0 = y0; tl._tail_bar(sh, y0 - .01, .84, 2.3)
    sh.s.update(L=y1 - y0, H=2.62, y0=y0, twin=(True, False), arches=[(0, .46, .6, 0), (WB, .46, .58, 0)])
    return sh


def recovery(lod=0, tilt=0.):
    """Slide-bed recovery truck: tapered deck, winch, ratchet rails, wheel lift, amber bar."""
    WB = 4.6; y1, y0 = WB + 1.32, -2.6; sh = tl._cab(lod, y1, WB=WB); m = sh.mesh; b1 = y1 - 2.25; ym = (y0 + b1) / 2
    boxes(m, [((0, ym + .3, 1.06), (1.17, (b1 - y0) / 2 - .3, .045), "Bed"), *[((s * 1.17, ym, 1.09), (.035, (b1 - y0) / 2, .075), "Accent") for s in (1, -1)],
              *[((s * .42, ym, .98), (.06, (b1 - y0) / 2 - .1, .05), "Under") for s in (1, -1)]])
    P = np.array([[[x, y0 + .62, 1.105], [x, y0 + .02, .98]] for x in (-1.13, 1.13)]); g = grid(P, "Bed"); m.add(g); q = g.copy(); q.N = -q.N; q.V[:, 2] -= .05; q.F = q.F[:, ::-1]; m.add(q)
    for s in (1, -1):
        for y in np.arange(y0 + .7, b1 - .2, .55):
            boxes(m, [((s * 1.205, y, 1.09), (.006, .05, .02), "Marker", .003)])
    boxes(m, [((0, b1 - .10, 1.52), (1.12, .03, .035), "Alu"), ((0, b1 - .10, 2.05), (1.12, .03, .03), "Alu"), *[((x, b1 - .10, 1.58), (.03, .03, .50), "Alu") for x in (-1.09, -.4, .4, 1.09)]])
    d = lathe([(-.22, .02), (-.22, .15), (-.18, .15), (-.18, .10), (.18, .10), (.18, .15), (.22, .15), (.22, .02)], "Chrome2", 24, "x"); m.add(d.moved((0, b1 - .42, 1.27)))
    boxes(m, [((0, b1 - .42, 1.14), (.34, .16, .03), "Trim"), ((.32, b1 - .42, 1.27), (.09, .11, .11), "Trim", .02)])
    boxes(m, [((0, y0 + .15, .52), (.07, .5, .07), "Trim"), ((0, y0 - .30, .40), (.72, .05, .05), "Trim")])
    boxes(m, [((s * 1.0, 1.95, .66), (.16, .62, .22), "Accent", .02) for s in (1, -1)])
    tl._chassis(m, y0 + .3, y1 - .8, 2.30, tanks=False); sh.y0 = y0; tl._tail_bar(sh, y0 + .02, .84, 2.3); _light_bar(m, y1 - 1.25, 2.66, .78, "Beacon", "Beacon")
    sh.s.update(L=y1 - y0, H=2.8, y0=y0, twin=(True, False), arches=[(0, .46, .6, 0), (WB, .46, .58, 0)], deck=(y0 + .7, b1 - .75, 1.105))
    return sh


def _patrol(sh):
    """Plain patrol car: white with one broad dark band and a reflective line, roof bar, no lettering or crest."""
    m = sh.mesh
    m.paint(side_field(rounded([(-1.2, .50), (3.9, .50), (3.9, .80), (-1.2, .80)], .02), .55), "Livery", only=("Paint",))
    m.paint(side_field(rounded([(-1.2, .815), (3.9, .815), (3.9, .85), (-1.2, .85)], .005), .55), "Reflect", only=("Paint",)); _light_bar(m, 1.12, 1.475, .60, "BeaconL", "BeaconR", .14)


KINDS = {"inc_flatbed": (flatbed, 7.47), "inc_recovery": (recovery, 8.52), "inc_police": (None, 4.72)}


def register():
    """Adds the three vehicles to traffic's tables at run time, so Library.spawn knows them."""
    import traffic
    for k, (f, L) in KINDS.items():
        if k in traffic.KINDS:
            continue
        flow.LENGTH[k] = L; flow.FIXED[k] = {"inc_police": "white"}.get(k, "white"); traffic.STYLES[k] = ("steel",) if k != "inc_police" else ("steel", "ten")
        if k == "inc_police":
            tc.SHEETS[k] = {**tc.SHEETS["sedan"], "livery": _patrol}; traffic.KINDS[k] = dict(length=L, stand_in=False, group="car")
        else:
            tl.LARGE[k] = f; traffic.KINDS[k] = dict(length=L, stand_in=False, group="large")


# ------------------------------------------------------------------------------------------------ street furniture
def cone():
    """0.75 m cone, two reflective sleeves, heavy square foot."""
    m = _turn(
        [(.172, .03), (.158, .10), (.118, .30), (.121, .301), (.092, .44), (.087, .441), (.071, .52), (.074, .521), (.053, .62), (.048, .621), (.026, .735), (.012, .75), (.0, .75)], "Cone", 40)
    c = m.V[m.F].mean(1)[:, 2]; m.M[((c > .301) & (c < .44)) | ((c > .521) & (c < .62))] = "Sleeve"; m.add(box((0, 0, .016), (.20, .20, .016), "Rubber", .012)); return m


def _turn(prof, mat, n=32):
    """Turned shape about Z from (radius, z) pairs, with profile normals split at hard corners."""
    P = np.array(prof, float); a = np.linspace(0, 2 * np.pi, n, endpoint=False); out = Mesh()
    for (r0, z0), (r1, z1) in zip(P[:-1], P[1:]):
        d = np.array([z1 - z0, -(r1 - r0)]); d = d / (np.linalg.norm(d) + 1e-12); V, N, F = [], [], []
        for q in a:
            c, s = math.cos(q), math.sin(q); V += [[r0 * c, r0 * s, z0], [r1 * c, r1 * s, z1]]; N += [[d[0] * c, d[0] * s, d[1]]] * 2
        for i in range(n):
            j = (i + 1) % n; F += [[2 * i, 2 * j, 2 * j + 1], [2 * i, 2 * j + 1, 2 * i + 1]]
        out.add(Mesh(np.array(V), np.array(N), np.array(F), np.full(len(F), mat, object)))
    return out


def hydrant_mesh():
    """Cast street hydrant: flanged barrel, bonnet, three capped outlets. Origin at the pavement."""
    m = _turn([(.17, 0), (.17, .035), (.115, .04), (.105, .07), (.105, .46), (.145, .465), (.145, .50), (.12, .505), (.115, .56), (.085, .62), (.045, .655), (.03, .66), (.03, .705), (0, .705)], "Hydrant", 36)
    for a, r, l in ((0., .062, .17), (np.pi, .062, .17), (-np.pi / 2, .085, .19)):
        c = _turn([(r, 0), (r, l - .05), (r + .018, l - .05), (r + .018, l), (r * .5, l + .012), (.022, l + .012), (.022, l + .04), (0, l + .04)], "HydrantCap", 24); m.add(c.moved((0, 0, .38), rot("z", a) @ rot("y", np.pi / 2)))
    for i in range(8):
        a = i * np.pi / 4; m.add(blob((.135 * math.cos(a), .135 * math.sin(a), .508), (.013, .013, .014), "HydrantCap", 3, (6, 8)))
    return m


def stub():
    return _turn([(.17, 0), (.17, .035), (.10, .036), (.085, .02), (.0, .02)], "Hydrant", 32)


def rail(y0, y1, dent=None, side=1, post=2.0):
    """W-beam on steel posts; face at x = 0 towards -side. dent(y)->outward displacement in metres."""
    ys = np.unique(np.concatenate([np.arange(y0, y1 + .01, .5), np.arange(-12, 45, .08).clip(y0, y1)])) if dent else np.arange(y0, y1 + .01, .5); dent = dent or (lambda y: np.zeros_like(y))
    sec = np.array([(.035, .42), (.004, .45), (.0, .475), (.004, .50), (.075, .545), (.083, .565), (.083, .605), (.075, .625), (.004, .67), (.0, .695), (.004, .72), (.035, .75)]); d = dent(ys); g = np.random.default_rng(4)
    P = np.array([[[side * (x + q * (1 + .25 * math.sin(z * 40 + y * 3))), y, z - .10 * q] for x, z in sec] for y, q in zip(ys, d)]); m = grid(P, "Galv"); b = m.copy(); b.N = -b.N; b.F = b.F[:, ::-1]; b.V[:, 0] += side * .004; m.add(b)
    for y in np.arange(y0 + .3, y1, post):
        q = float(dent(np.array([y]))[0]) * .75; boxes(m, [((side * (.15 + q), y, .36), (.045, .03, .38), "Galv", .006), ((side * (.105 + q), y, .585), (.03, .05, .10), "Galv", .006), ((side * (-.006 + q), y, .585), (.008, .014, .014), "Galv", .004)])
    return m


def triangle():
    """Folding warning triangle, 0.45 m."""
    m = Mesh(); p = [np.array([.225 * math.sin(a), 0, .20 + .26 * math.cos(a)]) for a in (0, 2 * math.pi / 3, 4 * math.pi / 3)]
    for a, b in zip(p, p[1:] + p[:1]):
        m.add(tube([a, (a + b) / 2, b], .021, "Tail3", 8, k=6, e=4., flat=.35, up=(0, 1, 0)))
    boxes(m, [((0, 0, .03), (.20, .012, .012), "Trim"), ((0, 0, .03), (.012, .16, .010), "Trim")]); return m


# ------------------------------------------------------------------------------------------------ loose pieces, modelled at half size 1
def _irregular(g, n=9, t=1.):
    """Broken plate: jagged outline, slight bend, real thickness."""
    a = np.sort(np.linspace(0, 2 * np.pi, n, endpoint=False) + g.uniform(-.25, .25, n)); r = g.uniform(.62, 1.05, n); P = np.stack([np.cos(a) * r, np.sin(a) * r], 1).clip(-1, 1); bend = g.uniform(-1.2, 1.2); z = bend * (P[:, 0] ** 2 - .4); V, F, N = [], [], []
    top = np.column_stack([P, z + t]); bot = np.column_stack([P, z - t]); ct, cb = [0, 0, -.4 * bend + t], [0, 0, -.4 * bend - t]
    for i in range(n):
        j = (i + 1) % n
        for tri in ((ct, top[i], top[j]), (cb, bot[j], bot[i]), (top[i], bot[i], bot[j]), (top[i], bot[j], top[j])):
            k = len(V); V += [np.array(q, float) for q in tri]; q = np.cross(V[k + 1] - V[k], V[k + 2] - V[k]); N += [q / (np.linalg.norm(q) + 1e-12)] * 3; F.append([k, k + 1, k + 2])
    return np.array(V), np.array(N), np.array(F)


def template(kind, seed=0):
    """List of (Mesh in half-size units, weight) variants for a kind of loose piece. Half size of the real piece is passed for proportional bevels."""
    g = np.random.default_rng([seed, 3]); unit_box = lambda mat, h: _norm(box((0, 0, 0), h, mat, .012), h)
    if kind == "glass":
        out = []
        for i in range(3):
            m = box((0, 0, 0), (1, 1, 1), "Granule", .16); m.V = m.V * (1 + .14 * g.normal(0, 1, (1, 3))); out.append(m)
        return out
    if kind == "trim":
        out = []
        for i, mat in enumerate(("Paint", "Trim", "Trim", "Paint", "LensRed2", "Chrome2")):
            V, N, F = _irregular(g, 8 + i); out.append(Mesh(V, N, F, np.full(len(F), mat, object)))
        return out
    if kind == "boxes":
        m = unit_box("Card", (.30, .24, .21)); m.add(_norm(box((0, 0, .2105), (.30, .026, .001), "ParcelTape", .0004), (.30, .24, .21)), _norm(box((.3005, 0, .14), (.001, .026, .07), "ParcelTape", .0004), (.30, .24, .21))); return [m]
    if kind == "lemons":                                    # slatted crate with fruit on top
        h = (.20, .28, .13); m = Mesh()
        for s in (1, -1):
            boxes(m, [((s * .194, 0, z), (.006, .28, .034), "Crate", .002) for z in (-.085, .0, .085)] + [((0, s * .273, z), (.19, .007, .034), "Crate", .002) for z in (-.085, .0, .085)] + [((s * .18, q * .26, 0), (.012, .012, .128), "Crate", .002) for q in (1, -1)])
        boxes(m, [((0, 0, -.124), (.19, .27, .005), "Crate", .002)])
        for x in np.linspace(-.145, .145, 5):
            for y in np.linspace(-.225, .225, 7):
                q = blob((x + g.normal(0, .006), y + g.normal(0, .006), .098 + g.uniform(-.012, .014)), (.029, .037, .029), "Lemon", 2, (7, 10), R=rot("z", g.uniform(0, 6))); m.add(q)
        return [_norm(m, h)]
    if kind == "lemon":
        prof = [(0, -1.22), (.10, -1.20), (.20, -1.10), (.55, -.90), (.86, -.52), (1., -.05), (.90, .45), (.60, .86), (.24, 1.08), (.14, 1.22), (0, 1.25)]; m = _turn(prof, "Lemon", 14); d = unit(m.V * [1, 1, .7]); m.N = d; return [m]
    if kind == "hay":
        h = (.23, .46, .18); m = box((0, 0, 0), h, "Hay", .045); boxes(m, [((x, 0, 0), (.003, h[1] + .003, h[2] + .003), "Twine", .001) for x in (-.10, .10)]); return [_norm(m, h)]
    if kind == "snow":
        out = []
        for i in range(3):
            m = blob((0, 0, 0), (1, 1, 1), "SnowChunk", 2.6, (8, 12)); m.V = m.V * (1 + .16 * np.sin(m.V * g.uniform(3, 6, 3) + g.uniform(0, 6, 3)).sum(1, keepdims=True) * .6); out.append(m)
        return out
    if kind == "hydrant":
        m = hydrant_mesh(); m.V = m.V - [0, 0, .35]; return [_norm(m, (.13, .13, .36))]
    raise KeyError(kind)


def _norm(m, h):
    """Real-size mesh -> half-size units; normals are pre-scaled so that they come back right when stretched again."""
    m = m.copy(); m.V = m.V / np.asarray(h, float); return m
