"""Rail viaduct, riveted girder bridge, commuter train, tunnel approach and skyline."""
import math, random
import bpy
import numpy as np
from kit import B, M, inst, lamp, place, rects, sag, Vector
from street import FL, FR, XL, XR, edges, road_z
import buildings as bl
import street

BY0, BY1, SOF, RT = 36., 45., 4.2, 5.3
TRACKS = (38.3, 42.6)
TUN = (60., 84., 140., 215.)
OPEN = False   # True: another tunnel goes on behind TUN[3] (links.py)
LAMPS = None  # lamp stations; loop.py lights the short tunnel of the lap to its end


def rivets(b, pts, axis, mat="TK_Girder", r=.018):
    """Domed rivet heads; axis = outward normal sign along Y."""
    for x, y, z in pts:
        V = [(x + r * math.cos(a), y, z + r * math.sin(a)) for a in np.linspace(0, 6.283, 7)[:-1]] + [(x, y + axis * r * .6, z)]
        b.add(V, [(i, (i + 1) % 6, 6) if axis > 0 else ((i + 1) % 6, i, 6) for i in range(6)], mat, smooth=True)


def bridge(coll):
    b = B()
    x0, x1 = FL - 1.2, FR + 1.2
    for y, s in ((BY0, -1), (40.45, 1), (BY1, 1)):  # through plate girders
        zt = 6.15
        b.box((x0, y - .012, SOF), (x1, y + .012, zt), "TK_Girder", 0)
        for z in (SOF, zt):
            b.box((x0, y - .2, z - .022), (x1, y + .2, z + .022), "TK_Girder", .004)
        for dz in (.03, -.03):
            z = SOF + .1 if dz > 0 else zt - .1
            b.box((x0, y - .035, z - .07), (x1, y + .035, z + .07), "TK_Girder", .003)
        n = int((x1 - x0) / 1.35)
        for i in range(n + 1):
            x = x0 + (x1 - x0) * i / n
            for t in (-1, 1):
                b.box((x - .055, y, SOF + .02), (x + .055, y + t * .03, zt - .02), "TK_Girder", .003)
                b.box((x - .008, y, SOF + .02), (x + .008, y + t * .15, zt - .02), "TK_Girder", .003)
        face = y + s * .036
        rivets(b, [(x0 + .06 + i * .11, face, z) for i in range(int((x1 - x0) / .11)) for z in (SOF + .1, zt - .1)], s)
        rivets(b, [(x0 + (x1 - x0) * i / n + q, y + s * .031, SOF + .3 + k * .15) for i in range(n + 1) for q in (-.035, .035) for k in range(11)], s)
    for i in range(int((x1 - x0) / .7)):  # cross girders and stringers
        x = x0 + .35 + i * .7
        b.box((x - .09, BY0, SOF + .06), (x + .09, BY1, SOF + .09), "TK_Girder", .003)
        b.box((x - .009, BY0, SOF + .06), (x + .009, BY1, SOF + .5), "TK_Girder", 0)
    b.box((x0, BY0, SOF + .5), (x1, BY1, SOF + .62), "TK_ConcreteDark", .01)
    for x in (XL - .42, XR + .42):  # steel bents at the kerb line
        for y in (BY0 + .3, 40.45, BY1 - .3):
            z = -.1
            b.box((x - .012, y - .16, z), (x + .012, y + .16, SOF - .25), "TK_Girder", .002)
            for q in (-.16, .16):
                b.box((x - .15, y + q - .012, z), (x + .15, y + q + .012, SOF - .25), "TK_Girder", .003)
                rivets(b, [(x + e, y + q + math.copysign(.013, q), z + .4 + k * .16) for e in (-.09, .09) for k in range(22)], math.copysign(1, q))
            b.box((x - .3, y - .3, z), (x + .3, y + .3, z + .2), "TK_ConcreteDark", .02)
            b.box((x - .22, y - .24, SOF - .25), (x + .22, y + .24, SOF - .022), "TK_Girder", .01)
        b.box((x - .16, BY0 - .05, SOF - .5), (x + .16, BY1 + .05, SOF - .27), "TK_Girder", .006)
        for k in range(7):  # impact stripes
            b.box((x - .155, BY0 + .125, .5 + k * .2), (x + .155, BY0 + .127, .6 + k * .2), "TK_Tactile", 0)
    # clearance plate and height bar on the near girder
    R = rects()["clear"]
    b.quad((-1.4, BY0 - .24, 4.62), (.5, BY0 - .24, 4.62), (.5, BY0 - .24, 5.27), (-1.4, BY0 - .24, 5.27), "TK_Print", R)
    b.box((-1.42, BY0 - .236, 4.6), (.52, BY0 - .2, 5.29), "TK_Alu", .004)
    for i in range(int((XR - XL) / .4)):  # hazard band
        x = XL + i * .4
        b.box((x, BY0 - .205, SOF - .02), (x + .4, BY0 - .2, SOF + .03), "TK_Tactile" if i % 2 else "TK_Black", 0)
    for x in (-.2, 4.2):  # underdeck luminaires
        for y in (38.4, 42.6):
            b.box((x - .6, y - .07, SOF - .02), (x + .6, y + .07, SOF + .05), "TK_Galv", .01)
            b.box((x - .55, y - .05, SOF - .025), (x + .55, y + .05, SOF - .019), "TK_LampCool", 0)
            lamp(coll, f"under_{x}_{y}", "tunnel", (x, y, SOF - .06), (1.1, .1))
    b.obj("TK_RailBridge", coll)


