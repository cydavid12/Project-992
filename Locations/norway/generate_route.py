"""Deterministic Norway route solver. Pure numpy. `python3 generate_route.py` rewrites route.json.

Each segment is a curvature profile (piecewise linear in arc length, zero at both ends) solved so that
the integrated path lands exactly on the shared node pose. Joins therefore match in position, tangent,
grade and curvature by construction; validate() checks it again on the written data.

Frame: metres, Z up, +Y forward at entry. Heading h is counter-clockwise from +Y: tangent = (-sin h, cos h).
Curvature > 0 turns left. Bank > 0 lowers the right-hand edge. The polyline is the road centreline (yellow line).
Lanes, links and barriers follow World/ROAD_API.md. At the two link-tunnel joins there is a single lane and the car sits on
the control line, so the first frame puts the rear axle at exactly (0, 0, 0); elsewhere it sits LANE/2 to the right.
"""
import json, math, os
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
LANE, SHOULDER, WATER_Z, STEP = 3.5, 0.75, -14.0, 10.0
KMH = 1 / 3.6

# name: x, y, z, heading, grade, speed m/s
NODES = {
    "E":  (0, 0, 0, 0.0, 0.0, 22.2),
    "J0": (60, 620, -1, -0.15, -0.01, 60 * KMH),
    "J1": (150, 1650, -6, 0.0, -0.01, 50 * KMH),
    "JB": (365, 2230, -8.5, -0.05, 0.0, 40 * KMH),
    "JA": (-950, 2290, -9.5, 0.0, 0.0, 50 * KMH),
    "J2":  (140, 2900, -6, 0.0, 0.02, 40 * KMH),
    "J3": (-60, 3850, 38, 0.30, 0.03, 50 * KMH),
    "JR": (-1500, 3100, 56, math.pi, -0.01, 60 * KMH),
    "JS": (-1340, 1800, 36, math.pi + 0.30, -0.02, 60 * KMH),
    "X":  (-560, 5450, 44, 0.30, 0.0, 22.2),
}

# id, district, from, to, limit km/h, soft via points (x, y, z)
SEGMENTS = [
    ("nor-a0-arrival", "A", "E", "J0", 80, [(6, 260, 0), (32, 440, 0)]),
    ("nor-a1-granite", "A", "J0", "J1", 60, [(85, 880, 3), (35, 1130, 5), (85, 1400, 0)]),
    ("nor-a2-cove", "A", "J0", "J1", 60, [(190, 880, -7), (265, 1130, -10), (220, 1400, -9)]),
    ("nor-b1-bridges", "B", "J1", "JB", 50, [(190, 1830, -8), (290, 2020, -7)]),
    ("nor-b2-village", "B", "JB", "J2", 40, [(375, 2420, -10), (270, 2640, -8)]),
    ("nor-alt1-inlet-south", "ALT", "J1", "JA", 50, [(60, 1880, -8), (-200, 2030, -10), (-520, 2050, -10), (-780, 2080, -10)]),
    ("nor-alt2-inlet-north", "ALT", "JA", "J2", 50, [(-800, 2480, -10), (-520, 2520, -10), (-200, 2530, -10), (40, 2670, -8)]),
    ("nor-c1-waterfall", "C", "J2", "J3", 60, [(190, 3150, 0), (110, 3400, 12), (60, 3620, 25)]),
    ("nor-c2-bore", "C", "J3", "X", 80, [(-210, 4280, 44), (-310, 4650, 46), (-440, 5050, 44.5)]),
    ("nor-r1-pass", "C", "J3", "JR", 60, [(-250, 4110, 46), (-650, 4240, 54), (-1100, 4060, 58), (-1410, 3650, 59)]),
    ("nor-r2-lake", "A", "JR", "JS", 60, [(-1450, 2700, 52), (-1500, 2250, 45)]),
    ("nor-r3-descent", "A", "JS", "J0", 60, [(-1130, 1250, 26), (-800, 700, 16), (-420, 330, 8), (-90, 320, 2)]),
]
SUCCESSORS = {
    "nor-a0-arrival": ["nor-a1-granite", "nor-a2-cove"],
    "nor-a1-granite": ["nor-b1-bridges", "nor-alt1-inlet-south"],
    "nor-a2-cove": ["nor-b1-bridges", "nor-alt1-inlet-south"],
    "nor-b1-bridges": ["nor-b2-village"],
    "nor-b2-village": ["nor-c1-waterfall"],
    "nor-alt1-inlet-south": ["nor-alt2-inlet-north"],
    "nor-alt2-inlet-north": ["nor-c1-waterfall"],
    "nor-c1-waterfall": ["nor-r1-pass", "nor-c2-bore"],
    "nor-c2-bore": [],
    "nor-r1-pass": ["nor-r2-lake"],
    "nor-r2-lake": ["nor-r3-descent"],
    "nor-r3-descent": ["nor-a1-granite", "nor-a2-cove"],
}
LEAD = {"E": 130.0, "X": 130.0}  # straight, level run at a link join (the road module needs 120 m)
END_STRAIGHT = 40.0  # straight, constant-grade run at every other join
MIN_RADIUS, MAX_GRADE, LAT_ACC, LON_ACC, G = 110.0, 0.085, 2.0, 0.8, 9.81


