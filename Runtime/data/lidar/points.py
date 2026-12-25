#!/usr/bin/env python3
"""Real laser scan of Miami: NOAA topobathymetric lidar 2019 in the USGS public lidar store (US public domain, credit NOAA and USGS).
About 17 to 24 points per square metre on Ocean Drive and Brickell, sea floor included; classes: 1 everything above ground (buildings, trees,
cars, bridge decks), 2 ground, 7 and 18 noise. Coordinates are web mercator: one unit is cos(latitude) metres.
points.around(lon, lat, half_metres) -> array (n, 4): x east, y north in true metres from the centre, z height (m), class. Needs laspy[lazrs], numpy."""
import concurrent.futures as F, io, json, math, os, pathlib, urllib.request
import laspy, numpy as np
B = 'https://s3-us-west-2.amazonaws.com/usgs-lidar-public/FL_TopobathyFLKeysNOAA_Hydroflattened_2019/'
C = pathlib.Path(__file__).resolve().parents[3] / 'cache/lidar'
R = 6378137.0
def get(p):
    f = C / p
    if not f.exists():
        f.parent.mkdir(parents=True, exist_ok=True); t = f.with_name(f.name + f'.{os.getpid()}.new')
        t.write_bytes(urllib.request.urlopen(B + p, timeout=60).read()); os.replace(t, f)
    return f.read_bytes()
def merc(lon, lat): return R * math.radians(lon), R * math.log(math.tan(math.pi / 4 + math.radians(lat) / 2))
def around(lon, lat, half, depth=14, raw=False):
    """True metres on the ellipsoid; raw=True keeps mercator times cos(latitude), which is 0.5 percent too long northward (found by rt/nature)."""
    b = json.loads(get('ept.json'))['bounds']; x, y = merc(lon, lat); k0 = math.cos(math.radians(lat)); w = half / k0
    H = json.loads(get('ept-hierarchy/0-0-0-0.json')); todo = ['0-0-0-0']; use = []
    while todo:
        k = todo.pop(); d, i, j, l = map(int, k.split('-')); s = (b[3] - b[0]) / 2 ** d
        if not (b[0] + i * s < x + w and b[0] + (i + 1) * s > x - w and b[1] + j * s < y + w and b[1] + (j + 1) * s > y - w): continue
        n = H.get(k, 0)
        if n == -1: H.update(json.loads(get(f'ept-hierarchy/{k}.json'))); n = H[k]
        if n <= 0: continue
        use.append(k)
        if d < depth: todo += [f'{d+1}-{2*i+a}-{2*j+c}-{2*l+e}' for a in (0, 1) for c in (0, 1) for e in (0, 1)]
    def read(k):
        q = laspy.read(io.BytesIO(get(f'ept-data/{k}.laz'))); X, Y, Z, K = (np.asarray(v) for v in (q.x, q.y, q.z, q.classification))
        f = (abs(X - x) < w) & (abs(Y - y) < w) & (K != 7) & (K != 18); return np.c_[(X[f] - x) * k0, (Y[f] - y) * k0, Z[f], K[f]]
    with F.ThreadPoolExecutor(12) as ex: parts = list(ex.map(read, use))
    q = np.concatenate(parts) if parts else np.zeros((0, 4))
    if not raw: e2 = 0.00669437999; w = 1 - e2 * math.sin(math.radians(lat)) ** 2; q[:, 0] *= w ** -.5; q[:, 1] *= (1 - e2) * w ** -1.5
    return q
