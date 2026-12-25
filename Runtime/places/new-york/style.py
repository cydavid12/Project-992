"""Building rules of Manhattan for the city factory (hooks: see own() in Runtime/worldgen/wg_buildings.py).

The look follows building class (PLUTO), year and height; the 243 houses round Times Square carry the hand-checked look of Runtime/data/new-york/times_square.json.
Heights, years and outlines are city data; which exact brick, cornice or fire escape a house has is our rule, not a survey.
"""
import json
import math
import os
import sys

import numpy as np
import shapely
from shapely.geometry import LineString, Point

import wg_common as C

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.normpath(os.path.join(HERE, "..", "..", "data", "new-york"))
W, B, L_ = "wall", "wall_brick", "wall_stone"
#       family, then the factory's numbers: storey, ground floor, bay, window w and h, sill, parapet; mat near, far = shader wall; tint = linear albedo range
def _s(fam, tint, mat, **k):
    d = dict(fh=3.35, gh=4.4, bay=2.7, w=1.15, h=1.85, sill=.85, par=1.0, frame="hung", shops=True, wall=["ffffff"], fam=fam, tint=tint, mat=mat, far={W: "facade", B: "facade_brick", L_: "facade_stone"}[mat])
    d.update(k)
    return d


STYLES = {
    "brick": _s("masonry", [(.21, .085, .055), (.17, .07, .048), (.25, .115, .075), (.13, .062, .048), (.20, .11, .08)], B, bay=2.2, w=1.2, h=2.0, sill=.75, cornice=1),
    "tenement": _s("masonry", [(.22, .088, .056), (.17, .068, .046), (.30, .20, .13), (.26, .12, .08), (.36, .33, .29), (.12, .055, .044)], B, fh=3.15, gh=3.9, bay=1.75, w=1.0, h=1.85, sill=.7, cornice=1, escape=1),
    "buff": _s("masonry", [(.40, .31, .21), (.44, .37, .27), (.34, .25, .165), (.38, .33, .26)], B, fh=3.5, gh=5.0, bay=2.3, w=1.4, h=2.1, sill=.75, cornice=1),
    "whitebrick": _s("masonry", [(.52, .51, .47), (.46, .44, .39), (.33, .27, .22)], B, fh=2.9, gh=3.8, bay=3.4, w=2.1, h=1.45, sill=.85, frame="slider"),
    "lime": _s("masonry", [(.44, .39, .31), (.40, .36, .30), (.36, .33, .29), (.47, .43, .36)], L_, fh=3.7, gh=5.4, bay=2.4, w=1.5, h=2.3, sill=.75, cornice=1),
    "loft": _s("masonry", [(.36, .33, .28), (.30, .235, .17), (.21, .10, .068), (.42, .39, .34)], L_, fh=4.0, gh=5.0, bay=2.9, w=2.2, h=2.7, sill=.7, cornice=1, escape=.35),
    "iron": _s("masonry", [(.56, .54, .48), (.44, .42, .37), (.62, .60, .55), (.22, .24, .22), (.33, .20, .15), (.38, .40, .40)], W, fh=4.1, gh=5.0, bay=2.0, w=1.45, h=2.75, sill=.55, cornice=1, escape=.75, columns=1),
    "brownstone": _s("masonry", [(.17, .105, .075), (.19, .12, .09), (.20, .085, .055), (.30, .22, .16)], W, fh=3.5, gh=3.4, bay=2.1, w=1.05, h=2.1, sill=.7, cornice=1, shops=False),
    "precast": _s("masonry", [(.33, .32, .30), (.38, .36, .32), (.27, .25, .23)], W, fh=3.05, gh=5.0, bay=3.3, w=2.1, h=1.75, sill=.75, frame="slider"),
    "greyhotel": _s("masonry", [(.105, .11, .12), (.14, .14, .145)], W, fh=3.0, gh=6.0, bay=3.6, w=2.7, h=1.95, sill=.6, frame="slider3"),
    "marriott": _s("glass", [(.34, .31, .27)], W, fh=2.9, gh=7.0, bay=3.9, w=3.8, h=1.7, sill=.7, glass=2, frame="fixed"),
    "ribbon": _s("glass", [(.30, .29, .27), (.36, .35, .33), (.24, .23, .22)], W, fh=3.9, gh=6.0, bay=1.5, w=1.4, h=1.95, sill=1.0, glass=2, frame="fixed"),
    "darkribbon": _s("glass", [(.035, .037, .042), (.06, .05, .042)], W, fh=3.9, gh=6.0, bay=1.5, w=1.4, h=2.2, sill=.9, glass=2, frame="fixed"),
    "piers": _s("glass", [(.055, .055, .06), (.30, .29, .27), (.10, .075, .055)], W, fh=3.8, gh=6.5, bay=1.55, w=1.45, h=2.5, sill=.7, glass=2, fins=(.38, .26), frame="fixed"),
    "glass": _s("glass", [(.045, .055, .065), (.09, .10, .11), (.03, .033, .038)], W, fh=4.0, gh=6.5, bay=1.5, w=1.4, h=3.1, sill=.6, glass=2, fins=(.05, .12), frame="fixed"),
    "blueglass": _s("glass", [(.035, .075, .09), (.05, .075, .095)], W, fh=4.0, gh=6.5, bay=1.5, w=1.4, h=3.0, sill=.7, glass=1, fins=(.05, .1), frame="fixed"),
    "greenglass": _s("glass", [(.05, .09, .085)], W, fh=4.0, gh=6.5, bay=1.5, w=1.4, h=3.0, sill=.7, glass=0, frame="fixed"),
    "whiteband": _s("glass", [(.36, .38, .40)], W, fh=4.0, gh=6.5, bay=1.5, w=1.4, h=2.2, sill=1.4, glass=1, fins=(.05, .1), frame="fixed"),
    "condo": _s("glass", [(.10, .10, .11), (.30, .30, .30), (.06, .065, .07)], W, fh=3.05, gh=5.0, bay=1.9, w=1.8, h=2.55, sill=.3, glass=1, frame="fixed"),
    "blank": _s("masonry", [(.06, .062, .068)], W, bay=99., w=.1, h=.3),
    "brickwall": _s("masonry", [(.17, .10, .07)], B, bay=99., w=.1, h=.3),
}
IRON = np.array([.018, .018, .02, .55])
PAINT = [(.16, .15, .13), (.40, .37, .30), (.055, .085, .07), (.10, .05, .035), (.30, .33, .31), (.46, .44, .40)]


