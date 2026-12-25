"""Blender step 1: raw scan -> clean, metre-scaled LOD0 with fresh UVs and baked maps. Run by build.py: blender -b -P bake_bl.py -- JOB.json"""
import json, math, os, site, sys
import bpy, bmesh, numpy as np
J = json.load(open(sys.argv[sys.argv.index("--") + 1])); site.addsitedir(J["site"])
import xatlas
S, C = bpy.data.scenes[0], bpy.context
rep = {}


def co(me):
    a = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get("co", a); return a.reshape(-1, 3)


def setco(me, a):
    me.vertices.foreach_set("co", a.astype(np.float32).ravel()); me.update()


def only(o):
    bpy.ops.object.select_all(action="DESELECT"); o.select_set(True); C.view_layer.objects.active = o


def components(me):
    """Connected part number of every vertex."""
    n = len(me.vertices); e = np.empty(len(me.edges) * 2, np.int64); me.edges.foreach_get("vertices", e); e = e.reshape(-1, 2)
    from scipy.sparse import coo_matrix; from scipy.sparse.csgraph import connected_components
    return connected_components(coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(n, n)), directed=False)[1]


def delverts(me, dead):
    bm = bmesh.new(); bm.from_mesh(me); bm.verts.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[bm.verts[i] for i in np.flatnonzero(dead)], context="VERTS"); bm.to_mesh(me); bm.free()


bpy.ops.object.select_all(action="SELECT"); bpy.ops.object.delete()
(bpy.ops.wm.obj_import(filepath=J["raw"], up_axis="Z", forward_axis="Y") if J["raw"].endswith(".obj") else bpy.ops.import_scene.gltf(filepath=J["raw"]))
obs = [o for o in C.scene.objects if o.type == "MESH" and len(o.data.polygons)]
if J.get("only"): obs = [o for o in obs if any(k in o.name for k in J["only"])]
if not obs: sys.exit("no mesh; objects: " + ", ".join(o.name for o in C.scene.objects))
rep["objects"] = [o.name for o in obs][:40]
bpy.ops.object.select_all(action="DESELECT")
for o in obs:
    if o.data.users > 1: o.data = o.data.copy()
    o.select_set(True)
C.view_layer.objects.active = obs[0]
bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM"); bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
if len(obs) > 1: bpy.ops.object.join()
hi = C.view_layer.objects.active; hi.name = "hi"
for o in list(C.scene.objects):
    if o != hi: bpy.data.objects.remove(o)
me = hi.data
rep["source_tris"] = sum(len(p.vertices) - 2 for p in me.polygons)
# orientation, crop in the source's own proportions (0..1 of its box), floating bits
a = co(me)
from mathutils import Euler
a = a @ np.array(Euler([math.radians(x) for x in J.get("rot", [0, 0, 0])]).to_matrix()).T; setco(me, a)
bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=float(np.ptp(a, 0).max()) * 2e-6); bm.to_mesh(me); bm.free()
a = co(me); lo, sz = a.min(0), np.ptp(a, 0) + 1e-9; u = (a - lo) / sz
dead = np.zeros(len(a), bool)
for ax, (l, h) in J.get("crop", {}).items(): dead |= (u[:, "xyz".index(ax)] < l) | (u[:, "xyz".index(ax)] > h)
if J.get("cyl"):  # keep a column: centre x, y and radius as fractions of the larger side
    cx, cy, r = J["cyl"]; m = sz[:2].max(); dead |= np.hypot((u[:, 0] - cx) * sz[0], (u[:, 1] - cy) * sz[1]) > r * m
if J.get("groundcut"):  # remove the ground sheet but keep the object: everything lower than z outside a radius
    cx, cy, r, z = J["groundcut"]; m = sz[:2].max(); dead |= (np.hypot((u[:, 0] - cx) * sz[0], (u[:, 1] - cy) * sz[1]) > r * m) & (u[:, 2] < z)
if dead.any(): delverts(me, dead)


