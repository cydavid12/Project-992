"""Showpieces in open land: fountains, sandstorm, camels, reindeer, lava, geyser, calving glacier, ice cave."""
import math

import bpy
import numpy as np

import showpieces_core as K
import showpieces_fx as F
from showpieces_core import pose as TR, smooth, window


def ember_mat():
    m, n = F.new("SHOW_P_ember")
    if n:
        n.out(n("Emission", Color=F.geo(n, "glow", "Color"), Strength=1.)); m.cycles.emission_sampling = "NONE"; m["p992_nohaze"] = True
    return m


class Spray:
    """Pre-planned drops: birth, start, velocity, life, size. at(t) gives those in the air (above `floor`)."""

    def __init__(self, b, P, U, life, r, k=.12, wind=(0, 0, 0), floor=0., grow=0.):
        self.b, self.P, self.U, self.L, self.r, self.k, self.wind, self.floor, self.grow = b, P, U, life, r, k, wind, floor, grow

    def at(self, t):
        a = t - self.b; k = (a > 0) & (a < self.L); p, v = K.fly(self.P[k], self.U[k], a[k], self.wind, self.k); u = a[k]; on = p[:, 2] > self.floor; return p[on], v[on], (self.r[k] * (1 + self.grow * u))[on], u[on], np.nonzero(k)[0][on]


# ================================================================================================ Dubai
class FountainShow(F.Event):
    """Jets in a lake, lit from below. Fans, a crossing pair of arcs, one tall finale; all water is down again at the end."""
    T, space, view, rest = 20., (-75, 75, -40, 40, 80), 380., "nothing"

    def build(self, tall=68., rate=150):
        g = K.rng(self.seed, 1); J = []
        for i in range(44):
            a = 2 * math.pi * i / 44; J.append((30 * math.cos(a), 15 * math.sin(a), 0, a))
        for i in range(22):
            a = 2 * math.pi * i / 22; J.append((13 * math.cos(a), 6.5 * math.sin(a), 1, a))
        for i in range(56):
            x = -72 + 144 * i / 55; J.append((x, 24 - .0058 * x * x, 2, x))
        J.append((0, 0, 3, 0)); B, P, U, L, R = [], [], [], [], []
        for x, y, k, a in J:
            n = int(rate * 13.6 * (26 if k == 3 else 1.6)); b = np.sort(g.uniform(.6, 14.2, n)); lean = np.zeros((n, 2))
            if k == 0:
                h = 17 * window(b, .8, 2.4, 5., 6.2) * (.75 + .25 * np.sin(b * 2.2 + 3 * a)) + 25 * window(b, 8.2, 9.4, 12.2, 13.6) * (.6 + .4 * np.sin(b * 3. - 2 * a)); lean = np.outer(.16 + .16 * np.sin(b * 1.5), [math.cos(a), .5 * math.sin(a)]) * 14
            elif k == 1:
                h = 27 * window(b, 3., 4.4, 7.2, 8.4) + 38 * window(b, 9.4, 10.4, 12.4, 13.8); lean = np.outer(np.full(n, -.6), [math.cos(a), math.sin(a)])
            elif k == 2:
                h = 21 * window(b, 4.6, 5.8, 13., 14.1) * np.clip(np.sin(b * 1.9 - abs(a) * .055) * 1.15 + .15, 0, 1); lean = np.stack([np.sin(b * 1.1 + a * .03) * 5.2, np.zeros(n)], -1)
            else:
                h = tall * window(b, 9.3, 10.1, 11.1, 11.5)
            on = h > .8; b, h, lean = b[on], h[on], lean[on]; n = len(b); v = np.sqrt(2 * K.G * h) * (1.10 if k < 3 else 1.24) * g.normal(1, .018, n); s = .016 if k < 3 else .026; B.append(b); P.append(np.tile([x, y, .1], (n, 1)) + g.normal(0, .05, (n, 3))); U.append(np.column_stack([lean + g.normal(0, 1, (n, 2)) * v[:, None] * s, v])); L.append(np.full(n, 9.)); R.append(g.uniform(.035, .085, n) * (1.35 if k == 3 else 1))
        self.sp = Spray(*(np.concatenate(q) for q in (B, P, U, L, R)), k=.09, wind=(1.8, .3, 0), floor=.05, grow=.16); self.pt = F.Points("fountain", F.water_mat("fountain", glow=True), self.root, self.col); xy = np.array([(q[0], q[1]) for q in J]); q = g.integers(0, len(self.sp.b), 260); q = q[np.argsort(self.sp.b[q])]; u = np.minimum(self.sp.U[q, 2] / K.G * .8, 3.); p, v = K.fly(self.sp.P[q], self.sp.U[q], u, (1.8, .3, 0), .09); self.mist = F.Volume("fountain_mist", K.Billow(lambda t, f=K.Trail(self.sp.b[q] + u, p, v * .2, 1.4, 1.5, .05, 5., (2.2, .4, 0), .8, -.9, thin=1.3): (lambda A: (*A, A[2] * np.exp(-A[0][:, 2] / 16)))(f(t)), 9., .9, .7, floor=.2, voxel=.7, limit=1.2e6), F.volume_mat("fountain_mist", (.95, .95, .95), 1., .4, (1., .80, .52), .55 * self.gain), self.root, self.col)
        d = K.Mesh(); [d.cyl((x, y, -.02), (x, y, .06), .22, .22, "L", 12) for x, y in xy]; self.pads = F.mesh_ob("fountain_pads", d, dict(L=F.light_mat("FountainPad", (1., .82, .55), (.2, .2, .2), 9.)), self.root, self.col); self.la = [F.lamp(f"fountain{i}", "POINT", self.root, self.col, (1., .80, .52), 2.5, 0, (x, 0, 3.)) for i, x in enumerate((-45, -15, 15, 45))]

    def at(self, t):
        p, v, r, a, i = self.sp.at(t); z = p[:, 2]; c = np.array([1., .80, .52]) * (.55 * np.exp(-z / 15) + .10 * np.exp(-z / 60) + .5 * np.exp(-z / 1.6))[:, None] * self.gain; self.pt.set(p, r, c); self.mist.pose(t, self.frame); e = float(window(t, .3, 1.4, 14., 18.)); self.lit(self.pads, e * self.gain); n = min(len(p) / 60000., 1.)
        self.pads.hide_render = e < .002
        for o in self.la:
            o.data.energy = 5200 * n * e * self.gain


