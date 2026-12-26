"""Original supercars for Project 992 (Blender side). See World/SUPERCARS_API.md.

    import supercars
    root, pose = supercars.build("wedge", colour="orange", finish="wet", lamps="night")
    pose(distance=12.5, steer=0.05, wing=0.0, brake=1, frame=10)

Meshes and materials are shared by every car of the same design and LOD; colour, finish and lamp state are
per-object custom properties read by the shaders, so instances differ without copying data.
"""
import os, sys, json, math
import numpy as np
import bpy
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import supercars_geo as G
import supercars_designs as D
import supercars_damage as DM

DESIGNS = tuple(D.DESIGNS)
# linear RGB, metallic share
COLOURS = dict(red=((.50, .010, .010), .0), yellow=((.80, .50, .02), .0), orange=((.85, .20, .015), .35), lime=((.30, .60, .03), .2),
               green=((.015, .13, .05), .5), navy=((.008, .04, .22), .6), sky=((.10, .32, .58), .5), silver=((.52, .54, .57), .9),
               graphite=((.05, .055, .06), .8), white=((.78, .78, .76), .1), black=((.006, .006, .008), .3), purple=((.14, .015, .28), .6),
               gold=((.58, .40, .10), .9), burgundy=((.16, .008, .025), .5), cream=((.70, .62, .42), .0))
FINISHES = dict(clean=(0., 0., 0.), wet=(1., 0., 0.), dusty=(0., 1., 0.), dirty=(0., .15, 1.), wetdirty=(1., 0., .7))   # (wet, dust, road dirt)
PAINTS = dict(gloss=(0., 0.), satin=(1., 0.), carbon=(0., 1.))        # (satin, exposed carbon)
LAMPS = dict(off={}, day=dict(drl=1.), night=dict(drl=.5, head=1., tail=1.))
CHANNELS = ("head", "drl", "tail", "brake", "turn_l", "turn_r", "reverse")
STYLE = dict(  # colour choices by seed, caliper/helmet accent, cabin trim, stripe colour, lamp colour
    wedge=dict(colours=("orange", "lime", "white", "purple", "red"), accent=(.75, .45, .02), interior=(.02, .02, .022)),
    gt=dict(colours=("navy", "silver", "burgundy", "green", "graphite"), accent=(.45, .01, .01), interior=(.22, .10, .04)),
    roadster=dict(colours=("red", "sky", "yellow", "white", "silver"), accent=(.02, .02, .02), interior=(.30, .16, .07)),
    hyper=dict(colours=("graphite", "gold", "purple", "sky", "white"), accent=(.8, .22, .02), interior=(.02, .02, .022)),
    cruiser=dict(colours=("red", "sky", "white", "green", "navy"), accent=(.55, .5, .4), interior=(.05, .04, .035)),
    tourer=dict(colours=("white", "silver", "navy", "burgundy", "graphite"), accent=(.6, .6, .6), interior=(.05, .035, .025)),
    classic=dict(colours=("navy", "red", "green", "white", "yellow"), accent=(.6, .6, .6), interior=(.03, .03, .03),
                 paint2=(.78, .78, .74), lampcol=(1., .62, .08)))
_META = {}


def blink(t, hz=1.5):
    return 1. if (t * hz) % 1. < .5 else 0.


