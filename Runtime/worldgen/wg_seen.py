"""What the chase camera can see along the set path: Runtime/worldgen/seen_<slug>.json, used by wg_tiles.py and by every other track. Format: API.md, "Visibility list".

    python3 Runtime/worldgen/wg_seen.py miami            about 10 minutes on 4 cores; needs numpy numba embreex shapely and the prepared district (wg_state)
    python3 Runtime/worldgen/wg_seen.py miami --plants    only the plants, into the existing list (after wg_nature.py place; 3 minutes)
    python3 Runtime/worldgen/wg_seen.py miami --look 25,410,980   pictures of what the rays hit at these samples -> cache/worldgen/<slug>/seen_<n>.png
Every 10 m of the drive, every 3 m in turns, from four places round the eye of the chase camera (VIEWS; place, height and lag in turns from wg_camera.py), a grid of rays (one per 0.075 degree, half as many for the three others) is shot into walls, roofs, ground and bridge decks.
Plants, furniture, cars and railings do not hide anything. The picture is 54 degrees wide and 16:10; 10.5 degrees more on every side count as seen, without a share, for the camera's swing in bends. Houses hide 0.5 m less than their height, those with a hand-finished front 3 m less.
Road heights come from this factory (decks and ground), never from the path file. Trees (rt/nature) are tested by points of their crown.
"""
import argparse
import glob
import json
import math
import multiprocessing as mp
import os
import sys
import time

import numba
import numpy as np
import shapely

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wg_common as C                                                      # noqa: E402

CELL = 16
STEP, SIDE, MARGIN = 10.0, 1.7, 10.5
VIEWS = ((0.0, 0.0), (-1.7, 0.0), (-1.7, 1.4), (1.0, -.4))                  # metres right of the car's line, above the camera's height
TAN = math.tan(math.radians(27))
ASPECT = .625
PITCH = math.atan2(1.75 - .95, 9.6)
FAR = 9000.0
S = None                                                                   # the scene, shared with the worker processes


def road_heights(G, line):
    """Height of the driven surface along the path: of the ground and all decks at a point, the one that continues the drive, not the flyover above it. -> (z, on a deck)"""
    from shapely.geometry import LineString, Point
    xy = np.c_[line[:, 0], -line[:, 2]]
    tree = shapely.STRtree([l.poly for l in G.bridges])
    z, on, prev = [], [], None
    for p in xy:
        c = [(float(G.H(p)), False)]
        for i in tree.query(Point(p), predicate="within"):
            l = G.bridges[i]
            c.append((float(np.interp(LineString(l.p).project(Point(p)), l.s, l.z)), True))
        if prev is None:
            prev = c[0][0]
        d = [q for q in c if q[1] and abs(q[0] - prev) < 1.2] or [min(c, key=lambda q: abs(q[0] - prev))]
        q = min(d, key=lambda q: abs(q[0] - prev))
        z.append(q[0])
        on.append(q[1])
        prev = q[0]
    return np.array(z), np.array(on)


