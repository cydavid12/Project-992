"""Blender side of the themed link tunnels: baked materials, area lights, fans, continuation past the join. See TUNNEL_API.md.

Cost: every lining is two small images made at build time (or a CC0 scan) instead of a tree of noise nodes, the road inside
the bore gets the same treatment, and lamps are area lights whose visible lens is not sampled.
"""
import math
import os
import bpy
import numpy as np
from mathutils import Matrix
import road
import road_build as rb
import road_mesh as rm
import tunnel as tn
import tunnel_mouth
import tunnel_theme as tt

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "cache")
PX = 1024


# ------------------------------------------------------------------ tileable patterns (rows go up the wall, columns along the road)
def fn(seed, h=PX, w=2 * PX, lo=2.0, slope=1.6, ax=1.0, ay=1.0):
    """Periodic noise, mean 0, deviation 1. lo = lowest cycles per tile, ax or ay above 1 smooths it along the road or up the wall."""
    g = np.random.default_rng(seed).standard_normal((h, w))
    fy, fx = np.fft.fftfreq(h)[:, None] * h * ay, np.fft.rfftfreq(w)[None] * w * ax * h / w
    r = np.hypot(fx, fy)
    a = np.where(r < lo * .5, 0, 1 / np.maximum(r, lo) ** slope)
    q = np.fft.irfft2(np.fft.rfft2(g) * a, s=(h, w))
    return ((q - q.mean()) / q.std()).astype(np.float32)


def grid(nx, ny, h=PX, w=2 * PX, bond=0.0):
    """Cell indices and distance to the joint in cells, for nx by ny units."""
    y = (np.arange(h) + .5)[:, None] / h * ny
    j = np.floor(y)
    x = (np.arange(w) + .5)[None] / w * nx + bond * (j % 2)
    i = np.floor(x)
    fx, fy = x - i, y - j
    return (i % nx).astype(int) * np.ones_like(j, int), j.astype(int) * np.ones_like(i, int), np.minimum(fx, 1 - fx), np.minimum(fy, 1 - fy) * np.ones_like(x), fx, fy


def st(a, b, x):
    return road.smooth((x - a) / (b - a))


def rgb(c, v):
    return np.asarray(c, np.float32)[None, None] * np.asarray(v, np.float32)[..., None]


def lerp(a, b, f):
    f = np.asarray(f, np.float32)
    return a * (1 - (f[..., None] if np.ndim(a) == 3 else f)) + b * (f[..., None] if np.ndim(a) == 3 else f)


def p_cast(seed, col, px, py, tie=True, joint=.012, stain=.5):
    """Cast concrete in px by py metre panels on a 10 x 5 m tile. Returns albedo, roughness, height."""
    i, j, ex, ey, fx, fy = grid(round(10 / px), round(5 / py))
    a, b, c = fn(seed), fn(seed + 1, lo=12, slope=1.2), fn(seed + 2, lo=90, slope=.6)
    tone = np.random.default_rng(seed).uniform(.90, 1.08, (64, 64))[j, i]
    v = tone * np.clip(1 + .11 * a + .07 * b + .05 * c, .4, 1.6)
    e = np.minimum(ex * px, ey * py)
    line = 1 - st(joint * .4, joint, e)
    run = st(.3, 1.8, fn(seed + 3, lo=3, slope=1.3, ax=.35, ay=5.0))   # stains stretched downwards
    v = v * (1 - stain * .45 * run) * (1 - .55 * line)
    pore = st(2.1, 2.7, fn(seed + 4, lo=70, slope=.2))
    h = .5 + .05 * b + .05 * c - .35 * line - .3 * pore
    if tie:
        d = np.hypot((np.abs(fx - .5) - .25) * px, (np.abs(fy - .5) - .25) * py)
        hole = 1 - st(.018, .026, d)
        v, h = v * (1 - .55 * hole), h - .35 * hole
    v = v * (1 - .35 * pore)
    return rgb(col, v), np.clip(.80 + .06 * b - .10 * run, 0, 1), h


def p_tile(seed, col, nx, ny, g=.0035, vary=.07, gloss=.18, grout=(.16, .15, .14), odd=None, lost=.004, bond=0.0):
    i, j, ex, ey, fx, fy = grid(nx, ny, bond=bond)
    r = np.random.default_rng(seed)
    e = np.minimum(ex * 10 / nx, ey * 5 / ny)
    joint = 1 - st(g * .6, g * 1.5, e)
    R = r.uniform(size=(5, ny, nx))[:, j, i]
    v = 1 + vary * (R[0] * 2 - 1) + .03 * fn(seed)
    A = rgb(col, v)
    if odd is not None:
        A = lerp(A, rgb(odd, v), (R[1] < .035) * 1.0)
    gone = (R[2] < lost) * 1.0                               # tiles that fell off long ago
    A = lerp(A, rgb((.22, .20, .18), 1 + .2 * fn(seed + 1, lo=20)), gone)
    A = lerp(A, rgb(grout, 1 + .15 * fn(seed + 2, lo=8)), joint)
    lean = (R[3] - .5) * (fx - .5) + (R[4] - .5) * (fy - .5)
    h = .55 + .10 * lean - .35 * joint - .30 * gone
    return A, np.clip(gloss + .05 * fn(seed + 3) + .6 * joint + .6 * gone, 0, 1), h


def p_brick(seed, cols, nx=44, ny=66, mortar=(.17, .155, .135)):
    """English bond: stretcher and header courses alternate."""
    h, w = PX, 2 * PX
    y = (np.arange(h) + .5)[:, None] / h * ny
    j = np.floor(y).astype(int)
    n = np.where(j % 2, nx * 2, nx)
    x = (np.arange(w) + .5)[None] / w * n + np.where(j % 2, .5, 0)
    i = np.floor(x)
    fx, fy = x - i, (y - j) * np.ones((1, w))
    i = (i % n).astype(int)
    e = np.minimum(np.minimum(fx, 1 - fx) * 10 / n, np.minimum(fy, 1 - fy) * 5 / ny) + .0012 * fn(seed + 5, lo=60, slope=.7)
    joint = 1 - st(.0035, .0075, e)
    r = np.random.default_rng(seed)
    k = r.choice(len(cols), (ny, nx * 2), p=np.array([.40, .28, .20, .12][:len(cols)]) / sum([.40, .28, .20, .12][:len(cols)]))[j * np.ones_like(i), i]
    v = r.uniform(.72, 1.22, (ny, nx * 2))[j * np.ones_like(i), i]
    A = np.asarray(cols, np.float32)[k] * (v * np.clip(1 + .10 * fn(seed + 1, lo=30, slope=.9), .5, 1.5))[..., None].astype(np.float32)
    A = lerp(A, rgb(mortar, 1 + .15 * fn(seed + 2, lo=16)), joint)
    salt = st(1.2, 2.3, fn(seed + 3, lo=3, slope=1.5))
    A = lerp(A, rgb((.42, .40, .37), 1 + 0 * v), .45 * salt)
    H = .55 + .07 * (v - 1) + .05 * fn(seed + 4, lo=50, slope=.7) - .40 * joint
    return A, np.clip(.82 + .06 * fn(seed + 1, lo=30, slope=.9), 0, 1), H


