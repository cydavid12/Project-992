"""Authors route.json for Elysium from a small design table. Plain Python, needs numpy and scipy.

Run:  python3 elysium_route_author.py      (rewrites route.json next to this file)
Output follows World/ROAD_API.md: u=0 is the control-point line, yaw is counter-clockwise from +Y, left curvature is
positive, bank is positive when the right side is lower. Generation raises if a radius, grade or speed rule breaks.
"""
import json, math, os
import numpy as np
from scipy.interpolate import make_interp_spline

HERE = os.path.dirname(os.path.abspath(__file__))
LANE, SHOULDER, LEAD, LINK, STEP = 3.5, 0.75, 40.0, 130.0, 20.0
A_LAT, A_UP, A_DOWN = 2.1, 0.9, 1.1        # comfort limits, m/s2
MAX_GRADE = 0.085
CAM = {"rig": "shared_rear_chase", "provisional": True, "offset_car_frame_m": [0.0, -6.2, 1.75],
       "target_car_frame_m": [0.0, 2.0, 0.85], "focal_length_mm": 35, "sensor_width_mm": 36,
       "note": "same value at every node so joins stay continuous; replace all together when Motion fixes the rig"}

# node: x, y, compass-style heading (deg clockwise from +Y, design input only), z, grade, car speed
NODES = {
    "ENTRY": (0, 0, 0, 0, 0.0, 22.2),
    "J0": (60, 820, 10, 28, 0.030, 15.0),
    "J1": (150, 1650, 5, 62, 0.0, 16.0),
    "J2": (210, 2480, 5, 48, 0.0, 16.0),
    "J3": (290, 3560, 5, 44, -0.020, 16.0),
    "J4": (700, 4560, 40, 8, -0.015, 15.0),
    "RM": (-1650, 3700, 180, 112, 0.0, 16.0),
    "EXIT": (1900, 5010, 90, -26, 0.0, 22.2),
}
# id: from, to, district, plan waypoints, [(fraction of length, z)], speed limit, text
SEGS = {
    "elysium-entry-cavern": ("ENTRY", "J0", "A", [(-2, 235), (-12, 360), (-14, 520), (18, 660)],
        [(0.30, 1.6), (0.6, 11)], 22.2, "Root-lined cavern after the common tunnel middle, then out into high cedar forest."),
    "elysium-a1-cedars": ("J0", "J1", "A", [(120, 960), (215, 1120), (250, 1290), (185, 1450), (150, 1550)],
        [(0.5, 48)], 16.7, "Cedar corridor. Tree gaps on the right reveal the drop."),
    "elysium-a1-root-terrace": ("J0", "J1", "A", [(62, 950), (-20, 1080), (-125, 1190), (-140, 1330), (-20, 1430), (100, 1530)],
        [(0.5, 55)], 16.7, "Alternate forest line, uphill between granite steps and buttress roots."),
    "elysium-a2-ridge-reveal": ("J1", "J2", "A", [(185, 1800), (290, 1935), (380, 2080), (370, 2240), (265, 2360)],
        [(0.45, 60)], 16.7, "Forest thins at the cliff edge; the first floating ridge stands ahead right."),
    "elysium-b1-stone-span": ("J2", "J3", "B", [(221, 2600), (233, 2740), (268, 3140), (281, 3300), (286, 3430)],
        [(0.24, 47), (0.65, 47)], 16.7, "Dark three-arch basalt span with low barriers over the cloud basin."),
    "elysium-b2-falls-shelf": ("J2", "J3", "B", [(195, 2590), (110, 2690), (-60, 2728), (-300, 2726), (-560, 2735), (-712, 2798),
        (-775, 2950), (-712, 3102), (-560, 3165), (-300, 3174), (-60, 3180), (130, 3235), (250, 3390)],
        [(0.3, 41), (0.5, 39), (0.7, 41)], 16.7, "Sheltered alternate: rock ledge around the ravine head, under the waterfall shelf."),
    "elysium-c1-silver-meadow": ("J3", "J4", "C", [(285, 3700), (330, 3850), (460, 3960), (520, 4100), (480, 4250), (520, 4400), (610, 4480)],
        [(0.5, 28)], 16.7, "Long descent through silver grass, peaks to the right."),
    "elysium-c2-pale-passage": ("J4", "EXIT", "C", [(790, 4650), (930, 4750), (1090, 4850), (1270, 4950), (1450, 5005), (1640, 5010)],
        [(0.35, -4), (0.7, -21)], 22.2, "Meadow foot into a pale stone passage whose lining turns to concrete. Departure to Miami."),
    "elysium-r1-high-moor": ("J4", "RM", "C", [(770, 4690), (740, 4860), (590, 4990), (300, 5060), (-100, 5090), (-600, 5010),
        (-1080, 4780), (-1430, 4420), (-1610, 4050), (-1648, 3860)],
        [(0.12, 10), (0.55, 60), (0.93, 111)], 19.4, "Return road climbing the moor behind the ravine; long views back to the span."),
    "elysium-r2-tarn-descent": ("RM", "J0", "A", [(-1652, 3560), (-1640, 3250), (-1600, 2950), (-1560, 2600), (-1440, 2220),
        (-1250, 1880), (-1150, 1500), (-1080, 1130), (-900, 790), (-640, 540), (-370, 400), (-170, 400), (-40, 520), (20, 680)],
        [(0.22, 108), (0.6, 60), (0.9, 24)], 19.4, "Over the stream that feeds the falls, past a tarn and back into the cedars."),
}
SUCC = {
    "elysium-entry-cavern": ["elysium-a1-cedars", "elysium-a1-root-terrace"],
    "elysium-a1-cedars": ["elysium-a2-ridge-reveal"], "elysium-a1-root-terrace": ["elysium-a2-ridge-reveal"],
    "elysium-a2-ridge-reveal": ["elysium-b1-stone-span", "elysium-b2-falls-shelf"],
    "elysium-b1-stone-span": ["elysium-c1-silver-meadow"], "elysium-b2-falls-shelf": ["elysium-c1-silver-meadow"],
    "elysium-c1-silver-meadow": ["elysium-r1-high-moor", "elysium-c2-pale-passage"],
    "elysium-r1-high-moor": ["elysium-r2-tarn-descent"],
    "elysium-r2-tarn-descent": ["elysium-a1-cedars", "elysium-a1-root-terrace"],
    "elysium-c2-pale-passage": [],
}
CONFORM = {"elysium-a1-root-terrace": "elysium-a1-cedars", "elysium-b2-falls-shelf": "elysium-b1-stone-span",
           "elysium-r1-high-moor": "elysium-c2-pale-passage", "elysium-r2-tarn-descent": "elysium-entry-cavern"}
