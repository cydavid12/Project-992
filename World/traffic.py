"""Background traffic for Blender (w27): shared meshes, materials, lamps, wet and dirty states, loop-closing playback.
See TRAFFIC_API.md. Import does not need bpy; Library does."""
import math
import numpy as np
import traffic_cars as tc
import traffic_flow as flow
import traffic_large as tl

LAMPS = ("drl", "head", "tail", "brake", "turn_l", "turn_r", "reverse", "interior", "sign", "beacon")
STYLES = {"sedan": ("twin", "five", "multi"), "compact": ("five", "ten", "turbine"), "estate": ("ten", "twin", "blade"), "suv": ("five", "blade", "twin"), "kei": ("steel", "turbine"),
          "van": ("steel",), "exotic_mid": ("twin", "multi"), "exotic_gt": ("multi", "ten"), "taxi_yellow": ("steel", "five"), "taxi_white": ("ten",), "taxi_cream": ("five", "ten"), "taxi_black": ("steel", "ten"),
          "hatch": ("ten", "blade", "twin"), "suv_large": ("five", "ten"), "kei_van": ("steel",), "delivery_van": ("steel",), "taxi_suv": ("five", "ten")}
TWO = ("scooter", "scooter_box", "motorcycle")
RIMS = {"kei": .64, "kei_van": .60, "van": .60, "delivery_van": .60, "taxi_black": .655, "suv_large": .60, "taxi_yellow": .67}       # rim radius over tyre radius
import traffic_small                                         # noqa: E402  registers three-wheeler and two-wheelers in tl.LARGE
KINDS = {k: dict(length=flow.LENGTH[k], stand_in=k.startswith("exotic"), group="large" if k in tl.LARGE else "car") for k in (*tc.CARS, *tl.LARGE)}
_swap = {"TurnL": "TurnR", "TurnR": "TurnL", "LiveryL": "LiveryR", "LiveryR": "LiveryL", "LiveryBoxL": "LiveryBoxR", "LiveryBoxR": "LiveryBoxL"}


def lod_for(d):
    """Level of detail for the closest distance of a whole shot."""
    return 0 if d < 22 else 1 if d < 90 else 2


def blink(t, hz=1.5):
    """Turn-signal state; 1.5 Hz closes over 60 s."""
    return float((t * hz) % 1 < .55)


# ------------------------------------------------------------------------------------------------ materials
class _N:
    """Terse node builder."""

    def __init__(self, tree):
        self.t = tree; tree.nodes.clear()

    def __call__(self, kind, _out=0, _set=None, **kw):
        n = self.t.nodes.new("ShaderNode" + kind)
        for k, v in (_set or {}).items():
            setattr(n, k, v)
        for k, v in kw.items():
            self.put(n, k, v)
        return n.outputs[_out]

    def put(self, n, k, v):
        i = n.inputs[int(k[1:])] if k[0] == "i" and k[1:].isdigit() else n.inputs[k.replace("_", " ")]
        if hasattr(v, "is_output"):
            self.t.links.new(v, i)
        elif isinstance(v, tuple) and len(v) == 3 and len(i.default_value) == 4:
            i.default_value = (*v, 1)
        else:
            i.default_value = v

    def m(self, op, a, b=0., c=None, clamp=False):
        k = dict(i0=a, i1=b)
        if c is not None:
            k["i2"] = c
        return self("Math", _set=dict(operation=op, use_clamp=clamp), **k)

    def attr(self, name, out="Fac"):
        return self("Attribute", _out=out, _set=dict(attribute_type="OBJECT", attribute_name=name))

    def mix(self, f, a, b):
        n = self.t.nodes.new("ShaderNodeMix"); n.data_type = "RGBA"
        for i, v in ((0, f), (6, a), (7, b)):
            if hasattr(v, "is_output"):
                self.t.links.new(v, n.inputs[i])
            else:
                n.inputs[i].default_value = (*v, 1) if isinstance(v, tuple) else v
        return n.outputs[2]

    def ramp(self, x, a, b):
        return self("MapRange", _set=dict(interpolation_type="SMOOTHSTEP"), Value=x, From_Min=a, From_Max=b)

    def out(self, sh):
        self.t.links.new(sh, self.t.nodes.new("ShaderNodeOutputMaterial").inputs[0])


