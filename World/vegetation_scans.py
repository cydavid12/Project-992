"""Reduce CC0 Poly Haven plant scans to light, wind-ready LOD meshes. Source and hashes: World/vegetation_sources.json.

python3 World/vegetation_scans.py fetch fir_tree_01     download (large files allowed) plus its alpha map
python3 World/vegetation_scans.py split fir_tree_01     needles to single triangles, the rest to cache/vegetation/raw_*.npz (needs scipy)
Tools/bl light World/vegetation_scans.py -- ID          simplify wood, build snow, write cache/vegetation/ID_<variant>.npz
python3 World/vegetation_scans.py tex ID ...            texture copies; `parts ID` packs the small scans (grass, fern, shrubs, moss)
python3 World/vegetation_scans.py clean ID              delete raw files and the large original geometry
Loading: load(asset, variant, lod, snow) -> vegetation_mesh.Mesh (numpy only).
"""
import glob
import hashlib
import json
import math
import os
import sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [p for p in (HERE, os.path.join(ROOT, "Tools")) if p not in sys.path]
SRC, OUT = os.path.join(ROOT, "cache", "polyhaven", "models"), os.path.join(ROOT, "cache", "vegetation")
CONIFER = ("fir_tree_01", "pine_tree_01", "fir_sapling_medium")
ALPHA = dict(fern_02="Alpha", fir_sapling_medium="twigs_alpha", grass_medium_01="Alpha", grass_bermuda_01="Alpha", island_tree_01="leaves_alpha",
             moss_01="Alpha", shrub_01="Alpha", shrub_02="Alpha", fir_tree_01="twig_alpha", pine_tree_01="twig_alpha")
# triangles per LOD: needles or leaves, twig stems, trunk and branches
BUDGET = {"fir_tree_01": ((290e3, 62e3, 13e3, 2600), (70e3, 9e3, 0, 0), (32e3, 8e3, 2200, 420)),
          "pine_tree_01": ((290e3, 62e3, 13e3, 2600), (70e3, 9e3, 0, 0), (32e3, 8e3, 2200, 420)),
          "fir_sapling_medium": ((70e3, 26e3, 6e3, 1500), (24e3, 4e3, 0, 0), (9e3, 3e3, 700, 160)),
          "island_tree_01": ((230e3, 52e3, 10e3, 2200), (60e3, 8e3, 0, 0), (26e3, 6e3, 1500, 300))}


def fetch(asset, cap=1100):
    import fetch_polyhaven as f
    path = os.path.join(HERE, "vegetation_sources.json")
    rec = json.load(open(path)) if os.path.exists(path) else {}
    _, _, rows, msg = f.fetch("models", asset, "2k", cap, {k: v for k, v in rec.items() if k.startswith("models/")})
    rec.update(rows or {})
    x = json.loads(f.get(f.HOSTS[0] + "files/" + asset))[ALPHA[asset]]["2k"]["png"]
    data = f.get(x["url"])
    if hashlib.md5(data).hexdigest() != x["md5"]:
        raise ValueError("md5 mismatch: alpha " + asset)
    os.makedirs(OUT, exist_ok=True)
    open(os.path.join(OUT, asset + "_alpha.png"), "wb").write(data)
    any_row = next(iter(rows.values()))
    rec[f"alpha/vegetation/{asset}_alpha.png"] = {**any_row, "sha256": hashlib.sha256(data).hexdigest()}
    json.dump(rec, open(path, "w"), indent=0)
    print(asset, msg)


