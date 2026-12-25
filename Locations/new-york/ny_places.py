"""Buildings, theatre boards and marquees, bridge anchorage with its cable tower, far skyline (lap coordinates 200..770)."""
import math, random
import bpy
import numpy as np
import ny_plan as plan
import ny_kit as nk
from ny_kit import B, M, Matrix, Vector, light, text
import buildings as W

FR, FL, H, LAP = plan.FACE_R, plan.FACE_L, plan.HALF, plan.LAP
J0, J1, J2 = plan.J0, plan.J1, plan.J2
PORTAL = plan.MOUTH + LAP
SIDEWALK = 4.                                            # building line of the cross streets behind their kerb
CX = plan.AXIS                                           # axis of anchorage and bridge


# ------------------------------------------------------------------------------------------------ street walls
def plots(r, y0, y1, pool):
    """[(style, y, width, floors)] filling y0..y1 without gaps."""
    out, y, last = [], y0, None
    lim = {"tenement": (6.4, 8.8), "prewar": (17., 25.), "warehouse": (15., 22.), "glass_tower": (22., 28.), "deco_tower": (24., 28.), "rowhouse": (6., 6.8)}
    while y1 - y > 1.:
        left = y1 - y
        fit = [s for s in pool if lim[s][0] <= left + 1e-6 and (s != last or s == "tenement")] or ["tenement"]
        s = r.choice(fit); w = r.uniform(*lim[s])
        if left - w < 6.4:
            w = left if left <= lim[s][1] * 1.25 else left - 6.6
        out.append((s, y, w)); y += w; last = s
    return out


FLOORS = {"tenement": (4, 7), "prewar": (9, 17), "warehouse": (6, 10), "glass_tower": (18, 34), "deco_tower": (22, 34), "rowhouse": (4, 5)}
STOCK = {"A": ["tenement"] * 5 + ["prewar"] * 3 + ["warehouse"], "T": ["prewar"] * 3 + ["warehouse"] * 3 + ["tenement"] * 2 + ["glass_tower", "deco_tower"]}


# frontage kept for the hero stores: (from, to, side)
RESERVED = ((290.6, 299.2, "R"), (351.0, 357.05, "R"), (374.9, 387.2, "R"), (461.8, 480.4, "R"))
WINTER = "winter"


def carve(run, cuts):
    """Takes the reserved ranges out of a finished row; what is left of a cut building becomes a walk-up of that width."""
    for a, e in cuts:
        out = []
        for s, y, w in run:
            for p, q in ((y, min(y + w, a)), (max(y, e), y + w)):
                if y + w <= a or y >= e:
                    out.append((s, y, w)); break
                n = max(1, round((q - p) / 7.6))
                if q - p > 4.4:
                    out += [("warehouse", p, q - p)] if 14. < q - p < 23. else [("tenement", p + (q - p) * i / n, (q - p) / n) for i in range(n)]
        run = out
    return run


def hero_stores(col):
    """Shops with real rooms where the car stops or passes at 7 to 20 m, each under its own building. Returns the streets of stores.py."""
    import stores
    q = math.pi / 2; k = W.Kit("nyH", seed=21); st = [stores.Street(n, seed=i + 4) for i, n in enumerate(("ny_corner", "ny_south", "ny_north"))]
    y0 = J1 + SIDEWALK + H; c, s, n = st
    # the corner that faces the car at the red light: deli, instruments of light, sports shoes under one corner block
    x = FR + .12
    for kind in ("deli", "electronics", "sneaker"):
        w = stores.SIZE[kind][0] if stores.SIZE else {"deli": 7., "electronics": 6.4, "sneaker": 7.6}[kind]
        c.add(kind, (x + w / 2, y0, .15), 0.); x += w + .04
    wide = x - FR; k.add("tenement", (FR + wide / 2, y0 - .02, .15 + 4.65), 0., width=round(wide, 2), depth=12., floors=7, lod=0, ground="plain", blank=("back", "right"), lit=1.25, clutter=.7, rooftop=["water_tower", "bulkhead", "vent"])
    for dx in (5.6, 15.8):
        k.part("fire_escape", at=(FR + dx, y0 - .02, .15 + 4.65 + .4), yaw=0., floors=6, w=3.4)
    c.add("newsstand", (plan.KERB_R + 2.35, 390.2, .15), q)
    p = s.add("pharmacy", (FR, 294.9, .15), -q); s.over(k, "tenement", p, floors=5, lod=1, blank=("back", "left", "right"), lit=1.1)
    p = s.add("pizza", (FR, 354.45, .15), -q); s.over(k, "tenement", p, floors=5, lod=1, blank=("back", "left"), lit=1.2, rooftop=["water_tower", "chimney"])
    p = n.add("diner", (FR, 466.4, .15), -q); s_ = n.add("theatre", (FR, 475.6, .15), -q)
    n.over(k, "tenement", p, floors=6, lod=1, blank=("back", "left", "right"), lit=1.2, width=9.2); n.over(k, "tenement", s_, floors=7, lod=1, blank=("back", "left", "right"), lit=1.2, width=9.2)
    k.build(col)
    for z, cam in ((c, (0., 344., 1.5)), (s, (0., 322., 1.5)), (n, (0., 452., 1.5))):
        z.build(col, camera=cam, season=WINTER)
    flank(col, y0, 12.2)
    return st, k


