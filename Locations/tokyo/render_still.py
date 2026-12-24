"""Tokyo hero still: the red-light stop with the real car, rain and wet road.

    Tools/bl heavy Locations/tokyo/render_still.py -- [--out FILE.png] [--size 2560x1664] [--samples 192] [--threshold 0.02]
             [--time 6.6] [--weather signature_light_rain] [--quality final] [--exposure EV] [--border x0,x1,y0,y1] [--force]
Several outputs from one build: --crops name:x0,x1,y0,y1;name2:... writes FILE_name.png for each.
Resumable: finished pictures are skipped while settings and sources are unchanged; every picture is written to a partial
name first. FILE.json records settings, build seconds, render seconds and peak memory.
"""
import argparse, glob, hashlib, json, math, os, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
sys.path[:0] = [HERE, os.path.join(ROOT, "Effects"), os.path.join(ROOT, "Vehicle")]
import bpy  # noqa: E402

SCRATCH = os.environ.get("P992_SCRATCH", "/tmp/claude-0/s/265871169606/scratchpad")
# 6.0 m behind the tail, eye height 1.42 m, 55 degree lens, level so verticals stay vertical; the rise is lens shift
CAM = dict(location=(0.0, -7.10, 1.42), hfov=55.0, shift_y=.022)

HERO_WEATHER = dict(precip=6.0, wetness=.92, fog=.60, wind=(-1.5, .5),
                    disabled=("exhaust",))   # steady rain, visible against the lamps
HERO_EV = 1.0


def fingerprint():
    h = hashlib.sha256()
    for f in sorted(sum((glob.glob(ROOT + p) for p in ("/Vehicle/*.py", "/Vehicle/*.json", "/Effects/*.py", "/Effects/*.json", "/Locations/tokyo/*.py", "/Locations/tokyo/signature.json")), [])):
        h.update(open(f, "rb").read())
    return h.hexdigest()[:16]


def car_scene(common, quality, given=""):
    """The car, built once per version of Vehicle/ and then reopened from a library file (minutes to seconds)."""
    h = hashlib.sha256(quality.encode())
    for f in sorted(glob.glob(ROOT + "/Vehicle/*.py") + glob.glob(ROOT + "/Vehicle/*.json")):
        h.update(open(f, "rb").read())
    d = os.path.join(SCRATCH, "tokyo", "cache"); os.makedirs(d, exist_ok=True)
    path = f"{d}/car_{quality}_{h.hexdigest()[:12]}.blend"
    if given:
        path = given
    if os.path.exists(path):
        with bpy.data.libraries.load(path) as (src, dst):
            dst.collections = ["P992"]
        bpy.context.scene.collection.children.link(dst.collections[0])
        return bpy.data.objects["P992_Body"], dst.collections[0], {"cached": os.path.basename(path)}
    ctx, _, errors = common.build_car(quality)
    if not errors:
        for old in sorted(glob.glob(f"{d}/car_{quality}_*.blend"), key=os.path.getmtime)[:-1]:
            os.remove(old)
        bpy.data.libraries.write(path + ".tmp", {ctx.collection}, fake_user=True)
        os.replace(path + ".tmp", path)
    return ctx.root, ctx.collection, errors


def projected(cam, objects):
    """Car framing in fractions of the frame, y from the top."""
    from bpy_extras.object_utils import world_to_camera_view
    from mathutils import Vector
    sc = bpy.context.scene
    f = lambda p: world_to_camera_view(sc, cam, Vector(p))
    tail = [f((s * .95, -.55, .6)) for s in (-1, 1)]
    return dict(width=round(tail[1].x - tail[0].x, 3), tyre_y=round(1 - f((.79, -.12, 0)).y, 3), roof_y=round(1 - f((0, .9, 1.322)).y, 3),
                horizon_y=round(1 - f((0, 5000, CAM["location"][2])).y, 3))


