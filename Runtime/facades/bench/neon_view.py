#!/usr/bin/env python3
"""Where light and dark lie on finished fronts at night, in seconds, without Godot and without a place in the drawing queue. The sums of stucco, sign_light, tube and neon_light are written
out once more here, simply: for choosing colours and strengths only, never a review picture (no street lamps' shadows, no cars, no plants, flat windows).
    python3 Runtime/facades/bench/neon_view.py <folder of fronts> <out.png> eye_x,y,z at_x,y,z [fov] [WxH]      Godot metres"""
import glob, json, math, os, sys
import numpy as np
from PIL import Image
from embreex import rtcore_scene as S
from embreex.mesh_construction import TriangleMesh
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from preview import CT, NC
import struct
SKIP = ("glow", "shade", "bulb"); GLASS = ("window",)


def prims(f):
    d = open(f, "rb").read(); n = struct.unpack("<I", d[12:16])[0]; j = json.loads(d[20:20 + n]); b = d[28 + n:]
    def acc(i): q = j["accessors"][i]; v = j["bufferViews"][q["bufferView"]]; c = NC[q["type"]]; return np.frombuffer(b, CT[q["componentType"]], q["count"] * c, v.get("byteOffset", 0) + q.get("byteOffset", 0)).reshape(-1, c)
    for p in (j["meshes"][0]["primitives"] if j["meshes"] else []): a = p["attributes"]; yield j["materials"][p["material"]]["name"], *(np.array(acc(a[k]), float) for k in ("POSITION", "NORMAL", "TEXCOORD_0", "TEXCOORD_1", "COLOR_0")), acc(p["indices"]).reshape(-1, 3).astype(int)


ss = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1)); dot = lambda a, b: np.einsum("ij,ij->i", a, b)


def line_light(p, n, a, b):
    t = b - a; L = max(np.linalg.norm(t), .01); t = t / L; s = (p - a) @ t; d = a + np.outer(s, t) - p; q = dot(d, d) + .02
    return np.maximum(dot(n, d), 0) / q * .5 * (s / np.sqrt(s * s + q) + (L - s) / np.sqrt((L - s) ** 2 + q))


def wall(p, n, m, uv2, i, c):
    """stucco.gdshader at night without its grain, nits"""
    f, g, L, E = np.array(i["flood"]), i["flood_geo"], i["wall_lamps"], i["edges"]; dh = p[:, 1] - g[0]; dx = (m[:, 0] / g[1] % 1 - .5) * g[1]; up = n[:, 1]
    pool = np.exp(-dx ** 2 / (.32 + .3 * np.maximum(dh, 0)) ** 2) / (1 + (np.maximum(dh, 0) / g[2]) ** 2) * ss(-.3, .25, dh); front = np.clip(ss(.15, .75, n[:, 2]) + ss(-.3, -.8, up) * .6, 0, 1); low = ss(g[0] - .9, g[0] + .1, p[:, 1]); amb = .04 * np.exp(-np.abs(dh) / (g[2] * 1.6))
    col = f[:3] * .68 + .32 * (f[:3].mean() + .22); led = 1 - .7 * ss(1.5, 2.2, uv2[:, 0]) * (uv2[:, 0] <= 8.5) * (up < .3); e = np.outer((pool * (1 + 1.2 * ss(-.3, -.8, up)) * led + amb) * front * low * f[3], col)
    e += np.outer((1 - low) * .2 * ss(-.6, .3, n[:, 2]) * (.3 + 1.5 * np.exp(-dx * dx * .9)) * np.exp(np.minimum(dh + .6, 0) * .38) * 1.5, [1, .74, .46]); e *= 10
    for k in range(3):
        w = np.array([L[k * 8 + 3], L[k * 8 + 7], L[24 + k]])
        if w.sum() > 0: e += np.outer(line_light(p, n, np.array(L[k * 8:k * 8 + 3]), np.array(L[k * 8 + 4:k * 8 + 7])), w) / math.pi
    if E[3] > .5:
        k = np.floor((p[:, 1] - E[4]) / E[5])
        for q in (0, 1): h = k + q; ok = (h >= 0) & (h <= E[3] - .5) & (p[:, 2] > -.4); d1 = E[4] + h * E[5] - p[:, 1]; d2 = E[6] - p[:, 2]; e += np.outer(ok * np.maximum(n[:, 1] * d1 + n[:, 2] * d2, 0) / (d1 * d1 + d2 * d2 + .02), E[:3]) * 26 / math.pi
    return e * c