def p_metal(seed, col, nx, ny, rough=.30):
    i, j, ex, ey, fx, fy = grid(nx, ny)
    r = np.random.default_rng(seed)
    e = np.minimum(ex * 10 / nx, ey * 5 / ny)
    joint = 1 - st(.004, .009, e)
    brush = fn(seed, lo=14, slope=1.0, ax=25.0, ay=1.0)       # long lines along the road
    v = r.uniform(.90, 1.06, (ny, nx))[j, i] * (1 + .035 * brush)
    smear = fn(seed + 1, lo=3, slope=1.5)
    R = rough + .03 * brush + .015 * smear + r.uniform(-.03, .03, (ny, nx))[j, i]
    lean = (r.uniform(-.5, .5, (ny, nx))[j, i] * (fx - .5) + r.uniform(-.5, .5, (ny, nx))[j, i] * (fy - .5))
    return rgb(col, v * (1 - .9 * joint)), np.clip(R + .4 * joint, .05, 1), .5 + .12 * lean - .4 * joint


def p_scan(name, tint, sat=1.0, gamma=1.0):
    """CC0 Poly Haven scan as albedo, roughness, height (height scan if there is one, else brightness)."""
    def px(path, raw=False):
        if not os.path.exists(path):
            raise FileNotFoundError(path + ": run Tools/fetch_polyhaven.py and World/terrain_fetch_assets.py")
        im = bpy.data.images.load(path)
        im.colorspace_settings.name = "Non-Color"
        im.scale(PX, PX)
        a = np.empty(PX * PX * 4, np.float32)
        im.pixels.foreach_get(a)
        bpy.data.images.remove(im)
        return a.reshape(PX, PX, 4)[..., :3]
    d = os.path.join(ROOT, "polyhaven", "textures", name)
    A = to_lin(px(d + "_d.jpg"))
    g = A.mean(-1, keepdims=True)
    A = np.clip(g + (A - g) * sat, 0, 1)
    A = (A / A.mean()) ** gamma * np.asarray(tint, np.float32)
    hp = os.path.join(ROOT, "terrain", name + "_h_1k.png")
    H = px(hp)[..., 0] if os.path.exists(hp) else np.clip(.5 + .16 * (np.log(g[..., 0] + .01) - np.log(g + .01).mean()), 0, 1)
    return A, px(d + "_r.jpg")[..., 0], (H - H.mean()) / max(np.ptp(H), 1e-3) + .5


def p_road(seed):
    a, b, c = fn(seed, w=PX, lo=3), fn(seed + 1, w=PX, lo=120, slope=.25), fn(seed + 2, w=PX, lo=30, slope=.6, ax=20.0)
    stone = st(.4, 1.6, b)
    v = .47 + .11 * a + .13 * c + .95 * stone * np.clip(.6 + .4 * fn(seed + 3, w=PX, lo=200, slope=0), .1, 2)
    return rgb((1, .985, .955), np.clip(v, .2, 4) * .32), np.clip(.80 + .04 * a - .05 * c, 0, 1), .5 + .10 * b


def to_lin(v):
    return np.where(v <= .04045, v / 12.92, ((np.maximum(v, 0) + .055) / 1.055) ** 2.4).astype(np.float32)


def to_srgb(v):
    v = np.clip(v, 0, 1)
    return np.where(v <= .0031308, v * 12.92, 1.055 * v ** (1 / 2.4) - .055).astype(np.float32)


# name: (maker, tile size along, up; metres)
SETS = dict(
    shared=(lambda: p_cast(11, (.30, .295, .275), 1.25, 1.25, stain=.8), 10, 5),
    grey=(lambda: p_cast(21, (.27, .265, .25), 2.5, 5.0, False, .010, 1.0), 10, 5),
    tile_tokyo=(lambda: p_tile(31, (.56, .59, .55), 40, 20, vary=.05, odd=(.40, .50, .49)), 10, 5),
    tile_ny=(lambda: p_tile(41, (.60, .54, .41), 66, 33, vary=.10, gloss=.22, odd=(.47, .38, .24), lost=.008, bond=.5), 10, 5),
    brick=(lambda: p_brick(51, [(.20, .066, .040), (.145, .048, .034), (.27, .105, .058), (.075, .040, .034)]), 10, 5),
    granite=(lambda: p_scan("rock_face_03", (.165, .170, .180), .35, 1.1), 4.2, 4.2),
    basalt=(lambda: p_scan("dark_rock", (.085, .080, .078), .5, 1.1), 3.0, 3.0),
    pale=(lambda: p_cast(61, (.52, .515, .49), 2.5, 1.0, False, .010, .35), 10, 5),
    limestone=(lambda: p_scan("white_sandstone_bricks", (.50, .445, .355), .55, 1.05), 3.4, 3.4),
    dressed=(lambda: p_cast(71, (.52, .47, .385), 1.0, .5, False, .010, .7), 10, 5),
    cave=(lambda: p_scan("mossy_rock", (.125, .122, .085), 1.15, 1.2), 3.6, 3.6),
    white=(lambda: p_tile(81, (.72, .75, .75), 8, 4, g=.006, vary=.025, gloss=.16, grout=(.10, .10, .10), lost=0), 10, 5),
    brushed=(lambda: p_metal(91, (.76, .74, .70), 4, 4, .24), 10, 5),
    riveted=(lambda: p_metal(95, (.33, .34, .34), 4, 8, .46), 10, 5),
    bark=(lambda: p_scan("rock_face_04", (.115, .078, .046), .6, 1.3), .5, .9),
    road=(lambda: p_road(101), 4, 4),
    sandcast=(lambda: p_cast(75, (.50, .40, .285), 2.5, 2.5, False, .012, .35), 10, 5),
    turf=(lambda: p_scan("aerial_grass_rock", (.075, .088, .040), .9, 1.1), 7, 7),
    moss=(lambda: p_scan("mossy_rock", (.085, .098, .040), 1.2, 1.1), 3.6, 3.6),
    stonewall=(lambda: p_scan("mossy_stone_wall", (.20, .185, .155), .7, 1.1), 2.6, 2.6),
    sand=(lambda: p_scan("sand_01", (.52, .36, .21), .9, 1.0), 3, 3),
    snow=(lambda: p_scan("snow_02", (.80, .83, .87), .5, .6), 3, 3),
    paving=(lambda: p_tile(111, (.24, .235, .225), 20, 10, g=.008, vary=.10, gloss=.7, lost=0), 10, 5))
