#!/usr/bin/env python3
"""Iceland pack generator: single source of truth for route/location/events/lighting/audio JSON.

World frame: metres, Z up. +Y = east (travel direction at entry), +X = south (sea side), so north = -X.
Alignments are real road design: tangents, clothoid-arc-clothoid bends (G2) and parabolic vertical curves.
Run: python3 generate.py   (validates, then writes the JSON files next to itself)
"""
import json, math, os
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
STEP = 5.0            # control point spacing, m
SCHEMA = 1
V_IN = V_OUT = 22.2          # World/ROAD_API.md link-tunnel join, agreed with norway and swiss-alps
LINK_FLAT = 130.0            # straight, level metres next to a link join (contract minimum 120)
CP_STEP = 25.0               # published control point spacing
LAT, LON = 63.6, -19.4       # south coast; Iceland keeps UTC all year

# ---------------------------------------------------------------- network
# node: x, y, heading (rad, 0=+Y, positive toward +X), z, grade, speed
L_ = -math.pi / 2
NODES = {
    "entry": (0, 0, 0.0, 22.0, 0.0, V_IN),
    "n1": (-60, 1600, 0.0, 15.0, 0.0, 19.0),
    "n2": (60, 3100, 0.0, 13.0, 0.0, 21.0),
    "n3": (250, 6950, 0.0, 16.0, 0.0, 21.0),
    "n4": (-350, 9350, 0.0, 30.0, 0.0, 21.0),
    "n5": (-500, 12100, 0.0, 58.0, 0.01, 19.0),
    "n6": (-4300, 13100, L_, 322.0, 0.01, 18.0),
    "exit": (-5700, 13300, L_, 350.0, 0.0, V_OUT),
}
_P7a, _P7b = (-4900, 11000), (-4300, 9300)
_P8a, _P8b = (-3900, 5500), (-4100, 3000)
def _mid(a, b, t, z, g, v):
    dx, dy = b[0] - a[0], b[1] - a[1]
    return (a[0] + dx * t, a[1] + dy * t, math.atan2(dx, dy), z, g, v)
NODES["n7"] = _mid(_P7a, _P7b, .5, 292.0, -0.01, 21.0)
NODES["n8"] = _mid(_P8a, _P8b, .7, 214.0, -0.01, 20.0)

# id: from, to, district, name, interior PIs (x,y,R), interior vertical points (fraction,z), limit m/s
SEGS = {
    "a1-columns": ("entry", "n1", "A", "Basalt column cut", [(0, 420, 320), (150, 760, 300), (-60, 1180, 320)], [(.55, 24)], 22.2),
    "a2-truss": ("n1", "n2", "A", "Braided river truss bridge", [(-60, 2430, 420), (60, 2780, 420)], [], 22.2),
    "b1-shore": ("n2", "n3", "B", "Black shoreline", [(60, 3480, 330), (620, 4040, 330), (700, 4700, 600), (560, 5300, 450), (690, 5900, 330), (250, 6500, 300)], [(.27, 8.5), (.55, 11), (.75, 8.5)], 22.2),
    "b2-farm": ("n3", "n4", "B", "Mossy lava and stone-walled farm", [(250, 7280, 280), (-150, 7720, 260), (50, 8350, 260), (-350, 8900, 260)], [(.4, 27), (.7, 24)], 22.2),
    "b3-moss": ("n2", "n4", "B", "Upper moss road", [(60, 3430, 320), (-620, 4100, 380), (-760, 5200, 500), (-400, 6000, 420), (-800, 7000, 420), (-640, 8000, 600), (-350, 8900, 400)], [(.25, 34), (.5, 41), (.75, 36)], 22.2),
    "c1-falls": ("n4", "n5", "C", "Waterfall in profile", [(-350, 9680, 300), (-900, 10250, 320), (-900, 11150, 340), (-500, 11720, 300)], [(.35, 42), (.6, 45)], 22.2),
    "c2-sandur": ("n4", "n5", "C", "Glacial plain", [(-350, 9680, 300), (100, 10250, 320), (100, 11250, 300), (-500, 11720, 260)], [(.4, 27), (.65, 32)], 22.2),
    "c3-climb": ("n5", "n6", "C", "Climb to the snow-lined pass", [(-500, 12480, 240), (-1300, 12900, 260), (-1500, 13650, 220), (-2300, 13900, 170), (-2700, 13300, 170), (-3500, 13100, 260)], [(.12, 80), (.5, 192), (.9, 315)], 19.4),
    "c4-pass-exit": ("n6", "exit", "C", "Pass and outgoing bore", [(-4720, 13100, 260), (-5080, 13300, 260)], [(.5, 338)], 22.2),
    "r1-icefront": ("n6", "n7", "C", "Ice-front plateau", [(-4720, 13100, 170), (-5060, 12400, 260), _P7a + (420,)], [(.35, 322), (.7, 302)], 22.2),
    "r2-steam": ("n7", "n8", "B", "Geothermal plateau", [_P7b + (420,), (-4500, 7500, 600), _P8a + (500,)], [(.35, 262), (.7, 236)], 22.2),
    "r3-descent": ("n8", "n1", "A", "Old lava descent", [_P8b + (420,), (-3400, 900, 260), (-2200, 300, 260), (-700, 560, 300), (-60, 1220, 260)], [(.2, 188), (.45, 122), (.75, 38)], 20.8),
}
EXIT_SEG, ENTRY_SEG, FALLBACK = "c4-pass-exit", "a1-columns", "b3-moss"
BORE_IN = 300.0    # entry join -> portal
BORE_OUT = 340.0   # portal -> exit join
WIND_TO_AZ = 55.0  # prevailing SW wind: air moves toward this compass azimuth

def az_vec(az_deg):
    """Compass azimuth -> world XY unit vector (north=-X, east=+Y)."""
    a = math.radians(az_deg)
    return np.array([-math.cos(a), math.sin(a)])

# ---------------------------------------------------------------- alignment maths
def _spiral_xy(l, R, Ls):
    """Position on a clothoid at arc length l (curvature l/(R Ls)); returns along, across."""
    n = 400
    u = (np.arange(n) + .5) / n * l
    th = u * u / (2 * R * Ls)
    return float(np.cos(th).sum() * l / n), float(np.sin(th).sum() * l / n)

