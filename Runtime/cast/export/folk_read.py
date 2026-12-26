"""Inside Blender: FBX of the avatar library -> npz. folk_read.py -- <raw folder> <out folder> [part/parts]   (avatars: mesh, weights, rest frames; motions: every bone's frame, gaits at 30 per second, the rest at 10)
World axes of the numbers: metres, z up, the person looks along -y."""
import os, sys
import bpy
import numpy as np
raw, out = sys.argv[sys.argv.index("--") + 1:][:2]; os.makedirs(out, exist_ok=True); part, parts = (int(x) for x in (sys.argv[-1] if "/" in sys.argv[-1] and len(sys.argv[-1]) < 6 else "0/1").split("/"))


def files():
    for d, _, fs in os.walk(raw):
        for f in fs:
            if f.endswith(".fbx"):
                yield os.path.join(d, f)


def mat(m): return np.array(m, np.float64)


for j, p in enumerate(sorted(files(), key=lambda p: ("Animations" in p and not ("_walk_" in p or "_run_" in p), p))):
    if j % parts != part:
        continue
    n = os.path.basename(p).replace(".max.fbx", "").replace(".fbx", ""); z = os.path.join(out, n + ".npz")
    if os.path.exists(z):
        continue
    bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.wm.fbx_import(filepath=p)
    arm = next(o for o in bpy.data.objects if o.type == "ARMATURE"); names = [b.name for b in arm.data.bones if "Animations" not in p or b.name.startswith("Bip01") and "Nub" not in b.name and not any(k in b.name[8:] for k in ("Eye", "Mouth", "Lip", "lip", "Cheek", "Canin", "Masse", "Tongue"))]; W = mat(arm.matrix_world); A = dict(bones=np.array(names))
    if "Animations" in p:
        s = bpy.context.scene; a, b = (int(round(x)) for x in bpy.data.actions[0].frame_range); k3 = 1 if "_walk_" in n or "_run_" in n else 3; F = range(a, b + 1, k3); T = np.zeros((len(F), len(names), 4, 4), np.float32); A["fps"] = 30 / k3
        for j, f in enumerate(F):
            s.frame_set(f)
            for i, k in enumerate(names):
                T[j, i] = mat(arm.matrix_world) @ mat(arm.pose.bones[k].matrix)
        A["frames"] = T
    else:
        o = max((o for o in bpy.data.objects if o.type == "MESH"), key=lambda o: len(o.data.vertices)); m = o.data; m.calc_loop_triangles(); M = mat(o.matrix_world); nl = len(m.loops); nt = len(m.loop_triangles)
        co = np.zeros(len(m.vertices) * 3); m.vertices.foreach_get("co", co); co = co.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]; no = np.zeros(nl * 3); m.corner_normals.foreach_get("vector", no); no = no.reshape(-1, 3) @ np.linalg.inv(M[:3, :3]); no /= np.maximum(np.linalg.norm(no, axis=1, keepdims=True), 1e-12)
        uv = np.zeros(nl * 2); m.uv_layers[0].data.foreach_get("uv", uv); lv = np.zeros(nl, int); m.loops.foreach_get("vertex_index", lv); tl = np.zeros(nt * 3, int); m.loop_triangles.foreach_get("loops", tl); tm = np.zeros(nt, int); m.loop_triangles.foreach_get("material_index", tm)
        g = [v.name for v in o.vertex_groups]; w = np.zeros((len(m.vertices), len(names)), np.float32)
        for v in m.vertices:
            for q in v.groups:
                if g[q.group] in names:
                    w[v.index, names.index(g[q.group])] = q.weight
        A.update(co=co, no=no, uv=uv.reshape(-1, 2), lv=lv, tri=tl.reshape(-1, 3), mat=tm, mats=np.array([x.name for x in m.materials]), w=w, rest=np.array([W @ mat(b.matrix_local) for b in arm.data.bones]))
    np.savez_compressed(z, **A); print("READ", n, flush=True)
