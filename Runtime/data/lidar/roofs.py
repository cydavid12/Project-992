#!/usr/bin/env python3
"""Roofs of Miami measured in the laser scans: python3 Runtime/data/lidar/roofs.py  -> roofs_miami.json.gz (read by wg_buildings.City) and heights_miami.json (houses that rt/facades builds).
Per footprint: roof surface z, parapet, slope of tiled roofs, one to five volumes where the roof has clear steps (each stands on the one below), large plant on the roof.
Units metres, heights above NAVD88 like the terrain. What the scan does not show well (built or torn down since, hidden by trees, too small) is left out and keeps the map's height."""
import gzip, json, math, os, sys
import multiprocessing as mp
import numpy as np, shapely
from scipy import ndimage
from shapely.geometry import Polygon
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.normpath(os.path.join(H, '..', '..', '..'))
sys.path[:0] = [H, os.path.join(R, 'Runtime/worldgen'), os.path.join(R, 'World')]
import county, points
REACH = 300                                                                      # metres from the set path; houses farther away keep the map's height
STEP, CELL = 2.4, .75                                                            # a step between two volumes; raster for shapes
def axis(p):
    q = np.asarray(p.minimum_rotated_rectangle.exterior.coords); d = max((q[1] - q[0], q[2] - q[1]), key=lambda v: np.hypot(*v)); return math.atan2(d[1], d[0])