def _integrate(kn, L, h0, p0, n=600):
    """Path from curvature knots. Simpson-accurate enough at n=600 for sub-millimetre closure."""
    s = np.linspace(0, L, n + 1)
    k = np.interp(s, np.linspace(END_STRAIGHT, L - END_STRAIGHT, len(kn) + 2), np.concatenate([[0], kn, [0]]))
    ds = L / n
    h = h0 + np.concatenate([[0], np.cumsum((k[1:] + k[:-1]) * ds / 2)])
    hm = (h[1:] + h[:-1]) / 2
    x = p0[0] + np.concatenate([[0], np.cumsum(-np.sin(hm)) * ds])
    y = p0[1] + np.concatenate([[0], np.cumsum(np.cos(hm)) * ds])
    return s, k, h, x, y


def solve_plan(a, b, via):
    pts = np.array([a[:2]] + [v[:2] for v in via] + [b[:2]], float)
    chord = np.linalg.norm(np.diff(pts, axis=0), axis=1)
    L, h1 = chord.sum() * 1.02, b[3]
    # unwrap the end heading along the via polyline so loops turn the intended way
    d = np.diff(pts, axis=0)
    ph = np.unwrap(np.concatenate([[a[3]], np.arctan2(-d[:, 0], d[:, 1])]))
    h1 += 2 * math.pi * round((ph[-1] - h1) / (2 * math.pi))
    nk = max(8, int(L / 60))
    q = np.concatenate([np.full(nk, (h1 - a[3]) / L), [L]])

    frac = np.cumsum(chord)[:-1] / chord.sum()

    def resid(q, w_end, nearest):
        s, k, h, x, y = _integrate(q[:-1], q[-1], a[3], a)
        r = [w_end * (x[-1] - b[0]), w_end * (y[-1] - b[1]), w_end * 300 * (h[-1] - h1)]
        for v, t in zip(via, frac):  # by station first, so the path cannot wind; then by nearest approach
            d2 = (x - v[0]) ** 2 + (y - v[1]) ** 2
            i = int(np.argmin(d2)) if nearest else int(round(t * (len(s) - 1)))
            r.append(0.2 * math.sqrt(d2[i] + 1e-9))
        kk = np.concatenate([[0], q[:-1], [0]])
        return np.concatenate([r, 500 * np.diff(kk), 60 * kk, 3e3 * np.maximum(np.abs(kk) - 1 / 150, 0)])

    def jac(f, q):
        r0 = f(q); J = np.empty((len(r0), len(q)))
        for i in range(len(q)):
            e = 1e-6 if i < len(q) - 1 else 1e-2
            p = q.copy(); p[i] += e; J[:, i] = (f(p) - r0) / e
        return r0, J

    lam = 1e-2
    for w, nearest in ((0.05, False), (0.2, False), (1.0, True)):
        f = lambda q: resid(q, w, nearest)
        for _ in range(40):
            r, J = jac(f, q)
            S = np.diag(np.maximum((J * J).sum(0), 1e-12))
            step = np.linalg.solve(J.T @ J + lam * S, -J.T @ r)
            if np.sum(f(q + step) ** 2) < np.sum(r ** 2):
                q = q + step; lam = max(lam / 4, 1e-9)
            else:
                lam *= 6
            if np.abs(step[:-1]).max() < 1e-9:
                break
    # exact closure at the final integration resolution: minimum-norm Newton on the three end constraints
    n = int(round(q[-1] / STEP)); m = max(1, round(1500 / n))
    scale = np.concatenate([np.full(nk, 1e-3), [5.0]])
    end = lambda q: (lambda o: np.array([o[3][-1] - b[0], o[4][-1] - b[1], 300 * (o[2][-1] - h1)]))(_integrate(q[:-1], q[-1], a[3], a, n * m))
    for _ in range(12):
        r, J = jac(end, q)
        if np.abs(r).max() < 1e-8:
            break
        q = q - scale * (np.linalg.pinv(J * scale) @ r)
    assert np.abs(end(q)).max() < 1e-6, "plan solve did not close"
    assert q[-1] < 1.12 * chord.sum(), "path wound into a loop"
    return q, n, m


