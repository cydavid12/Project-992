"""Tests of the pipeline on Linux with a plain scene (pack_test_scene.py) at tiny size on the CPU.

python3 Tools/pack_selftest.py WORK_DIR [PART ...]      (an empty or new folder; it is kept for inspection)
Without a part the five short ones run at the same time, each in its own sub-folder, one light Blender slot each:
  resume   runner killed outright, no Blender left over, cut-off frame file, polite stop, missing scenes reported, changed scene and changed size refused
  seams    sun, depth and motion in the pack, loop end to start, arrival end to loop frame 720, departure start, colour through encoding
  patch    event cut out of loop frames, too small rectangle widened, event that starts too early refused, pack, real p992-import, switching off
  branch   motion checked at both joins against the loop's file, video joins, sound track, pack, real p992-import
  chapters filming order across priorities, pieces joined to one film, joints between neighbours measured, installed one by one, a changed far end leaves finished films alone
  full     (only when named, 15 to 30 minutes) every frame of all three base clips through the command line, stops included
The short parts render only the frames they look at and fill the rest of the 1800 with copies, so they say nothing about whole clips; `full` does.
Does NOT cover anything only a Mac has: Metal, VideoToolbox, caffeinate, memory pressure.
"""
import glob, json, os, shutil, signal, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
try:
    import numpy as np
    import OpenImageIO  # noqa: F401  only Blender's own Python has it
except ImportError:                                       # started with another Python: go on in Blender's
    if os.environ.get("P992_SELFTEST_PYTHON"):
        raise
    blender = os.path.realpath(os.environ.get("BLENDER") or shutil.which("blender") or "/opt/blender/blender")
    found = [p for p in sorted(glob.glob(os.path.join(os.path.dirname(blender), "*", "python", "bin", "python3.*"))) if not p.endswith("-config")]
    if not found:
        sys.exit("Blender's Python was not found beside " + blender + "; set BLENDER to the Blender program")
    os.environ["P992_SELFTEST_PYTHON"] = found[-1]
    os.execv(found[-1], [found[-1], os.path.abspath(__file__), *sys.argv[1:]])
import pack_common as pc  # noqa: E402

SHORT = ("resume", "seams", "patch", "branch", "chapters")
root = os.path.abspath(sys.argv[1])
parts = sys.argv[2:] or list(SHORT)
if any(x not in (*SHORT, "full") for x in parts):
    sys.exit(__doc__)
if len(parts) > 1 or not sys.argv[2:]:
    t0 = time.time()
    os.makedirs(root, exist_ok=True)
    running = {x: subprocess.Popen([sys.executable, os.path.abspath(__file__), os.path.join(root, x), x], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True) for x in parts}
    codes = {}
    for x, q in running.items():
        text = q.communicate()[0]
        codes[x] = q.returncode
        print(f"== {x}\n{text}", end="", flush=True)
    print(f"{sum(not c for c in codes.values())} of {len(codes)} parts passed in {time.time() - t0:.0f} s")
    sys.exit(any(codes.values()))
part = parts[0]
place = os.path.join(root, "Locations", "nocturne")
os.makedirs(place, exist_ok=True)
shutil.copy(os.path.join(HERE, "pack_test_scene.py"), os.path.join(place, "scene.py"))
shutil.copy(os.path.join(pc.PROJECT, "Motion", "examples", "coast_circuit.json"), os.path.join(place, "track_spec.json"))
BOX = dict(form="patch", rarity="uncommon", tags=["test"], f0=1788, f1=1812, feather=60, sound=dict(name="train_horn", distance=60))
EVENTS = {"patch": [dict(BOX, id="box", rect=[1700, 560, 860, 860], note="starts beside the event"), dict(BOX, id="early", rect=[1300, 500, 900, 700], note="early"),
                    dict(BOX, id="off", rect=[1300, 500, 900, 700], enabled=False)],
          "branch": [dict(id="sprint", form="branch", kind="spirited", rarity="uncommon", exitFrame=1500, frames=360, motion=dict(type="spirited"))]}
