"""Blender side of the road generator: materials and objects for roads, bridges and tunnels. See ROAD_API.md."""
import math
import os
import bpy
import numpy as np
from mathutils import Matrix
import road_mesh as rm
import road_bridge
import road_decals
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
    # a thin film breaks up: ruts shine, the coarse mix between them drains and stays dull
    soak = n.step(-.10, .62, n.add(n.mul(ragged, .8), n.mul(wear, .45), n.mul(wetness, .35)))
    coat = n.add(n.mul(damp, n.lerp(.06, .48, soak)), n.mul(film, .52))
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
                Coat_Weight=n.mul(coat, n.inv(sm)), Coat_Roughness=n.lerp(n.lerp(.46, .24, soak), .025, film), Coat_IOR=1.33,
                Coat_Normal=mixn.outputs[1], Specular_IOR_Level=.42)


# tone: binder albedo, stone brightness, stone exposure, stone size (m)
TONES = dict(AsphaltDark=(.030, .13, .50, .0085), AsphaltWorn=(.070, .25, .74, .0095), AsphaltCoarse=(.042, .27, .85, .0135),
             PatchAsphalt=(.028, .10, .42, .0075))
SHARED = (.034, .18, .60, .0095)
# place: overall gain, binder tint, two stone colours, dust colour, dust film on the open road 0..1. No road is blue: only its reflection is.
PLAIN = (1.0, (1.03, .97, .87), (1.14, .99, .82), (1.04, .99, .90), (.21, .18, .145), .10)
REGIONS = dict(
    amalfi=(1.0, (1.03, 0.955, 0.846), (1.26, 1.06, 0.81), (1.13, 1.01, 0.846), (0.309, 0.256, 0.184), .16),          # limestone chips
    miami=(1.12, (1.03, 0.955, 0.846), (1.29, 1.1, 0.846), (1.11, 1.01, 0.865), (0.33, 0.276, 0.198), .14),         # shell stone
    dubai=(.92, (1.03, 0.941, 0.81), (1.15, 0.955, 0.736), (1.03, 0.936, 0.81), (0.412, 0.295, 0.179), .34),            # sand film
    alps=(.95, (1.03, 0.97, 0.879), (1.06, 0.985, 0.874), (0.978, 0.946, 0.865), (0.247, 0.217, 0.175), .16),
    norway=(.86, (1.03, 0.97, 0.883), (1.15, 0.955, 0.828), (0.948, 0.916, 0.846), (0.196, 0.172, 0.138), .10),           # granite
    iceland=(.62, (1.03, 0.965, 0.874), (0.824, 0.749, 0.653), (0.639, 0.591, 0.529), (0.103, 0.0867, 0.0662), .20),          # basalt
    elysium=(1.0, (1.03, 0.955, 0.846), (1.15, 1.01, 0.81), (1.05, 0.985, 0.865), (0.247, 0.207, 0.143), .10),
    newyork=(.95, (1.03, 0.96, 0.865), (1.09, 0.965, 0.828), (0.989, 0.946, 0.874), (0.175, 0.153, 0.124), .10),
    nocturne=(.90, (1.03, 0.96, 0.865), (1.09, 0.965, 0.828), (0.989, 0.946, 0.874), (0.175, 0.153, 0.124), .08),
    tokyo=(.80, (1.03, 0.97, 0.883), (1.03, 0.965, 0.856), (0.927, 0.896, 0.828), (0.175, 0.158, 0.129), .06))


SCAN = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "cache", "ambientcg", "road_detail.png")   # road_fetch.py


def _scan(n, macro):
    """(stones 0..1 around .5, second reading, relief) from photographed asphalt: two copies swapped by a noise, or None without the file."""
    if not os.path.exists(SCAN):
        return None
    im = bpy.data.images.load(SCAN, check_existing=True)
    im.colorspace_settings.name = "Non-Color"
    sw, out = n.step(.47, .53, macro), []
    for k, off in ((1, (0, 0, 0)), (-1, (.37, .61, 0))):    # second copy mirrored and shifted; whole tiles per lap in both
        v = n.node("ShaderNodeVectorMath", operation="MULTIPLY_ADD")
        n.put(v.inputs[0], n.attr("tile", True))
        v.inputs[1].default_value, v.inputs[2].default_value = (k, 1, 0), off
        t = n.node("ShaderNodeTexImage", image=im)
        n.put(t.inputs[0], v.outputs[0])
        out.append(t.outputs[0])
    return n.split(n.mix(*out, sw))


