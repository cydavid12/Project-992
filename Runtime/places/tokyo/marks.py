"""Road paint that only Japan has: 止まれ before stop lines, orange speed numbers in the lanes, diamonds before crossings without signals. Letters are outlines of Noto Sans JP, stretched for the driver."""
import os

import numpy as np
from shapely import affinity
from shapely.geometry import Polygon
from shapely.ops import unary_union

FONT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "cache", "tokyo", "font", "NotoSansJP.ttf")
_g = {}


def glyph(ch):
    """Outline in a cell 1 wide and 1 high, centred."""
    if ch not in _g:
        from fontTools.pens.recordingPen import DecomposingRecordingPen
        from fontTools.ttLib import TTFont
        from fontTools.varLib.instancer import instantiateVariableFont
        if "font" not in _g:
            _g["font"] = instantiateVariableFont(TTFont(FONT), {"wght": 700})
        f = _g["font"]
        s = f.getGlyphSet()
        p = DecomposingRecordingPen(s)
        s[f.getBestCmap()[ord(ch)]].draw(p)
        rings, q = [], []
        for op, a in p.value:
            if op == "moveTo":
                q = [a[0]]
            elif op == "lineTo":
                q.append(a[0])
            elif op == "qCurveTo":
                pts = list(a)
                on = [q[-1]]
                for i, c in enumerate(pts[:-1]):
                    e = pts[-1] if i == len(pts) - 2 else ((c[0] + pts[i + 1][0]) / 2, (c[1] + pts[i + 1][1]) / 2)
                    o = on[-1]
                    q += [tuple((1 - t) ** 2 * np.array(o) + 2 * t * (1 - t) * np.array(c) + t * t * np.array(e)) for t in (.34, .67, 1)]
                    on.append(e)
            elif op == "curveTo":
                o, b, c, e = q[-1], *a
                q += [tuple((1 - t) ** 3 * np.array(o) + 3 * t * (1 - t) ** 2 * np.array(b) + 3 * t * t * (1 - t) * np.array(c) + t ** 3 * np.array(e)) for t in (.25, .5, .75, 1)]
            elif op in ("closePath", "endPath") and len(q) > 2:
                rings.append(Polygon(q))
        solid = lambda sg: unary_union([r.buffer(0) for r in rings if np.sign(area(r)) == sg])
        sg = np.sign(max((area(r) for r in rings), key=abs))
        g = solid(sg).difference(solid(-sg))
        x0, y0, x1, y1 = g.bounds
        g = affinity.translate(g, -(x0 + x1) / 2, -(y0 + y1) / 2)
        _g[ch] = affinity.scale(g, 1 / 880, 1 / 880, origin=(0, 0)).simplify(.006)
    return _g[ch]


def area(r):
    x, y = np.asarray(r.exterior.coords).T
    return float(np.dot(x[:-1], y[1:]) - np.dot(x[1:], y[:-1])) / 2


def lay(l, s, u, d, g, w, h):
    """Glyph on the road at s, u, read by traffic in direction d; w wide, h long."""
    o, t = l.at(s, u), l.heading(s) * d
    r = np.array([t[1], -t[0]])
    return affinity.affine_transform(g, [r[0] * w, t[0] * h, r[1] * w, t[1] * h, o[0], o[1]])


def extra(G, R, arm, W, Y):
    O = (.80, .36, .03)
    rhomb = Polygon([(0, .5), (.5, 0), (0, -.5), (-.5, 0)]).difference(Polygon([(0, .36), (.33, 0), (0, -.36), (-.33, 0)]))
    for (lid, e), (a, j) in arm.items():
        l = G.link(lid)
        if not a["incoming"] or l.kind == "service" or l.bridge:
            continue
        pf, d = l.prof[-1 if e else 0], 1 if e else -1
        us = [(-u if pf[3] else u, w) for u, w, dr in pf[2]["lanes"] if (-dr if pf[3] else dr) == d]
        if a["control"] == "stop" and l.length > 16:
            for u, w in us:
                for i, ch in enumerate("れま止"):                       # the driver meets れ last: written upwards from the line
                    s = a["s_edge"] - d * ((8.0 if a["crossing"] else 3.6) + 2.2 * (2 - i))
                    if 1.5 < s < l.length - 1.5:
                        R.append((lay(l, s, u, d, glyph(ch), min(1.5, w * .6), 1.7), W, .2, l))
        elif a["control"] == "signal" and l.length > 90 and l.kind in ("trunk", "primary", "secondary", "tertiary"):
            n = "50" if len(us) > 2 else "40"
            for u, w in us:
                for i, ch in enumerate(n):
                    R.append((lay(l, a["s_edge"] - d * 62, u + (i - .5) * .95 * d, d, glyph(ch), .95, 4.2), O, .25, l))
    for l, s, w in G.cross:                                            # crossings away from signals announce themselves
        if any(jn["signal"] and jn["area"].distance(l.poly) < 1 for jn in G.juncs) or l.length < 70:
            continue
        for s0, s1, p, rev in l.prof:
            for u, wd, dr in p["lanes"]:
                u, dr = (-u, -dr) if rev else (u, dr)
                for back in (30, 45):
                    q = s - dr * back
                    if dr and max(3, s0) < q < min(l.length - 3, s1):
                        R.append((lay(l, q, u, dr, rhomb, 1.5, 5.0), W, .2, l))
