"""Miami road network generator (agent 13). Plain Python + numpy; writes route.json.

Local frame: metres, x east, y north, z up, water surface z = 0. Heading is the
mathematical angle (0 = east, counter-clockwise positive). Curvature is positive
to the left. Bank is positive with the right-hand side low. Output follows
World/ROAD_API.md; fields it does not define are extensions read by recipe.py.

Every node has zero curvature, zero grade and zero bank, so all joins match in
position, tangent, grade and curvature by construction; check() verifies it.
"""
import json, math, os
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
DS = 1.0                      # integration step
G = 9.81
A_LAT, A_ACC, A_BRK = 1.9, 1.2, 1.7

# Lane sets, left to right as the driver sees them: (id, width, dir, use). R1 is always the
# car's lane. The reference line (control points) is the middle of the total width, as World/ROAD_API.md asks.
W = 3.65
XS = {
 "tunnel":       [("R2", W, 1, .7), ("R1", W, 1, .8)],
 "causeway":     [("R3", W, 1, .6), ("R2", W, 1, .7), ("R1", W, 1, .8)],
 "causeway_aux": [("R3", W, 1, .6), ("R2", W, 1, .7), ("R1", W, 1, .8), ("X1", W, 1, .4)],
 "ramp":         [("R1", 4.5, 1, .8)],
 "street":       [("L1", 3.3, -1, .6), ("R1", 3.3, 1, .7)],
 "boulevard":    [("R2", 3.3, 1, .6), ("R1", 3.3, 1, .7), ("BUS", 3.5, 1, .7)],
 "avenue":       [("R2", 3.3, 1, .6), ("R1", 3.3, 1, .7)],
 "canal":        [("L1", 3.2, -1, .4), ("R1", 3.2, 1, .4)],
 "wide":         [("R4", W, 1, .5), ("R3", W, 1, .7), ("R2", W, 1, .7), ("R1", W, 1, .8)],
 "flyover":      [("R2", W, 1, .5), ("R1", W, 1, .7)],
}
LANE_ORDER = ["L1", "R4", "R3", "R2", "R1", "X1", "BUS"]
SHOULDER = {"tunnel": (.75, .75), "causeway": (1.2, 3.0), "causeway_aux": (1.2, 3.0), "ramp": (1.2, 2.4), "street": (.5, 1.0),
            "boulevard": (.4, .4), "avenue": (.4, .6), "canal": (.6, .6), "wide": (1.8, 3.0), "flyover": (1.2, 2.4)}
NOKERB = {"kerb": "none", "verge": 1.0}
EDGES = {
 "street":    {"left": {"gutter": .3, "kerb": "barrier", "path": 1.8}, "right": {"gutter": .3, "kerb": "barrier", "path": 2.4}},
 "boulevard": {"left": {"gutter": .3, "kerb": "barrier", "path": 0}, "right": {"gutter": .3, "kerb": "barrier", "path": 7.6}},
 "avenue":    {"left": {"gutter": .3, "kerb": "barrier", "path": 0}, "right": {"gutter": .3, "kerb": "barrier", "path": 5.9}},
 "canal":     {"left": {"gutter": .3, "kerb": "mountable", "path": 1.8}, "right": {"gutter": 0, "kerb": "flush", "path": 1.8}},
}
# Oncoming carriageway beyond a median, built as a second road parallel to this one.
OPPOSING = {"causeway": dict(lanes=3, width=W, median=.8), "causeway_aux": dict(lanes=3, width=W, median=.8),
            "boulevard": dict(lanes=2, width=3.3, median=4.2), "avenue": dict(lanes=2, width=3.3, median=2.6),
            "wide": dict(lanes=4, width=W, median=1.2)}
# Raised path zones beyond the right kerb: buffer, protected cycle track, pavement (metres).
PATH_ZONES = {"boulevard": [("planted_buffer", .9), ("cycle_track", 2.2), ("pavement", 4.5)],
              "avenue": [("planted_buffer", .9), ("cycle_track", 2.0), ("pavement", 3.0)]}

