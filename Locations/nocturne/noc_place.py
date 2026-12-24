"""Nocturne geometry: road, embankment, granite block with the two portals, iron trestle, brick arches, river, bridge, town, train.
Everything static goes into one lap collection; scene.py repeats that collection one lap back and one lap ahead."""
import inspect, math, random
import bpy
import numpy as np
from mathutils import Matrix, Vector
import noc_mats  # noqa: F401  (paths and materials)
import kit, plan
from kit import B, M, inst
import road, road_build, tunnel, buildings

P, AX, RAILZ = plan.LAP, -5.2, 7.0                 # lap, axis of the freight line, top of rail
KR, KL, PH = 2.5, -14.5, .13                       # kerb faces measured from the kerb lane, pavement height
WALL, ROW, LEFT = -10.2, 6.2, -18.2                # brick arches, right-hand house fronts, left-hand house fronts
HALF = 3.86                                        # half width of a slip road and its tunnel
QT = (-47.5, 688.)                                 # clock tower on its bastion in the river
BLOCK_W, BLOCK_E, STEP_Y = -20.9, 5.2, 170.


def off(y, d):
    """Point d metres to the right of the kerb lane at lap coordinate y (may lie outside 0..P)."""
    s = plan.slope(y); n = math.hypot(1, s)
    return plan.x_road(y) + d / n, y - d * s / n


def ys(a, b, st=2.):
    n = max(1, round((b - a) / st)); return [a + (b - a) * i / n for i in range(n + 1)]


def strip(name, col, A, Bb, mat, z=PH, kerb="", drop=.35, kw=.16):
    """Level paving between two edge lines (A left, B right). kerb: which edges carry a granite kerb: 'a', 'b' or 'ab'."""
    b = B(); A = [Vector((*p, z)) for p in A]; Bb = [Vector((*p, z)) for p in Bb]
    if len(A) != len(Bb):
        raise ValueError("edge lines differ")
    side = lambda L, i: ((L[min(i + 1, len(L) - 1)] - L[max(i - 1, 0)]).normalized()).cross(Vector((0, 0, 1)))
    ia = [p + side(A, i) * (kw if "a" in kerb else 0) for i, p in enumerate(A)]; ib = [p - side(Bb, i) * (kw if "b" in kerb else 0) for i, p in enumerate(Bb)]
    n = len(A)
    b.add(ia + ib, [(i, n + i, n + i + 1, i + 1) for i in range(n - 1)], mat)
    for e, L, I, sg in (("a", A, ia, -1), ("b", Bb, ib, 1)):
        if e not in kerb:
            continue
        ch = .022; V = []
        for i, p in enumerate(L):
            s = side(L, i) * sg
            V += [I[i] + Vector((0, 0, .004)), p - s * ch + Vector((0, 0, .004)), p - s * .004 + Vector((0, 0, -ch + .004)), p + s * .006 - Vector((0, 0, drop))]
        F = [(4 * i + j, 4 * i + j + 1, 4 * i + 5 + j, 4 * i + 4 + j) for i in range(n - 1) for j in range(3)]
        b.add(V, [f if sg > 0 else f[::-1] for f in F], "NOC_Kerb")
    return b.obj("NOC_" + name, col)


# ------------------------------------------------------------------------------------------------ roads
def main_road(col):
    pts = [off(P * i / 64, -6.) for i in range(65)]
    lane = lambda i, d, u, w=3.4: dict(id=i, width=w, dir=d, use=u)
    seg = road.Segment({"id": "noc", "location": "nocturne", "loop": True, "control_points": [[x, y, 0.] for x, y in pts], "traffic_side": "right",
                        "lanes": [lane("L1", -1, .8), lane("L2", -1, .7), lane("M", 1, 0., 1.8), lane("R2", 1, .7), lane("R1", 1, .9)], "ego_lane": "R1", "shoulder": .5, "bank": 0., "crown": 0., "entry": {"tangent": [0, 1, 0]}, "exit": {"tangent": [0, 1, 0]},
                        "speed_limit": 13.9, "surface": "asphalt_worn", "marking_style": "us", "edges": {q: {"gutter": .3, "kerb": "none", "verge": 0.} for q in ("left", "right")},
                        "patches": {"per_km": 26}, "drain_spacing": 24, "seed": 31, "roughness": .6})
    surf = road.Surface(seg)
    print("ROAD", round(surf.length, 1), road.validate(surf)[:4])
    road_build.build_road(surf, "final", s_range=(0., surf.length), collection=col)
    return surf


def slips(col, inner, clip):
    """Open slip roads and the link tunnels. In the loop both tunnels stop in the dark a little way in."""
    src = inspect.getsource(tunnel.portal).replace("side, up = 5.0, 2.0", "side, up = .75, .85")
    exec(compile(src, "portal", "exec"), tunnel.__dict__)
    a, b = plan.MOUTH_OUT, plan.MOUTH_IN
    one = dict(location="nocturne", traffic_side="right", ego_lane="R1", bank=0., crown=0., speed_limit=13.9, surface="asphalt_worn", drain_spacing=0, roughness=.6)
    lane = [dict(id="R1", width=4., dir=1, use=.7)]
    flat = {q: {"gutter": 0., "kerb": "none", "verge": 0.} for q in ("left", "right")}
    for n, x, y0, y1 in (("out_open", plan.EMB, 4., a + .4), ("in_open", plan.R1, b - .4, 286.)):
        seg = road.Segment({"id": n, "control_points": [[x, y, 0.] for y in np.linspace(y0, y1, 5)], "lanes": lane, "shoulder": .75, "edges": flat, "marking_style": "none", **one})
        road_build.build_road(road.Surface(seg), "final", collection=col, origin=(0, 0, .007))
    end = {"left": {"gutter": .3, "kerb": "barrier", "path": .75}, "right": {"gutter": .3, "kerb": "barrier", "path": .75}}
    import json, os
    for n, x, role, lining, y0, y1 in (("out", plan.EMB, "link_out", "rock", a, JOIN[0]), ("in", plan.R1, "link_in", "tiled", JOIN[1], b)):
        L = y1 - y0
        t = {"id": n, "role": role, "s0": 0. if role == "link_out" else 0., "s1": L, "lining": lining, "lamp": "flood_sodium" if n == "out" else "strip_warm", "portal_material": "Stone", "portal": "headwall", "fans": 0}
        seg = road.Segment({"id": "link_" + n, "control_points": [[x, y, 0.] for y in np.linspace(y0, y1, 6)], "lanes": lane, "shoulder": .75, "edges": end, "marking_style": "none", "tunnels": [t], **one})
        full = clip == {"out": "departure", "in": "arrival"}[n]; keep = 74.
        rng = None if full else ((0., keep) if n == "out" else (L - keep, L))
        road_build.build_road(road.Surface(seg), "final", s_range=rng, collection=inner)
        if full:                                                # the neighbour's half of the shared dark section, so nothing ends at the join
            far = (y1, y1 + 120.) if n == "out" else (y0 - 120., y0); role2 = "link_in" if n == "out" else "link_out"
            seg2 = road.Segment({"id": "beyond_" + n, "control_points": [[x, y, 0.] for y in np.linspace(*far, 6)], "lanes": lane, "shoulder": .75, "edges": end, "marking_style": "none",
                                 "tunnels": [dict(t, id="beyond_" + n, role=role2, s0=0., s1=120.)], **one})
            road_build.build_road(road.Surface(seg2), "final", s_range=(0., 40.) if n == "out" else (80., 120.), collection=inner)
            q = B(); yy = y1 + 40. if n == "out" else y0 - 40.
            q.box((x - 4.2, yy - .05, -.1), (x + 4.2, yy + .05, 7.), "NOC_Black", 0); q.obj("NOC_PlugFar", inner)
        else:
            q = B(); yy = y0 + keep if n == "out" else y1 - keep
            q.box((x - 4.2, yy - .05, -.1), (x + 4.2, yy + .05, 7.), "NOC_Black", 0); q.obj("NOC_Plug_" + n, inner)


