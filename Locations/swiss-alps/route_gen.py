"""Swiss Alps route generator (pure numpy). Writes route.json. Deterministic.

Pack frame: metres, Z up. +Y is compass SOUTH, +X is WEST (right when driving south).
Follows World/ROAD_API.md. INTERNAL arrays here use heading clockwise-positive and kappa right-positive (convenient
for the plan solver); route.json exports the World convention: yaw counter-clockwise-positive, curvature left-positive.
Link joins use the shared section: 120 m straight and level, one lane, ego at u = 0, 22.2 m/s.
Plan = straights joined by clothoid-arc-clothoid; every segment joint sits on a straight, so curvature
and bank are exactly 0 at joints while position, heading and grade are shared node values.
"""
import json, math, os
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
DS = 1.0
LANE = 3.5
ONCOMING_OPEN, ONCOMING_CLOSE = (262, 330), (640, 712)   # stations in the link segments
G = 9.81
WHEELBASE = 2.457
S = math.pi  # heading for -Y

# name: x, y, z, heading, grade, speed
NODES = {
    "entry": (0, 0, 0.0, 0.0, 0.0, 22.2),
    "J1": (0, 900, 16.0, 0.0, 0.020, 16.0),
    "J2": (0, 2150, 50.0, 0.0, 0.045, 15.0),
    "JB": (-340, 2700, 137.0, math.atan2(-600, 200), 0.060, 14.0),
    "J3": (-760, 4250, 270.0, 0.0, 0.045, 16.0),
    "J4": (-930, 5300, 291.0, 0.0, -0.025, 17.0),
    "J5": (-2250, 4300, 208.0, S, -0.045, 19.0),
    "J6": (-2250, 2300, 104.0, S, -0.040, 19.0),
    "exit": (-890, 6500, 266.0, 0.0, 0.0, 22.2),
}

# vertices: (x, y, radius, spiral length[, z])
SEGS = {
    "a1-arrival-gallery": dict(frm="entry", to="J1", district="A", limit=22.2,
        v=[(0, 330, 260, 40), (42, 530, 200, 40), (0, 715, 260, 40)],
        structures=[("tunnel", 0, 260), ("gallery", 282, 606, "right")]),
    "a2-reservoir-gallery": dict(frm="J1", to="J2", district="A", limit=22.2,
        v=[(0, 1040, 180, 40), (65, 1290, 160, 40), (-20, 1620, 170, 40), (0, 1930, 200, 40)],
        structures=[("gallery", 230, 830, "right")]),
    "b1-lower-switchbacks": dict(frm="J2", to="JB", district="B", limit=16.7,
        v=[(0, 2330, 38, 22), (-620, 2440, 17, 16), (-40, 2600, 17, 16)], structures=[]),
    "b2-upper-switchbacks": dict(frm="JB", to="J3", district="B", limit=16.7,
        v=[(-640, 2800, 17, 16), (-60, 2990, 17, 16), (-760, 3190, 45, 26), (-830, 3500, 150, 40),
           (-760, 3860, 160, 40)], structures=[]),
    "b-alt-village": dict(frm="J2", to="J3", district="B", limit=16.7, alternate=True,
        v=[(0, 2400, 120, 30), (90, 2700, 110, 30, 79), (75, 3060, 130, 30, 88), (60, 3440, 32, 20, 101),
           (520, 3560, 17, 16), (-330, 3700, 17, 16), (500, 3870, 17, 16), (-760, 4085, 40, 24)],
        structures=[("village", 560, 900), ("covered_bridge", 1010, 1038)]),
    "c1-sunny-saddle": dict(frm="J3", to="J4", district="C", limit=22.2,
        v=[(-760, 4480, 130, 40), (-930, 4850, 150, 40, 294)], structures=[]),
    "d1-saddle-descent": dict(frm="J4", to="J5", district="C", limit=22.2,
        v=[(-930, 5430, 42, 26), (-1500, 5550, 120, 40), (-2050, 5250, 90, 36), (-2250, 4750, 130, 40)],
        structures=[]),
    "d2-valley-run": dict(frm="J5", to="J6", district="C", limit=22.2,
        v=[(-2250, 4080, 240, 50), (-2330, 3650, 220, 50), (-2290, 3000, 260, 50), (-2250, 2600, 260, 50)],
        structures=[]),
    "d2-alt-larch-bends": dict(frm="J5", to="J6", district="C", limit=19.4, alternate=True,
        v=[(-2250, 4120, 60, 26), (-1980, 3820, 55, 26), (-2120, 3480, 60, 26), (-1900, 3150, 55, 26),
           (-2100, 2830, 60, 26), (-2250, 2560, 70, 26)], structures=[]),
    "d3-return-shelf": dict(frm="J6", to="J1", district="A", limit=22.2,
        v=[(-2250, 1500, 150, 40), (-2040, 900, 140, 40), (-1500, 520, 130, 40), (-620, 620, 190, 40),
           (0, 760, 48, 28)], structures=[]),
    "x1-southbound-tunnel": dict(frm="J4", to="exit", district="C", limit=22.2,
        v=[(-930, 5520, 220, 40), (-890, 5760, 220, 40)], structures=[("tunnel", 720, None)]),
}
# valley-side guard rails (world lateral convention: right = driver's right)
BARRIERS = {
    "a1-arrival-gallery": [{"type": "wbeam", "side": "right", "s0": 612, "s1": 895}],
    "a2-reservoir-gallery": [{"type": "wbeam", "side": "right", "s0": 5, "s1": 224}, {"type": "wbeam", "side": "right", "s0": 836, "s1": 1262}],
    "b1-lower-switchbacks": [{"type": "wbeam", "side": "right", "s0": 5, "s1": 150}],
    "b-alt-village": [{"type": "wbeam", "side": "right", "s0": 5, "s1": 500}],
    "d1-saddle-descent": [{"type": "timber", "side": "right", "s0": 900, "s1": 1300}],
    "d3-return-shelf": [{"type": "wbeam", "side": "right", "s0": 1500, "s1": 2300}],
}
SUCC = {}
for k, d in SEGS.items():
    SUCC[k] = [n for n, e in SEGS.items() if e["frm"] == d["to"]]


