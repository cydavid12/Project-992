"""route_real.json: one legal, continuous, closed drive of about an hour through Manhattan, planned on the city's one-way network. python3 route_plan.py [-v]"""
import json, math, os, re, sys, time, urllib.error
import xml.etree.ElementTree as ET
from route_net import Net, ll, OUT, get

T = lambda *a: a
# id, title, streets to keep to, end = crossing, kph cruising, light stops, priority, what is seen
LEGS = [
 ("carnegie", "Seventh Avenue from the park to Times Square", ["7 AVE"], ("7 AVE", "W 49 ST"), 34, 2, 6, "Hotel and studio blocks of West 57th, the concert hall's red brick corner, screens growing ahead"),
 ("times-square", "Times Square", ["7 AVE"], ("7 AVE", "W 41 ST"), 26, 1, 1, "Broadway crossing, Duffy Square with the red steps, One Times Square, the screens, 42nd Street"),
 ("garment", "Seventh Avenue: Garment District to Chelsea", ["7 AVE"], ("7 AVE", "W 14 ST"), 36, 3, 9, "Loft buildings, the round arena over the station at 33rd, 23rd Street brick hotels"),
 ("village", "Seventh Avenue South: Greenwich Village", ["7 AVE S", "7 AVE", "VARICK ST", "W HOUSTON ST"], ("W HOUSTON ST", "GREENE ST"), 32, 2, 7, "Jazz cellars, low brick rows cut at odd angles, trees, Houston Street"),
 ("soho", "SoHo: cast iron and cobbles", ["W HOUSTON ST", "WOOSTER ST", "GRAND ST"], ("GREENE ST", "GRAND ST"), 18, 1, 4, "Greene and Wooster Streets: cast-iron fronts, fire escapes, Belgian block paving, gallery and shop windows"),
 ("soho-2", None, ["GREENE ST"], ("GREENE ST", "PRINCE ST"), 18, 1, 4, None),
 ("soho-3", None, ["GREENE ST", "PRINCE ST", "W HOUSTON ST"], ("PRINCE ST", "BROADWAY"), 18, 1, 4, None),
 ("canyon", "Broadway: Canal Street to Bowling Green", ["BROADWAY"], ("BROADWAY", "BATTERY PL"), 30, 3, 5, "City Hall Park, the Gothic tower of 1913, Trinity Church facing Wall Street, the Canyon of Heroes, the bull's plaza"),
 ("harbour", "Round the Battery to the bridge", ["BATTERY PL", "STATE ST", "WATER ST", "PEARL ST", "WHITEHALL ST"], ("WATER ST", "FULTON ST"), 32, 2, 10, "Old Custom House, Battery trees, ferry terminal, 1960s office slabs of Water Street"),
 ("bridge-out", "Brooklyn Bridge, outbound", ["PEARL ST", "BROOKLYN BRIDGE EN RP PEARL ST", "BROOKLYN BRIDGE ENTRANCE RAMP", "BROOKLYN BRG", "BROOKLYN BRIDGE EXIT RAMP"], ("BROOKLYN BRIDGE EXIT RAMP", "CADMAN PLZ W"), 45, 0, 2, "Granite towers with pointed arches, the web of stays, East River, Brooklyn ahead"),
 ("dumbo", "Under the bridges in Brooklyn", ["CADMAN PLZ W", "OLD FULTON ST", "PROSPECT ST", "WASHINGTON ST", "FRONT ST", "PEARL ST", "JAY ST", "SANDS ST", "BROOKLYN BRIDGE EN RAMP SANDS ST"], ("BROOKLYN BRG", "BROOKLYN BRIDGE EN RAMP SANDS ST"), 28, 1, 11, "Cadman Plaza, brick warehouses, both bridges overhead"),
 ("bridge-in", "Brooklyn Bridge towards the skyline", ["BROOKLYN BRIDGE EN RAMP SANDS ST", "BROOKLYN BRG", "BROOKLYN BRIDGE EXIT RAMP"], ("FDR DRIVE NB EN BROOKLYN BR", "BROOKLYN BRIDGE EXIT RAMP"), 48, 0, 2, "The skyline of the Financial District filling the windscreen behind the cables"),
 ("fdr", "FDR Drive along the East River", ["FDR DRIVE NB EN BROOKLYN BR", "FDR DRIVE ENTRY RAMP", "FRANKLIN D ROOSEVELT DR", "FDR DRIVE EXIT 7 NB", "FDR DRIVE EXIT 8 NB", "FDR DRIVE EXIT 9 NB", "E 34 ST"], ("E 34 ST", "1 AVE"), 62, 0, 8, "Three suspension bridges from below, river lights, the power station's stacks"),
 ("grand-central", "34th Street and round Grand Central", ["E 34 ST"], ("E 34 ST", "PARK AVE"), 30, 2, 6, "The Empire State Building ahead over 34th Street"),
 ("grand-central-2", None, ["PARK AVE", "PARK AVE VIADUCT"], ("PARK AVE", "E 47 ST"), 30, 1, 6, None),
 ("park-avenue", "Park Avenue", ["PARK AVE"], ("PARK AVE", "E 60 ST"), 36, 1, 8, "Bronze and glass slabs, the domed church, planted median, the terminal's gold-topped tower behind"),
 ("park-avenue-2", None, ["E 60 ST"], ("E 60 ST", "5 AVE"), 28, 1, 8, None),
 ("fifth", "Fifth Avenue", ["5 AVE"], ("5 AVE", "W 34 ST"), 32, 4, 5, "Plaza fountain, cathedral spires, the deco centre's flags, library lions, the Empire State Building"),
 ("flatiron", "Fifth Avenue to the arch", ["5 AVE"], ("5 AVE", "WASHINGTON SQ N"), 32, 3, 6, "The wedge of 1902 at 23rd, Madison Square, townhouses, the marble arch closing the avenue"),
 ("west-village", "Across the Village to the Hudson", ["WASHINGTON SQ N", "WASHINGTON SQ W", "WASHINGTON SQ E", "WASHINGTON SQ S", "W 4 ST", "W HOUSTON ST", "6 AVE", "AVE OF THE AMERICAS"], ("W HOUSTON ST", "WEST ST"), 26, 3, 9, "Square, brownstone stoops, brick lofts, the first open sky over the river"),
 ("hudson", "West Side Highway along the Hudson", ["WEST ST", "11 AVE", "12 AVE"], ("12 AVE", "W 57 ST"), 60, 4, 3, "Piers, the river and New Jersey lights, glass towers of the new west side, the carrier museum"),
 ("park-south", "57th Street, Columbus Circle, Central Park South", ["W 57 ST"], ("W 57 ST", "8 AVE"), 32, 2, 7, "Supertall needles over 57th Street"),
 ("park-south-2", None, ["8 AVE", "COLUMBUS CIR", "CENTRAL PARK S"], ("CENTRAL PARK S", "7 AVE"), 28, 1, 7, None),
]
SMALL = {"2": 2}


