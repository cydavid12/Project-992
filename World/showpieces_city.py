"""Showpieces for the cities: robot statue, neon wave, drift meet, signal light, elevated sparks, villain chase, steam bursts, clock strike."""
import math

import bpy
import numpy as np

import showpieces_core as K
import showpieces_fx as F
from showpieces_core import pose as TR, smooth, window


def spark_ribbons(b, P, U, t, life, bright=1., floor=0., shutter=1 / 50., drag=.25, bounce=.32):
    """Hot metal drops: ballistic, one bounce on `floor`, cooling from yellow-white to dull red. Returns ribbon groups."""
    a = t - b; k = (a > 0) & (a < life); a, P, U, L = a[k], P[k], U[k], life[k]
    if not len(a):
        return []
    h = np.maximum(P[:, 2] - floor, 1e-3); t1 = (U[:, 2] + np.sqrt(U[:, 2] ** 2 + 2 * K.G * h)) / K.G; X = []
    for s in np.linspace(1, 0, 4):
        q = np.maximum(a - s * shutter, 0); d = (1 - np.exp(-drag * q)) / drag; p = P + U * d[:, None]; p[:, 2] = P[:, 2] + U[:, 2] * q - .5 * K.G * q * q; r = np.maximum(q - t1, 0); z1 = np.maximum((K.G * t1 - U[:, 2]) * bounce * r - .5 * K.G * r * r, 0) + floor + .01; g = q > t1; p[g, 2] = z1[g]; e = P[:, :2] + U[:, :2] * ((1 - np.exp(-drag * np.minimum(q, t1))) / drag + .4 * r)[:, None]; p[:, :2] = e; X.append(p)
    u = a / L; heat = (1 - u) ** 1.6; c = np.stack([1.0 * heat + .05 * (1 - u), .62 * heat ** 1.5, .30 * heat ** 2.6], -1) * 14 * bright; tail = np.array([.15, .45, .8, 1.])[None, :, None]; return [(np.stack(X, 1), c[:, None] * tail)]


# ================================================================================================ Tokyo
def _limb(m, P, R, mat, **k):
    return m.tube(P, R, mat, n=20, power=5., up=(0, 1, 0), **k)


def robot_mesh():
    """About 18 m from plinth to crest. Front is -Y. Returns body, head (origin at the neck pivot), and light parts. Own design: harbour-crane machinery."""
    leg, B, H, E_, V = K.Mesh(), K.Mesh(), K.Mesh(), K.Mesh(), K.Mesh(); s = leg
    s.box((2.25, -.25, 1.85), (1.9, 3.5, .8), "Hull", .16, taper=(.86, .78), shear=(0, .25)); s.box((2.25, -2.25, 1.72), (1.7, .9, .55), "Accent", .12, taper=(.8, .5)); s.box((2.25, 1.6, 1.8), (1.3, .8, .75), "Dark", .1)
    s.ball((2.25, .1, 2.55), (.62, .62, .55), "Steel", 20); s.box((3.12, .0, 2.55), (.28, 1.1, .9), "Hull", .08); s.box((1.38, .0, 2.55), (.28, 1.1, .9), "Hull", .08)
    _limb(s, [(2.25, .1, 2.7), (2.27, .15, 3.4), (2.3, .3, 4.6), (2.3, .15, 5.7), (2.3, .0, 6.3)], [(.72, .72), (.98, 1.0), (1.12, 1.28), (.92, .98), (.7, .74)], "Hull"); s.box((2.27, -.98, 4.35), (1.35, .34, 2.9), "Hull2", .1, taper=(.82, 1), shear=(0, -.05)); s.box((2.27, -1.2, 3.9), (.5, .16, 1.5), "Dark", .04)
    for z in (3.25, 3.5, 3.75):
        s.box((2.27, -1.23, z), (.42, .16, .09), "Steel", .02)
    s.box((3.42, .35, 4.7), (.22, 1.2, 1.9), "Accent", .06, taper=(1, .7)); s.box((2.3, 1.55, 4.75), (.9, .5, 1.7), "Dark", .08); [s.cyl((q, 1.75, 4.1), (q, 1.75, 5.3), .15, .15, "Steel", 14) for q in (2.05, 2.55)]
    s.cyl((1.45, 0, 6.7), (3.15, 0, 6.7), .62, .62, "Steel", 28, .06); s.cyl((1.3, 0, 6.7), (1.45, 0, 6.7), .42, .42, "Dark", 24); s.cyl((3.15, 0, 6.7), (3.34, 0, 6.7), .46, .40, "Dark", 24, .04); s.box((2.3, -.72, 6.75), (1.25, .55, 1.25), "Hull", .13, taper=(.8, .7))
    _limb(s, [(2.3, .05, 7.0), (2.2, .05, 7.8), (2.0, .05, 9.0), (1.8, .0, 10.1)], [(.74, .8), (.98, 1.05), (1.06, 1.12), (.8, .86)], "Hull2"); s.box((2.98, 0, 8.5), (.3, 1.4, 1.8), "Hull", .08); s.box((2.1, -1.06, 8.4), (.9, .22, 1.5), "Hull", .07)
    for y, z0, z1 in ((-.95, 2.4, 3.4), (.95, 2.4, 3.6)):
        s.cyl((2.85, y * .75, z0), (2.75, y, z1), .10, .10, "Steel", 12); s.cyl((2.85, y * .75, z0), (2.82, y * .8, z0 + .55), .17, .17, "Dark", 12)
    # arm
    s.box((4.05, 0, 14.75), (2.2, 2.7, 1.9), "Hull", .2, taper=(.78, .82), shear=(-.15, 0)); s.box((4.25, 0, 15.75), (1.9, 2.3, .28), "Accent", .08); s.box((4.75, 0, 13.75), (1.15, 2.2, .7), "Hull2", .12); s.cyl((2.5, 0, 14.4), (3.2, 0, 14.4), .75, .75, "Dark", 24)
    for q in (-.75, -.25, .25, .75):
        s.cyl((5.16, q, 14.7), (5.24, q, 14.7), .11, .11, "Steel", 12)
    _limb(s, [(4.1, .05, 13.8), (4.2, .05, 13.0), (4.28, .05, 12.1)], [(.62, .62), (.74, .78), (.55, .58)], "Dark"); s.cyl((3.6, .05, 11.75), (4.95, .05, 11.75), .52, .52, "Steel", 24, .05); s.cyl((4.95, .05, 11.75), (5.1, .05, 11.75), .34, .30, "Accent", 20)
    _limb(s, [(4.3, 0, 11.6), (4.38, -.18, 10.9), (4.42, -.45, 9.8), (4.42, -.72, 8.8)], [(.62, .66), (.92, .98), (.95, .98), (.66, .70)], "Hull"); s.box((5.28, -.45, 10.1), (.26, 1.25, 1.9), "Hull2", .07, taper=(1, .8)); s.box((4.42, -1.42, 10.2), (.8, .2, 1.4), "Dark", .05)
    s.cyl((4.42, -.72, 8.85), (4.43, -.80, 8.45), .42, .38, "Steel", 18); s.box((4.43, -.88, 7.95), (.62, 1.15, .95), "Dark", .10)
    for j, q in enumerate((-1.32, -1.02, -.72, -.42)):
        s.tube([(4.5, q, 7.6), (4.52, q - .02, 7.1), (4.38, q - .03, 6.75), (4.12, q - .02, 6.6)], [.14, .135, .125, .10], "Steel", 10)
    s.tube([(4.2, -1.45, 8.0), (3.98, -1.6, 7.6), (3.95, -1.55, 7.2)], [.15, .14, .11], "Steel", 10)
    # torso (whole)
    B.add(leg); B.add(leg.mirror()); b = B
    b.box((0, 0, 10.35), (3.3, 2.1, 1.3), "Dark", .15); b.box((0, -1.15, 10.2), (1.15, .5, 1.7), "Hull", .12, taper=(1.25, 1)); b.box((0, 1.1, 10.3), (2., .5, 1.4), "Hull", .1)
    for sx in (-1, 1):
        b.box((sx * 1.55, -1.22, 9.85), (1.5, .24, 1.7), "Hull", .08, taper=(.95, 1), shear=(0, .15)); b.box((sx * 2.55, .1, 9.9), (.26, 1.7, 1.6), "Accent" if sx > 0 else "Hull2", .08); b.cyl((sx * 1.05, -.7, 11.0), (sx * 1.35, -.9, 12.5), .14, .14, "Steel", 14); b.cyl((sx * 1.05, .7, 11.0), (sx * 1.35, .9, 12.5), .14, .14, "Steel", 14)
    b.tube([(0, 0, 10.9), (0, 0, 11.5), (0, 0, 12.2)], [(1.25, .95), (1.05, .85), (1.35, 1.0)], "Dark", 24, up=(0, 1, 0), power=3)
    for z in (11.2, 11.5, 11.8):
        b.tube([(0, 0, z - .06), (0, 0, z + .06)], [(1.3, 1.02), (1.3, 1.02)], "Steel", 24, up=(0, 1, 0), power=3)
    b.box((0, 0, 13.55), (4.9, 2.7, 2.9), "Hull", .28, taper=(1.12, .86)); b.box((0, -1.42, 13.05), (2.1, .55, 2.0), "Hull2", .18, taper=(1.35, .8), shear=(0, .1)); b.box((0, -.2, 15.15), (3.3, 2.1, .5), "Dark", .12); b.box((0, -.95, 15.35), (2.3, .5, .6), "Hull", .12, taper=(.8, .8))
    for sx in (-1, 1):
        b.box((sx * 1.72, -1.40, 14.0), (1.15, .30, 1.0), "Dark", .05); [b.box((sx * 1.72, -1.52, 13.68 + .22 * j), (1.02, .2, .07), "Steel", .015, T=None) for j in range(4)]
        V.box((sx * 1.72, -1.47, 14.0), (.96, .06, .80), "Vent", .01); b.box((sx * 1.75, 1.75, 13.7), (1.15, 1.0, 2.4), "Dark", .14); b.cyl((sx * 1.75, 2.0, 14.8), (sx * 1.9, 2.25, 15.9), .36, .42, "Steel", 20); b.tube([(sx * 1.4, -1.36, 12.2), (sx * 1.7, -1.5, 11.6), (sx * 1.6, -1.1, 11.0)], .09, "Dark", 10)
    [b.box((sx * .45, -1.74, 13.1), (.34, .10, 1.1), "Dark", .03, taper=(.8, 1)) for sx in (-1, 1)]; [V.box((sx * .45, -1.80, 12.75 + .22 * j), (.20, .03, .05), "Core", .008) for sx in (-1, 1) for j in range(4)]
    b.box((-4.2, 0, 16.25), (.5, 1.6, .7), "Hull2", .1); [b.cyl((-4.2, -.5 + .5 * j, 16.6), (-4.2, -.5 + .5 * j, 17.0), .13, .13, "Dark", 12) for j in range(3)]     # port shoulder rack: breaks the symmetry
    # plinth, service stair and railing
    b.box((0, 0, .7), (11.5, 8.4, 1.4), "Stone", .10); b.box((0, 0, .15), (13.5, 10.4, .3), "Stone", .05)
    for j in range(24):
        b.cyl((-6.4 + j * 12.8 / 23, -4.95, .3), (-6.4 + j * 12.8 / 23, -4.95, 1.25), .025, .025, "Steel", 6)
    b.cyl((-6.4, -4.95, 1.25), (6.4, -4.95, 1.25), .03, .03, "Steel", 8)
    # head
    h = H; h.cyl((0, 0, -.35), (0, 0, .25), .52, .46, "Dark", 24); h.box((0, .05, .85), (1.45, 1.75, 1.2), "Hull", .17, taper=(.80, .82)); h.box((0, -.75, .40), (1.0, .55, .55), "Hull2", .11, taper=(1.15, 1), shear=(0, -.1)); h.box((0, -.86, .86), (1.24, .22, .34), "Dark", .05); h.box((0, -.90, 1.13), (1.40, .36, .24), "Hull", .07, shear=(0, .1)); h.box((.0, .1, 1.62), (.34, 1.35, .36), "Accent", .08, taper=(.6, .6))
    for sx in (-1, 1):
        h.cyl((sx * .72, .15, .85), (sx * .92, .15, .85), .36, .30, "Dark", 24, .03); E_.box((sx * .315, -.985, .865), (.43, .05, .15), "Eye", .02, taper=(.9, 1)); [h.box((sx * .3, -1.1, .27 + .1 * j), (.22, .06, .04), "Dark", .01) for j in range(3)]
    h.cyl((.62, .5, 1.3), (.72, .62, 2.35), .035, .02, "Steel", 8); return B, H, E_, V


