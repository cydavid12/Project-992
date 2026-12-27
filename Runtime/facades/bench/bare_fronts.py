#!/usr/bin/env python3
"""bare.py for the houses that Runtime/facades builds (hotels, Collins, downtown towers): python3 Runtime/facades/bench/bare_fronts.py km0 km1 [--list 20] [--max 60] [--tris] [--noflank]
Needs only cache/worldgen/miami/{buildings,network}.json of a city build (a link will do). The houses are really built by their kits; the same rule as bare.py is laid on every wall of 12 m and longer that the drive sees from
nearer than 90 m: openings are windows, doors, shops, louvres, pierced blocks, painted walls. Upper volumes count as walls of their own.
Bare metres = stretches of 6 m or more of a storey (3.6 m, one metre of parapet taken off) without an opening; a storey with less than a quarter of openings counts whole. --tris: triangles of the houses, levels 0 to 3 and near parts."""
import collections, json, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); F = os.path.dirname(HERE); ROOT = os.path.dirname(os.path.dirname(F)); sys.path[:0] = [F, HERE]
import build                                                               # noqa: E402
from fx.street import Signs                                                # noqa: E402
from places import miami, tower as T                                       # noqa: E402

OPEN = {"window", "vitrine", "mural", "deck_inside"}


def uncovered(cover, L):
    """Mean over the storeys of the metres without opening. cover: for each storey a list of (from, to)."""
    x = 0.0
    for e in cover:
        at = gaps = shut = 0.0
        for a, b in sorted(e) + [(L, L)]:
            gaps += a - at if a - at >= 6 else 0; shut += max(a - at, 0); at = max(at, b)
        x += shut if shut > .75 * L else gaps
    return x / len(cover)


def openings(m, org, yaw):
    """Every opening of level 0 as quads (n, 4, 3): x east, y north, height."""
    out = []; c, s = np.cos(yaw), np.sin(yaw)
    for q in m.parts:
        mat, (lo, hi), V, N, UV, U2, C, I = q[0], q[1], *(np.asarray(v, float) for v in q[2:7]), np.asarray(q[7], int)
        if lo >= 1: continue
        if mat in OPEN or mat == "rail" and abs(C[0][3] - .8) < .05 or mat == "solid_matt" and C[0][:3].max() < .05 or mat == "tower_solid" and abs(C[0][3] - .875) < .02 and abs(N[0][1]) < .3 and np.ptp(V[:, 1]) > .5: P = V[I][:, [0, 1, 2, 0]]
        elif mat == "metal" and np.ptp(V[:, 1]) > 1.9 and len(I) == 2: P = V[I][:, [0, 1, 2, 0]]      # steel doors
        elif mat == "tower_face":
            P = []; C = np.broadcast_to(C, (len(V), 4))
            for j0 in range(0, len(V), 4):      # four corners a sheet; the triangles of a wall that bends come first halves first, so their order says nothing
                k = [j0, j0 + 1, j0 + 2, j0 + 3]; r = T.ROWS[int(np.floor(U2[k[0], 0] + 256 * round(C[k[0], 3] * 255)))]; a, b, lo_, hi_ = r[4:8]
                if b - a < .05 or hi_ - lo_ < .1 or r[-1] % 2 == 1.0: continue
                u0, u1 = UV[k[0], 0], UV[k[1], 0]; A, B, D = V[k[0]], V[k[1]], V[k[3]]
                if abs(u1 - u0) < 1e-4: continue
                for j in range(int(np.floor(min(u0, u1))), int(np.ceil(max(u0, u1)))):
                    t = np.clip((np.array([j + a, j + b]) - u0) / (u1 - u0), 0, 1)
                    if abs(t[1] - t[0]) * np.hypot(*(B - A)[[0, 2]]) > .3: P.append([A + (B - A) * t[0], A + (B - A) * t[1], D + (B - A) * t[1], D + (B - A) * t[0]])
            P = np.array(P).reshape(-1, 4, 3)
        else: continue
        if len(P): out.append(P)
    P = np.concatenate(out) if out else np.zeros((0, 4, 3)); return np.stack([org[0] + P[..., 0] * c + P[..., 2] * s, -org[2] + P[..., 0] * s - P[..., 2] * c, org[1] + P[..., 1]], -1)