def assemble(a, size):
    """Set, car, weather and lamps for one instant of the signature. Returns build seconds, framing and part errors."""
    t0 = time.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    import set as tk, props, lighting, weather_fx, common, car_wet
    sc = bpy.context.scene
    tk.build(a.quality)
    set_objects = [o for o in bpy.data.objects if o.type == "MESH"]
    t1 = time.time()
    body, col, errors = car_scene(common, a.quality, a.car)
    bpy.context.view_layer.update()
    car = [o for o in col.all_objects if o.type == "MESH"]
    t2 = time.time()
    cam = bpy.data.objects.new("TK_HeroCam", bpy.data.cameras.new("TK_HeroCam"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.location, cam.rotation_euler = CAM["location"], (math.pi / 2, 0, 0)
    cam.data.angle, cam.data.shift_y, cam.data.clip_start, cam.data.clip_end = math.radians(CAM["hfov"]), CAM["shift_y"], .05, 3000
    cam.data.dof.use_dof = True
    cam.data.dof.focus_distance, cam.data.dof.aperture_fstop = 6.6, 5.6
    sc.render.resolution_x, sc.render.resolution_y = size

    fx = weather_fx.Weather.from_signature(a.weather, quality=a.quality, **HERO_WEATHER)
    frame = int(round(a.time * fx.state.fps)) + fx.state.track_start
    sc.frame_set(frame)
    lighting.build()
    lighting.brake_glow(body)
    lighting.facade_wash()
    lighting.car_accents(body, car, [o for o in car if "Tyre" in o.name or "Rim" in o.name])
    tk.set_signal(fx.row(frame, "car_signal", "red"))
    tk.anchors["train"].location.x = fx.row(frame, "train_front_x_m", -5.5)
    train = tk.anchors["train"]                  # 19 m/s: the one thing in frame fast enough to blur
    x = train.location.x
    for q in (-1, 1):
        train.location.x = x + q * 19.0 / fx.state.fps
        train.keyframe_insert("location", index=0, frame=frame + q)
    for c in train.animation_data.action.layers[0].strips[0].channelbags[0].fcurves:
        for k in c.keyframe_points:
            k.interpolation = "LINEAR"
    sc.frame_set(frame)
    props.animate(a.time)
    props.soften(a.time, frame)
    sc.frame_set(frame)
    from bpy_extras.object_utils import world_to_camera_view as w2c
    for n in props.ACTORS:
        co = bpy.data.objects[n].data.vertices[0].co; q = w2c(sc, cam, co)
        if q.z > 0 and -.1 < q.x < 1.1:
            print("PED", n, "x", round(q.x * size[0]), "dist", round(q.z, 1), "at", [round(v, 1) for v in co])
    bpy.context.view_layer.update()
    fx.setup(car, set_objects, cam, body=body)
    fx.update(frame)
    lighting.drive(fx.track, frame)
    print("FILM", car_wet.apply(body))

    build = dict(set=round(t1 - t0, 1), car=round(t2 - t1, 1), weather=round(time.time() - t2, 1))
    info = projected(cam, car)
    hwm = round(int(next(l for l in open("/proc/self/status") if l.startswith("VmHWM")).split()[1]) / 2**20, 2)
    build["peak_gb"] = hwm
    print("BUILT", build, "framing", info, "car errors", errors, flush=True)
    return dict(build_s=build, framing=info, car_errors=errors)


def main():
    ap = argparse.ArgumentParser(prog="render_still.py")
    ap.add_argument("--out", default=SCRATCH + "/tokyo/hero.png")
    ap.add_argument("--size", default="2560x1664")
    ap.add_argument("--samples", type=int, default=80)
    ap.add_argument("--threshold", type=float, default=.03)
    ap.add_argument("--time", type=float, default=8.8, help="signature seconds: 5-10 is the rest at the red light")
    ap.add_argument("--weather", default="signature_light_rain")
    ap.add_argument("--quality", default="final")
    ap.add_argument("--exposure", type=float, default=None)
    ap.add_argument("--car", default="", help="reuse this car library even if Vehicle/ has changed (look development)")
    ap.add_argument("--save", default="", help="where to keep the assembled scene (default: the scratch cache)")
    ap.add_argument("--nofork", action="store_true")
    ap.add_argument("--crops", default="")
    ap.add_argument("--full", type=int, default=1, help="0 renders only the crops")
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    size = [int(v) for v in a.size.split("x")]
    root, ext = os.path.splitext(os.path.abspath(a.out))
    os.makedirs(os.path.dirname(root), exist_ok=True)
    jobs = [("", None)] if a.full else []
    jobs += [(c.split(":")[0], [float(v) for v in c.split(":")[1].split(",")]) for c in a.crops.split(";") if c]
    src, todo = os.environ.get("P992_TOKYO_SRC") or fingerprint(), []
    for name, border in jobs:
        want = dict(size=size, samples=a.samples, threshold=a.threshold, time=a.time, weather=a.weather, quality=a.quality,
                    exposure=a.exposure, border=border, source=src)
        png = root + (f"_{name}" if name else "") + ext
        meta = os.path.splitext(png)[0] + ".json"
        if not a.force and os.path.exists(png) and os.path.exists(meta) and all(json.load(open(meta)).get(k) == v for k, v in want.items()):
            print("skip (finished):", png)
            continue
        todo.append((png, meta, border, want))
    if not todo:
        return

    # The assembled scene is kept on disk and reopened: rendering from the file needs under half the memory of the
    # process that built it, and an interrupted render resumes without building again.
    key = hashlib.sha256(json.dumps([src, size, a.time, a.weather, a.quality, a.car]).encode()).hexdigest()[:12]
    scene = a.save or f"{SCRATCH}/tokyo/cache/scene_{key}.blend"
    info = scene + ".json"
    if not (os.path.exists(scene) and os.path.exists(info) and json.load(open(info)).get("key") == key):
        for old in glob.glob(f"{SCRATCH}/tokyo/cache/scene_*"):
            os.remove(old)
        data = assemble(a, size)
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(scene), compress=False)
        json.dump(dict(data, key=key), open(info, "w"))
        if not a.nofork:                                     # hand over to a fresh process, still under the caller's lock
            sys.stdout.flush()
            os.environ["P992_TOKYO_SRC"] = src               # Vehicle/ may change meanwhile; this picture keeps its version
            os.execv(bpy.app.binary_path, [bpy.app.binary_path] + sys.argv[1:])
    data = json.load(open(info))
    bpy.ops.wm.open_mainfile(filepath=os.path.abspath(scene))
    sc = bpy.context.scene
    r, cy = sc.render, sc.cycles
    cy.debug_use_compact_bvh = True
    r.resolution_x, r.resolution_y, r.resolution_percentage = *size, 100
    r.use_persistent_data = False
    cy.samples, cy.adaptive_threshold = a.samples, a.threshold
    sc.view_settings.exposure = HERO_EV if a.exposure is None else a.exposure
    r.image_settings.file_format, r.image_settings.color_depth = "PNG", "16" if size[0] > 1600 else "8"
    for png, meta, border, want in todo:
        r.use_border = r.use_crop_to_border = bool(border)
        if border:
            r.border_min_x, r.border_max_x, r.border_min_y, r.border_max_y = border[0], border[1], 1 - border[3], 1 - border[2]
        tmp = os.path.join(os.path.dirname(png), "." + os.path.basename(png)[:-4] + ".partial.png")
        r.filepath = tmp
        t, cpu = time.time(), time.process_time()
        bpy.ops.render.render(write_still=True)
        os.replace(tmp, png)
        want.update(render_s=round(time.time() - t, 1), cpu_s=round(time.process_time() - cpu, 1), **{k: v for k, v in data.items() if k != "key"},
                    peak_gb=round(int(next(l for l in open("/proc/self/status") if l.startswith("VmHWM")).split()[1]) / 2**20, 2))
        json.dump(want, open(meta, "w"), indent=1)
        print("DONE", png, want["render_s"], "s cpu", want["cpu_s"], "peak", want["peak_gb"], "GB", flush=True)


main()