def scene(G, K):
    """All occluders as triangles with an id: walls (house edge), roofs, decks; ground and water apart by position."""
    from wg_ground import ear
    V, I = [], []
    try:
        fronts = set(json.load(open(os.path.join(C.HERE, "..", "facades", "replace_%s.json" % G.D["slug"])))["skip"])
    except OSError:
        fronts = set()
    wall0 = np.zeros(len(K.houses) + 1, int)
    walls = []
    for k, h in enumerate(K.houses):
        q = np.asarray(h.poly.exterior.coords)[:-1, :2]
        wall0[k + 1] = wall0[k] + len(q)
        walls.append(q)
    nw = wall0[-1]
    for k, h in enumerate(K.houses):
        a = walls[k]
        b = np.roll(a, -1, 0)
        top = h.roof_z + h.par
        if not h.z_min and h.style != "canopy" and top - h.base > 5:
            top -= 3.0 if h.id in fronts else .5
        o = np.ones(len(a))
        z = h.roof_z
        if h.style == "canopy":
            z = h.base + max(2.5, h.H - .35) + .3
            top, bot = z, z - .3
        else:
            bot = h.foot
        A, B, B2, A2 = np.c_[a, bot * o], np.c_[b, bot * o], np.c_[b, top * o], np.c_[a, top * o]
        V += [np.stack([A, B, B2], 1), np.stack([A, B2, A2], 1)]
        I += [np.arange(wall0[k], wall0[k + 1])] * 2
        v, f = ear(h.poly)
        V.append(np.c_[v, np.full(len(v), z)][f])
        I.append(np.full(len(f), nw + k))
    n = nw + len(K.houses)
    m = C.Mesh()
    b = G.box
    G.decks(m, shapely.box(b[0] - 500, b[1] - 500, b[2] + 500, b[3] + 500), 1)
    for v, f, *_ in m.joined().values():
        V.append(v[f])
        I.append(np.full(len(f), n))                                       # decks: cell from the point that was hit
    g = 8.0
    x, y = np.arange(math.floor(b[0] / g) * g, b[2] + g, g), np.arange(math.floor(b[1] / g) * g, b[3] + g, g)
    X, Y = np.meshgrid(x, y)
    q = np.stack([X.ravel(), Y.ravel()], 1)
    z = G.H(q) - .12
    low = shapely.contains_xy(G.low.buffer(2), q[:, 0], q[:, 1]) if not G.low.is_empty else np.zeros(len(q), bool)
    z[low] -= .7
    land = shapely.contains_xy(G.shore.buffer(4), q[:, 0], q[:, 1])
    N, M = X.shape
    r, c = np.meshgrid(np.arange(N - 1), np.arange(M - 1), indexing="ij")
    p00 = (r * M + c).ravel()
    F = np.concatenate([np.stack([p00, p00 + 1, p00 + M + 1], 1), np.stack([p00, p00 + M + 1, p00 + M], 1)])
    F = F[land[F].any(1)]
    V.append(np.c_[q, z][F])
    I.append(np.full(len(F), n + 1))
    w = 20000.0
    V.append(np.array([[[-w, -w, 0], [w, -w, 0], [w, w, 0]], [[-w, -w, 0], [w, w, 0], [-w, w, 0]]], float))
    I.append(np.full(2, n + 2))                                            # open water
    return np.concatenate(V).astype(np.float32), np.concatenate(I).astype(np.int64), wall0


@numba.njit(cache=True)
def count(prim, tfar, ids, D, ox, oy, inside, ndeck, x0, y0, nx, ny, w, share, near, far):
    """Adds one picture to share (rays), near and far (metres) per object. Objects: walls, roofs, then deck cells, then ground cells, then water."""
    for k in range(len(prim)):
        p = prim[k]
        if p < 0:
            continue
        i = ids[p]
        d = tfar[k]
        if i >= ndeck:
            cx, cy = int(math.floor((ox + D[k, 0] * d) / 16.0)) - x0, int(math.floor((oy + D[k, 1] * d) / 16.0)) - y0
            if i == ndeck + 2:
                i = ndeck + 2 * nx * ny
            elif cx < 0 or cy < 0 or cx >= nx or cy >= ny:
                continue
            else:
                i = ndeck + (i - ndeck) * nx * ny + cy * nx + cx
        if inside[k]:
            share[i] += w
        if d < near[i]:
            near[i] = d
        if d > far[i]:
            far[i] = d


def rays(n):
    """Directions in the car's frame (right, ahead, up), and which of them lie in the picture. n = rays across 54 degrees."""
    px = 2 * TAN / n
    m = MARGIN
    tx, ty = math.tan(math.radians(27 + m)), math.tan(math.atan(TAN * ASPECT) + math.radians(m))
    u, v = np.arange(-tx, tx, px) + px / 2, np.arange(-ty, ty, px) + px / 2
    U, W = np.meshgrid(u, v)
    U, W = U.ravel(), W.ravel()
    c, s = math.cos(PITCH), math.sin(PITCH)
    d = np.stack([U, c + W * s, -s + W * c], 1)
    return d / np.linalg.norm(d, axis=1, keepdims=True), (np.abs(U) <= TAN) & (np.abs(W) <= TAN * ASPECT), (len(v), len(u))