def arch_bay(w=6., h=5.9, d=9.):
    """Brick viaduct bay with segmental arch and real vault. Front face y=0, bay along X, depth +Y."""
    b = B()
    r, sp, n = w / 2 - .55, 2.0, 20
    A = [(w / 2 - r * math.cos(math.pi * i / n), sp + (r * .82) * math.sin(math.pi * i / n)) for i in range(n + 1)]
    for y, s in ((0, 1), (d, -1)):
        V = [(0, y, 0), (A[0][0], y, 0), (A[0][0], y, sp), (0, y, sp)]
        b.add(V, [(0, 1, 2, 3) if s > 0 else (3, 2, 1, 0)], "TK_Brick")
        V = [(A[-1][0], y, 0), (w, y, 0), (w, y, sp), (A[-1][0], y, sp)]
        b.add(V, [(0, 1, 2, 3) if s > 0 else (3, 2, 1, 0)], "TK_Brick")
        top = [(w * i / n, y, h) for i in range(n + 1)]
        arc = [(a, y, c) for a, c in A]
        arc[0] = (A[0][0], y, sp)
        F = [(i, i + 1, i + n + 2, i + n + 1) for i in range(n)]
        b.add(arc + top, [f if s > 0 else f[::-1] for f in F], "TK_Brick")
        b.add([(0, y, sp), (A[0][0], y, sp), (0, y, h)], [(0, 1, 2) if s > 0 else (2, 1, 0)], "TK_Brick")
        b.add([(w, y, sp), (w, y, h), (A[-1][0], y, sp)], [(0, 1, 2) if s > 0 else (2, 1, 0)], "TK_Brick")
    V = [(a, y, c) for y in (0, d) for a, c in [(A[0][0], 0)] + A + [(A[-1][0], 0)]]
    m = n + 3
    b.add(V, [(i, i + m, i + m + 1, i + 1) for i in range(m - 1)], "TK_Brick", smooth=False)
    for i in range(n):  # projecting voussoir ring
        p, q = A[i], A[i + 1]
        o = lambda t, k: (w / 2 + (t[0] - w / 2) * k, sp + (t[1] - sp) * k)
        a1, a2, b1, b2 = o(p, 1.0), o(q, 1.0), o(p, 1.13), o(q, 1.13)
        V = [(t[0], yy, t[1]) for yy in (-.05, 0) for t in (a1, a2, b2, b1)]
        b.add(V, [(0, 1, 2, 3), (4, 5, 1, 0), (2, 6, 7, 3)], "TK_Brick2")
    b.box((-.001, -.12, h - .5), (w + .001, .02, h - .32), "TK_Brick2", .01)
    b.box((-.001, -.2, h - .32), (w + .001, .05, h - .12), "TK_Concrete", .015)
    b.box((-.3, -.1, 0), (.3, .05, h - .5), "TK_Brick", .01)  # pilaster
    b.box((-.36, -.16, 0), (.36, .05, .5), "TK_Concrete", .015)
    return b


