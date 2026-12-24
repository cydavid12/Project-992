"""Showpieces, Blender side: materials, volumes, point clouds, glowing lines, lamps, and the Event base class."""
import math
import os
import tempfile

import bpy
import numpy as np
from mathutils import Matrix, Vector

import celebrations as C
import incidents_fx as X
import showpieces_core as K

CACHE = os.environ.get("P992_SHOWPIECE_CACHE") or os.path.join(tempfile.gettempdir(), "p992_showpieces")
new, geo = X._new, X._geo


# ------------------------------------------------------------------------------------------------ materials
def surface(name, col, rough=.6, metal=0., bump=.25, scale=3., wear=.35, dark=.45, spec=.5, sss=0., streak=1., coat=0., panels=0.):
    """Painted, stony or icy surface with grime, wear and optional panel joints. Object space, metres."""
    m, n = new("SHOW_" + name)
    if n:
        p = n("TexCoord", _out="Object"); q = n("VectorMath", _set=dict(operation="MULTIPLY"), i0=p, i1=(1., 1., 1. / streak)); a = n("TexNoise", Vector=q, Scale=scale, Detail=7., Roughness=.62); b = n("TexNoise", Vector=p, Scale=scale * 11, Detail=3.); f = n.m("MULTIPLY", n.ramp(a, .38, .72), wear); c = n.mix(f, col, tuple(x * dark for x in col)); h = n.m("ADD", a, n.m("MULTIPLY", b, .25)); r = n.m("ADD", rough, n.m("MULTIPLY", f, .22))
        if panels:                                           # thin recessed joints of sheet panels, laid out in x-z and y-z
            w = n("SeparateXYZ", Vector=p); sx = w.node; u = n.m("ADD", sx.outputs[0], n.m("MULTIPLY", sx.outputs[1], .83)); br = n("TexBrick", _out="Fac", Vector=n("CombineXYZ", X=u, Y=sx.outputs[2]), Scale=1., Mortar_Size=.012, Mortar_Smooth=.2, Brick_Width=panels * 1.7, Row_Height=panels); c = n.mix(br, c, tuple(x * .22 for x in col)); h = n.m("SUBTRACT", h, n.m("MULTIPLY", br, 1.5))
        kw = dict(Subsurface_Weight=sss, Subsurface_Radius=(.4, .8, 1.2), Subsurface_Scale=.6) if sss else {}
        n.out(n("BsdfPrincipled", Base_Color=c, Roughness=r, Metallic=metal, Specular_IOR_Level=spec, Coat_Weight=coat, Coat_Roughness=.08, Normal=n("Bump", Strength=bump, Distance=.03 / max(scale, .05) ** .5, Height=h), **kw))
    return m


def light_mat(name, col, off=(.02, .02, .02), power=6., attr="lit", sampled=False):
    """Emitter driven by the object's property `lit` (0..1+)."""
    m, n = new("SHOW_" + name)
    if n:
        n.out(n("BsdfPrincipled", Base_Color=off, Roughness=.2, Emission_Color=col, Emission_Strength=n.m("MULTIPLY", n.attr(attr), power))); m["p992_nohaze"] = True
        m.cycles.emission_sampling = "FRONT" if sampled else "NONE"
    return m


def volume_mat(name, col, density=1., aniso=.3, glow=(1., .35, .08), glow_gain=0.):
    m = bpy.data.materials.get("SHOW_V_" + name)
    if m is None:
        m = bpy.data.materials.new("SHOW_V_" + name); m.use_nodes = True; n = X._N(m.node_tree); k = dict(Color=col, Density=density, Anisotropy=aniso)
        if glow_gain:
            k.update(Emission_Color=glow, Emission_Strength=n.m("MULTIPLY", geo(n, "glow"), glow_gain))
        v = n("VolumePrincipled", **k); o = n.t.nodes.new("ShaderNodeOutputMaterial"); n.t.links.new(v, o.inputs["Volume"])
    return m


def water_mat(name="spray", col=(.93, .95, .97), glow=False, soft=.55):
    """Aerated drops: bright, slightly see-through. With `glow` the point colour adds light from lamps in the water."""
    m, n = new("SHOW_P_" + name)
    if n:
        s = n("MixShader", Fac=soft, i1=n("BsdfTranslucent", Color=col), i2=n("BsdfDiffuse", Color=col))
        if glow:
            s = n("AddShader", i0=s, i1=n("Emission", Color=geo(n, "glow", "Color"), Strength=1.))
        n.out(s); m.cycles.emission_sampling = "NONE"; m["p992_nohaze"] = True
    return m


# ------------------------------------------------------------------------------------------------ objects
def mesh_ob(name, M, mats, parent=None, col=None):
    """mats: {material name in M: material}"""
    V, F = np.concatenate(M.V), np.concatenate(M.F); names = sorted(set(M.M)); ix = {q: i for i, q in enumerate(names)}; me = X.raw_mesh("SHOW_" + name, V, F, [mats[q] for q in names], np.array([ix[q] for q in M.M])); me.polygons.foreach_set("use_smooth", np.concatenate(M.S)); return X.obj("SHOW_" + name, me, parent, col)


