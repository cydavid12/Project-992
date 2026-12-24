"""Theatre, gothic city blocks, split-spire courthouse and railway station (owner buildings2). No Blender import."""
import math

import numpy as np

from buildings_mesh import rect
from buildings_parts import PARTS
from buildings_styles import BRICKS, DARKS, STONE, W, _mass, _party, _rooftop, _shop_row, _sides, bays, style

HOUSES = ["ORPHEA", "LARKSPUR", "ALDINE", "CALLIOPE", "VESPER", "THE LANTERN", "MAJORAM", "ELDORA"]
PLAYS = [("THE LAST LAMPLIGHTER", "A NEW MUSICAL"), ("NINE GOOD NIGHTS", "FINAL WEEKS"), ("HARBOR SONGS", "EIGHT TIMES A WEEK"), ("THE PAPER MOTH", "OPENS FRIDAY"),
         ("A HOUSE OF RAIN", "STARRING NOBODY YOU KNOW"), ("SMALL HOURS", "MATINEE 2 PM"), ("THE CARTOGRAPHER", "NOW PLAYING"), ("TWELVE BELLS", "HELD OVER")]
GRANITE = [(.095, .092, .09), (.12, .108, .098), (.082, .084, .088)]


@style(width=17, depth=30, floors=4, floor_h=3.9, wall=["limestone", "brick_buff", "brick_red"], tint=[(.42, .37, .29), (.40, .30, .19), (.24, .09, .055)], trim=STONE,
       accent=[(1.0, .16, .08), (1.0, .55, .16), (.20, .62, 1.0), (1.0, .28, .42)], use="hotel", ground="lobby")
