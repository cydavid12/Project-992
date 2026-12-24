"""Dubai road alignment (pure numpy). Single source of truth for route geometry.

World frame: metres, Z up, +Y = compass bearing 45 deg (NE, along the coast), +X = SE (inland), -X = NW (sea).
Heading is measured clockwise from +Y. Curvature > 0 turns right. Bank > 0 lowers the right edge.
Signs here are clockwise/right positive; generate_pack.py converts to World/ROAD_API.md signs on export.
The reference line is the middle of the carriageway (ROAD_API u=0). All inner nodes share one 4-lane section, so the
ego lane (third from the left) sits at the same offset on both sides of every join; the two ends follow tunnel.LINK.
Horizontal: tangent / clothoid / arc / clothoid / tangent about points of intersection (PI).
Vertical: straight grades with parabolic curves about PVIs. Every node is on a tangent, flat and unbanked.
"""
import math
import numpy as np

SEED = 992014
Y_AXIS_BEARING_DEG = 45.0
LANE = 3.65
G = 9.81

# id: x, y, heading deg, z, speed m/s
NODES = {
    "N0_entry": (0, 0, 0, 0.0, 22.2),
    "N1_open":  (0, 1800, 0, 6.0, 27.0),
    "D_flats":  (600, 6200, 0, 8.0, 27.0),
    "G_gate":   (0, 10500, 0, 4.0, 25.0),
    "H_south":  (0, 12500, 0, 3.0, 22.0),
    "J_mid":    (0, 16300, 0, 3.0, 22.0),
    "K_north":  (0, 18900, 0, 3.0, 22.0),
    "L_stack":  (0, 20500, 0, 3.0, 22.0),
    "P_ring":   (2600, 18000, 180, 6.0, 25.0),
    "Q_ring":   (2600, 9800, 180, 8.0, 25.0),
    "M_coast":  (-2200, 20000, 180, 5.0, 22.0),
    "X_exit":   (-2200, 18100, 180, -14.0, 22.2),
}

