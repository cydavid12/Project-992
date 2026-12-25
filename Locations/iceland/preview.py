"""Small test renders:  Tools/bl light|heavy Locations/iceland/preview.py -- TRACK_DIR OUT clip frames size samples quality [parts]"""
import os
import resource
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
import scene  # noqa: E402

a = sys.argv[sys.argv.index("--") + 1:]
track, out, clip, frames, size, samples, quality = a[:7]; parts = a[7].split("+") if len(a) > 7 and a[7][0] != "-" else "all"
scene._paths()
import stage  # noqa: E402
os.makedirs(out, exist_ok=True)
if not os.path.exists(os.path.join(track, "track.json")):
    scene.prepare(track)
t = time.time(); s = stage.Scene(clip, track, quality, parts, [e for e in os.environ.get("P992_EVENTS", "").split(",") if e]); print("BUILD %.0f s" % (time.time() - t), s.mark.log, getattr(s, "link_problems", ""), flush=True)
sc = bpy.context.scene; print("OBJECTS", len(sc.objects), "RSS", [l.split()[1] for l in open("/proc/self/status") if l[:5] in ("VmRSS", "VmHWM")], flush=True)
if os.environ.get("P992_MEM"):
    done = {}; tot = {}
    for o in sc.objects:
        if o.type == "MESH":
            k = o.name[:16]; me = o.data; tot.setdefault(k, [0, 0]); tot[k][1] += 1
            if me.name not in done:
                done[me.name] = 1; tot[k][0] += len(me.loops)
    print("MEM loops", sorted(((v[0] // 1000, v[1], k) for k, v in tot.items()), reverse=True)[:16]); print("MEM img", sum(i.size[0] * i.size[1] * i.channels * (2 if i.is_float else 1) for i in bpy.data.images if i.users) // 10**6, sorted(((i.size[0] * i.size[1] * i.channels // 10**6, i.name[:24], i.users) for i in bpy.data.images), reverse=True)[:22])
r = sc.render; r.engine = "CYCLES"; w, h = map(int, size.split("x")); r.resolution_x, r.resolution_y, r.resolution_percentage = w, h, 100
sc.cycles.samples = int(samples); sc.cycles.use_adaptive_sampling = True; sc.cycles.adaptive_threshold = .02; sc.cycles.use_denoising = True; sc.cycles.denoiser = "OPENIMAGEDENOISE"
r.use_persistent_data = True; r.image_settings.file_format = "PNG"
if os.environ.get("P992_DEBUG"):
    from bpy_extras.object_utils import world_to_camera_view as W
    s.frame(1080); print("HOOD", getattr(s, "hood", None), [n for n in s.road_obs][:30])
    for v in list(s.flock.me.vertices)[::27]:
        print("GULL", [round(q, 2) for q in s.flock.ob.matrix_world @ v.co], [round(q, 2) for q in W(sc, s.cam, s.flock.ob.matrix_world @ v.co)])
def crop(q):                                              # x, y, w, h of the 2560x1664 picture: render only that part
    x, y, w_, h_ = map(float, q.split(",")); r.use_border = r.use_crop_to_border = True; r.border_min_x, r.border_max_x, r.border_min_y, r.border_max_y = x / 2560, (x + w_) / 2560, 1 - (y + h_) / 1664, 1 - y / 1664


rects = [q for q in os.environ.get("P992_RECT", "").split(";") if q]          # one for all frames, or one per frame
for i, f in enumerate(map(int, frames.split(","))):
    if rects:
        crop(rects[min(i, len(rects) - 1)])
    t = time.time(); s.frame(f); r.filepath = os.path.join(out, f"{clip}_{f:04d}{chr(97 + i) if len(rects) > 1 else str()}.png"); bpy.ops.render.render(write_still=True)
    print("FRAME %d %.0f s, peak %.2f GB" % (f, time.time() - t, resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2**20), flush=True)