class SandstormWall(F.Event):
    """Dust front 6 to 7 km wide and up to 800 m high, several kilometres off, rolling towards the viewer at 14 m/s."""
    T, space, view, rest = 20., (-3800, 3800, -300, 900, 850), 6500., "nothing; use hold=True to keep it for the whole clip"

    def build(self, width=7000., height=640., speed=14., hold=False, color=(.93, .77, .57)):
        self.hold = hold; g = K.rng(self.seed, 2); n = 520; x = np.linspace(-width / 2, width / 2, 46); prof = height * (.62 + .38 * np.interp(x, x, np.convolve(g.normal(0, 1, 46), np.ones(5) / 5, "same") * .7 + .5)) * np.clip(1.15 - (np.abs(x) / (width / 2)) ** 4, .12, 1); P, R, W = [], [], []
        for i in range(n):
            a = g.uniform(-width / 2, width / 2); h = np.interp(a, x, prof); r = g.uniform(120, 265) * (h / height + .35) / 1.35; z = g.uniform(0, 1) ** .8 * max(h - r * .8, 20); y = 260 * (1 - (1 - z / max(h, 1)) ** 2) * 1.2 + g.uniform(0, 260); P.append((a, y, z)); R.append(r); W.append(g.uniform(.7, 1.2))
        self.P, self.R, self.W = np.array(P), np.array(R), np.array(W); self.ph = g.uniform(0, 6.28, n); self.speed = speed; self.v = F.Volume("sandstorm", K.Billow(self.puffs, 260., .28, .50, floor=0., voxel=19., limit=2.6e6, flow=lambda t: np.array([4. * t, -speed * t, 7. * t])), F.volume_mat("sandstorm", color, .016, .55), self.root, self.col)

    def puffs(self, t):
        q = t / 9.; P = self.P + np.array([0, -self.speed * t, 0]); P = P + np.stack([22 * np.sin(q + self.ph), 16 * np.cos(q * 1.2 + self.ph), 20 * np.sin(q * .9 + self.ph)], -1); e = 1. if self.hold else float(window(t, 0, 6., 14., 20.)); return P, self.R, self.W * e

    def at(self, t):
        self.v.pose(t, self.frame)


# ================================================================================================ four-legged animals
CAMEL = dict(name="camel", scale=1., speed=1.15, period=2.0, duty=.62, phase=(0., .52, .06, .58), hip=(-.62, .19, 1.28), sho=(.55, .20, 1.30), seg=((.62, .66), (.66, .62)), leg_r=((.15, .075, .05), (.14, .065, .05)), foot=(.10, .13, .05),
             body=[((0, -.92, 1.42), (.10, .16)), ((0, -.70, 1.42), (.27, .33)), ((0, -.2, 1.40), (.35, .40)), ((0, .3, 1.36), (.34, .42)), ((0, .68, 1.38), (.24, .32)), ((0, .88, 1.42), (.12, .18))], hump=((0, -.12, 1.86), (.21, .42, .36)),
             neck=[((0, .66, 1.38), (.17, .24)), ((0, 1.02, 1.22), (.125, .19)), ((0, 1.32, 1.36), (.10, .145)), ((0, 1.46, 1.70), (.088, .115)), ((0, 1.50, 2.02), (.085, .10))], head=[((0, 1.40, 2.10), (.07, .08)), ((0, 1.54, 2.12), (.105, .125)), ((0, 1.72, 2.08), (.08, .095)), ((0, 1.92, 2.00), (.065, .07)), ((0, 2.0, 1.97), (.03, .035))], ears=((.09, 1.46, 2.22), .07), tail=[(0, -.95, 1.42), (0, -1.04, 1.15), (0, -1.03, .88)], coat=((.40, .27, .155), (.30, .19, .10)), bob=.035)
REINDEER = dict(name="reindeer", scale=1., speed=1.0, period=1.18, duty=.64, phase=(0., .5, .27, .77), hip=(-.50, .13, .80), sho=(.38, .13, .74), seg=((.40, .46), (.37, .40)), leg_r=((.115, .05, .028), (.095, .042, .027)), foot=(.045, .065, .045),
                body=[((0, -.70, .94), (.07, .10)), ((0, -.55, .94), (.19, .22)), ((0, -.1, .90), (.225, .27)), ((0, .3, .89), (.21, .27)), ((0, .55, .93), (.13, .19))], hump=((0, .30, 1.06), (.12, .24, .13)),
                neck=[((0, .45, .92), (.13, .20)), ((0, .68, 1.0), (.105, .18)), ((0, .88, 1.16), (.085, .13))], head=[((0, .80, 1.22), (.06, .07)), ((0, .92, 1.24), (.078, .092)), ((0, 1.08, 1.18), (.058, .066)), ((0, 1.24, 1.10), (.045, .048)), ((0, 1.28, 1.08), (.02, .02))], ears=((.08, .84, 1.31), .075), tail=[(0, -.68, .98), (0, -.75, .90), (0, -.75, .84)], coat=((.15, .115, .09), (.50, .47, .43)), bob=.014)


