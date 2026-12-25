"""Aircraft seen from far (300 m and more), own designs: helicopter, airliner, balloon, airship, drone. Built in Blender, local +Y ahead; pose(frame) turns rotors and lamps."""
import math
import numpy as np
import bpy


def mat(name, rgb, rough=.4, metal=0., glow=None):
    m = bpy.data.materials.new(name); m.use_nodes = True; p = m.node_tree.nodes["Principled BSDF"]; p.inputs["Base Color"].default_value = (*rgb, 1); p.inputs["Roughness"].default_value = rough; p.inputs["Metallic"].default_value = metal
    if glow:
        p.inputs["Emission Color"].default_value = (*glow, 1); p.inputs["Emission Strength"].default_value = 1.
    return m


def add(col, name, V, F, m, parent=None, at=(0, 0, 0), colour=None):
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(map(float, v)) for v in V], [], [tuple(map(int, f)) for f in F]); me.materials.append(m); me.polygons.foreach_set("use_smooth", [True] * len(me.polygons)); me.update()
    if colour is not None:
        a = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT"); a.data.foreach_set("color", np.c_[colour, np.ones(len(V))].astype(np.float32).ravel())
    o = bpy.data.objects.new(name, me); o.location = at; o.parent = parent; col.objects.link(o); return o


def loft(secs, n=20, power=2.2):
    """secs: y, x centre, z centre, half width, half height -> skin along Y"""
    a = np.arange(n) / n * 2 * np.pi; c, s = np.cos(a), np.sin(a); e = 2 / power; X = np.sign(c) * np.abs(c) ** e; Z = np.sign(s) * np.abs(s) ** e; V = np.concatenate([np.stack([q[1] + q[3] * X, np.full(n, q[0]), q[2] + q[4] * Z], 1) for q in secs]); F = []
    for k in range(len(secs) - 1):
        for i in range(n):
            j = (i + 1) % n; F.append((k * n + i, k * n + j, (k + 1) * n + j, (k + 1) * n + i))
    F += [tuple(range(n)), tuple(range(len(V) - n, len(V)))[::-1]]; return V, F


def wing(root, tip, cr, ct, th=.11, sweep=0.):
    """a flat aerofoil from root to tip (points of the leading edge), chords along -Y"""
    u = np.array([0, .03, .12, .3, .6, 1., .6, .3, .12, .03]); z = np.array([0, .35, .8, 1., .7, 0, -.35, -.5, -.45, -.25]) * .5; V = []
    for p, c in ((root, cr), (tip, ct)):
        V += [(p[0], p[1] - q * c, p[2] + w * th * c) for q, w in zip(u, z)]
    n = len(u); F = [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)] + [tuple(range(n)), tuple(range(n, 2 * n))[::-1]]; return np.array(V), F


