"""Open geodata of Manhattan in the factory's form (called by Runtime/worldgen/wg_import.py): cache/geo/wg-new-york/.

Buildings: NYC Open Data footprints with surveyed roof heights and years, building class from PLUTO; stepped volumes from Runtime/data/new-york/place.json (Times Square) and
from OpenStreetMap building parts elsewhere. Kerb line: NYC roadbed polygons. Terrain: USGS 1 m lidar. Roads, one-way directions, lanes: OpenStreetMap. Route: route_real.json.
"""
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request

import numpy as np
from shapely import make_valid
from shapely.geometry import Polygon, box
from shapely.ops import unary_union
from shapely.strtree import STRtree

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
DATA = os.path.join(ROOT, "Runtime", "data", "new-york")
RAW = os.path.join(ROOT, "cache", "new-york", "city")
SODA = "https://data.cityofnewyork.us/resource/%s.json?"
FT = .3048
CREDIT = "City of New York (NYC Open Data): building footprints, planimetrics, PLUTO, tree map"


def soda(name, i, where, select=None, page=50000):
    """One layer, all pages, kept in cache/new-york/city/<name>.json."""
    p = os.path.join(RAW, name + ".json")
    if not os.path.exists(p):
        os.makedirs(RAW, exist_ok=True)
        out = []
        while True:
            q = {"$limit": page, "$offset": len(out), "$where": where, "$order": ":id", **({"$select": select} if select else {})}
            for k in range(5):
                try:
                    r = json.load(urllib.request.urlopen(urllib.request.Request(SODA % i + urllib.parse.urlencode(q), headers={"User-Agent": "open-geodata-fetch/1.0"}), timeout=300))
                    break
                except Exception:
                    if k == 4:
                        raise
                    time.sleep(3 * 2 ** k)
            out += r
            if len(r) < page:
                break
        json.dump(out, open(p, "w"))
    return json.load(open(p))


def polys(g):
    g = g if g.is_valid else make_valid(g)
    return [g] if g.geom_type == "Polygon" else [p for p in getattr(g, "geoms", []) if p.geom_type == "Polygon"]


def shapes(fr, g):
    """GeoJSON (multi)polygon -> shapely polygons in local metres."""
    r = []
    for p in (g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]):
        q = [fr.xy(*np.array(l, float)[:, :2].T) for l in p]
        r += polys(Polygon(q[0], [h for h in q[1:] if len(h) > 3]))
    return r


def metres(s):
    m = re.match(r"\s*([\d.]+)\s*(ft|')?", s or "")
    return float(m.group(1)) * (FT if m.group(2) else 1.) if m else None


def tall(t):
    h, m = metres(t.get("height")), metres(t.get("min_height"))
    if h is None and t.get("building:levels"):
        h = 3.6 * metres(t["building:levels"]) + 1.5
    if m is None and t.get("building:min_level"):
        m = 3.6 * metres(t["building:min_level"])
    return h, m or 0.


def stacked(t):
    """Volumes drawn inside each other from the ground up become volumes that stand on each other."""
    out = []
    for p, h, z, k in t:
        for q, h2, z2, _ in t:
            if q is not p and h2 < h - .3 and h2 > z and z2 <= z + .3 and p.intersection(q).area > .8 * p.area and q.area > p.area:
                z = h2
        out.append((p, h, z, k))
    return out


