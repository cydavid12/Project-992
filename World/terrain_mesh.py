"""Adaptive watertight grids, MeshData, free-standing rock and small ground cover. bpy is only needed to make objects."""
import numpy as np
from terrain_core import TAU, cell_rand, facets, fbm, perlin, rand2, resample, smooth, worley


class MeshData:
    """faces: list of int arrays (n,3) or (n,4). attrs: per-vertex floats. mats: optional face material index per array."""
    def __init__(self, verts, faces, attrs=None, uv=None):
        self.verts = np.asarray(verts, float)
        self.faces = [np.asarray(f, np.int64) for f in (faces if isinstance(faces, (list, tuple)) else [faces]) if len(f)]
        self.attrs = dict(attrs or {}); self.uv = uv

    def triangles(self):
        return np.concatenate([f if f.shape[1] == 3 else np.r_[f[:, [0, 1, 2]], f[:, [0, 2, 3]]] for f in self.faces])

    def normals(self):
        t = self.triangles(); v = self.verts
        n = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])
        out = np.stack([sum(np.bincount(t[:, k], n[:, a], len(v)) for k in range(3)) for a in range(3)], 1)
        return out / np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-12)

    def transformed(self, scale=1.0, rot_z=0.0, offset=(0, 0, 0)):
        c, s = np.cos(rot_z), np.sin(rot_z)
        v = self.verts * scale @ np.array([[c, s, 0], [-s, c, 0], [0, 0, 1]]) + offset
        return MeshData(v, self.faces, self.attrs, self.uv)

    def build(self, collection, name, material=None, origin=(0, 0, 0), smooth_shade=True, sharp_deg=None):
        import bpy
        me = bpy.data.meshes.new(name)
        nq = [len(f) for f in self.faces]; k = [f.shape[1] for f in self.faces]
        me.vertices.add(len(self.verts))
        me.vertices.foreach_set("co", (self.verts - origin).astype(np.float32).ravel())
        loops = np.concatenate([f.ravel() for f in self.faces]).astype(np.int32)
        sizes = np.repeat(k, nq)
        me.loops.add(len(loops)); me.loops.foreach_set("vertex_index", loops)
        me.polygons.add(len(sizes))
        me.polygons.foreach_set("loop_start", np.r_[0, np.cumsum(sizes)[:-1]].astype(np.int32))
        me.update(calc_edges=True)
        for n, a in self.attrs.items():
            me.attributes.new(n, "FLOAT", "POINT").data.foreach_set("value", np.asarray(a, np.float32))
        if self.uv is not None:
            me.uv_layers.new(name="UVMap").data.foreach_set("uv", np.asarray(self.uv, np.float32)[loops].ravel())
        me.shade_smooth() if smooth_shade else me.shade_flat()
        if sharp_deg:
            me.set_sharp_from_angle(angle=np.radians(sharp_deg))
        if material:
            me.materials.append(material)
        ob = bpy.data.objects.new(name, me)
        ob.location = origin
        collection.objects.link(ob)
        return ob


def merge(items):
    off = 0; F, V = [], []
    names = set().union(*[m.attrs for m in items])
    for m in items:
        F += [f + off for f in m.faces]; V.append(m.verts); off += len(m.verts)
    A = {n: np.concatenate([m.attrs.get(n, np.zeros(len(m.verts))) for m in items]) for n in names}
    by = [np.concatenate([f for f in F if f.shape[1] == k]) for k in (3, 4) if any(f.shape[1] == k for f in F)]
    return MeshData(np.concatenate(V), by, A)


# ------------------------------------------------------------------ adaptive grid

class Frame:
    """Grid axes. On a road lap, a runs along the lap step so that the grid closes on itself."""
    def __init__(self, origin=(0, 0), angle=0.0):
        self.o = np.asarray(origin, float); self.c, self.s = np.cos(angle), np.sin(angle)

    def world(self, a, b):
        return self.o[0] + a * self.c - b * self.s, self.o[1] + a * self.s + b * self.c

    def local(self, x, y):
        x, y = np.asarray(x, float) - self.o[0], np.asarray(y, float) - self.o[1]
        return x * self.c + y * self.s, -x * self.s + y * self.c