LINK_V = 22.2                 # World/ROAD_API.md LINK speed
# name: speed, cross-section
NODES = {
 "ENTRY": (LINK_V, "tunnel"), "A0": (20.0, "causeway"), "A1": (20.0, "causeway"),
 "A2": (13.4, "causeway"),    "B0": (11.0, "street"),   "B1": (10.5, "boulevard"),
 "B2": (10.5, "boulevard"),   "K1": (10.0, "canal"),    "C0": (11.0, "avenue"),
 "C1": (20.0, "wide"),        "C2": (20.0, "wide"),     "EXIT": (LINK_V, "tunnel"),
}
END = 45.0                    # straight, level length at each end of every segment
BL = (45.0, 125.0)            # cross-section change happens between these distances from each end

SEGS = [
 # id, from, to, district, section, limit, primitives, z knots (metres from start; negative = from end)
 ("mia-a0-tunnel-emergence", "ENTRY", "A0", "A", "tunnel", 22.35, [("line", 1300)],
   [(0, -12), (400, -12), (1060, 4.5), (-0., 4.5)]),
 ("mia-a1-bay-causeway", "A0", "A1", "A", "causeway_aux", 22.35,
   [("line", 260), ("turn", 30, 800, 120), ("line", 330)], [(0, 4.5), (-0., 4.5)]),
 ("mia-a2-high-span", "A1", "A2", "A", "causeway", 22.35,
   [("line", 300), ("turn", -60, 480, 100), ("line", 440)], [(0, 4.5), (45, 4.5), (601, 20), (1060, 10), (-0., 10)]),
 ("mia-b0-curved-ramp", "A2", "B0", "B", "ramp", 13.4,
   [("line", 45), ("shift", 3.65, 80), ("line", 5), ("turn", -240, 78, 45), ("line", 250)], [(0, 10), (50, 10), (-90, 2), (-0., 2)]),
 ("mia-b1-beach-approach", "B0", "B1", "B", "boulevard", 11.2,
   [("line", 60), ("turn", -60, 90, 25), ("line", 220), ("turn", 60, 90, 25), ("line", 220)], [(0, 2), (-0., 2)]),
 ("mia-b2-deco-boulevard", "B1", "B2", "B", "boulevard", 11.2,
   [("line", 300), ("turn", 4, 900, 30), ("line", 120), ("turn", -4, 900, 30), ("line", 260)], [(0, 2), (-0., 2)]),
 ("mia-b3-avenue-west", "B2", "C0", "B", "avenue", 13.4,
   [("line", 60), ("turn", 90, 17, 10), ("line", 620)], [(0, 2), (320, 2), (445, 3.6), (570, 2), (-0., 2)]),
 ("mia-k1-canal-south", "B0", "K1", "ALT", "canal", 11.2,
   [("line", 110), ("turn", 25, 120, 25), ("line", 170), ("turn", -25, 120, 25), ("line", 330)], [(0, 2), (-0., 2)]),
 ("mia-k2-canal-north", "K1", "C0", "ALT", "canal", 11.2,
   [("line", 260), ("turn", -18, 140, 25), ("line", 120), ("turn", 18, 140, 25), ("fill", 0), ("turn", 90, 17, 10), ("to",)],
   [(0, 2), (50, 2), (145, 4.2), (240, 2), (-0., 2)]),
 ("mia-c0-port-causeway", "C0", "C1", "C", "wide", 22.35,
   [("line", 330), ("turn", -8, 1200, 80), ("line", 260), ("turn", 8, 1200, 80), ("line", 330)], [(0, 2), (140, 2), (500, 5), (-0., 5)]),
 ("mia-c1-port-reach", "C1", "C2", "C", "wide", 22.35,
   [("line", 260), ("turn", 6, 1500, 80), ("line", 250), ("turn", -6, 1500, 80), ("line", 260)], [(0, 5), (-0., 5)]),
 ("mia-c2-cross-bay-flyover", "C1", "A0", "C", "flyover", 20.1,
   [("line", 45), ("shift", 3.65, 80), ("turn", -5, 600, 50), ("line", 260), ("turn", 5, 600, 50), ("line", 400), ("turn", 90, 220, 80),
    ("fill", 24), ("turn", 90, 220, 80), ("line", 240), ("to",)], [(0, 5), (50, 5), (430, 14), (1150, 14), (1650, 4.5), (-0., 4.5)]),
 ("mia-c3-port-tunnel", "C2", "EXIT", "C", "tunnel", 22.35, [("line", 1700)],
   [(0, 5), (50, 5), (810, -14), (-0., -14)]),
]
SUCC = {}
for _s in SEGS:
    SUCC[_s[0]] = [t[0] for t in SEGS if t[1] == _s[2]]


