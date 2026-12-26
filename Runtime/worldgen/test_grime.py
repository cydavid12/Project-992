"""Decals of wg_grime.py on the invented street of bench/grime_bench.py; needs no built city and no renderer.   python3 Runtime/worldgen/test_grime.py"""
import os
import re
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "bench")]
import grime_bench as B                                                    # noqa: E402
import wg_common as C                                                      # noqa: E402
import wg_grime as GR                                                      # noqa: E402


def quads(m):
    return np.concatenate([p[0].reshape(-1, 4, 3) for p in m.parts["grime"]]) if "grime" in m.parts else np.zeros((0, 4, 3))


def main():
    ok_default = not GR.ON                                                 # off unless asked for
    GR.ON = True
    K, bad = B.city(), [] if ok_default else ["decals are on by default"]
    ok = lambda t, w: bad.append(w) if not t else None
    n = {}
    for h in K.houses:
        m = K.build(h, 0)
        GR.ON = False
        bare = K.build(h, 0)
        GR.ON = True
        ok("grime" not in bare.parts, "switch off leaves decals")
        ok(all(k in m.parts and len(l) == len(m.parts[k]) and all(np.array_equal(a[0], b[0]) for a, b in zip(l, m.parts[k])) for k, l in bare.parts.items()), h.id + ": the house changed")
        ok("grime" not in K.build(h, 1).parts, "decals beyond level 0")
        q = quads(m)
        n[h.id] = len(q) / max(h.poly.length, 1)
        ok(len(q) < 220, h.id + ": too many decals")
        ok(q[..., 2].max(initial=0) <= h.roof_z + h.par + .01 and q[..., 2].min(initial=9) > -.5, h.id + ": above the parapet or in the ground")
        nr = np.cross(q[:, 1] - q[:, 0], q[:, 3] - q[:, 0])
        ok(np.linalg.norm(nr, axis=1).min(initial=9) > 1e-3, h.id + ": empty decal")
        for w in K.walls(h):                                           # none may hang in front of a pane
            for f, a, b, k, cw, hw, *_ in K.grid(h, w):
                c = w.off + cw * (np.arange(k) + .5)
                for s in q:
                    u, v, d = (s[:, :2] - w.a) @ w.t, s[:, 2] - h.base, (s[:, :2] - w.a) @ w.n
                    if np.abs(d - GR.OUT).max() < .002 and -.01 < u.min() and u.max() < w.L + .01:
                        hit = (np.minimum(u.max(), c + hw) - np.maximum(u.min(), c - hw) > .02) & (min(v.max(), b) - max(v.min(), a) > .02)
                        ok(not hit.any(), "%s: a decal covers a window" % h.id)
        ok(all(np.array_equal(a, b) for a, b in zip(q, quads(K.build(h, 0)))), h.id + ": not the same on a second build")
    ok(sum(v > 0 for v in n.values()) >= 9 and max(n.values()) > 2.5 * min(n.values()), "all houses equally dirty: %s" % n)
    m = C.Mesh()
    B.street(m, C.rng("bench", "edges"))
    q = quads(m)
    ok(len(q) > 40, "kerbs and barriers stayed clean")
    x = np.sort(q[(q[..., 2].max(1) < .2) & (q[..., 1].mean(1) < 0)][..., 0].mean(1))
    g = np.diff(x)
    ok(g.std() > .6 * g.mean(), "marks on the kerb are evenly spaced")
    src = open(os.path.join(HERE, "godot/shaders/wallfn.inc")).read()       # the same houses count as freshly painted in the shader and here
    ok(re.search(r"step\(hash\(vec2\(wall_house\(\), 2\.2\)\), 0\.18\)", src), "wall_fresh() changed: change fresh() too")
    s = np.mean([GR.fresh(i / 4001) for i in range(4001)])
    ok(.08 < s < .30, "share of fresh houses %.2f" % s)
    u = np.concatenate([GR.uv(c, flip=f) for c in GR.CELL for f in (0, 1)])
    ok(u.min() > 0 and u.max() < 1, "atlas cells out of range")
    print("\n".join(sorted(set(bad))) or "ok: %d houses, %.2f to %.2f decals per metre of wall, %d on kerb and barrier" % (len(n), min(n.values()), max(n.values()), len(q)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