# --- materials ---------------------------------------------------------------------------------------------------
class _NT:
    def __init__(self, mat):
        try:
            mat.use_nodes = True
        except Exception:
            pass
        self.t = mat.node_tree
        self.t.nodes.clear()
        self._w = None

    def set(self, sock, v):
        if isinstance(v, bpy.types.NodeSocket):
            self.t.links.new(v, sock)
        elif v is not None:
            if sock.type == "RGBA" and len(v) == 3:
                v = (*v, 1.)
            sock.default_value = v

    def node(self, kind, props=None, **ins):
        n = self.t.nodes.new(kind)
        for k, v in (props or {}).items():
            setattr(n, k, v)
        for k, v in ins.items():
            self.set(n.inputs[k.replace("_", " ")], v)
        return n

    def math(self, op, a, b=None, c=None, clamp=False):
        n = self.t.nodes.new("ShaderNodeMath")
        n.operation, n.use_clamp = op, clamp
        for i, v in enumerate((a, b, c)):
            self.set(n.inputs[i], v)
        return n.outputs[0]

    def lerp(self, f, a, b):
        return self.math("ADD", self.math("MULTIPLY", self.math("SUBTRACT", 1., f), a), self.math("MULTIPLY", f, b))

    def mixc(self, f, a, b):
        n = self.t.nodes.new("ShaderNodeMix")
        n.data_type = "RGBA"
        self.set(n.inputs[0], f), self.set(n.inputs[6], a), self.set(n.inputs[7], b)
        return n.outputs[2]

    def attr(self, name, out="Fac"):
        n = self.t.nodes.new("ShaderNodeAttribute")
        n.attribute_type, n.attribute_name = "OBJECT", name
        return n.outputs[out]

    def ramp(self, x, a, b):
        n = self.t.nodes.new("ShaderNodeMapRange")
        n.interpolation_type = "SMOOTHSTEP"
        self.set(n.inputs[0], x), self.set(n.inputs[1], a), self.set(n.inputs[2], b)
        return n.outputs[0]

    def xyz(self, v):
        return self.node("ShaderNodeSeparateXYZ", Vector=v).outputs

    def out(self, sh):
        self.t.links.new(sh, self.t.nodes.new("ShaderNodeOutputMaterial").inputs[0])

    def obj(self):
        return self.t.nodes.new("ShaderNodeTexCoord").outputs["Object"]

    def weather(self):
        """(film share, wet, bead normal, geometry, film colour). Dust settles on upward faces; road dirt is thrown up behind
        the wheels, along the sills and over the tail; rain stands as beads on top and runs down the sides."""
        if self._w:
            return self._w
        geo = self.t.nodes.new("ShaderNodeNewGeometry")
        o = self.obj()
        p, M, A = self.xyz(o), self.math, self.attr
        nz = self.xyz(self.t.nodes.new("ShaderNodeTexCoord").outputs["Normal"])[2]
        up = self.ramp(nz, -.3, .9)
        low = M("SUBTRACT", 1., self.ramp(p[2], .10, .62))
        n1 = self.node("ShaderNodeTexNoise", Vector=o, Scale=2.3, Detail=6.).outputs[0]
        st = self.node("ShaderNodeTexNoise", Vector=self.node("ShaderNodeVectorMath", props=dict(operation="MULTIPLY"), Vector=o).outputs[0], Scale=6., Detail=5.)
        st.inputs["Vector"].links[0].from_node.inputs[1].default_value = (3., .5, 2.2)
        fine = self.node("ShaderNodeTexNoise", Vector=o, Scale=170., Detail=3.).outputs[0]
        dust = M("MULTIPLY", M("MULTIPLY", A("dust"), M("ADD", M("ADD", .05, M("MULTIPLY", up, .34)), M("MULTIPLY", low, .42))), M("ADD", .55, n1), clamp=True)

        def spray(y0):      # fan behind one axle
            b = M("SUBTRACT", y0, p[1])
            return M("MULTIPLY", self.ramp(b, .15, .42), M("SUBTRACT", 1., self.ramp(b, .5, 1.5)))
        tailf = M("SUBTRACT", 1., self.ramp(p[1], -.85, -.35))
        lowb = M("SUBTRACT", 1., self.ramp(p[2], .16, .80))
        k = M("ADD", M("MULTIPLY", lowb, M("ADD", .45, M("MULTIPLY", M("MAXIMUM", spray(A("wb")), spray(0.)), .75))), M("MULTIPLY", tailf, .40))
        dirt = M("MULTIPLY", M("MULTIPLY", M("MULTIPLY", k, M("ADD", .62, M("MULTIPLY", self.ramp(st.outputs[0], .25, .78), .55))), M("ADD", .80, M("MULTIPLY", fine, .35))), A("dirt"), clamp=True)
        dirt = M("MULTIPLY", dirt, .88)
        film = M("MAXIMUM", dust, dirt)
        fcol = self.mixc(self.ramp(M("SUBTRACT", dirt, dust), -.05, .05), (.30, .245, .18), (.085, .074, .060))
        wet = A("wet")
        beads = 0.
        for sc, a, b in ((150., .16, .40), (330., .14, .38)):
            v = self.node("ShaderNodeTexVoronoi", Vector=o, Scale=sc).outputs["Distance"]
            beads = M("ADD", beads, M("MULTIPLY", M("SUBTRACT", 1., self.ramp(v, a, b)), .6 if sc < 200 else .35))
        run = self.node("ShaderNodeVectorMath", props=dict(operation="MULTIPLY"), Vector=o)
        run.inputs[1].default_value = (1., 1., .07)
        rv = self.node("ShaderNodeTexVoronoi", Vector=run.outputs[0], Scale=60.).outputs["Distance"]
        runs = M("MULTIPLY", M("SUBTRACT", 1., self.ramp(rv, .05, .22)), .5)
        n2 = self.node("ShaderNodeTexNoise", Vector=o, Scale=7., Detail=3.).outputs[0]
        h = self.lerp(self.ramp(nz, .15, .55), runs, M("MULTIPLY", beads, self.ramp(n2, .34, .52)))
        bump = self.node("ShaderNodeBump", Strength=M("MULTIPLY", wet, .75), Distance=.0016, Height=h).outputs[0]
        self._w = (film, wet, bump, geo, fcol)
        return self._w

    def surf(self, col, rough, metal=0., coat=0., dusty=1., back=False, flake=False, emit=None, strength=0.):
        dust, wet, bump, geo, fcol = self.weather()
        d = self.math("MULTIPLY", dust, dusty, clamp=True)
        base = self.mixc(d, col, fcol)
        r = self.math("SUBTRACT", self.lerp(d, rough, .88), self.math("MULTIPLY", wet, self.math("MULTIPLY", rough, .45)), clamp=True)
        kw = dict(Base_Color=base, Roughness=r, Metallic=self.math("MULTIPLY", metal, self.math("SUBTRACT", 1., d)),
                  Coat_Weight=self.math("MULTIPLY", coat, self.math("SUBTRACT", 1., self.math("MULTIPLY", d, .92))) if coat != 0. else 0.,
                  Coat_Roughness=.025, Normal=bump)
        if coat != 0.:
            kw["Coat_Normal"] = bump
        if flake:
            fl = self.node("ShaderNodeTexNoise", Vector=self.obj(), Scale=2600., Detail=1.).outputs[0]
            kw["Normal"] = self.node("ShaderNodeBump", Strength=self.math("MULTIPLY", metal, .06), Distance=.0002, Height=fl).outputs[0]
        if emit is not None:
            kw.update(Emission_Color=emit, Emission_Strength=strength)
        sh = self.node("ShaderNodeBsdfPrincipled", **kw).outputs[0]
        if back:  # inside of the shell, seen through the glass
            dark = self.node("ShaderNodeBsdfPrincipled", Base_Color=(.012, .012, .012), Roughness=.9).outputs[0]
            mix = self.t.nodes.new("ShaderNodeMixShader")
            self.t.links.new(geo.outputs["Backfacing"], mix.inputs[0])
            self.t.links.new(sh, mix.inputs[1])
            self.t.links.new(dark, mix.inputs[2])
            sh = mix.outputs[0]
        self.out(sh)

    def glass(self, trans, tint=(.004, .005, .005)):
        dust, wet, bump, geo, fcol = self.weather()
        fr = self.node("ShaderNodeFresnel", IOR=1.5).outputs[0]
        alpha = self.math("ADD", self.math("ADD", 1. - trans, self.math("MULTIPLY", fr, trans)), self.math("MULTIPLY", dust, .45), clamp=True)
        self.out(self.node("ShaderNodeBsdfPrincipled", Base_Color=self.mixc(dust, tint, fcol),
                           Roughness=self.math("MULTIPLY", dust, .7), Alpha=alpha, Normal=bump).outputs[0])

    def twill(self, s=.0055):
        """2x2 twill carbon: tows running two ways, each brighter where it lies across the view."""
        p, M = self.xyz(self.obj()), self.math
        n = self.xyz(self.t.nodes.new("ShaderNodeTexCoord").outputs["Normal"])
        side = M("GREATER_THAN", M("ABSOLUTE", n[0]), .62)
        end = M("GREATER_THAN", M("ABSOLUTE", n[1]), .62)
        a = M("FLOOR", M("DIVIDE", self.lerp(side, p[0], p[1]), s))
        b = M("FLOOR", M("DIVIDE", self.lerp(M("MAXIMUM", side, end), p[1], p[2]), s))
        t = M("LESS_THAN", M("FLOORED_MODULO", M("ADD", a, b), 4.), 2.)
        return self.mixc(t, (.011, .011, .012), (.025, .025, .027))

    def side_turn(self):
        right = self.math("GREATER_THAN", self.xyz(self.obj())[0], 0.)
        return self.lerp(right, self.attr("turn_l"), self.attr("turn_r"))


