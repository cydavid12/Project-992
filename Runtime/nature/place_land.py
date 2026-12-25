"""Plants, loose rocks and grass masks for a landscape drive: python3 Runtime/nature/place_land.py swiss-alps [width m]   (after terrain.py) -> cache/worlds/<slug>/nature, same files as place.py.
The aerial photograph decides where plants grow; slope and height decide which; rocks gather below steep ground."""
import json, math, os, sys
import cv2, numpy as np
from scipy import ndimage
import cover_mask as cm, terrain as TR
from place import noise
ROOT = TR.ROOT; T = 256
MIX = {   # trees per hectare where the photo is dark green, tree mix, tree line m, shrubs per ha, shrub mix, rocks per ha on open ground, wild grass, rock size (median m)
    "swiss-alps": dict(trees=420, mix={"spruce": 6, "larch": 3, "cedar_lebanon": 0}, line=2000, shrubs=60, smix={"heath": 5, "birch_dwarf": .6}, rocks=230, wild="g_tussock", size=.7), "norway": dict(trees=420, mix={"birch": 6, "spruce": .6}, line=420, shrubs=230, smix={"heath": 5, "birch_dwarf": 2}, rocks=190, wild="g_tussock", size=.75),
    "iceland": dict(trees=0, mix={"birch_dwarf": 1}, line=0, shrubs=40, smix={"birch_dwarf": 1, "heath": 2}, rocks=260, wild="g_tussock", size=.55), "amalfi": dict(trees=230, mix={"stone_pine": 1, "olive": 4, "cypress": 1.2, "lemon": 1}, line=900, shrubs=650, smix={"maquis": 6, "opuntia": .5, "bougainvillea": .2}, rocks=160, wild="g_dry", size=.35)}
