"""Hero ground floors, the screen corner at junction B and the street screens of the lap.

buildings.building() calls store() when a plot's ground floor is "hero:<kind>"; loop.Lap calls build() once and frame() for every picture.
Shops come from World/stores.py, the round corner tower from World/landmarks.py; the films are this place's own (gen_screens.py).
"""
import importlib.util, json, math, os, subprocess
import bpy
import numpy as np
from mathutils import Vector
import kit, lap as plan
from kit import B, inst

ROOT = os.path.normpath(os.path.join(kit.HERE if hasattr(kit, "HERE") else os.path.dirname(os.path.abspath(__file__)), "..", ".."))
P = plan.LAP
GAIN = 2.2                                                 # brightness of the shops' own light in this night exposure
SCREEN = 2.6                                               # radiance of a white screen picture
WANT, SCREENS = [], []                                     # shops asked for by the street builders; (centre, outward, width, height, programme)


def reset():
    WANT.clear(); SCREENS.clear()


def top(kind):
    import stores, stores_shops  # noqa: F401
    return stores.SIZE[kind][2] + 1.25


def store(kind, at, rot):
    """at: middle of the front on the pavement; rot: the street builders' angle, outward = local +X."""
    WANT.append([kind, tuple(at), rot + math.pi / 2])


# ------------------------------------------------------------------------------------------------ screens
def films(frame, s):
    """[(film, weight)] now on a screen with programme s (0..7); six films of ten seconds, the same order as the shader."""
    c = frame % plan.FRAMES / 300.; k, t = int(c), c % 1.
    i = lambda q: (q % 6 * 3 + s) % 8
    w = min(max((t * 14. - .6) / 1.2, 0.), 1.)
    return [(i(k), w), (i(k + 5), 1 - w)]


def material():
    m, k, _ = kit.new_mat("TK_Film", False)
    N, m_ = k.n, k.math
    uv = N("ShaderNodeSeparateXYZ", i0=N("ShaderNodeAttribute", {"attribute_name": "tuv"}).outputs["Vector"]).outputs
    u, v, s = uv[0], uv[1], m_("ROUND", uv[2])
    fr = k.t.nodes.new("ShaderNodeValue") if hasattr(k, "t") else m.node_tree.nodes.new("ShaderNodeValue")
    fr.name = "frame"
    c = m_("DIVIDE", fr.outputs[0], 300.); q = m_("FLOOR", c); t = m_("FRACT", c)
    bg, fg = (kit.image(os.path.join(kit.GEN, f"screens_{n}.png")) for n in ("bg", "fg"))

    def spot(n, t):
        i = m_("MODULO", m_("ADD", m_("MULTIPLY", m_("MODULO", n, 6.), 3.), s), 8.)
        z = m_("SUBTRACT", 1., m_("MULTIPLY", t, .09))
        a, b = (m_("ADD", m_("MULTIPLY", m_("SUBTRACT", x, .5), z), .5) for x in (u, v))
        up = m_("SUBTRACT", m_("MULTIPLY", m_("GREATER_THAN", i, 3.5), 2.), 1.)
        d = m_("FRACT", m_("ADD", v, m_("MULTIPLY", m_("MULTIPLY", t, -.55), up)))
        w = m_("ADD", u, m_("MULTIPLY", m_("SINE", m_("ADD", m_("MULTIPLY", t, 9.), m_("MULTIPLY", v, 4.))), .012))
        def pick(x, y, im):
            x, y = (m_("MINIMUM", m_("MAXIMUM", g, .003), .997) for g in (x, y))
            p = N("ShaderNodeCombineXYZ", X=m_("DIVIDE", m_("ADD", m_("MODULO", i, 4.), x), 4.), Y=m_("DIVIDE", m_("ADD", m_("SUBTRACT", 1., m_("FLOOR", m_("DIVIDE", i, 4.))), y), 2.)).outputs[0]
            return N("ShaderNodeTexImage", {"image": im, "extension": "EXTEND"}, Vector=p).outputs
        A, F = pick(a, b, bg), pick(w, d, fg)
        return k.mix(F[1], A[0], F[0])
    cut = m_("MULTIPLY", m_("SUBTRACT", m_("SUBTRACT", m_("MULTIPLY", t, 14.), m_("ADD", u, m_("MULTIPLY", v, .25))), 0.), 1., clamp=True)
    col = k.mix(cut, spot(m_("ADD", q, 5.), 1.), spot(q, t))
    # lamp grid of 16 mm close by, cabinets of one metre that never match exactly; "luv" holds metres along the wall
    g = N("ShaderNodeSeparateXYZ", i0=N("ShaderNodeAttribute", {"attribute_name": "luv"}).outputs["Vector"]).outputs
    far = k.ramp(N("ShaderNodeCameraData").outputs[1], 5., 14., 0., 1.)
    dot = lambda x: k.ramp(m_("ABSOLUTE", m_("SUBTRACT", m_("FRACT", m_("DIVIDE", x, .016)), .5)), .25, .45, 1.35, .35)
    grid = m_("ADD", m_("MULTIPLY", m_("MULTIPLY", dot(g[0]), dot(g[1])), m_("SUBTRACT", 1., far)), m_("MULTIPLY", far, .85))
    cab = N("ShaderNodeTexWhiteNoise", {"noise_dimensions": "3D"}, Vector=k.vm("FLOOR", N("ShaderNodeAttribute", {"attribute_name": "luv"}).outputs["Vector"])).outputs[0]
    lev = m_("MULTIPLY", m_("MULTIPLY", grid, k.ramp(cab, 0., 1., .94, 1.05)), SCREEN)
    e = N("ShaderNodeEmission", Color=col, Strength=lev)
    kit.output(m, k, N("ShaderNodeAddShader", i0=e, i1=N("ShaderNodeBsdfGlossy", Color=(.03, .03, .03), Roughness=.25)))
    m.cycles.emission_sampling = "NONE"                    # the lamps made in build() light the street with the film's mean colour
    return m


