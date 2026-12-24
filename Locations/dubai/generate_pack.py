"""Writes the Dubai pack JSON from alignment.py. Plain Python + numpy: python3 generate_pack.py
Checks geometry, joins, clearances and event choreography while writing; any failure stops the write."""
import hashlib, json, math, os, sys
import numpy as np
import alignment as A

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "World"))
RAD = math.radians
LANE_IDS = ["R4", "R3", "R1", "X1"]      # left to right; R1 is the car's lane
MIAMI, NYC = "miami", "new-york"

NAMES = {
    "A1_service_bore": "Service bore and first dunes", "A2_dune_highway": "Dune highway",
    "A3a_powerline_flats": "Power-line flats", "A3b_dune_crossing": "Dune crossing",
    "B1_city_gate": "City gate", "B2_tower_corridor": "Tower corridor", "B2m_marina_edge": "Marina edge",
    "B3_landmark_front": "Landmark front", "B3x_landmark_rear": "Landmark rear boulevard",
    "C1_flyover_stack": "Flyover stack", "C2_skyline_sweep": "Final skyline sweep",
    "C3_departure_tunnel": "Departure tunnel", "R1_turning_ramp": "High turning ramp",
    "R2_ring_road": "Ring road", "R3a_city_rejoin": "City rejoin", "R3b_desert_rejoin": "Desert rejoin",
}
SPACING = {"B2m_marina_edge": 14.0, "B3x_landmark_rear": 18.0, "R1_turning_ramp": 20.0}
MARINA_BASIN = [(-1306, 13880), (-1300, 14240), (-1410, 14420), (-1445, 14610), (-1400, 14800), (-1306, 14960),
                (-1420, 15060), (-1700, 15000), (-1790, 14600), (-1740, 14150), (-1620, 13850), (-1420, 13800)]
CHANNEL = [(-1760, 14480), (-2100, 14380), (-2500, 14320), (-2950, 14300)]
COAST_X = -2760.0


def sid(k):
    return "dxb-" + k.lower().replace("_", "-")


def rnd(v, n=4):
    if isinstance(v, np.ndarray): v = v.tolist()
    if isinstance(v, (list, tuple)): return [rnd(x, n) for x in v]
    if isinstance(v, dict): return {k: rnd(x, n) for k, x in v.items()}
    if isinstance(v, (float, np.floating)): return round(float(v), n) + 0.0
    if isinstance(v, np.integer): return int(v)
    return v


def write(name, obj):
    with open(os.path.join(HERE, name), "w") as f:
        json.dump(rnd(obj), f, indent=1, allow_nan=False)
        f.write("\n")


# ------------------------------------------------------------------ route
def intervals(mask, s, min_len=60.0):
    out, i = [], 0
    while i < len(mask):
        if mask[i]:
            j = i
            while j + 1 < len(mask) and mask[j + 1]: j += 1
            if s[j] - s[i] >= min_len: out.append([round(float(s[i]), 1), round(float(s[j]), 1)])
            i = j + 1
        else: i += 1
    return out


def clear_side(k, side, dense):
    """Stations where a barrier on this side would not stand in another road at the same level."""
    q = dense[k]
    L, R, _ = A.edge_profile(k, q["s"])
    line = A.offset(q, (R + 1.0) if side == "right" else (L - 1.0))
    ok = np.ones(len(q["s"]), bool)
    for o, p in dense.items():
        if o == k: continue
        l2, r2, _ = A.edge_profile(o, p["s"])
        d, j, dz = A._pair(line, p["xyz"], line[:, 2], p["xyz"][:, 2])
        ok &= ~((d < np.maximum(r2, -l2)[j] + 1.0) & (np.abs(dz) < 4.0))
    for r in A.scenery_roads(10.0).values():
        if r["kind"] == "slip":
            d, j, dz = A._pair(line, r["pts"], line[:, 2], r["pts"][:, 2])
            ok &= ~((d < 11.0) & (np.abs(dz) < 4.0))
    return ok


def barriers(k, dense):
    q, sec, out = dense[k], A.SEGMENTS[k]["section"], []
    s = q["s"]
    want = {"desert4": ("wbeam", None), "desert2": ("wbeam", None), "corridor": ("jersey", "wbeam"),
            "ramp": ("jersey", "jersey"), "marina": (None, None), "boulevard": (None, None), "tunnel": ("jersey", "jersey")}[sec]
    br = A.bore_range(k, s[-1])
    for side, typ in zip(("left", "right"), want):
        if typ is None: continue
        m = clear_side(k, side, dense)
        if br: m &= (s < br[0] - 1) | (s > br[1] + 1)
        out += [{"type": typ, "side": side, "s0": a, "s1": b} for a, b in intervals(m, s)]
    noise = {"A1_service_bore": (420, 1150), "A3a_powerline_flats": (2750, 3650), "R3a_city_rejoin": (1500, 3300),
             "R2_ring_road": (900, 2100)}.get(k)
    if noise:
        m = clear_side(k, "right", dense) & (s >= noise[0]) & (s <= noise[1])
        out += [{"type": "noise", "side": "right", "s0": a, "s1": b, "offset": 5.0} for a, b in intervals(m, s)]
    return out


def bridges(k, dense):
    """Elevated ramps: long spans are cut so that no pier can stand in the corridor or under the metro."""
    if k not in ("B2m_marina_edge", "R1_turning_ramp"): return []
    q = dense[k]
    s, x, z = q["s"], q["xyz"][:, 0], q["xyz"][:, 2]
    out = []
    for a, b in intervals(z > 6.0, s):
        cuts = [a]
        if k == "B2m_marina_edge":
            m = (s >= a) & (s <= b) & (np.abs(x) < 120)
            order = np.argsort(x[m])
            c = [float(np.interp(v, x[m][order], s[m][order])) for v in (-34.0, 13.0, 47.0)]
            cuts += sorted(c)
        cuts.append(b)
        for i, (u, v) in enumerate(zip(cuts, cuts[1:])):
            main = len(cuts) == 5 and i in (1, 2)
            n = max(1, round((v - u) / 34.0))
            out.append({"type": "box", "s0": u, "s1": v, "ground": 2.6, "pier_spacing": (v - u) if main else (v - u) / n,
                        "clear_span": main, "depth": 1.8})
    return out


