"""Deterministic Nocturne route compiler (no bpy). Writes route.json.

    python3 generate_route.py

World frame: metres, Z up, +Y north. yaw is CCW about +Z, yaw 0 faces +Y, tangent = (-sin yaw, cos yaw).
curvature > 0 turns left. bank is rotation about the forward axis, positive = right side down.
Each segment is a polygon whose corners become clothoid-arc-clothoid fillets, so every node has zero
curvature and zero bank, and joins match exactly in position, tangent and grade.
The path is the centre of the ego lane (outermost right lane); lane offsets are relative to it, + = right.
"""
import json, math, os
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
G = 9.80665
STEP = 5.0

# node: x, y, z, grade, speed m/s   (tangent comes from the first/last polygon edges and is asserted equal)
NODES = {
    "N_IN": (40, -700, -8, 0.0, 19.0), "P1": (0, 0, 4, 0.0, 11.0),
    "A2": (0, 480, 4, 0.0, 11.0),
    "A3": (170, 1420, 4, 0.0, 11.0), "B1": (-560, 1800, 5, 0.0, 11.0), "B2": (-400, 2230, 5, 0.0, 13.0),
    "B3": (700, 2130, 5, 0.0, 12.0), "C1": (1400, 2520, 36, 0.025, 15.0), "C2": (1400, 3600, 36, -0.025, 16.0),
    "C3": (400, 4150, 6, 0.0, 11.0), "C4": (-560, 4000, 6, 0.0, 11.0), "D1": (-1250, 1300, 6, 0.0, 13.0),
    "N_OUT": (-1000, 5500, 24, 0.0, 19.0),
}

D4 = {"profile": "D4", "divided": True, "median_m": 2.0, "right_shoulder_m": 1.0,
      "lanes": [{"id": "R1", "offset_m": 0.0, "width_m": 3.4, "direction": 1, "ego": True},
                {"id": "R2", "offset_m": -3.4, "width_m": 3.4, "direction": 1, "ego": False},
                {"id": "L2", "offset_m": -8.8, "width_m": 3.4, "direction": -1, "ego": False},
                {"id": "L1", "offset_m": -12.2, "width_m": 3.4, "direction": -1, "ego": False}],
      "road_centre_offset_m": -6.1, "sidewalk_m": 3.5}
S2 = {"profile": "S2", "divided": False, "median_m": 0.0, "right_shoulder_m": 0.6,
      "lanes": [{"id": "R1", "offset_m": 0.0, "width_m": 3.4, "direction": 1, "ego": True},
                {"id": "L1", "offset_m": -3.4, "width_m": 3.4, "direction": -1, "ego": False}],
      "road_centre_offset_m": -1.7, "sidewalk_m": 3.2}

