"""Download open geodata for the real places and convert it to local metres (cache/geo/<place>/).

    python3 World/geo_fetch.py amalfi tokyo:7 ...      # place, or place:chapter; needs: pip install numpy shapely pyproj rasterio osmium pyarrow lxml
Only this tool needs those packages; World/geo.py reads the result with numpy alone (works inside Blender).
Addresses, licences, credits and checksums: World/geo_sources.json. Nothing fetched here is ever committed.
"""
import concurrent.futures as cf
import hashlib
import io
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.request
import zipfile

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CACHE = os.environ.get("P992_GEO", os.path.join(ROOT, "cache", "geo"))
DL = os.path.join(CACHE, "_dl")
os.environ.setdefault("GDAL_DISABLE_READDIR_ON_OPEN", "EMPTY_DIR")
os.environ.setdefault("GDAL_HTTP_MAX_RETRY", "4")
os.environ.setdefault("CPL_VSIL_CURL_NON_CACHED", "/vsicurl/https://ftp.lmi.is")
SRC = json.load(open(os.path.join(HERE, "geo_sources.json")))
UA = {"User-Agent": "geo-fetch/1.0"}


# ---------------------------------------------------------------- download
def _open(url, headers=None, timeout=120):
    return urllib.request.urlopen(urllib.request.Request(url, headers={**UA, **(headers or {})}), timeout=timeout)


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def get(key):
    """Download one entry of geo_sources.json['files']; fixed files must match their checksum."""
    e = SRC["files"][key]
    os.makedirs(DL, exist_ok=True)
    path = os.path.join(DL, e.get("as") or key)
    if not os.path.exists(path):
        tmp = f"{path}.part{os.getpid()}"
        for attempt in range(4):
            try:
                with _open(e["url"]) as r, open(tmp, "wb") as f:
                    while b := r.read(1 << 20):
                        f.write(b)
                break
            except OSError as err:
                if attempt == 3:
                    raise RuntimeError(f"{key}: {err}") from err
        os.replace(tmp, path)
    want = e.get("sha256")
    if want:
        ok_flag = path + ".ok"
        if not (os.path.exists(ok_flag) and open(ok_flag).read() == want):
            have = sha256(path)
            if have != want:
                if e.get("moving"):   # daily OpenStreetMap extracts: the address is fixed, the content is not
                    print(f"note: {key} is a newer extract than the one used on {e['seen']}")
                else:
                    os.remove(path)
                    raise RuntimeError(f"{key}: checksum differs ({have})")
            else:
                open(ok_flag, "w").write(want)
    return path


class HttpFile(io.RawIOBase):
    """Seekable read-only view of a remote file through range requests."""

    def __init__(self, url, size=None):
        self.url, self.pos = url, 0
        self.size_ = size or int(_open_head(url))

    def seekable(self): return True
    def readable(self): return True
    def tell(self): return self.pos

    def seek(self, o, w=0):
        self.pos = (0, self.pos, self.size_)[w] + o
        return self.pos

    def readinto(self, b):
        if self.pos >= self.size_:
            return 0
        end = min(self.pos + len(b), self.size_) - 1
        for attempt in range(4):
            try:
                with _open(self.url, {"Range": f"bytes={self.pos}-{end}"}) as r:
                    d = r.read()
                break
            except OSError:
                if attempt == 3:
                    raise
        b[:len(d)] = d
        self.pos += len(d)
        return len(d)


def _open_head(url):
    with urllib.request.urlopen(urllib.request.Request(url, method="HEAD", headers=UA), timeout=60) as r:
        return r.headers["content-length"]