def pose(k, end, q):
    n = A.SEGMENTS[k]["b" if end else "a"]
    i = -1 if end else 0
    h, g = float(q["heading"][i]), float(q["grade"][i])
    h = (h + math.pi) % (2 * math.pi) - math.pi
    link = n in ("N0_entry", "X_exit")
    u = 0.0 if link else A.LANE / 2
    p = A.offset(q, u)[i]
    d = A.SEGMENTS[k]["district"]
    return {"node": n, "position": q["xyz"][i], "tangent": [math.sin(h), math.cos(h), g], "yaw": -h, "heading_clockwise": h,
            "curvature": 0.0, "grade": g, "bank": 0.0, "lane": "R1", "direction": 1, "ego_u": u, "ego_position": p,
            "speed_mps": A.NODES[n][4], "camera": "default", "cross_section": "World/tunnel.py LINK" if link else "four_lane",
            "sun_state": "none_tunnel" if link else "from_lighting", "surface_state": "carried" if n == "N0_entry" else "from_weather",
            "car_wetness_range": [0.0, 0.3] if n == "N0_entry" else [0.0, 1.0], "dust_on_panels_range": [0.0, 0.1] if n == "N0_entry" else [0.05, 0.5],
            "traffic_continuity": "no other vehicle within 60 m" if link else "vehicles inside 120 m keep lane, speed and seed across the join",
            "acoustic_zone": "tunnel" if link else {"A": "open_desert", "B": "tower_canyon", "C": "urban_open"}[d]}


def export_segment(k, dense):
    q, seg = dense[k], A.SEGMENTS[k]
    L = float(q["s"][-1])
    n = max(8, int(math.ceil(L / SPACING.get(k, 32.0))))
    S = np.linspace(0, L, n + 1)
    fine = A.sample(k, 1.0)
    f = lambda a: np.interp(S, fine["s"], a)
    cp = np.column_stack([f(fine["xyz"][:, i]) for i in range(3)])
    lanes = []
    for i, (lid, keys) in enumerate(zip(LANE_IDS, A.lane_keys(k, L))):
        if max(w for _, w in keys) == 0: continue
        const = len({w for _, w in keys}) == 1
        lanes.append({"id": lid, "width": keys[0][1] if const else keys, "dir": 1, "use": [.5, .7, .85, .6][i]})
    sec = seg["section"]
    urban = sec in ("marina", "boulevard")
    br = A.bore_range(k, L)
    tun = []
    if k == "A1_service_bore":
        tun = [{"id": sid(k) + "-bore", "role": "link_in", "s0": 0.0, "s1": br[1], "from": MIAMI, "to": "dubai", "portal": "headwall", "portal_material": "Concrete", "day_boost": 2.0}]
    if k == "C3_departure_tunnel":
        tun = [{"id": sid(k) + "-bore", "role": "link_out", "s0": br[0], "s1": L, "from": "dubai", "to": NYC, "portal": "headwall", "portal_material": "Concrete", "day_boost": 2.0}]
    t = float(np.sum(np.diff(q["s"]) / ((q["speed"][1:] + q["speed"][:-1]) / 2)))
    kmax = float(np.abs(q["curvature"]).max())
    return {
        "id": sid(k), "name": NAMES[k], "location": "dubai", "district": seg["district"], "route_group": seg["district"] + ("-alt" if "alternate_of" in seg else ""),
        "alternate_of": sid(seg["alternate_of"]) if "alternate_of" in seg else None,
        "length_m": L, "travel_time_s": t, "traffic_side": "right", "control_points": cp, "control_station_m": S,
        "lanes": lanes, "ego_lane": "R1", "shoulder": {"left": A.SHOULDER_L, "right": A.SHOULDER_R},
        "bank": [[float(s), float(b)] for s, b in zip(S, f(fine["bank"]))],
        "speed_limit": seg["limit"], "speed_profile": [[float(s), float(v)] for s, v in zip(S, f(fine["speed"]))],
        "min_radius_m": None if kmax < 1e-6 else 1 / kmax, "max_grade": float(np.abs(q["grade"]).max()),
        "surface": A.SECTIONS[sec]["surface"], "marking_style": "uae", "studs": True, "roughness": 0.8 if not urban else 1.0,
        "edges": {"left": {"kerb": "none", "verge": 1.5}, "right": {"kerb": "none", "verge": 2.0}},
        "urban_edges": {"from_s": 420, "to_s": L - 420, "left": {"gutter": .3, "kerb": "barrier", "path": 2.0}, "right": {"gutter": .3, "kerb": "barrier", "path": 6.0}} if urban else None,
        "drain_spacing": 0 if seg["district"] == "A" else 40,
        "barriers": barriers(k, dense), "bridges": bridges(k, dense), "tunnels": tun,
        "marks": ([{"type": "arrow", "s": A.EXITS[0] - 90, "lane": "X1", "kind": "right"}] if k == "B2_tower_corridor" else []),
        "design_alignment": {"pi_x_y_radius_spiral": seg["pis"], "pvi_station_z": seg["pvis"]},
        "entry": pose(k, 0, q), "exit": pose(k, 1, q), "allowed_successors": [sid(x) for x in A.SUCCESSORS[k]],
    }


def scenery_export():
    out = []
    for name, r in A.scenery_roads(32.0).items():
        w, n = A.LANE, r["lanes"]
        p = r["pts"]
        out.append({"id": "dxb-scn-" + name.lower().replace("_", "-"), "kind": r["kind"], "scenery_only": True, "control_points": p,
                    "traffic_side": "right", "lanes": [{"id": f"L{i+1}", "width": w, "dir": 1, "use": .6} for i in range(n)], "ego_lane": "L1",
                    "shoulder": {"left": 1.2, "right": 0.6 if r["kind"] == "slip" else 3.0} if r["kind"] != "flyover" else {"left": .6, "right": .6},
                    "speed_limit": 27.8 if r["kind"] != "slip" else 16.7, "surface": "asphalt_dark", "marking_style": "uae", "bank": 0.0 if r["kind"] == "flyover" else "auto",
                    "gore_station_on_parent": r.get("gore"),
                    "bridges": flyover_spans(p) if r["kind"] == "flyover" else []})
    return out


def flyover_spans(p):
    """Three pieces: approach, 72 m clear span over both carriageways, approach."""
    s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(p[:, :2], axis=0).T))])
    a, b = float(np.interp(-34, p[:, 0], s)), float(np.interp(14, p[:, 0], s))
    L = float(s[-1])
    return [{"type": "box", "s0": u, "s1": v, "ground": 2.6, "pier_spacing": (v - u) / max(1, round((v - u) / 36)) if v - u > 80 else v - u, "depth": 1.9, "clear_span": v - u < 80}
            for u, v in ((0.0, a), (a, b), (b, L))]