JOIN = [203.7, 78.4]                                # set from the Motion track by scene.py


def paving(col):
    X = lambda x, Y: [(x, y) for y in Y]
    O = lambda d, Y: [off(y, d) for y in Y]
    # river side
    Y = ys(556., P + 284., 2.); strip("Promenade", col, O(KL - 6.6, Y), O(KL, Y), "NOC_Flag", kerb="b")
    Y = ys(284., 556., 2.); strip("PavementL", col, X(LEFT - .4, Y), O(KL, Y), "NOC_Flag", kerb="b")
    # right side: shopping street under the line, plaza at the bend, arches, slip kerb, yard and the two gores
    Y = ys(277., 622., 2.); strip("PavementR", col, O(KR, Y), X(ROW + .4, Y), "NOC_Flag", kerb="a")
    Y = ys(plan.MOUTH_IN, 277., 2.); strip("PavementIn", col, X(HALF, Y), X(ROW + .4, Y), "NOC_Flag", kerb="a")
    Y = ys(622., P + 14., 2.); strip("PavementArches", col, O(KR, Y), X(WALL + .3, Y), "NOC_Flag", kerb="a")
    Y = ys(P + 14., P + plan.MOUTH_OUT, 2.); strip("PavementOut", col, [(max(plan.EMB + HALF, off(P + 14., KR)[0]) if y > P + 20 else plan.EMB + KR + (HALF - KR) * (y - P - 14.) / 6., y) for y in Y], X(WALL + .3, Y), "NOC_Flag", kerb="a")
    Y = ys(57., plan.MOUTH_OUT + .2, 1.5); strip("GoreOut", col, O(KR, Y), [(max(plan.EMB - HALF, off(y, KR)[0] + .4), y) for y in Y], "NOC_Sett", kerb="ab")
    Y = ys(plan.MOUTH_OUT, STEP_Y, 2.); strip("PavementBlock", col, O(KR, Y), X(BLOCK_W + .2, Y), "NOC_Flag", kerb="a")
    Y = ys(STEP_Y, plan.MOUTH_IN, 2.); strip("Yard", col, O(KR, Y), X(-5., Y), "NOC_Sett", kerb="a")
    Y = ys(plan.MOUTH_IN, 238., 1.5); strip("GoreIn", col, O(KR, Y), [(max(plan.R1 - HALF, off(y, KR)[0] + .4), y) for y in Y], "NOC_Sett", kerb="ab")
    Y = ys(0., P, 2.); strip("Median", col, O(-5.13 - 1.8, Y), O(-5.13, Y), "NOC_Sett", z=.15, kerb="ab")
    b = B()
    b.add([(-16., 0, -.05), (260, 0, -.05), (260, P, -.05), (-16., P, -.05)], [(0, 1, 2, 3)], "NOC_Ground"); b.obj("NOC_GroundR", col)
    b = B(); b.add([(-92., 286., -.05), (-10., 286., -.05), (-10., 552., -.05), (-92., 552., -.05)], [(0, 1, 2, 3)], "NOC_Ground"); b.obj("NOC_GroundL", col)


def quay(col):
    """River wall, iron railing with granite piers and lanterns; water; far quay with its row of lamps."""
    d = KL - 6.6
    Y = ys(552., P + 288., 2.); L = [off(y, d) for y in Y]; b = B()
    for i in range(len(Y) - 1):
        (x0, y0), (x1, y1) = L[i], L[i + 1]
        b.add([(x0 - .3, y0, -4.4), (x1 - .3, y1, -4.4), (x1 - .3, y1, PH), (x0 - .3, y0, PH)], [(3, 2, 1, 0)], "NOC_Quay")
        for lo, hi, z0, z1, m in ((-.42, .16, PH - .25, .36, "NOC_Trim"),):
            V = [(x + q, y, z) for (x, y) in (L[i], L[i + 1]) for q, z in ((lo, z0), (lo, z1), (hi, z1), (hi, z0))]
            b.add(V, [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6)], m)
    b.obj("NOC_QuayWall", col)
    p = B()                                                     # one 2 m railing panel along +Y
    for z, r in ((.98, .034), (.86, .014), (.50, .014)):
        p.tube([(0, 0, z), (0, 2., z)], r, "NOC_IronDark", 8, False)
    for i in range(14):
        p.box((-.009, i / 7 + .06, .47), (.009, i / 7 + .078, .87), "NOC_IronDark", 0)
    p.lathe([(.05, .34), (.055, .40), (.03, .46), (.03, .9), (.045, .95), (.05, 1.02), (.02, 1.08), (0, 1.09)], "NOC_IronDark", seg=10)
    me = p.mesh("NOC_RailPanel")
    for i in range(len(Y) - 1):
        a, c = Vector(L[i]), Vector(L[i + 1]); v = c - a
        inst(me, f"NOC_Railing_{i:03d}", col, (a.x - .1, a.y, 0), (0, 0, math.atan2(-v.x, v.y)), (1, v.length / 2, 1))
    q = B(); q.box((-.32, -.32, 0), (.32, .32, 1.12), "NOC_Trim", .02); q.box((-.38, -.38, 1.12), (.38, .38, 1.24), "NOC_Trim", .03)
    q.lathe([(.16, 1.24), (.10, 1.30), (.05, 1.45), (.045, 2.5), (.09, 2.56), (.12, 2.6)], "NOC_IronDark", seg=12)
    q.lathe([(.115, 2.6), (.17, 2.95), (.165, 2.99)], "NOC_LampAmber", seg=8, smooth=False); q.lathe([(.21, 2.98), (.19, 3.04), (.06, 3.2), (.02, 3.32), (0, 3.33)], "NOC_IronDark", seg=8, smooth=False)
    me = q.mesh("NOC_QuayPier"); out = []
    for i, y in enumerate(np.arange(560., P + 284., 20.)):
        x, yy = off(y, d); inst(me, f"NOC_QuayPier_{i:02d}", col, (x - .12, yy, 0)); out.append((x - .12, yy, 2.8))
    w = B(); w.add([(-345, 0, -3.6), (-20, 0, -3.6), (-20, P, -3.6), (-345, P, -3.6)], [(0, 1, 2, 3)], "NOC_Water"); w.obj("NOC_River", col)
    f = B(); f.box((-420, 0, -5), (-340, P, -.6), "NOC_Quay", 0)
    for y in np.arange(8., P, 25.):
        f.tube([(-342, y, -.6), (-342, y, 5.)], .09, "NOC_IronDark", 5); f.box((-342.4, y - .4, 5.), (-341.6, y + .4, 5.45), "NOC_LampWarm", 0)
    f.obj("NOC_FarQuay", col)
    return out


