"""Surface materials of the Dubai set. Textures use object coordinates, so every copy of the lap is identical."""
import bpy

SAND = (.40, .31, .21)


class N:
    """Tiny node helper: sockets in, sockets out."""

    def __init__(self, name):
        self.m = bpy.data.materials.new("DXB_" + name); self.m.use_nodes = True
        self.t = self.m.node_tree; self.b = self.t.nodes["Principled BSDF"]
        self.co = self.n("ShaderNodeTexCoord").outputs["Object"]

    def n(self, kind, **kw):
        x = self.t.nodes.new(kind)
        for k, v in kw.items():
            setattr(x, k, v)
        return x

    def put(self, sock, v):
        if hasattr(v, "is_output"):
            self.t.links.new(v, sock)
        elif isinstance(v, (tuple, list)):
            sock.default_value = (*v, 1) if len(v) == 3 and len(sock.default_value) == 4 else v
        else:
            sock.default_value = v

    def math(self, op, a, b=0., c=0., clamp=False):
        x = self.n("ShaderNodeMath", operation=op, use_clamp=clamp)
        for s, v in zip(x.inputs, (a, b, c)):
            self.put(s, v)
        return x.outputs[0]

    def noise(self, scale, detail=4., rough=.55, stretch=(1, 1, 1), at=None):
        mp = self.n("ShaderNodeMapping"); self.put(mp.inputs[0], at or self.co); mp.inputs["Scale"].default_value = stretch
        x = self.n("ShaderNodeTexNoise"); self.put(x.inputs["Vector"], mp.outputs[0])
        x.inputs["Scale"].default_value, x.inputs["Detail"].default_value, x.inputs["Roughness"].default_value = scale, detail, rough
        return x.outputs["Fac"] if "Fac" in x.outputs else x.outputs[0]

    def ramp(self, v, a, b, lo=0., hi=1.):
        x = self.n("ShaderNodeMapRange", clamp=True, interpolation_type="SMOOTHSTEP")
        for s, q in zip(x.inputs, (v, a, b, lo, hi)):
            self.put(s, q)
        return x.outputs[0]

    def mix(self, f, a, b, mode="MIX"):
        x = self.n("ShaderNodeMix", data_type="RGBA", blend_type=mode)
        self.put(x.inputs[0], f); self.put(x.inputs[6], a); self.put(x.inputs[7], b)
        return x.outputs[2]

    def sep(self, v=None):
        x = self.n("ShaderNodeSeparateXYZ"); self.put(x.inputs[0], v or self.co)
        return x.outputs

    def line(self, v, pitch, w):
        """1 inside a joint of width w every pitch metres."""
        f = self.math("FRACT", self.math("DIVIDE", v, pitch))
        return self.math("LESS_THAN", self.math("MULTIPLY", f, pitch), w)

    def done(self, col, rough=.6, metal=0., height=None, dist=.01, strength=.6, emit=None, power=0., alpha=None):
        b = self.b; self.put(b.inputs["Base Color"], col); self.put(b.inputs["Roughness"], rough); self.put(b.inputs["Metallic"], metal)
        if height is not None:
            x = self.n("ShaderNodeBump"); x.inputs["Strength"].default_value, x.inputs["Distance"].default_value = strength, dist
            self.put(x.inputs["Height"], height); self.put(b.inputs["Normal"], x.outputs[0])
        if emit:
            self.put(b.inputs["Emission Color"], emit); self.put(b.inputs["Emission Strength"], power)
        if alpha is not None:
            self.put(b.inputs["Alpha"], alpha)
        return self.m


def concrete(name, col, joint=None, warm=.5):
    g = N(name)
    big, fine, streak = g.noise(.12, 5), g.noise(6., 5), g.noise(1.1, 4, .6, (1, 1, .06))
    c = g.mix(g.ramp(big, .3, .7), tuple(v * .8 for v in col), tuple(v * 1.12 for v in col))
    c = g.mix(g.math("MULTIPLY", g.ramp(streak, .52, .75), .45), c, (.13, .105, .08))
    c = g.mix(g.math("MULTIPLY", g.ramp(fine, .5, .8), .25), c, tuple(v * .6 for v in col))
    x, y, z = g.sep()[:3]
    c = g.mix(g.math("MULTIPLY", g.ramp(z, 1.4, 0.), warm), c, SAND)      # blown sand stains the foot
    h = fine
    if joint:
        j = g.math("MAXIMUM", g.line(y, joint, .025), g.line(x, joint, .025)); c = g.mix(g.math("MULTIPLY", j, .75), c, (.04, .035, .03)); h = g.math("SUBTRACT", fine, j)
    return g.done(c, .78, 0., h, .006)


