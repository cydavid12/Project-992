"""Showpieces: Miami, Alps, Norway ice hotel, Elysium."""
import math

import bpy
import numpy as np

import showpieces_core as K
import showpieces_fx as F
from showpieces_core import pose as TR, smooth, window
from showpieces_wild import Spray


# ================================================================================================ Miami
class HotelWave(F.Event):
    """Seafront hotel fronts light up one after another: tubes under the ledges from the pavement up, then the wash on the wall.
    fronts: [(x, y, yaw, width, height)] in local metres, yaw as in World/buildings (front faces -Y at yaw 0)."""
    T, space, view, rest = 14., (-9, 9, 0, 200, 14), 60., "dark tubes before, LIT afterwards (mode='surge': lit at 45 % before and after)"
    PAL = ((1., .16, .50), (.08, .80, .95), (1., .45, .10), (.45, .30, 1.), (.15, .95, .55), (1., .22, .16))

    def build(self, fronts=(), mode="dusk", floor_h=3.4, speed=17., first=1.5, building_neon=True):
        g = K.rng(self.seed, 1); self.mode = mode; self.f = []; mats = [F.light_mat(f"HotelTube{i}", c, tuple(.3 + .3 * q for q in c), 13.) for i, c in enumerate(self.PAL)]; order = sorted(range(len(fronts)), key=lambda i: fronts[i][1]); last = -1
        for i in order:
            x, y, yaw, w, h = fronts[i]; c = int(g.integers(0, 6)); c = (c + 1) % 6 if c == last else c; last = c; e = (c + int(g.integers(2, 5))) % 6; rows = []; nf = max(int((h - 1.) / floor_h), 1)
            for k in range(nf + 1):
                z = min(4.05 + k * floor_h, h - .25); m = K.Mesh(); q = .62 if k < nf else .10; m.tube([(-w * .47, -.05, z), (-w * .455, -q, z), (w * .455, -q, z), (w * .47, -.05, z)], .024, "T", 8); m.tube([(-w * .455, -q, z + .13), (w * .455, -q, z + .13)], .018, "T", 8) if k == nf else None; rows.append((F.mesh_ob(f"hotel{i}_{k}", m, dict(T=mats[c]), self.root, self.col), y / speed + first + .16 * k))
            m = K.Mesh(); [m.tube([(s * .42, -1.05, 4.6), (s * .42, -1.05, h + 1.3)], .024, "T", 8) for s in (-1, 1)]; m.tube([(-.42, -1.05, h + 1.3), (-.2, -1.05, h + 1.62), (.2, -1.05, h + 1.62), (.42, -1.05, h + 1.3)], .024, "T", 8); rows.append((F.mesh_ob(f"hotel{i}_fin", m, dict(T=mats[e]), self.root, self.col), y / speed + first + .16 * (nf + 2))); T = TR((x, y, 0), (0, 0, yaw)); [self.put(o, T) for o, _ in rows]; p = T @ np.array([0, -2.6, .5, 1.]); q = T @ np.array([0, 0, h * .8, 1.]); L = F.lamp(f"hotel{i}", "AREA", self.root, self.col, self.PAL[c], w * .55, 0, tuple(p[:3]), tuple(q[:3])); L.data.shape = "RECTANGLE"; L.data.size_y = .3; p2 = T @ np.array([0, -1.1, 4.0, 1.]); L2 = F.lamp(f"hotelb{i}", "AREA", self.root, self.col, self.PAL[c], w * .5, 0, tuple(p2[:3]), tuple((T @ np.array([0, -3., 0, 1.]))[:3])); self.f.append((rows, (L, L2), y / speed + first + .3))

        self.ctl = None
        if mode == "dusk" and building_neon:                 # the building kit's own tubes wait for the wave too
            self.ctl = F.X.obj("SHOW_hotel_clock", None, None, self.col); [self.gate(q, speed, first) for q in bpy.data.materials if q.node_tree and "neon" in q.name.lower()]

    def gate(self, m, speed, first):
        """Dark glass until the wave reaches the point's place along the street. Call after Kit.build and before apply_haze."""
        t = m.node_tree; o = t.get_output_node("CYCLES") or t.get_output_node("ALL"); old = o.inputs["Surface"].links[0].from_socket; N = F.X._N.__new__(F.X._N); N.t = t; k = t.nodes.new("ShaderNodeValue"); f = k.outputs[0].driver_add("default_value").driver; f.type = "SCRIPTED"; v = f.variables.new(); v.name = "c"; v.targets[0].id = self.ctl; v.targets[0].data_path = "location.x"; f.expression = "c"
        y = N("VectorMath", _out="Value", _set=dict(operation="DOT_PRODUCT"), i0=N("VectorMath", _set=dict(operation="SUBTRACT"), i0=N("NewGeometry", _out="Position"), i1=tuple(float(q) for q in self.M[:3, 3])), i1=tuple(float(q) for q in self.M[:3, 1])); a = N.m("SUBTRACT", N.m("SUBTRACT", k.outputs[0], first), N.m("MULTIPLY", y, 1 / speed)); t.links.new(N("MixShader", Fac=N.ramp(a, .1, 1.3), i1=N("BsdfPrincipled", Base_Color=(.35, .36, .37), Roughness=.15), i2=old), o.inputs["Surface"])

    def level(self, a):
        """Tube gain `a` seconds after its switch: one catch, a short dip, then a warm-up over two seconds."""
        v = float(.45 * window(a, 0, .06, .10, .24) + smooth(.34, .46, a) * (.62 + .38 * smooth(.5, 2.6, a))); return v if self.mode == "dusk" else .45 + .55 * float(window(a, 0, .7, 1.6, 4.2))

    def at(self, t):
        if self.ctl:
            self.ctl.location.x = t; self.ctl.update_tag()
        for rows, L, b in self.f:
            for o, c in rows:
                self.lit(o, self.level(t - c) * self.gain)
            for o, e in zip(L, (240, 130)):
                o.data.energy = e * self.level(t - b) * self.gain


class HeatLightning(F.Event):
    """Thunderheads 45 km out over the sea, lit from inside. No bolt, no sound. One soft pulse at a time, at least 0.9 s apart."""
    T, space, view, rest = 16., (-16000, 16000, -4000, 4000, 12500), 45000., "nothing (hold=True keeps the dark clouds)"

    def build(self, hold=False, width=26000., top=11500., density=.0007, ambient=1.):
        g = K.rng(self.seed, 2); self.hold = hold; P, R = [], []
        for cx, w, h in ((-.36, .26, .62), (-.20, .20, .85), (-.03, .30, 1.), (.17, .24, .52), (.33, .22, .74), (.50, .20, .38)):
            for i in range(58):
                z = g.uniform(0, 1) ** .85; r = w * width * (.26 - .11 * z + (.20 * max(z - .82, 0) / .18)); a = g.uniform(0, 6.283); q = math.sqrt(g.random()); P.append((cx * width + q * r * 1.25 * math.cos(a), q * r * .8 * math.sin(a), 900 + z * (h * top - 900))); R.append(w * width * g.uniform(.17, .30) * (1.1 - .35 * z))
        self.P, self.R = np.array(P), np.array(R); self.fl = []; t = 1.7
        while t < self.T - 2.6:
            c = self.P[g.integers(0, len(P))]; self.fl.append((t, np.array([c[0], c[1] * .3 + 700, np.clip(c[2], 2500, 8200)]), g.uniform(.45, 1.), g.uniform(1000, 2100), g.uniform(.16, .30))); t += g.uniform(.9, 2.3)
        k = self.gain; self.v = F.Volume("heat", K.Billow(self.puffs, 2600., .55, .36, voxel=140., limit=1.5e6, floor=500., flow=(6., 0, 5.)), F.volume_mat("heat", (.55, .57, .62), density, .4, (.72, .74, 1.), .0011 * k), self.root, self.col); self.la = F.lamp("heat", "POINT", self.root, self.col, (.78, .82, 1.), 1500., 0)

    @staticmethod
    def pulse(a, d):
        """Smooth rise in 70 ms, one soft re-brightening, long tail."""
        return float(smooth(0, .07, a) * (np.exp(-max(a, 0) / d) + .35 * window(a, d * .8, d * 1.3, d * 1.5, d * 3.2)))

    def puffs(self, t):
        W = np.zeros(len(self.P)); self.E = []
        for b, p, s, L, d in self.fl:
            e = s * self.pulse(t - b, d)
            if e > .002:
                q = ((self.P - p) ** 2).sum(1); W += e * (np.exp(-q / L ** 2) + .13 * np.exp(-q / (3.2 * L) ** 2)); self.E.append((e, p))
        k = 1. if self.hold else float(window(t, 0, 1.4, self.T - 1.6, self.T)); return self.P, self.R, np.full(len(self.P), k), W

    def at(self, t):
        self.v.pose(t, self.frame); e = sum(q[0] for q in self.E); self.la.data.energy = 0.
        if e > .002:
            self.la.location = tuple(sum(q[0] * q[1] for q in self.E) / e - np.array([0, 9000, 0])); self.la.data.energy = 8e8 * e * self.gain