def main():
    src, out = sys.argv[1:3]; eye, at = (np.array([float(x) for x in s.split(",")]) for s in sys.argv[3:5]); fov = float(sys.argv[5]) if len(sys.argv) > 5 else 62; W, H = map(int, (sys.argv[6] if len(sys.argv) > 6 else "960x540").split("x")); rg = np.random.default_rng(2)
    I, G, Z, tubes, n = [], [], [], [], [0, 0]
    for j in sorted(glob.glob(os.path.join(src, "*.json"))):
        i = json.load(open(j)); o = np.array(i["origin"])
        if np.hypot(*(o - eye)[[0, 2]]) > 260: continue
        c, s = math.cos(i["yaw"]), math.sin(i["yaw"]); R = np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]]); I.append(i)
        for part in ("_lod0", "_near"):
            for m, V, N, U, U2, C, F in prims(j[:-5] + part + ".glb"):
                if m in SKIP: continue
                P = V @ R.T + o
                if m == "tube": tubes += [(P[f].reshape(-1, 3), C[f[0]], U2[f[0], 1]) for f in [np.arange(q, q + 4) for q in range(0, len(V) - 2, 2)] if abs(np.dot(N[f[0]], N[f[2]])) > -1 and f[3] < len(V) and U[f[2], 1] > U[f[0], 1]]; continue
                (Z if m == "neon" else G).append((m, P, V, N, U, U2, C, F, len(I) - 1, R))
    y0 = min(i["origin"][1] for i in I); kerb = min(i["origin"][0] for i in I)
    def scene(L):
        T, A = [], []
        for k, q in enumerate(L): T.append((q[1] - eye)[q[7]]); A.append(np.c_[np.full(len(q[7]), k), np.arange(len(q[7]))])
        T = np.concatenate(T).astype(np.float32); sc = S.EmbreeScene(); TriangleMesh(sc, T); return sc, np.concatenate(A)
    g = np.array([[-400, 0, -400], [400, 0, -400], [400, 0, 400], [-400, 0, 400.]]) + [eye[0], y0 + .02, eye[2]]; G.append(("ground", g, g, np.tile([0, 1., 0], (4, 1)), g[:, [0, 2]], g[:, :2] * 0, np.ones((4, 4)), np.array([[0, 1, 2], [0, 2, 3]]), 0, np.eye(3))); sc, A = scene(G); sz, Az = scene(Z)
    f = (at - eye) / np.linalg.norm(at - eye); r = np.cross(f, [0, 1, 0]); r /= np.linalg.norm(r); u = np.cross(r, f); t = math.tan(math.radians(fov / 2)); mp = {tuple(k): np.asarray(Image.open(os.path.join(src, "neon", "%d_%d.png" % tuple(k))), float) / 255 for k in json.load(open(os.path.join(src, "neon", "neon.json")))["tiles"]}
    sheet = np.asarray(Image.open(os.path.join(src, "signs.png")), float)[:, :, :2] / 255; img = 0; AA = 3
    def ground(P):
        e = np.zeros((len(P), 3)); k = np.floor(P[:, [0, 2]] / 256).astype(int)
        for q in np.unique(k, axis=0):
            if tuple(q) in mp: w = (k == q).all(1); x = (P[w][:, [0, 2]] - q * 256).astype(int); e[w] = mp[tuple(q)][x[:, 1], x[:, 0], :3] ** 2 * 8
        return e
    def attr(L, A_, i, b, k):
        q = L[k]; w = A_[i, 0] == k; fc = q[7][A_[i[w], 1]]; return w, [np.einsum("ij,ijk->ik", b[w], v[fc]) for v in q[1:7]], fc
    zb = None
    for a in range(AA):
        x, y = np.meshgrid(np.arange(W), np.arange(H)); x, y = x.ravel() + rg.random(W * H), y.ravel() + rg.random(W * H); D = f + np.outer((x / W * 2 - 1) * t, r) + np.outer((1 - y / H * 2) * t * H / W, u); far = np.linalg.norm(D, axis=1); D /= far[:, None]; O = np.zeros_like(D, np.float32)
        h = sc.run(O, D.astype(np.float32), output=1); c = np.outer(ss(.35, -.05, D[:, 1]), [.35, .27, .22]) + [.10, .14, .24]; hit = np.flatnonzero(h["primID"] >= 0); i = h["primID"][hit]; b = np.c_[1 - h["u"] - h["v"], h["u"], h["v"]][hit]
        for k in np.unique(A[i, 0]):
            w, (P, V, N, U, U2, C), fc = attr(G, A, i, b, k); m = G[k][0]; inf = I[G[k][8]]; N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9); al = C[:, :3]; amb = np.outer(.35 + .5 * np.maximum((N @ G[k][9].T)[:, 1], 0), [1, .86, .68]) * .8
            if m == "stucco": e = wall(V, N, U, U2, inf, al) + al * amb
            elif m in GLASS: z = (np.floor(G[k][4][fc[:, 0], 0] * .37) * 12.9898 + np.floor(V[:, 1] / 2.8) * 78.233); z = np.abs(np.sin(z) * 43758.5) % 1; e = np.where((z < .34)[:, None], np.array([5., 3.6, 2.1]) * (.4 + z[:, None]), [.12, .13, .16]); e = np.where((V[:, 1] < 3.4)[:, None], [4.5, 3.4, 2.2], e)
            elif m == "ground": road = P[:, 0] > kerb + 9; e = ground(P) * np.where(road, .10, .30)[:, None] + np.where(road, .10, .30)[:, None] * np.array([3.0, 2.3, 1.5])
            elif m == "lamp": e = al * 22
            else: e = al * (ground(P) * .8 + amb + (np.array([1, .74, .46]) * 1.6 if m == "cloth" else 0))
            c[hit[w]] = e
        dist = np.where(h["primID"] >= 0, h["tfar"], 1e9); q = sz.run(O, D.astype(np.float32), output=1); hz = np.flatnonzero((q["primID"] >= 0) & (q["tfar"] < dist)); i = q["primID"][hz]; b = np.c_[1 - q["u"] - q["v"], q["u"], q["v"]][hz]
        for k in np.unique(Az[i, 0]) if len(hz) else []:
            w, (P, V, N, U, U2, C), fc = attr(Z, Az, i, b, k); kind = np.floor(Z[k][5][fc[:, 0], 0] + 1e-4); back = dot(D[hz[w]], N @ Z[k][9].T) > 0
            X = np.clip((U[:, 0] * 4096).astype(int), 0, 4095); Y = np.clip((U[:, 1] * 8192).astype(int), 0, sheet.shape[0] - 1); s = sheet[Y, X]; d = (1 - s[:, 1]) * 22; ppm = C[:, 3] * 512; rr = np.maximum(1.05, .0085 * ppm); mid = 1 - np.minimum(d * d / rr ** 2, 1); gas = C[:, :3]; cc = c[hz[w]]
            tube = np.clip(rr - d + .5, 0, 1); ink = np.clip((s[:, 0] - .5) * 24 + .5, 0, 1); glow = np.maximum(1 - d / 20, 0) / (1 + d * d / np.maximum(.0006 * ppm * ppm, 1e-3)); e = cc * 1.0
            e = np.where((kind == 1)[:, None], cc * (1 - tube[:, None]) + (gas * (.9 - .42 * mid[:, None] ** 2) + .1 + .42 * mid[:, None] ** 2) * tube[:, None] * 42 + gas * (glow * 1.6 * (1 - tube))[:, None], e); e = np.where((kind == 2)[:, None], cc * (1 - ink[:, None]) + gas * ink[:, None] * 3, e); e = np.where((kind == 3)[:, None], cc * (1 - ink[:, None]) + gas * ink[:, None] * 22, e); e = np.where((kind == 0)[:, None], cc * (1 - ink[:, None]) + gas * ink[:, None] * .6, e)
            c[hz[w]] = np.where(back[:, None], cc, e)
        img = img + c.reshape(H, W, 3) / AA; zb = (h["tfar"] / 1).reshape(H, W) if zb is None else np.maximum(zb, np.where(h["primID"] >= 0, h["tfar"], 1e9).reshape(H, W)); zb = np.where((h["primID"] >= 0).reshape(H, W), zb, 1e9)
    add = np.zeros_like(img)
    for P, col, rad in tubes:      # drawn as rows of dots, hidden by what stands before them
        a, b = (P[0] + P[1]) / 2 - eye, (P[2] + P[3]) / 2 - eye; za, zb_ = a @ f, b @ f
        if max(za, zb_) < .3: continue
        L = np.linalg.norm(b - a); k = np.linspace(0, 1, int(min(max(L / max(min(za, zb_), 1) * W / t, 2), 4000)) + 1)[:, None]; q = a + (b - a) * k; z = q @ f; q, z = q[z > .3], z[z > .3]; X = (q @ r / z / t + 1) / 2 * W; Y = (1 - q @ u / z / t * W / H) / 2 * H; ok = (X >= 1) & (X < W - 1) & (Y >= 1) & (Y < H - 1); X, Y, z, q = X[ok], Y[ok], z[ok], q[ok]
        x, y = X.astype(int), Y.astype(int); vis = np.linalg.norm(q, axis=1) < zb[y, x] + .25; wide = np.minimum(rad * 2 * W / 2 / t / z, 1.0)
        for dx, dy in ((0, 0), (1, 0), (0, 1), (1, 1)): fx, fy = X % 1, Y % 1; w = (fx if dx else 1 - fx) * (fy if dy else 1 - fy); np.maximum.at(add, (np.minimum(y + dy, H - 1)[vis], np.minimum(x + dx, W - 1)[vis]), ((col[:3] * .62 + .38)[None] * (36 * 1.5 * w * wide)[:, None])[vis])
    img = img + add; from scipy.ndimage import gaussian_filter; bright = np.minimum(img, 60); img = img * .93 + sum(gaussian_filter(bright, (q, q, 0)) * .035 for q in (2.5, 9)) ; v = img / 14 * .9; v = v * (2.51 * v + .03) / (v * (2.43 * v + .59) + .14); Image.fromarray((np.clip(v, 0, 1) ** (1 / 2.2) * 255).astype(np.uint8)).save(out)


if __name__ == "__main__": main()