class RobotStatue(F.Event):
    """Statue on a plinth. Floodlights dim, vents glow, eyes come up with one stutter, the head turns a little, breath of vapour, all goes back."""
    T, space, view, rest = 18., (-7, 7, -8, 6, 19), 110., "statue and its floodlights"

    def build(self, floods=True):
        B, H, E_, V = robot_mesh(); S = F.surface; m = dict(Hull=S("RobotHull", (.42, .43, .41), .42, .0, .12, 1.1, .35, .55, streak=3, coat=.2, panels=.75), Hull2=S("RobotHull2", (.045, .085, .10), .40, 0, .12, 1.1, .4, .6, streak=3, coat=.2, panels=.9), Accent=S("RobotAccent", (.50, .17, .03), .45, 0, .1, 1.3, .45, .5, streak=3), Dark=S("RobotDark", (.035, .037, .04), .5, .4, .15, 2.), Steel=S("RobotSteel", (.34, .34, .35), .32, .9, .1, 2.), Stone=S("RobotStone", (.20, .20, .195), .75, 0, .3, .8, .5), Eye=F.light_mat("RobotEye", (.60, .95, 1.), (.015, .02, .02), 26.), Vent=F.light_mat("RobotVent", (1., .36, .10), (.01, .01, .01), 1.5), Core=F.light_mat("RobotCore", (1., .62, .25), (.02, .02, .02), 5.))
        self.body = F.mesh_ob("robot", B, m, self.root, self.col); self.head = F.mesh_ob("robot_head", H, m, self.root, self.col); self.eye_ = F.mesh_ob("robot_eyes", E_, m, self.head, self.col); self.vent = F.mesh_ob("robot_vents", V, m, self.root, self.col); g = self.gain
        self.beams = [F.lamp(f"robot_eye{i}", "SPOT", self.head, self.col, (.62, .94, 1.), .12, 0, (sx * .32, -1.08, .86), (sx * .45, -9, -1.6), spot_size=1.5, spot_blend=.9) for i, sx in enumerate((-1, 1))]; self.glow = [F.lamp(f"robot_vent{i}", "AREA", self.root, self.col, (1., .38, .12), .8, 0, (sx * 1.72, -1.7, 14.0), (sx * 1.72, -5, 12.8)) for i, sx in enumerate((-1, 1))]
        self.flood = [F.lamp(f"robot_flood{i}", "SPOT", self.root, self.col, c, .35, e * g, p, q, spot_size=.95, spot_blend=.7) for i, (p, q, c, e) in enumerate((((-7.5, -9, .5), (-1, 0, 11.), (1., .86, .68), 30000), ((8., -8, .5), (1.5, 0, 9.), (1., .86, .68), 17000), ((6.5, 7, .5), (0, 0, 13.), (.55, .72, 1.), 20000)))] if floods else []; self.fe = [o.data.energy for o in self.flood]
        g_ = K.rng(self.seed, 1); n = 46; b = np.sort(g_.uniform(6.2, 9.2, n)); sx = g_.choice([-1, 1], n); X = np.stack([sx * 1.72 + g_.normal(0, .25, n), np.full(n, -1.6), 13.9 + g_.normal(0, .2, n)], -1); U = np.stack([g_.normal(0, .3, n), g_.uniform(-3.2, -2, n), g_.uniform(-.6, .1, n)], -1); self.breath = F.Volume("robot_breath", K.Billow(K.Trail(b, X, U, .22, .62, 1.6, g_.uniform(3, 5.2, n), (.5, .1, 0), 1.1, .30, thin=1.4), 2., .7, .6, voxel=.10, flow=(.4, 0, .4)), F.volume_mat("robot_breath", (.9, .9, .9), .55, .3), self.root, self.col)

    @staticmethod
    def eyes(t):
        """One soft catch at 3 s, then the steady rise; slow fade. Never more than two changes in a second."""
        return .30 * window(t, 2.6, 2.95, 3.05, 3.5) + smooth(3.9, 5.2, t) * (1 - smooth(14., 16.6, t))

    def at(self, t):
        e = float(self.eyes(t)); v = float(smooth(1.0, 4., t) * (1 - smooth(13.5, 17.2, t))) * (.86 + .14 * math.sin(t * 2.1)); g = self.gain; self.lit(self.eye_, e * g); self.lit(self.vent, v * g)
        for o in self.beams:
            o.data.energy = 1500 * e * g
        for o in self.glow:
            o.data.energy = 330 * v * g
        dim = 1 - .55 * float(smooth(.4, 2.4, t) * (1 - smooth(14.5, 17.6, t)))
        for o, f in zip(self.flood, self.fe):
            o.data.energy = f * dim
        yaw = .24 * float(smooth(6., 9.2, t) * (1 - smooth(11.4, 14.4, t))); nod = .07 * float(smooth(5., 7., t) * (1 - smooth(12., 15., t))); self.put(self.head, TR((0, -.15, 15.65), (nod, 0, yaw))); self.breath.pose(t, self.frame)


