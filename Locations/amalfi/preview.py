"""Pictures of chosen frames: Tools/bl light|heavy Locations/amalfi/preview.py -- --track DIR --out DIR --frames 0,720 [--clip loop]
[--size 640x416] [--samples 24] [--quality draft] [--only land,sea,road,car] [--cam x,y,z,tx,ty,tz] [--close]"""
import argparse, ctypes, gc, json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import numpy as np
from mathutils import Vector

ap = argparse.ArgumentParser(prog="preview.py")
for n, d in (("track", None), ("out", None), ("frames", "720"), ("clip", "loop"), ("size", "640x416"), ("samples", "24"), ("quality", "draft"), ("only", ""), ("cam", ""), ("ext", "png"), ("threads", "0"), ("pre", "")):
    ap.add_argument("--" + n, default=d)
ap.add_argument("--events", default=""); ap.add_argument("--noblur", action="store_true")
a = ap.parse_args(sys.argv[sys.argv.index("--") + 1:])
import scene
scene._paths(); import place
t0 = time.time(); os.makedirs(a.out, exist_ok=True)
ev = tuple(q for q in a.events.split(",") if q); S = place.Amalfi(a.clip, a.track, a.quality, set(a.only.split(",")), ev) if a.only else scene.build(a.clip, a.track, a.quality, ev)
sc = bpy.context.scene; r, cy = sc.render, sc.cycles; r.engine = "CYCLES"
r.resolution_x, r.resolution_y = (int(v) for v in a.size.split("x")); r.resolution_percentage = 100
cy.samples, cy.adaptive_threshold, cy.use_adaptive_sampling, cy.use_denoising, cy.denoiser = int(a.samples), .02, True, True, "OPENIMAGEDENOISE"
if int(a.threads):
    r.threads_mode, r.threads = "FIXED", int(a.threads)
r.image_settings.file_format = "PNG" if a.ext == "png" else "JPEG"; r.image_settings.quality = 90
if a.noblur:
    r.use_motion_blur = False
gb = lambda k: round(int(next(l for l in open("/proc/self/status") if l.startswith(k)).split()[1]) / 2**20, 2)
gc.collect(); ctypes.CDLL("libc.so.6").malloc_trim(0)
print("BUILD %.0f s, peak %.2f GB, now %.2f GB" % (time.time() - t0, gb("VmHWM"), gb("VmRSS")), flush=True)
home = sc.camera
for item in a.frames.split(","):                                                  # frame[@WxH[@samples[@x:y:z:tx:ty:tz:lens]]] or frame@WxH@samples@crop:x:y:w:h (pixels from the top left)
    f, *more = item.split("@"); t = time.time(); r.resolution_x, r.resolution_y = (int(v) for v in (more[0] if more else a.size).split("x")); cy.samples = int(more[1] if len(more) > 1 else a.samples)
    crop = [int(q) for q in more.pop().split(":")[1:]] if more and more[-1].startswith("crop") else None; r.use_border = r.use_crop_to_border = bool(crop)
    if crop:
        x, y, w, h = crop; r.border_min_x, r.border_max_x, r.border_min_y, r.border_max_y = x / r.resolution_x, (x + w) / r.resolution_x, 1 - (y + h) / r.resolution_y, 1 - y / r.resolution_y
    S.frame(int(f)); view = [float(q) for q in (more[2].split(":") if len(more) > 2 else a.cam.split(",") if a.cam else ())]; sc.camera = home
    if view:
        c = bpy.data.objects.get("AM_Look") or bpy.data.objects.new("AM_Look", bpy.data.cameras.new("AM_Look"))
        if not c.users_collection:
            sc.collection.objects.link(c)
        c.data.clip_end = 60000; c.data.lens = view[6] if len(view) > 6 else 28; c.location = view[:3]; c.rotation_euler = (Vector(view[3:6]) - Vector(view[:3])).to_track_quat("-Z", "Y").to_euler(); sc.camera = c
    r.filepath = f"{a.out}/{a.pre}{a.clip[0]}{int(f):04d}{'_view' if view else ''}{'_x%d_y%d' % tuple(crop[:2]) if crop else ''}.{a.ext}"; bpy.ops.render.render(write_still=True)
    print("FRAME", f, "%.0f s, peak %.2f GB" % (time.time() - t, gb("VmHWM")), flush=True)
