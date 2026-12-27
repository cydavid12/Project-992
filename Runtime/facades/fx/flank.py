"""The long side of a hotel that stands free at a street corner or a car park: what such walls have. A row of small barred windows, a steel service door under a lamp, vents and meters, a fire stair of steel, and the hotel's
name painted high up. Beside the drive such a side fills half the picture; it was a blank wall with two windows. Everything is drawn from the house's own numbers; no brand, no real name."""
import math
import numpy as np
from fx.mesh import lin
from fx.parts import dark, railing, rnd
from fx import neon as nn

STEEL = lin("#4a4b49"); GREY = lin("#a9aaa4"); DOORS = ["#5b6f73", "#7a4a3a", "#3f5a4c", "#8a8c88", "#2f4a68"]


def door(F, c, col, base=0.0):
    m, p = F.m, F.plan
    F.door(c - 0.5, c + 0.5, base + 2.15, 1, rev=0.14, col=col, glass=False, base=base); keep = m.lod; m.lod = (0, 1)
    F.eyebrow(c - 0.8, c + 0.8, base + 2.42, 0.55, 0.07); m.box("metal", p.P(c, base + 2.36, 0.12), (0.26, 0.1, 0.14), STEEL, p.yaw(c)); m.box("lamp", p.P(c, base + 2.3, 0.12), (0.2, 0.03, 0.1), lin("#ffe2b8"), p.yaw(c), uv2=(0.9, 0)); m.lod = keep


def bars(F, a, b, lo, hi):
    m, p = F.m, F.plan; keep = m.lod; m.lod = (0, 0); n = max(3, round((b - a) / 0.16))
    for i in range(1, n): s = a + (b - a) * i / n; m.slab(p, "metal", s - 0.009, s + 0.009, lo, hi, 0.0, 0.03, STEEL, "fe")
    m.lod = keep


def stair(F, a, w, floors, out=1.05):
    """Fire stair: a landing at every floor, flights between them, a ladder that ends above the heads. a: where it begins, w: its length, floors: heights of the landings."""
    m, p = F.m, F.plan; keep = m.lod; b = a + w
    for i, h in enumerate(floors):
        m.lod = (0, 2); m.slab(p, "metal", a, b, h - 0.06, h, 0.06, out, STEEL, "ftbe")
        railing(m, p, a, b, h, out - 0.03, STEEL, 1.0, 3, 0.018)
        m.lod = (0, 1)
        for s in (a + 0.05, b - 0.05):
            m.tube("metal", [p.P(s, h - 0.06, out - 0.08), p.P(s, h - 0.85, 0.02)], 0.025, STEEL, 5); m.tube("metal", [p.P(s, h + 1.0, 0.0), p.P(s, h + 1.0, out - 0.03)], 0.018, STEEL, 5)
        if i:
            lo = floors[i - 1]; x0, x1 = (a + 0.35, b - 0.8) if i % 2 else (b - 0.35, a + 0.8); m.lod = (0, 2); n = max(6, round((h - lo) / 0.24))
            for d in (0.3, 0.9): q0, q1 = p.P(x0, lo, d), p.P(x1, h, d); m.tube("metal", [q0, q1], 0.032, STEEL, 4); m.lod = (0, 1); m.tube("metal", [q0 + (0, 0.9, 0), q1 + (0, 0.9, 0)], 0.016, STEEL, 4); m.lod = (0, 2)
            m.lod = (0, 1)
            for k in range(1, n): t = k / n; s = x0 + (x1 - x0) * t; m.slab(p, "metal", s - 0.11, s + 0.11, lo + (h - lo) * t - 0.02, lo + (h - lo) * t, 0.3, 0.9, STEEL, "ftb")
    m.lod = (0, 1); h = floors[0]; s = a + 0.45
    for d in (-0.2, 0.2): m.tube("metal", [p.P(s + d, 2.7, out + 0.05), p.P(s + d, h + 0.95, out + 0.05)], 0.02, STEEL, 5)
    for k in range(int((h - 2.7) / 0.3) + 1): m.tube("metal", [p.P(s - 0.2, 2.8 + k * 0.3, out + 0.05), p.P(s + 0.2, 2.8 + k * 0.3, out + 0.05)], 0.013, STEEL, 4)
    m.lod = keep


