"""Second-pass forms of Nocturne: stone dress for the clock towers, the late tram with its track and wire, posters, pipes and
cables on the trestle, delivery corner. Same conventions as noc_place.py (lap coordinates, kit.B meshes)."""
import math, random
import bpy
import numpy as np
from mathutils import Matrix, Vector
import kit, plan
from kit import B, inst
from noc_mats import blocks, new_mat, scan

P = plan.LAP
TRAM = -8.6                                         # tram track: the inner oncoming lane, metres from the kerb lane
WIRE = 4.42                                         # contact wire, under the cross girders of the trestle


# ------------------------------------------------------------------------------------------------ materials
def pane(name, tint=(.80, .86, .84), dirt=.16):
    """Thin wet window glass: clear, with a mirror share that grows at grazing angles and a dirty film at the edge."""
    m, k, _ = new_mat(name, False)
    f = k.math("MULTIPLY", k.n("ShaderNodeFresnel", IOR=1.5).outputs[0], 1.6, clamp=True)
    g = k.n("ShaderNodeMixShader", i0=f, i1=k.n("ShaderNodeBsdfTransparent", Color=(*tint, 1)), i2=k.n("ShaderNodeBsdfGlossy", Roughness=.05))
    d = k.math("MULTIPLY", k.ramp(k.noise(k.pos(), 5., 4., .7), .45, .75), dirt)
    kit.output(m, k, k.n("ShaderNodeMixShader", i0=d, i1=g, i2=k.n("ShaderNodeBsdfDiffuse", Color=(.10, .095, .085, 1))))
    return m


def poster(name, seed):
    """Pasted bills: sheets of old print in rows, torn, rain-dark; colour blocks and lines, no words."""
    m, k, bs = new_mat(name); s = k.n("ShaderNodeSeparateXYZ", i0=k.n("ShaderNodeUVMap").outputs[0]).outputs
    cell = k.n("ShaderNodeCombineXYZ", X=k.math("FLOOR", s[0]), Y=k.math("FLOOR", s[1]), Z=float(seed)).outputs[0]
    wn = k.n("ShaderNodeSeparateColor", Color=k.n("ShaderNodeTexWhiteNoise", Vector=cell).outputs[1]).outputs
    u, v = k.math("FRACT", s[0]), k.math("FRACT", s[1])
    ink = k.n("ShaderNodeHueSaturation", Hue=wn[0], Saturation=k.ramp(wn[1], 0, 1, .35, .95), Value=k.ramp(wn[2], 0, 1, .35, 1.1), Color=(.34, .06, .04, 1)).outputs[0]
    c = k.mix(k.math("GREATER_THAN", v, k.ramp(wn[1], 0, 1, .30, .62)), (.42, .39, .32), ink)
    lines = k.math("MULTIPLY", k.math("GREATER_THAN", k.math("FRACT", k.math("MULTIPLY", v, 17.)), .55), k.math("LESS_THAN", v, .28))
    word = k.math("GREATER_THAN", k.n("ShaderNodeTexWhiteNoise", Vector=k.n("ShaderNodeCombineXYZ", X=k.math("FLOOR", k.math("MULTIPLY", s[0], 23.)), Y=k.math("FLOOR", k.math("MULTIPLY", s[1], 17.)), Z=1.)).outputs[0], .3)
    c = k.mix(k.math("MULTIPLY", lines, word), c, (.03, .03, .035))
    disc = k.math("LESS_THAN", k.math("SQRT", k.math("ADD", k.math("POWER", k.math("SUBTRACT", u, .5), 2.), k.math("POWER", k.math("SUBTRACT", v, .68), 2.))), k.ramp(wn[0], 0, 1, .08, .27))
    c = k.mix(disc, c, (.46, .40, .27))
    pos = k.pos(); torn = k.ramp(k.math("ADD", k.noise(pos, 5.5, 6., .72), k.math("MULTIPLY", wn[2], .10)), .60, .62)
    edge = k.math("MAXIMUM", k.math("GREATER_THAN", k.math("ABSOLUTE", k.math("SUBTRACT", u, .5)), .48), k.math("GREATER_THAN", k.math("ABSOLUTE", k.math("SUBTRACT", v, .5)), .485))
    c = k.mix(k.math("MAXIMUM", torn, edge), c, (.055, .047, .04))
    c = k.mix(k.ramp(k.noise(k.vm("MULTIPLY", pos, (3., 3., .3)), 1.8, 5., .7), .42, .75, 0., .7), c, (.02, .018, .016))
    k.set(bs.inputs["Base Color"], c); bs.inputs["Roughness"].default_value = .42
    bs.inputs["Coat Weight"].default_value, bs.inputs["Coat Roughness"].default_value, bs.inputs["Coat IOR"].default_value = .5, .12, 1.33
    k.set(bs.inputs["Normal"], k.n("ShaderNodeBump", Strength=.6, Distance=.003, Height=k.math("ADD", k.noise(pos, 13., 4.), torn)))
    return m


