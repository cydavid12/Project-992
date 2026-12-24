"""Renders, assembles, checks and installs the location clips. Run it again after any interruption: finished work is kept.

Tools/render_mac.sh [run|time|status|install|check|fetch] [--only SLUG ...] [--keep-frames | --fresh]
Needs numpy and OpenImageIO, so it runs with Blender's own Python. Everything lives in cache/render/<slug>/.
"""
import argparse, collections, concurrent.futures as cf, fcntl, glob, json, os, re, shutil, signal, statistics, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402
import pack_common as pc  # noqa: E402
import pack_encode as enc  # noqa: E402
import pack_interp as interp  # noqa: E402
import prepare_scenes as scenes  # noqa: E402
from pack_common import PROJECT, Blocked, PrepError, human  # noqa: E402

BLENDER = "5.1.2"
MAC = sys.platform == "darwin"
WORK = os.path.abspath(os.environ.get("P992_WORK") or os.path.join(PROJECT, "cache", "render"))
TUNNELS = ("departure", "arrival")
say = lambda *a: print(time.strftime("%H:%M:%S"), *a, flush=True)


# ---------- the machine ----------
def find_blender():
    names = [os.environ.get("BLENDER"), "/Applications/Blender.app/Contents/MacOS/Blender", os.path.expanduser("~/Applications/Blender.app/Contents/MacOS/Blender"),
             "/opt/blender/blender", shutil.which("blender")]
    seen = []
    for p in filter(None, names):
        if os.access(p, os.X_OK):
            r = subprocess.run([p, "--version"], capture_output=True, text=True)
            v = re.search(r"Blender (\d+\.\d+\.\d+)", r.stdout)
            if v and v[1] == BLENDER:
                return p
            seen.append(f"{p} is {v[1] if v else 'unreadable'}")
    raise PrepError(f"Blender {BLENDER} was not found{' (' + '; '.join(seen) + ')' if seen else ''}.\n"
                    f"Download it from https://download.blender.org/release/Blender5.1/ and drag it to Applications. Nothing was installed.")


def start_blender(script, args, log):
    """On the Mac Blender itself, on the shared Linux machine through Tools/bl. Its own process group, so it can be stopped whole."""
    if MAC or os.environ.get("P992_DIRECT"):
        cmd = [find_blender(), "-b", "--factory-startup", "--python-exit-code", "1", "-P", script, "--", *args]
    else:
        cmd = [os.path.join(HERE, "bl"), "light", script, "--", *args]
    return subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=log, stderr=log, start_new_session=True)


def run_blender(script, args, log):
    with open(log, "w") as f:
        p = start_blender(script, args, f)
        try:
            return p.wait()
        finally:
            stop(p)


def stop(p):
    """Stops a child started above and its helpers."""
    if p.poll() is None:
        for s, wait in ((signal.SIGTERM, 10), (signal.SIGKILL, 10)):
            try:
                os.killpg(p.pid, s)
                p.wait(wait)
                return
            except ProcessLookupError:
                return
            except subprocess.TimeoutExpired:
                pass


def pressure():
    """macOS memory pressure: 1 normal, 2 warning, 4 critical. 0 where it cannot be read."""
    if not MAC:
        return 0
    r = subprocess.run(["/usr/sbin/sysctl", "-n", "kern.memorystatus_vm_pressure_level"], capture_output=True, text=True)
    return int(r.stdout.strip() or 0) if r.returncode == 0 else 0


def memory_total():
    return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 2**30


def stay_awake():
    if not MAC:
        return
    subprocess.Popen(["/usr/bin/caffeinate", "-i", "-m", "-s", "-w", str(os.getpid())], start_new_session=True)
    r = subprocess.run(["/usr/bin/pmset", "-g", "batt"], capture_output=True, text=True)
    if "Battery Power" in r.stdout:
        say("WARNING: the Mac is on battery. Plug it in: the display may switch off, but on battery or with the lid closed the Mac can still sleep.")


