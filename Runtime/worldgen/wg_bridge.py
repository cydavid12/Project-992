"""What makes a deck of wg_decks.py a bridge: slab on girders, piers, bearings, expansion joints, drains, lamps, and the bascule bridges with their leaves, towers and walkways. Only shapes: every height comes from the deck.

    python3 Runtime/worldgen/wg_bridge.py miami        writes Runtime/app/director/bascule.json (where the leaves turn), from the measured decks
"""
import json
import math
import os
import sys

import numpy as np
import shapely
from shapely.geometry import LineString, Point, Polygon

import wg_common as C

SLAB = .28                                 # slab at its edge; below it the girders stand back
BACK = 1.05                                # how far the outer girder stands back from the outside of the parapet
PALE = (.60, .58, .53, .75)                # concrete, last number age
STEEL, DARK = (.10, .13, .15), (.008, .010, .013)      # paint shader: a grey or a warm dark would be read as road paint
# half width of a girder's lower part by height above its underside (AASHTO shape): bulb, web, up to the slab
BULB = ((.33, .0), (.33, .16), (.10, .34), (.10, None))


# ---------------------------------------------------------------- small solids
def prism(m, mat, xy, z0, z1, r0, r1=None, n=12, turn=0.0, cap=True, col=PALE, top=None, base=None):
    """Upright column with n sides; r0 below, r1 above. Round ones (n > 8) are shaded smooth."""
    r1 = r0 if r1 is None else r1
    a = np.linspace(0, 2 * math.pi, n + 1) + turn
    d = np.stack([np.cos(a), np.sin(a)], 1)
    lo, hi = np.c_[xy + d * r0, np.full(n + 1, z0)], np.c_[xy + d * r1, np.full(n + 1, z1)]
    q = np.stack([lo[:-1], lo[1:], hi[1:], hi[:-1]], 1)
    s = a * r0
    uv = np.stack([np.c_[s[:-1], 0 * s[1:]], np.c_[s[1:], 0 * s[1:]], np.c_[s[1:], 0 * s[1:] + z1 - z0], np.c_[s[:-1], 0 * s[1:] + z1 - z0]], 1)
    kw = look(mat, col, z1 if top is None else top, z0 if base is None else base, z0)
    if n > 8:
        k = np.c_[d, np.zeros(n + 1)]
        nn = np.stack([k[:-1], k[1:], k[1:], k[:-1]], 1)
        m.add(mat, q.reshape(-1, 3), (np.arange(n)[:, None] * 4 + [[0, 1, 2, 0, 2, 3]]).reshape(-1, 3), n=nn.reshape(-1, 3), uv=uv.reshape(-1, 2), **kw)
    else:
        m.quads(mat, q, uv=uv, **kw)
    if cap:
        f = np.array([[0, k, k + 1] for k in range(1, n - 1)])
        m.add(mat, hi[:-1], f, uv=d[:-1] * r1, **kw)


def look(mat, col, top, base, z0):
    """Vertex data of the wall shader: how far below the top (stains run down), and the height of the foot (splash and algae)."""
    if mat == "barrier":
        return {"col": col, "uv2": (max(top - z0, .02), 0), "c0": (0, base if abs(base) > .01 else .011, 0, 0)}
    return {"col": col} if mat in ("trim", "steel", "grating") else {}


class Frame:
    """Boxes along a bridge: s along its axis, u to the right, z up."""

    def __init__(self, o, t):
        self.o, self.t = np.asarray(o, float), np.asarray(t, float) / np.hypot(*t)
        self.r = np.array([self.t[1], -self.t[0]])

    def at(self, s, u):
        return self.o + self.t * np.asarray(s, float)[..., None] + self.r * np.asarray(u, float)[..., None]

    def sz(self, xy):
        d = np.asarray(xy, float) - self.o
        return d @ self.t, d @ self.r

    def box(self, m, mat, s0, s1, u0, u1, z0, z1, col=PALE, under=False, top=None, base=None, lean=0.0):
        """s0 < s1, u0 < u1. lean: metres by which the head is smaller on every side."""
        lo = self.at(np.array([s0, s0, s1, s1]), np.array([u0, u1, u1, u0]))
        k = lean
        hi = self.at(np.array([s0 + k, s0 + k, s1 - k, s1 - k]), np.array([u0 + k, u1 - k, u1 - k, u0 + k]))
        q = [[[*lo[b], z0], [*lo[a], z0], [*hi[a], z1], [*hi[b], z1]] for a, b in ((1, 0), (2, 1), (3, 2), (0, 3))]
        w = [abs(u1 - u0), abs(s1 - s0)] * 2
        uv = [np.array([[0, 0], [w[k], 0], [w[k], z1 - z0], [0, z1 - z0]]) for k in range(4)]
        q.append([[*x, z1] for x in hi])
        uv.append(np.array([[0, 0], [0, w[0]], [w[1], w[0]], [w[1], 0]], float))
        if under:
            q.append([[*x, z0] for x in lo[::-1]])
            uv.append(uv[-1])
        m.quads(mat, np.array(q, float), uv=np.array(uv, float), **look(mat, col, z1 if top is None else top, z0 if base is None else base, z0))


# ---------------------------------------------------------------- decks
def wall_mask(g, l, s):
    """Where a deck stands on walls or an abutment instead of piers."""
    p = l.at(s)
    return g.by_scan & (np.interp(s, l.s, l.z) - np.interp(s, l.s, l.depth) - g.H(p) < 1.9) & shapely.contains_xy(g.land, *p.T) | bool(l.ramp)


