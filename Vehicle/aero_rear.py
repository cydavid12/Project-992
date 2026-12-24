"""Rear valance with plate recess, diffuser with strakes, exhaust surround."""
import math
import numpy as np
import aero_util as A

GAP = .0035
PLAN = [(0, -1.020), (.12, -1.0175), (.24, -1.0075), (.36, -.985), (.46, -.9515), (.555, -.9090), (.645, -.8560), (.715, -.7960), (.765, -.7270), (.803, -.6500),
        (.838, -.570), (.870, -.490), (.896, -.405)]


def build(ctx, itf, out):
    hi = ctx.quality == "final"
    edge = np.array(itf.get("rear_paint_lower_edge_R") or [[.7953, -.6666, .2774], [.7757, -.7261, .4254], [.7393, -.7736, .5153], [.6438, -.8632, .5395], [.5029, -.9304, .5446], [.36, -.985, .549], [0, -1.02, .549]], float)
    path = A.spline(PLAN, 500)
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))])
    T = np.gradient(path, s, axis=0)
    T /= np.linalg.norm(T, axis=1)[:, None]
    SM = s[-1]
    sx = lambda x: float(np.interp(x, path[:, 0], s))                    # half width -> arc length

    r = itf.get("plate_recess", {})
    hw, depth, zt = r.get("opening_half_width", .297), r.get("depth", .035), r.get("z_top", .545)
    so = sx(hw)
    prof = A.interp([.12, .16, .20, .25, .29, .318, .334, .347, .358, .372, .395, .44, .49, .53, .56],
                    [-.064, -.058, -.043, -.013, .011, .029, .0355, .0365, .031, .0195, .0135, .0115, .0070, .0020, .0])
    side = A.interp([.12, .15, .19, .222, .238, .2445, .250, .258, .275, .31, .36, .56], [-.020, -.014, -.003, .0095, .0165, .0180, .0145, .0010, -.0130, -.0170, -.0140, -.004])
    w = .0095                                                            # recess wall width

    def off(a, z):
        k = A.smoothstep(sx(.685), sx(.805), a)
        o = prof(z) * (1 - k) + side(z) * k
        # plate recess: vertical side walls, floor blends out over the lower lip
        o = o - (depth + .4 * (o - .0)) * (1 - A.smoothstep(so - w / 2, so + w / 2, a)) * A.smoothstep(.347, .386, z)
        # reflector shelves running out of the corner
        c = A.smoothstep(sx(.47), sx(.60), a) * (1 - A.smoothstep(sx(.785), sx(.80), a))
        o = o - .0105 * c * A.smoothstep(.372, .382, z) * (1 - A.smoothstep(.434, .444, z))
        o = o + .0035 * c * (A.smoothstep(.440, .447, z) * (1 - A.smoothstep(.449, .470, z)))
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
    P = P[P[:, 1] > .262]
    top = [tuple(p) for p in P[::-1]]
    s1 = lambda x, y=None: sx(x)
    low = [(sx(.8035), .2580, .006), (sx(.8385), .2450, .010), (sx(.8500), .2230, .014), (SM - .001, .2150, .004), (SM - .001, .1360, .006), (sx(.840), .1450), (sx(.79), .1580),
           (sx(.735), .1745), (sx(.695), .1800, .020), (sx(.6480), .1890, .012), (sx(.6130), .2330), (sx(.5870), .2660), (sx(.5550), .2905, .030), (sx(.44), .2935),
           (sx(.20), .3010), (sx(.1445), .3030, .012), (sx(.1290), .3195, .010), (0, .3225)]
    R = top + low
    loopR = A.rounded(R + [(-p[0], *p[1:]) for p in R[1:-1]][::-1], .007)
    rim = [(.0055, 0), (.0028, -.0003), (.0009, -.0013), (0, -.0032), (0, -.0100)]
    v, f, m = A.panel(loopR, surf, t=1, rim=rim, grid=(.0065, .0060) if hi else (.0095, .0075))
    out["P992_Aero_RearValance"] = A.mesh_obj(ctx, "P992_Aero_RearValance", v, f, "TrimBlack", sharp=48)

    # ---- diffuser body: rolled rear lip running down and forward under the car
    half = .588
    sec = [(-.985, .2700), (-.994, .2795), (-1.0005, .2835), (-1.0055, .2815), (-1.0065, .2760), (-1.0045, .2620), (-.998, .2400), (-.984, .2180), (-.958, .1990), (-.915, .1850),
           (-.850, .1740), (-.770, .1650), (-.680, .1580), (-.560, .1500), (-.420, .1420)]
    sec = np.vstack([sec[:3], A.spline(sec[2:], 46)[1:]])
    xs = np.concatenate([np.linspace(-half, -half + .06, 14)[:-1], np.linspace(-half + .06, half - .06, 81), np.linspace(half - .06, half, 14)[1:]])
    plan = A.interp([p[0] for p in PLAN], [p[1] for p in PLAN])
    dy = lambda x: float(plan(abs(x))) + 1.020                             # follow the bumper sweep

    def diff(x, y, z):
        k = max(0.0, abs(x) - (half - .060)) / .060
        roll = 1 - math.sqrt(max(0.0, 1 - k * k))
        rear = float(A.smoothstep(-.60, -.95, y))
        return (x, y + dy(x) * rear + .030 * roll * rear, z - (z - .172) * .92 * roll * rear)
    S = np.array([[diff(x, y, z) for y, z in sec] for x in xs])
    V, F = A.loft(S, closed_u=False, cap=False, flip=False)
    ob = A.mesh_obj(ctx, "P992_Aero_Diffuser", V, F, "TrimBlack", sharp=60, weighted=False)
    so_ = ob.modifiers.new("Thickness", "SOLIDIFY")
    so_.thickness, so_.offset = .0040, 1.0
    out[ob.name] = ob

    def floor_z(x, y):
        o = np.argsort(sec[4:, 0])
        yy = y - dy(x) * float(A.smoothstep(-.60, -.95, y))
        return float(np.interp(yy, sec[4:, 0][o], sec[4:, 1][o]))

    # ---- six strakes: thin, bowed, splayed, tapered to sharp points
    parts = []
    for xr, splay, zb in ((.447, .105, .1575), (.295, .075, .1625), (.1515, .030, .1590)):
        y0 = float(plan(xr)) + .010
        for sgn in (1, -1):
            def sm(U, y0=y0, xr=xr, splay=splay, sgn=sgn):
                q = np.clip((U[:, 0] - y0) / .24, -.05, 1.1)
                return np.column_stack([sgn * (xr - splay * q**1.0 - .010 * np.sin(np.clip(q, 0, 1) * math.pi) + .10 * (U[:, 1] - .21) * (1 - q)), U[:, 0], U[:, 1]])
            yy = np.linspace(y0 + .24, y0 + .013, 26)
            up = [(y, floor_z(xr - splay * (y - y0) / .24, y) + .004) for y in yy]
            pl = [(y0 + .0065, .2660, .002), (y0 - .0020, .2300), (y0 - .0060, .1950), (y0 - .0065, zb, .006), (y0 + .070, zb - .0035), (y0 + .165, zb - .0060), (y0 + .245, zb - .004, .003)]
            q = A.panel(A.rounded(pl + up, .005), sm, t=.0050, r=.0022, grid=.012)
            parts.append((q[0], q[1], 0))
    V, F, _ = A.join_parts(parts)
    out["P992_Aero_DiffuserStrakes"] = A.mesh_obj(ctx, "P992_Aero_DiffuserStrakes", V, F, "TrimBlack", sharp=45)

    # ---- dark vent wall in the slot between valance and diffuser, with fine vertical ribs
    parts = []
    V, F = A.grid_patch(lambda x, z: (x, -.955 + dy(x), z), np.linspace(-.60, .60, 31), np.linspace(.24, .335, 3))
    parts.append((V, F, 0))
    for x in np.arange(.165, .54, .0075):
        for g in (1, -1):
            y = float(plan(x)) + .026
            P = A.rounded([(y, .277, .001), (y + .03, .277, 0), (y + .03, .302, 0), (y, .302, .001)], .01)
            parts.append((*A.loft([np.column_stack([np.full(len(P), g * x - .0011), P]), np.column_stack([np.full(len(P), g * x + .0011), P])]), 0))
    V, F, _ = A.join_parts(parts)
    out["P992_Aero_DiffuserVent"] = A.mesh_obj(ctx, "P992_Aero_DiffuserVent", V, F, "UnderbodyBlack", weighted=False)

    # ---- exhaust surround: framed funnel, open around the two tips
    ol = [(-.1330, .3200, .026), (-.1430, .2700, .06), (-.1290, .1900, .040), (.1290, .1900, .040), (.1430, .2700, .06), (.1330, .3200, .026)]
    outer = A.rounded(ol, .0035, seg=16)
    inner = A.inset(outer, .0060)
    face = lambda U: np.column_stack([U[:, 0], -1.0205 - .020 * A.smoothstep(.21, .31, U[:, 1]) + .45 * U[:, 0]**2, U[:, 1]])
    v, f, m = A.panel(outer, face, t=1, rim=[(.0026, 0), (.0009, -.0008), (0, -.0026), (0, -.020)], hole_rim=[(.0026, 0), (.0009, -.0008), (0, -.0026), (0, -.010)], holes=[inner], grid=.02)
    out["P992_Aero_ExhaustSurround"] = A.mesh_obj(ctx, "P992_Aero_ExhaustSurround", v, f, "TrimBlack", sharp=45)
    b0 = face(inner)
    rows = []
    for d, k in ((.009, 1.0), (.030, .985), (.070, .965), (.130, .955), (.20, .95)):
        q = b0.copy()
        q[:, 0] *= k
        q[:, 2] = .256 + (q[:, 2] - .256) * k
        q[:, 1] += d
        rows.append(q)
    V, F = A.ring_wall(rows)
    k = len(b0)
    F = [f[::-1] for f in F] + [tuple(range(4 * k, 5 * k))]
    out["P992_Aero_ExhaustDuct"] = A.mesh_obj(ctx, "P992_Aero_ExhaustDuct", V, F, "UnderbodyBlack", sharp=60, weighted=False)