# colour, roughness, metallic, dirt share
PLAIN = {"Chrome": ((.62, .62, .62), .10, 1, .5), "Chrome2": ((.34, .35, .36), .38, 1, .9), "Alu": ((.50, .51, .52), .36, 1, .7), "Mirror": ((.80, .82, .84), .02, 1, .1), "Rim": ((.40, .41, .425), .27, 1, .55),
         "Steel": ((.30, .30, .30), .48, .5, 1), "RimDark": ((.014, .014, .015), .42, .3, .45), "Disc": ((.24, .235, .23), .32, 1, .3), "Tyre": ((.0125, .0124, .0122), .78, 0, .30), "Trim": ((.017, .0172, .018), .52, 0, .8),
         "Rubber": ((.012, .012, .012), .62, 0, .5), "Gap": ((.003, .003, .003), .8, 0, .2), "Under": ((.014, .014, .014), .8, 0, 1), "Liner": ((.010, .010, .010), .9, 0, .7), "Mesh": ((.005, .005, .0052), .55, 0, .4),
         "Frit": ((.005, .005, .006), .06, 0, .35), "Dash": ((.022, .022, .024), .75, 0, 0), "Seat": ((.030, .030, .034), .85, 0, 0), "Cloth": ((.075, .085, .11), .9, 0, 0), "ClothDark": ((.018, .019, .024), .9, 0, 0),
         "Skin": ((.36, .19, .12), .5, 0, 0), "Hair": ((.014, .010, .008), .6, 0, 0), "LampBowl": ((.55, .56, .57), .13, 1, 0), "Tarp": ((.06, .065, .06), .7, 0, .8), "Tape": ((.55, .10, .06), .25, .2, .6),
         "Marker": ((.45, .13, .01), .15, 0, .4), "TrimGloss": ((.0055, .0055, .006), .07, 0, .5), "Cowl": ((.012, .012, .0125), .6, 0, .5), "LampDark": ((.010, .010, .011), .12, 0, 0), "LampRed": ((.085, .003, .003), .16, 0, 0),
         "Cloth2": ((.17, .16, .15), .9, 0, 0), "Cloth3": ((.10, .035, .03), .9, 0, 0), "Canvas": ((.16, .15, .12), .85, 0, .5), "Wood": ((.20, .115, .055), .75, 0, .4), "Lemon": ((.78, .52, .03), .45, 0, 0), "GlassDark2": ((.0045, .005, .0055), .02, 0, .5), "SeatBus": ((.030, .045, .085), .85, 0, 0), "Salt": ((.42, .41, .40), .95, 0, 0)}
# lamp material: channel, unlit colour, lit colour, strength
GLOW = {"Head": ("head", (.62, .64, .66), (1., .93, .84), 420.), "Head2": ("head", (.60, .62, .64), (1., .93, .84), 120.), "Drl": ("drl", (.55, .56, .57), (.92, .96, 1.), 26.), "Tail": ("tail", (.16, .006, .005), (1., .020, .008), 24.),
        "Brake": ("brake", (.16, .006, .005), (1., .022, .008), 42.), "TurnL": ("turn_l", (.42, .16, .03), (1., .27, .015), 40.), "TurnR": ("turn_r", (.42, .16, .03), (1., .27, .015), 40.),
        "Reverse": ("reverse", (.5, .5, .5), (1., .96, .9), 22.), "Sign": ("sign", (.72, .66, .48), (1., .80, .46), 3.2), "Interior": ("interior", (.7, .7, .68), (1., .92, .80), 9.), "Beacon": ("beacon", (.55, .20, .01), (1., .34, .01), 60.), "Screen": ("interior", (.004, .004, .005), (.45, .70, 1.), .8)}


