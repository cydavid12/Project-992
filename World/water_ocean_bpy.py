"""Blender side of the ocean: loads a surface file from water_ocean_mesh.surface and gives it one material for deep water, surf, foam, wash and wet sand.

    ob = load(path, collection, water="atlantic"); settle(land_object, bed_file) lowers a terrain mesh a little under the wash"""
import bpy
import numpy as np

# body: light the water sends back up (diffuse albedo), deep and surf-zone; k: absorption + backscatter per metre (r, g, b), after Jerlov water types;
# bed: albedo of the wet seabed seen through shallow water; sand: dry and wet beach
WATER = dict(
    atlantic=dict(deep=(.010, .026, .031), surf=(.050, .068, .066), k=(.42, .16, .14), bed=(.016, .016, .017), sand=(.020, .020, .021), silt=.8),
    miami=dict(deep=(.006, .060, .095), surf=(.09, .20, .21), k=(.36, .045, .032), bed=(.50, .46, .37), sand=(.46, .41, .33), silt=.12),
    amalfi=dict(deep=(.003, .024, .052), surf=(.06, .14, .15), k=(.36, .050, .028), bed=(.22, .21, .18), sand=(.24, .22, .19), silt=.05),
    fjord=dict(deep=(.0035, .0085, .0085), surf=(.02, .035, .032), k=(.55, .30, .38), bed=(.05, .05, .045), sand=(.06, .058, .052), silt=.1))


class _N:
    """Small node helper: every call returns an output socket."""

    def __init__(self, tree): self.t = tree

    def new(self, kind, out=0, props=None, **inp):
        n = self.t.nodes.new("ShaderNode" + kind)
        for a, b in (props or {}).items(): setattr(n, a, b)
        for a, b in inp.items():
            i = n.inputs[int(a[1:])] if a[0] == "i" and a[1:].isdigit() else n.inputs[a.replace("_", " ")]
            self.put(i, b)
        return n.outputs[out]

    def put(self, i, b):
        if isinstance(b, bpy.types.NodeSocket): self.t.links.new(b, i)
        elif hasattr(i.default_value, "__len__") and not hasattr(b, "__len__"): i.default_value = [b] * len(i.default_value)
        elif hasattr(b, "__len__") and len(i.default_value) == 4 and len(b) == 3: i.default_value = (*b, 1)
        else: i.default_value = b

    def m(self, op, a, b=0.0, c=0.0, clamp=False): return self.new("Math", 0, dict(operation=op, use_clamp=clamp), i0=a, i1=b, i2=c)
    def v(self, op, a, b=(0, 0, 0), out=0, **k): return self.new("VectorMath", out, dict(operation=op), i0=a, i1=b, **k)
    def step(self, a, b, x): return self.new("MapRange", 0, dict(interpolation_type="SMOOTHSTEP"), Value=x, From_Min=a, From_Max=b)
    def mix(self, f, a, b): return self.new("Mix", 2, dict(data_type="RGBA"), i0=f, i6=a, i7=b)
    def mixf(self, f, a, b): return self.new("Mix", 0, dict(data_type="FLOAT"), i0=f, i2=a, i3=b)
    def attr(self, n, out=2): return self.new("Attribute", out, dict(attribute_name=n))


def _image(name, a):
    n = a.shape[0]; im = bpy.data.images.new(name, n, n, float_buffer=True, is_data=True); p = np.ones((n, n, 4), "f4"); p[..., :2] = np.swapaxes(a, 0, 1); im.pixels.foreach_set(p.ravel()); im.pack(); return im


