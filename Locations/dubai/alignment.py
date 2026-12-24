"""Dubai road alignment (pure numpy). Single source of truth for route geometry.

World frame: metres, Z up, +Y = compass bearing 45 deg (NE, along the coast), +X = SE (inland), -X = NW (sea).
Heading is measured clockwise from +Y. Curvature > 0 turns right. Bank > 0 lowers the right edge.
The reference line is the centre of the ego lane, so every join is a join of the driven path itself.
Horizontal: tangent / clothoid / arc / clothoid / tangent about points of intersection (PI).
Vertical: straight grades with parabolic curves about PVIs. Every node is on a tangent, flat and unbanked.
"""
import math
import numpy as np

SEED = 992014
Y_AXIS_BEARING_DEG = 45.0
LANE = 3.65
G = 9.81

# id: x, y, heading deg, z, speed m/s, shared cross-section at the node
NODES = {
    "N0_entry": (0, 0, 0, 0.0, 20.0, "tunnel"),
    "N1_open":  (0, 1800, 0, 6.0, 27.0, "desert4"),
    "D_flats":  (600, 6200, 0, 8.0, 27.0, "desert4"),
    "G_gate":   (0, 10500, 0, 4.0, 25.0, "corridor"),
    "H_south":  (0, 12500, 0, 3.0, 22.0, "corridor"),
    "J_mid":    (0, 16300, 0, 3.0, 22.0, "corridor"),
    "K_north":  (0, 18900, 0, 3.0, 22.0, "corridor"),
    "L_stack":  (0, 20500, 0, 3.0, 22.0, "corridor"),
    "P_ring":   (2600, 18000, 180, 6.0, 25.0, "desert4"),
    "Q_ring":   (2600, 9800, 180, 8.0, 25.0, "desert4"),
    "M_coast":  (-2200, 20000, 180, 5.0, 22.0, "corridor"),
    "X_exit":   (-2200, 18100, 180, -14.0, 20.0, "tunnel"),
}