# ------------------------------------------------------------------------------------------------ the freight line
def block(col, front):
    """Granite bulkhead that carries the line between the arches and the iron. Its end walls hold the portals."""
    a, b, H = plan.MOUTH_OUT, plan.MOUTH_IN, RAILZ + 1.1
    w = B()
    faces = [((BLOCK_W, STEP_Y), (BLOCK_W, a)), ((-5.6, b), (-5.6, STEP_Y)), ((-5.6, STEP_Y), (BLOCK_W, STEP_Y)), ((BLOCK_E, a), (BLOCK_E, b))]
    for p, q in faces:
        w.add([(*p, -.2), (*q, -.2), (*q, H), (*p, H)], [(0, 1, 2, 3)], "NOC_Granite")
    for y0, y1, x, dn in ((a, STEP_Y, BLOCK_W, -1), (STEP_Y, b, -5.6, -1)):
        n = max(1, round((y1 - y0) / 7.2)); st = (y1 - y0) / n
        for i in range(n + 1):
            y = y0 + st * i; lo, hi = max(y - .75, y0 + .01), min(y + .75, y1 - .01)
            w.box((x - .30, lo, -.2), (x + .2, hi, H - 1.35), "NOC_Granite", .03); w.box((x - .42, lo - .08, -.2), (x + .2, hi + .08, .75), "NOC_Trim", .04)
            w.box((x - .40, lo - .06, H - 1.6), (x + .2, hi + .06, H - 1.3), "NOC_Trim", .03)
        for i in range(n):                                      # blind arched recess with an iron grille and a bulkhead lamp in every third
            c = y0 + st * (i + .5); R = 1.7; zs = 2.9
            arc = [(c + R * math.cos(t), zs + R * math.sin(t)) for t in np.linspace(0, math.pi, 13)]
            out = [(c + (R + .42) * math.cos(t), zs + (R + .42) * math.sin(t)) for t in np.linspace(0, math.pi, 13)]
            for j in range(12):
                (p0, p1), (q0, q1) = (arc[j], arc[j + 1]), (out[j], out[j + 1])
                w.add([(x - .14, *p0), (x - .14, *p1), (x - .14, *q1), (x - .14, *q0), (x, *p0), (x, *p1), (x, *q1), (x, *q0)], [(0, 1, 2, 3), (4, 5, 1, 0), (3, 2, 6, 7)], "NOC_Trim")
            w.add([(x - .03, c - R, -.1), (x - .03, c + R, -.1)] + [(x - .03, *p) for p in arc], [tuple(range(15))[::-1]], "NOC_Black" if i % 3 else "NOC_WinDim")
            for j in range(12):
                yy = c - R + 2 * R * (j + .5) / 12; h = zs + math.sqrt(max(0, R * R - (yy - c) ** 2)); w.box((x - .075, yy - .018, 0), (x - .04, yy + .018, h), "NOC_IronDark", 0)
            for z in (.9, 2.0, 2.9):
                w.box((x - .085, c - R, z), (x - .035, c + R, z + .05), "NOC_IronDark", 0)
        w.box((x - .55, y0, H - 1.3), (x + .3, y1, H - .95), "NOC_Trim", .04); w.box((x - .12, y0, H), (x + .4, y1, H + .16), "NOC_Trim", .03)
    w.add([(BLOCK_W, a, RAILZ - .25), (BLOCK_E, a, RAILZ - .25), (BLOCK_E, b, RAILZ - .25), (BLOCK_W, b, RAILZ - .25)], [(0, 1, 2, 3)], "NOC_Ground")
    w.obj("NOC_Block", col)
    def end(name, y, x0, x1, cx, sg, c):
        """End wall round a portal: plain wall outside the module's headwall, cornice and a dated-looking blank tablet above."""
        q = B(); g = HALF + .72; top = 6.3
        for u0, u1, z0, z1 in ((x0, cx - g, -.2, H), (cx + g, x1, -.2, H), (cx - g, cx + g, top, H)):
            if u1 - u0 > .05:
                q.box((u0, y - (.0 if sg < 0 else .5), z0), (u1, y + (.5 if sg < 0 else .0), z1), "NOC_Granite", .02)
        q.box((x0 - .3, y - .5, H - 1.3), (x1 + .3, y + .5, H - .95), "NOC_Trim", .04); q.box((x0 - .3, y - .3, H), (x1 + .3, y + .3, H + .16), "NOC_Trim", .03)
        q.box((cx - 1.7, y + sg * .12 - .12, H - .85), (cx + 1.7, y + sg * .12 + .12, H - .12), "NOC_Bronze", .03)
        for s in (-1, 1):
            u = cx + s * (g + .25); q.tube([(u, y, 4.3), (u, y + sg * .55, 4.55), (u, y + sg * .7, 4.35)], .03, "NOC_IronDark", 6)
            q.lathe([(.10, 3.86), (.16, 4.2), (.05, 4.4), (0, 4.42)], "NOC_LampAmber", (u, y + sg * .7, 0), 8)
        q.obj(name, c)
    end("NOC_PortalWallOut", a, BLOCK_W, BLOCK_E, plan.EMB, -1, front)
    end("NOC_PortalWallIn", b, -5.6, BLOCK_E, plan.R1, 1, col)


def track_bed(b, y0, y1, open_deck):
    """Two tracks: sleepers, rails, edge walkway and rail."""
    y = y0 + .3
    while y < y1:
        b.box((AX - 3.9, y - .125, RAILZ - .38), (AX + 3.9, y + .125, RAILZ - .16), "NOC_Timber", .01); y += .62
    for t in (-2.05, 2.05):
        for s in (-.7175, .7175):
            x = AX + t + s; b.box((x - .036, y0, RAILZ - .04), (x + .036, y1, RAILZ), "NOC_Rail", .01); b.box((x - .009, y0, RAILZ - .13), (x + .009, y1, RAILZ - .04), "NOC_IronDark", 0); b.box((x - .07, y0, RAILZ - .16), (x + .07, y1, RAILZ - .13), "NOC_IronDark", 0)
    if not open_deck:
        b.box((AX - 4.6, y0, RAILZ - .6), (AX + 4.6, y1, RAILZ - .3), "NOC_Ground", 0)


def rivets(b, pts, axis, r=.021):
    for p in pts:
        b.lathe([(r, 0), (r * .8, r * .5), (0, r * .75)], "NOC_Iron", p, 6, axis)


