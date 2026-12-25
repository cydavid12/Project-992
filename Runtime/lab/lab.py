"""Visual quality lab: capture, find faults, compare with photographs, report. Works the same on Linux (software picture, slow) and on the Mac (real GPU).

    python3 Runtime/lab/lab.py selftest                           # prove the detectors on planted faults
    python3 Runtime/lab/lab.py run [--project Runtime/app] [--only miami_day,miami_night] [--shots causeway] [--size 2560x1440]
    python3 Runtime/lab/lab.py report                             # DEFECTS.md, trend.csv and the blind sheet from the newest runs
Godot: $GODOT, else cache/godot/*, else Godot.app. Results: cache/lab/<stamp>_<run>/ (never committed)."""
import argparse, concurrent.futures as cf, csv, glob, json, os, platform, shutil, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); OUT = os.path.join(ROOT, "cache", "lab"); sys.path.insert(0, HERE)


def godot():
    for p in [os.environ.get("GODOT", "")] + sorted(glob.glob(ROOT + "/cache/godot/Godot_v4*x86_64"), reverse=True) + glob.glob("/Applications/Godot*.app/Contents/MacOS/Godot"):
        if p and os.path.exists(p): return p
    sys.exit("Godot not found: set GODOT")


def commit(): return subprocess.run(["git", "-C", ROOT, "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()


def capture(project, run, size="1280x720", out=None, timeout=20000):
    """One Godot process: one place, one condition, one seed, several cameras."""
    out = out or f"{OUT}/{time.strftime('%m%d-%H%M%S')}_{run['id']}"; os.makedirs(out, exist_ok=True); job = {**run, "out": out, "lab_dir": HERE, "commit": commit(), "stamp": time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime())}; json.dump(job, open(out + "/job.json", "w"), indent=1)
    c = [godot(), "--path", os.path.abspath(project), "-s", HERE + "/capture.gd", "--resolution", size, "--fixed-fps", "30", "--audio-driver", "Dummy", "--", "--lab-job=" + out + "/job.json"] + ([f"--world={run['world']}", f"--time={int(run['hour']):02d}:{int(run['hour'] % 1 * 60):02d}", f"--seed={run['seed']}", "--step=0.0333333", "--no-label"] if "world" in run else []) + run.get("args", [])
    if platform.system() == "Linux": c = ["xvfb-run", "-a", "-s", f"-screen 0 {size}x24"] + c
    t = time.time(); 
    with open(out + "/log.txt", "w") as f: f.write(" ".join(c) + "\n"); f.flush(); subprocess.run(c, stdout=f, stderr=subprocess.STDOUT, timeout=timeout)
    log = open(out + "/log.txt").read(); ok = os.path.exists(out + "/run.json"); errs = [l for l in log.splitlines() if "ERROR" in l]
    print(f"{run['id']}: {'captured' if ok else 'FAILED'} in {time.time() - t:.0f} s, {len(errs)} engine errors" + ("" if ok else "\n" + "\n".join(log.splitlines()[-15:]))); return out if ok else None


def selftest():
    import detect
    cam = dict(pos=[0, 0, 0], height=1.6, above_ground=True); base = "/".join([OUT, "selftest"]); shutil.rmtree(base, ignore_errors=True)
    runs = [dict(id="faults", condition="faults", seed=1, warmup=5, shots=[dict(cam, id="street", still=4, drive=5, sim=60, settle=4), dict(id="inside", pos=[-14, 3, -2], settle=2, no_road=True)]), dict(id="clean", condition="clean", seed=1, warmup=5, shots=[dict(cam, id="clean", still=3, drive=5, sim=60, settle=4)]), dict(id="night", condition="night", seed=1, warmup=5, shots=[dict(cam, id="dark", light="night", settle=4)])]
    with cf.ThreadPoolExecutor(3) as ex: outs = list(ex.map(lambda r: capture(HERE + "/selftest", r, out=f"{base}/{r['id']}"), runs))
    D = {r["id"]: detect.analyse(o) for r, o in zip(runs, outs)}; F = D["faults"]; want = dict(material="no_material", floating="floating_crate", intersect="poke_through", zfight="zfight_panel", stretch="house_1_1", flicker="", pop="", hole="", roadstep="", collision="agents 0 and 1", stuck="agent 1", camera="house_0_-1", repeat="ground"); bad = 0
    for k, n in want.items():
        hit = [r for r in F if r["kind"] == k and n in r["object"]]; bad += not hit; print(f"  {'found ' if hit else 'MISSED'} {k:10s} {hit[0]['text'] if hit else n}")
    hit = [r for r in D["night"] if r["kind"] == "crushed"]; bad += not hit; print("  found  crushed" if hit else "  MISSED crushed")
    import numpy as np; from PIL import Image
    g = np.linspace(60, 90, 1280)[None] + np.linspace(0, 12, 720)[:, None]; rng = np.random.default_rng(0)
    for nm, a in (("bands", np.round(g / 3) * 3), ("smooth", g + rng.normal(0, .6, g.shape))):
        os.makedirs(f"{base}/{nm}", exist_ok=True); Image.fromarray(np.repeat(a[..., None], 3, 2).round().astype(np.uint8)).save(f"{base}/{nm}/a.png"); R = detect.Report(f"{base}/{nm}", {}); detect.picture(R, dict(id=nm), None, "a.png", None, "day"); ok = bool([r for r in R.rows if r["kind"] == "banding"]) == (nm == "bands"); bad += not ok; print("  " + ("right " if ok else "WRONG ") + " banding on " + nm)
    from PIL import ImageDraw
    big = Image.new("L", (5120, 2880), 60); dr = ImageDraw.Draw(big); rg = np.random.default_rng(1)
    for _ in range(40): x, y, t = rg.uniform(0, 5120), rg.uniform(0, 2880), rg.uniform(0, 6.28); dr.line((x, y, x + 3000 * np.cos(t), y + 3000 * np.sin(t)), fill=200, width=60)
    js = [detect.jagged(np.asarray(big.resize((1280, 720), f), np.float32))[0] for f in (Image.NEAREST, Image.BOX)]; ok = js[0] > detect.JAG > js[1]; bad += not ok; print(f"  {'right ' if ok else 'WRONG '} jagged on lines without ({js[0]:.2f} px) and with smoothing ({js[1]:.2f} px)")
    def moving(dx, f):                                     # oversized lines, thick and hair-thin, that travel by a part of a pixel per frame
        im = Image.new("L", (5120, 2880), 70); dr = ImageDraw.Draw(im); g = np.random.default_rng(2)
        for _ in range(30): x, y, t, c = g.uniform(0, 5120), g.uniform(0, 2880), g.uniform(0, 6.28), int(g.integers(130, 220)); dr.line((x + dx * 8, y, x + dx * 8 + 2600 * np.cos(t), y + 2600 * np.sin(t)), fill=c, width=int(g.choice([6, 10, 40, 90])))
        return np.asarray(im.resize((640, 360), Image.NEAREST) if f == "no" else im.resize((640 * f, 360 * f), Image.NEAREST).resize((640, 360), Image.BOX), np.float32)
    y, x = np.mgrid[6:354, 10:620].astype(float)
    for f, want_bad in (("no", True), (2, False), (8, False)):
        A = [moving(.37 * q, f) for q in range(6)]; C = [detect.soft(q) for q in A]; sh = []
        for i in range(1, 5): c = (detect.ndi.maximum_filter(A[i], 5) - detect.ndi.minimum_filter(A[i], 5))[6:354, 10:620]; e = detect.spike(detect.at(C[i - 1], x - .37, y), detect.at(C[i], x, y), detect.at(C[i + 1], x + .37, y)); sh.append(e[c > 30].mean() / c[c > 30].mean())
        hd = detect.hard(A[3], np.ones(A[3].shape, bool))[0]; s = float(np.mean(sh)); ok = (hd > detect.HARD) == want_bad and (s > detect.SHIMMER) == want_bad; bad += not ok; print(f"  {'right ' if ok else 'WRONG '} moving lines, {f if f != 8 else 'full'} smoothing: {100 * hd:.0f} % one-pixel edges, shimmer {100 * s:.2f} % of contrast")
    false = [r for r in D["clean"] if r["kind"] != "repeat"]; bad += len(false); print(f"  {len(false)} false alarms on the clean street (its paving really does repeat; that is not counted)"); [print("    ", r["kind"], r["object"], r["pos"], r["text"]) for r in false]
    print("SELF-TEST", "PASSED" if not bad else f"FAILED ({bad})"); return bad


def run(a):
    import detect
    C = json.load(open(HERE + "/cameras.json")); runs = [r for r in C["runs"] if not a.only or r["id"] in a.only.split(",")]; done = []
    for r in runs:
        r = {**C.get("defaults", {}), **r}; r["shots"] = [{**C.get("shot_defaults", {}), "light": r.get("light", "day"), **C["shots"].get(s, {}), "id": f"{r['id']}_{s}"} for s in r["shots"] if not a.shots or s in a.shots.split(",")]
        if a.quick: [s.update(still=0, drive=0, sim=0) for s in r["shots"]]
        o = capture(a.project, r, a.size)
        if o:
            D = detect.analyse(o); done.append(o)
            if r.get("geo") and os.path.isdir(f"{ROOT}/cache/geo/{r['geo']}"): import buildings; buildings.main(o, r["geo"]); D = sorted(json.load(open(o + "/defects.json")), key=lambda d: -d["severity"])
            D = [d for d in D if not d.get("standin")]; print(f"  {len(D)} faults", *(f"\n  {d['severity']:4.1f} {d['owner']:9s} {d['kind']:10s} {d['shot']:26s} {d['text']}" for d in D[:a.show]))
    return done


if __name__ == "__main__":
    p = argparse.ArgumentParser(); p.add_argument("what", choices=["selftest", "run", "report", "analyse"]); p.add_argument("runs", nargs="*"); p.add_argument("--project", default=ROOT + "/Runtime/app"); p.add_argument("--only"); p.add_argument("--shots"); p.add_argument("--size", default="2560x1440"); p.add_argument("--trial", help="name: results go to cache/lab_trial/<name>/ and stay out of the reports"); p.add_argument("--quick", action="store_true"); p.add_argument("--show", type=int, default=12); a = p.parse_args()
    if a.what == "selftest": import buildings; sys.exit(bool(selftest()) | bool(buildings.selftest()))
    if a.what == "run":
        if a.trial: OUT = f"{ROOT}/cache/lab_trial/{a.trial}"
        run(a)
    if a.what == "analyse":
        import detect; [print(o, len(detect.analyse(o))) for o in a.runs]
    if a.what == "report": import report; report.main()
