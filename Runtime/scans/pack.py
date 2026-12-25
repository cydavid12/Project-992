"""Step 2: LODs, packed textures, collision, checks, GLB. pack.py JOB.json (run by build.py)"""
import json, os, struct, subprocess, sys
import numpy as np, meshoptimizer as mo
from PIL import Image
from scipy import ndimage
J = json.load(open(sys.argv[1])); O = J["out"]; B = json.load(open(O + "/bake.json"))


def load(i): Z = np.load(f"{O}/lod{i}.npz"); uv = Z["uv"]; return Z["v"].astype(np.float32), Z["n"].astype(np.float32), np.c_[uv[:, 0], 1 - uv[:, 1]].astype(np.float32)  # glTF: V runs down


def weld(*cols):
    k = np.round(np.concatenate(cols, 1) * 16384).astype(np.int64); _, first, inv = np.unique(k, axis=0, return_index=True, return_inverse=True)
    return first, inv.ravel().astype(np.uint32)


v, n, uv = load(0)
import ctypes as ct_; from meshoptimizer._loader import lib
FP, UP = (lambda a: a.ctypes.data_as(ct_.POINTER(ct_.c_float))), (lambda a: a.ctypes.data_as(ct_.POINTER(ct_.c_uint)))


def simplify(idx, V, A, W, want, err, opt):  # the Python wrapper of this version passes the error argument wrongly
    d = np.empty(len(idx), np.uint32); e = ct_.c_float(0); f = lib.meshopt_simplifyWithAttributes; f.restype = ct_.c_size_t; z = ct_.c_size_t
    c = f(UP(d), UP(idx), z(len(idx)), FP(V), z(len(V)), z(12), FP(A), z(4 * A.shape[1]), FP(W), z(len(W)), None, z(want), ct_.c_float(err), ct_.c_uint(opt), ct_.byref(e)); return d[:c].copy(), e.value