def seen_below(g, l, s):
    """Stations whose underside the set path can look at: it passes lower within 90 m."""
    if g.way is None:
        return np.ones(len(s), bool)
    p, z = l.at(s), np.interp(s, l.s, l.z)
    w = g.way
    k = (w[:, 0] > p[:, 0].min() - 90) & (w[:, 0] < p[:, 0].max() + 90) & (w[:, 1] > p[:, 1].min() - 90) & (w[:, 1] < p[:, 1].max() + 90) & (w[:, 2] < z.max() - 3.5)
    w = w[k]
    if not len(w):
        return np.zeros(len(s), bool)
    d = np.hypot(p[:, None, 0] - w[None, :, 0], p[:, None, 1] - w[None, :, 1])
    return ((d < 90) & (z[:, None] - w[None, :, 2] > 3.5)).any(1)


def under(D, m, i, mine, lod):
    """Underside of deck i: thin slab, girders below it, all of them where the drive passes under it, else the two outer ones and a flat face between."""
    g, l = D.g, D.L[i]
    st = np.unique(np.r_[l.s[::2 if not lod else 6], l.s[-1]])
    own = mine(l.at((st[:-1] + st[1:]) / 2))
    if not own.any():
        return
    ul, ur, z, T = (np.interp(st, l.s, q) for q in (l.ul, l.ur, l.z, l.depth))
    a, b = ul - wide(l, 0), ur + wide(l, 1)
    A, B = l.at(st, a), l.at(st, b)
    fold = lambda P, Q: (((Q - P)[:-1] * np.c_[-(P[1:] - P[:-1])[:, 1], (P[1:] - P[:-1])[:, 0]]).sum(1) < 0) & (((Q - P)[:-1] * np.c_[-(Q[1:] - Q[:-1])[:, 1], (Q[1:] - Q[:-1])[:, 0]]).sum(1) < 0)
    own &= fold(A, B)                                                       # the inside of a tight bend can fold over
    if not own.any():
        return
    uv = lambda c0, c1: np.stack([np.c_[st[1:], c0[1:]], np.c_[st[1:], c1[1:]], np.c_[st[:-1], c1[:-1]], np.c_[st[:-1], c0[:-1]]], 1)[own]
    face = lambda P, Q: np.stack([P[1:], Q[1:], Q[:-1], P[:-1]], 1)[own]
    zs = np.minimum(D.z(i, A), D.z(i, B)) - np.minimum(SLAB, T - .05)
    m.quads("concrete", face(np.c_[A, zs], np.c_[B, zs]), uv=uv(0 * a, b - a))
    low = z - T
    H = zs - low
    in0, in1 = a + BACK, b - BACK
    full = not lod and (bool(seen_below(g, l, st).any()) or any(set(b["ways"]) & set(l.ways) for b in bascules(g)))      # raised leaves show their underside
    W = float(np.median(in1 - in0))
    if W < .8:                                                             # a sliver: one block
        in0, in1, W = a + .2, b - .2, float(np.median(b - a)) - .4
    n = max(2, int(round(W / 2.45)) + 1) if full else 2
    if lod or W < 1.4:
        P, Q = l.at(st, in0), l.at(st, in1)
        m.quads("concrete", face(np.c_[P, low], np.c_[Q, low]), uv=uv(0 * a, b - a))
        m.quads("concrete", face(np.c_[P, zs], np.c_[P, low]), uv=uv(0 * a, H))
        m.quads("concrete", face(np.c_[Q, low], np.c_[Q, zs]), uv=uv(0 * a, H))
        return
    for k in range(n):
        u = in0 + (in1 - in0) * k / (n - 1)
        P = [np.c_[l.at(st, u - w), zs + .02 if h is None else low + np.minimum(h, H * .6)] for w, h in BULB]
        Q = [np.c_[l.at(st, u + w), zs + .02 if h is None else low + np.minimum(h, H * .6)] for w, h in BULB]
        m.quads("concrete", face(P[0], Q[0]), uv=uv(0 * a, 0 * a + .66))
        for e in range(3):
            if full or k == 0:
                m.quads("concrete", face(P[e + 1], P[e]), uv=uv(0 * a + e, 0 * a + e + .4))
            if full or k == n - 1:
                m.quads("concrete", face(Q[e], Q[e + 1]), uv=uv(0 * a + e, 0 * a + e + .4))
    if not full:                                                           # nobody looks up here
        P, Q = l.at(st, in0 + .1), l.at(st, in1 - .1)
        m.quads("concrete", face(np.c_[P, low + H * .5], np.c_[Q, low + H * .5]), uv=uv(0 * a, b - a))


def wide(l, side):
    return .42                                                             # to the outside of the parapet (wg_decks.EDGE)


