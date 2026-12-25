"""Any moving thing of the World libraries -> raw arrays (in Blender): Tools/bl light Runtime/cast/export/capture.py -- NAME OUT.npz
Plays the library's own pose(frame) at FPS and records every mesh: rigid ones as a matrix per frame, bending ones as points per frame. Colours are read from the materials;
smoke volumes and mist sheets are left out (the app makes those with particles) and named in the report. What to build is in actors.py."""
import json, os, sys
import numpy as np
import bpy
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", "..", "..")); sys.path[:0] = [HERE, os.path.join(ROOT, "World"), os.path.join(ROOT, "cache", "runtime", "cast", "craft")]
FPS = 15
HAZE = False            # holograms: volumes and veils are kept as light


def const(v):
    return np.array(v[:3], float) if hasattr(v, "__len__") else np.full(3, float(v))


class Look:
    """Reads a material's inputs as plain values: constants, attributes, simple mixes; a texture counts as its middle value."""

    def __init__(self, ob, me):
        self.ob, self.me = ob, me

    def attr(self, name, kind="GEOMETRY"):
        if kind in ("OBJECT", "INSTANCER"):
            o = self.ob; v = o.get(name)
            if v is None:
                return np.zeros(3) if name not in ("color",) else np.array(o.color[:3])
            return const(v) if hasattr(v, "__len__") else np.full(3, float(v))
        a = self.me.attributes.get(name) if self.me else None
        if a is None and self.me and self.me.color_attributes and name in ("", "Col"):
            a = self.me.color_attributes[0]
        if a is None:
            return np.full(3, .5)
        n = len(a.data); f = "color" if "COLOR" in a.data_type else "vector" if a.data_type in ("FLOAT_VECTOR", "FLOAT2") else "value"; w = {"color": 4, "vector": 3 if a.data_type == "FLOAT_VECTOR" else 2, "value": 1}[f]; d = np.zeros(n * w, np.float32)
        try:
            a.data.foreach_get(f, d)
        except TypeError:
            q = np.zeros(n, np.int32); a.data.foreach_get(f, q); d = q.astype(np.float32)
        d = d.reshape(n, w); d = d[:, :3] if w >= 3 else np.repeat(d[:, :1], 3, 1)
        if a.domain == "CORNER":
            vi = np.zeros(n, np.int32); self.me.loops.foreach_get("vertex_index", vi); o = np.zeros((len(self.me.vertices), 3)); c = np.zeros(len(o)); np.add.at(o, vi, d); np.add.at(c, vi, 1); d = o / np.maximum(c, 1)[:, None]
        elif a.domain == "FACE":
            o = np.zeros((len(self.me.vertices), 3)); c = np.zeros(len(o))
            for p in self.me.polygons:
                for i in p.vertices:
                    o[i] += d[p.index]; c[i] += 1
            d = o / np.maximum(c, 1)[:, None]
        return d

    def val(self, s, depth=0):
        if not s.is_linked or depth > 14:
            v = s.default_value if hasattr(s, "default_value") else 0.; return const(v)
        l = s.links[0]; n, out = l.from_node, l.from_socket; g = lambda k: self.val(k, depth + 1); t = n.type
        if t == "RGB" or t == "VALUE":
            return const(out.default_value)
        if t in ("ATTRIBUTE", "VERTEX_COLOR"):
            q = self.attr(n.attribute_name if t == "ATTRIBUTE" else n.layer_name, getattr(n, "attribute_type", "GEOMETRY")); return q
        if t == "OBJECT_INFO":
            return np.array(self.ob.color[:3]) if out.name == "Color" else np.full(3, .5)
        if t in ("MIX", "MIX_RGB"):
            I = [i for i in n.inputs if i.enabled]; f, a, b = g(I[0]), g(I[1]), g(I[2]); m = n.blend_type if t == "MIX_RGB" or n.data_type == "RGBA" else "MIX"; f = np.clip(f, 0, 1)
            r = {"MULTIPLY": a * b, "ADD": a + b, "SUBTRACT": a - b, "SCREEN": 1 - (1 - a) * (1 - b)}.get(m, b); return a * (1 - f) + r * f
        if t == "VALTORGB":
            e = n.color_ramp.elements
            if n.inputs[0].is_linked and n.inputs[0].links[0].from_node.type in ("ATTRIBUTE", "MATH", "MAP_RANGE", "VALUE"):
                x = np.atleast_2d(g(n.inputs[0]))[:, 0]; p = [q.position for q in e]; r = np.stack([np.interp(x, p, [q.color[k] for q in e]) for k in range(3)], 1); return r if len(r) > 1 else r[0]
            return np.mean([q.color[:3] for q in e], 0)
        if t == "MATH":
            a = [g(i) for i in n.inputs[:3]]; o = n.operation; r = {"ADD": a[0] + a[1], "SUBTRACT": a[0] - a[1], "MULTIPLY": a[0] * a[1], "DIVIDE": a[0] / np.where(a[1] == 0, 1, a[1]), "MAXIMUM": np.maximum(a[0], a[1]), "MINIMUM": np.minimum(a[0], a[1]), "MULTIPLY_ADD": a[0] * a[1] + (a[2] if len(a) > 2 else 0), "POWER": np.power(np.maximum(a[0], 0), a[1]),
                                                                         "GREATER_THAN": (a[0] > a[1]) * 1., "LESS_THAN": (a[0] < a[1]) * 1., "SINE": np.sin(a[0]), "ABSOLUTE": np.abs(a[0])}.get(o, a[0]); return np.clip(r, 0, 1) if n.use_clamp else r
        if t == "VECT_MATH":
            a = [g(i) for i in n.inputs[:2]]; return {"ADD": a[0] + a[1], "MULTIPLY": a[0] * a[1]}.get(n.operation, a[0] * (g(n.inputs["Scale"]) if n.operation == "SCALE" else 1))
        if t == "MAP_RANGE":
            x, a, b, c, d = (g(n.inputs[k]) for k in (0, 1, 2, 3, 4)); return c + (d - c) * np.clip((x - a) / np.where(b == a, 1, b - a), 0, 1)
        if t in ("TEX_NOISE", "TEX_VORONOI", "TEX_WAVE", "TEX_MUSGRAVE", "TEX_WHITE_NOISE", "TEX_GRADIENT", "LAYER_WEIGHT", "FRESNEL"):
            return np.full(3, .25 if t in ("LAYER_WEIGHT", "FRESNEL") else .5)
        if t == "BLACKBODY":
            k = float(np.mean(g(n.inputs[0]))) / 1000; return np.array([1., np.clip(.39 * np.log(max(k, 1) * 10) - .63, 0, 1), np.clip(.54 * np.log(max(k * 10 - 10, 1)) - 1.19, 0, 1)])
        for i in n.inputs:
            if i.is_linked and i.type in ("RGBA", "VALUE", "VECTOR"):
                return g(i)
        return np.full(3, .5)


