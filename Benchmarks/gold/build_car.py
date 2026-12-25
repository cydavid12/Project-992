"""Build the Porsche once at full quality and keep it as cache/gold/car.blend (collection P992), so stage renders start quickly.
Tools/bl heavy Benchmarks/gold/build_car.py"""
import os, sys, time, bpy
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "Vehicle"))
import common
t = time.time(); common.clear_scene()
bpy.ops.scene.new() if not bpy.data.scenes else None
ctx, built, err = common.build_car(os.environ.get("GOLD_CAR_QUALITY", "final"), strict=True)
import mathutils
lo, hi = mathutils.Vector((1e9,) * 3), mathutils.Vector((-1e9,) * 3); tris = 0
for o in ctx.collection.all_objects:
    if o.type == "MESH":
        tris += sum(len(p.vertices) - 2 for p in o.data.polygons)
        for c in o.bound_box:
            w = o.matrix_world @ mathutils.Vector(c)
            lo, hi = mathutils.Vector(map(min, lo, w)), mathutils.Vector(map(max, hi, w))
print("GOLD car", round(time.time() - t), "s", "bounds", [round(x, 3) for x in lo], [round(x, 3) for x in hi], "tris", tris, "missing mats", sorted(ctx.missing))
out = os.path.join(ROOT, "cache", "gold", "car.blend"); os.makedirs(os.path.dirname(out), exist_ok=True)
bpy.ops.file.pack_all() if bpy.data.images else None
bpy.ops.wm.save_as_mainfile(filepath=out, compress=True)
