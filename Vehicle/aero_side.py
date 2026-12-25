"""Wheel-arch blades (four), fender louvres, side skirts, roof fins. Authored on the right, mirrored left."""
import math
import numpy as np
import aero_util as A

RIM = [(.0044, .0034), (.0022, .0030), (.0008, .0020), (0, .0004), (0, -.0010), (.0010, -.0026), (.0030, -.0032)]


def both(ctx, out, name, mat, parts, sharp=42, **kw):
    V, F, _ = A.join_parts([(p[0], p[1], 0) for p in parts])
    for s, side in ((1, "R"), (-1, "L")):
        v, f = (V, F) if s > 0 else A.mirror((V, F, 0))[:2]
        n = f"P992_Aero_{name}_{side}"
        out[n] = A.mesh_obj(ctx, n, v, f, mat, sharp=sharp, **kw)


def right(part):
    """Panels authored as (y, z) -> x face -X; flip so normals point outboard on the right side."""
    return part[0], [tuple(reversed(f)) for f in part[1]], part[2]


def side_panel(poly, xf, res=.007, grid=.014, rim=RIM, holes=()):
    """poly in (y, z). u axis is -y so the mapped normal points to +X."""
    ol = A.rounded([(-p[0], *p[1:]) for p in poly], res)
    hs = [A.rounded([(-p[0], *p[1:]) for p in h], res) for h in holes]
    return A.panel(ol, lambda U: np.column_stack([xf(-U[:, 0], U[:, 1]), -U[:, 0], U[:, 1]]), t=1, rim=rim, grid=grid, holes=hs)


def bar(y0, y1, z, x0, x1, h=.012):
    P = A.rounded([(y0, z - h / 2, .003), (y1, z - h / 2, .003), (y1, z + h / 2, .003), (y0, z + h / 2, .003)], .004)
    return A.lathe((0, 0, 0), (1, 0, 0), [(0, .001), (.001, .001)], 3) if x1 <= x0 else _prism(P, x0, x1)


def _prism(P, x0, x1):
    a = np.column_stack([np.full(len(P), x0), P])
    b = np.column_stack([np.full(len(P), x1), P])
    return A.loft([a, b])