def soho(h):
    """Cast-iron district: Houston to Canal, West Broadway to Crosby (metres from Times Square)."""
    return -1700 < h.c[0] < -900 and -4500 < h.c[1] < -3550


def look(city, h):
    d, r = h.data, C.rng(city.D["seed"], h.part_of or h.id, "look")
    k = d.get("look")
    if k in STYLES:
        return k
    c, y, H = (d.get("class") or "  ")[:2].ljust(2), d.get("year") or 1920, h.H
    top = max(H, d.get("top") or 0)
    p = r.random()
    home = c[0] in "ABCDRS"
    if soho(h) and y < 1915 and h.H > 12 and c[0] not in "MW":
        return "iron" if p < .62 else "loft"
    if y >= 1998 and top > 30:
        return ("condo" if p < .6 else "blueglass" if p < .8 else "precast") if home or c[0] == "H" else ("blueglass" if p < .4 else "glass" if p < .8 else "greenglass")
    if y >= 1962 and top > 30:
        return ("whitebrick" if p < .7 else "precast") if home else "precast" if c[0] == "H" else ("glass", "darkribbon", "piers", "ribbon", "whiteband")[min(4, int(p * 5))]
    if y >= 1946 and top > 26:
        return "whitebrick" if home else ("ribbon" if p < .6 else "lime")
    if c[0] in "AB" or c in ("C0", "C3", "C5"):
        return "brownstone" if p < .6 else "brick"
    if c[0] in "CS" and top < 30:
        return "tenement"
    if c[0] in "LEFGK" and y < 1940 and top > 14:
        return "loft" if p < .55 else "buff" if p < .75 else "brick"
    if c[0] in "OHI" and top > 24:
        return "lime" if p < .45 else "buff" if p < .8 else "brick"
    if c[0] == "D" or top > 30:
        return "buff" if p < .42 else "brick" if p < .82 else "lime"
    return "brick" if p < .45 else "tenement" if p < .75 else "buff" if p < .9 else "lime"


def classify(city, h):
    if h.kind in ("roof", "shelter", "carport"):
        return None
    h.look = look(city, h)
    return STYLES[h.look]["fam"], h.look


def finish(city, h):
    r = C.rng(city.D["seed"], h.part_of or h.id, "finish")               # one house, one material on all its steps
    q = h.st
    t = np.array(q["tint"][int(r.integers(len(q["tint"])))])
    h.wall = np.clip(t * r.uniform(.82, 1.2) * r.uniform(.96, 1.04, 3), .01, .7)
    h.trim = np.clip((h.wall * .9 if q["fam"] == "glass" else np.array([.42, .38, .32]) * r.uniform(.7, 1.1) if r.random() < .6 else h.wall * 1.05), .01, .7)
    h.paint = np.array(PAINT[int(r.integers(len(PAINT)))]) * r.uniform(.8, 1.2)
    h.accent = np.array([(.05, .12, .10), (.20, .03, .025), (.03, .05, .12), (.02, .02, .022), (.30, .24, .12), (.32, .31, .28), (.10, .03, .05)][int(r.integers(7))])
    h.frame = np.array([(.02, .02, .022), (.30, .30, .28), (.05, .045, .04), (.10, .11, .11), (.42, .41, .38)][int(r.integers(5))]) if q["fam"] != "glass" else np.array([(.05, .052, .056), (.20, .21, .22), (.025, .026, .028)][int(r.integers(3))])
    old = (h.data.get("year") or 1920) < 1950
    h.age = float(r.uniform(.45, 1.0)) if old else float(r.uniform(.1, .5))
    if "glass" in q:
        h.glass = float(q["glass"])
    h.old = old
    h.seed = float(r.random())
    h.shed = r.random() < .16 and h.near and not h.z_min


