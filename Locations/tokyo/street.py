"""Road, pavements, markings, drainage, guard rails, signals, poles and cables."""
import math, random
import bpy
import numpy as np
import lap
from kit import B, M, inst, lamp, place, rects, sag, Matrix, Vector

XL, XM0, XM1, XR = -2.4, 1.9, 2.6, 6.2  # kerb, median, median, kerb
FL, FR = -5.2, 9.2  # building faces
Y0, Y1 = -75., 215.
JN = (12.4, 20.6)  # junction with rounded pavement corners
CORNER = 1.6


# One built stretch of the lap. The still picture uses the default; loop.py swaps in the two stretches of the 60 s lap.
SEC = dict(
    dy=0., lap=0., flat="after",                       # local y + dy = lap coordinate; flat: "after" | "before" the tunnel centre
    road=[(-30, 1.), (-12, .5), (32, .2), (62, .5), (215., 1.5)], pave=(-75., 60.), lines=((-75., 4.7), (25., 60.)),
    median=((-75., 6.5), (25.5, 84.)), posts=(-75., 58.), bars=((-45., 6.), (27., 46.)),
    plots=((-105., 9.95), (23.05, 36.), (45., 60.)), yard=True, ground=True, prefix="", seed=16,
    manholes=((.25, -11.), (-.6, 1.6), (4.3, -2.5), (.35, 13.5), (4.7, 17.8), (.2, 27.6), (4.4, 31.), (.5, -34.)),
    gullies=(-52, -34, -18, -5.2, 5.9, 27.2, 41, 54), rails=((-70, -52), (-48, -30), (-26, -14), (-10, 4), (27.5, 57.5)),
    retain=((27.2, 60.),), poles_l=(-66, -40, -13.2, 25.9, 48.), poles_r=(-53, -27, 5.2, 29.5, 53.), ghost=(),
    spans=((2, 1), (2, 2), (3, 3)), extra=())
def profile(y):
    return lap.profile(y, SEC["lap"], SEC["flat"])


def road_z(y):
    return profile(y + SEC["dy"])


def _ss(a, b, x):
    t = min(max((x - a) / (b - a), 0), 1)
    return t * t * (3 - 2 * t)


def junction(y):
    return _ss(8.5, 11.5, y) * (1 - _ss(21.5, 25., y))


_R = np.random.default_rng(16)
_W = [(_R.uniform(.25, 1.1), _R.uniform(.12, .5), _R.uniform(0, 6.28), _R.uniform(.4, 1)) for _ in range(14)]


def undul(x, y):
    e = min(_ss(Y0, Y0 + 3., y), 1 - _ss(Y1 - 3., Y1, y)) if SEC["lap"] else 1.  # both ends meet the next stretch
    return e * sum(a * math.sin(kx * 2.2 * x + ky * 2.2 * y + p) for kx, ky, p, a in _W) / 8


def cross(x, y):
    """Crossfall and wear. Flat under the car so the tyres meet z = road_z."""
    j = junction(y)
    keep = _ss(1.0, 1.5, abs(x))
    f = 0.
    if x < -1.05:
        f = -.022 * (-1.05 - x) - .018 * _ss(-2.0, -2.35, x)
    elif x > XM1:
        f = .012 - .016 * (x - XM1) - .018 * _ss(5.8, 6.15, x)
    elif x > 1.05:
        f = .008 * (x - 1.05)
    f = f * (1 - j) - .008 * j * keep
    return f + keep * .0045 * undul(x, y)


def ground(x, y):
    return road_z(y) + cross(x, y)


def pave_h(y):
    """Pavement level: 120 mm kerb, dropped flush either side of the crossings, level where the road dives."""
    return .12 - .09 * _ss(5.4, 7.2, y) * (1 - _ss(25., 27., y))


def edges(a, b, seg):
    out = [a]
    for y, st in seg:
        while out[-1] < y - 1e-6:
            out.append(min(out[-1] + st, y))
    return [y for y in out if y <= b]


