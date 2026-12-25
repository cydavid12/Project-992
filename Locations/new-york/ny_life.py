"""Traffic, people, steam and the light aircraft of the New York lap. Everything is a function of loop time and repeats after 60 s."""
import math
import bpy
import numpy as np
import ny_plan as plan
import ny_kit as nk
from ny_kit import B, Matrix, Vector
import people, traffic

LAP, MID, T, FPS = plan.LAP, plan.MID, plan.FRAMES / plan.FPS, plan.FPS
J1, H, KR, KL = plan.J1, plan.HALF, plan.KERB_R, plan.KERB_L
BLACK, WHITE, SILVER, NAVY, GREY, RED = (.010, .010, .012), (.62, .62, .60), (.32, .33, .34), (.012, .025, .07), (.07, .075, .08), (.22, .012, .012)
CAB = (.62, .30, .006)
GAIN = .55


def pchip(knots):
    from people_core import spline
    k = np.array(knots, float); t = np.r_[k[:, 0] - T, k[:, 0], k[:, 0] + T]; v = np.tile(k[:, 1], 3)
    return lambda q: float(np.asarray(spline(t, v, np.array([q % T]))).ravel()[0])


# d(t): how far the cab in the inner lane is ahead of the car. It stops alongside, lets the car merge with a gap, and comes back up in the tunnel
CAB_GAP = pchip(((2., -21.), (9., -17.), (19., -8.), (28., -1.2), (32.6, .5), (39.1, .5), (43., -5.), (47.4, -14.5), (52., -22.), (56., -24.)))


class Traffic:
    """Moving vehicles. ego(t) = car lap coordinate for any t, advancing LAP per 60 s."""

    def __init__(self, col, ego):
        self.ego = ego; lib = self.lib = traffic.Library(col, region="newyork", gain=GAIN)
        self.items = []; v = LAP / T; e0 = ego(36.)
        add = lambda n, kind, paint, lod, fn, x, h, beam=False: self.items.append((self._car(n, kind, paint, lod, beam), fn, x, h))
        # with the car: cab in the inner lane, two leaders far ahead that cleared the light
        add("cab", "taxi_yellow", CAB, 0, lambda t: ego(t) + CAB_GAP(t), plan.INNER, 0.)
        for n, k, p, tb in (("lead1", "suv", BLACK, 14.2), ("lead2", "taxi_yellow", CAB, 17.7)):
            add(n, k, p, 1, lambda t, tb=tb: J1 + v * (t - tb), plan.INNER, 0.)
        # oncoming, one lap per minute, all over J1 on green
        for n, k, p, x, tb in (("on1", "taxi_yellow", CAB, plan.ON1, 2.), ("on2", "suv", GREY, plan.ON2, 6.4), ("on3", "sedan", BLACK, plan.ON1, 11.), ("on4", "van", WHITE, plan.ON2, 15.4), ("on5", "taxi_yellow", CAB, plan.ON1, 47.5), ("on6", "sedan", NAVY, plan.ON2, 53.), ("on7", "suv", SILVER, plan.ON1, 57.)):
            assert plan.signal(1, tb) == "green"
            add(n, k, p, 1, lambda t, tb=tb: J1 - v * (t - tb), x, math.pi, True)
        # oncoming queue at the same red light
        for n, k, p, x, back, lag in (("q1", "sedan", SILVER, plan.ON1, 0., 0.), ("q2", "taxi_yellow", CAB, plan.ON2, .5, .35), ("q3", "suv", BLACK, plan.ON1, 7.6, 1.5)):
            add(n, k, p, 1, lambda t, back=back, lag=lag: J1 + 16.2 + back - (ego(t - lag) - e0), x, math.pi, True)
        # one-way cross street, west to east on its own green, clear of the junction before the avenue turns green
        self.cross = [(self._car(f"x{i}", k, p, 1, True), tc, dy) for i, (k, p, tc, dy) in enumerate((("suv", WHITE, 26.2, 1.8), ("sedan", GREY, 30.4, -1.8), ("taxi_yellow", CAB, 34.7, 1.6)))]
        assert all(plan.RED + 2 < tc and tc + 14. / 8.5 < plan.GO - .5 for _, tc, _ in self.cross)

    def _car(self, n, kind, paint, lod, beam):
        v = self.lib.spawn(kind, f"ny_{n}", seed=sum(map(ord, n)), lod=lod, paint=paint, dirt=.25, wet=.6)
        v.set_lamps(drl=1., head=1., tail=1., sign=1., interior=.25)
        if beam:
            v.add_beams(420.)
        return v

    def roots(self):
        return [q[0].root for q in self.items] + [q[0].root for q in self.cross]

    def _pose(self, v, bf, at, brake):
        for o in (v.root, *v.wheels):
            o.animation_data_clear()
        for q in (-1, 1):
            p, h, pt, d = at(q); v.drive(bf + q, p, h, distance=d, pitch=pt)
        p, h, pt, d = at(0); v.place(p, h, pt, wheel=d / v.R); v.set_lamps(brake=float(brake))

    def clip_rules(self, clip, t0, cy0):
        """Keep the dark join of the two tunnel clips free of other lamps. Decided once per vehicle, so nothing switches in view."""
        self.never, self.first = set(), set(); self.after = -1e9 if clip != "arrival" else 122.
        for v, fn, x, h in self.items:
            y = fn(t0); y += math.ceil((cy0 - 22. - y) / LAP) * LAP
            if clip == "departure" and MID < y < MID + 330.:
                self.never.add(v.name)
            if clip == "arrival" and h:                  # an oncoming car must not go out in front of the camera at the edge of the dark
                y1 = fn(t0 + 2.); y1 += y - fn(t0)
                if y > 122. > y1:
                    self.first.add(v.name)               # shown again from its next lap on

    def pose(self, bf, t, cy):
        for v, fn, x, h in self.items:
            y0 = fn(t); k = math.ceil((cy - 22. - y0) / LAP) * LAP; s = 1 if h == 0. else -1
            z = lambda y: nk.FLAT(y) if -40. < y < 300. else plan.profile(y); n = round(LAP / (2 * math.pi * v.R)); roll = 2 * math.pi * n / LAP * v.R    # wheels close exactly
            def at(q):
                yy = fn(t + q / FPS) + k
                sh = plan.shift(yy) if h else 0.; turn = math.atan2(plan.shift(yy + .5) - plan.shift(yy - .5), 1.) if h else 0.
                return (x + sh, yy, z(yy) - (.012 if h else 0.)), h - turn, math.atan2(z(yy + s * 2.7) - z(yy), 2.7), s * (yy - k) * roll
            y = y0 + k; on = y - cy < 420. and v.name not in self.never and y > self.after and not (v.name in self.first and y < 330.)
            v.show(on)
            if on:
                a = s * (fn(t + .2) - 2 * fn(t) + fn(t - .2)) / .04; sp = abs(fn(t + .05) - fn(t - .05)) / .1
                self._pose(v, bf, at, a < -.55 or sp < .15)
        base = -LAP if cy < MID else 0.
        for v, tc, dy in self.cross:
            at = lambda q: ((-4.8 + 8.5 * (t - tc + q / FPS), J1 + dy + base, -.03), -math.pi / 2, 0., 8.5 * (t - tc + q / FPS))
            on = -84. < at(0)[0][0] < 76.; v.show(on)
            if on:
                self._pose(v, bf, at, False)