def abutments(D, m, mine):
    """The upright face where a deck leaves its walls: without it one looks into the hollow under the slab."""
    g = D.g

    def walls(l):
        s = np.unique(np.r_[l.s[::2], l.s[-1]])
        w = wall_mask(g, l, s)
        for s0, o, q0, beside in l.over:
            if not beside and float(np.interp(s0, l.s, l.z)) - float(np.interp(q0, o.s, o.z)) > 3:
                w &= np.abs(s - s0) > 7
        return s, w
    for l in D.L:
        if not mine(l.p).any():
            continue
        s, w = walls(l)
        ends = [(s[k] if w[k] else s[k + 1], bool(w[k])) for k in np.nonzero(w[1:] != w[:-1])[0]]
        for e, i in ((s[0], 0), (s[-1], -1)):                              # the walls end with the link and the next link goes on without them (km 3.43: 2 % of the picture)
            if not w[i]:
                continue
            for o in D.L:
                if o is l:
                    continue
                for j, q in ((0, o.s[0]), (-1, o.s[-1])):
                    if np.hypot(*(o.at(q) - l.at(e))) < 1.0 and abs(float(np.interp(q, o.s, o.z)) - float(np.interp(e, l.s, l.z))) < .5 and not walls(o)[1][j]:
                        ends.append((e, i == -1))
        for e, open_after in dict(ends).items():
            p = l.at(e)
            if not mine(p[None])[0]:
                continue
            z1, z0 = float(np.interp(e, l.s, l.z)) - SLAB, float(g.H(p)) - 1.2
            if z1 - z0 < 1.2:
                continue
            a, b = float(np.interp(e, l.s, l.ul)) - .4, float(np.interp(e, l.s, l.ur)) + .4
            q = np.array([[*l.at(e, a), z0], [*l.at(e, b), z0], [*l.at(e, b), z1], [*l.at(e, a), z1]])
            uv = np.array([[0, 0], [b - a, 0], [b - a, z1 - z0], [0, z1 - z0]], float)
            if open_after:                                                 # seen from the open side
                q, uv = q[::-1], uv[::-1]
            m.quads("barrier", q[None], uv=uv[None], **look("barrier", PALE, z1, float(g.H(p)), z0))


def piers(g, m, l, B, lod):
    """Pier rows: driven piles with a cap over shallow water, round columns on footings under high spans, one column with a hammer head under a narrow ramp."""
    x0, y0, x1, y1 = B.bounds
    pier = getattr(l, "pier", None)
    if pier and pier < 14 and not getattr(l, "guess", False):              # what the scan saw closer than that are girders or fenders, not rows
        pier = pier * 2
    step = pier or 24.0
    nb = [o for o in g.bridges if o is not l]
    F0 = l.pier0 % step + (step if l.pier0 % step < 4 else 0) if pier else min(18, step * .75)
    keep = [b for b in bascules(g) if set(b["ways"]) & set(l.ways)]
    out = []
    for p in np.arange(F0, l.length - min(12, step / 2), step):
        for o in (0,) if not g.by_scan else (0, 2, -2, 4, -4, 6, -6, 8, -8, 10, -10):
            q = l.strip(l.ul + .3, l.ur - .3, max(0, p + o - 1.4), min(l.length, p + o + 1.4))
            if not g.by_scan or not q.is_empty and not g.near_car.intersects(q) and not any(n.poly.intersects(q) and float(np.interp(p, l.s, l.z)) > float(np.interp(LineString(n.p).project(Point(l.at(p))), n.s, n.z)) + 2 for n in nb):
                break
        else:
            continue
        p = p + o
        c = l.at(p)
        if any(abs(b["frame"].sz(c)[0]) < b["leaf"] + 10 for b in keep):
            continue
        if wall_mask(g, l, np.array([p]))[0]:
            continue
        out.append(p)
        if not (x0 <= c[0] < x1 and y0 <= c[1] < y1):
            continue
        wet = not g.land.contains(Point(c))
        zt = float(np.interp(p, l.s, l.z) - np.interp(p, l.s, l.depth))
        gr = 0.0 if wet else float(g.H(c))
        zb = -3.0 if wet else gr - .5
        if zt - zb < 1:
            continue
        a, b = float(np.interp(p, l.s, l.ul)), float(np.interp(p, l.s, l.ur))
        fr = Frame(c, l.heading(p))
        high = zt - gr
        w = b - a
        pad = .14                                                          # bearings: the girders do not lie on the cap itself
        zc = zt - pad
        n = 12 if not lod else 8
        foot = .3 if wet else gr                                           # where the tide or the rain leaves its mark
        if wet and high < 7.5 and (pier or 24) < 30:                       # trestle: a row of square piles
            fr.box(m, "barrier", -.55, .55, a - .1, b + .1, zc - .95, zc, under=True)
            for u in np.linspace(a + .7, b - .7, max(3, int(round(w / 2.7)) + 1)):
                fr.box(m, "barrier", -.3, .3, u - .3, u + .3, zb, zc - .95, top=zc, base=foot)
                if not lod:
                    fr.box(m, "barrier", -.325, .325, u - .325, u + .325, zb, .42, col=(.12, .115, .085, 1.0), base=.4)      # oysters and weed up to the tide mark
        elif w < 9.5 and high > 6:                                         # one column under a ramp
            r = .95 if high < 14 else 1.15
            m0 = (a + b) / 2
            cap(fr, m, m0 - w / 2 + .1, m0 + w / 2 - .1, zc, 1.9, 1.0, r)
            prism(m, "barrier", fr.at(0, m0), zb, zc - 1.0, r, n=n + 4, cap=False, col=PALE, top=zc, base=foot)
            if wet:
                fr.box(m, "barrier", -2.4, 2.4, m0 - 2.4, m0 + 2.4, -1.2, .9, col=(.45, .43, .38, 1.0), base=foot)
        else:
            r = .55 if high < 6 else .7 if high < 12 else .9
            cap(fr, m, a + .1, b - .1, zc, 1.25, .75, r)
            k = max(2, int(round(w / (4.6 if high < 12 else 5.6))))
            us = np.linspace(a + 1.5, b - 1.5, k)
            for u in us:
                prism(m, "barrier", fr.at(0, u), zb if not wet else .6, zc - 1.0, r, n=n, cap=False, col=PALE, top=zc, base=foot)
            if wet:                                                        # pile cap at the waterline, darker below the tide
                fr.box(m, "barrier", -1.9, 1.9, a + .1, b - .1, -.9, 1.1, col=(.50, .48, .42, 1.0), base=.45)
                if not lod:
                    fr.box(m, "barrier", -1.93, 1.93, a + .07, b - .07, -.9, .38, col=(.12, .115, .085, 1.0), base=.4)
        if not lod:
            in0, in1 = a - .42 + BACK, b + .42 - BACK
            k = max(2, int(round((in1 - in0) / 2.45)) + 1)
            for u in np.linspace(in0, in1, k) if in1 - in0 > 1 else ():
                fr.box(m, "barrier", -.32, .32, u - .3, u + .3, zc - .01, zt, col=(.30, .29, .27, 1.0))
    return out


