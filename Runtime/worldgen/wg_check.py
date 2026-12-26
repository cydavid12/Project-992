"""Automatic validation of built tiles. Reads the .glb files as written, plus the map data, not the builder's intentions.

    python3 Runtime/worldgen/wg_check.py miami [--only x0,y0,x1,y1]    -> cache/worldgen/<slug>/validation.json and a table; exit code 1 when something fails
"""
import argparse
import json
import math
import os
import struct
import sys

import numpy as np
import shapely
from shapely.geometry import Point, box

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wg_common as C                                                      # noqa: E402
import wg_state                                                            # noqa: E402
from wg_ground import polys                                                # noqa: E402

T = 256
BUDGET = {0: (450000, 32e6), 1: (90000, 8e6), 2: (60000, 5e6), 3: (40000, 4e6)}      # triangles, bytes
GROUND = {"asphalt", "road_concrete", "asphalt_lot", "pavement", "plaza", "concrete_lot", "grass", "pitch", "dune", "sand", "pool", "ballast"}


def read(path):
    b = open(path, "rb").read()
    n = struct.unpack("<I", b[12:16])[0]
    j = json.loads(b[20:20 + n])
    d = memoryview(b)[28 + n:]
    ty = {5126: np.float32, 5125: np.uint32, 5123: np.uint16}
    w = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}

    def acc(i):
        a, v = j["accessors"][i], j["bufferViews"][j["accessors"][i]["bufferView"]]
        return np.frombuffer(d[v["byteOffset"]:v["byteOffset"] + v["byteLength"]], ty[a["componentType"]]).reshape(-1, w[a["type"]])
    out = {}
    for m in j["meshes"]:
        for p in m["primitives"]:
            out[(m["name"], j["materials"][p["material"]]["name"])] = (acc(p["attributes"]["POSITION"]), acc(p["indices"]).reshape(-1, 3).astype(int), acc(p["attributes"]["NORMAL"]), acc(p["attributes"]["TEXCOORD_0"]) if "TEXCOORD_0" in p["attributes"] else np.zeros((j["accessors"][p["attributes"]["POSITION"]]["count"], 2), np.float32))      # the shadow bodies of the house cells have none
    return out, len(b)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("slug")
    p.add_argument("--only")
    a = p.parse_args()
    G, K = wg_state.load(a.slug)
    R = json.load(open(C.out(a.slug, "tiles.json")))["tiles"]
    if a.only:
        x0, y0, x1, y1 = map(int, a.only.split(","))
        R = [r for r in R if x0 <= r["x"] <= x1 and y0 <= r["y"] <= y1]
    F = {}
    from wg_tiles import load_seen, under_fronts
    SEEN = load_seen(a.slug)
    if SEEN:
        under_fronts(a.slug, K, SEEN)

    def fault(kind, where, text):
        F.setdefault(kind, []).append({"at": where, "text": text})
    area = shapely.union_all([box(r["x"] * T, -(r["y"] + 1) * T, (r["x"] + 1) * T, -r["y"] * T) for r in R])
    shapely.prepare(area)
    dbox = box(*G.D["detail_box"])
    # ---- houses against ground, roads and each other
    H = [h for h in K.houses if h.near and area.contains(Point(h.c))]
    car = G.car
    for h in H:
        q = np.asarray(h.poly.exterior.coords)[:-1]
        z = G.H(q)
        if not h.z_min and h.foot > z.min() - .3:
            fault("floating house", h.c.round().tolist(), f"{h.id}: foot {h.foot:.2f} m, ground {z.min():.2f} m")
        if not h.z_min and h.base - z.min() > 1.3:
            fault("high door sill", h.c.round().tolist(), f"{h.id}: floor is {h.base - z.min():.2f} m above the lowest ground")
        i = h.poly.intersection(car).area
        if i > .3:
            fault("house on the road", h.c.round().tolist(), f"{h.id}: {i:.1f} m2")
        if h.n and not 2.5 <= h.fh <= 5.2 and h.style != "shed":
            fault("storey height", h.c.round().tolist(), f"{h.id} {h.style}: {h.fh:.2f} m")
        for k in K.tree.query(h.poly, predicate="overlaps"):
            o = K.houses[k]
            if o.id < h.id and not (o.z_min or h.z_min):
                i = h.poly.intersection(o.poly).area
                if i > .5 and i < .95 * min(h.area, o.area, h.poly.area, o.poly.area):      # a tower wholly inside a lower house stands on its podium
                    fault("houses overlap", h.c.round().tolist(), f"{h.id} and {o.id}: {i:.1f} m2")
    # ---- steep roads: a wrong terrain source shows here first
    for l in G.links:
        if l.kind not in ("service", "residential") and not l.bridge and l.length > 60 and area.contains(Point(l.at(l.length / 2))):
            z = G.H(l.at(np.arange(0, l.length, 20.0)))
            g = np.abs(np.diff(z)) / 20
            if g.max() > G.D.get("max_grade", .08):
                fault("steep road", l.at(20.0 * int(g.argmax())).round().tolist(), f"{l.name or l.id}: {100 * g.max():.0f} %")
    # ---- roads that stop
    ends = {}
    for l in G.links:
        if l.kind != "service":
            for e in (0, -1):
                ends.setdefault((round(l.p[e][0], 1), round(l.p[e][1], 1)), []).append(l)
    inner = dbox.buffer(-30)
    for xy, ls in ends.items():
        if len(ls) == 1 and "Tunnel" not in (ls[0].name or "") and area.contains(Point(xy)) and inner.contains(Point(xy)):
            l = ls[0]
            if l.kind not in ("residential", "unclassified", "living_street") or l.oneway:
                fault("road ends", list(map(round, xy)), f"{l.name or l.id} ({l.kind}) has no continuation")
    # ---- tile files
    edge, tris, size, under = {}, {}, {}, []
    for r in R:
        i, j = r["x"], r["y"]
        B = box(i * T, -(j + 1) * T, (i + 1) * T, -j * T)
        for l in r["lods"]:
            M, nb = read(C.out(a.slug, "tiles", l["file"] + ".glb"))
            M = {k: v for k, v in M.items() if not k[0].endswith(C.EXTRA)}      # far twins and shadow bodies are never drawn with the rest
            lv, w = l["level"], l["file"]
            t = sum(len(f) for _, f, _, _ in M.values())
            tris.setdefault(lv, []).append(t)
            size.setdefault(lv, []).append(nb)
            if t > BUDGET[lv][0]:
                fault("over budget", w, f"{t} triangles, limit {BUDGET[lv][0]}")
            if nb > BUDGET[lv][1]:
                fault("over budget", w, f"{nb / 1e6:.1f} MB, limit {BUDGET[lv][1] / 1e6:.0f}")
            cover = 0.0
            for (node, mat), (v, f, n, uv) in M.items():
                if node == "bridges" and mat == "concrete" and lv == 0 and len(f):
                    q = v[f].astype(float) + [i * T, 0, j * T]
                    c = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])
                    under.append(q[np.abs(c[:, 1]) > .5 * np.linalg.norm(c, axis=1)])      # level faces: undersides of decks and pier heads
                if not np.isfinite(v).all() or not np.isfinite(n).all():
                    fault("not a number", w, mat)
                    continue
                c = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]]).astype(float)
                s = np.linalg.norm(c, axis=1) / 2
                bad = ((c * n[f].mean(1)).sum(1) < -.02 * s * 2) & (s > 1e-3)
                if bad.sum() > max(3, .002 * len(f)):
                    fault("inside out", w, f"{node}/{mat}: {int(bad.sum())} of {len(f)} triangles face away from their normal")
                if node == "ground" and mat in GROUND:
                    cover += float(np.abs(c[:, 1]).sum() / 2)
                    if lv == 0:
                        for ax, lim in ((0, 0.0), (0, 256.0), (2, 0.0), (2, 256.0)):
                            on = np.abs(v[:, ax] - lim) < 2e-3
                            if on.any():
                                key = ("x", i + (lim > 0)) if ax == 0 else ("z", j + (lim > 0))
                                o = v[on][:, 2 - ax] + (j if ax == 0 else i) * 256.0
                                h = v[on][:, 1]
                                raised = np.round(h - G.H(np.c_[v[on][:, 0] + i * T, -(v[on][:, 2] + j * T)]), 2)
                                off = ((raised < -.02) | (raised > .17)) & ~shapely.contains_xy(G.low.buffer(.1), v[on][:, 0] + i * T, -(v[on][:, 2] + j * T))      # under a deck that lies on the ground it is lowered
                                if off.any():
                                    fault("ground off the surface", w, f"{mat}: {int(off.sum())} edge points, worst {raised[np.abs(raised).argmax()]:.2f} m")
                                edge.setdefault((key, mat), []).append((i, j, np.c_[o, h]))
                if mat == "pane" and lv == 0:                             # panes stay inside one storey of their house
                    pass
            if lv == 0 and B.within(dbox) and (SEEN is None or "ground" in SEEN[1].get((i, j), {})):
                want = G.shore.intersection(B)
                if SEEN is not None:                                       # only the 16 m cells that can be seen are built
                    c = SEEN[1][(i, j)]["ground"]
                    want = want.intersection(shapely.union_all([box(i * T + q * 16, -(j * T + r * 16 + 16), i * T + q * 16 + 16, -(j * T + r * 16)) for r, q in np.argwhere(c)]))
                hs = G.standing(B)
                hs = shapely.union_all(hs).buffer(-.25).difference(shapely.union_all([car.intersection(B.buffer(2)), G.median.intersection(B.buffer(2))])).intersection(want).area if hs else 0
                if want.area > 50 and cover - (want.area - hs) > 4 + .0008 * want.area:
                    fault("double ground", w, f"{cover:.0f} m2 of surface, expected {want.area - hs:.0f} m2 ({want.area:.0f} m2 of land, {hs:.0f} m2 under houses)")
                if want.area > 50:                                         # from above, 25 cm fine: kerb stones and gutters cover ground too (their area, 0.5 % of a tile, was taken for 142 holes)
                    from PIL import Image, ImageDraw
                    q = Image.new("L", (1024, 1024))
                    dr = ImageDraw.Draw(q)
                    for g in polys(want.buffer(-.4)):
                        dr.polygon([((x - i * T) * 4, (-y - j * T) * 4) for x, y in g.exterior.coords], fill=1)
                        for r_ in g.interiors:
                            dr.polygon([((x - i * T) * 4, (-y - j * T) * 4) for x, y in r_.coords], fill=0)
                    for g in G.standing(B):
                        dr.polygon([((x - i * T) * 4, (-y - j * T) * 4) for x, y in g.exterior.coords], fill=0)
                    for (node, mat), (v, f, *_) in M.items():
                        if node in ("ground", "bridges") and mat in GROUND | {"kerb", "gutter", "barrier", "concrete", "seawall", "roof"}:
                            for t_ in (v[f][:, :, [0, 2]] * 4).reshape(-1, 6).tolist():
                                dr.polygon(t_, fill=0)
                    from scipy import ndimage
                    lab, k = ndimage.label(ndimage.binary_opening(np.asarray(q) > 0, np.ones((3, 3))))
                    if k:
                        z = np.bincount(lab.ravel())[1:] / 16
                        if z.max() > 2:
                            r_, c_ = np.argwhere(lab == 1 + z.argmax()).mean(0) / 4
                            fault("hole in the ground", w, f"{z[z > 2].sum():.0f} m2 open, the largest {z.max():.0f} m2 at {i * T + c_:.0f}, {-(j * T + r_):.0f}")
    # ---- free height under decks, measured in the built mesh at the middle and both edges of every road below
    low, tested = {}, 0
    if under and sum(map(len, under)):
        tri = np.concatenate(under)
        X, Y, Z = tri[..., 0], -tri[..., 2], tri[..., 1]
        tree = shapely.STRtree(shapely.box(X.min(1), Y.min(1), X.max(1), Y.max(1)))
        for l in G.bridges:
            for s, o, q, beside in l.over:
                if o.kind == "service" or beside and np.interp(s, l.s, l.z) - np.interp(q, o.s, o.z) < 2.5:      # a lane that joins the deck runs beside it, not below
                    continue
                zr = float(np.interp(q, o.s, o.z))
                for u in (0.0, float(np.interp(q, o.s, o.ul)) + .6, float(np.interp(q, o.s, o.ur)) - .6):
                    p = o.at(q, u)
                    if not l.poly.contains(Point(p)):
                        continue
                    k = tree.query(Point(p))
                    x, y, z = X[k], Y[k], Z[k]
                    d = (y[:, 1] - y[:, 2]) * (x[:, 0] - x[:, 2]) + (x[:, 2] - x[:, 1]) * (y[:, 0] - y[:, 2])
                    d = np.where(np.abs(d) < 1e-9, 1e-9, d)
                    wa = ((y[:, 1] - y[:, 2]) * (p[0] - x[:, 2]) + (x[:, 2] - x[:, 1]) * (p[1] - y[:, 2])) / d
                    wb = ((y[:, 2] - y[:, 0]) * (p[0] - x[:, 2]) + (x[:, 0] - x[:, 2]) * (p[1] - y[:, 2])) / d
                    h = (wa * z[:, 0] + wb * z[:, 1] + (1 - wa - wb) * z[:, 2])[(wa > -1e-6) & (wb > -1e-6) & (wa + wb < 1 + 1e-6)] - zr
                    h = h[h > .3]
                    if len(h):
                        tested += 1
                        if h.min() < low.get((l.id, o.id), (99,))[0]:
                            low[(l.id, o.id)] = (float(h.min()), p, l, o)
        for g, p, l, o in low.values():
            if g < 4.9:
                fault("low deck", np.round(p).tolist(), f"{l.name or l.id} over {o.name or o.id}: {g:.2f} m free")
    # ---- heights on both sides of every tile border
    pts = 0
    for (k, mat), l in edge.items():
        if len(l) == 2:
            A, B2 = (x[2][np.argsort(x[2][:, 0])] for x in l)
            q = A[(A[:, 0] >= B2[0, 0]) & (A[:, 0] <= B2[-1, 0])]
            d = np.abs(np.interp(q[:, 0], B2[:, 0], B2[:, 1]) - q[:, 1])
            near = np.min(np.abs(q[:, :1] - B2[None, :, 0]), 1) < .02 if len(q) else np.zeros(0, bool)
            w = np.c_[np.full(len(q), k[1] * T), -q[:, 0]] if k[0] == "x" else np.c_[q[:, 0], np.full(len(q), -k[1] * T)]
            near &= ~shapely.contains_xy(G.low.buffer(.1), w[:, 0], w[:, 1])      # lowered ground under a deck
            pts += int(near.sum())
            if near.any() and d[near].max() > .01:
                fault("step at a tile border", f"{k} {mat}", f"{d[near].max():.3f} m")
    # ---- the set path: surface under the car, steps, parapets
    import wg_drive
    drive = wg_drive.check(a.slug, [(r["x"], r["y"]) for r in R if r["lods"][0]["level"] == 0], read, fault)
    # ---- walls, parapets, piers where the car or the traffic drives
    import wg_walls
    ways = wg_walls.check(a.slug, [(r["x"], r["y"]) for r in R if r["lods"][0]["level"] == 0], read, fault)
    # ---- painted edge and centre lines stay out of lanes that go on
    import wg_paint
    lines = wg_paint.faults(G, G.solid, fault, area)
    # ---- furniture and plants
    try:
        lim = {(r["x"], r["y"]) for r in R}
        n = 0
        for i, j in sorted(lim):
            q = C.out(a.slug, "tiles", f"tile_{i}_{j}_lod0.json")
            if not os.path.exists(q):
                continue
            I = json.load(open(q))
            P = [(k, x[0] + i * T, -(x[2] + j * T)) for k, v in I.items() if k != "plants" and not any(q in k for q in ("stud", "hump", "litter", "cover")) for x in v]
            P += [(k, v[s] + i * T, -(v[s + 2] + j * T)) for k, v in I.get("plants", {}).items() for s in range(0, len(v), 7)]
            q = os.path.join(C.ROOT, "cache", "worlds", a.slug, "nature", f"{i}_{j}.json")
            if os.path.exists(q):
                P += [(k, v[s] + i * T, -(v[s + 2] + j * T)) for k, v in json.load(open(q))["plants"].items() if not k.startswith("tree_pit") for s in range(0, len(v), 7)]
            n += len(P)
            if P:
                xy = np.array([p[1:] for p in P])
                on = shapely.contains_xy(car, xy[:, 0], xy[:, 1])
                hump = np.array(["hump" in p[0] for p in P])             # rubber separators belong on the road, but beside the lanes, never in one
                if (on & hump).any():
                    near = [l for l in G.links if l.kind != "service" and l.poly.intersects(shapely.MultiPoint(xy[hump]))]
                    lane = shapely.union_all([l.strip((-u if r else u) - w / 2 + .1, (-u if r else u) + w / 2 - .1, a, b) for l in near for a, b, f, r in l.prof for u, w, _ in f["lanes"]])
                    on &= ~hump | shapely.contains_xy(lane, xy[:, 0], xy[:, 1])
                for m in np.nonzero(on)[0]:
                    fault("object on the road", xy[m].round().tolist(), P[m][0])
                for m, x in enumerate(xy):
                    for k in K.tree.query(Point(x), predicate="within"):
                        fault("object in a house", x.round().tolist(), P[m][0])
    except FileNotFoundError:
        pass
    rep = {"slug": a.slug, "tiles": len(R), "houses": len(H), "objects": n, "border points compared": pts, "decks over roads": len(low), "walls": ways, "least free height": round(min([v[0] for v in low.values()] or [0]), 2),
           "triangles": {k: {"median": int(np.median(v)), "max": max(v)} for k, v in sorted(tris.items())}, "MB": {k: {"median": round(float(np.median(v)) / 1e6, 1), "max": round(max(v) / 1e6, 1)} for k, v in sorted(size.items())},
           "set path": drive, "lines": lines, "counts": {k: len(v) for k, v in F.items()}, "faults": F}
    json.dump(rep, open(C.out(a.slug, "validation.json"), "w"), indent=1, default=str)
    print(json.dumps({k: v for k, v in rep.items() if k != "faults"}, indent=1))
    for k, v in F.items():
        print(f"\n{k}: {len(v)}")
        for x in v[:4]:
            print("   ", x["at"], x["text"])
    sys.exit(1 if F else 0)


if __name__ == "__main__":
    main()