def horizontal(p0, pis, p1):
    """Curvature profile [(s0, s1, k0, k1)] and total length for a filleted polyline."""
    P = [np.array(p[:2], float) for p in [p0, *pis, p1]]
    d = [P[i + 1] - P[i] for i in range(len(P) - 1)]
    ln = [float(np.hypot(*v)) for v in d]
    hd = [math.atan2(v[0], v[1]) for v in d]
    for h, n in ((hd[0], p0), (hd[-1], p1)):
        assert abs(math.sin((h - n[2]) / 2)) < 1e-6, ("node tangent mismatch", h, n)
    out, s, prevT = [], 0.0, 0.0
    for i, pi in enumerate(pis):
        R = float(pi[2]); da = (hd[i + 1] - hd[i] + math.pi) % (2 * math.pi) - math.pi
        a = abs(da); Ls = min(70.0, .8 * R * a)
        phi = Ls / (2 * R)
        X, Y = _spiral_xy(Ls, R, Ls)
        k = X - R * math.sin(phi); p = Y - R * (1 - math.cos(phi))
        T = (R + p) * math.tan(a / 2) + k
        tang = ln[i] - prevT - T
        if tang < (60 if i == 0 else 0):
            raise ValueError(f"tangent {i} too short ({tang:.1f} m) before PI {pi}")
        out.append((s, s + tang, 0, 0)); s += tang
        kk = math.copysign(1 / R, da); La = R * (a - 2 * phi)
        for L, k0, k1 in ((Ls, 0, kk), (La, kk, kk), (Ls, kk, 0)):
            out.append((s, s + L, k0, k1)); s += L
        prevT = T
    tang = ln[-1] - prevT
    if tang < 60:
        raise ValueError(f"final tangent only {tang:.1f} m")
    out.append((s, s + tang, 0, 0))
    return out, s + tang

def vertical(z0, g0, z1, g1, S, mids, lead0=105.0, lead1=105.0):
    """Parabolic vertical alignment. First and last 60 m hold the node grades exactly."""
    V = [(0, z0), (lead0, z0 + g0 * lead0)] + [(f * S, z) for f, z in mids] + [(S - lead1, z1 - g1 * lead1), (S, z1)]
    g = [(V[i + 1][1] - V[i][1]) / (V[i + 1][0] - V[i][0]) for i in range(len(V) - 1)]
    curves = []
    for i in range(1, len(V) - 1):
        A = g[i] - g[i - 1]
        if i in (1, len(V) - 2): L = 90.0
        else: L = max(90.0, min(4500 * abs(A), .9 * min(V[i][0] - V[i - 1][0], V[i + 1][0] - V[i][0])))
        curves.append((V[i][0], L, A))
    def f(s):
        z = z0 + g0 * s; gr = np.full_like(s, g0)
        for c, L, A in curves:
            t = np.clip(s - (c - L / 2), 0, L); over = np.clip(s - (c + L / 2), 0, None)
            z = z + A * t * t / (2 * L) + A * over; gr = gr + A * t / L
        return z, gr
    return f

def alignment(sid, step=STEP):
    a, b, _, _, pis, mids, lim = SEGS[sid]
    n0, n1 = NODES[a], NODES[b]
    prof, S = horizontal(n0, pis, n1)
    n = int(math.ceil(S / step)); s = np.linspace(0, S, n + 1)
    sub = 20
    fine = np.linspace(0, S, n * sub + 1)
    bp = np.array([q for e in prof for q in (e[0], e[1])]); bk = np.array([q for e in prof for q in (e[2], e[3])], float)
    k = np.interp(fine, bp, bk)
    ds = S / (n * sub)
    h = n0[2] + np.concatenate([[0], np.cumsum((k[1:] + k[:-1]) / 2) * ds])
    hm = (h[1:] + h[:-1]) / 2
    x = n0[0] + np.concatenate([[0], np.cumsum(np.sin(hm)) * ds])
    y = n0[1] + np.concatenate([[0], np.cumsum(np.cos(hm)) * ds])
    # numerical closure residue (centimetres over kilometres) is spread linearly
    err = np.array([n1[0] - x[-1], n1[1] - y[-1]])
    assert np.hypot(*err) < .3, (sid, err)
    x += err[0] * fine / S; y += err[1] * fine / S
    z, g = vertical(n0[3], n0[4], n1[3], n1[4], S, mids, LINK_FLAT + 45 if sid == ENTRY_SEG else 105.0, LINK_FLAT + 45 if sid == EXIT_SEG else 105.0)(s)
    k, h = k[::sub], h[::sub]
    # speed: limit, lateral comfort 2.2 m/s^2, longitudinal 0.9 m/s^2, node speeds
    v = np.minimum(lim, np.sqrt(2.2 / np.maximum(np.abs(k), 1e-6)))
    if sid == "a2-truss":
        br = LANDMARKS["truss_bridge"]["s"]; v[(s > br[0] - 20) & (s < br[1] + 10)] = 13.9
    if sid == ENTRY_SEG: v[s < BORE_IN] = V_IN
    if sid == EXIT_SEG: v[s > S - BORE_OUT] = V_OUT
    v[0], v[-1] = n0[5], n1[5]
    dst = S / n
    for i in range(1, n + 1): v[i] = min(v[i], math.sqrt(v[i - 1] ** 2 + 2 * .9 * dst))
    for i in range(n - 1, -1, -1): v[i] = min(v[i], math.sqrt(v[i + 1] ** 2 + 2 * .9 * dst))
    # superelevation follows curvature through the clothoid; positive = right edge lower
    bank = np.clip(k * v ** 2 / 9.81 * .28, -.06, .06)
    t = np.concatenate([[0], np.cumsum(2 * dst / (v[1:] + v[:-1]))])
    return dict(s=s, x=x[::sub], y=y[::sub], z=z, h=h, k=k, g=g, bank=bank, v=v, t=t, S=S,
                min_radius=min([p[2] for p in pis]), elements=prof)

_cache = {}
def seg(sid):
    if sid not in _cache: _cache[sid] = alignment(sid)
    return _cache[sid]

def at(sid, s):
    a = seg(sid)
    return {q: float(np.interp(s, a["s"], a[q])) for q in ("x", "y", "z", "h", "k", "g", "bank", "v", "t")}

def nearest(sid, x, y):
    a = seg(sid); i = int(np.argmin((a["x"] - x) ** 2 + (a["y"] - y) ** 2))
    return float(a["s"][i]), float(math.hypot(a["x"][i] - x, a["y"][i] - y))