def viaduct(coll, rnd):
    me = arch_bay().mesh("TK_ArchBay")
    for side in (-1, 1):
        for i in range(9):
            x = FL - 1.1 - 6 * (i + 1) if side < 0 else FR + 1.1 + 6 * i
            inst(me, "TK_Viaduct", coll, (x, BY0, 0))
            if i < 3:
                kd = ("izakaya", "bar", "ramen")[i] if side < 0 else ("bar", "izakaya", "shutter")[i]
                s = bl.shop(kd, 4.8, 3.1, rnd.randrange(9999), None)
                s.obj(f"TK_archshop_{side}_{i}", coll, (x + .6, BY0 + .55, 0), -math.pi / 2)
                if kd != "shutter":
                    lamp(coll, f"arch_{side}_{i}", "shop", (x + 3, BY0 + .3, 2.), (3.6, 1.4), (0, -1, -.6))
                    b = B()
                    bl.lantern(b, (x + .7, BY0 - .35, 2.6), .24, .6, "l1" if i else "l0")
                    bl.lantern(b, (x + 5.3, BY0 - .35, 2.6), .24, .6, "l1" if i else "l0")
                    b.obj("TK_archlantern", coll)
    b = B()
    for a, c in ((-62, FL - 1.1), (FR + 1.1, 64), (FL - 1.1, FR + 1.1)):
        b.box((a, BY0 - .05, 5.62), (c, BY1 + .05, 5.78) if abs(a) > 11 or c > 20 else (a + .1, BY1 + .05, 5.63), "TK_Concrete", .01)
    b.box((-62, BY0 + .3, RT - .34), (64, BY1 - .3, RT - .16), "TK_Ballast", 0)
    for y in TRACKS:
        for g in (-.5335, .5335):
            b.box((-62, y + g - .06, RT - .16), (64, y + g + .06, RT - .14), "TK_Galv", 0)
            b.box((-62, y + g - .01, RT - .14), (64, y + g + .01, RT - .04), "TK_Iron", 0)
            b.box((-62, y + g - .034, RT - .04), (64, y + g + .034, RT), "TK_Stainless", .008)
        for i in range(180):
            x = -62 + i * .7
            b.box((x - .11, y - 1., RT - .3), (x + .11, y + 1., RT - .165), "TK_Concrete", .01)
    for y in (BY0 - .1, BY1 + .1):  # edge handrail
        for z in (6.35, 6.75, 7.1):
            b.tube([(-62, y, z), (64, y, z)], .02, "TK_Galv", 6, False)
        for i in range(64):
            b.box((-62 + i * 2 - .02, y - .02, 5.7), (-62 + i * 2 + .02, y + .02, 7.1), "TK_Galv", 0)
    for x in (-34., -9.5, 14.5, 40.):  # catenary portals
        for y in (BY0 + .15, BY1 - .15):
            b.box((x - .1, y - .1, 5.6), (x + .1, y + .1, 11.6), "TK_Galv", .01)
        for z in (11.0, 11.5):
            b.box((x - .05, BY0 + .1, z - .04), (x + .05, BY1 - .1, z + .04), "TK_Galv", .005)
        for k in range(12):
            y = BY0 + .3 + k * .7
            b.tube([(x, y, 11.), (x, y + .35, 11.5), (x, y + .7, 11.)], .014, "TK_Galv", 5, False)
        for y in TRACKS:
            b.lathe([(.05, 10.95), (.07, 10.8), (.04, 10.75), (.07, 10.7), (.04, 10.65), (.03, 10.55)], "TK_White", (x, y, 0), 12)
    xs = (-62, -34., -9.5, 14.5, 40., 64)
    for y in TRACKS:
        for a, c in zip(xs, xs[1:]):
            m = sag((a, y, 10.55), (c, y, 10.55), .5, 20)
            b.tube(m, .009, "TK_Rubber", 5, False)
            for q in m[1::2]:
                b.tube([(q.x, y, q.z), (q.x, y, RT + 4.45)], .004, "TK_Rubber", 4, False)
        b.tube([(-62, y, RT + 4.45), (64, y, RT + 4.45)], .008, "TK_Rubber", 5, False)
    b.obj("TK_RailDeck", coll)


