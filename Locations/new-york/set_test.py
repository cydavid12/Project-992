"""Set only, no car or life: Tools/bl heavy set_test.py -- OUT "name@x,y,z,tx,ty,tz,fov;..." [WxH] [samples] [full]"""
import math, os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import bpy
A = sys.argv[sys.argv.index("--") + 1:]; t0 = time.time()
import ny_kit as nk, ny_square as sq, ny_look
from mathutils import Vector
import buildings as W
bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; col = bpy.data.collections.new("set"); sc.collection.children.link(col)
P = sq.Place(); S, bl = sq.build(P, col, cut="nocut" not in A); S.pose(20.); sq.street.set_signals(34.)
print("BUILT %.0f s" % (time.time() - t0), bl.stats, "shops", bl.n, "screens", S.n, "lights", len(nk.LIGHTS), "polys", sum(len(o.data.polygons) for o in col.objects if o.type == "MESH"), flush=True)
import collections
cc = collections.Counter()
for o in col.objects:
    if o.type == "MESH": cc[o.data.name.rstrip("0123456789._")] += len(o.data.polygons)
print("TOP", cc.most_common(14), flush=True)
ny_look.world(); ny_look.colour(sc); W.set_env(hour=20.4, wet=.65, grime=.6, gain=1.1, pixel=.0006)
for i, l in enumerate(nk.LIGHTS):
    q = bpy.data.lights.new(f"L{i}", "AREA"); q.shape, q.size, q.size_y = "RECTANGLE", *l["size"]; q.color, q.energy, q.spread = l["color"], l["watts"], math.radians(l["spread"]); o = bpy.data.objects.new(q.name, q); col.objects.link(o); at = Vector(l["at"])
    o.matrix_world = sq.Matrix.Translation(at) @ (Vector(l["aim"]) - at).to_track_quat("-Z", "Y").to_matrix().to_4x4(); o.visible_camera = False; o.visible_glossy = l["gloss"]
w, h = map(int, (A[2] if len(A) > 2 else "960x600").split("x")); r = sc.render; r.engine = "CYCLES"; r.resolution_x, r.resolution_y = w, h; c = sc.cycles; c.samples = int(A[3]) if len(A) > 3 else 24; c.use_adaptive_sampling, c.adaptive_threshold, c.use_denoising = True, .04, True; c.transparent_max_bounces = 24; c.max_bounces = 5; c.diffuse_bounces = 2; c.glossy_bounces = 3; c.sample_clamp_indirect = 6; c.use_light_tree = True
for q in A[1].split(";"):
    n, v = q.split("@"); v = [float(x) for x in v.split(",")]; cam = bpy.data.objects.new(n, bpy.data.cameras.new(n)); sc.collection.objects.link(cam); cam.location = v[:3]; cam.rotation_euler = (Vector(v[3:6]) - Vector(v[:3])).to_track_quat("-Z", "Y").to_euler(); cam.data.angle = math.radians(v[6]); cam.data.clip_end = 3000; sc.camera = cam
    t = time.time(); r.filepath = f"{A[0]}/{n}.png"; r.image_settings.file_format = "PNG"; bpy.ops.render.render(write_still=True); print("DONE", n, "%.0f s" % (time.time() - t), next(l for l in open("/proc/self/status") if l.startswith("VmHWM")).split()[1], flush=True)
