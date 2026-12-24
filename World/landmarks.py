"""Recognisable but unbranded landmark pieces, sized from public facts (landmarks_facts.json). API: STORES_API.md.

Importing this module adds four styles to buildings.Kit: stepped_tower, screen_tower, dome_church, quay_house.
Free-standing builders: suspension_bridge(), fish_racks(). Call prepare() once in Blender before kit.build()."""
import math

import numpy as np

import stores
from buildings_mesh import Mesh, outline, rect, rounded_rect
from buildings_styles import W, _sides, bays, style
from stores import C

PI = math.pi


def prepare():
    """Makes the materials that these styles need (moving screens, painted dome tiles)."""
    import bpy
    import buildings_mat as BM
    import stores_build as SB
    stores.textures()
    SB.material("screen", dict(over={}), "", "")
    if not bpy.data.materials.get(BM.PRE + "LM_dome"):
        m, g = BM._mat("LM_dome")                                          # overlapping glazed scales in diamond bands; tuv = (scales round, rows up, tone)
        u, v, t = g.sep(g.attr("tuv", "GEOMETRY"))
        p = BM.S(g, g.node("ShaderNodeNewGeometry", (), None).outputs["Position"])
        row = g.m("FLOOR", v)
        uu = u + (row % 2.0) * .5
        k = g.m("FLOOR", uu)
        fu, fv = uu % 1.0 - .5, v % 1.0
        d = g.m("ABSOLUTE", ((k + (row % 2.0) * -.5) % 12.0) - 6.0) + g.m("ABSOLUTE", (row % 12.0) - 6.0)
        green, yellow, blue = (.045, .17, .07, 1), (.62, .38, .045, 1), (.03, .10, .30, 1)
        col = g.mix(d < 6.2, green, yellow)
        col = g.mix(d < 3.4, col, blue)
        col = g.mix(d < 1.3, col, yellow)
        col = BM._vary(g, col, g.rnd(k, row), .55, 1.35)
        lip = g.step(fv + fu * fu * 1.6, .86, 1.0)
        col = g.mix(lip * .7, col, (.05, .05, .04))
        n = g.noise(p, .8, 5.0, .65)
        col = g.mix(g.step(n, .52, .75) * .45, col, (.16, .15, .12))
        far = g.step(BM._env(g)["pixel"] * g.node("ShaderNodeCameraData", (), 1), .06, .20)
        col = g.mix(far * .45, col, (.17, .19, .07))
        BM._finish(m, g, col, .22 + .3 * g.step(n, .4, .7), 0.0, BM._bump(g, (fv * -.018 + lip * -.01) * (1 - far)))


# ---------------------------------------------------------------- styles
@style(width=129.2, depth=57.0, floors=102, floor_h=3.735, wall="limestone", tint=[(.42, .39, .34)], trim=(.12, .12, .12), accent=(.95, .72, .42), use="office", ground="shop", rooftop=False, height=443.2)
def stepped_tower(b):
    """Stepped limestone skyscraper after Midtown's 1931 giant: five-storey base, 18 m setback, shaft narrowing at storeys 21, 25, 30, 72, 81 and 85, glazed lantern, needle.
    All sizes scale with `height` (tip, 443.2 m by default)."""
    k = (b.p["height"] or 443.2) / 443.2
    b.width, b.depth = 129.2 * k, 57.0 * k
    w, d, fh = b.width / 2, b.depth, b.p["floor_h"] * k
    lv = lambda n: n * fh
    s18 = 18.0 * k * .62                                                   # the long faces step back less than the published 18 m so the shaft keeps its slab shape
    tiers = [(0, 0, 0, 5), (18 * k, s18 * .8, 5, 21), (22 * k, s18 * .8, 21, 25), (27 * k, s18 * .9, 25, 30), (33 * k, s18, 30, 72), (36 * k, s18 * 1.18, 72, 81), (39 * k, s18 * 1.35, 81, 86)]
    for i, (ix, iy, n0, n1) in enumerate(tiers):
        x0, x1, y0, y1, za, zb = -w + ix, w - ix, iy, d - iy, lv(n0), lv(n1)
        if i == 0 and b.lod < 3:
            for s in _sides(b, x0, x1, y0, y1).values():
                b.glazing([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], 0, 6.2 * k, 9.0, 3.0) if s.length > 100 * k and abs(s.yaw) < .01 else None
                b.band(s, 6.2 * k, "deco", scale=1.3, grow=.3)
            za = 6.2 * k
        cw = 2.35 * k
        b.far(rect(x0, x1, y0, y1), za, zb, cw, fh, 1)
        for nm, s in _sides(b, x0, x1, y0, y1).items():                      # full-height piers between window bays; broad ones at the corners
            n = max(2, round(s.length / (cw * 3)))

            def piers(m, s=s, n=n):
                for j in range(n + 1):
                    x = -s.length / 2 + s.length * j / n
                    ww = (1.5 if j in (0, n) else .55) * k
                    m.box(x - ww, x + ww, -.42 * k, .1, za, zb + (1.4 if j % 2 == 0 else .5) * k, "limestone", 0)
                m.box(-s.length / 2, s.length / 2, -.25 * k, .5, zb - 1.0 * k, zb + .9 * k, "limestone", 0)
            b.on(s, piers)
        if 1 <= i <= 4:                                                     # centre bay stands proud on the long fronts, as deep recesses beside it
            q = (x1 - x0) * .235
            for sgn, yy in ((-1, y0), (1, y1)):
                a, c = sorted((yy, yy + sgn * 3.6 * k))
                b.far(rect(-q, q, a, c), za, zb, cw, fh, 1)
                b.shell.cap(rect(-q, q, a, c), zb, "gravel")
                for x in (-q, -q / 3, q / 3, q):
                    ya, yc = sorted((yy + sgn * 3.6 * k, yy + sgn * 4.05 * k))
                    b.box(x - .8 * k, x + .8 * k, ya, yc, za, zb + 1.2 * k, "limestone", 0)
        b.shell.cap(rect(x0, x1, y0, y1), zb, "gravel")
    z, cy = lv(86), d / 2
    for q, h in ((13.0, 5.0), (10.5, 4.0), (8.6, 4.0)):
        b.box(-q * k * 1.35, q * k * 1.35, cy - q * k, cy + q * k, z, z + h * k, "limestone", 0)
        z += h * k
    top = lv(102)
    for i in range(8):                                                      # lantern: tall lit slots between fins
        a = i * PI / 4 + PI / 8
        b.shell.beam((5.2 * k * math.cos(a), cy + 5.2 * k * math.sin(a), z), (4.3 * k * math.cos(a), cy + 4.3 * k * math.sin(a), top), 1.1 * k, 1.1 * k, "metal_alu", (math.cos(a), math.sin(a), 0))
    b.shell.lathe([(4.6 * k, z), (3.8 * k, top - 2 * k), (3.9 * k, top)], "sign_lit", 16, (0, cy, 0))
    for zz in np.arange(z + 4 * k, top, 4 * k):
        b.shell.lathe([(4.75 * k, zz), (4.8 * k, zz + .5 * k)], "metal_alu", 16, (0, cy, 0))
    b.shell.lathe([(4.6 * k, top), (3.6 * k, top + 3 * k), (1.8 * k, top + 7 * k), (1.1 * k, top + 9 * k), (.9 * k, top + 34 * k), (.45 * k, top + 36 * k), (.35 * k, 443.2 * k), (0, 443.2 * k)], "metal_alu", 14, (0, cy, 0))
    for zz in (12, 18, 24, 30):
        b.shell.lathe([(1.6 * k, top + zz * k), (1.6 * k, top + (zz + .7) * k)], "metal_alu", 12, (0, cy, 0))
    b.place("beacon", (0, cy, 443.2 * k))
    b.height = 443.2 * k


