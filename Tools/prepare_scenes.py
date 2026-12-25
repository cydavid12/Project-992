"""Which locations can be rendered, and their Motion tracks. The contract is Tools/SCENE_API.md.

python3 Tools/prepare_scenes.py [slug ...]        report; exit 1 if any lacks a usable scene.py. Needs neither Blender nor numpy.
(pack_run.py calls make_track; inside Blender this file runs a scene's own prepare().)
"""
import ast
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from pack_common import BASE_KINDS, LIGHT_BANDS, LOCATIONS, PROJECT, WEATHER, SEGMENT_ID, PrepError, event_problems, read_json, write_json  # noqa: E402

LOCATIONS_ROOT = os.path.abspath(os.environ.get("P992_LOCATIONS") or os.path.join(PROJECT, "Locations"))
KNOWN = {"api", "weather", "light", "track", "samples", "threshold", "interpolate", "movers_note", "events", "chapters"}


def read_scene(slug, root=None):
    """(settings, problems) from the file's text; nothing in it is run."""
    folder = os.path.join(root or LOCATIONS_ROOT, slug)
    path = os.path.join(folder, "scene.py")
    if not os.path.isfile(path):
        return None, ["no scene.py"]
    try:
        with open(path, encoding="utf-8") as f:
            tree = ast.parse(f.read())
    except (SyntaxError, ValueError) as e:
        return None, [f"scene.py does not parse: {e}"]
    bad, scene = [], None
    functions = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
    for n in tree.body:
        if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "SCENE" for t in n.targets):
            try:
                scene = ast.literal_eval(n.value)
            except ValueError:
                bad.append("SCENE must be a plain literal")
    if not isinstance(scene, dict):
        return None, bad or ["SCENE is missing"]
    if scene.get("api") != 1:
        bad.append("SCENE['api'] must be 1")
    bad += [f"unknown key {k!r} in SCENE" for k in scene if k not in KNOWN]
    for k, known in (("weather", WEATHER), ("light", LIGHT_BANDS)):
        if not isinstance(scene.get(k), list) or not scene[k] or any(x not in known for x in scene[k]):
            bad.append(f"SCENE[{k!r}] needs one or more of {sorted(known)}")
    for k, ok in (("samples", lambda v: type(v) is int and 1 <= v <= 4096), ("threshold", lambda v: type(v) in (int, float) and 0 <= v < 1),
                  ("interpolate", lambda v: type(v) is bool)):
        if k in scene and not ok(scene[k]):
            bad.append(f"SCENE[{k!r}] is not usable: {scene[k]!r}")
    args = functions["build"].args if "build" in functions else None
    if args is None or len(args.posonlyargs + args.args) - len(args.defaults) != 3:
        bad.append("needs build(clip, track_dir, quality); further parameters need defaults")
    if "chapters" in scene:
        try:
            scene = dict(scene, route=read_json(os.path.join(folder, scene["chapters"])))
            bad += route_problems(scene["route"])
        except (FileNotFoundError, PrepError, TypeError):
            bad.append(f"route file {scene['chapters']} not found or not readable")
    if "events" in scene:
        events = scene["events"]
        if isinstance(events, str):                       # a JSON file beside scene.py, so that adding events leaves scene.py alone
            try:
                events = read_json(os.path.join(folder, events))
            except (FileNotFoundError, PrepError):
                events = None
                bad.append(f"event file {scene['events']} not found or not readable")
        if events is not None:
            bad += event_problems(events, scene)
            scene = dict(scene, events=events)
        if args and not any(a.arg == "events" for a in args.args + args.kwonlyargs):
            bad.append("has events, so build needs a parameter events=()")
    if "track" in scene:
        if not os.path.isfile(os.path.join(folder, str(scene["track"]))):
            bad.append(f"track file {scene['track']} not found")
    elif "prepare" not in functions and "chapters" not in scene:
        bad.append("needs SCENE['track'] or prepare(track_dir)")
    return scene, bad


def route_problems(route):
    """What can be said about a route without driving it. Motion/route.py checks the rest."""
    chapters, bad = route.get("chapters") if isinstance(route, dict) else None, []
    if not isinstance(chapters, list) or not chapters or not all(isinstance(c, dict) for c in chapters):
        return ["the route file needs a list of chapters"]
    clips = chapters + list(route.get("bridges", []))
    ids = [c.get("id") for c in clips]
    for c in clips:
        i = c.get("id")
        if not (isinstance(i, str) and SEGMENT_ID.match(i) and i.strip(".")) or i in (*BASE_KINDS, "events", "track", "keep", "pack") or ids.count(i) > 1:
            bad.append(f"chapter id {i!r} must be unique, use a-z 0-9 . - and not be a base clip")
        if not all(isinstance(c.get(k), (int, float)) or (k == "s1" and c.get(k) == "end") for k in ("s0", "s1")):
            bad.append(f"chapter {i}: s0 and s1 are metres on the drawn line")
        if not isinstance(c.get("priority", 50), int) or c.get("priority", 50) < 1:
            bad.append(f"chapter {i}: priority is a whole number from 1")
        bad += [f"chapter {i}: unknown {k}" for k, known in (("weather", WEATHER), ("light", LIGHT_BANDS)) if any(x not in known for x in c.get(k, []))]
    return bad


