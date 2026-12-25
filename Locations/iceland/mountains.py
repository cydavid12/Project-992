"""Far land: eroded table mountains (talus, stepped lava cliffs, gullies with old snow) and the outlet glacier, on one polar grid
around the car, dense enough that the skyline is real relief and not single triangles. Travels with the car like the sky.
RESERVED for events: FISSURE and GEYSER are kept free of anything bright."""
import bpy
import numpy as np

import air
import land as L_
import terrain as T
from terrain_core import fbm, polyline_query, smooth

# axis points (x right, y ahead, height of the plateau), half width at the plateau's foot; metres from the car at loop frame 0
MASSIFS = [dict(p=[(-1050, 5900, 760), (-250, 6250, 800), (700, 6500, 700), (1300, 6700, 560), (1950, 7000, 330)], w=1050, seed=3),
           dict(p=[(-3300, 2500, 420), (-2600, 3700, 560), (-3000, 5600, 760)], w=820, seed=17),
           dict(p=[(-5600, 7600, 980), (-3700, 8600, 1080), (-2500, 10400, 1150)], w=1500, seed=29),
           dict(p=[(-9000, 4000, 700), (-6500, 4700, 820)], w=1500, seed=41),
           dict(p=[(300, 12400, 520), (2300, 12900, 640), (4300, 13800, 420), (5600, 14300, 240)], w=900, seed=53)]
FISSURE = dict(ridge=0, x=700, y=6500, note="crest of the ridge right of the glacier")
GEYSER = dict(s=600, u=-420, note="steam field left of the road")


def massif(x, y, p, w, seed):
    """Height, snow, rock and talus shares of one flat-topped range. Gullies follow the fall line because their noise lives on the perimeter."""
    p = np.array(p, float); d, t, side, _, _ = polyline_query(x.ravel(), y.ravel(), p[:, :2]); d, t, side = (np.reshape(q, x.shape) for q in (d, t, side))
    L = np.r_[0, np.cumsum(np.hypot(*np.diff(p[:, :2], axis=0).T))]; H = np.interp(t, L, p[:, 2])
    a = t * side + np.where((t <= 1) | (t >= L[-1] - 1), np.arctan2(y - p[0, 1], x - p[0, 0]) * w * .8, 0)
    big = fbm(x / 1500, y / 1500, 3, seed=seed); H = H * (1 + .30 * fbm(x / 1700, y / 1700, 3, seed=seed + 1))
    # gullies: cut back from the foot to the rim; wide amphitheatres, then chutes, then fine runnels
    amph = fbm(a / 900, d / 5000 + .3 * big, 3, seed=seed + 2); ch = fbm(a / 260 + .25 * big, d / 1500, 3, seed=seed + 3, ridged=True); fine = fbm(a / 85, d / 620, 3, seed=seed + 4, ridged=True)
    e = (w * (1 + .30 * big) - d + 330 * amph) / 1.0; mid = smooth(0, 300, e) * smooth(1080, 480, e)
    e = e - mid * (175 * (ch - .30) + 30 * (fine - .4)) + 26 * fbm(x / 60, y / 60, 3, seed=seed + 5)
    k = np.clip(e / 960, -1, 1.6); tal = .46 * smooth(-.05, .62, k) ** 1.25                       # apron, concave
    n = 6; c = np.clip((k - .46) / .40, 0, 1) * n; f = c - np.floor(c); step = (np.floor(c) + smooth(.12, .62, f + .10 * fbm(a / 120, c * .5, 2, seed=seed + 6))) / n       # lava flows, one above the other
    z = H * (tal + .54 * np.clip(.35 * step + .65 * c / n, 0, 1)) + smooth(.8, 1.5, k) * (34 * fbm(x / 420, y / 420, 4, seed=seed + 7) + 45 * smooth(1.0, 1.6, k))
    z = z - 200 * smooth(0, -1, k); cliff = smooth(.40, .50, k) * smooth(1.0, .84, k)
    gul = smooth(.60, .90, ch + .22 * fbm(x / 75, y / 75, 4, seed=seed + 12)) * smooth(.12, .4, k) * smooth(.95, .75, k)
    flat = smooth(.80, .92, k); led = smooth(.60, .95, f) * cliff
    snow = np.clip(gul * smooth(.16, .42, k + .22 * fbm(x / 300, y / 300, 3, seed=seed + 8)) * 1.15 + flat * smooth(-.05, .30, fbm(x / 340, y / 340, 4, seed=seed + 9) + .5 * (z / 700 - .75)) + .55 * led * smooth(350, 700, z), 0, 1)
    return z, snow, cliff, np.clip(1 - k / .5, 0, 1)