def trestle(col, y0, y1):
    """Riveted street viaduct. Open sleepers let light through in bars. Returns bent stations and column positions."""
    n = round((y1 - y0) / 12.4); st = (y1 - y0) / n
    d = B(); track_bed(d, 0, st, True)
    top = RAILZ - .38
    for x in (AX - 2.9, AX - 1.2, AX + 1.2, AX + 2.9):          # plate girders with flanges and stiffeners
        d.box((x - .012, 0, top - .95), (x + .012, st, top), "NOC_Iron", 0)
        for z in (top - .03, top - .95):
            d.box((x - .17, 0, z), (x + .17, st, z + .03), "NOC_Iron", .006)
        for i in range(10):
            yy = st * (i + .5) / 10; d.box((x - .12, yy - .012, top - .92), (x + .12, yy + .012, top - .03), "NOC_Iron", 0)
        if abs(x - AX) > 2:
            s = 1 if x > AX else -1
            rivets(d, [(x + s * .10, j * .155 + .07, top - .955 + .0) for j in range(int(st / .155))], "z", .016)
    for i in range(4):                                          # lateral bracing under the deck
        a, c = st * i / 4, st * (i + 1) / 4
        for p, q in (((AX - 2.9, a), (AX + 2.9, c)), ((AX + 2.9, a), (AX - 2.9, c))):
            v = Vector((q[0] - p[0], q[1] - p[1], 0)).normalized().cross(Vector((0, 0, 1))) * .05
            d.add([(p[0] - v.x, p[1] - v.y, top - .9), (p[0] + v.x, p[1] + v.y, top - .9), (q[0] + v.x, q[1] + v.y, top - .9), (q[0] - v.x, q[1] - v.y, top - .9)], [(0, 1, 2, 3), (3, 2, 1, 0)], "NOC_Iron")
    for x in (AX - 4.25, AX + 4.25):                            # walkway grating and hand rail
        s = 1 if x > AX else -1
        for j in range(5):
            d.box((x - .3 + j * .13, 0, RAILZ - .2), (x - .22 + j * .13, st, RAILZ - .16), "NOC_Timber", 0)
        for z in (RAILZ + .45, RAILZ + .9):
            d.tube([(x + s * .32, 0, z), (x + s * .32, st, z)], .021, "NOC_IronDark", 6, False)
        for j in range(5):
            yy = st * (j + .5) / 5; d.box((x + s * .32 - .025, yy - .025, RAILZ - .3), (x + s * .32 + .025, yy + .025, RAILZ + .9), "NOC_IronDark", 0); d.box((min(x + s * .32, AX + s * 2.9), yy - .04, RAILZ - .34), (max(x + s * .32, AX + s * 2.9), yy + .04, RAILZ - .24), "NOC_Iron", 0)
    dm = d.mesh("NOC_DeckBay")
    c = B(); H = top - .95 - 1.05                                # laced built-up column
    for sx in (-1, 1):
        c.box((sx * .20 - .012, -.17, .0), (sx * .20 + .012, .17, H), "NOC_Iron", 0)
        for sy in (-1, 1):
            c.box((sx * .20 - (.0 if sx < 0 else .09), sy * .17 - .012, .0), (sx * .20 + (.09 if sx < 0 else .0), sy * .17 + .012, H), "NOC_Iron", .003)
            rivets(c, [(sx * .155, sy * .182, z) for z in np.arange(.75, H - .3, .16)] if sy < 0 else [], "y", .017)
    z, up = .7, 1
    while z < H - .5:
        for sy in (-1, 1):
            x0, x1 = -.16 * up, .16 * up; w = .03
            c.add([(x0, sy * .185, z - w), (x0, sy * .185, z + w), (x1, sy * .185, z + .3 + w), (x1, sy * .185, z + .3 - w)], [(0, 1, 2, 3), (3, 2, 1, 0)], "NOC_Iron")
        z += .3; up = -up
    c.box((-.36, -.33, 0), (.36, .33, .10), "NOC_Iron", .01); c.box((-.27, -.24, .1), (.27, .24, .62), "NOC_Iron", .015); c.box((-.33, -.28, H - .4), (.33, .28, H), "NOC_Iron", .015)
    c.box((-.45, -.42, -.2), (.45, .42, .16), "NOC_Trim", .03)
    cm = c.mesh("NOC_Column")
    bents, columns = [], []
    slip = lambda x, y: (y < 280 and abs(x - plan.R1) < HALF + .55)
    for i in range(n + 1):
        y = y0 + st * i
        if i < n:
            inst(dm, f"NOC_Deck_{i:02d}", col, (0, y, 0))
        if i in (0, n):
            continue
        L, Md, R = (off(y, q)[0] for q in (KL - .75, -6.03, KR + .75))
        cand = sorted(x for x in (L, Md, R, AX + 4.4, 4.75 if y < 280 else R) if not slip(x, y) and not (KL - .5 < x - plan.x_road(y) < KR + .5 and abs(x - Md) > .1))
        lo = max([x for x in cand if x <= AX - 3.] or [cand[0]]); hi = min([x for x in cand if x >= AX + 3.] or [cand[-1]])
        use = sorted({round(x, 3) for x in cand if lo <= x <= hi} | {round(lo, 3), round(hi, 3)})
        if len(use) > 2 and use[-1] - use[0] < 19.:
            use = [use[0], use[-1]]                             # the roadway is clear where one span will do
        g = B(); zb = top - .95; a, e = use[0] - .7, use[-1] + .7
        g.box((a, -.014, zb - 1.05), (e, .014, zb), "NOC_Iron", 0)
        for z in (zb - .03, zb - 1.05):
            g.box((a, -.23, z), (e, .23, z + .035), "NOC_Iron", .006)
        k = round((e - a) / 1.15)
        for j in range(k + 1):
            x = a + (e - a) * j / k; g.box((x - .014, -.19, zb - 1.03), (x + .014, .19, zb - .02), "NOC_Iron", 0)
        rivets(g, [(x, -.016, z) for x in np.arange(a + .1, e, .17) for z in (zb - .12, zb - .94)], "y", .019)
        g.obj(f"NOC_Bent_{i:02d}", col, (0, y, 0))
        for x in use:
            inst(cm, f"NOC_Column_{i:02d}_{x:.0f}", col, (x, y, 0)); columns.append((x, y))
        bents.append((y, use))
    return bents, st


