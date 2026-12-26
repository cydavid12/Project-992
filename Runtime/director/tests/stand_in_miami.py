"""A small road map with Miami's street names and shapes, for density tests on a machine without the city: a 3.4 km causeway (3 + 3 lanes, two carriageways), a beach grid (Ocean Drive, Collins) and a downtown grid (Brickell, SW and NW streets).
python3 stand_in_miami.py <folder>      writes <folder>/miami.p9g and miami.ambient.json. Never put it into cache/director: it is not the city."""
import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import osm_prep; out = os.path.abspath(sys.argv[1]); os.makedirs(out + "/miami", exist_ok=True); osm_prep.OUT = out
P = osm_prep.PLACES["miami"]; P["invented"] = True; P["poly"] = [[-80.21, 25.75], [-80.11, 25.75], [-80.11, 25.80], [-80.21, 25.80]]; P.pop("holes", None); P.pop("near", None)
import invented, build_graph
for m in (invented, build_graph): m.OUT = out
invented.HEIGHT["miami"] = lambda q: 0. * q[:, 0] + 3.
m = invented.Map("miami"); X0, X1 = -1700., 1700.; ys = [-400, -270, -140, 0, 130, 260, 390, 520, 650]
for dy, a, b in ((-9, X0, X1), (9, X1, X0)): m.way([(a, 0.), (a + (b - a) * .02, dy), *[(a + (b - a) * k / 12, dy) for k in range(1, 12)], (b - (b - a) * .02, dy), (b, 0.)], "trunk", "MacArthur Causeway", 3, True, 72)
def grid(xs, names, rows, side, kinds):
    for x, n, k in zip(xs, names, kinds): m.way([(x, float(y), True) for y in ys], k, n, 4 if k == "secondary" else 2, speed=40)
    for y, n in zip(ys, rows): m.way([(float(x), float(y)) for x in xs], "secondary" if y == 0 else "residential", n, 4 if y == 0 else 2, speed=40)
grid([X1, X1 + 130, X1 + 260], ["Washington Avenue", "Collins Avenue", "Ocean Drive"], ["%dth Street" % k for k in range(4, 13)], 1, ["secondary", "tertiary", "tertiary"])
grid([X0 - 260, X0 - 130, X0], ["South Miami Avenue", "Brickell Avenue", "Biscayne Boulevard"], ["SW 8th Street", "SW 9th Street", "SW 10th Street", "SE 1st Street", "NW 20th Street", "NW 22nd Street", "NW 24th Street", "NW 25th Street", "NW 26th Street"], -1, ["tertiary", "secondary", "secondary"])
m.F["points"] += [[X1 + 200, 300, "tourism=attraction", "Beach"], [X0 - 100, 300, "tourism=attraction", "Town"], [X1 + 200, -300, "tourism=attraction", "Point"], [X0 - 100, -300, "tourism=attraction", "River"]]
m.write()
json.dump(dict(rails=[], boats=[], approaches=[]), open(out + "/miami.ambient.json", "w"))
build_graph.build("miami")
