"""Turns a Kit into Blender objects (owner w25): one shell object per building, one point cloud per distinct piece."""
import random

import bpy
import numpy as np

import buildings_light as light
import buildings_mat as mat
from buildings_mesh import Mesh
from buildings_parts import PARTS

SMOOTH = 0.6


def to_mesh(name, m):
    v, loops, sizes, mi, names, attrs = m.arrays()
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(v))
    me.vertices.foreach_set("co", v.astype(np.float32).ravel())
    me.loops.add(len(loops))
    me.loops.foreach_set("vertex_index", loops.astype(np.int32))
    me.polygons.add(len(sizes))
    me.polygons.foreach_set("loop_start", np.concatenate([[0], np.cumsum(sizes)[:-1]]).astype(np.int32))
    me.polygons.foreach_set("material_index", mi.astype(np.int32))
    for n in names:
        me.materials.append(mat.get(n))
    for k, a in attrs.items():
        me.attributes.new(k, "FLOAT_VECTOR", "POINT").data.foreach_set("vector", a.astype(np.float32).ravel())
    me.update(calc_edges=True)
    me.shade_smooth()
    me.set_sharp_from_angle(angle=SMOOTH)
    return me


def _sign(name, text, size, lit, face, depth, mat_name=None):
    cu = bpy.data.curves.new(name, "FONT")
    cu.body, cu.size, cu.extrude, cu.align_x, cu.align_y = text, size, depth, "CENTER", "CENTER"
    cu.space_character, cu.shear, cu.offset = (1.18, 0.0, .004) if face == "wide" else (1.0, .28, .0) if face == "script" else (1.05, 0.0, .009)
    cu.resolution_u = 4
    o = bpy.data.objects.new(name, cu)
    bpy.context.scene.collection.objects.link(o)
    me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(o)
    bpy.data.curves.remove(cu)
    c = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", c)
    c = c.reshape(-1, 3)
    me.vertices.foreach_set("co", np.stack([c[:, 0], -c[:, 2], c[:, 1]], 1).ravel())       # stand up, face -Y
    me.materials.clear()
    me.materials.append(mat.get(mat_name or ("sign_lit" if lit else "trim_paint")))
    me.update()
    return me


def _group():
    nt = bpy.data.node_groups.get("BLD_Instance")
    if nt:
        return nt
    nt = bpy.data.node_groups.new("BLD_Instance", "GeometryNodeTree")
    nt.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    nt.interface.new_socket("Piece", in_out="INPUT", socket_type="NodeSocketObject")
    nt.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    N = nt.nodes.new
    i, o, info, inst, pts, rot, attr = (N(t) for t in ("NodeGroupInput", "NodeGroupOutput", "GeometryNodeObjectInfo", "GeometryNodeInstanceOnPoints", "GeometryNodeMeshToPoints",
                                                     "FunctionNodeEulerToRotation", "GeometryNodeInputNamedAttribute"))
    attr.data_type = "FLOAT_VECTOR"
    attr.inputs["Name"].default_value = "euler"
    L = nt.links.new
    L(i.outputs[0], pts.inputs["Mesh"])
    L(pts.outputs[0], inst.inputs["Points"])
    L(i.outputs[1], info.inputs["Object"])
    info.inputs["As Instance"].default_value = True
    L(info.outputs["Geometry"], inst.inputs["Instance"])
    L(attr.outputs["Attribute"], rot.inputs[0])
    L(rot.outputs[0], inst.inputs["Rotation"])
    L(inst.outputs[0], o.inputs[0])
    return nt


def build(kit, collection=None):
    col = collection or bpy.context.scene.collection
    out, pre = {}, f"BLD_{kit.name}_"
    store = bpy.data.collections.new(pre + "pieces")                       # never linked to the scene: only instanced
    store.use_fake_user = True

    def link(name, data, c=col):
        o = bpy.data.objects.new(name, data)
        c.objects.link(o)
        if c is col:
            out[o.name] = o
        return o
    groups = list(kit._instances().items())
    text = {i: _sign(f"{pre}sign_{key[1]}_{i:03d}", **dict(key[2])) for i, (key, _) in enumerate(groups) if key[0] == "sign"}      # first, while the scene is small
    for i, b in enumerate(kit.buildings):
        if b.shell.n:
            o = link(f"{pre}{i:03d}_{b.style}", to_mesh(f"{pre}{i:03d}_{b.style}", b.shell))
            o.location, o.rotation_euler.z = b.at, b.yaw
            for k, v in b.attrs().items():
                o[k] = [float(x) for x in v]
            o["win_a"], o["win_b"] = [4.0, 19.8, b.id], [99.0, 99.0, 3900.0 + 900.0 * b.id]        # lobbies stay lit all night
    ng = _group()
    piece = next(s.identifier for s in ng.interface.items_tree if s.name == "Piece")
    for i, ((name, lod, kw), rows) in enumerate(groups):
        n = f"{pre}{name}_{lod}_{i:03d}"
        if name == "sign":
            me = text[i]
        else:
            m = Mesh()
            PARTS[name](m, lod, **dict(kw))
            me = to_mesh(n, m)
        src = link(n + "_piece", me, store)
        pm = bpy.data.meshes.new(n)
        pm.vertices.add(len(rows))
        pm.vertices.foreach_set("co", np.array([r[0] for r in rows], np.float32).ravel())
        data = {"euler": [(0, 0, r[1]) for r in rows]}
        for k in ("org", "tint", "trim", "accent", "bld"):
            data[k] = [r[2].attrs()[k] for r in rows]
        wins = []
        for j, (p, _, b, use) in enumerate(rows):
            rng = random.Random(f"{kit.name}/{name}/{p[0]:.2f}/{p[1]:.2f}/{p[2]:.2f}")
            wins.append(light.window("shop" if name == "shopfront" else use, rng, b.p["lit"]))
        data["win_a"], data["win_b"] = [w[0] for w in wins], [w[1] for w in wins]
        for k, a in data.items():
            pm.attributes.new(k, "FLOAT_VECTOR", "POINT").data.foreach_set("vector", np.array(a, np.float32).ravel())
        o = link(n, pm)
        md = o.modifiers.new("instances", "NODES")
        md.node_group = ng
        md[piece] = src
    return out
