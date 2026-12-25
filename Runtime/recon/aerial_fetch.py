#!/usr/bin/env python3
"""Aerial and satellite photographs for far ground, in the same local metres as World/geo.py.
  pip install rasterio pyproj numpy pillow
  aerial_fetch.py [place..] [--layer near|far]   -> cache/aerial/<place>/<layer>.jpg + .json
JSON: west, south, step (m), width, height: pixel (c, r) has its centre at x = west + (c + .5) * step, y = south + (height - r - .5) * step
(x east, y north, origin = geo.Place(place) origin). Credits are in the JSON and must be shown in the app."""
import concurrent.futures as cf, json, math, pathlib, sys, time, urllib.error, urllib.parse, urllib.request
import numpy as np, rasterio
from rasterio.io import MemoryFile
from rasterio.transform import from_origin, from_bounds
from rasterio.warp import reproject, transform_bounds, Resampling
ROOT = pathlib.Path(__file__).resolve().parents[2]; OUT = ROOT/"cache/aerial"; UA = "aerial-photo-fetcher/1.0 python-urllib"
S2 = ("sentinel", "Contains modified Copernicus Sentinel data 2025-2026", "Copernicus open licence (free, attribution)")
NAIP = ("naip", "USGS, USDA, The National Map: Orthoimagery", "US public domain")
SWISS = ("swiss", "©swisstopo", "swisstopo free geodata (attribution)")
GSI = ("gsi", "Geospatial Information Authority of Japan, seamlessphoto tiles (edited)", "Public Data License 1.0 (attribution, say that it was edited)")
ICE = "https://atlas.lmi.is/loftmyndir/mosaic/1996/myrdalssandur_19960727_svaedi10_ortho_50cm_2_2.tif"
# place: origin lat, lon; near = (source, half size m, step m); far likewise; months = season for Sentinel
P = {"miami": (25.776693, -80.161792, (NAIP, 2500, .6), (S2, 20000, 10), "01/04"),
     "miami-ocean": (25.786415, -80.129587, (NAIP, 1800, .5), (S2, 20000, 10), "01/04"),
     "new-york": (40.7615, -73.9815, (NAIP, 2000, .5), (S2, 20000, 10), "06/09"),
     "dubai": (25.18247, 55.25182, (S2, 6000, 5), (S2, 25000, 10), "01/04"),
     "tokyo": (35.691878, 139.707671, (GSI, 1500, .6), (S2, 25000, 10), "04/11"),
     "amalfi": (40.625832, 14.498971, (S2, 4000, 5), (S2, 15000, 10), "05/09"),
     "norway": (67.947132, 13.137567, (S2, 5000, 5), (S2, 25000, 10), "06/08"),
     "iceland": (63.418266, -18.974994, (S2, 6000, 5), (S2, 30000, 10), "06/08"),
     "swiss-alps": (46.59081, 8.32729, (SWISS, 1500, .5), (SWISS, 5000, 2), "07/09")}

def get(url, data=None):
    h = {"User-Agent": UA, **({"Content-Type": "application/json"} if data else {})}
    for i in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, data=data, headers=h), timeout=60) as r: return r.read()
        except (urllib.error.URLError, TimeoutError) as e:      # also HTTP errors
            if i == 4 or getattr(e, "code", 500) in (400, 403, 404): raise
            time.sleep(3 * (i + 1))

class Grid:
    def __init__(g, lat, lon, half, step):
        g.crs = f"+proj=tmerc +lat_0={lat} +lon_0={lon} +k=1 +x_0=0 +y_0=0 +datum=WGS84 +units=m +no_defs"
        g.half, g.step, g.n = half, step, round(2 * half / step); g.tr = from_origin(-half, half, step, step)
        g.rgb = np.zeros((3, g.n, g.n), np.uint8); g.ll = transform_bounds(g.crs, "EPSG:4326", -half, -half, half, half)
    def put(g, arr, tr, crs):
        a = np.zeros_like(g.rgb); how = Resampling.bilinear
        for b in range(3): reproject(arr[b], a[b], src_transform=tr, src_crs=crs, dst_transform=g.tr, dst_crs=g.crs, resampling=how, src_nodata=0, dst_nodata=0)
        m = (g.rgb.max(0) == 0) & (a.max(0) > 0); g.rgb[:, m] = a[:, m]
    def cog(g, url):
        """Read only the needed window and overview of a remote GeoTIFF."""
        with rasterio.open("/vsicurl/" + url) as d:
            b = transform_bounds(g.crs, d.crs, -g.half, -g.half, g.half, g.half, densify_pts=21)
            l, s, r, t = max(b[0], d.bounds.left), max(b[1], d.bounds.bottom), min(b[2], d.bounds.right), min(b[3], d.bounds.top)
            if l >= r or s >= t: return
            w = d.window(l, s, r, t); k = max(1, g.step / d.res[0]); hw = (max(1, int(w.height / k)), max(1, int(w.width / k)))
            a = d.read([1, 2, 3] if d.count >= 3 else [1, 1, 1], window=w, out_shape=(3, *hw), resampling=Resampling.average)
            g.put(a, from_bounds(l, s, r, t, hw[1], hw[0]), d.crs)

