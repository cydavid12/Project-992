"""Previews: Tools/bl light Locations/dubai/preview.py -- OUT_DIR CLIP FRAMES WIDTH SAMPLES [THREADS]"""
import os, resource, sys, time
import bpy
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import scene
out, clip, frames, width, spp, *more = sys.argv[sys.argv.index("--") + 1:]
trk = os.path.join(out, f"trk_{clip}_{os.getpid()}"); os.makedirs(trk, exist_ok=True)
t = time.time(); scene.prepare(trk); s = scene.build(clip, trk, "draft"); sc = bpy.context.scene; print("BUILD", round(time.time() - t), "s", len(bpy.data.objects), "objects", s.kits[0].stats(), flush=True)
tri = {}
for o in bpy.data.objects:
    if o.type == "MESH" and o.users_collection:
        k = o.users_collection[0].name; u = tri.setdefault(k, [set(), 0, 0]); u[2] += 1
        if o.data.name not in u[0]:
            u[0].add(o.data.name); u[1] += len(o.data.polygons)
print("POLYS", {k: (v[1], v[2]) for k, v in tri.items()}, "RSS", round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2 ** 20, 2), flush=True)
if int(width) == 0:
    sys.exit()
r = sc.render; r.engine = "CYCLES"; r.resolution_x, r.resolution_y = int(width), round(int(width) * .65); c = sc.cycles; c.samples, c.use_denoising, c.adaptive_threshold = int(spp), True, .03
r.threads_mode, r.threads = "FIXED", int(more[0]) if more else 1; r.use_persistent_data = False; r.image_settings.file_format = "PNG"
for f in map(int, frames.split(",")):
    t = time.time(); s.frame(f); r.filepath = os.path.join(out, f"{clip}_{f:04d}_{width}.png"); bpy.ops.render.render(write_still=True)
    print("FRAME", f, round(time.time() - t), "s  peak GB", round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2 ** 20, 2), flush=True)