def curv_turn(deg, R, Lc):
    """clothoid / arc / clothoid curvature samples; exact total angle."""
    th = math.radians(abs(deg)); Lc = min(Lc, th * R)
    n = max(8, int(round((th * R + Lc) / DS))); L = th * R + Lc
    s = (np.arange(n) + .5) * L / n
    k = np.minimum(1, np.minimum(s / Lc, (L - s) / Lc)) / R
    k *= th / (k.sum() * L / n)
    return np.full(n, L / n), k * math.copysign(1, deg)


def integrate(p, h, ds, k):
    """Midpoint heading integration; returns points incl. start, headings."""
    dh = ds * k; H = h + np.concatenate([[0], np.cumsum(dh)]); m = H[:-1] + dh / 2
    c = ds * np.sinc(dh / 2 / np.pi)
    return np.stack([p[0] + np.concatenate([[0], np.cumsum(c * np.cos(m))]),
                     p[1] + np.concatenate([[0], np.cumsum(c * np.sin(m))])], 1), H


def hermite_to(p, h, q, h2):
    """Quintic G2 join with zero end curvature."""
    d = np.hypot(*(np.array(q) - p)); n = max(40, int(d / DS)); t = np.linspace(0, 1, n + 1)[:, None]
    a, b = d * np.array([math.cos(h), math.sin(h)]), d * np.array([math.cos(h2), math.sin(h2)])
    e = np.array(q) - p
    c3, c4, c5 = 10 * e - 6 * a - 4 * b, -15 * e + 8 * a + 7 * b, 6 * e - 3 * a - 3 * b
    P = p + a * t + c3 * t**3 + c4 * t**4 + c5 * t**5
    D = a + 3 * c3 * t**2 + 4 * c4 * t**3 + 5 * c5 * t**4
    D2 = 6 * c3 * t + 12 * c4 * t**2 + 20 * c5 * t**3
    k = (D[:, 0] * D2[:, 1] - D[:, 1] * D2[:, 0]) / np.hypot(D[:, 0], D[:, 1])**3
    return P, h + np.unwrap(np.arctan2(D[:, 1], D[:, 0])) - math.atan2(D[0, 1], D[0, 0]), k


def plan(prims, start, end):
    """Return P, H, K sampled about every metre. 'fill' is a line whose length makes
    the rest of the path reach a point just short of the end node; 'to' closes it."""
    def run(fill):
        P, H, K = [np.array(start[:2])[None]], [np.array([start[2]])], [np.zeros(1)]
        for pr in prims:
            p, h = P[-1][-1], H[-1][-1]
            if pr[0] == "to":
                if fill is None: break
                e = np.array([math.cos(end[2]), math.sin(end[2])]) * END
                a, b, c = hermite_to(p, h, np.array(end[:2]) - e, end[2])
                a = np.concatenate([a, a[-1] + e * np.linspace(0, 1, 46)[1:, None]]); b = np.append(b, np.full(45, b[-1])); c = np.append(c, np.zeros(45))
            elif pr[0] == "shift":      # sideways move to the right by pr[1] over pr[2] metres
                q = p + pr[2] * np.array([math.cos(h), math.sin(h)]) + pr[1] * np.array([math.sin(h), -math.cos(h)])
                a, b, c = hermite_to(p, h, q, h)
            else:
                if pr[0] == "turn": ds, k = curv_turn(*pr[1:])
                else:
                    L = fill if pr[0] == "fill" else pr[1]
                    if not L: continue
                    n = max(1, int(round(L / DS))); ds, k = np.full(n, L / n), np.zeros(n)
                a, b = integrate(p, h, ds, k); c = np.append((k[1:] + k[:-1]) / 2, 0)
                c = np.concatenate([[0], c])
            P.append(a[1:]); H.append(b[1:]); K.append(c[1:])
        return np.concatenate(P), np.concatenate(H), np.concatenate(K)
    i = next((n for n, p in enumerate(prims) if p[0] == "fill"), None)
    if i is None: return run(0)
    off = prims[i][1]; h = start[2] + sum(math.radians(p[1]) for p in prims[:i] if p[0] == "turn")
    P0 = run(None)[0][-1]          # with zero fill, before 'to'
    n = np.array([-math.sin(end[2]), math.cos(end[2])])   # normal of the final heading
    u = np.array([math.cos(h), math.sin(h)])
    fill = float(np.dot(np.array(end[:2]) - P0, n) / np.dot(u, n))
    fill -= off / np.dot(u, n)          # land the last turn `off` metres right of the end line
    assert fill > 0, ("fill", fill)
    return run(fill)