def raster(U, z, o, n, c):
    """Top surface: highest return of each cell; a lone high return (wire, bird, aerial) does not count."""
    i, j = ((U[:, 1] - o[1]) / c).astype(int), ((U[:, 0] - o[0]) / c).astype(int); m = (i >= 0) & (j >= 0) & (i < n[0]) & (j < n[1]); i, j, z = i[m], j[m], z[m]
    if not len(z): return np.full(n, np.nan)
    k = i * n[1] + j; q = np.lexsort((-z, k)); k, z = k[q], z[q]; first = np.r_[True, k[1:] != k[:-1]]; at = np.nonzero(first)[0]; sz = np.diff(np.r_[at, len(k)])
    g = np.full(n[0] * n[1], np.nan); g[k[at]] = z[at + np.minimum(sz // 4, sz - 1)]; return g.reshape(n)
def fill(g, ok, r=3):
    bad = ok & ~np.isfinite(g)
    if bad.any() and np.isfinite(g).any(): d, ix = ndimage.distance_transform_edt(~np.isfinite(g), return_indices=True); g = np.where(bad & (d <= r), g[ix[0], ix[1]], g)
    return g
def uneven(g):
    w = np.lib.stride_tricks.sliding_window_view(np.pad(g, 1, constant_values=np.nan), (3, 3)).reshape(*g.shape, 9); n = np.isfinite(w).sum(-1)
    with np.errstate(all='ignore'):
        import warnings
        with warnings.catch_warnings(): warnings.simplefilter('ignore'); r = np.nanmedian(np.abs(w - np.nanmedian(w, -1, keepdims=True)), -1)
    return np.where(n > 3, r, 9.0)
def shape(mask, o, a, p, Q, X, Y, inside):
    """Outline of a mask of the turned raster, straightened, cut to the footprint."""
    from rasterio.features import shapes
    from rasterio.transform import Affine
    out = []; rim = shapely.distance(Q.exterior, shapely.points(X, Y)) < 1.7; grown = mask
    for _ in range(3): grown = grown | (ndimage.binary_dilation(grown, np.ones((3, 3))) & rim & inside)      # map and scan differ by up to a metre at the walls
    k = np.ones((5, 5)); mask = ndimage.binary_opening(np.pad(ndimage.binary_closing(np.pad(grown, 6), k), 0), k)[6:-6, 6:-6]      # nothing narrower than 3.75 m, straight along the walls
    for s, v in shapes(mask.astype(np.uint8), mask, transform=Affine(CELL, 0, o[0], 0, CELL, o[1])):
        q = Polygon(s['coordinates'][0]); q = q if len(q.exterior.coords) < 16 else q.simplify(1.25)
        if q.is_valid and q.area > 12:
            x = np.asarray(q.exterior.coords); x = x @ np.array([[math.cos(a), math.sin(a)], [-math.sin(a), math.cos(a)]]); q = Polygon(x).intersection(p); q = max(getattr(q, 'geoms', [q]), key=lambda w: w.area)
            if q.geom_type == 'Polygon' and q.area > 12: out.append(q)
    return out
def roof(p, P, zg, whole=True):
    """p footprint, P points (x, y, z, k) around it, zg ground. None when the scan has no usable roof here."""
    a = axis(p); rot = np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]]); U = np.c_[P['x'], P['y']] @ rot; Q = Polygon(np.asarray(p.exterior.coords)[:, :2] @ rot)
    b = Q.bounds; o = (b[0] - 1.5, b[1] - 1.5); n = (int((b[3] - o[1] + 1.5) / CELL) + 1, int((b[2] - o[0] + 1.5) / CELL) + 1); k = P['k'] & 63; z = P['z'].astype(float)
    m = (k != 2) & (k != 20) & (k != 9) & (k != 17); one = (P['k'] & 64) > 0
    X, Y = np.meshgrid(o[0] + (np.arange(n[1]) + .5) * CELL, o[1] + (np.arange(n[0]) + .5) * CELL); inside = shapely.contains_xy(Q, X, Y); core = shapely.contains_xy(Q.buffer(-min(.9, .12 * math.sqrt(p.area))), X, Y)
    if core.sum() < 8: return None
    g = raster(U[m & one], z[m & one], o, n, CELL); al = raster(U[m], z[m], o, n, CELL); ground = raster(U[~m], z[~m], o, n, CELL)
    seen = np.isfinite(g) & (g > zg + 2.0); up = np.isfinite(al) & (al > zg + 2.0); cover = (seen & core).sum() / core.sum()
    if (up & core).sum() < .35 * core.sum(): return {'gone': round(float((np.isfinite(ground) & core).sum() / core.sum()), 2)}
    if cover < .3: return None
    g = np.where(seen, g, np.nan); f = fill(g, inside); f0 = np.where(np.isfinite(f), f, zg)
    med = ndimage.median_filter(f0, 5 if p.area > 150 else 3); rough = uneven(g)
    flat = core & (rough < .35) & seen; q = float(flat.sum() / core.sum())
    if q < .25: return None                                                      # leaves, not a roof
    lev = levels(med[flat]); H0 = lev[-1][0] if lev else None
    if H0 is None: return None
    # volumes: from below, everything that rises at least a step above the last kept level
    r = {'q': round(q, 2)}; vol = []; base = lev[0][0]; w = core.sum(); keep = [lev[0][0]]
    for v, c in lev[1:]: keep.append(v)
    main = max(lev, key=lambda t: t[1]); r['roof'] = round(main[0], 2)
    if whole and len(keep) > 1 and p.area > 90:
        prev = [(p, keep[0])]; todo = []
        for lo, v in zip(keep, keep[1:]):
            M = (med > (lo + v) / 2) & inside; M = ndimage.binary_opening(ndimage.binary_closing(M, iterations=1), np.ones((3, 3)))
            for s in shape(M, o, a, p, Q, X, Y, inside):
                c = shapely.contains_xy(Polygon(np.asarray(s.exterior.coords)[:, :2] @ rot), X, Y) & (med < v + .6 * STEP) & flat & (med > (lo + v) / 2); top = float(np.median(med[c])) if c.sum() > 4 else v
                if s.area > max(24, .035 * p.area) and min(s.minimum_rotated_rectangle.exterior.length / 4, 2 * s.area / s.length) > 2.2: todo.append([s, lo, top])
        if todo:
            vol = [[p, None, keep[0]]]; todo.sort(key=lambda t: (t[1], -t[0].area))
            for s, lo, top in todo:
                on = [v for v in vol if v[0].buffer(.3).contains(s) or v[0].intersection(s).area > .8 * s.area]
                if not on: continue
                u = max(on, key=lambda v: v[2])
                if u is not vol[0] and s.area > .88 * u[0].area: u[2] = top; continue      # the whole volume below was only a rim: one volume
                if u is vol[0] and s.area > .94 * p.area: vol[0][2] = top; continue
                if top - u[2] < STEP * .8: continue
                vol.append([s, u[2], top])
            head = vol[:1]; rest = sorted(vol[1:], key=lambda v: -v[0].area * (v[2] - v[1]))
            # what is small and low on top of a volume is plant, not a storey
            big = [v for v in rest if not (v[0].area < .16 * p.area and v[2] - v[1] < 6.5)][:4]; ok = []
            for v in sorted(big, key=lambda v: v[2]):
                if v[1] == head[0][2] or any(abs(v[1] - w[2]) < .01 and w[0].intersection(v[0]).area > .7 * v[0].area for w in ok): ok.append(v)
                else:                                                            # the one it stood on was dropped: stand on what is left
                    un = [w for w in head + ok if w[0].intersection(v[0]).area > .7 * v[0].area]; v[1] = max(w[2] for w in un); ok += [v] if v[2] - v[1] > STEP * .8 else []
            vol = head + ok
            for i, v in enumerate(vol):                                         # roof of a volume: where nothing stands on it
                c = shapely.contains_xy(Polygon(np.asarray(v[0].exterior.coords)[:, :2] @ rot), X, Y) & flat
                for w2 in vol[i + 1:]: c &= ~shapely.contains_xy(Polygon(np.asarray(w2[0].exterior.coords)[:, :2] @ rot).buffer(.4), X, Y)
                c &= np.abs(med - v[2]) < STEP
                if c.sum() > 6: v[2] = float(np.median(med[c]))
    if len(vol) > 1: r['vol'] = [{'z0': None if v[1] is None else round(next((w[2] for w in vol if abs(w[2] - v[1]) < STEP and w is not v and w[0].intersection(v[0]).area > .6 * v[0].area), v[1]), 2), 'z': round(v[2], 2), **({} if v[1] is None else {'poly': np.asarray(v[0].exterior.coords)[:-1, :2].round(2).tolist()})} for v in vol]; r['roof'] = r['vol'][0]['z']
    # model surface, to find slope, parapet, plant and the error
    sur = np.full(n, r['roof'])
    for v in vol[1:]: sur[shapely.contains_xy(Polygon(np.asarray(v[0].exterior.coords)[:, :2] @ rot), X, Y)] = v[2]
    if len(vol) < 2:
        d = shapely.distance(Q.exterior, shapely.points(X, Y)); c = flat & (np.abs(med - r['roof']) < 4)
        if p.area < 900 and c.sum() > 12 and d[c].max() > 2:
            A = np.c_[np.ones(c.sum()), d[c]]; t, *_ = np.linalg.lstsq(A, f0[c], rcond=None); e1 = np.abs(f0[c] - A @ t).mean(); e0 = np.abs(f0[c] - np.median(f0[c])).mean()
            if .12 < t[1] < .8 and e1 < .62 * e0: r['roof'], r['pitch'] = round(float(t[0]), 2), round(float(t[1]), 2); sur = np.where(inside, t[0] + t[1] * d, sur)
    if 'pitch' not in r:
        # parapet: the highest return in each metre of the edge, against the roof beside it
        L = Q.exterior; m2 = m & (z > r['roof'] - 1.5) & (z < r['roof'] + 3); pt = shapely.points(U[m2]); dd = shapely.distance(L, pt); e = dd < .8
        if e.sum() > 12:
            s = shapely.line_locate_point(L, pt[e]).astype(int); ze = z[m2][e] - r['roof']; bins = np.unique(s); hi = np.array([np.percentile(ze[s == b], 92) for b in bins]); hit = (hi > .22) & (hi < 2.2)
            if len(bins) > .4 * L.length: r['par'] = round(float(np.median(hi[hit])), 2) if hit.mean() > .45 else 0.15
        # plant
        E = f0 - sur; M = (E > 1.1) & (E < 9) & core & seen & (rough < 1.2); M = ndimage.binary_opening(M, np.ones((2, 2))); lab, c = ndimage.label(M); pl = []
        for i in range(1, c + 1):
            w = lab == i; ar = w.sum() * CELL ** 2
            if ar < 4 or ar > .5 * p.area: continue
            y, x = np.nonzero(w); wx, wy = np.ptp(x) + 1, np.ptp(y) + 1; fillf = w.sum() / (wx * wy); s = math.sqrt(max(fillf, .45)); cx, cy = o[0] + (x.mean() + .5) * CELL, o[1] + (y.mean() + .5) * CELL
            c0 = np.array([cx, cy]) @ rot.T; pl.append([round(float(c0[0]), 1), round(float(c0[1]), 1), round(wx * CELL * s, 1), round(wy * CELL * s, 1), round(float(np.median(E[w])), 1), round(float(np.median(sur[w])), 2)])
        if pl: r['plant'] = sorted(pl, key=lambda t: -t[2] * t[3])[:12]; r['axis'] = round(a, 3)
    c = core & seen; r['err'] = round(float(np.abs(np.where(np.isfinite(g), g, np.nan)[c] - sur[c]).mean()), 2); return r