def boat_mesh():
    """Nine-metre open sports boat with hard top; +Y ahead, z = 0 at the resting waterline."""
    m = K.Mesh(); s = np.linspace(0, 1, 26); y = -4.2 + 9.0 * s; bm = 1.28 * np.clip(1 - np.maximum(s - .45, 0) ** 2.1 * 3.45, .015, 1); keel = -.42 + .95 * np.maximum(s - .55, 0) ** 2 * 5.0 * .9; ch = -.10 + .62 * np.maximum(s - .3, 0) ** 1.6; sh = .78 + .36 * s ** 1.7; keel = np.minimum(keel, sh - .06); ch = np.minimum(ch, sh - .04); sec = []
    for q in ((0, 0), (.45, .5), (.90, 1.)):
        sec.append((q[0] * bm, keel + (ch - keel) * q[1]))
    sec += [(.97 * bm, ch + .03), (1.0 * bm, ch + (sh - ch) * .5), (1.02 * bm, sh), (.95 * bm, sh + .04), (.88 * bm, sh)]; hull = np.stack([np.stack([a, y, b], -1) for a, b in sec], 1); m.grid(hull, "Hull", True); m.grid(hull * [-1, 1, 1], "Hull", True, True); [m.raw(np.stack([(q * hull[0])[j] for j in range(8)] + [(0, y[0], sh[0])]), [[8, j, j + 1][::k] for j in range(7)], "Hull") for q, k in ((np.array([1, 1, 1]), 1), (np.array([-1, 1, 1]), -1))]
    d = np.stack([np.stack([k * .88 * bm, y, sh - (.55 if False else .02) + .10 * (1 - k * k)], -1) for k in np.linspace(-1, 1, 7)], 1); m.grid(d, "Deck", True, True); m.box((0, -1.3, .98), (1.7, 3.6, .30), "Dark", .08); m.box((0, .15, 1.35), (1.05, .9, .85), "Deck", .12, taper=(.85, .7)); m.box((0, .52, 1.95), (1.25, .10, .62), "Glass", .03, shear=(0, -.28)); m.box((0, -.55, 2.55), (1.9, 2.3, .09), "Hull", .035); [m.cyl((sx * .72, yy, 1.0), (sx * .80, yy - .1, 2.52), .028, .028, "Metal", 8) for sx in (-1, 1) for yy in (.35, -1.45)]; [m.box((0, yy, 1.32), (1.5, .5, .55), "Seat", .1) for yy in (-.95, -2.6)]
    for sx in (-.42, .42):
        m.box((sx, -4.5, .95), (.46, .72, .75), "Dark", .13, taper=(.8, .85)); m.box((sx, -4.45, .15), (.20, .34, 1.1), "Dark", .05)
    for sx in (-1, 1):
        m.tube([(sx * .9 * bm[j], y[j], sh[j] + .36) for j in range(13, 25)], .018, "Metal", 6); [m.cyl((sx * .9 * bm[j], y[j], sh[j]), (sx * .9 * bm[j], y[j], sh[j] + .36), .014, .014, "Metal", 6) for j in range(13, 25, 3)]
    for a, b, k in ((.35, -.2, 0), (-.35, -.35, 1)):         # crew: seen only as small dark figures
        m.tube([(a, b, 1.35), (a, b + .02, 1.65), (a, b + .03, 1.92)], [(.17, .12), (.22, .13), (.10, .08)], "Crew", 12, up=(0, 1, 0)); m.ball((a, b + .05, 2.10), (.095, .11, .13), "Crew", 12)
    return m


