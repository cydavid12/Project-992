#!/usr/bin/env python3
"""Exports the Porsche: python3 Runtime/vehicle/export/make.py [final|draft] [--from STAGE] [--done STAGE]
Stages: dump join turn cull mesh atlas bake ao pack. A stage runs again only when its own code or an earlier stage changed (a change in Vehicle/ changes the first one),
--done accepts the files on disk up to and including that stage (for work on the later ones). So after new work on the Blender car this one command is all that is needed. Output: cache/runtime/vehicle/."""
import hashlib, glob, json, os, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", "..", "..")); BL = os.environ.get("BLENDER", "/opt/blender/blender")
PARTS = ["body", "interior", "wheels", "aero", "lights", "details"]             # slowest first


def digest(files, seed=""):
    h = hashlib.sha256(seed.encode())
    for f in sorted(files):
        h.update(os.path.basename(f).encode() + open(f, "rb").read())
    return h.hexdigest()[:16]


def run(cmds, width, log):
    """Commands side by side, at most `width` at a time. The first failure stops the export with the end of its log."""
    def one(c):
        name, args = c; t = time.time(); p = os.path.join(log, name + ".log")
        with open(p, "w") as f:
            rc = subprocess.run(args, cwd=HERE, stdout=f, stderr=subprocess.STDOUT).returncode
        if rc:
            raise SystemExit(f"{name} failed ({rc}), {p}:\n" + open(p).read()[-2500:])
        print(f"  {name} {time.time() - t:.0f} s", flush=True)
    with ThreadPoolExecutor(width) as ex:
        list(ex.map(one, cmds))


def main():
    a = sys.argv[1:]; force = a[a.index("--from") + 1] if "--from" in a else None; done = a[a.index("--done") + 1] if "--done" in a else None; q = "draft" if "draft" in a else "final"
    d = os.path.join(ROOT, "cache", "rtvehicle", q); log = os.path.join(d, "log"); os.makedirs(log, exist_ok=True); out = os.path.join(ROOT, "cache", "runtime", "vehicle")
    bl = lambda s, *x: [BL, "-b", "--factory-startup", "--python-exit-code", "1", "-t", "1", "-P", os.path.join(HERE, s), "--", *map(str, x)]
    py = lambda s, *x: [sys.executable, os.path.join(HERE, s), *map(str, x)]
    levels = range(4); at = ["body", "wheel_F", "wheel_R"]
    bakes = [(f"bake_{l}_{g}_{w}", bl("bake.py", d, l, g, w)) for l in levels for g in at for w in ("color", "orm_r", "orm_m") + (("normal",) if g != "body" else ())]
    stages = [("dump", ["dump.py"], [(f"dump_{p}", bl("dump.py", q, d, p)) for p in PARTS], 5), ("join", ["join.py"], [("join", py("join.py", d))], 1),
              ("turn", ["turn.py"], [("turn", py("turn.py", d))], 1), ("cull", ["cull.py"], [("cull", py("cull.py", d))], 1), ("mesh", ["mesh.py", "chase.py"], [("chase", py("chase.py", d)), ("mesh", py("mesh.py", d, d))], 1),
              ("atlas", ["atlas.py"], [(f"atlas_{l}", py("atlas.py", d, l)) for l in levels], 4), ("bake", ["bake.py"], bakes, 4), ("ao", ["ao.py"], [(f"ao_{l}", py("ao.py", d, l)) for l in levels], 1), ("pack", ["pack.py", "gloss.py", "ground.py"], [("pack", py("pack.py", d, out)), ("ground", py("ground.py", d, os.path.join(out, "ground.png")))], 2)]
    f = os.path.join(d, "stamp.json"); stamp = json.load(open(f)) if os.path.exists(f) else {}
    key = digest(glob.glob(os.path.join(ROOT, "Vehicle", "*.py")) + glob.glob(os.path.join(ROOT, "Vehicle", "*.json")), q); hit = False
    for name, code, cmds, width in stages:
        if done:
            key = digest([os.path.join(HERE, c) for c in code], key); stamp[name] = key; print(name, "taken as done"); done = None if name == done else done; continue
        key = digest([os.path.join(HERE, c) for c in code], key); hit = hit or name == force
        if not hit and stamp.get(name) == key:
            print(name, "unchanged"); continue
        t = time.time(); print(name, flush=True); run(cmds, width, log); stamp[name] = key; json.dump(stamp, open(f, "w")); print(f"{name} done, {time.time() - t:.0f} s", flush=True)


if __name__ == "__main__":
    main()