def road(coll):
    ys = edges(Y0, Y1, SEC["road"])
    xs = np.unique(np.round(np.concatenate([np.linspace(XL, -2.0, 6), np.linspace(-2, 2, 25), np.linspace(2, 5.8, 20), np.linspace(5.8, XR, 6)]), 4)).tolist()
    b, nx = B(), len(xs)
    V = [(x, y, ground(x, y)) for y in ys for x in xs]
    F = [(j * nx + i, j * nx + i + 1, (j + 1) * nx + i + 1, (j + 1) * nx + i) for j in range(len(ys) - 1) for i in range(nx - 1)]
    b.add(V, F, "TK_Asphalt", smooth=True)
    for sgn in (-1, 1):  # side road arms, running under the pavement corners
        ax = [(XL if sgn < 0 else XR) + sgn * .3 * i ** 1.7 for i in range(26)]
        ay = np.linspace(JN[0] - 2.4, JN[1] + 2.4, 46).tolist()
        n = len(ax)
        V = [(x, y, road_z(y) + (cross(XL if sgn < 0 else XR, y) if i == 0 else -.012 + .004 * undul(x, y) - .03 * (1 - junction(y)))) for y in ay for i, x in enumerate(ax)]
        F = [(j * n + i, j * n + i + 1, (j + 1) * n + i + 1, (j + 1) * n + i) for j in range(45) for i in range(n - 1)]
        b.add(V, [f if sgn > 0 else f[::-1] for f in F], "TK_Asphalt", smooth=True)
    o = b.obj("TK_Road", coll)
    a = o.data.attributes.new("p992_puddle", "FLOAT", "POINT")
    val = []
    for x, y, z in b.v:
        g = max(_ss(-1.75, -2.25, x), _ss(5.5, 6.05, x) if x < XR + .01 else 0) * (.62 + .25 * undul(x * 3, y * .5))
        low = _ss(.25, .7, -undul(x * 1.3, y * .8))
        rut = .35 * math.exp(-((abs(x) - .8) / .16) ** 2)
        val.append(min(1., max(g, low * .8) + rut * _ss(-.2, .4, undul(x, y * .4))))
    a.data.foreach_set("value", val)
    return o


def strip(b, x0, x1, y0, y1, mat, lift=.0022, dy=.25, rect=None):
    """Marking or patch conforming to the road surface."""
    nx, ny = max(1, int((x1 - x0) / .25)), max(1, int((y1 - y0) / dy))
    b.grid(nx, ny, lambda u, v: (x0 + (x1 - x0) * u, y0 + (y1 - y0) * v, ground(x0 + (x1 - x0) * u, y0 + (y1 - y0) * v) + lift), mat, uv=rect)


def markings(coll, rnd):
    b = B()
    P = "TK_RoadPaint"
    for a, c in SEC["lines"]:
        strip(b, -1.85, -1.72, a, c, P)  # left edge line
        strip(b, 5.65, 5.78, a, c, P)
        strip(b, 1.62, 1.74, a, c, "TK_RoadPaintYellow")
        strip(b, 2.76, 2.88, a, c, "TK_RoadPaintYellow")
    strip(b, -1.72, 1.6, 4.7, 5.15, P)  # stop line
    strip(b, 2.9, 5.65, 25.6, 26.05, P)
    for y0, y1 in ((7.5, 11.5), (21.5, 24.5)):  # zebra: 450 mm bars at 900 mm pitch
        x = XL + .3
        while x + .45 < XR:
            strip(b, x, x + .45, y0, y1, P)
            x += .9
    for x in np.arange(XL - 1.2, -54, -5.):  # side road centre line
        strip(b, x - 3, x, 16.43, 16.57, P)
        strip(b, -x + 3.8, -x + 6.8, 16.43, 16.57, P)
    for x0, y0, w, l, i in ((-.75, -17., 1.5, 5., 2), (-.85, -30.5, 1.7, 5., 1), (-.85, -46., 1.7, 5., 1), *SEC["extra"]):
        strip(b, x0, x0 + w, y0, y0 + l, "TK_RoadStencil", rect=(i / 3 + .004, .02, (i + 1) / 3 - .004, .98))
    for y in (-60, -32):  # diamond warning of the crossing ahead
        for s in (-1, 1):
            for t in (0, 1):
                p, q = (0, y + (0 if t == 0 else 4.)), (s * .75, y + 2.)
                d = Vector((q[1] - p[1], -(q[0] - p[0]))).normalized() * .1
                V = [(p[0] + d.x, p[1] + d.y), (q[0] + d.x, q[1] + d.y), (q[0] - d.x, q[1] - d.y), (p[0] - d.x, p[1] - d.y)]
                b.add([(x, yy, ground(x, yy) + .002) for x, yy in V], [(0, 1, 2, 3) if (s > 0) != (t == 0) else (3, 2, 1, 0)], P)
    # utility reinstatements with bitumen sealed joints
    for x0, x1, y0, y1 in ((-1.7, -.5, -6.4, 2.2), (.3, 1.3, -14, -9.5), (2.95, 4.5, -3, 6.), (-2.2, 1.2, 26.5, 28.), (3.1, 5.4, 12.2, 14.4), (-1.2, .9, 14.3, 19.), (-2.2, -.9, -40, -25)):
        strip(b, x0, x1, y0, y1, "TK_Patch", .0014)
        for a, c, d, e in ((x0 - .03, x0 + .03, y0, y1), (x1 - .03, x1 + .03, y0, y1), (x0, x1, y0 - .03, y0 + .03), (x0, x1, y1 - .03, y1 + .03)):
            strip(b, a, c, d, e, "TK_Seal", .0019)
    for _ in range(16):  # wandering crack sealant
        x, y = rnd.uniform(-1.8, 5.5), rnd.uniform(-20, 34)
        pts, h = [], rnd.uniform(0, 6.28)
        for _ in range(12):
            pts.append((x, y))
            h += rnd.uniform(-.5, .5)
            x, y = x + .22 * math.cos(h), y + .22 * math.sin(h)
            if not (XL + .1 < x < XR - .1) or 1.85 < x < 2.65:
                break
        for p, q in zip(pts, pts[1:]):
            d = Vector((q[1] - p[1], p[0] - q[0])).normalized() * .018
            b.add([(r[0] + s * d.x, r[1] + s * d.y, ground(*r) + .002) for r, s in ((p, -1), (p, 1), (q, 1), (q, -1))], [(0, 1, 2, 3)], "TK_Seal")
    for o in (b.obj("TK_Markings", coll),):
        me = o.data  # stencils and cracks may wind either way: force normals up
        for p in me.polygons:
            if p.normal.z < 0:
                p.flip()