def _plates():
    """Atlas of eight generic registration plates (rounded block characters, no real format)."""
    if "SC_Plates" in bpy.data.images:
        return bpy.data.images["SC_Plates"]
    font = {"0": "0E11131519110E", "1": "040C040404040E", "2": "0E11010204081F", "3": "1F02040201110E", "4": "02060A121F0202",
            "5": "1F101E0101110E", "6": "0608101E11110E", "7": "1F010204080808", "8": "0E11110E11110E", "9": "0E11110F01020C",
            "A": "0E11111F111111", "B": "1E11111E11111E", "C": "0E11101010110E", "D": "1C12111111121C", "E": "1F10101E10101F",
            "F": "1F10101E101010", "H": "1111111F111111", "K": "11121418141211", "L": "1010101010101F", "M": "111B1515111111",
            "N": "11191513111111", "P": "1E11111E101010", "R": "1E11111E141211", "S": "0F10100E01011E", "T": "1F040404040404",
            "V": "11111111110A04", "X": "11110A040A1111", "Z": "1F01020408101F"}
    rng = np.random.RandomState(992)
    L, Dg = "ABCDEFHKLMNPRSTVXZ", "0123456789"
    W, H, rows = 512, 112, 8
    img = np.ones((rows * H, W))
    for r in range(rows):
        txt = "".join(rng.choice(list(L), 2)) + " " + "".join(rng.choice(list(Dg), 3)) + " " + "".join(rng.choice(list(L), 2))
        cell = 8
        x0 = (W - (len(txt) * 6 - 1) * cell) // 2
        pl = np.zeros((H, W))
        for i, ch in enumerate(txt):
            if ch == " ":
                continue
            for ry in range(7):
                bits = int(font[ch][2 * ry:2 * ry + 2], 16)
                for cx in range(5):
                    if bits >> (4 - cx) & 1:
                        yy, xx = 28 + ry * cell, x0 + (i * 6 + cx) * cell
                        pl[yy:yy + cell, xx:xx + cell] = 1.
        for ax in (0, 1):  # soften, then threshold: rounded strokes
            k = np.ones(5) / 5.
            pl = np.apply_along_axis(lambda v: np.convolve(v, k, mode="same"), ax, pl)
        pl = np.clip((pl - .42) / .16, 0, 1)
        pl[:3] = pl[-3:] = 1.
        pl[:, :3] = pl[:, -3:] = 1.
        img[r * H:(r + 1) * H] = 1. - pl[::-1]
    im = bpy.data.images.new("SC_Plates", W, rows * H)
    rgba = np.repeat(img[:, :, None], 4, 2).astype(np.float32)
    rgba[..., :3] = .03 + .77 * rgba[..., :3]
    rgba[..., 3] = 1.
    im.pixels.foreach_set(rgba.ravel())
    im.pack()
    return im


