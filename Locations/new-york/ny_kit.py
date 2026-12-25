"""Materials, lettering and small mesh helpers of the New York set. Builds on the Tokyo mesh kit with this place's own textures."""
import functools, math, os, sys
import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
CACHE = os.path.join(ROOT, "cache", "new-york")
for p in (HERE, ROOT + "/World", ROOT + "/Effects", ROOT + "/Vehicle", ROOT + "/Motion", ROOT + "/Locations/tokyo"):   # both World and Tokyo have a `buildings`
    if p not in sys.path:
        sys.path.append(p)
import kit  # noqa: E402
import ny_plan as plan  # noqa: E402
from kit import B, M, inst, sag  # noqa: E402

kit.CACHE = CACHE
_P, _T, _G = kit.paint, kit.pbr, kit.glow
Z = plan.profile


def led(name, img, pitch=.032, gain=5., scroll=False):
    """LED wall: a generated picture seen through a visible lamp raster close by, plain picture far away."""
    m, k, bs = kit.new_mat(name)
    uv = k.n("ShaderNodeUVMap").outputs[0]
    ph = k.n("ShaderNodeValue"); ph.name = "phase"; ph.outputs[0].default_value = 0.
    if scroll:
        uv = k.vm("ADD", uv, k.n("ShaderNodeCombineXYZ", X=ph.outputs[0]).outputs[0])
    c = k.n("ShaderNodeTexImage", {"image": img}, Vector=uv).outputs[0]
    p = k.n("ShaderNodeSeparateXYZ", i0=k.n("ShaderNodeTexCoord").outputs["Object"]).outputs
    cell = lambda q: k.math("ABSOLUTE", k.math("SUBTRACT", k.math("FRACT", k.math("DIVIDE", q, pitch)), .5))
    dot = k.ramp(k.math("MAXIMUM", cell(p[0]), cell(p[2])), .30, .42, 1.45, .25)
    near = k.ramp(k.n("ShaderNodeCameraData").outputs["View Distance"], 12., 40., 1., 0.)
    amp = k.math("ADD", 1., k.math("MULTIPLY", near, k.math("SUBTRACT", dot, 1.)))
    pan = k.n("ShaderNodeTexWhiteNoise", Vector=k.vm("FLOOR", k.vm("SCALE", k.n("ShaderNodeTexCoord").outputs["Object"], scale=1 / .96))).outputs[0]
    amp = k.math("MULTIPLY", amp, k.ramp(pan, 0, 1, .90, 1.06))      # cabinets never match perfectly
    k.set(bs.inputs["Base Color"], (.012, .012, .013)); bs.inputs["Roughness"].default_value = .35
    k.set(bs.inputs["Emission Color"], c); k.set(bs.inputs["Emission Strength"], k.math("MULTIPLY", amp, gain))
    m.cycles.emission_sampling = "NONE"
    return m


def tint_glow(name, col, e, sample=False):
    return _G(name, col, e, sample)


def stain(name):
    """Seep mark below a pipe: dark, patchy, no hard edge."""
    m, k, bs = kit.new_mat(name); pos = k.pos()
    k.set(bs.inputs["Base Color"], (.012, .011, .009)); bs.inputs["Roughness"].default_value = .35
    k.set(bs.inputs["Alpha"], k.math("MULTIPLY", k.ramp(k.noise(k.vm("MULTIPLY", pos, (5., 5., .5)), 1.6, 5., .7), .42, .62), .75))
    return m