def elevation(s, knots):
    L = s[-1]; knots = [(L + f if math.copysign(1, f) < 0 else f, z) for f, z in knots]; z = np.zeros_like(s); g = np.zeros_like(s)
    for (f0, z0), (f1, z1) in zip(knots, knots[1:]):
        a, b = f0, f1; m = (s >= a - 1e-9) & (s <= b + 1e-9); t = (s[m] - a) / (b - a)
        z[m] = z0 + (z1 - z0) * t**3 * (10 - 15 * t + 6 * t * t)
        g[m] = (z1 - z0) / (b - a) * 30 * t**2 * (1 - t)**2
    return z, g


def speeds(s, k, limit, v0, v1):
    v = np.minimum((limit if max(v0, v1) > 21 else min(limit, 20.5)), np.sqrt(A_LAT / np.maximum(np.abs(k), 1e-6)))
    v[0], v[-1] = v0, v1; ds = np.diff(s)
    for i in range(1, len(v)): v[i] = min(v[i], math.sqrt(v[i-1]**2 + 2 * A_ACC * ds[i-1]))
    for i in range(len(v) - 2, -1, -1): v[i] = min(v[i], math.sqrt(v[i+1]**2 + 2 * A_BRK * ds[i]))
    return v


# Signals and stops. s < 0 means measured back from the segment end.
SIGNALS = {
 "mia-b1-beach-approach": [(-60, "signal", .45, [18, 34])],
 "mia-b2-deco-boulevard": [(330, "signal", .5, [20, 38]), (-40, "pedestrian_signal", .35, [14, 22])],
 "mia-b3-avenue-west": [(46, "left_turn_signal", .7, [16, 40]), (-90, "signal", .25, [16, 28])],
 "mia-k2-canal-north": [("junction", "signal", .6, [12, 26])],
}
FEATURES = {
 "mia-a0-tunnel-emergence": [("tunnel", 0, .43), ("trench", .43, .70), ("bridge", .72, 1)],
 "mia-a1-bay-causeway": [("bridge", 0, 1), ("on_ramp_right", .02, .22)],
 "mia-a2-high-span": [("bridge", 0, .86), ("navigation_span", .36, .50), ("abutment", .86, 1)],
 "mia-b0-curved-ramp": [("viaduct", 0, .55), ("embankment", .55, .80), ("underpass", .80, .95)],
 "mia-b1-beach-approach": [("street", 0, .55), ("deco_frontage_left", .55, 1), ("beach_right", .55, 1)],
 "mia-b2-deco-boulevard": [("deco_frontage_left", 0, 1), ("beach_right", 0, 1), ("median_palms", 0, 1)],
 "mia-b3-avenue-west": [("street", .12, .45), ("canal_bridge", .55, .70), ("street", .72, 1)],
 "mia-k1-canal-south": [("canal_right", .10, 1), ("houses_left", .08, 1), ("docks_right", .15, .95)],
 "mia-k2-canal-north": [("canal_right", 0, .8), ("canal_bridge", .10, .28), ("houses_left", .3, .85)],
 "mia-c0-port-causeway": [("shore", 0, .12), ("bridge", .14, 1), ("port_left", .5, 1)],
 "mia-c1-port-reach": [("bridge", 0, 1), ("port_left", 0, 1)],
 "mia-c2-cross-bay-flyover": [("bridge", .02, .80), ("causeway_fill", .80, .92), ("on_ramp_merge", .92, 1)],
 "mia-c3-port-tunnel": [("trench", .10, .24), ("tunnel", .24, 1), ("ventilation_chamber", .75, .83)],
}
CAMERA = {"rig": "shared_rear_chase", "provisional": True,
          "offset_car_frame_m": [0.0, -6.2, 1.75], "target_car_frame_m": [0.0, 2.0, 0.85],
          "focal_length_mm": 35, "sensor_width_mm": 36,
          "note": "Identical at every node, so any two joined segments share one camera transform. Replace all nodes together when the shared rig is fixed."}


def bank(k, v): return np.clip(-k * v * v / G * .45, -.06, .06)


