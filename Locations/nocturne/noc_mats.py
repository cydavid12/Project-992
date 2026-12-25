"""Nocturne materials, sky and rain haze. Registered in the shared street kit under NOC_ names, so kit.B meshes can name them."""
import math, os, sys
import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
for p in (HERE, ROOT + "/World", ROOT + "/Locations/tokyo", ROOT + "/Effects", ROOT + "/Vehicle", ROOT + "/Motion"):
    if p not in sys.path:
        sys.path.append(p)
import kit, plan  # noqa: E402
from kit import NT, new_mat, output  # noqa: E402

P = plan.LAP


def blocks(name, w, h, joint, col, spread, rough=.55, mortar=.35, relief=.006, wet=None, moss=0., seed=0.):
    """Coursed stone, brick or paving in world metres. Block sizes are fitted to a whole number per lap."""
    m, k, bs = new_mat(name)
    w = P / round(P / w)
    wb = k.n("ShaderNodeGroup", {"node_tree": kit._worldbox()}); pos = k.pos()
    br = k.n("ShaderNodeTexBrick", {"offset": .5}, Vector=wb.outputs[0], Color1=(1, 1, 1), Color2=(0, 0, 0), Mortar=(.5, .5, .5),
             **{"Scale": 1., "Mortar Size": joint, "Mortar Smooth": .25, "Bias": 0., "Brick Width": w, "Row Height": h})
    tone = k.n("ShaderNodeSeparateColor", Color=br.outputs[0]).outputs[0]
    fine, mid, big = k.noise(pos, 38., 5., .7), k.noise(pos, 3.1, 5., .65), k.noise(pos, .23, 4.)
    v = k.math("MULTIPLY", k.ramp(tone, 0, 1, 1 - spread, 1 + spread), k.math("MULTIPLY", k.ramp(fine, .3, .7, .72, 1.25), k.math("MULTIPLY", k.ramp(mid, .3, .7, .78, 1.15), k.ramp(big, .35, .65, .75, 1.15))))
    c = k.mix(1., col, k.grey(v), "MULTIPLY")
    c = k.mix(br.outputs[1], c, tuple(q * mortar for q in col))
    run = k.noise(k.vm("MULTIPLY", pos, (2.6, 2.6, .09)), 1.4, 6., .7)                       # soot and rain runs
    dirt = k.math("MULTIPLY", k.ramp(run, .47, .72), .75)
    c = k.mix(dirt, c, (.009, .009, .009))
    if moss:
        c = k.mix(k.math("MULTIPLY", k.ramp(k.noise(pos, 1.1, 5., .7), .55, .7), moss), c, (.018, .026, .012))
    k.set(bs.inputs["Base Color"], c)
    k.set(bs.inputs["Roughness"], k.ramp(k.math("ADD", mid, k.math("MULTIPLY", dirt, -.35)), .1, .7, rough * .45, min(1., rough * 1.35)))
    ht = k.math("SUBTRACT", k.math("ADD", k.math("MULTIPLY", fine, .35), k.math("MULTIPLY", tone, .25)), br.outputs[1])
    k.set(bs.inputs["Normal"], k.n("ShaderNodeBump", Strength=.8, Distance=relief, Height=ht))
    if wet:
        m["p992_wet"] = wet
    else:                                     # rain film on walls: broken, stronger where water runs
        k.set(bs.inputs["Coat Weight"], k.ramp(run, .40, .62, .15, .85)); bs.inputs["Coat Roughness"].default_value = .14; bs.inputs["Coat IOR"].default_value = 1.33
    return m