def levels(z):
    """Heights at which a roof has real area: peaks of the height histogram, at least STEP apart, each with 3.5 % of the cells or more."""
    if len(z) < 6: return []
    h, e = np.histogram(z, np.arange(z.min() - 1, z.max() + 1.2, .2)); w = ndimage.gaussian_filter1d(h.astype(float), 1.6); out = []; w0 = w.copy()
    while True:
        i = int(w0.argmax())
        if w0[i] <= 0: break
        c = e[i] + .1; f = np.abs(z - c) < STEP / 2
        if f.sum() < max(5, .035 * len(z)): break
        if all(abs(c - q) >= STEP for q, _ in out): out.append((float(np.median(z[f])), int(f.sum())))
        w0[max(0, i - 6):i + 7] = 0
        if len(out) > 9: break
    return sorted(out)
def cloud(b, pad=2.0):
    q = county.box(b[0] - pad, b[1] - pad, b[2] + pad, b[3] + pad); A = (b[2] - b[0] + 2 * pad) * (b[3] - b[1] + 2 * pad)
    if len(q) > 1.5 * A: return q, 'county'
    P = [points.tile(i, j) for i in range(math.floor((b[0] - pad) / 256), math.floor((b[2] + pad) / 256) + 1) for j in range(math.floor((-b[3] - pad) / 256), math.floor((-b[1] + pad) / 256) + 1) if os.path.exists(county.C / f'noaa/{i}_{j}.pts')]
    if not P: return None, None
    q = np.concatenate(P); q = q[(q['x'] > b[0] - pad) & (q['x'] < b[2] + pad) & (q['y'] > b[1] - pad) & (q['y'] < b[3] + pad)]; return (q, 'noaa') if len(q) > 1.5 * A else (None, None)