def build(ctx, itf, out):
    skin = A.Skin(ctx)

    # ---- ahead of the front wheel
    f_poly = [(2.806, .5035, .004), (2.875, .5010), (2.905, .4985, .030), (2.936, .470, .03), (2.962, .385), (2.985, .305), (3.004, .235), (3.017, .185),
              (3.025, .1640, .008), (2.846, .1640, .005), (2.8535, .25), (2.848, .36), (2.829, .45)]
    crease = A.interp([.16, .20, .28, .36, .435, .486, .51], [2.8960, 2.8985, 2.9025, 2.8975, 2.8850, 2.8690, 2.8600])

    def fx(y, z):
        """Bowed plate with a flute pressed into the wheel-side strip and a filleted foot on the splitter."""
        flute = A.smoothstep(.004, -.012, y - crease(z)) * A.smoothstep(.197, .203, z) * A.smoothstep(.490, .478, z)
        soft = .35 + .65 * A.smoothstep(.44, .22, z)
        return (.9430 - .0065 * A.smoothstep(.30, .52, z) - .052 * np.clip((y - 2.815) / .20, 0, 1.1)**1.7
                - .0085 * flute * soft - .10 * flute * np.clip(crease(z) - y - .012, 0, .05) + .0086 * A.smoothstep(.192, .160, z)**2)
    both(ctx, out, "FrontBladeOuter", "TrimBlack", [side_panel(f_poly, fx, res=.005, grid=.0065)])
    inner = [(2.816, .492, .01), (2.915, .490, .02), (2.968, .33), (2.998, .20), (3.005, .176, .01), (2.850, .176, .01), (2.853, .27), (2.848, .37), (2.834, .44)]
    parts = [side_panel(inner, lambda y, z: fx(y, z) - .024)]
    for z in (.452, .245):
        parts.append(bar(2.84, 2.900, z, .872, .912, .010))
    both(ctx, out, "FrontBladeInner", "PlasticBlack", parts)

    # ---- behind the front wheel
    b_poly = [(2.137, .5255, .003), (2.045, .5270), (2.012, .5250, .020), (1.986, .5030, .02), (1.969, .458), (1.950, .400), (1.931, .330), (1.911, .240),
              (1.8955, .165), (1.880, .1330, .01), (1.868, .1185, .01), (1.960, .1165), (2.083, .1155, .006), (2.0725, .180), (2.0685, .250), (2.0705, .330),
              (2.0815, .390), (2.1010, .450)]
    yb = A.interp([.115, .180, .250, .330, .390, .450, .5255], [2.083, 2.0725, 2.0685, 2.0705, 2.0815, 2.101, 2.137])
    bx = lambda y, z: .9445 - .011 * A.smoothstep(-.042, .0, y - yb(z)) - .030 * np.clip((2.09 - y) / .20, 0, 1.2)**1.5 - .010 * A.smoothstep(.42, .10, z)
    both(ctx, out, "SideBladeFront", "TrimBlack", [side_panel(b_poly, bx, res=.005, grid=.009)])
    b_in = [(2.050, .500, .01), (1.968, .5000, .018), (1.944, .470, .02), (1.925, .420), (1.900, .335), (1.874, .245), (1.862, .190), (1.853, .1640, .006),
            (1.900, .130, .01), (2.050, .130, .01), (2.040, .30)]
    ix = lambda y, z: bx(y, z) - .026 - .010 * A.smoothstep(1.90, 1.99, y)
    parts = [side_panel(b_in, ix)]
    for z in (.470, .235):
        parts.append(bar(1.985, 2.055, z, .865, .908, .011))
    both(ctx, out, "SideBladeFrontInner", "PlasticBlack", parts)

    # ---- behind the rear wheel
    # Seen from behind (direct_back) the blade leans in towards the ground and runs in one sweep into a shelf that carries on round
    # the bumper corner; the skirt under the shelf hides the wheel house and leaves the tyre standing free on both sides.
    r_poly = [(-.333, .5285, .003), (-.375, .5365), (-.440, .5385, .012), (-.462, .5290, .018), (-.4785, .500), (-.503, .432), (-.531, .345), (-.545, .297),
              (-.556, .272), (-.572, .2560), (-.600, .2465), (-.632, .2420, .006), (-.632, .1530, .006), (-.500, .1400), (-.408, .1330, .006), (-.4045, .180), (-.4050, .250),
              (-.4000, .330), (-.3895, .400), (-.3685, .460)]
    up = A.interp([.13, .16, .23, .30, .40, .50], [.016, .014, .010, .012, .018, .024])      # height correction from the joint camera solve
    r_poly = [(p[0], p[1] + float(up(p[1])), *p[2:]) for p in r_poly]
    yr = A.interp([.149, .194, .261, .343, .418, .482, .5525], [-.408, -.4045, -.4050, -.4000, -.3895, -.3685, -.333])
    lower = A.interp([.405, .47, .53, .58, .63, .68, .73, .78], [.9150, .9080, .8950, .8780, .8520, .8180, .7770, .7250])      # outer edge of the skirt
    wall = A.interp([.405, .490, .570, .650, .728, .786], [.896, .870, .838, .803, .765, .715])                                    # the valance behind it

    def rx(y, z):
        a = -np.asarray(y, float)
        top = .9340 - .008 * A.smoothstep(-.045, .0, y - yr(z)) - .021 * np.clip((a - .40) / .18, 0, 1.2)**1.4 - .012 * A.smoothstep(.52, .27, z)
        foot = lower(np.clip(a, .405, .78)) - .026 * A.smoothstep(.245, .150, z)**1.3
        return top + (np.minimum(foot, top) - top) * A.smoothstep(.345, .262, z)
    both(ctx, out, "SideBladeRear", "TrimBlack", [side_panel(r_poly, rx, res=.005, grid=.009), shelf(rx, wall, lower)])
    r_in = [(-.420, .505, .01), (-.498, .5080, .016), (-.522, .480, .02), (-.540, .420), (-.556, .345), (-.566, .300, .01), (-.440, .290, .01), (-.440, .35)]
    r_in = [(p[0] + .012, p[1] + float(up(p[1])), *p[2:]) for p in r_in]
    parts = [side_panel(r_in, lambda y, z: rx(y, z) - .016)]
    for z in (.470,):
        parts.append(bar(-.500, -.43, z, .845, .915, .007))
    both(ctx, out, "SideBladeRearInner", "PlasticBlack", parts)

    lv = A.Skin(ctx, "P992_Body_Louvre")
    if lv.tree is None:
        louvres(ctx, out)                                     # stand-alone set; the body part carries fitted louvres otherwise
    skirts(ctx, itf, out)
    fins(ctx, itf, out, skin)


def shelf(rx, wall, lower):
    """Ledge and skirt from the foot of the rear blade round the bumper corner, dying out in the valance."""
    S = []
    for a in np.linspace(.418, .776, 48):
        w, x0 = float(wall(a)) - .012, float(lower(a))
        if a > .70:
            x0 += (w + .004 - x0) * float(A.smoothstep(.70, .776, a))
        k = float(A.smoothstep(.60, .776, a))
        e = max(x0 - w, .004)
        zt, zb = .2560 + .006 * k, .1640 + .060 * k
        r = min(.007, .35 * e)
        S.append([(w - .006, -a + .004, zt + .0045), (w + .35 * e, -a, zt + .0020), (x0 - r, -a, zt), (x0 - .30 * r, -a, zt - .25 * r), (x0, -a, zt - .9 * r),
                  (x0 - .0025, -a, zt - .024 * (1 - .5 * k)), (x0 - min(.026, .8 * e), -a, zb), (x0 - min(.030, .9 * e), -a, zb - .004), (w - .006, -a, zb - .004)])
    S = np.array(S)
    S[:, 1:-1, 1] -= .10 * (S[:, 1:-1, 0] - S[:, :1, 0])                      # the ledge follows the outline round the corner
    V, F = A.loft(S, closed_u=True, cap=True)
    return V, F, 0


