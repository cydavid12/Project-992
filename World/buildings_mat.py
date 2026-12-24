"""Shaders for the building kit (owner w25). Needs bpy.

Per-building values arrive as attributes of the instancer (window points) or as custom properties of a shell object, both read
with one INSTANCER attribute node: org, tint, trim, accent, win_a (on, off, seed), win_b (on, off, kelvin).
Wall textures use a tangent frame built from the face normal, so courses stay level on walls at any yaw.
"""
import math
import os

import bpy

CACHE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "cache", "polyhaven", "textures")
ENV = {"hour": 14.0, "wet": 0.0, "snow": 0.0, "grime": 0.5, "gain": 1.0, "pixel": 0.00055}
PRE = "BLD_"


class S:
    """Socket with arithmetic."""
    def __init__(self, g, s):
        self.g, self.s = g, s

    def _m(op, swap=False):
        def f(a, b=0.0):
            return a.g.m(op, b, a) if swap else a.g.m(op, a, b)
        return f
    __add__ = __radd__ = _m("ADD")
    __mul__ = __rmul__ = _m("MULTIPLY")
    __sub__, __rsub__ = _m("SUBTRACT"), _m("SUBTRACT", True)
    __truediv__, __rtruediv__ = _m("DIVIDE"), _m("DIVIDE", True)
    __gt__, __lt__ = _m("GREATER_THAN"), _m("LESS_THAN")
    __mod__ = _m("FLOORED_MODULO")

    def __neg__(a):
        return a.g.m("MULTIPLY", a, -1.0)


class G:
    def __init__(self, nt):
        self.nt = nt

    def node(self, typ, inputs=(), out=0, **props):
        n = self.nt.nodes.new(typ)
        for k, v in props.items():
            setattr(n, k, v)
        for k, v in (inputs.items() if isinstance(inputs, dict) else enumerate(inputs)):
            self.put(n.inputs[k], v)
        return n if out is None else S(self, n.outputs[out])

    def put(self, sock, v):
        if isinstance(v, S):
            self.nt.links.new(v.s, sock)
        elif v is not None:
            if sock.type == "RGBA" and len(v) == 3:
                v = (*v, 1.0)
            sock.default_value = v

    def m(self, op, a, b=None, c=None, clamp=False):
        n = self.nt.nodes.new("ShaderNodeMath")
        n.operation, n.use_clamp = op, clamp
        for i, v in enumerate((a, b, c)):
            if v is not None:
                self.put(n.inputs[i], v)
        return S(self, n.outputs[0])

    def v(self, op, a, b=None, scale=None):
        n = self.nt.nodes.new("ShaderNodeVectorMath")
        n.operation = op
        self.put(n.inputs[0], a)
        if b is not None:
            self.put(n.inputs[1], b)
        if scale is not None:
            self.put(n.inputs["Scale"], scale)
        return S(self, n.outputs["Value" if op in ("DOT_PRODUCT", "LENGTH", "DISTANCE") else "Vector"])

    def xyz(self, x=0.0, y=0.0, z=0.0):
        return self.node("ShaderNodeCombineXYZ", (x, y, z))

    def sep(self, a):
        n = self.node("ShaderNodeSeparateXYZ", (a,), None)
        return [S(self, o) for o in n.outputs]

    def mix(self, f, a, b, blend="MIX"):
        n = self.nt.nodes.new("ShaderNodeMix")
        n.data_type, n.blend_type, n.clamp_factor = "RGBA", blend, True
        self.put(n.inputs[0], f)
        self.put(n.inputs[6], a)
        self.put(n.inputs[7], b)
        return S(self, n.outputs[2])

    def lerp(self, f, a, b):
        return a + f * (b - a) if isinstance(a, S) or isinstance(b, S) else f * (b - a) + a

    def step(self, x, a, b):
        """Smooth 0..1 as x runs a..b."""
        n = self.nt.nodes.new("ShaderNodeMapRange")
        n.interpolation_type = "SMOOTHSTEP"
        for i, v in enumerate((x, a, b, 0.0, 1.0)):
            self.put(n.inputs[i], v)
        return S(self, n.outputs[0])

    def cover(self, x, a, b, p, cell=None):
        """Share of a pixel of width p, centred on x, that falls inside a..b: exact box filter, so thin lines fade instead of shimmering.
        With `cell` (repeat length) it settles on the average once the pixel is as wide as the pattern."""
        if cell is not None:
            f = self.step(p, cell * .35, cell * .9)
            p = self.m("MINIMUM", p, cell * .9)
        c = self.m("MAXIMUM", (self.m("MINIMUM", x + p * .5, b) - self.m("MAXIMUM", x - p * .5, a)) / p, 0.0, clamp=True)
        return c if cell is None else self.lerp(f, c, (b - a) / cell)

    def pick(self, i, vals):
        """vals[i] for an integer-valued socket i."""
        out = vals[0]
        for k, v in enumerate(vals[1:], 1):
            out = self.lerp(i > k - .5, out, v) if v != vals[k - 1] else out
        return out

    def tex(self, kind, uv):
        import buildings_tex
        n = self.node("ShaderNodeTexImage", (uv,), None)
        n.image = buildings_tex.to_image(kind)
        return S(self, n.outputs[0])

    def noise(self, vec, scale=1.0, detail=3.0, rough=0.55, out=0):
        return self.node("ShaderNodeTexNoise", {"Vector": vec, "Scale": scale, "Detail": detail, "Roughness": rough}, out)

    def rnd(self, x, y=0.0, z=0.0, out="Value"):
        n = self.node("ShaderNodeTexWhiteNoise", {"Vector": self.xyz(x, y, z)}, None, noise_dimensions="3D")
        return S(self, n.outputs[out])

    def attr(self, name, kind="INSTANCER", out="Vector"):
        return self.node("ShaderNodeAttribute", (), out, attribute_name=name, attribute_type=kind)

    def img(self, name, uv, data=False):
        path = os.path.join(CACHE, name + ".jpg")
        if not os.path.exists(path):
            raise FileNotFoundError(path + ": run Tools/fetch_polyhaven.py")
        im = bpy.data.images.load(path, check_existing=True)
        if max(im.size) > 1024:                            # ample at 6 m or more, a quarter of the memory
            im.scale(1024, 1024)
            im.pack()
        if data:
            im.colorspace_settings.name = "Non-Color"
        n = self.node("ShaderNodeTexImage", (uv,), None)
        n.image = im
        return S(self, n.outputs[0])


# ---------------------------------------------------------------- shared groups
def env_group():
    nt = bpy.data.node_groups.get(PRE + "Env")
    if nt:
        return nt
    nt = bpy.data.node_groups.new(PRE + "Env", "ShaderNodeTree")
    o = nt.nodes.new("NodeGroupOutput")
    for k, d in ENV.items():
        nt.interface.new_socket(k, in_out="OUTPUT", socket_type="NodeSocketFloat")
        n = nt.nodes.new("ShaderNodeValue")
        n.name, n.outputs[0].default_value = k, (d - 12.0) % 24.0 if k == "hour" else d
        nt.links.new(n.outputs[0], o.inputs[k])
    nt.interface.new_socket("frame", in_out="OUTPUT", socket_type="NodeSocketFloat")
    n = nt.nodes.new("ShaderNodeValue")
    n.name = "frame"
    n.outputs[0].driver_add("default_value").driver.expression = "frame"
    nt.links.new(n.outputs[0], o.inputs["frame"])
    return nt


