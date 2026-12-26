#!/usr/bin/env python3
"""A stretch of downtown or Brickell for the tower kit without the built city: real outlines and heights of the towers (Runtime/skyline/pack.bin, OSM + laser scan), plain low houses invented along the road,
every side facing the route counted as seen. Writes cache/facades/bench/: meshes, places, tower_rows.bin, noise.png, cameras.   python3 Runtime/facades/bench_towers.py [km ...]
Then once: godot --headless --path cache/facades/bench_project --import    and: Tools/draw --path cache/facades/bench_project -s $PWD/Runtime/facades/godot/bench_towers.gd -- <out prefix> 1280x832 <km>:<hour> ..."""
import json, math, os, random, struct, sys, time
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); sys.path[:0] = [HERE, os.path.join(ROOT, "Runtime/worldgen")]
from fx.mesh import write_glb
from places import downtown as D, tower as T
KMS = [float(k) for k in sys.argv[1:]] or [8.8, 10.2, 11.8, 13.4]; OUT = os.path.join(ROOT, "cache/facades/bench")


def outlines():
    """Outline, height and tile of the towers out of the far skyline's pack: the lower edges of their walls."""
    b = open(os.path.join(ROOT, "Runtime/skyline/pack.bin"), "rb").read(); _, ns, nr, _ = struct.unpack_from("<IIII", b, 4); o = 36; E = {}
    for s in range(ns):
        nv, ni = struct.unpack_from("<II", b, o); o += 8; a = np.frombuffer(b, "<f4", nv * 12, o).reshape(-1, 12); o += nv * 48; I = np.frombuffer(b, "<u4", ni, o).reshape(-1, 3); o += ni * 4
        for q in a[I]:
            lo = q[np.abs(q[:, 1] - 1.4) < .05]
            if len(lo) != 2 or abs(q[0][4]) > .1: continue
            p, e = lo[0][:3], lo[1][:3]; d = e - p
            if np.array([-d[2], -d[0]]) @ np.array([q[0][3], -q[0][5]]) < 0: p, e = e, p
            E.setdefault((s, *map(float, q[0][9:12])), {})[(round(float(p[0]), 2), round(float(-p[2]), 2))] = (round(float(e[0]), 2), round(float(-e[2]), 2))
    R = [struct.unpack_from("<ihhfffBBBB", b, o + i * 24) for i in range(nr)]
    for r in R:
        best = min(((math.dist(np.mean(list(e), 0), (r[4], -r[5])), k) for k, e in E.items() if k[2:] == (r[1], r[2])), default=(99, None))
        if best[0] > 25: continue
        e = E[best[1]]; p = next(iter(e)); ring = []
        while p in e and p not in ring: ring.append(p); p = e[p]
        if len(ring) > 2 and p == ring[0]: yield dict(id="t%08x" % (r[0] & 0xffffffff), ring=[list(q) for q in ring], h=float(r[3]))


