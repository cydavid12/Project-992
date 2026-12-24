"""Checks for the hero stores. Tools/bl bg World/stores_check.py [-- quick]
1 every store plans, twice the same, with signs that exist; 2 a picture in the override folder replaces a sign; 3 frame 1 equals frame 1801 (steam, screens, people); 4 memory and build time."""
import os
import sys
import tempfile
import time

import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import buildings as B                                                      # noqa: E402
import landmarks as LM                                                     # noqa: E402
import people                                                              # noqa: E402
import stores                                                              # noqa: E402
import stores_places                                                       # noqa: E402, F401
import stores_shops                                                        # noqa: E402, F401

rss = lambda: int(next(l for l in open("/proc/self/status") if l.startswith("VmRSS")).split()[1]) // 1024 if os.path.exists("/proc/self/status") else 0
bpy.ops.wm.read_factory_settings(use_empty=True)
s = bpy.context.scene
a, b = stores.Street("chk", 1), stores.Street("chk", 1)
for st in (a, b):
    for i, k in enumerate(sorted(stores.SHOPS)):
        st.add(k, (i * 20, 0, 0))
for p, q in zip(a.stores, b.stores):
    u, v = p["f"].m.arrays(), q["f"].m.arrays()
    assert np.array_equal(u[0], v[0]) and p["f"].items == q["f"].items, p["kind"]
    assert np.isfinite(u[0]).all(), p["kind"]
    for n in u[4]:
        if n.startswith("sign@"):
            stores.size(n[5:])
print("CHECK plan: ", len(a.stores), "stores, same twice, all signs found")
print("CHECK people closure (m):", people.check(a.actors("autumn")))

d = tempfile.mkdtemp()
im = bpy.data.images.new("t", 64, 16)
im.filepath_raw, im.file_format = os.path.join(d, "x0__konbini.png"), "PNG"
im.save()
keep, stores.OVERRIDE = stores.OVERRIDE, d
st = stores.Street("x", 1)
st.add("konbini", (0, 0, 0), people=False)
st.add("konbini", (30, 0, 0), people=False)
st.build(s.collection)
names = [[m.name for m in o.data.materials] for n, o in st.objects.items() if n.endswith("konbini") and o.type == "MESH"]
assert not any("sign_ov" in m for l in names for m in l)
st = stores.Street("y", 1)
st.add("konbini", (0, 40, 0), people=False, slot="x0")
st.add("konbini", (30, 40, 0), people=False, slot="x1")
st.build(s.collection)
got = [any("sign_ov" in m.name for m in o.data.materials) for n, o in st.objects.items() if n.endswith("konbini") and o.type == "MESH"]
assert got == [True, False], got
print("CHECK override: slot x0 changed, slot x1 not")
stores.OVERRIDE = keep

bpy.ops.wm.read_factory_settings(use_empty=True)
s = bpy.context.scene
s.render.engine = "CYCLES"
s.cycles.samples, s.cycles.use_denoising, s.cycles.seed, s.cycles.transparent_max_bounces = 8, False, 3, 24
s.render.resolution_x, s.render.resolution_y = 320, 180
cam = bpy.data.objects.new("C", bpy.data.cameras.new("C"))
s.collection.objects.link(cam)
s.camera, cam.data.lens = cam, 14
cam.location, cam.rotation_euler = (2, -13, 3), (1.62, 0, 0)
r0, t0 = rss(), time.time()
st = stores.Street("m", 2)
x = 0
for k in ("ramen", "konbini", "deli", "pharmacy"):
    x += stores.SIZE[k][0] / 2
    st.add(k, (x - 12, 0, 0))
    x += stores.SIZE[k][0] / 2
st.build(s.collection, camera=(0, -6, 1.5))
print("CHECK four stores: build", round(time.time() - t0, 1), "s, +", rss() - r0, "MB with", len(st.actors()), "people", len(st.objects), "objects")
LM.prepare()
kit = B.Kit("c", route=[(0, 0)])
kit.add("screen_tower", at=(-20, 4, 0), form="round", height=40)
kit.build(s.collection)
st.set_env(hour=21.0, gain=1.0)
px = []
out = os.path.join(d, "f.png")
for f in (1, 1801, 400):
    s.frame_set(f)
    st.pose(f)
    s.render.filepath = out
    t1 = time.time()
    bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(out)
    px.append(np.array(im.pixels[:]))
    bpy.data.images.remove(im)
    print("CHECK frame", f, round(time.time() - t1, 1), "s")
hwm = int(next(l for l in open("/proc/self/status") if l.startswith("VmHWM")).split()[1]) // 1024 if os.path.exists("/proc/self/status") else 0
print("CHECK loop: frame 1 against 1801, mean difference /255:", round(float(np.abs(px[0] - px[1]).mean() * 255), 4), "; against 400 (moving things):", round(float(np.abs(px[0] - px[2]).mean() * 255), 3), "; process peak MB", hwm)