def panel(name, coll, at, out, w, h, s, blade=False):
    """Flat video wall. at = middle of its picture, out = angle of the outward normal (0 = +X), s = programme 0..7. blade: picture on both sides, on a bracket."""
    m = bpy.data.materials.get("TK_Film") or material()
    b = B(); d = .34 if blade else .22
    b.box((-d, -w / 2 - .07, -h / 2 - .07), (-.012, w / 2 + .07, h / 2 + .07), "TK_AluDark", .01)
    for y in np.arange(-w / 2 + .3, w / 2, 1.2):           # case joints and feet behind
        b.box((-d - .25, y - .04, -h / 2 + .2), (-d, y + .04, h / 2 - .2), "TK_Galv", 0) if not blade else None
    if blade:                                              # two steel arms back to the facade
        g = 1. if at[0] > 2. else -1.
        for z in (-h / 2 + .5, h / 2 - .5):
            y0, y1 = sorted((g * w / 2, g * (w / 2 + .62)))
            b.box((-d / 2 - .05, y0, z - .05), (-d / 2 + .05, y1, z + .05), "TK_Galv", .006)
            b.tube([(-d / 2, g * (w / 2 + .6), z), (-d / 2, g * (w / 2 - .1), z + .42)], .018, "TK_Galv", 6)
    o = b.obj(name + "_case", coll, at, out)
    V, F = [(0, -w / 2, -h / 2), (0, w / 2, -h / 2), (0, w / 2, h / 2), (0, -w / 2, h / 2)], [(0, 1, 2, 3)]
    asp = w / h; a, c = min(1., asp) / 2, min(1., 1 / asp) / 2
    T = [(.5 - a, .5 - c), (.5 + a, .5 - c), (.5 + a, .5 + c), (.5 - a, .5 + c)]
    if blade:
        V += [(-d - .012, -y, z) for _, y, z in V]; F += [(4, 5, 6, 7)]; T += T
    me = bpy.data.meshes.new(name); me.from_pydata(V, [], F); me.materials.append(m)
    me.attributes.new("tuv", "FLOAT_VECTOR", "POINT").data.foreach_set("vector", [q for x, y in T for q in (x, y, float(s))])
    me.attributes.new("luv", "FLOAT_VECTOR", "POINT").data.foreach_set("vector", [q for i, (x, y, z) in enumerate(V) for q in (y + 20 + 7 * s, z + 20, 0.)])
    q = inst(me, name, coll, at, out)
    n = Vector((math.cos(out), math.sin(out), 0))
    SCREENS.append((Vector(at), n, w, h, int(s)))
    if blade:
        SCREENS.append((Vector(at) - n * d, -n, w, h, int(s)))
    return o, q