class Volume:
    """One OpenVDB grid pair (density, glow) for the frame. Hidden when empty."""

    def __init__(self, name, billow, mat, parent=None, col=None):
        self.name, self.b = name, billow; self.d = bpy.data.volumes.new("SHOW_" + name); self.ob = X.obj("SHOW_" + name, self.d, parent, col); self.d.materials.append(mat); self.ob.hide_render = True; self.old = None

    def pose(self, t, tag):
        import openvdb
        q = self.b.grid(t); self.ob.hide_render = q is None or float(q[2].max()) < 1e-5
        if self.ob.hide_render:
            return
        lo, h, D, W = q; gs = []
        for a, nm in ((D, "density"), (W, "glow")):
            if a is not None:
                g = openvdb.FloatGrid(); g.copyFromArray(a, tolerance=float(a.max()) * .004); g.name = nm; g.transform = openvdb.createLinearTransform([[h, 0, 0, 0], [0, h, 0, 0], [0, 0, h, 0], [*map(float, lo), 1]]); gs.append(g)
        os.makedirs(CACHE, exist_ok=True); f = os.path.join(CACHE, f"{self.name}_{os.getpid()}_{tag}.vdb"); openvdb.write(f, grids=gs); self.d.filepath = f; self.d.grids.load()
        if self.old and self.old != f and os.path.exists(self.old):
            os.remove(self.old)
        self.old = f


class Points:
    """Point cloud, a new datablock per frame (resizing a rendered one crashes Blender 5.1.2): set(P, R, colour or None)."""

    def __init__(self, name, mat, parent=None, col=None):
        self.name, self.mat, self.parent = name, mat, parent; self.d = bpy.data.pointclouds.new("SHOW_" + name); self.d.materials.append(mat); self.ob = X.obj("SHOW_" + name, self.d, parent, col)

    def set(self, P, R, C_=None):
        n = len(P); self.ob.hide_render = n == 0
        if not n:
            return
        old = self.d; d = self.d = bpy.data.pointclouds.new("SHOW_" + self.name); d.materials.append(self.mat); self.ob.data = d; bpy.data.pointclouds.remove(old); d.resize(n); d.attributes["position"].data.foreach_set("vector", np.asarray(P, np.float32).ravel())
        for nm, ty, q, w in (("radius", "FLOAT", "value", np.broadcast_to(np.asarray(R, np.float32), (n,))), ("glow", "FLOAT_COLOR", "color", None if C_ is None else np.column_stack([C_, np.ones(n)]).astype(np.float32))):
            if w is not None:
                a = d.attributes.get(nm) or d.attributes.new(nm, ty, "POINT"); a.data.foreach_set(q, np.ascontiguousarray(w).ravel())
        d.update_tag(); self.ob.update_tag()


def lamp(name, kind, parent=None, col=None, color=(1, 1, 1), size=1., energy=0., at=(0, 0, 0), aim=None, visible=False, **k):
    d = bpy.data.lights.new("SHOW_" + name, kind); d.color = color; d.energy = energy
    if kind == "AREA":
        d.size = size
    elif kind != "SUN":
        d.shadow_soft_size = size
    for q, v in k.items():
        setattr(d, q, v)
    o = X.obj("SHOW_" + name, d, parent, col); o.location = at; o.visible_camera = o.visible_glossy = visible
    if aim is not None:
        o.rotation_euler = (Vector(at) - Vector(aim)).to_track_quat("Z", "Y").to_euler()
    return o


class Event:
    """Base. Local frame: +Y away from the viewer's side, +X right of someone looking along +Y, z = 0 ground. All state comes from the frame number.
    T = length in seconds; space = (x0, x1, y0, y1, z1) metres kept free; view = best distance; rest = what stays visible outside the event."""
    T = 10.; space = (0, 0, 0, 0, 0); view = 100.; rest = "nothing"

    def __init__(self, scene, camera, at=(0, 0, 0), heading=0., t0=0., seed=0, gain=1., collection=None, fps=30, frame0=1, **k):
        self.sc, self.cam, self.t0, self.seed, self.gain, self.col, self.fps, self.f0 = scene, camera, t0, seed, gain, collection, fps, frame0; self.root = X.obj("SHOW_" + type(self).__name__, None, None, collection); self.root.location = at; self.root.rotation_euler = (0, 0, heading); self.M = np.array(Matrix.Translation(at) @ Matrix.Rotation(heading, 4, "Z")); self.build(**k)

    def pose(self, frame):
        self.frame = frame; self.at(float(frame - self.f0) / self.fps - self.t0)

    def world(self, P):
        return np.asarray(P, float) @ self.M[:3, :3].T + self.M[:3, 3]

    def eye(self):
        bpy.context.view_layer.update(); return np.array(self.cam.matrix_world.translation), self.cam.data.angle / self.sc.render.resolution_x

    def ribbons(self, name):
        return C.Ribbons("SHOW_" + name, self.col)

    def draw(self, rib, groups):
        cam, px = self.eye(); rib.set([(self.world(g[0]), g[1], g[2] if len(g) > 2 else None) for g in groups], cam, px)

    def put(self, ob, T):
        ob.matrix_local = Matrix(np.asarray(T).tolist())

    def lit(self, ob, v, key="lit"):
        ob[key] = float(v); ob.update_tag()