CAVERN_MOUTH, PASSAGE_LEN, RAVINE_Y, RAVINE_R = 236.0, 470.0, 2950.0, 206.0


def smooth(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return t * t * t * (t * (6 * t - 15) + 10)


def unit(deg):
    return np.array([math.sin(math.radians(deg)), math.cos(math.radians(deg))])


def curve(A, B, way, la, lb):
    """Dense plan curve: straight lead, quintic spline with zero end curvature, straight lead. Returns s, xy, yaw, kappa."""
    ta, tb = unit(A[2]), unit(B[2])
    pa, pb = np.array(A[:2]) + ta * la, np.array(B[:2]) - tb * lb
    P = np.array([pa, *way, pb], float)
    u = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
    z2 = np.zeros(2)
    sp = make_interp_spline(u, P, k=5, bc_type=([(1, ta), (2, z2)], [(1, tb), (2, z2)]))
    uu = np.linspace(0, u[-1], int(u[-1] * 4))
    d1, d2 = sp.derivative(1)(uu), sp.derivative(2)(uu)
    kap = (d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0]) / np.hypot(*d1.T) ** 3        # left positive
    ha, hb = np.arange(0, la, 0.25), np.arange(0.25, lb + 1e-9, 0.25)
    xy = np.r_[np.array(A[:2]) + ha[:, None] * ta, sp(uu), pb + hb[:, None] * tb]
    d = np.r_[np.tile(ta, (len(ha), 1)), d1, np.tile(tb, (len(hb), 1))]
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(xy, axis=0).T))]
    return s, xy, np.unwrap(np.arctan2(-d[:, 0], d[:, 1])), np.r_[ha * 0, kap, hb * 0]


def profile(A, B, knots, s, la, lb):
    L = s[-1]
    x = np.array([la, *[f * L for f, _ in knots], L - lb])
    z = np.array([A[3] + A[4] * la, *[k for _, k in knots], B[3] - B[4] * lb], float)
    sp = make_interp_spline(x, z, k=5, bc_type=([(1, A[4]), (2, 0)], [(1, B[4]), (2, 0)]))
    return np.where(s < la, A[3] + A[4] * s, np.where(s > L - lb, B[3] - B[4] * (L - s), sp(s)))


