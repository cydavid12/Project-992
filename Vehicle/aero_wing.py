"""Swan-neck rear wing: fixed main plane, DRS upper blade on P992_WingHinge, end plates, supports, actuators.

Stations read from direct_side (solved camera) and cross-checked against direct_back, 3-4tel_Heck and _AKOS5487/5335.
All coordinates in car space, metres.
"""
import math
import numpy as np
import aero_util as A

XS = 0.315                      # support centre plane
LIFT = 0.029                    # stations below were read 29 mm low; heights triangulated again from the joint camera solve
HINGE = (0.0, -0.902, 1.262)    # upper blade pivot line (runs along X through both supports)
ACT_ANGLE = 0.0

# end plate lateral position as a function of height: vertical below, rolling inwards to the top edge
_epx = A.interp([1.08, 1.12, 1.16, 1.20, 1.235, 1.262, 1.285], [0.8385, 0.8345, 0.8290, 0.8225, 0.8145, 0.8050, 0.7930])


def lifted(V, top=0.003):
    """Raise the wing to its true height: feet stay on the lid, everything above the necks' bend moves up rigidly."""
    V = np.array(V, float)
    z = V[:, 2]
    V[:, 2] = z + LIFT * A.smoothstep(0.945, 1.105, z) + top * A.smoothstep(1.20, 1.285, z)
    return V


def plate_x(y, z):
    return _epx(z) + 0.004 * np.sin(np.clip((-y - 0.52) / 0.47, 0, 1) * math.pi)


ENDPLATE = [(-1.0060, 1.2835, .016), (-0.90, 1.2835), (-0.80, 1.2775), (-0.70, 1.2705), (-0.655, 1.2655), (-0.627, 1.258),
            (-0.606, 1.246), (-0.586, 1.224), (-0.564, 1.190), (-0.5445, 1.152), (-0.529, 1.115), (-0.5205, 1.088, .008),
            (-0.60, 1.0885), (-0.70, 1.094), (-0.752, 1.0995), (-0.788, 1.109), (-0.857, 1.139), (-0.906, 1.166),
            (-0.957, 1.1985), (-0.990, 1.2185, .012), (-1.0060, 1.240, .02)]


def main_section(x):
    """Nose sits almost as high as the trailing edge; the belly hangs 45 mm below it at about 60 % chord."""
    a = abs(x)
    out = A.smoothstep(0.30, 0.78, a)
    return section(-0.550, 1.1860 - 0.003 * out, -0.803, 1.1785, 0.112, 0.092 + 0.018 * out, x, 48, 0.0022, 0.56)


def blade_section(x):
    return section(-0.784, 1.2165, -0.973, 1.2305, 0.090, 0.070, x, 40, 0.0018, 0.52)


def section(ly, lz, ty, tz, th, cam, x, n, te, p):
    c = math.hypot(ty - ly, tz - lz)
    P = A.airfoil(c, th, cam, n, te=te, p=p)
    s, h = P[:, 0], P[:, 1]
    P = np.stack([s, h], 1)
    ex = np.array([(ty - ly) / c, (tz - lz) / c])      # along chord, aft
    en = np.array([-ex[1], ex[0]]) * (-1 if ex[0] < 0 else 1)
    Q = np.array([ly, lz]) + P[:, :1] * ex + P[:, 1:] * en
    return np.column_stack([np.full(len(Q), x), Q])


def span(fn, half, n):
    xs = np.linspace(-half, half, n)
    # end stations follow the end plate's inner face
    S = []
    for x in xs:
        P = fn(x)
        k = abs(x) / half
        lim = plate_x(P[:, 1], P[:, 2]) - 0.002
        P[:, 0] = np.where(k > 0.94, np.sign(x) * (abs(x) + (lim - half) * (k - 0.94) / 0.06), P[:, 0])
        S.append(P)
    return A.loft(S, flip=False)


def top_z(y):
    """Upper surface of the main plane at |x|=XS."""
    P = main_section(XS)[:, 1:]
    P = P[:48]
    o = np.argsort(P[:, 0])
    return float(np.interp(y, P[o, 0], P[o, 1]))



def warp(P):
    """Supports were read on the near-side plane of direct_side; that camera is yawed 3.4 deg against the car, so the
    forward portion truly sits 42 mm further aft. The tail end was triangulated and stays."""
    return [(p[0] - 0.042 * float(A.smoothstep(-0.92, -0.72, p[0])), *p[1:]) for p in P]


