"""Blender side of World/incidents.py: vehicles, crumple, skid marks, debris, smoke and water, lamps, aftermath sets.
Scene.pose(frame) sets everything for one frame from nothing but the frame number; call it before rendering that frame."""
import math
import os
import tempfile

import bpy
import numpy as np
from mathutils import Matrix

import incidents_props as props
import incidents_sim as S
import traffic
from traffic import _N, _linear

CACHE = os.environ.get("P992_INCIDENT_CACHE") or os.path.join(tempfile.gettempdir(), "p992_incidents")


# ------------------------------------------------------------------------------------------------ materials
def _geo(n, name, out="Fac"):
    """Mesh attribute (traffic's n.attr reads object properties)."""
    k = n.t.nodes.new("ShaderNodeAttribute"); k.attribute_type, k.attribute_name = "GEOMETRY", name; return k.outputs[out]


def _new(name):
    m = bpy.data.materials.get(name)
    if m:
        return m, None
    m = bpy.data.materials.new(name); m.use_nodes = True
    return m, _N(m.node_tree)


PLAIN = {"Bed": ((.10, .085, .07), .75, 0), "Livery": ((.012, .022, .06), .3, 0), "Cone": ((.75, .10, .012), .45, 0), "Galv": ((.42, .43, .44), .42, .85), "Hydrant": ((.42, .035, .02), .38, 0),
         "HydrantCap": ((.50, .50, .48), .35, .6), "Card": ((.36, .235, .125), .85, 0), "ParcelTape": ((.42, .30, .15), .25, 0), "Crate": ((.46, .31, .17), .8, 0), "Lemon": ((.80, .52, .02), .42, 0), "Twine": ((.10, .17, .35), .7, 0),
         "LensRed2": ((.35, .008, .006), .15, 0), "Broken": ((.012, .012, .013), .8, 0), "Bare": ((.38, .39, .40), .42, .9)}


def register_materials():
    """Extra Traffic_* materials, so traffic's own mesh code finds them by name."""
    for k, (c, r, me) in PLAIN.items():
        m, n = _new("Traffic_" + k)
        if n:
            obj = _geo(n, "rest", "Vector"); q = n("TexNoise", Vector=n("TexCoord", _out="Object") if k in ("Bed", "Livery", "Cone", "Galv", "Hydrant", "HydrantCap") else obj, Scale=9., Detail=5., Roughness=.65)
            f = n.ramp(q, .35, .70); col = n.mix(n.m("MULTIPLY", f, .45), c, tuple(x * .45 for x in c)); n.out(n("BsdfPrincipled", Base_Color=col, Roughness=n.m("ADD", r, n.m("MULTIPLY", f, .15)), Metallic=float(me)))
    for k, ch in (("BeaconL", "lamp_blue_l"), ("BeaconR", "lamp_blue_r")):
        m, n = _new("Traffic_" + k)
        if n:
            n.out(n("BsdfPrincipled", Base_Color=(.02, .05, .30), Roughness=.12, Emission_Color=(.02, .10, 1.), Emission_Strength=n.m("MULTIPLY", n.m("MULTIPLY", n.attr(ch), n.attr("gain")), 85.)))
    m, n = _new("Traffic_Sleeve")                           # reflective sleeve: returns light towards its source, approximated by a bright face-on lobe
    if n:
        n.out(n("BsdfPrincipled", Base_Color=(.80, .81, .82), Roughness=.35, Metallic=.25))
    m, n = _new("Traffic_Reflect")
    if n:
        n.out(n("BsdfPrincipled", Base_Color=(.62, .60, .10), Roughness=.35))
    m, n = _new("Traffic_Tail3")
    if n:
        n.out(n("BsdfPrincipled", Base_Color=(.60, .02, .01), Roughness=.3, Emission_Color=(1., .03, .01), Emission_Strength=.12))
    m, n = _new("Traffic_Granule")
    if n:                                                   # tempered glass granules: thin clear look, bright glints, cheap
        f = n("LayerWeight", _out="Fresnel", Blend=.35); g = n("MixShader", Fac=n.m("ADD", .22, n.m("MULTIPLY", f, .6)), i1=n("BsdfTransparent", Color=(.72, .84, .80)), i2=n("BsdfGlossy", Color=(.95, 1., .98), Roughness=.05)); n.out(n("MixShader", Fac=.22, i1=g, i2=n("BsdfDiffuse", Color=(.55, .66, .62))))
    m, n = _new("Traffic_Hay")
    if n:
        r = _geo(n, "rest", "Vector"); a = n("TexNoise", Vector=n("VectorMath", _set=dict(operation="MULTIPLY"), i0=r, i1=(3., 40., 26.)), Scale=2.2, Detail=5.); n.out(n("BsdfPrincipled", Base_Color=n.mix(n.ramp(a, .3, .7), (.20, .125, .035), (.60, .43, .16)), Roughness=.9, Normal=n("Bump", Strength=.9, Distance=.02, Height=a)))
    m, n = _new("Traffic_SnowChunk")
    if n:
        n.out(n("BsdfPrincipled", Base_Color=(.86, .89, .93), Roughness=.6, Subsurface_Weight=.35, Subsurface_Radius=(.05, .06, .08), Subsurface_Scale=.4))


def _hazard_free(m):
    m["p992_nohaze"] = True; return m


def mark_material():
    m, n = _new("INC_Skid")
    if n:
        born, dark, u, s = _geo(n, "born"), _geo(n, "dark"), _geo(n, "across"), _geo(n, "along"); now = n.t.nodes.new("ShaderNodeAttribute"); now.attribute_type, now.attribute_name = "OBJECT", "now"
        on = n.m("LESS_THAN", born, now.outputs["Fac"]); edge = n.ramp(n.m("ABSOLUTE", u), 1., .72)
        rib = n("TexNoise", Vector=n("CombineXYZ", X=n.m("MULTIPLY", u, 5.), Y=n.m("MULTIPLY", s, .35)), Scale=2.2, Detail=3.); grit = n("TexNoise", Vector=n("TexCoord", _out="Object"), Scale=85., Detail=2.)
        a = n.m("MULTIPLY", n.m("MULTIPLY", on, edge), n.m("MULTIPLY", dark, n.m("MULTIPLY", n.ramp(rib, .18, .62), n.ramp(grit, .28, .60)))); col = _geo(n, "tint", "Color")
        n.out(n("MixShader", Fac=n.m("MULTIPLY", a, .88, clamp=True), i1=n("BsdfTransparent"), i2=n("BsdfPrincipled", Base_Color=col, Roughness=.62)))
    return m