def helicopter(col, night=False):
    r = bpy.data.objects.new("root", None); col.objects.link(r); body = mat("body", (.05, .07, .10), .25); band = mat("band", (.62, .62, .60), .3); glass = mat("glassdark", (.01, .012, .015), .05); dark = mat("dark", (.02, .02, .02), .6)
    add(col, "hull", *loft([(4.3, 0, -.35, .05, .05), (4.0, 0, -.32, .45, .35), (3.2, 0, -.15, .82, .72), (2.0, 0, .05, 1.0, 1.0), (.2, 0, .1, 1.05, 1.08), (-1.6, 0, .25, .9, .85), (-2.8, 0, .55, .45, .45), (-4.2, 0, .75, .26, .28), (-7.6, 0, 1.0, .14, .17), (-7.9, 0, 1.0, .05, .05)]), body, r)
    add(col, "window", *loft([(4.02, 0, -.12, .32, .20), (3.3, 0, .12, .80, .52), (2.5, 0, .32, .97, .62), (1.9, 0, .36, .99, .60)]), glass, r); add(col, "stripe", *loft([(1.8, 0, .0, 1.03, .22), (.2, 0, .02, 1.075, .22), (-1.6, 0, .2, .92, .16)]), band, r); add(col, "roof", *loft([(1.4, 0, 1.15, .3, .15), (.8, 0, 1.3, .5, .32), (-1.0, 0, 1.25, .5, .34), (-2.2, 0, 1.0, .3, .2)]), body, r)
    add(col, "fin", *wing((0, -7.0, 1.0), (0.02, -7.9, 2.5), 1.1, .6), band, r); [add(col, f"stab{s}", *wing((0, -5.6, .85), (s * 1.3, -5.8, .85), .7, .5), body, r) for s in (-1, 1)]
    for s in (-1, 1):
        add(col, f"skid{s}", *loft([(2.6, s * 1.1, -1.55, .05, .05), (2.2, s * 1.1, -1.75, .06, .06), (-1.8, s * 1.1, -1.75, .06, .06)], 8), dark, r); [add(col, f"leg{s}{y}", *wing((s * .6, y + .06, -.8), (s * 1.12, y + .06, -1.74), .12, .12, .5), dark, r) for y in (1.4, -.9)]
    hub = bpy.data.objects.new("hub", None); hub.parent = r; hub.location = (0, .1, 1.85); col.objects.link(hub); add(col, "mast", *loft([(.12, 0, 0, .12, .28), (-.12, 0, 0, .12, .28)], 8), dark, hub)
    for k in range(4):
        V, F = wing((.3, .12, 0), (5.3, .12, .12), .28, .26, .12); a = k * math.pi / 2; V = np.array(V) @ np.array([[math.cos(a), math.sin(a), 0], [-math.sin(a), math.cos(a), 0], [0, 0, 1]]); add(col, f"blade{k}", V, F, dark, hub)
    tail = bpy.data.objects.new("tail", None); tail.parent = r; tail.location = (.2, -7.6, 1.2); col.objects.link(tail); [add(col, f"tb{k}", *wing((0, .06, 0), (0, .06, [-.9, .9][k]), .14, .12), dark, tail) for k in (0, 1)]
    red = mat("beacon", (.3, .02, .02), .2, glow=(1, .05, .03)); white = mat("lamp", (.8, .8, .8), .2, glow=(1, .95, .85)); add(col, "bl", *loft([(.1, 0, -1.2, .08, .08), (-.1, 0, -1.2, .08, .08)], 8), red, r); add(col, "ll", *loft([(3.9, 0, -.72, .12, .1), (3.75, 0, -.72, .14, .12)], 8), white, r)
    def pose(f):
        t = (f - 1) / 30; hub.rotation_euler = (0, 0, t * 41.3); tail.rotation_euler = (t * 53., 0, 0); r.rotation_euler = (-.06 + .01 * math.sin(t * .8), .02 * math.sin(t * .6), 0); r.location = (.3 * math.sin(t * .5), 0, .25 * math.sin(t * .7)); red.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 60. if t % 1.1 < .15 else 0.; white.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 30.
    return pose