def material(name):
    import bpy
    full = "Traffic_" + name
    m = bpy.data.materials.get(full)
    if m:
        return m
    m = bpy.data.materials.new(full); m.use_nodes = True
    n = _N(m.node_tree)
    pos = n("TexCoord", _out="Object")
    z = n("SeparateXYZ", _out="Z", Vector=pos)
    dirt, wet = n.attr("dirt"), n.attr("wet")
    rnd = n("ObjectInfo", _out="Random")
    seedpos = n("VectorMath", _set=dict(operation="ADD"), i0=pos, i1=n("CombineXYZ", X=n.m("MULTIPLY", rnd, 37.), Y=n.m("MULTIPLY", rnd, 61.)))

    def road_film(share):
        """Spray thrown up by the wheels: heavy at the sills, streaky, thinning upward; fine dust on the rest."""
        a = n("TexNoise", Vector=n("VectorMath", _set=dict(operation="MULTIPLY"), i0=seedpos, i1=(1.6, 1.1, 3.0)), Scale=1.5, Detail=6., Roughness=.62)
        b = n("TexNoise", Vector=n("VectorMath", _set=dict(operation="MULTIPLY"), i0=seedpos, i1=(6., 9., .9)), Scale=2.2, Detail=3.)
        low = n.m("SUBTRACT", 1., n.ramp(z, .15, n.m("ADD", .45, n.m("MULTIPLY", dirt, 1.5))))
        mask = n.m("MULTIPLY", low, n.m("ADD", .35, n.m("ADD", a, n.m("MULTIPLY", b, .45))))
        f = n.m("MULTIPLY", n.m("ADD", n.m("MULTIPLY", mask, 1.15), n.m("MULTIPLY", a, .16)), n.m("POWER", dirt, .7))
        return n.m("MULTIPLY", f, share, clamp=True)

    def finish(col, rough, metal, share, bump=0., coat=0., spec=.5, extra=None):
        film = road_film(share) if share else 0.
        mud = n.mix(wet, (.115, .098, .080), (.030, .026, .022))
        c = n.mix(film, col, mud) if share else col
        r = n.m("ADD", n.m("MULTIPLY", rough, n.m("SUBTRACT", 1., film)), n.m("MULTIPLY", film, .85)) if share else rough
        r = n.m("MULTIPLY", r, n.m("SUBTRACT", 1., n.m("MULTIPLY", wet, .72)))
        k = dict(Base_Color=c, Roughness=r, Metallic=n.m("MULTIPLY", metal, n.m("SUBTRACT", 1., film)) if share else metal, Specular_IOR_Level=spec)
        if coat:
            k["Coat_Weight"] = n.m("MULTIPLY", coat, n.m("SUBTRACT", 1., film)); k["Coat_Roughness"] = .025
        if name in ("Paint", "Accent", "Cargo", "Trim", "TrimGloss", "Frit", "GlassDark", "Check", "Livery", "Helmet"):
            # standing water: beads of several sizes on upper faces and flanks
            v = n("TexVoronoi", _out="Distance", Vector=seedpos, Scale=95.); w = n("TexVoronoi", _out="Distance", Vector=seedpos, Scale=38.)
            h = n.m("ADD", n.ramp(v, .34, .12), n.m("MULTIPLY", n.ramp(w, .24, .10), 1.6))
            nb = n("Bump", Strength=n.m("MULTIPLY", wet, .55), Distance=.0022, Height=h)
            if coat >= 1:                                    # faint orange peel in the clear coat
                nb = n("Bump", Strength=.5, Distance=.00010, Height=n("TexNoise", Vector=pos, Scale=130., Detail=1.), Normal=nb)
            k["Normal"] = nb
            if coat:
                k["Coat_Normal"] = nb
        k.update(extra or {})
        return n("BsdfPrincipled", **k)

    def pane(tint, gloss=.0, share=.0):
        """Thin glass: see-through and shadow-transparent, so cabins stay lit and noise stays low."""
        f = n.m("ADD", .075, n.m("MULTIPLY", .9, n.m("POWER", n("LayerWeight", _out="Facing", Blend=.5), 4.5)))
        v = n("TexVoronoi", _out="Distance", Vector=seedpos, Scale=80.)
        nb = n("Bump", Strength=n.m("MULTIPLY", wet, .6), Distance=.003, Height=n.ramp(v, .32, .12))
        g = n("MixShader", Fac=f, i1=n("BsdfTransparent", Color=tint), i2=n("BsdfGlossy", Roughness=.015 + gloss, Color=(.95, .95, .95), Normal=nb))
        if share:
            g = n("MixShader", Fac=n.m("MULTIPLY", road_film(share), .75), i1=g, i2=n("BsdfDiffuse", Color=(.13, .115, .095)))
        lp = n("LightPath", _out="Is Shadow Ray")
        return n("MixShader", Fac=lp, i1=g, i2=n("BsdfTransparent", Color=tint))

    box = name.startswith("LiveryBox")                       # lettering on a plain white box body
    if name.startswith("Livery"):
        name = "Livery"

    def atlas(row, u, v):
        """Ink of one invented text: `row` picks the style, the vehicle's seed picks the text."""
        col = n.m("FLOOR", n.m("MULTIPLY", n.attr("seed"), 7.999)); eps = .004
        uu = n.m("DIVIDE", n.m("ADD", col, n.m("MINIMUM", n.m("MAXIMUM", u, eps), 1 - eps)), 8.); vv = n.m("DIVIDE", n.m("ADD", row, n.m("MINIMUM", n.m("MAXIMUM", v, eps), 1 - eps)), 6.)
        return n("TexImage", _set=dict(image=atlas_image(), interpolation="Cubic"), Vector=n("CombineXYZ", X=uu, Y=vv))
    if name in ("Paint", "Accent", "Cargo", "Check", "Livery", "Helmet"):
        if name == "Paint":
            c = n.attr("paint", "Color")
            c = n.mix(n.m("MULTIPLY", n.attr("metal"), n.m("POWER", n("LayerWeight", _out="Facing", Blend=.5), 2.)), c, n("VectorMath", _set=dict(operation="SCALE"), i0=c, i3=.35))   # metallic falls off at a slant
        elif name == "Check":
            s = n("SeparateXYZ", Vector=pos); q = n.m("ADD", n.m("FLOOR", n.m("DIVIDE", s.node.outputs[1], .034)), n.m("FLOOR", n.m("DIVIDE", s.node.outputs[2], .034))); c = n.mix(n.m("GREATER_THAN", n.m("MODULO", n.m("ABSOLUTE", q), 2.), .5), (.012, .012, .012), n.attr("paint", "Color"))
        elif name == "Livery":
            s = n("SeparateXYZ", Vector=n("UVMap", _set=dict(uv_map="UVMap"))); c = n.mix(atlas(5., s.node.outputs[0], s.node.outputs[1]), (.56, .57, .57) if box else n.attr("paint", "Color"), n.attr("accent", "Color"))
        elif name == "Helmet":
            c = n.attr("helmet", "Color")
        elif name == "Accent":
            c = n.attr("accent", "Color")
        else:
            c = n.mix(n.m("MULTIPLY", n("TexNoise", Vector=n("VectorMath", _set=dict(operation="MULTIPLY"), i0=seedpos, i1=(5., 7., .5)), Scale=2., Detail=5.), n.m("ADD", .12, n.m("MULTIPLY", dirt, .5))), (.60, .61, .61), (.22, .21, .19))
        inside = n("NewGeometry", _out="Backfacing")
        body = finish(c, .34 if name != "Cargo" else .42, n.attr("metal") if name == "Paint" else 0., 1. if name != "Helmet" else 0., coat=1. if name != "Cargo" else .25)
        sh = n("MixShader", Fac=inside, i1=body, i2=n("BsdfDiffuse", Color=(.09, .09, .095)))
    elif name in GLOW:
        ch, off, on, power = GLOW[name]
        a = n.attr("lamp_" + ch)
        sh = n("BsdfPrincipled", Base_Color=off, Roughness=.18, Metallic=.35 if name in ("Drl", "Reverse") else 0., Emission_Color=on, Emission_Strength=n.m("MULTIPLY", n.m("MULTIPLY", a, n.attr("gain")), power))
    elif name == "LensClear":
        sh = pane((.95, .96, .97), .01, .5)
    elif name == "LensRed":
        sh = pane((.80, .16, .13), .01, .6)
    elif name == "Glass":
        sh = pane((.66, .71, .69), 0., .35)
    elif name == "GlassTint":
        sh = pane((.40, .43, .43), 0., .5)
    elif name == "GlassDark":
        sh = finish((.0045, .005, .0055), .02, 0., .5, spec=.62)
    elif name in ("Plate", "Led"):
        uv = n("UVMap", _set=dict(uv_map="UVMap"))
        s = n("SeparateXYZ", Vector=uv); u = s; vv = s.node.outputs[1]
        ink = atlas(n.attr("plate_row") if name == "Plate" else 4., u, vv)
        if name == "Plate":
            sh = finish(n.mix(ink, n.attr("plate", "Color"), n.attr("plate_ink", "Color")), .38, 0., .40)
        else:
            sh = n("BsdfPrincipled", Base_Color=(.006, .006, .006), Roughness=.3, Emission_Color=(1., .42, .04), Emission_Strength=n.m("MULTIPLY", n.m("MULTIPLY", ink, n.m("GREATER_THAN", n.m("SINE", n.m("MULTIPLY", vv, 100.)), -.6)), n.m("MULTIPLY", n.m("ADD", .35, n.attr("lamp_sign")), n.m("MULTIPLY", n.attr("gain"), 3.5))))
    elif name in PLAIN:
        c, r, me, share = PLAIN[name]
        if name == "Rim":                                    # bright silver to anthracite, by vehicle
            c = n.mix(n.ramp(n.attr("seed"), .35, .9), c, (.075, .077, .08))
        k = {}
        if name == "Tyre":
            r = n.m("ADD", r - .1, n.m("MULTIPLY", n("TexNoise", Vector=seedpos, Scale=26., Detail=4.), .2))
        sh = finish(c, r, float(me), share, extra=k)
    else:
        raise KeyError(f"traffic material {name!r}")
    n.out(sh)
    return m