kit.LIB.update({
    "NOC_Tower": lambda n: scan(n, "medieval_blocks_03", 2.4, (1., .94, .82), 2.1, .5, 1.3, dirt=.7),
    "NOC_TowerTrim": lambda n: blocks(n, 1.9, 2.6, .006, (.270, .255, .220), .12, .55, .45, .005),
    "NOC_Pane": pane,
    "NOC_Posters": lambda n: poster(n, 3),
    "NOC_TramGreen": lambda n: kit.paint(n, (.012, .050, .034), .24, 0., .45, .6, .0006, local=True),
    "NOC_TramCream": lambda n: kit.paint(n, (.38, .33, .22), .26, 0., .55, .6, .0006, local=True),
    "NOC_TramSeat": lambda n: kit.paint(n, (.060, .026, .012), .45, 0., .3, .2, local=True),
    "NOC_TramFloor": lambda n: kit.paint(n, (.05, .045, .04), .5, 0., .6, local=True),
    "NOC_TramCeil": lambda n: kit.paint(n, (.44, .40, .31), .5, 0., .3, local=True),
    "NOC_TramGlow": lambda n: kit.glow(n, (1., .74, .44), 7., False),
    "NOC_TramSign": lambda n: kit.glow(n, (1., .80, .52), 2.6, False),
    "NOC_TrackSteel": lambda n: kit.paint(n, (.34, .33, .32), .16, 1., .3),
    "NOC_TrackBed": lambda n: scan(n, "cobblestone_floor_08", 1.5, (.86, .93, 1.), .36, .3, 1.4, dirt=.4, wet="concrete"),
    "NOC_Cable": lambda n: kit.paint(n, (.010, .010, .011), .5, 0., .3),
})


