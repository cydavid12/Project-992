"""Does the BUILT city hold together in the picture? Rays from the chase camera along the whole lap into the tiles as the app shows them: the level each tile has at that distance, the near and far twins of the
house cells, the hand-finished fronts and the far skyline. It asks the built files, not the plan of the builder.

    python3 Runtime/worldgen/wg_rays.py miami [--from <cache>] [--km 3.0,4.5] [--radius 1900] [--json out.json]     exit 1 when a fault is larger than 0.05 % of a picture
    python3 Runtime/worldgen/wg_rays.py miami --look 25.72,3.41 --out <folder>       pictures; faults red
    python3 Runtime/worldgen/wg_rays.py miami --stand [--json out.json]             furniture, plants, parked cars: in the air or sunk by more than 5 cm
Every 10 m, every 3 m in turns; the eye in the middle and at the left place of chase_camera.gd, late in turns as there. Faults:
  hole     a ray meets the sea level where there is land, or leaves the world below the horizon: missing ground, end of the world
  under    a ray meets the ground under a house: its foot stands in the air
  bed      the coarse land under everything shows: the ground above it is missing there, but there is no hole
  far      land beyond the tiles that are loaded (Presets: 900 to 2600 m) shows as water; not counted as a fault, the haze lies over it
  close    something stands less than 1.2 m before the eye
  inside   a ray goes through the back of a wall, roof, road or deck: the picture shows what lies behind it
Needs numpy numba embreex shapely scipy, the tiles (cache/worldgen/<slug>/tiles), the fronts (cache/facades/<slug>) and state.pkl.
"""
import argparse
import glob
import json
import math
import multiprocessing as mp
import os
import struct
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wg_common as C                                                      # noqa: E402

T = 256
FAR = (170.0, 620.0, 1500.0, 9000.0)                                       # godot/pack.gd
FAR_AT = 170.0
START = (0.0, 30.0, 380.0, 1200.0, 60.0, 0.0)                                         # nothing of a level stands nearer than this
CLEAR = {"paint", "grime", "rail_glass", "wyn_mesh", "wyn_wire", "glow", "shade", "lamp", "bulb", "neon", "sign", "leaf", "cloth", "rail", "gutter_paint"}      # glass and thin things
BOTH = {"awning", "verge", "shopart"}                                                 # drawn from both sides
GROUND = {"asphalt", "road_concrete", "asphalt_lot", "pavement", "plaza", "concrete_lot", "grass", "pitch", "dune", "sand", "pool", "ballast", "gutter", "kerb", "verge"}
TAN, ASPECT = math.tan(math.radians(27)), .625
LIMIT = 5e-4
S, MATS = {}, {"skyline": 0}


def skyline():
    """Towers and low houses of Runtime/skyline: triangles (n, 3, 3) and the tile that hides each."""
    import zlib
    b = open(os.path.join(C.ROOT, "Runtime", "skyline", "pack.bin"), "rb").read()
    ns, nb, tris, x0, y0, nx, ny, size = struct.unpack("<IIIiiIII", b[4:36])
    d = zlib.decompress(b[36:], -15) if b[36] & 15 != 8 else zlib.decompress(b[36:])
    at, V, H = 0, [], []
    for _ in range(ns):
        nv, ni = struct.unpack_from("<II", d, at)
        at += 8
        v = np.frombuffer(d, np.float32, nv * 3, at).reshape(-1, 3)
        c0 = np.frombuffer(d, np.float32, nv * 4, at + nv * 32).reshape(-1, 4)
        at += nv * 60
        f = np.frombuffer(d, np.int32, ni, at).reshape(-1, 3)
        at += ni * 4
        V.append(v[f][:, ::-1])                                            # the engine's front is clockwise
        on = c0[f[:, 0], 0] % 16 < 13.5                                    # lights and masts are cards
        V[-1], c = V[-1][on], c0[f[:, 0]][on, 2]
        i = np.floor(c / 1024)
        H.append(np.stack([i - 512, c - i * 1024 - 512], 1).astype(int))
    return np.concatenate(V), np.concatenate(H)


