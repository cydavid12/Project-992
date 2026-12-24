"""Previews, measurements and the hand-off sheet for World/supercars.py.

  Tools/bl heavy World/supercars_sheet.py -- shots <out_dir> <spec> ...   spec = design:view:state[:colour[:finish[:WxH[:samples[:lod]]]]]
        view = front | rear | side | blur (moving) | nose | tailend | top | far | c_x_y_z_tx_ty_tz_lens ; state = day | night | strip (studio strip lights)
        add ":satin", ":carbon" or a damaged corner ":FL" after lod ; beside:<design>:<state>:<colour>:<WxH>:<samples>:chase ; "sheet" = all panels
  Tools/bl light World/supercars_sheet.py -- measure <design>
  python3 World/supercars_sheet.py compose <dir> <out.jpg> <previous sheet.jpg>
"""
import os, sys, time, math
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

DS = ("wedge", "hyper", "gt", "roadster")
SHEET = [  # label, spec; four per row, the first row ("before") is cut from the previous sheet
    ("wedge, orange metallic", "wedge:front:day:orange:clean"), ("hyper, graphite metallic", "hyper:front:day:graphite:clean"),
    ("GT, navy metallic", "gt:front:day:navy:clean"), ("roadster, solid red", "roadster:front:day:red:clean"),
    ("wedge, lime, rain", "wedge:rear:day:lime:wet"), ("hyper, white, night rain, braking", "hyper:rear:night:white:wet"),
    ("GT, burgundy, road dirt", "gt:rear:day:burgundy:dirty"), ("roadster, yellow, night, braking", "roadster:rear:night:yellow:clean"),
    ("wedge, purple", "wedge:side:day:purple:clean"), ("hyper, satin sky", "hyper:side:day:sky:clean:::0:satin"),
    ("GT, silver", "gt:side:day:silver:clean"), ("roadster, green", "roadster:side:day:green:clean"),
    ("chase view beside the Porsche, 100 km/h", "beside:wedge:day:orange"), ("night, moving, 100 km/h", "hyper:blur:night:gold:clean"),
    ("damaged, hazard lamps on", "wedge:front:day:white:clean:::0:FL"), ("damaged tail, hazard lamps on", "gt:rear:day:silver:clean:::0:RR")]


def sheet_specs(res="640x360", samples=40):
    out = []
    for _, sp in SHEET:
        f = sp.split(":")
        if f[0] == "beside":
            out.append(":".join(f + [res, str(samples), "chase"]))
        else:
            f += [""] * (7 - len(f))
            f[5], f[6] = res, str(samples)
            out.append(":".join(f))
    return out


def out_name(spec):
    f = spec.split(":") + [""] * 9
    if f[0] == "beside":
        return "beside_%s_%s_%s.png" % (f[1], f[2], f[6] or "chase")
    return "%s_%s_%s%s.png" % (f[0], f[1], f[2] or "day", "_hit" if any(c in f[8:] for c in ("FL", "FR", "RL", "RR")) else "_far" if f[7] == "1" else "")