NECK_TOP = [(-0.348, 0.905), (-0.358, 0.925), (-0.391, 0.985), (-0.425, 1.060), (-0.458, 1.127), (-0.490, 1.188), (-0.511, 1.221),
            (-0.528, 1.2375), (-0.548, 1.2505), (-0.573, 1.2605), (-0.610, 1.2695), (-0.660, 1.2780), (-0.720, 1.2865),
            (-0.780, 1.2895), (-0.822, 1.2900), (-0.880, 1.2845), (-0.950, 1.2765)]
NECK_BOT = [(-0.930, 1.2545), (-0.868, 1.2520), (-0.800, 1.2440), (-0.770, 1.2360)]
LEG = [(-0.7545, 1.222), (-0.7475, 1.201), (-0.7355, 1.1965), (-0.7235, 1.200), (-0.7150, 1.218), (-0.7020, 1.2275), (-0.690, 1.2300)]
NECK_UNDER = [(-0.672, 1.2270), (-0.655, 1.2185), (-0.640, 1.2050), (-0.625, 1.1960), (-0.610, 1.2010), (-0.600, 1.2000),
              (-0.590, 1.1880), (-0.577, 1.1650), (-0.566, 1.1350), (-0.545, 1.0850), (-0.520, 1.0250), (-0.487, 0.945), (-0.475, 0.905)]


def neck_outline():
    s = A.spline(NECK_TOP[:15], 90)
    top = [tuple(p) for p in s] + NECK_TOP[15:]
    under = A.spline(NECK_UNDER, 70)
    leg = A.spline([NECK_BOT[-1]] + LEG + [NECK_UNDER[0]], 60)
    # insert small corner radii at the pointed tail
    P = [(*p,) for p in top[:-1]] + [(*top[-1], .003), (*NECK_BOT[0], .004), (*NECK_BOT[1], .012), (*NECK_BOT[2], .008)]
    P += [tuple(p) for p in leg[:-1]] + [tuple(p) for p in under]
    return A.rounded(warp(P), 0.0045)


def yz(x0, dy=0.0):
    def f(U):
        return np.column_stack([np.full(len(U), x0), U[:, 0] + dy, U[:, 1]])
    return f