def load(slug, cache, keep):
    """Triangles of every level, each with a group (what appears and vanishes together) and flags."""
    from wg_check import read
    J = json.load(open(os.path.join(cache, "worldgen", slug, "tiles.json")))["tiles"]
    d = os.path.join(cache, "worldgen", slug, "tiles")
    lv = [[[], [], [], []] for _ in range(5)]                                  # triangles, group, flag: 1 ground, 2 both sides, 4 house
    groups, tiles = [], {}                                                 # group: (tile, level, 0 always 1 near 2 far, x, z, reach)

    def put(l, v, f, g, mat, house, bed=False):
        if mat in CLEAR or not len(f):
            return
        lv[l][0].append(v[f].astype(np.float32))
        lv[l][1].append(np.full(len(f), g, np.int32))
        lv[l][3].append(np.full(len(f), MATS.setdefault("bed" if bed else mat, len(MATS)), np.int16))
        lv[l][2].append(np.full(len(f), (mat in GROUND) | (mat in BOTH) << 1 | house << 2 | bed << 4, np.uint8))
    for t in J:
        i, j = t["x"], t["y"]
        if not keep((i, j)):
            continue
        tiles[i, j] = [(l["level"], bool(l.get("far_towers"))) for l in t["lods"]]
        for l in t["lods"]:
            f0 = os.path.join(d, l["file"] + ".glb")
            if not os.path.exists(f0):
                continue
            M, _ = read(f0)
            o = np.array([i * T, 0, j * T], np.float32)
            box, gid = {}, {}
            for (n, _), q in M.items():                                    # pack.gd _cells: the four twins of a cell share one box
                p = n.split("_")
                if p[0] == "houses" and len(p) > 1 and p[1].isdigit():
                    a = box.setdefault(p[1], [np.full(3, 1e9), np.full(3, -1e9), set()])
                    a[0], a[1] = np.minimum(a[0], q[0].min(0)), np.maximum(a[1], q[0].max(0))
                    a[2].add(p[2] if len(p) > 2 else "near")
            for (n, mat), (v, f, *_) in M.items():
                if n.endswith(("_body", "_plain")):
                    continue
                p, kind, c, where = n.split("_"), 0, (0, 0, 0), l["level"]
                if p[1:] and p[1] in box:
                    a = box[p[1]]
                    m, r = (a[0] + a[1]) / 2 + o, float(np.hypot(a[1][0] - a[0][0], a[1][2] - a[0][2])) / 2
                    c = (m[0], m[2], m[1], r + FAR_AT)
                    kind = 2 if p[-1] == "far" else 1 if "far" in a[2] else 0
                    if kind == 2:                                          # apart from the tiles of level 1: the same wall stands in both, and a ray returns one of two faces in one place
                        where = 4
                k = (n if kind else "", where)
                if k not in gid:
                    gid[k] = len(groups)
                    groups.append((i, j, l["level"], kind, *(c if len(c) == 4 else (0, 0, 0, 0))))
                put(where, v + o, f, gid[k], mat, p[0].startswith("houses"), n == "bed")
    for f in glob.glob(os.path.join(cache, "facades", slug, "*.json")):
        q = json.load(open(f))
        if "origin" not in q or tuple(q["tile"]) not in tiles:
            continue
        c, s = math.cos(q["yaw"]), math.sin(q["yaw"])
        R = np.array([[c, 0, -s], [0, 1, 0], [s, 0, c]])                   # rows times this: turned by yaw about up
        for l, _ in tiles[tuple(q["tile"])]:
            M, _ = read(f[:-5] + "_lod%d.glb" % l)
            g = len(groups)
            groups.append((*q["tile"], l, 0, 0, 0, 0, 0))
            for (n, mat), (v, t, *_) in M.items():
                put(l, v @ R + q["origin"], t, g, mat, True)
    return [[np.concatenate(x) if x else np.zeros((0, 3, 3) if n == 0 else 0, (np.float32, np.int32, np.uint8, np.int16)[n]) for n, x in enumerate(l)] for l in lv], np.array(groups, float), tiles


