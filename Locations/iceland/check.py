"""Loop closure, measured:  Tools/bl light Locations/iceland/check.py -- TRACK_DIR OUT
Sets frames 0 and 1800 (relative to the camera they must agree), prints the largest differences, then renders the pair small."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
import numpy as np  # noqa: E402
import scene  # noqa: E402

track, out = sys.argv[sys.argv.index("--") + 1:][:2]
scene._paths()
import stage  # noqa: E402
s = scene.build("loop", track, "draft"); sc = bpy.context.scene; step = s.step


def co(o):
    v = np.empty(len(o.data.vertices) * 3, "f"); o.data.vertices.foreach_get("co", v)
    return v.reshape(-1, 3).astype(float) @ np.array(o.matrix_world)[:3, :3].T + np.array(o.matrix_world)[:3, 3]


def state(lap):
    d = step * lap; c = np.array(s.cam.matrix_world)
    r = dict(camera=np.r_[c[:3, :3].ravel(), c[:3, 3] - d], far=np.array(s.far.location) - d, ice=np.array(s.ranges[0].location) - d, gulls=co(s.flock.ob) - d)
    r["cars"] = np.array(sorted((np.array(o.root.matrix_world.translation) - d).tolist() for o, *_ in s.cars))
    r["surf"] = co(s.breakers.ob); r["sea"] = co(s.water[0][1])[::7]
    r["clocks"] = np.array([m.node_tree.nodes["Clock"].outputs[0].default_value for m in s.clocks])
    r["spin"] = np.array([np.ravel(bpy.data.objects["P992_Spin_" + w].matrix_world.to_3x3()) for w in ("FL", "FR", "RL", "RR")])
    return r


print("LAMPS", len(getattr(s, "next_lamps", [])), flush=True); s.frame(0); a = state(0); s.frame(1800); b = state(1)
for k in a:
    if k == "cars":   # vehicles are interchangeable copies: compare those within 900 m of the car
        A, B = ([q for q in v if abs(q[1] - a["camera"][-2]) < 900] for v in (a[k], b[k])); print("CLOSE cars", len(A), len(B), np.abs(np.array(A) - np.array(B)).max() if len(A) == len(B) and A else "MISMATCH" if A or B else 0)
    else:
        print("CLOSE", k, "%.6f" % np.abs(a[k] - b[k]).max(), flush=True)
r = sc.render; r.engine = "CYCLES"; r.resolution_x, r.resolution_y = 600, 390; sc.cycles.samples = 40; sc.cycles.use_denoising = True; r.use_persistent_data = True
for f in (0, 1800):
    s.frame(f); r.filepath = os.path.join(out, "seam_%04d.png" % f); bpy.ops.render.render(write_still=True); print("SEAM", f, flush=True)
