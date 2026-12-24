"""Preview renders: Tools/bl light|heavy Locations/swiss-alps/preview.py -- TRACK_DIR OUT_PREFIX CLIP f1,f2 WIDTH SAMPLES QUALITY [parts|-] [camera: x,y,z,yawdeg,pitchdeg,fov]"""
import os, resource, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, math, scene; sys.path.append(os.path.join(scene.ROOT, "Vehicle")); import common
CACHED = os.environ.get("P992_CAR_BLEND")                                 # previews only: a saved build of the finished car
if CACHED and os.path.exists(CACHED):
    def _car(quality, **k):
        with bpy.data.libraries.load(CACHED) as (src, dst): dst.collections = ["P992"]
        bpy.context.scene.collection.children.link(dst.collections[0]); return None, {}, {}
    common.build_car = _car
a = sys.argv[sys.argv.index("--") + 1:]; trk, out, clip, fr, w, spp, q = a[:7]; parts = a[7].split(",") if len(a) > 7 and a[7] != "-" else None; t = time.time()
if not os.path.exists(os.path.join(trk, "track.json")): scene.prepare(trk)
scene.CW_LAYERS = tuple(filter(None, os.environ.get("P992_CW_LAYERS", "").split(","))) or None
ev = tuple(filter(None, os.environ.get("P992_EVENTS", "").split(",")))
s = scene.build(clip, trk, q, events=ev, **({"parts": parts} if parts else {})); sc = bpy.context.scene; print("BUILD %.0f s" % (time.time() - t), flush=True)
r = sc.render; r.engine = "CYCLES"; r.resolution_x = int(w); r.resolution_y = int(w) * 1664 // 2560; r.resolution_percentage = 100; c = sc.cycles; c.device = "CPU"; c.samples = int(spp); c.use_adaptive_sampling = True; c.adaptive_threshold = .02
c.use_denoising = True; c.denoiser = "OPENIMAGEDENOISE"; r.image_settings.file_format = "PNG"; r.image_settings.color_depth = "8"; r.use_persistent_data = True
for f in fr.split(","):
    s.frame(int(f)); t = time.time()
    if len(a) > 8:
        x, y, z, yaw, p, fov = map(float, a[8].split(",")); o = bpy.data.objects.new("View", bpy.data.cameras.new("View")); sc.collection.objects.link(o); o.location = (x, y, z); o.rotation_euler = (math.pi / 2 + math.radians(p), 0, math.radians(yaw)); o.data.angle = math.radians(fov); o.data.clip_end = 30000; sc.camera = o
    r.filepath = f"{out}_{clip}_{int(f):04d}.png"; bpy.ops.render.render(write_still=True); print("FRAME %s %.0f s peak %.2f GB" % (f, time.time() - t, resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2**20), flush=True)
