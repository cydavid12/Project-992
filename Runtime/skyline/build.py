#!/usr/bin/env python3
"""Far Miami towers: map footprints (OpenStreetMap, ODbL) joined to the laser roofs in Runtime/data/lidar.

    python3 Runtime/skyline/build.py           # uses cache/ways.json.gz if it is already there
    python3 Runtime/skyline/build.py --fetch   # ask Overpass again

Writes pack.bin, tex/*.png and meta.json. Names from the map are not stored.
"""
import gzip
import json
import math
import os
import struct
import time
import urllib.request
import zlib

import numpy as np
import shapely
from PIL import Image
from scipy.ndimage import gaussian_filter, zoom
from shapely.geometry import LineString, Point, Polygon
from shapely.geometry.polygon import orient as orient_poly
from shapely.strtree import STRtree

import frame

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
CACHE = os.path.join(HERE, "cache")
TEX = os.path.join(HERE, "tex")
GROUND = 1.4          # NAVD88 metres the walls stand on; the scan's roofs are absolute
REACH = 9000.0
MIN_H = 35.0
MAX_SOLID = 320.0     # nothing in this city is a kilometre tall; a bad tag stops here
SERVERS = [
    "https://overpass.openstreetmap.fr/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
]
KEEP_TAGS = ("height", "min_height", "building:levels", "building:min_level", "building", "building:part", "building:material", "building:colour")
# Hand shapes at the real places. The kind is ours; the lot and the height come from the map and the scan.
MARKS = [
    ("lantern", -2769.2, 377.7, 78.0),     # east, north, height used only when the map is silent
    ("braced", -2799.2, 843.0, 213.0),
    ("steps", None, None, 191.0),
    ("sail", None, None, 228.0),
    ("spire", None, None, 183.0),
    ("wedge", None, None, 224.0),
]
MARK_LL = {
    "steps": (-80.19105, 25.77158),
    "sail": (-80.18955, 25.77015),
    "spire": (-80.18755, 25.77190),
    "wedge": (-80.19355, 25.76370),
}


def seed_of(i):
    x = (int(i) * 2246822519) & 0xFFFFFFFF
    x ^= x >> 16
    return (x % 100000) / 100.0


def roll(i, salt):
    x = (int(i) * 374761393 + int(salt) * 668265263) & 0xFFFFFFFF
    x = (x ^ (x >> 13)) * 1274126177 & 0xFFFFFFFF
    return (x & 0xFFFFFF) / 16777215.0


def num(s):
    if s is None:
        return None
    t = str(s).strip().lower().replace(",", ".")
    feet = t.endswith("ft") or t.endswith("'") or t.endswith("feet")
    for suf in ("meters", "meter", "feet", "ft", "m", "'", "~"):
        if t.endswith(suf):
            t = t[: -len(suf)].strip()
    t = t.split()[0] if t.split() else t
    try:
        v = float(t)
    except ValueError:
        return None
    return v * 0.3048 if feet else v


def metres(tags, kind_hint):
    """Height above the pavement, and the bottom of this volume. Levels are a fallback, not a guess of style."""
    h = num(tags.get("height"))
    levels = num(tags.get("building:levels"))
    if h is None and levels:
        h = levels * (3.15 if kind_hint == "balcony" else 3.75)
    if h is None:
        return None, 0.0
    mh = num(tags.get("min_height"))
    if mh is None:
        ml = num(tags.get("building:min_level"))
        mh = (ml or 0.0) * 3.2
    return h, mh or 0.0


def kind_of(tags, east, osm_id):
    mat = (tags.get("building:material") or "").lower()
    use = (tags.get("building") or "").lower()
    col = (tags.get("building:colour") or "").lower()
    if "glass" in mat or col in ("blue", "green", "grey", "gray", "silver"):
        return "glass"
    if mat in ("stone", "brick", "limestone", "masonry"):
        return "stone"
    if mat == "concrete" and use not in ("apartments", "residential", "condo"):
        return "frame"
    if use in ("apartments", "residential", "condominium", "dormitory"):
        return "balcony"
    if use in ("public", "government", "civic", "church"):
        return "stone"
    if use in ("office", "commercial", "hotel") and east < 400:
        return "glass"
    if use == "hotel":
        return "balcony"
    r = roll(osm_id, 3)
    return "glass" if r < 0.34 else "balcony" if r < 0.78 else "frame"


STYLE = {"glass": 0, "balcony": 1, "stone": 2, "frame": 3, "podium": 4, "louvre": 5, "roof": 6, "white": 7, "lamp": 8, "glow": 9}


def route_line():
    d = json.load(open(os.path.join(ROOT, "Runtime/director/paths/miami.json")))
    line = np.asarray(d["line"], float)
    step = float(d["step_m"])
    streets = d["streets"]
    en = np.stack([line[:, 0], -line[:, 2]], 1)
    return {"g": line, "step": step, "en": en, "streets": streets, "ls": LineString(en[::4])}


def street_at(rd, m):
    name = ""
    for s in rd["streets"]:
        if s["from_m"] <= m:
            name = s["street"] or ""
    return name


def at_m(rd, m):
    i = m / rd["step"]
    i0 = int(min(max(i, 0), len(rd["g"]) - 2))
    f = i - i0
    p = rd["g"][i0] * (1 - f) + rd["g"][i0 + 1] * f
    j0, j1 = max(0, i0 - 3), min(len(rd["g"]) - 1, i0 + 4)
    d = rd["g"][j1] - rd["g"][j0]
    return p, d[0], d[2]


# ---------------------------------------------------------------- fetch
def _overpass(q):
    last = None
    for attempt in range(6):
        url = SERVERS[attempt % len(SERVERS)]
        try:
            req = urllib.request.Request(url, data=q.encode(), headers={"User-Agent": "p992-skyline/1.0 (ODbL attribution)"})
            with urllib.request.urlopen(req, timeout=80) as r:
                return json.load(r)
        except Exception as e:
            last = e
            print("  overpass", type(e).__name__, url, flush=True)
            time.sleep(8 + attempt * 6)
    raise RuntimeError("overpass: %s" % last)


def _tile_queries(rd):
    en = rd["en"]
    pad = REACH + 400
    x0, y0 = en.min(0) - pad
    x1, y1 = en.max(0) + pad
    lon0, lat0 = frame.ll(x0, y0)
    lon1, lat1 = frame.ll(x1, y1)
    if lon0 > lon1:
        lon0, lon1 = lon1, lon0
    if lat0 > lat1:
        lat0, lat1 = lat1, lat0
    out = []
    lat = lat0
    while lat < lat1 - 1e-6:
        lon = lon0
        lat2 = min(lat + 0.034, lat1)
        while lon < lon1 - 1e-6:
            lon2 = min(lon + 0.040, lon1)
            c = np.asarray(frame.en((lon + lon2) / 2.0, (lat + lat2) / 2.0), float).reshape(2)
            if ((rd["en"][:, 0] - c[0]) ** 2 + (rd["en"][:, 1] - c[1]) ** 2).min() < (REACH + 1800) ** 2:
                out.append((round(lat, 5), round(lon, 5), round(lat2, 5), round(lon2, 5)))
            lon = lon2
        lat = lat2
    return out


Q = """[out:json][timeout:55];
(
  way["building"]["height"]({s},{w},{n},{e});
  way["building:part"]["height"]({s},{w},{n},{e});
  way["building"]["building:levels"]({s},{w},{n},{e});
  way["building:part"]["building:levels"]({s},{w},{n},{e});
);
out tags geom;
"""


def _tile_path(s, w, n, e):
    # a dash in a number would look like a flag; the cache name stays a plain file
    return os.path.join(CACHE, "t_%s_%s_%s_%s.json.gz" % (s, w, n, e))