def airliner(col):
    r = bpy.data.objects.new("root", None); col.objects.link(r); w = mat("skin", (.72, .73, .74), .28); b = mat("tailpaint", (.03, .12, .26), .3); g = mat("grey", (.35, .36, .38), .35, .4); k = mat("panes", (.015, .017, .02), .08)
    add(col, "hull", *loft([(18.6, 0, -.5, .05, .05), (18., 0, -.45, .75, .7), (16.6, 0, -.2, 1.45, 1.4), (14.5, 0, 0, 1.92, 1.95), (12, 0, .05, 1.98, 2.05), (-9, 0, .05, 1.98, 2.05), (-13, 0, .5, 1.5, 1.6), (-17, 0, 1.1, .7, .85), (-19, 0, 1.35, .2, .25)], 24, 2.), w, r)
    for s in (-1, 1):
        add(col, f"wing{s}", *wing((s * 1.5, 4.6, -1.0), (s * 17.2, -5.0, .5), 6.6, 1.5, .11), g, r); add(col, f"tip{s}", *wing((s * 17.15, -5.0, .5), (s * 17.7, -6.4, 2.6), 1.5, .6, .08), b, r); add(col, f"stab{s}", *wing((s * .6, -14.2, 1.2), (s * 6.4, -17.4, 1.7), 3.2, 1.2, .09), g, r)
        add(col, f"pod{s}", *loft([(5.3, s * 5.8, -2.0, .95, .95), (4.8, s * 5.8, -2.0, 1.1, 1.1), (3.0, s * 5.8, -2.0, 1.08, 1.08), (1.4, s * 5.8, -1.9, .65, .65)], 18, 2.), w, r); add(col, f"face{s}", *loft([(5.32, s * 5.8, -2., .8, .8), (5.2, s * 5.8, -2., .8, .8)], 16, 2.), k, r); add(col, f"row{s}", *wing((s * 1.965, 13., .55), (s * 1.985, 13., .28), 24., 24., .0006), k, r)
    add(col, "fin", *wing((0, -11.6, 1.8), (.02, -17.8, 8.2), 5.6, 1.9, .09), b, r); add(col, "cockpit", *loft([(17.2, 0, .42, .95, .2), (16.5, 0, .72, 1.3, .24)], 16), k, r)
    red = mat("beacon", (.3, .02, .02), .2, glow=(1, .05, .03)); wh = mat("strobe", (.8, .8, .8), .2, glow=(1, 1, 1)); ld = mat("landing", (.8, .8, .8), .2, glow=(1, .95, .85)); add(col, "bl", *loft([(.2, 0, -2.1, .15, .15), (-.2, 0, -2.1, .15, .15)], 8), red, r)
    [add(col, f"st{s}", *loft([(-6.2, s * 17.3, .55, .14, .14), (-6.5, s * 17.3, .55, .14, .14)], 8), wh, r) for s in (-1, 1)]; [add(col, f"ld{s}", *loft([(4.0, s * 2.4, -1.1, .3, .22), (3.8, s * 2.4, -1.1, .3, .22)], 8), ld, r) for s in (-1, 1)]
    def pose(f):
        t = (f - 1) / 30; e = lambda m, v: setattr(m.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"], "default_value", v); e(red, 200. if t % 1.2 < .12 else 0.); e(wh, 500. if t % 1.2 > 1.05 else 0.); e(ld, 260.)
    return pose


def balloon(col, seed=0):
    r = bpy.data.objects.new("root", None); col.objects.link(r); n, m = 48, 26; pal = [((.62, .07, .03), (.70, .52, .08), (.70, .66, .55)), ((.03, .16, .32), (.70, .66, .55), (.60, .20, .03)), ((.05, .24, .17), (.70, .62, .30), (.55, .06, .05))][seed]; v = np.linspace(0, 1, m); R = 8.6 * np.where(v > .42, np.sqrt(np.clip(1 - ((v - .42) / .58) ** 2, 0, 1)), 1 - .80 * ((.42 - v) / .42) ** 1.7); Z = 4.5 + v * 18.5; a = np.arange(n) / n * 2 * np.pi; V, cc = [], []
    for i in range(m):
        q = R[i] * (1 + .018 * np.abs(np.sin(a * 12))); V += list(np.stack([q * np.cos(a), q * np.sin(a), np.full(n, Z[i])], 1)); g = np.arange(n) // 4 % 2; band = .46 < v[i] < .62; cc += [pal[2] if band and (k + i) % 2 == 0 else pal[(1 if band else 0) if x else (0 if band else 1)] for k, x in enumerate(g)]
    F = [(i * n + k, i * n + (k + 1) % n, (i + 1) * n + (k + 1) % n, (i + 1) * n + k) for i in range(m - 1) for k in range(n)]; M = mat("cloth", (.5, .5, .5), .7, glow=(1, .55, .2)); nt = M.node_tree; at = nt.nodes.new("ShaderNodeAttribute"); at.attribute_name = "Col"; nt.links.new(at.outputs[0], nt.nodes["Principled BSDF"].inputs["Base Color"]); add(col, "bag", np.array(V), F, M, r, colour=np.array(cc)); wk = mat("wicker", (.20, .11, .05), .85); dk = mat("rope", (.04, .035, .03), .8)
    add(col, "basket", [(x * .75 * s, y * .6 * s, z) for z, s in ((0, .92), (1.1, 1.)) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))], [(0, 3, 2, 1), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], wk, r)
    for k in range(4):
        x, y = ((-1, -1), (1, -1), (1, 1), (-1, 1))[k]; a_, b_ = np.array([x * .75, y * .6, 1.1]), np.array([x * 1.2, y * 1.2, 4.6]); o = np.array([.03, 0, 0]); add(col, f"rope{k}", [a_ - o, a_ + o, b_ + o, b_ - o], [(0, 1, 2, 3)], dk, r)
    [add(col, f"rider{k}", *loft([(.12, x, 1.35, .16, .42), (-.12, x, 1.35, .16, .42)], 8), dk, r) for k, x in enumerate((-.3, .3))]
    def pose(f):
        t = (f - 1) / 30; r.rotation_euler = (.015 * math.sin(t * math.pi / 6), .012 * math.sin(t * math.pi / 6 + 1), 0); u = t % 12; M.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = .5 if 3 < u < 5.2 or 9 < u < 10 else .0
    return pose