def bar(m, w, u0, v0, u1, v1, d0, d1, th, col, mat="trim"):
    """Inclined flat bars in front of a wall (stairs of fire escapes)."""
    P = w.p
    t = np.stack([P(u0, v0, d1), P(u1, v1, d1), P(u1, v1 + th, d1), P(u0, v0 + th, d1)], -2)
    m.quads(mat, t, col=col)
    t = np.stack([P(u0, v0 + th, d1), P(u1, v1 + th, d1), P(u1, v1 + th, d0), P(u0, v0 + th, d0)], -2)
    m.quads(mat, t, col=col)
    m.quads(mat, t[..., ::-1, :], col=col)


def escape(m, h, w, up, lod, r):
    """Iron fire escape: a gallery per floor, stairs between them, drop ladder over the pavement."""
    n, cw = up[0][3], up[0][4]
    k = max(1, int(round(n / 5)))
    v = np.array([q[1] - .12 for q in up])                               # gallery just below the sill
    D = 1.05
    for i in range(k):
        c = w.off + cw * (n * (i + .5) / k)
        hw = min(cw * 1.0, 1.9) + .15
        u0, u1 = max(.1, c - hw), min(w.L - .1, c + hw)
        w.box(m, "trim", u0, u1, v - .05, v, .02, D, IRON, "flrtb")
        w.box(m, "trim", u0, u1, v + .86, v + .92, D - .04, D, IRON, "ftbk")
        w.box(m, "trim", u0, u1, v + .42, v + .45, D - .03, D, IRON, "ftk")
        for u in (u0, u1 - .04):
            w.box(m, "trim", u, u + .04, v + .86, v + .92, .02, D, IRON, "lrt")
        if lod == 0:
            x = np.arange(u0, u1, .42 if h.H < 40 else .8)
            X, V = np.meshgrid(x, v)
            w.box(m, "trim", X.ravel(), X.ravel() + .025, V.ravel(), V.ravel() + .88, D - .03, D - .005, IRON, "flr")
        if len(v) > 1:
            s = np.where(np.arange(len(v) - 1) % 2 == 0, 1, -1)
            a, b = np.where(s > 0, u0 + .3, u1 - .3), np.where(s > 0, u1 - .5, u0 + .5)
            for d0, d1 in ((.35, .40), (.80, .85)):
                bar(m, w, a, v[:-1] + .02, b, v[1:], d0, d1, .16, IRON)
            bar(m, w, a, v[:-1] + .02, b, v[1:], .4, .8, .03, IRON)
            bar(m, w, a, v[:-1] + .85, b, v[1:] + .85, .82, .85, .05, IRON)
        w.box(m, "trim", u1 - .75, u1 - .70, v[0] - 2.2, v[0], D - .1, D - .05, IRON, "flr")
        w.box(m, "trim", u1 - .35, u1 - .30, v[0] - 2.2, v[0], D - .1, D - .05, IRON, "flr")


def cornice(m, h, w, top, lod, col):
    s = min(1.0, .45 + h.H / 60)
    for z0, z1, d in ((-1.05, -.8, .1), (-.55, -.3, .38), (-.3, -.1, .62), (-.1, .02, .74)):
        w.box(m, "wall", 0, w.L, top + z0 * s, top + z1 * s, 0, d * s, col, "flrtb")
    if lod == 0 and w.L > 2:
        x = np.arange(.3, w.L - .2, .85)
        w.box(m, "wall", x, x + .16, top - .8 * s, top - .3 * s, 0, .4 * s, col, "flrb")