@style(width=24, depth=26, floors=9, floor_h=4.2, wall="precast_white", tint=[(.42, .43, .45), (.28, .29, .31), (.50, .48, .45)], trim=(.10, .10, .11), accent=[(.95, .25, .35), (.2, .6, 1.0), (1.0, .75, .2)], use="shop", ground="shop", form=["round", "stack", "blade"])
def screen_tower(b):
    """Corner tower wrapped in moving screens over shops. Round corner on the front right as seen from the street."""
    p, r = b.p, b.var
    w, d, fh = b.width / 2, b.depth, p["floor_h"]
    g, H = 5.0, (p.get("height") or 5.0 + fh * p["floors"])
    R = min(6.0, w * .5)
    path = rounded_rect(-w, w, 0, d, R, 10, (0, 1, 0, 0))
    b.far(path, g, H, 3.0, fh, 0)
    b.shell.cap(path, H, "gravel")
    b.glazing(path, .15, g - .8, 9.0, 3.0)
    b.shell.sweep(path, [(0, g - .85), (.55, g - .8), (.6, g - .1), (0, g)], "trim_paint")
    pts = np.array(path)
    seg = np.linalg.norm(np.roll(pts, -1, 0) - pts, axis=1)
    cum = np.concatenate([[0], np.cumsum(seg)])
    n = len(path)

    def at(u):
        i = min(int(np.searchsorted(cum, u, "right") - 1), n - 1)
        t = (u - cum[i]) / max(seg[i], 1e-9)
        a, c = pts[i], pts[(i + 1) % n]
        e = (c - a) / max(seg[i], 1e-9)
        return a + (c - a) * t, np.array([e[1], -e[0]])

    def screen(u0, u1, z0, z1, prog, out=.45):
        """Curved video wall following the facade from u0 to u1 (metres along the front from the left corner), with a real case behind it."""
        us = sorted({u0, u1, *[c for c in cum if u0 < c < u1], *np.arange(u0, u1, 1.0)})
        f, k = [], []
        asp = (u1 - u0) / (z1 - z0)
        au, av = min(1.0, asp), min(1.0, 1 / asp)
        U, V = (lambda u: .5 + ((u - u0) / (u1 - u0) - .5) * au), (.5 - av / 2, .5 + av / 2)
        for u in us:
            q, nn = at(u)
            f.append(q + nn * out)
            k.append(q + nn * (out - .30))
        for a, c, ka, kc, ua, uc in zip(f, f[1:], k, k[1:], us, us[1:]):
            b.shell.add([(*a, z0), (*c, z0), (*c, z1), (*a, z1)], [(0, 1, 2, 3)], "ST_screen", tuv=[(U(ua), V[0], prog), (U(uc), V[0], prog), (U(uc), V[1], prog), (U(ua), V[1], prog)])
            for zz, up in ((z0 - .15, False), (z1 + .15, True)):
                b.shell.add([(*ka, zz), (*kc, zz), (*c, zz), (*a, zz)], [(3, 2, 1, 0) if not up else (3, 2, 1, 0)], "metal_dark")
                lo, hi = sorted((zz, z0 if not up else z1))
                b.shell.add([(*a, lo), (*c, lo), (*c, hi), (*a, hi)], [(0, 1, 2, 3)], "metal_dark")
        for q, kk in ((f[0], k[0]), (f[-1], k[-1])):
            b.shell.add([(*kk, z0 - .15), (*q, z0 - .15), (*q, z1 + .15), (*kk, z1 + .15)], [(0, 1, 2, 3), (3, 2, 1, 0)], "metal_dark")
        (cx, cy), nn = at((u0 + u1) / 2)
        area = (u1 - u0) * (z1 - z0)
        b.light((cx + nn[0] * (out + .3), cy + nn[1] * (out + .3), (z0 + z1) / 2), dir=(nn[0], nn[1], -.35), color=(.75, .85, 1.0), watts=3.0 * area, size=math.sqrt(area) * .7, kind="screen", on=4.0, off=19.8)
    F0, side = 2 * w - R, d - R
    arc = R * PI / 2
    form = p["form"]
    q = r.random() * 9
    if form == "round":                                                      # one big screen round the corner, strips above and below
        screen(F0 * .32, F0 + arc + side * .45, g + 5.4, H - 8.0, 1.3 + q)
        screen(F0 * .32, F0 + arc + side * .45, g + .9, g + 4.4, 4.1 + q)
        screen(1.0, F0 * .26, g + .9, H * .55, 2.7 + q)
        screen(1.0, F0 * .26, H * .55 + 1.0, H - 3.0, 5.2 + q)
    elif form == "stack":                                                    # a column of different screens
        z = g + .9
        i = 0
        while z < H - 4:
            h = min(r.choice((4.2, 6.5, 8.5)), H - 1.5 - z)
            screen(1.0 + (i % 2) * 1.5, F0 + (arc if i % 3 else 0) - .2, z, z + h, i * 1.37 + q, .45 + .35 * (i % 2))
            z += h + .9
            i += 1
    else:
        screen(F0 * .55, F0 + arc + 1.0, g + .9, H + 3.0, .9 + q)
        screen(1.0, F0 * .5, g + .9, g + 7.5, 3.3 + q)
    for i, x in enumerate((-w + .6, -w + 2.4)):                              # upright blade signs, one tenant per floor
        for j in range(int((H - g - 4) / 2.4)):
            z = g + 2 + j * 2.4
            b.box(x - .10, x + .10, -1.7, -.2, z, z + 2.2, "metal_dark", 0) if i == 0 else None
            if i == 0:
                for s in (-1, 1):
                    b.shell.add([(x + s * .105, -1.65, z + .06), (x + s * .105, -.25, z + .06), (x + s * .105, -.25, z + 2.14), (x + s * .105, -1.65, z + 2.14)], [(0, 1, 2, 3) if s > 0 else (3, 2, 1, 0)], "sign_box")
    for x in np.arange(-w + 1, w - R, 2.4):                                  # roof frame
        b.shell.tube([(x, 1.0, H), (x, 1.0, H + 3.2)], .07, "metal_dark", 6)
    b.shell.tube([(-w + 1, 1.0, H + 3.2), (w - R, 1.0, H + 3.2)], .07, "metal_dark", 6)
    b.height = H + 3.3