def speeds(s, k, v0, v1, limit):
    cap = np.minimum(limit, np.sqrt(A_LAT / np.maximum(np.abs(k), 1e-5)))
    cap[0], cap[-1] = v0, v1
    v = cap.copy()
    for i in range(1, len(v)):
        v[i] = min(v[i], math.sqrt(v[i - 1] ** 2 + 2 * A_UP * (s[i] - s[i - 1])))
    for i in range(len(v) - 2, -1, -1):
        v[i] = min(v[i], math.sqrt(v[i + 1] ** 2 + 2 * A_DOWN * (s[i + 1] - s[i])))
    if abs(v[0] - v0) > 1e-6 or abs(v[-1] - v1) > 1e-6:
        raise ValueError(f"node speed unreachable: {v[0]:.2f}/{v0}, {v[-1]:.2f}/{v1}")
    return v


def solve():
    raw = {}
    for sid, (a, b, _, way, knots, *_r) in SEGS.items():
        la, lb = [LINK if n in ("ENTRY", "EXIT") else LEAD for n in (a, b)]
        s, xy, yaw, k = curve(NODES[a], NODES[b], way, la, lb)
        raw[sid] = dict(s=s, xy=xy, yaw=yaw, k=k, z=profile(NODES[a], NODES[b], knots, s, la, lb))
    for sid, m in CONFORM.items():          # share the main road's height wherever a branch still overlaps it
        r, M = raw[sid], raw[m]
        i = np.arange(0, len(r["s"]), 8)
        D = np.hypot(r["xy"][i, None, 0] - M["xy"][None, ::8, 0], r["xy"][i, None, 1] - M["xy"][None, ::8, 1])
        j = D.argmin(1)
        w = 1 - smooth(10, 60, D[np.arange(len(j)), j])
        dz = np.interp(r["s"], r["s"][i], w * (M["z"][::8][j] - r["z"][i]))
        r["z"] = r["z"] + dz * smooth(0, LEAD, np.minimum(r["s"], r["s"][-1] - r["s"]))
    return raw


def rnd(a, n):
    return np.round(a, n).tolist()


