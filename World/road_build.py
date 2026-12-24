"""Blender side of the road generator: materials and objects for roads, bridges and tunnels. See ROAD_API.md."""
import math
import bpy
import numpy as np
from mathutils import Matrix
import road_mesh as rm
import road_bridge
import tunnel

STATES = dict(dry=(0.0, 0.0), damp=(.40, 0.0), wet=(1.0, 0.0), snow=(.55, 1.0))
R0 = 400.0                                                  # texture cylinder radius when there is no loop


# ------------------------------------------------------------------ node shorthand
class N:
    """Small expression layer over a node tree."""

    def __init__(self, nt):
        self.nt, self.cache = nt, {}

    def node(self, kind, **kw):
        n = self.nt.nodes.new(kind)
        for k, v in kw.items():
            setattr(n, k, v)
        return n

    def put(self, sock, v):
        if isinstance(v, bpy.types.NodeSocket):
            self.nt.links.new(v, sock)
        elif isinstance(v, (tuple, list)) and sock.type == "RGBA" and len(v) == 3:
            sock.default_value = (*v, 1)
        else:
            sock.default_value = v

    def m(self, op, a, b=0.0, c=None, clamp=False):
        n = self.node("ShaderNodeMath", operation=op, use_clamp=clamp)
        for s, v in zip(n.inputs, (a, b) if c is None else (a, b, c)):
            self.put(s, v)
        return n.outputs[0]

    def add(self, *v):
        out = v[0]
        for x in v[1:]:
            out = self.m("ADD", out, x)
        return out

    def mul(self, *v):
        out = v[0]
        for x in v[1:]:
            out = self.m("MULTIPLY", out, x)
        return out

    def inv(self, a):
        return self.m("SUBTRACT", 1.0, a)

    def step(self, a, b, x):
        """Smoothstep from a to b (a > b gives a falling edge)."""
        n = self.node("ShaderNodeMapRange", interpolation_type="SMOOTHSTEP")
        lo, hi, o0, o1 = (a, b, 0.0, 1.0) if a < b else (b, a, 1.0, 0.0)
        for i, v in zip((0, 1, 2, 3, 4), (x, lo, hi, o0, o1)):
            self.put(n.inputs[i], v)
        return n.outputs[0]

    def lerp(self, a, b, f):
        n = self.node("ShaderNodeMapRange")
        for i, v in zip((0, 1, 2, 3, 4), (f, 0.0, 1.0, a, b)):
            self.put(n.inputs[i], v)
        return n.outputs[0]

    def mix(self, a, b, f, kind="MIX"):
        n = self.node("ShaderNodeMix", data_type="RGBA", blend_type=kind)
        for i, v in zip((0, 6, 7), (f, a, b)):
            self.put(n.inputs[i], v)
        return n.outputs[2]

    def gain(self, col, f):
        n = self.node("ShaderNodeVectorMath", operation="SCALE")
        self.put(n.inputs[0], col)
        self.put(n.inputs[3], f)
        return n.outputs[0]

    def attr(self, name, vec=False):
        k = (name, vec)
        if k not in self.cache:
            self.cache[k] = self.node("ShaderNodeAttribute", attribute_name=name).outputs[1 if vec else 2]
        return self.cache[k]

    def value(self, label, v):
        n = self.node("ShaderNodeValue", label=label, name=label)
        n.outputs[0].default_value = v
        return n.outputs[0]

    def rc(self, along=1.0, across=1.0):
        """Seam-free texture position in metres, scaled along and across the road."""
        k = ("rc", along, across)
        if k not in self.cache:
            n = self.node("ShaderNodeVectorMath", operation="MULTIPLY")
            self.put(n.inputs[0], self.attr("rc", True))
            n.inputs[1].default_value = (along, along, across)
            # stand the cylinder on the (1,1,1) diagonal: a surface parallel to the noise lattice shows bands
            r = self.node("ShaderNodeVectorRotate", rotation_type="AXIS_ANGLE")
            self.put(r.inputs["Vector"], n.outputs[0])
            r.inputs["Axis"].default_value, r.inputs["Angle"].default_value = (-1, 1, 0), math.atan(math.sqrt(2))
            self.cache[k] = r.outputs[0]
        return self.cache[k]

    def noise(self, scale, detail=3.0, rough=.55, vec=None, dist=0.0, color=False):
        n = self.node("ShaderNodeTexNoise")
        self.put(n.inputs["Vector"], vec if vec is not None else self.rc())
        for k, v in (("Scale", scale), ("Detail", detail), ("Roughness", rough), ("Distortion", dist)):
            n.inputs[k].default_value = v
        return n.outputs[1 if color else 0]

    def voronoi(self, scale, feature="F1", vec=None, rnd=1.0):
        n = self.node("ShaderNodeTexVoronoi", feature=feature)
        self.put(n.inputs["Vector"], vec if vec is not None else self.rc())
        n.inputs["Scale"].default_value, n.inputs["Randomness"].default_value = scale, rnd
        return n

    def split(self, col):
        n = self.node("ShaderNodeSeparateColor")
        self.put(n.inputs[0], col)
        return n.outputs

    def bump(self, h, dist, strength=1.0, normal=None):
        n = self.node("ShaderNodeBump")
        self.put(n.inputs["Height"], h)
        self.put(n.inputs["Distance"], dist)
        self.put(n.inputs["Strength"], strength)
        if normal is not None:
            self.put(n.inputs["Normal"], normal)
        return n.outputs[0]

    def out(self, **kw):
        b = self.node("ShaderNodeBsdfPrincipled")
        for k, v in kw.items():
            self.put(b.inputs[k.replace("_", " ")], v)
        o = self.node("ShaderNodeOutputMaterial")
        self.nt.links.new(b.outputs[0], o.inputs[0])
        return b


