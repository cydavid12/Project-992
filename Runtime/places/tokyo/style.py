"""How Tokyo builds: narrow tiled fronts with sign stacks, plain side walls with pipes and air conditioners, office towers with small-window grids. Used by wg_buildings.City.

Usage codes of PLATEAU: 401 office, 402 commerce, 403 hotel, 404 mixed commerce, 411 house, 412 flats, 413 and 414 dwellings over shops, 421 government, 422 culture, 431 transport, 441 works.
"""
import importlib.util
import math
import os

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))


def _tex():
    s = importlib.util.spec_from_file_location("p992_tokyo_tex", os.path.join(HERE, "textures.py"))
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


X = _tex()
WHITE = ["e9e8e3", "dedcd5", "d3d0c7", "e4dfd2", "cfcfcc", "f0efeb"]
MID = ["bdb4a6", "a89c8c", "9c9d9c", "8c9092", "b3a493", "c7bba7", "97887a"]
DARK = ["5b5550", "4a4c4e", "6b5a4e", "3a3c3e", "7a6250", "55606a"]
TILE = WHITE * 2 + MID + DARK[:3]
STYLES = {
    "pencil": dict(fam="masonry", fh=3.4, gh=3.7, bay=2.3, w=1.95, h=1.95, sill=.75, wall=TILE, par=1.1, frame="slider", mat="jp_tile", far="jp_tile_far", age=(.1, .7), shops=True),
    "ribbon": dict(fam="masonry", fh=3.5, gh=3.8, bay=3.1, w=2.95, h=2.0, sill=.75, wall=WHITE + MID + DARK, par=1.2, frame="slider", mat="jp_panel", far="jp_panel_far", age=(.1, .6), shops=True),
    "curtain": dict(fam="glass", fh=3.7, gh=4.2, bay=1.5, w=1.42, h=3.0, sill=.4, wall=["6e7478", "8b9194", "4c5257", "a5a9aa"], par=1.4, frame="fixed", shops=True),
    "zakkyo": dict(fam="masonry", fh=3.0, gh=3.2, bay=2.1, w=1.65, h=1.5, sill=.85, wall=TILE + ["d8c9a8", "c8b48e"], par=.7, frame="slider", mat="wall", age=(.4, 1.0), shops=True),
    "mansion": dict(fam="condo", fh=2.95, gh=3.6, bay=3.1, w=2.3, h=2.0, sill=.1, wall=WHITE + MID, par=1.1, frame="slider", mat="jp_tile", far="jp_tile_far", age=(.15, .6)),
    "tower": dict(fam="masonry", fh=3.85, gh=7.5, bay=2.7, w=2.0, h=1.95, sill=.85, wall=["8a7560", "9b8b78", "a6a7a4", "c9c6bd", "77706a", "b8b2a6"], par=2.5, frame="fixed", mat="jp_panel", far="jp_panel_far", age=(.05, .3)),
    "tower_glass": dict(fam="glass", fh=4.1, gh=8.0, bay=1.6, w=1.5, h=3.2, sill=.45, wall=["59636b", "7b868d", "3f474e"], par=2.5, frame="fixed"),
    "corner": dict(fam="glass", fh=4.3, gh=5.0, bay=1.2, w=1.1, h=3.6, sill=.3, wall=["8d9294"], par=1.5, frame="fixed", shops=True),
    "house": dict(fam="villa", fh=2.8, gh=2.9, bay=2.7, w=1.6, h=1.2, sill=.95, wall=["d9d3c4", "e6e1d6", "bfb6a6", "8f8578", "cfc8ba"], par=.3, frame="slider", pitched=.6, age=(.3, .9)),
    "public": dict(fam="masonry", fh=3.7, gh=4.0, bay=3.0, w=2.5, h=1.9, sill=.9, wall=["cfcac0", "b9b4aa", "ded9cf"], par=.9, frame="casement", mat="jp_tile", far="jp_tile_far", age=(.2, .7))}


def classify(city, h):
    if h.kind in ("roof", "shelter", "carport"):
        return None
    h.look = look(city, h)
    return STYLES[h.look]["fam"], h.look


CORNER = (-614.0, 163.0)                                         # the round house at the big crossing, with its band of screens