def material(name, q, water="atlantic"):
    W = WATER[water]; m = bpy.data.materials.new(name); m.use_nodes = True; t = m.node_tree; N = _N(t); b = t.nodes["Principled BSDF"]; A = {k: N.attr(k) for k in ("fresh", "foam", "depth", "dry", "roll", "crest", "det0", "det1", "det2")}; rest = N.attr("rest", 1)
    # --- foam: threads and islands that break up as the air leaves; pattern carried by two clocks
    def pattern(at):
        s = N.new("SeparateXYZ", 0, i0=N.attr(at, 1)); x, y, w = s.node.outputs; p = N.new("CombineXYZ", 0, i0=N.m("MULTIPLY", x, .82), i1=y); warp = N.new("TexNoise", 1, Vector=p, Scale=.55, Detail=4.0, Roughness=.6); p = N.v("ADD", p, N.v("SCALE", N.v("SUBTRACT", warp, (.5, .5, .5)), Scale=1.5)); p2 = N.v("ADD", p, N.v("SCALE", N.v("SUBTRACT", N.new("TexNoise", 1, Vector=p, Scale=3.1, Detail=3.0), (.5, .5, .5)), Scale=.35))
        cell = lambda sc, hi, q_=p2: N.step(0, hi, N.new("TexVoronoi", 0, dict(feature="DISTANCE_TO_EDGE"), Vector=q_, Scale=sc)); big = N.new("TexNoise", 0, Vector=p, Scale=.28, Detail=6.0, Roughness=.62)
        g = N.m("ADD", N.m("MULTIPLY", cell(.62, .42), .34), N.m("ADD", N.m("MULTIPLY", cell(1.9, .40), .26), N.m("MULTIPLY", cell(5.5, .4), .16))); return N.m("ADD", g, N.m("MULTIPLY", N.m("SUBTRACT", big, .5), .95)), w, p2
    (g1, w1, p1), (g2, w2, p2) = pattern("pc"), pattern("pc2"); dens = N.m("MAXIMUM", N.m("MULTIPLY", A["fresh"], 1.12), N.m("MULTIPLY", A["foam"], .74))
    cov = lambda g: N.step(-.02, .17, N.m("SUBTRACT", N.m("MULTIPLY", dens, 1.18), N.m("ADD", g, .16))); foam = N.m("ADD", N.m("MULTIPLY", cov(g1), w1), N.m("MULTIPLY", cov(g2), w2), clamp=True); foam = N.m("MULTIPLY", foam, N.step(.01, .10, dens))
    # --- water body
    dep = N.m("MAXIMUM", A["depth"], 0.0); tr = [N.m("EXPONENT", N.m("MULTIPLY", dep, -2.1 * k)) for k in W["k"]]; T = N.new("CombineColor", 0, i0=tr[0], i1=tr[1], i2=tr[2]); surf = N.m("MULTIPLY", N.step(3.4, .8, dep), W["silt"]); air = N.m("MULTIPLY", N.m("ADD", N.m("MULTIPLY", A["foam"], .55), N.m("MULTIPLY", A["fresh"], .6)), .8, clamp=True)
    body = N.mix(N.m("MAXIMUM", surf, air), W["deep"], W["surf"]); lift = N.step(.5, 2.2, A["crest"]); body = N.mix(N.m("MULTIPLY", lift, .45), body, tuple(1.9 * c for c in W["surf"])); body = N.mix(T, body, W["bed"]) if False else N.new("VectorMath", 0, dict(operation="ADD"), i0=N.v("MULTIPLY", body, N.v("SUBTRACT", (1, 1, 1), T)), i1=N.v("MULTIPLY", tuple(.54 * c / (1 - .48 * c) for c in W["bed"]), T))
    # --- sand: a mirror while a film of water is on it, dull and dark once drained, then dry
    soak = N.new("TexNoise", 0, Vector=rest, Scale=.45, Detail=5.0); age = N.m("MULTIPLY", A["dry"], N.m("ADD", .55, N.m("MULTIPLY", soak, .9))); film = N.step(16.0, 1.0, age); damp = N.step(150.0, 25.0, age); isle = N.step(.012, .003, dep); sand = N.mix(damp, W["sand"], tuple(.42 * c for c in W["sand"]))
    col = N.mix(isle, body, sand); fo = N.mix(N.step(.2, .9, foam), (.42, .50, .52), (.80, .82, .83)); t.links.new(N.mix(foam, col, fo), b.inputs["Base Color"])
    grit = N.new("TexNoise", 0, Vector=rest, Scale=140.0, Detail=2.0); rs = N.m("ADD", N.mixf(film, N.mixf(damp, .85, .42), .045), N.m("MULTIPLY", grit, .03)); rw = .5 * (max(float(q["mss"]), 1e-4) ** .5); r = N.mixf(isle, max(.03, min(.25, rw ** .5 * .55)), rs); t.links.new(N.mixf(foam, r, .92), b.inputs["Roughness"]); b.inputs["IOR"].default_value = 1.334
    # --- slopes of the waves the mesh does not carry
    def slope(i, L, rot=0.0, gain=1.0):
        v = N.v("SCALE", rest, Scale=1 / L)
        if rot: v = N.new("VectorRotate", 0, dict(rotation_type="Z_AXIS"), Vector=v, Angle=rot)
        im = t.nodes.new("ShaderNodeTexImage"); im.image = IM[i]; im.interpolation = "Cubic"; t.links.new(v, im.inputs[0]); return N.v("SCALE", im.outputs[0], Scale=gain)
    IM = [_image(f"{name}_slope{i}", q["slope%d" % i]) for i in (0, 1, 2)]; calm = N.m("SUBTRACT", 1.0, N.m("MULTIPLY", foam, .75)); s2 = N.v("SCALE", N.v("ADD", slope(2, float(q["L2"]), 0, .72), slope(2, float(q["L2"]) * 1.618, .45, .72)), Scale=A["det2"])
    s = N.v("ADD", N.v("ADD", N.v("SCALE", slope(0, float(q["L0"])), Scale=A["det0"]), N.v("SCALE", slope(1, float(q["L1"])), Scale=A["det1"])), s2); s = N.v("SCALE", N.v("MULTIPLY", s, (1, 1, 0)), Scale=N.m("MULTIPLY", calm, N.mixf(isle, 1.0, .06)))
    nrm = N.v("NORMALIZE", N.v("SUBTRACT", N.new("NewGeometry", 1), s)); fh = N.m("ADD", N.m("MULTIPLY", foam, .5), N.m("MULTIPLY", N.m("MULTIPLY", N.new("TexNoise", 0, Vector=p1, Scale=5.0, Detail=6.0, Roughness=.7), foam), N.m("ADD", .25, A["fresh"]))); t.links.new(N.new("Bump", 0, Height=fh, Distance=.10, Strength=.7, Normal=nrm), b.inputs["Normal"])
    t.links.new(N.m("MAXIMUM", N.m("SUBTRACT", 1.0, isle), N.m("MAXIMUM", N.step(280.0, 120.0, A["dry"]), foam)), b.inputs["Alpha"]); m.cycles.emission_sampling = "NONE"; m.cycles.use_bump_map_correction = False; return m