# ------------------------------------------------------------------------------------------------ clock tower
def tower_dress(name, col, at, yaw, H, w=4.5, dial=True):
    """Stone relief for one kit clock tower (front on -Y, 2w square): battered foot, quoins, strings, lesenes, arched corbel
    table, carved dial surround, balustrade, louvres, pinnacles, lucarnes. One face is built and turned four times."""
    T, S = "NOC_TowerTrim", "NOC_Tower"
    f = B(); z1, z2, z3 = H * .55, H * .72, H * .9
    def ledge(z, h, o, mat=T, half=None):                       # weathered top, throat below: throws a line of shade
        q = (half or w) + o
        f.add([(-q, -o, z), (q, -o, z), (q, -o, z + h * .55), (-q, -o, z + h * .55), (-q + o, .0, z + h), (q - o, .0, z + h), (-q + o, 0, z), (q - o, 0, z)],
              [(0, 1, 2, 3), (3, 2, 5, 4), (6, 7, 1, 0)], mat)
        f.box((-q + .05, -o * .55, z - .10), (q - .05, 0, z), mat, 0)
    ledge(0, 1.35, .62, S); ledge(1.35, .55, .46); ledge(3.72, .34, .30)
    for sx in (-1, 1):                                          # quoins, long and short
        z, i = 1.95, 0
        while z < z3 - .8:
            L = 1.15 if i % 2 else .72
            if not (z1 - .9 < z < z1 + .35 or z2 - .9 < z < z2 + .3):
                f.box((sx * w, -.235, z + .015), (sx * (w - L), .0, z + .515), S, .035)
            z += .53; i += 1
        f.box((sx * 1.62 - .19, -.16, 4.1), (sx * 1.62 + .19, 0, z1 - 1.75), T, .03)      # lesenes up the shaft
    n = max(1, int((H * .55 - 4) / 6)); h = (H * .55 - 4) / n
    for k in range(1, n):
        ledge(4 + k * h - .15, .30, .24)
    bay = (2 * w - 1.9) / 8                                      # corbel table: eight little round arches on stepped brackets
    for i in range(9):
        x = -w + .95 + bay * i
        f.box((x - .13, -.42, z1 - 1.05), (x + .13, 0, z1 - .55), T, .03); f.box((x - .10, -.26, z1 - 1.38), (x + .10, 0, z1 - 1.05), T, .03); f.box((x - .08, -.13, z1 - 1.62), (x + .08, 0, z1 - 1.38), T, .02)
    for i in range(8):
        c = -w + .95 + bay * (i + .5); r = bay / 2 - .13; A = np.linspace(0, math.pi, 9); zz = z1 - .95
        V = [(c + r * math.cos(a), -.42, zz + r * math.sin(a)) for a in A] + [(c + bay / 2 * (1 - 2 * j / 8), -.42, z1 - .42) for j in range(9)] + [(c + r * math.cos(a), 0, zz + r * math.sin(a)) for a in A]
        f.add(V, [q for j in range(8) for q in ((j, j + 1, 10 + j, 9 + j), (18 + j, 19 + j, j + 1, j))], T)
    ledge(z1 - .42, .55, .72)
    if dial:                                                    # moulded ring in a sunk square with carved spandrels
        zc, R = H * .635, w * .6; q = R + .62
        f.lathe([(R + .02, -.05), (R + .05, -.30), (R + .16, -.36), (R + .30, -.33), (R + .36, -.20), (R + .47, -.17), (R + .52, 0)], T, (0, 0, zc), 56, "y")
        for i in range(12):
            a = math.pi / 6 * i; c_, s_ = math.cos(a), math.sin(a); f.lathe([(.0, -.43), (.10, -.40), (.12, -.30)], T, ((R + .23) * c_, 0, zc + (R + .23) * s_), 8, "y")
        for sx in (-1, 1):
            f.box((sx * q, -.22, zc - q), (sx * (q + .26), 0, zc + q), T, .04)
            f.lathe([(0, -.24), (.12, -.22), (.17, -.14), (.30, -.20), (.36, -.10), (.38, 0)], T, (sx * (R * .93), 0, zc + R * .93), 10, "y", False)
            f.lathe([(0, -.24), (.12, -.22), (.17, -.14), (.30, -.20), (.36, -.10), (.38, 0)], T, (sx * (R * .93), 0, zc - R * .93), 10, "y", False)
        f.box((-q - .26, -.22, zc - q - .26), (q + .26, 0, zc - q), T, .04)
    ledge(z2 - .30, .5, .55)
    zb = z2 + .22                                               # balustrade before the belfry openings
    f.box((-w - .5, -.62, zb - .06), (w + .5, -.36, zb + .06), T, .02); f.box((-w - .52, -.66, zb + .92), (w + .52, -.32, zb + 1.10), T, .04)
    for i in range(19):
        x = -w - .1 + (2 * w + .2) * i / 18
        if i % 6 == 0: f.box((x - .17, -.65, zb), (x + .17, -.33, zb + 1.2), T, .03)
        else: f.lathe([(.075, 0), (.05, .12), (.095, .34), (.05, .66), (.08, .86)], T, (x, -.49, zb + .06), 7)
    for x in (-w * .45, w * .45):                               # louvres and shafts of the belfry
        for j in range(8):
            z = z2 + H * .025 + .25 + j * H * .013
            f.add([(x - w * .2, .28, z + .22), (x + w * .2, .28, z + .22), (x + w * .2, .06, z), (x - w * .2, .06, z)], [(0, 1, 2, 3), (3, 2, 1, 0)], "NOC_Timber")
    for x in (-w * .72, 0., w * .72):
        f.lathe([(.24, 0), (.24, .22), (.16, .34), (.15, H * .115), (.20, H * .118), (.27, H * .13), (.27, H * .136)], T, (x, -.12, z2 + .2), 12)
    ledge(z3 - .36, .62, .78)
    for i in range(16):
        x = -w - .2 + (2 * w + .4) * i / 15; f.box((x - .13, -.62, z3 - .74), (x + .13, 0, z3 - .40), T, .03)
    f.lathe([(.52, z3 + .2), (.52, z3 + 1.2), (.66, z3 + 1.35), (.44, z3 + 1.6), (.06, z3 + 4.0), (.13, z3 + 4.15), (0, z3 + 4.3)], T, (-w + .12, .12, 0), 4, smooth=False)
    zl = z3 + 1.7; yl = .55 + (zl - z3) / 2.4 - .6
    f.box((-.8, yl - .3, zl - .4), (.8, yl + 1.6, zl + 1.7), T, .03); f.add([(-1.0, yl - .42, zl + 1.65), (1.0, yl - .42, zl + 1.65), (0, yl - .42, zl + 2.9), (0, yl + 2.2, zl + 2.9), (-1.0, yl + 2.2, zl + 1.65), (1.0, yl + 2.2, zl + 1.65)], [(0, 1, 2), (1, 5, 3, 2), (0, 2, 3, 4)], "NOC_Slate")
    f.box((-.45, yl - .33, zl), (.45, yl - .29, zl + 1.3), "NOC_WinDim", 0); f.box((-.03, yl - .37, zl), (.03, yl - .32, zl + 1.3), "NOC_IronDark", 0)
    b = B()
    for i in range(4):
        b.merge(f, Matrix.Translation((0, w, 0)) @ Matrix.Rotation(math.pi / 2 * i, 4, "Z") @ Matrix.Translation((0, -w, 0)))
    b.tube([(-w + .9, -.17, 1.9), (-w + .9, -.17, z1 - 1.7)], .055, "NOC_IronDark", 8)
    return b.obj(name, col, at, yaw)