# material: set, options
SURF = dict(
    TL_Shared=("shared", dict(damp=.52)), TL_Rib=("grey", dict(damp=.50, tint=1.15)), TL_VaultGrey=("grey", dict(damp=.55)),
    TL_VaultDark=("grey", dict(damp=.35, tint=.42)), TL_VaultSoot=("grey", dict(damp=.60, tint=.62, warm=.1)), TL_PaleVault=("pale", dict(damp=.22, tint=1.05, cloud=.16, runs=.16, soot=.16)),
    TL_TileTokyo=("tile_tokyo", dict(damp=.45, bump=.0022, runs=.40, spec=.5)), TL_TileNY=("tile_ny", dict(damp=.52, bump=.0022, runs=.62, warm=.15, spec=.5)),
    TL_Brick=("brick", dict(damp=.60, bump=.010, runs=.45)), TL_BrickRib=("brick", dict(damp=.40, bump=.010, runs=.3, tint=.85)),
    TL_BrickVault=("brick", dict(damp=.55, bump=.010, runs=.4, tint=.62)),
    TL_Granite=("granite", dict(damp=.55, bump=.045, wetrough=.32, runs=.35)), TL_Basalt=("basalt", dict(damp=.50, bump=.035, wetrough=.34, runs=.30)),
    TL_PalePanel=("pale", dict(damp=.24, runs=.14, tint=1.12, cloud=.15, soot=.10, splash=.40)), TL_Limestone=("limestone", dict(damp=.56, bump=.045, runs=.45)),
    TL_Dressed=("dressed", dict(damp=.45, bump=.006, runs=.35)), TL_CaveRock=("cave", dict(damp=.72, bump=.05, wetrough=.24, runs=.2)),
    TL_WhitePanel=("white", dict(damp=.24, bump=.003, runs=.16, spec=.5, cloud=.14, soot=.12)), TL_Brushed=("brushed", dict(damp=-.5, bump=.003, metal=.80, runs=.04, soot=.0, splash=.16, cloud=.06)),
    TL_Riveted=("riveted", dict(damp=.55, bump=.004, metal=.75, runs=.35, rust=1.0)), TL_Sand=("sandcast", dict(damp=.05, runs=.15, cloud=.18)),
    TL_Root=("bark", dict(damp=.80, bump=.012, runs=0.0, splash=0.0, soot=0.0, wetrough=.2)), TL_Ground=("grey", dict(damp=.42, tint=.85, turn=True, cloud=.22, runs=0.0, splash=0.0, soot=0.0)))
# out of doors: these also follow W992_wet and W992_snow
_out = dict(open=True, soot=0.0)
SURF.update(
    TO_Granite=("granite", dict(_out, damp=.42, bump=.06, wetrough=.34, runs=.45, tint=1.25, splash=.2)), TO_Basalt=("basalt", dict(_out, damp=.45, bump=.05, wetrough=.34, runs=.35, tint=1.15, splash=.2)),
    TO_Limestone=("limestone", dict(_out, damp=.30, bump=.05, runs=.40, tint=1.15, splash=.25)), TO_Cave=("cave", dict(_out, damp=.60, bump=.05, wetrough=.28, runs=.2, splash=0.0, tint=1.2)),
    TO_StoneWall=("stonewall", dict(_out, damp=.45, bump=.04, runs=.35, splash=.35)), TO_RockWall=("stonewall", dict(_out, damp=.40, bump=.04, runs=.30, splash=.3, tint=.95)),
    TO_Dressed=("dressed", dict(_out, damp=.35, bump=.006, runs=.35, splash=.3)), TO_Cast=("grey", dict(_out, damp=.52, runs=.60, splash=.45, tint=1.1)),
    TO_CastPale=("pale", dict(_out, damp=.42, runs=.50, splash=.40, tint=.92, cloud=.28)), TO_SandCast=("sandcast", dict(_out, damp=.05, runs=.20, splash=.25, cloud=.2)),
    TO_Brick=("brick", dict(_out, damp=.45, bump=.010, runs=.45, splash=.4, tint=1.15)), TO_TileWall=("grey", dict(_out, damp=.45, runs=.50, splash=.3, tint=1.35)),
    TO_Turf=("turf", dict(_out, damp=.30, bump=.05, runs=0.0, splash=0.0)), TO_DryTurf=("turf", dict(_out, damp=.10, bump=.05, runs=0.0, splash=0.0, tint=1.5, warm=.28)),
    TO_Moss=("moss", dict(_out, damp=.35, bump=.05, runs=0.0, splash=0.0)), TO_Sand=("sand", dict(open=True, soot=0.0, damp=-.5, bump=.012, runs=0.0, splash=0.0, cloud=.12)),
    TO_Snow=("snow", dict(soot=0.0, damp=-.5, bump=.02, runs=.10, splash=0.0, cloud=.08)), TO_Paving=("paving", dict(_out, damp=.45, runs=0.0, splash=0.0)))