def set_env(frame=None, **kw):
    """hour 0..24, wet 0..1, snow 0..1, grime 0..1, gain (brightness of all window and sign light),
    pixel (angle one picture pixel covers, radians: sensor width / lens / picture width; .00055 suits 2560 px at 25 mm). With frame, also keyframes."""
    nt = env_group()
    for k, v in kw.items():
        if k not in ENV:
            raise TypeError(f"unknown environment value {k}")
        s = nt.nodes[k].outputs[0]
        s.default_value = (v - 12.0) % 24.0 if k == "hour" else v
        if frame is not None:
            s.keyframe_insert("default_value", frame=frame)


def _env(g):
    n = g.node("ShaderNodeGroup", (), None, node_tree=env_group())
    return {k: S(g, n.outputs[k]) for k in (*ENV, "frame")}


def _group(name, ins, outs, fn):
    nt = bpy.data.node_groups.get(PRE + name)
    if nt:
        return nt
    nt = bpy.data.node_groups.new(PRE + name, "ShaderNodeTree")
    for k in ins:
        nt.interface.new_socket(k, in_out="INPUT", socket_type="NodeSocketFloat")
    for k, t in outs.items():
        nt.interface.new_socket(k, in_out="OUTPUT", socket_type=t)
    g = G(nt)
    i, o = nt.nodes.new("NodeGroupInput"), nt.nodes.new("NodeGroupOutput")
    res = fn(g, *[S(g, i.outputs[k]) for k in ins])
    for k, r in zip(outs, res):
        g.put(o.inputs[k], r)
    return nt


def _use(g, nt, vals):
    n = g.node("ShaderNodeGroup", vals, None, node_tree=nt)
    return [S(g, o) for o in n.outputs]


def _frame_nodes(g):
    """u, v in metres on the wall relative to the building, plus tangent and normal."""
    geo = g.node("ShaderNodeNewGeometry", (), None)
    n = S(g, geo.outputs["True Normal"])
    p = g.v("SUBTRACT", S(g, geo.outputs["Position"]), g.attr("org"))
    t = g.v("NORMALIZE", g.v("CROSS_PRODUCT", (0, 0, 1), n))
    b = g.v("CROSS_PRODUCT", n, t)
    x, y, z = g.sep(p)
    nz = g.sep(n)[2]
    flat = g.m("ABSOLUTE", nz) > 0.99
    u = g.lerp(flat, g.v("DOT_PRODUCT", p, t), x)
    v = g.lerp(flat, g.v("DOT_PRODUCT", p, b), y)
    return u, v, p, nz, z


def frame(g):
    V, F = "NodeSocketVector", "NodeSocketFloat"
    return _use(g, _group("Frame", (), {"u": F, "v": F, "p": V, "nz": F, "h": F}, _frame_nodes), ())


def _room_nodes(g, px, pz, W, H, D, seed, kind):
    """Ray-box room behind the glass. kind 0 home, 1 office, 2 shop, 3 lobby. -> albedo, light (relative), sheer front layer mask"""
    geo = g.node("ShaderNodeNewGeometry", (), None)
    n = S(g, geo.outputs["True Normal"])
    d = g.v("SCALE", S(g, geo.outputs["Incoming"]), scale=-1.0)
    t = g.v("NORMALIZE", g.v("CROSS_PRODUCT", (0, 0, 1), n))
    dx, dy = g.v("DOT_PRODUCT", d, t), g.m("MAXIMUM", -g.v("DOT_PRODUCT", d, n), 0.03)
    dz = g.sep(d)[2]
    dx = dx + 1e-4
    dz = dz + 1e-4
    tx, tz, ty = ((dx > 0) * W - px) / dx, ((dz > 0) * H - pz) / dz, D / dy
    tt = g.m("MINIMUM", ty, g.m("MINIMUM", tx, tz))
    back, vert = ty < tt + 1e-4, tz < tt + 1e-4
    hx, hy, hz = px + dx * tt, dy * tt, pz + dz * tt
    ceil = vert * (dz > 0)
    floor = vert * (dz < 0)
    office, shop, lobby = g.m("COMPARE", kind, 1.0, .1), g.m("COMPARE", kind, 2.0, .1), kind > 2.5
    home = kind < .5
    r1, r2, r3 = g.sep(g.rnd(seed, 1.7, out="Color"))
    q1, q2, q3 = g.sep(g.rnd(seed, 9.1, out="Color"))
    # surfaces
    paint = g.mix(r1, (.62, .55, .44), (.42, .47, .46))
    paint = g.mix((r2 > .72) * home, paint, (.45, .20, .13))
    paint = g.mix(office, paint, (.60, .60, .58))
    along = g.lerp(back, hy, hx)
    pic = (g.m("ABSOLUTE", along - W * g.lerp(q1, .25, .75)) < .42) * (g.m("ABSOLUTE", hz - 1.65) < .3)
    col = g.mix(pic * (1 - shop), paint, (.10, .11, .13))
    door = (g.m("ABSOLUTE", along - W * g.lerp(q2, .1, .9)) < .45) * (hz < 2.05) * back
    col = g.mix(door * (1 - shop), col, (.16, .10, .06))
    # shop walls carry painted shelves; the trade comes from the hashed seed (first digit of seed * 8)
    deep = g.node("ShaderNodeCombineColor", (r3, g.lerp(r2, .15, .6), g.lerp(q2, .10, .42)), mode="HSV")
    col = g.mix(shop, col, g.mix(.35, deep, (.24, .19, .14)))
    tile = g.m("FLOOR", (seed * 8.0) % 8.0)
    su, sv = ((along / 2.4 + r1 * 3) % 1.0) * .994 + .003, g.m("MINIMUM", hz / 2.4, .997)
    rack = g.tex("shelf", g.xyz((tile % 4.0 + su) / 4.0, (1.0 - g.m("FLOOR", tile / 4.0) + sv) / 2.0, 0))
    col = g.mix(shop * (hz < 2.4) * (1 - ceil) * (1 - floor), col, rack)
    # lobbies: big stone slabs, a timber or bronze feature panel, dark lift doors
    slab = g.m("MAXIMUM", ((along / 1.5) % 1.0) < .008, ((hz / 1.1) % 1.0) < .01)
    stone = g.v("SCALE", g.mix(r2, (.46, .42, .35), (.30, .29, .28)), scale=.75 + .5 * g.noise(g.xyz(along * .7, hz * 2.2, seed * 30), 1.4, 5.0, .65))
    stone = g.mix(slab, stone, (.05, .045, .04))
    feat = g.m("ABSOLUTE", along - W * g.lerp(q1, .3, .7)) < W * .16
    stone = g.mix(feat * back, stone, g.v("SCALE", g.mix(r1, (.115, .072, .046), (.17, .145, .11)), scale=.7 + .5 * (((along / .12) % 1.0) > .12)))
    lift = (((along / 2.2) % 1.0) > .52) * (hz < 2.4) * back * (along > W * .72)
    col = g.mix(lobby, col, g.mix(lift, stone, (.10, .095, .09)))
    col = g.mix(floor, col, g.mix(r3, (.20, .11, .06), (.17, .16, .15)))
    col = g.mix(ceil, col, (.68, .66, .62))
    # light: pools round a hashed lamp, so no two rooms fall off the same way
    lx, ly, lz = W * g.lerp(q1, .2, .8), D * g.lerp(q3, .25, .7), H * g.lerp((r3 > .5) * home, .92, .5)
    dist = g.v("LENGTH", g.xyz(hx - lx, hy - ly, hz - lz))
    light = 1.9 / (.55 + dist * dist) + .16
    light = g.lerp(home, .75 + .25 / (.4 + dist * .5), light)
    dots = ceil * g.m("MAXIMUM", shop, lobby) * (((((hx / 1.3) % 1.0) - .5) * (((hx / 1.3) % 1.0) - .5) + (((hy / 1.3) % 1.0) - .5) * (((hy / 1.3) % 1.0) - .5)) < .006)
    wash = lobby * back * g.m("POWER", g.m("MINIMUM", hz / H, 1.0), 1.5)       # cove light runs down the back wall
    panel = ceil * office * (((hx + .3) % 1.8) < .55) * (((hy + .2) % 2.2) < 1.2)
    light = light + panel * 2.6 + dots * 9.0 + wash * 1.6
    # furniture, people-height clutter and shop display stand on a plane in front of the back wall
    fy = g.lerp(shop, g.lerp(lobby, D * .42, D * .7), D * .35)
    t2 = fy / dy
    fx, fz = px + dx * t2, pz + dz * t2
    cw = g.lerp(shop, g.lerp(lobby, .85, 3.4), .62)
    cid = g.m("FLOOR", fx / cw)
    c1, c2, c3 = g.sep(g.rnd(cid, seed, 4.0, out="Color"))
    inside = (g.m("ABSOLUTE", (fx / cw) % 1.0 - .5) < g.lerp(c2, .22, .46)) * (t2 < tt)
    solid = inside * (fz < g.lerp(c1, .35, g.lerp(shop, 1.15, 1.45))) * (c3 > g.lerp(office, .35, .55))
    fcol = g.mix(shop, g.mix(c2, (.10, .065, .04), (.16, .17, .19)), g.mix(c1, (.13, .085, .05), (.30, .27, .22)))
    col = g.mix(solid, col, fcol)
    light = g.lerp(solid, light, g.lerp(shop, .42, 1.1))
    # curtains, roller blinds and slats right behind the glass; about a quarter of windows stay bare
    off = g.m("ABSOLUTE", px - W * .5)
    folds = g.m("SINE", px * 52.0 + g.m("SINE", px * 19.0 + seed * 40)) * .5 + .5
    cur = (r1 < .5) * (off > g.lerp(q2, .02, .62)) * home
    roll = (r1 > .5) * (r1 < .8) * (pz > g.lerp(q3, .95, 2.5)) * home
    roll = roll + office * (r2 > .72) * (pz > g.lerp(q3, 1.6, H))
    slat = (r1 > .8) * (r1 < .92) * home * (((pz / .05) % 1.0) < .62) * (pz > g.lerp(q3, .8, 1.7))
    front = g.m("MINIMUM", cur + roll + slat, 1.0)
    cloth = g.mix(r3, (.72, .66, .55), (.52, .46, .40))
    cloth = g.mix(office, cloth, (.40, .40, .39))
    cloth = g.mix(cur * folds, cloth, g.v("SCALE", cloth, scale=.55))
    col = g.mix(front, col, cloth)
    light = g.lerp(front, light, .30 + .30 * r2)
    return col, light, front


