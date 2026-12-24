"""An unbranded 11 m Nordic coastal fishing boat (origin amidships on the waterline, bow +Y). Used at 50 m and more from the camera."""
import math
import bpy
import numpy as np
from mathutils import Vector
import dress


def _hull(inset=0.):
    y = np.linspace(-5.2, 5.9, 61); t = np.linspace(0, 1, 17); f = np.clip((y - .4) / 5.5, 0, 1); a = np.clip((-y - 2.) / 3.2, 0, 1)
    beam = 1.95 * (1 - f ** 2.6) * (1 - .24 * a ** 2) + .02; sheer = 1.05 + .95 * f ** 2 + .22 * a ** 2; keel = -1.0 + .9 * f ** 5 + .5 * a ** 3
    T, Y = np.meshgrid(t, y); B, S, K, F = (np.repeat(q[:, None], 17, 1) for q in (beam, sheer, keel, f))
    p = 2.6 - 1.2 * F; X = (B - inset) * (1 - T ** p) ** (1 / (1.7 + .5 * F)) * (1 + .10 * F * (1 - T)); X = np.maximum(X, .015); Z = S + (K - S) * T; YY = Y + .55 * F ** 3 * (1 - T) - .1 * T * (Y < -5)
    return X, YY, Z


def _mesh(name, parts, mats):
    V, F, M, n = [], [], [], 0
    for v, f, m in parts:
        V += [tuple(map(float, p)) for p in v]; F += [tuple(int(i) + n for i in q) for q in f]; M += [m] * len(f); n += len(v)
    me = bpy.data.meshes.new(name); me.from_pydata(V, [], F); [me.materials.append(m) for m in mats]; me.polygons.foreach_set("material_index", M); me.validate(); me.update(); return me


def _grid(X, Y, Z, flip=False):
    a, b = X.shape; i, j = np.meshgrid(np.arange(a - 1), np.arange(b - 1), indexing="ij"); k = (i * b + j).ravel(); q = np.c_[k, k + b, k + b + 1, k + 1]
    return np.c_[X.ravel(), Y.ravel(), Z.ravel()], (q[:, ::-1] if flip else q)


def _box(x0, x1, y0, y1, z0, z1, rake=0., taper=0., c=.05):
    """Chamfered box; rake moves the top of the front face aft."""
    out = []
    for z, k in ((z0, 0), (z1 - c, 1), (z1, 1)):
        d = c if z == z1 else 0; s = taper * (z - z0) / (z1 - z0); fy = y1 - rake * (z - z0) / (z1 - z0) - d
        a, b, e, g = x0 + s + d, x1 - s - d, y0 + d, fy; out += [(a + c, e, z), (b - c, e, z), (b, e + c, z), (b, g - c, z), (b - c, g, z), (a + c, g, z), (a, g - c, z), (a, e + c, z)]
    f = [(r * 8 + i, r * 8 + (i + 1) % 8, r * 8 + 8 + (i + 1) % 8, r * 8 + 8 + i) for r in range(2) for i in range(8)] + [tuple(range(16, 24))]
    return np.array(out), f


def _materials(gain):
    m = dress.mat
    return [m("NOR_BoatWhite", (.62, .63, .61), .38, noise=.12), m("NOR_BoatBlue", (.016, .045, .10), .35, noise=.2), m("NOR_BoatRed", (.20, .022, .014), .6), m("NOR_BoatDeck", (.10, .075, .05), .8, noise=.5),
            m("NOR_BoatDark", (.02, .021, .022), .5), m("NOR_BoatWindow", (1., .66, .36), .2, emit=5. * gain), m("NOR_Galv", (.36, .37, .38), .45, .9), m("NOR_BoatPane", (.012, .015, .018), .06)]


