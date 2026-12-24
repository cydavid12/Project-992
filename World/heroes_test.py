"""Check an event at its true viewing distance: pose crops at final pixel scale (2560 px frame, 35 mm lens).
  Tools/bl light World/heroes_test.py -- NAME [--seed 1] [--n 6] [--spp 24] [--out DIR] [--t a,b,c]
  python3 World/heroes_test.py sheet DIR OUT.jpg [NAME ...]      (contact sheet of the crops, system Python + Pillow)
Test scenery here (towers, sea, ridge, haze) is a stand-in for the location scene, not part of the library."""
import sys, os, json, math, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)


def sheet(d, out, names):
    from PIL import Image, ImageDraw
    wrap = int(os.environ.get("SHEET_WRAP", "99"))
    metas = sorted(f for f in os.listdir(d) if f.endswith(".json"))
    if names:
        metas = [n + ".json" for n in names if n + ".json" in metas]
    rows = []
    for f in metas:
        m = json.load(open(os.path.join(d, f)))
        for c0 in range(0, len(m["crops"]), wrap):
            cs = m["crops"][c0:c0 + wrap]
            ims = [Image.open(os.path.join(d, c["file"])).convert("RGB") for c in cs]
            row = Image.new("RGB", (sum(i.width for i in ims) + 2 * (len(ims) - 1), max(i.height for i in ims) + 16), (18, 18, 18))
            x = 0
            dr = ImageDraw.Draw(row)
            for i, c in zip(ims, cs):
                row.paste(i, (x, 16))
                dr.text((x + 3, 2), f"{m['name']}  t={c['t']:.1f}s  {c['dist']:.0f} m", fill=(230, 230, 230))
                x += i.width + 2
            rows.append(row)
    W = max(r.width for r in rows)
    S = Image.new("RGB", (W, sum(r.height for r in rows)), (18, 18, 18))
    y = 0
    for r in rows:
        S.paste(r, (0, y)); y += r.height
    mw = int(os.environ.get("SHEET_W", "0"))
    if mw and S.width > mw:
        S = S.resize((mw, int(S.height * mw / S.width)), Image.LANCZOS)
    q = 88
    while True:
        S.save(out, quality=q, optimize=True)
        if os.path.getsize(out) < int(os.environ.get("SHEET_MAX", "880000")) or q < 40:
            break
        q -= 6
    print(out, S.size, os.path.getsize(out), "bytes q", q)


if len(sys.argv) > 1 and sys.argv[1] == "sheet":
    sheet(sys.argv[2], sys.argv[3], sys.argv[4:])
    sys.exit(0)

import bpy, resource
import numpy as np
from mathutils import Vector
import heroes
from heroes_core import EVENTS, rz, h01, hr

argv = sys.argv[sys.argv.index("--") + 1:]
name = argv[0]
opt = dict(zip(argv[1::2], argv[2::2]))
seed = int(opt.get("--seed", 1))
spp = int(opt.get("--spp", 24))
out = opt.get("--out", "/tmp/claude-0/s/407859904316/scratchpad/hx")
os.makedirs(out, exist_ok=True)
T = dict(EVENTS[name]["test"])
if "--heading" in opt: T["heading"] = math.radians(float(opt["--heading"]))
if "--pos" in opt: T["pos"] = tuple(float(x) for x in opt["--pos"].split(","))
if "--crop" in opt: T["crop"] = tuple(int(x) for x in opt["--crop"].split(","))
if "--bd" in opt: T["backdrop"] = opt["--bd"]
tag = opt.get("--tag", "")
t_start = time.time()

for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
sc = bpy.context.scene
sc.render.engine = "CYCLES"
sc.cycles.samples = spp
sc.cycles.use_denoising = True
sc.cycles.max_bounces = 5
sc.cycles.transparent_max_bounces = 64
sc.render.use_motion_blur = True
sc.render.motion_blur_shutter = 0.5
sc.render.fps = 30
sc.frame_start, sc.frame_end = 1, 900
sc.view_settings.exposure = float(opt.get("--ev", T.get("ev", -3.9)))
sc.render.image_settings.file_format = "PNG"

# sky
w = bpy.data.worlds.new("hxw"); sc.world = w; w.use_nodes = True
nt = w.node_tree
sky = nt.nodes.new("ShaderNodeTexSky"); sky.sky_type = "MULTIPLE_SCATTERING"
el, az = T.get("sun", (35, 150))
sky.sun_elevation = math.radians(el); sky.sun_rotation = math.radians(az)
for k, v in dict(aerosol_density=T.get("aerosol", 2.0), sun_intensity=T.get("sun_int", 1.0)).items():
    setattr(sky, k, v)
