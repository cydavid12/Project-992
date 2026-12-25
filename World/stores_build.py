"""Blender side of World/stores.py: materials, meshes, instancing, lamps, people. Uses the node helpers and switchboard of buildings_mat."""
import math
import os

import bpy
import numpy as np
from mathutils import Vector

import buildings_mat as BM
import stores
from buildings_mesh import Mesh

_IMG = {}


def image(path):
    im = bpy.data.images.load(path, check_existing=True)
    return im


def _tex(g, path, uv, out=0):
    n = g.node("ShaderNodeTexImage", (uv,), None, extension="EXTEND")
    n.image = image(path)
    return BM.S(g, n.outputs[out])


def _solid(kind):
    """One shader per surface kind; colour, roughness, metalness and own light are face attributes."""
    m, g = BM._mat("ST_" + kind)
    e = BM._env(g)
    col = g.attr("fcol", "GEOMETRY")
    ro, me, em = g.sep(g.attr("fpbr", "GEOMETRY"))
    u, v, p, nz, h = BM.frame(g)
    nrm = None
    n1 = g.noise(p, 2.3, 4.0, .6)
    if kind in ("wood", "woodz"):                                          # boards 14 cm wide, grain along them
        a, b = (v, u) if kind == "wood" else (u, v)
        k = g.m("FLOOR", a / .14)
        t = g.noise(g.xyz(a * 26.0, b * 1.7, k * 7.3 + g.rnd(k) * 9.0), 1.0, 5.0, .62)
        gap = g.step(g.m("ABSOLUTE", (a / .14) % 1.0 - .5), .485, .497)
        c = g.mix(g.step(t, .30, .72), g.mix(1.0, col, (.58, .52, .46), "MULTIPLY"), g.mix(1.0, col, (1.18, 1.12, 1.05), "MULTIPLY"))
        c = BM._vary(g, c, g.rnd(k, 3.0), .82, 1.14)
        col = g.mix(gap * .8, c, g.mix(1.0, col, (.12, .10, .08), "MULTIPLY"))
        ro = ro + (t - .5) * .22
        nrm = BM._bump(g, t * .0006 - gap * .002)
    elif kind in ("tile", "tile10", "checker"):
        s = {"tile": .45, "tile10": .10, "checker": .30}[kind]
        fu, fv = (u / s) % 1.0, (v / s) % 1.0
        j = .004 / s if kind != "tile10" else .025
        ed = g.m("MINIMUM", g.m("MINIMUM", fu, 1 - fu), g.m("MINIMUM", fv, 1 - fv))
        gr = 1 - g.step(ed, j * .6, j * 1.4)
        r = g.rnd(g.m("FLOOR", u / s), g.m("FLOOR", v / s))
        c = BM._vary(g, col, r, .93, 1.05)
        if kind == "checker":
            odd = (g.m("FLOOR", u / s) + g.m("FLOOR", v / s)) % 2.0
            c = g.mix(odd, c, (.028, .027, .026))
        col = g.mix(gr, c, g.mix(1.0, col, (.45, .43, .40), "MULTIPLY"))
        ro = g.lerp(gr, ro + g.step(n1, .45, .75) * .16, .85)
        nrm = BM._bump(g, gr * -.0012 + r * .0004)
    elif kind == "terrazzo":
        vo = g.node("ShaderNodeTexVoronoi", {"Vector": p, "Scale": 55.0}, None)
        r = g.sep(BM.S(g, vo.outputs["Color"]))[0]
        col = g.mix((r > .55) * .55, col, g.mix(r, (.10, .09, .08), (.75, .66, .52)))
        ro = ro + g.step(n1, .45, .75) * .16
    elif kind == "fabric":
        w = g.noise(p, 9.0, 3.0)
        col = BM._vary(g, col, w, .85, 1.1)
        nrm = BM._bump(g, w * .012)
    elif kind == "brick":
        n = g.node("ShaderNodeTexBrick", {"Vector": g.xyz(u, v, 0), "Color1": g.mix(1.0, col, (1.15, 1.05, 1.0), "MULTIPLY"), "Color2": g.mix(1.0, col, (.7, .68, .68), "MULTIPLY"),
                                          "Mortar": (.30, .28, .25, 1), "Scale": 1.0, "Mortar Size": .006, "Brick Width": .22, "Row Height": .075}, None)
        col = BM._vary(g, BM.S(g, n.outputs[0]), n1, .8, 1.15)
        nrm = BM._bump(g, BM.S(g, n.outputs[1]) * -.004)
    else:
        col = BM._vary(g, col, n1, .90, 1.08)
        ro = ro + (n1 - .5) * .14
        if kind == "solid":                                                # rolled sheet and castings are never optically flat
            nrm = BM._bump(g, g.noise(p, 1.6, 2.0) * .0035)
    if kind == "out":
        col, ro = BM.weather(g, col, ro, (u, v, p, nz, h), .75, False)
    else:                                                                  # hand-height scuffs and dust on ledges
        col = g.mix(g.step(n1, .52, .80) * e["grime"] * .30 * (1 - me), col, g.mix(.7, col, (.06, .05, .04)))
    BM._finish(m, g, col, ro, me, nrm, g.attr("fcol", "GEOMETRY"), em * e["gain"])
    m.cycles.emission_sampling = "NONE"
    return m


