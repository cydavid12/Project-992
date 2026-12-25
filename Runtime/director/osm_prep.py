"""Step 1: OpenStreetMap extract -> drivable ways cut to the place, with defaults filled in, plus the features the director uses."""
import json, math, os, re, subprocess, sys, urllib.parse, urllib.request
import numpy as np
from xml.sax.saxutils import quoteattr
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
GEO = os.environ.get("P992_GEO", os.path.join(ROOT, "cache", "geo")); OUT = os.path.join(ROOT, "cache", "director")
PLACES = json.load(open(os.path.join(HERE, "places.json")))
for _k, _v in list(PLACES.items()):                       # a part of a place: same frame, smaller area
    if isinstance(_v, dict) and "base" in _v:
        if "line" in _v:
            from shapely.geometry import MultiLineString as _M
            _c = math.cos(math.radians(_v["line"][0][0])); _s = _M([[(lo * _c, la) for la, lo in q] for q in [_v["line"], *_v.get("more", [])]]); _u = lambda r: [[x / _c, y] for x, y in r.coords]
            _q = _s.buffer(_v["strip"] / 111200, 4).simplify(2e-4); PLACES[_k] = dict(PLACES[_v["base"]], **_v, poly=_u(_q.exterior), holes=[_u(h) for h in _q.interiors], near=[_u(r) for r in (lambda n: (n.exterior, *n.interiors))(_s.buffer(_v["strip_minor"] / 111200, 4).simplify(2e-4))]); continue
        from pyproj import Transformer as _T
        _b = PLACES[_v["base"]]; _t = _T.from_crs(f"+proj=tmerc +lat_0={_b['origin'][0]} +lon_0={_b['origin'][1]} +k=1 +x_0=0 +y_0=0 +datum=WGS84 +units=m", 4326, always_xy=True); _x0, _y0, _x1, _y1 = _v["box"]
        PLACES[_k] = dict(_b, **_v, poly=[list(_t.transform(x, y)) for x, y in ((_x0, _y0), (_x1, _y0), (_x1, _y1), (_x0, _y1))])
MAIN = {"motorway", "motorway_link", "trunk", "trunk_link", "primary", "primary_link", "secondary", "secondary_link", "tertiary", "tertiary_link"}
MINOR = {"residential", "unclassified", "living_street"}


def tour_line(slug):
    """The long drive of a place from World/geo_sources.json (or Runtime/data for New York) as [(lat, lon)]."""
    if slug == "new-york":
        return [(la, lo) for c in json.load(open(os.path.join(ROOT, "Runtime", "data", "new-york", "route_real.json")))["chapters"] for lo, la in c["points_lon_lat"]]
    return [tuple(q) for c in json.load(open(os.path.join(ROOT, "World", "geo_sources.json")))["tours"][slug]["chapters"] for q in (c["start"], *c["via"], c["end"])]


for _k, _v in PLACES.items():                             # "corridor": the area is a strip of so many metres on both sides of the long drive
    if isinstance(_v, dict) and _v.get("corridor"):
        from shapely.geometry import LineString as _L
        _p = np.array(tour_line(_k)); _c = math.cos(math.radians(_p[:, 0].mean())); _q = _L(np.c_[_p[:, 1] * _c, _p[:, 0]]).buffer(_v["corridor"] / 111200, 4); _v["poly"] = [[x / _c, y] for x, y in _q.simplify(2e-4).exterior.coords]


def proj(slug):
    la, lo = PLACES[slug]["origin"]
    return f"+proj=tmerc +lat_0={la} +lon_0={lo} +k=1 +x_0=0 +y_0=0 +datum=WGS84 +units=m"      # same frame as World/geo_fetch.Frame


def fetch_overpass(slug, bb, dst):
    b = f"{bb[1]},{bb[0]},{bb[3]},{bb[2]}"
    q = f"[out:xml][timeout:120];(way[highway]({b});relation[type=restriction]({b});way[natural~'water|coastline|beach|glacier']({b});way[waterway~'river|riverbank']({b});node[highway]({b});node[tourism]({b});node[place]({b});node[natural]({b});node[historic]({b}););(._;>;);out;"
    import time
    for k, u in enumerate(["https://overpass.private.coffee/api/interpreter", "https://overpass.kumi.systems/api/interpreter"] * 2):
        try:
            b = urllib.request.urlopen(urllib.request.Request(u, urllib.parse.urlencode({"data": q}).encode(), {"User-Agent": "road-graph-builder/1"}), timeout=170).read()
            if b"</osm>" in b[-200:]: open(dst, "wb").write(b); return
        except OSError as x: print("  overpass:", x)
        time.sleep(20)
    raise SystemExit("no Overpass server answered")


