"""Checks what the steps made before any time goes into pictures: validate.py PLACE. With --pack: puts the built world into one zip for the Mac."""
import json, os, subprocess, sys, zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); place = sys.argv[1]; W = f"{ROOT}/cache/worlds/{place}"; bad = []


def world():
    d = json.load(open(W + "/world.json")); seen = set(); total = 0
    for k in ("schema", "slug", "lat", "lon", "utc_offset_hours", "tile_size", "tiles"):
        if k not in d: bad.append(f"world.json has no '{k}'")
    if d.get("slug") != place: bad.append(f"world.json is for {d.get('slug')}")
    if not d.get("tiles"): bad.append("world.json lists no tiles")
    for t in d.get("tiles", []):
        at = (t["x"], t["y"]); far = 0; last = None
        if at in seen: bad.append(f"tile {at} twice")
        seen.add(at)
        for l in t["lods"]:
            f = f"{W}/{l['file']}"
            if not os.path.isfile(f) or os.path.getsize(f) < 200: bad.append(f"missing or empty: {l['file']}")
            if l["max_distance"] <= far: bad.append(f"{l['file']}: distances do not grow")
            if last is not None and l["bytes"] > last: bad.append(f"{l['file']}: farther level is heavier than the nearer one")
            far, last = l["max_distance"], l["bytes"]
        total += t["lods"][0]["bytes"] if t["lods"] else 0
    print(f"world: {len(seen)} tiles, {total / 1e6:.0f} MB if every nearest level were loaded")


def assets():
    """Licences, credits and real names: all rules live in check_assets.py."""
    r = subprocess.run([sys.executable, ROOT + "/Runtime/tech/check_assets.py"], capture_output=True, text=True); L = r.stdout.splitlines()
    print("\n".join(L[:1] + L[-1:])); F = [l[5:] for l in L if l.startswith("BAD ")]
    if r.returncode: bad.extend(F or ["check_assets.py failed: " + r.stderr[-300:]])


def logic():
    r = subprocess.run(["timeout", "240", "godot", "--headless", "--path", ROOT + "/Runtime/app", "-s", "tests/run.gd"], capture_output=True, text=True); t = r.stdout + r.stderr
    print("\n".join(t.splitlines()[-3:]))
    if r.returncode or "SCRIPT ERROR" in t: bad.append(f"app logic tests failed (exit {r.returncode}): " + " / ".join(l for l in t.splitlines() if "FAIL" in l or "SCRIPT ERROR" in l)[:600])


def pack():
    z = f"{ROOT}/cache/tech/{place}/Project-992-world-{place}.zip"; shared = f"{ROOT}/cache/worlds/shared"; n = 0
    with zipfile.ZipFile(z + ".new", "w", zipfile.ZIP_STORED) as o:                    # already compressed inside
        for base in [W] + ([shared] if os.path.isdir(shared) else []):
            for d, _, fs in sorted(os.walk(base)):
                for f in sorted(fs): p = os.path.join(d, f); o.write(p, "worlds/" + os.path.relpath(p, f"{ROOT}/cache/worlds")); n += 1
    os.replace(z + ".new", z); print(f"{os.path.relpath(z, ROOT)}: {n} files, {os.path.getsize(z) / 1e6:.0f} MB; unpack into ~/Library/Application Support/Project 992/")


if "--pack" in sys.argv: pack()
else: world(); assets(); logic()
if len(bad) > 40: print(len(bad), "faults, the first 40:")
for b in bad[:40]: print("BAD ", b)
sys.exit(bool(bad))
