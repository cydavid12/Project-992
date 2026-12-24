"""Trains: commuter, driverless metro, freight, alpine steam and old tram, with track, viaducts and overhead wire. See CRAFT_API.md."""
import math, random
import numpy as np
import traffic_geo as tg
from craft_core import (AMBER, COOL, GREEN, HEAD, RED, TAU, WARM, Craft, Motion, Path, Plume, Shape, flash, heading, lamp, moved, paint, rrect, smooth)

CABIN = lamp(COOL, 5.0); CABIN_WARM = lamp(WARM, 4.0)


# ------------------------------------------------------------------ parts
def section(W, z0, ze, zt, n=9, tuck=.05):
    """Closed (x, z) outline of a carriage: straight sides, small tuck at the sill, elliptical roof. Anticlockwise from the right sill."""
    a = np.linspace(0, math.pi, 2 * n + 1); e = .62; roof = np.stack([W * tg.spow(np.cos(a), e), ze + (zt - ze) * tg.spow(np.sin(a), .9)], 1); low = [(W - tuck, z0), (W, z0 + .12)]
    side = [(W, z) for z in np.linspace(z0 + .12, ze, 7)[1:-1]]; return np.array(low + side + [tuple(q) for q in roof] + [(-x, z) for x, z in side[::-1]] + [(-x, z) for x, z in low[::-1]])


def bust(S, x, y, z, rng, stand=False):
    m = rng.choice(["Cloth", "Cloth", "Cloth2"]); S.tg(tg.blob((x, y, z + (.28 if not stand else .0)), (.21, .13, .31), m, 2.6, (7, 10)), tg.blob((x, y + .01, z + .73 if not stand else z + .45), (.082, .10, .125), "Skin" if rng.random() < .5 else "Black", 2, (7, 10)))
    if stand:
        S.tg(tg.blob((x, y, z - .65), (.15, .12, .5), "Cloth", 2.6, (6, 8)))


def shell(S, L, W, z0, ze, zt, rows, doors, windows, roof, door_mat, ribs=0, holes_r=.09, door_top=None, inner="Interior", glass="Glass", ends="Black", end_door=True, end_holes=()):
    """Body between y = -L/2 and L/2. rows: [(z low, z high, material)]; doors: [(y0, y1)]; windows: [(y0, y1, z0, z1)] inside one row."""
    H = L / 2; top = door_top or ze - .12; cuts = sorted({-H, H} | {v for d in doors for v in d})
    for s in (-1, 1):
        at = lambda u, v, d, s=s: (s * (W - d), u, v)
        for a, b in zip(cuts, cuts[1:]):
            door = any(abs(a - d[0]) < 1e-6 for d in doors)
            for lo, hi, m in rows:
                lo2 = max(lo, top) if door else lo
                if hi - lo2 > .005:
                    S.panel(at, [(a, lo2), (b, lo2), (b, hi), (a, hi)], [] if door else [rrect(*w, holes_r) for w in windows if w[0] >= a and w[1] <= b and w[2] >= lo - .01 and w[3] <= hi + .01], m, glass)
            if door:
                k = .045; mid = (a + b) / 2
                for c, d in ((a + .012, mid - .006), (mid + .006, b - .012)):
                    S.panel(lambda u, v, q: (s * (W - k - q), u, v), [(c, z0 + .06), (d, z0 + .06), (d, top - .01), (c, top - .01)], [rrect(c + .10, d - .10, z0 + .95, top - .22, .06)], door_mat, glass, .02, .018)
                S.box((s * (W - k - .06), a, z0), (s * (W - .002), a + .012, top), "Rubber", 0); S.box((s * (W - k - .06), b - .012, z0), (s * (W - .002), b, top), "Rubber", 0); S.box((s * (W - .1), a, z0 - .02), (s * (W + .035), b, z0 + .04), "Alu", .006); S.box((s * (W - .1), a, top - .015), (s * (W - .002), b, top), "Rubber", 0)
                S.box((s * W, a - .02, top + .02), (s * (W + .03), b + .02, top + .045), "Alu", .005)
        S.box((s * (W - .03), -H, z0 - .16), (s * (W - .12), H, z0 + .02), "Under", .01)
    sec = section(W, z0, ze, zt); arc = np.array([q for q in sec if q[1] >= ze - 1e-6]); S.loft([[(x, y, z) for x, z in arc] for y in (-H, H)], roof, False, False, flip=True)
    for i in range(ribs):
        y = -H + (i + .5) * L / ribs; S.loft([[(x * 1.004, y + e, ze + (z - ze) * 1.0 + .012) for x, z in arc] for e in (-.02, .02)], roof, False, False, flip=True)
    for s in (-1, 1):                                                   # rain strip and ends
        S.box((s * (W - .01), -H, ze - .02), (s * (W + .022), H, ze + .005), roof, .006); y = s * H; at = lambda u, v, d, y=y, s=s: (u, y - s * d, v)
        S.panel(at, sec, [rrect(-.42, .42, z0 + .1, z0 + 2.05, .05)] * bool(end_door) + list(end_holes), ends, "Black", .06, back=None)
    S.box((-W + .06, -H + .04, z0 - .02), (W - .06, H - .04, z0 + .03), "Floor", 0); S.box((-W + .14, -H + .04, ze + .02), (W - .14, H - .04, ze + .035), inner, 0)
    for s in (-1, 1):                                                   # inner lining, so that lit windows show a wall and not a void
        for lo, hi in ((z0, min(w[2] for w in windows) - .03), (max(w[3] for w in windows) + .03, ze + .02)):
            S.box((s * (W - .075), -H + .04, lo), (s * (W - .07), H - .04, hi), inner, 0)


def saloon(S, L, W, z0, ze, doors, rng, people=14, across=False, seat="Seat", strip=CABIN, poles=True):
    H = L / 2 - .3
    for s in (-1, 1):
        S.box((s * W * .38 - .05, -H, ze - .015), (s * W * .38 + .05, H, ze + .018), strip, 0)
        cuts = [-H] + [v for d in sorted(doors) for v in (d[0] - .25, d[1] + .25)] + [H]
        for a, b in zip(cuts[::2], cuts[1::2]):
            if b - a < .7:
                continue
            if across:
                for k in range(int((b - a) / .85)):
                    y = a + .3 + k * .85; S.box((s * .28, y, z0 + .38), (s * (W - .12), y + .45, z0 + .47), seat, .03); S.box((s * .28, y - .05, z0 + .45), (s * (W - .12), y + .05, z0 + 1.12), seat, .04)
            else:
                S.box((s * (W - .55), a, z0 + .36), (s * (W - .1), b, z0 + .46), seat, .03); S.box((s * (W - .19), a, z0 + .46), (s * (W - .09), b, z0 + .86), seat, .03)
        if poles:
            for d in doors:
                for y in (d[0] - .2, d[1] + .2):
                    S.tube([(s * (W - .42), y, z0), (s * (W - .42), y, ze)], .017, "Alu", 6, False)
            S.tube([(s * .55, -H, ze - .32), (s * .55, H, ze - .32)], .016, "Alu", 6, False)
    for _ in range(people):
        st = rng.random() < .4 and not across; bust(S, rng.choice([-1, 1]) * (rng.uniform(.1, .5) if st else W - (.42 if not across else rng.choice([.4, .85]))), rng.uniform(-H, H), z0 + (1.12 if st else .45), rng, st)


def nose(S, W, z0, ze, zt, y0, depth, mat_, glass, lamps=(), stripes=(), pw=3.2, low=1., high=.55, console=True, tone="Glass", sign=1):
    """Moulded cab end. The bulge `depth` fades from `low` at the sill to `high` at the roof. glass: outline (x, z) of the windscreen; lamps: [(outline, material)]."""
    sec = section(W, z0, ze, zt, 9); L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(np.r_[sec, sec[:1]], axis=0), axis=1))]; v = np.linspace(0, L[-1], 128, endpoint=False); O = np.stack([np.interp(v, L, np.r_[sec[:, k], sec[:1, k]]) for k in (0, 1)], 1); c = np.array([0, (z0 + ze) / 2])
    r = 1 - np.linspace(0, 1, 34) ** 1.7; r[-1] = 1e-4; P = np.zeros((34, 128, 3))
    for i, q in enumerate(r):
        X = c + (O - c) * q; h = depth * (low + (high - low) * smooth(z0, zt, X[:, 1])); P[i, :, 0], P[i, :, 2] = X.T; P[i, :, 1] = y0 + h * (1 - q ** pw) ** (1 / 2.2)
    m = tg.grid(P, mat_, closed_v=True); m = m if (m.N[:, 1] > 0).mean() > .5 else tg.grid(P, mat_, closed_v=True, flip=True); m = tg.fix_out(m)
    for poly, mm in stripes:
        m.paint(tg.front_field(np.asarray(poly, float)), mm)
    g = m.paint(tg.front_field(tg.rounded(glass, .10)), tone); m.recess(g, (0, -.022, 0), "Rubber")
    for poly, mm in lamps:
        q = m.paint(tg.front_field(tg.rounded(poly, .03)), mm, only=None); m.recess(q, (0, -.03, 0), "Black")
    S.tg(m)
    if console:
        z = min(p[1] for p in glass); S.box((-W + .15, y0 - .1, z - .35), (W - .15, y0 + depth * .45, z - .08), "Black", .05); S.box((-W + .1, y0 - 1.5, z0), (W - .1, y0 - 1.45, ze), "Black", 0)
    S.tube([(-.22, y0 + depth * .93, min(p[1] for p in glass) - .03), (.18, y0 + depth * .93 - .1, min(p[1] for p in glass) + .55)], .012, "Black", 5)


