"""Set preview. Several crops share one build with --shots name,name (see SHOTS); files get the shot name appended.
 Tools/bl light Locations/tokyo/preview.py -- out.png [--res 768] [--spp 24] [--parts a,b] [--cam rest|x,y,z,tx,ty,tz,fov]
[--wet 0.85] [--train -5.5] [--border x0,x1,y0,y1] [--proxy 1] [--exposure 0]"""
import os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
sys.path[:0] = [HERE, os.path.join(ROOT, "Effects")]
import bpy
from mathutils import Vector

A = sys.argv[sys.argv.index("--") + 1:]
opt = lambda k, d: A[A.index("--" + k) + 1] if "--" + k in A else d
t0 = time.time()
bpy.ops.wm.read_factory_settings(use_empty=True)
import set as tk
parts = opt("parts", "road,buildings,rail,tunnel,props,people,far").split(",")
tk.build("draft", parts)
if "train" in tk.anchors:
    tk.anchors["train"].location.x = float(opt("train", "24"))
sc = bpy.context.scene
import lighting
lighting.build()
if opt("day", "0") == "1":  # flat overcast check light for geometry
    for n in bpy.data.worlds:
        for q in n.node_tree.nodes:
            if q.type == "BACKGROUND":
                for l in list(q.inputs[0].links):
                    n.node_tree.links.remove(l)
                q.inputs[0].default_value = (.75, .82, .95, 1)
                q.inputs[1].default_value = 1.
wet = float(opt("wet", ".85"))
if wet:
    import wet_road, weather_fx
    st = weather_fx.fxs.FXState(wetness=wet, precip=0.)
    wet_road.apply_all(weather_fx.SHELTER)
    wet_road.set_state(st, 1)
if opt("proxy", "1") == "1":  # neutral stand-in volume for scale and reflections only, never shown as the car
    b = tk.kit.B()
    b.box((-.95, -1.06, .16), (.95, 3.5, .86), "TK_Galv", .12)
    b.box((-.68, -.3, .8), (.68, 2.0, 1.29), "TK_Black", .2)
    b.box((-.75, -1.075, .87), (.75, -1.06, .9), "TK_CarBar", 0)
    for x, y in ((-.79, 0), (.79, 0), (-.81, 2.457), (.81, 2.457)):
        b.lathe([(0, -.16), (.36, -.16), (.36, .16), (0, .16)], "TK_Rubber", (x, y, .36), 28, "x")
    b.obj("TK_ProxyCar", sc.collection)
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
sc.collection.objects.link(cam)
sc.camera = cam
cam.data.clip_end = 3000
res = int(opt("res", "768"))
r = sc.render
r.engine = "CYCLES"
r.resolution_x, r.resolution_y = res, int(res * float(opt("aspect", ".65")))
# name: (camera or 'rest', crop x0,x1,y0,y1 or None, resolution scale)
SHOTS = {"rest": ("rest", None, 1), "left": ("rest", (0, .34, .35, .85), 2.6), "right": ("rest", (.66, 1, .3, .85), 2.6), "mid": ("rest", (.33, .67, .42, .92), 2.6),
         "road": ("rest", (.05, .6, 0, .42), 2.0), "bridge": ("0,22,1.5,0,60,2.5,60", None, 1), "mouth": ("0,46,-.2,0,70,-1,60", None, 1), "bore": ("0,62,-1.4,0,90,-3.4,60", None, 1),
         "shopL": ("0,-4.5,1.6,-6,.8,1.7,60", None, 1), "shopR": ("1,2,1.6,9.5,6,1.8,60", None, 1), "back": ("0,3,1.6,0,-30,3,60", None, 1), "start": ("0,-27.2,1.45,0,0,1.45,55", None, 1),
         "sideL": ("0,14,1.7,-30,17,5,60", None, 1), "sideR": ("0,14,1.7,30,17,5,60", None, 1), "people": ("0,-1,1.5,-4.3,4,1.2,32", None, 1), "top": ("1,-30,14,1,30,3,60", None, 1)}


def aim(c):
    if c == "rest":
        cam.location, cam.rotation_euler, cam.data.angle = (0, -7.4, 1.45), (1.5708, 0, 0), .95993
        return
    v = [float(q) for q in c.split(",")]
    cam.location = v[:3]
    cam.rotation_euler = (Vector(v[3:6]) - Vector(v[:3])).to_track_quat("-Z", "Y").to_euler()
    cam.data.angle = v[6] * .0174533


y = sc.cycles
y.samples, y.use_denoising, y.denoiser = int(opt("spp", "24")), True, "OPENIMAGEDENOISE"
y.max_bounces, y.diffuse_bounces, y.glossy_bounces, y.transmission_bounces, y.transparent_max_bounces = 6, 2, 3, 2, 12
y.sample_clamp_indirect, y.caustics_reflective, y.caustics_refractive = 6., False, False
sc.view_settings.view_transform = "AgX"
sc.view_settings.look = "AgX - Medium High Contrast"
sc.view_settings.exposure = float(opt("exposure", "0"))
n = sum(len(o.data.polygons) for o in bpy.data.objects if o.type == "MESH")
print("BUILT %.1fs objects %d meshes %d mesh-polys %d instanced %d" % (time.time() - t0, len(bpy.data.objects), len(bpy.data.meshes), sum(len(m.polygons) for m in bpy.data.meshes), n), flush=True)
shots = opt("shots", "")
for nm in (shots.split(",") if shots else [None]):
    c, bd, k = SHOTS[nm] if nm else (opt("cam", "rest"), [float(q) for q in opt("border", "").split(",")] if opt("border", "") else None, 1)
    aim(c)
    r.resolution_x, r.resolution_y = int(res * k), int(res * k * float(opt("aspect", ".65")))
    r.use_border = r.use_crop_to_border = bool(bd)
    if bd:
        r.border_min_x, r.border_max_x, r.border_min_y, r.border_max_y = bd
    root, ext = os.path.splitext(os.path.abspath(A[0]))
    r.filepath = root + (f"_{nm}" if nm else "") + ext
    bpy.ops.render.render(write_still=True)
import resource
print("DONE %.1fs peak %.2f GB" % (time.time() - t0, resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1048576))