def successors(sid):
    return [] if sid == EXIT_SEG else [q for q in SEGS if SEGS[q][0] == SEGS[sid][1]]

def time_to_exit():
    """Shortest drive time from the start of each segment to the exit join."""
    T = {q: math.inf for q in SEGS}; T[EXIT_SEG] = float(seg(EXIT_SEG)["t"][-1])
    for _ in SEGS:
        for q in SEGS:
            for n in successors(q): T[q] = min(T[q], float(seg(q)["t"][-1]) + T[n])
    return T

# ---------------------------------------------------------------- places
LANDMARKS = {
    "columns": dict(segment="a1-columns", s=[330, 960], note="cut walls 6-17 m high on both sides, column width 0.45-0.95 m"),
    "truss_bridge": dict(segment="a2-truss", s=[290, 482], spans=4, span_m=48.0, clear_width_m=7.4, clear_height_m=5.1, deck_width_m=7.0),
    "waterfall": dict(xyz=[-1085, 10700, 98.0], height_m=52.0, width_m=14.0, faces="+X"),
    "farm": dict(xyz=[-215, 8330, 27.0], lights=5),
    "steam_field": dict(xyz=[-4760, 7300, 252.0], vents=9),
    "steam_moss": dict(xyz=[-1010, 6250, 48.0], vents=4),
    "glacier_tongue": dict(xyz=[-7500, 16000, 420.0], width_m=1700.0, note="outlet tongue terminus"),
    "ice_cap": dict(centre=[-15000, 14000], semi_axes=[6000, 9000], summit_m=1480.0),
    "fissure": dict(xyz=[-9000, 30000, 780.0], length_m=1400.0),
    "sea_stacks": dict(xyz=[1010, 5150, 0.0], count=5),
}
COAST = [(-3000, 700), (0, 620), (1900, 900), (3100, 760), (3900, 735), (4700, 790), (5300, 655), (5900, 785), (6500, 800), (7500, 900), (9500, 1050), (12000, 1250), (20000, 1500)]  # (y, shoreline x)
SCARP = [(-3000, -1700), (3000, -1650), (6000, -1450), (8500, -1300), (10000, -1130), (10700, -1085), (11400, -1090), (12200, -1300), (20000, -1500)]  # (y, cliff x)
RIVER = [(-7600, 7300), (-5400, 5000), (-3980, 4250), (-2200, 2950), (-900, 2160), (-60, 1986), (900, 1900)]
STREAM = [(-1085, 10700), (-900, 10720), (100, 10800), (1150, 10900)]
def coast_x(y): return np.interp(y, *zip(*COAST))
def scarp_x(y): return np.interp(y, *zip(*SCARP))

# ---------------------------------------------------------------- output tables
def rnd(a, n=3): return [round(float(q), n) for q in a]

def lane_keys(sid):
    """Oncoming and ego lane widths as [[s, w], ...] (ROAD_API). The oncoming lane has its own tube at link bores."""
    S = seg(sid)["S"]; L = R = [[0, 3.5], [round(S, 1), 3.5]]
    if sid == ENTRY_SEG: L = [[0, 0], [BORE_IN + 10, 0], [BORE_IN + 130, 3.5], [round(S, 1), 3.5]]
    if sid == EXIT_SEG: L = [[0, 3.5], [round(S - BORE_OUT - 135, 1), 3.5], [round(S - BORE_OUT - 15, 1), 0], [round(S, 1), 0]]
    if sid == "a2-truss":
        a, b = LANDMARKS["truss_bridge"]["s"]
        L = R = [[0, 3.5], [a - 70, 3.5], [a - 15, 3.2], [b + 15, 3.2], [b + 70, 3.5], [round(S, 1), 3.5]]
    return L, R

def ego_u(sid, s):
    """Ego lane centre: half the oncoming width right of the control line."""
    L, _ = lane_keys(sid); return float(np.interp(s, [q[0] for q in L], [q[1] for q in L])) / 2

def pose(sid, end):
    a = seg(sid); i = -1 if end else 0
    h, z, g = float(a["h"][i]), float(a["z"][i]), float(a["g"][i])
    f = np.array([math.sin(h), math.cos(h)]); r = np.array([math.cos(h), -math.sin(h)])
    c = np.array([a["x"][i], a["y"][i]]); ego = c + r * ego_u(sid, a["s"][i]); cam = ego - f * 7.4
    return dict(node=SEGS[sid][1 if end else 0], lane="R1", direction="forward", position=rnd([*c, z], 4), ego_position=rnd([*ego, z], 4), yaw_rad=round(-h, 6),
        tangent=rnd([f[0], f[1], g], 7), curvature_1pm=round(-float(a["k"][i]), 6), grade=round(g, 5), bank=0.0, speed_mps=round(float(a["v"][i]), 3),
        camera=dict(mode="rear_chase", position=rnd([*cam, z - g * 7.4 + 1.75], 3), look_at=rnd([*(ego + f * 6), z + g * 6 + .95], 3), focal_length_mm=50, sensor_width_mm=36, note="nominal; Motion owns the final rig"))

def structures(sid):
    """tunnels and bridges in ROAD_API form."""
    S = seg(sid)["S"]
    if sid == ENTRY_SEG: return dict(tunnels=[{"id": "ice-in", "role": "link_in", "s0": 0, "s1": BORE_IN, "from": "norway", "to": "iceland", "portal": "headwall", "day_boost": 2}])
    if sid == EXIT_SEG: return dict(tunnels=[{"id": "ice-out", "role": "link_out", "s0": round(S - BORE_OUT, 2), "s1": round(S, 2), "from": "iceland", "to": "swiss-alps", "portal": "headwall", "day_boost": 2}])
    def beam(s, half, ground, **k): return dict(bridges=[dict(type="beam", s0=round(s - half, 1), s1=round(s + half, 1), ground=ground, **k)])
    if sid == "a2-truss": a, b = LANDMARKS["truss_bridge"]["s"]; return beam((a + b) / 2, (b - a) / 2, 8.0, pier_spacing=48.0, id="ice-truss", note="recipe.py adds the original steel truss outside the deck")
    if sid == "r2-steam":
        s, d = nearest(sid, -3980, 4250); assert d < 60, d
        return beam(s, 24, 205.0, pier_spacing=24.0, id="ice-gorge")
    if sid in ("c1-falls", "c2-sandur"):
        x, y = (-900, 10720) if sid == "c1-falls" else (100, 10800)
        s, _ = nearest(sid, x, y); return beam(s, 8, round(at(sid, s)["z"] - 3.4, 2), id="ice-stream")
    return {}