def shaders(m):
    """The surface shaders that make up a material, with the volume flag."""
    if m is None or m.node_tree is None:
        return [], False
    out = next((n for n in m.node_tree.nodes if n.type == "OUTPUT_MATERIAL" and n.is_active_output), None); found, todo, seen = [], [], set()
    if out is None:
        return [], False
    todo = [l.from_node for l in out.inputs["Surface"].links]
    while todo:
        n = todo.pop()
        if n.name in seen:
            continue
        seen.add(n.name)
        if n.type in ("MIX_SHADER", "ADD_SHADER"):
            todo += [l.from_node for i in n.inputs if i.type == "SHADER" for l in i.links]
        elif n.type == "GROUP":
            todo += [q for q in n.node_tree.nodes if q.type.startswith("BSDF") or q.type in ("EMISSION",)]
        else:
            found.append(n)
    return found, bool(out.inputs["Volume"].links)


def look(ob, me, m, nverts):
    """dict of colour (n,3), rough, metal, glow (3,), kind: solid glass light; None if nothing can be drawn."""
    S, vol = shaders(m); L = Look(ob, me); P = next((n for n in S if n.type == "BSDF_PRINCIPLED"), None)
    if P is None:
        E = next((n for n in S if n.type == "EMISSION"), None); D = next((n for n in S if n.type in ("BSDF_DIFFUSE", "BSDF_GLOSSY", "BSDF_GLASS", "BSDF_TRANSLUCENT")), None)
        if D is None and E is None:
            if m is not None and HAZE:
                return dict(color=np.array([.10, .62, 1.]), rough=1., metal=0., glow=np.full(3, 1.), kind="light")
            return None if m is not None else dict(color=np.full(3, .4), rough=.7, metal=0., glow=np.zeros(3), kind="solid")
        if E is not None:
            c = np.atleast_2d(L.val(E.inputs[0])); s = float(np.mean(L.val(E.inputs[1]))); soft = any(n.type == "BSDF_TRANSPARENT" for n in S)
            return dict(color=c if len(c) > 1 else c[0], rough=1., metal=0., glow=np.full(3, s), kind="haze" if soft and D is None and not HAZE else "light")
        return dict(color=L.val(D.inputs[0]), rough=.6, metal=0., glow=np.zeros(3), kind="glass" if D.type == "BSDF_GLASS" else "solid")
    if any(x in m.name for x in ("Mist", "Foam", "Dust", "Smoke")) and not HAZE:
        return dict(color=np.zeros(3), rough=1., metal=0., glow=np.zeros(3), kind="haze")
    f = lambda k: float(np.mean(L.val(P.inputs[k]))); e = np.atleast_2d(L.val(P.inputs["Emission Color"])).mean(0) * f("Emission Strength"); al = f("Alpha")
    own = ob.original.get("paint") if m.name.startswith("SC_Paint") and not m.name.startswith("SC_Paint2") else None      # our supercars: the paint sits behind layers of dust and carbon
    return dict(color=const(own) if own is not None else L.val(P.inputs["Base Color"]), rough=f("Roughness"), metal=f("Metallic"), glow=e, kind="glass" if f("Transmission Weight") > .4 or al < .45 else "solid")