def measure(vols, Q, seen, way):
    """[(sides, length, height, bare metres, index of the way, nearest metres, share)]"""
    out = []
    for b in vols:
        fp = np.asarray(b["footprint"], float)[:, :2]; fp = fp[:-1] if np.allclose(fp[0], fp[-1]) else fp; e = seen.get(b["id"], {}); H = b["top"] - b["base"]
        if H < 2.2: continue
        for c in T.chains(np.stack([fp[:, 0], -fp[:, 1]], 1)):
            sh = [e[str(k)] for k in c.ids if str(k) in e]
            if c.L < 12 or not sh or max(s[0] for s in sh) < 10: continue
            P = np.stack([c.p[:, 0], -c.p[:, 1]], 1); mid = np.array([np.interp(c.L * t, c.s, P[:, i]) for t in (0, .5, 1) for i in (0, 1)]).reshape(3, 2); d = np.linalg.norm(way[None] - mid[:, None], axis=2); i = int(np.argmin(d.min(0))); near = float(d.min())
            if near > 90: continue
            n = max(1, int(round((H - 1.0) / 3.6))); cover = [[] for _ in range(n)]
            for k in range(len(c.l)):
                a = P[k]; t = (P[k + 1] - a) / c.l[k]; nn = np.array([t[1], -t[0]]); d_ = (Q[:, :, :2] - a) @ nn; U = (Q[:, :, :2] - a) @ t; q = (abs(d_.mean(1)) < 2.4) & (np.ptp(d_, axis=1) < 1.0) & (U.max(1) > 0) & (U.min(1) < c.l[k]); V = Q[q][:, :, 2] - b["base"]
                for u0, u1, y0, y1 in zip(U[q].min(1), U[q].max(1), V.min(1), V.max(1)):
                    if u1 - u0 < (.9 if H > 8 else .55): continue
                    for j in range(max(0, int((y0 + .3) / H * n)), min(n, int((y1 - .3) / H * n) + 1)): cover[j].append((c.s[k] + max(u0, 0), c.s[k] + min(u1, c.l[k])))
            out.append((c.ids, c.L, H, uncovered(cover, c.L), i, near, max(s[0] for s in sh)))
    return out


def rectangle(b, site, seen):
    """A hotel kit draws a rectangle. On a crooked lot its sides stand off the house's outline and no window was found on them: the rectangle itself is measured, each side with the visibility of the outline's sides that face its way."""
    from fx.ground import world
    d = -(site.D - site.set_back); R = world(site, np.array([0, site.W, site.W, 0.]), np.array([0, 0, d, d])); fp = np.asarray(b["footprint"], float)[:, :2]; fp = fp[:-1] if np.allclose(fp[0], fp[-1]) else fp
    nor = lambda P: (lambda t: np.stack([t[:, 1], -t[:, 0]], 1) / np.maximum(np.hypot(*t.T), 1e-9)[:, None] * np.sign(np.sum(P[:, 0] * np.roll(P[:, 1], -1) - P[:, 1] * np.roll(P[:, 0], -1))))(np.roll(P, -1, 0) - P)
    if np.sum(R[:, 0] * np.roll(R[:, 1], -1) - R[:, 1] * np.roll(R[:, 0], -1)) * np.sum(fp[:, 0] * np.roll(fp[:, 1], -1) - fp[:, 1] * np.roll(fp[:, 0], -1)) < 0: R = R[::-1]
    N, M = nor(R), nor(fp); e = seen.get(b["id"], {}); out = {}
    for i in range(4):
        q = [e[str(k)] for k in range(len(fp)) if str(k) in e and N[i] @ M[k] > .8]
        if q: out[str(i)] = max(q, key=lambda v: v[0])
    return {**b, "footprint": R.tolist()}, {b["id"]: out}


def specs(B, links):
    st = {}
    def street_of(name):
        if name not in st: st[name] = np.array(sorted({(round(p[0], 1), round(p[1], 1)) for l in links if l["name"] == name for p in l["xyz"]}, key=lambda p: p[1]))
        return st[name]
    s = dict(miami.BUILDINGS); s.update(miami.auto(B, street_of, set(s) | set(miami.REMOVE))); return s, street_of


