"""What through.py found beside the drive -> paths/<slug>.blocked.json: turns, lanes and roads that build_graph.py then leaves out, so that no car is seen driving through a house, a parapet or a lamp post.
python3 blocked.py miami through.json        (right after through.py near=150, with the graph it looked at; then build_graph.py again)"""
import json, sys
from tight import G, HERE, OUT
slug = sys.argv[1]; D = json.load(open(sys.argv[2])); I = json.load(open(f"{OUT}/{slug}/edge_ways.json"))["ids"]; g = G(sys.argv[3] if len(sys.argv) > 3 else f"{OUT}/{slug}.p9g"); on = set(map(int, json.load(open(f"{HERE}/../paths/{slug}.json"))["edges"])); f = f"{HERE}/../paths/{slug}.blocked.json"
assert len(I) == g.m["edges"]
try: B = json.load(open(f))
except OSError: B = {"what": "ways of the traffic that lead through something the city really draws (tests/through.py, tests/blocked.py)", "turns": [], "lanes": [], "roads": []}
T, L, R = {tuple(t) for t in B["turns"]}, {tuple(t) for t in B["lanes"]}, set(B["roads"])
for q in D:
    if q["what"] in ("b", "near") or q["own"] or q["deep"] < .2 or q["points"] < 30: continue          # b, near: hand-made fronts, cured in Runtime/facades/build.py
    if q["what"] == "bridges": continue                       # parapets across ramps: the gap is missing in the city, and without the ramp half a causeway would stand empty
    w = q["way"].split(); big = lambda e: g.edge_class[e] < 4
    if w[0] == "turn":
        a, b = map(int, w[2].strip("()").split(">"))
        if not (a in on and b in on) and not big(a) and not big(b): T.add((I[a], I[b]))
    else:
        e, l = map(int, w[1].split("."))
        if e in on or big(e) and not q["what"].startswith("houses"): continue
        if g.edge_lanes[e] > 1 and not (q["what"].startswith("houses")): L.add((I[e], l))
        else: R.add(I[e])
B.update(turns=sorted(T), lanes=sorted(L), roads=sorted(R)); json.dump(B, open(f, "w"), indent=0); print(len(T), "turns", len(L), "lanes", len(R), "roads left out")
