#!/usr/bin/env python3
"""Bare walls beside the whole drive: python3 Runtime/facades/bench/bare.py [km0 km1] [--list 20] [--max 60] [--kept]     (about 3 minutes, 2 GB; reads the prepared district of a city build as slice.py does)
A wall is a run of sides that bend by less than 35 degrees (a curved front is one wall), 12 m or longer, within 90 m, and it has its share in the picture (seen_miami.json). Its height is cut into storeys.
Bare metres = stretches of 6 m or more of a storey without opening, shop or paint, averaged over the storeys; where openings and paint take less than a quarter of a storey's length, all the rest of it is bare.
On a wall over 8 m high an opening under 1 m wide does not count.
Houses that Runtime/facades replaces are built by their own kits and are not in the list. --max: ends with an error when a kilometre has more bare metres than this."""
import collections
import json
import os
import pickle
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import slice as SL                                                         # noqa: E402
import numpy as np                                                         # noqa: E402

B, C = SL.B, SL.C
OPEN = {"pane", "wyn_glass", "facade", "shopglass", "roller", "rail_glass", "sign", "awning", "shopart", "deck_inside", "grating"}


def runs(W, n):
    """Sides k of a house joined where the wall only bends. W: {k: Wall}."""
    if not W:
        return []
    bend = lambda k: k in W and (k + 1) % n in W and W[k].t @ W[(k + 1) % n].t > .82 and W[k].hide <= 1.5 and W[(k + 1) % n].hide <= 1.5
    heads = [k for k in W if not bend((k - 1) % n)] or [min(W)]
    out = []
    for k in heads:
        r = [k]
        while bend(r[-1]) and (r[-1] + 1) % n != k:
            r.append((r[-1] + 1) % n)
        out.append(r)
    return out


def bare(city, h, sees=lambda k: True):
    """[(sides, length, height, bare metres)] of the long walls of a house, measured on what is really built at level 0."""
    W = {w.k: w for w in city.walls(h) if w.L > .05}
    R = [r for r in runs(W, len(h.poly.exterior.coords) - 1) if sum(W[k].L for k in r) >= 12 and W[r[0]].hide <= 1.5 and any(sees(k) for k in r)]
    if not R:
        return []
    H = h.roof_z - h.base
    if H < 2.2:
        return []
    q = []
    m = city.build(h, 0)
    for k, l in m.parts.items():
        for v, f, n, uv, uv2, col, c0 in l:
            if k in OPEN:
                q.append(v[f])
            elif k == "wyn_bits":                                          # steel doors
                t = v[f]
                q.append(t[(np.ptp(t[:, :, 2], axis=1) > 1.9) & (np.ptp(t[:, :, :2], axis=1).max(1) > .55)])
            elif k == "dd_skin":                                           # screens of the Design District: all but bare stone (0) and plain metal or plaster (5), and what is left clear of openings by both
                q.append(v[f[~np.isin(np.floor(c0[f[:, 0], 0] + .0005), (0, 5))]])
            elif k == "mural":
                q.append(v[f[c0[f[:, 0], 3] > -7]])
    T = np.concatenate(q) if q else np.zeros((0, 3, 3))
    c = T.mean(1)
    out = []
    for r in R:
        n = max(1, int(round(H / 3.6)))
        L = sum(W[k].L for k in r)
        cover = [[] for _ in range(n)]
        s = 0.0
        for k in r:
            w = W[k]
            d, u = (c[:, :2] - w.a) @ w.n, (c[:, :2] - w.a) @ w.t
            i = (d > -2.2) & (d < 2.3) & (u > -.1) & (u < w.L + .1)
            U, V = (T[i][:, :, :2] - w.a) @ w.t, T[i][:, :, 2] - h.base
            for a, b, y0, y1 in zip(U.min(1), U.max(1), V.min(1), V.max(1)):
                if b - a < (1.0 if H > 8 else .55) and w.L > 1.2:
                    continue
                for j in range(max(0, int((y0 + .3) / H * n)), min(n, int((y1 - .3) / H * n) + 1)):
                    cover[j].append((s + a, s + b))
            s += w.L
        x = 0.0
        for e in cover:
            at = gaps = shut = 0.0
            for a, b in sorted(e) + [(L, L)]:
                gaps += a - at if a - at >= 6 else 0
                shut += max(a - at, 0)
                at = max(at, b)
            x += shut if shut > .75 * L else gaps
        out.append((r, L, H, x / n))
    return out


class Flat:
    """What the houses ask of the ground, without the ground: heights only move tables and posts here."""

    def __init__(self, g):
        self.D, self.urban, self.paved, self.car, self.seed = g.D, g.urban, g.paved, g.car, g.seed

    def H(self, p):
        return np.full(np.shape(p)[:-1], 2.0)

    def kerb_h(self, p):
        return np.full(np.shape(p)[:-1], .15)


