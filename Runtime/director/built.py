"""The finished set of a place that belongs together: road graph, drive and surroundings.
    python3 Runtime/director/built.py install miami     # Runtime/director/built/miami/ -> cache/director/, checksums compared first
    python3 Runtime/director/built.py pack miami        # the other way, after build_all.sh; only for a finished set (coordinator's exception to "no generated files in git")
Install stops when a file is damaged or when the city on this computer was built from other roads (--anyway installs all the same)."""
import datetime, hashlib, json, lzma, os, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, "..", ".."); CACHE = os.path.join(ROOT, "cache", "director")
CREDIT = "Road data © OpenStreetMap contributors, ODbL 1.0"
md5 = lambda b: hashlib.md5(b).hexdigest()


def network_of(b):
    n = struct.unpack("<I", b[8:12])[0]; return json.loads(b[12:12 + n]).get("network", {}).get("md5", "")


def fits(files, p):
    """One line per thing that does not belong together."""
    g = files[p + ".p9g"]; bad = []
    for k, d in json.loads(files[p + ".ambient.json"]).get("drives", {}).items():
        if d["graph"].get("md5") != md5(g): bad.append(f"the drive {k!r} belongs to another graph")
        if d["graph"].get("network_md5", "") != network_of(g): bad.append(f"the drive {k!r} was made on other built roads")
    return bad


def pack(p):
    out = os.path.join(HERE, "built", p); os.makedirs(out, exist_ok=True); F = {n: open(os.path.join(CACHE, n), "rb").read() for n in (p + ".p9g", p + ".ambient.json", p + ".path.json")}
    bad = fits(F, p) + ([] if network_of(F[p + ".p9g"]) else ["the graph was built without the city's roads"])
    if bad: sys.exit("not packed: " + "; ".join(bad))
    M = dict(place=p, date=datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC"), credit=CREDIT, network_md5=network_of(F[p + ".p9g"]), files={})
    for n, b in F.items():
        z = lzma.compress(b, preset=9); open(os.path.join(out, n + ".xz"), "wb").write(z); M["files"][n] = dict(sha256=hashlib.sha256(b).hexdigest(), md5=md5(b), bytes=len(b), packed_bytes=len(z))
    json.dump(M, open(os.path.join(out, "manifest.json"), "w"), indent=1, ensure_ascii=False); print("packed", p, sum(f["packed_bytes"] for f in M["files"].values()), "bytes")


def install(p, anyway=False):
    src = os.path.join(HERE, "built", p)
    if not os.path.exists(os.path.join(src, "manifest.json")): sys.exit(f"no finished set for {p} in Runtime/director/built: run Runtime/director/build_all.sh {p}")
    M = json.load(open(os.path.join(src, "manifest.json"))); F = {}
    for n, w in M["files"].items():
        try: F[n] = lzma.decompress(open(os.path.join(src, n + ".xz"), "rb").read())
        except (OSError, lzma.LZMAError) as x: sys.exit(f"not installed: {n}.xz cannot be read ({x})")
        if hashlib.sha256(F[n]).hexdigest() != w["sha256"]: sys.exit(f"not installed: {n} does not match its checksum")
    bad = fits(F, p); net = os.path.join(ROOT, "cache", "worldgen", p, "network.json"); world = os.path.join(ROOT, "cache", "worlds", p, "world.json"); there = ""
    if os.path.exists(world): there = json.load(open(world)).get("network_md5", "")
    if not there and os.path.exists(net): there = md5(open(net, "rb").read())
    if bad: sys.exit("not installed: " + "; ".join(bad))
    if there and there != M["network_md5"]:
        print(f"the city on this computer was built from roads {there[:8]}, this set from {M['network_md5'][:8]}: run Runtime/director/build_all.sh {p} instead")
        if not anyway: sys.exit(1)
    os.makedirs(CACHE, exist_ok=True)
    for n, b in F.items():
        t = os.path.join(CACHE, n + ".part"); open(t, "wb").write(b); os.replace(t, os.path.join(CACHE, n))
    print("installed", p, M["date"], "graph", M["files"][p + ".p9g"]["md5"][:8], "roads", M["network_md5"][:8], "|", M["credit"])


if __name__ == "__main__":
    if len(sys.argv) < 3 or sys.argv[1] not in ("pack", "install"): sys.exit(__doc__)
    pack(sys.argv[2]) if sys.argv[1] == "pack" else install(sys.argv[2], "--anyway" in sys.argv)