def _goods(kind, pack):
    m, g = BM._mat("ST_" + kind)
    e = BM._env(g)
    geo = g.node("ShaderNodeNewGeometry", (), None)
    p = BM.S(g, geo.outputs["Position"])
    if kind in ("print", "pack"):
        a, b, t = g.sep(g.attr("tuv", "GEOMETRY"))
        if kind == "pack":
            t = g.sep(g.attr("data"))[0]
        a, b = g.m("MINIMUM", g.m("MAXIMUM", a, .012), .988), g.m("MINIMUM", g.m("MAXIMUM", b, .012), .988)
        c = _tex(g, pack, g.xyz((t % 16.0 + a) / 16.0, (15.0 - g.m("FLOOR", t / 16.0) + b) / 16.0, 0))
        c = g.mix(.14, c, (.30, .29, .27))                                 # printing inks are never as pure as screen colours
        return BM._finish(m, g, c, .32 if kind == "pack" else .45, 0.0, None)
    col = g.attr("icol")
    if kind == "icol":
        return BM._finish(m, g, BM._vary(g, col, g.noise(p, 30.0, 3.0), .82, 1.14), .42, ior=1.45)
    if kind == "bake":                                                     # crust: dark ridges, floury tops
        n = g.noise(p, 38.0, 5.0, .65)
        return BM._finish(m, g, g.mix(g.step(n, .35, .72), g.mix(1.0, col, (.42, .30, .22), "MULTIPLY"), g.mix(1.0, col, (1.25, 1.2, 1.1), "MULTIPLY")), .62, 0.0, BM._bump(g, n * .006))
    if kind == "leaf":
        return BM._finish(m, g, BM._vary(g, col, g.noise(p, 22.0, 3.0), .55, 1.35), .5)
    if kind == "gel":                                                      # drink through clear plastic, varnish, ice cream
        return BM._finish(m, g, BM._vary(g, col, g.noise(p, 14.0, 2.0), .75, 1.2), .10, ior=1.4)
    if kind == "imetal":
        return BM._finish(m, g, col, .22, 1.0, BM._bump(g, g.noise(p, 9.0, 2.0) * .003))
    raise KeyError(kind)