def cap(fr, m, u0, u1, z, ws, h0, r):
    """Pier cap: deep in the middle, half as deep at its ends."""
    mid = (u0 + u1) / 2
    e = max(min((u1 - u0) * .28, 2.2), .3)
    hw = ws / 2
    prof = [(u0, z - h0 * .55), (u0 + e, z - h0 - .25), (u1 - e, z - h0 - .25), (u1, z - h0 * .55)]
    P = lambda s, u, zz: np.r_[fr.at(s, u), zz]
    for s, sg in ((-hw, 1), (hw, -1)):                                     # the two long faces
        for (ua, za), (ub, zb) in zip(prof, prof[1:]):
            q = np.array([P(s, ua, za), P(s, ub, zb), P(s, ub, z), P(s, ua, z)])
            uv = np.array([[ua - mid, za - z + 2], [ub - mid, zb - z + 2], [ub - mid, 2], [ua - mid, 2]])
            m.quads("barrier", (q if sg > 0 else q[::-1])[None], uv=(uv if sg > 0 else uv[::-1])[None], col=PALE, uv2=(2.0, 0), c0=(0, z - 30, 0, 0))
    for (ua, za), (ub, zb) in zip(prof, prof[1:]):                         # underside
        m.quads("concrete", np.array([[P(hw, ua, za), P(hw, ub, zb), P(-hw, ub, zb), P(-hw, ua, za)]]), uv=np.array([[[0, ua], [0, ub], [ws, ub], [ws, ua]]]))
    for u, za, sg in ((u0, prof[0][1], 1), (u1, prof[-1][1], -1)):
        q = np.array([P(hw, u, za), P(-hw, u, za), P(-hw, u, z), P(hw, u, z)])
        m.quads("barrier", (q if sg > 0 else q[::-1])[None], uv=np.array([[[0, 0], [ws, 0], [ws, z - za], [0, z - za]]], float), col=PALE, uv2=(z - za, 0), c0=(0, z - 30, 0, 0))
    m.quads("barrier", np.array([[P(-hw, u0, z), P(-hw, u1, z), P(hw, u1, z), P(hw, u0, z)]]), uv=np.array([[[0, u0], [0, u1], [ws, u1], [ws, u0]]]), col=PALE, uv2=(0, 0), c0=(0, z - 30, 0, 0))


def joints(D, m, i, at, mine):
    """Expansion joints over the piers and at the ends: a dark gap between two steel edges, and drains in the gutter where the deck slopes."""
    l = D.L[i]
    if l.kind == "service":
        return
    key = lambda p: (round(float(p[0]), 1), round(float(p[1]), 1))
    ends = [e for e in (0, 1) if D.touch[i] and (0 if e == 0 else -1) in D.touch[i]]
    ss = [s for s in at if 4 < s < l.length - 4]
    if len(ss) > 2 and np.median(np.diff(ss)) < 30:                        # short spans are cast through: a joint at every second pier
        ss = ss[::2]
    ss += [.35] if 0 in ends else []
    ss += [l.length - .35] if 1 in ends else []
    for s in ss:
        c = l.at(s)
        if not mine(c[None])[0]:
            continue
        a, b = float(np.interp(s, l.s, l.ul)), float(np.interp(s, l.s, l.ur))
        for w0, w1, col in ((-.085, -.025, STEEL), (-.025, .025, DARK), (.025, .085, STEEL)):
            D.paint(m, l.strip(a, b, max(0, s + w0), min(l.length, s + w1)), col, l)
    grade = np.abs(np.gradient(l.z, l.s)) if len(l.s) > 2 else np.zeros(len(l.s))
    for s in np.arange(9.0, l.length - 6, 18.0):
        if np.interp(s, l.s, grade) < .004 or not mine(l.at(s)[None])[0]:
            continue
        u = float(np.interp(s, l.s, l.ur)) - .30                           # the slab falls to its outer side
        D.paint(m, l.strip(u, u + .26, s, s + .5), DARK, l)