def iron(name, col, rust=.5):
    """Old riveted ironwork: many coats of paint, rust at the edges and below joints, wet."""
    m, k, bs = new_mat(name); pos = k.pos()
    a, b = k.noise(pos, 2.3, 6., .72), k.noise(k.vm("MULTIPLY", pos, (7., 7., .8)), 1.1, 5., .65)
    r = k.math("MULTIPLY", k.ramp(k.math("ADD", k.math("MULTIPLY", a, .6), k.math("MULTIPLY", b, .4)), .50, .60), rust)
    c = k.mix(r, k.mix(k.ramp(k.noise(pos, .8, 3.), .3, .7), col, tuple(q * .6 for q in col)), k.mix(k.noise(pos, 17., 4.), (.035, .013, .006), (.11, .038, .012)))
    k.set(bs.inputs["Base Color"], c)
    k.set(bs.inputs["Roughness"], k.ramp(k.math("ADD", r, k.math("MULTIPLY", b, .4)), .1, 1., .22, .75))
    bs.inputs["Coat Weight"].default_value, bs.inputs["Coat Roughness"].default_value, bs.inputs["Coat IOR"].default_value = .6, .12, 1.33
    k.set(bs.inputs["Normal"], k.n("ShaderNodeBump", Strength=.5, Distance=.004, Height=k.math("ADD", k.noise(pos, 30., 4.), k.math("MULTIPLY", r, .8))))
    return m


TEX = os.path.join(ROOT, "cache", "nocturne")


def scan(name, tex, size, tint, gain=1., sat=.6, nrm=1., rough=(0., 1.), dirt=.7, wet=None, film=(.15, .85), paint=None, moss=0.):
    """Scanned stone, brick, paving or ironwork in world metres (whole repeats per lap), with large tone drift, soot and rain runs.
    paint=(colour, amount): coats of paint of that colour where the scan is pale, bare rust where it is dark. film: rain film on walls."""
    m, k, bs = new_mat(name); size = P / round(P / size)
    wb, pos = k.n("ShaderNodeGroup", {"node_tree": kit._worldbox()}), k.pos(); uv = k.vm("SCALE", wb.outputs[0], scale=1 / size)
    c, nn, r = (k.n("ShaderNodeTexImage", {"image": kit.image(f"{TEX}/{tex}_{q}.jpg", q != "d")}, Vector=uv).outputs[0] for q in "dnr")
    lum = k.n("ShaderNodeRGBToBW", Color=c).outputs[0]
    c = k.mix(1., k.n("ShaderNodeHueSaturation", Saturation=sat, Value=gain, Color=c).outputs[0], tint, "MULTIPLY")
    if paint: c = k.mix(k.math("MULTIPLY", k.ramp(lum, .10, .22), paint[1]), c, k.mix(1., k.grey(k.ramp(lum, .1, .5, .55, 1.5)), paint[0], "MULTIPLY"))
    big = k.noise(pos, .31, 4., .62); run = k.noise(k.vm("MULTIPLY", pos, (2.6, 2.6, .09)), 1.4, 5., .7)
    c = k.mix(1., c, k.grey(k.ramp(big, .32, .68, .62, 1.22)), "MULTIPLY"); d = k.math("MULTIPLY", k.ramp(run, .46, .70), dirt); c = k.mix(d, c, (.009, .009, .009))
    if moss: c = k.mix(k.math("MULTIPLY", k.ramp(big, .5, .64), moss), c, (.018, .026, .012))
    k.set(bs.inputs["Base Color"], c)
    k.set(bs.inputs["Roughness"], k.math("ADD", k.math("MULTIPLY", k.n("ShaderNodeSeparateColor", Color=r).outputs[0], rough[1]), rough[0], clamp=True))
    v = k.n("ShaderNodeSeparateXYZ", i0=k.vm("SUBTRACT", k.vm("SCALE", nn, scale=2.), (1, 1, 1))).outputs
    t = k.vm("ADD", k.vm("SCALE", wb.outputs[1], scale=k.math("MULTIPLY", v[0], nrm)), k.vm("SCALE", wb.outputs[2], scale=k.math("MULTIPLY", v[1], nrm)))
    k.set(bs.inputs["Normal"], k.vm("NORMALIZE", k.vm("ADD", k.n("ShaderNodeNewGeometry").outputs["Normal"], t)))
    if wet: m["p992_wet"] = wet
    else: k.set(bs.inputs["Coat Weight"], k.ramp(run, .40, .62, *film)); bs.inputs["Coat Roughness"].default_value = .12; bs.inputs["Coat IOR"].default_value = 1.33
    return m