def land(slug, cache, G, K, step=1.0):
    """Two maps of 1 m: land that must have ground, and the inside of houses that stand on it (1.7 m in from the wall: the map is 1 m coarse)."""
    from PIL import Image, ImageDraw
    import shapely
    f = os.path.join(cache_out(slug), "rays_maps.npz")
    st = os.path.join(cache, "worldgen", slug, "state.pkl")
    if os.path.exists(f) and os.path.getmtime(f) > os.path.getmtime(st):
        z = np.load(f)
        return z["land"], z["house"], z["at"]
    b = G.box
    x0, y0, w, h = math.floor(b[0]), math.floor(b[1]), int(b[2] - b[0]), int(b[3] - b[1])
    a, c = Image.new("L", (w, h)), Image.new("L", (w, h))
    A, B = ImageDraw.Draw(a), ImageDraw.Draw(c)
    from wg_ground import polys

    def fill(D, p, v):
        for q in polys(p):
            D.polygon([(x - x0, y - y0) for x, y, *_ in q.exterior.coords], fill=v)
            for r in q.interiors:
                D.polygon([(x - x0, y - y0) for x, y, *_ in r.coords], fill=0)
    fill(A, G.shore.buffer(-1.5).intersection(shapely.box(*G.shore.bounds)), 1)
    f0 = os.path.join(C.HERE, "..", "facades", "replace_%s.json" % slug)
    fronts = set(json.load(open(f0))["skip"]) if os.path.exists(f0) else set()      # there the ground goes on under the house
    b = G.shore.bounds                                                     # beyond the map of the ground: land is where houses stand
    for h_ in K.houses:
        if not (b[0] - 5 < h_.c[0] < b[2] + 5 and b[1] - 5 < h_.c[1] < b[3] + 5) and not h_.z_min:
            fill(A, h_.poly.buffer(12), 1)
        if not h_.z_min and h_.style != "canopy" and h_.id not in fronts:
            fill(B, h_.poly.buffer(-1.7), 1)
    r = np.asarray(a).astype(bool), np.asarray(c).astype(bool), np.array([x0, y0])
    np.savez_compressed(f, land=r[0], house=r[1], at=r[2])
    return r


def cache_out(slug):
    d = os.path.join(C.ROOT, "cache", "worldgen", slug)
    os.makedirs(d, exist_ok=True)
    return d


def cameras(slug, km=None):
    """Eyes along the lap: (n, 3) in engine axes, heading, km, car place. Middle and left."""
    import wg_camera
    J = json.load(open(os.path.join(C.ROOT, "Runtime", "director", "paths", slug + ".json")))
    L = np.array(J["line"], float)
    L = np.vstack([L, L[:1]])
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(L[:, [0, 2]], axis=0).T))]
    q = np.arange(0, s[-1], .5)
    at = lambda t: np.stack([np.interp(t % s[-1], s, L[:, k]) for k in (0, 2, 1)], 1) * [1, -1, 1]      # east, north, up
    h = at(q + 1)[:, :2] - at(q - 1)[:, :2]
    h /= np.hypot(*h.T)[:, None]
    c, P = wg_camera.camera(), at(q)
    turn = np.abs(np.gradient(np.unwrap(np.arctan2(h[:, 1], h[:, 0])))) / .5 > 1 / 90
    use = np.zeros(len(q), bool)
    use[::20] = True
    use[::6] |= turn[::6]
    if km:
        use &= np.any([(q >= a * 1000) & (q <= b * 1000) for a, b in km], 0)
    O = []
    for side in (c["side"], 0.0):
        e = wg_camera.eyes(P, h, {**c, "side": side})
        aim = P + [0, 0, .95]
        v = aim - e
        O.append(np.c_[e, v / np.linalg.norm(v, axis=1)[:, None], q, P[:, :2]][use])
    O = np.stack(O, 1).reshape(-1, 9)
    return O


