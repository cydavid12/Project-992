"""Avenue, cross streets, pavements, markings, open cuts, tiled tunnel, signals, lamps and street furniture (lap coordinates 200..626)."""
import math, random
import bpy
import numpy as np
import ny_plan as plan
import ny_kit as nk
from ny_kit import B, M, Matrix, Vector, inst, light, rampbox, text, FLAT

KR, KL, FR, FL, CL, CR, H = plan.KERB_R, plan.KERB_L, plan.FACE_R, plan.FACE_L, plan.CUT_L, plan.CUT_R, plan.HALF
LAP, MID, MOUTH, EXIT = plan.LAP, plan.MID, plan.MOUTH, plan.EXIT
UP, DOWN, END = 250., 14. + LAP, MOUTH + LAP            # top of the exit cut, start of the entry cut, portal
JS = (plan.J0, plan.J1, plan.J2)
WALK = .15
R = random.Random(1912)


def road(col):
    b = B()
    xs = np.unique(np.round(np.r_[np.linspace(KL, KL + 1.2, 7), np.arange(KL + 1.5, KR - 1.2, .5), np.linspace(KR - 1.2, KR, 7)], 3)).tolist()
    ys = np.arange(UP, DOWN + .1, 1.).tolist(); n = len(xs)
    low = lambda x: -.03 * max(0., (x - 1.6) / 2.5) - .03 * max(0., (-5.4 - x) / 8.3)
    b.add([(x, y, low(x)) for y in ys for x in xs], [(j * n + i, j * n + i + 1, (j + 1) * n + i + 1, (j + 1) * n + i) for j in range(len(ys) - 1) for i in range(n - 1)], "NY_Asphalt", smooth=True)
    for s0, x0, x1 in ((1, KR, 80.), (-1, -88., KL)):    # cross streets
        for J in JS:
            ax = np.arange(x0, x1 + .01, (x1 - x0) / 60).tolist(); ay = np.linspace(J - H - 3.6, J + H + 3.6, 24).tolist(); m = len(ax)
            b.add([(x, y, -.031) for y in ay for x in ax], [(j * m + i, j * m + i + 1, (j + 1) * m + i + 1, (j + 1) * m + i) for j in range(23) for i in range(m - 1)], "NY_Asphalt", smooth=True)
    o = b.obj("NY_Road", col); puddles(o, b)


def cut_road(col, y0, y1, name):
    """Carriageway between the walls of a cut or tunnel."""
    b = B(); xs = np.linspace(CL + .8, CR - .8, 32).tolist(); n = len(xs); k = int((y1 - y0) / 1.)
    ys = np.linspace(y0, y1, k + 1).tolist()
    b.add([(x, y, FLAT(y)) for y in ys for x in xs], [(j * n + i, j * n + i + 1, (j + 1) * n + i + 1, (j + 1) * n + i) for j in range(k) for i in range(n - 1)], "NY_Asphalt", smooth=True)
    puddles(b.obj(name, col), b)


# settled trenches, kerb corners and the hollows where cars stand at the light: (x, y, half width, half length, depth)
LOWS = ((3.5, 351.5, .8, 3.4, 1.), (-2.0, 352.6, .75, 1.7, .95), (1.45, 356.2, .5, 1.1, .95), (-4.6, 357.6, 1.3, .8, 1.), (3.3, 379.5, .9, 2.6, 1.), (-.9, 377.2, .7, 1.3, .9), (-6.9, 349., .9, 2.2, .95), (-1.3, 296., 1.3, .7, .9), (1.2, 312., .5, 2.4, .9), (-.7, 405.5, .8, 1.5, .95), (2.9, 436., .8, 2.4, 1.), (-1.8, 520., .8, 1.7, .95), (.9, 548., .5, 2.2, .9))


def puddles(o, b, only=None):
    """Authored standing water: gutters, wheel ruts and low spots. only = materials that take part."""
    v = np.array(b.v); x, y = v[:, 0], v[:, 1]
    q = lambda f, a, p: np.sin(x * f + p + 1.7 * np.sin(y * a + p))
    n = (q(.9, .23, 1.) + q(1.7, .11, 4.) + np.sin(y * .37 + 2. * np.sin(x * .8)) + np.sin(y * .083)) / 4
    edge = np.clip(np.maximum(1 - (KR - x) / .9, 1 - (x - KL) / .9), 0, 1) * (np.abs(v[:, 2]) < .05)
    rut = sum(np.exp(-((np.abs(x - c) - .82) / .2) ** 2) for c in (0., plan.INNER, plan.ON1, plan.ON2))
    lows = sum(np.exp(-(((x - a) / p) ** 2 + ((y - c) / q) ** 2) ** 2) * k for a, c, p, q, k in LOWS)
    val = np.clip(np.maximum(edge * (.65 + .4 * n), lows) + np.clip((n - .28) * 1.5, 0, .8) + np.clip((n - .28) * 1.5, 0, .8) + .30 * rut * np.clip(n + .35, 0, 1), 0, 1)
    if only:
        use = np.zeros(len(val)); ok = {i for i, m in enumerate(b.mats) if m in only}
        for f, m in zip(b.f, b.m):
            if m in ok:
                use[f] = 1.
        val = val * use
    o.data.attributes.new("p992_puddle", "FLOAT", "POINT").data.foreach_set("value", val.astype("f"))


def strip(b, x0, x1, y0, y1, mat="NY_Paint", lift=.003):
    n = max(1, int((y1 - y0) / 1.5)); m = max(1, int((x1 - x0) / 1.5))
    zz = lambda x, y: FLAT(y) - (.03 * max(0., (x - 1.6) / 2.5) + .03 * max(0., (-5.4 - x) / 8.3) if UP <= y <= DOWN and KL <= x <= KR else .031 if UP < y < DOWN else 0.)
    b.grid(m, n, lambda u, v: (x0 + (x1 - x0) * u, y0 + (y1 - y0) * v, zz(x0 + (x1 - x0) * u, y0 + (y1 - y0) * v) + lift), mat)