def darken(m, f):
    """Old harbour asphalt: bitumen-dark, so that the wet road shows its lamps and not its own colour."""
    k = NT(m.node_tree); b = next((q for q in m.node_tree.nodes if q.type == "BSDF_PRINCIPLED"), None)
    if b is None or m.get("noc_dark"): return
    s = b.inputs["Base Color"]; v = s.links[0].from_socket if s.links else tuple(s.default_value)[:3]; k.set(s, k.mix(1., v, (f, f, f * 1.03), "MULTIPLY")); m["noc_dark"] = 1


def water(name):
    m, k, bs = new_mat(name); p = k.pos()
    im = bpy.data.images.get("NOC_Waves") or bpy.data.images.new("NOC_Waves", 256, 256, float_buffer=True, is_data=True)
    def tile(size, swap):
        s = k.n("ShaderNodeSeparateXYZ", i0=p).outputs
        v = k.n("ShaderNodeCombineXYZ", X=k.math("DIVIDE", s[1 if swap else 0], size), Y=k.math("DIVIDE", s[0 if swap else 1], size)).outputs[0]
        q = k.n("ShaderNodeSeparateXYZ", i0=k.n("ShaderNodeTexImage", {"image": im, "interpolation": "Cubic"}, Vector=v).outputs[0]).outputs
        return (q[1], q[0]) if swap else (q[0], q[1])
    a, b = tile(P / 25, False), tile(P / 83, True)
    n = [k.math("MULTIPLY", k.math("ADD", a[i], k.math("MULTIPLY", b[i], .7)), -1.) for i in (0, 1)]
    k.set(bs.inputs["Normal"], k.vm("NORMALIZE", k.n("ShaderNodeCombineXYZ", X=n[0], Y=n[1], Z=1.).outputs[0]))
    bs.inputs["Base Color"].default_value = (.004, .008, .012, 1); bs.inputs["Roughness"].default_value = .13; bs.inputs["IOR"].default_value = 1.33
    return m


class Waves:
    """Harbour chop on a repeating 32 m tile whose every component returns after 60 s."""

    def __init__(self, n=256, size=32., wind=5.5, slope=.085, seed=7):
        r = np.random.default_rng(seed); k1 = np.fft.fftfreq(n, size / n) * 2 * np.pi
        self.kx, self.ky = np.meshgrid(k1, k1); k = np.hypot(self.kx, self.ky); k[0, 0] = 1
        L = wind ** 2 / 9.81; d = np.clip((self.kx * -.5 + self.ky * .866) / k, 0, 1) ** 2 + .12
        A = np.sqrt(np.exp(-1 / (k * L) ** 2) / k ** 4 * d * np.exp(-(k * .05) ** 2)); A[0, 0] = 0
        self.h = A * (r.normal(size=(n, n)) + 1j * r.normal(size=(n, n)))
        self.w = np.maximum(1, np.round(np.sqrt(9.81 * k) / (2 * np.pi / 60))) * (2 * np.pi / 60)
        self.g, self.n = 1., n; self.g = slope / np.abs(self.slopes(0)).std()

    def slopes(self, t):
        H = self.h * np.exp(-1j * self.w * t)
        return np.stack([np.fft.ifft2(1j * q * H).real for q in (self.kx, self.ky)], -1) * self.g

    def update(self, t):
        im = bpy.data.images.get("NOC_Waves")
        if im:
            px = np.ones((self.n, self.n, 4), np.float32); px[..., :2] = self.slopes(t); im.pixels.foreach_set(px.ravel()); im.update()


# ------------------------------------------------------------------------------------------------ sky and haze
def _phase(k):
    """Two values on a circle that turns once per loop: every slow drift closes."""
    out = []
    for n in ("NOC_c", "NOC_s"):
        v = k.t.nodes.new("ShaderNodeValue"); v.name = n; out.append(v.outputs[0])
    return out


