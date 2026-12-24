"""Writes location.json, events.json, lighting.json, audio.json and sources.json from route.json. python3 pack_gen.py"""
import datetime as dt, json, math, os
import numpy as np
import route_gen as rg, layout as la, snow_state as ss
HERE = os.path.dirname(os.path.abspath(__file__))
SLOT0, SLOT = 432, 8640
LAT, LON = 46.57, 8.42


def dump(n, d):
    with open(os.path.join(HERE, n), "w") as f: json.dump(d, f, indent=1, allow_nan=False)


def sun(when_utc):
    """NOAA low-precision solar position; altitude (refracted) and azimuth from north, degrees."""
    n = (when_utc - dt.datetime(2000, 1, 1, 12)).total_seconds()/86400; r = math.radians
    L = (280.46 + 0.9856474*n) % 360; g = r((357.528 + 0.9856003*n) % 360)
    lam = r(L + 1.915*math.sin(g) + 0.02*math.sin(2*g)); e = r(23.439 - 4e-7*n)
    ra = math.atan2(math.cos(e)*math.sin(lam), math.cos(lam)); dec = math.asin(math.sin(e)*math.sin(lam))
    H = r(((18.697374558 + 24.06570982441908*n) % 24)*15 + LON) - ra; la_ = r(LAT)
    alt = math.asin(math.sin(la_)*math.sin(dec) + math.cos(la_)*math.cos(dec)*math.cos(H))
    az = math.atan2(-math.sin(H), math.tan(dec)*math.cos(la_) - math.sin(la_)*math.cos(H))
    a = math.degrees(alt); a += 1.02/math.tan(r(max(a, -1) + 10.3/(max(a, -1) + 5.11)))/60 if a > -2 else 0
    return a, math.degrees(az) % 360


def itinerary(segs):
    D = {k: s["duration_s"] for k, s in segs.items()}
    b0, b1 = D["b1-lower-switchbacks"] + D["b2-upper-switchbacks"], D["b-alt-village"]
    best = None
    for n in range(4, 14):                       # n full laps, then one short final lap out through x1
        for nb in range(n + 2):
            for nd in range(n + 1):
                t = D["a1-arrival-gallery"] + D["x1-southbound-tunnel"] + (n+1)*(D["a2-reservoir-gallery"] + D["c1-sunny-saddle"]) \
                    + (n+1-nb)*b0 + nb*b1 + n*(D["d1-saddle-descent"] + D["d3-return-shelf"]) + (n-nd)*D["d2-valley-run"] + nd*D["d2-alt-larch-bends"]
                bal = abs(nb - (n+1)/2) + abs(nd - n/2)
                if abs(SLOT/t - 1) < 0.006 and (best is None or bal < best[0]): best = (bal, SLOT/t, n, nb, nd)
    _, k, n, nb, nd = best
    pick = lambda c, m: [int((i+1)*c/m + 1e-9) > int(i*c/m + 1e-9) for i in range(m)]
    alt, lar = pick(nb, n+1), pick(nd, n)
    order = ["a1-arrival-gallery"]
    for i in range(n + 1):
        order += ["a2-reservoir-gallery"] + (["b-alt-village"] if alt[i] else ["b1-lower-switchbacks", "b2-upper-switchbacks"]) + ["c1-sunny-saddle"]
        order += ["x1-southbound-tunnel"] if i == n else ["d1-saddle-descent", "d2-alt-larch-bends" if lar[i] else "d2-valley-run", "d3-return-shelf"]
    t, v = 0.0, []
    for o in order:
        v.append({"segment": o, "start_s": round(t, 3), "duration_s": round(D[o]*k, 3)}); t = v[-1]["start_s"] + v[-1]["duration_s"]
    return {"duration_s": SLOT, "laps": n, "village_visits": nb, "larch_visits": nd, "time_scale": round(k, 6),
            "time_scale_note": "multiply segment durations by this (divide speeds); keeps the outgoing join on the slot boundary", "visits": v}