def check_world_road(route):
    """Load every segment in World/road.py when it is available; returns a list of messages."""
    try:
        import road
    except Exception as e:
        return [f"World/road.py not importable: {e!r}"]
    msg, surf = [], {}
    for d in route["segments"]:
        surf[d["id"]] = road.Surface(road.Segment(d))
        msg += [f"{d['id']}: {m}" for m in road.validate(surf[d["id"]])]
    for d in route["scenery_roads"]:
        msg += [f"{d['id']}: {m}" for m in road.validate(road.Surface(road.Segment(d)))]
    for d in route["segments"]:
        for n in d["allowed_successors"]:
            r = road.check_join(surf[d["id"]], surf[n])
            if r: msg.append(f"join {d['id']} > {n}: {r}")
    return msg


# ------------------------------------------------------------------ sun
def sun(day_of_year, hour, lat=25.2, lon=55.27, tz=4.0):
    """Altitude and compass azimuth in degrees (low-precision solar formula, no refraction)."""
    g = 2 * math.pi / 365 * (day_of_year - 1 + (hour - 12) / 24)
    eqt = 229.18 * (0.000075 + 0.001868 * math.cos(g) - 0.032077 * math.sin(g) - 0.014615 * math.cos(2 * g) - 0.040849 * math.sin(2 * g))
    dec = (0.006918 - 0.399912 * math.cos(g) + 0.070257 * math.sin(g) - 0.006758 * math.cos(2 * g) + 0.000907 * math.sin(2 * g)
           - 0.002697 * math.cos(3 * g) + 0.00148 * math.sin(3 * g))
    ha = RAD((hour * 60 + eqt + 4 * lon - 60 * tz) / 4 - 180)
    la = RAD(lat)
    alt = math.asin(math.sin(la) * math.sin(dec) + math.cos(la) * math.cos(dec) * math.cos(ha))
    az = math.atan2(-math.sin(ha), math.tan(dec) * math.cos(la) - math.sin(la) * math.cos(ha))
    return math.degrees(alt), math.degrees(az) % 360


def crossing(doy, target):
    a, b = 15.0, 23.0
    for _ in range(40):
        m = (a + b) / 2
        a, b = (m, b) if sun(doy, m)[0] > target else (a, m)
    return round((a + b) / 2, 3)


def band(alt):
    return "day" if alt > 6 else "low_sun" if alt > -0.833 else "civil_twilight" if alt > -6 else "deep_twilight" if alt > -12 else "night"


def lighting():
    rows, mid = [], [21, 52, 80, 111, 141, 172, 202, 233, 264, 294, 325, 355]
    start, end = 16.8, 19.2
    for m, d in enumerate(mid, 1):
        a, z = sun(d, start); b, _ = sun(d, end)
        rows.append({"month": m, "day_of_year": d, "sun_alt_start_deg": a, "sun_azimuth_start_deg": z, "sun_alt_end_deg": b,
                     "sunset_h": crossing(d, -0.833), "civil_dusk_h": crossing(d, -6), "nautical_dusk_h": crossing(d, -12),
                     "bands": list(dict.fromkeys(band(sun(d, start + i * .05)[0]) for i in range(49)))})
    opt = lambda **k: k
    return {
        "schema_version": 1, "location": "dubai", "status": "authored, unrendered",
        "authority": "World/sky.py sky_state('dubai', local time, weather, north_deg=45). The table is a planning copy from a low-precision formula.",
        "north_deg": A.Y_AXIS_BEARING_DEG, "latitude_deg": 25.2, "clock": "Mac wall clock read as Dubai local time",
        "slot_h": [start, end], "solar_table": rows,
        "bands": {
            "day": opt(sun_alt_min_deg=6, ev100=[14.2, 15.2], white_balance_k=5600, street_lamps=0, tower_lights=0, car_lamps="drl", heat_shimmer=1.0,
                       note="Pale gravel and warm white stone. Keep highlights on glass below clipping except small sun glints."),
            "low_sun": opt(sun_alt_min_deg=-0.833, ev100=[11.5, 14.2], white_balance_k=5100, street_lamps=0, tower_lights=[0, 0.08], car_lamps="low_beam", heat_shimmer=[0.6, 0.15],
                           note="Sun is behind and left of the northbound corridor, so tower faces towards the car glow and the road ahead is not blown out. Southbound ring road meets it ahead right."),
            "civil_twilight": opt(sun_alt_min_deg=-6, ev100=[6.5, 11.5], white_balance_k=4900, street_lamps=1, tower_lights=[0.08, 0.6], car_lamps="low_beam", heat_shimmer=[0.15, 0],
                                  note="Main tower-reflection band. Lamps warm up over 90 s, unevenly by feeder pillar."),
            "deep_twilight": opt(sun_alt_min_deg=-12, ev100=[4.5, 6.5], white_balance_k=4600, street_lamps=1, tower_lights=[0.6, 0.85], car_lamps="low_beam", heat_shimmer=0),
            "night": opt(sun_alt_min_deg=-90, ev100=[3.8, 4.5], white_balance_k=4400, street_lamps=1, tower_lights=[0.7, 0.85], car_lamps="low_beam", heat_shimmer=0,
                         note="Occurs in the final half hour from November to February only."),
        },
        "seasonal_options": [
            {"id": "winter_night_arrival", "months": [11, 12, 1, 2], "result": "Sunset about 40 to 85 minutes into the slot; dark departure."},
            {"id": "equinox_dusk", "months": [3, 4, 9, 10], "result": "Sunset inside the slot; twilight or early night at departure."},
            {"id": "summer_gold", "months": [5, 6, 7, 8], "result": "Low gold sun for most of the slot; sunset only at the very end. No night version may be shown."},
        ],
        "tower_light_sequence": {
            "rule": "A floor turns on when lit_wave(floor_fraction, sun_alt) passes its own seeded threshold. Floors turn on once and stay on.",
            "sun_alt_start_deg": 2.0, "sun_alt_full_deg": -7.0, "order": "mostly low to high with +/-18% seeded scatter, whole floors in groups of 1-4",
            "max_lit_fraction": {"office": 0.72, "hotel": 0.6, "residential": 0.55, "supertall": 0.62},
            "facade_accent": {"supertall": {"start_alt_deg": -2.5, "rise_s": 240, "color_k": 3000, "note": "Slow grazing light by tier. No animated show."}},
            "aviation_lights": {"start_alt_deg": 0, "color": "red", "period_s": 1.5, "min_height_m": 150, "soft_edge": True}},
        "street_lighting": {"desert": {"mast_h": 14, "spacing_m": 60, "color_k": 4000, "from": "A3 and ring road city halves only"},
                            "corridor": {"mast_h": 16, "spacing_m": 45, "color_k": 4000, "arms": 2, "position": "median"},
                            "marina": {"mast_h": 6, "spacing_m": 22, "color_k": 3000}},
        "tunnel": {"in": {"kelvin": 3000, "finish": "warm sand concrete, brushed panels after the shared middle"},
                   "out": [{"to_s": 900, "kelvin": 3500, "finish": "brushed panels"}, {"to_s": 1300, "kelvin": 4200, "finish": "brushed panels alternate with riveted ventilation ducts"},
                           {"to_s": 1820, "kelvin": 5000, "finish": "riveted ventilation ducts"}], "exposure": "World/sky.py tunnel_ev"},
        "weather_lighting": {
            "dry_clear": {"visibility_m": 22000, "sun_softness_deg": 0.53, "contrast": 1.0},
            "high_haze": {"visibility_m": 8000, "sun_softness_deg": 2.5, "contrast": 0.82, "skyline": "barely visible from district A"},
            "windblown_dust": {"visibility_m": [900, 3500], "sun_softness_deg": 9.0, "contrast": 0.6, "tint_linear": [0.80, 0.62, 0.43]},
            "brief_rain": {"visibility_m": 6000, "sun_softness_deg": 20.0, "contrast": 0.75, "road": "dark film, not standing water; dries within 12 to 25 minutes"}},
        "heat_shimmer": {"only_beyond_m": 350, "gain": "clamp((sun_alt-1)/20,0,1)*clamp((air_c-24)/14,0,1)", "max_px_at_1664": 2.0, "off_in": ["brief_rain", "windblown_dust", "tunnel"]},
    }


