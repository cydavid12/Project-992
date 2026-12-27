"""The chase camera along the whole set drive against everything of the built city that does not move: is its eye in a wall, parapet, house, post or crown, or does one stand between it and the Porsche?
Moving and parked vehicles: Runtime/app/tests/lap.gd, which also starts this file.

    python3 Runtime/worldgen/wg_camera.py miami [--json=<file>]    every place as km, what, in or between; exit 1 when there is any, 2 without a built city (cache/worldgen/<slug>/tiles)
    python3 Runtime/worldgen/wg_camera.py --test                   proves the measuring on a made-up road; needs no city
Place, distance and lag are read from Runtime/app/core/chase_camera.gd, so a change there is measured the next time. Walls come from the finest tiles, posts and plants from the lists beside them.
"""
import glob
import json
import multiprocessing as mp
import os
import re
import sys

import numpy as np
import shapely

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wg_common as C                                                      # noqa: E402
import wg_drive                                                            # noqa: E402
import wg_walls as W                                                       # noqa: E402

NEAR, UP = .3, .2                                                           # metres kept free to the side and over and under the line from the eye to the car
AIM = .95                                                                  # height the camera looks at
SHARES = np.r_[0, .12, .24, .36, .48, .6]                                   # points on that line, from the eye to the tail of the car
TOP, GRIP = 14.0, 2.2                                                      # speed of the drive in town and sideways grip, only for the lag in bends


def camera():
    """distance, height, side and lag of chase_camera.gd"""
    t = open(os.path.join(C.ROOT, "Runtime", "app", "core", "chase_camera.gd")).read()
    n = {k: float(re.search(r"^var %s := (-?[\d.]+)" % k, t, re.M).group(1)) for k in ("distance", "height", "side")}
    n["lane"] = float(re.search(r"^const LANE := ([\d.]+)", t, re.M).group(1))
    n["lag"] = float(re.search(r"_yaw = lerp_angle\(_yaw, yaw, 1\.0 - exp\(-delta \* ([\d.]+)\)\)", t).group(1))
    return n


def eyes(p, h, c, ds=.5):
    """Eye for every point of a closed path (x, y north, z) with unit headings h: the camera's heading follows the car's a little late, as in the app."""
    a = np.unwrap(np.arctan2(h[:, 1], h[:, 0]))
    bend = np.abs(np.gradient(a)) / ds
    dt = ds / np.clip(np.sqrt(GRIP / np.maximum(bend, 1e-4)), 3, TOP)
    late = np.empty(len(a))
    y = a[0]
    for i, w in enumerate(a):
        y += (w - y) * (1 - np.exp(-dt[i] * c["lag"]))
        late[i] = y
    f = np.stack([np.cos(late), np.sin(late)], 1)
    right = np.stack([f[:, 1], -f[:, 0]], 1)
    e = p[:, :2] - f * c["distance"] + right * c["side"]
    back, n = int(14 / ds), len(p)                                         # _back_in_lane() there: never more than `lane` to the left of the line driven
    best, side, to = np.full(n, np.inf), np.zeros(n), np.zeros((n, 2))
    for k in range(back):
        q = np.roll(p[:, :2], k, 0)
        d, r = np.hypot(*(e - q).T), np.stack([np.roll(h, k, 0)[:, 1], -np.roll(h, k, 0)[:, 0]], 1)
        w = (d < best) & (np.arange(n) >= k)
        best[w], side[w], to[w] = d[w], ((e - q) * r).sum(1)[w], r[w]
    soft = lambda x: .04 * np.log1p(np.exp(np.clip(x / .04, -20, 80)))
    e = e + to * (soft(-max(c["lane"], .05 - c["side"]) - side) - soft(side - c["lane"]))[:, None]
    return np.c_[e, p[:, 2] + c["height"]]


class Sight(W.Way):
    """Points on the line from the eye to the car; the fifth column is the km, the sixth the share of the line."""

    def __init__(self, s, eye, car):
        P, self.name = [], [str(q) for q in SHARES]
        to = np.c_[car[:, :2], car[:, 2] + AIM]
        for q in SHARES:                                                   # z lowered so that the height window of wg_walls lies round the line
            c = eye + (to - eye) * q
            P.append(np.c_[c[:, :2], c[:, 2] - UP - W.LOW, np.full(len(c), NEAR), s / 1000, np.full(len(c), list(SHARES).index(q))])
        self.done(P)

    def hits(self, q):
        k, w = super().hits(q)
        o = w[:, 2] - self.p[k, 2] - W.LOW < 2 * UP if len(k) else np.zeros(0, bool)
        return k[o], w[o]


R = None


def _tile(a):
    slug, i, j = a
    from wg_check import read
    out = {}
    for node, mat, q in W.tile(slug, i, j, read):
        for k, w in zip(*R.hits(q)):
            share, km = SHARES[int(R.p[k, 5])], round(R.p[k, 4], 4)
            if out.get((km, node, mat), (9,))[0] > share:
                out[km, node, mat] = (float(share), [round(float(v), 1) for v in w])
    return out


