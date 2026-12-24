"""Plan of the Norway lap in numbers (numpy only; no Blender).  python3 Locations/norway/layout.py out_dir  -> tracks + checks.

Station s runs along the road's middle line, s = 0 is loop frame 0; the world repeats every lap. +Y is travel at the seam, sea on the LEFT.
    0..M0 granite cutting   M0..M1 tunnel through a headland (left bend, straight, right bend)   ..520 bay   BR bridge over an inlet
    VIL fishing village on a low spit to the left   ..960 granite cutting again
The departure clip ends, and the arrival clip starts, in the dark middle of this same tunnel, so no second tunnel is needed.
"""
import json, math, os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
for p in (ROOT + "/World", ROOT + "/Motion"):
    if p not in sys.path:
        sys.path.append(p)
import road, track                                   # noqa: E402
from terrain_core import fbm, smooth                 # noqa: E402

LAP, M0, M1 = 960., 110., 288.
BR, VIL, EGO = (520., 622.), (636., 790.), 1.75
WHEN, NORTH = "2026-12-24T02:50", 33.                # full moon, sun 35 degrees down; +Y points 33 degrees east of north
STONES = ((324., 516.), (800., 988.))                  # old granite edge stones instead of a rail: the water stays in view
DARK = 62.                                           # m from a mouth at which the lamps stop in the departure and arrival clips
_BENDS = ((112, 176, .19), (222, 286, -.19), (372, 520, .20), (540, 730, -.40), (742, 905, .20))      # s0, s1, turn (left +)


def heading(s):
    return sum(a * (lambda x: x * x * x * (x * (6 * x - 15) + 10))(np.clip((np.asarray(s, float) - p) / (q - p), 0, 1)) for p, q, a in _BENDS)


def height(s):
    return 10.6 + 1.1 * np.cos(2 * np.pi * (np.asarray(s, float) - 575) / LAP)          # highest on the bridge


def segment():
    q = np.arange(0, LAP + .25, .5); h = heading(q)
    x = np.r_[0, np.cumsum(-np.sin(h[:-1] + np.diff(h) / 2) * .5)]; y = np.r_[0, np.cumsum(np.cos(h[:-1] + np.diff(h) / 2) * .5)]
    k = np.arange(0, len(q), 40); flat = lambda s: height(0) if s < 45 or s > LAP - 45 else height(s)
    pts = [[float(x[i]), float(y[i]), float(flat(q[i]))] for i in k]
    return {"id": "norway-lap", "loop": True, "control_points": pts, "traffic_side": "right", "ego_lane": "R1",
            "lanes": [{"id": "L1", "width": 3.5, "dir": -1, "use": .45}, {"id": "R1", "width": 3.5, "dir": 1, "use": .55}],
            "shoulder": {"left": .6, "right": .6}, "bank": "auto", "speed_limit": 16.7, "surface": "asphalt_worn", "marking_style": "no",
            "edges": {"left": {"kerb": "none", "verge": .9}, "right": {"kerb": "none", "verge": .9}},
            "posts": {"type": "eu", "spacing": 25}, "drain_spacing": 0, "patches": {"per_km": 7}, "seed": 68,
            "barriers": [{"type": "wbeam", "side": "left", "s0": M1 + 14, "s1": STONES[0][0] - 2, "sink": True}, {"type": "wbeam", "side": "left", "s0": BR[1] + 1, "s1": BR[1] + 18, "sink": True},
                         {"type": "wbeam", "side": "left", "s0": 34, "s1": M0 - 12, "sink": True}],
            "bridges": [{"type": "beam", "s0": BR[0], "s1": BR[1], "ground": -5., "pier_spacing": 25}],
            "tunnels": [{"id": "nor-head", "role": "internal", "s0": M0, "s1": M1, "lining": "rock", "portal": "headwall", "portal_material": "Stone", "lamp": "strip_warm", "fans": 0}]}


def surface():
    return road.Surface(road.Segment(segment()))


