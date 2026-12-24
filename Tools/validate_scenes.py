"""Checks: every place has a scene file that follows Tools/SCENE_API.md; loop and tunnel timings agree between Motion, the Swift
core, the pipeline, the schema and the places' own data. The files are read as text; nothing in them is run."""
import ast
import os
import re

import validate as V

ORDER_FILE = "Sources/P992Core/RouteSchedule.swift"
# Names a scene must leave to the pipeline (SCENE_API: engine, device, resolution, samples, denoiser, passes, output, shutter).
PIPELINE_OWNED = ("engine", "resolution_x", "resolution_y", "resolution_percentage", "samples", "use_denoising", "denoiser", "filepath",
                  "pass_index", "motion_blur_shutter", "device", "compute_device_type", "frame_start", "frame_end", "fps", "use_adaptive_sampling")


def places():
    import pack_common
    return list(pack_common.LOCATIONS)


def scenes(c, options):
    """Scene API v1, from the text of Locations/<slug>/scene.py."""
    import prepare_scenes
    ready = 0
    for slug in places():
        rel = f"Locations/{slug}/scene.py"
        if not os.path.isfile(os.path.join(V.ROOT, rel)):
            c.fail(rel, "no scene file: this place cannot be rendered")
            continue
        scene, bad = prepare_scenes.read_scene(slug, os.path.join(V.ROOT, "Locations"))
        for b in bad:
            c.fail(rel, b)
        try:
            tree = ast.parse(V.read(rel))
        except SyntaxError:
            continue
        before = c.count("FAIL")
        for n in tree.body:        # importing must do nothing but define things
            plain = isinstance(n, (ast.Import, ast.ImportFrom, ast.FunctionDef, ast.ClassDef, ast.Assign, ast.AnnAssign)) or (
                isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant))
            path_setup = isinstance(n, ast.Expr) and "sys.path" in ast.unparse(n)
            guarded_import = isinstance(n, (ast.If, ast.Try)) and all(isinstance(x, (ast.Import, ast.ImportFrom, ast.Pass, ast.Assign))
                                                                     for x in ast.walk(n) if isinstance(x, ast.stmt) and x is not n)
            if not (plain or path_setup or guarded_import):
                c.fail(f"{rel}:{n.lineno}", "runs code when imported: " + ast.unparse(n).splitlines()[0][:70])
        names = {n.name for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)}
        if "frame" not in names:
            c.fail(rel, "nothing defines frame(f); build() must return an object with frame(f)")
        for n in ast.walk(tree):
            if isinstance(n, ast.Attribute) and n.attr == "argv":
                c.fail(f"{rel}:{n.lineno}", "reads sys.argv")
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "hash":
                c.fail(f"{rel}:{n.lineno}", "uses hash(), which differs from run to run")
            if isinstance(n, ast.Call) and ast.unparse(n.func).endswith(("random.seed", "time.time", "datetime.now", "uuid4")) and not n.args:
                c.fail(f"{rel}:{n.lineno}", f"{ast.unparse(n.func)}() without a fixed value is not repeatable")
            if isinstance(n, (ast.Assign, ast.AugAssign)):
                for t in (n.targets if isinstance(n, ast.Assign) else [n.target]):
                    if isinstance(t, ast.Attribute) and t.attr in PIPELINE_OWNED and re.search(r"(render|cycles|scene)\b", ast.unparse(t.value)):
                        c.fail(f"{rel}:{n.lineno}", f"sets {ast.unparse(t)}, which belongs to the pipeline")
        if scene and "movers" not in names and scene.get("interpolate", True):
            c.info(rel, "no movers(): moving things other than the car are only cross-faded in the frames between")
        ready += not bad and c.count("FAIL") == before
    c.info("summary", f"{ready} of {len(places())} places have a scene file that passes")


def _number(text):
    try:
        return float(ast.literal_eval(text))
    except (ValueError, SyntaxError):
        return None