# ---------- one clip ----------
class Clip:
    def __init__(self, run, slug, name):
        self.run, self.slug, self.name = run, slug, name
        self.home = os.path.join(WORK, slug)
        self.frames_dir, self.tmp = os.path.join(self.home, name, "frames"), os.path.join(self.home, name, "tmp")
        self.keep = os.path.join(self.home, "keep")
        self.times = os.path.join(self.home, name, "times.jsonl")
        self.video = os.path.join(self.home, "pack", name + ".mp4")
        self.done_file = os.path.join(self.home, name, "done.json")

    def plan(self, meta, scene):
        """Frames to render and the clip's length."""
        c = meta["clips"][self.name]
        self.count, self.fps, self.meta = c["frames"], meta["render"]["fps"], meta
        self.wanted = c["render"] if scene.get("interpolate", True) else list(range(self.count))
        return self

    def done(self):
        d = pc.read_json_or(self.done_file, None)
        return d if d and os.path.isfile(self.video) and os.path.getsize(self.video) == d["bytes"] else None

    def files(self, f):
        return [os.path.join(self.frames_dir, f"f{f:04d}.{e}") for e in ("png", "npz")]

    def ready(self, f):
        png, npz = self.files(f)
        return enc.check_png(png, *self.run.size) and os.path.isfile(npz)

    def missing(self):
        return [] if self.done() else [f for f in self.wanted if not self.ready(f)]

    def events(self):
        try:
            with open(self.times) as f:
                return [json.loads(x) for x in f if x.endswith("}\n")]
        except OSError:
            return []

    def seconds(self):
        """Median of the last 40 frames; the first after each start also compiles and is left out."""
        t = [e["seconds"] for e in self.events() if e["event"] == "frame" and not e["first"]][-40:]
        return statistics.median(t) if t else None

    def render(self, frames=None):
        """Renders what is missing. The process is restarted after a memory stop; two starts without progress give up."""
        for d in (self.frames_dir, self.keep, os.path.dirname(self.video)):
            os.makedirs(d, exist_ok=True)
        idle = 0
        while True:
            todo = [f for f in (self.wanted if frames is None else frames) if not self.ready(f)]
            if not todo:
                shutil.rmtree(self.tmp, ignore_errors=True)
                return
            shutil.rmtree(self.tmp, ignore_errors=True)
            os.makedirs(self.tmp)
            why = self._child(todo)
            left = sum(not self.ready(f) for f in todo)
            idle = idle + 1 if left == len(todo) else 0
            if left and why:
                say(f"{self.slug} {self.name}: {why}; {left} frames left")
            if idle == 2:
                raise PrepError(f"{self.slug} {self.name}: no frame finished in two tries. End of {self.home}/{self.name}/render.log:\n" + self.tail())

    def tail(self):
        with open(os.path.join(self.home, self.name, "render.log"), errors="replace") as f:
            return "".join([x for x in f.readlines() if x.strip()][-12:])

    def _child(self, todo):
        s, scene = self.run.settings["render"], self.run.scene(self.slug)
        job = dict(scene=os.path.join(scenes.LOCATIONS_ROOT, self.slug, "scene.py"), clip=self.name, track=os.path.join(self.home, "track"), quality=self.run.args.quality,
                   out=self.frames_dir, tmp=self.tmp, times=self.times, frames=todo, width=self.run.size[0], height=self.run.size[1], device=self.run.device,
                   samples=self.run.args.samples or scene.get("samples", s["samples_final"]), threshold=scene.get("threshold", s["adaptive_threshold_final"]),
                   parent=os.getpid(), sources=os.path.join(self.home, "sources.json"), memory_gb=self.run.args.memory_gb)
        path = os.path.join(self.home, self.name, "job.json")
        pc.write_json(path, job)
        t0, high, told, start = time.time(), 0, time.time(), len(self.events())
        with open(os.path.join(self.home, self.name, "render.log"), "a") as log:
            p = start_blender(os.path.join(HERE, "pack_render.py"), [path], log)
            try:
                while True:
                    try:
                        rc = p.wait(2)
                        break
                    except subprocess.TimeoutExpired:
                        pass
                    self.run.check_disk()
                    high = high + 1 if pressure() >= 4 else 0
                    if high >= 15:
                        return "stopped, the Mac was out of memory for 30 s"
                    if time.time() - told > self.run.args.report:
                        told = time.time()
                        n, sec = sum(e["event"] == "frame" for e in self.events()[start:]), self.seconds()
                        say(f"{self.slug} {self.name}: {n} of {len(todo)} frames" + (f", {sec:.1f} s each, about {self.run.hours_left():.1f} h left in all" if sec else ", building the scene"))
            finally:
                stop(p)
        return {0: None, 75: "restarting to free memory"}.get(rc, f"Blender ended with code {rc} after {time.time() - t0:.0f} s")

    # ---------- pictures between, video ----------
    def after_last(self):
        """(png, npz, shift) of the picture that follows the clip, or None. Needed when the last frame is not rendered."""
        text = self.meta["clips"][self.name]["after_last"]
        if text is None:
            return None
        f = int(text.rsplit(" ", 1)[1])
        png, npz = os.path.join(self.keep, f"loop_{f:04d}.png"), os.path.join(self.keep, f"loop_{f:04d}.npz")
        if not (enc.check_png(png, *self.run.size) and os.path.isfile(npz)):
            loop = Clip(self.run, self.slug, "loop").plan(self.meta, self.run.scene(self.slug))
            loop.render([f])
            loop.save_joins([f])
        # The clip's own track says where its camera would be; that places the other picture's world.
        last = max(f for f in self.wanted)
        with np.load(self.files(last)[1]) as d:
            origin = track_camera(self.home, self.name, last)[:3, 3] - d["cam"][:3, 3]
        there = track_camera(self.home, self.name, self.count)
        there[:3, 3] -= origin
        with np.load(npz) as d:
            return png, npz, there @ np.linalg.inv(d["cam"])

    def save_joins(self, frames):
        """Loop frames that other clips need stay after the rest is deleted."""
        for f in frames:
            for src in self.files(f):
                dst = os.path.join(self.keep, f"loop_{f:04d}" + os.path.splitext(src)[1])
                shutil.copyfile(src, dst + ".new")
                os.replace(dst + ".new", dst)

    def assemble(self):
        """Interpolates, encodes and checks. Starts over if interrupted; the rendered frames stay until the video has been verified."""
        have = set(self.wanted)
        tail = self.after_last() if self.count - 1 not in have else None
        jobs = []
        for f in range(self.count):
            if f in have:
                jobs.append((self.files(f)[0], f))
            else:
                a, b = f - 1, f + 1
                if a not in have or (b not in have and b != self.count):
                    raise PrepError(f"{self.name} frame {f} lacks a rendered neighbour")
                jobs.append((*self.files(a), *(tail if b == self.count else (*self.files(b), None)), f))
        t0, part = time.time(), self.video[:-4] + ".part.mp4"
        self.run.check_disk()
        with open(os.path.join(self.home, self.name, "encode.log"), "w") as log:
            e = enc.Encoder(self.run.tools, self.run.settings, self.fps, *self.run.size, part, log)
            try:
                with cf.ProcessPoolExecutor(self.run.args.workers) as pool:
                    queue, it = collections.deque(), iter(jobs)
                    try:
                        while True:
                            while len(queue) < 2 * self.run.args.workers and (j := next(it, None)) is not None:
                                queue.append((j, pool.submit(picture, j)))
                            if not queue:
                                break
                            j, fut = queue.popleft()
                            e.write(fut.result())
                    except BadFrame as x:
                        pool.shutdown(cancel_futures=True)
                        raise x
                e.finish()
            finally:
                e.abort()
        enc.verify(self.run.tools, part, self.run.settings, self.fps, self.count, *self.run.size)
        os.replace(part, self.video)
        pc.fsync_dir(os.path.dirname(self.video))
        if self.name == "loop":
            joins = {int(c["after_last"].rsplit(" ", 1)[1]) for c in self.meta["clips"].values() if c["after_last"]}
            self.save_joins([f for f in joins if f in have])
        times = [e for e in self.events() if e["event"] == "frame"]
        pc.write_json(self.done_file, dict(bytes=os.path.getsize(self.video), frames=self.count, rendered=len(have), interpolated=self.count - len(have), assemble_seconds=round(time.time() - t0, 1),
                                           frame_seconds=self.seconds(), peak_gb=max((x["peak_gb"] for x in times), default=None)))
        if not self.run.args.save_frames:
            shutil.rmtree(self.frames_dir)
        say(f"{self.slug} {self.name}: {self.count} pictures ({len(have)} rendered, {self.count - len(have)} interpolated) assembled and checked in {time.time() - t0:.0f} s")

    def finish(self):
        for _ in range(3):
            self.render()
            try:
                return self.assemble()
            except BadFrame as x:
                say(f"{self.slug} {self.name}: {x} is damaged and will be rendered again")
                for p in glob.glob(glob.escape(str(x)[:-4]) + ".*"):
                    os.remove(p)
        raise PrepError(f"{self.slug} {self.name}: frames keep being damaged; check the disk")