def room(g, *a):
    nt = _group("Room", ("px", "pz", "W", "H", "D", "seed", "kind"),
                {"color": "NodeSocketColor", "light": "NodeSocketFloat", "front": "NodeSocketFloat"}, _room_nodes)
    return _use(g, nt, a)


# ---------------------------------------------------------------- materials
def _mat(name):
    m = bpy.data.materials.new(PRE + name)
    m.use_nodes = True
    m.node_tree.nodes.clear()
    return m, G(m.node_tree)


def _finish(m, g, base, rough, metal=0.0, normal=None, emit=None, strength=0.0, ior=1.5, spec=.5, alpha=None):
    ins = {"Base Color": base, "Roughness": rough, "Metallic": metal, "IOR": ior, "Specular IOR Level": spec}
    if normal is not None:
        ins["Normal"] = normal
    if emit is not None:
        ins["Emission Color"], ins["Emission Strength"] = emit, strength
    if alpha is not None:
        ins["Alpha"] = alpha
    b = g.node("ShaderNodeBsdfPrincipled", ins)
    g.node("ShaderNodeOutputMaterial", (b,), None)
    return m


def wear(g):
    """Per-building age, 0 new .. 1.5 neglected; Kit parameter `wear`."""
    return g.sep(g.attr("bld"))[1]


def weather(g, col, rough, fr, amount=1.0, porous=True):
    """Rain streaks, splash zone, broad soiling, wetness and snow for any outside surface."""
    u, v, p, nz, h = fr
    e = _env(g)
    amount = amount * (.3 + 1.4 * wear(g))
    streak = g.noise(g.xyz(u * 3.2, v * .16, 0), 1.0, 4.0, .62)
    broad = g.noise(p, .23, 3.0)
    soil = g.step(streak, .46, .74) * .55 + g.step(broad, .42, .7) * .45
    splash = g.step(h, 1.1, 0.0) * .5
    f = (soil + splash) * e["grime"] * amount
    col = g.mix(g.m("MINIMUM", f * .75, .85), col, g.mix(.75, col, (.035, .03, .025)))
    wet = e["wet"] * g.lerp(g.step(broad, .3, .6), .55, 1.0)
    if porous:
        col = g.mix(wet * .55, col, g.mix(1.0, col, (.42, .42, .44), "MULTIPLY"))
    rough = g.lerp(wet, rough, .22 if porous else .08)
    lie = g.step(nz + (g.noise(p, 5.0, 2.0) - .5) * .35, .52, .68) * g.step(e["snow"], .0, .5)
    return g.mix(lie, col, (.80, .83, .87)), g.lerp(lie, rough, .6)


def _bump(g, height, normal=None, strength=1.0):
    return g.node("ShaderNodeBump", {"Height": height, "Distance": 1.0, "Strength": strength, **({"Normal": normal} if normal else {})})


def _vary(g, col, x, lo=.75, hi=1.2):
    return g.v("SCALE", col, scale=g.lerp(x, lo, hi))


def _masonry(g, fr, w, h, joint, tint, mortar, spread=.32, depth=.004):
    u, v, p, _, _ = fr
    wob = g.noise(g.xyz(u, v, 0), 9.0, 2.0) - .5
    n = g.node("ShaderNodeTexBrick", {"Vector": g.xyz(u + wob * .006, v + wob * .005, 0), "Color1": (0, 0, 0), "Color2": (1, 1, 1), "Mortar": (.5, .5, .5),
                                      "Scale": 1.0, "Mortar Size": joint, "Mortar Smooth": .25, "Bias": 0.0, "Brick Width": w, "Row Height": h}, None)
    rnd = g.sep(S(g, n.outputs["Color"]))[0]
    gap = S(g, n.outputs["Fac"])
    fine = g.noise(p, 38.0, 4.0, .7)
    c = _vary(g, _vary(g, tint, rnd, 1 - spread, 1 + spread), fine, .72, 1.28)
    burnt = (rnd > .86) * .55 * (spread > .25)
    c = g.mix(burnt, c, g.v("SCALE", c, scale=.4))
    c = g.mix(gap, c, _vary(g, mortar, fine, .8, 1.2))
    return c, _bump(g, fine * .0022 - gap * depth + rnd * .0012)


def _boards(g, fr, tint, pitch, across="u", gap=.05, age=.4):
    u, v, p, _, _ = fr
    a, b = (u, v) if across == "u" else (v, u)
    i = g.m("FLOOR", a / pitch)
    f = (a / pitch) % 1.0
    r = g.rnd(i, 3.0)
    grain = g.noise(g.xyz(a * 34, b * 1.3 + r * 50, i), 1.0, 5.0, .65)
    edge = g.m("MAXIMUM", f > 1 - gap, 0.0)
    c = _vary(g, _vary(g, tint, r, .78, 1.2), grain, .55, 1.4)
    c = g.mix(g.step(grain, .55, .8) * age, c, (.20, .185, .165))
    c = g.mix(edge, c, (.012, .010, .008))
    return c, _bump(g, grain * .0016 - edge * .009 + f * .004)