def cuts(m, c, n, z, a, h, own, prof, wall, gr):
    """Open joints of a cast parapet every 5 m, as dark lines on its road face and top."""
    want = np.arange(math.ceil(a[0] / 5.0) * 5.0, a[-1], 5.0)
    if not len(want):
        return
    k = np.clip(np.searchsorted(a, want) - 1, 0, len(a) - 2)
    keep = own[k]
    want, k = want[keep], k[keep]
    if not len(want):
        return
    f = (want - a[k]) / np.maximum(a[k + 1] - a[k], 1e-6)
    P, N, Z = (c[k] + (c[k + 1] - c[k]) * f[:, None]), n[k] + (n[k + 1] - n[k]) * f[:, None], z[k] + (z[k + 1] - z[k]) * f
    t = np.stack([-N[:, 1], N[:, 0]], 1)
    t /= np.maximum(np.hypot(*t.T), 1e-9)[:, None]
    w = .011
    for (o0, v0), (o1, v1) in zip(prof, prof[1:]):
        if o0 == o1 == 0:
            continue
        d = np.array([-(v1 - v0), o1 - o0]) / max(math.hypot(o1 - o0, v1 - v0), 1e-9) * .005      # 5 mm in front of the face
        A, B = np.c_[P + N * (o0 + d[0]), Z + v0 + d[1]], np.c_[P + N * (o1 + d[0]), Z + v1 + d[1]]
        T = np.c_[t, 0 * w * t[:, :1]] * w
        m.quads("barrier", np.stack([A + T, A - T, B - T, B + T], 1), col=(.035, .033, .030, .2), uv2=(h, 0), c0=np.c_[0 * Z, np.where(wall[k], gr[k], Z), 0 * Z, 0 * Z])


def lamp_rows(g):
    """Lamps of the long bridges stand on the parapet: [(point x y, height of its top, direction to the road)]."""
    r = []
    for c, n, z, bot, h, a, gr, wall, i in getattr(g.deck, "rail_of", ()):
        l = g.deck.L[i]
        if l.kind not in ("motorway", "trunk", "primary") or a[-1] < 30 or getattr(l, "ramp", None):
            continue
        s = shapely.line_locate_point(g.deck.line[i], shapely.points(c))
        mid = len(c) // 2
        if s[-1] < s[0] or l.at(s[mid]) @ n[mid] > c[mid] @ n[mid]:         # only the right side of each carriageway
            continue
        for q in np.arange(16 + C.rng(g.seed, l.id, "bridge lamps").uniform(0, 10), a[-1] - 6, 46.0):
            k = min(int(np.searchsorted(a, q)) - 1, len(a) - 2)
            f = (q - a[k]) / max(a[k + 1] - a[k], 1e-6)
            p, d = c[k] + (c[k + 1] - c[k]) * f, n[k] / np.hypot(*n[k])
            r.append((p + d * .30, float(z[k] + (z[k + 1] - z[k]) * f + h), -d))
    return r


def lamp_feet(g, m, mine):
    """A thicker piece of parapet under every lamp."""
    for p, z, d in lamp_rows(g):
        if mine(np.array([p]))[0]:
            Frame(p, d).box(m, "barrier", -.30, .02, -.32, .32, z - 1.30, z - .012, under=True, base=-30)


# ---------------------------------------------------------------- bascule bridges
def bascules(g):
    if not hasattr(g, "_basc"):
        g._basc = [dict(b, frame=Frame(b["centre"], b["axis"])) for b in g.D.get("bascules", [])]
    return g._basc


def split(m, o, d):
    """Cuts all triangles of a mesh at the upright plane through o across d. Returns (behind, in front), attributes interpolated."""
    r = C.Mesh(), C.Mesh()
    for mat, l in m.parts.items():
        for v, f, *q in l:
            e = (v[:, :2] - o) @ d
            e = np.where(np.abs(e) < 1e-5, 0, e)
            s = np.sign(e)[f]
            for k, sg in enumerate((-1, 1)):
                w = ((s * sg) >= 0).all(1) & ((s * sg) > 0).any(1)
                if w.any():
                    u, x = np.unique(f[w], return_inverse=True)
                    r[k].parts.setdefault(mat, []).append((v[u], x.reshape(-1, 3), *[a[u] for a in q]))
            for t in f[(s.max(1) > 0) & (s.min(1) < 0)]:
                for k, sg in enumerate((-1, 1)):
                    P = []
                    for a, b in zip(t, np.roll(t, -1)):
                        if e[a] * sg >= 0:
                            P.append([x[a].astype(float) for x in (v, *q)])
                        if e[a] * e[b] < 0:
                            h = e[a] / (e[a] - e[b])
                            P.append([x[a] + (x[b] - x[a]) * h for x in (v, *q)])
                    if len(P) >= 3:
                        z = [np.array(x) for x in zip(*P)]
                        r[k].parts.setdefault(mat, []).append((z[0], np.array([[0, j, j + 1] for j in range(1, len(P) - 1)]), *[x.astype(np.float32) for x in z[1:]]))
    return r