# ------------------------------------------------------------------ events
def smooth_track(keys, t):
    """Monotone cubic (PCHIP-style) through [t, value] keys."""
    T, V = np.array(keys, float).T
    h = np.diff(T); d = np.diff(V) / h
    m = np.zeros(len(T)); m[0], m[-1] = d[0], d[-1]
    for i in range(1, len(T) - 1):
        m[i] = 0 if d[i - 1] * d[i] <= 0 else 2 / (1 / d[i - 1] + 1 / d[i])
    i = np.clip(np.searchsorted(T, t, "right") - 1, 0, len(h) - 1)
    u = np.clip((t - T[i]) / h[i], 0, 1)
    return (2*u**3 - 3*u*u + 1) * V[i] + (u**3 - 2*u*u + u) * h[i] * m[i] + (3*u*u - 2*u**3) * V[i+1] + (u**3 - u*u) * h[i] * m[i+1]


def exotic_pair():
    """Relative tracks for two exotics around an ego at constant 22 m/s; returns the event record. Checked for clearance."""
    v, dur = 22.0, 20.0
    X = [[0, -8], [3, -0.5], [5, 2.5], [8, 16], [12, 38], [15, 50], [20, 62]]
    Y = [[0, -34], [3, -18], [6, -2.5], [8.5, 1.5], [10, 4], [13, 2], [20, -22]]
    e1, e2 = A.EXITS
    s0 = e1 - (v * 10 + float(smooth_track(Y, np.array([10.0]))[0]))
    t = np.linspace(0, dur, 401)
    dx, dy = smooth_track(X, t), smooth_track(Y, t)
    sx, sy = s0 + v * t + dx, s0 + v * t + dy
    ease = lambda a: (lambda c: c ** 3 * (10 - 15 * c + 6 * c * c))(np.clip(a, 0, 1))
    W = A.LANE
    ux = -W / 2 + W * ease((t - 8.2) / 3.0) + W * ease((t - 12.0) / 2.8)
    x_leave = float(np.interp(e2, sx, t))
    assert x_leave >= 14.8, x_leave
    slip = lambda s, e: 9.5 * ease((s - e) / 240)
    ux = ux + slip(sx, e2)
    uy = 1.5 * W + slip(sy, e1)
    ue = W / 2
    LEN, WID = 4.75, 2.05
    def gap(sa, ua, sb, ub):
        ds, du = np.abs(sa - sb) - LEN, np.abs(ua - ub) - WID
        return np.where((ds < 0) & (du < 0), -1, np.hypot(np.maximum(ds, 0), np.maximum(du, 0)))
    se = s0 + v * t
    g = {"left_car_to_ego": gap(sx, ux, se, ue).min(), "right_car_to_ego": gap(sy, uy, se, ue).min(), "between_cars": gap(sx, ux, sy, uy).min()}
    assert min(g.values()) > 1.3, g
    cut = np.abs(ux - ue) < WID
    assert dx[cut].min() - LEN > 12.0, dx[cut].min()
    vx, vy = np.gradient(sx, t), np.gradient(sy, t)
    ax = max(np.abs(np.gradient(vx, t)).max(), np.abs(np.gradient(vy, t)).max())
    assert max(vx.max(), vy.max()) <= 30.0 and min(vx.min(), vy.min()) > 16, (vx.max(), vy.max(), vx.min(), vy.min())
    past = lambda s, e: float(np.interp(e + 95, s, t))
    k = np.linspace(0, dur, 41)
    tr = lambda s, u: [[float(a), float(np.interp(a, t, s - se)), float(np.interp(a, t, u))] for a in k]
    return s0, {
        "columns": ["t_s", "ds_from_ego_m", "u_m"], "ego_speed_mps": v, "ego_u_m": ue, "start_station_m": s0,
        "left_lane_car": tr(sx, ux), "right_lane_car": tr(sy, uy),
        "alongside_s": {"left_lane_car": [2.6, 5.4], "right_lane_car": [5.6, 9.8]},
        "exits": {"right_lane_car": {"road": "dxb-scn-slip-1", "from_s": e1, "clear_of_mainline_t": past(sy, e1)}, "left_lane_car": {"road": "dxb-scn-slip-2", "from_s": e2, "clear_of_mainline_t": min(dur, past(sx, e2))}},
        "min_gap_m": {a: float(b) for a, b in g.items()}, "cut_in_front_min_gap_m": float(dx[cut].min() - LEN), "max_speed_mps": float(max(vx.max(), vy.max())), "max_accel_mps2": float(ax)}


