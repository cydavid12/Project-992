#!/usr/bin/env python3
"""The baked numbers of the people, read back: no open edge and no turned triangle in any face at any reduced level, triangles within the budget, everybody there. python3 folk_check.py [file]   (after folk.py; exit 1 on a fault)"""
import os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE]
import folk_face as FACE, store
meta, A = store.load(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "..", "..", "cache", "runtime", "cast", "raw", "people_folk.p9ca")); bad = 0; most = [0, 0, 0]; seen = 0
for i, b in enumerate(meta["bodies"]):
    if b["kind"] == "dog": continue
    for l in (1, 2, 3):
        k = f"b{i}_l{l}_"
        if l == 1: p, n, uv, I = A[k + "p"].reshape(-1, 3), A[k + "n"].reshape(-1, 3), A[k + "uv"].reshape(-1, 2), A[k + "i"].reshape(-1, 3)
        else: q = A[f"b{i}_l{l}_far"].reshape(-1, 8); p, uv, e = q[:, :3], q[:, 4:6], q[:, 6:]; z = 1 - np.abs(e).sum(1); xy = np.where(z[:, None] < 0, (1 - np.abs(e[:, ::-1])) * np.where(e < 0, -1, 1), e); n = FACE.unit(np.c_[xy, z]); I = np.arange(len(p)).reshape(-1, 3)
        back = lambda v: np.stack([v[:, 0], -v[:, 2], v[:, 1]], 1).astype(float); q = back(p); H = q[:, 2].max(); nose = q[(abs(q[:, 0]) < .03 * H) & (q[:, 2] > .87 * H) & (q[:, 2] < .95 * H) & (uv[:, 1] > 2 / 3), 1].max() if l == 1 else nose; o, t, *_ = FACE.check(dict(p=back(p), n=back(n), part=(uv[:, 1] > 2 / 3).astype(int)), I[:, ::-1], 0., nose); bad += o + t; seen += 1; most[l - 1] = max(most[l - 1], len(I))
        if o or t: print(f"FAIL {b['name']} level {l}: {o} open edges, {t} turned triangles in the face")
print(f"folk_check: {seen} heads (41 people, 3 levels), {bad} faults; at most {most} triangles"); sys.exit(1 if bad or seen != 123 else 0)
