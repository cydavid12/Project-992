#!/usr/bin/env python3
"""The REAL houses of a stretch of downtown or Brickell on the real ground (both kits: places/downtown.py and known_near.py), for pictures with little memory: no city build, no plants, cars or street furniture.
  python3 Runtime/facades/bench/downtown_view.py 13.2 13.8 [--far 700]      then godot/bench_towers.gd as bench_towers.py says (its project file is made by that script once)
Needs cache/worldgen/miami/{buildings,network}.json and state.pkl or cache/facades/miami_ground.pkl (links will do). --tiles: no meshes, only the triangles of every tile (levels 0 to 3, near parts) as json to stdout."""
import collections, json, os, sys
import numpy as np, shapely
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.dirname(HERE)]
import build, bare_fronts as BF
from fx.mesh import write_glb, Mesh
from fx.street import Signs
from places import tower as T, downtown as D, known_near as N, collins as C


def main():
    a = sys.argv[1:]; k0, k1 = float(a[0]), float(a[1]); far = float(a[a.index("--far") + 1]) if "--far" in a else 700.0; R = BF.ROOT; src = R + "/cache/worldgen/miami"; out = R + "/cache/facades/bench"; tiles = "--tiles" in a; few = tuple(a[a.index("--only") + 1].split(",")) if "--only" in a else ()
    B = {b["id"]: b for b in json.load(open(src + "/buildings.json"))["buildings"]}; links = json.load(open(src + "/network.json"))["links"]; build.lay_roads(links); r = build.Roads("miami"); build.GROUND[:] = [r.G]
    line = np.array(json.load(open(R + "/Runtime/director/paths/miami.json"))["line"]); way = np.c_[line[:, 0], -line[:, 2]][int(k0 * 200):int(k1 * 200) + 1]; sg = Signs(R)
    D.rows_load(""); S, _ = BF.specs(B, links); info = []; tot = collections.defaultdict(lambda: np.zeros(5, int)); os.makedirs(out, exist_ok=True)
    if not tiles: [os.remove(os.path.join(out, f)) for f in os.listdir(out)]
    jobs = []
    for pre, P in S.items():      # the houses of a tile share one mesh in the city; here each stands alone (cost counted per tile all the same)
        if P.get("site") is C.Group: jobs += [(q["b"], {**P, "members": [q]}) for q in P["members"]]
        elif P.get("site") is N.Site: jobs.append((B.get(pre) or B[next(i for i in B if i.startswith(pre))], P))
    for b, P in jobs:
        d = float(np.hypot(*(way - np.asarray(b["footprint"], float)[:, :2].mean(0)).T).min())
        if d > far or few and not b["id"].startswith(few): continue
        s = P["site"](b, None, P, sg); P["make"](s, P); P = P.get("members", [P])[0]; g = [s.m.collect(0, False)] + [s.m.collect(k) for k in (1, 2, 3)] + [s.m.collect(0, True)]; tr = [int(sum(len(v[5]) for v in q.values())) for q in g]; tot[tuple(s.tile)] += tr
        info.append(dict(id=s.id, tile=[int(v) for v in s.tile], origin=s.origin, tri=tr[:4], near=tr[4], family=P.get("family", "known %s" % P.get("num")), h=s.H, surfaces=sorted(g[0]), d=d))
        if tiles: continue
        for l, q in enumerate(g[:4]): write_glb(os.path.join(out, "%s_lod%d.glb" % (s.id, l)), q)
        if tr[4]: write_glb(os.path.join(out, s.id + "_near.glb"), g[4])
    if tiles: print(json.dumps(dict(tiles={"%d,%d" % k: v.tolist() for k, v in tot.items()}, houses=info))); return
    m = Mesh(); m.lod = (0, 3); box = way.min(0) - 60, way.max(0) + 60; x, y = np.meshgrid(np.arange(box[0][0], box[1][0], 1.0), np.arange(box[0][1], box[1][1], 1.0)); q = np.c_[x.ravel(), y.ravel()]      # the ground: heights of the city factory, kerbs, two colours
    from scipy.spatial import cKDTree
    ok = cKDTree(way).query(q)[0] < 60; car = np.zeros(len(q), bool); car[ok] = shapely.contains_xy(r.G.car, q[ok]); h = np.zeros(len(q)); h[ok] = r.G.H(q[ok]) + np.where(car[ok], 0, .15); w = x.shape[1]; i = np.arange(len(q) - w).reshape(-1, w)[:, :-1].ravel(); F = np.concatenate([np.c_[i, i + 1, i + w + 1], np.c_[i, i + w + 1, i + w]]); F = F[ok[F].all(1)]
    m.add("ground", np.c_[q[:, 0] - way[0][0], h, -(q[:, 1] - way[0][1])], [(0, 1, 0)], q, F, np.where(car[:, None], [.035, .035, .037, 1], [.27, .245, .22, 1])); write_glb(os.path.join(out, "ground.glb"), m.collect(0))
    D.rows_save(os.path.join(out, "tower_rows.bin")); sg.save(os.path.join(out, "signs.png")); json.dump(dict(houses=info, line=line.round(2).tolist(), boxes=[], real=[float(way[0][0]), 0.0, float(-way[0][1])]), open(os.path.join(out, "bench.json"), "w"))
    import wg_textures; wg_textures.OUT = out; wg_textures.noise(); pr = os.path.join(R, "cache/facades/bench_project"); os.makedirs(pr, exist_ok=True)
    open(os.path.join(pr, "project.godot"), "w").write(open(os.path.join(R, "Runtime/skyline/project.godot")).read() + 'p992_once={"type": "float", "value": 1.0}\np992_plain={"type": "float", "value": 1000000.0}\n')
    if not os.path.lexists(os.path.join(pr, "light")): os.symlink(os.path.join(R, "Runtime/light/p992_light"), os.path.join(pr, "light"))
    print("%d houses, %d kinds of walls, triangles %s, near parts %d" % (len(info), len(T.ROWS), np.sum([v["tri"] for v in info], 0).tolist(), sum(v["near"] for v in info)))


if __name__ == "__main__": main()