def theatre(b):
    p, rng, w, d, wall = b.p, b.rng, b.width / 2, b.depth, b.p["wall"]
    g, fh = 5.2, p["floor_h"]
    H = g + fh * (p["floors"] - 1) + 1.5
    if b.lod == 3:
        return _mass(b, H, 3.2)
    S = _sides(b, -w, w, 0, d)
    f = S["front"]
    house = p["sign"] if isinstance(p["sign"], str) else b.fresh("house", HOUSES)
    play, sub = b.fresh("play", PLAYS)
    front = b.fresh("front", ("arches", "storeys", "fins"))
    b.p["accent"] = b.fresh("neon", [(1.0, .16, .08), (1.0, .55, .16), (.20, .62, 1.0), (1.0, .28, .42), (.35, 1.0, .62)]) if "accent" not in b.given else p["accent"]
    n = max(2, round((b.width - 6) / 2.1))
    doors = [("door", (i - (n - 1) / 2) * 2.0, .02, 1.85, 2.9, dict(double=True, frame="metal_bronze", leaf="metal_bronze", use="shop")) for i in range(n) if abs((i - (n - 1) / 2) * 2.0) < w - 2.6]
    b.storey(f, 0, g, "granite_dark" if rng.random() < .5 else wall, doors)
    edge = max(abs(o[1]) for o in doors) + 1.75
    if b.lod < 3:
        for s in (-1, 1):
            if edge < w - .6:
                b.put(f, "poster_case", s * edge, 1.1, n=b.fresh("bill", range(16)), w=1.0, h=1.5)
    mw = round(min(b.width - 2.2, 13.0), 1)
    b.put(f, "marquee", 0, 3.65, w=mw, d=2.9, h=1.25)
    if b.lod < 3 and p["sign"] is not False:
        half, dd = mw / 2 - .9, 2.9
        for txt, z, size in ((play, 4.55, .56), (sub, 4.04, .34)):
            b.put(f, "sign", 0, z, out=dd + .012, text=txt, size=round(min(size, 2 * half * .92 / (len(txt) * .66)), 2), lit=False, face="bold", depth=.004, mat_name="frame_dark")
        for s in (-1, 1):                                         # the two raked ends
            a, c = np.array([s * mw / 2, 0.0]), np.array([s * half, -dd])
            e, m = (c - a) / np.linalg.norm(c - a), (a + c) / 2
            yaw = math.atan2(e[1], e[0]) if s < 0 else math.atan2(-e[1], -e[0])
            o = np.array([math.sin(yaw), -math.cos(yaw)]) * .014
            for txt, z, size in ((house, 4.55, .44), ("TONIGHT 8 PM", 4.05, .30)):
                b.place("sign", (m[0] + o[0], m[1] + o[1], z), yaw, text=txt, size=round(min(size, 2.6 / (len(txt) * .66)), 2), lit=False, face="bold", depth=.004, mat_name="shop_paint")
    if front == "arches":                                         # great arched windows, spandrels at floor level
        b.wall(f, -w, w, g, H, wall, [(-w * .72, w * .72, g + 1.6, H - 1.2)])
        k = 3 if b.width < 19 else 5
        ww, wh = w * 1.44 / k, round(H - g - 3.4, 1)
        for i in range(k):
            x = -w * .72 + ww * (i + .5)
            b.storey(f, g + 1.6, H - 1.2, wall, [W(x, 0, round(ww - .7, 1), wh, kind="arched", head="keystone", frame="metal_bronze", cols=3, rows=7, reveal=.4, room=(ww + 1, wh + 1, 8), sill_h=.5, pane="pane_lobby", sill=False)], x - ww / 2, x + ww / 2)
            for zz in np.arange(g + 1.6 + 3.4, H - 3.5, fh):
                b.on(f, lambda m: (m.box(x - ww / 2 + .4, x + ww / 2 - .4, .22, .42, zz, zz + .9, "metal_bronze", .02), m.box(x - .5, x + .5, .17, .3, zz + .15, zz + .75, "trim_stone", .02)))
        b.on(f, lambda m: [PARTS["pilaster"](m, b.lod, x=-w * .72 + ww * i, z0=g + 1.0, z1=H - .7) for i in range(k + 1)])
    elif front == "storeys":                                      # palace front: paired windows, swags of ornament, a loggia on top
        b.wall(f, -w, w, g, g + 1.5, wall)
        xs = bays(f.length, 3.1, 1.0)
        n_, z = p["floors"] - 1, g + 1.5
        h = (H - 1.2 - z) / n_
        for q in range(n_):
            topf = q == n_ - 1
            b.storey(f, z, z + h, wall, [W(x, .7, 1.5 if topf else 1.25, round(min(h - 1.1, 2.5), 1), kind="arched" if topf else "casement", head="keystone" if topf else ("pediment", "hood")[q % 2], frame="metal_bronze", rows=3, reveal=.35, use="hotel") for x in xs])
            b.band(f, z - .05, "string")
            z += h
        b.wall(f, -w, w, z, H, wall)
        for x in xs:
            b.on(f, lambda m: [m.lathe([(0, -.16 * r0), (.16 * r0, 0), (0, .16 * r0)], "trim_stone", 8, (x + dx, -.05, H - .95 - abs(dx) * .3)) for dx, r0 in ((-.5, .8), (-.25, 1), (0, 1.3), (.25, 1), (.5, .8))])
    else:                                                         # modern movement: blind wall, tall fins, stepped top, name in lights
        b.wall(f, -w, w, g, H, wall)
        for k in range(-5, 6):
            x, top = k * w * .115, H + 2.2 - abs(k) * .55
            b.on(f, lambda m: m.box(x - .17, x + .17, -.55 + abs(k) * .05, .04, g + 1.5, top, "trim_stone", .03))
            if k % 2 == 0:
                b.on(f, lambda m: m.tube([(x + .36, -.10, g + 1.8), (x + .36, -.10, H - 1.0)], .022, "neon", 6))
        for s in (-1, 1):
            for q in range(3):
                b.on(f, lambda m: m.box(s * w * .82 - .9, s * w * .82 + .9, -.08, .04, g + 2.2 + q * 3.2, g + 4.4 + q * 3.2, "metal_bronze", .02) if g + 4.4 + q * 3.2 < H - 1.4 else None)
    b.band(f, g + .9, "simple")
    b.band(f, H - .7, "classical" if front != "fins" else "deco", scale=1.25)
    b.on(f, lambda m: m.box(-w * .4, w * .4, -.12, .3, H + 1.5, H + 2.5, "trim_stone", .03))
    for s in (-1, 1):
        b.place("parapet_urn", (s * (w - .7), .15, H + 1.6), 0, h=1.3)
    side = rng.choice((-1, 1))
    bh = round(min(H - g + 1.5, 11.0), 1)
    b.put(f, "blade_sign", side * (w - 1.0), g + 1.2, h=bh, d=1.35)
    word = house.replace("THE ", "")
    size = min(.95, (bh - .8) / (len(word) * 1.12))
    for s in (-1, 1):
        for i, ch in enumerate(word):
            z = g + 1.2 + bh - .55 - size * 1.12 * (i + .5)
            b.place("sign", f.at(side * (w - 1.0) + s * .235, z, 1.12), f.yaw + s * math.pi / 2, text=ch, size=round(size, 2), lit=True, face="bold", depth=.03)
    for n_ in ("left", "right", "back"):
        _party(b, S[n_], H, "brick_brown")
    b.flat_roof(-w, w, 0, d, H, 1.5, "brick_brown", front_mat=wall)
    b.box(-w + 1, w - 1, d * .62, d - .3, H, H + 7.0, "brick_brown", 0)      # fly tower
    if rng.random() < .6:
        b.place("billboard", (0, 2.2, H + 1.0), 0, w=round(b.width * .62, 1), h=4.2, n=b.fresh("bill", range(16)))
    _rooftop(b, -w, w, 5, d * .6, H, ["hvac", "hvac", "bulkhead", "vent"])
    b.height = H + 7


