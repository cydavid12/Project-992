"""Small mesh kit for the Miami place: shaped solids with one material per part, boats, lamps and port furniture. Original designs."""
import math
import bpy
import numpy as np


class Geo:
    """Collects quads per material and makes one object."""
    def __init__(self):
        self.v, self.f, self.m, self.names, self.n = [], [], [], [], 0

    def add(self, verts, faces, mat):
        if mat not in self.names:
            self.names.append(mat)
        verts = np.asarray(verts, float).reshape(-1, 3)
        self.v.append(verts); self.f += [tuple(int(i) + self.n for i in f) for f in faces]; self.m += [self.names.index(mat)] * len(faces); self.n += len(verts)

    def grid(self, P, mat, close=False, flip=False):
        P = np.asarray(P, float); a, b = P.shape[:2]
        F = [(i * b + j, i * b + (j + 1) % b, (i + 1) * b + (j + 1) % b, (i + 1) * b + j) for i in range(a - 1) for j in range(b if close else b - 1)]
        self.add(P, [f[::-1] for f in F] if flip else F, mat)

    def tube(self, pts, r, mat, n=8, caps=True):
        p = np.asarray(pts, float); r = np.broadcast_to(np.asarray(r, float), len(p)); t = np.gradient(p, axis=0); t /= np.linalg.norm(t, axis=1)[:, None]
        ref = np.array([0, 0, 1.]) if abs(t[:, 2]).mean() < .8 else np.array([1., 0, 0])
        a = np.cross(t, ref); a /= np.linalg.norm(a, axis=1)[:, None]; b = np.cross(t, a); q = np.arange(n) / n * math.tau
        R = p[:, None] + r[:, None, None] * (a[:, None] * np.cos(q)[None, :, None] + b[:, None] * np.sin(q)[None, :, None])
        self.grid(R, mat, True)
        if caps:
            self.add(R[0], [tuple(range(n))], mat); self.add(R[-1], [tuple(range(n))[::-1]], mat)

    def box(self, x0, x1, y0, y1, z0, z1, mat, bevel=0.0, taper=1.0):
        """taper scales the top; bevel rounds the plan corners and the top edge."""
        cx, cy, hx, hy = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2, (y1 - y0) / 2; b = min(bevel, hx * .98, hy * .98)
        rings = [(z0, 0, 1), (z1 - b, 0, taper), (z1 - b * .3, b * .3, taper), (z1, b, taper)] if b else [(z0, 0, 1), (z1, 0, taper)]
        P = []
        for z, ins, tp in rings:
            pts = []
            for sx, sy, a0 in ((1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270)):
                for a in ((0, 45, 90) if b else (0,)):
                    t = math.radians(a0 + a); r = max(b - ins, 1e-4) if b else 0
                    pts.append([cx + (sx * (hx - b) + r * math.cos(t)) * tp, cy + (sy * (hy - b) + r * math.sin(t)) * tp, z])
            P.append(pts)
        self.grid(P, mat, True); n = len(P[0]); self.add(P[-1], [tuple(range(n))], mat)

    def ball(self, c, r, mat, n=10):
        r = np.broadcast_to(np.asarray(r, float), 3); a = np.linspace(-math.pi / 2, math.pi / 2, n // 2 + 2); b = np.arange(n) / n * math.tau
        self.grid(np.stack([np.stack([c[0] + r[0] * np.cos(a_) * np.cos(b), c[1] + r[1] * np.cos(a_) * np.sin(b), np.full(n, c[2] + r[2] * np.sin(a_))], -1) for a_ in a]), mat, True)

    def mesh(self, name, mats, sharp=32):
        me = bpy.data.meshes.new(name); me.from_pydata(np.concatenate(self.v).tolist(), [], self.f)
        for m in self.names:
            me.materials.append(mats[m])
        me.polygons.foreach_set("material_index", self.m); me.shade_smooth(); me.set_sharp_from_angle(angle=math.radians(sharp)); me.update(); return me


def materials():
    """name -> material. Paints carry soft weathering streaks so that nothing is one flat colour."""
    out = {}

    def mk(name, col, rough, metal=0., coat=0., var=.12, scale=1.4, trans=0., emit=None, streak=False):
        m = bpy.data.materials.new("MIA_" + name); m.use_nodes = True; t = m.node_tree; N, L = t.nodes, t.links; b = N["Principled BSDF"]
        tc = N.new("ShaderNodeTexCoord"); mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (scale, scale, scale * (.12 if streak else 1))
        nz = N.new("ShaderNodeTexNoise"); nz.inputs["Detail"].default_value = 6; nz.inputs["Roughness"].default_value = .62
        L.new(tc.outputs["Object"], mp.inputs[0]); L.new(mp.outputs[0], nz.inputs["Vector"])
        r = N.new("ShaderNodeMapRange"); r.inputs[1].default_value, r.inputs[2].default_value, r.inputs[3].default_value, r.inputs[4].default_value = .3, .7, 1 - 2 * var, 1 + var * .6
        L.new(nz.outputs[0], r.inputs[0]); mx = N.new("ShaderNodeVectorMath"); mx.operation = "SCALE"; mx.inputs[0].default_value = col; L.new(r.outputs[0], mx.inputs["Scale"])
        L.new(mx.outputs[0], b.inputs["Base Color"]); b.inputs["Roughness"].default_value, b.inputs["Metallic"].default_value, b.inputs["Coat Weight"].default_value = rough, metal, coat
        b.inputs["Transmission Weight"].default_value = trans
        if emit:
            b.inputs["Emission Color"].default_value, b.inputs["Emission Strength"].default_value = (*emit, 1), 1
        out[name] = m
    mk("gel_white", (.74, .74, .71), .22, coat=.6, var=.05); mk("gel_blue", (.02, .16, .30), .2, coat=.7, var=.08); mk("gel_red", (.42, .035, .02), .22, coat=.6, var=.08)
    mk("gel_navy", (.012, .022, .06), .2, coat=.6); mk("vinyl", (.62, .57, .47), .6); mk("deck", (.52, .50, .45), .7, var=.2, scale=3); mk("screen", (.03, .05, .06), .05, coat=1)
    mk("black", (.02, .02, .022), .35); mk("alu", (.55, .56, .57), .38, metal=1, var=.15); mk("galv", (.38, .39, .39), .55, metal=.75, var=.2, streak=True)
    mk("sail", (.72, .70, .64), .8, var=.08); mk("canvas", (.03, .09, .17), .85); mk("teak", (.26, .15, .075), .65, var=.3, scale=3)
    mk("concrete", (.40, .385, .35), .88, var=.25, scale=.5, streak=True); mk("concrete_dark", (.20, .20, .185), .9, var=.3, scale=.4, streak=True)
    mk("ship", (.035, .075, .13), .5, var=.25, scale=.15, streak=True); mk("ship_red", (.24, .045, .03), .65, var=.25, scale=.2); mk("ship_white", (.62, .62, .59), .45, var=.12, scale=.2, streak=True)
    for i, c in enumerate(((.32, .05, .035), (.03, .10, .22), (.42, .42, .40), (.05, .17, .13), (.45, .20, .035), (.22, .23, .24), (.10, .20, .33))):
        mk("box%d" % i, c, .6, var=.25, scale=.3, streak=True)
    mk("crane", (.16, .30, .42), .5, var=.2, scale=.2, streak=True); mk("skin", (.42, .24, .15), .55); mk("shirt0", (.55, .10, .08), .8); mk("shirt1", (.62, .60, .55), .8); mk("shirt2", (.05, .17, .26), .8)
    mk("lens", (.6, .62, .62), .2); mk("asphalt", (.11, .11, .108), .9, var=.2, scale=.2); mk("soil", (.05, .075, .02), .95, var=.4, scale=.25)
    mk("tower_white", (.80, .79, .75), .6, var=.07, scale=.05, streak=True); mk("tower_sand", (.74, .62, .47), .65, var=.08, scale=.05, streak=True); mk("tower_coral", (.76, .53, .43), .65, var=.08, scale=.05, streak=True)
    mk("tower_glass", (.07, .13, .16), .07, coat=.5, var=.35, scale=.22); mk("tower_blue", (.05, .15, .21), .05, coat=.6, var=.3, scale=.18); mk("tower_shade", (.20, .22, .22), .5, var=.3, scale=.3); mk("path", (.47, .44, .38), .9, var=.3, scale=.9)
    # coral keystone: buff limestone full of shell pits, with dark run-off streaks from the coping
    m = bpy.data.materials.new("MIA_coral"); m.use_nodes = True; t = m.node_tree; N, L = t.nodes, t.links; b = N["Principled BSDF"]; b.inputs["Roughness"].default_value = .86; tc = N.new("ShaderNodeTexCoord").outputs["Object"]

    def tex(kind, scale, sc=(1, 1, 1), **k):
        mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = sc; L.new(tc, mp.inputs[0]); n = N.new(kind); n.inputs["Scale"].default_value = scale; L.new(mp.outputs[0], n.inputs["Vector"])
        for a, v in k.items():
            n.inputs[a].default_value = v
        return n.outputs[0]

    def ramp(x, a, b_, lo, hi):
        q = N.new("ShaderNodeMapRange"); q.interpolation_type = "SMOOTHSTEP"
        for i, v in enumerate((a, b_, lo, hi)):
            q.inputs[i + 1].default_value = v
        L.new(x, q.inputs[0]); return q.outputs[0]

    def mul(a, c):
        q = N.new("ShaderNodeMath"); q.operation = "MULTIPLY"; L.new(a, q.inputs[0]); L.new(c, q.inputs[1]); return q.outputs[0]
    pit = ramp(tex("ShaderNodeTexVoronoi", 17.), .05, .32, .45, 1.); tone = ramp(tex("ShaderNodeTexNoise", 1.1, Detail=6.), .3, .7, .72, 1.12); run = ramp(tex("ShaderNodeTexNoise", 1.6, (1, 1, .06), Detail=5.), .42, .66, 1., .52)
    v = N.new("ShaderNodeVectorMath"); v.operation = "SCALE"; v.inputs[0].default_value = (.56, .46, .34); L.new(mul(mul(pit, tone), run), v.inputs["Scale"]); L.new(v.outputs[0], b.inputs["Base Color"])
    bp = N.new("ShaderNodeBump"); bp.inputs["Distance"].default_value = .012; bp.inputs["Strength"].default_value = .8; L.new(pit, bp.inputs["Height"]); L.new(bp.outputs[0], b.inputs["Normal"]); out["coral"] = m
    g = bpy.data.materials.new("MIA_signal"); g.use_nodes = True; q = g.node_tree.nodes["Principled BSDF"]; q.inputs["Base Color"].default_value = (0, .05, .02, 1); q.inputs["Emission Color"].default_value = (.04, 1, .28, 1); q.inputs["Emission Strength"].default_value = 1.6; out["signal"] = g
    return out


def portal_facing(mats, d, crown=5.95, seed=0):
    """Keystone blocks for the shared headwall over both tubes: piers between the arches, a frieze under the coping, a planting trough and one lane signal per lane.
    Local x = offset to the right along the ego direction, y = out of the wall times d, z = 0 at the walkway."""
    g = Geo(); r = np.random.default_rng(seed); face = .03

    def block(x0, x1, z0, z1, deep):
        j = .006; y0, y1 = sorted((d * face, d * (face + deep + r.uniform(-.008, .012)))); g.box(x0 + j, x1 - j, y0, y1, z0 + j, z1 - j, "coral", .012)
    for x0, x1 in ((10.4, 14.1), (-11.3, -8.1), (-33.4, -29.7)):        # piers, broken-bond courses
        for i, z in enumerate(np.arange(-.6, crown + .3, .62)):
            e = [x0, x1] if x1 - x0 < 1 else sorted({x0, x1, *(x0 + (.8 if i % 2 else 1.5) + 1.5 * k for k in range(3) if x0 + (.8 if i % 2 else 1.5) + 1.5 * k < x1 - .3)})
            for a, b in zip(e, e[1:]):
                block(a, b, z, z + .62, .16)
    e = np.linspace(-33.4, 14.1, 33)
    for i, (a, b) in enumerate(zip(e, e[1:])):
        block(a, b, crown + .42, crown + 1.02, .13); block(a, b, crown + 1.02, crown + 1.5, .20)
    y0, y1 = sorted((d * face, d * .62)); g.box(-33.6, 14.3, y0, y1, crown + 1.5, crown + 1.68, "concrete", .02); y0, y1 = sorted((d * .52, d * .62)); g.box(-33.6, 14.3, y0, y1, crown + 1.68, crown + 2.02, "concrete", .02)
    for c in (0., -19.35):
        for x in (-3.65, 0., 3.65):
            y0, y1 = sorted((d * .22, d * .46)); g.box(c + x - .34, c + x + .34, y0, y1, crown - .72, crown - .04, "black", .03); g.tube([[c + x, d * .3, crown - .05], [c + x, d * .3, crown + .45]], .035, "galv", 8)
            if (d < 0) == (c == 0.):                                   # the approaching side shows a green arrow
                yy = d * .475; P = [(-.05, .22), (.05, .22), (.05, -.02), (.17, -.02), (0, -.22), (-.17, -.02), (-.05, -.02)]
                f = tuple(range(7)); g.add([[c + x + a, yy, crown - .38 + b] for a, b in P], [f if d > 0 else f[::-1]], "signal")
    return g.mesh("MIA_PortalFacing", mats)


def hull(g, L, B, free, draft, mat, mat2, deck, flare=.18, n=26, transom=.86, rake=.16, sheer=.35, stripe=.42, inset=0.):
    """Lofted hull, bow towards +Y, origin at the waterline amidships. Returns the sheer line (right side)."""
    t = np.linspace(0, 1, n); y = (t - .5) * L; full = np.minimum(1, (transom + (1 - transom) * np.sin(np.minimum(t / .45, 1) * math.pi / 2))) * (1 - np.clip((t - .42) / .58, 0, 1) ** 2.5)
    half = B / 2 * np.maximum(full, .008); top = free * (1 + sheer * np.clip((t - .3) / .7, 0, 1) ** 2); keel = -draft * (1 - np.clip((t - .55) / .45, 0, 1) ** 3 * 1.05)
    R = []
    for i in range(n):
        ov = lambda z: rake * L * np.clip((t[i] - .6) / .4, 0, 1) ** 2 * (z - keel[i]) / (top[i] - keel[i])
        w = half[i]; k = keel[i]; c = k + (0 - k) * .75; zs = [k, k * .45, c * .1, top[i] * stripe, top[i] * (stripe + .14), top[i] * .93, top[i]]; us = [0, .62, .90 - flare * .4, .955, .965, 1.0, .985]
        R.append([[u * w, y[i] + ov(z), z] for u, z in zip(us, zs)])
    R = np.array(R)
    for sg in (1, -1):
        Q = R * [sg, 1, 1]
        for a, b, m in ((0, 3, mat2), (2, 4, mat), (3, 5, mat2), (4, 7, mat)):
            if m != mat2 or a != 0 or True:
                g.grid(Q[:, a:b], m if a else mat, flip=sg > 0)
        g.grid(np.stack([Q[0], Q[0] * [0, 1, 1]], 0), mat, flip=sg < 0)
    S = R[:, -1]
    if deck:
        g.grid(np.stack([S * [f, 1, 1] + [0, 0, .05 * (1 - f * f)] for f in (1, .5, 0, -.5, -1)], 1), deck, flip=False)
    return S


def person(g, x, y, z, shirt, seat=True):
    g.tube([[x, y, z], [x, y - .02, z + .3], [x, y, z + .52], [x, y + .01, z + .6]], [.17, .19, .20, .07], shirt, 10); g.ball((x, y + .03, z + .76), (.095, .115, .13), "skin")
    for s in (-1, 1):
        g.tube([[x + s * .2, y, z + .48], [x + s * .26, y + .14, z + .27], [x + s * .17, y + .38, z + .3]], [.055, .048, .04], "skin", 6)
        if not seat:
            g.tube([[x + s * .09, y, z], [x + s * .1, y, z - .85]], [.09, .06], "shirt2", 6)


def speedboat(mats):
    """8.6 m open sport boat with two outboards and three people; trimmed bow-up when it is placed."""
    g = Geo(); S = hull(g, 8.6, 2.5, .92, .42, "gel_white", "gel_blue", None, rake=.13)
    y = S[:, 1]; w = S[:, 0]; top = S[:, 2]
    k = np.arange(len(y)); front = k >= 15                      # foredeck, then an open cockpit with side decks
    F = S[front]; g.grid(np.stack([F * [f, 1, 1] + [0, 0, .10 * (1 - f * f)] for f in (1, .6, .2, -.2, -.6, -1)], 1), "gel_white")
    C = S[:16]
    for sg in (1, -1):
        Q = C * [sg, 1, 1]; inn = Q * [.80, 1, 1]; low = inn * [1, 1, 0] + [0, 0, .12]
        g.grid(np.stack([Q, Q + [0, 0, .03], inn + [0, 0, .03], low, low * [0, 1, 1]], 1), "gel_white", flip=sg < 0)
    e = C[-1]; g.grid(np.array([[[-e[0], e[1], .12], [e[0], e[1], .12]], [[-e[0], e[1], e[2] + .1], [e[0], e[1], e[2] + .1]]]), "gel_white")
    g.grid(np.array([[[-.95 * (1 - .06 * r) * c, .95 - .55 * r - .75 * (1 - math.cos(c * 1.1)), .98 + .52 * r] for c in np.linspace(-1, 1, 11)] for r in (0, .5, 1)]), "screen")
    g.tube([[-.9 * c, .40 - .75 * (1 - math.cos(c * 1.1)), 1.51] for c in np.linspace(-1, 1, 11)], .018, "alu", 6)
    for x in (-.48, .48):
        g.box(x - .28, x + .28, -.75, -.2, .12, .62, "vinyl", .06); g.box(x - .28, x + .28, -.95, -.72, .5, 1.12, "vinyl", .08)
    g.box(-.95, .95, -3.1, -2.45, .12, .62, "vinyl", .08); g.box(-.95, .95, -3.35, -3.1, .4, 1.08, "vinyl", .08); g.box(-.9, .9, .25, .55, .12, .95, "gel_white", .08)
    for x in (-.42, .42):
        g.box(x - .2, x + .2, -5.0, -4.42, .55, 1.28, "gel_navy", .13, .9); g.box(x - .08, x + .08, -4.85, -4.5, -.6, .6, "gel_navy", .05); g.box(x - .13, x + .13, -4.5, -4.2, .3, .7, "alu", .03)
    person(g, -.48, -.45, .62, "shirt0"); person(g, .48, -.48, .62, "shirt1"); person(g, .35, -2.75, .62, "shirt2")
    for sg in (1, -1):
        r = S[14:25] * [sg * .9, 1, 1]; g.tube(r + [0, 0, .28], .014, "alu", 6)
        for q in r[::3]:
            g.tube([q, q + [0, 0, .28]], .012, "alu", 5)
    return g.mesh("MIA_Speedboat", mats)


def sailboat(mats, L=11.0, sails=False, seed=0):
    g = Geo(); r = np.random.default_rng(seed); main = ("gel_white", "gel_navy", "gel_white", "gel_red")[seed % 4]
    S = hull(g, L, L * .30, .95, .55, main, "gel_white" if main != "gel_white" else "gel_blue", "deck", transom=.62, rake=.10, sheer=.22, stripe=.12); H = L * 1.28
    g.box(-L * .085, L * .085, -L * .14, L * .17, .9, 1.42, "gel_white", .16, .9); g.box(-L * .088, L * .088, -L * .07, L * .11, 1.12, 1.27, "screen", .03)
    g.box(-L * .07, L * .07, -L * .40, -L * .17, .75, 1.12, "teak", .04)
    g.tube([[0, L * .09, 1.3], [0, L * .09, H]], [.085, .055], "alu", 8); g.tube([[0, L * .08, 2.1], [0, -L * .32, 2.05]], .06, "alu", 6)
    for a, b in (([0, L * .56, 1.1], [0, L * .09, H - .2]), ([0, -L * .47, 1.0], [0, L * .09, H]), ([L * .14, L * .05, 1.], [0, L * .09, H * .95]), ([-L * .14, L * .05, 1.], [0, L * .09, H * .95])):
        g.tube([a, b], .012, "alu", 4, False)
    for z in (.45, .72):
        g.tube([[-L * .1, L * .09, H * z], [L * .1, L * .09, H * z]], .025, "alu", 5)
    if sails:
        def sheet(tack, clew, head, bel):
            P = []
            for v in np.linspace(0, 1, 14):
                a = np.array(tack) * (1 - v) + np.array(head) * v; b = np.array(clew) * (1 - v) + np.array(head) * v
                P.append([a * (1 - u) + b * u + np.array([bel * math.sin(math.pi * u ** .8) * (1 - .6 * v), 0, 0]) for u in np.linspace(0, 1, 10)])
            g.grid(P, "sail")
        sheet([0, L * .08, 2.2], [L * .10, -L * .31, 2.15], [0, L * .085, H - .3], .55); sheet([0, L * .54, 1.3], [L * .13, L * .02, 1.6], [0, L * .11, H - .9], .6)
    else:
        g.tube([[0, L * .07, 2.24], [0, -L * .1, 2.27], [0, -L * .31, 2.18]], [.17, .15, .09], "canvas", 8); g.tube([[0, L * .55, 1.3], [0, L * .11, H - .9]], [.05, .035], "sail", 6)
        g.box(-L * .12, L * .12, -L * .36, -L * .16, 2.42, 2.5, "canvas", .03)
        for x in (-L * .115, L * .115):
            g.tube([[x, -L * .34, 1], [x, -L * .34, 2.45]], .02, "alu", 5)
    return g.mesh("MIA_Sail_%d" % seed, mats)


def ship(mats, L=172.0, seed=3):
    """Feeder container ship, moored; bow towards +Y."""
    g = Geo(); r = np.random.default_rng(seed); hull(g, L, 27, 9.5, 7, "ship", "ship", "ship_red", transom=.97, rake=.05, sheer=.30, n=34, flare=.05)
    y0 = -L * .5
    g.box(-11.5, 11.5, y0 + 9, y0 + 22, 9.6, 30, "ship_white", .5); g.box(-13.5, 13.5, y0 + 16, y0 + 22.6, 30, 33, "ship_white", .3); g.box(-13.2, 13.2, y0 + 22.4, y0 + 22.75, 31, 32.3, "screen", 0.)
    for z in np.arange(12, 29, 2.8):
        g.box(-10.5, 10.5, y0 + 21.8, y0 + 22.1, z, z + 1.0, "screen")
        for sx in (-1, 1):
            g.box(sx * 11.55 - .06, sx * 11.55 + .06, y0 + 10, y0 + 21, z, z + .9, "screen")
    g.box(-4, 4, y0 + 2, y0 + 8.4, 9.6, 27, "ship", .6); g.tube([[0, y0 + 18, 33], [0, y0 + 18, 41]], [.4, .15], "ship_white", 8)
    for i, y in enumerate(np.arange(y0 + 27, L * .5 - 34, 12.9)):
        h = r.integers(2, 6)
        for k in range(9):
            for q in range(max(1, h - (r.random() < .35))):
                x = -11.2 + k * 2.5; g.box(x, x + 2.43, y, y + 12.2, 11 + q * 2.6, 13.57 + q * 2.6, "box%d" % r.integers(0, 7))
        g.box(-12, 12, y + 12.3, y + 12.75, 9.6, 12 + 2.6 * 3, "ship_white")
    return g.mesh("MIA_Ship", mats)


def stacks(mats, w=60, d=90, seed=5):
    g = Geo(); r = np.random.default_rng(seed)
    for x in np.arange(0, w, 13.2):
        for i, y in enumerate(np.arange(0, d, 2.62)):
            if i % 7 == 6:
                continue
            for q in range(int(r.integers(1, 5))):
                g.box(x, x + 12.2, y, y + 2.44, q * 2.6, q * 2.6 + 2.57, "box%d" % r.integers(0, 7))
    return g.mesh("MIA_Stacks%d" % seed, mats)


def tower(mats, seed, floors):
    """Original beach-front apartment tower: balcony slabs over recessed glass, party fins, podium and a stepped crown. Front faces -Y, base at z = 0."""
    g = Geo(); r = np.random.default_rng(seed); kind = seed % 5; W = float(r.uniform(24, 42)); D = float(r.uniform(16, 22)); fh = 3.25; wall = ("tower_white", "tower_white", "tower_sand", "tower_white", "tower_coral")[seed % 5]
    glass = "tower_blue" if seed % 3 == 0 else "tower_glass"; x = np.linspace(-1, 1, 15)

    def plan(k, grow):
        """Closed outline; the front is bowed, waved, straight or stepped."""
        w = W * k / 2 + grow; d = D * k / 2 + grow; bow = {0: 5. * (1 - x ** 2), 1: 1.8 * np.sin(x * 5.2 + 1), 2: 0 * x, 3: 3.2 * (np.abs(x) < .42), 4: 3.5 * x ** 2}[kind]
        return np.r_[np.c_[x * w, -d - bow * (1 if grow else .86)], np.c_[x[::-1] * w, d + 0 * x + (1.6 if kind == 0 else 0) * (1 - x ** 2)]]

    def prism(P, z0, z1, mat, cap=True):
        g.grid(np.stack([np.c_[P, np.full(len(P), z)] for z in (z0, z1)]), mat, True)
        for z, f in ((z1, tuple(range(len(P)))), (z0, tuple(range(len(P)))[::-1])) if cap else ():
            g.add(np.c_[P, np.full(len(P), z)], [f], mat)
    prism(plan(1.35, 0), 0, 9.5, wall); prism(plan(1.36, .3), 9.5, 10.6, "tower_white"); set1, set2 = int(floors * r.uniform(.72, .86)), int(floors * r.uniform(.9, .96))
    for i in range(floors):
        k = 1. if i < set1 else .82 if i < set2 else .62; z = 10.6 + i * fh; core = plan(k, -.2)
        prism(core, z + .24, z + fh, glass, False); prism(plan(k, 1.35 if i % 9 else .5), z, z + .24, wall)
        if i % 9:                                                 # solid part of the balcony fronts, broken into flats
            P = plan(k, 1.3); n = 15
            for a in range(0, n - 1, 2):
                q = P[[a, a + 1]]; g.add([[*q[0], z + .24], [*q[1], z + .24], [*q[1], z + 1.2], [*q[0], z + 1.2]], [(0, 1, 2, 3)], wall if (a // 2 + seed) % 3 else "tower_shade")
        for j in (0, 5, 9, 14):
            q = plan(k, .0)[j]; g.box(q[0] - .16, q[0] + .16, q[1] - 1.1, q[1] + .5, z + .24, z + fh, wall)
        if kind in (2, 3):
            for sx in (-1, 1):
                g.box(sx * W * k / 2 - .5, sx * W * k / 2 + .5, -D * k * .34, D * k * .34, z, z + fh, wall)
    z = 10.6 + floors * fh; prism(plan(.62, .9), z, z + .5, wall); g.box(-W * .2, W * .2, -D * .16, D * .2, z + .5, z + 5.2, "tower_white", .3); g.box(-W * .12, W * .16, -D * .1, D * .1, z + 5.2, z + 8.0, "tower_shade", .2)
    if kind in (0, 3):
        g.tube([[W * .05, 0, z + 8], [W * .05, 0, z + 21]], [.35, .08], "galv", 8)
    return g.mesh("MIA_Tower%d" % seed, mats)


def bench(mats):
    """Slatted hardwood seat on cast concrete ends; faces +Y."""
    g = Geo()
    for x in (-.72, .72):
        g.box(x - .06, x + .06, -.26, .26, 0, .40, "concrete", .02); g.tube([[x, -.24, .38], [x, -.30, .62], [x, -.36, .86]], .028, "galv", 8)
    for i in range(5):
        g.box(-.95, .95, -.24 + i * .1, -.155 + i * .1, .40, .438, "teak", .008)
    for i in range(3):
        g.box(-.95, .95, -.315 - i * .03, -.28 - i * .03, .53 + i * .115, .62 + i * .115, "teak", .008)
    return g.mesh("MIA_Bench", mats)


def litter_bin(mats):
    g = Geo(); a = np.linspace(0, 1, 6); g.tube(np.c_[0 * a, 0 * a, .06 + .82 * a], [.23, .25, .255, .255, .25, .24], "canvas", 20); g.tube([[0, 0, .88], [0, 0, .93], [0, 0, 1.0]], [.27, .27, .2], "galv", 20)
    for k in range(20):
        t = k / 20 * math.tau; g.box(.262 * math.cos(t) - .012, .262 * math.cos(t) + .012, .262 * math.sin(t) - .012, .262 * math.sin(t) + .012, .08, .86, "galv")
    return g.mesh("MIA_Bin", mats)


def path_light(mats):
    g = Geo(); g.tube([[0, 0, -.1], [0, 0, .78]], .075, "galv", 14); g.tube([[0, 0, .78], [0, 0, .90]], .06, "lens", 14); g.tube([[0, 0, .90], [0, 0, .955]], [.082, .07], "galv", 14)
    return g.mesh("MIA_PathLight", mats)


def lamp_post(mats, h=11.0, arms=(1, -1)):
    g = Geo(); g.box(-.24, .24, -.24, .24, -.2, .55, "concrete", .05); g.tube([[0, 0, .5], [0, 0, h * .6], [0, 0, h]], [.115, .09, .06], "galv", 12)
    for s in arms:
        g.tube([[0, 0, h - .5]] + [[s * 2.4 * t, 0, h - .5 + 1.0 * math.sin(t * 1.45)] for t in (.15, .4, .7, 1)], [.045, .045, .042, .038, .034], "galv", 8)
        x = s * 2.75; z = h + .46; g.box(x - .36, x + .36, -.15, .15, z, z + .12, "galv", .05); g.box(x - .28, x + .28, -.11, .11, z - .025, z + .01, "lens")
    return g.mesh("MIA_Lamp%d" % len(arms), mats)