def airship(col):
    r = bpy.data.objects.new("root", None); col.objects.link(r); s = mat("silver", (.42, .43, .45), .35, .25); d = mat("dark", (.03, .03, .035), .4); y = np.linspace(-1, 1, 30); prof = 8.6 * np.sqrt(np.clip(1 - np.abs(y) ** 2.3, 0, 1)) * (1 - .10 * (y < 0) * np.abs(y)); add(col, "hull", *loft([(q * 32, 0, 0, max(p, .05), max(p, .05)) for q, p in zip(y, prof)], 32, 2.), s, r)
    [add(col, f"fin{k}", *wing((math.cos(a) * 3.5, -20, math.sin(a) * 3.5), (math.cos(a) * 11.5, -25, math.sin(a) * 11.5), 9., 4.5, .05), s, r) for k, a in enumerate((.785, 2.356, 3.927, 5.498))]; add(col, "gondola", *loft([(9, 0, -9.0, .3, .3), (7.6, 0, -9.3, 1.2, 1.0), (1, 0, -9.3, 1.3, 1.1), (-1, 0, -9.0, .5, .5)], 14), d, r); pan = mat("panel", (.02, .02, .03), .4, glow=(.2, .7, 1.))
    g = []
    for sd in (-1, 1):
        for i in range(9):
            for j in range(3):
                a = -.32 + j * .30; q = -13 + i * 3.; R = 8.6 * math.sqrt(max(0, 1 - abs(q / 32) ** 2.3)) + .06; m = mat(f"panel{sd}{i}{j}", (.02, .02, .03), .4, glow=(.2 + .8 * (i % 3 == 0), .35 + .3 * j / 2, 1. - .7 * (i % 3 == 0))); P = [(sd * R * math.cos(b), q + e, R * math.sin(b)) for b, e in ((a, 0), (a, 2.6), (a + .26, 2.6), (a + .26, 0))]; add(col, f"p{sd}{i}{j}", P, [(0, 1, 2, 3)], m, r); g.append((m, i, j))
    def pose(f):
        t = (f - 1) / 30
        for m, i, j in g:
            m.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 2.2 * (.12 + max(0., math.sin(2 * math.pi * (t / 12 * 2 - i / 9 + j * .11))) ** 3)
    return pose


def drone(col):
    r = bpy.data.objects.new("root", None); col.objects.link(r); w = mat("shell", (.55, .56, .57), .35); d = mat("dark", (.03, .03, .03), .6); box_ = mat("parcel", (.42, .28, .15), .8); add(col, "shell", *loft([(.45, 0, 0, .05, .04), (.35, 0, 0, .18, .09), (-.3, 0, 0, .2, .1), (-.45, 0, 0, .06, .05)], 12), w, r); add(col, "parcel", *loft([(.2, 0, -.24, .19, .13), (-.2, 0, -.24, .19, .13)], 12, 12.), box_, r); hubs = []
    for k in range(4):
        x, y = ((-1, -1), (1, -1), (1, 1), (-1, 1))[k]; add(col, f"arm{k}", *wing((x * .1, y * .25 + .03, .02), (x * .55, y * .5 + .03, .06), .06, .05, .6), w, r); h = bpy.data.objects.new(f"h{k}", None); h.parent = r; h.location = (x * .55, y * .5, .11); col.objects.link(h); add(col, f"prop{k}", *wing((-.3, .03, 0), (.3, .03, 0), .05, .05, .1), d, h); hubs.append(h)
    g = mat("lamp", (.1, .3, .1), .3, glow=(.1, 1, .25)); add(col, "led", *loft([(-.44, 0, .05, .05, .03), (-.5, 0, .05, .05, .03)], 8), g, r)
    def pose(f):
        t = (f - 1) / 30; [setattr(h, "rotation_euler", (0, 0, t * 47 * (1 if k % 2 else -1))) for k, h in enumerate(hubs)]; r.rotation_euler = (-.12, .03 * math.sin(t * 2.1), 0); r.location = (0, 0, .06 * math.sin(t * math.pi)); g.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 30.
    return pose


