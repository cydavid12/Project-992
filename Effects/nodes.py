"""Small expression helper so shader maths reads like maths. S wraps a float socket."""
import bpy


class S:
    def __init__(self, tree, sock):
        self.t, self.s = tree, sock

    def _op(self, op, *a, clamp=False):
        n = self.t.nodes.new("ShaderNodeMath"); n.operation = op; n.use_clamp = clamp
        for i, v in enumerate((self,) + a):
            if isinstance(v, S):
                self.t.links.new(v.s, n.inputs[i])
            else:
                n.inputs[i].default_value = float(v)
        return S(self.t, n.outputs[0])

    def __add__(s, o): return s._op("ADD", o)
    def __radd__(s, o): return s._op("ADD", o)
    def __sub__(s, o): return s._op("SUBTRACT", o)
    def __rsub__(s, o): return (s * -1.0) + o
    def __mul__(s, o): return s._op("MULTIPLY", o)
    def __rmul__(s, o): return s._op("MULTIPLY", o)
    def __truediv__(s, o): return s._op("DIVIDE", o)
    def __pow__(s, o): return s._op("POWER", o)
    def __neg__(s): return s * -1.0
    def exp(s): return s._op("EXPONENT")
    def abs(s): return s._op("ABSOLUTE")
    def sqrt(s): return s._op("SQRT")
    def max(s, o): return s._op("MAXIMUM", o)
    def min(s, o): return s._op("MINIMUM", o)
    def sat(s): return s._op("ADD", 0.0, clamp=True)
    def gt(s, o): return s._op("GREATER_THAN", o)
    def lt(s, o): return s._op("LESS_THAN", o)

    def smooth(s, a, b):
        n = s.t.nodes.new("ShaderNodeMapRange"); n.interpolation_type = "SMOOTHSTEP"
        s.t.links.new(s.s, n.inputs[0])
        for i, v in ((1, a), (2, b)):
            if isinstance(v, S):
                s.t.links.new(v.s, n.inputs[i])
            else:
                n.inputs[i].default_value = v
        return S(s.t, n.outputs[0])


def value(tree, name, v=0.0):
    """Named Value node; animated per frame with set_values."""
    n = tree.nodes.new("ShaderNodeValue"); n.name = n.label = name
    n.outputs[0].default_value = v
    return S(tree, n.outputs[0])


def set_values(tree, **kw):
    for k, v in kw.items():
        tree.nodes[k].outputs[0].default_value = float(v)


def xyz(tree, vec):
    n = tree.nodes.new("ShaderNodeSeparateXYZ"); tree.links.new(vec, n.inputs[0])
    return [S(tree, o) for o in n.outputs]


def combine(tree, x, y, z):
    n = tree.nodes.new("ShaderNodeCombineXYZ")
    for i, v in enumerate((x, y, z)):
        if isinstance(v, S):
            tree.links.new(v.s, n.inputs[i])
        else:
            n.inputs[i].default_value = float(v)
    return n.outputs[0]


def noise(tree, vec, scale=1.0, detail=2.0, rough=0.5):
    n = tree.nodes.new("ShaderNodeTexNoise")
    tree.links.new(vec, n.inputs["Vector"])
    n.inputs["Scale"].default_value = scale
    n.inputs["Detail"].default_value = detail
    n.inputs["Roughness"].default_value = rough
    return S(tree, n.outputs[0])


def fresh_material(name):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    m.node_tree.nodes.clear()
    return m, m.node_tree


def collection(name="P992_FX"):
    c = bpy.data.collections.get(name)
    if c is None:
        c = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(c)
    return c


def object_for(name, layer, parent=None):
    """Create or reuse the single object of an effect. Re-running never duplicates it."""
    o = bpy.data.objects.get(name)
    if o is None:
        o = bpy.data.objects.new(name, bpy.data.meshes.new(name))
        collection().objects.link(o)
    o["p992_layer"] = layer
    if o.parent is not parent:
        o.parent = parent
        o.matrix_parent_inverse.identity()
    return o


def set_mesh(me, verts, faces, attrs=(), smooth=True):
    """verts (N,3), faces (M,k) constant k. attrs: (name, 'POINT', array)."""
    import numpy as np
    me.clear_geometry()
    n, m = len(verts), len(faces)
    if n == 0 or m == 0:
        return
    k = faces.shape[1]
    me.vertices.add(n); me.vertices.foreach_set("co", np.asarray(verts, np.float32).ravel())
    me.loops.add(m * k); me.loops.foreach_set("vertex_index", np.asarray(faces, np.int32).ravel())
    me.polygons.add(m); me.polygons.foreach_set("loop_start", np.arange(0, m * k, k, dtype=np.int32))
    me.update(calc_edges=True)
    me.polygons.foreach_set("use_smooth", np.full(m, smooth))
    for name, dom, arr in attrs:
        a = me.attributes.get(name) or me.attributes.new(name, "FLOAT", dom)
        a.data.foreach_set("value", np.asarray(arr, np.float32).ravel())