def fetch(rd):
    os.makedirs(CACHE, exist_ok=True)
    got = {}
    tiles = _tile_queries(rd)
    print(len(tiles), "map tiles", flush=True)
    for i, (s, w, n, e) in enumerate(tiles):
        path = _tile_path(s, w, n, e)
        if os.path.exists(path) and os.path.getsize(path) > 20:
            data = json.load(gzip.open(path, "rt"))
            print(" tile", i + 1, "/", len(tiles), "cached", s, w, n, e, flush=True)
        else:
            print(" tile", i + 1, "/", len(tiles), s, w, n, e, flush=True)
            data = _overpass(Q.format(s=s, w=w, n=n, e=e))
            with gzip.open(path, "wt") as f:
                json.dump(data, f, separators=(",", ":"))
            time.sleep(0.8)
        for el in data.get("elements", []):
            if el.get("type") != "way" or len(el.get("geometry") or []) < 4:
                continue
            tags = {k: el["tags"][k] for k in KEEP_TAGS if k in el.get("tags", {})}
            part = "building:part" in tags
            hint = kind_of(tags, 0.0, el["id"])
            h, mh = metres(tags, hint)
            if part:
                if h is None and mh < 6:
                    continue
            elif h is None or h < 30:
                continue
            ring = [[round(p["lon"], 6), round(p["lat"], 6)] for p in el["geometry"]]
            got[(part, el["id"])] = {"id": el["id"], "part": part, "tags": tags, "ring": ring}
        time.sleep(0.8)
    path = os.path.join(CACHE, "ways.json.gz")
    with gzip.open(path, "wt") as f:
        json.dump({"credit": "© OpenStreetMap contributors, ODbL 1.0", "ways": list(got.values())}, f, separators=(",", ":"))
    print("ways", len(got), os.path.getsize(path), flush=True)
    return path


def _varint(b, i):
    n = s = 0
    while True:
        c = b[i]
        i += 1
        n |= (c & 0x7F) << s
        if c < 128:
            return n, i
        s += 7


def _zig(n):
    return (n >> 1) ^ -(n & 1)


def _fields(b):
    i, n = 0, len(b)
    while i < n:
        key, i = _varint(b, i)
        fn, wt = key >> 3, key & 7
        if wt == 0:
            v, i = _varint(b, i)
            yield fn, v
        elif wt == 2:
            L, i = _varint(b, i)
            yield fn, b[i:i + L]
            i += L
        elif wt == 1:
            i += 8
        elif wt == 5:
            i += 4
        else:
            raise ValueError("wire %s" % wt)


def _packed_varints(b):
    i, n = 0, len(b)
    out = []
    while i < n:
        v, i = _varint(b, i)
        out.append(v)
    return out


def _packed_sint(b):
    return [_zig(v) for v in _packed_varints(b)]


def _blobs(path):
    with open(path, "rb") as f:
        while True:
            n = f.read(4)
            if len(n) < 4:
                return
            hb = f.read(struct.unpack(">i", n)[0])
            typ, size = "", 0
            for fn, val in _fields(hb):
                if fn == 1:
                    typ = val.decode()
                elif fn == 3:
                    size = val
            raw = b""
            for fn, val in _fields(f.read(size)):
                if fn == 1:
                    raw = val
                elif fn == 3:
                    raw = zlib.decompress(val)
            yield typ, raw


def _strings(blob):
    return [val.decode("utf-8", "replace") for fn, val in _fields(blob) if fn == 1]


def _want_tags(st, keys, vals):
    tags = {}
    for k, v in zip(keys, vals):
        ks, vs = st[k], st[v]
        if ks in KEEP_TAGS:
            tags[ks] = vs
    if "building" not in tags and "building:part" not in tags:
        return None
    part = "building:part" in tags
    hint = kind_of(tags, 0.0, 0)
    h, mh = metres(tags, hint)
    if part:
        if h is None and mh < 6:
            return None
    elif h is None or h < 30:
        return None
    return tags, part


def read_pbf(path):
    """Ways (and multipolygon outers) that carry a height, with lon/lat rings. The file is an OSM extract."""
    needed = {}       # way id -> tags or None (a member whose tags live on the relation)
    rel_outers = []   # (id, tags, [way ids])
    # pass 1: tagged ways, and relations that point at outer ways
    for typ, raw in _blobs(path):
        if typ != "OSMData":
            continue
        st, groups, gran, lat_off, lon_off = _block(raw)
        for g in groups:
            for fn, val in _fields(g):
                if fn == 3:
                    wid, keys, vals, refs = _way(val)
                    got = _want_tags(st, keys, vals)
                    if got:
                        needed[wid] = (got[0], got[1], refs)
                elif fn == 4:
                    rid, keys, vals, roles, mems, types = _rel(val)
                    got = _want_tags(st, keys, vals)
                    if not got:
                        continue
                    out = [m for m, t, role in zip(mems, types, roles) if t == 1 and "outer" in st[role]]
                    if not out:
                        out = [m for m, t in zip(mems, types) if t == 1]
                    if out:
                        rel_outers.append((rid, got[0], got[1], out))
                        for m in out:
                            needed.setdefault(m, None)
    # pass 2: outer ways that were not themselves tagged
    missing = {i for i, v in needed.items() if v is None}
    if missing:
        for typ, raw in _blobs(path):
            if typ != "OSMData":
                continue
            st, groups, gran, lat_off, lon_off = _block(raw)
            for g in groups:
                for fn, val in _fields(g):
                    if fn != 3:
                        continue
                    wid, keys, vals, refs = _way(val)
                    if wid in missing:
                        needed[wid] = ({}, False, refs)
                        missing.discard(wid)
            if not missing:
                break
    want_nodes = set()
    for v in needed.values():
        if v:
            want_nodes.update(v[2])
    print("pbf ways", len(needed), "nodes", len(want_nodes), "relations", len(rel_outers), flush=True)
    coords = {}
    for typ, raw in _blobs(path):
        if typ != "OSMData":
            continue
        st, groups, gran, lat_off, lon_off = _block(raw)
        for g in groups:
            for fn, val in _fields(g):
                if fn == 2:
                    _dense(val, gran, lat_off, lon_off, want_nodes, coords)
                elif fn == 1:
                    _node(val, gran, lat_off, lon_off, want_nodes, coords)
        if len(coords) == len(want_nodes):
            break
    ways = []

    def ring_of(refs):
        ring = []
        for r in refs:
            c = coords.get(r)
            if c is None:
                return None
            ring.append([round(c[0], 6), round(c[1], 6)])
        if len(ring) >= 2 and ring[0] == ring[-1]:
            ring = ring[:-1]
        return ring if len(ring) >= 3 else None

    for wid, v in needed.items():
        if not v or not v[0]:
            continue
        tags, part, refs = v
        ring = ring_of(refs)
        if ring:
            ways.append({"id": wid, "part": part, "tags": tags, "ring": ring})
    for rid, tags, part, outers in rel_outers:
        rings = [ring_of(needed[w][2]) for w in outers if needed.get(w)]
        rings = [r for r in rings if r]
        if not rings:
            continue
        # the largest outer is the footprint; further outers become parts of the same height
        rings.sort(key=len, reverse=True)
        ways.append({"id": rid, "part": part, "tags": tags, "ring": rings[0]})
        for extra in rings[1:]:
            ways.append({"id": rid, "part": True, "tags": tags, "ring": extra})
    print("pbf kept", len(ways), flush=True)
    return ways


def _block(raw):
    st, groups = [], []
    gran, lat_off, lon_off = 100, 0, 0
    for fn, val in _fields(raw):
        if fn == 1:
            st = _strings(val)
        elif fn == 2:
            groups.append(val)
        elif fn == 17:
            gran = val
        elif fn == 19:
            lat_off = _zig(val) if False else val
        elif fn == 20:
            lon_off = val
    # lat_offset and lon_offset are int64, not sint64
    return st, groups, gran, lat_off, lon_off


def _way(val):
    wid, keys, vals, refs = 0, [], [], []
    for fn, v in _fields(val):
        if fn == 1:
            wid = v
        elif fn == 2:
            keys = _packed_varints(v)
        elif fn == 3:
            vals = _packed_varints(v)
        elif fn == 8:
            acc = 0
            refs = []
            for d in _packed_sint(v):
                acc += d
                refs.append(acc)
    return wid, keys, vals, refs