def eye(i, view=0):
    e, h = S["eyes"][view][i], S["late"][view][i]
    return S["s"][i], e, h, np.array([h[1], -h[0]])


def shoot(o, D):
    q = S["scene"].run(np.broadcast_to(o.astype(np.float32), D.shape).copy(), D.astype(np.float32), dists=np.full(len(D), FAR, np.float32), query="INTERSECT", output=True)
    return q["primID"], q["tfar"]


def points(o, h, r, P, reach):
    """Which of the points P (n, k, 3) are free to the eye and inside the widened picture: (n,) any, distance."""
    v = P[:, 0, :2] - o[:2]
    d = np.hypot(*v.T)
    a = v @ h
    ok = (d < reach) & (a > 1) & (np.abs(v @ r) < a * math.tan(math.radians(27 + MARGIN)) + 6)
    j = np.nonzero(ok)[0]
    seen = np.zeros(len(P), bool)
    if len(j):
        w = P[j].reshape(-1, 3) - o
        L = np.linalg.norm(w, axis=1)
        D = (w / L[:, None]).astype(np.float32)
        t = S["scene"].run(np.broadcast_to(o.astype(np.float32), D.shape).copy(), D, dists=np.maximum(L - .15, .1).astype(np.float32), query="OCCLUDED")
        t = np.asarray(t)
        seen[j] = (t < 0).reshape(len(j), -1).any(1)
    return seen, d


def work(part):
    n = S["ndeck"] + 2 * S["nx"] * S["ny"] + 1
    big, mx, su = np.zeros(n, np.float32), np.zeros(n, np.float32), np.zeros(n, np.float64)
    near, far, first, last = np.full(n, 1e9), np.zeros(n), np.full(n, 1e9), np.full(n, -1.)
    NP = len(S["plants"])
    q = {k: np.zeros(NP, np.float32) for k in ("mx", "su")}
    pn, pa, pb = np.full(NP, 1e9), np.full(NP, 1e9), np.full(NP, -1.)
    R = np.full(len(S["roofs"]), 1e9)
    full, half = rays(720), rays(360)
    frame = (2 * TAN) ** 2 * ASPECT
    for i in part:
        for side in range(len(VIEWS)):
            s, o, h, r = eye(i, side)
            f, d = points(o, h, r, S["plants"], 1500) if NP else (None, None)
            if NP:
                sh = np.minimum(S["size"][f] / np.maximum(d[f], 3) ** 2 / frame, 1)
                q["mx"][f] = np.maximum(q["mx"][f], sh)
                if side == 0 and S["main"][i]:
                    q["su"][f] += sh
                pn[f], pa[f], pb[f] = np.minimum(pn[f], d[f]), np.minimum(pa[f], s), np.maximum(pb[f], s)
            if S["only_plants"]:
                continue
            d0, inside, _ = full if side == 0 else half
            D = np.empty_like(d0)
            D[:, 0], D[:, 1], D[:, 2] = d0[:, 0] * r[0] + d0[:, 1] * h[0], d0[:, 0] * r[1] + d0[:, 1] * h[1], d0[:, 2]
            prim, t = shoot(o, D)
            big[:] = 0
            a, b = np.full(n, 1e9), np.zeros(n)
            count(prim, t, S["ids"], D, o[0], o[1], inside, S["ndeck"], S["x0"], S["y0"], S["nx"], S["ny"], 1 / inside.sum(), big, a, b)
            k = np.nonzero(a < 1e9)[0]
            mx[k] = np.maximum(mx[k], big[k])
            if side == 0 and S["main"][i]:
                su[k] += big[k]
            near[k], far[k] = np.minimum(near[k], a[k]), np.maximum(far[k], b[k])
            first[k], last[k] = np.minimum(first[k], s), np.maximum(last[k], s)
            f, d = points(o, h, r, S["roofs"], 2500)
            R[f] = np.minimum(R[f], d[f])
    return mx, su, near, far, first, last, R, q["mx"], q["su"], pn, pa, pb


