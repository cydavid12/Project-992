"""Do cars stop at the painted lines?  python3 stop_lines.py miami      Compares the end of every lane that has a lamp (from the finished graph) with the lines the city paints (cache/worldgen/<place>/network.json).
A car rests with its nose 0 to 1 m before the end of its lane (longrun.gd counts that: rest_at_red), so the lane has to end 0.4 to 2 m before the line. Exit 1 when a lane of the drive ends on or past its line."""
import json, os, sys
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from make_path import Graph
from worldgen_lanes import Built
slug = sys.argv[1] if len(sys.argv) > 1 else "miami"; G = Graph(slug); B = Built(slug)
if not B.ok: sys.exit("no network.json: build the city first")
P = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "paths", slug + ".json"))); drive = {int(G.conn_from[c]) for c in P["turns"]}; rows = []; none = 0
for l in sorted({int(G.conn_from[c]) for c in np.flatnonzero(np.asarray(G.conn_tls) >= 0)}):
    a = int(G.lane_p0[l]); b = a + int(G.lane_pn[l]); q = np.stack([G.px[a:b], -np.asarray(G.pz[a:b])], -1); x = B.stop(q)
    if x is None: none += l in drive
    else: rows.append((l, l in drive, -x))
for who, R in (("the drive", [r for r in rows if r[1]]), ("all lanes", rows)):
    d = np.array([r[2] for r in R] or [np.nan]); print(f"{who}: {len(R)} lanes with a lamp and a painted line; end before the line, m: median {np.median(d):.2f}, least {d.min():.2f}, most {d.max():.2f}; 0.4 to 2 m: {np.mean((d >= .4) & (d <= 2)):.1%}; on or past it: {(d < .05).sum()}")
bad = [(r[0], round(r[2], 1), G.m["names"][G.edge_name[G.lane_edge[r[0]]]]) for r in rows if r[1] and r[2] < .05]; print("lanes of the drive with a lamp but no painted line near:", none); print("past their line:", bad); 
off = max(float(np.abs(np.asarray(G.ps[a:a + n]) - np.linspace(0, G.ps[a + n - 1], n)).max()) for a, n in zip(G.lane_p0, G.lane_pn)); print(f"points of a lane evenly spaced to {off:.2f} m (road_graph.gd counts on it)")
sys.exit(bool(bad) or off > .05)
