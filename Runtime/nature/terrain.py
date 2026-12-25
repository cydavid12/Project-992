"""Real terrain for the engine: python3 Runtime/nature/terrain.py swiss-alps [--chapter n]  -> cache/worlds/<slug>/terrain/{index.json, nodes.bin}
Heights: World/geo.py (swisstopo, Kartverket, IslandsDEM, TINITALY; Copernicus far away), cut to the road. Colour: SWISSIMAGE (swisstopo, open data, credit) in Switzerland, else Sentinel-2 cloudless 2016 by EOX (CC BY 4.0).
Quadtree of 64 x 64 quads, 128 m nodes with 2 m quads near the drive, doubling outward. Node record: heights float32 65 x 65, normal.xz + snow catch + sky view RGBA8 130 x 130 (one texel of border), colour + rock RGBA8 130 x 130."""
import concurrent.futures as cf, io, json, math, os, sys, time, urllib.request
import cv2, numpy as np
from scipy import ndimage
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.path.insert(0, f"{ROOT}/World")
Q, LEAF, PX = 64, 128., 130
CREDIT = {"swiss": "Orthophoto SWISSIMAGE: (c) swisstopo", "s2": "Sentinel-2 cloudless - https://s2maps.eu by EOX IT Services GmbH (contains modified Copernicus Sentinel data 2016), CC BY 4.0"}
STYLE = {   # rock layer, second rock, ground, snow line m, wind the snow comes from
    "swiss-alps": dict(rock="rock_alps", rock2="rock_gneiss", low="meadow", high="alpine", scree="scree", snow_line=2750, tint="8b8a86"), "norway": dict(rock="rock_gneiss", rock2="rock_alps", low="heath", high="heath", scree="stones", snow_line=1500, tint="77767a"),
    "iceland": dict(rock="rock_lava", rock2="rock_lava", low="moss", high="gravel", scree="gravel", snow_line=1300, tint="4a4643"), "amalfi": dict(rock="rock_lime", rock2="rock_lime", low="lawn_dry", high="heath", scree="gravel", snow_line=9000, tint="b0a794")}
def fetch(u, p):
    if not os.path.exists(p):
        os.makedirs(os.path.dirname(p), exist_ok=True)
        for i in range(5):
            try: d = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "asset-fetch/1.0"}), timeout=40).read(); open(p, "wb").write(d); break
            except urllib.error.HTTPError as e:
                if e.code in (400, 404): open(p, "wb").write(b""); break
                time.sleep(3 * i + 2)
            except Exception: time.sleep(3 * i + 2)
    return p
