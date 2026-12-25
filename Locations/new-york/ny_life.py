"""Traffic, crowds and steam of the real street. All of it is one-way southbound like the avenue, repeats after 60 s and is a function of loop time."""
import math
import bpy
import numpy as np
import ny_plan as plan
import ny_kit as nk
import ny_square as sq
from ny_kit import Matrix
import people, traffic, traffic_flow as fl

LAP, MID, T, FPS, CROSS = plan.LAP, plan.MID, plan.FRAMES / plan.FPS, plan.FPS, plan.CROSS
J1 = plan.J1
BLACK, WHITE, SILVER, NAVY, GREY, RED = (.010, .010, .012), (.62, .62, .60), (.32, .33, .34), (.012, .025, .07), (.07, .075, .08), (.22, .012, .012)
CAB = (.62, .30, .006)
GAIN = 1.2
SEASON = "winter"


def pchip(knots):
    from people_core import spline
    k = np.array(knots, float); t = np.r_[k[:, 0] - T, k[:, 0], k[:, 0] + T]; v = np.tile(k[:, 1], 3)
    return lambda q: float(np.asarray(spline(t, v, np.array([q % T]))).ravel()[0])


# d(t): how far the cab in the left lane is ahead of the car. It draws level at the red light, is left behind, and closes up again in the tunnel
CAB_GAP = pchip(((3., -24.), (12., -20.), (22., -13.), (30., -4.), (34.6, -1.6), (38., -1.6), (42., -6.), (48., -15.), (55., -23.)))


def stop_list(lane=0):
    y0 = -372.
    return [(CROSS[j] - sq.HALF[j] - 8.3 - y0, *plan.PHASE[j]) for j in (48, 46, 44, 42)]