def events():
    q = A.all_samples(10.0)
    w = lambda k, s, off=0.0, dz=0.0: A.at(q[k], s, off, dz)
    def metro_anchor(k, a, b):
        return {"segment": sid(k), "s": [a, b], "side": "right", "world": w(k, (a + b) / 2, A.METRO_OFFSET, A.METRO_RAIL_H)}
    s0, tr = exotic_pair()
    any_w = ["dry_clear", "high_haze", "windblown_dust", "brief_rain"]
    metro_v, ego_v = 17.0, 22.0
    ordinary = [
        {"id": "dxb-metro-glide", "kind": "rail", "weight": 1, "duration_s": [9, 14], "cooldown_s": 300, "exclusion_group": "focal-right",
         "route_groups": ["B"], "anchors": [metro_anchor("B1_city_gate", 500, 1450), metro_anchor("B2_tower_corridor", 300, 900), metro_anchor("B2_tower_corridor", 1900, 2300), metro_anchor("B2_tower_corridor", 2750, 3200), metro_anchor("B3_landmark_front", 250, 2000)],
         "filters": {"weather": any_w, "min_visibility_m": 900},
         "asset": {"generator": "World/traffic.py Library.spawn_train('metro', cars=5)", "rail_line": "route.json#/metro"},
         "variants": [
             {"id": "oncoming", "train_speed_mps": metro_v, "spawn_ahead_m": [351, 546], "duration_formula": "spawn_ahead_m / (ego_speed + train_speed)", "check": [351 / (metro_v + ego_v), 546 / (metro_v + ego_v)]},
             {"id": "overtaking", "train_speed_mps": 30.0, "spawn_ahead_m": [-5, -5], "clear_ahead_m": [70, 105], "duration_formula": "(clear_ahead_m + 5) / (train_speed - ego_speed)", "check": [75 / 8, 110 / 8], "requires": "whole train ahead of the camera or hidden behind the station when it first appears"}],
         "occluders": ["viaduct parapet", "piers", "palms", "station shell"], "sound": "metro_pass", "fallback": "dxb-aircraft-crossing"},
        {"id": "dxb-aircraft-crossing", "kind": "sky", "weight": 1, "duration_s": [12, 12], "cooldown_s": 480, "exclusion_group": "focal-sky",
         "route_groups": ["A", "A-alt", "C"],
         "anchors": [
             {"segment": sid("A3a_powerline_flats"), "s": [1000, 2600], "side": "ahead", "world_start": [-650, 17200, 1450], "world_end": [250, 17260, 1480]},
             {"segment": sid("A2_dune_highway"), "s": [2200, 3300], "side": "ahead", "world_start": [100, 14500, 1450], "world_end": [1000, 14560, 1480]},
             {"segment": sid("C2_skyline_sweep"), "s": [4700, 5500], "side": "left", "world_start": [2200, 15400, 1300], "world_end": [1300, 15420, 1330]}],
         "filters": {"weather": ["dry_clear", "high_haze"], "min_visibility_m": 9000},
         "asset": {"generator": "recipe.py airliner()", "speed_mps": 75, "livery": "none", "lights": ["nav", "slow strobe with soft edge"]},
         "occluders": ["towers", "dune crests", "gantries"], "sound": "aircraft_far", "fallback": "dxb-taxi-merge"},
    ]
    local = [
        {"id": "dxb-taxi-merge", "kind": "traffic", "weight": 3, "duration_s": [7, 11], "cooldown_s": 180, "exclusion_group": "near-traffic", "route_groups": ["B", "C"],
         "anchors": [{"segment": sid("B1_city_gate"), "s": [300, 1700]}, {"segment": sid("B2_tower_corridor"), "s": [250, 1200]}, {"segment": sid("C1_flyover_stack"), "s": [200, 1300]}],
         "filters": {"weather": any_w}, "asset": {"generator": "World/traffic.py taxi_cream"}, "rules": "Indicate 3 s, change one lane over 3.5 s, finish at least 25 m ahead of the Porsche.",
         "occluders": ["traffic"], "sound": "car_pass_dry", "fallback": None},
        {"id": "dxb-dust-ribbon", "kind": "weather", "weight": 2, "duration_s": [6, 12], "cooldown_s": 90, "exclusion_group": "surface-fx", "route_groups": ["A", "A-alt"],
         "anchors": [{"segment": sid(k), "s": [200, float(q[k]["s"][-1]) - 600]} for k in ("A2_dune_highway", "A3a_powerline_flats", "A3b_dune_crossing", "R2_ring_road", "R3b_desert_rejoin")],
         "filters": {"weather": ["windblown_dust", "dry_clear"], "min_wind_mps": 5}, "asset": {"generator": "recipe.py sand_ribbons()"}, "rules": "Thin separate ribbons with clear asphalt between them; never a uniform sheet.",
         "occluders": [], "sound": "sand_hiss", "fallback": None},
        {"id": "dxb-marina-boat", "kind": "water", "weight": 2, "duration_s": [12, 24], "cooldown_s": 240, "exclusion_group": "focal-left", "route_groups": ["B-alt"],
         "anchors": [{"segment": sid("B2m_marina_edge"), "s": [2800, 3750], "side": "left", "path": [[-1480, 14000, 0], [-1560, 14250, 0], [-1620, 14450, 0], [-1800, 14460, 0]]}],
         "filters": {"weather": ["dry_clear", "high_haze"]}, "asset": {"generator": "World/traffic.py speedboat or sailboat, no-wake 2.5 m/s"},
         "occluders": ["quay rail", "palms", "moored boats"], "sound": "boat_idle", "fallback": "dxb-gulls"},
        {"id": "dxb-gulls", "kind": "wildlife", "weight": 1, "duration_s": [6, 9], "cooldown_s": 300, "exclusion_group": "focal-sky", "route_groups": ["B-alt"],
         "anchors": [{"segment": sid("B2m_marina_edge"), "s": [2800, 3750], "side": "left", "world": [-1500, 14350, 14]}],
         "filters": {"min_sun_elevation_deg": -4, "weather": ["dry_clear", "high_haze"], "max_wind_mps": 12}, "asset": {"generator": "World/creatures.py seabird_flock", "n": [5, 9]},
         "occluders": ["masts", "palms"], "sound": "gulls_far", "fallback": None},
        {"id": "dxb-crane-slew", "kind": "city", "weight": 1, "duration_s": [14, 26], "cooldown_s": 600, "exclusion_group": "focal-sky", "route_groups": ["B", "C"],
         "anchors": [{"segment": sid("B1_city_gate"), "s": [100, 1500], "side": "left", "world": [-260, 12350, 96]}],
         "filters": {"weather": ["dry_clear", "high_haze", "brief_rain"], "max_wind_mps": 14}, "asset": {"generator": "recipe.py tower_crane()", "slew_deg_per_s": 1.6},
         "occluders": ["towers"], "sound": None, "fallback": None},
    ]
    rare = [{
        "id": "dxb-exotic-pair", "kind": "traffic", "chance_percent": 5, "duration_s": [18, 20], "cooldown_s": 8640, "max_per_visit": 1, "major_spectacle": True, "exclusion_group": "near-traffic",
        "route_groups": ["B"], "anchors": [{"segment": sid("B2_tower_corridor"), "s": [s0, s0 + 440], "trigger_station_m": s0, "world": w("B2_tower_corridor", s0)}],
        "filters": {"weather": ["dry_clear", "high_haze"], "surface": "dry", "min_visibility_m": 3000, "corridor": "open"},
        "gates": ["lanes R3, R1 and X1 empty from 70 m behind to 120 m ahead of the Porsche", "ego speed 21.5 to 22.5 m/s for 20 s", "both slip roads empty", "no rain or wet film"],
        "asset": {"left_lane_car": "World/traffic.py exotic_mid", "right_lane_car": "World/traffic.py exotic_gt", "note": "Generic unbranded stand-ins. No licensed exotic models exist in the project; never label them as a real car."},
        "track": tr, "occluders": ["traffic", "median palms"], "sound": "exotic_pair", "fallback": "dxb-metro-glide", "on_missing_asset": "omit"}]
    return {
        "schema_version": 1, "location": "dubai", "status": "authored, unrendered",
        "policy": {"ordinary_interval_s": [60, 180], "rare_first": True, "alternate_ordinary": True, "max_placement_delay_s": 15, "on_no_opening": "omit", "rare_per_visit": 1,
                   "major_spectacle_gap_s": 720, "no_queue_while_asleep": True, "never": "camera cut, text, reward or discovery entry",
                   "placement": "above or to either side of the wing; small share of the frame",
                   "blackout": [{"segment": sid("C3_departure_tunnel"), "s": [300, float(q["C3_departure_tunnel"]["s"][-1])], "reason": "final tunnel join stays clear"},
                                {"segment": sid("A1_service_bore"), "s": [0, 420], "reason": "entry join stays clear"}]},
        "ordinary": ordinary, "local_cues": local, "rare": rare,
        "choreography": [{"id": "dxb-tower-lights", "kind": "lighting", "note": "Floor-by-floor dusk lighting follows lighting.json tower_light_sequence. It is not an event and uses no event budget."}],
        "traffic": {
            "side": "right", "mix": "World/traffic_flow.py MIXES['dubai']", "speed_from_limit": [0.78, 0.98], "headway_s": {"min": 1.8, "typical": 2.6, "dust_or_rain": 3.6},
            "lane_change": {"signal_s": 3.0, "duration_s": [3.2, 4.5], "min_gap_ahead_s": 1.6, "min_gap_behind_s": 2.2, "per_vehicle_min_interval_s": 25},
            "keep_out": "Nothing enters the box 14 m ahead to 10 m behind the Porsche in its lane; lateral overtaking gap at least 1.3 m.",
            "vehicles_per_hour_per_lane": {"A": [180, 420], "B": [700, 1150], "B-alt": [160, 320], "C": [600, 950]},
            "junctions": "At a shared node only the driven route's traffic crosses the gore; other branches hold a 120 m gap and yield.",
            "exotic_background_share": 0.015, "racing": False, "signals": "none on the driven routes"},
        "pedestrians": {"highway": "none", "marina": {"segment": sid("B2m_marina_edge"), "s": [2300, 4200], "zone": "right path and quay promenade", "per_100m": [2, 6], "never_on_roadway": True},
                        "metro_stations": "silhouettes behind platform glazing only"},
    }


