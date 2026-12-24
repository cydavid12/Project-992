"""Scanned CC0 Poly Haven rocks (World/assets.json, cache/polyhaven/models) placed on a Terrain as face instances. Needs bpy."""
import os
import numpy as np
import bpy
from terrain_core import smooth
from terrain_mesh import MeshData, scatter_faces

CACHE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "cache", "polyhaven", "models")


def scan(name, max_faces=30000, gain=None, tex=1024, sat=.35):
    """Meshes of one scan: metres, Z up, centred, resting on z = 0. Reduced to max_faces and tex pixels. gain multiplies the albedo
    after its colour is reduced to `sat`, so that one scan suits several places."""
    tag = f"P992_Scan_{name}" + ("" if gain is None else "_" + "_".join(f"{g:.2f}" for g in gain)); old = [m for m in bpy.data.meshes if m.get("scan") == tag]
    if old:
        return old
    path = os.path.join(CACHE, name, name + ".gltf")
    if not os.path.exists(path):
        raise FileNotFoundError(path + ": run Tools/fetch_polyhaven.py")
    had, imgs, mats = set(bpy.data.objects), set(bpy.data.images), set(bpy.data.materials)
    bpy.ops.import_scene.gltf(filepath=path); new = [o for o in bpy.data.objects if o not in had]; out = []
    for i in bpy.data.images:
        if i not in imgs and max(i.size) > tex:
            i.scale(tex, tex); i.pack()
    if gain is not None:
        for m in bpy.data.materials:
            b = m not in mats and m.use_nodes and next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
            if b and b.inputs[0].links:
                src = b.inputs[0].links[0].from_socket; v = m.node_tree.nodes.new("ShaderNodeVectorMath"); v.operation = "MULTIPLY"; v.inputs[1].default_value = gain
                h = m.node_tree.nodes.new("ShaderNodeHueSaturation"); h.inputs["Saturation"].default_value = sat; m.node_tree.links.new(src, h.inputs["Color"]); m.node_tree.links.new(h.outputs[0], v.inputs[0]); m.node_tree.links.new(v.outputs[0], b.inputs[0])
    for o in [o for o in new if o.type == "MESH"]:
        n = len(o.data.polygons)
        if n > max_faces:
            d = o.modifiers.new("d", "DECIMATE"); d.ratio = max_faces / n
            me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        else:
            me = o.data.copy()
        me.transform(o.matrix_world); v = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get("co", v); v = v.reshape(-1, 3)
        v -= [*(v[:, :2].min(0) + v[:, :2].max(0)) / 2, np.percentile(v[:, 2], 2)]; me.vertices.foreach_set("co", v.ravel()); me.update(); me.name = tag; me["scan"] = tag; out.append(me)
    for o in new:
        bpy.data.objects.remove(o)
    for m in list(bpy.data.meshes):
        if m.users == 0 and not m.get("scan"):
            bpy.data.meshes.remove(m)
    return out


def _spread(P, gap):
    keep, cell = [], {}
    for i, p in enumerate(P[:, :2]):
        c = tuple(np.floor(p / gap).astype(int))
        if all(np.hypot(*(p - P[j, :2])) >= gap for a in (-1, 0, 1) for b in (-1, 0, 1) for j in cell.get((c[0] + a, c[1] + b), ())):
            cell.setdefault(c, []).append(i); keep.append(i)
    return np.array(keep, int)


def place(land, collection, name, ids, where="road", per_100m=8, gap=2.0, width=14, size=(.4, 1.1), level=0, gain=None, road=0, s_range=None,
          seed=0, laps=(-1, 2), max_faces=30000, sink=.12, origin=(0, 0, 0), clear=1.2):
    """where: 'road' beside the road, 'shore' along the waterline within `width` metres of the road, 'cut' standing in rock cuts and facing the road."""
    r = land.roads[road]; a, b = s_range or (0, r.L); rng = np.random.default_rng(seed + 77); want = int((b - a) / 100 * per_100m); n = want * (10 if where != "shore" else 60)
    s = rng.uniform(a, b, n); sg = rng.choice([-1, 1], n); o = clear + (width - clear) * rng.uniform(0, 1, n) ** (1 if where == "shore" else 1.6)
    if where == "cut":
        o = rng.uniform(2.3, 3.0, n)
    f = lambda q: np.interp(s, r.st, q); tx, ty = f(np.gradient(r.p[:, 0], r.st)), f(np.gradient(r.p[:, 1], r.st)); L = np.hypot(tx, ty); tx, ty = tx / L, ty / L
    u = sg * (o + np.where(sg > 0, f(r.hw[:, 1]), f(r.hw[:, 0]))); x, y = f(r.p[:, 0]) + u * ty, f(r.p[:, 1]) - u * tx
    e = land._eval(x, y); N = land.normal(x, y, .5); ok = (e["d"] > clear) & ~e["hole"]
    if where == "shore":
        ok &= (e["z"] > level - .9) & (e["z"] < level + 1.3)
    elif where == "cut":
        ok &= land._eval(x + sg * ty * 3, y - sg * tx * 3)["cut"] > .6
    else:
        ok &= (N[:, 2] > .7) & (rng.uniform(0, 1, n) < .12 + e["r"] + .5 * smooth(.25, .5, e["sl"]))
    k = np.flatnonzero(ok); P = np.c_[x, y, e["z"]][k]
    if not len(k):
        return []
    q = _spread(P, gap)[:want]; k, P = k[q], P[q]; sz = rng.uniform(0, 1, len(k)) ** 2 * (size[1] - size[0]) + size[0]
    up = np.tile([0., 0, 1], (len(k), 1)) if where == "cut" else (N[k] + [0, 0, 1]) / np.linalg.norm(N[k] + [0, 0, 1], axis=1, keepdims=True)
    head = np.c_[tx, ty, 0 * tx][k] * -sg[k, None] if where == "cut" else None                 # scan front (-Y) looks at the road
    protos = [m for i in ids for m in scan(i, max_faces, gain)]
    return scatter_faces(collection, name, protos, P - [0, 0, 1] * (sink * sz)[:, None], up, sz, seed, None, land.tile_offsets(laps), origin, head)