def set_phase(f):
    a = 2 * math.pi * f / plan.FRAMES
    for g in ("NOC_Sky", "P992_Sky_Haze"):
        t = bpy.data.node_groups.get(g)
        if t:
            for n, v in (("NOC_c", math.cos(a)), ("NOC_s", math.sin(a))):
                if n in t.nodes:
                    t.nodes[n].outputs[0].default_value = v


ZENITH, UPPER, HORIZON, GLOW = (.0075, .0145, .036), (.0125, .0235, .054), (.021, .035, .068), (.050, .040, .038)


def sky_group():
    """Direction -> radiance. Deep blue rain cloud: brighter blue low down, a faint warm stain above the lit quarters."""
    g = bpy.data.node_groups.get("NOC_Sky")
    if g:
        return g
    g = bpy.data.node_groups.new("NOC_Sky", "ShaderNodeTree"); k = NT(g)
    g.interface.new_socket("Dir", in_out="INPUT", socket_type="NodeSocketVector"); g.interface.new_socket("Color", in_out="OUTPUT", socket_type="NodeSocketColor")
    d = k.n("NodeGroupInput").outputs[0]; s = k.n("ShaderNodeSeparateXYZ", i0=d).outputs
    z = k.math("MAXIMUM", s[2], 0.)
    c = k.mix(k.ramp(z, .0, .22), HORIZON, UPPER); c = k.mix(k.ramp(z, .2, .85), c, ZENITH)
    # cloud base seen in perspective, slowly turning over
    co, si = _phase(k); q = k.math("DIVIDE", 1., k.math("ADD", z, .16))
    p = k.n("ShaderNodeCombineXYZ", X=k.math("ADD", k.math("MULTIPLY", s[0], q), k.math("MULTIPLY", co, .16)), Y=k.math("ADD", k.math("MULTIPLY", s[1], q), k.math("MULTIPLY", si, .16)), Z=k.math("MULTIPLY", co, .1)).outputs[0]
    cl = k.noise(k.vm("ADD", p, k.vm("SCALE", k.n("ShaderNodeTexNoise", Vector=p, Scale=.9, Detail=2.).outputs[1], scale=.8)), .75, 7., .58)
    c = k.mix(1., c, k.grey(k.ramp(cl, .3, .7, .62, 1.55)), "MULTIPLY")
    # city light on the cloud: ahead over the quarter, weaker across the river
    az = k.math("MAXIMUM", k.math("MULTIPLY", k.ramp(s[1], .55, 1.), 1.), k.math("MULTIPLY", k.ramp(k.math("MULTIPLY", s[0], -1.), .5, 1.), .55))
    w = k.math("MULTIPLY", k.math("MULTIPLY", az, k.ramp(z, .34, .02)), k.ramp(cl, .34, .66, .35, 1.))
    k.set(k.n("NodeGroupOutput").inputs[0], k.mix(k.math("MULTIPLY", w, .55), c, GLOW))
    return g


def world():
    w = bpy.data.worlds.new("NOC_World"); w.use_nodes = True; w.node_tree.nodes.clear(); k = NT(w.node_tree)
    s = k.n("ShaderNodeGroup", {"node_tree": sky_group()}, i0=k.n("ShaderNodeTexCoord").outputs["Generated"])
    k.set(k.n("ShaderNodeOutputWorld").inputs[0], k.n("ShaderNodeBackground", Color=s.outputs[0], Strength=1.))
    bpy.context.scene.world = w
    return w


