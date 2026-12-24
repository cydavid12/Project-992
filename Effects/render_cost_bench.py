"""Measuring bench for render_cost.py: builds one scene once, then runs small experiment files against it, one render at a time.

    Tools/bl heavy Effects/render_cost_bench.py -- swiss-alps|tokyo TRACK_DIR WORK_DIR
WORK_DIR/todo/*.py are executed in name order inside Blender and moved to WORK_DIR/done; WORK_DIR/log.jsonl gets one line per render; a file
called `quit` ends the bench. Experiments see `shot(name, frame, size, samples, ...)`, `sc`, `scene`, `RC` (render_cost), `np`, `bpy`.
Renders of two benches never overlap (file lock), so times are for 4 undisturbed cores.
"""
import ctypes, fcntl, gc, glob, importlib, json, os, sys, time, traceback

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
for p in (ROOT + "/Tools", HERE, ROOT + "/Motion", ROOT + "/Vehicle", ROOT + "/World"):
    if p not in sys.path: sys.path.append(p)
import bpy, numpy as np  # noqa: E402,E401

slug, TRACK, WORK = sys.argv[sys.argv.index("--") + 1:][:3]


def status(key):
    return int(next(l for l in open("/proc/self/status") if l.startswith(key)).split()[1]) / 2**20


def build():
    d = f"{ROOT}/Locations/{slug}"; sys.path.insert(0, d)
    if slug != "tokyo":
        import pack_render
        m = pack_render.load_scene(d + "/scene.py")
        if not os.path.exists(TRACK + "/track.json"): m.prepare(TRACK)
        return m.build("loop", TRACK, "final")
    src = open(d + "/render_loop.py").read().rsplit("\nmain()", 1)[0]          # Tokyo has no scene.py yet: its own loop renderer's set-up
    ns = dict(__file__=d + "/render_loop.py", __name__="render_loop"); exec(compile(src, "render_loop.py", "exec"), ns)
    car = ns["car_loader"](); import loop
    L = loop.Lap(TRACK, "final", car=lambda c, q: car["car_scene"](c, q, ""), clip="loop")
    bpy.context.scene.view_settings.exposure = car["HERO_EV"]
    return L


def tag():
    import pack_render
    g.setdefault("tracker", pack_render.Tracker(scene, TRACK + "/loop.npz")).tag()