def restrictions(node, a, b):
    """Turn restrictions mapped in OpenStreetMap at one corner: a list of (kind, from, to) that forbid street a -> street b."""
    lon, lat = ll(node); f = f"{OUT}/turn_{lon:.5f}_{lat:.5f}.xml"
    if not os.path.exists(f):
        try:
            open(f, "wb").write(get(f"https://api.openstreetmap.org/api/0.6/map?bbox={lon - .0005:.6f},{lat - .0004:.6f},{lon + .0005:.6f},{lat + .0004:.6f}")); time.sleep(.4)
        except urllib.error.HTTPError as e:
            return [("not checked", str(e.code), "")]
    r = ET.parse(f).getroot(); tag = lambda e: {t.get("k"): t.get("v") for t in e.findall("tag")}
    W = {w.get("id"): tag(w) for w in r.findall("way")}; num = lambda s: (re.findall(r"\d+", s or "") or [(s or "").upper()[:6]])[0]; out = []
    for q in r.findall("relation"):
        t = tag(q)
        if t.get("type") != "restriction" or "restriction" not in t:
            continue
        m = {k.get("role"): W.get(k.get("ref"), {}).get("name", "") for k in q.findall("member")}
        if num(m.get("from")) == num(a) and num(m.get("to")) == num(b) and t["restriction"].startswith("no_"):
            out.append((t["restriction"], m.get("from"), m.get("to")))
    return out


def main():
    N = Net(); f = OUT + "/no_turn.json"                 # corners found forbidden on an earlier pass
    if os.path.exists(f):
        N.no_turn = {(tuple(p), a, b) for p, a, b in json.load(open(f))}
    for _ in range(6):
        r = plan(N)
        if r != "again":
            return r
        json.dump(sorted([list(p), a, b] for p, a, b in N.no_turn), open(f, "w"))
    return 1