def ribbon(b, x, w, y0, y1, mat="NY_Paint", lift=.003, step=1.5):
    """Painted line whose centre follows x(y)."""
    n = max(1, math.ceil((y1 - y0) / step)); ys = [y0 + (y1 - y0) * i / n for i in range(n + 1)]
    h = lambda q, y: FLAT(y) - (.03 * max(0., (-5.4 - q) / 8.3) if UP <= y <= DOWN else 0.) + lift
    V = [(x(y) + e * w, y, h(x(y) + e * w, y)) for y in ys for e in (-1, 1)]
    b.add(V, [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(n)], mat)


def ramp_lines(b, y0, y1):
    """Lines of a ramp: the oncoming side parts from ours round the island between the tubes."""
    ribbon(b, lambda y: plan.YELLOW + .11, .05, y0, y1, "NY_PaintYellow"); ribbon(b, lambda y: plan.YELLOW - .11 + plan.shift(y), .05, y0, y1, "NY_PaintYellow")
    ribbon(b, lambda y: -1.6, .06, y0, y1); ribbon(b, lambda y: -8. + plan.shift(y), .06, y0, y1); ribbon(b, lambda y: 1.55, .05, y0, y1)
    a, e = (y0, y1) if plan.shift(y0) < plan.shift(y1) else (y1, y0)                                    # a = tube end, e = street end
    s = 1 if e > a else -1; y = a + s * 13.
    while (e - y) * s > 6. and plan.shift(y) < -.35:                                                 # yellow chevrons before the island nose
        g = -plan.shift(y); b.add([(plan.YELLOW, y, FLAT(y) + .003), (plan.YELLOW, y + s * .4, FLAT(y + s * .4) + .003), (plan.YELLOW - g, y - s * g + s * .4, FLAT(y - s * g + s * .4) + .003), (plan.YELLOW - g, y - s * g, FLAT(y - s * g) + .003)], [(0, 1, 2, 3) if s < 0 else (3, 2, 1, 0)], "NY_PaintYellow"); y += s * 2.4


def island(col):
    """Kerbed nose between the tubes: granite wall growing out of it, impact cushion, keep-right plate, wash lamp and a cabinet."""
    b = B(); X1 = plan.YELLOW - .42; X0 = -7.32
    for yp, s in ((END, -1), (EXIT, 1)):
        n = 7; ys = [yp + s * 1.75 * i for i in range(n + 1)]
        for a, e in zip(ys, ys[1:]):
            l0, l1 = X0 + (X1 - X0 - .5) * plan.smooth(4., 13., abs(a - yp)), X0 + (X1 - X0 - .5) * plan.smooth(4., 13., abs(e - yp)); p, q = sorted((a, e)); lp, lq = (l0, l1) if a < e else (l1, l0)
            zp, zq = FLAT(p), FLAT(q); V = [(lp, p, zp - .2), (X1, p, zp - .2), (X1, p, zp + .17), (lp, p, zp + .17), (lq, q, zq - .2), (X1, q, zq - .2), (X1, q, zq + .17), (lq, q, zq + .17)]
            b.add(V, [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (3, 2, 1, 0), (4, 5, 6, 7)], "NY_Kerb")
        y0, y1 = sorted((yp + s * .02, yp + s * 8.)); z = FLAT(yp + s * 8.)
        V = [(x, y, h) for y in (yp, yp + s * 8.) for x in (-6.55, -6.05) for h in (FLAT(y) + .1, FLAT(y) + (3.6 if y == yp else 1.55))]
        b.add(V, [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (1, 5, 7, 3)] if s < 0 else [(2, 3, 1, 0), (5, 7, 6, 4), (1, 5, 4, 0), (6, 7, 3, 2), (3, 7, 5, 1)], "NY_Stone")
        for i in range(8):                               # stepped coping
            t = i + .5; h = FLAT(yp) + 3.6 + (z + 1.55 - FLAT(yp) - 3.6) * t / 8.; ya = yp + s * t
            b.box((-6.66, ya - .5, h - .02), (-5.94, ya + .5, h + .16), "NY_StoneTrim", .025)
        c = yp + s * 9.6; z = FLAT(c)                    # cushion of yellow cells with a chevron face
        for i in range(3):
            y = c - s * (.9 - .85 * i); b.box((-6.75, y - .38, z + .17), (-5.85, y + .38, z + 1.0), "NY_Yellow", .07)
            for h in (.32, .62):
                b.box((-6.76, y - .385, z + h), (-5.84, y + .385, z + h + .11), "TK_Black", .05)
        y = c + s * 1.5; b.tube([(-6.3, y, z + .1), (-6.3, y, z + 2.5)], .035, "TK_Galv", 8)
        for f in (-1, 1):
            b.box((-6.6, y + f * .04 - .008, z + 1.65), (-6.0, y + f * .04 + .008, z + 2.4), "NY_White", .004)
            text(b, "KEEP", "Oswald", (-6.3, y + f * .055, z + 2.14), .14, "TK_Black", 0. if f < 0 else math.pi, .5); text(b, "RIGHT", "Oswald", (-6.3, y + f * .055, z + 1.94), .14, "TK_Black", 0. if f < 0 else math.pi, .5); text(b, ">", "Oswald", (-6.3, y + f * .055, z + 1.7), .17, "TK_Black", 0. if f < 0 else math.pi, .5)
        light("cutwash", (-6.3, yp + s * 3.4, FLAT(yp) + 3.9), (-6.3, yp + s * 12., FLAT(yp + s * 12.)), (1., .80, .54), 60., (.5, .3), 150, False, 110.)
    b.obj("NY_Island", col)


def lane_lines(b, y0, y1, dash=True):
    for x in (-.11, .11):
        strip(b, plan.YELLOW + x - .05, plan.YELLOW + x + .05, y0, y1, "NY_PaintYellow")
    y = y0
    while y < y1 - 1:
        e = min(y1, y + 3.05) if dash else y1
        for x in (-1.6, -8.):
            strip(b, x - .06, x + .06, y, e)
        y = y + 12.19 if dash else y1


