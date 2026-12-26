#!/usr/bin/env python3
"""Far Miami towers: map footprints (OpenStreetMap, ODbL) joined to the laser roofs in Runtime/data/lidar.

    python3 Runtime/skyline/build.py           # uses cache/ways.json.gz if it is already there
    python3 Runtime/skyline/build.py --fetch   # ask Overpass again

Writes towers.json.gz; model.py turns that into pack.bin. Names from the map are not stored.
The towers.json.gz of 25 December 2026 was read back out of the first pack, because the map download was not kept: same outlines and heights,
except eight towers whose outline that pack had replaced by an oval (marked "was": "oval"); a new run of this file gives them back.
"""
import gzip
import json
import os
import struct
import time
import urllib.request
import zlib

import numpy as np
import shapely
from shapely.geometry import LineString, Point, Polygon
from shapely.geometry.polygon import orient as orient_poly
from shapely.strtree import STRtree

import frame

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
CACHE = os.path.join(HERE, "cache")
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


STYLE = {"glass": 0, "balcony": 1, "stone": 2, "frame": 3}


def route_line():
    d = json.load(open(os.path.join(ROOT, "Runtime/director/paths/miami.json")))
    line = np.asarray(d["line"], float)
    step = float(d["step_m"])
    streets = d["streets"]
    en = np.stack([line[:, 0], -line[:, 2]], 1)
    return {"g": line, "step": step, "en": en, "streets": streets, "ls": LineString(en[::4])}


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


def export(towers):
    """Heights above the pavement, east and north metres. `body` carries the tower, `plant` what the scan saw on the roof."""
    out = []
    for b in towers:
        parts = [p for p in b.get("parts") or [] if p["h"] and min(p["h"], b["solid"]) > (p["mh"] or 0) + 2] or [{"ring": b["ring"], "mh": b.get("mh"), "h": b["solid"]}]
        body = [{"z0": round(float(p["mh"] or 0), 1), "z1": round(float(min(p["h"], b["solid"])), 1), "low": p["h"] < 28 and (p["mh"] or 0) < 1, "ring": np.round(p["ring"], 1).tolist()} for p in parts]
        top = max(p["z1"] for p in body)
        if b["solid"] > top + 4:                 # the mapped parts stop short of the roof: the whole outline goes on from there
            body.append({"z0": top, "z1": round(float(b["solid"]), 1), "low": False, "ring": np.round(b["ring"], 1).tolist()})
        plant = []
        for poly, z0, z1 in sorted(b.get("scan_vol") or [], key=lambda v: -v[0].area):
            lo, hi = z0 - GROUND, z1 - GROUND
            if hi >= b["solid"] - 1 and 14 <= poly.area <= 0.45 * b["area"] and 1.6 <= hi - lo <= 18:
                plant.append({"z0": round(max(lo, b["solid"] - 0.2), 1), "z1": round(max(hi, b["solid"] + 2.2), 1), "ring": np.round(np.asarray(poly.simplify(1.2).exterior.coords)[:-1, :2], 1).tolist()})
        out.append({"id": int(b["id"]), "h": round(float(b["solid"]), 1), "c": np.round(b["c"], 1).tolist(), "style": STYLE[b["style"]], "scan": bool(b["from_scan"]), "mark": False, "was": "real", "body": body, "plant": plant[:3]})
    credit = "Building outlines © OpenStreetMap contributors, ODbL 1.0. Heights USGS 3DEP and NOAA where scanned, else the map."
    with gzip.open(os.path.join(HERE, "towers.json.gz"), "wt") as f:
        json.dump({"credit": credit, "towers": out}, f, separators=(",", ":"))


def main():
    import sys
    rd = route_line()
    lon, lat = frame.ll(-2799.2, 843.0)          # the round trip has to land on the drive's metres
    back = np.asarray(frame.en(float(lon), float(lat)), float).reshape(2)
    if float(np.hypot(back[0] + 2799.2, back[1] - 843.0)) > 1.5:
        raise SystemExit("projection is off")
    towers = assemble(load_ways("--fetch" in sys.argv), rd)
    if len(towers) < 200:
        raise SystemExit("only %d towers; the map pull is short" % len(towers))
    export(towers)
    print("ok", len(towers), "towers; now run model.py")


if __name__ == "__main__":
    main()