def one(t):
    id, w, zg, part, cut = t; p = shapely.from_wkb(w); P, src = cloud(p.bounds)
    if P is None: return id, None
    try: r = roof(p if cut is None else shapely.from_wkb(cut), P, zg, not part)
    except (ValueError, IndexError, shapely.errors.GEOSException) as e:
        if os.environ.get("TB"): import traceback; traceback.print_exc()
        return id, {'fail': str(e)[:60]}
    return id, {**r, 'src': src} if r else {'unclear': 1, 'src': src}
def main():
    import wg_state
    G, K = wg_state.load('miami'); T = []; only = [a[6:] for a in sys.argv[1:] if a.startswith('--box=')]; bx = tuple(map(float, only[0].split(','))) if only else None
    L = np.array(json.load(open(os.path.join(R, 'Runtime/director/paths/miami.json')))['line']); path = shapely.LineString(np.c_[L[:, 0], -L[:, 2]]); shapely.prepare(path)
    skip = json.load(open(os.path.join(R, 'Runtime/facades/replace_miami.json')))['skip']
    for h in K.houses:
        if h.id not in skip and not path.dwithin(h.poly, REACH): continue
        if '#' in h.id or h.style == 'canopy' or bx and not (bx[0] < h.c[0] < bx[2] and bx[1] < h.c[1] < bx[3]): continue
        cut = None
        if h.part_of or h.z_min:                                                 # of a map part only what no higher part covers
            up = [K.houses[i].poly for i in K.tree.query(h.poly) if K.houses[i] is not h and K.houses[i].roof_z > h.roof_z + .3 and K.houses[i].poly.intersection(h.poly).area > 1 and '#' not in K.houses[i].id]
            if up:
                q = h.poly.difference(shapely.union_all(up).buffer(.2)); q = max(getattr(q, 'geoms', [q]), key=lambda v: v.area)
                if q.geom_type != 'Polygon' or q.area < 20: continue
                cut = shapely.to_wkb(Polygon(q.exterior))
        T.append((h.id, shapely.to_wkb(h.poly), float(np.min(h.zg)), bool(h.part_of or h.z_min), cut))
    T.sort(key=lambda t: tuple(int(v // 256) for v in shapely.from_wkb(t[1]).bounds[:2]))
    with mp.get_context('fork').Pool(4) as pool: out = dict(r for r in pool.imap_unordered(one, T, chunksize=20) if r[1])
    n = {k: sum(k in r for r in out.values()) for k in ('roof', 'vol', 'pitch', 'par', 'plant', 'gone', 'unclear', 'fail')}; print(len(T), 'footprints,', len(out), 'in the scan', n, 'NOAA', sum(r.get('src') == 'noaa' for r in out.values()))
    if bx: json.dump(out, open('/dev/stdout' if '-p' in sys.argv else os.path.join(R, 'cache/lidar/roofs_part.json'), 'w')); return
    with gzip.GzipFile(os.path.join(H, 'roofs_miami.json.gz'), 'wb', 9, mtime=0) as w: w.write(json.dumps({'schema': 'p992.roofs/1', 'credit': 'USGS 3DEP (Miami-Dade 2024), NOAA 2019; US public domain', 'houses': dict(sorted(out.items()))}, separators=(',', ':')).encode())
    by = {h.id: h for h in K.houses}
    L = [{'id': i, 'base': round(by[i].base, 2), 'roof': out[i]['roof'], **({'parapet': out[i]['par']} if 'par' in out[i] else {}), **({'volumes': out[i]['vol']} if 'vol' in out[i] else {}), 'source': 'scan ' + out[i]['src']} if 'roof' in out.get(i, {}) else {'id': i, 'base': round(by[i].base, 2), 'roof': round(by[i].roof_z, 2), 'source': 'estimate, not clear in the scan'} for i in skip if i in by]
    json.dump({'schema': 'p992.heights/1', 'frame': 'metres NAVD88, x east, y north', 'credit': 'USGS 3DEP, NOAA; US public domain', 'houses': L, 'missing': [i for i in skip if i not in by]}, open(os.path.join(H, 'heights_miami.json'), 'w'), indent=0)
if __name__ == '__main__': main()
