"""python3 Runtime/streets/check_measured.py miami: are the measured kerbs really in the road network that the city factory builds? Exit code 1 if not."""
import json, os, sys
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.join(H, "..", ".."); sys.path[:0] = [os.path.join(R, "Runtime", "worldgen"), os.path.join(R, "World"), H]
import wg_net as N, steady
slug = sys.argv[1]; M = json.load(open(os.path.join(H, f"measured_{slug}.json"))); _, _, links, _, blds, tree = N.build(slug); bad = 0
for name, m in M.items():
    if name == "_": continue
    L = [l for l in links if l.name == name and l.kind != "service" and bool(l.oneway) == bool(m.get("oneway"))]; ps = [p for l in L for _, _, p, _ in l.prof]
    if "lanes" in m: n = sum(abs(p["ur"] - p["ul"] - m["ur"] + m["ul"]) < .01 for p in ps)
    elif "edges" in m: ps = [p for p in ps if len(p["lanes"]) == m["only_lanes"]]; n = sum(abs(p["ur"] - p["ul"] - m["edges"][1] + m["edges"][0]) < .01 for p in ps)
    elif m.get("no_parking"): n = sum(p["pl"] == p["pr"] == 0 for p in ps)
    else: n = sum(len(p["lanes"]) >= m["min_lanes"] for p in ps)
    ok = ps and n == len(ps); bad += not ok; w = [float((l.ur - l.ul).mean()) for l in L]; print("ok  " if ok else "FAIL", name, f"{n} of {len(ps)} pieces as measured; mean width {sum(w) / max(len(w), 1):.1f} m; pieces touching a house {sum(sum(blds[i].intersection(l.poly).area for i in tree.query(l.poly)) > .5 for l in L if not l.bridge)}")
sys.exit(bad > 0)
