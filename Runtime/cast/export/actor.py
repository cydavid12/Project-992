#!/usr/bin/env python3
"""Raw capture -> what the app plays: python3 actor.py IN.npz OUT.p9ca
Rigid pieces become one mesh with a piece number per point and a table of matrices; bending pieces keep the points that survive the reduction and a table of their positions."""
import json, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.join(HERE, "..", "..", "vehicle", "export")]
from mesh import mo  # noqa: E402
import store  # noqa: E402
C = np.array([[1., 0, 0], [0, 0, 1], [0, -1, 0]]); LEVELS = ((60000, 45000), (12000, 9000)); W = 2048; KIND = dict(solid=0, glass=1, light=2, haze=3)


def reduce(P, A, I, target):
    if len(I) <= max(target, 24):
        return I
    d = np.zeros(I.size, np.uint32); A = A.astype(np.float32).copy(); size = float(np.linalg.norm(np.ptp(P, 0))) + 1e-6
    n = mo.simplify_with_attributes(d, I.ravel().astype(np.uint32), P.astype(np.float32).copy(), A, np.full(A.shape[1], size * .01, np.float32), target_index_count=int(target) * 3, target_error=float(size), options=mo.SIMPLIFY_ERROR_ABSOLUTE, result_error=np.zeros(1, np.float32))
    if n > target * 3 * 1.5 and len(I) > 400:
        d = np.zeros(I.size, np.uint32); n = mo.simplify_sloppy(d, I.ravel().astype(np.uint32), P.astype(np.float32).copy(), target_index_count=int(target) * 3, target_error=1.)
    return d[:n].reshape(-1, 3).astype(np.int32)


