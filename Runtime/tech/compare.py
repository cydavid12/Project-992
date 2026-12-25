"""Lab pictures of one place, and what changed since the last accepted result.
  compare.py PLACE --capture              all lab runs of this world (P992_RUNS=ocean_day,bay_day for some, P992_LAB=--quick without the long sequences)
  compare.py PLACE                        faults and pictures against accepted/PLACE.json; exit 1 if something got worse
  compare.py PLACE --accept "reviewer"    the newest result becomes the accepted one. Only for a reviewer who did not make the work
"""
import argparse, glob, json, os, shutil, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); LAB = ROOT + "/Runtime/lab"
p = argparse.ArgumentParser(); p.add_argument("place"); p.add_argument("--capture", action="store_true"); p.add_argument("--accept", metavar="REVIEWER"); a = p.parse_args()
OUT = f"{ROOT}/cache/tech/{a.place}/lab"; OK = f"{HERE}/accepted/{a.place}.json"; PICS = f"{ROOT}/cache/tech/{a.place}/accepted"; os.makedirs(OUT, exist_ok=True)


def capture():
    runs = [r["id"] for r in json.load(open(LAB + "/cameras.json"))["runs"] if (r.get("world") or r["slug"]) == a.place]; want = [x for x in os.environ.get("P992_RUNS", "").split(",") if x]
    runs = [r for r in runs if not want or r in want]; got = {}
    if not runs: sys.exit(f"the lab has no cameras for {a.place} (Runtime/lab/cameras.json)")
    for r in runs:
        t = time.time(); q = subprocess.run([sys.executable, LAB + "/lab.py", "run", "--only", r, *os.environ.get("P992_LAB", "").split()], capture_output=True, text=True); new = [d for d in glob.glob(f"{ROOT}/cache/lab/*_{r}") if os.path.getmtime(d) >= t - 1 and os.path.exists(d + "/defects.json")]
        print(q.stdout[-1500:], flush=True)
        if q.returncode or not new: print(q.stderr[-1500:]); sys.exit(f"{r}: no result")
        got[r] = os.path.relpath(max(new, key=os.path.getmtime), ROOT)
    json.dump(got, open(OUT + "/runs.json", "w"), indent=1)


def summary():
    """Per run: worst severity and number of faults of each kind; stand-ins do not count."""
    S = {}
    for r, d in json.load(open(OUT + "/runs.json")).items():
        k = {}
        for f in json.load(open(f"{ROOT}/{d}/defects.json")):
            if not f.get("standin"): e = k.setdefault(f"{f['owner']}/{f['kind']}", [0, 0]); e[0] = max(e[0], round(f["severity"], 1)); e[1] += 1
        S[r] = k
    return S


def pictures(run):
    return {os.path.relpath(f, f"{ROOT}/{run}"): f for f in sorted(glob.glob(f"{ROOT}/{run}/**/*.png", recursive=True)) if "/crops/" not in f and os.path.basename(f) in ("still.png", "00.png", "0.png", "a.png") or os.path.dirname(f) == f"{ROOT}/{run}"}


def compare():
    now = summary(); runs = json.load(open(OUT + "/runs.json")); total = {r: round(sum(v[0] for v in k.values()), 1) for r, k in now.items()}
    if not os.path.exists(OK): print("nothing accepted yet for this place; now:", total, "\nafter a review: Runtime/tech/build.sh", a.place, '--accept "reviewer"'); return 0
    old = json.load(open(OK)); worse = []
    print(f"accepted {old['when']} by {old['reviewer']}")
    for r, k in now.items():
        if r not in old["faults"]: print(f"  {r}: new run, nothing to compare"); continue
        o = old["faults"][r]
        for n in sorted(set(k) | set(o)):
            (s1, c1), (s0, c0) = k.get(n, [0, 0]), o.get(n, [0, 0])
            if s1 > s0 + .5 or (s1 >= s0 and c1 > c0 * 1.2 + 1): worse.append(f"{r}: {n} worst {s0} -> {s1}, count {c0} -> {c1}")
            elif s1 < s0 - .5 or c1 < c0: print(f"  better {r}: {n} worst {s0} -> {s1}, count {c0} -> {c1}")
    for r in old["faults"]:
        if r not in now: print(f"  {r}: accepted before, not captured this time")
    for w in worse: print("  WORSE ", w)
    from PIL import Image
    rows = []
    for r, d in runs.items():
        for n, f in pictures(d).items():
            q = f"{PICS}/{r}/{n}"
            if os.path.exists(q): rows.append([Image.open(x).convert("RGB").resize((480, 270)) for x in (q, f)])
    if rows:
        s = Image.new("RGB", (966, 276 * len(rows[:12])))
        for i, (x, y) in enumerate(rows[:12]): s.paste(x, (0, i * 276)); s.paste(y, (486, i * 276))
        s.save(OUT + "/before_after.jpg", quality=88); print("pictures, accepted left, new right:", os.path.relpath(OUT, ROOT) + "/before_after.jpg")
    print("no fault got worse" if not worse else f"{len(worse)} faults got worse"); return bool(worse)


def accept():
    now = summary(); shutil.rmtree(PICS, ignore_errors=True)
    for r, d in json.load(open(OUT + "/runs.json")).items():
        for n, f in pictures(d).items(): os.makedirs(os.path.dirname(f"{PICS}/{r}/{n}"), exist_ok=True); shutil.copy(f, f"{PICS}/{r}/{n}")
    os.makedirs(HERE + "/accepted", exist_ok=True); c = subprocess.run(["git", "-C", ROOT, "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()
    json.dump(dict(place=a.place, reviewer=a.accept, commit=c, when=time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime()), faults=now), open(OK, "w"), indent=1); print("accepted:", os.path.relpath(OK, ROOT))


if a.capture: capture()
elif a.accept: accept()
else: sys.exit(compare())