def seams(sid):
    out = []
    for b in structures(sid).get("bridges", []):
        n = max(1, round((b["s1"] - b["s0"]) / b.get("pier_spacing", 1e9)))
        out += [round(b["s0"] + (b["s1"] - b["s0"]) * i / n, 1) for i in range(n + 1)]
    return out

def edges(sid):
    side = dict(gutter=0.0, kerb="none", path=0.0, verge=1.4, verge_slope=-.08); return dict(left=side, right=dict(side))

def barriers(sid):
    if sid == "b1-shore":   # sea side, where the shoreline comes within 130 m of the road
        q = seg(sid); m = np.nonzero(coast_x(q["y"]) - q["x"] < 130)[0]
        cuts = np.split(m, np.nonzero(np.diff(m) > 1)[0] + 1)
        return [dict(type="wbeam", side="right", s0=round(float(q["s"][c[0]]), 1), s1=round(float(q["s"][c[-1]]), 1)) for c in cuts if len(c) > 12]
    if sid == "c3-climb":   # outer edges of the climb bends
        q = seg(sid); out = []
        for e in q["elements"]:
            if e[2] and e[2] == e[3]: out.append(dict(type="wbeam", side="left" if e[2] > 0 else "right", s0=round(e[0] - 60, 1), s1=round(e[1] + 60, 1)))
        return out
    return []

def control_points(sid):
    q = seg(sid); n = int(round(q["S"] / CP_STEP)); s = np.linspace(0, q["S"], n + 1)
    a = alignment(sid, q["S"] / (n * 10))     # stations land exactly on the published points
    return np.c_[a["x"][::10], a["y"][::10], a["z"][::10]]

def route_json():
    out = []
    for sid, (a, b, dist, name, pis, _, lim) in SEGS.items():
        q = seg(sid); L, R = lane_keys(sid)
        snow = sid in ("c3-climb", "c4-pass-exit", "r1-icefront")
        out.append(dict(id=sid, name=name, district=dist, from_node=a, to_node=b, length_m=round(q["S"], 3), nominal_duration_s=round(float(q["t"][-1]), 2),
            traffic_side="right", lanes=[dict(id="L1", width=L, dir=-1, use=.7), dict(id="R1", width=R, dir=1, use=.7)], ego_lane="R1",
            shoulder=[[0, .75], [220, .75], [275, .3], [497, .3], [552, .75]] if sid == "a2-truss" else .75, bank="auto", speed_limit=lim,
            min_radius_m=q["min_radius"], max_abs_grade=round(float(np.abs(q["g"]).max()), 4),
            surface="asphalt_coarse", marking_style="is", edges=edges(sid), barriers=barriers(sid), posts=dict(type="snow_pole" if snow else "eu", spacing=25 if snow else 50),
            **structures(sid), entry=pose(sid, False), exit=pose(sid, True), allowed_successors=successors(sid),
            profile=dict(spacing="uniform", s=rnd(q["s"][::4], 2), yaw_rad=rnd(-q["h"][::4], 5), curvature_1pm=rnd(-q["k"][::4], 6), grade=rnd(q["g"][::4], 5), target_speed_mps=rnd(q["v"][::4], 2), time_s=rnd(q["t"][::4], 2)),
            control_points=[rnd(p, 4) for p in control_points(sid)]))
    e = NODES["exit"]; join = dict(origin="road control line, ego u=0", lane_width_m=4.0, shoulder_m=.75, straight_level_m=LINK_FLAT, dark_m=40, grade=0.0, bank=0.0, speed_mps=22.2, precipitation=0, surface_wetness=.2)
    return dict(schema=SCHEMA, location="iceland", units="m", traffic_side="right",
        frame="World XYZ metres, Z up. +Y = east, +X = south, so sky north_deg = 90. Signs follow World/ROAD_API.md: yaw and curvature positive to the left, bank positive = right side lower.", north_deg=90,
        nodes={n: dict(position=rnd(v[:2] + (v[3],), 4), yaw_rad=round(-v[2], 6), grade=v[4], speed_mps=v[5]) for n, v in NODES.items()},
        joins=dict(incoming=dict(from_location="norway", node="entry", local_equals_world_minus=[0, 0, NODES["entry"][3]], **join),
            outgoing=dict(to_location="swiss-alps", node="exit", world_to_next_local=dict(rotate_z_rad=round(e[2], 6), about=[e[0], e[1], e[3]], note="p_local = Rz(rotate_z_rad) * (p_world - about), counter-clockwise from above; exit direction maps to local +Y"), **join)),
        segments=out)

def sun_elevation(doy, hour):
    """Solar elevation and compass azimuth (deg), NOAA low-precision equations; hour is UTC."""
    g = 2 * math.pi / 365 * (doy - 1 + (hour - 12) / 24)
    eq = 229.18 * (7.5e-5 + .001868 * math.cos(g) - .032077 * math.sin(g) - .014615 * math.cos(2 * g) - .040849 * math.sin(2 * g))
    d = .006918 - .399912 * math.cos(g) + .070257 * math.sin(g) - .006758 * math.cos(2 * g) + .000907 * math.sin(2 * g) - .002697 * math.cos(3 * g) + .00148 * math.sin(3 * g)
    ha = math.radians((hour * 60 + eq + 4 * LON) / 4 - 180); la = math.radians(LAT)
    el = math.asin(math.sin(la) * math.sin(d) + math.cos(la) * math.cos(d) * math.cos(ha))
    az = math.atan2(-math.cos(d) * math.sin(ha), math.sin(d) * math.cos(la) - math.cos(d) * math.sin(la) * math.cos(ha))
    return math.degrees(el), math.degrees(az) % 360

def band(el):
    return "day" if el > 6 else "low_sun" if el > -.8 else "civil_twilight" if el > -6 else "deep_twilight" if el > -14 else "night"

