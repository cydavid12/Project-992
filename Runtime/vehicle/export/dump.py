"""Blender: builds the car (Vehicle/) and writes what the export needs. -- QUALITY OUT_DIR PART
Run once per part of common.PARTS, all at the same time; join.py puts them together.
OUT_DIR/src_PART.blend   the car with its materials, for the texture bake
OUT_DIR/raw_PART.npz     triangles of every rigid node in that node's rest frame: <node>|V T N M O (points, triangles, corner normals, material, object)
OUT_DIR/raw_PART.json    nodes (parent, rest matrix), materials, objects, lights. Nothing here names a single body panel, so a changed car needs no change here."""
import json, math, os, sys, time
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "Vehicle"))
import bpy
import numpy as np
from mathutils import Matrix

LIVE = {"NODES", "HOOK"}                 # tyre contact (done by the tyre shader at run time) and cloth hooks: not baked in


def soup(me, W):
    """Points, triangles, corner normals and material numbers of a mesh, moved by the matrix W."""
    me.calc_loop_triangles(); n = len(me.loop_triangles)
    V = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get("co", V)
    def g(k, w=1):
        a = np.empty(n * w, np.int32); me.loop_triangles.foreach_get(k, a); return a
    T, L, M = g("vertices", 3).reshape(-1, 3), g("loops", 3), g("material_index")
    N = np.empty(len(me.loops) * 3, np.float32); me.corner_normals.foreach_get("vector", N); N = N.reshape(-1, 3)[L]
    A = np.array(W); R = A[:3, :3]; V = V.reshape(-1, 3) @ R.T + A[:3, 3]; N = N @ np.linalg.inv(R)
    if np.linalg.det(R) < 0:
        T, N = T[:, ::-1], N.reshape(-1, 3, 3)[:, ::-1].reshape(-1, 3)
    return V.astype(np.float32), T, (N / np.maximum(np.linalg.norm(N, axis=1), 1e-9)[:, None]).astype(np.float32).reshape(-1, 3, 3), M


def describe(m):
    """What a material is, for the runtime: the Principled constants, whether it glows or lets light through."""
    d = dict(name=m.name, view=list(m.diffuse_color)[:3], clear=False, glow=None, porosity=0.0, dirt=0.0)
    for n in (m.node_tree.nodes if m.node_tree else ()):
        if n.type == "BSDF_TRANSPARENT":
            d["clear"] = True
        elif n.type == "BSDF_PRINCIPLED":
            v = lambda k: n.inputs[k].default_value
            d.update(base=list(v("Base Color"))[:3], rough=v("Roughness"), metal=v("Metallic"), coat=v("Coat Weight"), transmission=v("Transmission Weight"))
            d["linked"] = [s.name for s in n.inputs if s.is_linked]
        elif n.type == "EMISSION":
            d["glow"] = dict(color=list(n.inputs[0].default_value)[:3], strength=n.inputs[1].default_value)
        elif n.type == "GROUP" and n.name == "Residue":
            d["porosity"], d["dirt"] = n.inputs["Porosity"].default_value, n.inputs["Dirt"].default_value
    return d


def main(quality, out, only):
    t0 = time.time(); os.makedirs(out, exist_ok=True)
    import common
    common.clear_scene(); ctx, built, errors = common.build_car(quality, parts=[only], strict=True)
    print("DUMP built", only, round(time.time() - t0), flush=True)
    part = {o.name: p for p, d in built.items() for o in (d.values() if isinstance(d, dict) else d) if o is not None}
    for o in ctx.collection.all_objects:
        for m in o.modifiers:
            if m.type in LIVE:
                m.show_viewport = m.show_render = False
    bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get()
    body = ctx.root
    empties = {o.name for o in ctx.collection.all_objects if o.type == "EMPTY"}
    rig, chunks, mats, lights, objs = {}, {}, {}, [], []

    def node_of(o):
        """The nearest empty above an object, or the object itself when something turns it (wipers, steering wheel: objects with children or an own pivot)."""
        p = o
        while p is not None and p.name not in empties:
            p = p.parent
        return p or body

    def add_node(e):
        if e.name in rig:
            return
        up = node_of(e.parent) if e.parent else None
        M = (up.matrix_world.inverted() if up else Matrix()) @ e.matrix_world
        rig[e.name] = dict(parent=up.name if up else None, matrix=[list(r) for r in M], world=[list(r) for r in e.matrix_world])
        if up:
            add_node(up)
    for o in ctx.collection.all_objects:
        if o.type == "EMPTY":
            add_node(o)
        elif o.type == "LIGHT":
            lights.append(dict(name=o.name, kind=o.data.type, energy=o.data.energy, color=list(o.data.color), world=[list(r) for r in o.matrix_world], size=getattr(o.data, "spot_size", 0)))
    for o in ctx.collection.all_objects:
        if o.type != "MESH":
            continue
        n = node_of(o); e = o.evaluated_get(dg); me = e.to_mesh()
        V, T, N, M = soup(me, n.matrix_world.inverted() @ o.matrix_world)
        slots = [s.material and s.material.original for s in e.material_slots] or [None]; e.to_mesh_clear()
        if not len(T):
            continue
        idx = []
        for m in slots:
            k = m.name if m else "none"
            mats.setdefault(k, (len(mats), describe(m) if m else dict(name=k, clear=False, glow=None))); idx.append(mats[k][0])
        c = chunks.setdefault(n.name, [])
        c.append((V, T, N, np.array(idx, np.int32)[np.clip(M, 0, len(idx) - 1)], len(objs)))
        objs.append(dict(name=o.name, node=n.name, part=part.get(o.name, ""), tris=len(T), pivot=[list(r) for r in n.matrix_world.inverted() @ o.matrix_world]))
    data = {}
    for k, c in chunks.items():
        b = np.cumsum([0] + [len(x[0]) for x in c])
        data[k + "|V"] = np.concatenate([x[0] for x in c]); data[k + "|T"] = np.concatenate([x[1] + b[i] for i, x in enumerate(c)])
        data[k + "|N"] = np.concatenate([x[2] for x in c]); data[k + "|M"] = np.concatenate([x[3] for x in c])
        data[k + "|O"] = np.concatenate([np.full(len(x[1]), x[4], np.int32) for x in c])
    np.savez(os.path.join(out, f"raw_{only}.npz"), **data)
    json.dump(dict(rig=rig, materials=[d for _, d in sorted(mats.values(), key=lambda q: q[0])], objects=objs, lights=lights, quality=quality),
              open(os.path.join(out, f"raw_{only}.json"), "w"), indent=1)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out, f"src_{only}.blend"), compress=False)
    print("DUMP done", only, round(time.time() - t0), sum(o["tris"] for o in objs), "triangles", flush=True)


if __name__ == "__main__":
    main(*sys.argv[sys.argv.index("--") + 1:][:3])