def atlas_image():
    """Plate, destination and trading-name lettering, one byte image for the whole scene."""
    import bpy
    im = bpy.data.images.get("Traffic_atlas")
    if im is None:
        import traffic_text as tt
        A = tt.atlas(); h, w = A.shape; im = bpy.data.images.new("Traffic_atlas", w, h, alpha=False); im.colorspace_settings.name = "Non-Color"
        im.pixels.foreach_set(np.repeat(A.ravel()[:, None], 4, 1).astype(np.float32).ravel()); im.update(); im.pack()
    return im


# ------------------------------------------------------------------------------------------------ meshes
def _mesh(name, m):
    import bpy
    m.weld()
    used, inv = np.unique(m.F, return_inverse=True)
    V, N, F = m.V[used], m.N[used], inv.reshape(-1, 3)
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(V)); me.vertices.foreach_set("co", V.astype(np.float32).ravel())
    me.loops.add(3 * len(F)); me.loops.foreach_set("vertex_index", F.astype(np.int32).ravel())
    me.polygons.add(len(F)); me.polygons.foreach_set("loop_start", np.arange(0, 3 * len(F), 3, dtype=np.int32))
    names, mi = np.unique(m.M.astype(str), return_inverse=True)
    for q in names:
        me.materials.append(material(q))
    me.polygons.foreach_set("material_index", mi.astype(np.int32).ravel())
    me.polygons.foreach_set("use_smooth", np.ones(len(F), bool))
    uv = np.zeros((3 * len(F), 2), np.float32)
    for q in ("Plate", "Led"):                      # one 0..1 chart per plate, reading left to right from outside
        for sg in (1, -1):
            c = V[F].mean(1)
            k = (names[mi.ravel()] == q) & ((c[:, 1] > 1.2) == (sg > 0))
            if k.any():
                P = V[F[k]].reshape(-1, 3); lo, hi = P.min(0), P.max(0)
                uv[np.repeat(k, 3)] = np.stack([.5 - sg * (P[:, 0] - (lo[0] + hi[0]) / 2) / max(hi[0] - lo[0], 1e-6), (P[:, 2] - lo[2]) / max(hi[2] - lo[2], 1e-6)], 1)
    for q, sg in (("LiveryR", 1), ("LiveryL", -1), ("LiveryBoxR", 1), ("LiveryBoxL", -1)):
        k = names[mi.ravel()] == q
        if k.any():
            P = V[F[k]].reshape(-1, 3); lo, hi = P.min(0), P.max(0); uv[np.repeat(k, 3)] = np.stack([.5 + sg * (P[:, 1] - (lo[1] + hi[1]) / 2) / (hi[1] - lo[1]), (P[:, 2] - lo[2]) / (hi[2] - lo[2])], 1)
    me.uv_layers.new(name="UVMap").data.foreach_set("uv", uv.ravel())
    me.update(calc_edges=True)
    n = N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)
    me.normals_split_custom_set_from_vertices(n.tolist())
    me.validate()
    return me