@style(width=12, depth=16, floors=3, floor_h=3.3, wall="stucco", tint=[(.62, .36, .33), (.30, .52, .50), (.66, .58, .40), (.62, .60, .55), (.40, .50, .62)], trim=[(.70, .69, .65)], accent=[(1.0, .16, .34), (.10, .75, .90), (.30, .95, .60)], use="hotel", rooftop=False)
def deco_floors(b):
    """Upper storeys of a seafront deco hotel without a porch, to stand on a shop: window bands under eyebrows, corner windows, stepped centre with three fins."""
    p, w, d, fh, n = b.p, b.width / 2, b.depth, b.p["floor_h"], b.p["floors"]
    H = fh * n
    cw = min(2.6, w * .42)
    for nm, s in _sides(b, -w, w, 0, d).items():
        for i in range(n):
            if nm == "front":
                k = max(1, round((w - cw / 2 - .5) / 2.3))
                xs = [sg * (cw / 2 + .35 + (j + .5) * (w - cw / 2 - .6) / k) for sg in (-1, 1) for j in range(k)]
                ops = [W(x, .95, 1.55, 1.45, kind="casement", cols=2, frame="metal_alu", sill=False) for x in xs] + [W(0, .8, .9, 1.9, kind="fixed", frame="metal_alu", sill=False)]
            else:
                ops = [W(x, .95, 1.1, 1.4, kind="casement", frame="metal_alu") for x in bays(s.length, 3.6)] if nm == "back" else []
            b.storey(s, i * fh, (i + 1) * fh, "stucco", ops)
        if nm == "front":
            for i in range(n):
                z = i * fh + 2.62
                for sg in (-1, 1):                                          # eyebrows run out to the corners
                    a, c = sorted((sg * (cw / 2 + .1), sg * (w + .02)))
                    b.on(s, lambda m: m.box(a, c, -.62, 0, z, z + .13, "trim_paint", .03))
                    b.on(s, lambda m: [m.box(a, c, -.03, 0, z - 1.95 - q * .11, z - 1.90 - q * .11, "trim_paint", .006) for q in range(3)])
        b.on(s, lambda m: (m.box(-s.length / 2, s.length / 2, 0, .25, H, H + .9, "stucco", 0), m.box(-s.length / 2 - .06, s.length / 2 + .06, -.08, .32, H + .9, H + 1.02, "trim_paint", .02)))
    f = _sides(b, -w, w, 0, d)["front"]
    for q, t, z1 in ((cw / 2, .22, H + 1.9), (cw / 2 - .35, .34, H + 2.8)):       # stepped centre bay
        b.on(f, lambda m: [m.box(sg * q - (.30 if sg > 0 else 0), sg * q + (0 if sg > 0 else .30), -t, 0, 0, z1, "stucco", .03) for sg in (-1, 1)])
        b.on(f, lambda m: m.box(-q, q, -t, .5, H + .3, z1, "stucco", .03))
    for x in (-.32, 0, .32):
        b.on(f, lambda m: m.box(x - .05, x + .05, -.62, -.2, H - .4, H + 3.9 - abs(x) * 2, "trim_paint", .02))
    b.on(f, lambda m: [m.box(sg * (w - .05) - .02, sg * (w - .05) + .02, -.10, -.07, .1, H + .8, "neon", 0) for sg in (-1, 1)])
    b.shell.cap(rect(-w, w, 0, d), H, "roof_felt")
    b.height = H + 3.9


