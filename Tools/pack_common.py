"""Shared helpers for the local media preparation tools. Standard library only, Python 3.9+, macOS and Linux."""
import errno
import fcntl
import hashlib
import json
import math
import os
import re
import sys

PROJECT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PACKAGES = os.path.join(PROJECT, "cache", "python")  # Pillow and SciPy for the preparation scripts; see pack_requirements.txt
SCHEMA_VERSION = 2  # Shared/schema/manifest.schema.json; the Swift ManifestValidator is authoritative
UNITS = {"length": "m", "time": "s", "angle": "rad", "color": "linear", "axes": "x-right,y-forward,z-up"}
SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*\Z")
SEGMENT_ID = re.compile(r"[a-z0-9.-]+\Z")
SHA256 = re.compile(r"[0-9a-f]{64}\Z")

LOCATIONS = ("nocturne", "norway", "iceland", "swiss-alps", "amalfi", "elysium", "miami", "dubai", "new-york", "tokyo")
SLOT_MINUTES = 144
TUNNEL_HALF_SECONDS = 12      # RouteSchedule.tunnelHalfSeconds
ARRIVAL_JOIN_SECONDS = 24     # the frame after an arrival's last one is this second of the loop
MINIMUM_LOOP_SECONDS = 5
KINDS = ("loop", "departure", "arrival", "event", "chapter", "bridge")
ROAD_KINDS = ("loop", "chapter")
CHAPTER_SECONDS, BRIDGE_SECONDS = (40, 600), (6, 60)
TUNNEL_KINDS = KINDS[1:3]
BASE_KINDS = KINDS[:3]  # what every place must have; events are optional
EVENT_KINDS = ("ordinary", "spirited", "rare")
RARITIES = ("common", "uncommon", "rare", "legendary")
OCCASIONS = ("halloween", "holidays", "new-year", "new-year-fireworks", "meteors", "solstice", "birthday")
MOON_PHASES = ("new", "waxing-crescent", "first-quarter", "waxing-gibbous", "full", "waning-gibbous", "last-quarter", "waning-crescent")
SEASONS = ("spring", "summer", "autumn", "winter")
CHAIN_HOURS = 36              # EventMemory.chainHours: a follow-up may come the same night or the next day
SOUND_NAME = re.compile(r"[A-Za-z0-9_-]{1,64}\Z")
BRANCH_SECONDS = (4, 30)
WEATHER = {"clear", "overcast", "mist", "rain", "storm", "snow", "dust", "broken-cloud", "heavy-rain", "wet"}
LIGHT_BANDS = {"day", "golden", "twilight", "night"}
CODECS = {"hevc", "prores", "exr", "png", "json", "csv", "npz", "aac", "alac", "pcm"}
COLOR = {"primaries": {"bt709", "p3-d65", "bt2020"}, "transfer": {"bt709", "iec61966-2-1", "pq", "hlg", "linear"},
         "matrix": {"bt709", "bt2020-ncl", "identity"}}
SIDE_FILES = ("depth", "vehicleMask", "glassMask", "roadMask", "skyMask", "occluderMask", "motionVectors", "motionTrack")


class PrepError(Exception):
    """A problem the person can act on. Printed without a traceback."""


class Blocked(PrepError):
    """A step that cannot run now, for example because the space is not there."""


def support_dir():
    if os.environ.get("P992_HOME"):
        return os.path.abspath(os.path.expanduser(os.environ["P992_HOME"]))
    if sys.platform == "darwin":
        return os.path.expanduser("~/Library/Application Support/Project992")
    return os.path.expanduser("~/.local/share/Project992")


def human(n):
    return f"{n / 1e9:.2f} GB" if abs(n) >= 1e8 else f"{n / 1e6:.2f} MB"


def fsync_file(f):
    f.flush()
    os.fsync(f.fileno())
    full = getattr(fcntl, "F_FULLFSYNC", None)  # macOS: fsync alone does not flush the drive cache
    if full is not None:
        try:
            fcntl.fcntl(f.fileno(), full)
        except OSError:
            pass  # not supported by every file system; plain fsync already succeeded


def fsync_path(path):
    with open(path, "rb") as f:
        fsync_file(f)


def fsync_dir(path):
    fd = os.open(path, os.O_RDONLY)
    try:
        os.fsync(fd)
    except OSError as e:
        if e.errno not in (errno.EINVAL, errno.ENOTSUP):
            raise
    finally:
        os.close(fd)


