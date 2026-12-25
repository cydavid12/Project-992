"""python3 Runtime/streets/check_measured.py miami: are the measured kerbs, lanes and cycle tracks really in the road network that the city factory builds, and do they fit together where links meet? Exit code 1 if not."""
import json, os, sys, numpy as np
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.join(H, "..", ".."); sys.path[:0] = [os.path.join(R, "Runtime", "worldgen"), os.path.join(R, "World"), H]
import wg_net as N, steady
slug = sys.argv[1]; M = json.load(open(os.path.join(H, f"measured_{slug}.json"))); _, _, links, _, blds, tree = N.build(slug); bad = 0
def say(ok, name, info): global bad; bad += not ok; print("ok  " if ok else "FAIL", name, info)
lanes = lambda p, r: [round(-u if r else u, 3) for u, _, _ in p["lanes"]]
for name, m in M.items():
    if name == "_": continue
    L = [l for l in links if l.name == name and l.kind != "service" and bool(l.oneway) == bool(m.get("oneway"))]; ps = [p for l in L for (_, _, p, _), (_, _, w, _) in zip(l.prof, l.seg) if str(w["id"]).split("/")[0] not in m.get("not", ())]
    if "pieces" in m:                                            # way by way: every offset, and nothing listed that the map no longer has
        ps, n, seen = [], 0, set()
        for l in L:
            for (a, b, p, r), (_, _, w, _) in zip(l.prof, l.seg):
                k = str(w["id"]).split("/")[0]; q = next((q for q in m["pieces"] if k in q["ways"]), None)
                if q: seen.add(k); ps.append(p); n += lanes(p, r) == [round(u, 3) for u in q["u"]] and abs(p["ul"] - q["ul"]) + abs(p["ur"] - q["ur"]) < .01 and p["ul"] < q["u"][0] - q["w"] / 2 and p["ur"] > q["u"][-1] + q["w"] / 2
        lost = {w for q in m["pieces"] for w in q["ways"]} - seen; say(not lost, name, f"all measured map ways are in the network{'; missing ' + str(sorted(lost)) if lost else ''}")
        J = {}                                                   # where two pieces of the street follow each other, every lane that goes on must meet the next one
        for l in L:
            J.setdefault(tuple(np.round(l.p[-1], 1)), [[], []])[0].append((l, l.prof[-1])); J.setdefault(tuple(np.round(l.p[0], 1)), [[], []])[1].append((l, l.prof[0]))
        S = [(l.id, l.id, x, y) for l in L for x, y in zip(l.prof, l.prof[1:])] + [(a.id, b.id, x, y) for i, o in J.values() for a, x in i for b, y in o if a.heading(a.length) @ b.heading(0) > .9]
        st = [(max(min(abs(u - v) for v in lanes(y[2], y[3])) for u in lanes(x[2], x[3])) if len(x[2]["lanes"]) <= len(y[2]["lanes"]) else max(min(abs(u - v) for v in lanes(x[2], x[3])) for u in lanes(y[2], y[3])), a, b) for a, b, x, y in S]
        own = {l.id for l in L if any(str(w["id"]).split("/")[0] in seen for _, _, w, _ in l.seg)}; old = [q for q in st if q[1] not in own and q[2] not in own and q[0] >= .75]; st = [q for q in st if q[1] in own or q[2] in own]     # joints this list has touched; the rest is only named
        if old: print("note", name, "not measured, lanes jump at", [(round(float(d), 2), a, b) for d, a, b in old])
        say(max(st)[0] < .75, name, f"{len(st)} joints, largest sideways step of a lane that goes on {max(st)[0]:.2f} m at {max(st)[1:]}")
    elif "lanes" in m:
        n = sum(abs(p["ur"] - p["ul"] - m["ur"] + m["ul"]) < .01 for p in ps); lo, hi = m["lanes"][0][0] - m["lanes"][0][1] / 2, m["lanes"][-1][0] + m["lanes"][-1][1] / 2
        if "bands" in m:                                         # from kerb to kerb nothing may lie on anything else: track, white line, humps, white line, lane, parking
            u0, u1, _ = m["bands"][0]; w = sorted(u for u, s in m["lines"] if s == "white"); y = [u for u, s in m["lines"] if s.startswith("yellow")]; h = m["humps"][0]
            say(m["ul"] < w[0] < u0 + .1 and all(abs(v - (u0 + u1) / 2) < .1 for v in y) and u1 < w[1] + .1 and w[1] + .11 < h < w[2] - .11 and w[2] <= lo + .2 and hi + m["pr"] < m["ur"], name, f"track {u1 - u0:.2f} m, humps {m['humps'][1]} m apart in a {w[2] - w[1]:.2f} m strip, lane {lo:.2f} to {hi:.2f}, parking {m['pr']} m")
            got = [p for p in ps if p.get("bands") == m["bands"] and p.get("humps") == m["humps"]]; say(len(got) == len(ps) > 0, name, f"cycle track on {len(got)} of {len(ps)} pieces")
    elif "edges" in m: ps = [p for p in ps if len(p["lanes"]) == m["only_lanes"]]; n = sum(abs(p["ur"] - p["ul"] - m["edges"][1] + m["edges"][0]) < .01 for p in ps)
    elif m.get("no_parking"): n = sum(p["pl"] == p["pr"] == 0 for p in ps)
    else: n = sum(len(p["lanes"]) >= m["min_lanes"] for p in ps)
    w = [float((l.ur - l.ul).mean()) for l in L]; say(bool(ps) and n == len(ps), name, f"{n} of {len(ps)} pieces as measured; mean width {sum(w) / max(len(w), 1):.1f} m; pieces touching a house {sum(sum(blds[i].intersection(l.poly).area for i in tree.query(l.poly)) > .5 for l in L if not l.bridge)}")
sys.exit(bad > 0)