def coons(c, bow=(0, 0, 0)):
    """Smooth patch from corners FI, FO, RI, RO (front/rear, inner/outer) with edge crown; u: inner->outer, v: front->rear."""
    FI, FO, RI, RO = [np.array(q, float) for q in c]

    def f(U):
        u, v = U[:, :1], U[:, 1:2]
        p = (FI * (1 - u) + FO * u) * (1 - v) + (RI * (1 - u) + RO * u) * v
        return p + np.array(bow) * (4 * u * (1 - u)) + np.array([0, 0, .004]) * (4 * v * (1 - v))
    return f


def unit_panel(fmap, size, t, r, corner, grid, rim=None):
    """Panel over the unit square, authored at metric size so fillets stay true."""
    w, h = size
    ol = A.rounded([(0, 0, corner[0]), (w, 0, corner[1]), (w, h, corner[2]), (0, h, corner[3])], .005)
    return A.panel(ol, lambda U: fmap(U / [w, h]), t=t, r=r, grid=grid, rim=rim)


def louvres(ctx, out):
    slats = []
    bow = (.007, 0, .009)
    for c in (((.796, 2.487, .8370), (.944, 2.598, .7420), (.812, 2.398, .8620), (.936, 2.478, .7860)),
              ((.806, 2.356, .8440), (.941, 2.440, .7690), (.812, 2.286, .8620), (.937, 2.364, .7950))):
        slats.append(unit_panel(coons(c, bow), (.185, .112), .0046, .0020, (.010, .016, .004, .004), .010))
        # small upstand at the inner end closes the side of the step
        f = coons(c, bow)
        v = np.linspace(.02, .995, 14)
        top = f(np.column_stack([np.full(14, .012), v]))
        low = top - np.column_stack([np.full(14, .002), np.zeros(14), .004 + .020 * v**1.5])
        P = np.stack([top, low], 1)
        slats.append((*A.loft(P, closed_u=False, cap=False), 0))
    both(ctx, out, "FenderLouvreSlats", "TrimBlack", slats)
    # recessed tray below the slats and the tapering outlet tail over the arch
    tray = coons(((.800, 2.470, .800), (.930, 2.580, .705), (.800, 2.235, .815), (.925, 2.300, .735)), (.006, 0, .006))
    both(ctx, out, "FenderLouvreTray", "PlasticBlack", [unit_panel(tray, (.18, .28), .003, .0012, (.01, .01, .01, .01), .015)])
    xo = A.interp([2.13, 2.18, 2.25, 2.35, 2.45, 2.54, 2.60], [.9385, .9440, .9520, .9600, .9620, .9560, .9440])
    zo = A.interp([2.13, 2.18, 2.25, 2.35, 2.45, 2.54, 2.60], [.636, .666, .702, .7345, .7470, .7430, .7290])
    tail = [(2.600, .7285, .004), (2.545, .7490), (2.486, .7790, .006), (2.446, .7640, .008), (2.415, .7600), (2.372, .7830, .006), (2.334, .7660, .012),
            (2.250, .7275), (2.185, .6910), (2.150, .6560), (2.139, .6350, .007), (2.165, .6500), (2.250, .7000), (2.350, .7320), (2.420, .7445), (2.500, .7450), (2.560, .7385)]
    fx = lambda y, z: xo(y) - .55 * np.clip(z - zo(y), -.02, 1)**1.0 + .0012
    both(ctx, out, "FenderLouvreTail", "TrimBlack", [side_panel(tail, fx, res=.006, grid=.010)])