def shed(city, m, w, lod, r):
    """Pavement shed of a building under repair: steel posts, timber deck, painted boards."""
    q = shapely.points(np.array([w.a + w.t * w.L * f for f in (.1, .5, .9)]))
    D = min(3.4, float(shapely.distance(q, city.g.car).min()) - .55)
    if D < 1.8:
        return
    g = np.array([(.02, .075, .045, .7), (.02, .05, .11, .7), (.33, .33, .31, .7)][int(r.integers(3))])
    steel = np.array([.22, .22, .22, .5])
    w.box(m, "trim", 0, w.L, 3.0, 3.12, .05, D, np.array([.17, .125, .08, .9]), "flrtb")
    w.box(m, "trim", 0, w.L, 3.0, 4.15, D - .03, D, g, "flrtk")
    x = np.linspace(.15, w.L - .25, max(2, int(w.L / 2.4)))
    for d in (.35, D - .15):
        w.box(m, "trim", x, x + .09, 0, 3.0, d, d + .09, steel, "flrk" if lod == 0 else "flr")
        w.box(m, "trim", 0, w.L, 2.78, 3.0, d, d + .1, steel, "fbk")
    if lod == 0:
        posters(m, w, np.arange(.4, w.L - 1, 2.6), 3.13, D + .002, r, .35)
        for d in (.35, D - .15):
            bar(m, w, x[:-1], .5, x[1:], 2.4, d, d + .05, .05, steel)


def storefront(m, h, w, row, lod, r):
    """Street level: piers between the bays, a plinth, a sign band and a small cornice, in another material than the house above."""
    f, a, b, n, cw, hw, kind, v0, fh = row
    L = w.L
    k = int(C.rng("base", h.part_of or h.id).integers(5))
    col = np.array([(.035, .035, .038, .25), (.30, .27, .22, .6), (.10, .035, .025, .4), (.16, .16, .165, .35), (.045, .06, .055, .45)][k])
    col[3] = .55 + .45 * h.age                                   # here alpha is age: rain streaks, soot, splash from the pavement
    dirt = (h.seed * 97, h.base, 0, 0)
    x = np.clip(w.off + cw * np.arange(n + 1), .24, L - .24)
    hb = min(b + .02, fh - .5)
    w.box(m, "wall", x - .22, x + .22, 0, hb, 0, .13, col, "flr", c0=dirt)
    if lod == 0:
        w.box(m, "wall", x - .27, x + .27, 0, .34, 0, .18, col * [.8, .8, .8, 1], "flrt", c0=dirt)
        w.box(m, "wall", x - .27, x + .27, hb - .22, hb, 0, .18, col, "flrtb", c0=dirt)
    w.box(m, "wall", 0, L, hb, fh - .22, 0, .08, col * [.9, .9, .9, 1], "ftblr", c0=dirt)
    w.box(m, "wall", 0, L, fh - .22, fh - .06, 0, .26, col, "ftblr", c0=dirt)
    w.box(m, "wall", 0, L, fh - .06, fh + .02, 0, .36, col * [1.1, 1.1, 1.1, 1], "ftblr", c0=dirt)


def posters(m, w, us, z, d, r, p=.5):
    """Bills pasted side by side on boards and shutters: our own adverts, torn and faded by the shader."""
    for u in us:
        if r.random() > p:
            continue
        ww, hh = (.61, .91) if r.random() < .7 else (.92, 1.22)
        for k in range(int(r.integers(1, 4))):
            a, b = u + k * (ww + .02), z + r.uniform(-.04, .06)
            if a + ww > w.L - .1:
                break
            cell = int(r.integers(len(ADS)))
            m.quads("poster", w.rect(a, a + ww, b, b + hh, d + .004 * (k + 1)), uv=np.array([[[0, 1], [1, 1], [1, 0], [0, 0]]], float), uv2=(ww, hh), c0=(cell, r.random() * 50, r.random(), 0))


CLOTH = [(.02, .10, .06), (.30, .03, .025), (.025, .045, .16), (.02, .02, .022), (.42, .39, .32), (.40, .22, .03), (.16, .02, .05), (.10, .16, .17)]


def board(city, m, w, u0, u1, z0, z1, d, name, back):
    """Sign board: the atlas names are 6 to 1, the rest of the board is plain."""
    w.box(m, "trim", u0, u1, z0, z1, 0, d, back, "flrtb")
    sh = min(z1 - z0 - .06, (u1 - u0 - .1) / 6)
    c, z = (u0 + u1) / 2, (z0 + z1) / 2
    city.sign(m, w, c - sh * 3, c + sh * 3, z - sh / 2, z + sh / 2, d + .012, name)