def material(name):
    key = "SC_" + name
    if key in bpy.data.materials:
        return bpy.data.materials[key]
    mat = bpy.data.materials.new(key)
    nt = _NT(mat)
    A = nt.attr
    plain = dict(TrimBlack=((.012, .012, .013), .42), Gap=((.002, .002, .002), 1.), Underbody=((.008, .008, .008), .9),
                 Tyre=((.016, .016, .017), .80), Skin=((.50, .30, .22), .6), Suit=((.02, .02, .025), .85), Glove=((.015, .015, .015), .7),
                 Cap=((.03, .03, .035), .8), ExhaustInner=((.004, .004, .004), .9), Roundel=((.78, .78, .75), .35), RoundelNum=((.01, .01, .01), .4),
                 GlassFrit=((.004, .004, .005), .06), TrimGloss=((.006, .006, .007), .10), Marker=((.10, .045, .004), .1), Hair=((.02, .014, .010), .7), Visor=((.01, .01, .012), .05),
                 Vinyl=((.52, .47, .38), .48), Vinyl2=((.22, .03, .025), .45), Whitewall=((.60, .59, .55), .7), Shirt=((.50, .49, .46), .85), Shirt2=((.10, .19, .27), .85))
    metal = dict(Chrome=((.90, .90, .90), .06, 0.), Rim=((.58, .58, .60), .26, .5), RimDark=((.035, .035, .04), .32, .5),
                 Disc=((.42, .41, .40), .34, 0.), Exhaust=((.62, .55, .46), .22, 0.), LampHousing=((.42, .42, .44), .30, 0.))
    if name in ("Paint", "Paint2"):
        # colour, with metallic flop (darker at grazing angles), satin and exposed-carbon variants, scraped to primer where hit
        col = A("paint" if name == "Paint" else "paint2", "Color")
        mt = A("metal") if name == "Paint" else 0.
        face = nt.node("ShaderNodeLayerWeight", Blend=.35).outputs["Facing"]
        dark = nt.node("ShaderNodeHueSaturation", Value=.42, Saturation=1.1, Color=col).outputs[0]
        col = nt.mixc(nt.math("MULTIPLY", nt.ramp(face, .15, .95), nt.math("MULTIPLY", mt, .85)), col, dark)
        cb = A("carbon")
        col, mt = nt.mixc(cb, col, nt.twill()), nt.lerp(cb, mt, .25)
        sat = A("satin")
        sc = nt.t.nodes.new("ShaderNodeAttribute")
        sc.attribute_name = "scuff"
        mp = nt.node("ShaderNodeVectorMath", props=dict(operation="MULTIPLY"), Vector=nt.obj())
        mp.inputs[1].default_value = (3., 1.1, 60.)
        sn = nt.node("ShaderNodeTexNoise", Vector=mp.outputs[0], Scale=2.4, Detail=9.).outputs[0]
        hurt = nt.math("GREATER_THAN", nt.math("ADD", sc.outputs["Fac"], nt.math("MULTIPLY", nt.math("SUBTRACT", sn, .5), 1.8)), .82)
        raw = nt.mixc(nt.ramp(sn, .52, .70), (.045, .045, .047), (.26, .26, .27))
        rough = nt.lerp(hurt, nt.lerp(sat, nt.lerp(mt, .42, .30), .40), .55)
        clear = nt.math("MULTIPLY", nt.math("SUBTRACT", 1., nt.math("MULTIPLY", sat, .93)), nt.math("SUBTRACT", 1., hurt))
        nt.surf(nt.mixc(hurt, col, raw), rough, mt, clear, back=True, flake=True)
    elif name == "Carbon":
        nt.surf(nt.twill(), .30, .25, 1., back=True)
    elif name in plain:
        c, r = plain[name]
        nt.surf(c, r, coat=1. if name in ("GlassFrit", "TrimGloss", "Visor", "Roundel") else 0., dusty=.55 if name == "Tyre" else 1.)
    elif name in metal:
        c, r, ct = metal[name]
        nt.surf(c, r, 1., ct, dusty=.35 if name in ("Rim", "RimDark", "Disc") else 1.)
    elif name == "Caliper":
        nt.surf(A("accent", "Color"), .3, 0., 1., dusty=.35)
    elif name == "Accent":
        nt.surf(A("accent", "Color"), .28, .85, .5, dusty=.35)
    elif name == "DiscCarbon":
        nt.surf((.10, .10, .105), .38, .6, dusty=.35)
    elif name == "Screen":
        nt.surf((.004, .005, .006), .08, emit=(.35, .6, .9), strength=nt.math("MULTIPLY", A("tail"), .10))
    elif name == "Helmet":
        nt.surf(A("accent", "Color"), .2, 0., 1.)
    elif name in ("Interior", "Seat"):
        c = A("interior", "Color")
        nt.surf(nt.mixc(.5, c, (.01, .01, .01)) if name == "Interior" else c, .62)
    elif name == "Grille":
        # expanded-metal mesh: hexagonal cells in the plane across the car, dark duct seen through the holes
        o = nt.xyz(nt.obj())
        u, v = nt.math("DIVIDE", o[0], .0165), nt.math("DIVIDE", o[2], .0125)

        def hexa(du, dv):
            a = nt.math("ABSOLUTE", nt.math("SUBTRACT", nt.math("FLOORED_MODULO", nt.math("ADD", u, du), 1.), .5))
            b = nt.math("ABSOLUTE", nt.math("SUBTRACT", nt.math("FLOORED_MODULO", nt.math("ADD", v, dv), 1.732), .866))
            return nt.math("MAXIMUM", a, nt.math("ADD", nt.math("MULTIPLY", a, .5), nt.math("MULTIPLY", b, .866)))
        cell = nt.math("MINIMUM", hexa(0., 0.), hexa(.5, .866))
        bar = nt.ramp(cell, .36, .43)
        nt.surf(nt.mixc(bar, (.0012, .0012, .0012), (.045, .045, .048)), .36, nt.math("MULTIPLY", bar, .5))
    elif name == "Glass":
        nt.glass(.66)
    elif name == "LampLens":
        nt.glass(.93, (.02, .02, .02))
    elif name == "LensCracked":
        e = nt.node("ShaderNodeTexVoronoi", props=dict(feature="DISTANCE_TO_EDGE"), Vector=nt.node("ShaderNodeVectorMath", props=dict(operation="ADD"), Vector=nt.obj()).outputs[0], Scale=17., Randomness=1.).outputs["Distance"]
        ck = nt.math("SUBTRACT", 1., nt.ramp(e, .004, .022))
        nt.out(nt.node("ShaderNodeBsdfPrincipled", Base_Color=nt.mixc(ck, (.03, .03, .03), (.75, .78, .80)), Roughness=nt.lerp(ck, .06, .5),
                       Alpha=nt.math("ADD", .28, nt.math("MULTIPLY", ck, .6))).outputs[0])
    elif name == "HeadEmit":
        lc = A("lampcol", "Color")
        nt.surf(nt.mixc(.55, (.85, .85, .85), lc), .12, .7, 1., emit=lc, strength=nt.math("MULTIPLY", A("head"), 110.))
    elif name == "DRLEmit":
        tn = nt.side_turn()
        st = nt.math("MAXIMUM", nt.math("MULTIPLY", nt.math("MULTIPLY", A("drl"), nt.math("SUBTRACT", 1., tn)), 11.), nt.math("MULTIPLY", tn, 24.))
        nt.surf((.75, .75, .75), .3, emit=nt.mixc(tn, (1., .97, .92), (1., .42, .02)), strength=st)
    elif name == "TailLens":
        z = nt.xyz(nt.obj())[2]
        pat = nt.math("ADD", .65, nt.math("MULTIPLY", nt.math("SINE", nt.math("MULTIPLY", z, 900.)), .35))
        st = nt.math("MULTIPLY", nt.math("ADD", nt.math("MULTIPLY", A("tail"), 2.4), nt.math("MULTIPLY", A("brake"), 7.)), pat)
        nt.surf((.16, .004, .004), .08, coat=1., emit=(1., .012, .004), strength=st)
    elif name == "BrakeEmit":
        nt.surf((.16, .004, .004), .08, coat=1., emit=(1., .012, .004), strength=nt.math("MULTIPLY", A("brake"), 9.))
    elif name == "TurnLens":
        nt.surf((.45, .16, .01), .08, coat=1., emit=(1., .36, .01), strength=nt.math("MULTIPLY", nt.side_turn(), 20.))
    elif name == "ReverseLens":
        nt.surf((.6, .6, .6), .08, coat=1., emit=(1., 1., 1.), strength=nt.math("MULTIPLY", A("reverse"), 50.))
    elif name == "Plate":
        o, p = nt.xyz(nt.obj()), nt.xyz(A("plate", "Vector"))
        u = nt.math("ADD", nt.math("DIVIDE", nt.math("SUBTRACT", o[0], p[0]), .52), .5)
        v = nt.math("DIVIDE", nt.math("ADD", nt.math("ADD", nt.math("DIVIDE", nt.math("SUBTRACT", o[2], p[1]), .11), .5), p[2]), 8.)
        tex = nt.node("ShaderNodeTexImage", props=dict(image=_plates(), extension="EXTEND"), Vector=nt.node("ShaderNodeCombineXYZ", X=u, Y=v).outputs[0])
        nt.surf(tex.outputs[0], .35)
    else:
        nt.surf((.2, .2, .2), .5)
    return mat