def record(frames, pose, skip=(), root=None):
    """frames: Blender frame numbers; pose(frame) or None (keyframes only). Returns parts and report."""
    sc = bpy.context.scene; parts, order, dropped = {}, [], {}; T = len(frames); mats = {}
    for i, f in enumerate(frames):
        sc.frame_set(int(f), subframe=float(f) - int(f))
        if pose:
            pose(float(f))
        bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get()
        for it in dg.object_instances:
            ob = it.object; o = ob.original
            if ob.type not in ("MESH", "CURVE", "SURFACE", "FONT") or o.hide_render or any(s in o.name for s in skip):
                continue
            key = (o.name, tuple(it.persistent_id[:4]) if it.is_instance else ())
            if key in dropped:
                continue
            M = np.array(it.matrix_world); me = ob.data if ob.type == "MESH" else ob.to_mesh()
            if me is None or not len(me.polygons):
                continue
            n = len(me.vertices); key = (*key, n)                                  # a damaged version of a mesh is a piece of its own
            if key in dropped:
                continue
            if key not in parts and sum(k[:2] == key[:2] for k in parts) >= 4:
                dropped[key] = "a new mesh every frame"; continue
            co = np.zeros(n * 3, np.float32); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
            if key not in parts:
                me.calc_loop_triangles(); nt = len(me.loop_triangles); F = np.zeros(nt * 3, np.int32); me.loop_triangles.foreach_get("vertices", F); LT = np.zeros(nt * 3, np.int32); me.loop_triangles.foreach_get("loops", LT); mi = np.zeros(nt, np.int32); me.loop_triangles.foreach_get("material_index", mi)
                cn = np.zeros(len(me.loops) * 3, np.float32); me.corner_normals.foreach_get("vector", cn); slots = [s.material for s in ob.material_slots] or list(me.materials) or [None]; LK = [look(ob, me, m, n) for m in slots]; keep = np.array([LK[min(k, len(LK) - 1)] is not None and LK[min(k, len(LK) - 1)]["kind"] != "haze" for k in mi], bool)
                if not keep.any():
                    dropped[key] = "volume or mist"; continue
                parts[key] = dict(name=o.name, rest=co, F=F.reshape(-1, 3)[keep], N=cn.reshape(-1, 3)[LT].reshape(-1, 3, 3)[keep], mi=mi[keep], looks=LK, slots=[m.name if m else "none" for m in slots], M=np.zeros((T, 4, 4), np.float32), on=np.zeros(T, bool), P=None, VN=None, glow=np.zeros((T, len(slots), 3), np.float32)); order.append(key)
            p = parts[key]
            p["M"][i], p["on"][i] = M, True
            for k, m in enumerate([s.material for s in ob.material_slots] or list(me.materials) or [None]):
                if m and k < len(p["looks"]) and p["looks"][k]:
                    q = look(ob, None, m, n) if any(p["looks"][k]["glow"] > 0) or any(x in m.name.lower() for x in ("lamp", "light", "glow", "emit", "neon", "beacon", "eye", "head", "tail", "turn", "brake")) else None
                    if q:
                        p["glow"][i, k] = q["glow"]
            if p["P"] is not None or np.abs(co - p["rest"]).max() > 1e-4:
                if p["P"] is None:
                    p["P"] = np.repeat(p["rest"][None], T, 0); p["VN"] = np.zeros((T, n, 3), np.float32)
                p["P"][i] = co
            if p["VN"] is not None or p["P"] is not None or o.modifiers or me.shape_keys:
                vn = np.zeros(n * 3, np.float32); me.vertex_normals.foreach_get("vector", vn)
                if p["VN"] is None:
                    p["VN"] = np.zeros((T, n, 3), np.float32)
                p["VN"][i] = vn.reshape(-1, 3)
    return [parts[k] for k in order if k not in dropped and parts[k]["on"].any()], {k[0]: v for k, v in dropped.items()}


