"""Helpers of the New York street: ramps, tunnel, signal heads, lamp poles, carts, standing water."""
import math, random
import bpy
import numpy as np
import ny_plan as plan
import ny_kit as nk
from ny_kit import B, M, Matrix, Vector, inst, light, rampbox, text, FLAT

CL, CR, LAP, MID, MOUTH, EXIT = plan.CUT_L, plan.CUT_R, plan.LAP, plan.MID, plan.MOUTH, plan.EXIT
XC = (CL + CR) / 2
WALK = .15
R = random.Random(1912)
KERBS = [([-400., 700.], [-5.1, -5.1]), ([-400., 700.], [9., 9.])]      # kerb lines of the avenue (y, x), filled in by ny_square
SEC = [(CL, .2), (CL, 3.9), (CL + .25, 4.5), (CL + .8, 4.9), (CR - .8, 4.9), (CR - .25, 4.5), (CR, 3.9), (CR, .2)]


def cut_road(col, y0, y1, name):
    """Carriageway between the walls of a cut or tunnel."""
    b = B(); xs = np.linspace(CL + .45, CR - .45, 24).tolist(); n = len(xs); k = int((y1 - y0) / 1.)
    ys = np.linspace(y0, y1, k + 1).tolist()
    b.add([(x, y, FLAT(y)) for y in ys for x in xs], [(j * n + i, j * n + i + 1, (j + 1) * n + i + 1, (j + 1) * n + i) for j in range(k) for i in range(n - 1)], "NY_Asphalt", smooth=True)
    puddles(b.obj(name, col), b)


def puddles(o, b, only=None):
    """Authored standing water: gutters, wheel ruts and low spots. only = materials that take part."""
    v = np.array(b.v); x, y = v[:, 0], v[:, 1]
    q = lambda f, a, p: np.sin(x * f + p + 1.7 * np.sin(y * a + p))
    n = (q(.9, .23, 1.) + q(1.7, .11, 4.) + np.sin(y * .37 + 2. * np.sin(x * .8)) + np.sin(y * .083)) / 4
    kr, kl = np.interp(y, *KERBS[1]), np.interp(y, *KERBS[0])
    edge = np.clip(np.maximum(1 - np.abs(kr - x) / .9, 1 - np.abs(x - kl) / .9), 0, 1) * (np.abs(v[:, 2]) < .05)
    rut = sum(np.exp(-((np.abs(x - c) - .82) / .2) ** 2) for c in (plan.LEFT, 0., plan.RIGHT, plan.RIGHT2))
    val = np.clip(edge * (.65 + .4 * n) + np.clip((n - .28) * 1.5, 0, .8) + .30 * rut * np.clip(n + .35, 0, 1), 0, 1)
    if only:
        use = np.zeros(len(val)); ok = {i for i, m in enumerate(b.mats) if m in only}
        for f, m in zip(b.f, b.m):
            if m in ok:
                use[f] = 1.
        val = val * use
    o.data.attributes.new("p992_puddle", "FLOAT", "POINT").data.foreach_set("value", val.astype("f"))


def cover():
    me = bpy.data.meshes.get("NY_Cover")
    if me:
        return me
    b = B()
    b.lathe([(.42, -.004), (.41, .003), (.352, .003), (.348, -.008), (.34, -.008), (.336, .004), (.29, .004), (.285, .0), (0, .0)], "TK_Iron", seg=40)
    for i in range(-5, 6):                              # waffle of raised studs
        for j in range(-5, 6):
            if i * i + j * j < 27:
                b.box((i * .05 - .016, j * .05 - .016, -.001), (i * .05 + .016, j * .05 + .016, .006), "TK_Iron", .003)
    return b.mesh("NY_Cover")