def _new(name):
    m = bpy.data.materials.new(name)
    if m.node_tree is None:
        m.use_nodes = True
    m.node_tree.nodes.clear()
    return m, N(m.node_tree)


# ------------------------------------------------------------------ weather shared by every ground material
def _weather(n, col, rough, normal, wetness, plow, wear, relief, porous=1.0):
    """Adds water film and snow. relief = normal used under a thin film. Returns Principled inputs."""
    dry = n.inv(n.mul(n.attr("cover"), .94))
    W, S = n.mul(n.value("W992_wet", 0.0), dry), n.mul(n.value("W992_snow", 0.0), dry)
    big = n.noise(.42, 3.0, .6)
    fine = n.noise(3.1, 3.0, .6)
    ragged = n.add(n.mul(n.m("SUBTRACT", big, .5), 1.5), n.mul(n.m("SUBTRACT", fine, .5), .35))
    damp = n.m("MULTIPLY", W, 1.7, clamp=True)
    film = n.step(0.0, .42, n.add(n.mul(W, 1.05), -1.13, n.mul(wetness, .95), ragged))
    film = n.mul(film, n.m("MULTIPLY", W, 3.0, clamp=True))   # plain maths on a zero folds away: dry roads skip all this
    col = n.gain(col, n.lerp(1.0, .46, n.mul(damp, porous)))
    rough = n.lerp(rough, .42, n.mul(damp, .7))
    coat = n.add(n.mul(damp, .38), n.mul(film, .62))
    ripple = n.bump(n.noise(16.0, 2.0), .004, .10)
    mixn = n.node("ShaderNodeMix", data_type="VECTOR")
    for i, v in zip((0, 4, 5), (film, relief, ripple)):
        n.put(mixn.inputs[i], v)
    sm = n.add(n.mul(S, 1.5), -1.02, n.mul(plow, 1.15), n.mul(wear, -1.05), n.mul(ragged, .85))
    sm = n.mul(n.step(.02, .30, sm), n.m("MULTIPLY", S, 12.0, clamp=True))
    slush = n.step(.55, .05, plow)
    sc = n.mix((.80, .83, .87), (.46, .45, .44), n.mul(slush, n.add(.45, fine), .8))
    sn = n.bump(n.add(n.noise(2.2, 5.0, .62), n.mul(n.noise(60, 2.0), .06)), .09, .8)
    nm = n.node("ShaderNodeMix", data_type="VECTOR")
    for i, v in zip((0, 4, 5), (sm, normal, sn)):
        n.put(nm.inputs[i], v)
    return dict(Base_Color=n.mix(col, sc, sm), Roughness=n.lerp(rough, .72, sm), Normal=nm.outputs[1],
                Coat_Weight=n.mul(coat, n.inv(sm)), Coat_Roughness=n.lerp(.33, .025, film), Coat_IOR=1.33,
                Coat_Normal=mixn.outputs[1], Specular_IOR_Level=.42)


# tone: binder albedo, stone brightness, stone exposure, stone size (m)
TONES = dict(AsphaltDark=(.020, .13, .45, .0085), AsphaltWorn=(.060, .25, .74, .0095), AsphaltCoarse=(.036, .27, .85, .0135),
             PatchAsphalt=(.017, .09, .35, .0075))
SHARED = (.030, .18, .60, .0095)