def write_json(path, value):
    """Atomic: readers see the old file or the complete new one."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".p992tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(value, f, indent=1, ensure_ascii=False, allow_nan=False)
        f.write("\n")
        fsync_file(f)
    os.replace(tmp, path)
    fsync_dir(os.path.dirname(path))


def _no_constant(name):
    raise ValueError(f"nonfinite number {name}")


def _finite(text):
    v = float(text)
    if not math.isfinite(v):
        raise ValueError(f"nonfinite number {text}")
    return v


def read_json(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f, parse_constant=_no_constant, parse_float=_finite)
    except FileNotFoundError:
        raise
    except (OSError, ValueError) as e:
        raise PrepError(f"cannot read {path}: {e}") from e


def read_json_or(path, default):
    try:
        return read_json(path)
    except FileNotFoundError:
        return default


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def inside(path, root):
    path, root = os.path.realpath(path), os.path.realpath(root)
    return path == root or path.startswith(root.rstrip(os.sep) + os.sep)


def resolve_relative(rel, root):
    """Resolve a manifest path. Rejects absolute paths, '..', '~', backslashes and symlink escapes."""
    if not isinstance(rel, str) or not rel or "\\" in rel or "\0" in rel or rel.startswith(("/", "~")):
        raise PrepError(f"unsafe path {rel!r}")
    if any(p in ("", ".", "..") for p in rel.split("/")):
        raise PrepError(f"unsafe path {rel!r}")
    full = os.path.join(root, *rel.split("/"))
    if not inside(full, root):
        raise PrepError(f"path leaves its folder: {rel!r}")
    return full


# ---------- events as a scene declares them (Tools/SCENE_API.md) ----------
PICTURE = (2560, 1664)        # rectangles are declared in pixels of this picture
EVENT_GATES = ("hours", "months", "seasons", "moon", "occasion", "minimumGap", "chance", "secret", "unlocks", "requires", "requiresWithin")
EVENT_KEYS = {"id", "chapter", "form", "kind", "rarity", "tags", "sound", "enabled", "weather", "light", "note", *EVENT_GATES}
FORM_KEYS = {"patch": {"f0", "f1", "rect", "feather"}, "branch": {"exitFrame", "frames", "motion", "max_speed"}}
PICTURE_KEYS = ("form", "chapter", "f0", "f1", "exitFrame", "frames", "motion", "max_speed")  # another value here needs other pictures


def picture_scale(width, height):
    """Pixels per declared pixel. Up to 16:9 the whole width of the reference picture is shown; a wider picture keeps the height of its
    protected 16:9 part and adds to the sides (pack_render.configure sets the lens the same way)."""
    return width / PICTURE[0] if width / height <= 16 / 9 + 1e-3 else height / (PICTURE[0] * 9 / 16)


def picture_rect(rect, width, height):
    """[x0, y0, x1, y1] in a picture of this size for a rectangle declared in the reference picture. Both have the same middle."""
    k, (x, y, w, h) = picture_scale(width, height), rect
    at = lambda v, i, n: n / 2 + (v - PICTURE[i] / 2) * k
    return [at(x, 0, width), at(y, 1, height), at(x + w, 0, width), at(y + h, 1, height)]


def event_segment(e, loop, scene, frames, rect=None, feather=None):
    """Manifest segment of a declared event, without its media. `loop` is the base loop's segment."""
    ev = {"form": e.get("form"), "loop": loop["id"], "kind": e.get("kind", "ordinary"), "rarity": e.get("rarity", "rare" if e.get("kind") == "rare" else "common"), "tags": e.get("tags", [])}
    ev.update({k: e[k] for k in (*EVENT_GATES, "sound") if k in e})
    if e.get("form") == "branch":
        ev.update(exitFrame=e.get("exitFrame"), rejoinFrame=(e.get("exitFrame", 0) + frames) % loop["frameCount"])
    else:
        r = rect or e.get("rect")
        ev.update(f0=e.get("f0"), f1=e.get("f1"), rect=dict(zip(("x", "y", "width", "height"), r)) if isinstance(r, (list, tuple)) and len(r) == 4 else r,
                  feather=e.get("feather") if feather is None else feather)
    return {"id": e.get("id"), "kind": "event", "frameRate": loop["frameRate"], "frameCount": frames, "media": {"status": "missing"}, "layers": {},
            "weather": e.get("weather", scene.get("weather", [])), "lightBands": e.get("light", scene.get("light", [])), "event": ev}


