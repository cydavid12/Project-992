"""Cycles picture of the finished car with the camera, sky and road of godot/view.gd. -- DIR OUT SHOT[,SHOT] HDRI [WxH] [SAMPLES] [az,el,power]"""
import json, math, os, re, sys
import bpy
from mathutils import Vector
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
d, out, shots, hdri, *r = sys.argv[sys.argv.index("--") + 1:]
W, H = (int(x) for x in (r[0] if r else "960x600").split("x")); spp = int(r[1]) if len(r) > 1 else 32; sun = [float(x) for x in r[2].split(",")] if len(r) > 2 else [0, 0, 0]
src = open(os.path.join(ROOT, "Runtime", "vehicle", "godot", "view.gd")).read()
SHOTS = {m[0]: [float(x) for x in m[1:]] for m in re.findall(r'"(\w+)": \[Vector3\(([^,]+), ([^,]+), ([^)]+)\), Vector3\(([^,]+), ([^,]+), ([^)]+)\), ([\d.]+)\]', src)}
G = lambda x, y, z: Vector((x, 2.457 / 2 - z, y))            # Godot -> car datum
bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene
for f in sorted(x for x in os.listdir(d) if x.startswith("src_") and x.endswith(".blend")):
    with bpy.data.libraries.load(os.path.join(d, f)) as (a, b):
        b.collections = ["P992"]
    sc.collection.children.link(b.collections[0])
for o in bpy.data.objects:
    for m in o.modifiers:
        m.show_viewport = m.show_render = True
sys.path.insert(0, os.path.join(ROOT, "Vehicle")); import lights_mats
for k, (ch, p) in lights_mats.EMIT.items():
    m = bpy.data.materials.get(k)
    if m and "Level" in m.node_tree.nodes:
        m.node_tree.nodes["Level"].outputs[0].default_value = p if ch == "running" else 0.0
for m in bpy.data.materials:
    m.cycles.emission_sampling = "NONE" if not m.name.startswith("P992_Lamp") else m.cycles.emission_sampling
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True; N, L = w.node_tree.nodes, w.node_tree.links; e = N.new("ShaderNodeTexEnvironment"); e.image = bpy.data.images.load(hdri); c = N.new("ShaderNodeTexCoord"); q = N.new("ShaderNodeMapping"); q.inputs["Rotation"].default_value[2] = -math.pi / 2
L.new(c.outputs["Generated"], q.inputs[0]); L.new(q.outputs[0], e.inputs[0]); bg = next(n for n in N if n.type == "BACKGROUND"); L.new(e.outputs[0], bg.inputs[0])
if sun[2] > 0:
    az, el = math.radians(sun[0]), math.radians(sun[1]); l = bpy.data.lights.new("s", "SUN"); l.energy = sun[2]; l.color = (1, .85, .67); l.angle = math.radians(.53); o = bpy.data.objects.new("s", l); sc.collection.objects.link(o); o.rotation_euler = Vector((math.sin(az) * math.cos(el), math.cos(az) * math.cos(el), math.sin(el))).to_track_quat("Z", "Y").to_euler()
bpy.ops.mesh.primitive_plane_add(size=400); g = bpy.context.object; m = bpy.data.materials.new("road"); m.use_nodes = True; p = m.node_tree.nodes["Principled BSDF"]; p.inputs["Base Color"].default_value = (.1, .1, .1, 1); p.inputs["Roughness"].default_value = .85; g.data.materials.append(m)
cam = bpy.data.objects.new("c", bpy.data.cameras.new("c")); sc.collection.objects.link(cam); sc.camera = cam; cam.data.clip_start = .05; cam.data.sensor_fit = "HORIZONTAL"
r = sc.render; r.engine = "CYCLES"; sc.cycles.samples = spp; sc.cycles.use_denoising = True; sc.cycles.transparent_max_bounces = 24; r.resolution_x, r.resolution_y = W, H; sc.view_settings.view_transform = "AgX"; r.image_settings.file_format = "PNG"; r.use_persistent_data = True
for s in shots.split(","):
    v = SHOTS[s]; a, t = G(*v[:3]), G(*v[3:6]); cam.location = a; cam.rotation_euler = (t - a).to_track_quat("-Z", "Y").to_euler(); cam.data.angle = math.radians(v[6]); r.filepath = f"{out}_{s}.png"; bpy.ops.render.render(write_still=True); print("REF", s, flush=True)