class Herd(F.Event):
    """Animals walking along +X of the local frame, one behind another, feet planted on `ground(x, y)`, y following `line(x)` (local metres)."""
    spec, count, gap = CAMEL, 5, 4.2; T, space, view = 20., (-30, 30, -3, 3, 3), 170.; rest = "animals enter and leave over the ends of `span`, or stay in view (hold): cut when hidden"

    def build(self, ground=None, span=(-14., 14.), count=None, start=None, load=True, line=None):
        s = self.spec; self.line = line or (lambda x: 0.); self.g = ground or (lambda x, y: 0. * np.asarray(x)); self.n = count or self.count; r = K.rng(self.seed, 3); self.x0 = np.array([(start if start is not None else 2.) - i * self.gap * r.uniform(.85, 1.25) for i in range(self.n)]); self.y0 = r.uniform(-.45, .45, self.n); self.k = r.uniform(.92, 1.06, self.n); self.ph = r.uniform(0, 1, self.n); nm = s["name"]
        c0, c1 = s["coat"]; m, n = F.new("SHOW_Coat_" + nm)
        if n:
            p = n("TexCoord", _out="Object"); z = n("SeparateXYZ", _out="Z", Vector=p); a = n("TexNoise", Vector=p, Scale=3.5, Detail=6.); b = n("TexNoise", Vector=n("VectorMath", _set=dict(operation="MULTIPLY"), i0=p, i1=(70., 20., 14.)), Scale=1., Detail=3.); tone = n.attr("tone"); y = n("SeparateXYZ", _out="Y", Vector=p); mask = n.ramp(n.m("ADD", y, n.m("MULTIPLY", a, .3)), .55, .85) if nm == "reindeer" else n.ramp(a, .4, .7); n.out(n("BsdfPrincipled", Base_Color=n.mix(mask, n.mix(tone, c0, tuple(q * 1.45 for q in c0)), c1), Roughness=.92, Sheen_Weight=.35, Sheen_Roughness=.5, Normal=n("Bump", Strength=.7, Distance=.02, Height=b)))
        mats = dict(Coat=m, Horn=F.surface("Horn", (.23, .17, .11), .6), Hoof=F.surface("Hoof", (.03, .027, .025), .5), Cloth=F.surface("SaddleCloth", (.24, .035, .03), .9, 0, .4, 9., .5, .4), Cloth2=F.surface("SaddlePack", (.34, .27, .17), .9, 0, .4, 7., .5)); B = K.Mesh()
        for q, u in ((s["body"], (0, 0, 1)), (s["neck"], (0, 0, 1)), (s["head"], (0, 0, 1))):
            B.tube([v[0] for v in q], [v[1] for v in q], "Coat", 22, up=u)
        B.ball(s["hump"][0], s["hump"][1], "Coat", 20)
        for sx in (-1, 1):
            hx, hy = s["hip"], s["sho"]; B.ball((sx * hx[1] * .95, hx[0] + .02, hx[2] + .06), (hx[1] * .62, .25 * hx[2] / 1.0 * .9, .24 * hx[2]), "Coat", 16); B.ball((sx * hy[1] * .95, hy[0], hy[2] + .04), (hy[1] * .55, .17 * hy[2], .24 * hy[2]), "Coat", 16)
        body = F.mesh_ob(nm + "_src", B, mats, None, self.col); v = .028 if nm == "camel" else .02; a = body.modifiers.new("fuse", "REMESH"); a.mode = "VOXEL"; a.voxel_size = v; a.use_smooth_shade = True; b = body.modifiers.new("soft", "SMOOTH"); b.factor = .5; b.iterations = 7; dg = bpy.context.evaluated_depsgraph_get(); me = bpy.data.meshes.new_from_object(body.evaluated_get(dg)); bpy.data.objects.remove(body); E = K.Mesh(); e, er = s["ears"]
        for sx in (-1, 1):
            E.tube([(sx * e[0] * .8, e[1], e[2] - .05), (sx * (e[0] + er * .5), e[1] - .03, e[2]), (sx * (e[0] + er), e[1] - .05, e[2] + er * .4)], [(.02, .015), (.035, .018), (.008, .005)], "Coat", 8)
            if nm == "reindeer":                             # antlers: beam sweeping back and up, then forward, with tines
                A = np.array([(.05, .86, 1.30), (.13, .72, 1.45), (.24, .60, 1.66), (.30, .62, 1.88), (.27, .76, 2.05)]) * [sx, 1, 1]; E.tube(A, [.019, .017, .015, .012, .005], "Horn", 8); [E.tube([A[i], (A[i] + np.array(q) * [sx * .5, .5, .5] * 1.1), A[i] + np.array(q) * [sx, 1, 1]], [.012, .010, .004], "Horn", 7) for i, q in ((0, (.03, .26, .05)), (1, (.02, .24, .14)), (3, (.05, -.16, .12)), (3, (.0, .20, .10)), (4, (-.03, .02, .16)))]
        E.tube(s["tail"], [.035, .025, .04], "Coat", 8)
        if nm == "camel" and load:
            E.tube([(0, y, 1.60) for y in (-.50, -.48, .22, .24)], [(.34, .30), (.375, .34), (.375, .34), (.34, .30)], "Cloth", 24, power=2.4); [E.box((sx * .42, -.12, 1.42), (.20, .52, .40), "Cloth2", .07) for sx in (-1, 1)]
        ex = F.mesh_ob(nm + "_extra", E, mats, None, self.col); self.an = []; seg = []
        for j, ((l1, l2), (r0, r1, r2)) in enumerate(zip(s["seg"], s["leg_r"])):
            for k, (l, ra, rb) in enumerate(((l1, r0, r1), (l2, r1 * 1.05, r2))):
                q = K.Mesh(); q.tube([(0, 0, .05), (0, 0, 0), (0, 0, -l * .35), (0, 0, -l * .8), (0, 0, -l), (0, 0, -l - .03)], [ra * .6, ra, ra * .8, rb * .95, rb * 1.12, rb * .8], "Coat", 14, up=(0, 1, 0)); seg.append(F.mesh_ob(f"{nm}_seg{j}{k}", q, mats, None, self.col).data)
        q = K.Mesh(); fx, fy, fz = s["foot"]; q.tube([(0, 0, 0), (0, .01, fz * .4), (0, 0, fz * 1.4), (0, -.01, fz * 2)], [(fx, fy), (fx * 1.05, fy), (fx * .7, fy * .6), (fx * .4, fx * .4)], "Coat" if nm == "camel" else "Hoof", 14, up=(0, 1, 0)); foot = F.mesh_ob(nm + "_foot", q, mats, None, self.col).data; keep = ex.data
        for o in list(bpy.data.objects):
            if o.name.startswith("SHOW_" + nm + "_"):
                bpy.data.objects.remove(o)
        for i in range(self.n):
            o = F.X.obj(f"SHOW_{nm}{i}", me, self.root, self.col); o["tone"] = float(r.random()); x = F.X.obj(f"SHOW_{nm}{i}x", keep, o, self.col); x["tone"] = o["tone"]; L = []
            for j in range(4):
                h = j // 2; w = [F.X.obj(f"SHOW_{nm}{i}l{j}{k}", d, self.root, self.col) for k, d in enumerate((seg[2 * h], seg[2 * h + 1], foot))]; [w_.__setitem__("tone", o["tone"]) for w_ in w]; L.append(w)
            self.an.append((o, L))

    def at(self, t):
        s = self.spec; per, duty = s["period"], s["duty"]; stride = s["speed"] * per
        for i, (o, L) in enumerate(self.an):
            sc = self.k[i]; x = self.x0[i] + s["speed"] * t; y = self.y0[i] + .12 * math.sin(x * .3 + i) + float(self.line(x)); T = t / per + self.ph[i]; gz = lambda u, w=y: float(self.g(u, w)); z = .5 * (gz(x + .6) + gz(x - .6)); pit = math.atan2(gz(x + .6) - gz(x - .6), 1.2); bob = s["bob"] * math.sin(4 * math.pi * T); B = TR((x, y, z + bob - .04), (pit * .8 + .018 * math.sin(4 * math.pi * T + 1), .025 * math.sin(2 * math.pi * T), -math.pi / 2)); S = np.diag([sc, sc, sc, 1.]); BS = B @ S; self.put(o, BS)
            for j in range(4):                                # hind L, hind R, fore L, fore R
                h = j // 2; sx = -1 if j % 2 == 0 else 1; q = s["hip"] if h == 0 else s["sho"]; top = (BS @ np.array([sx * q[1], q[0], q[2], 1.]))[:3]; u = (T + s["phase"][j]) % 1.; hx = x + q[0] * sc; f0 = stride * duty / 2
                if u < duty:
                    fx, lift, roll = hx + f0 - stride * u, 0., 0.
                else:
                    w = (u - duty) / (1 - duty); fx = hx - f0 + 2 * f0 * float(smooth(0, 1, w)); lift = .15 * q[2] * math.sin(math.pi * w) ** 1.2; roll = .7 * math.sin(math.pi * w)
                fy = y - sx * q[1] * .8 * sc; ft = np.array([fx, fy, gz(fx, fy) + lift]); l1, l2 = (v * sc for v in s["seg"][h]); ank = ft + [0, 0, .06 * sc]; d = ank - top; D = min(np.linalg.norm(d), (l1 + l2) * .999); e = d / np.linalg.norm(d); a = (l1 * l1 - l2 * l2 + D * D) / (2 * D); b = math.sqrt(max(l1 * l1 - a * a, 0)); n = np.array([-e[2], 0, e[0]]); n = n / np.linalg.norm(n) * (1 if h == 1 else -1) * (1 if -e[2] > 0 else -1); kn = top + e * a + n * b; en = top + e * D
                for ob, A, C in ((L[j][0], top, kn), (L[j][1], kn, en)):
                    z_ = (A - C) / np.linalg.norm(A - C); X_ = np.array([0., -1., 0.]); Y_ = np.cross(z_, X_); Y_ /= np.linalg.norm(Y_); X_ = np.cross(Y_, z_); M = np.eye(4); M[:3, 0], M[:3, 1], M[:3, 2], M[:3, 3] = X_ * sc, Y_ * sc, z_ * sc, A; self.put(ob, M)
                self.put(L[j][2], TR(ft, (-roll, 0, -math.pi / 2)) @ S)


