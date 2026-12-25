"""Step 3: preview (LOD0 front, LOD0 back, LOD2) and hemi-octahedral impostor (8 x 8 views, 128 px). blender -b -P view_bl.py -- JOB.json"""
import json, math, sys
import bpy, numpy as np
from mathutils import Matrix, Vector
J = json.load(open(sys.argv[sys.argv.index("--") + 1])); O = J["out"]; Z = np.load(O + "/lods.npz"); S = bpy.data.scenes[0]
for o in list(S.objects): bpy.data.objects.remove(o)
A3 = np.float32([1, -1, 1]); V = Z["V0"][:, [0, 2, 1]] * A3
im = {k: bpy.data.images.load(f"{O}/t_{k}.png") for k in ("albedo", "normal", "orm", "albedo_far", "normal_far", "orm_far")}
for k in im:
    if "albedo" not in k: im[k].colorspace_settings.name = "Non-Color"


def mesh(i):
    V, N, U, I = (Z[f"{k}{i}"] for k in "VNUi"); V, N, U, I = V[:, [0, 2, 1]] * A3, N[:, [0, 2, 1]] * A3, np.c_[U[:, 0], 1 - U[:, 1]], I.reshape(-1, 3); m = bpy.data.meshes.new(f"L{i}"); m.from_pydata(V.tolist(), [], I.tolist()); m.uv_layers.new(name="UVMap").data.foreach_set("uv", U[I.ravel()].astype(np.float32).ravel())
    m.shade_smooth(); m.normals_split_custom_set(N[I.ravel()].tolist()); return m


def mat(kind, far=""):
    m = bpy.data.materials.new(kind); m.use_nodes = True; t = m.node_tree; n, l = t.nodes, t.links; n.clear(); out = n.new("ShaderNodeOutputMaterial")
    tex = {}
    for k in ("albedo", "normal", "orm"): tex[k] = n.new("ShaderNodeTexImage"); tex[k].image = im[k + far]
    nm = n.new("ShaderNodeNormalMap"); l.new(tex["normal"].outputs[0], nm.inputs["Color"])
    if kind == "pbr":
        p = n.new("ShaderNodeBsdfPrincipled"); s = n.new("ShaderNodeSeparateColor"); l.new(tex["orm"].outputs[0], s.inputs[0]); l.new(tex["albedo"].outputs[0], p.inputs["Base Color"])
        l.new(s.outputs[1], p.inputs["Roughness"]); l.new(s.outputs[2], p.inputs["Metallic"]); l.new(nm.outputs[0], p.inputs["Normal"]); l.new(p.outputs[0], out.inputs[0]); return m
    e = n.new("ShaderNodeEmission"); l.new(e.outputs[0], out.inputs[0])
    if kind == "back": g = n.new("ShaderNodeNewGeometry"); l.new(g.outputs["Backfacing"], e.inputs[0])
    elif kind == "alb": l.new(tex["albedo"].outputs[0], e.inputs[0])
    else:
        x = n.new("ShaderNodeVectorTransform"); x.vector_type = "NORMAL"; x.convert_from, x.convert_to = "WORLD", "OBJECT"; l.new(nm.outputs[0], x.inputs[0])
        a = n.new("ShaderNodeVectorMath"); a.operation = "MULTIPLY_ADD"; a.inputs[1].default_value = a.inputs[2].default_value = (.5,) * 3; l.new(x.outputs[0], a.inputs[0]); l.new(a.outputs[0], e.inputs[0])
    return m


def obj(m, material, M):
    m = m.copy(); m.materials.clear(); m.materials.append(material); o = bpy.data.objects.new("o", m); o.matrix_world = M; S.collection.objects.link(o); return o


r = S.render; r.engine = "CYCLES"; S.cycles.device = "CPU"; r.image_settings.file_format = "PNG"; S.view_settings.view_transform = "Standard"
cam = bpy.data.objects.new("c", bpy.data.cameras.new("c")); S.collection.objects.link(cam); S.camera = cam
L0, L2, L1 = mesh(0), mesh(2), mesh(1); lo, hi = V.min(0), V.max(0); size = hi - lo; mid = Vector(((lo + hi) / 2).tolist())
# impostor: one orthographic picture of 64 turned copies
G = 8; R = float(np.linalg.norm(V - np.array(mid), axis=1).max()) * 1.01; made = []


def view_dir(i, j):  # hemi-octahedral grid, z up in Blender
    x, y = i / (G - 1) * 2 - 1, j / (G - 1) * 2 - 1; a, b = (x + y) / 2, (x - y) / 2; return Vector((a, b, 1 - abs(a) - abs(b))).normalized()


MA, MN = mat("alb"), mat("nrm")
for i in range(G):
    for j in range(G):
        d = view_dir(i, j); up = Vector((0, 0, 1)) if d.z < .999 else Vector((0, 1, 0)); rx = up.cross(d).normalized(); uy = d.cross(rx)
        M = Matrix((rx, uy, d)).to_4x4()
        made.append(obj(L1, MA, Matrix.Translation(((i - 3.5) * 2 * R, (j - 3.5) * 2 * R, 0)) @ M @ Matrix.Translation(-mid)))