def flank(col, y0, depth):
    """Avenue side of the corner block: tiled shop wall with a stone foot, one display window, two lit poster cases, standpipe, meters, a pull-down gate."""
    b = B(); f = FR; y1 = y0 + depth; q = -math.pi / 2; X = lambda a, e: (f - e, f - a)
    def slab(a, e, p, r, z0, z1, m, v=.01):
        b.box((X(a, e)[0], p, z0), (X(a, e)[1], r, z1), m, v)
    slab(-.2, .05, y0 + .1, y1, .15, 4.95, "NY_TileDark", 0); slab(0, .12, y0 + .1, y1, .15, .75, "NY_StoneTrim", .02); slab(0, .22, y0 + .05, y1, 4.35, 4.72, "NY_StoneTrim", .03); slab(0, .30, y0 + .05, y1, 4.72, 4.84, "NY_Gold", .02)
    for y in (y0 + .32, y0 + 4.4, y0 + 8.4, y1 - .3):
        slab(0, .16, y - .24, y + .24, .15, 4.35, "NY_StoneTrim", .03)
    for i, (y, kind) in enumerate(((y0 + 1.45, "rings"), (y0 + 3.15, "city"), (y0 + 6.4, "dunes"))):
        m = "NY_Case_" + kind
        if m not in bpy.data.materials:
            nk.led(m, art(kind), gain=1.1)
        w = .62 if i < 2 else 1.5; slab(.02, .15, y - w - .07, y + w + .07, 1.05, 3.05, "TK_AluDark", .015)
        b.quad(*[(f - .156, y - e * w, z) for e, z in ((-1, 1.12), (1, 1.12), (1, 2.98), (-1, 2.98))], m, (0., 0., .62 if i < 2 else 1., 1.))
        b.tube([(f - .1, y, 3.75), (f - .5, y, 3.95), (f - .62, y, 3.72)], .018, "NY_PoleDark", 6); b.lathe([(.03, .1), (.14, .0), (.13, -.01)], "NY_PoleDark", (f - .62, y, 3.62), 14); b.lathe([(.12, .0), (0, .012)], "NY_CartGlow", (f - .62, y, 3.61), 12)
        light("shop", (f - .62, y, 3.55), (f - .1, y, 1.6), (1., .78, .5), 34., (.2, .2), 130, False, 85.)
    for i in range(6):                                   # goosenecks along the band: they wash the brick above the shops
        x = FR + 1.6 + i * 3.55; b.tube([(x, y0 - .05, 5.05), (x, y0 - .75, 5.2), (x, y0 - .85, 5.45)], .02, "NY_PoleDark", 6); b.lathe([(.03, -.12), (.13, .02), (.12, .04)], "NY_PoleDark", (x, y0 - .85, 5.5), 12)
        light("shop", (x, y0 - .85, 5.6), (x, y0 + .6, 9.4), (1., .74, .46), 46., (.25, .25), 140, False, 85.)
    text(b, "TONIGHT ON MERRIDEW", "Oswald", (f - .17, y0 + 6.4, 3.16), .17, "NY_Letter", q, 2.7)
    for i in range(24):                                  # roller gate of the service entrance
        slab(.0, .06 + .02 * (i % 2), y0 + 8.8, y1 - .6, .2 + i * .115, .31 + i * .115, "TK_Galv", 0)
    slab(0, .12, y0 + 8.7, y1 - .5, 2.96, 3.3, "NY_PoleDark", .03)
    for y in (y0 + 4.85, y0 + 5.0):                      # standpipe and meters beside the poster
        b.tube([(f - .1, y - .02, .55), (f - .22, y - .02, .55)], .05, "NY_Gold", 10)
    for i in range(3):
        slab(.05, .22, y0 + 8.05 - i * .28 - .1, y0 + 8.05 - i * .28 + .1, 1.3, 1.6, "TK_Galv", .03)
    b.tube([(f - .09, y0 + 8.62, .2), (f - .09, y0 + 8.62, 4.6)], .045, "TK_Galv", 8)
    b.obj("NY_Flank", col)


def water_towers(col, kits):
    """Tanks at the front edge of lower roofs, dark against the glowing sky."""
    k = W.Kit("nyW", seed=8); r = random.Random(3); last = -99.
    for kit, _ in kits:
        for o in getattr(kit, "buildings", ()):
            x, y, z = o.at; h = z + o.height
            if abs(x) < 25. and 14. < h < 52. and y - last > 13.:
                s = 1 if x > 0 else -1; k.part("water_tower", at=(x + s * 3.4, y + r.uniform(-1.5, 1.5), h), r=r.uniform(1.6, 2.05), h=r.uniform(3.4, 4.2), legs=r.uniform(3., 4.4)); last = y
    k.build(col)


def trees(col):
    """Bare honey locusts in kerb pits, wound with small warm lamps for the winter."""
    import vegetation
    lib = vegetation.Library(quality="draft", season="winter", states={"locust": "bare"}); src = [lib.asset("locust", i, 1).data for i in range(2)]; me2 = []
    g = np.random.default_rng(4)
    for me in src:
        v = np.empty(len(me.vertices) * 3, "f"); me.vertices.foreach_get("co", v); v = v.reshape(-1, 3); r = np.hypot(v[:, 0], v[:, 1])
        ok = np.flatnonzero((v[:, 2] > 1.) & (v[:, 2] < 7.5) & (r < 2.6)); w = np.where(v[ok, 2] < 3., 2.5, 1.); b = B(); bulbs(b, [tuple(p) for p in v[g.choice(ok, 420, p=w / w.sum())] + g.normal(0, .025, (420, 3))], .013, "NY_Fairy"); me2.append(b.mesh("NY_FairyLights%d" % len(me2)))
    pit = B()
    pit.box((-.62, -.75, -.02), (.62, .75, .012), "TK_Black", 0)
    for i in range(12):
        if abs(i - 5.5) > 1.6:
            pit.box((-.6, -.74 + i * .124, .005), (.6, -.68 + i * .124, .022), "TK_Iron", .003)
    pit = pit.mesh("NY_TreePit")
    for i, (x, y) in enumerate([(plan.KERB_R + .95, y) for y in (284.6, 301.8, 321.6, 338.)] + [(plan.KERB_L - .95, y) for y in (281., 305., 327., 341.5, 545., 562.)] + [(plan.KERB_R + .95, y) for y in (536.5, 565.5)]):
        a = float(g.uniform(0, 6.28)); sc = float(g.uniform(.62, .78))
        for m in (src[i % 2], me2[i % 2]):
            o = nk.inst(m, "NY_Tree", col, (x, y, .15), a); o = o or col.objects[-1]; o.scale = (sc,) * 3
        nk.inst(pit, "NY_TreePit", col, (x, y, .15), 0.)
        light("tree", (x, y, 3.1), (x, y, 0.), (1., .72, .42), 16., (.9, .9), 175, False, 80.)
    if lib.col.name in bpy.context.scene.collection.children:
        bpy.context.scene.collection.children.unlink(lib.col)