def neon_wave(s, t, speed=42., length=160., t_off=1.2, t_on=6.4, seed=0):
    """Gain 0..1 of a sign `s` metres along the street. The failure runs away from the viewer; power returns the same way, each tube catching twice.
    Use this for a location's own signs: multiply their strength by it."""
    g = K.rng(seed, int(round(s * 10)), 3); a = t_off + s / speed + g.uniform(-.06, .10); b = t_on + s / speed * 1.4 + g.uniform(-.1, .35); w = b + g.uniform(.45, .8); sag = 1 - .75 * smooth(a, a + .10, t); off = 1 - smooth(a + .22, a + .42, t); up = .35 * window(t, b, b + .06, b + .12, b + .3) + smooth(w, w + .15, t) * (.72 + .28 * smooth(w + .2, w + 2.2, t)); return float(np.clip(sag * off + up, 0, 1))


class NeonWave(F.Event):
    """Blade signs and wall tubes along both sides of a street (+Y). No letters or brands: bowls, waves, fish, moons, bars."""
    T, space, view, rest = 14.5, (-9, 9, 0, 160, 14), 60., "signs, lit"
    PAL = ((1., .10, .16), (.12, .55, 1.), (1., .42, .06), (.10, .95, .55), (1., .16, .62), (.95, .85, .62), (.5, .25, 1.))

    def build(self, length=130., half=7.6, signs=None, n=30, lamps=12):
        g = K.rng(self.seed, 5); self.L = []; case = F.surface("SignCase", (.05, .052, .058), .45, .5, .1, 3.)
        P = signs or [dict(side=(-1, 1)[i % 2], y=4 + length * (i + g.uniform(-.3, .3)) / n, z=float(g.choice([3.7, 5.2, 7.6, 10.2]) + g.uniform(-.3, .3)), h=float(g.uniform(1.5, 4.2)), kind=int(g.integers(0, 6)), c=int(g.integers(0, 7))) for i in range(n)]
        for i, p in enumerate(P):
            sd, h, w = p["side"], p["h"], float(np.clip(p["h"] * g.uniform(.24, .55), .7, 1.5)); c = self.PAL[p["c"]]; c2 = self.PAL[(p["c"] + int(g.integers(1, 6))) % 7]; B, T1, T2 = K.Mesh(), K.Mesh(), K.Mesh(); B.box((0, 0, 0), (w, .24, h), "Case", .03); [B.cyl((w / 2, 0, z), (w / 2 + .55, 0, z), .035, .035, "Case", 8) for z in (-h * .35, h * .35)]
            for f in (-1, 1):
                y = f * .15; r = .022; q = lambda pts, m=T1, r=r: m.tube(np.column_stack([np.asarray(pts)[:, 0], np.full(len(pts), y), np.asarray(pts)[:, 1]]), r, "Tube", 8, up=(0, 1, 0)); a, b = w / 2 - .09, h / 2 - .09; k = np.linspace(0, 2 * np.pi, 40); q([(-a, -b), (-a, b - .1), (-a + .1, b), (a - .1, b), (a, b - .1), (a, -b + .1), (a - .1, -b), (-a, -b)]); z0 = h / 2 - w * .55; R = w * .30; s = p["kind"]
                if s == 0:
                    q([(R * math.cos(x), z0 + R * math.sin(x)) for x in k], T2); q([(R * .5 * math.cos(x), z0 + R * .5 * math.sin(x)) for x in k], T2)
                elif s == 1:
                    q([(R * math.cos(x), z0 + R * math.sin(x)) for x in np.linspace(math.pi, 2 * math.pi, 24)] + [(-R, z0)], T2); [q([(x + .05 * math.sin(v * 7), z0 + .1 + v * R * .8) for v in np.linspace(0, 1, 14)], T2) for x in (-R * .45, 0, R * .45)]
                elif s == 2:
                    q([(R * 1.1 * math.cos(x), z0 + R * .55 * math.sin(2 * x) * .9 + R * .1) for x in k], T2)
                elif s == 3:
                    q([(R * math.cos(x), z0 + R * math.sin(x)) for x in np.linspace(.9, 5.4, 30)] + [(R * .2 + .45 * R * math.cos(x), z0 + .62 * R * math.sin(x)) for x in np.linspace(5., 1.3, 24)], T2)
                elif s == 4:
                    [q([(-R, z0 + v * R), (R, z0 + v * R)], T2) for v in (-.8, -.3, .2, .7)]
                else:
                    q([(x * R, z0 + (abs((x * 3) % 2 - 1) - .5) * R) for x in np.linspace(-1, 1, 25)], T2)
                for j in range(int((h - w * 1.15) / (w * .62))):       # stacked abstract marks below
                    z = h / 2 - w * 1.25 - j * w * .62; v = int(g.integers(0, 4)); e = w * .22; q([[(-e, z), (e, z)], [(-e, z - e), (0, z + e), (e, z - e)], [(-e, z + e), (e, z + e), (e, z - e), (-e, z - e), (-e, z + e)], [(0, z + e), (0, z - e), (e, z - e)]][v], T1 if j % 2 else T2)
            mats = dict(Case=case); o = F.mesh_ob(f"sign{i}", B, mats, self.root, self.col); T = TR((sd * (half - w / 2 - .5), p["y"], p["z"]), (0, 0, 0 if sd > 0 else math.pi)); self.put(o, T); ts = []
            for m, col, nm in ((T1, c, "a"), (T2, c2, "b")):
                if m.V:
                    ts.append(F.mesh_ob(f"sign{i}{nm}", m, dict(Tube=F.light_mat("Tube%d%s" % (self.PAL.index(col), ""), col, tuple(.25 + .2 * x for x in col), 15.)), o, self.col))
            self.L.append((p["y"], ts, np.array(c) * .6 + np.array(c2) * .4, T[:3, 3], sd))
        self.la = [F.lamp(f"sign_l{i}{f}", "AREA", self.root, self.col, tuple(c), 1.3, 0, tuple(p + np.array([0, f * .35, 0])), tuple(p + np.array([-sd * 1.0, f * 3, -1.]))) for i, (y, _, c, p, sd) in enumerate(sorted(self.L, key=lambda q: q[0])[:lamps]) for f in (-1, 1)]; self.ys = [q[0] for q in sorted(self.L, key=lambda q: q[0])[:lamps] for _ in (0, 1)]

    def at(self, t):
        for y, ts, *_ in self.L:
            v = neon_wave(y, t, seed=self.seed) * self.gain
            for o in ts:
                self.lit(o, v)
        for o, y in zip(self.la, self.ys):
            o.data.energy = 85 * neon_wave(y, t, seed=self.seed) * self.gain