# --- meshes --------------------------------------------------------------------------------------------------------
def _to_mesh(name, m, scuff=None):
    me = bpy.data.meshes.new(name)
    F = m.F.astype(np.int32)
    me.vertices.add(len(m.V))
    me.vertices.foreach_set("co", m.V.astype(np.float32).ravel())
    me.loops.add(F.size)
    me.loops.foreach_set("vertex_index", F.ravel())
    me.polygons.add(len(F))
    me.polygons.foreach_set("loop_start", np.arange(0, F.size, 3, dtype=np.int32))
    used = np.unique(m.M)
    remap = np.zeros(len(G.MATS), np.int32)
    for i, u in enumerate(used):
        me.materials.append(material(G.MATS[u]))
        remap[u] = i
    me.polygons.foreach_set("material_index", remap[m.M])
    me.polygons.foreach_set("use_smooth", np.ones(len(F), bool))
    me.update(calc_edges=True)
    me.normals_split_custom_set_from_vertices(m.N.astype(np.float32))
    if scuff is not None:
        me.attributes.new("scuff", "FLOAT", "POINT").data.foreach_set("value", scuff.astype(np.float32))
    return me


def _damaged(design, lod, corner):
    """Meshes of the damaged state (made when first asked for): (body, flat tyre, bare rim)."""
    key = "SC_%s_L%d" % (design, lod)
    ax = corner[0].lower()
    names = [key + "_hit_" + corner, key + "_flat_" + ax, key + "_rim_" + ax]
    if any(n not in bpy.data.meshes for n in names):
        parts, meta = D.build(design, lod)
        if names[0] not in bpy.data.meshes:
            _to_mesh(names[0], *DM.hit(parts, meta, corner))
        for n, k in zip(names[1:], ("flat_" + ax, "rim_" + ax)):
            if n not in bpy.data.meshes and k in parts:
                _to_mesh(n, parts[k])
    return [bpy.data.meshes.get(n) for n in names]