# id, from, to, district, group, profile, limit, corners [(x, y, R)], z knots [(fraction, z)], acoustic, lighting band
SEG = [
    ("noc_in_venthall", "N_IN", "P1", "A", "entry", S2, 22.222, [(40, -500, 420), (0, -300, 420)], [(.42, -7.5), (.86, 4)],
     "tiled_tunnel>brick_hall>street", "tunnel"),
    ("noc_a_ironrails", "P1", "A2", "A", "main", S2, 13.889, [], [], "under_iron_trestle", "street"),
    ("noc_a_courthouse", "A2", "A3", "A", "main", S2, 13.889, [(0, 650, 32), (170, 690, 36)], [], "stone_square", "street"),
    ("noc_a_courtback", "A2", "A3", "A", "alternate", S2, 13.889, [(0, 585, 28), (345, 605, 30), (345, 1190, 45), (170, 1290, 45)], [],
     "narrow_street", "street"),
    ("noc_a_siding", "A3", "B1", "A", "main", D4, 13.889, [(170, 1560, 60), (-330, 1800, 110)], [], "street_and_viaduct", "street"),
    ("noc_b_westquay", "B1", "B2", "B", "main", D4, 16.667, [(-960, 1800, 60), (-960, 2230, 60)], [], "open_riverside", "street"),
    ("noc_b_embankment", "B2", "B3", "B", "main", D4, 16.667, [(150, 2230, 130), (400, 2130, 130)], [], "open_riverside", "street"),
    ("noc_b_newspaper", "B1", "B3", "B", "alternate", D4, 13.889, [(-760, 1800, 40), (-760, 1965, 40), (400, 1965, 70), (520, 2130, 60)],
     [(.45, 6.5)], "narrow_street", "street"),
    ("noc_c_approach", "B3", "C1", "C", "main", D4, 16.667, [(1400, 2130, 130)], [(.12, 5.6)], "open_viaduct", "bridge"),
    ("noc_c_bridge", "C1", "C2", "C", "main", D4, 19.444, [], [], "steel_bridge_over_water", "bridge"),
    ("noc_c_descent", "C2", "C3", "C", "main", D4, 16.667, [(1400, 4150, 130)], [(.62, 7.5)], "open_viaduct", "bridge"),
    ("noc_c_warehouses", "C3", "C4", "C", "main", D4, 13.889, [(170, 4150, 110), (-180, 4000, 110)], [], "warehouse_canyon", "street"),
    ("noc_c_oldquay", "C3", "C4", "C", "alternate", D4, 13.889, [(235, 4150, 45), (115, 3860, 45), (-250, 3860, 60), (-400, 4000, 60)],
     [(.5, 4.5)], "open_riverside", "street"),
    ("noc_r_tidegate", "C4", "D1", "C", "return", D4, 16.667, [(-1250, 4000, 90)], [(.3, 7), (.48, 13), (.66, 13), (.86, 6.5)],
     "arched_viaduct_over_water", "bridge"),
    ("noc_r_southwall", "D1", "P1", "A", "return", D4, 16.667, [(-1250, -160, 80), (0, -160, 45)], [(.4, 5), (.8, 4)], "street", "street"),
    ("noc_r_lanternhill", "D1", "P1", "A", "return_alternate", S2, 13.889, [(-1250, 1040, 60), (-560, 960, 45), (-560, -90, 40), (0, -90, 34)],
     [(.4, 19), (.55, 20), (.86, 4.5)], "narrow_street", "street"),
    ("noc_r_eastwall", "B3", "P1", "B", "return", D4, 16.667, [(840, 2130, 60), (840, -230, 80), (0, -230, 50)], [(.4, 9), (.8, 4)],
     "street", "street"),
    # knot at .92 keeps the last ~120 m dead level for the Norway join agreed with w14
    ("noc_out_rockcut", "C4", "N_OUT", "C", "departure", S2, 22.222, [(-900, 4000, 110), (-1000, 4650, 420)], [(.3, 7), (.92, 24)],
     "warehouse_street>rock_cut>rock_tunnel", "rock_cut"),
]
# Bore section agreed with Norway (w14); lane and shoulder taper to it over the last 200 m.
NORWAY_JOIN = {"type": "two_way_bore", "lane_width_m": 3.5, "ego_lane_offset_from_road_centre_m": 1.75, "speed_mps": 19.0,
               "clear_width_m": 9.6, "crown_m": 6.2, "straight_level_last_m": 60, "taper_length_m": 200, "bank_rad": 0.0,
               "curvature_1pm": 0.0, "surface_wetness": 0.2, "precipitation_in_bore": False,
               "lining": "exposed dark rock changing to cast concrete before the join", "agreed_with": "w14-norway"}


def _corner(theta, R, Ls):
    """Dense local fillet (starts at origin along +x, turns left by theta). Returns xy, heading, curvature, s."""
    Ls = min(Ls, 0.95 * R * theta)
    La = R * theta - Ls
    L = 2 * Ls + La
    n = max(200, int(L / 0.05))
    s = np.linspace(0, L, n + 1)
    k = np.interp(s, [0, Ls, Ls + La, L], [0, 1 / R, 1 / R, 0])
    ds = L / n
    h = np.concatenate([[0], np.cumsum((k[1:] + k[:-1]) / 2 * ds)])
    h *= theta / h[-1]
    m = (h[1:] + h[:-1]) / 2
    x = np.concatenate([[0], np.cumsum(np.cos(m) * ds)])
    y = np.concatenate([[0], np.cumsum(np.sin(m) * ds)])
    T = x[-1] - y[-1] / math.tan(theta)
    return x, y, h, k, s, T


