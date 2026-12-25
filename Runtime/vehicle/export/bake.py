"""Blender: bakes the car's own procedural materials into textures. -- DIR LEVEL ATLAS PASS
Passes: color (base colour), orm (occlusion, roughness, metallic), normal (finished surface onto the reduced one: wheels), each its own process.
The values are read where they enter the shared 'Residue' group, so the textures hold the CLEAN car; wetness, dust and snow are added by the runtime shader.
The camera stands far away, which makes the materials fade out grain finer than a texel; that grain comes back as tiling detail in the shader."""
import json, os, sys, time
import bpy
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from atlas import SIZE, group
SAMPLES = {"color": 1, "orm": 1, "ao": 32, "normal": 1}         # occlusion is noisy but smooth in space: half size, many rays


def new_mesh(name, P, I, N=None, U=None, M=None, mats=()):
    me = bpy.data.meshes.new(name); me.vertices.add(len(P)); me.loops.add(I.size); me.polygons.add(len(I))
    me.vertices.foreach_set("co", P.astype(np.float32).ravel()); me.loops.foreach_set("vertex_index", I.astype(np.int32).ravel())
    me.polygons.foreach_set("loop_start", np.arange(0, I.size, 3, dtype=np.int32))
    for m in mats:
        me.materials.append(m)
    if M is not None:
        me.polygons.foreach_set("material_index", M.astype(np.int32))
    me.polygons.foreach_set("use_smooth", np.ones(len(I), bool)); me.update(calc_edges=True)
    if U is not None:
        me.uv_layers.new(name="UVMap").data.foreach_set("uv", U[I.ravel()].astype(np.float32).ravel())
    if N is not None:
        me.normals_split_custom_set((N[I.ravel()] if N.ndim == 2 else N.reshape(-1, 3)).tolist())
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); return o


def emit(m, socket):
    """Rewires a material so that it shows one of its own inputs as light: what = Color, Roughness or Metallic."""
    t = m.node_tree; N, L = t.nodes, t.links; out = next((n for n in N if n.type == "OUTPUT_MATERIAL"), None) or N.new("ShaderNodeOutputMaterial")
    res = next((n for n in N if n.type == "GROUP" and n.name == "Residue"), None); pr = next((n for n in N if n.type == "BSDF_PRINCIPLED"), None)
    e = N.new("ShaderNodeEmission"); src = None
    if res:
        src = res.inputs[socket]
    elif pr:
        src = pr.inputs["Base Color" if socket == "Color" else socket]
    if src is None or m.name.startswith(("Glass",)):
        e.inputs[0].default_value = (0, 0, 0, 1)
    elif src.is_linked:
        L.new(src.links[0].from_socket, e.inputs[0])
    else:
        v = src.default_value; e.inputs[0].default_value = tuple(v) if hasattr(v, "__len__") else (v, v, v, 1)
    L.new(e.outputs[0], out.inputs[0])