class BadFrame(Exception):
    pass


def track_camera(home, clip, frame):
    """World matrix of Motion's chase camera, as Motion/apply.py sets it."""
    with np.load(os.path.join(home, "track", clip + ".npz")) as d:
        i = int(np.argmin(np.abs(d["frame"] - frame)))
        p, y = np.pi / 2 + d["cam_pitch"][i], d["cam_yaw"][i]
        at = [d["cam_x"][i], d["cam_y"][i], d["cam_z"][i]]
    M = np.eye(4)
    M[:3, :3] = np.array([[np.cos(y), -np.sin(y), 0], [np.sin(y), np.cos(y), 0], [0, 0, 1]]) @ np.array([[1, 0, 0], [0, np.cos(p), -np.sin(p)], [0, np.sin(p), np.cos(p)]])
    M[:3, 3] = at
    return M


def load_png(path):
    import OpenImageIO as oiio
    f = oiio.ImageInput.open(path)
    im = f.read_image(0, 0, 0, 3, "float") if f else None
    if im is None:
        raise BadFrame(path)
    f.close()
    return np.asarray(im, np.float32)


def load_frame(png, npz, shift=None):
    try:
        with np.load(npz) as d:
            data = {k: d[k] for k in d.files}
    except Exception:
        raise BadFrame(npz) from None
    return interp.Frame(load_png(png), data, shift)