def grid(na=1100, nr=220, az=(-66, 32), r=(2100, 15500)):
    a = np.radians(np.linspace(*az, na)); q = r[0] * (r[1] / r[0]) ** np.linspace(0, 1, nr); A, Q = np.meshgrid(a, q, indexing="ij"); return Q * np.sin(A), Q * np.cos(A), na, nr


def mesh():
    x, y, na, nr = grid(); z = np.full(x.shape, -60.0); sn, cl, ta = np.zeros((3,) + x.shape)
    for m in MASSIFS:
        q = massif(x, y, m["p"], m["w"], m["seed"]); k = q[0] > z; z = np.where(k, q[0], z); sn, cl, ta = [np.where(k, a, b) for a, b in zip(q[1:], (sn, cl, ta))]
    i, j = np.meshgrid(np.arange(na - 1), np.arange(nr - 1), indexing="ij"); q = (i * nr + j).ravel(); F = np.c_[q, q + nr, q + nr + 1, q + 1][:, ::-1]; F = F[z.ravel()[F].max(1) > -20]
    return np.c_[x.ravel(), y.ravel(), z.ravel()], F, dict(snow=sn.ravel(), cliff=cl.ravel(), talus=ta.ravel())


def rock_material():
    m = bpy.data.materials.new("P992_Ice_Mountain"); m.use_nodes = True; t = m.node_tree; N = air.Nodes(t); b = t.nodes["Principled BSDF"]
    A = lambda k: N.new("Attribute", 2, props=dict(attribute_name=k)); mix = lambda f, a, c: N.new("MixRGB", 0, i0=f, i1=a, i2=c); obj = N.new("TexCoord", 3); z = N.new("SeparateXYZ", 2, i0=obj)
    def noise(sc, sq=1.0, d=6.0, r=.62):
        return N.new("TexNoise", 0, Vector=N.new("VectorMath", 0, props=dict(operation="MULTIPLY"), i0=obj, i1=(1, 1, sq)), Scale=sc, Detail=d, Roughness=r)
    n1, n2, bed = noise(.006), noise(.03, .35, 7.0, .68), noise(.0016, 26.0, 5.0, .7)
    c = mix(N.step(.36, .64, bed), (.030, .027, .026, 1), (.088, .072, .060, 1)); c = mix(N.step(.40, .66, n2), c, (.055, .050, .047, 1))
    c = mix(N.m("MULTIPLY", A("talus"), N.step(.40, .60, n1)), c, (.085, .092, .045, 1)); c = mix(N.m("MULTIPLY", N.m("SUBTRACT", 1.0, A("cliff")), .35), c, (.075, .066, .058, 1))
    s = N.step(.50, .66, N.m("ADD", N.m("MULTIPLY", A("snow"), .62), N.m("MULTIPLY", n2, .52))); nz = N.new("SeparateXYZ", 2, i0=N.new("NewGeometry", 1)); s = N.m("MULTIPLY", s, N.step(.30, .62, nz))
    t.links.new(mix(s, c, (.47, .52, .59, 1)), b.inputs["Base Color"]); b.inputs["Roughness"].default_value = .9; b.inputs["Specular IOR Level"].default_value = .2
    t.links.new(N.new("Bump", 0, Height=N.m("ADD", N.m("MULTIPLY", n2, 1.0), N.m("MULTIPLY", bed, .5)), Distance=26.0, Strength=.9), b.inputs["Normal"]); return m