def marking(name, col):
    """Thermoplastic with glass beads: scuffed along the wheel paths, still clearly readable when wet."""
    m, k, bs = kit.new_mat(name); pos = k.pos()
    xx = k.n("ShaderNodeSeparateXYZ", i0=pos).outputs[0]     # tyres run .8 m each side of every lane centre and take the paint off first
    q = k.math("ABSOLUTE", k.math("SUBTRACT", k.math("ABSOLUTE", k.math("SUBTRACT", k.math("MULTIPLY", k.math("FRACT", k.math("DIVIDE", k.math("ADD", xx, 17.6), 3.2)), 3.2), 1.6)), .8))
    wear = k.math("MULTIPLY", k.ramp(q, .0, .42, 1., 0.), .115)
    grain = k.math("ADD", k.math("ADD", k.math("MULTIPLY", k.noise(pos, 11., 7., .72), .62), k.math("MULTIPLY", k.noise(pos, 46., 5., .75), .38)), k.math("MULTIPLY", k.noise(pos, .7, 3.), .5))
    a = k.ramp(k.math("SUBTRACT", grain, wear), .55, .65)
    k.set(bs.inputs["Alpha"], a)
    g = k.math("MULTIPLY", k.ramp(k.noise(k.vm("MULTIPLY", pos, (3., .15, 1.)), 1.5, 4.), .3, .7, .62, 1.), k.ramp(k.noise(pos, 30., 5., .7), .35, .6, .7, 1.))
    k.set(bs.inputs["Base Color"], k.mix(1., col, k.grey(g), "MULTIPLY")); bs.inputs["Roughness"].default_value = .6
    k.set(bs.inputs["Normal"], k.n("ShaderNodeBump", Strength=.6, Distance=.002, Height=k.noise(pos, 150., 2.)))
    m["p992_wet"] = "tunnel"                              # damp film, never a flooded mirror: raised thermoplastic sheds water
    return m