def tower_lamps(at, yaw, H, w=4.5, faces=(0, 1, 3), watts=1.):
    """Floodlights in the ground, on the corbel ledge and in the belfry: [(place, aim, watts, colour, cone)]. Steep, so relief throws shade."""
    M = Matrix.Translation(at) @ Matrix.Rotation(yaw, 4, "Z") @ Matrix.Translation((0, w, 0)); out = []; warm, amber = (1., .72, .42), (1., .60, .28)
    for i in faces:
        R = M @ Matrix.Rotation(math.pi / 2 * i, 4, "Z") @ Matrix.Translation((0, -w, 0))
        for x in (-w * .62, w * .62):
            p = R @ Vector((x, -2.6, .35)); q = R @ Vector((x * .55, .2, H * .40)); out.append((tuple(p), tuple(q - p), 3600. * watts, warm, 70))
        for x in (-w * .75, w * .75):
            p = R @ Vector((x, -1.35, H * .55 + .25)); q = R @ Vector((x * .5, .1, H * .69)); out.append((tuple(p), tuple(q - p), 230. * watts, amber, 95))
        p = R @ Vector((0, -1.3, H * .72 + 1.3)); q = R @ Vector((0, .2, H * .87)); out.append((tuple(p), tuple(q - p), 170. * watts, amber, 120))
    return out


# ------------------------------------------------------------------------------------------------ tram
def off(y, d):
    s = plan.slope(y); n = math.hypot(1, s)
    return plan.x_road(y) + d / n, y - d * s / n