def plan_curve(pts, radii, v):
    """Polygon to dense arrays s, x, y, yaw, curvature."""
    P = [np.array(p, float) for p in pts]
    d = [(b - a) for a, b in zip(P, P[1:])]
    ln = [float(np.linalg.norm(e)) for e in d]
    u = [e / l for e, l in zip(d, ln)]
    used = [0.0] * len(d)
    S, X, Y, H, K = [], [], [], [], []
    pos, s0 = P[0], 0.0

    def line(to):
        nonlocal pos, s0
        L = float(np.linalg.norm(to - pos))
        n = max(2, int(L / 0.5) + 1)
        t = np.linspace(0, 1, n)
        dr = (to - pos) / L
        S.extend(s0 + t * L); X.extend(pos[0] + t * (to - pos)[0]); Y.extend(pos[1] + t * (to - pos)[1])
        H.extend([math.atan2(-dr[0], dr[1])] * n); K.extend([0.0] * n)
        pos, s0 = to, s0 + L

    for i, R in enumerate(radii):
        a, b = u[i], u[i + 1]
        cr, dt = a[0] * b[1] - a[1] * b[0], float(a @ b)
        th = math.atan2(abs(cr), dt)
        sg = 1 if cr > 0 else -1
        vc = min(v, math.sqrt(2.0 * R))
        x, y, h, k, s, T = _corner(th, R, max(12.0, vc ** 3 / (0.6 * R)))
        used[i] += T; used[i + 1] += T
        assert used[i] < ln[i], f"fillets overlap on edge {i} ({ln[i]:.0f} m, need {used[i]:.0f}) of {pts}"
        line(P[i + 1] - a * T)
        nrm = np.array([-a[1], a[0]]) * sg
        X.extend(pos[0] + x * a[0] + y * nrm[0]); Y.extend(pos[1] + x * a[1] + y * nrm[1])
        base = math.atan2(-a[0], a[1])
        H.extend(base + sg * h); K.extend(sg * k); S.extend(s0 + s)
        s0 += float(s[-1]); pos = P[i + 1] + b * T
    assert used[-1] < ln[-1], f"fillets overlap on last edge of {pts}"
    line(P[-1])
    S, X, Y, H, K = map(np.array, (S, X, Y, H, K))
    keep = np.concatenate([[True], np.diff(S) > 1e-6])
    return S[keep], X[keep], Y[keep], np.unwrap(H[keep]), K[keep]


def hermite(kn_s, kn_z, kn_g, s):
    i = np.clip(np.searchsorted(kn_s, s, side="right") - 1, 0, len(kn_s) - 2)
    a, b = kn_s[i], kn_s[i + 1]
    h = b - a; t = (s - a) / h
    z0, z1, g0, g1 = kn_z[i], kn_z[i + 1], kn_g[i] * h, kn_g[i + 1] * h
    z = (2*t**3-3*t**2+1)*z0 + (t**3-2*t**2+t)*g0 + (-2*t**3+3*t**2)*z1 + (t**3-t**2)*g1
    g = ((6*t**2-6*t)*z0 + (3*t**2-4*t+1)*g0 + (6*t-6*t**2)*z1 + (3*t**2-2*t)*g1) / h
    return z, g


def vertical(n0, n1, knots, L, s):
    ks = np.array([0.] + [f * L for f, _ in knots] + [L])
    kz = np.array([n0[2]] + [z for _, z in knots] + [n1[2]], float)
    d = np.diff(kz) / np.diff(ks)
    g = np.zeros(len(ks)); g[0], g[-1] = n0[3], n1[3]
    for i in range(1, len(ks) - 1):       # monotone (harmonic) interior slopes: no overshoot
        g[i] = 0 if d[i-1] * d[i] <= 0 else 2 * d[i-1] * d[i] / (d[i-1] + d[i])
    return hermite(ks, kz, g, s)


