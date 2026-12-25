"""Every 250 m of the driven path, from the files in the repository alone (no built city needed): python3 Runtime/worldgen/route_audit.py miami [--check] [--step=250]
Prints a table: laser trees within 30 m left and right (palm + broad), share of the stretch inside the tree scan, seen houses first met here within 60 m, those without a measured roof, the largest wall (share of the picture, distance) and flags:
  invented   no tree scan: place.py plants by rule        no trees   scan there, but nothing within 30 m on that side
  slab       one wall fills 25 % of the picture or more   height?    a near house stands in the map, the scan has no roof there (new, demolished or unreadable)
--check: exit 1 when the data holds a trunk in the lane, a tree twice or a shopping street listed twice."""
import gzip, json, os, sys
import numpy as np
from scipy.spatial import cKDTree
HERE = os.path.dirname(os.path.abspath(__file__)); RT = os.path.dirname(HERE); T = 256
LANE, TWICE = 2.6, 1.0          # free half width of the path (wg_clear.py) and the least distance of two trunks, metres
def load(slug):
    J = lambda *p: json.load(open(os.path.join(RT, *p), encoding="utf-8")); Z = lambda *p: json.loads(gzip.open(os.path.join(RT, *p)).read())
    return J("director", "paths", slug + ".json"), Z("worldgen", "districts", f"trees_{slug}.json.gz")["tiles"], J("worldgen", f"seen_{slug}.json")["houses"], Z("data", "lidar", f"roofs_{slug}.json.gz")["houses"], J("worldgen", "districts", slug + ".json")
def to_path(P, q, k):
    """Distance of points q from the line P near its nodes k."""
    out = np.full(len(q), 1e9)
    for o in (-1, 0):
        i = (k + o).clip(0, len(P) - 2); a, e = P[i], P[i + 1] - P[i]; f = (((q - a) * e).sum(1) / np.maximum((e * e).sum(1), 1e-9)).clip(0, 1); out = np.minimum(out, np.hypot(*(a + e * f[:, None] - q).T))
    return out
def trees(tiles, P):
    A = np.array([[t[0], t[1], t[2], t[3], t[4] == "palm"] for v in tiles.values() for t in v["trees"]], float); k = cKDTree(P).query(A[:, :2])[1]; i = k.clip(1, len(P) - 2)
    g = P[i + 1] - P[i - 1]; v = A[:, :2] - P[i]; return A, k, to_path(P, A[:, :2], k), g[:, 0] * v[:, 1] - g[:, 1] * v[:, 0] > 0
def scanned(tiles, p):
    x, y = p[0], -p[1]; t = tiles.get(f"{int(x // T)}_{int(y // T)}"); return bool(t) and bool(t["cover"][int(y % T // 16)] >> (15 - int(x % T // 16)) & 1)
def faults(tiles, P):
    """Trunks in the lane and trees standing twice."""
    A, k, d, _ = trees(tiles, P); return [A[n, :2].tolist() for n in np.nonzero(d < LANE)[0]], [A[u, :2].tolist() for u, v in cKDTree(A[:, :2]).query_pairs(TWICE)]
def rows(slug, step=250):
    p, tiles, seen, roofs, _ = load(slug); L = np.array(p["line"], float); P = np.c_[L[:, 0], -L[:, 2]]; s = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]; A, k, d, left = trees(tiles, P); at = s[k]; cov = np.array([scanned(tiles, q) for q in P])
    H = []
    for id, v in seen.items():
        r = [q for n, q in v.items() if n != "top"]
        if r: b = max(r, key=lambda q: q[0]); H.append((min(q[4] for q in r) * 1000, max(q[5] for q in r) * 1000, min(q[2] for q in r), b[0] / 1000, b[2], b[4] * 1000, "roof" in roofs.get(id.split("#")[0], {}), id))
    for a in range(0, int(s[-1]) + 1, step):
        b = a + step; c = (s >= a) & (s < b); near = (at >= a) & (at < b) & (d < 30); t = [(int((near & (left == q) & (A[:, 4] == 1)).sum()), int((near & (left == q) & (A[:, 4] == 0)).sum())) for q in (True, False)]
        h = [q for q in H if q[2] < 60 and a <= q[0] < b]; w = max((q for q in H if a <= q[5] < b), key=lambda q: q[3], default=None); share = float(cov[c].mean()); no = [q for q in h if not q[6]]; f = []
        if share < .5: f.append("invented")
        else: f += ["no trees " + n for n, q in zip(("left", "right"), t) if not sum(q)]
        if w and w[3] >= 25: f.append("slab")
        if no: f.append("height? " + " ".join(q[7][:8] for q in no))
        yield a / 1000, next(q["street"] for q in reversed(p["streets"]) if q["from_m"] <= max(a, p["streets"][0]["from_m"])), t, share, len(h), len(no), w, f
def main():
    slug = sys.argv[1]; step = next((int(a[7:]) for a in sys.argv if a.startswith("--step=")), 250)
    if "--check" in sys.argv:
        p, tiles, _, _, D = load(slug); L = np.array(p["line"], float); lane, twice = faults(tiles, np.c_[L[:, 0], -L[:, 2]]); shops = [n for n in D["commercial_streets"] if n == n.strip() and n]; odd = [n for n in D["commercial_streets"] if n not in shops or shops.count(n) > 1]
        print(f"trunks in the lane {len(lane)}, trees twice {len(twice)}, shopping streets named twice {len(odd)}", lane[:5], twice[:5], odd); sys.exit(bool(lane or twice or odd))
    print("| km | street | trees left | trees right | scan | houses | no roof | largest wall | flags |\n|---|---|---|---|---|---|---|---|---|")
    for km, st, t, c, h, n, w, f in rows(slug, step): print(f"| {km:.2f} | {st} | {t[0][0]}+{t[0][1]} | {t[1][0]}+{t[1][1]} | {c:.0%} | {h} | {n} | " + (f"{w[3]:.0f} % at {w[4]:.0f} m" if w else "none") + f" | {', '.join(f)} |")
if __name__ == "__main__": main()