def bogie(gauge=1.435, wb=2.1, R=.43, frame="Under", inner=False, brake=True):
    S = Shape(); g = gauge / 2 + .035
    for y in (-wb / 2, wb / 2):
        for s in (-1, 1):
            S.lathe([(s * -.07, .10), (s * -.07, R - .05), (s * -.068, R + .028), (s * -.04, R + .03), (s * -.03, R), (s * .065, R - .005), (s * .068, R - .07), (s * .03, R - .11), (s * .035, .13), (s * .10, .12), (s * .10, 0)][::1], "Iron", (s * g, y, R), "x", 28); S.lathe([(s * .066, R - .06), (s * .0685, R - .004)], "Steel", (s * g, y, R), "x", 28, False)
            S.box((s * (g + .20), y - .16, R - .15), (s * (g + .38), y + .16, R + .17), frame, .03); S.lathe([(s * .38, .11), (s * .43, .10), (s * .44, 0)], "Iron", (s * g, y, R), "x", 12)
            for e in (-.27, .27):
                S.lathe([(R + .02 + k * .035, .085 + .012 * (k % 2)) for k in range(8)], "Iron", (s * (g + .29), y + e, 0), "z", 10)
        S.tube([(-g, y, R), (g, y, R)], .085, "Iron", 10)
    for s in (-1, 1):
        S.prism([(-wb / 2 - .55, R + .16), (-wb / 2 - .5, R + .30), (-wb / 2 + .5, R + .32), (-.45, R + .10), (.45, R + .10), (wb / 2 - .5, R + .32), (wb / 2 + .5, R + .30), (wb / 2 + .55, R + .16), (wb / 2 - .5, R + .16), (.5, R - .10), (-.5, R - .10), (-wb / 2 + .5, R + .16)], s * (g + .22), s * (g + .36), frame, "yz")
        S.lathe([(R + .02, .20), (R + .10, .27), (R + .34, .27), (R + .42, .20)], "Rubber", (s * (g + .29), 0, 0), "z", 16)
    S.box((-g - .3, -.28, R + .05), (g + .3, .28, R + .28), frame, .04); return S


def underfloor(S, L, W, z, rng, n=6):
    y = -L * .24
    while y < L * .24:
        l = rng.uniform(.9, 2.2)
        for s in (-1, 1):
            if rng.random() < .8:
                h = rng.uniform(.35, .6); S.box((s * (W - .22), y, z - h - .1), (s * (W - 1.0), y + l * .92, z - .08), "Under", .03)
                for k in range(int(l / .16)):
                    S.box((s * (W - .225), y + .08 + k * .16, z - h), (s * (W - .205), y + .14 + k * .16, z - .18), "Iron", 0)
        y += l + .12
    S.box((-.12, -L / 2 + .1, z - .28), (.12, L / 2 - .1, z), "Under", .02)


def pantograph(S, y, z, reach=1.0):
    for s in (-1, 1):
        S.tube([(s * .45, y, z + .12), (s * .35, y + .95, z + .12 + reach * .45), (s * .50, y + .1, z + reach)], .024, "Iron", 6); S.lathe([(z, .05), (z + .03, .09), (z + .06, .05), (z + .09, .09), (z + .12, .05)], paint((.30, .12, .07), .25), (s * .5, y, 0), "z", 10)
    for e in (0, .28):
        S.tube([(-.95, y + e, z + reach - .16), (-.7, y + e, z + reach), (.7, y + e, z + reach), (.95, y + e, z + reach - .16)], .02, "Iron", 6)
    S.box((-.55, y - .1, z + .1), (.55, y + .04, z + .16), "Iron", .01); S.box((-.55, y + .9, z + .1), (.55, y + 1.0, z + .16), "Iron", .01)


def coupler(S, y, s, z=.95, buffers=False):
    S.box((-.12, y, z - .14), (.12, y + s * .45, z + .14), "Iron", .03); S.box((-.19, y + s * .34, z - .2), (.19, y + s * .5, z + .2), "Iron", .04)
    if buffers:
        for x in (-.86, .86):
            S.lathe([(0, .10), (.30, .10), (.30, .07), (.52, .07), (.52, .20), (.56, .23), (.60, .20), (.61, 0)], "Iron", (0, 0, 0), "y", 14); V = S.V[-1]; V[:, 1] = y + s * V[:, 1]; V[:, 0] += x; V[:, 2] += z + .1
            if s < 0:
                k = 14 * 7 + 1; [S.F.__setitem__(i, S.F[i][::-1]) for i in range(len(S.F) - k, len(S.F))]


# ------------------------------------------------------------------ rake
class Train(Craft):
    """Cars in line on a path. cars: [(mesh, half pivot distance, length, flip, bogie mesh)]."""

    def __init__(self, name, coll, cars, motion, near, gap=.7, rail=0., bogie_mesh=None):
        import bpy
        super().__init__(name, coll, near, 0); self.motion, self.rail, self.cars = motion, rail, []; d = 0
        for i, (me, a, L, flip, bm) in enumerate(cars):
            o = self.empty(f"car{i}"); d += L / 2; b = self.part(me, f"body{i}", o); b.rotation_euler[2] = math.pi if flip else 0; bs = [self.part(bm, f"bogie{i}_{k}", o, (0, s * a, 0), glow=False) for k, s in enumerate((1, -1))] if bm else []
            self.cars.append((o, -d, a, bs, L)); d += L / 2 + gap
        self.length = d - gap; self.steps.append(self._place)

    def _place(self, t):
        s = float(self.motion.s(t)); P = self.motion.path
        for o, off, a, bs, L in self.cars:
            f, r = P.at(s + off + a), P.at(s + off - a); d = f - r; yaw = heading(d); o.location = (*((f + r) / 2)[:2], (f[2] + r[2]) / 2 + self.rail); o.rotation_euler = (math.atan2(d[2], math.hypot(d[0], d[1])), 0, yaw)
            for b, e in zip(bs, (a, -a)):
                b.rotation_euler[2] = (heading(P.tangent(s + off + e)) - yaw + math.pi) % TAU - math.pi

    def car(self, i):
        return self.cars[i][0]


def _motion(path, speed, start):
    return path if isinstance(path, Motion) else Motion(path, speed, start)


def _ends(tr, y, z, xs, watts=900, rail=0., rgb=HEAD, cabin=0):
    """Head lamps on the first car, glow of the lit cars on the ground."""
    for i, x in enumerate(xs):
        tr.light(f"head{i}", (x, y, z), watts, rgb, (0, 1, -.06), 34, .12, tr.car(0))
    if cabin:
        for i, c in enumerate(tr.cars):
            tr.light(f"spill{i}", (0, 0, 2.4), cabin, COOL, size=1.2, parent=c[0])


