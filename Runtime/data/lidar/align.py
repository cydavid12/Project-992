#!/usr/bin/env python3
"""Does the scan lie where the map lies? Offset of houses (roof outline against footprint) and of the ground (scan ground on roads against the city's terrain) along the route, both scans, and one scan against the other."""
import os, sys
import numpy as np, shapely
from scipy import ndimage
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.normpath(os.path.join(H, '..', '..', '..')); sys.path[:0] = [H, os.path.join(R, 'Runtime/worldgen'), os.path.join(R, 'World')]
import county, points
def best(a, b, n=12):
    """Shift (east, north) of picture a against b in metres, by the best product, parabola between the cells (0.25 m)."""
    q = np.array([[(np.roll(b, (i, j), (0, 1)) * a)[n:-n, n:-n].sum() for j in range(-n, n + 1)] for i in range(-n, n + 1)]); i, j = np.unravel_index(q.argmax(), q.shape); f = lambda l, c, r: 0 if l + r == 2 * c else .5 * (l - r) / (l - 2 * c + r)
    return ((j - n + (f(q[i, j - 1], q[i, j], q[i, j + 1]) if 0 < j < 2 * n else 0)) * .25, (i - n + (f(q[i - 1, j], q[i, j], q[i + 1, j]) if 0 < i < 2 * n else 0)) * .25)
def main():
    import wg_state
    from rasterio.features import rasterize
    from rasterio.transform import from_origin
    G, K = wg_state.load('miami'); road = G.car.buffer(-1); shapely.prepare(road); A = {}
    for where, i, j in (('north', -12, -15), ('north', 13, -16), ('north', 13, -14), ('middle', -14, 2), ('middle', 12, -4), ('origin', 7, -1), ('origin', 9, 0), ('origin', 11, 1), ('south', -12, 5), ('south', -13, 7), ('south', -13, 8)):
        im = {}
        for n, s in (('county', county), ('noaa', points)):
            q = s.tile(i, j) if s is county or os.path.exists(county.C / f'noaa/{i}_{j}.pts') else []
            if len(q) < 1e5: continue
            m = (q['k'] & 63) == 2; g = q[m][::7]; g = g[shapely.contains_xy(road, g['x'], g['y'])]; dz = np.median(g['z'] - G.H(np.c_[g['x'], g['y']])) if len(g) > 50 else np.nan
            z = np.full((1024, 1024), -9.0); o = (q['k'] & 64) > 0; r, c = ((q['y'][o] + (j + 1) * 256) * 4).astype(int).clip(0, 1023), ((q['x'][o] - i * 256) * 4).astype(int).clip(0, 1023); np.maximum.at(z, (r, c), q['z'][o]); z = ndimage.maximum_filter(z, 3); im[n] = z
            hs = [K.houses[k].poly for k in K.tree.query(shapely.box(i * 256, -(j + 1) * 256, (i + 1) * 256, -j * 256)) if '#' not in K.houses[k].id]; f = rasterize([(h, 1) for h in hs], (1024, 1024), transform=from_origin(i * 256, -j * 256, .25, .25), fill=0)[::-1].astype(float)
            e = lambda a: np.hypot(*np.gradient(ndimage.gaussian_filter(a, 2)))                                      # outlines against outlines
            d = best(e((ndimage.median_filter(z, 5) > 4.5).astype(float)), e(f)); A.setdefault((where, n), []).append((*d, dz)); print(where, i, j, n, 'houses east %+.2f north %+.2f m' % d, 'ground %+.2f m' % dz, flush=True)
        if len(im) == 2: d = best(*(np.clip(im[k], 0, 40) - np.clip(im[k], 0, 40).mean() for k in ('county', 'noaa'))); A.setdefault((where, 'county - noaa'), []).append((*d, np.nan)); print(where, i, j, 'county against noaa east %+.2f north %+.2f m' % d)
    for k, v in A.items(): print(*k, 'median: east %+.2f north %+.2f ground %+.2f' % tuple(np.nanmedian(np.array(v), 0)))
if __name__ == '__main__': main()