def patch_material(kind):
    """Wet film or blown dust over whatever road lies below. Edges break up with noise; `now` can grow a puddle."""
    m, n = _new("INC_Patch_" + kind)
    if n:
        e = _geo(n, "inside"); born = _geo(n, "born"); now = n.t.nodes.new("ShaderNodeAttribute"); now.attribute_type, now.attribute_name = "OBJECT", "now"; p = n("TexCoord", _out="Object")
        big, small = n("TexNoise", Vector=p, Scale=.45, Detail=5., Roughness=.6), n("TexNoise", Vector=n("VectorMath", _set=dict(operation="MULTIPLY"), i0=p, i1=(1., .13, 1.)) if kind == "dust" else p, Scale=3.2 if kind == "dust" else 7., Detail=7., Roughness=.7); grow = n.ramp(n.m("SUBTRACT", now.outputs["Fac"], n.m("ADD", born, n.m("MULTIPLY", big, 1.5))), 0., .5)
        f = n.m("MULTIPLY", grow, n.ramp(n.m("ADD", e, n.m("MULTIPLY", n.m("SUBTRACT", big, .5), 2.6)), .25, .62))
        if kind == "dust":
            f = n.m("MULTIPLY", f, n.m("ADD", .22, n.m("MULTIPLY", n.ramp(small, .25, .8), .55))); sh = n("BsdfDiffuse", Color=(.44, .32, .20))
        else:                                                # film darkens the road and fills its texture
            wave = n("Bump", Strength=.12, Distance=.004, Height=small); f = n.m("MULTIPLY", f, .97)
            sh = n("MixShader", Fac=n.m("ADD", .03, n.m("MULTIPLY", n.m("POWER", n("LayerWeight", _out="Facing", Blend=.5), 4.6), .95)), i1=n("BsdfTransparent", Color=(.42, .42, .43)), i2=n("BsdfGlossy", Roughness=.045, Color=(1., 1., 1.), Normal=wave))
        n.out(n("MixShader", Fac=f, i1=n("BsdfTransparent"), i2=sh))
    return m


def volume_material(name, color, density, aniso=.25):
    m, n = _new("INC_Vol_" + name)
    if n:
        v = n.t.nodes.new("ShaderNodeVolumePrincipled"); v.inputs["Color"].default_value = (*color, 1); v.inputs["Density"].default_value = density; v.inputs["Anisotropy"].default_value = aniso
        o = n.t.nodes.new("ShaderNodeOutputMaterial"); n.t.links.new(v.outputs[0], o.inputs["Volume"])
    return m


def snow_material():
    m, n = _new("INC_Snow")
    if n:
        p = n("TexCoord", _out="Object"); a = n("TexNoise", Vector=p, Scale=3., Detail=8., Roughness=.62); b = n("TexNoise", Vector=p, Scale=34., Detail=4.); dirty = n.m("MULTIPLY", _geo(n, "grime"), n.ramp(a, .35, .7))
        n.out(n("BsdfPrincipled", Base_Color=n.mix(dirty, (.84, .87, .91), (.30, .28, .26)), Roughness=.62, Subsurface_Weight=.25, Subsurface_Radius=(.06, .07, .09), Subsurface_Scale=.5, Normal=n("Bump", Strength=.55, Distance=.03, Height=n.m("ADD", a, n.m("MULTIPLY", b, .35)))))
    return m


# ------------------------------------------------------------------------------------------------ mesh helpers
def raw_mesh(name, V, F, mats=(), mi=None, smooth=False, attrs=None):
    me = bpy.data.meshes.new(name); V, F = np.asarray(V, np.float32), np.asarray(F, np.int32); k = F.shape[1]
    me.vertices.add(len(V)); me.vertices.foreach_set("co", V.ravel()); me.loops.add(k * len(F)); me.loops.foreach_set("vertex_index", F.ravel()); me.polygons.add(len(F)); me.polygons.foreach_set("loop_start", np.arange(0, k * len(F), k, dtype=np.int32))
    for m in mats:
        me.materials.append(m)
    if mi is not None:
        me.polygons.foreach_set("material_index", np.asarray(mi, np.int32))
    me.polygons.foreach_set("use_smooth", np.full(len(F), bool(smooth)))
    for q, a in (attrs or {}).items():
        a = np.asarray(a, np.float32); t, f = ("FLOAT", "value") if a.ndim == 1 else ("FLOAT_VECTOR", "vector") if a.shape[1] == 3 else ("FLOAT_COLOR", "color"); me.attributes.new(q, t, "POINT").data.foreach_set(f, a.ravel())
    me.update(calc_edges=True); return me


def obj(name, me, parent=None, col=None):
    o = bpy.data.objects.new(name, me); (col or bpy.context.scene.collection).objects.link(o); o.parent = parent; return o


def lod_material(m):
    return traffic.material(m)