class BoatAground(F.Event):
    """A sports boat runs along the shore (+X), meets a sandbar, ploughs up it, heels and stops. The crew stand up unhurt (not animated)."""
    T, space, view, rest = 16., (-90, 30, -8, 8, 7), 110., "sandbar; afterwards the boat stays on it, heeled"
    V, HIT = 17., 4.2

    def build(self, boat=None, bar=True, length_scale=1.):
        g = K.rng(self.seed, 3); S = F.surface; mats = dict(Hull=S("BoatHull", (.72, .73, .73), .18, 0, .02, .8, .1, .8, coat=.6), Deck=S("BoatDeck", (.62, .60, .55), .5, 0, .05), Dark=S("BoatDark", (.03, .032, .036), .35, 0, .05), Glass=S("BoatGlass", (.01, .012, .014), .05, 0, 0.), Metal=S("BoatMetal", (.6, .6, .6), .2, 1.), Seat=S("BoatSeat", (.50, .34, .22), .7), Crew=S("BoatCrew", (.10, .12, .17), .8)); self.b = boat or F.mesh_ob("boat", boat_mesh(), mats, self.root, self.col)
        if boat:
            boat.parent = self.root
        dt = .01; v, x, a, X_, V_ = self.V, -self.V * self.HIT, 0., [], []
        for i in range(int(self.T / dt) + 2):
            X_.append(x); V_.append(v); f = 0 if x < 0 else 2.2 + 4.3 * min(x / 7., 1.); v = max(v - f * dt, 0.); x += v * dt
        self.X_, self.V_ = np.array(X_), np.array(V_); self.tt = np.arange(len(X_)) * dt; self.stop = float(self.tt[np.argmax(self.V_ <= 0)]); pos = lambda t: np.interp(t, self.tt, self.X_); vel = lambda t: np.interp(t, self.tt, self.V_)
        n = 170000; b = g.uniform(-3, self.HIT + 1.1, n); w = vel(np.maximum(b, 0)); sx = g.choice([-1, 1], n); ahead = g.uniform(-2.2, 1.6, n); x0 = np.where(b < 0, -self.V * self.HIT + self.V * b, pos(b)) + ahead; U = np.column_stack([w * g.uniform(.25, .75, n), sx * w * g.gamma(3., .085, n), w * g.gamma(3., .048, n)]); k = g.random(n) < (w / self.V) ** 1.5; A = [np.column_stack([x0, sx * 1.15, np.full(n, .1)])[k], U[k], b[k], g.gamma(2., .0055, n)[k] + .006]; m = 60000; b2 = self.HIT + g.exponential(.42, m); w2 = vel(b2); y2 = g.normal(0, 1.0, m); B = [np.column_stack([pos(b2) + g.uniform(-1.5, 3., m), y2, np.full(m, .15)]), np.column_stack([w2 * g.uniform(.2, .95, m), y2 * 1.6 + g.normal(0, 1.3, m), w2 * g.gamma(2.2, .16, m)]), b2, g.gamma(2., .008, m) + .006]; P, U, b, r = (np.concatenate([q, z]) for q, z in zip(A, B)); self.sp = Spray(b, P, U, np.full(len(b), 5.), r, .35, (2.5, 1., 0), .0, .1); self.nw = len(A[2]); self.pt = F.Points("boat_spray", F.water_mat("boat_spray"), self.root, self.col); self.sand = F.Points("boat_sand", F.water_mat("boat_sand", (.34, .27, .18), soft=.9), self.root, self.col)
        q = g.integers(0, self.nw, 230); q = np.concatenate([q, g.integers(self.nw, len(b), 70)]); self.v = F.Volume('boat_mist', K.Billow(K.Trail(b[q], P[q], U[q] * .8, .16, .55, .55, g.uniform(.8, 1.9, 300), (2.5, 1., 0), 1.6, -.5, thin=1.1), 1., .7, .7, floor=0., voxel=.09, limit=2e6), F.volume_mat('boat_mist', (.98, .98, .98), .9, .3), self.root, self.col)
        m, n = F.new("SHOW_Wake")
        if n:
            p = n("TexCoord", _out="Object"); a = F.geo(n, "foam"); q = n("TexNoise", Vector=p, Scale=1.4, Detail=9., Roughness=.72); n.out(n("MixShader", Fac=n.m("MULTIPLY", n.ramp(n.m("ADD", q, n.m("MULTIPLY", a, .55)), .66, .86), n.ramp(a, .02, .4)), i1=n("BsdfTransparent"), i2=n("BsdfDiffuse", Color=(.86, .89, .90)))); m["p992_nohaze"] = True
        self.wx, self.wy = np.meshgrid(np.linspace(-95, 22, 240), np.linspace(-13, 13, 50), indexing="ij"); i = np.arange(240 * 50).reshape(240, 50); self.wake = F.X.obj("SHOW_boat_wake", F.X.raw_mesh("SHOW_boat_wake", np.stack([self.wx, self.wy, 0 * self.wx + .10], -1).reshape(-1, 3), np.stack([i[:-1, :-1], i[1:, :-1], i[1:, 1:], i[:-1, 1:]], -1).reshape(-1, 4), [m], attrs=dict(foam=np.zeros(12000))), self.root, self.col); self.wake.visible_shadow = False; self.pos, self.vel = pos, vel
        if bar:
            N = K.noise3(48, 3); x, y = np.meshgrid(np.linspace(-14, 46, 150), np.linspace(-13, 13, 80), indexing="ij"); z = .62 * np.exp(-((x - 17) / 15) ** 2 - (y / 6.5) ** 2) - .30 + .05 * N[(x * 1.1).astype(int) % 48, (y * 1.1).astype(int) % 48, 0]; q, n = F.new("SHOW_Sandbar")
            if n:
                zz = n("SeparateXYZ", _out="Z", Vector=n("TexCoord", _out="Object")); a = n("TexNoise", Vector=n("TexCoord", _out="Object"), Scale=1.5, Detail=7.); h = n.m("ADD", zz, n.m("MULTIPLY", n.m("SUBTRACT", a, .5), .12)); n.out(n("BsdfPrincipled", Base_Color=n.mix(n.ramp(h, .08, .26), (.17, .13, .085), (.50, .42, .30)), Roughness=n.m("SUBTRACT", .92, n.m("MULTIPLY", n.ramp(h, .20, .06), .7)), Normal=n("Bump", Strength=.4, Distance=.04, Height=a)))
            F.mesh_ob("sandbar", K.Mesh().grid(np.stack([x, y, z], -1), "S"), dict(S=q), self.root, self.col)

    def at(self, t):
        x, v = float(self.pos(t)), float(self.vel(t)); on = float(smooth(self.HIT, self.HIT + 1.1, t)); a = max(t - self.stop, 0); run = v / self.V; bump = run * (1 - on); pit = .055 * run * (1 - on) + on * (.095 + .02 * math.exp(-a * 1.4) * math.cos(a * 5)) + bump * .018 * math.sin(t * 6.1); roll = bump * .03 * math.sin(t * 3.3) + .20 * float(smooth(self.HIT + .7, self.stop + .9, t)) + .035 * math.exp(-a * 1.3) * math.sin(a * 4.5) * on; z = .22 * run * (1 - on) + bump * .07 * math.sin(t * 5.2) + .42 * on; self.put(self.b, TR((x, 0, z), (pit, 0, 0)) @ np.eye(4) if False else TR((x, 0, z), (0, 0, -math.pi / 2 + .13 * float(smooth(self.HIT + .4, self.stop, t)))) @ TR((0, 0, 0), (pit, roll, 0)))
        self.v.pose(t, self.frame); p, u, r, a_, i = self.sp.at(t); w = (i < self.nw) | (i % 3 == 0); self.pt.set(p[w], r[w]); self.sand.set(p[~w], r[~w] * .8); X_, Y_ = self.wx, self.wy; tb = np.where(X_ < 0, X_ / self.V + self.HIT, np.interp(X_, self.X_[:int(self.stop * 100)], self.tt[:int(self.stop * 100)])); q = t - tb - .24; ok = (q > 0) & (X_ < x - 1.5); q = np.maximum(q, 0); half = .9 + 1.7 * q ** .55; core = np.exp(-(Y_ / half) ** 4) * np.exp(-q / 5.) + .75 * np.exp(-((np.abs(Y_) - 1.3 - 2.0 * q) / (.35 + .20 * q)) ** 2) * np.exp(-q / 2.2); f = np.where(ok, core, 0); self.wake.data.attributes["foam"].data.foreach_set("value", f.astype(np.float32).ravel()); self.wake.data.update()


# ================================================================================================ Alps
class PowderSlide(F.Event):
    """Loose-snow slide on a far ridge face that looks towards -Y: a short crack, a white front that grows, a cloud that hangs and thins."""
    T, space, view, rest = 20., (-230, 230, -760, 40, 90), 1700., "snow face"

    def build(self, ground=None, run=620., slope=.68, top=0.):
        g = K.rng(self.seed, 4); self.g = ground or (lambda x, y: np.asarray(y, float) * slope); n = 460; b = np.sort(1. + 9.5 * g.random(n) ** .9); a = b - 1.; s = 3.3 * a ** 2; s = run * (1 - np.exp(-s / run * 1.2)); w = 20 + .24 * s; x = g.normal(0, .55, n) * w + 26 * np.sin(s / 150.) ; y = -s * g.uniform(.80, 1.0, n); v = np.gradient(s, a + np.arange(n) * 1e-6); v = np.clip(v, 2, 46); r0 = 4.5 + .022 * s; X_ = np.column_stack([x, y, self.g(x, y) + r0 * .4]); U = np.column_stack([g.normal(0, 1.5, n), -v * .50, -v * .28]); self.v = F.Volume("powder", K.Billow(K.Trail(b, X_, U, r0, 6.2, g.uniform(.7, 1.1, n), g.uniform(6., 8.8, n) * np.clip((20 - b) / 9., .5, 1.05), (2.2, .4, 0), .33, .55, thin=1.0, power=.72, floor=self.g), 34., .40, .60, voxel=2.0, limit=2.6e6, flow=lambda t: np.array([2.2 * t, -7 * t, 1.5 * t])), F.volume_mat("powder", (.985, .99, 1.), .16, .3), self.root, self.col)

    def at(self, t):
        self.v.pose(t, self.frame)


class AlpenglowSurge(F.Event):
    """The sun finds a gap under the cloud: red light on `peaks` only, then the earth's shadow climbs them. sun_az: compass bearing of the sun in scene radians (0 = +Y, clockwise)."""
    T, space, view, rest = 20., (0, 0, 0, 0, 0), 5000., "peaks in their ordinary dusk light"

    def build(self, peaks=(), sun_az=math.pi * 1.2, z0=0., z1=1500., strength=5., alt=.012):
        c = bpy.data.collections.new("SHOW_alpenglow_peaks"); [c.objects.link(o) for o in peaks]; self.d = np.array([math.sin(sun_az), math.cos(sun_az), 0]); self.alt, self.st = alt, strength; self.la = F.lamp("alpenglow", "SUN", None, self.col, (1., .30, .13)); self.la.data.angle = .012; self.la.light_linking.receiver_collection = c; v = self.d + np.array([0, 0, alt]); from mathutils import Vector
        self.la.rotation_euler = Vector(v).to_track_quat("Z", "Y").to_euler(); self.z = (z0, z1); m, n = F.new("SHOW_EarthShadow")
        if n:
            n.out(n("BsdfDiffuse", Color=(0., 0., 0.)))
        L = 14000.; s = np.array([-self.d[1], self.d[0], 0]); o = np.mean([np.array(p.matrix_world @ (sum((Vector(q) for q in p.bound_box), Vector()) / 8)) for p in peaks], 0) if peaks else np.zeros(3); self.o = o * [1, 1, 0] + self.d * L; q = np.array([self.o - s * 12000, self.o + s * 12000, self.o + s * 12000 + [0, 0, 1.], self.o - s * 12000 + [0, 0, 1.]]); self.w = F.X.obj("SHOW_earth_shadow", F.X.raw_mesh("SHOW_earth_shadow", q - self.o, [[0, 1, 2, 3]], [m]), None, self.col); self.L = L; w = self.w; w.visible_camera = w.visible_diffuse = w.visible_glossy = w.visible_transmission = w.visible_volume_scatter = False

    def line(self, t):
        """Height of the shadow edge on the peaks in metres."""
        return self.z[0] + (self.z[1] - self.z[0]) * float(smooth(8., 19.2, t)) ** 1.15

    def at(self, t):
        e = float(smooth(.3, 5.5, t) * (1 - smooth(18., 19.8, t))); self.la.data.energy = self.st * e * self.gain; q = float(smooth(5, 18, t)); self.la.data.color = (1., .36 - .13 * q, .17 - .07 * q); self.la.hide_render = e < 1e-3; self.w.hide_render = e < 1e-3; self.w.location = tuple(self.o); self.w.scale = (1, 1, max(self.line(t) + self.L * self.alt, 1.))