def buildings(fr, bx, where, areas):
    """Every building one record, or one record per step of its volume (part_of = the city's building number)."""
    sys.path.insert(0, DATA)
    from place_loader import Street
    st = Street()
    known = {b["bin"]: b for b in st.buildings}
    lots = {}
    for r in soda("pluto", "64uk-42ks", "borocode=1", "bbl,bldgclass,landuse,numfloors,yearbuilt,address"):
        lots[str(int(float(r["bbl"])))] = r
    parts = []
    for a in areas:
        if "building:part" in a["tags"]:
            h, m = tall(a["tags"])
            if h and h > m + .3:
                parts += [(p, a, h, m) for p in polys(Polygon(a["rings"][0], [q for q in a["rings"][1:] if len(q) > 3])) if p.area > 3]
    tree = STRtree([p[0] for p in parts])
    out, how = [], {}
    for r in soda("buildings", "5zhs-2jue", where % "the_geom", "the_geom,bin,base_bbl,mappluto_bbl,height_roof,ground_elevation,construction_year,feature_code"):
        if "the_geom" not in r:
            continue
        ps = shapes(fr, r["the_geom"])
        if not ps:
            continue
        foot = max(ps, key=lambda p: p.area)
        h0 = float(r.get("height_roof") or 0) * FT
        if foot.area < 9 or not box(*bx).contains(foot.centroid) or r.get("feature_code") in ("5110",):      # 5110: garage sheds
            continue
        lot = lots.get(r.get("mappluto_bbl") or "") or lots.get(r.get("base_bbl") or "") or {}
        fl = int(float(lot.get("numfloors") or 0)) or None
        src = "height"
        if h0 < 2.5:
            h0, src = (fl * 3.4, "floors") if fl else (None, None)
        i = "nyc" + r["bin"]
        x = {"bin": r["bin"], "class": lot.get("bldgclass") or "", "use": lot.get("landuse") or "", "year": int(float(r.get("construction_year") or lot.get("yearbuilt") or 0)), "lot_floors": fl, "address": lot.get("address")}
        rec = lambda i, p, h, m, **k: {"id": i, "ref": "", "source": "NYC Open Data", "name": None, "kind": "building", "rings": [np.round(q.coords, 2)[:, :2].tolist() for q in (p.exterior, *p.interiors)], "ground": [0., 0.], "height": h,
                                       "height_from": src, "min_height": m or None, "floors": None, "roof": None, "facade": None, "colour": None, "part_of": None, "has_parts": False, "extra": x, **k}
        tiers = []
        k = known.get(r["bin"])
        o = st.layout.get("overrides", {}).get(r["bin"]) if k else None
        if k:
            x["name"] = k["name"]
            x["look"] = st.layout["building_styles"].get(r["bin"], {}).get("style")
            for t in o or k["tiers"]:
                e = lambda q: st.to_en(np.array(q))                      # the same origin as the district: checked in run()
                tiers += [(p, t["z1"], t["z0"], t) for p in polys(Polygon(e(t["ring"]), [e(q) for q in t["holes"]])) if p.area > 3]
            how["times-square"] = how.get("times-square", 0) + 1
        else:
            m = [parts[j] for j in tree.query(foot) if parts[j][0].intersection(foot).area > .6 * parts[j][0].area]
            low = [p for p in m if p[3] < 6]
            if m and low and sum(p[0].area for p in low) > .6 * foot.area and max(p[2] for p in m) > .7 * (h0 or 0):
                tiers = [(p, h, z, {"mat": a["tags"].get("building:material", ""), "roof": a["tags"].get("roof:shape", ""), "col": a["tags"].get("building:colour", "")}) for p, a, h, z in m]
                how["map parts"] = how.get("map parts", 0) + 1
        if len(tiers) < 2 and h0 and h0 > 44 and foot.area > 380 and 1915 < x["year"] < 1962:      # zoning law of 1916: the tower steps back. Heights of the steps are ours
            z, p = 0., tiers[0][0] if tiers else foot
            x["steps"] = "estimated"
            tiers = []
            for f, d in ((min(.62, max(.4, 38 / h0)), 3.2), (.8, 3.4), (1., 0)):
                tiers.append((p, h0 * f, z, {}))
                z = h0 * f
                q = max(polys(p.buffer(-d, join_style=2)), key=lambda q: q.area, default=None)
                if q is None or q.area < 170:
                    tiers[-1] = (p, h0, tiers[-1][2], {})
                    break
                p = q
            how["steps estimated"] = how.get("steps estimated", 0) + 1
        if len(tiers) > 1:
            x["top"] = max(t[1] for t in tiers)
            gap = foot.difference(unary_union([t[0].buffer(.05) for t in tiers if t[2] < 6]))
            for p in polys(gap.buffer(-.8).buffer(.8)):                  # the map draws only raised parts here: the house still stands on the ground
                if p.area > 25:
                    z = [t[2] for t in tiers if t[2] >= 6 and t[0].intersection(p).area > 2]
                    tiers.append((p, min(z) if z else min(t[1] for t in tiers), 0., {}))
                    how["ground floors closed"] = how.get("ground floors closed", 0) + 1
            tiers = stacked(tiers)
            for n, (p, h, z, t) in enumerate(sorted(tiers, key=lambda q: -q[1])):
                out.append(rec(f"{i}.{n}", p, h, z, part_of=i))
        else:
            out.append(rec(i, foot, tiers[0][1] if tiers and tiers[0][1] else h0, 0))
            how["one volume"] = how.get("one volume", 0) + 1
    print("buildings", len(out), "records;", how, flush=True)
    return out