class Swarm:
    """All loose pieces of one kind in one mesh. Positions are rebuilt for the frame and carry a velocity attribute for motion blur."""

    def __init__(self, name, pieces, kind, parent, col, ride=None, seed=0, paint=(.4, .4, .4), sx=1):
        self.p, self.ride = pieces, ride; T = props.template(kind, seed); g = np.random.default_rng([seed, 21]); pick = g.integers(0, len(T), pieces.n); V, F, M, own, rest = [], [], [], [], []; k = 0
        for i in range(pieces.n):
            m = T[pick[i]]; V.append(m.V); F.append(m.F + k); M.append(m.M); own.append(np.full(len(m.V), i)); rest.append(m.V * pieces.half[i] + i * 1.7); k += len(m.V)
        self.L, self.own = np.concatenate(V) * pieces.half[np.concatenate(own)], np.concatenate(own); names, mi = np.unique(np.concatenate(M).astype(str), return_inverse=True)
        mats = [traffic.material(q) for q in names]; self.me = raw_mesh("INC_" + name, self.L, np.concatenate(F), mats, mi.ravel(), kind in ("lemon", "snow", "hydrant"), dict(rest=np.concatenate(rest), velocity=np.zeros_like(self.L)))
        self.ob = obj("INC_" + name, self.me, parent, col); self.ob["paint"], self.ob["metal"], self.ob["dirt"], self.ob["wet"], self.ob["gain"] = list(map(float, paint)), .3, .35, 0., 1.

    def verts(self, t):
        P, R, v, on = self.p.at(t); P, R = P.astype(float), R.astype(float); hide = ~on
        if self.ride is not None:
            h, hq = self.p.home, S.qmat(self.p.home_q); M, o = self.ride(t); k = ~on; P[k] = h[k] @ M.T + o; R[k] = np.einsum("ij,njk->nik", M, hq[k]); hide = np.zeros(self.p.n, bool)
        X = np.einsum("nij,nj->ni", R[self.own], self.L) + P[self.own]; X[hide[self.own]] = (0, 0, -60); return X

    def pose(self, t):
        a, b, c = (self.verts(t + d) for d in (-.008, 0., .008)); v = (c - a) / .016; v[np.linalg.norm(v, axis=1) > 80] = 0
        self.me.vertices.foreach_set("co", b.astype(np.float32).ravel()); self.me.attributes["velocity"].data.foreach_set("vector", v.astype(np.float32).ravel()); self.me.update()


class Plume:
    """Smoke, dust, powder or mist as a small OpenVDB grid for the frame."""

    def __init__(self, name, puffs, color, density, parent, col, voxel=.14, detail=1., aniso=.25):
        self.name, self.puffs, self.voxel, self.detail = name, puffs, voxel, detail; self.vol = bpy.data.volumes.new("INC_" + name); self.ob = obj("INC_" + name, self.vol, parent, col)
        self.vol.materials.append(volume_material(name, color, density, aniso)); self.ob.hide_render = True; self.files = []

    def pose(self, t, tag):
        import openvdb
        q = self.puffs.grid(t, self.voxel, detail=self.detail); self.ob.hide_render = self.ob.hide_viewport = q is None or float(q[2].max()) < .004
        if self.ob.hide_render:
            return
        lo, h, D = q; g = openvdb.FloatGrid(); g.copyFromArray(D, tolerance=.002); g.name = "density"; g.transform = openvdb.createLinearTransform([[h, 0, 0, 0], [0, h, 0, 0], [0, 0, h, 0], [*map(float, lo), 1]])
        os.makedirs(CACHE, exist_ok=True); f = os.path.join(CACHE, f"{self.name}_{os.getpid()}_{tag}.vdb"); openvdb.write(f, grids=[g]); self.vol.filepath = f; self.vol.grids.load()
        for old in self.files[:-1]:                          # keep only the grid in use
            if old != f and os.path.exists(old):
                os.remove(old)
        self.files = [*self.files[-1:], f]


# ------------------------------------------------------------------------------------------------ crumple
def crumple(ob, car, sim, seed=0, top=.85, amount=1., dead=None):
    """Make a damaged copy of one mesh object that belongs to a car: a shape key moves the panels by the crush found at the outline, folds the metal,
    lamps and glass in the zone go dark, paint is scraped to metal. `car` is the object whose local frame is the car frame. Returns the mesh or None."""
    if sim.dmax.max() < .015:
        return None
    M = np.array(car.matrix_world.inverted() @ ob.matrix_world); src = ob.data; n = len(src.vertices); co = np.empty(3 * n, np.float32); src.vertices.foreach_get("co", co); co = co.reshape(-1, 3); W = co @ M[:3, :3].T + M[:3, 3]
    q = W[:, :2] - [0, sim.b]; rim, nn, D = sim.rim, sim.rim_n, sim.dmax * amount; d, nv, deep = np.empty(n), np.empty((n, 2)), np.empty(n)
    for a in range(0, n, 50000):                             # in blocks: a full table of distances does not fit in memory for dense bodies
        p = q[a:a + 50000]; d2 = ((p[:, None] - rim[None]) ** 2).sum(-1); w = np.exp(-(d2 - d2.min(1)[:, None]) / (2 * .20 ** 2)); w /= w.sum(1, keepdims=True); v = w @ nn; v /= np.linalg.norm(v, axis=1, keepdims=True) + 1e-9
        d[a:a + 50000], nv[a:a + 50000], deep[a:a + 50000] = w @ D, v, np.einsum("ij,ij->i", (w @ rim) - p, v).clip(0)
    zone = 2.4 * d + .18; f = np.clip(1 - deep / zone, 0, 1); f = f * f * (3 - 2 * f); hz = S.smooth(top + .45, top - .05, W[:, 2]); push = d * f * hz
    if push.max() < .012:
        return None
    g = np.random.default_rng([seed, 88]); fold = 0.
    for _ in range(7):                                       # sharp folds, not ripples
        k = g.normal(0, 1, 3) * [1, 1, .7]; k /= np.linalg.norm(k); lam = g.uniform(.10, .34); fold = fold + (np.abs(((W @ k) / lam + g.uniform()) % 1 - .5) * 4 - 1) * lam
    fold = fold / 7 * 1.35; hurt = np.clip(push / .10, 0, 1); disp = np.zeros_like(W); disp[:, :2] = -nv * (push + fold * hurt * .55)[:, None]; disp[:, 2] = fold * hurt * .45 + push * .42 * S.smooth(.55, .95, W[:, 2]) * np.sin(np.clip(deep / (zone + 1e-6), 0, 1) * math.pi) - push * .10
    me = src.copy(); me.name = src.name + "_hit"; out = (W + disp - M[:3, 3]) @ np.linalg.inv(M[:3, :3]).T
    a = me.attributes.get("scrape") or me.attributes.new("scrape", "FLOAT", "POINT"); touch = S.smooth(.10, .015, deep) * S.smooth(.01, .05, d) * hz; a.data.foreach_set("value", touch.astype(np.float32)); names = [m.name if m else "" for m in me.materials]
    mi = np.empty(len(me.polygons), np.int32); me.polygons.foreach_get("material_index", mi); lv = np.empty(len(me.loops), np.int32); me.loops.foreach_get("vertex_index", lv); ls = np.empty(len(me.polygons), np.int32); me.polygons.foreach_get("loop_start", ls); face = hurt[lv[ls]]
    lamp = [i for i, x in enumerate(names) if any(x.endswith(s) for s in ("Head", "Head2", "Drl", "TurnL", "TurnR", "LensClear", "LensRed", "Brake", "Tail", "Reverse", "LampBowl"))]; body = [i for i, x in enumerate(names) if x.endswith(("Skin", "Hair", "Cloth", "ClothDark"))]
    gone = np.isin(mi, lamp) & (face > .35); me.materials.append(traffic.material("Broken")); mi[gone] = len(me.materials) - 1; me.polygons.foreach_set("material_index", mi)
    for i, x in enumerate(names):
        if "Paint" in x or "Livery" in x:
            me.materials[i] = _scraped(me.materials[i])
    me.shape_keys or None; o = bpy.data.objects.new("tmp", me); o.shape_key_add(name="Basis"); k = o.shape_key_add(name="crush"); k.data.foreach_set("co", out.astype(np.float32).ravel()); bpy.data.objects.remove(o); me.update(); return me


