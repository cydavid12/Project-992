"""Which triangles are inside out? python3 turn.py DIR -> turned in DIR/raw.npz itself, list in DIR/turned.json.
Blender draws both sides, so a part with its faces turned inward looks right there; a real-time renderer draws outsides only and shows the far wall of such a part, or a hole.
Every connected piece votes: rays leave both sides of its triangles, and light must get away from the outer one. Safe to run again: a turned part is then the right way round."""
import json, os, sys, time
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from cull import G, init


def side(a):
    P, N, seed = a; r = np.random.default_rng(seed); out = np.zeros(len(P))
    for _ in range(12):
        d = r.normal(size=P.shape); d /= np.linalg.norm(d, axis=1)[:, None]; d *= np.sign((d * N).sum(1))[:, None]; out += G["s"].run((P + N * 2e-4).astype(np.float32), d.astype(np.float32), query="OCCLUDED") < 0
    return out / 12


def main(d):
    t0 = time.time(); f = os.path.join(d, "raw.npz"); Z = dict(np.load(f)); J = json.load(open(os.path.join(d, "raw.json"))); names = [o["name"] for o in J["objects"]]; nodes = sorted({k.split("|")[0] for k in Z}); W = {n: np.array(J["rig"][n]["world"]) for n in nodes}
    tri = {n: Z[n + "|V"][Z[n + "|T"]] @ W[n][:3, :3].T + W[n][:3, 3] for n in nodes}; told = {}
    with ProcessPoolExecutor(4, initializer=init, initargs=(np.concatenate(list(tri.values())).astype(np.float32),)) as ex:
        for n in nodes:
            A, V, T, O = tri[n], Z[n + "|V"], Z[n + "|T"], Z[n + "|O"]; g = np.cross(A[:, 1] - A[:, 0], A[:, 2] - A[:, 0]); L = np.linalg.norm(g, axis=1); g /= np.maximum(L, 1e-20)[:, None]
            _, w = np.unique(np.concatenate([np.rint(V[T.ravel()] * 2e5), np.repeat(O, 3)[:, None]], 1).astype(np.int64), axis=0, return_inverse=True); w = w.reshape(-1, 3)      # joined through equal places within one object
            _, c = connected_components(coo_matrix((np.ones(len(w) * 2), (np.r_[w[:, 0], w[:, 1]], np.r_[w[:, 1], w[:, 2]])), shape=(w.max() + 1,) * 2), False); c = c[w[:, 0]]
            P = A.mean(1); s = np.array_split(np.arange(len(A)), max(1, len(A) // 40000)); fro = np.concatenate(list(ex.map(side, [(P[i], g[i], 1) for i in s]))); back = np.concatenate(list(ex.map(side, [(P[i], -g[i], 2) for i in s])))
            a, b = np.bincount(c, fro * L), np.bincount(c, back * L); bad = ((b > a * 1.6) & (b > .01 * np.bincount(c, L)))[c]
            if bad.any():
                Z[n + "|T"] = np.where(bad[:, None], T[:, ::-1], T); N = Z[n + "|N"].copy(); N[bad] = -N[bad][:, ::-1]; Z[n + "|N"] = N
                for o in np.unique(O[bad]):
                    told[names[o]] = [int((bad & (O == o)).sum()), int((O == o).sum())]
    if told:
        np.savez(f + ".tmp.npz", **Z); os.replace(f + ".tmp.npz", f)
    json.dump(told, open(os.path.join(d, "turned.json"), "w"), indent=0); print("TURN", told, round(time.time() - t0, 1), "s")


if __name__ == "__main__":
    main(sys.argv[1])
