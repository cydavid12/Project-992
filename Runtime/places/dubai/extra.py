"""Things only Dubai has: the Red Line viaduct beside Sheikh Zayed Road, tall highway lamps, barriers and gantries of the highway."""
import math
import os
import sys

import numpy as np
import shapely
from shapely.geometry import LineString, Point
from shapely.ops import nearest_points

import wg_common as C

sys.path.append(os.path.join(C.ROOT, "Runtime", "streets"))
_c = {}
DECK = 12.4                                                      # top of the slab above the ground: passes over the canal bridge


def viaduct(G):
    """Centre line of the double track every 3 m, inside the detail box: (points, tangents)."""
    if "v" not in _c:
        B = shapely.box(*G.D["detail_box"]).buffer(400)
        L = [LineString(l["xy"]) for l in G.P.lines if l["tags"].get("railway") in ("subway", "light_rail") and l["tags"].get("bridge") and len(l["xy"]) > 1]
        L = [l for l in L if l.intersects(B)]
        out = None
        if L:
            a = max(L, key=lambda l: l.intersection(B).length)
            o = [l for l in L if l is not a]
            s = np.arange(0, a.length, 3.0)
            p = shapely.line_interpolate_point(a, s)
            k = shapely.intersects(B, p)
            p = p[k]
            q = np.array([(x.x, x.y) for x in p])
            if o:                                                # the middle between the two tracks
                m = np.array([nearest_points(x, o[0])[1].coords[0] for x in p])
                near = np.hypot(*(m - q).T) < 12
                q = np.where(near[:, None], (q + m) / 2, q)
            for _ in range(4):
                q[1:-1] = (q[:-2] + 2 * q[1:-1] + q[2:]) / 4
            t = np.gradient(q, axis=0)
            out = q, t / np.hypot(*t.T)[:, None]
        _c["v"] = out
    return _c["v"]


SECTION = [(-4.6, 1.35), (-4.6, .15), (-3.9, -.35), (-1.9, -1.75), (1.9, -1.75), (3.9, -.35), (4.6, .15), (4.6, 1.35), (4.3, 1.35), (4.3, .1), (-4.3, .1), (-4.3, 1.35)]


def tile(G, K, m, B, lod):
    v = viaduct(G)
    if v is None or lod > 3:
        return
    q, t = v
    x0, y0, x1, y1 = B.bounds
    c = (q[:-1] + q[1:]) / 2
    k = np.nonzero((c[:, 0] >= x0) & (c[:, 0] < x1) & (c[:, 1] >= y0) & (c[:, 1] < y1))[0]
    if not len(k):
        return
    r = np.stack([t[:, 1], -t[:, 0]], 1)
    z = 4.0 + DECK
    S = np.array(SECTION)
    S = np.r_[S, S[:1]]
    d = np.r_[0, np.cumsum(np.hypot(*np.diff(S, axis=0).T))]
    P = lambda i, a: np.c_[q[i] + r[i] * a[0], np.full(len(i), z + a[1])]
    for j in range(len(S) - 1):
        a, b = S[j], S[j + 1]
        f = np.stack([P(k, a), P(k + 1, a), P(k + 1, b), P(k, b)], 1)
        s = k * 3.0
        uv = np.stack([np.c_[s, 0 * s + d[j]], np.c_[s + 3, 0 * s + d[j]], np.c_[s + 3, 0 * s + d[j + 1]], np.c_[s, 0 * s + d[j + 1]]], 1)
        m.quads("dxb_stone", f[:, ::-1], uv=uv[:, ::-1], col=np.array([.60, .55, .47, .35]))
    for i in k[k % 10 == 0]:                                     # single round piers with flared heads every 30 m
        n = 20 if lod == 0 else 10
        a = np.linspace(0, 2 * math.pi, n + 1)
        prof = [(1.0, float(G.H(q[i][None])[0]) - .5), (1.0, z - 5.2), (1.25, z - 4.0), (1.95, z - 2.6), (2.5, z - 1.7)]
        if G.car.distance(Point(q[i])) < 1.2:
            continue
        for (r0, z0), (r1, z1) in zip(prof, prof[1:]):
            A = np.c_[np.cos(a), np.sin(a)]
            f = np.stack([np.c_[q[i] + A[:-1] * r0, np.full(n, z0)], np.c_[q[i] + A[1:] * r0, np.full(n, z0)], np.c_[q[i] + A[1:] * r1, np.full(n, z1)], np.c_[q[i] + A[:-1] * r1, np.full(n, z1)]], 1)
            uv = np.stack([np.c_[a[:-1], 0 * a[1:] + z0], np.c_[a[1:], 0 * a[1:] + z0], np.c_[a[1:], 0 * a[1:] + z1], np.c_[a[:-1], 0 * a[1:] + z1]], 1)
            m.quads("dxb_stone", f, uv=uv, col=np.array([.60, .55, .47, .45]))


def props(G, K, PR):
    """Highway furniture on the kerbless roads, which wg_props leaves alone."""
    from wg_props import INFO, yaw_to
    r = np.random.default_rng(992)

    def add(asset, l, s, u, face, state=.75):
        p = l.at(s, u)
        z = float(np.interp(s, l.s, l.z))
        PR.items.append((asset, (float(p[0]), float(p[1]), z), yaw_to(face), [state, round(float(r.random()), 3), 0, round(float(r.beta(2, 4)), 3), 0, 0]))
    for l in G.links:
        if l.kind != "motorway" or l.length < 20:
            continue
        for s in np.arange(22 - (l.p[0][0] * 7 % 11), l.length, 46.0):
            h = l.heading(s)
            rt = np.array([h[1], -h[0]])
            for sd, e in ((1, l.ur), (-1, l.ul)):
                u = float(np.interp(s, l.s, e)) + sd * (.9 if not l.bridge else -.25)
                if sd < 0 and G.main.contains(Point(l.at(s, u - 1.5))):
                    continue
                if sd > 0 or l.name and "north" in l.name:
                    add("lamp_highway", l, s, u, -rt * sd)
        if l.bridge:
            continue
        n = INFO["wbeam"]
        w = n["max"][0] - n["min"][0]
        for s in np.arange(w, l.length - w, w):                  # guard rail outside, concrete barrier inside
            h = l.heading(s)
            rt = np.array([h[1], -h[0]])
            u = float(np.interp(s, l.s, l.ur)) + .35
            if G.car.distance(Point(l.at(s, u + .5))) > .3:
                add("wbeam", l, s, u, -rt)
        n = INFO["jersey"]
        w = n["max"][0] - n["min"][0]
        for s in np.arange(w, l.length - w, w):
            h = l.heading(s)
            rt = np.array([h[1], -h[0]])
            u = float(np.interp(s, l.s, l.ul)) - .5
            if G.car.distance(Point(l.at(s, u))) > .2:
                add("jersey", l, s, u, rt)