class Camels(Herd):
    pass


class Reindeer(Herd):
    spec, count, gap = REINDEER, 9, 2.6; T, space, view = 18., (-25, 20, -4, 4, 2.2), 90.


# ================================================================================================ Iceland
class LavaFissure(F.Event):
    """Curtain of fire several kilometres off, a river of lava below it, and a plume lit from beneath. The river stays; the curtain surges."""
    T, space, view, rest = 18., (-400, 500, -1400, 300, 1200), 3200., "lava river, low spatter and thin plume"

    def build(self, length=380., tall=62., river=True, slope=.055, ground=None):
        g = K.rng(self.seed, 4); nv = 15; X_ = np.linspace(-length / 2, length / 2, nv) + g.uniform(-9, 9, nv); H = tall * g.uniform(.35, 1., nv) * (1 - (np.abs(X_) / length * 1.5) ** 2 * .6); self.X_, self.H = X_, H; B, P, U, R = [], [], [], []
        self.ground = ground or (lambda x, y: np.minimum(np.asarray(y, float), 0) * slope); self.amp = lambda t: .16 + .84 * window(t, .5, 4., 11., 17.); ph = g.uniform(0, 6.28, nv)
        for x, h, a in zip(X_, H, ph):
            n = 5200; b = g.uniform(-8, 18.5, n); z = h * self.amp(b) * (.72 + .28 * np.sin(b * 3.1 + a) * np.sin(b * 1.27 + 2 * a)); v = np.sqrt(2 * K.G * np.maximum(z, .5)) * g.beta(5, 1.6, n); B.append(b); P.append(np.column_stack([x + g.normal(0, 6., n), g.normal(0, 1.5, n), np.zeros(n)])); U.append(np.column_stack([g.normal(0, .13, n) * v, g.normal(0, .10, n) * v, v])); R.append(g.uniform(.25, .75, n))
        n = nv * 5200; self.sp = Spray(np.concatenate(B), np.concatenate(P), np.concatenate(U), np.full(n, 9.), np.concatenate(R), .03, (3., 0, 0), -1.); self.pt = F.Points("lava", ember_mat(), self.root, self.col); self.pt.ob.visible_diffuse = False
        k = np.repeat(np.arange(nv), 13); b = np.concatenate([np.linspace(-170, 17, 13) + g.uniform(-6, 6, 13) for _ in range(nv)]); m = len(b); tr = K.Trail(b, np.column_stack([X_[k], np.zeros(m), np.full(m, 25.)]), np.column_stack([np.zeros((m, 2)), np.full(m, 9.)]), 26., 8.6, .9 * (.4 + .6 * np.clip(np.vectorize(self.amp)(b), 0, 1)), 190., (7.5, 1.5, 0), .10, 3.2, power=.62, thin=1.0)
        def field(t):
            p, r, d = tr(t); w = np.exp(-p[:, 2] / 95.) * self.amp(t) * d; return p, r, d, w
        self.plume = F.Volume("lava_plume", K.Billow(field, 120., .7, .75, voxel=9., limit=2.2e6, flow=(7.5, 1.5, 5.)), F.volume_mat("lava_plume", (.42, .41, .42), .0105, .35, (1., .27, .055), .030 * self.gain), self.root, self.col); self.la = [F.lamp(f"lava{i}", "POINT", self.root, self.col, (1., .30, .07), 28., 0, (x, -20, 45)) for i, x in enumerate((-length * .33, 0, length * .33))]; self.riv = None
        if river:
            s = np.linspace(0, 1, 260); y = -1320 * s; x = 60 * np.sin(s * 7.) * (.3 + s) + 190 * s * s + 34 * np.sin(s * 19 + 1); w = 13 + 20 * s ** 1.5 + 8 * np.sin(s * 23) * s; T_ = np.gradient(np.stack([x, y], -1), axis=0); T_ /= np.linalg.norm(T_, axis=1, keepdims=True); N_ = np.stack([-T_[:, 1], T_[:, 0]], -1); q = np.linspace(-1, 1, 9); V = np.zeros((260, 9, 3)); V[..., 0] = x[:, None] + N_[:, :1] * q * w[:, None]; V[..., 1] = y[:, None] + N_[:, 1:] * q * w[:, None]; V[..., 2] = self.ground(V[..., 0], V[..., 1]) + 2.2 * (1 - q ** 4) - .4; m, n = F.new("SHOW_LavaRiver")
            if n:
                a, l = F.geo(n, "across"), F.geo(n, "along"); clk = n.attr("clock"); co = n("CombineXYZ", X=n.m("SUBTRACT", n.m("MULTIPLY", l, 1 / 26.), clk), Y=n.m("MULTIPLY", a, 1.15)); vo = n("TexVoronoi", _out="Distance", _set=dict(feature="DISTANCE_TO_EDGE"), Vector=n("VectorMath", _set=dict(operation="ADD"), i0=co, i1=n("VectorMath", _set=dict(operation="SCALE"), i0=n("TexNoise", _out="Color", Vector=co, Scale=2.2, Detail=5.), Scale=.55)), Scale=1.5); crack = n.ramp(vo, .16, .0); mid = n.ramp(n.m("ABSOLUTE", a), .95, .25); cool = n("TexNoise", Vector=n("CombineXYZ", X=n.m("MULTIPLY", l, 1 / 210.), Y=a), Scale=2.5, Detail=4.); far = n.ramp(l, 1500., 250.); h = n.m("MULTIPLY", n.m("ADD", n.m("MULTIPLY", crack, .75), n.m("MULTIPLY", n.m("MULTIPLY", mid, n.ramp(cool, .38, .62)), n.m("ADD", .25, far))), n.attr("lit")); n.out(n("AddShader", i0=n("BsdfDiffuse", Color=(.012, .011, .011)), i1=n("Emission", Color=n.mix(n.ramp(h, .1, 1.2), (1., .09, .008), (1., .42, .09)), Strength=n.m("MULTIPLY", n.m("POWER", h, 1.5), 4.2)))); m["p992_nohaze"] = True
            i = np.arange(260 * 9).reshape(260, 9); self.riv = F.X.obj("SHOW_lava_river", F.X.raw_mesh("SHOW_lava_river", V.reshape(-1, 3), np.stack([i[:-1, :-1], i[1:, :-1], i[1:, 1:], i[:-1, 1:]], -1).reshape(-1, 4), [m], smooth=True, attrs=dict(across=np.tile(q, 260), along=np.repeat(1400 * s, 9))), self.root, self.col)

    def at(self, t):
        p, v, r, a, i = self.sp.at(t); h = np.exp(-a / 3.1); c = np.stack([h ** .9, .34 * h ** 2.0, .07 * h ** 3.4], -1) * 6.5 * self.gain; self.pt.set(p, r * 1.15, c); self.plume.pose(t, self.frame); A = float(self.amp(t)) * (.93 + .07 * math.sin(t * 3.7) * math.sin(t * 1.9))
        for o in self.la:
            o.data.energy = 5.5e6 * A * self.gain
        if self.riv:
            self.riv["clock"] = t * .16; self.lit(self.riv, self.gain * (.85 + .15 * float(self.amp(t))))