# pis: (x, y, radius, spiral). pvis: (station; negative = from end, z). limit = posted m/s, cruise = target m/s.
SEGMENTS = {
    "A1_service_bore": dict(a="N0_entry", b="N1_open", district="A", limit=27.8, cruise=27.0, pis=[],
        pvis=[(320, 0.0), (950, 7.5), (-300, 6.0)], section="desert4", bore=(0.0, 360.0)),
    "A2_dune_highway": dict(a="N1_open", b="D_flats", district="A", limit=33.3, cruise=29.0,
        pis=[(0, 2700, 1800, 140), (600, 4300, 1800, 140)],
        pvis=[(250, 6.0), (1000, 15.0), (1900, 7.0), (2900, 17.0), (-660, 8.0)], section="desert4"),
    "A3a_powerline_flats": dict(a="D_flats", b="G_gate", district="A", limit=33.3, cruise=29.0,
        pis=[(600, 7000, 1700, 140), (0, 8700, 1700, 140)],
        pvis=[(740, 8.0), (1700, 14.0), (2900, 5.5), (-640, 4.0)], section="desert4"),
    "A3b_dune_crossing": dict(a="D_flats", b="G_gate", district="A", limit=27.8, cruise=24.0, alternate_of="A3a_powerline_flats",
        pis=[(600, 6950, 560, 110), (-900, 7750, 560, 110), (-900, 8900, 700, 110), (0, 9950, 700, 110)],
        pvis=[(740, 8.0), (1500, 20.0), (2300, 11.0), (3300, 22.0), (-640, 4.0)], section="desert2"),
    "B1_city_gate": dict(a="G_gate", b="H_south", district="B", limit=27.8, cruise=24.0,
        pis=[], pvis=[(300, 4.0), (1000, 5.5), (-300, 3.0)], section="corridor"),
    "B2_tower_corridor": dict(a="H_south", b="J_mid", district="B", limit=27.8, cruise=22.0,
        pis=[(0, 13100, 3200, 120), (-120, 14400, 3200, 120), (0, 15700, 3200, 120)],
        pvis=[(500, 3.0), (-500, 3.0)], section="corridor"),
    "B2m_marina_edge": dict(a="H_south", b="J_mid", district="B", limit=16.7, cruise=13.9, alternate_of="B2_tower_corridor",
        pis=[(0, 12690, 230, 45), (190, 13050, 230, 45), (190, 13800, 110, 40), (-1250, 13800, 110, 40),
             (-1250, 14250, 260, 40), (-1390, 14620, 260, 40), (-1250, 15000, 110, 40), (-1010, 15100, 160, 40),
             (190, 15100, 110, 40), (190, 15840, 230, 45), (0, 16110, 230, 45)],
        pvis=[(570, 3.0), (980, 19.0), (1800, 19.0), (2220, 3.4), (4540, 3.4), (4940, 19.0), (5450, 19.0), (5870, 3.0), (-240, 3.0)],
        section="marina"),
    "B3_landmark_front": dict(a="J_mid", b="K_north", district="B", limit=27.8, cruise=22.0,
        pis=[(0, 16750, 2600, 120), (-110, 17600, 2600, 120), (0, 18450, 2600, 120)],
        pvis=[(400, 3.0), (-400, 3.0)], section="corridor"),
    "B3x_landmark_rear": dict(a="J_mid", b="K_north", district="B", limit=19.4, cruise=16.0, alternate_of="B3_landmark_front",
        pis=[(0, 16480, 230, 45), (330, 16800, 230, 45), (1180, 16800, 180, 45), (1180, 18350, 180, 45),
             (330, 18350, 230, 45), (0, 18690, 230, 45)],
        pvis=[(500, 3.0), (1100, 6.0), (-1200, 6.0), (-500, 3.0)], section="boulevard"),
    "C1_flyover_stack": dict(a="K_north", b="L_stack", district="C", limit=27.8, cruise=22.0,
        pis=[], pvis=[(300, 3.0), (-300, 3.0)], section="corridor"),
    "C2_skyline_sweep": dict(a="L_stack", b="M_coast", district="C", limit=27.8, cruise=23.0,
        pis=[(0, 22500, 700, 120), (-2200, 22500, 700, 120)],
        pvis=[(500, 3.0), (1500, 13.0), (3200, 13.0), (-600, 5.0)], section="corridor"),
    "C3_departure_tunnel": dict(a="M_coast", b="X_exit", district="C", limit=22.2, cruise=22.2,
        pis=[], pvis=[(300, 5.0), (800, -14.0), (-320, -14.0)], section="tunnel", bore=(560.0, None)),
    "R1_turning_ramp": dict(a="L_stack", b="P_ring", district="C", limit=22.2, cruise=18.0,
        pis=[(0, 20700, 260, 50), (240, 21130, 260, 50), (240, 21700, 220, 50), (2600, 21700, 420, 80)],
        pvis=[(500, 3.0), (900, 18.0), (2700, 18.0), (3600, 6.0), (-500, 6.0)], section="ramp"),
    "R2_ring_road": dict(a="P_ring", b="Q_ring", district="A", limit=33.3, cruise=27.0,
        pis=[(2600, 16900, 1700, 140), (3000, 15300, 1700, 140), (3000, 12700, 1700, 140), (2600, 11000, 1700, 140)],
        pvis=[(300, 6.0), (2000, 13.0), (4000, 6.5), (6000, 14.0), (-400, 8.0)], section="desert4"),
    "R3a_city_rejoin": dict(a="Q_ring", b="G_gate", district="A", limit=27.8, cruise=23.0,
        pis=[(2600, 8900, 480, 100), (500, 8900, 420, 100), (0, 10050, 800, 100)],
        pvis=[(710, 8.0), (1900, 13.0), (-640, 4.0)], section="ramp"),
    "R3b_desert_rejoin": dict(a="Q_ring", b="D_flats", district="A", limit=33.3, cruise=27.0,
        pis=[(2600, 3600, 560, 120), (1150, 3600, 560, 120), (1150, 4750, 700, 100), (600, 5700, 700, 100)],
        pvis=[(710, 8.0), (2400, 18.0), (4300, 7.0), (6500, 15.0), (-660, 8.0)], section="desert2"),
}

SUCCESSORS = {
    "A1_service_bore": ["A2_dune_highway"],
    "A2_dune_highway": ["A3a_powerline_flats", "A3b_dune_crossing"],
    "A3a_powerline_flats": ["B1_city_gate"], "A3b_dune_crossing": ["B1_city_gate"],
    "B1_city_gate": ["B2_tower_corridor", "B2m_marina_edge"],
    "B2_tower_corridor": ["B3_landmark_front", "B3x_landmark_rear"],
    "B2m_marina_edge": ["B3_landmark_front", "B3x_landmark_rear"],
    "B3_landmark_front": ["C1_flyover_stack"], "B3x_landmark_rear": ["C1_flyover_stack"],
    "C1_flyover_stack": ["R1_turning_ramp", "C2_skyline_sweep"],
    "R1_turning_ramp": ["R2_ring_road"],
    "R2_ring_road": ["R3a_city_rejoin", "R3b_desert_rejoin"],
    "R3a_city_rejoin": ["B1_city_gate"], "R3b_desert_rejoin": ["A3a_powerline_flats", "A3b_dune_crossing"],
    "C2_skyline_sweep": ["C3_departure_tunnel"], "C3_departure_tunnel": [],
}