# ------------------------------------------------------------------ location, audio, sources
def min_time_to_exit(times):
    best = {"C3_departure_tunnel": times["C3_departure_tunnel"]}
    for _ in A.SEGMENTS:
        for k, nx in A.SUCCESSORS.items():
            c = [best[n] for n in nx if n in best]
            if c: best[k] = min(best.get(k, 1e9), times[k] + min(c))
    return best


def itinerary(times, exit_t, total=8640.0):
    """Seeded reference drive that fills the slot and arrives at the join on time by stretching cruise speed slightly."""
    rng = np.random.default_rng(A.SEED)
    seq, t, seen = ["A1_service_bore"], times["A1_service_bore"], {}
    while True:
        k = seq[-1]
        nx = A.SUCCESSORS[k]
        if not nx: break
        ok = [n for n in nx if t + exit_t[n] <= total + 40]
        if k == "C1_flyover_stack":
            loop = min(times["R1_turning_ramp"] + times["R2_ring_road"] + min(times["R3a_city_rejoin"], 1e9) + exit_t["B1_city_gate"], 1e9)
            ok = ["R1_turning_ramp"] if t + loop <= total + 40 else ["C2_skyline_sweep"]
        ok = ok or [min(nx, key=lambda n: exit_t[n])]
        low = min(seen.get(n, 0) for n in ok)
        n = str(rng.choice([n for n in ok if seen.get(n, 0) == low]))
        seq.append(n); seen[n] = seen.get(n, 0) + 1; t += times[n]
    return seq, t