def _plaster(g, fr, tint):
    """Limewashed render: sun fading, repairs in a slightly different mix, cracks, lost coats, damp and salt near the ground, runs from the top."""
    u, v, p, nz, h = fr
    age = wear(g) * g.lerp(_env(g)["grime"], .5, 1.5)
    seed = g.sep(g.attr("bld"))[0]
    q = g.v("ADD", p, g.xyz(seed * 91, seed * 57, seed * 33))
    cloud, fine, mid = g.noise(q, .55, 6.0, .66), g.noise(q, 46.0, 4.0, .7), g.noise(q, 3.2, 5.0, .7)
    c = _vary(g, _vary(g, tint, cloud, .80, 1.16), fine, .92, 1.08)
    grey = g.node("ShaderNodeRGBToBW", (c,))
    fade = g.step(g.noise(q, .30, 4.0, .6), .34, .66) * g.m("MINIMUM", age, 1.0)                    # chalky, sun-bleached
    c = g.mix(fade * .55, c, g.mix(.55, g.v("SCALE", c, scale=1.18), g.xyz(grey * 1.25, grey * 1.2, grey * 1.1)))
    vor = g.node("ShaderNodeTexVoronoi", {"Vector": g.v("ADD", g.xyz(u * .55 + seed * 40, v * .75, 0), g.xyz(mid * .10, cloud * .16, 0)), "Scale": 1.0, "Randomness": .8}, None, distance="CHEBYCHEV", voronoi_dimensions="2D")
    r1, r2, r3 = g.sep(S(g, vor.outputs["Color"]))
    d = S(g, vor.outputs["Distance"])
    edge = g.lerp(r2, .16, .40) + (mid - .5) * .16
    patch = (r1 < age * .12) * g.step(edge - d, 0.0, .012)
    rim = patch * (d > edge - .03)
    c = g.mix(patch, c, _vary(g, g.mix(.22, c, (.42, .39, .34)), r3, .82, 1.14))
    c = g.mix(rim * .28, c, (.16, .14, .12))
    crk = g.node("ShaderNodeTexVoronoi", {"Vector": g.v("ADD", g.xyz(u, v * .7, seed * 20), g.v("SCALE", g.noise(q, 2.2, 5.0, .7, out=1), scale=.5)), "Scale": .42}, 0, feature="DISTANCE_TO_EDGE", voronoi_dimensions="2D")
    crack = (crk < .0022) * g.step(cloud, .54, .62) * g.m("MINIMUM", age, 1.0)
    c = g.mix(crack * .6, c, (.05, .042, .035))
    low = g.step(h + (mid - .5) * 1.6, 1.7, .1)                                                      # rising damp
    lost = g.step(g.noise(q, 1.1, 8.0, .72) + low * .10 + age * .035, .665, .675)
    c = g.mix(lost, c, g.mix(fine, (.20, .165, .125), (.37, .32, .25)))
    salt = g.step(h + (cloud - .5) * 2.2, .5, .95) * g.step(h + (cloud - .5) * 2.2, 1.75, 1.05) * g.step(mid, .44, .62)
    c = g.mix(low * age * .55, c, g.mix(.7, c, (.10, .085, .06)))
    c = g.mix(g.m("MINIMUM", salt * age * .7, .8), c, (.62, .60, .55))
    run = g.step(g.noise(g.xyz(u * 6.5, v * .09, seed * 9), 1.0, 5.0, .7), .52, .72) * g.step(g.noise(g.xyz(u * .8, v * .05, seed * 5), 1.0, 3.0), .42, .62)
    c = g.mix(g.m("MINIMUM", run * age * .5, .7), c, g.mix(.72, c, (.075, .07, .055)))
    return c, _bump(g, fine * .0022 + cloud * .012 - lost * .005 + patch * .003 - crack * .004), .88