def meshes(design, lod=0):
    """Shared mesh datablocks for a design and LOD (built once per file) and its rig data."""
    key = "SC_%s_L%d" % (design, lod)
    if key + "_body" in bpy.data.meshes:
        if key not in _META:
            _META[key] = json.loads(bpy.data.meshes[key + "_body"]["sc_meta"])
        meta = _META[key]
        return {k: bpy.data.meshes[key + "_" + k] for k in meta["tris"]}, meta
    parts, meta = D.build(design, lod)
    out = {k: _to_mesh(key + "_" + k, m) for k, m in parts.items() if k[:4] not in ("flat", "rim_")}
    meta["tris"] = {k: meta["tris"][k] for k in out}
    out["body"]["sc_meta"] = json.dumps(meta)
    _META[key] = meta
    return out, meta


# --- cars ----------------------------------------------------------------------------------------------------------
def build(design="wedge", colour=None, finish="clean", lamps="day", lod=0, name=None, collection=None, seed=0,
          beams=False, metal=None, paint="gloss", damage=None):
    """One car. Returns (root, pose). root is an empty at the road under the rear axle centre, +Y forward.
    colour: name in COLOURS or linear (r, g, b). finish: clean | wet | dusty or (wet, dust) in 0..1.
    paint: gloss | satin | carbon. damage: None or the crumpled corner FL FR RL RR (see set_damage).
    lamps: off | day | night or a dict of CHANNELS. lod: 0 close (5-30 m), 1 distant. beams: real spot lights."""
    ms, meta = meshes(design, lod)
    st = STYLE[design]
    col = bpy.data.collections.get(collection) if isinstance(collection, str) else collection
    col = col or bpy.context.scene.collection
    colour = colour or st["colours"][seed % len(st["colours"])]
    rgb, mt = COLOURS[colour] if isinstance(colour, str) else (tuple(colour)[:3], .5)
    wet, dust, dirt = (tuple(FINISHES[finish] if isinstance(finish, str) else finish) + (0.,))[:3]
    satin, carbon = PAINTS[paint]
    name = name or "SC_%s_%03d" % (design, sum(o.name.startswith("SC_" + design) and o.parent is None for o in bpy.data.objects))

    def new(nm, me=None, parent=None, loc=(0, 0, 0)):
        o = bpy.data.objects.new(name + "_" + nm if nm else name, me)
        col.objects.link(o)
        o.parent, o.location = parent, loc
        if me is not None:
            o["paint"], o["paint2"], o["metal"] = rgb, st.get("paint2", (.012, .012, .013)), float(mt if metal is None else metal)
            o["accent"], o["interior"], o["lampcol"] = st["accent"], st["interior"], st.get("lampcol", (1., .93, .82))
            o["wet"], o["dust"], o["dirt"], o["wb"] = float(wet), float(dust), float(dirt), float(meta["wb"])
            o["satin"], o["carbon"] = satin, carbon
            o["plate"] = (*(meta["plate"] or (0., 0.)), float(seed % 8))
            for c in CHANNELS:
                o[c] = 0.
        else:
            o.empty_display_size = .3
        return o
    root = new("")
    root["sc_design"], root["sc_lod"] = design, lod
    body = new("body", ms["body"], root)
    for k in ("cabin", "driver"):
        if k in ms:
            new(k, ms[k], body)
    hubs, spins = {}, {}
    for tag, p in meta["hubs"].items():
        ax = "f" if tag[0] == "F" else "r"
        h = hubs[tag] = new("hub_" + tag, None, root, p)
        if tag[1] == "L":
            h.scale = (-1, 1, 1)
        spins[tag] = new("wheel_" + tag, ms["wheel_" + ax], h)
        new("caliper_" + tag, ms["caliper_" + ax], h)
    hinge = None
    if meta.get("wing") and "wing" in ms:
        hinge = new("wing_hinge", None, body, meta["wing"]["hinge"])
        new("wing", ms["wing"], hinge)
    spots = []
    if beams:
        hx, hy, hz = meta["heads"]
        for sg in (-1, 1):
            ld = bpy.data.lights.new(name + "_beam", "SPOT")
            ld.spot_size, ld.spot_blend, ld.shadow_soft_size, ld.color = math.radians(75), .7, .04, st.get("lampcol", (1., .93, .82))
            o = bpy.data.objects.new(name + "_beam_" + "LR"[sg > 0], ld)
            col.objects.link(o)
            o.parent, o.location, o.rotation_euler = root, (sg * hx, hy + .12, hz), (math.radians(87), 0, 0)
            spots.append(ld)
    Rf, Rr = meta["radius"]
    state = dict(distance=0., steer=0., wing=0.)

    def pose(distance=None, steer=None, wing=None, lamps=None, frame=None, beam_power=900., hazard=None, **ch):
        """Pose wheels (distance travelled, m), steering (rad, + = left), wing (0 stowed .. 1 air brake) and
        lamp channels (head drl tail brake turn_l turn_r reverse, 0..1). With frame=, everything is keyframed."""
        if frame is not None:
            bpy.context.preferences.edit.keyframe_new_interpolation_type = "LINEAR"
        if distance is not None:
            for tag, s in spins.items():
                s.rotation_euler.x = -distance / (Rf if tag[0] == "F" else Rr)
                if frame is not None:
                    s.keyframe_insert("rotation_euler", index=0, frame=frame)
        if steer is not None:
            for tag in ("FL", "FR"):
                hubs[tag].rotation_euler.z = steer
                if frame is not None:
                    hubs[tag].keyframe_insert("rotation_euler", index=2, frame=frame)
        if wing is not None and hinge is not None:
            w = meta["wing"]
            hinge.location.z = w["hinge"][2] + w["lift"] * min(1., 2. * wing)
            hinge.rotation_euler.x = -(w["angle"][0] + (w["angle"][1] - w["angle"][0]) * wing)
            if frame is not None:
                hinge.keyframe_insert("location", index=2, frame=frame)
                hinge.keyframe_insert("rotation_euler", index=0, frame=frame)
        vals = dict(LAMPS[lamps] if isinstance(lamps, str) else (lamps or {}))
        if isinstance(lamps, str):
            vals = {c: vals.get(c, 0.) for c in ("head", "drl", "tail")}
        if hazard is not None:                      # frame number (30 fps): both indicators flash together; False = off
            ch["turn_l"] = ch["turn_r"] = 0. if hazard is False else blink(float(hazard) / 30.)
        vals.update(ch)
        for c, v in vals.items():
            body[c] = float(v)
            if frame is not None:
                body.keyframe_insert('["%s"]' % c, frame=frame)
        if "head" in vals:
            for ld in spots:
                ld.energy = beam_power * vals["head"]
                if frame is not None:
                    ld.keyframe_insert("energy", frame=frame)
        body.update_tag()
        if body.children and "tail" in vals:
            for o in body.children:
                if "_cabin" in o.name:
                    o["tail"] = float(vals["tail"])
    pose(distance=0., steer=0., wing=0., lamps=lamps)
    if damage:
        set_damage(root, damage)
    return root, pose