def solve_profile(s, a, b, via, x, y):
    """Minimum-jerk grade line: passes softly near the via heights, exact height, grade and zero vertical curvature at ends."""
    n, ds = len(s), s[1] - s[0]
    D3 = np.zeros((n - 3, n))
    for i in range(n - 3):
        D3[i, i:i + 4] = (-1, 3, -3, 1)
    rows, rhs = [], []
    e = lambda i: np.eye(1, n, i % n)[0]
    for i, z, g in ((0, a[2], a[4]), (n - 1, b[2], b[4])):
        d = 1 if i == 0 else -1
        for m in range(5):  # end five samples collinear -> tangent and vertical curvature both match
            rows.append(e(i + d * m)); rhs.append(z + d * m * ds * g)
    A = D3.T @ D3 * (40 / ds) ** 5
    c = np.zeros(n)
    for v in via:
        i = int(np.argmin((x - v[0]) ** 2 + (y - v[1]) ** 2))
        A[i, i] += 1.0; c[i] += v[2]
    C = np.array(rows); K = np.block([[A, C.T], [C, np.zeros((10, 10))]])
    return np.linalg.solve(K + 1e-12 * np.eye(n + 10), np.concatenate([c, rhs]))[:n]


def speed_profile(s, k, limit, v0, v1):
    v = np.minimum(limit, np.sqrt(LAT_ACC / np.maximum(np.abs(k), 1e-6)))
    v[0], v[-1] = min(v[0], v0), min(v[-1], v1)
    assert abs(v[0] - v0) < 1e-6 and abs(v[-1] - v1) < 1e-6
    for i in range(1, len(v)):
        v[i] = min(v[i], math.sqrt(v[i - 1] ** 2 + 2 * LON_ACC * (s[i] - s[i - 1])))
    for i in range(len(v) - 2, -1, -1):
        v[i] = min(v[i], math.sqrt(v[i + 1] ** 2 + 2 * LON_ACC * (s[i + 1] - s[i])))
    return v


MOUTH_IN, MOUTH_OUT = 300.0, 230.0  # stations of the two link-tunnel mouths


def lanes(sid, L):
    """Left to right as the driver sees them. The oncoming lane has its own bore, so it closes to zero before each link mouth."""
    on, ego = LANE, LANE
    if sid == "nor-a0-arrival":
        on = [[0, 0.0], [MOUTH_IN + 25, 0.0], [MOUTH_IN + 115, LANE], [round(L, 1), LANE]]
    elif sid == "nor-c2-bore":
        on = [[0, LANE], [60, LANE], [MOUTH_OUT - 20, 0.0], [round(L, 1), 0.0]]
    return [{"id": "L1", "width": on, "dir": -1, "use": 0.35}, {"id": "R1", "width": ego, "dir": 1, "use": 0.5}]


def at_link(node):
    return node in LEAD