def trace(o, D, vis, two=True):
    """Nearest drawn hit and whether the ray went through the back of something first. -> distance, group, flag of the hit, distance of the first back, its group"""
    n = len(D)
    t, g, fl = np.full(n, 1e9), np.full(n, -1), np.zeros(n, np.uint8)
    bt, bg = np.full(n, 1e9), np.full(n, -1)
    ma = np.zeros((n, 2), np.int16)
    flat = np.hypot(D[:, 0], D[:, 2])
    for l in range(6):
        if S["scenes"][l] is None:
            continue
        N, gr, ff = S["norm"][l], S["group"][l], S["flag"][l]
        k = np.arange(n)
        s = np.full(n, START[l]) / np.maximum(flat, .2)
        for _ in range(60):
            r = S["scenes"][l].run((o + D[k] * s[k, None]).astype(np.float32), D[k].astype(np.float32), dists=np.full(len(k), 12000, np.float32), query="INTERSECT", output=True)
            p, dist = r["primID"], r["tfar"] + s[k]
            on = (p >= 0) & (dist < t[k])
            k, p, dist = k[on], p[on], dist[on]
            if not len(k):
                break
            see = vis[l][gr[p]] if l < 5 else vis[5][p]
            front = ((N[p] * D[k]).sum(1) < 0) | (ff[p] & 2 > 0)
            w = see & front
            t[k[w]], g[k[w]], fl[k[w]], ma[k[w], 0] = dist[w], gr[p[w]], ff[p[w]], S["mat"][l][p[w]]
            w = see & ~front & (dist < bt[k]) & (ff[p] & 8 == 0)
            bt[k[w]], bg[k[w]], ma[k[w], 1] = dist[w], gr[p[w]], S["mat"][l][p[w]]
            s[k] = dist + np.maximum(2e-3, dist * 2e-5)
            k = k[~(see & front)]
            if not len(k):
                break
    return t, g, fl, bt, bg, ma


def levels(car):
    """{tile: index of its level}, as core/streamer.gd chooses it."""
    out = {}
    for (i, j), l in S["tiles"].items():
        d = math.hypot(max(i * T - car[0], car[0] - (i + 1) * T, 0), max(j * T + car[1], -car[1] - (j + 1) * T, 0))
        if d <= S["radius"]:
            for lv, towers in l:
                if d <= FAR[lv]:
                    out[i, j] = (lv, towers)
                    break
    return out