class DriftMeet(F.Event):
    """Ground floor of an open car park, seen from the street through its columns. Two cars slide round a column and leave behind the ramp wall."""
    T, space, view, rest = 22., (-30, 30, 0, 26, 12), 38., "car park, lights and parked cars"
    R, V, C, ENTRY = 6.4, 7.4, (1.5, 12.5), 27.5

    @classmethod
    def path(cls, t):
        """x, y, heading (0 = +Y, ccw), slip angle."""
        s = cls.V * t; e = cls.ENTRY - cls.C[0]; L = 2 * math.pi * cls.R * 2
        if s < e:
            x, y, h = cls.ENTRY - s, cls.C[1] - cls.R, math.pi / 2
        elif s < e + L:
            a = (s - e) / cls.R; x, y, h = cls.C[0] - cls.R * math.sin(a), cls.C[1] - cls.R * math.cos(a), math.pi / 2 - a
        else:
            x, y, h = cls.C[0] - (s - e - L), cls.C[1] - cls.R, math.pi / 2
        b = .62 * float(smooth(e - 4, e + 3, s) * (1 - smooth(e + L - 5, e + L + 1, s))); return x, y, h - b, b

    def build(self, lib=None, structure=True, region="tokyo"):
        import traffic
        self.lib = lib or traffic.Library(self.col or self.sc.collection, region=region, gain=self.gain); self.cars = [(self.lib.spawn(k, seed=s, lod=1, paint=p, dirt=.1), d) for k, s, p, d in (("exotic_gt", 3, (.62, .60, .55), 0.), ("exotic_mid", 8, (.30, .025, .02), 2.72))]
        for c, _ in self.cars:
            c.set_lamps(head=1, tail=1)
        self.beam = [F.lamp(f"drift_beam{i}", "SPOT", self.root, self.col, (1., .93, .82), .1, 6000 * self.gain, spot_size=1.0, spot_blend=.8) for i in range(2)]
        for i, (x, y, h, k) in enumerate(((-20, 19, 0, "sedan"), (-17, 19, 0, "exotic_gt"), (-14, 19.3, 0, "kei"), (14, 19, 0, "exotic_mid"), (17.2, 19, 0, "sedan"), (20.2, 19, 0, "compact"))):
            v = self.lib.spawn(k, seed=20 + i, lod=1); w = self.world([[x, y, .15]])[0]; v.place(tuple(w), math.atan2(self.M[1, 0], self.M[0, 0]) + h + math.pi); v.set_lamps(head=0, tail=0, drl=.6 if i in (1, 3) else 0)
        if structure:
            c = K.Mesh(); con = F.surface("ParkConcrete", (.26, .255, .245), .8, 0, .3, .7, .6, .5, streak=2.5); flo = F.surface("ParkFloor", (.10, .10, .102), .42, 0, .15, .5, .6, .5)
            for z in (3.1, 6.2, 9.3):
                c.box((0, 13, z), (60, 26, .34), "Con", .02); c.box((0, .1, z + .45), (60, .16, .75), "Con", .02)
            c.box((0, 26, 4.7), (60, .3, 9.4), "Con", .02); c.box((0, 13, .07), (60, 26, .14), "Floor", .01); c.box((-25.5, 2.6, 1.5), (9, 4.2, 3.), "Con", .03); c.box((27.5, 2.6, 1.5), (5., 4.2, 3.), "Con", .03)
            for x in (-19.5, -9.5, 1.5, 11.5, 21.5):
                [c.box((x, y, z), (.55, .55, 3.), "Con", .04) for y in (.5, 12.5, 25) for z in (1.6, 4.7, 7.8)]
            for z in (.45, .8, 1.1):
                c.cyl((-30, .2, z), (30, .2, z), .015, .015, "Steel", 6)
            strip = K.Mesh(); [strip.box((x, y, z - .26), (1.3, .10, .06), "Lamp", .01) for x in range(-22, 24, 6) for y in (5.5, 19.) for z in (3.1, 6.2, 9.3)]; F.mesh_ob("park", c, dict(Con=con, Floor=flo, Steel=F.surface("ParkSteel", (.3, .3, .3), .4, .9)), self.root, self.col); self.lit(F.mesh_ob("park_lamps", strip, dict(Lamp=F.light_mat("ParkLamp", (.86, 1., .92), (.6, .6, .6), 7.)), self.root, self.col), self.gain)
            [F.lamp(f"park{x}{y}", "AREA", self.root, self.col, (.86, 1., .92), 1.4, 260 * self.gain, (x, y, 2.75), (x, y, 0)) for x in (-16, -4, 8, 20) for y in (5.5, 19.)]
        rows = []; g = K.rng(self.seed, 9)
        for car, d in self.cars:
            for q in np.arange(0, 17, .055):
                x, y, h, b = self.path(q)
                if b > .22:
                    f = np.array([-math.sin(h), math.cos(h)]); r = np.array([f[1], -f[0]]); s = g.choice([-.75, .75]); p = np.array([x, y]) + r * s; a = h + b; v = np.array([-math.sin(a), math.cos(a)]) * 1.8 - f * 2.0 + g.normal(0, .5, 2); rows.append((q + d, p[0], p[1], .35, v[0], v[1], g.uniform(.1, .5), b))
        r = np.array(rows); self.smoke = F.Volume("drift", K.Billow(K.Trail(r[:, 0], r[:, 1:4], r[:, 4:7], .28, .78, 1.0 * r[:, 7] / .62, g.uniform(2.6, 4.6, len(r)), (-.5, -.35, 0), 1.3, .16, floor=.15, thin=1.15), 1.7, .75, .75, floor=.15, voxel=.13, limit=1.8e6, flow=(-.4, -.2, .25)), F.volume_mat("drift", (.90, .91, .92), 1.15, .3), self.root, self.col)

    def at(self, t):
        hd = math.atan2(self.M[1, 0], self.M[0, 0])
        for i, (car, d) in enumerate(self.cars):
            q = float(np.clip(t - d, 0, 18.1)); x, y, h, b = self.path(q); w = self.world([[x, y, .15]])[0]; f = np.array([-math.sin(h), math.cos(h)]); bump = .008 * math.sin(q * 23) + .005 * math.sin(q * 37); car.place(tuple(w), hd + h, bump * .5, .055 * b / .62, .52 * b / .62, -q * 24.); car.set_lamps(head=1, tail=1, brake=.0)
            o = self.beam[i]; p = np.array([x, y]) + f * 3.3; o.location = (*p, .75); o.rotation_euler = (math.radians(86), 0, h)
        self.smoke.pose(t, self.frame)