def solve_segment(row):
    sid, district, na, nb, kmh, via = row
    a, b = NODES[na], NODES[nb]
    step = lambda p, d: (p[0] - d * math.sin(p[3]), p[1] + d * math.cos(p[3]), p[2] + d * p[4], *p[3:])
    la, lb = LEAD.get(na, 0.0), LEAD.get(nb, 0.0)
    a2, b2 = step(a, la), step(b, -lb)
    q, n, m = solve_plan(a2, b2, via)
    s, k, h, x, y = _integrate(q[:-1], q[-1], a[3], a2, n * m)
    s, k, h, x, y = (u[::m] for u in (s, k, h, x, y))
    z = solve_profile(s, a2, b2, via, x, y)
    s = s + la
    if la:
        t = np.arange(0, la - 1, STEP)
        s, k, h = np.r_[t, s], np.r_[t * 0, k], np.r_[t * 0 + a[3], h]
        x, y, z = np.r_[a[0] - t * math.sin(a[3]), x], np.r_[a[1] + t * math.cos(a[3]), y], np.r_[t * 0 + a[2], z]
    if lb:
        t = np.arange(STEP, lb + 1, STEP)
        s, k, h = np.r_[s, s[-1] + t], np.r_[k, t * 0], np.r_[h, t * 0 + h[-1]]
        x, y, z = np.r_[x, b2[0] - t * math.sin(b[3])], np.r_[y, b2[1] + t * math.cos(b[3])], np.r_[z, t * 0 + b[2]]
    grade = np.gradient(z, s); grade[0], grade[-1] = a[4], b[4]
    v = speed_profile(s, k, kmh * KMH, a[5], b[5])
    # superelevation carries 45 percent of the cornering load, at most 6 percent; zero at joins because curvature is
    bank = -np.sign(k) * np.minimum(0.06, 0.45 * v ** 2 * np.abs(k) / G)
    return dict(id=sid, district=district, nodes=[na, nb], limit=kmh * KMH, s=s, k=k, h=h, x=x, y=y, z=z,
                grade=grade, bank=bank, v=v)


def features(g):
    """Stationed features [type, s0, s1, attributes]. Water crossings come from terrain, checked in validate_site.py."""
    L = float(g["s"][-1]); sid = g["id"]; F = []
    add = lambda t, a, b, **k: F.append(dict(type=t, s0=round(a, 1), s1=round(b, 1), **k))
    refl = lambda a, b, d0, d1, side="both": add("reflectors", a, b, spacing_start=d0, spacing_end=d1, side=side)
    if sid == "nor-a0-arrival":
        add("tunnel", 0, MOUTH_IN, role="link_in", lining_start="shared", lining_end="sprayed granite", acoustic="bore")
        refl(MOUTH_IN, L, 50, 50); add("guardrail", MOUTH_IN + 15, L - 60, side="right")
        add("splitter", MOUTH_IN, MOUTH_IN + 115, side="left", use="nose between the car's bore and the separate oncoming bore")
        add("junction", L - 60, L, kind="merge", other="nor-r3-descent")
    elif sid == "nor-a1-granite":
        add("junction", 0, 60, kind="fork", other="nor-a2-cove")
        add("rock_cut", 110, L - 160, side="left", height=17, rock="granite"); add("guardrail", 80, L - 70, side="right"); refl(60, L, 50, 25)
        add("junction", L - 60, L, kind="merge", other="nor-a2-cove")
    elif sid == "nor-a2-cove":
        add("junction", 0, 60, kind="fork", other="nor-a1-granite")
        add("beach", 420, 700, side="right"); add("layby", 560, 610, side="right", width=7.0, use="parked boat trailer, 3 m clear of the edge line"); refl(60, L, 50, 40)
        add("guardrail", 90, 400, side="right"); add("guardrail", 720, L - 70, side="right")
    elif sid == "nor-b1-bridges":
        add("junction", 0, 60, kind="fork", other="nor-alt1-inlet-south")
        add("guardrail", 60, L, side="both"); refl(0, L, 50, 40)
    elif sid == "nor-b2-village":
        add("village", 60, 330, side="both"); refl(330, L, 50, 50); add("junction", L - 60, L, kind="merge", other="nor-alt2-inlet-north")
        add("street_lamps", 70, 330, side="left", spacing=42)
    elif sid == "nor-alt1-inlet-south":
        add("junction", 0, 60, kind="fork", other="nor-b1-bridges"); add("rock_cut", 260, 620, side="left", height=7, rock="granite"); refl(60, L, 40, 40); add("guardrail", 160, L - 40, side="right")
    elif sid == "nor-alt2-inlet-north":
        refl(0, L, 40, 40); add("guardrail", 60, L - 70, side="right"); add("junction", L - 60, L, kind="merge", other="nor-b2-village")
    elif sid == "nor-c1-waterfall":
        refl(0, L, 50, 40); add("guardrail", 40, L - 60, side="right"); add("rock_cut", 160, 470, side="left", height=13, rock="granite")
        add("waterfall", 500, 640, side="left", height=140, spray_radius=45); add("junction", L - 60, L, kind="fork", other="nor-r1-pass")
    elif sid == "nor-c2-bore":
        add("junction", 0, 60, kind="fork", other="nor-r1-pass"); refl(0, MOUTH_OUT, 40, 40)
        add("splitter", 90, MOUTH_OUT, side="left", use="nose between the car's bore and the separate oncoming bore")
        add("tunnel", MOUTH_OUT, L, role="link_out", lining_start="sprayed granite", lining_end="rough basalt", acoustic="bore",
            rock_blend=[[MOUTH_OUT, 0.0], [round(L * .55, 1), 0.15], [round(L - 90, 1), 1.0], [round(L, 1), 1.0]])
        refl(MOUTH_OUT, L, 40, 12)
        add("fans", MOUTH_OUT + 110, L - 150, spacing=280)
    elif sid == "nor-r1-pass":
        add("junction", 0, 60, kind="fork", other="nor-c2-bore"); refl(0, L, 50, 50); add("snow_poles", 200, L, spacing=30); add("guardrail", 60, 420, side="right")
    elif sid == "nor-r2-lake":
        refl(0, L, 50, 50); add("snow_poles", 0, L, spacing=30); add("lake", 300, 1050, side="left")
    elif sid == "nor-r3-descent":
        refl(0, L, 50, 50); add("guardrail", 300, L - 80, side="right"); add("junction", L - 60, L, kind="merge", other="nor-a0-arrival")
    return F