def _rel(val):
    rid, keys, vals, roles, mems, types = 0, [], [], [], [], []
    for fn, v in _fields(val):
        if fn == 1:
            rid = v
        elif fn == 2:
            keys = _packed_varints(v)
        elif fn == 3:
            vals = _packed_varints(v)
        elif fn == 8:
            roles = _packed_varints(v)
        elif fn == 9:
            acc = 0
            mems = []
            for d in _packed_sint(v):
                acc += d
                mems.append(acc)
        elif fn == 10:
            types = _packed_varints(v)
    return rid, keys, vals, roles, mems, types


def _dense(val, gran, lat_off, lon_off, want, into):
    ids = lats = lons = None
    for fn, v in _fields(val):
        if fn == 1:
            ids = _packed_sint(v)
        elif fn == 8:
            lats = _packed_sint(v)
        elif fn == 9:
            lons = _packed_sint(v)
    if not ids or not lats or not lons:
        return
    acc = alat = alon = 0
    scale = gran * 1e-9
    for d_id, d_lat, d_lon in zip(ids, lats, lons):
        acc += d_id
        alat += d_lat
        alon += d_lon
        if acc in want and acc not in into:
            into[acc] = (lon_off * 1e-9 + alon * scale, lat_off * 1e-9 + alat * scale)


def _node(val, gran, lat_off, lon_off, want, into):
    nid = lat = lon = None
    for fn, v in _fields(val):
        if fn == 1:
            nid = _zig(v)
        elif fn == 8:
            lat = _zig(v)
        elif fn == 9:
            lon = _zig(v)
    if nid in want and lat is not None and nid not in into:
        scale = gran * 1e-9
        into[nid] = (lon_off * 1e-9 + lon * scale, lat_off * 1e-9 + lat * scale)


def load_ways(fetch_now):
    pbf = os.path.join(CACHE, "miami.osm.pbf")
    path = os.path.join(CACHE, "ways.json.gz")
    if os.path.exists(path) and not fetch_now:
        with gzip.open(path, "rt") as f:
            return json.load(f)["ways"]
    if os.path.exists(pbf) and not fetch_now:
        ways = read_pbf(pbf)
        # keep the filtered outlines so a later run does not read the extract again
        with gzip.open(path, "wt") as f:
            json.dump({"credit": "© OpenStreetMap contributors, ODbL 1.0", "ways": ways}, f, separators=(",", ":"))
        return ways
    if fetch_now or not os.path.exists(path):
        fetch(route_line())
    with gzip.open(path, "rt") as f:
        return json.load(f)["ways"]


# ---------------------------------------------------------------- choose towers
def _ring(coords_ll):
    en = frame.en([p[0] for p in coords_ll], [p[1] for p in coords_ll])
    # drop the repeated close
    if len(en) > 1 and np.hypot(*(en[0] - en[-1])) < 0.4:
        en = en[:-1]
    if len(en) < 3:
        return None, None
    p = Polygon(en).buffer(0)
    if p.is_empty:
        return None, None
    if p.geom_type != "Polygon":
        p = max(p.geoms, key=lambda g: g.area)
    p = shapely.make_valid(p)
    if p.geom_type != "Polygon":
        p = max((g for g in getattr(p, "geoms", []) if g.geom_type == "Polygon"), key=lambda g: g.area, default=None)
    if p is None or p.area < 45:
        return None, None
    tol = 0.9
    for _ in range(7):
        q = orient_poly(p.simplify(tol, preserve_topology=True))
        if q.geom_type == "Polygon" and len(q.exterior.coords) <= 15:
            p = q
            break
        tol += 0.65
        if q.geom_type == "Polygon":
            p = q
    ring = np.asarray(p.exterior.coords)[:-1, :2]
    if len(ring) < 3 or p.area < 45:
        return None, None
    return ring, p


def lidar_index():
    """Points and upper volumes from the scan, in east/north, absolute NAVD88."""
    p = os.path.join(ROOT, "Runtime/data/lidar/roofs_miami.json.gz")
    houses = json.load(gzip.open(p, "rt"))["houses"]
    pts, vols = [], []
    for r in houses.values():
        top = r.get("roof") or 0
        for pl in r.get("plant") or []:
            if pl[5] > 28:
                pts.append((pl[0], pl[1], pl[5]))
                top = max(top, pl[5])
        if top > 28 and r.get("plant"):
            pass
        for v in r.get("vol") or []:
            if not v.get("poly") or v.get("z", 0) < 28:
                continue
            poly = Polygon(v["poly"]).buffer(0)
            if poly.is_empty or poly.area < 12:
                continue
            if poly.geom_type != "Polygon":
                poly = max(poly.geoms, key=lambda g: g.area)
            vols.append((poly, v.get("z0") or v["z"], v["z"]))
            c = poly.centroid
            pts.append((c.x, c.y, v["z"]))
        if r.get("roof", 0) > 40 and r.get("plant"):
            pts.append((r["plant"][0][0], r["plant"][0][1], r["roof"]))
    return pts, vols


def assemble(ways, rd):
    prepared = rd["ls"]
    shapely.prepare(prepared)
    parents, parts = [], []
    for w in ways:
        ring, poly = _ring(w["ring"])
        if ring is None:
            continue
        c = poly.centroid
        if prepared.distance(c) > REACH:
            continue
        hint = kind_of(w["tags"], c.x, w["id"])
        h, mh = metres(w["tags"], hint)
        rec = {"id": w["id"], "ring": ring, "poly": poly, "c": np.array([c.x, c.y]), "h": h, "mh": mh,
               "style": hint, "part": w["part"], "area": poly.area}
        (parts if w["part"] else parents).append(rec)
    # a way tagged only as a part was kept in `parts`; a building that also carries building:part is a part
    parents = [b for b in parents if b["h"] and b["h"] >= 28]
    print("parents", len(parents), "parts", len(parts), flush=True)
    tree = STRtree([b["poly"] for b in parents]) if parents else None
    for part in parts:
        if tree is None:
            break
        hits = tree.query(part["poly"].centroid)
        best, best_a = None, 1e18
        for k in hits:
            b = parents[int(k)]
            if b["poly"].covers(part["poly"].centroid) and b["area"] < best_a:
                best, best_a = b, b["area"]
        if best is None:
            if part["h"] and part["h"] >= MIN_H:
                parents.append(part)
            continue
        best.setdefault("parts", []).append(part)
    # duplicates: the same tower drawn twice. Keep the taller outline.
    parents.sort(key=lambda b: -(b["h"] or 0))
    kept = []
    ktree = None
    kpolys = []
    for b in parents:
        if ktree is not None:
            drop = False
            for k in ktree.query(b["poly"]):
                o = kept[int(k)]
                inter = o["poly"].intersection(b["poly"]).area
                if inter > 0.8 * min(o["area"], b["area"]) and np.hypot(*(o["c"] - b["c"])) < 40:
                    drop = True
                    break
            if drop:
                continue
        kept.append(b)
        kpolys.append(b["poly"])
        ktree = STRtree(kpolys)
    pts, vols = lidar_index()
    ptree = STRtree([b["poly"] for b in kept])
    for x, y, z in pts:
        for k in ptree.query(Point(x, y)):
            b = kept[int(k)]
            if b["poly"].covers(Point(x, y)):
                b["scan"] = max(b.get("scan") or 0, z)
                break
    for poly, z0, z1 in vols:
        c = poly.centroid
        for k in ptree.query(c):
            b = kept[int(k)]
            if b["poly"].intersection(poly).area > 0.5 * poly.area:
                b.setdefault("scan_vol", []).append((poly, z0, z1))
                b["scan"] = max(b.get("scan") or 0, z1)
                break
    towers = []
    for b in kept:
        scan_h = (b["scan"] - GROUND) if b.get("scan") else None
        osm_h = b["h"]
        if scan_h and osm_h:
            # the scan is the roof that was actually there; a much taller tag is usually a spire or a bad value
            solid = scan_h if scan_h > 20 and osm_h > scan_h * 1.35 else max(scan_h, osm_h)
        else:
            solid = scan_h or osm_h or 0
        part_top = max((p["h"] or 0) for p in b.get("parts") or [{"h": 0}])
        # a tall part on a short podium is the tower; do not let it outgrow a scan that already hit the roof
        if part_top > (solid or 0) and (not scan_h or part_top < scan_h * 1.35):
            solid = part_top
        solid = max(0.0, min(float(solid or 0), MAX_SOLID))
        if solid < MIN_H:
            continue
        b["solid"] = solid
        b["from_scan"] = bool(scan_h)
        towers.append(b)
    towers.sort(key=lambda b: -b["solid"])
    if len(towers) > 600:
        towers = towers[:600]
    print("towers", len(towers), "scanned", sum(1 for b in towers if b["from_scan"]), flush=True)
    return towers


