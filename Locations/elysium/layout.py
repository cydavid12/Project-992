"""Elysium 60 s circuit: road alignment, heights and Motion spec. Plain Python and numpy, no Blender.

Order round the lap (s in metres): meadow foot 0, pale stone passage, root cavern, cedar forest, dark stone span, silver meadow.
All bends turn left, so the drop is on the driver's right. The world stands still: the last point is the first.
    python3 layout.py        prints the checks and writes track_spec.json
"""
import json, math, os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
for p in (ROOT + "/World", ROOT + "/Motion"):
    if p not in sys.path:
        sys.path.append(p)
import road  # noqa: E402

LANE, SHOULDER = 3.4, .55
T_IN, T_OUT = 62., 168.            # mouths of the passage and the cavern
B_IN, B_OUT = 338., 436.          # bridge ends
START = -36.                       # road station of clip frame 0
MEET = 640.                        # road station of the oncoming car at frame 0
JOIN = 256.                        # road station of loop frame 720, where the arrival joins
CLOUD = -62.                       # mean top of the cloud sea
# (length, turn in degrees, ease) : clothoid-like bends, solved below so that the lap closes
PARTS = [(56., 0.), (84., 86.), (98., 3.), (102., 108.), (92., 3.), (66., 68.), (44., 2.), (86., 90.), (40., 0.)]
Z = [(0, 0.), (50, .15), (100, 1.6), (150, 4.), (260, 8.6), (320, 10.6), (360, 11.2), (410, 11.4), (460, 10.8), (520, 8.), (580, 4.3), (625, 1.6), (655, .5), (675, .1)]      # over a nominal 685 m


def _plan(L):
    k = []
    for (_, turn), l in zip(PARTS, L):
        t = (np.arange(200) + .5) / 200
        w = np.clip(np.minimum(t, 1 - t) / .22, 0, 1); w = w * w * (3 - 2 * w)
        k.append((l, np.radians(turn) * w / w.sum(), l / 200))
    d = np.concatenate([a[1] for a in k]); h = np.concatenate([[a[2]] * 200 for a in k])
    yaw = np.cumsum(d) - d / 2
    x, y = np.cumsum(-np.sin(yaw) * h), np.cumsum(np.cos(yaw) * h)
    return np.r_[0, np.cumsum(h)], np.r_[0, x], np.r_[0, y]


def solve():
    """Stretch the two straights that decide the closure."""
    L = [p[0] for p in PARTS]
    for _ in range(30):
        s, x, y = _plan(L); e = np.array([x[-1], y[-1]])
        J = []
        for i in (2, 4, 6):
            M = list(L); M[i] += .5; _, a, b = _plan(M); J.append([(a[-1] - x[-1]) * 2, (b[-1] - y[-1]) * 2])
        dl = np.linalg.lstsq(np.array(J).T, -e, rcond=None)[0]
        for i, q in zip((2, 4, 6), dl):
            L[i] += q
    return L


def centre():
    s, x, y = _plan(solve())
    n = 44; q = np.linspace(0, s[-1], n + 1)
    zs = np.array(Z); zs[:, 0] *= s[-1] / 685.
    tab = np.r_[zs[zs[:, 0] < s[-1] - 5], [[s[-1], 0.], [s[-1] + 60, 0.]]]
    fine = np.arange(-120, s[-1] + 120, 1.); per = s[-1]
    zf = np.interp(fine % per, tab[:, 0], tab[:, 1]); w = np.hanning(61); w /= w.sum()
    zz = np.convolve(np.r_[zf], w, "same"); zq = np.interp(q, fine, zz); zq[[0, 1, 2, -3, -2, -1]] = 0.
    return np.c_[np.interp(q, s, x), np.interp(q, s, y), zq], s[-1]


def segment(tunnel=True, **over):
    P, L = centre()
    d = {"id": "elysium-lap", "loop": True, "control_points": P.round(4).tolist(), "traffic_side": "right",
         "lanes": [{"id": "L1", "width": LANE, "dir": -1, "use": .45}, {"id": "R1", "width": LANE, "dir": 1, "use": .6}], "ego_lane": "R1",
         "shoulder": SHOULDER, "bank": "auto", "speed_limit": 16., "surface": "asphalt_worn", "marking_style": "eu", "drain_spacing": 0, "studs": False, "seed": 18,
         "patches": {"per_km": 5},
         "edges": {"left": {"kerb": "none", "verge": 1.0}, "right": {"kerb": "none", "verge": 1.0}},
         "barriers": [{"type": "stone", "side": "right", "s0": 86., "s1": 146.}, {"type": "stone", "side": "right", "s0": 206., "s1": 326.}, {"type": "stone", "side": "right", "s0": 450., "s1": 560.}], "bridges": [{"type": "masonry", "s0": B_IN, "s1": B_OUT, "ground": -90., "rail": None}],
         "tunnels": []}
    d.update(over)
    return d