class GeyserBurst(F.Event):
    """The pool heaves into a blue dome, bursts, throws a 20 m column in three pulses, and the steam drifts off."""
    T, space, view, rest = 16., (-14, 30, -12, 12, 30), 95., "still pool"

    def build(self, tall=21., wind=(3.2, .6), pool=True):
        g = K.rng(self.seed, 5); self.wind = wind; f = lambda b: np.interp(b, [1.95, 2.15, 2.7, 3.3, 3.8, 4.4, 5., 5.6, 6.4], [0, .9, 1., .55, .8, .38, .5, .2, 0]); n = 210000; b = g.uniform(1.95, 6.3, n); h = tall * f(b); on = h > .5; b, h = b[on], h[on]; n = len(b); v = np.sqrt(2 * K.G * h) * g.beta(4.5, 1.25, n) * 1.18; th = g.uniform(0, 6.283, n); cone = np.abs(g.normal(0, .085, n)) + .02; r = np.sqrt(g.random(n)) * 1.1; self.sp = Spray(b, np.column_stack([r * np.cos(th), r * np.sin(th), np.full(n, .2)]), np.column_stack([v * cone * np.cos(th), v * cone * np.sin(th), v]), np.full(n, 6.), g.gamma(2.2, .0055, n) + .007, .22, (*wind, 0), .05, .25); self.pt = F.Points("geyser", F.water_mat("geyser", (.90, .94, .97)), self.root, self.col)
        n = 260; b = np.sort(np.concatenate([g.uniform(2.05, 6.6, n - 40), g.uniform(.3, 11.5, 40)])); s = np.where((b > 1.95) & (b < 6.6), np.sqrt(np.maximum(f(b), .02)), .06); u = g.uniform(.15, 1., n); self.v = F.Volume("geyser", K.Billow(K.Trail(b, np.column_stack([g.normal(0, .5, (n, 2)), u * s * tall * .55]), np.column_stack([g.normal(0, .9, (n, 2)), 9 * s * g.uniform(.4, 1.1, n)]), .35 + .75 * s, .30 + 1.05 * s, .10 + 1.0 * s, g.uniform(3.4, 7.2, n) * (.5 + .5 * s), (*wind, 0), .9, .85, thin=.95, power=.70), 3.6, .55, .58, floor=.05, voxel=.2, limit=2.6e6, flow=lambda t: np.array([wind[0] * t, wind[1] * t, 1.8 * t])), F.volume_mat("geyser", (.985, .985, .985), 1.5, .35), self.root, self.col)
        m, q = F.new("SHOW_GeyserWater")
        if q:
            fr = q("LayerWeight", _out="Fresnel", Blend=.35); q.out(q("MixShader", Fac=q.m("ADD", .06, q.m("MULTIPLY", fr, .8)), i1=q("BsdfPrincipled", Base_Color=(.07, .36, .44), Roughness=.08, Subsurface_Weight=.6, Subsurface_Radius=(.3, 1.2, 1.4), Subsurface_Scale=.8), i2=q("BsdfGlossy", Roughness=.04, Color=(1., 1., 1.), Normal=q("Bump", Strength=.25, Distance=.05, Height=q("TexNoise", Vector=q("TexCoord", _out="Object"), Scale=2.5, Detail=4.)))))
        a = np.linspace(0, 2 * np.pi, 49); self.rr = np.linspace(0, 1, 18); self.aa = a; i = np.arange(18 * 49).reshape(18, 49); self.dome = F.X.obj("SHOW_geyser_dome", F.X.raw_mesh("SHOW_geyser_dome", self.surf(0), np.stack([i[:-1, :-1], i[1:, :-1], i[1:, 1:], i[:-1, 1:]], -1).reshape(-1, 4), [m], smooth=True), self.root, self.col)
        if pool:                                             # sinter terrace: low rings, pale and wet
            R_ = np.concatenate([np.linspace(1.75, 2.2, 5), np.linspace(2.5, 15, 34)]); N = K.noise3(48, 9); A, Q = np.meshgrid(a, R_); X_, Y_ = Q * np.cos(A), Q * np.sin(A); nz = N[(X_ * 2.2).astype(int) % 48, (Y_ * 2.2).astype(int) % 48, 3]; Z_ = np.where(Q < 2.3, .02 + .30 * smooth(1.75, 2.2, Q), .32 * np.exp(-(Q - 2.2) / 4.2) + .05 * nz * smooth(2.4, 5, Q)) - .06 * smooth(11, 15, Q); s = K.Mesh().grid(np.stack([X_, Y_, Z_], -1), "S", True, True); F.mesh_ob("geyser_sinter", s, dict(S=F.surface("Sinter", (.17, .145, .115), .42, 0, .5, .9, .7, .45, .8)), self.root, self.col)

    def surf(self, t):
        d = 1.55 * float(smooth(1.1, 1.98, t) * (1 - smooth(1.99, 2.12, t))); w = .035 * math.sin(t * 5) * float(smooth(0, .8, t) * (1 - smooth(14, 16, t))); drop = -.25 * float(smooth(2.1, 3.5, t) * (1 - smooth(10, 15.5, t))); A, Q = np.meshgrid(self.aa, self.rr); z = d * (1 - Q ** 2) ** .75 + w * np.cos(Q * 9) + .06 + drop * (1 - Q ** 4) + .05 * d * np.sin(3 * A + 5 * Q) * (1 - Q); return np.stack([1.8 * Q * np.cos(A), 1.8 * Q * np.sin(A), z], -1).reshape(-1, 3)

    def at(self, t):
        self.dome.data.vertices.foreach_set("co", self.surf(t).astype(np.float32).ravel()); self.dome.data.update(); p, v, r, a, i = self.sp.at(t); self.pt.set(p, r); self.v.pose(t, self.frame)


