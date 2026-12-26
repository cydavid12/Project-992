"""Checks of Runtime/places/miami/wynwood.py on the test street: python3 Runtime/facades/test_wynwood.py"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wynwood_bench as T                                                  # noqa: E402

C, B = T.C, T.B
n = [0, 0]


def ok(c, what):
    n[not c] += 1
    if not c:
        print("FAILED", what)


city, *_ = T.city()
W = B.own("miami").wynwood()
plan = W.plan(city)
real, seen = W.compose, []


def spy(m, h, w, lo, top, ops, zones, lod, seed, band=None):
    t = C.Mesh()
    real(t, h, w, lo, top, ops, zones, lod, seed, band)
    a = 0.0
    for k in ("wall", "mural"):
        for v, f, *_ in t.parts.get(k, []):
            q = v[f]
            a += float(np.linalg.norm(np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]), axis=1).sum() / 2)
    want = w.L * (top - lo) - sum((min(o[1], w.L) - max(o[0], 0)) * (min(o[3], top) - max(o[2], lo)) for o in ops)
    ok(abs(a - want) < 1e-2 * max(want, 1), "wall of %s side %d: %.2f m2 of wall instead of %.2f" % (h.id, w.k, a, want))
    ok(all(o[0] > -1e-6 and o[1] < w.L + 1e-6 and o[3] < top + 1e-6 and o[1] > o[0] and o[3] > o[2] for o in ops), "opening outside its wall: %s side %d" % (h.id, w.k))
    ok(not any(a[0] < b[1] - 1e-6 and a[1] > b[0] + 1e-6 and a[2] < b[3] - 1e-6 and a[3] > b[2] + 1e-6 for i, a in enumerate(ops) for b in ops[:i]), "two openings in each other: %s side %d" % (h.id, w.k))
    seen.append((lod, len(ops), len(zones)))
    real(m, h, w, lo, top, ops, zones, lod, seed, band)


W.compose = spy
tri = {}
for h in city.houses:
    a = [city.build(h, l) for l in range(3)]
    b = [city.build(h, l) for l in range(3)]
    for l in range(3):
        same = a[l].tris() == b[l].tris() and all(np.array_equal(x, y) for k in a[l].parts for p, q in zip(a[l].parts[k], b[l].parts[k]) for x, y in zip(p, q))
        ok(same, "%s level %d differs between two builds" % (h.id, l))
        for k, ps in a[l].parts.items():
            ok(all(np.isfinite(x).all() for p in ps for x in p), "%s level %d %s: a number is not finite" % (h.id, l, k))
        tri.setdefault(l, []).append(a[l].tris())
ok(len(plan) > 5, "too few painted walls")
ok(any(s[1] for s in seen) and any(s[2] for s in seen), "no openings or no paint")
for q in plan.values():
    ok(all(0 <= min(z[4]) and max(z[4]) <= 1 and z[1] > z[0] for z in q), "picture outside its sheet")
import pickle                                                             # noqa: E402
ok(len(pickle.dumps(city.houses)) > 0, "the houses cannot be kept")       # the prepared city is pickled: a style must not hold a function
for h in city.houses:
    if not getattr(h, "wyn", None) or h.wyn["flat"] or h.wyn["kit"] == "metal":
        continue
    for w in city.walls(h):                                               # no long wall that the drive can see stays bare
        if w.L > 12 and w.hide <= 0 and w.n @ (W.path()[0][np.argmin(np.hypot(*(W.path()[0] - (w.a + w.t * w.L / 2)).T))] - (w.a + w.t * w.L / 2)) > 0:
            r = C.rng(city.D["seed"], h.id, "low", w.k)
            ok((h.id, w.k) in plan or len(W.low_ops(city, h, w, r, h.roof_z - h.base + h.par, w.front)) > 1, "bare wall of %.0f m: %s side %d" % (w.L, h.id, w.k))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "bench"))
import bare as M                                                          # noqa: E402  the measure of the whole route, here on the invented street
way = W.path()[0]
long, left = 0.0, 0.0
for h in city.houses:
    w_ = {w.k: w for w in city.walls(h)}
    face = lambda k: float(w_[k].n @ (way[np.argmin(np.hypot(*(way - (w_[k].a + w_[k].b) / 2).T))] - (w_[k].a + w_[k].b) / 2)) > 0
    for r_, l_, H_, x_ in M.bare(city, h, face):
        long, left = long + l_, left + x_
        ok(x_ < 12, "bare: %.0f of %.0f m, %s side %d" % (x_, l_, h.id, r_[0]))
ok(left < .02 * long, "bare walls on the street: %.0f of %.0f m" % (left, long))
print("bare %.0f of %.0f m of long walls" % (left, long))
print("triangles per house, median and most:", {l: (int(np.median(t)), max(t)) for l, t in tri.items()})
print("%d checks passed, %d failed" % tuple(n))
sys.exit(n[1] > 0)
