"""Look at the lap: Tools/bl heavy Locations/norway/preview.py -- track_dir out_dir clip width samples frame [frame ...]"""
import os, resource, sys, time
a = sys.argv[sys.argv.index("--") + 1:]; trk, out, clip, w, n = a[0], a[1], a[2], int(a[3]), int(a[4]); os.makedirs(out, exist_ok=True)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import scene, bpy
if os.environ.get("CAR"):                       # previews only: the finished car from a saved file instead of a 3 minute build
    scene._paths(); import common
    common.clear_scene = lambda: bpy.ops.wm.open_mainfile(filepath=os.environ["CAR"]); common.build_car = lambda q: (None, {}, {})
t0 = time.time()
if not os.path.exists(trk + "/track.json"):
    scene.prepare(trk)
S = scene.build(clip, trk, os.environ.get("Q", "draft")); sc = bpy.context.scene; r, c = sc.render, sc.cycles
r.engine = "CYCLES"; c.device = "CPU"; r.resolution_x, r.resolution_y = w, round(w * .65); c.samples, c.adaptive_threshold = n, .03; c.use_denoising, c.denoiser = True, "OPENIMAGEDENOISE"
r.image_settings.file_format = "PNG"; print("BUILT %.0f s" % (time.time() - t0), flush=True)
for f in map(int, a[5:]):
    c.use_animated_seed = False
    t = time.time(); S.frame(f); r.filepath = f"{out}/{clip}_{f:04d}.png"; bpy.ops.render.render(write_still=True)
    print("FRAME %d %.0f s, peak %.2f GB" % (f, time.time() - t, resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6), flush=True)