def _place_marks(towers):
    used = set()
    for kind, east, north, fallback in MARKS:
        if east is None:
            lon, lat = MARK_LL[kind]
            enp = np.asarray(frame.en(float(lon), float(lat)), float).reshape(2)
            east, north = float(enp[0]), float(enp[1])
        # the nearest lot is often a podium. Keep a roof in the same block that is actually this tall.
        near = []
        for b in towers:
            if id(b) in used:
                continue
            d = float(np.hypot(b["c"][0] - east, b["c"][1] - north))
            if d < 130 and b["solid"] > 40:
                near.append((d, b))
        tall = [t for t in near if t[1]["solid"] >= fallback * 0.55]
        pick = tall or near
        if pick:
            bd, best = min(pick, key=lambda t: t[0])
            # still far too short: look a little further for the crown, then use the known height
            if best["solid"] < fallback * 0.70:
                wider = []
                for b in towers:
                    if id(b) in used:
                        continue
                    d = float(np.hypot(b["c"][0] - east, b["c"][1] - north))
                    if d < 260 and b["solid"] >= fallback * 0.70:
                        wider.append((d, b))
                if wider:
                    bd, best = min(wider, key=lambda t: t[0])
            # a scan of a lower roof must not shorten a hand-set crown
            if best["solid"] < fallback * 0.88:
                best["solid"] = fallback
            best["mark"] = kind
            used.add(id(best))
            print(" mark", kind, "at", round(bd, 1), "m  h", round(best["solid"], 1), "scan" if best["from_scan"] else "map", flush=True)
        else:
            side = 28.0 if kind != "wedge" else 36.0
            ring = np.array([[east - side / 2, north - side / 2], [east + side / 2, north - side / 2],
                             [east + side / 2, north + side / 2], [east - side / 2, north + side / 2]])
            if kind == "wedge":
                ring = np.array([[east, north + 30], [east - 22, north - 24], [east + 22, north - 24]])
            towers.append({"id": 900000 + len(towers), "ring": ring, "poly": Polygon(ring), "c": np.array([east, north]),
                           "solid": fallback, "from_scan": False, "style": "stone" if kind == "lantern" else "glass",
                           "mark": kind, "area": float(Polygon(ring).area), "parts": [], "mh": 0, "h": fallback})
            print(" mark", kind, "placed, no footprint within 130 m", flush=True)


# ---------------------------------------------------------------- mesh
class Surf:
    def __init__(self):
        self.P, self.N, self.UV, self.C, self.I = [], [], [], [], []

    def tri(self):
        return len(self.I) // 3

    def poly(self, pts, hint, uv, style, seed, tx, ty):
        pts = [np.asarray(p, float) for p in pts]
        n = np.cross(pts[1] - pts[0], pts[2] - pts[0])
        if float(np.dot(n, hint)) < 0:
            pts = pts[::-1]
            uv = uv[::-1]
            n = -n
        ln = float(np.linalg.norm(n))
        if ln < 1e-8:
            return
        n = n / ln
        base = len(self.P)
        for q, t in zip(pts, uv):
            self.P.append(q)
            self.N.append(n)
            self.UV.append(t)
            self.C.append((float(style), float(seed), float(tx), float(ty)))
        for i in range(1, len(pts) - 1):
            self.I.extend((base, base + i, base + i + 1))


def _ccw(ring):
    a = 0.0
    for i in range(len(ring)):
        x, y = ring[i]
        X, Y = ring[(i + 1) % len(ring)]
        a += x * Y - X * y
    return ring if a >= 0 else ring[::-1].copy()


def walls(surf, ring, z0, z1, style, seed, tx, ty, push=0.0):
    ring = _ccw(np.asarray(ring, float))
    u = 0.0
    out_g = []
    for i in range(len(ring)):
        a, b = ring[i], ring[(i + 1) % len(ring)]
        d = b - a
        L = float(np.hypot(*d))
        if L < 0.35:
            continue
        out = np.array([d[1], -d[0]]) / L
        a2, b2 = a + out * push, b + out * push
        g0 = frame.godot(a2[0], a2[1], z0)
        g1 = frame.godot(b2[0], b2[1], z0)
        g2 = frame.godot(b2[0], b2[1], z1)
        g3 = frame.godot(a2[0], a2[1], z1)
        hint = frame.godot(out[0], out[1], 0.0)
        surf.poly([g0, g1, g2, g3], hint, [(u, z0), (u + L, z0), (u + L, z1), (u, z1)], style, seed, tx, ty)
        u += L
        out_g.append(hint)


def cap(surf, ring, z, up, style, seed, tx, ty):
    poly = Polygon(_ccw(np.asarray(ring, float)))
    if not poly.is_valid or poly.area < 1:
        return
    try:
        tris = shapely.constrained_delaunay_triangles(poly)
        geoms = list(tris.geoms)
    except Exception:
        geoms = []
    if not geoms:
        c = np.asarray(poly.exterior.coords)[:-1]
        geoms = [Polygon([c[0], c[i], c[i + 1]]) for i in range(1, len(c) - 1)]
    for g in geoms:
        if g.area < 0.05 or not poly.buffer(0.8).covers(g.centroid):
            continue
        xy = np.asarray(g.exterior.coords)[:3]
        pts = [frame.godot(xy[i, 0], xy[i, 1], z) for i in range(3)]
        uv = [(float(xy[i, 0]) * 0.2, float(xy[i, 1]) * 0.2) for i in range(3)]
        surf.poly(pts, np.array([0.0, up, 0.0]), uv, style, seed, tx, ty)


def prism(surf, ring, z0, z1, style, seed, tx, ty, top=True, bottom=False, push=0.0):
    if z1 < z0 + 0.4:
        return
    walls(surf, ring, z0, z1, style, seed, tx, ty, push)
    if top:
        cap(surf, ring + (0 if push == 0 else 0), z1, 1.0, STYLE["roof"] if style < 8 else style, seed, tx, ty)
    if bottom:
        cap(surf, ring, z0, -1.0, style, seed, tx, ty)


def scale_ring(ring, s, shift=(0.0, 0.0)):
    c = np.asarray(ring, float).mean(0)
    return (np.asarray(ring, float) - c) * s + c + np.asarray(shift, float)


def fillet_ring(ring, radius, segs=2):
    """Round convex corners so a balcony slab is not a sharp box in silhouette."""
    ring = _ccw(np.asarray(ring, float))
    n = len(ring)
    if n < 3 or n > 14:
        return ring
    out = []
    for i in range(n):
        a, b, c = ring[(i - 1) % n], ring[i], ring[(i + 1) % n]
        vin, vout = b - a, c - b
        l1, l2 = float(np.linalg.norm(vin)), float(np.linalg.norm(vout))
        if l1 < 1.2 or l2 < 1.2:
            out.append(b)
            continue
        vin, vout = vin / l1, vout / l2
        cross = vin[0] * vout[1] - vin[1] * vout[0]
        r = min(radius, l1 * 0.32, l2 * 0.32)
        if cross <= 0.08 or r < 0.7:
            out.append(b)
            continue
        p0, p1 = b - vin * r, b + vout * r
        for s in range(segs + 1):
            t = s / float(segs)
            omt = 1.0 - t
            out.append(omt * omt * p0 + 2 * omt * t * b + t * t * p1)
    return np.asarray(out, float) if len(out) >= 3 else ring


def ovalize(ring, n=14):
    """An ellipse on the footprint's own axes: a curved tower, same place and bulk."""
    ring = _ccw(np.asarray(ring, float))
    c = ring.mean(0)
    d = ring - c
    cov = d.T @ d / max(len(d), 1)
    w, v = np.linalg.eigh(cov)
    order = np.argsort(w)[::-1]
    v, proj = v[:, order], d @ v[:, order]
    a = max(float(np.max(np.abs(proj[:, 0]))), 4.0)
    b = max(float(np.max(np.abs(proj[:, 1]))), 4.0)
    ang = np.linspace(0, 2 * math.pi, n, endpoint=False)
    return np.stack([np.cos(ang) * a, np.sin(ang) * b], 1) @ v.T + c


