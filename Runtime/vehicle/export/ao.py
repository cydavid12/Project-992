"""Ambient occlusion per texel with rays: python3 ao.py DIR LEVEL -> B<level>_<atlas>_ao.npy at half texture size; at full size for the body that the chase camera sees (level 1).
Same picture as Cycles' AO bake (cosine-weighted, reach 0.6 m, glass lets light through, road under the car), in seconds instead of ten minutes."""
import json, os, sys, time
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from atlas import SIZE, group
from cull import G, init
from mesh import klass
REACH, RAYS = .60, 48


def cast(a):
    P, N, seed = a; r = np.random.default_rng(seed); hit = np.zeros(len(P), np.float32); T = np.where(np.abs(N[:, :1]) < .9, [[1., 0, 0]], [[0, 1., 0]]); T = np.cross(N, T); T /= np.linalg.norm(T, axis=1, keepdims=True); B = np.cross(N, T)
    o = (P + N * 4e-4).astype(np.float32); far = np.full(len(P), REACH, np.float32); rot = r.random((2, len(P)))
    for k in range(RAYS):                                # one well-spread set of directions, shifted at random per texel
        u, v = (rot[0] + (k + .5) / RAYS) % 1, (rot[1] + k * .61803398875) % 1; s = np.sqrt(u); D = T * (s * np.cos(6.28318 * v))[:, None] + B * (s * np.sin(6.28318 * v))[:, None] + N * np.sqrt(1 - u)[:, None]
        hit += G["s"].run(o, D.astype(np.float32), dists=far, query="OCCLUDED") >= 0
    return 1 - hit / RAYS


def raster(P, N, I, U, n, img):
    """Position and normal of every texel centre covered by the triangles (all triangles at once, grouped by box size)."""
    t = U[I] * n - .5; lo = np.ceil(t.min(1) - .5).astype(np.int64).clip(0, n - 1); hi = np.floor(t.max(1) + .5).astype(np.int64).clip(0, n - 1); w = hi - lo + 1; size = np.maximum(w[:, 0], w[:, 1])
    d1, d2 = t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]; det = d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0]; good = np.abs(det) > 1e-9
    for k in range(int(np.ceil(np.log2(max(size.max(), 1)))) + 1):
        s = np.nonzero(good & (size <= 2 ** k) & (size > (2 ** (k - 1) if k else 0)))[0]
        for c in np.array_split(s, max(1, len(s) * 4 ** k // 4000000)):
            g = np.arange(2 ** k); x = lo[c, 0, None] + np.tile(g, len(g))[None]; y = lo[c, 1, None] + np.repeat(g, len(g))[None]; dx, dy = x - t[c, 0, 0, None], y - t[c, 0, 1, None]
            b = (dx * d2[c, 1, None] - dy * d2[c, 0, None]) / det[c, None]; e = (dy * d1[c, 0, None] - dx * d1[c, 1, None]) / det[c, None]; tol = .75 / np.sqrt(np.abs(det[c]))[:, None].clip(1)      # half a texel over the edge
            ok = (b >= -tol) & (e >= -tol) & (b + e <= 1 + tol) & (x < n) & (y < n); i, j = np.nonzero(ok); q = c[i]; b, e = b[i, j].clip(0, 1), e[i, j].clip(0, 1); a = 1 - b - e; W = np.stack([a, b, e], 1)[..., None]
            img[y[i, j], x[i, j], :3] = (P[I[q]] * W).sum(1); img[y[i, j], x[i, j], 3:] = (N[I[q]] * W).sum(1)


def main(d, lod):
    import cv2
    t0 = time.time(); Q = np.load(os.path.join(d, f"U{lod}.npz")); J = json.load(open(os.path.join(d, "raw.json"))); keys = sorted({k.rsplit("|", 1)[0] for k in Q.files})
    for g in SIZE:
        A, n = [], SIZE[g][lod] // (1 if lod == 1 and g == "body" else 2); img = np.full((n, n, 6), np.nan, np.float32)
        for k in keys:
            node, cls = k.split("|")
            if group(node) == g and cls != "glass":
                W = np.array(J["rig"][node]["world"]) if g == "body" else np.eye(4); P, N, I, U = (Q[k + "|" + c] for c in "PNIU"); P, N = P @ W[:3, :3].T + W[:3, 3], N @ W[:3, :3].T
                A.append(P[I]); raster(P, N, I, U, n, img)
        if g == "body" and lod == 1:                     # what the chase camera never sees is not in this level, but it still keeps light out
            Z, S, H = (np.load(os.path.join(d, x + ".npz")) for x in ("raw", "seen", "chase")); clear = np.array([klass(m) == "glass" for m in J["materials"]])
            for node in S.files:
                if "Spin_" not in node:
                    q = S[node] & ~H[node] & ~clear[Z[node + "|M"]]; W = np.array(J["rig"][node]["world"]); A.append((Z[node + "|V"] @ W[:3, :3].T + W[:3, 3])[Z[node + "|T"][q]])
        if g == "body":
            for k in [k for k in keys if group(k.split("|")[0]) != "body" and not k.endswith("glass")]:       # the wheels hide what lies behind them; a left one is the right one turned half round
                wh = k.split("|")[0]; P, I = Q[k + "|P"], Q[k + "|I"]
                for m, s in ((wh, 1), (wh[:-1] + "L", -1)):
                    W = np.array(J["rig"][m]["world"]); A.append(((P * [s, s, 1]) @ W[:3, :3].T + W[:3, 3])[I])
            A.append(np.array([[[-9, -9, 0], [9, -9, 0], [9, 9, 0]], [[-9, -9, 0], [9, 9, 0], [-9, 9, 0]]], float))
        on = np.isfinite(img[..., 0]); X = img[on]; N = X[:, 3:] / np.maximum(np.linalg.norm(X[:, 3:], axis=1), 1e-9)[:, None]; c = np.array_split(np.arange(len(X)), max(4, len(X) // 40000))
        with ProcessPoolExecutor(4, initializer=init, initargs=(np.concatenate(A).astype(np.float32),)) as ex:
            v = np.concatenate(list(ex.map(cast, [(X[i, :3], N[i], 7 + j) for j, i in enumerate(c)])))
        a = np.ones((n, n), np.float32); a[on] = v; m = on.astype(np.float32)
        for _ in range(4):                               # grow over the chart edges so that filtering never picks up empty texels
            s, w = cv2.blur(a * m, (3, 3)), cv2.blur(m, (3, 3)); grow = (m == 0) & (w > 0); a[grow] = s[grow] / w[grow]; m[grow] = 1
        np.save(os.path.join(d, f"B{lod}_{g}_ao.npy"), np.repeat(a[::-1, :, None], 3, 2).astype(np.float16))             # row 0 = top, like the Cycles bakes
        print(f"AO L{lod} {g}: {len(X)} texels, mean {v.mean():.3f}, {time.time() - t0:.0f} s", flush=True)


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]))
