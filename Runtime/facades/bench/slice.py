#!/usr/bin/env python3
"""A piece of the REAL city along the drive, built with the house rules of this checkout, without building the whole city.

    python3 Runtime/facades/bench/slice.py 18.0 18.5 [--old] [--from /path/to/cache/worldgen]      then slice.sh draws it
Needs the prepared district of a city build (state.pkl, props.pkl, textures; default: the main checkout's cache, only read). --old: houses as they are in that build, for the picture before.
Writes cache/slice/miami: tiles.json, tiles, cams.json (drive cameras every 100 m: "k18.2"; "r" and "l" look to the side). Houses without a measured height may draw other random numbers than in a full build.
"""
import argparse
import json
import math
import os
import pickle
import shutil
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
OUT = os.path.join(ROOT, "cache", os.environ.get("SLICE", "slice"))
os.environ["P992_WORLDGEN"] = OUT
sys.path[:0] = [os.path.join(ROOT, "Runtime", "worldgen"), os.path.join(ROOT, "Runtime", "streets")]
import numpy as np                                                         # noqa: E402
import wg_buildings as B                                                   # noqa: E402
import wg_common as C                                                      # noqa: E402
import wg_tiles as W                                                       # noqa: E402


def again(K, near):
    """Classifies the houses near the drive once more with the rules of this checkout."""
    n = 0
    for h in list(K.houses):
        if "#" in h.id or not near(h):
            continue
        n += 1
        for q in [h, *h.above]:
            q.r = C.rng(K.D["seed"], h.id, "house")
            for a in ("seed", "wyn", "dd", "km", "under"):
                q.__dict__.pop(a, None)
            if q.z_min:
                q.base -= q.z_min                                  # classify() lifts it once more
            all_, K.houses = K.houses, [h]                          # a volume asks for its house among the last ones built
            K.classify(q)
            K.houses = all_
            if q is not h:
                if not hasattr(h, "seed"):
                    h.seed = float(h.r.random())
                q.seed = h.seed
                for k in ("trim", "accent", "wall", "age"):
                    setattr(q, k, getattr(h, k))
                if q.style == h.style:
                    q.st, q.frame, q.glass = h.st, h.frame, h.glass
    return n