# ---------------------------------------------------------------- local frame
class Frame:
    """Local metres: x east, y north (transverse Mercator at the origin, scale 1), z metres above the source's sea level."""

    def __init__(self, lat, lon):
        from pyproj import CRS, Transformer
        self.lat, self.lon = lat, lon
        self.crs = CRS.from_proj4(f"+proj=tmerc +lat_0={lat} +lon_0={lon} +k=1 +x_0=0 +y_0=0 +datum=WGS84 +units=m")
        self.T = Transformer
        self._f = Transformer.from_crs(4326, self.crs, always_xy=True)
        self._i = Transformer.from_crs(self.crs, 4326, always_xy=True)

    def xy(self, lon, lat):
        x, y = self._f.transform(np.asarray(lon, float), np.asarray(lat, float))
        return np.stack([x, y], -1)

    def lonlat(self, xy):
        xy = np.asarray(xy, float)
        return np.stack(self._i.transform(xy[..., 0], xy[..., 1]), -1)

    def bbox(self, r, pad=0):
        """lon/lat box of the square of half-size r metres (or (x0, y0, x1, y1))."""
        x0, y0, x1, y1 = r if isinstance(r, (tuple, list)) else (-r, -r, r, r)
        c = self.lonlat([[x0 - pad, y0 - pad], [x1 + pad, y0 - pad], [x0 - pad, y1 + pad], [x1 + pad, y1 + pad]])
        return c[:, 0].min(), c[:, 1].min(), c[:, 0].max(), c[:, 1].max()


# ---------------------------------------------------------------- terrain
def grid(frame, paths, box, step, nodata_to=np.nan, clamp_nodata=(-1000, 9000), order=1):
    """Resample raster files (first valid wins) to a local grid {x0, y0, step, z[row = y, col = x]}."""
    import rasterio
    from rasterio.windows import Window, from_bounds
    from scipy.ndimage import map_coordinates
    x0, y0, x1, y1 = box
    nx, ny = int(round((x1 - x0) / step)) + 1, int(round((y1 - y0) / step)) + 1
    X, Y = np.meshgrid(x0 + step * np.arange(nx), y0 + step * np.arange(ny))
    out = np.full(X.shape, np.nan)
    for p in paths:
        for attempt in range(4):      # remote files sometimes answer the first request badly
            try:
                src = rasterio.open(p)
                break
            except rasterio.errors.RasterioIOError:
                if attempt == 3 or not p.startswith("/vsi"):
                    raise
                time.sleep(2)
        with src as d:
            T = frame.T.from_crs(frame.crs, d.crs, always_xy=True)
            U, V = T.transform(X, Y)
            b = d.bounds
            u0, u1 = max(U.min() - 5 * d.res[0], b.left), min(U.max() + 5 * d.res[0], b.right)
            v0, v1 = max(V.min() - 5 * d.res[1], b.bottom), min(V.max() + 5 * d.res[1], b.top)
            if u0 >= u1 or v0 >= v1:
                continue
            w = from_bounds(u0, v0, u1, v1, d.transform)
            r0, c0 = max(0, math.floor(w.row_off + 1e-6)), max(0, math.floor(w.col_off + 1e-6))
            w = Window(c0, r0, min(d.width, math.ceil(w.col_off + w.width - 1e-6)) - c0, min(d.height, math.ceil(w.row_off + w.height - 1e-6)) - r0)
            a = d.read(1, window=w).astype(float)
            tr = d.window_transform(w)
            bad = ~np.isfinite(a) | (a < clamp_nodata[0]) | (a > clamp_nodata[1])
            if d.nodata is not None:
                bad |= a == d.nodata
            a[bad] = np.nan
            c, r = (U - tr.c) / tr.a - 0.5, (V - tr.f) / tr.e - 0.5
            good = np.isfinite(a).astype(float)
            z = map_coordinates(np.nan_to_num(a), [r, c], order=order, cval=0, mode="constant")
            g = map_coordinates(good, [r, c], order=order, cval=0, mode="constant")
            z = np.where(g > (0.02 if order == 1 else 0.5), z / np.maximum(g, 1e-9), np.nan)
            out = np.where(np.isfinite(out), out, z)
    if nodata_to is not None:
        out = np.where(np.isfinite(out), out, nodata_to)
    return {"x0": x0, "y0": y0, "step": step, "z": out.astype(np.float32)}


def sample(g, xy):
    """Bilinear height of a grid at local points."""
    xy = np.asarray(xy, float)
    z = g["z"]
    c = np.clip((xy[..., 0] - g["x0"]) / g["step"], 0, z.shape[1] - 1.001)
    r = np.clip((xy[..., 1] - g["y0"]) / g["step"], 0, z.shape[0] - 1.001)
    i, j = r.astype(int), c.astype(int)
    u, v = r - i, c - j
    return z[i, j] * (1 - u) * (1 - v) + z[i + 1, j] * u * (1 - v) + z[i, j + 1] * (1 - u) * v + z[i + 1, j + 1] * u * v