def event_problems(events, scene, loop_frames=1800, stops=()):
    """What is wrong with a scene's list of events, checked with the manifest's own rules."""
    if not isinstance(events, list) or not all(isinstance(e, dict) for e in events):
        return ["events must be a list of objects"]
    out, ids = [], [e.get("id") for e in events]
    loop = {"id": "loop", "frameCount": loop_frames, "frameRate": {"num": 30, "den": 1}, "media": {"width": PICTURE[0], "height": PICTURE[1]}, "stops": list(stops)}
    for e in events:
        loop["kind"], loop["frameCount"] = ("chapter", CHAPTER_SECONDS[1] * 30) if "chapter" in e else ("loop", loop_frames)   # its true length is known once the route has been driven
        name, form = e.get("id"), e.get("form")
        if not (isinstance(name, str) and SEGMENT_ID.match(name) and name.strip(".")) or name in BASE_KINDS or ids.count(name) > 1:
            out.append(f"event id {name!r} must be unique, use a-z 0-9 . - and not be a base clip")
            continue
        if "chapter" in e and form != "patch":
            out.append(f"event {name}: only a patch can be drawn over a chapter so far")
            continue
        if ("chapter" in e) != ("chapters" in scene):
            out.append(f"event {name}: " + ("needs the chapter it belongs to" if "chapters" in scene else "names a chapter, but the place has none"))
            continue
        if form not in FORM_KEYS:
            out.append(f"event {name}: form is patch or branch")
            continue
        odd = set(e) - EVENT_KEYS - FORM_KEYS[form]
        frames = e.get("frames") if form == "branch" else (e["f1"] - e["f0"] if _whole(e.get("f0")) and _whole(e.get("f1")) else None)
        if odd:
            out.append(f"event {name}: unknown key {', '.join(sorted(odd))}")
        elif form == "branch" and not (_whole(frames) and _whole(e.get("exitFrame")) and isinstance(e.get("motion"), (dict, list))):
            out.append(f"event {name}: a branch needs exitFrame, frames and motion")
        elif form == "patch" and frames is None:
            out.append(f"event {name}: a patch needs f0 and f1")
        elif form == "patch" and not frames >= 9:
            out.append(f"event {name}: a patch needs at least 9 frames, the first and last three without the event")
        elif form == "patch" and not (_whole(e.get("feather")) and e["feather"] >= 16):
            out.append(f"event {name}: feather must be at least 16")
        elif form == "patch" and isinstance(e.get("rect"), list) and len(e["rect"]) == 4 and min(e["rect"][2:]) < 160:
            out.append(f"event {name}: rect must be at least 160 x 160, small pictures are not safe for the Mac's video encoder")
        elif not isinstance(e.get("enabled", True), bool):
            out.append(f"event {name}: enabled is true or false")
        elif problem := _event_problem(event_segment(e, loop, scene, frames), {"loop": loop}):
            out.append(f"event {name}: {problem}")
        elif any(x not in known for k, known in (("weather", WEATHER), ("light", LIGHT_BANDS)) for x in e.get(k, [])):
            out.append(f"event {name}: unknown weather or light")
    return out


# ---------- manifest schema 2 ----------
def location_header(location_id, pack_version=1):
    """Manifest fields that are fixed for a place. Add `segments` and, if wanted, `fallbackSegmentID`."""
    i = LOCATIONS.index(location_id)
    return {"schemaVersion": SCHEMA_VERSION, "units": dict(UNITS), "packVersion": pack_version, "locationID": location_id,
            "startMinute": i * SLOT_MINUTES, "trafficSide": "left" if location_id == "tokyo" else "right",
            "outgoingID": LOCATIONS[(i + 1) % len(LOCATIONS)]}


def media_entry(root, rel, **details):
    """`media` value for a finished file, with its measured size and checksum."""
    path = resolve_relative(rel, root)
    return {"status": "available", "path": rel, "sha256": sha256_file(path), "bytes": os.path.getsize(path), **details}


def _whole(v):
    return isinstance(v, int) and not isinstance(v, bool)