def plants_of(slug):
    """All plants of rt/nature as wg_nature.py keeps them: (rows, points of the crown, visible area)."""
    import wg_nature
    rows = wg_nature.rows(slug)
    if not rows:
        return [], np.zeros((0, 4, 3)), np.zeros(0)
    sp = wg_nature.sizes()
    P, A = [], []
    for name, x, y, z, k in rows:
        H, W = sp.get(name.split("|")[0], (2., 1.))
        H, W = H * k, W * k
        P.append([[x, y, z + H * .95], [x, y, z + H * .5], [x - W * .6, y, z + H * .75], [x + W * .6, y, z + H * .75]])
        A.append(H * W * 1.2)
    return rows, np.array(P), np.array(A)


def prepare(slug, step=STEP):
    global S
    import wg_state
    from embreex import rtcore_scene
    from embreex.mesh_construction import TriangleMesh
    G, K = wg_state.load(slug)
    J = json.load(open(os.path.join(C.ROOT, G.D.get("path") or "Runtime/director/paths/%s.json" % slug)))
    L = np.array(J["line"], float)
    z, deck = road_heights(G, L)
    z = np.convolve(np.pad(z, 2, mode="edge"), np.ones(5) / 5, "valid")
    P = np.c_[L[:, 0], -L[:, 2], z]
    if J.get("closed"):
        P = np.vstack([P, P[:1]])
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(P[:, :2], axis=0).T))]
    import wg_camera
    at = lambda t: np.stack([np.interp(t % s[-1] if J.get("closed") else np.clip(t, 0, s[-1]), s, P[:, k]) for k in range(3)], 1)
    fine = np.arange(0, s[-1], .5)
    h = at(fine + 1)[:, :2] - at(fine - 1)[:, :2]
    h /= np.hypot(*h.T)[:, None]
    p = at(fine)
    cam = wg_camera.camera()
    bend = np.abs(np.gradient(np.unwrap(np.arctan2(h[:, 1], h[:, 0])))) / .5 > 1 / 90
    use, main = np.zeros(len(fine), bool), np.zeros(len(fine), bool)
    main[::int(step * 2)] = True
    use[::6] = bend[::6]
    use |= main
    eyes, late = [], []
    for side, up in VIEWS:
        e = wg_camera.eyes(p, h, {**cam, "side": side, "height": cam["height"] + up})
        d = p[:, :2] - e[:, :2]
        eyes.append(e[use]); late.append((d / np.hypot(*d.T)[:, None])[use])
    q = fine[use]
    V, ids, wall0 = scene(G, K)
    sc = rtcore_scene.EmbreeScene()
    TriangleMesh(sc, V)
    b = G.box
    x0, y0 = math.floor(b[0] / CELL) - 1, math.floor(b[1] / CELL) - 1
    roofs = []
    for o in K.houses:                                                     # what stands on the roof, or the ridge of a tiled one
        c, e = np.asarray(o.poly.centroid.coords)[0], np.asarray(o.poly.exterior.coords)[:-1, :2]
        up = o.roof_z + (2.6 if not o.pitched else .42 * min(8, math.sqrt(o.area) / 2))
        e = e[np.linspace(0, len(e) - 1, 3).astype(int)] * .7 + c * .3
        roofs.append([[*p, up] for p in (c, *e)])
    rows, pp, size = plants_of(slug)
    S = dict(scene=sc, mesh=V, ids=ids, ndeck=int(wall0[-1]) + len(K.houses), wall0=wall0, x0=x0, y0=y0, nx=math.ceil(b[2] / CELL) + 1 - x0, ny=math.ceil(b[3] / CELL) + 1 - y0,
             only_plants=False, s=q, p=p[use], main=main[use], eyes=eyes, late=late, roofs=np.array(roofs), plants=pp, size=size, rows=rows)
    shoot(np.array([0, 0, 50.]), np.array([[0, 0, -1.]]))                  # builds the tree once, before the processes part
    return G, K, J, s[-1]