def gltf(asset):
    """Yield (node name, [(material name, verts z-up in node space, faces, uv)])."""
    D = os.path.join(SRC, asset)
    g = json.load(open(os.path.join(D, asset + ".gltf")))
    buf = [np.memmap(os.path.join(D, b["uri"]), np.uint8, "r") for b in g["buffers"]]

    def acc(i):
        q = g["accessors"][i]
        v, n = g["bufferViews"][q["bufferView"]], {"SCALAR": 1, "VEC2": 2, "VEC3": 3}[q["type"]]
        dt = {5126: "f4", 5125: "u4", 5123: "u2", 5121: "u1"}[q["componentType"]]
        return np.frombuffer(buf[v["buffer"]], dt, q["count"] * n, v.get("byteOffset", 0) + q.get("byteOffset", 0)).reshape(-1, n)
    for n in g["nodes"]:
        if "mesh" not in n:
            continue
        x, y, z, w = n.get("rotation", (0, 0, 0, 1))
        R = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                      [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
        parts = []
        for p in g["meshes"][n["mesh"]]["primitives"]:
            a = p["attributes"]
            v = (acc(a["POSITION"]) * np.array(n.get("scale", (1, 1, 1)))) @ R.T
            key = next((k for k in a if k.startswith("TEXCOORD")), None)
            if key:
                uv = acc(a[key]) * [1, -1] + [0, 1]
            else:       # fir_tree_01_c's trunk ships without UVs: wrap it around the axis
                uv = np.stack([np.arctan2(v[:, 0], v[:, 2]) / (2 * math.pi) + 0.5, v[:, 1] / 6.0], 1)
            parts.append((g["materials"][p["material"]]["name"][len(asset):].strip("_") or "body", np.stack([v[:, 0], -v[:, 2], v[:, 1]], 1).astype("f4"),
                          acc(p["indices"]).reshape(-1, 3).astype(np.int64), uv.astype("f4")))
        yield n["name"].replace("_LOD0", ""), parts


def texture_for(asset, material):
    """(diffuse, normal) paths of a scan material; read from the glTF, so shared textures resolve."""
    g = json.load(open(os.path.join(SRC, asset, asset + ".gltf")))
    m = next(m for m in g["materials"] if (m["name"][len(asset):].strip("_") or "body") == material)
    img = lambda t: os.path.join(SRC, asset, g["images"][g["textures"][t["index"]]["source"]]["uri"]) if t else None
    return img(m["pbrMetallicRoughness"].get("baseColorTexture")), img(m.get("normalTexture"))


def weld(v, f, nd=5):
    _, first, inv = np.unique(np.round(v, nd), axis=0, return_index=True, return_inverse=True)
    return v[first], inv.ravel()[f]


def islands(n, f):
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    e = np.concatenate([f[:, :2], f[:, 1:]])
    return connected_components(coo_matrix((np.ones(len(e), bool), e.T), (n, n)), False)


def _last(label, key, n):
    """Index of the largest key per label."""
    o = np.lexsort((key, label))
    out = np.empty(n, np.int64)
    out[label[o]] = o
    return out


def needles_of(v, f, uv):
    """Split a twig primitive into needle descriptors (base, tip, side vector, uv of the three) and the remaining stem faces."""
    w, F = weld(v, f)
    vuv = np.zeros((len(w), 2), "f4")
    vuv[F.ravel()] = uv[f.ravel()]
    n, lab = islands(len(w), F)
    cnt = np.bincount(lab, minlength=n)[:, None]
    c = np.stack([np.bincount(lab, w[:, k], n) for k in range(3)], 1) / cnt
    A = _last(lab, np.linalg.norm(w - c[lab], axis=1), n)
    B = _last(lab, np.linalg.norm(w - w[A][lab], axis=1), n)
    ax = w[B] - w[A]
    L = np.maximum(np.linalg.norm(ax, axis=1), 1e-6)
    ax = ax / L[:, None]
    # Real blade width is area over length (needles are curved, so the bulge off the chord is not the width).
    P, T, fl = w[F], vuv[F], lab[F[:, 0]]
    nrm = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]) / 2
    area = np.bincount(fl, np.linalg.norm(nrm, axis=1), n)
    big = _last(fl, np.linalg.norm(nrm, axis=1), n)
    side = np.cross(nrm[big], ax)
    side *= (area / L / np.maximum(np.linalg.norm(side, axis=1), 1e-12))[:, None]
    tris = np.bincount(fl, minlength=n)
    thin = (area / L < 0.3 * L) & (tris <= 24)
    e1, e2 = T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]
    ua = np.bincount(fl, np.abs(e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]) / 2, n)
    du = vuv[B] - vuv[A]
    ul2 = np.maximum((du ** 2).sum(1), 1e-10)
    duv = np.stack([-du[:, 1], du[:, 0]], 1) * (ua / ul2)[:, None]
    nd = dict(a=w[A][thin], b=w[B][thin], s=side[thin].astype("f4"), uva=vuv[A][thin], uvb=vuv[B][thin], duv=duv[thin].astype("f4"))
    keep = ~thin[lab[F[:, 0]]]
    return nd, (w, F[keep], vuv[F[keep]])