def markings(col):
    b = B(); P = "NY_Paint"
    ramp_lines(b, plan.EXIT, UP); ramp_lines(b, DOWN, END)
    for a, c in ((UP, JS[0] - 12.6), (JS[0] + 12.4, JS[1] - 12.4), (JS[1] + 12.4, JS[2] - 12.4), (JS[2] + 12.4, DOWN)):
        lane_lines(b, a, c)
        if a >= UP:
            for x in (1.62, -11.2):
                strip(b, x - .05, x + .05, a, min(c, DOWN - 4))
    for J in JS:
        for s in (-1, 1):                               # ladder crossings on the avenue, stop lines
            y0 = J + s * 7.5
            x = KL + .35
            while x < KR - .3:
                strip(b, x, x + .305, y0 - 1.55, y0 + 1.55, P); x += .915
            lo, hi = (plan.YELLOW + .25, 1.55) if s < 0 else (-11.1, plan.YELLOW - .25)
            strip(b, lo, hi, J + s * 11.25 - .3, J + s * 11.25 + .3, P)
        for x0 in (KR + .5, KL - 3.6):                  # crossings of the side street
            y = J - H + .3
            while y < J + H - .3:
                strip(b, x0, x0 + 3.1, y, y + .305, P); y += .915
        for s, x in ((1, 9.5), (-1, KL - 5.2)):
            strip(b, x - .3, x + .3, J - H + .2, J + H - .2, P)
    # utility cuts with sealed joints, steel plates, crack sealant
    done = [(-.8, 294., .9, 300.), (-4., 400., -2.3, 405.)]          # steel plates below
    for _ in range(60):
        x0, y0 = R.uniform(KL + .5, 2.), R.uniform(UP + 2, DOWN - 12); w, l = R.choice(((1.1, 5.), (1.6, 3.2), (.7, 11.), (2.2, 2.6), (.9, 7.)))
        x1 = min(x0 + w, KR - .4); y1 = y0 + l
        if len(done) > 24 or any(x0 < c + .15 and x1 > a - .15 and y0 < d + .15 and y1 > b_ - .15 for a, b_, c, d in done):
            continue                                    # coplanar repairs would shade black where they overlap
        done.append((x0, y0, x1, y1))
        strip(b, x0, x1, y0, y1, "NY_Patch", .0016)
        for a, c, d, e in ((x0 - .03, x0 + .03, y0, y1), (x1 - .03, x1 + .03, y0, y1), (x0, x1, y0 - .03, y0 + .03), (x0, x1, y1 - .03, y1 + .03)):
            strip(b, a, c, d, e, "TK_Seal", .0022)
    tar(b)
    for x, y in ((-.7, 296.), (-3.9, 402.)):
        b.box((x, y, .001), (x + 1.5, y + 2.4, .024), "NY_Steel", .008)
    puddles(b.obj("NY_Markings", col), b, ("NY_Patch", "TK_Seal"))
    for x, y in [(R.uniform(-10., 1.2), R.uniform(UP, DOWN)) for _ in range(26)] + [(-.45, 330.), (.5, 344.), (1.05, 350.6), (-3.1, 353.9), (-.75, 358.3), (-.3, 385.), (.2, 541.), (.35, 558.)]:
        inst(cover(), "NY_Cover", col, (x, y, .002 - .03 * max(0., (-5.4 - x) / 8.3)), R.uniform(0, 6))


def tar(b):
    """Cracks sealed with bitumen, wandering along and across the lanes, denser where the camera stands or slows."""
    r = random.Random(5)
    for k in range(64):
        y = r.uniform(343., 361.) if k < 16 else r.uniform(376., 400.) if k < 24 else r.uniform(UP + 3, DOWN - 9); x = r.uniform(-8.5, 3.) if k > 12 else r.uniform(-4.4, 2.6)
        a = r.choice((0., 0., 1.35, 1.7)) + r.uniform(-.25, .25) + math.pi / 2 * (k % 3 == 0) * 0; n = r.randint(8, 26); P = []
        for i in range(n):
            P.append((x, y)); a += r.uniform(-.42, .42); x += .22 * math.sin(a); y += .22 * math.cos(a)
        if any(not (KL + .6 < p[0] < KR - .5) or any(abs(p[1] - J) < 4.6 and k < 16 for J in JS) for p in P):
            continue
        V = []; zz = lambda q, h: FLAT(h) - .03 * max(0., (q - 1.6) / 2.5) - .03 * max(0., (-5.4 - q) / 8.3)
        for i, p in enumerate(P):
            c, d = P[max(i - 1, 0)], P[min(i + 1, n - 1)]; u = Vector((d[0] - c[0], d[1] - c[1])).normalized(); w = r.uniform(.018, .042) * (.3 if i in (0, n - 1) else 1.)
            V += [(p[0] + e * u.y * w, p[1] - e * u.x * w, zz(p[0], p[1]) + .0026 + .00001 * k) for e in (-1, 1)]
        b.add(V, [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(n - 1)], "TK_Seal")


def cover():
    me = bpy.data.meshes.get("NY_Cover")
    if me:
        return me
    b = B()
    b.lathe([(.42, -.004), (.41, .003), (.352, .003), (.348, -.008), (.34, -.008), (.336, .004), (.29, .004), (.285, .0), (0, .0)], "TK_Iron", seg=40)
    for i in range(-5, 6):                              # waffle of raised studs
        for j in range(-5, 6):
            if i * i + j * j < 27:
                b.box((i * .05 - .016, j * .05 - .016, -.001), (i * .05 + .016, j * .05 + .016, .006), "TK_Iron", .003)
    return b.mesh("NY_Cover")