def asphalt(name, tone, paint=None, patch=False):
    m, n = _new(name)
    link = n.attr("link")
    own = [n.lerp(a, b, link) for a, b in zip(tone[:3], SHARED[:3])]
    binder, bright, expo = own
    wear, oil, dust = n.attr("wear"), n.attr("oil"), n.attr("dust")
    cam = n.node("ShaderNodeCameraData").outputs[2]         # view distance: fade detail that is below a pixel
    near, mid = n.step(16.0, 3.0, cam), n.step(60.0, 10.0, cam)
    big, macro = n.noise(.11, 3.0), n.noise(.9, 5.0, .62)
    streak = n.noise(1.0, 3.0, .6, n.rc(.10, 5.5))          # long, thin marks along the direction of travel
    # aggregate: two stone sizes set in binder
    v1, v2 = n.voronoi(1 / tone[3]), n.voronoi(2.7 / tone[3])
    r1, r2 = n.split(v1.outputs["Color"]), n.split(v2.outputs["Color"])
    keep = n.step(.30, .36, r1[2])
    s1 = n.mul(n.step(.60, .40, v1.outputs["Distance"]), keep)
    s2 = n.mul(n.step(.58, .36, v2.outputs["Distance"]), n.step(.35, .45, r2[2]))
    expose = n.m("ADD", n.mul(expo, n.lerp(.55, 1.30, macro)), n.mul(wear, .22), clamp=True)
    val = n.mul(bright, n.lerp(.28, 1.75, n.m("POWER", r1[0], 1.6)))
    tint = n.mix((1.09, .99, .88), (.90, .99, 1.10), r1[1])
    stone = n.gain(tint, val)
    small = n.gain((1, .98, .95), n.mul(bright, n.lerp(.25, 1.0, r2[0])))
    base = n.gain((1, .985, .96), n.mul(binder, n.lerp(.7, 1.3, n.noise(420, 1.0))))
    col = n.mix(base, small, n.mul(s2, expose, .75))
    col = n.mix(col, stone, n.mul(s1, expose))
    # slow variation, traffic polish, oil line, edge dirt
    col = n.gain(col, n.mul(n.lerp(.74, 1.24, macro), n.lerp(.80, 1.20, big), n.lerp(.86, 1.14, streak)))
    col = n.gain(col, n.lerp(1.0, .60, n.mul(wear, n.lerp(.6, 1.3, streak))))
    col = n.gain(col, n.lerp(1.0, .62, n.mul(oil, n.step(.30, .70, n.noise(1.6, 4.0, .6, n.rc(.35, 1.0))))))
    dirt = n.mul(dust, n.step(.28, .75, n.noise(2.3, 5.0, .65)))
    col = n.mix(col, n.gain((.21, .18, .145), n.lerp(.6, 1.2, r2[1])), n.mul(dirt, .62))
    height = n.add(n.mul(s1, n.lerp(.55, 1.0, r1[1])), n.mul(s2, .35), n.mul(n.noise(260, 2.0), .25))
    rough = n.add(n.lerp(.90, .70, wear), n.mul(n.m("SUBTRACT", macro, .5), .14), n.mul(oil, -.10))
    if not patch:
        # paving joint, shrinkage cracks, crazed areas, sealed cracks
        warp = n.node("ShaderNodeVectorMath", operation="ADD")
        n.put(warp.inputs[0], n.rc())
        n.put(warp.inputs[1], n.gain(n.noise(1.9, 5.0, .68, color=True), .55))
        jag = n.lerp(.5, 1.5, n.noise(9.0, 2.0))
        crack = lambda sc, w, mask: n.mul(n.step(w * sc, w * sc * .25, n.mul(
            n.voronoi(sc, "DISTANCE_TO_EDGE", warp.outputs[0]).outputs["Distance"], jag)), mask)
        area = n.noise(.09, 2.0)
        c1 = crack(.36, .0085, n.step(.43, .52, area))
        c2 = crack(5.2, .0040, n.mul(n.step(.60, .66, n.noise(.27, 3.0)), n.step(.1, .5, wear), n.step(.50, .56, area)))
        joint = n.step(.012, .003, n.m("ABSOLUTE", n.add(n.attr("seam"), n.mul(n.m("SUBTRACT", n.noise(7, 3.0), .5), .035))))
        joint = n.mul(joint, n.step(.35, .55, n.noise(.31, 2.0)))
        crk = n.mul(n.m("MAXIMUM", n.m("MAXIMUM", c1, c2), n.mul(joint, .8)), n.inv(link))
        seal = n.mul(crack(.17, .026, n.step(.56, .60, n.noise(.071, 1.0))), n.inv(link))
        col = n.gain(col, n.lerp(1.0, .16, crk))
        col = n.mix(col, (.014, .014, .015), n.mul(seal, .93))
        height = n.add(n.mul(height, n.lerp(1.0, .12, seal)), n.mul(crk, -2.6), n.mul(seal, .7))
        rough = n.lerp(rough, .58, seal)
    else:
        crk = None
    if paint:
        lost = n.add(n.mul(n.attr("paint_wear"), .50), n.mul(n.m("SUBTRACT", n.noise(5.0, 6.0, .72), .5), 1.7),
                     n.mul(n.add(s1, n.mul(r1[1], .4)), .13))
        cover = n.inv(n.step(.42, .56, lost))
        if crk is not None:
            cover = n.mul(cover, n.inv(crk))
        pc = n.gain(paint, n.mul(n.lerp(.70, 1.08, streak), n.lerp(.80, 1.08, macro), n.lerp(1.0, .72, wear)))
        pc = n.mix(pc, (.16, .15, .13), n.mul(dirt, .5))
        col = n.mix(col, pc, n.mul(cover, .97))
        height = n.add(n.mul(height, n.lerp(1.0, .50, cover)), n.mul(cover, .8))
        rough = n.lerp(rough, .58, cover)
    height = n.add(height, n.mul(n.noise(24, 2.0), .9))
    normal = n.bump(height, n.mul(.0021, n.lerp(.25, 1.0, near)), n.lerp(.15, 1.0, mid))
    rough = n.m("ADD", rough, n.mul(n.inv(near), .05), clamp=True)
    n.out(**_weather(n, col, rough, normal, n.attr("wet"), n.attr("plow"), wear, normal))
    return m