pc.write_json(os.path.join(place, "test_events.json"), EVENTS.get(part, []))
if part == "chapters":                                    # the same plain scene on a route with three chapters, with the settings of a final film
    with open(os.path.join(HERE, "pack_test_scene.py")) as f:
        text = f.read()
    with open(os.path.join(place, "scene.py"), "w") as f:
        f.write(text.replace('"track": "track_spec.json"', '"chapters": "route.json"'))
    ROUTE = dict(id="test", title="Test route", points=[[0, 0, 0], [0, 700, 1], [500, 700, 2], [500, 1100, 1]], turn_radius=14, speed_limit=13, surface="dry", mood="calm", seed=3, departure_after="b",
                 arrival_into=dict(chapter="c", seconds=4), chapters=[dict(id="a", title="First", priority=1, s0=0, s1=520), dict(id="b", title="Second", priority=3, s0=520, s1=1060),
                                                                     dict(id="c", title="Third", priority=2, s0=1060, s1="end")])
    pc.write_json(os.path.join(place, "route.json"), ROUTE)
env = dict(os.environ, P992_LOCATIONS=os.path.join(root, "Locations"), P992_WORK=os.path.join(root, "work"), P992_HOME=os.path.join(root, "home"))
built = sorted(glob.glob(os.path.join(pc.PROJECT, "MacApp", ".build", "**", "p992-import"), recursive=True), key=os.path.getmtime)
if built:
    env.setdefault("P992_IMPORT", built[-1])               # the newest build, whatever its kind
os.environ.update(env)
frames = os.path.join(root, "work", "nocturne", "{}", "frames")
OPTIONS = ["--only", "nocturne", "norway", "--size", "192x128", "--samples", "4", "--save-frames", "--report", "30", "--reserve-gb", "5", "--tier", "plain", "--interpolate"]
CMD = [os.path.join(HERE, "render_mac.sh"), "run", *OPTIONS]
shots = lambda clip="loop": sorted(glob.glob(os.path.join(frames.format(clip), "f*.png")))
log = open(os.path.join(root, "run.log"), "a")
folder = os.path.join(root, "work", "nocturne", "pack")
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


def decode(clip, at, w=192, h=128):
    """Pictures from the finished video."""
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", os.path.join(folder, clip + ".mp4"), "-vf", "select='" + "+".join(f"eq(n\\,{i})" for i in at) + "'", "-fps_mode", "passthrough",
                        "-pix_fmt", "rgb48le", "-f", "rawvideo", "-"], capture_output=True)
    return np.frombuffer(r.stdout, "<u2").reshape(len(at), h, w, 3).astype(np.float32) / 65535


rms = lambda a, b: float(np.sqrt(np.mean((a - b) ** 2)))


def library():
    """The runner's own classes, with this test's folders."""
    import pack_run as pr
    pr.say = lambda *a: print(*a, file=log, flush=True)
    run = pr.Run(pr.arguments(CMD[1:]))
    run.tools = pr.enc.find_tools(os.path.join(pr.WORK, "bin"))
    return pr, run


def with_copies(clip, shown):
    """Renders what these pictures need; every other frame of the clip becomes a copy of its nearest rendered neighbour."""
    have = set(clip.wanted)
    need = sorted({g % clip.count for f in shown for g in ([f] if f in have else [f - 1, f + 1])} if clip.name == "loop" else {g for f in shown for g in ([f] if f in have else [f - 1, f + 1]) if g < clip.count})
    clip.render(need)
    for f in clip.wanted:
        if f not in need:
            for a, b in zip(clip.files(min(need, key=lambda g: abs(g - f))), clip.files(f)):
                if not os.path.exists(b):
                    os.link(a, b)


def full():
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
    if rc:
        sys.exit("stopped; see " + log.name)
    m = pc.verify_pack(folder)
    expect("the pack has loop, departure and arrival", [(s["id"], s["frameCount"], s["media"]["status"]) for s in m["segments"]] == [("loop", 1800, "available"), ("departure", 360, "available"), ("arrival", 360, "available")])
    expect("the pack is installed and intact", pc.verify_pack(os.path.join(root, "home", "Media", "nocturne")) == m)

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
    later()
    with open(os.path.join(place, "scene.py"), "a") as f:
        f.write("# changed\n")
    expect("a changed scene is not mixed in silently", start().wait() == 1)