def glacier(seed=31, na=600, nb=250):
    """Ice tongue: ice fall high up, arched dirt bands below it, a dark medial moraine, crevasses across the steep parts and splayed at the edges, ragged snout."""
    x, y, w = L_.glacier_axis(na); t = np.linspace(0, 1, na) ** 1.25; ax, ay, aw = L_.glacier_axis(400); s = np.linspace(0, 1, 400); x, y, w = [np.interp(t, s, q) for q in (ax, ay, aw)]
    tx, ty = np.gradient(x), np.gradient(y); n = np.hypot(tx, ty); q = np.linspace(-1, 1, nb); Tt, Q = np.meshgrid(t, q, indexing="ij"); W = w[:, None]; ln = L_.glacier_len()
    lob = 1 - .20 * np.abs(Q) ** 2.2 + .06 * fbm(Q * 4, 0 * Q, 4, seed=seed); pull = (1 - Tt) ** 6 * (1 - lob) * 1900
    X = x[:, None] + (ty / n)[:, None] * Q * W + (tx / n)[:, None] * pull; Y = y[:, None] - (tx / n)[:, None] * Q * W + (ty / n)[:, None] * pull; al = Tt * ln
    fall = np.exp(-((Tt - .52) / .13) ** 2) + .7 * np.exp(-((Tt - .16) / .06) ** 2)                      # two ice falls
    z = L_.ice_height(Tt) - 200 * np.abs(Q) ** 3 + 26 * fbm(X / 420, Y / 420, 4, seed=seed + 1) + 60 * fall * fbm(X / 260, Y / 260, 3, seed=seed + 9)
    zone = np.clip(.25 + .9 * fbm(X / 520, Y / 520, 3, seed=seed + 3) + .95 * fall, 0, 1)
    def cracks(phase, width):
        return smooth(width, .0, np.abs(phase % 1 - .5) * 2)
    warp = 80 * fbm(X / 210, Y / 210, 3, seed=seed + 2); c1 = cracks((al + 260 * Q ** 2 + warp) / 58, .40); c2 = cracks((al * .55 + np.abs(Q) * W * .85 + 1.3 * warp) / 74, .32) * smooth(.45, .85, np.abs(Q)); c3 = cracks((Q * W + .35 * al + warp) / 66, .36) * fall
    c = np.maximum(np.maximum(c1 * zone, c2), c3) * (.45 + .9 * np.clip(.5 + fbm(X / 90, Y / 90, 3, seed=seed + 4), 0, 1)); c = c * smooth(.0, .03, Tt); z = z - 24 * c + 13 * zone * fbm(X / 48, Y / 48, 4, seed=seed + 5, ridged=True); z = np.where(Tt < .003, -40, z)
    og = .5 + .5 * np.sin((al + 620 * Q ** 2 + .5 * warp) / 150 * 2 * np.pi); og = smooth(.35, .95, og) * smooth(.45, .34, Tt) * .55                                                 # ogives
    med = smooth(.050, .012, np.abs(Q - .22 - .10 * np.sin(4.2 * Tt) + .01 * fbm(al / 130, 0 * al, 3, seed=seed + 6))) * smooth(.62, .5, Tt) + .8 * smooth(.028, .006, np.abs(Q + .42 - .06 * np.sin(5 * Tt + 1))) * smooth(.45, .35, Tt)
    dirt = np.clip(np.maximum.reduce([smooth(.10, 0, Tt) * .9, og, med, .85 * smooth(.80, .98, np.abs(Q))]) * (.7 + .6 * fbm(X / 110, Y / 110, 4, seed=seed + 7)), 0, 1)
    blue = np.clip(c * 1.1 + .5 * fall * smooth(.0, .5, fbm(X / 130, Y / 130, 3, seed=seed + 8)) + .30 * smooth(.30, .05, Tt), 0, 1)
    i = np.arange((na - 1) * nb).reshape(na - 1, nb)[:, :-1].ravel()
    return np.c_[X.ravel(), Y.ravel(), z.ravel()], np.c_[i, i + nb, i + nb + 1, i + 1][:, ::-1], dict(blue=blue.ravel(), dirt=dirt.ravel(), high=smooth(.55, .9, Tt).ravel())


def ice_material():
    m = bpy.data.materials.new("P992_Ice_GlacierIce"); m.use_nodes = True; t = m.node_tree; N = air.Nodes(t); b = t.nodes["Principled BSDF"]
    A = lambda k: N.new("Attribute", 2, props=dict(attribute_name=k)); mix = lambda f, a, c: N.new("MixRGB", 0, i0=f, i1=a, i2=c); geo = N.new("NewGeometry", 0)
    n = N.new("TexNoise", 0, Vector=geo, Scale=.02, Detail=8.0, Roughness=.66); f = N.new("TexNoise", 0, Vector=geo, Scale=.09, Detail=5.0, Roughness=.65)
    c = mix(N.step(.35, .7, n), (.40, .53, .62, 1), (.70, .77, .82, 1)); c = mix(A("high"), c, (.82, .85, .88, 1)); c = mix(A("blue"), c, (.055, .25, .43, 1))
    c = mix(N.m("MULTIPLY", A("dirt"), N.step(.22, .60, f), clamp=True), c, (.050, .046, .043, 1)); t.links.new(c, b.inputs["Base Color"]); b.inputs["Roughness"].default_value = .5
    t.links.new(N.new("Bump", 0, Height=N.m("ADD", n, N.m("MULTIPLY", f, .5)), Distance=16.0, Strength=.9), b.inputs["Normal"]); return m




def build(col):
    out = []
    for name, (v, F, at), mat in (("P992_Ice_Mountains", mesh(), rock_material()), ("P992_Ice_Glacier", glacier(), ice_material())):
        out.append(T.MeshData(v, [F], at).build(col, name, mat))
    return out