def segment(sid, r):
    a, b, district, _, _, limit, text = SEGS[sid]
    A, B, s, L = NODES[a], NODES[b], r["s"], float(r["s"][-1])
    la, lb = [LINK if n in ("ENTRY", "EXIT") else LEAD for n in (a, b)]
    n1 = max(1, round(la / STEP)); n3 = max(1, round(lb / STEP)); n2 = round((L - la - lb) / STEP)
    st = np.r_[np.linspace(0, la, n1 + 1), np.linspace(la, L - lb, n2 + 1)[1:], np.linspace(L - lb, L, n3 + 1)[1:]]
    f = lambda y: np.interp(st, s, y)
    pts = np.c_[f(r["xy"][:, 0]), f(r["xy"][:, 1]), f(r["z"])]
    g = np.interp(st, s, np.gradient(r["z"], s)); g[0], g[-1] = A[4], B[4]
    fine = np.arange(0, L, 5.0); fine[-1] = L
    v = speeds(fine, np.interp(fine, s, r["k"]), A[5], B[5], limit)
    dt = float(np.sum(2 * np.diff(fine) / (v[1:] + v[:-1])))
    rmin, gmax = 1 / np.abs(r["k"]).max(), float(np.abs(g).max())
    if rmin < 42 or gmax > MAX_GRADE:
        raise ValueError(f"{sid}: radius {rmin:.1f} m, grade {gmax:.3f}")
    left = LANE
    if a == "ENTRY":
        left = [[0, 0], [CAVERN_MOUTH + 26, 0], [CAVERN_MOUTH + 96, LANE]]
    if b == "EXIT":
        left = [[L - PASSAGE_LEN - 96, LANE], [L - PASSAGE_LEN - 26, 0], [L, 0]]
    ego_u = lambda n: 0.0 if n in ("ENTRY", "EXIT") else LANE / 2

    def pose(i, node):
        yaw = float(r["yaw"][0 if i == 0 else -1]); t = np.array([-math.sin(yaw), math.cos(yaw), g[i]])
        right = np.array([math.cos(yaw), math.sin(yaw), 0])
        return {"node": node, "lane": "R1", "direction": 1, "position_centreline": rnd(pts[i], 4),
                "position_car": rnd(pts[i] + right * ego_u(node), 4), "ego_u": ego_u(node),
                "tangent": rnd(t / np.linalg.norm(t), 6), "yaw": round(yaw, 6), "curvature": 0.0, "grade": float(g[i]),
                "bank": 0.0, "speed_mps": float(v[i]), "camera": CAM,
                "acoustic_zone": "tunnel" if node in ("ENTRY", "EXIT") else "open"}
    at_y = lambda y: float(np.interp(y, r["xy"][:, 1], s))
    out = {"id": sid, "district": district, "description": text, "route_group": "elysium_" + district.lower(),
           "alternate": sid in CONFORM, "from_node": a, "to_node": b, "allowed_successors": SUCC[sid],
           "length_m": round(L, 3), "nominal_duration_s": round(dt, 2), "min_radius_m": round(float(rmin), 1),
           "max_abs_grade": round(gmax, 4), "traffic_side": "right",
           "lanes": [{"id": "L1", "width": left, "dir": -1, "use": 0.45}, {"id": "R1", "width": LANE, "dir": 1, "use": 0.6}],
           "ego_lane": "R1", "shoulder": SHOULDER, "bank": "auto", "speed_limit": limit,
           "surface": "asphalt_worn", "marking_style": "shared", "roughness": 1.0, "drain_spacing": 40,
           "edges": {q: {"gutter": 0.3, "kerb": "none", "verge": 1.2} for q in ("left", "right")},
           "barriers": [], "bridges": [], "tunnels": [],
           "entry": pose(0, a), "exit": pose(-1, b)}
    if a == "ENTRY":
        out["tunnels"] = [{"id": "elysium-in", "role": "link_in", "s0": 0, "s1": CAVERN_MOUTH, "from": "amalfi", "to": "elysium", "portal": "hood"}]
    if b == "EXIT":
        out["tunnels"] = [{"id": "elysium-out", "role": "link_out", "s0": round(L - PASSAGE_LEN, 2), "s1": round(L, 2), "from": "elysium", "to": "miami", "portal": "headwall"}]
    if sid.endswith("stone-span"):
        a0, a1 = at_y(RAVINE_Y - RAVINE_R) - 16, at_y(RAVINE_Y + RAVINE_R) + 16
        out["edges"] = {q: {"gutter": 0.3, "kerb": "none", "verge": 0.0} for q in ("left", "right")}
        out["location_bridges"] = [{"id": "basalt-span", "builder": "elysium_geometry.stone_span", "s0": round(a0, 2), "s1": round(a1, 2),
                                    "bedded_each_end_m": 16, "spans": 3}]
    if sid.endswith("falls-shelf"):
        c = float(s[int(np.argmin(r["xy"][:, 0]))])
        out["barriers"] = [{"type": "stone", "side": "right", "s0": round(c - 520, 1), "s1": round(c + 520, 1)}]
        out["overhang"] = {"id": "falls-shelf", "builder": "elysium_geometry.falls_shelf", "s0": round(c - 105, 2), "s1": round(c + 105, 2), "apex_s": round(c, 2)}
    if sid.endswith("ridge-reveal"):
        out["barriers"] = [{"type": "stone", "side": "right", "s0": 330.0, "s1": 640.0}]
    if sid.endswith("tarn-descent"):
        q = len(s) // 3
        c = float(np.interp(-RAVINE_Y, -r["xy"][:q, 1], s[:q]))
        out["bridges"] = [{"type": "masonry", "s0": round(c - 9, 2), "s1": round(c + 9, 2)}]
    out["control_points"] = rnd(pts, 4)
    out["speed_profile"] = [[round(float(x), 1), round(float(y), 3)] for x, y in zip(fine[:-2:4], v[:-2:4])] + [[round(L, 1), float(v[-1])]]
    return out


