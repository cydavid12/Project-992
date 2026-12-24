"""Boats, ferries, sailing craft and a seaplane on World/water.py's sea, each with a wake. See CRAFT_API.md."""
import math, random
import numpy as np
import traffic_geo as tg
from craft_core import (AMBER, COOL, GREEN, HEAD, RED, STROBE, TAU, WARM, Craft, Motion, Path, Plume, Shape, Spray, Wake, flash, heading, lamp, moved, paint, ride, rrect, sea, smooth, wind_to)
from craft_rail import bust

WHITE = paint((.72, .73, .72), .25, .25, .5)


# ------------------------------------------------------------------ parts
class Hull:
    """Lofted hull. u runs 0 stern .. 1 stem; z = 0 is the waterline."""

    def __init__(self, L, B, sheer, draft, stern=.8, mid=.42, fine=1.9, bow_e=1.25, body_e=.55, rake=.5, stern_e=None, nu=61, nv=22, tail_rise=.0, pointed=False, foot=.8, cut=.72):
        u = np.linspace(0, 1, nu) ** .85; self.L, self.u = L, u; fore = np.clip((u - mid) / (1 - mid), 0, 1); aft = np.clip((mid - u) / mid, 0, 1)
        b = B / 2 * np.maximum(1 - fore ** fine, 0) ** .9 * (np.sqrt(np.maximum(1 - aft ** 2.3, 0)) if pointed else 1 - (1 - stern) * aft ** 2); b = np.maximum(b, .012); top = np.interp(u, *np.asarray(sheer, float).T); top = tg.Guide(np.c_[np.asarray(sheer, float)], .07)(u)
        keel = -draft + (draft + foot * top) * np.clip((u - cut) / (1 - cut), 0, 1) ** 2.6 + tail_rise * smooth(.35, 0, u) + ((draft + foot * top) * np.clip((1 - cut - u) / (1 - cut), 0, 1) ** 2.6 if pointed else 0); e = body_e + (bow_e - body_e) * smooth(.45, 1, u) + ((stern_e or body_e) - body_e) * smooth(.3, 0, u); a = np.linspace(0, math.pi / 2, nv); q = np.sin(a)[None] ** (2 * e[:, None] * .8 + .2); h = 1 - np.cos(a)[None] ** (.9 + .5 * e[:, None]); X = b[:, None] * q; Z = keel[:, None] + (top - keel)[:, None] * h; Y = (u[:, None] - .5) * L + (rake * Z * smooth(.72, 1, u)[:, None]) + (-.12 * Z * smooth(.2, 0, u)[:, None] if pointed else 0); self.P = np.stack([X, Y, Z], 2); self.b, self.top = b, top

    def beam(self, y, z=None):
        """Half beam at a station, at the sheer or at height z."""
        yy = self.P[:, -1, 1]
        if z is None:
            return float(np.interp(y, yy, self.b))
        i = int(np.argmin(np.abs(yy - y))); return float(np.interp(z, self.P[i, :, 2], self.P[i, :, 0]))

    def z(self, y):
        return float(np.interp(y, self.P[:, -1, 1], self.top))

    def skin(self, S, topside, bottom=paint((.12, .022, .018), .6, .6, 0), boot=paint((.02, .025, .035), .4, .3), band=None, thick=.06, deck=None, deck_mat="Deck", cap="Wood", wl=.06, cap_r=.045):
        m = tg.grid(self.P, topside); m = m if (m.N[:, 0] > 0).mean() > .5 else tg.grid(self.P, topside, flip=True); m = tg.fix_out(m); m.paint(lambda P: P[:, 2] - wl, bottom); m.paint(lambda P: np.abs(P[:, 2] - wl - .05) - .05, boot, None)
        if band:
            t = np.c_[self.P[:, -1, 1], self.top]; m.paint(lambda P: np.abs(P[:, 2] - np.interp(P[:, 1], t[:, 0], t[:, 1]) + band[1]) - band[2], band[0])
        S.tg(m, m.mirrored()); n = len(self.P); c = self.P[0]; S.add(np.r_[c, c[::-1] * (-1, 1, 1)], [tuple(range(2 * len(c)))[::1]], topside)      # transom
        edge = self.P[:, -1]; [S.tube(edge * (s, 1, 1), cap_r, cap, 7) for s in (-1, 1)]
        if deck is not None:
            d = np.full(n, float(deck)) if np.isscalar(deck) else self.top + float(deck[0]); ins = np.maximum(np.array([np.interp(z, self.P[i, :, 2], self.P[i, :, 0]) for i, z in enumerate(d)]) - thick, .004); y = self.P[:, -1, 1] - .01; a = np.stack([ins, y, d], 1); S.loft([a, a * (-1, 1, 1)], deck_mat, False, False)
            up = np.stack([np.maximum(self.b - thick, .004), y, self.top], 1); [S.loft([a * (s, 1, 1), up * (s, 1, 1)], topside, False, False, flip=s > 0) for s in (-1, 1)]; S.box((-ins[0], y[0] - .0, d[0]), (ins[0], y[0] + thick, self.top[0]), topside, 0)
        return m


def house(S, W, y0, y1, z0, z1, m, side=(), front=(), aft=(), rake=0., roof=None, over=.15, strip=None, glass="Glass", W1=None, r=.07, camber=.05):
    """Deckhouse: windows as (a, b, z low, z high) per face, raked front, overhanging roof, lit ceiling."""
    W1 = W1 or W; k = lambda v: (v - z0) / (z1 - z0); w = lambda v: W + (W1 - W) * k(v)
    for s in (-1, 1):
        S.panel(lambda u, v, d, s=s: (s * (w(v) - d), u, v), [(y0, z0), (y1, z0), (y1 - rake, z1), (y0, z1)], [rrect(*q, r) if len(q) == 4 else tg.rounded(q, r) for q in side], m, glass)
    S.panel(lambda u, v, d: (u, y1 - rake * k(v) - d, v), [(-W, z0), (W, z0), (W1, z1), (-W1, z1)], [rrect(*q, r) for q in front], m, glass); S.panel(lambda u, v, d: (u, y0 + d, v), [(-W, z0), (W, z0), (W1, z1), (-W1, z1)], [rrect(*q, r) for q in aft], m, glass)
    x = np.linspace(W1 + over, -W1 - over, 9); S.loft([np.r_[np.c_[x, 0 * x + y, z1 + .02 + camber * (1 - (x / x[0]) ** 2)], np.c_[x[::-1], 0 * x + y, 0 * x + z1 - .04]] for y in (y0 - over, y1 - rake + over)], roof or m, True, True, flip=True); S.box((-W + .05, y0 + .05, z0 + .01), (W - .05, y1 - .05, z0 + .03), "Floor", 0)
    if strip:
        [S.box((s * W * .45 - .06, y0 + .3, z1 - .09), (s * W * .45 + .06, y1 - rake - .3, z1 - .05), strip, 0) for s in (-1, 1)]


def railing(S, pts, h=1.0, wires=2, gap=1.2, r=.016, m="Alu", posts=True):
    P = np.asarray(pts, float); L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]; [S.tube(P + [0, 0, h * k / (wires + 1)], r if k == wires + 1 else r * .45, m, 6 if k == wires + 1 else 4, False) for k in range(1, wires + 2)]; q = np.linspace(0, L[-1], max(2, int(L[-1] / gap) + 1))
    for p in np.stack([np.interp(q, L, P[:, i]) for i in range(3)], 1):
        S.tube([p, p + [0, 0, h]], r, m, 5, False)


def _nav(c, x, y, z, stern, mast, r=.05):
    """Port red, starboard green, stern and masthead white. They stay on by day at low level, as real ones often do."""
    S = Shape(); b = lambda p, m: S.tg(tg.blob(p, (r, r, r * 1.2), m, 2, (7, 10))); b((-x, y, z), lamp(RED, 45)); b((x, y, z), lamp(GREEN, 40)); b(stern, lamp((1, .9, .75), 40)); b(mast, lamp((1, .9, .75), 55)); c.part(S, "nav"); c.light("nav_r", (-x - .3, y, z), 3, RED, size=.05); c.light("nav_g", (x + .3, y, z), 3, GREEN, size=.05)