def picture(slug, i, n=960):
    """What the rays hit, as a picture: walls by house, roofs brown, decks grey, ground green, water blue, sky white."""
    from PIL import Image
    s, o, h, r = eye(i)
    d0, inside, shape = rays(n)
    D = np.stack([d0[:, 0] * r[0] + d0[:, 1] * h[0], d0[:, 0] * r[1] + d0[:, 1] * h[1], d0[:, 2]], 1)
    prim, t = shoot(o, D)
    j = np.where(prim < 0, -1, S["ids"][prim])
    c = np.full((len(j), 3), 255, np.uint8)
    nw, nd = S["wall0"][-1], S["ndeck"]
    w = (j >= 0) & (j < nw)
    k = np.searchsorted(S["wall0"], j[w], side="right") - 1
    c[w] = (np.stack([k * 67 % 150, k * 131 % 150, j[w] * 37 % 150], 1) + 80).astype(np.uint8)
    c[(j >= nw) & (j < nd)] = (150, 90, 50)
    c[j == nd], c[j == nd + 1], c[j == nd + 2] = (120, 120, 120), (90, 150, 80), (70, 120, 200)
    im = c.reshape(*shape, 3)[::-1]
    y, x = [np.nonzero(inside.reshape(shape).any(a))[0] for a in (1, 0)]
    p = C.out(slug, "seen_%d.png" % i)
    Image.fromarray(im[shape[0] - 1 - y[-1]:shape[0] - y[0], x[0]:x[-1] + 1]).save(p)
    print(p, "km %.2f" % (s / 1000), "path x,z %.1f,%.1f" % (S["p"][i][0], -S["p"][i][1]), "road %.2f m" % S["p"][i][2])