LIB = {
    "NY_Paint": lambda n: marking(n, (.86, .86, .83)),
    "NY_PaintYellow": lambda n: marking(n, (.85, .48, .03)),
    "NY_Stain": lambda n: stain(n),
    "NY_Asphalt": lambda n: _T(n, "clean_asphalt", 2.4, sat=.3, gain=.52, nrm=1.8, rough=(.05, .95), grime=.9, streak=0., wet="asphalt", layer=("asphalt_02", 2.6, .50), agg=.0062),
    "NY_Patch": lambda n: _T(n, "asphalt_02", 1.9, sat=.3, gain=.42, nrm=1.4, grime=.8, streak=0., wet="asphalt", agg=.0030),
    "NY_Walk": lambda n: _T(n, "concrete_pavement", 2.6, tint=(.93, .95, 1.), sat=.35, gain=.60, grime=1.2, streak=0., wet="concrete", panel=(1.52, 1.52, .30), agg=.0022),
    "NY_Kerb": lambda n: _T(n, "granite_tile_03", 1.6, sat=.3, gain=.8, grime=.9, streak=.2, wet="concrete"),
    "NY_Steel": lambda n: _P(n, (.12, .115, .11), .45, .9, grime=.8, worn=.7),
    "NY_Stone": lambda n: _T(n, "stone_block_wall", 4.2, tint=(1., .94, .86), sat=.55, gain=1.02, nrm=1.5, grime=1.1, streak=.9),
    "NY_StoneTrim": lambda n: _T(n, "concrete_wall_008", 3., tint=(1., .94, .85), sat=.5, gain=.85, grime=1., streak=.9),
    "NY_Tile": lambda n: _T(n, "long_white_tiles", 1.3, tint=(1., .97, .90), sat=.6, gain=.60, rough=(-.10, .75), grime=1.4, streak=1., wet="tile", coat=.3, panel=(1.95, 1.3, .3)),
    "NY_TileBand": lambda n: _T(n, "long_white_tiles", 1.3, tint=(.05, .13, .22), sat=.6, gain=.9, rough=(-.10, .7), grime=1., streak=.8, coat=.4),
    "NY_Duct": lambda n: _P(n, (.30, .32, .33), .42, .75, grime=.9, bump=.004, worn=.45),
    "NY_Yellow": lambda n: _P(n, (.58, .33, .012), .42, grime=.6, coat=.2, worn=.35),
    "NY_PoleDark": lambda n: _P(n, (.045, .05, .045), .42, .3, grime=.6, worn=.4),
    "NY_Green": lambda n: _P(n, (.004, .12, .05), .4, grime=.3),
    "NY_White": lambda n: _P(n, (.72, .72, .70), .4, grime=.25),
    "NY_Red": lambda n: _P(n, (.50, .018, .012), .4, grime=.5, worn=.3),
    "NY_Blue": lambda n: _P(n, (.018, .06, .20), .45, grime=.6, worn=.4),
    "NY_StackO": lambda n: _P(n, (.75, .16, .015), .5, grime=.8, worn=.6),
    "NY_StackW": lambda n: _P(n, (.66, .66, .62), .5, grime=.9, worn=.6),
    "NY_Cable": lambda n: _P(n, (.30, .25, .18), .55, grime=.4),
    "NY_BoardBack": lambda n: _P(n, (.018, .018, .02), .6, .3, grime=.6),
    "NY_Awning": lambda n: _P(n, (.10, .012, .018), .7, grime=.5),
    "NY_Gold": lambda n: _P(n, (.55, .34, .10), .3, 1., grime=.35),
    "NY_Cart": lambda n: _P(n, (.60, .61, .62), .28, 1., grime=.45),
    "NY_CartGlow": lambda n: _G(n, (1., .80, .52), 7.),
    "NY_Umbrella": lambda n: _P(n, (.42, .06, .02), .75, grime=.4),
    "NY_Bulb": lambda n: _G(n, (1., .62, .28), 17., False),
    "NY_BulbCool": lambda n: _G(n, (1., .84, .62), 60., False),
    "NY_Letter": lambda n: _G(n, (1., .92, .78), 4., False),
    "NY_LetterRed": lambda n: _G(n, (1., .05, .03), 4.5, False),
    "NY_LetterBlue": lambda n: _G(n, (.10, .35, 1.), 4.5, False),
    "NY_LetterPink": lambda n: _G(n, (1., .10, .38), 4.5, False),
    "NY_LetterAmber": lambda n: _G(n, (1., .48, .06), 4.5, False),
    "NY_LetterDark": lambda n: _P(n, (.01, .01, .012), .5, grime=0.),
    "NY_Panel": lambda n: _G(n, (1., .90, .74), 1.5, False),
    "NY_Soffit": lambda n: _G(n, (1., .70, .38), .45, False),
    "NY_LampHead": lambda n: _G(n, (.88, .95, 1.), 60., False),
    "NY_TunnelLamp": lambda n: _G(n, (.93, .98, 1.), 16., False),
    "NY_TunnelLampCool": lambda n: _G(n, (.72, .90, 1.), 16., False),
    "NY_Reflector": lambda n: _G(n, (1., .45, .08), .5, False),
    "NY_Beacon": lambda n: _G(n, (1., .02, .01), 40., False),
    "NY_Hazard": lambda n: _G(n, (1., .35, .02), 0., False),
}
for j in range(3):
    LIB[f"NY_SigR{j}"] = lambda n: _G(n, (1., .025, .012), 22., False)
    LIB[f"NY_SigA{j}"] = lambda n: _G(n, (1., .38, .02), .02, False)
    LIB[f"NY_SigG{j}"] = lambda n: _G(n, (.03, 1., .42), .02, False)
    LIB[f"NY_Hand{j}"] = lambda n: _G(n, (1., .22, .02), .02, False)
    LIB[f"NY_Man{j}"] = lambda n: _G(n, (.92, .95, 1.), .02, False)
kit.LIB.update(LIB)


def power(name, e):
    M(name).node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = e


# ------------------------------------------------------------------ lettering
@functools.lru_cache(None)
def _font(name):
    return bpy.data.fonts.load(f"{CACHE}/font/{name}.ttf") if name else None