# ------------------------------------------------------------------------------------------------ build
def _world_buildings():
    """World/buildings.py: this folder has a module of the same name."""
    import sys
    if "world_buildings" not in sys.modules:
        q = importlib.util.spec_from_file_location("world_buildings", os.path.join(ROOT, "World", "buildings.py"))
        m = importlib.util.module_from_spec(q); sys.modules["world_buildings"] = m; q.loader.exec_module(m)
    return sys.modules["world_buildings"]


def tower(coll, at, width=16., depth=17., floors=9):
    """Round screen corner of World/landmarks.py with this place's films; its round edge points at the junction."""
    import landmarks as LM
    WB = _world_buildings()
    LM.prepare()
    k = WB.Kit("tk", seed=11, route=[(0., at[1] - 40.), (0., at[1] + 40.)])
    k.add("screen_tower", at=at, yaw=1.5 * math.pi, form="round", width=width, depth=depth, floors=floors)
    new = k.build(coll)
    film = bpy.data.materials.get("TK_Film") or material()
    for o in new.values():
        me = o.data
        for i, m in enumerate(me.materials):
            if m and m.name.endswith("ST_screen"):
                _refilm(o, i, film)
    # digital posters behind the pavement line, on slim stands against the glass of the lobby
    x, y, z = at
    for i, (px, py, out, s) in enumerate(((x + 8.2, y - width / 2 - .32, -math.pi / 2, 4), (x + 11.4, y - width / 2 - .32, -math.pi / 2, 0), (x + 14.6, y - width / 2 - .32, -math.pi / 2, 3),
                                          (x - .32, y - .6, math.pi, 7), (x - .32, y + 3., math.pi, 5))):
        panel(f"TK_FilmPoster{i}", coll, (px, py, z + 1.55), out, 1.15, 2.05, s)
        b = B(); b.box((-.4, -.5, 0), (.06, .5, .05), "TK_AluDark", .01); b.box((-.24, -.1, .04), (-.12, .1, .5), "TK_AluDark", .006); b.obj(f"TK_FilmPost{i}", coll, (px, py, z), out)
    return list(new.values())


def _refilm(o, slot, film):
    """Turns the library's screens into ours: programme numbers 0..7, metres along the wall, and one lamp record for each side of the corner."""
    me = o.data; me.materials[slot] = film
    a = np.empty(len(me.vertices) * 3, "f"); me.attributes["tuv"].data.foreach_get("vector", a); a = a.reshape(-1, 3)
    co = np.empty(len(me.vertices) * 3, "f"); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
    luv = np.zeros_like(co); groups = {}
    for f in me.polygons:
        if f.material_index == slot:
            i = list(f.vertices); groups.setdefault(round(float(a[i[0], 2]), 3), []).append((i, f.normal.copy(), f.area))
    M = o.matrix_basis
    for n, (prog, fs) in enumerate(sorted(groups.items())):
        s = (0, 6, 5, 3)[n % 4]
        idx = sorted({j for i, _, _ in fs for j in i})
        z0, z1 = co[idx, 2].min(), co[idx, 2].max()
        us = a[idx, 0]; width = (us.max() - us.min()) or 1.
        run = sum(ar for _, _, ar in fs) / (z1 - z0)
        luv[idx, 0], luv[idx, 1] = 40 + 50 * n + (us - us.min()) / width * run, 20 + co[idx, 2]
        a[idx, 2] = s
        for side in (Vector((0, -1, 0)), Vector((1, 0, 0))):   # street front and side road in the tower's own axes
            q = [(co[i].mean(0), ar) for i, nn, ar in fs if nn.dot(side) > .7]
            ar = sum(x[1] for x in q)
            if ar > 3.:
                c = sum((Vector(x[0]) * x[1] for x in q), Vector()) / ar
                SCREENS.append((M @ c, (M.to_3x3() @ side).normalized(), ar / (z1 - z0), z1 - z0, s))
    me.attributes["tuv"].data.foreach_set("vector", a.ravel())
    me.attributes.new("luv", "FLOAT_VECTOR", "POINT").data.foreach_set("vector", luv.astype("f").ravel())