def main():
    a = argparse.ArgumentParser()
    a.add_argument("slug")
    a.add_argument("--look")
    a.add_argument("--plants", action="store_true")
    a.add_argument("--jobs", type=int, default=4)
    a = a.parse_args()
    t = time.time()
    G, K, J, length = prepare(a.slug)
    print(len(S["mesh"]), "triangles,", len(S["s"]), "samples,", len(S["plants"]), "plants, prepared in", round(time.time() - t), "s", flush=True)
    if a.look:
        for i in a.look.split(","):
            picture(a.slug, int(i))
        return
    S["only_plants"] = a.plants
    n = len(S["s"])
    parts = [range(i, n, a.jobs * 8) for i in range(a.jobs * 8)]
    R = None
    with mp.get_context("fork").Pool(a.jobs) as pool:
        for k, r in enumerate(pool.imap_unordered(work, parts), 1):
            if R is None:
                R = [np.array(x, float) for x in r]
            else:
                for i, how in enumerate((np.maximum, np.add, np.minimum, np.maximum, np.minimum, np.maximum, np.minimum, np.maximum, np.add, np.minimum, np.minimum, np.maximum)):
                    R[i] = how(R[i], r[i])
            print(k, "of", len(parts), round(time.time() - t), "s", flush=True)
    mx, su, near, far, first, last, roof, pmx, psu, pn, pa, pb = R
    row = lambda k: [round(float(mx[k]) * 1e5), round(float(su[k]) * 1e3), round(float(near[k])), round(float(far[k])), round(first[k] / 1000, 2), round(last[k] / 1000, 2)]
    H = {}
    w0, nw = S["wall0"], S["wall0"][-1]
    for k, h in enumerate(K.houses):
        w = {str(i - w0[k]): row(i) for i in range(w0[k], w0[k + 1]) if near[i] < 1e8}
        if near[nw + k] < 1e8:
            w["roof"] = row(nw + k)
        if roof[k] < 1e8:
            w["top"] = round(float(roof[k]))
        if w:
            H[h.id] = w
    nx, ny, T = S["nx"], S["ny"], 256 // CELL
    G2 = {}
    for name, off in (("ground", S["ndeck"] + nx * ny), ("deck", S["ndeck"])):
        for k in np.nonzero(near[off:off + nx * ny] < 1e8)[0]:
            cx, cy = int(k % nx) + S["x0"], int(k // nx) + S["y0"]
            i, j = cx // T, (-cy - 1) // T                                 # tile numbers of the engine: z = -north
            e = G2.setdefault("%d_%d" % (i, j), {}).setdefault(name, dict(cells=[0] * T, r=[0., 0., 1e9, 0., 1e9, -1.]))
            e["cells"][(-cy - 1) - j * T] |= 1 << (T - 1 - (cx - i * T))
            v, z = e["r"], off + k
            e["r"] = [v[0] + mx[z], v[1] + su[z], min(v[2], near[z]), max(v[3], far[z]), min(v[4], first[z]), max(v[5], last[z])]
    for e in G2.values():
        for v in e.values():
            r = v.pop("r")
            v["cells"] = "".join("%04x" % c for c in v["cells"])
            v["seen"] = [round(min(r[0], 1) * 1e5), round(r[1] * 1e3), round(r[2]), round(r[3]), round(r[4] / 1000, 2), round(r[5] / 1000, 2)]
    P = {}
    for (name, x, y, z, k), m, s, d, f, l in zip(S["rows"], pmx, psu, pn, pa, pb):
        if d < 1e8:
            q = P.setdefault("%d_%d" % (math.floor(x / 256), math.floor(-y / 256)), [0, 0, 0., 0., 1e9, 1e9, -1.])
            q[:] = [q[0] + 1, q[1], max(q[2], m), q[3] + s, min(q[4], d), min(q[5], f), max(q[6], l)]
        else:
            P.setdefault("%d_%d" % (math.floor(x / 256), math.floor(-y / 256)), [0, 0, 0., 0., 1e9, 1e9, -1.])[1] += 1
    P = {k: [q[0], q[1], round(q[2] * 1e5), round(q[3] * 1e3), round(q[4]), round(q[5] / 1000, 2), round(q[6] / 1000, 2)] for k, q in P.items() if q[0]}
    if len(S["rows"]):
        np.savez_compressed(C.out(a.slug, "seen_plants.npz"), xy=np.array([r[1:3] for r in S["rows"]], np.float32), kind=np.array([r[0] for r in S["rows"]]), share=pmx, near=pn, first=pa, last=pb)
    o = dict(schema="p992.seen/1", slug=a.slug, path_md5=J.get("graph", {}).get("md5"), length_m=round(length), step_m=STEP, side_m=SIDE, cell_m=CELL,
             row=["largest share of the picture, 1/100000", "sum over all samples, 1/1000 pictures", "nearest m", "farthest m", "first km", "last km"], houses=H, tiles=dict(sorted(G2.items())), plants=dict(sorted(P.items())))
    f = os.path.join(C.HERE, "seen_%s.json" % a.slug)
    if a.plants:
        o = {**json.load(open(f)), "plants": o["plants"]}
        H, G2 = o["houses"], o["tiles"]
    s = json.dumps(o, separators=(",", ":")).replace('},"', '},\n"')
    open(f, "w").write(s)
    print("%d of %d houses, %d of %d sides, %d tiles with ground or deck, %d of %d plants; %.1f MB, %d s" % (len(H), len(K.houses), sum(k not in ("roof", "top") for h in H.values() for k in h), nw, len(G2), int((pn < 1e8).sum()), len(pn), len(s) / 1e6, time.time() - t))


if __name__ == "__main__":
    main()
