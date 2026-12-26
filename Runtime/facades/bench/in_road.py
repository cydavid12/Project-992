#!/usr/bin/env python3
"""Which part of which house stands in a driven road, when build.py stops with STANDS IN THE ROAD:  python3 Runtime/facades/bench/in_road.py <id prefix> ... | --all [--deep 0.9]
Builds the houses (every house of a tile's group for itself) in memory and prints depth, material, place, size and height of the deepest part. --all: every tower and row house, about 3 minutes. Needs cache/worldgen/miami."""
import collections, json, os, sys, tempfile
import numpy as np, shapely
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.dirname(HERE)]
import build, bare_fronts as BF
from fx.mesh import write_glb
from fx.street import Signs
from places import tower as T


def main():
    a = sys.argv[1:]; deep = float(a[a.index("--deep") + 1]) if "--deep" in a else 0.9; R = BF.ROOT; src = R + "/cache/worldgen/miami"; B = {b["id"]: b for b in json.load(open(src + "/buildings.json"))["buildings"]}; links = json.load(open(src + "/network.json"))["links"]
    build.lay_roads(links); r = build.Roads("miami"); S, _ = BF.specs(B, links); sg = Signs(R); bad = n = 0; tmp = tempfile.mktemp(".glb")
    for pre, sp in S.items():
        if "site" not in sp: continue
        for q in sp.get("members", [sp]):
            b = q.get("b") or B[pre]; i = b["id"]
            if "--all" not in a and not any(i.startswith(x) or pre.startswith(x) for x in a): continue
            s = q.get("site", T.Site)(b, None, q, sg); q["make"](s, q); write_glb(tmp, s.m.collect(0, False)); d = r.depth(tmp, s); n += 1
            if d <= deep: continue
            bad += 1; fp = shapely.Polygon(b["footprint"]).buffer(0); print("%s %s %.1f m, tile %s, outline in the road: %.0f of %.0f m2" % (i, "known %s" % q["num"] if "num" in q else q.get("family", ""), d, b["tile"], fp.intersection(r.car).area, fp.area)); out = {}
            for p in s.m.parts:
                if p[1][0] >= 1: continue
                V = np.asarray(p[2], float); w = (V + s.origin)[np.asarray(p[7], int)]; m = w.mean(1); y = w[..., 1] - r.G.H(np.c_[m[:, 0], -m[:, 2]])[:, None]; w = w[(y.min(1) < 3.5) & (y.max(1) > .4)]
                if not len(w): continue
                X = np.concatenate([(w[:, i0] * (1 - u) + w[:, i1] * u)[:, [0, 2]] * [1, -1] for i0, i1 in ((0, 1), (1, 2), (2, 0)) for u in (0, .25, .5, .75)]); X = X[shapely.contains_xy(r.car, X)]
                if not len(X): continue
                e = shapely.distance(r.edge, shapely.points(X)); j = int(np.argmax(e))
                if e[j] > out.get(p[0], [0])[0]: out[p[0]] = [round(float(e[j]), 1), X[j].round(1).tolist(), "size", np.ptp(V, 0).round(1).tolist(), "height", V[:, 1].min().round(1), V[:, 1].max().round(1)]
            for k, v in out.items(): print("    ", k, *v)
    print("%d houses, %d stand more than %.1f m in a road" % (n, bad, deep)); os.path.exists(tmp) and os.remove(tmp); sys.exit(bool(bad))


if __name__ == "__main__": main()
