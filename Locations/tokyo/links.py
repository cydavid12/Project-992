"""The two 12 s link tunnels of Tokyo: to Nocturne behind the loop's own mouth, from New York up to the loop's own exit.

The mouth, ramp and first metres of bore are the loop's (rail.py). The themed tunnel of World/tunnel_build.py takes over at CUT,
behind the lip where the two carriageways part. Lap coordinate Y; the car keeps x = 0 on the ego lane centre.
"""
import math
import numpy as np
import lap

JOIN = dict(departure=185., arrival=84.5)              # where Motion's clips end and start (lap.py prints them)
CUT = dict(departure=86., arrival=180.)                # end of the loop's own lining
NOSE = 9.                                              # metres before CUT over which the low partition is a full wall
MOUTH_FRAME = dict(departure=180, arrival=176)          # clip frame at which the rear axle passes the portal (lap.py prints them)
FLAT = dict(departure="after", arrival="before")


def segment(clip):
    """p992.route segment from the lip to the join (departure) or from the join to the lip (arrival)."""
    a, b = sorted((CUT[clip], JOIN[clip])); flat = FLAT[clip]; out = clip == "departure"
    ys = np.linspace(a, b, int(round((b - a) / 7)) + 1)
    g = lambda y: (lap.profile(y + .05, 0, flat) - lap.profile(y - .05, 0, flat)) / .1
    t = dict(id=clip, role="link_out" if out else "link_in", s0=0., s1=float(b - a), to="nocturne" if out else "tokyo", handrail=True, style="themed")
    if not out:
        t["from"] = "newyork"
    return dict(id="tky-link-" + clip, location="tokyo", control_points=[[0., float(y), lap.profile(float(y), 0, flat)] for y in ys], traffic_side="left",
                lanes=[dict(id="E", width=4., dir=1, use=.8)], ego_lane="E", shoulder=dict(left=.6, right=.6), bank=0., crown=0., speed_limit=22.2, roughness=.6,
                entry=dict(tangent=[0, 1, g(a + .1)], bank=0.), exit=dict(tangent=[0, 1, g(b - .1)], bank=0.), surface="asphalt_dark", marking_style="jp", drain_spacing=0, tunnels=[t])


def surface(clip):
    import road
    return road.Surface(road.Segment(segment(clip)))


class Opposing:
    """Where an oncoming car is for a given Y: the street's own lane outside, the separate carriageway behind the wall inside."""

    def __init__(self, clip, surf):
        import tunnel_theme as tt
        t = surf.seg.tunnels[0]
        self.clip, self.y0, self.c = clip, min(CUT[clip], JOIN[clip]), tt.carriageway(surf, t)
        self.bore = tt.Bore(surf, tt.plan(surf, t))

    def inside(self, y):
        return y > CUT[self.clip] if self.clip == "departure" else y < CUT[self.clip]

    def at(self, y):
        """(x, z) or None where nothing can be seen of the car and it moves across."""
        if not self.inside(y):
            return 4.35, lap.profile(y, 0, FLAT[self.clip])
        s = y - self.y0
        if abs(y - CUT[self.clip]) < 7. or not self.c["s0"] + 3 < s < self.c["s1"]:
            return None
        return float(self.c["u"](s)), float(np.ravel(self.bore.dims(np.array([s]))[3])[0]) - .14


def build(clip, col):
    """The themed bore in world space; returns {name: object}. The light outside Nocturne's far mouth stays its default night glow."""
    import tunnel_build
    return tunnel_build.build_link(surface(clip), collection=col, continuation=True)