# ================================================================================================ New York
class SignalLight(F.Event):
    """Searchlight on a far roof throwing an original mark (a plain keyhole) on the clouds, sweeping a few degrees, then going out."""
    T, space, view, rest = 14., (-400, 400, 0, 2600, 800), 1500., "nothing (lamp dark)"

    def build(self, roof=(0, 0, 150.), throw=820., base=520., radius=74.):
        self.roof, self.throw, self.up, self.R = np.array(roof, float), throw, base, radius; self.rib = self.ribbons("signal"); m, n = F.new("SHOW_SignalCloud")
        if n:
            u = n("TexCoord", _out="Object"); w = n("NewGeometry", _out="Position"); d = n("TexNoise", Vector=w, Scale=1 / 60., Detail=6., Roughness=.6); q = n("VectorMath", _set=dict(operation="ADD"), i0=u, i1=n("VectorMath", _set=dict(operation="SCALE"), i0=n("VectorMath", _set=dict(operation="SUBTRACT"), i0=n("TexNoise", _out="Color", Vector=w, Scale=1 / 38., Detail=4.), i1=(.5, .5, .5)), Scale=.17)); s = n.t.nodes.new("ShaderNodeSeparateXYZ"); n.t.links.new(q, s.inputs[0]); x, y = s.outputs[0], s.outputs[1]; r = n.m("SQRT", n.m("ADD", n.m("MULTIPLY", x, x), n.m("MULTIPLY", y, y))); disc = n.ramp(r, 1.02, .93); yy = n.m("SUBTRACT", y, .20); hole = n.ramp(n.m("SQRT", n.m("ADD", n.m("MULTIPLY", x, x), n.m("MULTIPLY", yy, yy))), .34, .27); foot = n.m("MULTIPLY", n.ramp(n.m("ADD", n.m("ABSOLUTE", x), n.m("MULTIPLY", y, .30)), .20, .13), n.m("MULTIPLY", n.ramp(y, -.64, -.56), n.ramp(y, .2, .1))); mark = n.m("MAXIMUM", hole, foot); c = n.ramp(d, .30, .66); halo = n.m("MULTIPLY", n.m("EXPONENT", n.m("MULTIPLY", n.m("MULTIPLY", r, r), -.75)), .16); fade = n.ramp(r, 2.9, 1.5)
            e = n.m("MULTIPLY", n.m("MULTIPLY", n.m("ADD", n.m("MULTIPLY", disc, n.m("SUBTRACT", 1., n.m("MULTIPLY", mark, .90))), halo), n.m("ADD", .22, n.m("MULTIPLY", c, 1.0))), n.m("MULTIPLY", fade, n.attr("lit"))); n.out(n("AddShader", i0=n("Emission", Color=(1., .95, .82), Strength=e), i1=n("BsdfTransparent"))); m.cycles.emission_sampling = "NONE"; m["p992_nohaze"] = True
        me = F.X.raw_mesh("SHOW_signal", [[-3, -3, 0], [3, -3, 0], [3, 3, 0], [-3, 3, 0]], [[0, 1, 2, 3]], [m]); self.ob = F.X.obj("SHOW_signal", me, self.root, self.col); self.ob.visible_shadow = self.ob.visible_diffuse = False; self.lamp = F.lamp("signal", "SPOT", self.root, self.col, (1., .95, .82), .6, 0, tuple(roof), spot_size=.3)

    def aim(self, t):
        a = math.radians(-13 + 26 * float(smooth(1.6, 7.5, t)) - 9 * float(smooth(8.2, 11.5, t))); return self.roof + np.array([math.sin(a) * self.throw, math.cos(a) * self.throw, self.up - self.roof[2]])

    def at(self, t):
        g = float(.25 * window(t, .5, .7, .75, 1.) + smooth(1.1, 1.9, t) * (1 - smooth(12.2, 13.6, t))); p = self.aim(t); d = p - self.roof; L = np.linalg.norm(d); d /= L; X = np.cross([0, 0, 1.], -d); X /= np.linalg.norm(X); n = -d * .55 + np.array([0, -.80, -.25]); n /= np.linalg.norm(n); X = np.cross([0, 0, 1.], n); X /= np.linalg.norm(X); Y = np.cross(n, X); T = np.eye(4); T[:3, 0], T[:3, 1], T[:3, 2], T[:3, 3] = X * self.R, Y * self.R, n * self.R, p; self.put(self.ob, T); self.lit(self.ob, .62 * g * self.gain); self.ob.hide_render = g < .001
        s = np.linspace(0, 1, 26); P = self.roof + d * (s * L)[:, None]; w = 1.6 + (self.R - 1.6) * s; B = .10 * g * self.gain * (6 / (w + 6)) ** .72 * (1 - .35 * s); P2 = np.stack([self.roof - d * .5, self.roof + d * 1.5]); self.draw(self.rib, [(P[None], (np.array([1., .96, .86]) * B[:, None])[None], w[None]), (P2[None], np.full((1, 2, 3), 9. * g * self.gain), np.full((1, 2), 1.6))] if g > .002 else [])