def concrete(name, albedo=(.33, .32, .30), lining=False, ground=False, tile=None):
    """Cast concrete, or a tiled wall when tile = (tiles per 5 m ring, tile height, colour)."""
    m, n = _new(name)
    macro, cloud, pores = n.noise(.7, 6.0, .62), n.noise(3.6, 6.0, .68), n.voronoi(55)
    col = n.gain(albedo, n.mul(n.lerp(.68, 1.30, macro), n.lerp(.82, 1.18, cloud), n.lerp(.92, 1.08, n.noise(240, 2.0))))
    pr = n.split(pores.outputs["Color"])
    hole = n.mul(n.step(.26, .16, pores.outputs["Distance"]), n.step(.86, .88, pr[0]))
    col = n.gain(col, n.lerp(1.0, .45, hole))
    h = n.add(n.mul(cloud, .5), n.mul(hole, -1.0), n.mul(n.noise(130, 3.0), .30))
    rough = n.lerp(.74, .92, cloud)
    normal = n.bump(h, .0022, .8)
    spec = .4
    if lining:
        hgt, rv = n.attr("hgt"), n.attr("rv")
        ring = n.m("FRACT", rv)
        side = n.m("MINIMUM", ring, n.inv(ring))            # 0 at a ring joint
        run = n.noise(1.0, 5.0, .62, n.rc(4.2, .16))        # vertical water runs
        run2 = n.noise(1.0, 4.0, .6, n.rc(1.1, .22))
        if tile:
            k, th, tc = tile
            fx, fy = n.m("FRACT", n.mul(rv, float(k))), n.m("FRACT", n.m("DIVIDE", hgt, th))
            wx, wy = 5.0 / k, th
            ex = n.mul(n.m("MINIMUM", fx, n.inv(fx)), wx)
            ey = n.mul(n.m("MINIMUM", fy, n.inv(fy)), wy)
            e = n.m("MINIMUM", ex, ey)
            g = .0045 if th > .4 else .0025
            grout = n.step(g, g * .5, e)
            cell = n.node("ShaderNodeCombineXYZ")
            n.put(cell.inputs[0], n.m("FLOOR", n.mul(rv, float(k))))
            n.put(cell.inputs[1], n.m("FLOOR", n.m("DIVIDE", hgt, th)))
            wn = n.node("ShaderNodeTexWhiteNoise")
            n.put(wn.inputs["Vector"], cell.outputs[0])
            wn = n.split(wn.outputs["Color"])
            col = n.gain(tc, n.mul(n.lerp(.86, 1.08, wn[0]), n.lerp(.93, 1.05, cloud)))
            col = n.mix(col, (.09, .085, .08), grout)
            # each tile leans by a fraction of a degree, which breaks up long reflections
            lean = n.add(n.mul(n.m("SUBTRACT", fx, .5), n.m("SUBTRACT", wn[1], .5), wx), n.mul(n.m("SUBTRACT", fy, .5), n.m("SUBTRACT", wn[2], .5), wy))
            normal = n.bump(n.add(n.mul(n.step(g * .4, g * 2.6, e), .0016), n.mul(lean, .012), n.mul(cloud, .0002)), 1.0, 1.0)
            rough, spec = n.lerp(n.lerp(.16, .34, macro), .8, grout), .5
        else:
            # tie holes, panel lines and dark leaks at the joints
            tx, tz = n.m("SUBTRACT", n.m("FRACT", n.mul(rv, 4.0)), .5), n.m("SUBTRACT", n.m("FRACT", n.m("DIVIDE", hgt, 1.2)), .5)
            d = n.m("SQRT", n.add(n.m("POWER", n.mul(tx, 1.25), 2.0), n.m("POWER", n.mul(tz, 1.2), 2.0)))
            tie = n.step(.020, .016, d)
            line = n.step(.006, .002, n.mul(n.m("ABSOLUTE", tz), 1.2))
            tag = n.m("ABSOLUTE", n.m("SUBTRACT", n.m("FRACT", n.m("ADD", n.m("DIVIDE", hgt, 1.2), .5)), .5))
            line = n.step(.005, .0015, tag)
            col = n.gain(col, n.mul(n.lerp(1.0, .35, tie), n.lerp(1.0, .72, line)))
            leak = n.mul(n.step(.055, .0, n.add(side, n.mul(n.m("SUBTRACT", run2, .5), .09))), n.step(.45, .62, n.noise(.23, 2.0)))
            col = n.gain(col, n.lerp(1.0, .42, leak))
            col = n.mix(col, (.55, .53, .48), n.mul(leak, n.step(.62, .72, run), .55))
            rough = n.lerp(rough, .5, leak)
            normal = n.bump(n.add(n.mul(tie, -1.0), n.mul(line, .25)), .006, .8, normal)
        splash = n.step(1.35, .05, n.add(hgt, n.mul(n.m("SUBTRACT", cloud, .5), .9)))
        soot = n.step(1.6, 5.4, hgt)
        film = n.add(n.mul(splash, .58), n.mul(soot, .24), n.mul(n.step(.50, .78, run), .34), n.mul(n.step(.45, .75, run2), .16))
        film = n.m("MULTIPLY", film, 1.0 if not tile else .80, clamp=True)
        col = n.mix(col, n.gain(col, .30), film)
        rough = n.lerp(rough, .82, n.mul(film, .8))
        n.out(Base_Color=col, Roughness=rough, Normal=normal, Specular_IOR_Level=spec)
        return m
    if ground:
        dust = n.attr("dust")
        col = n.gain(col, n.lerp(1.0, .55, n.mul(dust, macro)))
        n.out(**_weather(n, col, rough, normal, n.attr("wet"), n.attr("plow"), n.attr("wear"), normal, .85))
        return m
    run = n.noise(1.0, 5.0, .62, n.rc(3.4, .5))
    col = n.gain(col, n.lerp(1.0, .58, n.step(.50, .80, run)))
    n.out(Base_Color=col, Roughness=rough, Normal=normal)
    return m


