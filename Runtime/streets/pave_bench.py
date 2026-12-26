"""A street of rt/worldgen without a city: 150 m of a divided avenue with a side street, built by the real code of wg_ground.py (kerbs, drains, slabs, ramps, turf edges). For pictures and for the checks at the end.
  python3 pave_bench.py             -> cache/streets/pave_bench/street.glb, triangles per material, checks (exit code 1 on failure)
  python3 pave_bench.py --stand-in  -> also drawn stand-ins for the scans in cache/streets/pack where none are (they are fetched from hosts that not every machine reaches). Never ship these."""
import os, sys, math, numpy as np, shapely
H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(H)); sys.path[:0] = [os.path.join(ROOT, "Runtime", "worldgen"), H]
import wg_common as C, wg_ground as W
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union
OUT = os.path.join(ROOT, "cache", "streets", "pave_bench"); U = unary_union

class Street(W.Ground):
    """Just enough of a town: the parts of Ground that need map data are replaced, everything under test is the original."""
    def __init__(g):
        g.D = {"slug": "miami", "street_angle": 0.}; g.seed = 992; g.deck = None; g.links = []; g.low = g.slab = W.EMPTY; g.bridge_poly = W.EMPTY; g.by_scan = True
        rnd = lambda q, r: q.buffer(r, quad_segs=10).buffer(-r, quad_segs=10)
        car = rnd(U([box(116, -200, 140, 0), box(60, -106, 200, -95)]), 5.5); med = U([box(125.6, -200, 130.4, -111), box(125.6, -90, 130.4, 0)]).buffer(-2.3, join_style=2).buffer(2.3, quad_segs=8)
        g.median = med; g.car = car.difference(med); g.shore = box(-50, -300, 300, 50); g.urban = g.shore; g.H = W.Height(-64, -320, np.fromfunction(lambda i, j: 1.2 + .012 * np.abs(j - 24) + .004 * i, (50, 50)))
        g.ramps = np.array([[116, -89.5], [140, -89.5], [116, -111.5], [140, -111.5], [111., -95], [145., -95]], float)
        g.ramps = np.array([[*shapely.shortest_line(Point(p), g.car.boundary).coords[1]] for p in g.ramps]); g.rdisc = U([Point(p).buffer(1.3, quad_segs=3) for p in g.ramps])
        g._way = LineString([(134, -200), (134, 0)]); shapely.prepare(g._way); g._kyz = U([box(125, -96, 131, -86), box(138, -112, 146, -104)]); shapely.prepare(g._kyz); shapely.prepare(g.car)
    def classes(g, B, pad=20):
        pave = U([box(116, -200, 140, 0), box(60, -106, 200, -95)]).buffer(4.3, join_style=1).difference(g.car).difference(g.median); lawn = U([box(60, -84, 111, 0)]).difference(pave).difference(g.car)
        r = {"road": g.car, "median": g.median, "pave": pave, "lawn": lawn, "plaza": box(60, -200, 200, 0).difference(U([g.car, g.median, pave, lawn]))}
        return {k: q for k, q in ((k, shapely.set_precision(v, 1e-4).intersection(B)) for k, v in r.items()) if not q.is_empty}
    def lane_dir(g, xy): return np.tile([0., 1.], (len(xy), 1))
    def markings(g, m, B, lod):
        P = [box(116.6 + i * .95, -92, 117.05 + i * .95, -89) for i in range(24) if not 8.4 < i * .95 < 14] + [box(138.2, y, 138.3, y + 60) for y in (-85, -180)] + [box(135.1, y, 135.22, y + 3) for y in range(-200, 0, 9) if not -108 < y < -92]
        g.paint(m, B, W.MultiPolygon(P), (1, 1, 1))
    def water_edge(g, m, B, lod): pass
    def decks(g, m, B, lod): pass
    def barriers(g, m, cl, B, lod): pass