def streets(col):
    import buildings_shops                               # names of the shared list that belong to real shops
    for n in buildings_shops.TRADES.values():
        n[1][:] = [{"SECOND STORY BOOKS": "BOOKS UPSTAIRS", "HALCYON": "LINDEN & WREN"}.get(q, q) for q in n[1]]
    r = random.Random(47); kits = []; PLAIN.clear()
    c = SIDEWALK + H
    for tag, y0, y1, pool in (("A0", 208., J0 - c, "A"), ("A1", J0 + c, J1 - c, "A"), ("T1", J1 + c, J2 - c, "T"), ("T2", J2 + c, PORTAL - .4, "T")):
        for side in "RL":
            k = W.Kit(f"ny{tag}{side}", seed=1912)
            run = plots(r, y0, y1, STOCK[pool])
            run = carve(run, [q[:2] for q in RESERVED if q[2] == side])
            for i, (s, y, w) in enumerate(run):
                right = side == "R"
                near, far = ("right", "left") if right else ("left", "right")       # sides as seen from the avenue
                blank = {"back"} | ({near} if i or tag == "A0" else set()) | ({far} if i < len(run) - 1 or tag == "T2" else set())
                kw = dict(width=round(w - .02, 2), floors=r.randint(*FLOORS[s]), lod=1, blank=tuple(sorted(blank)), lit=r.uniform(.8, 1.3), depth=20., clutter=.6)
                if s == "prewar":
                    kw["ground"] = "lobby" if pool == "A" and r.random() < .5 else "shop"
                elif s in ("warehouse", "glass_tower", "deco_tower"):
                    kw["ground"] = "shop"
                if s == "glass_tower":
                    kw["form"] = r.choice(("setback", "slab"))
                if s in ("glass_tower", "deco_tower"):
                    kw["use"] = r.choice(("office", "hotel")); kw["depth"] = 24.
                if s == "glass_tower":
                    PLAIN.append((side, y, y + w))
                k.add(s, (FR if right else FL, y + w / 2, .15), -math.pi / 2 if right else math.pi / 2, **kw)
            kits.append((k, True))
    for j, J in enumerate((J0, J1, J2)):                 # what can be seen down the cross streets
        k = W.Kit(f"nyS{j}", seed=33 + j)
        for sx, x0, x1 in ((1, FR + 25., 78.), (-1, FL - 25., -86.)):
            for sy in (-1, 1):
                x = x0
                while abs(x1 - x) > 7:
                    s = r.choice(("tenement", "tenement", "rowhouse", "warehouse")); w = {"tenement": 7.6, "rowhouse": 6.4, "warehouse": 16.}[s]
                    w = min(w, abs(x1 - x)); k.add(s, (x + sx * w / 2, J + sy * c, .15), 0. if sy > 0 else math.pi, width=w, depth=13., floors=r.randint(*FLOORS[s]), lod=2, blank=("back", "left", "right"))
                    x += sx * w
        kits.append((k, False))
    k = W.Kit("nyT", seed=7)                             # towers behind the street wall, with sky left between them
    for x, y, s, h, f in ((50., 318., "glass_tower", 128., "setback"), (54., 432., "deco_tower", 150., None), (48., 474., "glass_tower", 92., "slab"), (56., 574., "glass_tower", 118., "taper"),
                          (-64., 312., "deco_tower", 112., None), (-60., 408., "glass_tower", 168., "taper"), (-70., 466., "glass_tower", 104., "slab"), (-62., 560., "deco_tower", 138., None)):
        k.add(s, (x, y, 0.), W.face(x, y, 0., y), height=h, lod=3, **({"form": f} if f else {}))
    kits.append((k, False))
    n = 0
    water_towers(col, kits[:8])
    for k, lamps in kits:
        k.build(col)
        for l in k.lights() if lamps else ():
            if l["kind"] in ("shop_spill", "canopy"):
                p, d = l["pos"], l["dir"]; n += 1
                light("shop", p, [a + 2 * b for a, b in zip(p, d)], (1., .66, .36) if n % 4 else (1., .84, .66), min(l["watts"], 110.) * (1.15 if l["kind"] == "shop_spill" else .8), (max(l["size"], .8), 1.6 if l["kind"] == "shop_spill" else 1.), 165, False, 85.)
    return kits


PLAIN = []                                               # glass frontages that need dressing: (side, y0, y1)
SHOPS_ = (("NORTHWALL", "GALLERY"), ("CORAL & PINE", "HOMEWARES"), ("THE READING ROOM", "BOOKS  PRINTS  MAPS"), ("ARGYLE", "MENSWEAR"), ("FIDDLE & REED", "INSTRUMENTS"))


def dress(col, i, side, y0, y1):
    """Stone piers, a lettered fascia, display plinths and framed posters on a glass ground floor, all just proud of the pane."""
    b = B(); s = 1 if side == "R" else -1; f = FR if side == "R" else FL; w = y1 - y0; n = max(2, round(w / 3.4)); p = w / n
    X = lambda d0, d1: sorted((f - s * d0, f - s * d1))
    for k in range(n + 1):
        y = min(max(y0 + k * p, y0 + .28), y1 - .28); b.box((X(0, .22)[0], y - .26, .15), (X(0, .22)[1], y + .26, 4.5), "NY_StoneTrim", .03); b.box((X(0, .3)[0], y - .32, .15), (X(0, .3)[1], y + .32, .8), "NY_Stone", .03)
    b.box((X(0, .34)[0], y0, 3.75), (X(0, .34)[1], y1, 4.7), "NY_BoardBack", .03); b.box((X(0, .42)[0], y0, 4.7), (X(0, .42)[1], y1, 4.86), "NY_Gold", .02)
    a, c = SHOPS_[i % len(SHOPS_)]; yc = (y0 + y1) / 2
    text(b, a, "Limelight", (f - s * .37, yc, 4.05), .5, "NY_Letter", -s * math.pi / 2, w * .6, depth=.02)
    for q, t in ((y0 + p / 2, c), (y1 - p / 2, c)):
        text(b, t, "Oswald", (f - s * .355, q, 4.12), .2, "NY_Letter", -s * math.pi / 2, p * .8)
    for k in range(n):
        y = y0 + (k + .5) * p; door = k == n // 2
        b.box((X(.02, .07)[0], y - p / 2 + .28, .15 if not door else 2.55), (X(.02, .07)[1], y + p / 2 - .28, .62 if not door else 2.62), "TK_AluDark", .008)
        for e in ((-.33, .33) if not door else (-.55, 0., .55)):
            b.box((X(.02, .07)[0], y + e * p - .025 if not door else y + e - .03, .15), (X(.02, .07)[1], y + e * p + .025 if not door else y + e + .03, 3.75 if not door else 2.6), "TK_AluDark", .006)
        b.box((X(.02, .07)[0], y - p / 2 + .28, 2.95), (X(.02, .07)[1], y + p / 2 - .28, 3.0), "TK_AluDark", .006)
        if door:
            continue
        kind = ("rings", "petals", "deep", "dunes", "city", "waves")[(i * 2 + k) % 6]; m = "NY_Poster_" + kind
        if m not in bpy.data.materials:
            nk.led(m, art(kind), gain=.75)
        if k % 2:                                       # framed poster
            h = 1.7; v = [(f - s * .09, y + q * .62 * s, z) for q, z in ((1, .95), (-1, .95), (-1, .95 + h), (1, .95 + h))]
            b.box((X(.03, .085)[0], y - .68, .89), (X(.03, .085)[1], y + .68, 1.01 + h), "TK_Black", .01); b.quad(*v, m, (.1, .0, .62, 1.))
        else:                                           # stepped display with objects against the light
            for q in range(5):
                yy = y - .8 + q * .4; hh = .35 + .28 * ((q * 7 + i + k) % 4)
                b.box((X(.02, .16)[0], yy - .15, .62), (X(.02, .16)[1], yy + .15, .62 + hh), "NY_Cart" if q % 2 else "TK_Wood", .01)
                b.lathe([(0, 0), (.09, .0), (.13, .12), (.05, .26), (.065, .34), (0, .35)], ("NY_Red", "NY_Blue", "NY_Gold", "NY_White")[(q + k) % 4], (f - s * .12, yy, .62 + hh), 14)
    b.obj(f"NY_Dress{i}", col)


# ------------------------------------------------------------------------------------------------ LED pictures, drawn as arrays
def _hsv(h, s, v):
    i = np.floor(h * 6); f = h * 6 - i; p, q, t = v * (1 - s), v * (1 - f * s), v * (1 - (1 - f) * s); i = i.astype(int) % 6
    return np.stack([np.choose(i, c) for c in ((v, q, p, p, t, v), (t, v, v, q, p, p), (p, p, t, v, v, q))], -1)


