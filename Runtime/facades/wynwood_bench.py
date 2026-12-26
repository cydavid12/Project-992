"""Test street for Runtime/places/miami/wynwood.py where the city itself cannot be built: invented lots on both sides of the real drive (km 17.72 to 18.28, NW 2nd Avenue), the real house factory, the real pack and shaders.

    python3 Runtime/facades/wynwood_bench.py [out: cache/wynbench]     then godot pack.gd and shot.gd, as bench/slice.sh does
Stand-ins, only for this test: ground, plaster, asphalt and shop-room textures are drawn by numpy (the scans of Poly Haven are not reachable everywhere); lots and heights are invented.
"""
import json
import math
import os
import sys

import numpy as np
from PIL import Image
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union
from shapely.strtree import STRtree

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
sys.path[:0] = [os.path.join(ROOT, "Runtime", "worldgen")]
import wg_buildings as B                                                   # noqa: E402
import wg_common as C                                                      # noqa: E402

KM = (17.72, 18.28)
Z = 4.4


class Ground:
    def __init__(s, D, car, land):
        s.D, s.car, s.land, s.urban, s.paved, s.links = D, car, land, land, Polygon(), []

    H = staticmethod(lambda q: np.full(len(np.atleast_2d(q)), Z) if np.ndim(q) > 1 else Z)
    kerb_h = staticmethod(lambda q: np.full(len(np.atleast_2d(q)), .15))


def noise(n, p, seed, sx=1.0, sy=1.0):
    g = np.random.default_rng(seed)
    f = np.hypot(np.fft.rfftfreq(n)[None] * n * sx, np.fft.fftfreq(n)[:, None] * n * sy)
    z = np.fft.irfft2(np.fft.rfft2(g.standard_normal((n, n))) * np.where(f > 1, 1 / np.maximum(f, 1) ** p, 0), (n, n))
    return np.argsort(np.argsort(z.ravel())).reshape(n, n) / (n * n - 1)


