"""Kit pieces for World/buildings.py (owner w25). No Blender import.

Every piece is f(m, lod, **params) filling a Mesh in the part frame (see buildings_mesh). lod: 0 near, 1 mid, 2 far.
Material strings are resolved in buildings_mat. Pieces that emit light return [light dicts] in the part frame.
"""
import inspect
import math
import random

import numpy as np

from buildings_mesh import Mesh, height_at, offset_poly, outline, rect

PARTS = {}
LIT = {"window", "shopfront", "door"}          # pieces whose panes follow the lit timetable


def part(fn):
    PARTS[fn.__name__] = fn
    return fn


def accepts(name, key):
    return key in inspect.signature(PARTS[name]).parameters


def _bv(lod, b):
    return b if lod == 0 else 0.0


# ---------------------------------------------------------------- openings
@part
def window(m, lod, w=1.0, h=1.6, kind="sash", wall="brick_red", frame="frame_white", reveal=0.16, sill=True,
           head="none", trim="trim_stone", room=(3.6, 2.8, 4.5), sill_h=0.85, shutters=False, cols=None, rows=None, pane="pane", swing=None, stained=True):
    """Origin at the bottom centre of a w x h rectangular opening cut in the wall."""
    shape = {"arched": "arched", "pointed": "pointed", "segmental": "segmental"}.get(kind, "rect")
    if kind == "shuttered":
        shutters = True
    pts = outline(shape, w, h, 14 if lod == 0 else 8)
    if shape != "rect":                                   # wall infill between the curve and the square opening
        for (x0, z0), (x1, z1) in zip(pts[1:], pts[2:]):
            if abs(x1 - x0) > 1e-6:
                m.wall_poly([(x1, z1), (x0, z0), (x0, h), (x1, h)], 0, wall)
    d = reveal if lod < 2 else min(reveal, 0.12)
    m.reveal(pts, 0, d + (0.06 if lod < 2 else 0), wall)
    org = (-room[0] / 2, -sill_h)
    if lod == 2:
        m.pane(m.ring(pts, 0.07, d, d + 0.01, frame), d + 0.01, room, org, pane)
    else:
        t = 0.055 if kind != "steel" else 0.04
        inner = m.ring(pts, t, d, d + 0.05, frame)
        py = d + 0.05
        m.pane(inner, py, room, org, pane)
        iw, x0 = inner[1][0], inner[0][0]
        z0, zt = inner[0][1], max(z for _, z in inner)
        dc = {"steel": max(2, round(w / 0.42)), "casement": 2, "shuttered": 2, "arched": 2, "pointed": 2}.get(kind, 1)
        dr = {"steel": max(2, round(h / 0.5)), "casement": 1, "shuttered": 3, "arched": 3, "pointed": 3}.get(kind, 1)
        c, r = cols or dc, rows or dr
        bw = 0.028 if kind == "steel" else 0.04
        bar = lambda *a: m.box(*a, frame, _bv(lod, 0.004), skip=("+y",))
        for i in range(1, c):
            x = x0 + (iw - x0) * i / c
            wide = 0.035 if kind in ("casement", "shuttered") and i * 2 == c else 0
            bar(x - bw / 2 - wide, x + bw / 2 + wide, py - 0.03, py + 0.002, z0, height_at(inner, x))
        for i in range(1, r):
            z = z0 + (zt - z0) * i / r
            xs = [p[0] for p in inner]
            half = iw
            if shape != "rect":                           # shorten bars that run into the curve
                xs = np.linspace(0, iw, 25)
                half = max((x for x in xs if height_at(inner, x) >= z), default=0)
            if half > 0.05:
                bar(-half, half, py - 0.026, py + 0.002, z - bw / 2, z + bw / 2)
        if kind == "sash" and r < 2:                      # upper sash stands forward of the lower one
            zm = (z0 + zt) / 2
            m.box(x0, iw, py - 0.045, py + 0.002, zm - 0.022, zm + 0.022, frame, _bv(lod, 0.004), skip=("+y",))
            for x in (x0, iw - 0.035):
                m.box(x, x + 0.035, py - 0.045, py + 0.002, zm, zt, frame, _bv(lod, 0.004), skip=("+y",))
            m.box(x0, iw, py - 0.045, py + 0.002, zt - 0.035, zt, frame, _bv(lod, 0.004), skip=("+y",))
    if sill:
        e = 0.08 if lod < 2 else 0.05
        m.box(-w / 2 - e, w / 2 + e, -0.055, d, -0.075, 0.0, trim, _bv(lod, 0.008), skip=("+y",))
        if lod == 0 and sill == "bracket":
            for x in (-w / 2 + 0.05, w / 2 - 0.05):
                m.box(x - 0.05, x + 0.05, -0.045, 0.0, -0.2, -0.075, trim, 0.012, skip=("+y",))
    _head(m, lod, head, w, h, pts, trim)
    if stained and sill and lod < 2 and reveal < .5:           # rain carries dirt over the sill and down the wall
        x, L, q = w / 2 + .07, 1.0, w + .14
        m.wall_poly([(-x, -.075 - L), (x, -.075 - L), (x, -.075), (-x, -.075)], -.004, "stain_rust" if kind == "steel" else "stain", tuv=[(0, 1, q), (q, 1, q), (q, 0, q), (0, 0, q)])
    if shutters and lod < 2 and swing:                         # leaves turned about their hinges: 0 flat on the wall, 180 shut
        for s, a in zip((-1, 1), swing):
            t = Mesh()
            _shutter(t, lod, 0.0, w / 2 - .01, 0.0, h)
            a = math.radians(a)
            m.merge(t, (s * (w / 2 + .01), -.062 if s < 0 else 0.0, 0), -a if s > 0 else a - math.pi)
            for z in (.18 * h, .82 * h):
                m.box(s * w / 2 - .03, s * w / 2 + .05, -.045, 0, z - .02, z + .02, "metal_dark")
    elif shutters and lod < 2:
        lw = w / 2
        for s in (-1, 1):
            a = s * (w / 2 + 0.02)
            _shutter(m, lod, min(a, a + s * lw), max(a, a + s * lw), 0.0, h)
    elif shutters:
        for s in (-1, 1):
            m.box(s * (w / 2 + 0.02), s * (w + 0.02), -0.04, 0, 0, h, "accent_paint", skip=("+y",))


def _head(m, lod, head, w, h, pts, trim):
    b = _bv(lod, 0.01)
    if head == "none" or (lod == 2 and head != "pediment"):
        return
    a = w / 2
    if head in ("flat", "pediment", "hood"):
        m.box(-a - 0.1, a + 0.1, -0.04, 0, h, h + 0.2, trim, b, skip=("+y",))
    if head == "hood":
        m.box(-a - 0.16, a + 0.16, -0.15, 0, h + 0.2, h + 0.28, trim, b, skip=("+y",))
        for x in (-a - 0.06, a + 0.06):
            m.box(x - 0.05, x + 0.05, -0.12, 0, h - 0.02, h + 0.2, trim, b, skip=("+y",))
    if head == "pediment":
        m.box(-a - 0.18, a + 0.18, -0.14, 0, h + 0.2, h + 0.27, trim, b, skip=("+y",))
        r, e = 0.2 * w + 0.1, a + 0.18
        for s in (-1, 1):
            m.beam((s * e, -0.07, h + 0.3), (0, -0.07, h + 0.3 + r), 0.14, 0.07, trim)
        m.wall_poly([(-e, h + 0.27), (e, h + 0.27), (0, h + 0.3 + r)], -0.03, trim)
    if head == "keystone":                                # voussoirs following the opening curve
        top = [p for p in pts if p[1] > 1e-6]
        out = [q for p, q in zip(pts, offset_poly(pts, 0.22)) if p[1] > 1e-6]
        for i in range(len(top) - 1):
            p, q = top[i], top[i + 1]
            o, r = out[i], out[i + 1]
            m.hexa([(p[0], 0, p[1]), (q[0], 0, q[1]), (r[0], 0, r[1]), (o[0], 0, o[1])]
                   + [(p[0], -0.03, p[1]), (q[0], -0.03, q[1]), (r[0], -0.03, r[1]), (o[0], -0.03, o[1])], trim)
        m.hexa([(-0.08, 0, h - 0.02), (0.08, 0, h - 0.02), (0.13, 0, h + 0.32), (-0.13, 0, h + 0.32)]
               + [(-0.08, -0.08, h - 0.02), (0.08, -0.08, h - 0.02), (0.13, -0.08, h + 0.32), (-0.13, -0.08, h + 0.32)], trim)