def adaptive_grid(frame, a0, b0, root, na, nb, target, levels, wrap=False, keep=None):
    """Quadtree with 2:1 balance and no cracks. target(x, y, r) -> wanted cell size at the nearest point within r.
    Returns a, b, cell size per vertex, [quads, tris]. With wrap, both ends carry the same vertices one lap apart."""
    S = 1 << levels; NA = na * S; big = np.int64(nb * S + 1)

    def nbrs(ix, iy, n0, n1):
        X = np.concatenate([ix + i for i in (-1, 0, 1) for _ in range(3)]); Y = np.concatenate([iy + j for _ in range(3) for j in (-1, 0, 1)])
        if wrap:
            X = X % n0
        ok = (X >= 0) & (X < n0) & (Y >= 0) & (Y < n1)
        return X[ok], Y[ok]
    key = lambda ix, iy: ix * big + iy
    un = lambda k: (k // big, k % big)
    ix, iy = (q.ravel() for q in np.meshgrid(np.arange(na, dtype=np.int64), np.arange(nb, dtype=np.int64), indexing="ij"))
    if keep is not None:
        x, y = frame.world(a0 + (ix + .5) * root, b0 + (iy + .5) * root)
        m = keep(x, y, root * .75); ix, iy = ix[m], iy[m]
    roots = key(ix, iy); R = []
    cur = roots
    for l in range(levels):
        c = root / (1 << l); i, j = un(cur)
        x, y = frame.world(a0 + (i + .5) * c, b0 + (j + .5) * c)
        r = cur[target(x, y, c * .71) < c * .75]
        R.append(r); i, j = un(r)
        cur = np.concatenate([key(2 * i + p, 2 * j + q) for p in (0, 1) for q in (0, 1)]) if len(r) else r
    for l in range(len(R) - 2, -1, -1):
        if len(R[l + 1]):
            i, j = nbrs(*un(R[l + 1]), na << (l + 1), nb << (l + 1))
            R[l] = np.union1d(R[l], np.unique(key(i // 2, j // 2)))
            if l == 0 and keep is not None:
                R[0] = np.intersect1d(R[0], roots)
    L = []
    cur = roots
    for l in range(levels + 1):
        r = R[l] if l < levels else cur[:0]
        r = np.intersect1d(r, cur)
        leaf = np.setdiff1d(cur, r, assume_unique=False)
        L.append((l, *un(leaf))); i, j = un(r)
        cur = np.concatenate([key(2 * i + p, 2 * j + q) for p in (0, 1) for q in (0, 1)]) if len(r) else r
    I = np.concatenate([i << (levels - l) for l, i, j in L]); J = np.concatenate([j << (levels - l) for l, i, j in L])
    W = np.concatenate([np.full(len(i), 1 << (levels - l), np.int64) for l, i, j in L])
    ca, cb = np.stack([I, I + W, I + W, I], 1), np.stack([J, J, J + W, J + W], 1)
    mod = (lambda k: np.where(k // big >= NA, k - NA * big, k)) if wrap else (lambda k: k)
    corner = key(ca, cb); have = np.unique(mod(corner))
    h = W // 2
    mid = np.stack([key(I + h, J), key(I + W, J + h), key(I + h, J + W), key(I, J + h)], 1)
    split = np.isin(mod(mid), have) & (W > 1)[:, None]
    fan = split.any(1)
    centre = key(I + h, J + h)[fan]
    allk = np.unique(np.concatenate([corner.ravel(), mid[split], centre]))
    at = lambda k: np.searchsorted(allk, k)
    tris = []
    cf, mf, sf, ce = corner[fan], mid[fan], split[fan], at(centre)
    for e in range(4):
        p, q, m, s = at(cf[:, e]), at(cf[:, (e + 1) % 4]), mf[:, e], sf[:, e]
        tris += [np.stack([p[~s], q[~s], ce[~s]], 1), np.stack([p[s], at(m[s]), ce[s]], 1), np.stack([at(m[s]), q[s], ce[s]], 1)]
    size = np.full(len(allk), np.inf)
    quads = at(corner)
    np.minimum.at(size, quads.ravel(), np.repeat(W * (root / S), 4))
    size[at(centre)] = (W * (root / S))[fan] / 2
    ka, kb = un(allk); u = root / S
    size[~np.isfinite(size)] = u
    return a0 + ka * u, b0 + kb * u, size, [quads[~fan], np.concatenate(tris)]


# ------------------------------------------------------------------ rock

def _ico(detail):
    p = (1 + 5 ** .5) / 2
    v = np.array([[-1, p, 0], [1, p, 0], [-1, -p, 0], [1, -p, 0], [0, -1, p], [0, 1, p], [0, -1, -p], [0, 1, -p],
                  [p, 0, -1], [p, 0, 1], [-p, 0, -1], [-p, 0, 1]], float)
    f = np.array([[0, 11, 5], [0, 5, 1], [0, 1, 7], [0, 7, 10], [0, 10, 11], [1, 5, 9], [5, 11, 4], [11, 10, 2], [10, 7, 6], [7, 1, 8],
                  [3, 9, 4], [3, 4, 2], [3, 2, 6], [3, 6, 8], [3, 8, 9], [4, 9, 5], [2, 4, 11], [6, 2, 10], [8, 6, 7], [9, 8, 1]])
    v /= np.linalg.norm(v, axis=1, keepdims=True)
    for _ in range(detail):
        e = np.sort(np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]]), 1)
        u, inv = np.unique(e, axis=0, return_inverse=True); inv = inv.ravel()
        m = v[u].sum(1); m /= np.linalg.norm(m, axis=1, keepdims=True)
        n = len(f); a, b, c = (inv[k * n:(k + 1) * n] + len(v) for k in range(3))
        v = np.r_[v, m]
        f = np.concatenate([np.stack(t, 1) for t in ((f[:, 0], a, c), (f[:, 1], b, a), (f[:, 2], c, b), (a, b, c))])
    return v, f


def boulder(size=1.0, seed=0, detail=3, angular=0.7):
    """Rock cut by random fracture planes, then worn at the edges. `size` is the longest diameter."""
    rng = np.random.default_rng(seed)
    v, f = _ico(detail)
    n = rng.normal(size=(16, 3)); n /= np.linalg.norm(n, axis=1, keepdims=True)
    h = rng.uniform(0.55, 0.98, 16)
    c = np.maximum(v @ n.T, 1e-3); r = np.minimum(h / c, 4.0)
    k = 5 + 26 * angular                                              # sharp planes for angular, rounded for worn
    r = (r ** -k).sum(1) ** (-1 / k)
    r = r * (1 + 0.05 * perlin(v[:, 0] * 2.3 + v[:, 2], v[:, 1] * 2.3 - v[:, 2], seed) + 0.02 * perlin(v[:, 0] * 7 + 3 * v[:, 2], v[:, 1] * 7, seed + 1))
    p = v * r[:, None] * np.array([1, rng.uniform(.62, .95), rng.uniform(.45, .75)])
    p *= size / np.ptp(p, axis=0).max()
    one = np.ones(len(p))
    return MeshData(p, f, {"rock": one, "moss": 0.0 * one})


def boulder_set(n=6, seed=0, detail=3, angular=0.7):
    return [boulder(1.0, seed * 31 + i, detail, np.clip(angular + 0.25 * (rand2(i, seed, 5) - .5), 0, 1)) for i in range(n)]


def _sheet(nu, nv, close=False):
    i, j = np.meshgrid(np.arange(nu if close else nu - 1), np.arange(nv - 1), indexing="ij"); i, j = i.ravel(), j.ravel()
    k = (i + 1) % nu
    return np.stack([i * nv + j, k * nv + j, k * nv + j + 1, i * nv + j + 1], 1)


def _rock_masks(n, z, style):
    up = np.clip(n[:, 2], -1, 1)
    veg = smooth(.62, .85, up) * (0 if style in ("lava", "desert", "snow") else 1)
    return {"rock": 1 - veg, "moss" if style in ("iceland", "norway", "lava") else "grass": veg}


def cliff(path, height=60, base_z=0, seed=0, style="norway", cell=1.0, strata=0.5, joints=0.6, overhang=0.15, lean_deg=8,
          closed=False, top_blend=6):
    p = np.asarray(path, float); n = len(p)
    H = np.broadcast_to(np.asarray(height, float), n); Z = np.broadcast_to(np.asarray(base_z, float), n)
    q = np.c_[p[:, :2], H, Z]
    if closed:
        q = np.r_[q, q[:1]]
    q, s = resample(q, cell)
    if closed:
        q, s = q[:-1], s[:-1]
    t = (np.roll(q[:, :2], -1, 0) - np.roll(q[:, :2], 1, 0)) if closed else np.gradient(q[:, :2], axis=0)
    t /= np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-9); nor = np.c_[t[:, 1], -t[:, 0]]
    m = max(4, int(q[:, 2].max() / cell)); f = np.linspace(0, 1, m)
    s, f = s[:, None], f[None]; h = q[:, 2:3]; z = f * h
    per = (lambda w: (q[:, 0:1] / w + 5.3, q[:, 1:2] / w)) if closed else (lambda w: (s / w, 0 * s))
    lay = 9.0; warp = 1.5 * fbm(per(60)[0] + z / 90, per(60)[1] + z / 200, 3, seed=seed)
    zz = (z + warp) / lay; i = np.floor(zz); r = zz - i
    ledge = (0.6 - 0.9 * smooth(0, .2, r) + 0.5 * r) * (0.4 + rand2(i, 0 * i, seed + 2))        # hard bands project, soft notches recede
    o = strata * 1.6 * ledge * np.minimum(cell * 1.5, 1.5)
    for w, a in ((17, 3.4), (6, 1.3), (2.2, .42)):
        if w > 1.8 * cell:
            sx, sy = per(w); o = o + joints * a * facets(sx + 3.1 * sy, sy * 1.7 + z / (w * 1.9), seed + int(w))
    o = o + overhang * 9 * fbm(per(40)[0], per(40)[1] + z / 40, 3, seed=seed + 7) - np.tan(np.radians(lean_deg)) * z
    tb = max(top_blend, .01); o = o - tb * smooth(h - tb, h, z) ** 2
    V = np.stack([q[:, 0:1] + nor[:, 0:1] * o, q[:, 1:2] + nor[:, 1:2] * o, np.broadcast_to(q[:, 3:4] + z, o.shape)], -1)
    v = V.reshape(-1, 3); F = [_sheet(len(q), m, closed)]
    if closed:                                                                                 # domed cap
        rim = np.arange(len(q)) * m + m - 1; c = v[rim].mean(0); rings = 6; prev = rim
        for k in range(1, rings):
            w = 1 - k / rings; ring = c + (v[rim] - c) * w; ring[:, 2] += 0.05 * h[:, 0] * (1 - w * w) * .5 + .6 * perlin(ring[:, 0] / 4, ring[:, 1] / 4, seed)
            idx = np.arange(len(rim)) + len(v); v = np.r_[v, ring]
            F.append(np.stack([prev, np.roll(prev, -1), np.roll(idx, -1), idx], 1)); prev = idx
        v = np.r_[v, [c + [0, 0, .025 * h.mean()]]]
        F.append(np.stack([prev, np.roll(prev, -1), np.full(len(prev), len(v) - 1)], 1))
        a = F[0][len(F[0]) // 2]; e = np.cross(v[a[1]] - v[a[0]], v[a[3]] - v[a[0]])[:2] @ (v[a[0]] - c)[:2]
        if e < 0:
            F = [g[:, ::-1] for g in F]
    F = [np.concatenate([g for g in F if g.shape[1] == k]) for k in (3, 4) if any(g.shape[1] == k for g in F)]
    out = MeshData(v, F); nn = out.normals(); out.attrs = _rock_masks(nn, v[:, 2], style)
    return out


def basalt_columns(path, height=14, depth=5, radius=0.55, base_z=0, seed=0, broken=0.5, lean_deg=0):
    """Packed prisms from a relaxed point set: neighbours share walls, tops break in steps, cross joints ring the shafts."""
    p = np.asarray(path, float); H = np.broadcast_to(np.asarray(height, float), len(p)); Z = np.broadcast_to(np.asarray(base_z, float), len(p))
    q, s = resample(np.c_[p[:, :2], H, Z], min(1.0, radius))
    nu, nv = int(s[-1] / (radius * 1.74)) + 1, max(2, int(depth / (radius * 1.5)))
    I, J = np.meshgrid(np.arange(-1, nu + 1), np.arange(-1, nv + 1), indexing="ij")
    wob = lambda k: (rand2(I, J, seed + k) - .5) * .42 * radius
    cu, cv = (I + .5 * (J % 2)) * radius * 1.74 + wob(1), J * radius * 1.5 + wob(2)
    out = []; lean = np.tan(np.radians(lean_deg))
    hexa = [[(1, 0), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1)], [(1, 0), (1, 1), (0, 1), (-1, 0), (0, -1), (1, -1)]]
    for i in range(1, nu):
        for j in range(1, nv + 1):
            nb = [(cu[i + a, j + b], cv[i + a, j + b]) for a, b in hexa[J[i, j] % 2] if j + b < nv + 2]
            if len(nb) < 6:
                nb += [(cu[i, j], cv[i, j] + 1.5 * radius)] * (6 - len(nb))
            nb = np.array(nb); c = np.array([cu[i, j], cv[i, j]])
            cor = (c + nb + np.roll(nb, -1, 0)) / 3 ; cor = c + (cor - c) * .985
            sc = np.clip(cor[:, 0], 0, s[-1]); at = np.stack([np.interp(sc, s, q[:, k]) for k in range(4)], 1)
            tx, ty = np.interp(sc + .5, s, q[:, 0]) - np.interp(sc - .5, s, q[:, 0]), np.interp(sc + .5, s, q[:, 1]) - np.interp(sc - .5, s, q[:, 1])
            L = np.hypot(tx, ty) + 1e-9; xy = at[:, :2] - np.c_[ty / L, -tx / L] * cor[:, 1:2]
            front = 1 - (j - 1) / max(nv - 1, 1); st = rand2(i, j, seed + 5)
            top = at[:, 2].mean() * (1 - broken * front * (.25 + .75 * st) * smooth(.15, .8, .5 + .5 * perlin(i / 6., j / 3., seed + 6) + .3 * front))
            nj = max(2, int(top / (radius * 2.2))); zs = np.sort(np.r_[0, (np.arange(1, nj) + .5 * (rand2(np.arange(1, nj), i * 97 + j, seed) - .5)) * top / nj, top])
            rings = []
            for k, zk in enumerate(zs):
                for dz, sh in (((-.02, 1.0), (.02, .965), (.06, 1.0)) if 0 < k < len(zs) - 1 else ((0, 1.0),)):
                    rings.append(np.c_[c_xy(xy, sh) - lean * (zk + dz) * np.c_[ty / L, -tx / L], at[:, 3] + zk + dz])
            m = len(rings); v = np.stack(rings, 1).reshape(-1, 3)
            v = np.r_[v, [v[np.arange(6) * m + m - 1].mean(0) + [0, 0, .03 * radius]]]
            tr = np.arange(6) * m + m - 1; e = _sheet(6, m, True); cap = np.stack([tr, np.roll(tr, -1), np.full(6, 6 * m)], 1)
            u = v[e[0]]; o = np.cross(u[1] - u[0], u[3] - u[0])[:2] @ (u[0] - v[-1])[:2]
            if o < 0:
                e = e[:, ::-1]; cap = cap[:, ::-1]
            out.append(MeshData(v, [cap, e]))
    r = merge(out); r.attrs = {"rock": np.ones(len(r.verts)), "moss": np.zeros(len(r.verts))}
    return r


def c_xy(xy, k):
    c = xy.mean(0)
    return c + (xy - c) * k


def floating_rock(radius=60, thickness=70, seed=0, top_relief=8, elong=1.3, cell=1.5, style="floating"):
    nu = max(24, int(TAU * radius / cell)); nr = max(6, int(radius / cell)); nz = max(8, int(thickness / cell))
    a = np.arange(nu) * TAU / nu; ca, sa = np.cos(a)[:, None], np.sin(a)[:, None]
    R = radius * (1 + .22 * fbm(ca * 1.4, sa * 1.4, 4, seed=seed))
    r = np.linspace(0, 1, nr)[None, 1:]
    x, y = R * r * ca * elong, R * r * sa
    zt = top_relief * .5 * fbm(x / 40, y / 40, 4, seed=seed + 1) - .06 * radius * r ** 4
    t = np.linspace(0, 1, nz)[None, 1:]
    taper = (1 - t) ** .62 * (1 + .25 * fbm(ca * 2.4 + 2 * t, sa * 2.4, 3, seed=seed + 2)) + .012
    X, Y = R * ca * elong * taper, R * sa * taper; Zb = -thickness * t ** .9 * (1 + .18 * fbm(ca * 3, sa * 3, 3, seed=seed + 3))
    g = sum(w * .11 * facets((np.arctan2(sa, ca) * radius) / w * (1 - t) , Zb / (1.8 * w), seed + int(w)) for w in (radius / 2.5, radius / 6, radius / 14) if w > 2 * cell)
    X, Y = X * (1 + g / 8), Y * (1 + g / 8); Zb = Zb + zt[:, -1:] * (1 - t)
    v = np.concatenate([np.stack([x, y, zt], -1), np.stack([X, Y, Zb], -1)], 1).reshape(-1, 3); m = nr - 1 + nz - 1
    v = np.r_[v, [[0, 0, zt[:, 0].mean()], [0, 0, Zb.min() - 1]]]
    k = np.arange(nu) * m; k2 = np.roll(k, -1); c, b = len(v) - 2, len(v) - 1
    F = [np.concatenate([np.stack([k, k2, np.full(nu, c)], 1)[:, [2, 0, 1]], np.stack([k2 + m - 1, k + m - 1, np.full(nu, b)], 1)]), _sheet(nu, m, True)[:, ::-1]]
    out = MeshData(v, F); n = out.normals(); out.attrs = _rock_masks(n, v[:, 2], style)
    top = np.zeros((nu, m)); top[:, :nr - 1] = 1; out.attrs["top"] = np.r_[top.ravel(), 1, 0]
    return out


def instance(meshdatas, positions, collection, name, scale=(0.5, 1.5), seed=0, normals=None, material=None):
    import bpy
    from mathutils import Euler, Vector
    rng = np.random.default_rng(seed); out = []
    proto = []
    for i, m in enumerate(meshdatas):
        ob = m.build(collection, f"{name}_src{i}", material, sharp_deg=38); proto.append(ob.data); bpy.data.objects.remove(ob)
    for i, p in enumerate(positions):
        ob = bpy.data.objects.new(f"{name}_{i:04d}", proto[rng.integers(len(proto))])
        q = Euler((0, 0, rng.uniform(0, TAU))).to_quaternion()
        if normals is not None:
            q = Vector((0, 0, 1)).rotation_difference(Vector(normals[i])) @ q
        ob.rotation_mode = "QUATERNION"; ob.rotation_quaternion = q
        ob.location = p; ob.scale = [rng.uniform(*scale)] * 3
        collection.objects.link(ob); out.append(ob)
    return out


# ------------------------------------------------------------------ small cover (face instancing: one point mesh per variant)

def tuft(seed=0, height=0.16, blades=26, spread=0.07):
    rng = np.random.default_rng(seed); V, F, T = [], [], []
    for b in range(blades):
        a, r = rng.uniform(0, TAU), spread * rng.uniform(0, 1) ** .5
        h, w = height * rng.uniform(.45, 1.15), rng.uniform(.0016, .0034)
        d = np.array([np.cos(a), np.sin(a)]); lean = rng.uniform(.15, .85) * h; side = np.array([-d[1], d[0]])
        base = d * r; k = len(V) * 1
        for j, t in enumerate((0, .4, .75, 1.0)):
            c = np.r_[base + d * lean * t ** 1.8, h * (t - .18 * t ** 3) - .015]
            ww = w * (1 - .15 * t) if j < 3 else .0002
            for sg in (-1, 1):
                V.append(c + np.r_[side * ww * sg, 0]); T.append(t)
        F += [[k + 2 * j, k + 2 * j + 1, k + 2 * j + 3, k + 2 * j + 2] for j in range(3)]
    return MeshData(np.array(V), np.array(F), {"tip": np.array(T)})


def clump(items, n, radius, seed=0, scale=(.7, 1.3)):
    """Several small things merged into one patch, so that one instance covers more ground."""
    rng = np.random.default_rng(seed); out = []
    for _ in range(n):
        a, r = rng.uniform(0, TAU), radius * rng.uniform(0, 1) ** .6
        out.append(items[rng.integers(len(items))].transformed(rng.uniform(*scale) * (1 - .3 * r / radius), rng.uniform(0, TAU), (r * np.cos(a), r * np.sin(a), 0)))
    return merge(out)


def scatter_faces(collection, name, protos, pos, nor, size, seed=0, material=None, offsets=((0, 0, 0),), origin=(0, 0, 0), heading=None):
    """Face-instanced copies of MeshData or bpy meshes (heading = world direction of their +X): cheap in memory and in object count. `size` scales a unit prototype."""
    import bpy
    rng = np.random.default_rng(seed); which = rng.integers(len(protos), size=len(pos)); out = []
    a = rng.uniform(0, TAU, len(pos)); t = np.stack([np.cos(a), np.sin(a), 0 * a], 1)
    t = t if heading is None else np.array(heading, float)
    t -= nor * (t * nor).sum(1, keepdims=True); t /= np.linalg.norm(t, axis=1, keepdims=True); b = np.cross(nor, t)
    for i, m in enumerate(protos):
        k = which == i
        if not k.any():
            continue
        h = size[k, None] / 2; c = pos[k]; tt, bb = t[k] * h, b[k] * h
        v = np.stack([c - tt - bb, c + tt - bb, c + tt + bb, c - tt + bb], 1).reshape(-1, 3)
        par = MeshData(v, np.arange(len(v)).reshape(-1, 4)).build(collection, f"{name}_{i}", origin=origin)
        if isinstance(m, MeshData):
            kid = m.build(collection, f"{name}_{i}_src", material, sharp_deg=None if "tip" in m.attrs else 40)
        else:
            kid = bpy.data.objects.new(f"{name}_{i}_src", m); collection.objects.link(kid)
        for o, off in enumerate(offsets):
            P = par if o == 0 else bpy.data.objects.new(f"{par.name}_t{o}", par.data)
            K = kid if o == 0 else bpy.data.objects.new(f"{kid.name}_t{o}", kid.data)
            if o:
                collection.objects.link(P); collection.objects.link(K)
            P.location = np.asarray(origin, float) + off
            P.instance_type = "FACES"; P.use_instance_faces_scale = True; P.show_instancer_for_render = P.show_instancer_for_viewport = False
            K.parent = P; out += [P, K]
    return out