def support(ctx, side, out, sx, skin):
    """One swan neck, built at +XS and mirrored for the left."""
    parts = []
    xo = XS
    # main hooked beam: 34 mm wide with a broad rolled chamfer, slim cover plate on the outer face
    cham = [(0.0125, .0170), (0.0085, .0166), (0.0045, .0150), (0.0016, .0122), (0.0004, .0092), (0, .0060)]
    rim = cham + [(i, -h) for i, h in reversed(cham)]
    ol = neck_outline()
    parts.append(A.solid(ol, yz(xo), rim, grid=.012))
    # recessed side pocket covers: 1.2 mm proud plates leave the visible split line all round
    cover = A.inset(ol, 0.0165)
    for s in (1, -1):
        r2 = [(0.0012, .0186), (0.0004, .0183), (0, .0176), (0, .0160)]
        v, f, m = A.solid(cover, yz(0), r2, grid=.012)
        v = np.array(v)
        if s < 0:
            v[:, 0] *= -1
            f = [q[::-1] for q in f]
        v[:, 0] += xo
        parts.append((v, f, m))
    # rear brace with the slim triangular window
    br = [(-0.505, 1.105), (-0.560, 1.133), (-0.5685, 1.108, .02), (-0.584, 1.020), (-0.597, 0.930), (-0.605, 0.862), (-0.470, 0.905),
          (-0.500, 1.000)]
    br = warp(br)
    hole = [(-0.529, 1.055, .0045), (-0.5365, 1.005), (-0.5420, 0.9440, .006), (-0.4880, 0.9630, .006)]
    hole = warp(hole)
    parts.append(A.solid(A.rounded(br, .006), yz(xo), [(.004, .0078), (.0014, .0066), (0, .0040), (0, -.0040), (.0014, -.0066), (.004, -.0078)],
                         holes=[A.rounded(hole, .005)], grid=.012))
    # foot flange: thin plate lying on the lid
    def foot(U):
        y = U[:, 1]
        return np.column_stack([U[:, 0], y, lid(y) + tilt * (U[:, 0] - xo) + 0.0012])
    ys = np.linspace(-0.70, -0.34, 19)
    base = 0.9767 + (ys + 0.4771) * 0.346
    q = np.array([[skin.hit((xo + d, y, 1.12), (0, 0, -1), (xo + d, y, z), tol=.035)[2] for d in (-.02, 0, .02)] for y, z in zip(ys, base)])
    lid = np.poly1d(np.polyfit(ys, q[:, 1], 3))
    tilt = float(np.median((q[:, 2] - q[:, 0]) / .04))
    fo = A.rounded([(xo - .024, -0.684, .012), (xo + .024, -0.684, .012), (xo + .034, -0.640, .02), (xo + .034, -0.430, .04), (xo + .010, -0.345, .008), (xo - .010, -0.345, .008), (xo - .034, -0.430, .04), (xo - .034, -0.640, .02)], .006)
    parts.append(A.panel(fo, foot, t=.005, r=.0018, grid=.02))
    flange = parts.pop()
    slim = lambda v: np.column_stack([xo + (v[:, 0] - xo) * (1 - .30 * A.smoothstep(-.66, -.80, v[:, 1])), v[:, 1:]])      # the hook narrows aft
    V, F, M = A.join_parts([(lifted(slim(np.asarray(v))), f, 0) for v, f, *_ in parts] + [(flange[0], flange[1], 0)])
    if sx < 0:
        V, F, _ = A.mirror((V, F, 0))
    n = f"P992_Aero_WingSupport_{side}"
    out[n] = A.mesh_obj(ctx, n, V, F, "TrimBlack", sharp=38)

    # hardware (mounting lugs, fasteners, actuator)
    hw, act, lugs = [], [], []
    ax = (1, 0, 0)
    for y, z in warp([(-0.902, 1.262), (-0.782, 1.2500), (-0.590, 1.225), (-0.672, 1.2560)]):
        for s in (1, -1):
            hw.append(A.bolt((xo + s * (.0188 if y > -.7 else .0135), y, z), (s, 0, 0), r=.0072, h=.0028))
    for y, z in warp([(-0.470, 1.100), (-0.425, 0.990), (-0.500, 1.110)]):
        hw.append(A.bolt((xo - .0186, y, z), (-1, 0, 0), r=.0048, h=.0022))
    # forked aluminium feet carrying the main plane
    for y, z in warp([(-0.7365, 1.2085), (-0.626, 1.2075)]):
        zt = top_z(y)
        prof = A.rounded([(y - .0135, z + .010, .010), (y - .021, zt - .004, .004), (y + .021, zt - .003, .004), (y + .0135, z + .010, .010)], .003)
        for s in (1, -1):
            lugs.append(A.panel(prof, yz(xo + s * .0225), t=.0070, r=.0022, grid=.008))
            hw.append(A.bolt((xo + s * .0265, y, z), (s, 0, 0), r=.0072, h=.0028))
        base = A.rounded([(xo - .032, y - .024, .008), (xo + .032, y - .024, .008), (xo + .032, y + .024, .008), (xo - .032, y + .024, .008)], .004)
        zz = np.array([top_z(q) for q in np.linspace(y - .03, y + .03, 13)])
        g = np.linspace(y - .03, y + .03, 13)
        lugs.append(A.panel(base, lambda U, g=g, zz=zz: np.column_stack([U[:, 0], U[:, 1], np.interp(U[:, 1], g, zz) + .0012]), t=.0034, r=.0014, grid=.01))
    # hydraulic actuator, tucked under the hood on the inboard side
    p0, p1 = np.array([xo - .024, -0.622, 1.2420]), np.array([xo - .024, -0.722, 1.2130])
    d = (p1 - p0) / np.linalg.norm(p1 - p0)
    act.append(A.lathe(p0, d, [(0, .001), (0, .0095), (.0015, .0115), (.004, .0122), (.080, .0122), (.0815, .0118), (.0825, .0130), (.098, .0130), (.0995, .0118), (.1004, .0100), (.1004, .0045), (.096, .0042)], 40))
    q = p0 + d * .090
    side_v = np.cross(d, ax)
    rod = [A.lathe(p0 + d * .096, d, [(0, .0044), (.046, .0044), (.047, .0040)], 24)]
    eye = p0 + d * .150
    rod.append(A.lathe(eye - np.array([.0055, 0, 0]), ax, [(0, .0040), (0, .0092), (.0008, .0100), (.0102, .0100), (.011, .0092), (.011, .0040)], 32))
    rod.append(A.lathe(p0 + d * .134, d, [(0, .0045), (.001, .0066), (.010, .0066), (.014, .0052)], 24))
    for s in (1, -1):
        for t in (1, -1):
            hw.append(A.bolt(q + side_v * .0118 * t + np.array([s * .0085, 0, 0]) - d * .0, d, r=.0034, h=.0026, n=20))
        hw.append(A.bolt(eye + np.array([s * .0055, 0, 0]), (s, 0, 0), r=.0060, h=.0026))
    for coll, nm, mat in ((lugs, "WingLugs", "CarbonMatte"), (hw, "WingFasteners", "BoltMetal"), (act, "WingActuator", "CaliperBlack"), (rod, "WingActuatorRod", "Chrome")):
        P = [(lifted(v, 0), f, 0) for v, f, *_ in coll]
        V, F, _ = A.join_parts(P)
        if sx < 0:
            V, F, _ = A.mirror((V, F, 0))
        n = f"P992_Aero_{nm}_{side}"
        out[n] = A.mesh_obj(ctx, n, V, F, "TrimBlack" if nm == "WingLugs" else mat, sharp=32)


