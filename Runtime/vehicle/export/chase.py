"""Which triangles can the chase camera ever see? python3 chase.py DIR -> DIR/chase.npz (<node>: bool per triangle). Used for level 1 only: the shadow comes from level 2, which stays whole.
The camera hangs 6.6 m behind the car, 1.75 m up, and swings out in bends. Rays go from each triangle to many places in a box round it that is far wider than that swing
(about 30 degrees to either side, 0.9 to 3.2 m up). Glass lets them through; wheels are tried in eight positions and hide nothing else."""
import json, os, sys, time
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from cull import G, init
from mesh import klass
WB = 2.457
LO, HI = np.array([-3.4, WB / 2 - 9.0, .9]), np.array([3.4, WB / 2 - 5.2, 3.2])       # right, forward, up; origin on the road under the rear axle
STEPS = (6, 24, 60)


def cast(a):
    A, k, seed = a; r = np.random.default_rng(seed); n = np.cross(A[:, 1] - A[:, 0], A[:, 2] - A[:, 0]); n /= np.maximum(np.linalg.norm(n, axis=1), 1e-20)[:, None]; out = np.zeros(len(A), bool)
    for _ in range(k):
        i = np.nonzero(~out)[0]
        if not len(i):
            break
        w = r.dirichlet((1, 1, 1), len(i)); P = (A[i] * w[..., None]).sum(1); D = r.uniform(LO, HI, (len(i), 3)) - P; L = np.linalg.norm(D, axis=1); D /= L[:, None]; f = (D * n[i]).sum(1) > -.08
        i, P, D, L = i[f], P[f], D[f], L[f]
        if len(i):
            out[i[G["s"].run((P + D * 3e-4).astype(np.float32), D.astype(np.float32), dists=L.astype(np.float32), query="OCCLUDED") < 0]] = True
    return out


def look(tri, block, seed):
    out = np.zeros(len(tri), bool)
    with ProcessPoolExecutor(4, initializer=init, initargs=(block.astype(np.float32),)) as ex:
        for s, k in enumerate(STEPS):
            i = np.nonzero(~out)[0]; c = np.array_split(i, max(1, min(64, len(i) // 5000))); out[i] = np.concatenate(list(ex.map(cast, [(tri[j], k, seed + 1000 * s + n) for n, j in enumerate(c)])))
    return out


def main(d):
    t0 = time.time(); Z = np.load(os.path.join(d, "raw.npz")); J = json.load(open(os.path.join(d, "raw.json"))); S = np.load(os.path.join(d, "seen.npz")); clear = np.array([klass(m) in ("glass", "lamp") for m in J["materials"]])
    nodes = sorted({k.split("|")[0] for k in Z.files}); W = {n: np.array(J["rig"][n]["world"]) for n in nodes}; local = {n: Z[n + "|V"][Z[n + "|T"]] for n in nodes}; put = lambda P, M: P @ M[:3, :3].T + M[:3, 3]
    fixed = [n for n in nodes if "Spin_" not in n]; A = np.concatenate([put(local[n], W[n]) for n in fixed]); M = np.concatenate([Z[n + "|M"] for n in fixed]); solid = A[~clear[M]]; s = look(A, solid, 1); at = 0; out = {}
    for n in fixed:
        out[n] = s[at:at + len(local[n])]; at += len(local[n])
    for n in [n for n in nodes if "Spin_" in n]:                 # a left wheel is the right one turned half round, so the right one must do for both
        v = np.zeros(len(local[n]), bool)
        if n.endswith("R"):
            for m, side in ((n, 1), (n[:-1] + "L", -1)):
                for k in range(4):
                    a = 2 * np.pi * (k + .5 * (side < 0)) / 4; R = np.array([[1, 0, 0], [0, np.cos(a), -np.sin(a)], [0, np.sin(a), np.cos(a)]]); A = put((local[n] * [side, side, 1]) @ R.T, W[m]); v |= look(A, np.concatenate([A, solid]), 50 + k)
        else:
            v[:] = True
        out[n] = v
    for n in nodes:                                              # one ring of neighbours more, and never what no light reaches
        T = Z[n + "|T"]
        for _ in range(2):
            hit = np.zeros(len(Z[n + "|V"]), bool); hit[T[out[n]].ravel()] = True; out[n] = hit[T].any(1)
        out[n] &= S[n]; print("CHASE", n, int(S[n].sum()), "->", int(out[n].sum()))
    np.savez_compressed(os.path.join(d, "chase.npz"), **out); print("CHASE done", round(time.time() - t0, 1), "s")


if __name__ == "__main__":
    main(sys.argv[1])
