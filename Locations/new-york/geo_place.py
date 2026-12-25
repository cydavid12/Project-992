"""place.json = the real street in lap coordinates (X = metres right of the car's home lane, Y = metres south), derived from the raw files of geo_fetch.py.
Every building becomes a stack of prisms: OpenStreetMap building parts where they are mapped, else the roof polygons of the city's 3-D model, else footprint and height."""
import json, math, re, sys
import numpy as np
from shapely.geometry import Polygon, MultiPolygon, Point, LineString, box
from shapely.ops import unary_union, polygonize
from shapely import make_valid
from geo_frame import Frame, GEO, HERE, KX, KY, LAT0, LON0, lines, load, osm

EGO = -4.1                                               # home lane, avenue frame
VIEW = box(-175, -380, 175, 660)
F = Frame()
r2 = lambda q: [[round(float(a) - EGO, 2), round(float(b), 2)] for a, b in q]


def polys(g):
    g = make_valid(g) if not g.is_valid else g
    return [g] if g.geom_type == "Polygon" else [p for p in getattr(g, "geoms", []) if p.geom_type == "Polygon"]


def geo(r, key="the_geom"):
    out = []
    g = r[key]; c = g["coordinates"]
    for p in (c if g["type"] == "MultiPolygon" else [c]):
        q = [F(np.array(l)[:, 0], np.array(l)[:, 1]) for l in p]
        out += polys(Polygon(q[0], q[1:]))
    return out


def ring(p, tol=.12):
    p = p.simplify(tol); p = max(polys(p), key=lambda q: q.area)
    o = list(p.exterior.coords)[:-1]
    if not p.exterior.is_ccw:
        o = o[::-1]
    h = [list(q.coords)[:-1] for q in p.interiors if Polygon(q).area > 6.]
    return r2(o), [r2(q) for q in h]


def metres(s):
    m = re.match(r"\s*([\d.]+)\s*(ft|')?", s or "")
    return float(m.group(1)) * (.3048 if m.group(2) else 1.) if m else None


def tall(t):
    h, m = metres(t.get("height")), metres(t.get("min_height"))
    if h is None and t.get("building:levels"):
        h = 3.6 * metres(t["building:levels"]) + 1.5
    if m is None and t.get("building:min_level"):
        m = 3.6 * metres(t["building:min_level"])
    return h, m or 0.


N, W, R = osm()
way = lambda i: [F(*N[k][:2]) for k in W[i][0] if k in N] if i in W else []
parts, outlines = [], []
for i, (nd, t) in W.items():
    if "building:part" in t or "building" in t:
        q = way(i)
        if len(q) > 3 and nd[0] == nd[-1]:
            for p in polys(Polygon(q)):
                (parts if "building:part" in t else outlines).append((p, t, "w" + i))
for i, (mem, t) in R.items():
    if ("building:part" in t or "building" in t) and t.get("type") == "multipolygon":
        ls = {k: [LineString(way(r)) for ty, r, ro in mem if ty == "way" and ro == k and len(way(r)) > 1] for k in ("outer", "inner")}
        g = unary_union(list(polygonize(unary_union(ls["outer"])))) if ls["outer"] else Polygon()
        if ls["inner"]:
            g = g.difference(unary_union(list(polygonize(unary_union(ls["inner"])))))
        for p in polys(g):
            (parts if "building:part" in t else outlines).append((p, t, "r" + i))
model = load("model")
out, src = [], {}
for r in load("buildings"):
    ps = geo(r)
    foot = max(ps, key=lambda p: p.area) if ps else None
    if foot is None or not foot.intersects(VIEW) or foot.area < 12:
        continue
    b = r["bin"]; h0 = float(r.get("height_roof") or 0) * .3048; tiers = []; how = "footprint"
    mine = [(p, t) for p, t, _ in parts if p.representative_point().within(foot.buffer(1.)) or p.intersection(foot).area > .6 * p.area]
    mine = [(p, t, *tall(t)) for p, t in mine]
    mine = [q for q in mine if q[2] and q[2] > q[3] + .3 and q[0].area > 1.]
    cover = unary_union([q[0] for q in mine if q[3] < 6.]).area / foot.area if mine else 0
    lab = next((t for p, t, _ in outlines if p.intersection(foot).area > .6 * foot.area), {})
    hs = metres(lab.get("height"))
    if cover > .6:
        how = "osm-parts"
        for p, t, h, m in mine:
            o, hl = ring(p); tiers.append(dict(ring=o, holes=hl, z0=round(m, 2), z1=round(h, 2), roof=t.get("roof:shape", ""), mat=t.get("building:material", ""), col=t.get("building:colour", "")))
    elif b in model and any(s[0] == "R" for s in model[b]):
        S = [(k, np.array(v).reshape(-1, 3)) for k, v in model[b]]
        g0 = min(v[:, 2].min() for _, v in S)
        for k, v in S:
            if k != "R":
                continue
            p = Polygon(F.feet(v[:, 0], v[:, 1])); z = (v[:, 2].mean() - g0) * .3048
            for p in polys(p):
                if p.area > 5. and z > 2.:
                    o, hl = ring(p); tiers.append(dict(ring=o, holes=hl, z0=0., z1=round(float(z), 2)))
        top = max([t["z1"] for t in tiers], default=0.)
        if tiers and (h0 < 1 or abs(top - h0) < max(6., .15 * h0)):
            how = "city-model"
        else:
            tiers = []
    if not tiers:
        h = hs or h0 or 12.
        o, hl = ring(foot); tiers = [dict(ring=o, holes=hl, z0=0., z1=round(h, 2))]
    c = foot.representative_point(); src[how] = src.get(how, 0) + 1
    out.append(dict(bin=b, name=lab.get("name", ""), no=lab.get("addr:housenumber", ""), st=lab.get("addr:street", ""), year=r.get("construction_year", ""), h=round(max(t["z1"] for t in tiers), 1), roof=round(h0, 1),
                    src=how, at=[round(c.x - EGO, 1), round(c.y, 1)], tiers=tiers))