SEASONS = {
    "winter": dict(months=[12, 1, 2], air_c=[-6, 3], snow_cover={"lowland": .45, "pass": .95}, moss="straw-grey under rime", river="low, shelf ice"),
    "spring": dict(months=[3, 4, 5], air_c=[-1, 7], snow_cover={"lowland": .08, "pass": .75}, moss="dull olive", river="rising melt"),
    "summer": dict(months=[6, 7, 8], air_c=[6, 13], snow_cover={"lowland": 0.0, "pass": .22}, moss="saturated yellow-green", river="high, grey glacial silt"),
    "autumn": dict(months=[9, 10, 11], air_c=[-1, 8], snow_cover={"lowland": .05, "pass": .45}, moss="green with rust-red heath", river="moderate"),
}
WEATHER = {
    "broken_cloud": dict(weight=35, visibility_m=[25000, 45000], wind_mps=[5, 11], precipitation="none", cloud_base_m=[1300, 1900], wetness=[0, .25], glacier_visible=True),
    "mist": dict(weight=30, visibility_m=[1200, 26000], wind_mps=[2, 5], precipitation="none", cloud_base_m=[250, 700], wetness=[.15, .45], glacier_visible="opens",
        ground_fog=dict(top_m=[14, 60], opens_over_s=420, note="fog top falls and visibility rises smoothly along the curve; hold fully open for at least 90 s"),
        opening_curve_s_visibility_m=[[0, 1200], [120, 2600], [240, 7000], [340, 16000], [420, 26000]]),
    "wind_rain": dict(weight=25, visibility_m=[3000, 9000], wind_mps=[11, 19], precipitation="rain", cloud_base_m=[250, 600], wetness=[.6, 1], glacier_visible=False),
    "snow_showers": dict(weight=10, visibility_m=[800, 6000], wind_mps=[7, 14], precipitation="snow", cloud_base_m=[300, 800], wetness=[.2, .7], glacier_visible="between showers",
        warm_substitution="If road-level air is above 2 C, fall as rain below the snow line (z = 60 + 110*(T-2) m) and as snow only above it."),
}
WIND = dict(prevailing_to_azimuth_deg=WIND_TO_AZ, direction_spread_deg=22, world_vector_to=rnd([*az_vec(WIND_TO_AZ), 0], 6),
    rule="One wind vector from the weather frame drives steam, spray plume, mist drift, precipitation slant, grass and bird air-mass drift. No consumer may carry its own direction.",
    height_profile="u(z)=u10*(z/10)^0.14, z>=1 m", gust=dict(amplitude=.35, period_s=[7, 19]))

BIRD_START_Y = 4930.0
def bird_track(speed=7.5, to_az=WIND_TO_AZ, dt=.5, dur=9.0):
    """Shore flock follows the coast eastward, crabbed into the wind: ground velocity = air velocity + wind."""
    U = speed * az_vec(to_az); va = 13.0
    y = BIRD_START_Y; x = float(coast_x(y)) + 26; key = []
    for t in np.arange(0, dur + 1e-6, dt):
        tang = np.array([float(coast_x(y + 30) - coast_x(y - 30)), 60.0]); tang /= np.hypot(*tang)
        n = np.array([tang[1], -tang[0]]); wn = float(U @ n)
        air = tang * math.sqrt(max(1.0, va * va - wn * wn)) - n * wn; gv = air + U
        key.append(dict(t=round(float(t), 3), position=rnd([x, y, 15 + 1.8 * math.sin(t * .7)], 2), ground_velocity=rnd(gv, 3), air_velocity=rnd(air, 3), body_heading_rad=round(math.atan2(air[0], air[1]), 4)))
        x += gv[0] * dt; y += gv[1] * dt
    return dict(airspeed_mps=va, wind_mps=rnd(U, 3), wing_beat_hz=3.1, keys=key, recompute="generate.bird_track(speed, azimuth) re-solves the keys from the live wind; these are for the 7.5 m/s prevailing case.")

def bearing(sid, s, target):
    p = at(sid, s); dx, dy = target[0] - p["x"], target[1] - p["y"]
    off = (math.atan2(dx, dy) - p["h"] + math.pi) % (2 * math.pi) - math.pi
    return round(math.degrees(off), 1), round(math.hypot(dx, dy))

def view_windows(sid, target, lo, hi, run, step=60):
    """Stations from which the target stays lo..hi degrees off axis (either side) for the next `run` metres."""
    out = []; S = seg(sid)["S"]
    for s in np.arange(80, S - run - 80, step):
        b = [bearing(sid, s + q, target)[0] for q in np.arange(0, run + 1, 60)]
        if all(lo <= abs(q) <= hi for q in b) and (min(b) > 0 or max(b) < 0): out.append(float(s))
    return out