def ground():
    """Many scans stand on a cut-out piece of ground. Find that sheet (large, facing up, at the bottom), level the scan with it and cut it away."""
    a = co(me); f = np.array([p.vertices[:3] for p in me.polygons]); c = a[f].mean(1); nr = np.cross(a[f[:, 1]] - a[f[:, 0]], a[f[:, 2]] - a[f[:, 0]]); ar = np.linalg.norm(nr, axis=1) + 1e-20; nr /= ar[:, None]; ar /= ar.sum()
    d = np.linalg.norm(np.ptp(a, 0)); rng = np.random.default_rng(1); up = np.flatnonzero(nr[:, 2] > .6); best = (0, None)
    if len(up) < 10: return
    w = ar[up] / ar[up].sum(); tol = .012 * d
    for q in rng.choice(up, 300, p=w):  # plane through a random upward face, averaged over its neighbours in the plane
        h = (c - c[q]) @ nr[q]; m = (abs(h) < tol) & (nr @ nr[q] > .8)
        if ar[h < -2 * tol].sum() < .12 and ar[m].sum() > best[0]: best = (float(ar[m].sum()), q)
    rep["ground_share"] = round(best[0], 3)
    if best[1] is None or best[0] < J.get("ground_min", .06): return
    q = best[1]; m = (abs((c - c[q]) @ nr[q]) < tol) & (nr @ nr[q] > .8); n = (nr[m] * ar[m, None]).sum(0); n /= np.linalg.norm(n)
    for _ in range(3):  # refine by weighted least squares
        ctr = np.average(c[m], 0, ar[m]); cov = ((c[m] - ctr) * ar[m, None]).T @ (c[m] - ctr); n2 = np.linalg.eigh(cov)[1][:, 0]; n = n2 if n2 @ n > 0 else -n2; m = (abs((c - ctr) @ n) < tol) & (nr @ n > .7)
    R = np.array(__import__("mathutils").Vector(n.tolist()).rotation_difference(__import__("mathutils").Vector((0, 0, 1))).to_matrix()); a = (a - ctr) @ R.T; setco(me, a); rep["levelled_deg"] = round(float(np.degrees(np.arccos(min(1, n[2])))), 1)
    if J.get("strip") == 0 or J.get("open"): return
    top = a[:, 2].max(); cut = top * J["strip"] if J.get("strip") else tol * .9; delverts(me, a[:, 2] < cut); rep["ground_cut"] = round(float(cut / top), 3)


if J.get("level", J["source"][:3] == "sf:" and not J.get("modelled")): ground()  # ready-made models have no ground sheet
lab = components(me); cnt = np.bincount(lab); keep = cnt >= max(cnt.max() * J.get("minpart", .008), 12)
rep["loose_parts_removed"] = int((~keep).sum())
if (~keep).any(): delverts(me, ~keep[lab])
# real size and pivot
a = co(me); lo, hi_ = np.percentile(a, .02, 0), np.percentile(a, 99.98, 0); ext = hi_ - lo
ax, m = J["dim"]; cur = {"x": ext[0], "y": ext[1], "z": ext[2], "max": ext.max(), "w": max(ext[:2]), "unit": m}[ax]; k = m / cur
c = np.array([(lo[0] + hi_[0]) / 2, (lo[1] + hi_[1]) / 2, lo[2]])
if J.get("wall"): c[1] = hi_[1]  # wall pieces: back plane at y = 0
if J.get("centre"): c[2] = (lo[2] + hi_[2]) / 2
a = (a - c) * k; setco(me, a); ext = ext * k
rep.update(size=[round(float(v), 3) for v in np.ptp(a, 0)], scale=float(k)); diag = float(np.linalg.norm(ext))
if J.get("yaw"): t = math.radians(J["yaw"]); a = a @ np.array([[math.cos(t), math.sin(t), 0], [-math.sin(t), math.cos(t), 0], [0, 0, 1]]); setco(me, a)
# low mesh
only(hi); bpy.ops.object.shade_smooth()
low = hi.copy(); low.data = hi.data.copy(); low.name = "low"; C.collection.objects.link(low); only(low)
low.data.materials.clear()
while low.data.uv_layers: low.data.uv_layers.remove(low.data.uv_layers[0])
if low.data.has_custom_normals: bpy.ops.mesh.customdata_custom_splitnormals_clear()
bm = bmesh.new(); bm.from_mesh(low.data); bmesh.ops.triangulate(bm, faces=bm.faces); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=diag * 1e-5); bm.to_mesh(low.data); bm.free()
n = len(low.data.polygons)
if n > J["tris"]:
    d = low.modifiers.new("d", "DECIMATE"); d.ratio = J["tris"] / n; d.use_collapse_triangulate = True; bpy.ops.object.modifier_apply(modifier="d")
low.data.validate(); L = low.data


def tri(me):
    f = np.empty(len(me.loops), np.int32); me.loops.foreach_get("vertex_index", f); return f.reshape(-1, 3)


def clean(me):
    bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=diag * 1e-6); bmesh.ops.triangulate(bm, faces=bm.faces)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS"); bm.to_mesh(me); bm.free()