def _scraped(mat):
    """Copy of a paint material with scratches to bare metal where `scrape` is high."""
    name = mat.name + "_scraped"; m = bpy.data.materials.get(name)
    if m:
        return m
    m = mat.copy(); m.name = name; t = m.node_tree; out = next(k for k in t.nodes if k.type == "OUTPUT_MATERIAL"); old = out.inputs["Surface"].links[0].from_socket
    a = t.nodes.new("ShaderNodeAttribute"); a.attribute_name = "scrape"; c = t.nodes.new("ShaderNodeTexCoord"); mp = t.nodes.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (30, 3, 55); q = t.nodes.new("ShaderNodeTexNoise"); q.inputs["Scale"].default_value = 1.4; q.inputs["Detail"].default_value = 5
    r = t.nodes.new("ShaderNodeMapRange"); r.inputs["From Min"].default_value, r.inputs["From Max"].default_value = .46, .54; x = t.nodes.new("ShaderNodeMath"); x.operation = "MULTIPLY"; b = t.nodes.new("ShaderNodeBsdfPrincipled"); b.inputs["Base Color"].default_value = (.30, .30, .31, 1); b.inputs["Roughness"].default_value = .5; b.inputs["Metallic"].default_value = .6; mx = t.nodes.new("ShaderNodeMixShader")
    for p, s in ((c.outputs["Object"], mp.inputs["Vector"]), (mp.outputs[0], q.inputs["Vector"]), (q.outputs[0], r.inputs["Value"]), (r.outputs[0], x.inputs[0]), (a.outputs["Fac"], x.inputs[1]), (x.outputs[0], mx.inputs[0]), (old, mx.inputs[1]), (b.outputs[0], mx.inputs[2]), (mx.outputs[0], out.inputs["Surface"])):
        t.links.new(p, s)
    return m


class CarRig:
    """One vehicle of an event. Wraps a World/traffic Vehicle, or any root object (origin on the road under the rear axle, +Y forward) with mesh children.
    Wheels of a foreign root are found by name: *Spin* / *wheel* objects turn, others stay."""

    def __init__(self, scene, name, spec, lib, lod, root=None, on_lamps=None):
        self.s, self.name, self.spec, self.v, self.on_lamps = scene, name, spec, None, on_lamps; run = scene.e.run; self.sim = run.by[name]
        if root is None:
            self.v = lib.spawn(spec["kind"], "INC_" + name, seed=spec.get("seed", 7), lod=lod, paint=spec.get("paint")); root = self.v.root; body = [self.v.body]
        else:
            body = [o for o in root.children_recursive if o.type == "MESH" and not any(k in o.name.lower() for k in ("wheel", "spin", "tyre", "tire", "rotor", "caliper"))]
        self.root = root; bpy.context.view_layer.update(); self.wheels = self.v.wheels if self.v else [o for o in root.children_recursive if "spin" in o.name.lower() or (o.type == "MESH" and "wheel" in o.name.lower() and "steering" not in o.name.lower() and not (o.parent and "spin" in o.parent.name.lower()))]
        self.swap = []
        if spec.get("damage"):
            for i, o in enumerate(body):
                me = crumple(o, root, self.sim, seed=11 + i)
                if me:
                    self.swap.append((o, o.data, me))
        self._unseen_driver(body); root.parent = scene.root; self.lean = body if self.v else []; self.hit = run.hit_time(name)

    def _unseen_driver(self, body):
        """Occupants are never shown in an incident."""
        done = {}
        for j, o in enumerate(body):
            for me in {o.data, *(b for a, _, b in self.swap if a is o)}:
                idx = [i for i, m in enumerate(me.materials) if m and m.name in ("Traffic_Skin", "Traffic_Hair", "Traffic_Cloth", "Traffic_ClothDark")]
                if not idx:
                    continue
                q = me.copy() if me.users > 1 or me is o.data else me; m, n = _new("INC_Unseen")
                if n:
                    n.out(n("BsdfTransparent"))
                for i in idx:
                    q.materials[i] = m
                done[me] = q
            if o.data in done:
                o.data = done[o.data]
        self.swap = [(a, done.get(b, b), done.get(c, c)) for a, b, c in self.swap]

    def pose(self, t, frame, fps, blur=True):
        run, s = self.s.e.run, self.s; dz = s.ground
        for o in (self.root, *self.lean, *self.wheels):
            o.animation_data_clear()
        for q in ((-.5, 0., .5) if blur else (0.,)):
            p = run.pose(self.name, max(t + q / fps, 0)); x, y = p["pos"][:2]; h = p["heading"]; f = S.rot2(h) @ [0, self.sim.WB]; r = S.rot2(h) @ [self.sim.W * .42, 0]; z0, zf = dz(x, y), dz(x + f[0], y + f[1]); zr = (dz(x + r[0], y + r[1]) - dz(x - r[0], y - r[1])) / (self.sim.W * .84)
            pit, rol = math.atan2(zf - z0, self.sim.WB), -math.atan(zr); pp, rr = p["pitch"], p["roll"]
            self.root.location = (x, y, z0); self.root.rotation_mode = "XYZ"; self.root.rotation_euler = (pit, rol, h); fr = frame + q
            if self.lean:
                b = self.lean[0]; c = np.array([0, self.sim.b, .30]); R = np.array(Matrix.Rotation(rr, 3, "Y") @ Matrix.Rotation(pp, 3, "X")); b.rotation_euler = Matrix(R).to_euler(); b.location = c - R @ c
            else:
                self.root.rotation_euler = (pit + pp * .35, rol + rr * .5, h)
            toe = min(.22, float(self.sim.dmax[self.sim.rim[:, 1] > self.sim.WB * .3].max()) * .9) * run.crush(self.name, t) if self.spec.get("damage") else 0.
            if self.v:
                for i, o in enumerate(self.wheels):
                    o.rotation_euler = (-p["spin"][i], 0, (p["steer"] - toe * (1 if i == 0 else 0)) if i < 2 else 0)
            else:
                for i, o in enumerate(self.wheels):
                    o.rotation_euler[0] = -p["spin"][min(i, 3)]
            if blur:
                for o in (self.root, *self.lean, *self.wheels):
                    o.keyframe_insert("rotation_euler", frame=fr)
                    if o is self.root or o in self.lean:
                        o.keyframe_insert("location", frame=fr)
        if blur:
            for o in (self.root, *self.lean, *self.wheels):
                _linear(o)
        c = run.crush(self.name, t)
        for o, a, b in self.swap:
            me = b if c > .01 else a
            if o.data is not me:
                o.data = me
            if me is b:
                b.shape_keys.key_blocks["crush"].value = c
        q = {**dict(drl=1., head=float(s.night), tail=float(s.night), interior=0., sign=float(s.night)), **s.e.lamp(self.name, t)}
        if self.v:
            self.v.set_lamps(**q)
        elif self.on_lamps:
            self.on_lamps(self.root, q)
        else:
            for o in self.root.children_recursive:
                for ch, val in q.items():
                    o["lamp_" + ch] = float(val)