def arches(col, k):
    """Brick viaduct beside the embankment; lock-up fronts, some lit, close every arch."""
    y0, y1 = 622., P + plan.MOUTH_OUT; n = round((y1 - y0) / 11.9); st = (y1 - y0) / n
    H = RAILZ - .1; pier = 1.9; w = st - pier; R = w / 2
    fronts = []
    for v in range(4):
        b = B(); zs = max(.5, H - 1. - R); R2 = min(R, H - 1.5)
        arc = [(R * math.cos(t), zs + R2 * math.sin(t)) for t in np.linspace(0, math.pi, 21)]
        b.add([(R, .0, 0), (-R, .0, 0)][::-1] + [(x, 0, z) for x, z in arc], [tuple(range(23))], "NOC_Brick")
        top = zs + R2 - .75
        def door(x0, x1, z1, mat):
            b.box((x0 - .14, -.12, 0), (x1 + .14, .02, z1 + .16), "NOC_Trim", .015); b.box((x0, -.15, .02), (x1, -.05, z1), mat, .01)
            for i in range(int((x1 - x0) / .28)):
                b.box((x0 + .28 * i, -.165, .05), (x0 + .28 * i + .02, -.14, z1 - .03), "NOC_IronDark", 0)
        def pane(x0, x1, z0, z1, mat, nx, nz):
            b.box((x0 - .1, -.1, z0 - .1), (x1 + .1, .01, z1 + .1), "NOC_IronDark", .012); b.box((x0, -.112, z0), (x1, -.08, z1), mat, 0)
            for i in range(1, nx):
                x = x0 + (x1 - x0) * i / nx; b.box((x - .02, -.14, z0), (x + .02, -.1, z1), "NOC_IronDark", 0)
            for i in range(1, nz):
                z = z0 + (z1 - z0) * i / nz; b.box((x0, -.14, z - .02), (x1, -.1, z + .02), "NOC_IronDark", 0)
            b.box((x0 - .16, -.24, z0 - .2), (x1 + .16, .02, z0 - .1), "NOC_Trim", .02)
        if v == 0:                                              # workshop still open: tall lit glazing beside a door
            pane(-3.6, .3, 1.0, 3.4, "NOC_WinWarm", 6, 3); door(1.1, 3.4, 2.7, "NOC_Door"); pane(-1.6, 1.6, 4.1, top - .1, "NOC_WinWarm", 5, 1)
        elif v == 1:
            door(-3.2, 1.6, 3.6, "NOC_DoorRed"); pane(2.3, 3.6, 1.2, 2.8, "NOC_WinDim", 2, 3)
        elif v == 2:
            door(-1.2, 0., 2.3, "NOC_Door"); pane(-3.7, -1.9, 1.1, 2.9, "NOC_WinDim", 3, 3); pane(.7, 3.6, 1.1, 2.9, "NOC_WinWarm", 4, 3)
        else:
            door(-3.4, -.3, 3.2, "NOC_Door"); door(.3, 3.4, 3.2, "NOC_Door"); pane(-1.5, 1.5, 4.0, top - .1, "NOC_WinDim", 5, 1)
        b.tube([(-R - .55, -.75, .1), (-R - .55, -.75, H - .3)], .055, "NOC_IronDark", 8); b.tube([(0, -.02, zs + R2 - .35), (0, -.5, zs + R2 - .2), (0, -.62, zs + R2 - .42)], .02, "NOC_IronDark", 6)
        b.lathe([(.02, .2), (.2, .02), (.21, 0)], "NOC_IronDark", (0, -.62, zs + R2 - .62), 12); b.lathe([(.07, -.02), (.06, -.10), (0, -.12)], "NOC_LampAmber" if v != 1 else "NOC_Black", (0, -.62, zs + R2 - .62), 8)
        fronts.append(b.mesh(f"NOC_ArchFront{v}"))
    lamps, face = [], buildings.face(0, 0, -1, 0)
    order = [0, 3, 1, 2, 0, 1, 3, 2, 1, 0, 3, 2, 0, 1, 2, 3]
    for i in range(n):
        y = y0 + st * (i + .5); v = order[i % len(order)]
        k.part("viaduct_bay", (WALL, y, 0), face, lod=0, span=st, height=H, width=10., pier=pier, wall="brick_brown", parapet=.5)
        inst(fronts[v], f"NOC_Arch_{i:02d}", col, (WALL + .95, y, 0), face)
        if v != 1:
            lamps.append((WALL + .3, y, max(.5, H - 1. - R) + min(R, H - 1.5) - .8, v))
    b = B(); x0, x1 = WALL - .35, WALL + 10.35                    # granite abutment where the iron hands over to brick
    b.box((x0, y0 - 1.5, -.2), (x1, y0 + .15, H + .3), "NOC_Granite", .04); b.box((x0 - .15, y0 - 1.65, -.2), (x1 + .15, y0 + .1, 1.0), "NOC_Trim", .05); b.box((x0 - .2, y0 - 1.7, H + .1), (x1 + .2, y0 + .2, H + .5), "NOC_Trim", .05)
    for x in (x0, x1 - 1.6):
        b.box((x - .12, y0 - 1.72, -.2), (x + 1.72, y0 + .1, H + 1.5), "NOC_Granite", .04); b.box((x - .3, y0 - 1.9, H + 1.5), (x + 1.9, y0 + .2, H + 1.8), "NOC_Trim", .06)
        b.lathe([(.02, 4.45), (.17, 4.15), (.12, 3.8), (0, 3.78)], "NOC_LampAmber", (x + .8, y0 - 2.0, 0), 8); b.tube([(x + .8, y0 - 1.7, 4.3), (x + .8, y0 - 2., 4.6), (x + .8, y0 - 2., 4.42)], .025, "NOC_IronDark", 6)
    c = (x0 + x1) / 2; arc = [(c + 2.1 * math.cos(t), 2.7 + 2.1 * math.sin(t)) for t in np.linspace(0, math.pi, 15)]; yy = y0 - 1.52
    b.add([(c - 2.1, yy, 0), (c + 2.1, yy, 0)] + [(q, yy, z) for q, z in arc], [tuple(range(17))], "NOC_Door")
    big = [(c + 2.6 * math.cos(t), 2.7 + 2.6 * math.sin(t)) for t in np.linspace(0, math.pi, 15)]
    b.add([(q, yy - .16, z) for q, z in arc] + [(q, yy - .16, z) for q, z in big] + [(q, yy, z) for q, z in arc] + [(q, yy, z) for q, z in big], [f for i in range(14) for f in ((i, i + 1, 16 + i, 15 + i), (30 + i, 31 + i, i + 1, i), (15 + i, 16 + i, 46 + i, 45 + i))], "NOC_Trim")
    b.box((c - .75, yy - .05, 3.1), (c + .75, yy - .02, 3.9), "NOC_WinDim", 0)
    for i in range(6):
        b.box((c - .78 + .3 * i, yy - .1, 3.05), (c - .75 + .3 * i, yy - .04, 3.95), "NOC_IronDark", 0)
    for u in (-2.0, -.02, 1.94):
        b.box((c + u, yy - .08, .02), (c + u + .07, yy - .02, 2.9), "NOC_IronDark", 0)
    for z in (.5, 2.4):
        b.box((c - 2.0, yy - .1, z), (c + 2.0, yy - .03, z + .09), "NOC_IronDark", .01)
    b.obj("NOC_Abutment", col)
    b = B(); track_bed(b, 0, 12.4, False); me = b.mesh("NOC_BallastBay")
    for i, y in enumerate(np.arange(622., P + plan.MOUTH_IN - 1, 12.4)):
        inst(me, f"NOC_Ballast_{i:02d}", col, (0, y, .02))
    return lamps


# ------------------------------------------------------------------------------------------------ street things
def post(col):
    """Twin-arm cast-iron lamp standing in the central reserve; lamp heads at +/-2.3 m, 8.3 m up."""
    b = B()
    b.lathe([(.26, .1), (.27, .5), (.20, .62), (.15, 1.3), (.17, 1.36), (.10, 1.5), (.075, 4.), (.06, 7.9), (.09, 7.95), (.05, 8.2), (.07, 8.6), (.02, 8.95), (0, 9.)], "NOC_IronDark", seg=16)
    for s in (-1, 1):
        b.tube([(0, 0, 7.4), (s * .5, 0, 8.1), (s * 1.3, 0, 8.55), (s * 2.0, 0, 8.6), (s * 2.3, 0, 8.45)], .035, "NOC_IronDark", 8); b.tube([(0, 0, 7.9), (s * .55, 0, 7.95), (s * 1.1, 0, 8.45)], .018, "NOC_IronDark", 6)
        b.lathe([(.05, .22), (.12, .16), (.30, .03), (.31, 0)], "NOC_IronDark", (s * 2.3, 0, 8.25), 16); b.lathe([(.22, .01), (.21, -.07), (.12, -.14), (0, -.16)], "NOC_LampWarm", (s * 2.3, 0, 8.25), 14)
    me = b.mesh("NOC_Post"); out = []
    for i, y in enumerate([y for y in np.arange(10., P, 40.) if not 240 < y < 590]):
        x, yy = off(y, -6.03); inst(me, f"NOC_Post_{i:02d}", col, (x, yy, .1))
        out += [(x - 2.3, yy, 8.2), (x + 2.3, yy, 8.2)]
    return out


def clutter(col, rnd):
    """Bollards, bins, cabinets, crates by the lock-ups, benches facing the river."""
    b = B(); b.lathe([(.085, 0), (.09, .1), (.065, .16), (.06, .8), (.08, .84), (.08, .92), (.05, .99), (0, 1.0)], "NOC_IronDark", seg=12); bol = b.mesh("NOC_Bollard")
    b = B(); b.lathe([(.24, .06), (.26, .1), (.27, .8), (.29, .82), (.29, .88), (.16, .97), (.15, .98)], "NOC_IronDark", seg=16); bin_ = b.mesh("NOC_Bin")
    b = B(); b.box((-.24, -.45, .05), (.24, .45, 1.25), "NOC_Door", .015); b.box((-.28, -.5, 1.25), (.28, .5, 1.3), "NOC_Door", .015); b.box((-.27, -.48, 0), (.27, .48, .07), "NOC_Trim", .01); cab = b.mesh("NOC_Cabinet")
    b = B()
    for i in range(5):
        b.box((-.3 + .11 * i, -.9, .44), (-.21 + .11 * i, .9, .48), "NOC_Timber", .008)
    for i in range(3):
        b.box((.29, -.9, .56 + .12 * i), (.33, .9, .65 + .12 * i), "NOC_Timber", .008)
    for y in (-.75, .75):
        b.box((-.28, y - .03, 0), (-.22, y + .03, .44), "NOC_IronDark", .01); b.box((.26, y - .03, 0), (.32, y + .03, .92), "NOC_IronDark", .01)
    bench = b.mesh("NOC_Bench")
    b = B()
    for x, y, z, s in ((0, 0, 0, .6), (.65, .1, 0, .55), (.2, .05, .6, .5), (.05, .75, 0, .6)):
        for i in range(4):
            b.box((x - s / 2, y - s / 2, z + .02 + i * s / 4), (x + s / 2, y + s / 2, z + (i + .85) * s / 4), "NOC_Timber", .006)
    crate = b.mesh("NOC_Crates")
    j = 0
    def put(me, x, y, r=0.):
        nonlocal j
        inst(me, f"{me.name}_{j:03d}", col, (x, y, PH), r); j += 1
    for y in np.arange(292., 530., 3.1):
        for s, d in ((1, KR + .55), (-1, KL - .55)):
            if rnd.random() < .7:
                put(bol, *off(y + rnd.uniform(-.05, .05), d))
    for y in np.arange(624., P + 80., 9.):
        q = rnd.random(); x = WALL - .55
        if q < .3: put(crate, x + .1, y, rnd.uniform(0, 6))
        elif q < .5: put(bin_, x, y)
        elif q < .62: put(cab, x + .2, y)
    for y in np.arange(300., 530., 13.):
        put(bin_ if rnd.random() < .6 else cab, ROW - .5, y + rnd.uniform(-3, 3)); put(bin_ if rnd.random() < .5 else cab, LEFT + .5, y + rnd.uniform(-3, 3))
    for y in np.arange(570., P + 280., 26.):
        x, yy = off(y, KL - 5.3); put(bench, x, yy, math.pi - math.atan(plan.slope(y)))