def rock(name):
    """Sprayed concrete over blasted rock."""
    m, n = _new(name)
    hgt = n.attr("hgt")
    a, b, c = n.noise(.8, 6.0, .65), n.noise(7.0, 8.0, .72), n.noise(55, 4.0, .7)
    wetr = n.step(.55, .74, n.noise(1.0, 5.0, .62, n.rc(1.2, .20)))
    col = n.mix((.13, .12, .105), (.40, .38, .35), n.step(.34, .66, n.add(n.mul(a, .6), n.mul(b, .4))))
    col = n.gain(col, n.mul(n.lerp(.62, 1.25, c), n.lerp(1.0, .40, wetr)))
    col = n.gain(col, n.lerp(1.0, .42, n.step(1.2, .0, n.add(hgt, n.mul(b, -.4)))))
    nm = n.bump(n.add(n.mul(b, 1.0), n.mul(c, .22)), .09, 1.0)
    n.out(Base_Color=col, Roughness=n.lerp(.92, .30, wetr), Normal=nm)
    return m


def masonry(name, dressed=False):
    m, n = _new(name)
    warp = n.node("ShaderNodeVectorMath", operation="ADD")
    n.put(warp.inputs[0], n.rc(1.9, 3.1) if not dressed else n.rc())
    n.put(warp.inputs[1], n.gain(n.noise(3.0, 3.0, color=True), .22))
    v = n.split(n.voronoi(1.0, "F1", warp.outputs[0], .75).outputs["Color"])
    e = n.voronoi(1.0, "DISTANCE_TO_EDGE", warp.outputs[0], .75).outputs["Distance"]
    a, b = n.noise(9.0, 6.0, .68), n.noise(70, 4.0, .7)
    if dressed:                                             # cut blocks: joint every whole step of rv
        f = n.m("FRACT", n.attr("rv"))
        body = n.step(.010, .030, n.m("ABSOLUTE", n.m("SUBTRACT", f, .5)))
    else:
        body = n.step(.020, .085, e)
    col = n.mix((.24, .20, .15), (.46, .41, .33), v[0])
    col = n.mix(col, (.27, .27, .26), n.mul(v[1], .6))
    col = n.gain(col, n.mul(n.lerp(.62, 1.3, a), n.lerp(.85, 1.15, b)))
    col = n.mix(n.gain((.115, .105, .09), n.lerp(.6, 1.2, a)), col, body)
    col = n.gain(col, n.lerp(1.0, .45, n.step(.50, .80, n.noise(1.0, 5.0, .62, n.rc(2.6, .35)))))
    nm = n.bump(n.add(n.mul(body, .55), n.mul(a, .40), n.mul(b, .07)), .035, .9)
    n.out(Base_Color=col, Roughness=.88, Normal=nm)
    return m