def split(asset):
    from scipy.spatial import cKDTree
    os.makedirs(OUT, exist_ok=True)
    for k, (name, parts) in enumerate(gltf(asset)):
        d, wood = {}, []
        for mat, v, f, uv in parts:
            if mat.startswith("twig") and asset in CONIFER:
                nd, stem = needles_of(v, f, uv)
                # The base is the end nearer to a stem; needed so needles taper outward.
                st = stem[0][np.unique(stem[1])]
                tree = cKDTree(st)
                total = len(nd["a"])
                sub = np.random.default_rng(k).permutation(len(nd["a"]))[:int(BUDGET[asset][0][0]) + 1000]
                nd = {q: x[sub] for q, x in nd.items()}
                flip = tree.query(nd["a"])[0] > tree.query(nd["b"])[0]
                for p, q in (("a", "b"), ("uva", "uvb")):
                    nd[p], nd[q] = np.where(flip[:, None], nd[q], nd[p]), np.where(flip[:, None], nd[p], nd[q])
                nd["total"] = np.array([total])
                d.update({"n_" + q: x for q, x in nd.items()})
                w, F, U = stem
            else:
                w, F = weld(v, f)
                U = uv[f]
            use = np.unique(F)
            re = np.zeros(len(w), np.int64)
            re[use] = np.arange(len(use))
            d[f"v_{mat}"], d[f"f_{mat}"], d[f"u_{mat}"] = w[use], re[F], U
            wood.append((mat, len(F)))
        np.savez(os.path.join(OUT, f"raw_{asset}_{k}.npz"), **d)
        print(asset, k, name, wood, "needles kept", len(d.get("n_a", ())), flush=True)


def textures(asset):
    """Render copies: diffuse at 2k (trunks) or 1k, normal at 1k, cut-out mask for the parts that need one."""
    from PIL import Image
    os.makedirs(os.path.join(OUT, "tex"), exist_ok=True)
    g = json.load(open(os.path.join(SRC, asset, asset + ".gltf")))
    for m in g["materials"]:
        part = m["name"][len(asset):].strip("_") or "body"
        base = os.path.join(OUT, "tex", f"{asset}_{part}")
        d, n = texture_for(asset, part)
        size = 2048 if part.startswith("trunk") or (part == "body" and asset != "moss_01") else 1024
        Image.open(d).convert("RGB").resize((size, size), Image.LANCZOS).save(base + "_d.jpg", quality=92)
        Image.open(n).convert("RGB").resize((1024, 1024), Image.LANCZOS).save(base + "_n.jpg", quality=92)
        if asset not in CONIFER and asset != "island_tree_01":
            Image.open(os.path.join(OUT, asset + "_alpha.png")).convert("L").resize((size, size), Image.LANCZOS).save(base + "_a.png")


def pieces(asset):
    """Small scans as [(v, f, uv)], each standing on its own origin. Strips of variants are split at the gaps along x."""
    out = []
    for name, parts in gltf(asset):
        for _, v, f, uv in parts:
            if asset != "shrub_01":
                out.append((name, v, f, uv))
                continue
            w, F = weld(v, f)
            lab = island_order(len(w), F)
            # ground contacts mark the plants: group every island by the nearest cluster of low points
            low = np.sort(w[w[:, 2] < 0.02][:, 0])
            c = np.split(low, np.flatnonzero(np.diff(low) > 0.10) + 1)
            c = np.array([x.mean() for x in c])
            who = np.abs(w[:, 0][:, None] - c[None]).argmin(1)
            own = np.zeros(lab.max() + 1, int)
            z = np.lexsort((w[:, 2], lab))
            own[lab[z][::-1]] = who[z][::-1]
            for k in range(len(c)):
                s = own[lab[F[:, 0]]] == k
                if s.sum() > 200:
                    out.append((f"{name}_{k}", w - [c[k], 0, 0], F[s], uv[f[s]]))
                    out[-1] = (out[-1][0], *_compact(out[-1][1], out[-1][2]), out[-1][3])
    return [(n, v.astype("f4"), f, uv if uv.ndim == 3 else uv[f]) for n, v, f, uv in out]