def shop_dress(city, m, h, w, row, lod, rk):
    """No two shops alike: awning, wide fascia, small board, sign across the pavement, closed shutter or nothing at all."""
    from wg_buildings import Wall
    f, a, b, n, cw, hw, kind, v0, fh = row
    c = w.off + cw * (np.arange(n) + .5)
    P = w.p
    up = v0 + fh - b
    r = C.rng(city.D["seed"], h.id, "shops", round(float(w.a[0]), 1), round(float(w.a[1]), 1))
    for i, k, room, _, _, _, name, D, stripe in city.tenants(h, w, n):
        u0, u1 = c[i] - hw, c[i + k - 1] + hw
        t, L = r.random(), u1 - u0
        col = np.array(CLOTH[int(r.integers(len(CLOTH)))]) * r.uniform(.6, 1.25)
        dark = np.array([*np.clip(col * .55, .008, 1), .45])
        if r.random() < .13:                                      # shut: roller grille down, sometimes half way
            z0 = b * (.45 if r.random() < .25 else 0) + .02
            for x in c[i:i + k]:
                w.box(m, "roller", x - hw, x + hw, z0, b, 0, .045, np.array([*np.array([.30, .31, .31]) * r.uniform(.5, 1.1), .6]), "ftb")
            if lod == 0 and z0 < 1:
                posters(m, w, [u0 + .2 + 2.1 * q for q in range(int(L / 2.1))], .75, .05, r, .45)
            if r.random() < .6 and up > .45:
                board(city, m, w, u0, u1, b + .06, min(b + .62, v0 + fh - .05), .08, name, dark)
            continue
        if t < .36:                                               # awning, never quite as wide as the shop
            x0, x1 = u0 + r.uniform(-.1, .12) * L, u1 - r.uniform(-.05, .3) * L
            D, H1 = r.uniform(.7, 1.7), b + r.uniform(.05, min(.55, up - .05) if up > .15 else .06)
            H0, val = H1 - r.uniform(.45, .95), r.uniform(.14, .32)
            sc = np.array([*col, float(r.random() < .22)])
            sag = -.05 * r.random()
            xs = np.linspace(x0, x1, 4)
            for e0, e1, s0, s1 in zip(xs[:-1], xs[1:], (0, sag, sag), (sag, sag, 0)):
                uv = np.array([[e0 - x0, 0], [e1 - x0, 0], [e1 - x0, 1], [e0 - x0, 1]])
                m.quads("awning", np.stack([P(e0, H0 + s0, D), P(e1, H0 + s1, D), P(e1, H1, .02), P(e0, H1, .02)])[None], uv=uv, col=sc)
                m.quads("awning", np.stack([P(e0, H0 - val + s0, D), P(e1, H0 - val + s1, D), P(e1, H0 + s1, D), P(e0, H0 + s0, D)])[None], uv=uv * [1, .24], col=sc)
            for u, sg in ((x0, 1), (x1, -1)):
                m.add("awning", np.stack([P(u, H0, D), P(u, H1, .02), P(u, H0, .02)]), [[0, 1, 2]] if sg < 0 else [[0, 2, 1]], uv=[[0, 0], [1, 1], [1, 0]], col=sc)
        elif t < .66 and up > .4:                                 # fascia over the whole shop
            z = b + r.uniform(.0, .12)
            board(city, m, w, u0 - .1, u1 + .1, z, min(z + r.uniform(.45, 1.0), v0 + fh - .04), r.uniform(.06, .22), name, dark)
        elif t < .84 and up > .4:                                 # small board, off centre
            q = min(L * r.uniform(.45, .7), 2.6)
            x = r.uniform(u0, u1 - q)
            board(city, m, w, x, x + q, b + .1, b + .1 + min(q / 5.2, up - .15), .07, name, dark)
        if r.random() < .3:                                       # sign that stands out over the pavement
            x, z, sh = r.uniform(u0 + .3, u1 - .3), v0 + fh + r.uniform(-.35, .5), r.uniform(.42, .8)
            w.box(m, "trim", x - .06, x + .06, z, z + sh, .25, .25 + sh * 2.4, dark, "flrtbk")
            for sg in (-1, 1):
                A, E = w.p(x + sg * .062, 0, .25)[:2], w.p(x + sg * .062, 0, .25 + sh * 2.4)[:2]
                q = Wall(*((A, E) if sg < 0 else (E, A)), w.z0)
                if q.n @ (w.t * sg) < 0:
                    q = Wall(q.b, q.a, w.z0)
                e = sh * .39
                city.sign(m, q, q.L / 2 - e * 3 * .98, q.L / 2 + e * 3 * .98, z + sh / 2 - e / 2, z + sh / 2 + e / 2, .004, (name + 7) % 32)


def piers(m, h, w, up, top, lod):
    """Upright strips of the wall between groups of windows: they give tall masonry its long shadows."""
    f, a, b, n, cw, hw, kind, v0, fh = up[0]
    if n < 4:
        return
    g = 2 if h.look in ("lime", "loft") else 3
    x = w.off + cw * np.arange(0, n + 1, g)
    x = np.unique(np.clip(np.r_[x, w.off + cw * n], .3, w.L - .3))
    pw = max(.3, min(.62, cw - 2 * hw - .08)) / 2
    z1 = top - (1.1 if h.st.get("cornice") else .3)
    w.box(m, h.st["mat"], x - pw, x + pw, v0, z1, 0, .16, np.array([*h.wall, .3 + .4 * h.age]), "flrt", c0=(h.seed * 97, h.base, 0, 0))