def main():
    a = sys.argv[1:]; opt = {k: float(a[a.index(k) + 1]) for k in ("--list", "--max") if k in a}; k0, k1 = float(a[0]), float(a[1]); src = os.path.join(ROOT, "cache/worldgen/miami")
    B = {b["id"]: b for b in json.load(open(src + "/buildings.json"))["buildings"]}; seen = json.load(open(os.path.join(ROOT, "Runtime/worldgen/seen_miami.json")))["houses"]; L = np.array([(q[0], -q[2]) for q in json.load(open(os.path.join(ROOT, "Runtime/director/paths/miami.json")))["line"]]); way = L[int(k0 * 200):int(k1 * 200) + 1]
    S, street_of = specs(B, json.load(open(src + "/network.json"))["links"]); parts = collections.defaultdict(list); sg = Signs(ROOT); rows = []; km, wall = collections.Counter(), collections.Counter(); tris = np.zeros(5, int); fam = collections.Counter(); n = 0
    for b in B.values():
        if "#" in b["id"]: parts[b["id"].split("#")[0]].append(b)
    import shapely
    H = [b for b in B.values() if "#" not in b["id"]]; build.HOUSES[:] = [shapely.STRtree([shapely.Polygon(b["footprint"]) for b in H]), [b["id"] for b in H]]
    from scipy.spatial import cKDTree
    tree = cKDTree(way)
    for pre, sp in S.items():
        if "num" in sp: continue      # known towers have a plan of their own (places/known_near.py) and glass from foot to top: not measured
        for q in sp.get("members", [sp]):
            i = q["b"]["id"] if "b" in q else next(i for i in B if i.startswith(pre)); b = B[i]
            if tree.query(np.asarray(b["footprint"])[:, :2])[0].min() > 100: continue
            site = T.Site(b, None, q, sg) if "b" in q else build.Site(b, street_of(q.get("street", miami.STREET)), q, sg)
            if "b" not in q and "--noflank" not in a: site.free = build.free_sides(site)      # sides that stand free get doors, windows and a fire stair (fx/flank.py)
            q["make"](site, q); n += 1
            if "--tris" in a: g = [site.m.collect(0, False)] + build.levels(site, q)[1:] + [site.m.collect(0, True)]; tris += [sum(len(v[5]) for v in x.values()) for x in g]
            vols = [b] + (q["parts"] if "b" in q else q["upper"] if "upper" in q else [])
            f = q.get("family") or q.get("base", q["make"].__name__) + "/" + q.get("face", "")
            see = seen
            if "b" not in q and q["make"].__module__ != "fx.coast": vols[0], x = rectangle(b, site, seen); see = {**seen, **x}
            for r, l, H, x, at, near, share in measure(vols, openings(site.m, site.origin, site.yaw), see, way):
                at += int(k0 * 200); wall[at // 200] += l; km[at // 200] += x; fam[f] += x
                if x > 0: rows.append((x * min(1, share / 1000), x, l, H, at / 200, near, i[:8], r, f, share))
    for j in range(int(k0), int(np.ceil(k1))): print("km %2d  long walls %5.0f m   bare %5.0f m" % (j, wall[j], km[j]))
    print("whole: %.0f of %.0f m, %d houses" % (sum(km.values()), sum(wall.values()), n)); print("by kind:", ", ".join("%s %.0f" % q for q in fam.most_common()))
    if "--tris" in a: print("triangles, levels 0 to 3 and near parts:", tris.tolist())
    rows.sort(key=lambda q: -q[0])
    for q in rows[:int(opt.get("--list", 0))]: print("bare %5.1f of %5.1f m, %5.1f high, km %6.2f, %3.0f m off  %s sides %s %s share %d" % q[1:])
    bad = [j for j in km if km[j] > opt.get("--max", 1e9)]
    if bad: print("FAILED: too much bare wall in km", sorted(bad))
    sys.exit(bool(bad))


if __name__ == "__main__": main()