def parked(col, lib):
    """Standing vehicles of the street set: kerb lanes, a bus at its stop, the cab the car has to pass. Returns those with flashing lamps."""
    r = np.random.default_rng(12); keep = []
    # (x, first, last) free kerb; hydrants, marquees, stacks and corners stay clear
    no_r, no_l = ((292., 303.), (334., 356.), (375., 386.), (392., 406.), (428., 455.), (521., 553.), (560., 700.)), ((316., 325.), (330., 340.), (346., 357.), (378., 428.), (465., 494.), (555., 700.))
    for x, h, lo, hi, no in ((2.98, 0., 274., 556., no_r), (-12.58, math.pi, 276., 552., no_l)):
        y = lo
        while y < hi:
            k = str(r.choice(["sedan", "suv", "suv", "compact", "van", "sedan"])); step = 6.9 if k == "van" else 5.9
            c = y + 1.35
            if any(a - 3.4 < c < b + 3.4 for a, b in no) or any(abs(c - J) < 14.5 for J in (plan.J0, J1, plan.J2)):
                y += 1.; continue
            if r.random() < .84:
                p = [BLACK, GREY, SILVER, WHITE, NAVY, RED, BLACK, GREY][int(r.integers(8))]
                v = lib.spawn(k, f"park{len(keep)}_{int(y)}", seed=int(r.integers(1 << 20)), lod=1, paint=p, dirt=.4, wet=.7); v.set_lamps(drl=0.)
                v.place((x + r.uniform(-.06, .06), y if h == 0. else y + 2.7, -.03), h + r.uniform(-.015, .015)); keep.append(v)
            y += step + r.uniform(0., .5)
    bus = lib.spawn("city_bus", "bus", seed=4, lod=1, paint=(.58, .60, .62), dirt=.3, wet=.7); bus.set_lamps(head=1., tail=1., interior=1., brake=1., sign=1.); bus.place((-12.36, 405., -.03), math.pi)
    cab = lib.spawn("taxi_yellow", "dropoff", seed=9, lod=0, paint=CAB, dirt=.25, wet=.6); cab.set_lamps(head=1., tail=1., brake=1., sign=1., interior=.8); cab.place((1.55, 440., -.006), -.03)
    out = keep + [bus, cab]
    for v in out:
        for o in v.obs:
            col.objects.link(o); lib.col.objects.unlink(o)
        col.objects.link(v.root); lib.col.objects.unlink(v.root)
    return cab