def tunnel(col, y0=MOUTH, y1=EXIT, lit=None, tag=""):
    """Tiled bore: warm-white fittings in the entry half, riveted ventilation ducts and cool lamps in the exit half."""
    lit = lit or (y0, y1)
    b = B(); n = len(SEC)
    ys = np.linspace(y0, y1, int((y1 - y0) / 2) + 1).tolist()
    for a, e in zip(ys, ys[1:]):
        for i in range(n - 1):
            p, q = SEC[i], SEC[i + 1]
            side = i in (0, n - 2)
            for h0, h1, m in ((.0, .38, "NY_Tile"), (.38, .47, "NY_TileBand"), (.47, 1., "NY_Tile")) if side else ((0., 1., "TK_Concrete"),):
                f = (lambda t: (p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t))
                u, v = f(h0 if i != n - 2 else 1 - h1), f(h1 if i != n - 2 else 1 - h0)
                b.quad((u[0], a, FLAT(a) + u[1]), (u[0], e, FLAT(e) + u[1]), (v[0], e, FLAT(e) + v[1]), (v[0], a, FLAT(a) + v[1]), m)
        for s, x in ((1, CR), (-1, CL)):               # raised walkway with a steel edge
            w = x - s * .45
            V = [(q, yy, FLAT(yy) + h) for yy in (a, e) for q, h in ((w, -.1), (w, .2), (x, .2))]
            b.add(V, [(0, 1, 4, 3), (1, 2, 5, 4)] if s < 0 else [(3, 4, 1, 0), (4, 5, 2, 1)], "NY_Kerb")
            b.box((x - s * .06 - .02, a + .9, FLAT(a + .9) + .62), (x - s * .06 + .02, a + 1.0, FLAT(a + .9) + .70), "NY_Reflector", 0)
    for s, x in ((1, CR), (-1, CL)):
        rampbox(b, *sorted((x - s * .43, x - s * .39)), y0, y1, 1.12, 1.17, "TK_Galv")
        rampbox(b, *sorted((x - s * .43, x - s * .39)), y0, y1, .66, .70, "TK_Galv")
        for y in np.arange(y0 + 1, y1, 2.):
            z = FLAT(y); b.box((x - s * .41 - .02, y - .02, z + .2), (x - s * .41 + .02, y + .02, z + 1.14), "TK_Galv", 0)
        for j, h in enumerate((3.78, 3.9, 4.02)):
            P = [(x - s * (.16 + .1 * j), y, FLAT(y) + h + (.03 if k % 2 else 0)) for k, y in enumerate(np.arange(y0 + .2, y1, 2.))]
            b.tube(P, (.035, .022, .03)[j], ("TK_Rubber", "TK_Galv", "TK_Rubber")[j], 6, False)
        for y in np.arange(y0 + 14., y1 - 4, 36.):     # hydrant and telephone recess doors
            z = FLAT(y); b.box((min(x, x - s * .10), y, z + .75), (max(x, x - s * .10), y + .9, z + 1.85), "NY_Red" if s > 0 else "NY_Blue", .015)
    for y in np.arange(y0 + 4., y1 - 1., 6.):          # ring joints
        z = FLAT(y)
        for i in range(n - 1):
            p, q = SEC[i], SEC[i + 1]
            c = lambda t, k: (XC + (t[0] - XC) * k, y, z + (3. + (t[1] - 3.) * k if t[1] > 3. else t[1]))
            P, Q, P2, Q2 = c(p, .987), c(q, .987), c(p, 1.), c(q, 1.)
            o = lambda v, d: (v[0], v[1] + d, v[2])
            b.add([o(P2, -.13), o(Q2, -.13), o(Q, -.1), o(P, -.1), o(P2, .13), o(Q2, .13), o(Q, .1), o(P, .1)], [(3, 2, 1, 0), (7, 6, 2, 3), (4, 5, 6, 7)], "TK_ConcreteDark")
    for i, y in enumerate(np.arange(max(y0, lit[0]) + 2.5, min(y1, lit[1]) - .5, 6.)):
        cool = y > MID
        for x in (XC - 1.1, XC + 1.1):
            z = FLAT(y) + 4.72
            b.box((x - .19, y - 1.1, z), (x + .19, y + 1.1, z + .15), "TK_Galv", .02)
            b.box((x - .15, y - 1.03, z - .012), (x + .15, y + 1.03, z + .002), "NY_TunnelLampCool" if cool else "NY_TunnelLamp", 0)
            light("tunnel", (x, y, z - .04), (x, y, z - 3), (.76, .91, 1.) if cool else (1., .97, .88), 120., (.26, 2.), 165, True, 175., "tunnel" + tag)
    b.obj("NY_Tunnel" + tag, col)
    cut_road(col, y0, y1, "NY_TunnelRoad" + tag)