def asphalt(name, tone, paint=None, patch=False, slug=""):
    m, n = _new(name)
    gain, warm, sa, sb, dustc, sand = REGIONS.get(slug, PLAIN)
    link = n.attr("link")
    open_ = n.inv(link)
    binder, bright, expo = [n.lerp(a, b, link) for a, b in zip(tone[:3], SHARED[:3])]
    wear, oil, dust = n.attr("wear"), n.attr("oil"), n.attr("dust")
    tar_a, crack_a, rub, tone_a = n.attr("tar"), n.attr("crack"), n.attr("rub"), n.attr("tone")      # from road_decals, 0 elsewhere
    cam = n.node("ShaderNodeCameraData").outputs[2]         # view distance: fade detail that is below a pixel
    near, mid = n.step(16.0, 3.0, cam), n.step(60.0, 10.0, cam)
    # variation that survives speed is long and wide: laid batches, wandering traffic, streaks from a hand to a metre across
    batch, macro = n.noise(1.0, 2.0, .5, n.rc(.028, .22)), n.noise(.8, 5.0, .66)
    lane = n.noise(1.0, 3.0, .60, n.rc(.055, 1.25))
    streak = n.noise(1.0, 3.0, .62, n.rc(.16, 6.5))
    c_ = lambda x: n.m("SUBTRACT", x, .5)
    track = n.step(.06, .72, n.add(wear, n.mul(c_(lane), .95), n.mul(c_(macro), .55), n.mul(c_(streak), .55)))
    track = n.mul(track, n.step(.02, .16, wear))
    scan = _scan(n, macro)
    tint = lambda f: n.mix(n.mix(sa, sb, f), (1.03, .98, .90), link)
    if scan:                                                # photographed stones carry the measured tone of this mix
        r1 = r2 = scan
        lum = n.lerp(scan[0], scan[1], n.step(.40, .62, batch))
        mean = n.add(n.mul(binder, .60), n.mul(bright, expo, .42))
        s1 = n.step(.52, .72, lum)
        s2 = scan[2]
        dev = n.m("POWER", n.m("MULTIPLY", lum, 2.0), n.lerp(2.0, 3.0, macro))
        col = n.gain(n.mix(warm, tint(lane), s1), n.mul(mean, dev))
    else:
        # aggregate: two stone sizes set in binder
        v1, v2 = n.voronoi(1 / tone[3]), n.voronoi(2.7 / tone[3])
        r1, r2 = n.split(v1.outputs["Color"]), n.split(v2.outputs["Color"])
        s1 = n.mul(n.step(.60, .40, v1.outputs["Distance"]), n.step(.30, .36, r1[2]))
        s2 = n.mul(n.step(.58, .36, v2.outputs["Distance"]), n.step(.35, .45, r2[2]))
        expose = n.m("MULTIPLY", expo, n.lerp(.62, 1.30, macro), clamp=True)
        val = n.mul(bright, n.lerp(.36, 1.55, n.m("POWER", r1[0], 1.6)))
        hue = tint(r1[1])
        col = n.mix(n.gain(warm, n.mul(binder, n.lerp(.7, 1.3, r2[1]))), n.gain((1, .98, .95), n.mul(bright, n.lerp(.25, 1.0, r2[0]))), n.mul(s2, expose, .75))
        col = n.mix(col, n.gain(hue, val), n.mul(s1, expose))
    col = n.gain(col, n.lerp(gain, 1.0, link))
    # slow variation, polished wheel tracks, oil between them, bleached and dusty rims
    col = n.gain(col, n.mul(n.lerp(.62, 1.38, batch), n.lerp(.70, 1.30, lane), n.lerp(.72, 1.28, macro), n.lerp(.64, 1.36, streak), n.add(1.0, tone_a)))
    col = n.gain(col, n.lerp(1.08, n.lerp(.50, .84, streak), track))
    col = n.gain(col, n.lerp(1.0, .56, n.mul(oil, n.step(.34, .62, n.add(n.mul(lane, .5), n.mul(macro, .5))))))
    col = n.mix(col, (1.045, .99, .90), track, "MULTIPLY")   # what is polished also mirrors the blue sky: keeps the sum neutral
    grit = n.noise(2.3, 4.0, .68)
    dirt = n.m("MULTIPLY", n.add(n.mul(dust, n.step(.25, .62, grit)), n.mul(sand, n.step(.40, .72, n.add(n.mul(lane, .6), n.mul(grit, .4))), n.inv(track), open_)),
               1.0, clamp=True)
    col = n.mix(col, n.gain(dustc, n.lerp(.6, 1.2, r2[1])), n.mul(dirt, .70))
    # rubber, sealed cracks, open cracks
    edge = n.noise(11.0, 3.0, .6)
    skid = n.mul(rub, n.lerp(.35, 1.25, streak), n.lerp(.7, 1.2, r2[0]))
    skid = n.m("MULTIPLY", skid, 1.0, clamp=True)
    col = n.gain(col, n.lerp(1.0, .26, skid))
    seal = n.step(.30, .44, n.add(tar_a, n.mul(c_(edge), .75)))
    seal = n.mul(seal, n.step(.0, .12, tar_a))
    crk = n.mul(n.step(.30, .60, n.add(crack_a, n.mul(c_(edge), 1.1))), n.step(.0, .15, crack_a))
    col = n.mix(col, n.gain((.021, .020, .019), n.lerp(.6, 2.4, macro)), n.mul(seal, .94))
    col = n.mix(col, (.011, .010, .009), n.mul(crk, .93))
    height = n.mul(scan[2], 1.7) if scan else n.add(n.mul(s1, n.lerp(.55, 1.0, r1[1])), n.mul(s2, .35), n.mul(n.noise(260, 1.0), .25))
    height = n.mul(height, n.lerp(1.0, .55, track), n.lerp(1.0, .15, seal))
    rough = n.add(n.lerp(.86, .73, track), n.mul(c_(macro), .16), n.mul(oil, -.10), n.mul(skid, -.12), n.mul(dirt, .18))
    rough = n.lerp(rough, n.lerp(.46, .74, edge), seal)
    shine = n.lerp(.40, .22, seal)
    kw = {}
    if paint:
        # worn first where tyres cross it, chipped over stones, greyed by rubber; the older line shows as a ghost where the new coat has gone
        lost = n.add(.09, n.mul(n.attr("paint_wear"), .42), n.mul(c_(edge), .85), n.mul(c_(grit), .95), n.mul(c_(lane), .55), n.mul(n.add(s1, n.mul(r1[1], .4)), .15))
        cover = n.mul(n.step(.62, .44, lost), n.inv(crk), n.inv(seal))
        ghost = n.mul(n.step(.88, .62, lost), .34)
        pc = n.gain(paint, n.mul(n.lerp(.66, 1.08, streak), n.lerp(.72, 1.12, macro), n.lerp(1.0, .62, wear)))
        pc = n.mix(pc, dustc, n.mul(dirt, .55))
        pc = n.gain(pc, n.lerp(1.0, .55, n.mul(track, n.step(.35, .7, lane))))
        cover = n.mul(n.m("MAXIMUM", cover, ghost), n.inv(seal))
        col = n.mix(col, pc, n.mul(cover, .97))
        height = n.add(n.mul(height, n.lerp(1.0, .55, cover)), n.mul(cover, .8))
        rough = n.lerp(rough, .55, cover)
        # glass beads return grazing lamp light: a soft lobe towards the lamp stands in for them
        kw = dict(Sheen_Weight=n.mul(cover, .35), Sheen_Roughness=.35, Sheen_Tint=(1, .98, .93))
    height = n.add(height, n.mul(n.noise(24, 2.0), .9), n.mul(seal, .9), n.mul(crk, -2.2), n.mul(macro, 2.6))
    normal = n.bump(height, n.mul(.0021, n.lerp(.35, 1.0, near)), n.lerp(.30, 1.0, mid))
    rough = n.m("ADD", rough, n.mul(n.inv(near), .04), clamp=True)
    w = _weather(n, col, rough, normal, n.attr("wet"), n.attr("plow"), wear, normal)
    # dust and binder tint the grazing reflection: photographs show a warm grey sheen under a blue sky, never a blue road
    w.update(Specular_IOR_Level=shine, Specular_Tint=n.mix((1.0, .90, .74), (1, 1, 1), n.m("MULTIPLY", n.nt.nodes["W992_wet"].outputs[0], 2.0, clamp=True)))
    n.out(**w, **kw)
    return m