#              colour, roughness, metal, dirt
SOLID = dict(
    TL_Steel=((.42, .43, .44), .42, .9, .5), TL_Rubber=((.022, .022, .023), .60, 0, .3), TL_PipeRed=((.30, .030, .022), .42, 0, .5), TL_Housing=((.36, .37, .37), .45, .3, .5),
    TL_Pit=((.012, .012, .012), .9, 0, 0), TL_Iron=((.030, .030, .032), .50, .5, .4), TL_Rusty=((.16, .065, .030), .80, .2, .8), TL_Brass=((.60, .47, .28), .27, 1.0, .15),
    TL_PVC=((.62, .64, .63), .35, 0, .3), TL_PipeClad=((.50, .51, .52), .30, .95, .35), TL_Red=((.42, .025, .018), .34, 0, .3), TL_Orange=((.70, .16, .015), .42, 0, .3),
    TL_Yellow=((.70, .42, .03), .42, 0, .3), TL_Black=((.02, .02, .021), .42, 0, .2), TL_BandTeal=((.05, .24, .25), .22, 0, .3), TL_BandAqua=((.03, .36, .42), .20, 0, .2),
    TL_TileGreen=((.035, .13, .085), .20, 0, .35), SignBlue=((.012, .060, .26), .40, 0, .25), SignGreen=((.010, .135, .065), .40, 0, .25), SignYellow=((.76, .47, .025), .42, 0, .25),
    SignBlack=((.018, .018, .020), .30, .2, .3), SignWood=((.035, .018, .010), .55, 0, .5), SignWhite=((.82, .82, .80), .38, 0, .15), SignCream=((.74, .66, .48), .40, 0, .25),
    SignInk=((.018, .018, .018), .42, 0, .1), SignGold=((.80, .55, .20), .28, .9, .2), TO_WinDark=((.012, .015, .018), .06, 0, .4), TO_WinLit=((.30, .22, .13), .12, 0, .5))
GLOW = dict(TO_WinLit=((1.0, .66, .34), 1.1), TL_GlowGreen=((.10, .85, .35), 4.0), TL_FanGlow=((1.0, .42, .12), .55), SignWhite=((.95, .97, 1.0), .16), SignCream=((1.0, .85, .60), .14),
            SignYellow=((1.0, .62, .04), .05), SignGold=((1.0, .65, .22), .07))
RENAME = dict(Steel="TL_Steel", Rubber="TL_Rubber", PipeRed="TL_PipeRed", LampHousing="TL_Housing", Pit="TL_Pit")


def image(name, arr, data=False):
    im = bpy.data.images.new("P992T_" + name, arr.shape[1], arr.shape[0], alpha=False)
    im.colorspace_settings.name = "Non-Color" if data else "sRGB"
    q = np.ones((*arr.shape[:2], 4), np.float32)
    q[..., :3] = np.clip(arr, 0, 1) if data else to_srgb(arr)
    im.pixels.foreach_set(q.ravel())
    im.pack()
    return im


def tex_set(name):
    a, b = bpy.data.images.get(f"P992T_{name}_a"), bpy.data.images.get(f"P992T_{name}_d")
    if not a:
        A, R, H = SETS[name][0]()
        a, b = image(name + "_a", A), image(name + "_d", np.stack([R, H, H], -1), True)
    return a, b, SETS[name][1], SETS[name][2]


def macro():
    """R clouds, G vertical runs, B damp patches: 40 x 10 m."""
    im = bpy.data.images.get("P992T_macro")
    if im:
        return im
    k = dict(h=512, w=2048)
    u = lambda v: np.clip(.5 + .2 * v, 0, 1)
    run = fn(3, lo=2, slope=1.15, ax=.5, ay=7.0, **k) + .5 * fn(4, lo=2, slope=1.6, **k)
    return image("macro", np.stack([u(fn(1, lo=2, slope=1.5, **k)), u(run), u(fn(2, lo=1.5, slope=1.4, ax=1.0, ay=1.6, **k))], -1), True)


def _tex(n, im, u, v):
    c = n.node("ShaderNodeCombineXYZ")
    n.put(c.inputs[0], u), n.put(c.inputs[1], v)
    t = n.node("ShaderNodeTexImage", image=im, interpolation="Linear")
    n.put(t.inputs[0], c.outputs[0])
    return t.outputs[0]


def _uv(n):
    return n.attr("tu"), n.attr("tv")


def surface(name):
    key, o = SURF[name]
    a, b, pu, pv = tex_set(key)
    m, n = rb._new("W992_" + name)
    u, v = _uv(n)
    if o.get("turn"):                                       # ground: stains run along the road
        u, v = n.mul(v, 2.0), n.mul(u, .5)
    x, y = n.mul(u, 1 / pu), n.mul(v, 1 / pv)
    col, dat = _tex(n, a, x, y), n.split(_tex(n, b, x, y))
    mac = n.split(_tex(n, macro(), n.mul(u, 1 / 40), n.mul(v, 1 / 10)))
    hgt = n.attr("hgt")
    t = o.get("tint", 1.0)
    w = o.get("warm", 0.0)
    if t != 1 or w:
        col = n.mix(col, (t * (1 + w), t, t * (1 - w)), 1.0, "MULTIPLY")
    k = o.get("cloud", .38)
    col = n.gain(col, n.lerp(1 - k, 1 + k, mac[0]))
    grime = n.add(n.mul(n.step(1.3, .05, n.add(hgt, n.mul(mac[0], .7), -.35)), o.get("splash", .50)),
                  n.mul(n.step(2.0, 5.6, hgt), o.get("soot", .34)), n.mul(n.step(.50, .80, mac[1]), o.get("runs", .35)))
    grime = n.m("MULTIPLY", grime, 1.0, clamp=True)
    col = n.mix(col, n.mix(col, (.17, .15, .13), 1.0, "MULTIPLY"), grime)
    rough = n.lerp(dat[0], .80, n.mul(grime, .7)) if not o.get("metal") else n.add(dat[0], n.mul(grime, .25))
    metal = o.get("metal", 0.0)
    if o.get("open"):                                       # rain darkens it, snow lies where it is flat enough
        W, S = n.value("W992_wet", 0.0), n.value("W992_snow", 0.0)
        wet = n.mul(W, n.lerp(.45, 1.0, mac[2]))
        col, rough = n.gain(col, n.lerp(1.0, .52, wet)), n.lerp(rough, .30, n.mul(wet, .8))
    if o.get("rust"):
        rust = n.step(.60, .74, n.add(n.mul(mac[2], .7), n.mul(mac[1], .3)))
        col = n.mix(col, (.115, .045, .022), n.mul(rust, .85))
        rough, metal = n.lerp(rough, .80, rust), n.lerp(metal, .05, rust)
    thr = 1.0 - .62 * o.get("damp", .5)                      # more damp = lower threshold
    damp = n.step(thr, thr + .13, n.add(n.mul(mac[2], .82), n.mul(mac[1], .25), n.mul(n.inv(dat[1]), .10)))
    col = n.gain(col, n.lerp(1.0, .48, damp))
    rough = n.lerp(rough, o.get("wetrough", .30), damp)
    if name == "TL_Ground":
        col, rough = _carried(n, col, rough, mac, 0.0)
    if o.get("open"):
        sep = n.node("ShaderNodeSeparateXYZ")
        n.nt.links.new(n.node("ShaderNodeNewGeometry").outputs["Normal"], sep.inputs[0])
        lie = n.mul(n.step(.30, .62, n.add(n.m("ABSOLUTE", sep.outputs[2]), n.mul(mac[0], .35), n.mul(dat[1], .25), -.30)), n.m("MULTIPLY", S, 1.6, clamp=True))
        col, rough = n.mix(col, (.80, .83, .87), lie), n.lerp(rough, .62, lie)
    n.out(Base_Color=col, Roughness=rough, Metallic=metal, Normal=n.bump(dat[1], o.get("bump", .005)), Specular_IOR_Level=o.get("spec", .45))
    return m