class Traffic:
    """Streams in the two right-hand lanes (street coordinates, drawn in the copy of the street in view), the cab beside the car, crossing cars."""

    def __init__(self, col, ego):
        self.ego = ego; lib = self.lib = traffic.Library(col, region="newyork", gain=GAIN); self.items = []
        self.items.append((self._car("cab", "taxi_yellow", CAB, 0), lambda t: ego(t) + CAB_GAP(t), plan.LEFT, 0.))
        # crossing cars, each on the green of its own street; even streets run east (to the left), odd ones west
        self.cross = [(self._car(f"x{i}", k, p, 1 if j > 45 else 2, i < 3), j, tc, dy, s) for i, (k, p, j, tc, dy, s) in enumerate((
            ("suv", BLACK, 46, 25.4, 1.8, -1), ("taxi_yellow", CAB, 46, 28.6, -1.7, -1), ("sedan", GREY, 46, 32.2, 1.7, -1), ("taxi_suv", CAB, 42, 28., 2., -1), ("van", WHITE, 42, 31., -5., 1), ("sedan", BLACK, 42, 35., 5.2, -1), ("city_bus", (.58, .60, .62), 42, 39., -2., 1), ("taxi_yellow", CAB, 44, 25., 1.6, -1), ("suv", WHITE, 44, 29., -1.6, -1)))]
        me = lambda t: ego(t) % LAP                       # the car in street coordinates, 0..LAP; -LAP while it is north of 45th Street
        self.streams = []
        for x, n, v, seeds in ((plan.RIGHT2 + .1, 9, 10.5, range(40)), (plan.RIGHT, 6, 11.5, range(160))):
            path = fl.Path([(x, -372., -.02), (x, 640., -.02)]); best = None
            for seed in seeds:
                try:
                    U = fl.stream(path, "newyork", speed=v, count=n, seed=seed, stops=stop_list())
                except ValueError:
                    continue
                gap = 99.
                if x == plan.RIGHT:                      # keep clear of the car while it uses this lane
                    for t in np.arange(43., 60., .25):
                        y = ego(t) - math.floor((ego(t) - MID) / LAP + 1) * LAP; lx = plan.lane_x(y)
                        if lx > .5:
                            gap = min([gap] + [abs(u.path.pose(u.s(t))[0][1] - y) for u in U if u.visible(t)] + [abs(u.path.pose(u.s(t))[0][1] - y) for u in U if u.visible(t - T)])
                if best is None or gap > best[0]: best = (gap, seed, U)
                if gap > 13.: break
            print("stream lane", x, "seed", best[1], "nearest", round(best[0], 1), flush=True); self.streams.append(best[2])
        c = lambda t: (0., (ego(t) - 7.4 - MID) % LAP + MID - LAP, 1.4)
        self.pb = [lib.play(U, near=c, wet=.6, night=True, beams=0) for U in self.streams]

    def _car(self, n, kind, paint, lod, beam=False):
        v = self.lib.spawn(kind, f"ny_{n}", seed=sum(map(ord, n)), lod=lod, paint=paint, dirt=.25, wet=.6); v.set_lamps(drl=1., head=1., tail=1., sign=1., interior=.3)
        if beam: v.add_beams(420.)
        return v

    def roots(self):
        return [q[0].root for q in self.items] + [q[0].root for q in self.cross] + [v.root for p in self.pb for _, v in p.items]

    def _pose(self, v, bf, at, brake):
        for o in (v.root, *v.wheels):
            o.animation_data_clear()
        for q in (-1, 1):
            p, h, pt, d = at(q); v.drive(bf + q, p, h, distance=d, pitch=pt)
        p, h, pt, d = at(0); v.place(p, h, pt, wheel=d / v.R); v.set_lamps(brake=float(brake))

    def clip_rules(self, clip, t0, cy0):
        self.never = {self.items[0][0].name} if clip != "loop" else set()

    def pose(self, bf, t, cy):
        for v, fn, x, h in self.items:
            y0 = fn(t); k = math.ceil((cy - 22. - y0) / LAP) * LAP; roll = 2 * math.pi * round(LAP / (2 * math.pi * v.R)) / LAP * v.R
            def at(q):
                yy = fn(t + q / FPS) + k; return (x, yy, plan.profile(yy)), h, math.atan2(plan.profile(yy + 2.7) - plan.profile(yy), 2.7), (yy - k) * roll
            y = y0 + k; on = y - cy < 420. and v.name not in self.never; v.show(on)
            if on:
                a = (fn(t + .2) - 2 * fn(t) + fn(t - .2)) / .04; self._pose(v, bf, at, a < -.55 or abs(fn(t + .05) - fn(t - .05)) / .1 < .15)
        base = 0. if cy < MID else LAP
        for v, j, tc, dy, s in self.cross:
            at = lambda q: ((s * (8.5 * (t % T - tc + q / FPS)) - 1.5, CROSS[j] + dy + base, -.01), -math.pi / 2 * s, 0., 8.5 * (t % T - tc + q / FPS))
            X = at(0)[0][0]; y = CROSS[j] + base; on = -88. < X < 88. and -20 < y - cy < 420.; v.show(on)
            if on: self._pose(v, bf, at, False)
        for p in self.pb:
            p.pose((bf - 1) % plan.FRAMES + 1 if False else 1 + (t % T) * FPS)
            for u, v in p.items:                         # into the copy of the street in view; frame keys follow the loop clock
                r = v.root
                if r.hide_render: continue
                loc = r.location.copy(); y = loc.y + base
                acts = [o for o in (r, *v.wheels) if o.animation_data and o.animation_data.action]
                off = bf - (1 + (t % T) * FPS)
                for o in acts:
                    for f in curves(o.animation_data.action):
                        add = base if o is r and f.data_path == "location" and f.array_index == 1 else 0.
                        for k in f.keyframe_points:
                            k.co = (k.co[0] + off, k.co[1] + add); k.handle_left = (k.handle_left[0] + off, k.handle_left[1] + add); k.handle_right = (k.handle_right[0] + off, k.handle_right[1] + add)
                        f.update()
                r.location.y = y
                if not -16. < y - cy < 420.: v.show(False)


def curves(act):
    if hasattr(act, "fcurves"):
        return list(act.fcurves)
    return [f for l in act.layers for s in l.strips for b in s.channelbags for f in b.fcurves]


