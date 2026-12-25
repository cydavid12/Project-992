#!/usr/bin/env python3
"""What the Mac package may contain. Miami only, and only when the road graph and the city belong together.
A home-directory path or a symlink is refused: the zip must not carry this machine.
Usage: pack_check.py plan SRC DEST [--local] | pck FILE [--strict] | scan ROOT | sizes ROOT | selftest
--local: an app that stays on this Mac. Paths and links are only noted then (links are copied as files). --strict: for a zip that leaves it.
"""
import hashlib, json, os, shutil, struct, sys
NEEDLES = (b"/Users/", b"/home/", b"/root/", b"PRIVATE KEY", b"BEGIN OPENSSH PRIVATE")
SKIP_SUFFIX = (".pck", ".metallib", ".dylib", ".so")  # the engine binary, not our data; it can contain path strings of its own
SKIP_NAME = {"Project 992"}


def header(blob):
    if len(blob) < 12 or blob[:4] != b"P9DG": return None
    n = struct.unpack("<I", blob[8:12])[0]
    if 12 + n > len(blob): return None
    try: return json.loads(blob[12:12 + n])
    except json.JSONDecodeError: return None


def network_of(meta):
    return str((meta or {}).get("network", {}).get("md5", ""))


def _needles(path):
    prev = b""
    with open(path, "rb") as f:
        while True:
            b = f.read(1 << 20)
            blob = prev + b
            for n in NEEDLES:
                if n in blob: return True
            if not b: return False
            prev = blob[-80:]


def _links(root):
    bad = []
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        for name in list(dirnames) + filenames:
            if os.path.islink(os.path.join(dirpath, name)): bad.append(os.path.relpath(os.path.join(dirpath, name), root))
    return bad


def check_miami(d, local=False):
    """Errors (must stop) and warnings (cannot be checked)."""
    err, warn = [], []
    if _links(d): (warn if local else err).append("miami contains a symlink")
    wj = os.path.join(d, "world.json")
    if not os.path.isfile(wj) or os.path.islink(wj): return err + ["miami has no world.json"], warn
    try: world = json.load(open(wj))
    except (OSError, json.JSONDecodeError): return err + ["miami world.json cannot be read"], warn
    there = str(world.get("network_md5", "")) if isinstance(world, dict) else ""
    gj = os.path.join(d, "director.p9g")
    if not os.path.isfile(gj):
        if there: err.append("miami has a city but no road graph")
        else: warn.append("miami has no road graph and the city does not name its roads")
        return err, warn
    blob = open(gj, "rb").read(); meta = header(blob)
    if meta is None: return err + ["director.p9g is not a road graph"], warn
    here = network_of(meta)
    if there and here and there != here: err.append("the city was built from roads %s, the graph from %s" % (there[:8], here[:8]))
    elif there and not here: err.append("the graph was built without the city's roads")
    elif here and not there: warn.append("the city does not name its roads")
    digest = hashlib.md5(blob).hexdigest()
    for name in sorted(os.listdir(d)):
        if not name.endswith(".path.json") and name != "director.ambient.json": continue
        try: doc = json.load(open(os.path.join(d, name)))
        except (OSError, json.JSONDecodeError):
            err.append("%s cannot be read" % name); continue
        drives = doc.get("drives", {}) if name.endswith("ambient.json") else {"": doc}
        if not isinstance(drives, dict): err.append("%s has no drives" % name); continue
        for k, drive in drives.items():
            if not isinstance(drive, dict) or "graph" not in drive: continue
            g = drive["graph"]
            if str(g.get("md5", "")) != digest: err.append("the drive %s belongs to another road graph" % (k or name))
            if str(g.get("network_md5", "")) != here: err.append("the drive %s was made on other roads than its graph" % (k or name))
            if int(g.get("edges", -1)) != int(meta.get("edges", -2)) or int(g.get("lanes", -1)) != int(meta.get("lanes", -2)):
                err.append("the drive %s does not match the graph's roads" % (k or name))
    files = [os.path.join(d, n) for n in os.listdir(d) if os.path.isfile(os.path.join(d, n)) and not os.path.islink(os.path.join(d, n))]
    if any(_needles(p) for p in files): (warn if local else err).append("miami carries a home-directory path or key material")
    return err, warn