# ------------------------------------------------------------------ commuter
def _commuter_car(cab, seed, body, band):
    S = Shape(); rng = random.Random(seed); L, W, z0, ze, zt = 19.6, 1.45, 1.12, 3.32, 3.66; doors = [(y - .66, y + .66) for y in (-7.1, -2.4, 2.4, 7.1)]
    wins = [(a, b, 1.98, 2.86) for a, b in ((-9.35, -8.2), (-6.0, -4.95), (-4.8, -3.5), (-1.3, -.06), (.06, 1.3), (3.5, 4.8), (4.95, 6.0), (8.2, 9.35)) if not (cab and b > 9)]
    shell(S, L, W, z0, ze, zt, [(z0, 1.30, body), (1.30, 1.78, band), (1.78, 3.06, body), (3.06, 3.14, band), (3.14, ze, body)], doors, wins, "Galv", body, 10, .08, 3.02, end_door=not cab)
    saloon(S, L, W, z0, ze, doors, rng, 16)
    for s in (-1, 1):
        for z in (1.18, 1.24):
            S.box((s * W, -L / 2, z), (s * (W + .008), L / 2, z + .02), body, .003)
    for y in (-5.2, 4.6):
        S.box((-.92, y - 1.5, zt - .10), (.92, y + 1.5, zt + .27), "Galv", .07)
        for k in range(12):
            S.box((-.94, y - 1.35 + k * .23, zt + .02), (.94, y - 1.23 + k * .23, zt + .18), "Black", 0)
        for e in (-.7, .7):
            S.lathe([(zt + .27, .42), (zt + .285, .42), (zt + .285, .05), (zt + .28, 0)], "Black", (0, y + e, 0), "z", 20)
    underfloor(S, L, W, z0, rng)
    if cab:
        g = [(-1.18, 2.02), (1.18, 2.02), (1.10, 3.10), (-1.10, 3.10)]; front = cab > 0
        nose(S, W, z0 - .15, ze, zt, L / 2, .62, body, g, [([(.78, 1.42), (1.20, 1.42), (1.20, 1.56), (.78, 1.56)], lamp(HEAD, 60) if front else lamp(RED, 14))], [([(-2, 1.30), (2, 1.30), (2, 1.78), (-2, 1.78)], band), ([(-1.32, 1.86), (1.32, 1.86), (1.24, 3.26), (-1.24, 3.26)], "Black")], 4., 1., .42)
        S.box((-1.3, L / 2 - .1, .32), (1.3, L / 2 + .35, z0 - .1), "Under", .08); S.box((-.55, L / 2 + .10, 2.86), (.55, L / 2 + .12, 3.02), "Black", 0)
        for k in range(26):                                             # destination display: abstract light marks
            if rng.random() < .75:
                S.box((-.5 + k * .038, L / 2 + .121, 2.885 + .03 * rng.randint(0, 1)), (-.475 + k * .038, L / 2 + .124, 2.96 + .03 * rng.randint(0, 1)), lamp(AMBER, 7), 0)
        bust(S, -.35, L / 2 - .55, 1.65, rng)
    else:
        for k in range(7):
            S.box((-.62, L / 2 + .02 + k * .085, z0 + .02), (.62, L / 2 + .06 + k * .085, z0 + 2.1), "Rubber", .015)
    return S


def commuter(coll, path, speed=17., start=0., cars=6, body=None, band=paint((.03, .25, .20)), rail=0., name="P992_Craft_Commuter"):
    """Four-door suburban electric train, 20 m cars. Steel body; `band` is the livery."""
    body = body or "Alu"; A, B, Z = (_commuter_car(c, 3 + c, body, band).mesh(f"{name}_{n}") for c, n in ((1, "cab"), (0, "mid"), (-1, "tail"))); P = _commuter_car(0, 9, body, band); pantograph(P, 0, 3.62, 1.05); P = P.mesh(name + "_motor"); bg = bogie().mesh(name + "_bogie")
    tr = Train(name, coll, [(A if i == 0 else Z if i == cars - 1 else P if i % 3 == 1 else B, 6.9, 19.6, i == cars - 1, bg) for i in range(cars)], _motion(path, speed, start), 25, .75, rail); _ends(tr, 10.6, 1.5, (-.95, .95), 700, cabin=90); return tr


# ------------------------------------------------------------------ driverless metro
def _metro_car(cab, seed, body, band):
    S = Shape(); rng = random.Random(seed); L, W, z0, ze, zt = 16.8, 1.36, 1.05, 3.12, 3.52; doors = [(y - .75, y + .75) for y in (-5.4, 0, 5.4)]
    wins = [(a, b, 1.72, 2.80) for a, b in ((-8.1, -6.35), (-4.5, -2.75), (-2.65, -.95), (.95, 2.65), (2.75, 4.5), (6.35, 8.1))]
    shell(S, L, W, z0, ze, zt, [(z0, 1.62, band), (1.62, 2.94, "Black"), (2.94, ze, body)], doors, wins, body, band, 0, .16, 2.94, end_door=not cab, glass="Glass"); saloon(S, L, W, z0, ze, doors, rng, 13, seat=paint((.06, .16, .22), .6))
    for y in (-4, 4):
        S.box((-1.0, y - 1.7, zt - .12), (1.0, y + 1.7, zt + .16), body, .09)
        for k in range(9):
            S.box((-.7, y - 1.45 + k * .33, zt + .155), (.7, y - 1.28 + k * .33, zt + .168), "Black", 0)
    underfloor(S, L, W, z0, rng)
    for s in (-1, 1):
        S.box((s * (W - .05), -L / 2 + 3.7, .42), (s * (W - .01), L / 2 - 3.7, z0 - .05), body, .02)
    if cab:
        front = cab > 0; lm = lamp(COOL, 45) if front else lamp(RED, 12)
        nose(S, W, z0 - .25, ze, zt, L / 2, 1.25, body, [(-1.14, 1.42), (1.14, 1.42), (1.06, 3.02), (.7, 3.24), (-.7, 3.24), (-1.06, 3.02)], [([(.52, 1.10), (1.16, 1.18), (1.16, 1.25), (.52, 1.17)], lm)], [([(-1.24, 1.30), (1.24, 1.30), (1.16, 3.1), (.75, 3.36), (-.75, 3.36), (-1.16, 3.1)], "Black")], 2.7, 1., .40, console=False)
        S.box((-W + .1, L / 2 - .02, z0 - .02), (W - .1, L / 2 + .7, z0 + .03), "Floor", 0); S.box((-.9, L / 2 + .3, z0 + .03), (.9, L / 2 + .62, z0 + .42), "Interior", .08); S.box((-.45, L / 2 - .3, ze - .015), (.45, L / 2 - .1, ze + .018), CABIN, 0)
        for x in (-.55, .1, .62):                                       # nobody drives: passengers look out of the front window
            bust(S, x, L / 2 - .25, z0 + (.95 if x != .1 else .55), rng, x != .1)
    else:
        for k in range(6):
            S.box((-.95, L / 2 + .02 + k * .085, z0 + .02), (.95, L / 2 + .06 + k * .085, z0 + 2.0), "Rubber", .02)
    return S


def metro(coll, path, speed=16., start=0., cars=5, body=paint((.62, .64, .65), .25), band=paint((.03, .16, .27), .25), rail=0., name="P992_Craft_Metro"):
    """Driverless metro with a full-width front window."""
    A, B, Z = (_metro_car(c, 13 + c, body, band).mesh(f"{name}_{n}") for c, n in ((1, "cab"), (0, "mid"), (-1, "tail"))); bg = bogie(wb=1.9, R=.40).mesh(name + "_bogie")
    tr = Train(name, coll, [(A if i == 0 else Z if i == cars - 1 else B, 5.6, 16.8, i == cars - 1, bg) for i in range(cars)], _motion(path, speed, start), 25, .65, rail); _ends(tr, 9.8, 1.2, (-.8, .8), 500, rgb=COOL, cabin=90); return tr