def ground(name, a, b, tile=None, scale=.05, rough=.9):
    """Sand, planted gravel or paving with drifted sand on it."""
    g = N(name)
    big, mid, fine = g.noise(scale, 6), g.noise(.6, 5), g.noise(22., 4)
    c = g.mix(g.ramp(big, .35, .65), a, b)
    c = g.mix(g.math("MULTIPLY", g.ramp(fine, .4, .75), .3), c, tuple(v * .55 for v in a))
    h = g.math("ADD", g.math("MULTIPLY", mid, 1.5), fine)
    if tile:
        x, y, _ = g.sep()[:3]; j = g.math("MAXIMUM", g.line(x, tile, .02), g.line(y, tile, .02))
        c = g.mix(g.math("MULTIPLY", j, .6), c, (.08, .065, .05)); h = g.math("SUBTRACT", fine, j)
        c = g.mix(g.math("MULTIPLY", g.ramp(mid, .5, .72), .55), c, SAND)
        # single slabs differ in tone; replaced ones are paler; wide movement joints; gum, drips and scuffs where people walk
        fl = g.n("ShaderNodeVectorMath", operation="FLOOR"); mp = g.n("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (1 / tile, 1 / tile, 0); g.put(mp.inputs[0], g.co); g.put(fl.inputs[0], mp.outputs[0])
        cell = g.n("ShaderNodeTexWhiteNoise", noise_dimensions="2D"); g.put(cell.inputs["Vector"], fl.outputs[0]); r = cell.outputs["Value"]
        c = g.mix(g.math("MULTIPLY", g.ramp(r, .0, 1.), .34), c, (.20, .175, .14)); c = g.mix(g.math("MULTIPLY", g.math("GREATER_THAN", r, .965), .45), c, (.52, .48, .41))
        J = g.math("MAXIMUM", g.line(x, tile * 10, .035), g.line(y, tile * 10, .035)); c = g.mix(g.math("MULTIPLY", J, .8), c, (.05, .045, .04))
        vo = g.n("ShaderNodeTexVoronoi"); vo.inputs["Scale"].default_value = 2.3; g.put(vo.inputs["Vector"], g.co); sp = g.n("ShaderNodeSeparateColor"); g.put(sp.inputs[0], vo.outputs["Color"])
        gum = g.math("MULTIPLY", g.ramp(vo.outputs["Distance"], .06, .045), g.math("GREATER_THAN", sp.outputs[0], .45)); c = g.mix(g.math("MULTIPLY", gum, .55), c, (.055, .05, .045))
        spill = g.math("MULTIPLY", g.ramp(g.noise(.9, 6, .7), .53, .63), g.ramp(g.noise(.17, 3), .42, .58)); c = g.mix(g.math("MULTIPLY", spill, .55), c, (.10, .085, .068))
        rough = g.math("SUBTRACT", g.math("ADD", rough, g.math("MULTIPLY", g.ramp(big, .3, .7), .16)), g.math("MULTIPLY", spill, .22)); h = g.math("SUBTRACT", h, g.math("MULTIPLY", r, .35))
    return g.done(c, rough, 0., h, .012)


def metal(name, col, rough=.35, dirt=.3, brushed=False):
    g = N(name)
    d = g.noise(2.5, 5); br = g.noise(40., 2, .5, (1, 1, .02) if not brushed else (.03, .03, 1))
    c = g.mix(g.math("MULTIPLY", g.ramp(d, .45, .75), dirt), col, (.17, .13, .09))
    return g.done(c, g.math("ADD", g.math("MULTIPLY", br, .18), rough - .08), g.math("SUBTRACT", 1., g.math("MULTIPLY", g.ramp(d, .45, .75), dirt)))


def flat(name, col, rough=.5, metal=0., emit=None, power=0., alpha=None):
    g = N(name)
    return g.done(col, rough, metal, emit=emit, power=power, alpha=alpha)


def lit_bays(name="Warm"):
    """Station glazing with a hall behind it: bays of unequal light, bright ceiling, dark lower half with counters and people as broken shapes, mullions."""
    g = N(name); x, y, z = g.sep()[:3]; bay = g.math("FLOOR", g.math("DIVIDE", y, 2.4)); cell = g.n("ShaderNodeTexWhiteNoise", noise_dimensions="1D"); g.put(cell.inputs["W"], bay); r = cell.outputs["Value"]
    h = g.math("FRACT", g.math("DIVIDE", g.math("SUBTRACT", z, 11.6), 3.1)); top = g.ramp(h, .15, .95, .10, 1.); shapes = g.ramp(g.noise(1.5, 3, .5, (1, 1, .55)), .44, .60, .25, 1.)
    k = g.math("MULTIPLY", g.math("MULTIPLY", top, shapes), g.ramp(r, 0., 1., .25, 1.)); m = g.math("SUBTRACT", 1., g.math("MAXIMUM", g.line(y, 1.2, .07), g.line(z, 1.05, .06)))
    return g.done((.05, .055, .055), .08, emit=(1., .72, .44), power=g.math("MULTIPLY", g.math("MULTIPLY", k, m), .75))


def shell(name):
    """Overlapping brushed metal shingles of the station roof, in the roof's own UV (metres)."""
    g = N(name); uv = g.n("ShaderNodeTexCoord").outputs["UV"]
    u, v, _ = g.sep(uv)[:3]
    j = g.math("MAXIMUM", g.line(u, 2.4, .05), g.line(v, 1.2, .04)); br = g.noise(30., 2, .5, (1, .04, 1), uv)
    cell = g.n("ShaderNodeTexWhiteNoise", noise_dimensions="2D"); fl = g.n("ShaderNodeVectorMath", operation="FLOOR"); mp = g.n("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (1 / 2.4, 1 / 1.2, 1)
    g.put(mp.inputs[0], uv); g.put(fl.inputs[0], mp.outputs[0]); g.put(cell.inputs["Vector"], fl.outputs[0]); r = cell.outputs["Value"]
    c = g.mix(r, (.50, .42, .28), (.62, .53, .38)); c = g.mix(j, c, (.05, .04, .03))
    return g.done(c, g.math("ADD", g.math("MULTIPLY", r, .12), g.math("ADD", g.math("MULTIPLY", br, .1), .2)), 1., g.math("SUBTRACT", g.math("MULTIPLY", r, .3), j), .02)


def skins():
    """See place.wear(): thin layers on the asphalt. UV x runs 0..1 across the mark; y runs 0..1 along a skid (0.5 = no fade) or in metres along a gutter."""
    out = {}
    def start(name):
        g = N(name); return g, *g.sep(g.n("ShaderNodeTexCoord").outputs["UV"])[:2]
    side = lambda g, u, k: g.math("MULTIPLY", g.ramp(u, 0., k), g.ramp(u, 1., 1 - k))
    g, u, v = start("Skid"); grain = g.noise(14., 5, .7)
    out["Skid"] = g.done((.012, .011, .011), .52, alpha=g.math("MULTIPLY", g.math("MULTIPLY", side(g, u, .22), side(g, v, .3)), g.ramp(grain, .30, .75, .06, .40)))
    g, u, v = start("Tar"); out["Tar"] = g.done((.013, .0125, .0125), .34, alpha=g.math("MULTIPLY", side(g, u, .12), g.ramp(g.noise(3., 5, .65), .32, .46, .1, .95)))
    g, u, v = start("Refill"); f = g.noise(60., 4); c = g.mix(f, (.022, .021, .021), (.058, .055, .051)); c = g.mix(g.math("MULTIPLY", g.ramp(g.noise(.8, 5), .45, .75), .45), c, (.11, .09, .066))
    out["Refill"] = g.done(c, .66, height=f, dist=.002, alpha=.82)
    g, u, v = start("Gutter"); drift = g.math("ADD", g.ramp(u, .15, 1., 0., .62), g.math("MULTIPLY", g.math("SUBTRACT", g.noise(.42, 6, .62), .5), 1.7))
    fine = g.noise(26., 4); out["Gutter"] = g.done(g.mix(fine, (.31, .235, .155), (.43, .335, .23)), .95, height=fine, dist=.004, alpha=g.math("MULTIPLY", g.math("MULTIPLY", g.ramp(drift, .30, .78), g.ramp(u, 0., .2)), g.ramp(fine, .25, .5, .55, .95)))
    return out


def ribbons():
    """Wind-blown sand crossing the asphalt: a skin just above the road, moved by the value node 'phase' (0..1 = one loop)."""
    g = N("SandRibbon"); uv = g.n("ShaderNodeTexCoord").outputs["UV"]
    import math
    ph = g.n("ShaderNodeValue"); ph.name = "phase"; a = g.math("MULTIPLY", ph.outputs[0], 2 * math.pi)
    u, v, _ = g.sep(uv)[:3]
    def layer(sx, sy, r, turn, w):
        cv = g.n("ShaderNodeCombineXYZ"); drift = g.math("MULTIPLY", ph.outputs[0], turn)
        # one lap of the road is a circle, so both the lap and the loop close exactly
        t = g.math("MULTIPLY", g.math("ADD", v, 0.), 2 * math.pi / 1200.)
        t = g.math("ADD", t, g.math("MULTIPLY", drift, 2 * math.pi)); R = 1200 * sy / (2 * math.pi)
        g.put(cv.inputs[0], g.math("MULTIPLY", g.math("COSINE", t), R)); g.put(cv.inputs[1], g.math("MULTIPLY", g.math("SINE", t), R)); g.put(cv.inputs[2], g.math("MULTIPLY", u, sx))
        x = g.n("ShaderNodeTexNoise", noise_dimensions="4D"); g.put(x.inputs["Vector"], cv.outputs[0]); g.put(x.inputs["W"], g.math("MULTIPLY", g.math("SINE", a), r)); x.inputs["Scale"].default_value = 1.
        x.inputs["Detail"].default_value = 5.; x.inputs["Roughness"].default_value = .6; x.inputs["Distortion"].default_value = .6
        return x.outputs[0]
    A, B = layer(.9, .06, .3, 1., 0), layer(.12, .02, .1, 0., 0)
    f = g.math("MULTIPLY", g.ramp(A, .50, .66), g.ramp(B, .42, .60))
    edge = g.math("MULTIPLY", g.ramp(u, 0., 1.2), g.ramp(u, 21., 19.8))
    edge = g.math("MULTIPLY", edge, g.math("SUBTRACT", 1., g.math("MULTIPLY", g.ramp(v, 398., 428.), g.ramp(v, 632., 604.))))      # the wind drops under the roof
    return g.done((.46, .35, .23), 1., 0., alpha=g.math("MULTIPLY", g.math("MULTIPLY", f, edge), .7))


def build():
    m = dict(Concrete=concrete("Concrete", (.40, .365, .305)), Deck=concrete("Deck", (.45, .42, .36), 4.), Wall=concrete("Wall", (.44, .39, .31), 4.), Panel=concrete("Panel", (.52, .46, .36), 2.4),
             Sand=ground("Sand", (.36, .275, .18), (.45, .35, .24)), Gravel=ground("Gravel", (.27, .215, .15), (.36, .29, .20), scale=.3),
             Paving=ground("Paving", (.36, .32, .26), (.42, .38, .31), tile=.6, rough=.62), Service=ground("Service", (.055, .050, .044), (.075, .068, .058), scale=.2, rough=.6),
             Kerb=concrete("Kerb", (.42, .39, .33), .9), Steel=metal("Steel", (.52, .53, .54), .38), Alu=metal("Alu", (.60, .60, .60), .28, .12, True), Dark=metal("Dark", (.06, .06, .065), .45, .15),
             Shell=shell("Shell"), Glass=flat("Glass", (.07, .10, .11), .04, .0), Lamp=flat("Lamp", (.8, .8, .8), .4, emit=(1., .80, .56), power=9.), Warm=lit_bays(),
             Line=flat("Line", (.7, .6, .45), .6, emit=(1., .70, .38), power=3.5), Red=flat("Red", (.3, .01, .01), .4, emit=(1., .03, .015), power=14.),
             SignGreen=flat("SignGreen", (.004, .105, .045), .38), SignBlue=flat("SignBlue", (.008, .06, .24), .38), SignWhite=flat("SignWhite", (.68, .68, .66), .4, emit=(1, 1, 1), power=.10), Ribbon=ribbons(), Stone=concrete("Stone", (.58, .52, .42), 1.2, .25), Go=flat("Go", (.02, .3, .08), .4, emit=(.05, 1., .28), power=7.), Black=flat("Black", (.012, .012, .013), .45),
             Yellow=flat("Yellow", (.60, .36, .02), .5), Frost=flat("Frost", (.55, .60, .60), .35, emit=(1., .93, .82), power=.8))
    m.update(Window=flat("Window", (.10, .10, .10), .06, emit=(1., .82, .60), power=.85), Stripe=flat("Stripe", (.03, .16, .24), .3), HeadLamp=flat("HeadLamp", (.8, .8, .8), .3, emit=(.95, .97, 1.), power=60.))
    m.update(skins(), Cabinet=metal("Cabinet", (.33, .345, .32), .52, .5))
    b = m["Glass"].node_tree.nodes["Principled BSDF"]; b.inputs["IOR"].default_value = 2.1
    return m


def polish(names, gain=.62):
    """Traffic-polished dry asphalt: at the low angle of the chase camera it mirrors sky and towers as long soft streaks."""
    for name in names:
        m = bpy.data.materials.get(name)
        for b in ([n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"] if m else ()):
            r, t = b.inputs["Roughness"], m.node_tree
            if r.links:
                x = t.nodes.new("ShaderNodeMath"); x.operation = "MULTIPLY"; x.inputs[1].default_value = gain
                src = r.links[0].from_socket; t.links.new(src, x.inputs[0]); t.links.new(x.outputs[0], r)
            else:
                r.default_value *= gain
            b.inputs["Specular IOR Level"].default_value = 1.
        for n in m.node_tree.nodes if m else ():                    # stones worn flat: less scatter in the mirror direction
            if n.type == "BUMP":
                k = n.inputs["Strength"]
                if not k.links:
                    k.default_value *= .4
