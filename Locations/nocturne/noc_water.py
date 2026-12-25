"""Water on the car at a fraction of the cost. Effects/beads places every drop as its own moving instance of a 280-triangle shape:
Cycles then keeps tens of thousands of swept boxes over the car, and two thirds of the render time went there (measured).
Here the same drops are one mesh that moves with the body, and a drop has 30 triangles: it covers one to three pixels."""
import bpy


def lighten(seg=10, rings=2):
    import beads, numpy as np
    from nodes import set_mesh
    rng = np.random.default_rng(4); n = 0
    for i in range(beads.PROTOTYPES):
        o = bpy.data.objects.get(f"P992_FX_bead_{i}")
        if o is None: continue
        v, f = beads._prototype(i, seg, rings, rng); top = 1 + rings * seg      # the open rim lies under the paint, so no floor is needed
        f = f[(f < top).all(1)]; m = list(o.data.materials); set_mesh(o.data, v[:top], f)
        if not o.data.materials:
            for q in m: o.data.materials.append(q)
        o.data.polygons.foreach_set("use_smooth", [True] * len(o.data.polygons)); o.data.update(); n += 1
    ng = bpy.data.node_groups.get("P992_FX_BeadInstancer")
    if ng and not any(k.bl_idname == "GeometryNodeRealizeInstances" for k in ng.nodes):
        out = next(k for k in ng.nodes if k.bl_idname == "NodeGroupOutput"); l = out.inputs[0].links[0]; src = l.from_socket
        r = ng.nodes.new("GeometryNodeRealizeInstances"); ng.links.new(src, r.inputs[0]); ng.links.new(r.outputs[0], out.inputs[0])
    return n
