"""What stops a car: trunks, posts, bins, rails, parapets and house walls near the drive, as numbers beside the packed world.

    python3 Runtime/worldgen/wg_solids.py miami          writes cache/worlds/miami/solids.p9s (about a minute; nothing is packed again)
    python3 Runtime/worldgen/wg_solids.py miami --check  says what the file holds, exit 1 when it does not belong to this city or something stands in a lane
build.sh runs it after wg_clear.py. The app reads the file once (Runtime/app/director/solid_tiles.gd), see Runtime/director/SOLIDS.md.
File: "P9S1", number of blocks, metres per block; per block x, z, first row, rows (int32); then 9 float32 a row:
kind (0 tree, 1 post, 2 rail, 3 wall, 4 house), foot x, y, z, direction x, z, length (0: round), half thickness, height. World metres, z south.
Not in it: what gives way (hedges, grass, flex posts, sandwich boards, litter), moving bridge leaves, parked cars (the cast adds them), anything farther than REACH from the drive.
"""
import collections
import glob
import json
import math
import os
import struct
import sys

import numpy as np
import shapely
from shapely.geometry import LineString, Point

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wg_common as C                                                      # noqa: E402
from wg_clear import Roads                                                 # noqa: E402

T, BLOCK, REACH = 256, 64, 160.0
# Trunk radius in metres at scale 1, bark included (plants.py, World/vegetation_plants.py). What is not named here gives way to a car.
TRUNK = {"liveoak": .33, "seagrape": .30, "locust": .155, "plane": .23, "zelkova": .19, "ginkgo": .175, "birch": .095, "lemon": .08, "olive": .19, "spruce": .19, "larch": .19, "cypress": .17, "stone_pine": .30,
         "cedar_lebanon": .46, "palm_coconut": .15, "palm_royal": .23, "palm_date": .24, "palm_sabal": .18, "rock": .45, "palm_fan": .18, "ficus": .33, "fir": .19, "pine": .30, "maple": .23, "cherry": .19, "cedar_sugi": .19}
SOFT = ("stud", "hump", "litter", "sandwich", "cone", "trash", "flexpost", "edge_post", "snow_pole", "barricade")      # a car pushes these aside; no wall because of a paper bag
WALLS = {"barrier", "concrete", "seawall"}


def out_file(slug):
    return os.path.join(C.ROOT, "cache", "worlds", slug, "solids.p9s")


def cut(x0, z0, x1, z1, step=8.0):
    """A long wall in pieces, so that one door in a lane does not cost the whole house and a piece sits in few cells of the hash."""
    L = math.hypot(x1 - x0, z1 - z0)
    n = max(1, math.ceil(L / step))
    for i in range(n):
        a, b = i / n, (i + 1) / n
        yield x0 + (x1 - x0) * a, z0 + (z1 - z0) * a, (x1 - x0) / max(L, 1e-9), (z1 - z0) / max(L, 1e-9), L / n


def trees(slug):
    for f in sorted(glob.glob(os.path.join(C.ROOT, "cache", "worlds", slug, "nature", "*_*.json"))):
        i, j = map(int, os.path.basename(f)[:-5].split("_"))
        for name, v in json.load(open(f))["plants"].items():
            r = TRUNK.get(name.split("|")[0])
            if r is None:
                continue
            a = np.array(v, float).reshape(-1, 7)
            for x, y, z, _, s in a[a[:, 4] > .15][:, :5]:
                yield [0, x + i * T, y, z + j * T, 1, 0, 0, r * s, 5.0 * s]