def shore(s):
    """(sea-side shore, land-side start of the wall) as distances from the middle line; the land side goes negative at the inlet."""
    s = np.mod(s, LAP); b = lambda a, c, e=30.: smooth(a - e, a + e, s) * smooth(c + e, c - e, s)
    left = 14 + 97 * b(M0 + 22, M1 - 24, 26) + 75 * b(VIL[0] + 26, VIL[1] - 24, 20) + 4 * fbm(s / 37, 0 * s, 3, seed=5) * (1 - b(BR[0], BR[1]))
    inlet = b(BR[0] + 4, BR[1] - 4, 11)
    return left, inlet


def tracks(out, surf=None):
    surf = surf or surface(); L = surf.length
    s = np.linspace(0, L, int(L / 5) + 1); P = surf.point(s, np.full(len(s), EGO))
    P[-1] = np.array(P[0]) + surf.c.step
    # curvature and grade of the travelled line, so that departure and arrival follow the loop's own tunnel
    f = lambda q: np.asarray(surf.point(np.asarray(q, float), np.full(np.shape(q), EGO)))
    q = np.arange(-400, L + 400, 1.); A = f(q); d = np.r_[0, np.cumsum(np.hypot(*np.diff(A[:, :2], axis=0).T))]; d0 = np.interp(0, q, d)
    h = np.unwrap(np.arctan2(-np.gradient(A[:, 0]), np.gradient(A[:, 1]))); kap = np.gradient(h, d); gr = np.gradient(A[:, 2], d)
    spec = dict(id="norway_loop", points=np.asarray(P).tolist(), yaw_step=0., smooth=.8, duration=60, speed_limit=[[0, 17.2], [530, 17.2], [625, 14.2], [775, 14.2], [860, 17.2], [960, 17.2]], surface="dry", mood="calm", seed=68, stops=[], indicators=[], tunnel={})
    clips, meta = track.build(spec)
    at = lambda m: dict(kappa=[[float(k), float(np.interp(d0 + m(k), d, kap))] for k in range(0, 331, 2)], grade=[[float(k), float(np.interp(d0 + m(k), d, gr))] for k in range(0, 331, 2)], blend=1)
    join = float(clips["loop"]["s"][track.PRE + 2880])
    spec["tunnel"] = dict(departure=at(lambda k: k), arrival=at(lambda k: join - k))
    clips, meta = track.build(spec); track.export(clips, meta, out)
    return surf, clips, meta


if __name__ == "__main__":
    surf, clips, meta = tracks(sys.argv[1]); print("problems", road.validate(surf)); print("lap", surf.length, "step", surf.c.step, "motion", meta["loop_length"], meta["mouth_from_join"])
    lp = clips["loop"]; i = np.arange(track.PRE, track.PRE + 7201, 4)
    print("speed %.1f..%.1f  s(720) %.1f  yaw range %.2f" % (lp["v"][i].min(), lp["v"][i].max(), lp["s"][i][720], np.ptp(lp["yaw"][i])), "rendered", {k: c["rendered"] for k, c in meta["clips"].items()})
    for n in ("loop", "departure", "arrival"):
        c = clips[n]; j = np.arange(track.PRE, track.PRE + (7201 if n == "loop" else 1441), 40)
        r = [surf.sample(float(c["x"][k]), float(c["y"][k]), s_hint=float(c["s"][k])) for k in j]
        ss = np.array([float(np.squeeze(q["s"])) for q in r]); u = np.array([float(np.squeeze(q["u"])) for q in r]); z = np.array([float(np.squeeze(q["z"])) for q in r])
        print(n, "s %.1f -> %.1f" % (ss[0], ss[-1]), "lane error max %.3f" % np.abs(u - EGO).max(), "height error max %.4f" % np.abs(z - c["z"][j]).max(), "mouth time", [round(float(np.interp(m, ss[:40], (j[:40] - track.PRE) / 120)), 1) for m in (M0, M1)], "yaw end %.4f" % c["yaw"][j[-1]])
