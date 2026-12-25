"""Single trees from public-domain laser scans (Runtime/data/lidar): python3 Runtime/nature/trees_lidar.py miami [--only x0,y0,x1,y1] [--near 200] [--fresh]
NOAA topobathymetric lidar 2019 where it exists (credit NOAA and USGS); in 16 m cells without it (Wynwood, Julia Tuttle Causeway, Collins Avenue north of 23rd Street) the county scan of 2024 (USGS 3DEP; fetch it first: python3 Runtime/data/lidar/county.py, 2.2 GB, slow server).
Writes cache/nature/trees/<slug>.json {"tiles": {"x_y": {"cover": 16 rows of 16 bits (16 m cells, row 0 north) that a scan covers, "trees": [[x, y, height, crown width, kind, trunk seen], ...], "low": [[x, y, height], ...]}}}: x east, y north in the place's metres.
kind: "palm" (rough star of fronds that lets pulses through) or "broad" (closed, smooth crown). The scan knows no species: place.py chooses those by kind, height, width and street. low: square metres of hedge or shrub, .3 to 2.4 m high, on planted ground within 45 m of the path.
Needs laspy[lazrs], pyproj, opencv, scipy. Tiles lie within --near metres of the driven path; a tile that is done is kept, so a stopped run goes on where it was. After wg_import.py or a change of district: --fresh."""
import argparse, http.client, json, math, multiprocessing as mp, os, sys, time
import numpy as np, shapely, shapely.ops
from shapely.geometry import box, LineString
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.path[:0] = [f"{ROOT}/Runtime/{d}" for d in ("worldgen", "data/lidar")] + [f"{ROOT}/World"]
T, PAD, C = 256, 14, .25; G = K = F = LINE = None
def again(f, n=6):          # the public store drops a connection now and then; finished pieces are kept
    for k in range(n):
        try: return f()
        except (OSError, http.client.HTTPException):
            if k == n - 1: raise
            time.sleep(1 + 2 * k)
def points(b):
    """Scan points in the place's own frame. points.around(raw=True) scales both axes by cos(latitude); on the ellipsoid that is 0.5 % too long northward (0.6 m at a tile's edge), so the way goes back over longitude and latitude."""
    import points as P
    cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2; lon, lat = F.lonlat([cx, cy]); q = again(lambda: P.around(lon, lat, max(b[2] - b[0], b[3] - b[1]) / 2 + 2, raw=True)); mx, my = P.merc(lon, lat); k = math.cos(math.radians(lat))
    xy = F.xy(np.degrees((mx + q[:, 0] / k) / P.R), np.degrees(2 * np.arctan(np.exp((my + q[:, 1] / k) / P.R)) - math.pi / 2)); f = (xy[:, 0] > b[0]) & (xy[:, 0] < b[2]) & (xy[:, 1] > b[1]) & (xy[:, 1] < b[3]); return np.c_[xy, q[:, 2:]][f]
def county(b):       # USGS 3DEP 2024, only classes the 2019 scan knows: 1 above ground, 2 ground (20: ground at a kerb line)
    import county as Q
    p = Q.box(*b); k = p["k"] & 63; f = np.isin(k, (1, 2, 20)); return np.c_[p["x"][f], p["y"][f], p["z"][f], np.where(k[f] == 1, 1, 2)]
def cells(b, xy):    # points per 16 m cell of the padded square
    n = math.ceil((b[2] - b[0]) / 16) + 2; c, r = np.floor(xy[:, 0] / 16).astype(int) - math.floor(b[0] / 16), np.floor(xy[:, 1] / 16).astype(int) - math.floor(b[1] / 16); a = np.zeros((n, n), int); np.add.at(a, (r, c), 1); return a, r, c
def both(b):
    """The scan of 2019; where it has no 16 m cell, the one of 2024."""
    q = points(b); a, _, _ = cells(b, q) if len(q) else cells(b, np.zeros((0, 2))); w = county(b)
    if not len(w): return q
    _, r, c = cells(b, w); w = w[a[r, c] < 256 * 4]; a, r, c = cells(b, q); return np.r_[q[a[r, c] >= 256 * 4], w]