def _buttresses(b, s, xs, z1, mat, deep=.7, wide=.8, pin=4.0, z0=0.0):
    """Stepped piers between bays, each ending in a pinnacle."""
    for x in xs:
        def fn(m):
            for k, (a, c, o) in enumerate(((0, .38, 1.0), (.38, .72, .72), (.72, 1.0, .46))):
                za, zc = z0 + (z1 - z0) * a, z0 + (z1 - z0) * c
                m.box(x - wide / 2, x + wide / 2, -deep * o, .02, za, zc, mat, .02 if b.lod == 0 else 0, skip=("+y",))
                nx = (.72, .46, 0)[k]
                m.hexa([(x - wide / 2 - .04, -deep * o - .05, zc), (x + wide / 2 + .04, -deep * o - .05, zc), (x + wide / 2 + .04, 0, zc), (x - wide / 2 - .04, 0, zc),
                        (x - wide / 2 - .02, -deep * nx, zc + .45), (x + wide / 2 + .02, -deep * nx, zc + .45), (x + wide / 2 + .02, 0, zc + .46), (x - wide / 2 - .02, 0, zc + .46)], "trim_stone")
        b.on(s, fn)
        b.put(s, "pinnacle", x, z1 - .2, out=.12, h=pin, w=round(wide * 1.05, 2))


@style(width=24, depth=20, floors=6, floor_h=4.1, wall="granite_dark", tint=GRANITE, trim=[(.17, .155, .14), (.21, .19, .165)], accent=DARKS, use="office", ground=["shop", "door", "door"])
def gothic(b):
    p, rng, w, d, fh, wall = b.p, b.rng, b.width / 2, b.depth, b.p["floor_h"], b.p["wall"]
    g = 6.0
    H = g + fh * (p["floors"] - 1)
    if b.lod == 3:
        _mass(b, H, 2.4)
        b.gable(d / 2, -w, w, H, d * .42, .2, .1, "slate", "trim_stone", axis="x", cy=d / 2)
        return
    for n, s in _sides(b, -w, w, 0, d).items():
        if n in p["blank"]:
            _party(b, s, H, "brick_brown")
            continue
        k = max(1, round(s.length / 4.8))
        pitch = s.length / k
        xs = [-s.length / 2 + pitch * (i + .5) for i in range(k)]
        mid = k // 2
        if n == "front" and p["ground"] == "shop":
            _shop_row(b, s, g, wall, "left")
        else:
            b.storey(s, 0, g, wall, [("door", x, .05, 2.4, 4.6, dict(kind="pointed", double=True, glazed=False, head="keystone", leaf="timber_dark", frame="metal_bronze", use="shop")) if n == "front" and i == mid
                                     else W(x, 1.0, 2.3, 4.0, kind="pointed", head="keystone", frame="metal_bronze", reveal=.45, cols=3, rows=3, use="shop") for i, x in enumerate(xs)])
        b.band(s, g - .35, "simple", grow=.1)
        for q in range(p["floors"] - 1):
            z = g + q * fh
            topf = q == p["floors"] - 2
            ops = []
            for x in xs:
                for o in (-.78, .78):
                    ops.append(W(x + o, .8, 1.05, 2.75 if topf else 2.5, kind="pointed" if q in (0, p["floors"] - 2) else "casement", head="keystone" if topf else "hood" if q == 0 else "flat", cols=2, rows=3, reveal=.38, frame="frame_dark"))
            b.storey(s, z, z + fh, wall, ops)
        b.band(s, H - .45, "classical", scale=1.0, brackets=True, grow=.1)
        edges = [-s.length / 2 + pitch * i for i in range(k + 1)]
        _buttresses(b, s, edges[1:-1] + [edges[0] + .42, edges[-1] - .42], H + .8, wall)
        if n == "front":
            for x in edges[1:-1]:
                b.put(s, "gargoyle", x, H - .5, out=.45)
            for x in (xs[mid] - 1.9, xs[mid] + 1.9):
                b.put(s, "wall_lamp", x, 3.0)
    b.flat_roof(-w, w, 0, d, H, 1.0, wall)
    r = min(7.0, d * .36)                                         # steep slate roof with gabled dormers
    b.gable(d / 2 - 1.2, -w + .3, w - .3, H + .1, r * 1.25, .05, .12, "slate", "trim_stone", axis="x", cy=d / 2)
    slope = r * 1.25 / (d / 2 - 1.2)
    for x in np.linspace(-w + 3.2, w - 3.2, max(2, round(b.width / 5.5))):
        y0, z0 = 2.2, H + .1
        b.box(x - .9, x + .9, y0, y0 + 2.6, z0, z0 + 2.7, "trim_stone", 0)
        b.place("window", (x, y0 - .02, z0 + .6), 0, w=1.1, h=1.8, kind="pointed", wall="trim_stone", reveal=.03, sill=False, frame="frame_dark", lod=1)
        b.gable(1.0, y0 - .25, y0 + 2.6 + 1.9 / max(.5, slope), z0 + 2.7, 1.9, .12, .08, "slate", "trim_stone", cx=x)
        b.shell.add([(x - 1.0, y0 - .02, z0 + 2.7), (x + 1.0, y0 - .02, z0 + 2.7), (x, y0 - .02, z0 + 4.6)], [(0, 1, 2)], "trim_stone")
    for x in (-w + 1.6, w - 1.6):
        b.place("chimney", (x, d * .5, H + r * 1.15), 0, wall="brick_brown", w=1.4, d=.8, h=2.6, pots=4)
    b.height = H + r * 1.3 + 2