def load(path, collection, water="atlantic", name="P992_Ocean", haze=True):
    q = np.load(path); co, F = q["co"], q["quads"]; me = bpy.data.meshes.new(name); me.vertices.add(len(co)); me.vertices.foreach_set("co", co.ravel()); me.loops.add(F.size); me.loops.foreach_set("vertex_index", F.ravel()); me.polygons.add(len(F)); me.polygons.foreach_set("loop_start", np.arange(0, F.size, 4, dtype="i4")); me.update(calc_edges=True)
    e1, e2 = co[F[0, 1]] - co[F[0, 0]], co[F[0, 3]] - co[F[0, 0]]
    if e1[0] * e2[1] - e1[1] * e2[0] < 0: me.flip_normals()
    me.polygons.foreach_set("use_smooth", np.ones(len(F), bool))
    for k in ("fresh", "foam", "depth", "dry", "roll", "crest", "det0", "det1", "det2"): me.attributes.new(k, "FLOAT", "POINT").data.foreach_set("value", q[k].astype("f4"))
    for k in ("pc", "pc2", "rest"): me.attributes.new(k, "FLOAT_VECTOR", "POINT").data.foreach_set("vector", q[k].astype("f4").ravel())
    mt = material(name, q, water); me.materials.append(mt); ob = bpy.data.objects.new(name, me); collection.objects.link(ob)
    if haze:
        try:
            import sky_blender; sky_blender.apply_haze([mt])
        except (ImportError, KeyError): pass
    return ob


