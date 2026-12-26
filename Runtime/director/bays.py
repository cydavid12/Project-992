"""Painted parking bays of the built city (cache/worldgen/<slug>/bays.json, rt/worldgen + rt/streets) -> "bays" in cache/director/<slug>.ambient.json: for each road (index in the graph) [metres along it, metres beside its kerb lane, ...].
python3 bays.py miami      Runs after build_graph.py and ambient.py; places without a bays.json keep the rule in traffic_sim.gd spaces()."""
import json, math, os, sys
import numpy as np
from scipy.spatial import cKDTree
from make_path import Graph
from osm_prep import OUT, ROOT


CLEAR = 1.85          # least metres from the middle of a parked car to the middle of any lane: half of each, less a hand's breadth


def lanes(G):
    """Points on the middle of every lane, 1 m apart. Roads above or below count as well: a bay lost under a bridge is no loss."""
    o = []
    for l in range(len(G.lane_p0)):
        a, c = G.lane_p0[l], G.lane_pn[l]; q = np.c_[G.px[a:a + c], -G.pz[a:a + c]].astype(float); s = np.r_[0, np.cumsum(np.hypot(*np.diff(q, axis=0).T))]
        t = np.linspace(0, s[-1], int(s[-1]) + 2); o.append(np.c_[np.interp(t, s, q[:, 0]), np.interp(t, s, q[:, 1])])
    return np.concatenate(o)


def at(G, l, s):
    """Point and heading of lane l after s metres, as road_graph.gd pos() and dir()."""
    a, c = G.lane_p0[l], G.lane_pn[l]; q = np.c_[G.px[a:a + c], -G.pz[a:a + c]].astype(float); f = min(max(s / max(float(G.lane_len[l]), 1e-3), 0), 1) * (c - 1); i = min(int(f), c - 2); d = q[i + 1] - q[i]
    return q[i] + d * (f - i), d / max(np.hypot(*d), 1e-9)


def run(slug):
    f = f"{ROOT}/cache/worldgen/{slug}/bays.json"
    if not os.path.exists(f): return print(slug, "has no built bays")
    B = json.load(open(f))["bays"]; G = Graph(slug); P, H, S, E, side = [], [], [], [], []
    for e in range(G.ne):
        n = int(G.edge_lanes[e])
        for l in {int(G.edge_lane0[e]), int(G.edge_lane0[e]) + n - 1}:                 # the lane at the kerb; the last one for bays on the left of a one-way street
            a, c = G.lane_p0[l], G.lane_pn[l]; q = np.c_[G.px[a:a + c], -G.pz[a:a + c]].astype(float); L = float(G.lane_len[l])
            if L < 2: continue
            s = np.r_[0, np.cumsum(np.hypot(*np.diff(q, axis=0).T))]; t = np.linspace(0, s[-1], int(L) + 2); p = np.c_[np.interp(t, s, q[:, 0]), np.interp(t, s, q[:, 1])]; h = np.gradient(p, axis=0); h /= np.maximum(np.hypot(*h.T), 1e-9)[:, None]
            P.append(p); H.append(h); S.append(t / s[-1] * float(G.lane_len[int(G.edge_lane0[e])])); E += [e] * len(p); side += [l == int(G.edge_lane0[e])] * len(p)
    P, H, S, E, side = np.concatenate(P), np.concatenate(H), np.concatenate(S), np.array(E), np.array(side); T = cKDTree(P); w = -1.0 if G.m["left"] else 1.0; out, lost, wrong = {}, 0, 0; CL = cKDTree(lanes(G))
    X = np.array([b["xy"] for b in B]); Y = np.array([b["yaw"] for b in B]); D = np.c_[-np.sin(Y), np.cos(Y)]
    for x, d, near in zip(X, D, T.query_ball_point(X, 5.5)):
        best = (9.0, None)
        for k in near:
            v = x - P[k]; r = w * (v[0] * H[k][1] - v[1] * H[k][0]); c = abs(H[k] @ d); lon = abs(v @ H[k])
            if c < 0.94 or lon > 1.0 or abs(r) < 1.9 or (r > 0) != bool(side[k]) and r > 0: continue
            cost = abs(r) + (0 if r > 0 else 1.5)
            if cost < best[0]: best = (cost, (int(E[k]), float(S[k]), float(r), bool(side[k])))
        if best[1] is None: lost += 1; continue
        e, s, r, first = best[1]; l0 = int(G.edge_lane0[e]); off = r
        if not first: off = r - sum((G.lane_width[l] + G.lane_width[l + 1]) / 2 for l in range(l0, l0 + int(G.edge_lanes[e]) - 1))      # measured from the kerb lane
        s, off, bad = round(s, 1), round(float(off), 2), False
        for ds in (0, -.5, .5):                                                             # where the app will stand the car: along the kerb lane, `off` beside it. On a wide street 0.05 m more along a
            q, h = at(G, l0, s + ds); y = q + off * w * np.array([h[1], -h[0]])             # bent lane turned the arm of 14 m by 6 degrees and the car stood in the Porsche's lane (km 10.77)
            bad = bad or np.hypot(*(y - x)) > 1.5 + abs(ds) or CL.query(y)[0] < CLEAR
        if bad: wrong += 1; continue
        out.setdefault(e, []).append((s, off))
    out = {e: sorted(v)[:250] for e, v in out.items()}; O = np.array([o for v in out.values() for _, o in v])
    f = f"{OUT}/{slug}.ambient.json"; A = json.load(open(f)); A["bays"] = {str(e): [x for p in v for x in p] for e, v in out.items()}; json.dump(A, open(f, "w"), separators=(",", ":"), ensure_ascii=False)
    print(slug, "bays", len(B), "beside a road", len(O), "without one", lost, "not drawn where they are, or in a lane", wrong, "on the right", int((O > 0).sum()), "median distance from the lane", round(float(np.median(O[O > 0])), 2))


for p in sys.argv[1:]: run(p)