def _sign(path, name):
    """Printed panel. tuv.z = own light: 0 for paint and paper, about 2-4 for light boxes, 8+ for neon."""
    m, g = BM._mat("ST_sign_" + name)
    e = BM._env(g)
    a, b, em = g.sep(g.attr("tuv", "GEOMETRY"))
    n = g.node("ShaderNodeTexImage", (g.xyz(a, b, 0),), None, extension="EXTEND")
    n.image = image(path)
    c, al = BM.S(g, n.outputs[0]), BM.S(g, n.outputs[1])
    p = BM.S(g, g.node("ShaderNodeNewGeometry", (), None).outputs["Position"])
    k = g.noise(p, 1.1, 4.0, .65)
    paper = g.mix(g.step(k, .48, .78) * e["grime"] * .35, g.mix(.06, c, (.4, .39, .36)), g.mix(.6, c, (.08, .07, .06)))
    b = g.node("ShaderNodeBsdfPrincipled", {"Base Color": g.mix((em > .01) * .5, paper, (.02, .02, .02)), "Roughness": .34, "Emission Color": c,
                                            "Emission Strength": em * g.lerp(k, .72, 1.25) * e["gain"]})
    if path.endswith("sign.png"):                                          # only the shared sheet has see-through parts
        b = g.node("ShaderNodeMixShader", (g.step(al, .15, .85), g.node("ShaderNodeBsdfTransparent", ()), b))
    g.node("ShaderNodeOutputMaterial", (b,), None)
    m.cycles.emission_sampling = "NONE"
    return m


def _glass(name):
    """Shop glazing by daylight and by night: Fresnel reflection of the street, wiped middle, dust at the foot, a few finger marks. tuv = (metres x, metres z, state)."""
    m, g = BM._mat("ST_" + name)
    geo = g.node("ShaderNodeNewGeometry", (), None)
    p = BM.S(g, geo.outputs["Position"])
    e = BM._env(g)
    if name == "vitrine":                                                  # indoor counter glass: clean, thin
        cl = g.node("ShaderNodeBsdfTransparent", ((.95, .97, .96, 1),))
        fr = g.node("ShaderNodeFresnel", {"IOR": 1.4})
        g.node("ShaderNodeOutputMaterial", (g.node("ShaderNodeMixShader", (fr, cl, g.node("ShaderNodeBsdfGlossy", {"Color": (1, 1, 1, 1), "Roughness": .01}))),), None)
        return m
    x, z, _ = g.sep(g.attr("tuv", "GEOMETRY"))
    nrm = BM._bump(g, g.noise(p, .9, 2.0) * .010)                          # float glass sags a little: reflections wobble
    wipe = g.noise(g.xyz(x * 1.6 + z * .8, z * 5.0 - x, 0), 1.0, 5.0, .7)
    foot = g.step(z, .75, .0)
    touch = g.step(g.noise(p, 11.0, 5.0, .7), .60, .74) * g.step(g.m("ABSOLUTE", z - 1.15), .45, .1)
    drops = g.step(g.node("ShaderNodeTexVoronoi", {"Vector": g.xyz(x, z * .7, 0), "Scale": 95.0}, 0), .22, .10) * e["wet"] * g.step(g.noise(p, 3.0, 2.0), .40, .60)
    d = g.m("MINIMUM", (g.step(wipe, .5, .8) * .10 + foot * .16 + touch * .10) * (e["grime"] * 1.4), .4)
    fres = g.node("ShaderNodeFresnel", {"IOR": 1.55, "Normal": nrm})
    clear = g.node("ShaderNodeBsdfTransparent", ((.90, .94, .92, 1),))
    gloss = g.node("ShaderNodeBsdfGlossy", {"Color": (1, 1, 1, 1), "Roughness": .008 + d * .25, "Normal": nrm})
    dust = g.node("ShaderNodeBsdfDiffuse", ((.46, .44, .40, 1),))
    a = g.node("ShaderNodeMixShader", (d, clear, dust))
    g.node("ShaderNodeOutputMaterial", (g.node("ShaderNodeMixShader", (g.m("MINIMUM", fres * 1.7 + drops * .35, 1.0), a, gloss)),), None)
    return m


def _steam(name):
    """Rising steam on a few crossed sheets; tuv = (across -1..1, height 0..1, seed). Repeats every 1800 frames."""
    m, g = BM._mat("ST_" + name)
    a, h, s = g.sep(g.attr("tuv", "GEOMETRY"))
    t = BM._env(g)["frame"] / 1800.0
    layer = lambda o: g.node("ShaderNodeTexNoise", {"Vector": g.xyz(a * 1.3 + s, (h - t * 48.0 + o) * 1.4, s * 3.0), "Scale": 1.6, "Detail": 5.0, "Roughness": .62}, 0)
    t = t % 1.0
    n = g.lerp(t, layer(0.0), layer(48.0))                                 # fades into its own start, so frame 1800 meets frame 0
    f = g.step(n + (.5 - g.m("ABSOLUTE", a)) * .5, .50, .92) * g.step(h, 0.0, .15) * g.step(h, 1.0, .35) * .42
    b = g.node("ShaderNodeBsdfDiffuse", ((.92, .92, .92, 1),))
    tl = g.node("ShaderNodeBsdfTranslucent", ((.92, .92, .92, 1),))
    g.node("ShaderNodeOutputMaterial", (g.node("ShaderNodeMixShader", (f, g.node("ShaderNodeBsdfTransparent", ()), g.node("ShaderNodeMixShader", (.5, b, tl)))),), None)
    return m