def _fillet(dh, R, Ls):
    """Local clothoid-arc-clothoid with total heading change |dh|. Returns kappa(s) samples and tangent length."""
    a = abs(dh)
    if Ls / R > a:            # not enough angle for a full arc: shorten spirals
        Ls = 0.9 * a * R
    La = a * R - Ls
    L = 2 * Ls + La
    n = max(200, int(L * 10))
    s = np.linspace(0, L, n + 1)
    k = np.minimum(1.0, np.minimum(s, L - s) / Ls) / R
    h = np.concatenate([[0], np.cumsum((k[1:] + k[:-1]) / 2 * np.diff(s))])
    h *= a / h[-1]
    hm = (h[1:] + h[:-1]) / 2
    x = np.concatenate([[0], np.cumsum(np.cos(hm) * np.diff(s))])
    y = np.concatenate([[0], np.cumsum(np.sin(hm) * np.diff(s))])
    T = x[-1] - y[-1] / math.tan(a)
    return s, k, h, T, L, x, y


def _spline(xs, ys, g0, g1):
    """Clamped C2 cubic spline (no scipy so Blender's Python can import this)."""
    xs, ys = np.array(xs, float), np.array(ys, float)
    n = len(xs); h = np.diff(xs); A = np.zeros((n, n)); b = np.zeros(n)
    A[0, 0] = A[-1, -1] = 1; b[0], b[-1] = g0, g1
    for i in range(1, n - 1):
        A[i, i-1], A[i, i], A[i, i+1] = 1/h[i-1], 2/h[i-1] + 2/h[i], 1/h[i]
        b[i] = 3*((ys[i]-ys[i-1])/h[i-1]**2 + (ys[i+1]-ys[i])/h[i]**2)
    m = np.linalg.solve(A, b)

    def f(s):
        i = np.clip(np.searchsorted(xs, s, "right") - 1, 0, n - 2)
        t = (s - xs[i]) / h[i]
        z = (2*t**3-3*t**2+1)*ys[i] + (t**3-2*t**2+t)*h[i]*m[i] + (-2*t**3+3*t**2)*ys[i+1] + (t**3-t**2)*h[i]*m[i+1]
        g = ((6*t*t-6*t)*(ys[i]-ys[i+1]))/h[i] + (3*t*t-4*t+1)*m[i] + (3*t*t-2*t)*m[i+1]
        return z, g
    return f


