"""Texture coordinates: python3 atlas.py DIR LEVEL -> DIR/U<level>.npz, all chunks of L<level>.npz with a shared, padded layout.
Atlases: body (everything that does not spin), wheel_F, wheel_R. A left wheel is the right one turned half round (Vehicle/wheels.py), so only right ones are kept: checked here."""
import os, sys, time
import numpy as np
SIZE = {"body": (4096, 4096, 2048, 1024), "wheel_F": (2048, 2048, 1024, 256), "wheel_R": (2048, 2048, 1024, 256)}


def group(node):
    return "body" if "Spin_" not in node else "wheel_" + node[-2]


def same_wheels(d):
    """The finished left wheel, turned half round about z, must lie on the right one."""
    from scipy.spatial import cKDTree
    with np.load(os.path.join(d, "raw.npz")) as Z:
        for ax in "FR":
            a, b = Z[f"P992_Spin_{ax}L|V"], Z[f"P992_Spin_{ax}R|V"]; r = np.random.default_rng(0)
            far = cKDTree(b).query(a[r.choice(len(a), 20000)] * [-1, -1, 1])[0].max(); print(f"ATLAS wheels {ax}: left against right, largest gap {far * 1000:.4f} mm")
            assert far < 5e-5, "left and right wheels differ"


def shelves(w, h, size):
    """Places boxes in rows, tallest first. Returns (x, y) or None when they do not fit a square page."""
    o = np.lexsort((-w, -h)); x, y = np.zeros(len(w), np.int64), np.zeros(len(w), np.int64); W = np.cumsum(w[o]); i, top = 0, 0
    while i < len(o):
        base = W[i - 1] if i else 0; j = max(int(np.searchsorted(W, base + size, "right")), i + 1); k = o[i:j]
        if w[k[0]] > size or top + h[k[0]] > size:
            return None
        x[k] = W[i:j] - base - w[k]; y[k] = top; top += h[k[0]]; i = j
    return x, y


def charts(c):
    """One chunk, unwrapped: points, normals, triangles, materials, flat coordinates in metres, chart number per point."""
    import xatlas
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    P, N, I, M = c; a = xatlas.Atlas(); a.add_mesh(P, I, N); co = xatlas.ChartOptions(); co.max_iterations = 1; co.max_cost = 4.0
    po = xatlas.PackOptions(); po.create_image = False; po.padding = 1; po.bruteForce = False; po.rotate_charts = True; po.texels_per_unit = 40.0        # coarse: its own packing is thrown away
    a.generate(co, po); m, J, uv = a[0]; uv = uv * [a.width, a.height] / 40.0; e = J[:, [0, 1, 1, 2]].reshape(-1, 2)
    _, c = connected_components(coo_matrix((np.ones(len(e), np.int8), e.T), shape=(len(m),) * 2), False)
    # true size: xatlas rounds small charts up, so each is scaled back to the area it has in space
    a3 = np.linalg.norm(np.cross(P[m[J[:, 1]]] - P[m[J[:, 0]]], P[m[J[:, 2]]] - P[m[J[:, 0]]]), axis=1); d1, d2 = uv[J[:, 1]] - uv[J[:, 0]], uv[J[:, 2]] - uv[J[:, 0]]
    n = c.max() + 1; s3, s2 = np.bincount(c[J[:, 0]], a3, n), np.bincount(c[J[:, 0]], np.abs(d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0]), n)
    k = np.sqrt(s3 / np.maximum(s2, 1e-12)); k = np.where(s2 > 1e-12, np.clip(k, .2, 5), 1.0)
    return P[m], N[m], J.astype(np.uint32), M[m], uv * k[c][:, None], c


def box(c):
    """The same for far levels: neighbouring triangles that face the same way form a chart, seen along that axis."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    P, N, I, M = c; n = np.cross(P[I[:, 1]] - P[I[:, 0]], P[I[:, 2]] - P[I[:, 0]]); ax = np.abs(n).argmax(1); s = ax * 2 + (np.take_along_axis(n, ax[:, None], 1)[:, 0] > 0)
    key = I.astype(np.int64) * 6 + s[:, None]; u, J = np.unique(key.ravel(), return_inverse=True); J = J.reshape(-1, 3); m, ax = u // 6, (u % 6) // 2
    e = J[:, [0, 1, 1, 2]].reshape(-1, 2); _, c = connected_components(coo_matrix((np.ones(len(e), np.int8), e.T), shape=(len(u),) * 2), False)
    p = P[m]; r = np.arange(len(u)); return p, N[m], J.astype(np.uint32), M[m], np.stack([p[r, (ax + 1) % 3], p[r, (ax + 2) % 3]], 1), c


def layout(chunks, size, lod):
    R = [(charts if lod < 2 else box)(c) for c in chunks]; pad = 4 if size >= 4096 else 2; b = np.cumsum([0] + [r[5].max() + 1 for r in R]); C = np.concatenate([r[5] + b[i] for i, r in enumerate(R)]); UV = np.concatenate([r[4] for r in R])
    lo, hi = np.full((b[-1], 2), 9e9), np.full((b[-1], 2), -9e9); np.minimum.at(lo, C, UV); np.maximum.at(hi, C, UV); ext = hi - lo; best = None; a, z = 1.0, 20000.0
    turn = ext[:, 1] > ext[:, 0]; e = np.where(turn[:, None], ext[:, ::-1], ext)
    for _ in range(22):                                  # largest scale (texels per metre) that fits
        s = np.sqrt(a * z); q = np.ceil(e * s).astype(np.int64) + 1 + pad; r = shelves(q[:, 0], q[:, 1], size)
        if r:
            best, a = (s, r), s
        else:
            z = s
    assert best, "atlas does not fit"
    s, (x, y) = best; L = UV - lo[C]; L = np.where(turn[C][:, None], L[:, ::-1], L); U = (L * s + np.stack([x, y], 1)[C] + .5 + pad / 2) / size; at = np.cumsum([0] + [len(r[0]) for r in R])
    return [(*r[:4], U[at[i]:at[i + 1]].astype(np.float32)) for i, r in enumerate(R)], s, b[-1]


def main(d, lod):
    t = time.time(); Q = np.load(os.path.join(d, f"L{lod}.npz")); keys = sorted({k.rsplit("|", 1)[0] for k in Q.files}); G = {}
    for k in keys:
        n = k.split("|")[0]
        if n.endswith("L") and "Spin_" in n:
            continue
        if len(Q[k + "|I"]):
            G.setdefault(group(n), []).append(k)
    if lod == 0:
        same_wheels(d)
    out = {}
    for g, ks in G.items():
        res, tpu, nc = layout([tuple(Q[k + "|" + c] for c in "PNIM") for k in ks], SIZE[g][lod], lod)
        for k, r in zip(ks, res):
            for c, x in zip("PNIMU", r):
                out[k + "|" + c] = x
        print(f"ATLAS L{lod} {g}: {len(ks)} chunks, {nc} charts, {1000 / tpu:.2f} mm per texel, {round(time.time() - t, 1)} s", flush=True)
    np.savez(os.path.join(d, f"U{lod}.npz"), **out)


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]))