def _check_media(m, at, video):
    out = []
    if not isinstance(m, dict):
        return [(at, "expected an object")]
    if "path" in m:
        rel = m["path"]
        if (not isinstance(rel, str) or not rel or rel.startswith(("/", "~")) or re.search(r"[\\\\:%\x00-\x1f\x7f]", rel)
                or any(p in ("", ".", "..") for p in rel.split("/"))):
            out.append((at + ".path", "unsafe path"))
    for k in ("bytes", "width", "height", "sourceWidth", "sourceHeight", "audioSampleRate", "bitDepth"):
        if k in m and not (_whole(m[k]) and m[k] > 0):
            out.append((f"{at}.{k}", "must be a whole number greater than zero"))
    if "codec" in m and m["codec"] not in CODECS:
        out.append((at + ".codec", f"unknown codec {m['codec']}"))
    if "color" in m:
        c = m["color"] if isinstance(m["color"], dict) else {}
        out += [(f"{at}.color.{k}", f"unknown {c.get(k)}") for k, known in COLOR.items() if c.get(k) not in known]
        if not isinstance(c.get("fullRange"), bool):
            out.append((at + ".color.fullRange", "missing"))
    if m.get("status") == "missing":
        if any(k in m for k in ("path", "sha256", "bytes")):
            out.append((at + ".status", "marked missing but names a file"))
        return out
    if m.get("status") != "available":
        return out + [(at + ".status", "must be missing or available")]
    need = ["path", "bytes", "sha256"] + (["codec", "width", "height", "sourceWidth", "sourceHeight", "color"] if video else [])
    out += [(f"{at}.{k}", "missing") for k in need if k not in m]
    if "sha256" in m and not (isinstance(m["sha256"], str) and SHA256.match(m["sha256"])):
        out.append((at + ".sha256", "expected 64 lowercase hex digits"))
    return out


def _number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def event_covered(e, loop_frames):
    """Loop frames that pass while an event is shown. A branch keeps the schedule exactly when this equals its frameCount."""
    if e["form"] == "patch":
        return e["f1"] - e["f0"]
    return (e["rejoinFrame"] - e["exitFrame"] - 1) % loop_frames + 1


def _sky_problem(g):
    """Moon phases and seasons of an event or of a loop's gate."""
    for k, known in (("moon", MOON_PHASES), ("seasons", SEASONS)):
        v = g.get(k) or []
        if not isinstance(v, list) or any(x not in known for x in v):
            return f"{k}: unknown value"
    return None


def _extras_problem(e):
    """Sound cue, chain and secret of an event: the rules of EventSpec.problem."""
    sound = e.get("sound")
    if sound is not None:
        ok = isinstance(sound, dict) and isinstance(sound.get("name"), str) and SOUND_NAME.match(sound["name"])
        ok = ok and all(_number(sound.get(k, 0)) and 0 <= sound.get(k, 0) <= top for k, top in (("distance", 20000), ("delay", 60)))
        if not (ok and _number(sound.get("gain", 1)) and 0 < sound.get("gain", 1) <= 2):
            return "sound needs a plain name, distance 0...20000 m, delay 0...60 s and gain up to 2"
    within = e.get("requiresWithin")
    if within is not None and not (_number(within) and 0 < within <= 72):
        return "requiresWithin is 0...72 hours"
    for k in ("unlocks", "requires"):
        if e.get(k) is not None and not (isinstance(e[k], str) and e[k]):
            return "unlocks and requires must not be empty"
    if e.get("requires") is not None and e.get("requires") == e.get("unlocks"):
        return "an event cannot unlock itself"
    if e.get("secret") is not None and not isinstance(e["secret"], bool):
        return "secret is true or false"
    return None