def spray(path, collection, name="P992_Ocean_Spray", color=(.80, .83, .85), gain=1.0):
    """Drops as small bright points. path: npz with p [n, 3] (world) and r."""
    q = np.load(path); p, r = q["p"], q["r"] * gain; me = bpy.data.meshes.new(name); me.vertices.add(len(p)); me.vertices.foreach_set("co", p.astype("f4").ravel()); me.attributes.new("rad", "FLOAT", "POINT").data.foreach_set("value", r.astype("f4")); ob = bpy.data.objects.new(name, me); collection.objects.link(ob)
    m = bpy.data.materials.new(name); m.use_nodes = True; N = _N(m.node_tree); b = m.node_tree.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = (*color, 1); b.inputs["Roughness"].default_value = .9; b.inputs["Alpha"].default_value = .55; b.inputs["Transmission Weight"].default_value = 0; b.inputs["Subsurface Weight"].default_value = 0
    g = bpy.data.node_groups.new(name, "GeometryNodeTree"); g.interface.new_socket("G", in_out="INPUT", socket_type="NodeSocketGeometry"); g.interface.new_socket("G", in_out="OUTPUT", socket_type="NodeSocketGeometry"); a, z = g.nodes.new("NodeGroupInput"), g.nodes.new("NodeGroupOutput"); mp = g.nodes.new("GeometryNodeMeshToPoints"); at = g.nodes.new("GeometryNodeInputNamedAttribute"); at.inputs[0].default_value = "rad"; sm = g.nodes.new("GeometryNodeSetMaterial"); sm.inputs["Material"].default_value = m
    L = g.links; L.new(a.outputs[0], mp.inputs["Mesh"]); L.new(at.outputs[0], mp.inputs["Radius"]); L.new(mp.outputs[0], sm.inputs["Geometry"]); L.new(sm.outputs[0], z.inputs[0]); ob.modifiers.new("Points", "NODES").node_group = g
    try:
        import sky_blender; sky_blender.apply_haze([m])
    except (ImportError, KeyError): pass
    return ob


def settle(ob, state, drop=.22, laps=(0,)):
    """Lower a terrain mesh under the wash, so that its small bumps do not come through the film of water. state: a shore file; laps: offsets [x, y] to try."""
    q = state; c, s = np.cos(float(q["angle"])), np.sin(float(q["angle"])); o = q["origin"]; dx = float(q["dx"]); ny, nx = q["h"].shape; me = ob.data; v = np.zeros(len(me.vertices) * 3, "f4"); me.vertices.foreach_get("co", v); v = v.reshape(-1, 3); M = np.array(ob.matrix_world); w = v @ M[:3, :3].T + M[:3, 3]
    x, y = ((w[:, 0] - o[0]) * c + (w[:, 1] - o[1]) * s) / dx, (-(w[:, 0] - o[0]) * s + (w[:, 1] - o[1]) * c) / dx; i, j = np.floor(x).astype(int), np.floor(y).astype(int) % ny; ok = (i >= 0) & (i < nx); d = np.zeros(len(v), "f4"); wet = np.minimum(q["dry"], 400)[j[ok], i[ok]]; zb = q["zb"][j[ok], i[ok]]; d[ok] = np.where(zb < 3.2, np.clip((330 - wet) / 60, 0, 1), 0); z = w[:, 2] - drop * d
    far = ok & (d > 0); z[far] = np.minimum(z[far], q["zb"][j[far], i[far]] - .03); v[:, 2] += z - w[:, 2]; me.vertices.foreach_set("co", v.ravel()); me.update()