# ------------------------------------------------------------------ freight
def _loco(body, band):
    S = Shape(); L, W, z0, ze, zt = 18.2, 1.48, 1.18, 3.45, 3.92; H = L / 2; rows = [(z0, 1.45, "Under"), (1.45, 1.72, band), (1.72, ze, body)]
    shell(S, L, W, z0, ze, zt, rows, [], [(-7.9, -7.25, 2.35, 3.1), (7.25, 7.9, 2.35, 3.1)], body, body, 0, .07, end_door=False)
    for s in (-1, 1):
        for y0, n, z in ((-5.2, 9, 2.35), (1.3, 9, 2.35), (-1.6, 5, 2.5)):       # louvred grilles in frames
            S.box((s * (W - .02), y0 - .05, z - .06), (s * (W + .012), y0 + n * .42 + .05, z + .90), "Black", .01)
            for k in range(15):
                S.box((s * (W + .0), y0, z + k * .056), (s * (W + .030), y0 + n * .42, z + .022 + k * .056), "Iron", .004)
            for k in range(n + 1):
                S.box((s * W, y0 + k * .42 - .015, z - .04), (s * (W + .036), y0 + k * .42 + .015, z + .86), body, .004)
        for y in (-6.45, 6.45):                                         # cab side doors, grab rails, steps
            S.box((s * (W + .001), y - .36, z0 + .1), (s * (W + .008), y + .36, 3.25), body, .006); S.box((s * W, y - .37, z0 + .1), (s * (W + .012), y - .355, 3.25), "Rubber", 0); S.box((s * W, y + .355, z0 + .1), (s * (W + .012), y + .37, 3.25), "Rubber", 0)
            for e in (-.48, .48):
                S.tube([(s * W, y + e, 1.5), (s * (W + .07), y + e, 1.55), (s * (W + .07), y + e, 2.75), (s * W, y + e, 2.8)], .017, "Alu", 6)
            for z in (.35, .65, .95):
                S.box((s * (W - .18), y - .28, z), (s * (W + .02), y + .28, z + .03), "Iron", .005)
        S.box((s * .55, -2.6, .38), (s * (W - .08), 2.6, z0 - .02), "Under", .12); S.lathe([(-2.0, 0), (-1.95, .14), (1.95, .14), (2.0, 0)], "Under", (s * (W - .1), 0, 1.0), "y", 12)
    for y in (-3.4, -1.4, 2.6):
        S.lathe([(zt - .1, .62), (zt + .12, .62), (zt + .12, .55), (zt + .05, .52), (zt + .05, .1), (zt + .08, 0)], "Iron", (0, y, 0), "z", 26); [S.box((-.55, y - .52 + k * .13, zt + .10), (.55, y - .505 + k * .13, zt + .115), "Black", 0) for k in range(9)]
    S.box((-.35, .4, zt - .05), (.35, 1.15, zt + .22), "Iron", .05); S.box((-.24, .5, zt + .2), (.24, 1.05, zt + .235), "Black", .01)
    for s in (-1, 1):                                                   # both ends have a cab: the leading one is lit
        N = Shape(); lm = lamp(HEAD, 70) if s > 0 else lamp(RED, 10)
        nose(N, W, z0 - .1, ze, zt, H, .75, body, [(-1.22, 2.45), (-.05, 2.45), (-.05, 3.35), (-1.10, 3.35)], [([(.80, 1.52), (1.18, 1.52), (1.18, 1.70), (.80, 1.70)], lm), ([(-.12, 3.52), (.12, 3.52), (.12, 3.68), (-.12, 3.68)], lm)], [([(-2, 1.42), (2, 1.42), (2, 1.80), (-2, 1.80)], band), ([(-1.32, 2.36), (1.32, 2.36), (1.2, 3.44), (-1.2, 3.44)], "Black")], 3.6, 1., .35, sign=s)
        N.box((-1.42, H - .1, .45), (1.42, H + .55, 1.15), "Under", .05); N.prism([(H + .2, .22), (H + .75, .22), (H + .55, .75), (H + .2, .75)], -1.3, 1.3, band, "yz"); coupler(N, H + .5, 1, buffers=True); N.tube([(-1.2, H + .60, 2.2), (-1.15, H + .72, 2.23), (1.15, H + .72, 2.23), (1.2, H + .60, 2.2)], .017, "Alu", 6)
        S.merge(N, None if s > 0 else moved(rz=math.pi))
    bust(S, -.6, H - .5, 1.85, random.Random(1)); return S


def _flat(S, L, z=1.12):
    for s in (-1, 1):
        S.box((s * 1.18, -L / 2, z - .36), (s * 1.32, L / 2, z), "Iron", .02); S.box((s * .95, -L / 2, z - .05), (s * 1.2, L / 2, z), "Iron", 0)
        for k in range(int(L / 1.6)):
            S.box((s * 1.30, -L / 2 + .8 + k * 1.6, z - .30), (s * 1.345, -L / 2 + .86 + k * 1.6, z - .06), "Iron", 0)
        coupler(S, s * L / 2, s, .98, True)
    for k in range(int(L / 1.1) + 1):
        S.box((-1.25, -L / 2 + k * 1.1 - .06, z - .22), (1.25, -L / 2 + k * 1.1 + .06, z - .02), "Iron", 0)
    S.box((-.2, -L / 2, z - .5), (.2, L / 2, z - .1), "Under", .02)


def container(m, L=12.19, H=2.59):
    """Corrugated steel box, own colour, no marks."""
    S = Shape(); W = 1.219; h = L / 2
    for s in (-1, 1):
        n = int(L / .28); ys, xs = [], []
        for k in range(n):
            a = -h + .16 + k * (L - .32) / n; p = (L - .32) / n; ys += [a, a + p * .30, a + p * .45, a + p * .82, a + p * .97]; xs += [0, 0, .036, .036, 0]
        S.loft([[(s * (W - .03 - x), y, z) for x, y in zip(xs, ys)] for z in (.16, H - .11)], m, False, False, flip=s > 0)
        for y in (-h, h):
            S.box((s * (W - .13), y - .08 * np.sign(y) * 2, 0), (s * W, y, H), m, .012)
            for z in (0, H):
                S.box((s * (W - .165), y - np.sign(y) * .18, z - np.sign(z - 1) * -.0), (s * (W + .004), y + np.sign(y) * .004, z + (.12 if z == 0 else -.12)), "Iron", .012)
        S.box((s * (W - .1), -h, .0), (s * W, h, .165), m, .012); S.box((s * (W - .07), -h, H - .12), (s * W, h, H), m, .012)
    n = 30; q = [(-h + .1 + (k + e) * (L - .2) / n, H - .02 - .02 * o) for k in range(n) for e, o in ((0, 0), (.35, 0), (.5, 1), (.85, 1))]; S.loft([[(x, y, z) for y, z in q] for x in (-W + .05, W - .05)], m, False, False, flip=True); S.box((-W + .05, -h + .02, .1), (W - .05, -h + .06, H - .05), m, 0)
    for x in (-.60, .60):                                               # doors with locking bars
        S.box((x - .575, h - .06, .14), (x + .575, h - .02, H - .12), m, .012)
        for e in (-.3, .3):
            S.tube([(x + e, h + .012, .08), (x + e, h + .012, H - .06)], .021, "Galv", 6); S.box((x + e - .05, h - .01, 1.05), (x + e + .28, h + .03, 1.10), "Galv", .008)
            for z in (.35, 1.4, 2.2):
                S.box((x + e - .05, h - .02, z), (x + e + .05, h + .035, z + .07), "Galv", .006)
    return S


def _wagon(kind, rng):
    """Returns shape, half pivot distance, length."""
    S = Shape()
    if kind in ("boxes", "mixed"):
        L = 14.2; _flat(S, L); tones = [(.30, .045, .025), (.02, .075, .17), (.04, .15, .09), (.42, .41, .38), (.50, .20, .03), (.10, .105, .11)]
        for l, y in (((12.19, 0),) if kind == "boxes" else ((6.06, -3.25), (6.06, 3.25))):
            S.merge(container(paint(rng.choice(tones), .5, .75, 0), l), moved(0, y, 1.13, math.pi * rng.randint(0, 1)))
        return S, 4.9, L + .1
    if kind == "tank":
        L = 13.4; _flat(S, L); m = paint((.33, .335, .33), .4, .85, .1); R = 1.32; zc = 2.62; S.lathe([(-6.3, 0), (-6.27, .45), (-6.15, .9), (-5.93, 1.2), (-5.7, R), (5.7, R), (5.93, 1.2), (6.15, .9), (6.27, .45), (6.3, 0)], m, (0, 0, zc), "y", 40)
        for y in (-5.2, -2.6, 0, 2.6, 5.2):
            S.lathe([(-.05, R + .001), (-.05, R + .014), (.05, R + .014), (.05, R + .001)], "Iron", (0, y, zc), "y", 40)
        S.lathe([(zc + R - .1, .32), (zc + R + .22, .32), (zc + R + .26, .27), (zc + R + .27, 0)], m, (0, 0, 0), "z", 20)
        for s in (-1, 1):
            S.box((s * .28, -2.2, zc + R - .02), (s * .75, 2.2, zc + R + .02), "Galv", .01); S.tube([(s * .78, -2.2, zc + R - .1), (s * .78, -2.2, zc + R + .6), (s * .78, 2.2, zc + R + .6), (s * .78, 2.2, zc + R - .1)], .018, "Galv", 6); [S.box((s * .4, y - .2, 1.1), (s * 1.1, y + .2, 1.75), "Iron", .02) for y in (-4.6, 4.6)]
            for e in (-.2, .2):
                S.tube([(s * 1.42, e, .8), (s * 1.40, e, 2.6), (s * .8, e, zc + R + .05)], .016, "Galv", 6)
            [S.tube([(s * 1.41, -.2, z), (s * 1.41, .2, z)], .011, "Galv", 5) for z in np.arange(.95, 2.7, .28)]
        return S, 4.6, L + .1
    L = 12.6; _flat(S, L); m = paint(rng.choice([(.17, .055, .035), (.12, .13, .125), (.20, .16, .11)]), .6, .9, 0); W = 1.40    # high-sided bogie hopper
    for s in (-1, 1):
        S.loft([[(s * x, y, z) for x, z in ((.55, 1.1), (W, 1.95), (W, 3.45), (W - .09, 3.45), (W - .09, 1.98), (.5, 1.16))] for y in (-L / 2 + .5, L / 2 - .5)], m, True, True, flip=s > 0); S.box((s * (W - .11), -L / 2 + .45, 3.40), (s * (W + .06), L / 2 - .45, 3.52), m, .02); y = s * (L / 2 - .5); S.box((-W, y - .04, 1.3), (W, y + .04, 3.45), m, .01)
        for k in range(10):
            S.prism([(s * W, 1.95), (s * (W + .085), 2.05), (s * (W + .085), 3.40), (s * W, 3.40)], -L / 2 + .9 + k * 1.2, -L / 2 + .99 + k * 1.2, m, "xz")
    u, v = np.meshgrid(np.linspace(-1, 1, 17), np.linspace(-1, 1, 61), indexing="ij"); r = np.random.default_rng(rng.randint(0, 99)); zz = 3.18 + .42 * (1 - np.abs(u) ** 1.7) * (.75 + .25 * np.cos(v * 13)) * smooth(1, .8, np.abs(v)) + r.normal(0, .028, u.shape); S.tg(tg.grid(np.stack([u * (W - .09), v * (L / 2 - .55), zz], 2), "Ballast"))
    return S, 4.4, L + .1


