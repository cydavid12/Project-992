"""Scan trees against placed trees, per kilometre of the drive: python3 Runtime/nature/count.py miami [--reach 40] [--trees other.json] [--nature other/dir]
Left the trees of the laser scan within --reach metres of the path, right the trees and tree-high shrubs in cache/worlds/<slug>/nature, how many scan trees have one within 2.5 m, and the ground covered by crowns in both (hectares)."""
import argparse, json, os
import numpy as np, shapely
from scipy.spatial import cKDTree
from shapely.geometry import LineString
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); T = 256
def main():
    p = argparse.ArgumentParser(); p.add_argument("slug"); p.add_argument("--reach", type=float, default=40); p.add_argument("--trees"); p.add_argument("--nature"); a = p.parse_args()
    line = LineString([(v[0], -v[2]) for v in json.load(open(f"{ROOT}/Runtime/director/paths/{a.slug}.json"))["line"]]); I = json.load(open(f"{ROOT}/cache/nature/built/species.json")); N = a.nature or f"{ROOT}/cache/worlds/{a.slug}/nature"
    A = json.load(open(a.trees or f"{ROOT}/cache/nature/trees/{a.slug}.json"))["tiles"]; seen = lambda x, y: (q := A.get(f"{int(x // T)}_{int(-y // T)}")) and q["cover"][int((-y % T) // 16)] >> (15 - int((x % T) // 16)) & 1
    S = np.array([[t[0], t[1], t[3], t[4] == "palm"] for q in A.values() for t in q["trees"]], float); P = []; low = []
    for i, j, _ in json.load(open(f"{N}/index.json"))["tiles"]:
        for k, v in json.load(open(f"{N}/{i}_{j}.json"))["plants"].items():
            s, n = k.split("|"); q = np.array(v).reshape(-1, 7)
            for r in q:
                h, w = I[s]["var"][int(n)] if s in I and "var" in I[s] else (1, 1); w *= r[4] * (np.floor(r[5]) / 100 if r[5] >= 20 else 1); x, y = i * T + r[0], -(j * T + r[2])
                if s not in ("tree_pit", "root_heave"): (P if h * r[4] > 2.9 else low).append([x, y, w, s.startswith("palm")])
    P, low = np.array(P), np.array(low); at = lambda q: (shapely.distance(line, shapely.points(q[:, :2])) < a.reach, shapely.line_locate_point(line, shapely.points(q[:, :2])) // 1000); (fs, ks), (fp, kp), (fl, kl) = at(S), at(P), at(low); near = cKDTree(P[:, :2]).query(S[:, :2])[0] < 2.5; L = [0] * 8
    area = lambda q: shapely.union_all(shapely.buffer(shapely.points(q[:, :2]), q[:, 2] / 2)).area / 1e4 if len(q) else 0; print(" km  scanned  scan: trees (palms)  placed: trees (palms)  scan trees with one   crowns ha scan / placed  low plants")
    for k in range(int(line.length // 1000) + 1):
        s, p = S[fs & (ks == k)], P[fp & (kp == k)]; c = np.mean([bool(seen(*line.interpolate(k * 1000 + m).coords[0])) for m in range(0, 1000, 20) if k * 1000 + m < line.length]); r = [len(s), s[:, 3].sum(), len(p), p[:, 3].sum(), near[fs & (ks == k)].sum(), area(s), area(p), (fl & (kl == k)).sum()]; L = [x + y for x, y in zip(L, r)]
        print(f"{k:3d} {c * 100:6.0f} %  {r[0]:8.0f} ({r[1]:.0f})  {r[2]:12.0f} ({r[3]:.0f})  {r[4]:14.0f}  {r[5]:14.2f} / {r[6]:.2f} {r[7]:10.0f}")
    print(f"all            {L[0]:.0f} ({L[1]:.0f})  {L[2]:12.0f} ({L[3]:.0f})  {L[4]:14.0f}  {L[5]:14.2f} / {L[6]:.2f} {L[7]:10.0f}")
if __name__ == "__main__": main()