if __name__ == "__main__":
    import actors
    name, out = sys.argv[sys.argv.index("--") + 1:][:2]; bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; sc.render.fps = 30; cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam")); sc.collection.objects.link(cam); sc.camera = cam
    spec = actors.ACTORS[name]; HAZE = bool(spec.get("haze")); pose, seconds, meta = actors.build(name, spec, sc, cam); frames = 1 + np.arange(int(seconds * FPS) + 1) * 30 / FPS; parts, dropped = record(frames, pose, spec.get("skip", ()))
    A, info = {}, []
    for i, p in enumerate(parts):
        A.update({f"{i}_rest": p["rest"], f"{i}_F": p["F"], f"{i}_N": p["N"].astype(np.float32), f"{i}_mi": p["mi"], f"{i}_M": p["M"], f"{i}_on": p["on"], f"{i}_glow": p["glow"]})
        if p["P"] is not None:
            A[f"{i}_P"], A[f"{i}_VN"] = p["P"], p["VN"]
        L = []
        for k, q in enumerate(p["looks"]):
            q = q or dict(color=np.zeros(3), rough=1., metal=0., glow=np.zeros(3), kind="haze"); c = np.atleast_2d(q["color"]); L.append(dict(kind=q["kind"], rough=q["rough"], metal=q["metal"], name=p["slots"][k]))
            A[f"{i}_c{k}"] = np.clip(c, 0, 4).astype(np.float32)
        info.append(dict(name=p["name"], looks=L))
    np.savez(out, meta=json.dumps(dict(meta, name=name, fps=FPS, frames=len(frames), parts=info, dropped=dropped)), **A); print("CAPTURED", name, len(parts), "parts", sum(p["P"] is not None for p in parts), "bend,", sum(len(p["F"]) for p in parts), "triangles, left out:", json.dumps(dropped)[:300])