def dress(city, m, h, w, rows, lod, rk, wc, top):
    if lod > 1:
        if w.front and h.st.get("cornice") and h.old and lod == 2 and w.hide <= 0:
            w.box(m, "wall", 0, w.L, top - .5, top, 0, .6, np.array([*h.trim, .6]), "fb")
        return
    q, L = h.st, w.L
    up = [r for r in rows if r[0] > 0]
    r = C.rng(city.D["seed"], h.id, "dress", round(float(w.a[0]), 1))
    tc = np.array([*h.trim, .5])
    vis = w.hide <= 0
    if q["fam"] == "masonry" and h.old and vis and q.get("cornice"):
        base = (h.data.get("year") or 1920) < 1931
        if w.front and L > 3:
            if base and not h.z_min or h.part_of and base:
                cornice(m, h, w, top, lod, np.array([*(h.paint if h.look in ("tenement", "iron", "loft", "brownstone") else h.trim), .55]))
            if h.gh:
                w.box(m, "wall", 0, L, h.gh - .3, h.gh, 0, .2, tc, "ftb")
            if h.n > 6 and up:                                            # belts above the base and below the top floors
                for f in (3, h.n - 2):
                    z = h.gh + (f - 1) * h.fh
                    w.box(m, "wall", 0, L, z - .14, z + .1, 0, .16, tc, "ftb")
        elif not w.front:
            w.box(m, "wall", 0, L, top - .12, top, 0, .06, tc, "ftb")
    if w.front and vis and L > 4 and rows and rows[0][0] == 0 and rows[0][6] in ("shopfront", "lobby") and h.gh > 3.2:
        storefront(m, h, w, rows[0], lod, r)
    if not up:
        return
    if q["fam"] == "masonry" and h.old and w.front and h.H > 19 and h.look in ("lime", "buff", "brick", "loft"):
        piers(m, h, w, up, top, lod)
    f, a, b, n, cw, hw = up[0][:6]
    if q.get("columns") and w.front:
        x = w.off + cw * np.arange(n + 1)
        x = np.clip(x, .12, L - .12)
        for f, a, b, n, cw, hw, kind, v0, fh in up:
            w.box(m, "wall", x - .13, x + .13, v0 + .25, v0 + fh - .3, 0, .22, np.array([*h.wall, .4]), "flr")
            w.box(m, "wall", x - .19, x + .19, v0 + fh - .45, v0 + fh - .3, 0, .27, np.array([*h.wall, .4]), "flrtb")
            w.box(m, "wall", 0, L, v0 + fh - .3, v0 + fh - .05, 0, .3, np.array([*h.wall, .5]), "ftb")
    if "fins" in q and w.front:
        fw, fd = q["fins"]
        x = w.off + cw * np.arange(n + 1)
        w.box(m, "trim", x - fw / 2, x + fw / 2, up[0][7], up[-1][7] + up[-1][8], 0, fd, np.array([*np.clip(h.wall * 1.4, 0, .6), .35]), "flr" if lod == 0 else "f")
    if lod == 0 and q["fam"] == "masonry" and w.front and h.old:
        for f, a, b, n, cw, hw, kind, v0, fh in up:
            if v0 + h.z_min > city.D.get("real_openings_to", 1e9):
                break
            c = w.off + cw * (np.arange(n) + .5)
            w.box(m, "wall", c - hw - .14, c + hw + .14, b, b + .24, 0, .05, tc, "flrtb")
    if q["fam"] == "masonry" and (h.data.get("class") or " ")[0] in "CDSR" and h.old and lod == 0:      # window air conditioners
        for f, a, b, n, cw, hw, kind, v0, fh in up[:9]:
            c = (w.off + cw * (np.arange(n) + .5))[r.random(n) < .24]
            if len(c):
                w.box(m, "trim", c - .3, c + .3, a + .04, a + .44, -.1, .3, np.array([.42, .42, .39, .5]), "flrtb")
    e = q.get("escape", 0)
    if e and w.front and vis and h.H < 42 and L > 4 and C.rng(city.D["seed"], h.part_of or h.id, "escape").random() < e and h.old:
        escape(m, h, w, up, lod, r)
    if h.shed and w.front and L > 6:
        shed(city, m, w, lod, r)


def drum(m, mat, c, z0, z1, r0, r1, col, n=14):
    a = np.linspace(0, 2 * math.pi, n + 1)
    p = np.stack([np.cos(a), np.sin(a)], 1)
    q = lambda r, z: np.c_[c + p * r, np.full(n + 1, z)]
    lo, hi = q(r0, z0), q(r1, z1)
    m.quads(mat, np.stack([lo[:-1], lo[1:], hi[1:], hi[:-1]], 1), col=col, uv=np.stack([np.c_[a[:-1] * r0, 0 * a[1:]], np.c_[a[1:] * r0, 0 * a[1:]], np.c_[a[1:] * r0, 0 * a[1:] + z1 - z0], np.c_[a[:-1] * r0, 0 * a[1:] + z1 - z0]], 1))