def timings(c, options):
    """One set of numbers: 10 slots of 144 minutes, 60 s loops at 30 fps, 12 s tunnel halves, arrival joins at loop frame 720."""
    import pack_common as pc
    motion = V.load("Motion/constants.json") or {}
    swift = V.swift_constants(ORDER_FILE)
    tunnel, render = motion.get("tunnel", {}), motion.get("render", {})
    half = _number(swift.get("tunnelHalfSeconds", ""))
    fps = render.get("fps")
    want = [("Swift slotMinutes", _number(swift.get("slotMinutes", "")), 144), ("Swift slotSeconds", _number(swift.get("slotSeconds", "")), 8640),
            ("Swift slotCount", _number(swift.get("slotCount", "")), 10), ("Swift tunnelHalfSeconds", half, 12),
            ("Swift openRoadSeconds", _number(swift.get("openRoadSeconds", "")), 6),
            ("Motion tunnel.clip_seconds", tunnel.get("clip_seconds"), 12), ("Motion tunnel.open_seconds", tunnel.get("open_seconds"), 6),
            ("Motion tunnel.slot_seconds", tunnel.get("slot_seconds"), 8640), ("Motion tunnel.transit_seconds", tunnel.get("transit_seconds"), 24),
            ("Motion render.fps", fps, 30), ("pipeline SLOT_MINUTES", pc.SLOT_MINUTES, 144),
            ("pipeline TUNNEL_HALF_SECONDS", pc.TUNNEL_HALF_SECONDS, 12), ("pipeline ARRIVAL_JOIN_SECONDS", pc.ARRIVAL_JOIN_SECONDS, 24)]
    for name, got, expected in want:
        if got is None or abs(float(got) - expected) > 1e-9:
            c.fail(name, f"is {got}, the agreed value is {expected}")
    for name, text in (("tunnelSeconds", "2 * tunnelHalfSeconds"), ("arrivalJoinSeconds", "tunnelSeconds")):
        if swift.get(name, "").replace(" ", "") != text.replace(" ", ""):
            c.fail(f"Swift {name}", f"is written as {swift.get(name)!r}; expected {text!r}, so that one number changes all")
    stride = render.get("stride")
    if stride != 2 or render.get("shutter") != 1.0:
        c.fail("Motion render", f"stride {stride}, shutter {render.get('shutter')}; Motion/API.md says every second frame with a 1.0 frame shutter")

    # Order of the places and their start minutes: Swift route, pipeline, schema, catalog.
    m = re.search(r"defaultOrder\s*=\s*\[(.*?)\]", V.read(ORDER_FILE), re.S)
    order = re.findall(r'"([a-z-]+)"', m.group(1)) if m else []
    if order != list(pc.LOCATIONS):
        c.fail("order of places", f"Swift {order} and Tools/pack_common.py {list(pc.LOCATIONS)} differ")
    catalog = re.findall(r'^\s*\("([a-z-]+)", "', V.read("Sources/P992Core/Catalog.swift"), re.M)
    if catalog != list(pc.LOCATIONS):
        c.fail("order of places", f"Catalog.swift rows {catalog} differ from the route order")
    schema = V.load("Shared/schema/manifest.schema.json") or {}
    if schema.get("properties", {}).get("locationID", {}).get("enum") != list(pc.LOCATIONS):
        c.fail("Shared/schema/manifest.schema.json", "locationID list differs from the route order")
    rows = {}
    for branch in schema.get("oneOf", []):
        p = branch.get("properties", {})
        rows[p.get("locationID", {}).get("const")] = (p.get("startMinute", {}).get("const"), p.get("trafficSide", {}).get("const"),
                                                      p.get("outgoingID", {}).get("const"))
    for i, slug in enumerate(pc.LOCATIONS):
        head = pc.location_header(slug)
        expected = (i * 144, "left" if slug == "tokyo" else "right", pc.LOCATIONS[(i + 1) % 10])
        if (head.get("startMinute"), head.get("trafficSide"), head.get("outgoingID")) != expected:
            c.fail(f"pipeline header {slug}", f"{head} does not match start {expected[0]}, {expected[1]}, next {expected[2]}")
        if rows.get(slug) != expected:
            c.fail(f"schema row {slug}", f"{rows.get(slug)} does not match start {expected[0]}, {expected[1]}, next {expected[2]}")
        loc = V.load(f"Locations/{slug}/location.json")
        if loc is not None:
            got = (loc.get("start_minute"), loc.get("traffic_side"), loc.get("outgoing_destination", loc.get("outgoing")))
            for label, a, b in zip(("start_minute", "traffic_side", "outgoing place"), got, expected):
                if a is not None and a != b:
                    c.fail(f"Locations/{slug}/location.json", f"{label} is {a!r}, the route says {b!r}")
            if loc.get("duration_minutes") not in (None, 144):
                c.fail(f"Locations/{slug}/location.json", f"duration_minutes is {loc.get('duration_minutes')}, not 144")

    # Words for weather and light: schema, pipeline, Swift.
    text = V.read("Shared/schema/manifest.schema.json")
    for label, known in (("weather", pc.WEATHER), ("light band", pc.LIGHT_BANDS)):
        missing = [w for w in sorted(known) if f'"{w}"' not in text]
        if missing:
            c.fail("Shared/schema/manifest.schema.json", f"{label} words missing from the schema: {missing}")

    # Every track spec a scene names, and Motion's own examples: a 60 s loop, the shared tunnel speed.
    import prepare_scenes
    specs = [f"Motion/examples/{n}" for n in sorted(os.listdir(os.path.join(V.ROOT, "Motion", "examples"))) if n.endswith(".json")]
    for slug in pc.LOCATIONS:
        scene, _ = prepare_scenes.read_scene(slug, os.path.join(V.ROOT, "Locations"))
        if scene and "track" in scene:
            specs.append(f"Locations/{slug}/{scene['track']}")
        elif scene:
            c.info(f"Locations/{slug}/scene.py", "the track comes from prepare() inside Blender: its timing is checked only when it is rendered")
    for rel in specs:
        spec = V.load(rel)
        if spec is None:
            c.fail(rel, "is not readable JSON")
            continue
        if spec.get("duration", 60) != 60:
            c.fail(rel, f"duration {spec['duration']} s: the app plays 60 s loops (1800 frames) and joins at frame 720")
        speed = (spec.get("tunnel") or {}).get("speed", tunnel.get("speed"))
        if speed != tunnel.get("speed"):
            c.fail(rel, f"tunnel speed {speed} differs from Motion's {tunnel.get('speed')}; the two halves of a tunnel would not meet")
    if fps and half and tunnel.get("transit_seconds"):
        join = int(tunnel["transit_seconds"] * fps)
        for doc in ("Tools/SCENE_API.md", "Sources/P992Core/API.md", "Motion/API.md"):
            if f"frame {join}" not in V.read(doc):
                c.fail(doc, f"does not name the arrival join, loop frame {join}")
        if f"{int(half * fps)} frames" not in V.read("Sources/P992Core/API.md"):
            c.fail("Sources/P992Core/API.md", f"does not give a tunnel half as {int(half * fps)} frames")


CHECKS = [("scenes", "Every place has a scene file that follows the Scene API", scenes),
          ("timings", "Loop and tunnel timings agree between Motion, core, pipeline, schema and places", timings)]
