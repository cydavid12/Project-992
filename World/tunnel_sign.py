"""Destination signs for the link tunnels: own stroke lettering, no fonts, no brands. numpy only. See TUNNEL_API.md.

A glyph is (advance, [polyline, ...]) on a cap height of 1. Every sign is written the way the place one is LEAVING would write it.
"""
import math
import numpy as np


def _arc(cx, cy, rx, ry, a0, a1, n=14):
    t = np.radians(np.linspace(a0, a1, n))
    return [(cx + rx * math.cos(q), cy + ry * math.sin(q)) for q in t]


W = .62
GLYPHS = {
    "A": (.72, [[(0, 0), (.36, 1), (.72, 0)], [(.13, .34), (.59, .34)]]),
    "B": (.60, [[(0, 0), (0, 1), (.32, 1)] + _arc(.32, .765, .24, .235, 90, -90) + [(0, .53)], [(.32, .53)] + _arc(.32, .265, .28, .265, 90, -90) + [(0, 0)]]),
    "C": (.66, [_arc(.36, .5, .36, .5, 42, 318, 24)]),
    "D": (.66, [[(0, 0), (0, 1), (.26, 1)] + _arc(.26, .5, .40, .5, 90, -90, 20) + [(0, 0)]]),
    "E": (.54, [[(.54, 1), (0, 1), (0, 0), (.54, 0)], [(0, .52), (.46, .52)]]),
    "F": (.52, [[(.52, 1), (0, 1), (0, 0)], [(0, .50), (.44, .50)]]),
    "H": (W, [[(0, 0), (0, 1)], [(W, 0), (W, 1)], [(0, .51), (W, .51)]]),
    "I": (.0, [[(0, 0), (0, 1)]]),
    "K": (.62, [[(0, 0), (0, 1)], [(.58, 1), (0, .40)], [(.20, .60), (.62, 0)]]),
    "L": (.50, [[(0, 1), (0, 0), (.50, 0)]]),
    "M": (.80, [[(0, 0), (0, 1), (.40, .28), (.80, 1), (.80, 0)]]),
    "N": (.66, [[(0, 0), (0, 1), (.66, 0), (.66, 1)]]),
    "O": (.76, [_arc(.38, .5, .38, .5, 0, 360, 32)]),
    "P": (.58, [[(0, 0), (0, 1), (.30, 1)] + _arc(.30, .73, .28, .27, 90, -90) + [(0, .46)]]),
    "R": (.62, [[(0, 0), (0, 1), (.30, 1)] + _arc(.30, .74, .28, .26, 90, -90) + [(0, .48)], [(.30, .48), (.62, 0)]]),
    "S": (.58, [_arc(.29, .745, .27, .255, 35, 270, 16) + _arc(.29, .245, .29, .245, 90, -145, 16)]),
    "T": (.64, [[(0, 1), (.64, 1)], [(.32, 1), (.32, 0)]]),
    "U": (W, [[(0, 1), (0, .31)] + _arc(.31, .31, .31, .31, 180, 360, 16) + [(W, 1)]]),
    "V": (.68, [[(0, 1), (.34, 0), (.68, 1)]]),
    "W": (.96, [[(0, 1), (.24, 0), (.48, .80), (.72, 0), (.96, 1)]]),
    "Y": (.68, [[(0, 1), (.34, .46), (.68, 1)], [(.34, .46), (.34, 0)]]),
    " ": (.22, []),
    # katakana: no-ku-ta-(long mark)-n
    "ノ": (.80, [[(.74, .96), (.60, .55), (.36, .22), (.04, .02)]]),
    "ク": (.84, [[(.32, 1), (.22, .72), (.02, .48)], [(.28, .82), (.78, .82), (.66, .44), (.44, .16), (.14, -.02)]]),
    "タ": (.84, [[(.32, 1), (.22, .72), (.02, .48)], [(.28, .82), (.78, .82), (.66, .44), (.44, .16), (.14, -.02)], [(.26, .56), (.60, .34)]]),
    "ー": (.84, [[(.06, .50), (.80, .50)]]),
    "ン": (.84, [[(.08, .86), (.32, .68)], [(.06, .06), (.38, .16), (.62, .38), (.80, .74)]]),
    # up arrow
    "^": (.60, [[(.30, 0), (.30, .96)], [(.02, .62), (.30, 1.0), (.58, .62)]]),
}
# "New York" in Arabic, drawn as one joined word from right to left (nun ya waw ya waw ra kaf); dots are separate strokes.
ARABIC_NEWYORK = (3.62, [
    [(3.58, .42), (3.55, .16), (3.40, .10), (3.12, .10), (3.09, .36), (3.06, .10), (2.78, .10)] + _arc(2.66, .22, .13, .13, -60, 250, 14)
    + [(2.70, .06), (2.62, -.16), (2.42, -.26)],
    [(2.26, .38), (2.22, .12), (2.12, .10), (1.92, .10)] + _arc(1.80, .22, .13, .13, -60, 250, 14) + [(1.84, .06), (1.76, -.16), (1.56, -.26)],
    [(1.36, .32), (1.38, .06), (1.24, -.16), (1.04, -.26)],
    [(.86, .98), (.84, .14), (.74, .08), (.16, .08), (.04, .18), (.04, .30)],
    [(.56, .62), (.40, .54), (.54, .44), (.36, .34)],
])
ARABIC_DOTS = [(3.57, .64), (3.17, -.12), (3.01, -.12), (2.30, -.12), (2.14, -.12)]

