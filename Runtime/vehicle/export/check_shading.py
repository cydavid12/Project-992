"""How far the reduced surface's shading normals are from the finished car's, in degrees: python3 check_shading.py DIR [LEVEL ...]"""
import json, os, sys
import numpy as np
from scipy.spatial import cKDTree
from mesh import klass


def spread(P, N, I, n, r):
    A = P[I]; w = np.linalg.norm(np.cross(A[:, 1] - A[:, 0], A[:, 2] - A[:, 0]), axis=1); k = r.choice(len(I), n, p=w / w.sum()); b = r.dirichlet((1, 1, 1), n)[..., None]; q = (N[k] * b).sum(1); return (A[k] * b).sum(1), q / np.maximum(np.linalg.norm(q, axis=1), 1e-9)[:, None]


def main(d, levels):
    Z = np.load(os.path.join(d, "raw.npz")); S = np.load(os.path.join(d, "seen.npz")); J = json.load(open(os.path.join(d, "raw.json"))); kl = np.array([klass(m) for m in J["materials"]])
    for c in ("paint", "carbon", "glass"):
        n = "P992_Body"; s = S[n] & (kl[Z[n + "|M"]] == c); r = np.random.default_rng(1); P0, N0 = spread(Z[n + "|V"], Z[n + "|N"][s], Z[n + "|T"][s], 800000, r); tree = cKDTree(P0)
        for l in levels:
            Q = np.load(os.path.join(d, f"L{l}.npz")); k = f"{n}|{c}|"; I = Q[k + "I"]; p, q = spread(Q[k + "P"], Q[k + "N"][I], I, 40000, r); _, i = tree.query(p, k=8, workers=4); a = np.degrees(np.arccos(np.clip((N0[i] * q[:, None]).sum(2).max(1), -1, 1)))
            print(f"SHADING L{l} {c}: {len(I)} triangles, median {np.median(a):.2f}, 95 % {np.percentile(a, 95):.2f}, 99 % {np.percentile(a, 99):.2f} degrees")


if __name__ == "__main__":
    main(sys.argv[1], [int(x) for x in sys.argv[2:]] or [0, 1, 2])