def simple(name, col, rough, metal=0.0, grain=.25, scale=40.0, bump=.0005, emit=None, **kw):
    m, n = _new(name)
    a = n.noise(scale, 4.0, .65)
    b = n.noise(1.7, 5.0, .62)
    c = n.gain(col, n.mul(n.lerp(1 - grain, 1 + grain, a), n.lerp(1 - grain, 1 + grain, b)))
    v = dict(Base_Color=c, Roughness=n.lerp(max(rough - .12, .03), min(rough + .14, 1), b), Metallic=metal,
             Normal=n.bump(a, bump, 1.0), **kw)
    if emit:
        v.update(Emission_Color=emit[0], Emission_Strength=emit[1])
    n.out(**v)
    return m


def steel(name):
    """Hot-dip galvanised: dull spangle, grime runs, a little rust."""
    m, n = _new(name)
    sp = n.split(n.voronoi(85).outputs["Color"])
    a, run = n.noise(2.4, 6.0, .66), n.noise(1.0, 5.0, .6, n.rc(5.0, 1.2))
    col = n.gain((.50, .52, .54), n.mul(n.lerp(.80, 1.12, sp[0]), n.lerp(.72, 1.1, a)))
    rust = n.step(.66, .76, n.add(n.mul(a, .6), n.mul(run, .42)))
    col = n.mix(col, (.16, .07, .03), n.mul(rust, .75))
    n.out(Base_Color=col, Metallic=n.lerp(.85, .05, rust), Roughness=n.add(n.lerp(.36, .54, sp[1]), n.mul(run, .14), n.mul(rust, .25)),
          Normal=n.bump(n.noise(150, 2.0), .0003, .6))
    return m


TILES = dict(tokyo=(4, .60, (.66, .67, .64)), dubai=(4, 1.10, (.60, .55, .47)), newyork=(16, .15, (.70, .66, .55)))
LAMP_RGB = dict(strip_cool=((.86, .94, 1.0), 75.0), strip_warm=((1.0, .80, .56), 80.0), flood_sodium=((1.0, .50, .15), 95.0))


def material(name, slug="", lamp_scale=1.0):
    """Shared material by bare name (`AsphaltWorn`); created on first use as W992_<name>."""
    full = "W992_" + name
    if name == "LiningTile":
        full += "_" + (slug if slug in TILES else "plain")
    if name.startswith("Lamp_") and lamp_scale != 1:
        full += f"_x{lamp_scale:g}"
    if full in bpy.data.materials:
        return bpy.data.materials[full]
    if name in TONES:
        return asphalt(full, TONES[name], patch=name == "PatchAsphalt")
    if name in ("PaintWhite", "PaintYellow"):
        return asphalt(full, TONES["AsphaltWorn"], paint=(.74, .73, .70) if name == "PaintWhite" else (.70, .42, .045))
    if name == "LiningTile":
        return concrete(full, lining=True, tile=TILES.get(slug, (4, .60, (.64, .64, .60))))
    if name == "LiningConcrete":
        return concrete(full, (.36, .35, .325), lining=True)
    if name == "LiningRock":
        return rock(full)
    if name in ("Stone", "StoneDressed"):
        return masonry(full, name == "StoneDressed")
    if name in ("Concrete", "Gutter", "Kerb", "Path"):
        return concrete(full, dict(Concrete=(.34, .33, .305), Gutter=(.25, .245, .23), Kerb=(.38, .37, .35), Path=(.29, .285, .27))[name],
                        ground=name != "Concrete")
    if name.startswith("Lamp_"):
        c, e = LAMP_RGB[name[5:]]
        return simple(full, (.8, .8, .8), .3, emit=(c, e * lamp_scale))
    if name == "Steel":
        return steel(full)
    kw = dict(Bitumen=((.013, .013, .014), .42), Verge=((.115, .100, .070), .97), CastIron=((.075, .068, .062), .62, .55),
              Rubber=((.022, .022, .023), .66), Timber=((.17, .115, .070), .80), LampHousing=((.42, .43, .43), .46, .3),
              Pit=((.012, .012, .012), .9), PipeRed=((.33, .035, .025), .46),
              Reflector=((.80, .80, .80), .16), ReflectorAmber=((.75, .20, .02), .18))
    if name not in kw:
        raise KeyError(f"unknown road material {name!r}")
    a = kw[name]
    if name == "Verge":                                     # gravelly soil strip that locations can cover
        return simple(full, a[0], a[1], grain=.5, scale=28.0, bump=.02)
    return simple(full, *a, emit=((1, .95, .9) if name == "Reflector" else (1, .3, .03), .05) if "Reflector" in name else None)