def _screen(name):
    """Street screen. tuv = (u, v, programme): u, v pick the crop of a square picture. Six ten-second spots per minute with a wipe between them,
    a slow push-in and a passing sheen; every screen runs its own order. Repeats after 1800 frames."""
    m, g = BM._mat("ST_" + name)
    e = BM._env(g)
    u, v, s = g.sep(g.attr("tuv", "GEOMETRY"))
    p = BM.S(g, g.node("ShaderNodeNewGeometry", (), None).outputs["Position"])
    x, y, z = g.sep(p)
    path = os.path.join(stores.CACHE, "screen.png")
    c = (e["frame"] % 1800.0) / 300.0 + s
    k, t = g.m("FLOOR", c), c % 1.0

    def spot(n, zoom):
        i = g.m("FLOOR", g.rnd(n % 6.0, g.m("FLOOR", s * 97.0)) * 7.99)
        a, b = (u - .5) * zoom + .5, (v - .5) * zoom + .5
        a, b = g.m("MINIMUM", g.m("MAXIMUM", a, .004), .996), g.m("MINIMUM", g.m("MAXIMUM", b, .004), .996)
        return _tex(g, path, g.xyz((i % 4.0 + a) / 4.0, (1.0 - g.m("FLOOR", i / 4.0) + b) / 2.0, 0))
    cut = g.step(t * 14.0 - (u + v * .25), 1.15, 1.0)                      # 1 while the previous picture is still being wiped away
    col = g.mix(cut, spot(k, 1.0 - t * .10), spot(k + 5.0, .90))
    sheen = g.step(g.m("ABSOLUTE", (u + v * .5 - t * 2.2 + .3)), .10, .0) * .25
    col = g.mix(sheen, col, (1, 1, 1))
    px = .025                                                              # lamp grid close up, averaged from afar
    near = g.step(e["pixel"] * g.node("ShaderNodeCameraData", (), 1), px * .6, px * .2)
    w = x * .8 + y * .6
    grid = g.step(g.m("ABSOLUTE", (w / px) % 1.0 - .5), .5, .30) * g.step(g.m("ABSOLUTE", (z / px) % 1.0 - .5), .5, .30)
    cab = g.rnd(g.m("FLOOR", w), g.m("FLOOR", z), 3.0)                     # cabinets of one metre never match exactly
    BM._finish(m, g, (.012, .012, .014), .30, 0.0, None, col, g.lerp(near, .70, grid) * g.lerp(cab, .93, 1.04) * 1.9 * e["gain"])
    m.cycles.emission_sampling = "NONE"
    return m


def material(name, tex, slot, kind):
    if name.startswith("sign@"):
        n = name[5:]
        ov = tex["over"]
        for key in (f"{slot}/{n}", f"{kind}/{n}", n):                      # most exact match first
            if key in ov:
                return _cached(f"ST_sign_ov_{key}", lambda: _sign(ov[key], "ov_" + key))
        return _cached("ST_sign_sheet", lambda: _sign(tex["sign"], "sheet"))
    if name in ("glass", "vitrine"):
        return _cached("ST_" + name, lambda: _glass(name))
    if name == "steam":
        return _cached("ST_steam", lambda: _steam(name))
    if name == "screen":
        return _cached("ST_screen", lambda: _screen(name))
    if name in ("print", "pack", "icol", "bake", "leaf", "gel", "imetal"):
        return _cached("ST_" + name, lambda: _goods(name, tex["pack"]))
    if name in ("solid", "wood", "woodz", "tile", "tile10", "checker", "terrazzo", "fabric", "out", "brick"):
        return _cached("ST_" + name, lambda: _solid(name))
    return BM.get(name)


