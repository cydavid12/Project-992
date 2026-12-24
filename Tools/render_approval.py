"""Approval pictures of the car (owner: w07).

    Tools/bl heavy Tools/render_approval.py -- [--shots rear34,side,front34,pursuit,rear] [--size 2560x1664]
             [--samples 512] [--threshold 0.012] [--env studio|overcast] [--parts ...] [--quality final] [--out DIR] [--force]
Resumable: a finished picture is skipped when its settings and every Vehicle/Tools source it depends on are unchanged;
each picture is written to a temporary name first, so an interrupted render is never mistaken for a finished one.
Previews (<= 960 px, <= 32 samples) may use the light lock. Writes <shot>.png and <shot>.json (settings, seconds).
Default output: <scratch>/approval.
"""
import argparse, glob, hashlib, json, os, sys, time
import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "Vehicle")]
import common, studio  # noqa: E402

SCRATCH = os.environ.get("P992_SCRATCH", "/tmp/claude-0/s/265871169606/scratchpad")
# position, target, lens mm (36 mm sensor), f-stop
SHOTS = {
    "rear34":  ((-5.35, -5.15, 1.05), (0.02, 0.98, 0.60), 47, 11),
    "side":    ((-13.5, 1.22, 0.82), (0.0, 1.22, 0.66), 88, 11),
    "front34": ((-4.35, 8.35, 1.10), (0.0, 1.55, 0.58), 50, 11),
    "pursuit": ((-1.55, -7.10, 1.55), (0.0, 0.60, 0.66), 52, 8),
    "rear":    ((0.0, -9.20, 1.12), (0.0, 0.0, 0.66), 72, 11),
}


def fingerprint():
    h = hashlib.sha256()
    for f in sorted(glob.glob(HERE + "/../Vehicle/*.py") + glob.glob(HERE + "/../Vehicle/*.json") + [HERE + "/studio.py", __file__]):
        h.update(open(f, "rb").read())
    return h.hexdigest()[:16]


def main():
    ap = argparse.ArgumentParser(prog="render_approval.py")
    ap.add_argument("--shots", default="rear34,side,front34,pursuit,rear")
    ap.add_argument("--size", default="2560x1664")
    ap.add_argument("--samples", type=int, default=512)
    ap.add_argument("--threshold", type=float, default=0.012)
    ap.add_argument("--env", choices=("studio", "overcast"), default="studio")
    ap.add_argument("--parts", default=",".join(common.PARTS))
    ap.add_argument("--quality", default="final")
    ap.add_argument("--exposure", type=float, default=0.0)
    ap.add_argument("--out", default=SCRATCH + "/approval")
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    size = tuple(int(v) for v in a.size.split("x"))
    os.makedirs(a.out, exist_ok=True)
    src = fingerprint()
    todo = []
    for s in a.shots.split(","):
        pos, tgt, lens, fs = SHOTS[s]
        want = dict(shot=s, size=list(size), samples=a.samples, threshold=a.threshold, env=a.env, parts=a.parts,
                    quality=a.quality, exposure=a.exposure, source=src)
        png, meta = f"{a.out}/{s}.png", f"{a.out}/{s}.json"
        if not a.force and os.path.exists(png) and os.path.exists(meta):
            old = json.load(open(meta))
            if all(old.get(k) == v for k, v in want.items()):
                print("skip (finished):", s)
                continue
        todo.append((s, want, png, meta))
    if not todo:
        return
    common.clear_scene()
    t = time.time()
    _, built, errors = common.build_car(a.quality, a.parts.split(","))
    build_s = round(time.time() - t, 1)
    print("built", list(built), "errors", errors, build_s, "s")
    keep = set(bpy.data.objects.keys())
    for s, want, png, meta in todo:
        for ob in [o for o in bpy.data.objects if o.name not in keep]:
            bpy.data.objects.remove(ob, do_unlink=True)
        pos, tgt, lens, fs = SHOTS[s]
        cam = studio.camera(s, pos, tgt, lens, fs)
        sc = studio.setup(a.env, cam, size=size, samples=a.samples, threshold=a.threshold, exposure=a.exposure)
        tmp = f"{a.out}/.{s}.partial.png"
        sc.render.filepath = tmp
        t = time.time()
        bpy.ops.render.render(write_still=True)
        want.update(seconds=round(time.time() - t, 1), build_seconds=build_s, built=list(built), errors=errors,
                    threads=sc.render.threads, load=os.getloadavg()[0])
        os.replace(tmp, png)
        json.dump(want, open(meta, "w"), indent=1)
        print("rendered", s, want["seconds"], "s", flush=True)


main()