def train_car(cab=0):
    """19.5 m four-door commuter car, original livery. Centre at x=0, rail level z=0, length along X. cab=+1 adds a +X cab."""
    b = B()
    L, W, F, T = 9.75, 1.475, 1.13, 3.62
    doors = [-7.0, -2.35, 2.35, 7.0]
    prof = [(W - .05, .95), (W, 1.05), (W, 2.0), (W, 3.05), (W - .03, 3.2), (W - .16, 3.42), (W - .5, 3.56), (0, T)]
    openings = []
    for d in doors:
        openings += [(d - .56, d - .06, 1.95, 2.88), (d + .06, d + .56, 1.95, 2.88)]
    for a, c in ((-9.2, -8.1), (-5.9, -3.45), (-1.25, 1.25), (3.45, 5.9), (8.1, 9.2)):
        if not (cab and c > 9):
            openings.append((a, c, 1.93, 2.83))
    openings.sort()
    for s in (-1, 1):
        y = s * W
        xs = sorted({-L, L} | {v for o in openings for v in o[:2]})
        for a, c in zip(xs, xs[1:]):
            o = next((o for o in openings if abs(o[0] - a) < 1e-6 and abs(o[1] - c) < 1e-6), None)
            for z0, z1 in ([(.95, o[2]), (o[3], 3.08)] if o else [(.95, 3.08)]):
                b.quad(*(((a, y, z0), (c, y, z0), (c, y, z1), (a, y, z1)) if s < 0 else ((c, y, z0), (a, y, z0), (a, y, z1), (c, y, z1))), "TK_Stainless")
        for a, c, z0, z1 in openings:
            yi = y - s * .03
            f = .035
            for lo, hi in (((a - f, z0 - f), (c + f, z0)), ((a - f, z1), (c + f, z1 + f)), ((a - f, z0), (a, z1)), ((c, z0), (c + f, z1))):
                b.box((lo[0], yi - .05, lo[1]), (hi[0], y + s * .004, hi[1]), "TK_AluDark", .004)
            b.quad(*(((a, yi, z0), (c, yi, z0), (c, yi, z1), (a, yi, z1)) if s < 0 else ((c, yi, z0), (a, yi, z0), (a, yi, z1), (c, yi, z1))), "TK_Glass")
        for d in doors:  # door leaves: recess shadow lines and handles
            for e in (-.66, 0, .66):
                b.box((d + e - .009, y - s * .01, 1.02), (d + e + .009, y + s * .003, 3.0), "TK_Rubber", 0)
            b.box((d - .7, y, 3.0), (d + .7, y + s * .045, 3.05), "TK_Stainless", .008)
        for z0, z1 in ((1.62, 1.74), (2.98, 3.06)):
            b.box((-L + .02, y, z0), (L - .02, y + s * .003, z1), "TK_TrainStripe", 0)
        for z in (1.2, 1.32, 1.44):  # pressed beads
            b.box((-L + .1, y, z), (L - .1, y + s * .007, z + .025), "TK_Stainless", .003)
    n = len(prof)
    R = prof[3:]
    for s in (-1, 1):
        V = [(x, s * p, z) for x in (-L, L) for p, z in R]
        m = len(R)
        b.add(V, [(i, i + 1, i + m + 1, i + m) if s > 0 else (i + m, i + m + 1, i + 1, i) for i in range(m - 1)], "TK_Galv", smooth=True)
        for x in (-L, L):  # ends
            V = [(x, 0, .95)] + [(x, s * p, z) for p, z in prof]
            f = tuple(range(len(V)))
            b.add(V, [f if (s > 0) == (x > 0) else f[::-1]], "TK_Stainless")
    # interior
    b.box((-L + .05, -W + .06, F - .05), (L - .05, W - .06, F), "TK_Paving2", 0)
    b.box((-L + .05, -W + .2, 3.28), (L - .05, W - .2, 3.3), "TK_InnerWhite", 0)
    for s in (-1, 1):
        b.box((-L + .4, s * .55 - .06, 3.24), (L - .4, s * .55 + .06, 3.275), "TK_TrainLight", 0)
        b.box((-L + .1, s * .95 - .16, 2.98), (L - .1, s * .95 + .16, 3.26), "TK_InnerWhite", 0)
        b.tube([(-L + .4, s * .72, 2.78), (L - .4, s * .72, 2.78)], .014, "TK_Alu", 6, False)
        for i in range(48):  # hanging straps
            x = -L + .6 + i * .39
            b.box((x - .008, s * .72 - .003, 2.6), (x + .008, s * .72 + .003, 2.78), "TK_White", 0)
            b.lathe([(.045, -.006), (.052, 0), (.045, .006), (.038, 0), (.045, -.006)], "TK_White", (x, s * .72, 2.555), 12, "y")
        for a, c in ((-5.9, -3.45), (-1.25, 1.25), (3.45, 5.9)):
            b.box((a, s * (W - .55), 1.42), (c, s * (W - .1), 1.55), "TK_TrainStripe", .03)
            b.box((a, s * (W - .2), 1.55), (c, s * (W - .08), 1.92), "TK_TrainStripe", .03)
        for d in doors:
            for e in (-.78, .78):
                b.tube([(d + e, s * (W - .3), F), (d + e, s * (W - .3), 3.0)], .016, "TK_Alu", 6, False)
    rnd = random.Random(5 + cab)
    for _ in range(17):  # standing and seated passengers, seen only through tinted glazing
        x, yy, sit = rnd.uniform(-8.6, 8.6), rnd.choice([-1, 1]) * rnd.uniform(.35, .95), rnd.random() < .4
        z, m = F + (.42 if sit else .75), rnd.choice(["TK_Cloth", "TK_ClothLight", "TK_Cloth"])
        if not sit:
            b.lathe([(.12, F), (.15, z)], "TK_Black", (x, yy, 0), 10)
        b.lathe([(.16, z), (.2, z + .3), (.21, z + .52), (.12, z + .62), (.055, z + .65), (.055, z + .72)], m, (x, yy, 0), 14)
        b.lathe([(.04, z + .68), (.085, z + .76), (.095, z + .85), (.07, z + .94), (0, z + .97)], "TK_Hair" if rnd.random() < .7 else "TK_Skin", (x, yy, 0), 14)
    # roof plant, underframe, bogies
    b.box((-2.2, -.95, T - .05), (2.2, .95, T + .34), "TK_Galv", .06)
    for i in range(9):
        b.box((-2.0 + i * .45, -.97, T + .03), (-1.72 + i * .45, .97, T + .26), "TK_Black", 0)
    for x in (-5, 5):
        b.box((x - .5, -.5, T - .06), (x + .5, .5, T + .12), "TK_Galv", .05)
    if not cab:
        b.box((-.35 + 7.6, -.75, T + .3), (.35 + 7.6, .75, T + .36), "TK_Black", .01)
        for s in (-1, 1):
            b.tube([(7.6, s * .4, T + .1), (8.7, s * .35, T + .75), (7.7, s * .55, T + 1.0)], .025, "TK_AluDark", 8)
        b.tube([(7.7, -.85, T + .98), (7.7, -.6, T + 1.03), (7.7, .6, T + 1.03), (7.7, .85, T + .98)], .022, "TK_AluDark", 8)
    b.box((-L + .1, -1.3, .8), (L - .1, 1.3, .96), "TK_Black", .01)
    for x, l, y in ((-3.8, 1.4, .95), (-2., 1.6, .95), (.3, 2.2, .95), (3.0, 1.5, .95)):
        for s in (-1, 1):
            b.box((x - l / 2, s * y - .32, .3), (x + l / 2, s * y + .32, .82), "TK_Black", .03)
    for c in (-6.9, 6.9):
        for s in (-1, 1):
            b.box((c - 1.5, s * .98 - .07, .36), (c + 1.5, s * .98 + .07, .58), "TK_Black", .03)
            b.lathe([(.26, .55), (.27, .62), (.27, .85), (.26, .92)], "TK_Rubber", (c, s * .98, 0), 16)
        for w in (-1.05, 1.05):
            for s in (-.5335, .5335):
                b.lathe([(0, -.065), (.40, -.065), (.43, -.06), (.43, .05), (.455, .065), (0, .065)], "TK_Iron", (c + w, s, .43), 28, "y")
            for s in (-1, 1):
                b.lathe([(0, -.09), (.14, -.09), (.14, .09), (0, .09)], "TK_Black", (c + w, s * 1.0, .43), 14, "y")
    if cab:
        x = L
        b.box((x, -1.38, 1.0), (x + .22, 1.38, 3.35), "TK_White", .1)
        b.box((x + .19, -1.2, 1.9), (x + .235, 1.2, 3.1), "TK_Black", .05)
        for s in (-1, 1):
            b.box((x + .2, s * 1.0 - .16, 1.35), (x + .24, s * 1.0 + .16, 1.5), "TK_LampCool" if cab > 0 else "TK_RedBeacon", .01)
        b.box((x - .1, -1.2, .25), (x + .2, 1.2, .95), "TK_Galv", .05)
    return b


