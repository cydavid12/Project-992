"""Loads constants.json (the single source of numbers) and shared math helpers."""
import json, os
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(HERE, "constants.json")) as f:
    C = json.load(f)
V, SUS, DRV, CAM, GBX, CH = (C[k] for k in ("vehicle", "suspension", "driving", "camera", "gearbox", "channels"))
DT = 1.0 / C["sim_hz"]
G = C["gravity"]
L = V["wheelbase"]
WHEELS = ("FL", "FR", "RL", "RR")
WHEEL_X = np.array([-V["track_front"], V["track_front"], -V["track_rear"], V["track_rear"]]) / 2
WHEEL_Y = np.array([L, L, 0.0, 0.0])
ROLL_R = np.array([V["tyre_radius_front"]] * 2 + [V["tyre_radius_rear"]] * 2) - V["contact_deflection"]


def smoothstep(e0, e1, x):
    u = np.clip((np.asarray(x, float) - e0) / (e1 - e0), 0, 1)
    return u * u * (3 - 2 * u)


def pace(minute):
    """(speed multiplier, mood) for a minute of day, blended across band boundaries."""
    bands, half = C["pace"]["bands"], C["pace"]["blend_minutes"] / 2
    minute = minute % 1440
    i = max(k for k, b in enumerate(bands) if b["start_minute"] <= minute)
    m = bands[i]["multiplier"]
    since, until = minute - bands[i]["start_minute"], (bands[i + 1]["start_minute"] if i + 1 < len(bands) else 1440) - minute
    if since < half:
        p = bands[i - 1]["multiplier"]
        m = p + (m - p) * float(smoothstep(-half, half, since))
    elif until < half:
        n = bands[(i + 1) % len(bands)]["multiplier"]
        m = n + (m - n) * float(smoothstep(-half, half, until))
    return m, bands[i]["mood"]