# ---------------------------------------------------------------- OpenStreetMap (regional extract, ODbL)
def osm(path, frame, box):
    """Nodes with tags, ways and multipolygon areas inside the box, as dicts {id, tags, xy|rings}."""
    import osmium
    lo0, la0, lo1, la1 = frame.bbox(box)
    cache = f"{path}.{hashlib.md5(repr((lo0, la0, lo1, la1)).encode()).hexdigest()[:10]}.osm.pbf"
    if not os.path.exists(cache):
        tmp = cache.replace(".osm.pbf", f".tmp{os.getpid()}.osm.pbf")
        if shutil.which("osmium"):          # apt install osmium-tool: seconds instead of minutes
            subprocess.run(["osmium", "extract", "-s", "smart", "-b", f"{lo0},{la0},{lo1},{la1}", path, "-o", tmp, "--overwrite", "--no-progress"], check=True)
        else:
            inside = {o.id for o in osmium.FileProcessor(path, osmium.osm.NODE) if lo0 <= o.lon <= lo1 and la0 <= o.lat <= la1}
            with osmium.BackReferenceWriter(tmp, ref_src=path, overwrite=True) as w:
                for o in osmium.FileProcessor(path):
                    if (o.is_node() and o.id in inside and len(o.tags)) or (o.is_way() and any(n.ref in inside for n in o.nodes)):
                        w.add(o)
        os.replace(tmp, cache)
    nodes, ways, areas = [], [], []
    for o in osmium.FileProcessor(cache).with_areas():
        t = dict(o.tags)
        if o.is_node():
            if t:
                nodes.append({"id": f"n{o.id}", "tags": t, "xy": frame.xy(o.lon, o.lat).tolist()})
        elif o.is_way():
            if t:
                ll = [(n.lon, n.lat) for n in o.nodes if n.location.valid()]
                if len(ll) > 1:
                    ways.append({"id": f"w{o.id}", "tags": t, "xy": frame.xy(*np.array(ll).T).round(2).tolist()})
        elif o.is_area():
            for ring in o.outer_rings():
                rs = [[(n.lon, n.lat) for n in ring]] + [[(n.lon, n.lat) for n in h] for h in o.inner_rings(ring)]
                areas.append({"id": ("w" if o.from_way() else "r") + str(o.orig_id()), "tags": t,
                              "rings": [frame.xy(*np.array(r).T).round(2).tolist() for r in rs]})
    return nodes, ways, areas


ROADS = {"motorway", "motorway_link", "trunk", "trunk_link", "primary", "primary_link", "secondary", "secondary_link", "tertiary",
         "tertiary_link", "unclassified", "residential", "living_street", "service", "pedestrian", "footway", "steps", "path", "track", "cycleway"}
WIDTH = {"motorway": 3.65, "trunk": 3.5, "primary": 3.3, "secondary": 3.25, "tertiary": 3.0}


def num(s, default=None):
    m = re.match(r"\s*(-?\d+(\.\d+)?)", str(s or ""))
    return float(m[1]) if m else default


def roads_from(ways):
    """Road dicts. 'lanes', 'width' are None when the map does not say; lanes_guess is ours."""
    out = []
    for w in ways:
        t = w["tags"]
        k = t.get("highway")
        if k not in ROADS or t.get("area") == "yes":
            continue
        ow = {"yes": 1, "true": 1, "1": 1, "-1": -1}.get(t.get("oneway"), 1 if k.startswith("motorway") or t.get("junction") == "roundabout" else 0)
        n = num(t.get("lanes"))
        out.append({"id": w["id"], "kind": k, "name": t.get("name:en") or t.get("name"), "name_local": t.get("name"), "ref": t.get("ref"), "xy": w["xy"],
                    "lanes": int(n) if n else None, "lanes_forward": num(t.get("lanes:forward")), "lanes_backward": num(t.get("lanes:backward")),
                    "lanes_guess": int(n) if n else (1 if ow else 2), "oneway": ow, "width": num(t.get("width")), "surface": t.get("surface"),
                    "maxspeed": t.get("maxspeed"), "bridge": t.get("bridge") not in (None, "no"), "tunnel": t.get("tunnel") not in (None, "no"),
                    "layer": int(num(t.get("layer"), 0)), "turn_lanes": t.get("turn:lanes"), "sidewalk": t.get("sidewalk"), "lit": t.get("lit")})
    return out


