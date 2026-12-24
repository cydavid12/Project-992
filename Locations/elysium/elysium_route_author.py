"""Authors route.json for Elysium from a small design table. Plain Python, needs scipy.

Run:  python3 elysium_route_author.py      (writes route.json next to this file)
Generation fails loudly if a join, radius, grade or clearance rule is broken.
Frame: metres, Z up, origin on the road below the car's rear axle at the first Elysium frame, +Y forward.
The authored line is the ROAD CENTRE; the car drives LANE/2 to its right.
"""
import json, math, os
import numpy as np
from scipy.interpolate import make_interp_spline

HERE = os.path.dirname(os.path.abspath(__file__))
LANE, SHOULDER, STEP = 3.5, 0.75, 10.0
A_LAT, A_UP, A_DOWN = 2.1, 0.9, 1.1        # comfort limits, m/s2
MAX_GRADE, MAX_BANK = 0.085, 0.06

# node: x, y, heading (deg clockwise from +Y), z, grade, car speed
NODES = {
    "ENTRY": (-LANE / 2, 0, 0, 0, 0.0, 14.0),
    "J0": (60, 820, 10, 28, 0.030, 15.0),
    "J1": (150, 1650, 5, 62, 0.0, 16.0),
    "J2": (210, 2480, 5, 48, 0.0, 16.0),
    "J3": (290, 3560, 5, 44, -0.020, 16.0),
    "J4": (700, 4560, 40, 8, -0.015, 15.0),
    "RM": (-1650, 3700, 180, 112, 0.0, 16.0),
    "EXIT": (1900, 5010, 90, -26, 0.0, 20.0),
}
# id: from, to, district, plan waypoints, [(fraction of length, z)], speed limit, text
SEGS = {
    "EL_ENTRY_CAVERN": ("ENTRY", "J0", "A", [(-1.75, 70), (-1.75, 150), (-10, 330), (-15, 520), (18, 660)],
                        [(0.10, 0.6), (0.5, 9)], 16.7,
                        "Root-lined cavern after the common tunnel middle, then out into high cedar forest."),
    "EL_A1_CEDARS": ("J0", "J1", "A", [(120, 960), (215, 1120), (250, 1290), (185, 1450), (150, 1550)],
                     [(0.5, 48)], 16.7, "Cedar corridor. Tree gaps on the right reveal the drop."),
    "EL_A1_ROOT_TERRACE": ("J0", "J1", "A", [(62, 950), (-20, 1080), (-125, 1190), (-140, 1330), (-20, 1430), (100, 1530)],
                           [(0.5, 55)], 16.7, "Alternate forest line, uphill between granite steps and buttress roots."),
    "EL_A2_RIDGE_REVEAL": ("J1", "J2", "A", [(185, 1800), (290, 1935), (380, 2080), (370, 2240), (265, 2360)],
                           [(0.45, 60)], 16.7, "Forest thins at the cliff edge; the first floating ridge stands ahead right."),
    "EL_B1_STONE_SPAN": ("J2", "J3", "B", [(221, 2600), (233, 2740), (268, 3140), (281, 3300), (286, 3430)],
                         [(0.24, 47), (0.65, 47)], 16.7, "Dark three-arch basalt span with low barriers over the cloud basin."),
    "EL_B2_FALLS_SHELF": ("J2", "J3", "B", [(195, 2590), (110, 2690), (-60, 2728), (-300, 2726), (-560, 2735), (-712, 2798),
                                            (-775, 2950), (-712, 3102), (-560, 3165), (-300, 3174), (-60, 3180), (130, 3235), (250, 3390)],
                          [(0.3, 41), (0.5, 39), (0.7, 41)], 13.9,
                          "Sheltered alternate: rock ledge around the ravine head, under the waterfall shelf."),
    "EL_C1_SILVER_MEADOW": ("J3", "J4", "C", [(285, 3700), (330, 3850), (460, 3960), (520, 4100), (480, 4250), (520, 4400), (610, 4480)],
                            [(0.5, 28)], 16.7, "Long descent through silver grass, peaks to the right."),
    "EL_C2_PALE_PASSAGE": ("J4", "EXIT", "C", [(790, 4650), (930, 4750), (1090, 4850), (1270, 4950), (1500, 5005), (1700, 5010), (1800, 5010)],
                           [(0.35, -4), (0.7, -22), (0.93, -25.9)], 22.2,
                           "Meadow foot into a pale stone passage whose lining turns to concrete. Departure to Miami."),
    "EL_R1_HIGH_MOOR": ("J4", "RM", "C", [(770, 4690), (740, 4860), (590, 4990), (300, 5060), (-100, 5090), (-600, 5010), (-1080, 4780), (-1430, 4420), (-1610, 4050), (-1648, 3860)],
                        [(0.12, 10), (0.55, 60), (0.93, 111)], 19.4,
                        "Return road climbing the moor behind the ravine; long views back to the span."),
    "EL_R2_TARN_DESCENT": ("RM", "J0", "A", [(-1652, 3560), (-1640, 3250), (-1600, 2950), (-1560, 2600), (-1440, 2220), (-1250, 1880), (-1150, 1500), (-1080, 1130), (-900, 790), (-640, 540), (-370, 400), (-170, 400), (-40, 520), (20, 680)],
                           [(0.22, 108), (0.6, 60), (0.9, 24)], 19.4,
                           "Over the stream that feeds the falls, down past a tarn and back into the cedars."),
}
SUCC = {
    "EL_ENTRY_CAVERN": ["EL_A1_CEDARS", "EL_A1_ROOT_TERRACE"],
    "EL_A1_CEDARS": ["EL_A2_RIDGE_REVEAL"], "EL_A1_ROOT_TERRACE": ["EL_A2_RIDGE_REVEAL"],
    "EL_A2_RIDGE_REVEAL": ["EL_B1_STONE_SPAN", "EL_B2_FALLS_SHELF"],
    "EL_B1_STONE_SPAN": ["EL_C1_SILVER_MEADOW"], "EL_B2_FALLS_SHELF": ["EL_C1_SILVER_MEADOW"],
    "EL_C1_SILVER_MEADOW": ["EL_R1_HIGH_MOOR", "EL_C2_PALE_PASSAGE"],
    "EL_R1_HIGH_MOOR": ["EL_R2_TARN_DESCENT"],
    "EL_R2_TARN_DESCENT": ["EL_A1_CEDARS", "EL_A1_ROOT_TERRACE"],
    "EL_C2_PALE_PASSAGE": [],
}
CONFORM = {"EL_A1_ROOT_TERRACE": ["EL_A1_CEDARS"], "EL_B2_FALLS_SHELF": ["EL_B1_STONE_SPAN"],
           "EL_R1_HIGH_MOOR": ["EL_C2_PALE_PASSAGE"], "EL_R2_TARN_DESCENT": ["EL_ENTRY_CAVERN"]}
