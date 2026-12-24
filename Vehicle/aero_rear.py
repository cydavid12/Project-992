"""Rear valance with plate recess, diffuser with strakes, exhaust surround."""
import math
import bpy
import numpy as np
import aero_util as A

GAP = .0035
PLAN = [(0, -1.0370), (.12, -1.0355), (.24, -1.0290), (.36, -1.0050), (.46, -.9620), (.555, -.9060), (.645, -.8430), (.715, -.7860), (.765, -.7280), (.803, -.6500),
        (.838, -.570), (.870, -.490), (.896, -.405)]


def _satin(ctx):
    """Diffuser finish: the trim plastic, a little lighter and smoother, so the strake faces and edges catch grazing light."""
    m = bpy.data.materials.get("P992_DiffuserSatin")
    if m is None:
        m = ctx.mat("TrimBlack").copy()
        m.name = "P992_DiffuserSatin"
        for n in m.node_tree.nodes:
            if n.type == "BSDF_PRINCIPLED":
                for key, val in (("Base Color", (.036, .0365, .038, 1)), ("Roughness", .37)):
                    for l in list(n.inputs[key].links):
                        m.node_tree.links.remove(l)
                    n.inputs[key].default_value = val
    return m


def build(ctx, itf, out):
    hi = ctx.quality == "final"
    edge = np.array(itf.get("rear_paint_lower_edge_R") or [[.7953, -.6666, .2774], [.7757, -.7261, .4254], [.7393, -.7736, .5153], [.6438, -.8632, .5395], [.5029, -.9304, .5446], [.36, -.985, .549], [0, -1.02, .549]], float)
    path = A.spline([(-x, y) for x, y in PLAN[:0:-1]] + PLAN, 1001)[500:]      # mirrored, so the centre line stays smooth
    path[0, 0] = 0
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))])
    T = np.gradient(path, s, axis=0)
    T /= np.linalg.norm(T, axis=1)[:, None]
    SM = s[-1]
    sx = lambda x: float(np.interp(x, path[:, 0], s))                    # half width -> arc length

    r = itf.get("plate_recess", {})
    hw, depth, zt = r.get("opening_half_width", .297), r.get("depth", .035), r.get("z_top", .545)
    so = sx(hw)
    prof = A.interp([.12, .16, .20, .25, .290, .3225, .3285, .334, .341, .348, .356, .366, .380, .400, .44, .49, .53, .56],
                    [-.064, -.058, -.045, -.030, -.018, .000, .0130, .0250, .0338, .0376, .0345, .0265, .0180, .0140, .0115, .0070, .0020, .0])
    side = A.interp([.12, .15, .19, .222, .238, .2445, .250, .258, .275, .31, .36, .56], [-.020, -.014, -.003, .0095, .0165, .0180, .0145, .0010, -.0130, -.0170, -.0140, -.004])
    prof, side = A.soften(prof, .12, .58, .0032), A.soften(side, .12, .58, .0060)
    w = .0095                                                            # recess wall width

    # the lower lip runs much straighter across the car than the paint edge above it (outline of direct_side and 3-4tel_Heck)
    flare = A.interp([0, sx(.12), sx(.20), sx(.28), sx(.36), sx(.45), sx(.548), sx(.62), sx(.685), sx(.76), sx(.80)], [0, .0005, .0010, .0030, .0145, .0290, .0480, .0550, .0440, .0140, 0])
    grow = A.interp([.20, .25, .288, .32, .345, .354, .372, .395, .43, .50, .56], [0, .30, .62, .85, .97, 1, .87, .58, .40, .23, 0])
    flare, grow = A.soften(flare, 0, SM, .018), A.soften(grow, .12, .58, .010)
    # the lip turns the corner and runs down beside the diffuser opening as a ridge (triangulated edge of the opening)
    edge_x = A.interp([.189, .2073, .234, .266, .292, .3151], [.652, .6377, .6227, .6036, .5870, .5587])
    need = A.interp([.13, .17, .2073, .234, .266, .295, .318, .345, .356, .374], [.015, .044, .067, .073, .080, .081, .072, .054, .030, 0])

    def off(a, z):
        k = A.smoothstep(sx(.685), sx(.805), a)
        pk = A.smoothstep(sx(.47), sx(.55), a) * (1 - A.smoothstep(sx(.785), sx(.81), a)) * A.smoothstep(.3885, .3985, z) * (1 - A.smoothstep(.4515, .4625, z))      # reflector pocket
        o = prof(z) * (1 - k) + side(z) * k + flare(a) * grow(z) * (1 - .92 * pk)
        xa = np.interp(a, s, path[:, 0])
        o = o + np.maximum(need(z) - flare(a) * grow(z), 0) * (1 - A.smoothstep(.015, .190, xa - edge_x(z))) * A.smoothstep(.48, .56, xa)
        # plate recess: vertical side walls, floor blends out over the lower lip
        o = o - (depth + o - .6 * prof(z)) * (1 - A.smoothstep(so - w / 2, so + w / 2, a)) * A.smoothstep(.366, .404, z)
        # reflector shelves running out of the corner
        c = A.smoothstep(sx(.47), sx(.60), a) * (1 - A.smoothstep(sx(.785), sx(.80), a))
        o = o - .0105 * c * A.smoothstep(.3915, .3985, z) * (1 - A.smoothstep(.4525, .4590, z))
        o = o + .0012 * c * (A.smoothstep(.4585, .4655, z) * (1 - A.smoothstep(.4675, .4885, z)))
        return o

    def surf(U):
        a = np.abs(U[:, 0])
        g = np.sign(U[:, 0])
        x, y = np.interp(a, s, path[:, 0]), np.interp(a, s, path[:, 1])
        tx, ty = np.interp(a, s, T[:, 0]), np.interp(a, s, T[:, 1])
        d = off(a, U[:, 1])
        return np.column_stack([g * (x + d * ty * 1.0), y - d * tx, U[:, 1]])

    # outline in (arc length, z); front face normal must point rearwards: u runs toward +X seen from behind
    P = np.array([(sx(p[0]), p[2]) for p in edge])
    P = A.spline(P, 130)
    e = np.gradient(P, axis=0)
    n = np.stack([-e[:, 1], e[:, 0]], 1) / np.linalg.norm(e, axis=1)[:, None]
    if n[-1, 1] > 0:
        n = -n
    P = P + n * GAP
    P[-1, 0] = 0
    P = P[P[:, 1] > .2815]
    top = [tuple(p) for p in P[::-1]]
    s1 = lambda x, y=None: sx(x)
    low = [(sx(.8035), .2790, .003), (sx(.8385), .2655, .010), (sx(.8600), .2600, .014), (SM - .001, .2560, .004), (SM - .001, .1360, .006), (sx(.840), .1450), (sx(.79), .1580),
           (sx(.735), .1745), (sx(.695), .1800, .020), (sx(.6520), .1890, .012), (sx(.6210), .2360), (sx(.6015), .2690), (sx(.5860), .2925), (sx(.5620), .3120, .030), (sx(.50), .3135),
           (sx(.30), .3195), (sx(.1520), .3236, .012), (sx(.1370), .3415, .010), (0, .3430)]
    R = top + low
    loopR = A.rounded(R + [(-p[0], *p[1:]) for p in R[1:-1]][::-1], .007)
    rim = [(.0055, 0), (.0028, -.0003), (.0009, -.0013), (0, -.0032), (0, -.0100)]
    v, f, m = A.panel(loopR, surf, t=1, rim=rim, grid=(.0065, .0060) if hi else (.0095, .0075))
    out["P992_Aero_RearValance"] = A.mesh_obj(ctx, "P992_Aero_RearValance", v, f, "TrimBlack", sharp=48)

    # ---- diffuser body: rolled rear lip, then a hollow 45 degree fall that flattens out under the car.
    # The lip has its own, flatter plan curve (triangulated from direct_back and 3-4tel_Heck).
    half = .590
    lip = A.interp([0, .14, .30, .447, .548, .600], [-1.0165, -1.0135, -1.0020, -.9815, -.9634, -.9530])
    lipz = A.interp([0, .14, .548, .600], [.3022, .3016, .2985, .2970])
    roll = [(.034, -.0100), (.014, -.0022), (.0065, -.0002), (.0025, -.0008), (.0006, -.0030), (0, -.0062), (.0014, -.0105)]      # (forward of the lip, height below it)
    fall = A.spline([(.0014, .2912), (.0085, .2850), (.029, .2690), (.054, .2430), (.081, .2165), (.118, .1925), (.161, .1735), (.215, .1555), (.310, .1350), (.400, .1265), (.560, .1230)], 60)
    fo = np.argsort(fall[:, 0])
    floor = lambda d: np.interp(d, fall[fo, 0], fall[fo, 1])

    def rows(x):
        dz = float(lipz(abs(x))) - .3016
        P = [(d, .3016 + h + dz) for d, h in roll] + [(d, z + dz * float(A.smoothstep(.20, .28, z))) for d, z in fall[1:]]
        k = max(0.0, abs(x) - (half - .034)) / .034                        # the ends turn down and forward in a soft radius
        r = 1 - math.sqrt(max(0.0, 1 - k * k))
        return [(x, float(lip(abs(x))) + d + .055 * r * float(A.smoothstep(.12, .0, d)), z - (z - .205) * .80 * r * float(A.smoothstep(.20, .30, z))) for d, z in P]
    xs = np.concatenate([-half + .034 * (1 - np.cos(np.linspace(0, math.pi / 2, 16)))[:-1], np.linspace(-half + .034, half - .034, 91), half - .034 * (1 - np.cos(np.linspace(math.pi / 2, 0, 16)))[1:]])
    V, F = A.loft(np.array([rows(x) for x in xs]), closed_u=False, cap=False, flip=False)
    ob = A.mesh_obj(ctx, "P992_Aero_Diffuser", V, F, "TrimBlack", sharp=60, weighted=False)
    satin = _satin(ctx)
    ob.data.materials[0] = satin
    so_ = ob.modifiers.new("Thickness", "SOLIDIFY")
    so_.thickness, so_.offset = .0040, 1.0
    out[ob.name] = ob

    # ---- six strakes: upright trailing edge raked forward at the foot, bowed toward the centre line going forward,
    # each with the narrow stepped shelf on its outboard side
    parts, steps = [], []
    for xr, splay, zb in ((.4475, .108, .1722), (.2995, .078, .1722), (.1550, .028, .1692)):
        yl = float(lip(xr))
        te = A.interp([.170, .230, .283, .288], [.0590, .0340, .0100, .0095])     # raked trailing edge; the splay starts from it
        bow = lambda d, z, xr=xr, splay=splay, te=te: xr - splay * np.clip((d - te(z)) / .255, 0, 1.2)**.90
        for sgn in (1, -1):
            def sm(U, yl=yl, bow=bow, sgn=sgn):
                return np.column_stack([sgn * bow(U[:, 0], U[:, 1]), U[:, 0] + yl, U[:, 1]])
            dd = np.linspace(.312, .013, 38)
            up = [(d, float(floor(d)) + .004) for d in dd]
            pl = [(.0095, .2880, .002), (.0100, .2830), (.0330, .2300), (.0585, zb, .007), (.120, zb - .0110), (.200, zb - .0250), (.314, .1285, .002)]
            q = A.panel(A.rounded(pl + up, .005), sm, t=.0074, r=.0034, grid=.012)
            parts.append((q[0], q[1], 0))
            S = []
            for d in np.linspace(.036, .185, 22):
                z = float(floor(d))
                g = .012 * float(A.smoothstep(.185, .10, d)) + .0005       # shelf stands off the panel, dying out forward
                x = float(bow(d, z))
                w = .024 - .006 * float(A.smoothstep(.09, .185, d))
                S.append([(sgn * (x + u), yl + d - h * .55, z - h) for u, h in ((.001, -.004), (.001, g), (w - .003, g), (w - .0008, g - .0010 * min(1, g / .004)), (w, g * .6), (w + .0015, -.004))])
            steps.append((*A.loft(np.array(S), closed_u=True, cap=True, flip=sgn < 0), 0))
    for nm, ps, sh in (("DiffuserStrakes", parts, 45), ("DiffuserSteps", steps, 35)):
        V, F, _ = A.join_parts(ps)
        out["P992_Aero_" + nm] = A.mesh_obj(ctx, "P992_Aero_" + nm, V, F, "TrimBlack", sharp=sh)
        out["P992_Aero_" + nm].data.materials[0] = satin

    # ---- dark vent wall in the slot between valance and diffuser, with fine vertical ribs
    parts = []
    V, F = A.grid_patch(lambda x, z: (x, float(lip(abs(x))) + .075, z), np.linspace(-.60, .60, 31), np.linspace(.262, .352, 3))
    parts.append((V, F, 0))
    for x in np.arange(.165, .54, .0075):
        for g in (1, -1):
            y, z0 = float(lip(x)) + .022, float(lipz(x)) - .010
            P = A.rounded([(y, z0, .001), (y + .035, z0, 0), (y + .035, z0 + .036, 0), (y, z0 + .036, .001)], .01)
            parts.append((*A.loft([np.column_stack([np.full(len(P), g * x - .0011), P]), np.column_stack([np.full(len(P), g * x + .0011), P])]), 0))
    V, F, _ = A.join_parts(parts)
    out["P992_Aero_DiffuserVent"] = A.mesh_obj(ctx, "P992_Aero_DiffuserVent", V, F, "UnderbodyBlack", weighted=False)

    # ---- black return behind the edge of the diffuser opening, closing the view past the diffuser's ends
    lo_ = [p for p in low if p[0] <= sx(.700)]
    e0 = A.densify(A.spline([p[:2] for p in lo_[:-3]], 60), .008, closed=False)
    parts = []
    for g in (1, -1):
        b0 = surf(np.column_stack([g * e0[:, 0], e0[:, 1] + .0012]))
        S = []
        for d, up_ in ((.0045, 0), (.020, .001), (.055, .003), (.110, .006)):
            q = b0.copy()
            q[:, 1] += d
            q[:, 2] += up_
            S.append(q)
        parts.append((*A.loft(np.array(S), closed_u=False, cap=False, flip=g < 0), 0))
        parts.append((*A.grid_patch(lambda x, z, g=g: (g * x, float(np.interp(x, path[:, 0], path[:, 1])) + .088, z), np.linspace(.520, .690, 12), np.linspace(.165, .345, 12)), 0))
    V, F, _ = A.join_parts(parts)
    out["P992_Aero_DiffuserReturn"] = A.mesh_obj(ctx, "P992_Aero_DiffuserReturn", V, F, "UnderbodyBlack", sharp=50, weighted=False)

    # ---- exhaust surround: framed funnel, open around the two tips
    ol = [(-.1300, .3420, .024), (-.1440, .2800, .07), (-.1240, .1880, .046), (.1240, .1880, .046), (.1440, .2800, .07), (.1300, .3420, .024)]
    outer = A.rounded(ol, .0035, seg=16)
    inner = A.inset(outer, .0060)
    face = lambda U: np.column_stack([U[:, 0], -.9720 - .0800 * np.clip((U[:, 1] - .188) / .154, 0, 1) + .45 * U[:, 0]**2, U[:, 1]])
    v, f, m = A.panel(outer, face, t=1, rim=[(.0026, 0), (.0009, -.0008), (0, -.0026), (0, -.020)], hole_rim=[(.0026, 0), (.0009, -.0008), (0, -.0026), (0, -.010)], holes=[inner], grid=.02)
    out["P992_Aero_ExhaustSurround"] = A.mesh_obj(ctx, "P992_Aero_ExhaustSurround", v, f, "TrimBlack", sharp=45)
    b0 = face(inner)
    rows = []
    for d, k in ((.009, 1.0), (.030, .985), (.070, .965), (.130, .955), (.20, .95)):
        q = b0.copy()
        q[:, 0] *= k
        q[:, 2] = .268 + (q[:, 2] - .268) * k
        q[:, 1] += d
        rows.append(q)
    V, F = A.ring_wall(rows)
    k = len(b0)
    F = [f[::-1] for f in F] + [tuple(range(4 * k, 5 * k))]
    out["P992_Aero_ExhaustDuct"] = A.mesh_obj(ctx, "P992_Aero_ExhaustDuct", V, F, "UnderbodyBlack", sharp=60, weighted=False)