def main():
    os.makedirs(OUT, exist_ok=True); [os.remove(os.path.join(OUT, f)) for f in os.listdir(OUT)]; line = np.array(json.load(open(os.path.join(ROOT, "Runtime/director/paths/miami.json")))["line"], float); en = np.stack([line[:, 0], -line[:, 2]], 1); step = 5.0
    from shapely.geometry import LineString, Polygon, Point
    keep = np.concatenate([np.arange(int((k * 1000 - 200) / step), int((k * 1000 + 900) / step)) for k in KMS]); way = en[np.unique(keep.clip(0, len(en) - 1))]; whole = LineString(en); B = {}; polys = []
    r = random.Random(7)
    def add(i, ring, h, style, g, fh):
        p = Polygon(ring).buffer(0)
        if p.geom_type != "Polygon" or p.area < 60: return
        c = np.asarray(p.exterior.coords)[:-1]; c = c if Polygon(c).exterior.is_ccw else c[::-1]; n = max(0, round((h - g) / fh)); g_ = g if n else h
        B[i] = dict(id=i, footprint=[list(map(float, q)) for q in c], base=2.0, roof=2.0 + g_ + n * fh, top=2.0 + g_ + n * fh + 1.1, storeys=n + 1, ground_storey=g_, storey=fh, style=style, tile=[0, 0]); polys.append(p)
    for t in outlines():
        p = Polygon(t["ring"]).buffer(0); d = np.linalg.norm(way - np.asarray(p.centroid.coords[0]), axis=1).min()
        if d < 1100: add(t["id"], t["ring"], t["h"], "glass" if r.random() < .4 else "condo", r.choice([5.0, 6.0]), r.choice([3.0, 3.1, 3.7]) if t["h"] > 70 else 3.1)
    for k in range(0, len(way), 5):      # low houses on both sides where no tower stands
        t = way[min(k + 1, len(way) - 1)] - way[k]; L = np.hypot(*t)
        if L < 1 or L > 20: continue
        t /= L; n = np.array([t[1], -t[0]])
        for sg in (-1, 1):
            w, dep, off = r.uniform(16, 24), r.uniform(18, 34), r.uniform(19, 23); o = way[k] + n * sg * off; q = [o - t * w / 2, o + t * w / 2, o + t * w / 2 + n * sg * dep, o - t * w / 2 + n * sg * dep]; p = Polygon(q)
            if p.distance(whole) < 14 or any(p.distance(x) < 2 for x in polys): continue
            add("low%05d" % len(B), q, r.choice([5.2, 8.0, 11, 14, 18, 24]), r.choice(["shop", "apart", "shop", "garage"]), 4.2, 3.2)
    seen = {}
    for i, b in B.items():
        c = np.array(b["footprint"]); s = {}
        for k in range(len(c)):
            a, e = c[k], c[(k + 1) % len(c)]; m = (a + e) / 2; d = e - a; nn = np.array([d[1], -d[0]]) / max(np.hypot(*d), 1e-6); v = way - m; ds = np.linalg.norm(v, axis=1); f = (v @ nn) > 1.0
            if f.any(): q = float(ds[f].min()); s[str(k)] = [int(min(9000, 4e5 * np.hypot(*d) * min(b["top"], 40) / max(q, 8) ** 2)), 100, q, 900, 8.5, 14.0]
        seen[i] = s
    t0 = time.time(); specs = D.auto(B, set(), seen, {}); D.rows_load(""); info = []; tot = np.zeros(5, int)
    for i, P in specs.items():
        s = T.Site(P["b"], None, P, None); P["make"](s, P); tr = []
        for lod in range(4): g = s.m.collect(lod, False if lod == 0 else None); write_glb(os.path.join(OUT, "%s_lod%d.glb" % (i, lod)), g); tr.append(int(sum(len(v[5]) for v in g.values())))
        g = s.m.collect(0, True); near = int(sum(len(v[5]) for v in g.values()))
        if near: write_glb(os.path.join(OUT, i + "_near.glb"), g)
        tot += np.array(tr + [near]); info.append(dict(id=i, origin=s.origin, tri=tr, near=near, family=P["family"], h=s.H))
        assert all(np.isfinite(v[0]).all() and np.isfinite(v[1]).all() for v in s.m.collect(1).values()), i
    D.rows_save(os.path.join(OUT, "tower_rows.bin")); json.dump(dict(houses=info, line=line[::1].round(2).tolist(), boxes=[dict(id=i, ring=b["footprint"], h=b["top"] - 2.0) for i, b in B.items()]), open(os.path.join(OUT, "bench.json"), "w"))
    pr = os.path.join(ROOT, "cache/facades/bench_project"); os.makedirs(pr, exist_ok=True); open(os.path.join(pr, "project.godot"), "w").write(open(os.path.join(ROOT, "Runtime/skyline/project.godot")).read() + 'p992_once={"type": "float", "value": 1.0}\np992_plain={"type": "float", "value": 1000000.0}\n')      # rt/light alone, so nothing else has to be built
    if not os.path.exists(os.path.join(pr, "light")): os.symlink(os.path.join(ROOT, "Runtime/light/p992_light"), os.path.join(pr, "light"))
    import wg_textures; wg_textures.OUT = OUT; wg_textures.noise()
    print("%d houses of %d in %.1f s, %d kinds of walls; triangles levels 0 to 3 %s, near parts %d, most in one %d" % (len(info), len(B), time.time() - t0, len(T.ROWS), tot[:4].tolist(), tot[4], max(x["tri"][0] for x in info)))


if __name__ == "__main__": main()