def build():
    pose = {"ENTRY": (0., 0., 0., 0.)}; zn = {}; raw = {}
    for sid, a, b, dist, sec, lim, prims, zk in SEGS:
        end = pose.get(b); P, H, K = plan(prims, pose[a], end)
        if end is None: pose[b] = (float(P[-1, 0]), float(P[-1, 1]), float(H[-1]), 0.)
        s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(P, axis=0).T))])
        z, g = elevation(s, zk); v = speeds(s, K, lim, NODES[a][0], NODES[b][0]); K[0] = K[-1] = 0
        assert zn.setdefault(a, z[0]) == z[0] and abs(zn.setdefault(b, z[-1]) - z[-1]) < 1e-9
        raw[sid] = dict(P=P, H=H, K=K, s=s, z=z, g=g, v=v, b=bank(K, v))
    return pose, zn, raw


def lane_u(sec):
    """Offset of the car's lane centre from the reference line (+ right)."""
    L = XS[sec]; x = -sum(l[1] for l in L) / 2
    for l in L:
        if l[0] == "R1": return x + l[1] / 2
        x += l[1]


def lane_table(a, b, sec, L):
    """ROAD_API lanes with eased width keyframes wherever the ends differ from the body.
    Link tunnels keep their body width to the join: World/tunnel.py applies the shared taper."""
    e, m, x = ({l[0]: l for l in XS[k]} for k in (NODES[a][1], sec, NODES[b][1])); out = []
    for n in LANE_ORDER:
        r = e.get(n) or m.get(n) or x.get(n)
        if not r: continue
        w = [d[n][1] if n in d else 0.0 for d in (e, m, x)]
        width = w[1] if w[0] == w[1] == w[2] else [[0, w[0]], [BL[0], w[0]], [BL[1], w[1]], [round(L - BL[1], 2), w[1]], [round(L - BL[0], 2), w[2]], [round(L, 2), w[2]]]
        out.append({"id": n, "width": width, "dir": r[2], "use": r[3], "kind": "bus" if n == "BUS" else "auxiliary" if n == "X1" else "general"})
    return out


def node_record(n, pose, zn):
    x, y, h, _ = pose[n]; h = math.remainder(h, 2 * math.pi); v, xs = NODES[n]; tun = n in ("ENTRY", "EXIT")
    u = 0.0 if tun else lane_u(xs)
    return {"node": n, "position": [round(x, 4), round(y, 4), round(float(zn[n]), 4)], "heading_rad": round(h, 7),
            "tangent": [round(math.cos(h), 7), round(math.sin(h), 7), 0.0], "curvature": 0.0, "grade": 0.0, "bank": 0.0,
            "lane": "R1", "ego_u_m": round(u, 4), "ego_position": [round(x + u * math.sin(h), 4), round(y - u * math.cos(h), 4), round(float(zn[n]), 4)],
            "direction": 1, "speed_mps": v, "cross_section": "LINK" if tun else xs, "camera": "default",
            "sun_state": "none_tunnel" if tun else "from_World_sky", "surface_state": {"ENTRY": "drying", "EXIT": "tyre_tracks_drying"}.get(n, "inherits_weather"),
            "car_wetness_range": [0.0, 0.3] if tun else [0.0, 1.0],
            "traffic_continuity": "no other vehicle within 60 m" if tun else "carry neighbours by lane, s offset and speed",
            "acoustic_zone": "tunnel" if tun else "open_bay" if n in ("A0", "A1", "A2", "C1", "C2") else "street"}


def spaced(s, K):
    """Control-point stations: dense in tight bends, neighbour ratio well below 3:1, straight triples at both ends."""
    h = np.clip(.16 / np.maximum(np.abs(K), 1e-9), 4, 28)
    for r in (range(1, len(h)), range(len(h) - 2, -1, -1)):
        for i in r:
            j = i - 1 if r.step > 0 else i + 1; h[i] = min(h[i], h[j] + .3 * abs(s[i] - s[j]))
    L = s[-1]; a, b = END - 2.5, L - END + 2.5
    c = np.concatenate([[0], np.cumsum(np.diff(s) * .5 * (1 / h[1:] + 1 / h[:-1]))]); ca, cb = np.interp([a, b], s, c)
    q = np.interp(np.linspace(ca, cb, int(math.ceil(cb - ca)) + 1), c, s)
    return np.concatenate([[0, a / 2], q, [(b + L) / 2, L]])