def plan(src, dest, local=False):
    """Copy only miami into dest. Returns (errors, warnings, skipped)."""
    if not os.path.isdir(src): return ["no worlds directory"], [], []
    names = sorted(n for n in os.listdir(src) if os.path.isdir(os.path.join(src, n)) and not n.startswith("."))
    skipped = [n for n in names if n != "miami"]
    if "miami" not in names: return [], ["no Miami city"], skipped
    err, warn = check_miami(os.path.join(src, "miami"), local)
    if err: return err, warn, skipped
    os.makedirs(dest, exist_ok=True)
    out = os.path.join(dest, "miami")
    if os.path.isdir(out): shutil.rmtree(out)
    shutil.copytree(os.path.join(src, "miami"), out, symlinks=False, ignore=shutil.ignore_patterns("*.uid", ".DS_Store", "*.import"))
    return [], warn, skipped


MUST = ("skyline/pack.bin", "skyline/facade.gdshader", "director/climate.json", "director/events.json", "director/paths/miami.json", "native/bin/p992.gdextension", "light/data/stars.bin")
OTHERS = ("nocturne", "norway", "iceland", "swiss-alps", "amalfi", "elysium", "dubai", "new-york", "tokyo", "miami-long")


def pck_files(path):
    """{name: size} of a Godot 4 pack (format 2 and later)."""
    with open(path, "rb") as f:
        magic, ver, _, _, _ = struct.unpack("<4sIIII", f.read(20))
        if magic != b"GDPC" or ver < 2: raise ValueError("not a Godot 4 pack")
        f.read(12)
        if ver >= 3: f.seek(struct.unpack("<Q", f.read(8))[0])
        else: f.read(64)
        out = {}
        for _ in range(struct.unpack("<I", f.read(4))[0]):
            n = f.read(struct.unpack("<I", f.read(4))[0]).rstrip(b"\0").decode()
            out[n.replace("res://", "")] = struct.unpack("<QQ16sI", f.read(36))[1]
        return out


def check_pck(path, strict=False):
    """(errors, notes): what the app needs is inside, what only other places need is not, and in a strict check no private path."""
    try: files = pck_files(path)
    except (OSError, ValueError, struct.error) as e: return ["the pack cannot be read: %s" % e], []
    err = ["%s is not in the pack" % m for m in MUST if m not in files]
    err += ["%s belongs to another place" % n for n in sorted(files) if n.startswith(("director/paths/", "director/graphs/")) and os.path.basename(n).startswith(OTHERS)]
    err += ["%s does not belong in the pack" % n for n in sorted(files) if n.startswith(("tests/", "tools/", "build/", "world/"))]
    group = {}
    for n, z in files.items(): k = n.split("/")[0] if "/" in n else "."; group[k] = group.get(k, 0) + z
    notes = ["%d files" % len(files)] + ["%s %d bytes" % (k, group[k]) for k in sorted(group, key=group.get, reverse=True)]
    if _needles(path): (err if strict else notes).append("the pack holds a home-directory path or key material")
    return err, notes


def scan(root):
    """Private paths in what we added. Skips the engine binary."""
    bad = []
    worlds = None
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        base = os.path.basename(dirpath)
        if base == "worlds" and os.path.basename(os.path.dirname(dirpath)) == "Resources": worlds = dirpath
        for name in list(dirnames):
            if os.path.islink(os.path.join(dirpath, name)): bad.append("symlink " + os.path.relpath(os.path.join(dirpath, name), root))
        for name in filenames:
            p = os.path.join(dirpath, name)
            if os.path.islink(p): bad.append("symlink " + os.path.relpath(p, root)); continue
            if name in SKIP_NAME or name.endswith(SKIP_SUFFIX): continue
            if _needles(p): bad.append("private path or key material in " + os.path.relpath(p, root))
    if worlds:
        for n in os.listdir(worlds):
            if n != "miami" and not n.startswith("."): bad.append("worlds/%s is not Miami" % n)
    return bad