def _carried(n, col, rough, mac, wear):
    """Water and snow brought in by tyres: a ragged wet zone behind the mouth, then two tracks that dry out over some 70 m."""
    W, S, x = n.value("W992_wet", 0.0), n.value("W992_snow", 0.0), n.attr("inm")
    rag = n.m("SUBTRACT", mac[2], .5)
    zone = n.step(11.0, 1.0, n.add(x, n.mul(rag, 14.0)))
    track = n.mul(wear, n.step(74.0, 4.0, n.add(x, n.mul(rag, 46.0)))) if wear else n.mul(zone, .5)
    any_ = n.m("MAXIMUM", W, n.mul(S, .85))
    wet = n.mul(any_, n.m("MAXIMUM", n.mul(zone, .9), track))
    col, rough = n.gain(col, n.lerp(1.0, .46, wet)), n.lerp(rough, .13, wet)
    lane = n.step(.55, .05, wear) if wear else .8            # between the tracks: snow thrown in, then grey slush, then nothing
    slush = n.mul(S, lane, n.step(20.0, 3.0, n.add(x, n.mul(rag, 34.0))))
    white = n.step(9.0, 0.0, n.add(x, n.mul(rag, 16.0)))
    return n.mix(col, n.mix((.30, .305, .32), (.78, .81, .85), white), slush), n.lerp(rough, n.lerp(.35, .62, white), slush)


def solid(name):
    c, r, me, dirt = SOLID[name]
    m, n = rb._new("W992_" + name)
    mac = n.split(_tex(n, macro(), n.mul(n.attr("tu"), .11), n.mul(n.attr("tv"), .37)))
    f = n.mul(n.step(.45, .85, mac[0]), dirt)
    kw = dict(Base_Color=n.mix(c, tuple(.35 * x + .02 for x in c), f), Roughness=n.lerp(r, min(r + .3, .95), f), Metallic=me)
    if name in GLOW:                                        # retroreflection stand-in for lettering
        kw.update(Emission_Color=GLOW[name][0], Emission_Strength=GLOW[name][1])
    n.out(**kw)
    m.cycles.emission_sampling = "NONE"
    return m


def lens(name, col, power, camera_only=True):
    """Glowing lens that only the camera sees; the area light beside it does the lighting and the reflections."""
    m, n = rb._new("W992_" + name)
    lp = n.node("ShaderNodeLightPath")
    e = n.node("ShaderNodeEmission")
    e.inputs[0].default_value = (*col, 1)
    n.put(e.inputs[1], n.mul(lp.outputs["Is Camera Ray"], power) if camera_only else power)
    o = n.node("ShaderNodeOutputMaterial")
    n.nt.links.new(e.outputs[0], o.inputs[0])
    m.cycles.emission_sampling = "NONE"
    return m


def road_light(name, paint=None):
    """Asphalt inside the bore: same tone, wear and oil line as road_build's, a fraction of the cost."""
    a, b, pu, pv = tex_set("road")
    m, n = rb._new("W992_" + name)
    u, v = _uv(n)
    col, dat = _tex(n, a, n.mul(u, 1 / pu), n.mul(v, 1 / pv)), n.split(_tex(n, b, n.mul(u, 1 / pu), n.mul(v, 1 / pv)))
    mac = n.split(_tex(n, macro(), n.mul(u, 1 / 40), n.mul(v, 1 / 10)))
    stk = n.split(_tex(n, macro(), n.mul(v, 1 / 9), n.mul(u, 1 / 70)))[1]     # runs turned to lie along the road
    wear, oil, dust = n.attr("wear"), n.attr("oil"), n.attr("dust")
    col = n.gain(col, n.mul(n.lerp(.16, .23, mac[0]), n.lerp(1.12, .62, wear), n.lerp(1.0, .55, oil), n.lerp(.80, 1.2, stk)))
    col = n.mix(col, (.085, .075, .062), n.mul(dust, .45))
    rough = n.add(n.lerp(dat[0], .52, wear), n.mul(oil, -.10), n.mul(stk, -.10))
    if name == "TL_RoadFlat":
        n.out(Base_Color=col, Roughness=rough, Normal=n.bump(dat[1], .004), Specular_IOR_Level=.42)
        return m
    if paint:
        lost = n.add(n.mul(n.attr("paint_wear"), .5), n.mul(n.m("SUBTRACT", mac[1], .5), .8), n.mul(dat[1], .25))
        keep = n.step(.62, .46, lost)
        col, rough = n.mix(col, n.gain(paint, n.mul(n.lerp(.62, 1.0, mac[0]), n.lerp(1.0, .72, wear))), keep), n.lerp(rough, .55, keep)
    col, rough = _carried(n, col, rough, mac, wear)
    n.out(Base_Color=col, Roughness=rough, Normal=n.bump(dat[1], .004), Specular_IOR_Level=.42)
    return m