# pis: (x, y, radius, spiral). pvis: (station; negative = from end, z). limit = posted m/s, cruise = target m/s.
SEGMENTS = {
    "A1_service_bore": dict(a="N0_entry", b="N1_open", district="A", limit=27.8, cruise=27.0, pis=[],
        pvis=[(150, 0.0), (900, 7.5), (-250, 6.0)], section="desert4", bore=(0.0, 320.0)),
    "A2_dune_highway": dict(a="N1_open", b="D_flats", district="A", limit=33.3, cruise=29.0,
        pis=[(0, 2700, 1800, 140), (600, 4300, 1800, 140)],
        pvis=[(250, 6.0), (1000, 15.0), (1900, 7.0), (2900, 17.0), (-350, 8.0)], section="desert4"),
    "A3a_powerline_flats": dict(a="D_flats", b="G_gate", district="A", limit=33.3, cruise=29.0,
        pis=[(600, 7000, 1700, 140), (0, 8700, 1700, 140)],
        pvis=[(250, 8.0), (1500, 14.0), (2700, 5.5), (-350, 4.0)], section="desert4"),
    "A3b_dune_crossing": dict(a="D_flats", b="G_gate", district="A", limit=27.8, cruise=24.0, alternate_of="A3a_powerline_flats",
        pis=[(600, 6950, 560, 110), (-900, 7750, 560, 110), (-900, 8900, 700, 110), (0, 9950, 700, 110)],
        pvis=[(250, 8.0), (1000, 20.0), (1900, 11.0), (2800, 22.0), (-350, 4.0)], section="desert2"),
    "B1_city_gate": dict(a="G_gate", b="H_south", district="B", limit=27.8, cruise=24.0,
        pis=[], pvis=[(300, 4.0), (1000, 5.5), (-300, 3.0)], section="corridor"),
    "B2_tower_corridor": dict(a="H_south", b="J_mid", district="B", limit=27.8, cruise=22.0,
        pis=[(0, 13100, 3200, 120), (-120, 14400, 3200, 120), (0, 15700, 3200, 120)],
        pvis=[(500, 3.0), (-500, 3.0)], section="corridor"),
    "B2m_marina_edge": dict(a="H_south", b="J_mid", district="B", limit=16.7, cruise=13.9, alternate_of="B2_tower_corridor",
        pis=[(0, 12690, 230, 45), (190, 13050, 230, 45), (190, 13800, 110, 40), (-1250, 13800, 110, 40),
             (-1250, 14250, 260, 40), (-1390, 14620, 260, 40), (-1250, 15000, 110, 40), (-1010, 15100, 160, 40),
             (190, 15100, 110, 40), (190, 15840, 230, 45), (0, 16110, 230, 45)],
        pvis=[(600, 3.0), (960, 19.0), (1560, 19.0), (2000, 3.4), (3280, 3.4), (3680, 19.0), (4310, 19.0), (4680, 3.0), (-150, 3.0)],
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
    "C3_departure_tunnel": dict(a="M_coast", b="X_exit", district="C", limit=22.2, cruise=20.0,
        pis=[], pvis=[(300, 5.0), (800, -14.0), (-300, -14.0)], section="tunnel", bore=(560.0, None)),
    "R1_turning_ramp": dict(a="L_stack", b="P_ring", district="C", limit=22.2, cruise=18.0,
        pis=[(0, 20700, 260, 50), (240, 21130, 260, 50), (240, 21700, 220, 50), (2600, 21700, 420, 80)],
        pvis=[(500, 3.0), (900, 18.0), (2700, 18.0), (3600, 6.0), (-500, 6.0)], section="ramp"),
    "R2_ring_road": dict(a="P_ring", b="Q_ring", district="A", limit=33.3, cruise=27.0,
        pis=[(2600, 16900, 1700, 140), (3000, 15300, 1700, 140), (3000, 12700, 1700, 140), (2600, 11000, 1700, 140)],
        pvis=[(300, 6.0), (2000, 13.0), (4000, 6.5), (6000, 14.0), (-400, 8.0)], section="desert4"),
    "R3a_city_rejoin": dict(a="Q_ring", b="G_gate", district="A", limit=27.8, cruise=23.0,
        pis=[(2600, 8900, 480, 100), (500, 8900, 420, 100), (0, 10050, 800, 100)],
        pvis=[(300, 8.0), (1500, 13.0), (-400, 4.0)], section="ramp"),
    "R3b_desert_rejoin": dict(a="Q_ring", b="D_flats", district="A", limit=33.3, cruise=27.0,
        pis=[(2600, 3600, 560, 120), (1150, 3600, 560, 120), (1150, 4750, 700, 100), (600, 5700, 700, 100)],
        pvis=[(300, 8.0), (2200, 18.0), (4300, 7.0), (6500, 15.0), (-400, 8.0)], section="desert2"),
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

# lanes = lane numbers relative to the ego lane (0), right positive. opposing = offset of the opposing inner lane.
# The tunnel section is the shared join agreed with Miami: 2 x 3.5 m, 0.75 m shoulders, 10.5 m clear, 6.2 m crown.
SECTIONS = {
    "desert4":  dict(lanes=[-2, -1, 0, 1], width=3.65, left_shoulder=1.8, right_shoulder=3.0, opposing=None, surface="asphalt_sand_edge"),
    "desert2":  dict(lanes=[-1, 0], width=3.65, left_shoulder=1.2, right_shoulder=2.4, opposing=None, surface="asphalt_sand_edge"),
    "corridor": dict(lanes=[-3, -2, -1, 0, 1], width=3.65, left_shoulder=1.2, right_shoulder=3.0, opposing=-19.0, surface="asphalt_dense"),
    "marina":   dict(lanes=[0, 1], width=3.65, left_shoulder=0.6, right_shoulder=0.6, opposing=None, surface="asphalt_dense"),
    "boulevard": dict(lanes=[-1, 0, 1], width=3.65, left_shoulder=0.6, right_shoulder=0.6, opposing=-13.0, surface="asphalt_dense"),
    "ramp":     dict(lanes=[0, 1], width=3.65, left_shoulder=1.2, right_shoulder=2.4, opposing=None, surface="asphalt_dense"),
    "tunnel":   dict(lanes=[-1, 0], width=3.5, left_shoulder=0.75, right_shoulder=0.75, opposing=None, surface="concrete_fine"),
}
BORE_CLEAR_WIDTH, BORE_CROWN, TAPER = 10.5, 6.2, 180.0

METRO_OFFSET, METRO_RAIL_H, METRO_SOFFIT_H, TRAIN_H = 34.0, 9.0, 7.0, 3.7
METRO_SEGMENTS = ["B1_city_gate", "B2_tower_corridor", "B3_landmark_front", "C1_flyover_stack"]
LANDMARK_XY = (620.0, 17600.0)


def edges(section):
    """Paved limits relative to the ego lane centre: (left, right)."""
    s = SECTIONS[section]
    return (s["lanes"][0] - .5) * s["width"] - s["left_shoulder"], (s["lanes"][-1] + .5) * s["width"] + s["right_shoulder"]


def bore_range(seg_id, length):
    b = SEGMENTS[seg_id].get("bore")
    return None if b is None else (b[0], length if b[1] is None else b[1])


def edge_profile(seg_id, S):
    """Paved left/right edge per station; blends between the shared node section and the segment section."""
    seg = SEGMENTS[seg_id]
    own, a, b = (np.array(edges(k)) for k in (seg["section"], NODES[seg["a"]][5], NODES[seg["b"]][5]))
    br = bore_range(seg_id, S[-1])
    s0 = br[1] if br and br[0] == 0 else 0.0
    sm = lambda t: (lambda c: c * c * (3 - 2 * c))(np.clip(t, 0, 1))
    wa, wb = 1 - sm((S - s0) / TAPER), 1 - sm((S[-1] - S) / TAPER)
    e = own[None] + (a - own)[None] * wa[:, None] + (b - own)[None] * wb[:, None]
    return e[:, 0], e[:, 1]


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
                   0.48 * (x[i + 1] - x[i]) if i < len(x) - 2 else 0.95 * (x[i + 1] - x[i]), 260.0)
        m = np.abs(S - x[i]) < half
        u = S[m] - (x[i] - half)
        dg = g[i] - g[i - 1]
        Z[m] = z[i] - g[i - 1] * half + g[i - 1] * u + dg * u * u / (4 * half)
        GR[m] = g[i - 1] + dg * u / (2 * half)
    return Z, GR


def speed_profile(seg, S, K, a_lat=2.0, a_lon=0.9):
    v = np.minimum(seg["cruise"], np.sqrt(a_lat / np.maximum(np.abs(K), 1e-6)))
    v[0], v[-1] = NODES[seg["a"]][4], NODES[seg["b"]][4]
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
    """Rail-level centreline of the elevated line, extended straight past the last corridor node."""
    pts = [offset(all_samples(step)[k], METRO_OFFSET, METRO_RAIL_H) for k in METRO_SEGMENTS]
    out = np.vstack([p[:-1] for p in pts])
    tail = np.column_stack([np.full(60, METRO_OFFSET), 20500 + np.arange(60) * 20.0, np.full(60, 12.0)])
    return np.vstack([out, tail])