class BobsleighRun(F.Event):
    """Ice channel beside the road (+Y) with a banked bend; a four-man sled comes from behind and overtakes in a spray of ice."""
    T, space, view, rest = 7.5, (-4, 5, -40, 175, 3.4), 22., "the ice track"
    V, Y0 = 27., -38.

    @staticmethod
    def line(y):
        return 1.8 * np.cos((np.asarray(y, float) - 34) / 22.)

    def bank(self, y):
        d = .5; c = (self.line(y + d) - 2 * self.line(y) + self.line(y - d)) / d ** 2; return np.arctan(self.V ** 2 * c / K.G)       # riding angle for no side force

    def build(self, track=True, y1=175., ground=0.):
        S = F.surface; mats = dict(Ice=S("TrackIce", (.70, .82, .89), .16, 0, .35, 1.6, .7, .62, .6, streak=.25, sss=.2), Conc=S("TrackConcrete", (.36, .36, .35), .85, 0, .3, .8), Wood=S("TrackWood", (.23, .15, .09), .8, 0, .4, 3.), Shell=S("SledShell", (.035, .16, .20), .2, 0, .02, 1., .1, coat=1.), Shell2=S("SledStripe", (.80, .55, .08), .25, 0, .02, 1., .1, coat=1.), Steel=S("SledSteel", (.6, .6, .62), .2, 1.), Suit=S("SledSuit", (.05, .055, .07), .6), Helm=S("SledHelmet", (.75, .74, .70), .15, 0, 0., 1., .1, coat=1.), Visor=S("SledVisor", (.01, .01, .012), .05), Snow=S("TrackSnow", (.82, .86, .91), .8, 0, .5, .9, .2, sss=.3))
        self.zb = ground - .22
        if track:
            y = np.linspace(-60, y1, 430); x = self.line(y); b = self.bank(y); a = np.linspace(-1, 1, 25); sec = np.stack([.78 * np.sign(a) * np.minimum(np.abs(a) / .62, 1) + 0 * a, .95 * np.clip((np.abs(a) - .48) / .52, 0, 1) ** 1.7], -1); R = np.zeros((430, 25, 3)); lift = .44 + 1.75 * np.clip(-np.outer(np.sin(b), np.sign(a)) * 1.25, 0, 1.1); R[..., 0] = x[:, None] + sec[:, 0]; R[..., 1] = y[:, None]; R[..., 2] = self.zb + sec[:, 1] * lift; m = K.Mesh(); m.grid(R, "Ice", True, True); out = lambda k, s: np.stack([np.stack([R[:, k, 0] + s * q, y, z], -1) for q, z in ((0, R[:, k, 2]), (.03, R[:, k, 2] + .035), (.17, R[:, k, 2] + .035), (.20, R[:, k, 2]), (.24, 0 * y + ground - .3))], 1); m.grid(out(0, -1), "Conc", True, False); m.grid(out(24, 1), "Conc", True, True); [m.box((float(self.line(q)) - 1.05, q, ground + 1.05), (.10, .16, 2.1), "Wood", .02) for q in np.arange(92, 150, 4.)]
            q = np.arange(92, 150.1, 1.); m.grid(np.stack([np.stack([self.line(q) + a_, q, 0 * q + ground + z], -1) for a_, z in ((-1.2, 2.10), (-.2, 2.42), (.35, 2.50), (.35, 2.44), (-.2, 2.36), (-1.2, 2.04))], 1), "Wood", False); F.mesh_ob("bob_track", m, mats, self.root, self.col); N = K.noise3(48, 6); u, w = np.meshgrid(np.linspace(-1, 1, 21), np.linspace(-60, y1, 260), indexing="ij"); z = ground + .16 * np.exp(-((np.abs(u) * 2.6 - 1.25) / .55) ** 2) + .16 * N[(u * 9).astype(int) % 48, (w * .9).astype(int) % 48, 0] * .6 - .04; z = np.where(np.abs(u * 2.6) < .95, ground - .7, z); F.mesh_ob("bob_snow", K.Mesh().grid(np.stack([u * 2.6 + self.line(w), w, z], -1), "Snow", True), mats, self.root, self.col)
        m = K.Mesh(); m.tube([(0, y, z) for y, z in ((-1.55, .34), (-1.3, .36), (-.4, .37), (.6, .37), (1.2, .34), (1.62, .27), (1.86, .20))], [(.29, .17), (.33, .24), (.34, .26), (.33, .26), (.27, .21), (.16, .12), (.03, .02)], "Shell", 28, power=2.6); m.tube([(0, y, z) for y, z in ((-1.32, .365), (-.4, .375), (.62, .375))], [(.334, .06), (.346, .06), (.336, .06)], "Shell2", 28); m.box((0, -.42, .60), (.46, 1.75, .06), "Suit", .02)
        for i, yy in enumerate((.36, -.12, -.60, -1.08)):
            dz = .02 * (i == 0); m.ball((0, yy, .62), (.21, .24, .16), "Suit", 16); m.ball((0, yy + .10, .79 + dz), (.125, .15, .135), "Helm", 20); m.box((0, yy + .225, .80 + dz), (.17, .06, .07), "Visor", .025)
        for sx in (-1, 1):
            [m.tube([(sx * .31, yy - .55, .05), (sx * .31, yy - .4, .012), (sx * .31, yy + .4, .012), (sx * .31, yy + .55, .06)], .012, "Steel", 8) for yy in (-.95, 1.0)]; [m.cyl((sx * .31, yy, .02), (sx * .22, yy, .24), .02, .03, "Steel", 8) for yy in (-1.1, -.8, .85, 1.15)]
        self.sled = F.mesh_ob("bobsled", m, mats, self.root, self.col); g = K.rng(self.seed, 5); n = 26000; b = g.uniform(0, self.T - .85, n); y = self.Y0 + self.V * b; bk = np.abs(np.sin(self.bank(y))); k = g.random(n) < .22 + .9 * bk; b, y = b[k], y[k]; n = len(b); T_ = [self.frame_at(q) for q in y]; M = np.array(T_); P = np.einsum("nij,nj->ni", M[:, :3, :3], np.column_stack([g.choice([-.31, .31], n), g.uniform(-1.4, -.6, n), np.full(n, .02)])) + M[:, :3, 3]; U = M[:, :3, 1] * self.V * g.uniform(.35, .8, n)[:, None] + g.normal(0, .7, (n, 3)) + M[:, :3, 2] * g.gamma(2, .6, n)[:, None]; self.sp = Spray(b, P, U, g.uniform(.2, .8, n), g.gamma(2., .0022, n) + .0015, 1.6, (0, 0, 0), ground); self.pt = F.Points("bob_ice", F.water_mat("bob_ice"), self.root, self.col)

    def frame_at(self, y):
        b = float(self.bank(y)); x = float(self.line(y)); h = -math.atan(float(self.line(y + .5) - self.line(y - .5))); s = math.sin(b); r = np.clip(-s, -1, 1) * .62; z = self.zb + .95 * max(abs(r) / .62 - .0, 0) ** 1.7 * .5 * (.44 + 1.75 * min(abs(s) * 1.25, 1.1)); return TR((x + r * .85, y, z), (0, b * .92, h))

    def at(self, t):
        y = self.Y0 + self.V * t; self.put(self.sled, self.frame_at(y) @ TR((0, 0, .004 * math.sin(t * 90)))); self.sled.hide_render = bool(t < 0 or t > self.T); p, v, r, a, i = self.sp.at(t); self.pt.set(p, r)