# structures by segment: (kind, start fraction or metres resolved later)
STRUCT = {
    "EL_ENTRY_CAVERN": [("rock_cavern", 0.0, 236.0)],
    "EL_B1_STONE_SPAN": [("stone_bridge", None, None)],
    "EL_B2_FALLS_SHELF": [("rock_overhang", None, None)],
    "EL_R2_TARN_DESCENT": [("small_stone_bridge", None, None)],
    "EL_C2_PALE_PASSAGE": [("lined_passage", -470.0, None)],
}


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * t * (t * (6 * t - 15) + 10)


def plan(seg):
    a, b, _, way, *_ = seg
    A, B = NODES[a], NODES[b]
    P = np.array([A[:2], *way, B[:2]], float)
    u = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
    t0, t1 = [np.array([math.sin(math.radians(n[2])), math.cos(math.radians(n[2]))]) for n in (A, B)]
    sp = make_interp_spline(u, P, k=5, bc_type=([(1, t0), (2, np.zeros(2))], [(1, t1), (2, np.zeros(2))]))
    uu = np.linspace(0, u[-1], int(u[-1] * 4))
    d1, d2 = sp.derivative(1)(uu), sp.derivative(2)(uu)
    sp_ = np.hypot(*d1.T)
    s = np.r_[0, np.cumsum((sp_[1:] + sp_[:-1]) / 2 * np.diff(uu))]
    # signed curvature, positive = turning right (clockwise)
    k = (d1[:, 1] * d2[:, 0] - d1[:, 0] * d2[:, 1]) / sp_ ** 3
    n = max(4, int(round(s[-1] / STEP)))
    si = np.linspace(0, s[-1], n + 1)
    ui = np.interp(si, s, uu)
    d = sp.derivative(1)(ui)
    return si, sp(ui), np.unwrap(np.arctan2(d[:, 0], d[:, 1])), np.interp(si, s, k), float(np.abs(k).max())


