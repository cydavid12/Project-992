"""The finished car, built once per version of Vehicle/ and then reopened from a library file kept in the track folder."""
import glob
import hashlib
import os
import sys

import bpy

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def load(quality, folder):
    h = hashlib.sha256(quality.encode())
    for f in sorted(glob.glob(ROOT + "/Vehicle/*.py") + glob.glob(ROOT + "/Vehicle/*.json")):
        h.update(open(f, "rb").read())
    path = os.path.join(folder, f"car_{quality}_{h.hexdigest()[:12]}.blend")
    if not os.path.exists(path):
        if os.path.join(ROOT, "Vehicle") not in sys.path:
            sys.path.insert(0, os.path.join(ROOT, "Vehicle"))
        import common
        ctx, _, errors = common.build_car(quality, strict=True)
        os.makedirs(folder, exist_ok=True)
        bpy.data.libraries.write(path + ".tmp", {ctx.collection}, fake_user=True)
        os.replace(path + ".tmp", path)
        return ctx.root, ctx.collection
    with bpy.data.libraries.load(path) as (_, dst):
        dst.collections = ["P992"]
    bpy.context.scene.collection.children.link(dst.collections[0])
    return bpy.data.objects["P992_Body"], dst.collections[0]