# ================================================================================================ Norway
class IceHotelGlow(F.Event):
    """Three snow vaults with ice-block fronts. Lamps inside pass slowly from cold blue through violet to warm and back."""
    T, space, view, rest = 18., (-20, 20, -4, 26, 8), 70., "hotel with a low blue light"

    def build(self, base=.30):
        self.base = base; m, n = F.new("SHOW_IceBlocks")
        if n:
            p = n("TexCoord", _out="Object"); s = n.t.nodes.new("ShaderNodeSeparateXYZ"); n.t.links.new(p, s.inputs[0]); uv = n("CombineXYZ", X=s.outputs[0], Y=s.outputs[2]); wob = n("VectorMath", _set=dict(operation="ADD"), i0=uv, i1=n("VectorMath", _set=dict(operation="SCALE"), i0=n("TexNoise", _out="Color", Vector=p, Scale=1.6), Scale=.05)); br = n("TexBrick", _out="Fac", Vector=wob, Scale=1., Mortar_Size=.045, Mortar_Smooth=.6, Brick_Width=.82, Row_Height=.42); cl = n("TexNoise", Vector=p, Scale=3.4, Detail=7., Roughness=.68); tone = n("TexBrick", _out="Color", Vector=wob, Scale=1., Mortar_Size=0., Brick_Width=.82, Row_Height=.42, Color1=(.35, .35, .35), Color2=(1.35, 1.35, 1.35)); g = F.geo(n, "near"); e = n.m("MULTIPLY", n.m("MULTIPLY", n.m("SUBTRACT", 1.05, n.m("MULTIPLY", br, .95)), n.m("ADD", .18, n.m("MULTIPLY", n.ramp(cl, .32, .68), 1.1))), n.m("MULTIPLY", g, n.attr("lit"))); e = n.m("MULTIPLY", e, n("SeparateXYZ", _out="X", Vector=tone)); n.out(n("BsdfPrincipled", Base_Color=(.60, .72, .80), Roughness=.16, Emission_Color=n.attr("tint", "Color"), Emission_Strength=e, Normal=n("Bump", Strength=.5, Distance=.03, Height=n.m("SUBTRACT", cl, br)))); m["p992_nohaze"] = True
        snow = F.surface("VaultSnow", (.80, .84, .90), .85, 0, .6, .7, .25, .8, sss=.35); door = F.surface("HotelDoor", (.16, .085, .04), .7, 0, .4, 3.); N = K.noise3(64, 7); self.fr, self.la = [], []
        for i, (x, w, h, d, y) in enumerate(((0., 9.6, 5.9, 20, 0.), (-10.6, 7., 4.2, 15, 1.6), (10.2, 7.4, 4.5, 16, 1.2))):
            a = np.linspace(-1, 1, 61); c = 2.35; arc = lambda k, h_=h, w_=w: np.stack([a * w_ / 2 * k, h_ * k * (math.cosh(c) - np.cosh(c * a)) / (math.cosh(c) - 1)], -1); th = 1.0; s = np.linspace(0, 1, 44); O = np.stack([a * (w / 2 + th), (h + th * .75) * (math.cosh(c) - np.cosh(c * a)) / (math.cosh(c) - 1)], -1); nz = N[(s[:, None] * 47).astype(int) % 64, (np.abs(a)[None] * 23 + a[None] * 9 + 30).astype(int) % 64, i]; V = np.zeros((44, 61, 3)); V[..., 0] = x + O[None, :, 0] * (1 + .04 * nz); V[..., 1] = y + s[:, None] * d - .55; V[..., 2] = O[None, :, 1] * (1 + .065 * nz) * (1 - .6 * s[:, None] ** 14) - .1; M = K.Mesh(); M.grid(V, "Snow", True, True); A = arc(1.); rim = np.stack([np.column_stack([x + O[:, 0], np.full(61, y - .55), O[:, 1] - .1]), np.column_stack([x + (O[:, 0] * .55 + A[:, 0] * .45), np.full(61, y - .68), O[:, 1] * .55 + A[:, 1] * .45 - .1]), np.column_stack([x + A[:, 0], np.full(61, y - .50), A[:, 1] - .1]), np.column_stack([x + A[:, 0], np.full(61, y + .2), A[:, 1] - .1])]); M.grid(rim, "Snow", True); M.box((x, y + .02, 1.10), (1.5, .16, 2.2), "Door", .04); M.box((x, y - .10, 2.32), (2.0, .3, .22), "Snow", .08); [M.box((x + q * .95, y - .1, 1.1), (.26, .3, 2.4), "Snow", .08) for q in (-1, 1)]; F.mesh_ob(f"icehotel{i}", M, dict(Snow=snow, Door=door), self.root, self.col); r = np.linspace(.0, 1, 26); W = np.stack([A[None, :, 0] * r[:, None], np.zeros((26, 61)), A[None, :, 1] * r[:, None]], -1) + [0, .1, -.05]; near = np.exp(-((W[..., 0] / (w * .34)) ** 2 + ((W[..., 2] - h * .35) / (h * .42)) ** 2)) * .8 + .25; k = np.arange(26 * 61).reshape(26, 61); o = F.X.obj(f"SHOW_iceblocks{i}", F.X.raw_mesh(f"SHOW_iceblocks{i}", W.reshape(-1, 3), np.stack([k[:-1, :-1], k[:-1, 1:], k[1:, 1:], k[1:, :-1]], -1).reshape(-1, 4), [m], attrs=dict(near=near.ravel())), self.root, self.col); o.location = (x, y, 0); self.fr.append(o); self.la.append(F.lamp(f"icehotel{i}", "AREA", self.root, self.col, (.2, .5, 1.), w * .5, 0, (x, y - .35, h * .45), (x, y - 6, 0)))
        L = K.Mesh(); [L.ball((sx * (1.9 + .55 * k), -2.4 - 2.6 * k, .34), (.24, .24, .30), "L", 14) for sx in (-1, 1) for k in range(4)]; self.lan = F.mesh_ob("icelanterns", L, dict(L=F.light_mat("IceLantern", (1., .50, .16), (.6, .6, .6), 2.6)), self.root, self.col); self.lit(self.lan, self.gain); [F.lamp(f"icelan{sx}{k}", "POINT", self.root, self.col, (1., .5, .16), .2, 14 * self.gain, (sx * (1.9 + .55 * k), -2.4 - 2.6 * k, .7)) for sx in (-1, 1) for k in range(4)]

    def tint(self, t, i):
        q = t - .45 * abs(i) ; a = float(smooth(2., 7., q) * (1 - smooth(11.5, 17., q))); C = np.array([[.05, .30, 1.], [.42, .16, 1.], [1., .42, .16]]); u = a * 2; c = C[0] * max(1 - u, 0) + C[1] * (1 - abs(u - 1)) + C[2] * max(u - 1, 0); return c, self.base + (1 - self.base) * float(smooth(1., 6., q) * (1 - smooth(12., 17.2, q)))

    def at(self, t):
        for i, (o, l) in enumerate(zip(self.fr, self.la)):
            c, e = self.tint(t, i); o["tint"] = [float(q) for q in c]; self.lit(o, 1.25 * e * self.gain); l.data.color = tuple(float(q) for q in c / c.max()); l.data.energy = (900 if i == 0 else 500) * e * self.gain


