"""Roads from Overture Maps (ODbL, mostly OpenStreetMap) where no small OpenStreetMap extract can be reached: writes roads.osm and features.json.  python3 overture_roads.py iceland"""
import collections, json, os, sys
import numpy as np
from osm_prep import HERE, OUT, PLACES, ROOT, proj, MAIN, MINOR, net
sys.path.insert(0, os.path.join(ROOT, "World"))


def bucket(theme, typ, bb, columns):
    """The same rows as geo_fetch.overture, but read from the public bucket alone (no catalogue host): the footers of all files say which one holds the area."""
    import concurrent.futures as cf, io, re, urllib.request
    import geo_fetch as G, pyarrow.parquet as pq
    B = "https://overturemaps-us-west-2.s3.amazonaws.com"; L = lambda q: re.findall(r"<(?:Key|Prefix)>([^<]+)</", urllib.request.urlopen(f"{B}/?list-type=2&{q}", timeout=60).read().decode()); rel = G.SRC["overture"]["release"]
    if f"release/{rel}/" not in (R := L("prefix=release/&delimiter=/")): rel = sorted(R)[-1].split("/")[1]; print("note: Overture release", rel)
    def one(k):
        f = pq.ParquetFile(io.BufferedReader(G.HttpFile(f"{B}/{k}"), 1 << 20)); names = [f.schema.column(i).path for i in range(len(f.schema))]; ix = {c: names.index(f"bbox.{c}") for c in ("xmin", "xmax", "ymin", "ymax")}; got = []
        for g in range(f.metadata.num_row_groups):
            s = {c: f.metadata.row_group(g).column(i).statistics for c, i in ix.items()}
            if s["xmin"].min > bb[2] or s["xmax"].max < bb[0] or s["ymin"].min > bb[3] or s["ymax"].max < bb[1]: continue
            got += [r for r in f.read_row_group(g, columns=["geometry", "bbox", *columns]).to_pylist() if r["bbox"]["xmin"] < bb[2] and r["bbox"]["xmax"] > bb[0] and r["bbox"]["ymin"] < bb[3] and r["bbox"]["ymax"] > bb[1]]
        return got
    with cf.ThreadPoolExecutor(8) as ex: return [r for q in ex.map(one, [k for k in L(f"prefix=release/{rel}/theme={theme}/type={typ}/") if k.endswith(".parquet")]) for r in q]


LANES = dict(motorway=3, trunk=3, primary=2, secondary=2)      # per direction, where nothing better is known