def parked(col, lib, P):
    """Standing vehicles: buses and vans at the kerb, queues waiting in the side streets and beyond 42nd Street."""
    keep = []; r = np.random.default_rng(12); paints = [BLACK, BLACK, GREY, WHITE, NAVY, SILVER, BLACK]
    def add(kind, x, y, h, lod=1, paint=None, **lamps):
        v = lib.spawn(kind, f"park{len(keep)}", seed=int(r.integers(1 << 20)), lod=lod, paint=paint if paint is not None else CAB if kind.startswith("taxi") else paints[int(r.integers(7))], dirt=.35, wet=.7); v.set_lamps(drl=0., **lamps); v.place((x, y, -.01), h + r.uniform(-.012, .012)); keep.append(v)
    q = dict(head=1., tail=1., brake=1., sign=1., interior=.4); par = dict(tail=0.)
    add("city_bus", P.R(52.) - 1.5, 50., 0., 1, (.58, .60, .62), **dict(q, interior=1.)); add("coach", P.R(-205.) - 1.5, -214., 0., 1, (.55, .02, .02), **dict(q, interior=.8)); add("delivery_van", P.R(-176) - 1.3, -181., 0., 1, WHITE, **par); add("suv", P.R(100.) - 1.2, 98., 0., 1, BLACK, **q); add("taxi_suv", P.R(112.) - 1.2, 107., 0., 1, CAB, **q); add("box_truck", P.L(-215.) + 1.3 if P.L(-215) < -6 else P.R(-120.) - 1.4, -221. if P.L(-215) < -6 else -124., 0., 1, WHITE, **par)
    for j, s in ((47, 1), (45, 1), (43, 1), (44, -1), (46, -1), (48, -1), (41, 1)):       # queues at the side streets' lines, noses to the avenue
        for lane in (-1.7, 1.7):
            d = 0.
            for i in range(3 if j != 41 else 2):
                k = str(r.choice(["taxi_yellow", "suv", "sedan", "taxi_suv", "suv", "van"])); y = CROSS[j] + lane; x0 = (P.L(CROSS[j] - 12) - 7.6 if s > 0 else P.R(CROSS[j] - 12) + 7.6); d += 6.7
                if j not in (46, 44): add(k, x0 - s * d, y, -math.pi / 2 * s, 2 if j < 45 else 1, None, **q)
    for x in (plan.LEFT, 0., plan.RIGHT, plan.RIGHT2):    # tail lamps waiting for 41st Street
        for i in range(5):
            if x > 3 or i < 4: add(str(r.choice(["taxi_yellow", "suv", "sedan", "taxi_suv", "suv"])), x + r.uniform(-.15, .15), 309. - i * 7.1 - r.uniform(0, 1.), 0., 2, None, **q)
    for v in keep:
        for o in v.obs:
            col.objects.link(o); lib.col.objects.unlink(o)
        col.objects.link(v.root); lib.col.objects.unlink(v.root)