class ElevatedSparks(F.Event):
    """Steel elevated line along X. A train crosses; its contact shoe arcs over an iced joint and drops sparks to the street."""
    T, space, view, rest = 16.5, (-70, 70, -5, 5, 11.5), 70., "structure"
    SPEED, CAR, N, JOINT = 8.5, 15.6, 5, -1.0

    def head(self, t):
        return -30. + self.SPEED * t

    def build(self, structure=True, train=True, deck=6.2, half=70.):
        self.z = deck; S = F.surface; st = S("ElSteel", (.055, .075, .062), .55, .3, .25, 1.6, .55, .35, streak=2.); m = K.Mesh()
        if structure:
            for x in np.arange(-half, half + 1, 14.):
                for y in (-4.3, 4.3):
                    m.box((x, y, deck / 2 - .5), (.42, .10, deck - 1.), "Steel", .01); [m.box((x + q, y, deck / 2 - .5), (.05, .42, deck - 1.), "Steel", .01) for q in (-.2, .2)]; m.box((x, y, .15), (.7, .7, .3), "Steel", .03); [m.box((x + q * .55, y, deck - 1.45), (.09, .14, 1.35), "Steel", .01, shear=(q * .9, 0)) for q in (-1, 1)]
                m.box((x, 0, deck - .62), (.34, 9.4, .75), "Steel", .02)
            for y in (-4.3, -1.5, 1.5, 4.3):
                m.box((0, y, deck - .35 if abs(y) > 2 else deck - .2), (2 * half, .10, 1.0 if abs(y) > 2 else .5), "Steel", .01); m.box((0, y, deck + .16 if abs(y) > 2 else deck + .06), (2 * half, .34, .05), "Steel", .01); m.box((0, y, deck - .86 if abs(y) > 2 else deck - .46), (2 * half, .34, .05), "Steel", .01)
            for x in np.arange(-half, half, 1.9):
                [m.box((x, y, deck - .35), (.07, .14, .96), "Steel", .01) for y in (-4.36, 4.36)]
            for x in np.arange(-half, half, .62):
                m.box((x, 0, deck + .18), (.22, 8.2, .16), "Wood", .01)
            for y in (-.72, .72):
                m.box((0, y, deck + .34), (2 * half, .07, .15), "Rail", .01)
            m.box((0, -1.45, deck + .40), (2 * half, .09, .10), "Rail", .01)
            for x in np.arange(-half, half, 2.):
                [m.cyl((x, y, deck + .2), (x, y, deck + 1.25), .02, .02, "Steel", 6) for y in (-4.1, 4.1)]
            for z in (.75, 1.25):
                [m.cyl((-half, y, deck + z), (half, y, deck + z), .02, .02, "Steel", 6) for y in (-4.1, 4.1)]
            F.mesh_ob("elevated", m, dict(Steel=st, Wood=S("ElWood", (.09, .07, .055), .85, 0, .4, 5.), Rail=S("ElRail", (.35, .33, .31), .3, .9)), self.root, self.col)
        self.cars = []
        if train:
            c, w, L = K.Mesh(), K.Mesh(), self.CAR; W = 1.42; sec = [(-W, 0), (-W, 2.45), (-W * .86, 2.85), (-W * .45, 3.05), (W * .45, 3.05), (W * .86, 2.85), (W, 2.45), (W, 0)]; q = np.array([[[x, y, z + .95] for y, z in sec] for x in (-L / 2 + .2, L / 2 - .2)]); c.grid(q, "Skin", False); [c.box((sx * (L / 2 - .2), 0, 2.42), (.10, 2.8, 2.95), "Skin", .03) for sx in (-1, 1)]; c.box((0, 0, .85), (L - .5, 2.7, .35), "Under", .03); [c.box((x, 0, .55), (2.6, 2.3, .5), "Under", .05) for x in (-5, 5)]; c.box((0, 0, 4.12), (L * .7, 1.3, .2), "Under", .05)
            for sy in (-1, 1):
                [c.box((0, sy * (W + .012), z), (L - .6, .03, .05), "Rib", .008) for z in (1.15, 1.3, 1.45, 1.6)]
                for i, x in enumerate(np.linspace(-6.6, 6.6, 9)):
                    door = i % 3 == 1; w.box((x, sy * (W + .012), 2.72), (.62 if door else 1.12, .02, 1.05 if door else .82), "Win", .008); c.box((x, sy * (W + .006), 2.72), (.74 if door else 1.26, .02, 1.18 if door else .95), "Under", .005)
            mats = dict(Skin=S("ElTrain", (.52, .53, .54), .28, .92, .06, 1.4, .3, .6, streak=.2), Rib=S("ElRib", (.42, .43, .44), .25, .95), Under=S("ElUnder", (.03, .03, .032), .7), Win=F.light_mat("ElWindow", (1., .90, .72), (.02, .02, .02), 1.9))
            for i in range(self.N):
                o = F.mesh_ob(f"el_car{i}", c, mats, self.root, self.col); k = F.mesh_ob(f"el_win{i}", w, mats, o, self.col); self.lit(k, self.gain * (.9 + .2 * ((i * 7) % 3) / 3)); self.cars.append(o)
            self.hl = F.lamp("el_head", "SPOT", self.root, self.col, (1., .9, .72), .15, 900 * self.gain, spot_size=.6)
        g = K.rng(self.seed, 4); tb = (30. + self.JOINT + self.CAR * (np.arange(self.N) + .22)) / self.SPEED; self.tb = tb; self.pw = np.array([.55, 1., .5, .85, .4]); B, P, U, L = [], [], [], []
        for b, p in zip(tb, self.pw):
            n = int(950 * p); bb = b + g.exponential(.10, n); x = self.JOINT + self.SPEED * (bb - b); th = g.uniform(0, 2 * np.pi, n); sp = g.gamma(2.2, 1.25, n); B.append(bb); P.append(np.stack([x, np.full(n, -1.45), np.full(n, deck + .42)], -1)); U.append(np.stack([self.SPEED * .55 + sp * np.cos(th), sp * np.sin(th) * .8 - 1.1, g.uniform(-.8, 3.2, n) * p ** .5], -1)); L.append(g.uniform(.7, 2.3, n))
        self.sp = [np.concatenate(q) for q in (B, P, U, L)]; self.rib = self.ribbons("el_sparks"); self.arc = F.lamp("el_arc", "POINT", self.root, self.col, (.62, .78, 1.), .12); rb = np.repeat(tb, 7) + g.uniform(0, .25, 7 * len(tb)); self.fume = F.Volume("el_fume", K.Billow(K.Trail(rb, np.stack([self.JOINT + self.SPEED * (rb - np.repeat(tb, 7)), np.full(len(rb), -1.6), np.full(len(rb), deck + .5)], -1), g.normal(0, .5, (len(rb), 3)) + [3., -.4, .4], .12, .5, .8, 2.3, (.6, -.2, 0), 1.6, .45, thin=1.3), 1., .8, .7, voxel=.07), F.volume_mat("el_fume", (.8, .82, .86), .5), self.root, self.col)

    def flash(self, t):
        return float(sum(p * smooth(b, b + .035, t) * math.exp(-max(t - b, 0) / .11) for b, p in zip(self.tb, self.pw)))

    def at(self, t):
        for i, o in enumerate(self.cars):
            x = self.head(t) - self.CAR * (i + .5); self.put(o, TR((x, 0, self.z + .02), (.004 * math.sin(t * 5 + i), 0, 0))); o.hide_render = bool(abs(x) > 70); [setattr(k, "hide_render", o.hide_render) for k in o.children]
        if self.cars:
            self.hl.location = (self.head(t) + .2, 0, self.z + 1.6); self.hl.rotation_euler = (math.radians(86), 0, -math.pi / 2); self.hl.hide_render = bool(abs(self.head(t)) > 70)
        f = self.flash(t); x = self.JOINT + self.SPEED * float(np.clip(min((t - b for b in self.tb if t >= b), default=0.), 0, .5)); self.arc.location = (x, -1.75, self.z + .45); self.arc.data.energy = 9000 * f * self.gain; g = spark_ribbons(self.sp[0], self.sp[1], self.sp[2], t, self.sp[3], 1.5 * self.gain, shutter=1 / 30.)
        if f > .01:
            s = np.linspace(-1, 1, 9); g += [(np.stack([x + s * .22, np.full(9, -1.5), self.z + .42 + .05 * np.cos(s * 9 + t * 60)], -1)[None], np.full((1, 9, 3), 60 * f * self.gain) * [.8, .9, 1.], np.full((1, 9), .07)), (np.stack([x + s * 1.5, np.full(9, -1.6), np.full(9, self.z + .42)], -1)[None], (np.array([.55, .72, 1.]) * (1.1 * f * self.gain * np.cos(s * 1.57) ** 2)[:, None])[None], np.full((1, 9), 1.3))]
        self.draw(self.rib, g); self.fume.pose(t, self.frame)


def wheel(m, c, r, w, n=28):
    x, y, z = c; m.tube([(x - w / 2, y, z), (x - w * .42, y, z), (x + w * .42, y, z), (x + w / 2, y, z)], [r * .90, r, r, r * .90], "Tyre", n); [m.cyl((x + s * w * .44, y, z), (x + s * w * .53, y, z), r * .58, r * .50, "Rim", 20) for s in (-1, 1)]; [m.box((x + s * w * .52, y + r * .33 * math.cos(a), z + r * .33 * math.sin(a)), (.03, .09, .09), "Tyre", .01) for s in (-1, 1) for a in np.arange(6) * math.pi / 3]