def pavements(col):
    """Rounded concrete blocks with a steel-faced kerb; the buildings stand on them."""
    b = B(); r = 3.6
    def block(pts, rad):
        area = sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(pts, pts[1:] + pts[:1]))
        if area < 0:
            pts, rad = pts[::-1], rad[::-1]
        o = nk.fillet(pts, rad); n = len(o)
        rings = [[(x, y, -.25) for x, y in o], [(x, y, WALK - .012) for x, y in o], [(x, y, WALK) for x, y in nk.inset(o, .012)], [(x, y, WALK) for x, y in nk.inset(o, .06)], [(x, y, WALK) for x, y in nk.inset(o, .34)]]
        for (lo, hi), m in zip(zip(rings, rings[1:]), ("NY_Steel", "NY_Steel", "NY_Steel", "NY_Kerb")):
            b.add(lo + hi, [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)], m)
        b.add(rings[-1], [tuple(range(n))], "NY_Walk")
    for k, c, x in ((KR, CR + .35, 80.), (KL, CL - .35, -88.)):
        block([(c, EXIT - 2), (c, UP - 3), (k, UP), (k, JS[0] - H), (x, JS[0] - H), (x, EXIT - 2)], [0, 0, 0, r, 0, 0])
        for J, Q in ((JS[0], JS[1]), (JS[1], JS[2])):
            block([(k, J + H), (k, Q - H), (x, Q - H), (x, J + H)], [r, r, 0, 0])
        block([(k, JS[2] + H), (k, DOWN), (c, DOWN + 3), (c, END + 1), (x, END + 1), (x, JS[2] + H)], [r, 0, 0, 0, 0, 0])
        for J in JS:                                    # detectable warning plates at the corners
            for s in (-1, 1):
                y = J + s * 7.5
                b.box((min(k, k + math.copysign(.95, k)) + (.3 if k > 0 else 0), y - 1.4, WALK - .01), (max(k, k + math.copysign(.95, k)) - (0 if k > 0 else .3), y + 1.4, WALK + .006), "TK_Tactile", .003)
    b.obj("NY_Pavement", col)
    d = B()                                             # basin grates and pavement vault gratings
    for y in [J + s * 10.6 for J in JS for s in (-1, 1)] + [312., 420., 452., 546.]:
        for x in (KR - .27, KL + .27):
            for i in range(9):
                d.box((x - .24, y - .42 + i * .1, -.05), (x + .24, y - .36 + i * .1, -.018), "TK_Iron", .003)
    for y in (283., 318., 396., 447., 531., 560.):
        for x in (KR + 1.2, KL - 2.4):
            for i in range(26):
                d.box((x, y + i * .1, WALK), (x + 1.2, y + i * .1 + .025, WALK + .004), "TK_Iron", 0)
            d.box((x - .05, y - .05, WALK), (x + 1.25, y + 2.65, WALK + .0015), "TK_Black", 0)
    d.obj("NY_Grates", col)


def cut_dress(b):
    """What a hundred years leave on a ramp wall: wash lamps, conduits, drain pipes, seep stains, cabinets, clearance plates and poster frames."""
    r = random.Random(77)
    for y0, y1, pr in ((EXIT, UP, 0), (DOWN, END, 1)):
        for s, x in ((1, CR), (-1, CL)):
            f = -s * math.pi / 2; X = lambda d0, d1: sorted((x - s * d0, x - s * d1))
            deep = [y for y in np.arange(y0 + 1.5, y1 - 2, 6.) if FLAT(y) < -1.1]
            for y in [q + 3. for q in deep if y0 + 1. < q + 3. < y1 - .6]:     # between the pilasters
                z = FLAT(y); top = .28
                b.box((X(.13, .34)[0], y - .13, top - .05), (X(.13, .34)[1], y + .13, top + .16), "TK_Galv", .03); b.box((X(.16, .32)[0], y - .10, top - .062), (X(.16, .32)[1], y + .10, top - .05), "NY_Panel", 0)
                light("cutwash", (x - s * .62, y, top - .02), (x + s * .10, y, z + .6), (1., .80, .54), 46., (.5, .24), 165, False, 105.)
                b.tube([(x - s * .07, y + 1.1, .45), (x - s * .07, y + 1.1, z + .5), (x - s * .16, y + 1.1, z + .28)], .055, "TK_Galv", 8)     # downpipe and its stain
                w = r.uniform(.25, .6); b.quad(*[(x - s * .006, y + 1.1 + (-s) * e * w * k, h) for e, h, k in ((-1, z + .22, 1.), (1, z + .22, 1.), (1, z + 1.7, .4), (-1, z + 1.7, .4))], "NY_Stain")
            if len(deep) > 2:
                P = [(x - s * .05, y, max(FLAT(y) + 2.05, -9)) for y in np.arange(deep[0] if pr else y0, (y1 if pr else deep[-1]) + .1, 1.5) if FLAT(y) + 2.05 < .3]
                if len(P) > 1:
                    b.tube(P, .03, "TK_Galv", 6, False); b.tube([(a, c, h + .09) for a, c, h in P], .02, "TK_Rubber", 6, False)
                y = deep[-2] + 3.3 if pr else deep[1] + 3.3; z = FLAT(y)
                b.box((X(0, .28)[0], y - .45, z + .3), (X(0, .28)[1], y + .45, z + 1.5), "NY_Green" if s > 0 else "NY_Steel", .02)
                y = deep[-3] + 3.2 if pr else deep[2] + 3.2; z = FLAT(y) + .75; h = min(1.5, .3 - z)
                if h > .9:                               # framed theatre bill
                    m = "NY_Bill_" + ("petals" if s > 0 else "city")
                    if m not in bpy.data.materials:
                        import ny_places; nk.led(m, ny_places.art(m.split("_")[-1]), gain=.35)
                    b.box((X(0, .06)[0], y - .8, z - .06), (X(0, .06)[1], y + .8, z + h + .06), "TK_AluDark", .01)
                    b.quad(*[(x - s * .065, y - s * e * .74, q) for e, q in ((-1, z), (1, z), (1, z + h), (-1, z + h))], m, (.05, 0., .8, 1.))