def leaves(g, nodes, B):
    """Takes the moving part out of the meshes of a tile: nodes "bridge_leaf_<number>_a" and "_b", which the app turns (director/bascule.gd)."""
    for n, b in enumerate(bascules(g)):
        fr, L, W = b["frame"], b["leaf"], b["half"]
        if not Polygon(fr.at(np.array([-L, L, L, -L]), np.array([-W, -W, W, W]))).intersects(B):
            continue
        zmin = b["z"] - 4.0
        for name in ("ground", "bridges"):
            if name not in nodes:
                continue
            rest, near = C.Mesh(), C.Mesh()
            for mat, l in nodes[name].parts.items():
                for v, f, *q in l:
                    s, u = fr.sz(v[:, :2])
                    t = s[f]
                    k = (t.max(1) > -L) & (t.min(1) < L) & (np.abs(u[f]).max(1) < W) & (v[f][..., 2].min(1) > zmin)
                    if name == "ground":
                        k &= mat == "paint"
                    for o, w in ((rest, ~k), (near, k)):
                        if w.any():
                            x, y = np.unique(f[w], return_inverse=True)
                            o.parts.setdefault(mat, []).append((v[x], y.reshape(-1, 3), *[a[x] for a in q]))
            a, c = split(near, fr.at(-L, 0), fr.t)
            c, z = split(c, fr.at(L, 0), fr.t)
            lo, hi = split(c, fr.at(0, 0), fr.t)
            for q in (a, z):
                rest.merge(q)
            nodes[name] = rest
            for q, e in ((lo, "a"), (hi, "b")):
                if not q.parts:
                    continue
                o = nodes.setdefault("bridge_leaf_%d_%s" % (n, e), C.Mesh())
                for mat, l in q.parts.items():                             # open steel grid instead of concrete
                    if mat == "road_concrete":
                        o.parts.setdefault("grating", []).extend(l)
                    elif mat == "paint":
                        o.parts.setdefault(mat, []).extend(l)
                    else:                                                  # girders and railings of a leaf are steel
                        c = np.array({"concrete": IRON, "barrier": (.27, .29, .28, .5)}.get(mat, (0, 0, 0, 0)), np.float32)
                        o.parts.setdefault("trim", []).extend((v, f, n, uv, u2, np.tile(c, (len(v), 1)) if c.any() else k, c0) for v, f, n, uv, u2, k, c0 in l)
                if name == "bridges":                                      # closed at the tip and at the heel
                    P = np.concatenate([v for l in q.parts.values() for v, *_ in l])
                    s, u = fr.sz(P[:, :2])
                    for x in (s.min(), s.max()):
                        k = np.abs(s - x) < .02
                        if k.sum() > 3 and np.ptp(u[k]) > 2 and min(abs(abs(x) - L), abs(x)) < .1:
                            z0, z1 = b["z"] - 1.3, float(np.median(P[k, 2][P[k, 2] > b["z"] - 1.2])) - .06
                            d = .012 if x == s.max() else -.012
                            fr.box(o, "trim", *sorted((x - d, x - 6 * d)), u[k].min() + .35, u[k].max() - .35, z0, z1, col=IRON, under=True)
        for name in ("ground", "bridges"):
            if name in nodes and not nodes[name].parts:
                del nodes[name]


def outer(g, b):
    """The outer edges of a bascule bridge on both sides: per side a list of (points, normals, heights)."""
    fr, r = b["frame"], {-1: [], 1: []}
    for c, n, z, bot, h, a, gr, wall, i in g.deck.rail_of:
        if not set(g.deck.L[i].ways) & set(b["ways"]) or a[-1] < 6:
            continue
        k = len(c) // 2
        u = fr.sz(c[k])[1]
        if n[k] @ fr.r * u > 0:
            r[1 if u > 0 else -1].append((c, n / np.hypot(*n.T)[:, None], z, a))
    return r


STONE, BRONZE, ROOF, GLASS, IRON = (.56, .47, .37, .45), (.060, .046, .030, .42), (.105, .165, .140, .55), (.012, .016, .018, .06), (.055, .070, .072, .45)


WALK = 2.3                                 # width of a walkway outside the parapet


def walkways(g, m, b, B, lod):
    """Walkways with picket railings along both outer edges of a bascule bridge. They move with the leaves."""
    x0, y0, x1, y1 = B.bounds
    walk = WALK
    for sg, runs in outer(g, b).items():
        for c, n, z, a in runs:
            E = lambda o, dz: np.c_[c + n * o, z + dz]
            mid = (c[1:] + c[:-1]) / 2
            own = (mid[:, 0] >= x0) & (mid[:, 0] < x1) & (mid[:, 1] >= y0) & (mid[:, 1] < y1)
            if not own.any():
                continue
            strip = lambda P, Q: np.stack([P[1:], P[:-1], Q[:-1], Q[1:]], 1)[own]
            uv = np.stack([np.c_[a[1:], 0 * a[1:]], np.c_[a[:-1], 0 * a[1:]], np.c_[a[:-1], 0 * a[1:] + walk], np.c_[a[1:], 0 * a[1:] + walk]], 1)[own]
            lo, hi = .41, .42 + walk
            m.quads("concrete", strip(E(lo, .12), E(hi, .12)), uv=uv)
            m.quads("barrier", strip(E(hi, .12), E(hi, -.22)), uv=uv, **look("barrier", PALE, .35, -30, 0))
            m.quads("concrete", strip(E(hi, -.22), E(lo, -.22)), uv=uv)
            top = 1.17
            bars = ((top, .05), (.25, .025)) if not lod else ((top, .05),)
            for zz, w in bars:                                             # hand rail and foot rail, square tubes
                r = [E(hi - .12 - w, zz - w), E(hi - .12 - w, zz + w), E(hi - .12 + w, zz + w), E(hi - .12 + w, zz - w)]
                for p, q in zip(r, r[1:]):
                    m.quads("trim", strip(p, q), uv=uv, col=IRON)
            q = np.arange(.6, a[-1], .125 if not lod else 2.5)             # pickets, posts every 2.5 m
            k = np.clip(np.searchsorted(a, q) - 1, 0, len(a) - 2)
            q, k = q[own[k]], k[own[k]]
            if len(q):
                f = ((q - a[k]) / np.maximum(a[k + 1] - a[k], 1e-6))[:, None]
                P, N, Z = c[k] + (c[k + 1] - c[k]) * f, n[k], z[k] + (z[k + 1] - z[k]) * f[:, 0]
                t = np.stack([-N[:, 1], N[:, 0]], 1)
                post = np.arange(len(q)) % 20 == 0 if not lod else np.ones(len(q), bool)
                w = np.where(post, .045, .009)[:, None]
                P = P + N * (hi - .12)
                z0, z1 = Z + .12, Z + np.where(post, 1.24, top - .05)
                for sg2 in (1, -1):                                        # seen from both sides
                    A, D = P + t * w * sg2 - N * w * sg2, P - t * w * sg2 - N * w * sg2
                    m.quads("trim", np.stack([np.c_[A, z0], np.c_[D, z0], np.c_[D, z1], np.c_[A, z1]], 1), col=IRON)


