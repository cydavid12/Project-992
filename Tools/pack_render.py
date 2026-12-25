"""Renders frames of one clip inside Blender. Started by pack_run.py, one process per clip.

blender -b --factory-startup -P pack_render.py -- JOB.json
Each frame is two files, written under temporary names and renamed: fNNNN.npz (depth, object index, transforms), then fNNNN.png
(16 bit, display-referred). The PNG comes last, so a PNG with its real name is a finished frame.
Exit codes: 0 all frames there, anything else a failure. Memory use is reported, never a reason to stop.
"""
import importlib.util, json, os, resource, sys, threading, time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
for p in (HERE, ROOT + "/Motion", ROOT + "/Vehicle", ROOT + "/World", ROOT + "/Effects"):
    if p not in sys.path:
        sys.path.append(p)
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from pack_common import fsync_path, read_json, sha256_file, write_json  # noqa: E402
from pack_common import PACKAGES  # noqa: E402
from pack_interp import encode_depth  # noqa: E402

sys.path.append(PACKAGES)                                  # Pillow and SciPy, kept inside the project by Tools/setup-mac.sh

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


_read = set()


def _watch(event, args):
    if event == "open" and args and isinstance(args[0], str) and args[0].endswith((".json", ".py")):
        _read.add(os.path.abspath(args[0]))


def note_sources(job):
    """Adds the project files this scene was built from, so that a later run notices when one changed."""
    d, place = read_json(job["sources"]), os.path.dirname(job["scene"])
    used = _read | {os.path.abspath(m.__file__) for m in list(sys.modules.values()) if getattr(m, "__file__", None)}
    used = {p for p in used if p.endswith((".py", ".json")) and p.startswith((ROOT + os.sep, place + os.sep)) and os.path.isfile(p)
            and p != job.get("route") and not p.startswith((HERE + os.sep, os.path.join(ROOT, "cache") + os.sep, os.path.dirname(job["sources"]) + os.sep))}
    d["files"].update({p: sha256_file(p) for p in sorted(used) if p not in d["files"]})
    write_json(job["sources"], d)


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
    lens, wide = sc.camera.data, job["width"] / job["height"]
    if wide > 16 / 9 + 1e-3:                              # wider than 16:9: keep the protected height, show more to the sides (pack_common.picture_scale)
        lens.sensor_height, lens.shift_x, lens.shift_y = lens.sensor_width * 9 / 16, lens.shift_x * 16 / 9, lens.shift_y * 16 / 9
        lens.sensor_fit = "VERTICAL"
    r.use_border = r.use_persistent_data = r.film_transparent = False
    if job.get("window"):                                 # the same pixels with the same noise pattern as in the whole picture, cut out
        x, y, w, h = job["window"]
        r.use_border = r.use_crop_to_border = True        # a quarter pixel in, because Blender rounds down
        r.border_min_x, r.border_max_x = (x + .25) / job["width"], (x + w + .25) / job["width"]
        r.border_min_y, r.border_max_y = (job["height"] - y - h + .25) / job["height"], (job["height"] - y + .25) / job["height"]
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
    vl.use_pass_position = vl.use_pass_object_index = True
    return device


class Tracker:
    """Gives each rigid mover an index and reports where it is. Index 0 is the ground and everything fixed to it."""

    def __init__(self, scene, track, window=None):
        self.window = window
        self.scene, self.index, self.tagged, self.track = scene, {}, set(), dict(np.load(track))

    def travel(self, f):
        """How far the camera moves while the shutter is open: Motion has keys at both ends."""
        i = [int(np.argmin(np.abs(self.track["frame"] - t))) for t in (f - .5, f + .5)]
        return np.array([self.track[c][i[1]] - self.track[c][i[0]] for c in ("cam_x", "cam_y", "cam_z")])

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
        P = np.array(P)
        if self.window:                                   # a cut-out is a picture from an off-axis lens
            x0, y0, w, h = self.window
            W, H = r.resolution_x, r.resolution_y
            P[0, 2], P[1, 2] = 1 - ((1 - P[0, 2]) * W - 2 * x0) / w, ((1 + P[1, 2]) * H - 2 * y0) / h - 1
            P[0, 0], P[1, 1] = P[0, 0] * W / w, P[1, 1] * H / h
        now = {o.name: np.array(o.matrix_world) for o in self.roots()}
        names = [n for n in self.index if n in now]
        return dict(cam=np.array(cam.matrix_world), proj=P, names=np.array(names or [""]),
                    ids=np.array([self.index[n] for n in names] or [0]), mats=np.array([now[n] for n in names] or [np.eye(4)]))


def passes(path, w, h):
    """World position of each pixel's surface and object index from the multilayer file."""
    import OpenImageIO as oiio
    f = oiio.ImageInput.open(path)
    if f is None:
        raise RuntimeError("cannot read the render passes: " + oiio.geterror())
    parts, i = {}, 0                                      # Blender 5 writes every pass as its own part of the file
    while f.seek_subimage(i, 0):
        for c, n in enumerate(f.spec().channelnames):
            parts[n] = (i, c)
        i += 1
    def one(*ends):
        n = next((n for n in parts if n.endswith(ends)), None)
        if n is None:
            raise RuntimeError(f"no {ends[0]} pass in {list(parts)}")
        i, c = parts[n]
        return np.asarray(f.read_image(i, 0, c, c + 1, "float")).reshape(h, w)
    p = np.stack([one("Position." + c) for c in "XYZ"], -1)
    k = one("Object Index.X", "IndexOB.X", "Object Index.V")
    f.close()
    return p, k