# ================================================================================================ Elysium
class RisingFall(F.Event):
    """A waterfall slows, hangs, climbs back over its lip for some seconds and falls again. `clock(t)` drives any other water in step."""
    T, space, view, rest = 18., (-14, 14, -10, 8, 60), 150., "the falling water (closes over 60 s together with the event)"

    def build(self, height=46., width=13., cliff=True, loop=60.):
        g = K.rng(self.seed, 6); self.h, self.w = height, width; tf = math.sqrt(2 * height / K.G) * 1.12; q = np.arange(0, self.T + .001, .02); self.q = q; self.w_ = np.array([1 - 1.62 * float(window(x, 3.2, 6.6, 10.6, 14.2)) for x in q]); self.I = np.concatenate([[0], np.cumsum((self.w_[1:] + self.w_[:-1]) * .01)]); total = loop - (self.T - self.I[-1]); self.tf = total / max(round(total / tf), 1); n = 150000; self.ph0 = g.random(n); k = 70; c = g.uniform(-.5, .5, k); s = g.integers(0, k, n); self.x = np.clip(c[s] + g.normal(0, .022, n), -.5, .5); self.lag = g.normal(0, .5, n); self.sp = g.normal(0, 1, (n, 3)); self.vy = 2.6 + .5 * g.normal(size=n) * .4; self.r = g.gamma(2.2, .022, n) + .02; self.jit = (np.sin(c * 40)[s] * .5 + .5) * .05; self.pt = F.Points("rising_fall", F.water_mat("rising_fall", (.90, .95, .98), soft=.5), self.root, self.col); m = 90; b = g.random(m); self.ms = (b, g.normal(0, .42, m) * width, g.uniform(-6, 1, m), g.uniform(.6, 1.2, m)); self.v = F.Volume("fall_mist", K.Billow(self.mist, 6., .8, .7, floor=0., voxel=.5, limit=1.6e6, flow=lambda t: np.array([.5 * t, -.3 * t, .8 * self.clock(t)])), F.volume_mat("fall_mist", (.95, .97, .98), .16, .4), self.root, self.col)
        if cliff:
            N, Bn = K.noise3(96, 12), K.noise3(96, 13, True); x, s = np.linspace(-48, 48, 260), np.linspace(0, 1, 170); X_, S_ = np.meshgrid(x, s, indexing="ij"); f = lambda M, a, b_, h_: K.sample_axes(M, x * a + h_, s * height * b_ + h_, np.array([h_ * 1.7]))[..., 0]; up = np.minimum(S_ / .8, 1); bk = np.maximum(S_ - .8, 0) / .2; gap = np.exp(-(X_ / (width * (.62 + .12 * (S_ - .5)))) ** 4); Y_ = 1.6 - 3.0 * f(Bn, .22, .10, 3.) - 1.2 * f(Bn, .7, .42, 7.) + 2.4 * f(N, .07, .05, 1.) - 5.5 * (1 - gap) * (.6 + .4 * f(N, .05, 0, 9.)) + 45 * bk ** 1.4 + 2.5 * gap - 3 * (1 - up) ** 2; Z_ = (height + (4.5 + 3.5 * f(N, .09, 0, 5.) - 3.5 * np.abs(f(Bn, .30, 0, 2.))) * (1 - gap) - .5 * gap) * up + bk * (7 + 3 * f(N, .12, 2., 2.)) * (1 - .8 * gap) - .5; i = np.arange(X_.size).reshape(X_.shape); m, n_ = F.new("SHOW_FallCliff")
            if n_:
                p = n_("NewGeometry", _out="Position"); nz = n_("SeparateXYZ", _out="Z", Vector=n_("NewGeometry", _out="Normal")); a = n_("TexNoise", Vector=p, Scale=.35, Detail=9., Roughness=.65); w = F.geo(n_, "wet"); rock = n_.mix(a, (.075, .070, .062), (.23, .21, .185)); rock = n_.mix(n_.m("MULTIPLY", w, .75), rock, (.022, .024, .022)); moss = n_.ramp(n_.m("ADD", nz, n_.m("MULTIPLY", a, .55)), .42, .72); n_.out(n_("BsdfPrincipled", Base_Color=n_.mix(moss, rock, n_.mix(a, (.030, .060, .014), (.075, .115, .028))), Roughness=n_.m("SUBTRACT", .9, n_.m("MULTIPLY", w, .6)), Normal=n_("Bump", Strength=.8, Distance=.35, Height=a)))
            F.X.obj("SHOW_fall_cliff", F.X.raw_mesh("SHOW_fall_cliff", np.stack([X_, Y_, Z_], -1).reshape(-1, 3), np.stack([i[:-1, :-1], i[1:, :-1], i[1:, 1:], i[:-1, 1:]], -1).reshape(-1, 4), [m], smooth=True, attrs=dict(wet=np.clip(np.exp(-(X_ / (width * .75)) ** 4) + .4 * f(N, .3, .02, 4.), 0, 1).ravel())), self.root, self.col)

    def clock(self, t):
        return float(np.interp(t, self.q, self.I)) + min(t, 0) + max(t - self.T, 0)

    def speed(self, t):
        return float(np.interp(t, self.q, self.w_))

    def mist(self, t):
        b, x, y, s = self.ms; T = self.clock(t) / 8.5; u = (b + T) % 1.; z = 1 + 9 * u; r = 2.2 + 4.5 * u; return np.column_stack([x * (1 + .5 * u), y - 5 * u, z]), r, s * np.sin(np.pi * u) ** .8

    def at(self, t):
        u = (self.ph0 + self.clock(t) / self.tf + self.jit) % 1.; a = u * self.tf; z = self.h * (1 - (.12 * u + .88 * u * u)); sp = .10 + .75 * u ** 1.4; P = np.column_stack([self.x * self.w * (1 - .10 * u) + self.sp[:, 0] * sp * .42, -.2 - self.vy * a * .72 + self.sp[:, 1] * sp * .5, z + self.sp[:, 2] * sp * .8]); k = z > .1; self.pt.set(P[k], (self.r * (.85 + .5 * u))[k]); self.v.pose(t, self.frame)