def train(coll, front=-5.5):
    """Four cars under one root. Root x is the leading (+X) face, matching signature.json 'train_front_x_m'."""
    root = bpy.data.objects.new("TK_Train", None)
    root.location = (front, TRACKS[0], RT)
    coll.objects.link(root)
    cab, mid = train_car(1).mesh("TK_TrainCab"), train_car(0).mesh("TK_TrainMid")
    tail = train_car(-1).mesh("TK_TrainTail")
    for i in range(4):
        x = -10. - 20 * i
        me, r = (cab, 0) if i == 0 else (tail, math.pi) if i == 3 else (mid, math.pi * (i % 2))
        inst(me, f"TK_TrainCar_{i}", coll, (x, 0, 0), r, parent=root)
        if i:
            b = B()  # inter-car gangway
            for k in range(6):
                b.box((x + 9.8 + k * .07, -.6, 1.05), (x + 9.83 + k * .07, .6, 3.1), "TK_Rubber", .01)
            b.obj("TK_TrainGangway", coll).parent = root
    return root


# --------------------------------------------------------------------- tunnel
def section(n=16):
    """Bore profile, clear 9.6 m x 6.2 m, as (x, height above road) from left foot to right foot."""
    a, c, sp, cr = -3.05, 6.55, 4.0, 6.2
    m, h = (a + c) / 2, (c - a) / 2
    arc = [(m - h * math.cos(math.pi * i / n), sp + (cr - sp) * math.sin(math.pi * i / n)) for i in range(n + 1)]
    return [(a, 0.)] + arc + [(c, 0.)]