class Photo:
    """Aerial colour in local metres: each level samples the web-mercator zoom that fits its texel."""
    def __init__(s, slug, lat, lon):
        import pyproj
        s.src = "swiss" if slug == "swiss-alps" else "s2"; s.maxz = 17 if s.src == "swiss" else 14; s.lat = lat; s.crs = pyproj.Transformer.from_crs(f"+proj=aeqd +lat_0={lat} +lon_0={lon} +datum=WGS84 +units=m", 3857, always_xy=True); s.c = {}
    def tile(s, z, x, y):
        k = (z, x, y)
        if k not in s.c:
            u = f"https://wmts.geo.admin.ch/1.0.0/ch.swisstopo.swissimage/default/current/3857/{z}/{x}/{y}.jpeg" if s.src == "swiss" else f"https://tiles.maps.eox.at/wmts/1.0.0/s2cloudless_3857/default/g/{z}/{y}/{x}.jpg"
            a = cv2.imread(fetch(u, f"{ROOT}/cache/nature/photo/{s.src}/{z}/{x}_{y}.jpg")); s.c[k] = a if a is not None and a.shape[0] == 256 else np.full((256, 256, 3), 110, np.uint8)
        return s.c[k]
    def grid(s, x0, y0, x1, y1, step):         # picture of a box (row 0 = south), about `step` metres per texel
        z = int(np.clip(round(math.log2(40075016.7 * math.cos(math.radians(s.lat)) / 256 / step)), 5, s.maxz)); n = 2 ** z; W = 40075016.6856; nx, ny = max(2, int((x1 - x0) / step)), max(2, int((y1 - y0) / step)); X, Y = np.meshgrid(x0 + (np.arange(nx) + .5) * (x1 - x0) / nx, y0 + (np.arange(ny) + .5) * (y1 - y0) / ny)
        gx, gy = np.meshgrid(np.linspace(x0, x1, 17), np.linspace(y0, y1, 17)); mx, my = s.crs.transform(gx, gy); up = lambda m: cv2.remap(m.astype(np.float32), ((X - x0) / (x1 - x0) * 16).astype(np.float32), ((Y - y0) / (y1 - y0) * 16).astype(np.float32), cv2.INTER_LINEAR); px, py = up((mx / W + .5) * n * 256), up((.5 - my / W) * n * 256)
        a, b, c, d = int(px.min() // 256), int(px.max() // 256), int(py.min() // 256), int(py.max() // 256); need = [(z, i, j) for i in range(a, b + 1) for j in range(c, d + 1)]
        with cf.ThreadPoolExecutor(6) as ex: list(ex.map(lambda k: s.tile(*k), need))
        M = np.vstack([np.hstack([s.tile(z, i, j) for i in range(a, b + 1)]) for j in range(c, d + 1)]); return cv2.remap(M, (px - a * 256 - .5).astype(np.float32), (py - c * 256 - .5).astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)[..., ::-1], z
def sample(g, X, Y): return ndimage.map_coordinates(g["z"], [(Y - g["y0"]) / g["step"], (X - g["x0"]) / g["step"]], order=1, mode="nearest")
def main(slug, ch=None):
    import geo
    t0 = time.time(); p = geo.Place(slug, ch) if ch else geo.Place(slug); G = [dict(g) for g in p.terrain]
    try: b = p.benched(); G[0] = dict(b) if isinstance(b, dict) else dict(G[0], z=b)
    except Exception as e: print("not cut to the road:", repr(e)[:100])
    for g in G: g["z"] = np.nan_to_num(np.asarray(g["z"], np.float32), nan=float(np.nanmin(g["z"]))); print("grid", g["z"].shape, "step", g["step"], "height", g["z"].min(), g["z"].max())
    lat, lon = p.origin[:2] if not isinstance(p.origin, dict) else (p.origin["lat"], p.origin["lon"]); near, far = G[0], G[-1]; box = lambda g: (g["x0"], g["y0"], g["x0"] + (g["z"].shape[1] - 1) * g["step"], g["y0"] + (g["z"].shape[0] - 1) * g["step"]); nb, fb = box(near), box(far)
    def H(X, Y):
        a = sample(far, X, Y)
        if near is far: return a
        w = np.clip(np.minimum(np.minimum(X - nb[0], nb[2] - X), np.minimum(Y - nb[1], nb[3] - Y)) / 160, 0, 1); return a if not (w > 0).any() else a * (1 - w) + sample(near, X, Y) * w
    ph = Photo(slug, lat, lon); size = LEAF
    while size < max(fb[2] - fb[0], fb[3] - fb[1]): size *= 2
    cx, cz = (fb[0] + fb[2]) / 2, -(fb[1] + fb[3]) / 2; rx, rz = round((cx - size / 2) / LEAF) * LEAF, round((cz - size / 2) / LEAF) * LEAF; levels = int(round(math.log2(size / LEAF))); nodes = []; blob = open_out(slug); at = 0
    for L in range(levels, -1, -1):           # one level at a time as one picture, then cut
        s = LEAF * 2 ** L; b = fb if s / Q >= near["step"] * 7.9 else (nb[0] + 40, nb[1] + 40, nb[2] - 40, nb[3] - 40); i0, i1 = max(0, math.floor((b[0] - rx) / s)), math.ceil((b[2] - rx) / s); j0, j1 = max(0, math.floor((-b[3] - rz) / s)), math.ceil((-b[1] - rz) / s)
        if L < levels: par = {(n[1], n[2]) for n in nodes if n[0] == L + 1}; i0, i1, j0, j1 = i0 // 2 * 2, -(-i1 // 2) * 2, j0 // 2 * 2, -(-j1 // 2) * 2
        B = 16; tx = s / 128; done = 0           # blocks of nodes keep memory small
        for bi in range(i0, i1, B):
            for bj in range(j0, j1, B):
                ni, nj = min(B, i1 - bi), min(B, j1 - bj); x0, z0 = rx + bi * s, rz + bj * s; m = 24; nx, nz = ni * 128 + 2 * m, nj * 128 + 2 * m; xs, zs = x0 + (np.arange(nx) - m + .5) * tx, z0 + (np.arange(nz) - m + .5) * tx; X, Zz = np.meshgrid(xs, zs); h = H(X, -Zz)
                gz, gx = np.gradient(h, tx); nl = 1 / np.sqrt(1 + gx * gx + gz * gz); slope = np.degrees(np.arccos(nl)); sky = np.ones_like(h)
                for q in (2, 5, 11): sky -= .30 * np.clip((ndimage.gaussian_filter(h, q) - h) / (q * tx) * 1.6, -.25, 1)
                catch = np.clip(.5 + (ndimage.gaussian_filter(h, 4) - h) / (4 * tx) * 2.2, 0, 1) * np.clip((62 - slope) / 30, 0, 1); im, z = ph.grid(xs[0] - tx / 2, -zs[-1] - tx / 2, xs[-1] + tx / 2, -zs[0] + tx / 2, max(tx, .9)); im = cv2.resize(im, (nx, nz), interpolation=cv2.INTER_AREA if im.shape[1] > nx else cv2.INTER_LINEAR)[::-1]
                f = im.astype(np.float32); green = np.clip((f[..., 1] - np.maximum(f[..., 0], f[..., 2])) / 18, 0, 1); rock = np.clip(np.clip((slope - 34) / 16, 0, 1) + .35 * (1 - green) * np.clip((slope - 18) / 20, 0, 1), 0, 1) * (1 - .55 * green)
                N = np.dstack([gx * -nl * .5 + .5, gz * -nl * .5 + .5, catch, np.clip(sky, 0, 1)]); N = (N * 255 + .5).clip(0, 255).astype(np.uint8); C = np.dstack([im, (rock * 255).astype(np.uint8)])
                hx, hz = x0 + np.arange(ni * Q + 1) * s / Q, z0 + np.arange(nj * Q + 1) * s / Q; HX, HZ = np.meshgrid(hx, hz); hh = H(HX, -HZ).astype("<f4")
                for a in range(ni):
                    for c in range(nj):
                        k = (bi + a, bj + c)
                        if L < levels and (k[0] // 2, k[1] // 2) not in par: continue
                        e = hh[c * Q:c * Q + Q + 1, a * Q:a * Q + Q + 1]; sl = np.s_[m + c * 128 - 1:m + c * 128 + 129, m + a * 128 - 1:m + a * 128 + 129]; d = e.tobytes() + N[sl].tobytes() + C[sl].tobytes(); blob.write(d); nodes.append([L, k[0], k[1], round(float(e.min()), 1), round(float(e.max()), 1), at]); at += len(d); done += 1
        print("level", L, "node", s, "m, quads", s / Q, "m:", done, "nodes, photo zoom", z, round(time.time() - t0), "s", flush=True)
    st = STYLE[slug]; json.dump(dict(leaf=LEAF, quads=Q, px=PX, levels=levels, x=rx, z=rz, size=size, record=(Q + 1) ** 2 * 4 + PX * PX * 8, style=st, credits=[*p.credits, CREDIT[ph.src]], nodes=nodes), open(f"{ROOT}/cache/worlds/{slug}/terrain/index.json", "w")); print(len(nodes), "nodes", at >> 20, "MB", round(time.time() - t0), "s")
def open_out(slug): os.makedirs(f"{ROOT}/cache/worlds/{slug}/terrain", exist_ok=True); return open(f"{ROOT}/cache/worlds/{slug}/terrain/nodes.bin", "wb")
if __name__ == "__main__": main(sys.argv[1], int(sys.argv[sys.argv.index("--chapter") + 1]) if "--chapter" in sys.argv else None)