def stop_wall(col, y):
    b = B(); z = FLAT(y); b.box((CL - 1, y - .1, z - 1), (CR + 1, y + .1, z + 7), "TK_Black", 0); b.obj("NY_TunnelEnd", col)


def head(b, at, face, j, bracket=True):
    """Vertical yellow three-section LED head, 305 mm lenses. face -1 is seen by the car."""
    x, y, z = at
    for i, m in enumerate(("NY_SigR", "NY_SigA", "NY_SigG")):
        zc = z + (1 - i) * .356
        b.box((x - .175, y - .10, zc - .174), (x + .175, y + .10, zc + .174), "NY_Yellow", .03)
        f = y + face * .102
        b.lathe([(0, 0.), (.146, 0.)] if face > 0 else [(.146, 0.), (0, 0.)], m + str(j), (x, f + face * .002, zc), 24, "y", False)
        V = [(x + rr * math.cos(a), f + face * d * (.45 + .55 * max(math.sin(a), 0.)), zc + rr * math.sin(a)) for d in (0., .24) for rr in (.158,) for a in np.linspace(-.5, math.pi + .5, 21)]
        b.add(V, [(k, k + 1, k + 22, k + 21) for k in range(20)] + [(k + 21, k + 22, k + 1, k) for k in range(20)], "NY_Yellow", smooth=True)
    if bracket:
        b.tube([(x, y, z + .53), (x, y, z + .95)], .024, "TK_Galv", 8)


def hand(b, at, yaw, j):
    """Pedestrian head: orange hand and white walking figure as LED dots."""
    T = Matrix.Translation(at) @ Matrix.Rotation(yaw, 4, "Z"); q = B()
    q.box((-.23, -.11, -.23), (.23, .11, .23), "TK_Black", .02)
    for gx in range(-8, 9):
        for gz in range(-8, 9):
            X, Zz = gx * .022, gz * .022
            palm = -.13 < Zz < .02 and abs(X) < .075 or .02 <= Zz < .15 and min(abs(X - c) for c in (-.066, -.022, .022, .066)) < .012 or -.05 < Zz < .04 and .075 <= X < .13 and abs(Zz - (X - .115)) < .03
            man = math.hypot(X + .0, Zz - .13) < .03 or abs(X) < .03 and -.03 < Zz < .1 or -.16 < Zz <= -.03 and (abs(X - (-.03 - Zz) * .5) < .017 or abs(X + (-.03 - Zz) * .6) < .017)
            for on, m in ((palm, "NY_Hand"), (man, "NY_Man")):
                if on:
                    y = -.112 if m == "NY_Hand" else -.1125
                    q.quad((X - .008, y, Zz - .008), (X + .008, y, Zz - .008), (X + .008, y, Zz + .008), (X - .008, y, Zz + .008), m + str(j))
    b.merge(q, T)


def set_signals(t):
    """Lamp state at loop second t. Returns {street: phase}."""
    out = {}
    for j in plan.PHASE:
        c = plan.signal(j, t); out[j] = c
        for q, on, e in (("R", "red", 24.), ("A", "amber", 20.), ("G", "green", 15.)):
            nk.power(f"NY_Sig{q}{j}", e if c == on else .03)
        r, g = plan.PHASE[j]; q = (t % 60.) - r; walk = c == "red" and 1. <= q < (g - r) * .5; flash = c == "red" and (g - r) * .5 <= q < g - r - 1.5
        nk.power(f"NY_Man{j}", 12. if walk else .03); nk.power(f"NY_Hand{j}", 14. if not walk and (not flash or q % 1. < .5) else .03)
    return out


