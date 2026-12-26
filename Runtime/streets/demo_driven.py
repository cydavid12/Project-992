"""Test scenes for the driven road (road_wg, paint_wg) made by the city's own code on two invented links, no map data: python3 demo_driven.py -> cache/streets/demo/driven_{street,causeway,deck}.glb + _wear.png.
street: two lanes each way, parking, lights at the far end (s 230), a plain map joint at 60 m. causeway: three lanes, shoulders, a slight bend. deck: the same road as a bridge."""
import math, os, sys, types
import numpy as np, shapely
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); sys.path[:0] = [HERE, os.path.join(ROOT, "Runtime", "worldgen")]
import lane_uv, wg_common as C, wg_ground as GR, wg_net as N, wg_tiles as T
from shapely.geometry import LineString, Point, box
from shapely.ops import unary_union
OUT = os.path.join(ROOT, "cache", "streets", "demo")
def link(name, pts, lanes, ul, ur, kind="primary", bridge=False):
    l = N.Link(); l.p, l.s = N.resample(pts, 2.); l.t = N.tangents(l.p); l.r = np.c_[l.t[:, 1], -l.t[:, 0]]; l.length = float(l.s[-1]); l.id = l.name = name; l.kind = kind; l.bridge = bridge; l.ways = [name]; l.oneway = all(x[2] == 1 for x in lanes); l.turn = None; l.urban = True
    l.ul, l.ur = np.full(len(l.s), ul), np.full(len(l.s), ur); l.prof = [(0., l.length, {"lanes": lanes, "n": len(lanes)}, False)]; l.poly = l.strip(l.ul, l.ur); return l
def scene(which):
    y0 = -8.; G = types.SimpleNamespace(seed=7, D={"slug": "bench"})
    if which == "street":
        L4 = [(-4.95, 3.3, -1), (-1.65, 3.3, -1), (1.65, 3.3, 1), (4.95, 3.3, 1)]
        G.links = [link("a", [[128, -250], [128, -190]], L4, -9, 9), link("b", [[128, -190], [128, -20]], L4, -9, 9), link("x", [[0, -8], [116, -8]], L4[1:3], -5.7, 5.7), link("y", [[140, -8], [256, -8]], L4[1:3], -5.7, 5.7), link("n", [[128, 4], [128, 60]], L4, -9, 9)]
        J = [dict(area=box(118, -15, 138, -1), arms=[dict(link=n, end=e, s_edge=s, incoming=2, control="signal") for n, e, s in (("b", 1, 168.), ("x", 1, 114.), ("y", 0, 2.), ("n", 0, 2.))], inner=[]), dict(area=Point(128, -190).buffer(1), arms=[dict(link="a", end=1, s_edge=58.8, incoming=2, control="none"), dict(link="b", end=0, s_edge=1.2, incoming=2, control="none")], inner=[])]
    else:
        x = np.linspace(0, 1, 60); G.links = [link("c", np.c_[128 + 14 * x ** 3, -254 + 250 * x], [(-3.95, 3.6, 1), (-.35, 3.6, 1), (3.25, 3.6, 1)], -6.6, 8.3, "trunk", which == "deck")]; J = []
    G.juncs = J; G.car = unary_union([l.poly for l in G.links] + [j["area"].buffer(1.) for j in J]).intersection(box(0, -256, 256, 0)); G.link = lambda i: next(l for l in G.links if l.id == i)
    T.G = G; W = T.wear(0, 0, 1024); W.save(os.path.join(OUT, f"driven_{which}_wear.png")); G.lane_dir = types.MethodType(GR.Ground.lane_dir, G); m = C.Mesh(); road = "asphalt" if which == "street" else "road_concrete"
    def lay(mat, g, z, **k):
        V = []                                                             # cut like the city's 8 m triangle lattice
        for c in shapely.STRtree(q := GR.lattice(g.bounds)).query(g, "intersects"):
            for p in GR.polys(shapely.intersection(q[c], g)): v, f = GR.ear(p); V.append(v[f].reshape(-1, 2))
        if not V: return
        v = np.concatenate(V); uv, uv2 = (v, None) if mat in ("kerb", "pavement", "grass") else lane_uv.ground(G, v)
        if which == "deck" and mat in (road, "paint"): a, w = lane_uv.on_link(G, G.links[0], v.reshape(-1, 3, 2)); uv = a.reshape(-1, 2); uv2 = np.tile([0., -1.], (len(v), 1)) * (1 + w.reshape(-1, 1))
        m.add(mat, np.c_[v, np.full(len(v), z)], np.arange(len(v)).reshape(-1, 3), uv=uv, uv2=uv2, **k)
    if which == "deck":                                                    # lane_dir and ground() know no bridges
        for l in G.links: l.bridge = False
    lay(road, G.car, 0.); W_, Y_ = (.78, .78, .74), (.80, .52, .06); P = lambda g, c=W_, w=.15: lay("paint", g.intersection(G.car), .01, col=(*c, 1 - w)); dash = lambda l, u, s0, s1, on, per: [P(l.strip(u - .06, u + .06, s, min(s + on, s1))) for s in np.arange(s0, s1, per)]
    if which == "street":
        for l in G.links[:2]:
            for u in (-3.3, 3.3): dash(l, u, 0, l.length - 24 if l.id == "b" else l.length, 3., 9.)
            for u in (-.13, .13): P(l.strip(u - .06, u + .06, 0, l.length - (6 if l.id == "b" else 0)), Y_, .2)
            for sd in (-1, 1):
                for s in np.arange(3, l.length - 14, 6.7): P(l.strip(*sorted((sd * 6.6, sd * 8.7)), s - .05, s + .05), W_, .25); P(l.strip(*sorted((sd * 6.55, sd * 6.65)), s - .45, s + .45), W_, .25)
        b = G.links[1]
        for u in (3.3,): P(b.strip(u - .06, u + .06, 146, 162))
        P(b.strip(.2, 6.6, 162.4, 163.), W_, .1); [P(b.strip(u, u + .6, 164.4, 167.4), W_, .2) for u in np.arange(-8.4, 8.4, 1.2)]
    else:
        l = G.links[0]
        for u in (-2.15, 1.45): dash(l, u, 0, l.length, 3.05, 12.2)
        P(l.strip(-5.75, -5.60, 0, l.length), Y_); P(l.strip(4.95, 5.10, 0, l.length))
    lay("kerb", G.car.buffer(.17, join_style=2).difference(G.car), .15); lay("pavement", G.car.buffer(3.5, join_style=2).difference(G.car.buffer(.17, join_style=2)), .15); lay("grass", box(-60, -320, 320, 60).difference(G.car.buffer(3.5, join_style=2)), .10)
    print(which, C.write_glb(os.path.join(OUT, f"driven_{which}.glb"), {"ground": m}))
if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for w in sys.argv[1:] or ("street", "causeway", "deck"): scene(w)
