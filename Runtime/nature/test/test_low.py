"""python3 Runtime/nature/test/test_low.py : low plants on an invented block (no downloads, no city): meshes are sound, nothing low stands on a road or in a house, beds keep the lawn out."""
import os, sys
import numpy as np, shapely
from shapely.geometry import box, LineString, Point
H = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path[:0] = [H, os.path.join(H, "..", "..", "World"), os.path.join(H, "..", "worldgen")]
import low, cover_mask as cm, place
def block():
    """One 256 m tile: street with median, pavements, eight houses with lawns, a park."""
    class O: pass
    G, K = O(), O(); X0, Y1 = 0, 0; road = shapely.union_all([box(100, -256, 107, 0), box(111, -256, 118, 0), box(0, -132, 256, -124)]); med = box(107, -256, 111, 0).difference(box(0, -136, 256, -120)); pave = shapely.union_all([box(97, -256, 100, 0), box(118, -256, 122.5, 0)]).difference(road)
    H_ = [box(x, y, x + 18, y + 26) for x in (66, 122.5, 170) for y in (-40, -80, -118, -180, -240)]; hs = shapely.union_all(H_); park = box(0, -256, 55, 0).difference(road); lawn = box(55, -256, 256, 0).difference(shapely.union_all([road, med, pave, hs]))
    class Hs:
        def __init__(s, p): s.poly = p
    K.houses = [Hs(p) for p in H_]; K.tree = shapely.STRtree(H_); c = dict(road=road, median=med, pave=pave, lawn=lawn, grass=park)
    G.classes = lambda B: {k: v.intersection(B) for k, v in c.items()}; G.H = lambda p: np.zeros(len(p)); G.kerb_h = lambda p: np.full(len(p), .12); G.car = road; G.main = road; G.urban = box(-99, -400, 400, 99); G.links = []; G.juncs = []; G.commercial = box(120, -120, 256, 0); shapely.prepare(G.car); return G, K, hs, med
def test_meshes():
    for n, f in low.BUILD.items():
        for v in range(4):
            T = [];
            for l in range(3):
                m = f(n, v, l); A = m.arrays(); assert np.isfinite(A["v"]).all() and np.isfinite(A["uv"]).all(), (n, v, l); T.append(m.tris()); assert A["v"][:, 2].min() > -.35, (n, "deep")
                if getattr(m, "own", None): vn = np.zeros((len(A["v"]), 3)); ao = np.full(len(vn), -1.); op = np.zeros((len(vn), 4)); low.dress(m, vn, ao, op); k = ao >= 0; assert np.allclose(np.linalg.norm(vn[k], axis=1), 1, atol=1e-3) and (ao[k] <= 1).all(), (n, v, l)
            assert T[0] > 2 * T[1] and T[1] > 1.4 * T[2] and T[0] < 2000 and T[2] < 200, (n, T)
    ends = [np.sort(np.round((lambda a: a[np.abs(a[:, 0] - .51) < 1e-6][:, 1:])(low.hedge("hedge", v, 1).arrays()["v"].astype(float)), 3), 0) for v in range(4)]; assert all(e.shape == ends[0].shape and np.allclose(e, ends[0], atol=2e-3) for e in ends), "hedge modules do not join"
def test_places():
    G, K, hs, med = block(); place.G, place.K = G, K; place.VAR = {}; t = place.Tile(0, 0); t.tufts(); n = {}
    for k, v in t.P.items():
        for i in range(0, len(v), 7): p = Point(v[i], -v[i + 2]); s = k.split("|")[0]; n[s] = n.get(s, 0) + 1; assert not G.car.contains(p) and not hs.contains(p), k; assert G.car.distance(p) >= .44, (k, "in the kerb")
    print(n); assert n.get("hedge", 0) > 60 and sum(v for k, v in n.items() if k.startswith("bed_")) > 60 and n.get("potted", 0) > 1
    m = cm.mask(256, 1024, lawn=[[[x, -y] for x, y in box(0, -256, 55, 0).exterior.coords]], beds=[[[x, -y] for x, y in box(10, -20, 14, -10).exterior.coords]]); assert m[60, 48, 0] == cm.BED and m[60, 100, 0] == 255 and m[60, 48, 1] > 100          # soil is no hard edge
    b = shapely.union_all(t.beds); on = [Point(v[i], -v[i + 2]) for k, v in t.P.items() if k.startswith("bed_") for i in range(0, len(v), 7)]; assert np.mean([b.buffer(.2).contains(p) for p in on]) > .95; return t
if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"): f(); print(k, "ok")
