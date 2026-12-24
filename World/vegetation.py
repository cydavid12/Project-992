"""Vegetation library: materials, wind and instancing for the plants in vegetation_plants.py / vegetation_scans.py. See VEGETATION_API.md."""
import itertools
import math
import os
import sys
import numpy as np

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)
import vegetation_data as data
from vegetation_data import SPECIES, SEASONS, resolve_state, season_for  # noqa: F401
from vegetation_scatter import (Placements, RoadGuard, assign_lod, place_one, resample_centreline, scatter_corridor,  # noqa: F401
                                scatter_litter, scatter_polygon, scatter_row)
from vegetation_wind import Wind  # noqa: F401

try:
    import bpy
except ImportError:         # scatter, wind and season work in plain Python
    bpy = None

TAU = 2 * math.pi
TEX = os.path.join(os.path.dirname(_HERE), "cache", "vegetation", "tex")
_uid = itertools.count(1)
# whole-plant lean at strength 1 (rad) and natural frequency (Hz)
BEND = {"palm": (0.085, 0.30), "conifer": (0.045, 0.33), "broadleaf": (0.045, 0.36), "shrub": (0.10, 0.8), "ground": (0.42, 1.1)}
RIGID = ("moss_carpet", "moss_cushion", "litter_broadleaf", "litter_needle", "bougainvillea_wall", "hedge")

# dark crevice, mid, light ridge, plates per metre across / along, bump (m)
BARK = {"spruce": ("2a211b", "544438", "7d6c5c", 26, 15, .006), "larch": ("33241c", "6a5040", "8f7462", 17, 7, .010), "sugi": ("3a231a", "6d4a38", "93705a", 34, 1.6, .007),
        "oak": ("28231e", "5b5248", "857b6e", 20, 5, .011), "cypress": ("3b3029", "6e6054", "958779", 36, 2.2, .006), "pine": ("35221a", "74503c", "a3785c", 9, 5, .016),
        "smooth": ("46423a", "6c675c", "8a8577", 9, 7, .0015), "plane": ("6e6a50", "a19b7e", "c9c3a8", 7, 5, .003), "cherry": ("30221e", "57423b", "7c655b", 5, 26, .004),
        "twig": ("2f241c", "54432f", "75614a", 30, 20, .001), "dry": ("5a5044", "8a7d6b", "b0a48f", 40, 9, .003), "birch_twig": ("2c1f1b", "4b3730", "6b544a", 20, 20, .0008),
        "palm_royal": ("77736a", "9f9b91", "bcb8ae", 5, 9, .002), "palm_ring": ("4c443a", "7a7062", "a0968a", 7, 15, .007),
        "palm_date": ("3c3026", "6a5846", "927e66", 12, 10, .012), "palm_boot": ("463626", "7c6448", "a88d68", 26, 6, .006)}
# flat colours by tone: (hex low .. high), roughness, translucency
# Pine needles use sampled colours: the scan's needle texture has a black surround that single-triangle needles would pick up.
SOLID = {"needle.pine_tree_01": (("33471f", "526632", "74834a", "8d9458"), .5, .14), "palm.shaft": (("4f6a34", "7b9650"), .38, .1), "palm.rachis": (("6c7a3c", "a3a058"), .45, .05), "palm.stalk": (("a07a34", "c89a48"), .5, .05),
         "palm.dead": (("6d5638", "9a7f58"), .8, .2), "fruit.lemon": (("9aa022", "e0b81c", "efc81f"), .42, 0), "fruit.coconut": (("5c6a28", "8a7a36"), .45, 0),
         "fruit.date": (("7a3c14", "b8742a"), .45, 0), "petal.cherry": (("eebfc8", "f7dde2", "fbeef0"), .6, .45), "petal.lemon": (("efeee6", "f8f7f2"), .6, .4),
         "petal.bougainvillea": (("8a1250", "b51c6c", "cf3f8a"), .6, .45), "petal.white": (("e6e4da", "f4f3ec"), .6, .4), "petal.yellow": (("d8a90e", "efc926"), .6, .4),
         "petal.violet": (("5a4690", "8a74b8"), .6, .4), "leaf.seed": (("7d6b42", "b29c68"), .7, .35), "plume.silver": (("c2b69c", "e4dccb"), .75, .5),
         "plume.young": (("94786a", "bba08e"), .75, .45), "hedge.core": (("0c1109", "161d10"), .95, 0), "moss.body": (("1f260e", "3a4716", "5e6a24"), .95, 0),
         "moss.tip": (("35401f", "56602f", "7f8450"), .75, .4), "leaf.litter_needle": (("4f3018", "7f5230"), .8, .1)}