def _shutter(m, lod, x0, x1, z0, z1, mat="accent_paint"):
    s = 0.055
    y0, y1 = -0.05, -0.012
    if lod:
        m.box(x0, x1, y0, 0, z0, z1, mat, skip=("+y",))
        return
    for a, b in ((x0, x0 + s), (x1 - s, x1)):
        m.box(a, b, y0, y1, z0, z1, mat, 0.004)
    mid = (z0 + z1) / 2
    for z in (z0, mid - s / 2, z1 - s):
        m.box(x0 + s, x1 - s, y0, y1, z, z + s, mat, 0.004)
    m.wall_poly([(x0 + s, z0), (x1 - s, z0), (x1 - s, z1), (x0 + s, z1)], y1, mat)
    for a, b in ((z0 + s, mid - s / 2), (mid + s / 2, z1 - s)):
        n = max(1, int((b - a) / 0.06))
        for i in range(n):
            z = a + (b - a) * (i + 0.5) / n
            m.hexa([(x0 + s, y0 + 0.004, z - 0.022), (x1 - s, y0 + 0.004, z - 0.022), (x1 - s, y0 + 0.01, z - 0.026), (x0 + s, y0 + 0.01, z - 0.026),
                    (x0 + s, y1 - 0.006, z + 0.026), (x1 - s, y1 - 0.006, z + 0.026), (x1 - s, y1, z + 0.022), (x0 + s, y1, z + 0.022)], mat)


@part
def door(m, lod, w=1.0, h=2.5, wall="brick_red", frame="frame_white", leaf="accent_paint", reveal=0.22, glazed=True,
         transom=True, head="none", trim="trim_stone", kind="rect", step=0.0, double=False):
    pts = outline(kind, w, h, 12)
    if kind != "rect":
        for (x0, z0), (x1, z1) in zip(pts[1:], pts[2:]):
            if abs(x1 - x0) > 1e-6:
                m.wall_poly([(x1, z1), (x0, z0), (x0, h), (x1, h)], 0, wall)
    m.reveal(pts, 0, reveal + 0.06, wall)
    _head(m, lod, head, w, h, pts, trim)
    inner = m.ring(pts, 0.07, reveal, reveal + 0.05, frame)
    y, a = reveal + 0.05, inner[1][0]
    dh = min(2.1, h - 0.12) if transom or kind != "rect" else h - 0.07
    m.pane([p for p in inner if p[1] > dh] + [(-a, dh), (a, dh)] if h - dh > 0.15 else [(-a, dh - 0.01), (a, dh - 0.01), (a, dh), (-a, dh)],
           y, (2.4, 2.8, 4.0), (-1.2, 0))
    m.box(-a, a, y - 0.03, y + 0.01, dh - 0.03, dh + 0.03, frame, _bv(lod, 0.004))
    leaves = [(-a, 0.0), (0.0, a)] if double else [(-a, a)]
    for x0, x1 in leaves:
        s = 0.11
        lo, hi = (0.95, dh - 0.16) if glazed else (0.2, dh - 0.16)
        m.box(x0, x1, y, y + 0.03, 0.02, dh, leaf, skip=("+y",))
        for q in (x0, x1 - s):
            m.box(q, q + s, y - 0.02, y, 0.02, dh, leaf, _bv(lod, 0.006))
        for z0, z1 in ((0.02, 0.22), (0.82, 0.95), (dh - 0.14, dh)):
            m.box(x0 + s, x1 - s, y - 0.02, y, z0, z1, leaf, _bv(lod, 0.006))
        if glazed:
            m.pane([(x0 + s, lo), (x1 - s, lo), (x1 - s, hi), (x0 + s, hi)], y - 0.002, (2.4, 2.8, 4.0), (-1.2, 0))
        m.box(x1 - s + 0.03, x1 - s + 0.06, y - 0.07, y - 0.02, 0.98, 1.14, "metal_bronze", _bv(lod, 0.008))
    m.box(-w / 2, w / 2, -0.02, reveal + 0.06, -0.03, 0.02, trim, _bv(lod, 0.01))