CAMERA = {"frame": "vehicle (rear axle on road, +Y forward, +X right)", "position": [0.0, -7.4, 1.95], "target": [0.0, 6.0, 1.05],
          "focal_length_mm": 35.0, "sensor_width_mm": 36.0, "roll": 0.0,
          "status": "provisional: the shared chase camera replaces this; every node uses the same value, so joins stay continuous"}


def pose(g, i):
    end = 0 if i == 0 else 1
    node = g["nodes"][end]
    h, gr = float(g["h"][i]), float(g["grade"][i])
    u = 0.0 if at_link(node) else LANE / 2
    x, y, z = float(g["x"][i]) + u * math.cos(h), float(g["y"][i]) + u * math.sin(h), float(g["z"][i])
    return {"node": node, "lane": "R1", "direction": "forward", "ego_u": u, "position": [round(c, 4) for c in (x, y, z)],
            "heading": round(math.remainder(h, 2 * math.pi), 6),
            "tangent": [round(float(c), 6) for c in np.array([-math.sin(h), math.cos(h), gr]) / math.hypot(1, gr)],
            "grade": round(gr, 5), "curvature": 0.0, "bank": 0.0, "speed": round(float(g["v"][i]), 4), "camera": "route.camera"}


def road_fields(sid, F):
    """Derive the World/road.py inputs from the features, so there is one source for both."""
    out = {"barriers": [], "tunnels": []}
    for f in F:
        if f["type"] == "guardrail":
            for side in (["left", "right"] if f["side"] == "both" else [f["side"]]):
                out["barriers"].append({"type": "wbeam", "side": side, "s0": f["s0"], "s1": f["s1"], "sink": True})
        elif f["type"] == "tunnel":
            t = {"id": sid + "-link", "role": f["role"], "s0": f["s0"], "s1": f["s1"], "portal": "hood", "portal_material": "concrete"}
            t.update({"from": "nocturne", "to": "norway"} if f["role"] == "link_in" else {"from": "norway", "to": "iceland"})
            out["tunnels"].append(t)
    return out


