"""How well loop frame 1800 returns to frame 0, measured relative to the camera (no rendering).
    Tools/bl light Locations/nocturne/closure.py -- TRACK_DIR [CAR_LIB]"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import numpy as np
import scene
a = sys.argv[sys.argv.index("--") + 1:]
scene.CAR_LIB = a[1] if len(a) > 1 else None
L = scene.build("loop", a[0], "draft")


def state():
    c = np.array(L.cam.matrix_world); cy = c[1, 3]; rel = lambda o: [*np.array(o.matrix_world)[:3, :3].ravel(), o.matrix_world.translation.x, o.matrix_world.translation.y - cy, o.matrix_world.translation.z]
    out = dict(camera=[*c[:3, :3].ravel(), c[0, 3], c[2, 3]], ego=rel(L.ego))
    out["wheels"] = [float(np.angle(np.exp(1j * bpy.data.objects["P992_Spin_" + w].rotation_euler.x))) for w in ("FL", "FR", "RL", "RR")]
    for n, obs in (("lamps", [o for o, *_ in L.lamps]), ("traffic", [v.root for v, *_ in L.traffic]), ("people", [q["o"] for q in L.crowd.items]), ("train", [L.train.children_recursive[0]])):
        vis = {v.root: not v.body.hide_render for v, *_ in L.traffic}
        on = [o for o in obs if vis.get(o, not o.hide_render)]
        out[n + "_shown"] = sorted(o.name for o in on); out[n] = [q for o in on for q in rel(o)]
    out["lamp_watts"] = [o.data.energy for o, *_ in L.lamps if not o.hide_render] + [o.data.energy for o, *_ in L.accents]
    for n in ("rain_near", "rain_mid", "rain_far", "spray_drops", "streams"):
        o = bpy.data.objects.get("P992_FX_" + n)
        if o:
            v = np.empty(len(o.data.vertices) * 3, "f"); o.data.vertices.foreach_get("co", v); out[n] = v
    for n in ("P992_FX_RippleSlope", "NOC_Waves"):
        im = bpy.data.images[n]; v = np.empty(len(im.pixels), "f"); im.pixels.foreach_get(v); out[n] = v
    q = L.sc.collection.objects; cols = [(L.lap, 0.)] + [(o.instance_collection, o.location.y) for o in q if o.instance_type == "COLLECTION" and not o.hide_render] + [(L.inner, 0.)]
    out["place_shown"] = sorted(f"{o.name} {o.location.x:.2f} {o.location.y + dy - cy:.1f}" for c_, dy in cols for o in c_.all_objects if o.type == "MESH" and 20. < o.location.y + dy - cy < 700. and not o.hide_render)
    return out


L.frame(0); p = state(); L.frame(1800); q = state()
for k in p:
    if k.endswith("_shown"):
        print("CLOSE", k, "same" if p[k] == q[k] else "DIFFERENT", len(p[k]), sorted(set(p[k]) ^ set(q[k]))[:6]); continue
    u, w = np.array(p[k], float), np.array(q[k], float)
    print("CLOSE", k, "max %.2e of %d values" % (np.abs(u - w).max() if len(u) else 0, len(u)) if u.shape == w.shape else "DIFFERENT SIZE %s %s" % (u.shape, w.shape))
