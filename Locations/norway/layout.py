"""Plan of the Norway lap in numbers (numpy only; no Blender).  python3 Locations/norway/layout.py out_dir  -> tracks + checks.

Station s runs along the road's middle line, s = 0 is loop frame 0; the world repeats every lap. +Y is travel at the seam, sea on the LEFT.
    0..M0 granite cutting   M0..M1 tunnel through a headland (left bend, straight, right bend)   ..520 bay   BR bridge over an inlet
    VIL fishing village on a low spit to the left   ..960 granite cutting again
In the departure and arrival clips the headland holds the shared themed link tunnel instead (link(), World/TUNNEL_API.md).
"""
import json, math, os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
for p in (ROOT + "/World", ROOT + "/Motion"):
    if p not in sys.path:
        sys.path.append(p)
import road, track                                   # noqa: E402
from terrain_core import fbm, smooth                 # noqa: E402

LAP, M0, M1 = 960., 110., 290.
BR, VIL, EGO = (520., 622.), (636., 790.), 1.75
WHEN, NORTH = "2026-12-24T02:50", 33.                # full moon, sun 35 degrees down; +Y points 33 degrees east of north
STONES = ((324., 516.), (800., 988.))                  # old granite edge stones instead of a rail: the water stays in view
_BENDS = ((150, 214, .19), (218, 288, -.19), (372, 520, .20), (540, 730, -.40), (742, 905, .20))      # s0, s1, turn (left +)


def heading(s):
    return sum(a * (lambda x: x * x * x * (x * (6 * x - 15) + 10))(np.clip((np.asarray(s, float) - p) / (q - p), 0, 1)) for p, q, a in _BENDS)


def height(s):
    s = np.mod(np.asarray(s, float), LAP); return 9.6 + 2.1 * smooth(300, 500, s) * smooth(915, 650, s)          # level through the headland, highest on the bridge


def segment():
    q = np.arange(0, LAP + .25, .5); h = heading(q)
    x = np.r_[0, np.cumsum(-np.sin(h[:-1] + np.diff(h) / 2) * .5)]; y = np.r_[0, np.cumsum(np.cos(h[:-1] + np.diff(h) / 2) * .5)]
    k = np.arange(0, len(q), 40); pts = [[float(x[i]), float(y[i]), float(height(q[i]))] for i in k]
    return {"id": "norway-lap", "location": "norway", "loop": True, "control_points": pts, "traffic_side": "right", "ego_lane": "R1",
            "lanes": [{"id": "L1", "width": 3.5, "dir": -1, "use": .45}, {"id": "R1", "width": 3.5, "dir": 1, "use": .55}],
            "shoulder": {"left": .6, "right": .6}, "bank": "auto", "speed_limit": 16.7, "surface": "asphalt_worn", "marking_style": "no",
            "edges": {"left": {"kerb": "none", "verge": .9}, "right": {"kerb": "none", "verge": .9}},
            "posts": {"type": "eu", "spacing": 25}, "drain_spacing": 0, "patches": {"per_km": 7}, "seed": 68,
            "barriers": [{"type": "wbeam", "side": "left", "s0": M1 + 14, "s1": STONES[0][0] - 2, "sink": True}, {"type": "wbeam", "side": "left", "s0": BR[1] + 1, "s1": BR[1] + 18, "sink": True},
                         {"type": "wbeam", "side": "left", "s0": 34, "s1": M0 - 12, "sink": True}],
            "bridges": [{"type": "beam", "s0": BR[0], "s1": BR[1], "ground": -5., "pier_spacing": 25}],
            "tunnels": [{"id": "nor-head", "role": "internal", "style": "themed", "s0": M0, "s1": M1, "fans": 0}]}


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
    at = lambda m: dict(kappa=[[float(k), float(np.interp(d0 + m(k), d, kap) * (not M0 < m(k) < M1))] for k in range(0, 331, 2)], grade=[[float(k), float(np.interp(d0 + m(k), d, gr) * (not M0 < m(k) < M1))] for k in range(0, 331, 2)], blend=1)
    join = float(clips["loop"]["s"][track.PRE + 2880])
    spec["tunnel"] = dict(departure=at(lambda k: k), arrival=at(lambda k: join - k))
    clips, meta = track.build(spec); track.export(clips, meta, out)
    return surf, clips, meta