def freight(coll, path, speed=14., start=0., wagons=22, seed=0, body=paint((.10, .17, .20), .35, .6), band=paint((.62, .42, .05), .4, .5), locos=1, rail=0., name="P992_Craft_Freight"):
    """Diesel locomotive with container flats, tank cars and hoppers; `seed` picks the order."""
    rng = random.Random(seed); A = _loco(body, band).mesh(name + "_loco"); bl = bogie(wb=2.7, R=.52).mesh(name + "_bogieL"); bw = bogie(wb=1.8, R=.46, frame="Iron").mesh(name + "_bogieW"); lib = {}
    for k in ("boxes", "boxes", "boxes", "mixed", "mixed", "tank", "hopper", "hopper"):
        S, a, L = _wagon(k, rng); lib.setdefault(k, []).append((S.mesh(f"{name}_{k}{len(lib.get(k, []))}"), a, L))
    cars = [(A, 5.6, 19.6, False, bl)] * locos; k = "boxes"
    for i in range(wagons):
        k = k if rng.random() < .5 else rng.choice(["boxes", "mixed", "tank", "hopper"]); me, a, L = rng.choice(lib[k]); cars.append((me, a, L, rng.random() < .5, bw))
    tr = Train(name, coll, cars, _motion(path, speed, start), 25, .95, rail); _ends(tr, 10.1, 1.65, (-1., 1.), 1200); e = tr.cars[-1]; S = Shape(); S.box((-1.0, -e[4] / 2 - .1, 1.25), (-.82, -e[4] / 2 + .04, 1.5), "Black", .02); S.lathe([(0, .07), (-.02, .07), (-.035, .04), (-.04, 0)], lamp(RED, 30), (-.91, -e[4] / 2 - .1, 1.38), "y", 14); tr.part(S, "taillamp", e[0], blink=flash(1.0, .5, 0, .06)); return tr


# ------------------------------------------------------------------ alpine steam
STEAM = dict(R=.54, crank=.27, y=(-1.45, 0., 1.45), cyl=3.05, rod=2.0, z=.54)


def _wheel(R, w, spokes=12, weight=True, rim="Iron"):
    S = Shape(); S.lathe([(-w / 2, R - .10), (-w / 2, R - .01), (-w / 2 + .01, R), (w / 2, R - .006), (w / 2, R - .10), (-w / 2, R - .10)], rim, axis="x", n=40); S.lathe([(-w / 2 - .03, R - .06), (-w / 2 - .03, R + .028), (-w / 2, R + .03), (-w / 2, R - .06)], "Steel", axis="x", n=40); S.lathe([(-.09, 0), (-.09, .11), (.10, .11), (.11, .09), (.11, 0)], rim, axis="x", n=20)
    for k in range(spokes):
        a = TAU * k / spokes; c, s = math.cos(a), math.sin(a); S.tube([(0, .09 * c, .09 * s), (0, (R - .08) * c, (R - .08) * s)], [.030, .021], rim, 6, False)
    if weight:
        a = np.linspace(math.pi * 1.16, math.pi * 1.84, 12); S.prism([((R - .09) * math.cos(q), (R - .09) * math.sin(q)) for q in a], -.04, .045, rim, "yz")
    return S


def _steam_loco(body, line):
    S = Shape(); red = paint((.33, .02, .012), .4, .3); W = 1.18; zc = 2.05; R = .60
    S.lathe([(-1.55, .60), (-1.55, R), (3.15, R), (3.15, R + .035), (4.05, R + .035), (4.05, R - .06), (4.10, R - .1), (4.16, .38), (4.20, .12), (4.23, .10), (4.23, 0)], body, (0, 0, zc), "y", 48)
    for y in (-.9, .15, 1.2, 2.25, 3.12):
        S.lathe([(-.03, R + .001), (-.03, R + .013), (.03, R + .013), (.03, R + .001)], "Brass", (0, y, zc), "y", 48)
    S.lathe([(zc + R - .12, .27), (zc + R + .02, .20), (zc + R + .12, .165), (3.24, .185), (3.28, .235), (3.36, .235), (3.38, .20), (3.38, .155), (3.0, .15)], "Black", (0, 3.55, 0), "z", 28)      # chimney
    S.lathe([(zc + R - .15, .36), (zc + R + .02, .30), (zc + R + .30, .285), (zc + R + .43, .22), (zc + R + .49, .10), (zc + R + .50, 0)], "Brass", (0, 1.75, 0), "z", 28); S.lathe([(zc + R - .1, .28), (zc + R + .25, .26), (zc + R + .36, .16), (zc + R + .39, 0)], body, (0, .55, 0), "z", 24)
    S.tube([(.16, -.75, zc + R - .1), (.16, -.75, zc + R + .32)], .045, "Brass", 10); S.tube([(-.16, -.75, zc + R - .1), (-.16, -.75, zc + R + .30)], [.03, .055], "Brass", 10)
    for s in (-1, 1):                                                   # side tanks, running boards, rails, cylinders
        S.box((s * .66, -1.5, 1.42), (s * W, 1.55, 2.42), body, .05); [S.box((s * (W + .001), y0, z), (s * (W + .006), y1, z + h), line, 0) for y0, y1, z, h in ((-1.38, 1.43, 1.54, .02), (-1.38, 1.43, 2.28, .02), (-1.38, -1.36, 1.54, .76), (1.41, 1.43, 1.54, .76))]; S.box((s * .62, -1.6, 1.36), (s * 1.24, 4.05, 1.42), "Black", .012); S.lathe([(2.42, .12), (2.47, .12), (2.49, 0)], "Brass", (s * .92, 1.1, 0), "z", 14)
        S.tube([(s * (R + .07), -1.5, zc + .22), (s * (R + .07), 4.0, zc + .22)], .017, "Steel", 6); S.box((s * .38, -4.55, .86), (s * .46, 4.35, 1.30), red, .015); S.box((s * .40, 4.2, .82), (s * 1.22, 4.32, 1.36), red, .02)
        S.lathe([(-.36, 0), (-.36, .24), (-.30, .27), (.30, .27), (.36, .24), (.37, 0)], body, (s * 1.02, STEAM["cyl"], .60), "y", 22); S.lathe([(-.42, 0), (-.42, .14), (.42, .14), (.42, 0)], body, (s * .98, STEAM["cyl"], .98), "y", 16); S.box((s * .5, STEAM["cyl"] - .3, .5), (s * .95, STEAM["cyl"] + .3, 1.25), body, .04); S.box((s * .97, 1.55, .72), (s * 1.07, 2.72, .77), "Steel", .008); S.box((s * .97, 1.55, .43), (s * 1.07, 2.72, .48), "Steel", .008)
        for y in (-1.45, 0, 1.45):
            S.tube([(s * .43, y - .45, .98), (s * .43, y, 1.06), (s * .43, y + .45, .98)], .035, "Iron", 6)
        S.tube([(s * .88, 4.05, 1.42), (s * .90, 3.6, 1.80), (s * .64, 3.4, 2.0)], .06, body, 10)
    S.box((-1.22, 4.18, .62), (1.22, 4.36, 1.10), red, .02); coupler(S, 4.36, 1, .84); S.box((-W, -4.6, 1.0), (W, -2.9, 1.36), "Under", .02)
    # cab with open side windows, coal bunker behind
    zf, zr = 1.36, 3.14
    for s in (-1, 1):
        S.panel(lambda u, v, d, s=s: (s * (W + .02 - d), u, v), [(-3.35, zf), (-1.45, zf), (-1.45, 2.98), (-3.35, 2.98)], [rrect(-2.35, -1.70, 2.12, 2.80, .10), tg.rounded([(-3.10, 1.50), (-2.55, 1.50), (-2.55, 2.80), (-3.10, 2.80)], .12)], body, None, .05, .02, "Brass")
        S.tube([(s * (W + .06), -3.18, 1.45), (s * (W + .06), -3.18, 2.7)], .016, "Brass", 6); S.box((s * (W - .3), -3.05, .55), (s * (W + .04), -2.6, .58), "Iron", .005); S.box((s * (W - .3), -3.05, .95), (s * (W + .04), -2.6, .98), "Iron", .005)
    sec = lambda y: [(x, y, 2.96 + .30 * (1 - (x / 1.32) ** 2)) for x in np.linspace(1.32, -1.32, 13)] + [(x, y, 2.92 + .30 * (1 - (x / 1.32) ** 2)) for x in np.linspace(-1.32, 1.32, 13)]
    S.loft([sec(-3.6), sec(-1.25)], "Black", True, True, flip=True)
    for y, s in ((-1.45, 1), (-3.35, -1)):
        o = np.array([(-W, zf), (W, zf), (W, 2.98), (.6, 3.17), (-.6, 3.17), (-W, 2.98)]); S.panel(lambda u, v, d, y=y, s=s: (u, y - s * d, v), o, [tg.rounded([(.68, 2.50), (1.02, 2.50), (1.02, 2.86), (.68, 2.92)], .05), tg.rounded([(-1.02, 2.50), (-.68, 2.50), (-.68, 2.92), (-1.02, 2.86)], .05)], body, "GlassClear", .03, .02, "Brass")
    S.box((-W, -4.65, 1.36), (W, -3.4, 2.35), body, .05); u, v = np.meshgrid(np.linspace(-1, 1, 15), np.linspace(-1, 1, 11), indexing="ij"); S.tg(tg.grid(np.stack([u * 1.1, -4.02 + v * .56, 2.33 + .28 * (1 - u * u) * (1 - v * v) + np.random.default_rng(2).normal(0, .035, u.shape)], 2), "Black")); S.box((-W, -4.72, .62), (W, -4.58, 1.12), red, .02); coupler(S, -4.7, -1, .84)
    S.lathe([(-.6, 0), (-.6, .30), (-.5, .33), (.5, .33), (.6, .3), (.6, 0)], "Black", (0, -1.55, 1.9), "y", 20)
    r = random.Random(4); bust(S, .78, -2.0, 1.95, r); bust(S, -.6, -2.5, 1.95, r)
    for x, z in ((-.86, 1.62), (.86, 1.62), (0, 2.92)):                 # three lamps
        S.lathe([(4.10, .03), (4.10, .13), (4.32, .15), (4.345, .15), (4.345, .13)], "Black", (x, 0, z), "y", 18); S.lathe([(4.335, .13), (4.345, .07), (4.35, 0)], lamp((1, .75, .42), 38), (x, 0, z), "y", 18); S.box((x - .04, 4.0, z - .35), (x + .04, 4.2, z - .1), "Black", .01)
    return S