def skirts(ctx, itf, out):
    L = np.array(itf.get("sill", {}).get("paint_lower_line_R") or [[.848, 1.84, .16], [.86, 1.2, .155], [.88, .42, .17]], float)
    o = np.argsort(L[:, 1])
    px, pz = A.interp(L[o, 1], L[o, 0]), A.interp(L[o, 1], L[o, 2])
    S = []
    for y in np.concatenate([[.4135, .4150, .4190], np.linspace(.43, 1.885, 90)]):
        x, z = float(px(y)), float(pz(y)) - .0032
        b = float(A.smoothstep(.70, .80, y) * A.smoothstep(1.80, 1.70, y))        # split line of the lower blade
        e = 0.0 if y > .4185 else .003
        w = 1 - .25 * float(A.smoothstep(.55, .415, y))
        S.append([(x + (d - e) * w, y, h) for d, h in (
            (-.200, .1180), (-.020, .1168), (.030, .1172), (.0450, .1185), (.0525, .1212), (.0550, .1255), (.0538, .1300), (.0500, .1335), (.0420, .1370),
            (.0340, .1405), (.0262, .1440), (.0252, .1440 - .0016 * b), (.0240, .1438 - .0016 * b), (.0232, .1452), (.0140, .1490), (.0060, .1528),
            (.0010, z - .0010), (-.0030, z), (-.0080, z + .0010), (-.0120, z + .016), (-.200, z + .016))])
    V, F = A.loft(np.array(S), closed_u=True, cap=True, flip=True)
    both(ctx, out, "SideSkirt", "TrimBlack", [(V, F, 0)], sharp=50)


def fins(ctx, itf, out, skin):
    q = itf.get("roof_fin_R", {})
    a, b = q.get("front", [.477, .845, 1.246]), q.get("rear", [.446, .370, 1.187])
    ys = np.linspace(a[1], b[1], 40)
    X = np.interp(ys, [b[1], .6, a[1]], [b[0], q.get("mid", [.468])[0], a[0]])
    Z = A.interp([.35, .40, .50, .60, .70, .80, .86], [1.1835, 1.1905, 1.2080, 1.2240, 1.2365, 1.2445, 1.2480])(ys)
    pts = np.array([skin.hit((x, y, 1.6), (0, 0, -1), (x, y, z), tol=.05) for x, y, z in zip(X, ys, Z)])
    pts[:, 2] = np.convolve(np.pad(pts[:, 2], 3, mode="reflect", reflect_type="odd"), np.ones(7) / 7, "valid")
    o = np.argsort(pts[:, 1])
    bx, bz = A.interp(pts[o, 1], pts[o, 0]), A.interp(pts[o, 1], pts[o, 2])
    slope = []
    for y in ys:                                            # local cross fall of the roof
        d = .012
        p1 = skin.hit((bx(y) + d, y, 1.6), (0, 0, -1), (0, 0, bz(y) - .30 * d), tol=2)
        p0 = skin.hit((bx(y) - d, y, 1.6), (0, 0, -1), (0, 0, bz(y) + .30 * d), tol=2)
        slope.append(np.clip((p1[2] - p0[2]) / (2 * d), -.9, 0))
    k = float(np.mean(slope))
    ln = a[1] - b[1]
    # flange: u along -y, v across
    fl = A.rounded([(0, -.013, .010), (.10 * ln, -.017), (ln, -.024, .006), (ln, .016, .006), (.10 * ln, .013), (0, .009, .010)], .006)
    P1 = A.panel(fl, lambda U: np.column_stack([bx(a[1] - U[:, 0]) + U[:, 1], a[1] - U[:, 0], bz(a[1] - U[:, 0]) + k * U[:, 1] + .0024]),
                 t=1, rim=[(.0040, .0012), (.0016, .0009), (.0003, .0001), (0, -.0010), (0, -.0045)], grid=.012)
    H = A.interp([0, .030, .062, .088, .115, .25, .45, ln - .02, ln], [.0005, .004, .0170, .0255, .0280, .0300, .0325, .0345, .0345])
    # blade: flat section leaning 6 deg outboard, blended into the flange by a fillet flare
    N = 90
    us = np.concatenate([np.linspace(.022, .13, 36), np.linspace(.136, ln - .016, 54)])
    S = []
    for i, u in enumerate(us):
        y = a[1] - u
        h = float(H(u))
        end = (us[-1] - u)
        h *= float(np.sqrt(np.clip(1 - np.clip(1 - end / .009, 0, 1)**2 * .30, 0, 1)))
        w = .0022 * min(1, .35 + (u - .022) / .05) * (1 if end > .003 else .72)
        prof = [(-w - .0060, 0), (-w - .0030, .0006), (-w - .0011, .0020), (-w, .0052), (-w * .95, h * .55), (-w * .90, h - .0018), (-w * .55, h - .0004), (0, h),
                (w * .55, h - .0004), (w * .90, h - .0018), (w * .95, h * .55), (w, .0052), (w + .0011, .0020), (w + .0030, .0006), (w + .0060, 0)]
        x, z = float(bx(y)), float(bz(y)) + .0030
        S.append([(x + d + .10 * e, y, z + e + k * d) for d, e in [(d, min(e, h)) for d, e in prof]])
    P2 = A.loft(np.array(S), closed_u=True, cap=True, flip=True)
    both(ctx, out, "RoofFin", "TrimBlack", [P1, (*P2, 0)], sharp=55)