def material(name):
    """W992_<name>, created on first use."""
    if "W992_" + name in bpy.data.materials:
        return bpy.data.materials["W992_" + name]
    if name in SURF:
        return surface(name)
    if name in SOLID:
        return solid(name)
    if name in ("TL_Road", "TL_RoadFlat"):
        return road_light(name)
    if name.startswith("TL_Paint"):
        return road_light(name, (.74, .73, .70) if name.endswith("White") else (.70, .42, .045))
    if name.startswith("TL_Lens_"):
        L = tt.LAMPS[name[8:]]
        return lens(name, L["rgb"], L["lens"])
    if name in GLOW:
        return lens(name, *GLOW[name], camera_only=False)
    return rb.material(name)


class Lookup(dict):
    """`materials=` argument for build_road: themed names on demand, everything else from road_build (or `base`)."""

    def __init__(self, base=None):
        super().__init__(base or {})

    def __bool__(self):                                     # build_road tests `materials or {}`
        return True

    def get(self, k, default=None):
        if k in self:
            return self[k]
        if k in RENAME or k.startswith(("TL_", "TO_", "Sign")):
            return material(RENAME.get(k, k))
        return default


# ------------------------------------------------------------------ after build_road
SWAP = dict(AsphaltDark="TL_Road", AsphaltWorn="TL_Road", AsphaltCoarse="TL_Road", PatchAsphalt="TL_Road", Concrete="TL_Road", Gutter="TL_Ground", Kerb="TL_Ground",
            Path="TL_Ground", Verge="TL_Ground", PaintWhite="TL_PaintWhite", PaintYellow="TL_PaintYellow")


def _inside(surf, t, s):
    a, b = s - t["s0"], t["s1"] - s
    return a if t["role"] == "link_out" else b if t["role"] == "link_in" else np.minimum(a, b)


def light_road(surf, objs, origin=(0, 0, 0)):
    """Give road, kerb and paint faces inside every tunnel of the segment the light materials. The change lies on the portal line."""
    seen = set()
    for ob in objs.values():
        me = ob.data
        if ob.type != "MESH" or me.name in seen or not any(f"_{k}_" in me.name for k in ("Road", "Paint", "Extra")):
            continue
        seen.add(me.name)
        nv, np_ = len(me.vertices), len(me.polygons)
        if not np_:
            continue
        co = np.empty(np_ * 3, np.float32)
        me.polygons.foreach_get("center", co)
        W = co.reshape(-1, 3) @ np.array(ob.matrix_world)[:3, :3].T + np.array(ob.matrix_world)[:3, 3] + np.asarray(origin, float)
        inside = surf.tunnel_mask(surf.project(W[:, 0], W[:, 1])[0])
        if not inside.any():
            continue
        mi = np.empty(np_, np.int32)
        me.polygons.foreach_get("material_index", mi)
        old = [m.name.split(".")[0][5:] if m and m.name.startswith("W992_") else "" for m in me.materials]
        for i, k in enumerate(old):
            sel = inside & (mi == i)
            if k in SWAP and sel.any():
                me.materials.append(material(SWAP[k]))
                mi[sel] = len(me.materials) - 1
        me.polygons.foreach_set("material_index", mi)
        co = np.empty(nv * 3, np.float32)
        me.vertices.foreach_get("co", co)
        V = co.reshape(-1, 3) @ np.array(ob.matrix_world)[:3, :3].T + np.array(ob.matrix_world)[:3, 3] + np.asarray(origin, float)
        sv = surf.project(V[:, 0], V[:, 1])[0]
        inm = np.max([_inside(surf, t, sv) for t in surf.seg.tunnels], 0)
        me.attributes.new("inm", "FLOAT", "POINT").data.foreach_set("value", np.clip(inm, -90, 900).astype(np.float32))
        at = {}
        for k in ("cover", "wet", "wear"):
            if k in me.attributes:
                at[k] = np.empty(nv, np.float32)
                me.attributes[k].data.foreach_get("value", at[k])
        if "cover" in at:                                    # the road stays wet or snowy right up to the roof
            me.attributes["cover"].data.foreach_set("value", np.where(inm < .5, 0, at["cover"]).astype(np.float32))
        if "wet" in at and "wear" in at:                     # dry tyre tracks carried out of an exit
            for t in surf.seg.tunnels:
                if t["role"] == "link_in":
                    o = -_inside(surf, t, sv)
                    at["wet"] = at["wet"] - np.where(o > 0, 1.1 * at["wear"] * np.exp(-np.maximum(o, 0) / 15), 0)
            me.attributes["wet"].data.foreach_set("value", np.clip(at["wet"], 0, 1).astype(np.float32))
        rc = np.empty(nv * 3, np.float32)
        me.attributes["rc"].data.foreach_get("vector", rc)
        rc = rc.reshape(-1, 3)
        me.attributes.new("tu", "FLOAT", "POINT").data.foreach_set("value", (np.arctan2(rc[:, 1], rc[:, 0]) * np.hypot(rc[:, 0], rc[:, 1])).astype(np.float32))
        me.attributes.new("tv", "FLOAT", "POINT").data.foreach_set("value", rc[:, 2])
        me.update()


def add_lights(items, name, col, origin=(0, 0, 0), T=None, scale=1.0):
    """Area lights from tunnel_theme.lights(). Returns the objects."""
    out, data = [], {}
    for i, q in enumerate(items):
        k = (q["lamp"], q["size"], q["rgb"], q["watts"])
        if k not in data:
            d = data[k] = bpy.data.lights.new(f"P992T_{q['lamp']}", "AREA")
            d.shape, d.size, d.size_y, d.color, d.energy = "RECTANGLE", *q["size"], q["rgb"], q["watts"] * scale
        ob = bpy.data.objects.new(f"{name}_light_{i:03d}", data[k])
        M = np.array(q["M"], float) @ np.diag([-1.0, 1, -1, 1])   # Blender lights shine along -Z
        M[:3, 3] -= origin
        ob.matrix_world = (T or Matrix()) @ Matrix(M)
        ob.visible_camera = False
        col.objects.link(ob)
        out.append(ob)
    return out