def bridges(sid, L):
    f = [x for x in FEATURES[sid] if x[0] in ("bridge", "viaduct", "canal_bridge")]
    return [{"type": "box" if t != "canal_bridge" else "beam", "s0": round(a * L, 1), "s1": round(b * L, 1), "ground": -4.0 if t == "bridge" else -2.0 if t == "canal_bridge" else 0.8,
             "pier_spacing": 60 if sid == "mia-a2-high-span" else 14 if t == "canal_bridge" else 36} for t, a, b in f]


def main():
    pose, zn, raw = build(); out = []
    for sid, a, b, dist, sec, lim, prims, zk in SEGS:
        r = raw[sid]; L = float(r["s"][-1]); q = spaced(r["s"], r["K"]); f = lambda c, x=q: np.interp(x, r["s"], c)
        jn = r["s"][np.argmax(np.abs(r["K"]) > 1 / 30)] - 14 if any(x[0] == "junction" for x in SIGNALS.get(sid, [])) else None
        sig = [{"id": f"{sid}-sig{i+1}", "s": round(float(jn if x[0] == "junction" else x[0] if x[0] > 0 else L + x[0]), 1), "type": x[1],
                "red_probability": x[2], "red_dwell_s": x[3], "stop_gap_m": 1.5} for i, x in enumerate(SIGNALS.get(sid, []))]
        dt = np.diff(r["s"]) * 2 / (r["v"][1:] + r["v"][:-1])
        qk = np.unique(np.concatenate([np.arange(0, L, 10.0), [L]]))
        keys = lambda c, n: [[round(float(x), 2), round(float(y), n) + 0.0] for x, y in zip(qk, f(c, qk))]
        tun = [{"id": sid + "-tube", "role": "link_in" if a == "ENTRY" else "link_out", "s0": round(x * L, 1), "s1": round(y * L, 1),
                "from": "elysium" if a == "ENTRY" else "miami", "to": "miami" if a == "ENTRY" else "dubai", "portal": "headwall", "portal_material": "Concrete", "day_boost": 2.0}
               for t, x, y in FEATURES[sid] if t == "tunnel"]
        marks = [m for g in sig for m in ({"type": "stop_line", "s": g["s"], "dir": 1}, {"type": "crosswalk", "s": round(g["s"] + 3.0, 1), "length": 3.0})]
        if sec == "avenue": marks += [{"type": "arrow", "s": 24.0, "lane": n, "kind": "left"} for n in ("R2", "R1")]
        bk = [[s, 0.0 if s < END or s > L - END else v] for s, v in keys(r["b"], 5)]
        out.append({"id": sid, "location": "miami", "district": dist, "route_group": dist, "length_m": round(L, 3), "travel_time_green_s": round(float(dt.sum()), 2),
          "control_points": [[round(float(x), 4) + 0.0 for x in p] for p in zip(f(r["P"][:, 0]), f(r["P"][:, 1]), f(r["z"]))],
          "control_station_m": [round(float(x), 3) for x in q],
          "traffic_side": "right", "lanes": lane_table(a, b, sec, L), "ego_lane": "R1",
          "shoulder": dict(zip(("left", "right"), SHOULDER[sec])), "bank": bk if np.abs(r["b"]).max() > 1e-4 else 0.0, "speed_limit": lim,
          "speed_profile": keys(r["v"], 3), "min_radius_m": None if np.abs(r["K"]).max() < 1e-6 else round(float(1 / np.abs(r["K"]).max()), 1),
          "max_grade": round(float(np.abs(r["g"]).max()), 4),
          "surface": "concrete" if sec in ("causeway", "causeway_aux", "wide", "flyover", "ramp") else "asphalt_dark" if sec == "tunnel" else "asphalt_worn",
          "marking_style": "us", "edges": EDGES.get(sec, {"left": dict(NOKERB), "right": dict(NOKERB)}), "roughness": 1.3 if sec == "canal" else 1.0,
          "barriers": [{"type": "jersey", "side": sd, "s0": round(x * L, 1), "s1": round(y * L, 1)} for t, x, y in FEATURES[sid] if t in ("trench", "causeway_fill", "embankment") for sd in ("left", "right")],
          "bridges": bridges(sid, L), "tunnels": tun, "marks": marks, "section": sec, "opposing": OPPOSING.get(sec), "path_zones": PATH_ZONES.get(sec),
          "features": [{"type": t, "s0": round(x * L, 1), "s1": round(y * L, 1)} for t, x, y in FEATURES[sid]],
          "signals": sig, "entry": node_record(a, pose, zn), "exit": node_record(b, pose, zn), "allowed_successors": SUCC[sid]})
    doc = {"schema": 1, "schema_version": 1, "location": "miami", "units": "m", "generated_by": "gen_route.py",
      "frame": {"axes": "+x east, +y north, z up", "water_level_z": 0.0, "reference_line": "middle of total lane width at road surface (World/ROAD_API.md)",
                "location_join": "rigid transform between location frames at ENTRY and EXIT; shared LINK section from World/tunnel.py"},
      "traffic_side": "right", "camera_presets": {"default": CAMERA}, "segments": out}
    if not os.environ.get("NOCHECK"): check(doc, raw)
    json.dump(doc, open(os.path.join(HERE, "route.json"), "w"), separators=(",", ":"), allow_nan=False)
    return doc, raw


