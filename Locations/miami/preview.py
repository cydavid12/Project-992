"""Tools/bl light|heavy Locations/miami/preview.py -- track_dir out_prefix frames width samples [clip] [quality] : stills for review."""
import os, sys, time, resource
import bpy
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import scene
a = [q for q in sys.argv[sys.argv.index("--") + 1:] if not q.startswith("--")]; td, out, frames, w, spp = a[0], a[1], [int(q) for q in a[2].split(",")], int(a[3]), int(a[4]); clip = a[5] if len(a) > 5 else "loop"; q = a[6] if len(a) > 6 else "draft"
t = time.time(); S = scene.build(clip, td, q, sky_width=8192 if w > 1100 else 4096, events=tuple(filter(None, os.environ.get('MIA_EVENTS', '').split(',')))); print("BUILD %.0f s" % (time.time() - t), flush=True)
sc = bpy.context.scene; r = sc.render; r.engine = "CYCLES"; sc.cycles.device = "CPU"; r.resolution_x, r.resolution_y, r.resolution_percentage = w, round(w * .65), 100
sc.cycles.samples, sc.cycles.use_adaptive_sampling, sc.cycles.adaptive_threshold, sc.cycles.use_denoising = spp, True, .015, True; r.use_persistent_data = True
if len(a) > 7:                                                   # free look: x,y,z,tx,ty,tz
    from mathutils import Vector
    v = [float(q) for q in a[7].split(",")]; c = bpy.data.objects.new("Look", bpy.data.cameras.new("Look")); sc.collection.objects.link(c); c.data.clip_end = 14000; c.data.lens = 28
    c.location = v[:3]; c.rotation_euler = (Vector(v[3:]) - Vector(v[:3])).to_track_quat("-Z", "Y").to_euler(); sc.camera = c
for f in frames:
    t = time.time(); S.frame(f); t1 = time.time(); r.filepath = "%s_%s_%04d.png" % (out, clip, f); bpy.ops.render.render(write_still=True)
    print("FRAME %d set %.1f s render %.0f s peak %.2f GB" % (f, t1 - t, time.time() - t1, resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6), flush=True)