def unwrap(meshes, px):
    """One atlas for several meshes; returns a UV per triangle corner for each."""
    at = xatlas.Atlas()
    for m in meshes: at.add_mesh(co(m), tri(m).astype(np.uint32))
    c, p = xatlas.ChartOptions(), xatlas.PackOptions()
    c.max_cost, c.max_iterations, c.normal_deviation_weight, c.roundness_weight, c.straightness_weight, c.normal_seam_weight = 8., 3, 1., .01, 2., 1.
    p.resolution, p.padding, p.bilinear = px, max(3, px // 256), True; at.generate(c, p)
    rep.setdefault("charts", []).append(int(at.chart_count)); rep.setdefault("pages", []).append(int(at.atlas_count))
    return [at[i][2][at[i][1].ravel()].astype(np.float32) for i in range(len(meshes))]


v, f = co(L), tri(L); area = float(np.linalg.norm(np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]]), axis=1).sum() / 2)
px = J.get("tex") or int(min(max(2 ** round(math.log2(math.sqrt(area / .6) * J.get("density", 900))), 512), 2048)); pxb = max(px // 4, 256)
far = []
for r in J.get("far", [.13, .035]):  # LOD2, LOD3
    o = low.copy(); o.data = L.copy(); C.collection.objects.link(o); only(o); w = max(int(len(f) * r), int(min(len(f) * (.6 if r > .05 else .25), 1000 if r > .05 else 260)))

    def dec(o):
        only(o); d = o.modifiers.new("d", "DECIMATE"); d.ratio = min(1, w / len(o.data.polygons)); d.use_collapse_triangulate = True; bpy.ops.object.modifier_apply(modifier="d"); return len(o.data.polygons)
    if dec(o) > w * 1.5:  # cracked scans cannot be reduced: weld harder, then rebuild a closed skin
        o.data = L.copy(); bm = bmesh.new(); bm.from_mesh(o.data); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=diag * .004); bm.to_mesh(o.data); bm.free()
        if dec(o) > w * 1.5:
            o.data = L.copy(); only(o); m_ = o.modifiers.new("r", "REMESH"); m_.mode = "VOXEL"; m_.voxel_size = diag / 110; bpy.ops.object.modifier_apply(modifier="r"); dec(o); rep["far_remeshed"] = True
    if len(o.data.polygons) > 40:  # drop crumbs left by thin parts
        lab = components(o.data); ext_ = np.zeros(lab.max() + 1); A = co(o.data)
        for q in range(len(ext_)): ext_[q] = np.ptp(A[lab == q], 0).max()
        dead = ext_[lab] < diag * .03
        if dead.any() and not dead.all(): delverts(o.data, dead)
    clean(o.data); far.append(o)
for me_, uv in zip([L] + [o.data for o in far], unwrap([L], px) + unwrap([o.data for o in far], pxb)): me_.uv_layers.new(name="UVMap").data.foreach_set("uv", uv.ravel())
for o in [low] + far:
    only(o); bpy.ops.object.shade_smooth()
    if J.get("sharp"): bpy.ops.object.shade_smooth_by_angle(angle=math.radians(J["sharp"]))
rep.update(tris=[len(f)] + [len(o.data.polygons) for o in far], area=area, tex=px, tex_far=pxb)


def save(o, name):  # split normals, glTF axes: x, z, -y
    m = o.data; t = tri(m).ravel(); n = np.empty(len(m.loops) * 3, np.float32); m.corner_normals.foreach_get("vector", n); u = np.empty(len(m.loops) * 2, np.float32); m.uv_layers[0].data.foreach_get("uv", u); x = np.float32([1, 1, -1])
    np.savez(os.path.join(J["out"], name), v=co(m)[t][:, [0, 2, 1]] * x, n=n.reshape(-1, 3)[:, [0, 2, 1]] * x, uv=u.reshape(-1, 2))


save(low, "lod0.npz"); [save(o, f"lod{i + 2}.npz") for i, o in enumerate(far)]
only(far[0]); far[1].select_set(True); bpy.ops.object.join(); far = far[0]
# bake
S.render.engine = "CYCLES"; S.cycles.device = "CPU"; S.cycles.samples = 1; S.cycles.use_denoising = False
mt = bpy.data.materials.new("bake"); mt.use_nodes = True; L.materials.append(mt); far.data.materials.clear(); far.data.materials.append(mt)
node = mt.node_tree.nodes.new("ShaderNodeTexImage"); mt.node_tree.nodes.active = node
mats = [s.material for s in hi.material_slots if s.material]; bs = {}
rep["source_mats"] = len(mats); has = {"rough": False, "metal": False}