def picture(kind, w=512, h=384):
    """Original abstract artwork, bottom row first; periodic across the width so it can scroll."""
    x, y = np.meshgrid((np.arange(w) + .5) / w, (np.arange(h) + .5) / h); T = 2 * np.pi; o = np.ones_like(x)
    ramp = lambda *c: np.stack([np.interp(y, np.linspace(0, 1, len(c)), [q[i] for q in c]) for i in range(3)], -1)
    lay = lambda im, m, c: im * (1 - m[..., None]) + m[..., None] * np.array(c)
    edge = lambda d, s=.006: np.clip(.5 - d / s, 0, 1)
    if kind == "dunes":
        im = ramp((.98, .45, .10), (.98, .32, .22), (.55, .12, .42), (.10, .05, .30))
        im = lay(im, edge(np.hypot((x - .68) * w / h, y - .62) - .16), (1., .86, .45))
        for i in range(5):
            im = lay(im, edge(y - (.44 - .09 * i + .05 * np.sin(T * (x * (1 + i % 2) + i * .23)) + .02 * np.sin(T * (3 * x + i * .4)))), (.55 - .1 * i, .10 - .016 * i, .24 - .03 * i))
    elif kind == "waves":
        f = np.sin(T * (2 * x + .5 * np.sin(T * (y + .1)))) + np.sin(T * (x - 1.4 * y)) + np.sin(T * (3 * y + .3 * np.sin(T * x)))
        im = _hsv((.50 + .16 * np.sin(f)) % 1, .85 * o, .35 + .55 * (np.sin(2.2 * f) * .5 + .5) ** 1.6)
    elif kind == "city":
        im = ramp((.05, .20, .45), (.10, .22, .58), (.03, .06, .25)); im = lay(im, edge(np.hypot((x - .3) * w / h, y - .74) - .13), (.95, .94, .86))
        g = np.random.default_rng(3)
        for lev, col in ((.52, (.05, .10, .30)), (.36, (.01, .02, .09))):
            hh = np.repeat(g.uniform(.25, 1., 24) * lev, int(np.ceil(w / 24)))[:w]; m = (y < hh[None]).astype(float); im = lay(im, m, col)
            win = m * ((x * w) % 9 > 5) * ((y * h) % 12 > 7) * (g.random((h // 12 + 1, w // 9 + 1))[(y * h // 12).astype(int), (x * w // 9).astype(int)] > .55); im = lay(im, win, (1., .78, .35))
    elif kind == "rings":
        d = np.hypot((x - .5) * w / h, y - .5); q = np.floor(d * 11); im = np.where((q % 2 > 0)[..., None], [.98, .28, .22], [.03, .62, .66]) * (1 - .25 * (d * 11 % 1))[..., None]; im = lay(im, edge(d - .12), (1., .93, .80))
    elif kind == "petals":
        im = ramp((.35, .02, .20), (.75, .06, .32), (.95, .30, .40))
        for i, (a, b, s) in enumerate(((.2, .35, .30), (.72, .62, .36), (.45, .85, .22), (.92, .2, .22))):
            u, v = ((x - a + .5) % 1 - .5) * w / h, y - b; t = np.arctan2(v, u) + i; rr = np.hypot(u, v); im = lay(im, edge(rr - s * (.55 + .45 * np.abs(np.cos(2.5 * t)))) * .92, ((1., .80, .74), (1., .92, .55), (.98, .56, .62), (1., .7, .3))[i]); im = lay(im, edge(rr - .05), (.98, .72, .10))
    elif kind == "bands":
        q = (x * 6 + y * 2.2) % 1; k = ((x * 6 + y * 2.2) // 1) % 3; im = np.select([(k == 0)[..., None], (k == 1)[..., None]], [np.array([.98, .74, .08]), np.array([.05, .16, .75])], np.array([.93, .10, .16])) * (.75 + .25 * q)[..., None]
    elif kind == "deep":
        im = ramp((.0, .03, .16), (.0, .18, .42), (.05, .52, .72))
        for i in range(9):
            a = i * 2.4; u, v = ((x - (.11 * i + .05) + .5) % 1 - .5) * w / h, y - (.5 + .33 * np.sin(a)); s = .05 + .04 * ((i * 7) % 4) / 3; rr = np.hypot(u, v); im = lay(im, edge(np.abs(rr - s) - .006), (.75, .96, 1.)); im = lay(im, edge(rr - s) * .22, (.6, .9, 1.))
    else:                                                # "pulse": equaliser columns
        q = np.floor(x * 32); lev = .25 + .6 * np.abs(np.sin(q * 1.31) * np.cos(q * .47 + 1)); m = (y < lev) * ((x * 32) % 1 < .78) * ((y * 24) % 1 < .8); im = np.stack([.05 * o, .02 * o, .09 * o], -1); im = lay(im, m.astype(float), (0, 0, 0)) + (m[..., None] * _hsv((.92 - .38 * y) % 1, .85 * o, .98 * o))
    return np.clip(im, 0, 1)


def art(kind):
    n = "NY_Art_" + kind; im = bpy.data.images.get(n)
    if im is None:
        a = picture(kind); im = bpy.data.images.new(n, a.shape[1], a.shape[0]); im.colorspace_settings.name = "sRGB"
        im.pixels.foreach_set(np.dstack([a, np.ones(a.shape[:2])]).astype("f").ravel()); im.update(); im.pack()
        im["mean"] = [float(v) for v in (a ** 2.2).mean((0, 1))]
    return im


BOARDS = {}                                              # material name -> whole turns per 60 s


def board(col, name, at, w, h, yaw, kind, lines=(), gain=5., turns=0, fit=1.):
    """LED or lit billboard. at = centre of the face; lines = (text, font, height fraction, centre z fraction, material)."""
    im = art(kind); mat = "NY_Led_" + name
    if mat not in bpy.data.materials:
        nk.led(mat, im, gain=gain, scroll=bool(turns)); BOARDS[mat] = turns
    b = B(); asp = min(1., w / h / 1.333)
    b.quad((-w / 2, 0, -h / 2), (w / 2, 0, -h / 2), (w / 2, 0, h / 2), (-w / 2, 0, h / 2), mat, (0., 0., asp * fit, min(1., h / w * 1.333 * fit) if w / h > 1.333 else 1.))
    b.box((-w / 2 - .12, .01, -h / 2 - .12), (w / 2 + .12, .55, h / 2 + .12), "NY_BoardBack", .02)
    for x0, x1, z0, z1 in ((-w / 2 - .12, w / 2 + .12, -h / 2 - .12, -h / 2), (-w / 2 - .12, w / 2 + .12, h / 2, h / 2 + .12), (-w / 2 - .12, -w / 2, -h / 2, h / 2), (w / 2, w / 2 + .12, -h / 2, h / 2)):
        b.box((x0, -.06, z0), (x1, .05, z1), "NY_BoardBack", .01)
    for x in np.arange(-w / 2 + .6, w / 2, 1.8):       # service walkway brackets
        b.box((x - .03, -.75, -h / 2 - .28), (x + .03, .1, -h / 2 - .2), "TK_Galv", 0)
    b.box((-w / 2, -.78, -h / 2 - .2), (w / 2, -.2, -h / 2 - .17), "TK_Galv", 0)
    for s, font, hf, zf, m in lines:
        at_ = (zf - .5) * h - hf * h / 2; text(b, s, font, (hf * h * .035, -.022, at_ - hf * h * .04), hf * h, "NY_LetterDark", 0., w * .86, bold=.022); text(b, s, font, (0, -.035, at_), hf * h, m, 0., w * .86)
    b.obj("NY_Board_" + name, col, at, yaw)
    n = Vector((math.sin(yaw), -math.cos(yaw), 0)); c = np.array(im["mean"]); c = c / c.max()
    light("board", Vector(at) + n * .25, Vector(at) + n * 6 + Vector((0, 0, -3.5)), tuple(float(v) for v in c), 15. * (w * h) ** .85 * gain / 5., (w * .8, h * .8), 170, False, 130.)


BULB = [(1, 0, 0), (0, 1, 0), (-1, 0, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)], [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4), (1, 0, 5), (2, 1, 5), (3, 2, 5), (0, 3, 5)]


def bulbs(b, pts, r=.028, mat="NY_Bulb"):
    for p in pts:
        b.add([(p[0] + r * v[0], p[1] + r * v[1], p[2] + r * v[2]) for v in BULB[0]], BULB[1], mat, smooth=True)


def marquee(col, name, side, y, title, lines, blade, tone="NY_LetterRed", L=9.):
    """Theatre canopy over the pavement with changeable-letter panels, chasing-lamp borders and a vertical blade sign."""
    b = B(); s = 1 if side == "R" else -1; f = FR if side == "R" else FL; D = 3.3; z0, z1 = 4.05, 5.45
    x0, x1 = sorted((f, f - s * D)); xo = f - s * D
    b.box((x0, y - L / 2, z0), (x1, y + L / 2, z1), "NY_BoardBack", .04)
    for zz in (z0 - .02, z1):
        b.box((x0 - (.08 if s > 0 else 0), y - L / 2 - .08, zz - .06), (x1 + (.08 if s < 0 else 0), y + L / 2 + .08, zz + .10), "NY_Gold", .03)
    b.quad((x0 + .15, y - L / 2 + .15, z0 - .085), (x0 + .15, y + L / 2 - .15, z0 - .085), (x1 - .15, y + L / 2 - .15, z0 - .085), (x1 - .15, y - L / 2 + .15, z0 - .085), "NY_Soffit")
    bulbs(b, [(x, q, z0 - .12) for x in np.arange(x0 + .3, x1, .45) for q in np.arange(y - L / 2 + .3, y + L / 2, .45)], .035)
    faces = [(xo - s * .02, y, -s * math.pi / 2, L)] + [((x0 + x1) / 2, y + e * (L / 2 + .02), 0. if e < 0 else math.pi, D) for e in (-1, 1)]
    for x, yy, yaw, w in faces:
        T = Matrix.Translation((x, yy, 0)) @ Matrix.Rotation(yaw, 4, "Z"); q = B(); w2 = w / 2 - .22
        q.box((-w2, -.03, z0 + .2), (w2, .0, z1 - .18), "NY_Panel", .004)
        text(q, title, "Oswald", (0, -.045, z1 - .62), .36, "NY_LetterDark", 0., w2 * 1.8)
        for i, l in enumerate(lines[:2]):
            text(q, l, "Oswald", (0, -.045, z1 - .92 - .27 * i), .19, "NY_LetterDark", 0., w2 * 1.8)
        bulbs(q, [(p, -.05, zz) for zz in (z0 + .1, z1 - .08) for p in np.arange(-w / 2 + .08, w / 2, .16)])
        b.merge(q, T)
    ch = len(blade); hh = ch * .98 + .9; zb = z1 + .7; xb = f - s * 1.35
    b.box((xb - .72, y - .16, zb), (xb + .72, y + .16, zb + hh), "NY_BoardBack", .05)
    b.box((xb - .80, y - .19, zb + hh), (xb + .80, y + .19, zb + hh + .16), "NY_Gold", .03)
    for e in (-1, 1):
        for i, c in enumerate(blade):
            if c != " ":
                text(b, c, "Limelight", (xb, y + e * .18, zb + hh - .55 - .98 * i - .62), .74, tone, 0. if e < 0 else math.pi, .95)
        bulbs(b, [(xb + q, y + e * .18, z) for q in (-.62, .62) for z in np.arange(zb + .1, zb + hh, .2)] + [(xb + q, y + e * .18, z) for q in np.arange(-.5, .6, .2) for z in (zb + .1, zb + hh - .1)])
    for z in (zb + .8, zb + hh - .8):
        b.box((min(xb, f), y - .04, z - .04), (max(xb, f), y + .04, z + .04), "TK_Galv", 0)
    b.obj("NY_Marquee_" + name, col)
    light("marquee", ((x0 + x1) / 2, y, z0 - .15), ((x0 + x1) / 2, y, 0), (1., .70, .40), 210., (D * .8, L * .8), 170, False, 110.)
    light("blade", (xb, y - .4, zb + hh / 2), (xb - s * 2, y - 8, 0), (1., .30, .16) if "Red" in tone else (.35, .5, 1.) if "Blue" in tone else (1., .5, .3), 34., (1., hh * .8), 170, False, 90.)


def theatre(col):
    A, Rr, Bl, Pk, W_ = "NY_LetterAmber", "NY_LetterRed", "NY_LetterBlue", "NY_LetterPink", "NY_Letter"
    q = math.pi / 2; t = .42                             # boards are turned towards the traffic that reads them
    marquee(col, "moon", "R", 399., "MOONLIT PIER", ("A NEW MUSICAL COMEDY", "TONIGHT AT EIGHT"), "HALVORNE", Rr)
    marquee(col, "lantern", "R", 447., "THE LANTERN THIEF", ("LAST SIX WEEKS", "BOX OFFICE OPEN"), "PALADOUR", A)
    marquee(col, "paper", "L", 421., "PAPER BALLROOM", ("A PLAY IN TWO ACTS",), "GRANDEUR", Bl)
    marquee(col, "north", "L", 487., "NORTH OF MIDNIGHT", ("SONGS AND DANCES", "LIMITED RUN"), "ODALINE", Pk)
    marquee(col, "comet", "R", 541., "COMET SEASON", ("OPENING NIGHT",), "MIRANDEL", Rr)
    marquee(col, "ferry", "L", 570., "THE LAST FERRY", ("HELD OVER",), "ALDWYNE", A)
    for n, side, y, z, w, h, kind, turns, lines in (
            ("a", "R", 387., 13.5, 9., 12., "dunes", 0, (("SOFT HORIZONS", "Pacifico", .10, .86, W_), ("THE DESERT ALBUM", "Oswald", .05, .10, W_))),
            ("b", "L", 392., 15., 13., 9., "waves", 2, (("QUILLANE", "Bungee", .26, .52, W_),)),
            ("c", "R", 421., 17., 10., 14., "city", 0, (("NIGHT", "Limelight", .12, .92, A), ("EDITION", "Limelight", .10, .80, A))),
            ("d", "L", 440., 20., 12., 16., "petals", 0, (("WINTER ROSES", "Limelight", .13, .50, "NY_LetterDark"), ("THE FLOWER MARKET, OPEN ALL NIGHT", "Oswald", .06, .40, "NY_LetterDark"))),
            ("e", "R", 465., 13., 11., 8., "bands", -3, (("OPEN LATE", "Bungee", .24, .56, W_),)),
            ("f", "L", 462., 11.5, 9., 6.5, "pulse", 4, (("LIVE JAZZ", "Monoton", .24, .82, W_),)),
            ("g", "R", 486., 21., 9., 18., "deep", 0, (("UNDER", "Bungee", .07, .90, W_), ("OCEAN HALL", "Oswald", .06, .16, W_))),
            ("h", "R", 528., 15., 9., 11., "rings", 0, (("SECOND BOW", "Bungee", .13, .52, W_),)),
            ("i", "L", 532., 17., 12., 13., "dunes", 1, (("FARTHER WEST", "Limelight", .16, .80, W_),)),
            ("j", "R", 566., 18., 9., 14., "waves", -2, (("BRIGHTER", "Pacifico", .11, .72, W_), ("EVENINGS", "Pacifico", .11, .56, W_))),
            ("k", "L", 594., 15., 12., 10., "city", 0, (("STAY UP", "Bungee", .17, .88, A),)),
            ("l", "R", 596., 13.5, 8., 9., "petals", 0, (("SUPPER CLUB", "Limelight", .10, .52, W_),))):
        s = 1 if side == "R" else -1; f = FR if side == "R" else FL
        yaw = -s * (q - t); half = w / 2
        board(col, n, (f - s * (half * math.sin(t) + .75), y, z), w, h, yaw, kind, lines, turns=turns)
    hotel(col, "L", 383.5, "HOTEL ALDERMAN"); hotel(col, "R", 285., "THE WINFIELD"); hotel(col, "L", 296., "CARLOW HOUSE")
    b = B()                                              # smaller neon on both walls
    for s_, font, side, y, z, hh, m in (("COCKTAILS", "Pacifico", "R", 377.8, 6.4, .85, Pk), ("HOTEL", "Bungee", "L", 380., 8., .8, Rr), ("24 HOURS", "Monoton", "L", 477., 6.4, .7, Bl), ("DANCING", "Monoton", "R", 455., 6.5, .8, A), ("SOUVENIRS", "Bungee", "R", 531., 5.2, .55, Bl), ("DINER", "Bungee", "L", 520., 6.2, .9, Rr), ("RECORDS", "Pacifico", "L", 548., 6.4, .8, W_)):
        s = 1 if side == "R" else -1; f = FR if side == "R" else FL; x = f - s * 1.15
        for e in (-1, 1):
            text(b, s_, font, (x, y + e * .1, z), hh * .55, m, 0. if e < 0 else math.pi, 1.7)
        b.box((x - .98, y - .08, z - .2), (x + .98, y + .08, z + hh * .55 + .2), "NY_BoardBack", .03); b.box((min(x, f), y - .03, z + .1), (max(x, f), y + .03, z + .16), "TK_Galv", 0)
        text(b, s_, font, (f - s * .35, y + 3.6, z), hh, m, -s * q, 5.2, depth=.03)
    b.obj("NY_Neon", col)


def hotel(col, side, y, name, L=3.2):
    """Cloth entrance awning to the kerb on brass posts, with a lit underside, lettered valance, lanterns and planters."""
    b = B(); s = 1 if side == "R" else -1; f = FR if side == "R" else FL; D = 4.3; n = 14; xo = f - s * D
    P = [(L / 2 * math.cos(a), 2.75 + .62 * math.sin(a)) for a in np.linspace(math.pi, 0, n + 1)]
    for p, q in zip(P, P[1:]):
        V = [(f, y + p[0], p[1]), (xo, y + p[0], p[1]), (xo, y + q[0], q[1]), (f, y + q[0], q[1])]; b.add(V, [(0, 1, 2, 3)], "NY_Awning", smooth=True)
    b.add([(xo, y + p[0], p[1]) for p in P], [tuple(range(n + 1))], "NY_Awning")
    for e in (-1, 1):
        b.quad((f, y + e * L / 2, 2.75), (xo, y + e * L / 2, 2.75), (xo, y + e * L / 2, 2.42), (f, y + e * L / 2, 2.42), "NY_Awning")
        text(b, name, "Limelight", (f - s * D / 2, y + e * (L / 2 + .012), 2.49), .2, "NY_Gold", 0. if e < 0 else math.pi, D * .9)
        b.lathe([(.05, .15), (.05, .2), (.028, .24), (.028, 2.75)], "NY_Gold", (xo + s * .12, y + e * (L / 2 - .08), 0), 14)
        x = f - s * .55; b.box((x - .32, y + e * (L / 2 + .75) - .32, .15), (x + .32, y + e * (L / 2 + .75) + .32, .75), "TK_Black", .03)
        b.lathe([(.05, .75), (.34, .95), (.36, 1.3), (.2, 1.62), (0, 1.75)], "TK_Leaf", (x, y + e * (L / 2 + .75), 0), 14)
        b.lathe([(0, 2.5), (.09, 2.55), (.11, 2.85), (0, 3.)], "NY_Panel", (f - s * .2, y + e * (L / 2 + .35), 0), 10)
    text(b, name, "Limelight", (xo - s * .015, y, 2.52), .26, "NY_Gold", -s * math.pi / 2, L * .92); b.box((min(xo, xo - s * .01), y - L / 2, 2.42), (max(xo, xo - s * .01), y + L / 2, 2.8), "NY_Awning", 0)
    bulbs(b, [(xx, y, 3.2) for xx in np.arange(min(f, xo) + .4, max(f, xo), .6)], .05); b.box((min(f, xo), y - 1., .15), (max(f, xo), y + 1., .162), "NY_Awning", 0)
    b.obj("NY_Hotel_" + name.split()[-1], col)
    light("awning", (f - s * D / 2, y, 3.1), (f - s * D / 2, y, 0), (1., .72, .42), 95., (D * .7, 1.2), 170, False, 95.)


# ------------------------------------------------------------------------------------------------ bridge
def anchorage(col):
    """Granite cable anchorage across the avenue; the tunnel runs through it. Original ornament."""
    import ny_street as st
    b = B(); y, z0, top = PORTAL, nk.FLAT(PORTAL), 17.5; lo, hi = -36., 26.
    import ny_tunnel as tun
    zt = 4.6; OA = [(p[0], max(p[1], z0)) for p in tun.outline()]; OB = [(p[0], z0 + p[1]) for p in tun.SECL]; S = [OB[0], OA[-1]]
    for a, c in ((lo, OB[0][0]), (OB[-1][0], OA[0][0]), (OA[-1][0], hi)):
        b.quad((a, y, z0 - .5), (c, y, z0 - .5), (c, y, zt), (a, y, zt), "NY_Stone")
    for O in (OA, OB):                                   # wall above each arch
        for p, q in zip(O, O[1:]):
            if q[0] - p[0] > 1e-4:
                b.quad((p[0], y, p[1]), (q[0], y, q[1]), (q[0], y, zt), (p[0], y, zt), "NY_Stone")
    b.quad((lo, y, zt), (hi, y, zt), (hi, y, top), (lo, y, top), "NY_Stone")
    for x0, x1, x in ((lo, hi, 0),):
        b.box((lo, y + .02, zt), (hi, y + 30., top - .1), "NY_Stone", 0)
    for O, dp in ((OA, .24), (OB, .22)):                 # dressed voussoirs round each mouth, one stone after the other along the arch
        A = np.array(O); ln = np.r_[0., np.cumsum(np.hypot(*np.diff(A, axis=0).T))]; at = lambda t: np.array([np.interp(t, ln, A[:, i]) for i in range(2)])
        c0 = np.array([(A[0, 0] + A[-1, 0]) / 2, z0 + 2.2]); m = 2 * round(ln[-1] / 1.5) + 1
        for i in range(m):
            a, e = ln[-1] * i / m + .012, ln[-1] * (i + 1) / m - .012; t = np.linspace(a, e, 4); I = [at(v) for v in t]
            def out_(p, r):
                d = p - c0; d[1] = max(d[1], 0.) if p[1] < z0 + 2.2 else d[1]; return p + d / np.linalg.norm(d) * r
            R_ = .27 if O is OA else .30                 # the pier between the tubes is .6 m wide
            r = .62 if abs(i - m // 2) < .5 else .5; E = [out_(p, r if p[1] > z0 + 3.6 else R_) for p in I]; d_ = dp + (.08 if i == m // 2 else 0.)
            for j in range(3):
                V = [(v[0], yy, v[1]) for yy in (y - d_, y + .3) for v in (I[j], I[j + 1], E[j + 1], E[j])]
                b.add(V, [(0, 1, 2, 3), (4, 5, 1, 0), (3, 2, 6, 7)] + ([(4, 0, 3, 7)] if j == 0 else []) + ([(1, 5, 6, 2)] if j == 2 else []), "NY_StoneTrim")
    for z, d, h in ((3.6, .16, .35), (8.4, .3, .28), (8.68, .42, .16), (14.6, .35, .3), (14.9, .6, .25), (15.15, .8, .2), (17.3, .3, .35)):
        for a, c in ((lo, S[0][0] - 1.1), (S[-1][0] + 1.1, hi)) if z < 5 else ((lo, hi),):
            b.box((a, y - d, z), (c, y + .1, z + h), "NY_StoneTrim", .03)
    for x in np.arange(lo + 1., hi, 1.05):              # brackets under the cornice
        b.box((x - .16, y - .55, 14.1), (x + .16, y, 14.62), "NY_StoneTrim", .03)
    for x in (-34.5, -27.4, -20.2, 4.4, 10.6, 17.8, 24.8):
        b.box((x - .9, y - .28, .1), (x + .9, y + .1, 14.1), "NY_Stone", .06); b.box((x - 1.05, y - .42, .1), (x + 1.05, y, 1.5), "NY_StoneTrim", .06)
    for x in np.arange(-11.2, 2., 3.2):                 # blind pointed arcade above the mouth
        P = arch(x, 1.05, 9.3, 11.9, 12); b.add([(p[0], y - .02, p[1]) for p in P] + [(P[-1][0], y - .02, 9.3), (P[0][0], y - .02, 9.3)], [tuple(range(len(P) + 2))[::-1]], "TK_Black")
        for p, q in zip(P, P[1:]):
            k = lambda v: (x + (v[0] - x) * 1.2, 11.9 + (v[1] - 11.9) * 1.2 if v[1] > 11.9 else v[1])
            b.add([(v[0], yy, v[1]) for yy in (y - .16, y) for v in (p, q, k(q), k(p))], [(0, 1, 2, 3), (4, 5, 1, 0), (3, 2, 6, 7), (3, 2, 1, 0)], "NY_StoneTrim")
    b.box((CX - 4.6, y - .5, 6.05), (CX + 4.6, y - .3, 7.75), "NY_Green", .05)    # overhead direction sign
    b.box((CX - 4.5, y - .515, 6.15), (CX + 4.5, y - .505, 7.65), "NY_SignGreen", .0)
    text(b, "River Tunnel", "Oswald", (CX, y - .53, 6.96), .66, "NY_SignText", 0., 7.6, spacing=1.08); text(b, "Eastbound   Keep Right", "Oswald", (CX, y - .53, 6.28), .46, "NY_SignText", 0., 7.6, spacing=1.08)
    b.obj("NY_Anchorage", col)
    for x in (-12.6, 3.):                               # flat wash over the wall beside the sign
        light("flood", (x, y - 3., 5.4), (x, y, 7.6), (1., .76, .50), 130., (.6, .3), 95, False, 420.)
    for x, w in ((-30.9, 60.), (-17., 90.), (-9.4, 60.), (-.2, 60.), (7.4, 90.), (21.3, 60.)):   # grazing floodlights
        light("flood", (x, y - 1.6, 8.9 if -13 < x < 3 else 2.), (x, y + .5, 14.5), (1., .74, .46), w * 6., (1.2, .3), 130, False, 420.)


    for x in (-10.7, -1.6):                             # portal lamps on brackets above the lanes
        light("flood", (x, y - 2.6, 5.7), (x, y + .6, 3.4), (1., .80, .55), 60., (1., .3), 110, False, 420.)


def arch(cx, hw, z0, spring, n=14):
    """Pointed two-centred opening: outline from the left foot over the apex to the right foot."""
    R = 2 * hw * .92; P = [(cx - hw, z0), (cx - hw, spring)]
    top = math.acos((R - hw) / R)
    P += [(cx - hw + R - R * math.cos(a), spring + R * math.sin(a)) for a in np.linspace(0, top, n)[1:]]
    return P + [(2 * cx - p[0], p[1]) for p in P[::-1][1:]]


def bridge(col):
    """Twin-arched granite tower with parabolic main cables, crossing stays and lamp necklace, 140 m behind the portal."""
    Y, D, HW, T = PORTAL + 140., 6.5, 13.6, 82.
    b = B(); ax = (CX - 6.3, CX + 6.3); hw, z0, sp = 4.1, 23., 48.
    for f, y in ((-1, Y - D), (1, Y + D)):
        for a in ax:
            P = arch(a, hw, z0, sp)
            up = P[1:-1]
            for p, q in zip(up, up[1:]):
                b.quad((p[0], y, p[1]), (q[0], y, q[1]), (q[0], y, 64.), (p[0], y, 64.), "NY_Stone") if f < 0 else b.quad((q[0], y, q[1]), (p[0], y, p[1]), (p[0], y, 64.), (q[0], y, 64.), "NY_Stone")
            for p, q in zip(P, P[1:]) if f < 0 else ():  # reveals
                b.quad((p[0], Y + D, p[1]), (q[0], Y + D, q[1]), (q[0], Y - D, q[1]), (p[0], Y - D, p[1]), "NY_Stone")
                o = lambda v: (a + (v[0] - a) * 1.14, sp + (v[1] - sp) * 1.14 if v[1] > sp else v[1]); u, w = o(p), o(q)
                b.add([(v[0], yy, v[1]) for yy in (Y - D - .45, Y - D) for v in (p, q, w, u)], [(3, 2, 1, 0), (0, 1, 2, 3), (4, 5, 1, 0), (3, 2, 6, 7)], "NY_StoneTrim")
        for x0, x1 in ((CX - HW, ax[0] - hw), (ax[0] + hw, ax[1] - hw), (ax[1] + hw, CX + HW)):
            V = [(x0, y, 0), (x1, y, 0), (x1, y, 64.), (x0, y, 64.)]; b.quad(*(V if f < 0 else V[::-1]), "NY_Stone")
        for a in ax:
            V = [(a - hw, y, 0), (a + hw, y, 0), (a + hw, y, z0), (a - hw, y, z0)]; b.quad(*(V if f < 0 else V[::-1]), "NY_Stone")
    for x in (CX - HW, CX + HW):
        b.box((x - .02, Y - D, 0), (x + .02, Y + D, 64.), "NY_Stone", 0)
    for z, h, g in ((63.8, 1., .8), (64.8, .9, 1.5), (65.7, .7, 2.1), (66.4, 11., .5), (77.4, .9, 1.2), (78.3, 1.1, 2.), (79.4, 2.6, .9)):   # stepped cap
        b.box((CX - HW - g, Y - D - g, z), (CX + HW + g, Y + D + g, z + h), "NY_StoneTrim" if h < 2 else "NY_Stone", .12)
    for x in (CX - HW + .9, CX, CX + HW - .9):          # buttress strips
        b.box((x - 1.5, Y - D - 1.1, 0), (x + 1.5, Y - D + .1, 58.), "NY_Stone", .15); b.box((x - 1.8, Y - D - 1.5, 30.), (x + 1.8, Y - D + .1, 31.2), "NY_StoneTrim", .12)
    b.obj("NY_BridgeTower", col)
    c = B(); lamps = []
    sag_ = lambda t: 20. + 57.5 * t ** 1.9                  # t = 0 at the anchorage, 1 on the saddle
    for x in (-17.2, -8.4, -1.2, 7.6):
        P = [(x, PORTAL + 12. + 128. * t, sag_(t)) for t in np.linspace(0, 1, 40)]; Q = [(x, Y + 330. * t, 77.5 - 60. * t + 26. * t * t) for t in np.linspace(0, 1, 30)]
        c.tube(P + Q[1:], .26, "NY_Cable", 8, False)
        for t in np.linspace(.04, .99, 26):
            lamps.append((x, PORTAL + 12. + 128. * t, sag_(t) + .55))
        for t in np.linspace(.12, .97, 27):             # suspenders
            c.tube([(x, PORTAL + 12. + 128. * t, sag_(t)), (x, PORTAL + 12. + 128. * t, 19.5)], .045, "NY_Cable", 4, False)
        for t in np.linspace(.08, .9, 18):              # fan of stays from the saddle
            c.tube([(x, Y - 6., 77.), (x, PORTAL + 12. + 128. * t, 20.)], .04, "NY_Cable", 4, False)
    c.box((CX - 14.5, PORTAL + 6., 17.6), (CX + 14.5, Y + 330., 19.4), "TK_Girder", 0)
    c.obj("NY_BridgeCables", col)
    d = B(); bulbs(d, lamps, .20, "NY_BulbCool"); bulbs(d, [(CX - 9, Y, 83.), (CX + 9, Y, 83.)], .4, "NY_Beacon"); d.obj("NY_BridgeLamps", col)
    for x in (CX - HW - .5, CX, CX + HW + .5):          # uplighting from ledges near the deck
        light("tower", (x, Y - D - 9., 21.), (x, Y - D, 56.), (1., .72, .42), 5200., (3., 1.), 100, False, 900.)
    light("tower", (CX, Y - D - 16., 60.), (CX, Y, 72.), (1., .74, .46), 2600., (12., 1.), 120, False, 900.)


# ------------------------------------------------------------------------------------------------ what never gets nearer
def far(col):
    """Skyline that keeps its distance; coordinates relative to the camera, y ahead."""
    r = random.Random(5); k = W.Kit("nyFar", seed=60)
    spec = [(-520, 900, 210, "deco_tower"), (-350, 1050, 290, "glass_tower"), (-235, 760, 150, "deco_tower"), (-160, 1150, 330, "deco_tower"), (-118, 850, 165, "glass_tower"), (95, 900, 190, "glass_tower"), (170, 1120, 300, "glass_tower"), (228, 800, 160, "deco_tower"), (330, 1000, 255, "glass_tower"), (470, 880, 200, "deco_tower"), (600, 1100, 280, "glass_tower")]
    spec += [(r.uniform(-760, 760), r.uniform(640, 1250), r.uniform(50, 125), r.choice(("glass_tower", "deco_tower"))) for _ in range(26)]
    for x, y, h, s in spec:
        if abs(x + 10) < 48:                             # the sky round the bridge tower stays open
            continue
        k.add(s, (x, y, -4.), W.face(x, y, 0, 0) + r.uniform(-.5, .5), height=h, width=r.uniform(26, 46), depth=r.uniform(26, 44), lod=3, lit=.8)
    import landmarks; landmarks.prepare(); k.add("stepped_tower", (-88., 1230., -4.), W.face(-88., 1230., 0., 0.) + .12, lod=2, lit=1.1)
    k.build(col)
    b = B(); bulbs(b, [(x, y - 1, h + 2.) for x, y, h, _ in spec if h > 180 and abs(x + 10) >= 48], .9, "NY_Beacon"); b.obj("NY_FarBeacons", col)


def build(col):
    global HERO
    k = streets(col); HERO = hero_stores(col); trees(col)
    for i, q in enumerate(PLAIN):
        dress(col, i, *q)
    theatre(col); anchorage(col); bridge(col)
    return k


HERO = None                                              # (streets of stores.py, kit above them) of the last build
nk.kit.LIB.update({"NY_TileDark": lambda n: nk._T(n, "long_white_tiles", 1.1, tint=(.055, .075, .07), sat=.5, gain=.9, rough=(-.10, .75), grime=1.1, streak=.9, coat=.35),
                   "NY_Fairy": lambda n: nk._G(n, (1., .66, .30), 38., False)})
nk.kit.LIB.update({"NY_SignGreen": lambda n: nk._G(n, (.004, .13, .055), .55, False), "NY_SignText": lambda n: nk._G(n, (.95, 1., .97), 1.8, False)})