def tunnel(coll):
    b = B()
    S = section()
    ys = edges(TUN[0], TUN[3], [(TUN[1], 2.), (TUN[3], 3.)])
    n = len(S)
    for part, m0, m1 in (("wall", "TK_TunnelTile", "TK_ConcreteDark"), ("roof", "TK_Concrete", "TK_ConcreteDark")):
        idx = [0, n - 2] if part == "wall" else list(range(1, n - 2))
        for j in range(len(ys) - 1):
            y, e = ys[j], ys[j + 1]
            for i in idx:
                p, q = S[i], S[i + 1]
                b.quad((p[0], y, road_z(y) + p[1]), (p[0], e, road_z(e) + p[1]), (q[0], e, road_z(e) + q[1]), (q[0], y, road_z(y) + q[1]), m0 if y < TUN[1] else m1)
    for s, x0, x1 in ((-1, S[0][0], XL + .05), (1, XR - .05, S[-1][0])):  # walkways, handrail, reflectors, cable trays
        for j in range(len(ys) - 1):
            y, e = ys[j], ys[j + 1]
            V = [(x, yy, road_z(yy) + h) for yy in (y, e) for x, h in ((x0, .25), (x1, .25), (x1, -.05), (x0, -.05))]
            b.add(V, [(0, 1, 5, 4), (1, 2, 6, 5), (3, 0, 4, 7)], "TK_Kerb")
            xw = x0 + .03 if s < 0 else x1 - .03
            z = road_z(y)
            b.box((xw - .02 * s, y + .2, z + .85), (xw - s * .05, y + .32, z + .93), "TK_Orange", .003)
            if y < TUN[1]:
                ramp_box(b, *sorted((xw - s * .02, xw + s * .02)), y, e, 1.52, 1.60, "TK_TrainStripe")
            for h, w in ((3.7, .3), (3.45, .22)):
                ramp_box(b, *sorted((xw + s * .03, xw - s * w)), y, e, h, h + .05, "TK_Galv")
    for i, y in enumerate(LAMPS or np.arange(TUN[0] + 1.5, TUN[1], 6.)):  # paired luminaires, last ones before the dark
        for s, x in ((-1, -1.45), (1, 4.95)):
            z = road_z(y) + 5.62
            b.box((x - .16, y - .7, z), (x + .16, y + .7, z + .12), "TK_Galv", .02)
            b.box((x - .12, y - .64, z - .008), (x + .12, y + .64, z + .001), "TK_TunnelLamp", 0)
            for q in (-.5, .5):
                b.box((x - .02, y + q - .02, z + .1), (x + .02, y + q + .02, z + .55), "TK_Galv", 0)
            lamp(coll, f"tunnel_{i}_{s}", "tunnel", (x, y, z - .03), (.22, 1.25), (-.25 * s, 0, -1))
    cx, cz = 1.75, 4.0
    for y in np.arange(TUN[0] + 3., min(TUN[1] + 40., TUN[3] - 1.), 4.):  # lining joints: a proud rib with a dark seam each side
        z = road_z(y)
        for i in range(len(S) - 1):
            p, q = S[i], S[i + 1]
            o = lambda t, k: (cx + (t[0] - cx) * k, z + (cz + (t[1] - cz) * k if t[1] > 3. else t[1]))
            P, Q, P2, Q2 = o(p, .94), o(q, .94), o(p, 1.), o(q, 1.)
            V = [(P2[0], y - .16, P2[1]), (Q2[0], y - .16, Q2[1]), (Q[0], y - .13, Q[1]), (P[0], y - .13, P[1]),
                 (P2[0], y + .16, P2[1]), (Q2[0], y + .16, Q2[1]), (Q[0], y + .13, Q[1]), (P[0], y + .13, P[1])]
            b.add(V, [(3, 2, 1, 0), (7, 6, 2, 3), (4, 5, 6, 7)], "TK_ConcreteDark")
    for s, xw in ((-1, S[0][0] + .10), (1, S[-1][0] - .10)):  # loose cable runs, hydrant and telephone cabinets
        for j, h in enumerate((2.5, 2.62, 2.95, 3.15)):
            P = [(xw - s * .02 * j, y, road_z(y) + h - (.05 if k % 2 else 0.)) for k, y in enumerate(np.arange(TUN[0] + .4, min(TUN[1] + 40., TUN[3] + .1), 2.))]
            b.tube(P, (.03, .02, .035, .016)[j], ("TK_Rubber", "TK_Galv")[j % 2], 6, False)
        for y in (TUN[0] + 5., TUN[0] + 17.):
            z = road_z(y)
            b.box((min(xw, xw - s * .22), y, z + .75), (max(xw, xw - s * .22), y + .9, z + 1.75), "TK_RedPaint" if s < 0 else "TK_Beige", .015)
    for y in (70., 78.):  # jet fans
        z = road_z(y) + 5.3
        b.lathe([(.36, -1.1), (.42, -1.0), (.42, 1.0), (.36, 1.1), (.33, 1.0), (.33, -1.0), (.36, -1.1)], "TK_Galv", (1.75, y, z), 32, "y")
        b.box((1.4, y - .5, z + .35), (1.5, y + .5, z + .9), "TK_Galv")
        b.box((2.0, y - .5, z + .35), (2.1, y + .5, z + .9), "TK_Galv")
    for j in range(len(ys) - 1):  # partition between carriageways, tiled then concrete, ends in the dark
        y, e = ys[j], ys[j + 1]
        if y >= TUN[1]:
            break
        V = [(x, yy, road_z(yy) + h) for yy in (y, e) for x, h in ((1.98, .1), (1.98, 1.15), (2.52, 1.15), (2.52, .1))]
        b.add(V, [(4, 5, 1, 0), (1, 5, 6, 2), (3, 2, 6, 7)] + ([(0, 1, 2, 3)] if j == 0 else []), "TK_TunnelTile")
    y = TUN[3]
    if not OPEN and (LAMPS is None or street.SEC["flat"]):
        b.quad((-4, y, road_z(y) - 1), (8, y, road_z(y) - 1), (8, y, road_z(y) + 7), (-4, y, road_z(y) + 7), "TK_Black")
    b.obj("TK_Tunnel", coll)
    portal(coll, S)