def _mirror(m):
    m = m.mirrored(); m.M = np.array([_swap.get(q, q) for q in m.M], object)
    return m


class Library:
    """Cache of vehicle meshes for one scene. side: 'right' or 'left' hand traffic. gain scales all lamp emission."""

    def __init__(self, collection=None, region="newyork", quality="final", gain=1.):
        import bpy
        self.region, self.side, self.gain, self.quality = region, flow.MIXES[region]["side"], gain, quality
        self.col = collection or bpy.context.scene.collection
        self._m, self._n, self.vehicles = {}, 0, []

    def parts(self, kind, lod, style):
        """Shared mesh data: body, right and left wheels front and rear, and the data sheet."""
        key = (kind, lod, style)
        if key in self._m:
            return self._m[key]
        lhd = self.side == "right"
        if kind in tl.LARGE:
            sh = tl.LARGE[kind](lod)
            body = sh.mesh if lhd else _mirror(sh.mesh)      # doors and driver change sides
            mk = sh.s.get("make_wheel") or (lambda front: tl.truck_wheel(sh.s["R"], sh.s["tw"], lod, not front, front))
        else:
            sh = tc.car({**tc.SHEETS[kind], "lhd": lhd}, lod); body = sh.mesh
            s = sh.s; q = "steel" if style == "steel" else style
            one = tc.wheel(R=s["R"], w=s["tw"], rim=s.get("wheel", {}).get("rim", s["R"] * RIMS.get(kind, .705)), style=q, lod=lod, col="Steel" if q == "steel" else "Rim")
            mk = lambda front: one
        bk = ("body", kind, lod)
        if bk not in self._m:
            self._m[bk] = _mesh(f"Traffic_{kind}_L{lod}", body)
        w = [mk(True)] + ([mk(False)] if kind in tl.LARGE else [])
        w = [(_mesh(f"Traffic_{kind}_{style}_WR{i}_L{lod}", x), _mesh(f"Traffic_{kind}_{style}_WL{i}_L{lod}", x.mirrored())) for i, x in enumerate(w)]
        self._m[key] = (self._m[bk], w, sh.s)
        return self._m[key]

    def spawn(self, kind, name=None, seed=0, lod=0, paint=None, dirt=None, wet=0., lamps=None):
        if kind not in KINDS:
            raise ValueError(f"unknown vehicle kind {kind!r}; known: {sorted(KINDS)}")
        r = np.random.default_rng([int(seed), 5])
        if paint is None and kind == "taxi_black":
            paint = flow.PAINTS[str(r.choice(["graphite", "navy", "black"]))]
        if paint is None and kind == "taxi_white":
            paint = flow.PAINTS["white"]
        if paint is None:
            m = flow.MIXES[self.region]["paints"]
            paint = flow.PAINTS[flow.FIXED.get(kind) or str(r.choice(list(m), p=np.array(list(m.values())) / sum(m.values())))]
        self._n += 1
        v = Vehicle(self, kind, name or f"{kind}_{self._n:03d}", seed, lod, paint, flow.MIXES[self.region]["dirt"] if dirt is None else dirt, wet, r)
        v.set_lamps(**(lamps or dict(drl=1.)))
        self.vehicles.append(v)
        return v

    def play(self, units, near=None, wet=0., night=False, beams=0, beam_power=700., lod=None):
        """Create one vehicle per flow.Unit and return a Playback. near: f(t)->(x,y,z) of the camera, used to choose each LOD
        from the closest approach over the whole loop."""
        return Playback(self, units, near, wet, night, beams, beam_power, lod)


