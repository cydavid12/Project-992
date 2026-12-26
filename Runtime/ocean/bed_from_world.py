"""Depth map of a real place for the ocean, from the same land outline worldgen builds its tiles from.
    python3 Runtime/worldgen/wg_import.py miami && python3 Runtime/ocean/bed_from_world.py miami [folder of world.json]
Writes ocean_bed.f32 (format: API.md). Land heights are worldgen's. Miami's sea floor is measured: NOAA NGS topobathymetric laser scan 2017, 1 m, version "with voids"
(US public domain; credit "NOAA National Geodetic Survey"; https://www.fisheries.noaa.gov/inport/item/56115), 225 MB, fetched once into cache/ocean/noaa2017. It also covers the
Julia Tuttle Causeway, which the 2019 scan in Runtime/data/lidar does not; `check` compares the two. The laser found no floor in the dredged or turbid channels (voids) and
nothing is measured outside the scan: ASSUMED there, see fill(). Second channel: exposure to the ocean swell, 0 in the bay, 1 on the open coast."""
import math, os, sys
import numpy as np
from scipy import ndimage as ND
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); sys.path[:0] = [os.path.join(ROOT, "Runtime", "worldgen"), os.path.join(ROOT, "World")]


def dean(d, A, bar, at, w, deep, cut=.02):
    return -np.minimum(A * d ** (2 / 3) * (1 - np.exp(-d / 4)) + cut * np.minimum(d, 12), deep) + bar * np.exp(-((d - at) / w) ** 2)


NOAA = "https://noaa-nos-coastal-lidar-pds.s3.amazonaws.com/dem/NGS_FL_Miami_DEM_Void_2017_8728/2017_%s_DEM.tif"; ORIGIN = (25.776693, -80.161792); MSL = -.27      # mean sea level there in the scan's datum, NAVD88


def scan(X, Y):
    """Mean measured height (m, NAVD88) of every 2 m cell, NaN where the laser found no floor. X east, Y north, metres from the world's origin."""
    import rasterio, urllib.request
    from pyproj import Transformer
    d = os.path.join(ROOT, "cache", "ocean", "noaa2017"); os.makedirs(d, exist_ok=True); k = 6378137.0; E, N = Transformer.from_crs(4326, 26917, always_xy=True).transform(ORIGIN[1] + np.degrees(X / (k * math.cos(math.radians(ORIGIN[0])))), ORIGIN[0] + np.degrees(Y / k))
    s, n = np.zeros(X.shape, "f4"), np.zeros(X.shape, "f4")
    for t in ("580000e_2850000n", "580000e_2855000n", "580000e_2860000n", "585000e_2850000n", "585000e_2855000n", "585000e_2860000n"):
        f = os.path.join(d, "v_%s.tif" % t)
        if not os.path.exists(f):
            try: urllib.request.urlretrieve(NOAA % t, f + ".new"); os.replace(f + ".new", f)
            except OSError as e: print("WARNING: sea floor scan %s not fetched (%s): depth ASSUMED there" % (t, e)); continue
        with rasterio.open(f) as r:
            a = r.read(1); b = r.bounds
            for dx, dy in ((-.5, -.5), (.5, -.5), (-.5, .5), (.5, .5)):
                c, q = np.floor(E + dx - b.left).astype(int), np.floor(b.top - N - dy).astype(int); m = (c >= 0) & (q >= 0) & (c < r.width) & (q < r.height); v = a[q[m], c[m]]; ok = v > -100; s[m] += np.where(ok, v, 0); n[m] += ok
    return np.where(n > 0, s / np.maximum(n, 1), np.nan)


def fill(z, wet, X, Y, ocean):
    """Floor where nothing was measured: the measured edge continued inward, falling 1 in 6 to a limit: 13 m in the ship channel and turning basin (dredged; charted 11 to 15 m),
    4.5 m in the bay's boat channels and at Miami Beach's marinas, 1 in 60 to 14 m in the ocean beyond the scan."""
    hole = wet & ~np.isfinite(z); d, i = ND.distance_transform_edt(~(wet & np.isfinite(z)), sampling=2.0, return_indices=True); near = ND.gaussian_filter(np.where(np.isfinite(z), z, 0)[i[0], i[1]], 3)
    ax, ay, bx, by = -1950.0, 900.0, 3900.0, -1900.0; t = np.clip(((X - ax) * (bx - ax) + (Y - ay) * (by - ay)) / ((bx - ax) ** 2 + (by - ay) ** 2), 0, 1); ship = (np.hypot(X - ax - t * (bx - ax), Y - ay - t * (by - ay)) < 330) & ~ocean
    wall = ND.distance_transform_edt(wet, sampling=2.0); big = ND.binary_opening(hole, iterations=12); big = ND.binary_dilation(big, iterations=14) & hole
    deep = np.where(ship & big, 13.0, np.where(ocean, 14.0, 4.5)); fall = np.where(ocean, 1 / 60, 1 / 6); edge = np.where(ship & big, np.minimum(3 + wall / 2.5, 13), 99)
    return np.where(hole, np.minimum(-np.minimum(np.minimum(-near + d * fall, np.maximum(deep, -near)), edge), -.8), z), hole


