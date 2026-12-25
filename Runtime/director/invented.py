"""Road maps for the two invented places, in the same form as the real extracts: cache/director/<place>/roads.osm and features.json.  python3 invented.py nocturne elysium"""
import json, math, os, sys
import numpy as np
from osm_prep import OUT, PLACES, proj, net
from pyproj import Transformer


class Map:
    def __init__(s, slug):
        s.slug, s.N, s.W, s.key = slug, [], [], {}; s.F = {"water": [], "coast": [], "rail": [], "points": [], "signals": [], "crossings": [], "parks": [], "beach": []}

    def node(s, x, y, signal=False):
        k = (round(x, 1), round(y, 1))
        if k not in s.key: s.key[k] = len(s.N) + 1; s.N.append([x, y, False])
        i = s.key[k]
        if signal and not s.N[i - 1][2]: s.N[i - 1][2] = True; s.F["signals"].append([round(x, 1), round(y, 1), "traffic_signals"])
        return i

    def way(s, pts, kind, name, lanes=2, oneway=False, speed=50, **t):
        s.W.append(([p if isinstance(p, int) else s.node(*p) for p in pts], dict(highway=kind, name=name, lanes=str(lanes), maxspeed=str(speed), **({"oneway": "yes"} if oneway else {}), **t)))

    def write(s):
        T = Transformer.from_crs(proj(s.slug), 4326, always_xy=True); d = f"{OUT}/{s.slug}"; os.makedirs(d, exist_ok=True)
        with open(f"{d}/roads.osm", "w") as f:
            f.write('<?xml version="1.0" encoding="UTF-8"?>\n<osm version="0.6">\n')
            for i, (x, y, g) in enumerate(s.N, 1):
                lo, la = T.transform(x, y); f.write(f'<node id="{i}" lat="{la:.7f}" lon="{lo:.7f}" version="1">' + ('<tag k="highway" v="traffic_signals"/>' if g else "") + "</node>\n")
            for i, (n, t) in enumerate(s.W, 1): f.write(f'<way id="{i}" version="1">' + "".join(f'<nd ref="{k}"/>' for k in n) + "".join(f'<tag k="{k}" v="{v}"/>' for k, v in dict(t, p992way=str(i)).items()) + "</way>\n")
            f.write("</osm>\n")
        json.dump(s.F, open(f"{d}/features.json", "w")); print(s.slug, len(s.W), "ways", len(s.N), "nodes"); net(s.slug)


def nocturne():
    """An old harbour city: bent grid on two banks of a river, one-way side streets, three bridges, a ring road, a quay."""
    m = Map("nocturne"); r = np.random.default_rng(13); nx, ny = 19, 17; st = np.r_[0, np.cumsum(r.choice([95, 120, 150], nx - 1))]; av = np.r_[0, np.cumsum(r.choice([110, 140, 175], ny - 1))]; st = st - st.mean(); av = av - av.mean()
    warp = lambda x, y: (x + 60 * math.sin(y / 700) + 14 * math.sin(x / 210 + y / 330), y + 45 * math.sin(x / 800) + 12 * math.sin(y / 260 - x / 400))
    main_x, main_y = {0, 4, 9, 14, 18}, {0, 4, 8, 12, 16}; riv = 6; bridges = {4, 9, 14, 0, 18}       # the river runs between rows 6 and 7
    A = ["Lantern", "Gallows", "Raven", "Cinder", "Saint Orban", "Tallow", "Ashgrove", "Mercer's", "Old Tide", "Cathedral", "Vesper", "Wren", "Candle", "Ironmonger", "Harbour", "Quill", "Copper", "Sexton", "Fen"]; B = ["Fog", "Tollhouse", "Bellmaker", "Crown", "Chandler", "Marrow", "South Quay", "North Quay", "Exchange", "Ferryman", "Hollow", "Tanner", "Regent", "Winding", "Abbey", "Slate", "Gate"]
    big = lambda i, j: (i in main_x or i in (6, 12)) and (j in main_y or j in (6, 7))
    P = lambda i, j: (*warp(st[i], av[j]), big(i, j))
    for i in range(nx):
        for j in range(ny - 1):
            if j == riv and i not in bridges: continue
            k = dict(bridge="yes", layer="1") if j == riv else {}; mid = [P(i, j), warp(st[i], (av[j] + av[j + 1]) / 2), P(i, j + 1)]
            if i in main_x: m.way(mid, "primary", A[i] + " Avenue", 4, speed=50, **k)
            else: m.way(mid if i % 2 else mid[::-1], "residential" if i % 3 else "tertiary", A[i] + " Street", 2, True, 40, **k)
    for j in range(ny):
        for i in range(nx - 1):
            mid = [P(i, j), warp((st[i] + st[i + 1]) / 2, av[j]), P(i + 1, j)]
            if j in main_y or j in (6, 7): m.way(mid, "secondary", B[j] + (" Road" if j in main_y else ""), 4 if j in main_y else 2, speed=50)
            else: m.way(mid if j % 2 else mid[::-1], "residential", B[j] + " Lane", 1, True, 30)
    for q, (i, j, dx, dy) in enumerate([(9, 0, 0, -1), (9, 16, 0, 1), (0, 8, -1, 0), (18, 8, 1, 0)]):       # roads out of the city, cut at the edge
        x, y = warp(st[i], av[j]); m.way([m.node(x, y), (x + dx * 260, y + dy * 260), (x + dx * 700, y + dy * 700)], "primary", ["South", "North", "West", "East"][q] + " Tunnel Road", 4, speed=60)
    y0 = (av[riv] + av[riv + 1]) / 2; q = [warp(x, y0 - 28) for x in np.linspace(st[0] - 900, st[-1] + 900, 60)] + [warp(x, y0 + 28) for x in np.linspace(st[-1] + 900, st[0] - 900, 60)]; m.F["water"].append([list(p) for p in q + q[:1]])
    for n, i, j in [("Cathedral of Saint Orban", 9, 10), ("Clock Tower", 9, 7), ("Old Exchange", 4, 8), ("Raven Gate", 14, 14), ("Fishmarket", 12, 6), ("Lantern Park", 3, 12), ("Observatory Hill", 16, 15), ("Opera House", 9, 4)]: m.F["points"].append([*warp(st[i] + 25, av[j] + 25), "tourism=attraction", n])
    e = [warp(st[6] + 40 if k < 9 else st[6] + 40, y) for k, y in enumerate(np.linspace(av[0] - 600, av[-1] + 600, 40))]; m.F["rail"].append({"kind": "light_rail", "name": "Elevated Line", "bridge": True, "layer": "1", "xy": [list(p) for p in e]})
    m.write()