def lamp_mesh():
    b = B()
    b.lathe([(.22, 0), (.22, .06), (.15, .12), (.14, .9), (.105, 1.), (.062, 8.6), (.0, 8.62)], "TK_Galv", seg=8, smooth=False)
    b.tube([(0, 0, 8.45), (-.35, 0, 8.85), (-1.3, 0, 9.12), (-2.3, 0, 9.18)], [.05, .042, .036, .032], "TK_Galv", 10)
    b.lathe([(0, 0), (.0, 0)], "TK_Galv")
    b.box((-3.0, -.17, 9.12), (-2.25, .17, 9.23), "TK_Galv", .04); b.box((-2.9, -.13, 9.108), (-2.4, .13, 9.122), "NY_LampHead", 0)
    b.box((-.10, -.16, 2.3), (.02, .16, 2.75), "NY_White", .004)      # blank regulation plate
    return b.mesh("NY_LampPole")


def cart(col, at, name, menu, rot=0.):
    """Stainless corner food cart, 2.4 x 1.3 m, with a striped umbrella, lit counter and original lettering."""
    b = B()
    b.box((-.65, -1.2, .42), (.65, 1.2, 1.12), "NY_Cart", .03); b.box((-.62, -1.17, 1.95), (.62, 1.17, 2.12), "NY_Cart", .03)
    for x in (-.6, .6):
        for y in (-1.15, 1.15):
            b.box((x - .02, y - .02, 1.1), (x + .02, y + .02, 1.97), "NY_Cart", .004)
    b.box((-.5, -1.05, 1.90), (.5, 1.05, 1.935), "NY_CartGlow", 0); b.box((-.55, -1.1, 1.12), (.55, 1.1, 1.16), "TK_Black", .004)
    for y in (-.8, -.3, .25, .75):
        b.box((-.42, y - .2, 1.16), (.3, y + .2, 1.36), ("NY_Yellow", "NY_Red", "NY_Cart", "NY_Awning")[int(y * 2 + 2) % 4], .03)
    for y in (-.75, .75):
        for x in (-.55, .55):
            b.lathe([(.21, -.04), (.24, -.03), (.24, .03), (.21, .04), (.05, .03), (0, .03)], "TK_Rubber", (x, y, .24), 20, "x")
    for f, x in ((-1, -.66), (1, .66)):
        text(b, name, "Bungee", (x, 0, .78), .2, "NY_Red", -math.pi / 2 if f < 0 else math.pi / 2, 2.1)
        text(b, menu, "Oswald", (x, 0, .56), .1, "TK_Black", -math.pi / 2 if f < 0 else math.pi / 2, 2.1)
    text(b, name, "Bungee", (0, -1.215, .72), .16, "NY_Red", 0., 1.15)
    n = 16
    for k in range(n):                                  # umbrella
        a, e = 2 * math.pi * k / n, 2 * math.pi * (k + 1) / n
        P = lambda r, t, z: (r * math.cos(t) + .1, r * math.sin(t), z)
        b.add([P(0, 0, 3.12), P(.75, a, 2.98), P(.75, e, 2.98), P(1.35, a, 2.66), P(1.35, e, 2.66), P(1.37, a, 2.52), P(1.37, e, 2.52)], [(0, 1, 2), (1, 3, 4, 2), (3, 5, 6, 4)], "NY_Umbrella" if (k // 2) % 2 else "NY_White")
    b.tube([(.1, 0, 2.1), (.1, 0, 3.16)], .02, "TK_Galv", 8)
    b.obj("NY_Cart_" + name.split()[0], col, at, rot)
    s = 1 if rot == 0 else -1
    light("cart", (at[0], at[1], at[2] + 1.88), (at[0] - s * .5, at[1] - .4, 0), (1., .74, .42), 26., (1., 2.), 170, False, 80.)