def haze(beta=.0030, names=()):
    """Rain haze on camera rays, coloured by the sky behind. Drifting curtains thin and thicken it, so quarters of the far
    bank come and go. Uses the shared haze hook (World/sky_blender.apply_haze) with our own group."""
    import sky_blender
    g = bpy.data.node_groups.get("P992_Sky_Haze") or bpy.data.node_groups.new("P992_Sky_Haze", "ShaderNodeTree")
    assert sky_blender.P + "Haze" == g.name
    g.interface.new_socket("Shader", in_out="INPUT", socket_type="NodeSocketShader"); g.interface.new_socket("Alpha", in_out="INPUT", socket_type="NodeSocketFloat").default_value = 1.
    g.interface.new_socket("Shader", in_out="OUTPUT", socket_type="NodeSocketShader")
    k = NT(g); gi = k.n("NodeGroupInput")
    back = k.vm("SCALE", k.n("ShaderNodeNewGeometry").outputs["Incoming"], scale=-1.); s = k.n("ShaderNodeSeparateXYZ", i0=back).outputs
    dist = k.n("ShaderNodeCameraData").outputs["View Distance"]; co, si = _phase(k)
    v = k.n("ShaderNodeCombineXYZ", X=k.math("ADD", k.math("MULTIPLY", s[0], 3.4), k.math("MULTIPLY", co, .9)), Y=k.math("MULTIPLY", s[1], 3.4), Z=k.math("ADD", k.math("MULTIPLY", s[2], .8), k.math("MULTIPLY", si, .9))).outputs[0]
    cur = k.ramp(k.noise(v, 1., 3., .5), .36, .64, .45, 2.1)
    far = k.math("MULTIPLY", k.math("MAXIMUM", k.math("SUBTRACT", dist, 110.), 0.), cur)
    tau = k.math("MULTIPLY", k.math("ADD", k.math("MINIMUM", dist, 110.), far), -beta)
    cover = k.n("ShaderNodeAttribute", {"attribute_name": "cover"}).outputs["Fac"]          # no rain haze inside a tunnel
    tau = k.math("MULTIPLY", tau, k.math("SUBTRACT", 1., cover))
    T = k.math("POWER", math.e, tau)
    flat = k.vm("NORMALIZE", k.n("ShaderNodeCombineXYZ", X=s[0], Y=s[1], Z=k.math("MAXIMUM", s[2], .015)).outputs[0])
    em = k.n("ShaderNodeEmission", Color=k.n("ShaderNodeGroup", {"node_tree": sky_group()}, i0=flat).outputs[0], Strength=1.)
    ha = k.n("ShaderNodeMixShader", i0=gi.outputs[1], i1=k.n("ShaderNodeBsdfTransparent"), i2=em)
    fac = k.math("MULTIPLY", k.math("SUBTRACT", 1., T), k.n("ShaderNodeLightPath").outputs["Is Camera Ray"])
    k.set(k.n("NodeGroupOutput").inputs[0], k.n("ShaderNodeMixShader", i0=fac, i1=gi.outputs[0], i2=ha))
    skip = ("P992_FX", "NOC_Black", "NOC_Sky", "W992_Lining", "W992_Lamp", "W992_Reflector", "W992_TL_", "W992_TS_", "TL_", "TS_", "Dots Stroke")
    car = {s.material for o in bpy.data.collections["P992"].all_objects for s in o.material_slots if s.material} if "P992" in bpy.data.collections else set()
    return sky_blender.apply_haze([m for m in bpy.data.materials if m not in car and not m.name.startswith(skip)])


def wrap(trees_skip=("P992", "TV_", "Traffic", "Life", "NOC_Sky")):
    """World position becomes a position inside one lap in every place shader, so the next lap's copy of a wall is the same wall."""
    car = {s.material.node_tree for o in bpy.data.collections["P992"].all_objects for s in o.material_slots if s.material} if "P992" in bpy.data.collections else set()
    trees = [m.node_tree for m in bpy.data.materials if m.node_tree and not m.name.startswith(trees_skip) and m.node_tree not in car]
    trees += [g for g in bpy.data.node_groups if g.bl_idname == "ShaderNodeTree" and not g.name.startswith(trees_skip) and g not in car]
    n = 0
    for t in trees:
        links = [l for l in t.links if l.from_node.type == "NEW_GEOMETRY" and l.from_socket.name == "Position"]
        if t.get("p992_lap") or not links:
            continue
        t["p992_lap"] = 1; k = NT(t); s = k.n("ShaderNodeSeparateXYZ", i0=k.pos()).outputs
        y = k.t.nodes.new("ShaderNodeMath"); y.operation = "WRAP"; k.set(y.inputs[0], s[1]); y.inputs[1].default_value, y.inputs[2].default_value = P - 40., -40.
        v = k.n("ShaderNodeCombineXYZ", X=s[0], Y=y.outputs[0], Z=s[2]).outputs[0]
        for q in [l.to_socket for l in links]:
            t.links.new(v, q)
        n += 1
    return n