def _compact(v, f):
    use, inv = np.unique(f, return_inverse=True)
    return v[use], inv.reshape(-1, 3)


def pack_pieces(asset):
    """Cache pieces with their island labels, so builds do not repeat the search."""
    d = {}
    for k, (n, v, f, uv) in enumerate(pieces(asset)):
        w, F = weld(v, f)
        d[f"{k}_v"], d[f"{k}_f"], d[f"{k}_u"], d[f"{k}_l"], d[f"{k}_n"] = w, F, uv, island_order(len(w), F), np.array(n)
        print(n, len(F), "islands", d[f"{k}_l"].max() + 1, w.min(0).round(2), w.max(0).round(2))
    np.savez(os.path.join(OUT, f"parts_{asset}.npz"), **d)


def parts(asset):
    if asset not in _parts:
        d = np.load(os.path.join(OUT, f"parts_{asset}.npz"))
        _parts[asset] = [dict(name=str(d[f"{k}_n"]), v=d[f"{k}_v"], f=d[f"{k}_f"], u=d[f"{k}_u"], l=d[f"{k}_l"]) for k in range(len(d.files) // 5)]
    return _parts[asset]


_parts = {}


def stamp_part(mesh, asset, k, pos, yaw, size, lod=0, tone=0.5, lean=(0.0, 0.0), seed=0, bend=0.10, keep=None):
    """One scanned piece at pos. Lower LODs keep fewer blades or leaves and enlarge each about its own root."""
    p = parts(asset)[k]
    v, f, u, lab = p["v"], p["f"], p["u"], p["l"]
    share = (1.0, 0.36, 0.11, 0.03)[lod] if keep is None else keep
    n = lab.max() + 1
    if share < 1 and n > 1:
        m = max(1, int(round(n * share)))
        s = np.zeros(n, bool)
        s[np.random.default_rng(seed).permutation(n)[:m]] = True
        c = np.stack([np.bincount(lab, v[:, q], n) for q in range(3)], 1) / np.bincount(lab, minlength=n)[:, None]
        v = c[lab] + (v - c[lab]) * min((n / m) ** 0.5, 3.0) ** 0.8
        ok = s[lab[f[:, 0]]]
        use, inv = np.unique(f[ok], return_inverse=True)
        v, f, u = v[use], inv.reshape(-1, 3), u[ok]
    z = np.maximum(v[:, 2], 0) * size
    c, s = math.cos(yaw), math.sin(yaw)
    w = np.stack([v[:, 0] * c - v[:, 1] * s, v[:, 0] * s + v[:, 1] * c, v[:, 2]], 1) * size
    w[:, 0] += z * lean[0]
    w[:, 1] += z * lean[1]
    wind = np.stack([bend * z ** 1.5 / max(z.max(), 0.05) ** 0.5, np.full(len(z), (seed * 0.618) % 1), 0.02 * z], 1)
    mesh.add(w + pos, f, u, "card." + asset, tone, wind)


def clean(asset):
    for p in glob.glob(os.path.join(OUT, f"raw_{asset}_*.npz")):
        os.remove(p)
    big = os.path.join(SRC, asset, asset + ".bin")
    if os.path.exists(big) and os.path.getsize(big) > 2e8:
        os.remove(big)


# ---------------------------------------------------------------- Blender stage
def reduce(asset):
    import bpy

    def obj(v, f, u):
        me = bpy.data.meshes.new("r")
        me.vertices.add(len(v)); me.vertices.foreach_set("co", np.asarray(v, "f4").ravel())
        me.loops.add(f.size); me.loops.foreach_set("vertex_index", f.ravel().astype("i4"))
        me.polygons.add(len(f)); me.polygons.foreach_set("loop_start", np.arange(len(f), dtype="i4") * 3)
        me.update(calc_edges=True)
        if u is not None:
            me.uv_layers.new(name="U").data.foreach_set("uv", np.asarray(u, "f4").ravel())
        me.validate()
        o = bpy.data.objects.new("r", me)
        bpy.context.scene.collection.objects.link(o)
        return o

    def read(o):
        e = o.evaluated_get(bpy.context.evaluated_depsgraph_get())
        me = e.to_mesh()
        me.calc_loop_triangles()
        v = np.empty(len(me.vertices) * 3, "f4"); me.vertices.foreach_get("co", v)
        t = np.empty(len(me.loop_triangles) * 3, "i4"); me.loop_triangles.foreach_get("vertices", t)
        l = np.empty(len(t), "i4"); me.loop_triangles.foreach_get("loops", l)
        u = None
        if me.uv_layers:
            u = np.empty(len(me.loops) * 2, "f4"); me.uv_layers[0].data.foreach_get("uv", u)
            u = u.reshape(-1, 2)[l].reshape(-1, 3, 2)
        e.to_mesh_clear()
        return v.reshape(-1, 3), t.reshape(-1, 3), u

    def simplify(v, f, u, target):
        if len(f) <= target:
            return v, f, u
        o = obj(v, f, u)
        m = o.modifiers.new("d", "DECIMATE")
        m.ratio = target / len(f)
        r = read(o)
        bpy.data.meshes.remove(o.data)
        return r

    def snow_shell(tops, cell):
        """Merged, sagging snow loads: overlapping lumps fused by a voxel remesh."""
        g = np.random.default_rng(4)
        a = np.arange(8) / 8 * 2 * math.pi
        ring = [(0.55, 0.62), (0.95, 0.18), (0.80, -0.22)]
        tv = np.array([[0, 0, 0.85]] + [[math.cos(x) * r, math.sin(x) * r, z] for r, z in ring for x in a] + [[0, 0, -0.3]])
        tf = [[0, 1 + i, 1 + (i + 1) % 8] for i in range(8)]
        for q in range(2):
            for i in range(8):
                p, s = 1 + q * 8 + i, 1 + q * 8 + (i + 1) % 8
                tf += [[p, p + 8, s + 8], [p, s + 8, s]]
        tf += [[25, 17 + (i + 1) % 8, 17 + i] for i in range(8)]
        tf, N = np.array(tf), len(tops)
        r = cell * g.uniform(0.62, 1.15, N)
        h = r * g.uniform(0.38, 0.75, N)
        v = tv[None] * np.stack([r, r, h], 1)[:, None] + (tops + [0, 0, 0.3 * cell] * g.uniform(0.6, 1.0, (N, 1)))[:, None]
        o = obj(v.reshape(-1, 3), (tf[None] + np.arange(N)[:, None, None] * len(tv)).reshape(-1, 3), None)
        m = o.modifiers.new("r", "REMESH"); m.mode = "VOXEL"; m.voxel_size = cell * 0.17
        m = o.modifiers.new("s", "SMOOTH"); m.factor, m.iterations = 0.5, 4
        w, F, _ = read(o)
        bpy.data.meshes.remove(o.data)
        return w, F

    for p in sorted(glob.glob(os.path.join(OUT, f"raw_{asset}_*.npz"))):
        k, d = p[:-4].rsplit("_", 1)[1], dict(np.load(p))
        out, (leafB, stemB, woodB) = {}, BUDGET[asset]
        mats = [m[2:] for m in d if m.startswith("f_")]
        wood = [m for m in mats if m != "bark" and not m.startswith(("twig", "lea")) and not (asset == "island_tree_01" and m == "branches")]
        total = sum(len(d["f_" + m]) for m in wood)
        for lod in range(4):
            for m in mats:
                v, f, u = d["v_" + m], d["f_" + m], d["u_" + m]
                if m in wood or m == "bark":
                    tgt = woodB[lod] * len(f) / total
                    if lod >= 2 and m.startswith("dead"):
                        continue
                else:
                    tgt = (leafB if m.startswith("lea") else stemB)[lod]
                if tgt < 20:
                    continue
                if m.startswith("lea"):     # equal-sized leaf islands: thin them, enlarge about the base, then simplify each
                    n = len(f) // 24
                    keep = np.sort(np.random.default_rng(6).permutation(n)[:min(n, int(tgt / (8, 4, 2, 2)[lod]))])
                    lab = np.empty(len(v), np.int64); o = island_order(len(v), f)
                    lab[:] = o
                    sel = np.isin(o[f[:, 0]], keep)
                    c = np.stack([np.bincount(o, v[:, q]) for q in range(3)], 1) / np.bincount(o)[:, None]
                    v = c[o] + (v - c[o]) * min(math.sqrt(n / len(keep)), 7)
                    f, u = f[sel], u[sel]
                if m == "bark":         # upper boughs: already light, and simplifying them tears the surface
                    if lod >= 2:
                        lab = island_order(len(v), f)
                        n = np.bincount(lab[f[:, 0]])[lab[f[:, 0]]]
                        f, u = f[n > 60], u[n > 60]
                else:
                    v, f, u = simplify(v, f, u, tgt)
                out[f"{lod}_v_{m}"], out[f"{lod}_f_{m}"], out[f"{lod}_u_{m}"] = v, f, np.asarray(u, "f4")
        pts = 0.5 * (d["n_a"] + d["n_b"]) if "n_a" in d else d["v_leaves"]
        cell = 0.20 if asset != "fir_sapling_medium" else 0.12
        q = np.floor(pts / cell).astype(int)
        lo = q.min(0)
        occ = np.zeros(q.max(0) - lo + [1, 1, 4], np.int32)
        np.add.at(occ, tuple((q - lo).T), 1)
        full = occ >= max(2, np.percentile(occ[occ > 0], 40))
        cover = full[:, :, 1:-1] & ~full[:, :, 2:]
        i = np.argwhere(cover)
        i = i[np.random.default_rng(2).random(len(i)) < 0.72]
        sv, sf = snow_shell((i + lo + 0.5) * cell + np.random.default_rng(3).uniform(-0.3, 0.3, (len(i), 3)) * cell, cell)
        for lod, t in enumerate((110e3, 26e3, 6e3, 1200) if asset != "fir_sapling_medium" else (45e3, 14e3, 4e3, 900)):
            w, f, _ = simplify(sv, sf, None, t)
            out[f"{lod}_v_snow"], out[f"{lod}_f_snow"] = w, f
        out.update({q: x.astype("f4") for q, x in d.items() if q.startswith("n_")})
        np.savez(os.path.join(OUT, f"{asset}_{k}.npz"), **out)
        print("REDUCED", asset, k, "lumps", len(i), {q: len(x) for q, x in out.items() if "_f_" in q}, flush=True)


def island_order(n, f):
    """Connected components without scipy (Blender's Python); min-label propagation, fast for tiny islands."""
    lab = np.arange(n)
    while True:
        m = lab[f].min(1)
        new = lab.copy()
        for c in range(3):
            np.minimum.at(new, f[:, c], m)
        if (new == lab).all():
            return np.unique(lab, return_inverse=True)[1].ravel()
        lab = new


# ---------------------------------------------------------------- loader
def _wind(v, stiff=0.010):
    """Sway grows with distance from the trunk; phase varies smoothly in space so boughs never tear."""
    r = np.hypot(v[:, 0], v[:, 1])
    ph = 0.5 + 0.22 * np.sin(1.3 * v[:, 0] + 0.7 * v[:, 2]) + 0.22 * np.sin(1.1 * v[:, 1] - 0.9 * v[:, 2] + 1.7)
    return np.stack([stiff * np.maximum(r - 0.25, 0) ** 1.35, ph, 0 * r], 1)


def available(asset, variant=0):
    return os.path.exists(os.path.join(OUT, f"{asset}_{variant}.npz"))


def load(asset, variant=0, lod=0, snow=0.0):
    """Reduced tree as a Mesh. Materials: scan.<asset>.<part>, leaf.scan.<asset>, Snow."""
    from vegetation_mesh import Mesh
    path = os.path.join(OUT, f"{asset}_{variant}.npz")
    if not os.path.exists(path):
        raise FileNotFoundError(f"{path} missing: see the header of World/vegetation_scans.py")
    d, m = np.load(path), Mesh()
    for key in d.files:
        if key.startswith(f"{lod}_v_") and not key.endswith("_snow"):
            part = key[4:]
            if lod == 3 and not part.startswith(("trunk", "lea", "branches", "body")) or part == "branches_dead" and lod > 1:
                continue
            v, f, u = d[key], d[f"{lod}_f_{part}"], d[f"{lod}_u_{part}"]
            leaf = part.startswith("lea")
            wind = _wind(v)
            v = v - [0, 0, SINK[asset]]
            wind[:, 2] = 0.012 if leaf else 0
            tone = 0.5
            if leaf:
                tone = np.clip(0.5 + 0.35 * np.sin(v @ [2.1, 1.7, 1.3]) + 0.25 * np.sin(v @ [-7.0, 5.0, 6.1]), 0, 1)
            m.add(v, f, u, f"{'leaf.scan' if leaf else 'scan'}.{asset}" + ("" if leaf else "." + part), tone, wind)
    if "n_a" in d.files:
        n = len(d["n_a"])
        t = min(n, int(BUDGET[asset][0][lod]))
        k = float(d["n_total"][0]) / t * NEEDLE_AREA[asset]
        s = slice(0, t)
        a, b, w = d["n_a"][s] - [0, 0, SINK[asset]], d["n_b"][s] - [0, 0, SINK[asset]], d["n_s"][s]
        grow_l = min(k ** 0.30, 6.0)
        grow_w = k / grow_l
        tip = a + (b - a) * grow_l
        half = 0.5 * w * grow_w
        ln, wd = np.linalg.norm(b - a, axis=1) * grow_l, np.linalg.norm(half, axis=1)
        half *= np.minimum(1, 0.22 * ln / np.maximum(wd, 1e-9))[:, None]
        v = np.stack([a - half, a + half, tip], 1).reshape(-1, 3)
        uv = np.stack([d["n_uva"][s] - 0.4 * d["n_duv"][s], d["n_uva"][s] + 0.4 * d["n_duv"][s], d["n_uvb"][s]], 1)
        g = np.random.default_rng(variant)
        h = np.clip(np.hypot(a[:, 0], a[:, 1]) / 3.0, 0, 1)
        tone = np.clip(0.30 + 0.35 * h + g.normal(0, 0.13, t), 0, 1)
        m.add(v, np.arange(3 * t).reshape(-1, 3), uv, f"needle.{asset}", np.repeat(tone, 3), _wind(np.repeat(a, 3, 0)), False)
    if snow > 0:
        v, f = d[f"{lod}_v_snow"], d[f"{lod}_f_snow"]
        if snow < 0.95:     # lighter cover: drop whole lumps by a smooth spatial mask
            mask = 0.5 + 0.28 * np.sin(v @ [1.9, 2.3, 1.1]) + 0.28 * np.sin(v @ [-2.7, 1.5, 2.9] + 1)
            f = f[(mask[f] < 0.15 + 0.9 * snow).all(1)]
        m.add(v - [0, 0, SINK[asset]], f, v[:, :2][f], "Snow", 0.5, _wind(v))
    return m


# buries the scanned root plate, so no rim floats above a slope
SINK = {"fir_tree_01": 0.26, "pine_tree_01": 0.26, "fir_sapling_medium": 0.08, "island_tree_01": 0.07}
# a triangle holds half the area of the strip it replaces; the sapling is sparser than a roadside tree in the open
NEEDLE_AREA = {"fir_tree_01": 1.6, "pine_tree_01": 1.5, "fir_sapling_medium": 2.6}

if __name__ == "__main__":
    if "--" in sys.argv:
        for a in sys.argv[sys.argv.index("--") + 1:]:
            reduce(a)
    else:
        for a in sys.argv[2:]:
            dict(fetch=fetch, split=split, clean=clean, tex=textures, parts=pack_pieces)[sys.argv[1]](a)
