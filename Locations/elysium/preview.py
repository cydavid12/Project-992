"""Stills for looking at: Tools/bl heavy Locations/elysium/preview.py -- OUTDIR f[,f..] [--w 640] [--spp 24] [--clip loop] [--q draft] [--skip a,b]"""
import argparse, os, resource, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import bpy
a = argparse.ArgumentParser(); a.add_argument("out"); a.add_argument("frames"); a.add_argument("--w", type=int, default=640); a.add_argument("--spp", type=int, default=24)
a.add_argument("--clip", default="loop"); a.add_argument("--q", default="draft"); a.add_argument("--skip", default=""); a.add_argument("--track", default="/tmp/ely_tr"); a.add_argument("--cam", default=""); a.add_argument("--mem", action="store_true"); a.add_argument("--events", default=""); a.add_argument("--jpg", type=int, default=0)
a = a.parse_args(sys.argv[sys.argv.index("--") + 1:]); os.makedirs(a.out, exist_ok=True); t = time.time()
import scene, functools; print = functools.partial(print, flush=True)
scene._paths(); import common, world, terrain, plants, road_build, cave, sky_blender


def timed(mod, name):
    fn = getattr(mod, name)
    def g(*k, **w):
        t0 = time.time(); r_ = fn(*k, **w); print("  %-12s %.0f s, now %.1f GB, peak %.1f GB" % (name, time.time() - t0, int(open("/proc/self/statm").read().split()[1]) * 4096 / 1e9, resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6)); return r_
    setattr(mod, name, g)


for m_, n_ in ((world, "masses"), (world, "far_peaks"), (world, "cloud_sea"), (plants, "build"), (road_build, "build_road"), (cave, "gallery"), (sky_blender, "ready"), (terrain.Terrain, "build"), (world.Land, "terrain")):
    timed(m_, n_)
CAR = "/tmp/p992_car_%s.blend" % a.q                   # finished car kept between previews; delete the file after a change of the car
real = common.build_car


def cached(quality="draft", *k, **w):
    if not os.path.exists(CAR):
        out = real(quality, *k, **w)
        bpy.data.libraries.write(CAR, set(out[0].collection.objects) | {out[0].collection}, fake_user=True); return out
    with bpy.data.libraries.load(CAR) as (src, dst):
        dst.collections = ["P992"]
    bpy.context.scene.collection.children.link(dst.collections[0]); return None, None, {}


import pickle, vegetation_plants; plants.full_cedars()                       # plant meshes kept the same way
_make = vegetation_plants.make


def make(*k):
    q = "/tmp/p992_veg_%s.pkl" % "_".join(map(str, k))
    if not os.path.exists(q):
        t0 = time.time(); m_ = _make(*k); m_.arrays = m_.arrays(); pickle.dump(m_, open(q + ".part", "wb")); os.replace(q + ".part", q); print("  plant", *k, "%.0f s" % (time.time() - t0))
    m_ = pickle.load(open(q, "rb")); d_ = m_.arrays; m_.arrays = lambda: d_; return m_


vegetation_plants.make = make
common.build_car = cached; timed(common, "build_car")
s = scene.Scene(a.clip, a.track, a.q, tuple(a.skip.split(",")), events=tuple(e for e in a.events.split(",") if e))
sc = s.sc; r = sc.render
if a.events:
    import ely_events; ely_events.rects(s)
print("BUILD %.0f s" % (time.time() - t), "tris", sum(len(m.polygons) for m in bpy.data.meshes) // 1000, "k faces")
r.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = a.spp; sc.cycles.use_adaptive_sampling = True; sc.cycles.adaptive_threshold = .02; sc.cycles.use_denoising = True; sc.cycles.denoiser = "OPENIMAGEDENOISE"
r.resolution_x, r.resolution_y, r.resolution_percentage = a.w, round(a.w * .65 / 2) * 2, 100; r.use_persistent_data = a.q == "draft"
if a.jpg:
    r.image_settings.file_format = "JPEG"; r.image_settings.quality = a.jpg
top = sorted(bpy.data.meshes, key=lambda m: -len(m.polygons))[:14]; print("IMG_TOTAL", len(bpy.data.images), sum(i.size[0] * i.size[1] * i.channels * (4 if i.is_float else 1) for i in bpy.data.images) // 10 ** 6, "MB"); print("BIG", [(m.name, len(m.polygons) // 1000) for m in top]); print("IMAGES", sorted([(i.size[0] * i.size[1] * i.channels * (4 if i.is_float else 1) // 10 ** 6, i.name) for i in bpy.data.images])[-10:])
if a.mem:                                                # show one group after the other and note what each adds
    def rss(): return int(open("/proc/self/statm").read().split()[1]) * 4096 / 1e9
    r.resolution_x, r.resolution_y = 96, 62; sc.cycles.samples = 1; obs = [o for o in bpy.data.objects if not o.hide_render and o.type in ("MESH", "CURVE")]
    key = lambda o: "car" if o.name.startswith("P992") else o.name[:9] if o.name.startswith("VEG") else "_".join(o.name.split("_")[:2])[:12] if not o.name.startswith("ELY_Rock_") else "scans"; gs = {}
    [gs.setdefault(key(o), []).append(o) for o in obs]; [setattr(o, "hide_render", True) for o in obs]; s.sc.frame_set(1001); bpy.ops.render.render(); last = rss(); print("MEM none %.2f" % last)
    for k, v in sorted(gs.items()):
        [setattr(o, "hide_render", False) for o in v]; bpy.ops.render.render(); n = rss()
        if abs(n - last) > .08: print("MEM %-14s %+.2f = %.2f (%d objects)" % (k, n - last, n, len(v)))
        last = n
    a.frames = "-"
for f in a.frames.split(",") if a.frames != "-" else []:
    f = int(f); s.frame(f)
    if a.cam:                                    # x,y,z,tx,ty,tz,lens: look from anywhere
        from mathutils import Vector
        v = [float(q) for q in a.cam.split(",")]; c = bpy.data.cameras.new("V"); o = bpy.data.objects.new("V", c); sc.collection.objects.link(o); o.location = v[:3]
        o.rotation_euler = (Vector(v[3:6]) - Vector(v[:3])).to_track_quat("-Z", "Y").to_euler(); c.lens = v[6]; c.clip_end = 40000; sc.camera = o
    t = time.time(); r.filepath = os.path.join(a.out, "%s_%04d" % (a.clip, f)); bpy.ops.render.render(write_still=True)
    print("FRAME %d %.0f s, peak %.2f GB" % (f, time.time() - t, resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6))