def villain(kind):
    """Three own designs; +Y forward, origin on the ground under the middle. `needle`: long low coupe with a spine; `ram`: six-wheeled armoured carrier; `wasp`: narrow three-wheeler."""
    m, g = K.Mesh(), K.Mesh()
    if kind == "needle":
        P = [(0, y, z) for y, z in ((-2.65, .72), (-2.3, .70), (-1.2, .62), (0, .56), (1.2, .52), (2.4, .46), (2.95, .40))]; m.tube(P, [(.62, .12), (.86, .28), (.98, .36), (.96, .34), (.92, .30), (.78, .20), (.42, .09)], "Paint", 28, up=(0, 0, 1), power=3.2); g.tube([(0, y, z) for y, z in ((-1.9, .92), (-1.2, 1.02), (-.3, 1.05), (.6, .92), (1.1, .76))], [(.30, .06), (.56, .20), (.62, .24), (.56, .17), (.35, .05)], "Glass", 20, up=(0, 0, 1), power=2.6); m.box((0, -1.3, 1.22), (.09, 2.3, .28), "Paint", .03, taper=(.5, .55), shear=(0, -.3))
        for sx in (-1, 1):
            m.box((sx * .93, -1.65, .74), (.36, 1.5, .5), "Paint", .12, taper=(.8, .7)); wheel(m, (sx * .92, -1.65, .37), .37, .40); wheel(m, (sx * .86, 1.65, .34), .34, .28); m.cyl((sx * .28, -2.75, .55), (sx * .28, -2.5, .55), .075, .075, "Rim", 14)
        head, tail = [(-.62, 2.75, .47, .30, .035), (.62, 2.75, .47, .30, .035)], [(0, -2.66, .78, 1.2, .03)]
    elif kind == "ram":
        m.box((0, -.3, 1.45), (2.3, 5.0, 1.75), "Paint", .22, taper=(.80, .90)); m.box((0, 2.75, 1.2), (2.2, 1.5, 1.15), "Paint", .16, taper=(.86, .60), shear=(0, -.35)); m.box((0, 3.65, .78), (2.4, .35, .75), "Rim", .06, taper=(.9, .3), shear=(0, .25)); m.box((0, -.3, .72), (2.0, 6.0, .5), "Rim", .05); g.box((0, 2.12, 1.86), (1.72, .10, .42), "Glass", .03, shear=(0, -.12)); [g.box((sx * 1.07, 1.2, 1.88), (.06, 1.0, .34), "Glass", .02) for sx in (-1, 1)]; m.box((0, -.9, 2.42), (1.2, 2.2, .22), "Rim", .05)
        for sx in (-1, 1):
            [wheel(m, (sx * 1.02, y, .56), .56, .40) for y in (2.35, -.95, -2.25)]; [m.box((sx * 1.14, y, 1.22), (.34, 1.35, .10), "Rim", .03) for y in (2.35, -.95, -2.25)]; m.cyl((sx * .98, -2.5, 2.1), (sx * .98, -2.5, 3.0), .09, .09, "Rim", 12); [m.box((sx * 1.08, y, 1.5), (.08, .5, .8), "Rim", .02) for y in (-.2, -1.6)]
        head, tail = [(-.7, 3.52, 1.18, .22, .16), (.7, 3.52, 1.18, .22, .16)], [(-.85, -2.83, 1.2, .16, .30), (.85, -2.83, 1.2, .16, .30)]
    else:
        m.tube([(0, y, z) for y, z in ((-1.7, .70), (-1.1, .66), (-.2, .56), (.8, .50), (1.7, .46), (2.1, .42))], [(.10, .08), (.34, .30), (.46, .34), (.40, .27), (.24, .16), (.08, .05)], "Paint2", 22, up=(0, 0, 1), power=2.4); g.tube([(0, y, z) for y, z in ((-.9, .95), (-.3, 1.10), (.4, 1.0), (.9, .78))], [(.10, .04), (.30, .20), (.28, .16), (.10, .03)], "Glass", 16, up=(0, 0, 1)); wheel(m, (0, -1.25, .36), .36, .34)
        for sx in (-1, 1):
            wheel(m, (sx * .80, 1.15, .32), .32, .20); [m.cyl((sx * .3, 1.0 + q, .5), (sx * .72, 1.15, .34 + z), .028, .028, "Rim", 8) for q, z in ((0, .08), (.3, .08), (.1, -.08))]
        head, tail = [(0, 2.03, .47, .26, .06)], [(0, -1.72, .73, .16, .05)]
    H, L = K.Mesh(), K.Mesh(); [H.box((x, y, z), (w, .06, h), "Head", .01) for x, y, z, w, h in head]; [L.box((x, y, z), (w, .06, h), "Tail", .01) for x, y, z, w, h in tail]; return m, g, H, L, head


class VillainChase(F.Event):
    """An avenue crossing (along X) seen from about 150 m down a side street. Needle and wasp race through, the carrier trips and rolls out of view."""
    T, space, view, rest = 13.5, (-70, 70, -6, 6, 6), 150., "nothing (all have left behind the corner)"

    def build(self, trip_x=-13., v=19.):
        S = F.surface; mats = dict(Paint=S("VilPaint", (.012, .012, .014), .30, .35, .05, 1.5, .3, .6, coat=.8), Paint2=S("VilPaint2", (.10, .012, .010), .35, .3, .05, 1.5, .3, .6, coat=.7), Glass=S("VilGlass", (.004, .004, .005), .05, 0, 0., 1., 0.), Tyre=S("VilTyre", (.018, .018, .018), .8), Rim=S("VilRim", (.09, .09, .095), .42, .8), Head=F.light_mat("VilHead", (1., .88, .62), (.3, .3, .3), 45.), Tail=F.light_mat("VilTail", (1., .03, .01), (.1, .01, .01), 14.)); self.v = {}
        for k in ("needle", "wasp", "ram"):
            m, g, H, L, hd = villain(k); m.add(g); o = F.mesh_ob("vil_" + k, m, mats, self.root, self.col); a, b = F.mesh_ob("vil_h_" + k, H, mats, o, self.col), F.mesh_ob("vil_t_" + k, L, mats, o, self.col); self.lit(a, self.gain); self.lit(b, self.gain); la = F.lamp("vil_" + k, "SPOT", o, self.col, (1., .88, .62), .12, 14000 * self.gain, (0, hd[0][1] + .15, hd[0][2]), (0, hd[0][1] + 14, .1), spot_size=1.0, spot_blend=.7); self.v[k] = (o, a, b, la)
        self.trip, self.vr = trip_x, v; self.t1 = 4.4; self.sim = K.roll_sim(v=v); s = self.sim; g = K.rng(self.seed, 6); self.y0 = 1.2
        # sparks and dust while the body scrapes
        a = s[:, 3]; vy = np.gradient(s[:, 1], s[:, 0]); hard = (np.abs(np.sin(a)) > .55) | (np.cos(a) < -.2); k = np.nonzero(hard & (vy > 1.5) & (s[:, 2] < 1.7))[0]; j = g.choice(k, 1500); n = len(j); self.sp = (self.t1 + s[j, 0] + g.uniform(0, .008, n), np.stack([trip_x + s[j, 1] + g.uniform(-1, 1, n), self.y0 + g.uniform(-2.6, 2.6, n), np.full(n, .06)], -1), np.stack([vy[j] * g.uniform(.25, .95, n), g.normal(0, 1.6, n), g.gamma(2., .8, n)], -1), g.uniform(.25, .9, n)); self.rib = self.ribbons("vil_sparks")
        q = np.arange(0, min(4.5, s[-1, 0]), .05); x = trip_x + np.interp(q, s[:, 0], s[:, 1]); vv = np.interp(q, s[:, 0], vy); u = np.arange(3.5, self.t1, .03); xu = trip_x - v * (self.t1 - u); b = np.concatenate([u, self.t1 + q]); xx = np.concatenate([xu, x]); vx = np.concatenate([np.full(len(u), v), vv]); n = len(b); self.dust = F.Volume("vil_dust", K.Billow(K.Trail(b, np.stack([xx, self.y0 + g.uniform(-2, 2, n), np.full(n, .3)], -1), np.stack([vx * .3, g.normal(0, .5, n), g.uniform(.2, .9, n)], -1), .35, .85, np.clip(vx / 9, 0, 1) * 1.1, g.uniform(2.4, 4.4, n), (1.3, -.2, 0), 1.2, .25, floor=0., thin=1.15), 2., .8, .7, floor=0., voxel=.16), F.volume_mat("vil_dust", (.70, .66, .60), .55), self.root, self.col); m = K.Mesh(); [m.box((0, 0, 0), tuple(r), "Rim", .01) for r in ()]; self.bits = [F.mesh_ob(f"vil_bit{i}", K.Mesh().box((0, 0, 0), tuple(g.uniform(.08, .5, 3) * [1, 1, .25]), "Rim", .01), mats, self.root, self.col) for i in range(22)]; n = 22; self.bk = (self.t1 + g.uniform(.35, 1.8, n), g.uniform(.4, .85, n), g.normal(0, 1.8, n), g.uniform(1.5, 5.5, n), g.uniform(-9, 9, (n, 3)))

    def at(self, t):
        for k, x, y in (("needle", -58 + 25. * t, -1.6 + .5 * math.sin(t * .9)), ("wasp", -76 + 26.5 * t, 2.2 - .9 * float(smooth(2., 3.4, t)))):
            o = self.v[k][0]; self.put(o, TR((x, y, .0), (.004 * math.sin(t * 17), .03 * math.sin(t * 1.3), -math.pi / 2 + .03 * math.cos(t * .9)))); hid = t < 0 or abs(x) > 70; self.show(k, not hid)
        o = self.v["ram"][0]; u = t - self.t1; com = np.array([0, 0, 1.25])
        if u < 0:
            w = float(smooth(3.35, self.t1, t)); x = self.trip + self.vr * u; yaw = -math.pi / 2 * (1 - w) + .06 * w; T = TR((x, self.y0 + 1.1 * (1 - float(smooth(2.6, 4.3, t))), 1.25), (0, .13 * w, yaw)) @ TR(-com)
        else:
            s = self.sim; y, z, a = (float(np.interp(u, s[:, 0], s[:, i])) for i in (1, 2, 3)); x = self.trip + y; yaw = .06 + .30 * float(smooth(0, 2.5, u)); T = TR((x, self.y0, z), (0, 0, yaw)) @ TR((0, 0, 0), (0, .13 * max(0, 1 - u * 3) + a, 0)) @ TR(-com)
        self.put(o, T); self.show("ram", 0 <= t <= self.T and -70 < x < 70, 1 - float(smooth(self.t1 + .5, self.t1 + .75, t))); self.draw(self.rib, spark_ribbons(*self.sp[:3], t, self.sp[3], .9 * self.gain)); self.dust.pose(t, self.frame)
        tb, f, vy, vz, w = self.bk
        for i, o in enumerate(self.bits):
            a = t - tb[i]; o.hide_render = bool(a < 0 or t > self.T)
            if a >= 0:
                s = self.sim; x0 = self.trip + float(np.interp(tb[i] - self.t1, s[:, 0], s[:, 1])); tf = 2 * vz[i] / K.G + .15; q = min(a, tf); r = 1.4 * (1 - math.exp(-max(a - tf, 0) / .5)); self.put(o, TR((x0 + f[i] * 13 * (q + r * .5), self.y0 + vy[i] * (q + r * .4), max(.05, .5 + vz[i] * q - .5 * K.G * q * q)), tuple(w[i] * (q + r * .4))))

    def show(self, k, on, light=1.):
        for o in self.v[k]:
            o.hide_render = not bool(on)
        self.v[k][3].data.energy = 14000 * self.gain * light; self.lit(self.v[k][1], self.gain * light)