def surface(**over):
    return road.Surface(road.Segment(segment(**over)))


def spec(surf):
    s = START + np.linspace(0, surf.length, int(surf.length / 4) + 1)
    u = np.array([surf.lane_center("R1", a) for a in s])
    P = np.array([surf.point(a, b) for a, b in zip(s, u)]); P[-1] = P[0]
    # the clips that branch off keep the lap's own bends and grade as far as the shared mouths; Motion fades the rest
    blend, tun = 40., {}
    w = lambda m: 1 - np.clip(m / blend, 0, 1) ** 2 * (3 - 2 * np.clip(m / blend, 0, 1))
    for name, at, sign, reach in (("departure", START, 1, 104.), ("arrival", JOIN, -1, 96.)):
        m = np.arange(0., 141., 2.); fr = [surf.frame(at + sign * q) for q in m]; ease = 1 - np.clip((m - reach) / 24., 0, 1)
        k, g = np.array([f["kappa"] for f in fr]), np.array([f["grade"] for f in fr])
        if name == "departure":                 # its mouth lies before the bend: go straight in
            k = k * 0
        tun[name] = {"blend": blend, "kappa": np.c_[m, k * (1 - w(m)) * ease].round(6).tolist(), "grade": np.c_[m, g * (1 - w(m)) * ease].round(6).tolist()}
    return {"id": "elysium", "points": P.round(4).tolist(), "duration": 60, "smooth": .8, "seed": 18, "surface": "dry", "mood": "flow",
            "speed_limit": 30., "tunnel": tun}


def rim(sc, i, toward, turn=0.):
    """A point on the edge of floating mass i, on the side that faces `toward`."""
    import numpy as np
    ob, md = sc.masses[i]; v, n = md.verts, md.normals(); d = np.asarray(toward)[:2] - np.array(ob.location)[:2]; a = math.atan2(d[1], d[0]) + turn; b = a - ob.rotation_euler.z
    ok = np.flatnonzero(n[:, 2] > .55); q = v[ok, :2] @ [math.cos(b), math.sin(b)]; side = np.abs(v[ok, :2] @ [-math.sin(b), math.cos(b)]); j = ok[np.argmax(q - 3 * side)]
    p = v[j] * ob.scale[0]; c, s = math.cos(ob.rotation_euler.z), math.sin(ob.rotation_euler.z); return np.array([p[0] * c - p[1] * s, p[0] * s + p[1] * c, p[2]]) + np.array(ob.location), a


def place_falls(sc):
    """Falling water: from the rims of floating masses, and one stream at the head of the basin left of the bridge."""
    from world import CLOUD
    F, L = sc.falls, sc.L; c = L.P[:, :2].mean(0); b = L.basin if hasattr(L, "basin") else None
    m = b["mid"]; top = m[:2] + b["left"] * 78 + b["along"] * 4; z = float(sc.terr.height(*(m[:2] + b["left"] * 104 + b["along"] * 4)))
    F.add("ELY_Fall_basin", (top[0], top[1], z - .6), 5., z - CLOUD + 12, math.atan2(b["along"][1], b["along"][0]), 4., seed=2, speed=15.)
    for j, (i, turn, w, wind) in enumerate(((0, .55, 13., 34.), (1, -.30, 26., 60.), (2, .5, 30., 80.), (3, .2, 12., 30.), (7, .35, 11., -30.), (12, -.4, 13., 35.), (13, .2, 24., 50.), (10, .3, 20., -45.))):
        if not hasattr(sc, "masses"):
            break
        p, a = rim(sc, i, m, turn); out = np.array([math.cos(a), math.sin(a)]); F.add(f"ELY_Fall_{i}", (p[0] + out[0] * 1.5, p[1] + out[1] * 1.5, p[2] + .3), w, p[2] - CLOUD - 10, a + math.pi / 2, wind, seed=20 + j, speed=20.)


if __name__ == "__main__":
    S = surface()
    print("length", round(S.length, 2), "closure", S.c.pos(0.), S.c.pos(S.length)); print("validate", road.validate(S))
    json.dump(spec(S), open(os.path.join(HERE, "track_spec.json"), "w"))