def _old_coach(seed, body, trim):
    S = Shape(); rng = random.Random(seed); L, W, z0, ze, zt = 11.4, 1.22, 1.05, 2.78, 3.20; n = 9; p = (L - .5) / n; wins = [(-L / 2 + .25 + k * p + .12, -L / 2 + .25 + (k + 1) * p - .12, 1.78, 2.58) for k in range(n)]
    shell(S, L, W, z0, ze, zt, [(z0, 1.62, body), (1.62, 2.70, trim), (2.70, ze, body)], [], wins, "Galv", body, 0, .07, ends=body, end_door=True); saloon(S, L, W, z0, ze, [], rng, 14, True, "Wood", CABIN_WARM, False)
    for s in (-1, 1):
        for k in range(n + 1):
            y = -L / 2 + .25 + k * p; S.box((s * W, y - .025, z0 + .05), (s * (W + .014), y + .025, 1.60), trim, .004)
        S.box((s * W, -L / 2, 1.60), (s * (W + .025), L / 2, 1.655), "Wood", .008); S.box((s * (W - .02), -L / 2, z0 - .12), (s * (W + .012), L / 2, z0 + .02), "Under", .01); y = s * (L / 2 + .9)      # open end platforms with iron railings
        S.box((-W + .05, s * L / 2, z0 - .1), (W - .05, y, z0 - .02), "Deck", .01); S.loft([[(x, q, ze + .02 + (zt - ze) * (1 - (x / W) ** 2) ** .5 * .98 + e) for x in np.linspace(W, -W, 13)] for e, q in ((0, s * L / 2), (-.05, y + s * .06))], "Galv", False, False, flip=s > 0)
        for x in (-W + .1, W - .1):
            S.tube([(x, y - s * .05, z0), (x, y - s * .05, ze + .1)], .022, "Black", 6); [S.box((x * 1.02 - .12, s * (L / 2 + .2), z), (x * 1.02 + .12, s * (L / 2 + .75), z + .03), "Iron", .005) for z in (.45, .75)]
        for z in (z0 + .45, z0 + .95):
            S.tube([(-.95, y, z), (.95, y, z)], .018, "Black", 6)
        [S.tube([(x, y, z0), (x, y, z0 + .95)], .010, "Black", 5) for x in np.linspace(-.9, .9, 13)]; S.tube([(.5, y - s * .2, z0), (.5, y - s * .2, z0 + 1.05)], .02, "Brass", 6); S.lathe([(z0 + 1.04, .16), (z0 + 1.07, .16)], "Brass", (.5, y - s * .2, 0), "z", 16); coupler(S, y, s, .84)
    [S.lathe([(zt - .1, .09), (zt + .10, .07), (zt + .12, .13), (zt + .17, .09), (zt + .18, 0)], "Black", (0, y, 0), "z", 12) for y in (-3.6, -1.2, 1.2, 3.6)]
    [S.box((-.7, y, z0 - .45), (.7, y + 1.4, z0 - .12), "Under", .03) for y in (-1.9, .6)]; return S


