"""Building styles (owner w25). Each is f(b) filling a Building; no Blender import. Lists in DEFAULTS are seeded choices."""
import math

import numpy as np

from buildings_mesh import offset_path, rect, rounded_rect
from buildings_parts import PARTS
from buildings_shops import RESORT, TRADES

STYLES, DEFAULTS = {}, {}

BRICKS = [(.235, .075, .042), (.19, .062, .040), (.27, .115, .068), (.155, .070, .050), (.30, .165, .10)]
BROWNSTONE = [(.150, .078, .050), (.175, .092, .058), (.120, .066, .046), (.30, .245, .185)]
STONE = [(.44, .40, .33), (.36, .33, .28), (.50, .46, .39)]
DARKS = [(.022, .05, .032), (.045, .012, .010), (.014, .014, .015), (.018, .028, .055), (.10, .085, .055)]
SHOP_NAMES = ["DELI", "HARDWARE", "BAKERY", "FLOWERS", "BOOKS", "CORNER CAFE", "LAUNDRY", "TAILOR", "PIZZA", "RECORDS", "PHARMACY", "NOODLES", "SHOE REPAIR", "GROCERY", "BARBER", "COFFEE"]
SIGN_COL = [(1.0, .72, .42), (1.0, .10, .05), (.95, .92, .80), (.10, .85, .55), (.25, .55, 1.0), (1.0, .45, .08)]


def style(**defaults):
    def deco(fn):
        STYLES[fn.__name__], DEFAULTS[fn.__name__] = fn, defaults
        return fn
    return deco


def bays(L, pitch, margin=.7):
    n = max(1, int((L - 2 * margin) / pitch + .35))
    step = (L - 2 * margin) / n
    return [-L / 2 + margin + step * (i + .5) for i in range(n)]


def W(x, up, w, h, /, **kw):
    return ("window", x, up, w, h, kw)


def _sides(b, x0, x1, y0, y1):
    from buildings import sides
    return sides(x0, x1, y0, y1)


def _mass(b, H, cw=2.2, ch=None, kind=1, base=4.2):
    """LOD 3: shaded box with roof and cornice line."""
    w, d = b.width / 2, b.depth
    b.far(rect(-w, w, 0, d), 0, H, cw, ch or b.p["floor_h"], kind)
    b.shell.cap(rect(-w, w, 0, d), H, "roof_felt")
    b.box(-w - .3, w + .3, -.35, d + .1, H - .6, H + .3, "trim_stone", 0)
    b.height = H + .3


def _rooftop(b, x0, x1, y0, y1, z, pool, n=None):
    """Scatter roof equipment away from the edges; the first pieces of `pool` are always placed."""
    if not b.p["rooftop"] or b.lod > 2:
        return
    pool = list(b.p["rooftop"]) if isinstance(b.p["rooftop"], (list, tuple)) else pool
    used = []
    for k, name in enumerate(pool if n is None else pool[:n]):
        r = {"water_tower": 2.2, "bulkhead": 2.1, "hvac": 1.5, "duct": 1.6, "skylight": 1.4, "solar_thermal": 1.2}.get(name, .6)
        for _ in range(12):
            if x1 - x0 < 2 * r + .8 or y1 - y0 < 2 * r + .8:
                break
            x, y = b.rng.uniform(x0 + r + .4, x1 - r - .4), b.rng.uniform(y0 + r + .4, y1 - r - .4)
            if all(math.hypot(x - u, y - v) > r + q for u, v, q in used):
                used.append((x, y, r))
                kw = dict(wall="brick_brown") if name in ("bulkhead", "chimney") else {}
                turn = b.rng.choice((0, math.pi / 2, math.pi))
                if name == "water_tower":
                    rr = b.var.choice((1.45, 1.7, 1.95))
                    kw = dict(r=rr, h=b.var.choice((3.0, 3.6, 4.1)), legs=b.var.choice((2.4, 3.2, 4.6)))
                b.place(name, (x, y, z), turn, **kw)
                break
    b.roofs.append((x0, x1, y0, y1, z, used))


def _party(b, f, H, wall):
    """Blank side or back wall in common brick."""
    b.wall(f, -f.length / 2, f.length / 2, 0, H, wall)


def _shop_row(b, fr, z1, wall, door_at=None, x0=None, x1=None):
    """Shopfronts filling a facade, with a residents' door at one end when door_at is 'left' or 'right'."""
    rng = b.rng
    x0, x1 = -fr.length / 2 if x0 is None else x0, fr.length / 2 if x1 is None else x1
    ops, a, c = [], x0 + .3, x1 - .3
    if door_at:
        dw = 1.15
        x = a + dw / 2 + .1 if door_at == "left" else c - dw / 2 - .1
        ops.append(("door", x, 0, dw, min(2.9, z1 - .8), dict(frame="frame_dark", use="hotel", head="flat")))
        a, c = (x + dw / 2 + .35, c) if door_at == "left" else (a, x - dw / 2 - .35)
        b.put(fr, "wall_lamp", x + .85 * (1 if door_at == "left" else -1), 2.6)
    n = max(1, round((c - a) / 6.2))
    for i in range(n):
        p, q = a + (c - a) * i / n + (.18 if i else 0), a + (c - a) * (i + 1) / n - (.18 if i < n - 1 else 0)
        w, h = round((q - p) * 5) / 5, min(z1 - .45, 3.7)
        x = (p + q) / 2
        shut = rng.random() < .12
        if shut:
            ops.append(("garage_door", x, 0, w, h, dict(leaf="metal_galv")))
            if b.lod == 0:
                b.put(fr, "pavement", x, 0, kind=b.var.choice(("bags", "bins")), seed=b.var.randrange(8), w=1.6)
            continue
        ops.append(("shopfront", x, 0, w, h, dict(awning_d=rng.choice((0.0, 0.0, 1.2)), frame=rng.choice(("frame_dark", "metal_bronze", "frame_white")), riser=rng.choice((.35, .55)), use="shop")))
        name = b.p["sign"] if isinstance(b.p["sign"], str) else rng.choice(SHOP_NAMES)
        var = b.var
        trade, name = shop_trade(b, name)
        ops[-1][5].update(trade=trade, seed=var.randrange(1000))
        aw = ops[-1][5]["awning_d"]
        if b.p["sign"] is not False and b.lod < 3:
            face, lit = rng.choice(("wide", "bold", "script")), rng.random() < .6
            size = min(.40, w * .80 / (len(name) * .78))
            b.put(fr, "sign", x, h - .34, out=.115, text=name, size=round(size, 2), lit=lit, face=face, depth=.02)
            if b.lod == 0 and var.random() < .55:                 # blade sign readable from the road
                side = x + (w / 2 - .25) * var.choice((-1, 1))
                b.put(fr, "blade_box", side, h + .12, w=.78, h=.56, use="shop")
                short = name if len(name) < 9 else name.split()[-1] if len(name.split()[-1]) > 3 else name.split()[0]
                for s in (-1, 1):
                    q = fr.at(side + s * .058, h + .40, .51)
                    b.place("sign", q, fr.yaw + s * math.pi / 2, text=short, size=round(min(.24, .66 / (len(short) * .74)), 2), lit=False, face="bold", depth=.004, mat_name="frame_dark")
            if b.lod == 0 and var.random() < .4:                  # neon just inside the glass
                b.put(fr, "sign", x + w * var.choice((-.32, .32)), h - 1.55, out=-.20, text=var.choice(("OPEN", "OPEN", "24 HRS", "COME IN", "HOT", "SALE")), size=.17, lit=True, face="script", depth=.006, mat_name="neon")
        from buildings_dress import KERB_BY_TRADE
        kind = var.choice(KERB_BY_TRADE.get(trade, [None]))
        if kind and b.lod == 0 and b.p.get("clutter") is not False:
            s = var.choice((-1, 1))
            b.put(fr, "pavement", x + s * w * .27, 0, kind=kind, seed=var.randrange(8), w=round(min(2.4, w * .36) * 2) / 2)
    b.storey(fr, 0, z1, wall, ops, x0, x1)


def shop_trade(b, name):
    """Trade for an invented name, or a fresh pairing that the last few shops on this kit did not use."""
    given = isinstance(b.p["sign"], str)
    for t, (_, names) in TRADES.items():
        if given and name in names:
            return t, name
    if given:
        return b.var.choice(list(TRADES)), name
    recent = b.kit.__dict__.setdefault("shops_used", [])
    pool = [(t, n) for t, (_, names) in TRADES.items() for n in names if t not in [q[0] for q in recent[-5:]] and n not in [q[1] for q in recent[-40:]]]
    pick = b.var.choice(pool or [("deli", "DELI")])
    recent.append(pick)
    return pick