def picture(job):
    """In a worker process: one finished 10-bit picture, read or interpolated."""
    if len(job) == 2:
        return enc.p010(load_png(job[0]), job[1])
    a, an, b, bn, shift, f = job
    return enc.p010(interp.between(load_frame(a, an), load_frame(b, bn, shift)), f)


# ---------- the whole run ----------
class Run:
    def __init__(self, args):
        self.args, self.settings = args, enc.settings()
        r = self.settings["render"]
        self.size = tuple(map(int, args.size.split("x"))) if args.size else (r["width"], r["height"])
        if len(self.size) != 2 or any(v % 2 for v in self.size):
            raise PrepError("--size needs two even numbers, for example 1280x832")
        self.device = args.device or ("METAL" if MAC else "CPU")
        self.tools, self._scenes, self._clips = None, {}, {}
        self.slugs = [s for s in pc.LOCATIONS if not args.only or s in args.only]
        self.ready = []
        for s in self.slugs:
            scene, bad = scenes.read_scene(s)
            if bad:
                say(f"{s}: skipped, " + "; ".join(bad))
            else:
                self._scenes[s] = scene
                self.ready.append(s)

    def scene(self, slug):
        return self._scenes[slug]

    def check_disk(self):
        os.makedirs(WORK, exist_ok=True)
        free = shutil.disk_usage(WORK).free
        if free < self.args.reserve_gb * 1e9:
            raise Blocked(f"only {human(free)} are free and {self.args.reserve_gb:g} GB must stay free. Make room, then run the same command again; nothing is lost.")

    def look(self):
        """Settings that must stay the same within a clip."""
        return dict(size=list(self.size), samples=self.args.samples, quality=self.args.quality)

    def clips(self, slug):
        """Checks for changed sources, then makes the track once."""
        if slug in self._clips:
            return self._clips[slug]
        home = os.path.join(WORK, slug)
        os.makedirs(home, exist_ok=True)
        state, track = os.path.join(home, "sources.json"), os.path.join(home, "track")
        old = pc.read_json_or(state, None)               # the files this place really used, noted by pack_render.py
        started = [k for k in pc.BASE_KINDS if glob.glob(os.path.join(glob.escape(home), k, "frames", "*.png")) or os.path.exists(os.path.join(home, k, "done.json"))]
        changed = [os.path.basename(p) for p, h in old["files"].items() if not os.path.isfile(p) or pc.sha256_file(p) != h] if old else []
        if old and old["look"] != self.look():
            changed.append("picture settings")
        if changed and started and not self.args.fresh:
            if not self.args.keep_frames:
                raise PrepError(f"{slug}: changed since its frames were rendered: {', '.join(changed[:6])}. Add --fresh to render this place again, "
                                "or --keep-frames to go on and accept a possible jump in the picture.")
        if changed and (self.args.fresh or not started):
            for k in (*pc.BASE_KINDS, "keep", "track"):
                shutil.rmtree(os.path.join(home, k), ignore_errors=True)
        if changed or not old or not os.path.exists(os.path.join(track, "track.json")):
            shutil.rmtree(track, ignore_errors=True)
            meta = scenes.make_track(slug, track, run_blender)
            place, spec = os.path.join(scenes.LOCATIONS_ROOT, slug), self.scene(slug).get("track")
            files = [os.path.join(place, "scene.py"), *([os.path.join(place, spec)] if spec else []), *glob.glob(os.path.join(PROJECT, "Motion", "*.py")), os.path.join(PROJECT, "Motion", "constants.json")]
            pc.write_json(state, dict(look=self.look(), files={p: pc.sha256_file(p) for p in sorted(files)}))
        else:
            meta = scenes.check_track(track)
        self._clips[slug] = {k: Clip(self, slug, k).plan(meta, self.scene(slug)) for k in pc.BASE_KINDS}
        return self._clips[slug]

    def hours_left(self):
        """From measured frames: this clip's, else this place's, else the average of the places measured so far."""
        known = {s: [t for c in cs.values() if (t := c.seconds())] for s, cs in self._clips.items()}
        overall = [statistics.mean(v) for v in known.values() if v]
        total = 0
        for s, cs in self._clips.items():
            for c in cs.values():
                if (n := len(c.missing())):
                    total += n * (c.seconds() or (statistics.mean(known[s]) if known[s] else statistics.mean(overall) if overall else 0))
        return total / 3600

    def estimate(self):
        measured = [s for s, cs in self._clips.items() if any(c.seconds() for c in cs.values())]
        left = sum(len(c.missing()) for cs in self._clips.values() for c in cs.values())
        say(f"estimate: {left} frames to render in {len(self._clips)} places, about {self.hours_left():.1f} h of rendering at {self.size[0]}x{self.size[1]}")
        print(f"  Measured here: {', '.join(measured) or 'nothing'}. The other places are ASSUMED to cost the same; heavier ones take longer.\n"
              "  Not included: building scenes, interpolation and encoding, and slowing down when the Mac gets hot (a MacBook Air has no fan).\n"
              "  The figure corrects itself while rendering.", flush=True)

    def time_one(self, slug):
        """Loop frames 0, 1, 2. Frames 0 and 2 are kept for the loop; 1 shows how good an interpolated picture is."""
        c = self.clips(slug)["loop"]
        c.render([0, 1, 2])
        a, b, true = load_frame(*c.files(0)), load_frame(*c.files(2)), load_png(c.files(1)[0])
        t = time.time()
        made = interp.between(a, b)
        t = time.time() - t
        err, mix = (float(np.sqrt(np.mean((x - true) ** 2))) for x in (made, (a.rgb + b.rgb) / 2))
        import OpenImageIO as oiio
        sheet = np.concatenate([true, made, np.clip(np.abs(made - true) * 4, 0, 1)], 0)
        out = os.path.join(c.home, "interpolation-check.png")
        f = oiio.ImageOutput.create(out)
        f.open(out, oiio.ImageSpec(sheet.shape[1], sheet.shape[0], 3, "uint8"))
        f.write_image(sheet)
        f.close()
        e = [x for x in c.events() if x["event"] == "frame"]
        built = next((x for x in reversed(c.events()) if x["event"] == "built"), {})
        say(f"{slug}: first frame {next((x['seconds'] for x in e if x['first']), 0):.1f} s, next frames {c.seconds() or 0:.1f} s, build {built.get('seconds')} s on {built.get('device')}, peak {max(x['peak_gb'] for x in e):.1f} GB")
        print(f"  interpolated frame 1 against the rendered one: PSNR {-20 * np.log10(max(err, 1e-6)):.1f} dB (plain mix {-20 * np.log10(max(mix, 1e-6)):.1f} dB), {t:.1f} s to make.\n"
              f"  Look at {out}: rendered, interpolated, difference x4.", flush=True)

    def pack(self, slug):
        """Writes the manifest for the clips that are finished. Returns the folder, or None without a loop."""
        cs, home = self.clips(slug), os.path.join(WORK, slug)
        if not cs["loop"].done():
            return None
        folder, scene, segments = os.path.join(home, "pack"), self.scene(slug), []
        for k in pc.BASE_KINDS:
            c = cs[k]
            seg = dict(id=k, kind=k, recipe=f"{k}.recipe.json", frameRate=dict(num=c.fps, den=1), frameCount=c.count, seam="day-lap", layers={},
                       media={"status": "missing"})
            if c.done():
                pc.write_json(os.path.join(folder, seg["recipe"]), dict(sources=pc.digest(sorted(pc.read_json(os.path.join(home, "sources.json"))["files"].values())), blender=BLENDER,
                                                                      **{x: c.done()[x] for x in ("frames", "rendered", "interpolated")}))
                pc.write_json(os.path.join(folder, k + ".sound.json"), sound_track(home, k, c.count, c.fps))
                w, h = self.size
                seg["media"] = pc.media_entry(folder, k + ".mp4", codec="hevc", width=w, height=h, sourceWidth=w, sourceHeight=h, color=enc.colour_tags(self.settings))
                seg["layers"]["motionTrack"] = pc.media_entry(folder, k + ".sound.json", codec="json")
            if k == "loop":
                seg.update(weather=scene["weather"], lightBands=scene["light"])
            segments.append(seg)
        path = os.path.join(folder, "manifest.json")
        old = pc.read_json_or(path, {})
        installed = pc.read_json_or(os.path.join(pc.support_dir(), "Media", slug, "manifest.json"), {})
        m = dict(pc.location_header(slug, 1), segments=segments, fallbackSegmentID="loop")
        same = [x.get("packVersion", 0) for x in (old, installed) if {**x, "packVersion": 1} == m]
        m["packVersion"] = max(same) if same else max(old.get("packVersion", 0), installed.get("packVersion", 0)) + 1
        pc.write_json(path, m)
        pc.verify_pack(folder)
        return folder

    def install(self, slug):
        folder = self.pack(slug)
        if not folder:
            return
        tool = find_importer()
        if not tool:
            say(f"{slug}: pack ready in {folder}, but p992-import is not built. Run MacApp/build.sh, then Tools/render_mac.sh install")
            return
        r = subprocess.run([tool, folder], capture_output=True, text=True)
        if r.returncode:
            raise PrepError(f"{slug}: p992-import refused the pack: {(r.stderr or r.stdout).strip()[-600:]}")
        say(r.stdout.strip().splitlines()[-1])