def compose(folder, out, before):
    """before: the previous sheet (3 columns of 800x450, rows wedge gt roadster hyper classic)."""
    from PIL import Image, ImageDraw, ImageFont
    old = Image.open(before).convert("RGB")
    cells = []
    for d in DS:
        r = ("wedge", "gt", "roadster", "hyper").index(d)
        cells.append(("BEFORE  " + d, old.crop((0, r * 450 + 34, 800, r * 450 + 450)).resize((640, 333)).crop((0, 0, 640, 333))))
    cells += [(l, Image.open(os.path.join(folder, out_name(s))).convert("RGB")) for l, s in SHEET]
    w, h = cells[-1][1].size
    sh = Image.new("RGB", (4 * w, 5 * h), (20, 20, 20))
    dr = ImageDraw.Draw(sh)
    font = ImageFont.load_default(size=19)
    for i, (label, im) in enumerate(cells):
        x, y = (i % 4) * w, (i // 4) * h
        sh.paste(im, (x, y + (h - im.size[1])))
        dr.text((x + 9, y + 7), label, fill=(0, 0, 0), font=font)
        dr.text((x + 8, y + 6), label, fill=(255, 255, 255), font=font)
    for q in range(92, 40, -3):
        sh.save(out, quality=q, optimize=True)
        if os.path.getsize(out) < 880_000:
            break
    print("sheet", out, sh.size, os.path.getsize(out), "bytes, quality", q)


if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "compose":
    compose(*sys.argv[2:5])
    sys.exit(0)

import bpy
from mathutils import Vector
import supercars


def rss(key="VmRSS"):
    return int(open("/proc/self/status").read().split(key + ":")[1].split()[0]) / 1024.


def stage(night=False, wet=False, res=(800, 450), samples=48):
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device, sc.cycles.samples, sc.cycles.use_denoising = "CPU", samples, True
    sc.cycles.max_bounces, sc.cycles.transparent_max_bounces = 6, 16
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = res[0], res[1], 100
    sc.render.image_settings.file_format = "PNG"
    sc.view_settings.exposure = 1.3 if night else 0.
    w = bpy.data.worlds.new("SC_World")
    sc.world = w
    try:
        w.use_nodes = True
    except Exception:
        pass
    nt = w.node_tree
    nt.nodes.clear()
    bg, out = nt.nodes.new("ShaderNodeBackground"), nt.nodes.new("ShaderNodeOutputWorld")
    nt.links.new(bg.outputs[0], out.inputs[0])
    hdr = os.path.join(ROOT, "cache", "polyhaven", "hdris", "modern_buildings_night.hdr" if night else "alps_field.hdr")
    if os.path.exists(hdr):
        env, mp, tc = nt.nodes.new("ShaderNodeTexEnvironment"), nt.nodes.new("ShaderNodeMapping"), nt.nodes.new("ShaderNodeTexCoord")
        env.image = bpy.data.images.load(hdr, check_existing=True)
        mp.inputs["Rotation"].default_value = (0, 0, math.radians(200 if night else 115))
        nt.links.new(tc.outputs["Generated"], mp.inputs[0])
        nt.links.new(mp.outputs[0], env.inputs[0])
        nt.links.new(env.outputs[0], bg.inputs[0])
        bg.inputs[1].default_value = .035 if night else 1.
    else:
        bg.inputs[0].default_value = (.002, .003, .006, 1) if night else (.5, .6, .8, 1)
    # road
    me = bpy.data.meshes.new("SC_Road")
    me.from_pydata([(-40, -60, 0), (40, -60, 0), (40, 60, 0), (-40, 60, 0)], [], [(0, 1, 2, 3)])
    road = bpy.data.objects.new("SC_Road", me)
    sc.collection.objects.link(road)
    m = bpy.data.materials.new("SC_Asphalt")
    n = supercars._NT(m)
    o = n.obj()
    n1 = n.node("ShaderNodeTexNoise", Vector=o, Scale=60., Detail=6.).outputs[0]
    n2 = n.node("ShaderNodeTexNoise", Vector=o, Scale=900., Detail=2.).outputs[0]
    n3 = n.node("ShaderNodeTexNoise", Vector=o, Scale=.9, Detail=3.).outputs[0]
    x = n.math("ABSOLUTE", n.xyz(o)[0])
    line = n.math("MULTIPLY", n.math("GREATER_THAN", x, 1.85), n.math("LESS_THAN", x, 1.97))
    col = n.mixc(line, n.mixc(n1, (.022, .022, .024), (.05, .05, .052)), (.55, .55, .52))
    rough = n.lerp(n.ramp(n3, .35, .70), .30, .58) if wet else .72
    bump = n.node("ShaderNodeBump", Strength=.6, Distance=.004, Height=n2).outputs[0]
    n.out(n.node("ShaderNodeBsdfPrincipled", Base_Color=col, Roughness=rough, Normal=bump).outputs[0])
    me.materials.append(m)
    if night:
        for p, e in (((-6, 6, 8), 700.), ((7, -9, 8), 700.)):
            ld = bpy.data.lights.new("SC_Street", "POINT")
            ld.energy, ld.color, ld.shadow_soft_size = e, (1., .62, .32), .3
            ob = bpy.data.objects.new("SC_Street", ld)
            sc.collection.objects.link(ob)
            ob.location = p
    cam = bpy.data.objects.new("SC_Cam", bpy.data.cameras.new("SC_Cam"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    return sc, cam


def studio(sc):
    """Dark hall with long strip lights: shows every wave and crease of a surface."""
    bg = sc.world.node_tree.nodes["Background"]
    for l in list(bg.inputs[0].links):
        sc.world.node_tree.links.remove(l)
    bg.inputs[0].default_value, bg.inputs[1].default_value = (.05, .05, .055, 1), 1.
    for x, z, rx in ((-2.6, 2.9, -.6), (-.9, 3.3, -.2), (.9, 3.3, .2), (2.6, 2.9, .6), (-5., 1.6, -1.3), (5., 1.6, 1.3)):
        ld = bpy.data.lights.new("SC_Strip", "AREA")
        ld.shape, ld.size, ld.size_y, ld.energy = "RECTANGLE", .28, 11., 230.
        ob = bpy.data.objects.new("SC_Strip", ld)
        sc.collection.objects.link(ob)
        ob.location, ob.rotation_euler = (x, 1.4, z), (0, rx, 0)


def aim(cam, meta, view):
    if view.startswith("c_"):   # free camera: c_x_y_z_tx_ty_tz_lens
        v = [float(q) for q in view[2:].split("_")]
        cam.location, c = v[:3], Vector(v[3:6])
        cam.rotation_euler = (c - cam.location).to_track_quat("-Z", "Y").to_euler()
        cam.data.lens = v[6]
        return
    c = Vector((0, (meta["nose"] + meta["tail"]) / 2, .50))
    off = dict(front=(-3.7, 5.7, .72), rear=(3.9, -5.5, .92), side=(-7.6, .3, .45), top=(-3.2, 3.2, 5.0), nose=(-1.5, 4.6, .35), tailend=(1.3, -4.6, .45), blur=(4.2, -5.2, .75), far=(22., -34., 3.5))[view]
    cam.location = c + Vector(off)
    cam.rotation_euler = (c - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = dict(side=50, far=150).get(view, 50)


def shot(folder, spec):
    f = spec.split(":") + [""] * 7
    design, view, state = f[0], f[1], f[2] or "day"
    colour, finish = f[3] or None, f[4] or "clean"
    res = tuple(int(v) for v in (f[5] or "800x450").split("x"))
    samples = int(f[6] or 48)
    night = state == "night"
    lod = int(f[7] or 0)
    t = time.time()
    sc, cam = stage(night, "wet" in finish, res, samples)
    if state == "strip":
        studio(sc)
    dmg = next((k for k in f[8:] if k in ("FL", "FR", "RL", "RR")), None)
    root, pose = supercars.build(design, colour, finish, "night" if night else "day", beams=night, lod=lod, damage=dmg,
                                 paint=next((k for k in f[8:] if k in supercars.PAINTS), "gloss"))
    if dmg:
        pose(turn_l=1., turn_r=1.)
    meta = supercars.meshes(design, lod)[1]
    aim(cam, meta, view)
    tb = time.time() - t
    if night:
        pose(brake=1. if view in ("rear", "blur") else 0., turn_l=1., wing=.6 if view == "rear" else 0.)
    elif view == "rear":
        pose(wing=.25, steer=.12)
    else:
        pose(steer=0. if dmg else -.22)
    if view == "blur":
        sc.render.use_motion_blur, sc.render.motion_blur_shutter = True, .5
        hold = bpy.data.objects.new("SC_Rig", None)
        sc.collection.objects.link(hold)
        root.parent = cam.parent = hold
        for fr, y in ((1, 0.), (2, 28. / 30.)):
            hold.location.y = y
            hold.keyframe_insert("location", index=1, frame=fr)
            pose(distance=y, frame=fr)
        sc.frame_set(1)
    sc.render.filepath = os.path.join(folder, out_name(spec))
    t = time.time()
    bpy.ops.render.render(write_still=True)
    print("SHOT %s build %.1fs render %.1fs peak %.0f MB" % (spec, tb, time.time() - t, rss("VmHWM")), flush=True)
    supercars.remove(root)


def beside(folder, spec):
    """beside:<design>:<day|night>:<colour>:<WxH>:<samples>:<view>  chase view of the Porsche with a supercar in the next lane."""
    _, design, state, colour, wh, sm, view = (spec.split(":") + ["chase"])[:7]
    sys.path.insert(0, os.path.join(ROOT, "Vehicle"))
    import common
    night = state == "night"
    sc, cam = stage(night, False, tuple(int(v) for v in wh.split("x")), int(sm))
    t = time.time()
    ctx, _, err = common.build_car("draft")
    print("PORSCHE build %.1fs errors %s" % (time.time() - t, err), flush=True)
    root, pose = supercars.build(design, colour, "clean", "night" if night else "day", beams=night)
    if view == "chase":
        root.location = (3.3, 3.4, 0)
        cam.location, tgt, cam.data.lens = (-.9, -7.2, 1.75), Vector((1.45, 2.2, .62)), 40
    else:
        root.location = (2.6, .2, 0)
        cam.location, tgt, cam.data.lens = (-2.6, 9.6, 1.35), Vector((1.2, 1.4, .55)), 50
    cam.rotation_euler = (tgt - cam.location).to_track_quat("-Z", "Y").to_euler()
    sc.render.use_motion_blur, sc.render.motion_blur_shutter = view == "chase", .5
    if view == "chase":
        for o in [o for o in bpy.data.objects if o.name.startswith("SC_Road")]:   # road runs backwards under both cars
            for fr, y in ((1, 0.), (2, -28. / 30.)):
                o.location.y = y
                o.keyframe_insert("location", index=1, frame=fr)
        for fr, y in ((1, 0.), (2, 28. / 30.)):
            pose(distance=y, frame=fr)
        for n in ("FL", "FR", "RL", "RR"):
            for o in bpy.data.objects:
                if "spin" in o.name.lower() and n in o.name:
                    for fr, y in ((1, 0.), (2, 28. / 30.)):
                        o.rotation_euler.x = -y / .36
                        o.keyframe_insert("rotation_euler", index=0, frame=fr)
        sc.frame_set(1)
    sc.render.filepath = os.path.join(folder, "beside_%s_%s_%s.png" % (design, state, view))
    t = time.time()
    bpy.ops.render.render(write_still=True)
    print("SHOT %s render %.1fs peak %.0f MB" % (spec, time.time() - t, rss("VmHWM")), flush=True)


def measure(design):
    import supercars_designs as D
    t = time.time()
    import supercars_modern as M
    parts, meta = (M.MODERN.get(design) or D.DESIGNS[design])(0)
    t1 = time.time() - t
    del parts
    D.build(design, 0), D.build(design, 1)  # fill the disk cache so generation stays outside the measured window
    sc, cam = stage(False, False, (640, 360), 8)
    aim(cam, meta, "rear")
    sc.render.filepath = os.path.join(ROOT, "cache", "supercars", "_measure.png")
    print("MARK empty stage", flush=True)
    bpy.ops.render.render(write_still=False)
    h0, r0, t = rss("VmHWM"), rss(), time.time()
    root, pose = supercars.build(design)
    t2, r1 = time.time() - t, rss()
    print("MARK one car", flush=True)
    bpy.ops.render.render(write_still=False)
    h1 = rss("VmHWM")
    for i in range(1, 4):
        a, _ = supercars.build(design, seed=i)
        a.location.x = 3. * i
    print("MARK four cars", flush=True)
    bpy.ops.render.render(write_still=False)
    h2 = rss("VmHWM")
    t = time.time()
    far, _ = supercars.build(design, lod=1)
    print("MEASURE %s: generate %.1f s, load into Blender %.1f s (distant version %.1f s); triangles close %d, distant %d; "
          "after build +%.0f MB resident; render peak +%.0f MB for the first car, +%.0f MB for three more instances"
          % (design, t1, t2, time.time() - t, sum(meta["tris"].values()), sum(supercars.meshes(design, 1)[1]["tris"].values()),
             r1 - r0, h1 - h0, h2 - h1), flush=True)


if __name__ == "__main__":
    a = sys.argv[sys.argv.index("--") + 1:]
    if a[0] == "measure":
        measure(a[1])
    else:
        os.makedirs(a[1], exist_ok=True)
        for s in (sheet_specs() if a[2] == "sheet" else a[2:]):
            f = s.split(":")
            if a[2] == "sheet" and os.path.exists(os.path.join(a[1], out_name(s))):
                continue
            (beside if s.startswith("beside:") else shot)(a[1], s)