def solve(name):
    """Dense centreline for one segment: dict of arrays s,x,y,z,heading,kappa,grade,bank,widen,v,t."""
    d = SEGS[name]; n0, n1 = NODES[d["frm"]], NODES[d["to"]]
    P = [np.array(n0[:2], float)] + [np.array(v[:2], float) for v in d["v"]] + [np.array(n1[:2], float)]
    hd = [math.atan2(*(b - a)) for a, b in zip(P[:-1], P[1:])]
    wrap = lambda a: (a + math.pi) % (2 * math.pi) - math.pi
    assert abs(wrap(hd[0] - n0[3])) < 1e-9 and abs(wrap(hd[-1] - n1[3])) < 1e-9, name + " joint not on tangent"
    X, Y, H, K, SS = [], [], [], [], []
    sacc, pos, prevT = 0.0, P[0], 0.0
    c0, c1 = (130.0 if d["frm"] == "entry" else 46.0), (130.0 if d["to"] == "exit" else 46.0)  # constant-grade ends
    zk = [(c0, n0[2] + c0*n0[4])]
    def add(s, x, y, h, k):
        SS.append(s); X.append(x); Y.append(y); H.append(h); K.append(k)
    h_un = hd[0]
    for i, v in enumerate(d["v"]):
        leg = np.linalg.norm(P[i+1] - P[i]); dh = wrap(hd[i+1] - hd[i]); sg = math.copysign(1, dh)
        s, k, h, T, L, x, y = _fillet(dh, v[2], v[3])
        st = leg - T - prevT
        assert st > 4, f"{name} vertex {i}: straight {st:.1f} m"
        u = np.array([math.sin(h_un), math.cos(h_un)]); r = np.array([u[1], -u[0]])
        m = max(2, int(st * 4)); q = np.linspace(0, st, m)[:-1]
        add(sacc + q, pos[0] + u[0]*q, pos[1] + u[1]*q, np.full(m-1, h_un), np.zeros(m-1))
        p1 = P[i+1] - u * T
        add((sacc + st + s)[:-1], (p1[0] + u[0]*x + r[0]*y*sg)[:-1], (p1[1] + u[1]*x + r[1]*y*sg)[:-1],
            (h_un + sg*h)[:-1], (sg*k)[:-1])
        if len(v) > 4:
            zk.append((sacc + st + L/2, v[4]))
        sacc += st + L; h_un += dh; prevT = T
        u = np.array([math.sin(h_un), math.cos(h_un)]); pos = P[i+1] + u * T
    st = np.linalg.norm(P[-1] - pos); u = np.array([math.sin(h_un), math.cos(h_un)])
    assert st > 4 and np.dot(P[-1] - pos, u) > 0, f"{name} last straight"
    q = np.linspace(0, st, int(st*4)+2)
    add(sacc + q, pos[0]+u[0]*q, pos[1]+u[1]*q, np.full(len(q), h_un), np.zeros(len(q)))
    SS, X, Y, H, K = map(np.concatenate, (SS, X, Y, H, K))
    L = SS[-1]; s = np.linspace(0, L, int(round(L / DS)) + 1)
    x, y, h, k = (np.interp(s, SS, a) for a in (X, Y, H, K))
    k[0] = k[-1] = 0.0
    x[-1], y[-1] = P[-1]
    zk.append((L - c1, n1[2] - c1*n1[4])); z, g = _spline(*zip(*zk), n0[4], n1[4])(np.clip(s, c0, L - c1))
    z = z + np.minimum(s - c0, 0)*n0[4] + np.maximum(s - (L - c1), 0)*n1[4]
    assert np.abs(k[s < min(c0, 120)]).max() == 0 and np.abs(k[s > L - min(c1, 120)]).max() == 0, name + " joint straight too short"
    # speed: posted limit, village limit, lateral comfort, then longitudinal passes
    lim = np.full(len(s), d["limit"])
    for q in d["structures"]:
        if q[0] == "village":
            lim[(s > q[1]-40) & (s < q[2]+40)] = 8.3
        if q[0] == "covered_bridge":
            lim[(s > q[1]-25) & (s < q[2]+15)] = 7.5
    v = np.minimum(lim, np.sqrt(2.9 / np.maximum(np.abs(k), 1e-5)))
    v[0], v[-1] = n0[5], n1[5]
    ds = s[1]
    for i in range(1, len(v)):      v[i] = min(v[i], math.sqrt(v[i-1]**2 + 2*1.9*ds))
    for i in range(len(v)-2, -1, -1): v[i] = min(v[i], math.sqrt(v[i+1]**2 + 2*2.0*ds))
    assert abs(v[0]-n0[5]) < 1e-6 and abs(v[-1]-n1[5]) < 1e-6, f"{name} node speed unreachable {v[0]} {v[-1]}"
    t = np.concatenate([[0], np.cumsum(ds / ((v[1:] + v[:-1]) / 2))])
    bank = np.arctan(np.clip(0.55 * v*v*k / G, -0.065, 0.065))          # + = right edge low
    bank = np.convolve(np.pad(bank, 10, mode="edge"), np.ones(21)/21, "valid")
    w = np.minimum(1.0, np.linspace(0, L, len(s))/25) * np.minimum(1.0, (L-s)/25)
    bank *= w
    widen = np.clip(20.0 * np.abs(k), 0, 1.3); widen[np.abs(k) < 1/90] = 0   # per lane, hairpins only
    widen = np.convolve(np.pad(widen, 12, mode="edge"), np.ones(25)/25, "valid")
    wl = LANE + widen; wr = LANE + widen                                       # oncoming lane closes before a link mouth
    ez = lambda a, b: (lambda q: q*q*(3 - 2*q))(np.clip((s - a)/(b - a), 0, 1))
    if d["frm"] == "entry": wl *= ez(ONCOMING_OPEN[0], ONCOMING_OPEN[1])
    if d["to"] == "exit":   wl *= 1 - ez(ONCOMING_CLOSE[0], ONCOMING_CLOSE[1])
    return dict(s=s, x=x, y=y, z=z, heading=h, kappa=k, grade=g, bank=bank, widen=widen, wl=wl, wr=wr, limit=lim, v=v, t=t)