def set_state(state="dry", wet=None, snow=None):
    """Weather for every road material in the file. state = dry|damp|wet|snow, or give wet and snow 0..1."""
    w, s = STATES[state]
    w, s = w if wet is None else wet, s if snow is None else snow
    for m in bpy.data.materials:
        if m.name.startswith("W992_") and m.node_tree:
            for lab, v in (("W992_wet", w), ("W992_snow", s)):
                if lab in m.node_tree.nodes:
                    m.node_tree.nodes[lab].outputs[0].default_value = v


# ------------------------------------------------------------------ mesh transfer
def _phase(surf):
    """(radius, distance offset) of the texture cylinder: one lap = one turn; links count from the join."""
    D = float(surf.c.d3[-1])
    if surf.seg.loop:
        return D / (2 * math.pi), 0.0
    return R0, (D if any(t["role"] == "link_out" for t in surf.seg.tunnels) else 0.0)


def to_mesh(name, m, phase, origin, mats, smooth_deg=35.0):
    d = m.merged()
    fs = [(f, k) for f, k in d["faces"] if len(f)]
    if not fs:
        return None
    me = bpy.data.meshes.new(name)
    V = (d["verts"] - origin).astype(np.float32)
    loops = np.concatenate([f.ravel() for f, _ in fs]).astype(np.int32)
    size = np.concatenate([np.full(len(f), f.shape[1]) for f, _ in fs]).astype(np.int32)
    names = list(dict.fromkeys(k for _, k in fs))
    mi = np.concatenate([np.full(len(f), names.index(k)) for f, k in fs]).astype(np.int32)
    me.vertices.add(len(V))
    me.vertices.foreach_set("co", V.ravel())
    me.loops.add(len(loops))
    me.loops.foreach_set("vertex_index", loops)
    me.polygons.add(len(size))
    me.polygons.foreach_set("loop_start", np.r_[0, np.cumsum(size)[:-1]].astype(np.int32))
    for k in names:
        me.materials.append(mats(k))
    me.polygons.foreach_set("material_index", mi)
    me.update(calc_edges=True)
    R, off = phase
    uv = d["uv"]
    a = (uv[:, 1] - off) / R
    rc = np.stack([R * np.cos(a), R * np.sin(a), uv[:, 0]], -1).astype(np.float32)
    me.attributes.new("rc", "FLOAT_VECTOR", "POINT").data.foreach_set("vector", rc.ravel())
    for k, v in d["attrs"].items():
        me.attributes.new(k, "FLOAT", "POINT").data.foreach_set("value", v.astype(np.float32))
    me.polygons.foreach_set("use_smooth", np.ones(len(size), bool))
    me.set_sharp_from_angle(angle=math.radians(smooth_deg))
    if np.any(d["normals"]):
        me.normals_split_custom_set_from_vertices(d["normals"].astype(np.float32))
    return me