def tram_track(col):
    """Grooved rails between stone setts in the inner oncoming lane, contact wire on spans."""
    n = 400; Y = [P * i / n for i in range(n + 1)]; b = B()
    def band(d0, d1, z, mat):
        V = [(*off(y, d), z) for y in Y for d in (d0, d1)]; b.add(V, [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(n)], mat)
    for s in (-1, 1):
        c = TRAM + s * .7175; band(c - .15, c + .15, .0075, "NOC_TrackBed"); band(c - .035, c + .035, .0105, "NOC_TrackSteel"); g = c - s * .055; band(g - .019, g + .019, .0100, "NOC_Black"); band(g - s * .03 - .009, g - s * .03 + .009, .0105, "NOC_TrackSteel")
    b.obj("NOC_TramTrack", col)
    b = B(); b.tube([(*off(y, TRAM), WIRE) for y in Y[::2]], .007, "NOC_Cable", 5, False)
    b.tube([(*off(y, TRAM + .03), WIRE + .42 + .16 * math.cos(2 * math.pi * y / 40.)) for y in Y[::2]], .006, "NOC_Cable", 5, False)
    for i, y in enumerate(np.arange(10., P, 20.)):
        if not 296 < y < 545:                                    # open street: cross spans from the central lamp posts to the far side
            a, c = off(y, -6.03), off(y, -14.9); b.tube([(*a, WIRE + 1.1), (*off(y, TRAM), WIRE + .50), (*c, WIRE + 1.2)], .006, "NOC_Cable", 5, False); b.tube([(*c, .1), (*c, WIRE + 1.4)], .07, "NOC_IronDark", 10); b.lathe([(.12, .1), (.12, .9), (.08, 1.0)], "NOC_IronDark", (*c, 0), 12)
            x, yy = off(y, TRAM); b.lathe([(.02, -.05), (.05, -.03), (.05, .03), (.02, .05)], "NOC_TramSeat", (x, yy, WIRE + .47), 8)
    b.obj("NOC_TramWire", col)


def text(s, size, mat, name, col, loc, rot, parent):
    c = bpy.data.curves.new(name, "FONT"); c.body, c.size, c.align_x, c.align_y, c.extrude = s, size, "CENTER", "CENTER", .002
    o = bpy.data.objects.new(name, c); col.objects.link(o); dg = bpy.context.evaluated_depsgraph_get(); me = bpy.data.meshes.new_from_object(o.evaluated_get(dg)); bpy.data.objects.remove(o); bpy.data.curves.remove(c)
    me.materials.clear(); me.materials.append(kit.M(mat)); o = bpy.data.objects.new(name, me); col.objects.link(o); o.parent, o.location, o.rotation_euler = parent, loc, rot
    return o