def ice_mat(name="GlacierIce", deep=(.06, .33, .52), pale=(.74, .81, .85)):
    m, n = F.new("SHOW_" + name)
    if n:
        p = n("NewGeometry", _out="Position"); a = n("TexNoise", Vector=p, Scale=.09, Detail=9., Roughness=.62); b = n("TexNoise", Vector=n("VectorMath", _set=dict(operation="MULTIPLY"), i0=p, i1=(1., 1., .22)), Scale=.8, Detail=6.); cav = F.geo(n, "blue"); dirt = n("TexNoise", Vector=n("VectorMath", _set=dict(operation="MULTIPLY"), i0=p, i1=(.02, .02, .35)), Scale=1., Detail=5.); f = n.m("ADD", n.m("MULTIPLY", cav, .9), n.m("MULTIPLY", n.m("SUBTRACT", a, .5), .8), clamp=True); c = n.mix(f, pale, deep); c = n.mix(n.m("MULTIPLY", n.ramp(dirt, .60, .74), .55), c, (.10, .095, .09)); n.out(n("BsdfPrincipled", Base_Color=c, Roughness=.42, Subsurface_Weight=.35, Subsurface_Radius=(.3, 1., 1.6), Subsurface_Scale=1.2, Normal=n("Bump", Strength=.6, Distance=.5, Height=n.m("ADD", a, n.m("MULTIPLY", b, .5)))))
    return m