def speeds(s, k, v0, v1, limit):
    v = np.minimum(limit * 0.97, np.sqrt(2.0 / np.maximum(np.abs(k), 1e-6)))
    v[0], v[-1] = v0, v1
    ds = np.diff(s)
    for i in range(len(ds)):
        v[i+1] = min(v[i+1], math.sqrt(v[i]**2 + 2 * 0.8 * ds[i]))
    for i in range(len(ds) - 1, -1, -1):
        v[i] = min(v[i], math.sqrt(v[i+1]**2 + 2 * 1.1 * ds[i]))
    assert abs(v[0] - v0) < .02 and abs(v[-1] - v1) < .02, (v[0], v0, v[-1], v1)
    return v


def compile_segment(row):
    sid, a, b, dist, grp, prof, lim, corners, knots, ac, band = row
    n0, n1 = NODES[a], NODES[b]
    pts = [n0[:2]] + [c[:2] for c in corners] + [n1[:2]]
    S, X, Y, H, K = plan_curve(pts, [c[2] for c in corners], lim)
    L = float(S[-1])
    s = np.linspace(0, L, max(2, round(L / STEP) + 1))
    x, y, h, k = (np.interp(s, S, q) for q in (X, Y, H, K))
    z, g = vertical(n0, n1, knots, L, s)
    v = speeds(s, k, n0[4], n1[4], lim)
    bank = np.clip(-0.35 * v**2 * k / G, -0.04, 0.04)
    return dict(row=row, L=L, s=s, x=x, y=y, z=z, yaw=h, k=k, g=g, v=v, bank=bank,
                T=float(np.sum(np.diff(s) * 2 / (v[1:] + v[:-1]))))


def compile_all():
    return {r[0]: compile_segment(r) for r in SEG}


def successors():
    return {r[0]: [q[0] for q in SEG if q[1] == r[2]] for r in SEG}


def pose(c, i):
    """Entry (i=0) or exit (i=-1) record."""
    prof = c["row"][5]
    f = lambda q, n=4: round(float(q[i]), n) + 0.0
    yaw, g = float(c["yaw"][i]), float(c["g"][i])
    hyp = math.sqrt(1 + g * g)
    t = [-math.sin(yaw) / hyp, math.cos(yaw) / hyp, g / hyp]
    p = [f(c["x"]), f(c["y"]), f(c["z"])]
    back, up = 6.4, 1.32
    cam = [p[0] - t[0] * back, p[1] - t[1] * back, p[2] - t[2] * back + up]
    return {"node": c["row"][1 if i == 0 else 2], "lane": "R1", "direction": 1, "position": p, "yaw_rad": round(yaw, 6) + 0.0,
            "tangent": [round(q, 6) + 0.0 for q in t], "curvature_1pm": 0.0, "grade": round(g, 5) + 0.0, "bank_rad": 0.0, "speed_mps": f(c["v"], 3),
            "camera": {"frame": "world", "position": [round(q, 4) for q in cam], "look_dir": [round(q, 6) + 0.0 for q in t],
                       "focal_mm": 50.0, "sensor_width_mm": 36.0, "status": "provisional default chase view; the shared camera rig overrides"},
            "acoustic_zone": c["row"][9].split(">")[0 if i == 0 else -1], "lanes_open": [l["id"] for l in prof["lanes"]]}


def column(q, n):
    return [round(float(w), n) + 0.0 for w in q]