def tram(col):
    """Old four-axle street car, 13.2 m, lit saloon with benches and straps. Nose at +Y. Returns root and lamp points (local)."""
    root = bpy.data.objects.new("NOC_Tram", None); col.objects.link(root); L, W = 6.6, 1.17; G, C, I = "NOC_TramGreen", "NOC_TramCream", "NOC_IronDark"; b = B()
    def ring(z, w, l):                                          # plan outline with a three-sided nose at both ends
        return [(-w, -l + .75, z), (-w * .62, -l, z), (w * .62, -l, z), (w, -l + .75, z), (w, l - .75, z), (w * .62, l, z), (-w * .62, l, z), (-w, l - .75, z)]
    def shell(rows, mat, flip=False):
        for r0, r1 in zip(rows, rows[1:]):
            V = ring(*r0) + ring(*r1); b.add(V, [((i, (i + 1) % 8, 8 + (i + 1) % 8, 8 + i))[::-1 if flip else 1] for i in range(8)], mat)
    shell([(.42, W - .06, L - .1), (.60, W, L), (1.12, W, L)], G); shell([(1.12, W + .012, L + .012), (1.17, W + .012, L + .012)], "NOC_Bronze"); shell([(1.17, W, L), (1.40, W, L)], C)
    shell([(1.38, W + .035, L + .035), (1.43, W + .035, L + .035)], G); shell([(2.42, W, L), (2.72, W, L)], C); shell([(2.70, W + .05, L + .05), (2.76, W + .05, L + .05)], G)
    shell([(2.76, W + .02, L), (2.92, W - .12, L - .15), (3.0, W - .45, L - .6)], G); b.add(ring(3.0, W - .45, L - .6), [tuple(range(8))], G); b.add(ring(.42, W - .06, L - .1), [tuple(range(8))[::-1]], I)
    shell([(.44, W - .10, L - .16), (1.42, W - .05, L - .06)], "NOC_TramSeat", True); shell([(2.42, W - .05, L - .06), (2.74, W - .06, L - .1)], "NOC_TramCeil", True)
    b.add(ring(.80, W - .08, L - .1), [tuple(range(8))], "NOC_TramFloor"); b.add(ring(2.72, W - .06, L - .1), [tuple(range(8))[::-1]], "NOC_TramCeil")
    b.box((-.42, -4.6, 3.0), (.42, 4.6, 3.24), G, .06)            # clerestory
    a, c = ring(1.41, W - .015, L - .015), ring(2.44, W - .015, L - .015)
    for i in range(8):                                          # posts and panes
        j = (i + 1) % 8; p0, p1, q0, q1 = (Vector(v) for v in (a[i], a[j], c[i], c[j])); n = 9 if (p1 - p0).length > 6 else 1
        b.add([p0, p1, q1, q0], [(0, 1, 2, 3)], "NOC_Pane")
        for k in range(n + 1):
            u = p0.lerp(p1, k / n); v = q0.lerp(q1, k / n); t = .055; b.box((u.x - t, u.y - t, u.z), (u.x + t, u.y + t, v.z), C, .012)
        if n > 1:
            for k in range(n): u = p0.lerp(p1, (k + .5) / n); b.box((u.x - .02, u.y - (p1 - p0).length / n / 2, 2.12), (u.x + .02, u.y + (p1 - p0).length / n / 2, 2.15), C, 0)
    for s in (-1, 1):
        for i in range(8):                                      # cross benches, straps
            y = -4.6 + i * 1.3; b.box((s * .32, y, 1.14), (s * (W - .12), y + .46, 1.24), "NOC_TramSeat", .02); b.box((s * .32, y - .05, 1.24), (s * (W - .12), y + .02, 1.86), "NOC_TramSeat", .02); b.box((s * .34, y + .02, .8), (s * .40, y + .4, 1.14), I, 0)
        b.tube([(s * .3, -5., 2.42), (s * .3, 5., 2.42)], .016, "NOC_Bronze", 8)
        for i in range(12): b.tube([(s * .3, -4.8 + i * .85, 2.42), (s * .3, -4.8 + i * .85, 2.16)], .012, "NOC_TramSeat", 5)
        for i in range(6): b.lathe([(.02, 2.70), (.09, 2.66), (.10, 2.60), (0, 2.55)], "NOC_TramGlow", (s * .55, -4.4 + 1.76 * i, 0), 10)
        for y in (-4.1, 4.1): b.box((s * (W + .01) - .02, y - .52, .55), (s * (W + .01) + .02, y - .48, 2.42), G, .005)
    for y in (-4.1, -2.4, 2.4, 4.1):
        for s in (-1, 1): b.lathe([(.05, -.06), (.33, -.06), (.36, -.03), (.33, .05), (.05, .05)], I, (s * .72, y, .345), 20, "x")
    for y in (-3.25, 3.25):
        for s in (-1, 1): b.box((s * .96 - .05, y - 1.35, .28), (s * .96 + .05, y + 1.35, .48), I, .02)
    for s in (-1, 1):                                           # both ends: buffer beam, lamp, route box
        b.box((-W * .62, s * L - .02, .36), (W * .62, s * (L + .12), .60), I, .03); b.lathe([(.17, 0), (.18, s * .06), (.15, s * .10)], "NOC_Bronze", (0, s * L, 1.02), 18, "y"); b.lathe([(.145, s * .085), (0, s * .10)], "NOC_LampWarm" if s > 0 else "NOC_LampRed", (0, s * L, 1.02), 18, "y")
        b.box((-.62, s * L - .03, 2.46), (.62, s * (L + .05), 2.70), I, .01); b.box((-.57, s * (L + .045), 2.49), (.57, s * (L + .058), 2.67), "NOC_TramSign", 0)
    b.tube([(0, -.6, 3.26), (0, -3.9, WIRE - .02)], .022, I, 8); b.lathe([(.16, 3.24), (.16, 3.34), (.05, 3.4)], I, (0, -.6, 0), 14)
    inst(b.mesh("NOC_TramBody"), "NOC_TramBody", col, parent=root)
    text("7  HARBOUR", .15, "NOC_Black", "NOC_TramText", col, (0, L + .062, 2.578), (math.pi / 2, 0, math.pi), root)
    return root, [((0, -3.0, 2.5), (0, 0, -1), 75.), ((0, 3.0, 2.5), (0, 0, -1), 75.), ((0, L + .2, 1.02), (0, 1, -.16), 320.)]