def elysium():
    """A mountain realm above the clouds: a high road round the massif, a pass across it, two spurs that join again."""
    m = Map("elysium"); ring = lambda a, r=1.0: (r * (3300 + 700 * math.sin(2 * a + .4) + 380 * math.sin(3 * a) + 90 * math.sin(11 * a)) * math.cos(a), r * (2700 + 500 * math.sin(3 * a + 1) + 90 * math.sin(9 * a)) * math.sin(a)); n = 360; R = [ring(2 * math.pi * k / n) for k in range(n)]
    parts = [(0, 70, "Skyway"), (70, 150, "Cedar Road"), (150, 235, "Skyway"), (235, 300, "Cloudgate Road"), (300, 360, "Skyway")]
    for a, b, nm in parts: m.way([R[k % n] for k in range(a, b + 1)], "secondary", nm, 2, speed=80)
    def link(a, b, nm, amp, k=90, cls="tertiary"):
        p, q = np.array(R[a]), np.array(R[b]); d = q - p; o = np.array([-d[1], d[0]]) / np.hypot(*d); m.way([R[a]] + [tuple(p + d * t + o * amp * math.sin(math.pi * t) * math.sin(7 * math.pi * t)) for t in np.linspace(0, 1, k)[1:-1]] + [R[b]], cls, nm, 2, speed=60)
    link(70, 235, "Temple Pass", 420); link(150, 300, "Waterfall Road", 330)
    p, q = np.array(R[0]), np.array(R[300]); o = p / np.hypot(*p); m.way([R[0], tuple(p + o * 350), tuple(p + o * 900)], "secondary", "East Gate", 2, speed=80); o = np.array(R[180]) / np.hypot(*R[180]); m.way([R[180], tuple(np.array(R[180]) + o * 350), tuple(np.array(R[180]) + o * 900)], "secondary", "West Gate", 2, speed=80)
    for nm, k, u in [("Hanging Gardens", 30, 1.06), ("The Upward Fall", 110, .93), ("Cedar Terrace", 130, 1.05), ("Cloudgate", 260, 1.06), ("Old Temple", 200, .8), ("Eagle Ledge", 330, 1.06), ("Moon Bridge", 290, 1.05)]: m.F["points"].append([*np.multiply(R[k], u), "tourism=viewpoint", nm])
    m.F["water"].append([[x * .32 - 500, y * .3] for x, y in R[::6]] + [[R[0][0] * .32 - 500, R[0][1] * .3]]); m.write()


HEIGHT = {"nocturne": lambda xy: 9 + 5 * np.sin(xy[:, 0] / 900) * np.cos(xy[:, 1] / 800) + 7 * np.clip(xy[:, 1] / 1200, 0, 1.5), "elysium": lambda xy: 1450 + 160 * np.sin(xy[:, 0] / 1500 + .5) * np.cos(xy[:, 1] / 1300) + 60 * np.sin(xy[:, 0] / 620 - xy[:, 1] / 800)}
if __name__ == "__main__":
    for p in sys.argv[1:]: globals()[p]()