def profile(seg, s):
    A, B, knots = NODES[seg[0]], NODES[seg[1]], seg[4]
    x = np.array([0, *[f * s[-1] for f, _ in knots], s[-1]])
    z = np.array([A[3], *[z for _, z in knots], B[3]], float)
    sp = make_interp_spline(x, z, k=5, bc_type=([(1, A[4]), (2, 0)], [(1, B[4]), (2, 0)]))
    return sp(s), A[4], B[4]


def grade_of(s, z, g0, g1):
    g = np.gradient(z, s, edge_order=2)
    g[0], g[-1] = g0, g1
    return g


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


def build():
    raw = {}
    for sid, seg in SEGS.items():
        s, p, h, k, kmax = plan(seg)
        z, g0, g1 = profile(seg, s)
        raw[sid] = dict(s=s, p=p, h=h, k=k, kmax=kmax, z=z, g0=g0, g1=g1)
    # where a branch still overlaps the main road, share the main road's surface height
    for sid, mains in CONFORM.items():
        r = raw[sid]
        for m in mains:
            M = raw[m]
            sm = np.linspace(0, M["s"][-1], int(M["s"][-1]))
            mx = np.c_[np.interp(sm, M["s"], M["p"][:, 0]), np.interp(sm, M["s"], M["p"][:, 1])]
            mz = np.interp(sm, M["s"], M["z"])
            D = np.hypot(r["p"][:, None, 0] - mx[None, :, 0], r["p"][:, None, 1] - mx[None, :, 1])
            j = D.argmin(1)
            w = 1 - smooth(8, 45, D[np.arange(len(j)), j])
            w[0] = w[-1] = 0
            r["z"] = r["z"] * (1 - w) + mz[j] * w
    out = []
    for sid, seg in SEGS.items():
        r = raw[sid]
        A, B = NODES[seg[0]], NODES[seg[1]]
        s, L = r["s"], float(r["s"][-1])
        g = grade_of(s, r["z"], r["g0"], r["g1"])
        v = speeds(s, r["k"], A[5], B[5], seg[5])
        bank = np.clip(r["k"] * 0.35 * v ** 2 / 9.81 * 1.6, -MAX_BANK, MAX_BANK)
        bank *= smooth(0, 40, s) * smooth(0, 40, L - s)
        rmin = 1 / max(r["kmax"], 1e-6)
        if rmin < 42 or np.abs(g).max() > MAX_GRADE:
            raise ValueError(f"{sid}: radius {rmin:.1f} m, grade {np.abs(g).max():.3f}")
        pts = np.c_[r["p"], r["z"]]
        dt = float(np.sum(2 * np.diff(s) / (v[1:] + v[:-1])))

        def pose(i, node):
            c, hd = pts[i], float(r["h"][i])
            right = np.array([math.cos(hd), -math.sin(hd), 0])
            t = np.array([math.sin(hd), math.cos(hd), g[i]]); t /= np.linalg.norm(t)
            return {"node": node, "lane": "right", "direction": "forward",
                    "position_centreline_m": np.round(c, 4).tolist(),
                    "position_car_m": np.round(c + right * LANE / 2, 4).tolist(),
                    "tangent": np.round(t, 6).tolist(), "heading_rad": round(hd, 6), "curvature_1pm": 0.0,
                    "grade": round(float(g[i]), 6), "bank_rad": 0.0, "speed_mps": float(v[i]),
                    "camera": {"source": "shared chase rig neutral pose", "offset_from_car_origin_m": None,
                               "focal_length_mm": None, "note": "null until the shared Motion rig publishes its neutral pose; every node uses that same pose"}}
        out.append({
            "id": sid, "district": seg[2], "description": seg[6], "route_group": "elysium_" + seg[2].lower(),
            "length_m": round(L, 3), "nominal_duration_s": round(dt, 2), "min_radius_m": round(rmin, 1),
            "max_abs_grade": round(float(np.abs(g).max()), 4),
            "lanes": 2, "lane_width_m": LANE, "shoulder_width_m": SHOULDER, "speed_limit_mps": seg[5],
            "from_node": seg[0], "to_node": seg[1], "allowed_successors": SUCC[sid],
            "entry": pose(0, seg[0]), "exit": pose(-1, seg[1]),
            "station_m": np.round(s, 3).tolist(), "centreline_m": np.round(pts, 4).tolist(),
            "heading_rad": np.round(r["h"], 6).tolist(), "grade": np.round(g, 6).tolist(),
            "curvature_1pm": np.round(r["k"], 7).tolist(), "bank_rad": np.round(bank, 5).tolist(),
            "speed_mps": np.round(v, 3).tolist(), "structures": structures(sid, s, pts)})
    return out