def ramp_box(b, x0, x1, y0, y1, h0, h1, mat):
    """Long member that follows the road gradient instead of stepping."""
    V = [(x, y, road_z(y) + h) for y in (y0, y1) for x, h in ((x0, h0), (x1, h0), (x1, h1), (x0, h1))]
    b.add(V, [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)], mat)


def portal(coll, S):
    b = B()
    y, z0, top = TUN[0], road_z(TUN[0]), 5.3
    lo, hi = -9., 13.
    pts = [(x, z0 + h) for x, h in S]
    for i in range(len(pts) - 1):  # headwall face around the bore
        p, q = pts[i], pts[i + 1]
        if i == 0:
            V = [(lo, y, z0 - .3), (p[0], y, p[1] - .3), (q[0], y, q[1]), (lo, y, q[1])]
        elif i == len(pts) - 2:
            V = [(q[0], y, q[1] - .3), (hi, y, q[1] - .3), (hi, y, p[1]), (p[0], y, p[1])]
        else:
            f = lambda x: lo + (hi - lo) * (x - pts[1][0]) / (pts[-2][0] - pts[1][0])
            V = [(p[0], y, p[1]), (q[0], y, q[1]), (f(q[0]), y, top), (f(p[0]), y, top)]
        b.quad(*V, "TK_PortalTile")
    b.add([(lo, y, pts[1][1]), (pts[1][0], y, pts[1][1]), (lo, y, top)], [(0, 1, 2)], "TK_PortalTile")
    b.add([(pts[-2][0], y, pts[-2][1]), (hi, y, pts[-2][1]), (hi, y, top)], [(0, 1, 2)], "TK_PortalTile")
    cx, cz = 1.75, z0 + 4.0
    for i in range(1, len(pts) - 2):  # cast concrete collar gives the mouth thickness
        p, q = pts[i], pts[i + 1]
        o = lambda t, k: (cx + (t[0] - cx) * k, cz + (t[1] - cz) * k)
        P, Q = o(p, 1.1), o(q, 1.1)
        V = [(p[0], y - .28, p[1]), (q[0], y - .28, q[1]), (Q[0], y - .28, Q[1]), (P[0], y - .28, P[1])]
        W = [(a, y + .01, c) for a, _, c in V]
        b.add(V + W, [(0, 1, 2, 3), (4, 5, 1, 0), (2, 6, 7, 3)], "TK_Concrete")
    for s, x in ((-1, S[0][0]), (1, S[-1][0])):
        b.box((x, y - .28, z0 - .3), (x + s * .48, y + .01, z0 + 4.0), "TK_Concrete", .01)
    b.box((lo - .2, y - .35, top), (hi + .2, y + .5, top + .28), "TK_Concrete", .03)
    R = rects()["tunnel"]
    w, h = 4.6, 4.6 / R[4]
    b.box((cx - w / 2 - .06, y - .5, 3.95), (cx + w / 2 + .06, y - .36, 4.05 + h + .06), "TK_AluDark", .02)
    b.quad((cx - w / 2, y - .505, 4.0), (cx + w / 2, y - .505, 4.0), (cx + w / 2, y - .505, 4.0 + h), (cx - w / 2, y - .505, 4.0 + h), "TK_SignDim", R)
    for k in range(12):  # railing above the portal
        x = lo + k * 2.
        b.tube([(x, y + .2, top + .28), (x, y + .2, top + 1.38)], .025, "TK_Galv", 8)
    for z in (.55, .95, 1.36):
        b.tube([(lo, y + .2, top + z), (hi, y + .2, top + z)], .022, "TK_Galv", 8)
    b.box((-40, y + .3, 3.9), (44, y + 8., top), "TK_ConcreteDark", 0)
    for s in (-1, 1):
        b.box((-40 if s < 0 else 7.6, y + .3, -4.), (-4. if s < 0 else 44, y + 8., 3.9), "TK_ConcreteDark", 0)
    for x in (lo, hi):
        b.box((x - 31 if x < 0 else x, y - .1, -.4), (x if x < 0 else x + 31, y + .4, top), "TK_ConcreteDark", .02)
    b.obj("TK_Portal", coll)