def _event_problem(s, loops):
    """Same rules as EventSpec.problem in Sources/P992Core/Events.swift."""
    e = s.get("event")
    if not isinstance(e, dict):
        return "missing"
    for k, known in (("form", ("patch", "branch")), ("kind", EVENT_KINDS), ("rarity", RARITIES), ("occasion", OCCASIONS)):
        if e.get(k) not in known and (k == "form" or e.get(k) is not None):
            return f"unknown {k} {e.get(k)}"
    loop, n = loops.get(e.get("loop")), s.get("frameCount")
    if loop is None:
        return f"no loop {e.get('loop')}"
    r, size = s.get("frameRate"), loop.get("frameCount")
    if not (isinstance(r, dict) and _whole(r.get("num")) and _whole(r.get("den")) and r["num"] > 0 and r["den"] > 0 and r == loop.get("frameRate")):
        return "frame rate differs from the loop's"
    if not (_whole(n) and _whole(size) and size > 0):
        return "frame counts missing"
    tags, h, months = e.get("tags") or [], e.get("hours"), e.get("months") or []
    if not isinstance(tags, list) or not all(isinstance(t, str) for t in tags):
        return "tags are a list of words"
    if h is not None and not (isinstance(h, dict) and all(_number(h.get(k)) and 0 <= h[k] <= 24 for k in ("from", "to")) and h["from"] != h["to"]):
        return "hours must be two different values in 0...24"
    if not isinstance(months, list) or not all(_whole(x) and 1 <= x <= 12 for x in months):
        return "months are 1...12"
    if e.get("minimumGap") is not None and not (_number(e["minimumGap"]) and 0 <= e["minimumGap"] < math.inf):
        return "minimumGap must not be negative"
    if e.get("chance") is not None and not (_number(e["chance"]) and 0 < e["chance"] <= 1):
        return "chance must be above 0 and at most 1"
    problem = _sky_problem(e) or _extras_problem(e)
    if problem:
        return problem
    if e["form"] == "branch":
        a, b = e.get("exitFrame"), e.get("rejoinFrame")
        if not all(_whole(x) and 0 <= x < size for x in (a, b)):
            return "a branch needs exitFrame and rejoinFrame inside the loop"
        if not BRANCH_SECONDS[0] <= n * r["den"] / r["num"] <= BRANCH_SECONDS[1]:
            return "a branch lasts {} to {} s".format(*BRANCH_SECONDS)
        end = a + event_covered(e, size)
        if any(a < q["end"] + t and q["start"] + t < end for q in _stops(loop) for t in (0, size)):
            return "replaces a stop of the loop"
        return None
    if e.get("kind") == "spirited":
        return "only a branch can be spirited"
    f0, f1, rect, feather = (e.get(k) for k in ("f0", "f1", "rect", "feather"))
    if not (_whole(f0) and _whole(f1) and 0 <= f0 < size and f0 < f1 <= f0 + size and n == f1 - f0):
        return "f0..<f1 must start inside the loop, last at most one loop and match frameCount"
    keys, media, own = ("x", "y", "width", "height"), loop.get("media") or {}, s.get("media") or {}
    if not (isinstance(rect, dict) and all(_whole(rect.get(k)) and rect[k] >= 0 and rect[k] % 2 == 0 for k in keys) and rect["width"] and rect["height"]
            and rect["x"] + rect["width"] <= media.get("width", math.inf) and rect["y"] + rect["height"] <= media.get("height", math.inf)):
        return "rect must use even pixels inside the loop's picture"
    if not (_whole(feather) and 0 <= 2 * feather <= min(rect["width"], rect["height"])):
        return "feather must fit twice into rect"
    if own.get("status") == "available" and any(own.get(k) != rect[k] for k in ("width", "height")):
        return "media size differs from rect"
    return None


def _stops(s):
    v = s.get("stops") or []
    return [q for q in v if isinstance(q, dict) and _whole(q.get("start")) and _whole(q.get("end"))] if isinstance(v, list) else []


def _sun_ok(marks, frames):
    """SunMark.usable in Sources/P992Core/Features.swift, and every mark inside the clip."""
    if not isinstance(marks, list) or not all(isinstance(q, dict) and _whole(q.get("frame")) and all(_number(q.get(k)) for k in ("x", "y", "strength")) for q in marks):
        return False
    at = [q["frame"] for q in marks]
    return (all(-.2 <= q[k] <= 1.2 for q in marks for k in ("x", "y")) and all(0 <= q["strength"] <= 1 for q in marks)
            and all(a < b for a, b in zip(at, at[1:])) and (not at or (at[0] >= 0 and _whole(frames) and at[-1] < frames)))


def _spans_ok(v, frames):
    return isinstance(v, list) and all(isinstance(q, dict) and _whole(q.get("start")) and _whole(q.get("end")) and 0 <= q["start"] < q["end"] <= frames for q in v)