def town(col, rnd):
    """House rows and landmarks from the shared building library."""
    route = [(*off(y, 0.), 0) for y in range(-60, 861, 20)]
    k = buildings.Kit("noc", seed=1902, route=route)
    mix = {"granite_block": 3, "press_building": 2, "rowhouse": 2, "warehouse": 1}
    k.street([(ROW, 344., 0), (ROW, 560., 0)], "right", mix, floors=(4, 7), ground="shop", lit=1.5, use="home")
    k.street([(ROW, 206., 0), (ROW, 306., 0)], "right", {"granite_block": 2, "press_building": 1, "warehouse": 1}, floors=(4, 6), ground="shop", lit=1.5, use="home")
    k.street([(ROW, 560., 0), (ROW, 660., 0)], "right", {"warehouse": 2, "granite_block": 1}, floors=(5, 7), lit=1.5, use="home", lod=1)
    station(col, (ROW + 1, 694.), buildings.face(ROW + 1, 694., -50, 694.))
    k.street([(ROW, 726., 0), (ROW, P, 0)], "right", {"granite_block": 2, "press_building": 2}, floors=(5, 8), lit=1.5, use="home", lod=1)
    k.street([(ROW, 0., 0), (ROW, 204., 0)], "right", {"warehouse": 2, "press_building": 2, "granite_block": 2}, floors=(5, 8), lit=1.5, use="home", lod=1)
    k.street([(LEFT, 292., 0), (LEFT, 548., 0)], "left", mix, floors=(4, 7), ground="shop", lit=1.5, use="home")
    k.add("clock_tower", (13.5, 318., 0), buildings.face(13.5, 318., -4., 240.), lod=0, height=50.)
    k.add("clock_tower", (QT[0], QT[1], .12), buildings.face(QT[0], QT[1], -8., 575.), lod=0, height=36.)
    b = B(); b.box((QT[0] - 7.5, QT[1] - 6., -5.), (QT[0] + 9.5, QT[1] + 14., PH - .02), "NOC_Quay", .1); b.box((QT[0] - 7.8, QT[1] - 6.3, PH - .3), (QT[0] + 8.2, QT[1] + 14.3, PH + .02), "NOC_Trim", .05); b.obj("NOC_Bastion", col)
    courthouse(col, (-62., 306.), buildings.face(-62., 306., -45., 200.))
    for i in range(9):                                          # second and third rows give the skyline its layers
        for x, h in ((44., (7, 11)), (92., (9, 16))):
            y = 40. + i * 90. + rnd.uniform(-20, 20)
            k.add(rnd.choice(("granite_block", "press_building", "deco_tower" if h[1] > 12 and i % 3 == 0 else "granite_block")), (x, y, 0), buildings.face(x, y, 0, y - 60), floors=rnd.randint(*h), lod=2, lit=1.5, use="home")
    for i in range(24):                                         # far bank
        x, y = -352. - rnd.uniform(0, 14), (i + .5) * P / 24
        st = rnd.choice(("warehouse", "granite_block", "press_building", "granite_block")); kw = dict(floors=rnd.randint(4, 9))
        k.add(st, (x, y, -.5), buildings.face(x, y, 0, y), lod=2, width=rnd.uniform(24, 32), lit=1.5, use="home", **kw)
        if i % 3 == 0:
            k.add(rnd.choice(("press_building", "deco_tower", "granite_block")), (x - 60, y + 12, -.5), buildings.face(x, y, 0, y), lod=3 if i % 2 else 2, floors=rnd.randint(12, 22), lit=1.5, use="home")
    k.add("clock_tower", (-350., 96., -.5), buildings.face(-350, 96, 0, 96), lod=2, height=46.)
    return k


def bridge(col):
    """Suspension bridge over the harbour behind the courthouse quarter: stone-footed iron towers, cables strung with lamps."""
    Y0, Z, b = 470., 24., B(); towers = (-128., -300.); xs = (-20., -430.)
    b.box((xs[1], Y0 - 8, Z - 1.6), (xs[0], Y0 + 8, Z), "NOC_IronDark", 0)
    for y in (Y0 - 8, Y0 + 8):
        b.box((xs[1], y - .1, Z), (xs[0], y + .1, Z + 1.1), "NOC_IronDark", 0)
        for t in towers:
            b.box((t - 3.2, y - 2.6, -5), (t + 3.2, y + 2.6, 9.), "NOC_Trim", .1); b.box((t - 1.7, y - 1.2, 9.), (t + 1.7, y + 1.2, 72.), "NOC_Iron", .05); b.box((t - 2.3, y - 1.7, 71.), (t + 2.3, y + 1.7, 73.5), "NOC_Iron", .05)
        c = lambda x: (30. + 42. * ((x + 214.) / 86.) ** 2 if towers[1] <= x <= towers[0] else 72. - (72. - Z) * min(1., ((x - towers[0]) if x > towers[0] else (towers[1] - x)) / 100.) ** .9)
        X = np.arange(xs[1], xs[0] + .1, 6.); b.tube([(x, y, c(x)) for x in X], .28, "NOC_IronDark", 6, False)
        for i, x in enumerate(X):
            if c(x) > Z + 1:
                b.box((x - .05, y - .05, Z), (x + .05, y + .05, c(x)), "NOC_IronDark", 0)
            if i % 2 == 0:
                b.lathe([(.0, -.3), (.32, 0), (0, .3)], "NOC_LampWarm", (x, y, c(x) + .5), 6)
                b.lathe([(.0, -.2), (.2, 0), (0, .2)], "NOC_LampAmber", (x + 6, y - .3, Z + 4.), 5)
    for t in towers:
        for z in (30., 48., 68.):
            b.box((t - .9, Y0 - 8, z), (t + .9, Y0 + 8, z + 2.6), "NOC_Iron", .05)
        for s in (-1, 1):
            for z0, z1 in ((32.6, 48.), (50.6, 68.)):
                b.tube([(t, Y0 - 7 * s, z0), (t, Y0 + 7 * s, z1)], .35, "NOC_Iron", 5)
        b.lathe([(0, -.5), (.5, 0), (0, .5)], "NOC_LampRed", (t, Y0, 75.), 8)
    b.obj("NOC_Bridge", col)


