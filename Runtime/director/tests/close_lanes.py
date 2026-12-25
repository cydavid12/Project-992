"""Lanes of different roads that lie closer than two cars need, away from shared junctions. python3 close_lanes.py miami norway"""
import collections, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import numpy as np
from scipy.spatial import cKDTree
from make_path import Graph
for slug in sys.argv[1:]:
    G = Graph(slug); NL = G.m["lanes"]; P, Z, H, L, S = [], [], [], [], []
    for l in range(NL):
        a, c = G.lane_p0[l], G.lane_pn[l]; q = np.c_[G.px[a:a + c], G.pz[a:a + c]].astype(float); n = max(int(G.lane_len[l] / 2), 1) + 1; t = np.linspace(0, 1, n); u = np.linspace(0, 1, c); p = np.c_[np.interp(t, u, q[:, 0]), np.interp(t, u, q[:, 1])]; h = np.gradient(p, axis=0); h /= np.maximum(np.hypot(*h.T), 1e-9)[:, None]
        P.append(p); Z.append(np.interp(t, u, G.py[a:a + c])); H.append(h); L.append(np.full(n, l)); S.append(t * G.lane_len[l])
    P, Z, H, L, S = map(np.concatenate, (P, Z, H, L, S)); pr = cKDTree(P).query_pairs(2.3, output_type="ndarray"); a, b = pr.T; E = G.lane_edge[L]; k = (E[a] != E[b]) & (np.abs(Z[a] - Z[b]) < 3); a, b = a[k], b[k]; path = set(json_path) if (json_path := __import__("json").load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "paths", slug + ".json")))["edges"]) else set()
    C = collections.defaultdict(list)
    for x, y in zip(a.tolist(), b.tolist()): C[int(L[x]), int(L[y])].append((float(S[x]), float(S[y]), float(np.hypot(*(P[x] - P[y]))), float(H[x] @ H[y])))
    print(slug, "pairs", len(C), "touching the path", sum(int(G.lane_edge[i]) in path or int(G.lane_edge[k]) in path for i, k in C)); kind = collections.Counter()
    for (i, k), v in C.items():
        v = np.array(v); end = min(v[:, 0].min(), G.lane_len[i] - v[:, 0].max()) < 6 or min(v[:, 1].min(), G.lane_len[k] - v[:, 1].max()) < 6; d = np.median(v[:, 3]); kind[("same way" if d > .9 else "opposite" if d < -.9 else "across", "at an end" if end else "in the middle")] += 1
    print("  ", dict(kind))
    for (i, k), v in sorted(C.items(), key=lambda x: (not (int(G.edge_class.size) and (int(G.lane_edge[x[0][0]]) in path or int(G.lane_edge[x[0][1]]) in path)), -len(x[1])))[:14]:
        v = np.array(v); ei, ek = G.lane_edge[i], G.lane_edge[k]; print("  ", i - NL, k - NL, G.name(ei), "|", G.name(ek), "len %.0f %.0f" % (G.lane_len[i], G.lane_len[k]), "s %.0f-%.0f / %.0f-%.0f" % (v[:, 0].min(), v[:, 0].max(), v[:, 1].min(), v[:, 1].max()), "closest %.1f" % v[:, 2].min(), "cos %.2f" % np.median(v[:, 3]), "bridge", G.edge_flags[ei] & 3, G.edge_flags[ek] & 3, "class", G.edge_class[ei], G.edge_class[ek], "path" if int(ei) in path or int(ek) in path else "")