def main(slug, width=420.):
    import geo
    p = geo.Place(slug); b = p.benched(); g = b if isinstance(b, dict) else dict(p.terrain[0], z=b); g = dict(g, z=np.nan_to_num(np.asarray(g["z"], np.float32), nan=float(np.nanmin(g["z"])))); S = MIX[slug]; lat, lon = p.origin[:2] if not isinstance(p.origin, dict) else (p.origin["lat"], p.origin["lon"]); ph = TR.Photo(slug, lat, lon); path = np.asarray(p.path)[:, :2]; out = f"{ROOT}/cache/worlds/{slug}/nature"; os.makedirs(out, exist_ok=True)
    from scipy.spatial import cKDTree; dense = np.concatenate([np.linspace(a, c, 6)[:-1] for a, c in zip(path[:-1], path[1:])]); road = cKDTree(dense); water = [np.asarray(w["rings"][0]) for w in p.water]; near = [np.asarray(r["xy"], float) for r in p.roads]; lines = [q for r in near for q in np.concatenate([np.linspace(a, c, max(2, int(np.hypot(*(c - a)) / 2))) for a, c in zip(r[:-1], r[1:])])] if near else dense; roads = cKDTree(np.array(lines))
    bx = [np.asarray(h["rings"][0]) for h in p.buildings]; tiles = sorted({(math.floor((x + dx) / T), math.floor((-y + dy) / T)) for x, y in dense[::10] for dx in np.arange(-width, width + 1, 128) for dy in np.arange(-width, width + 1, 128)}); R = []
    for i, j in tiles:
        rg = np.random.default_rng([992, i + 5000, j + 5000]); x0, z0 = i * T, j * T; n = 512; X, Z = np.meshgrid(x0 + (np.arange(n) + .5) * T / n, z0 + (np.arange(n) + .5) * T / n); h = TR.sample(g, X, -Z); gz, gx = np.gradient(h, T / n); slope = np.degrees(np.arctan(np.hypot(gx, gz))); im, _ = ph.grid(x0, -z0 - T, x0 + T, -z0, T / n); f = cv2.resize(im, (n, n))[::-1].astype(np.float32)
        green = np.clip((f[..., 1] - np.maximum(f[..., 0] * 1.02, f[..., 2])) / 14, 0, 1); lum = f.mean(2); dark = np.clip((112 - ndimage.gaussian_filter(lum, 2)) / 34, 0, 1) * np.clip(ndimage.gaussian_filter(green, 3) * 2.2, 0, 1); dr = road.query(np.stack([X.ravel(), -Z.ravel()], 1))[0].reshape(n, n); ra = roads.query(np.stack([X.ravel(), -Z.ravel()], 1), distance_upper_bound=60)[0].reshape(n, n).clip(0, 60)
        wet = np.zeros((n, n), np.uint8); [cv2.fillPoly(wet, [np.round((q * [1, -1] - [x0, z0]) * n / T).astype(np.int32)], 1) for q in water + bx]; ok = (wet == 0) & (ra > 4.6); P = {}; trees = []
        def put(sp, dens, slope_max, gap, size, sig, sink=0., v=None, crown=0.):
            N = rg.poisson(np.clip(dens, 0, None).mean() * T * T / 1e4); w = np.where(ok & (slope < slope_max) & (ra > gap), np.clip(dens, 0, None), 0).ravel()
            if N < 1 or w.sum() <= 0: return
            for c in rg.choice(n * n, min(N, int((w > 0).sum())), replace=False, p=w / w.sum()):
                a, b_ = divmod(int(c), n); s_ = sp if isinstance(sp, str) else list(sp)[int(rg.choice(len(sp), p=np.array(list(sp.values()), float) / sum(sp.values())))]; k = float(np.clip(size * math.exp(rg.normal(0, sig)), size * .35, size * 5)); x, z = X[a, b_] + rg.uniform(-.25, .25), Z[a, b_] + rg.uniform(-.25, .25); vv = int(rg.choice(4, p=[.34, .3, .2, .16])) if v is None else int(rg.integers(4))
                P.setdefault(f"{s_}|{vv}", []).extend([round(float(x - x0), 2), round(float(h[a, b_] - sink * k), 2), round(float(z - z0), 2), round(float(rg.uniform(0, 6.28)), 2), round(k, 2), round(float(rg.random()), 2), round(float(max(0, rg.normal(.03, .12))), 2)])
                if crown: trees.append((x - x0, z - z0, crown))
        cl = noise(X, Z, 38, 2) * .6 + noise(X, Z, 13, 5) * .4; hi = np.clip((S["line"] - h) / 120, 0, 1); below = np.clip(ndimage.gaussian_filter(np.clip((slope - 36) / 14, 0, 1), 26) * 3.2, 0, 1)
        if S["trees"]: put(S["mix"], S["trees"] * dark * hi * np.clip(cl * 3 - .8, 0, 1.6), 47, 7.5, .85, .24, .02, crown=2.6)
        put(S["smix"], S["shrubs"] * np.clip(green * 1.6, 0, 1) * np.clip(cl * 3 - .9, 0, 2), 44, 5.2, .95, .28); put("rock", S["rocks"] * (.25 + 2.2 * below) * np.clip(noise(X, Z, 21, 9) * 3.4 - 1.1, 0, 2.2), 41, 4.9, S["size"], .75, .12, v=0)
        wild = (np.clip(green * 1.7 - .15, 0, 1) * np.clip((44 - slope) / 12, 0, 1) * ok * np.clip((ra - 4.6) / 1.5, 0, 1) * 255).astype(np.uint8); y, x = np.mgrid[0:n, 0:n] * T / n; lit = np.zeros((n, n), np.float32)
        for tx, tz, r in trees[:1200]: a0, a1, b0, b1 = [int(np.clip(q * n / T, 0, n)) for q in (tz - 6, tz + 6, tx - 6, tx + 6)]; lit[a0:a1, b0:b1] = np.maximum(lit[a0:a1, b0:b1], np.exp(-((x[a0:a1, b0:b1] - tx) ** 2 + (y[a0:a1, b0:b1] - tz) ** 2) / (r * r)))
        cm.save(f"{out}/{i}_{j}.png", np.dstack([np.zeros_like(wild), np.clip((ra - 4.4) / 4 * 255, 0, 255).astype(np.uint8), wild, (lit * 255).astype(np.uint8)])); q = np.linspace(0, T, 129); HX, HZ = np.meshgrid(x0 + q, z0 + q); TR.sample(g, HX, -HZ).astype("<f4").tofile(f"{out}/{i}_{j}.h"); json.dump(dict(corner=[x0, 0, z0], plants=P, wild=S["wild"]), open(f"{out}/{i}_{j}.json", "w")); R.append([i, j, sum(map(len, P.values())) // 7])
    json.dump(dict(tile=T, wear=0., tiles=R), open(f"{out}/index.json", "w")); print(slug, len(R), "tiles,", sum(r[2] for r in R), "plants and rocks, most", max(r[2] for r in R))
if __name__ == "__main__": main(sys.argv[1], float(sys.argv[2]) if len(sys.argv) > 2 else 420.)