@part
def shopfront(m, lod, w=5.0, h=3.4, wall="brick_red", frame="frame_dark", riser=0.45, fascia=0.65, awning_d=0.0, sign="shop_paint", lamps=True, trade="deli", seed=0):
    """Shop opening: stall riser, plate glass over a dressed window, recessed doorway, transom lights, fascia with lamps, shutter box."""
    from buildings_shops import TRADES, display, paint
    k = random.Random(f"front{seed}{trade}{w}")
    top, y, room = h - fascia, 0.12, (max(w, 4.0), h, 7.0)
    if trade in ("cafe", "eat", "fashion", "laundry") and riser > .3:
        riser = .3
    org = (-room[0] / 2, 0)
    cell = TRADES[trade][0]
    b = _bv(lod, 0.01)
    m.reveal(outline("rect", w, h), 0, y + 0.05, wall)
    m.box(-w / 2, w / 2, -0.10, y, top + 0.06, h - 0.05, sign, b)
    m.box(-w / 2 - 0.05, w / 2 + 0.05, -0.2, y, h - 0.05, h + 0.06, "trim_paint" if seed % 3 else sign, b)
    m.box(-w / 2, w / 2, -0.13, y, top, top + 0.06, "trim_paint" if seed % 3 else "metal_dark", b)
    if lod < 2:
        if seed % 4 == 0:                                     # raised panel mould
            m.ring([(-w / 2 + .12, top + .14), (w / 2 - .12, top + .14), (w / 2 - .12, h - .13), (-w / 2 + .12, h - .13)], .03, -.115, -.10, "metal_bronze")
        if seed % 4 == 1:                                     # roller shutter housing, dented and dirty
            m.box(-w / 2 + .02, w / 2 - .02, -.30, -.1, top + .03, top + .27, "metal_galv", b)
        m.wall_poly([(-w / 2, top + .06), (w / 2, top + .06), (w / 2, h - .05), (-w / 2, h - .05)], -.104, "stain", tuv=[(0, 1, w), (w, 1, w), (w, 0, w), (0, 0, w)])
        for x in (-w / 2 + .07, w / 2 - .07):                 # pilasters
            m.box(x - .09, x + .09, -.08, y, 0, top, sign, b)
            m.box(x - .11, x + .11, -.10, y, 0, .28, "trim_stone", b)
    dw, inset = 1.0, 0.9 if lod < 2 else 0.0
    dx = (0.0 if seed % 3 else (w / 4 if seed % 2 else -w / 4)) if w > 4.4 else (w / 2 - 0.85) * (1 if seed % 2 else -1)
    parts = (-w / 2 + 0.16, dx - dw / 2 - 0.12), (dx + dw / 2 + 0.12, w / 2 - 0.16)
    zt = top - 0.5
    deep = .92
    for x0, x1 in parts:
        if x1 - x0 < 0.3:
            continue
        m.box(x0, x1, y - 0.06, y + 0.08, 0, riser, sign, b)
        if lod < 2 and riser > .32:
            m.ring([(x0 + .08, .08), (x1 - .08, .08), (x1 - .08, riser - .06), (x0 + .08, riser - .06)], .025, y - .08, y - .06, sign)
        m.box(x0 - 0.02, x1 + 0.02, y - 0.1, y + 0.08, riser, riser + 0.05, frame, b)
        n = max(1, round((x1 - x0) / 1.9))
        for i in range(n):
            a, c = x0 + (x1 - x0) * i / n, x0 + (x1 - x0) * (i + 1) / n
            for z0, z1 in ((riser + 0.05, zt), (zt, top)):
                q = m.ring([(a, z0), (c, z0), (c, z1), (a, z1)], 0.032, y - 0.02, y + 0.03, frame)
                if lod == 0:
                    m.wall_poly(q, y + .03, "glass_shop")
                else:
                    m.pane(q, y + 0.03, room, org, "pane_shop", cell)
        if lod == 0:                                          # real goods in the first metre, painted room behind
            yb = y + deep
            side = k.choice([(.46, .43, .37), (.30, .25, .19), (.10, .11, .12), (.34, .14, .09), (.16, .24, .22)])
            paint(m, side, lambda t: (t.add([(x0, y + .04, 0), (x0, yb, 0), (x0, yb, top), (x0, y + .04, top)], [(0, 1, 2, 3)], "stock"), t.add([(x1, y + .04, 0), (x1, yb, 0), (x1, yb, top), (x1, y + .04, top)], [(3, 2, 1, 0)], "stock"),
                                      t.add([(x0, y + .04, top), (x1, y + .04, top), (x1, yb, top), (x0, yb, top)], [(0, 1, 2, 3)], "stock")))
            m.pane([(x0, riser * .2), (x1, riser * .2), (x1, top), (x0, top)], yb, (room[0], room[1], 6.0), org, "pane_back", cell)
            display(m, trade, x0 + .02, x1 - .02, y + .07, yb - .02, riser + .05, top - .02, seed)
            for x in np.arange(x0 + .4, x1 - .1, .8):         # track spots
                m.lathe([(.02, top - .02), (.045, top - .16), (0, top - .16)][::-1], "metal_dark", 8, (x, y + .25, 0))
                m.cyl(x, y + .25, top - .168, top - .163, .036, "lamp_warm", 8)
    x0, x1 = dx - dw / 2 - 0.12, dx + dw / 2 + 0.12          # recessed porch
    for xs, s in ((x0, 1), (x1, -1)):
        m.box(xs, xs + 0.05 * s, y - 0.02, y + inset + 0.05, 0, top, frame, b)
    if inset:
        m.box(x0, x1, y, y + inset, top - 0.03, top, "trim_paint")
        m.box(x0, x1, y, y + inset, -0.02, 0.012, "tile_dark")
        m.cyl(dx, y + inset * .5, top - .05, top - .03, .07, "lamp_warm", 10)
    yd = y + inset
    q = m.ring([(x0 + 0.05, 0.02), (x1 - 0.05, 0.02), (x1 - 0.05, 2.25), (x0 + 0.05, 2.25)], 0.09, yd, yd + 0.04, frame)
    m.pane(q, yd + 0.04, room, org, "pane_shop", cell)
    if lod < 2:
        m.box(x0 + .14, x1 - .14, yd - .01, yd + .04, .1, .34, frame, b)
        from buildings_shops import tile
        tile(m, dx - .30, dx - .10, yd + .035, 1.25, 1.53, 2 if seed % 2 else 9)
    q = m.ring([(x0 + 0.05, 2.25), (x1 - 0.05, 2.25), (x1 - 0.05, top), (x0 + 0.05, top)], 0.04, yd, yd + 0.04, frame)
    m.pane(q, yd + 0.04, room, org, "pane_shop", cell)
    m.tube([(x1 - 0.22, yd - 0.06, 0.8), (x1 - 0.22, yd - 0.06, 1.5)], 0.013, "metal_bronze", 8 if lod == 0 else 5)
    out = [dict(pos=(0, -0.7, top * 0.6), dir=(0, -0.8, -0.6), color=(1.0, 0.72, 0.45), watts=60 * w / 5, size=w * 0.8, kind="shop_spill")]
    if lamps and lod < 2 and seed % 4 != 1:
        n = max(2, round(w / (1.6 if seed % 2 else 2.2)))
        for i in range(n):
            x = -w / 2 + w * (i + 0.5) / n
            m.tube([(x, -0.1, h - 0.12), (x, -0.32, h - 0.02), (x, -0.45, h - 0.1)], 0.012, "metal_dark", 6)
            m.lathe([(0.02, 0.0), (0.055, -0.1), (0, -0.1)][::-1], "metal_dark", 10, (x, -0.45, h - 0.08))
            m.cyl(x, -0.45, h - 0.185, h - 0.18, 0.045, "lamp_warm", 10)
        out.append(dict(pos=(0, -0.45, h - 0.2), dir=(0, 0.2, -1), color=(1.0, 0.66, 0.36), watts=8 * n, size=w * 0.8, kind="fascia"))
    if awning_d:
        awning(m, lod, w=w - 0.1, d=awning_d, z=top + 0.02, stripes=seed % 3 == 0)
    return out


@part
def garage_door(m, lod, w=3.4, h=3.6, wall="brick_red", kind="roller", reveal=0.2, leaf="metal_painted"):
    m.reveal(outline("rect", w, h), 0, reveal + 0.02, wall)
    if kind == "roller" and lod < 2:
        n = int(h / 0.095)
        prof = []
        for i in range(n):
            z = h * i / n
            prof += [(-reveal, z), (-reveal + 0.012, z + 0.02), (-reveal + 0.012, z + 0.065), (-reveal, z + 0.085)]
        m.sweep([(-w / 2, 0), (w / 2, 0)], prof + [(-reveal, h)], leaf, closed=False, caps=False)
    else:
        m.wall_poly(outline("rect", w, h), reveal, leaf)
        for i in range(1, max(2, round(h / 0.6))) if lod < 2 else ():
            z = h * i / max(2, round(h / 0.6))
            m.box(-w / 2, w / 2, reveal - 0.015, reveal, z - 0.02, z + 0.02, leaf, 0.004, skip=("+y",))
    for x in (-w / 2, w / 2 - 0.07):
        m.box(x, x + 0.07, reveal - 0.05, reveal, 0, h, "metal_dark", _bv(lod, 0.005))
    if lod < 2:
        for x in (-w / 2 - 0.16, w / 2 + 0.16):
            m.cyl(x, -0.14, 0, 0.95, 0.075, "paint_hazard", 14)


# ---------------------------------------------------------------- facade attachments
def _rail(m, lod, pts, z, h, kind):
    """Railing along an XY polyline."""
    pts = [np.array(p, float) for p in pts]
    for p, q in zip(pts, pts[1:]):
        ln = float(np.linalg.norm(q - p))
        d = (q - p) / ln
        at = lambda t, zz: (*(p + d * t), zz)
        if kind == "solid":
            m.beam(at(0, z + h / 2), at(ln, z + h / 2), 0.1, h, "wall_tint")
            m.beam(at(0, z + h), at(ln, z + h), 0.16, 0.05, "trim_paint")
            continue
        if kind == "glass":
            m.beam(at(0.02, z + h / 2), at(ln - 0.02, z + h / 2), 0.014, h - 0.1, "glass_rail")
            m.beam(at(0, z + h), at(ln, z + h), 0.05, 0.03, "metal_galv")
            m.beam(at(0, z + 0.04), at(ln, z + 0.04), 0.05, 0.08, "metal_galv")
            continue
        if kind == "timber":
            m.beam(at(0, z + h), at(ln, z + h), 0.12, 0.06, "timber_dark")
            m.beam(at(0, z + 0.12), at(ln, z + 0.12), 0.06, 0.08, "timber_dark")
            n = max(1, round(ln / (0.16 if lod == 0 else 0.4)))
            for i in range(n):                             # sawn board balusters with a waist
                t0, t1 = ln * i / n + 0.012, ln * (i + 1) / n - 0.012
                mid, w = (t0 + t1) / 2, (t1 - t0) / 2
                for za, zb, wa, wb in ((0.16, 0.42, 1, 0.45), (0.42, 0.55, 0.45, 0.9), (0.55, h - 0.03, 0.9, 0.9)) if lod == 0 else ((0.16, h - 0.03, 0.9, 0.9),):
                    s = np.array([-d[1], d[0]]) * 0.012
                    pt = lambda t, zz, k: (*(p + d * t + s * k), z + zz)
                    m.hexa([pt(mid - w * wa, za, -1), pt(mid + w * wa, za, -1), pt(mid + w * wa, za, 1), pt(mid - w * wa, za, 1),
                            pt(mid - w * wb, zb, -1), pt(mid + w * wb, zb, -1), pt(mid + w * wb, zb, 1), pt(mid - w * wb, zb, 1)], "timber_dark")
            continue
        m.beam(at(0, z + h), at(ln, z + h), 0.045, 0.02, "metal_dark")
        m.beam(at(0, z + 0.1), at(ln, z + 0.1), 0.035, 0.012, "metal_dark")
        if lod == 0:
            m.beam(at(0, z + h - 0.12), at(ln, z + h - 0.12), 0.03, 0.01, "metal_dark")
        n = max(1, round(ln / (0.115 if lod == 0 else 0.3)))
        for i in range(n + 1):
            r = 0.016 if i in (0, n) else 0.008
            m.beam(at(ln * i / n, z + 0.0 if i in (0, n) else z + 0.1), at(ln * i / n, z + h), r * 2, r * 2, "metal_dark", up=(d[1], -d[0], 0))