def _radar(c, at, w=1.3):
    S = Shape(); S.box((-w / 2, -.05, .02), (w / 2, .06, .13), WHITE, .03); o = c.part(S, "radar", at=at, glow=False); c.steps.append(lambda t: setattr(o.rotation_euler, "z", -TAU * t / 2.5)); return o


def _flag(c, at, motion, ocean, rgb=(.55, .06, .04), w=.9, h=.6):
    """Plain cloth that streams with the apparent wind."""
    u, v = np.meshgrid(np.linspace(0, 1, 15), np.linspace(0, 1, 7), indexing="ij"); S = Shape(); P = np.stack([.09 * u * np.sin(6.5 * u + 1.2 * v), u * w * .96, (v - 1) * h - .12 * u * u * h], 2); S.tg(tg.grid(P, paint(rgb, .8, .2, 0))); o = c.part(S, "flag", at=at, glow=False)

    def step(t):
        a = wind_to(ocean) - motion.dir(t)[:2] * float(motion.speed(t)); o.rotation_euler[2] = heading((*a, 0)) - c.root.rotation_euler[2] + .16 * math.sin(TAU * t * 1.1) + .09 * math.sin(TAU * t * 1.9 + 1); o.scale[0] = 1 + .7 * math.sin(TAU * t * 1.4)
    c.steps.append(step)


def _afloat(name, coll, S, near, L, B, path, speed, start, ocean, ocean_ob, height, wake=True, life=22., foam=1., reach=350, trim=None, heel=None, stiff=.55, level=0., gain=None, **k):
    m = path if isinstance(path, Motion) else Motion(path, speed, start); c = Craft(name, coll, near, L); c.motion, c.ocean = m, ocean
    if S is not None:
        c.part(S, "body")
    ride(c, ocean, m, L, B, level, 0, trim, heel, stiff); c.wakes = [Wake(ocean, m, L * .92, B, height, reach, level, foam, life, gain=gain, **k).build(coll, ocean_ob, name + "_wake")] if wake else []; c.steps.append(lambda t: [w.pose(t) for w in c.wakes]); return c


def crew(S, x, y, z, seed=0, stand=True, coat=None):
    n = len(S.M); bust(S, x, y, z + (1.12 if stand else .45), random.Random(seed), stand)
    if coat:
        S.M[n:] = [coat if m in ("Cloth", "Cloth2") and i < 160 else m for i, m in enumerate(S.M[n:])]