nt.links.new(sky.outputs[0], nt.nodes["Background"].inputs[0])
nt.nodes["Background"].inputs[1].default_value = T.get("sky_gain", 1.0)


def mat(nm, col, rough=.8, **kw):
    m = bpy.data.materials.new(nm); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*col, 1); b.inputs["Roughness"].default_value = rough
    for k, v in kw.items():
        b.inputs[k].default_value = v
    return m


def box(nm, c, size, m, parent=None):
    bpy.ops.mesh.primitive_cube_add(size=1, location=c)
    o = bpy.context.object; o.name = nm; o.scale = size; o.data.materials.append(m)
    if parent:
        o.parent = parent
    return o


pos = np.array(T.get("pos", (0, 100, 20)), float)
hd = T.get("heading", 0.0)
params = dict(T.get("params", {}))
bd = T.get("backdrop", "sky")
anc = bpy.data.objects.new("anc", None); sc.collection.objects.link(anc); anc.location = pos; anc.rotation_euler = (0, 0, hd)
if bd != "sea":
    bpy.ops.mesh.primitive_plane_add(size=8000); bpy.context.object.data.materials.append(mat("gnd", T.get("ground", (.08, .08, .085)), .9))
if bd == "sea":
    bpy.ops.mesh.primitive_plane_add(size=12000)
    m = mat("sea", (.01, .025, .035), .06)
    n = m.node_tree; nz = n.nodes.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = .9; nz.inputs["Detail"].default_value = 6
    tc = n.nodes.new("ShaderNodeTexCoord"); mp = n.nodes.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (1, .35, 1)
    n.links.new(tc.outputs["Object"], mp.inputs[0]); n.links.new(mp.outputs[0], nz.inputs["Vector"])
    bp = n.nodes.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = .35; bp.inputs["Distance"].default_value = .25
    n.links.new(nz.outputs[0], bp.inputs["Height"]); n.links.new(bp.outputs[0], n.nodes["Principled BSDF"].inputs["Normal"])
    bpy.context.object.data.materials.append(m)
if bd in ("city", "ledge", "skyline"):
    m = mat("twr", (.3, .29, .27), .6)
    n = m.node_tree; br = n.nodes.new("ShaderNodeTexBrick")
    br.inputs["Color1"].default_value = (.02, .025, .03, 1); br.inputs["Color2"].default_value = (.05, .06, .07, 1); br.inputs["Mortar"].default_value = (.33, .31, .28, 1)
    br.inputs["Scale"].default_value = 1.0; br.inputs["Mortar Size"].default_value = .22; br.inputs["Brick Width"].default_value = 1.6; br.inputs["Row Height"].default_value = 3.4
    br.offset = 0
    tc = n.nodes.new("ShaderNodeTexCoord"); mp = n.nodes.new("ShaderNodeMapping"); mp.inputs["Rotation"].default_value = (math.pi / 2, 0, 0)
    mp2 = n.nodes.new("ShaderNodeMapping"); mp2.inputs["Rotation"].default_value = (math.pi / 2, 0, math.pi / 2)
    n.links.new(tc.outputs["Generated"], mp.inputs[0])
    n.links.new(tc.outputs["Object"], br.inputs["Vector"])
    n.links.new(br.outputs["Color"], n.nodes["Principled BSDF"].inputs["Base Color"])
    n.links.new(br.outputs["Fac"], n.nodes["Principled BSDF"].inputs["Roughness"])
if bd == "city":
    W = params.get("width", 30.0); L = params.get("length", 150.0)
    for i, y in enumerate(np.arange(-L / 2 - 40, L / 2 + 41, 36.0)):
        camx = (np.array(T.get("cam", (0, 0, 1.6))) - pos) @ rz(hd)
        for sgn in (1, -1):
            if abs(camx[0]) > W / 2 and sgn == np.sign(camx[0]):
                continue
            top = hr(7, i * 2 + (sgn > 0), 2, 30); dep = 26
            zc = (top - pos[2]) / 2
            o = box("twr", (sgn * (W / 2 + dep / 2), y, zc), (dep, 30, top + pos[2]), m, anc)
            o.rotation_euler = (0, 0, 0)
if bd == "ledge":
    box("bld", (0, -15.2, -pos[2] / 2 - .55), (40, 30, pos[2] - 1.1), m, anc)
    box("par", (0, .0, -1.0), (40, .4, 2.0), mat("par", (.28, .27, .25), .8), anc)