def cuts(col):
    """Granite-capped retaining walls with railings down to the portals, walkways and wall lamps."""
    b = B()
    for y0, y1 in ((EXIT, UP), (DOWN, END)):
        for s, x in ((1, CR), (-1, CL)):
            n = int((y1 - y0) / 2)
            for i in range(n):
                a, e = y0 + (y1 - y0) * i / n, y0 + (y1 - y0) * (i + 1) / n
                za, ze = FLAT(a), FLAT(e)
                V = [(x, a, za - .3), (x, e, ze - .3), (x, e, .55), (x, a, .55)]
                b.add(V, [(0, 1, 2, 3) if s < 0 else (3, 2, 1, 0)], "NY_Stone")
                if min(za, ze) < -.05:
                    w = x - s * .8
                    V = [(q, yy, zz + h) for yy, zz in ((a, za), (e, ze)) for q, h in ((w, -.1), (w, .2), (x, .2))]
                    b.add(V, [(0, 1, 4, 3), (1, 2, 5, 4)] if s < 0 else [(3, 4, 1, 0), (4, 5, 2, 1)], "NY_Kerb")
                b.box((min(x, x + s * .36), a, .5), (max(x, x + s * .36), e - .01, .68), "NY_StoneTrim", .02)
                for q in range(8):
                    b.box((x + s * .17 - .011, a + (e - a) * (q + .5) / 8 - .011, .68), (x + s * .17 + .011, a + (e - a) * (q + .5) / 8 + .011, 1.45), "NY_PoleDark", 0)
            b.box((x + s * .17 - .03, y0, 1.42), (x + s * .17 + .03, y1, 1.47), "NY_PoleDark", .01)
            b.box((x + s * .17 - .02, y0, .82), (x + s * .17 + .02, y1, .85), "NY_PoleDark", 0)
            for y in np.arange(y0 + 5, y1 - 4, 9.):    # posts with globes
                b.lathe([(.12, .68), (.10, .8), (.06, .9), (.045, 1.9), (.07, 1.95)], "NY_PoleDark", (x + s * .17, y, 0), 14)
                b.lathe([(.0, 1.93), (.12, 1.99), (.165, 2.12), (.12, 2.25), (0, 2.3)], "NY_Panel", (x + s * .17, y, 0), 16)
                light("globe", (x - s * .1, y, 2.1), (x - s * 1.2, y, .2), (1., .86, .66), 34., (.3, .3), 178, False, 80.)
            for y in np.arange(y0 + 1.5, y1 - 2, 6.):   # pilasters, weep holes and a drain channel break up the long wall
                z = FLAT(y)
                if z < -.7:
                    b.box((min(x, x - s * .13), y - .32, z + .2), (max(x, x - s * .13), y + .32, .5), "NY_StoneTrim", .025)
                    for q in (1.6, 3.2, 4.6):
                        b.box((min(x, x - s * .012), y + q - .04, z + .48), (max(x, x - s * .012), y + q + .04, z + .56), "TK_Black", 0)
        yn, d = (y0, 1) if y0 == EXIT else (y1, -1)
    cut_dress(b); b.obj("NY_Cuts", col)
    for y0, y1, t in ((UP - .2, UP, 0), (DOWN, DOWN + .2, 1)):   # crash cushions at the wall noses
        q = B()
        for x in (CR + .18, CL - .18):
            q.box((x - .32, y0 - .5, 0), (x + .32, y1 + .5, .95), "NY_Yellow", .06)
            for h in (.25, .55):
                q.box((x - .325, y0 - .505, h), (x + .325, y1 + .505, h + .12), "TK_Black", .06)
        q.obj(f"NY_Nose{t}", col)


# ---------------------------------------------------------------------------------------------------------------- tunnel
SEC = [(CL, .2), (CL, 3.6), (CL + .35, 4.45), (CL + 1.2, 5.1), (CR - 1.2, 5.1), (CR - .35, 4.45), (CR, 3.6), (CR, .2)]


def tunnel(col, y0=MOUTH, y1=EXIT, lit=None, tag=""):
    """Tiled bore: warm-white fittings in the entry half, riveted ventilation ducts and cool lamps in the exit half."""
    lit = lit or (y0, y1)
    b = B(); n = len(SEC)
    ys = np.linspace(y0, y1, int((y1 - y0) / 2) + 1).tolist()
    for a, e in zip(ys, ys[1:]):
        for i in range(n - 1):
            p, q = SEC[i], SEC[i + 1]
            side = i in (0, n - 2)
            for h0, h1, m in ((.0, .38, "NY_Tile"), (.38, .47, "NY_TileBand"), (.47, 1., "NY_Tile")) if side else ((0., 1., "TK_Concrete"),):
                f = (lambda t: (p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t))
                u, v = f(h0 if i != n - 2 else 1 - h1), f(h1 if i != n - 2 else 1 - h0)
                b.quad((u[0], a, FLAT(a) + u[1]), (u[0], e, FLAT(e) + u[1]), (v[0], e, FLAT(e) + v[1]), (v[0], a, FLAT(a) + v[1]), m)
        for s, x in ((1, CR), (-1, CL)):               # raised walkway with a steel edge
            w = x - s * .8
            V = [(q, yy, FLAT(yy) + h) for yy in (a, e) for q, h in ((w, -.1), (w, .2), (x, .2))]
            b.add(V, [(0, 1, 4, 3), (1, 2, 5, 4)] if s < 0 else [(3, 4, 1, 0), (4, 5, 2, 1)], "NY_Kerb")
            b.box((x - s * .06 - .02, a + .9, FLAT(a + .9) + .62), (x - s * .06 + .02, a + 1.0, FLAT(a + .9) + .70), "NY_Reflector", 0)
    for s, x in ((1, CR), (-1, CL)):
        rampbox(b, *sorted((x - s * .74, x - s * .70)), y0, y1, 1.12, 1.17, "TK_Galv")
        rampbox(b, *sorted((x - s * .74, x - s * .70)), y0, y1, .66, .70, "TK_Galv")
        for y in np.arange(y0 + 1, y1, 2.):
            z = FLAT(y); b.box((x - s * .72 - .02, y - .02, z + .2), (x - s * .72 + .02, y + .02, z + 1.14), "TK_Galv", 0)
        for j, h in enumerate((3.78, 3.9, 4.02)):
            P = [(x - s * (.16 + .1 * j), y, FLAT(y) + h + (.03 if k % 2 else 0)) for k, y in enumerate(np.arange(y0 + .2, y1, 2.))]
            b.tube(P, (.035, .022, .03)[j], ("TK_Rubber", "TK_Galv", "TK_Rubber")[j], 6, False)
        for y in np.arange(y0 + 14., y1 - 4, 36.):     # hydrant and telephone recess doors
            z = FLAT(y); b.box((min(x, x - s * .10), y, z + .75), (max(x, x - s * .10), y + .9, z + 1.85), "NY_Red" if s > 0 else "NY_Blue", .015)
    for y in np.arange(y0 + 4., y1 - 1., 6.):          # ring joints
        z = FLAT(y)
        for i in range(n - 1):
            p, q = SEC[i], SEC[i + 1]
            c = lambda t, k: (-4.8 + (t[0] + 4.8) * k, y, z + (3. + (t[1] - 3.) * k if t[1] > 3. else t[1]))
            P, Q, P2, Q2 = c(p, .987), c(q, .987), c(p, 1.), c(q, 1.)
            o = lambda v, d: (v[0], v[1] + d, v[2])
            b.add([o(P2, -.13), o(Q2, -.13), o(Q, -.1), o(P, -.1), o(P2, .13), o(Q2, .13), o(Q, .1), o(P, .1)], [(3, 2, 1, 0), (7, 6, 2, 3), (4, 5, 6, 7)], "TK_ConcreteDark")
    for i, y in enumerate(np.arange(max(y0, lit[0]) + 2.5, min(y1, lit[1]) - .5, 6.)):
        cool = y > MID
        for x in (-1.4, -8.2):
            z = FLAT(y) + 4.95
            b.box((x - .19, y - 1.1, z), (x + .19, y + 1.1, z + .15), "TK_Galv", .02)
            b.box((x - .15, y - 1.03, z - .012), (x + .15, y + 1.03, z + .002), "NY_TunnelLampCool" if cool else "NY_TunnelLamp", 0)
            light("tunnel", (x, y, z - .04), (x, y, z - 3), (.76, .91, 1.) if cool else (1., .97, .88), 120., (.26, 2.), 165, True, 175., "tunnel" + tag)
    d0, d1 = max(y0, MID + 2.), y1 - 3.                # riveted ducts, arrival side
    if d1 - d0 > 8:
        for x in (-11.2, 1.6):
            for y in np.arange(d0, d1 - 3, 3.):
                e = y + 2.96
                V = [(x + .55 * math.cos(a), yy, FLAT(yy) + 4.32 + .55 * math.sin(a)) for yy in (y, e) for a in np.linspace(0, 2 * math.pi, 21)[:-1]]
                b.add(V, [(k, (k + 1) % 20, 20 + (k + 1) % 20, 20 + k) for k in range(20)], "NY_Duct", smooth=True)
                for yy in (y, e):                       # flange with rivets
                    z = FLAT(yy) + 4.32
                    b.lathe([(.55, -.03), (.60, -.03), (.60, .03), (.55, .03)], "NY_Duct", (x, yy, z), 20, "y", False)
                for yy in (y + .16, e - .16):
                    z = FLAT(yy) + 4.32
                    for k in range(18):
                        a = 2 * math.pi * k / 18; c = (x + .555 * math.cos(a), yy, z + .555 * math.sin(a))
                        b.cbox(c, (.034, .034, .034), "NY_Duct", .010)
                    b.box((x - .02, yy - .02, z + .5), (x + .02, yy + .02, z + .9), "TK_Galv", 0)
    lane_lines(b, y0, y1, False)
    b.obj("NY_Tunnel" + tag, col)
    cut_road(col, y0, y1, "NY_TunnelRoad" + tag)