def _chapter_problem(c, frames, route):
    if not isinstance(c, dict):
        return "missing"
    if not _whole(c.get("order")) or c["order"] < 1 or (route and c["order"] > route.get("chapters", 0)):
        return f"order {c.get('order')} is not on the route"
    if not isinstance(c.get("title"), str) or not c["title"]:
        return "title is empty"
    if not _whole(c.get("priority", 1)) or c.get("priority", 1) < 1:
        return "priority starts at 1"
    if any(not isinstance(c.get(k, False), bool) for k in ("joinsNext", "joinsDeparture")):
        return "joinsNext and joinsDeparture are true or false"
    if c.get("arrivalFrame") is not None and not (_whole(c["arrivalFrame"]) and 0 <= c["arrivalFrame"] < frames - 60):
        return "arrivalFrame must lie well inside the chapter"
    return None if _spans_ok(c.get("calm", []), frames) else "calm must lie inside the chapter"


def _bridge_problem(b, frames, _):
    if not isinstance(b, dict):
        return "missing"
    if b.get("inside") is not None and not _spans_ok([b["inside"]], frames):
        return "inside must lie in the clip"
    return "after and before name the same chapter" if b.get("after") is not None and b.get("after") == b.get("before") else None


def validate_manifest(m):
    """List of (field, problem). Empty means the app will accept it. Unlike the app, a bad side file is also a problem here."""
    if not isinstance(m, dict):
        return [("", "expected an object")]
    if m.get("schemaVersion") != SCHEMA_VERSION:
        return [("schemaVersion", f"found {m.get('schemaVersion')}, this tool supports {SCHEMA_VERSION}")]
    out = []
    if m.get("locationID") in LOCATIONS:
        out += [(k, f"expected {v!r}") for k, v in location_header(m["locationID"]).items() if k != "packVersion" and m.get(k) != v]
    else:
        out.append(("locationID", f"not a place on the route: {m.get('locationID')}"))
    if not (_whole(m.get("packVersion")) and m["packVersion"] >= 1):
        out.append(("packVersion", "must be at least 1"))
    segments = m.get("segments")
    if not isinstance(segments, list) or not all(isinstance(s, dict) for s in segments):
        return out + [("segments", "expected a list of objects")]
    ids = [s.get("id") for s in segments]
    if len(set(map(str, ids))) != len(ids):
        out.append(("segments", "duplicate id"))
    out += [("segments", f"more than one {k}") for k in TUNNEL_KINDS if sum(s.get("kind") == k for s in segments) > 1]
    if m.get("fallbackSegmentID") is not None and not any(
            s.get("id") == m["fallbackSegmentID"] and s.get("kind") == "loop" for s in segments):
        out.append(("fallbackSegmentID", f"no loop {m['fallbackSegmentID']}"))
    if m.get("route") is not None and not (isinstance(m["route"], dict) and _whole(m["route"].get("chapters")) and m["route"]["chapters"] >= 1):
        out.append(("route.chapters", "must be at least 1"))
    for i, s in enumerate(segments):
        at = f"segments[{i}]"
        for k in ("id", "seam"):
            if (k == "id" or s.get(k) is not None) and not (isinstance(s.get(k), str) and SEGMENT_ID.match(s[k])):
                out.append((f"{at}.{k}", "identifier may use a-z 0-9 . - only"))
        if s.get("kind") not in KINDS:
            out.append((at + ".kind", f"unknown {s.get('kind')}"))
        out += [(at + ".recipe", p) for _, p in _check_media({"status": "missing", "path": s.get("recipe")}, "", False) if p == "unsafe path"]
        r, n = s.get("frameRate"), s.get("frameCount")
        if not (isinstance(r, dict) and all(_whole(r.get(k)) and r[k] > 0 for k in ("num", "den"))):
            out.append((at + ".frameRate", "numerator and denominator must be positive"))
        elif not (_whole(n) and n > 0):
            out.append((at + ".frameCount", "must be greater than zero"))
        elif s.get("kind") == "loop" and n * r["den"] < MINIMUM_LOOP_SECONDS * r["num"]:
            out.append((at + ".frameCount", f"a loop lasts at least {MINIMUM_LOOP_SECONDS} s"))
        elif s.get("kind") in TUNNEL_KINDS and abs(n - TUNNEL_HALF_SECONDS * r["num"] / r["den"]) > 0.5:
            out.append((at + ".frameCount", f"a {s['kind']} lasts exactly {TUNNEL_HALF_SECONDS} s"))
        for k, known in (("weather", WEATHER), ("lightBands", LIGHT_BANDS)):
            v = s.get(k, [])
            if not isinstance(v, list) or any(x not in known for x in v):
                out.append((f"{at}.{k}", "unknown value"))
        out += _check_media(s.get("media"), at + ".media", True)
        if s.get("kind") == "event":
            problem = _event_problem(s, {x.get("id"): x for x in segments if x.get("kind") in ROAD_KINDS})
            out += [(at + ".event", problem)] if problem else []
        elif s.get("event") is not None:
            out.append((at + ".event", "only for kind event"))
        for k, seconds in (("chapter", CHAPTER_SECONDS), ("bridge", BRIDGE_SECONDS)):
            if s.get("kind") != k:
                if s.get(k) is not None:
                    out.append((f"{at}.{k}", f"only for kind {k}"))
                continue
            if isinstance(r, dict) and _whole(n) and _whole(r.get("num")) and _whole(r.get("den")) and not seconds[0] * r["num"] <= n * r["den"] <= seconds[1] * r["num"]:
                out.append((at + ".frameCount", f"a {k} lasts {seconds[0]} to {seconds[1]} s"))
            if problem := (_chapter_problem if k == "chapter" else _bridge_problem)(s.get(k), n if _whole(n) else 0, m.get("route")):
                out.append((f"{at}.{k}", problem))
            if r != next(x.get("frameRate") for x in segments if x.get("kind") in ("chapter", "bridge")):
                out.append((at + ".frameRate", "all chapters and bridges of a place play at one rate"))
        gate = s.get("gate")
        if gate is not None:
            if s.get("kind") != "loop":
                out.append((at + ".gate", "only for kind loop"))
            elif not isinstance(gate, dict) or _sky_problem(gate) or gate.get("occasion", OCCASIONS[0]) not in OCCASIONS:
                out.append((at + ".gate", "moon, seasons and occasion must be known values"))
        if s.get("stops") and (s.get("kind") not in ROAD_KINDS or not isinstance(s["stops"], list) or len(_stops(s)) != len(s["stops"])
                               or any(not 0 <= q["start"] < q["end"] <= (n if _whole(n) else 0) for q in _stops(s))):
            out.append((at + ".stops", "must lie inside a loop or chapter"))
        if s.get("sun") is not None and not _sun_ok(s["sun"], n):
            out.append((at + ".sun", "marks need rising frames inside the clip, positions near 0...1 and strength 0...1"))
        layers = s.get("layers") or {}
        for k in SIDE_FILES:
            if layers.get(k) is not None:
                out += _check_media(layers[k], f"{at}.layers.{k}", False)
        if layers.get("depth") is not None and layers.get("depthConvention") != "linear-metres-from-camera":
            out.append((at + ".layers.depthConvention", "must be linear-metres-from-camera"))
    return out