def events_json():
    F = LANDMARKS["waterfall"]["xyz"]; fiss = LANDMARKS["fissure"]; G = LANDMARKS["glacier_tongue"]["xyz"]
    s_f, d_f = nearest("c1-falls", F[0], F[1])
    s_b, _ = nearest("b1-shore", 690, 4860)
    fa = [dict(segment=q, s=s, bearing_off_axis_deg=bearing(q, s, fiss["xyz"])[0], distance_m=bearing(q, s, fiss["xyz"])[1])
          for q in ("a2-truss", "b1-shore", "b2-farm", "b3-moss") for s in view_windows(q, fiss["xyz"], 4, 18, 300)]
    ga = {q: view_windows(q, G, 0, 17, 240) for q in SEGS if q not in (ENTRY_SEG, EXIT_SEG)}
    return dict(schema_version=SCHEMA, location="iceland",
        policy=dict(ordinary_interval_s=[60, 180], rare_first=True, alternate_ordinary=True, max_placement_delay_s=15, on_no_opening="omit", rare_per_visit=1, major_spectacle_gap_s=720, no_queue_while_asleep=True,
                    blackout=[dict(segment=EXIT_SEG, reason="final tunnel join stays clear")], never="camera cut, text, reward or discovery entry"),
        ordinary=[
            dict(id="ice-seabirds", kind="wildlife", weight=1, duration_s=[6, 9], cooldown_s=300, exclusion_group="focal-sky", route_groups=["B"],
                 anchors=[dict(segment="b1-shore", s=[round(s_b - 200, 1), round(s_b + 20, 1)], side="right", world=[690, BIRD_START_Y, 15])],
                 filters=dict(min_sun_elevation_deg=-7, months=[3, 4, 5, 6, 7, 8, 9, 10], weather=["broken_cloud", "mist"], min_visibility_m=1200, max_wind_mps=12),
                 count=[14, 26], track=bird_track(), occluders=["sea stacks", "shore rock gaps"], sound="gulls_distant", fallback="ice-plume"),
            dict(id="ice-plume", kind="weather", weight=1, duration_s=[10, 16], cooldown_s=300, exclusion_group="focal-land", route_groups=["C"],
                 anchors=[dict(segment="c1-falls", s=[round(max(80, s_f - 620), 1), round(s_f - 330, 1)], side="left", world=F, road_clearance_m=round(d_f, 1))],
                 filters=dict(min_sun_elevation_deg=-9, weather=["broken_cloud", "mist", "wind_rain"], min_visibility_m=1200, min_wind_mps=4, min_air_c=-2),
                 motion=dict(envelope_s=dict(rise=3.5, fall=4), max_drift_m=170, direction="weather wind vector", must_not_cross_road=True, backdrop="dark hillside downwind of the lip"),
                 occluders=["scarp buttress", "road cut"], sound="falls_wash_gust", fallback="ice-farm-tractor"),
        ],
        rare=[dict(id="ice-fissure", kind="spectacle", chance_pct=3, duration_s=[12, 18], once_per_visit=True, major=True, exclusion_group="focal-sky", cooldown_s=8640,
            anchors=fa, world=dict(fiss), route_groups=["A", "B"],
            filters=dict(max_sun_elevation_deg=-4, weather=["broken_cloud"], min_visibility_m=25000, min_cloud_base_m=1300),
            appearance=dict(line_height_m=[8, 30], blackbody_k=[1050, 1250], peak_radiance_vs_farm_window=.35, cloud_underglow_radius_m=2600, envelope_s=dict(rise=4, fall=5), flicker="slow, under 8 percent"),
            forbidden=["lava on or near the road", "ash fall", "emergency traffic", "ejecta larger than the ember line"], min_road_distance_m=12000,
            occluders=["low cloud deck", "ridge line", "lava hummocks"], sound=None, sound_note="too far to hear", fallback="ordinary rotation")],
        traffic=[
            dict(id="ice-farm-tractor", kind="traffic", weight=.6, duration_s=[8, 14], cooldown_s=420, exclusion_group="traffic", route_groups=["B"], filters=dict(max_wind_mps=16),
                 anchors=[dict(segment="b2-farm", s=[600, 1500], lane="farm track parallel to road, 45 m left")], speed_mps=[5, 7], occluders=["stone walls"], sound="diesel_far", fallback="omit"),
            dict(id="ice-coach", kind="traffic", weight=.5, duration_s=[10, 20], cooldown_s=900, exclusion_group="traffic", route_groups=["B", "C"], filters=dict(min_visibility_m=1200),
                 anchors=[dict(segment="c2-sandur", s=[700, 1400], lane="ego, 260-420 m ahead"), dict(segment="b1-shore", s=[1200, 2300], lane="oncoming")], speed_mps=[19, 22], occluders=["bends", "rock"], sound="coach_pass", fallback="omit"),
            dict(id="ice-oncoming-car", kind="traffic", weight=1, duration_s=[4, 9], cooldown_s=75, exclusion_group="traffic", route_groups=["A", "B", "C"], filters=dict(),
                 anchors=[dict(segment=q, s=[200, round(seg(q)["S"] - 200)], lane="oncoming") for q in SEGS if q not in (ENTRY_SEG, EXIT_SEG)], speed_mps=[18, 22], occluders=["terrain"], sound="car_pass", fallback="omit"),
        ],
        choreography=[dict(id="ice-glacier-reveal", consumes_event_budget=False, target=G, view_start_s={k: v for k, v in ga.items() if v}, note="Time the mist opening curve (location.json) so it completes on one of these legs; from each start the tongue stays within 17 deg of the view axis for 240 m or more.")],
        final_run=dict(signature="ice-fissure", selector=dict(seed=99209, force_event="ice-fissure", weather="broken_cloud", local_datetime="01-15T05:41:00", segment=fa[0]["segment"], segment_offset_m=fa[0]["s"]),
                       second_check=dict(event="ice-plume", weather="broken_cloud", local_datetime="06-21T06:20:00", segment="c1-falls", segment_offset_m=round(max(80, s_f - 620), 1))))

def lighting_json():
    tab = {}
    for name, doy in (("winter_solstice", 355), ("feb_15", 46), ("spring_equinox", 80), ("may_1", 121), ("summer_solstice", 172), ("aug_15", 227), ("autumn_equinox", 266), ("nov_1", 305)):
        tab[name] = []
        for m in (288, 324, 360, 396, 431):
            e, a = sun_elevation(doy, m / 60)
            tab[name].append(dict(local=f"{m // 60:02d}:{m % 60:02d}", sun_elevation_deg=round(e, 2), sun_azimuth_deg=round(a, 1), band=band(e)))
    return dict(schema_version=SCHEMA, location="iceland", latitude=LAT, longitude=LON, clock="local civil = UTC all year", colour_space="linear Rec.709",
        note="Solar table is computed (NOAA equations, no refraction). Runtime should evaluate the same function; the table is for checks.", solar_table=tab,
        bands=dict(
            day=dict(sun_elevation_deg=[6, 90], sun_rgb=[1.0, .90, .78], sun_strength=3.2, sky_strength=1.0, zenith=[.16, .30, .55], horizon=[.62, .70, .78], exposure_ev=0, headlamps="daytime", farm_lights=0),
            low_sun=dict(sun_elevation_deg=[-.8, 6], sun_rgb=[1.0, .66, .40], sun_strength=1.5, sky_strength=.45, zenith=[.12, .20, .38], horizon=[.80, .58, .42], exposure_ev=.7, headlamps="on", farm_lights=.4),
            civil_twilight=dict(sun_elevation_deg=[-6, -.8], sun_rgb=None, sun_strength=0, sky_strength=.09, zenith=[.05, .09, .19], horizon=[.36, .31, .33], exposure_ev=2.2, headlamps="on", farm_lights=1),
            deep_twilight=dict(sun_elevation_deg=[-14, -6], sun_rgb=None, sun_strength=0, sky_strength=.012, zenith=[.018, .03, .07], horizon=[.06, .085, .13], exposure_ev=4.2, headlamps="on", farm_lights=1),
            night=dict(sun_elevation_deg=[-90, -14], sun_rgb=None, sun_strength=0, sky_strength=.003, zenith=[.010, .015, .032], horizon=[.018, .026, .045], exposure_ev=5.2, headlamps="on", farm_lights=1, moon=dict(rgb=[.72, .82, 1.0], strength=.02, elevation_deg=24, azimuth_deg=235, note="art-directed fill behind cloud breaks, not an ephemeris; keeps snow and ice legible at depth"))),
        rules=["Warm horizon colour is allowed only when sun elevation exceeds -6 deg and is centred on the solar azimuth.", "Midwinter visits stay dark for the whole slot.", "Interpolate bands continuously in sun elevation; never step.", "Key, sky and reflections share one solar direction."],
        seasonal=dict(summer=dict(warm_rock_bounce=dict(rgb=[.34, .20, .12], strength=.12, condition="sun elevation > 4 deg")), winter=dict(snow_bounce=dict(rgb=[.74, .82, .95], strength=.25)), spring=dict(snow_bounce=dict(rgb=[.74, .82, .95], strength=.1)), autumn=dict(heath_bounce=dict(rgb=[.20, .10, .06], strength=.05))),
        practicals=dict(farm_window=dict(cct_k=2700, radiance_nit=95), farm_yard=dict(cct_k=3000, lumens=2400), entry_bore=dict(cct_k=3400, spacing_m=24, lumens=5200), exit_bore=dict(cct_k=4000, spacing_m=18, lumens=6800), portal_adaptation_s=1.6),
        surface_response=dict(fresh_basalt=dict(albedo=.035, roughness=[.55, .85], wet_roughness=.22), old_moss=dict(albedo=[.075, .095, .03], roughness=.97), wet_black_sand=dict(albedo=.028, roughness=.14), dry_black_sand=dict(albedo=.055, roughness=.92), glacier_ice=dict(albedo=[.48, .62, .72], roughness=.38, subsurface_tint=[.25, .55, .75]), asphalt=dict(albedo=.06, roughness=.82, wet_roughness=.12)))