class CalvingGlacier(F.Event):
    """A tower of ice leaves the front, falls apart into the lagoon, throws spray and sends a swell."""
    T, space, view, rest = 20., (-150, 150, -160, 40, 45), 420., "ice front; afterwards the scar and floating ice stay"
    W, H, D, N = 44., 33., 10., (9, 2, 8)

    def build(self, front=True, width=560., water=True):
        x = np.linspace(-width / 2, width / 2, 460); s = np.linspace(0, 1, 90); N = K.noise3(96, 4); X_, S_ = np.meshgrid(x, s, indexing="ij"); nn = lambda f, e, h: K.sample_axes(N, x * f + h, s * 34 * e + h, np.array([7.3 + h]))[..., 0]; bl = lambda f, e, h: K.sample_axes(K.noise3(96, 11, True), x * f + h, s * 34 * e + h, np.array([4.1 + h]))[..., 0]
        cr = np.clip(-nn(.30, .035, 14.) - .25, 0, 1); d = 5 * nn(.055, .02, 5.) - 5.5 * bl(.20, .035, 1.) - 2.4 * bl(.62, .12, 3.) + 1.1 * nn(1.3, .9, 6.) + .7 * bl(1.4, 1.1, 8.) - 7. + cr * 6; ht = 34 + 4.5 * nn(.05, 0, 2.) + 3.5 * nn(.33, 0, 9.) - 3.2 * np.clip(-bl(.20, .0, 1.), 0, 2); up = np.minimum(S_ / .72, 1); back = np.maximum(S_ - .72, 0) / .28; Z_ = ht * up - 1.5 + back * (13 + 3.5 * nn(.22, 3., 8.)); Y0 = d - 2.5 * (1 - up); b0 = np.clip(cr * .9 + .55 * np.clip(-bl(.20, .025, 1.) - .15, 0, 1), 0, 1); face = np.arange(90)[s <= .72]; sf = s[face]

        def wall(px, pz, A):
            """Value of a wall field at x, height."""
            u = np.clip((px - x[0]) / (x[1] - x[0]), 0, 458.99); a = int(u); h = float(ht[a, 0] * (1 - u + a) + ht[a + 1, 0] * (u - a)); v = np.clip((pz + 1.5) / h, 0, 1) * .72; col = A[a, face] * (1 - u + a) + A[a + 1, face] * (u - a); return float(np.interp(v, sf, col)), h
        rec = smooth(-self.W / 2 + .9, -self.W / 2 + 2.4, X_) * (1 - smooth(self.W / 2 - 2.4, self.W / 2 - .9, X_))
        if front:
            Y_ = Y0 + rec * (1 - back) * (self.D + 1.2 * nn(.4, .2, 6.)) + back ** 1.3 * 160; i = np.arange(460 * 90).reshape(460, 90); F.X.obj("SHOW_ice_front", F.X.raw_mesh("SHOW_ice_front", np.stack([X_, Y_, Z_], -1).reshape(-1, 3), np.stack([i[:-1, :-1], i[1:, :-1], i[1:, 1:], i[:-1, 1:]], -1).reshape(-1, 4), [ice_mat()], smooth=False, attrs=dict(blue=np.clip(b0 + rec * .7 * (S_ < .7), 0, 1).ravel())), self.root, self.col)
        self.wall, self.w_y, self.w_b = wall, Y0, b0
        g = K.rng(self.seed, 6); mats = dict(Ice=ice_mat()); nx, ny, nz = self.N; gx, gy, gz = np.meshgrid(np.linspace(-.5, .5, nx + 1), np.linspace(-1, 0, ny + 1), np.linspace(0, 1, nz + 1), indexing="ij"); V = np.stack([gx * self.W, gy * self.D, gz * self.H], -1) + g.normal(0, 1, (nx + 1, ny + 1, nz + 1, 3)) * [1.7, 1.5, 1.5]; V[0, :, :, 0], V[-1, :, :, 0] = -self.W / 2, self.W / 2; V[..., 2] = np.where(gz == 0, -1.5, np.where(gz == 1, 99., V[..., 2])); self.fr = np.zeros(V.shape[:3], bool); self.fr[:, 0] = True; self.c = []; self.home = []; q = [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0), (0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1)]; fc = [[0, 3, 2, 1], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]]
        for i in range(nx):
            for j in range(ny):
                for k in range(nz):
                    v = np.array([V[i + a, j + b, k + c] for a, b, c in q]); fj = np.array([float(self.fr[i + a, j + b, k + c]) for a, b, c in q]); v[:, 2] = np.minimum(v[:, 2], [wall(p[0], 0, Y0)[1] - 1.5 for p in v]); ys = [wall(p[0], p[2], Y0)[0] for p in v]; v[:, 1] = np.array(ys) + (v[:, 1] + self.D) * (1 - fj); c = v.mean(0); o = self.rock(f"calf{i}{j}{k}", v - c, fc, mats["Ice"], g, c, j == 0); self.c.append(o); self.home.append(c)
        self.home = np.array(self.home); n = len(self.home); hx, hz = self.home[:, 0] / self.W, self.home[:, 2] / self.H; self.tr = 2.2 + 1.0 * np.abs(hx + .15) + .55 * hz + g.uniform(0, .25, n); self.u = np.column_stack([g.normal(0, 1.1, n) + hx * 2, -1.6 - 4.2 * hz + g.normal(0, .8, n), g.uniform(-.5, .4, n)]); self.w = np.column_stack([.25 + .5 * hz + g.normal(0, .25, n), g.normal(0, .25, n), g.normal(0, .15, n)]); self.w[:, 0] *= 1; self.rad = np.array([.5 * max(o.dimensions) for o in self.c]); self.rad = np.where(self.rad < .5, 2.4, self.rad); self.tf = np.array([self.tr[i] + self.fall(i) for i in range(n)]); self.ph = g.uniform(0, 6.28, n)
        B, P, U, R = [], [], [], []
        for i in range(n):
            e = 230 + int(16 * self.home[i, 2]); s = math.sqrt(2 * K.G * max(self.home[i, 2], 2)); a = g.uniform(0, 6.283, e); x = self.home[i] + self.u[i] * (self.tf[i] - self.tr[i]); B.append(self.tf[i] + g.exponential(.18, e)); P.append(np.column_stack([x[0] + g.normal(0, 2.4, e), x[1] + g.normal(0, 2.4, e), np.zeros(e)])); U.append(np.column_stack([np.cos(a) * g.gamma(2, .11, e) * s, np.sin(a) * g.gamma(2, .11, e) * s - .12 * s, s * g.beta(2.2, 2.4, e) * 1.15])); R.append(g.gamma(2., .045, e) + .04)
        self.sp = Spray(*(np.concatenate(q) for q in (B, P, U)), np.full(sum(map(len, B)), 7.), np.concatenate(R), .14, (1.5, 0, 0), 0., .2); self.pt = F.Points("calving", F.water_mat("calving"), self.root, self.col); k = g.integers(0, len(self.sp.b), 170); b = self.sp.b[k]; j = g.integers(0, n, 90); bb = np.concatenate([b, self.tr[j] + g.uniform(0, 1.2, 90)]); X_ = np.concatenate([self.sp.P[k], self.home[j] + g.normal(0, 1.5, (90, 3))]); UU = np.concatenate([self.sp.U[k] * [.8, .9, .55], np.column_stack([g.normal(0, 1, 90), g.uniform(-3, -.5, 90), g.uniform(-9, -2, 90)])]); m = len(bb); self.v = F.Volume("calving", K.Billow(K.Trail(bb, X_, UU, 1.5, 2.3, np.r_[np.full(170, .55), np.full(90, .35)], g.uniform(4., 9., m), (1.6, -.4, 0), .7, .1, thin=1.35, power=.62, floor=0.), 9., .7, .7, floor=.1, voxel=.65, limit=2.4e6, flow=(1.6, -.4, 1.)), F.volume_mat("calving", (.95, .97, .98), .42, .35), self.root, self.col)
        self.sea = None
        if water:
            import water as W
            m = W.material("lagoon") if False else None; x, y = np.linspace(-170, 170, 200), np.linspace(-190, 4, 130); self.gx, self.gy = np.meshgrid(x, y, indexing="ij"); i = np.arange(200 * 130).reshape(200, 130); q, n = F.new("SHOW_Lagoon")
            if n:
                p = n("NewGeometry", _out="Position"); h = n("TexNoise", Vector=p, Scale=.55, Detail=6., Roughness=.6); n.out(n("BsdfPrincipled", Base_Color=n.mix(n.m("MULTIPLY", F.geo(n, "foam"), n.ramp(n("TexNoise", Vector=p, Scale=.35, Detail=8., Roughness=.7), .42, .60)), (.030, .060, .070), (.80, .86, .88)), Roughness=n.m("ADD", .07, n.m("MULTIPLY", F.geo(n, "foam"), .5)), IOR=1.333, Normal=n("Bump", Strength=.35, Distance=.25, Height=h)))
            self.sea = F.X.obj("SHOW_lagoon", F.X.raw_mesh("SHOW_lagoon", np.stack([self.gx, self.gy, self.gx * 0], -1).reshape(-1, 3), np.stack([i[:-1, :-1], i[1:, :-1], i[1:, 1:], i[:-1, 1:]], -1).reshape(-1, 4), [q], smooth=True, attrs=dict(foam=np.zeros(200 * 130))), self.root, self.col)

    def rock(self, name, v, fc, m, g, c, skin):
        """Broken block: hexahedron, finely split; its outer face copies the wall, the others are rough fractures."""
        import bmesh
        bm = bmesh.new(); vs = [bm.verts.new(q) for q in v]; [bm.faces.new([vs[i] for i in f]) for f in fc]; bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=5 if skin else 2, use_grid_fill=True); bm.verts.ensure_lookup_table(); outer = {q.index for f in bm.faces for q in f.verts if skin and f.normal.y < -.35}; B = []; bm.normal_update(); outer = {q.index for f in bm.faces if skin and f.normal.y < -.35 for q in f.verts}; base = float(g.uniform(.0, .35))
        for q in bm.verts:
            p = np.array(q.co) + c
            if q.index in outer:
                q.co.y = self.wall(p[0], p[2], self.w_y)[0] - c[1]; B.append(self.wall(p[0], p[2], self.w_b)[0])
            else:
                q.co *= 1 - abs(float(g.normal(0, .03))); B.append(base)
        me = bpy.data.meshes.new("SHOW_" + name); bm.to_mesh(me); bm.free(); me.materials.append(m); a = me.attributes.new("blue", "FLOAT", "POINT"); a.data.foreach_set("value", np.array(B, np.float32)); return F.X.obj("SHOW_" + name, me, self.root, self.col)

    def fall(self, i):
        z = max(self.home[i, 2], .5); v = self.u[i, 2]; return (v + math.sqrt(v * v + 2 * K.G * z)) / K.G

    def wave(self, x, y, t):
        """Height of the swell in metres at local x, y: add it to a location's own water when water=False."""
        d = np.hypot(np.asarray(x) * .75, np.asarray(y) + 14.); a = max(t - 4.2, 0.); c = 9.5 * a; k = 2 * math.pi / 30.; e = np.exp(-((d - c * .82) / (15 + 2.4 * a)) ** 2) * float(smooth(0, 1.2, a)) * (1 - float(smooth(12, 15.8, a))); return 2.1 * e / (1 + d / 60.) * np.sin(k * (d - c) + 1.2)

    def at(self, t):
        for i, o in enumerate(self.c):
            a = t - self.tr[i]; h = self.home[i]
            if a <= 0:
                sh = .10 * float(smooth(1., 2.2, t)); self.put(o, TR(h + [0, -sh * h[2] / self.H * 3, -sh]))
                continue
            q = min(a, self.tf[i] - self.tr[i]); p = h + self.u[i] * q; p[2] = h[2] + self.u[i, 2] * q - .5 * K.G * q * q; w = self.w[i] * q; b = t - self.tf[i]
            if b > 0:                                        # plunge, bob back up, settle with a tenth above water
                r = self.rad[i]; s = 1 - math.exp(-b / .8); vz = min(math.sqrt(2 * K.G * max(h[2], 1)), 22); p[2] = -.45 * r * s - vz * .55 * math.exp(-b / .9) * math.sin(min(b * 1.7, 9)) * 1.0 * (b < 60); p[1] += self.u[i, 1] * 1.6 * s - 1.1 * b * math.exp(-b / 9); p[0] += self.u[i, 0] * 1.5 * s; w = w + self.w[i] * 1.1 * s; p[2] += float(self.wave(p[0], p[1], t)) * .8 * s
            self.put(o, TR(p, tuple(w)))
        p, v, r, a, i = self.sp.at(t); self.pt.set(p, r); self.v.pose(t, self.frame)
        if self.sea:
            z = self.wave(self.gx, self.gy, t); self.sea.data.vertices.foreach_set("co", np.stack([self.gx, self.gy, z], -1).astype(np.float32).ravel()); a = max(t - 3.2, 0); d = np.hypot(self.gx * .8, self.gy + 12); f = np.clip(1.25 - d / (12 + 6.5 * a ** .8), 0, 1) * float(smooth(0, .7, a)) * math.exp(-a / 14); self.sea.data.attributes["foam"].data.foreach_set("value", f.astype(np.float32).ravel()); self.sea.data.update()