# -------------------------------------------------------------------- skyline
def expressway(coll):
    b = B()
    z, y = 15.5, 104.
    b.box((-260, y - 9, z - .4), (260, y + 9, z), "TK_Concrete", 0)
    for o in (-5., 0., 5.):
        b.box((-260, y + o - 1.1, z - 2.2), (260, y + o + 1.1, z - .4), "TK_Concrete", 0)
    for s in (-1, 1):
        b.box((-260, y + s * 9 - .15, z - .4), (260, y + s * 9 + .15, z + 1.0), "TK_Concrete", .01)
        for i in range(130):
            x = -260 + i * 4
            b.box((x - .06, y + s * 9 - .06, z + 1.), (x + .06, y + s * 9 + .06, z + 3.2), "TK_Galv", 0)
        b.box((-260, y + s * 9 - .02, z + 1.05), (260, y + s * 9 + .02, z + 3.1), "TK_GlassFrost", 0)
    for x in range(-240, 260, 35):
        if abs(x - 0) < 6:
            continue
        b.lathe([(1.3, 0), (1.3, z - 4.5)], "TK_Concrete", (x, y, 0), 28)
        b.box((x - 1.4, y - 8.5, z - 3.6), (x + 1.4, y + 8.5, z - 2.2), "TK_Concrete", .08)
    for i, x in enumerate(range(-250, 260, 35)):
        b.tube([(x, y - 8.8, z + .5), (x, y - 8.8, z + 9.4), (x + .2, y - 8.2, z + 10), (x + .2, y - 6.6, z + 10.1)], .08, "TK_Galv", 8)
        b.box((x - .05, y - 7.2, z + 9.98), (x + .45, y - 6.3, z + 10.04), "TK_LampCool", 0)
    b.obj("TK_Expressway", coll)


def tower_block(b, rnd, x, y, w, d, h, m):
    """High-rise with setbacks, corner recesses, crown and plant so the outline is not a plain slab."""
    z = 0
    for k in range(rnd.choice([1, 2, 2, 3])):
        hh = h if k == 0 else h * rnd.uniform(.05, .16)
        s = 1 - .14 * k
        b.box((x - w * s / 2, y - d * s / 2, z), (x + w * s / 2, y + d * s / 2, z + hh), m, 0)
        if k == 0:
            for sx in (-1, 1):
                b.box((x + sx * w / 2 - .5, y - d / 2 - .5, 0), (x + sx * w / 2 + .5, y - d / 2 + .5, hh + 2), "TK_ConcreteDark", 0)
            b.box((x - w / 2 - .3, y - d / 2 - .3, hh), (x + w / 2 + .3, y + d / 2 + .3, hh + 1.2), "TK_ConcreteDark", 0)
        z += hh
    b.box((x - w * .2, y - d * .2, z), (x + w * .15, y + d * .2, z + 5), "TK_ConcreteDark", 0)
    b.tube([(x + w * .1, y, z), (x + w * .1, y, z + rnd.uniform(8, 18))], .25, "TK_Galv", 6)
    if h > 70:
        for sx in (-1, 1):
            b.lathe([(0, -.5), (.5, 0), (0, .5)], "TK_RedBeacon", (x + sx * w * .48, y - d / 2, h + 2.2), 8)


def skyline(coll, quality):
    rnd = random.Random(77)
    b = B()
    for _ in range(70 if quality != "draft" else 55):
        dist = rnd.uniform(135, 720)
        ang = rnd.uniform(-.56, .56)
        x, y = dist * math.sin(ang), dist * math.cos(ang)
        open_view = abs(x) < 16 + dist * .02  # keep the corridor above the wing clear
        h = (rnd.uniform(22, 45) if open_view else rnd.uniform(35, 95 if dist < 300 else 215))
        tower_block(b, rnd, x, y + 6, rnd.uniform(18, 42), rnd.uniform(16, 34), h, f"TK_Tower{rnd.randrange(5)}")
    b.obj("TK_Skyline", coll)
    lattice(coll, (46., 640., 0.), 236.)


def lattice(coll, at, h):
    """Original lattice mast: distant accent only."""
    b = B()
    n = 15
    w = lambda t: 38 * (1 - t) ** 2.1 + 3.2
    for i in range(n):
        t0, t1 = i / n, (i + 1) / n
        a, c = w(t0) / 2, w(t1) / 2
        q0 = [(sx * a, sy * a, h * t0) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        q1 = [(sx * c, sy * c, h * t1) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        for k in range(4):
            b.tube([q0[k], q1[k]], .55, "TK_MastWhite", 5, False)
            b.tube([q0[k], q1[(k + 1) % 4]], .26, "TK_MastWhite", 4, False)
            b.tube([q0[(k + 1) % 4], q1[k]], .26, "TK_MastWhite", 4, False)
            b.tube([q1[k], q1[(k + 1) % 4]], .3, "TK_MastWhite", 4, False)
    for t, r, hh in ((.52, 9., 5.), (.78, 5., 3.5)):
        b.lathe([(r * .8, h * t), (r, h * t + .8), (r, h * t + hh), (r * .8, h * t + hh + .6)], "TK_MastDeck", (0, 0, 0), 24)
    b.tube([(0, 0, h), (0, 0, h + 26)], [.9, .3], "TK_MastWhite", 6)
    b.lathe([(0, -.9), (.9, 0), (0, .9)], "TK_RedBeacon", (0, 0, h + 27), 8)
    b.obj("TK_Mast", coll, at)


def build_rail(coll, quality):
    rnd = random.Random(36)
    bridge(coll)
    viaduct(coll, rnd)


def build_far(coll, quality):
    expressway(coll)
    skyline(coll, quality)