def build_road(surf, quality="draft", s_range=None, focus_s=None, ground=None, origin=(0, 0, 0), collection=None,
               materials=None, state="dry", barriers=True):
    """Create the objects and return {name: object}. On a loop segment s_range may run past 0 and length."""
    seg, sid = surf.seg, surf.seg.id
    col = collection or bpy.context.scene.collection
    org, phase, slug = np.asarray(origin, float), _phase(surf), tunnel.slug_of(seg.location)
    L = surf.length
    a0, a1 = s_range or (0.0, L)
    tiles = range(math.floor(a0 / L), math.ceil(a1 / L)) if seg.loop else [0]
    scale = max([float(t.get("lamp_scale", 1)) for t in seg.tunnels] or [1.0])
    over = materials or {}
    mats = lambda k: over.get(k) or material(k, slug, scale)
    out, protos, count = {}, {}, {}

    def place(name, me, M):
        ob = bpy.data.objects.new(name, me)
        ob.matrix_world = Matrix(M)
        col.objects.link(ob)
        out[ob.name] = ob
        return ob

    def world(M, k):
        M = (surf.c.matrix(k) if k else np.eye(4)) @ M
        M[:3, 3] -= org
        return M

    def shift(p):
        M = np.eye(4)
        M[:3, 3] = p
        return M

    def instances(inst, ks, tag):
        for p, Ms in inst.items():
            if p not in protos:
                lib = tunnel.prototypes(p.split("_", 1)[1] if p.startswith("TunnelLamp") else "strip_cool") if p.startswith("Tunnel") \
                    else rm.prototypes()
                protos[p] = to_mesh("W992_" + p, lib[p], (R0, 0.0), np.zeros(3), mats)
            for k in ks:
                for M in Ms:
                    count[p] = count.get(p, 0) + 1
                    place(f"W992_{sid}_{p}_{count[p]:04d}", protos[p], world(np.array(M), k))

    lay = {}
    for t in seg.tunnels:                                   # [(station, matrix)] per kind
        q = {k: v for k, v in tunnel.layout(surf, t).items() if v}
        lay[t["id"]] = {k: list(zip(surf.project(*np.array(v)[:, :2, 3].T)[0], v)) for k, v in q.items()}
    for a, b, lod in rm.chunks(surf, None if seg.loop else (a0, a1), None):
        ks = [k for k in tiles if (a + k * L) < a1 and (b + k * L) > a0] if seg.loop else [0]
        if not ks:
            continue
        if focus_s is not None:
            d = min(max(a + k * L - focus_s, focus_s - b - k * L, 0) for k in ks)
            lod = 0 if d < 25 else 1 if d < 150 else 2
        if quality == "draft":
            lod = max(lod, 0)
        c = rm.road_chunk(surf, a, b, lod)
        paint, extra, inst = rm.Mesh(), rm.Mesh(), {}
        gaps = [(s - rm.JOINT / 2, s + rm.JOINT / 2) for s in rm.joint_list(surf) if a < s < b] if lod < 2 else []
        rm.markings(surf, c["grid"], paint, gaps)
        rm.patches(surf, c["grid"], extra)
        if barriers:
            for q in seg.barriers:
                rm.barrier(surf, q, a, b, extra, inst, lod)
        rm.furniture(surf, a, b, inst)
        org0 = surf.point((a + b) / 2, 0.0)
        parts = dict(Road=c["road"], Paint=paint, Extra=extra, Drains=c["drains"], Joints=c["joints"])
        for t in seg.tunnels:
            if t["s0"] < b and t["s1"] > a and t["s1"] > t["s0"]:
                parts["Tunnel_" + t["id"]] = tunnel.tunnel_chunk(surf, t, a, b, lod)
                sp = tunnel.spec(surf, t)
                for key, p in (("lamps", "TunnelLamp_" + sp["lamp"]), ("reflectors", "TunnelReflector"), ("brackets", "TunnelBracket"),
                               ("rails", "TunnelRailArm"), ("fans", "TunnelFan")):
                    for s, M in lay[t["id"]].get(key, ()):
                        if a <= s + 1e-6 < b or (b == L and s > b - 1e-5 and not seg.loop):
                            inst.setdefault(p, []).append(M)
        for nm, me in parts.items():
            me = to_mesh(f"W992_{sid}_{nm}_{a:05.0f}", me, phase, org0, mats)
            if me:
                for k in ks:
                    place(f"{me.name}" + (f"_t{k}" if k else ""), me, world(shift(org0), k))
        instances(inst, ks, a)
    for i, q in enumerate(seg.bridges):
        ks = [k for k in tiles if q["s0"] + k * L < a1 and q["s1"] + k * L > a0]
        if ks:
            m, inst = rm.Mesh(), {}
            d = 0 if focus_s is None else max(q["s0"] - focus_s, focus_s - q["s1"], 0)
            road_bridge.bridge(surf, q, m, inst, ground, None, 0 if d < 60 else 1)
            org0 = surf.point((q["s0"] + q["s1"]) / 2, 0.0)
            me = to_mesh(f"W992_{sid}_Bridge_{i}", m, phase, org0, mats)
            for k in ks:
                place(me.name + (f"_t{k}" if k else ""), me, world(shift(org0), k))
            instances(inst, ks, i)
    set_state(state)
    return out