class SteamBurst(F.Event):
    """A street vent lets go: a hard jet for two seconds, then lazy billows that lean with the wind and clear."""
    T, space, view, rest = 12., (-4, 8, -4, 4, 13), 35., "vent stack"

    def build(self, wind=(1.5, .4), stack=True, power=1., lamp=True):
        g = K.rng(self.seed, 8); f = lambda t: np.interp(t, [0, .35, .8, 2.4, 3.6, 6.2, 7.4], [0, .15, 1., .85, .3, .12, 0]); z = 2.2 if stack else .1; c = np.arange(0, 7.4, .022); b = c[g.random(len(c)) < np.clip(f(c) * 1.6, 0, 1)]; n = len(b); s = f(b); U = np.stack([g.normal(0, .55, n) * (.5 + s), g.normal(0, .55, n) * (.5 + s), 2.2 + 11. * s * g.uniform(.75, 1.1, n) * power ** .5], -1); self.v = F.Volume("steam", K.Billow(K.Trail(b, np.tile([0, 0, z], (n, 1)), U, .20 + .1 * s, .62 + .35 * s, .5 + 1.1 * s, g.uniform(2.6, 4.8, n), (*wind, 0), 1.15, .55, thin=1.15, power=.72), 1.9, .55, .62, voxel=.11, limit=2.0e6, flow=lambda t: np.array([wind[0] * t * .8, wind[1] * t * .8, 1.4 * t])), F.volume_mat("steam", (.97, .97, .97), 2.2, .3), self.root, self.col)
        self.la = [F.lamp(f"steam{i}", "AREA", self.root, self.col, c, s, 0, p, q) for i, (p, q, c, s) in enumerate((((4.5, -5., 7.5), (0, 0, 5), (1., .76, .48), 2.), ((-5., -3., 3.2), (0, 0, 3.5), (1., .66, .36), 2.5), ((3., 7., 9.), (.6, 0, 6.5), (.80, .86, 1.), 2.)))] if lamp else []
        for o in self.la:                                    # light of the street that the steam catches: it must not also light the walls
            o.light_linking.receiver_collection = c_ = bpy.data.collections.new("SHOW_steam_rx"); c_.objects.link(self.v.ob)
        if stack:
            m = K.Mesh(); n = 9; [m.cyl((0, 0, z * i / n), (0, 0, z * (i + 1) / n), .24, .24, "A" if i % 2 else "B", 28) for i in range(n)]; m.cyl((0, 0, 0), (0, 0, .12), .42, .40, "C", 28); F.mesh_ob("vent", m, dict(A=F.surface("VentA", (.62, .16, .03), .55, 0, .1, 4.), B=F.surface("VentB", (.55, .55, .52), .55, 0, .1, 4.), C=F.surface("VentC", (.06, .06, .06), .7)), self.root, self.col)

    def at(self, t):
        self.v.pose(t, self.frame); e = float(window(t, .2, 1., 6.5, 10.5)) * self.gain
        for o, p in zip(self.la, (900, 520, 260)):
            o.data.energy = p * e


# ================================================================================================ Nocturne
class ClockStrike(F.Event):
    """Clock tower: with each stroke the dials swell and the belfry throws light into the mist. `strokes` 3..8, 2.1 s apart."""
    view, rest = 160., "tower with dim dials"; space = (-6, 6, -1, 10, 55)

    def build(self, strokes=6, height=48., tower=True, size=9., dial=None):
        import buildings as B
        self.n = int(np.clip(strokes, 3, 8)); self.T = 2. + 2.1 * self.n + 3.5; self.h, self.w = height, size; self.dial = dial or height * .69
        if tower:
            k = B.Kit("show_clock", seed=self.seed); p = self.world([[0, 0, 0]])[0]; k.add("clock_tower", at=tuple(p), yaw=math.atan2(self.M[1, 0], self.M[0, 0]), height=height, lod=1); k.build(self.col); print("SHOW clock lights", [(q["kind"], [round(v, 1) for v in q["pos"]]) for q in k.lights()][:6])
        c = (1., .74, .40); self.face = [F.lamp(f"clock{i}", "AREA", self.root, self.col, c, 3., 0, (size * .52 * a, size / 2 + size * .52 * b, self.dial), (size * 3 * a, size / 2 + size * 3 * b, self.dial - 9)) for i, (a, b) in enumerate(((0, -1), (1, 0), (-1, 0)))]; self.bel = F.lamp("belfry", "POINT", self.root, self.col, c, .7, 0, (0, size / 2, height * .84)); self.rib = self.ribbons("clock_rays")

    def swell(self, t):
        return float(sum(smooth(b, b + .13, t) * math.exp(-max(t - b, 0) / .75) for b in 2. + 2.1 * np.arange(self.n))) * (1 - float(smooth(self.T - 1.2, self.T, t)))

    def at(self, t):
        s = self.swell(t); g = self.gain
        for o in self.face:
            o.data.energy = 260 * s * g
        self.bel.data.energy = 3800 * s * g; G_ = []; c = np.array([0, self.w / 2, self.dial]); r = np.linspace(-1, 1, 15)
        if s > .003:
            G_ = [(np.stack([np.zeros(15), np.full(15, -.6), self.dial + r * R], -1)[None], (np.array([1., .72, .38]) * (a * s * g * np.cos(r * 1.57) ** 2)[:, None])[None], (R * np.sqrt(1 - r ** 2 * .98))[None]) for R, a in ((2.2, .85), (7., .16), (19., .035))]
            for q in (-1, 0, 1):                           # louvres throw shafts into the mist
                x = np.linspace(0, 1, 12); d = np.array([q * .95, -.75, -.10]); d /= np.linalg.norm(d); P = np.array([q * self.w * .3, 0, self.h * .84]) + d * (x * 34)[:, None]; G_.append((P[None], (np.array([1., .74, .42]) * (.13 * s * g * (1 - x) ** 1.7)[:, None])[None], (1.3 + 5.5 * x)[None]))
        self.draw(self.rib, G_)
