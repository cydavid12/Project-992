#!/usr/bin/env python3
"""python3 Runtime/facades/bench/test_collins.py: rules of the Mid-Beach houses (places/collins.py, fx/coast.py) on invented plots along the real line; no built city needed."""
import math, os, random, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.join(HERE, "..")]
import street as ST
import build
from fx.street import Signs
from places import collins as K, tower as T

bad = []
def ok(c, t): print(("ok    " if c else "FAIL  ") + t); None if c else bad.append(t)
plots, rows = ST.plots(); L = ST.L; seg = lambda a, b: L[int(a * 200):int(b * 200)]
S = {"41st Street": seg(25.45, 26.65), "Indian Creek Drive": seg(26.66, 27.95), "Collins Avenue": seg(27.96, 29.6)}; so = lambda n: S.get(n, np.zeros((0, 2)))
c = (3000.0, 3900.0); ring = lambda x, y, w, d: [[x, y], [x + w, y], [x + w, y + d], [x, y + d], [x, y]]
far = [dict(id="%08x-back" % i, footprint=ring(c[0] + 45 * i, c[1], 30, 18), base=1.2, roof=1.2 + h, top=2.0 + h, storeys=max(1, round(h / 3)), ground_storey=3.0, storey=3.0, style="deco", tile=[11, -16]) for i, h in enumerate((9.0, 14.0, 30.0, 60.0))]
twin = dict(far[3], id=far[0]["id"] + "#1", footprint=ring(c[0] + 136, c[1] + 1, 28, 16), base=10.0, roof=61.0, top=61.6)      # the scan's volume over the podium is the neighbour's tower
B = {b["id"]: b for b in plots + far + [twin]}; seen = {b["id"]: {str(k): [900, 400, 120.0, 400.0, 26.0, 28.0] for k in range(4)} for b in far}; K.rows = lambda: rows
A = K.auto(B, so, set()); ids = list(A)
ok(len(A) > 30, "%d fronts beside the drive" % len(A))
ok(all(A[a]["body"] != A[b]["body"] or A[a]["face"] != A[b]["face"] for a, b in zip(ids, ids[1:])), "no two neighbours share colour and kind of front")
same = sum(A[a]["face"] == A[b]["face"] and A[a].get("manner") == A[b].get("manner") for a, b in zip(ids, ids[1:])); ok(same <= len(A) // 12, "neighbours with the same kind of front: %d of %d" % (same, len(A)))
ok(K.twins(B) == {twin["id"]}, "a scanned volume that is a house of its own is not built twice"); ok(A == {} or str(K.auto(B, so, set()).keys()) == str(A.keys()), "a second run chooses the same houses")
G = K.behind(B, set(A), seen); ok(len(G) == 1 and len(next(iter(G.values()))["members"]) == 4 and len(next(iter(G.values()))["also"]) == 3, "the rows behind share one mesh a tile, all four are taken out of the city")
class Sg(Signs):
    def text(self, *a, **k): return (lambda a, b: (0.1 * a, 0.02 * (1 - b)), 0, 0, 0, 4.0, [0.0, 1.0], 60.0, 80)      # no fonts needed; what fx/neon.py Signs.text returns
sg = Sg(build.ROOT); tri = np.zeros(4); fine = True; low = 9.0; kinds = set()
for i in ids[:14] + [k for k in ids[14:] if A[k]["face"] not in {A[q]["face"] for q in ids[:14]}][:4] + list(G):
    s = (A.get(i) or G.get(i)); site = s["site"](B[i], None, s, sg) if "site" in s else build.Site(B[i], so(s["street"]), s, sg); s["make"](site, s); kinds.add(s["face"])
    for lod in range(4):
        g = site.m.collect(lod); fine &= all(np.isfinite(v[0]).all() and np.isfinite(v[1]).all() for v in g.values()); tri[lod] += sum(len(v[5]) for v in g.values()); low = min(low, min(float(v[0][:, 1].min()) for v in g.values()))
ok(fine, "every corner is a number, kinds built: " + ", ".join(sorted(k for k in kinds if len(k) > 2))); ok(tri[0] > tri[1] >= tri[2] >= tri[3] > 0, "each level is lighter than the one before: %s triangles" % tri.astype(int).tolist()); ok(low > -3.0, "nothing hangs deeper than three metres under the street (%.1f)" % low)
# a round corner is one side
from fx import coast as CO
arc = [(20 + 6 * math.sin(a), -6 + 6 * math.cos(a)) for a in np.linspace(0, math.pi / 2, 8)]; pts = [(0.0, 0.0)] + arc + [(26.0, -30.0), (0.0, -30.0)]; b = dict(id="round000", footprint=pts + pts[:1], base=0.0, top=12.0, tile=[0, 0], storeys=3)
P = dict(K.style(b, "Indian Creek Drive", 12.0, 20.0, 700, random.Random(3), [], [], {}), face="punched", base="flats", upper=[], seen=[900] * len(pts), storeys=3); st = build.Site(b, np.array([(float(x), 20.0) for x in range(-60, 80, 5)]), P, sg); H = None
keep = CO.House.volume
def spy(self, *a, **k): global H; keep(self, *a, **k); H = H or self
CO.House.volume = spy; CO.coast(st, P); CO.House.volume = keep; ok(len(H.E) == 3 and max(e.L for e in H.E) > 50, "front, round corner and side are one wall with one row of windows (%d sides)" % len(H.E))
# every side of an outline is drawn and lit by its own direction, also the last one (it had the first one's and was turned inside out)
from fx.mesh import Plan, Mesh
import shapely
from fx import roads as RO
pl = Plan([(0, 0), (12, 0), (12, -9), (0, -9)]); m = Mesh(); own = True
for a, b in pl.edges: m.parts = []; m.slab(pl, "coast", a, b, 0, 3, 0, 0.4, [1, 1, 1, 1], "f"); V, N = m.parts[0][2], m.parts[0][3]; mid = np.array([6, 1.5, -4.5]); own &= bool(((V - mid) * N).sum(1).min() > 3) and np.ptp(N, 0).max() < 1e-6
ok(own, "all four sides look outwards, each with one direction")
# no kit puts anything on a road: a plan that reaches 5 m into one is cut, a canopy before it ends 1.5 m off the kerb
RO.WIDE[:] = [[shapely.box(0, 0, 60, 8)], shapely.STRtree([shapely.box(0, 0, 60, 8)])]; q = RO.clear(shapely.box(10, 3, 40, 30)); ok(q.distance(shapely.box(0, 0, 60, 8)) > 0.2 and q.area > 0.75 * 30 * 21, "a podium on the road is cut back"); ok(RO.clear(shapely.box(10, 9, 40, 30)).area == 630, "one beside it is left as it is")
ok(abs(RO.room([(20, 10.0), (25, 10.0)], (0, -1), 3.4) - 1.75) < 0.3 and RO.room([(20, 10.0)], (0, 1), 3.4) == 3.4, "a canopy ends before the road"); RO.WIDE[:] = []
print("%d failed" % len(bad)); sys.exit(bool(bad))