if bd == "skyline":
    for i in range(46):
        x = -700 + i * 31 + hr(3, i, -6, 6); hh = hr(4, i, 40, 190) * (1.3 if i % 7 == 0 else 1)
        box("sk", (x, T.get("skyline_y", 900) + hr(5, i, -60, 60), hh / 2), (hr(6, i, 22, 30), 30, hh), m)
if bd == "ridge":
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=120, y_subdivisions=60, size=1)
    o = bpy.context.object; o.scale = (2400, 900, 1); o.rotation_euler = (math.radians(58), 0, 0); o.location = (0, 620, 260)
    tex = bpy.data.textures.new("rn", "CLOUDS"); tex.noise_scale = .22; tex.noise_depth = 5
    dm = o.modifiers.new("d", "DISPLACE"); dm.texture = tex; dm.strength = 70 / 1.0; dm.texture_coords = "LOCAL"
    o.data.materials.append(mat("rock", T.get("ridge_col", (.07, .075, .07)), .9))
    for p in o.data.polygons:
        p.use_smooth = True
hz = T.get("haze", 0.0)
if hz:
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 500)); o = bpy.context.object; o.scale = (16000, 16000, 1100); o.name = "haze"
    m = bpy.data.materials.new("haze"); m.use_nodes = True; n = m.node_tree
    n.nodes.remove(n.nodes["Principled BSDF"])
    v = n.nodes.new("ShaderNodeVolumeScatter"); v.inputs["Density"].default_value = hz; v.inputs["Anisotropy"].default_value = .5
    v.inputs["Color"].default_value = T.get("haze_col", (.82, .87, .95, 1))
    n.links.new(v.outputs[0], n.nodes["Material Output"].inputs["Volume"])
    o.data.materials.append(m); o.visible_shadow = False
if T.get("moon"):
    d = np.array(T["moon"], float)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=d[3], location=d[:3])
    m = bpy.data.materials.new("moon"); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]; b.inputs["Emission Color"].default_value = (1, .95, .85, 1); b.inputs["Emission Strength"].default_value = T.get("moon_e", 40)
    bpy.context.object.data.materials.append(m)

coll = bpy.data.collections.new("event"); sc.collection.children.link(coll)
t_b = time.time()
if "--none" in opt:
    EVENTS[name]["build"] = lambda plan, ctx: None
res = heroes.add_event(name, coll, anchor=dict(pos=tuple(pos), heading=hd), t0=1.0, fps=30, frame_start=1, seed=seed, **params)
t_build = time.time() - t_b
dur = res["duration"]
print(f"EVENT {name} duration {dur:.2f}s objects {len(res['objects'])} build {t_build:.1f}s cues {[(round(c['t'],1), c['id']) for c in res['cues']][:8]}")
for k in ("wall_clearance", "z_range"):
    if k in res["plan"]:
        print(k, res["plan"][k])

cam_d = bpy.data.cameras.new("cam"); cam = bpy.data.objects.new("cam", cam_d); sc.collection.objects.link(cam); sc.camera = cam
cam.location = T.get("cam", (0, 0, 1.6))
cw, ch = T.get("crop", (520, 400))
cam_d.lens = 35; cam_d.sensor_fit = "HORIZONTAL"; cam_d.sensor_width = 36 * cw / 2560; cam_d.clip_end = 30000
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = cw, ch, 100
n = int(opt.get("--n", T.get("n", 6)))
times = [float(x) for x in opt["--t"].split(",")] if "--t" in opt else list(T.get("times", np.linspace(.06, .94, n) * dur))
crops = []
aim_fixed = T.get("aim")
for i, te in enumerate(times):
    k = int(np.clip(round(te * 30), 0, len(res["path"]) - 1))
    subj = np.array(aim_fixed, float) if aim_fixed else res["path"][k] + np.array(T.get("aim_off", (0, 0, 0)), float)
    d = Vector(subj - np.array(cam.location))
    cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    f = 1 + (1.0 + te) * 30
    sc.frame_set(int(f), subframe=f - int(f))
    fn = f"{name}{tag}_{i:02d}.png"
    sc.render.filepath = os.path.join(out, fn)
    t1 = time.time()
    bpy.ops.render.render(write_still=True)
    crops.append(dict(file=fn, t=float(te), dist=float(d.length), sec=time.time() - t1))
rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
meta = dict(name=name + tag, seed=seed, duration=dur, crops=crops, peak_mb=rss, build_s=t_build, spp=spp, total_s=time.time() - t_start)
json.dump(meta, open(os.path.join(out, f"{name}{tag}.json"), "w"))
print(f"DONE {name} peak {rss:.0f} MB build {t_build:.1f}s render {np.mean([c['sec'] for c in crops]):.1f}s/crop total {time.time()-t_start:.0f}s")
