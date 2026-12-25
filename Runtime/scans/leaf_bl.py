"""Foliage path (alpha-cut leaves keep their own cards and textures). blender -b -P leaf_bl.py -- JOB.json : cleans, scales, makes LOD0-3, impostor, preview, collision.
Far LODs drop leaf cards and enlarge the rest so that the crown keeps its density; trunks are decimated."""
import json, math, os, site, sys
import bpy, bmesh, numpy as np
from mathutils import Matrix, Vector
J = json.load(open(sys.argv[sys.argv.index("--") + 1])); O = J["out"]; site.addsitedir(J["site"]); S, C = bpy.data.scenes[0], bpy.context
from scipy.sparse import coo_matrix; from scipy.sparse.csgraph import connected_components
for o in list(S.objects): bpy.data.objects.remove(o)
bpy.ops.import_scene.gltf(filepath=J["raw"]); obs = [o for o in S.objects if o.type == "MESH" and (not J.get("only") or any(k in o.name for k in J["only"]))]; names = [o.name for o in S.objects if o.type == "MESH"]
if not obs: sys.exit("objects: " + ", ".join(names))
bpy.ops.object.select_all(action="DESELECT")
for o in obs:
    o.data = o.data.copy(); o.modifiers.clear(); o.select_set(True)
C.view_layer.objects.active = obs[0]; bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM"); bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
if len(obs) > 1: bpy.ops.object.join()
b = C.view_layer.objects.active; [bpy.data.objects.remove(o) for o in list(S.objects) if o != b]; me = b.data
co = lambda m: (lambda a: (m.vertices.foreach_get("co", a), a.reshape(-1, 3))[1])(np.empty(len(m.vertices) * 3, np.float32))
def setco(m, a): m.vertices.foreach_set("co", a.astype(np.float32).ravel()); m.update()
if J.get("box"):  # keep one plant of a set: x0 x1 y0 y1 as fractions
    a = co(me); u = (a - a.min(0)) / np.ptp(a, 0); x0, x1, y0, y1 = J["box"]; dead = (u[:, 0] < x0) | (u[:, 0] > x1) | (u[:, 1] < y0) | (u[:, 1] > y1)
    bm = bmesh.new(); bm.from_mesh(me); bm.verts.ensure_lookup_table(); bmesh.ops.delete(bm, geom=[bm.verts[i] for i in np.flatnonzero(dead)], context="VERTS"); bm.to_mesh(me); bm.free()
a = co(me); lo, hi = a.min(0), a.max(0); ax, mm = J["dim"]; k = 1 if ax == "unit" else mm / {"z": hi[2] - lo[2], "w": max(hi[:2] - lo[:2]), "max": max(hi - lo)}[ax]
foot = a[a[:, 2] < lo[2] + .03 * (hi[2] - lo[2])].mean(0); a = (a - [foot[0], foot[1], lo[2]]) * k; setco(me, a)  # pivot at the foot of the trunk
bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.triangulate(bm, faces=bm.faces); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=float(np.ptp(a, 0).max()) * 1e-6); bm.to_mesh(me); bm.free()
mats = [s.material for s in b.material_slots]; leaf = np.zeros(max(len(mats), 1), bool); info = []
for i, m in enumerate(mats):
    p = next((x for x in m.node_tree.nodes if x.type == "BSDF_PRINCIPLED"), None) if m else None
    if p is None: continue
    leaf[i] = p.inputs["Alpha"].is_linked or bool(J.get("leafmat") and any(q in m.name for q in J["leafmat"])); info.append([m.name, bool(leaf[i])])
    if not p.inputs["Metallic"].is_linked: p.inputs["Metallic"].default_value = 0
    if not p.inputs["Roughness"].is_linked: p.inputs["Roughness"].default_value = max(p.inputs["Roughness"].default_value, .55)
bpy.ops.object.shade_smooth()


def tri(m): f = np.empty(len(m.loops), np.int32); m.loops.foreach_get("vertex_index", f); return f.reshape(-1, 3)


