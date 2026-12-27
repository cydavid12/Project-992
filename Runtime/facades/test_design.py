"""Checks of Runtime/places/miami/design.py on an invented street along the drive: python3 Runtime/facades/test_design.py"""
import os
import pickle
import sys

import numpy as np
import shapely

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "bench")]
import wynwood_bench as T                                                  # noqa: E402

C, B = T.C, T.B
B.own("miami")
D = B.OWN["miami"].design()
import json                                                                # noqa: E402
J = json.load(open(os.path.join(C.ROOT, "Runtime", "director", "paths", "miami.json")))
a = next(q["from_m"] for q in J["streets"] if q["street"] == "Northeast 40th Street")
b = next(q["from_m"] for q in J["streets"] if q["from_m"] > a)
T.KM = (a / 1000 + .02, b / 1000 - .015)
n = [0, 0]


def ok(c, what):
    n[not c] += 1
    if not c:
        print("FAILED", what)


city, P, long, mid, cross = T.city()
hs = [h for h in city.houses if getattr(h, "dd", None)]
ok(len(hs) == len(city.houses) and len(hs) > 12, "%d of %d houses belong to the district" % (len(hs), len(city.houses)))
plan = D.plan(city)
for h in hs:
    for o in hs:
        ok(o is h or h.poly.distance(o.poly) > 8 or plan[h.id]["kit"] != plan[o.id]["kit"], "the same skin side by side: %s %s" % (h.id, o.id))
names = [plan[h.id]["name"] for h in hs]
ok(len(set(names)) == min(len(names), len(D.NAMES)), "a name comes twice")
ok(D.NAMES == list(dict.fromkeys(D.NAMES)), "a name stands twice in the list")
shapely.prepare(city.g.car.g if hasattr(city.g.car, "g") else city.g.car)
tri = {}
for h in hs:
    for l in range(3):
        m, q = city.build(h, l), city.build(h, l)
        ok(m.tris() == q.tris() and all(np.array_equal(x, y) for k in m.parts for r, s in zip(m.parts[k], q.parts[k]) for x, y in zip(r, s)), "%s level %d differs between two builds" % (h.id, l))
        tri.setdefault(l, []).append(m.tris())
        for k, ps in m.parts.items():
            for p in ps:
                ok(all(np.isfinite(x).all() for x in p), "%s level %d %s: a number is not finite" % (h.id, l, k))
                if k == "dd_skin":
                    ok((p[5][:, :3] <= .861).all() and (p[6][:, 0] < 10).all() and (p[6][:, 1] > 0).all(), "%s: paint or kind out of range" % h.id)
                low = p[0][p[0][:, 2] < h.base + 4.0]
                ok(not len(low) or not shapely.contains_xy(city.g.car, low[:, 0], low[:, 1]).any(), "%s: something of it stands in the road" % h.id)
        # closed: every wall that is not hidden reaches from the foot to the roof edge at both its ends
        for w in city.walls(h):
            if w.L < 1.5 or w.hide > 0:
                continue
            v = np.concatenate([p[0] for k, ps in m.parts.items() if k in ("dd_skin", "wall") for p in ps])
            d, u = (v[:, :2] - w.a) @ w.n, (v[:, :2] - w.a) @ w.t
            z = v[(np.abs(d) < .06) & (u > -.05) & (u < w.L + .05), 2]
            ok(len(z) and z.min() < h.foot + .05 and z.max() > h.roof_z + h.par - .1, "%s side %d level %d is not closed" % (h.id, w.k, l))
ok(len(pickle.dumps(city.houses)) > 0, "the houses cannot be kept")
import bare as M                                                          # noqa: E402
way = D.path()
total = left = 0.0
for h in hs:
    w_ = {w.k: w for w in city.walls(h)}
    face = lambda k: float(w_[k].n @ (way[np.argmin(np.hypot(*(way - (w_[k].a + w_[k].b) / 2).T))] - (w_[k].a + w_[k].b) / 2)) > 0
    for r, l, H, x in M.bare(city, h, face):
        total, left = total + l, left + x
        ok(x < 12, "bare: %.0f of %.0f m, %s side %d" % (x, l, h.id, r[0]))
ok(left < .03 * total, "bare walls on the street: %.0f of %.0f m" % (left, total))
out, green = D.things(city)
ok(any(q[0] == "trough" for q in out) and len(green) > 10, "no planted kerb")
for k, p, turn, i in out:
    q = shapely.Point(p)
    ok(city.g.car.distance(q) > .3, "%s stands in the road" % k)
    ok(not any(h.poly.distance(q) < .3 for h in hs), "%s stands in a house" % k)
for l in (0, 1):
    m = C.Mesh()
    D.dome(m, D.HEART, 4.0, 4.3, l)
    for k in range(3):
        D.sculpture(m, D.HEART + [9, 0], 4.0, k, l)
    ok(all(np.isfinite(x).all() for ps in m.parts.values() for p in ps for x in p), "court: a number is not finite")
    print("court, level %d: %d triangles" % (l, m.tris()))
print("bare %.0f of %.0f m of long walls; %d things" % (left, total, len(out)))
print("triangles per house, median and most:", {l: (int(np.median(t)), max(t)) for l, t in tri.items()})
print("%d checks passed, %d failed" % tuple(n))
sys.exit(n[1] > 0)