def _part(root, tag):
    return next((o for o in root.children_recursive if o.name.startswith(root.name + "_" + tag)), None)


def set_damage(root, corner=None, flat=True):
    """Switch a modern car between whole (None) and crumpled at a corner: FL FR RL RR. Body mesh, flat tyre, bent hub and
    the lean onto the flat corner change; nothing is keyframed, so call it for the frame you render."""
    if root.get("sc_damage", "") == (corner or ""):
        return
    design, lod = root["sc_design"], root["sc_lod"]
    if corner and design == "classic":
        raise ValueError("the classic racer has no damaged state")
    ms, meta = meshes(design, lod)
    body = _part(root, "body")
    for o in [o for o in root.children_recursive if o.name.startswith(root.name + "_flat")]:
        bpy.data.objects.remove(o)
    for tag in ("FL", "FR", "RL", "RR"):
        hub, wh = _part(root, "hub_" + tag), _part(root, "wheel_" + tag)
        wh.data = ms["wheel_" + ("f" if tag[0] == "F" else "r")]
        hub.location.z, hub.rotation_euler.y = meta["hubs"][tag][2], 0.
        hub.rotation_euler.x = 0.
    body.data, body.location, body.rotation_euler = ms["body"], (0, 0, 0), (0, 0, 0)
    root["sc_damage"] = corner or ""
    man = _part(root, "driver")
    if man:
        man.hide_render = man.hide_viewport = bool(corner)      # occupants are never shown in an incident
    if not corner:
        return
    hit, fl, rm = _damaged(design, lod, corner)
    body.data = hit
    if flat:
        hub, wh = _part(root, "hub_" + corner), _part(root, "wheel_" + corner)
        wh.data = rm
        t = bpy.data.objects.new(root.name + "_flat_" + corner, fl)     # the tyre does not turn: its sag stays on the road
        root.users_collection[0].objects.link(t)
        t.parent = hub
        for k in ("wet", "dust", "dirt", "wb"):
            t[k] = wh[k]
        front, right = corner[0] == "F", corner[1] == "R"
        sag = .72 * meta["sidewall"][0 if front else 1]
        hub.location.z -= sag
        hub.rotation_euler.y = .045 if right else -.045
        drop, wb, half = sag * .8, meta["wb"], abs(meta["hubs"][corner][0])
        rx, ry = (-1 if front else 1) * drop / (2 * wb), (1 if right else -1) * drop / (4 * half)
        body.rotation_euler = (rx, ry, 0)
        body.location.z = -drop / 4 - (rx * wb / 2)