def mesh(gain=1., lit=True):
    name = "NOR_Boat" + ("" if lit else "Moored")
    if name in bpy.data.meshes:
        return bpy.data.meshes[name]
    P = []; X, Y, Z = _hull(); k = 11                                    # rows of the planking down to the red bottom paint
    for sx in (1, -1):
        for a, b, m in ((0, 3, 0), (2, k, 1), (k - 1, 17, 2)):
            v, f = _grid(sx * X[:, a:b], Y[:, a:b], Z[:, a:b], sx < 0); P.append((v, f, m))
        Xi, Yi, Zi = _hull(.09); v, f = _grid(sx * Xi[:, :6], Yi[:, :6], Zi[:, :6], sx > 0); P.append((v, f, 0))
        cap = np.stack([X[:, 0] + .05, X[:, 0] + .05, Xi[:, 0] - .04, Xi[:, 0] - .04], 1); cz = np.stack([Z[:, 0] - .03, Z[:, 0] + .06, Z[:, 0] + .06, Z[:, 0] - .03], 1); v, f = _grid(sx * cap, np.repeat(Y[:, :1], 4, 1), cz, sx > 0); P.append((v, f, 3))
    n = len(X); dk = np.linspace(-1, 1, 9)[None] * (X[:, 5:6] - .05); v, f = _grid(dk, np.repeat(Y[:, 5:6], 9, 1), np.repeat(Z[:, 5:6] * 0 + .42 + .5 * np.clip((Y[:, 5:6] - 1) / 5, 0, 1) ** 2, 9, 1)); P.append((v, f, 3))
    tr = np.r_[np.c_[X[0], Y[0], Z[0]], np.c_[-X[0], Y[0], Z[0]][::-1]]; P.append((tr, [tuple(range(len(tr)))], 0))
    P.append((*_box(-1.12, 1.12, -3.3, -.7, .4, 2.75, .22, .06), 0)); P.append((*_box(-1.28, 1.28, -3.55, -.55, 2.75, 2.87), 0)); P.append((*_box(-.9, .9, .9, 2.5, .4, .95), 0)); P.append((*_box(-.45, .45, -4.5, -3.9, .4, 1.1), 1))
    w = 5 if lit else 7
    for x in (-.72, 0, .72):
        P.append((*_box(x - .29, x + .29, -.84, -.775 + .0, 1.78, 2.42, .055), w))
    for s in (-1, 1):
        for y in (-2.75, -1.95, -1.25):
            a, f = _box(-.03, .03, y - .27, y + .27, 1.8, 2.42); P.append((a + [s * 1.085, 0, 0], f, w))
    B = dress.Beams(); b = lambda *q: B.add(*q)
    b((0, -2.2, 2.8), (0, -2.3, 7.2), .13); b((0, -2.25, 5.9), (0, -4.9, 4.4), .08); b((0, -2.2, 4.3), (0, 3.2, 5.4), .10); b((0, 5.7, 2.1), (0, -2.3, 7.1), .022); b((0, -4.9, 1.4), (0, -2.3, 7.1), .022); b((-.75, -2.3, 5.6), (.75, -2.3, 5.6), .06)
    b((-1.7, -4.6, 1.2), (-1.7, -4.6, 3.2), .09); b((1.7, -4.6, 1.2), (1.7, -4.6, 3.2), .09); b((-1.7, -4.6, 3.2), (1.7, -4.6, 3.2), .09); b((.62, -3.0, 2.8), (.62, -3.05, 3.9), .16); b((-.6, -1.5, 2.85), (-.6, -1.5, 3.3), .05); b((-1.1, -1.5, 3.33), (-.1, -1.5, 3.33), .14, .07)
    for i in range(0, n - 14, 6):                                         # bow rail
        if Y[i, 0] > 1.4:
            for s in (-1, 1):
                b((s * X[i, 0], Y[i, 0], Z[i, 0]), (s * X[i, 0], Y[i, 0], Z[i, 0] + .62), .035); b((s * X[i, 0], Y[i, 0], Z[i, 0] + .62), (s * X[i + 6, 0], Y[i + 6, 0], Z[i + 6, 0] + .62), .035)
    P.append((B.V, B.F, 6)); r = np.random.default_rng(3)
    for i in range(5):                                                    # fish tubs and a coil on deck
        x, y = r.uniform(-.8, .8), r.uniform(-.1, .8) + (2.8 if i > 2 else 0); P.append((*_box(x - .32, x + .32, y - .24, y + .24, .45, .82), (0, 1, 4)[i % 3]))
    me = _mesh(name, P, _materials(gain)); me.polygons.foreach_set("use_smooth", [p.material_index in (1, 2) for p in me.polygons]); return me


class Boat:
    def __init__(self, col, name, gain=1., lit=True, scale=1.):
        self.root = bpy.data.objects.new("NOR_Boat_" + name, None); col.objects.link(self.root); self.root.scale = (scale,) * 3; self.obs = []; self.lights = []
        o = bpy.data.objects.new("NOR_BoatBody_" + name, mesh(gain, lit)); col.objects.link(o); o.parent = self.root; self.obs.append(o)
        if not lit:
            return
        import bmesh
        for n, p, c, r, e in (("R", (-1.25, -1.0, 3.05), (1., .03, .01), .07, 60), ("G", (1.25, -1.0, 3.05), (.02, 1., .25), .07, 40), ("Mast", (0, -2.24, 7.25), (1., .9, .72), .09, 120)):
            me = bpy.data.meshes.new("NOR_Nav" + n); bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=10, v_segments=6, radius=r); bm.to_mesh(me); bm.free(); me.materials.append(dress.mat("NOR_Nav" + n, c, .4, emit=e * gain))
            o = bpy.data.objects.new("NOR_Nav" + n, me); col.objects.link(o); o.parent, o.location = self.root, p; self.obs.append(o)
        for p, w, rx in (((0, -2.6, 5.4), 420, -.35), ((0, -1.6, 4.1), 200, .55)):      # deck lights: they show the boat and lay the long streak on the sea
            l = bpy.data.lights.new("NOR_BoatWork", "SPOT"); l.energy, l.color, l.spot_size, l.spot_blend, l.shadow_soft_size = w * gain, (1., .82, .58), 2.3, .9, .10
            o = bpy.data.objects.new("NOR_BoatWork", l); col.objects.link(o); o.parent, o.location, o.rotation_euler = self.root, p, (rx, 0, 0); o.visible_camera = False; self.lights.append(o)

    def place(self, p, yaw):
        self.root.location, self.root.rotation_euler = p, (0, 0, yaw)

    def show(self, on):
        for o in (*self.obs, *self.lights):
            o.hide_render = not on
