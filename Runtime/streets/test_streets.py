"""python3 test_streets.py: geometry and placement checks on the Miami bench. Exit code 1 on failure."""
import sys, json, os, numpy as np
from collections import Counter
from scipy.spatial import cKDTree
import streetmesh as SM, demo_miami as D
from placement import INFO
cap = {}; g0 = SM.glb; D.glb = lambda p, prims, *a: (cap.update(prims), g0(p, prims)); A = D.build(); bad = 0
def check(name, ok, info=""): global bad; print("ok  " if ok else "FAIL", name, info); bad += not ok
def cracks(V, T, lo=1e-4, hi=.03):
    """Open-edge vertices that have another open vertex very near but not equal: a visible pinhole."""
    k = np.round(V[:, :3].astype(float), 4); u, ix = np.unique(k, axis=0, return_inverse=True); t = ix.ravel()[T]; E = np.sort(np.vstack([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]]), 1); e, c = np.unique(E, axis=0, return_counts=True); o = np.unique(e[c == 1]); tr = cKDTree(u[o]); return u[o][[i for i, j in tr.query_pairs(hi) if np.linalg.norm(u[o[i]] - u[o[j]]) > lo]]
V, T = cap["road"]; q = cracks(V, T); check("road has no pinholes", len(q) == 0, (len(q), q[:3].tolist()))
V, T = cap["pave"]; keep = V[T[:, 0], 5] > -2; plate = (V[T[:, 0], 10] * 255).round() == 3; q = cracks(V, T[~plate]); check("kerb and pavement have no pinholes", len(q) == 0, (len(q), q[:3].tolist()))
N = np.cross(V[T[:, 1], :3] - V[T[:, 0], :3], V[T[:, 2], :3] - V[T[:, 0], :3]); check("no pavement face looks down", (N[:, 2] < -1e-5).sum() == 0)
P = json.load(open(os.path.join(D.OUT, "miami_place.json")))["items"]; tree = None
allv = np.vstack([cap["pave"][0][:, :3], cap["road"][0][:, :3]]); allt = np.vstack([cap["pave"][1], cap["road"][1] + len(cap["pave"][0])]); a, b, c = (allv[allt[:, i]].astype(float) for i in range(3)); flat = (np.cross(b - a, c - a)[:, 2] > 1e-5); a, b, c = a[flat], b[flat], c[flat]
def ground(x, y):
    d = (b[:, 1] - c[:, 1]) * (a[:, 0] - c[:, 0]) + (c[:, 0] - b[:, 0]) * (a[:, 1] - c[:, 1]); u = ((b[:, 1] - c[:, 1]) * (x - c[:, 0]) + (c[:, 0] - b[:, 0]) * (y - c[:, 1])) / d; v = ((c[:, 1] - a[:, 1]) * (x - c[:, 0]) + (a[:, 0] - c[:, 0]) * (y - c[:, 1])) / d; k = (u >= -1e-6) & (v >= -1e-6) & (u + v <= 1 + 1e-6); return (u * a[:, 2] + v * b[:, 2] + (1 - u - v) * c[:, 2])[k].max() if k.any() else np.nan
fl = [(n, round(float(r[1] - ground(r[0], -r[2])), 3)) for n, R in P.items() for r in R if not abs(r[1] - ground(r[0], -r[2])) < .02]; check("every item stands on the ground (2 cm)", not fl, fl[:5])
F = []   # footprints: centre, radius near the ground
for n, R in P.items():
    if n.startswith("stud"): continue
    m = INFO[n]
    for s in m["collision"][:3]:
        v = s["a"]
        for r in R:
            t = np.radians(r[3]); x, y = v[0], v[1]; F.append((r[0] + x * np.cos(t) - y * np.sin(t), -r[2] + x * np.sin(t) + y * np.cos(t), min(v[3:5]) / 2 if s["shape"] == "box" else v[4], n, id(r)))
X = np.array([f[:2] for f in F]); hit = [(F[i][3], F[j][3]) for i, j in cKDTree(X).query_pairs(1.5) if F[i][4] != F[j][4] and np.hypot(*(X[i] - X[j])) < F[i][2] + F[j][2]]; check("no two items overlap", not hit, hit[:4])
road = [f[3] for f in F if any(abs((l.at(np.array([s]))[1][0] @ (np.array(f[:2]) - l.at(np.array([s]))[0][0, :2]))) < 1. and l.edge("left") + .02 < (np.array(f[:2]) - l.at(np.array([s]))[0][0, :2]) @ np.array([l.at(np.array([s]))[1][0, 1], -l.at(np.array([s]))[1][0, 0]]) < l.edge("right") - .02 for l in A.values() for s in [np.clip((np.array(f[:2]) - l.P[0, :2]) @ (l.P[-1, :2] - l.P[0, :2]) / l.L, 0, l.L)])]; check("nothing stands on the carriageway", not road, road[:4])
sys.exit(bad > 0)