def later():
    """Events declared after the base is finished, added through the command line, stopped once on the way."""
    base = {f: os.stat(f).st_mtime_ns for f in glob.glob(folder + "/*.mp4")}
    pc.write_json(os.path.join(place, "test_events.json"), [EVENTS["patch"][0], *EVENTS["branch"]])
    cmd = [*CMD, "--events-only"]
    p = subprocess.Popen(cmd, env=env, stdout=log, stderr=log)
    until_event = os.path.join(root, "work", "nocturne", "events", "sprint", "frames", "f*.png")
    while len(glob.glob(until_event)) < 10 and p.poll() is None:
        time.sleep(.5)
    p.send_signal(signal.SIGTERM)
    expect("adding events can be stopped", p.wait() == 130)
    old = {f: os.stat(f).st_mtime_ns for f in glob.glob(until_event)}
    expect("and goes on to the end", subprocess.run(cmd, env=env, stdout=log, stderr=log).returncode == 0)
    expect("without rendering a finished frame twice", len(old) >= 10 and all(os.stat(f).st_mtime_ns == t for f, t in old.items()))
    expect("and without touching the base clips", all(os.stat(f).st_mtime_ns == t for f, t in base.items()))
    m = pc.verify_pack(os.path.join(root, "home", "Media", "nocturne"))
    expect("the installed place now has both events", [s["id"] for s in m["segments"]] == ["loop", "departure", "arrival", "box", "sprint"])