# Widths of the four same-way lanes L1 L2 EGO R1, left to right. A closed lane has width 0.
EGO = 2
SECTIONS = {
    "desert4":   dict(w=(LANE, LANE, LANE, LANE), surface="asphalt_worn"),
    "desert2":   dict(w=(0, LANE, LANE, 0), surface="asphalt_worn"),
    "corridor":  dict(w=(LANE, LANE, LANE, LANE), surface="asphalt_dark"),
    "marina":    dict(w=(0, 0, LANE, LANE), surface="asphalt_dark"),
    "boulevard": dict(w=(0, LANE, LANE, LANE), surface="asphalt_dark"),
    "ramp":      dict(w=(0, 0, LANE, LANE), surface="asphalt_dark"),
    "tunnel":    dict(w=(0, LANE, LANE, 0), surface="asphalt_dark"),
}
SHOULDER_L, SHOULDER_R, TAPER = 1.2, 3.0, 180.0
FULL = SECTIONS["corridor"]["w"]

METRO_OFFSET, METRO_RAIL_H, METRO_SOFFIT_H, TRAIN_H = 30.0, 9.0, 7.0, 3.7
METRO_SEGMENTS = ["B1_city_gate", "B2_tower_corridor", "B3_landmark_front"]
LANDMARK_XY = (620.0, 17600.0)


def bore_range(seg_id, length):
    b = SEGMENTS[seg_id].get("bore")
    return None if b is None else (b[0], length if b[1] is None else b[1])


def lane_keys(seg_id, length):
    """[[s, w], ...] per lane. tunnel.py applies its own taper to the shared 4 m link lane inside link bores."""
    own = SECTIONS[SEGMENTS[seg_id]["section"]]["w"]
    out = []
    for w, f in zip(own, FULL):
        if seg_id == "A1_service_bore":
            k = [[0, SECTIONS["tunnel"]["w"][len(out)]], [370, SECTIONS["tunnel"]["w"][len(out)]], [370 + TAPER, w], [length, w]]
        elif seg_id == "C3_departure_tunnel":
            k = [[0, f], [TAPER, w], [length, w]]
        else:
            k = [[0, f], [TAPER, w], [length - TAPER, w], [length, f]]
        out.append(k)
    return out


def lane_widths(seg_id, S):
    ease = lambda t: t * t * (3 - 2 * t)
    out = []
    for keys in lane_keys(seg_id, S[-1]):
        w = np.full(len(S), float(keys[0][1]))
        for (s0, w0), (s1, w1) in zip(keys, keys[1:]):
            m = S >= s0
            w[m] = w0 + (w1 - w0) * ease(np.clip((S[m] - s0) / (s1 - s0), 0, 1))
        out.append(w)
    return np.array(out)


def edge_profile(seg_id, S):
    """Paved half width left/right (as signed offsets) and the ego lane centre offset, per station."""
    w = lane_widths(seg_id, S)
    half = w.sum(0) / 2
    ego = -half + w[:EGO].sum(0) + w[EGO] / 2
    return -half - SHOULDER_L, half + SHOULDER_R, ego


def _dir(h):
    return np.array([math.sin(h), math.cos(h)])


def _wrap(a):
    return (a + math.pi) % (2 * math.pi) - math.pi


_GX, _GW = np.polynomial.legendre.leggauss(5)


def _integrate(elems, h0, step):
    """elems: (length, k0, k1). Returns s, xy (from 0,0), heading, curvature at element-aligned samples."""
    S, XY, H, K = [0.0], [np.zeros(2)], [h0], [elems[0][1]]
    for ln, k0, k1 in elems:
        if ln < 1e-9:
            continue
        n = max(1, int(math.ceil(ln / step)))
        d, s0, hh = ln / n, S[-1], H[-1]
        hd = lambda u: hh + k0 * u + (k1 - k0) * u * u / (2 * ln)
        for i in range(n):
            u = d * i + d * (_GX + 1) / 2
            XY.append(XY[-1] + d / 2 * np.array([(np.sin(hd(u)) * _GW).sum(), (np.cos(hd(u)) * _GW).sum()]))
            e = d * (i + 1)
            S.append(s0 + e); H.append(hd(e)); K.append(k0 + (k1 - k0) * e / ln)
    return np.array(S), np.array(XY), np.array(H), np.array(K)