PLATES = {"tokyo": (.66, .66, .62), "newyork": (.62, .55, .28), "miami": (.62, .62, .58), "dubai": (.68, .68, .66)}
PLATE_ROW = {"newyork": 0, "new-york": 0, "miami": 0, "tokyo": 2, "dubai": 3}                                    # rows of the text atlas; others use 1


class Vehicle:
    def __init__(self, lib, kind, name, seed, lod, paint, dirt, wet, r):
        import bpy
        self.lib, self.kind, self.name, self.lod = lib, kind, name, lod
        self.style = str(r.choice(STYLES.get(kind, ("steel",)))); self.beams = []
        self.root = bpy.data.objects.new("TV_" + name, None); self.root.empty_display_size = .3
        lib.col.objects.link(self.root)
        body, wheels, s = lib.parts(kind, lod, self.style); self.spec = s
        self.R, self.WB = s["R"], s["WB"]
        self.body = self._ob(body, name + "_body")
        self.wheels, self.steer = [], []
        self.slot = []; tw = s["tw"]; tr = s["W"] / 2 - tw / 2 - (.032 if kind not in tl.LARGE else .035)
        for i, y in enumerate((self.WB, 0.)):
            pair = wheels[min(i, len(wheels) - 1)]
            for x in s.get("wheel_x", ((tr, -tr), (tr, -tr)))[i]:      # front axle first; one entry for a single wheel
                sg = -1 if x < 0 else 1; o = self._ob(pair[0 if sg > 0 else 1], f"{name}_w{i}{'R' if sg > 0 else 'L'}"); o.location = (x, y, self.R - .006)
                o.rotation_mode = "XYZ"; self.slot.append((min(i, len(wheels) - 1), 0 if sg > 0 else 1))
                self.wheels.append(o)
                if i == 0:
                    self.steer.append(o)
        self.obs = [self.body, *self.wheels]
        metal = .0 if max(paint) > .5 or r.random() < .3 else .45
        pl = PLATES.get(lib.region, (.68, .68, .67)); acc = flow.PAINTS["sand"] if kind != "snowplough" else (.55, .12, .01)
        if kind == "taxi_cream":
            acc = {"dubai": (.45, .03, .02)}.get(lib.region, (.05, .08, .06))
        ink = (.02, .022, .03)
        if kind in ("delivery_van", "box_truck", "city_bus", "coach", "ski_bus", "three_wheeler", "scooter_box"):
            acc = flow.PAINTS[str(np.random.default_rng([int(seed), 4]).choice(["navy", "teal", "maroon", "green", "orange"]))]
        if lib.region == "tokyo":                            # private cars green on white, cabs and vans white on green
            ink = (.015, .10, .045)
            if kind.startswith("taxi") or "van" in kind or "truck" in kind or "bus" in kind:
                pl, ink = (.012, .085, .040), (.62, .62, .58)
        helm = [(.55, .55, .54), (.012, .012, .013), (.35, .02, .015), (.02, .06, .20), (.50, .30, .03)][int(seed) % 5]
        for o in self.obs:
            o["plate_ink"], o["plate_row"], o["helmet"] = list(ink), float(PLATE_ROW.get(lib.region, 1)), list(helm)
            for q in ("plate_ink", "helmet"):
                o.id_properties_ui(q).update(subtype="COLOR")
            o["paint"], o["accent"], o["plate"] = [float(q) for q in paint], list(acc), list(pl)
            o["metal"], o["dirt"], o["wet"], o["gain"], o["seed"] = float(metal), float(dirt), float(wet), float(lib.gain), float(np.random.default_rng([int(seed), 9]).random())
            for q in ("paint", "accent", "plate"):
                o.id_properties_ui(q).update(subtype="COLOR")
            for c in LAMPS:
                o["lamp_" + c] = 0.
        self.lamp = dict.fromkeys(LAMPS, 0.)

    def _ob(self, me, name):
        import bpy
        o = bpy.data.objects.new("TV_" + name, me); o.parent = self.root; self.lib.col.objects.link(o)
        return o

    def set_lamps(self, frame=None, **ch):
        for k, v in ch.items():
            if k not in LAMPS:
                raise ValueError(f"unknown lamp channel {k!r}")
            v = float(v)
            if self.lamp[k] == v and frame is None:
                continue
            self.lamp[k] = v; self.body["lamp_" + k] = v
            if frame is not None:
                self.body.keyframe_insert(f'["lamp_{k}"]', frame=frame)
        self.body.update_tag()
        for o in self.beams:
            o.data.energy = o["power"] * self.lamp["head"]

    def set_state(self, wet=None, dirt=None):
        for o in self.obs:
            if wet is not None:
                o["wet"] = float(wet)
            if dirt is not None:
                o["dirt"] = float(dirt)
            o.update_tag()

    def place(self, pos, heading=0., pitch=0., roll=0., steer=0., wheel=0.):
        self.root.location, self.root.rotation_euler = pos, (pitch, roll, heading)
        for o in self.wheels:
            o.rotation_euler = (-wheel, 0., 0.)
        for o in self.steer:                    # XYZ order: spin first, then turn about the upright axis
            o.rotation_euler = (-wheel, 0., steer)

    def drive(self, frame, pos, heading, distance=None, steer=0., pitch=0., roll=0., wheel=None):
        """Keyframe the pose at `frame` (linear). distance in metres, or wheel in radians."""
        self.place(pos, heading, pitch, roll, steer, wheel if wheel is not None else (distance or 0.) / self.R)
        for o in (self.root, *self.wheels):
            o.keyframe_insert("rotation_euler", frame=frame)
        self.root.keyframe_insert("location", frame=frame)
        for o in (self.root, *self.wheels):
            _linear(o)

    def add_beams(self, power=700.):
        """Two dipped-beam spots (W). Use on the nearest few vehicles only."""
        import bpy
        if self.beams:
            return
        s = self.spec
        for x in s.get("beam_x", (-.62, .62)):
            d = bpy.data.lights.new("TV_beam", "SPOT"); d.spot_size, d.spot_blend, d.shadow_soft_size, d.color = 1.05, .85, .05, (1., .94, .86)
            o = bpy.data.objects.new(f"TV_{self.name}_beam", d); self.lib.col.objects.link(o)
            o.parent, o.location, o.rotation_euler = self.root, (x, s.get("beam_y", s["y1"] + .05), s.get("beam_z", .66 if self.kind not in tl.LARGE else .82)), (math.radians(83), 0, 0)
            o.visible_camera = False; o["power"] = float(power); d.energy = power * self.lamp["head"]
            self.beams.append(o)

    def show(self, on):
        for o in (*self.obs, *self.beams):
            o.hide_render = o.hide_viewport = not on

    def set_lod(self, lod):
        if lod == self.lod:
            return
        body, wheels, _ = self.lib.parts(self.kind, lod, self.style); self.lod = lod
        self.body.data = body
        for i, o in enumerate(self.wheels):
            o.data = wheels[self.slot[i][0]][self.slot[i][1]]

    def remove(self):
        import bpy
        for o in (*self.beams, *self.obs, self.root):
            bpy.data.objects.remove(o)
        self.beams, self.obs = [], []