def build(ctx, itf, out):
    hi = ctx.quality == "final"
    skin = A.Skin(ctx)
    V, F = span(main_section, 0.826, 97 if hi else 61)
    V = lifted(V, 0)
    out["P992_Aero_WingMain"] = A.mesh_obj(ctx, "P992_Aero_WingMain", V, F, "Carbon", sharp=50)
    hinge = A.empty(ctx, "P992_WingHinge", (HINGE[0], HINGE[1], HINGE[2] + LIFT))
    out["P992_WingHinge"] = hinge
    V, F = span(blade_section, 0.812, 97 if hi else 61)
    V = lifted(V, 0)
    ob = A.mesh_obj(ctx, "P992_Aero_WingBlade", V, F, "Carbon", sharp=50)
    out[ob.name] = A.reparent(ob, hinge)

    ep = A.rounded(ENDPLATE, 0.007)
    rim = [(.0062, .0050), (.0036, .0047), (.0016, .0038), (.0004, .0022), (0, 0), (.0004, -.0022), (.0016, -.0038), (.0036, -.0047), (.0062, -.0050)]
    v, f, m = A.solid(ep, lambda U: np.column_stack([plate_x(U[:, 0], U[:, 1]), U[:, 0], U[:, 1]]), rim, grid=.012)
    for s, side in ((1, "R"), (-1, "L")):
        v = v if s < 0 else lifted(v)
        V, F, _ = (v, f, 0) if s > 0 else A.mirror((v, f, 0))
        n = f"P992_Aero_WingEndplate_{side}"
        out[n] = A.mesh_obj(ctx, n, V, F, "CarbonMatte", sharp=50)
        support(ctx, side, out, s, skin)
        # blade-side parts of the linkage, all moving with the hinge
        lug, pin = [], []
        zt = 1.2130
        pr = A.rounded([(-0.9145, 1.268, .011), (-0.927, zt - .004, .004), (-0.880, zt - .008, .004), (-0.8895, 1.268, .011)], .003)
        for q in (1, -1):
            lug.append(A.panel(pr, yz(s * XS + q * .0172), t=.0060, r=.0020, grid=.008))
            pin.append(A.bolt((s * XS + q * .0205, HINGE[1], HINGE[2]), (q, 0, 0), r=.0085, h=.0030))
        # drive lever: from the actuator eye to the leading part of the blade
        lev = A.rounded([(-0.7560, 1.2080, .009), (-0.7580, 1.1890, .009), (-0.7770, 1.1900, .009), (-0.8000, 1.1985, .006), (-0.8250, 1.2045, .003), (-0.8230, 1.2100, .003), (-0.7860, 1.2180, .010)], .003)
        lug.append(A.panel(lev, yz(s * (XS - .034)), t=.0060, r=.0020, grid=.008))
        base = A.rounded([(s * XS - .030, -0.932, .008), (s * XS + .030, -0.932, .008), (s * XS + .030, -0.876, .008), (s * XS - .030, -0.876, .008)], .004)
        P = blade_section(0)[:40, 1:]
        o = np.argsort(P[:, 0])
        lug.append(A.panel(base, lambda U, P=P, o=o: np.column_stack([U[:, 0], U[:, 1], np.interp(U[:, 1], P[o, 0], P[o, 1]) + .0010]), t=.0032, r=.0014, grid=.012))
        for coll, nm, mat in ((lug, "WingBladeLugs", "TrimBlack"), (pin, "WingBladePins", "BoltMetal")):
            V, F, _ = A.join_parts([(lifted(a, 0), b, 0) for a, b, *_ in coll])
            n = f"P992_Aero_{nm}_{side}"
            out[n] = A.reparent(A.mesh_obj(ctx, n, V, F, mat, sharp=32), hinge)
    hinge["travel_rad"] = math.radians(-34)   # DRS open; positive rotation about X closes further