def lists(slug, eye, s, car):
    """Posts, furniture and plants round the eye, by the shapes of wg_clear.py."""
    import wg_clear as K
    from shapely.geometry import LineString
    S = K.Roads.__new__(K.Roads)
    a = range(0, len(eye), 20)
    S.g = np.array([LineString(eye[i:i + 21, :2]).buffer(NEAR, cap_style="flat") for i in a if len(eye[i:i + 21]) > 1], object)
    S.z = np.array([car[i:i + 21, 2].mean() for i in a if len(eye[i:i + 21]) > 1])
    S.kind = [s[i] / 1000 for i in a if len(eye[i:i + 21]) > 1]
    S.n = len(S.g)
    S.s, S.p = s, eye
    shapely.prepare(S.g)
    S.tree = shapely.STRtree(S.g)
    K.CAR = K.HEAD = camera()["height"] + UP
    log, missing = [], []
    for what, there, go in (("furniture", glob.glob(C.out(slug, "tiles", "tile_*_lod*.json")), K.furniture), ("plants", glob.glob(os.path.join(C.ROOT, "cache", "worlds", slug, "nature", "*_*.json")), K.plants)):
        if there and (what != "plants" or os.path.exists(C.out(slug, "buildings.json"))):
            go(S, slug, False, log)
        else:
            missing.append(what)
    return [dict(km=q["km"], to=q["km"], what=q["what"] + " (%s)" % q["how"], where="in", at=q["at"]) for q in log if q["km"] is not None], missing


def places(found, gap=.012):
    """One line per place: neighbouring points of the drive with the same thing."""
    out = []
    for (km, node, mat), (share, at) in sorted(found.items(), key=lambda q: (q[0][1:], q[0][0])):
        w = f"{node}/{mat}"
        if out and out[-1]["what"] == w and km - out[-1]["to"] < gap:
            out[-1]["to"] = km
            if not share:
                out[-1]["where"] = "in"
        else:
            out.append(dict(km=km, to=km, what=w, where="in" if not share else "between", at=at))
    return out


def run(slug, jobs=2):
    global R
    s, p, h = wg_drive.path(slug)
    eye = eyes(p, h, camera())
    R = Sight(s, eye, p)
    near = {(int(np.floor(x / W.T)), int(np.floor(-y / W.T))) for x, y in np.r_[eye[:, :2] - 3, eye[:, :2] + 3]}
    cells = [(slug, i, j) for i, j in sorted(near) if os.path.exists(C.out(slug, "tiles", f"tile_{i}_{j}_lod0.glb"))]
    if not cells:
        return None, ["the built city"]
    found = {}
    with mp.get_context("fork").Pool(jobs) as pool:
        for o in pool.imap_unordered(_tile, cells):
            for k, v in o.items():
                if k not in found or v[0] < found[k][0]:
                    found[k] = v
    more, missing = lists(slug, eye, s, p)
    if len(cells) < len(near):
        missing.append("%d of %d tiles" % (len(near) - len(cells), len(near)))
    return sorted(places(found) + more, key=lambda q: q["km"]), missing


def test():
    c = dict(distance=7.2, height=1.6, side=-1.7, lag=3.2, lane=1.75)
    y = np.arange(0, 200, .5)
    p, h = np.c_[0 * y, y, y * .05], np.c_[0 * y, 0 * y + 1]
    e = eyes(p, h, c)
    S = Sight(y, e, p)
    ok = [np.allclose(e[100], [-1.7, y[100] - 7.2, p[100, 2] + 1.6], atol=.011)]  # 1 cm: the soft edge of the lane
    a = np.linspace(0, np.pi / 2, 40)                                      # eye 0.36 m higher over the road there: it is 7.2 m further down the slope
    # a bend to the left: the late camera swings out to the right, never more than half the angle
    q = np.c_[-12 + 12 * np.cos(a), 12 * np.sin(a), 0 * a]
    late = eyes(q, np.c_[-np.sin(a), np.cos(a)], c)
    now = eyes(q, np.c_[-np.sin(a), np.cos(a)], dict(c, lag=1e6))
    d = np.hypot(*(late - now)[-1, :2])
    ok.append(.3 < d < 5)
    print("ok  " if all(ok) else "FAIL", "place of the eye, %.1f m late at the end of a tight bend" % d)

    def wall(x, y0, y1, lo, hi):
        a, b, u = np.array([x, y0, y0 * .05 + lo]), np.array([x, y1, y1 * .05 + lo]), [0, 0, hi - lo]
        return np.array([[a, b, b + u], [a, b + u, a + u]])
    for what, t, want in (("a wall at the eye", wall(-1.8, 50, 90, 0, 3), 0), ("a parapet of 0.81 m there", wall(-1.8, 50, 90, 0, .81), None), ("one of 1.9 m", wall(-1.8, 50, 90, 0, 1.9), 0), ("a wall 0.6 m beside it", wall(-2.3, 50, 90, 0, 3), None),
                          ("a post between it and the car", wall(-.95, 60, 60.1, 0, 3), 1), ("a branch over it", wall(-1.7, 50, 90, 2.7, 4), None), ("a bridge under it", wall(-1.7, 50, 90, -6, -1), None)):
        k = S.hits(t)[0]
        got = None if not len(k) else 0 if (S.p[k, 5] == 0).any() else 1
        ok.append(got == want)
        print("ok  " if ok[-1] else "FAIL", what, got)
    sys.exit(not all(ok))


if __name__ == "__main__":
    if "--test" in sys.argv:
        test()
    out, missing = run(sys.argv[1])
    if out is None:
        print("camera: no built city here (cache/worldgen/%s/tiles)" % sys.argv[1])
        sys.exit(2)
    for q in out:
        print("km %.2f to %.2f %s %s at %s" % (q["km"], q["to"], q["where"], q["what"], q["at"]))
    for a in sys.argv:
        if a.startswith("--json="):
            json.dump(dict(places=out, not_checked=missing), open(a[7:], "w"))
    print("camera: %d places; not checked: %s" % (len(out), ", ".join(missing) or "nothing"))
    sys.exit(bool(out))