KEEP_LINE = ("barrier", "natural", "railway", "waterway", "man_made", "power", "aerialway")
KEEP_AREA = ("natural", "landuse", "leisure", "water", "waterway", "man_made", "amenity", "place", "aeroway", "area:highway")
KEEP_NODE = ("natural", "highway", "barrier", "amenity", "tourism", "historic", "man_made", "place", "power", "shop", "traffic_sign", "emergency", "leisure")


def split(nodes, ways, areas):
    lines = [w for w in ways if any(k in w["tags"] for k in KEEP_LINE)]
    ar = [a for a in areas if any(k in a["tags"] for k in KEEP_AREA) and "building" not in a["tags"]]
    pts = [n for n in nodes if any(k in n["tags"] for k in KEEP_NODE)]
    return lines, ar, pts


# ---------------------------------------------------------------- Overture Maps (buildings with heights; ODbL)
def overture_bucket(rel, theme, typ):
    """Every file of one theme, listed by Overture's own public bucket. Slower than the index: each file's footer then says whether it touches the box."""
    host = "https://overturemaps-us-west-2.s3.us-west-2.amazonaws.com"

    def ls(q):
        out, tok = [], ""
        while True:
            t = _open(f"{host}/?list-type=2&{q}" + (f"&continuation-token={urllib.parse.quote(tok, safe='')}" if tok else "")).read().decode()
            out += re.findall(r"<(?:Key|Prefix)>([^<]+)</", t)
            m = re.search(r"<NextContinuationToken>([^<]+)<", t)
            if not m:
                return out
            tok = m[1]
    files = [k for k in ls(f"prefix=release/{rel}/theme={theme}/type={typ}/") if k.endswith(".parquet")]
    if not files:
        new = sorted(m[1] for k in ls("prefix=release/&delimiter=/") if (m := re.search(r"release/(\d{4}-\d\d-\d\d\.\d+)/$", k)))[-1]
        print(f"note: Overture release {rel} is gone, using {new}")
        files = [k for k in ls(f"prefix=release/{new}/theme={theme}/type={typ}/") if k.endswith(".parquet")]
    return [f"{host}/{urllib.parse.quote(k)}" for k in files]


def overture(theme, typ, bb, columns):
    """Rows of one Overture release whose box meets bb (lon0, lat0, lon1, lat1). Falls back to the newest release."""
    import pyarrow.parquet as pq
    import pyarrow.compute as pc
    rel = SRC["overture"]["release"]
    stac = "https://stac.overturemaps.org"
    hit = None
    try:
        col = json.load(_open(f"{stac}/{rel}/{theme}/{typ}/collection.json"))
    except OSError:
        try:
            cat = json.load(_open(f"{stac}/catalog.json"))
        except OSError:                                                # the index is out of reach: the public bucket itself lists the same files
            hit = overture_bucket(rel, theme, typ)
    if hit is None and "col" not in locals():
        rel = sorted(m[0] for l in cat["links"] if (m := re.search(r"\d{4}-\d\d-\d\d\.\d", l["href"])))[-1]
        print(f"note: Overture release {SRC['overture']['release']} is gone, using {rel}")
        col = json.load(_open(f"{stac}/{rel}/{theme}/{typ}/collection.json"))
    if hit is None:
        boxes = col["extent"]["spatial"]["bbox"]
        items = [l["href"] for l in col["links"] if l["rel"] == "item"]
        boxes = boxes[1:] if len(boxes) == len(items) + 1 else boxes
        hit = [u for u, b in zip(items, boxes) if b[0] < bb[2] and b[2] > bb[0] and b[1] < bb[3] and b[3] > bb[1]]
    rows = []

    def one(item):
        url = item if item.endswith(".parquet") else next(
            a["href"] for a in json.load(_open(item))["assets"].values() if a["href"].startswith("https") and "amazonaws" in a["href"])
        f = pq.ParquetFile(io.BufferedReader(HttpFile(url), 1 << 20))
        names = [f.schema.column(i).path for i in range(len(f.schema))]
        ix = {k: names.index(f"bbox.{k}") for k in ("xmin", "xmax", "ymin", "ymax")}
        got = []
        for g in range(f.metadata.num_row_groups):
            m = f.metadata.row_group(g)
            s = {k: m.column(i).statistics for k, i in ix.items()}
            if s["xmin"].min > bb[2] or s["xmax"].max < bb[0] or s["ymin"].min > bb[3] or s["ymax"].max < bb[1]:
                continue
            t = f.read_row_group(g, columns=["id", "geometry", "bbox", *columns])
            b = t["bbox"].combine_chunks()
            k = pc.and_(pc.and_(pc.less(b.field("xmin"), bb[2]), pc.greater(b.field("xmax"), bb[0])),
                        pc.and_(pc.less(b.field("ymin"), bb[3]), pc.greater(b.field("ymax"), bb[1])))
            got += t.filter(k).to_pylist()
        return got
    with cf.ThreadPoolExecutor(6) as ex:
        for r in ex.map(one, hit):
            rows += r
    return rows