def sizes(root):
    total = miami = pck = helper = 0
    for dirpath, _, filenames in os.walk(root):
        for name in filenames:
            p = os.path.join(dirpath, name)
            if os.path.islink(p): continue
            n = os.path.getsize(p); total += n
            rel = os.path.relpath(p, root)
            if "/worlds/miami/" in "/" + rel.replace(os.sep, "/") + "/" or rel.replace(os.sep, "/").startswith("miami/"): miami += n
            if name.endswith(".pck"): pck += n
            if name == "libp992.dylib": helper += n
    return "stage_bytes %d\nmiami_bytes %d\npck_bytes %d\nhelper_bytes %d\n" % (total, miami, pck, helper)


def _p9g(network, edges=4, lanes=6):
    meta = {"edges": edges, "lanes": lanes, "network": {"md5": network}}
    js = json.dumps(meta, separators=(",", ":")).encode(); js += b" " * (-len(js) % 4)
    return b"P9DG" + struct.pack("<II", 1, len(js)) + js


def selftest():
    import tempfile
    n = bad = 0
    def ok(c, what):
        nonlocal n, bad
        n += 1
        if not c: bad += 1; print("FAIL", what)
    net, other = "a" * 32, "b" * 32
    with tempfile.TemporaryDirectory() as t:
        src, dest = os.path.join(t, "worlds"), os.path.join(t, "out")
        miami = os.path.join(src, "miami"); os.makedirs(miami)
        blob = _p9g(net); digest = hashlib.md5(blob).hexdigest()
        open(os.path.join(miami, "director.p9g"), "wb").write(blob)
        json.dump({"schema": 1, "network_md5": net, "tile_size": 256}, open(os.path.join(miami, "world.json"), "w"))
        json.dump({"graph": {"edges": 4, "lanes": 6, "md5": digest, "network_md5": net}}, open(os.path.join(miami, "director.path.json"), "w"))
        open(os.path.join(miami, "editor.uid"), "w").write("1")
        os.makedirs(os.path.join(src, "norway"))
        err, warn, skip = plan(src, dest)
        ok(err == [] and skip == ["norway"] and os.path.isdir(os.path.join(dest, "miami")) and not os.path.isdir(os.path.join(dest, "norway")), "only miami is copied, %s %s" % (err, skip))
        ok(not os.path.exists(os.path.join(dest, "miami", "editor.uid")), "editor crumbs are not packed")
        ok(scan(dest) == [], "a good miami has nothing private: %s" % scan(dest))
        stage_app = os.path.join(t, "stage", "Project 992.app", "Contents", "Resources", "worlds")
        os.makedirs(os.path.join(stage_app, "miami")); os.makedirs(os.path.join(stage_app, "tokyo"))
        ok(any("not Miami" in s for s in scan(os.path.join(t, "stage"))), "a staged city other than miami stops the pack")
        json.dump({"network_md5": other}, open(os.path.join(miami, "world.json"), "w"))
        err, _, _ = plan(src, os.path.join(t, "out2"))
        ok(any("roads" in e for e in err), "mismatched roads stop the pack: %s" % err)
        json.dump({"schema": 1, "network_md5": net}, open(os.path.join(miami, "world.json"), "w"))
        json.dump({"graph": {"edges": 4, "lanes": 6, "md5": "0" * 32, "network_md5": net}}, open(os.path.join(miami, "director.path.json"), "w"))
        err, _, _ = plan(src, os.path.join(t, "out3"))
        ok(any("another road graph" in e for e in err), "a drive from another graph stops the pack")
        json.dump({"graph": {"edges": 9, "lanes": 6, "md5": digest, "network_md5": net}}, open(os.path.join(miami, "director.path.json"), "w"))
        err, _, _ = plan(src, os.path.join(t, "out4"))
        ok(any("does not match" in e for e in err), "a drive with other roads stops the pack")
        os.remove(os.path.join(miami, "director.p9g"))
        json.dump({"network_md5": net}, open(os.path.join(miami, "world.json"), "w"))
        err, _, _ = plan(src, os.path.join(t, "out5"))
        ok(any("no road graph" in e for e in err), "a city without its graph stops the pack")
        open(os.path.join(miami, "director.p9g"), "wb").write(blob)
        json.dump({"schema": 1, "network_md5": net, "note": "/Users/someone/city"}, open(os.path.join(miami, "world.json"), "w"))
        err, _, _ = plan(src, os.path.join(t, "out6"))
        ok(any("home-directory" in e for e in err) and all("/Users/" not in e for e in err), "a home path stops the pack and is not repeated")
        os.symlink(os.path.join(src, "norway"), os.path.join(miami, "alias"))
        json.dump({"schema": 1, "network_md5": net}, open(os.path.join(miami, "world.json"), "w"))
        err, _, _ = plan(src, os.path.join(t, "out7"))
        ok(any("symlink" in e for e in err), "a symlink stops the pack")
        json.dump({"graph": {"edges": 4, "lanes": 6, "md5": digest, "network_md5": net}}, open(os.path.join(miami, "director.path.json"), "w"))
        err, warn, _ = plan(src, os.path.join(t, "out8"), True)
        ok(err == [] and any("symlink" in w for w in warn), "a link is only noted for an app that stays here: %s" % err)
        def pack(names, body=b""):
            head = struct.pack("<4sIIIIIQQ", b"GDPC", 3, 4, 8, 0, 0, 0, 104) + b"\0" * 64
            d = struct.pack("<I", len(names))
            for x in names: b = x.encode(); b += b"\0" * (-len(b) % 4); d += struct.pack("<I", len(b)) + b + struct.pack("<QQ16sI", 0, 7, b"", 0)
            p = os.path.join(t, "x.pck"); open(p, "wb").write(head + d + body); return p
        ok(check_pck(pack(MUST))[0] == [], "a full pack is good: %s" % (check_pck(pack(MUST)),))
        ok(any("skyline" in e for e in check_pck(pack(MUST[1:]))[0]), "a pack without the skyline stops")
        ok(any("another place" in e for e in check_pck(pack(MUST + ("director/paths/tokyo.json",)))[0]), "another place's drive stops the pack")
        ok(any("home-directory" in e for e in check_pck(pack(MUST, b"/Users/someone"), True)[0]) and check_pck(pack(MUST, b"/Users/someone"))[0] == [], "a private path in the pack stops a zip, not a local app")
        ok(check_pck(os.path.join(miami, "world.json"))[0] != [], "a broken pack is reported")
        stage = os.path.join(t, "stage"); os.makedirs(stage, exist_ok=True)
        open(os.path.join(stage, "Project 992"), "wb").write(b"engine /Users/not-ours ")
        open(os.path.join(stage, "note.txt"), "w").write("built at /home/someone\n")
        found = scan(stage)
        ok(any("note.txt" in s for s in found) and not any("Project 992" in s for s in found), "scan reads our files and skips the engine binary: %s" % found)
        text = sizes(stage)
        ok(text.startswith("stage_bytes ") and "miami_bytes 0" in text, "sizes are written: %s" % text.strip())
        import subprocess
        r = subprocess.run([sys.executable, __file__, "sizes", stage], capture_output=True, text=True)
        ok(r.returncode == 0 and "stage_bytes" in r.stdout, "sizes command")
        err, warn, skip = plan(os.path.join(t, "empty"), dest)
        ok(err == ["no worlds directory"], "missing worlds directory is reported")
    print("pack_check: %d checks, %d failed" % (n, bad))
    return bad


def main(argv):
    if len(argv) < 2: return sys.exit(__doc__)
    cmd = argv[1]
    if cmd == "selftest": return selftest()
    if cmd == "plan" and len(argv) >= 4:
        err, warn, skip = plan(argv[2], argv[3], "--local" in argv)
        for w in warn: print("warning:", w)
        for s in skip: print("not packed:", s)
        if err:
            for e in err: print("error:", e)
            return 1
        miami = os.path.join(argv[3], "miami")
        print("miami %d bytes" % (sum(os.path.getsize(os.path.join(r, f)) for r, _, fs in os.walk(miami) for f in fs) if os.path.isdir(miami) else 0))
        return 0
    if cmd == "pck" and len(argv) >= 3:
        err, notes = check_pck(argv[2], "--strict" in argv)
        for n in notes: print("note:", n)
        for e in err: print("error:", e)
        return 1 if err else 0
    if cmd == "scan" and len(argv) == 3:
        bad = scan(argv[2])
        for b in bad: print("error:", b)
        return 1 if bad else 0
    if cmd == "sizes" and len(argv) == 3:
        sys.stdout.write(sizes(argv[2])); return 0
    return sys.exit(__doc__)


if __name__ == "__main__":
    sys.exit(main(sys.argv) or 0)