def pack_files(m):
    """(field, media) for every available file a manifest names."""
    for i, s in enumerate(m["segments"]):
        entries = [(f"segments[{i}].media", s["media"])]
        entries += [(f"segments[{i}].layers.{k}", (s.get("layers") or {}).get(k)) for k in SIDE_FILES]
        yield from ((at, e) for at, e in entries if e and e["status"] == "available")


def verify_pack(folder):
    """Read a pack and check every file's size and SHA-256. Returns the manifest or raises PrepError naming what is wrong.
    Run this before handing a folder to `p992-import`, which repeats the same check while it copies."""
    try:
        m = read_json(os.path.join(folder, "manifest.json"))
    except FileNotFoundError:
        raise PrepError(f"no manifest.json in {folder}") from None
    bad = validate_manifest(m)
    if not bad:
        seen = {}
        for at, e in pack_files(m):
            path = resolve_relative(e["path"], folder)
            if not os.path.isfile(path):
                bad.append((at + ".path", f"file not found: {e['path']}"))
            elif os.path.getsize(path) != e["bytes"]:
                bad.append((at + ".bytes", f"{e['path']} has {os.path.getsize(path)} bytes, the manifest says {e['bytes']}"))
            else:
                if path not in seen:
                    seen[path] = sha256_file(path)
                if seen[path] != e["sha256"]:
                    bad.append((at + ".sha256", f"{e['path']} is damaged: its checksum differs"))
    if bad:
        raise PrepError("\n".join(f"{at}: {why}" for at, why in bad))
    return m