def true_depth(p, cam, proj, travel):
    """Depth of each pixel for the camera in the middle of the shutter.

    Cycles takes position and index from one ray at a random moment of the shutter, so the raw values jump by up to the distance driven
    while it is open. A pixel's ray direction is known, hence p - camera = t * travel + s * ray gives both the moment t and the distance s.
    """
    h, w, _ = p.shape
    x = ((np.arange(w) + .5) / w * 2 - 1 + proj[0, 2]) / proj[0, 0]
    y = (1 - (np.arange(h) + .5) / h * 2 + proj[1, 2]) / proj[1, 1]
    ray = np.stack(np.broadcast_arrays(x[None], y[:, None], -1.), -1) @ cam[:3, :3].T     # one metre deep
    q = p - cam[:3, 3]
    rr, rv, vv = (ray * ray).sum(-1), ray @ travel, float(travel @ travel)
    qr, qv = (q * ray).sum(-1), q @ travel
    det = rr * vv - rv * rv
    t = np.clip((qv * rr - qr * rv) / np.maximum(det, 1e-9), -.5, .5) if vv > 1e-8 else 0.
    z = (qr - t * rv) / rr
    return np.where((p == 0).all(-1) | (z <= 0), np.inf, z)                               # no surface: sky


def sun_mark(towards, cam, proj, z):
    """[x, y, strength] of the sun in the picture, or nothing when it is outside or hidden. `towards` is a direction in the world, with an optional strength."""
    if towards is None:
        return np.zeros(0)
    h, w = z.shape
    d = np.array(towards[:3], float) @ cam[:3, :3]
    if d[2] >= -1e-6:
        return np.zeros(0)
    x, y = ((d[0] / -d[2] * proj[0, 0] - proj[0, 2]) + 1) / 2, (1 - (d[1] / -d[2] * proj[1, 1] - proj[1, 2])) / 2
    if not (0 <= x < 1 and 0 <= y < 1):
        return np.zeros(0)
    r = max(2., .00465 * proj[0, 0] * w / 2)              # the disc is 0.53 degrees wide
    j, i = np.ogrid[:h, :w]
    disc = (i + .5 - x * w) ** 2 + (j + .5 - y * h) ** 2 <= r * r
    free = float((z[disc] > 1e4).mean()) * float(towards[3] if len(towards) > 3 else 1)
    return np.array([x, y, min(max(free, 0), 1)]) if free > .01 else np.zeros(0)


def picture_quality(job):
    """Final films use Effects/render_cost.py's tier "best": full size, a fixed high number of samples, nothing steadied or enlarged. "plain" keeps the
    values of configure() and exists for tests. The other tiers change the size or need work after rendering and are not offered."""
    if job["tier"] != "best":
        return
    import render_cost
    size = (job["width"], job["height"])
    plan = render_cost.apply(bpy.context.scene, "best", size, samples=max(render_cost.TIERS["best"]["samples"], job["samples"]))
    if tuple(plan["size"]) != size or plan.get("spread"):
        raise SystemExit("the tier for final films must keep the full size and need no steadying")


def render(job, tracker, f, tmp, out, sun=None):
    """`f` numbers the file; a patch that runs over the loop's seam shows loop frame f - loop length."""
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
    p, k = passes(exr, *(job["window"][2:] if job.get("window") else (job["width"], job["height"])))
    os.remove(exr)
    rec = tracker.record()
    z = true_depth(p, rec["cam"], rec["proj"], tracker.travel(f % job["period"]))
    np.savez_compressed(npz, z=encode_depth(z), k=k.astype(np.uint8), sun=sun_mark(sun, rec["cam"], rec["proj"], z), **rec)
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
    sys.addaudithook(_watch)
    scene = load_scene(job["scene"]).build(job["clip"], job["track"], job["quality"], **({"events": tuple(job["events"])} if job.get("events") else {}))
    if not hasattr(scene, "frame"):
        raise SystemExit("build() must return an object with frame(f)")
    device = configure(job)
    picture_quality(job)
    tracker = Tracker(scene, os.path.join(job["track"], job["clip"] + ".npz"), job.get("window"))
    built = time.time() - t0
    note_sources(job)
    out, tmp = job["out"], job["tmp"]
    with open(job["times"], "a", buffering=1) as log:
        log.write(json.dumps(dict(event="built", device=device, samples=bpy.context.scene.cycles.samples, adaptive=bpy.context.scene.cycles.use_adaptive_sampling, seconds=round(built, 1), peak_gb=round(peak_gb(), 2))) + "\n")
        told = False
        for n, f in enumerate(job["frames"]):
            t = time.time()
            scene.frame(f % job["period"])
            tracker.tag()
            bpy.context.view_layer.update()
            t1 = time.time()
            render(job, tracker, f, tmp, out, scene.sun(f % job["period"]) if hasattr(scene, "sun") else None)
            log.write(json.dumps(dict(event="frame", frame=f, first=n == 0, set=round(t1 - t, 2), seconds=round(time.time() - t, 2),
                                      rss_gb=round(rss_gb(), 2), peak_gb=round(peak_gb(), 2))) + "\n")
            if rss_gb() > job["memory_gb"] and not told:
                told = True
                log.write(json.dumps(dict(event="memory", rss_gb=round(rss_gb(), 2))) + "\n")


if __name__ == "__main__":
    main()