def audio_json():
    F = LANDMARKS["waterfall"]
    trig = [dict(segment=q, s=s) for q in SEGS for s in seams(q)]
    return dict(schema_version=SCHEMA, location="iceland", default_muted=True, status="cue specification only; no recordings are included",
        beds=[dict(id="crosswind", bus="weather", loop=True, gain_db=-20, drive="wind speed, lateral component on the car", gain_range_db=[-34, -12], filter="low-pass 900 Hz at 4 m/s opening to 3.2 kHz at 18 m/s"),
              dict(id="tyre_coarse_chip", bus="environment", loop=True, gain_db=-22, drive="speed, wetness"),
              dict(id="surf_black_shore", bus="environment", loop=True, gain_db=-21, segments=["b1-shore"], emitter="nearest shoreline point", rolloff_m=[40, 420], pan="right"),
              dict(id="falls_wash", bus="environment", loop=True, gain_db=-19, segments=["c1-falls"], emitter=[F["xyz"][0] + 6, F["xyz"][1], 46], rolloff_m=[60, 900]),
              dict(id="steam_vent", bus="environment", loop=True, gain_db=-28, segments=["r2-steam", "b3-moss"], rolloff_m=[20, 260])],
        one_shots=[dict(id="bridge_seam", bus="environment", gain_db=-14, triggers=trig, rule="fire at front axle then rear axle: delay = 2.457 / speed", variants=3),
                   dict(id="bridge_deck_hum", bus="environment", gain_db=-18, segment="a2-truss", s=LANDMARKS["truss_bridge"]["s"], fade_m=12)]
                  + [dict(id=i, bus="environment", gain_db=g, event=e) for i, g, e in (("gulls_distant", -27, "ice-seabirds"), ("falls_wash_gust", -20, "ice-plume"), ("diesel_far", -30, "ice-farm-tractor"), ("coach_pass", -20, "ice-coach"), ("car_pass", -20, "ice-oncoming-car"))],
        acoustic_zones=[dict(segment=ENTRY_SEG, s=[0, BORE_IN], zone="bore_rock", rt60_s=2.6), dict(segment=ENTRY_SEG, s=LANDMARKS["columns"]["s"], zone="rock_cut", early_reflection_db=-9), dict(segment="a2-truss", s=LANDMARKS["truss_bridge"]["s"], zone="truss"),
                        dict(segment=EXIT_SEG, s=[round(seg(EXIT_SEG)["S"] - BORE_OUT, 1), round(seg(EXIT_SEG)["S"], 1)], zone="bore_concrete", rt60_s=3.1, early_reflection_rise_s=.5)], default_zone="open_exposed")

def location_json():
    T = time_to_exit(); segs = []
    for sid, q in SEGS.items():
        n = float(seg(sid)["t"][-1])
        segs.append(dict(id=sid, name=q[3], district=q[2], route_group=q[2], source="Locations/iceland/recipe.py", route_ref=f"route.json segments[id={sid}]", checksum=None, dimensions=[2560, 1664], frame_rate=[60, 1], frame_count_nominal=int(round(n * 60)), audio_sample_rate=48000, codec=None, color_tags=None,
            lighting_bands=["day", "low_sun", "civil_twilight", "deep_twilight", "night"], allowed_successors=successors(sid), min_time_to_exit_s=round(T[sid], 1), storage_estimate_mb=None, memory_estimate_mb=None, render_status="unrendered"))
    return dict(schema_version=SCHEMA, slug="iceland", agent_id="09", name="Iceland", start_minute=288, end_minute=432, duration_minutes=144, traffic_side="right", incoming_from="norway", outgoing_destination="swiss-alps",
        entry_segment=ENTRY_SEG, exit_segment=EXIT_SEG, fallback_segment=FALLBACK, weather_safe_segments=["b3-moss", "c2-sandur", "r3-descent"],
        null_fields="checksum, codec, color_tags and estimates stay null until media is rendered and encoded",
        districts=dict(A=dict(name="Basalt gate and braided river", segments=["a1-columns", "a2-truss", "r3-descent"]), B=dict(name="Black shore, moss and farm", segments=["b1-shore", "b2-farm", "b3-moss", "r2-steam"]), C=dict(name="Falls, glacial plain and pass", segments=["c1-falls", "c2-sandur", "c3-climb", "r1-icefront", "c4-pass-exit"])),
        alternate_paths=[dict(around="black shoreline", main=["b1-shore", "b2-farm"], alternate=["b3-moss"]), dict(around="waterfall", main=["c1-falls"], alternate=["c2-sandur"])],
        revisit_loop=dict(from_node="n6", via=["r1-icefront", "r2-steam", "r3-descent"], to_node="n1"), segments=segs,
        scheduling=dict(exit_rule="At n6 take c4-pass-exit once the remaining slot time is shorter than one more circuit; hold or trim speed by at most 6 percent so the outgoing bore fills the final 12 s.", outgoing_bore_final_s=12, max_speed_trim=.06),
        season_profile=SEASONS, weather=WEATHER, wind=WIND, landmarks=LANDMARKS,
        terrain=dict(coast_yx=COAST, scarp_yx=SCARP, river_xy=RIVER, stream_xy=STREAM, sea_level_m=0),
        traffic=dict(side="right", density_vehicles_per_km=dict(day=.8, twilight=.4, night=.15), mix=dict(car=.72, farm_vehicle=.18, coach=.10), min_gap_s=3.5, overtaking=False, bridge="two-way at 50 km/h; no heavy vehicle meets the ego car on the truss",
            priority="Side tracks yield at give-way lines. No signals on this route.", vehicles="original unbranded shapes"),
        pedestrians=dict(roadside=False, allowed="farm yard only, at least 30 m from the carriageway", crossings=[]),
        animals=dict(rule="Sheep only behind the stone wall, at least 25 m from the edge line; never on a road, verge or crossing path. Birds stay seaward of the shoulder and above 8 m.", min_edge_distance_m=25),
        exit_state=dict(to="swiss-alps", surface_wetness=.2, air_c=[-6, 11], snow_on_arches=[0, .35], frost_residue=[0, .6], road_spray_residue=[0, .8], rule="Residue is written by the shared vehicle state and preserved through the bore; precipitation is 0 from the portal and frost may fade by no more than 10 percent before the join."))