def concrete(name, albedo=(.33, .32, .30), lining=False, ground=False, tile=None, slug=""):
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
        dust, wear, oil = n.attr("dust"), n.attr("wear"), n.attr("oil")
        dustc, sand = REGIONS.get(slug, PLAIN)[4:]
        lane, streak = n.noise(1.0, 3.0, .60, n.rc(.055, 1.25)), n.noise(1.0, 3.0, .62, n.rc(.16, 6.5))
        col = n.gain(col, n.mul(n.lerp(.74, 1.26, lane), n.lerp(.86, 1.14, streak), n.add(1.0, n.attr("tone"))))
        track = n.mul(n.step(.06, .72, n.add(wear, n.mul(n.m("SUBTRACT", lane, .5), .9))), n.step(.02, .16, wear))
        col = n.gain(col, n.mul(n.lerp(1.0, .66, track), n.lerp(1.0, .55, n.mul(oil, n.step(.36, .62, macro))), n.lerp(1.0, .30, n.mul(n.attr("rub"), n.lerp(.4, 1.2, streak)))))
        dirt = n.mul(n.add(n.mul(dust, .85), sand), n.step(.36, .66, n.add(n.mul(cloud, .5), n.mul(macro, .5))))
        col = n.mix(col, n.gain(dustc, n.lerp(.35, 1.1, pr[1])), n.m("MULTIPLY", dirt, .8, clamp=True))
        tar_a, crack_a = n.attr("tar"), n.attr("crack")
        seal = n.mul(n.step(.30, .44, n.add(tar_a, n.mul(n.m("SUBTRACT", cloud, .5), .5))), n.step(.0, .12, tar_a))
        crk = n.mul(n.step(.30, .60, n.add(crack_a, n.mul(n.m("SUBTRACT", cloud, .5), .8))), n.step(.0, .15, crack_a))
        col = n.mix(n.mix(col, (.026, .025, .024), n.mul(seal, .92)), (.016, .015, .013), n.mul(crk, .9))
        rough = n.lerp(n.lerp(rough, .62, track), .45, seal)
        n.out(**_weather(n, n.mix(col, (1.03, .985, .90), 1.0, "MULTIPLY"), rough, normal, n.attr("wet"), n.attr("plow"), wear, normal, .85), Specular_Tint=(1.0, .92, .80))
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
        return asphalt(full, TONES[name], patch=name == "PatchAsphalt", slug=slug)
    if name in ("PaintWhite", "PaintYellow"):
        return asphalt(full, TONES["AsphaltWorn"], paint=(.74, .73, .70) if name == "PaintWhite" else (.70, .42, .045), slug=slug)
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
                        ground=name != "Concrete", slug=slug)
    if name == "RoadConcrete":                              # carriageway slabs; walls and decks keep plain Concrete
        return concrete(full, (.37, .355, .325) if slug == "miami" else (.33, .32, .295), ground=True, slug=slug)
    if name.startswith("Lamp_"):
        c, e = LAMP_RGB[name[5:]]
        return simple(full, (.8, .8, .8), .3, emit=(c, e * lamp_scale))
    if name == "Steel":
        return steel(full)
    kw = dict(Bitumen=((.013, .013, .014), .42), Verge=((.115, .100, .070), .97), CastIron=((.075, .068, .062), .62, .55),
              Rubber=((.022, .022, .023), .66), Timber=((.17, .115, .070), .80), LampHousing=((.42, .43, .43), .46, .3),
              Pit=((.012, .012, .012), .9), PipeRed=((.33, .035, .025), .46),
              Reflector=((.80, .80, .80), .16), ReflectorAmber=((.75, .20, .02), .18))
    kw.update(Grit=(tuple(min(1.0, 1.25 * c) for c in REGIONS.get(slug, PLAIN)[4]), .9), Leaf=((.19, .105, .035), .75), Weed=((.085, .105, .032), .7))
    if name not in kw:
        raise KeyError(f"unknown road material {name!r}")
    a = kw[name]
    if name == "Verge":                                     # gravelly soil strip that locations can cover
        return simple(full, a[0], a[1], grain=.5, scale=28.0, bump=.02)
    if name in ("Grit", "Leaf", "Weed"):
        return simple(full, a[0], a[1], grain=.55, scale=9.0)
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
    lap = 2 * math.pi * R                                   # photographed detail: tiles of about 1.15 m, a whole number per lap
    tile = np.stack([uv[:, 0] / 1.15, (uv[:, 1] - off) * round(lap / 1.15) / lap, 0 * a], -1).astype(np.float32)
    me.attributes.new("tile", "FLOAT_VECTOR", "POINT").data.foreach_set("vector", tile.ravel())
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
        worn, litter = rm.Mesh(), rm.Mesh()
        road_decals.build(surf, c["grid"], worn, slug)
        road_decals.edges(surf, c["grid"], litter, slug)
        org0 = surf.point((a + b) / 2, 0.0)
        parts = dict(Road=c["road"], Paint=paint, Extra=extra, Drains=c["drains"], Joints=c["joints"], Wear=worn, Litter=litter)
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