def bascule(g, m, b, B, lod):
    """Bascule piers, bridge house, column and fenders: what stays when the leaves move. A piece belongs to the tile that holds its middle."""
    fr, L, walk = b["frame"], b["leaf"], WALK
    x0, y0, x1, y1 = B.bounds
    mine = lambda p: x0 <= p[0] < x1 and y0 <= p[1] < y1
    far = {}
    for sg, runs in outer(g, b).items():
        for c, *_ in runs:
            s, u = fr.sz(c)
            far[sg] = max(far.get(sg, 0), float(np.abs(u[np.abs(s) < L + 12]).max(initial=0)))
    if not all(far.get(k, 0) for k in (-1, 1)):
        return
    uL, uR = -far.get(-1, 0) - .42 - walk, far.get(1, 0) + .42 + walk
    zd = b["z"]
    for e in (-1, 1):                                                      # the two bascule piers
        s0, s1 = sorted((e * (L + .05), e * (L + 8.5)))
        if not mine(fr.at((s0 + s1) / 2, 0)):
            continue
        z1 = zd - 1.75
        fr.box(m, "barrier", s0, s1, uL - .4, uR + .4, -3, 1.5, col=(.50, .45, .37, 1.0), base=.45, lean=.12)
        fr.box(m, "barrier", s0 + .25, s1 - .25, uL - .1, uR + .1, 1.5, z1, col=STONE, base=1.5)
        for u, d in ((uL, -1), (uR, 1)):                                   # half-round cutwaters under the towers, a cornice
            prism(m, "barrier", fr.at(e * (L + 4), u + d * .6), -3, z1 - 1.0, 2.6, n=20 if not lod else 10, col=STONE, base=.45)
            prism(m, "barrier", fr.at(e * (L + 4), u + d * .6), z1 - 1.0, z1 - .55, 2.62, 3.05, n=20 if not lod else 10, col=STONE, base=-30)
            prism(m, "barrier", fr.at(e * (L + 4), u + d * .6), z1 - .55, zd + .12, 3.05, n=20 if not lod else 10, col=STONE, base=-30)
        fr.box(m, "barrier", s0, s1, uL - .3, uR + .3, z1, z1 + .4, col=STONE, base=-30, under=True)
        for u in np.arange(uL + 1.2, uR - .6, 3.4) if not lod else ():     # recessed panels on the face to the channel
            fr.box(m, "barrier", *sorted((e * (L + .08), e * (L - .08))), u, u + 2.5, 2.4, z1 - .7, col=(.40, .33, .26, .9), base=-30)
    t = b.get("house")
    p = None if not t else fr.at(t["end"] * (L + 4), (uL - .6) if t["side"] < 0 else (uR + .6))
    if t and mine(p):
        tower(m, p, math.atan2(*fr.t[::-1]), zd + .12, lod)
    t = b.get("column")
    p = None if not t else fr.at(t["end"] * (L + 4), (uL - .6) if t["side"] < 0 else (uR + .6))
    if t and mine(p):
        column(m, p, math.atan2(*fr.t[::-1]), zd + .12, lod)
    for e in (-1, 1):                                                      # fenders beside the channel
        for u0, u1 in ((uL - 15, uL + .5), (uR - .5, uR + 15)):
            if not mine(fr.at(e * (L - 1.4), (u0 + u1) / 2)):
                continue
            for u in np.arange(u0, u1, 1.9 if not lod else 3.8):
                prism(m, "barrier", fr.at(e * (L - 1.4), u), -3, 2.5, .17, n=8 if not lod else 5, col=(.13, .10, .07, 1.0), base=.4)
            for z in (.55, 1.25, 1.95):
                fr.box(m, "barrier", *sorted((e * (L - 1.75), e * (L - 1.57))), u0 - .3, u1 + .1, z, z + .3, col=(.16, .12, .085, 1.0), base=-30, under=True)


def ring(m, mat, p, turn, z0, z1, r0, r1=None, col=PALE, n=8):
    prism(m, mat, p, z0, z1, r0, r1, n=n, turn=turn + math.pi / 8 if n == 8 else turn, col=col, base=-30)