def flank(F, S, P, fe, sgn, L, n, g, fh, top, par, taken=()):
    """fe: where the side meets the street front, sgn: the way it runs from there, L: its length, n storeys, g and fh heights of the ground floor and of a storey. taken: places (metres from the front) of the windows above."""
    m, p = F.m, F.plan; r = rnd(S.key, "flank", sgn); at = lambda x: fe + sgn * x; keep = m.lod
    col = lin(r.choice(DOORS)); gd = 0.30 * L if r.random() < 0.5 else 0.62 * L; k = max(2, round((L - 5.0) / 3.4)); xs = [3.0 + (L - 5.0) * i / (k - 1) for i in range(k)]; lo = 1.35; hi = min(2.45, g - 0.6)
    i0 = int(np.argmin([abs(x - gd) for x in xs])); gd = xs[i0]
    for i, x in enumerate(xs):
        c = at(x)
        if i == i0: door(F, c, col)
        elif (i + i0) % 4 == 2:      # louvre of the kitchen, with its duct beside it
            F.holes.append(dict(a=c - 0.7, b=c + 0.7, lo=0.95, hi=hi, rev=0.12)); m.strip(p, "metal", (c - 0.7, 0.95, -0.1), (c + 0.7, 0.95, -0.1), (c - 0.7, hi, -0.1), (c + 0.7, hi, -0.1), dark(GREY, 0.35), (0, 0, 1)); m.lod = (0, 1)
            for q in range(9): h = 1.0 + (hi - 1.05) * q / 9; m.slab(p, "metal", c - 0.7, c + 0.7, h, h + 0.05, -0.09, -0.01, GREY, "ftb")
            m.lod = keep
        else: F.win(c - 0.75, c + 0.75, lo, hi, cols=2, bars=1, kind=1.0 if i % 2 else 0.0, sill=True, ac=False, open_=False, simple=x > 22); bars(F, c - 0.75, c + 0.75, lo, hi)
    m.lod = (0, 1)
    for q in range(3): c = at(gd + 1.35 + q * 0.42); m.box("metal", p.P(c, 1.45, 0.09), (0.32, 0.5, 0.18), dark(GREY, 0.9 - 0.06 * q), p.yaw(c)); m.tube("metal", [p.P(c, 1.7, 0.08), p.P(c, g - 0.3, 0.08)], 0.016, GREY, 5)
    m.tube("metal", [p.P(at(1.6), g - 0.28, 0.07), p.P(at(L - 1.0), g - 0.28, 0.07)], 0.022, dark(GREY, 0.8), 5); m.lod = keep
    F.band(*sorted((at(0.0), at(L))), g - 0.12, 0.14, 0.05)      # the floor line goes on round the corner
    if n >= 2 and L > 13:
        w = 3.0; free = [x for x in np.arange(6.0, L - 4.5, 0.25)]; x = min(free, key=lambda x: abs(x - L * 0.72)); a = min(at(x), at(x + w)); stair(F, a, w, [g + fh * i for i in range(n - 1)] )
    if n >= 3 and L > 16 or n == 2 and top > 6.4 and L > 16:      # the name, painted by hand on the wall between the last windows and the parapet
        cap = min(0.62, (par - top) * 0.62); h = top + (par - top) * 0.45
        if cap > 0.3 and P.get("name"): nn.lettering(m, S.signs, P["name"], p.P(at(L * 0.38), h, 0.0), p.V(at(L * 0.38), (1, 0, 0)), np.array([0, 1.0, 0]), cap * 1.35, dark(lin(P.get("accent", "#6b7f86")), 0.75), neon=False, font=P.get("font", "Limelight-Regular"), px=56, spacing=6)
    m.lod = keep
