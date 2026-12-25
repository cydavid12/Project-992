"""Tokyo for the render pipeline (Tools/SCENE_API.md): a rainy night lap, the way out to Nocturne and the way in from New York."""
import os, sys

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
for _p in (HERE, *(os.path.join(ROOT, d) for d in ("Vehicle", "Motion", "Effects", "World"))):
    if _p not in sys.path:
        sys.path.append(_p)

SCENE = {"api": 1, "weather": ["rain"], "light": ["night"], "interpolate": True,
         "movers_note": "oncoming cars, one car on the side road, the train; walkers are cross-faded"}
EXPOSURE = 1.0


def _lap():
    """Locations/tokyo/lap.py by path: other places may have a module of that name."""
    import importlib.util
    q = importlib.util.spec_from_file_location("tokyo_lap", os.path.join(HERE, "lap.py"))
    m = importlib.util.module_from_spec(q); q.loader.exec_module(m)
    return m


def prepare(track_dir):
    _lap().export(track_dir)


def _car(common, quality):
    """P992 collection; P992_CAR_BLEND may name a library file of the same car, for look development."""
    import bpy
    path = os.environ.get("P992_CAR_BLEND")
    if path and os.path.exists(path):
        with bpy.data.libraries.load(path) as (src, dst):
            dst.collections = ["P992"]
        bpy.context.scene.collection.children.link(dst.collections[0])
        return bpy.data.objects["P992_Body"], dst.collections[0], {}
    ctx, _, errors = common.build_car(quality)
    assert not errors, errors
    if path:
        bpy.data.libraries.write(path + ".tmp", {ctx.collection}, fake_user=True); os.replace(path + ".tmp", path)
    return ctx.root, ctx.collection, errors


class Scene:
    def __init__(self, lap, sc):
        self.lap, self.scene = lap, sc

    def frame(self, f):
        self.info = self.lap.frame(int(f))
        return self.info

    def movers(self):
        return self.lap.movers()


def build(clip, track_dir, quality):
    import bpy, loop
    L = loop.Lap(track_dir, quality, car=_car, clip=clip)
    sc = bpy.context.scene
    sc.view_settings.exposure = EXPOSURE
    s = Scene(L, sc); s.frame(0); loop.trim()
    return s
