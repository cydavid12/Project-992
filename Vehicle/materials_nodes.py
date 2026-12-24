"""Small node-building helpers and shared node groups for materials.py.

Surface detail is applied as an analytic tilt of the shading normal instead of Bump nodes. Tilts do not depend on
screen derivatives, so they stay stable in animation and can be faded with view distance before they alias.
"""
import bpy

SH = "ShaderNode"


class G:
    """Thin wrapper round a node tree. Every method returns an output socket."""

    def __init__(self, tree):
        self.t = tree
        self.cache = {}

    def node(self, kind, inputs=None, out=0, name=None, **props):
        n = self.t.nodes.new(SH + kind)
        for k, v in props.items():
            setattr(n, k, v)
        for k, v in (inputs or {}).items():
            self.set(n.inputs[k], v)
        if name:
            n.name = n.label = name
        return n if out is None else n.outputs[out]

    def set(self, sock, v):
        if v is None:
            return
        if isinstance(v, bpy.types.NodeSocket):
            self.t.links.new(v, sock)
        elif sock.type == "RGBA":
            v = tuple(v) if hasattr(v, "__len__") else (v, v, v)
            sock.default_value = (*v[:3], 1.0)
        else:
            sock.default_value = v

    # scalar maths
    def m(self, op, a, b=None, c=None, clamp=False):
        n = self.t.nodes.new(SH + "Math")
        n.operation, n.use_clamp = op, clamp
        for i, v in enumerate((a, b, c)):
            if v is not None:
                self.set(n.inputs[i], v)
        return n.outputs[0]

    def add(self, a, b, **k): return self.m("ADD", a, b, **k)
    def sub(self, a, b, **k): return self.m("SUBTRACT", a, b, **k)
    def mul(self, a, b, **k): return self.m("MULTIPLY", a, b, **k)
    def one_minus(self, a): return self.m("SUBTRACT", 1.0, a)

    def lerp(self, a, b, f):
        return self.node("Mix", {0: f, 2: a, 3: b}, data_type="FLOAT", clamp_factor=True)

    def smooth(self, x, lo, hi, a=0.0, b=1.0):
        return self.node("MapRange", {0: x, 1: lo, 2: hi, 3: a, 4: b}, interpolation_type="SMOOTHSTEP")

    def mix(self, a, b, f, blend="MIX"):
        return self.node("Mix", {0: f, 6: a, 7: b}, out=2, data_type="RGBA", blend_type=blend)

    def vmix(self, a, b, f):
        return self.node("Mix", {0: f, 4: a, 5: b}, out=1, data_type="VECTOR")

    # vectors
    def v(self, op, a, b=None, scale=None, out=0):
        n = self.t.nodes.new(SH + "VectorMath")
        n.operation = op
        self.set(n.inputs[0], a)
        if b is not None:
            self.set(n.inputs[1], b)
        if scale is not None:
            self.set(n.inputs["Scale"], scale)
        return n.outputs[out]

    def dot(self, a, b): return self.v("DOT_PRODUCT", a, b, out=1)
    def scale(self, a, s): return self.v("SCALE", a, scale=s)
    def norm(self, a): return self.v("NORMALIZE", a)
    def xyz(self, x=0.0, y=0.0, z=0.0): return self.node("CombineXYZ", {0: x, 1: y, 2: z})

    def sep(self, a):
        n = self.node("SeparateXYZ", {0: a}, out=None)
        return n.outputs[0], n.outputs[1], n.outputs[2]

    def world(self, a):
        return self.node("VectorTransform", {0: a}, vector_type="VECTOR", convert_from="OBJECT", convert_to="WORLD")

    # shared inputs, one node each per tree
    def _once(self, key, make):
        if key not in self.cache:
            self.cache[key] = make()
        return self.cache[key]

    @property
    def co(self): return self._once("tc", lambda: self.node("TexCoord", out=None)).outputs["Object"]
    @property
    def gen(self): return self._once("tc", lambda: self.node("TexCoord", out=None)).outputs["Generated"]
    @property
    def ob_n(self): return self._once("tc", lambda: self.node("TexCoord", out=None)).outputs["Normal"]
    @property
    def geo(self): return self._once("geo", lambda: self.node("NewGeometry", out=None))
    @property
    def n(self): return self.geo.outputs["Normal"]
    @property
    def inc(self): return self.geo.outputs["Incoming"]

    @property
    def facing(self):
        return self._once("facing", lambda: self.m("ABSOLUTE", self.dot(self.n, self.inc)))

    def near(self, lo, hi):
        """1 close to the camera, 0 far away. Grazing surfaces count as farther because their footprint is longer."""
        def make():
            d = self.node("CameraData", out=None).outputs["View Distance"]
            return self.m("DIVIDE", d, self.m("MAXIMUM", self.facing, 0.3))
        return self.smooth(self._once("dist", make), lo, hi, 1.0, 0.0)

    def noise(self, scale, detail=2.0, rough=0.5, vec=None, color=False, stretch=None):
        vec = vec or self.co
        if stretch:
            vec = self.v("MULTIPLY", vec, stretch)
        return self.node("TexNoise", {"Vector": vec, "Scale": scale, "Detail": detail, "Roughness": rough},
                         out=1 if color else 0)

    def tilt(self, amount, vec, base=None):
        """Lean the world normal by a signed vector field whose components are about -0.5..0.5."""
        return self.norm(self.v("ADD", base or self.n, self.scale(vec, amount)))

    def grain(self, scale, amount, near=(1.0, 5.0), detail=2.0, base=None):
        vec = self.v("SUBTRACT", self.noise(scale, detail, color=True), (0.5, 0.5, 0.5))
        return self.tilt(self.mul(self.near(*near), amount), vec, base)

    def vary(self, value, amount, scale=6.0, detail=3.0):
        """Large, soft variation so that no surface has perfectly uniform roughness."""
        return self.add(value, self.mul(self.sub(self.noise(scale, detail), 0.5), 2 * amount))