@style(width=22, depth=34, wall="stucco", tint=[(.72, .66, .52)], trim=(.52, .48, .40), accent=(.05, .09, .07), use="vacant", rooftop=False)
def dome_church(b):
    """Seaside parish church: ribbed dome with glazed scales on an eight-sided drum, lantern, side chapels with small domes, separate bell tower in three stages."""
    w, d, H = b.width / 2, b.depth, 12.0
    nave = w * .56
    for x0, x1, h in ((-w, -nave, 7.0), (nave, w, 7.0)):                      # aisles
        for nm, s in _sides(b, x0, x1, 1.2, d).items():
            b.storey(s, 0, h, "stucco", [W(x, 3.0, 1.0, 2.2, kind="arched", head="keystone") for x in bays(s.length, 6.0)] if s.length > 20 else [])
            b.band(s, h - .4, "simple", grow=.3)
        b.shell.cap(rect(x0, x1, 1.2, d), h, "roof_felt")
        cx = (x0 + x1) / 2
        for y in (8.0, 15.0, 29.0):
            _dome(b, cx, y, h, (x1 - x0) * .36, .9, 40)
    for nm, s in _sides(b, -nave, nave, 0, d).items():
        ops = [("door", 0, .4, 2.6, 4.6, dict(kind="arched", head="keystone", double=True, glazed=False)), ("window", 0, 7.4, 2.2, 2.8, dict(kind="arched", head="keystone"))] if nm == "front" else [W(x, 8.4, 1.2, 2.0, kind="arched", head="keystone") for x in bays(s.length, 6.0)]
        b.storey(s, 0, H, "stucco", ops)
        b.band(s, H - .6, "classical", scale=1.0, grow=.8 if nm == "front" else 0)
        if nm == "front":
            for x in (-nave + .6, -nave * .45, nave * .45, nave - .6):
                b.on(s, lambda m, x=x: (m.box(x - .40, x + .40, -.22, 0, 0, H - .6, "trim_stone", .02), m.box(x - .52, x + .52, -.32, 0, H - 1.1, H - .6, "trim_stone", .02), m.box(x - .52, x + .52, -.32, 0, 0, .7, "trim_stone", .02)))
    b.extrude([(-nave - .3, H + .2), (nave + .3, H + .2), (0, H + 3.0)], -.35, .5, "stucco")
    for s in (-1, 1):
        b.shell.beam((0, -.45, H + 3.15), (s * (nave + .5), -.45, H + .25), .5, .35, "trim_stone")
    b.gable(nave, .5, d, H, 2.4, .35, .1, "roof_tile", "wall_tint")
    cy, r = d * .64, nave * .98                                              # crossing drum with arched windows and pilasters, then the dome
    n = 8
    ring = [(r * 1.06 * math.cos(PI / 8 + i * PI / 4), cy + r * 1.06 * math.sin(PI / 8 + i * PI / 4)) for i in range(n)]
    from buildings import Frame
    for i in range(n):
        a, c = ring[i], ring[(i + 1) % n]
        f = Frame((a[0] + c[0]) / 2, (a[1] + c[1]) / 2, math.atan2(c[1] - a[1], c[0] - a[0]), math.dist(a, c))
        b.storey(f, H - 1, H + 5.2, "stucco", [W(0, 2.6, 1.1, 2.4, kind="arched", head="keystone", reveal=.4)])
        b.band(f, H + 4.6, "classical", scale=.8, grow=.3)
        b.shell.cyl(a[0], a[1], H - 1, H + 4.7, .38, "trim_stone", 12)
    _dome(b, 0, cy, H + 5.1, r * 1.0, 1.08, 96, ribs=8)
    zt = H + 5.1 + r * 1.08
    b.shell.lathe([(1.25, zt - .5), (1.25, zt + .1), (.95, zt + .2), (.95, zt + 2.2), (1.25, zt + 2.35), (1.2, zt + 2.6), (.9, zt + 3.2), (.35, zt + 3.8), (.12, zt + 4.0), (.10, zt + 4.6), (0, zt + 4.6)], "trim_stone", 20, (0, cy, 0))
    for i in range(6):
        a = i * PI / 3
        b.box(.93 * math.cos(a) - .18, .93 * math.cos(a) + .18, cy + .93 * math.sin(a) - .18, cy + .93 * math.sin(a) + .18, zt + .5, zt + 1.9, "metal_dark", 0)
    b.box(-.05, .05, cy - .05, cy + .05, zt + 4.5, zt + 6.2, "metal_dark", 0)
    b.box(-.45, .45, cy - .05, cy + .05, zt + 5.4, zt + 5.52, "metal_dark", 0)
    tx, ty, q, z = w + 6.5, 2.5, 2.7, 0.0                                     # bell tower stands apart
    for i, h in enumerate((10.0, 6.2, 5.4)):
        k = q * (1 - .09 * i)
        for s in _sides(b, tx - k, tx + k, ty - k, ty + k).values():
            b.storey(s, z, z + h, "stucco", [W(0, 1.3, 1.7, 3.3, kind="arched", head="keystone", reveal=.6)] if i else [W(0, 6.0, .8, 1.3)])
            b.band(s, z + h - .4, "simple", grow=.4)
            for x in (-k + .35, k - .35):
                b.on(s, lambda m, x=x: m.box(x - .28, x + .28, -.12, 0, z + (.6 if i == 0 else .1), z + h - .4, "trim_stone", .015))
        z += h
    b.shell.cap(rect(tx - k, tx + k, ty - k, ty + k), z, "stucco")
    _dome(b, tx, ty, z, k * .82, 1.15, 36)
    b.height = zt + 6.2