def to_json(g):
    r = lambda a, n: [round(float(v), n) for v in a]
    s, v, sid = g["s"], g["v"], g["id"]
    L, F = float(s[-1]), features(g)
    dur = float(np.sum(np.diff(s) * 2 / (v[1:] + v[:-1])))
    pts = [[round(float(a), 4) for a in p] for p in zip(g["x"], g["y"], g["z"])]
    idx = np.unique(np.r_[0, 2, 4, np.round(np.linspace(4, len(s) - 5, max(2, int((L - 80) / 30) + 1))).astype(int), len(s) - 3, len(s) - 1])
    return {"id": sid, "district": g["district"], "allowed_successors": SUCCESSORS[sid], "length": round(L, 4), "duration": round(dur, 3),
            "min_radius": round(float(1 / np.abs(g["k"]).max()), 1), "max_grade": round(float(np.abs(g["grade"]).max()), 4),
            "traffic_side": "right", "lanes": lanes(sid, L), "ego_lane": "R1", "shoulder": {"left": SHOULDER, "right": SHOULDER},
            "speed_limit": round(g["limit"], 4), "surface": "asphalt_worn", "marking_style": "no", "posts": {"type": "eu", "spacing": 50},
            "edges": {"left": {"kerb": "none", "verge": 1.5}, "right": {"kerb": "none", "verge": 1.5}},
            "control_points": [pts[i] for i in idx], "bank": [[round(float(s[i]), 3), round(float(g["bank"][i]), 5)] for i in idx],
            **road_fields(sid, F), "entry": pose(g, 0), "exit": pose(g, -1), "features": F,
            "samples": {"s": r(s, 3), "centreline": pts, "heading": r(g["h"], 6), "curvature": r(g["k"], 7), "grade": r(g["grade"], 5), "target_speed": r(v, 3)}}


def solve_all():
    return [solve_segment(r) for r in SEGMENTS]


def validate(doc):
    segs = {s["id"]: s for s in doc["segments"]}
    for s in segs.values():
        p = np.array(s["samples"]["centreline"])
        assert np.isfinite(p).all()
        assert s["min_radius"] >= MIN_RADIUS, (s["id"], "radius", s["min_radius"])
        assert s["max_grade"] <= MAX_GRADE, (s["id"], "grade", s["max_grade"])
        step = np.linalg.norm(np.diff(p[:, :2], axis=0), axis=1)
        assert abs(step - np.diff(s["samples"]["s"])).max() < 0.02, (s["id"], "spacing")
        assert all(0 <= f["s0"] < f["s1"] <= s["length"] + 0.06 for f in s["features"]), (s["id"], "features")
        for t in s["allowed_successors"]:
            a, b = s["exit"], segs[t]["entry"]
            assert a["node"] == b["node"]
            assert np.abs(np.subtract(a["position"], b["position"])).max() < 1e-3, (s["id"], t)
            assert np.abs(np.subtract(a["tangent"], b["tangent"])).max() < 1e-4, (s["id"], t)
            assert abs(a["grade"] - b["grade"]) < 1e-6 and abs(a["speed"] - b["speed"]) < 1e-3
    return True


if __name__ == "__main__":
    segs = solve_all()
    doc = {"schema": 1, "location": "norway", "units": "m", "polyline": "control line; the travel lane centre is ego_u to its right",
           "conventions": {"heading": "counter-clockwise from +Y", "curvature": "positive turns left", "bank": "positive lowers the right-hand edge",
                           "interpolation": "cubic through equally spaced stations", "water_z": WATER_Z},
           "generator": "generate_route.py", "camera": CAMERA,
           "segments": [to_json(g) for g in segs]}
    validate(doc)
    with open(os.path.join(HERE, "route.json"), "w") as f:
        f.write(json.dumps(doc).replace('{"id": "nor-', '\n{"id": "nor-'))
    for s in doc["segments"]:
        print(f'{s["id"]:22s} L={s["length"]:7.1f} T={s["duration"]:6.1f} Rmin={s["min_radius"]:6.1f} grade={s["max_grade"]:.3f} v={min(s["samples"]["target_speed"]):.1f}-{max(s["samples"]["target_speed"]):.1f}')