def _wall(name):
    m, g = _mat(name)
    fr = frame(g)
    u, v, p, nz, h = fr
    tint, trim, accent = g.attr("tint"), g.attr("trim"), g.attr("accent")
    rough, nrm, porous, dirt, metal, spec = .82, None, True, 1.0, 0.0, .35
    if name.startswith("brick"):
        c, nrm = _masonry(g, fr, .215, .075, .0055, tint, (.27, .245, .21) if name != "brick_brown" else (.13, .11, .095))
        if name == "brick_painted":
            c = g.mix(g.step(g.noise(p, 3.1, 5.0, .65), .36, .44), c, _vary(g, tint, g.noise(p, 2.0), .9, 1.1))
    elif name in ("granite_dark", "limestone", "trim_stone", "precast_white", "concrete", "brownstone"):
        base = trim if name == "trim_stone" else tint
        speck = g.noise(p, 70.0 if name == "granite_dark" else 24.0, 4.0, .72)
        cloud = g.noise(p, 1.1, 4.0)
        if name in ("granite_dark", "limestone"):
            c, nrm = _masonry(g, fr, 1.05, .46, .006, base, (.09, .085, .08), .13, .006)
        else:
            c, nrm = _vary(g, base, cloud, .84, 1.14), _bump(g, speck * .0016 + cloud * .004)
        c = _vary(g, c, speck, .6 if name == "granite_dark" else .84, 1.35 if name == "granite_dark" else 1.15)
        if name == "concrete":
            line = g.m("MAXIMUM", (v % 1.2) < .012, (u % 2.4) < .012)
            c = g.mix(line * .5, c, (.05, .05, .05))
        rough = .72 if name != "granite_dark" else .5
    elif name in ("sandstone", "rubble_stone"):
        s, sz = ("white_sandstone_bricks", 2.4) if name == "sandstone" else ("mossy_stone_wall", 2.6)
        uv = g.xyz(u / sz, v / sz, 0)
        c = g.img(s + "_d", uv)
        lum = g.node("ShaderNodeRGBToBW", (c,))
        c = g.mix(.62 if name == "sandstone" else .8, c, g.v("SCALE", (.42, .38, .31) if name == "rubble_stone" else tint, scale=lum * (2.3 if name == "sandstone" else 3.4)))   # local stone hue, scanned relief
        nrm = g.node("ShaderNodeNormalMap", {"Color": g.img(s + "_n", uv, True)}, space="OBJECT") if False else _bump(g, lum * .03)
        rough = .88
    elif name in ("stucco", "wall_tint", "stucco_white"):
        tint = (.60, .57, .50) if name == "stucco_white" else tint
        c, nrm, rough = _plaster(g, fr, tint)
    elif name.startswith("timber"):
        base = {"timber_red": tint, "timber_dark": (.105, .052, .024), "timber_log": tint, "timber_stave": (.12, .085, .055)}[name]
        c, nrm = _boards(g, fr, base, {"timber_log": .24}.get(name, .15), "v" if name == "timber_log" else "u", age=.45 if name != "timber_red" else .15)
        rough = .74
    elif name in ("corrugated", "roof_metal"):
        w = g.m("SINE", u * 2 * math.pi / .076)
        sheet = g.rnd(g.m("FLOOR", u / .9), g.m("FLOOR", v / 2.6))
        rust = g.step(g.noise(p, 2.2, 6.0, .7), .60, .74)
        base = tint if name == "corrugated" else accent
        c = g.mix(rust * _env(g)["grime"] * .8, _vary(g, base, sheet, .9, 1.08), (.14, .055, .022))
        nrm, rough, porous, spec = _bump(g, w * .008), .46, False, .5
    elif name in ("roof_tile", "slate"):
        if name == "roof_tile":                            # barrel tiles, about 0.2 m wide, 0.36 m exposed
            wave = g.m("SINE", u * 2 * math.pi / .2)
            f = (v / .36) % 1.0
            r = g.rnd(g.m("FLOOR", u / .2), g.m("FLOOR", v / .36))
            c = _vary(g, g.mix(r, (.40, .165, .075), (.30, .15, .09)), wave * .5 + .5, .45, 1.15)
            c = g.mix(g.step(g.noise(p, 1.8, 5.0), .5, .7) * .5, c, (.16, .145, .10))
            c = g.mix(f < .07, c, (.05, .025, .015))
            nrm = _bump(g, wave * .035 - f * .02)
        else:
            c, nrm = _masonry(g, fr, .3, .22, .005, (.075, .08, .088), (.012, .012, .013), .3, .008)
            rough = .55
    elif name == "tile_dark":
        c, nrm = _masonry(g, fr, .3, .3, .004, (.06, .058, .055), (.10, .10, .095), .25, .002)
        rough, porous = .35, False
    elif name in ("gravel", "roof_felt"):
        fine = g.noise(p, 45.0 if name == "gravel" else 12.0, 3.0, .8)
        c = _vary(g, (.20, .19, .175) if name == "gravel" else (.055, .055, .056), fine, .45, 1.5)
        nrm = _bump(g, fine * .012)
    elif name in ("metal_dark", "metal_galv", "metal_painted", "metal_bronze", "metal_alu"):
        base, rough, metal = {"metal_dark": ((.022, .021, .021), .5, 0.0), "metal_galv": ((.42, .43, .44), .42, .85), "metal_painted": ((.38, .37, .34), .5, 0.0),
                              "metal_bronze": ((.16, .10, .055), .38, .85), "metal_alu": ((.55, .56, .58), .3, .9)}[name]
        n1 = g.noise(p, 7.0, 5.0, .7)
        c = _vary(g, base, n1, .75, 1.25)
        c = g.mix(g.step(n1, .60, .72) * _env(g)["grime"] * (.55 if name in ("metal_dark", "metal_painted") else .15), c, (.10, .042, .018))
        porous, spec, dirt = False, .5, .5
        rough = g.lerp(n1, rough - .1, rough + .14)
    elif name in ("accent_canvas", "canvas_white"):
        weave = g.noise(p, 9.0, 3.0)
        c = _vary(g, accent if name == "accent_canvas" else (.62, .59, .52), weave, .85, 1.1)
        nrm = _bump(g, weave * .012)
    elif name == "paint_hazard":
        c, rough, porous = g.mix(((v * 3.5) % 1.0) > .5, (.50, .33, .02), (.02, .02, .02)), .5, False
    elif name == "majolica":                              # glazed scale tiles in two greens and ochre
        r = g.rnd(g.m("FLOOR", u / .12), g.m("FLOOR", v / .12))
        c = _vary(g, g.mix(((h / .9) % 1.0) > .7, accent, (.42, .30, .06)), r, .7, 1.3)
        rough, porous, spec = .22, False, .6
    elif name == "flower":
        c, dirt = g.mix(g.rnd(g.m("FLOOR", g.sep(p)[0] * 2), 1.0), (.42, .012, .012), (.50, .06, .16)), 0.0
    elif name == "accent_roof":                           # weathered copper sheet with standing seams
        sheet = g.rnd(g.m("FLOOR", u / .6), g.m("FLOOR", v / 1.8))
        n1 = g.noise(p, 1.6, 6.0, .7)
        c = _vary(g, g.mix(g.step(n1, .40, .62), (.055, .042, .030), (.10, .20, .165)), sheet, .8, 1.15)
        nrm, rough, porous = _bump(g, (((u / .6) % 1.0) > .95) * .02), .6, False
    elif name == "terracotta":
        c = _vary(g, (.33, .13, .065), g.noise(p, 8.0), .7, 1.25)
    elif name in ("goods", "goods_cloth"):
        c = _vary(g, g.attr("tuv", "GEOMETRY"), g.noise(p, 9.0, 4.0), .8, 1.15)
        rough, dirt, spec = (.9, .3, .1) if name == "goods_cloth" else (.5, .6, .4)
    elif name == "print_out":
        a, b, t = g.sep(g.attr("tuv", "GEOMETRY"))
        c, rough = g.tex("poster", g.xyz((t % 4.0 + a) / 4.0, (3.0 - g.m("FLOOR", t / 4.0) + b) / 4.0, 0)), .5
    elif name == "cut_timber":
        c = _vary(g, g.mix(g.noise(p, 8.0, 2.0), (.40, .25, .12), (.16, .095, .055)), g.noise(p, 60.0, 3.0), .6, 1.3)
    elif name == "shop_paint":                            # one colour per shop, never per building
        q = g.sep(g.attr("win_a"))[2]
        c = g.node("ShaderNodeCombineColor", (g.rnd(q, 1.0), g.lerp(g.rnd(q, 2.0), .25, .85), g.lerp(g.m("POWER", g.rnd(q, 3.0), 2.0), .02, .30)), mode="HSV")
        c = g.mix(.25, c, (.10, .075, .05))
        n1 = g.noise(p, 5.0, 6.0, .72)
        c = g.mix(g.step(n1, .61, .66) * wear(g) * _env(g)["grime"] * .9, _vary(g, c, n1, .8, 1.15), (.24, .20, .15))
        rough, porous, spec, dirt = g.lerp(n1, .25, .5), False, .5, .9
    elif name == "snow":
        c, rough, dirt, nrm = (.84, .86, .89), .55, 0.0, _bump(g, g.noise(p, 3.0, 5.0) * .05)
    elif name == "plant":
        c, dirt = g.mix(g.noise(p, 16.0, 3.0), (.02, .045, .010), (.075, .12, .028)), 0.0
    else:                                                  # painted joinery: trim_paint accent_paint frame_white frame_dark
        base = {"trim_paint": trim, "accent_paint": accent, "frame_white": (.52, .51, .47), "frame_dark": (.028, .027, .026)}[name]
        n1 = g.noise(p, 6.0, 5.0, .7)
        c = _vary(g, base, n1, .88, 1.08)
        c = g.mix(g.step(n1, .63, .70) * _env(g)["grime"] * .6, c, (.20, .15, .10))
        nrm, rough, porous, spec, dirt = _bump(g, n1 * .002), .42, False, .5, .6
    c, rough = weather(g, c, rough, fr, dirt, porous)
    return _finish(m, g, c, rough, metal, nrm, spec=spec)


def _lit(g, t, a, b):
    on1, off1, seed = g.sep(a)
    on2, off2, kelvin = g.sep(b)
    return g.m("MINIMUM", (t > on1) * (t < off1) + (t > on2) * (t < off2), 1.0), seed, kelvin


