"""Look development: stills of chosen frames from one build.
    P992_CAR_BLEND=car.blend Tools/bl heavy Locations/new-york/render.py -- TRACK OUT --frames 0,1080 [--size 640x416] [--samples 24] [--clip loop] [--check 1]"""
import ctypes, gc, importlib.util, json, os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import bpy
import numpy as np
A = sys.argv[sys.argv.index("--") + 1:]; opt = lambda k, d: A[A.index("--" + k) + 1] if "--" + k in A else d
hwm = lambda: round(int(next(l for l in open("/proc/self/status") if l.startswith("VmHWM")).split()[1]) / 2**20, 2)
t0 = time.time()
import scene
import pickle, ny_kit, people                             # body shapes are slow to mesh: previews keep them beside the output
pk = os.path.join(os.path.dirname(os.path.abspath(A[1])), "bodies.pickle")
if os.path.exists(pk):
    people._REST.update(pickle.load(open(pk, "rb")))
n0 = len(people._REST)
S = scene.build(opt("clip", "loop"), A[0], opt("quality", "final"), tuple(q for q in opt("events", "").split(",") if q))
if len(people._REST) > n0:
    try:
        b = pickle.dumps(people._REST)
        open(pk + ".tmp", "wb").write(b); os.replace(pk + ".tmp", pk)
    except Exception as e:
        print("bodies not cached:", e)
print("BUILT", round(time.time() - t0), "s", len(bpy.data.objects), "objects", len(S.lamps), "lamps", S.people.n, "people, lap error %.3f m, peak" % S.lap_error, hwm(), "GB", flush=True)


def state():
    """Everything visible, relative to the camera."""
    bpy.context.view_layer.update(); c = np.array(S.cam.matrix_world); cy = c[1, 3]; out = {"cam": np.r_[c[:3, :3].ravel(), c[0, 3], c[2, 3]]}
    for o in bpy.context.view_layer.objects:
        if o.hide_render or o.type not in ("MESH", "LIGHT"):
            continue
        m = np.array(o.matrix_world); m[1, 3] -= cy; n = o.name
        if n.startswith(("W992_", "P992T_")):
            n = n.split("_light_")[0] + (" x%.1f y%.1f" % (m[0, 3], m[1, 3]) if o.type == "LIGHT" else n)
        for a in ("_s0", "_s1", "_t0", "_t1"):
            n = n.replace(a, "")
        if "Drops" in n or "drops" in n or "streams" in n:
            continue
        e = [o.data.energy, *o.data.color] if o.type == "LIGHT" else [0.]
        if n.startswith("Life_"):
            v = np.empty(len(o.data.vertices) * 3, "f"); o.data.vertices.foreach_get("co", v); e = v[:600].tolist(); n = "Life_" + n.split("_")[1]
        r = m[:3].ravel()
        if o.name.startswith("P992_") and ("Spin" in str(o.parent) or o.parent and o.parent.name.startswith("P992_Spin")):
            r = m[:3, 3]
        if o.type == "LIGHT" and n.startswith("NY_L_"):  # numbered in build order, which differs between clips
            n = "%s x%.1f y%.1f z%.1f" % (n.rsplit("_", 1)[0], m[0, 3], m[1, 3], m[2, 3])
        out.setdefault(n, np.r_[r, e])
    for k, m in bpy.data.materials.items():
        if k.startswith(("NY_Sig", "NY_Hand", "NY_Man")):
            out["m" + k] = np.array([m.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value])
        if k.startswith("NY_Led_"):
            v = m.node_tree.nodes["phase"].outputs[0].default_value; out["m" + k] = np.array([np.cos(6.2832 * v), np.sin(6.2832 * v)])
    return out


if opt("check", ""):
    print("F0", S.frame(0)); a = state(); print("F1800", S.frame(1800)); b = state()
    miss = sorted(set(a) ^ set(b)); bad = sorted(((float(np.abs(a[k] - b[k]).max()), k) for k in set(a) & set(b) if a[k].shape == b[k].shape), reverse=True)
    print("CLOSURE", len(a), "items, only in one:", miss[:12], len(miss), "worst", [(round(e, 4), k) for e, k in bad[:8]], "over 1 cm:", sum(e > .01 for e, _ in bad), "peak", hwm(), "GB", flush=True)
if opt("dump", ""):                                      # --dump FRAME:FILE writes the state, or compares it when FILE exists (arrival 360 = loop 720)
    f, p = opt("dump", "").split(":"); S.frame(int(f)); a = state()
    if os.path.exists(p):
        b = pickle.load(open(p, "rb")); miss = sorted(set(a) ^ set(b)); bad = sorted(((float(np.abs(a[k] - b[k]).max()), k) for k in set(a) & set(b) if a[k].shape == b[k].shape), reverse=True)
        print("CLOSURE join", len(a), "items, only in one:", miss[:14], len(miss), "worst", [(round(e, 3), k) for e, k in bad[:8]], "over 1 cm:", sum(e > .01 for e, _ in bad), flush=True)
    else:
        pickle.dump(a, open(p, "wb"))
sc = bpy.context.scene; r, cy = sc.render, sc.cycles
r.engine = "CYCLES"; w, h = map(int, opt("size", "640x416").split("x")); r.resolution_x, r.resolution_y, r.resolution_percentage = w, h, 100
cy.samples, cy.use_adaptive_sampling, cy.adaptive_threshold, cy.use_denoising = int(opt("samples", "24")), True, float(opt("threshold", ".04")), True
cy.debug_use_compact_bvh = True; r.use_persistent_data = False
r.image_settings.file_format = "PNG"; os.makedirs(A[1], exist_ok=True)
shots = [(int(q), "") for q in opt("frames", "").split(",") if q] + [(int(q.split("@")[0]), q.split("@")[1]) for q in opt("shots", "").split(";") if q]
for i, (f, cam) in enumerate(shots):                     # --shots "1080@x,y,z,tx,ty,tz,fov;..." looks from anywhere, metres from the car
    t = time.time(); info = S.frame(f); sc.camera = S.cam
    if cam:
        from mathutils import Vector
        q = [float(v) for v in cam.split(",")]; q[1] += info["car_y"]; q[4] += info["car_y"]; c = bpy.data.objects.new("dbg", bpy.data.cameras.new("dbg")); sc.collection.objects.link(c); sc.camera = c
        c.location = q[:3]; c.rotation_euler = (Vector(q[3:6]) - Vector(q[:3])).to_track_quat("-Z", "Y").to_euler(); c.data.angle = q[6] * .01745; c.data.clip_end = 4000
    gc.collect(); ctypes.CDLL("libc.so.6").malloc_trim(0); t1 = time.time()
    r.filepath = f"{A[1]}/{opt('name', opt('clip', 'loop'))}_{f:04d}{'v%d' % i if cam else ''}.png"; bpy.ops.render.render(write_still=True)
    print("DONE", f, info, "set %.1f s render %.1f s peak" % (t1 - t, time.time() - t1), hwm(), "GB", flush=True)