class FloatingTemple(F.Event):
    """A cloud bank gathers in clear air, opens on a floating rock with a small lit temple, closes over it again and dissolves."""
    T, space, view, rest = 24., (-110, 110, -60, 60, 110), 950., "nothing"

    def build(self, drift=1.6):
        self.drift = drift; g = K.rng(self.seed, 7); S = F.surface; m = K.Mesh(); st = lambda x, y, z, a, b, c: m.box((x, y, z), (a, b, c), "Marble", .08); [st(0, 0, .35 + .5 * j, 24 - 1.4 * j, 40 - 1.4 * j, .5) for j in range(4)]; z0 = 2.1; col = [(x, y) for x in np.linspace(-8.4, 8.4, 6) for y in (-16.8, 16.8)] + [(x, y) for x in (-8.4, 8.4) for y in np.linspace(-16.8, 16.8, 11)[1:-1]]
        for i, (x, y) in enumerate(col):
            h = 9.2 if i not in (9, 11, 28) else g.uniform(3, 6); z = np.linspace(0, h, 9); m.tube([(x, y, z0 + q) for q in z], .92 - .20 * (z / 9.2) ** 1.4, "Marble", 18, up=(0, 1, 0)); (st(x, y, z0 + 9.45, 2.2, 2.2, .5), None) if h > 9 else None
        st(0, -16.8, z0 + 10.5, 19.4, 2., 1.6); st(-8.4, 0, z0 + 10.5, 2., 35.6, 1.6); st(8.4, -5., z0 + 10.5, 2., 25., 1.6); st(0, 16.8, z0 + 10.5, 12., 2., 1.6); P = np.array([[-10.2, 0, 0], [10.2, 0, 0], [0, 0, 4.4]])
        for y in (-17.4, ):
            V = np.concatenate([P + [0, y, z0 + 11.4], P + [0, y + 1.6, z0 + 11.4]]); m.raw(V, [[0, 1, 2], [5, 4, 3], [0, 3, 4], [0, 4, 1], [1, 4, 5], [1, 5, 2], [2, 5, 3], [2, 3, 0]], "Marble")
        for sx in (-1, 1):                                    # roof, broken at the back
            V = np.array([[sx * 10.6, -18, z0 + 11.35], [0, -18, z0 + 16.2], [0, 2 + 4 * sx, z0 + 16.2], [sx * 10.6, 7 - 3 * sx, z0 + 11.35]]); W = V + [0, 0, .45]; m.raw(np.concatenate([V, W]), [[0, 1, 2, 3][::-sx], [4, 5, 6, 7][::sx], [0, 4, 5, 1][::sx], [2, 6, 7, 3][::sx], [3, 7, 4, 0][::sx]], "Tile")
        m.box((0, 2, z0 + 4), (10, 22, 8), "Marble", .1)
        N, Bn = K.noise3(96, 14), K.noise3(96, 15, True); a, s = np.linspace(0, 2 * np.pi, 121), np.linspace(0, 1, 90); A, S_ = np.meshgrid(a, s, indexing="ij"); xx = K.sample_axes(N, 8 + 6 * np.cos(a), s * 9, np.array([3.]))[..., 0] * .5 + K.sample_axes(Bn, 20 + 14 * np.cos(a) + 9 * np.sin(a), s * 26, np.array([9.]))[..., 0] * .30; u = np.clip((S_ - .30) / .70, 0, 1); R = np.where(S_ < .30, 41 * (S_ / .30) ** .7, 41 * (1 - u) ** .78 * (1 - .18 * np.sin(np.pi * u) * (1 + np.sin(2 * A + 1))) + .4) * (1 + .50 * xx * smooth(.12, .4, S_)); Z_ = np.where(S_ < .30, .5 * xx - 1.2 * (S_ / .3) ** 6 - .25, -1.2 - 62 * u ** 1.15) + 7. * xx * smooth(.30, .6, S_); r = K.Mesh().grid(np.stack([R * np.cos(A) * (1.12 + .16 * np.sin(3 * A + 2)) + 13 * u ** 2, R * np.sin(A) * .95, Z_], -1), "Rock", True, True); q, n = F.new("SHOW_IslandRock")
        if n:
            p = n("TexCoord", _out="Object"); nz = n("SeparateXYZ", _out="Z", Vector=n("NewGeometry", _out="Normal")); a_ = n("TexNoise", Vector=n("VectorMath", _set=dict(operation="MULTIPLY"), i0=p, i1=(1., 1., .45)), Scale=.14, Detail=10., Roughness=.66); g_ = n.ramp(n.m("ADD", nz, n.m("MULTIPLY", a_, .6)), .55, .95); n.out(n("BsdfPrincipled", Base_Color=n.mix(g_, n.mix(a_, (.075, .066, .056), (.34, .30, .25)), n.mix(a_, (.028, .052, .014), (.085, .12, .03))), Roughness=.92, Normal=n("Bump", Strength=.9, Distance=1.2, Height=a_)))
        self.isl = F.X.obj("SHOW_island", None, self.root, self.col); F.mesh_ob("island_rock", r, dict(Rock=q), self.isl, self.col); tm = F.mesh_ob("temple", m, dict(Marble=S("TempleMarble", (.62, .58, .50), .6, 0, .25, .35, .5, .5, streak=2.5), Tile=S("TempleRoof", (.30, .20, .13), .8, 0, .4, 1.2, .5)), self.isl, self.col); tm.scale = (1.5, 1.05, 1.5); t = K.Mesh()
        for i in range(120):                                  # trees: crowns of merged lumps, only a few pixels each
            b, d = g.uniform(0, 6.283), g.uniform(23, 37); b = b if not (4.0 < b < 5.6) else b - math.pi; x, y = d * math.cos(b) * 1.12, d * math.sin(b) * .95; h = g.uniform(3., 6.5); [t.ball((x + g.normal(0, .8), y + g.normal(0, .8), h * g.uniform(.55, 1.)), np.array([1, 1, 1.15]) * h * g.uniform(.16, .28), "Leaf", 10) for _ in range(6)]; t.cyl((x, y, -1), (x, y, h * .7), .25, .12, "Bark", 7)
        F.mesh_ob("island_trees", t, dict(Leaf=S("IslandLeaf", (.045, .085, .022), .9, 0, 1., 1.6, .8, .3), Bark=S("IslandBark", (.07, .05, .035), .9)), self.isl, self.col); self.inner = F.lamp("temple", "AREA", self.isl, self.col, (1., .62, .28), 9., 0, (0, -13.0, z0 + 9.), (0, -30, z0)); self.in2 = F.lamp("temple2", "POINT", self.isl, self.col, (1., .62, .28), 3., 0, (0, -13.8, z0 + 2.5)); k = 150; b = g.uniform(0, 6.283, k); d = g.uniform(.0, 1., k) ** .6; self.c = np.column_stack([78 * d * np.cos(b), 34 * d * np.sin(b) - 14, g.normal(-6, 17, k)]); self.r = g.uniform(17, 33, k); self.push = g.uniform(.8, 1.4, k); self.v = F.Volume("temple_cloud", K.Billow(self.cloud, 42., .55, .62, voxel=1.9, limit=2.4e6, flow=(1.8, 0, .7)), F.volume_mat("temple_cloud", (.985, .985, .99), .055, .35), self.root, self.col)

    def cloud(self, t):
        o = float(window(t, 5., 9.5, 14.5, 19.)); e = float(window(t, 0, 4.6, 19.4, 24.)); P = self.c.copy(); s = np.where(P[:, 0] >= 0, 1., -1.); P[:, 0] += s * 62 * o * self.push; P[:, 2] -= 24 * o * (1 - np.abs(P[:, 0]) / 200) * self.push; return P + [self.drift * t, 0, 0], self.r * (1 - .22 * o), np.full(len(P), e * (1 - .25 * o))

    def at(self, t):
        self.put(self.isl, TR((self.drift * t, 0, 1.2 * math.sin(t * .35)), (0, 0, -.42 + .003 * t))); hid = bool(t < 4.7 or t > 19.3); [setattr(o, "hide_render", hid) for o in self.isl.children]; g = self.gain; self.inner.data.energy = 9000 * g; self.in2.data.energy = 9000 * g; self.v.pose(t, self.frame)


def forest_pulse(d, t, speed=26., width=17.):
    """Gain 0..1 at `d` metres from the heart of the pulse."""
    d = np.asarray(d, float); a = t - 2. - d / speed; return smooth(0, .9, a) * np.exp(-np.maximum(a, 0) / 1.1) * np.exp(-d / 170.) * (1 - smooth(13., 15.6, t))


