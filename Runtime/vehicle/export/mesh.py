"""Triangles -> detail levels with texture coordinates. python3 mesh.py RAW_DIR OUT_DIR [LEVEL ...]
Per (rig node, material class): weld, drop what can never be seen, simplify with the shading normals as a constraint.
Writes OUT_DIR/L<level>.npz: <node>|<class>|<atlas>|P N U I M (points, normals, uv, indices, material number per point)."""
import json, os, sys, time
from concurrent.futures import ProcessPoolExecutor
import numpy as np
import ctypes
import meshoptimizer as mo
import meshoptimizer.simplifier as _ms
_f, _u, _z = ctypes.POINTER(ctypes.c_float), ctypes.POINTER(ctypes.c_uint), ctypes.c_size_t
_ms.lib.meshopt_simplifyWithAttributes.argtypes = [_u, _u, _z, _f, _z, _z, _f, _z, _f, _z, ctypes.POINTER(ctypes.c_ubyte), _z, ctypes.c_float, ctypes.c_uint, _f]     # the package declares this one wrongly

# level: allowed movement of the surface in metres, metres that one unit of normal error counts for (err / nw = shading error in radians),
# largest triangle count of the whole car, size of loose pieces that are dropped
LEVELS = {0: dict(err=.00012, nw=.010, budget=900000, crease=200, grid=2e5, small=0), 1: dict(err=.0005, nw=.016, budget=345000, crease=60, grid=1e5, small=.0008),
          2: dict(err=.003, nw=.035, budget=100000, crease=1.4, grid=2e3, small=.030), 3: dict(err=.014, nw=.07, budget=16000, crease=.6, grid=3e2, small=.11)}
# (class, test on the material record). First match wins; anything new falls through to "solid", whose look comes from the baked textures.
CLASSES = [
    ("paint", lambda m: m["name"].startswith("Paint")),
    ("carbon", lambda m: "Carbon" in m["name"]),
    ("tyre", lambda m: m["name"] == "Tire"),
    ("rotor", lambda m: m["name"].startswith("Rotor")),
    ("lamp", lambda m: bool(m.get("glow"))),
    ("glass", lambda m: m["clear"] or m.get("transmission", 0) > .3),
    ("solid", lambda m: True)]


GLOSS = {"paint": 8, "carbon": 4, "glass": 6}          # surfaces that mirror their surroundings show a wrong normal long before a wrong outline


FINE = {"P992_Lamp_Script": .25, "P992_Lamp_Line": .3, "P992_Lamp_LineOut": .3, "P992_Lamp_LineBrake": .3, "P992_Lamp_LineSide": .3, "PlateSilver": .5}      # small, bright and looked at: letters and the light bar keep their edges
fine = None                                                    # the same per material number


def klass(m):
    return next(k for k, f in CLASSES if f(m))


def weld(V, T, N, M, crease=200, grid=2e5):
    """One point per different (position, normal, material). crease: how finely normals are told apart (small = hard edges melt together, for far levels)."""
    q = np.concatenate([np.rint(V[T.ravel()] * grid), np.rint(N.reshape(-1, 3) * crease), np.repeat(M, 3)[:, None]], 1).astype(np.int32)
    v = np.ascontiguousarray(q).view(np.dtype((np.void, q.shape[1] * 4))).ravel()
    _, first, inv = np.unique(v, return_index=True, return_inverse=True)
    I = inv.reshape(-1, 3); ok = (I[:, 0] != I[:, 1]) & (I[:, 1] != I[:, 2]) & (I[:, 0] != I[:, 2])
    return V[T.ravel()[first]].astype(np.float32), N.reshape(-1, 3)[first].astype(np.float32), I[ok].astype(np.uint32), np.repeat(M, 3)[first], ok


def compact(P, N, I, M):
    u, inv = np.unique(I.ravel(), return_inverse=True)
    return P[u], N[u], inv.reshape(-1, 3).astype(np.uint32), M[u]


def simplify(P, N, I, M, err, nw, target=0):
    if len(I) < 40:
        return P, N, I, M
    mats = np.unique(M)
    if len(mats) > 1:                                   # one material at a time: its number must not blend
        out = [simplify(*compact(P, N, I[M[I[:, 0]] == k], M), err, nw, target) for k in mats]
        b = np.cumsum([0] + [len(o[0]) for o in out])
        return tuple(np.concatenate([o[j] + (b[i] if j == 2 else 0) for i, o in enumerate(out)]).astype(np.uint32 if j == 2 else out[0][j].dtype) for j in range(4))
    dst = np.zeros(I.size, np.uint32)
    n = mo.simplify_with_attributes(dst, I.ravel().copy(), P, N, np.full(3, nw, np.float32), target_index_count=int(target) * 3, target_error=float(err), options=mo.SIMPLIFY_ERROR_ABSOLUTE, result_error=np.zeros(1, np.float32))
    J = dst[:n].reshape(-1, 3)
    return compact(P, N, J, M) if len(J) else (P[:0], N[:0], J, M[:0])


