"""Renders, assembles, checks and installs the location clips. Run it again after any interruption: finished work is kept.

Tools/render_mac.sh [run|plan|time|status|install|check|fetch|packages|size] [--only SLUG ...] [--chapter PLACE/ID ...] [--hours N] [--base-only | --events-only] [--skip-event ID ...] [--keep-frames | --fresh]
Needs numpy and OpenImageIO, so it runs with Blender's own Python. Everything lives in cache/render/<slug>/.
"""
import argparse, collections, concurrent.futures as cf, fcntl, glob, json, os, re, shutil, signal, statistics, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402
import pack_common as pc  # noqa: E402
import pack_encode as enc  # noqa: E402
import pack_interp as interp  # noqa: E402
import pack_quality as quality  # noqa: E402
import pack_size as sizes  # noqa: E402
import prepare_scenes as scenes  # noqa: E402
from pack_common import PROJECT, Blocked, PrepError, human  # noqa: E402

BLENDER = "5.1.2"
MAC = sys.platform == "darwin"
WORK = os.path.abspath(os.environ.get("P992_WORK") or os.path.join(PROJECT, "cache", "render"))
LOOKS = 10                                                 # pictures of each finished video that are compared with what went in
TUNNELS = ("departure", "arrival")
sys.path.append(pc.PACKAGES)                               # after Blender's own packages, which win
PIECE = 900                                                # a long film is rendered and encoded in pieces of this many pictures, so that frames never fill the disk
PICKUP = 3                                                 # pictures at each end of a patch that must be the loop's own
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
    return subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=log, stderr=log, start_new_session=True, env=helper_env() if MAC else None)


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
        self.clip = os.path.basename(name)                # what the scene builds and Motion calls it
        self.home = os.path.join(WORK, slug)
        self.frames_dir, self.tmp = os.path.join(self.home, name, "frames"), os.path.join(self.home, name, "tmp")
        self.keep = os.path.join(self.home, "keep")
        self.track, self.sources = os.path.join(self.home, "track"), os.path.join(self.home, "sources.json")
        self.times = os.path.join(self.home, name, "times.jsonl")
        self.video = os.path.join(self.home, "pack", name + ".mp4")
        self.done_file = os.path.join(self.home, name, "done.json")

    @property
    def size(self):
        return self.run.size

    def plan(self, meta, scene):
        """Frames to render and the clip's length."""
        c = meta["clips"][self.clip]
        self.count, self.fps, self.meta = c["frames"], meta["render"]["fps"], meta
        self.frames = self.count
        self.wanted = c["render"] if self.run.args.interpolate and scene.get("interpolate", True) else list(range(self.count))
        return self

    def done(self):
        d = pc.read_json_or(self.done_file, None)
        return d if d and os.path.isfile(self.video) and os.path.getsize(self.video) == d["bytes"] else None

    def files(self, f):
        return [os.path.join(self.frames_dir, f"f{f:04d}.{e}") for e in ("png", "npz")]

    def ready(self, f):
        png, npz = self.files(f)
        return enc.check_png(png, *self.size) and os.path.isfile(npz)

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
        """Renders what is missing. If Blender ends early it is started again; two starts without progress give up."""
        for d in (self.frames_dir, self.keep, os.path.dirname(self.video)):
            os.makedirs(d, exist_ok=True)
        idle = 0
        while True:
            todo = [f for f in (self.wanted if frames is None else frames) if not self.ready(f)]
            if not todo:
                shutil.rmtree(self.tmp, ignore_errors=True)
                return
            if self.run.time_is_up():
                raise TimeUp()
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

    def extra(self):
        """What an event adds to the job."""
        return {}

    def _child(self, todo):
        s, scene = self.run.settings["render"], self.run.scene(self.slug)
        job = dict(scene=os.path.join(scenes.LOCATIONS_ROOT, self.slug, "scene.py"), clip=self.clip, track=self.track, quality=self.run.args.quality,
                   out=self.frames_dir, tmp=self.tmp, times=self.times, frames=todo, width=self.run.size[0], height=self.run.size[1], device=self.run.device,
                   samples=self.run.args.samples or scene.get("samples", s["samples_final"]), threshold=scene.get("threshold", s["adaptive_threshold_final"]),
                   parent=os.getpid(), sources=self.sources, memory_gb=self.run.args.memory_gb, period=self.count + 1)
        job["tier"] = self.run.args.tier
        job.update(self.extra())
        path = os.path.join(self.home, self.name, "job.json")
        pc.write_json(path, job)
        t0, high, told, start, warned = time.time(), 0, time.time(), len(self.events()), False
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
                    if not warned and (high >= 15 or any(e["event"] == "memory" for e in self.events()[start:])):
                        warned = True
                        say(f"WARNING {self.slug} {self.name}: the scene uses very much memory. Rendering goes on, but slower; close other programs. If macOS ends Blender, it is started again and finished frames are kept.")
                    if self.run.time_is_up():
                        raise TimeUp()
                    if time.time() - told > self.run.args.report:
                        told = time.time()
                        n, sec = sum(e["event"] == "frame" for e in self.events()[start:]), self.seconds()
                        say(f"{self.slug} {self.name}: {n} of {len(todo)} frames" + (f", {sec:.1f} s each, about {self.run.hours_left() + (0 if self.run.args.base_only else self.run.event_hours()[1]):.1f} h of rendering left in all" if sec else ", building the scene"))
            finally:
                stop(p)
        return {0: None}.get(rc, f"Blender ended with code {rc} after {time.time() - t0:.0f} s")

    # ---------- pictures between, video ----------
    def after_last(self):
        """(png, npz, shift) of the picture that follows the clip, or None. Needed when the last frame is not rendered."""
        text = self.meta["clips"][self.clip]["after_last"]
        if text is None:
            return None
        f = int(text.rsplit(" ", 1)[1])
        png, npz = os.path.join(self.keep, f"loop_{f:04d}.png"), os.path.join(self.keep, f"loop_{f:04d}.npz")
        if not (enc.check_png(png, *self.run.size) and os.path.isfile(npz)):
            loop = Clip(self.run, self.slug, "loop").plan(self.meta, self.run.scene(self.slug))
            loop.render([f])
            loop.save_joins([f])
        return png, npz, self.next_world(max(self.wanted), npz)

    def next_world(self, last, npz):
        """Moves the world of the picture after the clip's end to where this clip's own track says its camera would be."""
        path = os.path.join(self.track, self.clip + ".npz")
        with np.load(self.files(last)[1]) as d:
            origin = track_camera(path, last)[:3, 3] - d["cam"][:3, 3]
        there = track_camera(path, self.count)
        there[:3, 3] -= origin
        with np.load(npz) as d:
            return there @ np.linalg.inv(d["cam"])

    def save_joins(self, frames):
        """Loop frames that other clips need stay after the rest is deleted."""
        for f in frames:
            for src in self.files(f):
                dst = os.path.join(self.keep, f"loop_{f:04d}" + os.path.splitext(src)[1])
                shutil.copyfile(src, dst + ".new")
                os.replace(dst + ".new", dst)

    def pictures(self):
        """Jobs for picture(), in order."""
        have = set(self.wanted)
        tail = self.after_last() if self.count - 1 not in have else None
        jobs = []
        for f in range(self.count):
            if f in have:
                jobs.append((self.files(f)[0], None, f))
            else:
                a, b = f - 1, f + 1
                if a not in have or (b not in have and b != self.count):
                    raise PrepError(f"{self.name} frame {f} lacks a rendered neighbour")
                jobs.append((*self.files(a), *(tail if b == self.count else (*self.files(b), None)), self.run.size[0], None, f))
        return jobs

    def result(self):
        """What else to remember about the finished clip."""
        return {}

    def resolve(self):
        """Place for work on all rendered frames before they become a video, such as the temporal denoising and enlarging of Effects/render_cost*.
        It must leave files() at the full size, with depth and transforms that fit, and be safe to repeat. Nothing to do yet."""

    def sun(self):
        """Marks for the manifest from the rendered frames, without those that a straight line between their neighbours gives anyway."""
        marks, last = {}, None
        for n, f in enumerate(self.wanted):
            with np.load(self.files(f)[1]) as d:
                here = d["sun"].tolist() if "sun" in d.files else []
            if here:
                if last is None and n:
                    marks.setdefault(self.wanted[n - 1], [*here[:2], 0.])
                marks[f] = here
            elif last:
                marks[f] = [*last[:2], 0.]
            last = here or None
        if last:                                          # the clip's last picture may be an interpolated one
            marks.setdefault(self.count - 1, last)
        return thinned([(f, *marks[f]) for f in sorted(marks)])

    @property
    def depth_video(self):
        return self.video[:-4] + ".depth.mp4"

    def with_depth(self):
        return not self.run.args.no_depth

    def assemble(self):
        """Interpolates, encodes and checks. Starts over if interrupted; the rendered frames stay until the video has been verified.
        A video in which the compression could be seen is made again with more bits, twice at most."""
        self.resolve()
        t0, settings, sun = time.time(), self.encoding(), self.sun()
        for more in (1, 1.5, 1.5):
            settings = dict(settings, encode=enc.rates(settings["encode"], more))
            jobs, depth, seen = self.encode_once(settings)
            bad = quality.problems(seen, settings["encode"]["quality_limits"])
            if not bad:
                break
            say(f"{self.slug} {self.name}: at {settings['encode']['bitrate_mbps']:g} Mb/s the video " + "; ".join(bad))
        if bad:
            say(f"WARNING {self.slug} {self.name}: still so at the highest rate. The clip is kept; look at it closely.")
        self.keep_video(jobs, t0, dict(depth=depth, sun=sun, quality=seen, mbps=settings["encode"]["bitrate_mbps"], visible=bad))

    def encode_once(self, settings):
        """Writes the video under a temporary name and the depth beside it. Returns the jobs, the depth file's size and the figures."""
        jobs, size = self.pictures(), self.cut()[2:]
        part, small = self.video[:-4] + ".part.mp4", enc.depth_size(*size) if self.with_depth() else None
        looks, before = {self.frames * (2 * n + 1) // (2 * LOOKS) for n in range(LOOKS)}, {}
        self.run.check_disk()
        with open(os.path.join(self.home, self.name, "encode.log"), "w") as log:
            e = enc.Encoder(self.run.tools, settings, self.fps, *size, part, log)
            deep, thin = None, dict(settings, encode=dict(settings["encode"], bitrate_mbps=3, maxrate_mbps=4, bufsize_mbit=6))
            try:
                if small:
                    deep = enc.Encoder(self.run.tools, thin, self.fps, *small, self.depth_video + ".part.mp4", log)
                with cf.ProcessPoolExecutor(self.run.args.workers) as pool:
                    queue, it, n = collections.deque(), iter(jobs), -1
                    try:
                        while True:
                            while len(queue) < 2 * self.run.args.workers and (j := next(it, None)) is not None:
                                queue.append((n := n + 1, pool.submit(picture, j, n in looks, small)))
                            if not queue:
                                break
                            at, fut = queue.popleft()
                            data, luma, metres = fut.result()
                            e.write(data)
                            if luma is not None:
                                before[at] = luma
                            if deep:
                                deep.write(metres)
                    except BadFrame as x:
                        pool.shutdown(cancel_futures=True)
                        raise x
                e.finish()
                if deep:
                    deep.finish()
            finally:
                e.abort()
                if deep:
                    deep.abort()
        enc.verify(self.run.tools, part, settings, self.fps, self.frames, *size)
        if small:
            enc.verify(self.run.tools, self.depth_video + ".part.mp4", settings, self.fps, self.frames, *small)
        seen = quality.summary([quality.compare(a, next(enc.decode(self.run.tools, part, n, 1, *size))[0]) for n, a in sorted(before.items())])
        return jobs, dict(bytes=os.path.getsize(self.depth_video + ".part.mp4"), size=list(small)) if small else None, seen

    def keep_video(self, jobs, t0, more):
        if more["depth"]:
            os.replace(self.depth_video + ".part.mp4", self.depth_video)
        os.replace(self.video[:-4] + ".part.mp4", self.video)
        pc.fsync_dir(os.path.dirname(self.video))
        if self.name == "loop":
            joins = {int(c["after_last"].rsplit(" ", 1)[1]) for c in self.meta["clips"].values() if c["after_last"]}
            self.save_joins([f for f in joins if f in self.wanted])
        times = [e for e in self.events() if e["event"] == "frame"]
        pc.write_json(self.done_file, dict(bytes=os.path.getsize(self.video), size=list(self.run.size), frames=self.frames, rendered=len(self.wanted), interpolated=sum(len(j) > 3 for j in jobs), **self.result(), **more, assemble_seconds=round(time.time() - t0, 1),
                                           frame_seconds=self.seconds(), peak_gb=max((x["peak_gb"] for x in times), default=None)))
        if not self.run.args.save_frames:
            shutil.rmtree(self.frames_dir)
        say(f"{self.slug} {self.name}: {self.frames} pictures ({sum(len(j) <= 3 for j in jobs)} rendered, {sum(len(j) > 3 for j in jobs)} interpolated) assembled and checked in {time.time() - t0:.0f} s; {more['mbps']:g} Mb/s, PSNR {more['quality']['psnr']:.1f} dB, fine structure {100 * more['quality']['detail']:.0f} %")

    def encoding(self):
        return self.run.settings

    def cut(self):
        """x, y, width and height of the part of the rendered picture that goes into the video."""
        return (0, 0, *self.size)

    def finish(self):
        for _ in range(3):
            try:
                self.make()
                return self.assemble()
            except BadFrame as x:
                say(f"{self.slug} {self.name}: {x} is damaged and will be rendered again")
                for p in glob.glob(glob.escape(str(x)[:-4]) + ".*"):
                    os.remove(p)
        raise PrepError(f"{self.slug} {self.name}: frames keep being damaged; check the disk")

    def make(self):
        self.render()


class Event(Clip):
    """Shared by both forms. An event is rendered after its base loop is finished and is compared with the loop's own video."""

    def __init__(self, run, slug, spec, base):
        super().__init__(run, slug, "events/" + spec["id"])
        self.spec, self.base, self.why = spec, base, None
        self.folder = os.path.join(self.home, self.name)
        self.sources, self.lap = os.path.join(self.folder, "sources.json"), base[spec.get("chapter", "loop")].count
        self.loop = base[spec.get("chapter", "loop")]
        self.want = pc.digest(dict({k: spec.get(k) for k in pc.PICTURE_KEYS}, rect=spec.get("rect") if spec["form"] == "patch" else None, feather=spec.get("feather")))

    def prepare(self):
        """Drops old work that no longer fits the declaration and refuses files that changed under it. Cheap when nothing changed."""
        os.makedirs(self.folder, exist_ok=True)
        old = pc.read_json_or(self.sources, None)
        gone = [os.path.basename(p) for p, h in (old or {}).get("files", {}).items() if not os.path.isfile(p) or pc.sha256_file(p) != h]
        if old and gone and glob.glob(glob.escape(self.folder) + "/frames/*.png") + glob.glob(glob.escape(self.done_file)) and not self.run.args.fresh:
            if not self.run.args.keep_frames:
                raise PrepError(f"{self.slug} {self.name}: changed since it was rendered: {', '.join(gone[:6])}. Add --fresh to render it again or --keep-frames to keep it.")
            old, gone = dict(old, files={p: pc.sha256_file(p) for p in old["files"] if os.path.isfile(p)}), []
            pc.write_json(self.sources, old)
        if not old or old["event"] != self.want or old["look"] != self.run.look() or gone:
            shutil.rmtree(self.folder)
            os.makedirs(self.folder)
            files = [os.path.join(scenes.LOCATIONS_ROOT, self.slug, "scene.py")]
            pc.write_json(self.sources, dict(event=self.want, look=self.run.look(), files={p: pc.sha256_file(p) for p in files}))

    def loop_mark(self):
        d = self.loop.done()
        return pc.digest(d) if d else None

    def done(self):
        d = super().done()
        return d if d and d.get("event") == self.want and d.get("loop") == self.loop_mark() else None

    def result(self):
        return dict(event=self.want, loop=self.loop_mark(), look=self.checked)

    def grid(self):
        """Side of the squares in which pictures are compared: large enough to average render and video noise away."""
        return 8 if self.run.size[0] >= 1000 else 4

    def differences(self, jobs, loop_frames, window):
        """{frame: map of squares that differ from the loop's video} for picture jobs and the loop frames beside them."""
        want, mine = collections.defaultdict(list), {}
        for j, f in zip(jobs, loop_frames):
            want[f % self.lap].append(j[-1])
        with cf.ProcessPoolExecutor(self.run.args.workers) as pool:
            for j, a in zip(jobs, pool.map(measured, [(j, self.grid()) for j in jobs])):
                mine[j[-1]] = a
        out, todo = {}, sorted(want)
        while todo:                                       # one decoder start for each run of consecutive frames
            n = next((i for i in range(1, len(todo)) if todo[i] != todo[0] + i), len(todo))
            for f, (y, c) in zip(todo[:n], enc.decode(self.run.tools, self.loop.video, todo[0], n, *self.run.size)):
                there = squares(y, c, window, self.grid())
                for k in want[f]:
                    out[k] = changed(mine[k], there)
            todo = todo[n:]
        return out


def squares(y, c, window, n):
    """Mean of luma and both chroma channels over n x n pixels of a cut-out, smoothed over 3 x 3 squares."""
    x0, y0, w, h = window
    y, c = y[y0:y0 + h, x0:x0 + w], c[y0 // 2:(y0 + h) // 2, x0 // 2:(x0 + w) // 2]
    h, w = h // n, w // n
    a = np.stack([y[:h * n, :w * n].reshape(h, n, w, n).mean((1, 3)), *(c[:h * n // 2, :w * n // 2, k].reshape(h, n // 2, w, n // 2).mean((1, 3)) for k in (0, 1))], -1)
    a = np.pad(a, ((1, 1), (1, 1), (0, 0)), "edge")
    return sum(a[i:i + h, j:j + w] for i in range(3) for j in range(3)) / 9


def changed(a, b, limit=9.):
    """Squares that differ by more than about 1 % of the brightness range (10-bit code values). Below that a feathered edge cannot be seen."""
    return np.abs(a - b).max(-1) > limit


def measured(job):
    """In a worker process: the squares of one of the event's pictures as the encoder would get it."""
    j, n = job
    rgb = finished(j)
    h, w, _ = rgb.shape
    return squares(*enc.split(enc.p010(rgb, j[-1]), w, h), (0, 0, w, h), n)


class Patch(Event):
    """A rectangle of the loop's own frames, rendered again with the event in place."""

    def __init__(self, *a):
        super().__init__(*a)
        loop = self.loop
        self.clip, self.track, self.meta, self.fps, self.count = loop.clip, loop.track, loop.meta, loop.fps, loop.count
        self.f0, self.f1 = self.spec["f0"], self.spec["f1"]
        if isinstance(loop, Chapter) and self.f1 > self.count:
            raise PrepError(f"{self.slug} {self.spec['id']}: runs past the end of {loop.name}, which has {self.count} frames")
        self.frames, self.have = self.f1 - self.f0, set(f for f in loop.wanted if f < loop.count)
        self.wanted = self.needed(range(self.f0, self.f1))
        self.load()

    def load(self):
        """The rectangle may have been widened by an earlier run."""
        a = pc.read_json_or(os.path.join(self.folder, "area.json"), None)
        if a and a["event"] == self.want:
            self.rect, self.window, self.tries = a["rect"], a["window"], a["tries"]
        else:
            self.set_area(pc.picture_rect(self.spec["rect"], *self.run.size), 0)

    def set_area(self, box, tries):
        W, H = self.run.size
        lo, hi = lambda v, n: max(0, int(v // n) * n), lambda v, n, top: min(top, int(-(-v // n)) * n)
        x0, y0, x1, y1 = lo(box[0], 2), lo(box[1], 2), hi(box[2], 2, W), hi(box[3], 2, H)
        if x1 - x0 < 64:                                  # x265 crashes on pictures smaller than one of its blocks; only tiny tests get here
            x0 = min(x0, W - 64); x1 = x0 + 64
        if y1 - y0 < 64:
            y0 = min(y0, H - 64); y1 = y0 + 64
        m = 96 * self.run.scale                        # surroundings: seen by the denoiser and by the pictures between, and used to notice what sticks out
        u0, v0, u1, v1 = lo(x0 - m, 8), lo(y0 - m, 8), hi(x1 + m, 8, W), hi(y1 + m, 8, H)
        self.rect, self.window, self.tries = [x0, y0, x1 - x0, y1 - y0], [u0, v0, u1 - u0, v1 - v0], tries

    @property
    def feather(self):
        return min(max(2, round(self.spec["feather"] * self.run.scale)), min(self.rect[2:]) // 2)

    @property
    def size(self):
        return tuple(self.window[2:])

    def extra(self):
        return dict(window=self.window, events=[self.spec["id"]], period=self.count)

    def needed(self, frames):
        """Rendered frames behind these pictures: the loop's own pattern, so that both are made the same way."""
        out = set()
        for f in frames:
            out |= {f} if f % self.count in self.have else {f - 1, f + 1}
        return sorted(out)

    def cut(self):
        return (self.rect[0] - self.window[0], self.rect[1] - self.window[1], *self.rect[2:])

    def encoding(self):
        """The loop's quality for a smaller picture: bits by area, with a floor."""
        e, share = self.run.settings["encode"], self.rect[2] * self.rect[3] / (self.run.size[0] * self.run.size[1])
        return dict(self.run.settings, encode=enc.rates(e, min(1, max(1.5 * share, .06))))

    def with_depth(self):
        return False                                      # the app takes depth from the loop under it

    def sun(self):
        return []

    def job(self, f, cut=None):
        if f % self.count in self.have:
            return (self.files(f)[0], cut, f)
        a, b = f - 1, f + 1
        shift = self.next_world(a, self.files(b)[1]) if a < self.count <= b else None
        return (*self.files(a), *self.files(b), shift, self.run.size[0], cut, f)

    def pictures(self):
        return [self.job(f, self.cut()) for f in range(self.f0, self.f1)]

    def make(self):
        """Cheap test first (both ends and three frames in the middle), then the rest, then every frame is checked."""
        middle = [self.f0 + self.frames * n // 4 for n in (1, 2, 3)]
        probe = sorted({*range(self.f0, self.f0 + PICKUP), *middle, *range(self.f1 - PICKUP, self.f1)})
        while True:
            for frames in (probe, range(self.f0, self.f1)):
                self.render(self.needed(frames))
                box, ends, self.checked = self.compare(frames)
                if ends:
                    raise PrepError(f"{self.slug} {self.spec['id']}: loop frame {', '.join(map(str, ends))} already differs from the loop. The first and last {PICKUP} frames must show nothing of the event, "
                                    "not even its light; start it later or end it sooner.")
                if box:
                    break
            else:
                if not self.checked["seen"]:
                    raise PrepError(f"{self.slug} {self.spec['id']}: nothing differs from the loop in any frame, so the event is not visible in its rectangle")
                return
            self.widen(box)

    def compare(self, frames):
        """(box that would hold everything that differs, or None if the rectangle is enough; end frames that differ; figures)."""
        n, (x, y, w, h), (u, v, _, _), k = self.grid(), self.rect, self.window, self.feather
        maps = self.differences([self.job(f) for f in frames], frames, self.window)
        rows, cols = next(iter(maps.values())).shape
        cx, cy = (np.arange(cols) + .5) * n + u, ((np.arange(rows) + .5) * n + v)[:, None]
        near = max(n, 16 * self.run.scale)   # right at the edge of what was rendered nothing can be compared
        W, H = self.run.size
        valid = (cx > (u + near if u else 0)) & (cx < (u + cols * n - near if u + cols * n < W else W)) & (cy > (v + near if v else 0)) & (cy < (v + rows * n - near if v + rows * n < H else H))
        inside = (cx > x) & (cx < x + w) & (cy > y) & (cy < y + h)
        # At the picture's own border there is nothing to blend with, so no band either.
        l, t, r, b = x + k if x else 0, y + k if y else 0, x + w - k if x + w < W else W, y + h - k if y + h < H else H
        core = (cx > l) & (cx < r) & (cy > t) & (cy < b)
        ends = [f for f in frames if (f < self.f0 + PICKUP or f >= self.f1 - PICKUP) and (maps[f] & inside).any()]
        every = np.any(list(maps.values()), 0) & valid
        figures = dict(seen=bool((every & core).any()), frames=len(maps), rect=self.rect, widened=self.tries)
        if ends or not (every & ~core).any():
            return None, ends, figures
        j, i = np.nonzero(every)
        pad = k + 2 * n
        return [min(x, i.min() * n + u - pad), min(y, j.min() * n + v - pad), max(x + w, (i.max() + 1) * n + u + pad), max(y + h, (j.max() + 1) * n + v + pad)], [], figures

    def widen(self, box):
        """A larger rectangle. What was rendered is kept when it still covers the new surroundings, otherwise the frames are made again."""
        old = self.window
        if self.tries >= 3:
            raise PrepError(f"{self.slug} {self.spec['id']}: still reaches the edge of its rectangle after widening it three times (now {self.rect}). Its light or shadow may fall on the whole picture: "
                            "make it a branch event or weaken that light.")
        self.set_area(box, self.tries + 1)
        W, H = self.run.size
        if self.rect[2] * self.rect[3] > .7 * W * H:
            raise PrepError(f"{self.slug} {self.spec['id']}: would need {100 * self.rect[2] * self.rect[3] / W / H:.0f} % of the picture; declare it as a branch event")
        k, (x, y, w, h) = self.run.scale, self.rect       # said in the scene's own pixels
        say(f"{self.slug} {self.name}: reaches beyond its rectangle, widened to {[round(q) for q in ((x - W / 2) / k + pc.PICTURE[0] / 2, (y - H / 2) / k + pc.PICTURE[1] / 2, w / k, h / k)]}")
        if self.window != old:
            shutil.rmtree(self.frames_dir, ignore_errors=True)
        pc.write_json(os.path.join(self.folder, "area.json"), dict(event=self.want, rect=self.rect, window=self.window, tries=self.tries))

    def cost(self):
        """Share of a whole frame's time, before one has been measured: the area, plus building and denoising that do not shrink."""
        return .15 + .85 * self.size[0] * self.size[1] / (self.run.size[0] * self.run.size[1])


class Branch(Event):
    """A whole-picture clip that leaves the loop at one frame and is back on it at another."""

    def __init__(self, *a):
        super().__init__(*a)
        self.track, self.count, self.fps = os.path.join(self.folder, "track"), self.spec["frames"], self.loop.fps
        self.frames = self.count

    def prepare(self):
        super().prepare()
        base = self.loop.track
        meta = pc.read_json_or(os.path.join(self.track, "track.json"), None)
        if not meta or self.clip not in meta["clips"] or not os.path.isfile(os.path.join(self.track, self.clip + ".npz")):
            shutil.rmtree(self.track, ignore_errors=True)
            meta = scenes.event_track(self.slug, dict(self.spec), base, self.track)
        self.plan(meta, self.run.scene(self.slug))
        a, n, still = self.spec["exitFrame"], self.count, stops(base, self.lap)
        if any(a < q["end"] + t and q["start"] + t < a + n for q in still for t in (0, self.lap)):
            raise PrepError(f"{self.slug} {self.spec['id']}: would replace a stop of the loop")

    def extra(self):
        return dict(events=[self.spec["id"]])

    def make(self):
        """Both joins first: the clip's first and last picture against the loop's, then the rest."""
        ends = [0, self.count - 1]
        need = {0, max(f for f in self.wanted), *(f for f in (self.count - 2, self.count - 1) if f in self.wanted)}
        self.render(sorted(need))
        have, tail = set(self.wanted), None
        jobs = [(self.files(0)[0], None, 0)]
        if ends[1] in have:
            jobs.append((self.files(ends[1])[0], None, ends[1]))
        else:
            tail = self.after_last()
            jobs.append((*self.files(ends[1] - 1), *tail, self.run.size[0], None, ends[1]))
        a = self.spec["exitFrame"]
        maps = self.differences(jobs, [a, a + ends[1]], (0, 0, *self.run.size))
        self.checked = {name: round(float(maps[f].mean()), 4) for name, f in (("exit", 0), ("rejoin", ends[1]))}
        for name, part in self.checked.items():
            if part > .02:
                raise PrepError(f"{self.slug} {self.spec['id']}: {100 * part:.0f} % of the picture at the {name} differs from the loop. Traffic, lights and weather must follow loop frame "
                                f"exitFrame + f there, and nothing of the event may be in view.")
        self.render()

    def cost(self):
        return 1.


class BadFrame(Exception):
    pass


class TimeUp(Exception):
    """The hours the person gave are over. Everything finished is kept."""


class Chapter(Clip):
    """One film of a place with a route: a chapter, a bridge, or one of its two tunnel clips.

    A route is filmed over weeks while work on later stretches goes on, so every film keeps its own copy of its track and its own list of
    sources. A finished film is never thrown away by itself; whether it still joins its neighbour is measured, not assumed."""

    def __init__(self, run, slug, name, meta, track):
        super().__init__(run, slug, name)
        self.folder, self.common = os.path.join(self.home, name), track
        self.track, self.sources, self.keep = (os.path.join(self.folder, x) for x in ("track", "sources.json", "keep"))
        self.info, self.route_meta, self.outdated = meta["clips"][name], meta, []
        self.kind = self.info.get("kind", name)
        self.prepare()

    def prepare(self):
        """Takes over the track as it is now, unless work on this film has begun with an older one."""
        new, old = track_digest(os.path.join(self.common, self.name + ".npz"), self.info), pc.read_json_or(self.sources, None)
        if old:
            old["files"] = {p: h for p, h in old["files"].items()}
            self.outdated = [os.path.basename(p) for p, h in old["files"].items() if not os.path.isfile(p) or pc.sha256_file(p) != h]
            self.outdated += ["its stretch of the route"] if old["track"] != new else []
            self.outdated += ["picture settings"] if old["look"] != self.run.look() else []
        begun, again = self.begun(), self.run.args.fresh and self.run.asked(self.slug, self.name, named=True)
        if old and self.outdated and begun and not again and not self.done() and not self.run.args.keep_frames:
            raise PrepError(f"{self.slug} {self.name}: changed since its frames were rendered: {', '.join(self.outdated[:6])}. Add --chapter {self.slug}/{self.name} --fresh to film it again, or --keep-frames to go on.")
        if old and old["look"]["size"] != list(self.run.size) and begun and not again:
            raise PrepError(f"{self.slug} {self.name}: rendered at {'x'.join(map(str, old['look']['size']))}, not at the size now set. Pictures of two sizes are never mixed. Go back with Tools/render_mac.sh size --size ..., "
                            f"or film it again with --chapter {self.slug}/{self.name} --fresh")
        if not old or again and self.outdated or not begun and self.outdated or not os.path.isfile(os.path.join(self.track, "track.json")):
            shutil.rmtree(self.folder, ignore_errors=True)
            os.makedirs(self.track)
            shutil.copyfile(os.path.join(self.common, self.name + ".npz"), os.path.join(self.track, self.name + ".npz"))
            pc.write_json(os.path.join(self.track, "track.json"), self.route_meta)
            scene = os.path.join(scenes.LOCATIONS_ROOT, self.slug, "scene.py")
            pc.write_json(self.sources, dict(look=self.run.look(), track=new, files={scene: pc.sha256_file(scene)}))
            self.outdated = []
        meta = pc.read_json(os.path.join(self.track, "track.json"))
        self.info = meta["clips"][self.name]
        self.plan(meta, self.run.scene(self.slug))
        # One picture more: what follows the film. It must be the next film's first, and the last interpolated picture needs it.
        self.after = [] if self.name == "departure" else [self.count]
        self.wanted = sorted({*self.wanted, *self.after, *([self.count - 1] if not self.after else [])})
        self.pieces = [Piece(self, n, a, min(self.count, a + PIECE)) for n, a in enumerate(range(0, self.count, PIECE))]
        if len(self.pieces) > 1 and self.pieces[-1].frames < 60:                                   # too short for an encoder's rate control
            last = self.pieces.pop()
            self.pieces[-1] = Piece(self, len(self.pieces) - 1, self.pieces[-1].first, last.end)

    def begun(self):
        return os.path.exists(self.done_file) or any(glob.glob(os.path.join(glob.escape(self.folder), *x)) for x in (("frames", "*.png"), ("parts", "*.json")))

    def extra(self):
        return dict(route=os.path.join(scenes.LOCATIONS_ROOT, self.slug, self.run.scene(self.slug)["chapters"]))

    def missing(self):
        if self.done():
            return []
        try:
            there = {int(x[1:-4]) for x in os.listdir(self.frames_dir) if re.fullmatch(r"f\d+\.png", x)}
        except OSError:
            there = set()
        ready = [(p.first, p.end) for p in self.pieces if p.done()]
        marks = {f for p in self.pieces if p.done() for f in self.after if self.mark("next")}
        return [f for f in self.wanted if f not in there and f not in marks and not any(a <= f < b for a, b in ready)]

    def mark(self, which):
        """Small map of a picture at an end of the film, for comparing with the neighbour's."""
        try:
            with np.load(os.path.join(self.keep, which + ".npz")) as d:
                return d["squares"]
        except (OSError, ValueError, KeyError):
            return None

    def finish(self):
        os.makedirs(os.path.join(self.folder, "parts"), exist_ok=True)
        os.makedirs(self.keep, exist_ok=True)
        t0 = time.time()
        for p in self.pieces:
            if not p.done():
                p.finish()
                if len(self.pieces) > 1:
                    say(f"{self.slug} {self.name}: piece {p.number + 1} of {len(self.pieces)} is ready")
        done, (w, h) = [p.done() for p in self.pieces], self.run.size
        os.makedirs(os.path.dirname(self.video), exist_ok=True)
        depth = all(d["depth"] for d in done)
        with open(os.path.join(self.folder, "encode.log"), "a") as log:
            for ending, size in ((".mp4", (w, h)), (".depth.mp4", enc.depth_size(w, h))) if depth else ((".mp4", (w, h)),):
                part = self.video[:-4] + ending[:-4] + ".part.mp4"
                enc.join(self.run.tools, [p.video[:-4] + ending for p in self.pieces], part, self.fps, log)
                enc.verify(self.run.tools, part, self.run.settings, self.fps, self.count, *size)
                os.replace(part, self.video[:-4] + ending)
        pc.fsync_dir(os.path.dirname(self.video))
        times = [e for e in self.events() if e["event"] == "frame"]
        worst = min((d["quality"] for d in done), key=lambda q: q["psnr"])
        pc.write_json(self.done_file, dict(
            bytes=os.path.getsize(self.video), size=[w, h], frames=self.count, rendered=sum(d["rendered"] for d in done), interpolated=sum(d["interpolated"] for d in done),
            depth=dict(bytes=os.path.getsize(self.depth_video), size=done[0]["depth"]["size"]) if depth else None, sun=[m for d in done for m in d["sun"]], quality=worst,
            mbps=max(d["mbps"] for d in done), visible=[v for d in done for v in d["visible"]], assemble_seconds=round(sum(d["assemble_seconds"] for d in done) + time.time() - t0, 1),
            frame_seconds=self.seconds(), peak_gb=max((x["peak_gb"] for x in times), default=None)))
        shutil.rmtree(os.path.join(self.folder, "parts"))
        if not self.run.args.save_frames:
            shutil.rmtree(self.frames_dir, ignore_errors=True)
        say(f"{self.slug} {self.name}: finished, {self.count} pictures, {self.count / self.fps / 60:.1f} min")

    def follows(self, other, at=0):
        """Why the picture `other` shows at frame `at` does not continue this film exactly, or None when it does."""
        a, b = self.mark("next"), other.mark("first" if at == 0 else "enter")
        if a is None or b is None or a.shape != b.shape:
            return "the pictures at the joint were not kept"
        gap, channel = track_gap(self, other, at)
        if gap > .004:
            return f"the drive does not go on ({channel} differs by {gap:.3g}); one of the two was filmed with an older route"
        share = float(changed(a, b).mean())
        return f"{100 * share:.0f} % of the picture differs at the joint" if share > .02 else None


class Piece(Clip):
    """Up to 30 s of a longer film, encoded as soon as its frames are there, so that they can be deleted."""

    def __init__(self, whole, number, first, end):
        super().__init__(whole.run, whole.slug, whole.name)
        self.whole, self.number, self.first, self.end, self.frames = whole, number, first, end, end - first
        self.track, self.sources, self.meta, self.fps, self.count = whole.track, whole.sources, whole.meta, whole.fps, whole.count
        have = set(whole.wanted)
        self.have = have
        need = {f for f in have if first <= f < end}
        need |= {end} if end - 1 not in have or end == whole.count and whole.after else set()       # the picture behind the piece
        self.wanted = sorted(need)
        self.video = os.path.join(whole.folder, "parts", f"{number:03d}.mp4")
        self.done_file = self.video[:-4] + ".json"

    def extra(self):
        return self.whole.extra()

    def sun(self):
        keep, self.wanted = self.wanted, [f for f in self.wanted if f < self.end]
        try:
            return [m for m in super().sun() if m["frame"] < self.end]
        finally:
            self.wanted = keep

    def pictures(self):
        jobs = []
        for f in range(self.first, self.end):
            jobs.append((self.files(f)[0], None, f) if f in self.have else (*self.files(f - 1), *self.files(f + 1), None, self.run.size[0], None, f))
        return jobs

    def keep_video(self, jobs, t0, more):
        w, h = self.run.size
        enter = self.whole.info.get("arrival_frame")
        for name, f in (("first", 0), ("next", self.count), ("enter", enter)):
            if f is not None and (self.first <= f < self.end or f == self.end == self.count) and os.path.isfile(self.files(f)[0]):
                path = os.path.join(self.whole.keep, name + ".npz")
                y, c = enc.split(enc.p010(load_png(self.files(f)[0]), f), w, h)
                with open(path + ".new", "wb") as out:
                    np.savez_compressed(out, squares=squares(y, c, (0, 0, w, h), 8 if w >= 1000 else 4))
                os.replace(path + ".new", path)
        if more["depth"]:
            os.replace(self.depth_video + ".part.mp4", self.depth_video)
        os.replace(self.video[:-4] + ".part.mp4", self.video)
        pc.fsync_dir(os.path.dirname(self.video))
        mixed = sum(len(j) > 3 for j in jobs)
        pc.write_json(self.done_file, dict(bytes=os.path.getsize(self.video), rendered=len(jobs) - mixed, interpolated=mixed, assemble_seconds=round(time.time() - t0, 1), **more))
        if not self.run.args.save_frames:                 # the next piece may still need the picture at the border
            for p in glob.glob(os.path.join(glob.escape(self.frames_dir), "f*.*")):
                if int(re.match(r"f(\d+)", os.path.basename(p))[1]) < self.end:
                    os.remove(p)


def track_digest(path, info):
    """Of the numbers, not of the file: a zip archive also holds the time."""
    import hashlib
    d = hashlib.sha256(json.dumps({k: v for k, v in info.items() if k not in ("priority", "title", "order", "joins_next", "joins_departure", "arrival_frame", "joins")}, sort_keys=True).encode())
    with np.load(path) as z:
        for k in sorted(z.files):
            d.update(k.encode() + np.round(z[k], 5).tobytes())
    return d.hexdigest()


def track_gap(a, b, at=0):
    """(largest difference, channel) between the frame after clip `a` and frame `at` of clip `b`, from the tracks they were filmed with."""
    worst = (0., "")
    with np.load(os.path.join(a.track, a.clip + ".npz")) as x, np.load(os.path.join(b.track, b.clip + ".npz")) as y:
        for f in (-1, 0, 1):
            i, j = (int(np.argmin(np.abs(q["frame"] - n))) for q, n in ((x, a.count + f), (y, at + f)))
            for k in x.files:
                if k not in ("frame", "s", "rpm", "gear"):
                    d = float(x[k][i] - y[k][j])
                    d = (d + np.pi) % (2 * np.pi) - np.pi if "spin" in k or k in ("yaw", "cam_yaw") else d
                    worst = max(worst, (abs(d), k))
    return worst


def track_camera(path, frame):
    """World matrix of Motion's chase camera, as Motion/apply.py sets it."""
    with np.load(path) as d:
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


def finished(job, depth=False):
    """One picture, read or interpolated: (png, cut, frame) or (png, npz, png, npz, shift, full width, cut, frame). With `depth` also metres, uncut."""
    metres = None
    if len(job) == 3:
        rgb = load_png(job[0])
        if depth:
            metres = load_frame(job[0], job[0][:-4] + ".npz").z
    else:
        a, an, b, bn, shift, full, _, _ = job
        rgb = interp.between(load_frame(a, an), load_frame(b, bn, shift), full=full, depth=depth)
        if depth:
            rgb, metres = rgb
    if job[-2] is not None:
        x, y, w, h = job[-2]
        rgb = rgb[y:y + h, x:x + w]
    return (rgb, metres) if depth else rgb


def picture(job, look=False, small=None):
    """In a worker process: one finished 10-bit picture, its exact luma if it will be compared later, and its depth picture of size `small`."""
    rgb, metres = finished(job, True) if small else (finished(job), None)
    return enc.p010(rgb, job[-1]), enc.luma(rgb) if look else None, enc.depth_p010(metres, *small) if small else None


def thinned(marks):
    """Drops sun marks that interpolation between the ones kept gives within a pixel or two and 2 % of strength."""
    keep, i = marks[:1], 0
    for j in range(2, len(marks)):
        a, b = marks[i], marks[j]
        if any(abs(a[c] + (b[c] - a[c]) * (q[0] - a[0]) / (b[0] - a[0]) - q[c]) > (.02 if c == 3 else .0006) for q in marks[i + 1:j] for c in (1, 2, 3)):
            i = j - 1
            keep.append(marks[i])
    return [dict(frame=int(f), x=round(x, 4), y=round(y, 4), strength=round(s, 3)) for f, x, y, s in keep + marks[max(1, i + 1):][-1:]]


def stops(track, count, clip="loop"):
    """Stretches of the loop or chapter in which the car stands, from its track."""
    with np.load(os.path.join(track, clip + ".npz")) as d:
        still = np.interp(np.arange(count), d["frame"], d["v"]) < .01
    edge = np.flatnonzero(np.diff(np.concatenate([[False], still, [False]]).astype(int)))
    return [dict(start=int(a), end=int(b)) for a, b in zip(edge[::2], edge[1::2])]


# ---------- the whole run ----------
class Run:
    def __init__(self, args):
        self.args, s = args, enc.settings()
        self.size = sizes.parse(args.size) if args.size else sizes.saved(WORK) or (s["render"]["width"], s["render"]["height"])
        self.settings, self.scale = enc.sized(s, *self.size), pc.picture_scale(*self.size)
        self.device = args.device or ("METAL" if MAC else "CPU")
        self.tools, self._scenes, self._clips, self._events, self.refused, self.waiting = None, {}, {}, {}, {}, {}
        self.slugs = [s for s in pc.LOCATIONS if not args.only or s in args.only]
        self.told = set()
        self.ready, self.until = [], time.time() + args.hours * 3600 if args.hours else None
        for s in self.slugs:
            scene, bad = scenes.read_scene(s)
            if bad:
                say(f"{s}: skipped, " + "; ".join(bad))
            else:
                self._scenes[s] = scene
                self.ready.append(s)

    def scene(self, slug):
        return self._scenes[slug]

    def time_is_up(self):
        return self.until is not None and time.time() >= self.until

    def asked(self, slug, name, named=False):
        """Whether this film is wanted: all are when none is named. `named`: only when it was named."""
        if not self.args.chapter:
            return not named
        return any(q in (name, f"{slug}/{name}") for q in self.args.chapter)

    def check_disk(self):
        os.makedirs(WORK, exist_ok=True)
        free = shutil.disk_usage(WORK).free
        if free < self.args.reserve_gb * 1e9:
            raise Blocked(f"only {human(free)} are free and {self.args.reserve_gb:g} GB must stay free. Make room, then run the same command again; nothing is lost.")

    def look(self):
        """Settings that must stay the same within a clip."""
        return dict(size=list(self.size), samples=self.args.samples, quality=self.args.quality, tier=self.args.tier, interpolate=self.args.interpolate)

    def clips(self, slug):
        """Checks for changed sources, then makes the track once."""
        if slug in self._clips:
            return self._clips[slug]
        if "route" in self.scene(slug):
            self._clips[slug] = self.route(slug)
            return self._clips[slug]
        home = os.path.join(WORK, slug)
        os.makedirs(home, exist_ok=True)
        state, track = os.path.join(home, "sources.json"), os.path.join(home, "track")
        old = pc.read_json_or(state, None)               # the files this place really used, noted by pack_render.py
        started = [k for k in pc.BASE_KINDS if glob.glob(os.path.join(glob.escape(home), k, "frames", "*.png")) or os.path.exists(os.path.join(home, k, "done.json"))]
        changed = [os.path.basename(p) for p, h in old["files"].items() if not os.path.isfile(p) or pc.sha256_file(p) != h] if old else []
        if old and old["look"] != self.look():
            changed.append("picture settings")
        if old and old["look"]["size"] != list(self.size) and started and not self.args.fresh:
            a, b = ("x".join(map(str, q)) for q in (old["look"]["size"], self.size))
            raise PrepError(f"{slug}: rendered at {a}, but the size is now {b}. Pictures of two sizes are never mixed. Add --fresh to render this place again at {b}, "
                            f"or go back: Tools/render_mac.sh size --size {a}")
        if changed and started and not self.args.fresh:
            if not self.args.keep_frames:
                raise PrepError(f"{slug}: changed since its frames were rendered: {', '.join(changed[:6])}. Add --fresh to render this place again, "
                                "or --keep-frames to go on and accept a possible jump in the picture.")
        if changed and (self.args.fresh or not started):
            for k in (*pc.BASE_KINDS, "keep", "track", "events"):
                shutil.rmtree(os.path.join(home, k), ignore_errors=True)
        if changed or not old or not os.path.exists(os.path.join(track, "track.json")):
            shutil.rmtree(track, ignore_errors=True)
            meta = scenes.make_track(slug, track, run_blender)
            place, spec = os.path.join(scenes.LOCATIONS_ROOT, slug), self.scene(slug).get("track")
            files = [os.path.join(place, "scene.py"), *([os.path.join(place, spec)] if spec else []), *(p for p in glob.glob(os.path.join(PROJECT, "Motion", "*.py")) if not p.endswith(os.sep + "events.py")), os.path.join(PROJECT, "Motion", "constants.json")]
            pc.write_json(state, dict(look=self.look(), files={p: pc.sha256_file(p) for p in sorted(files)}))
        else:
            meta = scenes.check_track(track)
        self._clips[slug] = {k: Clip(self, slug, k).plan(meta, self.scene(slug)) for k in pc.BASE_KINDS}
        return self._clips[slug]

    def route(self, slug):
        """The films of a place with chapters, in the order in which they are made. One whose files changed half way is reported and waits."""
        home, scene, out = os.path.join(WORK, slug), self.scene(slug), {}
        path = os.path.join(scenes.LOCATIONS_ROOT, slug, scene["chapters"])
        used = [path, *([os.path.join(os.path.dirname(path), scene["route"]["file"])] if "file" in scene["route"] else []),
                *sorted(glob.glob(os.path.join(PROJECT, "Motion", "*.py"))), os.path.join(PROJECT, "Motion", "constants.json")]
        want, track, note = pc.digest([pc.sha256_file(p) for p in used]), os.path.join(home, "track"), os.path.join(home, "route.json")
        if pc.read_json_or(note, {}).get("of") != want or not os.path.isfile(os.path.join(track, "track.json")):
            say(f"{slug}: driving the whole route")
            shutil.rmtree(track, ignore_errors=True)
            scenes.make_route(slug, track)
            pc.write_json(note, dict(of=want))
        meta = pc.read_json(os.path.join(track, "track.json"))
        for name in meta["clips"]:
            try:
                out[name] = Chapter(self, slug, name, meta, track)
            except PrepError as x:
                self.waiting[f"{slug}/{name}"] = str(x)
                say(f"left out for now: {x}")
        first = min((c.info["priority"] for c in out.values() if c.kind == "chapter"), default=1)
        for c in out.values():                            # the tunnels follow the place's first chapter, a bridge follows them
            c.priority = c.info["priority"] if c.kind == "chapter" else first + (.5 if c.kind != "bridge" else .6)
        return dict(sorted(out.items(), key=lambda q: (q[1].priority, q[1].info.get("order", 0))))

    def queue(self, slugs):
        """Every film still to be made, across the places: loops first, then by priority."""
        jobs = []
        for n, s in enumerate(slugs):
            for m, (k, c) in enumerate(self.clips(s).items()):
                if self.asked(s, k) and not c.done():
                    jobs.append((getattr(c, "priority", 0 if k == "loop" else .5), n, m, s, c))
        return [(s, c) for *_, s, c in sorted(jobs, key=lambda q: q[:3])]

    def plan_lines(self, slugs):
        """The filming order with an estimate for each film and the running total."""
        jobs, total, lines = self.queue(slugs), 0., []
        known = {s: [t for c in cs.values() if (t := c.seconds())] for s, cs in self._clips.items()}
        overall = [statistics.mean(v) for v in known.values() if v]
        for n, (s, c) in enumerate(jobs, 1):
            sec = c.seconds() or (statistics.mean(known[s]) if known[s] else statistics.mean(overall) if overall else None)
            left = len(c.missing())
            hours = left * sec / 3600 if sec else None
            total += hours or 0
            title = getattr(c, "info", {}).get("title", "")
            lines.append(f"{n:4} {s:11} {c.name:12} {title[:30]:30} {c.count / c.fps / 60:5.1f} min {left:6} frames " + (f"{hours:7.1f} h, together {total:8.1f} h" if hours is not None else "  time not measured yet"))
        return lines

    def events(self, slug):
        """The place's events that are switched on and can be made. One that cannot is reported once and left out."""
        if slug not in self._events:
            base, out = self.clips(slug), []
            for spec in self.scene(slug).get("events", []):
                if "chapter" in spec and spec["chapter"] not in base:
                    if not any(q.startswith(slug + "/") for q in self.waiting):
                        self.refused[f"{slug}/{spec['id']}"] = f"no chapter {spec['chapter']}"
                        say(f"event left out: {slug} {spec['id']} names the unknown chapter {spec['chapter']}")
                    continue
                if spec.get("enabled", True) and spec["id"] not in (self.args.skip_event or []):
                    try:
                        e = (Patch if spec["form"] == "patch" else Branch)(self, slug, spec, base)
                        e.prepare()
                        if spec["form"] == "patch":
                            e.load()
                        out.append(e)
                    except PrepError as x:
                        self.refused[f"{slug}/{spec['id']}"] = str(x)
                        say(f"event left out: {x}")
            self._events[slug] = out
        return self._events[slug]

    def event_hours(self):
        """(frames, hours, events, whether any of it is measured) for the events that are still to be rendered."""
        frames = hours = number = 0
        base = [t for cs in self._clips.values() for c in cs.values() if (t := c.seconds())]
        measured = {form: [t / e.cost() for es in self._events.values() for e in es if type(e) is form and (t := e.seconds())] for form in (Patch, Branch)}
        for s, es in self._events.items():
            here = [t for c in self._clips[s].values() if (t := c.seconds())]
            for e in es:
                if n := len(e.missing()):
                    known = here or base
                    whole = statistics.mean(measured[type(e)]) if measured[type(e)] else statistics.mean(known) if known else 0
                    frames, number, hours = frames + n, number + 1, hours + n * (e.seconds() or whole * e.cost()) / 3600
        return frames, hours, number, any(measured.values())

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

    def between_hours(self, clips):
        """Making the pictures between and encoding, for clips not finished yet. From finished clips of this size, else from the timed picture; None if neither."""
        every = [c for cs in self._clips.values() for c in cs.values()] + [e for es in self._events.values() for e in es]
        done = [d for c in every if type(c) is not Patch and (d := c.done()) and d.get("size") == list(self.size) and d["interpolated"]]
        one = pc.read_json_or(os.path.join(WORK, "between.json"), {})
        if done:
            each = sum(d["assemble_seconds"] for d in done) / sum(d["interpolated"] for d in done)
        elif one.get("size") == list(self.size):
            each = one["seconds"] / self.args.workers     # several at once, on processor cores that rendering no longer uses
        else:
            return None
        total = 0
        for c in clips:
            if not c.done():
                share = c.size[0] * c.size[1] / (self.size[0] * self.size[1])
                have, first = (c.have, c.f0) if type(c) is Patch else (set(c.wanted), 0)
                total += share * sum((first + f) % c.count not in have for f in range(c.frames)) * (2 if type(c) is Patch else 1)   # a patch is also compared
        return total * each / 3600

    def estimate(self):
        measured = [s for s, cs in self._clips.items() if any(c.seconds() for c in cs.values())]
        left = sum(len(c.missing()) for cs in self._clips.values() for c in cs.values())
        say(f"estimate: {left} frames to render in {len(self._clips)} places, about {self.hours_left():.1f} h of rendering at {self.size[0]}x{self.size[1]}")
        frames, hours, number, known = self.event_hours()
        mix = [self.between_hours(cs) for cs in ([c for x in self._clips.values() for c in x.values()], [e for x in self._events.values() for e in x])]
        base, events = self.hours_left() + (mix[0] or 0), hours + (mix[1] or 0)
        both = base + events
        print(f"  base   {left} frames, {base:.1f} h: loops, chapters and tunnel clips; places with chapters grow with each one\n"
              f"  events {frames} frames, {events:.1f} h: {number} optional clips, can be added at any time ({'partly measured' if known else 'not measured: from the base frame time and the size of each picture part'})\n"
              f"  both   {both:.1f} h, " + ("of which making and encoding the pictures between: base %.1f h, events %.1f h" % tuple(mix) if None not in mix else
                                         "WITHOUT the pictures between, whose time has not been measured here yet"), flush=True)
        print(f"  Measured here: {', '.join(measured) or 'nothing'}. The other places are ASSUMED to cost the same; heavier ones take longer.\n"
              "  Not included: building scenes, and slowing down when the Mac gets hot (a MacBook Air has no fan).\n"
              "  The figure corrects itself while rendering.", flush=True)

    def time_one(self, slug):
        """Frames 0, 1, 2 of the loop or of the chapter that comes first. They are kept; 1 also shows how good an interpolated picture is."""
        cs = self.clips(slug)
        c = cs["loop"] if "loop" in cs else next((c for c in cs.values() if c.kind == "chapter" and not c.done()), None)
        if c is None or c.done():
            return
        if isinstance(c, Chapter) and not all(c.ready(f) for f in (0, 1, 2)) and c.pieces[0].done():
            return
        c.render([0, 1, 2])
        a, b, true = load_frame(*c.files(0)), load_frame(*c.files(2)), load_png(c.files(1)[0])
        t = time.time()
        made = interp.between(a, b)
        t = time.time() - t
        pc.write_json(os.path.join(WORK, "between.json"), dict(size=list(self.size), seconds=round(t, 2)))
        err, mix = (float(np.sqrt(np.mean((x - true) ** 2))) for x in (made, (a.rgb + b.rgb) / 2))
        import OpenImageIO as oiio
        sheet = np.concatenate([true, made, np.clip(np.abs(made - true) * 4, 0, 1)], 0)
        out = os.path.join(c.home, "interpolation-check.png" if c.name == "loop" else f"interpolation-check-{c.name}.png")
        f = oiio.ImageOutput.create(out)
        f.open(out, oiio.ImageSpec(sheet.shape[1], sheet.shape[0], 3, "uint8"))
        f.write_image(sheet)
        f.close()
        e = [x for x in c.events() if x["event"] == "frame"]
        built = next((x for x in reversed(c.events()) if x["event"] == "built"), {})
        say(f"{slug}: first frame {next((x['seconds'] for x in e if x['first']), 0):.1f} s, next frames {c.seconds() or 0:.1f} s, build {built.get('seconds')} s on {built.get('device')}, peak {max(x['peak_gb'] for x in e):.1f} GB")
        print(f"  interpolated frame 1 against the rendered one: PSNR {-20 * np.log10(max(err, 1e-6)):.1f} dB (plain mix {-20 * np.log10(max(mix, 1e-6)):.1f} dB), {t:.1f} s to make.\n"
              f"  Look at {out}: rendered, interpolated, difference x4.", flush=True)

    def time_event(self, slug):
        """Three frames of the first patch event; they are kept. A branch frame costs the same as a loop frame."""
        e = next((e for e in self.events(slug) if type(e) is Patch), None)
        if e:
            e.render(e.wanted[:3])
            say(f"{slug} {e.name}: {e.seconds() or 0:.1f} s for a cut-out of {e.size[0]}x{e.size[1]}")

    def pack(self, slug):
        """Writes the manifest for the clips that are finished. Returns the folder, or None without a loop."""
        cs, home = self.clips(slug), os.path.join(WORK, slug)
        if "route" in self.scene(slug):
            return self.pack_route(slug)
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
                pc.write_json(os.path.join(folder, k + ".sound.json"), sound_track(c.track, k, c.count, c.fps))
                w, h = self.size
                seg["media"] = pc.media_entry(folder, k + ".mp4", codec="hevc", width=w, height=h, sourceWidth=w, sourceHeight=h, color=enc.colour_tags(self.settings))
                seg["layers"]["motionTrack"] = pc.media_entry(folder, k + ".sound.json", codec="json")
                self.extras(seg, c, folder)
            if k == "loop":
                seg.update(weather=scene["weather"], lightBands=scene["light"])
                still = stops(c.track, c.count)
                if still:
                    seg["stops"] = still
            segments.append(seg)
        for e in self.events(slug):
            if e.done():
                segments.append(self.event_segment(slug, e, scene, segments[0], folder))
        return self.write_pack(slug, folder, dict(pc.location_header(slug, 1), segments=segments, fallbackSegmentID="loop"))

    def pack_route(self, slug):
        """The manifest of a place with chapters: whatever is finished so far. None before the first chapter."""
        scene, folder, cs = self.scene(slug), os.path.join(WORK, slug, "pack"), self.clips(slug)
        done = sorted((c for c in cs.values() if c.done()), key=lambda c: (("chapter", "bridge", "departure", "arrival").index(c.kind), c.info.get("order", 0)))
        chapters = {c.info["order"]: c for c in done if c.kind == "chapter"}
        if not chapters:
            return None
        spec = {c["id"]: c for c in scene["route"]["chapters"] + scene["route"].get("bridges", [])}
        planned, segments, (w, h) = max(len(scene["route"]["chapters"]), *chapters), [], self.size
        for c in done:
            k = c.name
            seg = dict(id=k, kind=c.kind, recipe=k + ".recipe.json", frameRate=dict(num=c.fps, den=1), frameCount=c.count, seam="route", layers={})
            pc.write_json(os.path.join(folder, seg["recipe"]), dict(sources=pc.digest(sorted(pc.read_json(c.sources)["files"].values())), blender=BLENDER, **{x: c.done()[x] for x in ("frames", "rendered", "interpolated")}))
            pc.write_json(os.path.join(folder, k + ".sound.json"), sound_track(c.track, k, c.count, c.fps, c.info.get("tunnel")))
            seg["media"] = pc.media_entry(folder, k + ".mp4", codec="hevc", width=w, height=h, sourceWidth=w, sourceHeight=h, color=enc.colour_tags(self.settings))
            seg["layers"]["motionTrack"] = pc.media_entry(folder, k + ".sound.json", codec="json")
            self.extras(seg, c, folder)
            own = spec.get(k, {})
            if c.kind == "chapter":
                seg.update(weather=own.get("weather", scene["weather"]), lightBands=own.get("light", scene["light"]))
                still = stops(c.track, c.count, k)
                if still:
                    seg["stops"] = still
                seg["chapter"] = dict(order=c.info["order"], title=own.get("title", c.info["title"]), priority=own.get("priority", 50), joinsNext=False, joinsDeparture=False,
                                      calm=[dict(start=a, end=b) for a, b in c.info["calm"]])
                nxt = chapters.get(c.info["order"] % planned + 1)
                if c.info["joins_next"] and nxt:
                    seg["chapter"]["joinsNext"] = self.joins(slug, c, nxt)
                if c.info.get("joins_departure") and "departure" in cs and cs["departure"].done():
                    seg["chapter"]["joinsDeparture"] = self.joins(slug, c, cs["departure"])
                if (f := c.info.get("arrival_frame")) is not None and "arrival" in cs and cs["arrival"].done() and self.joins(slug, cs["arrival"], c, f):
                    seg["chapter"]["arrivalFrame"] = f
            elif c.kind == "bridge":
                seg["bridge"] = {x: own[x] for x in ("after", "before") if x in own}
                if c.info.get("inside"):
                    seg["bridge"]["inside"] = dict(start=c.info["inside"][0][0], end=c.info["inside"][-1][1])
            segments.append(seg)
        base = {q["id"]: q for q in segments}
        for e in self.events(slug):
            if e.done():
                segments.append(self.event_segment(slug, e, scene, base[e.loop.name], folder))
        route = dict(chapters=planned, **({"title": scene["route"]["title"]} if "title" in scene["route"] else {}))
        return self.write_pack(slug, folder, dict(pc.location_header(slug, 1), segments=segments, route=route))

    def joins(self, slug, a, b, at=0):
        """Whether b's frame `at` really is the picture after a's last one. If not, the app dissolves, and the reason is said once."""
        why = a.follows(b, at)
        if why and (note := f"{slug}: {a.name} and {b.name} are not cut together, a slow dissolve is used: {why}") not in self.told:
            self.told.add(note)
            say(note)
        return not why

    def write_pack(self, slug, folder, m):
        path = os.path.join(folder, "manifest.json")
        old = pc.read_json_or(path, {})
        installed = pc.read_json_or(os.path.join(pc.support_dir(), "Media", slug, "manifest.json"), {})
        same = [x.get("packVersion", 0) for x in (old, installed) if {**x, "packVersion": 1} == m]
        m["packVersion"] = max(same) if same else max(old.get("packVersion", 0), installed.get("packVersion", 0)) + 1
        pc.write_json(path, m)
        pc.verify_pack(folder)
        return folder

    def extras(self, seg, c, folder):
        """Depth and sun marks, where the clip has them. Clips finished before these existed stay as they are."""
        d = c.done()
        if d.get("depth") and os.path.isfile(c.depth_video) and os.path.getsize(c.depth_video) == d["depth"]["bytes"]:
            w, h = d["depth"]["size"]
            seg["layers"].update(depthConvention="linear-metres-from-camera", depth=pc.media_entry(folder, os.path.relpath(c.depth_video, folder), codec="hevc", bitDepth=10, width=w, height=h))
        if d.get("sun"):
            seg["sun"] = d["sun"]

    def event_segment(self, slug, e, scene, loop, folder):
        d, k = e.done(), 1.
        patch = type(e) is Patch
        seg = pc.event_segment(e.spec, loop, scene, e.frames, *((e.rect, e.feather) if patch else ()))
        w, h = e.cut()[2:]
        seg.update(recipe=e.name + ".recipe.json", seam="day-lap",
                   media=pc.media_entry(folder, e.name + ".mp4", codec="hevc", width=w, height=h, sourceWidth=w, sourceHeight=h, color=enc.colour_tags(self.settings)))
        pc.write_json(os.path.join(folder, seg["recipe"]), dict(sources=pc.digest(sorted(pc.read_json(e.sources)["files"].values())), blender=BLENDER, checked=d["look"],
                                                              **{x: d[x] for x in ("frames", "rendered", "interpolated")}))
        if not patch:                                     # a patch leaves the car alone, so the loop's own track goes on
            pc.write_json(os.path.join(folder, e.name + ".sound.json"), sound_track(e.track, e.clip, e.count, e.fps))
            seg["layers"]["motionTrack"] = pc.media_entry(folder, e.name + ".sound.json", codec="json")
            self.extras(seg, e, folder)
        return seg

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
        share_files(folder, os.path.join(pc.support_dir(), "Media", slug))
        say(r.stdout.strip().splitlines()[-1])


def share_files(folder, installed):
    """An hour of film takes over 50 GB. Once a film is installed, the work folder's copy becomes a second name of the same file. Leaves everything as it is where that is impossible."""
    for _, e in pc.pack_files(pc.read_json(os.path.join(folder, "manifest.json"))):
        a, b = os.path.join(folder, e["path"]), os.path.join(installed, e["path"])
        try:
            x, y = os.stat(a), os.stat(b)
            if x.st_ino != y.st_ino and x.st_dev == y.st_dev and x.st_size == y.st_size == e["bytes"] and pc.sha256_file(b) == e["sha256"]:
                os.link(b, a + ".same")
                os.replace(a + ".same", a)
        except OSError:
            pass


def sound_track(track, clip, count, fps, tunnel=None):
    """Engine and speed for the mixer, at 10 values a second (Shared/schema/sound-track.schema.json)."""
    with np.load(os.path.join(track, clip + ".npz")) as d:
        at = np.arange(0, count, fps // 10)
        f = {k: np.interp(at, d["frame"], d[k]) for k in ("rpm", "v", "a")}
        gear = d["gear"][np.searchsorted(d["frame"], at)]
    return dict(schema="p992.sound-track/1", rate=10, rpm=[round(float(x)) for x in f["rpm"]], speed=[round(float(x), 2) for x in f["v"]],
                throttle=[round(float(x), 2) for x in np.clip(.18 + f["a"] / 3, 0, 1)], gear=[int(x) for x in gear],
                **({"tunnel": tunnel[:len(at)]} if tunnel else {}))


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


def packages():
    """Pillow and SciPy for the preparation scripts, into cache/python only. Blender's own Python and the system stay untouched."""
    lock = os.path.join(HERE, "pack_requirements.txt")
    note, want = os.path.join(pc.PACKAGES, "installed.json"), pc.sha256_file(lock)
    probe = "import sys; sys.path.append(sys.argv[1]); import PIL.Image, PIL.ImageFont, scipy.sparse.csgraph, scipy.spatial; print('Pillow', PIL.__version__ + ', SciPy', scipy.__version__)"
    test = lambda folder: subprocess.run([sys.executable, "-B", "-c", probe, folder], capture_output=True, text=True)
    if pc.read_json_or(note, {}).get("lock") != want or test(pc.PACKAGES).returncode:
        new = pc.PACKAGES + ".new"
        shutil.rmtree(new, ignore_errors=True)
        os.makedirs(new)
        # Only finished wheels whose SHA-256 is in the lock file; nothing is compiled and no setup code runs.
        r = subprocess.run([sys.executable, "-B", "-m", "pip", "--isolated", "--disable-pip-version-check", "install", "--no-cache-dir", "--no-deps", "--only-binary", ":all:", "--require-hashes",
                            "--no-compile", "--index-url", "https://pypi.org/simple", "--target", new, "-r", lock], capture_output=True, text=True)
        if r.returncode or (t := test(new)).returncode:
            raise PrepError("the helper packages could not be installed; nothing was changed:\n" + (r.stderr if r.returncode else t.stderr).strip()[-900:])
        pc.write_json(os.path.join(new, "installed.json"), dict(lock=want))
        shutil.rmtree(pc.PACKAGES, ignore_errors=True)
        os.replace(new, pc.PACKAGES)
    say(f"helper packages in {pc.PACKAGES}: {test(pc.PACKAGES).stdout.strip()}")


def helper_env():
    """Environment for scripts that call `python3` or need Pillow and SciPy: this Python, with the project's packages."""
    env = dict(os.environ, BLENDER=find_blender(), PYTHONPATH=os.pathsep.join(filter(None, [pc.PACKAGES, os.environ.get("PYTHONPATH")])))
    if MAC:
        folder = os.path.join(WORK, "bin")                # Apple's own python3 lacks numpy; scenes that call `python3` get Blender's instead
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, "python3.new"), "w") as f:
            f.write(f'#!/bin/bash\nexport PYTHONPATH="{pc.PACKAGES}${{PYTHONPATH:+:$PYTHONPATH}}"\nexec "{sys.executable}" "$@"\n')
        os.chmod(f.name, 0o755)
        os.replace(f.name, os.path.join(folder, "python3"))
        env["PATH"] = folder + os.pathsep + env.get("PATH", "/usr/bin:/bin")
    return env


def make_plants(env, log):
    """Prepares the scanned plants with World/vegetation_setup.sh; finished species are skipped there."""
    say("preparing scanned plants: about 1.9 GB to download the first time, 257 MB stay")
    with open(log, "w") as f:
        rc = subprocess.run(["/bin/bash", os.path.join(PROJECT, "World", "vegetation_setup.sh"), sys.executable], stdout=f, stderr=f, env=env, stdin=subprocess.DEVNULL).returncode
    if rc:
        with open(log, errors="replace") as f:
            return "scanned plants: " + "; ".join(f.read().strip().splitlines()[-3:] or ["no message"])


def fetch(run):
    """Downloads the CC0 assets the scenes use, through the project's own checked fetchers. A fetcher that finished is not run again."""
    note = os.path.join(WORK, "fetched.json")
    done = pc.read_json_or(note, {})
    shared = os.path.join(HERE, "fetch_polyhaven.py")
    todo = [shared] + sorted(glob.glob(os.path.join(PROJECT, "World", "*fetch*.py"))) + [
        p for s in run.slugs for n in ("fetch_assets.py", "gen_signs.py") if os.path.isfile(p := os.path.join(scenes.LOCATIONS_ROOT, s, n))]
    env = helper_env()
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
    if problem := make_plants(env, os.path.join(WORK, "fetch.log")):
        bad.append(problem)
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
    print(f"picture size {run.size[0]}x{run.size[1]}, {run.settings['encode']['bitrate_mbps']:g} Mb/s")
    for s in run.ready:
        parts = []
        if "route" in run.scene(s):
            films = [c["id"] for c in run.scene(s)["route"]["chapters"]]
            ready = [k for k in films if Clip(run, s, k).done()]
            began = [f"{k} ({len(glob.glob(os.path.join(glob.escape(WORK), s, k, 'parts', '*.json')))} pieces, {len(glob.glob(os.path.join(glob.escape(WORK), s, k, 'frames', 'f*.png')))} frames)"
                     for k in films if k not in ready and glob.glob(os.path.join(glob.escape(WORK), s, k, "frames", "f*.png")) + glob.glob(os.path.join(glob.escape(WORK), s, k, "parts", "*.json"))]
            parts.append(f"{len(ready)} of {len(films)} chapters done" + (": " + " ".join(ready) if ready else "") + ("; begun: " + ", ".join(began) if began else ""))
            parts.append("tunnels " + ("done" if all(Clip(run, s, k).done() for k in TUNNELS) else "not done"))
        for k in () if "route" in run.scene(s) else pc.BASE_KINDS:
            c = Clip(run, s, k)
            n = len(glob.glob(os.path.join(glob.escape(c.frames_dir), "f*.png")))
            meta = pc.read_json_or(os.path.join(c.home, "track", "track.json"), None)
            parts.append(f"{k} " + ("done" if c.done() else f"{n}/{len(c.plan(meta, run.scene(s)).wanted)}" if meta else "not started"))
        on = [e for e in run.scene(s).get("events", []) if e.get("enabled", True)]
        if on:
            ready = sum(os.path.isfile(os.path.join(WORK, s, "events", e["id"], "done.json")) for e in on)
            parts.append(f"events {ready}/{len(on)} done")
        m = pc.read_json_or(os.path.join(pc.support_dir(), "Media", s, "manifest.json"), {})
        size = next((f" at {q['media'].get('width')}x{q['media'].get('height')}" for q in m.get("segments", []) if q["kind"] in pc.ROAD_KINDS), "")
        print(f"{s:12} {', '.join(parts)}; " + (f"installed{size}, version {m['packVersion']}" if m else "not installed"))


def set_size(args):
    """Chooses the picture size and says what it means for space."""
    size, lines = sizes.choose(WORK, args.size, lambda: sizes.displays(enc.find_tools(os.path.join(WORK, "bin"))[1]) if MAC else [])
    s = enc.settings()
    k, rate = size[0] * size[1] / (s["render"]["width"] * s["render"]["height"]), enc.sized(s, *size)["encode"]["bitrate_mbps"]
    for x in lines:
        print("  " + x)
    say(f"the wallpaper is rendered at {size[0]}x{size[1]}: {k:.2f} times the pixels of a 13-inch MacBook Air, so about {k:.2f} times the rendering time")
    space = 45 * k + args.reserve_gb
    print(f"  Space: about {space:.0f} GB while rendering, then about {60 * rate / 8000:.1f} GB for each finished minute, {3600 * rate / 8000:.0f} GB for an hour of route", flush=True)
    if (free := shutil.disk_usage(PROJECT).free) < space * 1e9:
        raise Blocked(f"only {human(free)} are free. Make room, then run the same command again.")


def render_all(run):
    """All loops first, so that every place can be shown early, then the tunnel clips, then the events, installed place by place.
    A place or an event that fails does not stop the others."""
    run.tools = enc.find_tools(os.path.join(WORK, "bin"))
    failed, good = {}, []
    for s in run.ready:
        try:
            run.clips(s)
            if not run.args.base_only:
                run.events(s)
            good.append(s)
        except PrepError as e:
            failed[s] = str(e)
            say(f"{s}: {e}")
    if not good:
        say("nothing to render: no place is ready, see above")
        return 1
    jobs = [] if run.args.events_only else run.queue(good)
    if run.args.chapter and not jobs and not run.args.events_only:
        there = [f"{s}/{k}" for s in good for k in run.clips(s) if run.asked(s, k)]
        say(f"already finished: {', '.join(there)}. --fresh films them again." if there else "no film has that name: " + ", ".join(run.args.chapter))
        return 0 if there else 1
    if jobs and not any(c.seconds() or c.done() for s in good for c in run.clips(s).values()):
        try:
            run.time_one(jobs[0][0])
        except PrepError as e:
            if isinstance(e, Blocked):
                raise
            say(f"{jobs[0][0]}: timing failed: {e}")
    run.estimate()
    if any(isinstance(c, Chapter) for _, c in jobs):
        lines = run.plan_lines(good)
        print("  Filming order:\n" + "\n".join(lines[:20]) + (f"\n  ... and {len(lines) - 20} more: Tools/render_mac.sh plan" if len(lines) > 20 else ""), flush=True)
    for n, (s, c) in enumerate(jobs):
        if s in failed and not isinstance(c, Chapter):
            continue
        if run.time_is_up():
            raise TimeUp()
        try:
            c.finish()
            # The app needs both tunnel halves, so the first of them is not worth a new version of the pack.
            if not (c.name == "departure" and n + 1 < len(jobs) and jobs[n + 1][0] == s and jobs[n + 1][1].name == "arrival"):
                run.install(s)
        except Blocked:
            raise
        except PrepError as e:
            failed[f"{s}/{c.name}" if isinstance(c, Chapter) else s] = str(e)
            say(f"FAILED {s} {c.name}: {e}")
    failed.update(run.waiting)
    added, lost = 0, dict(run.refused)
    for s in good:
        todo = [] if run.args.base_only or run.args.chapter else [e for e in run.events(s) if not e.done()]
        early = [e for e in todo if not e.loop.done()]
        if early:
            say(f"{s}: {len(early)} events wait for the film they belong to")
            todo = [e for e in todo if e.loop.done()]
        for e in todo:
            try:
                e.finish()
                added += 1
            except Blocked:
                raise
            except PrepError as x:
                lost[f"{s}/{e.spec['id']}"] = str(x)
                say(f"FAILED event, the place goes on without it: {x}")
        if not run.args.base_only and not run.args.chapter and any(c.done() for c in run.clips(s).values() if c.name == "loop" or getattr(c, "kind", "") == "chapter"):
            there = pc.read_json_or(os.path.join(pc.support_dir(), "Media", s, "manifest.json"), {}).get("segments", [])
            if todo or {x["id"] for x in there if x["kind"] == "event"} != {e.spec["id"] for e in run.events(s) if e.done()}:
                try:
                    run.install(s)
                except PrepError as x:
                    failed[s] = str(x)
                    say(f"FAILED {s}: {x}")
    if added or lost:
        say(f"events added: {added}. Left out: {', '.join(lost) or 'none'}.")
    skipped = [s for s in run.slugs if s not in run.ready]
    say(f"finished: {len([s for s in good if not any(q.split("/")[0] == s for q in failed)])} places. Failed: {', '.join(failed) or 'none'}. Without a scene: {', '.join(skipped) or 'none'}.")
    return 1 if failed or lost or not good else 0


def arguments(argv=None):
    a = argparse.ArgumentParser(prog="render_mac.sh", description="Run it again after any interruption; finished frames are kept.")
    a.add_argument("command", nargs="?", default="run", choices=("run", "plan", "time", "status", "install", "check", "fetch", "packages", "size"))
    a.add_argument("--only", nargs="+", choices=pc.LOCATIONS, help="only these places")
    a.add_argument("--chapter", nargs="+", metavar="PLACE/ID", help="only these chapters, for example new-york/ch03; with --fresh they are filmed again")
    a.add_argument("--hours", type=float, help="stop by itself after this many hours; finished frames are kept")
    a.add_argument("--interpolate", action="store_true", help="render every second frame and make the others from their neighbours: half the time, but only an approximation")
    a.add_argument("--tier", default="best", choices=("best", "plain"), help="plain is for tests: the scene's own, smaller number of samples")
    a.add_argument("--first", action="store_true", help="with time: only the first place that is ready")
    a.add_argument("--base-only", action="store_true", help="loops and tunnel clips only; events can follow at any time")
    a.add_argument("--events-only", action="store_true", help="add events to the places whose loop is finished")
    a.add_argument("--skip-event", nargs="+", metavar="ID", help="leave these events out")
    a.add_argument("--fresh", action="store_true", help="render places again whose scene files changed; chapters only when named with --chapter")
    a.add_argument("--keep-frames", action="store_true", help="go on with old frames although scene files changed")
    a.add_argument("--save-frames", action="store_true", help="do not delete frames after encoding (20 GB per loop)")
    a.add_argument("--no-depth", action="store_true", help="leave out the small depth video (only the pointer shift needs it)")
    a.add_argument("--size", help="WIDTHxHEIGHT; with the command size it is kept, and auto means the main display"); a.add_argument("--samples", type=int); a.add_argument("--device", choices=("CPU", "METAL"))
    a.add_argument("--quality", default="final", choices=("draft", "final"))
    a.add_argument("--reserve-gb", type=float, default=15); a.add_argument("--memory-gb", type=float, default=round(memory_total() * .7, 1), help="warn above this")
    a.add_argument("--workers", type=int, default=max(1, min(6, (os.cpu_count() or 2) - 2, int(memory_total() / 2.5)))); a.add_argument("--report", type=float, default=120, help="seconds between progress lines")
    return a.parse_args(argv)


def main():
    args = arguments()
    signal.signal(signal.SIGTERM, lambda *_: (_ for _ in ()).throw(KeyboardInterrupt()))
    signal.signal(signal.SIGHUP, signal.getsignal(signal.SIGTERM))
    try:
        if args.command == "packages":
            return packages() or 0
        if args.command == "size":
            return set_size(args) or 0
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
        if args.command == "plan":
            for s in run.ready:
                run.clips(s)
            print("\n".join(run.plan_lines(run.ready)) or "everything is filmed")
            print("  An hour of finished film has 108,000 pictures. The hours are rendering only, from the frames timed so far" + ("" if any(c.seconds() for cs in run._clips.values() for c in cs.values()) else ": none yet, so run Tools/render_mac.sh time first") + ".")
            return 0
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
                if not args.base_only:
                    run.time_event(s)
            for s in run.ready:
                run.clips(s)
                if not args.base_only:
                    run.events(s)
            run.estimate()
            return 0
        return render_all(run)
    except PrepError as e:
        say(f"STOPPED: {e}")
        return 1
    except TimeUp:
        say("the time you gave is over. Run the same command again to go on; finished frames and films are kept.")
        return 0
    except KeyboardInterrupt:
        say("stopped. Run the same command again to go on; finished frames are kept.")
        return 130


if __name__ == "__main__":
    sys.exit(main())