def known_lanes(slug):
    """Overture leaves out how many lanes a road has. The published drive knows it for its own roads (`lane_room` has one entry per lane): the usual number for each OpenStreetMap way, and per street name for the rest of that street."""
    f = f"{HERE}/paths/{slug}.json"; W, N = collections.defaultdict(list), collections.defaultdict(list)
    if not os.path.exists(f): return {}, {}
    P = json.load(open(f)); S = P["streets"]
    for w, m, r in zip(P["osm_ways"], P["edge_from_m"], P["lane_room"]):
        W[w].append(len(r)); n = [x["street"] for x in S if x["from_m"] <= m + 1]; N[n[-1] if n else ""].append(len(r))
    usual = lambda q: {k: sorted(v)[(len(v) - 1) // 2] for k, v in q.items() if k}
    return usual(W), usual(N)


def run(slug):
    import geo_fetch as G
    from pyproj import Transformer
    from shapely import from_wkb
    from shapely.geometry import Polygon, Point
    from shapely.prepared import prep
    from xml.sax.saxutils import quoteattr
    p = PLACES[slug]; A = np.array(p["poly"]); bb = (*A.min(0), *A.max(0)); T = Transformer.from_crs(4326, proj(slug), always_xy=True); area = prep(Polygon(p["poly"])); d = f"{OUT}/{slug}"; os.makedirs(d, exist_ok=True)
    kinds = (MAIN | (MINOR if p.get("minor", True) else {"unclassified"})) ; nodes, ways = {}, []
    wayl, namel = known_lanes(slug); nid = lambda x, y: nodes.setdefault((round(x, 7), round(y, 7)), len(nodes) + 1)
    for s in bucket("transportation", "segment", bb, ["subtype", "class", "names", "access_restrictions", "speed_limits", "road_flags", "road_surface", "routes", "sources"]):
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
        n = wayl.get(oid) or namel.get(t["name"]) or (1 if k.endswith("_link") else LANES.get(k, 1))
        t["lanes"] = str(n if ow else 2 * n)
        if "is_bridge" in fl: t.update(bridge="yes", layer="1")
        if "is_tunnel" in fl: t.update(tunnel="yes", layer="-1")
        for r in runs:
            if len(r) > 1: ways.append(([nid(*q) for q in (r[::-1] if ow < 0 else r)], t))
    lamps = {}                                                # traffic lights sit on a corner of the way they belong to, to the last digit or nearly so
    for r in bucket("base", "infrastructure", bb, ["class", "source_tags"]):
        if r["class"] == "traffic_signals" or dict(r["source_tags"] or []).get("highway") == "traffic_signals":
            c = from_wkb(r["geometry"]).centroid; lamps[(c.x, c.y)] = 1
    from scipy.spatial import cKDTree
    K = list(nodes); c = np.cos(np.radians(bb[1])); D, I = cKDTree(np.array(K) * [c, 1]).query(np.array(list(lamps) or [(0, 0)]) * [c, 1]); lit = {nodes[K[i]] for d_, i in zip(D, I) if d_ * 111200 < 3.0}; print(len(lamps), "traffic lights,", len(lit), "on the roads")
    with open(f"{d}/roads.osm", "w") as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n<osm version="0.6">\n' + "".join(f'<node id="{i}" lat="{y:.7f}" lon="{x:.7f}" version="1">' + ('<tag k="highway" v="traffic_signals"/>' if i in lit else "") + '</node>\n' for (x, y), i in nodes.items()))
        for i, (n, t) in enumerate(ways, 1): f.write(f'<way id="{i}" version="1">' + "".join(f'<nd ref="{k}"/>' for k in n) + "".join(f"<tag k={quoteattr(k)} v={quoteattr(v)}/>" for k, v in t.items()) + "</way>\n")
        f.write("</osm>\n")
    sig = [[round(float(v), 1) for v in T.transform(*q)] + ["traffic_signals"] for q in lamps]; F = {"water": [], "coast": [], "rail": [], "points": [], "signals": sig, "crossings": [], "parks": [], "beach": []}; loc = lambda c: np.round(np.stack(T.transform(*np.array(c)[:, :2].T), -1), 1).tolist()
    for w in bucket("base", "water", bb, ["subtype", "class", "names"]):
        g = from_wkb(w["geometry"])
        for q in getattr(g, "geoms", [g]):
            if q.geom_type == "Polygon" and q.area > 2e-6: F["water"].append(loc(q.exterior.coords))
            elif q.geom_type == "LineString" and w["subtype"] in ("river",): F["water"].append(loc(q.coords))
            if q.geom_type == "Point" and w["class"] == "waterfall" and w["names"]: F["points"].append([*loc([q.coords[0]])[0], "natural=waterfall", w["names"]["primary"]])
    for w in bucket("base", "land", bb, ["subtype", "class", "names"]):
        if w["names"] and w["class"] in ("peak", "volcano", "cape", "beach", "glacier", "cliff"):
            c = from_wkb(w["geometry"]).centroid; F["points"].append([*loc([(c.x, c.y)])[0], "natural=peak", w["names"]["primary"]])
    for w in bucket("divisions", "division", bb, ["names", "subtype"]):
        c = from_wkb(w["geometry"]).centroid
        if w["names"]: F["points"].append([*loc([(c.x, c.y)])[0], "place=town", w["names"]["primary"]])
    json.dump(F, open(f"{d}/features.json", "w")); print(slug, len(ways), "ways", len(nodes), "nodes", {k: len(v) for k, v in F.items()}); net(slug)


if __name__ == "__main__":
    for s in sys.argv[1:]: run(s)