def manhole(b, x, y, r=.33):
    """Cast cover with an original radial and ring relief, no lettering."""
    z = ground(x, y) + .001
    b.lathe([(r + .07, z - .004), (r + .06, z + .003), (r + .012, z + .003), (r + .008, z - .006), (r, z - .006), (r - .004, z + .003), (r - .05, z + .003), (r - .055, z - .001), (0, z - .001)], "TK_Iron", (x, y, 0), 40)
    for ring, n in ((.24, 20), (.17, 14), (.1, 8)):
        for i in range(n):
            a = 6.283 * i / n
            u, v = Vector((math.cos(a), math.sin(a), 0)), Vector((-math.sin(a), math.cos(a), 0))
            c = Vector((x, y, z)) + u * ring * r / .33
            p = [c + u * .026 + v * .02, c - u * .026 + v * .02, c - u * .026 - v * .02, c + u * .026 - v * .02]
            q = [k + Vector((0, 0, .004)) for k in p]
            b.add(p + q, [(4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], "TK_Iron")


def gully(b, x, y, along=True):
    w, l = (.36, .5)
    z = ground(x, y) + .002
    b.box((x - w / 2, y - l / 2, z - .25), (x + w / 2, y + l / 2, z - .1), "TK_Black", 0)
    for s in (-1, 1):
        b.box((x + s * w / 2 - .02, y - l / 2, z - .1), (x + s * w / 2 + .02, y + l / 2, z + .002), "TK_Iron")
        b.box((x - w / 2, y + s * l / 2 - .02, z - .1), (x + w / 2, y + s * l / 2 + .02, z + .002), "TK_Iron")
    for i in range(11):
        yy = y - l / 2 + l * (i + .5) / 11
        b.box((x - w / 2, yy - .009, z - .05), (x + w / 2, yy + .009, z + .001), "TK_Iron", .002)


def pavements(coll):
    """Kerb stones, U-gutter, paving, tactile strips; rounded corners at the junction."""
    b = B()

    def outer(side, y):  # edge of kerb with corner radius
        x = XL if side < 0 else XR
        for c, up in ((JN[0], True), (JN[1], False)):
            t = (y - (c - CORNER)) if up else ((c + CORNER) - y)
            if 0 < t <= CORNER:
                x += side * (CORNER - math.sqrt(max(CORNER ** 2 - t ** 2, 0)))
        return x

    for side in (-1, 1):
        face, sgn = (FL if side < 0 else FR), side
        for a, c in ((SEC["pave"][0], JN[0]), (JN[1], SEC["pave"][1])):
            ys = edges(a, c, [(-10, 1.), (JN[0] - CORNER, .5), (JN[0], .14)] if a < 0 else [(JN[1] + CORNER, .14), (c, .5)])
            ys = sorted({*ys, *(q + e for q in range(math.ceil(a) + 1, math.floor(c)) for e in (-.004, .0)), *(min(max(y, a), c) for y in ys)})
            K = .15
            rows = []
            for y in ys:
                xo, h = outer(side, y), pave_h(y)
                q = math.floor(y + 1e-6) * 12.9898 + side       # every kerb stone has settled a little differently
                kh, kx = .007 * math.sin(q * 43.7) + .004 * math.sin(q * 17.3), .005 * math.sin(q * 29.1)
                low = min(ground(XL if side < 0 else XR, y), h) - .3
                rows.append([(xo + kx, y, low), (xo + kx, y, h + kh - .014), (xo + kx + sgn * .016, y, h + kh), (xo + sgn * K, y, h + kh * .6), (xo + sgn * (K + .004), y, h - .004), (xo + sgn * (K + .008), y, h), (face, y, h)])
            V = [p for r in rows for p in r]
            n = 7
            for i, m in ((0, "TK_Kerb"), (1, "TK_Kerb"), (2, "TK_Kerb"), (3, "TK_Seal"), (4, "TK_Seal"), (5, "TK_Paving")):
                F = [(j * n + i, j * n + i + 1, (j + 1) * n + i + 1, (j + 1) * n + i) for j in range(len(rows) - 1)]
                b.add(V, [f if side > 0 else f[::-1] for f in F], m)
            y = math.ceil(a)
            while y < c - .5:  # kerb joints
                xo, h = outer(side, y), pave_h(y)
                b.box((xo - sgn * .001, y - .004, h - .1), (xo + sgn * K, y + .004, h + .0012), "TK_Seal", 0)
                y += 1.
            # pavement returns along the side road
            yb = JN[0] if a < 0 else JN[1]
            y2 = yb - 2.6 if a < 0 else yb + 2.6
            b.box((face, min(yb, y2), -.3 + road_z(yb)), (face + sgn * 45, max(yb, y2), .03), "TK_Kerb", .01)
            b.box((face, min(yb, y2) + (0 if a < 0 else .15), .0), (face + sgn * 45, max(yb, y2) - (.15 if a < 0 else 0), .034), "TK_Paving", 0)
        for y0, y1 in SEC["bars"]:  # guidance bars
            xt = FL + .75 if side < 0 else FR - .75
            tactile(b, xt, y0, y1, True)
        for yc in (6.3, 25.4):
            xo = XL if side < 0 else XR
            for q in range(2):
                tactile(b, xo + sgn * (.45 + q * .3), yc if yc < 10 else yc - .1, yc + (1.8 if yc < 10 else .9), False)
    b.obj("TK_Pavement", coll)


def blocks(coll):
    """Solid plot ground under buildings plus kerb ends at the junction, so no gap can show the sky."""
    b = B()
    for s, f in ((-1, FL), (1, FR)):
        for y0, y1 in SEC["plots"]:
            b.box((f - s * .02, y0, -.5), (f + s * 70, y1, .02), "TK_ConcreteDark", 0)
        xe = (XL if s < 0 else XR) + s * CORNER
        b.box((f, JN[0] - .16, -.3), (xe, JN[0], pave_h(JN[0])), "TK_Kerb", .008)
        b.box((f, JN[1], -.4), (xe, JN[1] + .16, pave_h(JN[1])), "TK_Kerb", .008)
    for s, f in ((-1, FL), (1, FR)) if SEC["yard"] else ():  # yard wall closing the slot beside the viaduct
        b.box((f, 45.1, 0), (f + s * 30, 45.4, 4.6), "TK_ConcreteDark", .02)
    if SEC["ground"]:
        b.box((-40, Y0 - 40, -.2), (45, Y0 + .2, -.06), "TK_ConcreteDark", 0)
    b.obj("TK_Plots", coll)


def tactile(b, x, y0, y1, bars):
    n = int((y1 - y0) / .3)
    for i in range(n):
        y = y0 + i * .3
        h = pave_h(y + .15)
        b.box((x - .148, y + .002, h - .01), (x + .148, y + .298, h + .003), "TK_Tactile", .002)
        if not -14 < y < 30:
            continue
        if bars:
            for k in range(4):
                b.box((x - .12 + k * .075 - .008, y + .015, h), (x - .12 + k * .075 + .014, y + .285, h + .008), "TK_Tactile", .003)
        else:
            for u in range(5):
                for v in range(5):
                    b.lathe([(.013, h + .003), (.009, h + .008), (0, h + .008)], "TK_Tactile", (x - .12 + u * .06, y + .03 + v * .06, 0), 6)


def drains(coll):
    b = B()
    for x, y in SEC["manholes"]:
        manhole(b, x, y)
    for y in SEC["gullies"]:
        gully(b, XL + .22, y)
        gully(b, XR - .22, y + 1.4)
    b.obj("TK_Drains", coll)


def median(coll):
    b = B()
    for a, c in SEC["median"]:
        for y in edges(a, c, [(c, 2.)])[:-1]:
            e = min(y + 1.99, c)
            z0, z1 = road_z(y), road_z(e)
            V = [(x, yy, z + h) for yy, z in ((y, z0), (e, z1)) for x, h in ((1.95, -.02), (1.95, .11), (1.99, .15), (2.51, .15), (2.55, .11), (2.55, -.02))]
            b.add(V, [(i, i + 1, i + 7, i + 6) for i in range(5)] + [(5, 4, 3, 2, 1, 0), (6, 7, 8, 9, 10, 11)], "TK_Kerb")
        y = max(a, SEC["posts"][0]) + .5
        while y < min(c, SEC["posts"][1]):  # reflective rubber delineators
            z = road_z(y) + .15
            q, r = B(), math.sin(y * 91.7)  # knocked about by passing traffic: every post leans its own way
            q.lathe([(.1, 0), (.1, .02), (.045, .035), (.04, .62), (.03, .64), (0, .64)], "TK_Orange", (0, 0, 0), 16)
            for h in (.36, .5):
                q.lathe([(.0415, h), (.0415, h + .07)], "TK_White", (0, 0, 0), 16)
            b.merge(q, Matrix.Translation((2.25 + .02 * r, y, z)) @ Matrix.Rotation(.055 * r, 4, "Y") @ Matrix.Rotation(.05 * math.sin(y * 37.1), 4, "X"))
            y += 2.
    for yy in (6.2, 25.8):  # nose marker
        z = road_z(yy) + .0
        b.lathe([(.19, z), (.19, z + .75), (.17, z + .82), (0, z + .84)], "TK_Orange", (2.25, yy, 0), 24)
        for h in (.25, .5):
            b.lathe([(.192, z + h), (.192, z + h + .1)], "TK_White", (2.25, yy, 0), 24)
    b.obj("TK_Median", coll)


def rail_bay():
    """2 m bay of the common pipe barrier between pavement and road (along +Y)."""
    b = B()
    b.tube([(0, 0, -.05), (0, 0, .78), (0, 0, .8)], [.057, .057, .045], "TK_RailPaint", 14)
    b.lathe([(.09, 0), (.088, .012), (.06, .016)], "TK_RailPaint", (0, 0, 0), 14)
    for z in (.36, .7):
        b.tube([(-.075, -.02, z), (-.075, 2.02, z)], .03, "TK_RailPaint", 12)
        b.box((-.075, -.04, z - .035), (-.03, .04, z + .035), "TK_Galv", .004)
    return b


def guard_rails(coll):
    me = rail_bay().mesh("TK_RailBay")
    for side in (-1, 1):
        x = XL - .3 if side < 0 else XR + .3
        for a, c in SEC["rails"]:
            y = a
            while y < c - .1:
                inst(me, "TK_Rail", coll, (x, y if side > 0 else y + 2., pave_h(y)), 0 if side > 0 else math.pi)
                y += 2.
    b = B()  # retaining wall handrail beside the descending road
    for x in (XL, XR):
        for y in (q for a, c in SEC["retain"] for q in edges(a, c, [(c, 2.)])[:-1]):
            b.box((x - .17, y, min(road_z(y), road_z(y + 2)) - .2), (x + .17, y + 1.985, .13), "TK_ConcreteDark", .012)
    b.obj("TK_Retaining", coll)


# ------------------------------------------------------------------- signals
def signal_head(coll, name, at, face_y=-1, arm_from=None):
    """Japanese horizontal three-lamp LED head: green left, amber centre, red right as seen by the driver."""
    b = B()
    w, h, d = 1.18, .39, .1
    b.box((-w / 2, -d / 2, -h / 2), (w / 2, d / 2, h / 2), "TK_Galv", .045)
    for i, m in enumerate(("TK_SigGreen", "TK_SigAmber", "TK_SigRed")):
        x = (i - 1) * .375
        for r in range(6):  # LED cluster behind a clear lens
            n = max(1, r * 6)
            for q in range(n):
                a = 6.283 * q / n
                cx, cz = x + r * .025 * math.cos(a), r * .025 * math.sin(a)
                b.quad((cx - .011, -d / 2 - .006, cz - .011), (cx + .011, -d / 2 - .006, cz - .011), (cx + .011, -d / 2 - .006, cz + .011), (cx - .011, -d / 2 - .006, cz + .011), m)
        b.lathe([(.0, -d / 2 - .003), (.155, -d / 2 - .003)], "TK_Black", (x, 0, 0), 28, "y")
        b.lathe([(.15, -d / 2), (.17, -d / 2 - .012), (.17, -d / 2)], "TK_Galv", (x, 0, 0), 28, "y")
        V = [(x + .172 * math.cos(a), -d / 2 - (0 if t == 0 else .2 * (.35 + .65 * max(math.sin(a), 0))), .172 * math.sin(a)) for t in (0, 1) for a in np.linspace(-.35, math.pi + .35, 21)]
        b.add(V, [(k, k + 1, k + 22, k + 21) for k in range(20)], "TK_Galv", smooth=True)
    o = b.obj("TK_Signal_" + name, coll, at, 0 if face_y < 0 else math.pi)
    lamp(coll, "signal_" + name, "signal", (at[0] + .37 * (1 if face_y < 0 else -1), at[1] + .12 * face_y, at[2]), (.28, .28), (0, face_y, -.25))
    if arm_from:
        p = B()
        px, py = arm_from
        zg = pave_h(py) if not XL < px < XR else road_z(py)
        p.tube([(px, py, zg), (px, py, at[2] + .9), (px, py, at[2] + .95)], [.095, .075, .05], "TK_Galv", 20)
        p.lathe([(.17, zg), (.17, zg + .03), (.11, zg + .06)], "TK_Galv", (px, py, 0), 20)
        for dz, r in ((.33, .035), (-.05, .028)):
            p.tube([(px, py, at[2] + dz + .15), (px + (at[0] - px) * .5, py, at[2] + dz + .08), (at[0] + math.copysign(.5, at[0] - px), at[1] - .0, at[2] + dz)], r, "TK_Galv", 12)
        for q in (-.35, .35):
            p.tube([(at[0] + q, at[1], at[2] + .34), (at[0] + q, at[1], at[2] + .18)], .02, "TK_Galv", 8)
        p.box((px - .14, py - .2, zg + 2.2), (px + .14, py - .06, zg + 2.75), "TK_Galv", .015)  # controller
        p.tube([(px + .06, py - .1, zg + 2.75), (px + .1, py, zg + 3.6), (px + .09, py, at[2])], .012, "TK_Rubber", 6)
        p.obj("TK_SignalPole_" + name, coll)
    return o


def ped_signal(coll, name, at, rot, grp=""):
    b = B()
    b.box((-.19, -.07, -.36), (.19, .07, .36), "TK_Galv", .03)
    for z, m, walk in ((.17, "TK_PedRed" + grp, False), (-.17, "TK_PedGreen" + grp, True)):
        b.box((-.15, -.078, z - .145), (.15, -.069, z + .145), "TK_Black", .004)
        y, S = -.081, .01
        fig = []  # LED pictogram: standing or striding figure
        for gx in range(-9, 10):
            for gz in range(-11, 12):
                X, Z = gx * .012, gz * .012
                head = math.hypot(X, Z - .098) < .024
                body = abs(X) < .028 and -.015 < Z < .068
                if walk:
                    leg = -.125 < Z <= -.015 and (abs(X - (-.015 - Z) * .5) < .015 or abs(X + (-.015 - Z) * .55) < .015)
                    arm = -.01 < Z < .06 and (abs(X - (.066 - Z) * .75) < .012 or abs(X + (.066 - Z) * .75) < .012)
                else:
                    leg, arm = -.125 < Z <= -.015 and .003 < abs(X) < .025, -.02 < Z < .062 and .034 < abs(X) < .048
                if head or body or leg or arm:
                    fig.append((X, Z))
        for X, Z in fig:
            b.quad((X - S / 2, y, z + Z - S / 2), (X + S / 2, y, z + Z - S / 2), (X + S / 2, y, z + Z + S / 2), (X - S / 2, y, z + Z + S / 2), m)
        b.box((-.16, -.17, z + .14), (.16, -.07, z + .152), "TK_Galv", .003)
    b.tube([(0, .1, -2.6), (0, .1, .55)], .045, "TK_Galv", 14)
    for z in (-.2, .2):
        b.box((-.03, .03, z - .02), (.03, .1, z + .02), "TK_Galv")
    b.box((-.09, -.02, -1.55), (.09, .08, -1.25), "TK_Tactile", .015)  # push-button box
    b.lathe([(.03, -.02), (.03, -.035), (0, -.037)], "TK_RedPaint", (0, 0, -1.4), 16, "y")
    return b.obj("TK_PedSignal_" + name, coll, at, rot)


def set_signal(state="red", ped=None, suffix=""):
    """Swap lamp emission. state red|amber|green, ped walk|stop (default follows the car signal)."""
    ped = ped or ("walk" if state == "red" else "stop")
    for m, on, e in (("TK_SigRed", state == "red", 22.), ("TK_SigAmber", state == "amber", 18.), ("TK_SigGreen", state == "green", 14.),
                     ("TK_PedRed", ped == "stop", 14.), ("TK_PedGreen", ped == "walk", 12.),
                     ("TK_PedRed2", state != "green", 14.), ("TK_PedGreen2", state == "green", 12.)):  # crossing parallel to the car
        M(m + suffix).node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = e if on else .02


# ------------------------------------------------------- utility poles, cables
def pole(coll, i, x, y, side, transformer=False, street=True, h=11.5):
    b = B()
    z0 = pave_h(y)
    n = 24
    b.lathe([(.17 - .07 * k / n, z0 + h * k / n) for k in range(n + 1)] + [(0, z0 + h)], "TK_PoleConc", (x, y, 0), 24)
    for k in range(14):  # hazard sleeve
        b.lathe([(.171 - .001 * k, z0 + .1 + k * .12), (.170 - .001 * k, z0 + .1 + k * .12 + .12)], "TK_Tactile" if k % 2 else "TK_Black", (x, y, 0), 24)
    for k in range(16):  # climbing steps
        s = 1 if k % 2 else -1
        b.tube([(x, y + s * .1, z0 + 2.4 + k * .4), (x, y + s * .3, z0 + 2.4 + k * .4)], .009, "TK_Galv", 6)
    for z, w in ((h - .35, 1.7), (h - 1.0, 1.5)):
        b.box((x - w / 2, y - .045, z0 + z - .04), (x + w / 2, y + .045, z0 + z + .04), "TK_Galv", .006)
        for q in (-.44, -.15, .3):
            c = (x + q * w, y, 0)
            b.lathe([(.02, z0 + z + .04), (.045, z0 + z + .07), (.03, z0 + z + .1), (.05, z0 + z + .13), (.03, z0 + z + .17), (0, z0 + z + .2)], "TK_White", c, 12)
    for z in (6.4, 6.9, 7.6):
        b.lathe([(.145, z0 + z), (.15, z0 + z + .01), (.15, z0 + z + .06), (.145, z0 + z + .07)], "TK_Galv", (x, y, 0), 20)
    b.box((x - .09, y - .32, z0 + 5.4), (x + .09, y - .14, z0 + 5.95), "TK_Black", .03)  # telecom closure
    if transformer:
        for s in (-1, 1):
            c = (x + s * .48, y, 0)
            zz = z0 + h - 2.9
            b.lathe([(0, zz), (.27, zz), (.29, zz + .03), (.29, zz + .85), (.3, zz + .88), (.24, zz + .94), (0, zz + .97)], "TK_Galv", c, 28)
            for a in range(14):
                t = 6.283 * a / 14
                b.box((c[0] + .285 * math.cos(t) - .012, y + .285 * math.sin(t) - .012, zz + .1), (c[0] + .325 * math.cos(t) + .012, y + .325 * math.sin(t) + .012, zz + .75), "TK_Galv", .003)
            for q in (-.1, .1):
                b.lathe([(.04, zz + .95), (.055, zz + 1.02), (.03, zz + 1.06), (.05, zz + 1.1), (.015, zz + 1.2)], "TK_White", (c[0] + q, y, 0), 10)
                b.tube(sag((c[0] + q, y, zz + 1.2), (x + q, y, z0 + h - .4), .12), .008, "TK_Rubber", 5)
        b.box((x - .85, y - .04, z0 + h - 2.97), (x + .85, y + .04, z0 + h - 2.9), "TK_Galv")
    if street:  # LED road lantern
        s, zl = -side, z0 + 8.3
        b.tube([(x, y, zl - .5), (x + s * .5, y, zl - .1), (x + s * 1.1, y, zl), (x + s * 1.35, y, zl)], .032, "TK_Galv", 12)
        cx = x + s * 1.62
        b.box((cx - .34, y - .14, zl - .05), (cx + .34, y + .14, zl + .055), "TK_Galv", .03)
        b.box((cx - .28, y - .1, zl - .056), (cx + .28, y + .1, zl - .049), "TK_LampCool", .001)
        lamp(coll, f"street_{i}", "street", (cx, y, zl - .06), (.56, .2), (s * .12, 0, -1))
    # meter box, small notice plates
    b.box((x - .11, y - .26, z0 + 1.7), (x + .11, y - .15, z0 + 2.15), "TK_Beige", .012)
    R = rects()["p4"]
    b.quad((x - .1, y - .175, z0 + 2.5), (x + .1, y - .175, z0 + 2.5), (x + .1, y - .165, z0 + 2.8), (x - .1, y - .165, z0 + 2.8), "TK_Print", R)
    b.obj(f"TK_Pole_{i}", coll)


def poles(coll, rnd):
    L = [(XL - .42, y) for y in SEC["poles_l"]]
    R = [(XR + .42, y) for y in SEC["poles_r"]]
    c = B()
    for side, pts in ((-1, L), (1, R)):
        for i, (x, y) in enumerate(pts):
            pole(coll, f"{SEC['prefix']}{'LR'[side > 0]}{i}", x, y, side, transformer=i % 2 == (0 if side < 0 else 1), street=not 36 < y + SEC["dy"] < 45)
        if SEC["ghost"]:  # cables run on to the first pole of the next stretch
            pts = pts + [(pts[0][0], SEC["ghost"][side > 0])]
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            zt = pave_h(y0) + 11.5
            for z, w in ((-.15, 1.7), (-.8, 1.5)):
                for q in (-.44, -.15, .3):
                    c.tube(sag((x0 + q * w, y0, zt + z), (x1 + q * w, y1, zt + z), .28 + rnd.uniform(0, .08)), .009, "TK_Rubber", 5, False)
            for z, r, d in ((7.65, .016, .3), (6.95, .024, .42), (6.45, .019, .5), (6.4, .012, .62), (6.9, .011, .5)):
                s = sag((x0 + rnd.uniform(-.1, .1), y0, z), (x1 + rnd.uniform(-.1, .1), y1, z), d)
                c.tube(s, r, "TK_Rubber", 6, False)
            # slack loop and splice near each pole
            p = sag((x0, y0, 6.95), (x1, y1, 6.95), .42)[1]
            c.box((p.x - .05, p.y - .25, p.z - .14), (p.x + .05, p.y + .25, p.z - .02), "TK_Black", .03)
            loop = [(p.x, p.y + .5 + .22 * math.sin(a), p.z - .25 + .22 * math.cos(a)) for a in np.linspace(0, 12.5, 40)]
            c.tube(loop, .008, "TK_Rubber", 5, False)
            for _ in range(4):  # service drops to the facades
                t = rnd.uniform(.05, .95)
                yb = y0 + (y1 - y0) * t
                if JN[0] - 2 < yb < JN[1] + 2 or 34 < yb + SEC["dy"] < 204:
                    continue
                fx = FL + .06 if side < 0 else FR - .06
                pz = rnd.choice([7.6, 9.9, 6.9])
                c.tube(sag((x0, y0, pz), (fx, yb, rnd.uniform(5.2, 8.5)), rnd.uniform(.2, .6)), rnd.choice([.007, .01, .013]), "TK_Rubber", 5, False)
    for a, b2 in ((L[i], R[j]) for i, j in SEC["spans"]):  # spans across the street
        for z in (7.6, 6.9):
            c.tube(sag((a[0], a[1], z), (b2[0], b2[1], z + .2), .45), .012, "TK_Rubber", 6, False)
    c.obj("TK_Cables", coll)


def build(coll, quality):
    rnd = random.Random(SEC["seed"])
    road(coll)
    markings(coll, rnd)
    drains(coll)
    pavements(coll)
    blocks(coll)
    median(coll)
    guard_rails(coll)
    poles(coll, rnd)
    signal_head(coll, "ego_far", (.55, 25.7, 5.35), -1, (XL - .75, 25.9))
    signal_head(coll, "ego_near", (-1.35, 12.2, 5.25), -1, (-4.7, 11.0))
    signal_head(coll, "oppose", (4.6, 6.9, 5.3), 1, (XR + .7, 6.6))
    ped_signal(coll, "a", (XR + .75, 11.8, 2.75), -math.pi / 2)
    ped_signal(coll, "b", (XL - .55, 6.9, 2.75), math.pi / 2)
    ped_signal(coll, "c", (XL - .9, 21.6, 2.75), 0, "2")
    ped_signal(coll, "d", (XR + .9, 21.6, 2.75), 0, "2")
    set_signal("red", "walk")