def extract(slug):
    p = PLACES[slug]; d = os.path.join(OUT, slug); os.makedirs(d, exist_ok=True)
    A = np.array(p["poly"]); bb = (*A.min(0), *A.max(0)); bb = (bb[0] - .004, bb[1] - .004, bb[2] + .004, bb[3] + .004)
    f = os.path.join(d, "box.osm" if p.get("overpass") else "box.osm.pbf")
    if not os.path.exists(f):
        if p.get("overpass"):
            fetch_overpass(slug, bb, f)
        else:
            subprocess.run(["osmium", "extract", "-s", "smart", "-b", ",".join(map(str, bb)), os.path.join(GEO, "_dl", p["pbf"] + ".osm.pbf"), "-o", f, "--overwrite", "--no-progress"], check=True)
    return f


def prep(slug):
    import osmium
    from pyproj import Transformer
    from shapely.geometry import Polygon, Point
    from shapely.prepared import prep as sprep
    p = PLACES[slug]; d = os.path.join(OUT, slug); src = extract(slug)
    T = Transformer.from_crs(4326, proj(slug), always_xy=True)
    poly = sprep(Polygon(p["poly"], p.get("holes"))); near = sprep(Polygon(p["near"][0], p["near"][1:])) if "near" in p else None      # small streets only close to the drive
    kinds = MAIN | (MINOR if p.get("minor", True) else {"unclassified"})
    ways, used, rels, feats, nodes = [], {}, [], {"water": [], "coast": [], "rail": [], "points": [], "signals": [], "crossings": [], "parks": [], "beach": []}, {}
    xy = lambda ns: np.round(np.stack(T.transform([n.lon for n in ns], [n.lat for n in ns]), -1), 1).tolist()
    for o in osmium.FileProcessor(src).with_locations():
        t = dict(o.tags)
        if o.is_node():
            if t:
                hw = t.get("highway")
                nodes[o.id] = {k: t[k] for k in ("highway", "crossing", "traffic_signals:direction", "direction") if k in t}
                x = None
                if hw in ("traffic_signals", "crossing", "stop", "give_way"):
                    x = [round(v, 1) for v in T.transform(o.lon, o.lat)]
                    feats["signals" if hw == "traffic_signals" else "crossings"].append([*x, t.get("crossing", hw)])
                nm = t.get("name:en") or t.get("name")
                k = next((f"{a}={t[a]}" for a in ("tourism", "historic", "place", "leisure", "natural", "amenity", "railway") if a in t), None)
                if nm and k and (k.split("=")[0] in ("tourism", "historic", "place", "leisure", "natural") or k in ("amenity=theatre", "amenity=place_of_worship", "amenity=ferry_terminal", "railway=station")):
                    feats["points"].append([*[round(v, 1) for v in T.transform(o.lon, o.lat)], k, nm])
        elif o.is_way():
            ns = [n for n in o.nodes if n.location.valid()]
            if len(ns) < 2:
                continue
            h = t.get("highway")
            if (h in kinds or o.id in p.get("also", ())) and t.get("area") != "yes":
                if any(t.get(k) in ("no", "private", "agricultural", "forestry", "permit", "delivery") for k in ("motorcar", "motor_vehicle", "vehicle")) or (t.get("access") in ("no", "private") and t.get("motor_vehicle") not in ("yes", "designated", "permissive") and t.get("motorcar") != "yes"):
                    continue
                if t.get("surface") in ("gravel", "unpaved", "dirt", "ground", "fine_gravel", "compacted", "grass", "sand") or t.get("bridge") == "movable_closed":
                    continue
                if near is not None and h in MINOR and not any(near.contains(Point(n.lon, n.lat)) for n in ns): continue
                run = []
                pieces = []
                for n in ns:                       # cut to the area; the first node outside is kept as the boundary
                    ins = poly.contains(Point(n.lon, n.lat))
                    if ins:
                        run.append(n)
                    else:
                        if run:
                            pieces.append(run + [n])
                        run = [n]
                if len(run) > 1:
                    pieces.append(run)
                for i, r in enumerate(x for x in pieces if len(x) > 1):
                    if not any(poly.contains(Point(n.lon, n.lat)) for n in r):
                        continue
                    ways.append((o.id if i == 0 else o.id * 10 + i + 10 ** 12, t, [n.ref for n in r]))
                    for n in r:
                        used[n.ref] = (n.lon, n.lat)
            elif t.get("railway") in ("rail", "light_rail", "monorail", "subway", "tram") and t.get("service") not in ("yard", "siding", "spur") and t.get("tunnel") != "yes":
                feats["rail"].append({"kind": t["railway"], "name": t.get("name"), "bridge": t.get("bridge") not in (None, "no"), "layer": t.get("layer"), "xy": xy(ns)})
            elif t.get("natural") == "coastline":
                feats["coast"].append(xy(ns))
            elif t.get("natural") in ("water", "beach", "glacier") or t.get("waterway") in ("river", "riverbank") or t.get("leisure") == "park":
                feats["beach" if t.get("natural") == "beach" else "parks" if "leisure" in t else "water"].append(xy(ns))
            nm = t.get("name:en") or t.get("name")
            if nm and h is None and any(k in t for k in ("tourism", "historic", "leisure")) and "building:part" not in t:
                k = next(k for k in ("tourism", "historic", "leisure") if k in t)
                c = np.mean(xy(ns), 0)
                feats["points"].append([round(float(c[0]), 1), round(float(c[1]), 1), f"{k}={t[k]}", nm])
        elif o.is_relation() and t.get("type") == "restriction":
            ex = t.get("except", "")
            if "motorcar" not in ex and (t.get("restriction") or t.get("restriction:motorcar")):
                rels.append((o.id, t, [(m.type, m.ref, m.role) for m in o.members]))
    ids = {w[0] for w in ways}
    sp = p["speeds"]
    with open(os.path.join(d, "roads.osm"), "w") as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n<osm version="0.6">\n')
        for i, (lo, la) in used.items():
            tg = "".join(f"<tag k={quoteattr(k)} v={quoteattr(v)}/>" for k, v in nodes.get(i, {}).items() if k != "crossing")
            f.write(f'<node id="{i}" lat="{la:.7f}" lon="{lo:.7f}" version="1">{tg}</node>\n')
        for i, t, r in ways:
            t = dict(t); h = t["highway"]
            t = {k: v for k, v in t.items() if k.split(":")[0] in ("highway", "oneway", "lanes", "maxspeed", "turn", "name", "ref", "bridge", "tunnel", "layer", "junction", "width")}
            if "name:en" in t: t["name"] = t["name:en"]
            t = {k: v for k, v in t.items() if not k.startswith("name:") and "conditional" not in k and not k.startswith("maxspeed:")}
            if not re.match(r"^\d+( ?mph)?$", t.get("maxspeed", "")):
                t["maxspeed"] = str(sp.get(h, sp.get(h.replace("_link", ""), 50) * (0.7 if h.endswith("_link") else 1)))
                t["maxspeed"] = str(int(float(t["maxspeed"])))
            t["p992way"] = str(i)
            f.write(f'<way id="{i}" version="1">' + "".join(f'<nd ref="{n}"/>' for n in r) + "".join(f"<tag k={quoteattr(k)} v={quoteattr(v)}/>" for k, v in t.items()) + "</way>\n")
        n = 0
        for i, t, m in rels:
            if all(ref in ids for ty, ref, ro in m if ty == "w") and all(ref in used for ty, ref, ro in m if ty == "n"):
                n += 1
                f.write(f'<relation id="{i}" version="1">' + "".join(f'<member type="{ {"w": "way", "n": "node", "r": "relation"}[ty]}" ref="{ref}" role={quoteattr(ro)}/>' for ty, ref, ro in m) + "".join(f"<tag k={quoteattr(k)} v={quoteattr(v)}/>" for k, v in t.items()) + "</relation>\n")
        f.write("</osm>\n")
    json.dump(feats, open(os.path.join(d, "features.json"), "w"))
    print(slug, len(ways), "ways", n, "restrictions", {k: len(v) for k, v in feats.items()})