def drop_small(P, N, I, M, size):
    """Loose pieces (joined through equal positions) smaller than `size` go."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    if not size or not len(I):
        return P, N, I, M
    _, w = np.unique(np.rint(P * 2e4).astype(np.int32), axis=0, return_inverse=True); w = w.ravel(); J = w[I]
    _, c = connected_components(coo_matrix((np.ones(len(J) * 2), (np.r_[J[:, 0], J[:, 1]], np.r_[J[:, 1], J[:, 2]])), shape=(w.max() + 1,) * 2), False)
    lo, hi = np.full((c.max() + 1, 3), 9e9), np.full((c.max() + 1, 3), -9e9); np.minimum.at(lo, c[w], P); np.maximum.at(hi, c[w], P)
    keep = (np.linalg.norm(hi - lo, axis=1) >= size)[c[J[:, 0]]]
    return compact(P, N, I[keep], M) if keep.any() else (P[:0], N[:0], I[:0], M[:0])


def sloppy(a):
    """Last resort for the far level: grilles and their holes cannot be collapsed edge by edge."""
    (P, N, I, M), share = a
    if len(I) < 300:
        return P, N, I, M
    dst = np.zeros(I.size, np.uint32); n = mo.simplify_sloppy(dst, I.ravel().copy(), P, target_index_count=int(len(I) * share) * 3, target_error=1.0)
    return compact(P, N, dst[:n].reshape(-1, 3), M)


def job(a):
    key, V, T, N, M, lod, k = a; t = time.time(); L = LEVELS[lod]
    P, N, I, M, _ = weld(V, T, N, M, L["crease"], L["grid"]); n0 = len(I)
    P, N, I, M = drop_small(P, N, I, M, L["small"])
    tol = 6 * k if key[3] == "in" else k ** .5; gloss = 1 if key[3] == "in" else GLOSS.get(key[2], 2.5)
    P, N, I, M = simplify(P, N, I, M, L["err"] * tol, L["nw"] * gloss)
    return key, n0, (P, N, I, M), time.time() - t


def merged(d):
    """Inside and outside of one class go into one surface again."""
    out = {}
    for k in sorted({k.rsplit("|", 1)[0] for k in d}):
        R = [d[q] for q in (k + "|out", k + "|in") if q in d]; b = np.cumsum([0] + [len(r[0]) for r in R])
        out[k] = tuple(np.concatenate([r[j] + (b[i] if j == 2 else 0) for i, r in enumerate(R)]).astype(np.uint32 if j == 2 else R[0][j].dtype) for j in range(4))
    return out


def main(raw, out, levels):
    global fine
    os.makedirs(out, exist_ok=True); t0 = time.time(); Z = np.load(os.path.join(raw, "raw.npz")); J = json.load(open(os.path.join(raw, "raw.json")))
    kl = np.array([klass(m) for m in J["materials"]])
    fine = np.array([FINE.get(m["name"], 1.) for m in J["materials"]]); chase = np.load(os.path.join(raw, "chase.npz"))
    seen = os.path.join(raw, "seen.npz"); seen = np.load(seen) if os.path.exists(seen) else {}
    cabin = np.array([o["part"] == "interior" for o in J["objects"]])
    jobs = []
    for node in sorted({k.split("|")[0] for k in Z.files}):
        V, T, N, M, O = (Z[node + "|" + c] for c in "VTNMO")
        near = chase[node]                                       # level 1 is the chase camera's: it leaves out what that camera never sees
        if node in seen:
            T, N, M, O, near = (x[seen[node]] for x in (T, N, M, O, near))
        c = kl[M]; inside = cabin[O]
        for k in np.unique(c):
            for part in ("out", "in"):                   # the cabin is seen through dark glass: six times the tolerance, nothing at the far level
                s = (c == k) & (inside == (part == "in"))
                for q, some in ((s, [l for l in levels if l != 1 and (part == "out" or l < 3)]), (s & near, [l for l in levels if l == 1])):
                    if q.any() and some:
                        u, inv = np.unique(T[q], return_inverse=True); g = (V[u], inv.reshape(-1, 3), N[q], M[q]); jobs += [((lod, node, str(k), part), *g, lod, 1.0) for lod in some]
    jobs.sort(key=lambda j: -len(j[2]))
    data, tot = {l: {} for l in levels}, {l: 0 for l in levels}
    with ProcessPoolExecutor(4) as ex:
        for k in (1, 1.5, 2.2, 3, 9):                    # a level over its budget is made again with more tolerance
            todo = [j[:6] + (k,) for j in jobs if tot[j[5]] == 0 or tot[j[5]] > LEVELS[j[5]]["budget"]]
            for l in {j[5] for j in todo}:
                tot[l] = 0; data[l] = {}
            for (lod, node, c, part), n0, r, dt in ex.map(job, todo, chunksize=1):
                data[lod][node + "|" + c + "|" + part] = r; tot[lod] += len(r[2]); print(f"L{lod} x{k} {node} {c} {part}: {n0} -> {len(r[2])} ({dt:.1f}s)")
            print("PASS", k, tot)
        for l in levels:
            if tot[l] > LEVELS[l]["budget"]:
                ks = list(data[l]); data[l] = dict(zip(ks, ex.map(sloppy, [(data[l][k], LEVELS[l]["budget"] * .95 / tot[l]) for k in ks]))); tot[l] = sum(len(r[2]) for r in data[l].values())
    for l in levels:
        np.savez(os.path.join(out, f"L{l}.npz"), **{k + "|" + c: x for k, r in merged(data[l]).items() for c, x in zip("PNIM", r)})
    print("TOTAL", tot, round(time.time() - t0, 1), "s")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], [int(x) for x in sys.argv[3:]] or list(LEVELS))
