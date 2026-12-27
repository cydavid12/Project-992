"""Rules for the green beside a causeway (wg_nature.groom), on a made-up road: python3 Runtime/worldgen/test_groom.py"""
import os
import sys

import numpy as np
import shapely

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wg_nature as W                                                      # noqa: E402
import wg_net                                                              # noqa: E402

bad = 0


def check(name, ok, more=""):
    global bad
    bad += not ok
    print("ok   " if ok else "FAIL ", name, more)


class Link:
    kind, urban, bridge, id, name, length = "trunk", False, False, 7, "test", 1200.0
    s = np.linspace(0, 1200, 121)
    p = np.stack([s, 0 * s], 1)
    r = np.tile([0., -1.], (121, 1))
    ul, ur = np.full(121, -8.), np.full(121, 8.)
    at = wg_net.Link.at


class Ground:
    links, seed, bridge_poly = [Link()], 1, shapely.box(500, -30, 560, 30)
    car = shapely.box(0, -8, 1200, 8)
    H = staticmethod(lambda q: np.zeros(len(q)))


g = np.random.default_rng(3)
R = []
for x in np.arange(2, 1198, 1.6):
    for side in (-1, 1):
        for d in (2.2, 5.5, 9, 13, 20):
            if not 498 < x < 562:
                R.append(["seagrape|%d" % g.integers(4), x + g.normal(0, .3), side * (8 + d), 0., 0., float(g.uniform(.5, 1.6)), .5, .1])
R.append(["liveoak|0", 100., 12., 0., 0., 1., .5, .1])
A = W.groom(R, Ground())
B = W.groom(R, Ground())
xy = lambda n: np.array([q[1:3] for q in A if q[0].startswith(n)])
check("the same input gives the same answer", A == B)
check("other plants stay as they are", R[-1] in A)
check("what stands farther than 14 m stays as it is", sum(q[0][:4] == "seag" and abs(q[2]) > 23 for q in A) == sum(q[0][:4] == "seag" and abs(q[2]) > 23 for q in R))
h, s = xy("hedge"), xy("seagrape")
check("there are stretches of cut hedge", len(h) > 40, "%d modules" % len(h))
check("no hedge on the road or under the bridge", not shapely.contains_xy(Ground.car.buffer(.7), *h.T).any() and not shapely.contains_xy(Ground.bridge_poly, *h.T).any())
check("no hedge twice in one place", min(np.sort(np.hypot(*(h - q).T))[1] for q in h) > 1.0)
for side in (-1, 1):
    f = s[(s[:, 1] * side > 0) & (abs(s[:, 1]) < 22)]
    n = np.histogram(f[:, 0], np.arange(0, 1201, 10))[0]
    check("side %d: no unbroken wall" % side, .12 < (n <= 6).mean() < .7, "%.0f %% of the length open" % (100 * (n <= 6).mean()))
near = [q[5] for q in A if q[0][:4] == "seag" and abs(q[2]) < 11]
back = [q[5] for q in A if q[0][:4] == "seag" and 16 < abs(q[2]) < 18]
check("low in front, high behind", np.mean(near) < .62 * np.mean(back), "%.2f and %.2f" % (np.mean(near), np.mean(back)))
sys.exit(bool(bad))