@part
def balcony(m, lod, w=2.4, d=1.0, rail="iron", h=1.05, slab=0.14, brackets=True, wall="stucco"):
    """Floor top at z=0; stands off the wall by d."""
    mat = "timber_dark" if rail == "timber" else "trim_stone" if rail == "iron" else "trim_paint"
    m.box(-w / 2, w / 2, -d, 0, -slab, 0, mat, _bv(lod, 0.012), skip=("+y",))
    e = 0.06
    _rail(m, lod, [(-w / 2 + e, 0), (-w / 2 + e, -d + e), (w / 2 - e, -d + e), (w / 2 - e, 0)], 0, h, rail)
    if lod < 2 and rail != "timber":
        m.wall_poly([(-w / 2, -slab), (w / 2, -slab), (w / 2, -.01), (-w / 2, -.01)], -d - .003, "stain_rust" if rail == "iron" else "stain", tuv=[(0, .8, w), (w, .8, w), (w, 0, w), (0, 0, w)])
        for s in (-1, 1):
            q = .34
            m.wall_poly([(s * w / 2 - q / 2, -slab - 1.0), (s * w / 2 + q / 2, -slab - 1.0), (s * w / 2 + q / 2, -slab), (s * w / 2 - q / 2, -slab)], -.0045, "stain", tuv=[(0, 1, q), (q, 1, q), (q, 0, q), (0, 0, q)])
    if brackets and lod < 2:
        n = max(2, round(w / 1.4) + 1)
        for i in range(n):
            x = -w / 2 + 0.2 + (w - 0.4) * i / (n - 1)
            t = 0.06
            if rail == "timber":
                m.beam((x, 0, -0.75), (x, -d * 0.8, -slab - 0.04), 0.1, 0.12, mat)
            else:
                m.hexa([(x - t, 0, -slab - 0.42), (x + t, 0, -slab - 0.42), (x + t, -0.08, -slab - 0.4), (x - t, -0.08, -slab - 0.4),
                        (x - t, 0, -slab), (x + t, 0, -slab), (x + t, -d * 0.7, -slab), (x - t, -d * 0.7, -slab)], mat)


@part
def fire_escape(m, lod, floors=4, floor_h=3.2, w=3.4, d=1.1, ladder=True):
    """Iron escape. z=0 is the lowest landing; `floors` landings, stairs between them, drop ladder below."""
    M = "metal_dark"
    for k in range(floors):
        z = k * floor_h
        for y in (-0.03, -d):
            m.box(-w / 2, w / 2, y - 0.025, y + 0.025, z - 0.09, z, M)
        if lod < 2:
            n = int(d / (0.055 if lod == 0 else 0.14))
            for i in range(1, n):
                y = -d + d * i / n
                if -0.78 < y < -0.2 and k:                 # stair well cut-out
                    m.box(-w / 2 + 0.85, w / 2, y - 0.008, y + 0.008, z - 0.03, z, M, skip=("-z",))
                else:
                    m.box(-w / 2, w / 2, y - 0.008, y + 0.008, z - 0.03, z, M, skip=("-z",))
            for x in np.linspace(-w / 2 + 0.05, w / 2 - 0.05, 4):
                m.box(x - 0.02, x + 0.02, -d, 0, z - 0.07, z - 0.03, M)
        else:
            m.box(-w / 2, w / 2, -d, 0, z - 0.03, z, M)
        _rail(m, max(lod, 0 if lod == 0 else 1), [(-w / 2, 0), (-w / 2, -d), (w / 2, -d), (w / 2, 0)], z, 0.95, "iron")
        for x in (-w / 2 + 0.1, w / 2 - 0.1):
            m.beam((x, 0, z - 0.95), (x, -d + 0.05, z - 0.08), 0.04, 0.04, M)
        if k + 1 < floors:
            x0, x1, y = w / 2 - 0.75, -w / 2 + 0.15, -0.5
            for s in (-0.27, 0.27):
                m.beam((x0, y + s, z), (x1, y + s, z + floor_h), 0.012, 0.16, M)
                if lod < 2:
                    m.tube([(x0, y + s, z + 0.85), (x1, y + s, z + floor_h + 0.85)], 0.014, M, 5)
            n = round(floor_h / 0.23)
            for i in range(1, n):
                t = i / n
                x = x0 + (x1 - x0) * t
                m.box(x - 0.1, x + 0.1, y - 0.27, y + 0.27, z + floor_h * t - 0.012, z + floor_h * t, M)
    if ladder and lod < 2:
        x = -w / 2 + 0.35
        for s in (-0.2, 0.2):
            m.tube([(x + s, -d - 0.06, -2.1), (x + s, -d - 0.06, 1.0)], 0.016, M, 6)
        for i in range(10):
            m.tube([(x - 0.2, -d - 0.06, -2.0 + i * 0.3), (x + 0.2, -d - 0.06, -2.0 + i * 0.3)], 0.011, M, 5)


CORNICES = {   # (out, z) bottom to top, z=0 at the underside
    "classical": [(0, 0), (.05, 0), (.05, .16), (.09, .20), (.09, .34), (.16, .40), (.20, .46), (.52, .50), (.52, .62), (.56, .64), (.60, .70), (.63, .78), (.63, .82), (0, .90)],
    "metal": [(0, 0), (.04, 0), (.06, .06), (.04, .12), (.04, .55), (.10, .60), (.18, .66), (.42, .70), (.42, .80), (.47, .84), (.50, .92), (.50, .95), (0, 1.0)],
    "simple": [(0, 0), (.06, .02), (.10, .10), (.18, .16), (.18, .28), (0, .32)],
    "deco": [(0, 0), (.06, 0), (.06, .12), (.12, .12), (.12, .24), (.18, .24), (.18, .36), (.10, .40), (0, .40)],
    "string": [(0, 0), (.05, .02), (.07, .06), (.07, .13), (0, .17)],
    "coping": [(0, -.02), (.05, -.02), (.05, .06), (0, .10)],
    "plinth": [(.06, 0), (.06, .55), (0, .61)],
    "coping_metal": [(0, -.12), (.025, -.12), (.025, .02), (0, .03)],
}


@part
def cornice(m, lod, length=6.0, kind="classical", mat="trim_stone", brackets=True, scale=1.0):
    prof = [(o * scale, z * scale) for o, z in CORNICES[kind]]
    m.sweep([(-length / 2, 0), (length / 2, 0)], prof if lod < 2 else prof[::2] + prof[-1:], mat, closed=False)
    if brackets and kind in ("classical", "metal") and lod < 2:
        step = 0.62 * scale
        n = max(2, round((length - 0.3) / step) + 1)
        for i in range(n):
            console(m, lod, x=-length / 2 + 0.15 + (length - 0.3) * i / (n - 1), z=0.14 * scale, s=scale, mat=mat)


@part
def console(m, lod, x=0.0, z=0.0, s=1.0, mat="trim_stone"):
    """Scroll bracket under a cornice."""
    t = 0.075 * s
    prof = [(0.0, 0.0), (0.09, 0.02), (0.13, 0.09), (0.12, 0.17), (0.20, 0.23), (0.34, 0.26), (0.40, 0.30), (0.40, 0.36)]
    if lod:
        prof = prof[::3] + prof[-1:]
    v = [(x + sx * t, -o * s, z + zz * s) for sx in (-1, 1) for o, zz in prof]
    n = len(prof)
    f = [(i, n + i, n + i + 1, i + 1) for i in range(n - 1)]
    b = m.add(v, f, mat)
    poly = [(0.0, prof[0][1])] + prof[1:] + [(0.0, prof[-1][1])]
    k = len(poly)
    m.add([(x + sx * t, -o * s, z + zz * s) for sx in (-1, 1) for o, zz in poly], [tuple(range(k - 1, -1, -1)), tuple(range(k, 2 * k))], mat)


