"""Shop and lobby rooms of World/stores.py photographed once from the street, for the interior mapping of shop windows.
    /opt/blender/blender -b --factory-startup -P Runtime/worldgen/bake_shops.py -- [kind ...]     -> cache/worldgen/shared/shops/<kind>.png + .json
    python3 Runtime/worldgen/bake_shops.py                                                          -> cache/worldgen/shared/tex/shops_a.png (4 x 3 rooms)
The camera stands CAM metres in front of the middle of the shopfront at eye height; its picture plane is the shopfront itself, so the shader can trace any view ray back into the picture.
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
OUT = os.path.join(ROOT, "cache", "worldgen", "shared", "shops")
KINDS = ["surf", "icecream", "ventanita", "deli", "diner", "pizza", "pharmacy", "sneaker", "electronics", "bookshop", "bakery", "hotel"]
CAM, EYE, H = 4.0, 1.6, 3.0
PX = (1024, 512)


def render(kinds):
    import bpy
    import numpy as np
    sys.path.insert(0, os.path.join(ROOT, "World"))
    import stores
    import stores_places                                                   # noqa: F401  registers the sizes
    import stores_shops                                                    # noqa: F401
    os.makedirs(OUT, exist_ok=True)
    for k in kinds:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        sc = bpy.context.scene
        w, d = stores.SIZE[k][:2]
        st = stores.Street("wg_" + k, seed=11)
        st.add(k, at=(0, 0, 0), yaw=0, people=False)
        st.build(sc.collection, camera=(0, -CAM, EYE), season="summer")
        st.set_env(hour=13, wet=0, grime=.2, gain=1.0)
        cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
        sc.collection.objects.link(cam)
        sc.camera = cam
        cam.location, cam.rotation_euler = (0, -CAM, EYE), (math.pi / 2, 0, 0)
        c = cam.data
        c.clip_start, c.sensor_fit, c.sensor_width = CAM + .55, "HORIZONTAL", 36
        c.lens = 36 * CAM / w
        # the picture covers the shopfront w wide and H high: the lens is shifted down from eye height to the middle of the front
        c.shift_y = (H / 2 - EYE) / w
        sc.render.resolution_x, sc.render.resolution_y = PX
        sc.render.pixel_aspect_x, sc.render.pixel_aspect_y = 1.0, 1.0
        r = (H / w) / (PX[1] / PX[0])                                      # stretch so that the front fills the picture exactly
        if r > 1:
            sc.render.pixel_aspect_y = r
        else:
            sc.render.pixel_aspect_x = 1 / r
        world = bpy.data.worlds.new("w")
        world.use_nodes = True
        world.node_tree.nodes["Background"].inputs[0].default_value = (.75, .85, 1, 1)
        world.node_tree.nodes["Background"].inputs[1].default_value = 1.0
        sc.world = world
        sc.render.engine = "CYCLES"
        sc.cycles.samples, sc.cycles.use_denoising, sc.cycles.transparent_max_bounces, sc.cycles.max_bounces = 40, True, 24, 5
        sc.view_settings.view_transform, sc.view_settings.look = "Standard", "None"
        sc.render.image_settings.file_format, sc.render.image_settings.color_depth = "OPEN_EXR", "16"
        sc.render.filepath = os.path.join(OUT, k + ".exr")
        bpy.ops.render.render(write_still=True)
        im = bpy.data.images.load(sc.render.filepath)
        px = np.empty(PX[0] * PX[1] * im.channels, np.float32)
        im.pixels.foreach_get(px)
        np.save(os.path.join(OUT, k + ".npy"), px.reshape(PX[1], PX[0], im.channels)[::-1, :, :3].astype(np.float16))
        os.remove(sc.render.filepath)
        json.dump({"width": w, "depth": d}, open(os.path.join(OUT, k + ".json"), "w"))
        print("BAKED", k, w, d, flush=True)


def atlas():
    import numpy as np
    from PIL import Image
    A = np.zeros((PX[1] * 3, PX[0] * 4, 3), np.float32)
    for i, k in enumerate(KINDS):
        p = os.path.join(OUT, k + ".npy")
        if not os.path.exists(p) and "--partial" in sys.argv:             # only to look at other things while rooms are still baking
            continue
        if not os.path.exists(p):
            sys.exit("missing " + p)
        a = np.nan_to_num(np.load(p).astype(np.float32))
        a *= .30 / max(float(np.median(a.mean(-1))), 1e-4)                 # one common exposure for all rooms
        a = a * (1 + a / 6) / (1 + a)                                      # lamps roll off instead of clipping
        x, y = i % 4 * PX[0], i // 4 * PX[1]
        A[y:y + PX[1], x:x + PX[0]] = a
    A = np.clip(A, 0, 1)
    A = np.where(A <= .0031308, A * 12.92, 1.055 * A ** (1 / 2.4) - .055)
    Image.fromarray((A * 255 + .5).astype(np.uint8)).save(os.path.join(ROOT, "cache", "worldgen", "shared", "tex", "shops_a.png"))
    print("atlas written; depths", [json.load(open(os.path.join(OUT, k + ".json")))["depth"] for k in KINDS if os.path.exists(os.path.join(OUT, k + '.json'))])


if __name__ == "__main__":
    if "--" in sys.argv:
        render(sys.argv[sys.argv.index("--") + 1:] or KINDS)
    else:
        atlas()