# ------------------------------------------------------------------------------------------------ freight train
def train(col, wagons=9):
    """Shunting engine, box vans, tank cars, flats with crates. Nose at local y = 0, train runs towards +Y. Returns root, length, lamp points."""
    root = bpy.data.objects.new("NOC_Train", None); col.objects.link(root)
    def bogie(b, y):
        for dy in (-.9, .9):
            for s in (-1, 1):
                b.lathe([(.02, -.06), (.44, -.06), (.46, 0), (.42, .06), (.02, .06)], "NOC_IronDark", (s * .72, y + dy, .46), 16, "x")
        for s in (-1, 1):
            b.box((s * .98 - .07, y - 1.35, .34), (s * .98 + .07, y + 1.35, .66), "NOC_IronDark", .02)
    def frame(b, L):
        b.box((-1.35, -L + .4, .92), (1.35, -.4, 1.12), "NOC_IronDark", .02); bogie(b, -2.2); bogie(b, -L + 2.2)
    def van(L=12., mat="NOC_Wagon"):
        b = B(); frame(b, L); b.box((-1.42, -L + .5, 1.12), (1.42, -.5, 3.75), mat, .03)
        for i in range(12):
            y = -.7 - (L - 1.4) * i / 11
            for s in (-1, 1):
                b.box((s * 1.42 - .05, y - .05, 1.12), (s * 1.42 + .05, y + .05, 3.75), mat, .01)
        for s in (-1, 1):
            b.box((s * 1.45 - .05, -L / 2 - 1.2, 1.2), (s * 1.45 + .05, -L / 2 + 1.2, 3.5), "NOC_Door", .02)
        b.grid(8, 1, lambda u, v: (-1.5 + 3 * u, -.45 - (L - .9) * v, 3.72 + .32 * math.sin(math.pi * u)), "NOC_IronDark"); return b.mesh("NOC_VanCar" + mat[-4:]), L
    def tank(L=11.):
        b = B(); frame(b, L); b.lathe([(0, -L + .7), (.7, -L + .75), (1.15, -L + 1.0), (1.22, -L + 1.3), (1.22, -1.3), (1.15, -1.0), (.7, -.75), (0, -.7)], "NOC_WagonGrey", (0, 0, 2.42), 28, "y")
        for y in (-3., -L / 2, -L + 3.):
            b.lathe([(1.235, y - .06), (1.25, y), (1.235, y + .06)], "NOC_IronDark", (0, 0, 2.42), 28, "y")
        b.lathe([(.45, 3.5), (.45, 3.95), (.3, 4.02), (0, 4.02)], "NOC_WagonGrey", (0, -L / 2, 0), 16); return b.mesh("NOC_TankCar"), L
    def flat(L=12.):
        b = B(); frame(b, L); r = random.Random(4)
        for i in range(4):
            y = -1.4 - i * 2.6; b.box((-1.15, y - 2.1, 1.12), (1.15, y, 1.12 + r.uniform(1., 1.9)), "NOC_Timber", .03)
        for y in (-.9, -L + .9):
            b.box((-.05, y - .05, 1.12), (.05, y + .05, 3.1), "NOC_IronDark", 0); b.box((-.16, y - .12, 3.05), (.16, y + .12, 3.25), "NOC_LampWarm", .02)
        return b.mesh("NOC_FlatCar"), L
    e = B(); L = 14.; frame(e, L); e.box((-1.25, -5., 1.1), (1.25, -.6, 2.7), "NOC_WagonGrey", .08); e.box((-1.45, -8., 1.1), (1.45, -5., 3.9), "NOC_WagonGrey", .06); e.box((-1.2, -L + .6, 1.1), (1.2, -8., 2.9), "NOC_WagonGrey", .08); e.box((-1.55, -8.1, 3.88), (1.55, -4.9, 4.0), "NOC_IronDark", .03)
    for s in (-1, 1):
        e.box((s * 1.45 - .03, -7.4, 2.6), (s * 1.45 + .03, -5.6, 3.5), "NOC_WinWarm", 0); e.box((s * .8 - .13, -.62, 1.7), (s * .8 + .13, -.55, 1.95), "NOC_LampCool", .02)
    e.box((-1.1, -5.02, 2.85), (1.1, -4.97, 3.5), "NOC_WinWarm", 0)
    q = B()                                                     # guard lamps on brackets along the near side
    for yy in (-2.2, -9.2):
        q.tube([(-1.3, yy, 3.3), (-1.62, yy, 3.42), (-1.62, yy, 3.3)], .025, "NOC_IronDark", 6); q.lathe([(.02, 3.36), (.13, 3.28), (.13, 3.24)], "NOC_IronDark", (-1.62, yy, 0), 10); q.lathe([(.09, 3.25), (.08, 3.14), (0, 3.10)], "NOC_LampWarm", (-1.62, yy, 0), 10)
    sl = q.mesh("NOC_SideLamps")
    kinds = [van(), tank(), van(12., "NOC_WagonGrey"), flat(), tank(), flat(), van(), flat(), tank()]
    inst(e.mesh("NOC_Engine"), "NOC_Engine", col, parent=root); y, lamps = -L, [(-1.7, -6.5, 3.0)]
    for i, (me, L) in enumerate(kinds[:wagons]):
        inst(me, f"NOC_Wagon_{i}", col, (0, y, 0), parent=root); inst(sl, f"NOC_SideLamps_{i}", col, (0, y, 0), parent=root); lamps.append((-1.75, y - L / 2, 3.2))
        if "Flat" in me.name:
            lamps += [(-.4, y - .9, 3.0)]
        y -= L
    return root, -y, lamps


# ------------------------------------------------------------------------------------------------ landmarks
def _lancet(b, x, y, z, w, h, mat, axis, sg, frame=.35):
    """Pointed window on a wall. axis 'y': wall faces sg*Y at y; axis 'x': wall faces sg*X at x."""
    pts = [(-w / 2, 0), (w / 2, 0), (w / 2, h - w * .9), (w * .27, h - w * .32), (0, h), (-w * .27, h - w * .32), (-w / 2, h - w * .9)]
    big = [(u * (1 + 2 * frame / w), v * (1 + frame * .8 / h) - (.25 if v == 0 else 0)) for u, v in pts]
    P3 = (lambda u, v, o: (x + u, y + sg * o, z + v)) if axis == "y" else (lambda u, v, o: (x + sg * o, y + u, z + v))
    fl = (sg > 0) if axis == "y" else (sg < 0)
    n = len(pts); f = tuple(range(n))
    b.add([P3(u, v, .04) for u, v in pts], [f[::-1] if fl else f], mat)
    b.add([P3(u, v, .30) for u, v in big] + [P3(u, v, .30) for u, v in pts] + [P3(u, v, .03) for u, v in pts] + [P3(u, v, 0) for u, v in big],
          [q for i in range(n) for q in ((i, (i + 1) % n, n + (i + 1) % n, n + i), (n + i, n + (i + 1) % n, 2 * n + (i + 1) % n, 2 * n + i), (3 * n + i, 3 * n + (i + 1) % n, (i + 1) % n, i))], "NOC_Pale")
    for u in ((0,) if w < 2 else (-w / 6, w / 6)):
        a, c = P3(u - .05, 0, .02), P3(u + .05, h - w * .5, .16); b.box(a, c, "NOC_IronDark", 0)