def make_route(slug, out, python=sys.executable):
    """Drives the whole route and writes one track per chapter, bridge and tunnel clip. Returns track.json."""
    scene, _ = read_scene(slug)
    path = os.path.join(LOCATIONS_ROOT, slug, scene["chapters"])
    os.makedirs(out, exist_ok=True)
    r = subprocess.run([python, os.path.join(PROJECT, "Motion", "route.py"), path, out], capture_output=True, text=True)
    with open(os.path.join(out, "track.log"), "w") as f:
        f.write(r.stdout + r.stderr)
    if r.returncode:
        lines = [x for x in r.stdout.splitlines() if "FAIL" in x] or r.stderr.strip().splitlines()[-1:]
        raise PrepError(f"the route of {slug} cannot be driven as it is:\n" + "\n".join(lines))
    return read_json(os.path.join(out, "track.json"))


def make_track(slug, out, blender, python=sys.executable):
    """Motion's files for a location. `blender` is a function (script, args, log) -> exit code, used only for a scene's own prepare()."""
    scene, _ = read_scene(slug)
    folder = os.path.join(LOCATIONS_ROOT, slug)
    os.makedirs(out, exist_ok=True)
    log = os.path.join(out, "track.log")
    if "track" in scene:
        with open(log, "w") as f:
            rc = subprocess.run([python, os.path.join(PROJECT, "Motion", "track.py"), os.path.join(folder, scene["track"]), out], stdout=f, stderr=f).returncode
    else:
        rc = blender(os.path.abspath(__file__), [os.path.join(folder, "scene.py"), out], log)
    if rc:
        with open(log, errors="replace") as f:
            raise PrepError(f"the track of {slug} failed:\n" + "".join(f.readlines()[-8:]))
    return check_track(out)


def event_track(slug, event, base, out, python=sys.executable):
    """The loop's track plus the branch clip, in a folder of its own, so that the base files never change."""
    scene, _ = read_scene(slug)
    spec = os.path.join(LOCATIONS_ROOT, slug, scene["track"]) if "track" in scene else os.path.join(base, "spec.json")
    if not os.path.isfile(spec):
        raise PrepError(f"{slug}: branch events need the Motion spec: prepare() must also write it to track_dir/spec.json")
    os.makedirs(out, exist_ok=True)
    for name in ("track.json", *(k + ".npz" for k in BASE_KINDS)):
        shutil.copyfile(os.path.join(base, name), os.path.join(out, name))
    path = os.path.join(out, "event.json")
    write_json(path, event)
    r = subprocess.run([python, os.path.join(PROJECT, "Motion", "events.py"), spec, path, out], capture_output=True, text=True)
    with open(os.path.join(out, "track.log"), "w") as f:
        f.write(r.stdout + r.stderr)
    if r.returncode:
        raise PrepError(f"{slug}: no motion for {(r.stderr.strip() or r.stdout.strip()).splitlines()[-1]}")
    return read_json(os.path.join(out, "track.json"))


def check_track(out):
    from pack_common import ARRIVAL_JOIN_SECONDS, TUNNEL_HALF_SECONDS
    meta = read_json(os.path.join(out, "track.json"))
    fps = meta["render"]["fps"]
    for k in BASE_KINDS:
        c = meta["clips"].get(k)
        if c is None or not os.path.isfile(os.path.join(out, k + ".npz")):
            raise PrepError(f"the track has no {k}")
        if k != "loop" and c["frames"] != TUNNEL_HALF_SECONDS * fps:
            raise PrepError(f"{k} has {c['frames']} frames, the app needs {TUNNEL_HALF_SECONDS * fps}")
    if meta["clips"]["arrival"]["after_last"] != f"loop frame {ARRIVAL_JOIN_SECONDS * fps}":
        raise PrepError(f"the arrival must join at loop frame {ARRIVAL_JOIN_SECONDS * fps}, not {meta['clips']['arrival']['after_last']}")
    return meta


def main():
    if "bpy" in sys.modules or "--" in sys.argv:          # inside Blender: run the scene's prepare()
        import pack_render
        path, out = sys.argv[sys.argv.index("--") + 1:]
        pack_render.load_scene(path).prepare(out)
        return 0
    wanted = sys.argv[1:] or LOCATIONS
    if any(s not in LOCATIONS for s in wanted):
        print("places: " + " ".join(LOCATIONS))
        return 2
    missing = 0
    for slug in wanted:
        _, bad = read_scene(slug)
        missing += bool(bad)
        print(f"{slug:12} " + ("ready" if not bad else "NOT READY: " + "; ".join(bad)))
    print(f"{len(wanted) - missing} of {len(wanted)} can be rendered")
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