def raster(b, xy, z=None):
    n = round((b[2] - b[0]) / C); i, j = ((b[3] - xy[:, 1]) / C).astype(int).clip(0, n - 1), ((xy[:, 0] - b[0]) / C).astype(int).clip(0, n - 1); a = np.zeros((n, n), np.float32); np.maximum.at(a, (i, j), z) if z is not None else np.add.at(a, (i, j), 1); return a, i, j
def shape(p, x=None, y=None):
    ht = np.percentile(p[:, 2], 99); x, y = (np.median(p[:, 0]), np.median(p[:, 1])) if x is None else (x, y); ar = len(np.unique(np.floor(p[:, :2] / C).astype(np.int64) @ [1, 1 << 20])) * C * C * 1.6; return x, y, ht, min(2 * np.percentile(np.hypot(p[:, 0] - x, p[:, 1] - y), 93), 2.4 * math.sqrt(ar / math.pi) + .9), np.median(p[:, 2]) / ht
def split(p, depth=0):
    """Palms that touch: a wide group is parted in two as long as that yields compact high crowns of palm size."""
    s = shape(p)
    if s[3] < 8.2 or len(p) < 60 or depth > 2: return [p]
    a = p[:, :2]; e = np.linalg.eigh(np.cov(a.T))[1][:, 1]; u = (a - a.mean(0)) @ e; c = np.array([a[u < 0].mean(0), a[u >= 0].mean(0)])
    for _ in range(12): k = np.hypot(*(a[:, None] - c).transpose(2, 0, 1)).argmin(1); c = np.array([a[k == n].mean(0) if (k == n).any() else c[n] for n in (0, 1)])
    P = [p[k == n] for n in (0, 1)]
    if min(map(len, P)) < 25 or math.dist(*c) < 3: return [p]
    Q = [r for g in P for r in split(g, depth + 1)]; S = [shape(r) for r in Q]; return Q if sum(v[4] > .71 and v[3] < 8.2 for v in S) >= len(S) / 2 and min(v[3] for v in S) > 2.8 else [p]
def feel(tr, h, x, y, ht, w):
    """What tells a palm from a closed crown: the share of pulses that get through, and the step (m) between neighbouring half metres of the top. Read off Lummus Park, where every kind stands alone."""
    p = h[tr.query_ball_point([x, y], min(w / 2, 5) * .8)]
    if len(p) < 12: return .4, .4
    u = p[p[:, 2] > max(ht * .45, 1.5)]; a = np.full((25, 25), -1.); g = np.floor((u[:, :2] - [x - 6, y - 6]) / .5).astype(int).clip(0, 24); np.maximum.at(a, (g[:, 1], g[:, 0]), u[:, 2]); a[a < 0] = np.nan
    d = np.r_[(a[1:] - a[:-1]).ravel(), (a[:, 1:] - a[:, :-1]).ravel()]; d = d[np.isfinite(d)]; return float((p[:, 2] < ht * .45).mean()), float(np.median(abs(d))) if len(d) > 5 else .4