def _cached(n, fn):
    return bpy.data.materials.get(BM.PRE + n) or fn()


def to_mesh(name, m, tex, slot="", kind="", smooth=.6):
    """Mesh accumulator -> Blender mesh; "kind:values" surfaces become face attributes of one shared material per kind."""
    v, loops, sizes, mi, names, attrs = m.arrays()
    me = bpy.data.meshes.new(name)
    if "tuv" in attrs:                                                     # signs: panel coordinates -> place on the sheet
        starts = np.concatenate([[0], np.cumsum(sizes)[:-1]])
        for i, n in enumerate(names):
            if n.startswith("sign@") and material(n, tex, slot, kind).name.endswith("ST_sign_sheet"):
                r = tex["rects"][n[5:]]
                fs = np.nonzero(mi == i)[0]
                idx = np.unique(np.concatenate([loops[starts[f]:starts[f] + sizes[f]] for f in fs]))
                a = attrs["tuv"]
                a[idx, 0], a[idx, 1] = r[0] + a[idx, 0] * (r[2] - r[0]), r[1] + a[idx, 1] * (r[3] - r[1])
    me.vertices.add(len(v))
    me.vertices.foreach_set("co", v.astype(np.float32).ravel())
    me.loops.add(len(loops))
    me.loops.foreach_set("vertex_index", loops.astype(np.int32))
    me.polygons.add(len(sizes))
    me.polygons.foreach_set("loop_start", np.concatenate([[0], np.cumsum(sizes)[:-1]]).astype(np.int32))
    slots, remap = [], np.zeros(len(names), np.int32)
    col, pbr = np.zeros((len(names), 3), np.float32), np.zeros((len(names), 3), np.float32)
    for i, n in enumerate(names):
        base = n.split(":")[0]
        if ":" in n:
            q = [float(x) for x in n.split(":")[1].split(",")]
            col[i], pbr[i] = q[:3], q[3:]
        ma = material(base, tex, slot, kind)
        if ma not in slots:
            slots.append(ma)
        remap[i] = slots.index(ma)
    for ma in slots:
        me.materials.append(ma)
    me.polygons.foreach_set("material_index", remap[mi])
    me.attributes.new("fcol", "FLOAT_VECTOR", "FACE").data.foreach_set("vector", col[mi].ravel())
    me.attributes.new("fpbr", "FLOAT_VECTOR", "FACE").data.foreach_set("vector", pbr[mi].ravel())
    for k, a in attrs.items():
        me.attributes.new(k, "FLOAT_VECTOR", "POINT").data.foreach_set("vector", a.astype(np.float32).ravel())
    me.update(calc_edges=True)
    me.shade_smooth()
    me.set_sharp_from_angle(angle=smooth)
    return me


def _group():
    nt = bpy.data.node_groups.get("ST_Instance")
    if nt:
        return nt
    nt = bpy.data.node_groups.new("ST_Instance", "GeometryNodeTree")
    nt.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    nt.interface.new_socket("Piece", in_out="INPUT", socket_type="NodeSocketObject")
    nt.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    N, L = nt.nodes.new, nt.links.new
    i, o, info, inst, pts, rot = (N(t) for t in ("NodeGroupInput", "NodeGroupOutput", "GeometryNodeObjectInfo", "GeometryNodeInstanceOnPoints", "GeometryNodeMeshToPoints", "FunctionNodeEulerToRotation"))
    at = {}
    for k in ("euler", "size"):
        at[k] = N("GeometryNodeInputNamedAttribute")
        at[k].data_type = "FLOAT_VECTOR"
        at[k].inputs["Name"].default_value = k
    info.inputs["As Instance"].default_value = True
    L(i.outputs[0], pts.inputs["Mesh"])
    L(pts.outputs[0], inst.inputs["Points"])
    L(i.outputs[1], info.inputs["Object"])
    L(info.outputs["Geometry"], inst.inputs["Instance"])
    L(at["euler"].outputs["Attribute"], rot.inputs[0])
    L(rot.outputs[0], inst.inputs["Rotation"])
    L(at["size"].outputs["Attribute"], inst.inputs["Scale"])
    L(inst.outputs[0], o.inputs[0])
    return nt