def draw_curved(surf, ring, z0, z1, style, seed, tx, ty):
    base = ovalize(ring, 14)
    c = base.mean(0)
    top = (base - c) * 0.86 + c
    loft(surf, [base, top], [z0, z1], style, seed, tx, ty)


def draw_stepped(surf, ring, z0, z1, style, seed, tx, ty):
    """Setbacks up the shaft. The top is still the wall, not a lamp."""
    h = z1 - z0
    if h < 24:
        prism(surf, ring, z0, z1, style, seed, tx, ty)
        return
    cuts = (0.0, 0.50, 0.72, 0.88, 1.0)
    scales = (1.0, 0.72, 0.50, 0.32)
    for i in range(4):
        a, b = z0 + h * cuts[i], z0 + h * cuts[i + 1]
        prism(surf, scale_ring(ring, scales[i]), a, b, style, seed, tx, ty, bottom=i > 0)


def ribbon(surf, ring, z0, z1, push, style, seed, tx, ty):
    walls(surf, ring, z0, z1, style, seed, tx, ty, push)


def beam(surf, a, b, thick, style, seed, tx, ty):
    a, b = np.asarray(a, float), np.asarray(b, float)
    d = b - a
    L = float(np.linalg.norm(d))
    if L < 0.5:
        return
    d = d / L
    side = np.cross(d, np.array([0.0, 1.0, 0.0]))
    if np.linalg.norm(side) < 0.2:
        side = np.cross(d, np.array([1.0, 0.0, 0.0]))
    side = side / np.linalg.norm(side)
    lift = np.cross(side, d)
    lift = lift / (np.linalg.norm(lift) or 1.0)
    h = thick * 0.5
    def corners(p):
        return [p + (side + lift) * h, p + (-side + lift) * h, p + (-side - lift) * h, p + (side - lift) * h]
    c0, c1 = corners(a), corners(b)
    for i in range(4):
        j = (i + 1) % 4
        hint = (c0[i] + c0[j] + c1[j] + c1[i]) / 4 - (a + b) / 2
        if np.linalg.norm(hint) < 1e-6:
            hint = side
        surf.poly([c0[i], c0[j], c1[j], c1[i]], hint, [(0, 0), (L, 0), (L, thick), (0, thick)], style, seed, tx, ty)


def _tile(c):
    g = frame.godot(c[0], c[1], 0.0)
    return int(math.floor(float(g[0]) / 256.0)), int(math.floor(float(g[2]) / 256.0))


def loft(surf, rings, zs, style, seed, tx, ty):
    """rings: list of (n,2) with the same count, bottom to top."""
    n = len(rings[0])
    for a, b, z0, z1 in zip(rings, rings[1:], zs, zs[1:]):
        u = 0.0
        for i in range(n):
            j = (i + 1) % n
            L = float(np.hypot(*(b[j] - b[i])))
            g = [frame.godot(a[i, 0], a[i, 1], z0), frame.godot(a[j, 0], a[j, 1], z0),
                 frame.godot(b[j, 0], b[j, 1], z1), frame.godot(b[i, 0], b[i, 1], z1)]
            d = a[j] - a[i]
            out = np.array([d[1], -d[0]])
            out = out / (np.linalg.norm(out) or 1)
            surf.poly(g, frame.godot(out[0], out[1], 0), [(u, z0), (u + L, z0), (u + L, z1), (u, z1)], style, seed, tx, ty)
            u += max(L, 0.5)
    cap(surf, rings[-1], zs[-1], 1.0, STYLE["roof"], seed, tx, ty)


def resample(ring, n):
    ring = _ccw(np.asarray(ring, float))
    p = np.vstack([ring, ring[:1]])
    seg = np.hypot(*(np.diff(p, axis=0).T))
    s = np.r_[0, np.cumsum(seg)]
    if s[-1] < 1:
        return np.repeat(ring[:1], n, 0)
    w = np.linspace(0, s[-1], n, endpoint=False)
    x = np.interp(w, s, p[:, 0])
    y = np.interp(w, s, p[:, 1])
    return np.stack([x, y], 1)


def dome(surf, center, r, z0, z1, style, seed, tx, ty, n=10):
    rings, zs = [], []
    for k in range(4):
        t = k / 3
        ang = t * math.pi / 2
        rr = r * math.cos(ang)
        z = z0 + (z1 - z0) * math.sin(ang)
        ang0 = np.linspace(0, 2 * math.pi, n, endpoint=False)
        rings.append(np.stack([center[0] + rr * np.cos(ang0), center[1] + rr * np.sin(ang0)], 1))
        zs.append(z)
    # the last radius is 0: pinch to one point by a tiny ring
    rings[-1] = np.repeat(center.reshape(1, 2), n, 0) + 0.15
    loft(surf, rings, zs, style, seed, tx, ty)


def add_antenna(surf, c, z, h, seed, tx, ty):
    e, n = float(c[0]), float(c[1])
    w = 0.55
    ring = np.array([[e - w, n - w], [e + w, n - w], [e + w, n + w], [e - w, n + w]])
    prism(surf, ring, z, z + h, STYLE["white"], seed, tx, ty, top=False)
    lamp = 1.35
    top = z + h
    box = np.array([[e - lamp, n - lamp], [e + lamp, n - lamp], [e + lamp, n + lamp], [e - lamp, n + lamp]])
    prism(surf, box, top - 0.2, top + lamp * 1.4, STYLE["lamp"], seed, tx, ty, top=True)


def mark_mesh(surf, b, z0, z1, seed, tx, ty):
    ring = b["ring"]
    kind = b["mark"]
    st = STYLE[b["style"] if b["style"] in STYLE else "glass"]
    if kind == "lantern":
        prism(surf, ring, z0, z0 + (z1 - z0) * 0.28, STYLE["stone"], seed, tx, ty)
        shaft = scale_ring(ring, 0.62)
        prism(surf, shaft, z0 + (z1 - z0) * 0.28, z0 + (z1 - z0) * 0.74, STYLE["stone"], seed, tx, ty)
        c = np.asarray(ring).mean(0)
        width = float(np.linalg.norm(np.ptp(np.asarray(ring), 0))) * 0.22
        dome(surf, c, max(6.0, width), z0 + (z1 - z0) * 0.74, z1, STYLE["stone"], seed, tx, ty)
        return
    if kind == "braced":
        prism(surf, ring, z0, z1, st, seed, tx, ty)
        span = z1 - z0
        for t in (0.18, 0.40, 0.62, 0.84):
            ribbon(surf, ring, z0 + span * t, z0 + span * t + 2.6, 1.6, STYLE["white"], seed, tx, ty)
        ring_c = _ccw(ring)
        for i, a in enumerate(ring_c):
            b2 = ring_c[(i + 1) % len(ring_c)]
            if np.hypot(*(b2 - a)) < 10:
                continue
            d = b2 - a
            out = np.array([d[1], -d[0]])
            out = out / (np.linalg.norm(out) or 1) * 2.0
            for band in range(3):
                v0 = z0 + span * band / 3 + 1
                v1 = z0 + span * (band + 1) / 3 - 1
                pa = frame.godot(a[0] + out[0], a[1] + out[1], v0)
                pb = frame.godot(b2[0] + out[0], b2[1] + out[1], v1)
                beam(surf, pa, pb, 2.3, STYLE["white"], seed, tx, ty)
                pa = frame.godot(b2[0] + out[0], b2[1] + out[1], v0)
                pb = frame.godot(a[0] + out[0], a[1] + out[1], v1)
                beam(surf, pa, pb, 2.3, STYLE["white"], seed, tx, ty)
        return
    if kind == "steps":
        for i in range(4):
            s = 1 - i * 0.13
            a = z0 + (z1 - z0) * (0.58 + i * 0.105)
            b2 = z0 + (z1 - z0) * (0.58 + (i + 1) * 0.105)
            stl = STYLE["glow"] if i == 3 else st   # only the crown is a lamp; the steps below stay the wall
            prism(surf, scale_ring(ring, s), z0 if i == 0 else a, z1 if i == 3 else b2, stl, seed, tx, ty, bottom=i > 0)
        return
    if kind == "sail":
        n = 12
        base = resample(ring, n)
        c = base.mean(0)
        long = base[np.argmax(np.linalg.norm(base - c, axis=1))] - c
        shift = long / (np.linalg.norm(long) or 1) * 0.22 * float(np.ptp(np.linalg.norm(base - c, axis=1) + 8))
        mid = scale_ring(base, 0.78, shift * 0.4)
        top = scale_ring(base, 0.30, shift)
        # scale_ring recentres; rebuild from the resampled ring so the counts match
        def sc(s, sh):
            return (base - c) * s + c + sh
        span = float(np.max(np.linalg.norm(base - c, axis=1)))
        lean = np.array([span * 0.35, 0.0])
        loft(surf, [base, sc(0.8, lean * 0.35), sc(0.28, lean)], [z0, z0 + (z1 - z0) * 0.6, z1], st, seed, tx, ty)
        return
    if kind == "spire":
        prism(surf, ring, z0, z0 + (z1 - z0) * 0.8, st, seed, tx, ty)
        c = np.asarray(ring).mean(0)
        apex = frame.godot(c[0], c[1], z1)
        ring_c = _ccw(ring)
        zb = z0 + (z1 - z0) * 0.8
        u = 0.0
        for i, a in enumerate(ring_c):
            b2 = ring_c[(i + 1) % len(ring_c)]
            g0 = frame.godot(a[0], a[1], zb)
            g1 = frame.godot(b2[0], b2[1], zb)
            d = b2 - a
            out = np.array([d[1], -d[0]])
            out = out / (np.linalg.norm(out) or 1)
            surf.poly([g0, g1, apex], frame.godot(out[0], out[1], 0.4), [(u, zb), (u + 4, zb), (u + 2, z1)], st, seed, tx, ty)
            u += 4
        return
    # wedge: the real outline, then a cut top
    prism(surf, ring, z0, z0 + (z1 - z0) * 0.86, st, seed, tx, ty)
    prism(surf, scale_ring(ring, 0.55), z0 + (z1 - z0) * 0.86, z1, st, seed, tx, ty, bottom=True)