def roof(city, m, h, deck, lod):
    if lod > 2 or h.area < 90 or h.st["fam"] != "masonry" or not h.old or h.H < 17:
        return
    r = C.rng(city.D["seed"], h.id, "tank")
    if r.random() > (.62 if h.H > 22 else .3):
        return
    q = deck.buffer(-2.6)
    if q.is_empty:
        return
    x0, y0, x1, y1 = q.bounds
    for _ in range(12):
        c = np.array([r.uniform(x0, x1), r.uniform(y0, y1)])
        if q.contains(Point(c)):
            break
    else:
        return
    z, R, H = h.roof_z, r.uniform(1.5, 2.2), r.uniform(3.2, 4.4)
    leg = r.uniform(2.4, 5.5)
    wood = np.array([*np.array([.15, .105, .07]) * r.uniform(.6, 1.5), .85])
    drum(m, "trim", c, z + leg, z + leg + H, R, R * .97, wood)
    drum(m, "trim", c, z + leg + H, z + leg + H + 1.3, R * 1.08, .05, np.array([.09, .08, .07, .8]))
    if lod <= 1:
        for k in range(4):
            drum(m, "trim", c, z + leg + .3 + k * H / 4, z + leg + .36 + k * H / 4, R * 1.015, R * 1.015, IRON)
        for a in np.arange(4) * math.pi / 2 + .4:
            drum(m, "trim", c + R * .8 * np.array([math.cos(a), math.sin(a)]), z, z + leg, .09, .09, IRON, 4)
    drum(m, "trim", c, z + leg - .25, z + leg, R * 1.05, R * 1.05, IRON)


def plants(pl, props):
    """Street trees of the city's tree survey: true position and trunk size, nearest of our four street species."""
    x0, y0, x1, y1 = pl.G.D["detail_box"]
    for t in pl.G.P.extra["trees"]:
        x, y = t["xy"]
        if not (x0 < x < x1 and y0 < y < y1):
            continue
        r = C.rng(pl.G.seed, "tree", x, y)
        g = t["species"]
        sp = "plane" if "Platanus" in g else "locust" if "Gleditsia" in g or "Styphnolobium" in g else "ginkgo" if "Ginkgo" in g else "zelkova" if "Zelkova" in g or "Ulmus" in g else str(r.choice(["locust", "zelkova", "plane"]))
        pl.put(sp, (x, y), r, near=1.5, scale=float(np.clip(.38 + 1.5 * t["dbh"], .4, 1.15)), wall=.5, road=.3)


# ---------------------------------------------------------------- Times Square
ADS = ["sprint", "dozen", "voltaro", "marquis", "nova", "fizzbee", "saltb", "lumow", "orbit", "dozent", "ternt", "okapi", "farther", "hush", "bloom", "aurelique", "harbor", "lumo", "hushred", "rougeline", "kinsley", "meridian", "prism",
       "tern", "tick3", "orbitc", "noirange", "mono", "watchc", "tick2", "lanterns", "tick1"]                                   # order of the cells in screens_a.png (screens.py)
_TS = {}


def layout():
    if not _TS:
        sys.path.insert(0, DATA)
        from place_loader import Street
        s = Street()
        _TS["street"], _TS["L"] = s, s.layout
    return _TS["street"], _TS["L"]