class People:
    """Walkers on every pavement, crowds crossing 46th Street before the car, groups on the plazas, and still figures in linked copies further off."""
    def __init__(self, col, still_col, P, cam_y):
        z = .15; A = []; W_ = people.loop_walkers; r = np.random.default_rng(4)
        def side(sgn, j0, j1, n, seed, w=2.6, off=2.6):
            a, b = CROSS[j0] + sq.HALF[j0] + 2.4, CROSS[j1] - sq.HALF[j1] - 2.4; K = P.R if sgn > 0 else P.L; ys = np.linspace(a, b, 5); far = 44. * sgn
            pts = [(far, a + .5, z)] + [(K(y) + sgn * off, y, z) for y in ys] + [(far, b - .5, z)]
            return W_(pts, width=w, per_100m=n, seed=seed, season=SEASON)
        A += side(-1, 47, 46, 9., 1) + side(-1, 46, 45, 11., 2) + side(1, 46, 45, 10., 3, 3.4, 3.6) + side(-1, 45, 44, 8., 4) + side(1, 45, 44, 7., 5) + side(-1, 48, 47, 5., 6) + side(1, 48, 47, 5., 7) + side(1, 44, 43, 5., 8) + side(-1, 44, 43, 5., 9)
        A += W_([(12., -160., z), (13.5, -140., z), (11., -110., z), (10., -94., z), (30., -91., z)], width=3.4, per_100m=9., seed=10, season=SEASON) + people.loop_groups([(12., -160., z), (12.5, -120., z), (10.5, -94., z), (30., -91., z)], n=3, seed=11, season=SEASON)
        idle = [(x, y, z, h) for x, y, h in ((-7.2, -92.4, -1.2), (-8.1, -93.6, -1.6), (-6.4, -94.8, -.9), (-7.6, -96., 2.), (10.4, -91.8, 1.4), (11.6, -93., 1.9), (9.9, -94.3, 1.1), (12.4, -91.9, 1.5), (-6.9, -73.2, 2.6), (-8., -72.2, 1.8), (-6.4, -71., -1.), (11.2, -73., 1.), (12.6, -72., 2.2), (10.6, -70.4, 1.7), (9.4, -121.2 + 2.2, -.4), (10.6, -118.4, 2.6), (-8.6, -66., 1.2), (-9.4, -58., -1.2), (-8.4, -20., 2.8), (10.4, -14., 1.2), (11.8, -12.6, 2.), (-7.8, -14., -1.7))]
        A += people.plan_idle(idle, seed=9, season=SEASON); A += people.chat_groups([(14.5, -103., z, .4, 3), (18., -115., z, 2., 4), (13., -128., z, 1., 2), (-9., -84. + 14, z, .2, 3), (12.8, -62., z, 1.5, 3), (15.2, -40., z, .3, 4)], seed=13, season=SEASON)
        t0, t1 = plan.RED + .8, plan.GO - 1.; X = []
        for y, n, s in ((J1 - sq.HALF[46] - 3., 12, 11), (J1 + sq.HALF[46] + 3., 10, 12)):
            for q in range(6):                            # the largest crowd that still clears the road in time
                try:
                    X += people.loop_crosswalk((P.R(y) + .35, y, 0.), (P.L(y) - .35, y, 0.), 3.4, n - q, t0, t1, seed=s + 10 * q, season=SEASON, approach=18.); break
                except ValueError: pass
        self.near = lambda t: (0., (cam_y(t) - MID) % LAP + MID - LAP, 1.4); self.P = P
        self.a, self.x = people.add_actors(A, col, camera=self.near, wet=.25), people.add_actors(X, col, camera=self.near, wet=.25); self.n = len(self.a.items) + len(self.x.items); self.still(still_col, r, z)

    def still(self, col, r, z):
        """300 bystanders share 22 frozen bodies; they stand 25 m or more from the car's path or behind the front row."""
        S = people.add_actors(people.plan_idle([(0., 0., 0., 0.)] * 22, seed=77, season=SEASON), bpy.data.collections.new("tmp"), camera=None, lod=2, wet=.2); S.pose(1); B_ = []
        for q in S.items:
            me = q["o"].data.copy(); v = np.empty(len(me.vertices) * 3, "f"); me.vertices.foreach_get("co", v); v = v.reshape(-1, 3); m = np.array(q["o"].matrix_world)[:3]; v = v @ m[:, :3].T + m[:, 3]; v[:, :2] -= (v[:, :2].max(0) + v[:, :2].min(0)) / 2; me.vertices.foreach_set("co", v.astype("f").ravel()); B_.append(me); q["o"].hide_render = True
        zones = ((14., 33., -128., -93., 44), (13., 25., -66., -18., 34), (-32., -12., 18., 60., 26), (-40., -16., 92., 148., 40), (10.5, 17., 14., 66., 22), (11., 17., 90., 146., 16), (-10., -7.2, -66., -14., 12), (-52., -24., 186., 226., 22), (10., 16., 172., 226., 14), (-13., -6.5, 262., 320., 14), (11., 20., 262., 320., 14), (-9.6, -7., -160., -100., 9), (13., 17.5, -228., -172., 9)); blocks = [w["ring"] for w in self.P.d["walk"]] + [w["ring"] for w in self.P.d["plaza"]]; k = 0
        for x0, x1, y0, y1, n in zones:
            g = 0
            while g < n:
                c = (r.uniform(x0, x1), r.uniform(y0, y1)); g += 1
                if not any(sq.inside([c], b)[0] for b in blocks): continue
                for i in range(int(r.choice([1, 2, 2, 3]))):
                    o = bpy.data.objects.new(f"Life_still{k}", B_[int(r.integers(len(B_)))]); a = r.uniform(0, 6.28); o.location = (c[0] + .55 * math.cos(a) * (i > 0), c[1] + .55 * math.sin(a) * (i > 0), z); o.rotation_euler.z = r.uniform(0, 6.28); s = r.uniform(.93, 1.05); o.scale = (s, s, s); col.objects.link(o); k += 1
        self.nstill = k

    def pose(self, bf, cy):
        base = 0. if cy < MID else LAP; k = 0; t = (bf - 1) / FPS
        for crowd, cross in ((self.a, False), (self.x, True)):
            for q in crowd.items:
                a = q["a"]; tau = t % T if q["idle"] else t % T + q["k"] * T; w = crowd._where(a, tau); y = float(w[1]) + base; q["off"] = not (-7. < y - cy < 170. and abs(float(w[0])) < 60.)
            keep, crowd.items = crowd.items, [q for q in crowd.items if not q["off"]]; crowd.pose((bf - 1) % plan.FRAMES + 1)
            for q in crowd.items:
                o = q["o"]; k += not o.hide_render; x, y = o.location.x, o.location.y
                if cross: o.location.z = .15 * float(np.clip((max(x - self.P.R(y), self.P.L(y) - x) + .15) / .3, 0, 1))
                o.location.y += base
            for q in keep:
                if q["off"]: q["o"].hide_render = q["o"].hide_viewport = True
            crowd.items = keep
        return k