def plan(N):
    node, last, chapters, problems = N.cross("CENTRAL PARK S", "7 AVE"), None, [], []
    turned = lambda p, q: (math.degrees(math.atan2(q[1][1] - q[0][1], q[1][0] - q[0][0]) - math.atan2(p[-1][1] - p[-2][1], p[-1][0] - p[-2][0])) + 180) % 360 - 180
    first = None
    for id_, title, prefer, end, kph, stops, prio, see in LEGS:
        goals = N.cross(*end)
        P = N.path(node, goals, set(prefer), into=last) if goals else None
        if not P:
            print("NO PATH", id_, end, len(goals), "goal nodes"); return 1
        first = first or N.E[P[0]]["a"]
        run = []; path = ([last] if last is not None else []) + P
        for p, q in zip(path, path[1:]):
            a, b = N.E[p], N.E[q]; w = turned(a["pts"], b["pts"])
            if a["name"] != b["name"] and abs(w) > 25 or abs(w) > 60:
                bad = restrictions(b["a"][0], a["name"], b["name"]) if "--check" in sys.argv else None
                if bad:
                    problems.append((id_, a["name"], b["name"], bad)); N.no_turn.add((b["a"][0], a["name"], b["name"]))
                run.append(dict(at=ll(b["a"][0]), **{"from": a["name"], "to": b["name"]}, side="right" if w < 0 else "left", degrees=round(abs(w)), osm_forbids=bad))
        pts = [ll(N.E[P[0]]["pts"][0])] + [ll(q) for k in P for q in N.E[k]["pts"][1:]]; m = sum(N.E[k]["n"] for k in P)
        names = [n for i, n in enumerate(N.E[k]["name"] for k in P) if i == 0 or n != N.E[P[i - 1]]["name"]]
        sec = m / (kph / 3.6) + stops * 14 + len(run) * 4
        rec = dict(id=id_, title=title, priority=prio, streets=names, length_m=round(m), cruise_kph=kph, limit_mph=sorted({N.E[k]["mph"] for k in P}), seconds=round(sec), stops_at_signals=stops, turns=run, seen=see, street_ids=[N.E[k]["id"] for k in P], points_lon_lat=pts)
        if title is None:                                # continuation of the chapter before it
            c = chapters[-1]
            for k in ("length_m", "seconds", "stops_at_signals", "turns"):
                c[k] += rec[k]
            c["limit_mph"] = sorted(set(c["limit_mph"]) | set(rec["limit_mph"])); c["street_ids"] += rec["street_ids"]; c["points_lon_lat"] += pts[1:]; c["streets"] += names if names[0] != c["streets"][-1] else names[1:]
        else:
            chapters.append(rec)
        node, last = {N.E[P[-1]]["b"]}, P[-1]
    if problems:
        print("forbidden:", problems, flush=True); return "again"
    gap = math.dist(N.E[last]["b"][0], first[0])
    tot, sec = sum(c["length_m"] for c in chapters), sum(c["seconds"] for c in chapters)
    s = 0
    for i, c in enumerate(chapters):
        c.update(order=i + 1, start_m=s, joins_next=chapters[(i + 1) % len(chapters)]["id"]); s += c["length_m"]
    json.dump(dict(credit="Street geometry and one-way directions: NYC Open Data, Centerline (inkn-q76z). Turn restrictions: (c) OpenStreetMap contributors, ODbL 1.0.", length_m=tot, minutes=round(sec / 60, 1), closed=gap < 1.,
                   checked="every street segment is driven in its legal direction, no U-turns" + ("; every corner looked up for turn restrictions in OpenStreetMap" if "--check" in sys.argv else ""),
                   not_checked="timed restrictions, temporary closures, bus-only hours, commercial zones", build_order=[c["id"] for c in sorted(chapters, key=lambda c: c["priority"])], chapters=chapters),
              open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "route_real.json"), "w"), indent=None, separators=(",", ":"))
    print("total %.1f km, %.1f min, closure gap %.1f m, problems %d" % (tot / 1000, sec / 60, gap, len(problems)))
    for c in chapters:
        print(c["order"], c["id"], c["length_m"], "m", c["seconds"], "s", c["limit_mph"], " > ".join(c["streets"])[:230])
    for p in problems:
        print("PROBLEM", p)


if __name__ == "__main__":
    sys.exit(main())