def stop_wall(col, y):
    b = B(); z = FLAT(y); b.box((CL - 1, y - .1, z - 1), (CR + 1, y + .1, z + 7), "TK_Black", 0); b.obj("NY_TunnelEnd", col)


# ---------------------------------------------------------------------------------------------------------------- signals and lamps
def head(b, at, face, j, bracket=True):
    """Vertical yellow three-section LED head, 305 mm lenses. face -1 is seen by the car."""
    x, y, z = at
    for i, m in enumerate(("NY_SigR", "NY_SigA", "NY_SigG")):
        zc = z + (1 - i) * .356
        b.box((x - .175, y - .10, zc - .174), (x + .175, y + .10, zc + .174), "NY_Yellow", .03)
        f = y + face * .102
        b.lathe([(0, 0.), (.146, 0.)] if face > 0 else [(.146, 0.), (0, 0.)], m + str(j), (x, f + face * .002, zc), 24, "y", False)
        V = [(x + rr * math.cos(a), f + face * d * (.45 + .55 * max(math.sin(a), 0.)), zc + rr * math.sin(a)) for d in (0., .24) for rr in (.158,) for a in np.linspace(-.5, math.pi + .5, 21)]
        b.add(V, [(k, k + 1, k + 22, k + 21) for k in range(20)] + [(k + 21, k + 22, k + 1, k) for k in range(20)], "NY_Yellow", smooth=True)
    if bracket:
        b.tube([(x, y, z + .53), (x, y, z + .95)], .024, "TK_Galv", 8)


def hand(b, at, yaw, j):
    """Pedestrian head: orange hand and white walking figure as LED dots."""
    T = Matrix.Translation(at) @ Matrix.Rotation(yaw, 4, "Z"); q = B()
    q.box((-.23, -.11, -.23), (.23, .11, .23), "TK_Black", .02)
    for gx in range(-8, 9):
        for gz in range(-8, 9):
            X, Zz = gx * .022, gz * .022
            palm = -.13 < Zz < .02 and abs(X) < .075 or .02 <= Zz < .15 and min(abs(X - c) for c in (-.066, -.022, .022, .066)) < .012 or -.05 < Zz < .04 and .075 <= X < .13 and abs(Zz - (X - .115)) < .03
            man = math.hypot(X + .0, Zz - .13) < .03 or abs(X) < .03 and -.03 < Zz < .1 or -.16 < Zz <= -.03 and (abs(X - (-.03 - Zz) * .5) < .017 or abs(X + (-.03 - Zz) * .6) < .017)
            for on, m in ((palm, "NY_Hand"), (man, "NY_Man")):
                if on:
                    y = -.112 if m == "NY_Hand" else -.1125
                    q.quad((X - .008, y, Zz - .008), (X + .008, y, Zz - .008), (X + .008, y, Zz + .008), (X - .008, y, Zz + .008), m + str(j))
    b.merge(q, T)


NAMES = (("ALDERMAN ST", "MERIDIAN AV"), ("LANTERN ST", "MERIDIAN AV"), ("ORCHESTRA ST", "MERIDIAN AV"))


