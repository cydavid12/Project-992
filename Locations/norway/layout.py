"""Plan of the Norway lap in numbers (numpy only; no Blender).  python3 Locations/norway/layout.py out_dir  -> tracks + checks.

Station s runs along the road's middle line, s = 0 is loop frame 0; the world repeats every lap. +Y is travel at the seam, sea on the LEFT.
    0..M0 granite cutting   M0..M1 tunnel through a headland (left bend, straight, right bend)   ..520 bay   BR bridge over an inlet
    VIL fishing village on a low spit to the left   ..960 granite cutting again
Departure and arrival use this headland's mouths; behind them their own straight link tunnels run to the shared dark join (links.py).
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
WHEN, NORTH = "2026-12-24T05:20", 33.                # full moon low in the west, sun far down: side light over the fjord; +Y points 33 degrees east of north
STONES = ((324., 516.), (800., 988.))                  # old granite edge stones instead of a rail: the water stays in view
_BENDS = ((140, 206, .19), (208, 280, -.19), (414, 524, .20), (540, 730, -.40), (742, 905, .20))      # s0, s1, turn (left +)


def heading(s):
    return sum(a * (lambda x: x * x * x * (x * (6 * x - 15) + 10))(np.clip((np.asarray(s, float) - p) / (q - p), 0, 1)) for p, q, a in _BENDS)


def height(s):
    """Low over the sea, as such roads are: level through the headland, a metre higher on the bridge."""
    s = np.mod(np.asarray(s, float), LAP); return 4.5 + 1.1 * smooth(406, 545, s) * smooth(860, 640, s)


def segment():
    q = np.arange(0, LAP + .25, .5); h = heading(q)
    x = np.r_[0, np.cumsum(-np.sin(h[:-1] + np.diff(h) / 2) * .5)]; y = np.r_[0, np.cumsum(np.cos(h[:-1] + np.diff(h) / 2) * .5)]
    k = np.arange(0, len(q), 40); flat = height
    pts = [[float(x[i]), float(y[i]), float(flat(q[i]))] for i in k]
    return {"id": "norway-lap", "location": "norway", "loop": True, "control_points": pts, "traffic_side": "right", "ego_lane": "R1",
            "lanes": [{"id": "L1", "width": 3.5, "dir": -1, "use": .45}, {"id": "R1", "width": 3.5, "dir": 1, "use": .55}],
            "shoulder": {"left": .6, "right": .6}, "bank": "auto", "speed_limit": 16.7, "surface": "asphalt_worn", "marking_style": "no",
            "edges": {"left": {"kerb": "none", "verge": .9}, "right": {"kerb": "none", "verge": .9}},
            "posts": {"type": "eu", "spacing": 25}, "drain_spacing": 0, "patches": {"per_km": 7}, "seed": 68,
            "barriers": [{"type": "wbeam", "side": "left", "s0": M1 + 14, "s1": STONES[0][0] - 2, "sink": True}, {"type": "wbeam", "side": "left", "s0": BR[1] + 1, "s1": BR[1] + 18, "sink": True},
                         {"type": "wbeam", "side": "left", "s0": 34, "s1": M0 - 12, "sink": True}],
            "bridges": [{"type": "beam", "s0": BR[0], "s1": BR[1], "ground": -5., "pier_spacing": 25}],
            "tunnels": [{"id": "nor-head", "role": "internal", "s0": M0, "s1": M1, "from": "norway", "to": "norway", "fans": 0}]}


def surface():
    return road.Surface(road.Segment(segment()))


def shore(s):
    """(sea-side shore, land-side start of the wall) as distances from the middle line; the land side goes negative at the inlet."""
    s = np.mod(s, LAP); b = lambda a, c, e=30.: smooth(a - e, a + e, s) * smooth(c + e, c - e, s)
    left = 11 + 100 * b(M0 + 22, M1 - 24, 26) + 4 * b(VIL[0] + 20, VIL[1] - 24, 16) + 30 * b(756, 782, 13) + 4 * fbm(s / 37, 0 * s, 3, seed=5) * (1 - b(BR[0], BR[1]))
    inlet = b(BR[0] + 4, BR[1] - 4, 11)
    return left, inlet


def tracks(out, surf=None):
    surf = surf or surface(); L = surf.length
    s = np.linspace(0, L, int(L / 5) + 1); P = surf.point(s, np.full(len(s), EGO))
    P[-1] = np.array(P[0]) + surf.c.step
    spec = dict(id="norway_loop", points=np.asarray(P).tolist(), yaw_step=0., smooth=.8, duration=60, speed_limit=[[0, 17.2], [530, 17.2], [625, 14.2], [775, 14.2], [860, 17.2], [960, 17.2]], surface="dry", mood="calm", seed=68, stops=[], indicators=[], tunnel={})
    clips, meta = track.build(spec)
    # both links leave the loop on its straights beside the headland and run dead straight and level to the join
    STRAIGHT = dict(kappa=[[0., 0.], [330., 0.]], grade=[[0., 0.], [330., 0.]], blend=1)
    spec["tunnel"] = dict(departure=STRAIGHT, arrival=STRAIGHT)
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