@part
def awning(m, lod, w=3.0, d=1.1, z=0.0, drop=0.55, kind="canvas", stripes=True):
    """Fabric awning hinged on the wall at height z."""
    n = max(2, round(w / 0.22)) if lod < 2 else 1
    for i in range(n):
        x0, x1 = -w / 2 + w * i / n, -w / 2 + w * (i + 1) / n
        mat = "accent_canvas" if i % 2 == 0 or not stripes else "canvas_white"
        sag = [(x, -d * t, z - drop * t - 0.05 * math.sin(math.pi * t)) for t in (0, .33, .66, 1) for x in (x0, x1)]
        m.add(sag, [(2 * k + 2, 2 * k + 3, 2 * k + 1, 2 * k) for k in range(3)], mat)
        low = z - drop - (0.2 if lod else 0.17)
        v = [(x0, -d, z - drop), (x1, -d, z - drop), (x1, -d, low), ((x0 + x1) / 2, -d, low - 0.05), (x0, -d, low)]
        m.add(v, [(4, 3, 2, 1, 0)], mat)
    for s in (-1, 1):
        x = s * w / 2
        m.add([(x, 0, z), (x, -d, z - drop), (x, -d, z - drop - 0.17), (x, 0, z - drop - 0.17)], [(0, 1, 2, 3) if s < 0 else (3, 2, 1, 0)], "accent_canvas")
        m.tube([(x, 0, z - drop - 0.05), (x, -d + 0.02, z - drop)], 0.014, "metal_dark", 6)
    m.tube([(-w / 2, -d + 0.02, z - drop), (w / 2, -d + 0.02, z - drop)], 0.016, "metal_dark", 6)


@part
def canopy(m, lod, w=5.0, d=3.0, t=0.32, lamps=True, posts=False, z=0.0, mat="trim_paint"):
    """Flat entrance canopy with lit soffit."""
    m.box(-w / 2, w / 2, -d, 0, z, z + t, mat, _bv(lod, 0.02))
    m.box(-w / 2 - 0.03, w / 2 + 0.03, -d - 0.03, 0, z + t * 0.35, z + t * 0.65, "metal_bronze", _bv(lod, 0.006))
    n = max(1, round(w / 1.2))
    if lamps and lod < 2:
        for i in range(n):
            for y in (-d * 0.3, -d * 0.75):
                m.cyl(-w / 2 + w * (i + .5) / n, y, z - 0.012, z + 0.01, 0.07, "lamp_warm", 12)
    for s in (-1, 1):
        x = s * (w / 2 - 0.25)
        if posts:
            m.cyl(x, -d + 0.3, 0 if z > 1 else -3, z, 0.05, "metal_bronze", 12)
        else:
            m.tube([(x, 0, z + t + 1.3), (x, -d * 0.8, z + t)], 0.018, "metal_bronze", 6)
    return [dict(pos=(0, -d / 2, z - 0.05), dir=(0, 0, -1), color=(1.0, .7, .42), watts=12 * n, size=w * .7, kind="canopy")] if lamps else []


@part
def downpipe(m, lod, h=9.0, r=0.045, mat="metal_dark"):
    m.tube([(0, -0.16, h + 0.1), (0, -0.16, h - 0.15), (0, -0.09, h - 0.4), (0, -0.09, 0.25), (0, -0.2, 0.08)], r, mat, 10 if lod == 0 else 6)
    m.box(-0.12, 0.12, -0.26, -0.03, h - 0.1, h + 0.12, mat, _bv(lod, 0.01))
    for i in range(max(1, int(h / 1.8))) if lod < 2 else ():
        m.cyl(0, -0.09, 0.9 + i * 1.8, 0.94 + i * 1.8, r + 0.012, mat, 10)


@part
def wall_lamp(m, lod, kind="lantern", watts=12.0):
    m.box(-0.05, 0.05, -0.02, 0, -0.12, 0.12, "metal_dark", _bv(lod, 0.006))
    m.tube([(0, -0.02, 0.05), (0, -0.16, 0.14), (0, -0.24, 0.08)], 0.011, "metal_dark", 6)
    m.lathe([(0.0, -0.28), (0.05, -0.27), (0.07, -0.05), (0.0, -0.05)], "lamp_warm", 6, (0, -0.24, 0.0))
    m.lathe([(0.09, -0.05), (0.085, -0.03), (0.02, 0.05), (0.0, 0.08)], "metal_dark", 6, (0, -0.24, 0.0))
    for i in range(6 if lod == 0 else 0):
        a = math.pi * i / 3
        m.beam((0.052 * math.cos(a), -0.24 + 0.052 * math.sin(a), -0.28), (0.073 * math.cos(a), -0.24 + 0.073 * math.sin(a), -0.05), 0.008, 0.008, "metal_dark")
    return [dict(pos=(0, -0.24, -0.16), dir=(0, 0, -1), color=(1.0, .62, .32), watts=watts, size=0.12, kind="lamp")]


@part
def stoop(m, lod, w=1.7, rise=1.2, mat="trim_stone"):
    """Straight front steps climbing to z=rise at the wall, with cheek walls and iron rails."""
    n = max(2, round(rise / 0.18))
    run = 0.28
    for i in range(n):
        top = rise * (n - i) / n
        y1 = -0.9 - i * run
        m.box(-w / 2, w / 2, y1 if i == 0 else y1, 0 if i == 0 else y1 + run + 0.02, -0.1, top, mat, _bv(lod, 0.015), skip=("+y", "-z"))
    L = 0.9 + (n - 1) * run
    for s in (-1, 1):
        a, b = s * w / 2, s * (w / 2 + 0.2)
        m.hexa([(a, 0, -0.1), (b, 0, -0.1), (b, -L, -0.1), (a, -L, -0.1), (a, 0, rise + 0.12), (b, 0, rise + 0.12), (b, -L, 0.32), (a, -L, 0.32)], mat)
        if lod < 2:
            x = (a + b) / 2
            p = [(x, 0, rise + 1.0), (x, -0.9, rise + 0.95), (x, -L + 0.05, 1.18)]
            m.tube(p, 0.022, "metal_dark", 8)
            for i in range(int(L / (0.14 if lod == 0 else 0.35))):
                y = -0.05 - i * (0.14 if lod == 0 else 0.35)
                m.beam((x, y, 0.1 + rise * max(0, 1 + y / L)), (x, y, np.interp(-y, [0, .9, L], [rise + 1.0, rise + .95, 1.18])), 0.016, 0.016, "metal_dark")


@part
def clock_face(m, lod, r=1.6, hour=10.15, lit=True):
    """Dial centred on the origin. Batons only, no numerals."""
    face = "lamp_dial" if lit else "trim_paint"
    a = np.arange(48) * 2 * math.pi / 48
    m.wall_poly([(r * math.cos(t), r * math.sin(t)) for t in a], -0.03, face)
    prof = [(r * .98, -.03), (r * .99, -.1), (r * 1.04, -.14), (r * 1.1, -.12), (r * 1.13, 0)]
    v = [(p * math.cos(t), y, p * math.sin(t)) for p, y in prof for t in a]
    m.add(v, [(i * 48 + j, i * 48 + (j + 1) % 48, i * 48 + 48 + (j + 1) % 48, i * 48 + 48 + j)[::-1] for i in range(4) for j in range(48)], "metal_bronze")

    def hand(turn, l0, l1, w0, w1, y):
        t = math.pi / 2 - turn * 2 * math.pi
        d, s = np.array([math.cos(t), 0, math.sin(t)]), np.array([-math.sin(t), 0, math.cos(t)])
        o = np.array([0, y, 0])
        b = np.array([0, -0.015, 0])
        q = [o + d * l0 - s * w0, o + d * l0 + s * w0, o + d * l1 + s * w1, o + d * l1 - s * w1]
        m.hexa(q + [p + b for p in q], "metal_dark")
    for i in range(60 if lod == 0 else 12):
        big = i % (5 if lod == 0 else 1) == 0
        hand(i / (60 if lod == 0 else 12), r * (.76 if big else .86), r * .92, r * (.028 if big else .009), r * (.028 if big else .009), -.032)
    hand((hour % 12) / 12, -r * .12, r * .55, r * .045, r * .02, -.05)
    hand(hour % 1, -r * .16, r * .82, r * .03, r * .012, -.07)
    m.tube([(0, -0.03, 0), (0, -0.1, 0)], r * .05, "metal_bronze", 16)
    return [dict(pos=(0, -.5, 0), dir=(0, -1, 0), color=(1, .82, .58), watts=30 * r * r, size=2 * r, kind="clock")] if lit else []


