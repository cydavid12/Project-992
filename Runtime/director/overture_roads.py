"""Roads from Overture Maps (ODbL, mostly OpenStreetMap) where no small OpenStreetMap extract can be reached: writes roads.osm and features.json.  python3 overture_roads.py iceland"""
import json, os, sys
import numpy as np
from osm_prep import OUT, PLACES, ROOT, proj, MAIN, MINOR, net
sys.path.insert(0, os.path.join(ROOT, "World"))


def run(slug):
    import geo_fetch as G
    from pyproj import Transformer
    from shapely import from_wkb
    from shapely.geometry import Polygon, Point
    from shapely.prepared import prep
    from xml.sax.saxutils import quoteattr
    p = PLACES[slug]; A = np.array(p["poly"]); bb = (*A.min(0), *A.max(0)); T = Transformer.from_crs(4326, proj(slug), always_xy=True); area = prep(Polygon(p["poly"])); d = f"{OUT}/{slug}"; os.makedirs(d, exist_ok=True)
    kinds = (MAIN | (MINOR if p.get("minor", True) else {"unclassified"})) ; nodes, ways = {}, []
    nid = lambda x, y: nodes.setdefault((round(x, 7), round(y, 7)), len(nodes) + 1)
    for s in G.overture("transportation", "segment", bb, ["subtype", "class", "names", "access_restrictions", "speed_limits", "road_flags", "road_surface", "routes", "sources"]):
        if s["subtype"] != "road" or s["class"] not in kinds: continue
        if any((r.get("value") if isinstance(r, dict) else r) in ("gravel", "unpaved", "dirt") for r in s.get("road_surface") or []): continue
        fl = {v for r in s.get("road_flags") or [] for v in r.get("values") or []}; ow = 0; shut = False
        for r in s.get("access_restrictions") or []:
            w = r.get("when") or {}
            if r.get("access_type") == "denied" and not r.get("between"):
                if w.get("heading") == "backward" and not w.get("mode"): ow = 1
                elif w.get("heading") == "forward" and not w.get("mode"): ow = -1
                elif not any(w.values()): shut = True
        if shut: continue
        xy = [(x, y) for x, y, *_ in from_wkb(s["geometry"]).coords]; runs, run_ = [], []
        for q in xy:
            if area.contains(Point(q)): run_.append(q)
            else:
                if run_: runs.append(run_ + [q])
                run_ = [q]
        if len(run_) > 1: runs.append(run_)
        sp = next((r["max_speed"] for r in s.get("speed_limits") or [] if r.get("max_speed")), None); ref = next((r.get("ref") for r in s.get("routes") or [] if r.get("ref")), None); rid = next((r.get("record_id") for r in s.get("sources") or [] if r.get("record_id")), None) or "0"
        oid = int("".join(c for c in rid.split("@")[0] if c.isdigit()) or 0); k = s["class"] + ("_link" if "is_link" in fl and s["class"] in ("motorway", "trunk", "primary", "secondary", "tertiary") else "")
        t = dict(highway=k, name=(s.get("names") or {}).get("primary") or ref or "", maxspeed=str(int(sp["value"] * (1.609 if sp.get("unit") == "mph" else 1))) if sp else str(p["speeds"].get(k, 60)), p992way=str(oid))
        if ow: t["oneway"] = "yes"
        if "is_bridge" in fl: t.update(bridge="yes", layer="1")
        if "is_tunnel" in fl: t.update(tunnel="yes", layer="-1")
        for r in runs:
            if len(r) > 1: ways.append(([nid(*q) for q in (r[::-1] if ow < 0 else r)], t))
    with open(f"{d}/roads.osm", "w") as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n<osm version="0.6">\n' + "".join(f'<node id="{i}" lat="{y:.7f}" lon="{x:.7f}" version="1"/>\n' for (x, y), i in nodes.items()))
        for i, (n, t) in enumerate(ways, 1): f.write(f'<way id="{i}" version="1">' + "".join(f'<nd ref="{k}"/>' for k in n) + "".join(f"<tag k={quoteattr(k)} v={quoteattr(v)}/>" for k, v in t.items()) + "</way>\n")
        f.write("</osm>\n")
    F = {"water": [], "coast": [], "rail": [], "points": [], "signals": [], "crossings": [], "parks": [], "beach": []}; loc = lambda c: np.round(np.stack(T.transform(*np.array(c)[:, :2].T), -1), 1).tolist()
    for w in G.overture("base", "water", bb, ["subtype", "class", "names"]):
        g = from_wkb(w["geometry"])
        for q in getattr(g, "geoms", [g]):
            if q.geom_type == "Polygon" and q.area > 2e-6: F["water"].append(loc(q.exterior.coords))
            elif q.geom_type == "LineString" and w["subtype"] in ("river",): F["water"].append(loc(q.coords))
            if q.geom_type == "Point" and w["class"] == "waterfall" and w["names"]: F["points"].append([*loc([q.coords[0]])[0], "natural=waterfall", w["names"]["primary"]])
    for w in G.overture("base", "land", bb, ["subtype", "class", "names"]):
        if w["names"] and w["class"] in ("peak", "volcano", "cape", "beach", "glacier", "cliff"):
            c = from_wkb(w["geometry"]).centroid; F["points"].append([*loc([(c.x, c.y)])[0], "natural=peak", w["names"]["primary"]])
    for w in G.overture("divisions", "division", bb, ["names", "subtype"]):
        c = from_wkb(w["geometry"]).centroid
        if w["names"]: F["points"].append([*loc([(c.x, c.y)])[0], "place=town", w["names"]["primary"]])
    json.dump(F, open(f"{d}/features.json", "w")); print(slug, len(ways), "ways", len(nodes), "nodes", {k: len(v) for k, v in F.items()}); net(slug)


if __name__ == "__main__":
    for s in sys.argv[1:]: run(s)
