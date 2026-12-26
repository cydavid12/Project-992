#!/usr/bin/env python3
"""A made-up street of low shop houses for looking at the fronts without a built city: strip.py <out folder> [old]   -> strip.glb, strip.json (counts), tex/*.png
Uses rt/worldgen's own wall code, so what is seen here is what a city build makes. Then tests/strip.gd takes the pictures."""
import json, os, sys, types
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.normpath(os.path.join(HERE, "..", "..", "..")); sys.path.insert(0, os.path.join(ROOT, "Runtime", "worldgen"))
if "old" in sys.argv: os.environ["P992_FRONTS"] = "0"
import wg_buildings as B, wg_common as C                                                                                 # noqa: E402,E401
from shapely import STRtree
from shapely.geometry import LineString, Polygon                                                                                      # noqa: E402


def street(lod=0, name="Washington Avenue", y=(9.5, -9.5), n=9):
    c = B.City.__new__(B.City); c.D = {"slug": "miami", "seed": 992, "real_openings_to": 24, "flat_sides": False}; c.g = types.SimpleNamespace(H=lambda o: 0.0, kerb_h=lambda o: np.zeros(len(o))); c.near_road = types.SimpleNamespace(distance=lambda p: 9.0); m = C.Mesh(); r = np.random.default_rng(4); ts = []; T = [0, 0]; todo = []
    c.houses = []
    for s in (0, 1):
        x = 0.0
        for i in range(n):
            L = float(r.uniform(12, 26)); h = types.SimpleNamespace(); k = "shop" if r.random() < .8 else "condo"; h.style, h.st = k, B.STYLES[k]; h.n = int(r.integers(0, 3)) if k == "shop" else 4; h.gh, h.fh = h.st["gh"], h.st["fh"]; h.H = h.gh + h.n * h.fh + h.st["par"]; h.par = h.st["par"]
            a, b = ((x + L, y[0]), (x, y[0])) if s == 0 else ((x, y[1]), (x + L, y[1])); d = 14 if s == 0 else -14; q = [a, b, (b[0], b[1] + d), (a[0], a[1] + d)]; h.poly = Polygon(q)
            h.base = h.foot = 0.0; h.roof_z = h.H - h.par; h.z_min = 0; h.id = "t%d%d" % (s, i); h.wall = C.srgb(h.st["wall"][int(r.integers(6))]); h.trim = C.srgb("f2efe6"); h.accent = C.srgb("7fb0b0"); h.frame = C.srgb("9a9c9c"); h.seed = float(r.uniform(.2, 1)); h.age = float(r.random()); h.glass = 0; h.near = True; h.pitched = False; h.r = r; h.part_of = ""
            P = [np.array(v, float) for v in q]
            if Polygon(P).exterior.is_ccw is False: P = P[::-1]
            for e, f in zip(P, P[1:] + P[:1]):
                w = B.Wall(e, f, 0.0); w.k = 0; w.hide = 0.0; w.front = w.shop = abs(e[1] - y[s]) < .01 and abs(f[1] - y[s]) < .01; w.sname = name if w.shop else None
                todo.append((h, w))
            x += L + (0 if r.random() < .8 else 3)
    w_ = x; c.houses = list({id(h): h for h, _ in todo}.values()); c.tree = STRtree([h.poly for h in c.houses]); c.walls = lambda h: [w for g, w in todo if g is h]; o = B.own("miami"); c.front_line = LineString([(0, 0), (w_, 0)]); o.murals().plan_for = lambda c: {}
    for h, w in todo: before = m.tris(); c.facade(m, h, w, lod); T[int(w.shop)] += m.tris() - before; ts += [(t.name, t.trade, h.id, w.a.tolist()) for t in getattr(w, "tenants", None) or []]
    g = lambda *q: np.array([q], float)
    m.quads("pavement", g((-30, y[0] - 4.2, .0), (w_ + 30, y[0] - 4.2, .0), (w_ + 30, y[0] + .1, .0), (-30, y[0] + .1, .0))); m.quads("pavement", g((-30, y[1] - .1, .0), (w_ + 30, y[1] - .1, .0), (w_ + 30, y[1] + 4.2, .0), (-30, y[1] + 4.2, .0))); m.quads("asphalt", g((-30, y[1] + 4.2, -.12), (w_ + 30, y[1] + 4.2, -.12), (w_ + 30, y[0] - 4.2, -.12), (-30, y[0] - 4.2, -.12)))
    return m, ts, T, w_


if __name__ == "__main__":
    out = sys.argv[1]; os.makedirs(os.path.join(out, "tex"), exist_ok=True); info = {}
    for lod in (0, 1):
        m, ts, T, L = street(lod); C.write_glb(os.path.join(out, "strip%d.glb" % lod), {"houses": m}); info["lod%d" % lod] = dict(tris=m.tris(), front_tris=T[1], metres=2 * L, per_material={k: sum(len(p[1]) for p in v) for k, v in m.parts.items()})
    info["tenants"] = ts; json.dump(info, open(os.path.join(out, "strip.json"), "w"), indent=0); print(json.dumps({k: v for k, v in info.items() if k != "tenants"}), len(ts), "tenants", len({t[0] for t in ts}), "names")