def shot(name, frame, size=(2560, 1664), samples=16, crop=None, threshold=0., denoise=True, seed=None, jitter=None, **note):
    """Renders one frame (or a crop x0,y0,x1,y1 in pixels from the top left) and saves NAME.npz: every pass, linear, plus NAME.png."""
    out = f"{WORK}/{name}"
    if os.path.exists(out + ".npz"): return
    r, c = sc.render, sc.cycles
    r.engine, r.resolution_x, r.resolution_y, r.resolution_percentage = "CYCLES", *size, 100
    r.use_border = r.use_crop_to_border = crop is not None
    if crop:
        r.border_min_x, r.border_max_x = crop[0] / size[0], crop[2] / size[0]
        r.border_min_y, r.border_max_y = 1 - crop[3] / size[1], 1 - crop[1] / size[1]
    c.device, c.samples, c.use_adaptive_sampling, c.adaptive_threshold = "CPU", samples, threshold > 0, threshold
    c.time_limit, c.use_animated_seed, c.seed = 0, seed is None, seed or 0
    c.use_denoising, c.denoiser, c.denoising_input_passes, c.denoising_prefilter = denoise, "OPENIMAGEDENOISE", "RGB_ALBEDO_NORMAL", "ACCURATE"
    vl.use_pass_position = vl.use_pass_object_index = vl.cycles.denoising_store_passes = True
    marks, last = [], [""]
    def stat(s, *_):
        k = str(s).split("|")[-1].strip()[:46]
        k = k.split(" ")[0] if k.startswith("Sample") else k
        if k != last[0]: last[0] = k; marks.append((round(time.time() - t1, 2), k))
    im = r.image_settings
    with open(os.environ.get("P992_BENCH_LOCK", "/tmp/p992-bench.lock"), "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        t0 = time.time(); scene.frame(frame); tag()
        if jitter: RC.jitter(sc, jitter, frame)
        bpy.context.view_layer.update()
        gc.collect(); ctypes.CDLL("libc.so.6").malloc_trim(0)
        try: open("/proc/self/clear_refs", "w").write("5")
        except OSError: pass
        base, t1 = status("VmRSS"), time.time()
        im.media_type = "MULTI_LAYER_IMAGE"; im.file_format, im.color_depth, im.exr_codec = "OPEN_EXR_MULTILAYER", "32", "ZIPS"
        r.filepath = out + ".exr"; bpy.app.handlers.render_stats.append(stat)
        try: bpy.ops.render.render(write_still=True)
        finally: bpy.app.handlers.render_stats.remove(stat)
        t2 = time.time()
        first = next((t for t, k in marks if k.startswith("Sample")), 0.)
    im.media_type = "IMAGE"; im.file_format, im.color_mode, im.color_depth = "PNG", "RGB", "16"
    bpy.data.images["Render Result"].save_render(out + ".png", scene=sc)
    import OpenImageIO as oiio
    f, d, i = oiio.ImageInput.open(out + ".exr"), {}, 0
    while f.seek_subimage(i, 0):
        sp = f.spec(); a = np.asarray(f.read_image(i, 0, 0, sp.nchannels, "float")).reshape(sp.height, sp.width, -1)
        for q, n in enumerate(sp.channelnames): d.setdefault(n.rsplit(".", 1)[0].split(".")[-1], []).append(a[..., q])
        i += 1
    f.close(); os.remove(out + ".exr")
    import pack_render
    P = np.array(sc.camera.calc_matrix_camera(bpy.context.evaluated_depsgraph_get(), x=size[0], y=size[1]))
    X0, Y0, X1, Y1 = crop or (0, 0, *size); a, b = size[0] / (X1 - X0), size[1] / (Y1 - Y0)      # a crop is stored as a whole picture of its own
    P[0, 2] = P[0, 2] * a - a + 2 * X0 / (X1 - X0) + 1; P[1, 2] = P[1, 2] * b + b - 1 - 2 * Y0 / (Y1 - Y0); P[0, 0] *= a; P[1, 1] *= b
    d = {k.replace(" ", "_"): np.stack(v, -1).astype("f4") for k, v in d.items()}
    t = g.setdefault("tracker", pack_render.Tracker(scene, TRACK + "/loop.npz")); rec = t.record(); rec["proj"] = P
    from pack_interp import encode_depth
    z = pack_render.true_depth(d.pop("Position"), rec["cam"], P, t.travel(frame))
    np.savez(out + ".npz", z=encode_depth(z), k=d.pop("Object_Index")[..., 0].astype("u1"), crop=np.array((X0, Y0, X1, Y1)), size=np.array(size), frame=frame, **rec, **d)
    log = dict(name=name, frame=frame, size=list(size), crop=crop, samples=samples, threshold=threshold, set_s=round(t1 - t0, 2), render_s=round(t2 - t1, 2),
               sync_s=round(first, 2), base_gb=round(base, 2), peak_gb=round(status("VmHWM"), 2), marks=marks[-6:], **note)
    with open(WORK + "/log.jsonl", "a") as l: l.write(json.dumps(log) + "\n")
    print("SHOT", {k: v for k, v in log.items() if k != "marks"}, flush=True)


def main():
    while True:
        for p in sorted(glob.glob(WORK + "/todo/*.py")):
            try:
                import render_cost
                g["RC"] = importlib.reload(render_cost)
            except ImportError: pass
            q = f"{WORK}/done/{os.path.basename(p)}"; os.replace(p, q); print("RUN", os.path.basename(p), flush=True)
            try: exec(compile(open(q).read(), q, "exec"), g)
            except Exception: traceback.print_exc()
            print("END", os.path.basename(p), flush=True)
        if os.path.exists(WORK + "/quit"): return
        time.sleep(1)


if __name__ == "__main__":
    for k in ("todo", "done"): os.makedirs(f"{WORK}/{k}", exist_ok=True)
    t = time.time(); scene = build(); sc, vl = bpy.context.scene, bpy.context.view_layer; g = globals()
    print("BUILT %.0f s, peak %.2f GB, %d objects" % (time.time() - t, status("VmHWM"), len(sc.objects)), flush=True)
    main()