def _pane(name):
    m, g = _mat(name)
    e = _env(g)
    lit, seed, kelvin = _lit(g, e["hour"], g.attr("win_a"), g.attr("win_b"))
    px, pz, cell = g.sep(g.attr("room_p", "GEOMETRY"))
    W, H, D = g.sep(g.attr("room_b", "GEOMETRY"))
    kind = 2.0 if name in ("pane_shop", "pane_back") else 3.0 if name == "pane_lobby" else (kelvin > 3450) * 1.0
    col, light, front = room(g, px, pz, W, H, D, (cell + seed * .98) / 8.0 if name in ("pane_shop", "pane_back") else seed, kind)
    geo = g.node("ShaderNodeNewGeometry", (), None)
    pos = S(g, geo.outputs["Position"])
    warp = g.noise(pos, 1.7, 2.0)
    tilt = g.v("SUBTRACT", g.rnd(seed, cell, 5.0, out="Color"), (.5, .5, .5))
    nrm = g.v("NORMALIZE", g.v("ADD", _bump(g, warp * .004), g.v("SCALE", tilt, scale=.012)))
    dust = g.step(g.noise(g.xyz(px * 3, pz * .6, seed * 9), 1.0, 5.0, .7), .42, .8) * e["grime"]
    base = g.mix(dust * .10, g.v("SCALE", col, scale=.22 + front * .33), (.30, .28, .25))
    glow = g.mix(1.0, col, g.node("ShaderNodeBlackbody", (kelvin,)), "MULTIPLY")
    if name != "pane":
        lit = _open_light(g)[0] * (.42 if name == "pane_lobby" else .8)
    power = lit * light * e["gain"] * (1.0 if name != "pane" else g.lerp(g.m("POWER", g.rnd(seed, 2.0), 2.6), .22, 2.4)) * (1 - dust * .3)
    if name == "pane":                                     # reflections and bounces see an average room
        m = _finish(m, g, base, g.lerp(dust, .015, .10), 0.0, nrm, glow, power, ior=1.78)
        out = next(n for n in m.node_tree.nodes if n.type == "OUTPUT_MATERIAL")
        full = S(g, out.inputs[0].links[0].from_socket)
        lean = g.node("ShaderNodeBsdfPrincipled", {"Base Color": (.10, .09, .08, 1), "Roughness": .03, "IOR": 1.78, "Emission Color": g.node("ShaderNodeBlackbody", (kelvin,)),
                                                   "Emission Strength": lit * .30 * e["gain"] * g.lerp(g.m("POWER", g.rnd(seed, 2.0), 2.6), .22, 2.4)})
        g.nt.links.new(g.node("ShaderNodeMixShader", (g.node("ShaderNodeLightPath", (), 0), lean, full)).s, out.inputs[0])
        return m
    if name == "pane_back":                                # an opening, not glass: the sheet stands a metre in front of it
        return _finish(m, g, base, .9, 0.0, None, glow, power, ior=1.0, spec=0.0)
    return _finish(m, g, base, g.lerp(dust, .015, .10), 0.0, nrm, glow, power, ior=1.78)