def textures(out):
    import wg_textures as T
    T.OUT = out
    os.makedirs(out, exist_ok=True)
    if os.path.exists(os.path.join(out, "shops_a.png")):
        return
    T.noise()
    for k, i in enumerate(T.SETS):
        n = 512
        a, b = noise(n, 1.0, k), noise(n, .35, k + 50)
        h = .55 * a + .45 * b
        c = np.clip(.665 + .10 * (h - .5) * (2.2 if i in ("asphalt", "gravel") else 1.1), 0, 1)
        r = np.clip(.75 + .2 * (b - .5), 0, 1)
        Image.fromarray((np.dstack([c, c * .995, c * .985, r]) * 255).astype(np.uint8), "RGBA").save(os.path.join(out, i + "_a.png"))
        gy, gx = np.gradient(noise(n, 1.3, k + 90) * 9)
        q = np.dstack([-gx, gy, np.ones((n, n))])
        q /= np.linalg.norm(q, axis=2, keepdims=True)
        Image.fromarray(((q * .5 + .5) * 255).astype(np.uint8), "RGB").save(os.path.join(out, i + "_n.png"))
    g = np.random.default_rng(3)                                           # shop rooms: shelves in perspective, dull colours
    S = Image.new("RGB", (4096, 3072))
    from PIL import ImageDraw
    d = ImageDraw.Draw(S)
    for k in range(12):
        x, y = k % 4 * 1024, k // 4 * 1024
        d.rectangle([x, y, x + 1023, y + 1023], fill=(150, 142, 130))
        d.rectangle([x, y + 700, x + 1023, y + 1023], fill=(96, 88, 80))
        for q in range(130):
            u, v = g.integers(120, 860), 250 + 90 * g.integers(0, 6)
            d.rectangle([x + u, y + v, x + u + g.integers(20, 60), y + v + 60], fill=tuple(int(t) for t in g.integers(40, 190, 3)))
    S.save(os.path.join(out, "shops_a.png"))
    fonts = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
    from PIL import ImageFont
    S = Image.new("RGB", (3072, 1024))
    d = ImageDraw.Draw(S)
    for k, name in enumerate(T.NAMES[:32]):
        x, y = k % 4 * 768, k // 4 * 128
        bg, fg = T.BOARD[(k * 5 + k // 8) % 8]
        d.rectangle([x, y, x + 768, y + 128], fill="#" + bg)
        d.text((x + 384, y + 64), name, font=ImageFont.truetype(fonts, 56), fill="#" + fg, anchor="mm")
    S.save(os.path.join(out, "signs_a.png"))


def city():
    D = C.district("miami")
    L = json.load(open(os.path.join(ROOT, "Runtime", "director", "paths", "miami.json")))["line"]
    p = np.array([(q[0], -q[2]) for q in L[int(KM[0] * 200):int(KM[1] * 200) + 1]])
    t = p[-1] - p[0]
    t = t / np.hypot(*t)
    n = np.array([t[1], -t[0]])                                            # right of the drive
    P = lambda s, u: p[0] + t * s + n * u
    long = float((p[-1] - p[0]) @ t)
    mid = -2.6                                                             # the road's middle lies left of our lane
    cross = [95.0, 235.0, 372.0, 500.0]
    car = unary_union([Polygon([P(-40, mid - 6.4), P(long + 40, mid - 6.4), P(long + 40, mid + 6.4), P(-40, mid + 6.4)])] + [Polygon([P(c - 4.5, -70), P(c + 4.5, -70), P(c + 4.5, 65), P(c - 4.5, 65)]) for c in cross])
    land = Polygon([P(-60, -90), P(long + 60, -90), P(long + 60, 90), P(-60, 90)])
    g = Ground(D, car, land)
    c = B.City.__new__(B.City)
    c.D, c.g, c.houses, c.roofs = D, g, [], {}
    c.streets = [LineString([P(-40, mid), P(long + 40, mid)])] + [LineString([P(q, -70), P(q, 65)]) for q in cross]
    c.stree = STRtree(c.streets)
    c.com = [("Northwest 2nd Avenue", c.streets[0])]
    c.ctree = STRtree(c.streets[:1])
    r = np.random.default_rng(12)
    k = 0
    for side in (1, -1):
        edge = mid + side * 6.4
        s = 2.0
        while s < long - 12:
            x = next((q for q in cross if s < q + 8 and s + 9 > q - 8), None)
            if x is not None:
                s = x + 8.0
                continue
            e = min([q - 8 for q in cross if q > s] + [long])
            w = min(float(r.uniform(13, 38)), e - s)
            if e - s - w < 8:
                w = e - s
            tall = r.random() < .16 and w > 18
            H = float(r.uniform(14, 27)) if tall else float(r.choice([r.uniform(4.6, 6.2), r.uniform(6.8, 8.4)], p=[.65, .35]))
            u0, dep = edge + side * (3.6 + (r.uniform(0, 1.2) if r.random() < .3 else 0)), float(r.uniform(16, 30))
            h = B.House()
            h.id, h.kind, h.src, h.data, h.part_of = "bench-%d" % k, "yes", "bench", {}, None
            h.poly = B.clean([tuple(P(a, b)) for a, b in ((s, u0), (s + w, u0), (s + w, u0 + side * dep), (s, u0 + side * dep))])
            k += 1
            h.r = C.rng(D["seed"], h.id, "house")
            h.near, h.area, h.z_min, h.H, h.floors, h.scan = True, h.poly.area, 0.0, H, None, None
            h.base, h.foot, h.c = Z + .15, Z - .6, np.array(h.poly.centroid.coords[0])
            h.zg = np.array([Z])
            h.above = []
            c.classify(h)
            c.houses.append(h)
            s += w + (0.0 if r.random() < .5 else float(r.uniform(6, 16)))
    c.tree = STRtree([h.poly for h in c.houses])
    return c, P, long, mid, cross


def ground(P, long, mid, cross):
    from wg_ground import ear
    m = C.Mesh()
    g = {}
    road = unary_union([Polygon([P(-40, mid - 6.4), P(long + 40, mid - 6.4), P(long + 40, mid + 6.4), P(-40, mid + 6.4)])] + [Polygon([P(c - 4.5, -70), P(c + 4.5, -70), P(c + 4.5, 65), P(c - 4.5, 65)]) for c in cross])
    walk = unary_union([road.buffer(3.6, join_style=2)]).difference(road)
    rest = Polygon([P(-60, -90), P(long + 60, -90), P(long + 60, 90), P(-60, 90)]).difference(road.buffer(3.6, join_style=2))
    for name, poly, z in (("asphalt", road, Z), ("pavement", walk, Z + .15), ("asphalt_lot", rest, Z + .14)):
        for q in getattr(poly, "geoms", [poly]):
            v, f = ear(q)
            m.add(name, np.c_[v, np.full(len(v), z)], f, n=np.tile([0, 0, 1.0], (len(v), 1)), uv=v, uv2=np.tile([0, 1.0], (len(v), 1)), col=np.ones(4))
            if name == "asphalt":
                for ring in [q.exterior, *q.interiors]:
                    a = np.asarray(ring.coords)[:, :2]
                    a, b = a[:-1], a[1:]
                    o = np.ones(len(a))
                    m.quads("kerb", np.stack([np.c_[b, Z * o], np.c_[a, Z * o], np.c_[a, (Z + .15) * o], np.c_[b, (Z + .15) * o]], 1))
    return m


class Props:
    """The two things wynwood.props needs of rt/streets' Props; the poles become plain round posts here."""

    def __init__(s, g):
        s.items, s.by, s.g, s.car = [], {}, g, g.car

    def ok(s, p, *a):
        return True

    def put(s, a, p, d, r, *b, **k):
        s.items.append((a, (float(p[0]), float(p[1]), Z + .15), math.atan2(-d[0], d[1]), [0] * 6))


def main():
    out = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "cache", "wynbench"))
    C.CACHE = out
    textures(os.path.join(out, "shared", "tex"))
    if not os.path.exists(os.path.join(out, "miami", "tex", "murals_a.png")):
        os.makedirs(os.path.join(out, "miami", "tex"), exist_ok=True)
        os.symlink(os.path.join(ROOT, "cache", "facades", "murals", "murals_a.png"), os.path.join(out, "miami", "tex", "murals_a.png"))
    c, P, long, mid, cross = city()
    W = B.own("miami").wynwood()
    pr = Props(c.g)
    sys.modules[__name__].INFO = {"utility_pole": 1}
    W.props(c.g, c, pr)
    T, rows = 256, []
    gm = ground(P, long, mid, cross)
    tiles = sorted({(math.floor(h.c[0] / T), math.floor(-h.c[1] / T)) for h in c.houses})
    for i, j in tiles:
        rec = dict(x=i, y=j, lods=[])
        for lod in range(3):
            m = C.Mesh()
            hs = [h for h in c.houses if (math.floor(h.c[0] / T), math.floor(-h.c[1] / T)) == (i, j)]
            for h in hs:
                m.merge(c.build(h, lod))
            W.tile(c, m, i, j, lod)
            for a, q, yaw, _ in pr.items:                                  # stand-in for the pole of rt/streets
                if (math.floor(q[0] / T), math.floor(-q[1] / T)) == (i, j):
                    d = np.array([-math.sin(yaw), math.cos(yaw)])
                    w = B.Wall(np.array(q[:2]) - .13 * np.array([d[1], -d[0]]), np.array(q[:2]) + .13 * np.array([d[1], -d[0]]), q[2])
                    w.box(m, "wyn_bits", 0, .26, -.3, 11.5, -.13, .13, C.srgb("5b4a3a"), "flrkt")
                    w.box(m, "wyn_bits", -1.07, 1.33, 10.94, 11.06, .02, .12, C.srgb("5b4a3a"), "flrtbk")
            nodes = {"houses": m}
            if (i, j) == tiles[0]:
                nodes["ground"] = gm
            f = "tile_%d_%d_lod%d" % (i, j, lod)
            n = C.write_glb(C.out("miami", "tiles", f + ".glb"), nodes, (i * T, -j * T, 0))
            json.dump({}, open(C.out("miami", "tiles", f + ".json"), "w"))
            rec["lods"].append(dict(file=f, level=lod, triangles=n, instances={}))
            print(f, len(hs), "houses", n, "triangles", {k: sum(len(q[1]) for q in v) for k, v in m.parts.items()})
        rows.append(rec)
    json.dump(dict(slug="miami", tile=T, origin=c.D["origin"], utc=-5, credits=[], network_md5="bench", tiles=rows), open(C.out("miami", "tiles.json"), "w"))
    kits = {}
    for h in c.houses:
        kits.setdefault("flats" if h.style == "masonry" and h.wyn["flat"] else h.wyn["kit"] if getattr(h, "wyn", None) else h.style, []).append(h.id)
    print({k: len(v) for k, v in kits.items()}, len(W.yards(c)), "yards", len(c.wyn_spans), "spans", len(W.plan(c)), "painted walls")
    cam = lambda s, u, z, s2, u2, z2: dict(eye=[*map(float, P(s, u)), Z + z], at=[*map(float, P(s2, u2)), Z + z2])
    shots = {"drive1": cam(60, 0, 2.3, 85, -.6, 2.4), "drive2": cam(255, 0, 2.3, 280, -.6, 2.4), "side_r": cam(150, -4, 1.9, 172, 14, 3.0), "side_l": cam(290, 0, 1.9, 312, -14, 3.0), "near": cam(268, 4.5, 1.7, 276, 12, 2.2)}
    json.dump(shots, open(os.path.join(out, "cams.json"), "w"))


if __name__ == "__main__":
    main()
