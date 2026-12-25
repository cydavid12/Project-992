"""The finished car, reduced for the chase camera and kept in one cached file per quality level. See CHASE_API.md.

    import chase
    ctx, built, errors = chase.build_car(quality)        # instead of common.build_car(quality)

The first call on a machine builds the finished car in a second Blender process and reduces it (minutes); later calls append the file (under a second).
"""
import contextlib, glob, hashlib, os, subprocess, sys, tempfile, time
import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
CACHE = os.environ.get("P992_CHASE_CACHE") or os.path.join(os.path.dirname(HERE), "cache", "vehicle")
SKIP = {"chase_check.py", "details_gfx_author.py"}       # never part of a build


def key(quality):
    """Changes when any source or data file of the car, the reducer or the Blender version changes."""
    h = hashlib.sha256(f"{quality} {bpy.app.version_string}".encode())
    for p in sorted(glob.glob(os.path.join(HERE, "*.py")) + glob.glob(os.path.join(HERE, "*.json"))):
        if os.path.basename(p) not in SKIP:
            with open(p, "rb") as f:
                h.update(os.path.basename(p).encode() + b"\0" + f.read() + b"\0")
    return h.hexdigest()[:16]


def path(quality="draft"):
    return os.path.join(CACHE, f"chase_{quality}_{key(quality)}.blend")


@contextlib.contextmanager
def _lock(p):
    import fcntl
    with open(p, "w") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        yield


def ensure(quality="draft", log=True):
    """Path of the reduced car; makes the file when it is missing. Safe to call from several processes at once."""
    out = path(quality)
    if os.path.exists(out):
        return out
    os.makedirs(CACHE, exist_ok=True)
    with _lock(os.path.join(CACHE, f".{quality}.lock")):
        if os.path.exists(out):
            return out
        t = time.time()
        if log:
            print(f"chase car: first {quality} build on this machine, a few minutes", flush=True)
        with tempfile.TemporaryDirectory(dir=CACHE) as tmp:
            part, text = os.path.join(tmp, "car.blend"), os.path.join(CACHE, f"chase_{quality}.log")
            with open(text, "w") as f:
                rc = subprocess.run([bpy.app.binary_path, "-b", "--factory-startup", "--python-exit-code", "1", "-t", os.environ.get("P992_CHASE_THREADS", "4"),
                                     "-P", os.path.join(HERE, "chase_reduce.py"), "--", quality, part], stdout=f, stderr=subprocess.STDOUT).returncode
            if rc or not os.path.exists(part):
                with open(text) as f:
                    tail = f.read()[-3000:]
                raise RuntimeError(f"chase car build failed ({rc}), log {text}:\n{tail}")
            os.replace(part, out)
        for old in glob.glob(os.path.join(CACHE, f"chase_{quality}_*.blend")):
            if old != out:
                os.remove(old)
        if log:
            print(f"chase car: ready in {time.time() - t:.0f} s, {os.path.getsize(out) / 1e6:.0f} MB", flush=True)
    return out


class ChaseCtx:
    """Looks like common.Ctx to a scene."""

    def __init__(self, quality, collection, materials):
        self.quality, self.collection, self.root, self.missing = quality, collection, bpy.data.objects["P992_Body"], set()
        self._materials = {m.name: m for m in materials}

    def mat(self, name):
        m = self._materials.get(name)
        if m is None:
            self.missing.add(name)
            m = self._materials[name] = bpy.data.materials.get(name) or bpy.data.materials.new(name)
        return m


def build_car(quality="draft", parts=None, strict=False):
    """Same call and same result as common.build_car: (ctx, {part: {name: object}}, {}). `parts` is not supported: the file holds the whole car."""
    if parts is not None:
        raise ValueError("the chase car always comes whole; use common.build_car for single parts")
    if "P992_Body" in bpy.data.objects:
        raise RuntimeError("a car is already in this file")            # a second one would get .001 names and Motion would miss it
    with bpy.data.libraries.load(ensure(quality)) as (src, dst):
        dst.collections, dst.materials = ["P992"], list(src.materials)
    col = dst.collections[0]
    bpy.context.scene.collection.children.link(col)
    for lib in [q for q in bpy.data.libraries if not q.users_id]:
        bpy.data.libraries.remove(lib)
    built = {}
    for o in col.all_objects:
        built.setdefault(o.get("p992_part", "body"), {})[o.name] = o
    bpy.context.view_layer.update()
    return ChaseCtx(quality, col, dst.materials), built, {}