def ego_track(p):
    """Rear-axle path in the right lane, plus the kinematic front axle and steering. Origin = rear axle."""
    off = p["wl"]/2      # u = 0 is the middle of the total lane width
    hx, hy = np.sin(p["heading"]), np.cos(p["heading"])
    x, y = p["x"] + hy*off, p["y"] - hx*off
    ke = p["kappa"] / (1 - p["kappa"]*off)
    return dict(x=x, y=y, z=p["z"] - off*np.tan(p["bank"]), kappa=ke, steer=np.arctan(WHEELBASE*ke),
                front_x=x + hx*WHEELBASE, front_y=y + hy*WHEELBASE)


def pose(node):
    x, y, z, h, g, v = NODES[node]
    link = node in ("entry", "exit"); off = 0.0 if link else LANE/2
    yaw = (-h + math.pi) % (2*math.pi) - math.pi
    if abs(yaw + math.pi) < 1e-9: yaw = math.pi
    r = lambda a: [round(float(q), 4) for q in a]
    return {"node": node, "lane": "R1", "direction": 1, "centreline_position": r((x, y, z)),
            "position": r((x + off*math.cos(h), y - off*math.sin(h), z)),
            "tangent": [round(float(q), 7) + 0.0 for q in (math.sin(h), math.cos(h), g)],
            "yaw": round(yaw, 6), "curvature": 0.0, "grade": g, "bank": 0.0, "speed": v,
            "camera": {"frame": "car", "position": [0.0, -5.9, 1.62], "look_at": [0.0, 1.6, 0.86], "focal_length_mm": 40,
                       "sensor_width_mm": 36, "status": "default chase pose; Motion owns the final camera"},
            "acoustic_zone": "tunnel" if link else "open", "traffic_continuity": "clear" if link else "carry",
            "surface": {"wet": 0.15, "precipitation": 0.0} if link else {"wet": "weather", "precipitation": "weather"},
            "car_wetness_range": [0.0, 0.6], "car_snow_range": [0.0, 1.0]}