def _horizontal(seg, step):
    a, b = NODES[seg["a"]], NODES[seg["b"]]
    P = [np.array(a[:2], float)] + [np.array(p[:2], float) for p in seg["pis"]] + [np.array(b[:2], float)]
    leg = [np.linalg.norm(q - p) for p, q in zip(P, P[1:])]
    hd = [math.atan2(*(q - p)) for p, q in zip(P, P[1:])]
    for h, n, w in ((hd[0], a, "start"), (hd[-1], b, "end")):
        assert abs(_wrap(h - math.radians(n[2]))) < 1e-9, f"{w} tangent does not match its node"
    T, turns = [0.0], []
    for i, (_, _, R, Ls) in enumerate(seg["pis"]):
        d = _wrap(hd[i + 1] - hd[i])
        arc = abs(d) * R - Ls
        assert arc > 0, f"PI {i}: spiral too long for deflection"
        k = math.copysign(1 / R, d)
        el = [(Ls, 0, k), (arc, k, k), (Ls, k, 0)]
        _, xy, _, _ = _integrate(el, 0.0, 5.0)
        # curve starts at the origin heading +Y; its end tangent meets the +Y axis at distance T
        T.append(xy[-1][0] / math.sin(d)); turns.append(el)
    T.append(0.0)
    elems = []
    for i, ln in enumerate(leg):
        gap = ln - T[i] - T[i + 1]
        assert gap >= 0, f"leg {i}: curves overlap by {-gap:.1f} m"
        elems.append((gap, 0, 0))
        if i < len(turns):
            elems += turns[i]
    S, XY, H, K = _integrate([e for e in elems if e[0] > 1e-9], hd[0], step)
    XY = XY + P[0]
    err = P[-1] - XY[-1]
    assert np.linalg.norm(err) < 1e-3, f"closure {err}"
    return S, XY + err * (S / S[-1])[:, None], H, K


def _vertical(seg, S):
    L = S[-1]
    pv = [(p if p >= 0 else L + p, z) for p, z in seg["pvis"]]
    pts = [(0.0, NODES[seg["a"]][3])] + pv + [(L, NODES[seg["b"]][3])]
    x = np.array([p[0] for p in pts]); z = np.array([p[1] for p in pts])
    assert (np.diff(x) > 0).all(), f"PVI order {x}"
    g = np.diff(z) / np.diff(x)
    assert abs(g[0]) < 1e-9 and abs(g[-1]) < 1e-9, "node grade must be flat"
    Z = np.interp(S, x, z); GR = g[np.clip(np.searchsorted(x, S, "right") - 1, 0, len(g) - 1)]
    for i in range(1, len(x) - 1):
        half = min(0.48 * (x[i] - x[i - 1]) if i > 1 else 0.95 * (x[i] - x[i - 1]),
                   0.48 * (x[i + 1] - x[i]) if i < len(x) - 2 else 0.95 * (x[i + 1] - x[i]), 180.0)
        m = np.abs(S - x[i]) < half
        u = S[m] - (x[i] - half)
        dg = g[i] - g[i - 1]
        Z[m] = z[i] - g[i - 1] * half + g[i - 1] * u + dg * u * u / (4 * half)
        GR[m] = g[i - 1] + dg * u / (2 * half)
    return Z, GR


def speed_profile(seg, S, K, a_lat=2.0, a_lon=0.9):
    va, vb = NODES[seg["a"]][4], NODES[seg["b"]][4]
    ease_in = np.sqrt(np.maximum(va ** 2 - 2 * 0.6 * S, 0))
    ease_out = np.sqrt(np.maximum(vb ** 2 - 2 * 0.6 * (S[-1] - S), 0))
    v = np.minimum(np.maximum(seg["cruise"], np.maximum(ease_in, ease_out)), np.sqrt(a_lat / np.maximum(np.abs(K), 1e-6)))
    v[0], v[-1] = va, vb
    for i in range(1, len(v)):
        v[i] = min(v[i], math.sqrt(v[i - 1] ** 2 + 2 * a_lon * (S[i] - S[i - 1])))
    for i in range(len(v) - 2, -1, -1):
        v[i] = min(v[i], math.sqrt(v[i + 1] ** 2 + 2 * a_lon * (S[i + 1] - S[i])))
    return v


