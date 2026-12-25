"""Does the weather run through the clip joins? Writes the camera-relative rain, rings and splashes of the join frames, then compares.
    Tools/bl light Locations/nocturne/joins.py -- TRACK CAR OUT loop|departure|arrival      (three separate runs)
    python3 Locations/nocturne/joins.py OUT                                                 (compares them)"""
import os, sys
import numpy as np
if "--" in sys.argv:
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import bpy, scene
    trk, car, out, clip = sys.argv[sys.argv.index("--") + 1:]; scene.CAR_LIB = car; L = scene.build(clip, trk, "final")
    for f, key in dict(loop=((0, "a"), (720, "b"), (1800, "c")), departure=((0, "a"),), arrival=((360, "b"),))[clip]:
        L.frame(f); bpy.context.view_layer.update(); r = {}
        for n in ("rain_near", "rain_mid", "rain_far", "splash", "cw_runs", "cw_water_drops"):
            o = bpy.data.objects.get("P992_FX_" + n)
            if o: v = np.empty(3 * len(o.data.vertices), "f"); o.data.vertices.foreach_get("co", v); M = np.array(L.cam.matrix_world.inverted() @ o.matrix_world); r[n] = v.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]
        im = bpy.data.images["P992_FX_RippleSlope"]; v = np.empty(len(im.pixels), "f"); im.pixels.foreach_get(v); r["rings"] = v; r["exposure"] = np.array([L.sc.view_settings.exposure]); r["camera"] = np.array(L.cam.matrix_world)[:3, :3]
        np.savez(f"{out}/join_{clip}_{key}.npz", **r)
else:
    d = lambda c, k: np.load(f"{sys.argv[1]}/join_{c}_{k}.npz")
    for name, p, q in (("departure 0 / loop 0", d("departure", "a"), d("loop", "a")), ("arrival 360 / loop 720", d("arrival", "b"), d("loop", "b")), ("loop 1800 / loop 0", d("loop", "c"), d("loop", "a"))):
        print(name, {k: "%.1e m of %d" % (np.abs(p[k] - q[k]).max(), len(p[k])) if p[k].shape == q[k].shape and p[k].size else "SIZE %d %d" % (len(p[k]), len(q[k])) for k in p.files})