def picture(c, n):
    """All faults of one eye: kind picture (rows from the top) and what was hit."""
    e, f = c[:3], c[3:6]
    o = np.array([e[0], e[2], -e[1]])
    a = np.array([f[0], f[2], -f[1]])
    r = np.cross(a, [0, 1, 0])
    r /= np.linalg.norm(r)
    u = np.cross(r, a)
    m = int(n * ASPECT)
    tan = S["tan"]
    zx, zy, zw = S.get("zoom") or (.5, .5, 1.0)
    U, W = np.meshgrid(((np.arange(n) + .5) / n * 2 - 1) * zw + 2 * zx - 1, (1 - (np.arange(m) + .5) / m * 2) * zw + 1 - 2 * zy)
    D = a + U.ravel()[:, None] * tan * r + W.ravel()[:, None] * tan * ASPECT * u
    D /= np.linalg.norm(D, axis=1)[:, None]
    lv = levels(c[7:9])
    G = S["groups"]
    want = np.full(S["ntile"], -1)
    tow = np.zeros(S["ntile"], bool)
    for k, (l, t) in lv.items():
        want[S["tid"][k]], tow[S["tid"][k]] = l, t
    ok = want[S["gt"]] == G[:, 2]
    dist = np.sqrt((G[:, 4] - o[0]) ** 2 + (G[:, 5] - o[2]) ** 2 + (G[:, 6] - o[1]) ** 2)
    ok &= (G[:, 3] == 0) | (G[:, 3] == 1) & (dist <= G[:, 7]) | (G[:, 3] == 2) & (dist > G[:, 7])
    st = S["skytile"]
    sky = np.where(st < 0, True, (want[st] < 0) | tow[st]) if len(st) else st
    t, g, fl, bt, bg, ma = trace(o, D, [ok] * 5 + [sky])
    kind = np.zeros(len(D), np.uint8)
    down = D[:, 1] < -1e-4
    ts = np.where(down, o[1] / np.maximum(-D[:, 1], 1e-9), 1e12)           # the sea lies at 0
    sea = ts < t
    P = o + D * np.where(sea, np.minimum(ts, 2e4), np.minimum(t, 2e4))[:, None]
    M, H, at = S["land"], S["house"], S["at"]
    x, y = np.floor(P[:, 0] - at[0]).astype(int), np.floor(-P[:, 2] - at[1]).astype(int)
    inn = (x >= 0) & (y >= 0) & (x < M.shape[1]) & (y < M.shape[0])
    x, y = np.where(inn, x, 0), np.where(inn, y, 0)
    car = np.hypot(P[:, 0] - c[7], P[:, 2] + c[8])
    kind[sea & down & inn & M[y, x]] = 1
    kind[(kind == 1) & (car >= S["radius"])] = 6
    kind[~sea & (fl & 16 > 0) & (t < 1e8)] = 5
    kind[~sea & (fl & 5 == 1) & (t < 1e8) & inn & H[y, x]] = 2
    k = (bt < np.minimum(t, ts) - .05) & (kind == 0)
    kind[k] = 3
    P[k] = o + D[k] * bt[k, None]
    k = np.minimum(t, bt) < 1.2
    if k.mean() > .004:                                                    # the eye stands in something, or brushes it
        kind[k] = 4
    g = np.where(kind == 3, bg, g)
    return kind.reshape(m, n), P.reshape(m, n, 3), g.reshape(m, n), t.reshape(m, n), fl.reshape(m, n), sea.reshape(m, n), np.where(kind == 3, ma[:, 1], np.where(kind == 1, -1, ma[:, 0])).reshape(m, n)


KINDS = ("", "hole", "under", "inside", "close", "bed", "far")


def work(ks):
    from scipy import ndimage
    out = []
    for i in ks:
        c = S["cams"][i]
        kind, P, g, *_, ma = picture(c, S["n"])
        for k in range(1, 7):
            q = kind == k
            if q.sum() < LIMIT * kind.size:
                continue
            lab, n = ndimage.label(q, np.ones((3, 3)))
            z = np.bincount(lab.ravel())
            for b in np.nonzero(z >= LIMIT * kind.size)[0]:
                if b:
                    w = lab == b
                    p = P[w]
                    p = p[np.abs(p - np.median(p, 0)).sum(1).argmin()]
                    r, col = np.nonzero(w)
                    gr = np.bincount(np.maximum(g[w], 0)).argmax()
                    G = S["groups"][gr] if g[w].max() >= 0 else [0] * 4
                    out.append((KINDS[k], float(c[6] / 1000), i % 2, float(z[b] / kind.size), *map(float, p), math.hypot(p[0] - c[7], p[2] + c[8]), float(col.mean() / kind.shape[1]), float(r.mean() / kind.shape[0]), int(G[2]), "%d_%d" % (G[0], G[1]), [*MATS][np.bincount(ma[w]).argmax()] if k != 1 else ""))
    return out