def relight(surf, objs, collection=None, origin=(0, 0, 0), scale=1.0):
    """For tunnels WITHOUT a theme: swap the sampled glow of the lamp meshes for one area light each, and light_road(). Close to the old look (the vault is a little darker), far less noise."""
    col, n = collection or bpy.context.scene.collection, 0
    items, seen = [], set()
    for ob in objs.values():
        if "_TunnelLamp_" not in ob.name:
            continue
        kind = ob.data.name.split("TunnelLamp_")[1].split(".")[0]
        rgb_, e = rb.LAMP_RGB[kind]
        x, y, z = tn.LAMPS[kind]["size"]
        size = (x - .035, y - .06)
        items.append(dict(M=np.array(ob.matrix_world) @ np.array(Matrix.Translation((0, 0, z / 2 + .004))), size=size, rgb=rgb_,
                          watts=math.pi * e * size[0] * size[1], lamp=kind))
        seen.update(m for m in ob.data.materials if m.name.startswith("W992_Lamp_"))
    for m in seen:
        k = m.name[5:]
        c, e = rb.LAMP_RGB[k[5:].split("_x")[0].split(".")[0]]
        f = float(k.split("_x")[1]) if "_x" in k else 1.0
        bs = next(x for x in m.node_tree.nodes if x.type == "BSDF_PRINCIPLED")
        lp, mu = m.node_tree.nodes.new("ShaderNodeLightPath"), m.node_tree.nodes.new("ShaderNodeMath")
        mu.operation, mu.inputs[1].default_value = "MULTIPLY", e * f
        m.node_tree.links.new(lp.outputs["Is Camera Ray"], mu.inputs[0])
        m.node_tree.links.new(mu.outputs[0], bs.inputs["Emission Strength"])
        m.cycles.emission_sampling = "NONE"
        scale = scale * f if n == 0 else scale
        n += 1
    out = add_lights(items, f"W992_{surf.seg.id}", col, T=None, scale=scale)
    light_road(surf, objs, origin)
    return out


def _fans(surf, t, col, origin, T, name):
    c, me = tt.context(surf, t, t["s0"], t["s1"]), None
    out = []
    for i, (M, r) in enumerate(tt.rotors(c)):
        me = me or rb.to_mesh("W992_TunnelRotor", tt.rotor_mesh(), (rb.R0, 0.0), np.zeros(3), Lookup().get)
        M = np.array(M)
        M[:3, 3] -= origin
        e = bpy.data.objects.new(f"{name}_fan_{i:02d}", None)
        e.matrix_world = (T or Matrix()) @ Matrix(M)
        ob = bpy.data.objects.new(f"{name}_rotor_{i:02d}", me)
        ob.parent = e
        q = ob.driver_add("rotation_euler", 0).driver        # frame number only; 1 turn in 40 frames, some faster
        q.expression = f"frame*{2 * math.pi / (40 if i % 3 else 24):.6f}+{i * .7:.2f}"
        col.objects.link(e), col.objects.link(ob)
        out += [e, ob]
    return out


# ------------------------------------------------------------------ one call per location
# what stands in for the open air beyond the far mouth in a departure clip: colour, radiance. By the light each place is filmed in (SCENE["light"]):
# night: tokyo, nocturne, norway, newyork; dawn: iceland; golden evening: dubai; day: alps, amalfi, elysium, miami
OUTSIDE = dict(tokyo=((.10, .14, .22), .25), nocturne=((.08, .10, .16), .18), norway=((.10, .16, .22), .15), iceland=((.52, .62, .80), .55), alps=((.80, .88, 1.0), 4.0),
               amalfi=((1.0, .86, .62), 4.0), elysium=((.70, .90, .62), 2.0), miami=((.90, .92, .95), 4.0), dubai=((1.0, .74, .46), 2.6), newyork=((.17, .16, .19), .30))


def build_link(surf, origin=(0, 0, 0), collection=None, materials=None, continuation=True, light_scale=1.0, next_surf=None, outside=None, mouth=None, match=None, **kw):
    """build_road for a segment that ends or starts in a themed link tunnel, plus lights, fans and what is visible past the join.
    next_surf: Surface of the neighbour's own link segment; without it a plain straight one is made. mouth: dict of build_mouth options ({} = the place's default) or None.
    match: the loop's Surface (or (Surface, tunnel id)) whose own tunnel shares this link's mouth: both then look alike from outside (tunnel_theme.twin).
    On a loop segment lamps and fans follow into every lap that s_range covers. Returns {name: object}."""
    col = collection or bpy.context.scene.collection
    org = np.asarray(origin, float)
    for t in surf.seg.tunnels:
        t["style"] = "themed"
        if match is not None and t["role"] != "internal":
            ls, want = match if isinstance(match, (tuple, list)) else (match, None)
            q = [x for x in ls.seg.tunnels if x["role"] == "internal" and want in (None, x["id"])]
            if len(q) != 1:
                raise ValueError(f"match: {len(q)} internal tunnels fit; pass (surface, tunnel id)")
            tt.twin(surf, t, ls, q[0])
    out = rb.build_road(surf, origin=origin, collection=col, materials=Lookup(materials), **kw)
    light_road(surf, out, org)
    r = kw.get("s_range") or (0, surf.length)
    for t in surf.seg.tunnels:
        nm = f"W992_{surf.seg.id}_{t['id']}"
        L = surf.length
        for k in range(math.floor(r[0] / L), math.ceil(r[1] / L)) if surf.seg.loop else [0]:
            if t["s1"] + k * L <= r[0] or t["s0"] + k * L >= r[1]:
                continue
            q = tt.lights(surf, t, r[0] - k * L, r[1] - k * L)
            if k:                                            # lamps of the other laps: same data, moved by whole laps like the lining
                T = Matrix.Translation(-org) @ Matrix(surf.c.matrix(k))
                new = add_lights(q, f"{nm}_t{k}", col, T=T, scale=light_scale) + _fans(surf, t, col, np.zeros(3), T, f"{nm}_t{k}")
            else:
                new = add_lights(q, nm, col, org, scale=light_scale) + _fans(surf, t, col, org, None, nm)
            for o in new:
                out[o.name] = o
        if continuation and t["role"] != "internal":
            out.update(_beyond(surf, t, org, col, light_scale, next_surf, outside))
        if mouth is not None:
            out.update(build_mouth(surf, t, origin=origin, collection=col, **mouth)[0])
    rb.set_state(kw.get("state", "dry"))                     # the materials made here follow the same weather
    return out