# ---------------------------------------------------------------- rooftop pieces (origin at roof level, centre)
@part
def water_tower(m, lod, r=1.7, h=3.6, legs=3.2):
    n = 32 if lod == 0 else 16
    m.cyl(0, 0, legs, legs + h, r, "timber_stave", n, r1=r * 0.97)
    m.lathe([(r * 1.07, legs + h - 0.03), (r * 1.07, legs + h + 0.03), (0.12, legs + h + r * .62), (0, legs + h + r * .66)], "roof_felt", n)
    m.lathe([(0, legs + h - .03), (r * 1.07, legs + h - .03)], "roof_felt", n)
    for i in range(9 if lod == 0 else 4 if lod == 1 else 0):
        t = (i / 8 if lod == 0 else i / 3) ** 1.35
        z = legs + 0.12 + (h - 0.25) * t
        rr = r * (1 - .03 * (z - legs) / h) + .008
        m.lathe([(rr, z - .02), (rr + .012, z), (rr, z + .02)], "metal_dark", n)
    k = r * .72
    c = [(-k, -k), (k, -k), (k, k), (-k, k)]
    for x, y in c:
        m.box(x - .08, x + .08, y - .08, y + .08, 0, legs - .3, "metal_dark", _bv(lod, .008))
        m.box(x - .2, x + .2, y - .2, y + .2, 0, .06, "concrete", _bv(lod, .01))
    for i in range(4):
        p, q = c[i], c[(i + 1) % 4]
        m.beam((*p, legs - .38), (*q, legs - .38), .12, .2, "metal_dark")
        if lod < 2:
            m.beam((*p, .25), (*q, legs - .6), .025, .05, "metal_dark")
            m.beam((*q, .25), (*p, legs - .6), .025, .05, "metal_dark")
    for i in range(7 if lod < 2 else 0):
        x = -r * .95 + 2 * r * .95 * i / 6
        y = math.sqrt(max(.05, r * r * 1.02 - x * x))
        m.box(x - .06, x + .06, -y, y, legs - .28, legs, "timber_dark", _bv(lod, .006))
    if lod < 2:
        m.tube([(0, 0, 0), (0, 0, legs)], .09, "metal_galv", 10)
        for s in (-.2, .2):
            m.tube([(r + .1, s, .1), (r + .1, s, legs + h + .3)], .014, "metal_dark", 5)
        for i in range(int((legs + h) / .3)):
            m.tube([(r + .1, -.2, .3 + i * .3), (r + .1, .2, .3 + i * .3)], .01, "metal_dark", 4)


@part
def hvac(m, lod, w=2.2, d=1.5, h=1.4, fans=2):
    b = _bv(lod, .015)
    m.box(-w / 2, w / 2, -d / 2, d / 2, .18, h, "metal_galv", b)
    for x in (-w / 2 + .15, w / 2 - .25):
        m.box(x, x + .1, -d / 2, d / 2, 0, .18, "metal_dark", b)
    if lod < 2:
        n = 12 if lod == 0 else 5
        for s in (-1, 1):
            for i in range(n):
                z = .32 + (h - .5) * i / n
                y = s * d / 2
                m.hexa([(-w * .44, y, z), (w * .44, y, z), (w * .44, y + s * .035, z - .02), (-w * .44, y + s * .035, z - .02),
                        (-w * .44, y, z + .012), (w * .44, y, z + .012), (w * .44, y + s * .035, z - .008), (-w * .44, y + s * .035, z - .008)], "metal_galv")
        r = min(w / fans, d) * .38
        for i in range(fans):
            x = -w / 2 + w * (i + .5) / fans
            m.lathe([(r, h), (r * 1.06, h), (r * 1.06, h + .2), (r, h + .2), (r, h + .02), (0, h + .02)], "metal_dark", 20 if lod == 0 else 10, (x, 0, 0))
            for k in range(5 if lod == 0 else 0):
                a = 2 * math.pi * k / 5
                m.hexa([(x + p * math.cos(a + o), p * math.sin(a + o), h + zz) for zz0 in (0, .008) for p, o, zz in ((.05, 0, .06 + zz0), (r * .95, -.12, .06 + zz0), (r * .95, .28, .12 + zz0), (.05, .5, .1 + zz0))], "metal_galv")
            for k in range(3 if lod == 0 else 0):
                m.lathe([(r * (k + 1) / 3.2 - .006, h + .2), (r * (k + 1) / 3.2, h + .212), (r * (k + 1) / 3.2 + .006, h + .2)], "metal_dark", 20, (x, 0, 0))


@part
def ac_unit(m, lod, w=.62, h=.42):
    """Window air conditioner, origin at the window sill centre."""
    m.box(-w / 2, w / 2, -.36, .1, .01, h, "metal_painted", _bv(lod, .012))
    for i in range(7 if lod == 0 else 0):
        m.box(-w * .42, w * .42, -.368, -.36, .06 + i * .048, .078 + i * .048, "metal_dark")
    m.beam((0, 0, -.3), (0, -.3, .0), .03, .03, "metal_dark")
    if lod < 2:
        m.wall_poly([(-.2, -1.25), (.2, -1.25), (.2, -.07), (-.2, -.07)], -.0045, "stain", tuv=[(0, 1, .4), (.4, 1, .4), (.4, 0, .4), (0, 0, .4)])


@part
def vent(m, lod, r=.16, h=.9, kind="cowl"):
    n = 16 if lod == 0 else 8
    m.lathe([(r * 1.5, 0), (r * 1.4, .06), (r, .1), (r, h)], "metal_galv", n)
    if kind == "cowl":
        m.lathe([(0, h + .1), (r * 1.9, h + .1), (r * 1.9, h + .15), (0, h + .3)], "metal_galv", n)
        for a in (0, 2.1, 4.2):
            m.beam((r * math.cos(a), r * math.sin(a), h - .05), (r * math.cos(a), r * math.sin(a), h + .12), .02, .02, "metal_galv")
    else:
        m.lathe([(r, h), (r * 1.7, h + .1), (r * 1.9, h + .3), (r * 1.5, h + .5), (0, h + .6)], "metal_galv", n)


@part
def duct(m, lod, length=4.0, s=.5):
    m.box(-length / 2, length / 2, -s / 2, s / 2, .3, .3 + s, "metal_galv", _bv(lod, .01))
    for i in range(int(length / 1.2) + 1) if lod < 2 else ():
        x = -length / 2 + i * 1.2
        m.box(x, x + .035, -s / 2 - .025, s / 2 + .025, .275, .325 + s, "metal_galv", _bv(lod, .004))
        m.box(x, x + .05, -s / 2, s / 2, 0, .3, "metal_dark")
    m.box(length / 2 - s, length / 2, -s / 2, s / 2, 0, .3, "metal_galv")


@part
def ac_rack(m, lod, n=3):
    """Row of condensers on a steel frame."""
    for i in range(n):
        x = (i - (n - 1) / 2) * .78
        m.box(x - .34, x + .34, -.34, .34, .35, 1.15, "metal_painted" if i % 2 else "metal_galv", _bv(lod, .012))
        m.lathe([(.27, 1.15), (.28, 1.20), (.25, 1.20), (.25, 1.16), (0, 1.16)], "metal_dark", 14 if lod == 0 else 8, (x, 0, 0))
        m.tube([(x + .2, .34, .5), (x + .2, .5, .5), (x + .2, .5, .08)], .02, "metal_painted", 5)
    for y in (-.28, .28):
        m.box(-n * .4, n * .4, y - .03, y + .03, .28, .35, "metal_dark")
        for x in (-n * .36, n * .36):
            m.box(x - .03, x + .03, y - .03, y + .03, 0, .28, "metal_dark")
    m.tube([(-n * .4, .5, .08), (n * .4 + .6, .5, .08)], .03, "metal_painted", 5)