def build(st, collection=None, camera=None, season="autumn", lod="auto"):
    import stores_fit
    col = collection or bpy.context.scene.collection
    pack, sign, rects = stores.textures()
    tex = dict(pack=pack, sign=sign, rects=rects, over=stores.overrides())
    hold = bpy.data.collections.get("ST_goods") or bpy.data.collections.new("ST_goods")
    hold.use_fake_user = True
    out, piece = st.objects, None
    ng = _group()
    piece = next(s.identifier for s in ng.interface.items_tree if s.name == "Piece")
    lod0 = dict(org=(0, 0, 0), tint=(.4, .38, .35), trim=(.3, .3, .3), accent=(.3, .3, .3), bld=(.5, .4, 0.0), win_a=(4.0, 19.8, .5), win_b=(99.0, 99.0, 3900.0))
    for i, s in enumerate(st.stores):
        f, pre = s["f"], f"ST_{st.name}_{i:02d}_{s['kind']}"
        o = bpy.data.objects.new(pre, to_mesh(pre, f.m, tex, s["slot"], s["kind"]))
        o.location, o.rotation_euler.z = s["at"], s["yaw"]
        for k, v in dict(lod0, org=s["at"]).items():
            o[k] = [float(x) for x in v]
        col.objects.link(o)
        out[o.name] = o
        for proto, rows in f.items.items():
            src = bpy.data.objects.get("STP_" + proto)
            if not src:
                m = Mesh()
                stores_fit.GOODS[proto](m)
                src = bpy.data.objects.new("STP_" + proto, to_mesh("STP_" + proto, m, tex))
                hold.objects.link(src)
            pm = bpy.data.meshes.new(f"{pre}_{proto}")
            pm.vertices.add(len(rows))
            pm.vertices.foreach_set("co", np.array([r[0] for r in rows], np.float32).ravel())
            data = dict(euler=[r[1] for r in rows], size=[r[2] for r in rows], data=[(r[3], 0, 0) for r in rows], icol=[r[4] for r in rows])
            for k, a in data.items():
                pm.attributes.new(k, "FLOAT_VECTOR", "POINT").data.foreach_set("vector", np.array(a, np.float32).ravel())
            q = bpy.data.objects.new(pm.name, pm)
            q.location, q.rotation_euler.z = s["at"], s["yaw"]
            for k, v in lod0.items():
                q[k] = [float(x) for x in v]
            col.objects.link(q)
            md = q.modifiers.new("goods", "NODES")
            md.node_group = ng
            md[piece] = src
            out[q.name] = q
        gain = BM.env_group().nodes["gain"].outputs[0].default_value
        for j, l in enumerate(f.lamps):
            d = bpy.data.lights.new(f"{pre}_lamp{j}", "AREA")
            d.shape, d.size, d.size_y, d.color, d.energy, d.spread = "RECTANGLE", l["size"][0], l["size"][1], l["color"], l["watts"] * gain, math.radians(l["spread"])
            q = bpy.data.objects.new(d.name, d)
            q["watts"] = l["watts"]
            q.location = st.world(s, l["pos"])
            c, n = math.cos(s["yaw"]), math.sin(s["yaw"])
            x, y, z = l["dir"]
            q.rotation_euler = Vector((x * c - y * n, x * n + y * c, z)).to_track_quat("-Z", "Y").to_euler()
            q.visible_camera = q.visible_glossy = False
            col.objects.link(q)
            st.lights.append(q)
            out[q.name] = q
        for kind, p, yaw, kw in f.extra:                                   # whole objects from other libraries, such as cars in a showroom
            stores_fit.EXTRA[kind](st, s, st.world(s, p), yaw + s["yaw"], col, **kw)
    A = st.actors(season)
    if A:
        import people
        st.crowd = people.add_actors(A, col, camera=camera, lod=lod)
        st.crowd.pose(1)
    return out
