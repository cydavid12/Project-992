"""Path-traced truth of canyon.json under the engine's own sun and sky. venv/bin/python gi_truth.py PREFIX pano.bin SAMPLES (bpy from PyPI)"""
import bpy, json, sys, numpy as np
P, pano, spp = sys.argv[1], sys.argv[2], int(sys.argv[3]); bpy.ops.wm.read_factory_settings(use_empty=True); S = bpy.context.scene
for i, (c, s, col) in enumerate(json.load(open("canyon.json"))):
    bpy.ops.mesh.primitive_cube_add(size=1, location=(c[0], -c[2], c[1])); o = bpy.context.object; o.scale = (s[0], s[2], s[1]); m = bpy.data.materials.new(str(i)); m.use_nodes = True; n = m.node_tree.nodes; n.clear()
    d, u = n.new("ShaderNodeBsdfDiffuse"), n.new("ShaderNodeOutputMaterial"); d.inputs[0].default_value = (*col, 1); m.node_tree.links.new(d.outputs[0], u.inputs[0]); o.data.materials.append(m)
L = json.load(open(P + "_light.json")); from mathutils import Vector
l = bpy.data.lights.new("sun", "SUN"); l.angle = .00925; l.energy = max(L[:3]); l.color = [x / max(L[:3]) for x in L[:3]]; o = bpy.data.objects.new("sun", l); S.collection.objects.link(o)
o.rotation_euler = Vector((L[3], -L[5], L[4])).to_track_quat("Z", "Y").to_euler()
a = np.fromfile(pano, np.float32); E = np.roll(a[7:].reshape(512, 1024, 3)[:, ::-1], 256, 1); I = bpy.data.images.new("sky", 1024, 512, float_buffer=True); px = np.ones((512, 1024, 4), np.float32); px[..., :3] = E[::-1]; I.pixels.foreach_set(px.ravel()); I.pack()
w = bpy.data.worlds.new("w"); S.world = w; w.use_nodes = True; t = w.node_tree; t.nodes.clear(); e, b, u = (t.nodes.new(x) for x in ("ShaderNodeTexEnvironment", "ShaderNodeBackground", "ShaderNodeOutputWorld")); e.image = I; t.links.new(e.outputs[0], b.inputs[0]); t.links.new(b.outputs[0], u.inputs[0])
c = bpy.data.cameras.new("c"); c.sensor_fit = "VERTICAL"; c.angle = np.radians(58); c.clip_end = 4000; o = bpy.data.objects.new("c", c); o.location = (1.8, -4, 1.5); o.rotation_euler = (np.pi / 2, 0, 0); S.collection.objects.link(o); S.camera = o
S.render.engine = "CYCLES"; S.cycles.samples = spp; S.cycles.use_denoising = True; S.cycles.diffuse_bounces = 8; S.render.resolution_x, S.render.resolution_y = 384, 216; S.view_settings.view_transform = "Raw"
S.render.image_settings.file_format = "OPEN_EXR"; S.render.image_settings.color_depth = "32"; S.render.filepath = P + "_truth.exr"; bpy.ops.render.render(write_still=True)
J = bpy.data.images.load(P + "_truth.exr"); J.colorspace_settings.name = "Non-Color"; q = np.empty(384 * 216 * 4, np.float32); J.pixels.foreach_get(q); q.reshape(216, 384, 4)[::-1, :, :3].astype(np.float32).tofile(P + "_truth.bin")