def lod(r):
    o = b.copy(); o.data = me.copy(); C.collection.objects.link(o); m = o.data
    if r == 1: return o
    f = tri(m); mi = np.empty(len(f), np.int32); m.polygons.foreach_get("material_index", mi); L = leaf[mi]; n = len(m.vertices); E = np.r_[f[:, :2], f[:, 1:]]
    lab = connected_components(coo_matrix((np.ones(len(E)), (E[:, 0], E[:, 1])), shape=(n, n)), directed=False)[1]; lc = np.unique(lab[f[L].ravel()]) if L.any() else np.array([], int); share = 1.
    if len(lc) > 60:  # many cards: drop some and enlarge the others about their own centre
        share = max(r ** .6, .12); drop = np.random.default_rng(3).permutation(lc)[int(len(lc) * share):]; a = co(m); g = min(share ** -.45, 2.2); il = np.isin(lab, lc); cnt = np.bincount(lab, minlength=lab.max() + 1); ctr = np.stack([np.bincount(lab, a[:, q], lab.max() + 1) / np.maximum(cnt, 1) for q in range(3)], 1)[lab]
        a = np.where(il[:, None], ctr + (a - ctr) * g, a); setco(m, a); bm = bmesh.new(); bm.from_mesh(m); bm.verts.ensure_lookup_table(); bmesh.ops.delete(bm, geom=[bm.verts[i] for i in np.flatnonzero(np.isin(lab, drop))], context="VERTS"); bm.to_mesh(m); bm.free()
    bpy.ops.object.select_all(action="DESELECT"); o.select_set(True); C.view_layer.objects.active = o; q = len(me.polygons) * r / max(len(m.polygons), 1)
    if q < .95: d = o.modifiers.new("d", "DECIMATE"); d.ratio = q; bpy.ops.object.modifier_apply(modifier="d")
    return o


n0 = len(me.polygons); top = min(1, J["tris"] / n0); R = [top, top * .45, top * .16, top * .05]; L = [lod(r) for r in R]
for i, o in enumerate(L): o.name = o.data.name = f"LOD{i}"
bpy.data.objects.remove(b); bpy.ops.object.select_all(action="DESELECT")
for o in L: o.select_set(True)
bpy.ops.export_scene.gltf(filepath=O + "/leaf_src.glb", use_selection=True, export_yup=True, export_image_format="AUTO", export_animations=False)
a = co(L[0].data); sz = np.ptp(a, 0); trunk = a[a[:, 2] < sz[2] * .5]; r_ = float(np.percentile(np.hypot(*(trunk[:, :2] - np.median(trunk[:, :2], 0)).T), 60)) if len(trunk) else .1
c0 = np.median(trunk[:, :2], 0) if len(trunk) else np.zeros(2); r_ = min(r_, sz[2] * .06); ring = [[float(c0[0] + r_ * math.cos(t)), h, float(-c0[1] - r_ * math.sin(t))] for h in (0., float(sz[2] * .5)) for t in np.linspace(0, 2 * math.pi, 9)[:-1]]
json.dump({"kind": "convex", "hulls": [ring], "note": "trunk only"}, open(O + "/col.json", "w"))
px = max([max(n.image.size) for m in mats if m for n in m.node_tree.nodes if n.type == "TEX_IMAGE" and n.image] or [0])
json.dump(dict(size=[round(float(v), 3) for v in (sz[0], sz[2], sz[1])], tris=[len(o.data.polygons) for o in L], tex=min(px, 2048), tex_far=min(px, 2048), texels_per_m=0, hulls=1, source_tris=n0, materials=info, objects=names[:30], flags=[] if leaf.any() else ["no alpha-cut material found"]), open(O + "/report.json", "w"), indent=1)
# pictures
r = S.render; r.engine = "CYCLES"; S.cycles.device = "CPU"; S.view_settings.view_transform = "Standard"; S.cycles.transparent_max_bounces = 24; cam = bpy.data.objects.new("c", bpy.data.cameras.new("c")); S.collection.objects.link(cam); S.camera = cam


def flat(m, normal):
    m = m.copy(); t = m.node_tree; n, l = t.nodes, t.links; p = next(x for x in n if x.type == "BSDF_PRINCIPLED"); out = next(x for x in n if x.type == "OUTPUT_MATERIAL"); e = n.new("ShaderNodeEmission"); mix, tr = n.new("ShaderNodeMixShader"), n.new("ShaderNodeBsdfTransparent")
    if normal: g = n.new("ShaderNodeNewGeometry"); x = n.new("ShaderNodeVectorTransform"); x.vector_type = "NORMAL"; x.convert_from, x.convert_to = "WORLD", "OBJECT"; l.new(g.outputs["Normal"], x.inputs[0]); q = n.new("ShaderNodeVectorMath"); q.operation = "MULTIPLY_ADD"; q.inputs[1].default_value = q.inputs[2].default_value = (.5,) * 3; l.new(x.outputs[0], q.inputs[0]); l.new(q.outputs[0], e.inputs[0])
    elif p.inputs["Base Color"].is_linked: l.new(p.inputs["Base Color"].links[0].from_socket, e.inputs[0])
    else: e.inputs[0].default_value = p.inputs["Base Color"].default_value
    if p.inputs["Alpha"].is_linked: gt = n.new("ShaderNodeMath"); gt.operation = "GREATER_THAN"; gt.inputs[1].default_value = .4; l.new(p.inputs["Alpha"].links[0].from_socket, gt.inputs[0]); l.new(gt.outputs[0], mix.inputs[0])
    else: mix.inputs[0].default_value = 1
    l.new(tr.outputs[0], mix.inputs[1]); l.new(e.outputs[0], mix.inputs[2]); l.new(mix.outputs[0], out.inputs[0]); return m


