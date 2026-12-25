"""Step 6: all tiles of a district -> cache/worldgen/<slug>/tiles/*.glb, wear maps and instance lists, ready for the engine pack (godot/pack.gd) and for Blender.

    python3 Runtime/worldgen/wg_tiles.py miami [--only x0,y0,x1,y1 (tile numbers)] [--jobs 4]
Levels: 0 full; 1 flat walls with windows in the shader; 2 shells; 3 large shells over the coarse ground.
"""
import json
import math
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wg_common as C                                                      # noqa: E402
import wg_state                                                            # noqa: E402
from shapely.geometry import LineString, Point, box                        # noqa: E402

T = 256
G = K = PR = PL = NEAR = None


def wear(i, j, n=512):
    """Road wear of one tile, 0.5 m per pixel: R wheel paths, G oil line of each lane, B distance to the kerb (0 at the kerb, 1 from 1.6 m), A patches of newer asphalt."""
    from PIL import Image, ImageDraw, ImageFilter
    from scipy import ndimage
    k = 2                                                                  # drawn at 0.25 m
    N = n * k
    pad = 32
    W = N + 2 * pad
    s = N / T
    px = lambda q: [((x - i * T) * s + pad, (-y - j * T) * s + pad) for x, y in q]
    B = box(i * T, -(j + 1) * T, (i + 1) * T, -j * T).buffer(pad / s)
    im = [Image.new("L", (W, W)) for _ in range(4)]
    d = [ImageDraw.Draw(x) for x in im]
    road = G.car.intersection(B)
    from wg_ground import polys
    if road.is_empty:
        return None
    for p in polys(road):
        d[2].polygon(px(p.exterior.coords), fill=255)
        for h in p.interiors:
            d[2].polygon(px(h.coords), fill=0)
    for l in G.links:
        if not l.poly.intersects(B):
            continue
        for a, b, p, rev in l.prof:
            q = np.linspace(a, b, max(2, int((b - a) / 3)))
            for u, w, dr in p["lanes"]:
                u = -u if rev else u
                if l.kind != "service":
                    for o in (-.86, .86):
                        d[0].line(px(l.at(q, u + o)), fill=210, width=int(.62 * s))
                    d[1].line(px(l.at(q, u)), fill=95, width=int(.7 * s))
        if l.kind == "service":
            continue
        r = C.rng(G.seed, l.id, "patch")                                   # trenches and repairs
        for _ in range(r.poisson(l.length / 55)):
            s0 = r.uniform(0, l.length)
            u0, u1 = float(np.interp(s0, l.s, l.ul)), float(np.interp(s0, l.s, l.ur))
            if r.random() < .4:                                            # across the road
                g = l.strip(u0, u1, s0, min(l.length, s0 + r.uniform(.6, 1.4)))
            else:
                c = r.uniform(u0 + 1, u1 - 1)
                hw = r.uniform(.35, 1.4)
                g = l.strip(max(u0, c - hw), min(u1, c + hw), s0, min(l.length, s0 + r.uniform(1.5, 14)))
            for q in polys(g):
                d[3].polygon(px(q.exterior.coords), fill=int(r.uniform(60, 250)))
    for jn in G.juncs:                                                     # oil builds up where cars wait
        for a in jn["arms"]:
            l = G.link(a["link"])
            if a["incoming"] and a["control"] != "none" and l.poly.intersects(B):
                sg = -1 if a["end"] else 1
                pf = l.prof[-1 if a["end"] else 0]
                q = np.clip(a["s_edge"] + sg * np.array([5.5, 24]), 0, l.length)
                for u, w, dr in pf[2]["lanes"]:
                    d[1].line(px(l.at(q, -u if pf[3] else u)), fill=230, width=int(.75 * s))
    a = [np.asarray(x.filter(ImageFilter.GaussianBlur(f)), float) for x, f in zip(im, (1.6, 2.2, 0, .6))]
    a[0] *= np.interp(ndimage.gaussian_filter(np.random.Generator(np.random.PCG64(abs(i * 971 + j) + 3)).standard_normal((W, W)), 14), [-.03, .03], [.55, 1])
    dist = ndimage.distance_transform_edt(a[2] > 127) / s
    a[2] = np.clip(dist / 1.6, 0, 1) * 255
    m = np.dstack(a)[pad:-pad, pad:-pad]
    m = m.clip(0, 255).astype(np.uint8)                                   # one channel at a time: a resized RGBA picture is multiplied by its alpha, which erased all wear
    return Image.merge("RGBA", [Image.fromarray(m[..., c].copy()).resize((n, n), Image.BOX) for c in range(4)])


