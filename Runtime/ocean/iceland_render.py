"""Puts a baked sea into the frozen Iceland frame and renders it.
Tools/bl heavy Runtime/ocean/iceland_render.py -- FRAME MESH|old OUT.png WxH SAMPLES [x,y,w,h crop in parts of the picture] [name=value ...]"""
import os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); CACHE = os.path.join(ROOT, "cache", "ocean"); sys.path[:0] = [os.path.join(ROOT, "World"), os.path.join(ROOT, "Effects"), HERE]
import bpy, numpy as np
a = sys.argv[sys.argv.index("--") + 1:]; frame, mesh, out, size, spp = int(a[0]), a[1], a[2], a[3], int(a[4]); crop = next((q for q in a[5:] if q.count(",") == 3), None); t = time.time()
bpy.ops.wm.open_mainfile(filepath=os.path.join(CACHE, "iceland_%04d%s.blend" % (frame, "_old" if mesh == "old" else ""))); sc = bpy.context.scene; r = sc.render
if mesh != "old":
    import water_ocean_bpy as WB
    name = mesh.split("_mesh_")[0]; q = np.load(os.path.join(CACHE, mesh)); st = np.load(os.path.join(CACHE, a[5] if a[5].endswith(".npz") else name + "_%06d.npz" % (int(mesh[-9:-4]) * 10))); st = {k: st[k] for k in ("angle", "origin", "dx", "h", "dry", "zb")}
    for o in list(sc.objects):
        if o.type == "MESH" and o.name.startswith("P992_Ice_Land"):
            if o.data.users > 1: o.data = o.data.copy()
            WB.settle(o, st)
    ob = WB.load(os.path.join(CACHE, mesh), sc.collection); sp = os.path.join(CACHE, mesh.replace("_mesh_", "_spray_"))
    if os.path.exists(sp): WB.spray(sp, sc.collection)
w, h = map(int, size.split("x")); r.engine = "CYCLES"; r.resolution_x, r.resolution_y, r.resolution_percentage = w, h, 100; sc.cycles.samples = spp; sc.cycles.use_adaptive_sampling = True; sc.cycles.adaptive_threshold = .015; sc.cycles.use_denoising = True; sc.cycles.denoiser = "OPENIMAGEDENOISE"; r.image_settings.file_format = "PNG"; r.use_persistent_data = False
if crop:
    x, y, cw, ch = map(float, crop.split(",")); r.use_border = r.use_crop_to_border = True; r.border_min_x, r.border_max_x, r.border_min_y, r.border_max_y = x, x + cw, 1 - y - ch, 1 - y
r.filepath = os.path.abspath(out); print("READY %.0f s" % (time.time() - t), flush=True); t = time.time(); bpy.ops.render.render(write_still=True); print("RENDER %.0f s" % (time.time() - t))