def src(m, name):
    p = next((x for x in m.node_tree.nodes if x.type == "BSDF_PRINCIPLED"), None)
    if p: return p.inputs[name]
    e = next((x for x in m.node_tree.nodes if x.type == "EMISSION"), None)  # unlit scans
    if e and name == "Base Color": return e.inputs["Color"]
    b = next((x for x in m.node_tree.nodes if x.type == "TEX_IMAGE"), None)
    return b if b and name == "Base Color" else None


for m in mats:
    for c_ in ("Roughness", "Metallic"):
        i = src(m, c_)
        if i is not None and getattr(i, "is_linked", False): has["rough" if c_ == "Roughness" else "metal"] = True
        elif i is not None and c_ == "Metallic" and i.default_value > .9 and len(mats) > 1: has["metal"] = True
    n_ = src(m, "Normal"); has["normal"] = has.get("normal", False) or bool(n_ is not None and getattr(n_, "is_linked", False))


def emit(name):
    for m in mats:
        t = m.node_tree; out = next(x for x in t.nodes if x.type == "OUTPUT_MATERIAL" and x.is_active_output)
        bs.setdefault(m.name, out.inputs["Surface"].links[0].from_socket if out.inputs["Surface"].is_linked else None)
        e = t.nodes.get("P9EMIT") or t.nodes.new("ShaderNodeEmission"); e.name = "P9EMIT"
        while e.inputs["Color"].is_linked: t.links.remove(e.inputs["Color"].links[0])
        i = src(m, name)
        if i is None: e.inputs["Color"].default_value = (.8, .8, .8, 1)
        elif i.is_output if hasattr(i, "is_output") else False: t.links.new(i, e.inputs["Color"])
        elif i.bl_idname == "ShaderNodeTexImage": t.links.new(i.outputs["Color"], e.inputs["Color"])
        elif i.is_linked: t.links.new(i.links[0].from_socket, e.inputs["Color"])
        else:
            d = i.default_value; e.inputs["Color"].default_value = tuple(d) if hasattr(d, "__len__") else (d, d, d, 1)
        t.links.new(e.outputs[0], out.inputs["Surface"])


def bake(kind, tag, srgb, **kw):
    for o, p, sfx, cage in ((low, px, "", J.get("cage", .006)), (far, pxb, "_far", J.get("cage", .006) * 4)):
        im = bpy.data.images.new(tag + sfx, p, p, alpha=True); im.colorspace_settings.name = "sRGB" if srgb else "Non-Color"; im.generated_color = (0, 0, 0, 0); node.image = im
        bpy.ops.object.select_all(action="DESELECT"); hi.select_set(True); o.select_set(True); C.view_layer.objects.active = o
        bpy.ops.object.bake(type=kind, use_selected_to_active=True, cage_extrusion=diag * cage, max_ray_distance=diag * cage * 2.5, margin=max(6, p // 128), margin_type="EXTEND", **kw)
        im.filepath_raw = os.path.join(J["out"], tag + sfx + ".png"); im.file_format = "PNG"; im.save()


for m in mats: m.use_backface_culling = False
emit("Base Color"); bake("EMIT", "albedo", True)
if has["rough"]: emit("Roughness"); bake("EMIT", "rough", False)
if has["metal"]: emit("Metallic"); bake("EMIT", "metal", False)
for m in mats:
    if bs[m.name]:
        out = next(x for x in m.node_tree.nodes if x.type == "OUTPUT_MATERIAL" and x.is_active_output); m.node_tree.links.new(bs[m.name], out.inputs["Surface"])
bake("NORMAL", "normal", False, normal_space="TANGENT")
S.cycles.samples = 12; S.world = S.world or bpy.data.worlds.new("w"); S.world.light_settings.distance = diag * .15
hi.hide_render = True
for o, p, sfx in ((low, px // 2, ""),):  # the far atlas goes without: LOD2 and LOD3 lie inside each other
    low.hide_render, far.hide_render = o != low, o != far
    bpy.ops.object.select_all(action="DESELECT"); o.select_set(True); C.view_layer.objects.active = o
    im = bpy.data.images.new("ao" + sfx, p, p); im.colorspace_settings.name = "Non-Color"; node.image = im
    bpy.ops.object.bake(type="AO", margin=8); im.filepath_raw = os.path.join(J["out"], f"ao{sfx}.png"); im.file_format = "PNG"; im.save()
rep["maps"] = has; json.dump(rep, open(os.path.join(J["out"], "bake.json"), "w"))
print("BAKED", J["id"], rep["source_tris"], "->", rep["tris"], px)
