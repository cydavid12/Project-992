#!/usr/bin/env python3
"""How much water the chase camera sees along the MacArthur Causeway: every 50 m of the set path, eye 1.75 m above the road, directions of its 54 degree picture.
    sight.py model <out.json> [tiles folder]     built tiles, with and without plants
    sight.py scan <out.json>                     the same from the laser scan (2019, all plants as walls)
    sight.py compare <before> <now> <scan>       table and Handoff/renders/worldgen/miami_causeway_water.png
Per eye point: share of the picture's directions with open water within 600 m, and its height in the picture in degrees."""
import json, math, os, sys
import numpy as np, shapely
from scipy import ndimage
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.normpath(os.path.join(H, '..', '..', '..')); sys.path[:0] = [H, os.path.join(R, 'Runtime/worldgen'), os.path.join(R, 'World')]
X0, Y0, NX, NY, C = -2304, -1024, 9216, 5120, .5                                   # 0.5 m raster from (-2304, -1024) to (2304, 1536)
def eyes():
    L = np.array(json.load(open(os.path.join(R, 'Runtime/director/paths/miami.json')))['line']); s = np.arange(len(L)) * 5; k = np.nonzero((s >= 3600) & (s <= 7950) & (s % 50 == 0))[0]
    return [(int(s[i]), L[i, 0], -L[i, 2], *((lambda d: d / np.hypot(*d))(np.array([L[i + 2, 0] - L[i - 2, 0], -(L[i + 2, 2] - L[i - 2, 2])])))) for i in k]
def put(Z, x, y, z):
    i, j = ((y - Y0) / C).astype(int), ((x - X0) / C).astype(int); m = (i >= 0) & (j >= 0) & (i < NY) & (j < NX); np.maximum.at(Z, (i[m], j[m]), z[m])