def spurs(raw):
    """Oncoming traffic uses its own bore beside each link tunnel, because the ego bore narrows to one lane."""
    res = []
    e = raw["elysium-entry-cavern"]; x = raw["elysium-c2-pale-passage"]

    def at(r, s, u):
        xy = np.array([np.interp(s, r["s"], r["xy"][:, k]) for k in (0, 1)]); yaw = np.interp(s, r["s"], r["yaw"])
        return xy + u * np.array([math.cos(yaw), math.sin(yaw)]), yaw, np.interp(s, r["s"], r["z"])

    def add(sid, r, s_join, sin, inward, off, depth, text):
        p, yaw, z = at(r, s_join, -LANE / 2)
        q, yq, zq = at(r, sin, -off)
        hd = lambda y: -math.degrees(y) + 180
        G = np.gradient(r["z"], r["s"])
        gj, gq = float(np.interp(s_join, r["s"], G)), float(np.interp(sin, r["s"], G))
        J, Q = (*p, hd(yaw), z, -gj), (*q, hd(yq), zq, -gq)
        A, B = (J, Q) if inward else (Q, J)
        s, xy, _, k = curve(A, B, [], LEAD, LEAD)
        zz = profile(A, B, [], s, LEAD, LEAD)
        st = np.linspace(0, s[-1], max(6, round(s[-1] / 15)) + 1)
        L = float(s[-1]); rng = (L - depth, L) if inward else (0.0, depth)
        if 1 / np.abs(k).max() < 60:
            raise ValueError(sid)
        res.append({"id": sid, "description": text, "not_drivable_by_ego": True, "traffic_side": "right",
                    "lanes": [{"id": "R1", "width": LANE, "dir": 1, "use": 0.5}], "ego_lane": "R1", "shoulder": SHOULDER,
                    "bank": 0.0, "speed_limit": 16.7, "surface": "asphalt_worn", "marking_style": "shared",
                    "length_m": round(L, 2), "entry": {"tangent": rnd([*unit(A[2]), A[4]], 6)}, "exit": {"tangent": rnd([*unit(B[2]), B[4]], 6)},
                    "tunnels": [{"id": sid + "-bore", "role": "internal", "s0": round(rng[0], 2), "s1": round(rng[1], 2), "from": "elysium", "to": "elysium", "portal": "hood"}],
                    "control_points": rnd(np.c_[np.interp(st, s, xy[:, 0]), np.interp(st, s, xy[:, 1]), np.interp(st, s, zz)], 4)})
    add("elysium-spur-entry", e, CAVERN_MOUTH + 170, CAVERN_MOUTH - 75, True, 17.0, 75, "Oncoming lane leaves into its own bore beside the entry cavern.")
    Lx = float(x["s"][-1])
    add("elysium-spur-exit", x, Lx - PASSAGE_LEN - 170, Lx - PASSAGE_LEN + 75, False, 17.0, 75, "Oncoming lane arrives from its own bore beside the pale passage.")
    return res


if __name__ == "__main__":
    raw = solve()
    segs = [segment(k, r) for k, r in raw.items()]
    doc = {"schema": 1, "schema_version": 1, "location": "elysium", "units": "m", "frame":
           "Z up, +Y forward at entry; origin = road surface at the incoming tunnel join; +Y is north",
           "curve": "C2 cubic through control_points (World/road.py)",
           "conventions": {"u": "+ is the driver's right, 0 is the control-point line", "yaw": "counter-clockwise from +Y",
                           "curvature": "left positive", "bank": "positive = right side lower", "grade": "dz/ds"},
           "link_section": "World/ROAD_API.md: one 4.0 m lane, ego u=0, level and straight for 120 m, 22.2 m/s",
           "joins": {"incoming": {"location": "amalfi", "node": "ENTRY"}, "outgoing": {"location": "miami", "node": "EXIT",
                     "rule": "next pack's local origin equals this pose; its +Y is this pose's travel direction",
                     "yaw": round(-math.radians(NODES["EXIT"][2]), 9), "origin": [1900, 5010, -26]}},
           "traffic_side": "right", "segments": segs, "aux_segments": spurs(raw)}
    txt = json.dumps(doc)
    for key in ('{"id": "elysium-', '"control_points"', '"speed_profile"', '"aux_segments"', '"entry": {', '"exit": {'):
        txt = txt.replace(key, "\n" + key)
    json.loads(txt)
    open(os.path.join(HERE, "route.json"), "w").write(txt + "\n")
    for x in segs:
        print(f'{x["id"]:26s} L={x["length_m"]:7.1f} t={x["nominal_duration_s"]:6.1f} Rmin={x["min_radius_m"]:6.1f} '
              f'g={x["max_abs_grade"]:.3f} vmin={min(p[1] for p in x["speed_profile"]):.1f}', x.get("location_bridges") or x.get("overhang") or x["bridges"] or x["tunnels"])
    for x in doc["aux_segments"]:
        print(x["id"], x["length_m"])