palmy = lambda pen, step: 19.9 * pen + 16.3 * step - 12.1          # fitted to 111 coconut palms and 22 closed crowns that stand alone in Lummus Park: 97 and 95 % right
def detect(b, q):
    import cv2; from scipy import ndimage as nd; from scipy.spatial import cKDTree
    B = box(*b); near = lambda t, g: shapely.unary_union([g[k] for k in t.query(B)]).buffer(0) if len(t.query(B)) else shapely.Polygon()
    houses = near(K.tree, [h.poly for h in K.houses]).buffer(1.6); deck = shapely.unary_union([G.bridge_poly.intersection(B.buffer(9)).buffer(6)]) if G.bridge_poly is not None and not G.bridge_poly.is_empty else shapely.Polygon(); road, land = G.car.intersection(B), G.land.intersection(B)
    g = q[q[:, 3] == 2]; z0 = G.H(q[:, :2]) + 0.
    if len(g) > 50: d = g[:, 2] - G.H(g[:, :2]); t = cKDTree(g[:, :2]); r, i = t.query(q[:, :2], k=4, distance_upper_bound=12); w = np.where(np.isfinite(r), 1 / (r + .3), 0); z0 += (w * np.r_[d, 0][i]).sum(1) / np.maximum(w.sum(1), 1e-6)          # the scan's own ground
    h = np.c_[q[:, :2], q[:, 2] - z0]; f = (q[:, 3] == 1) & (h[:, 2] > 1.) & (h[:, 2] < 32); h = h[f]
    for no in (houses, deck): h = h[~shapely.contains_xy(no, h[:, 0], h[:, 1])] if not no.is_empty else h
    h = h[~(shapely.contains_xy(road, h[:, 0], h[:, 1]) & (h[:, 2] < 3.6))]; h = h[shapely.contains_xy(land, h[:, 0], h[:, 1])]; v = h[h[:, 2] > 2.6]
    if len(v) < 20: return []
    k = cKDTree(v[:, :2]).query(v[:, :2], k=10)[1]; e = v[k] - v[k].mean(1, keepdims=True); M = np.einsum("nki,nkj->nij", e, e) / 10; det = np.maximum(M[:, 0, 0] * M[:, 1, 1] - M[:, 0, 1] ** 2, 1e-6); A, Bz = M[:, 0, 2], M[:, 1, 2]
    v = v[np.sqrt(np.maximum(M[:, 2, 2] - (A * A * M[:, 1, 1] - 2 * A * Bz * M[:, 0, 1] + Bz * Bz * M[:, 0, 0]) / det, 0)) > .13]          # awnings, terraces and unmapped roofs are flat over ten neighbours, crowns are not
    if len(v) < 20: return []
    k = cKDTree(v).query(v, k=12)[1]; e = v[k] - v[k].mean(1, keepdims=True); e = np.linalg.eigvalsh(np.einsum("nki,nkj->nij", e, e)); bad = (e[:, 1] < .03 * e[:, 2]) | (e[:, 0] < .008 * e[:, 2])          # in space: a line (power lines) or a sheet (facades, eaves)
    v = v[~(bad | (bad[k].mean(1) > .5))]
    if len(v) < 20: return []
    ground, _, _ = raster(b, g[:, :2]); top, i, j = raster(b, v[:, :2], v[:, 2]); full = cv2.dilate(top, np.ones((3, 3), np.uint8)); S = nd.gaussian_filter(full ** .5, .8 / C); m = nd.maximum_filter(S, footprint=np.hypot(*np.mgrid[-7:8, -7:8]) <= 1.75 / C) == S
    seed, n = nd.label(m & (S > .35)); lab = np.zeros_like(seed); mask = full > 0
    from skimage.segmentation import watershed
    lab = watershed(-S, seed, mask=mask); P = nd.maximum_position(S, seed, range(1, n + 1)); par = np.arange(n + 1)
    # shoulders of one crown: neighbours join when no dip parts them and the tops stand close
    for di, dj in ((0, 1), (1, 0)):
        A, Bb = lab[: lab.shape[0] - di, : lab.shape[1] - dj], lab[di:, dj:]; e = (A != Bb) & (A > 0) & (Bb > 0); s = np.minimum(S[: S.shape[0] - di, : S.shape[1] - dj], S[di:, dj:])[e]; a_, b_ = np.minimum(A[e], Bb[e]), np.maximum(A[e], Bb[e])
        for key in np.unique(a_.astype(np.int64) * (n + 1) + b_): u, w = divmod(int(key), n + 1); sd = s[(a_ == u) & (b_ == w)].max(); pu, pw = P[u - 1], P[w - 1]; lo = min(S[pu], S[pw]); dist = math.dist(pu, pw) * C; (sd > lo * (.95 if dist < 2.6 else .985 if dist < 3.4 else 2)) and par.__setitem__(slice(None), np.where(par == par[w], par[u], par))
    allp = np.c_[q[:, :2], q[:, 2] - z0][(q[:, 3] < 3) & (q[:, 2] - z0 < 32)]; ta = cKDTree(allp[:, :2])
    # a closed crown has several shoulders: neighbours that are both closed join over a shallow dip while the crown stays no wider than such a tree grows
    lab = par[lab]; ids = np.unique(lab[lab > 0]); own = lab[i, j]; size = np.bincount(lab.ravel(), minlength=n + 1) * C * C; info = {}
    for k in ids:
        p = v[own == k]
        if len(p) >= 14: c = np.median(p[:, :2], 0); ht = np.percentile(p[:, 2], 99); info[k] = (ht, palmy(*feel(ta, allp, *c, ht, 2 * math.sqrt(size[k] / math.pi))))
    E = {}
    for di, dj in ((0, 1), (1, 0)):
        A, Bb = lab[: lab.shape[0] - di, : lab.shape[1] - dj], lab[di:, dj:]; e = (A != Bb) & (A > 0) & (Bb > 0); s = np.minimum(S[: S.shape[0] - di, : S.shape[1] - dj], S[di:, dj:])[e]; key = np.minimum(A[e], Bb[e]).astype(np.int64) * (n + 1) + np.maximum(A[e], Bb[e]); o = np.argsort(key, kind="stable"); key, s = key[o], s[o]; at = np.r_[0, np.nonzero(np.diff(key))[0] + 1] if len(key) else np.zeros(0, int)
        for ky, mx, m_ in zip(key[at], np.maximum.reduceat(s, at) if len(at) else [], np.diff(np.r_[at, len(key)])): u = E.setdefault(int(ky), [0, 0]); u[0] = max(u[0], mx); u[1] += m_
    par = np.arange(n + 1); top_ = {k: S[P[k - 1]] for k in ids}
    def root(a):
        while par[a] != a: a = par[a]
        return a
    for ky, (sd, m_) in sorted(E.items(), key=lambda t: -t[1][0]):
        u, w = map(root, divmod(ky, n + 1))
        if u == w or u not in info or w not in info: continue
        (hu, pu), (hw, pw) = info[u], info[w]; lo = min(top_[u], top_[w]); hi = max(hu, hw); a_ = size[u] + size[w]; one_ = min(size[u], size[w]) < 7          # a scrap of crown belongs to its neighbour
        if pu < 0 and pw < 0 and min(hu, hw) > .7 * hi and m_ > 5 and sd > lo * (.90 if one_ else .955) and 2 * math.sqrt(a_ / math.pi) < min(12.5, 2.5 + .8 * hi): par[w] = u; size[u] = a_; top_[u] = max(top_[u], top_[w]); info[u] = (hi, max(pu, pw)); P[u - 1] = P[u - 1] if hu >= hw else P[w - 1]
    par = np.array([root(k) for k in range(n + 1)]); lab = par[lab]; pl = lab[i, j]; out = []; tr = cKDTree(h[:, :2]); order = np.argsort(pl); cuts = np.searchsorted(pl[order], np.arange(1, n + 2))
    parts = []
    for k in range(1, n + 1):
        p = v[order[cuts[k - 1]:cuts[k]]]
        if len(p) < 14: continue
        c = np.array(P[k - 1]); q_ = split(p) if k not in info or info[k][1] >= 0 else [p]; c = c if len(q_) > 1 or k not in info or info[k][1] >= 0 else np.array([((b[3] - np.median(p[:, 1])) / C + c[0]) / 2, ((np.median(p[:, 0]) - b[0]) / C + c[1]) / 2]); parts += [(r, None, None) for r in q_] if len(q_) > 1 else [(p, b[0] + (c[1] + .5) * C, b[3] - (c[0] + .5) * C)]
    for p, x, y in parts:
        x, y, ht, w, mid = shape(p, x, y); pen, step = feel(ta, allp, x, y, ht, w)
        if pen > .6:                                                                                                          # balconies or a crane over a tree: once more without them
            p = p[p[:, 2] < 1.35 * np.median(p[:, 2])]
            if len(p) < 14: continue
            x, y, ht, w, mid = shape(p); pen, step = feel(ta, allp, x, y, ht, w)
            if pen > .6: continue
        if step < .1: continue                                                                                                # tents and awnings
        cr = p[p[:, 2] > max(2.6, ht * .55)]
        if ht < 3.2 or w < 2.6 or len(cr) < 10: continue                                                                      # lamps, poles, signs, posts, umbrellas
        ev = np.linalg.eigvalsh(np.cov(p[:, :2].T)); A_ = np.c_[p[:, :2] - [x, y], np.ones(len(p))]; res = np.std(p[:, 2] - A_ @ np.linalg.lstsq(A_, p[:, 2], rcond=None)[0])
        if ev[0] < .11 * ev[1] and ev[0] < .35: continue                                                                      # wires, beams, rails
        near_ = np.array(tr.query_ball_point([x, y], max(1.6, min(w * .4, 3)))); col = h[near_] if len(near_) else h[:0]; low = col[col[:, 2] < ht * .6]; spread = np.percentile(p[:, 2], 90) - np.percentile(p[:, 2], 10); ij = ((b[3] - p[:, 1]) / C).astype(int), ((p[:, 0] - b[0]) / C).astype(int); gr = ground[ij].mean() / C / C
        if res < .22 or spread < .4 or gr < .15 and res < .55 or ht < 4.6 and np.std(p[:, 2]) < .4: continue                                                    # awnings, canopies, roofs without a mapped house: flat and tight
        palm = palmy(pen, step) > 0 and mid > .6 and (w < 9.2 or w < min(13, .95 * ht) and palmy(pen, step) > 1)
        if palm: w = min(w, 8.6)
        if palm: q_ = cr[np.hypot(cr[:, 0] - x, cr[:, 1] - y) < 4]; x, y = x * .5 + .5 * np.median(q_[:, 0]), y * .5 + .5 * np.median(q_[:, 1])
        seen = 0; tk = col[(col[:, 2] > 1.) & (col[:, 2] < ht * .62)]
        if palm and len(tk) >= 3: m2 = np.median(tk[:, :2], 0); t2 = tk[np.hypot(*(tk[:, :2] - m2).T) < .45]; (len(t2) >= max(3, .5 * len(tk))) and (seen := 1); x, y = (np.mean(t2[:, :2], 0) if seen else (x, y))
        out.append([x, y, ht, w, "palm" if palm else "broad", seen])
    return out