def furniture(slug, unknown):
    M = json.load(open(os.path.join(C.ROOT, "Runtime", "streets", "furniture.json")))
    for f in sorted(glob.glob(C.out(slug, "tiles", "tile_*_lod0.json"))):
        i, j = map(int, os.path.basename(f)[5:-10].split("_"))
        for k, rows in json.load(open(f)).items():
            if k == "plants" or any(s in k for s in SOFT):
                continue
            n = k[3:] if k.startswith("st_") else k
            m = M.get(n) or M.get(n.rsplit("_", 1)[0])
            if not m or not m["collision"]:
                unknown.add(k)
                continue
            kind = 3 if any(q in n for q in ("jersey", "parapet", "planter")) else 2 if any(q in n for q in ("wbeam", "guard_", "fence_", "balustrade")) else 1
            for r in rows:
                s, c, w = r[4], math.cos(r[3]), math.sin(r[3])
                for h in m["collision"]:
                    a = h["a"]
                    px, pz = a[0] * s, -a[1] * s                             # its own axes: z up, y north
                    x, z = r[0] + i * T + c * px + w * pz, r[2] + j * T + c * pz - w * px
                    if h["shape"] == "cyl":
                        if a[3] * s > .25:
                            yield [kind, x, r[1] + a[2] * s, z, 1, 0, 0, a[4] * s, a[3] * s]
                        continue
                    if a[5] * s < .25:
                        continue
                    lx, lz = a[3] * s, a[4] * s
                    d = (c, -w) if lx >= lz else (w, c)
                    t = min(lx, lz) / 2
                    L = max(max(lx, lz) - 2 * t, 0)
                    yield [kind, x - d[0] * L / 2, r[1] + (a[2] - a[5] / 2) * s, z - d[1] * L / 2, *d, L, t, a[5] * s]


def houses(slug):
    for b in json.load(open(C.out(slug, "buildings.json")))["buildings"]:
        p = b["footprint"]
        for (x0, n0), (x1, n1) in zip(p, p[1:] + p[:1]):
            if math.hypot(x1 - x0, n1 - n0) < .3:
                continue
            for x, z, dx, dz, L in cut(x0, -n0, x1, -n1):
                yield [4, x, b["base"], z, dx, dz, L, .1, min(4.0, b["top"] - b["base"])]


def barriers(slug, near):
    """Bottom edges of upright faces of parapets, barriers and sea walls; straight runs become one piece."""
    from wg_check import read
    for f in sorted(glob.glob(C.out(slug, "tiles", "tile_*_lod0.glb"))):
        i, j = map(int, os.path.basename(f)[5:-9].split("_"))
        if not near.intersects(shapely.box(i * T, -(j + 1) * T, (i + 1) * T, -j * T)):
            continue
        runs = collections.defaultdict(list)
        for (node, mat), (v, t, _, _) in read(f)[0].items():
            if mat not in WALLS or not len(t) or node.startswith(("houses", "bridge_leaf_")):
                continue
            q = v[t].astype(float) + [i * T, 0, j * T]
            n = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])
            q = q[(np.abs(n[:, 1]) < .5 * np.linalg.norm(n, axis=1)) & (np.linalg.norm(n, axis=1) > 1e-3)]
            if not len(q):
                continue
            q = np.take_along_axis(q, np.argsort(q[..., 1], 1)[..., None], 1)
            a, b, c = q[:, 0], q[:, 1], q[:, 2]
            L = np.hypot(b[:, 0] - a[:, 0], b[:, 2] - a[:, 2])
            k = (b[:, 1] - a[:, 1] < .5) & (c[:, 1] - b[:, 1] > .35) & (L > .05)      # .35: a kerb is lower
            for a, b, c in zip(a[k], b[k], c[k]):
                g = round(math.atan2(b[2] - a[2], b[0] - a[0]) * 90 / math.pi) % 90
                d = (math.cos(g * math.pi / 90), math.sin(g * math.pi / 90))
                u = sorted((d[0] * a[0] + d[1] * a[2], d[0] * b[0] + d[1] * b[2]))
                runs[g, round((d[0] * (a[2] + b[2]) - d[1] * (a[0] + b[0])) / 2 / .2), round(a[1] / 3)].append((u[0], u[1], a[1], c[1]))
        for (g, o, _), l in runs.items():
            d = (math.cos(g * math.pi / 90), math.sin(g * math.pi / 90))
            l.sort()
            at = 0
            while at < len(l):
                u0, u1, y, top = l[at]
                at += 1
                while at < len(l) and l[at][0] < u1 + .6:
                    u1, y, top = max(u1, l[at][1]), min(y, l[at][2]), max(top, l[at][3])
                    at += 1
                if u1 - u0 < .4:
                    continue
                p = lambda u: (d[0] * u - d[1] * o * .2, d[1] * u + d[0] * o * .2)      # noqa: E731
                for x, z, dx, dz, L in cut(*p(u0), *p(u1)):
                    yield [3, x, y, z, dx, dz, L, .1, min(top - y, 4.0)]


