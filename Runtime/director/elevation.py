"""Heights: public terrain tiles (AWS Open Data 'elevation-tiles-prod', terrarium), and one height per road sample that is smooth across junctions, bridges and tunnels."""
import concurrent.futures as cf, io, math, os, re, time, urllib.request
import numpy as np
from osm_prep import GEO


class Terrain:
    def __init__(self, inv, x0, y0, x1, y1, z=14):
        from PIL import Image
        c = np.stack(inv.transform([x0, x1, x0, x1], [y0, y0, y1, y1]), -1); self.inv, self.n = inv, 2 ** z
        t = self._t(c[:, 0], c[:, 1]); self.i0, self.j0 = np.floor(t.min(0)).astype(int); i1, j1 = np.floor(t.max(0)).astype(int)
        d = os.path.join(GEO, "_dl", "terrarium"); os.makedirs(d, exist_ok=True)
        self.a = np.zeros(((j1 - self.j0 + 1) * 256, (i1 - self.i0 + 1) * 256), np.float32)

        def one(ij):
            f = f"{d}/{z}_{ij[0]}_{ij[1]}.png"
            if not os.path.exists(f):
                for k in range(6):
                    try: b = urllib.request.urlopen(f"https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{ij[0]}/{ij[1]}.png", timeout=60).read(); break
                    except OSError:
                        if k == 5: raise
                        time.sleep(2 ** k)
                open(f, "wb").write(b)
            p = np.asarray(Image.open(f).convert("RGB")).astype(np.float32)
            return ij, p[..., 0] * 256 + p[..., 1] + p[..., 2] / 256 - 32768
        with cf.ThreadPoolExecutor(8) as ex:
            for (i, j), p in ex.map(one, [(i, j) for i in range(self.i0, i1 + 1) for j in range(self.j0, j1 + 1)]):
                self.a[(j - self.j0) * 256:(j - self.j0 + 1) * 256, (i - self.i0) * 256:(i - self.i0 + 1) * 256] = p

    def _t(self, lo, la):
        return np.stack([(np.asarray(lo) + 180) / 360 * self.n, (1 - np.arcsinh(np.tan(np.radians(la))) / math.pi) / 2 * self.n], -1)

    def __call__(self, xy):
        from scipy.ndimage import map_coordinates
        lo, la = self.inv.transform(xy[:, 0], xy[:, 1]); t = self._t(lo, la)
        return map_coordinates(self.a, [(t[:, 1] - self.j0) * 256 - .5, (t[:, 0] - self.i0) * 256 - .5], order=1, mode="nearest")