# ------------------------------------------------------------------------------------------------ marks and ground
def skid_mesh(run, name, ground, tint=(.012, .012, .013), lo=1.6, keep_until=1e9, damp=None, lift=.006):
    """Four ribbons on the road, one per tyre. Width follows the angle between tyre and travel; darkness follows slip x load. They stay for good."""
    t, sl, N, P, V = run.slips(name); sim = run.by[name]; hd = run.rows[name][:, 3]; VV, FF, born, dark, ac, al = [], [], [], [], [], []; k0 = 0
    for i in range(4):
        p, v = P[:, i], V[:, i]; sp = np.linalg.norm(v, axis=1); keep = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]); a = S.smooth(lo, lo + 5, sl[:, i]) * np.clip(N[:, i] / 3600, .15, 1.5) * (sp > .25)
        a = a * (damp(p) if damp else 1.); j = np.unique(np.searchsorted(keep, np.arange(0, keep[-1], .10)).clip(0, len(p) - 1)); j = j[t[j] < keep_until]
        if len(j) < 3 or a.max() < .02:
            continue
        q = p[j]; d = np.gradient(q, axis=0); d /= np.linalg.norm(d, axis=1, keepdims=True) + 1e-9; be = np.arctan2(d[:, 1], d[:, 0]) - (hd[j] + math.pi / 2); w = .5 * (np.abs(np.cos(be)) * .20 + np.abs(np.sin(be)) * .30); s = np.stack([-d[:, 1], d[:, 0]], 1); L = q + s * w[:, None]; R = q - s * w[:, None]
        X = np.empty((2 * len(j), 3)); X[0::2, :2], X[1::2, :2] = L, R; X[:, 2] = [ground(*c) + lift + i * .0006 for c in X[:, :2]]; aa = np.convolve(np.pad(a[j], 2, "edge"), np.ones(5) / 5, "valid"); n = len(j)
        VV.append(X); FF.append(np.array([[2 * m, 2 * m + 1, 2 * m + 3, 2 * m + 2] for m in range(n - 1) if aa[m] + aa[m + 1] > .01]).reshape(-1, 4) + k0); born.append(np.repeat(t[j], 2)); dark.append(np.repeat(aa, 2)); ac.append(np.tile([-1., 1.], n)); al.append(np.repeat(keep[j], 2)); k0 += 2 * n
    if not VV:
        return None
    V = np.concatenate(VV); return raw_mesh("INC_skid_" + name, V, np.concatenate(FF), [mark_material()], attrs=dict(born=np.concatenate(born), dark=np.concatenate(dark), across=np.concatenate(ac), along=np.concatenate(al), tint=np.tile([*tint, 1.], (len(V), 1))))


def _grid(x0, x1, y0, y1, h, ground, lift):
    X, Y = np.meshgrid(np.linspace(x0, x1, max(2, int((x1 - x0) / h) + 1)), np.linspace(y0, y1, max(2, int((y1 - y0) / h) + 1)), indexing="ij"); a, b = X.shape; V = np.stack([X, Y, np.array([[ground(p, q) for p, q in zip(r, s)] for r, s in zip(X, Y)]) + lift], -1).reshape(-1, 3); i = np.arange(a * b).reshape(a, b)
    return V, np.stack([i[:-1, :-1], i[1:, :-1], i[1:, 1:], i[:-1, 1:]], -1).reshape(-1, 4)