def signals(col):
    for j, J in enumerate(JS):
        b = B()
        for s, xp, xs in ((1, KR + .75, (-.55, plan.INNER - .3)), (-1, KL - .75, (plan.ON2 + .1, plan.ON1 + .1))):   # far-side mast arms
            y = J + s * 9.7
            b.lathe([(.24, WALK), (.24, WALK + .1), (.15, WALK + .35), (.115, 1.3), (.095, 6.3), (0, 6.36)], "TK_Galv", (xp, y, 0), 16)
            e = xs[-1] - .5 * s if s > 0 else xs[-1] + .5
            b.tube([(xp, y, 5.75), (xp + (e - xp) * .35, y, 6.2), (e, y, 6.36)], [.07, .055, .04], "TK_Galv", 10)
            b.tube([(xp, y, 6.25), (xp + (e - xp) * .45, y, 6.24)], .012, "TK_Galv", 6)
            for x in xs:
                head(b, (x, y, 5.32), -s, j)
            b.box((xp - .19, y - .3 * s - .13, 1.5), (xp + .19, y - .3 * s + .13, 2.25), "TK_Galv", .02)
            head(b, (xp + .0, y - s * .28, 3.35), -s, j, False)
            w = B()                                     # street name plates, white on green, both faces
            for dx, dz, nm, ln in ((-1.5 * s, 5.2, 1, 1.25), ):
                for f in (-1, 1):
                    text(w, NAMES[j][1], "Oswald", (xp + dx, y + f * .022, dz - .075), .15, "NY_White", 0. if f < 0 else math.pi, 1.1)
                w.box((xp + dx - .62, y - .018, dz - .12), (xp + dx + .62, y + .018, dz + .12), "NY_Green", .008)
            xb = xp - 3.0 * s
            for f in (-1, 1):
                text(w, NAMES[j][0], "Oswald", (xb, y + f * .022, 5.98 - .09), .18, "NY_White", 0. if f < 0 else math.pi, 1.35)
            w.box((xb - .76, y - .018, 5.98 - .15), (xb + .76, y + .018, 5.98 + .15), "NY_Green", .008)
            b.merge(w)
            hand(b, (xp - .1 * s, y - s * .05, 2.75), math.pi / 2 if s < 0 else -math.pi / 2, j)
            light("signal", (xs[0], y - s * .2, 5.3), (xs[0], y - s * 6, 0), (1., .03, .02), 9., (.3, .9), 130, False, 80., junction=j)
        for xp, y, yaw in ((KR + .75, J - 9.7, -math.pi / 2), (KL - .75, J + 9.7 - 19.4, math.pi / 2)):   # near-side pedestrian posts
            b.tube([(xp, y, WALK), (xp, y, 3.1)], .055, "TK_Galv", 12)
            hand(b, (xp + (.16 if xp < 0 else -.16), y, 2.75), yaw, j)
        b.obj(f"NY_Signals{j}", col)


def set_signals(t):
    """Lamp state at loop second t. Returns the three avenue phases."""
    out = []
    for j in range(3):
        c = plan.signal(j, t); out.append(c)
        for q, on, e in (("R", "red", 24.), ("A", "amber", 20.), ("G", "green", 15.)):
            nk.power(f"NY_Sig{q}{j}", e if c == on else .03)
        # heads across the avenue: walk early in the red, flashing hand while the road clears, then steady
        walk = flash = False
        if c == "red":
            t0 = {0: 44., 1: plan.RED, 2: 11.}[j]; q = t % 60. - t0
            walk, flash = 1.5 <= q < 7., 7. <= q < 14.5 and (q * 1.0) % 1. < .5
            still = q >= 14.5 or q < 1.5
        else:
            still = True
        nk.power(f"NY_Man{j}", 12. if walk else .03); nk.power(f"NY_Hand{j}", 14. if flash or still else .03)
    return out


def lamp_mesh():
    b = B()
    b.lathe([(.22, 0), (.22, .06), (.15, .12), (.14, .9), (.105, 1.), (.062, 8.6), (.0, 8.62)], "TK_Galv", seg=8, smooth=False)
    b.tube([(0, 0, 8.45), (-.35, 0, 8.85), (-1.3, 0, 9.12), (-2.3, 0, 9.18)], [.05, .042, .036, .032], "TK_Galv", 10)
    b.lathe([(0, 0), (.0, 0)], "TK_Galv")
    b.box((-3.0, -.17, 9.12), (-2.25, .17, 9.23), "TK_Galv", .04); b.box((-2.9, -.13, 9.108), (-2.4, .13, 9.122), "NY_LampHead", 0)
    b.box((-.10, -.16, 2.3), (.02, .16, 2.75), "NY_White", .004)      # blank regulation plate
    return b.mesh("NY_LampPole")


def lamps(col):
    me = lamp_mesh()
    ys_r, ys_l = (212., 241., 276., 305., 334., 382., 411., 440., 469., 492., 524., 553., 582., 610.), (226., 246., 290., 320., 349., 397., 426., 455., 484., 538., 567., 597., 619.)
    for s, x, ys in ((1, KR + .55, ys_r), (-1, KL - .55, ys_l)):
        for y in ys:
            x = (CR + .62 if s > 0 else CL - .62) if not UP < y < DOWN else KR + .55 if s > 0 else KL - .55
            inst(me, "NY_LampPole", col, (x, y, WALK), 0. if s > 0 else math.pi)
            light("street", (x - s * 2.65, y, 9.2), (x - s * 3.0, y, 0), (.86, .94, 1.), 330., (.6, .26), 150, True, 150.)