GLOSSY = {"lemon": .34, "bougainvillea": .5, "palm_royal": .42, "palm_coconut": .40, "palm_date": .5, "palm_fan": .45, "hedge": .42}


def _lin(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in c) + (1.0,)


class _N:
    """Terse node builder."""

    def __init__(self, tree):
        self.t, self.n = tree, tree.nodes

    def __call__(self, kind, _out=0, _set=None, **inp):
        nd = self.n.new(kind)
        for k, v in (_set or {}).items():
            setattr(nd, k, v)
        for k, v in inp.items():
            s = nd.inputs[int(k[1:])] if k[0] == "i" and k[1:].isdigit() else nd.inputs[k.replace("_", " ")]
            self.put(s, v)
        return nd if _out is None else nd.outputs[_out]

    def put(self, s, v):
        if isinstance(v, bpy.types.NodeSocket):
            self.t.links.new(v, s)
        elif v is not None:
            s.default_value = v

    def math(self, op, a, b=None, c=None, clamp=False, shader=True):
        nd = self.n.new("ShaderNodeMath")
        nd.operation, nd.use_clamp = op, clamp
        for s, v in zip(nd.inputs, (a, b, c)):
            self.put(s, v)
        return nd.outputs[0]

    def vmath(self, op, a, b=None, scale=None):
        nd = self.n.new("ShaderNodeVectorMath")
        nd.operation = op
        self.put(nd.inputs[0], a)
        self.put(nd.inputs[1], b)
        if scale is not None:
            self.put(next(k for k in nd.inputs if k.name == "Scale"), scale)
        return nd.outputs["Value" if op in ("DOT_PRODUCT", "LENGTH") else "Vector"]

    def mix(self, f, a, b, blend="MIX"):
        nd = self.n.new("ShaderNodeMix")
        nd.data_type, nd.blend_type = "RGBA", blend
        self.put(nd.inputs[0], f); self.put(nd.inputs[6], a); self.put(nd.inputs[7], b)
        return nd.outputs[2]

    def ramp(self, f, cols, pos=None):
        nd = self.n.new("ShaderNodeValToRGB")
        self.put(nd.inputs[0], f)
        e = nd.color_ramp.elements
        pos = pos or [i / max(len(cols) - 1, 1) for i in range(len(cols))]
        while len(e) < len(cols):
            e.new(0.5)
        for i, (p, c) in enumerate(zip(pos, cols)):
            e[i].position, e[i].color = p, c
        return nd.outputs[0]