def _penthouse(surf, b, z_roof, seed, tx, ty):
    vols = []
    for poly, z0, z1 in b.get("scan_vol") or []:
        rel0, rel1 = z0 - GROUND, z1 - GROUND
        if rel1 < b["solid"] - 1 or poly.area < 14 or poly.area > 0.45 * b["area"]:
            continue
        if rel1 - rel0 < 1.6 or rel1 - rel0 > 18:
            continue
        vols.append((poly, rel0, rel1))
    vols.sort(key=lambda v: -v[0].area)
    if vols:
        for poly, rel0, rel1 in vols[:3]:
            ring = np.asarray(poly.exterior.coords)[:-1, :2]
            if len(ring) < 3:
                continue
            if len(ring) > 10:
                ring = np.asarray(poly.simplify(1.2).exterior.coords)[:-1, :2]
            prism(surf, ring, GROUND + max(rel0, b["solid"] - 0.2), GROUND + max(rel1, b["solid"] + 2.2), STYLE["louvre"], seed, tx, ty)
        return
    if b.get("mark") in ("lantern", "steps", "spire", "sail"):
        return
    c = b["c"]
    w = max(4.0, min(16.0, math.sqrt(b["area"]) * 0.28))
    d = w * (0.55 + 0.3 * roll(b["id"], 5))
    ang = roll(b["id"], 6) * math.pi
    ca, sa = math.cos(ang), math.sin(ang)
    box = []
    for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        box.append([c[0] + ca * sx * w / 2 - sa * sy * d / 2, c[1] + sa * sx * w / 2 + ca * sy * d / 2])
    h = 3.2 + 2.4 * roll(b["id"], 7)
    prism(surf, np.asarray(box), GROUND + b["solid"], GROUND + b["solid"] + h, STYLE["louvre"], seed, tx, ty)


def build_mesh(towers):
    surfs = [Surf() for _ in range(4)]
    records = []
    for b in towers:
        seed = seed_of(b["id"])
        tx, ty = _tile(b["c"])
        sec = (0 if b["c"][0] < -400 else 1) + (0 if (-b["c"][1]) < 200 else 2)
        # sec uses godot z = -north, split near the bay
        surf = surfs[sec]
        st = STYLE.get(b["style"], 0)
        z0 = GROUND + float(b.get("mh") or 0)
        z1 = GROUND + b["solid"]
        ring = b["ring"]
        # a few balcony plans get round corners; the footprint stays the real one
        if b["style"] == "balcony" and not b.get("mark") and roll(b["id"], 23) > 0.58:
            ring = fillet_ring(ring, 3.0, 2)
        form = roll(b["id"], 22)
        curved = (not b.get("mark")) and b["solid"] > 80 and form < 0.07
        stepped = (not b.get("mark")) and b["solid"] > 64 and 0.07 <= form < 0.15
        if b.get("mark"):
            mark_mesh(surf, b, GROUND, GROUND + b["solid"], seed, tx, ty)
        elif curved:
            draw_curved(surf, ring, z0, z1, st, seed, tx, ty)
        elif stepped:
            draw_stepped(surf, ring, z0, z1, st, seed, tx, ty)
        elif b.get("parts"):
            parts = sorted(b["parts"], key=lambda p: (p["mh"] or 0))
            drew = False
            for p in parts:
                if not p["h"]:
                    continue
                ph = min(p["h"], b["solid"] if b["from_scan"] else p["h"])
                if b["from_scan"]:
                    ph = min(max(ph, 0), b["solid"])
                if ph < (p["mh"] or 0) + 2:
                    continue
                pst = STYLE["podium"] if ph < 28 and (p["mh"] or 0) < 1 else st
                pr = fillet_ring(p["ring"], 2.4, 2) if st == STYLE["balcony"] and roll(b["id"], 23) > 0.58 else p["ring"]
                prism(surf, pr, GROUND + (p["mh"] or 0), GROUND + ph, pst, seed, tx, ty, bottom=(p["mh"] or 0) > 4)
                drew = True
            if not drew:
                prism(surf, ring, z0, z1, st, seed, tx, ty)
            else:
                # the scan may rise above every part
                top = max((p["h"] or 0) for p in parts)
                if b["solid"] > top + 4:
                    prism(surf, ring, GROUND + top, z1, st, seed, tx, ty, bottom=True)
        else:
            prism(surf, ring, z0, z1, st, seed, tx, ty)
        _penthouse(surf, b, z1, seed, tx, ty)
        if b.get("mark") not in ("lantern", "sail") and b["solid"] >= 60 and (b["solid"] >= 150 or roll(b["id"], 9) > 0.42):
            mast = 8 + 14 * roll(b["id"], 11)
            if b["solid"] > 180:
                mast += 10
            add_antenna(surf, b["c"], GROUND + b["solid"] + 2.5, mast, seed, tx, ty)
        records.append({"id": int(b["id"]) & 0x7FFFFFFF, "tx": tx, "ty": ty, "h": round(b["solid"], 2),
                        "cx": round(float(frame.godot(b["c"][0], b["c"][1], 0)[0]), 2),
                        "cz": round(float(frame.godot(b["c"][0], b["c"][1], 0)[2]), 2),
                        "style": st, "sec": sec, "mark": b.get("mark") or "", "scan": bool(b["from_scan"])})
    return surfs, records


