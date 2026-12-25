"""Where a road above or below the set drive leaves too little height.  python3 low_decks.py miami [metres, 4.6]"""
import json, os, sys
import numpy as np
from scipy.spatial import cKDTree
H = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."); sys.path.insert(0, H)
from make_path import Graph
p = sys.argv[1]; need = float(sys.argv[2]) if len(sys.argv) > 2 else 4.6; G = Graph(p); D = json.load(open(f"{H}/paths/{p}.json")); A = np.array(D["line"]); N = G.m["lanes"]; on = set(D["edges"]); X, W = [], []
for l in range(N + len(G.conn_from)):
    e = G.lane_edge[l] if l < N else G.lane_edge[G.conn_from[l - N]]
    if int(e) in on: continue
    a, c = G.lane_p0[l], G.lane_pn[l]; q = np.c_[G.px[a:a + c], G.py[a:a + c], G.pz[a:a + c]].astype(float); s = np.r_[0, np.cumsum(np.hypot(*np.diff(q[:, [0, 2]], axis=0).T))]; t = np.arange(0, s[-1] + 1, 2.0); X.append(np.stack([np.interp(t, s, q[:, k]) for k in range(3)], -1)); W += [int(e)] * len(t)
X = np.concatenate(X); W = np.array(W); T = cKDTree(X[:, [0, 2]]); R = {}
for i, c in enumerate(T.query_ball_point(A[:, [0, 2]], 3.0)):
    for k in c:
        dz = X[k, 1] - A[i, 1]
        if 0.9 < abs(dz) < need and (G.edge_flags[W[k]] & 3) != 0 or 0.9 < -dz < need: key = (i * 5 // 60, G.name(W[k]) or "ramp"); R[key] = min(R.get(key, (99,)), (round(abs(float(dz)), 1), i * 5, "above" if dz > 0 else "below", A[i].round(0).tolist(), int(G.edge_way_hi[W[k]]) << 24 | int(G.edge_way_lo[W[k]])))
for (_, n), v in sorted(R.items(), key=lambda x: x[1][1]): print(f"{v[1] / 1000:6.2f} km  {v[0]:.1f} m {v[2]:5s}  {n}  x {v[3][0]:.0f} z {v[3][2]:.0f}  OSM way {v[4]}")