class Library:
    def __init__(self, quality="final", season="summer", snow=0.0, wet=0.0, dust=0.0, wind=None, seed=1, states=None, collection=None, hero_variants=2):
        if bpy is None:
            raise RuntimeError("Library needs Blender")
        if season not in SEASONS:
            raise ValueError(f"unknown season {season!r}; choose from {SEASONS}")
        self.quality, self.season, self.snow, self.seed = quality, season, snow, seed
        self.wind, self.states = wind or Wind(), dict(states or {})
        self.uid = f"{next(_uid)}"
        self.col = collection or bpy.data.collections.new("VEG_" + self.uid)
        if collection is None:
            bpy.context.scene.collection.children.link(self.col)
        self.hero_variants = hero_variants
        self._assets, self._mats, self._counts = {}, {}, {}
        self._climate = self._climate_group()
        self.set_climate(wet=wet, dust=dust, snow=snow)
        self._wind_tree = self._make_wind()
        self._inst_tree = self._make_instancer()

    # ------------------------------------------------------------ climate and materials
    def _climate_group(self):
        g = bpy.data.node_groups.new("VEG_Climate_" + self.uid, "ShaderNodeTree")
        out = g.nodes.new("NodeGroupOutput")
        for k in ("Snow", "Wet", "Dust"):
            g.interface.new_socket(k, in_out="OUTPUT", socket_type="NodeSocketFloat")
            v = g.nodes.new("ShaderNodeValue")
            v.name = k
            g.links.new(v.outputs[0], out.inputs[k])
        return g

    def set_climate(self, wet=None, dust=None, snow=None):
        for k, v in (("Wet", wet), ("Dust", dust), ("Snow", snow)):
            if v is not None:
                self._climate.nodes[k].outputs[0].default_value = min(max(float(v), 0), 1)

    def _image(self, path, colour):
        im = bpy.data.images.load(path, check_existing=True)
        im.colorspace_settings.name = "sRGB" if colour else "Non-Color"
        return im

    def material(self, name):
        if name in self._mats:
            return self._mats[name]
        m = bpy.data.materials.new(f"VEG_{name}")
        self._mats[name] = m
        if hasattr(m, "use_nodes") and not m.node_tree:
            m.use_nodes = True
        t = m.node_tree
        t.nodes.clear()
        n = _N(t)
        out = n("ShaderNodeOutputMaterial", None)
        kind, _, rest = name.partition(".")
        cl = n("ShaderNodeGroup", None, dict(node_tree=self._climate))
        snow, wet, dust = (cl.outputs[k] for k in ("Snow", "Wet", "Dust"))
        tone = n("ShaderNodeAttribute", "Fac", dict(attribute_name="tone"))
        rnd = n("ShaderNodeObjectInfo", "Random")
        uv = n("ShaderNodeUVMap", 0, dict(uv_map="UVMap"))
        geo = n("ShaderNodeNewGeometry", None)
        up = n("ShaderNodeSeparateXYZ", 2, i0=geo.outputs["Normal"])
        alpha = normal = None
        rough, trans, spec, cover = 0.6, 0.0, 0.35, 1.0
        img = lambda path, colour, vec=uv, o=0: n("ShaderNodeTexImage", o, dict(image=self._image(path, colour)), Vector=vec)

        if name in ("Snow", "snow"):
            pos = n("ShaderNodeTexCoord", "Object")
            a = n("ShaderNodeTexNoise", 0, Vector=pos, Scale=60.0, Detail=4.0)
            b = n("ShaderNodeTexNoise", 0, Vector=pos, Scale=9.0, Detail=3.0)
            normal = n("ShaderNodeBump", 0, Strength=0.55, Distance=0.02, Height=n.math("MULTIPLY_ADD", a, 0.22, b))
            col, rough, spec, cover = n.mix(b, _lin("dfe6ee"), _lin("f3f5f7")), 0.75, 0.25, 0.0
        elif name not in SOLID and kind in ("scan", "needle", "card") or name.startswith("leaf.scan"):
            leaf = kind != "scan"
            asset, _, part = (rest[5:] if name.startswith("leaf.scan") else rest).partition(".")
            part = part or {"needle": "twigs" if "sapling" in asset else "twig", "leaf": "leaves", "card": "body"}[kind]
            base = os.path.join(TEX, f"{asset}_{part}")
            col = img(base + "_d.jpg", True)
            if os.path.exists(base + "_a.png"):
                alpha = img(base + "_a.png", False)
            if kind != "needle":
                nm = img(base + "_n.jpg", False)
                normal = n("ShaderNodeNormalMap", 0, dict(uv_map="UVMap"), Strength=0.8, Color=nm)
            val = n.math("MULTIPLY_ADD", tone, 0.62, 0.62) if leaf else 1.0
            if leaf:
                val = n.math("MULTIPLY", val, n.math("MULTIPLY_ADD", rnd, 0.34, {"grass_medium_01": 1.05, "pine_tree_01": 1.0, "island_tree_01": 1.0, "moss_01": 0.62}.get(asset, 0.85)))
                col = n("ShaderNodeHueSaturation", 0, Hue=n.math("MULTIPLY_ADD", rnd, -0.030, 0.512), Saturation=self._sat(asset), Value=val, Color=col)
                if asset.startswith("grass") or asset in ("shrub_01", "fern_02"):
                    st = resolve_state("grass_verge", self.season)
                    tint, amt = {"autumn": ("a08a4c", .62), "bare": ("a8966c", .82), "fresh": ("6d9434", .25), "bloom": ("6d8838", .1)}.get(st, ("77803c", .12))
                    straw = n.mix(1.0, _lin(tint), n.ramp(tone, [(.35,) * 3 + (1,), (1.25,) * 3 + (1,)]), "MULTIPLY")
                    col = n.mix(amt, col, straw)
            rough, trans = (.55, {"needle": .12}.get(kind, .38)) if leaf else (.9, 0)
        elif kind == "bark" and rest != "birch":
            c0, c1, c2, fu, fv, bump = BARK.get(rest, BARK["oak"])
            col, normal = self._bark(n, uv, _lin(c0), _lin(c1), _lin(c2), fu, fv, bump)
            rough, spec = .88, .2
        elif name == "bark.birch":
            pos = n("ShaderNodeTexCoord", "Object")
            line = n("ShaderNodeTexNoise", 0, Vector=n.vmath("MULTIPLY", uv, (7, 85, 1)), Scale=1.0, Detail=3.0)
            patch = n("ShaderNodeTexNoise", 0, Vector=n.vmath("MULTIPLY", uv, (5, 3.2, 1)), Scale=1.0, Detail=6.0, Roughness=.65)
            z = n("ShaderNodeSeparateXYZ", 2, i0=pos)
            low = n("ShaderNodeMapRange", 0, Value=z, i1=1.6, i2=0.0)
            dark = n.math("ADD", n.ramp(line, [(0, 0, 0, 1), (1, 1, 1, 1)], [.62, .68]), n.ramp(n.math("MULTIPLY_ADD", low, .20, patch), [(0, 0, 0, 1), (1, 1, 1, 1)], [.63, .70]), clamp=True)
            col = n.mix(dark, n.mix(patch, _lin("b9b2a4"), _lin("e4dfd5")), _lin("2b2623"))
            normal = n("ShaderNodeBump", 0, dict(invert=True), Strength=.6, Distance=.004, Height=dark)
            rough = .7
        else:
            if name in SOLID:
                hexes, rough, trans = SOLID[name]
            else:
                st = "leaf" if rest not in SPECIES else self.state(rest)
                hexes, rough, trans = data.palette(rest, st), GLOSSY.get(rest, .55), .36
                if rest in SPECIES and SPECIES[rest]["kind"] == "conifer":
                    trans = .16
            col = n.ramp(n.math("ADD", tone, n.math("MULTIPLY_ADD", rnd, .22, -.11)), [_lin(h) for h in hexes])
            fine = n("ShaderNodeTexNoise", 0, Vector=n("ShaderNodeTexCoord", "Object"), Scale=35.0, Detail=2.0)
            col = n.mix(1.0, col, n.ramp(fine, [(.72,) * 3 + (1,), (1.12,) * 3 + (1,)], [.3, .7]), "MULTIPLY")

        # wetness darkens and tightens the highlight, dust greys the upper faces, snow settles on what faces the sky
        if cover:
            col = n.mix(n.math("MULTIPLY", wet, .42 if trans == 0 else .25), col, (0, 0, 0, 1))
            col = n.mix(n.math("MULTIPLY", dust, n.math("MULTIPLY_ADD", up, .3, .35, clamp=True)), col, _lin("a08d70"))
            patchy = n("ShaderNodeTexNoise", 0, Vector=n("ShaderNodeTexCoord", "Object"), Scale=5.0, Detail=3.0)
            lim = n.math("MULTIPLY_ADD", snow, -.62, 1.02)
            f = n.math("MULTIPLY_ADD", n.math("ABSOLUTE", up) if trans else up, .62, n.math("MULTIPLY", patchy, .5))
            f = n.math("MULTIPLY", n("ShaderNodeMapRange", 0, dict(interpolation_type="SMOOTHSTEP"), Value=f, i1=lim, i2=n.math("ADD", lim, .16)), n.math("GREATER_THAN", snow, .01))
            col = n.mix(f, col, _lin("e8edf2"))
            r = n.math("SUBTRACT", rough, n.math("MULTIPLY", wet, rough * .55))
        else:
            r = rough
        s = n("ShaderNodeBsdfPrincipled", 0, Base_Color=col, Roughness=r, Specular_IOR_Level=spec, Normal=normal)
        if trans:
            tc = n("ShaderNodeHueSaturation", 0, Hue=.485, Saturation=1.12, Value=1.35, Color=col)
            s = n("ShaderNodeMixShader", 0, i0=trans, i1=s, i2=n("ShaderNodeBsdfTranslucent", 0, Color=tc))
        if alpha:
            s = n("ShaderNodeMixShader", 0, i0=n.math("GREATER_THAN", alpha, .5), i1=n("ShaderNodeBsdfTransparent", 0), i2=s)
        t.links.new(s, out.inputs[0])
        return m

    @staticmethod
    def _sat(asset):
        return {"island_tree_01": .82, "shrub_01": .8, "grass_medium_01": .85, "grass_bermuda_01": .85, "moss_01": .62}.get(asset, .9)

    @staticmethod
    def _bark(n, uv, dark, mid, light, fu, fv, bump):
        warp = n("ShaderNodeTexNoise", 1, Vector=uv, Scale=6.0, Detail=3.0)
        p = n.vmath("ADD", uv, n.vmath("SCALE", n.vmath("SUBTRACT", warp, (.5, .5, .5)), scale=.10))
        p = n.vmath("MULTIPLY", p, (fu, fv, 1))
        crack = n("ShaderNodeTexVoronoi", "Distance", dict(feature="DISTANCE_TO_EDGE"), Vector=p, Scale=1.0)
        cell = n("ShaderNodeTexVoronoi", "Color", Vector=p, Scale=1.0)
        fine = n("ShaderNodeTexNoise", 0, Vector=p, Scale=3.5, Detail=8.0, Roughness=.68)
        ridge = n("ShaderNodeMapRange", 0, dict(interpolation_type="SMOOTHSTEP"), Value=crack, i1=0.0, i2=.32)
        h = n.math("MULTIPLY", ridge, n.math("MULTIPLY_ADD", fine, .8, .45))
        k = n.math("ADD", n.math("MULTIPLY", h, .75), n.math("MULTIPLY", n("ShaderNodeSeparateXYZ", 0, i0=cell), .22))
        col = n.ramp(k, [dark, mid, light], [.08, .48, .95])
        big = n("ShaderNodeTexNoise", 0, Vector=n("ShaderNodeTexCoord", "Object"), Scale=1.7, Detail=5.0)
        # algae and lichen on the damp side
        col = n.mix(n.ramp(big, [(0, 0, 0, 1), (.42,) * 3 + (1,)], [.52, .74]), col, _lin("6b7258"))
        return col, n("ShaderNodeBump", 0, Strength=1.0, Distance=bump, Height=h)

    # ------------------------------------------------------------ wind
    def _time(self, n):
        return n.math("ADD", n("GeometryNodeInputSceneTime", 0), float(self.wind.t0))

    def _make_wind(self):
        """Branch sway and leaf flutter inside a plant, from the wind_w and tone attributes."""
        g = bpy.data.node_groups.new("VEG_Wind_" + self.uid, "GeometryNodeTree")
        for io in ("INPUT", "OUTPUT"):
            g.interface.new_socket("Geometry", in_out=io, socket_type="NodeSocketGeometry")
        n, w = _N(g), self.wind
        a = n("GeometryNodeInputNamedAttribute", 0, dict(data_type="FLOAT_VECTOR"), Name="wind_w")
        tone = n("GeometryNodeInputNamedAttribute", 0, dict(data_type="FLOAT"), Name="tone")
        sep = n("ShaderNodeSeparateXYZ", None, i0=a)
        sway, phase, flut = sep.outputs
        t = self._time(n)
        osc = lambda hz, k, extra=None: n.math("SINE", n.math("MULTIPLY", TAU, n.math("ADD", n.math("MULTIPLY_ADD", t, w.snap(hz), extra or 0.0), n.math("MULTIPLY", phase, k))))
        s1, s2 = osc(.43, 1.0), osc(.71, 2.0)
        s3 = osc(1.9 + 2.2 * w.strength, 3.0, n.math("MULTIPLY", tone, 5.0))
        S, F = .25 + 4.5 * w.strength, .10 + 2.2 * w.strength
        off = n("ShaderNodeCombineXYZ", 0, X=n.math("MULTIPLY", s1, .8), Y=n.math("MULTIPLY", s2, .55), Z=n.math("MULTIPLY", n.math("MULTIPLY", s1, s2), .35))
        off = n.vmath("SCALE", off, scale=n.math("MULTIPLY", sway, S))
        fl = n.vmath("SCALE", n("ShaderNodeCombineXYZ", 0, X=.45, Y=.3, Z=.8), scale=n.math("MULTIPLY", s3, n.math("MULTIPLY", flut, F)))
        sp = n("GeometryNodeSetPosition", None, Geometry=n("NodeGroupInput", 0), Offset=n.vmath("ADD", off, fl))
        g.links.new(sp.outputs[0], n("NodeGroupOutput", None).inputs[0])
        return g

    def _make_instancer(self):
        """Points -> instances; every plant leans with the travelling gust at its own world position."""
        g = bpy.data.node_groups.new("VEG_Instancer_" + self.uid, "GeometryNodeTree")
        I = lambda name, typ: g.interface.new_socket(name, in_out="INPUT", socket_type=typ)
        I("Geometry", "NodeSocketGeometry")
        self._ids = {k: I(k, t).identifier for k, t in (("Plant", "NodeSocketObject"), ("Bend", "NodeSocketFloat"), ("Hz", "NodeSocketFloat"))}
        g.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
        n, w = _N(g), self.wind
        inp = n("NodeGroupInput", None)
        attr = lambda name, typ: n("GeometryNodeInputNamedAttribute", 0, dict(data_type=typ), Name=name)
        pos = n("ShaderNodeSeparateXYZ", None, i0=n("GeometryNodeInputPosition", 0))
        t, tot = self._time(n), 0.5
        for om, kx, ky, wt in w.waves():
            ph = n.math("ADD", n.math("MULTIPLY", pos.outputs[0], kx), n.math("MULTIPLY_ADD", pos.outputs[1], ky, n.math("MULTIPLY", t, -om)))
            tot = n.math("MULTIPLY_ADD", n.math("SINE", ph), wt / 2, tot)
        rnd = attr("rnd", "FLOAT")
        own = n.math("SINE", n.math("MULTIPLY", TAU, n.math("MULTIPLY_ADD", t, inp.outputs["Hz"], rnd)))
        ang = n.math("MULTIPLY", inp.outputs["Bend"], n.math("ADD", n.math("MULTIPLY_ADD", tot, w.gust, 1 - w.gust), n.math("MULTIPLY", own, .22)))
        ang = n.math("MULTIPLY", ang, n.math("MULTIPLY_ADD", rnd, .5, .75))
        ax = (-math.sin(w.heading), math.cos(w.heading), 0.0)
        lean = n("FunctionNodeAxisAngleToRotation", 0, Axis=ax, Angle=ang)
        rot = n("FunctionNodeRotateRotation", 0, dict(rotation_space="GLOBAL"), i0=n("FunctionNodeEulerToRotation", 0, i0=attr("rot", "FLOAT_VECTOR")), i1=lean)
        ob = n("GeometryNodeObjectInfo", "Geometry", dict(transform_space="ORIGINAL"), Object=inp.outputs["Plant"], As_Instance=True)
        pts = n("GeometryNodeMeshToPoints", 0, i0=inp.outputs[0])
        ins = n("GeometryNodeInstanceOnPoints", 0, Points=pts, Instance=ob, Rotation=rot, Scale=n("ShaderNodeCombineXYZ", 0, X=attr("size", "FLOAT"), Y=attr("size", "FLOAT"), Z=attr("size", "FLOAT")))
        g.links.new(ins, n("NodeGroupOutput", None).inputs[0])
        return g

    # ------------------------------------------------------------ geometry
    def state(self, species):
        s = self.states.get(species)
        if s and s not in SPECIES[species]["states"]:
            raise ValueError(f"{species} has no state {s!r}; it has {SPECIES[species]['states']}")
        return s or resolve_state(species, self.season)

    def asset(self, species, variant=0, lod=0):
        """Source object, built once; hidden from render."""
        key = (species, variant % SPECIES[species]["variants"], lod)
        if key in self._assets:
            return self._assets[key]
        import vegetation_plants as plants
        m = plants.make(species, key[1], lod, self.state(species), self.snow)
        a = m.arrays()
        me = bpy.data.meshes.new(f"VEG_{species}_{key[1]}_L{lod}")
        nf = len(a["sizes"])
        me.vertices.add(len(a["v"])); me.vertices.foreach_set("co", a["v"].astype("f4").ravel())
        me.loops.add(len(a["loops"])); me.loops.foreach_set("vertex_index", a["loops"].astype("i4"))
        me.polygons.add(nf); me.polygons.foreach_set("loop_start", (np.cumsum(a["sizes"]) - a["sizes"]).astype("i4"))
        me.polygons.foreach_set("material_index", a["mat"].astype("i4"))
        me.polygons.foreach_set("use_smooth", a["smooth"])
        me.uv_layers.new(name="UVMap").data.foreach_set("uv", a["uv"].astype("f4").ravel())
        me.attributes.new("tone", "FLOAT", "POINT").data.foreach_set("value", a["tone"].astype("f4"))
        if lod == 0:
            me.attributes.new("wind_w", "FLOAT_VECTOR", "POINT").data.foreach_set("vector", a["wind"].astype("f4").ravel())
        me.update(calc_edges=False)
        me.validate()
        for s in a["slots"]:
            me.materials.append(self.material(s))
        o = bpy.data.objects.new(me.name, me)
        o.hide_render = True
        self.col.objects.link(o)
        if lod == 0 and species not in RIGID and self.wind.speed > 0:
            o.modifiers.new("Wind", "NODES").node_group = self._wind_tree
        self._assets[key] = o
        self._counts[key] = [m.tris(), 0]
        return o

    def hero(self, species, xyz, yaw=0.0, scale=1.0, variant=0, lod=0):
        """One visible plant sharing the asset's mesh and wind."""
        return self.place(place_one(species, xyz, yaw, scale, variant), lod=lod, name="Hero")[0]

    def place(self, P, camera_path=None, name="Veg", guard=None, lod=None, cull=True):
        if guard is not None and len(guard.violations(P)):
            raise ValueError(f"{len(guard.violations(P))} plants break the road clearance; use guard.apply(P)")
        if not len(P):
            return []
        L = np.full(len(P), lod) if lod is not None else assign_lod(P, camera_path, self.quality)
        if not cull:
            L = np.where(L < 0, 3, L)
        g, out = np.random.default_rng([self.seed, len(P)]), []
        rnd = g.random(len(P))
        # yaw first, then a lean toward tilt_dir
        ct, st, d = np.cos(P.tilt), np.sin(P.tilt), P.tilt_dir
        q1 = np.stack([np.cos(P.yaw / 2), 0 * d, 0 * d, np.sin(P.yaw / 2)], 1)
        q2 = np.stack([np.cos(P.tilt / 2), -np.sin(d) * np.sin(P.tilt / 2), np.cos(d) * np.sin(P.tilt / 2), 0 * d], 1)
        w = q2[:, 0] * q1[:, 0]
        x = q2[:, 1] * q1[:, 0] + q2[:, 2] * q1[:, 3]
        y = q2[:, 2] * q1[:, 0] - q2[:, 1] * q1[:, 3]
        z = q2[:, 0] * q1[:, 3]
        eul = np.stack([np.arctan2(2 * (w * x + y * z), 1 - 2 * (x * x + y * y)), np.arcsin(np.clip(2 * (w * y - z * x), -1, 1)), np.arctan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z))], 1)
        variants = P.variant % np.array([SPECIES[s]["variants"] for s in P.species])
        # The full-detail meshes dominate memory; yaw, scale, lean and per-plant colour hide two shapes at close range.
        tall = np.isin([SPECIES[s]["kind"] for s in P.species], ("conifer", "broadleaf", "palm")) & (L >= 0) & (L < 2)
        variants = np.where(tall, variants % self.hero_variants, variants)
        for sp, v, l in sorted(set(zip(P.species.tolist(), variants.tolist(), L.tolist()))):
            if l < 0:
                continue
            i = np.flatnonzero((P.species == sp) & (variants == v) & (L == l))
            src = self.asset(sp, v, l)
            me = bpy.data.meshes.new(f"VEG_{name}_{sp}_{v}_L{l}")
            me.vertices.add(len(i)); me.vertices.foreach_set("co", P.pos[i].astype("f4").ravel())
            me.attributes.new("rot", "FLOAT_VECTOR", "POINT").data.foreach_set("vector", eul[i].astype("f4").ravel())
            me.attributes.new("size", "FLOAT", "POINT").data.foreach_set("value", P.scale[i].astype("f4"))
            me.attributes.new("rnd", "FLOAT", "POINT").data.foreach_set("value", rnd[i].astype("f4"))
            o = bpy.data.objects.new(me.name, me)
            self.col.objects.link(o)
            m = o.modifiers.new("Instances", "NODES")
            m.node_group = self._inst_tree
            bend, hz = BEND[SPECIES[sp]["kind"]]
            m[self._ids["Plant"]] = src
            m[self._ids["Bend"]] = 0.0 if sp in RIGID else bend * self.wind.strength
            m[self._ids["Hz"]] = self.wind.snap(hz)
            self._counts[sp, v, l][1] += len(i)
            out.append(o)
        return out

    def stats(self):
        c = self._counts.values()
        return dict(meshes=len(c), tris_in_memory=int(sum(t for t, _ in c)), instances=int(sum(k for _, k in c)), tris_instanced=int(sum(t * k for t, k in c)))
