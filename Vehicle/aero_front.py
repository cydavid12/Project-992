"""Front black fascia with sideblade scoops, central intake with honeycomb and duct, splitter."""
import numpy as np
import aero_util as A

GAP = 0.0035
PAINT = [[0.7791, 3.2046, 0.1661], [0.7739, 3.2121, 0.194], [0.7643, 3.2267, 0.2455], [0.7565, 3.2401, 0.2866], [0.7474, 3.2495, 0.3255],
         [0.7337, 3.2543, 0.3682], [0.7158, 3.2607, 0.4045], [0.6938, 3.2759, 0.4257], [0.6664, 3.3035, 0.4289], [0.6277, 3.3298, 0.4254],
         [0.5771, 3.3471, 0.4227], [0.5259, 3.3671, 0.4151], [0.4775, 3.3924, 0.4025], [0.45, 3.405, 0.396], [0.3, 3.455, 0.378],
         [0.15, 3.475, 0.372], [0, 3.48, 0.37]]
OPENING = [(0, .3375), (.25, .3355), (.40, .3325, .02), (.482, .322, .035), (.505, .285), (.5135, .235), (.5150, .199, .02), (.500, .1725, .03),
           (.44, .1595, .04), (.25, .1555), (0, .1555)]


def build(ctx, itf, out):
    hi = ctx.quality == "final"
    edge = np.array(itf.get("front_paint_lower_edge_R") or PAINT, float)
    o = np.argsort(edge[:, 0])
    ex, ey = edge[o, 0], edge[o, 1]
    keep = np.concatenate([[True], np.diff(ex) > 1e-4])
    # smooth plan curve, extended round the corner
    plan0 = A.interp(np.append(ex[keep], [.86, .93]), np.append(ey[keep], [ey[keep][-1] - .19, ey[keep][-1] - .42]))
    gx = np.linspace(0, .93, 400)
    gy = plan0(np.abs(gx))
    ker = np.exp(-np.linspace(-2, 2, 31)**2)
    ker /= ker.sum()
    pad = np.concatenate([gy[15:0:-1], gy, gy[-1] + (gy[-1] - gy[-2]) * np.arange(1, 16)])
    gy = np.convolve(pad, ker, "valid")

    def plan(x):
        return np.interp(np.abs(x), gx, gy)

    lip = A.interp([.140, .150, .158, .164, .172, .181, .192, .205, .25, .30, .333, .346, .356, .366, .374, .43],
                   [.002, .004, .008, .0105, .0095, .000, -.014, -.022, -.022, -.008, .0015, .0040, .0045, .003, .000, -.004])

    lip = A.soften(lip, .13, .45, .0035)
    # beside the intake the face is a hollow channel standing on a forward-swept ledge (nose outline of direct_side)
    lipo = A.interp([.140, .150, .159, .166, .175, .187, .200, .216, .240, .270, .314, .338, .348, .357, .366, .374, .43],
                    [.002, .005, .0085, .0080, .0010, -.0130, -.0255, -.0325, -.0310, -.0230, -.0110, .0000, .0040, .0050, .0035, .000, -.004])

    lipo = A.soften(lipo, .13, .45, .0065)
    zo = np.argsort(edge[:14, 2])
    ez, exx = edge[:14, 2][zo], edge[:14, 0][zo]
    xin = A.interp([.180, .20, .26, .31, .36, .405], [.7430, .7400, .7300, .7215, .7125, .7030])   # inner edge of the sideblade slot

    def scoop(x, z):
        """The face falls away gently toward the sideblade slot; the floor sweeps up from the splitter."""
        x = np.abs(x)
        floor = A.smoothstep(.172, .250, z)
        roof = 1 - .8 * A.smoothstep(.335, .41, z)
        return -(.042 * A.smoothstep(.55, .71, x)) * floor * roof

    def surf(U):
        x, z = U[:, 0], U[:, 1]
        w = A.smoothstep(.28, .53, np.abs(x))
        fade = 1 - A.smoothstep(.55, .71, np.abs(x))
        drl = -.032 * A.smoothstep(.364, .386, z) * A.smoothstep(.36, .56, np.abs(x))      # tuck behind the light bar
        return np.column_stack([x, plan(x) + (lip(z) * (1 - w) + lipo(z) * w) * fade - .009 * A.smoothstep(.10, .34, np.abs(x)) * (1 - A.smoothstep(.55, .70, np.abs(x))) * (1 - A.smoothstep(.335, .372, z)) * (1 + 1.2 * (1 - A.smoothstep(.165, .235, z))) + scoop(x, z) + drl, z])

    # outline in the front projection, a shut-line gap inside the painted edge
    zbot = A.interp([0, .22, .39, .50, .61, .69, .775], [.1485, .1485, .1495, .1545, .1615, .1655, .1665])
    right = edge[np.argsort(-edge[:, 2] * 0 - np.arange(len(edge)))][::-1] if False else edge
    P = [(float(p[0]), float(p[2])) for p in right]                      # corner tip -> centre top
    P = A.spline(P, 140)
    e = np.gradient(P, axis=0)
    n = np.stack([-e[:, 1], e[:, 0]], 1)
    n /= np.linalg.norm(n, axis=1)[:, None]
    if n[-1, 1] > 0:
        n = -n
    P = P + n * GAP
    P[-1, 0] = 0
    ztop, zlow = .4035, .1935                                              # slot top and bottom at the inner edge
    i = int(np.argmax(P[:, 1] > ztop + .0065))
    corner = P[(P[:, 1] > .1690) & (P[:, 1] < zlow - .008)][::-1]
    zz = np.linspace(ztop, zlow, 34)
    inner = np.column_stack([xin(zz), zz])
    side = A.rounded([(*P[i], .004), (float(xin(ztop)) , ztop, .012), *[tuple(q) for q in inner[2:-2]], (float(xin(zlow)), zlow, .012),
                      (float(corner[0, 0]), zlow - .006, .004), tuple(corner[len(corner) // 2]), tuple(corner[-1]), (corner[-1, 0] - .15, .1685), (P[i, 0] - .15, .45)], .005)
    k0 = int(np.argmin(np.linalg.norm(side - P[i], axis=1)))
    side = np.roll(side, -k0, 0)
    mid = np.array([float(xin(.30)), .30])
    if np.argmin(np.linalg.norm(side - mid, axis=1)) > np.argmin(np.linalg.norm(side - corner[-1], axis=1)):
        side = np.roll(side[::-1], 1, 0)                                   # walk the way that descends along the slot
    side = side[:int(np.argmin(np.linalg.norm(side - corner[-1], axis=1))) + 1]
    half_top = np.vstack([P[i + 1:][::-1], side])
    P = side[::-1]
    xb = np.linspace(P[0, 0], 0, 90)[1:]
    bottom = np.column_stack([xb, zbot(xb)])                              # corner -> centre bottom
    R = np.vstack([half_top, bottom])
    L = R[::-1][1:-1] * [-1, 1]
    ol = A.densify(np.vstack([R, L]), .007)
    hr = [tuple(p) for p in OPENING]
    hl = [(-p[0], *p[1:]) for p in hr[1:-1]][::-1]
    hole = A.rounded(hr + hl, .007)
    hole = A.densify(A.spline(hole[::2], len(hole), closed=True)[:-1], .007)
    rim = [(.007, .0), (.0035, -.0004), (.0012, -.0016), (0, -.0040), (0, -.012)]
    hrim = [(.0085, .0), (.0058, -.0004), (.0034, -.0015), (.0015, -.0034), (.0004, -.0058), (0, -.0085), (0, -.012)]

    def skin(U):
        """the visible face: 12 mm proud of the fitted section, measured square to it"""
        d = 4e-4
        n = np.cross(surf(U + [d, 0]) - surf(U - [d, 0]), surf(U + [0, d]) - surf(U - [0, d]))
        return surf(U) + .012 * n * np.sign(n[:, 1:2]) / np.linalg.norm(n, axis=1)[:, None]

    def straight(U, N):
        """Round the intake the edge rolls straight back into the duct: an even lip however steeply the face leans."""
        N = N * np.where(N[:, 1:2] < 0, -1, 1)
        w = 1 - A.smoothstep(.016, .034, A.seg_dist(hole, U))[:, None]
        N = N * (1 - w) + np.array([0, 1., 0]) * w
        return N / np.linalg.norm(N, axis=1)[:, None]
    v, f, m = A.panel(ol, skin, t=1, rim=rim, hole_rim=hrim, holes=[hole], nfun=straight, grid=(.0070, .0035) if hi else (.011, .0050))
    f = [q[::-1] for q in f]                                               # (x, z) runs clockwise seen from ahead
    fascia = A.mesh_obj(ctx, "P992_Aero_FrontFascia", v, f, "TrimBlack", sharp=48)
    out[fascia.name] = fascia

    # sideblade slot: deep dark channel between the face and the painted edge
    zz = np.linspace(.4085, .1865, 40)
    ie = np.column_stack([xin(np.clip(zz, .18, .405)), zz])
    oe = np.column_stack([np.interp(zz, ez, exx) - .0012, zz])
    loop = A.densify(np.vstack([ie, oe[::-1]]), .008)
    ring = []
    for d, sq in ((.003, 1.0), (.012, 1.0), (.035, .97), (.075, .90), (.120, .80)):
        c0 = loop.mean(0)
        q = c0 + (loop - c0) * [sq, 1 - (1 - sq) * .3]
        w = A.smoothstep(0, 1, (loop[:, 0] - np.interp(loop[:, 1], zz[::-1], ie[::-1, 0])) / .035)
        y = plan(loop[:, 0]) + (scoop(loop[:, 0], loop[:, 1]) - .004) * (1 - w) - .003 - d
        ring.append(np.column_stack([q[:, 0] - .25 * d, y, q[:, 1]]))
    V, F = A.ring_wall(ring, flip=True)
    F = F + [tuple(range(4 * len(loop), 5 * len(loop)))]
    a2, b2 = A.mirror((V, F, 0))[:2]
    V, F, _ = A.join_parts([(V, F, 0), (a2, b2, 0)])
    out["P992_Aero_SidebladeSlot"] = A.mesh_obj(ctx, "P992_Aero_SidebladeSlot", V, F, "PlasticBlack", sharp=50)

    # intake duct walls behind the opening
    base = skin(hole) - np.array([0, .0115, 0])                            # starts exactly on the back of the rolled edge
    lo, up = lambda x: .1790 + .015 * (np.abs(x) / .45)**2, lambda x: .3345 - .003 * (np.abs(x) / .45)**4
    rows = []
    for d, k in ((0, 1.0), (.004, 1.0), (.012, .999), (.022, .997), (.034, .994), (.046, .990), (.10, .970), (.16, .955)):
        q = base.copy()
        q[:, 0] *= k
        q[:, 2] = .249 + (q[:, 2] - .249) * k
        q[:, 1] -= d
        low = A.smoothstep(.21, .165, hole[:, 1])                           # floor ramps up from the lip to the foot of the mesh
        q[:, 2] += low * (lo(np.clip(q[:, 0], -.46, .46)) - .0015 - q[:, 2]) * float(A.smoothstep(0, .046, d))
        rows.append(q)
    V, F = A.ring_wall(rows)
    k = len(hole)
    lit = [0 if (f[0] // k < 5 and hole[f[0] % k, 1] < .20) else 1 for f in F]
    n = "P992_Aero_FrontIntakeDuct"
    out[n] = A.mesh_obj(ctx, n, V, F, ["TrimBlack", "PlasticBlack"], sharp=60, face_mats=lit)
    # honeycomb on a plane following the bumper curve
    mesh_y = lambda x: plan(x * .93) - .034 - .034 * (np.abs(x) / .45)**4
    clip = lambda C: (np.abs(C[:, 0]) < .449) & (C[:, 1] > lo(C[:, 0]) - .004) & (C[:, 1] < up(C[:, 0]) + .005)
    X, F = A.honeycomb(lambda U: np.column_stack([U[:, 0], mesh_y(U[:, 0]) + .10 * (.25 - U[:, 1]), U[:, 1]]),
                       (-.449, .160, .449, .336), clip, .0084, .0019, (0, -.0045, 0))
    out["P992_Aero_FrontMesh"] = A.mesh_obj(ctx, "P992_Aero_FrontMesh", X, F, "MeshGrille", sharp=30, weighted=False)
    # slim mesh stiffeners, outer posts and a dark core
    parts = []
    for x0 in (-.154, .154):
        parts.append(A.tube([(x0 * (1 + .02 * (z - .25) / .08), mesh_y(np.array([x0]))[0] + .10 * (.25 - z) + .0015, z) for z in np.linspace(.181, .335, 8)], .0018, 8))
    posts = []
    for s in (-1, 1):
        o1 = A.rounded([(.186, 0, .0), (.332, 0, .0), (.332, .013, .004), (.188, .013, .004)], .006)
        posts.append(A.panel(o1, lambda U, s=s: np.column_stack([s * (.4495 + U[:, 1]), mesh_y(.45 + U[:, 1]) + .012 + .10 * (.25 - U[:, 0]), U[:, 0]]), t=.004, grid=.01))
    V, F, _ = A.join_parts([(a, b, 0) for a, b in parts])
    out["P992_Aero_FrontMeshRibs"] = A.mesh_obj(ctx, "P992_Aero_FrontMeshRibs", V, F, "MeshGrille")
    V, F, _ = A.join_parts([(a, b, 0) for a, b, _ in posts])
    out["P992_Aero_FrontMeshPosts"] = A.mesh_obj(ctx, "P992_Aero_FrontMeshPosts", V, F, "PlasticBlack")
    V, F = A.grid_patch(lambda x, z: (x, float(plan(x)) - .15, z), np.linspace(-.52, .52, 21), np.linspace(.15, .35, 3))
    out["P992_Aero_FrontIntakeCore"] = A.mesh_obj(ctx, "P992_Aero_FrontIntakeCore", V, F, "UnderbodyBlack", weighted=False)

    # splitter: plan path of the lip edge, offset inward along its normal
    c = 3.4980
    key = np.array([(0, c, .1500), (.15, c - .006, .1500), (.30, c - .030, .1497), (.43, c - .078, .1495), (.55, c - .142, .1500), (.66, c - .208, .1512),
                    (.75, c - .276, .1530), (.832, c - .352, .1545), (.893, c - .445, .1575), (.928, c - .545, .1615), (.940, c - .640, .1635), (.9435, 2.843, .1635)])
    half = A.spline(key, 130)
    path = np.vstack([half[::-1] * [-1, 1, 1], half[1:]])
    path[:len(half), 0] *= 1
    t = np.gradient(path, axis=0)
    t[:, 2] = 0
    t /= np.linalg.norm(t, axis=1)[:, None]
    nrm = np.column_stack([-t[:, 1], t[:, 0], np.zeros(len(t))])         # outward (forward at centre)
    if nrm[len(half) - 1, 1] < 0:
        nrm = -nrm
    sec = [(.30, -.0330), (.16, -.0315), (.090, -.0290), (.045, -.0240), (.018, -.0165), (.0065, -.0105), (.0018, -.0055), (0, -.0010), (.0008, .0035),
           (.0035, .0070), (.0085, .0092), (.018, .0108), (.034, .0125), (.052, .0140), (.075, .0145)]
    a = np.linalg.norm(np.diff(path, axis=0), axis=1)
    joint = [i for i in range(len(path) - 1) if (abs(path[i, 0]) - .778) * (abs(path[i + 1, 0]) - .778) < 0]
    bounds = [0, *joint, len(path) - 1]
    parts = []
    for i0, i1 in zip(bounds[:-1], bounds[1:]):
        S = []
        idx = list(range(i0 + (0 if i0 == 0 else 1), i1 + 1))
        for i in idx:
            w = A.smoothstep(.80, .93, abs(path[i, 0]))
            S.append([path[i] - nrm[i] * min(d, .30 - .20 * w) + [0, 0, h * (1 - .25 * w)] for d, h in sec])
        S = np.array(S)
        # 0.8 mm butt joint between the centre and outer splitter sections
        if i0:
            S[0] += (S[0] - S[1]) * .93
        if i1 != len(path) - 1:
            S[-1] += (S[-1] - S[-2]) * -.05
        parts.append((*A.loft(S, closed_u=True, cap=True), 0))
    V, F, _ = A.join_parts(parts)
    out["P992_Aero_Splitter"] = A.mesh_obj(ctx, "P992_Aero_Splitter", V, F, "TrimBlack", sharp=50)