# ================================================================= New York
@style(width=7.6, depth=20, floors=5, floor_h=3.15, wall=["brick_red", "brick_red", "brick_brown", "brick_buff", "brick_painted"], tint=BRICKS, trim=STONE, accent=DARKS, use="home", ground="shop")
def tenement(b):
    p, rng, w, d = b.p, b.rng, b.width / 2, b.depth
    if p["wall"] == "brick_painted":
        p["tint"] = rng.choice([(.42, .39, .33), (.30, .10, .08), (.16, .20, .22), (.50, .47, .42)])
    elif p["wall"] == "brick_buff":
        p["tint"] = rng.choice([(.38, .28, .17), (.42, .33, .22)])
    fh, g = p["floor_h"], 4.2
    H = g + fh * p["floors"] - fh
    if b.lod == 3:
        return _mass(b, H + 1, 1.9)
    S = _sides(b, -w, w, 0, d)
    f = S["front"]
    if p["ground"] == "shop":
        _shop_row(b, f, g, p["wall"], rng.choice(("left", "right")))
    else:
        xs = bays(f.length, 1.9)
        k = len(xs) // 2
        b.storey(f, 0, g, p["wall"], [("door", x, .1, 1.3, 2.9, dict(head="hood", use="hotel")) if i == k else W(x, 1.2, 1.0, 1.9, head="flat") for i, x in enumerate(xs)])
    b.band(f, g - .17, "string")
    xs = bays(f.length, 1.85, .55)
    head = rng.choice(("flat", "hood", "pediment", "keystone", "flat"))
    kind = "segmental" if head == "keystone" else "sash"
    frame = rng.choice(("frame_white", "frame_dark", "frame_white"))
    esc = len(xs) > 2 and rng.random() < .8
    span = (xs[1] - xs[0]) if len(xs) > 1 else 2
    ex = (xs[len(xs) // 2 - 1] + xs[len(xs) // 2]) / 2 if esc else 0
    for k in range(p["floors"] - 1):
        z = g + k * fh
        b.storey(f, z, z + fh, p["wall"], [W(x, .7, 1.02, 1.85 if k < p["floors"] - 2 else 1.65, kind=kind, head=head, frame=frame, sill="bracket" if head == "hood" else True) for x in xs])
        for x in xs:
            if rng.random() < .13 and not (esc and abs(x - ex) < span):
                b.put(f, "ac_unit", x, z + .7)
    if esc:
        b.put(f, "fire_escape", ex, g + .62, floors=p["floors"] - 1, floor_h=fh, w=round(span + 1.5, 2))
    top = H + 1.0
    b.wall(f, -w, w, H, top, p["wall"])
    b.on(f, lambda m: PARTS["cornice"](m, b.lod, length=2 * w, kind="metal", mat="accent_paint", scale=1.15), z=H - .1)
    for n in ("left", "right", "back"):
        s = S[n]
        if n in p["blank"]:
            _party(b, s, H, "brick_brown")
        else:
            ys = bays(s.length, 3.1, 1.2)
            _party(b, s, g, "brick_brown") if n != "back" else b.storey(s, 0, g, "brick_brown", [("door", 0, 0, 1, 2.3, dict(glazed=False))])
            for k in range(p["floors"] - 1):
                b.storey(s, g + k * fh, g + k * fh + fh, "brick_brown", [W(y, .8, .95, 1.6, head="flat") for y in ys])
    b.flat_roof(-w, w, 0, d, H, .85, "brick_brown")
    if rng.random() < .5:
        b.put(f, "downpipe", w - .22, 0, h=H - .4)
    _rooftop(b, -w, w, 2, d, H, ["bulkhead", "chimney", "vent", "vent", "antenna", "skylight"] + (["water_tower"] if p["floors"] > 5 else []))
    b.height = top + .3


@style(width=6.4, depth=14, floors=4, floor_h=3.4, wall="brownstone", tint=BROWNSTONE, trim=BROWNSTONE[:3], accent=DARKS, use="home", ground="door")
def rowhouse(b):
    p, rng, w, d = b.p, b.rng, b.width / 2, b.depth
    wall = p["wall"]
    if rng.random() < .25 and wall == "brownstone":
        wall, p["tint"] = "brick_red", rng.choice(BRICKS)
    fh, gz = p["floor_h"], 1.35                                   # parlour floor stands above a half basement
    H = gz + 3.9 + fh * (p["floors"] - 2) + fh * .9
    if b.lod == 3:
        return _mass(b, H, 2.0)
    S = _sides(b, -w, w, 0, d)
    f = S["front"]
    xs = bays(f.length, 1.95, .5)
    left = rng.random() < .5
    di = 0 if left else len(xs) - 1
    b.storey(f, 0, gz + .001, wall, [W(x, .22, 1.05, .95, frame="frame_dark", sill=False, kind="fixed", cols=2) for i, x in enumerate(xs) if i != di])
    for i, x in enumerate(xs):                                    # basement window guards
        if i != di and b.lod < 2:
            b.on(f, lambda m: [m.box(x - .5 + j * .125 - .008, x - .5 + j * .125 + .008, -.05, -.034, .2, 1.2, "metal_dark") for j in range(9)]
                 + [m.box(x - .55, x + .55, -.056, -.03, z, z + .025, "metal_dark") for z in (.3, 1.1)])
    b.storey(f, gz, gz + 3.9, wall, [("door", x, 0, 1.35, 3.0, dict(head="pediment", double=True, use="hotel")) if i == di else W(x, .55, 1.12, 2.55, head="hood", sill="bracket", frame="frame_dark") for i, x in enumerate(xs)])
    b.put(f, "stoop", xs[di], 0, w=1.7, rise=gz)
    b.put(f, "wall_lamp", xs[di] + (.95 if left else -.95), gz + 2.1)
    b.band(f, gz - .1, "string")
    b.band(f, gz + 3.8, "string")
    z = gz + 3.9
    for k in range(p["floors"] - 1):
        h = fh if k < p["floors"] - 2 else fh * .9
        b.storey(f, z, z + h, wall, [W(x, .62, 1.08, 2.0 if k < p["floors"] - 2 else 1.65, head="hood" if k < p["floors"] - 2 else "flat", sill="bracket", frame="frame_dark") for x in xs])
        z += h
    H = z
    b.wall(f, -w, w, H, H + .7, wall)
    b.on(f, lambda m: PARTS["cornice"](m, b.lod, length=2 * w, kind="classical", mat="accent_paint", scale=1.0), z=H - .15)
    for n in ("left", "right", "back"):
        s = S[n]
        if n in p["blank"]:
            _party(b, s, H, "brick_brown")
        else:
            _party(b, s, gz, "brick_brown")
            for k in range(p["floors"]):
                a, c = gz + (H - gz) * k / p["floors"], gz + (H - gz) * (k + 1) / p["floors"]
                b.storey(s, a, c, "brick_brown", [W(y, .8, 1.0, 1.7, head="flat") for y in bays(s.length, 3.2, 1.4)])
    b.flat_roof(-w, w, 0, d, H, .55, "brick_brown")
    if b.lod < 2:                                                 # area railing either side of the stoop
        for s0, s1 in ((-w + .05, xs[di] - 1.1), (xs[di] + 1.1, w - .05)):
            if s1 - s0 > .5:
                b.on(f, lambda m: [m.box(s0, s1, -1.52, -1.48, zz, zz + .03, "metal_dark") for zz in (.15, .95)]
                     + [m.lathe([(.011, .1), (.011, 1.03), (.02, 1.06), (0, 1.14)], "metal_dark", 5, (x, -1.5, 0)) for x in np.arange(s0, s1, .13)])
    _rooftop(b, -w, w, 3, d, H, ["skylight", "chimney", "vent"])
    b.height = H + .75


@style(width=24, depth=22, floors=14, floor_h=3.3, wall=["brick_buff", "brick_red", "limestone", "brick_brown"], tint=[(.40, .30, .19), (.33, .20, .12), (.25, .10, .06)], trim=STONE, accent=DARKS, use="home", ground=["shop", "lobby"])
def prewar(b):
    p, rng, w, d = b.p, b.rng, b.width / 2, b.depth
    if p["wall"] == "limestone":
        p["tint"] = (.42, .38, .31)
    fh, g, n = p["floor_h"], 5.0, p["floors"]
    step = 3 if n > 9 else 0                                      # storeys above the setback
    H1, H = g + fh * (n - 1 - step), g + fh * (n - 1)
    if b.lod == 3:
        b.far(rect(-w, w, 0, d), 0, H1, 1.9, fh, 1)
        if step:
            b.shell.cap(rect(-w, w, 0, d), H1, "roof_felt")
            b.far(rect(-w + 3, w - 3, 3, d), H1, H, 1.9, fh, 1)
        k = 3 if step else 0
        b.shell.cap(rect(-w + k, w - k, k, d), H, "roof_felt")
        b.height = H
        return
    pitch = 1.62
    paired = rng.random() < .6
    head = rng.choice(("none", "flat"))
    kind = rng.choice(("sash", "sash", "casement"))
    tiers = [(-w, w, 0, d, g, n - 1 - step)] + ([(-w + 3, w - 3, 3, d, H1, step)] if step else [])
    for t, (x0, x1, y0, y1, z0, cnt) in enumerate(tiers):
        for name, s in _sides(b, x0, x1, y0, y1).items():
            blank = name in p["blank"]
            main = name in ("front",) or not blank and name != "back"
            wall = p["wall"] if main else "brick_brown"
            if blank and (t == 0 or name == "back"):
                _party(b, s, H1, wall) if t == 0 else b.wall(s, -s.length / 2, s.length / 2, z0, z0 + cnt * fh, wall)
                continue
            xs = bays(s.length, pitch, 1.0)
            xs = [x for i, x in enumerate(xs) if i % 3 != 2 or len(xs) < 6] if paired else xs[::1 if s.length < 9 else 1]
            if t == 0:
                if name == "front" and p["ground"] == "lobby":
                    side = [W(x, 1.0, 1.5, 2.6, kind="casement", head="flat", wall="limestone", use="hotel") for x in bays(s.length, 3.4, 1.0) if abs(x) > 2.6]
                    b.storey(s, 0, g, "limestone", side + [("door", 0, 0, 2.4, 3.4, dict(double=True, head="hood", frame="metal_bronze", leaf="metal_bronze", use="shop"))])
                    b.put(s, "street_awning", 0, 0, w=2.6, d=3.0)
                    b.put(s, "sign", 0, 2.60, out=3.02, text=str(b.var.randrange(12, 96) * 10 + b.var.randrange(10)), size=.2, lit=False, face="wide", depth=.004)
                    for x in (-2.1, 2.1):
                        b.put(s, "wall_lamp", x, 2.7)
                elif main:
                    _shop_row(b, s, g, "limestone")
                else:
                    _party(b, s, g, wall)
                if main:
                    b.band(s, g - .25, "simple", grow=.1)
            for k in range(cnt):
                z = z0 + k * fh
                low = t == 0 and k == 0 and main
                b.storey(s, z, z + fh, "limestone" if low else wall, [W(x, .75, 1.12, 1.8, kind=kind, head=head if main else "flat", frame="frame_dark" if kind == "casement" else "frame_white") for x in xs])
                if t == 0 and b.lod < 2 and main:
                    for x in xs:
                        if rng.random() < .07:
                            b.put(s, "ac_unit", x, z + .75)
            if main:
                if t == 0:
                    b.band(s, g + fh - .17, "string", grow=.05)
                    b.band(s, H1 - fh - .1, "string", grow=.05)
                b.band(s, z0 + cnt * fh - .35, "classical", brackets=t == 0, scale=1.25 if t == 0 else .8, grow=1.4 if t == 0 and not p["blank"] else 0)
        top = z0 + cnt * fh
        b.flat_roof(x0, x1, y0, y1, top, 1.05, "brick_brown", front_mat=p["wall"])
    k = 3 if step else 0
    if step:
        _rooftop(b, -w, w, .2, 3, H1, ["vent"])
    _rooftop(b, -w + k, w - k, k + 1, d, H, ["water_tower", "bulkhead", "hvac", "vent", "vent", "antenna"])
    b.height = H + 1.1


@style(width=36, depth=36, floors=38, floor_h=3.75, wall="limestone", tint=[(.44, .39, .31), (.36, .30, .23), (.40, .37, .33)], trim=[(.12, .11, .10), (.30, .26, .2)], accent=[(.9, .55, .22)], use="office", ground="shop")
def deco_tower(b):
    p, rng, w, d = b.p, b.rng, b.width / 2, b.depth
    fh, g = p["floor_h"], 6.0
    H = p.get("height") or g + fh * p["floors"]
    tiers, z, ins = [], 0.0, 0.0
    for frac, step in ((.34, 0), (.60, 3.2), (.82, 3.2), (.95, 3.0), (1.0, 2.6)):
        ins += step * b.width / 36
        z1 = round(H * frac / fh) * fh
        tiers.append((-w + ins, w - ins, ins, d - ins, z, z1))
        z = z1
    for t, (x0, x1, y0, y1, za, zb) in enumerate(tiers):
        start = za
        if t == 0 and b.lod < 3:
            for name, s in _sides(b, x0, x1, y0, y1).items():
                if name in p["blank"] or name == "back":
                    _party(b, s, g, "limestone")
                else:
                    _shop_row(b, s, g - .3, "limestone")
                    b.band(s, g - .4, "deco", scale=1.2, grow=.3)
            start = g
        if t == 0 and b.lod < 2:                                  # modelled windows up to 40 m, shader above
            zt = start + fh * min(9, int((zb - start) / fh))
            for name, s in _sides(b, x0, x1, y0, y1).items():
                if name in p["blank"] or name == "back":
                    b.wall(s, -s.length / 2, s.length / 2, start, zt, "brick_brown")
                    continue
                xs = bays(s.length, 2.1, 1.0)
                for z in np.arange(start, zt - .1, fh):
                    b.storey(s, z, z + fh, "limestone", [W(x, .9, 1.25, 2.2, frame="metal_bronze", reveal=.3, sill=False, room=(4.0, 3.2, 6.0)) for x in xs])
                for x in xs:
                    b.on(s, lambda m: m.box(x - .62, x + .62, -.02, .1, start, zt, "trim_paint", 0) if False else None)
            start = zt
        b.far(rect(x0, x1, y0, y1), start, zb, 2.1, fh, 1)
        if b.lod < 3 or t < 3:                                    # vertical piers rise past the parapet of every tier
            for name, s in _sides(b, x0, x1, y0, y1).items():
                if name == "back" and b.lod < 2 or t == 0 and name in p["blank"]:
                    continue
                n = max(2, round(s.length / 4.2))
                for i in range(n + 1):
                    x = -s.length / 2 + s.length * i / n
                    b.on(s, lambda m: m.box(x - .42, x + .42, -.38, .05, max(za, g if t == 0 else za), zb + (1.6 if i % 2 == 0 else .9), "limestone", .03 if b.lod == 0 else 0))
        b.shell.cap(rect(x0, x1, y0, y1), zb, "gravel")
        for s in _sides(b, x0, x1, y0, y1).values():
            b.on(s, lambda m: m.box(-s.length / 2, s.length / 2, -.1, .35, zb - .2, zb + .8, "limestone", 0))
    x0, x1, y0, y1 = tiers[-1][:4]
    cx, cy, r = 0, (y0 + y1) / 2, (x1 - x0) * .36
    for i in range(4):                                            # stepped crown
        q, h = r * (1 - .2 * i), 2.6
        b.box(cx - q, cx + q, cy - q, cy + q, zb + i * h, zb + (i + 1) * h, "limestone", .04)
        for s in _sides(b, cx - q, cx + q, cy - q, cy + q).values():
            b.on(s, lambda m: [m.box(x - .12, x + .12, -.06, 0, zb + i * h + .3, zb + (i + 1) * h - .3, "sign_lit") for x in np.linspace(-q * .7, q * .7, 5)])
    b.shell.lathe([(r * .3, 0), (r * .22, 5), (.25, 9), (.09, 22), (0, 22.4)], "metal_alu", 12, (cx, cy, zb + 10.4))
    b.place("beacon", (cx, cy, zb + 32.7))
    b.height = zb + 33


@style(width=30, depth=24, floors=5, floor_h=4.1, wall=["brick_red", "brick_brown", "concrete"], tint=[(.20, .075, .045), (.14, .068, .048), (.33, .31, .28)], trim=[(.33, .31, .28), (.25, .22, .18)], accent=DARKS, use="industry", ground="garage")
def warehouse(b):
    p, rng, w, d = b.p, b.rng, b.width / 2, b.depth
    if p["wall"] == "concrete":
        p["tint"] = (.33, .31, .28)
    fh, g = p["floor_h"], 5.0
    H = g + fh * (p["floors"] - 1)
    if b.lod == 3:
        return _mass(b, H, 3.2)
    for name, s in _sides(b, -w, w, 0, d).items():
        if name in p["blank"]:
            _party(b, s, H, p["wall"])
            continue
        xs = bays(s.length, 3.7, .8)
        pitch = xs[1] - xs[0] if len(xs) > 1 else 3.7
        front = name == "front"
        ops = []
        for i, x in enumerate(xs):
            if front and i % 3 == 0:
                ops.append(("garage_door", x, .02, 2.9, 3.6, dict(leaf=rng.choice(("metal_painted", "metal_galv", "accent_paint")))))
            elif front and i % 3 == 1 and i < 3:
                ops.append(("door", x, .02, 1.2, 2.6, dict(glazed=False, head="flat", frame="frame_dark", use="industry")))
            else:
                ops.append(W(x, 1.5, 2.3, 2.3, kind="steel", frame="metal_dark", head="flat"))
        b.storey(s, 0, g, p["wall"], ops)
        if front:
            b.on(s, lambda m: [m.box(-w + .5, w - .5, -2.0, 0, 4.15, 4.3, "metal_dark", .01)] + [m.tube([(x, 0, 6.0), (x, -1.9, 4.3)], .02, "metal_dark", 6) for x in xs[::2]])
            for x in xs[::3]:
                b.put(s, "wall_lamp", x, 3.98, out=.3)
        for k in range(p["floors"] - 1):
            z = g + k * fh
            b.storey(s, z, z + fh, p["wall"], [W(x, .95, 2.35, 2.45, kind="segmental" if p["wall"] != "concrete" else "steel", frame="metal_dark", head="keystone" if p["wall"] != "concrete" else "none", cols=4, rows=4, use="industry") for x in xs])
        for i in range(len(xs) + 1):                              # brick piers
            x = xs[0] - pitch / 2 + i * pitch
            b.on(s, lambda m: m.box(x - .3, x + .3, -.12, 0, 0, H + .2, p["wall"], .01 if b.lod == 0 else 0, skip=("+y",)))
        b.band(s, H - .2, "simple", scale=1.5, grow=.3)
    b.flat_roof(-w, w, 0, d, H, 1.0, p["wall"])
    _rooftop(b, -w, w, 1, d, H, ["water_tower", "bulkhead", "skylight", "skylight", "hvac", "vent", "vent"])
    b.height = H + 1.1


@style(width=36, depth=20, floors=1, wall="corrugated", tint=[(.30, .33, .34), (.10, .17, .22), (.36, .32, .26)], accent=[(.24, .25, .26)], use="industry", ground="garage", height=9.0)
def shed(b):
    p, w, d, H = b.p, b.width / 2, b.depth, b.p["height"]
    for name, s in _sides(b, -w, w, 0, d).items():
        xs = bays(s.length, 6.0, 1.0)
        doors = [("garage_door", x, .02, 4.2, 5.0, dict(leaf="metal_painted")) for x in xs] if name == "front" and b.lod < 3 else []
        b.storey(s, 0, 6.4, p["wall"], doors)
        b.storey(s, 6.4, H, p["wall"], [W(x, .5, 4.0, 1.2, kind="steel", frame="metal_dark", sill=False) for x in xs] if b.lod < 3 else [])
        if doors:
            for x in xs:
                b.put(s, "wall_lamp", x, 5.7)
    for x, turn in ((-w, 1), (w, -1)):
        q = [(x, 0, H), (x, d, H), (x, d / 2, H + d * .12)]
        b.shell.add(q, [(0, 2, 1) if x < 0 else (0, 1, 2)], p["wall"])
    b.gable(d / 2, -w - .3, w + .3, H, d * .12, .5, .12, "roof_metal", "metal_painted", axis="x", cy=d / 2, snow=p["snow"])


# ================================================================= towers
def _plan(form, w, d, rng):
    if form == "round":
        return [(w / 2 * math.cos(t), d / 2 + d / 2 * math.sin(t)) for t in np.linspace(-math.pi, math.pi, 41)[:-1]]
    if form == "lens":
        a = np.linspace(-1, 1, 13)
        return [(w / 2 * t, d * .32 * t * t) for t in a[:-1]] + [(w / 2 * t, d - d * .32 * t * t) for t in a[::-1][:-1]]
    if form == "chamfer":
        c = min(w, d) * .16
        return [(-w / 2 + c, 0), (w / 2 - c, 0), (w / 2, c), (w / 2, d - c), (w / 2 - c, d), (-w / 2 + c, d), (-w / 2, d - c), (-w / 2, c)]
    return rounded_rect(-w / 2, w / 2, 0, d, 2.4, 5) if form == "soft" else rect(-w / 2, w / 2, 0, d)


GLASS = [(.30, .42, .46), (.22, .34, .42), (.40, .44, .42), (.30, .27, .22), (.16, .20, .24), (.50, .56, .58)]


@style(width=34, depth=34, floors=40, floor_h=3.9, tint=GLASS, trim=[(.50, .51, .53), (.10, .10, .11), (.34, .29, .22)], accent=[(.75, .85, 1.0), (1.0, .72, .42), (.35, .6, 1.0)], use="office",
       form=["slab", "slab", "taper", "setback", "twist", "round", "chamfer", "lens", "soft"], ground="lobby")
def glass_tower(b):
    p, rng, w, d, fh = b.p, b.rng, b.width, b.depth, b.p["floor_h"]
    var = b.var
    H = p.get("height") or fh * p["floors"]
    form, cw = p["form"], 1.5
    ch, near = fh, b.lod < 3
    base = _plan({"twist": "soft", "taper": "chamfer", "setback": "slab"}.get(form, form), w, d, rng)
    c = np.array([0, d / 2])
    shape = lambda k, turn=0.0: [tuple(c + (np.array(q) - c) @ np.array([[math.cos(turn), math.sin(turn)], [-math.sin(turn), math.cos(turn)]]) * k) for q in base]
    if form == "twist":
        n = max(8, int(H / (fh * 3)))
        lev = [(H * i / n, shape(1 - .12 * i / n, 1.25 * i / n)) for i in range(n + 1)]
    elif form == "taper":
        n = 7
        lev = [(H * i / n, shape(1 - .42 * (i / n) ** 1.7)) for i in range(n + 1)]
    elif form == "setback":
        lev = []
        for z0, z1, k in ((0, .42, 1), (.42, .74, .82), (.74, 1, .62)):
            lev += [(H * z0, shape(k)), (H * z1, shape(k))]
    else:
        lev = [(0, base), (H, base)]
    lev = [(round(z / fh) * fh if 0 < z < H else z, q) for z, q in lev]                     # setbacks and joints fall on floors
    lob = fh * 2 if H > 40 else fh * 1.3
    fins = form in ("slab", "setback", "chamfer", "soft") and var.random() < .45
    led = var.choice(("corners", "corners", "crown", "crown", "fins", None, None)) if H > 45 else None
    plants = {round(H * f / fh) * fh for f in ((.5,) if H < 200 else (.34, .68))} if H > 120 else set()
    for i, ((z0, a), (z1, q)) in enumerate(zip(lev, lev[1:])):
        if z1 - z0 < .1:                                          # terrace with a glass rail and a few plants
            b.shell.cap(a, z0, "gravel")
            b.shell.sweep(a, [(-.12, z0 - .02), (-.12, z0 + 1.15), (-.14, z0 + 1.15)], "glass_rail")
            continue
        at = lambda z: [tuple(np.array(u) * (1 - (z - z0) / (z1 - z0)) + np.array(v) * (z - z0) / (z1 - z0)) for u, v in zip(a, q)]
        cuts = [lob if i == 0 else z0] + sorted(z for z in plants if max(z0, lob) + 1 < z < z1 - fh - 1) + [z1]
        if i == 0:
            b.shell.cap([tuple(v) for v in a], lob - .02, "trim_paint", up=False)
            _podium(b, a, lob)
        for za, zb in zip(cuts, cuts[1:]):
            s0 = za + (fh if za in plants else 0)
            if s0 > za:                                           # plant floor behind louvres
                b.shell.sweep(offset_path(at(za), -.25), [(0, za), (0, s0)], "metal_dark")
                for zz in np.arange(za + .2, s0, .42 if b.lod < 2 else 1.2) if near else ():
                    b.shell.sweep(offset_path(at(zz), -.18), [(0, zz), (.16, zz), (.12, zz + .10), (0, zz + .10)], "metal_alu")
            b.far(at(s0), s0, zb, cw, ch, 0, top=at(zb))
        for j in range(len(a)) if near else ():
            u, v = np.array(a[j]), np.array(a[(j + 1) % len(a)])
            u1, v1 = np.array(q[j]), np.array(q[(j + 1) % len(a)])
            L = np.linalg.norm(v - u)
            zf = max(z0, lob if i == 0 else z0)
            u, u1 = np.array(at(zf)[j]), u1
            if L < 6:
                continue
            e = (v - np.array(a[j])) / L
            o = np.array([e[1], -e[0]])
            L1 = np.linalg.norm(v1 - u1)
            L0 = np.linalg.norm(np.array(at(zf)[(j + 1) % len(a)]) - u)
            if fins:
                n = max(1, round(L / cw / 2))
                for k in range(n + 1):
                    x, y = u + e * L0 * k / n, u1 + e * L1 * k / n
                    quad = lambda x: [x - e * .035, x + e * .035, x + e * .035 + o * .28, x - e * .035 + o * .28]
                    b.shell.hexa([(*r, zf) for r in quad(x)] + [(*r, z1 + (1.2 if i == len(lev) - 2 else 0)) for r in quad(y)], "metal_alu")
                    if led == "fins" and k % 3 == 0:
                        b.shell.beam((*(x + o * .30), zf), (*(y + o * .30), z1), .03, .03, "sign_lit", up=(*o, 0))
            if led == "corners":                                  # a lit line up every main corner
                b.shell.beam((*(u + o * .06), zf), (*(u1 + o * .06), z1), .10, .10, "sign_lit", up=(*o, 0))
    top = lev[-1][1]
    b.shell.cap(top, H, "gravel")
    style = var.choice(("screen", "screen", "blade", "box", "stepped"))
    ins = lambda k: [tuple(v) for v in offset_path(top, -min(w, d) * k)]
    plant = rng.uniform(4, 8)
    if style == "screen":                                         # glazed parapet, glowing from its foot
        hs = 2 * fh if H > 60 else fh
        b.far(top, H, H + hs, cw, ch, 3 if led in ("crown", "corners") else 0)
        b.shell.sweep(top, [(-.05, H + hs), (.10, H + hs), (.10, H + hs + .2), (-.05, H + hs + .2)], "metal_alu")
        b.shell.sweep(ins(.05)[::-1], [(0, H), (0, H + hs)], "metal_dark")
        plant = max(plant, hs)
    else:
        b.shell.sweep(top, [(0, H), (.12, H), (.12, H + 1.6), (-.2, H + 1.6), (-.2, H)], "metal_alu")
    b.shell.sweep(ins(.12), [(0, H), (0, H + plant)], "metal_dark")
    b.shell.cap(ins(.12), H + plant, "roof_felt")
    if led == "crown" and style != "screen":
        for z in np.arange(H + .8, H + plant, 1.1):
            b.shell.sweep(ins(.12), [(0, z), (.08, z), (.08, z + .12), (0, z + .12)], "sign_lit")
    if style == "stepped":
        z = H + plant
        for k in (.20, .28, .35):
            b.far(ins(k), z, z + fh, cw, ch, 3)
            z += fh
            b.shell.cap(ins(k), z, "roof_felt")
        plant = z - H
    if style == "blade":                                          # two walls rise past the roof as a sail
        hb = .07 * H + 4
        for x0 in (-w * .5 * lev_scale(lev, w), w * .5 * lev_scale(lev, w) - .5):
            b.shell.hexa([(x0, d * .28, H), (x0 + .5, d * .28, H), (x0 + .5, d * .72, H), (x0, d * .72, H), (x0, d * .28, H + hb), (x0 + .5, d * .28, H + hb), (x0 + .5, d * .72, H + hb * .35), (x0, d * .72, H + hb * .35)], "metal_alu")
    if near:                                                      # cooling towers and a cleaning cradle
        for k in range(3):
            b.place("hvac", (rng.uniform(-w, w) * .15, d / 2 + (k - 1) * 3.2, H + plant), 0, lod=min(b.lod, 1), w=3.2, d=2.4, h=2.6)
        x0, y0 = top[0]
        b.box(x0 * .8 - .6, x0 * .8 + .6, d * .4, d * .4 + 2.4, H, H + 2.6, "metal_painted", 0)
        b.shell.beam((x0 * .8, d * .4, H + 2.3), (x0 * 1.06, d * .3, H + 3.4), .25, .3, "metal_painted")
    if H > 130 or rng.random() < .3:
        s = rng.uniform(.06, .2) * H
        b.shell.lathe([(.9, H), (.6, H + s * .4), (.18, H + s), (0, H + s + .2)], "metal_alu", 8, (0, d / 2, 0))
        plant = max(plant, s)
    if near:
        b.place("beacon", (0, d / 2, H + plant))
    else:
        b.shell.lathe([(0, H + plant), (.8, H + plant + .8), (0, H + plant + 1.6)], "lamp_red", 6, (0, d / 2, 0))
    b.height = H + plant


def lev_scale(lev, w):
    return max(abs(x) for x, _ in lev[-1][1]) / (w / 2)


TOWER_NAMES = ["MERIDIAN ONE", "ALCOVE", "THE HALYARD", "SAIL COURT", "LUMEN PLACE", "NORTHLIGHT", "OPALINE", "THE ORRERY", "TERRACE NINE", "CASSIA HOUSE", "BELVEDERE", "TIDEWATER"]


def _podium(b, path, z1):
    """Two-storey lobby: set-back clear glazing with a deep room, columns, soffit lights, portal, canopy, planting and a name."""
    var, near = b.var, b.lod < 3
    ins = [tuple(v) for v in offset_path(path, -1.8 if len(path) < 12 else -1.0)]
    b.glazing(ins, 0, z1 - .5, 9.0, 3.0, var.choice(("metal_alu", "metal_dark", "metal_bronze")))
    b.shell.sweep(path, [(0, z1 - .5), (.10, z1 - .5), (.10, z1 + .06), (0, z1 + .06)], "trim_paint")
    b.shell.sweep(path, [(-1.9, z1 - .5), (0, z1 - .5)], "trim_paint")
    if not near:
        return
    stone = var.choice(("limestone", "granite_dark", "trim_stone", "precast_white"))
    per = sum(math.dist(path[i], path[(i + 1) % len(path)]) for i in range(len(path)))
    mid = offset_path(path, -.75)
    n, t = max(4, round(per / 8.5)), 0.0
    marks = [per * k / n for k in range(n)]
    lamps = list(np.arange(0, per, 1.5 if b.lod == 0 else 3.0))
    for i in range(len(path)):
        a, c = np.array(mid[i]), np.array(mid[(i + 1) % len(path)])
        L = math.dist(path[i], path[(i + 1) % len(path)])
        for q in marks:
            if t <= q < t + L:
                x, y = a + (c - a) * (q - t) / L
                b.box(x - .42, x + .42, y - .42, y + .42, 0, z1 - .5, stone, .03)
                b.box(x - .47, x + .47, y - .47, y + .47, 0, .22, "metal_dark", .01)
        for q in lamps:
            if t <= q < t + L and b.lod < 2:
                x, y = a + (c - a) * (q - t) / L
                b.shell.cyl(x, y - .001, z1 - .53, z1 - .505, .07, "lamp_warm", 8)
        t += L
    y0 = min(y for _, y in ins)                                    # entrance on the street side
    b.box(-2.6, 2.6, y0 - 1.0, y0 + .1, 0, 3.4, "metal_dark", .02) if False else None
    for s in (-1, 1):
        b.box(s * 2.5 - .16, s * 2.5 + .16, y0 - 1.9, y0, 0, 3.3, "metal_bronze", .015)
        b.shell.cyl(s * 1.25, y0 - .3, 0, .05, 1.1, "metal_dark", 24)
        b.shell.cyl(s * 1.25, y0 - .3, 2.45, 2.95, 1.12, "metal_bronze", 24)
        for k in range(4):                                         # revolving door leaves
            a = .5 + k * math.pi / 2
            b.shell.beam((s * 1.25, y0 - .3, 1.25), (s * 1.25 + 1.02 * math.cos(a), y0 - .3 + 1.02 * math.sin(a), 1.25), .02, 2.4, "glass_rail")
    b.box(-3.4, 3.4, y0 - 4.6, y0, 3.3, 3.55, "metal_bronze", .02)
    for x in (-2.2, 0, 2.2):
        for y in (y0 - 3.8, y0 - 2.0):
            b.shell.cyl(x, y, 3.27, 3.301, .09, "lamp_warm", 10)
    b.light((0, y0 - 2.6, 3.2), dir=(0, 0, -1), color=(1, .78, .52), watts=120, size=4.5, kind="canopy")
    b.light((0, y0 - .4, 2.6), dir=(0, -1, -.35), color=(1, .84, .62), watts=30 * z1, size=min(20, b.width * .6), kind="lobby")
    name = b.p["sign"] if isinstance(b.p["sign"], str) else var.choice(TOWER_NAMES)
    if b.p["sign"] is not False:
        b.place("sign", (0, y0 - 4.62, 3.80), 0, text=name, size=.42, lit=True, face="wide", depth=.05)
    if b.lod < 2 and b.p.get("clutter") is not False:
        for s in (-1, 1):
            for k in range(2):
                x = s * (5.6 + k * 4.2)
                if abs(x) < b.width / 2 - 1.2:
                    b.place("pavement", (x, 0, 0), 0, kind="planter", seed=var.randrange(4), w=3.0)
        for x in np.arange(-b.width / 2 + 1, b.width / 2, 1.7):
            if abs(x) > 3.2:
                b.shell.cyl(x, -1.5, 0, .9, .075, "metal_alu", 10)


@style(width=100, depth=100, height=828.0, floors=163, floor_h=3.9, tint=[(.44, .50, .53)], trim=[(.55, .56, .58)], accent=[(1.0, .85, .62)], use="hotel", lit=.5)
def super_tower(b):
    """Three-winged supertall; setbacks climb in a spiral, one wing at a time."""
    H, fh = b.p["height"], b.p["floor_h"]
    s = H / 828
    core, body = 11.5 * s, H * .72
    steps, wing = 24, [46.0 * s] * 3
    zs = [body * (.09 + .91 * (i / steps) ** .92) for i in range(steps + 1)]
    zs = [round(z / fh) * fh for z in zs]
    z0 = [0.0] * 3
    cy = b.depth / 2
    for i, z in enumerate(zs):
        k = i % 3
        a = math.pi / 2 + k * 2 * math.pi / 3
        r, wd = wing[k], (9.5 - 3.0 * i / steps) * s
        e, o = np.array([math.cos(a), math.sin(a)]), np.array([math.sin(a), -math.cos(a)])
        nose = [e * (r - wd) + e * wd * math.cos(t) - o * wd * math.sin(t) for t in np.linspace(-math.pi / 2, math.pi / 2, 9)]
        path = [tuple(v + (0, cy)) for v in [o * wd * 1.0] + nose + [-o * wd * 1.0]]
        if z > z0[k] + 1:
            b.far(path, z0[k], z, 1.6 if b.lod < 3 else 3.2, fh, 0)
            b.shell.cap(path, z, "metal_alu")
            b.shell.sweep(path, [(0, z - 1), (.3, z - 1), (.3, z + 1.4), (0, z + 1.4)], "metal_alu")
        z0[k] = z
        wing[k] = max(core * .9, r - 46 * s * 3 / (steps + 4))
    n = 24
    ring = lambda r: [(r * math.cos(t), cy + r * math.sin(t)) for t in np.linspace(0, 2 * math.pi, n + 1)[:-1]]
    for a, c, r0, r1 in ((0, .74, core, core * .88), (.74, .80, core * .72, core * .66), (.80, .86, core * .5, core * .42)):
        b.far(ring(r0), H * a, H * c, 1.6, fh, 0, top=ring(r1))
        b.shell.cap(ring(r1), H * c, "metal_alu")
    b.shell.lathe([(core * .30, H * .86), (core * .22, H * .92), (core * .11, H * .965), (.35 * s, H - 1), (0, H)], "metal_alu", 14, (0, cy, 0))
    b.shell.lathe([(0, H), (1.2, H + 1), (0, H + 2)], "lamp_red", 6, (0, cy, 0))
    b.height = H


@style(width=30, depth=20, floors=22, floor_h=3.15, wall="stucco", tint=[(.62, .61, .58), (.56, .53, .47), (.58, .60, .62)], trim=[(.62, .62, .60)], accent=[(.05, .10, .12)], use="home")
def condo(b):
    p, rng, w, d, fh = b.p, b.rng, b.width / 2, b.depth, b.p["floor_h"]
    n = p["floors"] if not p.get("height") else max(4, round((p["height"] - 5) / fh))
    g, H = 5.0, 5.0 + n * fh
    b.far(rect(-w, w, 0, d), g if b.lod < 3 else 0, H, 3.0, fh, 2)
    b.shell.cap(rect(-w, w, 0, d), H, "gravel")
    b.height = H + 4
    if b.lod == 3:
        for z in np.arange(g, H + .1, fh):
            b.box(-w, w, -1.7, d + 1.7, z - .12, z + .1, "wall_tint", 0)
        b.box(-w * .4, w * .4, d * .3, d * .7, H, H + 4, "stucco", 0)
        return
    _podium(b, rect(-w, w, 0, d), g)
    b.shell.cap(rect(-w, w, 0, d), g, "wall_tint", up=False)
    if b.lod < 2:
        for k in range(min(n, 14 if b.lod == 0 else 8)):          # furniture, plants, drying towels; only where it can be seen
            for x in np.arange(-w + 1.2, w - 1, 2.0):
                q, z = b.var.random(), g + k * fh
                if q < .22:
                    b.place("pot_plant", (x, -1.2, z), b.var.uniform(0, 6), size=b.var.choice((1.0, 1.5, 1.9)), seed=b.var.randrange(5))
                elif q < .42:
                    b.place("pavement", (x, -.25, z), 0, kind="tables", seed=b.var.randrange(8), w=1.5)
                elif q < .48:
                    b.place("laundry", (x, -1.15, z + 1.0), 0, seed=b.var.randrange(9), w=1.8)
                elif q < .56:
                    b.place("split_ac", (x, -.02, z + .1), 0, seed=b.var.randrange(4))
    for name, s in _sides(b, -w, w, 0, d).items():
        L = s.length
        if name in ("front", "back"):
            units = max(2, round(L / 8))
            for k in range(n + 1):
                z = g + k * fh
                wave = .35 * math.sin(k * .55)
                b.on(s, lambda m: m.box(-L / 2, L / 2, -1.75 - wave, 0, z - .2, z, "wall_tint", .02 if b.lod == 0 else 0))
                if k < n:
                    b.on(s, lambda m: (m.box(-L / 2 + .06, L / 2 - .06, -1.68 - wave, -1.665 - wave, z + .06, z + 1.0, "glass_rail"),
                                       m.box(-L / 2, L / 2, -1.71 - wave, -1.64 - wave, z + 1.0, z + 1.05, "metal_alu")))
            for i in range(units + 1):
                x = -L / 2 + L * i / units
                b.on(s, lambda m: m.box(x - .11, x + .11, -1.3, 0, g, H, "wall_tint", 0))
        else:
            b.on(s, lambda m: m.box(-L * .16, L * .16, -.35, 0, 0, H + 1.5, "stucco", 0))
    b.box(-w * .4, w * .4, d * .3, d * .7, H, H + 4, "stucco")
    _rooftop(b, -w, w, 1, d * .3, H, ["hvac", "hvac", "vent"])


# ================================================================= Miami
PASTEL = [(.60, .57, .47), (.62, .36, .27), (.24, .50, .43), (.66, .50, .20), (.29, .43, .56), (.60, .39, .42)]


@style(width=18, depth=26, floors=3, floor_h=3.3, wall="stucco", tint=PASTEL, trim=[(.70, .69, .65)], accent=[(1.0, .16, .34), (.10, .75, .90), (.30, .95, .60), (1.0, .42, .10)], use="hotel")
def deco_hotel(b):
    p, rng, w, d, fh, wall = b.p, b.rng, b.width / 2, b.depth, b.p["floor_h"], b.p["wall"]
    porch, r = .75, 2.0
    g = porch + 3.9
    H = g + fh * (p["floors"] - 1)
    if b.lod == 3:
        return _mass(b, H + 1, 2.6)
    # rounded front corners: shell walls stop short of them and a curved piece with curved glass bands fills the gap
    S = _sides(b, -w, w, 0, d)
    f = S["front"]
    ac = [(-w + r - r * math.sin(t), r - r * math.cos(t)) for t in np.linspace(0, math.pi / 2, 13)]
    left, right = ac[::-1], [(-x, y) for x, y in ac]
    cnr = lambda path, z0, z1, mat, o=0.0: b.shell.sweep(path, [(o, z0), (o, z1)], mat, closed=False, caps=False)
    for path in (left, right):
        cnr(path, 0, g + .75, wall)
        for k in range(p["floors"] - 1):
            z = g + k * fh
            b.far([tuple(v) for v in offset_path(path, -.12, False)], z + .75, z + 2.35, 1.6, 1.6, 2, closed=False)
            for zz, up in ((z + .75, True), (z + 2.35, False)):
                b.shell.sweep(path, [(-.14, zz), (0, zz)] if up else [(0, zz), (-.14, zz)], "trim_paint", closed=False, caps=False)
            cnr(path, z + 2.35, z + fh + .75 if k < p["floors"] - 2 else H, wall)
            for (x, y), dx, dy in ((path[0], .03, .16), (path[-1], .03, .16)):      # jambs close the band at both ends
                sx = -1 if x < 0 else 1
                if y < .01:
                    b.box(x - .02, x + .02, 0, .17, z + .75, z + 2.35, "trim_paint", 0)
                else:
                    b.box(x, x - sx * .17, y - .02, y + .02, z + .75, z + 2.35, "trim_paint", 0)
    inner = 2 * (w - r)
    fin = 1.9                                                    # half-width of the central bay
    xs = [x for x in (-inner / 2 + 1.35, -inner / 2 + 3.75, inner / 2 - 3.75, inner / 2 - 1.35) if abs(x) > fin + .9] if inner > 11 else [-inner / 2 + 1.25, inner / 2 - 1.25]
    b.storey(f, 0, g, wall, [("door", 0, porch, 2.6, 2.9, dict(double=True, frame="metal_bronze", leaf="metal_bronze", use="shop"))]
             + [W(x, porch + .5, 1.9, 2.3, kind="fixed", cols=3, frame="metal_bronze", use="shop", room=(4, 3.3, 6)) for x in xs], -w + r, w - r)
    for k in range(p["floors"] - 1):
        z = g + k * fh
        b.storey(f, z, z + fh, wall, [W(x, .75, 1.75, 1.6, kind="casement", cols=3, rows=2, frame="frame_white", trim="trim_paint") for x in xs]
                 + [W(0, .75, 1.1, 1.6, kind="casement", rows=3, trim="trim_paint")], -w + r, w - r)
        side_d = 5.5                                              # eyebrows shade each row and wrap the corner
        path = [(-w, side_d)] + left + [tuple(q) for q in right[::1]] + [(w, side_d)]
        for a, c in ((0, len(left) + 1), (len(left) + 1, len(path))):
            half = path[a:c] + [(-fin - .1, 0.0)] if a == 0 else [(fin + .1, 0.0)] + path[a:c]
            b.shell.sweep(half, [(-.05, z + 2.52), (.62, z + 2.52), (.66, z + 2.56), (.66, z + 2.64), (.62, z + 2.68), (-.05, z + 2.70)], "trim_paint", closed=False)
            for zz in (z + .28, z + .42):
                b.shell.sweep(half, [(0, zz), (.03, zz), (.03, zz + .05), (0, zz + .05)], "accent_paint", closed=False, caps=False)
    # central fin: stepped, fluted, taller than the roof, with vertical neon
    top = H + 3.4
    b.on(f, lambda m: (m.box(-fin, -.85, -.35, .3, g - .3, top - 1.4, wall, .04), m.box(.85, fin, -.35, .3, g - .3, top - 1.4, wall, .04),
                       m.box(-.85, .85, -.12, .3, H - .4, top, wall, .04), m.box(-.95, .95, -.16, .34, top, top + .14, "trim_paint", .03),
                       [m.box(s * (fin - .28 - .32 * i) - .06, s * (fin - .28 - .32 * i) + .06, -.41, -.34, g, top - 1.6, "trim_paint", .02) for s in (-1, 1) for i in range(3)],
                       [m.tube([(s * (fin + .04), -.40, g + .1), (s * (fin + .04), -.40, top - 1.5)], .022, "neon", 8) for s in (-1, 1)]))
    name = p["sign"] if isinstance(p["sign"], str) else rng.choice(["SEABREEZE", "THE CORAL", "OCEANA", "PALMERA", "THE FLAMINGO TIDE", "SOLANA"])
    if p["sign"] is not False:
        for i, ch in enumerate(name.split()[-1][:7]):
            b.put(f, "sign", 0, top - .55 - i * .62, out=.16, text=ch, size=.6, lit=True, face="wide", depth=.05)
        b.put(f, "sign", 0, g - .42, out=2.87, text=name, size=.36, lit=True, face="wide", depth=.03)
    # parapet, porch slab, canopy on round columns, neon edge
    par = [(-w, d)] + left + right + [(w, d)]
    b.shell.sweep(par, [(0, H), (0, H + .75), (.08, H + .75), (.08, H + .95), (-.25, H + .95), (-.25, H)], "wall_tint", closed=False)
    b.shell.sweep(par, [(0, H - .28), (.05, H - .28), (.05, H - .10), (0, H - .10)], "accent_paint", closed=False, caps=False)
    b.shell.cap(left + right + [(w, d), (-w, d)], H, "roof_felt")
    b.box(-w + .3, w - .3, -3.0, .1, 0, porch - .075, "tile_dark", .02)
    if b.lod == 0 and p.get("clutter") is not False:              # terrace life: tables, palms in pots, sunshades over some windows
        side = b.var.choice((-1, 1))
        for x in np.arange(2.6, w - 1.5, 3.1):
            for s in (-1, 1):
                q = b.var.random()
                if q < .62:
                    b.place("pavement", (s * x, -.55, porch), 0, kind="tables", seed=b.var.randrange(8), w=3.0)
                elif q < .85:
                    b.place("pavement", (s * x, -1.9, porch), 0, kind="planter", seed=b.var.randrange(4), w=2.0)
        for s in (-1, 1):
            b.place("pot_plant", (s * 1.75, -2.75, porch), 0, size=1.9, seed=b.var.randrange(5))
        b.place("pavement", (side * (w - 2.2), -3.0, 0), 0, kind="scooter", seed=b.var.randrange(4))
        b.place("pavement", (-side * 2.9, -2.85, 0), 0, kind="board", seed=b.var.randrange(8))
        if b.var.random() < .55:
            for k in range(p["floors"] - 1):
                for x in xs:
                    if b.var.random() < .8:
                        b.put(f, "awning", x, g + k * fh + 2.42, w=2.0, d=.75, drop=.6, stripes=b.var.random() < .5)
    b.box(-w + .2, w - .2, -3.05, .1, porch - .07, porch, "trim_stone", .015)
    for i in range(4):
        b.box(-1.8, 1.8, -3.05 - .3 * (4 - i), -3.0, 0, porch * (i + 1) / 5, "trim_stone", .015)
    b.box(-w + .6, w - .6, -2.8, 0, g - .62, g - .22, "trim_paint", .05)
    b.on(f, lambda m: m.tube([(-w + .55, 0, g - .42), (-w + .55, -2.85, g - .42), (-2.2, -2.85, g - .42)], .02, "neon", 6))
    b.on(f, lambda m: m.tube([(2.2, -2.85, g - .42), (w - .55, -2.85, g - .42), (w - .55, 0, g - .42)], .02, "neon", 6))
    for x in np.linspace(-w + 1.1, w - 1.1, 6):
        if abs(x) > 1.2:
            b.shell.lathe([(.24, porch), (.24, porch + .08), (.17, porch + .16), (.17, g - .8), (.26, g - .62)], "trim_paint", 20, (x, -2.45, 0))
            b.shell.cyl(x, -1.2, g - .64, g - .615, .09, "lamp_warm", 12)
    for x0, x1 in ((-w + 1.1, -2.0), (2.0, w - 1.1)):
        b.on(f, lambda m: PARTS["balcony"].__globals__["_rail"](m, b.lod, [(x0, -2.9), (x1, -2.9)], porch, .85, "iron"))
    b.light((0, -1.4, g - .7), dir=(0, 0, -1), color=(1, .72, .45), watts=90, size=w * 1.4, kind="canopy")
    b.light((0, -3.4, g), dir=(0, -1, -.2), color=p["accent"], watts=50, size=w * 1.6, kind="neon")
    for n in ("left", "right", "back"):
        s = S[n]
        a, c = -s.length / 2, s.length / 2
        if n == "left":
            c -= r
        elif n == "right":
            a += r
        if n in p["blank"]:
            b.wall(s, a, c, 0, H, wall)
            continue
        ys = [y for y in bays(s.length, 3.2, 1.0) if a + 1.2 < y < c - 1.2]
        b.storey(s, 0, g, wall, [W(y, porch + .9, 1.1, 1.5, kind="casement") for y in ys], a, c)
        for k in range(p["floors"] - 1):
            b.storey(s, g + k * fh, g + k * fh + fh, wall, [W(y, .8, 1.25, 1.5, kind="casement", rows=2, trim="trim_paint") for y in ys], a, c)
            for y in ys:
                if rng.random() < .3:
                    b.put(s, "ac_unit", y, g + k * fh + .8)
    _rooftop(b, -w, w, 5, d, H, ["hvac", "hvac", "bulkhead", "vent", "vent"])
    b.height = top + .15


@style(width=16, depth=12, floors=2, floor_h=3.4, wall="stucco", tint=[(.64, .62, .57), (.55, .50, .42), (.60, .60, .60)], trim=[(.66, .65, .62)], accent=[(.10, .065, .04)], use="home")
def canal_house(b):
    p, rng, w, d, fh = b.p, b.rng, b.width / 2, b.depth, b.p["floor_h"]
    H = fh * p["floors"] + .3
    if b.lod == 3:
        return _mass(b, H, 3)
    cut = w * .35                                                 # carport under the upper floor on the right
    lo = _sides(b, -w, cut, 0, d)
    for n, s in lo.items():
        L = s.length
        b.storey(s, 0, fh, p["wall"], [] if n in p["blank"] else [("door", L / 2 - 1.6, .1, 1.3, 2.6, dict(leaf="timber_dark")), W(-.8, .35, min(4.6, L * .5), 2.4, kind="fixed", cols=3, frame="metal_dark", trim="trim_paint", room=(6, 3.1, 7))] if n == "front" else [W(x, .35, 2.2, 2.3, kind="fixed", cols=2, frame="metal_dark", trim="trim_paint") for x in bays(L, 4, 1)])
    b.box(-w - .5, w + .5, -1.3, d + .3, fh, fh + .3, "trim_paint", .03)
    for n, s in _sides(b, -w, w, 0, d).items():
        L = s.length
        b.storey(s, fh + .3, H, p["wall"], [] if n in p["blank"] else [W(x, .35, 2.7, 2.2, kind="fixed", cols=2, frame="metal_dark", trim="trim_paint", room=(5, 3.1, 6)) for x in bays(L, 4.4, .9)])
    b.on(lo["front"], lambda m: PARTS["balcony"].__globals__["_rail"](m, b.lod, [(-w * .6, -1.2), (w * 1.3, -1.2)], fh + .3, 1.0, "glass"))
    for y in (.4, d - .4):
        b.box(w - .35, w - .05, y - .15, y + .15, 0, fh, "trim_paint", .02)
    b.box(cut + .4, w - .5, d - .3, d - .1, 0, fh, "timber_dark", .01)
    b.box(-w - .8, w + .8, -1.5, d + .4, H, H + .32, "trim_paint", .03)
    b.shell.cap(rect(-w - .8, w + .8, -1.5, d + .4), H + .325, "gravel")
    b.put(lo["front"], "wall_lamp", lo["front"].length / 2 - .6, 2.2)
    _rooftop(b, -w, w, 1, d, H + .32, ["hvac", "vent"])
    b.height = H + .4


# ================================================================= Amalfi
PLASTER = [(.60, .55, .45), (.58, .43, .25), (.52, .33, .22), (.46, .235, .15), (.63, .59, .52), (.56, .47, .30), (.41, .19, .125), (.57, .49, .40), (.62, .57, .47)]
SHUTTER = [(.035, .10, .06), (.05, .13, .14), (.16, .075, .035), (.10, .14, .15), (.03, .065, .045)]


@style(width=9, depth=9, floors=3, floor_h=3.3, wall="stucco", tint=PLASTER, trim=[(.60, .56, .48), (.42, .37, .30)], accent=SHUTTER, use="home", roof=["terrace", "tile", "vault", "terrace"], ground=["door", "arch", "door"])
def amalfi(b):
    p, rng, w, d, fh, wall = b.p, b.rng, b.width / 2, b.depth, b.p["floor_h"], b.p["wall"]
    n = p["floors"]
    H = fh * n + .2
    S = _sides(b, -w, w, 0, d)
    roof = p["roof"]
    loggia = rng.randrange(1, n) if n > 1 and rng.random() < .5 else -1
    jitter = [rng.uniform(-.12, .12) for _ in range(9)]
    for name, s in S.items():
        L = s.length
        xs = bays(L, 2.5, .6)
        for k in range(n):
            z0, z1 = fh * k, H if k == n - 1 else fh * (k + 1)
            ops = []
            if b.lod == 3:
                ops = [W(x, .95, .95, 1.5) for x in xs] if name not in p["blank"] else []
            elif name in p["blank"]:
                pass
            elif name == "front" and k == 0:
                mid = len(xs) // 2
                for i, x in enumerate(xs):
                    if i == mid:
                        ops.append(("door", x, .02, 1.25, 2.6, dict(kind="arched", glazed=False, head="keystone")))
                    elif p["ground"] == "arch":
                        ops.append(("door", x, .02, 1.7, 2.7, dict(kind="arched", glazed=True, double=True, head="none", frame="accent_paint")))
                    elif rng.random() < .8:
                        ops.append(W(x, 1.2, .8, 1.1, kind="casement", rows=2, head="flat", frame="accent_paint"))
            elif name == "front" and k == loggia:
                for x in xs:
                    ops.append(W(x, .12, min(1.9, L / len(xs) - .55), 2.75, kind="arched", frame="frame_white", reveal=.9, sill=False, cols=2, rows=2, room=(4, 3, 4)))
            else:
                full = name == "front" and k > 0
                for i, x in enumerate(xs):
                    if rng.random() < .1:
                        continue
                    x += jitter[i % 9]
                    if full and i % 2 == 0 and L / len(xs) > 2.0:
                        ops.append(W(x, .06, 1.0, 2.35, kind="shuttered", head="flat", sill=False))
                        if b.lod < 3:
                            b.put(s, "balcony", x, z0 + .05, w=1.9, d=.85, rail="iron", wall=wall)
                    else:
                        ops.append(W(x, .95, .92, 1.5, kind="shuttered" if rng.random() < .85 else "casement", rows=3, head=rng.choice(("none", "flat"))))
            b.storey(s, z0, z1, wall, ops)
        if name not in p["blank"] and b.lod < 3:
            b.on(s, lambda m: m.box(-L / 2, L / 2, -.05, 0, 0, .75 + jitter[0], "rubble_stone", 0, skip=("+y",)))
            if loggia > 0 and name == "front":
                b.on(s, lambda m: PARTS["balcony"].__globals__["_rail"](m, b.lod, [(-L / 2 + .3, -.06), (L / 2 - .3, -.06)], fh * loggia + .12, .95, "iron"))
            b.band(s, H - .16, "string", mat="wall_tint", grow=.1)
    if roof == "tile":
        b.gable(d / 2, -w - .25, w + .25, H, d * .16, .35, .1, "roof_tile", "wall_tint", axis="x", cy=d / 2, snow=p["snow"])
        for x, o in ((-w, 1), (w, 0)):
            q = [(x, 0, H), (x, d, H), (x, d / 2, H + d * .16)]
            b.shell.add(q, [(0, 2, 1) if o else (0, 1, 2)], wall)
        b.place("chimney", (w * .45, d * .6, H + d * .1), 0, wall=wall, pots=1, w=.6, h=1.6)
        b.height = H + d * .16 + .3
        return
    if roof == "vault":                                           # low cross-sectioned barrel, the coast's limewashed roof
        rise = w * .34
        arc = [(w * math.cos(t), H + .3 + rise * math.sin(t)) for t in np.linspace(0, math.pi, 25)]
        b.extrude([(-w, H), (w, H)] + arc, 0, d, "wall_tint")
        b.height = H + rise + .3
        return
    b.flat_roof(-w, w, 0, d, H, .95, wall, "trim_stone", .22, "terracotta")
    if b.lod < 2 and p["rooftop"]:
        if rng.random() < .6:
            b.place("pergola", (0, d * .55, H), 0, w=round(b.width * .7, 1), d=2.8)
        else:
            b.place("solar_thermal", (-w * .4, d * .6, H), 0)
        b.place("chimney", (w * .6, d * .75, H), 0, wall=wall, pots=1, w=.55, d=.55, h=2.0)
        for i in range(rng.randrange(2, 6)):
            x = rng.uniform(-w + .5, w - .5)
            b.place("pot_plant", (x, .5, H + .02), rng.uniform(0, 6), size=round(rng.uniform(.6, 1.1), 1))
    b.height = H + 1


@style(width=13, depth=24, floors=1, wall="stucco", tint=[(.68, .64, .55), (.66, .55, .38)], trim=[(.58, .54, .46)], accent=[(.10, .22, .12), (.12, .20, .28)], use="hotel")
def amalfi_church(b):
    p, w, d, wall = b.p, b.width / 2, b.depth, b.p["wall"]
    H = 9.5
    for n, s in _sides(b, -w, w, 0, d).items():
        ops = [("door", 0, .3, 2.3, 4.0, dict(kind="arched", head="keystone", double=True, glazed=False))] if n == "front" else [W(x, 4.5, 1.2, 2.6, kind="arched", head="keystone") for x in bays(s.length, 5, 2)] if n not in p["blank"] else []
        b.storey(s, 0, H, wall, ops)
        b.band(s, H - .5, "classical", scale=.8, grow=1.0 if n == "front" else 0)
        if n == "front":
            for x in (-w + .5, -w * .42, w * .42, w - .5):
                b.on(s, lambda m: (m.box(x - .35, x + .35, -.18, 0, 0, H - .5, "trim_stone", .02), m.box(x - .45, x + .45, -.26, 0, H - .85, H - .5, "trim_stone", .02)))
            arc = [(w * .8 * math.cos(t), 3.4 * math.sin(t)) for t in np.linspace(0, math.pi, 21)]
            b.on(s, lambda m: [m.wall_poly(arc, -.05, wall), m.sweep([(0, 0)], [], wall) if False else None], z=H + .3)
            b.extrude([(x, z + H + .3) for x, z in arc], 0, .5, wall)
    b.gable(w, .5, d + .2, H, 2.6, .35, .1, "roof_tile", "wall_tint")
    r = w * .62                                                   # majolica dome on a drum
    b.shell.cyl(0, d * .68, H, H + 4.4, r, wall, 40)
    b.shell.lathe([(r + .25, H + 4.2), (r + .3, H + 4.5), (r * .99, H + 4.6)] + [(r * math.cos(t), H + 4.6 + r * 1.05 * math.sin(t)) for t in np.linspace(.03, 1.45, 14)], "majolica", 48, (0, d * .68, 0))
    b.shell.lathe([(.5, H + 4.5 + r), (.5, H + 6 + r), (.7, H + 6.1 + r), (0, H + 7 + r)], "trim_stone", 16, (0, d * .68, 0))
    tx, ty, t, zt = w + 1.9, 3.0, 1.9, 0.0
    for k, h in enumerate((9.0, 5.0, 4.2)):                       # bell tower
        q = t * (1 - .1 * k)
        for s in _sides(b, tx - q, tx + q, ty - q, ty + q).values():
            b.storey(s, zt, zt + h, wall, [W(0, 1.0, 1.3, 2.7, kind="arched", head="keystone", reveal=.5)] if k else [])
            b.band(s, zt + h - .3, "simple", grow=.3)
        zt += h
    b.shell.cap(rect(tx - t, tx + t, ty - t, ty + t), zt, wall)
    b.shell.lathe([(1.35, zt), (1.4, zt + .5)] + [(1.35 * math.cos(a), zt + .5 + 1.8 * math.sin(a)) for a in np.linspace(.05, 1.5, 9)] + [(0, zt + 2.5)], "majolica", 24, (tx, ty, 0))
    b.height = max(zt + 2.5, H + 7 + r)


# ================================================================= Alps and Nordic
WOODS = [(.16, .075, .032), (.105, .052, .026), (.21, .115, .055), (.075, .042, .026)]


def _gable_wall(b, s, z, rise, mat, openings=()):
    """Triangular gable, cut round rectangular openings by stacking thin bands."""
    half, cuts = s.length / 2, sorted({0.0, rise, *(o[2] for o in openings), *(o[2] + o[4] for o in openings)})
    at = lambda h: half * (1 - h / rise)
    for a, c in zip(cuts, cuts[1:]):
        xs = sorted((o[1] - o[3] / 2, o[1] + o[3] / 2) for o in openings if o[2] < c - 1e-6 and o[2] + o[4] > a + 1e-6)
        lo, hi, x = (-at(a), -at(c)), (at(a), at(c)), None
        prev = lo
        for x0, x1 in xs:
            b.on(s, lambda m: m.wall_poly([(prev[0], z + a), (x0, z + a), (x0, z + c), (prev[1], z + c)], 0, mat))
            prev = (x1, x1)
        pts = [(prev[0], z + a), (hi[0], z + a), (hi[1], z + c), (prev[1], z + c)]
        b.on(s, lambda m: m.wall_poly(pts if hi[1] - prev[1] > 1e-6 else pts[:3], 0, mat))
    for part, x, sill, w, h, kw in openings:
        b.put(s, part, x, z + sill, w=w, h=h, **{"wall": mat, **kw})


@style(width=12, depth=11, floors=3, floor_h=2.7, wall=["timber_log", "timber_dark"], tint=WOODS, trim=[(.62, .60, .54)], accent=[(.22, .028, .022), (.035, .085, .045), (.10, .05, .025)], use="home")
def chalet(b):
    p, rng, w, d, fh, wall = b.p, b.rng, b.width / 2, b.depth, b.p["floor_h"], b.p["wall"]
    H, rise = fh * (p["floors"] - 1) + .4, w * .46
    S = _sides(b, -w, w, 0, d)
    near = b.lod < 3
    for n, s in S.items():
        xs = bays(s.length, 2.7, .9)
        plaster = [] if n in p["blank"] else [("door", xs[0], .02, 1.15, 2.2, dict(kind="arched", head="none", frame="timber_dark", leaf="timber_dark"))] * (n == "front") + [W(x, .85, 1.0, 1.15, kind="shuttered", rows=2, trim="timber_dark") for x in (xs[1:] if n == "front" else xs)]
        b.storey(s, 0, fh, "stucco_white", plaster)
        b.on(s, lambda m: m.box(-s.length / 2 - .04, s.length / 2 + .04, -.10, 0, 0, .7, "rubble_stone", 0, skip=("+y",)))
        for k in range(1, p["floors"] - 1):
            z0, z1 = fh * k, H if k == p["floors"] - 2 else fh * (k + 1)
            ops = [] if n in p["blank"] else [("door", x, .06, 1.1, 2.15, dict(double=True, frame="frame_white", transom=False)) if n == "front" and i == len(xs) // 2 else W(x, .85, 1.0, 1.2, kind="shuttered", rows=2, trim="timber_dark") for i, x in enumerate(xs)]
            b.storey(s, z0, z1, wall, ops)
            if near:
                b.on(s, lambda m: m.box(-s.length / 2 - .06, s.length / 2 + .06, -.09, 0, z0 - .13, z0 + .13, "timber_dark", .012))
        if n in ("left", "right"):
            continue
        ops = [] if n == "back" and n in p["blank"] else [("door", 0, .06, 1.1, 1.95, dict(double=True, frame="frame_white", transom=False)), W(-1.75, .7, .9, 1.05, kind="shuttered", rows=2, trim="timber_dark"), W(1.75, .7, .9, 1.05, kind="shuttered", rows=2, trim="timber_dark")]
        _gable_wall(b, s, H, rise, wall, ops if w > 4.5 else [])
    if near:
        b.put(S["front"], "balcony", 0, fh + .05, w=round(b.width - .5, 1), d=1.25, rail="timber")
        b.put(S["front"], "balcony", 0, H + .05, w=5.6, d=1.1, rail="timber")
        for x in np.arange(-w + .5, w - .4, .42):                 # flower boxes along the main balcony
            b.place("flowers", (x, -1.38, fh + .82), rng.uniform(0, 6), lod=b.lod, seed=rng.randrange(4)) if p["snow"] == 0 else None
        for x in (-w, -w * .5, w * .5, w):                        # purlins carry the overhang
            zz = H + rise * (1 - abs(x) / w) - .06
            b.box(x - .11, x + .11, -1.55, .1, zz - .26, zz, "timber_dark", .02)
            b.box(x - .11, x + .11, d - .1, d + .8, zz - .26, zz, "timber_dark", .02)
        b.box(-.12, .12, -1.55, .1, H + rise - .32, H + rise - .06, "timber_dark", .02)
        b.put(S["front"], "wall_lamp", bays(b.width, 2.7, .9)[0] + 1.0, 1.95)
    b.gable(w, -1.7, d + .9, H, rise, 1.15, .18, "slate", "timber_dark", snow=p["snow"])
    b.place("chimney", (w * .42, d * .62, H + rise * .66), 0, wall="stucco_white", w=.8, d=.8, h=1.7 + p["snow"], pots=1) if near else None


@style(width=18, depth=13, floors=4, floor_h=2.9, wall="stucco", tint=[(.64, .60, .50), (.62, .50, .32), (.66, .64, .58)], trim=[(.40, .36, .30)], accent=[(.03, .085, .05), (.20, .03, .025)], use="hotel")
def alpine_hotel(b):
    p, rng, w, d, fh = b.p, b.rng, b.width / 2, b.depth, b.p["floor_h"]
    H, rise = fh * (p["floors"] - 1) + .6, d * .30
    S = _sides(b, -w, w, 0, d)
    for n, s in S.items():
        xs = bays(s.length, 2.6, .9)
        mid = len(xs) // 2
        for k in range(p["floors"] - 1):
            z0, z1 = fh * k + (.6 if k else 0), fh * (k + 1) + .6
            wall = "timber_dark" if k == p["floors"] - 2 else p["wall"]
            if n in p["blank"]:
                ops = []
            elif n == "front" and k == 0:
                ops = [("door", x, .05, 1.7, 2.6, dict(double=True, kind="arched", head="keystone", leaf="timber_dark", use="shop")) if i == mid else W(x, .9, 1.35, 1.75, kind="arched", head="keystone", use="shop") for i, x in enumerate(xs)]
            else:
                ops = [W(x, .85, 1.0, 1.35, kind="shuttered", rows=2) for x in xs]
            b.storey(s, z0, z1, wall, ops)
            if n == "front" and k == 1 and b.lod < 3:
                b.put(s, "balcony", 0, z0 + .05, w=round(b.width * .6, 1), d=1.1, rail="timber")
        b.on(s, lambda m: m.box(-s.length / 2 - .03, s.length / 2 + .03, -.08, 0, 0, .65, "rubble_stone", 0, skip=("+y",)))
        if n in ("left", "right"):
            _gable_wall(b, s, H, rise, "timber_dark", [W(0, .7, 1.0, 1.2, kind="shuttered", rows=2)] if n not in p["blank"] else [])
    if p["sign"] is not False and b.lod < 3:
        b.put(S["front"], "sign", 0, fh * 2 + .2, out=.06, text=p["sign"] or rng.choice(("GASTHOF", "BERGHOF", "POST")), size=.5, lit=False, face="wide", depth=.02)
    b.gable(d / 2, -w - 1.0, w + 1.0, H, rise, 1.0, .18, "slate", "timber_dark", axis="x", cy=d / 2, snow=p["snow"])
    for x in (-w * .5, w * .55):
        b.place("chimney", (x, d * .62, H + rise * .72), 0, wall="stucco_white", w=.8, d=.7, h=1.6 + p["snow"], pots=2)


@style(width=6, depth=9, floors=1, floor_h=2.7, wall="timber_red", tint=[(.27, .026, .018), (.24, .030, .020), (.25, .028, .018), (.42, .25, .055), (.55, .53, .48)], trim=[(.66, .65, .61)], accent=[(.62, .61, .57)], use="home", stilts=0.0)
def rorbu(b):
    p, rng, w, d, wall = b.p, b.rng, b.width / 2, b.depth, b.p["wall"]
    z, H, rise = p["stilts"], p["stilts"] + 2.7, b.width / 2 * .95
    S = _sides(b, -w, w, 0, d)
    for n, s in S.items():
        xs = bays(s.length, 2.3, .6)
        ops = [] if n in p["blank"] else [("door", xs[-1], .05, 1.0, 2.15, dict(transom=False, leaf="trim_paint"))] * (n == "front") + [W(x, .8, 1.1, 1.2, kind="casement", rows=2, trim="trim_paint") for x in (xs[:-1] if n == "front" else xs)]
        b.storey(s, z, H, wall, ops)
        for o in ops if b.lod < 3 else ():                        # white surround boards
            _, x, sill, ww, hh, _ = o
            b.on(s, lambda m: [m.box(x + q * (ww / 2 + .06) - .06, x + q * (ww / 2 + .06) + .06, -.03, 0, z + sill - .1, z + sill + hh + .1, "trim_paint", .006) for q in (-1, 1)] + [m.box(x - ww / 2 - .12, x + ww / 2 + .12, -.035, 0, z + sill + hh, z + sill + hh + .13, "trim_paint", .006)])
        if n in ("front", "back"):
            _gable_wall(b, s, H, rise, wall, [W(0, .5, .8, .95, kind="casement", rows=2, trim="trim_paint")] if n not in p["blank"] else [])
        for x in (-s.length / 2, s.length / 2):
            b.on(s, lambda m: m.box(x - .08, x + .08, -.03, .02, z, H, "trim_paint", .006))
    b.gable(w, -.45, d + .45, H, rise, .4, .10, "slate" if rng.random() < .6 else "roof_metal", "trim_paint", snow=p["snow"])
    if z > .1:
        b.box(-w - .1, w + .1, -1.8, d + .1, z - .16, z, "timber_dark", .01)
        for x in np.linspace(-w + .2, w - .2, 3):
            for y in np.linspace(-1.6, d - .2, 5):
                b.shell.cyl(x, y, -2.5, z - .16, .13, "timber_dark", 10)
        b.on(S["front"], lambda m: PARTS["balcony"].__globals__["_rail"](m, b.lod, [(-w, -1.75), (w - 1.6, -1.75)], z, 1.0, "timber"))
    else:
        b.box(-w - .05, w + .05, -.05, d + .05, -.4, .16, "concrete", .01)
    b.put(S["front"], "wall_lamp", bays(b.width, 2.3, .6)[-1] - .75, z + 2.0)
    b.place("chimney", (w * .25, d * .6, H + rise * .75), 0, wall="brick_red", w=.55, d=.55, h=1.2 + p["snow"], pots=0)


@style(width=8, depth=11, floors=2, floor_h=2.7, wall="corrugated", tint=[(.62, .62, .59), (.60, .58, .50), (.20, .28, .34)], trim=[(.66, .65, .61)], accent=[(.24, .035, .025), (.05, .11, .06), (.06, .09, .15)], use="home")
def farmhouse(b):
    p, w, d, wall = b.p, b.width / 2, b.depth, b.p["wall"]
    fh = p["floor_h"]
    H, rise = fh * (p["floors"] - 1) + 1.0, w * .85
    S = _sides(b, -w, w, 0, d)
    for n, s in S.items():
        xs = bays(s.length, 2.5, .8)
        ops = [] if n in p["blank"] else [("door", xs[len(xs) // 2], .25, 1.0, 2.1, dict(transom=False))] * (n == "left") + [W(x, 1.0, 1.05, 1.3, kind="casement", rows=2, trim="trim_paint", head="flat") for i, x in enumerate(xs) if not (n == "left" and i == len(xs) // 2)]
        b.storey(s, 0, H, wall, ops)
        b.on(s, lambda m: (m.box(-s.length / 2 - .02, s.length / 2 + .02, -.06, 0, -.3, .3, "concrete", .01), [m.box(x - .07, x + .07, -.03, .02, .3, H, "trim_paint", .006) for x in (-s.length / 2, s.length / 2)]))
        if n in ("front", "back"):
            _gable_wall(b, s, H, rise, wall, [W(x, .35, .95, 1.25, kind="casement", rows=2, trim="trim_paint", head="flat") for x in (-.9, .9)] if n not in p["blank"] else [])
    b.gable(w, -.3, d + .3, H, rise, .28, .08, "roof_metal", "trim_paint", snow=p["snow"])
    b.place("chimney", (0, d * .5, H + rise), 0, wall="stucco_white", w=.6, d=.6, h=.9 + p["snow"], pots=0)


@style(width=11, depth=24, floors=1, wall="concrete", tint=[(.52, .51, .47), (.42, .41, .38)], trim=[(.60, .59, .56)], accent=[(.24, .035, .025), (.05, .11, .06), (.22, .23, .24)], use="industry")
def barn(b):
    p, w, d = b.p, b.width / 2, b.depth
    H, rise = 3.0, w * .62
    for n, s in _sides(b, -w, w, 0, d).items():
        ops = [] if n in p["blank"] else [("garage_door", 0, .02, 3.6, 2.7, dict(kind="panel", leaf="accent_paint"))] if n == "front" else [W(x, 1.3, 1.1, .8, kind="steel", frame="frame_white") for x in bays(s.length, 3.4, 1.0)]
        b.storey(s, 0, H, p["wall"], ops)
        if n in ("front", "back"):
            _gable_wall(b, s, H, rise, "corrugated", [W(0, .9, 1.1, 1.1, kind="casement", rows=2)])
    b.gable(w, -.25, d + .25, H, rise, .25, .08, "roof_metal", "trim_paint", snow=p["snow"])


# ================================================================= stone city blocks (Nocturne)
def _stone_block(b, triple):
    p, w, d, fh = b.p, b.width / 2, b.depth, b.p["floor_h"]
    g, wall = 5.6, p["wall"]
    H = g + fh * (p["floors"] - 1)
    if b.lod == 3:
        return _mass(b, H, 2.6)
    for n, s in _sides(b, -w, w, 0, d).items():
        if n in p["blank"]:
            _party(b, s, H, "brick_brown")
            continue
        xs = bays(s.length, 4.6 if triple else 2.9, .9)
        mid = len(xs) // 2
        ww = 3.4 if triple else 1.35
        b.storey(s, 0, g, wall, [("door", x, .05, 2.2, 4.0, dict(kind="arched", double=True, head="keystone", leaf="metal_bronze", frame="metal_bronze", use="shop")) if n == "front" and i == mid else W(x, .7, min(ww, 2.4), 3.6, kind="arched", head="keystone", frame="metal_bronze", reveal=.4, use="shop") for i, x in enumerate(xs)])
        b.band(s, g - .3, "simple", grow=.2)
        for k in range(p["floors"] - 1):
            z = g + k * fh
            b.storey(s, z, z + fh, wall, [W(x, .85, ww, 2.3, kind="casement" if not triple else "fixed", cols=2 if not triple else 3, rows=2, head="hood" if k == 0 else "flat", reveal=.32, frame="frame_dark") for x in xs])
        b.band(s, H - fh - .1, "string", grow=.1)
        b.on(s, lambda m: PARTS["cornice"](m, b.lod, length=s.length + 1.2, kind="classical", mat="metal_bronze" if not triple else "trim_stone", scale=1.4), z=H - .5)
        if n == "front":
            for x in (xs[mid] - 1.7, xs[mid] + 1.7):
                b.put(s, "wall_lamp", x, 3.0)
    b.flat_roof(-w, w, 0, d, H, 1.1, wall)
    if triple and p["rooftop"]:
        b.place("roof_sign_frame", (0, 2.5, H), 0, w=round(b.width * .55, 1), h=3.2)
    _rooftop(b, -w, w, 5, d, H, ["bulkhead", "hvac", "chimney", "vent", "vent", "skylight"])
    b.height = H + 1.2


@style(width=22, depth=18, floors=6, floor_h=3.8, wall="granite_dark", tint=[(.095, .092, .09), (.12, .105, .095)], trim=[(.16, .15, .14)], accent=DARKS, use="office")
def granite_block(b):
    _stone_block(b, False)


@style(width=26, depth=20, floors=7, floor_h=4.0, wall="limestone", tint=[(.24, .21, .175), (.20, .185, .165)], trim=[(.27, .245, .21)], accent=DARKS, use="office")
def press_building(b):
    _stone_block(b, True)


@style(width=9, depth=9, height=48.0, floors=1, wall="limestone", tint=[(.40, .37, .31)], trim=[(.46, .43, .37)], accent=[(.05, .09, .075)], use="vacant")
def clock_tower(b):
    p, w, d, H, wall = b.p, b.width / 2, b.depth, b.p["height"], b.p["wall"]
    for s in _sides(b, -w, w, 0, d).values():
        n = max(1, int((H * .55 - 4) / 6))
        b.storey(s, 0, 4, wall, [("door", 0, .05, w * .5, 3.2, dict(kind="arched", head="keystone", glazed=False))] if s.name == "front" else [])
        h = (H * .55 - 4) / n
        for k in range(n):
            b.storey(s, 4 + k * h, 4 + (k + 1) * h, wall, [W(0, h * .35, w * .2, min(2.6, h * .45), kind="arched", head="keystone")])
        b.storey(s, H * .55, H * .72, wall)
        r = w * .6
        b.put(s, "clock_face", 0, H * .635, r=round(r, 2))
        for z in (H * .55, H * .72, H * .9):
            b.band(s, z - .3, "classical", brackets=b.lod < 2, scale=.9, grow=1.0)
        b.storey(s, H * .72, H * .9, wall, [W(x, H * .025, w * .42, H * .13, kind="arched", head="keystone", reveal=.6, use="vacant") for x in (-w * .45, w * .45)])
        for x in (-w + .3, w - .3):
            b.on(s, lambda m: m.box(x - .3, x + .3, -.15, 0, 0, H * .9, "trim_stone", .02 if b.lod == 0 else 0))
    o = .5
    b.shell.add([(-w - o, -o, H * .9 + .4), (w + o, -o, H * .9 + .4), (w + o, d + o, H * .9 + .4), (-w - o, d + o, H * .9 + .4), (0, d / 2, H * .9 + w * 2.4)],
                [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4), (3, 2, 1, 0)], "slate")
    b.shell.lathe([(.12, 0), (.05, 2.4), (0, 2.5)], "metal_bronze", 8, (0, d / 2, H * .9 + w * 2.4 - .3))
    b.height = H * .9 + w * 2.4 + 2