glow = kit.glow
kit.LIB.update({
    "NOC_Granite": lambda n: scan(n, "medieval_blocks_03", 2.4, (.86, .93, 1.), 1.25, .35, 1.3, dirt=.75),
    "NOC_Trim": lambda n: blocks(n, 2.0, 3.0, .008, (.115, .114, .110), .16, .55, .4, .005),
    "NOC_Pale": lambda n: blocks(n, 1.6, .62, .012, (.30, .285, .25), .14, .7, .5, .006),
    "NOC_Slate": lambda n: scan(n, "roof_slates_02", 3.2, (.62, .74, .86), .62, .25, 1.2, (-.12, .8), .5),
    "NOC_Brick": lambda n: scan(n, "church_bricks_03", 1.5, (1., .84, .74), .85, .9, 1.3, dirt=.75),
    "NOC_Flag": lambda n: scan(n, "precast_stone_paving", 1.9, (.90, .95, 1.), .62, .3, 1., dirt=.4, wet="concrete"),
    "NOC_Sett": lambda n: scan(n, "cobblestone_floor_08", 1.5, (.86, .93, 1.), .40, .3, 1.4, dirt=.4, wet="concrete"),
    "NOC_Kerb": lambda n: blocks(n, 1.0, 2.0, .008, (.17, .17, .168), .15, .55, .3, .003, wet="concrete"),
    "NOC_Quay": lambda n: scan(n, "medieval_blocks_03", 2.4, (.80, .90, .95), .85, .3, 1.5, dirt=.8, moss=.6),
    "NOC_Iron": lambda n: scan(n, "rusty_metal_04", 1.7, (1., .82, .68), .95, 1.1, 1.1, (-.08, .85), .45, film=(.35, .9), paint=((.036, .060, .054), .85)),
    "NOC_IronDark": lambda n: iron(n, (.012, .013, .014), .25),
    "NOC_Rail": lambda n: kit.paint(n, (.32, .31, .30), .25, 1., .3),
    "NOC_Timber": lambda n: kit.paint(n, (.035, .026, .020), .55, 0., .5, .3),
    "NOC_Bronze": lambda n: kit.paint(n, (.10, .065, .032), .38, .8, .5),
    "NOC_Ground": lambda n: blocks(n, 3., 3., .01, (.03, .03, .032), .2, .6, .4, .004, wet="concrete"),
    "NOC_Black": lambda n: kit.paint(n, (.002, .002, .002), .9),
    "NOC_Door": lambda n: kit.paint(n, (.030, .045, .040), .4, 0., .7, .3, var=.25),
    "NOC_DoorRed": lambda n: kit.paint(n, (.075, .020, .014), .4, 0., .7, .3),
    "NOC_Wagon": lambda n: scan(n, "rusty_metal_04", 1.9, (1., .70, .55), 1.1, 1.2, 1.1, (-.05, .9), .5, film=(.3, .8), paint=((.12, .038, .022), .8)),
    "NOC_WagonGrey": lambda n: scan(n, "rusty_metal_04", 2.1, (1., .82, .7), 1., .9, 1.1, (-.05, .9), .5, film=(.3, .8), paint=((.085, .095, .10), .8)),
    "NOC_Water": water,
    "NOC_LampWarm": lambda n: glow(n, (1., .64, .32), 26., False),
    "NOC_LampAmber": lambda n: glow(n, (1., .50, .18), 14., False),
    "NOC_LampCool": lambda n: glow(n, (.78, .90, 1.), 24., False),
    "NOC_LampRed": lambda n: glow(n, (1., .03, .015), 12., False),
    "NOC_WinWarm": lambda n: glow(n, (1., .56, .24), 1.5, False),
    "NOC_WinDim": lambda n: glow(n, (1., .62, .34), .35, False),
})