def main():
    R = json.load(open(os.path.join(HERE, "route.json"))); segs = {s["id"]: s for s in R["segments"]}
    P = {k: rg.solve(k) for k in segs}; it = itinerary(segs); k = it["time_scale"]
    gx = {c: la.crossing(c, P["c1-sunny-saddle"])[0] for c in la.CABLES}
    s_g = gx["gondola"][0]; p = P["c1-sunny-saddle"]; t_g = float(np.interp(s_g, p["s"], p["t"]))
    # signature: first saddle visit after 08:36 (sun is up all winter by then), powder release 6 s into the segment
    c1 = [v for v in it["visits"] if v["segment"] == "c1-sunny-saddle" and v["start_s"] > 5040][0]
    sig = round(c1["start_s"] + 6.0, 3); hhmm = lambda s: str(dt.timedelta(seconds=int(SLOT0*60 + s)))
    i6 = int(np.searchsorted(p["t"], 6.0)); rx, ry = la.POWDER_RIDGE["release"]
    dist = math.hypot(p["x"][i6] - rx, p["y"][i6] - ry)

    dump("location.json", {
        "schema_version": 1, "slug": "swiss-alps", "agent_id": "10", "worker": "w16", "name": "Swiss Alps", "start_minute": SLOT0, "end_minute": SLOT0 + 144,
        "traffic_side": "right", "incoming": "iceland", "outgoing_destination": "amalfi", "route": "route.json", "north_deg": 180,
        "fictional": "A compressed, invented pass. No real road, village, dam, operator or brand is reproduced.",
        "districts": {
            "A": {"name": "Reservoir gallery", "entry_segment": "a2-reservoir-gallery", "segments": [s for s in segs if segs[s]["district"] == "A"]},
            "B": {"name": "Switchbacks and village", "entry_segment": "b1-lower-switchbacks", "segments": [s for s in segs if segs[s]["district"] == "B"]},
            "C": {"name": "Saddle, cable lines and larch valley", "entry_segment": "c1-sunny-saddle", "segments": [s for s in segs if segs[s]["district"] == "C"]}},
        "alternate_paths": [{"id": "village", "replaces": ["b1-lower-switchbacks", "b2-upper-switchbacks"], "with": ["b-alt-village"]},
                            {"id": "larch", "replaces": ["d2-valley-run"], "with": ["d2-alt-larch-bends"]}],
        "segments": [{"id": s, "district": q["district"], "route_group": q["route_group"], "alternate": q["alternate"], "length_m": q["length_m"], "duration_s": q["duration_s"],
                      "allowed_successors": q["allowed_successors"], "next_location": q["next_location"], "source_recipe": q["source"],
                      "clip": {"status": "not_rendered", "checksum": None, "dimensions": None, "frame_rate": [30, 1], "frame_count": None, "audio_sample_rate": 48000,
                               "codec": None, "color_tags": None, "lighting_band": None, "memory_bytes": None, "storage_bytes": None}} for s, q in segs.items()],
        "entry_segment": "a1-arrival-gallery", "exit_segment": "x1-southbound-tunnel",
        "fallback_segment": "a2-reservoir-gallery",
        "weather_safe_path": {"segments": ["a2-reservoir-gallery", "b1-lower-switchbacks", "b2-upper-switchbacks", "c1-sunny-saddle", "d1-saddle-descent", "d2-valley-run", "d3-return-shelf"],
                              "note": "closed loop, valid in every weather, needs no event or rare asset"},
        "weather": [{"id": "sun_snowbanks", "sky_weather": "sun_snowbanks", "weight": 35, "road": {"wet": 0.25, "loose_snow": 0.10}},
                    {"id": "light_snow", "sky_weather": "light_snow", "weight": 30, "road": {"wet": 0.30, "loose_snow": 0.65}},
                    {"id": "cloud", "sky_weather": "cloudy", "weight": 25, "road": {"wet": 0.30, "loose_snow": 0.20}},
                    {"id": "valley_fog", "sky_weather": "valley_fog", "weight": 10, "road": {"wet": 0.45, "loose_snow": 0.15}}],
        "season_profile": {
            "winter": {"months": [12, 1, 2, 3], "snow_depth_m": 0.9, "snow_line_m_asl": 700, "bank_height_m": [0.6, 1.5], "reservoir": "ice_with_leads", "vegetation": "winter"},
            "spring": {"months": [4, 5], "snow_depth_m": 0.45, "snow_line_m_asl": 1750, "bank_height_m": [0.2, 0.9], "reservoir": "broken_ice", "vegetation": "spring"},
            "summer": {"months": [6, 7, 8, 9], "snow_depth_m": 0.0, "snow_line_m_asl": 2550, "bank_height_m": [0, 0], "reservoir": "turquoise", "vegetation": "summer",
                       "weather_remap": {"light_snow": {"to": "light_rain", "surface": "high residual snow above the snow line"}}},
            "autumn": {"months": [10, 11], "snow_depth_m": 0.12, "snow_line_m_asl": 1900, "bank_height_m": [0, 0.3], "reservoir": "turquoise", "vegetation": "autumn"}},
        "snow": {"module": "snow_state.py", "presets": {n: vars(w) for n, w in ss.PRESETS.items()}, "zones": {z: {"anchors": [[round(c, 3) for c in a] for a in q["anchors"]],
                 "max_depth_mm": q["max_depth_mm"]} for z, q in ss.ZONES.items()}, "exhaust_exclusion_box": ss.EXHAUST_EXCLUSION,
                 "incoming_range_from_iceland": {"arches": [0, 0.35]}, "resets_at_join": False,
                 "tyre_tracks": "TrackRefill: 1 just after a tyre, exponential refill with snowfall; 0.8 cm/h leaves about 25% after 15 minutes"},
        "traffic": {"mix": "alps", "vehicles_per_km": {"winter": 0.8, "summer": 1.3}, "priority": "road on the main pass has priority; every joining branch yields",
                    "rules": ["keep right; no ego overtaking except a cyclist on a straight with at least 1.5 m lateral gap and a clear oncoming lane",
                              "no oncoming bus or plough inside a hairpin or within 30 m of one while the ego car is there",
                              "ploughs run oncoming only, 11 m/s, blade angled to their own right edge",
                              "minimum bumper gap 2.0 s and never under 18 m; fade in or out only out of sight",
                              "no vehicle within 150 m of a link tunnel mouth in the final 40 s of the slot"],
                    "pedestrians": "village pavements and square only; one marked crossing at village station 700 m, used when no car is within 60 m"},
        "reference_itinerary": it,
        "signature_inspection": {"event": "powder-slide", "slot_offset_s": sig, "clock": hhmm(sig), "date_override": "01-18", "weather_override": "sun_snowbanks",
                                 "segment": "c1-sunny-saddle", "segment_offset_s": round(6.0*k, 3), "force": True},
        "status": {"route": "data complete", "recipe": "written, NOT RENDERED", "clips": "none"}})

    ev = lambda i, c, a, d, **q: dict({"id": i, "class": c, "anchors": a, "duration_s": d}, **q)
    A = lambda s, a, b, **q: dict({"segment": s, "window_s": [a, b]}, **q)
    lead = 14*0.62     # cabin is overhead 62% into a 14 s pass
    dump("events.json", {
        "schema_version": 1, "location": "swiss-alps",
        "selection": {"interval_s": [60, 180], "rare_first": True, "alternate_ordinary": True, "max_delay_s": 15, "rare_per_visit": 1, "major_spectacle_gap_s": 720,
                      "quiet_before_exit": {"segment": "x1-southbound-tunnel", "from_s": 300}, "seeded": True},
        "events": [
            ev("gondola-overhead", "ordinary", [A("c1-sunny-saddle", max(0, round(s_g - 215)), round(s_g - 150), target="cable:gondola")], [10, 14], weight=3, cooldown_s=900,
               exclusion_group="sky", route_groups=["alps-c"], filters={"seasons": "all", "weather": ["sun_snowbanks", "light_snow", "cloud"], "min_visibility_m": 400, "min_sun_alt_deg": None, "max_wind_mps": 14},
               motion={"module": "layout.gondola_phase", "t_overhead_after_start_s": round(lead, 2), "crossing_s": round(s_g, 1), "cabin_speed_mps": 6.0, "easing": "none"},
               occluders=["terrain", "trees"], sound="cable_hum_soft", fallback="omit"),
            ev("distant-hikers", "ordinary", [A(s, max(0, m - 210), m - 120, target=[m, u], marker="trail_marker") for s, m, u in la.TRAIL_MARKERS], [8, 8], weight=3, cooldown_s=900,
               exclusion_group="people", route_groups=["alps-c"], filters={"seasons": "all", "weather": ["sun_snowbanks", "cloud"], "min_visibility_m": 600, "min_sun_alt_deg": 2},
               motion={"module": "World/people.plan_hikers", "n": 2, "winter_kit": "snowshoes and poles"}, occluders=["terrain", "trees"], sound=None, fallback="gondola-overhead"),
            ev("snowplough-oncoming", "traffic", [A("a2-reservoir-gallery", 850, 1100), A("d2-valley-run", 300, 1500), A("d3-return-shelf", 300, 1200)], [6, 12], weight=2, cooldown_s=1800,
               exclusion_group="heavy_vehicle", route_groups=["alps-a", "alps-c"], filters={"snow_depth_m_min": 0.1, "weather": "any"},
               motion={"kind": "snowplough", "lane": "L1", "speed_mps": 11, "beacon": "steady 1 Hz sweep, no strobe", "min_lateral_gap_m": 1.0},
               occluders=["terrain"], sound="plough_scrape", fallback="ski-bus-oncoming"),
            ev("ski-bus-oncoming", "traffic", [A("d2-valley-run", 300, 1700), A("d3-return-shelf", 300, 2600), A("b-alt-village", 600, 850), A("c1-sunny-saddle", 60, 500)], [5, 12], weight=2, cooldown_s=1200,
               exclusion_group="heavy_vehicle", route_groups=["alps-a", "alps-b", "alps-c"], filters={"seasons": ["winter", "spring", "autumn", "summer"], "weather": "any"},
               motion={"kind": "coach", "lane": "L1", "speed_mps": 13, "min_lateral_gap_m": 1.0, "props": "ski box at rear in winter", "livery": "plain, unbranded"},
               occluders=["terrain", "buildings"], sound="bus_pass", fallback="omit"),
            ev("cyclist-uphill", "traffic", [A("d2-valley-run", 250, 1500), A("d3-return-shelf", 1400, 2300)], [8, 16], weight=2, cooldown_s=1200,
               exclusion_group="slow_vehicle", route_groups=["alps-a", "alps-c"], filters={"seasons": ["summer"], "weather": ["sun_snowbanks", "cloud"], "min_sun_alt_deg": 2},
               motion={"kind": "bicycle", "lane": "L1", "speed_mps": 4.2, "note": "oncoming lane, climbing towards the saddle, so the ego car never has to overtake", "min_lateral_gap_m": 1.5},
               occluders=["terrain", "trees"], sound="none", fallback="omit"),
            ev("meadow-cattle", "ambient", [A("d2-valley-run", 1200, 1900, target=[1750, -70]), A("b-alt-village", 400, 560, target=[540, 60])], [10, 30], weight=1, cooldown_s=1500,
               exclusion_group="wildlife", route_groups=["alps-b", "alps-c"], filters={"seasons": ["summer"], "weather": "any"},
               motion={"asset": "MISSING: no cattle model in World; play the bells only", "fenced": True}, occluders=["terrain", "chalets"], sound="cowbells_far", fallback="omit"),
            ev("powder-slide", "rare", [A("c1-sunny-saddle", 60, 330, target="ridge:powder"), A("d1-saddle-descent", 0, 60, target="ridge:powder")], [14, 16], chance=0.04, weight=0, cooldown_s=8640,
               exclusion_group="spectacle", route_groups=["alps-c"],
               filters={"seasons": ["winter"], "snow": "settled: at least 0.5 m and no snowfall in the last 30 min", "weather": ["sun_snowbanks"], "min_visibility_m": 6000, "min_sun_alt_deg": 1},
               motion={"module": "layout.slide_front", "release": list(la.POWDER_RIDGE["release"]), "distance_m": round(dist), "nearest_road_m": None, "camera_shake": 0},
               occluders=["foreground ridge", "trees"], sound="powder_rumble", sound_delay_s=round(dist/la.SOUND_SPEED_COLD, 2), sound_delay_rule="distance / 328 m/s, recomputed at release", fallback="gondola-overhead"),
        ]})
    # nearest road distance for the slide, runout included
    E = json.load(open(os.path.join(HERE, "events.json"))); r = la.POWDER_RIDGE; q = np.linspace(0, r["length"], 30)
    X = rx + r["fall_dir"][0]*q; Y = ry + r["fall_dir"][1]*q
    near = min(np.hypot(P[s]["x"][::5, None] - X, P[s]["y"][::5, None] - Y).min() for s in P)
    E["events"][-1]["motion"]["nearest_road_m"] = round(float(near)); assert near > 900; dump("events.json", E)

    rows = {}
    for name, d, off in (("winter", (2027, 1, 18), 1), ("spring", (2027, 4, 20), 2), ("summer", (2027, 7, 5), 2), ("autumn", (2027, 10, 20), 2)):
        rows[name] = []
        for m in range(0, 145, 24):
            t = dt.datetime(*d) + dt.timedelta(minutes=SLOT0 + m - 60*off); a, z = sun(t)
            band = "day" if a > 6 else "golden" if a > -0.3 else "civil" if a > -6 else "nautical" if a > -12 else "night"
            h = -math.radians(z - 180); c = math.cos(math.radians(a))
            rows[name].append({"clock": "%02d:%02d" % divmod(SLOT0 + m, 60), "sun_alt_deg": round(a, 2), "sun_az_deg": round(z, 2), "band": band,
                               "dir_to_sun_pack": [round(-math.sin(h)*c, 4), round(math.cos(h)*c, 4), round(math.sin(math.radians(a)), 4)]})
    dump("lighting.json", {
        "schema_version": 1, "location": "swiss-alps", "authority": "World/sky.py sky_state('swiss-alps', local_time, weather, seed, north_deg=180); the table below is a plausibility reference computed here",
        "reference_place": {"lat": LAT, "lon": LON, "note": "generic central Alps, astronomical horizon; mountains hide the sun longer"},
        "reference_sun": rows,
        "snow_exposure": {"rule": "sunlit fresh snow must render at 0.80-0.88 display-linear, never above 0.95; blue-channel clip check on every still", "snow_albedo": [0.84, 0.87, 0.90],
                          "packed_albedo": [0.62, 0.66, 0.72], "dirty_plough_edge_albedo": [0.34, 0.33, 0.32], "shadow_bias": "keep shadowed snow at 0.18-0.30 with visible texture"},
        "options": {
            "day": {"bands": ["day", "golden"], "key": "sun over the saddle, long blue shadows, warm ridgelight", "white_balance_k": 5600, "car_lamps": {"head": "drl", "tail": 0.35}},
            "twilight": {"bands": ["civil", "nautical"], "key": "pink ridge tops above blue valley; window light in the village", "white_balance_k": 6200, "car_lamps": {"head": 1, "tail": 1}},
            "night": {"bands": ["astronomical", "night"], "key": "only when the user picks a night look; moon on snow, gallery lamps, chalet windows, no lit ski runs", "white_balance_k": 4200, "car_lamps": {"head": 1, "tail": 1}}},
        "practicals": {"gallery_lamps": {"pitch_m": 18, "cct_k": 4000, "lumens": 9000, "on": "sun below 8 deg, fog, or snow; half output by day"},
                       "village_lamps": {"pitch_m": 28, "cct_k": 2700, "lumens": 3200, "on": "sun below 0 deg"}, "cabin_interior": {"cct_k": 3000, "on": "sun below 0 deg"},
                       "link_tunnels": "World/tunnel.py lamps; shared dark middle unlit"},
        "seasonal": {"winter": "ground bounce strong and cool (albedo 0.8)", "spring": "patchy bounce, wet dark asphalt", "summer": "green bounce, haze in the valley, turquoise water", "autumn": "low sun, gold larch"},
        "weather": {"light_snow": {"visibility_m": 2200, "flake_blur": "Effects owner"}, "valley_fog": {"visibility_m": 260, "top_z": 40, "note": "saddle stays above the fog; switchbacks climb out of it"},
                    "cloud": {"visibility_m": 14000}, "sun_snowbanks": {"visibility_m": 45000}}})

    gal = [(s["id"], q["from_s"], q["to_s"]) for s in R["segments"] for q in s["structures"] if q["type"] == "gallery"]
    dump("audio.json", {
        "schema_version": 1, "location": "swiss-alps", "shared_layers": ["road_dry", "road_wet", "wind", "amb_nature", "amb_tunnel", "ir_tunnel"],
        "local_cues_status": "described only, not synthesised; the audio owner may render them from these parameters or omit them",
        "zones": [{"id": "open_slope", "ambience": "amb_nature", "gain_db": -4}, {"id": "gallery", "where": gal, "ir": "ir_tunnel", "wet": 0.35, "decay_scale": 0.45, "open_side": "right", "crossfade_m": 8, "note": "hollow short reflections, one side open"},
                  {"id": "link_tunnel", "ambience": "amb_tunnel", "ir": "ir_tunnel", "wet": 0.6}, {"id": "village", "where": [["b-alt-village", 560, 900]], "wet": 0.12},
                  {"id": "covered_bridge", "where": [["b-alt-village", 1010, 1038]], "wet": 0.3, "note": "timber deck, two quick plank rolls in axle order"}],
        "local_cues": [
            {"id": "snow_crunch", "bus": "road", "loop": True, "drive": "packed_patch under each axle x speed", "band_hz": [300, 4500], "grain_rate_hz": "speed / 0.035 m", "level_dbfs": -34},
            {"id": "cowbells_far", "bus": "environment", "partials_hz": [523, 811, 1240, 1873], "strike_interval_s": [0.7, 3.5], "voices": 6, "lowpass_hz": 2600, "level_dbfs": -40, "seasons": ["summer"]},
            {"id": "seam_thump", "bus": "road", "drive": "front then rear axle at each seams_s entry", "band_hz": [45, 180], "decay_s": 0.07, "level_dbfs": -32},
            {"id": "cable_hum_soft", "bus": "event", "band_hz": [90, 420], "duration_s": 12, "level_dbfs": -42, "tick_at_towers": True},
            {"id": "plough_scrape", "bus": "event", "band_hz": [200, 6000], "duration_s": 7, "doppler": True, "level_dbfs": -30},
            {"id": "bus_pass", "bus": "event", "band_hz": [60, 1800], "duration_s": 6, "doppler": True, "level_dbfs": -31},
            {"id": "powder_rumble", "bus": "event", "band_hz": [28, 140], "attack_s": 2.5, "duration_s": 13, "level_dbfs": -36, "camera_shake": 0},
            {"id": "clock_strike", "bus": "environment", "partials_hz": [294, 588, 706, 882], "when": "village visits crossing a quarter hour, at most one soft strike", "level_dbfs": -40}],
        "seams": "route.json structures[].seams_s; front axle first, then rear after 2.457 m / speed"})
    dump("sources.json", {"schema_version": 1, "location": "swiss-alps", "assets": [
        {"id": "route-and-layout", "files": ["route_gen.py", "layout.py", "route.json"], "origin": "original procedural work for Project 992", "licence": "project-owned", "external": False},
        {"id": "scene-geometry", "files": ["recipe.py"], "origin": "original procedural geometry on World/ generators", "licence": "project-owned", "external": False},
        {"id": "snow-model", "files": ["snow_state.py"], "origin": "original; artistic rates, not measured data", "licence": "project-owned", "external": False}],
        "external_assets": [], "textures": [], "audio_files": [], "references": "No photographs, maps, elevation data or scans were used. Dimensions are plausible estimates, not surveyed values."})
    print("itinerary", {q: it[q] for q in ("laps", "village_visits", "larch_visits", "time_scale")}, "signature", hhmm(sig), "slide", round(dist), "m, nearest road", round(float(near)), "gondola", gx)


if __name__ == "__main__":
    main()