def main(src, out):
    z = np.load(src); meta = json.loads(str(z["meta"])); T = meta["frames"]; parts = meta["parts"]; slots, slot_row, glows = {}, [], []; R, B = [], []; tracks = []
    def slot(l, g):
        k = (round(l["rough"], 2), round(l["metal"], 2), l["kind"], g.round(3).tobytes())
        if k not in slots:
            slots[k] = len(slots); slot_row.append([l["rough"], l["metal"], KIND[l["kind"]], 0.]); glows.append(g)
        return min(slots[k], 255)
    way = np.array(meta.pop("unroll")) if "unroll" in meta else None                     # its own way ahead is the app's business
    for i, p in enumerate(parts):
        rest, F, N, mi, M, on = (z[f"{i}_{k}"] for k in ("rest", "F", "N", "mi", "M", "on")); glow = z[f"{i}_glow"]; first = int(np.argmax(on)); M = M.copy()
        if way is not None:
            M[:, :3, 3] -= way[:T]
        for t in range(T):                                                              # a hidden piece keeps its last matrix for the step after, then is nothing
            if not on[t]:
                M[t] = 0
        S = np.array([slot(l, glow[:, k]) for k, l in enumerate(p["looks"])], np.int32); col = [z[f"{i}_c{k}"] for k in range(len(p["looks"]))]; m = np.minimum(mi, len(S) - 1)
        haze = np.array([l["kind"] == "haze" for l in p["looks"]])[m]; F, N, m = F[~haze], N[~haze], m[~haze]; corner_c = np.zeros((len(F), 3, 3))
        for k in np.unique(m):
            c = col[k]; corner_c[m == k] = c[F[m == k]] if len(c) > 1 else c[0]
        A = M[:, :3, :3]; prev = np.einsum("tij,tkj->tik", A[1:], A[:-1]); sc = np.maximum(np.linalg.norm(A, axis=(1, 2)) ** 2 / 3, 1e-9); tr = np.trace(prev, axis1=1, axis2=2) / np.sqrt(sc[1:] * sc[:-1]); ok = on[1:] & on[:-1]; spin = bool(ok.any() and np.percentile(np.arccos(np.clip((tr[ok] - 1) / 2, -1, 1)), 80) > .9)
        piece = len(tracks); G = np.zeros((T, 3, 4)); bend = f"{i}_P" in z
        if bend:
            P, VN = z[f"{i}_P"], z[f"{i}_VN"]; cen = P.mean(1); M = M.copy(); M[:, :3, 3] += np.einsum("tij,tj->ti", M[:, :3, :3], cen)
        G[:, :, :3] = C @ M[:, :3, :3] @ C.T; G[:, :, 3] = M[:, :3, 3] @ C.T; tracks.append(G)
        if bend:                                                                        # one point per (vertex, material)
            key = F.astype(np.int64) * 256 + m[:, None]; u, I = np.unique(key.ravel(), return_inverse=True); v = (u // 256).astype(int); I = I.reshape(-1, 3); cc = np.zeros((len(u), 3)); cc[I.ravel()] = corner_c.reshape(-1, 3)
            B.append(dict(P=P[:, v] - cen[:, None], VN=VN[:, v], rest=rest[v], n=np.where(np.abs(VN[first]).sum() > 0, VN[first][v], 0), I=I, c=cc, s=S[(u % 256).astype(int)], piece=piece, spin=spin))
        else:
            q = np.concatenate([np.rint(rest[F].reshape(-1, 3) * 1e4), np.rint(N.reshape(-1, 3) * 24), np.rint(corner_c.reshape(-1, 3) * 48), np.repeat(m, 3)[:, None]], 1).astype(np.int64); _, f, I = np.unique(q, axis=0, return_index=True, return_inverse=True); I = I.reshape(-1, 3); ok = (I[:, 0] != I[:, 1]) & (I[:, 1] != I[:, 2]) & (I[:, 0] != I[:, 2])
            R.append(dict(P=rest[F].reshape(-1, 3)[f], N=N.reshape(-1, 3)[f], c=corner_c.reshape(-1, 3)[f], s=S[np.repeat(m, 3)[f]], I=I[ok], piece=piece, spin=spin))
    arrays, info = {}, dict(rigid=[], bend=[]); enc = lambda c, s: np.concatenate([np.sqrt(np.clip(c, 0, 1)) * 255 + .5, s[:, None]], 1).astype(np.uint8); jo = lambda n, p, spin: np.tile(np.array([p % 256, p // 256, 255 if spin else 0, 0], np.uint8), (n, 1))
    for lod, (br, bb) in enumerate(LEVELS):
        if R:
            tot = sum(len(r["I"]) for r in R); parts_ = []
            for r in R:
                I = reduce(r["P"], np.concatenate([r["N"], r["c"], ], 1), r["I"], max(8, len(r["I"]) * min(1, br / tot)))
                if len(I):
                    u, J = np.unique(I.ravel(), return_inverse=True); parts_.append((r["P"][u], r["N"][u], enc(r["c"][u], r["s"][u]), jo(len(u), r["piece"], r["spin"]), J.reshape(-1, 3)))
            b = np.cumsum([0] + [len(x[0]) for x in parts_]); I = np.concatenate([x[4] + b[k] for k, x in enumerate(parts_)]); k = f"r{lod}"
            arrays.update({k + "_p": (np.concatenate([x[0] for x in parts_]) @ C.T).astype(np.float32), k + "_n": (np.concatenate([x[1] for x in parts_]) @ C.T).astype(np.float32), k + "_c": np.concatenate([x[2] for x in parts_]), k + "_j": np.concatenate([x[3] for x in parts_]), k + "_i": I[:, ::-1].astype(np.int32)}); arrays[k + "_w"] = arrays[k + "_j"] * 0; info["rigid"].append(len(I))
    if B:                                                                               # both levels share one table of positions
        tot = sum(len(r["I"]) for r in B); most = min(LEVELS[0][1], int(26e6 / 12 / T * 1.7)); keep = [reduce(r["rest"], np.concatenate([r["n"], r["c"]], 1), r["I"], max(24, len(r["I"]) * min(1, most / tot))) for r in B]; ps, ns, cs, js, i0, i1, rs, rn, b = [], [], [], [], [], [], [], [], 0
        for r, I in zip(B, keep):
            u, J = np.unique(I.ravel(), return_inverse=True); J = J.reshape(-1, 3); ps.append(r["P"][:, u]); ns.append(r["VN"][:, u]); rs.append(r["rest"][u]); rn.append(r["n"][u]); cs.append(enc(r["c"][u], r["s"][u])); js.append(jo(len(u), r["piece"], r["spin"])); i0.append(J + b)
            i1.append(reduce(r["rest"][u], np.concatenate([r["n"][u], r["c"][u]], 1), J, max(24, len(J) * min(1, LEVELS[1][1] / max(sum(len(k) for k in keep), 1)))) + b); b += len(u)
        P = np.concatenate(ps, 1) @ C.T; N = np.concatenate(ns, 1) @ C.T; L = np.linalg.norm(N, axis=2, keepdims=True); N = N / np.maximum(L, 1e-9); rows = -(-b // W); assert rows * T <= 16384, f"{b} points x {T} frames are too many"
        tp = np.zeros((T, rows * W, 4), np.float16); tp[:, :b, :3] = P; tn = np.zeros((T, rows * W, 4), np.uint8); tn[:, :b, :3] = N * 127.5 + 127.5; arrays.update(vat_p=tp, vat_n=tn, b_p=(np.concatenate(rs) @ C.T).astype(np.float32), b_n=np.tile(np.array([0, 1, 0], np.float32), (b, 1)), b_c=np.concatenate(cs), b_j=np.concatenate(js), b_i=np.concatenate(i0)[:, ::-1].astype(np.int32), b_i1=np.concatenate(i1)[:, ::-1].astype(np.int32)); arrays["b_w"] = arrays["b_j"] * 0; info["bend"] = [int(sum(map(len, i0))), int(sum(map(len, i1)))]; meta.update(vat_rows=rows, vat_width=W)
    G = np.stack(tracks, 1); arrays["tracks"] = np.concatenate([G.reshape(T, -1, 4)], 0).astype(np.float32); look = np.zeros((T + 1, len(slot_row), 4), np.float32); look[0] = slot_row; look[1:, :, :3] = np.stack(glows, 1); arrays["look"] = look
    lo, hi = np.full(3, 1e9), np.full(3, -1e9)
    for r in R:
        for t in range(0, T, 3):
            g = G[t, r["piece"]]
            if abs(g[:, :3]).sum() > 0:
                q = (r["P"][:: max(1, len(r["P"]) // 60)] @ C.T) @ g[:, :3].T + g[:, 3]; lo, hi = np.minimum(lo, q.min(0)), np.maximum(hi, q.max(0))
    for r in B:
        for t in range(0, T, 3):
            g = G[t, r["piece"]]
            if abs(g[:, :3]).sum() > 0:
                q = (r["P"][t, :: max(1, r["P"].shape[1] // 200)] @ C.T) @ g[:, :3].T + g[:, 3]; lo, hi = np.minimum(lo, q.min(0)), np.maximum(hi, q.max(0))
    meta.update(pieces=len(tracks), slots=len(slot_row), box=[lo.tolist(), hi.tolist()], triangles=info, parts=[p["name"] for p in parts]); store.save(out, meta, arrays); print(meta["name"], info, "slots", len(slot_row), "frames", T, "box", np.round(lo, 1).tolist(), np.round(hi, 1).tolist(), round(os.path.getsize(out) / 1e6, 1), "MB", flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:3])
