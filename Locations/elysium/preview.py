"""Stills for looking at: Tools/bl heavy Locations/elysium/preview.py -- OUTDIR f[,f..] [--w 640] [--spp 24] [--clip loop] [--q draft] [--skip a,b]"""
import argparse, os, resource, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import bpy
a = argparse.ArgumentParser(); a.add_argument("out"); a.add_argument("frames"); a.add_argument("--w", type=int, default=640); a.add_argument("--spp", type=int, default=24)
a.add_argument("--clip", default="loop"); a.add_argument("--q", default="draft"); a.add_argument("--skip", default=""); a.add_argument("--track", default="/tmp/ely_tr"); a.add_argument("--cam", default=""); a.add_argument("--jpg", type=int, default=0)
a = a.parse_args(sys.argv[sys.argv.index("--") + 1:]); os.makedirs(a.out, exist_ok=True); t = time.time()
import scene
scene._paths(); import common, world, terrain, plants, road_build, cave, sky_blender


def timed(mod, name):
    fn = getattr(mod, name)
    def g(*k, **w):
        t0 = time.time(); r_ = fn(*k, **w); print("  %-12s %.0f s" % (name, time.time() - t0)); return r_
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


common.build_car = cached; timed(common, "build_car")
s = scene.Scene(a.clip, a.track, a.q, tuple(a.skip.split(","))); sc = s.sc; r = sc.render
print("BUILD %.0f s" % (time.time() - t), "tris", sum(len(m.polygons) for m in bpy.data.meshes) // 1000, "k faces")
r.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = a.spp; sc.cycles.use_adaptive_sampling = True; sc.cycles.adaptive_threshold = .02; sc.cycles.use_denoising = True; sc.cycles.denoiser = "OPENIMAGEDENOISE"
r.resolution_x, r.resolution_y, r.resolution_percentage = a.w, round(a.w * .65 / 2) * 2, 100; r.use_persistent_data = True
if a.jpg:
    r.image_settings.file_format = "JPEG"; r.image_settings.quality = a.jpg
for f in a.frames.split(","):
    f = int(f); s.frame(f)
    if a.cam:                                    # x,y,z,tx,ty,tz,lens: look from anywhere
        from mathutils import Vector
        v = [float(q) for q in a.cam.split(",")]; c = bpy.data.cameras.new("V"); o = bpy.data.objects.new("V", c); sc.collection.objects.link(o); o.location = v[:3]
        o.rotation_euler = (Vector(v[3:6]) - Vector(v[:3])).to_track_quat("-Z", "Y").to_euler(); c.lens = v[6]; c.clip_end = 40000; sc.camera = o
    t = time.time(); r.filepath = os.path.join(a.out, "%s_%04d" % (a.clip, f)); bpy.ops.render.render(write_still=True)
    print("FRAME %d %.0f s, peak %.2f GB" % (f, time.time() - t, resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6))