first, idx = weld(v, n, uv); V, N, U = (np.ascontiguousarray(x[first]) for x in (v, n, uv))
t = idx.reshape(-1, 3); idx = t[(t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 0] != t[:, 2])].ravel()
size = np.ptp(V, 0); diag = float(np.linalg.norm(size)); attr = np.ascontiguousarray(np.c_[N, U * 4].astype(np.float32)); W = np.array([.5, .5, .5, 1, 1], np.float32)
l1, e1 = simplify(idx, V, attr, W, int(len(idx) // 3 * J.get("lod1", .4)) * 3, .012, mo.SIMPLIFY_PRUNE)
parts_ = [(V, N, U, idx), (V, N, U, l1)]
for i in (2, 3):
    a, b, c = load(i); q, w_ = weld(a, b, c); t = w_.reshape(-1, 3); t = t[(t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 0] != t[:, 2])]; parts_.append((a[q], b[q], c[q], t.ravel()))
lods = [x[3] for x in parts_]
# textures
from PIL import ImageDraw
L709 = np.float32([.2126, .7152, .0722]); jobs = []; stat = {}


def textures(sfx, px, sets):
    I = lambda f, m: np.asarray(Image.open(f"{O}/{f}{sfx}.png").convert(m)).astype(np.float32) / 255
    al = I("albedo", "RGB"); nm = I("normal", "RGB"); m = Image.new("1", (px, px)); dr = ImageDraw.Draw(m)
    for u, ix in sets:
        for q in (u[ix] * px).reshape(-1, 6): dr.polygon([tuple(q[:2]), tuple(q[2:4]), tuple(q[4:])], fill=1)
    cover = np.asarray(m); miss = cover & (al.max(2) < .004)  # rays that found no source surface bake pure black
    if miss.any():
        ii = ndimage.distance_transform_edt(miss | ~cover, return_distances=False, return_indices=True); al = np.where(miss[..., None], al[ii[0], ii[1]], al); nm = np.where(miss[..., None], np.float32([.5, .5, 1]), nm)
    if "gain" in J: al = np.clip(al * np.float32(J["gain"]), 0, 1)
    if "sat" in J: g = (al @ L709)[..., None]; al = np.clip(g + (al - g) * J["sat"], 0, 1)
    lum = al @ L709
    if J.get("delight"):  # flatten broad baked light: divide by a heavily blurred luminance, partly
        w = cover.astype(np.float32); b = ndimage.gaussian_filter(lum * w, px / 24) / (ndimage.gaussian_filter(w, px / 24) + 1e-4); g = (lum[cover].mean() / np.maximum(b, .03)) ** J["delight"]
        al = np.clip(al * np.clip(g, .5, 2.2)[..., None], 0, 1); lum = al @ L709
    if B["maps"]["rough"] and "rough" not in J: ro = I("rough", "L")
    else: ro = np.clip(J.get("rough", J["rough_default"]) + (lum[cover].mean() - lum) * .25, .05, 1)  # no roughness map in the scan: a stated base value, varied a little by brightness
    me = I("metal", "L") if B["maps"]["metal"] and "metal" not in J else np.full((px, px), float(J.get("metal", 0)))
    ao = np.asarray(Image.open(O + "/ao.png").convert("L").resize((px, px), Image.BICUBIC)) / 255 if not sfx else np.ones((px, px))
    sv = lambda a, f, s=1: Image.fromarray((np.clip(a, 0, 1) * 255 + .5).astype(np.uint8)).resize((px // s, px // s), Image.BOX).save(f"{O}/{f}.png", compress_level=3)
    sv(al, "t_albedo" + sfx); sv(nm, "t_normal" + sfx); sv(np.dstack([ao, ro, me]), "t_orm" + sfx, 1 if sfx else 2)
    for a, k in (("albedo", "srgb"), ("normal", "normal"), ("orm", "linear")): jobs.append([f"{O}/t_{a}{sfx}.png", f"{O}/t_{a}{sfx}.ktx2", k])
    return al, lum, cover, float(miss.sum() / max(cover.sum(), 1))


px = B["tex"]; al, lum, cover, missf = textures("", px, [(U, idx)]); textures("_far", B["tex_far"], [(x[2], x[3]) for x in parts_[2:]])
enc = [subprocess.Popen(["node", os.path.dirname(os.path.abspath(__file__)) + "/encode.mjs", J["node"]] + sum(j, []), stdout=subprocess.DEVNULL) for j in (jobs[:1] + jobs[3:4], jobs[1:3] + jobs[4:])]
if any(e.wait() for e in enc): sys.exit("texture encoding failed")
# collision: convex parts, at most 32 points each
import trimesh
tm = trimesh.Trimesh(parts_[2][0], parts_[2][3].reshape(-1, 3), process=True); hull = tm.convex_hull; parts = [hull]
solid = abs(tm.volume) / max(hull.volume, 1e-9)
if J.get("col", "auto") == "parts":
    import coacd; coacd.set_log_level("error")
    parts = [trimesh.Trimesh(*p) for p in coacd.run_coacd(coacd.Mesh(tm.vertices, tm.faces), threshold=.08, max_convex_hull=12, max_ch_vertex=32, decimate=True, preprocess_resolution=30, resolution=1000)]
cv, ct, hulls = [], [], []
for h in parts:
    p = h.convex_hull.vertices
    if len(p) > 32:
        k = [int(p[:, 1].argmin())]; D = np.full(len(p), 1e9)
        while len(k) < 32: D = np.minimum(D, np.linalg.norm(p - p[k[-1]], axis=1)); k.append(int(D.argmax()))
        p = p[k]
    hulls.append(np.round(p, 4).tolist())
json.dump({"kind": "convex", "hulls": hulls}, open(O + "/col.json", "w"))
# checks
fl = []; w0, wi = weld(V); P = V[w0]; F = wi[idx].reshape(-1, 3); ed = np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), 1)
_, ec = np.unique(ed, axis=0, return_counts=True); openf = float((ec == 1).mean())
fn = np.cross(V[idx[1::3]] - V[idx[::3]], V[idx[2::3]] - V[idx[::3]]); ar = np.linalg.norm(fn, axis=1) / 2; agree = float((ar * ((fn * N[idx[::3]]).sum(1) > 0)).sum() / ar.sum())
vol = float((np.cross(V[idx[::3]], V[idx[1::3]]) * V[idx[2::3]]).sum() / 6)
# colour step across texture seams: the same edge, sampled just inside both charts
E, side = {}, []; tri = idx.reshape(-1, 3)
for a, b, c in ((0, 1, 2), (1, 2, 0), (2, 0, 1)):
    for i, (p, q) in enumerate(zip(wi[tri[:, a]], wi[tri[:, b]])):
        uvm = (U[tri[i, a]] + U[tri[i, b]]) / 2; inn = uvm + (U[tri[i, c]] - uvm) * .06; k = (min(p, q), max(p, q))
        if k in E and np.abs(E[k][0] - uvm).max() > 1.5 / px: side.append((E[k][1], inn))
        else: E[k] = uvm, inn
seam = 0.
if side:
    s = np.clip((np.array(side) * px).astype(int), 0, px - 1); dif = np.abs(al[s[:, 0, 1], s[:, 0, 0]] - al[s[:, 1, 1], s[:, 1, 0]]).mean(1)
    q = s[:, 0] + np.array([max(2, px // 512), 0]); q = np.clip(q, 0, px - 1); base_ = np.abs(al[s[:, 0, 1], s[:, 0, 0]] - al[q[:, 1], q[:, 0]]).mean(1); seam = float(max(np.median(dif) - np.median(base_), 0))  # beyond the normal change between neighbours
texel = float(np.sqrt(cover.sum() / B["area"])); ml = float(lum[cover].mean())
if agree < .97: fl.append(f"normals: {agree:.0%} agree")
if vol < 0 and not J.get("open"): fl.append("inside out")
if missf > .02: fl.append(f"bake misses {missf:.1%}")
if seam > .06: fl.append(f"seams {seam:.3f}")
if not .02 < ml < .8: fl.append(f"albedo mean {ml:.2f}")
if texel < 150 and size.max() < 4: fl.append(f"low texel density {texel:.0f}/m")
lo_, hi_ = J["range"]
if not lo_ <= size.max() <= hi_: fl.append(f"size {size.max():.2f} m is outside {lo_}-{hi_} m")
# GLB: nodes LOD0..LOD3 share one material; textures as KTX2 (KHR_texture_basisu)
buf, views, acc = bytearray(), [], []


def put(b, target=None):
    while len(buf) % 4: buf.append(0)
    views.append({"buffer": 0, "byteOffset": len(buf), "byteLength": len(b)} | ({"target": target} if target else {})); buf.extend(b); return len(views) - 1


def access(a, typ, ct, target, mm=False):
    acc.append({"bufferView": put(a.tobytes(), target), "componentType": ct, "count": len(a) if typ != "SCALAR" else a.size, "type": typ} | ({"min": a.min(0).tolist(), "max": a.max(0).tolist()} if mm else {})); return len(acc) - 1


meshes, nodes, tris = [], [], []
for i, (V_, N_, U_, L) in enumerate(parts_):
    L = np.ascontiguousarray(L); used, inv = np.unique(L, return_inverse=True); L = inv.ravel().astype(np.uint32); o = np.empty_like(L); mo.optimize_vertex_cache(o, L, len(L), len(used)); L = o
    L = L.astype(np.uint16) if len(used) < 65535 else L; tris.append(len(L) // 3); a = {"POSITION": access(V_[used], "VEC3", 5126, 34962, True), "NORMAL": access(N_[used], "VEC3", 5126, 34962), "TEXCOORD_0": access(U_[used], "VEC2", 5126, 34962)}
    meshes.append({"name": f"{J['id']}_LOD{i}", "primitives": [{"attributes": a, "indices": access(L, "SCALAR", 5123 if L.dtype == np.uint16 else 5125, 34963), "material": i // 2}]}); nodes.append({"name": f"LOD{i}", "mesh": i})
names = [k + s for s in ("", "_far") for k in ("albedo", "normal", "orm")]
im = [{"name": f"{J['id']}_{k}", "mimeType": "image/ktx2", "bufferView": put(open(f"{O}/t_{k}.ktx2", "rb").read())} for k in names]
tx = [{"sampler": 0, "extensions": {"KHR_texture_basisu": {"source": i}}} for i in range(6)]
mat = lambda i, nme: {"name": nme, "pbrMetallicRoughness": {"baseColorTexture": {"index": i}, "metallicRoughnessTexture": {"index": i + 2}}, "normalTexture": {"index": i + 1}, "occlusionTexture": {"index": i + 2}} | ({"doubleSided": True} if J.get("open") else {})
g = {"asset": {"version": "2.0", "generator": "scan library", "copyright": J["attribution"]}, "extensionsUsed": ["KHR_texture_basisu"], "extensionsRequired": ["KHR_texture_basisu"], "scene": 0, "scenes": [{"nodes": [0, 1, 2, 3]}], "nodes": nodes, "meshes": meshes, "accessors": acc, "bufferViews": views, "images": im, "textures": tx, "samplers": [{"magFilter": 9729, "minFilter": 9987}],
     "materials": [mat(0, J["id"]), mat(3, J["id"] + "_far")], "buffers": [{"byteLength": 0}]}
while len(buf) % 4: buf.append(0)
g["buffers"][0]["byteLength"] = len(buf); js = json.dumps(g, separators=(",", ":")).encode(); js += b" " * (-len(js) % 4)
open(f"{O}/{J['id']}.glb", "wb").write(struct.pack("<4sII", b"glTF", 2, 28 + len(js) + len(buf)) + struct.pack("<I4s", len(js), b"JSON") + js + struct.pack("<I4s", len(buf), b"BIN\0") + buf)
np.savez(O + "/lods.npz", **{f"{k}{i}": x for i, q in enumerate(parts_) for k, x in zip("VNUi", q)})
json.dump(dict(size=[round(float(x), 3) for x in size], tris=tris, tex=px, tex_far=B["tex_far"], texels_per_m=round(texel), albedo_mean=round(ml, 3), open_edges=round(openf, 4), seam_step=round(seam, 4), bake_miss=round(missf, 4), solidity=round(float(solid), 2), hulls=len(hulls), source_tris=B["source_tris"], glb_mb=round((28 + len(js) + len(buf)) / 1e6, 2), flags=fl), open(O + "/report.json", "w"), indent=1)
print("PACKED", J["id"], tris, px, "flags:", fl or "none")