def _far(name):
    """Whole-facade shader. far_uv = (u, v, seed), far_a = (cell width, cell height, kind), far_b = (on, off, chance).
    kind 0 curtain wall, 1 punched windows in a wall, 2 ribbon windows with slab edges, 3 lit crown screen.
    Every line is box-filtered by the size of a pixel on the facade, so distant towers stay calm in motion."""
    m, g = _mat(name)
    e = _env(g)
    u, v, seed = g.sep(g.attr("far_uv", "GEOMETRY"))
    cw, ch, kind = g.sep(g.attr("far_a", "GEOMETRY"))
    on, off, chance = g.sep(g.attr("far_b", "GEOMETRY"))
    tint, trim, accent = g.attr("tint"), g.attr("trim"), g.attr("accent")
    bs, _, _ = g.sep(g.attr("bld"))
    i, j = g.m("FLOOR", u / cw), g.m("FLOOR", v / ch)
    x, z = (u / cw) % 1.0 * cw, (v / ch) % 1.0 * ch
    const = lambda x: g.node("ShaderNodeMath", (float(x), 0.0), operation="ADD")          # folded by Cycles, so each material keeps only its half
    if name == "far":
        curtain, punched, ribbon, crown = const(1), const(0), const(0), const(0)
    elif name == "far_crown":
        curtain, punched, ribbon, crown = const(0), const(0), const(0), const(1)
    else:
        curtain, punched, ribbon, crown = const(0), g.m("COMPARE", kind, 1.0, .1), g.m("COMPARE", kind, 2.0, .1), const(0)
    # size of one pixel on the wall, along and up
    geo = g.node("ShaderNodeNewGeometry", (), None)
    N, I = S(g, geo.outputs["True Normal"]), S(g, geo.outputs["Incoming"])
    iz = g.sep(I)[2]
    level = g.m("SQRT", g.m("MAXIMUM", 1 - iz * iz, .01))
    face = g.m("MAXIMUM", g.m("ABSOLUTE", g.v("DOT_PRODUCT", N, I)) / level, .06)
    cam = g.node("ShaderNodeCameraData", (), 2)
    px = g.m("MAXIMUM", cam * e["pixel"], .004)
    pu, pv = px / face, px / level
    # ---- which system clads this tower: stick mullions, metal bands, full-height glass, stone or metal piers, framed grid
    t = g.m("FLOOR", g.rnd(bs, 3.3) * 4.999)
    wm, hs = g.pick(t, (.06, .045, .035, .06, .05)), g.pick(t, (.95, 1.15, .42, .85, .62))
    panel, npier, wpier = g.pick(t, (0., 1., 0., 0., 0.)), g.pick(t, (1e4, 1e4, 1e4, 3., 2.)), g.pick(t, (0., 0., 0., .46, .30))
    xm = ((u / cw + .5) % 1.0) * cw                                                 # a mullion sits mid-cell here
    mull = g.cover(xm, cw * .5 - wm * .5, cw * .5 + wm * .5, pu, cw)
    P = cw * npier
    pier = g.cover(((u / P + .5) % 1.0) * P, P * .5 - wpier * .5, P * .5 + wpier * .5, pu, P)
    beam = g.cover((((v / ch) % 2.0) / 2.0) * ch * 2, 0.0, .34, pv, ch * 2) * g.m("COMPARE", t, 4.0, .1)
    band = g.cover(z, 0.0, hs, pv, ch)                                              # spandrel zone in front of the slab
    rail = g.m("MAXIMUM", g.cover(z, hs - .03, hs + .03, pv, ch), g.cover(z, 0.0, .05, pv, ch))
    metal = g.m("MAXIMUM", g.m("MAXIMUM", mull, rail), g.m("MAXIMUM", g.m("MAXIMUM", pier, beam), band * panel)) * curtain
    vis = curtain * (1 - band) * (1 - mull) * (1 - g.m("MAXIMUM", pier, beam))
    xc = x - cw * .5
    vis = vis + punched * g.cover(xc, cw * -.27, cw * .27, pu, cw) * g.cover(z, .85, ch - .55, pv, ch)
    vis = vis + ribbon * g.cover(z, .3, ch - .35, pv, ch) * g.cover(xc, cw * -.5 + .04, cw * .5 - .04, pu, cw)
    # ---- who is in: offices light by tenant and zone, homes and hotels by room
    hour = e["hour"]
    dwell = g.m("MAXIMUM", 1 - curtain, on > 5.5)
    n4 = g.m("FLOOR", j / 4.0)
    big = g.rnd(n4, bs, 1.0) < .35                                                  # one tenant on four floors
    pair = j - (g.rnd(j, bs, 2.0) < .4)
    ten = g.lerp(big, pair, n4 + 500.0)
    a1, a2, a3 = g.sep(g.rnd(ten, bs, 5.0, out="Color"))
    zone = 4.0 + g.m("FLOOR", g.rnd(ten, seed, 6.0) * 4.0)                          # 6 to 10 m of facade per zone
    zi = g.m("FLOOR", i / zone)
    z1, z2, z3 = g.sep(g.rnd(zi, j, seed, out="Color"))
    late = (hour > on + (a2 - .5) * 2.4) * (hour < off + (a3 - .38) * 6.0)
    whole = (a1 < chance * 1.15) * late * (z1 < .92 - g.step(hour, off - 1.0, off + 3.0) * .5)      # floors empty zone by zone
    stay = (z1 < chance * .16) * (hour > on) * (hour < off + 4.0)                   # somebody still at a desk, cleaners
    office_on = g.m("MAXIMUM", whole, stay)
    flat = g.m("FLOOR", i / g.lerp(curtain, 3.0, 5.0))                              # rooms of one flat go on together
    f1 = g.rnd(flat, j, seed + 3.0)
    h1, h2, h3 = g.sep(g.rnd(g.m("FLOOR", i / (1.0 + curtain)), j, seed, out="Color"))
    home_on = (f1 < chance * 1.25) * (h1 < .72) * (hour > on + (h2 - .5) * 2.4) * (hour < off + (h3 - .35) * 5.0)
    lit = g.lerp(dwell, office_on, home_on)
    span = g.lerp(dwell, zone, 1.0 + curtain)
    W = cw * span
    kelvin = g.lerp(dwell, g.lerp(a2, 3100, 5200), g.m("MAXIMUM", g.lerp(h2, 2500, 3300), (h2 > .93) * 4600.0))
    rs = g.lerp(dwell, z1 * 7.0 + z2, h1 * 7.0 + h2)
    kr = g.lerp(dwell, 1.0, (ch > 4.2) * 3.0)
    rc, light, front = room(g, (u / W) % 1.0 * W + (1 - curtain) * .9, z, W + (1 - curtain) * 1.8, ch, g.lerp(dwell, 10.0, 6.0), rs, kr)
    # once a room is only a few pixels wide its contents average out
    blur = g.step(pu, W * .06, W * .28)
    MEAN, LEVEL = (.46, .43, .38), g.lerp(dwell, .95, .62)
    rc = g.mix(blur, rc, MEAN)
    light = g.lerp(blur, light, LEVEL)
    fr = frame(g)
    wall = _vary(g, tint, g.noise(fr[2], .35, 5.0, .65), .8, 1.12)
    wall = _vary(g, wall, g.noise(fr[2], 9.0, 3.0), .88, 1.1)
    wall, wr = weather(g, wall, .75, fr, .8)
    # floor slab ends, a shadow under every head, sills: read as relief on punched walls
    lip = g.cover(z, .74, .85, pv, ch) * punched
    wall = g.mix(lip, wall, g.v("SCALE", trim, scale=.8))
    shade = g.cover(z, ch - .80, ch - .55, pv, ch) * vis * punched
    glass = g.m("MINIMUM", g.m("MAXIMUM", vis, curtain * (1 - metal)), 1.0)         # spandrels are glass as well, only blind
    sp = g.v("SCALE", tint, scale=g.lerp(g.rnd(i, j, bs), .13, .19))
    # each unit sits a fraction of a degree off true and bows slightly: this breaks up tower reflections. Far away it turns into roughness.
    near = g.step(pu, cw * .8, cw * .2)
    tilt = g.v("SUBTRACT", g.rnd(i, j, seed + 2.0, out="Color"), (.5, .5, .5))
    bow = _bump(g, ((x / cw - .5) * (x / cw - .5) + (z / ch - .5) * (z / ch - .5)) * .006 * glass * near)
    nrm = g.v("NORMALIZE", g.v("ADD", bow, g.v("SCALE", tilt, scale=glass * near * .009)))
    night = (hour > 5.4) * (hour < 18.4)
    grad = g.m("POWER", 1 - g.m("MINIMUM", v / 9.0, 1.0), 1.6) * .8 + .12           # crown screen, lit from its foot
    grid = g.m("MAXIMUM", mull, g.cover(z, 0.0, .08, pv, ch))
    ior = g.lerp(glass, 1.45, g.lerp(curtain, 1.7, g.lerp(g.rnd(bs, 9.0), 1.95, 2.55)))
    rough = g.lerp(glass, g.lerp(curtain, wr, .34), g.lerp(near, .07, g.lerp(e["grime"], .012, .045)))
    level = lit * g.lerp(dwell, g.lerp(g.rnd(ten, bs, 9.0), .28, 1.0), g.lerp(g.m("POWER", h3, 2.2), .16, 1.5))
    far_off = g.step(pv, ch * .55, ch * 1.7)                                         # floors thinner than a pixel merge into an even glow
    level = g.lerp(far_off, level, chance * .22 * (hour > on) * (hour < off + 4.0))
    level = level * g.lerp((hour > 5.0) * (hour < 18.8), .30, 1.0)                  # by day most lamps are off or drowned by the sky
    solid = g.mix(metal, g.mix(curtain, wall, sp), _vary(g, trim, g.rnd(i, j, 8.0), .93, 1.05))
    spec = g.mix(glass * curtain * .6, (1, 1, 1), g.v("SCALE", tint, scale=1.9))
    warm = g.node("ShaderNodeBlackbody", (kelvin,))

    def surface(rc, light, front):
        inside = g.mix(1.0, g.v("SCALE", rc, scale=.05 + front * .30), g.mix(.5, tint, (1, 1, 1)), "MULTIPLY")
        base = g.mix(vis, solid, g.mix(shade * .6, inside, (.01, .01, .01)))
        glow = g.mix(1.0, rc, warm, "MULTIPLY")
        glow = g.mix(curtain * .55, glow, g.mix(1.0, glow, g.v("SCALE", g.mix(.6, tint, (.5, .5, .5)), scale=2.0), "MULTIPLY"))
        power = level * light + (1 - lit) * curtain * (1 - dwell) * .010            # exit signs and lift lobbies deep inside
        power = g.lerp(crown, power * vis, night * grad * (1 - grid) * .75) * e["gain"]
        glow = g.mix(crown, glow, g.mix(.35, accent, (1, .9, .75)))
        return g.node("ShaderNodeBsdfPrincipled", {"Base Color": g.mix(crown * (1 - grid), base, (.10, .105, .11)), "Roughness": rough, "Metallic": metal * .75, "IOR": ior,
                                                   "Normal": nrm, "Specular Tint": spec, "Emission Color": glow, "Emission Strength": power})
    # the parallax room is only worked out for lit panes the camera sees large enough; Cycles skips the branch elsewhere
    cam_ray = g.node("ShaderNodeLightPath", (), 0)
    seen = cam_ray * (level * vis > .001) * (blur < .999)
    if name == "far_crown":
        seen = const(0)
    g.node("ShaderNodeOutputMaterial", (g.node("ShaderNodeMixShader", (seen, surface(g.mix(0.0, MEAN, MEAN), LEVEL, const(.1)), surface(rc, light, front))),), None)
    return m


PANES = ("pane", "pane_shop", "pane_back", "pane_lobby")
LAMPS = {"lamp_warm": (2700, 28.0), "lamp_dial": (3400, 3.0), "lamp_white": (4000, 14.0), "lamp_red": ((1, .03, .015), 20.0), "neon": (None, 11.0), "bulb": (2500, 16.0), "lightbox": (4300, 1.0), "sign_box": (3600, 1.5), "sign_lit": (None, 5.0)}