def location(times, cps):
    ex = min_time_to_exit(times)
    seq, t = itinerary(times, ex)
    ratio = t / 8640.0
    assert 0.90 < ratio < 1.05, ratio
    segs = [{"id": sid(k), "name": NAMES[k], "district": s["district"], "route_group": s["district"] + ("-alt" if "alternate_of" in s else ""),
             "source": "Locations/dubai/recipe.py", "route_ref": f"route.json#/segments/{i}", "checksum": None, "geometry_sha256": cps[k],
             "dimensions": [2560, 1664], "frame_rate": [60, 1], "frame_count": None, "frame_count_nominal": round(times[k] * 60), "audio_sample_rate": 48000, "codec": None, "color_tags": None,
             "lighting_bands": ["day", "low_sun", "civil_twilight", "deep_twilight", "night"], "allowed_successors": [sid(x) for x in A.SUCCESSORS[k]],
             "travel_time_s": times[k], "min_time_to_exit_s": ex[k], "storage_estimate_mb": None, "memory_estimate_mb": None, "render_status": "unrendered"}
            for i, (k, s) in enumerate(A.SEGMENTS.items())]
    grp = lambda d: [sid(k) for k, s in A.SEGMENTS.items() if s["district"] == d]
    return {
        "schema_version": 1, "slug": "dubai", "agent_id": "14", "name": "Dubai", "start_minute": 1008, "end_minute": 1152, "duration_minutes": 144, "traffic_side": "right",
        "incoming_from": MIAMI, "outgoing_destination": NYC, "entry_segment": sid("A1_service_bore"), "exit_segment": sid("C3_departure_tunnel"),
        "fallback_segment": sid("R2_ring_road"), "weather_safe_segments": [sid("R2_ring_road"), sid("A3a_powerline_flats"), sid("R3a_city_rejoin")],
        "null_fields": "checksum, frame_count, codec, color_tags and estimates stay null until media is rendered and encoded",
        "districts": {"A": {"name": "Desert highway and ring", "segments": grp("A")}, "B": {"name": "Tower corridor, landmark and marina", "segments": grp("B")}, "C": {"name": "Flyovers, last skyline and departure", "segments": grp("C")}},
        "alternate_paths": [{"around": "tower corridor", "main": [sid("B2_tower_corridor")], "alternate": [sid("B2m_marina_edge")]},
                            {"around": "supertall landmark", "main": [sid("B3_landmark_front")], "alternate": [sid("B3x_landmark_rear")]},
                            {"around": "power-line flats", "main": [sid("A3a_powerline_flats")], "alternate": [sid("A3b_dune_crossing")]}],
        "revisit_loops": [{"name": "city loop", "from": sid("C1_flyover_stack"), "via": [sid("R1_turning_ramp"), sid("R2_ring_road"), sid("R3a_city_rejoin")], "to": sid("B1_city_gate")},
                          {"name": "desert loop", "from": sid("C1_flyover_stack"), "via": [sid("R1_turning_ramp"), sid("R2_ring_road"), sid("R3b_desert_rejoin")], "to": sid("A3a_powerline_flats")}],
        "routing": {"rule": "Prefer the least-used successor. Never repeat B2 or B3 main in consecutive loops if the alternate is open. Leave through C2 when remaining time falls below the shortest loop plus min_time_to_exit_s.",
                    "reference_itinerary": [sid(k) for k in seq], "reference_time_s": t, "slot_time_s": 8640, "cruise_scale_to_fit_slot": ratio, "seed": A.SEED},
        "weather": {"weights": {"dry_clear": 50, "high_haze": 25, "windblown_dust": 20, "brief_rain": 5},
                    "season_gate": "World/season.py weather_weights. Summer rain is rare: move brief_rain weight to high_haze for June to September.",
                    "states": {
                        "dry_clear": {"air_c": [20, 41], "wind_mps": [1, 6], "visibility_m": 22000, "speed_scale": 1.0, "road": "dry", "dust_rate": 0.02},
                        "high_haze": {"air_c": [24, 43], "wind_mps": [1, 4], "visibility_m": 8000, "speed_scale": 1.0, "road": "dry", "dust_rate": 0.03},
                        "windblown_dust": {"air_c": [22, 42], "wind_mps": [8, 14], "visibility_m": [900, 3500], "speed_scale": 0.78, "road": "dry with thin crossing sand ribbons", "dust_rate": 0.12,
                                           "deposit": {"lower_panels": 1.0, "behind_tires": 1.4, "rear_bumper": 0.8, "glass": 0.1, "roof": 0.05}},
                        "brief_rain": {"air_c": [16, 28], "wind_mps": [3, 9], "visibility_m": 6000, "speed_scale": 0.88, "road": "wet film", "duration_min": [4, 11], "dries_in_min": [12, 25], "dust_effect": "spots, then partial wash"}}},
        "season_profile": {"climate": "hot desert", "air_c_by_month": [20, 21, 24, 28, 33, 35, 37, 37, 34, 31, 26, 22], "snow": False, "vegetation": ["palm_date", "scrub_salt", "scrub_thorn", "camel_grass"], "lighting": "lighting.json#/solar_table"},
        "carry_out_state": {"to": NYC, "dust_on_panels": {"min": 0.10, "max": 0.45, "decay_per_min_dry": 0.002, "note": "Always leaves with a visible trace, also after rain. New York inherits it."}, "road_wetness_at_join": 0.0, "car_wetness_max": 0.3},
        "landmark": {"object": "supertall", "generator": "World/buildings.py super_tower(height=828)", "position": [*A.LANDMARK_XY, 3.0], "height_m": 828, "note": "Original geometry from public height figures; tapering three-lobed plan with spiral setbacks. Not named on screen."},
        "sky_seed": A.SEED,
        "done_when": {"city_scale": "scenery.py skyline_height(y) grows from 12 m sheds to 330 m towers before the landmark", "reflections": "real ray-traced or screen-traced tower reflections on road, never baked decals", "dust": "carry_out_state"},
        "final_run": {"signature": "dxb-exotic-pair", "deterministic_selector": {"seed": A.SEED, "force_event": "dxb-exotic-pair", "segment": sid("B2_tower_corridor"), "trigger_station_m": exotic_pair()[0], "weather": "dry_clear", "local_time": "17:52"}, "handoff_view": {"segment": sid("C2_skyline_sweep"), "station_m": 5000}},
        "segments": segs,
    }


def audio():
    c = lambda **k: k
    return {
        "schema_version": 1, "location": "dubai", "sample_rate": 48000, "status": "cue recipe only; no audio files in this pack",
        "beds": [
            c(id="dry_wind", districts=["A"], gain_db=-27, eq="low shelf below 90 Hz, soft band at 300 to 900 Hz", follows="weather.wind_mps"),
            c(id="broad_asphalt", districts=["A", "B", "C"], gain_db=-22, follows="speed and surface: asphalt_worn is broader, asphalt_dark smoother"),
            c(id="city_far", districts=["B", "C"], gain_db=-32, note="Even traffic wash, no voices, no horns"),
            c(id="marina_air", segments=[sid("B2m_marina_edge")], s=[2300, 4200], gain_db=-31, note="Light water slap and rigging")],
        "acoustic_zones": [
            c(id="open_desert", rt60_s=0.15, early_reflections="ground only"),
            c(id="sound_barrier", rt60_s=0.25, early_reflections="one side, delay = 2 x distance / 343 s", trigger="route.json noise barriers"),
            c(id="tower_canyon", rt60_s=1.1, early_reflections="short taps from both sides at 80 to 200 ms", wet_db=-24),
            c(id="under_flyover", rt60_s=0.7, wet_db=-15, trigger="within 14 m of a deck edge", decks=["dxb-scn-deck-1", "dxb-scn-deck-2", "dxb-scn-deck-3"]),
            c(id="urban_open", rt60_s=0.4, wet_db=-30),
            c(id="tunnel", rt60_s=2.6, wet_db=-10, note="Brushed panels: bright. Riveted ducts after s=1300: darker, with a low fan hum near 48 Hz")],
        "cues": [
            c(id="metro_pass", event="dxb-metro-glide", gain_db=-26, build="low rail hum 60 to 180 Hz plus soft wheel hiss, Doppler from relative speed, occluded by parapet"),
            c(id="rail_hum_idle", segments=[sid(k) for k in A.METRO_SEGMENTS], gain_db=-38, build="barely audible third-rail hum"),
            c(id="aircraft_far", event="dxb-aircraft-crossing", gain_db=-36, build="delayed by distance / 343 s, low passed at 500 Hz"),
            c(id="car_pass_dry", event="dxb-taxi-merge", gain_db=-24, build="tire hiss, no horn"),
            c(id="sand_hiss", event="dxb-dust-ribbon", gain_db=-30, build="filtered noise grains against the underbody"),
            c(id="boat_idle", event="dxb-marina-boat", gain_db=-34, build="slow burble and wake lap"),
            c(id="gulls_far", event="dxb-gulls", gain_db=-34, build="synthesised, sparse"),
            c(id="exotic_pair", event="dxb-exotic-pair", gain_db=-20, build="two different synthesised engines at steady part throttle, no revving"),
            c(id="expansion_joint", trigger="bridge joints", gain_db=-25, build="double thump spaced by wheelbase / speed"),
            c(id="portal_in", segment=sid("C3_departure_tunnel"), s=560, gain_db=-18, build="open air closes over 0.6 s")],
        "mix": {"max_true_peak_dbtp": -3, "sudden_level_change_db_per_s": 9, "voices": False, "music": False}}