def wrap_foreign(mats, y0=-75.):
    """World position in the libraries' materials becomes a position inside one lap (y0 .. y0 + LAP), as loop.wrap_materials does for our own."""
    todo, seen = [m.node_tree for m in mats if m and m.node_tree], set()
    while todo:
        t = todo.pop()
        if t.name_full + str(t.as_pointer()) in seen:
            continue
        seen.add(t.name_full + str(t.as_pointer()))
        todo += [n.node_tree for n in t.nodes if n.type == "GROUP" and n.node_tree]
        ls = [l for l in t.links if l.from_node.type == "NEW_GEOMETRY" and l.from_socket.name == "Position"]
        if not ls or t.get("p992_lap"):
            continue
        t["p992_lap"] = 1
        N = t.nodes.new; g, s, c, w = N("ShaderNodeNewGeometry"), N("ShaderNodeSeparateXYZ"), N("ShaderNodeCombineXYZ"), N("ShaderNodeMath")
        w.operation = "WRAP"; w.inputs[1].default_value, w.inputs[2].default_value = y0 + P, y0
        to = [l.to_socket for l in ls]
        t.links.new(g.outputs["Position"], s.inputs[0]); t.links.new(s.outputs[1], w.inputs[0])
        t.links.new(s.outputs[0], c.inputs[0]); t.links.new(w.outputs[0], c.inputs[1]); t.links.new(s.outputs[2], c.inputs[2])
        for q in to:
            t.links.new(c.outputs[0], q)


class Hero:
    def __init__(self, coll, dy=0.):
        import stores
        subprocess.run(["python3", os.path.join(os.path.dirname(os.path.abspath(__file__)), "gen_screens.py")], check=True)
        self.mean = json.load(open(os.path.join(kit.GEN, "screens.json")))
        self.lamps, self.screens, self.st, self.folk = [], [], None, []
        if WANT:
            st = self.st = stores.Street("tokyo", seed=5)
            for kind, at, yaw in WANT:
                st.add(kind, at, yaw)
            st.build(coll, season="winter", lod=1)
            st.set_env(hour=21.5, wet=.35, grime=.4, gain=GAIN, pixel=1.04 / 2560)
            for o in st.lights:
                o["p992_kind"] = "hero"
                self.lamps.append((o, o.location.copy(), o.data.energy))
            self.folk, self.where = list(st.crowd.items) if st.crowd else [], {}
            for q in self.folk:
                self.where[q["o"].name] = float(st.crowd._where(q["a"], 0.)[1])
        for i, (c, n, w, h, s) in enumerate(SCREENS):
            d = bpy.data.lights.new(f"TK_ScreenLamp_{i}", "AREA"); d.shape, d.size, d.size_y, d.spread = "RECTANGLE", w * .9, h * .9, math.radians(170)
            o = bpy.data.objects.new(d.name, d); o.location = c + n * .12
            o.rotation_euler = (n + Vector((0, 0, -.12))).to_track_quat("-Z", "Y").to_euler()
            o.visible_camera = o.visible_glossy = False
            o["p992_kind"] = "screen"; coll.objects.link(o)
            d.energy = SCREEN * .8 * math.pi * w * h       # what a white picture of this size gives off
            self.lamps.append((o, o.location.copy(), d.energy)); self.screens.append((o, s))
        env = bpy.data.node_groups.get("BLD_Env")
        self.clock = env.nodes["frame"].outputs[0] if env else None
        if env:                                            # the libraries' clock follows the loop, also in the arrival clip
            self.clock.driver_remove("default_value")
        wrap_foreign({q.material for o in coll.objects if o.type == "MESH" for q in o.material_slots if q.material and not q.material.name.startswith("TK_")}
                     | {m for m in bpy.data.materials if m.name.startswith(("BLD_", "ST_")) or "ST_" in m.name})

    def frame(self, lf, bf, shift, cy):
        """After loop.Lap has set the lamps' energy: films, screen light and the people in the shops."""
        m = bpy.data.materials.get("TK_Film")
        if m:
            m.node_tree.nodes["frame"].outputs[0].default_value = lf % plan.FRAMES
        for o, s in self.screens:
            c = [sum(self.mean[i][j] * w for i, w in films(lf, s)) for j in range(3)]
            o.data.color = c
        if self.clock:
            self.clock.default_value = lf % plan.FRAMES + 1.
        if self.st and self.st.crowd:
            on = []
            for q in self.folk:
                y = self.where[q["o"].name]; d = shift(y + 4.)
                q["d"] = d; see = d >= 0 and -8. < y + d - cy < 75.
                q["o"].hide_render = q["o"].hide_viewport = not see
                on += [q] if see else []
            self.st.crowd.items = on
            self.st.crowd.pose(lf % plan.FRAMES + 1)
            for q in on:
                q["o"].location.y += q["d"]
            self.st.crowd.items = self.folk