def causeway_lamps():
    """Single-arm lamps behind the barrier of roads outside the town, far apart."""
    for l in G.links:
        if l.urban or l.bridge or l.kind not in ("trunk", "motorway") or l.length < 40:
            continue
        r = C.rng(G.seed, l.id, "lamps")
        for s in np.arange(r.uniform(10, 40), l.length - 5, 52.0):
            h = l.heading(s)
            rt = np.array([h[1], -h[0]])
            p = l.at(s, l.wall + 1.0 if hasattr(l, "wall") else float(np.interp(s, l.s, l.ur)) + 1.5)      # behind the barrier
            if PR.ok(p, .25, .5, .9):
                PR.put("lamp_cobra", p, -rt, r, .3, lean=.25)
                PR.by.setdefault((math.floor(p[0] / T), math.floor(-p[1] / T)), []).append(PR.items[-1])


def tile(ij):
    i, j = ij
    t = time.time()
    B = box(i * T, -(j + 1) * T, (i + 1) * T, -j * T)
    detail = B.intersection(box(*G.D["detail_box"])).area > 1
    hs = [K.houses[k] for k in K.tree.query(B)]
    hs = [h for h in hs if i * T <= h.c[0] < (i + 1) * T and -(j + 1) * T <= h.c[1] < -j * T]
    try: skip = set(json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "facades", "replace_%s.json" % G.D["slug"])))["skip"])
    except OSError: skip = set()
    hs = [h for h in hs if h.id.split("#")[0] not in skip]
    o = (i * T, -j * T, 0)
    rec = {"x": i, "y": j, "houses": len(hs), "lods": []}
    for lod in range(4):
        if not detail and lod < 2 or lod == 0 and NEAR is not None and ij not in NEAR:      # full detail only beside the set path
            continue
        nodes = {}
        if detail:
            g = G.tile_mesh(i, j, T, min(lod, 1))
            if g.parts:
                nodes["ground"] = g
            if G.bridge_mesh.parts:
                nodes["bridges"] = G.bridge_mesh
        b = C.Mesh()
        for h in hs:
            if lod == 3 and h.H < 14 and h.area < 900:
                continue
            b.merge(K.build(h, lod))
        from wg_buildings import own
        style = own(G.D["slug"])
        if style and hasattr(style, "tile"):
            style.tile(K, b, i, j, lod)
        if b.parts:
            nodes["houses"] = b
        inst = PR.tile(i, j, lod) if PR and detail else {}
        if not nodes and not inst:
            continue
        f = f"tile_{i}_{j}_lod{lod}"
        n = C.write_glb(C.out(G.D["slug"], "tiles", f + ".glb"), nodes, o)
        if detail and lod < 3:
            q = PL.tile(i, j)
            if q:
                inst["plants"] = q
        json.dump(inst, open(C.out(G.D["slug"], "tiles", f + ".json"), "w"))
        rec["lods"].append({"file": f, "level": lod, "triangles": n, "instances": {k: len(v) for k, v in inst.items() if k != "plants"}})
    if detail:
        w = wear(i, j)
        if w is not None:
            w.save(C.out(G.D["slug"], "tiles", f"wear_{i}_{j}.png"))
            rec["wear"] = True
    rec["seconds"] = round(time.time() - t, 1)
    json.dump(rec, open(C.out(G.D["slug"], "tiles", f"rec_{i}_{j}.json"), "w"))            # finished: --resume can skip it
    return rec