def main(d, lod, atlas, what):
    t0 = time.time(); lod = int(lod); J = json.load(open(os.path.join(d, "raw.json"))); Q = np.load(os.path.join(d, f"U{lod}.npz")); names = [m["name"] for m in J["materials"]]
    bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene
    for f in sorted(x for x in os.listdir(d) if x.startswith("src_") and x.endswith(".blend")):       # materials only; every part file has the shared ones, lights has the lamps
        with bpy.data.libraries.load(os.path.join(d, f)) as (a, b):
            b.materials = [m for m in a.materials if m in names and m not in bpy.data.materials]
    grey = bpy.data.materials.new("none"); mats = [bpy.data.materials.get(n) or grey for n in names]
    root = bpy.data.objects.new("P992_Body", None); sc.collection.objects.link(root)
    size = SIZE[atlas][lod] // (2 if what == "ao" else 1); img = bpy.data.images.new("bake", size, size, float_buffer=True, alpha=True); img.colorspace_settings.name = "Non-Color"
    for m in mats:
        if m.node_tree is None:
            m.use_nodes = True
        if what in ("color", "orm_r", "orm_m"):
            emit(m, dict(color="Color", orm_r="Roughness", orm_m="Metallic")[what])
        n = m.node_tree.nodes.new("ShaderNodeTexImage"); n.image = img; m.node_tree.nodes.active = n
    obs, keys = [], sorted({k.rsplit("|", 1)[0] for k in Q.files})
    for k in keys:
        node, cls = k.split("|")
        if group(node) != atlas:
            continue
        P, N, I, M, U = (Q[k + "|" + c] for c in "PNIMU")
        o = new_mesh(k, P, I, N, U, M[I[:, 0]], mats)
        o.matrix_world = [list(r) for r in np.array(J["rig"][node]["world"])]; obs.append(o)
        if what == "ao" and cls == "glass":
            o.hide_render = True; obs.pop()
    if what == "ao":                                    # ground under the car, so that the floor and sills are dark as on a road
        if atlas == "body":
            g = new_mesh("ground", np.array([[-9, -9, 0], [9, -9, 0], [9, 9, 0], [-9, 9, 0]], float), np.array([[0, 1, 2], [0, 2, 3]]))
            g.data.materials.append(grey)
        w = bpy.data.worlds.new("w"); sc.world = w; w.light_settings.distance = .60
    cam = bpy.data.objects.new("c", bpy.data.cameras.new("c")); cam.location = (0, -400, 120); sc.collection.objects.link(cam); sc.camera = cam
    sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = SAMPLES.get(what.split("_")[0], 4); sc.cycles.use_denoising = False; sc.cycles.use_adaptive_sampling = False
    b = sc.render.bake; b.margin = 3 if what == "ao" else 6; b.margin_type = "EXTEND"; b.use_clear = True; b.target = "IMAGE_TEXTURES"
    if what == "normal":                                # the finished surface, read by the reduced one
        Z = np.load(os.path.join(d, "raw.npz")); S = np.load(os.path.join(d, "seen.npz")); hi = []
        for node in {k.split("|")[0] for k in keys if group(k.split("|")[0]) == atlas}:
            s = S[node]; h = new_mesh("hi", Z[node + "|V"], Z[node + "|T"][s], Z[node + "|N"][s]); h.data.materials.append(grey); h.matrix_world = [list(r) for r in np.array(J["rig"][node]["world"])]; hi.append(h)
        for o in obs:
            o.data.materials.clear(); m = bpy.data.materials.new("t"); m.use_nodes = True; n = m.node_tree.nodes.new("ShaderNodeTexImage"); n.image = img; m.node_tree.nodes.active = n; o.data.materials.append(m)
        bpy.ops.object.select_all(action="DESELECT")
        with bpy.context.temp_override(active_object=obs[0], selected_editable_objects=obs):
            bpy.ops.object.join()
        o = obs[0]; b.use_selected_to_active = True; b.cage_extrusion = .0015; b.max_ray_distance = .004
        for h in hi:
            h.select_set(True)
        o.select_set(True); bpy.context.view_layer.objects.active = o
    else:
        for o in obs:
            o.select_set(True)
        bpy.context.view_layer.objects.active = obs[0]
    bpy.context.view_layer.update(); print("BAKE ready", round(time.time() - t0, 1), flush=True)
    bpy.ops.object.bake(type=dict(ao="AO", normal="NORMAL").get(what, "EMIT"))
    px = np.empty(size * size * 4, np.float32); img.pixels.foreach_get(px); px = px.reshape(size, size, 4)[::-1]     # row 0 = top, as in glTF
    np.save(os.path.join(d, f"B{lod}_{atlas}_{what}.npy"), px[..., :3].astype(np.float16)); print("BAKE done", atlas, lod, what, round(time.time() - t0, 1), "s", px[..., :3].mean((0, 1)), flush=True)


if __name__ == "__main__":
    main(*sys.argv[sys.argv.index("--") + 1:][:4])