def steam(coll, path, speed=9., start=0., coaches=4, body=paint((.012, .045, .030), .28, .25, .6), coach=paint((.16, .022, .018), .3, .3, .5), trim=paint((.60, .53, .38), .35, .3, .4), wind=(2, 0, 0), smoke=True, rail=0., name="P992_Craft_Steam"):
    """Metre-gauge 0-6-0 tank engine with moving rods and four balcony coaches. The exhaust beats four times a turn and drifts with `wind`."""
    S = _steam_loco(body, "Brass"); A = S.mesh(name + "_loco"); Cs = [_old_coach(40 + i, coach, trim).mesh(f"{name}_coach{i}") for i in range(2)]; bg = bogie(1.0, 1.5, .36, brake=False).mesh(name + "_bogie"); m = _motion(path, speed, start)
    tr = Train(name, coll, [(A, 1.45, 9.6, False, None)] + [(Cs[i % 2], 3.7, 13.3, False, bg) for i in range(coaches)], m, 25, .55, rail); car = tr.car(0); p = STEAM; w = Shape(); w.merge(_wheel(p["R"], .11), moved(x=.52)); w.merge(_wheel(p["R"], .11), moved(x=-.52, rx=math.pi / 2), mirror=True); w.tube([(-.5, 0, 0), (.5, 0, 0)], .07, "Iron", 10); wm = w.mesh(name + "_wheels", 40)
    # the axle turns as one piece: the left crank is a quarter turn behind the right
    axles = [tr.part(wm, f"axle{i}", car, (0, y, p["z"]), glow=False) for i, y in enumerate(p["y"])]; rods = {}
    for s, k in ((1, "R"), (-1, "L")):
        q = Shape(); q.box((-.025, p["y"][0] - .08, -.045), (.025, p["y"][2] + .08, .045), "Steel", .01); [q.lathe([(-.04, .075), (.045, .075), (.05, .04), (.05, 0)][:: 1], "Steel", (0, y, 0), "x", 14) for y in p["y"]]; rods["c" + k] = tr.part(q, "couple" + k, car, glow=False)
        q = Shape(); q.loft([[(x, y, z * h) for x, z in ((-.022, -1), (.022, -1), (.022, 1), (-.022, 1))] for y, h in ((0, .055), (p["rod"], .04))], "Steel"); q.lathe([(-.04, .09), (.045, .09), (.05, 0)], "Steel", (0, 0, 0), "x", 14); q.lathe([(-.04, .06), (.045, .06), (.05, 0)], "Steel", (0, p["rod"], 0), "x", 14); rods["m" + k] = tr.part(q, "main" + k, car, glow=False)
        q = Shape(); q.box((-.05, -.13, -.11), (.05, .13, .11), "Iron", .015); q.tube([(-.04, .1, 0), (-.04, 1.15, 0)], .026, "Steel", 8); rods["x" + k] = tr.part(q, "cross" + k, car, glow=False)

    def turn(t):
        ph = -float(m.s(t)) / p["R"]
        for a in axles:
            a.rotation_euler[0] = ph
        for s, k, e in ((1, "R", 0), (-1, "L", math.pi / 2)):
            y, z = p["crank"] * math.cos(ph + e), p["crank"] * math.sin(ph + e); rods["c" + k].location = (s * .67, y, p["z"] + z); rods["m" + k].location = (s * .74, y, p["z"] + z); rods["m" + k].rotation_euler[0] = math.asin(-z / p["rod"]); rods["x" + k].location = (s * .80, y + math.sqrt(p["rod"] ** 2 - z * z), p["z"])
    tr.steps.append(turn); _ends(tr, 4.4, 1.62, (-.86, .86), 350, rgb=(1, .75, .42)); tr.light("fire", (0, -2.0, 1.9), 25, (1, .32, .06), size=.3, parent=car); tr.plumes = []
    if smoke:
        def chimney(te):
            s = m.s(te); a, b = m.path.at(s - 4.8 + 1.45), m.path.at(s - 4.8 - 1.45); d = tg.unit(a - b); return (a + b) / 2 + d * 3.55 + np.array([0, 0, 3.4 + rail])
        beat = lambda te: .55 + .45 * np.cos(4 * (m.s(te) / p["R"])); tr.plumes = [Plume(name + "_smoke", chimney, wind, 14., 14., .22, .80, .62, 1.6, 60., .16, lambda te: m.path.tangent(m.s(te)) * np.asarray(m.speed(te))[:, None] * .35 + np.array([0, 0, 6.]), beat, (.80, .79, .77), seed=3, turb=.42)]
        [q.build(coll) for q in tr.plumes]; tr.steps.append(lambda t: [q.pose(t) for q in tr.plumes])
    return tr


# ------------------------------------------------------------------ tram
def _tram(body, trim, driver, ghost):
    S = Shape(); rng = random.Random(6); L, W, z0, ze, zt = 9.2, 1.10, .82, 2.62, 2.92; H = L / 2; n = 7; p = 6.0 / n; strip = lamp((.55, .85, .80), 5) if ghost else CABIN_WARM
    wins = [(-3.0 + k * p + .07, -3.0 + (k + 1) * p - .07, 1.62, 2.40) for k in range(n)]; doors = [(-4.35, -3.35), (3.35, 4.35)]
    shell(S, L, W, z0, ze, zt, [(z0, 1.10, body), (1.10, 1.50, trim), (1.50, ze, body)], doors, wins, "Galv", "Wood", 0, .06, 2.46, end_door=False); saloon(S, L, W, z0, ze, doors, rng, 0 if ghost else 9, True, "Wood", strip)
    S.box((-.62, -2.9, zt - .06), (.62, 2.9, zt + .24), trim, .04); S.loft([[(x, y, zt + .24 + .10 * (1 - (x / .72) ** 2)) for x in np.linspace(.72, -.72, 9)] for y in (-3.05, 3.05)], "Galv", False, False, flip=True)     # clerestory
    for s in (-1, 1):
        [S.box((s * .60, -2.8 + k * .8, zt + .04), (s * .632, -2.8 + k * .8 + .66, zt + .18), "GlassDark", .008) for k in range(7)]; [S.box((s * W, y0, z), (s * (W + .008), y1, z + .018), "Brass", 0) for y0, y1, z in ((-3.2, 3.2, 1.115), (-3.2, 3.2, 1.47))]; S.box((s * (W - .05), -3.1, .35), (s * (W - .02), 3.1, z0), body, .01)
        [S.box((s * (W - .28), y - .4, .36), (s * (W + .06), y + .4, .40), "Wood", .008) for y in (-3.85, 3.85)]
        N = Shape(); lm = lamp((1, .82, .55), 40) if s > 0 else lamp(RED, 8); nose(N, W, z0 - .1, ze, zt, H, .62, body, [(-.98, 1.60), (.98, 1.60), (.95, 2.42), (-.95, 2.42)], [], [([(-2, 1.10), (2, 1.10), (2, 1.50), (-2, 1.50)], trim)], 2.4, 1., .75)
        [N.box((x - .022, H + .1, 1.58), (x + .022, H + .60 - .10 * abs(x) * 4, 2.44), body, .008) for x in (-.36, .36)]; N.lathe([(H + .52, .15), (H + .70, .155), (H + .72, .13)], "Brass", (0, 0, 1.30), "y", 20); N.lathe([(H + .70, .13), (H + .725, .07), (H + .73, 0)], lm, (0, 0, 1.30), "y", 20)
        N.box((-.95, H - .1, .42), (.95, H + .62, .60), "Iron", .06); [N.tube([(x, H + .15, .16), (x * .9, H + .72, .22)], .015, "Iron", 5) for x in np.linspace(-.8, .8, 9)]; N.box((-.42, H + .30, 2.46), (.42, H + .48, 2.64), "Black", .02); [N.box((-.36 + k * .085, H + .478, 2.50), (-.30 + k * .085, H + .484, 2.60), lamp((1, .85, .6), 4), 0) for k in range(9) if k % 4 != 2]
        S.merge(N, None if s > 0 else moved(rz=math.pi))
    S.box((-.85, -2.2, .25), (.85, 2.2, .72), "Under", .05); S.box((-.3, -.6, zt + .3), (.3, .6, zt + .42), "Wood", .02); S.tube([(0, .1, zt + .42), (0, -3.6, 5.45)], [.035, .018], "Iron", 8); S.lathe([(-.05, .05), (0, .035), (.05, .05)], "Brass", (0, -3.6, 5.47), "x", 12)
    if driver and not ghost:
        bust(S, 0, H - .05, 1.45, rng); S.tube([(.3, H + .1, z0), (.3, H + .1, 1.75)], .05, "Brass", 10)
    return S


def tram(coll, path, speed=7., start=0., body=paint((.02, .10, .065), .28, .35, .6), trim=paint((.62, .55, .38), .32, .35, .5), driver=True, ghost=False, rail=0., name="P992_Craft_Tram"):
    """Two-axle wooden tram with a trolley pole (wire at 5.5 m). ghost=True: nobody aboard, cold green-white light, headlamp breathing slowly."""
    me = _tram(body, trim, driver, ghost).mesh(name + "_body"); m = _motion(path, speed, start); tr = Train(name, coll, [(me, 1.5, 9.2, False, None)], m, 25, 0, rail); t2 = bogie(1.435, 3.0, .39).mesh(name + "_truck"); tr.part(t2, "truck", tr.car(0), glow=False); breathe = (lambda t: .7 + .3 * math.cos(TAU * t / 6)) if ghost else None
    c = (.62, .95, .88) if ghost else (1, .80, .5); tr.light("head", (0, 5.4, 1.3), 260, c, (0, 1, -.10), 46, .14, tr.car(0), breathe); [tr.light(f"in{k}", (0, y, 2.3), 45, c, size=.8, parent=tr.car(0), blink=breathe) for k, y in enumerate((-2.2, 2.2))]; return tr


# ------------------------------------------------------------------ way
def _sweep(S, path, s0, s1, prof, mat, step=2., caps=True):
    """Sweep a closed (across, up) outline along the path."""
    s = np.linspace(s0, s1, max(2, int((s1 - s0) / step) + 1)); p = path.at(s); d = path.tangent(s); r = tg.unit(np.stack([d[:, 1], -d[:, 0], 0 * s], 1)); prof = np.asarray(prof, float); V = p[:, None] + r[:, None] * prof[None, :, 0, None] + np.array([0, 0, 1.]) * prof[None, :, 1, None]; ar = np.sum(prof[:, 0] * np.roll(prof[:, 1], -1) - np.roll(prof[:, 0], -1) * prof[:, 1]); return S.loft(V, mat, caps, True, flip=ar > 0)