def sample(seg_id, step=20.0):
    """Dict of arrays: s, xyz, heading, curvature, grade, bank, speed."""
    seg = SEGMENTS[seg_id]
    S, XY, H, K = _horizontal(seg, step)
    Z, GR = _vertical(seg, S)
    v = speed_profile(seg, S, K)
    bank = np.arctan(np.clip(0.55 * seg["cruise"] ** 2 * K / G, -0.06, 0.06))
    return dict(s=S, xyz=np.column_stack([XY, Z]), heading=H, curvature=K, grade=GR, bank=bank, speed=v)


def offset(smp, off, dz=0.0):
    """World points at lateral offset (right positive, scalar or per sample), following bank."""
    h = smp["heading"]
    p = smp["xyz"].copy()
    p[:, 0] += off * np.cos(h); p[:, 1] -= off * np.sin(h)
    p[:, 2] += dz - off * np.sin(smp["bank"])
    return p


def at(smp, s, off=0.0, dz=0.0):
    q = offset(smp, off, dz)
    return np.array([np.interp(s, smp["s"], q[:, i]) for i in range(3)])


_cache = {}


def all_samples(step=20.0):
    if step not in _cache:
        out = {}
        for k in SEGMENTS:
            try:
                out[k] = sample(k, step)
            except AssertionError as e:
                raise AssertionError(f"{k}: {e}") from None
        _cache[step] = out
    return _cache[step]


def metro_line(step=20.0):
    """Rail-level centreline of the elevated line. North of the landmark it turns inland, clear of the flyover stack."""
    pts = [offset(all_samples(step)[k], METRO_OFFSET, METRO_RAIL_H) for k in METRO_SEGMENTS]
    a = np.linspace(0, math.pi / 2, 24)
    R, y0 = 300.0, 18900.0
    arc = np.column_stack([METRO_OFFSET + R * (1 - np.cos(a)), y0 + R * np.sin(a), np.full(24, 12.0)])
    run = np.column_stack([np.linspace(METRO_OFFSET + R, 1700, 50)[1:], np.full(49, y0 + R), np.full(49, 12.0)])
    out = np.vstack([p[:-1] for p in pts] + [arc, run])
    out[:, 2] = np.maximum(out[:, 2], 12.0)
    return out


def scenery_roads(step=40.0):
    """Non-driven roads: opposing carriageways, stacked flyovers, slip roads. {id: dict(pts, w, kind)}; w = total lane width."""
    A = all_samples(step)
    rev = lambda p: p[::-1]
    out = {}
    for k in ("A1_service_bore", "A2_dune_highway", "A3b_dune_crossing", "B1_city_gate", "B2_tower_corridor",
              "B3_landmark_front", "C1_flyover_stack", "C2_skyline_sweep", "C3_departure_tunnel", "R2_ring_road"):
        p = offset(A[k], OPPOSING)
        s = A[k]["s"]
        if k == "A1_service_bore": p = p[s >= 360]
        if k == "C3_departure_tunnel": p = p[s <= 560]
        out["opp_" + k] = dict(pts=rev(p), lanes=4, kind="opposing")
    q = A["R1_turning_ramp"]
    out["opp_ring_north"] = dict(pts=rev(offset(q, OPPOSING)[q["s"] > 4600]), lanes=4, kind="opposing")
    q = A["R3b_desert_rejoin"]
    p = offset(q, OPPOSING)[q["s"] < 5000]
    ext = p[-1] + np.outer(np.arange(1, 61) * 40.0, [0, -1, 0])
    out["opp_ring_south"] = dict(pts=rev(np.vstack([p, ext])), lanes=4, kind="opposing")
    for name, y, z, ang, half in (("deck_1", 19760, 10.8, 12, 420), ("deck_2", 19950, 18.0, -14, 460), ("deck_3", 20130, 25.2, 5, 500)):
        t_ = np.linspace(-half, half, 23)
        a = math.radians(90 + ang)
        out[name] = dict(pts=np.column_stack([t_ * math.sin(a), y + t_ * math.cos(a), np.full(23, z)]), lanes=3, kind="flyover")
    for name, seg, s0 in (("slip_1", "B2_tower_corridor", EXITS[0]), ("slip_2", "B2_tower_corridor", EXITS[1])):
        q = sample(seg, 10.0)
        s = np.arange(s0, 2341.0 if name == "slip_1" else s0 + 241.0, 20.0)
        # quintic easing from the outer lane to a parallel service road; starts tangent with zero curvature
        t_ = np.clip((s - s0) / 240, 0, 1)
        off = 5.475 + 9.5 * t_ ** 3 * (10 - 15 * t_ + 6 * t_ * t_)
        c = np.array([[np.interp(x, q["s"], q["xyz"][:, i]) for i in range(3)] for x in s])
        h = np.interp(s, q["s"], q["heading"])
        c[:, 0] += off * np.cos(h); c[:, 1] -= off * np.sin(h)
        out[name] = dict(pts=c, lanes=1, kind="slip", gore=s0 + 110)
    return out