def model(folder):
    import wg_check
    Z = np.full((NY, NX), -9.0, np.float32); road = Z.copy(); P = []
    q = json.load(open(os.path.join(R, 'cache/nature/built/species.json')))
    for i in range(X0 // 256, (X0 + NX // 2) // 256):
        for j in range(-(Y0 + NY // 2) // 256, -Y0 // 256):
            f = os.path.join(folder, f'tile_{i}_{j}_lod0'); f = f if os.path.exists(f + '.glb') else f[:-1] + '1'
            if not os.path.exists(f + '.glb'): continue
            M, _ = wg_check.read(f + '.glb')
            for (node, mat), (v, t, n, uv) in M.items():
                T = np.stack([v[:, 0] + i * 256, -(v[:, 2] + j * 256), v[:, 1]], 1).astype(float)[t]; e = np.maximum(np.hypot(*(T[:, 1, :2] - T[:, 0, :2]).T), np.hypot(*(T[:, 2, :2] - T[:, 0, :2]).T)); e = np.maximum(e, np.hypot(*(T[:, 2, :2] - T[:, 1, :2]).T)); n = np.clip(np.ceil(e / .35), 1, 64).astype(int)
                for k in np.unique(n):
                    a, b = np.meshgrid(np.arange(k + 1) / k, np.arange(k + 1) / k); m = a + b <= 1 + 1e-9; a, b = a[m][None, :, None], b[m][None, :, None]
                    for part in np.array_split(T[n == k], max(1, (n == k).sum() * a.size // 3_000_000)):
                        p = (part[:, :1] + (part[:, 1:2] - part[:, :1]) * a + (part[:, 2:] - part[:, :1]) * b).reshape(-1, 3); put(Z, *p.T)
                        if mat in ('asphalt', 'road_concrete'): put(road, *p.T)
            I = json.load(open(f + '.json'))
            for k, v in I.get('plants', {}).items():
                s = q[k.split('|')[0]]; v = np.array(v).reshape(-1, 7)
                for r in v: P.append((r[0] + i * 256, -(r[2] + j * 256), r[1], s['height'] * r[4], s['radius'] * r[4], 'palm' in k or 'oak' in k))
    g = Z.copy(); d = np.arange(-12, 13) * C; dx, dy = np.meshgrid(d, d)
    for x, y, z, h, r, tree in P:                                                 # a bush is a closed dome, a tree a trunk (its crown is above the line of sight)
        if tree: put(g, np.array([x]), np.array([y]), np.array([z + 3.0]))
        else: q2 = dx ** 2 + dy ** 2; m = q2 < (.9 * r) ** 2; put(g, x + dx[m], y + dy[m], z + h * np.sqrt(1 - q2[m] / r ** 2))
    return {'': (Z, road), ' with plants': (g, road)}
def scan():
    import points, county, wg_state
    from rasterio.features import rasterize
    from rasterio.transform import from_origin
    Z = np.full((NY, NX), -9.0, np.float32); lo = np.full((NY, NX), 99.0, np.float32); G, K = wg_state.load('miami')
    for i in range(X0 // 256, (X0 + NX // 2) // 256):
        for j in range(-(Y0 + NY // 2) // 256, -Y0 // 256):
            q = points.tile(i, j) if os.path.exists(county.C / f'noaa/{i}_{j}.pts') else np.zeros(0, [('x', 'f8'), ('y', 'f8'), ('z', 'f4'), ('k', 'u1')])
            if not len(q): continue
            put(Z, q['x'], q['y'], q['z']); a, b = ((q['y'] - Y0) / C).astype(int).clip(0, NY - 1), ((q['x'] - X0) / C).astype(int).clip(0, NX - 1); np.minimum.at(lo, (a, b), np.where((q['k'] & 63) == 13, 99, q['z']))
    near = [l.strip(l.ul + .4, l.ur - .4) for l in G.links if l.kind != 'service' and l.poly.bounds[0] < 2300 and l.poly.bounds[2] > -2300]; m = rasterize([(p, 1) for p in near if not p.is_empty], (NY, NX), transform=from_origin(X0, Y0 + NY * C, C, C), fill=0)[::-1] > 0
    low = ndimage.percentile_filter(np.where(lo < 90, lo, -9), 60, 5); Z = np.where(m & (low > -5), np.minimum(Z, low + .15), Z); return {'': (Z, np.where(m, low, -9))}      # cars on the road are not walls
def look(Z, road, out):
    r = np.arange(3.0, 600, .4)
    for s, x, y, hx, hy in eyes():
        w = road[int((y - Y0) / C) - 2:int((y - Y0) / C) + 3, int((x - X0) / C) - 2:int((x - X0) / C) + 3]; w = w[w > -5]
        if not len(w): continue
        z0 = float(np.median(w)); eye = z0 + 1.75; ex, ey = x - hx * 6.6, y - hy * 6.6; seen, deg = [], []
        for a in np.radians(np.arange(-27, 27.1, 1.0)):
            c, t = math.cos(a), math.sin(a); dx, dy = hx * c + hy * t, hy * c - hx * t; i, j = ((ey + dy * r - Y0) / C).astype(int), ((ex + dx * r - X0) / C).astype(int); m = (i >= 0) & (j >= 0) & (i < NY) & (j < NX); z = Z[i[m], j[m]]; q = r[m]
            wet = z < .3; ang = np.degrees(np.arctan2(np.where(wet, 0.0, z) - eye, q)); top = np.maximum.accumulate(np.r_[-90, np.where(wet, -90, ang)])[:-1]; v = wet & (ang > top); step = np.diff(np.r_[ang[0], ang]).clip(0, 5); land = q > 8
            h = float(np.minimum(step, np.maximum(ang - top, 0))[v & land].sum()); seen.append(h > .15); deg.append(h)
        out.setdefault(str(s), {}).update({'road': round(z0, 2)}); yield s, float(np.mean(seen)), float(np.mean(deg)), float(np.mean(np.array(seen)[:27])), float(np.mean(np.array(seen)[28:]))
def main():
    k = sys.argv[1]
    if k == 'compare': return compare(*[json.load(open(f)) for f in sys.argv[2:5]])
    A = model(sys.argv[3] if len(sys.argv) > 3 else os.path.join(R, 'cache/worldgen/miami/tiles')) if k == 'model' else scan(); out = {}
    for n, (Z, road) in A.items():
        t = [(out[str(s)].__setitem__('open' + n, [round(a, 2), round(b, 2), round(c, 2), round(d, 2)]), a, b)[1:] for s, a, b, c, d in look(Z, road, out)]
        print(k + n, len(t), 'points: water in', round(100 * np.mean([q[0] for q in t])), '% of the directions, mean height', round(float(np.mean([q[1] for q in t])), 2), 'degrees; no water at', sum(q[0] == 0 for q in t), 'points')
    json.dump(out, open(sys.argv[2], 'w'))
def compare(a, b, c):
    import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
    f, ax = plt.subplots(2, 1, figsize=(13, 6.4), sharex=True)
    for i, (n, t) in enumerate((('open', 'without plants'), ('open with plants', 'with plants'))):
        for d, l, col, w in ((a, 'before', '#c0392b', 1.6), (b, 'now', '#111111', 2.0), (c, 'laser scan 2019 (its plants included)', '#4a7fb5', 1.4)):
            k = sorted(d, key=int); v = [d[s].get(n, d[s]['open'])[0] * 100 for s in k]; ax[i].plot([int(s) for s in k], v, color=col, lw=w, label=f'{l}: mean {np.mean(v):.0f} %')
        ax[i].set_title('MacArthur Causeway, ' + t, loc='left', fontsize=10); ax[i].set_ylabel('% of the picture width\nwith open water'); ax[i].legend(frameon=False, fontsize=8); ax[i].grid(alpha=.25); ax[i].set_ylim(0, 100); [ax[i].spines[q].set_visible(False) for q in ('top', 'right')]
    ax[1].set_xlabel('distance along the set path, m (east bridge 3600 to 4200, islands, west bridge from 7300)'); plt.tight_layout(); plt.savefig(os.path.join(R, 'Handoff/renders/worldgen/miami_causeway_water.png'), dpi=80)
if __name__ == '__main__': main()
