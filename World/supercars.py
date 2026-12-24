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

DESIGNS = tuple(D.DESIGNS)
# linear RGB, metallic share
COLOURS = dict(red=((.50, .010, .010), .0), yellow=((.80, .50, .02), .0), orange=((.85, .20, .015), .35), lime=((.30, .60, .03), .2),
               green=((.015, .13, .05), .5), navy=((.008, .04, .22), .6), sky=((.10, .32, .58), .5), silver=((.52, .54, .57), .9),
               graphite=((.05, .055, .06), .8), white=((.78, .78, .76), .1), black=((.006, .006, .008), .3), purple=((.14, .015, .28), .6),
               gold=((.58, .40, .10), .9), burgundy=((.16, .008, .025), .5), cream=((.70, .62, .42), .0))
FINISHES = dict(clean=(0., 0.), wet=(1., 0.), dusty=(0., 1.))           # (wet, dust)
LAMPS = dict(off={}, day=dict(drl=1.), night=dict(drl=.5, head=1., tail=1.))
CHANNELS = ("head", "drl", "tail", "brake", "turn_l", "turn_r", "reverse")
STYLE = dict(  # colour choices by seed, caliper/helmet accent, cabin trim, stripe colour, lamp colour
    wedge=dict(colours=("orange", "lime", "white", "purple", "red"), accent=(.75, .45, .02), interior=(.02, .02, .022)),
    gt=dict(colours=("navy", "silver", "burgundy", "green", "graphite"), accent=(.45, .01, .01), interior=(.22, .10, .04)),
    roadster=dict(colours=("red", "sky", "yellow", "white", "silver"), accent=(.02, .02, .02), interior=(.30, .16, .07)),
    hyper=dict(colours=("graphite", "gold", "purple", "sky", "white"), accent=(.8, .22, .02), interior=(.02, .02, .022)),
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
        """(dust share, wet, bead normal): dust settles on upward faces and the lower body; beads when wet."""
        if self._w:
            return self._w
        geo = self.t.nodes.new("ShaderNodeNewGeometry")
        o = self.obj()
        up = self.ramp(self.xyz(geo.outputs["Normal"])[2], -.3, .9)
        low = self.math("SUBTRACT", 1., self.ramp(self.xyz(o)[2], .10, .80))
        n1 = self.node("ShaderNodeTexNoise", Vector=o, Scale=2.3, Detail=5.).outputs[0]
        k = self.math("ADD", self.math("ADD", .06, self.math("MULTIPLY", up, .26)), self.math("MULTIPLY", low, .50))
        dust = self.math("MULTIPLY", self.math("MULTIPLY", self.attr("dust"), k), self.math("ADD", .5, n1), clamp=True)
        wet = self.attr("wet")
        vor = self.node("ShaderNodeTexVoronoi", Vector=o, Scale=230.).outputs["Distance"]
        n2 = self.node("ShaderNodeTexNoise", Vector=o, Scale=9., Detail=2.).outputs[0]
        bead = self.math("MULTIPLY", self.math("MULTIPLY", self.math("SUBTRACT", 1., self.ramp(vor, .10, .42)), self.ramp(n2, .50, .64)), wet)
        bump = self.node("ShaderNodeBump", Strength=.30, Distance=.0010, Height=bead).outputs[0]
        self._w = (dust, wet, bump, geo)
        return self._w

    def surf(self, col, rough, metal=0., coat=0., dusty=1., back=False, flake=False, emit=None, strength=0.):
        dust, wet, bump, geo = self.weather()
        d = self.math("MULTIPLY", dust, dusty, clamp=True)
        base = self.mixc(d, col, (.30, .245, .18))
        r = self.math("SUBTRACT", self.lerp(d, rough, .88), self.math("MULTIPLY", wet, rough * .45), clamp=True)
        kw = dict(Base_Color=base, Roughness=r, Metallic=self.math("MULTIPLY", metal, self.math("SUBTRACT", 1., d)),
                  Coat_Weight=self.math("MULTIPLY", coat, self.math("SUBTRACT", 1., self.math("MULTIPLY", d, .92))) if coat else 0.,
                  Coat_Roughness=.025, Normal=bump)
        if coat:
            kw["Coat_Normal"] = bump
        if flake:
            fl = self.node("ShaderNodeTexNoise", Vector=self.obj(), Scale=2600., Detail=1.).outputs[0]
            kw["Normal"] = self.node("ShaderNodeBump", Strength=.035, Distance=.0002, Height=fl).outputs[0]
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
        dust, wet, bump, geo = self.weather()
        fr = self.node("ShaderNodeFresnel", IOR=1.5).outputs[0]
        alpha = self.math("ADD", self.math("ADD", 1. - trans, self.math("MULTIPLY", fr, trans)), self.math("MULTIPLY", dust, .45), clamp=True)
        self.out(self.node("ShaderNodeBsdfPrincipled", Base_Color=self.mixc(dust, tint, (.30, .245, .18)),
                           Roughness=self.math("MULTIPLY", dust, .7), Alpha=alpha, Normal=bump).outputs[0])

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
                 GlassFrit=((.004, .004, .005), .06), TrimGloss=((.006, .006, .007), .10), Marker=((.10, .045, .004), .1), Hair=((.02, .014, .010), .7), Visor=((.01, .01, .012), .05))
    metal = dict(Chrome=((.90, .90, .90), .06, 0.), Rim=((.58, .58, .60), .26, .5), RimDark=((.035, .035, .04), .32, .5),
                 Disc=((.42, .41, .40), .34, 0.), Exhaust=((.62, .55, .46), .22, 0.), LampHousing=((.42, .42, .44), .30, 0.))
    if name in ("Paint", "Paint2"):
        nt.surf(A("paint" if name == "Paint" else "paint2", "Color"), .34, A("metal") if name == "Paint" else 0., 1., back=True, flake=True)
    elif name == "Carbon":
        ck = nt.node("ShaderNodeTexChecker", Vector=nt.obj(), Scale=420., Color1=(.010, .010, .012, 1), Color2=(.032, .032, .036, 1)).outputs[0]
        nt.surf(ck, .28, .2, 1., back=True)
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
        nt.glass(.52)
    elif name == "LampLens":
        nt.glass(.93, (.02, .02, .02))
    elif name == "HeadEmit":
        lc = A("lampcol", "Color")
        nt.surf(nt.mixc(.55, (.85, .85, .85), lc), .12, .7, 1., emit=lc, strength=nt.math("MULTIPLY", A("head"), 110.))
    elif name == "DRLEmit":
        tn = nt.side_turn()
        st = nt.math("MAXIMUM", nt.math("MULTIPLY", nt.math("MULTIPLY", A("drl"), nt.math("SUBTRACT", 1., tn)), 14.), nt.math("MULTIPLY", tn, 90.))
        nt.surf((.75, .75, .75), .3, emit=nt.mixc(tn, (1., .97, .92), (1., .42, .02)), strength=st)
    elif name == "TailLens":
        z = nt.xyz(nt.obj())[2]
        pat = nt.math("ADD", .65, nt.math("MULTIPLY", nt.math("SINE", nt.math("MULTIPLY", z, 900.)), .35))
        st = nt.math("MULTIPLY", nt.math("ADD", nt.math("MULTIPLY", A("tail"), 5.), nt.math("MULTIPLY", A("brake"), 40.)), pat)
        nt.surf((.16, .004, .004), .08, coat=1., emit=(1., .025, .01), strength=st)
    elif name == "BrakeEmit":
        nt.surf((.16, .004, .004), .08, coat=1., emit=(1., .025, .01), strength=nt.math("MULTIPLY", A("brake"), 50.))
    elif name == "TurnLens":
        nt.surf((.45, .16, .01), .08, coat=1., emit=(1., .36, .01), strength=nt.math("MULTIPLY", nt.side_turn(), 70.))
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
def _to_mesh(name, m):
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
    return me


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
          beams=False, metal=None):
    """One car. Returns (root, pose). root is an empty at the road under the rear axle centre, +Y forward.
    colour: name in COLOURS or linear (r, g, b). finish: clean | wet | dusty or (wet, dust) in 0..1.
    lamps: off | day | night or a dict of CHANNELS. lod: 0 close (5-30 m), 1 distant. beams: real spot lights."""
    ms, meta = meshes(design, lod)
    st = STYLE[design]
    col = bpy.data.collections.get(collection) if isinstance(collection, str) else collection
    col = col or bpy.context.scene.collection
    colour = colour or st["colours"][seed % len(st["colours"])]
    rgb, mt = COLOURS[colour] if isinstance(colour, str) else (tuple(colour)[:3], .5)
    wet, dust = FINISHES[finish] if isinstance(finish, str) else finish
    name = name or "SC_%s_%03d" % (design, sum(o.name.startswith("SC_" + design) and o.parent is None for o in bpy.data.objects))

    def new(nm, me=None, parent=None, loc=(0, 0, 0)):
        o = bpy.data.objects.new(name + "_" + nm if nm else name, me)
        col.objects.link(o)
        o.parent, o.location = parent, loc
        if me is not None:
            o["paint"], o["paint2"], o["metal"] = rgb, st.get("paint2", (.012, .012, .013)), float(mt if metal is None else metal)
            o["accent"], o["interior"], o["lampcol"] = st["accent"], st["interior"], st.get("lampcol", (1., .93, .82))
            o["wet"], o["dust"] = float(wet), float(dust)
            o["plate"] = (*(meta["plate"] or (0., 0.)), float(seed % 8))
            for c in CHANNELS:
                o[c] = 0.
        else:
            o.empty_display_size = .3
        return o
    root = new("")
    root["sc_design"], root["sc_lod"] = design, lod
    body = new("body", ms["body"], root)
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
        hinge = new("wing_hinge", None, root, meta["wing"]["hinge"])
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

    def pose(distance=None, steer=None, wing=None, lamps=None, frame=None, beam_power=900., **ch):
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
    pose(distance=0., steer=0., wing=0., lamps=lamps)
    return root, pose


def remove(root):
    """Delete a car's objects (shared meshes and materials stay for reuse)."""
    for o in list(root.children_recursive) + [root]:
        data = o.data if o.type == "LIGHT" else None
        bpy.data.objects.remove(o)
        if data:
            bpy.data.lights.remove(data)