def naip(g, _):
    l, s, r, t = transform_bounds("EPSG:4326", "EPSG:3857", *g.ll); n = math.ceil(g.n / 1300)   # small requests: large ones time out
    def one(ij):
        i, j = ij; b = (l + (r - l) * i / n, s + (t - s) * j / n, l + (r - l) * (i + 1) / n, s + (t - s) * (j + 1) / n); px = min(4000, math.ceil(g.n / n * 1.1))
        q = dict(bbox=",".join(map(str, b)), bboxSR=3857, imageSR=3857, size=f"{px},{px}", format="jpgpng", f="image", bandIds="0,1,2")
        for k in range(5):
            with MemoryFile(get("https://imagery.nationalmap.gov/arcgis/rest/services/USGSNAIPPlus/ImageServer/exportImage?" + urllib.parse.urlencode(q))) as m, m.open() as d: a = d.read([1, 2, 3])
            if ((a[0] > 90) & (a[1] < 30) & (a[2] > 90)).mean() < .05: break      # the server sometimes answers with a purple picture
            q["size"] = f"{px - 7 * (k + 1)},{px - 7 * (k + 1)}"
        else: raise SystemExit("NAIP keeps sending a damaged tile")
        return a, from_bounds(*b, a.shape[2], a.shape[1])
    with cf.ThreadPoolExecutor(3) as ex:
        for a, tr in ex.map(one, [(i, j) for i in range(n) for j in range(n)]): g.put(a, tr, "EPSG:3857")

def gsi(g, _, z=18):
    l, s, r, t = transform_bounds("EPSG:4326", "EPSG:3857", *g.ll); W = 20037508.342789244; T = 2 * W / 2**z
    x0, x1, y0, y1 = int((l + W) / T), int((r + W) / T), int((W - t) / T), int((W - s) / T)
    big = np.zeros((3, (y1 - y0 + 1) * 256, (x1 - x0 + 1) * 256), np.uint8)
    def one(q):
        x, y = q
        with MemoryFile(get(f"https://cyberjapandata.gsi.go.jp/xyz/seamlessphoto/{z}/{x}/{y}.jpg")) as m, m.open() as d: big[:, (y - y0) * 256:(y - y0 + 1) * 256, (x - x0) * 256:(x - x0 + 1) * 256] = d.read([1, 2, 3])
    with cf.ThreadPoolExecutor(4) as ex: list(ex.map(one, [(x, y) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1)]))
    g.put(big, from_bounds(x0 * T - W, W - (y1 + 1) * T, (x1 + 1) * T - W, W - y0 * T, big.shape[2], big.shape[1]), "EPSG:3857")

def swiss(g, _):
    u = "https://data.geo.admin.ch/api/stac/v0.9/collections/ch.swisstopo.swissimage-dop10/items?limit=100&bbox=" + ",".join(map(str, g.ll)); best = {}
    while u:
        d = json.loads(get(u)); u = next((k["href"] for k in d.get("links", []) if k["rel"] == "next"), None)
        for f in d["features"]:
            _, year, tile = f["id"].rsplit("_", 2); kind = "_2_2056" if g.step >= 2 else "_0.1_2056"
            h = next((a["href"] for k, a in f["assets"].items() if kind in k), None)
            if h and year > best.get(tile, ("", ""))[0]: best[tile] = (year, h)
    for _, h in best.values(): g.cog(h)

def sentinel(g, months):
    a, b = months.split("/"); items = []
    for y in (2026, 2025):
        q = dict(collections=["sentinel-2-l2a"], bbox=list(g.ll), datetime=f"{y}-{a}-01T00:00:00Z/{y}-{b}-28T00:00:00Z", query={"eo:cloud_cover": {"lt": 15}}, limit=100)
        items += json.loads(get("https://earth-search.aws.element84.com/v1/search", json.dumps(q).encode()))["features"]
    items.sort(key=lambda f: f["properties"]["eo:cloud_cover"] + f["properties"].get("s2:nodata_pixel_percentage", 0) / 3);   # a scene cut by the edge of the orbit is as bad as clouds
    g.used = []; tiles = {}
    for f in items: tiles.setdefault(f["id"].split("_")[1], []).append(f)
    for f in [t[k] for k in range(8) for t in tiles.values() if k < len(t)]:   # clearest of every tile first; the rest only fills what is still empty
        if (g.rgb.max(0) == 0).mean() < .002: break
        g.cog(f["assets"]["visual"]["href"]); g.used.append(f["id"])

if __name__ == "__main__":
    from PIL import Image
    a = sys.argv[1:]; layer = a[a.index("--layer") + 1] if "--layer" in a else None; want = [x for x in a if x in P] or list(P)
    for p in want:
        lat, lon, near, far, months = P[p]
        for name, ((src, credit, lic), half, step) in (("near", near), ("far", far)):
            f = OUT/p/f"{name}.jpg"
            if layer not in (None, name) or f.exists(): continue
            g = Grid(lat, lon, half, step); globals()[src](g, months); f.parent.mkdir(parents=True, exist_ok=True)
            Image.fromarray(g.rgb.transpose(1, 2, 0)).save(f, quality=92)
            empty = float((g.rgb.max(0) == 0).mean())
            f.with_suffix(".json").write_text(json.dumps(dict(place=p, origin=[lat, lon], west=-half, south=-half, step=step, width=g.n, height=g.n, credit=credit, licence=lic, scenes=getattr(g, "used", []), empty=round(empty, 4)), indent=1, ensure_ascii=False))
            print(p, name, src, g.n, f"empty {empty:.1%}", f.stat().st_size // 1000, "kB", flush=True)