def solve(edges, terrain, peaks, step=12.0):
    """edges: dicts {xy, a, b (junction ids), bridge, tunnel, layer, name}. Adds e['zs'], e['zv'] (distance, height); returns junction heights."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.linalg import spsolve
    J = {}
    for e in edges:
        for k in (e["a"], e["b"]):
            J.setdefault(k, len(J))
    n = len(J); XY, W = [None] * n, [1.0] * n
    for e in edges:
        d = np.r_[0, np.cumsum(np.hypot(*np.diff(e["xy"], axis=0).T))]; m = max(int(d[-1] / step), 1); e["zs"] = np.linspace(0, d[-1], m + 1)
        P = np.stack([np.interp(e["zs"], d, e["xy"][:, i]) for i in (0, 1)], -1); fly = e["bridge"] or e["tunnel"]
        ids = [J[e["a"]], *range(n, n + m - 1), J[e["b"]]]; n += m - 1; e["ids"] = ids
        XY += list(P[1:-1]); W += [0.0 if fly else 1.0] * (m - 1)
        for k, q in ((ids[0], P[0]), (ids[-1], P[-1])):
            XY[k] = q
            if fly: W[k] = min(W[k], 0.02)
    XY = np.array(XY); W = np.array(W); h = np.maximum(terrain(XY), 0.6); T = h.copy()
    for e in edges:
        if not (e["bridge"] or e["tunnel"]): continue
        ids = np.array(e["ids"]); L = e["zs"][-1]
        pk = next((v for k, v in peaks.items() if e["bridge"] and re.search(k, e["name"] or "")), None)
        if e["bridge"] and L > 40:
            t = pk if pk is not None else h[ids].min() + 6.0 * max(e["layer"], 1)
            k = ids[1:-1] if len(ids) > 2 else ids
            s = np.minimum(e["zs"], L - e["zs"])[1:-1] if len(ids) > 2 else np.array([L / 2, L / 2])
            T[k] = np.minimum(t, h[ids[[0, -1]]].min() + 0.045 * (s + 40)); W[k] = 0.15
        elif e["tunnel"] and L > 40:
            k = ids[1:-1] if len(ids) > 2 else ids
            s = np.minimum(e["zs"], L - e["zs"])[1:-1] if len(ids) > 2 else np.array([L / 2, L / 2])
            T[k] = h[k] - np.minimum(7.0 if L < 600 else 22.0, 0.04 * s); W[k] = 0.15
    r, c, v, q = [], [], [], 0
    for e in edges:                                      # little change of grade along an edge, moderate grade everywhere
        i = e["ids"]; st = max(e["zs"][1], 1.0)
        for k in range(1, len(i) - 1):
            r += [q] * 3; c += [i[k - 1], i[k], i[k + 1]]; v += [60 / st, -120 / st, 60 / st]; q += 1
        for k in range(len(i) - 1):
            r += [q] * 2; c += [i[k], i[k + 1]]; v += [-24.0 / st, 24.0 / st]; q += 1
    from scipy.spatial import cKDTree                    # roads that cross without meeting: at least 5.6 m between them, the higher layer on top
    own = np.full(n, -1); lev = np.zeros(n); at = np.zeros(n)
    for m, e in enumerate(edges):
        k = np.array(e["ids"]); own[k[1:-1]] = m; lv = e["layer"] + (0.5 if e["bridge"] else 0) - (0.5 if e["tunnel"] else 0)
        lev[k[1:-1]] = lv
        for t in (k[0], k[-1]): lev[t] = lv if abs(lv) > abs(lev[t]) else lev[t]
    pa = cKDTree(XY).query_pairs(9.0, output_type="ndarray"); pr = pa[lev[pa[:, 0]] != lev[pa[:, 1]]]
    hd = np.zeros((n, 2)); cl = np.zeros(n)                # the map gives both the same level although they cross: the ramp goes over the main road
    for m, e in enumerate(edges):
        k = np.array(e["ids"]); g = np.gradient(XY[k], axis=0) if len(k) > 1 else np.zeros((1, 2)); hd[k] = g / np.maximum(np.hypot(*g.T), 1e-9)[:, None]; cl[k[1:-1]] = 1 + ("link" in e.get("kind", "")) + 1e-4 * m
    eq = pa[(lev[pa[:, 0]] == lev[pa[:, 1]]) & (cl[pa[:, 0]] > 0) & (cl[pa[:, 1]] > 0) & (own[pa[:, 0]] != own[pa[:, 1]])]; eq = eq[(np.abs((hd[eq[:, 0]] * hd[eq[:, 1]]).sum(1)) < 0.95) & (np.hypot(*(XY[eq[:, 0]] - XY[eq[:, 1]]).T) < 8.0)]; pr = np.r_[pr, eq]; lev = lev + cl * 1e-3
    joined = {}
    for e in edges:
        for x in e["ids"]: joined.setdefault(x, set()).update((J[e["a"]], J[e["b"]]))
    pr = np.array([p for p in pr if not joined[p[0]] & joined[p[1]]], int).reshape(-1, 2); up = np.where(lev[pr[:, 0]] > lev[pr[:, 1]], pr[:, 0], pr[:, 1]); dn = pr.sum(1) - up
    D = coo_matrix((W * W + 1e-6, (range(n), range(n))), shape=(n, n)).tocsr(); A = coo_matrix((v, (r, c)), shape=(q, n)).tocsr(); M = (A.T @ A * 0.12 + D).tocsc(); b = (W * W + 1e-6) * T
    z = spsolve(M, b); wgt = np.zeros(len(up)); s0, s1, sl = (np.concatenate([x for x in q]) for q in zip(*[(e["ids"][:-1], e["ids"][1:], np.diff(e["zs"])) for e in edges])); sg = np.zeros(len(s0)); lim = np.where(sl < 3, 0.10, 0.12)
    for it in range(24):                                 # also: no steeper than about 13 %
        low = z[up] - z[dn] < 5.6; wgt[low] = np.maximum(wgt[low] * 3, 0.5); gr = (z[s1] - z[s0]) / np.maximum(sl, 0.2); st = np.abs(gr) > lim + 0.01; sg[st] = np.minimum(np.maximum(sg[st] * 6, 40.0), 1e6)
        if not low.any() and not st.any(): break
        k, g = wgt > 0, sg > 0; a1, a2, nk, ng = np.r_[up[k], s1[g]], np.r_[dn[k], s0[g]], int(k.sum()), int(g.sum()); m = nk + ng; w = np.r_[wgt[k], sg[g] / np.maximum(sl[g], 0.5)]; t = np.r_[np.full(nk, 6.2), np.sign(gr[g]) * np.minimum(np.abs(gr[g]), lim[g]) * sl[g]]
        B = coo_matrix((np.r_[np.ones(m), -np.ones(m)], (np.r_[range(m), range(m)], np.r_[a1, a2])), shape=(m, n)).tocsr(); w2 = coo_matrix((w, (range(m),) * 2)).tocsr()
        z = spsolve((M + B.T @ w2 @ B).tocsc(), b + B.T @ (w * t))
    gr = np.abs(z[s1] - z[s0]) / np.maximum(sl, 0.2); print("   steeper than 15 %:", int((gr[sl > 3] > 0.15).sum()), "of", len(gr), "pieces; steepest", round(float(gr[sl > 3].max()), 2))
    print("   crossings of roads on different levels:", len(up), "too low after solving:", int((z[up] - z[dn] < 4.2).sum()))
    for e in edges:
        e["zv"] = z[e["ids"]]
    return {k: float(z[i]) for k, i in J.items()}