def seams(a, b, pitch=12.0):
    return [round(float(q), 2) for q in np.arange(a + pitch, b - 1, pitch)]


def main():
    out, info = [], {}
    for name, d in SEGS.items():
        p = solve(name); L = p["s"][-1]; e = ego_track(p)
        # control points: 25-32 m on straights, about 8 m in hairpins, neighbour gaps within 2:1, 3 collinear at each end
        n = len(p["s"]) - 1; e1 = (60, 120) if d["frm"] == "entry" else (23, 46); e2 = (60, 120) if d["to"] == "exit" else (23, 46)
        idx = [0, e1[0], e1[1]]
        want = np.clip(0.14/np.maximum(np.array([np.abs(p["kappa"][max(j-14, 0):j+15]).max() for j in range(n+1)]), 1e-4), 8, 32)
        end = n - e2[1]; gap = 23.0
        while end - idx[-1] > 1:
            gap = min(want[idx[-1]], gap*1.5); q = int(gap); rem = end - idx[-1]
            if rem < 2*q: q = rem if rem <= 1.3*q else (rem + 1)//2
            idx.append(idx[-1] + max(q, 1))
        idx += [n - e2[0], n]
        i = np.array(idx); R = lambda a, n=4: [round(float(q), n) for q in a]
        st = []
        for q in d["structures"]:
            b = L if q[2] is None else q[2]
            r = {"type": q[0], "from_s": q[1], "to_s": round(float(b), 2)}
            if q[0] == "gallery":
                r.update(open_side=q[3], clear_width_m=9.4, clear_height_m=5.2, column_pitch_m=6.0, seams_s=seams(q[1], b))
            if q[0] == "tunnel":
                r.update(seams_s=seams(q[1], b, 15.0), precipitation=0, profile="World/tunnel.py link section")
            st.append(r)
        kap = np.abs(p["kappa"]).max()
        def keys(w):        # reduce an evenly sampled width curve to keyframes
            if np.ptp(w) < 1e-6: return round(float(w[0]), 3)
            j = [0] + [m for m in range(4, len(w)-1, 4) if abs(w[m]-w[m-4]) > 1e-3 or abs(w[min(m+4, len(w)-1)]-w[m]) > 1e-3] + [len(w)-1]
            return [[round(float(p["s"][m]), 2), round(float(w[m]), 3)] for m in j]
        zig = [m for m in range(len(p["s"])) if abs(p["kappa"][m]) > 1/30]
        seg = {
            "id": name, "district": d["district"], "alternate": d.get("alternate", False), "route_group": "alps-" + d["district"].lower(),
            "source": f"recipe.py:build(segment='{name}')", "length_m": round(float(L), 3), "duration_s": round(float(p["t"][-1]), 3),
            "from_node": d["frm"], "to_node": d["to"], "allowed_successors": SUCC[name],
            "next_location": None if SUCC[name] else "amalfi",
            "traffic_side": "right", "ego_lane": "R1",
            "lanes": [{"id": "L1", "width": keys(p["wl"]), "dir": -1, "use": 0.7}, {"id": "R1", "width": keys(p["wr"]), "dir": 1, "use": 0.8}],
            "shoulder": {"left": 0.5, "right": 0.6}, "bank": keys(p["bank"]) if np.ptp(p["bank"]) > 0 else 0.0,
            "speed_limit": d["limit"], "surface": "asphalt_worn", "marking_style": "ch",
            "posts": {"type": "snow_pole", "spacing": 25}, "seed": 1000 + len(out),
            "edges": {"left": {"gutter": 0.3, "kerb": "none", "verge": 1.5}, "right": {"gutter": 0.3, "kerb": "none", "verge": 1.5}},
            "min_radius_centreline_m": round(1/kap, 2), "max_abs_grade": round(float(np.abs(p["grade"]).max()), 4),
            "max_abs_steer_rad": round(float(np.abs(e["steer"]).max()), 4),
            "entry": pose(d["frm"]), "exit": pose(d["to"]), "structures": st,
            "control_points": [[round(float(p[c][j]), 4) for c in "xyz"] for j in i],
            "profile": {"s": R(p["s"][i], 3), "yaw": R(-p["heading"][i], 6), "curvature": R(-p["kappa"][i], 6),
                        "grade": R(p["grade"][i], 5), "bank": R(p["bank"][i], 5), "ego_u": R(p["wl"][i]/2, 3),
                        "limit_mps": R(p["limit"][i], 2), "speed_mps": R(p["v"][i], 3), "time_s": R(p["t"][i], 3),
                        "ego_steer_rad": R(-e["steer"][i], 5)},
        }
        # hairpins: list and stone parapet on the outside
        hp, bar = [], [dict(b) for b in BARRIERS.get(name, [])]
        for m in zig:
            if hp and m - hp[-1][1] <= 5: hp[-1][1] = m
            else: hp.append([m, m])
        seg["hairpins"] = [{"s0": int(a), "s1": int(b), "turn": "right" if p["kappa"][(a+b)//2] > 0 else "left"} for a, b in hp if b - a > 20]
        bar += [{"type": "stone", "side": "left" if q["turn"] == "right" else "right", "s0": q["s0"] - 8, "s1": q["s1"] + 8} for q in seg["hairpins"]]
        seg["barriers"] = bar
        if d["frm"] == "entry": seg["tunnels"] = [{"id": "alps-in", "role": "link_in", "s1": 260, "from": "iceland", "to": "swiss-alps", "portal": "headwall"}]
        if d["to"] == "exit": seg["tunnels"] = [{"id": "alps-out", "role": "link_out", "s0": 720, "from": "swiss-alps", "to": "amalfi", "portal": "headwall"}]
        for q in d["structures"]:
            if q[0] == "covered_bridge":
                j0 = int(q[1]); seg["bridges"] = [{"type": "beam", "s0": q[1], "s1": q[2], "ground": round(float(p["z"][j0]) - 5.5, 2), "rail": None}]
        out.append(seg)
        info[name] = (L, p["t"][-1])
    doc = {"schema": 1, "schema_version": 1, "location": "swiss-alps", "units": "m", "traffic_side": "right", "generated_by": "route_gen.py",
           "conventions": "World/ROAD_API.md: s plan arc length, u + right of driver, yaw 0 = +Y and counter-clockwise positive, curvature left positive, bank + = right side lower",
           "frame": {"up": "Z", "north_deg": 180, "plus_y": "south", "plus_x": "west", "z0_elevation_m_asl": 1690,
             "ego_origin": "road surface under rear axle; the lane path is the REAR-axle path, front axle = rear + 2.457 m along yaw"},
           "seam_rule": "each seam triggers the front axle at ego s = seam - 2.457, then the rear axle at ego s = seam",
           "link_join": {"speed": 22.2, "grade": 0.0, "straight_level_m": 120, "ego_u": 0.0,
             "snow_on_body": "carried by snow_state.py; nothing resets at the join",
             "exit_to_next": "p_next = Rz(-yaw_exit) * (p - centreline_position_exit)"},
           "nodes": {n: pose(n) for n in NODES}, "segments": out}
    with open(os.path.join(HERE, "route.json"), "w") as f:
        json.dump(doc, f, separators=(",", ":"), allow_nan=False)
    return info


if __name__ == "__main__":
    for k, (l, t) in main().items():
        print(f"{k:24s} {l:8.1f} m {t:7.1f} s  avg {l/t*3.6:.0f} km/h")