@part
def roof_pipe(m, lod, L=3.0):
    """Pipes on sleepers with an elbow into the roof."""
    for y, r in ((-.12, .05), (.03, .035), (.14, .025)):
        m.tube([(-L / 2, y, -.05), (-L / 2, y, .2), (L / 2, y, .2), (L / 2, y, .75 if r > .04 else -.05)], r, "metal_galv", 8 if lod == 0 else 5)
    for x in (-L / 2 + .3, 0, L / 2 - .3):
        m.box(x - .05, x + .05, -.25, .25, 0, .13, "timber_dark")


@part
def chimney(m, lod, w=.9, d=.6, h=1.8, pots=2, wall="brick_red", hot=False):
    b = _bv(lod, .012)
    m.box(-w / 2, w / 2, -d / 2, d / 2, -.8, h - .15, wall, b, skip=("-z",))
    m.box(-w / 2 - .05, w / 2 + .05, -d / 2 - .05, d / 2 + .05, h - .15, h - .02, wall, b)
    m.box(-w / 2 - .08, w / 2 + .08, -d / 2 - .08, d / 2 + .08, h - .02, h + .06, "trim_stone", b)
    for i in range(pots):
        x = -w / 2 + w * (i + .5) / pots
        m.lathe([(.12, h + .06), (.10, h + .3), (.095, h + .42), (.13, h + .45), (.13, h + .5), (.08, h + .5), (.07, h + .1), (0, h + .1)], "terracotta", 14 if lod == 0 else 8, (x, 0, 0))


@part
def antenna(m, lod, h=5.0, kind="mast"):
    m.tube([(0, 0, 0), (0, 0, h)], [.035, .018], "metal_galv", 8)
    if kind == "mast":
        for a in (0.5, 2.6, 4.7):
            m.tube([(0, 0, h * .7), (1.4 * math.cos(a), 1.4 * math.sin(a), 0)], .004, "metal_dark", 3)
        for i in range(6 if lod < 2 else 0):
            z, L = h - .2 - i * .02, .5 - i * .05
            m.tube([(-.4 + i * .16, -L, z), (-.4 + i * .16, L, z)], .006, "metal_galv", 4)
        m.tube([(-.45, 0, h - .22), (.5, 0, h - .22)], .009, "metal_galv", 4)
    else:                                                # panel sector antennas
        for a in (0, 2.09, 4.19):
            x, y = .35 * math.cos(a), .35 * math.sin(a)
            m.box(x - .08, x + .08, y - .06, y + .06, h - 1.6, h - .2, "metal_painted", _bv(lod, .015))
            m.tube([(0, 0, h - .9), (x, y, h - .9)], .015, "metal_dark", 5)


@part
def beacon(m, lod, r=.18):
    m.cyl(0, 0, 0, .15, r * .7, "metal_dark", 10)
    m.lathe([(r * .6, .15), (r * .8, .3), (r * .5, .5), (0, .55)], "lamp_red", 12)
    return [dict(pos=(0, 0, .35), dir=(0, 0, 1), color=(1, .05, .02), watts=20, size=.2, kind="beacon")]


@part
def skylight(m, lod, w=2.4, d=1.4, h=.7):
    m.box(-w / 2, w / 2, -d / 2, d / 2, 0, .3, "metal_painted", _bv(lod, .01), skip=("-z",))
    a, b = w / 2 - .04, d / 2 - .04
    top = .3 + h
    v = [(-a, -b, .3), (a, -b, .3), (a, b, .3), (-a, b, .3), (-a, 0, top), (a, 0, top)]
    m.add(v, [(0, 1, 5, 4), (2, 3, 4, 5), (1, 2, 5), (3, 0, 4)], "glass_dark")
    for i in range(6 if lod < 2 else 0):
        x = -a + 2 * a * i / 5
        for s in (-1, 1):
            m.beam((x, s * b, .31), (x, 0, top + .01), .04, .03, "metal_painted")
    m.beam((-a, 0, top + .02), (a, 0, top + .02), .08, .04, "metal_painted")


@part
def bulkhead(m, lod, w=2.8, d=3.6, h=2.6, wall="brick_red"):
    """Roof stair house with a steel door."""
    m.box(-w / 2, w / 2, -d / 2, d / 2, 0, h, wall, _bv(lod, .012), skip=("-z",))
    m.box(-w / 2 - .1, w / 2 + .1, -d / 2 - .1, d / 2 + .1, h, h + .1, "metal_painted", _bv(lod, .01))
    m.box(-.45, .45, -d / 2 - .03, -d / 2, .1, 2.1, "metal_painted", _bv(lod, .006))
    if lod == 0:
        m.box(.3, .34, -d / 2 - .09, -d / 2 - .03, 1.0, 1.12, "metal_dark", .005)


@part
def satellite_dish(m, lod, r=.4):
    m.tube([(0, 0, 0), (0, 0, .7)], .025, "metal_galv", 8)
    n, k = (20, 5) if lod == 0 else (10, 3)
    v, f = [], []
    ax, up = np.array([0, -math.cos(.6), math.sin(.6)]), np.array([0, math.sin(.6), math.cos(.6)])
    for i in range(k + 1):
        rr = r * i / k + 1e-4
        for j in range(n):
            a = 2 * math.pi * j / n
            v.append(np.array([0, 0, .8]) + ax * (.6 * rr * rr / r) + rr * (math.cos(a) * np.array([1, 0, 0]) + math.sin(a) * up))
    f = [(i * n + j, i * n + (j + 1) % n, i * n + n + (j + 1) % n, i * n + n + j) for i in range(k) for j in range(n)]
    m.add(v, f, "metal_painted")
    m.tube([(0, 0, .8) - up * r * .9, np.array([0, 0, .8]) + ax * r * 1.1], .01, "metal_dark", 5)


@part
def solar_thermal(m, lod):
    """Mediterranean roof water heater."""
    m.hexa([(-1, -.9, .15), (1, -.9, .15), (1, .3, 1.0), (-1, .3, 1.0), (-1, -.92, .2), (1, -.92, .2), (1, .28, 1.06), (-1, .28, 1.06)], "glass_dark")
    m.tube([(-.95, .45, 1.15), (.95, .45, 1.15)], .27, "metal_painted", 18 if lod == 0 else 10)
    for x in (-.8, .8):
        m.beam((x, .45, 0), (x, .45, .95), .05, .05, "metal_galv")
        m.beam((x, -.85, 0), (x, .45, 0.03), .05, .05, "metal_galv")


@part
def parapet_urn(m, lod, h=.9):
    p = [(0, 0), (.2, 0), (.2, .1), (.08, .16), (.07, .24), (.2, .4), (.26, .55), (.25, .62), (.29, .66), (.29, .7), (.2, .72), (0, .74)]
    m.lathe([(r * h / .74, z * h / .74) for r, z in p], "trim_stone", 20 if lod == 0 else 10)


def _leaves(m, rng, n, r, h, z, size, mat):
    """Loose leaf blades in a rounded clump."""
    a, u, q = rng.uniform(0, 6.283, n), rng.uniform(0, 1, n) ** .5, rng.uniform(0, 1, n)
    c = np.stack([r * u * np.cos(a), r * u * np.sin(a), z + h * q * (1.1 - .5 * u)], 1)
    d = rng.normal(size=(n, 3)) + np.stack([np.cos(a), np.sin(a), np.full(n, .5)], 1)
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    s = np.cross(d, rng.normal(size=(n, 3)))
    s /= np.linalg.norm(s, axis=1, keepdims=True)
    k = size * rng.uniform(.6, 1.3, (n, 1))
    v = np.stack([c, c + d * k * .5 + s * k * .28, c + d * k, c + d * k * .5 - s * k * .28], 1).reshape(-1, 3)
    m.add(v, np.arange(4 * n).reshape(-1, 4), mat)


@part
def pot_plant(m, lod, size=.8, seed=1):
    """Terracotta pot with a small shrub."""
    r = .19 * size
    m.lathe([(r * .7, 0), (r, .36 * size), (r * 1.12, .36 * size), (r * 1.12, .42 * size), (r * .9, .42 * size), (r * .85, .36 * size), (0, .36 * size)], "terracotta", 18 if lod == 0 else 9)
    _leaves(m, np.random.default_rng(seed), 260 if lod == 0 else 60, r * 1.9, .75 * size, .4 * size, .09 * size * (1 if lod == 0 else 1.8), "plant")


