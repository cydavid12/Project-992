"""Lines for trains, boats, aircraft and birds: cache/director/<place>.ambient.json (loaded with the road graph).  python3 ambient.py miami new-york"""
import heapq, json, math, os, sys
import numpy as np
from osm_prep import OUT, PLACES, proj
from build_graph import clen, resample, smooth
# runway thresholds and landing course, from the airports' published positions (rounded); height of a 3 degree approach
AIR = {"miami": [("MIA 27", 25.8011, -80.2744, 272), ("MIA 26R", 25.8023, -80.2741, 272)], "new-york": [("LGA 22", 40.7829, -73.8713, 224), ("LGA 04", 40.7692, -73.8841, 44)], "tokyo": [("HND 16L", 35.5614, 139.7683, 157), ("HND 16R", 35.5616, 139.7461, 157)],
       "dubai": [("DXB 12L", 25.2672, 55.3400, 121), ("DXB 30R", 25.2446, 55.3818, 301)]}


def rails(slug, src):
    """Joins track pieces that meet end to end into long lines."""
    L = [(np.array(r["xy"]), r["kind"], r.get("name") or "", r["bridge"]) for r in src if len(r["xy"]) > 1]; key = lambda p: (round(p[0]), round(p[1])); ends = {}
    for i, (q, k, n, b) in enumerate(L):
        for z in (0, -1): ends.setdefault((key(q[z]), k), []).append((i, z))
    used, out = set(), []
    for i in sorted(range(len(L)), key=lambda i: -clen(L[i][0])[-1]):
        if i in used: continue
        used.add(i); q = L[i][0]; hi = [L[i][3]] * len(q)
        for side in (1, 0):
            while True:
                p, d = (q[-1], q[-1] - q[-2]) if side else (q[0], q[0] - q[1]); best = None
                for j, z in ends.get((key(p), L[i][1]), []):
                    if j in used: continue
                    w = L[j][0] if z == 0 else L[j][0][::-1]; e = w[1] - w[0]; c = d @ e / max(np.hypot(*d) * np.hypot(*e), 1e-9)
                    if c > 0.85 and (best is None or c > best[0]): best = (c, j, w)
                if not best: break
                used.add(best[1]); w = best[2]; h = [L[best[1]][3]] * (len(w) - 1); q, hi = (np.r_[q, w[1:]], hi + h) if side else (np.r_[w[::-1][:-1], q], h + hi)
        if clen(q)[-1] > 600: out.append(dict(kind=L[i][1], name=L[i][2], xy=smooth(q, 12.0, 15.0).round(1).tolist(), raised=round(float(np.mean(hi)), 2)))
    return out[:40]


def boats(slug, src, n=10):
    """Courses over open water, at least 45 m from any shore, found on a 25 m grid."""
    from scipy.ndimage import distance_transform_edt, label
    from shapely.geometry import LineString, Polygon, box, Point
    from shapely.ops import polygonize, unary_union
    from pyproj import Transformer
    T = Transformer.from_crs(4326, proj(slug), always_xy=True); A = np.stack(T.transform(*np.array(PLACES[slug]["poly"], float).T), -1); x0, y0 = A.min(0) - 300; x1, y1 = A.max(0) + 300; st = 25.0
    nx, ny = int((x1 - x0) / st), int((y1 - y0) / st); wet = np.zeros((ny, nx), bool)
    from shapely import contains_xy
    X, Y = np.meshgrid(x0 + st * (np.arange(nx) + .5), y0 + st * (np.arange(ny) + .5))
    if src["coast"]:                                          # land lies left of a coastline
        C = [LineString(c) for c in src["coast"] if len(c) > 1]; from scipy.spatial import cKDTree
        P = np.concatenate([resample(np.array(c), 10.0)[:-1] for c in src["coast"]]); H = np.concatenate([np.diff(resample(np.array(c), 10.0), axis=0) for c in src["coast"]])
        d, k = cKDTree(P).query(np.stack([X.ravel(), Y.ravel()], -1)); v = np.stack([X.ravel(), Y.ravel()], -1) - P[k]; wet = ((H[k, 0] * v[:, 1] - H[k, 1] * v[:, 0]) < 0).reshape(ny, nx)
    for w in src["water"]:
        if len(w) > 3 and np.allclose(w[0], w[-1]):
            g = Polygon(w)
            if g.is_valid and g.area > 60000: wet |= contains_xy(g, X, Y)
    D = distance_transform_edt(np.pad(wet, 1))[1:-1, 1:-1] * st; ok = D > 45; lab, m = label(ok)
    if not m: return []
    big = np.argmax(np.bincount(lab.ravel())[1:]) + 1; cells = np.argwhere(lab == big); rng = np.random.default_rng(5); out = []
    if len(cells) < 60: return []
    for t in range(n * 4):
        if len(out) >= n: break
        a, b = cells[rng.integers(len(cells))], cells[rng.integers(len(cells))]
        if np.hypot(*(a - b)) * st < min(1500, 0.35 * st * math.hypot(nx, ny)): continue
        a, b = tuple(a), tuple(b); G = {a: 0.0}; prev = {}; Q = [(0.0, a)]; seen = set()
        while Q:
            _, p = heapq.heappop(Q)
            if p == b: break
            if p in seen: continue
            seen.add(p)
            for dy, dx in ((0, 1), (1, 0), (0, -1), (-1, 0), (1, 1), (1, -1), (-1, 1), (-1, -1)):
                q = (p[0] + dy, p[1] + dx)
                if 0 <= q[0] < ny and 0 <= q[1] < nx and ok[q]:
                    c = G[p] + math.hypot(dx, dy) * (1 + 120 / D[q])
                    if c < G.get(q, 1e18): G[q] = c; prev[q] = p; heapq.heappush(Q, (c + math.hypot(q[0] - b[0], q[1] - b[1]), q))
        if b not in prev: continue
        r = [b]
        while r[-1] != a: r.append(prev[r[-1]])
        q = np.array([(x0 + st * (c + .5), y0 + st * (i + .5)) for i, c in r[::-1]]); q = smooth(q, 20.0, 60.0)
        out.append(dict(xy=q.round(1).tolist(), clear=round(float(min(D[min(max(int((y - y0) / st), 0), ny - 1), min(max(int((x - x0) / st), 0), nx - 1)] for x, y in q)), 0)))
    return out


def run(slug):
    from pyproj import Transformer
    s = json.load(open(f"{OUT}/{slug}/ambient_src.json")); T = Transformer.from_crs(4326, proj(slug), always_xy=True); air = []
    for n, la, lo, h in AIR.get(slug, []):
        x, y = T.transform(lo, la); a = math.radians(h); d = np.array([math.sin(a), math.cos(a)]); air.append(dict(name=n, x=round(x), y=round(y), dir=d.round(5).tolist()))
    r = dict(schema="p992.ambient/1", place=slug, axes="xy: x east, y north, metres", rails=rails(slug, s["rails"]), boats=boats(slug, s), approaches=air); json.dump(r, open(f"{OUT}/{slug}.ambient.json", "w"), separators=(",", ":"))
    print(slug, "rail lines", len(r["rails"]), round(sum(clen(np.array(q["xy"]))[-1] for q in r["rails"]) / 1000, 1), "km; boat courses", len(r["boats"]), "min clearance", min([b["clear"] for b in r["boats"]] or [0]), "m; approaches", len(air), {q["name"] for q in r["rails"]})


if __name__ == "__main__":
    for p in sys.argv[1:]: run(p)
