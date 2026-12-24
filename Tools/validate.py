"""Project 992 validators: plain Python, no Blender, about a minute in total (measured time is printed).

python3 Tools/validate.py                 run every check; exit 1 if any fails
python3 Tools/validate.py scenes plate    only checks whose id starts with one of these words
python3 Tools/validate.py --json out.json also write the findings as JSON
python3 Tools/validate.py --list          ids and titles
python3 Tools/validate.py --packs DIR     also check finished packs in DIR/<slug>/ (default: cache/render/<slug>/pack and the install folder)
python3 Tools/validate.py --write-not-built   rewrite the not-built event list in Handoff/FINAL-CHECKLIST.md from the present state

A check returns findings: FAIL (wrong now), OPEN (not built or not decided; listed, does not fail the run), INFO.
Nothing here edits a project file except --write-not-built, which rewrites one marked block of Handoff/FINAL-CHECKLIST.md.
"""
import json
import os
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

TEXT_EXT = (".py", ".json", ".md", ".swift", ".sh", ".metal", ".txt", ".toml", ".yml", ".yaml", ".cfg", "")
MEDIA_EXT = ("jpg", "jpeg", "png", "webp", "gif", "tif", "tiff", "hdr", "exr", "blend", "wav", "mp3", "aac", "m4a", "flac", "mov", "mp4",
             "m4v", "mkv", "glb", "gltf", "fbx", "obj", "usdz", "npz", "npy", "zip", "gz", "xz", "7z", "pem", "key", "env", "ttf", "otf")


class Check:
    """Findings of one check."""

    def __init__(self, ident, title):
        self.id, self.title, self.findings, self.seconds = ident, title, [], 0.0

    def fail(self, where, what):
        self.findings.append(("FAIL", str(where), str(what)))

    def open(self, where, what):
        self.findings.append(("OPEN", str(where), str(what)))

    def info(self, where, what):
        self.findings.append(("INFO", str(where), str(what)))

    def count(self, level):
        return sum(1 for f in self.findings if f[0] == level)

    @property
    def status(self):
        return "fail" if self.count("FAIL") else "pass"


_cache = {}


def tracked():
    """Paths in git, relative to the project root. Files only on disk (cache/) are not part of the repository."""
    if "files" not in _cache:
        out = subprocess.run(["git", "-C", ROOT, "ls-files", "-z"], capture_output=True, check=True).stdout.decode("utf-8", "replace")
        _cache["files"] = [p for p in out.split("\0") if p and os.path.isfile(os.path.join(ROOT, p))]
    return _cache["files"]


def text_files():
    return [p for p in tracked() if os.path.splitext(p)[1].lower() in TEXT_EXT]


def read(path):
    """Text of a project file, '' if it is missing or not text."""
    key = ("text", path)
    if key not in _cache:
        try:
            with open(os.path.join(ROOT, path), encoding="utf-8") as f:
                _cache[key] = f.read()
        except (OSError, UnicodeDecodeError):
            _cache[key] = ""
    return _cache[key]


def load(path):
    """JSON of a project file, or None."""
    try:
        return json.loads(read(path))
    except ValueError:
        return None


def swift_constants(path):
    """`static let name = literal` in a Swift file, as text."""
    return dict(re.findall(r"static let (\w+)(?::\s*[\w.\[\]]+)?\s*=\s*([^\n/]+?)\s*(?://.*)?$", read(path), flags=re.M))


def modules():
    import validate_events
    import validate_repo
    import validate_scenes
    return [validate_scenes, validate_events, validate_repo]


def all_checks():
    return [c for m in modules() for c in m.CHECKS]


def run(words=(), options=None):
    options = options or {}
    done = []
    for ident, title, fn in all_checks():
        if words and not any(ident.startswith(w) for w in words):
            continue
        c = Check(ident, title)
        t = time.time()
        try:
            fn(c, options)
        except Exception as e:  # a crashed check is a failed check, never a silent pass
            c.fail("validator", f"the check itself stopped: {type(e).__name__}: {e}")
        c.seconds = time.time() - t
        done.append(c)
    return done


def as_json(checks, seconds):
    return {"schema": "p992.validation/1", "seconds": round(seconds, 2), "commit": commit(),
            "checks": [{"id": c.id, "title": c.title, "status": c.status, "fail": c.count("FAIL"), "open": c.count("OPEN"),
                        "seconds": round(c.seconds, 2), "findings": [{"level": a, "where": b, "what": d} for a, b, d in c.findings]}
                       for c in checks]}


def commit():
    r = subprocess.run(["git", "-C", ROOT, "rev-parse", "--short", "HEAD"], capture_output=True, text=True)
    dirty = subprocess.run(["git", "-C", ROOT, "status", "--porcelain"], capture_output=True, text=True).stdout.strip()
    return (r.stdout.strip() or "unknown") + (" plus uncommitted changes" if dirty else "")


def main(argv):
    options, words, out, limit = {}, [], None, 12
    it = iter(argv)
    for a in it:
        if a == "--json":
            out = next(it)
        elif a == "--packs":
            options["packs"] = os.path.abspath(next(it))
        elif a == "--all":
            limit = 10 ** 6
        elif a == "--write-not-built":
            options["write_not_built"] = True
        elif a == "--list":
            for ident, title, _ in all_checks():
                print(f"{ident:18} {title}")
            return 0
        elif a in ("-h", "--help"):
            print(__doc__)
            return 0
        elif a.startswith("-"):
            print(f"unknown option {a} (try --help)")
            return 2
        else:
            words.append(a)
    t = time.time()
    checks = run(words, options)
    seconds = time.time() - t
    if not checks:
        print("no check has that name (try --list)")
        return 2
    for c in checks:
        print(f"{c.status.upper():5} {c.id:18} {c.title}  [{c.count('FAIL')} fail, {c.count('OPEN')} open, {c.seconds:.1f} s]")
        for level in ("FAIL", "OPEN", "INFO"):
            rows = [f for f in c.findings if f[0] == level]
            for _, where, what in rows[:limit]:
                print(f"      {level} {where}: {what}")
            if len(rows) > limit:
                print(f"      ... and {len(rows) - limit} more {level} (use --all or --json)")
    failed = [c.id for c in checks if c.status == "fail"]
    print(f"\n{len(checks) - len(failed)} of {len(checks)} checks pass, {sum(c.count('OPEN') for c in checks)} open items, "
          f"{seconds:.1f} s, commit {commit()}")
    if failed:
        print("failed: " + " ".join(failed))
    if out:
        with open(out, "w", encoding="utf-8") as f:
            json.dump(as_json(checks, seconds), f, indent=1)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