def net(slug):
    p = PLACES[slug]; d = os.path.join(OUT, slug)
    c = ["netconvert", "--osm-files", f"{d}/roads.osm", "-o", f"{d}/net.xml", "--proj", proj(slug), "--offset.disable-normalization",
         "--junctions.join", "--junctions.join-dist", "14", "--junctions.join-same", "3", "--tls.guess-signals", "--tls.guess-signals.dist", "30", "--tls.join", "--tls.join-dist", "25", "--tls.discard-simple",
         "--roundabouts.guess", "--ramps.guess", "--no-turnarounds", "--no-turnarounds.tls", "--geometry.remove", "--geometry.min-dist", "0.5", "--geometry.avoid-overlap",
         "--osm.turn-lanes", "--osm.all-attributes", "--osm.extra-attributes", "bridge,tunnel,layer,ref,p992way,highway", "--output.street-names", "--output.original-names",
         "--junctions.internal-link-detail", "14", "--junctions.corner-detail", "4", "--junctions.scurve-stretch", "1.0", "--default.junctions.radius", "7", "--junctions.small-radius", "3",
         "--tls.cycle.time", str(p["cycle"]), "--tls.yellow.time", "4", "--tls.allred.time", "2", "--tls.left-green.time", "10", "--default.lanewidth", "3.3",
         "--remove-edges.isolated", "--keep-edges.by-vclass", "passenger", "--no-warnings"]
    if p.get("left"):
        c.append("--lefthand"); i = c.index("--junctions.join-same"); del c[i:i + 2]        # netconvert 1.29 crashes on the two together
    r = subprocess.run(c, capture_output=True, text=True)
    if r.returncode: raise SystemExit(f"netconvert {r.returncode}: " + "\n".join(l for l in r.stderr.splitlines() if not l.startswith("Warning"))[-600:])


if __name__ == "__main__":
    for s in sys.argv[1:]:
        prep(s); net(s)