def group(name, ins, outs):
    """Fresh node group. Existing one is refilled so that current users keep their link."""
    t = bpy.data.node_groups.get(name) or bpy.data.node_groups.new(name, "ShaderNodeTree")
    t.nodes.clear()
    t.interface.clear()
    for io, items in (("INPUT", ins), ("OUTPUT", outs)):
        for nm, kind, default in items:
            s = t.interface.new_socket(nm, in_out=io, socket_type="NodeSocket" + kind)
            if default is not None and io == "INPUT":
                s.default_value = (*default, 1.0) if kind == "Color" else default
                if kind == "Float" and nm in ("Wetness", "Dirt", "Snow"):
                    s.min_value, s.max_value = 0.0, 1.0
    g = G(t)
    return g, t.nodes.new("NodeGroupInput").outputs, t.nodes.new("NodeGroupOutput").inputs


def build_twill():
    """2x2 twill, box projected in object space. Tow width is in metres.

    Warp runs along v, weft along u. Outputs the cross-tow tangent (Cycles stretches highlights along it), a crowned
    tow normal, a gap mask, and a per-tow tone that depends on the angle between the view and the fibre.
    """
    g, i, o = group("P992_Twill",
                    [("Tow", "Float", 0.002), ("Relief", "Float", 0.16), ("Near", "Float", 2.5), ("Far", "Float", 11.0)],
                    [("Tangent", "Vector", None), ("Normal", "Vector", None), ("Gap", "Float", None),
                     ("Tone", "Float", None), ("Fade", "Float", None)])
    x, y, z = g.sep(g.co)
    nx, ny, nz = (g.m("ABSOLUTE", s) for s in g.sep(g.ob_n))
    # Lids and roofs keep the top projection down to about 65 degrees, so the cloth drapes without a seam.
    top = g.m("GREATER_THAN", nz, 0.42)
    side = g.mul(g.one_minus(top), g.m("GREATER_THAN", nx, ny))
    front = g.one_minus(g.add(top, side))
    u = g.add(g.mul(x, g.one_minus(side)), g.mul(y, side))
    v = g.add(g.mul(y, top), g.mul(z, g.one_minus(top)))
    U = g.xyz(g.one_minus(side), side, 0.0)
    V = g.xyz(0.0, top, g.one_minus(top))
    del front
    # Cloth is never perfectly straight: under a millimetre of slow drift.
    wob = g.sep(g.v("SUBTRACT", g.noise(5.0, 1.0, color=True), (0.5, 0.5, 0.5)))
    u = g.m("DIVIDE", g.add(u, g.mul(wob[0], 0.003)), i["Tow"])
    v = g.m("DIVIDE", g.add(v, g.mul(wob[1], 0.003)), i["Tow"])
    ci, cj = g.m("FLOOR", u), g.m("FLOOR", v)
    p = g.m("FLOORED_MODULO", g.add(v, ci), 4.0)
    q = g.m("FLOORED_MODULO", g.add(u, cj), 4.0)
    warp = g.m("LESS_THAN", p, 2.0)
    cross = g.sub(g.lerp(g.sub(v, cj), g.sub(u, ci), warp), 0.5)
    along = g.lerp(g.sub(q, 3.0), g.sub(p, 1.0), warp)  # -1..1 over the visible float
    F = g.vmix(U, V, warp)
    C = g.vmix(V, U, warp)
    fade = g.near(i["Near"], i["Far"])
    fw, cw = g.norm(g.world(F)), g.norm(g.world(C))
    rel = g.mul(i["Relief"], fade)
    dive = g.mul(g.m("POWER", g.m("ABSOLUTE", along), 3.0), g.m("SIGN", along))
    nn = g.v("ADD", g.n, g.v("ADD", g.scale(cw, g.mul(cross, rel)), g.scale(fw, g.mul(dive, g.mul(rel, 0.8)))))
    g.set(o["Normal"], g.norm(nn))
    g.set(o["Tangent"], cw)
    edge = g.smooth(g.m("ABSOLUTE", cross), 0.34, 0.52)
    end = g.mul(g.smooth(g.m("ABSOLUTE", along), 0.70, 1.0), 0.8)
    g.set(o["Gap"], g.mul(g.m("MAXIMUM", edge, end), fade))
    # Fibre streaks inside each tow, about 0.15 mm wide.
    fibre = g.noise(1.0, 1.0, vec=g.xyz(g.mul(cross, 11.0), g.mul(along, 0.30), g.lerp(g.add(g.mul(cj, 3.1), 0.5), g.mul(ci, 7.3), warp)))
    d = g.dot(fw, g.inc)
    lit = g.sub(1.0, g.mul(g.mul(d, d), 1.6))
    tone = g.mul(lit, g.smooth(fibre, 0.25, 0.75, 0.5, 1.5))
    g.set(o["Tone"], g.lerp(0.78, tone, fade))
    g.set(o["Fade"], fade)
    return g.t