def prepare(a):
    from embreex import rtcore_scene
    from embreex.mesh_construction import TriangleMesh
    import pickle
    cache = a.src
    cams = cameras(a.slug, a.km)
    lo, hi = cams[:, 7:9].min(0) - a.radius, cams[:, 7:9].max(0) + a.radius
    near = lambda k: lo[0] - T < k[0] * T < hi[0] and lo[1] - T < -k[1] * T < hi[1] + T
    t = time.time()
    L, groups, tiles = load(a.slug, cache, near)
    print("%.1f M triangles, %d tiles, read in %d s" % (sum(len(l[0]) for l in L) / 1e6, len(tiles), time.time() - t), flush=True)
    sv, sh = skyline()
    tid = {k: i for i, k in enumerate(tiles)}
    st = np.array([tid.get((i, j), -1) for i, j in sh.tolist()])
    L.append([sv, np.full(len(sv), -1), np.full(len(sv), 12, np.uint8), np.zeros(len(sv), np.int16)])
    sc, no = [], []
    for v, *_ in L:
        n = np.cross(v[:, 1] - v[:, 0], v[:, 2] - v[:, 0])
        no.append(n)
        if not len(v):
            sc.append(None)
            continue
        q = rtcore_scene.EmbreeScene()
        TriangleMesh(q, v)
        q.run(np.array([[0, 50, 0]], np.float32), np.array([[0, -1, 0]], np.float32), query="INTERSECT", output=True)
        sc.append(q)
    G, K = a.state or pickle.load(open(os.path.join(cache, "worldgen", a.slug, "state.pkl"), "rb"))[1:]
    M = land(a.slug, cache, G, K)
    S.update(scenes=sc, keepv=[l[0] for l in L], norm=no, group=[l[1] for l in L], flag=[l[2] for l in L], mat=[l[3] for l in L], groups=groups, tiles=tiles, tid=tid, ntile=len(tid), gt=np.array([tid[int(g[0]), int(g[1])] for g in groups]),
             skytile=st, cams=cams, radius=a.radius, n=a.rays, tan=math.tan(math.radians(a.fov / 2)), land=M[0], house=M[1], at=M[2])
    print(len(cams), "eyes, prepared in %d s" % (time.time() - t), flush=True)


LOOSE = ("stud", "leaf_litter", "hump", "stone_ledge")                                     # lie on the road, a few millimetres