class IceCave(F.Event):
    """Mouth of an ice cave in a glacier snout. When the sun reaches the ice above, the inside swells from dusk blue to bright blue."""
    T, space, view, rest = 16., (-26, 26, -3, 34, 15), 55., "snout and cave with a faint blue"

    def build(self, wide=9.5, high=5.4, deep=26., snout=True):
        N = K.noise3(96, 8); na = 90; a = np.linspace(0, math.pi, na); g = K.rng(self.seed, 7); arch = lambda k=1.: np.stack([-np.sign(np.cos(a)) * np.abs(np.cos(a)) ** .86 * wide / 2 * k * (1 + .05 * np.sin(2 * a + .6)), np.sin(a) ** .62 * high * k * (1 + .07 * np.sin(2.3 * a + .4))], -1); s = np.linspace(0, 1, 90); A = arch(); X_ = A[None, :, 0] * (1 - .45 * s[:, None] ** 1.2) + 11. * (s[:, None] ** 2); Z_ = A[None, :, 1] * (1 - .30 * s[:, None] - .70 * s[:, None] ** 9); Y_ = np.repeat(s[:, None] * deep, na, 1); sc = K.sample_axes(N, s * 26, a * 6, np.array([3.1]))[..., 0]; sc2 = K.sample_axes(N, s * 80, a * 17, np.array([11.7]))[..., 0]; k = 1 + .16 * np.abs(sc) + .035 * sc2; X_ = 11. * s[:, None] ** 2 + (X_ - 11. * s[:, None] ** 2) * k; Z_ = Z_ * k; m, n = F.new("SHOW_CaveIce")
        if n:
            d = F.geo(n, "depth"); p = n("TexCoord", _out="Object"); v = n("TexNoise", Vector=p, Scale=.5, Detail=8., Roughness=.6); w = n("TexNoise", Vector=n("VectorMath", _set=dict(operation="MULTIPLY"), i0=p, i1=(.5, .5, 2.6)), Scale=1., Detail=5.); thin = F.geo(n, "thin"); c = n.mix(d, (.11, .56, .86), (.010, .115, .42)); e = n.m("MULTIPLY", n.m("MULTIPLY", n.m("ADD", .10, n.m("MULTIPLY", n.m("MULTIPLY", n.ramp(v, .34, .70), n.ramp(w, .30, .68)), 1.7)), n.m("ADD", .18, thin)), n.m("MULTIPLY", n.m("SUBTRACT", 1.08, d), n.attr("lit"))); n.out(n("BsdfPrincipled", Base_Color=n.mix(.5, c, (.30, .50, .60)), Roughness=.12, Emission_Color=c, Emission_Strength=n.m("MULTIPLY", e, 1.0), Normal=n("Bump", Strength=.5, Distance=.15, Height=v))); m["p992_nohaze"] = True
        i = np.arange(90 * na).reshape(90, na); F_ = np.stack([i[:-1, :-1], i[1:, :-1], i[1:, 1:], i[:-1, 1:]], -1).reshape(-1, 4); self.cave = F.X.obj("SHOW_ice_cave", F.X.raw_mesh("SHOW_ice_cave", np.stack([X_, Y_, Z_], -1).reshape(-1, 3), F_, [m], smooth=True, attrs=dict(depth=np.repeat(s, na), thin=np.tile(np.sin(a) ** 1.5, 90))), self.root, self.col); fl = K.Mesh(); fl.box((1.5, deep / 2, -.12), (wide * 1.2, deep, .3), "W", .05); F.mesh_ob("cave_floor", fl, dict(W=F.surface("CaveStream", (.035, .045, .05), .10, 0, .3, .8)), self.root, self.col); self.la = [F.lamp(f"cave{j}", "AREA", self.root, self.col, (.12, .55, 1.), 3., 0, (.3 * j, y, high * .72 * (1 - .4 * y / deep)), (.3 * j, y - 5, 0)) for j, y in enumerate((3., 9., 16.))]
        if snout:                                            # face around the mouth: rings from the arch out to a rounded, dirty snout
            r = np.linspace(0, 1, 70); O = np.stack([-np.cos(a) * 30, np.sin(a) ** .55 * 13.5], -1); q = r[:, None] ** 1.15; X_ = A[None, :, 0] * (1 - q) + O[None, :, 0] * q; Z_ = A[None, :, 1] * (1 - q) + O[None, :, 1] * q; nn = K.sample_axes(N, r * 22, a * 11, np.array([20.2]))[..., 0]; n2 = K.sample_axes(N, r * 60, a * 34, np.array([2.2]))[..., 0]; e = smooth(0, .12, r)[:, None]; Y_ = -.9 * np.sin(np.pi * np.minimum(r / .22, 1))[:, None] + 20 * q ** 2.0 + (3.4 * nn + 1.1 * n2 - 1.6 * np.abs(nn)) * e; Z_ = Z_ * (1 + .13 * nn * e + .035 * n2 * e); V = np.stack([X_, Y_, Z_], -1); back = V[-1:] + np.array([0, 45, 4.]) ; V = np.concatenate([V, back]); i = np.arange(71 * na).reshape(71, na); F.X.obj("SHOW_snout", F.X.raw_mesh("SHOW_snout", V.reshape(-1, 3), np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], -1).reshape(-1, 4), [ice_mat("SnoutIce", (.05, .25, .40), (.42, .52, .58))], smooth=True, attrs=dict(blue=np.r_[np.repeat(np.clip(1 - r * 5, 0, 1) * .9, na), np.zeros(na)])), self.root, self.col)

    def at(self, t):
        e = .22 + .78 * float(window(t, .5, 5.5, 9.5, 15.5)) * (.95 + .05 * math.sin(t * 1.3)); self.lit(self.cave, 1.5 * e * self.gain)
        for o in self.la:
            o.data.energy = 420 * e * self.gain