def guess(land, d, X, Y):
    """No scan at all: the bay as the chart describes it, flats of 1 to 2.5 m with banks, so that a city built without the scan still has its shores and its colours. NaN in the
    ship channel and beyond 400 m from any land, where fill() puts the channels' depth. ASSUMED, not measured."""
    r = np.random.default_rng(992); bank = sum(a * ND.zoom(r.random((int(X.shape[0] * 2 / c) + 4, int(X.shape[1] * 2 / c) + 4)), c / 2, order=1)[:X.shape[0], :X.shape[1]] for a, c in ((.6, 260), (.3, 90), (.1, 32)))
    print("WARNING: sea floor assumed everywhere"); return np.where(land | (d > 400), np.nan, -np.clip(.7 + d / 18, .7, 1.2 + 2.2 * np.clip((bank - .3) / .4, 0, 1))).astype("f4")


def check():
    """The 2019 scan (Runtime/data/lidar) against this map at places the camera passes: median difference of the floor in metres."""
    sys.path.insert(0, os.path.join(ROOT, "Runtime", "data", "lidar")); import points as P
    for name, x, y in (("Star Island", 900, 900), ("Government Cut beach", 3300, -900), ("north of the MacArthur", 300, 620), ("Venetian islands", 700, 2300), ("ocean", 3900, 0)):
        a = P.around(ORIGIN[1] + math.degrees(x / (6378137 * math.cos(math.radians(ORIGIN[0])))), ORIGIN[0] + math.degrees(y / 6378137), 100, depth=11); a = a[a[:, 3] == 8]; v = scan(a[:, 0] + x, a[:, 1] + y) if len(a) else np.zeros(0); d = (v - a[:, 2])[np.isfinite(v)]
        print("%-24s %6d floor points, 2017 minus 2019: median %+.2f m, 90 %% within %.2f m; depth %.1f m" % (name, len(d), np.median(d), np.percentile(abs(d), 90), -np.median(a[:, 2])) if len(d) else name + ": no floor points in both")


def miami():
    import wg_ground as G
    from rasterio.features import rasterize
    from rasterio.transform import from_origin
    g = G.Ground("miami"); st = 2.0; x0, y0, x1, y1 = g.box[0] - 300, g.box[1] - 300, g.box[2] + 1100, g.box[3] + 300; X, Y = np.meshgrid(np.arange(x0 + st / 2, x1, st), np.arange(y1 - st / 2, y0, -st)); tr = from_origin(x0, y1, st, st)
    ras = lambda p: rasterize([(p, 1)], X.shape, transform=tr, fill=0).astype(bool)
    land, beach = ras(g.land), ras(g.beach.buffer(6)); d, ix = ND.distance_transform_edt(~land, sampling=st, return_indices=True); from_beach = beach[ix[0], ix[1]]
    z = g.H(np.stack([np.clip(X, g.box[0] - 250, g.box[2] + 250), np.clip(Y, g.box[1] - 250, g.box[3] + 250)], -1)) if not hasattr(g.H, "at") else g.H.at(X, Y); mix = ND.gaussian_filter((from_beach & (X > 3000)).astype(float), 12); s = np.arange(X.shape[0])[:, None] * st; bar = .7 * (1 + .5 * np.sin(s / 57) * np.sin(s / 131 + 1))
    raw = scan(X, Y); m = np.where(~land & (raw < -.45), raw - MSL, np.nan).astype("f4")
    if not (np.isfinite(m) & ~land).any(): m = guess(land, d, X, Y)
    ocean = ND.gaussian_filter((from_beach & (X > 3000)).astype(float), 12) > .5; m, hole = fill(m, ~land, X, Y, ocean)
    beachy = .30 + dean(np.maximum(d - 5, 0), .105, bar, 75 + 14 * np.sin(s / 88), 20, 7.5, .03); k = np.clip((d - 6) / 30, 0, 1) * mix + (1 - mix)      # the first metres of the beach stay tied to worldgen's sand
    w = np.where(land, z, ND.gaussian_filter(np.where(land, -1.5, m), .7) * k + beachy * (1 - k)); wet = ~land; print("water %.1f km2, floor measured in %.0f %%" % (wet.sum() * st * st / 1e6, 100 * (wet & ~hole).sum() / wet.sum())); np.save(os.path.join(ROOT, "cache", "ocean", "hole_miami.npy"), hole); return w, mix, x0, -y1, st


if __name__ == "__main__":
    slug = sys.argv[1]
    if slug == "check": check(); sys.exit()
    z, ex, x0, z0, st = dict(miami=miami)[slug](); out = os.path.join(sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, "cache", "ocean", slug), "ocean_bed.f32"); os.makedirs(os.path.dirname(out), exist_ok=True); h, w = z.shape
    np.concatenate([np.array([w, h, x0, z0, w * st, h * st], "f4"), np.stack([z, ex], -1).astype("f4").ravel()]).tofile(out); print(out, z.shape, "%.1f..%.1f m, %.0f MB" % (z.min(), z.max(), os.path.getsize(out) / 1e6))
