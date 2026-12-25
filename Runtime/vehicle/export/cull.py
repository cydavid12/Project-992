"""Which triangles can be seen from outside at all? python3 cull.py DIR -> DIR/seen.npz (<node>: bool per triangle)
Rays leave each triangle on both sides in random directions; one that gets away means visible. Glass does not stop them. Wheels turn, so only their own parts hide them.
A triangle that shares a point with a visible one stays too. Random numbers are fixed: same car, same result."""
import json, os, sys, time
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from mesh import klass
STEPS = (6, 10, 32)                      # rays per side; only triangles not yet seen go on to the next step
G = {}


def init(P):
    from embreex import rtcore_scene as rs, rtcore as r
    from embreex.mesh_construction import TriangleMesh
    G["dev"] = r.EmbreeDevice(); G["s"] = rs.EmbreeScene(G["dev"]); G["m"] = TriangleMesh(G["s"], P)


def cast(a):
    P, N, k, seed = a; r = np.random.default_rng(seed); out = np.zeros(len(P), bool)
    for _ in range(k):
        d = r.normal(size=P.shape); d /= np.linalg.norm(d, axis=1)[:, None]; s = np.sign((d * N).sum(1))[:, None]
        o = P + N * s * 2e-4; left = np.nonzero(~out)[0]
        if not len(left):
            break
        out[left[G["s"].run(o[left].astype(np.float32), d[left].astype(np.float32), query="OCCLUDED") < 0]] = True
    return out


def seen(tri, block):
    P = tri.mean(1); N = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]); N /= np.maximum(np.linalg.norm(N, axis=1), 1e-20)[:, None]
    out = np.zeros(len(P), bool)
    with ProcessPoolExecutor(4, initializer=init, initargs=(block.astype(np.float32),)) as ex:
        for step, k in enumerate(STEPS):
            i = np.nonzero(~out)[0]; c = np.array_split(i, max(1, min(64, len(i) // 5000)))
            out[i] = np.concatenate(list(ex.map(cast, [(P[j], N[j], k * 2, 1000 * step + n) for n, j in enumerate(c)])))
    return out


def main(d):
    t0 = time.time(); Z = np.load(os.path.join(d, "raw.npz")); J = json.load(open(os.path.join(d, "raw.json")))
    clear = np.array([klass(m) in ("glass", "lamp") for m in J["materials"]]); nodes = sorted({k.split("|")[0] for k in Z.files})
    def world(n):
        W = np.array(J["rig"][n]["world"]); return Z[n + "|V"][Z[n + "|T"]] @ W[:3, :3].T + W[:3, 3]
    tri = {n: world(n) for n in nodes}; fixed = [n for n in nodes if "Spin_" not in n]; out = {}
    for group in [fixed] + [[n] for n in nodes if "Spin_" in n]:
        A = np.concatenate([tri[n] for n in group]); M = np.concatenate([Z[n + "|M"] for n in group]); s = seen(A, A[~clear[M]]); at = 0
        for n in group:
            T = Z[n + "|T"]; v = s[at:at + len(T)]; at += len(T); hit = np.zeros(len(Z[n + "|V"]), bool); hit[T[v].ravel()] = True
            out[n] = v | hit[T].any(1); print("CULL", n, len(T), "->", int(out[n].sum()))
    np.savez_compressed(os.path.join(d, "seen.npz"), **out); print("CULL done", round(time.time() - t0, 1), "s")


if __name__ == "__main__":
    main(sys.argv[1])