CONTROL = "P992_ResidueControl"
PASS = [("Color", "Color", (0.5, 0.5, 0.5)), ("Roughness", "Float", 0.5), ("Metallic", "Float", 0.0),
        ("Coat Weight", "Float", 0.0), ("Coat Roughness", "Float", 0.1), ("Normal", "Vector", None),
        ("Coat Normal", "Vector", None)]


def build_residue():
    """Wetness, dirt and snow. One shared control group drives every material; per-material inputs add to it."""
    g, _, o = group(CONTROL, [], [(k, "Float", None) for k in ("Wetness", "Dirt", "Snow")])
    for k in ("Wetness", "Dirt", "Snow"):
        g.set(o[k], g.node("Value", name=k))
        g.t.nodes[k].outputs[0].default_value = 0.0
    ctl = g.t

    g, i, o = group("P992_Residue", PASS + [("Porosity", "Float", 0.0), ("Wetness", "Float", 0.0),
                                            ("Dirt", "Float", 0.0), ("Snow", "Float", 0.0)], PASS)
    c = g.t.nodes.new(SH + "Group")
    c.node_tree = ctl
    wet, dirt, snow = (g.m("ADD", i[k], c.outputs[k], clamp=True) for k in ("Wetness", "Dirt", "Snow"))
    # Car-space height for road spray, so panels, lamps and trim share one continuous mask.
    car = g.node("TexCoord", out=None, name="CarSpace")
    car.object = bpy.data.objects.get("P992_Body")
    cz = g.sep(car.outputs["Object"])[2]
    up = g.sep(g.n)[2]
    mott = g.noise(7.0, 5.0, 0.62)
    fine = g.noise(160.0, 3.0, 0.7)
    dust = g.mul(g.add(g.smooth(cz, 0.12, 0.85, 1.0, 0.18), g.mul(g.smooth(up, 0.5, 1.0), 0.25)),
                 g.mul(g.smooth(mott, 0.25, 0.7, 0.35, 1.0), g.lerp(0.65, 1.2, fine)))
    dm = g.mul(dirt, dust, clamp=True)
    sh = g.add(g.smooth(up, 0.15, 0.85), g.mul(g.sub(g.noise(18.0, 4.0, 0.6), 0.5), 0.9))
    sm = g.smooth(g.mul(sh, snow), 0.30, 0.42)
    dry = g.mul(g.one_minus(dm), g.one_minus(sm))
    # Porous surfaces darken when wet, sealed ones only gain a water film.
    col = g.mix(i["Color"], g.mix(i["Color"], (0.0, 0.0, 0.0), 0.45), g.mul(wet, i["Porosity"]))
    col = g.mix(col, g.mix((0.115, 0.098, 0.078), (0.045, 0.037, 0.029), wet), dm)
    r = g.lerp(i["Roughness"], g.mul(i["Roughness"], 0.6), g.mul(wet, i["Porosity"]))
    r = g.lerp(r, 0.82, dm)
    g.set(o["Roughness"], g.lerp(r, 0.55, sm))
    g.set(o["Metallic"], g.mul(i["Metallic"], dry))
    film = g.mul(wet, g.lerp(1.0, 0.55, dm))
    g.set(o["Coat Weight"], g.mul(g.lerp(g.mul(i["Coat Weight"], g.one_minus(dm)), 1.0, film), g.one_minus(sm)))
    g.set(o["Coat Roughness"], g.lerp(i["Coat Roughness"], 0.025, film))
    # Beaded water, two sizes, sitting on the film.
    co = g.v("ADD", g.co, g.scale(g.v("SUBTRACT", g.noise(260.0, 1.0, color=True), (0.5, 0.5, 0.5)), 0.0016))
    tilt = None
    for sc, amt in ((150.0, 1.0), (420.0, 0.7)):
        vo = g.node("TexVoronoi", {"Vector": co, "Scale": sc}, out=None)
        rad = g.lerp(0.12, 0.42, g.sep(vo.outputs["Color"])[0])
        inside = g.smooth(vo.outputs["Distance"], g.mul(rad, 0.85), rad, 1.0, 0.0)
        off = g.scale(g.v("SUBTRACT", co, vo.outputs["Position"]), sc)
        w = g.scale(g.world(off), g.mul(inside, g.m("DIVIDE", amt, rad)))
        tilt = w if tilt is None else g.v("ADD", tilt, w)
    amt = g.mul(wet, g.near(3.0, 14.0))
    bead = g.scale(tilt, g.mul(amt, 0.85))
    # Each drop is a small lens: the surface below is lit from the far side and its rim goes dark.
    lens = g.scale(tilt, g.mul(amt, -0.45))
    rim = g.m("MINIMUM", g.m("POWER", g.v("LENGTH", tilt, out=1), 3.0), 1.0)
    col = g.v("SCALE", col, scale=g.sub(1.0, g.mul(g.mul(rim, amt), 0.5)))
    g.set(o["Color"], g.mix(col, (0.80, 0.84, 0.88), sm))
    snowy = g.scale(g.v("SUBTRACT", g.noise(300.0, 3.0, color=True), (0.5, 0.5, 0.5)), g.mul(sm, 0.8))
    g.set(o["Normal"], g.norm(g.v("ADD", g.v("ADD", i["Normal"], lens), snowy)))
    g.set(o["Coat Normal"], g.norm(g.v("ADD", i["Coat Normal"], bead)))
    return g.t


def set_residue(wetness=None, dirt=None, snow=None):
    """Set the shared 0-1 values for the whole car. The three Value nodes can also be keyframed."""
    t = bpy.data.node_groups[CONTROL]
    for k, v in (("Wetness", wetness), ("Dirt", dirt), ("Snow", snow)):
        if v is not None:
            t.nodes[k].outputs[0].default_value = min(1.0, max(0.0, v))
