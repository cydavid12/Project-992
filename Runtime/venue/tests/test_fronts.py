#!/usr/bin/env python3
"""Shop fronts (fronts.py) in the made-up street of strip.py: names, neighbours, hours, sheets, triangles. No built city needed. python3 Runtime/venue/tests/test_fronts.py"""
import os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.join(HERE, "..")]
import strip                                                                                                              # noqa: E402
import fronts as F                                                                                                        # noqa: E402
from front_data import T, TRADES                                                                                          # noqa: E402

bad = 0


def ok(c, t):
    global bad; bad += not c; print("ok  " if c else "FAIL", t)


m, ts, tris, L = strip.street(0); m1, ts1, tris1, _ = strip.street(1)
ok(len(ts) > 30 and ts == ts1, "%d tenants, the same people at both levels" % len(ts))
walls = {}
for name, trade, h, a in ts: walls.setdefault((h, tuple(a)), []).append((name, trade))
ok(all(x[0] != y[0] and (x[1] != y[1] or x[1] == "empty") for w in walls.values() for x, y in zip(w, w[1:])), "no two neighbours with one name or one trade")
xs = {}
for name, _, _, a in ts: xs.setdefault(name, []).append(a[0] + 1000 * (a[1] > 0))
near = min([abs(p - q) for v in xs.values() for i, p in enumerate(v) for q in v[:i]] or [999]); ok(near > 40, "a name comes back after %d m at the earliest" % near)
class W:                                                                                                                  # noqa: E701
    L = 200.0
    def p(self, u, v, w): return np.array([u, w, v])
many = [e for k in range(20) for e in F.tenants(5, k, None, W(), 40, 3.4, 1.4)]
for q, least in (("sign", 4), ("awning", 5), ("kind", 4), ("clad", 6)): v = {getattr(e, q) for e in many}; ok(len(v) >= least, "%s: %s" % (q, ", ".join(sorted(v))))
ok(all(0 <= e.hours < 2 ** 24 and (e.hours in (0, 240) or 0 < e.hours // 1000 < e.hours % 1000 < 300) for e in many), "every shop has possible hours")
shut = np.mean([not (e.hours // 1000 <= 230 < e.hours % 1000) for e in many if e.hours not in (0, 240)]); ok(.4 < shut < .9, "at 23 h %d of 100 are closed" % (shut * 100))
ok(all(TRADES[t[2]] and all(r in F.ROOMS for r in TRADES[t[2]]["rooms"]) and all(s in F.SHOWS for s in TRADES[t[2]]["shows"]) for t in T), "every trade has its room and its window")
from PIL import Image                                                                                                     # noqa: E402
src = os.path.join(HERE, "..", "..", "..", "Handoff", "renders", "shops", "atlas")
for f, size, n in (("rooms", (4096, 2048), (4, 4)), ("shows", (4096, 2304), (4, 3)), ("signs", (4096, 3072), (4, 4))):
    im = Image.open(os.path.join(src, f + ".webp")); a = np.asarray(im.convert("RGB")).astype(float); cells = [c.std() for r in np.array_split(a, n[1]) for c in np.array_split(r, n[0], 1)]; ok(im.size == size and min(cells) > 8, "%s: %s, every field has a picture" % (f, im.size))
ok(tris[1] / (2 * L) < 90 and tris1[1] / (2 * L) < 8, "triangles a metre of front: near %d, far %.1f" % (tris[1] / (2 * L), tris1[1] / (2 * L)))
ok(all(np.isfinite(np.concatenate([p[0].reshape(-1, 3) for p in v])).all() for v in m.parts.values()), "no broken corner")
sys.exit(bool(bad))
