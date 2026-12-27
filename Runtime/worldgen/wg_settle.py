"""Everything that stands on the ground stands on the ground that was BUILT: posts, furniture, trees and shrubs are set to the height of the drawn surface below them. wg_clear.py runs this last, before the pack.

    python3 Runtime/worldgen/wg_settle.py miami            Runtime/worldgen/wg_rays.py miami --stand measures the result
Places are planned on the smooth terrain; kerbs, raised beds, ramps and lowered ground under decks come later, and things stood up to 40 cm over them. More than REACH away is another storey (a lamp on a wall, a deck above): left alone.
"""
import glob
import json
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wg_common as C                                                      # noqa: E402

T, REACH, TOL = 256, .8, .025
SINK = {"plants": -.03}                                                    # roots and planting beds start a little below the surface
FLOAT = ("stud", "leaf_litter", "hump", "stone_ledge", "wbeam", "lamp_cobra")      # lie on the road by a millimetre of their own, or hang on barriers


def surface(slug, i, j):
    """Upward faces of ground and decks of one tile at level 0: function (x, y, z in the tile) -> height of the highest one up to REACH above and below, or nan."""
    from wg_check import read
    f = C.out(slug, "tiles", "tile_%d_%d_lod0.glb" % (i, j))
    if not os.path.exists(f):
        return None
    V = [v[t] for (n, m), (v, t, *_) in read(f)[0].items() if n in ("ground", "bridges") and m not in ("paint", "grime", "rail_glass") or (n, m) == ("houses_own", "dd_skin")]      # the last: stone beds of the Design District, their palms and hedges stand in them
    if not V:
        return None
    V = np.concatenate(V).astype(float)
    n = np.cross(V[:, 1] - V[:, 0], V[:, 2] - V[:, 0])
    V = V[n[:, 1] > .5 * np.linalg.norm(n, axis=1) + 1e-9]
    a, b, c = V[:, 0], V[:, 1], V[:, 2]
    lo, hi = V[..., [0, 2]].min(1), V[..., [0, 2]].max(1)
    G = 4.0
    cell = {}
    for k in np.nonzero((hi - lo).max(1) < 40)[0]:
        for x in range(int(lo[k, 0] // G), int(hi[k, 0] // G) + 1):
            for z in range(int(lo[k, 1] // G), int(hi[k, 1] // G) + 1):
                cell.setdefault((x, z), []).append(k)
    big = np.nonzero((hi - lo).max(1) >= 40)[0].tolist()
    d = (b[:, 0] - a[:, 0]) * (c[:, 2] - a[:, 2]) - (c[:, 0] - a[:, 0]) * (b[:, 2] - a[:, 2])

    def at(x, y, z):
        k = np.array(cell.get((int(x // G), int(z // G)), []) + big, int)
        if not len(k):
            return math.nan
        u = ((x - a[k, 0]) * (c[k, 2] - a[k, 2]) - (c[k, 0] - a[k, 0]) * (z - a[k, 2])) / d[k]
        w = ((b[k, 0] - a[k, 0]) * (z - a[k, 2]) - (x - a[k, 0]) * (b[k, 2] - a[k, 2])) / d[k]
        o = (u > -1e-4) & (w > -1e-4) & (u + w < 1 + 1e-4)
        h = a[k, 1] + u * (b[k, 1] - a[k, 1]) + w * (c[k, 1] - a[k, 1])
        h = h[o & (np.abs(h - y) < REACH)]
        return float(h.max()) if len(h) else math.nan
    return at


def settle(slug):
    n, moved, most = 0, 0, 0.0
    world = os.path.join(C.ROOT, "cache", "worlds", slug, "nature")
    for f0 in sorted(glob.glob(C.out(slug, "tiles", "tile_*_lod0.glb"))):
        i, j = map(int, os.path.basename(f0).split("_")[1:3])
        at = surface(slug, i, j)
        if at is None:
            continue
        done = {}
        for f, plants in [(C.out(slug, "tiles", "tile_%d_%d_lod%d.json" % (i, j, l)), 0) for l in range(4)] + [(os.path.join(world, "%d_%d.json" % (i, j)), 1)]:
            if not os.path.exists(f):
                continue
            J = json.load(open(f))
            change = False
            rows = [(k, q, 0) for k, v in J.items() if k.startswith("st_") and not k[3:].startswith(FLOAT) for q in v] if not plants else [(k, v, s) for k, v in J["plants"].items() for s in range(0, len(v), 7)]
            for k, q, s in rows:
                x, y, z = q[s:s + 3]
                h = done.get((k, x, z, y))
                if h is None:
                    h = done[k, x, z, y] = at(x, y, z)
                if h != h:
                    continue
                h += SINK["plants"] if plants and not k.startswith("tree_pit") else 0
                if not f.endswith("_lod1.json") and not f.endswith("_lod2.json") and not f.endswith("_lod3.json"):
                    n += 1
                if abs(h - y) > TOL:
                    if f.endswith("_lod0.json") or plants:
                        moved += 1
                        most = max(most, abs(h - y))
                    q[s + 1] = round(h, 3)
                    change = True
            if change:
                json.dump(J, open(f + ".part", "w"))
                os.replace(f + ".part", f)
    print("set down on the built ground: %d of %d things moved, by %.2f m at most" % (moved, n, most))


if __name__ == "__main__":
    settle(sys.argv[1])