def _spire(b, cx, cy, half, z0, h, mat="slate", n=4, lean=0.0, crockets=True):
    """Pyramid spire with crocketed edges and a finial."""
    a = np.arange(n) * 2 * math.pi / n + math.pi / n
    rr = half / math.cos(math.pi / n)
    v = [(cx + rr * math.cos(t), cy + rr * math.sin(t), z0) for t in a] + [(cx + lean, cy, z0 + h)]
    b.shell.add(v, [(i, (i + 1) % n, n) for i in range(n)], mat)
    tip = np.array(v[-1])
    for q in v[:-1] if crockets else ():
        q = np.array(q)
        b.shell.beam(q, tip, .16, .16, "trim_stone")
        if b.lod < 3:
            for t in np.linspace(.08, .9, max(4, int(h / 1.6))):
                x, y, z = q + (tip - q) * t
                k = .24 * (1 - t * .6)
                b.shell.lathe([(0, z - k), (k * .8, z), (0, z + k)], "trim_stone", 5, (x, y, 0))
    b.shell.lathe([(.05, z0 + h - .4), (.05, z0 + h + 2.2), (0, z0 + h + 2.3)], "metal_dark", 5, (tip[0], tip[1], 0))


@style(width=28, depth=28, floors=18, floor_h=4.0, wall="limestone", tint=[(.20, .185, .16), (.155, .15, .145), (.24, .21, .175)], trim=[(.25, .23, .20)], accent=[(1.0, .62, .28), (1.0, .50, .2)], use="office", ground="door")
def gothic_tower(b):
    """Stone skyscraper: vertical piers, two setbacks with pinnacles, lit lantern and a crocketed spire."""
    p, rng, w, d, fh, wall = b.p, b.rng, b.width / 2, b.depth, b.p["floor_h"], b.p["wall"]
    g = 8.0
    H = p.get("height") or g + fh * p["floors"] * 1.5
    H = max(H, 46.0)
    tiers, z = [], 0.0
    for frac, k in ((.52, 1.0), (.74, .80), (.88, .56)):
        z1 = round((H * frac - g) / fh) * fh + g
        tiers.append((w * k, d * k / 2, z, z1))
        z = z1
    cy = d / 2
    for t, (hx, hy, za, zb) in enumerate(tiers):
        x0, x1, y0, y1 = -hx, hx, cy - hy, cy + hy
        z = za
        if t == 0 and b.lod < 3:
            for n, s in _sides(b, x0, x1, y0, y1).items():
                k = max(1, round(s.length / 5.6))
                xs = [-s.length / 2 + s.length * (i + .5) / k for i in range(k)]
                b.storey(s, 0, g, wall, [] if n in p["blank"] else [("door", x, .05, 2.6, 5.2, dict(kind="pointed", double=True, head="keystone", frame="metal_bronze", leaf="metal_bronze", use="shop")) if n == "front" and i == k // 2 else W(x, 1.0, 2.8, 5.4, kind="pointed", head="keystone", frame="metal_bronze", cols=3, rows=4, reveal=.5, use="shop") for i, x in enumerate(xs)])
                b.band(s, g - .4, "classical", grow=.6)
            z = g
        if b.lod < 2 and t == 0:                                  # modelled windows on the first floors
            zt = z + fh * min(7, int((zb - z) / fh))
            for n, s in _sides(b, x0, x1, y0, y1).items():
                if n in p["blank"]:
                    b.wall(s, -s.length / 2, s.length / 2, z, zt, "brick_brown")
                    continue
                for zz in np.arange(z, zt - .1, fh):
                    b.storey(s, zz, zz + fh, wall, [W(x, .8, 1.15, 2.6, kind="casement", rows=3, frame="frame_dark", reveal=.35, room=(4, 3.2, 6)) for x in bays(s.length, 2.3, .9)])
            z = zt
        b.far(rect(x0, x1, y0, y1), z, zb, 2.3, fh, 1)
        for n, s in _sides(b, x0, x1, y0, y1).items():
            k = max(2, round(s.length / 4.6))
            for i in range(k + 1):
                x = -s.length / 2 + s.length * i / k
                x = min(max(x, -s.length / 2 + .3), s.length / 2 - .3)
                b.on(s, lambda m: m.box(x - .3, x + .3, -.55 if i % 2 == 0 else -.32, .02, g if t == 0 else za, zb + .9, wall, .03 if b.lod == 0 else 0))
                b.put(s, "pinnacle", x, zb + .6, out=.05, lod=b.lod if b.lod < 3 else 2, h=5.2 if i % 2 == 0 else 3.4, w=.9 if i % 2 == 0 else .65)
            b.on(s, lambda m: m.box(-s.length / 2, s.length / 2, -.25, .3, zb - .3, zb + .9, "trim_stone", 0))
            if b.lod < 3:                                         # floodlamps on every ledge
                for x in np.linspace(-s.length * .36, s.length * .36, 4):
                    b.on(s, lambda m: m.box(x - .3, x + .3, -.7, -.5, zb + .1, zb + .22, "lamp_warm"))
        b.shell.cap(rect(x0, x1, y0, y1), zb, "roof_felt")
    q = min(tiers[-1][0], tiers[-1][1]) * .62                     # lantern stage
    z0, z1 = tiers[-1][3], H
    b.far(rect(-q, q, cy - q, cy + q), z0, z1, q * 2 / 3, z1 - z0, 3)
    for sx in (-1, 1):
        for sy in (-1, 1):
            b.box(sx * q - .45, sx * q + .45, cy + sy * q - .45, cy + sy * q + .45, z0, z1 + .6, wall, 0)
            b.place("pinnacle", (sx * q, cy + sy * q, z1 + .4), 0, lod=min(b.lod, 2), h=6.0, w=1.1)
    b.shell.cap(rect(-q, q, cy - q, cy + q), z1, "slate")
    hs = max(14.0, H * .22)
    _spire(b, 0, cy, q * .92, z1, hs, "slate")
    b.place("beacon", (0, cy, z1 + hs + 2.2))
    b.height = z1 + hs + 2.7


@style(width=46, depth=34, floors=1, wall="granite_dark", tint=GRANITE, trim=[(.20, .185, .165)], accent=[(1.0, .60, .26)], use="office", height=78.0)
def courthouse(b):
    """Dark granite courthouse. Its single spire is cloven from tip to lantern; a lit bridge joins the halves."""
    p, w, d, wall, top = b.p, b.width / 2, b.depth, b.p["wall"], b.p["height"]
    H, t, far = 17.0, 7.5, b.lod == 3
    st = 2.2                                                      # raised main floor
    for n, s in _sides(b, -w, w, 0, d).items():
        k = max(3, round(s.length / 5.4))
        pitch = s.length / k
        xs = [-s.length / 2 + pitch * (i + .5) for i in range(k)]
        if n in p["blank"]:
            _party(b, s, H, wall)
            continue
        front = n == "front"
        xs = [x for x in xs if not front or abs(x) > t + 1.2]
        low = [] if far else [W(x, .6, 1.5, 1.2, kind="segmental", sill=False, frame="metal_dark", cols=4) for x in xs]
        b.storey(s, 0, st, wall, low)
        b.storey(s, st, H, wall, [W(x, 1.6, 2.6, 7.6, kind="pointed", head="keystone", frame="metal_bronze", cols=3, rows=6, reveal=.6, room=(6, 8, 9), sill_h=1.0, use="hotel") for x in xs])
        b.band(s, st - .1, "simple", grow=.2)
        b.band(s, H - .8, "classical", scale=1.5, grow=.6)
        e = [-s.length / 2 + pitch * i for i in range(k + 1)]
        _buttresses(b, s, [x for x in e if not front or abs(x) > t + .9], H + .8, wall, 1.1, 1.0, 5.5)
    b.gable(d / 2 - 1, -w + 1, w - 1, H, d * .36, .2, .15, "slate", "trim_stone", axis="x", cy=d / 2)
    for x, o in ((-w + 1, 1), (w - 1, 0)):
        b.shell.add([(x, 1, H), (x, d - 1, H), (x, d / 2, H + d * .36)], [(0, 2, 1) if o else (0, 1, 2)], wall)
    # tower: portal, rose, belfry
    zt, y0, y1 = top * .52, -2.4, -2.4 + 2 * t
    cy = (y0 + y1) / 2
    for n, s in _sides(b, -t, t, y0, y1).items():
        b.storey(s, 0, H, wall, [("door", 0, st, 4.4, 8.2, dict(kind="pointed", double=True, glazed=False, head="keystone", reveal=1.1, leaf="timber_dark", frame="metal_bronze", use="hotel"))] if n == "front" else [])
        b.storey(s, H, H + 11, wall)
        if n != "back":
            b.put(s, "rose", 0, H + 5.0, r=3.2)
        b.storey(s, H + 11, zt, wall, [W(x, 1.2, 2.3, round(zt - H - 13.2, 1), kind="pointed", head="keystone", frame="metal_dark", cols=2, rows=5, reveal=.8, use="hotel") for x in (-3.0, 0, 3.0)])
        for z in (H - .4, H + 10.6, zt - .6):
            b.band(s, z, "classical", scale=1.1, grow=.8)
        _buttresses(b, s, [-t + .6, t - .6], zt + .6, wall, 1.2, 1.2, 8.0)
        if n == "front":
            for x in (-t + 2.1, t - 2.1):
                b.put(s, "wall_lamp", x, st + 3.0, kind="lantern", watts=30.0)
            for x in (-t * .5, t * .5):
                b.put(s, "gargoyle", x, zt - .3, out=.4, L=1.6)
    b.shell.cap(rect(-t, t, y0, y1), zt, "roof_felt")
    hs, gap = top - zt, 1.3
    for s in (-1, 1):                                             # the two halves lean a little away from each other
        r = t * .86
        q = [(s * gap, cy - r), (s * r, cy - r), (s * r, cy + r), (s * gap, cy + r)]
        tip = np.array([s * (gap + 2.6), cy + s * 3.4, zt + hs * (1.0 if s > 0 else .80)])      # split on the diagonal, so it reads from every street
        v = [(*u, zt) for u in q] + [tuple(tip), (s * (gap + .4), cy + s * 1.2, zt + hs * .45)]
        f = [(0, 1, 4), (1, 2, 4), (2, 3, 4), (0, 4, 5), (3, 5, 4), (0, 5, 3)]
        b.shell.add(v, f if s > 0 else [u[::-1] for u in f], "slate")
        for u in q:
            a = np.array((*u, zt))
            b.shell.beam(a, tip, .24, .24, "trim_stone")
            for k in np.linspace(.06, .92, 14 if not far else 5):
                x, y, z = a + (tip - a) * k
                e = .36 * (1 - k * .6)
                b.shell.lathe([(0, z - e), (e * .8, z), (0, z + e)], "trim_stone", 5, (x, y, 0))
        b.shell.lathe([(.06, tip[2] - .5), (.06, tip[2] + 3), (0, tip[2] + 3.1)], "metal_dark", 5, (tip[0], tip[1], 0))
    for k, z in enumerate((.10, .26, .40)):                       # lit bridges in the cleft
        zz = zt + hs * z
        b.box(-gap - 1.0, gap + 1.0, cy - 1.0 + .2 * k, cy + 1.0 - .2 * k, zz, zz + .25, "trim_stone", 0)
        b.box(-gap * .8, gap * .8, cy - .5, cy + .5, zz + .3, zz + 1.6, "sign_lit", 0)
    b.light((0, cy - 3, zt + hs * .2), dir=(0, -1, 0), color=(1, .62, .28), watts=160, size=3.0, kind="clock")
    n = 13                                                        # steps the full width of the portal
    for i in range(n):
        b.box(-6.2 - i * .28, 6.2 + i * .28, y0 - 2.2 - i * .36, y0 + .02, 0, st * (n - i) / n, "trim_stone", .015)
    b.box(-5.6, 5.6, y0 - 2.0, y0 + .02, 0, st + .02, "trim_stone", .02)
    for s in (-1, 1):
        b.box(s * 11.4 - .9, s * 11.4 + .9, y0 - 6.4, y0 - 1.0, 0, 2.6, wall, .05)
        b.shell.lathe([(.35, 2.6), (.3, 2.9), (.12, 3.2), (.10, 5.4), (.2, 5.5)], "metal_bronze", 12, (s * 11.4, y0 - 5.4, 0))
        b.shell.lathe([(0, 5.5), (.34, 5.7), (.40, 6.0), (.30, 6.3), (0, 6.42)], "lamp_warm", 14, (s * 11.4, y0 - 5.4, 0))
        b.light((s * 11.4, y0 - 5.4, 6.0), dir=(0, 0, -1), color=(1, .66, .36), watts=60, size=.7, kind="lamp")
    b.height = top + 3


@style(width=64, depth=30, floors=1, wall="limestone", tint=[(.30, .265, .21), (.25, .235, .20)], trim=[(.36, .325, .265)], accent=[(1.0, .62, .30)], use="hotel", height=24.0)
def station(b):
    """Railway terminus: one great arched window over a row of doors, stair towers with clocks, iron and glass canopy, train shed behind."""
    p, w, d, H, wall = b.p, b.width / 2, b.depth, b.p["height"], b.p["wall"]
    far, tw = b.lod == 3, 5.0
    cw = w * .42
    S = _sides(b, -w, w, 0, d)
    f = S["front"]
    zd = 5.4
    n = max(3, round(2 * cw / 3.6))
    b.storey(f, 0, zd, "granite_dark", [("door", -cw + 2 * cw * (i + .5) / n, .02, 2.5, 3.5, dict(double=True, frame="metal_bronze", leaf="metal_bronze", use="shop")) for i in range(n)], -cw, cw)
    r = cw - 1.6
    ah = min(H - zd - 2.4, r + 3.0)
    b.storey(f, zd, H, wall, [W(0, 1.0, round(2 * r, 1), round(ah, 1), kind="arched", head="keystone", frame="metal_dark", cols=11, rows=7, reveal=.9, sill=False, room=(2 * cw, H, 24), sill_h=1.0, use="shop", pane="pane_lobby")], -cw, cw)
    for s in (-1, 1):
        x0, x1 = (cw, w) if s > 0 else (-w, -cw)
        xs = [x0 + (x1 - x0) * (i + .5) / 4 for i in range(4)]
        xs = [x for x in xs if abs(x) > cw + tw - .6]
        b.storey(f, 0, zd, "granite_dark", [W(x, .9, 2.0, 3.6, kind="arched", head="keystone", frame="metal_bronze", rows=3, use="shop") for x in xs], x0, x1)
        b.storey(f, zd, H * .74, wall, [W(x, 1.6, 1.9, 5.6, kind="arched", head="keystone", frame="metal_dark", cols=3, rows=5, reveal=.4, room=(6, 7, 9)) for x in xs], x0, x1)
        b.wall(f, x0, x1, H * .74, H * .74 + 1.2, wall)
        b.box(x0, x1, -.35, .3, H * .74 + 1.1, H * .74 + 1.45, "trim_stone", .02)
        c, zt = s * (cw + tw / 2 - .4), H + 9.0                   # clock towers
        for sd in _sides(b, c - tw / 2, c + tw / 2, -.9, -.9 + tw).values():
            b.storey(sd, 0, H, wall, [W(0, H * .42, 1.2, 4.2, kind="arched", head="keystone", frame="metal_dark", rows=4), W(0, H * .72, 1.2, 3.4, kind="arched", head="keystone", frame="metal_dark", rows=4)] if not far else [])
            b.storey(sd, H, zt, wall)
            b.put(sd, "clock_face", 0, H + 3.6, r=1.55)
            for z in (H - .4, zt - .5):
                b.band(sd, z, "classical", scale=1.0, grow=.8)
            b.on(sd, lambda m: [m.box(q * (tw / 2 - .35) - .35, q * (tw / 2 - .35) + .35, -.16, 0, 0, zt, "trim_stone", .02 if b.lod == 0 else 0) for q in (-1, 1)])
        b.shell.lathe([(tw * .72, zt + .3), (tw * .70, zt + .6), (tw * .60, zt + 2.0), (tw * .36, zt + 3.6), (.8, zt + 4.4), (.7, zt + 6.0), (.95, zt + 6.1), (0, zt + 7.6)], "accent_roof", 8, (c, -.9 + tw / 2, 0))
        b.shell.lathe([(.05, zt + 7.4), (.04, zt + 10), (0, zt + 10.1)], "metal_dark", 5, (c, -.9 + tw / 2, 0))
    b.band(f, H - .6, "classical", scale=1.0, grow=-2 * (w - cw))
    arc = [(cw * math.cos(t), 3.6 * math.sin(t)) for t in np.linspace(0, math.pi, 25)]
    b.extrude([(x, z + H + .2) for x, z in arc], 0, .7, wall)
    b.on(f, lambda m: [m.box(x - .55, x + .55, -.35, 0, zd - .2, H - .6, "trim_stone", .03 if b.lod == 0 else 0) for x in (-cw + .55, cw - .55)])
    name = p["sign"] if isinstance(p["sign"], str) else "HARBOUR TERMINUS"
    if p["sign"] is not False and not far:
        b.put(f, "sign", 0, zd + .42, out=.03, text=name, size=.62, lit=True, face="wide", depth=.05)
    b.on(f, lambda m: PARTS["glass_canopy"](m, min(b.lod, 2), w=2 * cw - 1.0, d=4.4, z=4.5))
    for x in np.linspace(-cw + 2, cw - 2, 6):
        b.light((x, -2.4, 4.2), dir=(0, 0, -1), color=(1, .70, .42), watts=60, size=1.2, kind="canopy")
    for s in ("left", "right"):
        if s in p["blank"]:
            _party(b, S[s], H * .74 + 1.2, "brick_brown")
        else:
            b.storey(S[s], 0, H * .74 + 1.2, wall, [W(x, 5.0, 2.2, 6.5, kind="arched", head="keystone", frame="metal_dark", cols=3, rows=5) for x in bays(S[s].length, 5.0, 2.0)] if not far else [])
    b.wall(S["back"], -w, w, 0, H * .74 + 1.2, "brick_brown")
    b.shell.cap(rect(-w, w, 0, d), H * .74 + .4, "gravel")
    ribs = np.linspace(0, math.pi, 21)                            # glazed barrel roof over the concourse
    pr = [((cw - .3) * math.cos(t), H * .74 + (H * .30) * math.sin(t)) for t in ribs]
    m = len(pr)
    b.shell.add([(x, y, z) for y in (.7, d) for x, z in pr], [(i + m, i + m + 1, i + 1, i) for i in range(m - 1)] + [tuple(range(m, 2 * m))[::-1]], "glass_dark")
    for y in np.arange(1.0, d, 2.6):
        b.shell.tube([(x, y, z + .05) for x, z in pr], .09, "metal_dark", 4, caps=False)
    b.height = H + 19


def _register():
    from buildings_parts import part

    @part
    def pilaster(m, lod, x=0.0, z0=0.0, z1=6.0, w=.6, mat="trim_stone"):
        m.box(x - w / 2, x + w / 2, -.16, 0, z0, z1, mat, .02 if lod == 0 else 0, skip=("+y",))
        for a, c, o in ((z0, z0 + .3, .08), (z1 - .45, z1 - .3, .05), (z1 - .22, z1, .10)):
            m.box(x - w / 2 - o, x + w / 2 + o, -.16 - o, 0, a, c, mat, .015 if lod == 0 else 0, skip=("+y",))

    @part
    def glass_canopy(m, lod, w=20.0, d=4.4, z=4.5):
        """Iron ribs, thin glass and a row of lamps."""
        n = max(3, round(w / 2.0))
        m.add([(-w / 2, 0, z + .9), (w / 2, 0, z + .9), (w / 2, -d, z), (-w / 2, -d, z)], [(0, 3, 2, 1)], "glass_rail")
        for i in range(n + 1):
            x = -w / 2 + w * i / n
            m.beam((x, 0, z + .86), (x, -d, z - .04), .06, .14, "metal_dark")
            if lod < 2:
                m.tube([(x, 0, z - .7), (x, -d * .35, z + .15), (x, -d * .6, z + .3)], .03, "metal_dark", 5)
                if i % 2:
                    m.lathe([(0, z - .55), (.13, z - .45), (.15, z - .3), (.05, z - .2), (0, z - .2)], "lamp_warm", 10, (x, -d * .62, 0))
        m.box(-w / 2, w / 2, -d - .06, -d + .02, z - .22, z + .08, "metal_dark", .01 if lod == 0 else 0)
        for i in range(int(w / .35) if lod == 0 else 0):         # cast fringe
            x = -w / 2 + .17 + i * .35
            m.add([(x - .14, -d - .05, z - .22), (x + .14, -d - .05, z - .22), (x, -d - .05, z - .42)], [(0, 2, 1)], "metal_dark")


_register()
