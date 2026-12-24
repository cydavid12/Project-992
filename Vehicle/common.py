"""Shared build context for the 992 vehicle (coordinator-owned)."""
import importlib, os, sys, traceback
import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)


class Ctx:
    def __init__(self, quality="draft"):
        self.quality = quality
        self.collection = bpy.data.collections.new("P992")
        bpy.context.scene.collection.children.link(self.collection)
        self.root = bpy.data.objects.new("P992_Body", None)
        self.collection.objects.link(self.root)
        self._materials = None
        self.missing = set()

    def mat(self, name):
        if self._materials is None:
            try:
                self._materials = importlib.import_module("materials").build_all()
            except ImportError:
                self._materials = {}
        m = self._materials.get(name)
        if m is None:
            self.missing.add(name)
            m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
            self._materials[name] = m
        return m


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


PARTS = ["body", "aero", "lights", "details", "wheels", "interior"]


def build_car(quality="draft", parts=PARTS, strict=False):
    """Build requested parts. Returns (ctx, {part: objects}, {part: error})."""
    ctx, built, errors = Ctx(quality), {}, {}
    for p in parts:
        try:
            built[p] = importlib.import_module(p).build(ctx)
        except Exception as e:  # report, never hide, a broken part
            if strict:
                raise
            traceback.print_exc()
            errors[p] = repr(e)
    return ctx, built, errors