OPPOSING = -22.0           # opposing carriageway centre
EXITS = (1500.0, 1650.0)   # stations on B2_tower_corridor where the outer lane may leave


def _pair(p, q, zp, zq):
    d = np.hypot(p[:, None, 0] - q[None, :, 0], p[:, None, 1] - q[None, :, 1])
    j = d.argmin(1)
    return d[np.arange(len(p)), j], j, zp - zq[j]


def conflicts(step=10.0, sep=3.0, clear=5.6, level=0.06):
    """Every pair of driven segments: overlap only near a shared node and at equal height, otherwise vertically clear."""
    A, bad, gores = all_samples(step), [], {}
    ids = list(A)
    for i, a in enumerate(ids):
        for b in ids[i + 1:]:
            p, q = A[a], A[b]
            if np.any(p["xyz"][:, :2].min(0) > q["xyz"][:, :2].max(0) + 40) or np.any(q["xyz"][:, :2].min(0) > p["xyz"][:, :2].max(0) + 40):
                continue
            d, j, dz = _pair(p["xyz"], q["xyz"], p["xyz"][:, 2], q["xyz"][:, 2])
            ea, eb = edge_profile(a, p["s"]), edge_profile(b, q["s"])
            need = np.maximum(ea[1], -ea[0]) + np.maximum(eb[1], -eb[0])[j]
            near = d < need + sep
            if not near.any():
                continue
            share = {SEGMENTS[a]["a"]: 0.0, SEGMENTS[a]["b"]: p["s"][-1]}
            nodes = [n for n in share if n in (SEGMENTS[b]["a"], SEGMENTS[b]["b"])]
            for k in np.flatnonzero(near):
                if abs(dz[k]) >= clear:
                    continue
                if nodes and min(abs(p["s"][k] - share[n]) for n in nodes) < 900 and (abs(dz[k]) < level or d[k] >= need[k]):
                    continue
                bad.append((a, b, round(float(p["s"][k])), round(float(d[k]), 1), round(float(dz[k]), 2)))
            for n in nodes:
                same_end = (SEGMENTS[a]["a"] == n) == (SEGMENTS[b]["a"] == n)
                if same_end:
                    from_n = np.abs(p["s"] - share[n])
                    m = (d < need) & (from_n < 900) & (np.abs(dz) < clear)
                    gores.setdefault(n, []).append([a, b, round(float(from_n[m].max()), 1)])
    return bad, gores


def scenery_conflicts(clear=5.6):
    bad = []
    for name, r in scenery_roads().items():
        if r["kind"] == "slip":
            continue
        half = r["lanes"] * LANE / 2 + 1.5
        for k, q in all_samples(10.0).items():
            d, _, dz = _pair(q["xyz"], r["pts"], q["xyz"][:, 2], r["pts"][:, 2])
            e = edge_profile(k, q["s"])
            m = (d < np.maximum(e[1], -e[0]) + half - 2.0) & (np.abs(dz) < clear)
            if m.any():
                bad.append((name, k, float(q["s"][m][0]), float(d[m].min()), float(dz[m][0])))
    return bad


def metro_conflicts():
    """Metro envelope (soffit to train roof) against every driven road; 0.5 m margin and 1.8 m bridge deck above."""
    m, bad = metro_line(10.0), []
    for k, q in all_samples(10.0).items():
        d, j, _ = _pair(q["xyz"], m, q["xyz"][:, 2], m[:, 2])
        rail = m[j, 2]
        z = q["xyz"][:, 2]
        near = d < 14
        ok = (z < rail - (METRO_RAIL_H - METRO_SOFFIT_H) - 5.8) | (z > rail + TRAIN_H + 0.5 + 1.8)
        if (near & ~ok).any():
            i = np.flatnonzero(near & ~ok)[0]
            bad.append((k, float(q["s"][i]), float(z[i]), float(rail[i])))
    return bad
