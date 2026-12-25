"""Delivery stills: Tools/bl heavy Locations/dubai/stills.py -- OUT_DIR NAMES WIDTH SAMPLES   names: hero mouth street shops"""
import math, os, resource, sys, time
import bpy
from mathutils import Vector
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import scene
out, names, width, spp = sys.argv[sys.argv.index("--") + 1:]
trk = os.path.join(out, "trk_stills"); os.makedirs(trk, exist_ok=True); scene.prepare(trk); s = scene.build("loop", trk, "final" if os.environ.get("QUAL", "final") == "final" else "draft"); sc = bpy.context.scene; L = s.L
r = sc.render; r.engine = "CYCLES"; r.resolution_x, r.resolution_y = int(width), round(int(width) * .65); c = sc.cycles; c.samples, c.use_denoising, c.adaptive_threshold = int(spp), True, .02
r.threads_mode, r.threads = "FIXED", 4; r.image_settings.file_format = "PNG"
for n in names.split(","):
    t = time.time(); s.frame({"hero": 690, "mouth": 112, "street": 830, "shops": 835}[n]); sc.camera = s.cam
    if n in ("street", "shops"):                                               # eye level on the pavement, 10 to 30 m from the shelter
        cam = bpy.data.objects.new("Still", bpy.data.cameras.new("Still")); sc.collection.objects.link(cam); cam.data.angle, cam.data.clip_end = math.radians(48), 30000
        cam.location = L.at(851., 36.4, 1.7); cam.rotation_euler = (Vector([float(x) for x in L.at(884., 28.5, 3.4)]) - cam.location).to_track_quat("-Z", "Y").to_euler(); sc.camera = cam
        if n == "shops":                                            # across the pavement to the showroom
            cam.location = L.at(872.5, 30.2, 1.65); cam.rotation_euler = (Vector([float(x) for x in L.at(890., 40., 2.1)]) - cam.location).to_track_quat("-Z", "Y").to_euler()
    r.filepath = os.path.join(out, n + ".png"); bpy.ops.render.render(write_still=True)
    print("STILL", n, round(time.time() - t), "s  peak GB", round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2 ** 20, 2), flush=True)