@part
def flowers(m, lod, seed=0):
    """0.45 m of balcony box planting."""
    g = np.random.default_rng(seed)
    m.box(-.22, .22, -.09, .09, -.16, 0, "timber_dark")
    _leaves(m, g, 90 if lod == 0 else 25, .25, .22, -.08, .06 if lod == 0 else .1, "plant")
    _leaves(m, g, 60 if lod == 0 else 18, .26, .26, -.06, .05 if lod == 0 else .09, "flower")


@part
def pergola(m, lod, w=4.0, d=3.0, h=2.4):
    for x in (-w / 2 + .1, w / 2 - .1):
        for y in (-d + .1, -.1):
            m.box(x - .07, x + .07, y - .07, y + .07, 0, h, "timber_dark", _bv(lod, .008))
        m.box(x - .05, x + .05, -d - .2, 0, h, h + .16, "timber_dark", _bv(lod, .008))
    n = int(w / .35)
    for i in range(n + 1):
        x = -w / 2 + w * i / n
        m.box(x - .03, x + .03, -d - .3, .05, h + .16, h + .26, "timber_dark", _bv(lod, .006))


@part
def roof_sign_frame(m, lod, w=12.0, h=3.2):
    """Unlettered sign scaffold: bars and lamp rows only."""
    n = max(2, round(w / 2.2))
    for i in range(n + 1):
        x = -w / 2 + w * i / n
        m.beam((x, 0, 0), (x, 0, h + .6), .08, .08, "metal_dark")
        m.beam((x, 1.8, 0), (x, 0, h * .8), .06, .06, "metal_dark")
    for z in (.6, .6 + h * .5, h + .5):
        m.beam((-w / 2, -.05, z), (w / 2, -.05, z), .07, .07, "metal_dark")
    for i in range(int(w / .35) if lod < 2 else 0):
        x = -w / 2 + .17 + i * .35
        for z in (.72, h + .38):
            m.lathe([(0, z - .035), (.035, z), (0, z + .035)], "lamp_warm", 6, (x, -.12, 0))
    return [dict(pos=(0, -.5, h / 2), dir=(0, -1, 0), color=(1, .66, .36), watts=8 * w, size=w, kind="sign")]


# ---------------------------------------------------------------- large loose structures
@part
def dock_crane(m, lod, height=24.0, slew=0.6, gauge=6.0, mat="metal_painted"):
    """Inactive slewing portal crane; legs on z=0, jib luffed high over -Y turned by `slew`."""
    g, p = gauge / 2, height * .36
    for x in (-g, g):
        for y in (-g, g):
            m.beam((x, y, .7), (x * .55, y * .55, p), .5, .5, mat)
            m.box(x - .5, x + .5, y - .9, y + .9, .15, .8, "metal_dark", _bv(lod, .03))
            for k in (-.5, .5):
                m.tube([(x - .12, y + k, .3), (x + .12, y + k, .3)], .3, "metal_dark", 14)
    for a, b in ((0, 1), (1, 2), (2, 3), (3, 0)):
        c = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
        k = .8 * g
        m.beam((c[a][0] * k, c[a][1] * k, p * .45), (c[b][0] * k, c[b][1] * k, p * .45), .25, .35, mat)
    m.cyl(0, 0, p, p + .5, g * .7, mat, 24)
    c, s = math.cos(slew), math.sin(slew)
    R = lambda x, y, z: (x * c - y * s, x * s + y * c, z)
    q = p + .5
    m.hexa([R(-1.6, -1.6, q), R(1.6, -1.6, q), R(1.6, 3.4, q), R(-1.6, 3.4, q), R(-1.6, -1.6, q + 2.6), R(1.6, -1.6, q + 2.6), R(1.4, 3.4, q + 2.2), R(-1.4, 3.4, q + 2.2)], mat)
    m.hexa([R(1.6, -2.4, q + .5), R(2.8, -2.4, q + .5), R(2.8, -.6, q + .5), R(1.6, -.6, q + .5), R(1.6, -2.7, q + 2.5), R(2.8, -2.7, q + 2.5), R(2.8, -.6, q + 2.5), R(1.6, -.6, q + 2.5)], "glass_dark")
    foot, tip, apex = np.array([0, -1.5, q + 1.5]), np.array([0, -height * .62, height]), np.array([0, 1.6, height * .72])
    n = 14 if lod < 2 else 5
    rows = []
    for i in range(n + 1):
        t = i / n
        k = .75 * math.sin(math.pi * (.15 + .75 * t)) + .1
        o = foot + (tip - foot) * t
        rows.append([o + np.array(e) * k for e in ((-1, 0, 0), (1, 0, 0), (0, .55, 1.0))])
    r3 = lambda e: R(*e)
    for i in range(n):
        for j in range(3):
            m.beam(r3(rows[i][j]), r3(rows[i + 1][j]), .1, .1, mat)
            if lod < 2:
                m.beam(r3(rows[i][j]), r3(rows[i + 1][(j + 1) % 3]), .05, .05, mat)
    for x in (-1.2, 1.2):
        m.beam(R(x, 2.8, q + 2.2), R(0, 1.6, height * .72), .16, .16, mat)
        m.beam(R(x, -.8, q + 2.6), R(0, 1.6, height * .72), .16, .16, mat)
        m.tube([R(x * .2, 1.6, height * .72), R(x * .2, float(tip[1]), height)], .025, "metal_dark", 5)
    m.tube([R(0, float(tip[1]), height), R(0, float(tip[1]), height * .55)], .02, "metal_dark", 5)
    m.box(*(np.array([-.2, .2, -.2, .2]) + np.repeat(np.array(R(0, float(tip[1]), 0))[:2], 2)), height * .55 - .7, height * .55, "paint_hazard", _bv(lod, .04))


@part
def viaduct_bay(m, lod, span=12.0, height=9.0, width=8.4, pier=1.8, wall="brick_brown", parapet=1.1):
    """One arch of a masonry viaduct along X, from y=0 (front) back to y=width. Repeat every span metres."""
    a, half = span / 2, (span - pier) / 2
    spring = max(.5, height - 1.0 - half)
    n = 24 if lod == 0 else 12
    curve = [(half * math.cos(t), spring + min(half, height - 1.0 - .5) * math.sin(t)) for t in np.linspace(0, math.pi, n + 1)]
    for y, flip in ((0, False), (width, True)):
        polys = [[(half, 0), (a, 0), (a, height), (half, height)], [(-a, 0), (-half, 0), (-half, height), (-a, height)]]
        polys += [[q, p, (p[0], height), (q[0], height)] for p, q in zip(curve, curve[1:])]
        for p in polys:
            m.wall_poly(p[::-1] if flip else p, y, wall)
    soffit = [(half, 0)] + curve + [(-half, 0)]
    v = [(x, 0, z) for x, z in soffit] + [(x, width, z) for x, z in soffit]
    k = len(soffit)
    m.add(v, [(i, i + 1, k + i + 1, k + i) for i in range(k - 1)], wall)
    out = [(x * 1.0 + .5 * math.cos(t), z + .5 * math.sin(t)) for (x, z), t in zip(curve, np.linspace(0, math.pi, n + 1))]
    for i in range(n):                                    # projecting arch ring
        p, q, r, s = curve[i], curve[i + 1], out[i + 1], out[i]
        for y, o in ((0, -.05), (width, width + .05)):
            m.hexa([(e[0], y, e[1]) for e in (p, q, r, s)] + [(e[0], o if y == 0 else o, e[1]) for e in (p, q, r, s)], "trim_stone")
    for y, s in ((0, -1), (width, 1)):
        for x in (-a + pier / 4, a - pier / 4):
            m.box(x - pier / 4, x + pier / 4, y, y + s * .12, 0, spring, wall, _bv(lod, .015))
            m.box(x - pier / 4, x + pier / 4, y, y + s * .2, spring - .25, spring, "trim_stone", _bv(lod, .015))
        m.box(-a, a, y - s * .45, y + s * .22, height, height + .28, "trim_stone", _bv(lod, .015))
        m.box(-a, a, y - s * .4, y, height + .28, height + parapet, wall, _bv(lod, .015))
        m.box(-a, a, y - s * .46, y + s * .06, height + parapet, height + parapet + .14, "trim_stone", _bv(lod, .015))
    m.box(-a, a, .4, width - .4, height, height + .3, "gravel", skip=("-z",))
