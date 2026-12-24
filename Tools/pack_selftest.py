"""End-to-end test of the pipeline on Linux with a plain scene (pack_test_scene.py) at tiny size on the CPU. About 15 minutes.

/opt/blender/5.1/python/bin/python3.13 Tools/pack_selftest.py WORK_DIR      (an empty or new folder; it is kept for inspection)
Covers: missing scenes reported, runner killed outright, a cut-off frame file, polite stop, resume without repeating finished frames,
the pictures between, encode, checks, manifest, import with the real p992-import, a second run that does nothing, refusal after a scene change.
Does NOT cover anything only a Mac has: Metal, VideoToolbox, caffeinate, memory pressure.
"""
import glob, json, os, shutil, signal, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402
import pack_common as pc  # noqa: E402

root = os.path.abspath(sys.argv[1])
place = os.path.join(root, "Locations", "nocturne")
os.makedirs(place, exist_ok=True)
shutil.copy(os.path.join(HERE, "pack_test_scene.py"), os.path.join(place, "scene.py"))
shutil.copy(os.path.join(pc.PROJECT, "Motion", "examples", "coast_circuit.json"), os.path.join(place, "track_spec.json"))
env = dict(os.environ, P992_LOCATIONS=os.path.join(root, "Locations"), P992_WORK=os.path.join(root, "work"), P992_HOME=os.path.join(root, "home"))
frames = os.path.join(root, "work", "nocturne", "{}", "frames")
CMD = [os.path.join(HERE, "render_mac.sh"), "run", "--only", "nocturne", "norway", "--size", "192x128", "--samples", "4", "--save-frames", "--report", "30", "--reserve-gb", "5"]
shots = lambda clip="loop": sorted(glob.glob(os.path.join(frames.format(clip), "f*.png")))
log = open(os.path.join(root, "run.log"), "a")
ok = True


def expect(what, good):
    global ok
    ok &= bool(good)
    print(("pass  " if good else "FAIL  ") + what, flush=True)


def start():
    return subprocess.Popen(CMD, env=env, stdout=log, stderr=log)


def until(p, n):
    while len(shots()) < n and p.poll() is None:
        time.sleep(.5)


def blenders():
    out = subprocess.run(["ps", "-eo", "args"], capture_output=True, text=True).stdout
    return [x for x in out.splitlines() if root in x and "pack_render" in x]


p = start()
until(p, 25)
p.send_signal(signal.SIGKILL)
p.wait()
time.sleep(6)
expect("after SIGKILL of the runner no Blender is left running", not blenders())
first = {f: os.stat(f).st_mtime_ns for f in shots()}
time.sleep(3)
expect(f"rendering really stopped ({len(first)} frames)", len(shots()) == len(first) >= 25)
broken = shots()[10]
with open(broken, "r+b") as f:
    f.truncate(os.path.getsize(broken) // 2)
p = start()
until(p, len(first) + 60)
p.send_signal(signal.SIGTERM)
expect("SIGTERM ends with code 130", p.wait() == 130)
expect("the cut-off frame was rendered again", os.stat(broken).st_mtime_ns != first[broken] and os.path.getsize(broken) > 1000)
second = {f: os.stat(f).st_mtime_ns for f in shots()}
t = time.time()
rc = start().wait()
expect(f"the last run finished ({time.time() - t:.0f} s)", rc == 0)
expect("finished frames were never rendered twice", all(os.stat(f).st_mtime_ns == m for q in ({k: v for k, v in first.items() if k != broken}, second) for f, m in q.items()))
folder = os.path.join(root, "work", "nocturne", "pack")
if rc:
    sys.exit("stopped; see " + log.name)
m = pc.verify_pack(folder)
expect("the pack has loop, departure and arrival", [(s["id"], s["frameCount"], s["media"]["status"]) for s in m["segments"]] == [("loop", 1800, "available"), ("departure", 360, "available"), ("arrival", 360, "available")])
expect("the pack is installed and intact", pc.verify_pack(os.path.join(root, "home", "Media", "nocturne")) == m)


def decode(clip, at):
    """Pictures from the finished video."""
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", os.path.join(folder, clip + ".mp4"), "-vf", "select='" + "+".join(f"eq(n\\,{i})" for i in at) + "'", "-fps_mode", "passthrough",
                        "-pix_fmt", "rgb48le", "-f", "rawvideo", "-"], capture_output=True)
    return np.frombuffer(r.stdout, "<u2").reshape(len(at), 128, 192, 3).astype(np.float32) / 65535


rms = lambda a, b: float(np.sqrt(np.mean((a - b) ** 2)))
L, A, D = decode("loop", [0, 1, 2, 719, 720, 721, 1797, 1798, 1799]), decode("arrival", [357, 358, 359]), decode("departure", [0, 1])
usual = max(rms(L[0], L[1]), rms(L[1], L[2]), rms(L[6], L[7]), rms(L[4], L[5]))
for what, a, b in (("loop end to loop start", L[8], L[0]), ("arrival end to loop frame 720", A[2], L[4]), ("last arrival step", A[1], A[2])):
    expect(f"{what}: step {rms(a, b):.4f}, usual step {usual:.4f}", rms(a, b) < 1.5 * usual)
expect(f"departure frame 0 is loop frame 0: difference {rms(D[0], L[0]):.4f}", rms(D[0], L[0]) < usual)
import pack_run  # noqa: E402
png = pack_run.load_png(os.path.join(frames.format("loop"), "f0720.png"))
expect(f"colour survives encoding: mean shift {np.abs((L[4] - png).mean((0, 1))).max():.4f}", np.abs((L[4] - png).mean((0, 1))).max() < .004)
before = {f: os.stat(f).st_mtime_ns for f in glob.glob(folder + "/*.mp4")}
expect("a further run does nothing", start().wait() == 0 and all(os.stat(f).st_mtime_ns == t for f, t in before.items()))
expect("its version number stays", pc.read_json(os.path.join(root, "home", "Media", "nocturne", "manifest.json"))["packVersion"] == m["packVersion"])
with open(os.path.join(place, "scene.py"), "a") as f:
    f.write("# changed\n")
expect("a changed scene is not mixed in silently", start().wait() == 1)
print("ALL PASSED" if ok else "SOME FAILED", "- log:", log.name)
sys.exit(not ok)