def furniture(col):
    """Steam stacks, bins, news boxes, hydrants, corner carts, trees in pits, bus shelter."""
    b = B()                                             # striped steam stack standing in the parking lane
    b.lathe([(.62, 0), (.62, .05), (.36, .14), (.33, .2)], "TK_Rubber", seg=24)
    for i in range(6):
        b.lathe([(.325 - .008 * i, .2 + i * .42), (.317 - .008 * i, .62 + i * .42)], ("NY_StackO", "NY_StackW")[i % 2], seg=28)
    b.lathe([(.285, 2.72), (.30, 2.74), (.27, 2.74), (.26, 1.6)], "NY_StackO", seg=28)
    st = b.mesh("NY_Stack")
    for x, y in STACKS:
        inst(st, "NY_Stack", col, (x, y, -.01), R.uniform(0, 6))
    b = B()                                             # wire mesh litter basket
    for k in range(28):
        a = 2 * math.pi * k / 28; b.tube([(.22 * math.cos(a), .22 * math.sin(a), .02), (.29 * math.cos(a), .29 * math.sin(a), .86)], .006, "NY_PoleDark", 4, False)
    for h in (.04, .3, .58, .86):
        rr = .22 + .07 * h / .86; b.lathe([(rr + .008, h - .01), (rr + .008, h + .012), (rr - .008, h + .012)], "NY_PoleDark", seg=24)
    b.lathe([(.21, .05), (.25, .68), (.12, .78), (0, .74)], "TK_Black", seg=12)
    bin_ = b.mesh("NY_Basket")
    b = B()                                             # news box
    b.box((-.24, -.2, .28), (.24, .2, 1.12), "NY_Blue", .02); b.box((-.19, -.215, .62), (.19, -.2, 1.02), "TK_Black", .004); b.box((-.05, -.05, 0), (.05, .05, .3), "NY_Steel", .004); b.box((-.2, -.18, 0), (.2, .18, .03), "NY_Steel", .004)
    news = b.mesh("NY_NewsBox")
    for J in JS:
        for s in (-1, 1):
            for x in (KR + .7, KL - .7):
                inst(bin_, "NY_Basket", col, (x, J + s * 12.2, WALK))
                if R.random() < .7:
                    for q in range(R.randint(2, 4)):
                        inst(news, "NY_NewsBox", col, (x + .05, J + s * (13.4 + q * .56), WALK), math.pi / 2 * (1 if x > 0 else -1) + R.uniform(-.05, .05), slots={0: R.choice(("NY_Blue", "NY_Red", "NY_Green", "NY_White", "NY_Yellow"))})
    for x, y in ((KR + .6, 298.), (KL - .6, 335.), (KR + .6, 401.), (KL - .6, 470.), (KR + .6, 548.)):
        nk.kit.place("fire_hydrant", col, (x, y, WALK), R.uniform(0, 6))
    for x, y in ((KR + .75, 311.), (KL - .8, 300.), (KR + .7, 460.), (KL - .8, 437.), (KL - .7, 557.), (KR + .8, 341.)):   # refuse put out for the night
        for q in range(R.randint(3, 6)):
            nk.kit.place("trashbag", col, (x + R.uniform(-.25, .35), y + q * .55, WALK), R.uniform(0, 6), scale=R.uniform(.9, 1.25))
        nk.kit.place("cardboard_box_01", col, (x + .1, y - .7, WALK), R.uniform(0, 3), scale=1.2)
    cart(col, (KR + 1.25, 380.5, WALK), "HOT PRETZELS", "PRETZELS  NUTS  COCOA"); cart(col, (KL - 1.25, 352.0, WALK), "NOODLE CART", "NOODLES  DUMPLINGS  TEA", math.pi); cart(col, (KR + 1.25, 527., WALK), "FALAFEL", "FALAFEL  RICE  LEMONADE")


STACKS = ((2.9, 432.), (-12.4, 321.), (2.9, 556.))


def cart(col, at, name, menu, rot=0.):
    """Stainless corner food cart, 2.4 x 1.3 m, with a striped umbrella, lit counter and original lettering."""
    b = B()
    b.box((-.65, -1.2, .42), (.65, 1.2, 1.12), "NY_Cart", .03); b.box((-.62, -1.17, 1.95), (.62, 1.17, 2.12), "NY_Cart", .03)
    for x in (-.6, .6):
        for y in (-1.15, 1.15):
            b.box((x - .02, y - .02, 1.1), (x + .02, y + .02, 1.97), "NY_Cart", .004)
    b.box((-.5, -1.05, 1.90), (.5, 1.05, 1.935), "NY_CartGlow", 0); b.box((-.55, -1.1, 1.12), (.55, 1.1, 1.16), "TK_Black", .004)
    for y in (-.8, -.3, .25, .75):
        b.box((-.42, y - .2, 1.16), (.3, y + .2, 1.36), ("NY_Yellow", "NY_Red", "NY_Cart", "NY_Awning")[int(y * 2 + 2) % 4], .03)
    for y in (-.75, .75):
        for x in (-.55, .55):
            b.lathe([(.21, -.04), (.24, -.03), (.24, .03), (.21, .04), (.05, .03), (0, .03)], "TK_Rubber", (x, y, .24), 20, "x")
    for f, x in ((-1, -.66), (1, .66)):
        text(b, name, "Bungee", (x, 0, .78), .2, "NY_Red", -math.pi / 2 if f < 0 else math.pi / 2, 2.1)
        text(b, menu, "Oswald", (x, 0, .56), .1, "TK_Black", -math.pi / 2 if f < 0 else math.pi / 2, 2.1)
    text(b, name, "Bungee", (0, -1.215, .72), .16, "NY_Red", 0., 1.15)
    n = 16
    for k in range(n):                                  # umbrella
        a, e = 2 * math.pi * k / n, 2 * math.pi * (k + 1) / n
        P = lambda r, t, z: (r * math.cos(t) + .1, r * math.sin(t), z)
        b.add([P(0, 0, 3.12), P(.75, a, 2.98), P(.75, e, 2.98), P(1.35, a, 2.66), P(1.35, e, 2.66), P(1.37, a, 2.52), P(1.37, e, 2.52)], [(0, 1, 2), (1, 3, 4, 2), (3, 5, 6, 4)], "NY_Umbrella" if (k // 2) % 2 else "NY_White")
    b.tube([(.1, 0, 2.1), (.1, 0, 3.16)], .02, "TK_Galv", 8)
    b.obj("NY_Cart_" + name.split()[0], col, at, rot)
    s = 1 if rot == 0 else -1
    light("cart", (at[0], at[1], at[2] + 1.88), (at[0] - s * .5, at[1] - .4, 0), (1., .74, .42), 26., (1., 2.), 170, False, 80.)


def build(col):
    road(col); cut_road(col, EXIT, UP, "NY_CutRoadA"); cut_road(col, DOWN, END, "NY_CutRoadB")
    markings(col); pavements(col); cuts(col); island(col); signals(col); lamps(col); furniture(col)