def airboat(col):
    r = bpy.data.objects.new("root", None); col.objects.link(r); h = mat("hull", (.55, .56, .55), .3, .5); d = mat("dark", (.03, .03, .035), .6); s = mat("seat", (.30, .05, .03), .7); g = mat("cage", (.35, .36, .37), .35, .8); k = mat("skin", (.30, .18, .12), .6); c = mat("shirt", (.10, .22, .32), .8)
    add(col, "hull", *loft([(2.5, 0, .62, 1.0, .03), (2.0, 0, .40, 1.12, .16), (1.2, 0, .30, 1.18, .26), (-2.2, 0, .30, 1.18, .28), (-2.4, 0, .32, 1.12, .24)], 20, 7.), h, r); add(col, "deck", *loft([(1.7, 0, .57, .95, .02), (-2.0, 0, .59, .98, .02)], 12, 9.), d, r)
    for y, z in ((.3, .85), (-.7, 1.45)):
        add(col, f"bench{y}", *loft([(y + .22, 0, z, .75, .05), (y - .22, 0, z, .75, .05)], 12, 8.), s, r); [add(col, f"p{y}{x}", *loft([(y + .14, x, z + .36, .19, .30), (y - .14, x, z + .36, .20, .32)], 12, 2.6), c, r) for x in (-.36, .36)[: 2 if y > 0 else 1]]; [add(col, f"q{y}{x}", *loft([(y + .11, x, z + .82, .06, .08), (y, x, z + .84, .10, .13), (y - .11, x, z + .84, .06, .08)], 12), k, r) for x in (-.36, .36)[: 2 if y > 0 else 1]]
    add(col, "stand", *loft([(-.5, 0, .95, .5, .40), (-.9, 0, .95, .5, .40)], 8, 8.), d, r); add(col, "engine", *loft([(-1.1, 0, 1.55, .3, .24), (-1.85, 0, 1.55, .26, .22)], 14), d, r); hub = bpy.data.objects.new("hub", None); hub.parent = r; hub.location = (0, -2.0, 1.55); col.objects.link(hub); [add(col, f"blade{i}", *wing((-.95 if i else .95, .04, 0), (0, .04, 0), .13, .16), d, hub) for i in (0, 1)]
    a = np.arange(28) / 28 * 2 * np.pi
    for n, y, R in (("c1", -1.75, 1.08), ("c2", -2.3, 1.08), ("c3", -2.3, .55)):
        V = [((R + w) * math.cos(q), y + e, 1.55 + (R + w) * math.sin(q)) for w, e in ((-.018, -.018), (.018, -.018), (.018, .018), (-.018, .018)) for q in a]; F = [(j * 28 + i, j * 28 + (i + 1) % 28, (j + 1) % 4 * 28 + (i + 1) % 28, (j + 1) % 4 * 28 + i) for j in range(4) for i in range(28)]; add(col, n, V, F, g, r)
    for i in range(10):
        q = i / 10 * 2 * math.pi; add(col, f"spoke{i}", *loft([(-1.75, 1.08 * math.cos(q), 1.55 + 1.08 * math.sin(q), .012, .012), (-2.3, 1.08 * math.cos(q), 1.55 + 1.08 * math.sin(q), .012, .012), (-2.32, .1 * math.cos(q), 1.55 + .1 * math.sin(q), .012, .012)], 5), g, r)
    [add(col, f"rud{x}", *wing((x, -2.4, .75), (x + .01, -2.4, 2.35), .55, .55, .05), h, r) for x in (-.4, .4)]
    def pose(f):
        t = (f - 1) / 30; hub.rotation_euler = (0, t * 31., 0); r.rotation_euler = (.045 + .012 * math.sin(t * math.pi), .02 * math.sin(t * math.pi / 2), 0); r.location = (0, 0, .04 * math.sin(t * math.pi))
    return pose


def gondola(col):
    """two cabins meeting on their cables; the cables run on along Y"""
    r = bpy.data.objects.new("root", None); col.objects.link(r); red = mat("cabin", (.42, .03, .025), .3); gl = mat("glassdark", (.02, .025, .03), .06); d = mat("steel", (.12, .12, .13), .4, .7); wl = mat("warm", (.8, .7, .5), .4, glow=(1, .8, .5)); C = []
    for s in (-1, 1):
        o = bpy.data.objects.new(f"car{s}", None); o.parent = r; col.objects.link(o); add(col, f"box{s}", *loft([(2.3, 0, -4.6, .95, .95), (2.0, 0, -4.6, 1.25, 1.2), (-2.0, 0, -4.6, 1.25, 1.2), (-2.3, 0, -4.6, .95, .95)], 28, 5.), red, o); add(col, f"win{s}", *loft([(2.12, 0, -4.25, 1.2, .48), (-2.12, 0, -4.25, 1.2, .48)], 28, 7.), gl, o); add(col, f"win2{s}", *loft([(1.85, 0, -4.25, 1.275, .46), (-1.85, 0, -4.25, 1.275, .46)], 28, 9.), gl, o); add(col, f"arm{s}", *loft([(.14, 0, -1.8, .06, 1.8), (-.14, 0, -1.8, .06, 1.8)], 8, 8.), d, o); add(col, f"carriage{s}", *loft([(1.3, 0, .12, .12, .16), (-1.3, 0, .12, .12, .16)], 8, 5.), d, o); add(col, f"cable{s}", *loft([(900, s * 5., .02, .035, .035), (-900, s * 5., .02, .035, .035)], 6), d, r); C.append((o, s))
    def pose(f):
        t = (f - 1) / 30
        for o, s in C:
            o.location = (s * 5., s * (t - 4) * 7., 0); o.rotation_euler = (.02 * math.sin(t * .785 * 2 + s), 0, 0)
    return pose