class SnowBank:
    """Ploughed bank as a height field that the car digs into; what is pushed out piles up beside it."""

    def __init__(self, e, ground, parent, col, h=.09, height=1.15):
        b = e.bank; self.e, self.k, self.g = e, b["side"], ground; x = b["x"]; g = np.random.default_rng(8); V, F = _grid(0, 4.2, b["y0"], b["y1"], h, lambda *_: 0., 0.)
        if self.k < 0:
            F = F[:, ::-1]
        N = S.noise3()

        def n(s, q):                                         # tiled noise with smooth interpolation
            a, c = V[:, 0] * 64 / s, V[:, 1] * 64 / s; i, j = np.floor(a).astype(int), np.floor(c).astype(int); f, w = S.smooth(0, 1, a - i), S.smooth(0, 1, c - j); P = N[:, :, q]
            return (P[i % 64, j % 64] * (1 - f) + P[(i + 1) % 64, j % 64] * f) * (1 - w) + (P[i % 64, (j + 1) % 64] * (1 - f) + P[(i + 1) % 64, (j + 1) % 64] * f) * w
        u = V[:, 0] + .11 * n(9., 3) + .035 * n(2.6, 9); self.h0 = height * (1 + .10 * n(14., 30)) * S.smooth(-.10, 1.15, u) + .035 * n(3.4, 12) * S.smooth(0, .8, u) + .012 * n(1.6, 40) * S.smooth(0, .5, u) + .10 * S.smooth(1., 3.5, u) - .03 * S.smooth(.12, -.1, u)
        self.V = V.copy(); self.V[:, 0] = x + self.k * V[:, 0]; self.base = np.array([ground(p, q) for p, q in self.V[:, :2]]); me = raw_mesh("INC_bank", self.V, F, [snow_material()], smooth=True, attrs=dict(grime=S.smooth(.9, .1, V[:, 0]) * .55)); self.me = me; self.ob = obj("INC_bank", me, parent, col)

    def heights(self, t):
        z = self.h0.copy(); pile = np.zeros_like(z); e = self.e; c = e.run.by["car"]
        for q in np.arange(e.t_hit - .1, min(t, e.run.rest_time("car") + .1) + 1e-6, .04):
            p = e.run.pose("car", q); l = (self.V[:, :2] - p["pos"][:2]) @ S.rot2(p["heading"]); dx = np.abs(l[:, 0]) - c.W / 2; dy = np.maximum(c.y0 - l[:, 1], l[:, 1] - c.y0 - c.L); d = np.where((dx < 0) & (dy < 0), np.maximum(dx, dy), np.hypot(dx.clip(0), dy.clip(0)))
            z = np.minimum(z, np.where(d < 0, .16, z)); z = np.minimum(z, .16 + np.maximum(d, 0) * 3.2); pile = np.maximum(pile, .26 * np.exp(-((d - .38) / .26) ** 2) * S.smooth(.1, .8, self.h0))
        return np.where(z < self.h0 - .02, z + pile * .3, z + pile)

    def pose(self, t):
        V = self.V.copy(); V[:, 2] = self.base + self.heights(t); self.me.vertices.foreach_set("co", V.astype(np.float32).ravel()); self.me.update()


class Water:
    """Drops of the hydrant jet, stretched along their flight, with a velocity attribute."""

    def __init__(self, jet, parent, col):
        self.j = jet; n = int(jet.rate * 3.45); self.n = n; o = np.array([[1, 0, 0], [0, 1, 0], [-1, 0, 0], [0, -1, 0], [0, 0, 1.], [0, 0, -1.]]); f = np.array([[0, 1, 4], [1, 2, 4], [2, 3, 4], [3, 0, 4], [1, 0, 5], [2, 1, 5], [3, 2, 5], [0, 3, 5]]); self.o = o
        m, q = _new("INC_Water")
        if q:
            fr = q("LayerWeight", _out="Fresnel", Blend=.4); q.out(q("MixShader", Fac=.62, i1=q("MixShader", Fac=q.m("ADD", .15, fr), i1=q("BsdfTransparent", Color=(.93, .96, .97)), i2=q("BsdfGlossy", Roughness=.03, Color=(1, 1, 1))), i2=q("BsdfDiffuse", Color=(.93, .95, .97))))
        self.me = raw_mesh("INC_water", np.zeros((n * 6, 3)), (f[None] + 6 * np.arange(n)[:, None, None]).reshape(-1, 3), [m], smooth=True, attrs=dict(velocity=np.zeros((n * 6, 3)))); self.ob = obj("INC_water", self.me, parent, col)

    def pose(self, t):
        p, v, s = self.j.drops(t); X = np.full((self.n, 6, 3), 0.); X[..., 2] = -50; U = np.zeros((self.n, 6, 3)); k = min(len(p), self.n)
        if k:
            p, v, s = p[:k], v[:k], s[:k]; sp = np.linalg.norm(v, axis=1, keepdims=True); d = v / (sp + 1e-6); a = np.cross(d, [1., .2, 0]); a /= np.linalg.norm(a, axis=1, keepdims=True); b = np.cross(d, a); L = s[:, None] * (1.3 + .16 * sp)
            X[:k] = p[:, None] + self.o[None, :, 0:1] * (a * s[:, None])[:, None] + self.o[None, :, 1:2] * (b * s[:, None])[:, None] + self.o[None, :, 2:3] * (d * L)[:, None]; U[:k] = v[:, None]
        self.me.vertices.foreach_set("co", X.astype(np.float32).ravel()); self.me.attributes["velocity"].data.foreach_set("vector", U.astype(np.float32).ravel()); self.me.update()