def sources_json():
    return dict(schema_version=SCHEMA, location="iceland", assets=[dict(id="iceland-geometry", kind="procedural geometry and materials", file="recipe.py", author="Project 992", licence="original work"), dict(id="iceland-route", kind="fictional route", file="generate.py", author="Project 992", licence="original work", note="South-coast-inspired. Not a survey of any real road or place.")],
        third_party_assets=[], recordings=[], references=[dict(use="solar position", what="NOAA low-precision solar equations")], brands="none")

# ---------------------------------------------------------------- validation
def validate(R, L, E):
    N = R["nodes"]
    for r in R["segments"]:
        sid = r["id"]; q = seg(sid)
        assert q["min_radius"] >= 160 and r["max_abs_grade"] <= .09, (sid, r["max_abs_grade"])
        assert np.all(q["v"] ** 2 * np.abs(q["k"]) < 2.5), sid
        for e, n in ((r["entry"], N[r["from_node"]]), (r["exit"], N[r["to_node"]])):
            assert np.allclose(e["position"], n["position"], atol=.002), (sid, e["position"], n["position"])
            assert abs(math.sin((e["yaw_rad"] - n["yaw_rad"]) / 2)) < 1e-4, sid
            assert abs(e["grade"] - n["grade"]) < 1e-5 and abs(e["speed_mps"] - n["speed_mps"]) < .01, (sid, e["speed_mps"])
            assert e["curvature_1pm"] == 0, sid
        assert np.allclose(r["control_points"][0], r["entry"]["position"], atol=.01) and np.allclose(r["control_points"][-1], r["exit"]["position"], atol=.01)
        assert r["allowed_successors"] or sid == EXIT_SEG
        assert (coast_x(q["y"]) - q["x"]).min() > 40, (sid, "road too close to sea")
    for sid, near in ((ENTRY_SEG, lambda q: q["s"] <= 120), (EXIT_SEG, lambda q: q["s"] >= q["S"] - 120)):
        q = seg(sid); m = near(q); assert np.abs(q["g"][m]).max() < 1e-9 and np.abs(q["k"][m]).max() == 0, sid
    # the shared road library must accept every segment and every join
    import sys; sys.path.insert(0, os.path.join(HERE, "..", "..", "World"))
    try: import road
    except ImportError: print("World/road.py unavailable: library check skipped"); road = None
    if road:
        S = {r["id"]: road.Surface(road.Segment(json.loads(json.dumps(r)), R)) for r in R["segments"]}
        msgs = [m for s in S.values() for m in road.validate(s)] + [m for r in R["segments"] for n in r["allowed_successors"] for m in road.check_join(S[r["id"]], S[n])]
        print("road.py:", msgs or "all segments and joins clean")
        assert not [m for m in msgs if not m.startswith("warning")], msgs
    assert sum(w["weight"] for w in L["weather"].values()) == 100
    assert all(math.isfinite(s["min_time_to_exit_s"]) for s in L["segments"])
    assert E["rare"][0]["anchors"] and all(a["distance_m"] > 12000 for a in E["rare"][0]["anchors"])
    F = LANDMARKS["waterfall"]["xyz"]
    for da in (-22, 0, 22):  # plume stays off the road across the whole wind spread
        w = az_vec(WIND_TO_AZ + da)
        assert min(nearest("c1-falls", F[0] + w[0] * d, F[1] + w[1] * d)[1] for d in range(0, 171, 10)) > 90, da
    bt = E["ordinary"][0]["track"]
    for k in bt["keys"]: assert np.allclose(np.array(k["air_velocity"]) + bt["wind_mps"], k["ground_velocity"], atol=.01)

def main():
    R, L, E = route_json(), location_json(), events_json()
    validate(R, L, E)
    for n, d in dict(route=R, location=L, events=E, lighting=lighting_json(), audio=audio_json(), sources=sources_json()).items():
        with open(os.path.join(HERE, n + ".json"), "w") as f:
            json.dump(d, f, indent=None if n == "route" else 1, allow_nan=False); f.write("\n")
    for s in L["segments"]:
        q = seg(s["id"]); print(f"{s['id']:14s} {q['S']:7.0f} m {q['t'][-1]:6.1f} s Rmin {q['min_radius']} gmax {np.abs(q['g']).max():.3f} exit in {s['min_time_to_exit_s']:.0f} s -> {s['allowed_successors']}")
    print("fissure", [(a["segment"], a["s"], a["bearing_off_axis_deg"]) for a in E["rare"][0]["anchors"]][:12])
    print("glacier", {k: len(v) for k, v in E["choreography"][0]["view_start_s"].items()})
    print("seams", {q: seams(q) for q in SEGS if seams(q)}, "barriers", barriers("b1-shore"))

if __name__ == "__main__":
    main()