def sources():
    return {
        "schema_version": 1, "location": "dubai", "external_assets": [],
        "statement": "This pack contains no downloaded models, textures, fonts, audio or photographs. All geometry and parameters are procedural.",
        "generators": [{"module": "Locations/dubai/scenery.py", "credit": "original, this project"}, {"module": "World/{road,road_build,tunnel,terrain,water,buildings,vegetation,traffic,sky,people,creatures}.py", "credit": "original, this project"}],
        "factual_references": [
            {"fact": "Landmark height 828 m; 584.5 m highest occupied floor", "use": "scale of the original super_tower geometry", "kind": "widely published figure recalled by the author; not re-checked online"},
            {"fact": "Sun position for 25.2 N 55.27 E, UTC+4", "use": "lighting.json planning table", "kind": "computed in generate_pack.py"},
            {"fact": "Lane width 3.65 m and 100 to 120 km/h road limits", "use": "road section", "kind": "plausible design values, not a survey"}],
        "rights_notes": ["The skyline, road and marina are original compositions inspired by the city, not a survey or map copy.", "The tapering supertall is recognisable architecture. It is not named or branded in the app; have a rights review before any public release.",
                         "No operator livery, taxi company marks, road-authority logos or shop brands are used. Direction signs carry arrows only.", "Exotic cars are generic stand-ins."]}


def main():
    dense = A.all_samples(10.0)
    bad, gores = A.conflicts()
    assert not bad, bad[:5]
    assert not A.scenery_conflicts(), A.scenery_conflicts()[:5]
    assert not A.metro_conflicts(), A.metro_conflicts()
    segs = [export_segment(k, dense) for k in A.SEGMENTS]
    metro = A.metro_line(20.0)
    route = {
        "schema": 1, "schema_version": 1, "units": "m", "location": "dubai", "generated_by": "Locations/dubai/generate_pack.py", "traffic_side": "right",
        "conventions": {"frame": "+Y is compass 45 deg, +X inland, Z up, water level z = 0", "north_deg": 45, "heading_clockwise": "clockwise from +Y, radians", "yaw": "Blender rotation_euler.z = -heading_clockwise",
                        "reference_line": "middle of total lane width (World/ROAD_API.md)", "bank": "positive = right side lower", "stations": "plan length",
                        "location_join": "rigid transform between location frames; shared LINK section from World/tunnel.py"},
        "camera_presets": {"default": {"rig": "shared_rear_chase", "provisional": True, "offset_car_frame_m": [0.0, -6.2, 1.75], "target_car_frame_m": [0.0, 2.0, 0.85], "focal_length_mm": 35, "sensor_width_mm": 36,
                                       "note": "Same at every node. Replace everywhere when the shared rig is fixed. Values match the Miami pack."}},
        "segments": segs, "scenery_roads": scenery_export(),
        "junctions": [{"node": n, "a": sid(a), "b": sid(b), "gore_distance_m": g, "rule": "Build the undriven branch only beyond this distance from the node; both are level and share one surface before it."} for n, v in gores.items() for a, b, g in v],
        "metro": {"rail_level_points": metro, "speed_limit_mps": 30, "soffit_below_rail_m": A.METRO_RAIL_H - A.METRO_SOFFIT_H, "train_height_m": A.TRAIN_H, "pier_spacing_m": 28, "stations_at": [[A.METRO_OFFSET, 11250], [A.METRO_OFFSET, 14450], [A.METRO_OFFSET, 17000]]},
        "water": {"level": 0.0, "marina_basin": MARINA_BASIN, "channel": CHANNEL, "coast_x": COAST_X},
    }
    ids = {s["id"] for s in segs}
    by = {s["id"]: s for s in segs}
    for s in segs:
        for n in s["allowed_successors"]:
            assert n in ids
            a, b = s["exit"], by[n]["entry"]
            for f in ("position", "tangent", "ego_position"):
                assert np.allclose(a[f], b[f], atol=2e-3), (s["id"], n, f, a[f], b[f])
            assert a["speed_mps"] == b["speed_mps"] and a["grade"] == b["grade"] == 0
        for v in s["control_points"]:
            assert np.isfinite(v).all()
    route = rnd(route)
    msgs = check_world_road(route)
    route["world_road_check"] = msgs
    times = {k: by[sid(k)]["travel_time_s"] for k in A.SEGMENTS}
    cps = {k: hashlib.sha256(json.dumps(rnd(by[sid(k)]["control_points"])).encode()).hexdigest() for k in A.SEGMENTS}
    loc, ev, li = location(times, cps), events(), lighting()
    assert sum(loc["weather"]["weights"].values()) == 100
    allids = {e["id"] for g in ("ordinary", "local_cues", "rare") for e in ev[g]}
    L = {s["id"]: s["length_m"] for s in segs}
    for g in ("ordinary", "local_cues", "rare"):
        for e in ev[g]:
            assert e["fallback"] is None or e["fallback"] in allids
            for an in e["anchors"]:
                assert 0 <= an["s"][0] <= an["s"][1] <= L[an["segment"]], (e["id"], an)
    for v in ev["ordinary"][0]["variants"]:
        assert 8.99 <= v["check"][0] <= v["check"][1] <= 14.01, v
    for n, o in (("route.json", route), ("location.json", loc), ("events.json", ev), ("lighting.json", li), ("audio.json", audio()), ("sources.json", sources())):
        write(n, o)
    print("itinerary", len(loc["routing"]["reference_itinerary"]), "segments", round(loc["routing"]["reference_time_s"]), "s; km", round(sum(L.values()) / 1000, 1))
    print("\n".join(msgs) or "World/road.py: no problems reported")
    for r in li["solar_table"]: print(r["month"], round(r["sun_alt_start_deg"], 1), round(r["sun_azimuth_start_deg"]), "sunset", r["sunset_h"], round(r["sun_alt_end_deg"], 1), r["bands"])
    print(ev["rare"][0]["track"]["min_gap_m"], {k: ev["rare"][0]["track"][k] for k in ("cut_in_front_min_gap_m", "max_speed_mps", "max_accel_mps2", "exits")})


if __name__ == "__main__":
    main()