class ForestPulse(F.Event):
    """Light runs out through a wood from one heart, in leaf veins, moss and drifting motes. `hook` adds it to a location's own materials."""
    T, space, view, rest = 16., (-120, 120, -80, 140, 20), 90., "the wood"

    def build(self, materials=(), color=(.10, .95, .62), motes=2600, area=((-70, 70), (-40, 100)), ground=None, strength=1.):
        self.c, self.s = color, strength; self.ctl = F.X.obj("SHOW_pulse_clock", None, None, self.col); [self.hook(m) for m in materials]; g = K.rng(self.seed, 8); n = motes; (x0, x1), (y0, y1) = area; self.p = np.column_stack([g.uniform(x0, x1, n), g.uniform(y0, y1, n), g.gamma(2., 1.3, n) + .2]); self.p[:, 2] += (ground or (lambda x, y: 0 * x))(self.p[:, 0], self.p[:, 1]); self.ph = g.uniform(0, 6.283, (n, 4)); from showpieces_wild import ember_mat
        self.pt = F.Points("motes", ember_mat(), self.root, self.col); self.la = [F.lamp(f"pulse{i}", "POINT", self.root, self.col, color, 2.5, 0) for i in range(8)]; a = np.arange(8) / 8 * 2 * np.pi; self.a = a; self.gz = ground or (lambda x, y: 0.)

    def hook(self, m):
        """Append the pulse to an existing material's surface. Call before apply_haze."""
        t = m.node_tree; o = t.get_output_node("CYCLES"); l = o.inputs["Surface"].links
        if not l:
            return
        old = l[0].from_socket; N = F.X._N.__new__(F.X._N); N.t = t; w = N("NewGeometry", _out="Position"); c = self.M[:3, 3]; d = N("VectorMath", _out="Value", _set=dict(operation="LENGTH"), i0=N("VectorMath", _set=dict(operation="SUBTRACT"), i0=w, i1=tuple(float(q) for q in c))); k = t.nodes.new("ShaderNodeValue"); f = k.outputs[0].driver_add("default_value").driver; f.type = "SCRIPTED"; v = f.variables.new(); v.name = "c"; v.targets[0].id = self.ctl; v.targets[0].data_path = "location.x"; f.expression = "c"; z = t.nodes.new("ShaderNodeValue"); f = z.outputs[0].driver_add("default_value").driver; f.type = "SCRIPTED"; v = f.variables.new(); v.name = "c"; v.targets[0].id = self.ctl; v.targets[0].data_path = "location.y"; f.expression = "c"; a = N.m("SUBTRACT", N.m("SUBTRACT", k.outputs[0], 2.), N.m("MULTIPLY", d, 1 / 26.)); e = N.m("MULTIPLY", N.ramp(a, 0., .9), N.m("EXPONENT", N.m("MULTIPLY", N.m("MAXIMUM", a, 0.), -1 / 1.1))); e = N.m("MULTIPLY", e, N.m("MULTIPLY", N.m("EXPONENT", N.m("MULTIPLY", d, -1 / 170.)), z.outputs[0])); vein = N.ramp(N("TexNoise", Vector=w, Scale=.9, Detail=7., Roughness=.72), .42, .72); tr = t.nodes.new("ShaderNodeEmission"); N.put(tr, "Color", self.c); N.put(tr, "Strength", N.m("MULTIPLY", e, N.m("ADD", .015, N.m("MULTIPLY", N.m("POWER", vein, 2.), 2.6))))
        if old.node.type == "MIX_SHADER" and any(i.links and i.links[0].from_node.type == "BSDF_TRANSPARENT" for i in old.node.inputs[1:]):      # cut-out leaves: only the leaf glows
            j = next(i for i in old.node.inputs[1:] if i.links and i.links[0].from_node.type != "BSDF_TRANSPARENT"); s = j.links[0].from_socket; add = N("AddShader", i0=s, i1=tr.outputs[0]); t.links.new(add, j)
        else:
            t.links.new(N("AddShader", i0=old, i1=tr.outputs[0]), o.inputs["Surface"])
        m.cycles.emission_sampling = "NONE"

    def at(self, t):
        self.ctl.location = (t, .42 * self.s * self.gain * (1 - float(smooth(13., 15.6, t))), 0); self.ctl.update_tag(); q = self.p + np.column_stack([.8 * np.sin(t * .5 + self.ph[:, 0]), .8 * np.cos(t * .43 + self.ph[:, 1]), .5 * np.sin(t * .6 + self.ph[:, 2]) + .10 * t]); d = np.hypot(q[:, 0], q[:, 1]); e = forest_pulse(d, t - .5) * (.6 + .4 * np.sin(t * 2.2 + self.ph[:, 3])); k = e > .01; self.pt.set(q[k], .022, np.array(self.c)[None] * (9 * e[k] * self.gain)[:, None]) if k.any() else self.pt.set(q[:0], 0); r = max((t - 2.6) * 26., 0.); e = float(smooth(2.2, 3.2, t)) * math.exp(-r / 85.) * (1 - float(smooth(6.5, 8.5, t)))
        for o, a in zip(self.la, self.a):
            x, y = r * math.cos(a + .2), r * math.sin(a + .2); o.location = (x, y, float(self.gz(x, y)) + 2.2); o.data.energy = 1500 * e * self.gain * self.s


class SecondMoon(F.Event):
    """A larger, copper moon grows out of the haze beside the real one, climbs one degree and is lost in the haze again. sun_dir: unit vector to the sun, for the phase."""
    T, space, view, rest = 20., (0, 0, 0, 0, 0), 60000., "nothing"

    def build(self, az=.16, alt=.16, size=.043, sun_dir=(.75, -.45, .25), tint=(1., .56, .33), bright=.8, dist=60000.):
        self.az, self.alt_, self.D = az, alt, dist; g = K.rng(self.seed, 9); m, n = F.new("SHOW_SecondMoon")
        if n:
            p = n("TexCoord", _out="Object"); N_ = n("NewGeometry", _out="Normal"); big = n("TexNoise", Vector=p, Scale=1.5, Detail=9., Roughness=.62); mare = n.ramp(n("TexNoise", Vector=p, Scale=1.05, Detail=4., Distortion=.6), .46, .60); h = None
            for s, w in ((3.2, 1.), (7., .55), (15., .33)):
                v = n("TexVoronoi", _out="Distance", Vector=n("VectorMath", _set=dict(operation="ADD"), i0=p, i1=(s, 0., 0.)), Scale=s, Randomness=1.); c = n.m("MULTIPLY", n.m("SUBTRACT", n.ramp(v, .20, .34), n.m("MULTIPLY", n.ramp(v, .52, .34), .45)), w / s); h = c if h is None else n.m("ADD", h, c)
            bn = n("Bump", Strength=.9, Distance=1.2, Height=n.m("ADD", h, n.m("MULTIPLY", big, .06)), Normal=N_); s = np.array(sun_dir, float); s = s / np.linalg.norm(s); L = n("VectorMath", _out="Value", _set=dict(operation="DOT_PRODUCT"), i0=bn, i1=tuple(s)); lam = n.m("POWER", n.ramp(L, -.04, .85), .8); tone = n.m("SUBTRACT", n.m("ADD", .62, n.m("MULTIPLY", big, .7)), n.m("MULTIPLY", mare, .42)); rim = n.ramp(n("LayerWeight", _out="Facing", Blend=.5), 1., .90); n.out(n("AddShader", i0=n("Emission", Color=tint, Strength=n.m("MULTIPLY", n.m("MULTIPLY", n.m("MULTIPLY", lam, tone), n.m("MULTIPLY", rim, n.m("SUBTRACT", 1., n("NewGeometry", _out="Backfacing")))), n.attr("lit"))), i1=n("BsdfTransparent"))); m.cycles.emission_sampling = "NONE"; m["p992_nohaze"] = True
        self.b = bright; R = dist * size; a, b_ = 96, 48; th, ph = np.meshgrid(np.linspace(0, np.pi, b_), np.linspace(0, 2 * np.pi, a), indexing="ij"); V = np.stack([np.sin(th) * np.cos(ph), np.sin(th) * np.sin(ph), np.cos(th)], -1).reshape(-1, 3); i = np.arange(a * b_).reshape(b_, a); q = np.stack([i[:-1, :-1], i[1:, :-1], i[1:, 1:], i[:-1, 1:]], -1).reshape(-1, 4); self.R = R; self.ob = F.X.obj("SHOW_second_moon", F.X.raw_mesh("SHOW_second_moon", V, q, [m], smooth=True), None, self.col); self.ob.scale = (R, R, R); self.ob.visible_shadow = self.ob.visible_diffuse = False; me = self.ob.data; hide, k = F.new("SHOW_MoonBack"); self.rib = self.ribbons("moon_halo")

    def at(self, t):
        cam, px = self.eye(); e = float(window(t, .2, 5.5, 14.5, 19.8)); al = self.alt_ + .0175 * t / self.T; d = np.array([math.sin(self.az) * math.cos(al), math.cos(self.az) * math.cos(al), math.sin(al)]); p = cam + d * self.D; self.ob.location = p; self.ob.rotation_euler = (.4, .2, self.seed + 1.1); self.lit(self.ob, self.b * e * self.gain); self.ob.hide_render = e < 1e-3; s = np.linspace(-1, 1, 21); w = np.sqrt(np.clip(1 - s * s, 0, 1)); self.rib.set([(((p + np.array([0, 0, 1.]) * (s * self.R * k)[:, None])[None]), (np.array([1., .74, .52]) * (a * e * self.gain * w ** 2)[:, None])[None], (w * self.R * k + 1.)[None]) for k, a in ((1.7, .022), (3.2, .010))] if e > .002 else [], cam, px)