def polygons(wkb_or_geom, frame):
    """Local rings [[outer], [hole], ...] of each polygon in a WKB geometry."""
    from shapely import from_wkb
    g = from_wkb(wkb_or_geom) if isinstance(wkb_or_geom, (bytes, bytearray)) else wkb_or_geom
    gs = g.geoms if hasattr(g, "geoms") else [g]
    return [[frame.xy(*np.array(r.coords)[:, :2].T).round(2).tolist() for r in (p.exterior, *p.interiors)] for p in gs if p.geom_type == "Polygon"]


def buildings_overture(frame, box, terrain, floor_h=3.1):
    """Building dicts with height and where the height came from ('surveyed_or_modelled' | 'floors' | None)."""
    cols = ["names", "height", "min_height", "num_floors", "class", "subtype", "roof_shape", "roof_height", "facade_material", "facade_color", "sources"]
    bb = frame.bbox(box)
    out = []
    for typ in ("building", "building_part"):
        for r in overture("buildings", typ, bb, cols + (["has_parts"] if typ == "building" else ["building_id"])):
            for rings in polygons(r["geometry"], frame):
                h, src = r["height"], "height"
                if not h and r["num_floors"]:
                    h, src = r["num_floors"] * floor_h, "floors"
                if not h:
                    src = None
                z = sample(terrain, np.array(rings[0]))
                z = z[np.isfinite(z)]
                nm = (r["names"] or {}).get("primary")
                s = (r["sources"] or [{}])[0]
                out.append({"id": r["id"], "ref": (s.get("record_id") or "").split("@")[0], "source": s.get("dataset"), "name": nm, "kind": r.get("class") or r.get("subtype"), "rings": rings,
                            "ground": [float(z.min()), float(z.max())] if len(z) else [0.0, 0.0], "height": h, "height_from": src, "min_height": r["min_height"],
                            "floors": r["num_floors"], "roof": r["roof_shape"], "facade": r["facade_material"], "colour": r["facade_color"],
                            "part_of": r.get("building_id"), "has_parts": bool(r.get("has_parts"))})
    return out