def resume():
    p = start()
    until(p, 8)
    p.send_signal(signal.SIGKILL)
    p.wait()
    time.sleep(5)
    expect("after SIGKILL of the runner no Blender is left running", not blenders())
    first = {f: os.stat(f).st_mtime_ns for f in shots()}
    broken = shots()[4]
    with open(broken, "r+b") as f:
        f.truncate(os.path.getsize(broken) // 2)
    p = start()
    until(p, len(first) + 6)
    p.send_signal(signal.SIGTERM)
    expect("SIGTERM ends with code 130", p.wait() == 130)
    expect("the cut-off frame was rendered again", os.stat(broken).st_mtime_ns != first[broken] and os.path.getsize(broken) > 1000)
    expect("finished frames were never rendered twice", all(os.stat(f).st_mtime_ns == t for f, t in first.items() if f != broken))
    with open(log.name) as f:
        text = f.read()
    expect("the place without a scene is named", "norway: skipped, no scene.py" in text)
    expect("the estimate lists base and events", "  base   " in text and "  events " in text)
    have = {f: os.stat(f).st_mtime_ns for f in shots()}
    other = [x if x != "192x128" else "256x144" for x in CMD]
    codes = [subprocess.run(other + more, env=env, stdout=log, stderr=log).returncode for more in ([], ["--keep-frames"])]
    with open(log.name) as f:
        text = f.read()
    expect("another picture size is refused, with --keep-frames too, and no frame is touched", codes == [1, 1] and text.count("two sizes are never mixed") == 2 and have == {f: os.stat(f).st_mtime_ns for f in shots()})
    with open(os.path.join(place, "scene.py"), "a") as f:
        f.write("# changed\n")
    expect("a changed scene is not mixed in silently", start().wait() == 1)


def seams():
    pr, run = library()
    cs = run.clips("nocturne")
    with_copies(cs["loop"], [0, 1, 2, 719, 720, 721, 1797, 1798, 1799])
    cs["loop"].assemble()
    with_copies(cs["departure"], [0, 1])
    with_copies(cs["arrival"], [357, 358, 359])
    for k in ("departure", "arrival"):
        cs[k].assemble()
    m = pr.pc.verify_pack(run.pack("nocturne"))
    loop = m["segments"][0]
    sun, t = loop["sun"], pc.read_json(os.path.join(folder, loop["layers"]["motionTrack"]["path"]))
    want = .5 - np.tan(.3) / (2 * np.tan(np.radians(55) / 2))   # the test scene puts its sun 0.3 rad left of the first view, which is 55 degrees wide
    expect(f"the sun is marked where the lens puts it: x {sun[0]['x']:.3f}, expected {want:.3f}", sun[0]["frame"] == 0 and abs(sun[0]["x"] - want) < .003 and sun[0]["strength"] == 1)
    expect("speed, throttle and gear for all 60 seconds are in the pack", all(len(t[k]) == 600 for k in ("speed", "throttle", "gear")))
    y = next(pr.enc.decode(run.tools, os.path.join(folder, loop["layers"]["depth"]["path"]), 720, 1, 192, 128))[0]
    z = pr.load_frame(*cs["loop"].files(720)).z
    got, true = (y.astype(float) - 64) / 8.76, np.clip(np.nan_to_num(z, posinf=1e9), 0, 100)
    expect(f"the depth video gives the metres of the render: median error {np.median(np.abs(got - true)):.2f} m", np.median(np.abs(got - true)) < .3)
    L, A, D = decode("loop", [0, 1, 2, 719, 720, 721, 1797, 1798, 1799]), decode("arrival", [357, 358, 359]), decode("departure", [0, 1])
    usual = max(rms(L[0], L[1]), rms(L[1], L[2]), rms(L[6], L[7]), rms(L[4], L[5]))
    for what, a, b in (("loop end to loop start", L[8], L[0]), ("arrival end to loop frame 720", A[2], L[4]), ("last arrival step", A[1], A[2])):
        expect(f"{what}: step {rms(a, b):.4f}, usual step {usual:.4f}", rms(a, b) < 1.5 * usual)
    expect(f"departure frame 0 is loop frame 0: difference {rms(D[0], L[0]):.4f}", rms(D[0], L[0]) < usual)
    shift = np.abs((L[4] - pr.load_png(cs["loop"].files(720)[0])).mean((0, 1))).max()
    expect(f"colour survives encoding: mean shift {shift:.4f}", shift < .004)


def imported(run, pr):
    run.install("nocturne")
    m = pc.verify_pack(folder)
    there = os.path.join(root, "home", "Media", "nocturne")
    expect("p992-import accepted the pack with the event", pr.find_importer() and os.path.isdir(there) and pc.verify_pack(there) == m)
    return m


def patch():
    pr, run = library()
    base = run.clips("nocturne")["loop"]
    box, early = run.events("nocturne")
    expect("an event that is switched off is not made", [e.spec["id"] for e in (box, early)] == ["box", "early"])
    with_copies(base, [f % 1800 for f in range(box.f0, box.f1)])
    base.assemble()
    box.finish()
    d = box.done()
    print("      ", json.dumps(d["look"]), "declared", box.spec["rect"], "feather", box.feather)
    expect(f"the too small rectangle was widened {box.tries} times", box.tries >= 1 and box.rect[0] < 126)
    x, y, w, h = box.rect
    P, at = decode("events/box", range(24), w, h), [f % 1800 for f in range(box.f0, box.f1)]
    L = dict(zip(sorted(at), decode("loop", sorted(at))[:, y:y + h, x:x + w]))
    diff = np.array([rms(P[i], L[f]) for i, f in enumerate(at)])
    expect(f"first and last three pictures are the loop's: rms {max(*diff[:3], *diff[-3:]):.4f}, with the event {diff[12]:.4f}", max(*diff[:3], *diff[-3:]) < .012 and diff[12] > 4 * max(*diff[:3], *diff[-3:]))
    ring = np.ones((h, w), bool)
    ring[box.feather:h - box.feather, box.feather:w - box.feather] = False
    edge = max(rms(P[i][ring], L[f][ring]) for i, f in enumerate(at))
    expect(f"the feather band is the loop's in all 24 pictures: rms {edge:.4f}", edge < .02)
    raw, whole = box.files(1790)[0], base.files(1790)[0]
    u, v, ww, wh = box.window
    a, b = pr.load_png(raw), pr.load_png(whole)[v:v + wh, u:u + ww]
    expect(f"cut-out sits on the same pixels as the loop: rms {rms(a, b):.5f}, one pixel off {rms(a[:, 1:], b[:, :-1]):.5f}", rms(a, b) < .4 * rms(a[:, 1:], b[:, :-1]))
    try:
        early.finish()
        expect("an event visible in its first frames is refused", False)
    except pc.PrepError as e:
        expect("an event visible in its first frames is refused", "already differs" in str(e))
    m = imported(run, pr)
    s = [q for q in m["segments"] if q["kind"] == "event"]
    expect("the pack names the event, its rectangle and its sound", len(s) == 1 and s[0]["event"]["f0"] == 1788 and s[0]["event"]["rect"]["width"] == w == s[0]["media"]["width"] and s[0]["event"]["sound"]["name"] == "train_horn")
    before = os.stat(base.video).st_mtime_ns, os.stat(box.video).st_mtime_ns
    pr2, again = library()
    expect("a later run finds base and event finished", again.clips("nocturne")["loop"].done() and again.events("nocturne")[0].done() and not again.events("nocturne")[0].missing()
           and before == (os.stat(base.video).st_mtime_ns, os.stat(box.video).st_mtime_ns))
    again._events.clear()
    again.args.skip_event = ["box", "early"]
    expect("without the event the pack is the plain loop again", [q["id"] for q in pc.read_json(again.pack("nocturne") + "/manifest.json")["segments"]] == ["loop", "departure", "arrival"])


def branch():
    pr, run = library()
    base = run.clips("nocturne")["loop"]
    e = run.events("nocturne")[0]
    c = e.meta["clips"]["sprint"]
    print("      ", json.dumps(c["report"]))
    expect(f"it rejoins at (1500 + 360) mod 1800 = {c['rejoinFrame']}", c["rejoinFrame"] == 60)
    with np.load(os.path.join(base.track, "loop.npz")) as a, np.load(os.path.join(e.track, "sprint.npz")) as b:
        off = {}
        for f, g in ((0, 1500), (360, 60)):               # against the loop's exported file, not against the generator's own figures
            i, j = (int(np.argmin(np.abs(q["frame"] - n))) for q, n in ((b, f), (a, g)))
            for k in ("x", "y", "z", "yaw", "v", "a", "steer", "heave", "pitch", "roll", "cam_x", "cam_y", "cam_z", "cam_yaw", "cam_pitch", "spin_FL", "spin_FR", "spin_RL", "spin_RR", "brake", "gear"):
                d = float(b[k][i] - a[k][j])
                d = (d + np.pi) % (2 * np.pi) - np.pi if "spin" in k or "yaw" in k else d
                off[k] = max(off.get(k, 0), abs(d))
        faster = float(b["a"].max())
    worst = max(off, key=off.get)
    expect(f"place, speed, wheels and camera equal the loop's at both joins: largest difference {off[worst]:.1e} ({worst})", off[worst] < 1e-3)
    expect(f"it really accelerates: {faster:.1f} m/s2", faster > 3)
    with_copies(base, [1499, 1500, 1501, 58, 59, 60, 61])
    base.assemble()
    with_copies(e, [0, 1, 180, 358, 359])
    e.finish()
    print("      ", "share of the picture that differs at the joins:", e.checked)
    B, L = decode("events/sprint", [0, 1, 180, 358, 359]), decode("loop", [58, 59, 60, 1499, 1500, 1501])
    usual = max(rms(L[0], L[1]), rms(L[1], L[2]), rms(L[3], L[4]), rms(L[4], L[5]))
    expect(f"exit step {rms(L[3], B[0]):.4f}, rejoin step {rms(B[4], L[2]):.4f}, usual step {usual:.4f}", max(rms(L[3], B[0]), rms(B[4], L[2])) < 1.5 * usual)
    s = [q for q in imported(run, pr)["segments"] if q["kind"] == "event"][0]
    t = pc.read_json(os.path.join(folder, s["layers"]["motionTrack"]["path"]))
    expect(f"exit, rejoin and a sound track of {len(t['speed'])} values are in the pack", (s["event"]["exitFrame"], s["event"]["rejoinFrame"], len(t["speed"])) == (1500, 60, 120))


def film(clip, shown):
    """Finishes a film of which only the pictures looked at are rendered; the rest are copies."""
    for p in getattr(clip, "pieces", [clip]):
        need = sorted({f for f in shown if f in p.wanted} | {p.wanted[0]})
        p.render(need)
        for f in p.wanted:
            for a, b in zip(p.files(min(need, key=lambda g: abs(g - f))), p.files(f)):
                if not os.path.exists(b):
                    os.link(a, b)
    clip.finish()


def chapters():
    for x in ("--interpolate", "--tier", "plain", "--samples", "4", "--save-frames"):
        CMD.remove(x)
    pr, run = library()
    cs = run.clips("nocturne")
    expect("filming order: first chapter, tunnels, then by priority", [c.name for _, c in run.queue(["nocturne"])] == ["a", "departure", "arrival", "c", "b"])
    expect("no estimate is invented before a frame was timed", "not measured" in run.plan_lines(["nocturne"])[0])
    a, b, c = (cs[k] for k in "abc")
    expect(f"every frame is rendered, and one more ({len(a.wanted)} for {a.count}), in {len(a.pieces)} pieces", len(a.wanted) == a.count + 1 and len(a.pieces) == 2)
    film(a, [0, 1, a.count - 1, a.count])
    built = next(e for e in a.events() if e["event"] == "built")
    expect(f"final quality: {built['samples']} samples, none skipped", built["samples"] == 160 and not built["adaptive"])
    expect("frames and pieces are gone, the film stays", not os.path.exists(a.frames_dir) and a.done() and not a.missing())
    run.install("nocturne")
    there = os.path.join(root, "home", "Media", "nocturne")
    m = pc.verify_pack(there)
    expect("one chapter is enough to install the place", [s["id"] for s in m["segments"]] == ["a"] and m["route"] == dict(chapters=3, title="Test route") and not m["segments"][0]["chapter"]["joinsNext"])
    expect("the installed film takes no second space", os.path.samefile(os.path.join(there, "a.mp4"), a.video))
    kept = os.stat(os.path.join(there, "a.mp4")).st_ino
    film(cs["departure"], [0, 1])
    film(cs["arrival"], [358, 359, 360])
    f = c.info["arrival_frame"]
    film(c, [0, 1, f, c.count])
    film(b, [0, 1, b.count - 1, b.count])
    run.install("nocturne")
    m = pc.verify_pack(there)
    s = {q["id"]: q for q in m["segments"]}
    print("      ", {k: (s[k]["chapter"], s[k]["frameCount"]) for k in "abc"})
    expect("neighbours join exactly, measured in track and picture", s["a"]["chapter"]["joinsNext"] and s["b"]["chapter"]["joinsNext"] and not s["c"]["chapter"]["joinsNext"])
    expect("the departure and the arrival join their chapters", s["b"]["chapter"]["joinsDeparture"] and s["c"]["chapter"].get("arrivalFrame") == f)
    expect("films installed before are taken over, not copied again", os.stat(os.path.join(there, "a.mp4")).st_ino == kept)
    n = a.count
    A, B = decode("a", [0, 1, n - 1]), decode("b", [0, 1])
    usual = max(rms(A[0], A[1]), rms(B[0], B[1]))
    expect(f"a to b in the videos: step {rms(A[2], B[0]):.4f}, usual step {usual:.4f}", rms(A[2], B[0]) < 1.5 * usual)
    good = np.load(os.path.join(c.keep, "first.npz"))["squares"]
    np.savez(os.path.join(c.keep, "first.npz"), squares=good + 40)
    expect("a neighbour whose picture does not fit is not cut to", not run.joins("nocturne", b, c))
    np.savez(os.path.join(c.keep, "first.npz"), squares=good)
    # The far end of the route changes and a fourth chapter is added.
    r = pc.read_json(os.path.join(place, "route.json"))
    r["points"] += [[1100, 1100, 0]]
    r["chapters"][2]["s1"] = 1560
    r["chapters"].append(dict(id="d", title="Fourth", priority=4, s0=1560, s1="end"))
    pc.write_json(os.path.join(place, "route.json"), r)
    pr2, again = library()
    now = again.clips("nocturne")
    expect("finished films stay finished; the untouched ones do not even count as changed", all(now[k].done() for k in "abc") and not now["a"].outdated and not now["b"].outdated and bool(now["c"].outdated))
    expect("only the new chapter is left to film", [x.name for _, x in again.queue(["nocturne"])] == ["d"])
    expect("the changed third chapter and the new fourth would not be cut together unseen", pr2.track_gap(now["c"], now["d"])[0] > .004)
    r = subprocess.run([*CMD, "--hours", "0.0000001"], env=env, capture_output=True, text=True)
    expect("a time limit ends the run in peace", r.returncode == 0 and "the time you gave is over" in r.stdout)
    r = subprocess.run([*CMD, "--chapter", "nocturne/x"], env=env, capture_output=True, text=True)
    expect("an unknown chapter is named", r.returncode == 1 and "no film has that name" in r.stdout)
    r = subprocess.run([CMD[0], "plan", *OPTIONS[:5]], env=env, capture_output=True, text=True)
    print("      ", r.stdout.strip().splitlines()[0] if r.stdout else r.stderr[-300:])
    expect("the plan lists what is left with its hours", r.returncode == 0 and " d " in r.stdout and "together" in r.stdout)


try:
    globals()[part]()
except Exception as x:  # the other parts go on
    expect(f"{type(x).__name__}: {x}", False)
print("ALL PASSED" if ok else "SOME FAILED", "- log:", log.name)
sys.exit(not ok)
