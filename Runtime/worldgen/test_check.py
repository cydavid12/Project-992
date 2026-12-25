"""Proves wg_check.py: plants one fault of every kind in a copy of a built tile and expects it to be reported. python3 Runtime/worldgen/test_check.py miami 11,-2 (one with a flyover, -15,1, for the low deck)"""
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

slug, t = sys.argv[1], sys.argv[2]
i, j = map(int, t.split(","))
src = C.out(slug, "x")[:-1]
tmp = tempfile.mkdtemp()
name = f"tile_{i}_{j}_lod0"


def run():
    subprocess.run([sys.executable, os.path.join(C.HERE, "wg_check.py"), slug, f"--only={i},{j},{i},{j}"], env={**os.environ, "P992_WORLDGEN": tmp}, capture_output=True, text=True)
    return json.load(open(os.path.join(tmp, slug, "validation.json")))["counts"]


def fresh():
    shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(os.path.join(tmp, slug, "tiles"))
    for f in ("state.pkl", "tiles.json"):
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


base = run() if fresh() else {}
print("clean tile:", base)
ok = True
for kind in ("hole or double ground", "inside out", "ground off the surface", "object on the road", "object in a house", "low deck"):
    p = fresh()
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
        if kind == "low deck" and ("bridges", "concrete") not in M:
            print("not tested: low deck (no deck over a road in this tile; use one with a flyover)")
            continue
        if kind == "low deck":                                   # the deck sinks two and a half metres
            M[("bridges", "concrete")][0][:, 1] -= 2.5
        elif kind.startswith("hole"):
            k = ("ground", "asphalt")
            M[k][1] = M[k][1][:-60]
        elif kind == "inside out":
            k = ("houses", "wall")
            M[k][1][:900] = M[k][1][:900, ::-1]
        else:
            k = ("ground", "asphalt")
            M[k][0][:, 1] -= .3
        save(p, M)
    c = run()
    hit = c.get(kind, 0) > base.get(kind, 0)
    ok &= hit
    print("found " if hit else "MISSED", kind, c)
shutil.rmtree(tmp)
sys.exit(not ok)