def build():
    C, suc = compile_all(), successors()
    out = {"schema_version": 1, "location": "nocturne", "generator": "Locations/nocturne/generate_route.py", "render_status": "unrendered",
           "conventions": {"units": "m, s, rad, m/s", "axes": "Z up, +Y north; yaw CCW from +Y; tangent (-sin yaw, cos yaw)",
                           "path": "centre of ego lane R1; lane offset + = right", "curvature": "+ = left", "bank": "about forward axis, + = right side down",
                           "interpolation": "cubic Hermite in arc length using the per-point yaw and grade", "point_spacing_m": "about 5",
                           "cross_section_changes": "D4 and S2 meet only at signal junctions; the lanes added or dropped are left of the ego lane, which stays continuous"},
           "traffic_side": "right", "cross_sections": {"D4": D4, "S2": S2},
           "nodes": {k: {"position": list(v[:3]), "grade": v[3], "speed_mps": v[4]} for k, v in NODES.items()},
           "departure_join": NORWAY_JOIN, "segments": []}
    for sid, c in C.items():
        r = c["row"]; kmax = float(np.max(np.abs(c["k"])))
        out["segments"].append({
            "id": sid, "district": r[3], "route_group": r[4], "from_node": r[1], "to_node": r[2], "allowed_successors": suc[sid],
            "length_m": round(c["L"], 3), "duration_s": round(c["T"], 2), "speed_limit_mps": r[6],
            "min_radius_m": round(1 / kmax, 1) if kmax > 1e-6 else None, "max_abs_grade": round(float(np.max(np.abs(c["g"]))), 4),
            "cross_section": r[5]["profile"], "lanes": r[5]["lanes"], "right_shoulder_m": r[5]["right_shoulder_m"],
            "acoustic_zones": r[9].split(">"), "lighting_band": r[10],
            "entry": pose(c, 0), "exit": pose(c, -1),
            "centreline": [column(p, 3) for p in zip(c["x"], c["y"], c["z"])],
            "profile": {"s_m": column(c["s"], 2), "yaw_rad": column(c["yaw"], 5), "curvature_1pm": column(c["k"], 6),
                        "grade": column(c["g"], 5), "bank_rad": column(c["bank"], 5), "speed_mps": column(c["v"], 2)}})
    return out, C


def check(C):
    """Joins, limits and physical separation. Raises on any violation; returns grade-separated crossings."""
    ends = {}
    for sid, c in C.items():
        for i, n in ((0, c["row"][1]), (-1, c["row"][2])):
            q = np.array([c["x"][i], c["y"][i], c["z"][i], math.cos(c["yaw"][i]), math.sin(c["yaw"][i]), c["g"][i], c["v"][i]])
            ref = ends.setdefault(n, (sid, q))
            assert np.allclose(q, ref[1], atol=1e-3), (n, sid, ref[0], q - ref[1])
        assert np.max(np.abs(c["g"])) < 0.066, (sid, "grade", np.max(np.abs(c["g"])))
        assert np.max(c["v"]) <= c["row"][6] + 1e-6, sid
        assert np.max(np.abs(np.diff(c["yaw"]))) < 0.35, sid
    o = C["noc_out_rockcut"]; tail = o["s"] > o["L"] - 60
    assert np.ptp(o["z"][tail]) < 1e-6 and np.max(np.abs(o["k"][tail])) == 0, "Norway join must be straight and level"
    ids, near = list(C), []
    for i, a in enumerate(ids):
        for b in ids[i+1:]:
            ca, cb = C[a], C[b]
            D = np.hypot(ca["x"][:, None] - cb["x"][None], ca["y"][:, None] - cb["y"][None])
            shared = {ca["row"][1], ca["row"][2]} & {cb["row"][1], cb["row"][2]}
            mask = np.ones_like(D, bool)
            for n in shared:           # ignore merges and diverges around a common node
                ea, eb = (np.hypot(c["x"] - NODES[n][0], c["y"] - NODES[n][1]) < 420 for c in (ca, cb))
                mask &= ~(ea[:, None] & eb[None])
            D = np.where(mask, D, 1e9)
            if D.min() < 26:
                p, q = np.unravel_index(D.argmin(), D.shape)
                near.append((a, b, round(float(D.min()), 1), round(float(ca["z"][p] - cb["z"][q]), 1)))
    bad = [n for n in near if abs(n[3]) <= 6.5]
    assert not bad, bad
    return near


if __name__ == "__main__":
    data, C = build()
    for q in data["segments"]:
        print(f'{q["id"]:20s} {q["length_m"]:8.1f} m {q["duration_s"]:7.1f} s Rmin {q["min_radius_m"]} grade {q["max_abs_grade"]}')
    print("grade-separated crossings", check(C))
    with open(os.path.join(HERE, "route.json"), "w") as f:
        json.dump(data, f, separators=(",", ":"), allow_nan=False)