# ------------------------------------------------------------------------------------------------ street skin
def trestle_dress(col, bents, rnd):
    """Bills on the columns, conduits, drain pipes and drooping cables, bolted gussets: near-range detail of the street."""
    b = B(); H = 7.0 - .38 - .95
    for i, (y, use) in enumerate(bents):
        for x in use:
            if rnd.random() < .62:                              # bills wrapped round the foot of the box column
                z, h, w = rnd.uniform(1.0, 1.35), rnd.uniform(.62, 1.15), .27; u = rnd.randint(0, 40); n = 1 if h < .8 else 2
                for sy in (-1, 1): b.add([(x - w, y + sy * .205, z), (x + w, y + sy * .205, z), (x + w, y + sy * .205, z + h), (x - w, y + sy * .205, z + h)], [(0, 1, 2, 3)[::-sy]], "NOC_Posters", [[(u, 0), (u + 1, 0), (u + 1, n), (u, n)][::-sy]])
            if rnd.random() < .7:
                s = rnd.choice((-1, 1)); b.tube([(x + s * .31, y + .08, .2), (x + s * .31, y + .08, H - 1.1), (x + s * .5, y + .08, H - .9)], .038, "NOC_IronDark", 8)
                for z in (1., 2.4, 3.8): b.box((x + s * .25, y + .02, z), (x + s * .36, y + .14, z + .05), "NOC_Iron", .005)
            if rnd.random() < .4: b.box((x - .20, y - .36, 1.5), (x + .20, y - .20, 2.1), "NOC_Door", .015); b.tube([(x, y - .28, 2.1), (x, y - .28, 4.4)], .018, "NOC_IronDark", 6)
        for x in use:                                           # knee braces make the frame read as ironwork
            for s in (-1, 1):
                q = x + s * 1.15
                if use[0] - .7 < q < use[-1] + .7:
                    for sy in (-.10, .10): b.tube([(x + s * .2, y + sy, H - 2.25), (q, y + sy, H - 1.06)], .038, "NOC_Iron", 6)
                    b.add([(x + s * .2, y, H - 1.05), (x + s * .85, y, H - 1.05), (x + s * .2, y, H - 1.75)], [(0, 1, 2), (2, 1, 0)], "NOC_Iron")
    ys = [y for y, _ in bents]
    for (y0, a), (y1, c) in zip(bents, bents[1:]):
        for x, r, sag in ((-1.9, .022, .16), (-1.72, .013, .30), (.9, .016, .22), (-10.4, .02, .2)):
            b.tube([(x, y0 + (y1 - y0) * t, H - 1.12 - sag * 4 * t * (1 - t)) for t in np.linspace(0, 1, 9)], r, "NOC_Cable", 6, False)
    b.obj("NOC_TrestleDress", col)