# ------------------------------------------------------------------------------------------------ steam
VENTS = [(x, y, 2.70, .22, 5.6, .8) for x, y in sq.STACKS] + [(-2.4, -58., .03, .30, 3.4, .30), (9.7, -84. - 24, .16, .42, 3.6, .26), (4.6, 122., .02, .30, 3.6, .34), (-7.6, 60., .16, .42, 3.4, .28)]


class Steam:
    """Street steam from stacks, covers and gratings, leaning with a light wind."""
    def __init__(self, pass_time):
        import plume
        self.items = []
        for i, (x, y, z, w, tall, amt) in enumerate(VENTS):
            m = plume.material(f"NY_Steam{i}", color=(.96, .97, 1.), anisotropy=.25); root = bpy.data.objects.new(f"NY_SteamRoot{i}", None); bpy.context.scene.collection.objects.link(root)
            root.matrix_world = Matrix.Translation((x, y, z)) @ Matrix.Rotation(math.radians(14.), 4, "Y") @ Matrix.Rotation(-math.pi / 2, 4, "X"); hw = w * 2 + tall * .30
            o = plume.box(f"NY_Steam{i}", "steam", root, (0, 0, 0), hw, tall, hw, m, below=hw); self._set(m, amount=amt * 75., w0=w, h0=w, wg=.26, hg=.26, rise=.012, reach=tall * .9, stretch=1.7, base=0., seed=i * 7.3, freq=1.25)
            self.items.append((root, o, m, y, z, pass_time(y)))

    @staticmethod
    def _set(m, **k):
        from nodes import set_values
        set_values(m.node_tree, **k)

    def pose(self, t, cy):
        for root, o, m, y, z, tp in self.items:
            yy = y + math.ceil((cy - 4. - y) / LAP) * LAP; root.location.y = yy; o.hide_render = yy - cy > 120.; tl = (t - tp + T * .92) % T - T * .92; self._set(m, drift=1.15 * tl)
