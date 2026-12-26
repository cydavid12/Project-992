"""Proves wg_check.py: plants one fault of every kind in a copy of a built tile and expects it to be reported. python3 Runtime/worldgen/test_check.py miami 11,-2 (one with a flyover, -15,1, for the low deck; one where the set path runs over a bridge, 6,1, for the drive)"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wg_check                                                            # noqa: E402
import wg_common as C                                                      # noqa: E402
import wg_drive                                                            # noqa: E402

slug, t = sys.argv[1], sys.argv[2]
i, j = map(int, t.split(","))
src = C.out(slug, "x")[:-1]
tmp = tempfile.mkdtemp()
name = f"tile_{i}_{j}_lod0"


def run():
    subprocess.run([sys.executable, os.path.join(C.HERE, "wg_check.py"), slug, f"--only={i},{j},{i},{j}"], env={**os.environ, "P992_WORLDGEN": tmp}, capture_output=True, text=True)
    global over
    r = json.load(open(os.path.join(tmp, slug, "validation.json")))
    over = r["decks over roads"]
    return r["counts"]


def fresh():
    shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(os.path.join(tmp, slug, "tiles"))
    for f in ("state.pkl", "tiles.json", "network.json"):
        os.symlink(os.path.join(src, f), os.path.join(tmp, slug, f))
    for lod in range(4):
        for e in ("glb", "json"):
            shutil.copy(os.path.join(src, "tiles", f"tile_{i}_{j}_lod{lod}.{e}"), os.path.join(tmp, slug, "tiles"))
    return os.path.join(tmp, slug, "tiles", name)


def meshes(p):
    M, _ = wg_check.read(p + ".glb")
    return {k: [a.copy() for a in v] for k, v in M.items()}


def save(p, M):
    out = {}
    for (node, mat), (v, f, n, uv) in M.items():
        g = lambda a: np.stack([a[:, 0], -a[:, 2], a[:, 1]], 1)
        out.setdefault(node, C.Mesh()).add(mat, g(v), f, n=g(n), uv=uv)
    C.write_glb(p + ".glb", out)


def drive_fault(kind, M):
    """Spoils a bridge under the set path; False when the path crosses none in this tile."""
    s, p, t = wg_drive.path(slug)
    v = p[:, 0] - i * 256, -p[:, 1] - j * 256
    q = np.nonzero((v[0] > 40) & (v[0] < 216) & (v[1] > 40) & (v[1] < 216))[0]
    k, w = ("bridges", "road_concrete"), ("bridges", "barrier")
    if k not in M or not len(q):
        return False
    mid = lambda m: M[m][0][M[m][1]].mean(1)
    d = lambda m, n: np.hypot(mid(m)[:, 0] - v[0][n], mid(m)[:, 2] - v[1][n]) + 9 * np.abs(mid(m)[:, 1] - p[n, 2])
    q = [n for n in q[::20] if d(k, n).min() < 4]
    if not q:
        return False
    n = q[len(q) // 2]
    at, h = np.array([v[0][n], p[n, 2], v[1][n]]), np.array([t[n, 0], 0, -t[n, 1]])
    if kind == "hole in the drive":
        M[k][1] = M[k][1][d(k, n) > 6]
    elif kind == "gap in a parapet":                             # four metres of the wall are missing
        c = mid(w) - at
        M[w][1] = M[w][1][~((np.abs(c @ h) < 3) & (np.abs(c[:, 1]) < 4) & (np.hypot(c[:, 0], c[:, 2]) < 25))]
    elif kind == "path off the surface":
        M[k][0][:, 1] -= .3
        M[w][0][:, 1] -= .3
    elif kind == "step in the drive":                            # ten centimetres, less than the limit for the height itself
        f = M[k][1]
        a = np.concatenate([M[k][0][f].reshape(-1, 3)])
        a[:, 1] -= np.repeat((mid(k) - at) @ h > 0, 3) * .1
        M[k] = [a, np.arange(len(a)).reshape(-1, 3), M[k][2][f].reshape(-1, 3), M[k][3][f].reshape(-1, 2)]
    elif kind == "wall in the road":                             # a parapet one metre beside the middle of the path: the wheel meets it
        r = np.array([-h[2], 0, h[0]])
        c = np.array([at + r + h * b * 3 + [0, y, 0] for b, y in ((-1, 0), (1, 0), (1, .8), (-1, .8))], np.float32)
        a = M[w]
        M[w] = [np.r_[a[0], c], np.r_[a[1], len(a[0]) + np.array([[0, 1, 2], [0, 2, 3]])], np.r_[a[2], np.tile(np.float32(r), (4, 1))], np.r_[a[3], np.zeros((4, 2), np.float32)]]
    else:                                                        # a wall, or a patch of paving, across the lane
        r = np.array([-h[2], 0, h[0]])
        up, m = (.8, w) if kind.startswith("wall") else (.02, ("bridges", "pavement"))
        c = np.array([at + r * a * 2 + h * b * .6 + [0, up, 0] for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))], np.float32)
        a = M.get(m, [np.zeros((0, 3), np.float32), np.zeros((0, 3), int), np.zeros((0, 3), np.float32), np.zeros((0, 2), np.float32)])
        M[m] = [np.r_[a[0], c], np.r_[a[1], len(a[0]) + np.array([[0, 2, 1], [0, 3, 2]])], np.r_[a[2], np.tile(np.float32([0, 1, 0]), (4, 1))], np.r_[a[3], np.zeros((4, 2), np.float32)]]
    return True


base = run() if fresh() else {}
print("clean tile:", base)
ok = True
for kind in ("hole or double ground", "inside out", "ground off the surface", "object on the road", "object in a house", "low deck", "hole in the drive", "gap in a parapet", "path off the surface", "step in the drive", "wall across the drive", "wall in the road", "drive on no road"):
    p = fresh()
    try:
        if kind.startswith("object"):
            import wg_state
            G, K = wg_state.load(slug)
            I = json.load(open(p + ".json"))
            if "road" in kind:
                l = next(l for l in G.links if l.name and i * 256 + 40 < l.at(l.length / 2)[0] < i * 256 + 200 and -(j + 1) * 256 + 40 < l.at(l.length / 2)[1] < -j * 256 - 40)
                q = l.at(l.length / 2)
            else:
                q = next(h for h in K.houses if h.area > 200 and i * 256 + 40 < h.c[0] < i * 256 + 200 and -(j + 1) * 256 + 40 < h.c[1] < -j * 256 - 40).poly.representative_point().coords[0]
            I["st_bench_0"][0][0], I["st_bench_0"][0][2] = q[0] - i * 256, -q[1] - j * 256
            json.dump(I, open(p + ".json", "w"))
        else:
            M = meshes(p)
            drive = "drive" in kind or "path" in kind or "parapet" in kind or "wall" in kind
            if drive:
                if not drive_fault(kind, M):
                    print("not tested:", kind, "(the set path runs over no bridge in this tile)")
                    continue
            if kind == "low deck" and not (over and ("bridges", "concrete") in M):
                print("not tested: low deck (no deck over a road in this tile; use one with a flyover)")
                continue
            if drive:
                pass
            elif kind == "low deck":                                 # the deck sinks two and a half metres
                M[("bridges", "concrete")][0][:, 1] -= 2.5
            elif kind.startswith("hole"):
                k = ("ground", "asphalt")
                M[k][1] = M[k][1][:-60]
            elif kind == "inside out":
                k = max((q for q in M if q[0].startswith("houses") and q[1] == "wall" and not q[0].endswith(C.EXTRA)), key=lambda q: len(M[q][1]))
                M[k][1][:900] = M[k][1][:900, ::-1]
            else:
                k = ("ground", "asphalt")
                M[k][0][:, 1] -= .3
            save(p, M)
    except (KeyError, StopIteration):
        print("not tested:", kind, "(nothing of that kind in this tile)")
        continue
    c = run()
    hit = c.get(kind, 0) > base.get(kind, 0)
    ok &= hit
    print("found " if hit else "MISSED", kind, c)
shutil.rmtree(tmp)
sys.exit(not ok)