def outline(r):
    x, z, dx, dz, L, t = r[1], r[3], r[4], r[5], r[6], r[7]
    return (Point(x, -z) if L < .01 else LineString([(x, -z), (x + dx * L, -z - dz * L)])).buffer(t, 4)


def in_lane(R, rows):
    """True for what overlaps a lane or the Porsche's path at the height of a car."""
    g = np.array([outline(r) for r in rows], object)
    bad = np.zeros(len(rows), bool)
    y, top = rows[:, 2], rows[:, 2] + rows[:, 8]
    a, b = R.tree.query(g, predicate="intersects")
    # a lane piece of 10 m has one height; on a ramp of 9 % its ends lie 0.45 m off. Better one parapet too few than a wall across a lane
    hit = (y[a] < R.z[b] + 1.6) & (top[a] > R.z[b] + np.where(rows[a, 0] >= 3, -.2, .30))
    bad[a[hit]] = True
    return bad, (a[hit], b[hit])


def main():
    slug = sys.argv[1]
    R = Roads(slug)
    if "--check" in sys.argv:
        b = open(out_file(slug), "rb").read()
        n = struct.unpack("<i", b[4:8])[0]
        rows = np.frombuffer(b, "<f4", offset=12 + n * 16).reshape(-1, 9).astype(float)
        bad = in_lane(R, rows)[0]
        print("%d solids in %d blocks, %.1f MB, %d in a lane" % (len(rows), n, len(b) / 1e6, bad.sum()))
        sys.exit(bool(bad.sum()) or not len(rows))
    near = shapely.simplify(LineString(R.p[::10, :2]), 5).buffer(REACH)
    shapely.prepare(near)
    unknown, keep = set(), []
    for what, it in (("trees", trees(slug)), ("furniture", furniture(slug, unknown)), ("houses", houses(slug)), ("walls", barriers(slug, near))):
        a = np.array(list(it), float).reshape(-1, 9)
        a = a[shapely.intersects_xy(near, a[:, 1], -a[:, 3])] if len(a) else a
        bad, (i, j) = in_lane(R, a) if len(a) else (np.zeros(0, bool), ([], []))
        path = {round(R.kind[q], 2) for q in j if q < R.n}
        print("%-10s %6d kept, %4d left out: in a lane%s" % (what, (~bad).sum(), bad.sum(), " (on the drive at km %s)" % ", ".join("%.2f" % k for k in sorted(path)[:12]) if path else ""))
        keep.append(a[~bad])
    if unknown:
        print("furniture without a body:", ", ".join(sorted(unknown)))
    a = np.concatenate(keep)
    c = np.floor((a[:, [1, 3]] + a[:, [4, 5]] * a[:, 6:7] / 2) / BLOCK).astype(int)
    o = np.lexsort((c[:, 1], c[:, 0]))
    a, c = a[o], c[o]
    k, first, n = np.unique(c, axis=0, return_index=True, return_counts=True)
    b = b"P9S1" + struct.pack("<ii", len(k), BLOCK) + np.c_[k, first, n].astype("<i4").tobytes() + a.astype("<f4").tobytes()
    f = out_file(slug)
    open(f + ".new", "wb").write(b)
    os.replace(f + ".new", f)
    print("%d solids in %d blocks (most in one: %d), %.1f MB: %s" % (len(a), len(k), n.max(), len(b) / 1e6, os.path.relpath(f, C.ROOT)))


if __name__ == "__main__":
    main()