def look(city, h):
    from shapely.geometry import Point
    if h.poly.contains(Point(CORNER)):
        return "corner"
    r, u, H = h.r, str(h.kind), h.H
    west = h.c[0] < -880
    if H > 62:
        return "tower_glass" if r.random() < (.25 if west else .4) else "tower"
    if u in ("411",) and H < 13:
        return "house"
    if u in ("421", "422", "431", "441"):
        return "public" if h.area > 150 else "zakkyo"
    if u in ("412",) and H > 9:
        return "mansion"
    if H < 11:
        return "zakkyo" if u != "411" else "house"
    k = r.random()
    if h.area > 900:
        return "curtain" if k < .35 else "ribbon"
    return "pencil" if k < .44 else "ribbon" if k < .70 else "curtain" if k < .90 else "zakkyo"


def quad(m, p, kind, i, seed, gain=1.0):
    """Sign face: p (4, 3) lower left, lower right, upper right, upper left as the reader sees it."""
    a, t, b, z = X.uv(kind, i)
    m.quads("jp_sign", np.asarray(p)[None], uv=np.array([[[a, z], [b, z], [b, t], [a, t]]]), c0=(seed, gain, 0, 0))


def board(m, w, u0, u1, v0, v1, d, kind, i, r, deep=.16, gain=1.0):
    """Light box flat on the wall."""
    c = np.array([.35, .35, .36, .3])
    w.box(m, "trim", u0, u1, v0, v1, 0, d, c, "lrtb")
    quad(m, [w.p(u0, v0, d + .004), w.p(u1, v0, d + .004), w.p(u1, v1, d + .004), w.p(u0, v1, d + .004)], kind, i, r.random(), gain)


def blade(m, w, u, v0, v1, w0, w1, kind, i, r, thick=.26, gain=1.0):
    """Light box standing out from the wall, read by the traffic from both directions."""
    a, b = u - thick / 2, u + thick / 2
    c = np.array([*([.62, .62, .61] if r.random() < .6 else [.12, .12, .13]), .3])
    w.box(m, "trim", a, b, v0, v1, w0, w1, c, "ftb" + "k")
    s = r.random()
    quad(m, [w.p(a, v0, w0), w.p(a, v0, w1), w.p(a, v1, w1), w.p(a, v1, w0)], kind, i, s, gain)
    quad(m, [w.p(b, v0, w1), w.p(b, v0, w0), w.p(b, v1, w0), w.p(b, v1, w1)], kind, i, s, gain)


def shop_dress(city, m, h, w, row, lod, rk):
    """Shops are dressed in ground(), together with the rest of the front."""


def dress(city, m, h, w, rows, lod, rk, wc, top):
    if getattr(h, "look", "house") == "house" or lod >= 2 or w.L < 1.2:
        return
    if h.look == "corner":
        return corner(m, h, w, lod, top)
    vis = w.hide <= 0
    up = [q for q in rows if q[0] > 0]
    L = w.L
    tc = np.array([*h.trim * .8, wc[3] * .7])
    r = np.random.default_rng(int(rk.integers(1 << 31)))
    if h.look in ("pencil", "zakkyo", "ribbon", "public") and vis:
        w.box(m, "trim", 0, L, top - .06, top + .03, -.24, .05, np.array([.6, .6, .59, .4]), "ftb")          # metal coping
    if not w.front:
        if vis and h.H < 62:
            services(m, h, w, rows, lod, r, top)
        return
    if h.look in ("tower", "tower_glass", "public"):
        return
    k = h.kind
    busy = k in ("402", "404", "413", "414", "403", "401", "None") or h.look == "zakkyo"
    n = len(up)
    if w.shop and rows and rows[0][0] == 0:
        ground(m, h, w, rows[0], lod, r, busy)
    if w.shop and L > 3.2 and n and busy:
        dens = .92 if h.c[1] > h_line(h.c[0]) else .7                                                       # Kabukicho side is fuller
        if r.random() < dens:
            stack(m, h, w, up, lod, r, top)
            if L > 9 and r.random() < dens * .7:
                stack(m, h, w, up, lod, r, top)
        if n >= 2 and L > 4 and r.random() < .55 * dens:
            films(m, h, w, up, r)
        if h.H > 15 and L > 6 and r.random() < .55 * dens:
            roof_sign(m, h, w, r, top, lod)
        if h.look == "ribbon" and n > 2 and L > 8 and r.random() < .35 * dens:                              # one large picture screen
            z, x = up[1][7] + .2, min(L * .8, 9.0)
            board(m, w, L / 2 - x / 2, L / 2 + x / 2, z, z + x * .6, .35, "screen", int(r.integers(8)), r, gain=1.8)
    elif h.look != "mansion" and n and L > 3 and r.random() < .5:
        blade(m, w, .3 if r.random() < .5 else L - .3, h.gh + .2, h.gh + 1.0, .12, .9, "floor", int(r.integers(64)), r)