clip = box(-176, -380, 176, 660)
def area(name, keep=clip, tol=.05):
    g = unary_union([p for r in load(name) for p in geo(r)]).intersection(keep)
    return [dict(zip(("ring", "holes"), ring(p, tol))) for p in polys(g) if p.area > 2.]
road = unary_union([p for r in load("roadbed") for p in geo(r)])
pts = lambda f: [[round(float(x) - EGO, 2), round(float(y), 2)] for x, y in f]
inside = lambda q: -90 < q[0] < 130 and -350 < q[1] < 420
def nodes(f):
    return [[*pts([F(lo, la)])[0], {k: v for k, v in t.items() if k in ("name", "ref", "colour", "direction", "highway", "amenity", "species", "traffic_signals:direction")}] for lo, la, t in N.values() if f(t) and inside(pts([F(lo, la)])[0])]
streets = {}
for i, (nd, t) in W.items():
    if t.get("highway") in ("residential", "secondary", "primary", "tertiary", "living_street") and re.match(r"West \d+|7th Ave|Broadway", t.get("name", "")):
        streets.setdefault(t["name"], []).append(dict(pts=pts(way(i)), lanes=t.get("lanes"), oneway=t.get("oneway"), turn=t.get("turn:lanes")))
fp = lambda f: [dict(ring=pts(way(i))[:-1], name=t.get("name", "")) for i, (nd, t) in W.items() if f(t) and len(nd) > 3 and nd[0] == nd[-1] and inside(pts(way(i))[0])]
place = dict(frame=dict(axis_east_north=F.d.round(6).tolist(), ego_offset=EGO, note="X west, Y south, metres; 45th Street Y=-3, 42nd Street Y=242"),
             georef=dict(lonlat0=[LON0, LAT0], metres_per_degree=[KX, KY], centre_en=F.c.tolist(), south_axis_en=F.d.tolist(), west_axis_en=F.r.tolist(), x_offset=EGO),
             credit="Contains information from (c) OpenStreetMap contributors, ODbL 1.0, and NYC Open Data. This file is offered under ODbL 1.0.",
             buildings=out, walk=area("sidewalks"), plaza=area("plazas"), road=[dict(zip(("ring", "holes"), ring(p, .05))) for p in polys(road.intersection(clip)) if p.area > 4],
             trees=[q[:2] for q in nodes(lambda t: t.get("natural") == "tree")], hydrants=[p for p in (pts([F(*r["the_geom"]["coordinates"])])[0] for r in load("hydrants")) if inside(p)],
             tree_sites=[[*pts([F(*r["location"]["coordinates"])])[0], int(float(r.get("dbh") or 0)), r.get("genusspecies", "").split(" - ")[0]] for r in load("trees") if r.get("location") and r.get("tpstructure") == "Full" and inside(pts([F(*r["location"]["coordinates"])])[0])],
             signals=nodes(lambda t: t.get("highway") == "traffic_signals"), subway=nodes(lambda t: t.get("railway") == "subway_entrance"), flags=nodes(lambda t: t.get("man_made") == "flagpole"),
             post=nodes(lambda t: t.get("amenity") == "post_box"), bins=nodes(lambda t: t.get("amenity") == "waste_basket"), lamps=nodes(lambda t: t.get("highway") == "street_lamp"),
             shelters=[p for p in (pts([F(float(r["longitude"]), float(r["latitude"]))])[0] for r in load("shelters")) if inside(p)],
             benches=nodes(lambda t: t.get("amenity") == "bench"), steps=fp(lambda t: t.get("area:highway") == "steps" or t.get("highway") == "steps"), streets=streets)
json.dump(place, open(HERE + "/place.json", "w"), separators=(",", ":"))
print(src, "buildings", len(out), "tiers", sum(len(b["tiers"]) for b in out), {k: len(v) for k, v in place.items() if isinstance(v, list)})
if "-v" in sys.argv:
    for b in sorted(out, key=lambda b: b["at"][1]):
        if abs(b["at"][0]) < 110 and -330 < b["at"][1] < 420 and b["h"] > 20 or b["name"]:
            if abs(b["at"][0]) < 110 and -330 < b["at"][1] < 420: print(b["bin"], b["name"][:28] or b["st"][:16] + " " + b["no"], b["at"], "h", b["h"], "roof", b["roof"], b["src"], len(b["tiers"]), b["year"])
