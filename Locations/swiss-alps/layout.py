"""Shared placement data for the Swiss Alps: reservoir, dam, village, cable lines, ridge. Pure numpy.
Pack frame of route.json (+Y south, +X west)."""
import math
import numpy as np

RESERVOIR = {"level": -14.0, "bed": -62.0, "center": (690.0, 2060.0), "semi": (420.0, 1080.0), "surface": {"winter": "ice_with_leads", "summer": "turquoise"}}
DAM = {"a": (330.0, 1090.0), "b": (1010.0, 1060.0), "crest_z": -8.0, "bulge": 70.0, "crest_width": 6.0, "base_width": 24.0, "height": 78.0}
VILLAGE = {"segment": "b-alt-village", "s0": 560.0, "s1": 900.0, "clock_tower": {"s": 735.0, "u": -17.0, "height": 22.0},
           "square": {"s": 735.0, "u": -12.0, "radius": 13.0}}
# road crossing stations are found by crossing() so the cable, cabins and event timing always agree
CABLES = {
    "gondola": {"a": (330.0, 4500.0), "b": (-1620.0, 4860.0), "towers": 7, "tower_h": 24.0, "sag": 0.022, "speed": 6.0, "spacing": 150.0,
                "cabin": (2.2, 2.6, 2.4), "ropes": 2, "half_gauge": 3.2},
    "chair": {"a": (120.0, 5010.0), "b": (-1560.0, 5170.0), "towers": 9, "tower_h": 17.0, "sag": 0.018, "speed": 2.4, "spacing": 32.0,
              "cabin": None, "ropes": 2, "half_gauge": 2.6},
}
POWDER_RIDGE = {"release": (-2520.0, 7420.0), "fall_dir": (0.45, -0.89), "length": 420.0, "drop": 260.0, "width": (40.0, 150.0),
                "duration_s": 15.0, "front_speed_max": 34.0, "unoccupied": True}
TRAIL_MARKERS = [("d2-valley-run", 1010.0, -95.0), ("d1-saddle-descent", 1480.0, 90.0)]
SOUND_SPEED_COLD = 328.0


def _hdir(c):
    a, b = np.array(CABLES[c]["a"]), np.array(CABLES[c]["b"]); L = np.linalg.norm(b - a); return a, (b - a)/L, L


def crossing(cable, p):
    """(segment station, distance along cable) where the cable plan line crosses a solved centreline p."""
    a, d, L = _hdir(cable); n = np.array([-d[1], d[0]])
    q = np.stack([p["x"], p["y"]], 1) - a; side = q @ n; i = np.nonzero(np.diff(np.sign(side)))[0]
    i = [j for j in i if 0 < q[j] @ d < L]
    return [(float(p["s"][j]), float(q[j] @ d)) for j in i]


def tower_stations(cable, p):
    """Tower distances along the cable, shifted so no tower stands within 40 m of the road crossing."""
    L = _hdir(cable)[2]; t = np.linspace(20, L - 20, CABLES[cable]["towers"])
    for _, u in crossing(cable, p):
        for i in range(1, len(t) - 1):
            if abs(t[i] - u) < 40: t[i] = u + math.copysign(45, t[i] - u)
    return t


def cable_points(cable, ground, p, step=5.0):
    """Rope centreline [u, x, y, z] plus tower list; ground(x, y) -> z."""
    c = CABLES[cable]; a, d, L = _hdir(cable); t = tower_stations(cable, p)
    xy = a + t[:, None]*d; top = np.asarray(ground(xy[:, 0], xy[:, 1]), float) + c["tower_h"]
    u = np.linspace(t[0], t[-1], int((t[-1]-t[0])/step) + 1); k = np.clip(np.searchsorted(t, u) - 1, 0, len(t) - 2)
    f = (u - t[k])/(t[k+1] - t[k]); z = top[k]*(1-f) + top[k+1]*f - 4*c["sag"]*(t[k+1]-t[k])*f*(1-f)
    q = a + u[:, None]*d
    return np.column_stack([u, q, z]), np.column_stack([xy, top])


def cabin_u(cable, t, phase=0.0, direction=1):
    """Distances along the cable of every cabin at time t; steady motion, no easing."""
    c = CABLES[cable]; L = _hdir(cable)[2]; n = int(L // c["spacing"])
    return np.sort(np.mod(phase + direction*c["speed"]*t + np.arange(n)*L/n, L))


def gondola_phase(t_cross, cable="gondola", p=None):
    """Phase that puts one cabin exactly over the road centre at scene time t_cross."""
    return crossing(cable, p)[0][1] - CABLES[cable]["speed"]*t_cross


def slide_front(t):
    """Powder slide kinematics at t seconds after release: distance of front, width, height, density (all smooth, end at 0)."""
    r = POWDER_RIDGE; q = np.clip(np.asarray(t, float)/r["duration_s"], 0, 1)
    d = r["length"]*(q*q*(3 - 2*q)); w = r["width"][0] + (r["width"][1] - r["width"][0])*q**0.8
    h = 4 + 34*np.sin(np.pi*np.minimum(q*0.62, 0.5)); rho = np.clip(q/0.08, 0, 1)*np.clip((1.25 - q)/0.55, 0, 1)
    return d, w, h, rho
