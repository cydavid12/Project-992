#!/usr/bin/env python3
"""Real laser scan of Miami: NOAA topobathymetric lidar 2019 in the USGS public lidar store (US public domain, credit NOAA and USGS).
About 17 to 24 points per square metre on Ocean Drive and Brickell, sea floor included; classes: 1 everything above ground (buildings, trees,
cars, bridge decks), 2 ground, 7 and 18 noise. Coordinates are web mercator: one unit is about cos(latitude) metres, on the ellipsoid 0.6 % less to the north than to the east.
points.around(lon, lat, half_metres) -> array (n, 4): x east, y north in true metres from the centre, z height (m), class. Needs laspy[lazrs], numpy.
tile(i, j) -> the same as county.tile, from this scan: a 256 m tile of the city factory, cut once into cache/lidar/noaa."""
import concurrent.futures as F, http.client, io, json, math, os, pathlib, urllib.request
import laspy, numpy as np
B = 'https://s3-us-west-2.amazonaws.com/usgs-lidar-public/FL_TopobathyFLKeysNOAA_Hydroflattened_2019/'
C = pathlib.Path(__file__).resolve().parents[3] / 'cache/lidar'
R = 6378137.0
def get(p):
    f = C / p
    if not f.exists():
        f.parent.mkdir(parents=True, exist_ok=True); t = f.with_name(f.name + f'.{os.getpid()}.new')
        for n in range(6):                                          # long transfers break off now and then
            try: t.write_bytes(urllib.request.urlopen(B + p, timeout=60).read()); break
            except (OSError, http.client.HTTPException):
                if n == 5: raise
        os.replace(t, f)
    return f.read_bytes()
def merc(lon, lat): return R * math.radians(lon), R * math.log(math.tan(math.pi / 4 + math.radians(lat) / 2))
def nodes(x, y, w, depth=14):
    b = json.loads(get('ept.json'))['bounds']
    H = json.loads(get('ept-hierarchy/0-0-0-0.json')); todo = ['0-0-0-0']; use = []
    while todo:
        k = todo.pop(); d, i, j, l = map(int, k.split('-')); s = (b[3] - b[0]) / 2 ** d
        if not (b[0] + i * s < x + w and b[0] + (i + 1) * s > x - w and b[1] + j * s < y + w and b[1] + (j + 1) * s > y - w): continue
        n = H.get(k, 0)
        if n == -1: H.update(json.loads(get(f'ept-hierarchy/{k}.json'))); n = H[k]
        if n <= 0: continue
        use.append(k)
        if d < depth: todo += [f'{d+1}-{2*i+a}-{2*j+c}-{2*l+e}' for a in (0, 1) for c in (0, 1) for e in (0, 1)]
    return use
def around(lon, lat, half, depth=14, raw=False):
    """True metres on the ellipsoid; raw=True keeps mercator times cos(latitude), which is 0.5 percent too long northward (found by rt/nature)."""
    x, y = merc(lon, lat); f = math.radians(lat); e = .00669438; g = 1 - e * math.sin(f) ** 2; kx, ky = math.cos(f) / g ** .5, math.cos(f) * (1 - e) / g ** 1.5; kx, ky = (math.cos(f),) * 2 if raw else (kx, ky); w = half / ky
    def read(k):
        q = laspy.read(io.BytesIO(get(f'ept-data/{k}.laz'))); X, Y, Z, K = (np.asarray(v) for v in (q.x, q.y, q.z, q.classification))
        f = (abs(X - x) * kx < half) & (abs(Y - y) * ky < half) & (K != 7) & (K != 18); return np.c_[(X[f] - x) * kx, (Y[f] - y) * ky, Z[f], K[f]]
    with F.ThreadPoolExecutor(12) as ex: parts = list(ex.map(read, nodes(x, y, w, depth)))
    return np.concatenate(parts) if parts else np.zeros((0, 4))
def tile(i, j, T=256):
    import county, pyproj
    f = C / f'noaa/{i}_{j}.pts'
    if not f.exists():
        t = pyproj.Transformer.from_crs(county.LOCAL, 'EPSG:3857', always_xy=True); x, y = t.transform((i + .5) * T, -(j + .5) * T)
        def read(k):
            q = laspy.read(io.BytesIO(get(f'ept-data/{k}.laz'))); K = np.asarray(q.classification).astype(np.uint8); X, Y = t.transform(np.asarray(q.x), np.asarray(q.y), direction='INVERSE')
            X, Y = X - i * T, Y + (j + 1) * T; m = (X >= 0) & (X < T) & (Y >= 0) & (Y < T) & (K != 7) & (K != 18); p = np.zeros(m.sum(), county.DT)
            p['x'], p['y'], p['z'], p['k'] = X[m] / .005, Y[m] / .005, np.clip(np.asarray(q.z)[m] * 100, -32000, 32000), K[m] | (np.asarray(q.number_of_returns)[m] == 1).astype(np.uint8) << 6; return p.tobytes()
        with F.ThreadPoolExecutor(12) as ex: b = b''.join(ex.map(read, nodes(x, y, T * .56)))
        f.parent.mkdir(parents=True, exist_ok=True); g = f.with_suffix(f'.{os.getpid()}'); g.write_bytes(b); os.replace(g, f)
    return county.unpack(np.fromfile(f, county.DT), i, j)