# next place -> how the place before it writes the name. style: plate colours and details.
SIGNS = {
    "tokyo": dict(rows=[("ノクターン", 1.0), ("NOCTURNE", .46)], plate="SignBlue", ink="SignWhite", weight=.115, arrow=True),
    "nocturne": dict(rows=[("NORWAY", 1.0)], plate="SignBlack", ink="SignCream", weight=.16, squeeze=.74, rivets=True),
    "norway": dict(rows=[("ISLAND", 1.0)], plate="SignYellow", ink="SignInk", weight=.135, arrow=True),
    "iceland": dict(rows=[("SVISSNESKU", .74), ("ALPARNIR", .74)], plate="SignYellow", ink="SignInk", weight=.125),
    "alps": dict(rows=[("AMALFI", 1.0)], plate="SignBlue", ink="SignWhite", weight=.125, arrow=True),
    "amalfi": dict(rows=[("ELISIO", 1.0)], plate="SignBlue", ink="SignWhite", weight=.12, squeeze=.86, arrow=True),
    "elysium": dict(rows=[("MIAMI", 1.0)], plate="SignWood", ink="SignGold", weight=.13, squeeze=1.08),
    "miami": dict(rows=[("DUBAI", 1.0)], plate="SignGreen", ink="SignWhite", weight=.14, arrow=True),
    "dubai": dict(rows=[("@NY", .95), ("NEW YORK", .66)], plate="SignGreen", ink="SignWhite", weight=.125),
    "newyork": dict(rows=[("TOKYO", 1.0), ("KEEP LEFT AHEAD", .42)], plate="SignGreen", ink="SignWhite", weight=.14),
}


def text_strokes(text, squeeze=1.0, track=.24):
    """(width, [polyline], [dot]) at cap height 1."""
    if text == "@NY":
        w, L = ARABIC_NEWYORK
        return w, [np.array(p, float) for p in L], [np.array(p) for p in ARABIC_DOTS]
    x, out = 0.0, []
    for i, ch in enumerate(text):
        w, L = GLYPHS[ch]
        out += [np.array(p, float) * [squeeze, 1] + [x, 0] for p in L]
        x += w * squeeze + (track if i < len(text) - 1 else 0)
    return x, out, []


def _ribbon(m, M, P, r, z, mat):
    """Polyline of radius r in the local XY plane at height z, with round joints and ends."""
    T = lambda q, dz: np.c_[q, np.full(len(q), dz)] @ M[:3, :3].T + M[:3, 3]
    t = np.linspace(0, 2 * np.pi, 13)[:-1]
    for i, (a, b) in enumerate(zip(P[:-1], P[1:])):
        d = b - a
        n = np.array([-d[1], d[0]]) / max(np.hypot(*d), 1e-9) * r
        q = np.stack([a - n, b - n, b + n, a + n])
        m.add(T(q, z + .00012 * (i % 3)), q, np.arange(4)[None], mat)
    keep = [0, len(P) - 1] + [i for i in range(1, len(P) - 1)
                              if np.dot(P[i] - P[i - 1], P[i + 1] - P[i]) < .97 * np.hypot(*(P[i] - P[i - 1])) * np.hypot(*(P[i + 1] - P[i]))]
    for i in keep:
        q = P[i] + r * np.c_[np.cos(t), np.sin(t)]
        m.add(T(q, z + .0005), q, np.arange(12)[None], mat)


def panel(m, M, place, cap=.34):
    """Plate, border, rows of lettering and brackets. M: +X right as read, +Y up, +Z to the reader, origin at the centre."""
    sg = SIGNS[place]
    rows = [(text_strokes(t, sg.get("squeeze", 1.0)), k * cap) for t, k in sg["rows"]]
    gap, pad = .42 * cap, .52 * cap
    ar = .95 * cap if sg.get("arrow") else 0.0
    w = max(r[0][0] * r[1] for r in rows) + 2 * pad + (ar + .4 * cap if ar else 0)
    drop = .30 * cap if rows[0][0][2] else 0.0
    h = sum(r[1] for r in rows) + gap * (len(rows) - 1) + 2 * pad + drop
    box = lambda x, y, z, s, mat, bv: m.box(M @ _shift(x, y, z), s, mat, bv)
    box(0, 0, -.020, (w, h, .040), sg["plate"], .006)
    box(0, 0, -.052, (w - .10, h - .08, .024), "Steel", .0)
    b = .012
    for x, y, s in ((0, h / 2 - .035, (w - .07, b)), (0, -h / 2 + .035, (w - .07, b)), (w / 2 - .035, 0, (b, h - .07 - b)), (-w / 2 + .035, 0, (b, h - .07 - b))):
        box(x, y, .0008, (*s, .0024), sg["ink"], 0)
    if sg.get("rivets"):
        for x in (-w / 2 + .07, w / 2 - .07):
            for y in (-h / 2 + .07, h / 2 - .07):
                m.cylinder((M @ [x, y, 0, 1])[:3], (M @ [x, y, .012, 1])[:3], .016, .010, "Steel", 10)
    x0 = (ar + .4 * cap) / 2 if ar else 0.0
    y = h / 2 - pad
    for (tw, L, dots), k in rows:
        y -= k
        o = np.array([x0 - tw * k / 2, y])
        r = sg["weight"] * k * .62
        for P in L:
            _ribbon(m, M, P * k + o, r, .0016, sg["ink"])
        for q in dots:
            _ribbon(m, M, np.stack([q - [.012, 0], q + [.012, 0]]) * k + o, r * 1.12, .0016, sg["ink"])
        y -= gap + (drop if dots else 0)
    if ar:
        for P in GLYPHS["^"][1]:
            _ribbon(m, M, (np.array(P) - [.3, .5]) * cap * 1.25 + [-w / 2 + pad + ar / 2 - .05, 0], .07 * cap, .0016, sg["ink"])
    return w, h


def _shift(x, y, z):
    M = np.eye(4)
    M[:3, 3] = x, y, z
    return M