def tile(city, m, i, j, lod):
    """Screens, red steps and the ball of Times Square: positions from times_square.json, pictures and names are our own."""
    from wg_buildings import Wall
    s, L = layout()
    inside = lambda p: i * 256 <= p[0] < (i + 1) * 256 and -(j + 1) * 256 <= p[1] < -j * 256
    H = city.g.H
    for k, q in enumerate(L["screens"]):
        p = s.to_en(np.array(q["path"]))
        c = p.mean(0)
        if not inside(c):
            continue
        z = float(H(c))
        tot = float(np.hypot(*np.diff(p, axis=0).T).sum())
        ad = [ADS.index(x) for x in q["adverts"]][:3]
        ad = (ad * 3)[:3]
        u = 0.0
        for a, b in zip(p[:-1], p[1:]):
            w = Wall(a, b, z)
            if w.L < .05:
                continue
            z0, z1 = q["z"]
            if lod < 3:
                w.box(m, "trim", 0, w.L, z0 - .18, z1 + .18, 0, .34, np.array([.02, .021, .024, .5]), "flrtb")
            e0, e1 = u / tot, (u + w.L) / tot
            m.quads("screen", w.rect(0, w.L, z0, z1, .36), uv=np.array([[[e0, 1], [e1, 1], [e1, 0], [e0, 0]]]), uv2=(tot, z1 - z0),
                    c0=(ad[0] + 32 * ad[1] + 1024 * ad[2], q["phase"], q["changes_per_minute"], k))
            u += w.L
    if lod > 2:
        return
    if lod < 2:
        vents(city, m, i, j, s, L)
    r = L.get("red_steps", {})
    if r.get("outline") and inside(s.to_en(np.array([r["outline"][0]]))[0]):
        steps(city, m, s, np.array(r["outline"]))
    b = L.get("landmark_solids", {}).get("time_ball")
    if b:
        c = s.to_en(np.array(b["at"][:2]))
        if inside(c):
            z = float(H(c)) + b["at"][2]
            R = b["radius"]
            t = np.linspace(-math.pi / 2, math.pi / 2, 9)
            for a, e in zip(t[:-1], t[1:]):
                drum(m, "trim", c, z + R * math.sin(a), z + R * math.sin(e), max(R * math.cos(a), .02), max(R * math.cos(e), .02), np.array([.5, .52, .55, .15]), 18)
            drum(m, "trim", c, z - 14, z + 24, .28, .12, np.array([.3, .3, .32, .4]), 8)


def vents(city, m, i, j, s, L):
    """Steam: the striped stacks of the street works at their mapped places, and thin plumes over some manholes of our choice."""
    G = city.g
    at = [(s.to_en(np.array([o["at"][:2]]))[0], True) for o in L["objects"] if o["kind"] == "steam_stack"]
    for l in G.links:
        if l.kind == "service" or l.bridge or not l.urban or l.length < 40:
            continue
        r = C.rng(G.seed, l.id, "steam")
        for _ in range(r.poisson(l.length / 210)):
            q = r.uniform(8, l.length - 8)
            at.append((l.at(q, r.uniform(*sorted((float(np.interp(q, l.s, l.ul)) * .6, float(np.interp(q, l.s, l.ur)) * .6)))), False))
    for p, stack in at:
        if not (i * 256 <= p[0] < (i + 1) * 256 and -(j + 1) * 256 <= p[1] < -j * 256):
            continue
        z, r = float(G.H(p)), C.rng(G.seed, "plume", round(float(p[0]), 1))
        z1 = z
        if stack:
            for k in range(6):
                drum(m, "trim", p, z + k * .42, z + (k + 1) * .42, .24, .24, np.array([.50, .10, .012, .5]) if k % 2 == 0 else np.array([.55, .54, .50, .5]), 14)
            z1 = z + 2.4
        wd, hh = (2.6, 6.5) if stack else (float(r.uniform(1.6, 3.0)), float(r.uniform(2.0, 4.2)))
        q = np.array([[-1, 0], [1, 0], [1, 1], [-1, 1]], float)
        m.quads("steam", np.array([[[p[0], p[1], z1 + .03 + hh * y] for x, y in q]]), n=np.array([[0, 0, 1.]]), uv=np.array([[(x * .5 + .5, y) for x, y in q]]), uv2=(wd, hh), c0=(r.random() * 50, .5 if stack else .28, 0, 0))


def steps(city, m, s, q):
    """The red glass steps: 27 rows rising northwards from the plaza."""
    from wg_buildings import Wall
    x0, x1, y0, y1 = q[:, 0].min(), q[:, 0].max(), q[:, 1].min(), q[:, 1].max()
    n, H = 27, 4.9
    red = np.array([.34, .012, .016, .18])
    z = float(city.g.H(s.to_en(np.array([(x0 + x1) / 2, y1]))))
    k = (y1 - y0) * .82 / n
    for i in range(n):
        f = i / n
        a, b = np.array([x0 + 1.2 * (1 - f) * 0, y1 - i * k]), np.array([x1, y1 - i * k])
        A, B_ = s.to_en(np.array([a, b]))
        w = Wall(A, B_, z)
        if w.n @ (s.to_en(np.array([[x0, y1 + 1]]))[0] - A) < 0:
            w = Wall(B_, A, z)
        w.box(m, "trim", 0, w.L, 0 if i == 0 else H * i / n - .02, H * (i + 1) / n, -k if i < n - 1 else -(y1 - y0 - n * k + k), 0, red, "ftlr")
    w = Wall(*s.to_en(np.array([[x0, y0], [x1, y0]])), z)
    if w.n @ (s.to_en(np.array([[x0, y0 - 1]]))[0] - w.a) < 0:
        w = Wall(w.b, w.a, z)
    w.box(m, "trim", 0, w.L, 0, H, -.05, 0, np.array([.08, .09, .10, .2]), "f")