def main():
    p = argparse.ArgumentParser()
    p.add_argument("a", type=float)
    p.add_argument("b", type=float)
    p.add_argument("--old", action="store_true")
    p.add_argument("--all", action="store_true", help="everything, not only what the visibility list holds: for a stretch the list was not measured for")
    p.add_argument("--from", dest="src", default=os.path.join(os.path.dirname(ROOT), "..", "Project-992", "cache", "worldgen"))
    a = p.parse_args()
    t = time.time()
    src = os.path.realpath(a.src)
    for d in ("shared", "miami"):
        os.makedirs(os.path.join(OUT, d, "tex"), exist_ok=True)
        for f in os.listdir(os.path.join(src, d, "tex")):
            q = os.path.join(OUT, d, "tex", f)
            own = os.path.join(ROOT, "cache", "facades", "murals", f)
            if not os.path.lexists(q):
                os.symlink(own if f == "murals_a.png" and os.path.exists(own) and not a.old else os.path.join(src, d, "tex", f), q)
    if not os.path.exists(os.path.join(OUT, "shared", "tex", "shops_a.png")):      # the photographed shop rooms come late in a city build: plain shelves stand in for them
        sys.path.append(os.path.join(ROOT, "Runtime", "facades"))
        import wynwood_bench
        wynwood_bench.textures(os.path.join(ROOT, "cache", "wynbench", "shared", "tex"))
        os.symlink(os.path.join(ROOT, "cache", "wynbench", "shared", "tex", "shops_a.png"), os.path.join(OUT, "shared", "tex", "shops_a.png"))
    if not os.path.exists(os.path.join(OUT, "miami", "props.pkl")):
        shutil.copy(os.path.join(src, "miami", "props.pkl"), os.path.join(OUT, "miami", "props.pkl"))      # a copy: Props() writes this file anew when its rules changed
    _, G, K = pickle.load(open(os.path.join(src, "miami", "state.pkl"), "rb"))
    G.houses = K
    if not a.old and not hasattr(G.deck, 'lip'):
        G.deck._parapets()
    L = np.array([(q[0], -q[2]) for q in json.load(open(os.path.join(ROOT, "Runtime", "director", "paths", "miami.json")))["line"]])
    i0, i1 = int(a.a * 200), int(a.b * 200)
    way = L[i0:i1 + 1]
    if a.old:
        B.own("miami")
        B.OWN["miami"].tile = lambda *q: None
        B.OWN["miami"].facade = lambda *q: False
    else:
        wide = L[max(0, i0 - 200):i1 + 200]
        print("classified again:", again(K, lambda h: np.hypot(*(wide - h.c).T).min() < 220))
    import wg_props
    PR = wg_props.Props(G, K)
    if not a.old:
        B.own("miami").props(G, K, PR)
    W.G, W.K, W.PR, W.NEAR, W.SEEN = G, K, PR, C.path_tiles(G.D), None if a.all else W.load_seen("miami")
    import wg_rail
    if not a.old:
        W.RAIL = wg_rail.Rail("miami", G)
        W.RAIL.clear(PR)
    K.seen = W.SEEN[0] if W.SEEN else None
    line = C.path_line(G.D)
    T = W.T
    todo = {(math.floor(x / T), math.floor(-y / T)) for x, y in way}
    todo |= {(math.floor((x + dx) / T), math.floor(-(y + dy) / T)) for x, y in way for dx in (-70, 70) for dy in (-70, 70)}
    W.FINE = set(todo)
    for h in K.houses:
        e = (K.seen or {}).get(h.id, {})
        h.reach = max([v[3] for k, v in e.items() if k != "top"] + ([2500] if "top" in e else [0]))
        h.shade = bool(h.near and not e and (math.floor(h.c[0] / T), math.floor(-h.c[1] / T)) in todo and line.distance(h.poly) < 400)
    R = [r for r in map(W.tile, sorted(todo)) if r["lods"]]
    for r in R:
        print(r["x"], r["y"], r["houses"], [(l["level"], l["triangles"]) for l in r["lods"]])
    json.dump(dict(slug="miami", tile=T, origin=G.D["origin"], utc=-5, credits=[], network_md5="slice", tiles=R), open(C.out("miami", "tiles.json"), "w"))
    cam = {}
    for i in range(i0, i1, 20):
        o, q = L[i], L[min(i + 6, len(L) - 1)]
        d = (q - o) / np.hypot(*(q - o))
        z = float(G.H(o[None])[0])
        r = np.array([d[1], -d[0]])
        k = "k%.1f" % (i / 200)
        at = lambda e, v, f=54, up=.1: dict(eye=[*map(float, e), z + 2.3], at=[*map(float, e + v * 20), z + 2.3 + up], fov=f)
        cam[k], cam[k + "r"], cam[k + "l"] = at(o, d), at(o, d * .75 + r * .66, 60, 2.0), at(o, d * .75 - r * .66, 60, 2.0)
    json.dump(cam, open(os.path.join(OUT, "cams.json"), "w"))
    if not a.old and hasattr(B.own("miami"), "wynwood"):
        w = B.own("miami").wynwood()
        kits = {}
        for h in K.houses:
            y = getattr(h, "wyn", None)
            if y:
                kits["flats" if y["flat"] else y["kit"]] = kits.get("flats" if y["flat"] else y["kit"], 0) + 1
        print(kits, len(w.yards(K)), "yards", len(K.wyn_spans), "spans", len(w.plan(K)), "painted walls")
    print(round(time.time() - t), "s")


if __name__ == "__main__":
    main()
