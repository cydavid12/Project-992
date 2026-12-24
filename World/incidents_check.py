"""Checks: Tools/bl light World/incidents_check.py -- [stills_dir]. Own root object, mirrored side, sloped curved ground, any-frame independence, clearances."""
import math
import os
import sys

import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import celebrations as C  # noqa: E402
import incidents as I  # noqa: E402
import incidents_fx as X  # noqa: E402
import traffic  # noqa: E402

bad = []


def ok(name, cond, info=""):
    print("CHECK", "ok  " if cond else "FAIL", name, info); bad.append(name) if not cond else None


def foreign_root():
    """A car that traffic.Library does not know: plain empty with mesh children and spin empties, as another library would hand over."""
    lib = traffic.Library(); v = lib.spawn("exotic_mid", "src", seed=3, lod=1, paint=(.02, .05, .30)); root = bpy.data.objects.new("OtherCar", None); bpy.context.scene.collection.objects.link(root); b = X.obj("OtherCar_shell", v.body.data.copy(), root)
    for k in v.body.keys():
        b[k] = v.body[k]
    for i, w in enumerate(v.wheels):
        s = X.obj(f"OtherCar_spin{i}", None, root); s.location = w.location; X.obj(f"OtherCar_rim{i}", w.data, s)
    v.remove(); return root


def state(s):
    dg = bpy.context.evaluated_depsgraph_get(); out = []
    for o in sorted(s.col.objects, key=lambda o: o.name):
        out.append(np.array(o.matrix_world).ravel())
        if o.type == "MESH" and o.name.startswith(("INC_glass", "INC_trim", "INC_boxes", "INC_bank", "INC_chunks")):
            a = np.empty(3 * len(o.data.vertices), np.float32); o.data.vertices.foreach_get("co", a); out.append(a)
    return np.concatenate(out)


bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; slope = lambda x, y: .03 * y + .02 * x + 4e-4 * y * y
root = foreign_root(); e = I.plan("spin_wet", side=-1); s = X.Scene(e, cars={"car": root}, ground=slope, at=(5, 3, 0), heading=.4)
s.pose(40); bpy.context.view_layer.update(); s.pose(200); sc.frame_set(200); s.pose(200); bpy.context.view_layer.update(); a = state(s); s.pose(90); s.pose(200); bpy.context.view_layer.update(); b = state(s); ok("frame 200 is the same whatever came before", np.abs(a - b).max() < 1e-4, float(np.abs(a - b).max()))
ok("own root accepted, wheels found", len(s.rigs["car"].wheels) == 4, len(s.rigs["car"].wheels)); ok("own body crumpled", len(s.rigs["car"].swap) == 1)
p = e.run.pose("car", s.time(200)); ok("own root stands on the slope", abs(root.location[2] - slope(*p["pos"][:2])) < 1e-3); ok("mirrored barrier on the left", p["pos"][0] < 0)
wz = [(root.matrix_world.inverted() @ w.matrix_world).translation[2] for w in s.rigs["car"].wheels]; ok("wheels stay at hub height", max(abs(z - .345) for z in wz) < .03, [round(z, 3) for z in wz])
if len(sys.argv) > sys.argv.index("--") + 1 if "--" in sys.argv else False:
    out = sys.argv[sys.argv.index("--") + 1]; w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (.5, .6, .75, 1); sun = bpy.data.lights.new("s", "SUN"); sun.energy = 3; o = X.obj("s", sun); o.rotation_euler = (.8, .3, 0)
    V, F = X._grid(-30, 30, -70, 70, 1., slope, 0.); g = X.obj("g", X.raw_mesh("g", V, F, [traffic.material("Trim")]), s.root); c = bpy.data.objects.new("c", bpy.data.cameras.new("c")); sc.collection.objects.link(c); sc.camera = c; c.parent = s.root; x, y = p["pos"][:2]; c.location = (x + 6, y - 7, slope(x, y) + 2.4); d = np.array([x, y, slope(x, y) + .5]) - np.array(c.location); c.rotation_euler = (math.atan2(math.hypot(d[0], d[1]), -d[2]), 0, math.atan2(-d[0], d[1])); c.data.angle = .9
    sc.render.engine = "CYCLES"; sc.cycles.samples = 16; sc.cycles.use_denoising = True; sc.render.resolution_x, sc.render.resolution_y = 560, 360; sc.frame_set(200); s.pose(200); sc.render.filepath = os.path.join(out, "check_own_car.png"); bpy.ops.render.render(write_still=True)
for n in I.EVENTS:
    for sd in (1, -1):
        q = I.plan(n, sd).check(.1); ok(f"clearance {n} {sd:+d}", q[0] > 1.0, f"{q[0]:.2f} m at {q[1]} s ({q[2]})")
        h = I.plan(n, sd); k = max(-h.ego.A.min(), 0); ok(f"Porsche braking {n} {sd:+d}", k <= 3.5, round(float(k), 2)) if sd > 0 else None
th = np.arange(38, 56, .02); c = C.rainbow_colors(th); pr = (th > 40) & (th < 43.2); ok("primary bow: red outside, blue inside", th[pr][c[pr, 0].argmax()] > th[pr][c[pr, 2].argmax()], (round(float(th[pr][c[pr, 0].argmax()]), 2), round(float(th[pr][c[pr, 2].argmax()]), 2)))
se = (th > 49.5) & (th < 54); ok("secondary bow reversed", th[se][c[se, 0].argmax()] < th[se][c[se, 2].argmax()], (round(float(th[se][c[se, 0].argmax()]), 2), round(float(th[se][c[se, 2].argmax()]), 2)))
fb = C.Fireball((-.4, .8, .5), (.3, .9, .16)); lum = [float(sum(np.sum(q[1]) for q in fb.ribbons(t))) for t in (10., 25., 45., 60.)]; ok("fireball trail fades slowly for a minute", all(x > y > 0 for x, y in zip(lum, lum[1:])) and lum[-1] > .05 * lum[1], [round(x, 2) for x in lum])
print("CHECK", "ALL PASS" if not bad else f"{len(bad)} FAILED: {bad}")