def corner(m, h, w, lod, top):
    """Ribbed glass below, a dark band with wide curved screens, bright picture boards, a dark crown with lettering. Everything runs round the curve by arc length."""
    if w.hide > 0:
        return
    q = np.asarray(h.poly.exterior.coords)[:-1]
    d = np.r_[0, np.cumsum(np.hypot(*np.diff(np.r_[q, q[:1]], axis=0).T))]
    s0 = float(d[int(np.argmin(np.hypot(*(q - w.a).T)))])
    L = w.L
    z = [0, top * .43, top * .62, top * .88, top + 1.2]
    dark, light = np.array([.018, .018, .02, .25]), np.array([.55, .55, .54, .3])
    u = np.arange((-s0) % .6, L, .6)
    if lod == 0:
        w.box(m, "trim", u - .04, u + .04, h.gh, z[1], .02, .3, light, "flr")
    w.box(m, "trim", 0, L, z[1], z[2], 0, .5, dark, "ftb")
    w.box(m, "trim", 0, L, z[2], z[3], 0, .6, light * [.7, .7, .7, 1], "ftb")
    w.box(m, "trim", 0, L, z[3], z[4], 0, .7, dark, "ftbk")

    def strip(period, width, v0, v1, off, kind, pick, gain):
        for n in range(int(s0 // period), int((s0 + L) // period) + 1):
            a, b = max(s0, n * period), min(s0 + L, n * period + width)
            if b - a < .02:
                continue
            l, t, e, bt = X.uv(kind, pick(n))
            x = [l + (e - l) * (p - n * period) / width for p in (a, b)]
            P = [w.p(a - s0, v0, off), w.p(b - s0, v0, off), w.p(b - s0, v1, off), w.p(a - s0, v1, off)]
            m.quads("jp_sign", np.array(P)[None], uv=np.array([[[x[0], bt], [x[1], bt], [x[1], t], [x[0], t]]]), c0=(.5, gain, 0, 0))
    hs = z[2] - z[1]
    strip(hs * 1.5 + 1.6, hs * 1.5, z[1] + hs * .1, z[2] - hs * .1, .52, "screen", lambda n: n * 3 + 1, 3.2)
    hb = z[3] - z[2]
    strip(hb * 1.7 + 1.2, hb * 1.7, z[2] + hb * .08, z[3] - hb * .08, .62, "board", lambda n: n * 3 + 2, 1.1)
    ht = z[4] - z[3]
    strip(ht * 4 + 5, ht * 3.2, z[3] + ht * .1, z[4] - ht * .1, .72, "fascia", lambda n: 3 + 4 * (n % 3), 1.6)


def h_line(x):
    """North of Yasukuni-dori lies Kabukicho."""
    return 40 - .22 * x if x > -750 else 1e9


def stack(m, h, w, up, lod, r, top):
    """Sign tower at one edge of the front: a box per floor, or one tall blade, or both."""
    L, n = w.L, len(up)
    side = int(r.random() < .5)
    u = .32 if side else L - .32
    W = float(r.choice([.62, .8, 1.0, 1.25, 1.6, 1.95], p=[.14, .2, .24, .2, .14, .08]) * r.uniform(.92, 1.08))      # every house orders its own frame
    blank = r.random() * .35                                               # empty floors: no tenant, white or bare frame
    k = r.random()
    lo = max(h.gh + .15, 3.3)
    hi = top - .5
    if k < .62 or n < 3:                                                   # directory of floors
        g = r.uniform(.9, 1.0)
        first = int(r.integers(64))
        for j, q in enumerate(up[:12]):
            v0 = max(q[7] + .08, lo)
            v1 = min(q[7] + q[8] * g, hi)
            if v1 - v0 < .8 or r.random() < .1:
                continue
            if r.random() < blank:
                g = r.uniform(.55, .8) if r.random() < .6 else .1
                w.box(m, "trim", u - .11, u + .11, v0, v1, .14, .14 + W, np.array([g, g, g * .97, .4]), "flrtbk")
                continue
            blade(m, w, u, v0, min(v1, v0 + W * 1.25) if r.random() < .3 else v1, .14, .14 + W, "floor", first + j * 7, r)
        if lod == 0:
            w.box(m, "trim", u - .05, u + .05, lo, hi, .02, .14, np.array([.3, .3, .3, .5]), "flr")
    if k >= .62 or r.random() < .25:
        u2 = u if k >= .62 else L - u
        hb = min(hi - lo, float(r.uniform(5.0, 13.0)))
        z = lo + (hi - lo - hb) * r.random()
        ww = hb / 5 * float(r.uniform(.85, 1.1))
        blade(m, w, u2, z, z + hb, .14, .14 + min(ww, 2.2), "blade", int(r.integers(32)), r, .3)
    if n >= 4 and L > 7 and r.random() < .5:                               # a second row of flat boards beside the windows
        c = .9 if not side else L - .9
        for q in up[: int(r.integers(2, 7))]:
            board(m, w, c - .75, c + .75, q[7] + .35, q[7] + q[8] - .45, .14, "floor", int(r.integers(64)), r)


def films(m, h, w, up, r):
    """Coloured sheets with large characters behind some windows, and boards between floors."""
    for q in up:
        f, a, b, n, cw, hw, kind, v0, fh = q
        if r.random() < .35 and w.L > 5 and h.style != "glass":
            x = min(w.L - 1.6, fh * 4 * .22)
            z = v0 - .02
            if fh - (b - a) > .8:
                board(m, w, w.L / 2 - x, w.L / 2 + x, z - .42 + .1, z + .42 + .1, .12, "fascia", int(r.integers(32)), r)
        for i in range(n):
            if r.random() < .16:
                c = w.off + cw * (i + .5)
                y = min(b - a, hw)
                quad(m, [w.p(c - hw + .07, a + .06, -.02), w.p(c + hw - .07, a + .06, -.02), w.p(c + hw - .07, a + .06 + y, -.02), w.p(c - hw + .07, a + .06 + y, -.02)], "film", int(r.integers(32)), r.random(), .5)


def ground(m, h, w, row, lod, r, busy):
    """Shop fascia over the whole front, blinds, lanterns, posters, menu boards."""
    f, a, b, n, cw, hw, kind, v0, fh = row
    L = w.L
    if fh - b > .45 and busy:
        z0, z1 = b + .06, fh - .08
        z1 = min(z1, z0 + 1.1)
        sw = (z1 - z0) * 4
        k = max(1, int(L // max(sw, 4.5)))
        e = np.linspace(.1, L - .1, k + 1)
        for x0, x1 in zip(e[:-1], e[1:]):
            c = np.array([*X_colour(r), .4])
            w.box(m, "trim", x0 + .02, x1 - .02, z0, z1, 0, .2, c, "flrtb")
            x = min(sw, x1 - x0 - .1)
            q = (x0 + x1) / 2
            zc, hh = (z0 + z1) / 2, x / 8
            quad(m, [w.p(q - x / 2, zc - hh, .206), w.p(q + x / 2, zc - hh, .206), w.p(q + x / 2, zc + hh, .206), w.p(q - x / 2, zc + hh, .206)], "fascia", int(r.integers(32)), r.random(), 1.15)
    if lod == 0:
        for i in range(n):
            c = w.off + cw * (i + .5)
            if r.random() < .5:                                            # posters on the piers and glass
                s = .3 if r.random() < .6 else .42
                x = c - hw + .1 + s
                quad(m, [w.p(x - s, .75, -.03), w.p(x + s, .75, -.03), w.p(x + s, .75 + 3 * s, -.03), w.p(x - s, .75 + 3 * s, -.03)], "poster", int(r.integers(16)), r.random(), .35)
            if r.random() < .28:                                           # row of paper lanterns
                for x in np.arange(c - hw + .25, c + hw, .52):
                    w.box(m, "jp_lantern", x - .13, x + .13, b - .52, b - .12, .1, .36, np.array([.75, .06, .04, 1] if i % 2 else [.85, .78, .62, 1]), "flrtb")
        if r.random() < .55 and L > 3:                                     # standing sign on the pavement
            u = float(r.uniform(.6, L - .6))
            blade(m, w, u, .1, 1.35, .35, .95, "poster", int(r.integers(16)), r, .22, .8)


def X_colour(r):
    c = [(.75, .74, .70), (.55, .03, .03), (.05, .05, .06), (.62, .42, .03), (.03, .10, .28), (.03, .20, .11), (.30, .16, .08), (.75, .74, .70)]
    return np.array(c[int(r.integers(len(c)))]) * r.uniform(.6, 1)


def roof_sign(m, h, w, r, top, lod):
    """Advertising board on a steel frame at the roof edge."""
    x = min(w.L * .94, float(r.uniform(6, 13)))
    y = x / 2
    if y > h.H * .32:
        y = h.H * .32
        x = y * 2
    c = w.L / 2
    z = top + .7
    board(m, w, c - x / 2, c + x / 2, z, z + y, .05, "board", int(r.integers(8)), r, gain=.9)
    s = np.array([.35, .36, .37, .6])
    w.box(m, "trim", c - x / 2, c + x / 2, z, z + y, -.12, 0, s, "k")
    if lod == 0:
        for u in np.linspace(c - x / 2 + .3, c + x / 2 - .3, max(2, int(x / 2.2))):
            w.box(m, "trim", u - .06, u + .06, top - .6, z + y, -.35, -.2, s, "flrk")
            w.box(m, "trim", u - .05, u + .05, top - .6, top + y * .6, -1.7, -1.6, s, "flrk")


def services(m, h, w, rows, lod, r, top):
    """Side and rear walls: air conditioners on brackets, drain pipes, ducts, outside stairs."""
    if lod > 1 or w.L < 2.5:
        return
    c = np.array([.66, .66, .63, .5])
    for f, a, b, n, cw, hw, kind, v0, fh in rows:
        if v0 < w.hide:
            continue
        for i in range(n):
            if r.random() < .38:
                x = w.off + cw * (i + .5) + r.uniform(-.2, .2)
                w.box(m, "roof_unit", x - .4, x + .4, a - .85, a - .27, .08, .4, c * [*[r.uniform(.8, 1.05)] * 3, 1], "flrtb")
    lo = max(w.hide, .3) if w.hide else .3
    for _ in range(int(r.integers(1, 4))):
        u = float(r.uniform(.2, w.L - .2))
        w.box(m, "trim", u - .055, u + .055, lo, top - .4, .03, .14, np.array([*[r.uniform(.25, .6)] * 3, .5]), "flr")
    if h.H > 12 and r.random() < .3 and w.L > 3 and lo + 5 < top:            # kitchen duct
        u = float(r.uniform(.6, w.L - .6))
        w.box(m, "roof_unit", u - .28, u + .28, lo + 2, top + 1.2, .06, .55, np.array([.55, .56, .56, .6]), "flrt")
    if h.H > 9 and r.random() < .3 and w.L > 6.5 and not w.hide and lod == 0:
        stairs(m, h, w, r, top)


def stairs(m, h, w, r, top):
    """Steel escape stair: landings and flights that turn at every floor."""
    u0 = float(r.uniform(.3, w.L - 5.6))
    s = np.array([*[(.45, .46, .45), (.30, .33, .30), (.42, .26, .18)][int(r.integers(3))], .7])
    D = 1.2
    z = 0.0
    for i in range(h.n + 1):
        fh = h.gh if i == 0 else h.fh
        x0, x1 = u0 + 1.1, u0 + 4.2
        k = max(6, int(fh / .22))
        t = np.arange(k) / k
        a = x0 + (x1 - x0) * t if i % 2 == 0 else x1 - (x1 - x0) * t
        d = (x1 - x0) / k * (1 if i % 2 == 0 else -1)
        w.box(m, "trim", np.minimum(a, a + d), np.maximum(a, a + d), z + fh * (t + 1 / k) - .04, z + fh * (t + 1 / k), .12, D, s, "fb" + "t")
        z += fh
        l = (x1, x1 + 1.1) if i % 2 == 0 else (x0 - 1.1, x0)
        w.box(m, "trim", l[0], l[1], z - .06, z, .05, D, s, "flrtb")
        w.box(m, "trim", x0 - 1.1, x1 + 1.1, z + .95, z + 1.0, D - .04, D, s, "ftb")
        for x in np.arange(x0 - 1.1, x1 + 1.11, .53):
            w.box(m, "trim", x - .012, x + .012, z, z + .95, D - .03, D - .01, s, "flr")
    for x in (u0, u0 + 5.3):
        w.box(m, "trim", x - .06, x + .06, 0, z + 1, D - .12, D, s, "flrk")


def roof(city, m, h, deck, lod):
    """Red aircraft lamps, water tanks and mast on the roofs."""
    if lod > 1 or h.area < 70 or h.H < 14:
        return
    r = np.random.default_rng(int(h.seed * 1e9) if hasattr(h, "seed") else 1)
    if r.random() < .55:                                                   # water tank on legs
        from wg_buildings import Wall
        c = h.poly.representative_point()
        t = Wall(np.array([c.x - 1.3, c.y]), np.array([c.x + 1.3, c.y]), h.roof_z)
        t.box(m, "trim", 0, 2.6, .9, 2.9, -1.1, 1.1, np.array([.72, .74, .72, .5]), "flrtbk")
        for u in (.1, 2.5):
            for q in (-1.0, 1.0):
                t.box(m, "trim", u - .06, u + .06, 0, .9, q - .06, q + .06, np.array([.35, .35, .35, .6]), "flrk")


def plants(P, props):
    """Trees of the city model at their surveyed places, street trees in the free kerb places, a clipped hedge along the medians."""
    import wg_common as C
    from wg_ground import polys
    from shapely.geometry import LineString
    seed = P.G.seed
    for q in P.G.P.points:
        if q["tags"].get("natural") == "tree":
            r = C.rng(seed, "tree", q["id"])
            P.put(str(r.choice(["zelkova", "ginkgo", "plane"], p=[.5, .4, .1])), q["xy"], r, near=1.6)
    for t in props.trees if props else []:
        r = C.rng(seed, "kerb", round(t[0], 1), round(t[1], 1))
        if r.random() < .8:
            P.put("ginkgo" if np.sin(t[0] / 260) > -.2 else "zelkova", t[:2], r, near=5)
    for g in polys(P.G.median):
        w = 2 * g.area / max(g.length, 1)
        if w < .9:
            continue
        a = np.asarray(g.minimum_rotated_rectangle.exterior.coords)[:3]
        d = a[1] - a[0] if np.hypot(*(a[1] - a[0])) > np.hypot(*(a[2] - a[1])) else a[2] - a[1]
        L, d = np.hypot(*d), d / np.hypot(*d)
        n = np.array([-d[1], d[0]])
        c = np.array(g.centroid.coords[0])
        yaw = math.atan2(d[1], d[0])
        r = C.rng(seed, "median", *np.round(c))
        for s in np.arange(-L / 2, L / 2, .95):
            x = LineString([c + d * s - n * 12, c + d * s + n * 12]).intersection(g)
            if x.is_empty or x.length < .9:
                continue
            p = np.array(x.centroid.coords[0])
            for o in ((0,) if x.length < 2.2 else (-.5, .5)):
                hedge(P, p + n * o, yaw, r)


def hedge(P, p, yaw, r):
    """One metre of clipped hedge in line with the kerb: placed exactly, so it does not go through put()."""
    from shapely.geometry import Point
    if len(P.K.tree.query(Point(p).buffer(.6), predicate="intersects")) or P.hard.distance(Point(p)) < .35:
        return
    z = float(P.G.H(p[None])[0]) + .1
    P.rows.append(("hedge", int(r.integers(4)), float(p[0]), float(p[1]), z, yaw + (np.pi if r.random() < .5 else 0), float(r.uniform(.78, .88)), float(r.uniform(0, 1)), float(r.beta(1.6, 6))))
    P.count["hedge"] = P.count.get("hedge", 0) + 1


def more():
    """extra.py, loaded once: it keeps what it has worked out."""
    import wg_common as C
    global _more
    if _more is None:
        _more = C.place_module("tokyo", "extra")
    return _more


_more = None


def props(G, K, PR):
    more().cables(G, K, PR)


def tile(city, m, i, j, lod):
    from shapely.geometry import box

    more().tile(city.g, city, m, box(i * 256, -(j + 1) * 256, (i + 1) * 256, -j * 256), lod)