@functools.lru_cache(None)
def glyphs(text, font, depth=.0, bold=0., spacing=1.):
    """Text as (verts, faces) in the XZ plane facing -Y, 1 m high capitals, centred."""
    cu = bpy.data.curves.new("NY_txt", "FONT")
    cu.body, cu.font, cu.extrude, cu.offset, cu.space_character, cu.resolution_u = text, _font(font), depth, bold, spacing, 5
    cu.align_x = "CENTER"
    o = bpy.data.objects.new("NY_txt", cu); bpy.context.scene.collection.objects.link(o)
    me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    v = np.array([tuple(q.co) for q in me.vertices]); f = [tuple(p.vertices) for p in me.polygons]
    bpy.data.objects.remove(o); bpy.data.curves.remove(cu); bpy.data.meshes.remove(me)
    lo, hi = v.min(0), v.max(0)
    v = (v - [(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, 0]) / (hi[1] - lo[1])
    return np.stack([v[:, 0], -v[:, 2], v[:, 1]], 1), f


def text(b, s, font, at, height, mat, yaw=0., width=None, depth=0., bold=0., spacing=1.):
    """Letter `s` into mesh b; `at` is the centre of the line. Reads correctly when seen from -Y at yaw 0. width limits the line."""
    v, f = glyphs(s, font, depth, bold, spacing)
    w = v[:, 0].max() - v[:, 0].min()
    k = min(height, width / w) if width else height
    T = Matrix.Translation(at) @ Matrix.Rotation(yaw, 4, "Z")
    b.add([tuple(T @ Vector((p * k).tolist())) for p in v], f, mat)
    return w * k


# ------------------------------------------------------------------ geometry
def fillet(pts, r, seg=9):
    """Round listed corners of a polygon. pts [(x, y)], r = radius per corner."""
    out, n = [], len(pts)
    for i in range(n):
        p, a, c = Vector(pts[i]), Vector(pts[i - 1]), Vector(pts[(i + 1) % n])
        if r[i] <= 0:
            out.append(tuple(p)); continue
        s, e = p + (a - p).normalized() * r[i], p + (c - p).normalized() * r[i]
        o = s + e - p                                    # right-angled corners only
        a0, a1 = math.atan2(s.y - o.y, s.x - o.x), math.atan2(e.y - o.y, e.x - o.x)
        d = (a1 - a0 + math.pi) % (2 * math.pi) - math.pi
        out += [(o.x + r[i] * math.cos(a0 + d * k / seg), o.y + r[i] * math.sin(a0 + d * k / seg)) for k in range(seg + 1)]
    return out


def inset(pts, d):
    """Offset a counter-clockwise polygon inwards."""
    n, out = len(pts), []
    for i in range(n):
        p, a, c = Vector(pts[i]), Vector(pts[i - 1]), Vector(pts[(i + 1) % n])
        u, w = (p - a).normalized(), (c - p).normalized()
        n1, n2 = Vector((-u.y, u.x)), Vector((-w.y, w.x))
        m = (n1 + n2); m = m / max(m.length_squared / 2, .2)
        out.append(tuple(p + m * d))
    return out


def rampbox(b, x0, x1, y0, y1, h0, h1, mat, step=2.):
    """Long member that follows the road profile."""
    n = max(1, math.ceil((y1 - y0) / step))
    ys = [y0 + (y1 - y0) * i / n for i in range(n + 1)]
    V = [(x, y, FLAT(y) + h) for y in ys for x, h in ((x0, h0), (x1, h0), (x1, h1), (x0, h1))]
    F = [(0, 1, 2, 3), tuple(4 * n + q for q in (3, 2, 1, 0))]
    for i in range(n):
        a, c = 4 * i, 4 * i + 4
        F += [(a, c, c + 1, a + 1), (a + 1, c + 1, c + 2, a + 2), (a + 2, c + 2, c + 3, a + 3), (a + 3, c + 3, c, a)]
    b.add(V, F, mat)


class _Flat:
    mode = None

    def __call__(self, y):
        return Z(y, self.mode)


FLAT = _Flat()                                           # current road height function; the clips' long tunnels switch its mode


# ------------------------------------------------------------------ light anchors
LIGHTS = []


def light(kind, at, aim, color, watts, size, spread=160, gloss=False, far=95., group="street", **k):
    """Real lamp in lap coordinates; scene.py places it each frame. aim = point the lamp looks at."""
    LIGHTS.append(dict(kind=kind, at=tuple(at), aim=tuple(aim), color=color, watts=watts, size=size, spread=spread, gloss=gloss, far=far, group=group, **k))