def stand_in():
    """Drawn, not photographed: grain of the right size and mean, so that joints and wear can be judged. Real scans carry far more."""
    from PIL import Image
    P = os.path.join(ROOT, "cache", "streets", "pack"); os.makedirs(P, exist_ok=True); n = 1024; g = np.random.default_rng(5); f = np.fft.fftfreq(n) * n; r = np.hypot(*np.meshgrid(f, f)); r[0, 0] = 1
    def noise(b, lo=1, hi=1e9): x = np.fft.ifft2(np.fft.fft2(g.standard_normal((n, n))) * np.where((r < lo) | (r > hi), 0, r ** -b)).real; return (x - x.mean()) / x.std()
    def put(s, i, lum, h, size, rough=.85):
        lum = np.clip(lum / lum.mean() * .18, .01, .9); sr = np.where(lum <= .0031308, lum * 12.92, 1.055 * lum ** (1 / 2.4) - .055); h = (h - h.min()) / np.ptp(h); k = n / size * .004
        gx, gy = (np.roll(h, 1, 1) - np.roll(h, -1, 1)) * k, (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * k; z = 1 / np.sqrt(1 + gx * gx + gy * gy); u = lambda a: (np.clip(a, 0, 1) * 255).astype(np.uint8)
        Image.fromarray(np.dstack([u(sr)] * 3 + [u(h)])).save(f"{P}/{s}_{i:02d}_ah.png"); Image.fromarray(np.dstack([u(gx * z * .5 + .5), u(gy * z * .5 + .5), u(np.full((n, n), rough)), u(.75 + .25 * h)])).save(f"{P}/{s}_{i:02d}_nra.png")
    for i in range(10):
        a, b = noise(.5, 12), noise(1.6, 3); broom = np.roll(noise(.3, 60).mean(0) * 9, 0)[None] * np.ones((n, 1)); put("pave", i, 1 + .10 * a + .10 * b + .03 * broom, a * .5 + broom * .8 + b, 1.6)
    for i in range(9): a = np.maximum(noise(.35, 90, 330), -.6); put("road", i, 1 + .24 * a + .08 * noise(1.4, 2), a, 3.)
    put("macro", 0, 1 + .16 * noise(1.5, 1), noise(1.5, 1), 30.)
    for i in range(5): put("decal", i, 1 + .1 * noise(1), noise(1), .8)

def build():
    g = Street(); m = g.tile_mesh(0, 0); far = g.tile_mesh(0, 0, lod=1); os.makedirs(OUT, exist_ok=True); g.tile_mesh(0, 0)
    from PIL import Image; sys.path.insert(0, os.path.join(ROOT, "Runtime", "nature")); import cover_mask; soft = U([g.cl[k] for k in ("median", "lawn")]); Image.fromarray(cover_mask.mask(256, 1024, lawn=[np.asarray(p.exterior.coords) * [1, -1] for p in W.polys(soft)], hard=[np.asarray(p.exterior.coords) * [1, -1] for p in W.polys(box(-9, -300, 300, 9).difference(soft)) if not p.interiors])).save(os.path.join(OUT, "lawn.png"))
    v = getattr(g, "verge_mesh", C.Mesh()); n = C.write_glb(os.path.join(OUT, "street.glb"), {"ground": m, "verge": v}); tri = {k: sum(len(p[1]) for p in v) for k, v in {**m.parts, **v.parts}.items()}
    print("near", n, tri, "far", far.tris()); return g, m, far

def check(g, m):
    bad = 0
    def ok(name, v, info=""):
        nonlocal bad; print("ok  " if v else "FAIL", name, info); bad += not v
    J = {**m.joined(), **g.verge_mesh.joined()}; P, F, N, uv, uv2 = J["pavement"][:5]; cr = lambda V, F: (lambda u, w: u[:, 0] * w[:, 1] - u[:, 1] * w[:, 0])(V[F[:, 1], :2] - V[F[:, 0], :2], V[F[:, 2], :2] - V[F[:, 0], :2]); area = lambda V, F: float(np.abs(cr(V, F)).sum() / 2)
    A = area(P, F); want = g.cl["pave"].difference(g.car.buffer(.10, quad_segs=2)).area; ok("pavement covers its ground once", abs(A - want) < .01 * want, (round(A, 1), round(want, 1)))
    b = uv2[F[:, 0], 1] == 1; t = F[b]; L = np.linalg.norm(P[t][:, [1, 2, 0], :2] - P[t][..., :2], axis=2); U_ = np.linalg.norm(uv[t][:, [1, 2, 0]] - uv[t], axis=2); k = L > .3
    ok("slabs beside the kerb are to scale (the outer row of a corner is squeezed by up to a third)", np.mean(np.abs(U_[k] / L[k] - 1) < .42) > .97, round(float(np.mean(np.abs(U_[k] / L[k] - 1) < .42)), 3)); share = area(P, t) / g.car.intersection(box(0, -256, 256, 0)).buffer(W.SLAB).difference(g.car.buffer(.10)).intersection(g.cl["pave"]).area; ok("the row beside the kerb has no holes", share > .97, round(share, 3))
    V, T, _, ku, k2 = J["kerb"][:5]; q = np.abs(k2[T[:, 0], 0]) < 1; drains = q.sum() / 8; ok("street drains stand on full kerbs", drains >= 2 and (k2[T[q]][..., 1] > .98).all(), drains)
    pts = V[np.abs(V[:, 2] - g.H(V[:, :2])) < .001][:, :2]; s = g.along(pts)[0]; i = np.abs(V[:, 2] - g.H(V[:, :2])) < .001; d = (ku[i, 0] - s) % W.STONES; d = np.minimum(d, W.STONES - d); ok("kerb joints are in step with the slabs", np.quantile(d, .99) < .02, round(float(np.quantile(d, .99)), 4))
    Q, _, _, vu, _, col = J["verge"][:6]; up = Q[:, 2] - g.H(Q[:, :2]) - g.kerb_h(Q[:, :2]); ok("turf stays between the stone and a hand's breadth above", up.min() > -.05 and up.max() < .12, (round(float(up.min()), 3), round(float(up.max()), 3)))
    on = shapely.distance(shapely.points(Q[:, :2]), g.car); lane = shapely.contains_xy(g.car, *Q[:, :2].T); ok("no turf on the road beyond the gutter", not (lane & (shapely.distance(shapely.points(Q[:, :2]), g.car.boundary) > .12)).any()); n = J["kerb"][2]; ok("kerb normals are whole", np.abs(np.linalg.norm(n, axis=1) - 1).max() < 1e-3)
    q = np.concatenate([J[k][0] for k in ("pavement", "grass") if k in J]); ok("nothing sticks out through the nose of a kerb", (shapely.distance(shapely.points(q[:, :2]), g.car) > .09).all(), round(float(shapely.distance(shapely.points(q[:, :2]), g.car).min()), 3))
    ok("no paving faces look down", (cr(P, F) > -1e-6).all()); return bad

if __name__ == "__main__":
    if "--stand-in" in sys.argv and not os.path.exists(os.path.join(ROOT, "cache", "streets", "pack", "road_08_ah.png")): stand_in()
    g, m, far = build(); sys.exit(check(g, m) > 0)