for o in L: o.hide_render = True
mid = Vector(((a.min(0) + a.max(0)) / 2).tolist()); RR = float(np.linalg.norm(a - np.array(mid), axis=1).max()) * 1.01; G = 8; made = []; M1 = L[1].data
for normal in (False, True):
    m = M1.copy(); mm_ = [flat(s, normal) if s else None for s in M1.materials]; m.materials.clear(); [m.materials.append(x) for x in mm_]
    for i in range(G):
        for j in range(G):
            x, y = i / (G - 1) * 2 - 1, j / (G - 1) * 2 - 1; u, v = (x + y) / 2, (x - y) / 2; d = Vector((u, v, 1 - abs(u) - abs(v))).normalized(); up = Vector((0, 0, 1)) if d.z < .999 else Vector((0, 1, 0)); rx = up.cross(d).normalized()
            o = bpy.data.objects.new("i", m); o.matrix_world = Matrix.Translation(((i - 3.5) * 2 * RR, (j - 3.5) * 2 * RR, 0)) @ Matrix((rx, d.cross(rx), d)).to_4x4() @ Matrix.Translation(-mid); S.collection.objects.link(o); made.append(o)
    cam.data.type = "ORTHO"; cam.data.ortho_scale = G * 2 * RR; cam.location = (0, 0, RR * 4); cam.data.clip_start, cam.data.clip_end = RR * .01, RR * 20; r.resolution_x = r.resolution_y = 2048; r.film_transparent = True; S.cycles.samples = 6; S.cycles.use_denoising = False; S.cycles.max_bounces = 0
    r.image_settings.file_format, r.image_settings.color_mode = "PNG", "RGBA"; S.view_settings.view_transform = "Raw" if normal else "Standard"; r.filepath = O + ("/imp_normal.png" if normal else "/imp_albedo.png"); bpy.ops.render.render(write_still=True); [bpy.data.objects.remove(o) for o in made]; made = []
json.dump({"grid": G, "frame": 256, "back": 0, "radius_m": round(RR, 4), "centre": [round(mid.x, 4), round(mid.z, 4), round(-mid.y, 4)], "mapping": "hemi-octahedral, see impostor.gdshader"}, open(O + "/imp.json", "w"))
S.view_settings.view_transform = "Standard"; w = max(math.hypot(sz[0], sz[1]) * .8, sz[2] * .5) * 1.1
for q, (o, t) in enumerate(((L[0], .5), (L[1], .5), (L[2], .5))):
    o.hide_render = False; o.matrix_world = Matrix.Translation(((q - 1) * w, 0, 0)) @ Matrix.Rotation(t, 4, "Z")
bpy.ops.mesh.primitive_plane_add(size=90 * w); g = C.object; gm = bpy.data.materials.new("g"); gm.use_nodes = True; gm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (.3, .3, .3, 1); g.data.materials.append(gm)
s = bpy.data.objects.new("s", bpy.data.lights.new("s", "SUN")); s.data.energy = 3.2; s.data.angle = .02; s.rotation_euler = (.84, 0, .6); S.collection.objects.link(s); S.world = bpy.data.worlds.new("w"); S.world.use_nodes = True; bg = S.world.node_tree.nodes["Background"]; bg.inputs[0].default_value = (.55, .7, 1, 1); bg.inputs[1].default_value = .75
h = float(sz[2]); D = max(3.05 * w / .514, h * 1.25 / .196); cam.data.type = "PERSP"; cam.data.lens = 70; T = Vector((0, 0, h * .48)); el = .1; cam.location = T + Vector((0, -math.cos(el), math.sin(el))) * D; cam.rotation_euler = (T - cam.location).to_track_quat("-Z", "Y").to_euler(); cam.data.clip_end = D * 60
r.resolution_x, r.resolution_y = 1050, 400; r.film_transparent = False; S.cycles.samples = 20; S.cycles.max_bounces = 4; S.cycles.use_denoising = True; r.image_settings.color_mode = "RGB"; r.image_settings.file_format = "JPEG"; r.filepath = O + "/preview.jpg"; bpy.ops.render.render(write_still=True); print("LEAF", J["id"], [len(o.data.polygons) for o in L])