def low(b, q, i, j):
    """Hedges, shrubs and high ground cover on planted ground: square metres where more than half of the low pulses stop between .3 and 2.4 m."""
    B = box(*b); near = LINE.buffer(45).intersection(B)
    if near.is_empty: return []
    c = G.classes(box(i * T, -(j + 1) * T, (i + 1) * T, -j * T)); soft = shapely.unary_union([c[k] for k in ("lawn", "grass", "median") if k in c]).buffer(-.3).intersection(near)
    if soft.is_empty: return []
    shapely.prepare(soft); q = q[shapely.contains_xy(soft, q[:, 0], q[:, 1])]; g = q[q[:, 3] == 2]
    if len(q) < 50 or len(g) < 10: return []
    from scipy.spatial import cKDTree
    z = G.H(q[:, :2]) + 0.; d = g[:, 2] - G.H(g[:, :2]); r, k = cKDTree(g[:, :2]).query(q[:, :2], k=6, distance_upper_bound=9); w = np.where(np.isfinite(r), 1 / (r + .3), 0); z += (w * np.r_[d, 0][k]).sum(1) / np.maximum(w.sum(1), 1e-6); h = q[:, 2] - z; f = h < 2.4; q, h = q[f], h[f]; n = T
    ix = np.floor(q[:, 0] - i * T).astype(int).clip(0, n - 1) + n * np.floor(-j * T - q[:, 1]).astype(int).clip(0, n - 1); up = (h > .3) & (q[:, 3] == 1); a, u = np.bincount(ix, minlength=n * n), np.bincount(ix[up], minlength=n * n); o = np.argsort(ix[up], kind="stable"); s = np.split(h[up][o], np.cumsum(u)[:-1])
    good = (u >= 3) & (u > .45 * a); N = good.reshape(n, n); s_ = np.pad(N, 1).astype(int); nb = sum(s_[1 + dy: n + 1 + dy, 1 + dx: n + 1 + dx] for dy in (-1, 0, 1) for dx in (-1, 0, 1)); good &= nb.ravel() > 2          # not a single post, sign or bench
    return [[round(i * T + k % n + .5, 1), round(-j * T - k // n - .5, 1), round(float(np.percentile(s[k], 85)), 2)] for k in np.nonzero(good)[0]]
def one(a):
    i, j, f = a
    b = (i * T - PAD, -(j + 1) * T - PAD, (i + 1) * T + PAD, -j * T + PAD); q = both(b); cov = np.zeros((16, 16), int)
    if len(q): c, r = ((q[:, 0] - i * T) // 16).astype(int), ((-j * T - q[:, 1]) // 16).astype(int); k = (c >= 0) & (c < 16) & (r >= 0) & (r < 16); np.add.at(cov, (r[k], c[k]), 1)
    cov = cov > 256 * 4; R = [t for t in detect(b, q) if 0 <= t[0] - i * T < T and 0 <= -j * T - t[1] < T] if cov.any() else []; G_ = G.car.intersection(box(*b)); shapely.prepare(G_); keep = []
    for t in R:       # a crown may hang over the carriageway, a trunk may not stand on it
        p = shapely.Point(t[:2])
        if not G_.is_empty and G_.buffer(.45).contains(p):
            n = shapely.ops.nearest_points(G_.buffer(.7).boundary, p)[0]
            if n.distance(p) > 2.6: continue
            t[0], t[1], t[5] = n.x, n.y, 0
        keep.append([round(float(t[0]), 2), round(float(t[1]), 2), round(float(t[2]), 1), round(float(t[3]), 1), t[4], int(t[5])])
    if cov.any() and not G.land.intersects(box(*b)) and (q[:, 3] == 2).mean() > .02: print(f"tile {i} {j}: the scan sees land, the city data has none. Old cache/geo? Run Runtime/worldgen/wg_import.py again", flush=True)
    json.dump(dict(cover=[int("".join("1" if v else "0" for v in r), 2) for r in cov], trees=keep, low=low(b, q, i, j) if cov.any() else []), open(f + ".new", "w")); os.replace(f + ".new", f); return len(keep)
def tiles(slug, near):
    global LINE
    p = f"{ROOT}/{G.D.get('path', '')}"; LINE = LineString([(v[0], -v[2]) for v in json.load(open(p))["line"]]) if os.path.isfile(p) else G.main; g = LINE.buffer(near); b = g.bounds; shapely.prepare(g)
    return [(i, j) for i in range(math.floor(b[0] / T), math.ceil(b[2] / T)) for j in range(math.floor(-b[3] / T), math.ceil(-b[1] / T)) if g.intersects(box(i * T, -(j + 1) * T, (i + 1) * T, -j * T))]
def load(slug):
    f = f"{ROOT}/cache/nature/trees/{slug}.json"; return json.load(open(f))["tiles"] if os.path.exists(f) else {}
def main():
    global G, K, F
    p = argparse.ArgumentParser(); p.add_argument("slug"); p.add_argument("--only"); p.add_argument("--near", type=float, default=200); p.add_argument("--fresh", action="store_true"); a = p.parse_args(); import wg_state, geo_fetch; G, K = wg_state.load(a.slug); F = geo_fetch.Frame(*G.D["origin"])
    D = f"{ROOT}/cache/nature/trees"; os.makedirs(f"{D}/{a.slug}", exist_ok=True); todo = tiles(a.slug, a.near)
    if a.only: x0, y0, x1, y1 = map(int, a.only.split(",")); todo = [q for q in todo if x0 <= q[0] <= x1 and y0 <= q[1] <= y1]
    f = lambda i, j: f"{D}/{a.slug}/{i}_{j}.json"; go = [(i, j, f(i, j)) for i, j in todo if a.fresh or not os.path.exists(f(i, j))]
    with mp.get_context("fork").Pool(4) as pool: [print(f"{n} of {len(go)}", flush=True) for n, _ in enumerate(pool.imap_unordered(one, go), 1) if n % 20 == 0]
    A = {os.path.basename(n)[:-5]: json.load(open(f"{D}/{a.slug}/{n}")) for n in sorted(os.listdir(f"{D}/{a.slug}")) if n.endswith(".json")}; json.dump(dict(credit="NOAA, USGS 3DEP", tiles=A), open(f"{D}/{a.slug}.json", "w")); t = [v for q in A.values() for v in q["trees"]]
    print(len(A), "tiles,", sum(any(q["cover"]) for q in A.values()), "with scan;", len(t), "trees,", sum(v[4] == "palm" for v in t), "palms;", sum(len(q.get("low", ())) for q in A.values()), "square metres of low planting")
if __name__ == "__main__": main()