cam.data.type = "ORTHO"; cam.data.ortho_scale = G * 2 * R; cam.location = (0, 0, R * 4); cam.data.clip_start, cam.data.clip_end = R * .01, R * 20
r.resolution_x = r.resolution_y = 1024; r.film_transparent = True; S.cycles.samples = 6; S.cycles.use_denoising = False; r.image_settings.color_mode = "RGBA"; S.cycles.max_bounces = 0
r.filepath = O + "/imp_albedo.png"; bpy.ops.render.render(write_still=True)
for o in made: o.data.materials[0] = MN
S.view_settings.view_transform = "Raw"; r.filepath = O + "/imp_normal.png"; bpy.ops.render.render(write_still=True); S.view_settings.view_transform = "Standard"
MB = mat("back")  # holes: share of visible pixels that show the inside of the surface
for o in made: o.data.materials[0] = MB
r.resolution_x = r.resolution_y = 768; S.cycles.samples = 1; r.filepath = O + "/back.png"; bpy.ops.render.render(write_still=True); q = bpy.data.images.load(O + "/back.png"); q.colorspace_settings.name = "Non-Color"; q = np.array(q.pixels[:]).reshape(-1, 4); q = q[q[:, 3] > .9]; back = float((q[:, 0] > .5).mean())
for o in made: bpy.data.objects.remove(o)
json.dump({"grid": G, "frame": 128, "back": round(back, 4), "radius_m": round(R, 4), "centre": [round(mid.x, 4), round(mid.z, 4), round(-mid.y, 4)], "mapping": "hemi-octahedral, see impostor.gdshader"}, open(O + "/imp.json", "w"))
# preview
P, PF = mat("pbr"), mat("pbr", "_far"); w = max(math.hypot(size[0], size[1]), size[2] * .7) * 1.12; wall = J.get("wall"); turn = [math.radians(a) for a in ((25, -25, 25) if wall else (30, 210, 30))]
for k, (m, a) in enumerate(((L0, turn[0]), (L0, turn[1]), (L2, turn[2]))):
    obj(m, PF if k == 2 else P, Matrix.Translation(((k - 1) * w, 0, 0)) @ Matrix.Rotation(a, 4, "Z") @ Matrix.Translation(Vector((-mid.x, -mid.y, -float(lo[2])))))
g = bpy.data.meshes.new("g"); q = 40 * w; g.from_pydata([(-q, -q, 0), (q, -q, 0), (q, q, 0), (-q, q, 0)], [], [(0, 1, 2, 3)]); gm = bpy.data.materials.new("g"); gm.use_nodes = True; t = gm.node_tree
ch = t.nodes.new("ShaderNodeTexChecker"); ch.inputs["Scale"].default_value = 1 / J.get("checker", .5); ch.inputs["Color1"].default_value = (.27, .27, .27, 1); ch.inputs["Color2"].default_value = (.36, .36, .36, 1); tc = t.nodes.new("ShaderNodeTexCoord"); t.links.new(tc.outputs["Object"], ch.inputs["Vector"]); t.links.new(ch.outputs[0], next(x for x in t.nodes if x.type == "BSDF_PRINCIPLED").inputs["Base Color"])
g.materials.append(gm); go = bpy.data.objects.new("g", g); go.location.z = -.001 * w; S.collection.objects.link(go)
sun = bpy.data.objects.new("s", bpy.data.lights.new("s", "SUN")); sun.data.energy = 3.2; sun.data.angle = .02; sun.rotation_euler = (math.radians(48), 0, math.radians(35)); S.collection.objects.link(sun)
S.world = bpy.data.worlds.new("w"); S.world.use_nodes = True; S.world.node_tree.nodes["Background"].inputs[0].default_value = (.55, .7, 1, 1); S.world.node_tree.nodes["Background"].inputs[1].default_value = .75
cam.data.type = "PERSP"; cam.data.lens = 70; h = float(size[2]); W, H = 1050, 400; D = 3.05 * w / (36 / 70); D = max(D, h * 1.25 / (36 / 70 * H / W)); tgt = Vector((0, 0, h * .47)); el = math.radians(14)
cam.location = tgt + Vector((0, -math.cos(el), math.sin(el))) * D; cam.rotation_euler = (tgt - cam.location).to_track_quat("-Z", "Y").to_euler(); cam.data.clip_end = D * 60
r.resolution_x, r.resolution_y = W, H; r.film_transparent = False; S.cycles.samples = 14; S.cycles.max_bounces = 3; S.cycles.use_denoising = True; r.image_settings.color_mode = "RGB"; r.image_settings.file_format = "JPEG"; r.image_settings.quality = 88
r.filepath = O + "/preview.jpg"; bpy.ops.render.render(write_still=True); print("VIEWED", J["id"])