# ------------------------------------------------------------------------------------------------ event scene
class Scene:
    """build(event, at=(x,y,z), heading=0, cars={name: root object}, ...).pose(frame)

    cars: your own root objects (supercar library) for named cars; everything else comes from World/traffic. ground: f(x, y)->z in the event frame.
    furniture=False leaves out the rail, bank or hydrant when the location has its own. t0: event start in scene seconds."""

    def __init__(self, event, at=(0, 0, 0), heading=0., cars=None, lib=None, collection=None, region="newyork", lod=0, ground=None, furniture=True, night=False, t0=0., fps=30, frame0=1, lamp_gain=1., on_lamps=None, voxel=.14, patch=True):
        register_materials(); props.register(); self.e, self.night, self.t0, self.fps, self.frame0, self.ground = event, night, t0, fps, frame0, ground or (lambda x, y: 0.); self.items = []
        self.col = collection or bpy.data.collections.new("INC_" + event.name)
        if collection is None:
            bpy.context.scene.collection.children.link(self.col)
        self.lib = lib or traffic.Library(self.col, region=region, gain=lamp_gain); self.root = obj("INC_" + event.name, None, None, self.col); self.root.location, self.root.rotation_euler = at, (0, 0, heading)
        self.rigs = {k: CarRig(self, k, s, self.lib, lod, (cars or {}).get(k), on_lamps) for k, s in event.cars.items()}; e = event; self.now = []
        damp = None
        if patch:
            for kind, a in e.ground:
                if kind == "patch":
                    x0, x1 = sorted(a["x"]); y0, y1 = a["y"]; V, F = _grid(x0 - .6, x1 + .6, y0 - 3, y1 + 3, .5, self.ground, .003); ins = np.minimum(np.minimum(V[:, 0] - x0 + .6, x1 + .6 - V[:, 0]) / 1.2, np.minimum(V[:, 1] - y0 + 3, y1 + 3 - V[:, 1]) / 5).clip(0, 1); me = raw_mesh("INC_patch", V, F, [patch_material(a["kind"])], attrs=dict(inside=ins, born=np.full(len(V), -99.)))
                    self._clocked(obj("INC_patch", me, self.root, self.col)); damp = (lambda p, lo=y0, hi=y1, wet=a["kind"] == "wet": np.where((p[:, 1] > lo) & (p[:, 1] < hi), .12 if wet else .55, 1.))
                else:
                    cx, cy = a["center"]; r = a["limit"]; V, F = _grid(cx - r, cx + r, cy - r, cy + r, .35, self.ground, .004); d = np.hypot(V[:, 0] - cx, (V[:, 1] - cy) * .8); me = raw_mesh("INC_puddle", V, F, [patch_material("wet")], attrs=dict(inside=(1.15 - d / r).clip(0, 1) * 1.1, born=a["t0"] + (d / a["speed"]) ** 1.25 - .8)); self._clocked(obj("INC_puddle", me, self.root, self.col))
        snowy = hasattr(e, "bank")
        for k in e.cars:
            me = skid_mesh(e.run, k, self.ground, tint=(.60, .63, .67) if snowy else (.012, .012, .013), damp=damp, lo=.4 if snowy else 1.6)
            if me:
                self._clocked(obj("INC_skid", me, self.root, self.col))
        first = next(iter(self.rigs.values())); paint = list(first.v.body["paint"]) if first.v else (.4, .4, .4)
        for i, (n, p, kind) in enumerate(e.pieces):
            if p is not None:
                self.items.append(Swarm(n, p, kind, self.root, self.col, ride=self._ride("truck") if hasattr(p, "home") else None, seed=i + 3, paint=paint))
        self.plumes = [Plume(f"{e.name}_{n}", p, k["color"], k["density"], self.root, self.col, voxel) for n, p, k in e.puffs]
        if furniture:
            if snowy:
                self.items.append(SnowBank(e, self.ground, self.root, self.col))
            for kind, a in e.props:
                if kind == "rail":
                    self._rail(a)
        for kind, a in e.props:
            if kind == "hydrant":
                full = obj("INC_hydrant", traffic._mesh("INC_hydrant", props.hydrant_mesh()), self.root, self.col); st = obj("INC_stub", traffic._mesh("INC_stub", props.stub()), self.root, self.col)
                for o in (full, st):
                    o.location = (a["x"], a["y"], self.ground(a["x"], a["y"]))
                self.hyd = (full, st, a["until"])
        if hasattr(e, "jet"):
            import incidents as I
            self.items.append(Water(e.jet, self.root, self.col)); self.plumes.append(Plume("hydrant_mist", I.JetPuffs(e.jet), (.97, .985, 1.), 15., self.root, self.col, voxel=.10, detail=.55, aniso=.5))

    def _clocked(self, o):
        o["now"] = -1.; o.visible_shadow = False; self.now.append(o)

    def _ride(self, car):
        rig = self.rigs[car]

        def f(t):
            p = self.e.run.pose(car, max(t, 0)); c, s = math.cos(p["heading"]), math.sin(p["heading"]); R = np.array(Matrix.Rotation(p["heading"], 3, "Z") @ Matrix.Rotation(p["roll"], 3, "Y") @ Matrix.Rotation(p["pitch"], 3, "X")); piv = np.array([0, rig.sim.b, .30]); Z = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])
            return R, np.array([*p["pos"][:2], self.ground(*p["pos"][:2])]) + Z @ piv - R @ piv
        return f

    def _rail(self, a):
        H = self.e.run.by[a["hit"]].hits; bend = None
        if len(H):                                          # the beam keeps a shallow dent where the force was
            w = H[:, 6] / H[:, 6].max(); y, f = H[::6, 3], w[::6]; bend = lambda q: .085 * np.max(f[None] * np.exp(-((np.asarray(q)[:, None] - y[None]) / .9) ** 2), 1)
        for nm, b in (("INC_rail", None), ("INC_rail_bent", bend)):
            m = props.rail(a["y0"], a["y1"], b, a["side"]); o = obj(nm, traffic._mesh(nm, m), self.root, self.col); o.location = (a["x"], 0, 0); o["paint"] = [.5, .5, .5]
            if b is None:
                self.straight = o
            else:
                self.bent = o
            if bend is None:
                self.bent = None; break
        self.rail_t = float(H[0, 0]) if len(H) else 1e9

    def time(self, frame):
        return (frame - self.frame0) / self.fps - self.t0

    def pose(self, frame, blur=True):
        t = self.time(frame); e = self.e
        for r in self.rigs.values():
            r.pose(t, frame, self.fps, blur)
        for q in self.items:
            q.pose(t)
        for p in self.plumes:
            p.pose(t, frame)
        for o in self.now:
            o["now"] = float(t); o.update_tag()
        if getattr(self, "bent", None):
            self.straight.hide_render = t > self.rail_t; self.bent.hide_render = t <= self.rail_t
        if hasattr(self, "hyd"):
            self.hyd[0].hide_render = t > self.hyd[2]; self.hyd[1].hide_render = t <= self.hyd[2]


