"""Says in one line what a build would miss, before it starts (build.sh stops then).

    python3 Runtime/worldgen/wg_inputs.py miami --geo      exit 1 when the prepared geodata belong to an older district file (build.sh prepares them again)
    python3 Runtime/worldgen/wg_inputs.py miami            exit 1 when an input is missing; SEEN=1 skips the comparison with the visibility list
"""
import json
import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wg_common as C                                                    # noqa: E402

R = lambda *p: os.path.join(C.ROOT, *p)


def geo(slug, d):
    """Why the geodata are not those of the district file, or None. Places with their own import module look after themselves."""
    import numpy as np
    g = R("cache", "geo", d["geo_slug"], "place.npz")
    if not os.path.exists(g):
        return "not prepared yet"
    if C.place_module(slug, "geodata"):
        return None
    b, s = d["near_box"], d["near_step"]
    want, have = (round((b[3] - b[1]) / s) + 1, round((b[2] - b[0]) / s) + 1), np.load(g)["t0_z"].shape
    if have != want:
        return "terrain of %d x %d points, the district wants %d x %d" % (*have, *want)
    src = {**json.load(open(R("World", "geo_sources.json")))["files"], **d.get("files", {})}
    for k in d["near_files"]:
        f = R("cache", "geo", "_dl", src[k].get("as") or k) if k in src else None
        if f and (not os.path.exists(f) or os.path.getmtime(f) > os.path.getmtime(g)):
            return "prepared without the terrain file " + os.path.basename(f)


def missing(slug, d):
    if not shutil.which("timeout"):
        yield "timeout (GNU coreutils)"
    if not shutil.which(os.environ.get("GODOT", "godot")):
        yield "Godot (put it on the PATH as godot, or set GODOT)"
    if not os.path.exists(R("Runtime/streets/godot/streets/gen/road_ah.res")):
        yield "the streets (Runtime/streets/prepare.sh bptc 2048)"
    own = C.place_module(slug, "plants")
    if not own:
        if not os.path.exists(R("cache/nature/built/species.json")):
            yield "the plants (Runtime/nature/build_all.sh)"
        if os.environ.get("SEEN") or not all(os.path.exists(R("cache/worldgen", slug, f)) for f in ("plants.json", "seen_plants.npz")):
            try:
                import embreex                                           # noqa: F401
                import numba                                             # noqa: F401
            except ImportError as e:
                yield "%s (python3 -m pip install numba embreex)" % e.name
    a, b = C.measured_files(slug)
    if os.path.exists(a) != os.path.exists(b):
        yield "laser heights: " + os.path.relpath(b if os.path.exists(a) else a, C.ROOT)
    s = os.path.join(C.HERE, "seen_%s.json" % slug)
    p = R("cache", "geo", d["geo_slug"], "place.json")
    if os.path.exists(s) and os.path.exists(p) and not os.environ.get("SEEN"):
        want = {k.split("#")[0] for k in json.load(open(s))["houses"]}
        n = len(want & {h["id"] for h in json.load(open(p))["buildings"]})
        if n < .98 * len(want):
            yield "%d of the %d houses the camera sees (other geodata than the visibility list: SEEN=1 measures it again)" % (len(want) - n, len(want))


if __name__ == "__main__":
    slug = sys.argv[1]
    d = C.district(slug)
    if "--geo" in sys.argv:
        w = geo(slug, d)
        if w:
            print("geodata of %s: %s" % (slug, w))
    else:
        w = "; ".join(missing(slug, d))
        if w:
            print("STOP, missing for %s: %s" % (slug, w))
    sys.exit(bool(w))