def _lamp(name):
    m, g = _mat(name)
    e = _env(g)
    c, power = LAMPS[name]
    col = g.attr("accent") if c is None else c if isinstance(c, tuple) else g.node("ShaderNodeBlackbody", (float(c),))
    night = (e["hour"] > 5.2) * (e["hour"] < 18.4)          # 17:12 to 06:24
    if name == "bulb":                                     # slow three-step chase, 36 frames, closes over any 1800-frame loop
        k = g.sep(g.attr("tuv", "GEOMETRY"))[0]
        night = night * g.lerp((((k - g.m("FLOOR", e["frame"] / 12.0)) % 3.0) < .5), 1.0, .5) * ((g.rnd(k, g.sep(g.attr("bld"))[0]) > .03) * .97 + .03)
    if name in ("lightbox", "sign_box"):                   # tubes behind opal plastic: uneven, yellowed, dusty at the foot
        p = S(g, g.node("ShaderNodeNewGeometry", (), None).outputs["Position"])
        col = _vary(g, col, g.noise(p, .9, 4.0, .6), .6, 1.2)
        if name == "sign_box":
            q = g.sep(g.attr("win_a"))[2]
            col = g.mix(1.0, col, g.node("ShaderNodeCombineColor", (g.rnd(q, 1.0), g.lerp(g.rnd(q, 5.0), 0.0, .8), .9), mode="HSV"), "MULTIPLY")
        return _finish(m, g, (.42, .40, .35), .35, 0.0, None, col, night * power * e["gain"])
    return _finish(m, g, g.mix(.5, col, (.5, .5, .5)) if c is None else (.55, .53, .48), .3, 0.0, None, col, night * power * e["gain"])


def _clear(name):
    m, g = _mat(name)
    if name == "glass_dark":
        return _finish(m, g, (.012, .016, .018), .04, ior=1.8)
    b = g.node("ShaderNodeBsdfPrincipled", {"Base Color": (.55, .66, .64, 1), "Roughness": .03, "Alpha": .22})   # thin rail glass, no refraction cost
    g.node("ShaderNodeOutputMaterial", (b,), None)
    return m


def _shopglass(name):
    """Single sheet of plate glass: clear, reflecting by Fresnel, smeared and dusty towards the edges."""
    m, g = _mat(name)
    geo = g.node("ShaderNodeNewGeometry", (), None)
    p = S(g, geo.outputs["Position"])
    e = _env(g)
    nrm = _bump(g, g.noise(p, 1.3, 2.0) * .006)
    smear = g.step(g.noise(p, 1.8, 7.0, .72), .50, .78) * e["grime"]
    fres = g.node("ShaderNodeFresnel", {"IOR": 1.62, "Normal": nrm})
    clear = g.node("ShaderNodeBsdfTransparent", ((.90, .93, .91, 1),))
    gloss = g.node("ShaderNodeBsdfGlossy", {"Color": (1, 1, 1, 1), "Roughness": .012 + smear * .10, "Normal": nrm})
    dust = g.node("ShaderNodeBsdfDiffuse", ((.42, .40, .36, 1),))
    a = g.node("ShaderNodeMixShader", (smear * .13, clear, dust))
    g.node("ShaderNodeOutputMaterial", (g.node("ShaderNodeMixShader", (g.m("MINIMUM", fres * 1.5, 1.0), a, gloss)),), None)
    return m


def _open_light(g):
    """1 when the shop window is lit, .25 through the working day, a security glimmer otherwise; plus kelvin."""
    e = _env(g)
    lit, seed, kelvin = _lit(g, e["hour"], g.attr("win_a"), g.attr("win_b"))
    day = g.m("MAXIMUM", e["hour"] > 20.8, e["hour"] < 6.0) * .22
    return g.m("MAXIMUM", g.m("MAXIMUM", lit, day), .035), seed, kelvin


def _stock(name):
    """Goods behind shop glass. No lamp shines on them: their light is their own colour times a soft top light that follows the timetable."""
    m, g = _mat(name)
    tuv = g.attr("tuv", "GEOMETRY")
    if name == "stock":
        c = tuv
    else:
        a, b, t = g.sep(tuv)
        n = 4.0
        rows = 2.0 if name == "stock_shelf" else 4.0
        c = g.tex("shelf" if name == "stock_shelf" else "poster", g.xyz((t % n + a) / n, (rows - 1.0 - g.m("FLOOR", t / n) + b) / rows, 0))
    geo = g.node("ShaderNodeNewGeometry", (), None)
    N, p = S(g, geo.outputs["Normal"]), S(g, geo.outputs["Position"])
    nz = g.sep(N)[2]
    toward = g.m("MAXIMUM", g.v("DOT_PRODUCT", N, S(g, geo.outputs["Incoming"])), 0.0)
    on, seed, kelvin = _open_light(g)
    c = _vary(g, c, g.noise(p, 14.0, 4.0, .7), .82, 1.16)
    ao = S(g, g.node("ShaderNodeAmbientOcclusion", {"Distance": .22}, None, samples=2).outputs["AO"])
    light = (.10 + .62 * g.m("MAXIMUM", nz, 0.0) + .34 * toward * toward) * (.15 + .85 * ao) * g.lerp(g.noise(p, 1.1, 1.0), .5, 1.4) * on * _env(g)["gain"] * 1.15
    return _finish(m, g, c, .45, 0.0, None, g.mix(1.0, c, g.node("ShaderNodeBlackbody", (kelvin,)), "MULTIPLY"), light)


def _print_lit(name):
    """Poster behind lit glass."""
    m, g = _mat(name)
    e = _env(g)
    a, b, t = g.sep(g.attr("tuv", "GEOMETRY"))
    c = g.tex("poster", g.xyz((t % 4.0 + a) / 4.0, (3.0 - g.m("FLOOR", t / 4.0) + b) / 4.0, 0))
    night = (e["hour"] > 5.2) * (e["hour"] < 18.4)
    return _finish(m, g, c, .12, 0.0, None, c, night * 2.0 * e["gain"])


def _stain(name):
    """Transparent dirt a few millimetres off the wall. tuv = (metres across, 0 at the source .. 1 at the end, width)."""
    m, g = _mat(name)
    a, t, w = g.sep(g.attr("tuv", "GEOMETRY"))
    geo = g.node("ShaderNodeNewGeometry", (), None)
    p = S(g, geo.outputs["Position"])
    x, y, h = g.sep(p)
    k = g.noise(g.xyz(x + y * .7, x * .6 - y, h * .055), 13.0, 4.0, .72)
    soft = g.step(a, 0.0, .10) * g.step(w - a, 0.0, .10)
    ends = 1.4 * g.m("EXPONENT", g.m("ABSOLUTE", a - w * .5) * 7.0 - w * 3.5) + .6           # sills drip most at their two ends
    run = g.step(k + (.5 - t) * .30, .44, .74) * g.m("POWER", 1 - t, .8) * soft * ends
    col, amt = {"stain": ((.035, .031, .024), .62), "stain_rust": ((.17, .060, .018), .80), "stain_lime": ((.55, .53, .48), .55)}[name]
    f = g.m("MINIMUM", run * amt * wear(g) * 1.6 * g.lerp(_env(g)["grime"], .4, 1.6), .85)
    d = g.node("ShaderNodeBsdfDiffuse", ((*col, 1),))
    g.node("ShaderNodeOutputMaterial", (g.node("ShaderNodeMixShader", (f, g.node("ShaderNodeBsdfTransparent", ()), d)),), None)
    return m


def get(name):
    old = bpy.data.materials.get(PRE + name)
    if old:
        return old
    fn = _pane if name in PANES else _shopglass if name == "glass_shop" else _print_lit if name == "print_lit" else _stock if name.startswith("stock") else _stain if name.startswith("stain") else _far if name.startswith("far") else _lamp if name in LAMPS else _clear if name in ("glass_dark", "glass_rail") else _wall
    m = fn(name)
    m.cycles.emission_sampling = "NONE" if name in PANES or name.startswith("stock") or name in ("far", "far_wall", "far_crown", "bulb", "lightbox", "sign_box", "print_lit", "sign_lit", "neon", "lamp_dial", "lamp_red") else "AUTO"
    if name in ("lamp_warm", "lamp_white"):
        m.cycles.emission_sampling = "NONE"                 # thousands of panes: recipes place real lamps from Kit.lights()
    return m