# ------------------------------------------------------------------ fishing boat
def fishing_boat(coll, path, ocean, ocean_ob=None, speed=4.6, start=0., hull=paint((.03, .10, .19), .35, .5, .3), name="P992_Craft_Fishing", **k):
    """14 m inshore boat: wheelhouse forward of midships, net drum, gallows, mast and booms, buoys, working lights."""
    S = Shape(); r = random.Random(3); L, B = 13.2, 4.5; H = Hull(L, B, [(0, 1.25), (.35, 1.15), (.7, 1.75), (1, 2.75)], 1.1, .86, .40, 2.3, 1.25, .42, .42, tail_rise=.25); H.skin(S, hull, band=(WHITE, .20, .07), deck=.52, deck_mat=paint((.10, .16, .13), .7, .8, 0), cap=WHITE, cap_r=.055); bz = .52
    house(S, 1.32, -.3, 2.75, bz, 2.75, WHITE, [(-.05, .65, 1.75, 2.45), (.85, 1.55, 1.75, 2.45), (1.75, 2.45, 1.75, 2.45)], [(-1.2, -.45, 1.75, 2.5), (-.37, .37, 1.75, 2.5), (.45, 1.2, 1.75, 2.5)], [(-1.1, -.45, 1.75, 2.4), (.2, .95, .75, 2.45)], -.15, over=.22, strip=lamp(WARM, 3)); S.box((-1.05, .3, 2.8), (1.05, 2.1, 2.93), WHITE, .04)
    S.tube([(0, .2, 2.75), (0, .15, 6.3)], [.085, .05], WHITE, 10); [S.tube([(s * 1.2, .1, 2.8), (0, .16, 5.6)], .012, "Steel", 4) for s in (-1, 1)]; S.tube([(0, .15, 6.0), (0, 6.6, 2.95)], .01, "Steel", 4); S.tube([(-.75, .16, 5.0), (.75, .16, 5.0)], .03, WHITE, 6); S.tube([(0, .05, 3.3), (0, -3.6, 5.1)], [.06, .04], WHITE, 8); S.tube([(0, .15, 5.9), (0, -3.5, 5.1)], .01, "Steel", 4)
    for s in (-1, 1):                                                   # gallows, tyre fenders, whip aerials
        S.tube([(s * 1.75, -5.6, 1.1), (s * 1.6, -5.65, 3.3), (0, -5.7, 3.5)], .07, "Orange", 8); [S.tube([(s * (H.beam(y, .85) + .13) + .16 * 0, y + .27 * math.cos(a), .78 + .27 * math.sin(a)) for a in np.linspace(0, TAU, 15)], .085, "Rubber", 7, False) for y in (-4.2, -1.8, .8)]; S.tube([(s * 1.1, 1.0, 2.9), (s * 1.18, .9, 5.4)], [.014, .005], WHITE, 5)
    S.lathe([(-1.15, .10), (-1.15, .52), (-1.08, .52), (-1.08, .36), (1.08, .36), (1.08, .52), (1.15, .52), (1.15, .10)], "Net", (0, -4.1, 1.35), "x", 26); S.lathe([(-1.06, .40)] + [(x, .40 + .035 * math.sin(k * 1.9)) for k, x in enumerate(np.linspace(-1.02, 1.02, 22))] + [(1.06, .40)], "Rope", (0, -4.1, 1.35), "x", 26); [S.box((s * 1.2, -4.35, bz), (s * 1.32, -3.85, 1.45), "Iron", .02) for s in (-1, 1)]
    for i in range(9):                                                  # fish boxes and gear
        x, y = r.uniform(-1.4, 1.2), -2.7 + (i % 3) * .55; S.box((x, y - .35, bz + .26 * (i // 3)), (x + .8, y + .13, bz + .25 + .26 * (i // 3)), paint(r.choice([(.02, .11, .28), (.55, .20, .02), (.50, .50, .46)]), .55, .6, 0), .02)
    [S.tg(tg.blob((s * (B / 2 - .5) * .9, y, 1.12), (.24, .24, .30), "Orange", 2, (10, 14))) for s, y in ((1, -.6), (1, -1.15), (-1, -.8), (1, 4.6))]; S.tg(tg.blob((-.9, -5.0, .75), (.75, .55, .30), "Net", 2.2, (9, 16))); S.lathe([(1.35, .22), (1.75, .22), (1.75, .12)], "Iron", (0, 4.9, 0), "z", 16); S.box((-.6, 4.4, 1.0), (.6, 5.4, 1.4), "Iron", .05)
    railing(S, [(H.beam(y) * .93 * s, y, H.z(y)) for s, y in ((1, 3.0), (1, 4.6), (1, 5.8), (0, 7.25), (-1, 5.8), (-1, 4.6), (-1, 3.0))], .62, 1, 1.0); crew(S, .55, 2.1, .75, 1); crew(S, -.8, -2.9, bz, 2, coat="Orange"); crew(S, .9, -4.95, bz, 5, coat="Orange")
    S.box((-.35, -.02, 3.3), (.35, .1, 3.45), "Black", .02); [S.box((x - .12, -.05, 3.31), (x + .12, -.02, 3.44), lamp(COOL, 60), .01) for x in (-.18, .18)]
    c = _afloat(name, coll, S, 25, L, B, path, speed, start, ocean, ocean_ob, .30, trim=lambda t: .012 + .012 * math.sin(TAU * t / 6.0), **k); _nav(c, 1.4, 2.0, 2.55, (0, -6.4, 1.6), (0, .16, 6.35)); _radar(c, (0, 1.6, 3.15), 1.1); S = Shape(); S.lathe([(2.9, .06), (3.15, .05)], WHITE, (0, 1.6, 0)); c.part(S, "scanner"); _flag(c, (0, -6.3, 2.6), c.motion, ocean)
    c.light("deck", (0, -.2, 3.3), 220, COOL, (0, -1, -.75), 95, .15); c.light("cabin", (0, 2., 2.5), 20, WARM, size=.4); return c


# ------------------------------------------------------------------ ferries
def small_ferry(coll, path, ocean, ocean_ob=None, speed=8., start=0., hull=WHITE, band=paint((.02, .13, .30), .3), name="P992_Craft_Ferry", **k):
    """32 m passenger ferry: lit saloon, open upper deck with awning and passengers, bridge, twin funnels."""
    S = Shape(); r = random.Random(8); L, B = 31., 7.4; H = Hull(L, B, [(0, 1.7), (.5, 1.75), (.8, 2.4), (1, 3.4)], 1.4, .92, .45, 2.2, 1.2, .30, .5, tail_rise=.5); H.skin(S, hull, band=(band, .55, .22), deck=1.3, cap=band, cap_r=.07)
    n = 11; p = 14.8 / n; W = 3.2; house(S, W, -9.0, 6.6, 1.3, 3.75, WHITE, [(-8.6 + i * p + .10, -8.6 + (i + 1) * p - .10, 2.15, 3.15) for i in range(n)], [(-2.9 + i * 1.18, -1.85 + i * 1.18, 2.2, 3.15) for i in range(5)], [(-.8, .8, 1.4, 3.35)], .7, over=.12, strip=lamp(WARM, 6))
    for s in (-1, 1):
        S.box((s * W, -8.9, 3.40), (s * (W + .012), 5.8, 3.55), band, 0); [S.box((s * .5, y, 1.7), (s * 2.9, y + .4, 1.78), "Seat", .02) or S.box((s * .5, y - .06, 1.75), (s * 2.9, y + .02, 2.35), "Seat", .03) for y in np.arange(-7.8, 5.2, .95)]
    for _ in range(34):
        bust(S, r.uniform(-2.8, 2.8), -7.6 + .95 * r.randint(0, 12), 1.78, r)
    z = 3.8; house(S, 1.9, 2.2, 5.9, z, 6.0, WHITE, [(2.5, 3.3, 4.75, 5.6), (3.5, 4.3, 4.75, 5.6), (4.5, 5.35, 4.75, 5.6)], [(-1.75, -.95, 4.75, 5.65), (-.85, -.03, 4.75, 5.65), (.03, .85, 4.75, 5.65), (.95, 1.75, 4.75, 5.65)], [(-.4, .4, 3.95, 5.7)], .45, over=.3, strip=lamp((1, .5, .3), .7)); crew(S, .3, 4.9, z, 4)
    railing(S, [(3.15, 5.6, z), (3.15, -9.0, z), (-3.15, -9.0, z), (-3.15, 5.6, z)], 1.05, 3, 1.4); [S.tube([(s * 2.9, y, z), (s * 2.9, y, 6.1)], .035, WHITE, 7) for s in (-1, 1) for y in (-6.5, -3.9, -1.3, 1.3)]; x = np.linspace(3.1, -3.1, 9); S.loft([np.r_[np.c_[x, 0 * x + y, 6.12 + .16 * (1 - (x / 3.1) ** 2)], np.c_[x[::-1], 0 * x + y, 6.06 + .16 * (1 - (x[::-1] / 3.1) ** 2)]] for y in (-6.9, 1.7)], paint((.60, .58, .52), .8, .3, 0), flip=True); [S.box((s * 1.3 - .05, -6.4, 6.08), (s * 1.3 + .05, 1.3, 6.12), lamp(WARM, 5), 0) for s in (-1, 1)]
    for y in np.arange(-6., 1.0, 1.05):
        for s in (-1, 1):
            S.box((s * .5, y, z + .4), (s * 2.6, y + .4, z + .46), "Wood", .015); S.box((s * .5, y - .05, z + .5), (s * 2.6, y, z + .85), "Wood", .015); [bust(S, s * (.85 + .62 * q), y + .15, z + .42, r) for q in range(3) if r.random() < .5]
    [crew(S, s * 2.8, y, z, i) for i, (s, y) in enumerate(((1, -2.), (1, .6), (-1, -4.6), (1, -8.2), (-1, 1.7)))]
    for s in (-1, 1):
        S.box((s * 1.7, -8.6, z), (s * 2.7, -7.2, 6.3), band, .12); S.tube([(s * 2.2, -8.1, 6.2), (s * 2.2, -8.3, 6.9)], .16, "Black", 12); [S.lathe([(-.55, .0), (-.53, .26), (-.45, .33), (.45, .33), (.53, .26), (.55, 0)], WHITE, (s * 3.0, y, z + .38), "y", 18) for y in (2.9, 4.6)]
        railing(S, [(s * H.beam(y) * .95, y, H.z(y)) for y in (9.0, 11., 13., 14.8)] + [(0, 16.9, H.z(16.0))], .9, 2, 1.1); [S.tube([(s * (H.beam(y, 1.0) + .13), y + .32 * math.cos(a), 1.02 + .32 * math.sin(a)) for a in np.linspace(0, TAU, 13)], .10, "Rubber", 7, False) for y in (-11, -6, -1, 4)]
    S.tube([(0, 2.8, 6.1), (0, 2.5, 9.2)], [.12, .06], WHITE, 10); S.tube([(-.9, 2.65, 7.9), (.9, 2.65, 7.9)], .04, WHITE, 7); railing(S, [(-3.0, -13.8, 1.3), (-3.0, -9.2, 1.3)], 1.0, 2); railing(S, [(3.0, -13.8, 1.3), (3.0, -9.2, 1.3)], 1.0, 2)
    c = _afloat(name, coll, S, 40, L, B, path, speed, start, ocean, ocean_ob, .42, reach=600, life=38., **k); _nav(c, 2.1, 5.0, 5.4, (0, -14.9, 2.2), (0, 2.5, 9.3), .07); _radar(c, (0, 3.2, 7.2), 1.6); S = Shape(); S.box((-.12, 2.6, 6.95), (.12, 3.35, 7.15), WHITE, .02); c.part(S, "scanner"); _flag(c, (0, -14.9, 4.4), c.motion, ocean, w=1.5, h=1.0); [c.light(f"saloon{i}", (s * 3.9, y, 2.9), 60, WARM, size=1.5) for i, (s, y) in enumerate(((1, -4), (1, 4), (-1, -4), (-1, 4)))]; return c


def large_ferry(coll, path, ocean, ocean_ob=None, speed=10., start=0., hull=paint((.62, .64, .65), .35, .35, .2), band=paint((.03, .09, .17), .35), name="P992_Craft_BigFerry", **k):
    """178 m car ferry for the distance (600 m or more): rows of lit windows, lifeboats, funnel, masts."""
    S = Shape(); r = random.Random(11); L, B = 178., 28.; H = Hull(L, B, [(0, 14.), (.6, 14.), (.85, 15.), (1, 17.5)], 6.2, .97, .55, 2.6, 1.3, .16, .75, nu=81, tail_rise=3., foot=.55, cut=.82); H.skin(S, hull, band=(band, 9.5, 2.1), deck=(-.9,), deck_mat=paint((.10, .17, .13), .8, .6, 0), cap=hull, cap_r=.15, wl=.6, thick=.3); hx = lambda y, z: H.beam(y, z)
    decks = [(14., -80, 58, 13.6), (17.0, -78, 55, 13.6), (20., -62, 52, 12.8), (23., -50, 49, 12.8), (26., 22, 47, 13.2)]; warm = [lamp(c, s) for c, s in ((WARM, 3.2), ((1, .78, .5), 2.4), ((1, .55, .26), 1.6))]
    for i, (z, a, b, w) in enumerate(decks):                             # each window is a recessed pane; two in three are lit at night
        S.box((-w, a, z), (w, b, z + 2.9), WHITE, .12); S.box((-w - .5, a - .5, z + 2.86), (w + .5, b + .4, z + 3.02), WHITE, .05); n = int((b - a - 3) / 2.1)
        for s in (-1, 1):
            for q in range(n):
                y = a + 2 + q * 2.1; m = "GlassDark" if r.random() < .34 else r.choice(warm); S.box((s * (w - .02), y, z + 1.0), (s * (w + .03), y + (1.45 if i % 2 else 1.0), z + 2.05), m, 0); S.box((s * (w - .0), y - .06, z + .93), (s * (w + .015), y + (1.51 if i % 2 else 1.06), z + 2.12), "Black", 0)
            if i in (2, 3):
                railing(S, [(s * (w + .4), a, z), (s * (w + .4), b, z)], 1.1, 2, 6., .05, WHITE)
        for q in range(int(2 * w / 1.9)):
            S.box((-w + .5 + q * 1.9, b - .02, z + 1.0), (-w + 1.9 + q * 1.9, b + .03, z + 2.1), "GlassDark" if i > 2 or r.random() < .5 else warm[0], 0)
    for s in (-1, 1):
        for y in np.arange(-30, 32, 12.5):                              # lifeboats under davits
            S.tg(tg.blob((s * 14.0, y, 19.2), (1.5, 4.6, 1.35), "Orange", 2.6, (12, 20))); S.box((s * 12.6, y - 4.3, 18.2), (s * 15.6, y - 3.9, 21.4), WHITE, .1); S.box((s * 12.6, y + 3.9, 18.2), (s * 15.6, y + 4.3, 21.4), WHITE, .1)
        [S.box((s * (hx(y, 7.5) - .02), y - .5, 7.0), (s * (hx(y, 7.5) + .04), y + .5, 8.0), "GlassDark" if q % 3 else warm[1], 0) for q, y in enumerate(np.arange(-70, 45, 5.))]; S.box((s * 13.2, 41, 26.2), (s * 16., 45, 28.8), WHITE, .15)
    S.loft([[(c * x, y0 + e * ly + rk, z) for c, e in tg.rounded([(-1, -1), (1, -1), (1, 1), (-1, 1)], .5, 6)] for x, y0, ly, rk, z in ((4.6, -38, 7.5, 0, 25.8), (4.2, -38, 6.6, -1.4, 34.), (4.0, -38, 6.2, -1.9, 36.4))], band); [S.lathe([(36, .7), (38.5, .7), (38.5, .5), (37, .5)], "Black", (x, -40.5, 0), "z", 16) for x in (-1.8, 0, 1.8)]; S.tube([(0, 36, 29), (0, 34.5, 40)], [.7, .3], WHITE, 10); S.tube([(-3, 35, 36), (3, 35, 36)], .18, WHITE, 8); S.tube([(0, 78, 15.5), (0, 78, 24)], .22, WHITE, 8)
    c = _afloat(name, coll, S, 600, L, B, path, speed, start, ocean, ocean_ob, 1.1, reach=1500, life=95., fine=1.2, stiff=.15, **k); _nav(c, 16, 43, 28.9, (0, -88, 15.5), (0, 34.5, 40.4), .35); [c.light(f"deck{i}", (s * 17.5, y, 18), 2500, WARM, size=6) for i, (s, y) in enumerate(((1, -45), (1, 0), (1, 40), (-1, -45), (-1, 0), (-1, 40)))]; return c


# ------------------------------------------------------------------ speedboat
def speedboat(coll, path, ocean, ocean_ob=None, speed=17., start=0., hull=paint((.02, .022, .028), .12, .05, 1.), deck=paint((.70, .69, .65), .2, .1, .8), name="P992_Craft_Speedboat", spray=True, **k):
    """9 m deep-vee runabout, planing: bow up, two outboards, spray sheets, narrow fast wake."""
    S = Shape(); L, B = 8.8, 2.6; H = Hull(L, B, [(0, .78), (.4, .86), (.8, 1.02), (1, 1.10)], .42, .90, .30, 2.6, 1.15, .78, .75, tail_rise=.1, foot=.93, cut=.55); H.skin(S, hull, bottom=paint((.68, .68, .66), .2, .1, .6), boot=paint((.55, .06, .03), .25, .1), deck=.42, deck_mat="Deck", cap="Steel", cap_r=.022, wl=.10)
    y = H.P[:, -1, 1]; k0 = y > .55; ed = np.c_[H.b - .01, y, H.top + .012][k0]; rows = [np.c_[ed[:, 0] * q, ed[:, 1], ed[:, 2] + .15 * (1 - q * q) * smooth(4.6, 3, ed[:, 1])] for q in np.linspace(1, -1, 13)]; S.loft(rows, deck, False, False)           # foredeck
    for s in (-1, 1):
        ed = np.c_[H.b, y, H.top][~k0 | (y < .8)]; inn = ed - [.34, 0, 0]; S.loft([ed * (s, 1, 1) + [0, 0, .012], inn * (s, 1, 1) + [0, 0, .03], inn * (s, 1, 1) - [0, 0, .42]], deck, False, False, flip=s < 0)
    a = np.linspace(-1.15, 1.15, 25); m = tg.grid(np.stack([np.stack([1.02 * np.sin(a) * (1 - .10 * q), .35 + .95 * np.cos(a) - .55 * q, 1.02 + .02 * np.cos(a) + .46 * q * (.75 + .25 * np.cos(a))], 1) for q in np.linspace(0, 1, 5)]), "GlassDark"); S.tg(m); S.tube(np.stack([.918 * np.sin(a), -.20 + .95 * np.cos(a), 1.04 + .46 * (.75 + .25 * np.cos(a))], 1), .016, "Steel", 6)
    S.box((-.95, .45, .42), (.95, .95, 1.02), deck, .08); S.tg(tg.tube([(.45 + .17 * math.cos(q), .36 + .05 * math.sin(q), 1.0 + .16 * math.sin(q)) for q in np.linspace(0, TAU, 17)[:-1]], .016, "Black", 6, closed=True)); tan = paint((.34, .17, .075), .45, .15)
    for x in (-.45, .45):
        S.box((x - .27, -.62, .42), (x + .27, -.12, .80), tan, .06); S.box((x - .27, -.74, .74), (x + .27, -.60, 1.30), tan, .06)
    S.box((-.95, -2.0, .42), (.95, -1.45, .78), tan, .07); S.box((-.95, -2.16, .74), (.95, -1.98, 1.12), tan, .06); S.box((-.98, -3.6, .42), (.98, -2.2, .84), tan, .08); bust(S, .45, -.35, .80, random.Random(2)); bust(S, -.45, -.38, .80, random.Random(7)); bust(S, .3, -1.7, .78, random.Random(9))
    for x in (-.42, .42):
        S.tg(tg.blob((x, -4.62, 1.12), (.22, .36, .30), "Black", 3.2, (14, 20))); S.box((x - .10, -4.75, -.55), (x + .10, -4.42, .95), "Black", .05); S.box((x - .12, -4.9, .18), (x + .12, -4.35, .22), "Black", .01); S.box((x - .16, -4.86, .80), (x + .16, -4.5, .84), "Steel", .01); S.box((x - .08, -4.45, .55), (x + .08, -4.2, .85), "Iron", .02)
    c = _afloat(name, coll, S, 25, L, B, path, speed, start, ocean, ocean_ob, .26, reach=380, life=16., foam=1.1, trim=lambda t: .062 + .018 * math.sin(TAU * t / 1.7) + .012 * math.sin(TAU * t / 1.1 + 1), stiff=.8, level=0., **k); c.steps.insert(1, lambda t: setattr(c.root.location, "z", c.root.location.z + .20 + .05 * math.sin(TAU * t / 1.7 + 1))); _nav(c, .42, 3.3, 1.2, (0, -3.7, 1.75), (0, -3.7, 1.8), .035); S = Shape(); S.tube([(0, -3.7, .8), (0, -3.7, 1.75)], .012, "Steel", 6); c.part(S, "pole"); _flag(c, (.9, -4.1, 1.6), c.motion, ocean, w=.5, h=.32)
    c.plumes = [];
    if spray:
        M = c.motion
        for s, tag in ((1, "R"), (-1, "L")):
            def src(te, s=s):
                q = M.s(te) + .6; p, d = M.path.at(q), M.path.tangent(q); return p + np.stack([d[:, 1], -d[:, 0], 0 * q], 1) * s * 1.15 + [0, 0, .22]
            def vel(te, s=s):
                q = M.s(te); d = M.path.tangent(q); return np.stack([d[:, 1], -d[:, 0], 0 * q], 1) * s * 4.6 + d * M.speed(te)[:, None] * .45 + [0, 0, 1.2]
            c.plumes.append(Plume(name + "_spray" + tag, src, tuple(.3 * wind_to(ocean)), 40., .5, .06, .55, .9, -.3, 9., .06, vel, None, (.93, .95, .97), seed=5 + s, lumps=7, turb=.6, fade=.2))
            c.plumes.append(Spray(name + "_drops" + tag, src, vel, 7000, 1.05, tuple(wind_to(ocean)), (1.1, 1.5, 1.7), (2.4, 0, .25), seed=21 + s))
        [p.build(coll) for p in c.plumes]; c.steps.append(lambda t: [p.pose(t) for p in c.plumes])
    return c


# ------------------------------------------------------------------ sail
def apparent(motion, ocean, t):
    """(speed, angle off the bow 0..pi, lee side -1..1) of the wind felt on board; lee +1 = blowing towards starboard."""
    d = motion.dir(t, 4.)[:2]; d = d / np.hypot(*d); a = wind_to(ocean) - d * float(motion.speed(t)); r = np.array([d[1], -d[0]]); v = float(np.hypot(*a)); return v, math.acos(float(np.clip(-(a @ d) / max(v, 1e-6), -1, 1))), math.tanh(float(a @ r) / max(v, 1e-6) / .14)


def sailing_motion(path, ocean, start=0., top=3.7, t0=-90, t1=240):
    """Speed that follows the point of sail, from a cruising yacht's polar. Raises ValueError where the path points too close to the wind."""
    path = path if isinstance(path, Path) else Path(path); w = wind_to(ocean); W = np.hypot(*w); polar = lambda a: top * min(1, W / 7) * np.interp(np.degrees(a), [0, 34, 45, 60, 90, 120, 150, 180], [.0, .35, .72, .88, 1., .98, .85, .74])

    def v(s):
        d = path.tangent(s, 6.)[:2]; return max(float(polar(math.acos(float(np.clip(-(w @ d) / W / np.hypot(*d), -1, 1))))), .02)
    def run(sg, T):
        s, out = start, []
        for i in range(int(T / .5) + 1):
            q = v(s); out.append((sg * i * .5, q)); s += sg * q * .5
        return out
    a, b = run(-1, -t0), run(1, t1); tab = a[::-1] + b[1:]
    if min(q for _, q in b) < .3 * top * min(1, W / 7):
        raise ValueError("this path points closer than 40 degrees to the wind; turn the path or the wind")
    return Motion(path, tab, start)


def _mainsail(luff, foot, roach=.30, camber=.105):
    """Luff on the z axis at the origin, foot running aft; bulges towards +x with twist."""
    v, u = np.meshgrid(np.linspace(0, 1, 25), np.linspace(0, 1, 15), indexing="ij"); chord = foot * ((1 - v) ** .92 + roach * np.sin(math.pi * v) * .42 + .035); tw = .30 * v ** 1.2; x = camber * chord * 4 * u * (1 - u) * (1.25 - .5 * u) * (.35 + .65 * np.sin(math.pi * np.clip(v * .9 + .1, 0, 1))); y = -u * chord; S = Shape(); S.tg(tg.grid(np.stack([x * np.cos(tw) - y * np.sin(tw) * 1, y * np.cos(tw) + x * np.sin(tw) * 0, v * luff + .02 * u], 2), "Sail"))
    for q in (.24, .46, .68, .86):
        i = int(q * 24); P = S.V[0].reshape(25, 15, 3)[i]; S.tube(P + [.006, 0, 0], .008, "Black", 4, False)
    return S


def yacht(coll, path, ocean, ocean_ob=None, start=0., hull=WHITE, stripe=paint((.02, .07, .20), .25), name="P992_Craft_Yacht", motion=None, **k):
    """11.5 m sloop. Sails, heel and speed follow the wind felt on board; the boom swings across by itself when the wind changes side."""
    S = Shape(); L, B = 11.2, 3.5; H = Hull(L, B, [(0, .98), (.5, 1.02), (1, 1.32)], .55, .74, .42, 2.0, 1.05, .45, .28, tail_rise=.42, foot=.8, cut=.6); H.skin(S, hull, bottom=paint((.03, .06, .11), .6, .3, 0), boot=stripe, band=(stripe, .16, .035), deck=(-.06,), deck_mat="Deck", cap="Alu", cap_r=.022); S.prism([(-.6, -.4), (.9, -.4), (.55, -1.9), (-.55, -1.9)], -.07, .07, "Iron", "yz"); S.prism([(-4.7, -.1), (-4.2, -.1), (-4.3, -1.5), (-4.65, -1.5)], -.03, .03, WHITE, "yz")
    sec = lambda y, w, h: [(x * w, y, 1.0 + h * (1 - abs(x) ** 4) ** .5) for x in np.linspace(1, -1, 17)]; S.loft([sec(-1.3, 1.02, .46), sec(-1.2, 1.04, .52), sec(1.4, .92, .44), sec(2.9, .55, .20), sec(3.2, .42, .03)], WHITE, True, True, flip=True); [S.box((s * (.99 - .055 * j), -.9 + j * .85, 1.20), (s * (1.035 - .055 * j), -.25 + j * .85, 1.36), "GlassDark", .02) for s in (-1, 1) for j in range(3)]
    S.box((-.85, -4.6, .62), (.85, -1.35, 1.0), "Black", 0); [S.box((s * .85, -4.7, .72), (s * 1.22, -1.35, 1.24), WHITE, .05) for s in (-1, 1)]; [S.box((s * .5, -4.4, .8), (s * .85, -1.6, 1.10), "Wood", .03) for s in (-1, 1)]; S.tube([(0, -3.6, .8), (0, -3.6, 1.65)], .05, WHITE, 8); S.tg(tg.tube([(.42 * math.cos(q), -3.72, 1.68 + .42 * math.sin(q)) for q in np.linspace(0, TAU, 25)[:-1]], .014, "Steel", 6, closed=True)); mz, my = 15.2, 1.15
    S.tube([(0, my, .9), (0, my - .05, mz * .6), (0, my - .16, mz)], [.075, .07, .045], "Alu", 12); wire = lambda a, b, r=.0045: S.tube([a, b], r, "Steel", 4, False); wire((0, 5.75, 1.25), (0, my - .1, mz - .5)); wire((0, -5.35, 1.0), (0, my - .16, mz))
    for s in (-1, 1):
        S.tube([(0, my - .05, 8.2), (s * .95, my - .2, 8.35)], [.03, .018], "Alu", 7); wire((s * 1.52, my - .25, 1.0), (s * .95, my - .2, 8.35)); wire((s * .95, my - .2, 8.35), (0, my - .15, mz - .7)); wire((s * 1.4, my - .6, 1.0), (0, my - .05, 8.2)); railing(S, [(s * H.beam(y) * .94, y, H.z(y)) for y in (-5.2, -3, -.5, 2, 4.2)], .60, 1, 2.2, .012, "Steel"); S.lathe([(1.22, .10), (1.34, .08), (1.40, .10)], "Steel", (s * 1.05, -2.1, 0), "z", 14)
    railing(S, [(H.beam(4.2) * .94, 4.2, H.z(4.2)), (.35, 5.5, 1.28), (-.35, 5.5, 1.28), (-H.beam(4.2) * .94, 4.2, H.z(4.2))], .60, 1, .9, .014, "Steel"); crew(S, 0, -4.15, .62, 3); m = motion or sailing_motion(path, ocean, start); state = {}

    def felt(t):
        """Smoothed over a few seconds so that sheets and hull have weight."""
        q = [apparent(m, ocean, t - e) for e in (0, .7, 1.4, 2.1)]; return tuple(np.mean(np.array(q), axis=0))
    def heel(t):
        v, a, lee = felt(t); return lee * min(.40, .0052 * v * v * max(math.sin(a), 0) * (1.25 - .45 * a / math.pi)) + .02 * math.sin(TAU * t / 4.0 + start)
    c = _afloat(name, coll, S, 25, L, B, m, None, None, ocean, ocean_ob, .12, reach=160, life=9., foam=.75, heel=heel, stiff=.35, **k); c.felt = felt; boom = c.empty("boom", at=(0, my - .1, 2.15)); q = Shape(); q.tube([(0, 0, 0), (0, -4.55, .06)], .055, "Alu", 10); c.part(q, "spar", boom, glow=False); main = c.part(_mainsail(12.3, 4.35), "main", boom, (0, -.08, .12), glow=False)
    stay = c.empty("stay", at=(0, 5.62, 1.55)); dv = np.array([0, my - .1 - 5.75, mz - .5 - 1.25]); stay.rotation_euler[0] = -math.atan2(dv[1], dv[2]); jib = c.part(_mainsail(12.6, 4.3, -.10, .13), "jib", stay, glow=False)

    def trim(t):
        v, a, lee = felt(t); d = float(np.clip((math.degrees(a) - 22) * .72, 4, 80)); boom.rotation_euler[2] = lee * math.radians(d) ; jib.rotation_euler[2] = lee * math.radians(min(d + 7, 62)); f = lee * (1 + .03 * math.sin(TAU * t * .9)); main.scale[0] = jib.scale[0] = f if abs(f) > .03 else .03
    c.steps.insert(1, trim); sp = Shape(); [sp.tg(tg.blob((s * .5, 5.35, 1.5), (.035,) * 3, lamp(q_, 40), 2, (6, 9))) for s, q_ in ((-1, RED), (1, GREEN))]; sp.tg(tg.blob((0, my - .16, mz + .08), (.05, .05, .06), lamp((1, .9, .75), 50), 2, (6, 9)), tg.blob((0, -5.4, 1.65), (.04,) * 3, lamp((1, .9, .75), 40), 2, (6, 9))); c.part(sp, "nav"); c.light("cabin", (0, -1.7, 1.5), 8, WARM, size=.2); return c


def sailboats(coll, path, ocean, ocean_ob=None, start=0., gap=38., lane=16., name="P992_Craft_Sail", **k):
    """Three yachts on side-by-side lanes of one path round a headland. Returns a list."""
    p = path if isinstance(path, Path) else Path(path); s = np.linspace(0, p.length, 160); d = p.tangent(s, 8.); r = np.stack([d[:, 1], -d[:, 0], 0 * s], 1); looks = ((WHITE, paint((.02, .07, .20), .25)), (paint((.015, .05, .13), .2, .2, .7), paint((.6, .6, .57), .3)), (paint((.42, .035, .02), .25, .2, .6), WHITE))
    return [yacht(coll, Path(p.at(s) + r * o * lane), ocean, ocean_ob, start - g * gap, h, b, f"{name}{i}", **k) for i, (o, g, (h, b)) in enumerate(zip((0, 1., -.8), (0, .8, 1.9), looks))]


# ------------------------------------------------------------------ longship
def longship(coll, path, ocean, ocean_ob=None, speed=3.8, start=0., stripes=((.62, .57, .46), (.34, .045, .03)), name="P992_Craft_Longship", **k):
    """23 m open clinker ship under a square sail: overlapping strakes, spiral stems, shields, oars stowed, crew of 16."""
    S = Shape(); r = random.Random(4); L, B = 20.5, 4.9; H = Hull(L, B, [(0, 2.9), (.12, 1.75), (.35, 1.08), (.65, 1.08), (.88, 1.8), (1, 3.0)], .62, .9, .5, 2.0, 1.15, .85, .32, nu=73, nv=19, pointed=True, stern_e=1.15, foot=.9, cut=.70); P = H.P; tar = paint((.085, .040, .018), .5, .5, .1); tar2 = paint((.115, .058, .027), .55, .5, .1)
    for j in range(0, 18, 2):                                           # nine overlapping planks a side
        a, b = P[:, j], P[:, min(j + 2, 18)]; n = tg.unit(np.cross(np.gradient(P[:, j], axis=0), b - a)); n = n * np.sign(n[:, :1] + 1e-9); o = n * .035
        for s in (-1, 1):
            f = (s, 1, 1); S.loft([(a + o * .2) * f, (a + o) * f, (b + o * .9) * f, b * f], tar if j % 4 else tar2, False, False, flip=s > 0); S.loft([(a - n * .01) * f, (b - n * .01) * f], "Wood", False, False, flip=s < 0)
    for s in (-1, 1):
        S.tube(P[:, -1] * (s, 1, 1) + [0, 0, .03], .05, "Wood", 7)
        for i in range(16):                                             # shields overlapping along the rail
            y = -6.3 + i * .82; x = H.beam(y); c0 = [((.40, .06, .03), (.02, .07, .13), (.55, .40, .10), (.45, .42, .35))[k_] for k_ in (i % 4, (i * 3 + 1) % 4)]; q = Shape(); [q.prism([(0, 0)] + [(.44 * math.cos(b), .44 * math.sin(b)) for b in np.linspace(g * math.pi / 2, (g + 1) * math.pi / 2, 9)], 0, .025, paint(c0[g % 2], .7, .6, 0), "yz") for g in range(4)]; q.lathe([(-.005, .42), (-.005, .455), (.035, .455), (.035, .42), (-.005, .42)], "Iron", axis="x", n=28); q.lathe([(.02, .11), (.07, .09), (.10, .045), (.105, 0)], "Iron", axis="x", n=16); S.merge(q, moved(s * (x + .06), y, H.z(y) + .02, 0 if s > 0 else math.pi, ry=.08))
        for i in range(12):                                             # oars laid on trestles
            S.tube([(s * (.5 + .05 * (i % 4)), -4.8 + .12 * i, 1.55 + .06 * (i // 4)), (s * (.5 + .05 * (i % 4)), .6 + .12 * i, 1.55 + .06 * (i // 4))], .032, "Wood", 6)
    for e in (1, -1):                                                   # stem posts rising into a plain spiral
        i = -1 if e > 0 else 0; p = P[i, -1]; low = P[i, 0]; c0 = np.array([0, p[1] + e * .25, p[2] + 1.55]); a = np.linspace(0, 2.6 * math.pi, 44); R = .62 * (1 - a / (3.05 * math.pi)); sp = np.stack([0 * a, c0[1] - e * R * np.cos(a + math.pi) * 1, c0[2] + .0 - R * np.sin(a + math.pi) * -1], 1); sp = sp[::1]; Q = np.r_[[low * (0, 1, 1), (low * .5 + p * .5) * (0, 1, 1) + [0, e * .10, 0], p * (0, 1, 1) + [0, e * .05, 0]], [[0, sp[0][1] + e * .02, sp[0][2] - .7]], sp]; S.tg(tg.tube(Q, np.r_[.10, .11, .11, .10, np.linspace(.10, .045, 44)], tar2, 10, k=90, e=3.))
    [S.box((-H.beam(y, .55) + .08, y - .14, .52), (H.beam(y, .55) - .08, y + .14, .57), "Wood", .012) for y in np.arange(-6.6, 6.9, .82)]; w = np.array([max(H.beam(y, .28) - .1, .05) for y in P[:, -1, 1]]); a = np.c_[w, P[:, -1, 1] * .93, 0 * w + .28]; S.loft([a, a * (-1, 1, 1)], "Deck", False, False)
    S.box((-.3, -.6, .28), (.3, 1.2, .62), "Wood", .06); S.tube([(0, .2, .3), (0, .2, 10.4)], [.15, .09], "Wood", 12); [S.tube([(s * x, y, z), (0, .2, 10.1)], .014, "Rope", 5, False) for s in (-1, 1) for x, y, z in ((2.25, -1.4, 1.1), (2.25, -.5, 1.1))]; S.tube([(0, 9.8, 2.7), (0, .2, 10.2)], .016, "Rope", 5, False); S.tube([(0, -9.8, 2.7), (0, .2, 10.2)], .016, "Rope", 5, False)
    for i in range(15):
        s = (-1) ** i; y = -6.2 + .82 * (i // 2) + (1.8 if i > 7 else 0); bust(S, s * (H.beam(y, .55) - .55), y, .57, r)
    crew(S, .75, -8.3, .75, 3); S.prism([(-8.7, 1.6), (-8.35, 1.6), (-8.2, -.9), (-8.8, -.9)], H.beam(-8.5) + .05, H.beam(-8.5) + .11, "Wood", "yz"); S.tube([(H.beam(-8.5) + .08, -8.5, 1.7), (.6, -8.45, 1.75)], .025, "Wood", 6); m = path if isinstance(path, Motion) else Motion(path, speed, start)
    c = _afloat(name, coll, S, 25, L, B, m, None, None, ocean, ocean_ob, .16, reach=200, life=11., foam=.8, heel=lambda t: apparent(m, ocean, t)[2] * .055 * math.sin(apparent(m, ocean, t)[1]) + .02 * math.sin(TAU * t / 5), stiff=.5, **k); yard = c.empty("yard", at=(0, .38, 9.3)); q = Shape(); q.tube([(-4.7, 0, 0), (0, 0, .03), (4.7, 0, 0)], [.05, .085, .05], "Wood", 9)
    u, v = np.meshgrid(np.linspace(-1, 1, 40), np.linspace(0, 1, 23), indexing="ij"); bel = 1.35 * (1 - np.abs(u) ** 2.4) ** .8 * np.sin(math.pi * np.clip(v * .82 + .02, 0, 1)) ** .8 + .02 * np.sin(u * 40) * v; G = np.stack([u * (4.5 + .15 * v), bel + .02, -7.0 * v + .55 * v * (1 - u * u) * .8], 2); g = tg.grid(G, "Sail"); C = g.centres(); U = C[:, 0] / 4.57; [U := C[:, 0] / (4.5 + .15 * -C[:, 2] / (7 - .44 * (1 - U * U))) for _ in range(3)]; st = np.floor((U + 1) * 6.5).astype(int) % 2; g.M[:] = "Sail"; g.M[st == 1] = "SailRed"; q.tg(g); [q.tube([(x, .03 + 1.35 * (1 - abs(x / 4.5) ** 2.4) ** .8 * .0 - .03, 0), (x, -.02, -.12)], .012, "Rope", 4) for x in np.linspace(-4.4, 4.4, 17)]; rig = c.part(q, "sail", yard, glow=False)

    def trim(t):                                                        # yard braced so that the cloth fills from behind; it never pivots past what the shrouds allow
        v_, a_, lee = apparent(m, ocean, t); yard.rotation_euler[2] = lee * -float(np.clip((math.pi - a_) * .55, 0, math.radians(42))); rig.scale[1] = .82 + .10 * math.sin(TAU * t / 3.3) * .5 + .05 * math.sin(TAU * t / 1.9)
    c.steps.insert(1, trim); f = Shape(); [f.tg(tg.blob((s * .55, y, 1.55), (.07, .07, .11), lamp((1, .42, .10), 26), 2, (8, 10))) for s, y in ((1, 7.4), (-1, -7.6), (1, -1.6))]; c.part(f, "lanterns"); [c.light(f"lantern{i}", (0, y, 1.8), 22, (1, .45, .12), size=.12, blink=lambda t, i=i: .85 + .08 * math.sin(TAU * t * 1.3 + i) + .07 * math.sin(TAU * t * 2.9 + 2 * i)) for i, y in enumerate((7.2, -7.4, -1.6))]; return c


# ------------------------------------------------------------------ seaplane
def seaplane(coll, touchdown, bearing, ocean, ocean_ob=None, t_touch=8., body=WHITE, band=paint((.50, .10, .02), .25, .15, .6), name="P992_Craft_Seaplane", approach=33., spray=True, **k):
    """Single-engine high-wing floatplane that glides in, flares, touches at `touchdown` (x, y) at second t_touch, settles and taxies on.
    bearing: compass-style heading in radians (0 = +Y, clockwise). Land into the wind: `bearing = seaplane_bearing(ocean)`."""
    d = np.array([math.sin(bearing), math.cos(bearing), 0]); P0 = np.array([*touchdown[:2], 0.]); air = 700.; tab = [(-30, 38), (t_touch - 9, 36), (t_touch, approach * .82), (t_touch + 3, 20), (t_touch + 7, 9.5), (t_touch + 12, 4.5), (t_touch + 18, 3.5), (t_touch + 80, 3.5)]; tmp = Motion([P0, P0 + d], tab); s0 = -float(tmp.s(t_touch)); path = Path([P0 - d * air, P0 + d * 900], fine=2.); m = Motion(path, tab, air + s0)
    alt = lambda t: float(np.interp(t, [t_touch - 30, t_touch - 5, t_touch - 2.2, t_touch], [88., 8.5, 1.3, 0.])) if t < t_touch else 0.; S = Shape(); prof = [(-5.1, .10, .16, .10, 1.95), (-4.2, .19, .30, .24, 1.88), (-2.6, .42, .52, .55, 1.72), (-.9, .60, .72, .86, 1.62), (.6, .63, .72, .95, 1.58), (1.7, .60, .60, .82, 1.52), (2.9, .50, .48, .55, 1.50), (3.55, .40, .40, .42, 1.50)]
    yy = np.linspace(-5.1, 3.55, 60); q = np.array(prof); f = [tg.Guide(q[:, [0, i]], .25)(yy) for i in range(1, 5)]; a = np.linspace(0, TAU, 40, endpoint=False); G = np.stack([np.stack([f[0] * tg.spow(math.cos(b), .72), yy, f[3] + (f[2] if math.sin(b) > 0 else f[1]) * tg.spow(math.sin(b), .72)], 1) for b in a], 1); g = tg.grid(G, body, closed_v=True); g = g if (g.N[:, 2] * (g.V[:, 2] - 1.6) > 0).mean() > .5 else tg.grid(G, body, closed_v=True, flip=True); g = tg.fix_out(g)
    g.paint(lambda P: np.abs(P[:, 2] - 1.52 - .04 * P[:, 1]) - .10, band)
    for w in ([(.62, 1.78), (1.28, 1.80), (1.05, 2.30), (.62, 2.34)], [(-.28, 1.78), (.52, 1.78), (.52, 2.34), (-.28, 2.34)], [(-1.2, 1.78), (-.38, 1.78), (-.38, 2.32), (-1.1, 2.24)], [(-2.0, 1.80), (-1.32, 1.78), (-1.24, 2.20), (-1.8, 2.10)]):
        e = g.paint(tg.side_field(tg.rounded(w, .07), .2), "GlassDark"); g.recess(e, lambda V, N: -N * .015, "Rubber")
    e = g.paint(lambda P: np.maximum(np.maximum(1.92 - P[:, 2], np.abs(P[:, 0]) - .46), np.maximum(1.15 - P[:, 1], P[:, 1] - 2.2)), "GlassDark"); S.tg(g); S.lathe([(3.5, .40), (3.62, .38), (3.75, .22)], "Black", (0, 0, 1.5), "y", 26); S.lathe([(3.6, .17), (3.8, .16), (4.02, .09), (4.12, 0)], "Alu", (0, 0, 1.5), "y", 20)

    def wing(span, c0, c1, t_, place, m_, dih=0., y_sweep=0.):
        x = np.r_[np.linspace(1, 0, 12) ** 1.6, np.linspace(0, 1, 12)[1:] ** 1.6]; th = 5 * t_ * (.2969 * np.sqrt(x) - .126 * x - .3516 * x ** 2 + .2843 * x ** 3 - .1036 * x ** 4); th[:12] *= -.55; cam = .06 * t_ * 4 * x * (1 - x); return [place(z_, (.27 - x) * (c0 + (c1 - c0) * abs(z_)) - y_sweep * abs(z_), (th + cam) * (c0 + (c1 - c0) * abs(z_)) * (1 if abs(z_) < .99 else .35), dih * abs(z_)) for z_ in span]
    sp = np.r_[-1, -.985, np.linspace(-.95, .95, 9), .985, 1]; S.loft(wing(sp, 1.85, 1.35, .14, lambda z_, y, h, dh: np.stack([0 * y + z_ * 7.1, y + .55, 2.62 + h + dh], 1), body, .18), body, True, True); S.loft(wing(sp, 1.15, .70, .10, lambda z_, y, h, dh: np.stack([0 * y + z_ * 2.4, y - 4.45, 2.02 + h], 1), body), body); fin = np.linspace(0, 1, 6); S.loft(wing(fin, 1.7, .75, .10, lambda z_, y, h, dh: np.stack([h - .0, y - 4.45 - .55 * z_, 2.0 + 0 * y + z_ * 1.55], 1), band), band)
    for s in (-1, 1):
        S.loft(wing(np.linspace(.62, .97, 4), .42, .32, .06, lambda z_, y, h, dh: np.stack([0 * y + s * z_ * 7.1, y - .62, 2.60 + h + .18 * abs(z_)], 1), band), band); S.tube([(s * .55, .55, 1.15), (s * 3.5, .62, 2.66)], .045, body, 8); S.tube([(s * .55, -.35, 1.2), (s * 3.4, -.35, 2.62)], .035, body, 8); F = Hull(6.6, .78, [(0, .32), (.5, .42), (1, .40)], .46, .25, .55, 2.6, 1.1, .75, .25, nu=41, nv=14, tail_rise=.42, foot=.7, cut=.75); q = Shape(); F.skin(q, body, bottom=body, boot=band, deck=(-.005,), deck_mat=body, cap=body, cap_r=.012, wl=-3); S.merge(q, moved(s * 1.32, .7, -.02))
        [S.tube([(s * 1.32, y0, .38), (s * x1, y1, z1)], .035, body, 7) for y0, x1, y1, z1 in ((2.0, .45, 1.6, 1.05), (.1, .5, .2, 1.0), (.1, .45, 1.6, 1.05))]; S.box((s * 1.28, -2.75, -.35), (s * 1.36, -2.55, .35), "Alu", .01)
    [S.tube([(-1.32, y, .36), (1.32, y, .36)], .03, body, 7) for y in (2.0, .1)]; bust(S, -.28, .8, 1.42, random.Random(1)); wt = wind_to(ocean); trim = lambda t: float(np.interp(t, [t_touch - 9, t_touch - 5, t_touch - 1.5, t_touch + 1, t_touch + 6, t_touch + 11], [-.045, -.02, .10, .085, .035, .015]))
    G_ = lambda te: smooth(t_touch, t_touch + .5, te) * np.clip(np.interp(te, m.t, m.v) / 14., .22, 1); c = _afloat(name, coll, S, 40, 6.6, 3.0, m, None, None, ocean, ocean_ob, .22, reach=260, life=12., trim=trim, stiff=.8, gain=G_, **k); base = c.steps[0]

    def fly(t):
        """Between air and water the sea takes over the pose over one second."""
        base(t); w = float(smooth(t_touch - .4, t_touch + 1., t)); o = c.root; o.location.z = o.location.z * w + max(alt(t), 0) + (1 - w) * .25; o.rotation_euler = (o.rotation_euler[0] * w + trim(t) * (1 - w), o.rotation_euler[1] * w + (1 - w) * .02 * math.sin(TAU * t / 5), o.rotation_euler[2])
    c.steps[0] = fly; pr = c.empty("prop", at=(0, 3.9, 1.5)); q = Shape(); [q.loft([[(math.cos(b) * r_ - math.sin(b) * w_, .05 * h_, math.sin(b) * r_ + math.cos(b) * w_) for w_, h_ in ((-ww, -1), (ww, 1), (ww * .9, 1.6))] for r_, ww in ((.15, .06), (.6, .10), (1.05, .05))], "Black") for b in (0, TAU / 3, 2 * TAU / 3)]; c.part(q, "blades", pr, glow=False); c.steps.append(lambda t: setattr(pr.rotation_euler, "y", (TAU * 31.7 * t) % TAU)); nv = Shape(); [nv.tg(tg.blob((s * 7.12, .3, 2.82), (.04, .10, .04), lamp(q_, 60), 2, (6, 9))) for s, q_ in ((-1, RED), (1, GREEN))]; [nv.tg(tg.blob((s * 2.2, 1.12, 2.64), (.10, .03, .06), lamp(HEAD, 160), 2, (6, 9))) for s in (-1, 1)]; c.part(nv, "nav"); st = Shape(); st.tg(tg.blob((0, -5.2, 3.62), (.05, .05, .07), lamp(RED, 200), 2, (6, 9))); c.part(st, "beacon", blink=flash(1.2, .12)); [c.light(f"land{i}", (s * 2.2, 1.2, 2.6), 900, HEAD, (0, 1, -.16), 26, .1) for i, s in enumerate((-1, 1))]; c.plumes = []
    if spray:
        for s, tag in ((1, "R"), (-1, "L")):
            def src(te, s=s):
                p = m.pos(te); return p + np.array([d[1], -d[0], 0]) * s * 1.5 - d * .6 + [0, 0, .1]
            vel = lambda te, s=s: np.array([d[1], -d[0], 0]) * s * 3.4 + d * m.speed(te)[:, None] * .5 + np.array([0, 0, 2.]); c.plumes.append(Plume(name + "_spray" + tag, src, tuple(.35 * wt), 40., .8, .10, .7, .85, -.4, 8., .08, vel, lambda te: smooth(t_touch, t_touch + .25, te) * smooth(7, 17, m.speed(te)), (.93, .95, .97), seed=8 + s, lumps=7, turb=.6, fade=.25))
            c.plumes.append(Spray(name + "_drops" + tag, src, vel, 8000, 1.2, tuple(wt), (1.4, 2.0, 1.9), (.8, 0, .2), lambda te: smooth(t_touch, t_touch + .2, te) * smooth(6, 16, m.speed(te)), seed=31 + s))
        [p.build(coll) for p in c.plumes]; c.steps.append(lambda t: [p.pose(t) for p in c.plumes])
    return c


def seaplane_bearing(ocean):
    """Heading straight into the wind."""
    w = -wind_to(ocean); return math.atan2(w[0], w[1])
