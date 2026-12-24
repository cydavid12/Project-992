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
KINDS = ("loop", "departure", "arrival")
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
    out += [("segments", f"more than one {k}") for k in KINDS[1:] if sum(s.get("kind") == k for s in segments) > 1]
    if m.get("fallbackSegmentID") is not None and not any(
            s.get("id") == m["fallbackSegmentID"] and s.get("kind") == "loop" for s in segments):
        out.append(("fallbackSegmentID", f"no loop {m['fallbackSegmentID']}"))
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
        elif s.get("kind") in KINDS[1:] and abs(n - TUNNEL_HALF_SECONDS * r["num"] / r["den"]) > 0.5:
            out.append((at + ".frameCount", f"a {s['kind']} lasts exactly {TUNNEL_HALF_SECONDS} s"))
        for k, known in (("weather", WEATHER), ("lightBands", LIGHT_BANDS)):
            v = s.get(k, [])
            if not isinstance(v, list) or any(x not in known for x in v):
                out.append((f"{at}.{k}", "unknown value"))
        out += _check_media(s.get("media"), at + ".media", True)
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