def lip(clip, col, road_z):
    """Where the bores part: the low partition grows into a tiled wall with a marked nose, the other bore runs on into the dark,
    a drain grating covers the road joint. Built in the coordinates of the entry side; the arrival mirrors it."""
    from kit import B
    b = B(); cut = CUT[clip] if clip == "departure" else 2 * lap.MID - CUT[clip]; a = cut - NOSE
    ys = np.linspace(a, cut, 10)
    top = lambda x: 4.0 + 2.2 * math.sin(math.acos(max(-1., min(1., (1.75 - x) / 4.8))))       # the bore's own vault, rail.section
    x0, x1 = 1.96, 2.54
    for y, e in zip(ys[:-1], ys[1:]):
        for x, m in ((x0, "TK_TunnelTile"), (x1, "TK_TunnelTile")):
            for h0, h1, mm in ((.0, 3.6, m), (3.6, top(x) + .05, "TK_ConcreteDark")):
                V = [(x, y, road_z(y) + h0), (x, e, road_z(e) + h0), (x, e, road_z(e) + h1), (x, y, road_z(y) + h1)]
                b.quad(*(V if x == x1 else V[::-1]), mm)
    n = 10                                                                                      # rounded nose, striped to 1.4 m
    r = (x1 - x0) / 2
    for i in range(n):
        p, q = (math.pi * (1 + k / n) for k in (i, i + 1))
        P, Q = ((x0 + r + r * math.cos(t), a + r * math.sin(t)) for t in (p, q))
        z = road_z(a)
        for j, (h0, h1) in enumerate(((0., .35), (.35, .7), (.7, 1.05), (1.05, 1.4), (1.4, 6.2))):
            b.quad((*P, z + h0), (*Q, z + h0), (*Q, z + h1), (*P, z + h1), "TK_ConcreteDark" if j == 4 else ("TK_Black", "TK_Orange")[j % 2])
    y = cut - .3; z = road_z(y)
    b.quad((x1 - .02, y, z - .4), (6.7, y, z - .4), (6.7, y, z + 6.4), (x1 - .02, y, z + 6.4), "TK_Black")
    # end wall between the wider link bore and this one: seen by whoever comes out of the link
    import rail
    y, z = cut + .02, road_z(cut); S = rail.section(); cx, cz, W, H = 1.75, 3., -4.9, 7.4
    face = lambda *q: b.quad(*[(x, y, z + h) for x, h in q], "TK_ConcreteDark")
    face((S[0][0], -.4), (W, -.4), (W, S[1][1]), (S[1][0], S[1][1]))
    face((5.6, -.4), (x0, -.4), (x0, 5.2), (5.6, 5.2))
    face((5.6, 5.2), (x0, 5.2), (x0, H), (5.6, H))
    for (xa, ha), (xb, hb) in zip(S[1:-2], S[2:-1]):         # from the vault out to the frame
        if xa < x0:
            xb, hb = (xb, hb) if xb <= x0 else (x0, ha + (hb - ha) * (x0 - xa) / (xb - xa))
            u = lambda x: W + (x0 - W) * (x - S[1][0]) / (x0 - S[1][0])
            face((xb, hb), (xa, ha), (u(xa), H), (u(xb), H))
    b.quad((S[1][0], y, z + S[1][1]), (W, y, z + S[1][1]), (W, y, z + H), (W, y, z + H), "TK_ConcreteDark")
    for x, w in ((-3.42, .34), (2.95, .5)):                  # striped marker boards on both returns
        for k in range(8):
            b.box((x - w / 2, y, z + .55 + k * .16), (x + w / 2, y + .03, z + .71 + k * .16), ("TK_Tactile", "TK_Black")[k % 2], 0)
    b.box((2.62, y, z + 2.3), (3.3, y + .12, z + 3.1), "TK_RedPaint", .02); b.box((2.70, y + .12, z + 2.4), (3.22, y + .13, z + 3.0), "TK_White", 0)
    for i in range(44):
        x = -2.9 + i * .11
        b.box((x, cut - .22, road_z(cut - .1) - .02), (x + .07, cut + .06, road_z(cut) + .012), "TK_Galv", 0)
    b.box((-2.95, cut - .27, road_z(cut) - .3), (1.95, cut - .21, road_z(cut - .2) + .008), "TK_Galv", .002)
    return b.obj("TK_LinkLip", col)
