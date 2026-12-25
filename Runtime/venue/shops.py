#!/usr/bin/env python3
"""Chooses house fronts for the hero shops of a place, from rt/worldgen's buildings.json and network.json and shops_rules.json.
    shops.py <slug>     -> cache/venue/shops/<slug>.json   (then pack/cut_tiles.gd opens the walls and installs the list beside world.json)
A front fits when it is long enough, stands 4 to `far` metres from the middle of a named street, faces it, and nothing stands between."""
import json, math, os, sys, zlib
import numpy as np
from scipy.spatial import cKDTree
from shapely.geometry import LineString, Polygon, box
from shapely.strtree import STRtree
from bpyless import OUT, ROOT


def main(slug):
    R = json.load(open(os.path.join(ROOT, "Runtime", "venue", "shops_rules.json"))); r = {**R["default"], **R.get(slug, {})}; K = r.get("kinds", {})
    cat = json.load(open(os.path.join(OUT, "build", "stores", "catalogue.json")))["shops"]; W = os.path.join(ROOT, "cache", "worldgen", slug)
    if not K: print(slug, "has no shops in the rules"); return
    B = json.load(open(W + "/buildings.json")); B = B["buildings"] if isinstance(B, dict) else B; N = json.load(open(W + "/network.json"))["links"]
    pts, who = [], []
    for l in N:
        if l["kind"] not in r["classes"] or l["name"] in r["leave"] or (r["streets"] and l["name"] not in r["streets"]): continue
        g = LineString([p[:2] for p in l["xyz"]])
        for s in np.arange(0, g.length, 2.0): q = g.interpolate(s); pts.append((q.x, q.y)); who.append(l["name"] or l["name"] or l["id"])
    tree = cKDTree(np.array(pts)); polys = [Polygon(b["footprint"]).buffer(0) for b in B]; near = STRtree(polys); cand = []
    for i, b in enumerate(B):
        if (r["styles"] and b["style"] not in r["styles"]) or b["storeys"] < 1 or polys[i].is_empty: continue
        f = np.array(Polygon(b["footprint"]).exterior.coords if Polygon(b["footprint"]).exterior.is_ccw else Polygon(b["footprint"]).exterior.coords[::-1])
        for p, q in zip(f[:-1], f[1:]):
            L = float(np.hypot(*(q - p)))
            if L < 4.6: continue
            t = (q - p) / L; n = np.array([t[1], -t[0]]); m = (p + q) / 2; d, k = tree.query(m)
            if not 4.0 < d < r["far"]: continue
            to = (np.array(pts[k]) - m) / d
            if to @ n < .93: continue
            if any(j != i and polys[j].distance(LineString([m + n * .3, m + n * (d - 2)])) < .01 for j in near.query(LineString([m, m + n * d]))): continue
            cand.append((zlib.crc32(f"{slug}|{b['id']}|{int(m[0])}".encode()), i, p, q, L, t, n, m, who[k], d))
    cand.sort(key=lambda c: c[0]); done = []; names = sorted(K); weight = {k: 0.0 for k in names}
    for _, i, p, q, L, t, n, m, street, d in cand:
        b = B[i]; room = polys[i]
        if any(np.hypot(*(o["m"] - m)) < r["spacing"] and o["n"] @ n > .5 for o in done): continue
        fit = [k for k in names if cat[k]["width"] + .3 <= L and cat[k]["top"] <= b["top"] - b["base"] - .2 and cat[k]["reach"] < d - 3.2 and not any(o["kind"] == k and np.hypot(*(o["m"] - m)) < r["same"] for o in done)]
        good = []
        for k in fit:                                         # the whole room has to lie in the house
            w, dp = cat[k]["width"], cat[k]["depth"]; c = Polygon([m - t * w / 2, m + t * w / 2, m + t * w / 2 - n * dp, m - t * w / 2 - n * dp])
            if c.difference(room).area < .04 * c.area: good.append(k)
        if not good: continue
        k = min(good, key=lambda k: (weight[k] / K[k], k)); weight[k] += 1
        done.append(dict(m=m, n=n, kind=k, at=[round(float(m[0]), 3), round(float(b["base"]), 3), round(float(-m[1]), 3)], yaw=round(math.atan2(float(n[0]), float(-n[1])), 5), street=street, house=b["id"], storey=b["ground_storey"]))
    out = dict(schema="p992.shops-placed/1", slug=slug, shops=[{k: v for k, v in o.items() if k not in "mn"} for o in done])
    os.makedirs(os.path.join(OUT, "shops"), exist_ok=True); json.dump(out, open(os.path.join(OUT, "shops", slug + ".json"), "w"))
    import collections
    print(slug, len(cand), "fronts fit,", len(done), "shops:", dict(collections.Counter(o["kind"] for o in done)), dict(collections.Counter(o["street"] for o in done)))


if __name__ == "__main__":
    for s in sys.argv[1:]: main(s)