def _dome(b, cx, cy, z, r, rise, scales, ribs=0):
    n, k = max(24, scales // 2 * 2 if scales < 60 else 64), 16
    b.shell.lathe([(r + .22, z - .15), (r + .26, z + .12), (r, z + .22)], "trim_stone", n, (cx, cy, 0))
    v, uv = [], []
    rows = max(6, round(scales * .62))
    for j in range(k + 1):
        t = PI / 2 * j / k * .985
        for i in range(n + 1):
            a = 2 * PI * i / n
            v.append((cx + r * math.cos(t) * math.cos(a), cy + r * math.cos(t) * math.sin(a), z + .2 + r * rise * math.sin(t)))
            uv.append((scales * i / n, rows * j / k, 0))
    b.shell.add(v, [(j * (n + 1) + i, j * (n + 1) + i + 1, (j + 1) * (n + 1) + i + 1, (j + 1) * (n + 1) + i) for j in range(k) for i in range(n)], "LM_dome", tuv=uv)
    for i in range(ribs):
        a = PI / 8 + i * 2 * PI / ribs
        b.shell.tube([(cx + (r + .05) * math.cos(t) * math.cos(a), cy + (r + .05) * math.cos(t) * math.sin(a), z + .2 + (r + .05) * rise * math.sin(t)) for t in np.linspace(0, 1.5, 14)], .16, "trim_stone", 8)


@style(width=11, depth=20, floors=3, floor_h=2.7, wall="timber_red", tint=[(.30, .045, .03), (.30, .045, .03), (.60, .56, .48), (.52, .34, .10)], trim=(.75, .73, .68), accent=(.75, .73, .68), use="industry", rooftop=False, stilts=2.6)
def quay_house(b):
    """Harbour warehouse on piles: gable to the water with loading doors one above the other and a hoist beam. `at` z = quay floor minus stilts."""
    p, w, d = b.p, b.width / 2, b.depth
    z0, fh, n = p["stilts"] or 0, p["floor_h"], p["floors"]
    H = z0 + fh * n
    r = b.var
    from buildings_styles import _gable_wall
    for x in np.linspace(-w + .3, w - .3, 6):                                  # piles, some with cross braces, standing 1.5 m in the water
        for y in np.linspace(-1.6, d - .3, 9):
            b.shell.tube([(x + r.uniform(-.04, .04), y, -1.6), (x, y, z0)], .13, "timber_dark", 8)
        b.shell.beam((x, -1.6, .2), (x, 2.0, z0 - .3), .10, .16, "timber_dark")
    b.box(-w - .3, w + .3, -2.0, d + .1, z0 - .28, z0 - .02, "timber_dark", 0)
    for i in range(int((2 * w + .6) / .22)):                                   # quay planks end-on
        b.box(-w - .3 + i * .22, -w - .09 + i * .22, -2.05, 0, z0 - .02, z0 + .03, "timber_dark", 0)
    rise = w * .82
    for nm, s in _sides(b, -w, w, 0, d).items():
        long = nm in ("left", "right")
        for i in range(n):
            ops = [W(x, .85, .95, 1.15) for x in bays(s.length, 3.4)] if long else [("door", 0, .05, 1.8, 2.15, dict(glazed=False, double=True))] + [W(x, .85, .95, 1.15) for x in (-w * .62, w * .62)]
            b.storey(s, z0 + i * fh, z0 + (i + 1) * fh, "timber_red", ops)
        if not long:
            _gable_wall(b, s, H, rise, "timber_red", [W(0, .7, 1.3, 1.5)])
        for x in (-s.length / 2 + .09, s.length / 2 - .09):
            b.on(s, lambda m, x=x: m.box(x - .10, x + .10, -.05, .02, z0, H, "trim_paint", .006))
    b.gable(w, -.5, d + .4, H, rise, .4, .12, "slate", "trim_paint", snow=p["snow"])
    b.box(-.12, .12, -1.7, .3, H + rise - 1.0, H + rise - .72, "timber_dark")      # hoist beam, block and rope
    b.shell.tube([(0, -1.5, H + rise - 1.0), (0, -1.5, z0 + 3.2)], .015, "metal_dark", 5)
    b.shell.cyl(0, -1.5, z0 + 3.0, z0 + 3.25, .10, "metal_dark", 10)
    for x in np.linspace(-w, w, 4):                                            # tyres as fenders
        b.shell.tube([(x + .32 * math.cos(t), -2.12, z0 - .9 + .32 * math.sin(t)) for t in np.linspace(0, 2 * PI, 15)], .10, "metal_dark", 7, False)
    b.height = H + rise


# ---------------------------------------------------------------- bridge
STONE = "limestone"
GREY = C(150, 138, 118, rough=.55, k="out")                                    # paint of the steelwork
ROPE = C(120, 116, 108, rough=.45, metal=.5, k="out")


def _tower(m, H, down, bw=43.0, bd=18.0, ah=35.7, aw=10.29):
    """Stone tower round the road: two pointed arches; road level at z=0, top at H, foot at -down."""
    top_w, dp = bw * .955, bd * .86
    pw = (top_w - 2 * aw) / 3
    for (a, c, za, zb) in ((bw / 2, bd / 2, -down, -down * .52), (bw / 2 - .7, bd / 2 - .5, -down * .52, -1.6)):
        m.box(-a, a, -c, c, za, zb, STONE, .12)
    m.box(-bw / 2 - .1, bw / 2 + .1, -bd / 2 - .1, bd / 2 + .1, -down * .52 - .8, -down * .52, STONE, .1)
    cs = (-(pw + aw) / 2, (pw + aw) / 2)
    pts = [(x, z) for x, z in outline("pointed", aw, ah, 22)]
    arch = pts[2:]                                                             # right springing, up and over, to the left springing
    y0, y1 = -dp / 2, dp / 2
    ztop = H - 5.5
    for sg in (-1, 1):
        y = y0 if sg < 0 else y1

        def quad(q):
            m.add([(x, y, z) for x, z in q], [tuple(range(len(q)))] if sg < 0 else [tuple(reversed(range(len(q))))], STONE)
        edges = [-top_w / 2, cs[0] - aw / 2, cs[0] + aw / 2, cs[1] - aw / 2, cs[1] + aw / 2, top_w / 2]
        for a, c in ((edges[0], edges[1]), (edges[2], edges[3]), (edges[4], edges[5])):
            quad([(a, -1.6), (c, -1.6), (c, ztop), (a, ztop)])
        for cx in cs:
            for (xa, za), (xb, zb) in zip(arch, arch[1:]):
                if abs(xa - xb) > 1e-6:
                    quad([(cx + xb, zb), (cx + xa, za), (cx + xa, ztop), (cx + xb, ztop)])
    for cx in cs:                                                             # reveals and stepped arch rings
        P = [(cx + x, z) for x, z in pts]
        P[0], P[1] = (cx - aw / 2, -1.6), (cx + aw / 2, -1.6)
        m.reveal(P, y0, y1, STONE)
        for sg in (-1, 1):
            y = y0 if sg < 0 else y1
            for (xa, za), (xb, zb) in zip(arch, arch[1:]):
                k = 1.13
                q = [(cx + xa, za), (cx + xa * k, 2 + (za - 2) * 1.028), (cx + xb * k, 2 + (zb - 2) * 1.028), (cx + xb, zb)]
                m.hexa([(x, y, z) for x, z in q] + [(x, y + sg * .35, z) for x, z in q], STONE)
    for s in (-1, 1):
        m.add([(s * top_w / 2, y0, -1.6), (s * top_w / 2, y1, -1.6), (s * top_w / 2, y1, ztop), (s * top_w / 2, y0, ztop)], [(0, 1, 2, 3) if s > 0 else (3, 2, 1, 0)], STONE)
    for x, ww in ((-top_w / 2 + pw / 2, pw), (0, pw), (top_w / 2 - pw / 2, pw)):   # buttresses with three set-offs
        for sg in (-1, 1):
            y = y0 if sg < 0 else y1
            for za, zb, out in ((-1.6, H * .24, 1.9), (H * .24, H * .52, 1.35), (H * .52, ztop, .8)):
                a, c = sorted((y - sg * .1, y + sg * out))
                m.box(x - ww * .33, x + ww * .33, a, c, za, zb, STONE, .10)
                a, c = sorted((y - sg * .1, y + sg * (out + .18)))
                m.box(x - ww * .33 - .18, x + ww * .33 + .18, a, c, zb - .7, zb, STONE, .08)
    for sx in (-1, 1):
        a, c = sorted((sx * (top_w / 2 - .1), sx * (top_w / 2 + .9)))
        for yy in (-dp * .27, dp * .27):
            m.box(a, c, yy - 1.7, yy + 1.7, -1.6, ztop, STONE, .1)
    for out, za, zb in ((.35, ztop, ztop + .9), (.9, ztop + .9, ztop + 1.6), (.15, ztop + 1.6, H - 1.5), (1.15, H - 1.5, H - .8), (.6, H - .8, H)):
        m.box(-top_w / 2 - out, top_w / 2 + out, y0 - out - .5, y1 + out + .5, za, zb, STONE, .10)
    return dp


def suspension_bridge(collection=None, at=(0, 0, 0), yaw=0.0, span=486.3, side=283.5, tower=84.3, clearance=38.7, deck=True, stays=True, lamps=True, width=25.9, flood=9000.0, name="LM_bridge"):
    """Suspension bridge with two stone towers and twin pointed arches. Runs along +Y; `at` = road surface at mid-span, centre line; ground level of the towers is `clearance` below it.
    deck=False leaves the carriageway out where World/road.py supplies it (steel starts 0.45 m below the road). Lamps: emissive beads on the cables 12 m apart (on from dusk to dawn) and eight tower floodlights of `flood` watts, which the caller hides by day. -> dict of objects"""
    import bpy
    from mathutils import Vector
    import buildings_mat as BM
    import stores_build as SB
    col = collection or bpy.context.scene.collection
    tex = dict(pack="", sign="", rects={}, over={})
    H = tower - clearance
    half, W2 = span / 2, width / 2
    mats = dict(org=at, tint=(.25, .205, .155), trim=(.40, .36, .3), accent=(.3, .3, .3), bld=(.4, 1.0, 0.0), win_a=(99.0, 99.0, 0), win_b=(99.0, 99.0, 3000.0))
    out = {}

    def link(n, me):
        o = bpy.data.objects.new(f"{name}_{n}", me)
        o.location, o.rotation_euler.z = at, yaw
        for k, v in mats.items():
            o[k] = [float(x) for x in v]
        col.objects.link(o)
        out[o.name] = o
        return o
    t = Mesh()
    _tower(t, H, clearance)
    for sg, nm in ((-1, "tower_south"), (1, "tower_north")):
        k = Mesh()
        k.merge(t, (0, sg * half, 0))
        link(nm, SB.to_mesh(f"{name}_{nm}", k, tex))
    m, ro = Mesh(), Mesh()
    low = 2.6                                                                # cable at mid-span, above the road
    main = lambda y: low + (H - .6 - low) * (y / half) ** 2
    back = lambda y: (H - .6) + (.5 - H + .6) * (y / side) + -9.0 * 4 * (y / side) * (1 - y / side) * .55
    xs = (-W2 + .55, -4.2, 4.2, W2 - .55)
    for x in xs:
        ro.tube([(x, y, main(y)) for y in np.linspace(-half, half, 61)], .20, ROPE, 8)
        for sg in (-1, 1):
            ro.tube([(x, sg * (half + y), back(y)) for y in np.linspace(0, side, 31)], .20, ROPE, 8)
        pitch = 2.29                                                          # hangers, 7 ft 6 in apart
        for y in np.arange(-half + 12, half - 11, pitch):
            if main(y) > 3.0:
                ro.tube([(x, y, -.6), (x, y, main(y))], .024, ROPE, 3, False)
        for sg in (-1, 1):
            for y in np.arange(12, side - 22, pitch):
                if back(y) > 1.0:
                    ro.tube([(x, sg * (half + y), -.6), (x, sg * (half + y), back(y))], .024, ROPE, 3, False)
            if stays:
                for i in range(1, 17):
                    y = i * 7.4
                    for dr in (-1, 1):
                        ro.tube([(x, sg * half, H - 1.2), (x, sg * half + dr * y, -.4)], .026, ROPE, 3, False)
    link("cables", SB.to_mesh(name + "_cables", ro, tex))
    L0 = half + side
    for x in (-W2, -4.6, 4.6, W2):                                             # stiffening trusses in 4.6 m panels
        h = 2.4 if abs(x) > 5 else 3.4
        for z in (-1.4, h):
            m.box(x - .16, x + .16, -L0, L0, z - .16, z + .16, GREY)
        n = int(2 * L0 / 4.6)
        for i in range(n):
            y = -L0 + i * 4.6
            m.box(x - .09, x + .09, y - .09, y + .09, -1.4, h, GREY)
            m.beam((x, y, -1.3), (x, y + 4.6, h - .1), .08, .12, GREY, (1, 0, 0))
            m.beam((x, y + 4.6, -1.3), (x, y, h - .1), .05, .08, GREY, (1, 0, 0))
    for i in range(int(2 * L0 / 2.29)):
        y = -L0 + i * 2.29
        m.box(-W2, W2, y - .10, y + .10, -1.3, -.48, GREY)
    if deck:
        for s in (-1, 1):
            a, c = sorted((s * 4.9, s * (W2 - .4)))
            m.box(a, c, -L0, L0, -.46, 0, C(52, 52, 54, rough=.85, k="out"))
        m.box(-4.2, 4.2, -L0, L0, 3.5, 3.65, C(140, 112, 80, rough=.8, k="out"))     # raised walk of planks between the roads
        for s in (-1, 1):
            for z in (4.1, 4.4, 4.75):
                m.box(s * 4.2 - .03, s * 4.2 + .03, -L0, L0, z, z + .05, GREY)
    link("steel", SB.to_mesh(name + "_steel", m, tex))
    if lamps:
        b = Mesh()
        for x in (xs[0], xs[3]):
            for y in np.arange(-half + 6, half, 12.0):
                b.lathe([(0, -.16), (.15, -.06), (.15, .08), (0, .18)], C(235, 242, 255, emit=9), 8, (x, y, main(y) + .35))
            for sg in (-1, 1):
                for y in np.arange(6, side - 6, 12.0):
                    b.lathe([(0, -.16), (.15, -.06), (.15, .08), (0, .18)], C(235, 242, 255, emit=9), 8, (x, sg * (half + y), back(y) + .35))
        o = link("beads", SB.to_mesh(name + "_beads", b, tex))
        for a in ("hide_render",):                                            # off by day: the switchboard's hour is minutes-true, so a driver reads it
            d = o.driver_add(a).driver
            q = d.variables.new()
            q.name = "h"
            q.targets[0].id_type, q.targets[0].id = "NODETREE", BM.env_group()
            q.targets[0].data_path = 'nodes["hour"].outputs[0].default_value'
            d.expression = "h < 4.9 or h > 18.6"
        for sg in (-1, 1):                                                    # floodlights on the steel light both faces of each tower
            for dr in (-1, 1):
                for x in (-W2 + 1, W2 - 1):
                    l = bpy.data.lights.new(name + "_flood", "SPOT")
                    l.energy, l.color, l.spot_size, l.shadow_soft_size = flood, (1, .74, .46), 1.5, .4
                    f = bpy.data.objects.new(name + "_flood", l)
                    p = Vector((x, sg * half + dr * 34, 1.0))
                    f.rotation_euler = (Vector((x * .45, sg * half, H * .62)) - p).to_track_quat("-Z", "Y").to_euler()
                    f.parent, f.location, f.visible_glossy = o, p, False
                    col.objects.link(f)
                    out[f.name] = f
    return out


def fish_racks(collection=None, at=(0, 0, 0), yaw=0.0, length=24.0, width=9.0, height=5.2, fish=True, seed=0, name="LM_racks"):
    """Stockfish drying racks of round poles: rows of A-frames with ridge poles and levels of cross poles; cod hang in pairs, tail up. Runs along X."""
    import bpy
    import random
    import stores_build as SB
    col = collection or bpy.context.scene.collection
    r, m = random.Random(seed), Mesh()
    pole = C(136, 126, 112, rough=.85, k="out")
    rows = max(2, round(width / 3.0) + 1)
    j = lambda q=.05: r.uniform(-q, q)
    F = Mesh()
    a = np.array([(0, 0, 0), (.014, .012, -.10), (.030, .026, -.30), (.040, .034, -.46), (.030, .026, -.58), (.012, .008, -.63)])
    tan = [C(160, 134, 100, rough=.6, k="out"), C(120, 96, 68, rough=.6, k="out"), C(184, 162, 128, rough=.6, k="out"), C(138, 118, 92, rough=.6, k="out")]
    levels = [height - .25 - i * .95 for i in range(4) if height - .25 - i * .95 > 1.7]
    n = max(2, round(length / 3.2) + 1)
    for q in range(rows):
        y = -width / 2 + q * width / (rows - 1)
        for i in range(n):
            x = -length / 2 + i * length / (n - 1)
            m.tube([(x + j(), y - .95 + j(), -.1), (x + j(), y + .10, height + .35)], [.075, .05], pole, 7)
            m.tube([(x + .12 + j(), y + .95 + j(), -.1), (x + .12 + j(), y - .10, height + .35)], [.075, .05], pole, 7)
        m.tube([(-length / 2 - .4, y, height), (length / 2 + .4, y + j(), height)], .06, pole, 7)
        for z in levels[1:]:
            for s in (-1, 1):
                yy = y + s * (height - z) * .20
                m.tube([(-length / 2 - .3, yy, z), (length / 2 + .3, yy, z)], .045, pole, 6)
        for i in range(0, n - 1, 3):                                            # long diagonal braces
            x = -length / 2 + i * length / (n - 1)
            m.tube([(x, y - 1.0, 0), (x + 3.2, y - .15, height * .92)], .05, pole, 6)
    for z in levels:
        for i in range(int(length / .42)):
            x = -length / 2 + .2 + i * .42
            m.tube([(x + j(.03), -width / 2 - .3, z + .09), (x + j(.03), width / 2 + .3, z + .09 + j(.02))], .028, pole, 5, False)
            if fish:
                for k in range(int(width / .30)):
                    if r.random() < .16:
                        continue
                    y = -width / 2 + .1 + k * .30 + j(.05)
                    L, c, tw = r.uniform(.70, 1.2), r.choice(tan), r.uniform(-1.4, 1.4)
                    for s in (-1, 1):
                        w0 = np.array([math.cos(tw), math.sin(tw)])
                        base = np.array([x + s * .05, y])
                        v = []
                        for (hw, th, zz) in a:
                            zz = zz * L * 1.15 + .10
                            for sg in (-1, 1):
                                v.append((*(base + w0 * hw * sg * 1.2), z + zz))
                            v.append((*(base + np.array([s, 0]) * th * 1.6), z + zz))
                        f = []
                        for u in range(len(a) - 1):
                            p0, p1 = u * 3, u * 3 + 3
                            f += [(p0, p0 + 2, p1 + 2, p1), (p0 + 2, p0 + 1, p1 + 1, p1 + 2), (p0 + 1, p0, p1, p1 + 1)]
                        m.add(v, f, c)
    o = bpy.data.objects.new(name, SB.to_mesh(name, m, dict(pack="", sign="", rects={}, over={})))
    o.location, o.rotation_euler.z = at, yaw
    for k, v in dict(org=at, bld=(.5, .5, 0)).items():
        o[k] = [float(x) for x in v]
    col.objects.link(o)
    return {o.name: o}