def on_lamps(root, q):
    """Lamp hook for incidents.build(..., on_lamps=supercars.on_lamps): channels go to the body's properties."""
    b = _part(root, "body")
    for c in CHANNELS:
        if c in q:
            b[c] = float(q[c])
    b.update_tag()


class SpinOut:
    """Spin and stop against the barrier as a function of the frame number.

        car, pose = supercars.build("wedge", lamps="day")
        spin = supercars.SpinOut(car, "spin_wet", at=(x, y, 0), heading=h, t0=5.)
        spin.pose(frame)                                   # before rendering each frame, in any order

    With an incidents scene (smoke, marks, debris) switch off its own crumple and let it place the car:
        e = incidents.plan("spin_wet"); e.cars["car"]["damage"] = False
        s = incidents.build(e, cars={"car": car}, on_lamps=supercars.on_lamps, ...)
        spin = supercars.SpinOut(car, e, place=False, t0=...)
        s.pose(frame); spin.pose(frame)
    """

    def __init__(self, root, event="spin_wet", side=1, seed=0, at=(0, 0, 0), heading=0., t0=0., fps=30, frame0=1, place=True, car="car", night=False, corner=None):
        import incidents
        self.root, self.e = root, incidents.plan(event, side=side, seed=seed) if isinstance(event, str) else event
        self.at, self.h, self.t0, self.fps, self.f0, self.place, self.car, self.night = at, heading, t0, fps, frame0, place, car, night
        run = self.e.run
        self.run, self.hit, self.rest = run, run.hit_time(car), run.rest_time(car)
        sim = run.by[car]
        x, y = sim.rim[int(np.argmax(sim.dmax))]                           # deepest dent, car frame
        self.corner = corner or ("F" if y > 0 else "R") + ("R" if x > 0 else "L")

    def pose(self, frame):
        t = max((frame - self.f0) / self.fps - self.t0, 0.)
        r, p = self.root, self.run.pose(self.car, t)
        after = self.hit is not None and t > self.hit
        set_damage(r, self.corner if after else None)
        c, s_ = math.cos(self.h), math.sin(self.h)
        if self.place:
            x, y = p["pos"][:2]
            r.location = (self.at[0] + c * x - s_ * y, self.at[1] + s_ * x + c * y, self.at[2])
            r.rotation_euler = (p["pitch"] * .35, p["roll"] * .5, self.h + p["heading"])
            for i, tag in enumerate(("FL", "FR", "RL", "RR")):
                _part(r, "wheel_" + tag).rotation_euler.x = -p["spin"][i]
        for i, tag in enumerate(("FL", "FR")):
            toe = (.10 if tag[1] == "L" else -.10) if after and tag == self.corner else 0.
            _part(r, "hub_" + tag).rotation_euler.z = p["steer"] + toe
        q = dict(drl=1., head=float(self.night), tail=float(self.night), **self.e.lamp(self.car, t))
        on_lamps(r, q)
        return dict(t=t, hit=after, corner=self.corner, **{k: p[k] for k in ("heading", "steer")})


def remove(root):
    """Delete a car's objects (shared meshes and materials stay for reuse)."""
    for o in list(root.children_recursive) + [root]:
        data = o.data if o.type == "LIGHT" else None
        bpy.data.objects.remove(o)
        if data:
            bpy.data.lights.remove(data)