def check(doc, raw):
    by = {s["id"]: s for s in doc["segments"]}
    for s in doc["segments"]:
        r, P = raw[s["id"]], np.array(s["control_points"]); gap = np.diff(s["control_station_m"])
        assert np.isfinite(P).all() and s["max_grade"] <= .056, (s["id"], s["max_grade"])
        assert s["min_radius_m"] is None or s["min_radius_m"] >= 14, (s["id"], s["min_radius_m"])
        assert (r["v"]**2 * np.abs(r["K"])).max() < 2.1 and r["v"].max() <= s["speed_limit"] + .01, (s["id"], r["v"].max())
        ends = (r["s"] < 42) | (r["s"] > r["s"][-1] - 42)
        assert np.abs(r["K"][ends]).max() < 1e-7 and np.abs(r["g"][ends]).max() < 1e-7, (s["id"], "ends not straight and level")
        assert np.maximum(gap[1:] / gap[:-1], gap[:-1] / gap[1:]).max() < 3, (s["id"], "spacing ratio", gap)
        if s["tunnels"]:
            e = (r["s"] < 120) if s["entry"]["node"] == "ENTRY" else (r["s"] > r["s"][-1] - 120)
            assert np.abs(r["K"][e]).max() == 0 and np.abs(r["g"][e]).max() < 1e-9
        for t in s["allowed_successors"]:
            a = s["exit"]; assert a == by[t]["entry"]
            assert np.allclose(P[-1], a["position"], atol=1e-3) and np.allclose(by[t]["control_points"][0], a["position"], atol=1e-3)
            d0, d1 = P[-1] - P[-2], np.subtract(by[t]["control_points"][1], by[t]["control_points"][0])
            assert np.dot(d0, d1) / np.linalg.norm(d0) / np.linalg.norm(d1) > 1 - 1e-8, (s["id"], t, "tangent")
            w = lambda S, i: {l["id"]: x for l in S["lanes"] if (x := l["width"] if not isinstance(l["width"], list) else l["width"][i][1]) > 0}
            assert w(s, -1) == w(by[t], 0), (s["id"], t, w(s, -1), w(by[t], 0))
    return True


def crossings(raw):
    """Plan crossings between non-adjacent stretches, with vertical separation."""
    ids = list(raw); res = []
    for i, a in enumerate(ids):
        for b in ids[i:]:
            A, B = raw[a], raw[b]
            D = np.hypot(A["P"][:, None, 0] - B["P"][None, :, 0], A["P"][:, None, 1] - B["P"][None, :, 1])
            if a == b: D[np.abs(A["s"][:, None] - B["s"][None]) < 120] = 1e9
            m = np.argwhere(D < 1.0)
            if len(m):
                dz = np.abs(A["z"][m[:, 0]] - B["z"][m[:, 1]])
                res.append((a, b, round(A["s"][m[0, 0]]), round(A["s"][m[-1, 0]]), round(B["s"][m[0, 1]]), round(B["s"][m[-1, 1]]), round(float(dz.min()), 2), round(float(dz.max()), 2)))
    return res


if __name__ == "__main__":
    d, raw = main()
    for s in d["segments"]:
        print(f"{s['id']:28s} L{s['length_m']:8.1f} t{s['travel_time_green_s']:6.1f} Rmin {s['min_radius_m']} g{s['max_grade']} -> {s['exit']['node']} {s['exit']['position']} h{math.degrees(s['exit']['heading_rad']):.1f}")
    for c in crossings(raw): print("cross", c)
