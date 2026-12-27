"""Is the road graph on this computer the one that today's sources make?   python3 Runtime/director/fresh.py miami          exit 0 yes, 1 no (says why)
                                                                          python3 Runtime/director/fresh.py miami --stamp  after build_all.sh: remembers what it was made from
27 December: only the city's network.json was compared. It had not changed, but the programs that make the graph and the published drive had: the Porsche drove
the drive of two days before through a city built for the new one, 60 m of it inside a bridge wall (km 26.55)."""
import glob, hashlib, json, os, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, "..", ".."); md5 = lambda f: hashlib.md5(open(f, "rb").read()).hexdigest()


def sources(p):
    """What the graph and the drive are made from; not paths/<place>.json itself, which make_path.py writes again."""
    F = glob.glob(f"{HERE}/*.py") + [f"{HERE}/places.json", f"{HERE}/paths/points.json"] + glob.glob(f"{HERE}/paths/{p}.*.json")
    return {os.path.relpath(f, HERE): md5(f) for f in sorted(F) if os.path.exists(f) and os.path.basename(f) not in ("fresh.py", "built.py") and not f.endswith(".tilt.json")}      # the tilt is made FROM the graph


def stale(p):
    """One line per reason to build the graph again."""
    c = os.path.join(ROOT, "cache", "director", p); net = os.path.join(ROOT, "cache", "worldgen", p, "network.json"); out = []
    try: b = open(c + ".p9g", "rb").read(); g = json.loads(b[12:12 + struct.unpack("<I", b[8:12])[0]])
    except OSError: return ["there is no graph"]
    if os.path.exists(net) and g.get("network", {}).get("md5") != md5(net): out.append("it lies on other roads than the city")
    try: s = json.load(open(c + ".sources.json"))
    except (OSError, ValueError): return out + ["nobody knows what it was made from"]
    if s.get("graph") != hashlib.md5(b).hexdigest(): out.append("it was changed since")
    now = sources(p); new = sorted(k for k in set(now) | set(s["sources"]) if now.get(k) != s["sources"].get(k))
    if new: out.append("newer: " + ", ".join(new))
    try: J = json.load(open(f"{HERE}/paths/{p}.json"))["edges"]; D = [d["edges"] for d in json.load(open(c + ".ambient.json"))["drives"].values()]
    except (OSError, KeyError, ValueError): return out + ["the drive cannot be read"]
    if J not in D: out.append("the published drive is another one")
    return out


if __name__ == "__main__":
    p = sys.argv[1]
    if "--stamp" in sys.argv:
        c = os.path.join(ROOT, "cache", "director", p); json.dump({"graph": md5(c + ".p9g"), "sources": sources(p)}, open(c + ".sources.json", "w"), indent=1); sys.exit()
    why = stale(p)
    if why: print(f"road graph of {p}: " + "; ".join(why))
    sys.exit(bool(why))