def stand(args):
    """What stands on the ground against the ground that is drawn there: {kind: number}, and the worst places."""
    cache, near = args.src, C.path_tiles(dict(slug=args.slug))
    P, name = [], []
    for f in glob.glob(os.path.join(cache, "worldgen", args.slug, "tiles", "tile_*_lod0.json")):
        i, j = map(int, os.path.basename(f).split("_")[1:3])
        for k, v in json.load(open(f)).items():
            if k != "plants":
                P += [(q[0] + i * T, q[1], q[2] + j * T) for q in v]
                name += [k[3:-2]] * len(v)
    q = []                                                                 # the plants of the packed world, as wg_nature.py, wg_clear.py and wg_settle.py left them
    for f in glob.glob(os.path.join(cache, "worlds", args.slug, "nature", "*_*.json")):
        i, j = map(int, os.path.basename(f)[:-5].split("_"))
        for k, v in json.load(open(f))["plants"].items():
            q += [(k, v[s] + i * T, -(v[s + 2] + j * T), v[s + 1]) for s in range(0, len(v), 7)]
    P += [(x[1], x[3], -x[2]) for x in q]
    name += ["plant " + x[0].split("|")[0] for x in q]
    f = os.path.join(cache, "worlds", args.slug, "cast.p9ca")
    if os.path.exists(f):
        b = open(f, "rb").read()
        n = struct.unpack("<I", b[4:8])[0]
        h = json.loads(b[8:8 + n])["arrays"]
        for k, w, st in (("bay_p", "parked car", 1), ("seat_p", "seat", 1), ("walk_p", "walker", 9), ("spot_p", "spot", 9)):
            v = np.frombuffer(b, np.float32, h[k][2], 8 + n + h[k][1]).reshape(-1, 3)[::st]
            P += v.tolist()
            name += [w] * len(v)
    P, name = np.array(P, float), np.array(name)
    on = np.array([(math.floor(x / T), math.floor(z / T)) in near for x, _, z in P])
    P, name = P[on], name[on]
    Q = S["cams"][1::2]
    from scipy.spatial import cKDTree
    d, at = cKDTree(Q[:, 7:9]).query(P[:, [0, 2]] * [1, -1])
    k = d < 170
    P, name, d, km = P[k], name[k], d[k], Q[at[k], 6] / 1000
    o = (P + [0, 1.0, 0]).astype(np.float32)
    s, gap, left = 0.0, np.full(len(P), 9.0), np.arange(len(P))
    keep = (S["groups"][:, 3] != 2) & (S["groups"][:, 2] == 0)
    for _ in range(12):
        r = S["scenes"][0].run(o[left], np.tile(np.array([[0, -1, 0]], np.float32), (len(left), 1)), dists=np.full(len(left), 60, np.float32), query="INTERSECT", output=True)
        p = r["primID"]
        hit = p >= 0
        left, p, t = left[hit], p[hit], r["tfar"][hit]
        y = o[left, 1] - t
        good = (S["norm"][0][p][:, 1] > 0) & (S["flag"][0][p] & 20 == 0) & keep[S["group"][0][p]]
        gap[left[good]] = P[left[good], 1] - y[good]
        o[left, 1] = y - 1e-3
        left = left[~good]
        if not len(left):
            break
    # which of the faulty ones does the camera see? From three eyes that have it ahead of them
    E, seen = S["cams"], np.zeros(len(P), bool)
    look = np.nonzero(np.abs(gap) > .05)[0]
    tree = cKDTree(E[:, 7:9])
    for i in look:
        w = np.array(tree.query_ball_point(P[i, [0, 2]] * [1, -1], 120))
        if not len(w):
            continue
        v = P[i, [0, 2]] * [1, -1] - E[w, :2]
        r = np.hypot(*v.T)
        w, r = w[(v * E[w, 3:5]).sum(1) > .86 * r], r[(v * E[w, 3:5]).sum(1) > .86 * r]
        w = w[np.argsort(r)][::max(1, len(w) // 5)][:6]
        if not len(w):
            continue
        a = E[w][:, [0, 2, 1]] * [1, 1, -1]
        b = P[i] + [0, .3, 0] - a
        r = np.linalg.norm(b, axis=1)
        hit = S["scenes"][0].run(a.astype(np.float32), (b / r[:, None]).astype(np.float32), dists=(r - .4).astype(np.float32), query="OCCLUDED")
        seen[i] = (np.asarray(hit) < 0).any()
    gap[~seen & (np.abs(gap) > .05)] = np.nan                              # hidden: nobody's fault
    print("%d of %d things off the ground are behind walls" % ((~seen[look]).sum(), len(look)))
    gap = np.where(np.isnan(gap), 0.0, gap)
    rows = {}
    for n in np.unique(name):
        k = name == n
        if n.startswith(LOOSE):
            continue
        g = gap[k]
        rows[n] = [int(k.sum()), int((g > .05).sum()), int((g > 8).sum()), int((g < -.05).sum()), round(float(np.median(g)), 3)]
    tot = [sum(r[i] for r in rows.values()) for i in range(4)]
    print("within 170 m of the drive: %d things, %d in the air by more than 5 cm (of them %d over no ground at all), %d sunk by more than 5 cm" % tuple(tot))
    for n, r in sorted(rows.items(), key=lambda q: -q[1][1] - q[1][3]):
        if r[1] + r[3]:
            print("  %-28s of %5d: air %4d (no ground %4d) sunk %4d, median %.3f" % (n, *r))
    bad = np.nonzero((np.abs(gap) > .05) & ~np.array([n.startswith(LOOSE) for n in name]))[0]
    bad = bad[np.argsort(d[bad])]
    out = [dict(what=str(name[i]), km=round(float(km[i]), 3), from_drive=round(float(d[i]), 1), at=P[i].round(2).tolist(), gap=round(float(gap[i]), 2)) for i in bad]
    if args.json:
        json.dump(dict(total=tot, kinds=rows, places=out), open(args.json, "w"), indent=0)
    return out


def draw(kind, P, g, t, fl, sea, ma, f):
    from PIL import Image
    c = np.full((*kind.shape, 3), (225, 235, 250), float)
    hit = (t < 1e8) & ~sea
    c[sea] = (95, 135, 175)
    gr = np.where(g >= 0, g, 0)
    c[hit] = np.stack([150 + gr * 37 % 70, 140 + gr * 53 % 70, 130 + gr * 71 % 70], -1)[hit]
    w = hit & (fl & 1 > 0)
    c[w] = (120, 135, 105)
    chk = (np.floor(P[..., 0] / 4) + np.floor(P[..., 2] / 4) + np.floor(P[..., 1] / 3)) % 2
    c *= (.9 + .1 * chk)[..., None]
    fog = np.clip(np.where(hit, t, 0) / 2500, 0, .6)[..., None]
    c = c * (1 - fog) + np.array([225, 235, 250]) * fog
    for k, q in ((1, (255, 0, 0)), (2, (255, 0, 220)), (3, (255, 140, 0)), (4, (120, 0, 160)), (5, (200, 60, 60)), (6, (70, 100, 200))):
        c[kind == k] = q
    Image.fromarray(c.clip(0, 255).astype(np.uint8)).save(f)


def main(argv=None, state=None):
    p = argparse.ArgumentParser()
    p.add_argument("slug")
    p.add_argument("--from", dest="src", default=os.path.join(C.ROOT, "cache"))
    p.add_argument("--km")
    p.add_argument("--radius", type=float, default=1900)
    p.add_argument("--rays", type=int, default=320)
    p.add_argument("--fov", type=float, default=54)
    p.add_argument("--jobs", type=int, default=4)
    p.add_argument("--json")
    p.add_argument("--look")
    p.add_argument("--out", default=".")
    p.add_argument("--zoom", help="right,down,width: a part of the picture, shares of 1")
    p.add_argument("--stand", action="store_true")
    a = p.parse_args(argv)
    a.state = state
    looks = [float(x) for x in a.look.split(",")] if a.look else []
    a.km = [(x - .012, x + .012) for x in looks] or ([tuple(map(float, a.km.split(",")))] if a.km else None)
    prepare(a)
    if a.stand:
        for r in stand(a)[:40]:
            print(r)
        return 0
    if looks:
        S["zoom"] = [float(v) for v in a.zoom.split(",")] if a.zoom else None
        for x in looks:
            i = int(np.abs(S["cams"][::2, 6] - x * 1000).argmin()) * 2
            f = os.path.join(a.out, "km%05.2f.png" % x)
            r = picture(S["cams"][i], 960)
            draw(*r, f)
            print(f, *["%s %.2f %%" % (KINDS[k], 100 * (r[0] == k).mean()) for k in range(1, 7)])
        return 0
    t, n = time.time(), len(S["cams"])
    F = []
    parts = [range(i, min(i + 24, n)) for i in range(0, n, 24)]
    with mp.get_context("fork").Pool(a.jobs) as pool:
        for k, r in enumerate(pool.imap_unordered(work, parts)):
            F += r
            if k % 40 == 0:
                print(k, "of", len(parts), "%d s" % (time.time() - t), len(F), flush=True)
    F.sort(key=lambda f: -f[3])
    by = {}
    for f in F:                                                            # one place in the city, however many pictures show it
        by.setdefault((f[0], round(f[4] / 40), round(f[6] / 40)), []).append(f)
    R = [dict(kind=k[0], share=round(100 * v[0][3], 3), km=round(v[0][1], 3), pictures=len(v), at=[round(x, 1) for x in v[0][4:7]], metres=round(v[0][7]), screen=[round(v[0][8], 2), round(v[0][9], 2)], level=v[0][10], tile=v[0][11], mat=v[0][12]) for k, v in by.items()]
    R.sort(key=lambda r: -r["share"])
    J = dict(slug=a.slug, eyes=n, faults={k: sum(r["kind"] == k for r in R) for k in KINDS[1:]}, pictures_with_faults=len({(f[1], f[2]) for f in F if f[0] != "far"}), places=R)
    if a.json:
        json.dump(J, open(a.json, "w"), indent=0)
    print({k: v for k, v in J.items() if k != "places"})
    R = [r for r in R if r["kind"] != "far"]
    for r in R[:40]:
        print(r)
    return 1 if R else 0


if __name__ == "__main__":
    sys.exit(main())
