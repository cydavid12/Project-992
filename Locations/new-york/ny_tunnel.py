"""The river tunnel: two one-way tubes under the bridge anchorage. The car's tube is the shared themed library, so that both clips end in the
section that Dubai and Tokyo also use; the oncoming tube is this place's own and is only ever seen through its mouth."""
import math
import bpy
import numpy as np
import ny_plan as plan
import ny_kit as nk
from ny_kit import B, light, FLAT

LAP, MID, MOUTH, EXIT = plan.LAP, plan.MID, plan.MOUTH, plan.EXIT
CTR = -1.6                                               # line between the two lanes of the car's tube
TIP = .3                                                 # the mouth lies just inside the segment, so the library adds no portal of its own
JOIN = {"departure": 186.0, "arrival": 82.1}             # rear axle at the last / first frame of the clips; main() of ny_plan prints them


def surface(clip):
    """Road segment of the car's tube in lap coordinates: the loop's whole tube, or the half of it that belongs to a clip."""
    import road
    y0, y1, flat = {"loop": (MOUTH, EXIT, None), "departure": (MOUTH, JOIN["departure"] + 14., "after"), "arrival": (JOIN["arrival"] - 14., EXIT, "before")}[clip]
    a, b = y0 - (TIP if clip != "arrival" else 0.), y1 + (TIP if clip != "departure" else 0.)
    ys = np.linspace(a, b, int((b - a) / 6.) + 1)
    if clip == "loop":
        t = dict(id="river", role="internal", s0=TIP, s1=TIP + y1 - y0)
    elif clip == "departure":
        t = dict(id="river", role="link_out", s0=TIP, s1=b - a, to="tokyo")
    else:
        t = dict(id="river", role="link_in", s0=0., s1=y1 - a, **{"from": "dubai"})
    edge = dict(gutter=.3, kerb="barrier", path=.75)
    seg = dict(id="ny-" + clip, location="new-york", traffic_side="right", lanes=[dict(id="I", width=3.2, dir=1, use=.75), dict(id="R1", width=3.2, dir=1, use=.85)], ego_lane="R1",
               control_points=[[CTR, float(y), plan.profile(float(y), flat)] for y in ys], shoulder=0., crown=0., roughness=.4, seed=1912, surface="asphalt_worn", marking_style="us",
               edges=dict(left=edge, right=edge), tunnels=[dict(t, style="themed", handrail=True, cables=True)])
    return road.Surface(road.Segment(seg))


def outline(clip="loop", s=TIP):
    """Clear section of the car's tube at its mouth: [(x, z)] from the left wall foot over the crown to the right."""
    import tunnel_theme as tt
    sf = surface(clip); U, Z, _ = tt.Bore(sf, tt.plan(sf, sf.seg.tunnels[0])).outline(np.array([s])); z0 = float(sf.point(s, 0.)[2])
    P = sorted(((CTR + float(u), float(z)) for u, z in zip(U[0], Z[0])), key=lambda p: math.atan2(-(p[1] - 2.), p[0] - CTR) if p[1] > 2. else (-9. if p[0] < CTR else 9.))
    P = [(x, z0 + (z - Z[0].min())) for x, z in P]
    return P if P[0][0] < P[-1][0] else P[::-1]


def build(clip, col):
    """Library objects at lap coordinates, linked to `col`."""
    import tunnel_build
    sf = surface(clip)
    n0 = set(bpy.data.objects)
    kw = {}
    tunnel_build.build_link(sf, collection=col, continuation=clip != "loop", state="damp", **kw)
    return sf, [o for o in bpy.data.objects if o not in n0]


# ---------------------------------------------------------------------------------------------------- oncoming tube
WL, WR = plan.CUT_L, -6.6
SECL = [(WL, .2), (WL, 3.55), (WL + 1.05, 4.62), (WR - 1.05, 4.62), (WR, 3.55), (WR, .2)]


def second(col, y0, y1, lamps=True, tag=""):
    """Tiled tube of the oncoming traffic, closed by darkness beyond the part that can be seen from the ramp."""
    b = B(); n = len(SECL); ys = np.linspace(y0, y1, int((y1 - y0) / 2.5) + 1).tolist()
    for a, e in zip(ys, ys[1:]):
        for i in range(n - 1):
            p, q = SECL[i], SECL[i + 1]; side = i in (0, n - 2)
            for h0, h1, m in ((0., .38, "NY_Tile"), (.38, .47, "NY_TileBand"), (.47, 1., "NY_Tile")) if side else ((0., 1., "TK_Concrete"),):
                f = lambda t: (p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t)
                u, v = f(h0 if i != n - 2 else 1 - h1), f(h1 if i != n - 2 else 1 - h0)
                b.quad((u[0], a, FLAT(a) + u[1]), (u[0], e, FLAT(e) + u[1]), (v[0], e, FLAT(e) + v[1]), (v[0], a, FLAT(a) + v[1]), m)
        for s, x in ((1, WR), (-1, WL)):
            w = x - s * .7; V = [(q, yy, FLAT(yy) + h) for yy in (a, e) for q, h in ((w, -.1), (w, .2), (x, .2))]
            b.add(V, [(0, 1, 4, 3), (1, 2, 5, 4)] if s < 0 else [(3, 4, 1, 0), (4, 5, 2, 1)], "NY_Kerb")
    for y in np.arange(y0 + 5., y1 - 1., 5.):            # riveted ring joints
        z = FLAT(y)
        for x, d in ((WL, 1), (WR, -1)):
            b.box((min(x, x + d * .07), y - .09, z + .2), (max(x, x + d * .07), y + .09, z + 3.55), "NY_Duct", .01)
        b.box((WL + 1., y - .09, z + 4.52), (WR - 1., y + .09, z + 4.62), "NY_Duct", .01)
    for y in np.arange(y0 + 2.5, y1 - .5, 5.):
        for x in (-8.95, -12.15):
            z = FLAT(y) + 4.5
            b.box((x - .16, y - .75, z), (x + .16, y + .75, z + .12), "TK_Galv", .02); b.box((x - .12, y - .7, z - .012), (x + .12, y + .7, z + .002), "NY_TunnelLamp", 0)
            if lamps and x < -10:
                light("tunnel", ((WL + WR) / 2, y, z - .04), ((WL + WR) / 2, y, z - 3), (1., .97, .88), 170., (3.4, 1.4), 165, False, 120., "tunnel" + tag)
    b.box((WL - .4, y1, FLAT(y1) - 1.), (WR + .3, y1 + .2, FLAT(y1) + 6.), "TK_Black", 0)
    for y in np.arange(y0, y1 - 1, 9.15):
        b.quad((-10.6, y, FLAT(y) + .006), (-10.48, y, FLAT(y) + .006), (-10.48, y + 3., FLAT(y + 3.) + .006), (-10.6, y + 3., FLAT(y + 3.) + .006), "NY_Paint")
    b.obj("NY_TubeB" + tag, col)
    r = B(); xs = np.linspace(WL + .7, WR - .7, 14).tolist(); m = len(xs)
    r.add([(x, y, FLAT(y)) for y in ys for x in xs], [(j * m + i, j * m + i + 1, (j + 1) * m + i + 1, (j + 1) * m + i) for j in range(len(ys) - 1) for i in range(m - 1)], "NY_Asphalt", smooth=True)
    import ny_street
    ny_street.puddles(r.obj("NY_TubeBRoad" + tag, col), r)