def sound_track(home, clip, count, fps):
    """Engine and speed for the mixer, at 10 values a second (Shared/schema/sound-track.schema.json)."""
    with np.load(os.path.join(home, "track", clip + ".npz")) as d:
        at = np.arange(0, count, fps // 10)
        f = {k: np.interp(at, d["frame"], d[k]) for k in ("rpm", "v", "a")}
        gear = d["gear"][np.searchsorted(d["frame"], at)]
    return dict(schema="p992.sound-track/1", rate=10, rpm=[round(float(x)) for x in f["rpm"]], speed=[round(float(x), 2) for x in f["v"]],
                throttle=[round(float(x), 2) for x in np.clip(.18 + f["a"] / 3, 0, 1)], gear=[int(x) for x in gear])


def find_importer():
    app = os.path.expanduser("~/Applications/Project 992.app/Contents/MacOS/p992-import")
    for p in (os.environ.get("P992_IMPORT"), app if MAC else None, os.path.join(PROJECT, "cache", "app", "Project 992.app", "Contents", "MacOS", "p992-import"),
              *glob.glob(os.path.join(PROJECT, "MacApp", ".build", "*", "release", "p992-import")),
              *glob.glob(os.path.join(PROJECT, "MacApp", ".build", "out", "Products", "Release*", "p992-import"))):
        if p and os.access(p, os.X_OK):
            return p


# ---------- commands ----------
def check(run):
    """Tools, assets and scenes. Fetches nothing."""
    bad = []
    for name, f in (("Blender", find_blender), ("encoder", lambda: enc.find_tools(os.path.join(WORK, "bin"))[1])):
        try:
            say(f"{name}: {f()}")
        except PrepError as e:
            bad.append(str(e))
    import OpenImageIO  # noqa: F401  fails here, not after a night of rendering
    lost = assets_missing()
    if lost:
        bad.append(f"{len(lost)} shared assets are missing or damaged, for example {lost[0]}; run Tools/setup-mac.sh")
    say(f"memory {memory_total():.0f} GB, free disk {human(shutil.disk_usage(PROJECT).free)}, importer {find_importer() or 'not built'}")
    say(f"{len(run.ready)} of {len(run.slugs)} places have a usable scene.py")
    if bad:
        raise PrepError("\n".join(bad))


def fetch(run):
    """Downloads the CC0 assets the scenes use, through the project's own checked fetchers. A fetcher that finished is not run again."""
    note = os.path.join(WORK, "fetched.json")
    done = pc.read_json_or(note, {})
    shared = os.path.join(HERE, "fetch_polyhaven.py")
    todo = [shared] + sorted(glob.glob(os.path.join(PROJECT, "World", "*fetch*.py"))) + [
        p for s in run.ready if os.path.isfile(p := os.path.join(scenes.LOCATIONS_ROOT, s, "fetch_assets.py"))]
    env = dict(os.environ)
    if MAC and os.path.isfile("/etc/ssl/cert.pem"):       # Blender's Python has no certificates of its own
        env.setdefault("SSL_CERT_FILE", "/etc/ssl/cert.pem")
    bad = []
    for p in todo:
        name, mark = os.path.relpath(p, PROJECT), pc.sha256_file(p)
        if done.get(name) == mark and (p != shared or not assets_missing()):
            continue
        say(f"fetching: {name}")
        log = os.path.join(WORK, "fetch.log")
        with open(log, "w") as f:
            rc = subprocess.run([sys.executable, p], stdout=f, stderr=f, env=env).returncode
        with open(log, errors="replace") as f:
            lines = f.read().splitlines()
        # The shared fetcher also ends with an error for the four trees that are left out on purpose for their size.
        if (any("FAILED" in x for x in lines) or assets_missing()) if p == shared else rc:
            bad.append(f"{name}: " + "; ".join([x for x in lines if "FAILED" in x or "Error" in x][-3:] or lines[-1:]))
        else:
            done[name] = mark
            pc.write_json(note, done)
    if bad:
        raise PrepError("some assets could not be fetched; run this again to go on\n" + "\n".join(bad))
    say("assets are complete")


def assets_missing():
    out, root = [], os.path.join(PROJECT, "cache", "polyhaven")
    for rel, row in pc.read_json_or(os.path.join(PROJECT, "World", "assets_sources.json"), {}).items():
        p = os.path.join(root, rel)
        if not os.path.isfile(p) or pc.sha256_file(p) != row["sha256"]:
            out.append(rel)
    return out


def status(run):
    for s in run.ready:
        parts = []
        for k in pc.BASE_KINDS:
            c = Clip(run, s, k)
            n = len(glob.glob(os.path.join(glob.escape(c.frames_dir), "f*.png")))
            meta = pc.read_json_or(os.path.join(c.home, "track", "track.json"), None)
            parts.append(f"{k} " + ("done" if c.done() else f"{n}/{len(c.plan(meta, run.scene(s)).wanted)}" if meta else "not started"))
        v = pc.read_json_or(os.path.join(pc.support_dir(), "Media", s, "manifest.json"), {}).get("packVersion")
        print(f"{s:12} {', '.join(parts)}; " + (f"installed, version {v}" if v else "not installed"))


def render_all(run):
    """All loops first, so that every place can be shown early, then the tunnel clips. A place that fails does not stop the others."""
    run.tools = enc.find_tools(os.path.join(WORK, "bin"))
    failed, good = {}, []
    for s in run.ready:
        try:
            run.clips(s)
            good.append(s)
        except PrepError as e:
            failed[s] = str(e)
            say(f"{s}: {e}")
    if not good:
        say("nothing to render: no place is ready, see above")
        return 1
    if not any(c.seconds() or c.done() for s in good for c in run.clips(s).values()):
        try:
            run.time_one(good[0])
        except PrepError as e:
            if isinstance(e, Blocked):
                raise
            say(f"{good[0]}: timing failed: {e}")
    run.estimate()
    for kinds in (("loop",), TUNNELS):
        for s in good:
            if s in failed:
                continue
            try:
                new = [run.clips(s)[k].finish() for k in kinds if not run.clips(s)[k].done()]
                if new or kinds == TUNNELS:
                    run.install(s)
            except Blocked:
                raise
            except PrepError as e:
                failed[s] = str(e)
                say(f"FAILED {s}: {e}")
    skipped = [s for s in run.slugs if s not in run.ready]
    say(f"finished: {len([s for s in good if s not in failed])} places. Failed: {', '.join(failed) or 'none'}. Without a scene: {', '.join(skipped) or 'none'}.")
    return 1 if failed or not good else 0


def main():
    a = argparse.ArgumentParser(prog="render_mac.sh", description="Run it again after any interruption; finished frames are kept.")
    a.add_argument("command", nargs="?", default="run", choices=("run", "time", "status", "install", "check", "fetch"))
    a.add_argument("--only", nargs="+", choices=pc.LOCATIONS, help="only these places")
    a.add_argument("--first", action="store_true", help="with time: only the first place that is ready")
    a.add_argument("--fresh", action="store_true", help="render places again whose scene files changed")
    a.add_argument("--keep-frames", action="store_true", help="go on with old frames although scene files changed")
    a.add_argument("--save-frames", action="store_true", help="do not delete frames after encoding (20 GB per loop)")
    a.add_argument("--size"); a.add_argument("--samples", type=int); a.add_argument("--device", choices=("CPU", "METAL"))
    a.add_argument("--quality", default="final", choices=("draft", "final"))
    a.add_argument("--reserve-gb", type=float, default=15); a.add_argument("--memory-gb", type=float, default=round(memory_total() * .7, 1), help="restart Blender above this")
    a.add_argument("--workers", type=int, default=max(1, min(4, (os.cpu_count() or 2) - 2))); a.add_argument("--report", type=float, default=120, help="seconds between progress lines")
    args = a.parse_args()
    signal.signal(signal.SIGTERM, lambda *_: (_ for _ in ()).throw(KeyboardInterrupt()))
    signal.signal(signal.SIGHUP, signal.getsignal(signal.SIGTERM))
    try:
        run = Run(args)
        if args.command == "status":
            return status(run) or 0
        if args.command == "check":
            return check(run) or 0
        os.makedirs(WORK, exist_ok=True)
        lock = open(os.path.join(WORK, ".lock"), "w")
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise PrepError("another run is active") from None
        stay_awake()
        if args.command == "fetch":
            return fetch(run) or 0
        if args.command == "install":
            for s in run.ready:
                run.install(s)
            return 0
        if args.command == "time":
            if not run.ready:
                raise PrepError("no place is ready to render yet: each needs Locations/<place>/scene.py")
            for s in run.ready[:1] if args.first else run.ready:
                run.time_one(s)
            for s in run.ready:
                run.clips(s)
            run.estimate()
            return 0
        return render_all(run)
    except PrepError as e:
        say(f"STOPPED: {e}")
        return 1
    except KeyboardInterrupt:
        say("stopped. Run the same command again to go on; finished frames are kept.")
        return 130


if __name__ == "__main__":
    sys.exit(main())