# ---------------------------------------------------------------- route and output
def chain(roads, pred, start, end, snap=35.0):
    """Shortest path along the ways chosen by pred between the nodes nearest to two local points."""
    import heapq
    nb, pos = {}, {}
    key = lambda p: (round(p[0], 1), round(p[1], 1))
    for r in roads:
        if not pred(r):
            continue
        for a, b in zip(r["xy"], r["xy"][1:]):
            ka, kb = key(a), key(b)
            pos[ka], pos[kb] = a, b
            d = math.dist(a, b)
            if r["oneway"] >= 0:
                nb.setdefault(ka, []).append((kb, d, r["id"]))
            if r["oneway"] <= 0:
                nb.setdefault(kb, []).append((ka, d, r["id"]))
    # every node within `snap` metres may be the start or end, so that a point beside a dual carriageway picks the right side
    def near(p):
        d = {k: math.dist(q, p) for k, q in pos.items()}
        m = min(d.values())
        return {k: v for k, v in d.items() if v <= max(snap, m)}
    starts, ends = near(start), near(end)
    best = {k: 2 * v for k, v in starts.items()}
    prev, q = {}, [(v, k) for k, v in best.items()]
    heapq.heapify(q)
    while q:
        d, k = heapq.heappop(q)
        if d > best[k]:
            continue
        for k2, l, i in nb.get(k, []):
            if d + l < best.get(k2, 1e18):
                best[k2] = d + l
                prev[k2] = (k, i)
                heapq.heappush(q, (d + l, k2))
    e = min((k for k in ends if k in best), key=lambda k: best[k] + 2 * ends[k], default=None)
    if e is None:
        raise RuntimeError("route: start and end are not connected")
    pts, ids = [pos[e]], []
    while e in prev:
        e, i = prev[e]
        pts.append(pos[e])
        ids.append(i)
    return np.array(pts[::-1]), list(dict.fromkeys(ids[::-1]))


def resample(xy, step=5.0, smooth=0.0):
    """Even spacing; optional Gaussian smoothing (metres) removes map kinks, ends stay fixed."""
    xy = np.asarray(xy, float)
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(xy, axis=0).T))]
    fine = np.arange(0, s[-1], 1.0)
    p = np.stack([np.interp(fine, s, xy[:, i]) for i in range(2)], -1)
    if smooth:
        from scipy.ndimage import gaussian_filter1d
        ext = np.r_[2 * p[:1] - p[60:0:-1], p, 2 * p[-1:] - p[-2:-62:-1]]
        p = gaussian_filter1d(ext, smooth, axis=0)[60:-60]
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]
    t = np.linspace(0, s[-1], max(2, int(round(s[-1] / step)) + 1))
    return np.stack([np.interp(t, s, p[:, i]) for i in range(2)], -1)


def write(slug, frame, route, terrain, buildings, roads, water, lines, areas, points, meshes=None, extra=None):
    """cache/geo/<slug>/place.json + place.npz (terrain grids, meshes)."""
    slug, _, ch = slug.partition(":")
    d = os.path.join(CACHE, slug, *([f"ch{int(ch):02d}"] if ch else []))
    os.makedirs(d, exist_ok=True)
    arr = {}
    for i, g in enumerate(terrain):
        arr[f"t{i}_z"] = g["z"]
        arr[f"t{i}_m"] = np.array([g["x0"], g["y0"], g["step"]])
    for k, (v, f, c) in (meshes or {}).items():
        arr[f"m_{k}_v"], arr[f"m_{k}_f"], arr[f"m_{k}_c"] = np.asarray(v, np.float32), np.asarray(f, np.int32), np.asarray(c, np.int16)
    np.savez_compressed(os.path.join(d, "place.npz"), **arr)
    p = SRC["places"][slug]
    json.dump({"schema": "p992.geo/1", "place": slug, "origin": {"lat": frame.lat, "lon": frame.lon}, "axes": "x east, y north, z up; metres",
               "credits": [SRC["licences"][c]["credit"] for c in p["credits"]], "route": route, "buildings": buildings, "roads": roads, "water": water,
               "lines": lines, "areas": areas, "points": points, "extra": extra or {}}, open(os.path.join(d, "place.json"), "w"), ensure_ascii=False,
              default=lambda o: o.item() if hasattr(o, "item") else o.tolist())
    n_h = sum(1 for b in buildings if b["height"])
    print(f"{slug}{':' + ch if ch else ''}: route {route['length']:.0f} m, {len(buildings)} buildings ({n_h} with height), {len(roads)} roads, {len(water)} water areas, "
          f"{len(meshes or {})} meshes, {os.path.getsize(os.path.join(d, 'place.npz')) / 1e6:.1f} MB")


if __name__ == "__main__":
    sys.path.insert(0, HERE)
    import geo_places
    for s in sys.argv[1:] or sorted(geo_places.FETCH):
        geo_places.FETCH[s.split(":")[0]](*([s] if ":" in s else []))