def main():
    global G, K, PR, PL, NEAR
    import argparse
    import multiprocessing as mp
    p = argparse.ArgumentParser()
    p.add_argument("slug")
    p.add_argument("--only")
    p.add_argument("--resume", action="store_true", help="keep tiles finished since the district was last prepared (after an interrupted run)")
    p.add_argument("--jobs", type=int, default=4)
    a = p.parse_args()
    t = time.time()
    G, K = wg_state.load(a.slug)
    sys.path.append(os.path.join(C.ROOT, "Runtime", "streets"))
    import wg_plants
    import wg_props                                                        # rt/streets: furniture, signals, lamps
    PR = wg_props.Props(G, K)
    from wg_buildings import own
    if hasattr(own(a.slug), "props"):                                      # furniture that only this place has
        own(a.slug).props(G, K, PR)
    from scipy.spatial import cKDTree
    causeway_lamps()
    K.furniture = cKDTree(np.array([it[1][:2] for it in PR.items if not it[0].startswith("stud")]))
    PL = wg_plants.Plants(G, K, PR)
    print("furniture", len(PR.items), "plants", len(PL.rows), PL.count)
    D = G.D
    NEAR = C.path_tiles(D)
    b = D["box"]
    todo = set()
    d = D["detail_box"]
    for i in range(math.floor(d[0] / T), math.ceil(d[2] / T)):
        for j in range(math.floor(-d[3] / T), math.ceil(-d[1] / T)):
            todo.add((i, j))
    for h in K.houses:
        todo.add((math.floor(h.c[0] / T), math.floor(-h.c[1] / T)))
    if a.only:
        x0, y0, x1, y1 = map(int, a.only.split(","))
        todo = {q for q in todo if x0 <= q[0] <= x1 and y0 <= q[1] <= y1}
    print(len(todo), "tiles, prepared in", round(time.time() - t, 1), "s", flush=True)
    kept = []
    if a.resume:
        since = os.path.getmtime(C.out(a.slug, "state.pkl"))
        for q in sorted(todo):
            r = C.out(a.slug, "tiles", "rec_%d_%d.json" % q)
            if os.path.exists(r) and os.path.getmtime(r) > since:
                kept.append(json.load(open(r)))
                todo.discard(q)
        print("resuming:", len(kept), "tiles kept,", len(todo), "to do", flush=True)
    with mp.get_context("fork").Pool(a.jobs) as pool:
        R = [r for r in pool.imap_unordered(tile, sorted(todo, key=lambda q: abs(q[0]) + abs(q[1])), chunksize=1) if r["lods"]] + [r for r in kept if r["lods"]]
    f = C.out(a.slug, "tiles.json")
    if a.only and os.path.exists(f):
        k = {(r["x"], r["y"]) for r in R}
        R += [r for r in json.load(open(f))["tiles"] if (r["x"], r["y"]) not in k]
    R.sort(key=lambda r: (r["x"], r["y"]))
    json.dump({"slug": a.slug, "tile": T, "origin": D["origin"], "utc": D.get("utc", -5), "credits": G.P.credits, "tiles": R}, open(f, "w"), indent=0)
    json.dump({"schema": "p992.buildings/1", "frame": "x east, y north, metres; Godot = (x, z, -y)", "buildings": [
        {"id": h.id, "footprint": np.asarray(h.poly.exterior.coords)[:, :2].round(2).tolist(), "base": round(h.base, 2), "roof": round(h.roof_z, 2), "top": round(h.roof_z + h.par, 2), "storeys": h.n + (h.gh > 0),
         "ground_storey": round(h.gh, 2), "storey": round(h.fh, 2), "style": h.style, "height_from": h.src, **({"part_of": h.part_of} if "#" in h.id else {}), "tile": [math.floor(h.c[0] / T), math.floor(-h.c[1] / T)]} for h in K.houses if h.near]}, open(C.out(a.slug, "buildings.json"), "w"))
    import wg_net
    json.dump({"frame": "x east, y north, metres; yaw about +Y in radians, 0 = north", "length": 6.7, "bays": G.bays}, open(C.out(a.slug, "bays.json"), "w"))   # painted parking bays, for the director
    json.dump(wg_net.network_json(G.links, G.juncs), open(C.out(a.slug, "network.json"), "w"))
    print(len(R), "tiles written,", round(time.time() - t, 1), "s; most triangles", sorted(((l["triangles"], l["file"]) for r in R for l in r["lods"]), reverse=True)[:4])


if __name__ == "__main__":
    main()
