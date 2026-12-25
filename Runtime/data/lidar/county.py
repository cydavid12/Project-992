#!/usr/bin/env python3
"""County laser scan of Miami-Dade, flown 2024 (USGS 3DEP project FL_MiamiDade_D23, US public domain, credit "USGS 3DEP"): only the sheets the set path touches.
    python3 Runtime/data/lidar/county.py            fetches each 1.5 km sheet, cuts it into 256 m tiles in cache/lidar/miami/, deletes the raw file
    tile(i, j), box(x0, y0, x1, y1) -> structured points: x, y (m, frame of the city factory: x east, y north), z (m, NAVD88), k class
Classes: 1 unclassified (houses, trees, cars), 2 ground, 7 and 18 noise (dropped), 9 water, 17 bridge deck, 20 ignored ground; +64 = the pulse came back only once (roofs, decks; trees mostly split it)."""
import concurrent.futures as F, json, math, os, pathlib, sys, urllib.request
import numpy as np
C = pathlib.Path(__file__).resolve().parents[3] / 'cache/lidar'
U = 'https://rockyweb.usgs.gov/vdelivery/Datasets/Staged/Elevation/LPC/Projects/FL_MiamiDade_D23/FL_MiamiDade_1_D23/'
T, FT = 256, 1200 / 3937
DT = np.dtype([('x', '<u2'), ('y', '<u2'), ('z', '<i2'), ('k', 'u1')])          # 5 mm steps from the tile's south-west corner, z in cm
LOCAL = '+proj=tmerc +lat_0=25.776693 +lon_0=-80.161792 +k=1 +x_0=0 +y_0=0 +datum=WGS84 +units=m'
LEFT_OUT = ('318151', '317856', '318753')          # sheets the path only touches at the edge and that hold no bridge of the path: not fetched
SHIFT = (0.0, 0.0)          # metres added to the scan: against the map's footprints it lies within 0.5 m in seven tested tiles, so nothing is added
def fetch(url, f):
    for n in range(6):                                                          # the store drops long transfers: continue where it stopped
        have = f.stat().st_size if f.exists() else 0
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'Range': f'bytes={have}-'} if have else {}), timeout=90) as r, open(f, 'ab' if have and r.status == 206 else 'wb') as o:
                size = int(r.headers['Content-Length']) + (have if r.status == 206 else 0)
                while b := r.read(1 << 20): o.write(b)
            if f.stat().st_size == size: return
        except OSError as e: print('again', e, flush=True)
    raise OSError(url)
def sheets(path, reach=250):
    import pyproj
    from shapely.geometry import LineString, box as B
    (C / 'raw').mkdir(parents=True, exist_ok=True); f = C / 'raw/index.vpc'
    if not f.exists(): fetch(U + 'FL_MiamiDade_1_D23.vpc', f)
    L = np.array(json.load(open(path))['line']); t = pyproj.Transformer.from_crs(LOCAL, 'EPSG:6438', always_xy=True)
    P = LineString(np.c_[t.transform(L[:, 0], -L[:, 2])])
    for q in json.load(open(f))['features']:
        b = q['properties']['proj:bbox']
        if P.distance(B(b[0], b[1], b[3], b[4])) * FT < reach: yield q['id'], q['properties']['pc:count']
def cut(name):
    import laspy, pyproj
    raw = C / 'raw' / (name + '.laz')
    t = pyproj.Transformer.from_crs('EPSG:6438', LOCAL, always_xy=True); n = 0; seen = {}
    with laspy.open(raw) as r:
        for q in r.chunk_iterator(4_000_000):
            k = np.asarray(q.classification).astype(np.uint8); ok = (k != 7) & (k != 18) & (np.asarray(q.withheld) == 0)
            for a, b in zip(*np.unique(k, return_counts=True)): seen[int(a)] = seen.get(int(a), 0) + int(b)
            x, y = t.transform(np.asarray(q.x)[ok], np.asarray(q.y)[ok]); z = np.asarray(q.z)[ok] * FT
            k = k[ok] | (np.asarray(q.number_of_returns)[ok] == 1).astype(np.uint8) << 6
            i, j = np.floor(x / T).astype(int), np.floor(-y / T).astype(int); key = (i + 500) * 1000 + j + 500; o = np.argsort(key, kind='stable')
            for g in np.split(o, np.nonzero(np.diff(key[o]))[0] + 1):
                a, b = int(i[g[0]]), int(j[g[0]]); p = np.zeros(len(g), DT)
                p['x'], p['y'] = np.clip((x[g] - a * T) / .005, 0, 65535), np.clip((y[g] + (b + 1) * T) / .005, 0, 65535); p['z'], p['k'] = np.clip(z[g] * 100, -32000, 32000), k[g]
                with open(C / f'miami/new/{a}_{b}.{name[-11:-5]}', 'ab') as w: w.write(p.tobytes())
            n += len(x)
    raw.unlink(); return n, seen
def tile(i, j):
    f = C / f'miami/{i}_{j}.pts'; return unpack(np.fromfile(f, DT) if f.exists() else np.zeros(0, DT), i, j)
def unpack(p, i, j):
    o = np.zeros(len(p), [('x', 'f8'), ('y', 'f8'), ('z', 'f4'), ('k', 'u1')])
    o['x'], o['y'], o['z'], o['k'] = p['x'] * .005 + i * T + SHIFT[0], p['y'] * .005 - (j + 1) * T + SHIFT[1], p['z'] * .01, p['k']; return o
def box(x0, y0, x1, y1):
    P = [tile(i, j) for i in range(math.floor((x0 - 3) / T), math.floor((x1 + 3) / T) + 1) for j in range(math.floor((-y1 - 3) / T), math.floor((-y0 + 3) / T) + 1)]
    p = np.concatenate(P); return p[(p['x'] >= x0) & (p['x'] <= x1) & (p['y'] >= y0) & (p['y'] <= y1)]
def main():
    new = C / 'miami/new'; new.mkdir(parents=True, exist_ok=True); done = C / 'miami/sheets.json'; D = json.load(open(done)) if done.exists() else {}
    todo = [name for name, n in sheets(pathlib.Path(__file__).resolve().parents[2] / 'director/paths/miami.json') if name not in D and not any(q in name for q in LEFT_OUT)]
    with F.ThreadPoolExecutor(6) as ex:                                         # 120 kB/s per transfer, no more transfers at once than a browser makes
        got = {ex.submit(fetch, U + 'LAZ/' + name + '.laz', C / 'raw' / (name + '.laz')): name for name in todo}
        for q in F.as_completed(got):
            q.result(); name = got[q]
            for f in new.glob('*.' + name[-11:-5]): f.unlink()                   # rest of an interrupted run
            m, seen = cut(name); D[name] = {'points': m, 'classes': seen}; json.dump(D, open(done, 'w'), indent=1); print(name, m, seen, flush=True)
    by = {}
    for f in new.glob('*.*'): by.setdefault(f.stem, []).append(f)
    for k, l in by.items():
        with open(C / f'miami/{k}.pts', 'wb') as w:
            for f in sorted(l): w.write(f.read_bytes())
        for f in l: f.unlink()
    print(len(by), 'tiles')
if __name__ == '__main__': main()
