"""Renders frames of one clip inside Blender. Started by pack_run.py, one process per clip.

blender -b --factory-startup -P pack_render.py -- JOB.json
Each frame is two files, written under temporary names and renamed: fNNNN.npz (depth, object index, transforms), then fNNNN.png
(16 bit, display-referred). The PNG comes last, so a PNG with its real name is a finished frame.
Exit codes: 0 all frames there, 75 stopped on purpose (memory limit), anything else a failure.
"""
import importlib.util, json, os, resource, sys, threading, time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
for p in (HERE, ROOT + "/Motion", ROOT + "/Vehicle", ROOT + "/World", ROOT + "/Effects"):
    if p not in sys.path:
        sys.path.append(p)
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from pack_common import fsync_path  # noqa: E402
from pack_interp import encode_depth  # noqa: E402

WHEELS = ("FL", "FR", "RL", "RR")


def peak_gb():
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (2**30 if sys.platform == "darwin" else 2**20)


def rss_gb():
    """Memory in use now. macOS has no /proc, so ps is asked."""
    try:
        with open("/proc/self/statm") as f:
            return int(f.read().split()[1]) * os.sysconf("SC_PAGE_SIZE") / 2**30
    except OSError:
        import subprocess
        r = subprocess.run(["/bin/ps", "-o", "rss=", "-p", str(os.getpid())], capture_output=True, text=True)
        return int(r.stdout or 0) / 2**20


def follow_parent(pid):
    """If the runner is killed outright nobody would stop this process, so it stops itself."""
    def watch():
        while True:
            time.sleep(2)
            try:
                os.kill(pid, 0)
            except ProcessLookupError:
                os._exit(76)
    threading.Thread(target=watch, daemon=True).start()


def load_scene(path):
    sys.path.insert(0, os.path.dirname(path))
    spec = importlib.util.spec_from_file_location("p992_scene", path)
    m = importlib.util.module_from_spec(spec)
    sys.modules["p992_scene"] = m
    spec.loader.exec_module(m)
    return m


def configure(job):
    """Everything SCENE_API.md gives to the pipeline."""
    sc = bpy.context.scene
    r, c, vl = sc.render, sc.cycles, bpy.context.view_layer
    r.engine = "CYCLES"
    r.resolution_x, r.resolution_y, r.resolution_percentage = job["width"], job["height"], 100
    r.pixel_aspect_x = r.pixel_aspect_y = 1
    r.use_border = r.use_persistent_data = r.film_transparent = False
    r.use_file_extension, r.use_sequencer = False, False
    device = "CPU"
    if job["device"] == "METAL":
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "METAL"
        prefs.get_devices()
        on = [d for d in prefs.devices if d.type == "METAL"]
        for d in prefs.devices:
            d.use = d.type == "METAL"
        if not on:
            raise SystemExit("Blender finds no Metal GPU")
        c.device, device = "GPU", on[0].name
    else:
        c.device = "CPU"
    c.samples, c.use_adaptive_sampling, c.adaptive_threshold = job["samples"], True, job["threshold"]
    c.time_limit, c.seed, c.use_animated_seed = 0, 0, True
    c.use_denoising, c.denoiser = True, "OPENIMAGEDENOISE"
    c.denoising_input_passes, c.denoising_prefilter, c.denoising_use_gpu = "RGB_ALBEDO_NORMAL", "ACCURATE", device != "CPU"
    c.use_auto_tile, c.tile_size = True, 2048
    vl.use_pass_z = vl.use_pass_object_index = True
    return device


