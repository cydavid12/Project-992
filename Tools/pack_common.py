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
SCHEMA_VERSION = 1
UNITS = {"length": "m", "time": "s", "angle": "rad", "color": "linear", "axes": "x-right,y-forward,z-up"}
SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*\Z")
SEGMENT_ID = re.compile(r"[a-z0-9][a-z0-9.-]*\Z")
SHA256 = re.compile(r"[0-9a-f]{64}\Z")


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