def reveal(surf, objs, x):
    """Call per frame in a departure clip whose link was built with match=. x = 0: the next place's lamps deep inside have the colour of this place's lamps
    and the glow at the far end is out, as in the loop's own tunnel; x = 1: the link as built. Ease x from 0 to 1 over 2-4 s while the mouth is still small."""
    x = min(max(float(x), 0.0), 1.0)
    for t in surf.seg.tunnels:
        sp = tt.plan(surf, t)
        if t["role"] != "link_out" or sp["near"] == sp["here"]:
            continue
        near, here = (tt.PLACES[sp[k]]["lamp"] for k in ("near", "here"))
        c = [a * x + b * (1 - x) for a, b in zip(tt.LAMPS[near]["rgb"], tt.LAMPS[here]["rgb"])]
        for d in {o.data for o in objs.values() if o.type == "LIGHT" and o.data.name.split(".")[0] == "P992T_" + near}:
            d.color = c
        for k, glow in (("W992_TL_Lens_" + near, False), ("W992_TL_Outside_" + sp["near"], True)):
            m = bpy.data.materials.get(k)
            if m:
                e = next(n for n in m.node_tree.nodes if n.type == "EMISSION")
                if glow:
                    m["p992_full"] = m.get("p992_full", e.inputs[1].default_value)
                    e.inputs[1].default_value = m["p992_full"] * x
                else:
                    e.inputs[0].default_value = (*c, 1)


def build_mouth(surf, t, origin=(0, 0, 0), collection=None, materials=None, vegetation=None, **opt):
    """Surround of one tunnel mouth. opt: see tunnel_mouth.Mouth (kind, reach, width, ground, snow, sand, seed).
    vegetation: a vegetation.Library. Returns ({name: object}, hooks)."""
    col, org = collection or bpy.context.scene.collection, np.asarray(origin, float)
    k = tunnel_mouth.Mouth(surf, t, materials=materials, **opt)
    o0 = surf.point(k.s0, 0.0)
    nm = f"W992_{surf.seg.id}_{t['id']}_mouth"
    me = rb.to_mesh(nm, k.mesh(), (rb.R0, 0.0), o0, lambda q: Lookup().get(q) or material(q), 42.0)
    ob = bpy.data.objects.new(nm, me)
    ob.matrix_world = Matrix.Translation(o0 - org)
    col.objects.link(ob)
    out, h = {ob.name: ob}, k.hooks()
    if vegetation is not None:
        for o in vegetation.place(plants(k, h, org), name=nm + "_plants"):
            out[o.name] = o
    return out, h


def plants(k, hooks, origin=(0, 0, 0), density=1.0):
    """vegetation.Placements for the kit's own crest, foot and tree points."""
    import vegetation as veg
    out = veg.Placements()
    for where, mix in k.P.get("plants", {}).items():
        P, N = hooks["plants"][where]
        g = tt.rng("mix", where, k.seed)
        P = P[g.random(len(P)) < density] - np.asarray(origin, float)
        if not len(P):
            continue
        names = np.array(list(mix), dtype=object)
        w = np.array(list(mix.values()), float)
        sp = names[g.choice(len(names), len(P), p=w / w.sum())]
        out = out + veg.Placements(sp, g.integers(0, 3, len(P)), P, g.uniform(0, 6.28, len(P)), g.uniform(.6, 1.15, len(P)), g.uniform(0, .10, len(P)), g.uniform(0, 6.28, len(P)))
    return out


def _pose(surf, s):
    e = surf.ego_pose(s)
    return Matrix.Translation(e["pos"]) @ Matrix.Rotation(float(e["yaw"]), 4, "Z")


def _beyond(surf, t, org, col, scale, nxt, outside):
    """Departure: the next place's half up to its mouth and a glow for the daylight. Arrival: 60 m of dark tunnel behind the car."""
    sp = tt.plan(surf, t)
    out = t["role"] == "link_out"
    place = sp["dest"] if out else sp["here"]
    reach = 130.0 if out else 60.0
    if nxt is None:
        side = "left" if (place if out else tt.ORDER[tt.ORDER.index(place) - 1]) in tt.LEFT_HAND else "right"
        lanes = [dict(id="A", width=3.5, dir=1, use=.8), dict(id="B", width=3.5, dir=1, use=.7)]
        q = dict(id=surf.seg.id + "-beyond", location=place if out else tt.ORDER[tt.ORDER.index(place) - 1], traffic_side=side, lanes=lanes, ego_lane="A" if side == "left" else "B",
                 control_points=[[0, y, 0] for y in np.linspace(0, 160, 5)], surface="asphalt_dark", marking_style=surf.seg.style,
                 tunnels=[dict(id="b", role="link_in" if out else "link_out", s0=0 if out else 30, s1=reach if out else 160, style="themed", to=None if out else place,
                               **({"from": sp["here"]} if out else {}))])
        nxt = road.Surface(road.Segment(q))
    k = next(q for q in nxt.seg.tunnels if q["role"] == ("link_in" if out else "link_out"))
    k["style"] = "themed"
    if out:
        reach = min(k["s1"], 350.0)
    T = Matrix.Translation(-org) @ _pose(surf, surf.length if out else 0.0) @ _pose(nxt, 0.0 if out else nxt.length).inverted()
    a, b = (0.0, reach) if out else (nxt.length - reach, nxt.length)
    objs = rb.build_road(nxt, collection=col, materials=Lookup(), s_range=(a, b))
    light_road(nxt, objs)
    bpy.context.view_layer.update()
    for o in objs.values():
        o.matrix_world = T @ o.matrix_world
    nm = f"W992_{surf.seg.id}_beyond"
    if out:
        for o in add_lights(tt.lights(nxt, k, a, b), nm, col, T=T, scale=scale) + _fans(nxt, k, col, np.zeros(3), T, nm):
            objs[o.name] = o
    # end card
    c, e = outside or OUTSIDE[place]
    m = lens("TL_Outside_" + place, c, e, False) if out else material("TL_Pit")
    s = b - .3 if out else a + .3
    me = bpy.data.meshes.new(nm + "_end")
    me.from_pydata([(-9, 0, -1), (9, 0, -1), (9, 0, 9), (-9, 0, 9)], [], [(0, 1, 2, 3)])
    me.materials.append(m)
    ob = bpy.data.objects.new(nm + "_end", me)
    ob.matrix_world = T @ _pose(nxt, s)
    col.objects.link(ob)
    objs[ob.name] = ob
    return objs