def houses_of(src, way, name):
    """The city's houses within 260 m of the way, kept beside the measure: the whole prepared district takes 1.2 GB, this a tenth."""
    from scipy.spatial import cKDTree
    from shapely.strtree import STRtree
    f = os.path.join(SL.ROOT, "cache", "bare_%s.pkl" % name)
    if os.path.exists(f) and os.path.getmtime(f) > os.path.getmtime(src):
        return pickle.load(open(f, "rb"))
    _, G, K = pickle.load(open(src, "rb"))
    P = [np.asarray(h.poly.exterior.coords)[:, :2] for h in K.houses]
    d = np.minimum.reduceat(cKDTree(way).query(np.concatenate(P))[0], np.cumsum([0] + [len(p) for p in P[:-1]]))
    K.houses = [h for h, x in zip(K.houses, d) if x < 260]
    K.tree = STRtree([h.poly for h in K.houses])
    K.g, K.roofs = Flat(G), {}
    os.makedirs(os.path.dirname(f), exist_ok=True)
    pickle.dump(K, open(f + ".part", "wb"))
    os.replace(f + ".part", f)
    return pickle.load(open(f, "rb"))


def main():
    a = sys.argv[1:]
    opt = {k: float(a[a.index(k) + 1]) for k in ("--list", "--max") if k in a}
    num = [float(x) for i, x in enumerate(a) if x[0].isdigit() and (not i or not a[i - 1].startswith("--"))]
    k0, k1 = num[:2] if len(num) > 1 else (0, 30)
    src = os.environ.get("P992_STATE", os.path.realpath(os.path.join(SL.ROOT, "..", "..", "Project-992", "cache", "worldgen", "miami", "state.pkl")))
    L = np.array([(q[0], -q[2]) for q in json.load(open(os.path.join(SL.ROOT, "Runtime", "director", "paths", "miami.json")))["line"]])
    way = L[int(k0 * 200):int(k1 * 200) + 1]
    from scipy.spatial import cKDTree
    K = houses_of(src, way, "%g_%g" % (k0, k1))
    tree = cKDTree(way)
    skip = json.load(open(os.path.join(SL.ROOT, "Runtime", "facades", "replace_miami.json")))
    skip, keep = set(skip["skip"]), set(skip.get("keep", []))
    P = [np.asarray(h.poly.exterior.coords)[:, :2] for h in K.houses]
    D = tree.query(np.concatenate(P))[0]
    edge = dict(zip(map(id, K.houses), map(float, np.minimum.reduceat(D, np.cumsum([0] + [len(p) for p in P[:-1]])))))
    if "--kept" not in a:                                                  # --kept: the houses as the prepared district has them
        print("classified again:", SL.again(K, lambda h: edge[id(h)] < 160), flush=True)
    K.seen = SL.W.load_seen("miami")[0]
    seen = K.seen
    if k1 > 14 and k0 < 21:
        B.own("miami").wynwood().plan(K)
    K.seen = None                                                          # every side with its real openings
    rows, km, wall = [], collections.Counter(), collections.Counter()
    for h in sorted(K.houses, key=lambda h: edge[id(h)]):
        if h.id not in seen or edge[id(h)] > 90 or not any(e_[0] >= 10 for k, e_ in seen[h.id].items() if k.isdigit()) or h.id not in keep and (h.id in skip or h.id.split("#")[0] in skip) or h.style == "canopy":
            continue
        e = seen[h.id]
        for r, l, H, x in bare(K, h, lambda k: str(k) in e and e[str(k)][0] >= 10):
            w = {q.k: q for q in K.walls(h)}[r[len(r) // 2]]
            i = int(tree.query(w.a + w.t * w.L / 2)[1]) + int(k0 * 200)
            j = i // 200
            wall[j] += l
            print("  %.2f %s %.0f m: %.0f bare" % (i / 200, h.id[:8], l, x), flush=True) if "--say" in a else None
            km[j] += x
            if x > 0:
                rows.append((x * min(1, max(e[str(k)][0] for k in r if str(k) in e) / 1000), x, l, H, i / 200, h.id[:13] + h.id[36:], h.style, h.st.get("bay"), max(e[str(k)][0] for k in r if str(k) in e)))
    for j in range(int(k0), int(np.ceil(k1))):
        print("km %2d  long walls %5.0f m   bare %5.0f m" % (j, wall[j], km[j]))
    print("whole: %.0f of %.0f m" % (sum(km.values()), sum(wall.values())))
    rows.sort(reverse=True)
    for q in rows[:int(opt.get("--list", 0))]:
        print("bare %5.1f of %5.1f m, %4.1f high, km %6.2f  %s %s %s share %d" % q[1:])
    json.dump(rows, open(os.path.join(SL.ROOT, "cache", "bare.json"), "w"))
    bad = [j for j in km if km[j] > opt.get("--max", 1e9)]
    if bad:
        print("FAILED: too much bare wall in km", sorted(bad))
    sys.exit(bool(bad))


if __name__ == "__main__":
    sys.modules["bare"] = sys.modules["__main__"]; Flat.__module__ = "bare"      # so that others can read the kept houses
    main()
