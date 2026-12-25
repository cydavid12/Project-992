"""Writes cameras.json: fixed cameras, conditions and seeds. Positions come from the real drive lines (World/geo.py; run World/geo_fetch.py first)."""
import json, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..", "..", "World")); import geo
#                  place, metres along the drive, metres right of it, turn (clockwise), height, pitch
SHOTS = dict(causeway=("miami", 60, 0, 0, 1.6, -3), skyline=("miami", 450, 0, -18, 1.6, 0), rail=("miami", 450, -4, -70, 1.5, -8), asphalt=("miami", 700, 0, 0, 1.2, -22), watson=("miami", 1250, 0, 0, 1.6, -2), over_bay=("miami", 700, 0, 0, 60, -12),
             ocean_drive=("miami-ocean", 250, 0, 0, 1.6, -2), hotels=("miami-ocean", 300, -2, 62, 1.7, 5), park=("miami-ocean", 520, 0, -70, 1.7, 0), pavement=("miami-ocean", 660, 5, 25, 1.6, -18), ocean_end=("miami-ocean", 1080, 0, 0, 1.6, -2), roofs=("miami-ocean", 600, 0, 0, 70, -18),
             north_day=("miami-ocean", 330, 2, 180, 1.6, 3), north_night=("miami-ocean", 700, 2, 180, 1.6, 3))         # the direction of the photographs in cache/refs/miami
# every place is written in the frame of the built district (Runtime/worldgen/districts/miami.json)
O = [25.776693, -80.161792]; M = (110776., 100331.)                       # metres per degree at this latitude
out = {}; P = {}
for n, (slug, s, u, turn, h, pitch) in SHOTS.items():
    p = P.setdefault(slug, geo.Place(slug)); (x, y, z), yaw = p.at(s, u=u); q = p.origin; x, y = x + (q['lon'] - O[1]) * M[1], y + (q['lat'] - O[0]) * M[0]; out[n] = dict(slug=slug, route=s, side=u, turn=turn, height=h, pitch=pitch, pos=[round(float(x), 2), round(float(z) + h, 2), round(float(-y), 2)], heading=round(float(-np.degrees(yaw)) % 360 + turn, 2) % 360)
    if n in ("over_bay", "roofs"): out[n].update(no_road=True, drive=4, step=5, radius=2500, still=2)
C = ["causeway", "skyline", "rail", "asphalt", "watson", "over_bay"]; OD = ["ocean_drive", "hotels", "park", "pavement", "ocean_end", "roofs"]
r = lambda id, slug, shots, cond, hour, light, refs, **k: dict(id=id, slug=slug, condition=cond, hour=hour, light=light, refs=refs, shots=shots, **{"weather": "clear", "wetness": 0, **k})
runs = [r("ocean_day", "miami-ocean", OD, "downtown day", 13, "day", "downtown_day"), r("ocean_night", "miami-ocean", OD[:4], "downtown night", 21.5, "night", "downtown_night"), r("ocean_rain", "miami-ocean", OD[:2], "rain by night", 21.5, "night", "wet_night", weather="rain", wetness=1), r("ocean_sunrise", "miami-ocean", [OD[2], OD[0]], "sunrise", 7.1, "golden", "low_sun"),
        r("bay_day", "miami", C, "waterfront day", 13, "coast", "waterfront"), r("bay_highway", "miami", ["causeway", "asphalt"], "highway", 15, "day", "highway"), r("bay_sunset", "miami", ["skyline"], "sunset", 17.5, "golden", "low_sun"), r("bay_fog", "miami", ["causeway", "skyline"], "fog", 8, "overcast", "fog", weather="fog")]
for n in ("north_day", "north_night", "hotels", "pavement", "ocean_end"): out[n].update(still=1, drive=0, sim=0)
out["drive"] = dict(camera="app", after=45); out["drive_later"] = dict(camera="app", after=600, still=0, drive=0, sim=0)
J = ["ocean_drive", "north_day", "north_night", "hotels", "pavement", "ocean_end", "drive"]
runs += [r("judge_" + n, "miami", J, "South Beach " + n, h, l, f) for n, h, l, f in (("1000", 10, "day", "miami_day"), ("1730", 17.4, "golden", "low_sun"), ("2130", 21.5, "night", "miami_night"))]
for x in runs: x["world"], x["geo"] = "miami", "wg-miami"
runs += [r("app_" + n, "miami", ["drive", "drive_later"] if n in ("never",) else ["drive"], c, h, l, f, world="miami", **k) for n, c, h, l, f, k in (("day", "the app's own drive, day", 13, "day", "highway", {}), ("night", "the app's own drive, night", 21.5, "night", "downtown_night", {}), ("sunrise", "the app's own drive, sunrise", 7.3, "golden", "low_sun", {}), ("sunset", "the app's own drive, sunset", 17.4, "golden", "low_sun", {}))]
todo = ["residential: needs a residential district in the runtime (Flamingo Park, three blocks west of Ocean Drive, is in the same data)", "mountain: needs swiss-alps or norway in the runtime"]
json.dump(dict(defaults=dict(args=["--upscaler=fsr2", "--scale=1"], seed=992, warmup=20, ready_timeout=300), shot_defaults=dict(still=3, drive=6, step=.55, sim=90, settle=10, still_settle=16, fov=58, radius=900), shots=out, runs=runs, not_yet=todo), open(HERE + "/cameras.json", "w"), indent=1); print(len(out), "shots,", len(runs), "runs")