def structures(sid, s, pts):
    res = []
    for kind, a, b in STRUCT.get(sid, []):
        L = float(s[-1])
        if kind == "stone_bridge":      # ravine half width 170 about y=2950, plus 16 m bedded in rock at each end
            a, b = [float(np.interp(y, pts[:, 1], s)) for y in (2752, 3148)]
            a, b = a - 16, b + 16
        elif kind == "rock_overhang":
            i = int(np.argmin(pts[:, 0])); a, b = float(s[i]) - 105, float(s[i]) + 105
        elif kind == "small_stone_bridge":
            a = float(np.interp(-2950, -pts[:120, 1], s[:120])); a, b = a - 11, a + 11
        else:
            a = L + a if a < 0 else a
            b = L if b is None else b
        res.append({"kind": kind, "start_m": round(a, 2), "end_m": round(b, 2)})
    return res


if __name__ == "__main__":
    segs = build()
    doc = {"schema_version": 1, "location": "elysium", "units": "m, s, rad; Z up, +Y forward, +X right",
           "origin": "road surface below the rear axle at the first Elysium frame (common tunnel middle)",
           "centreline_is": "road centre; car path is lane_width/2 to the right",
           "interpolation": "cubic Hermite between control points using heading_rad and grade",
           "sign_convention": {"curvature": "positive turns right", "bank": "positive lowers the right edge",
                               "heading": "clockwise from +Y"},
           "traffic_side": "right", "segments": segs}
    with open(os.path.join(HERE, "route.json"), "w") as f:
        f.write(json.dumps(doc) .replace('{"id"', '\n{"id"').replace('"station_m"', '\n "station_m"').replace('"centreline_m"', '\n "centreline_m"').replace('"heading_rad": [', '\n "heading_rad": [') + "\n")
    for x in segs:
        print(f'{x["id"]:22s} L={x["length_m"]:7.1f} t={x["nominal_duration_s"]:6.1f} Rmin={x["min_radius_m"]:6.1f} '
              f'g={x["max_abs_grade"]:.3f} vmin={min(x["speed_mps"]):.1f}', x["structures"])