def tower(m, p, turn, z, lod):
    """Bridge house: an eight-sided stone shaft with a band of windows under a low copper roof."""
    ring(m, "barrier", p, turn, z, z + .9, 2.65, 2.5, STONE)
    ring(m, "barrier", p, turn, z + .9, z + 4.1, 2.3, 2.3, STONE)
    ring(m, "barrier", p, turn, z + 4.1, z + 4.45, 2.35, 2.75, STONE)
    ring(m, "barrier", p, turn, z + 4.45, z + 5.35, 2.75, 2.75, STONE)
    ring(m, "trim", p, turn, z + 5.35, z + 7.35, 2.55, 2.7, GLASS)
    ring(m, "barrier", p, turn, z + 7.35, z + 7.6, 3.35, 3.4, STONE)
    ring(m, "trim", p, turn, z + 7.6, z + 9.3, 3.4, .35, ROOF)
    prism(m, "trim", p, z + 9.3, z + 9.75, .35, .25, n=10, col=ROOF)
    prism(m, "trim", p, z + 9.75, z + 12.4, .04, .015, n=6, col=IRON)
    a = turn + math.pi / 8 + np.arange(8) * math.pi / 4
    for k in range(8) if not lod else ():
        d = np.array([math.cos(a[k]), math.sin(a[k])])
        f = Frame(p + d * 2.63, d)
        f.box(m, "trim", -.09, .09, -.09, .09, z + 5.35, z + 7.35, col=IRON)      # posts of the windows
        h = a[k] + math.pi / 8
        d = np.array([math.cos(h), math.sin(h)])
        f = Frame(p + d * 2.3 * math.cos(math.pi / 8), d)
        if k % 2:                                                          # a window and a door in the shaft
            f.box(m, "barrier", -.05, .10, -.62, .62, z + 1.7, z + 3.7, col=STONE, base=-30)
            f.box(m, "trim", -.05, .115, -.48, .48, z + 1.85, z + 3.55, col=GLASS)
        else:
            f.box(m, "barrier", -.05, .06, -.7, .7, z + 1.3, z + 3.8, col=(.47, .39, .30, .6), base=-30)


def column(m, p, turn, z, lod):
    """Bronze column with a plain group of figures: an own shape in place of the real monument, which is a protected work."""
    n = 20 if not lod else 10
    ring(m, "barrier", p, turn, z, z + 1.3, 1.5, 1.35, STONE)
    prism(m, "trim", p, z + 1.3, z + 1.6, 1.05, .95, n=n, col=BRONZE)
    for k in range(5):                                                     # drums with a rib between them
        prism(m, "trim", p, z + 1.6 + k * 1.75, z + 3.2 + k * 1.75, .78 - k * .02, .77 - k * .02, n=n, col=BRONZE)
        prism(m, "trim", p, z + 3.2 + k * 1.75, z + 3.35 + k * 1.75, .86 - k * .02, n=n, col=BRONZE)
    top = z + 10.35
    prism(m, "trim", p, top, top + .55, .72, 1.1, n=n, col=BRONZE)
    prism(m, "trim", p, top + .55, top + .8, 1.1, .95, n=n, col=BRONZE)
    f = Frame(p, (math.cos(turn), math.sin(turn)))
    for s, u, h in ((0, 0, 2.7), (.35, .42, 1.9), (-.3, -.45, 2.1)):       # standing figures, robes to the ground
        q = f.at(s, u)
        k = h / 2.7
        zz = top + .8
        for z0, z1, r0, r1 in ((0, .9, .36, .24), (.9, 1.45, .24, .17), (1.45, 2.05, .19, .30), (2.05, 2.25, .30, .09), (2.25, 2.4, .08, .15), (2.4, 2.7, .15, .06)):
            prism(m, "trim", q, zz + z0 * k, zz + z1 * k, r0 * k, r1 * k, n=10 if not lod else 6, col=BRONZE)
    for a, l0 in ((.35, 1.5), (2.6, 1.0)):                                 # a raised arm and a bow
        for k in range(4):
            q = f.at(math.cos(a) * (.25 + .16 * k), math.sin(a) * (.25 + .16 * k))
            prism(m, "trim", q, top + .8 + 1.8 + k * .22 * l0, top + .8 + 2.02 + k * .22 * l0, .07, .06, n=6, col=BRONZE)


def finish(g, nodes, B, lod):
    """Last step of a tile: the leaves become nodes of their own, then what stands still beside them is added."""
    if not getattr(g, "deck", None) or not bascules(g):
        return
    leaves(g, nodes, B)
    for b in bascules(g):
        m = C.Mesh()
        bascule(g, m, b, B, lod)
        if m.parts:
            nodes.setdefault("bridges", C.Mesh()).merge(m)


def place(slug):
    """District entry of every bascule bridge turned into what the app needs, in engine axes (x east, y up, z south)."""
    D, M = C.district(slug), C.measured(slug)[0]
    r = []
    for b in D.get("bascules", []):
        fr = Frame(b["centre"], b["axis"])
        L = b["leaf"]
        lanes = []
        for w in M["bridges"]:
            if "line" in w and set(w["ways"]) & set(b["ways"]):
                q = np.array(w["line"], float)
                s, u = fr.sz(q[:, :2])
                lanes.append((s, q[:, 2]))
        z = lambda x: float(np.mean([np.interp(x, *(k[np.argsort(s)] for k in (s, h))) for s, h in lanes]))
        g = lambda p: [round(float(p[0]), 3), round(float(-p[1]), 3)]
        r.append({"name": b["name"], "centre": g(fr.o), "axis": [round(float(fr.t[0]), 5), round(float(-fr.t[1]), 5)], "leaf": L, "half": b["half"], "deck": round(z(0.0), 2),
                  "pivots": [[*g(fr.at(e * L, 0))[:1], round(z(e * L) - .95, 3), g(fr.at(e * L, 0))[1]] for e in (-1, 1)], "stop": b.get("stop", L + 16), "ways": [int(w[1:]) for w in b["ways"]]})
    return r


if __name__ == "__main__":
    p = os.path.join(C.ROOT, "Runtime", "app", "director", "bascule.json")
    o = json.load(open(p)) if os.path.exists(p) else {}
    o[sys.argv[1]] = place(sys.argv[1])
    json.dump(o, open(p, "w"), indent=1)
    print(json.dumps(o[sys.argv[1]]))