def blink(objs, t):
    for o in objs:
        for c in ("lamp_turn_l", "lamp_turn_r"):
            o[c] = float(traffic.blink(t))
        o.update_tag()


class People:
    def __init__(self, col, cam_y):
        q = KR + 2.7; ql = KL - 2.7; c = H + 2.4; z = .15; A = []
        def side(x, y0, y1, far, seed, n, w=2.):
            P = [(far, y0, z), (x, y0, z), (x, y1, z), (far, y1, z)]
            return people.loop_walkers(P, width=w, per_100m=n, seed=seed, season="winter")
        J = (plan.J0, J1, plan.J2)
        A += side(q, J[0] + c, J[1] - c, 34., 3, 3.4) + side(ql, J[0] + c, J[1] - c, -44., 4, 3.0)
        A += side(q, J[1] + c, J[2] - c, 34., 5, 7.0) + side(ql, J[1] + c, J[2] - c, -44., 6, 6.0)
        A += people.loop_walkers([(34., J[2] + c, z), (q, J[2] + c, z), (q, 612., z), (13., 612., z)], width=2.4, per_100m=5., seed=7, season="winter")
        A += people.loop_walkers([(-44., J[2] + c, z), (ql, J[2] + c, z), (ql, 610., z), (-23., 610., z)], width=2.4, per_100m=5., seed=8, season="winter")
        idle = [(6.1, 379., -1.7), (6.0, 381.4, -1.4), (5.1, 383., 3.0), (7.6, 396., -1.2), (8.0, 397.1, .4), (7.1, 401.8, 2.2), (7.9, 444.5, .3), (7.3, 446., 1.9), (8.1, 449.5, -2.6), (3.1, 441.2, 1.4), (6.2, 525.6, -1.6), (7.4, 539., .8), (6.8, 543.4, 2.8),
                (-15.6, 351., 1.5), (-15.4, 353.6, 1.8), (-17.4, 419., -1.), (-16.9, 423.6, 2.6), (-17.6, 485.8, .5), (-16.7, 488.4, 2.), (7.7, 340., -1.4), (8., 341.2, 2.7)]
        B_ = people.plan_idle([(x, y, z if x > KR or x < KL else 0., h) for x, y, h in idle], seed=9, season="winter")
        t0, t1 = plan.RED + 1.6, plan.GO - 1.6
        X = people.loop_crosswalk((KR + .35, J1 - 7.5, 0.), (KL - .35, J1 - 7.5, 0.), 3.2, 7, t0, t1, seed=11, season="winter", approach=22.)
        X += people.loop_crosswalk((KR + .35, J1 + 7.5, 0.), (KL - .35, J1 + 7.5, 0.), 3.2, 5, t0, t1, seed=12, season="winter", approach=22.)
        near = lambda t: (0., (cam_y(t) - MID) % LAP + MID, 1.4)
        self.near = near
        self.a, self.x = people.add_actors(A + B_, col, camera=near, wet=.25), people.add_actors(X, col, camera=near, wet=.25)
        self.n = len(self.a.items) + len(self.x.items)

    def pose(self, bf, cy):
        base = -LAP if cy < MID else 0.; k = 0
        t = (bf - 1) / FPS
        for crowd, kerb in ((self.a, False), (self.x, True)):
            for q in crowd.items:                       # skip the costly posing of anyone out of the picture
                a = q["a"]; tau = t % T if q["idle"] else t % T + q["k"] * T
                y = float(crowd._where(a, tau)[1]) + base
                q["off"] = not -9. < y - cy < 190.
            keep, crowd.items = crowd.items, [q for q in crowd.items if not q["off"]]
            crowd.pose((bf - 1) % plan.FRAMES + 1)
            for q in crowd.items:
                o = q["o"]; k += not o.hide_render
                x = o.location.x; dz = .15 * float(np.clip((max(x - KR, KL - x) + .15) / .3, 0, 1)) if kerb else 0.
                o.location.y += base; o.location.z = dz
            for q in keep:
                if q["off"]:
                    q["o"].hide_render = q["o"].hide_viewport = True
            crowd.items = keep
        return k