def route(fr, terrain, G):
    r = json.load(open(os.path.join(DATA, "route_real.json")))
    q = []
    for c in r["chapters"]:
        p = fr.xy(*np.array(c["points_lon_lat"]).T)
        q += [a for a in p.tolist() if not q or np.hypot(a[0] - q[-1][0], a[1] - q[-1][1]) > .5]
    xy = G.resample(np.array(q), 5.0, 4.0)
    return {"xyz": np.c_[xy, G.sample(terrain, xy)].round(3).tolist(), "step": 5.0, "length": r["length_m"], "chapters": [{k: c[k] for k in ("id", "title", "start_m", "length_m")} for c in r["chapters"]],
            "direction": "route_real.json", "traffic_side": "right", "osm_ways": []}


def run(D):
    import geo_fetch as G
    import geo_places as P
    slug = D["geo_slug"]
    G.SRC["places"][slug] = {k: D[k] for k in ("origin", "credits")}
    G.SRC["licences"]["nyc"] = {"name": "NYC Open Data terms", "page": "https://opendata.cityofnewyork.us/overview/#termsofuse", "credit": CREDIT}
    fr = G.Frame(*D["origin"])
    for k, u in D["sources"].items():
        P.fetched(k, u)
    dl = os.path.join(G.CACHE, "_dl")
    near = G.grid(fr, [os.path.join(dl, k) for k in D["near_files"]], tuple(D["near_box"]), D["near_step"], nodata_to=0, clamp_nodata=(-20, 500))
    nodes, ways, areas = G.osm(os.path.join(dl, D["osm"]), fr, tuple(D["box"]))
    roads = G.roads_from(ways)
    lines, ar, pts = G.split(nodes, ways, areas)
    lo0, la0, lo1, la1 = fr.bbox(tuple(D["box"]))
    where = f"intersects(%s,'MULTIPOLYGON((({lo0} {la0},{lo1} {la0},{lo1} {la1},{lo0} {la1},{lo0} {la0})))')"
    b = buildings(fr, D["box"], where, areas)
    P.fill_heights(b, lambda x: D["default_height"])
    for x in b:
        z = G.sample(near, np.array(x["rings"][0]))
        x["ground"] = [float(z.min()), float(z.max())]
    bed = [p for r in soda("roadbed", "i36f-5ih7", where % "the_geom", "the_geom") if "the_geom" in r for p in shapes(fr, r["the_geom"])]
    rings = [[np.round(q.coords, 2)[:, :2].tolist() for q in (p.exterior, *p.interiors)] for p in bed if p.area > 4]
    tr = [{"xy": fr.xy(*r["location"]["coordinates"]).round(2).tolist(), "species": r.get("genusspecies", ""), "dbh": float(r.get("dbh") or 0) * .0254} for r in
          soda("trees", "hn5i-inap", where % "location", "location,genusspecies,dbh,tpstructure") if "location" in r and r.get("tpstructure", "Full") == "Full"]
    hy = [fr.xy(*r["the_geom"]["coordinates"]).round(2).tolist() for r in soda("hydrants", "5bgh-vtsn", where % "the_geom", "the_geom") if "the_geom" in r]
    G.write(slug, fr, route(fr, near, G), [near], b, roads, P.water_of(ar), lines, ar, pts, extra={"sea_level": 0.0, "half_width": 6.5, "lane_offset": 0.0, "roadbed": rings, "trees": tr, "hydrants": hy})
    print("roadbed", len(rings), "trees", len(tr), "hydrants", len(hy))
