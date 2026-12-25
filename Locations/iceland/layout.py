"""The 60 s Iceland lap: road, shore and headland geometry. numpy only, metres, +Y is the heading at loop frame 0.

One lap: basalt headland with a short curved tunnel, a mossy lava field that opens on the glacier, a long left-hand sweep along a
black shore, then back to the next headland. The last point is the first one moved by a fixed step, so the world repeats."""
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
for _p in ("World", "Motion"):
    if os.path.join(ROOT, _p) not in sys.path:
        sys.path.insert(0, os.path.join(ROOT, _p))

LENGTH = 890.0
MOUTH = 96.1                  # loop tunnel, m from frame 0
TUNNEL_END = 178.0
SEA = 0.0                     # sea level
NORTH_DEG = 58.0              # compass bearing of +Y: the drive runs east-north-east, the sea lies to the right (south)
# turn (rad, left positive) spread over [s0, s1] with a smooth bump; the sum is zero
TURNS = [(112, 232, -0.46), (400, 640, 0.62), (650, 810, -0.16)]
Z = [(0, 11.2), (150, 11.2), (185, 10.4), (445, 10.4), (520, 8.4), (640, 8.2), (760, 10.2), (835, 11.2), (890, 11.2)]


def _path(step=1.0):
    n = int(LENGTH / step); s = np.linspace(0, LENGTH, n + 1)
    k = np.zeros(n + 1)
    for a, b, turn in TURNS:
        t = np.clip((s - a) / (b - a), 0, 1)
        k += turn / (b - a) * np.where((s > a) & (s < b), 2 * np.sin(np.pi * t) ** 2, 0)
    yaw = np.r_[0, np.cumsum((k[1:] + k[:-1]) / 2 * np.diff(s))]
    yaw -= yaw[-1] * s / LENGTH                                 # rounding only
    m = (yaw[1:] + yaw[:-1]) / 2; d = np.diff(s)
    x = np.r_[0, np.cumsum(-np.sin(m) * d)]; y = np.r_[0, np.cumsum(np.cos(m) * d)]
    from numpy import interp
    zs, zz = np.array(Z).T
    # smooth the height profile over the lap boundary
    f = lambda q: interp(np.mod(q, LENGTH), zs, zz)
    z = np.mean([f(s + o) for o in np.linspace(-45, 45, 31)], 0)
    return s, x, y, z, yaw, k


def control_points():
    s, x, y, z, _, _ = _path()
    at = [0, 20, 40] + list(np.linspace(70, LENGTH - 70, 27)) + [LENGTH - 40, LENGTH - 20, LENGTH]
    p = [[round(float(np.interp(q, s, v)), 4) for v in (x, y, z)] for q in at]
    for i, j in ((0, 2), (-3, -1)):                              # ends level over 40 m
        for q in range(3):
            p[i + q if i >= 0 else i + q][2] = round(float(z[0]), 4)
    return p


def lap_step():
    p = control_points(); return np.array(p[-1]) - np.array(p[0])


COMMON = dict(traffic_side="right", shoulder={"left": .25, "right": .25}, speed_limit=20.0, surface="asphalt_worn", marking_style="is",
              edges={"left": {"kerb": "none", "verge": 0.7}, "right": {"kerb": "none", "verge": 0.7}}, drain_spacing=0, studs=False,
              patches={"per_km": 16})
LANES = [{"id": "L1", "width": 3.3, "dir": -1, "use": .7}, {"id": "R1", "width": 3.3, "dir": 1, "use": .8}]


LAMPS, EYES = 1.0, 1.55        # tunnel lamp scale; extra stops once the eyes have settled inside


def segment():
    return dict(COMMON, id="iceland-lap", loop=True, control_points=control_points(), lanes=LANES, ego_lane="R1",
                posts={"type": "eu", "spacing": 50},
                barriers=[{"type": "wbeam", "side": "right", "s0": 452, "s1": 604}],
                tunnels=[{"id": "iceland-headland", "role": "internal", "s0": MOUTH, "s1": TUNNEL_END, "portal": "headwall", "fans": 0}])


def surface():
    import road
    seg = road.Segment(dict(segment(), location="iceland")) if "location" in road.Segment.__init__.__code__.co_varnames else road.Segment(segment())
    if not getattr(seg, "location", None):
        seg.location = "iceland"
    return road.Surface(seg)


def motion_spec(surf):
    """The ego line in its lane, sampled from the built road."""
    s = np.linspace(0, surf.length, 223)
    u = np.array([float(surf.lane_center("R1", float(q))) for q in s]) if np.isscalar(surf.lane_center("R1", 0.0)) else np.asarray(surf.lane_center("R1", s))
    p = np.array([surf.point(float(a), float(b)) for a, b in zip(s, np.broadcast_to(u, s.shape))]).reshape(-1, 3)
    return dict(id="iceland", points=[[round(float(v), 5) for v in q] for q in p], duration=60, speed_limit=20, surface="wet", mood="calm", seed=9,
                roughness=1.0, smooth=0.8, tunnel={"speed": 22.2})