# ------------------------------------------------------------------------------------------------ aftermath
class Aftermath:
    """Still scene that lasts for the rest of a drive: police car, recovery truck, cones, marks, triangle, swept glass. Only lamps move.
    kind: 'barrier' (car waits by the rail), 'loaded' (car already on the slide bed), 'snow' (winching out of a bank)."""

    def __init__(self, kind="barrier", event=None, at=(0, 0, 0), heading=0., car=None, lib=None, collection=None, region="newyork", side=1, lod=0, ground=None, night=False, lamp_gain=1., real_lights=True, fps=30, frame0=1):
        import incidents as I
        register_materials(); props.register(); self.night, self.fps, self.frame0, self.kind = night, fps, frame0, kind; ground = ground or (lambda x, y: 0.); self.col = collection or bpy.data.collections.new("INC_aftermath")
        if collection is None:
            bpy.context.scene.collection.children.link(self.col)
        self.lib = lib or traffic.Library(self.col, region=region, gain=lamp_gain); self.root = obj("INC_aftermath", None, None, self.col); self.root.location, self.root.rotation_euler = at, (0, 0, heading); k = side; e = event or I.plan(dict(barrier="spin_dust", loaded="spin_dust", snow="snowbank")[kind], side)
        end = e.run.pose("car", e.T); x, y = end["pos"][:2]; h = end["heading"]; sim = e.run.by["car"]
        me = skid_mesh(e.run, "car", ground, tint=(.60, .63, .67) if kind == "snow" else (.012, .012, .013), lo=.4 if kind == "snow" else 1.6)
        if me:
            o = obj("INC_skid", me, self.root, self.col); o["now"] = 1e6
        self.space = dict(length_m=75, width_m=5.2, note="blocks one lane and the shoulder; Porsche passes in the next lane at 12 m/s or less"); self.reaction = "Lift early, pass at up to 12 m/s one lane over."
        def put(kindname, name, pos, hd, paint=None, z=0., pitch=0.):
            v = self.lib.spawn(kindname, "INC_" + name, seed=5, lod=lod, paint=paint); v.root.parent = self.root; v.place((*pos, ground(*pos) + z), hd, pitch); self._empty(v); return v
        lane = 3.5 * k; self.tow = put("inc_recovery", "tow", (lane + .5 * k, y + 13.), 0. if kind != "loaded" else 0., (.62, .50, .05) if kind != "snow" else (.55, .12, .01)); self.pol = put("inc_police", "police", (lane + .1 * k, y - 22.), -.20 * k); s = self.tow.spec
        if car is None:
            car = put(e.cars["car"]["kind"], "car", (x, y), h); body = car.body; root = car.root
        else:
            root = car; root.parent = self.root; root.location, root.rotation_euler = (x, y, ground(x, y)), (0, 0, h); body = None
        self.car = car; bpy.context.view_layer.update()
        if e.cars["car"].get("damage"):
            for i, o in enumerate([body] if body else [q for q in root.children_recursive if q.type == "MESH" and "wheel" not in q.name.lower()]):
                m = crumple(o, root, sim, seed=11 + i)
                if m:
                    m.shape_keys.key_blocks["crush"].value = 1.; o.data = m
        if kind == "loaded":
            a, b, zz = s["deck"]; tx, ty = lane + .5 * k, y + 13.; root.location = (tx, ty + a + 1.0, ground(tx, ty) + zz); root.rotation_euler = (0, 0, 0)
        if kind == 'snow':
            SnowBank(e, ground, self.root, self.col).pose(1e3)
        self._cones([(lane - 1.95 * k + (2.9 * k * max(0, 1 - i / 5)), y - 62 + i * 8.) for i in range(9)] + [(lane - 1.95 * k, y + 12 + i * 8.) for i in range(3)], ground)
        t = obj("INC_triangle", traffic._mesh("INC_triangle", props.triangle()), self.root, self.col); t.location = (lane + 1.0 * k, y - 70, ground(lane, y - 70)); t.rotation_euler = (math.radians(-6), 0, .1)
        g = np.random.default_rng(6); n = 160; P = S.Pieces(0, np.column_stack([g.normal(x + 1.3 * k, .5, n), g.normal(y, 1.4, n), np.full(n, .02)]), np.zeros((n, 3)), g.uniform(.0035, .008, (n, 1)) * [1, .8, .6], q0=g.normal(0, 1, (n, 4)), T=1.5, dt=1 / 400)
        if kind != "snow":
            sw = Swarm("swept", P, "glass", self.root, self.col, seed=2); sw.pose(1.4)
        self.lamps = []
        if real_lights:
            for nm, v, off, col, w in (("amber", self.tow, (0, s["y1"] - 1.25, 2.95), (1., .42, .03), 260.), ("blue_l", self.pol, (-.4, 1.12, 1.75), (.03, .12, 1.), 240.), ("blue_r", self.pol, (.4, 1.12, 1.75), (.03, .12, 1.), 240.)):
                d = bpy.data.lights.new("INC_" + nm, "POINT"); d.color, d.shadow_soft_size = col, .12; o = obj("INC_" + nm, d, v.root, self.col); o.location = off; o.visible_camera = False; self.lamps.append((nm, d, w * lamp_gain))

    def _empty(self, v):
        me = v.body.data; q = me.copy(); m, n = _new("INC_Unseen")
        if n:
            n.out(n("BsdfTransparent"))
        for i, x in enumerate(q.materials):
            if x.name in ("Traffic_Skin", "Traffic_Hair", "Traffic_Cloth", "Traffic_ClothDark"):
                q.materials[i] = m
        v.body.data = q

    def _cones(self, pts, ground):
        me = traffic._mesh("INC_cone", props.cone())
        for i, (x, y) in enumerate(pts):
            o = obj(f"INC_cone{i}", me, self.root, self.col); o.location = (x + .12 * math.sin(i * 2.3), y, ground(x, y)); o.rotation_euler = (0, 0, i * 1.1)

    @staticmethod
    def flash(t):
        """Slow soft pulses, about 1 Hz each, closing over 60 s; never a strobe."""
        f = lambda ph, hz: max(0., math.cos(2 * math.pi * (t * hz + ph))) ** 3
        return dict(amber=f(0, 1.), blue_l=f(.25, 1.1), blue_r=f(.75, 1.1))

    def pose(self, frame, blur=True):
        t = (frame - self.frame0) / self.fps; q = self.flash(t); hz = traffic.blink(t); nt = float(self.night)
        self.tow.set_lamps(beacon=q["amber"], turn_l=hz, turn_r=hz, tail=nt, drl=1., head=nt); self.pol.set_lamps(tail=nt, drl=1., head=nt, turn_l=traffic.blink(t + .2), turn_r=traffic.blink(t + .2))
        for c in ("blue_l", "blue_r"):
            self.pol.body["lamp_" + c] = q[c]
        self.pol.body.update_tag()
        if hasattr(self.car, "set_lamps"):
            self.car.set_lamps(drl=0.)
        for nm, d, w in self.lamps:
            d.energy = w * q[nm]