# ---------------------------------------------------------------- textures
def _noise(h, w, seed, cell):
    rng = np.random.default_rng(seed)
    g = rng.random((h // cell + 3, w // cell + 3))
    up = zoom(g, cell, order=1)[:h, :w]
    return up


def _save(img, i):
    os.makedirs(TEX, exist_ok=True)
    Image.fromarray(np.clip(img * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGBA").save(os.path.join(TEX, "%d.png" % i))


def _mullion(h, w, bay_w, fl_h, px):
    """Soft bars on the bay grid so a storey is not a flat sticker."""
    yy = np.arange(h)[:, None]
    xx = np.arange(w)[None, :]
    # distance to the nearest grid line
    dy = np.minimum(yy % fl_h, fl_h - (yy % fl_h))
    dx = np.minimum(xx % bay_w, bay_w - (xx % bay_w))
    d = np.minimum(dx, dy)
    return np.clip((px - d) / 1.4, 0, 1)


def paint():
    H, W = 256, 512
    # 0 glass curtain. Eight bays, two storeys. Dark teal, not one colour.
    img = np.zeros((H, W, 4), np.float32)
    bay, fl = W // 8, H // 2
    n = _noise(H, W, 2, 8)
    for by in range(8):
        for fy in range(2):
            x0, x1 = by * bay, (by + 1) * bay
            y0, y1 = fy * fl, (fy + 1) * fl
            tint = 0.82 + 0.36 * roll(by * 5 + fy, 1)
            # two families: blue glass and green glass, not one grey
            if roll(by * 3 + fy, 6) > 0.5:
                pane = np.array([0.07, 0.15, 0.28]) * tint
            else:
                pane = np.array([0.06, 0.20, 0.16]) * tint
            if roll(by + 17 * fy, 2) > 0.72:          # a blind, warm, not a full mirror
                pane = np.array([0.55, 0.52, 0.46]) * (0.9 + 0.2 * roll(by, 4))
                a = 0.25
            else:
                a = 1.0
            img[y0:y1, x0:x1, :3] = pane
            img[y0:y1, x0:x1, 3] = a
            if roll(by + 3 * fy, 8) > 0.6:            # a sheer curtain at one side
                cut = x0 + int(bay * 0.18)
                img[y0:y1, x0:cut, :3] = np.array([0.62, 0.60, 0.55])
                img[y0:y1, x0:cut, 3] = 0.35
    m = _mullion(H, W, bay, fl, 3.2)
    # a transom too, so the pane is not one sheet
    yy = np.arange(H)[:, None]
    trans = np.clip((2.2 - np.abs((yy % fl) - fl * 0.62)) / 1.3, 0, 1)
    m = np.maximum(m, trans)
    metal = np.array([0.40, 0.46, 0.50])   # a cool mullion; a bright one stays a grid after the haze
    img[..., :3] = img[..., :3] * (1 - m[..., None]) + metal * m[..., None]
    img[..., 3] = img[..., 3] * (1 - m)
    img[..., :3] *= (0.92 + 0.16 * n)[..., None]
    # dirt along the bottom of each storey
    dirt = np.clip((10 - (np.arange(H) % fl)) / 10, 0, 1)[:, None]
    img[..., :3] *= (1 - 0.28 * dirt)[..., None]
    _save(img, 0)
    # 1 balcony: white slab, glass door, pier
    img = np.zeros((H, W, 4), np.float32)
    bay, fl = W // 4, H // 2
    n = _noise(H, W, 5, 6)
    slab_c = np.array([0.90, 0.88, 0.84])
    pier = np.array([0.80, 0.78, 0.74])
    img[..., :3] = pier * (0.94 + 0.1 * n)[..., None]
    for by in range(4):
        for fy in range(2):
            x0, y0 = by * bay, fy * fl
            # slab at the top of the storey (rows near y1)
            y_slab0 = y0 + int(fl * 0.84)
            img[y_slab0:y0 + fl, x0:x0 + bay, :3] = slab_c * (0.96 + 0.06 * roll(by + fy, 3))
            img[y_slab0:y_slab0 + 3, x0:x0 + bay, :3] *= 0.55     # underside shade
            # door
            dx0 = x0 + int(bay * (0.16 + 0.06 * roll(by, fy + 2)))
            dx1 = x0 + int(bay * (0.84 - 0.05 * roll(fy, by + 1)))
            dy0 = y0 + int(fl * 0.08)
            dy1 = y0 + int(fl * 0.78)
            if roll(by + fy, 6) > 0.5:
                glass = np.array([0.08, 0.16, 0.26]) * (0.85 + 0.3 * roll(by * 9 + fy, 6))
            else:
                glass = np.array([0.07, 0.20, 0.16]) * (0.85 + 0.3 * roll(by * 9 + fy, 6))
            img[dy0:dy1, dx0:dx1, :3] = glass
            img[dy0:dy1, dx0:dx1, 3] = 0.15 if roll(by, fy + 9) > 0.8 else 1
            # rail
            ry = y0 + int(fl * 0.58)
            img[ry:ry + 2, dx0:dx1, :3] = np.array([0.72, 0.73, 0.74])
            img[ry:ry + 2, dx0:dx1, 3] = 0
    img[..., :3] *= (0.96 + 0.08 * _noise(H, W, 9, 16))[..., None]
    _save(img, 1)
    # 2 stone, punched windows
    img = np.zeros((H, W, 4), np.float32)
    n = _noise(H, W, 11, 4)
    img[..., :3] = np.array([0.73, 0.64, 0.52]) * (0.86 + 0.28 * n)[..., None]
    bay, fl = W // 4, H // 2
    for by in range(4):
        for fy in range(2):
            x0, y0 = by * bay, fy * fl
            w0 = x0 + int(bay * 0.30)
            w1 = x0 + int(bay * 0.70)
            h0 = y0 + int(fl * 0.22)
            h1 = y0 + int(fl * 0.72)
            closed = roll(by + 4 * fy, 12) > 0.78
            img[h0:h1, w0:w1, :3] = np.array([0.20, 0.18, 0.16]) if closed else np.array([0.10, 0.13, 0.15]) * (0.8 + 0.4 * roll(by, fy))
            img[h0:h1, w0:w1, 3] = 0 if closed else 1
            img[h1:h1 + 3, w0 - 2:w1 + 2, :3] = np.array([0.82, 0.78, 0.70])   # sill
    dirt = np.clip((18 - (np.arange(H) % fl)) / 18, 0, 1)[:, None]
    img[..., :3] *= (1 - 0.22 * dirt)[..., None]
    _save(img, 2)
    # 3 expressed concrete frame
    img = np.zeros((H, W, 4), np.float32)
    bay, fl = W // 4, H // 2
    img[..., :3] = np.array([0.78, 0.77, 0.73]) * (0.94 + 0.1 * _noise(H, W, 15, 8))[..., None]
    m = _mullion(H, W, bay, fl, bay * 0.09)
    for by in range(4):
        for fy in range(2):
            x0, y0 = by * bay, fy * fl
            inset = int(bay * 0.1)
            glass = np.array([0.11, 0.16, 0.18]) * (0.85 + 0.35 * roll(by + fy, 14))
            img[y0 + int(fl * 0.12):y0 + int(fl * 0.9), x0 + inset:x0 + bay - inset, :3] = glass
            img[y0 + int(fl * 0.12):y0 + int(fl * 0.9), x0 + inset:x0 + bay - inset, 3] = 1
    # the frame paints back over the glass edge
    frame_c = np.array([0.80, 0.79, 0.75])
    img[..., :3] = img[..., :3] * (1 - m[..., None]) + frame_c * m[..., None]
    img[..., 3] *= 1 - m
    _save(img, 3)
    # 4 podium, heavier, taller joint
    img = np.zeros((H, W, 4), np.float32)
    img[..., :3] = np.array([0.62, 0.58, 0.52]) * (0.9 + 0.2 * _noise(H, W, 19, 5))[..., None]
    bay, fl = W // 2, H // 2
    for by in range(2):
        for fy in range(2):
            x0, y0 = by * bay, fy * fl
            img[y0 + int(fl * 0.15):y0 + int(fl * 0.88), x0 + int(bay * 0.12):x0 + int(bay * 0.88), :3] = np.array([0.09, 0.11, 0.12])
            img[y0 + int(fl * 0.15):y0 + int(fl * 0.88), x0 + int(bay * 0.12):x0 + int(bay * 0.88), 3] = 1
    img[: int(H * 0.08), :, :3] *= 0.7
    _save(img, 4)
    # 5 louvres
    img = np.zeros((H, W, 4), np.float32)
    yy = np.arange(H)[:, None]
    band = ((yy % 8) < 3).astype(np.float32)
    img[..., :3] = np.array([0.28, 0.29, 0.30]) * ((1 - 0.45 * band) * (0.95 + 0.1 * _noise(H, W, 21, 10)))[..., None]
    _save(img, 5)
    # 6 roof gravel
    img = np.zeros((H, W, 4), np.float32)
    n = _noise(H, W, 23, 3)
    blot = gaussian_filter(_noise(H, W, 24, 16), 2)
    img[..., :3] = np.array([0.42, 0.40, 0.36]) * ((0.75 + 0.5 * n) * (0.85 + 0.3 * blot))[..., None]
    _save(img, 6)
    # 7 white members
    img = np.ones((H, W, 4), np.float32)
    img[..., :3] = np.array([0.92, 0.91, 0.87]) * (0.96 + 0.06 * _noise(H, W, 27, 8))[..., None]
    img[..., 3] = 0
    _save(img, 7)


# ---------------------------------------------------------------- pack
def _pack(surfs, records, cameras, ground):
    tx0 = min(r["tx"] for r in records) - 1
    ty0 = min(r["ty"] for r in records) - 1
    tx1 = max(r["tx"] for r in records) + 1
    ty1 = max(r["ty"] for r in records) + 1
    nx, ny = tx1 - tx0 + 1, ty1 - ty0 + 1
    buf = bytearray()
    buf += b"SKY1"
    total = sum(s.tri() for s in surfs)
    buf += struct.pack("<IIII", 1, len(surfs), len(records), total)
    buf += struct.pack("<iiii", tx0, ty0, nx, ny)
    for s in surfs:
        nv = len(s.P)
        buf += struct.pack("<II", nv, len(s.I))
        if nv:
            P = np.asarray(s.P, np.float32)
            N = np.asarray(s.N, np.float32)
            U = np.asarray(s.UV, np.float32)
            C = np.asarray(s.C, np.float32)
            inter = np.concatenate([P, N, U, C], 1)
            buf += inter.tobytes()
            buf += np.asarray(s.I, np.uint32).tobytes()
    for r in records:
        buf += struct.pack("<ihhfffBBBB", r["id"], r["tx"], r["ty"], r["h"], r["cx"], r["cz"], r["style"], r["sec"], 1 if r["mark"] else 0, 1 if r["scan"] else 0)
    path = os.path.join(HERE, "pack.bin")
    open(path, "wb").write(buf)
    tex_b = sum(os.path.getsize(os.path.join(TEX, "%d.png" % i)) for i in range(8))
    # GPU: vertices 48 B, indices 4 B, textures uncompressed plus mips
    gpu = 0
    for s in surfs:
        gpu += len(s.P) * 48 + len(s.I) * 4
    gpu += int(512 * 256 * 4 * 8 * 1.33)
    meta = {
        "buildings": len(records),
        "triangles": total,
        "sectors": sum(1 for s in surfs if s.tri()),
        "draws": sum(1 for s in surfs if s.tri()),
        "texture_reads": 2,
        "passes_added": 0,
        "gpu_bytes": gpu,
        "pack_bytes": len(buf),
        "png_bytes": tex_b,
        "scanned": sum(1 for r in records if r["scan"]),
        "landmarks": sum(1 for r in records if r["mark"]),
        "tile": [tx0, ty0, nx, ny],
        "cameras": cameras,
        "ground": ground,
        "credit": "Building outlines © OpenStreetMap contributors, ODbL 1.0. Heights: USGS 3DEP and NOAA where the scan meets the footprint, otherwise the map's own figure. US public domain for the scan.",
        "switch": "--no-skyline",
    }
    json.dump(meta, open(os.path.join(HERE, "meta.json"), "w"), indent=1)
    print("tris", total, "buildings", len(records), "gpu_MB", round(gpu / 1048576, 2), "pack_MB", round(len(buf) / 1048576, 2))
    return meta


def cameras(rd, records):
    """Chase eye on the real drive, aimed along the road, at the kilometre where the towers sit in that view."""
    towers = np.array([[r["cx"], r["cz"], r["h"]] for r in records], float)

    def score(m, heading_target, tol):
        p, dx, dz = at_m(rd, m)
        L = math.hypot(dx, dz) or 1
        fx, fz = dx / L, dz / L
        heading = math.degrees(math.atan2(fx, -fz))
        err = (heading - heading_target + 180) % 360 - 180
        if abs(err) > tol:
            return None
        yaw = math.atan2(-fx, -fz)
        s, c = math.sin(yaw), math.cos(yaw)
        eye = np.array([p[0] + 6.6 * s, p[1] + 1.75, p[2] + 6.6 * c])
        at = np.array([p[0] - 3 * s, p[1] + 0.95, p[2] - 3 * c])
        fwd = at - eye
        fwd = fwd / (np.linalg.norm(fwd) or 1)
        acc = 0.0
        n = 0
        fwd_h = np.array([fwd[0], fwd[2]], float)
        fwd_h /= np.linalg.norm(fwd_h) or 1
        for t in towers:
            # records are godot x, godot z, height. z is not the height.
            v = np.array([t[0] - eye[0], t[1] - eye[2]])
            dist = float(np.linalg.norm(v))
            if dist < 250 or dist > 9000:
                continue
            ang = math.degrees(math.acos(np.clip(float(np.dot(v / dist, fwd_h)), -1, 1)))
            if ang < 26:
                acc += t[2] / dist * (1 - ang / 30)
                n += 1
        return acc, n, eye, at, heading

    def best(a, b, target, tol, street):
        win = None
        for m in range(int(a), int(b), 50):
            if street and street not in street_at(rd, m):
                continue
            s = score(m, target, tol)
            if s is None:
                continue
            if win is None or s[0] > win[0]:
                win = (s[0], m, s)
        return win

    out = {}
    for name, span, target, tol, street in (
        ("causeway", (3600, 7800), -90, 38, "MacArthur"),
        ("ocean", (200, 2200), -170, 25, "Ocean"),
        ("tuttle", (20900, 25200), 90, 25, "Julia"),
    ):
        w = best(*span, target, tol, street)
        if w is None:
            print(" camera", name, "MISSING")
            continue
        acc, m, s = w
        eye, at = s[2], s[3]
        out[name] = {"km": round(m / 1000, 2), "eye": [round(float(v), 2) for v in eye], "at": [round(float(v), 2) for v in at],
                     "heading": round(float(s[4]), 1), "fov": 54, "towers_in_view": int(s[1]), "score": round(float(acc), 3)}
        print(" camera", name, out[name], flush=True)
    return out


def ground_cells(records):
    cells = {}
    for r in records:
        k = (int(math.floor(r["cx"] / 380.0)), int(math.floor(r["cz"] / 380.0)))
        cells[k] = (k[0] * 380 + 190, k[1] * 380 + 190)
    return [list(v) for v in cells.values()]


def main():
    import sys
    rd = route_line()
    # frame.ll returns lon, lat; the round trip has to land on the drive's metres
    lon, lat = frame.ll(-2799.2, 843.0)
    back = np.asarray(frame.en(float(lon), float(lat)), float).reshape(2)
    err = float(np.hypot(back[0] + 2799.2, back[1] - 843.0))
    if err > 1.5:
        raise SystemExit("projection off by %.2f m" % err)
    ways = load_ways("--fetch" in sys.argv)
    towers = assemble(ways, rd)
    _place_marks(towers)
    if len(towers) < 200:
        raise SystemExit("only %d towers; the map pull is short" % len(towers))
    paint()
    surfs, records = build_mesh(towers)
    total = sum(s.tri() for s in surfs)
    if total > 250000:
        raise SystemExit("too many triangles: %d" % total)
    cams = cameras(rd, records)
    meta = _pack(surfs, records, cams, ground_cells(records))
    if meta["gpu_bytes"] > 60 * 1048576:
        raise SystemExit("gpu estimate %.1f MB" % (meta["gpu_bytes"] / 1048576))
    heights = [r["h"] for r in records]
    if min(heights) < MIN_H - 0.05:
        raise SystemExit("a tower under 35 m got in")
    print("ok", meta["buildings"], "tris", meta["triangles"], "scan", meta["scanned"], "marks", meta["landmarks"])


if __name__ == "__main__":
    main()