# ------------------------------------------------------------------------------------------------ steam
VENTS = ((2.9, 432., 2.70, .22, 5.2, .75), (-12.4, 321., 2.70, .22, 5.2, .75), (2.9, 556., 2.70, .22, 5.2, .75), (-3.9, 402.4, .03, .30, 3.6, .42), (-7.2, 383.2, .03, .30, 3.4, .36), (KR + 1.8, 319.3, .16, .42, 3.6, .26), (-9.2, 472., .02, .30, 3.6, .36), (KL - 1.8, 532.3, .16, .42, 3.4, .28))


class Steam:
    """Street steam rising from stacks, covers and gratings, leaning with a light wind towards the kerb, never over the car's lane."""

    def __init__(self, pass_time):
        import plume
        self.items = []
        for i, (x, y, z, w, tall, amt) in enumerate(VENTS):
            m = plume.material(f"NY_Steam{i}", color=(.96, .97, 1.), anisotropy=.25)
            root = bpy.data.objects.new(f"NY_SteamRoot{i}", None); bpy.context.scene.collection.objects.link(root)
            lean = math.radians(16. if x > 0 else -16. if x < KL + 3 else 9.)
            root.matrix_world = Matrix.Translation((x, y, z)) @ Matrix.Rotation(lean, 4, "Y") @ Matrix.Rotation(-math.pi / 2, 4, "X")
            hw = w * 2 + tall * .30
            o = plume.box(f"NY_Steam{i}", "steam", root, (0, 0, 0), hw, tall, hw, m, below=hw)
            self._set(m, amount=amt * 75., w0=w, h0=w, wg=.26, hg=.26, rise=.012, reach=tall * .9, stretch=1.7, base=0., seed=i * 7.3, freq=1.25)
            self.items.append((root, o, m, y, z, pass_time(y)))

    @staticmethod
    def _set(m, **k):
        from nodes import set_values
        set_values(m.node_tree, **k)

    def pose(self, t, cy):
        for root, o, m, y, z, tp in self.items:
            yy = y + math.ceil((cy - 4. - y) / LAP) * LAP
            root.location.y = yy; o.hide_render = yy - cy > 120.
            tl = (t - tp + T * .92) % T - T * .92           # its clock restarts once it is behind the camera
            self._set(m, drift=1.15 * tl)


def aircraft(col):
    """Helicopter far beyond the rooftops: body, tail boom and position lamps, camera-relative."""
    b = B(); b.lathe([(0, -4.), (1.0, -3.2), (1.35, -1.), (1.2, 1.), (.4, 3.), (.25, 8.), (0, 8.2)], "NY_BoardBack", seg=12, axis="x"); b.box((-6.5, -.2, 1.5), (6.5, .2, 1.6), "NY_BoardBack", 0); b.box((7.4, -.1, 0), (8.6, .1, 2.2), "NY_BoardBack", 0)
    s = B(); s.lathe([(0, -.5), (.5, 0), (0, .5)], "NY_BulbCool", (-3.6, 0, -1.3), 8); r = B(); r.lathe([(0, -.45), (.45, 0), (0, .45)], "NY_Beacon", (8.2, 0, 2.4), 8)
    root = bpy.data.objects.new("NY_Heli", None); col.objects.link(root)
    out = [root]
    for m, n in ((b, "NY_HeliBody"), (s, "NY_HeliStrobe"), (r, "NY_HeliBeacon")):
        o = m.obj(n, col); o.parent = root; out.append(o)
    return out


def fly(heli, bf, t, cy, cam_v):
    root, body, strobe, beacon = heli
    x = lambda q: 430. - 14.5 * ((q + 22.) % T)          # enters and leaves behind the right and left street walls
    root.animation_data_clear()
    for q in (-1, 1):
        tt = t + q / FPS; root.location = (x(t) - 14.5 * q / FPS, cy + 760. + cam_v * q / FPS, 176. + 5. * math.sin(2 * math.pi * tt / T)); root.keyframe_insert("location", frame=bf + q)
    root.rotation_euler = (0, math.radians(-4), 0)
    traffic._linear(root)
    on = abs(x(t)) < 400.
    body.hide_render = not on; strobe.hide_render = not (on and t % 1. < .12); beacon.hide_render = not (on and (t + .5) % 1.2 < .3)