def link(clip, surf, join):
    """The headland's tunnel as it is in the departure or arrival clip: straight and level from the mouth to the join with the neighbour's half.
    join = (x, y) of the car at the dark end of the clip. The oncoming lane closes just inside, so the ego lane keeps its own line."""
    out = clip == "departure"; m = np.ravel(surf.point(M0 if out else M1, EGO)); a, b = (m[:2], np.asarray(join)) if out else (np.asarray(join), m[:2])
    L = float(np.hypot(*(b - a))); f = (b - a) / L; r = np.array([f[1], -f[0]]); y = np.linspace(0, L, 13); fix = 0 * y; c = (2., 46.) if out else (L - 46., L - 2.)
    w = 3.5 * (smooth(c[1], c[0], y) if out else smooth(c[0], c[1], y)); keys = [[0, 3.5], [c[0], 3.5], [c[1], 0.], [L, 0.]] if out else [[0, 0.], [c[0], 0.], [c[1], 3.5], [L, 3.5]]
    for _ in range(4):
        p = a + y[:, None] * f - (w / 2 + fix)[:, None] * r
        g = road.Surface(road.Segment({"id": "norway-" + clip, "location": "norway", "control_points": [[*map(float, q), float(m[2] - surf.point(M0, EGO)[2] + height(M0))] for q in p], "traffic_side": "right", "ego_lane": "R1",
             "lanes": [{"id": "L1", "width": keys, "dir": -1, "use": .45}, {"id": "R1", "width": 3.5, "dir": 1, "use": .55}], "shoulder": {"left": .6, "right": .6}, "bank": 0.0, "speed_limit": 22.2, "surface": "asphalt_worn", "marking_style": "no", "drain_spacing": 0,
             "tunnels": [{"id": "nor-" + clip, "role": "link_out" if out else "link_in", "style": "themed", "s0": 0., "s1": L, **({"to": "iceland"} if out else {"from": "nocturne"})}]}))
        e = np.array([np.ravel(g.point(q, float(np.squeeze(g.lane_center("R1", q)))))[:2] for q in np.clip(y, .01, g.length - .01)]); fix = fix + (e - a) @ r
    g.lane_error = float(np.abs((e - a) @ r).max()); return g


if __name__ == "__main__":
    surf, clips, meta = tracks(sys.argv[1]); print("problems", road.validate(surf)); print("lap", surf.length, "step", surf.c.step, "motion", meta["loop_length"], meta["mouth_from_join"])
    lp = clips["loop"]; i = np.arange(track.PRE, track.PRE + 7201, 4)
    print("speed %.1f..%.1f  s(720) %.1f  yaw range %.2f" % (lp["v"][i].min(), lp["v"][i].max(), lp["s"][i][720], np.ptp(lp["yaw"][i])), "rendered", {k: c["rendered"] for k, c in meta["clips"].items()})
    for n in ("loop", "departure", "arrival"):
        c = clips[n]; j = np.arange(track.PRE, track.PRE + (7201 if n == "loop" else 1441), 40)
        r = [surf.sample(float(c["x"][k]), float(c["y"][k]), s_hint=float(c["s"][k])) for k in j]
        ss = np.array([float(np.squeeze(q["s"])) for q in r]); u = np.array([float(np.squeeze(q["u"])) for q in r]); z = np.array([float(np.squeeze(q["z"])) for q in r])
        print(n, "s %.1f -> %.1f" % (ss[0], ss[-1]), "lane error max %.3f" % np.abs(u - EGO).max(), "height error max %.4f" % np.abs(z - c["z"][j]).max(), "mouth time", [round(float(np.interp(m, ss[:40], (j[:40] - track.PRE) / 120)), 1) for m in (M0, M1)], "yaw end %.4f" % c["yaw"][j[-1]])
        if n != "loop":
            k = j[-1] if n == "departure" else j[0]; g = link(n, surf, (c["x"][k], c["y"][k])); print("   link length %.1f  lane error %.3f" % (g.length, g.lane_error), road.validate(g))