class Tracker:
    """Gives each rigid mover an index and reports where it is. Index 0 is the ground and everything fixed to it."""

    def __init__(self, scene):
        self.scene, self.index, self.tagged = scene, {}, set()

    def roots(self):
        ob, out = bpy.data.objects, []
        for n in ["P992_Body"] + [k + w for w in WHEELS for k in ("P992_Hub_", "P992_Spin_")]:
            if n in ob:
                out.append(ob[n])
        return out + list(self.scene.movers() if hasattr(self.scene, "movers") else [])

    def tag(self):
        """Outer roots first: a wheel inside the body ends up with its own index. Must run before the render."""
        for o in self.roots():
            if o.name not in self.index:
                self.index[o.name] = len(self.index) + 1
                if len(self.index) > 250:
                    raise SystemExit("more than 250 moving objects; see SCENE_API.md")
            i = self.index[o.name]
            if o.name in self.tagged:
                continue
            self.tagged.add(o.name)
            for k in [o] + list(o.children_recursive):
                k.pass_index = i

    def record(self):
        cam = bpy.context.scene.camera
        r = bpy.context.scene.render
        P = cam.calc_matrix_camera(bpy.context.evaluated_depsgraph_get(), x=r.resolution_x, y=r.resolution_y)
        now = {o.name: np.array(o.matrix_world) for o in self.roots()}
        names = [n for n in self.index if n in now]
        return dict(cam=np.array(cam.matrix_world), proj=np.array(P), names=np.array(names or [""]),
                    ids=np.array([self.index[n] for n in names] or [0]), mats=np.array([now[n] for n in names] or [np.eye(4)]))


def passes(path, w, h):
    """Depth and object index from the multilayer file."""
    import OpenImageIO as oiio
    f = oiio.ImageInput.open(path)
    if f is None:
        raise RuntimeError("cannot read the render passes: " + oiio.geterror())
    names = list(f.spec().channelnames)
    def one(*ends):
        i = next((i for i, n in enumerate(names) if n.endswith(ends)), None)
        if i is None:
            raise RuntimeError(f"no {ends[0]} pass in {names}")
        return np.asarray(f.read_image(0, 0, i, i + 1, "float")).reshape(h, w)
    z, k = one("Depth.V", "Depth.Z", ".Z"), one("Object Index.X", "IndexOB.X", "Object Index.V")
    f.close()
    return z, k


def render(job, tracker, f, tmp, out):
    sc = bpy.context.scene
    im = sc.render.image_settings
    exr, png, npz = (f"{tmp}/{os.getpid()}_{f:04d}.{e}" for e in ("exr", "png", "npz"))
    im.media_type = "MULTI_LAYER_IMAGE"
    im.file_format, im.color_depth, im.exr_codec = "OPEN_EXR_MULTILAYER", "32", "ZIPS"
    sc.render.filepath = exr
    bpy.ops.render.render(write_still=True)
    im.media_type = "IMAGE"
    im.file_format, im.color_mode, im.color_depth, im.compression = "PNG", "RGB", "16", 15
    bpy.data.images["Render Result"].save_render(png, scene=sc)
    z, k = passes(exr, job["width"], job["height"])
    os.remove(exr)
    np.savez_compressed(npz, z=encode_depth(z), k=k.astype(np.uint8), **tracker.record())
    for p in (npz, png):
        fsync_path(p)
    os.replace(npz, f"{out}/f{f:04d}.npz")
    os.replace(png, f"{out}/f{f:04d}.png")
    return float((k > 0).mean())


def main():
    with open(sys.argv[sys.argv.index("--") + 1]) as fh:
        job = json.load(fh)
    follow_parent(job["parent"])
    t0 = time.time()
    scene = load_scene(job["scene"]).build(job["clip"], job["track"], job["quality"])
    if not hasattr(scene, "frame"):
        raise SystemExit("build() must return an object with frame(f)")
    device = configure(job)
    tracker = Tracker(scene)
    built = time.time() - t0
    out, tmp = job["out"], job["tmp"]
    with open(job["times"], "a", buffering=1) as log:
        log.write(json.dumps(dict(event="built", device=device, seconds=round(built, 1), peak_gb=round(peak_gb(), 2))) + "\n")
        for n, f in enumerate(job["frames"]):
            t = time.time()
            scene.frame(f)
            tracker.tag()
            bpy.context.view_layer.update()
            t1 = time.time()
            render(job, tracker, f, tmp, out)
            log.write(json.dumps(dict(event="frame", frame=f, first=n == 0, set=round(t1 - t, 2), seconds=round(time.time() - t, 2),
                                      rss_gb=round(rss_gb(), 2), peak_gb=round(peak_gb(), 2))) + "\n")
            if rss_gb() > job["memory_gb"] and n + 1 < len(job["frames"]):
                log.write(json.dumps(dict(event="memory", rss_gb=round(rss_gb(), 2))) + "\n")
                sys.stdout.flush()
                os._exit(75)


if __name__ == "__main__":
    main()