def courthouse(col, at, yaw):
    """Stepped Gothic mass with a tower cleft from the lantern stage up: two spires 92 m high stand either side of the slot."""
    b = B(); r = random.Random(5); lit = lambda p: "NOC_WinWarm" if r.random() < p else "NOC_WinDim" if r.random() < .4 else "NOC_Black"
    def mass(x0, x1, y0, y1, z0, z1, bays, storeys, p, butt=True):
        b.box((x0, y0, z0), (x1, y1, z1), "NOC_Pale", .1); b.box((x0 - .5, y0 - .5, z1 - .9), (x1 + .5, y1 + .5, z1), "NOC_Trim", .08); b.box((x0 - .35, y0 - .35, z0), (x1 + .35, y1 + .35, z0 + 1.4), "NOC_Trim", .08)
        h = (z1 - z0 - 2.6) / storeys
        for axis, u0, u1, faces in (("y", x0, x1, ((y0, -1),)), ("x", y0, y1, ((x0, -1), (x1, 1)))):
            n = max(1, round((u1 - u0) / bays)); w = (u1 - u0) / n
            for wall, sg in faces:
                for i in range(n):
                    for s in range(storeys):
                        u = u0 + w * (i + .5); a = (u, wall) if axis == "y" else (wall, u); _lancet(b, *a, z0 + 1.9 + h * s, w * .42, h * .78, lit(p), axis, sg)
                for i in range(n + 1 if butt else 0):
                    u = u0 + w * i; lo, hi = (u - .45, u + .45)
                    for z, o in ((z0 + (z1 - z0) * .55, 1.5), (z1 + .4, .9)):
                        c = ((lo, min(wall, wall + sg * o), z0), (hi, max(wall, wall + sg * o), z)) if axis == "y" else ((min(wall, wall + sg * o), lo, z0), (max(wall, wall + sg * o), hi, z)); b.box(*c, "NOC_Pale", .06)
                    q = (u, wall + sg * .45) if axis == "y" else (wall + sg * .45, u); b.lathe([(.62, z1 + .4), (.5, z1 + 1.6), (.62, z1 + 1.8), (.05, z1 + 5.2), (0, z1 + 5.3)], "NOC_Pale", (*q, 0), 4, smooth=False)
    mass(-22, 22, 0, 30, 0, 15, 4.4, 2, .45); mass(-15.5, 15.5, 3, 27, 15, 27, 4.4, 1, .35); mass(-9.5, 9.5, 5, 24, 27, 44, 4.75, 2, .3)
    b.add([(-15.5, 3, 27), (15.5, 3, 27), (15.5, 27, 27), (-15.5, 27, 27), (-9.5, 5, 31), (9.5, 5, 31), (9.5, 24, 31), (-9.5, 24, 31)], [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], "NOC_Slate")
    for s in (-1, 1):
        x0, x1 = sorted((s * 1.35, s * 9.0)); mass(x0, x1, 7, 15, 44, 60, 3.8, 2, .5, False)
        cx = (x0 + x1) / 2
        for z0, z1, h in ((60, 66, 3.6),):
            b.box((cx - h, 11 - h, z0), (cx + h, 11 + h, z1), "NOC_Pale", .08)
            for sg in (-1, 1):
                _lancet(b, cx, 11 + sg * h, z0 + .8, 2.4, 4.6, "NOC_WinWarm", "y", sg); _lancet(b, cx + sg * h, 11, z0 + .8, 2.4, 4.6, "NOC_WinWarm", "x", sg)
            for u in (-1, 1):
                for v in (-1, 1):
                    b.lathe([(.7, z1 - 1), (.7, z1 + 1.2), (.85, z1 + 1.5), (.05, z1 + 7.), (0, z1 + 7.1)], "NOC_Pale", (cx + u * h, 11 + v * h, 0), 4, smooth=False)
        b.lathe([(3.5, 66), (3.7, 66.3), (2.75, 72), (1.9, 78.4), (1.05, 84.6), (.12, 91), (.10, 92.6), (0, 92.7)], "NOC_Slate", (cx, 11, 0), 8, smooth=False)
        for z, q in ((72, 2.75), (78.4, 1.9), (84.6, 1.05)):
            b.lathe([(q + .02, z - .15), (q + .22, z), (q + .02, z + .15)], "NOC_Bronze", (cx, 11, 0), 8, smooth=False)
    b.box((-1.4, 9.8, 60.5), (1.4, 12.2, 61.6), "NOC_Iron", .05)
    for i in range(9):
        b.box((-7.5 + .0, -4.5 + .5 * i, 0), (7.5, -4. + .5 * i, .17 * (i + 1)), "NOC_Trim", .02)
    return b.obj("NOC_Courthouse", col, (*at, 0), yaw)


def station(col, at, yaw, W=58., D=26.):
    """Terminal hall behind the arches: dark granite walls, glazed end lunettes and a ribbed bronze barrel roof."""
    b = B(); H = 11.; R = 11.5
    b.box((-W / 2, 0, 0), (W / 2, D, H), "NOC_Granite", .1); b.box((-W / 2 - .5, -.5, H - .9), (W / 2 + .5, D + .5, H), "NOC_Trim", .08)
    arc = lambda q, t: (D / 2 - q * math.cos(t), H + q * .82 * math.sin(t))
    n = 22
    b.grid(60, n, lambda u, v: (-W / 2 + W * u, *arc(R, math.pi * v)), "NOC_Bronze")
    for i in range(21):
        x = -W / 2 + W * i / 20
        for j in range(n):
            (y0, z0), (y1, z1), (y2, z2), (y3, z3) = arc(R, math.pi * j / n), arc(R, math.pi * (j + 1) / n), arc(R + .22, math.pi * (j + 1) / n), arc(R + .22, math.pi * j / n)
            b.add([(x - .12, y0, z0), (x - .12, y1, z1), (x - .12, y2, z2), (x - .12, y3, z3), (x + .12, y0, z0), (x + .12, y1, z1), (x + .12, y2, z2), (x + .12, y3, z3)], [(0, 1, 2, 3), (7, 6, 5, 4), (3, 2, 6, 7)], "NOC_Bronze")
    b.box((-W / 2 + 3, D / 2 - 1.6, H + R * .82 - .2), (W / 2 - 3, D / 2 + 1.6, H + R * .82 + 1.1), "NOC_WinWarm", .05); b.box((-W / 2 + 2.6, D / 2 - 2., H + R * .82 + 1.1), (W / 2 - 2.6, D / 2 + 2., H + R * .82 + 1.4), "NOC_Bronze", .05)
    for x, sg in ((-W / 2, -1), (W / 2, 1)):
        P2 = [arc(R - .1, math.pi * j / n) for j in range(n + 1)]; f = tuple(range(n + 1)); b.add([(x + sg * .02, *p) for p in P2], [f, f[::-1]], "NOC_WinWarm")
        for y in np.linspace(D / 2 - R + 1.6, D / 2 + R - 1.6, 9):
            b.box((x - .15, y - .08, H), (x + .15, y + .08, H + .82 * math.sqrt(max(0, R * R - (y - D / 2) ** 2))), "NOC_IronDark", 0)
        for z in (H + 3, H + 6):
            b.box((x - .15, D / 2 - R, z), (x + .15, D / 2 + R, z + .16), "NOC_IronDark", 0)
    for i in range(9):
        _lancet(b, -W / 2 + W * (i + .5) / 9, 0, 3.2, 3.4, 6.2, "NOC_WinWarm", "y", -1)
    return b.obj("NOC_Station", col, (*at, 0), yaw)


def awnings(k, rnd):
    """Canvas over the shop doors of the street under the line. Returns (x, y, side) of each."""
    out = []
    for x, s, y0 in ((ROW, 1, 349.), (ROW, 1, 291.), (LEFT, -1, 298.)):
        y1 = 556. if y0 == 349. else 304. if y0 == 291. else 545.
        y = y0
        while y < y1:
            if rnd.random() < .8:
                w = rnd.uniform(3.4, 5.); k.part("awning", (x - s * .12, y, 0), buildings.face(x, y, x - s, y), lod=0, w=round(w, 1), d=1.9, z=3.35, drop=.6, stripes=rnd.random() < .4, accent=rnd.choice(((.10, .012, .012), (.02, .06, .04), (.02, .03, .07), (.09, .05, .015))))
                out.append((x, y, s))
            y += rnd.uniform(8., 11.)
    return out