def _linear(o):
    for layer in o.animation_data.action.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                for c in bag.fcurves:
                    for k in c.keyframe_points:
                        k.interpolation = "LINEAR"


class Playback:
    """Vehicles following flow.Unit records. Call pose(frame) before rendering each frame."""

    def __init__(self, lib, units, near, wet, night, beams, beam_power, lod):
        self.units, self.night, self.items, self.nbeams, self.power, self.near = units, night, [], beams, beam_power, near
        for i, u in enumerate(units):
            d = 1e9
            if near and lod is None:
                for t in np.arange(0, flow.T, .5):
                    if u.visible(t):
                        d = min(d, float(np.linalg.norm(np.subtract(self._world(u, t)[0], near(t)))))
            k = u.look
            v = lib.spawn(k["kind"], f"{i:03d}_{k['kind']}", k["seed"], lod if lod is not None else lod_for(d) if near else 1, k["paint"], k["dirt"], wet)
            self.items.append((u, v))

    def _world(self, u, t):
        """Pose, shifted by whole laps to the copy nearest the camera when the path repeats in a straight line."""
        s = u.s(t)
        rep = getattr(u.path, "repeat", None)               # (3,) vector: world step of one lap
        if rep is None:
            return u.path.pose(s)
        k = math.floor(s / u.path.length); p, h, pt = u.path.pose(s - k * u.path.length)
        p = p + k * np.asarray(rep, float)
        if self.near:
            e = np.asarray(rep, float); q = np.asarray(self.near(t), float)
            p = p + round(float((q - p) @ e / (e @ e))) * e
        return p, h, pt

    def pose(self, frame, fps=30, frame0=1, blur=True):
        """Set every vehicle for this frame: transform, wheel spin, brake lights. Closes after 60 s."""
        t = (frame - frame0) / fps; rank = []
        for u, v in self.items:
            on = u.visible(t); v.show(on)
            if not on:
                continue
            for o in (v.root, *v.wheels):
                o.animation_data_clear()
            base = None
            for q in ((-.5, 0, .5) if blur else (0,)):
                p, h, pt = self._world(u, t + q / fps)
                if base is not None and np.linalg.norm(p - base) > 5:
                    continue                                 # lap wrap: hold rather than streak across the world
                base = p; w = u.rolled(t + q / fps, v.R); roll = 0.
                if v.kind in TWO:                            # two-wheelers lean into bends
                    (p0, h0, _), (p1, h1, _) = self._world(u, t + q / fps - .15), self._world(u, t + q / fps + .15); dh = (h1 - h0 + math.pi) % (2 * math.pi) - math.pi; d = float(np.linalg.norm(p1 - p0))
                    roll = -math.atan(min(d, 12.) / .3 * dh / .3 / 9.81) if d < 12 else 0.
                if blur:
                    v.drive(frame + q, p, h, pitch=pt, roll=roll, wheel=w)
                else:
                    v.place(p, h, pt, roll, wheel=w)
            v.set_lamps(drl=1., head=1. if self.night else 0., tail=1. if self.night else .0, brake=float(u.braking(t)), sign=1. if self.night else .35, interior=1. if self.night else .25,
                        beacon=float((t * 2) % 1 < .3) if v.kind == "snowplough" else 0.)
            if self.near:
                rank.append((float(np.linalg.norm(p - np.asarray(self.near(t)))), id(v), v))
        if self.night and self.nbeams:
            keep = {x[1] for x in sorted(rank, key=lambda x: x[:2])[:self.nbeams]} if rank else {id(v) for _, v in self.items[:self.nbeams]}
            for u, v in self.items:
                if id(v) in keep:
                    v.add_beams(self.power)
                for o in v.beams:
                    o.hide_render = id(v) not in keep or not u.visible(t)