def _along(path, s):
    d = path.tangent(s); return moved(*path.at(s), heading(d))


def track(coll, path, s0=0, s1=None, gauge=1.435, ballast=True, slab=False, groove=False, rail=0., wires=False, name="P992_Craft_Track"):
    """Rails on the path (rail head at path z + rail). ballast bed, plain slab, or street rails flush with the road (groove). wires adds masts and contact wire at 5.5 m."""
    path = path if isinstance(path, Path) else Path(path); s1 = path.length if s1 is None else s1; S = Shape(); g = gauge / 2 + .035
    for s in (-1, 1):
        if groove:
            _sweep(S, path, s0, s1, [(s * g - .06, -.02), (s * g + .035, -.02), (s * g + .035, .002), (s * g - .035, .002), (s * g - .035, -.012), (s * g - .06, -.012)][::1], "Rail")
        else:
            c = s * g; _sweep(S, path, s0, s1, [(c - .07, -.16), (c + .07, -.16), (c + .07, -.148), (c + .012, -.13), (c + .012, -.045), (c + .034, -.035), (c + .034, -.005), (c + .028, 0), (c - .028, 0), (c - .034, -.005), (c - .034, -.035), (c - .012, -.045), (c - .012, -.13), (c - .07, -.148)], "Iron"); _sweep(S, path, s0, s1, [(c - .027, .0005), (c + .027, .0005), (c + .027, .0015), (c - .027, .0015)], "Rail")
    if not groove:
        h = gauge / 2 + .52
        for q in np.arange(s0 + .3, s1, .62 if not slab else .75):
            L = Shape(); L.box((-h, -.13, -.36), (h, .13, -.165), "Sleeper", .015) if not slab else [L.box((s * g - .22, -.16, -.24), (s * g + .22, .16, -.165), "Concrete", .012) for s in (-1, 1)]; S.merge(L, _along(path, q))
        if ballast and not slab:
            _sweep(S, path, s0, s1, [(-h - .35, -.21), (-h - 1.0, -.66), (h + 1.0, -.66), (h + .35, -.21)], "Ballast", 1.)
    if wires:
        n = max(1, round((s1 - s0) / 45)); q = np.linspace(s0, s1, n * 12 + 1); p = path.at(q); sag = 1.1 * (1 - (2 * np.modf(np.arange(len(q)) / 12)[0] - 1) ** 2); S.tube(p + [0, 0, 5.5], .008, "Copper", 5, False); S.tube(p + np.stack([0 * q, 0 * q, 6.9 - sag], 1), .008, "Copper", 5, False); [S.tube([p[i] + [0, 0, 5.5], p[i] + [0, 0, 6.9 - sag[i]]], .004, "Copper", 4, False) for i in range(len(q)) if i % 12]
        for k in range(n + 1):
            L = Shape(); x = gauge / 2 + 2.3; L.box((x - .13, -.13, -1.2), (x + .13, .13, 7.6), "Galv", .02); L.tube([(x, 0, 7.0), (.1, 0, 7.0)], .035, "Galv", 7); L.tube([(x, 0, 5.8), (.1, 0, 6.95)], .03, "Galv", 7); L.tube([(x, 0, 5.95), (-.2, 0, 5.62)], .02, "Galv", 6); [L.lathe([(e, .055 if j % 2 else .03) for j, e in enumerate(np.linspace(x - .5, x - .2, 9))], paint((.30, .12, .07), .25), (0, 0, z), "x", 10) for z in (7.0, 5.9)]; S.merge(L, _along(path, q[k * 12]))
    me = S.obj(name, coll); me.location.z = rail; return me


def viaduct(coll, path, s0=0, s1=None, ground=0., kind="concrete", tracks=1, spacing=3.8, span=None, name="P992_Craft_Viaduct"):
    """Deck and piers below rail level. kind "concrete": metro box girder with parapets; "stone": arched masonry for the steam line. ground: height, or f(x, y)."""
    path = path if isinstance(path, Path) else Path(path); s1 = path.length if s1 is None else s1; S = Shape(); gz = ground if callable(ground) else lambda x, y: ground; w = (tracks - 1) * spacing / 2
    if kind == "concrete":
        span = span or 32.; h = w + 2.35; _sweep(S, path, s0, s1, [(-h, -.55), (-1.6, -.85), (-1.15, -2.2), (1.15, -2.2), (1.6, -.85), (h, -.55), (h, .62), (h - .16, .62), (h - .16, -.27), (-h + .16, -.27), (-h + .16, .62), (-h, .62)], "Concrete")
        for s in (-1, 1):
            [_sweep(S, path, s0, s1, [(s * (h - .08) + a, z - .02), (s * (h - .08) + a + .04, z - .02), (s * (h - .08) + a + .04, z + .02), (s * (h - .08) + a, z + .02)], "Galv", 4.) for a, z in ((-.02, .92), (-.02, 1.15))]
            for q in np.arange(s0 + 1, s1, 2.):
                L = Shape(); L.box((s * (h - .08) - .03, -.03, .6), (s * (h - .08) + .03, .03, 1.16), "Galv", 0); S.merge(L, _along(path, q))
        for q in np.arange(s0 + span / 2, s1, span):
            x, y, z = path.at(q); b = gz(x, y) - z - .5; L = Shape(); L.loft([[(c * a, e * r, zz) for c, e in rrect(-1, 1, -1, 1, .45, 5)] for a, r, zz in ((.95, .80, b), (.95, .80, -4.3), (1.25, .9, -3.2), (1.9, 1.05, -2.55), (1.9, 1.05, -2.32))], "Concrete"); [L.box((s * .8 - .3, -.35, -2.33), (s * .8 + .3, .35, -2.19), "Rubber", .01) for s in (-1, 1)]; S.merge(L, _along(path, q)); L = Shape(); L.box((-h - .01, -.02, -.9), (h + .01, .02, .63), "Rubber", 0); S.merge(L, _along(path, q))
        return S.obj(name, coll)
    span = span or 12.; W = w + 1.95; n = max(1, round((s1 - s0) / span)); span = (s1 - s0) / n; pier = span * .17; R = (span - pier) / 2; _sweep(S, path, s0, s1, [(-W - .18, -.95), (W + .18, -.95), (W + .18, -.6), (W, -.6), (W, .55), (W + .08, .55), (W + .08, .75), (W - .42, .75), (W - .42, -.45), (-W + .42, -.45), (-W + .42, .75), (-W - .08, .75), (-W - .08, .55), (-W, .55), (-W, -.6), (-W - .18, -.6)], "Stone")
    a = np.linspace(0, math.pi, 25); top = -.95; spring = top - .75 - R                     # arches: spandrel walls, soffit, voussoir ring, piers with battered faces
    for i in range(n):
        T = _along(path, s0 + (i + .5) * span); L = Shape(); y, z = R * np.cos(a), spring + R * np.sin(a)
        for s in (-1, 1):
            o = [(-span / 2, top)] + [(-span / 2, spring)] + [(q, r) for q, r in zip(y[::-1], z[::-1])] + [(span / 2, spring), (span / 2, top)]; L.panel(lambda u, v, d, s=s: (s * (W - d), u, v), o, [], "Stone")
            for k in range(24):
                e = .012; b0, b1 = a[k] + e, a[k + 1] - e; q = [(R * math.cos(b0), spring + R * math.sin(b0)), ((R + .55) * math.cos(b0), spring + (R + .55) * math.sin(b0)), ((R + .55) * math.cos(b1), spring + (R + .55) * math.sin(b1)), (R * math.cos(b1), spring + R * math.sin(b1))]; L.prism(q, s * (W - .1), s * (W + .06 + .02 * (k % 2)), "Stone", "yz")
        L.loft([[(x, q, r) for q, r in zip(y, z)] for x in (-W, W)], "Stone", False, False, flip=True); S.merge(L, T)
    for i in range(n + 1):
        q = s0 + i * span; x, y, z = path.at(q); b = gz(x, y) - z - .6; h = max(spring - b, .5); L = Shape(); f = .035
        L.loft([[(c * (W + f * (spring - zz)), e * (pier / 2 + .6 * f * (spring - zz)), zz) for c, e in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for zz in np.linspace(b, spring, max(2, int(h / 3) + 1))], "Stone"); L.box((-W - .15, -pier / 2 - .15, spring - .18), (W + .15, pier / 2 + .15, spring + .12), "Stone", .04); S.merge(L, _along(path, q))
    return S.obj(name, coll)
