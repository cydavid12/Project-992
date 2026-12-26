"""python3 test_lane_uv.py: road coordinates of the driven road on the invented links of demo_driven.py. Exit code 1 on failure."""
import sys, types, numpy as np
import demo_driven as D, lane_uv as U
bad = 0
def check(name, ok, info=""): global bad; print("ok  " if ok else "FAIL", name, info); bad += not ok
L4 = [(-4.95, 3.3, -1), (-1.65, 3.3, -1), (1.65, 3.3, 1), (4.95, 3.3, 1)]
a, b = D.link("a", [[0, -250], [0, -190]], L4, -9, 9), D.link("b", [[0, -190], [0, -20]], L4, -9, 9)
arm = lambda n, e, s: dict(link=n, end=e, s_edge=s)
G = types.SimpleNamespace(links=[a, b], juncs=[dict(arms=[arm("a", 1, 58.8), arm("b", 0, 1.2)]), dict(arms=[arm("b", 1, 168.), arm("x", 0, 2.), arm("y", 0, 2.)])])
G.lane_dir = lambda p: np.tile([0., -1.], (len(p), 1))
b_, o = U.borders(b.prof[0]); check("lane borders in order, number 0 in the middle", (np.diff(b_) > 0).all() and abs(b_[o]) < 1e-6, b_.round(2).tolist())
r = U.across(b, np.full(5, 80.), b_); check("every lane border on a multiple of LANE", np.allclose(r % U.LANE, 0) or np.allclose(np.minimum(r % U.LANE, U.LANE - r % U.LANE), 0), r.tolist())
for l in (a, b):
    n = l.length; uv, k = U.on_link(G, l, np.array([[[0., -250 if l is a else -190]] * 3, [[0., -190 if l is a else -20]] * 3])); d = uv[1, 0, 0] - uv[0, 0, 0]
    check(f"link {l.id}: whole slabs, stretched under 5 %", abs(d / U.SLAB - round(d / U.SLAB)) < 1e-6 and abs(d / n - 1) < .05, (round(float(d), 3), round(n, 2)))
uv, uv2 = U.ground(G, np.array([[1, -100], [2, -100], [1, -99], [1, -21], [2, -21], [1, -20.5]], float)); t = np.linalg.norm(uv2, axis=1) - 1
check("trust 1 on the open road, 0 in the junction", np.allclose(t[:3], 1) and np.allclose(t[3:], 0), t.round(3).tolist())
sys.exit(bad > 0)
