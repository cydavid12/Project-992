"""The real street in Blender, from place.json: ground, kerbs, markings, buildings with true masses, shops, screens, signals and furniture at their true places."""
import json, math, os, random, subprocess, sys
import bpy
import numpy as np
from mathutils.geometry import tessellate_polygon
import ny_plan as plan
import ny_kit as nk
import ny_street as street
import ny_facade as fa
from ny_kit import B, Matrix, Vector, inst, light, text
import buildings as W

HERE = nk.HERE; ADS = nk.CACHE + "/ads"; WALK = street.WALK
R = random.Random(7)
LAP, CROSS = plan.LAP, plan.CROSS
NAMES = {48: "W 48 ST", 47: "W 47 ST", 46: "W 46 ST", 45: "W 45 ST", 44: "W 44 ST", 43: "W 43 ST", 42: "W 42 ST", 41: "W 41 ST"}
HALF = {j: 5.6 for j in CROSS}; HALF[42] = 9.
CUTS = ((plan.DOWN, plan.MOUTH), (plan.EXIT - LAP, plan.TOP))       # open ramps, y ranges


def inside(pts, ring):
    """Points in polygon, vectorised."""
    p = np.asarray(pts, float).reshape(-1, 2); r = np.asarray(ring, float); a, b = r, np.roll(r, -1, 0); c = np.zeros(len(p), bool)
    for (x0, y0), (x1, y1) in zip(a, b):
        if y0 != y1:
            c ^= ((y0 > p[:, 1]) != (y1 > p[:, 1])) & (p[:, 0] < (x1 - x0) * (p[:, 1] - y0) / (y1 - y0) + x0)
    return c


class Place:
    def __init__(self):
        d = self.d = json.load(open(HERE + "/place.json")); self.b = {q["bin"]: q for q in d["buildings"]}
        t = self.b["1083718"]                            # 701 Seventh Avenue: the city model still shows the old low block; tower height from OpenStreetMap
        t["tiers"] = [dict(ring=[[-60.6, -200.8], [-10.4, -200.8], [-10.2, -171.2], [-60.6, -170.9]], holes=[], z0=0., z1=39.), dict(ring=[[-52., -197.], [-15., -197.], [-15., -174.], [-52., -174.]], holes=[], z0=39., z1=157.)]; t["h"] = 157.
        r = d["road"][0]; self.road = lambda p: inside(p, r["ring"]) & ~np.any([inside(p, h) for h in r["holes"]], 0)
        ys = np.arange(-376., 656., 2.); xs = np.arange(-30., 40., .1); K = []
        for y in ys:                                     # kerbs of the avenue, seen from the home lane
            m = self.road(np.c_[xs, np.full(len(xs), y)]); i = np.searchsorted(xs, 0.); l, q = i, i
            while l > 0 and m[l - 1]: l -= 1
            while q < len(xs) - 1 and m[q + 1]: q += 1
            K.append((xs[l], xs[q]))
        K = np.array(K); ok = (K[:, 0] > -9.) & (K[:, 1] < 16.)
        self.kl, self.kr = (ys[ok], K[ok, 0]), (ys[ok], K[ok, 1]); street.KERBS[0], street.KERBS[1] = self.kl, self.kr
        self.L = lambda y: float(np.interp(y, *self.kl)); self.R = lambda y: float(np.interp(y, *self.kr))


# ---------------------------------------------------------------------------------------------------------------- ground
def in_cut(x, y, cut):
    return cut and plan.CUT_L - .36 < x < plan.CUT_R + .36 and any(a < y < b for a, b in CUTS)


def ground(P, col, cut):
    b = B(); e = [plan.CUT_L - .35, plan.CUT_R + .35]
    xs = np.unique(np.round(np.r_[np.linspace(-176, -20, 40), np.arange(-20, -6, 1.), np.arange(-6., 15., .5), e, np.arange(15, 34, 1.), np.linspace(34, 180, 36)], 3)); ys = np.unique(np.round(np.r_[np.linspace(-380, -330, 14), np.arange(-330., 330.1, 1.), [q for c in CUTS for q in c], np.linspace(334, 660, 60)], 3))
    n = len(xs); X, Y = np.meshgrid(xs, ys); V = np.c_[X.ravel(), Y.ravel(), np.zeros(X.size)]
    cx, cy = (xs[1:] + xs[:-1]) / 2, (ys[1:] + ys[:-1]) / 2; F = [(j * n + i, j * n + i + 1, (j + 1) * n + i + 1, (j + 1) * n + i) for j in range(len(ys) - 1) for i in range(n - 1) if not in_cut(cx[i], cy[j], cut)]
    b.add(V.tolist(), F, "NY_Asphalt", smooth=True); street.puddles(b.obj("NY_Road", col), b)
    b = B()
    def slab(ring, holes, mat, z, kerb=True):
        ring = clean(ring)
        if len(ring) < 3:
            return
        L = [[Vector((x, y, 0)) for x, y in r] for r in [ring] + [clean(h) for h in holes if len(h) > 2]]; V = [(p.x, p.y, z) for l in L for p in l]; T = tessellate_polygon(L)
        b.add(V, [t if np.cross(np.subtract(V[t[1]], V[t[0]])[:2], np.subtract(V[t[2]], V[t[0]])[:2]) > 0 else t[::-1] for t in T], mat)
        if kerb:
            for r in L:
                for p, q in zip(r, r[1:] + r[:1]):
                    d = (q - p); 
                    if d.length < .02: continue
                    n = Vector((d.y, -d.x, 0)).normalized(); o = lambda v, k, zz: (v.x + n.x * k, v.y + n.y * k, zz)
                    b.add([o(p, 0, -.2), o(q, 0, -.2), o(q, 0, z - .012), o(p, 0, z - .012), o(q, -.012, z), o(p, -.012, z), o(q, -.16, z + .001), o(p, -.16, z + .001)], [(0, 1, 2, 3), (3, 2, 4, 5), (5, 4, 6, 7)], "NY_Kerb")
    for w in P.d["walk"]:
        slab(w["ring"], w["holes"], "NY_Walk", WALK)
    for w in P.d["plaza"]:
        slab(w["ring"], w["holes"], "NY_Plaza", WALK + .004, False)
    o = b.obj("NY_Pavement", col)
    d = B()
    for i in range(520):                                 # steel discs set into the plaza paving, gum and patches on the pavements
        w = R.choice(P.d["plaza"][9:15]); r = np.array(w["ring"]); p = (R.uniform(*(r[:, 0].min(), r[:, 0].max())), R.uniform(r[:, 1].min(), r[:, 1].max()))
        if inside([p], w["ring"])[0]:
            d.lathe([(.055, 0.), (0., .001)], "TK_Galv", (p[0], p[1], WALK + .006), 10)
    d.obj("NY_Discs", col)


def clean(r):
    o = [q for i, q in enumerate(r) if math.dist(q, r[i - 1]) > .03]
    return o


def ramps(col, st=street):
    """Open ramps between granite-capped walls, and the two mouths set into the decks of 42nd and 49th Street."""
    b = B(); CL, CR, FLAT = plan.CUT_L, plan.CUT_R, nk.FLAT
    for y0, y1 in CUTS:
        off = 0. if y0 > 0 else LAP; Zz = lambda y: plan.profile(y + off)
        for s, x in ((1, CR), (-1, CL)):
            ys = np.linspace(y0, y1, 31)
            for a, e in zip(ys, ys[1:]):
                b.quad(*[(x, a, Zz(a) - .3), (x, e, Zz(e) - .3), (x, e, .3), (x, a, .3)][::-1 if s > 0 else 1], "NY_Stone")
                w = x - s * .45; Q = [(q, yy, Zz(yy) + h) for yy in (a, e) for q, h in ((w, -.1), (w, .2), (x, .2))]
                b.add(Q, [(0, 1, 4, 3), (1, 2, 5, 4)] if s < 0 else [(3, 4, 1, 0), (4, 5, 2, 1)], "NY_Kerb")
                b.box((x, a, .0), (x + s * .35, e - .008, .82), "NY_Stone", .02); b.box((x - s * .04, a, .80), (x + s * .39, e - .008, .93), "NY_StoneTrim", .02)
            for y in np.arange(y0 + 2, y1 - 1, 4.):
                b.box((x - s * .06, y - .25, Zz(y) + .2), (x, y + .25, .8), "NY_StoneTrim", .02)
                b.tube([(x + s * .17, y, .93), (x + s * .17, y, 1.42)], .025, "NY_PoleDark", 8)
            b.tube([(x + s * .17, y0, 1.42), (x + s * .17, y1, 1.42)], .028, "NY_PoleDark", 8); b.tube([(x + s * .17, y0, 1.18), (x + s * .17, y1, 1.18)], .016, "NY_PoleDark", 6)
        top = y0 if y0 > 0 else y1; d = -1 if y0 > 0 else 1
        for x in (CL - .18, CR + .18):                   # striped noses with a sand barrel
            b.box((x - .22, top, 0), (x + .22, top + d * .5, 1.05), "NY_Yellow", .05); [b.box((x - .225, top - .002, h), (x + .225, top + d * .505, h + .12), "TK_Black", .04) for h in (.2, .5, .8)]
            b.lathe([(.30, 0), (.33, .45), (.31, .95), (0, 1.02)], "NY_StackO", (x, top + d * 1.1, 0), 20)
        m, f = (y1, -1) if y0 > 0 else (y0, 1)           # mouth: stone lintel, parapet, sign
        z = Zz(m) + 4.9; lo, hi = (m - .02, m + .7) if f < 0 else (m - .7, m + .02)
        b.box((CL - .35, lo, z), (CR + .35, hi, .82), "NY_Stone", .02); b.box((CL - .4, lo - .05, .80), (CR + .4, hi + .05, .95), "NY_StoneTrim", .02); b.box((CL, lo - .05, z - .02), (CR, hi + .05, z + .16), "NY_StoneTrim", .02)
        if f < 0:
            c = (CL + CR) / 2; b.box((c - 1.9, m - .12, -.62), (c + 1.9, m - .02, .28), "NY_Green", .02)
            text(b, "42 ST UNDERPASS", "Oswald", (c, m - .125, -.16), .26, "NY_White", 0., 3.3); text(b, "CLEARANCE 13 FT 6 IN", "Oswald", (c, m - .125, -.46), .13, "NY_White", 0., 2.4)
    b.obj("NY_Ramps", col)
    for i, (y0, y1) in enumerate(CUTS):
        off = 0. if y0 > 0 else LAP; o = nk.FLAT.mode; nk.FLAT.mode = None
        c = B(); xs = np.linspace(CL + .45, CR - .45, 20); ys = np.linspace(y0, y1, 61); n = len(xs)
        c.add([(x, y, plan.profile(y + off)) for y in ys for x in xs], [(j * n + k, j * n + k + 1, (j + 1) * n + k + 1, (j + 1) * n + k) for j in range(60) for k in range(n - 1)], "NY_Asphalt", smooth=True); street.puddles(c.obj(f"NY_RampRoad{i}", col), c); nk.FLAT.mode = o


def markings(P, col, cut):
    b = B(); W_ = "NY_Paint"
    def strip(x0, x1, y0, y1, mat=W_, z=.003):
        n = max(1, int((y1 - y0) / 1.5)); m = max(1, int((x1 - x0) / 1.5)); b.grid(m, n, lambda u, v: (x0 + (x1 - x0) * u, y0 + (y1 - y0) * v, z), mat)
    order = sorted(CROSS.items(), key=lambda q: q[1]); cuty = lambda y: cut and any(a - 1 < y < c + 1 for a, c in CUTS)
    for (j, J), nxt in zip(order, [q[1] for q in order[1:]] + [404.]):
        for s in (-1, 1):                                # ladder crossings: 12 inch bars, 3 inch worn gaps at the wheel paths come from the paint shader
            yc = J + s * (HALF[j] + 3.); xl, xr = P.L(yc) + .3, P.R(yc) - .3; x = xl
            while x < xr - .2:
                if not in_cut(x + .15, yc, cut): strip(x, x + .305, yc - 1.6, yc + 1.6)
                x += .92
        ys = J - HALF[j] - 6.6; strip(P.L(ys) + .3, P.R(ys) - .3, ys - .3, ys + .3)
        for x0, x1 in ((P.R(J - 12) + .6, P.R(J - 12) + 4.), (P.L(J - 12) - 4., P.L(J - 12) - .6)):
            y = J - HALF[j] + .3
            while y < J + HALF[j] - .3:
                strip(x0, x1, y, y + .305); y += .92
        a, c = J + HALF[j] + 5.5, nxt - HALF.get(j - 1, 5.6) - 7.4
        for x in (-1.6, 1.6, 4.8, 8.0, -4.8):
            y = a
            while y < c - 1:
                if P.L(y) + 1.4 < x < P.R(y) - 1.4 and not (cuty(y) and x < plan.CUT_R + .6):
                    strip(x - .06, x + .06, y, min(c, y + 3.05))
                y += 12.19 if y < c - 14 else 3.05       # solid close to the stop line
    done = [(-1.2, 8., 1.7, 13.)]
    for _ in range(420):                                 # utility cuts, sealed joints
        x0, y0 = R.uniform(-5., 10.), R.uniform(-240, 330); w, l = R.choice(((1.1, 5.), (1.6, 3.2), (.7, 11.), (2.2, 2.6), (.9, 7.), (3., 14.))); x1, y1 = x0 + w, y0 + l
        if len(done) > 70 or x1 > P.R(y0) - .2 or x0 < P.L(y0) + .2 or any(in_cut(x, y, cut) for x in (x0, x1) for y in (y0, y1)) or any(x0 < c + .15 and x1 > a - .15 and y0 < d + .15 and y1 > b_ - .15 for a, b_, c, d in done):
            continue
        done.append((x0, y0, x1, y1)); strip(x0, x1, y0, y1, "NY_Patch", .0016)
        for a, c, d, e in ((x0 - .03, x0 + .03, y0, y1), (x1 - .03, x1 + .03, y0, y1), (x0, x1, y0 - .03, y0 + .03), (x0, x1, y1 - .03, y1 + .03)):
            strip(a, c, d, e, "NY_Seal", .0022)
    for x, y in ((3.6, -128.), (-1.1, 8.), (2.6, 118.), (-.9, -148.)):       # steel plates over open cuts
        b.box((x, y, .001), (x + 1.8, y + 2.6, .026), "NY_Steel", .008)
    street.puddles(b.obj("NY_Markings", col), b, ("NY_Patch", "NY_Seal"))
    for x, y in [(R.uniform(-4.5, 8.), R.uniform(-240, 330)) for _ in range(46)] + [(.3, -88.), (-.5, -140.), (.4, 60.), (3.4, 30.)]:
        if not in_cut(x, y, cut): inst(street.cover(), "NY_Cover", col, (x, y, .002), R.uniform(0, 6))


# ---------------------------------------------------------------------------------------------------------------- screens
E = "E"                                                  # wall p0 -> p1, outside on the right: north faces run to +x, faces of the east side run to +y, of the west side to -y
SCREENS = [
 # One Times Square: the stacked north face, then the avenue side
 ((-19.4, 184.3), (-11.7, 184.3), ((8.5, 20., "fizzbee"), (20.8, 34., "voltaro"), (34.8, 50., "hushred"), (50.8, 66., "rougeline"), (66.8, 79., "tern"))), ((-23.6, 206.4), (-12.0, 206.9), ((82., 108., "lanterns"),)),
 ((-11.5, 185.2), (-11.4, 196.), ((8.5, 34., "kinsley"), (35., 78., "watchc"))), ((-11.4, 197.), (-11., 226.), ((8.5, 22., "saltb"),)),
 # 4 Times Square: the curved corner at 43rd, sign tower on the roof
 ([(-66.5, 164.9), (-60., 163.8), (-54.8, 164.9), (-51., 168.), (-49.6, 172.5), (-50.6, 177.5), (-53.5, 181.)], None, ((6., 37., "tick2x"),)), ((-96., 171.4), (-62., 171.4), ((42., 70., "nova"),)),
 # 3 Times Square
 ((18.4, 197.), (18.4, 170.), ((9., 22., "saltb"), (23., 27., "tick2"))), ((18.6, 180.), (18.6, 169.6), ((29., 92., "orbitc"),)), ((22., 165.4), (50., 165.4), ((9., 25., "lumow"),)), ((20.2, 173.2), (30., 173.2), ((34., 80., "mono"),)),
 # 5 and 7 Times Square
 ((23., 256.3), (40., 257.3), ((10., 24., "sprint"), (25., 42., "farther"))), ((19.6, 284.), (20.4, 264.), ((9., 20., "tick3x"),)), ((-37.5, 258.4), (-26., 258.4), ((9., 38., "ternt"),)), ((-25.5, 258.2), (-12.2, 258.2), ((9., 20., "marquis"), (21., 40., "bloom"))),
 # 1500 Broadway: ribbons round the corner studio, boards above
 ([(-60., 85.5), (-30.4, 85.5), (-28.6, 87.), (-31.5, 106.), (-35.2, 129.)], None, ((5.6, 7.1, "tick1"), (7.7, 9.2, "tick2"), (9.8, 11.3, "tick1"), (11.9, 13.4, "tick3"))), ((-29.2, 88.), (-35., 127.), ((15., 26., "sprint"),)), ((-63.6, 98.4), (-43.4, 98.4), ((29., 49., "okapi"),)), ((-42.4, 99.), (-42.4, 137.), ((29., 46., "voltaro"),)),
 ((-28.6, 85.4), (-41., 85.4), ()), ((-59., 85.3), (-31., 85.3), ((15., 26., "hush"),)),
 # 1530 Broadway: low block carrying a wall of signs
 ((-15.4, 10.), (-23.4, 58.), ((6.5, 17.5, "okapi"),)), ((-50., 6.4), (-17., 6.4), ((6.5, 17.5, "farther"),)), ((-46., 9.), (-18.5, 9.), ((19.5, 38., "marquis"),)), ((-23.5, 24.), (-28., 50.), ((19.5, 34., "dozen"),)), ((-75., 9.), (-48., 9.), ((19.5, 33., "nova"),)),
 # 1540 Broadway
 ((-10.4, -65.), (-10.8, -47.), ((6.8, 18.8, "lumow"),)), ((-10.9, -46.), (-11.3, -29.), ((6.8, 18.8, "dozen"),)), ((-11.3, -28.), (-11.6, -12.), ((6.8, 18.8, "orbit"),)), ((-42., -66.8), (-11., -66.8), ((6.8, 18.8, "voltaro"),)), ((-34., -53.6), (-30.2, -53.6), ((24., 60., "noirange"),)),
 ((-62., -66.7), (-36., -66.7), ((24., 42., "sprint"),)), ((-34.4, -65.5), (-34.4, -54.), ((23., 44., "meridian"), (45., 66., "aurelique"))),
 # 1552 to 1568 Broadway, east side of the 46th to 47th Street block
 ((-9.4, -122.), (-9.4, -105.), ((6.5, 20., "saltb"), (21., 46., "dozent"))), ((-9.9, -151.5), (-13.6, -123.), ((8.5, 21., "nova"), (21.6, 34.5, "hush"))), ((-24.4, -154.4), (-10., -152.7), ((8.5, 34.5, "prism"),)), ((-34., -136.6), (-16., -136.6), ((40., 66., "harbor"),)), ((-15.4, -135.5), (-15.4, -122.6), ((38., 62., "rougeline"), (63., 88., "kinsley"))),
 # 701 Seventh Avenue: one screen round the corner of 47th Street
 ([(-34., -201.6), (-10.2, -201.6), (-9.4, -200.8), (-9.4, -171.)], None, ((8.5, 37.5, "bluewrap"),)), ((-11.2, -216.), (-11.6, -203.), ((8., 22., "tern"), (23., 44., "lumo"))),
 # west side: 1600 Broadway, 2 Times Square, the Broadway row behind Duffy Square
 ((18.4, -253.), (18.4, -283.), ((5.2, 14.6, "okapi"),)), ((21.4, -262.6), (22.3, -281.4), ((18., 34., "dozen"),)), ((23., -282.7), (46., -282.7), ((18., 34., "hush"),)),
 ((16.2, -184.), (18., -230.), ((6.5, 17.6, "marquis"),)), ((16.2, -184.), (17.3, -196.), ((20., 38., "fizzbee"), (39., 57., "bloom"), (58., 76., "ternt"))), ((33.2, -179.4), (17.2, -181.), ((7., 19., "lumow"), (19.8, 34., "voltaro"), (34.8, 50., "orbit"), (50.8, 66., "farther"), (66.8, 90., "ternt"))),
 ((44.4, -92.), (47., -104.5), ((6., 17., "kinsley"), (21., 38., "marquis"))), ((47.4, -106.), (49.2, -111.6), ((6., 17., "watchc"),)), ((49.4, -112.6), (54.4, -131.4), ((6., 13.5, "dozen"), (16., 36., "nova"))), ((54.6, -132.4), (56.4, -138.6), ((6., 14., "prism"), (15.5, 34., "aurelique"))), ((56.6, -139.6), (59.4, -150.6), ((6., 18.5, "sprint"), (20., 37., "harbor"))),
 # Marriott Marquis: the long screen over Broadway
 ((21.6, -14.), (32.4, -71.), ((9., 32.5, "longwide"),)), ((38., -73.2), (62., -73.2), ((9., 32., "okapi"),)), ((-44., -75.4), (-10.8, -75.4), ((6.6, 19.5, "dozen"), (20.5, 38., "saltb"))),
 # 1515 Broadway
 ((27.6, 66.), (28.4, 40.), ((8., 25., "hush"),)), ((28.4, 39.), (28.6, 9.), ((8., 25., "saltb"),)), ((29., 6.3), (62., 6.3), ((9., 26., "farther"),)), ((54.6, 8.8), (66.6, 8.8), ((34., 62., "harbor"),)), ((54.8, 52.), (54.8, 15.), ((33., 58., "orbit"),)),
 # Paramount Building: few signs on the stone
 ((18.4, 103.), (18.4, 88.), ((8., 22., "lumow"),)), ((19.4, 85.4), (33., 85.4), ((8., 24., "aurelique"),)), ((18.4, 146.), (18.4, 132.), ((7., 14., "sprint"),)),
 # beyond 42nd Street
 ((-8.4, 336.), (-8.4, 350.), ((7., 16., "tick3x"),)), ((19.4, 352.), (19.4, 340.), ((8., 20., "dozent"),)),
]
ALIAS = dict(tick2x=["saltb", "nova"], tick3x=["marquis", "tern"], bluewrap=["nova", "voltaro"], longwide=["marquis", "farther"])
FIT = {"T": 1 / 1.5, "W": 1.5, "C": .3, "R": 4.}


def led(name, A, B_, gain, u, tile):
    """Two pictures that change over, seen through a lamp raster close by and cabinet seams further off."""
    m, k, bs = nk.kit.new_mat(name); uv = k.n("ShaderNodeUVMap").outputs[0]
    mx = k.n("ShaderNodeValue"); mx.name = "mix"; mx.outputs[0].default_value = 0.
    q = k.n("ShaderNodeSeparateXYZ", i0=uv).outputs; img = lambda p, r: k.n("ShaderNodeTexImage", {"image": nk.kit.image(f"{ADS}/{p}.jpg"), "extension": "MIRROR"}, Vector=k.n("ShaderNodeCombineXYZ", X=k.math("ADD", k.math("MULTIPLY", k.math("SUBTRACT", q[0], .5), r[0]), .5), Y=k.math("ADD", k.math("MULTIPLY", k.math("SUBTRACT", q[1], .5), r[1]), .5))).outputs[0]
    wipe = k.ramp(k.math("SUBTRACT", k.math("MULTIPLY", mx.outputs[0], 1.2), q[0]), 0., .2); c = k.mix(wipe, img(*A), img(*B_))
    s = k.n("ShaderNodeSeparateXYZ", i0=k.n("ShaderNodeUVMap", {"uv_map": "metres"}).outputs[0]).outputs; cell = lambda v, p: k.math("ABSOLUTE", k.math("SUBTRACT", k.math("FRACT", k.math("DIVIDE", v, p)), .5))
    dot = k.ramp(k.math("MAXIMUM", cell(s[0], .03), cell(s[1], .03)), .30, .42, 1.45, .25); near = k.ramp(k.n("ShaderNodeCameraData").outputs["View Distance"], 9., 26., 1., 0.)
    amp = k.math("ADD", 1., k.math("MULTIPLY", near, k.math("SUBTRACT", dot, 1.))); seam = k.ramp(k.math("MAXIMUM", cell(s[0], .96), cell(s[1], .96)), .488, .496, 1., .72)
    pan = k.n("ShaderNodeTexWhiteNoise", Vector=k.vm("FLOOR", k.vm("SCALE", k.n("ShaderNodeUVMap", {"uv_map": "metres"}).outputs[0], scale=1 / .96))).outputs[0]
    amp = k.math("MULTIPLY", k.math("MULTIPLY", amp, seam), k.ramp(pan, 0, 1, .93, 1.05)); k.set(bs.inputs["Base Color"], (.012, .012, .013)); bs.inputs["Roughness"].default_value = .35
    k.set(bs.inputs["Emission Color"], c); k.set(bs.inputs["Emission Strength"], k.math("MULTIPLY", amp, gain)); m.cycles.emission_sampling = "FRONT"
    return m


class Screens:
    """Every big screen. mix values are set per frame; all changes repeat after 60 s."""
    def __init__(self, P, col, gain=9., extra=()):
        self.items = []; ads = json.load(open(ADS + "/ads.json"))["ads"]; names = list(ads); rng = random.Random(5); n = 0; frame = B(); used = {}
        for p0, p1, stack in SCREENS + list(extra):
            path = [np.array(q, float) for q in (p0 if p1 is None else (p0, p1))]; seg = [np.hypot(*(b - a)) for a, b in zip(path, path[1:])]; L = sum(seg)
            for z0, z1, ad in stack:
                H = z1 - z0; asp = L / H; tiles = 1
                a = ALIAS.get(ad, [ad]); c0 = (path[0] + path[-1]) / 2
                if len(a) == 1:                          # no advert twice within 110 m
                    same = [q for q in names if ads[q]["fmt"] == ads[a[0]]["fmt"]]; near = lambda q: min([np.hypot(*(c0 - p)) for p in used.get(q, [])] + [400.]); a = a if near(a[0]) > 110 else [max(same, key=lambda q: (min(near(q), 160.), -len(used.get(q, []))))]
                used.setdefault(a[0], []).append(c0); a = a if len(a) > 1 else a + [rng.choice([q for q in names if ads[q]["fmt"] == ads[a[0]]["fmt"] and q != a[0]])]
                def crop(q):                             # cover the face, repeat a ribbon picture along long bands
                    f = FIT[ads[q]["fmt"]]
                    return (asp / f, 1.) if ads[q]["fmt"] == "R" and asp > f * 1.7 else (1., f / asp) if asp > f else (asp / f, 1.)
                g = gain * rng.uniform(.75, 1.25) * (.8 if ad.startswith("tick") else 1.) * (1. if z1 - z0 > 9 else .7); nm = f"NY_Scr{n:02d}"; led(nm, (a[0], crop(a[0])), (a[1], crop(a[1])), g, None, None)
                me = bpy.data.meshes.new(nm); V, F, U, Mt = [], [], [], []; s = 0.
                for q0, q1, l in zip(path, path[1:], seg):
                    i = len(V); V += [(*q0, z0), (*q1, z0), (*q1, z1), (*q0, z1)]; F.append((i, i + 1, i + 2, i + 3)); U += [(s / L, 0), ((s + l) / L, 0), ((s + l) / L, 1), (s / L, 1)]; Mt += [(s, 0), (s + l, 0), (s + l, H), (s, H)]; s += l
                    t = (q1 - q0) / l; nn = np.array([t[1], -t[0]]); bk = lambda q, d, z: (q[0] - nn[0] * d, q[1] - nn[1] * d, z)
                    for za, zb, e in ((z0 - .14, z0, .06), (z1, z1 + .14, .06)):       # frame lips, back box
                        frame.add([bk(q0, -e, za), bk(q1, -e, za), bk(q1, -e, zb), bk(q0, -e, zb), bk(q0, .45, za), bk(q1, .45, za), bk(q1, .45, zb), bk(q0, .45, zb)], [(0, 1, 2, 3), (3, 2, 6, 7), (1, 0, 4, 5)], "NY_BoardBack")
                    frame.add([bk(q0, .03, z0), bk(q1, .03, z0), bk(q1, .03, z1), bk(q0, .03, z1), bk(q0, .6, z0), bk(q1, .6, z0), bk(q1, .6, z1), bk(q0, .6, z1)], [(0, 3, 7, 4), (2, 1, 5, 6), (5, 4, 7, 6)], "NY_BoardBack")
                me.from_pydata(V, [], F); u1, u2 = me.uv_layers.new(name="UVMap"), me.uv_layers.new(name="metres"); u1.data.foreach_set("uv", np.array(U, "f").ravel()); u2.data.foreach_set("uv", np.array(Mt, "f").ravel()); me.materials.append(bpy.data.materials[nm]); me.update()
                o = bpy.data.objects.new(nm, me); col.objects.link(o); self.items.append((nm, rng.choice((2, 3, 3, 4)), rng.random())); n += 1
        frame.obj("NY_ScrFrames", col); self.n = n

    def pose(self, t):
        for nm, k, ph in self.items:                     # k changes there and back a minute, each wipe lasts 0.7 s
            u = (t / 60. * k + ph) % 1.; T = 60. / k; w = .7 / T; v = np.clip(u / w, 0, 1) if u < .5 else 1 - np.clip((u - .5) / w, 0, 1); v = v * v * (3 - 2 * v)
            bpy.data.materials[nm].node_tree.nodes["mix"].outputs[0].default_value = float(v)


# ---------------------------------------------------------------------------------------------------------------- buildings
def route_points():
    return np.array([(0., y) for y in np.arange(-246., 232., 12.)])


def infill(shops):
    """Smaller lit boards on the free walls between shop fascias and the big screens."""
    r = random.Random(21); out = []; T = "aurelique fizzbee hushred rougeline dozent harbor kinsley prism bloom meridian ternt lumo".split(); H = "voltaro hush dozen farther okapi saltb marquis sprint nova lumow orbit".split()
    taken = [(np.linspace(a, b, 9), z[0], z[1]) for p0, p1, st in SCREENS for a, b in (zip(p0, p0[1:]) if p1 is None else ((p0, p1),)) for z in st]
    for p, q, d, n, L, dm, _ in shops:
        if dm > 62 or L < 5: continue
        u = r.uniform(.4, 2.)
        while u < L - 3.2:
            tall = r.random() < .5; w = r.uniform(2.6, 4.2) if tall else r.uniform(4., 7.); w = min(w, L - u - .3); h = w * (1.5 if tall else .667); z0 = 5.6 + r.uniform(0, 1.2); a, b = p + d * u + n * .35, p + d * (u + w) + n * .35; c = (a + b) / 2
            if r.random() < .78 and not any(z0 < z1 and z0 + h > za and np.hypot(*(P_ - c).T).min() < w / 2 + 3. for P_, za, z1 in taken):
                out.append((tuple(a), tuple(b), ((z0, z0 + h, r.choice(T if tall else H)),)))
            u += w + r.uniform(.5, 5.)
    return out


class Sight:
    """What the car can ever see: rays over a height map of the city, from the route to points on a wall."""
    def __init__(self, P, step=1.):
        self.x0, self.y0 = -180., -385.; self.H = H = np.zeros((1050, 366), "f")
        for b in P.d["buildings"]:
            for t in b["tiers"]:
                if t["z0"] > 3. or t["z1"] < 5.: continue
                r = np.array(t["ring"]); i0, j0 = np.maximum(np.floor(r.min(0) - (self.x0, self.y0)).astype(int), 0); i1, j1 = np.ceil(r.max(0) - (self.x0, self.y0)).astype(int); i1, j1 = min(i1, 365), min(j1, 1049)
                if i1 <= i0 or j1 <= j0: continue
                X, Y = np.meshgrid(np.arange(i0, i1) + self.x0 + .5, np.arange(j0, j1) + self.y0 + .5); m = inside(np.c_[X.ravel(), Y.ravel()], t["ring"]).reshape(X.shape); q = H[j0:j1, i0:i1]; q[m] = np.maximum(q[m], t["z1"])
        self.eye = np.array([(x, y) for y in np.arange(-240., 236., 14.) for x in (0., 3.)]); self.s = np.linspace(.01, .995, 260)

    def lowest(self, p, q, n):
        """Lowest height at which some part of the wall is seen, 1e9 if none."""
        L = np.hypot(*(q - p)); f = np.linspace(.08, .92, max(3, min(9, int(L / 6)))); T_ = p + np.outer(f, q - p) + n * 1.3; best = 1e9
        for c in T_:
            d = c - self.eye; ok = (self.eye - c) @ n > .02 * np.hypot(*d.T)
            if not ok.any(): continue
            e, d = self.eye[ok], d[ok]; X = e[:, None, :] + d[:, None, :] * self.s[None, :, None]; i, j = np.clip((X[..., 0] - self.x0).astype(int), 0, 365), np.clip((X[..., 1] - self.y0).astype(int), 0, 1049); D = np.hypot(*d.T)[:, None]
            h = self.H[j, i]; h = np.where((1 - self.s) * D < 1.6, 0, h); best = min(best, float((1.4 + np.maximum(h - 1.4, 0) / self.s).max(1).min()) if (h > 1.4).any() else 0.)
        return 0. if best < 1.6 else best


class Buildings:
    def __init__(self, P, col, kit, skip=()):
        self.P, self.col, self.kit = P, col, kit; B_ = P.d["buildings"]; RP = route_points(); self.stats = dict(walls=0, lod=[0, 0, 0, 0]); self.shops = []; sight = Sight(P); self.stats.update(hidden=0)
        flat = [(b["bin"], i, t, np.array(t["ring"])) for b in B_ for i, t in enumerate(b["tiers"])]
        lo = np.array([r.min(0) for *_, r in flat]); hi = np.array([r.max(0) for *_, r in flat])
        def cover(p, me):                                # height up to which a point just outside a wall is buried in other masses
            c = np.nonzero((lo[:, 0] <= p[0]) & (hi[:, 0] >= p[0]) & (lo[:, 1] <= p[1]) & (hi[:, 1] >= p[1]))[0]; z = 0.
            for i in c:
                b, k, t, r = flat[i]
                if (b, k) != me and t["z0"] < 1.5 and inside([p], r)[0]: z = max(z, t["z1"])
            return z
        for b in B_:
            if b["at"][1] < -372 or b["h"] < 4 or b["bin"][-4:] in ("5637", "0950", "8995", "0889"): continue      # booths are built by hand
            st = fa.ST[fa.style(b)]; M = fa.Mesh(); rng = np.random.default_rng(int(b["bin"][-6:])); any_ = False
            for i, t in enumerate(b["tiers"]):
                rings = [t["ring"]] + t["holes"]
                for h, r in enumerate(rings):
                    r = r if h == 0 else r
                    for p, q in zip(r, r[1:] + r[:1]):
                        p, q = np.array(p), np.array(q); L = np.hypot(*(q - p))
                        if L < .05: continue
                        d = (q - p) / L; n = np.array([d[1], -d[0]]); m = (p + q) / 2; v = RP - m; dist = np.hypot(*v.T); face = (v @ n) / dist
                        if not (face > .015).any(): continue
                        dm = dist[face > .015].min(); zc = min(cover(p + d * L * f + n * .35, (b["bin"], i)) for f in (.12, .5, .88)); z0 = max(t["z0"], zc)
                        if z0 > t["z1"] - .6: continue
                        low = sight.lowest(p, q, n)
                        if low > t["z1"]: self.stats["hidden"] += 1; continue
                        z0 = max(z0, low - 5.) if low - 5. > z0 + 4. else z0
                        lod = 0 if dm < 26 else 1 if dm < 95 else 2 if dm < 230 else 3; base = z0
                        if z0 < 1. and lod < 2 and L > 3.2 and t["z1"] > 5.5 and dm < 75:       # street level: shops
                            base = 5.2; self.shops.append((p, q, d, n, L, dm, b["bin"]))
                        fa.wall(M, p, q, base, t["z1"], st, rng, lod); any_ = True; self.stats["walls"] += 1; self.stats["lod"][lod] += 1
                        if st["kind"] == "punch" and t["z1"] - base > 12 and L > 4 and lod < 3: fa.cornice(M, p, q, t["z1"], "trim_stone", .5 if b["h"] < 90 else .3)
                        elif lod < 3: M.quads([[(*(p + n * .06), t["z1"] - .5), (*(q + n * .06), t["z1"] - .5), (*(q + n * .06), t["z1"] + .25), (*(p + n * .06), t["z1"] + .25)]], "NY_Frame")
                if any_ and t["z1"] < 70:
                    L_ = [[Vector((x, y, 0)) for x, y in clean(r)] for r in rings if len(clean(r)) > 2]; V = [(v.x, v.y, t["z1"] - .02) for l in L_ for v in l]; T = tessellate_polygon(L_)
                    M.fan(V, [f if np.cross(np.subtract(V[f[1]], V[f[0]])[:2], np.subtract(V[f[2]], V[f[0]])[:2]) > 0 else f[::-1] for f in T], "NY_Roof")
            tint = np.array(st["tint"]) * rng.uniform(.85, 1.2) ; M.build("NYB_" + b["bin"], col, dict(org=(0, 0, 0), tint=tint, trim=tint * 1.25 + .02, accent=(.1, .1, .1), bld=(rng.random(), .55, 0)))
            old = int(b["year"] or 1925) < 1960
            if any_ and old and b["h"] > 28 and abs(b["at"][0]) < 110:
                kit.part("water_tower", at=(b["at"][0], b["at"][1], b["h"] - .1), yaw=rng.uniform(0, 6))

    def streetfront(self, signs, keep):
        """Shop windows, piers, fascias and lit names along every ground-floor wall near the route. keep: intervals left to the hero stores."""
        b = B(); trades = "deli bakery books florist fashion tailor shoes records cafe eat pharmacy fashion shoes eat".split(); k = 0; glow = []
        for p, q, d, n, L, dm, bin_ in self.shops:
            yaw = math.atan2(n[0], -n[1]); u = .25
            P = lambda u_, z, o=0.: (*(p + d * u_ + n * o), z)
            while u < L - 2.4:
                w = min(R.uniform(4.6, 7.4), L - .25 - u); w = L - .25 - u if L - .25 - u - w < 2.4 else w; c = p + d * (u + w / 2)
                hero = next((h for h in keep if np.hypot(*(np.array(h[0]) - c)) < h[1] / 2 + w / 2 - .4), None)
                if hero is None:
                    self.kit.part("shopfront", at=(*c, 0.), yaw=yaw, w=round(w - .5, 1), h=3.7, trade=trades[k % len(trades)], seed=k); glow.append((c, n, w))
                    b.quad(P(u - .25, 0, .02), P(u + .25, 0, .02), P(u + .25, 5.2, .02), P(u - .25, 5.2, .02), "NY_StoneTrim"); b.quad(P(u + .25, 3.7, .0), P(u + w - .25, 3.7, .0), P(u + w - .25, 5.2, .0), P(u + .25, 5.2, .0), "NY_BoardBack")
                    cell = signs[k % len(signs)]; sw = min(w - .7, 6.); h = min(1.05, sw / 5.); z = 4.45
                    b.box((0, 0, 0), (0, 0, 0), "NY_BoardBack", 0) if False else None
                    a0, a1 = u + w / 2 - sw / 2, u + w / 2 + sw / 2
                    b.quad(P(a0, z - h / 2, .16), P(a1, z - h / 2, .16), P(a1, z + h / 2, .16), P(a0, z + h / 2, .16), "NY_ShopSign", cell)
                    for e0, e1, za, zb in ((a0, a1, z + h / 2, None), ):
                        b.quad(P(a0, za, .16), P(a1, za, .16), P(a1, za, 0.), P(a0, za, 0.), "NY_BoardBack")
                    if dm < 30 and k % 3 == 0:           # blade sign over the pavement
                        cb = signs[(k * 7 + 3) % len(signs)]; e = P(u + .3, 5.6, .1); f = P(u + .3, 5.6, 1.9); b.quad(e, f, (f[0], f[1], 6.35), (e[0], e[1], 6.35), "NY_ShopSign", cb); b.quad(*[(x + d[0] * .12, y + d[1] * .12, z_) for x, y, z_ in (f, e, (e[0], e[1], 6.35), (f[0], f[1], 6.35))], "NY_ShopSign", cb)
                else:
                    b.quad(P(u - .25, 0, .02), P(u + .1, 0, .02), P(u + .1, 5.2, .02), P(u - .25, 5.2, .02), "NY_StoneTrim")
                u += w; k += 1
            b.quad(P(max(u - .1, L - .3), 0, .02), P(L, 0, .02), P(L, 5.2, .02), P(max(u - .1, L - .3), 5.2, .02), "NY_StoneTrim")
        b.obj("NY_ShopSigns", self.col); self.n = k
        return glow


def sign_atlas():
    """Lit shop names, 6 x 14 cells, drawn once with Pillow by ny_ads' Python. Returns [(u0, v0, u1, v1)]."""
    p = ADS + "/signs.png"
    if not os.path.exists(p) or not os.path.exists(ADS + "/ads.json"):
        env = {k: v for k, v in os.environ.items() if not k.startswith("PYTHON")}; subprocess.run([os.environ.get("P992_PYTHON", "python3"), HERE + "/ny_ads.py"], check=True, env=env); subprocess.run([os.environ.get("P992_PYTHON", "python3"), HERE + "/ny_signs.py"], check=True, env=env)
    if "NY_ShopSign" not in nk.kit.LIB:
        nk.kit.LIB["NY_ShopSign"] = lambda n: nk.kit.printed(n, p, .35, emis=6.)
    return [((i + .01) / 6, 1 - (j + .97) / 14, (i + .99) / 6, 1 - (j + .03) / 14) for j in range(14) for i in range(6)]


# ---------------------------------------------------------------------------------------------------------------- things on the street
def signals(P, col):
    for j, J in CROSS.items():
        b = B(); y = J + HALF[j] + 5.2; xr, xl = P.R(y) + .7, P.L(y) - .7
        far = [x for x in (0., 3.2 if P.R(y) > 7 else 2.4) if x < xr - 2]
        for xp, xs, s in ((xr, far[::-1], 1), (xl, (-3.2,), -1)):
            b.lathe([(.24, WALK), (.24, WALK + .1), (.15, WALK + .35), (.115, 1.3), (.095, 6.3), (0, 6.36)], "TK_Galv", (xp, y, 0), 16); e = xs[-1] - .5 * s
            b.tube([(xp, y, 5.75), (xp + (e - xp) * .35, y, 6.2), (e, y, 6.36)], [.07, .055, .04], "TK_Galv", 10); b.tube([(xp, y, 6.25), (xp + (e - xp) * .45, y, 6.24)], .012, "TK_Galv", 6)
            for x in xs:
                street.head(b, (x, y, 5.32), -1, j)
            b.box((xp - .19, y - .43, 1.5), (xp + .19, y - .17, 2.25), "TK_Galv", .02); street.head(b, (xp, y - .28, 3.35), -1, j, False); street.hand(b, (xp - .15 * s, y - .05, 2.75), math.pi / 2 * s * -1, j); street.hand(b, (xp, y - .2, 2.75), 0., j)
            for f in (-1, 1):                            # green plates: the cross street on the arm, the avenue along the pole
                text(b, NAMES[j], "Oswald", (xp - 1.7 * s, y + f * .022, 5.89), .19, "NY_White", 0. if f < 0 else math.pi, 1.3); text(b, "7 AV" if s > 0 else "BROADWAY" if J > 0 else "7 AV", "Oswald", (xp + .022 * f, y + .72, 5.12), .15, "NY_White", math.pi / 2 * f, .9)
            b.box((xp - 1.7 * s - .74, y - .018, 5.84), (xp - 1.7 * s + .74, y + .018, 6.14), "NY_Green", .008); b.box((xp - .018, y + .2, 5.07), (xp + .018, y + 1.24, 5.32), "NY_Green", .008)
        b.obj(f"NY_Signals{j}", col); light("signal", (0., y - .3, 5.3), (0., y - 7, 0), (1., .03, .02), 9., (.3, .9), 130, False, 80., junction=j)


def subway(col, x, y, rot, name="42 ST - TIMES SQ"):
    """Stair to the subway: green railings, two globes, lit sign."""
    b = B(); L, w = 6.4, 1.05
    for s in (-1, 1):
        for i in range(int(L / .14) + 1):
            b.box((s * w - .009, i * .14 - .009, 0), (s * w + .009, i * .14 + .009, 1.05), "NY_Shed", 0)
        b.box((s * w - .03, 0, 1.03), (s * w + .03, L, 1.09), "NY_Shed", .01); b.box((s * w - .12, -.05, 0), (s * w + .12, L, .16), "NY_Kerb", .01)
        b.lathe([(.07, 0), (.06, .2), (.04, .3), (.035, 2.45), (.06, 2.5)], "NY_Shed", (s * w, 0, 0), 12); b.lathe([(.0, 2.48), (.13, 2.53), (.185, 2.68)], "NY_GlobeW", (s * w, 0, 0), 20); b.lathe([(.185, 2.68), (.13, 2.83), (0, 2.88)], "NY_Globe", (s * w, 0, 0), 20)
    b.box((-w, L - .03, 0), (w, L + .03, 1.09), "NY_Shed", .01); b.box((-w, .3, .004), (w, L, .012), "TK_Black", 0)
    for i in range(7):
        b.box((-w, .3 + i * .3, .012 - i * .001), (w, .36 + i * .3, .016), "NY_Yellow" if i < 2 else "NY_Kerb", 0)
    b.box((-w, -.04, 1.75), (w, .04, 2.25), "TK_Black", .01); text(b, name, "Oswald", (0, -.045, 2.06), .13, "NY_White", 0., 1.9)
    for i, c in enumerate(("NY_Red", "NY_Green", "NY_StackO", "NY_Yellow", "NY_Blue")):
        b.lathe([(.075, 0.), (0, 0.)], c, (-.5 + i * .25, -.046, 1.88), 18, "y")
    b.obj("NY_Subway", col, (x, y, WALK), rot)


def steps(col):
    """The red glass steps over the ticket booth, open to the south, true outline from OpenStreetMap."""
    b = B(); x0, x1, y0, y1 = 16.5, 31.2, -151.3, -133.6; n = 27
    for i in range(n):                                   # rises to the north
        ya, yb = y1 + (y0 - y1) * i / n, y1 + (y0 - y1) * (i + 1) / n; z = WALK + .2 + 4.7 * i / n; k = 1 - .34 * i / n; xa, xb = x0 + .2, x1 - 9. * 0 - 3.4 * (1 - i / n)
        b.add([(xa, ya, z - .175), (xb, ya, z - .175), (xb, ya, z), (xa, ya, z), (xb, yb, z), (xa, yb, z)], [(1, 0, 3, 2), (2, 3, 5, 4)], "NY_RedStep")
        for x, s in ((xa, -1), (xb, 1)):
            b.add([(x, ya, WALK), (x, yb, WALK), (x, yb, z), (x, ya, z)], [(0, 1, 2, 3) if s > 0 else (3, 2, 1, 0)], "NY_StepGlow")
    for x in (x0 + .1, x1 - .2):
        b.add([(x, y1, WALK), (x, y0, WALK), (x, y0, 6.1), (x, y1, 1.3)], [(0, 1, 2, 3), (3, 2, 1, 0)], "NY_GlassRail")
    b.box((x0, y0 - .1, WALK), (x1, y0 + 3.4, 4.6), "NY_StepSide", .02); b.box((x0 + .5, y0 - .14, 3.), (x1 - .5, y0 - .1, 4.2), "NY_Red", 0); text(b, "TICKETS  TONIGHT", "Bungee", ((x0 + x1) / 2, y0 - .16, 3.3), .6, "NY_Panel", 0., 12.)
    b.obj("NY_RedSteps", col); light("steps", ((x0 + x1) / 2, y1 + 3., 3.), ((x0 + x1) / 2, y1 + 9., .1), (1., .06, .04), 260., (12., 2.), 170, False, 160.)
    s = B()                                              # the priest's statue before his cross, on its granite plinth, and the songwriter's bronze
    s.box((22.2, -110.6, WALK), (24.8, -108.6, 1.9), "NY_StoneTrim", .04); s.box((23.1, -109.5, 1.9), (23.9, -109.1, 7.1), "NY_Stone", .03); s.box((21.9, -109.5, 5.2), (25.1, -109.1, 5.95), "NY_Stone", .03)
    s.lathe([(.34, 1.9), (.40, 2.3), (.36, 2.9), (.42, 3.4), (.36, 3.85), (.12, 3.95), (.10, 4.02), (.15, 4.12), (.15, 4.28), (.06, 4.38), (0, 4.4)], "NY_Bronze", (23.5, -109.95, 0), 20)
    s.box((18., -98., WALK), (19.4, -96.6, 1.6), "NY_StoneTrim", .04); s.lathe([(.26, 1.6), (.22, 2.4), (.34, 3.), (.10, 3.2), (.13, 3.4), (0, 3.55)], "NY_Bronze", (18.7, -97.3, 0), 18); s.obj("NY_Statues", col)


def shed(col, x, y0, y1, side):
    """Scaffolding shed over the pavement: posts, cross braces, dark green hoarding, lamps under the deck."""
    b = B(); w = 3.1; X = lambda u: x - side * u
    for y in np.arange(y0, y1 + .1, 2.9):
        for u in (0., w):
            b.tube([(X(u), y, WALK), (X(u), y, 3.2)], .045, "TK_Galv", 8); b.box((X(u) - .15, y - .15, WALK), (X(u) + .15, y + .15, WALK + .05), "NY_Steel", 0)
        b.box((min(X(0), X(w)), y - .06, 3.15), (max(X(0), X(w)), y + .06, 3.3), "TK_Galv", 0)
        if y < y1 - 1:
            b.tube([(X(w), y, 1.9), (X(w), y + 2.9, 3.1)], .022, "TK_Galv", 6); b.tube([(X(w), y, 3.1), (X(w), y + 2.9, 1.9)], .022, "TK_Galv", 6)
            c = X(w / 2); b.box((c - .06, y + .9, 3.05), (c + .06, y + 2.1, 3.12), "NY_Panel", 0)
    b.box((min(X(-.2), X(w + .1)), y0 - .2, 3.3), (max(X(-.2), X(w + .1)), y1 + .2, 3.42), "TK_Black", 0)
    for u in (w + .1,):
        b.box((X(u) - .03, y0 - .2, 3.42), (X(u) + .03, y1 + .2, 4.45), "NY_Shed", .004)
    for y in (y0 - .2, y1 + .2):
        b.box((min(X(0), X(w + .1)), y - .03, 3.42), (max(X(0), X(w + .1)), y + .03, 4.45), "NY_Shed", .004)
    b.obj("NY_Shed", col); light("shed", (X(w / 2), (y0 + y1) / 2, 3.), (X(w / 2), (y0 + y1) / 2, 0), (1., .86, .62), 110., (1.2, y1 - y0 - 1), 170, False, 90.)


def meshes():
    b = B(); b.lathe([(.62, 0), (.62, .05), (.36, .14), (.33, .2)], "TK_Rubber", seg=24)
    for i in range(6):
        b.lathe([(.325 - .008 * i, .2 + i * .42), (.317 - .008 * i, .62 + i * .42)], ("NY_StackO", "NY_StackW")[i % 2], seg=28)
    b.lathe([(.285, 2.72), (.30, 2.74), (.27, 2.74), (.26, 1.6)], "NY_StackO", seg=28); stack = b.mesh("NY_Stack")
    b = B()
    for k in range(28):
        a = 2 * math.pi * k / 28; b.tube([(.22 * math.cos(a), .22 * math.sin(a), .02), (.29 * math.cos(a), .29 * math.sin(a), .86)], .006, "NY_PoleDark", 4, False)
    for h in (.04, .3, .58, .86):
        r = .22 + .07 * h / .86; b.lathe([(r + .008, h - .01), (r + .008, h + .012), (r - .008, h + .012)], "NY_PoleDark", seg=24)
    b.lathe([(.21, .05), (.25, .68), (.12, .78), (0, .74)], "TK_Black", seg=12); basket = b.mesh("NY_Basket")
    b = B(); b.box((-.24, -.2, .28), (.24, .2, 1.12), "NY_Blue", .02); b.box((-.19, -.215, .62), (.19, -.2, 1.02), "TK_Black", .004); b.box((-.05, -.05, 0), (.05, .05, .3), "NY_Steel", .004); news = b.mesh("NY_NewsBox")
    b = B(); b.lathe([(.22, 0), (.22, .02), (.16, .05), (.035, .72), (.03, .74), (0, .74)], "NY_StackO", seg=20); b.lathe([(.125, .32), (.088, .46)], "NY_StackW", seg=20); b.lathe([(.075, .52), (.052, .6)], "NY_StackW", seg=20); b.box((-.2, -.2, 0), (.2, .2, .03), "TK_Rubber", .01); cone = b.mesh("NY_Cone")
    b = B(); b.lathe([(.17, 0), (.17, .75), (.15, .85), (.0, .92)], "TK_Galv", seg=20); bollard = b.mesh("NY_Bollard")
    b = B(); b.box((-.26, -.24, .22), (.26, .24, 1.05), "NY_Blue", .03); b.lathe([(.26, -.24), (.26, .24)], "NY_Blue", (0, 0, 1.05), 20, "y"); b.box((-.2, -.26, .95), (.2, -.24, 1.1), "NY_Steel", .005); [b.box((sx * .2 - .03, sy * .18 - .03, 0), (sx * .2 + .03, sy * .18 + .03, .24), "NY_Blue", 0) for sx in (-1, 1) for sy in (-1, 1)]; post = b.mesh("NY_PostBox")
    b = B()                                              # wall standpipe with twin caps
    b.tube([(0, 0, .5), (0, -.22, .5)], .06, "NY_Gold", 12); [b.lathe([(.075, -.30), (.075, -.2), (.06, -.18)], "NY_Red", (sx * .09, 0, .5), 14, "y") for sx in (-1, 1)]; pipe = b.mesh("NY_Standpipe")
    b = B()                                              # linked information kiosk: tall slab with a screen on both sides
    b.box((-.13, -.45, 0), (.13, .45, 2.9), "TK_Galv", .03); b.quad((.135, -.38, .9), (.135, .38, .9), (.135, .38, 2.7), (.135, -.38, 2.7), "NY_KioskA", (0, 0, 1, 1)); b.quad((-.135, .38, .9), (-.135, -.38, .9), (-.135, -.38, 2.7), (-.135, .38, 2.7), "NY_KioskA", (0, 0, 1, 1)); kiosk = b.mesh("NY_Kiosk")
    b = B()                                              # cafe table and chairs, red and steel
    b.lathe([(.3, .72), (.31, .735), (0, .74)], "NY_Red", seg=24); b.lathe([(.2, 0), (.03, .04), (.025, .72)], "NY_Red", seg=12); [(b.box((x - .19, y - .19, .43), (x + .19, y + .19, .455), "NY_Red", .01), b.box((x - .19, y + s * .18 - .01, .46), (x + .19, y + s * .18 + .01, .86), "NY_Red", .01), [b.box((x + a * .17 - .01, y + c * .17 - .01, 0), (x + a * .17 + .01, y + c * .17 + .01, .43), "NY_Red", 0) for a in (-1, 1) for c in (-1, 1)]) for x, y, s in ((.05, .6, 1), (-.05, -.6, -1))]; table = b.mesh("NY_Table")
    return dict(stack=stack, basket=basket, news=news, cone=cone, bollard=bollard, post=post, pipe=pipe, kiosk=kiosk, table=table)


STACKS = ((1.0, 24.), (6.9, -160.), (-4.3, -120.), (7.0, 70.), (5.2, 250.))


def furniture(P, col, cut):
    nk.kit.LIB.setdefault("NY_KioskA", lambda n: nk.kit.printed(n, ADS + "/lumo.jpg", .3, emis=8.)); nk.kit.LIB.setdefault("NY_Globe", lambda n: nk._G(n, (.05, .9, .25), 5., False)); nk.kit.LIB.setdefault("NY_GlobeW", lambda n: nk._G(n, (1., .92, .78), 4., False))
    nk.kit.LIB.setdefault("NY_GlassRail", lambda n: nk.kit.glass(n)); nk.kit.LIB.setdefault("NY_Bronze", lambda n: nk._P(n, (.045, .05, .038), .45, .9, grime=.8))
    K = meshes(); put = lambda k, x, y, r=0., z=WALK, **q: inst(K[k], "NY_" + k, col, (x, y, z), r, **q)
    for x, y in STACKS:
        put("stack", x, y, R.uniform(0, 6), -.01)
    for i, y in enumerate((14.5, 16.4, 18.4, 20.4)):     # taper before the steam repair in the home lane
        put("cone", -1.0 + i * .75, y, R.uniform(0, 6), 0.)
    for x, y in ((1.75, 23.), (1.8, 26.), (1.7, 29.), (-1.0, 23.6), (-1.05, 27.), (-.9, 30.), (.4, 31.)):
        put("cone", x, y, R.uniform(0, 6), 0.)
    pole = street.lamp_mesh()
    for s in (1, -1):
        y = -300. + (0 if s > 0 else 14.)
        while y < 420:
            k = P.R(y) + .55 if s > 0 else P.L(y) - .55
            if min(abs(y - J) for J in CROSS.values()) > 11:
                inst(pole, "NY_LampPole", col, (k, y, WALK), 0. if s > 0 else math.pi); light("street", (k - s * 2.65, y, 9.2), (k - s * 3.0, y, 0), (1., .93, .82), 240., (.6, .26), 150, True, 150.)
            y += 27.5
    for j, J in CROSS.items():
        for s in (-1, 1):
            for side in (-1, 1):
                y = J + s * (HALF[j] + 7.2); x = P.R(y) + .75 if side > 0 else P.L(y) - .75; put("basket", x, y)
                if R.random() < .6:
                    c = R.choice(("NY_Blue", "NY_Red", "NY_Green", "NY_White")); [put("news", x + .05, y + s * (1.2 + q * .56), math.pi / 2 * side + R.uniform(-.05, .05), slots={0: R.choice(("NY_Blue", "NY_Red", "NY_Green", "NY_White", "NY_Yellow"))}) for q in range(R.randint(2, 4))]
                for q in range(4):
                    put("bollard", x - side * .2 + 0 * q, J + s * (HALF[j] + .6 + q * 1.35), 0.) if abs(J) > 1 or True else None
    for x, y in P.d["hydrants"]:
        if abs(x) < 60 and -260 < y < 330:
            nk.kit.place("fire_hydrant", col, (x, y, WALK), R.uniform(0, 6)); [put("bollard", x + dx, y, 0., scale=(.5, .5, 1.)) for dx in (-.8, .8)]
    for x, y in ((-6.2, -112.), (9.2, -148.), (-6.4, -52.), (9.6, 40.), (-6.3, 110.), (9.4, 128.)):
        put("post" if R.random() < .4 else "kiosk", x, y, math.pi / 2 if R.random() < .5 else 0.)
    for x, y in ((-10.1, -118.), (-10.6, -20.), (18.8, 100.), (-16., 20.), (17.2, -190.)):
        put("pipe", x, y, math.pi / 2 if x < 0 else -math.pi / 2)
    for x, y in ((14.6, -121.), (20.8, -127.), (13.3, -99.), (11.2, -106.), (9.6, -20.), (13.5, 20.), (-10., 22.), (-9.5, 34.), (-15.5, 96.), (-20., 104.), (-18., 118.), (-24., 132.), (-16.4, 130.), (25., -120.), (29., -100.)):
        put("table", x, y, R.uniform(0, 6))
    street.cart(col, (9.3, -121., WALK), "HOT PRETZELS", "PRETZELS  NUTS  COCOA"); street.cart(col, (-7.0, -78.5 + 14, WALK), "GYRO KING CART", "LAMB  CHICKEN  RICE", math.pi); street.cart(col, (10.2, 62., WALK), "FALAFEL", "FALAFEL  RICE  LEMONADE"); street.cart(col, (-6.9, 145., WALK), "SWEET NUTS", "ALMONDS  CASHEWS", math.pi)
    for x, y in ((-6.0, -94.), (9.8, -52.), (-6.4, 52.), (9.6, 96.), (-6.2, -140.), (14.2, -205.)):
        for q in range(R.randint(3, 7)):
            nk.kit.place("trashbag", col, (x + R.uniform(-.25, .35), y + q * .5, WALK), R.uniform(0, 6), scale=R.uniform(.9, 1.3))
        nk.kit.place("cardboard_box_01", col, (x + .1, y - .7, WALK), R.uniform(0, 3), scale=1.2)
    b = B()                                              # pavement gratings and basin grates
    for y in np.arange(-240., 330., 31.):
        for s, k in ((1, P.R), (-1, P.L)):
            x = k(y) + s * 1.1 - (0 if s > 0 else 1.2)
            for i in range(26):
                b.box((x, y + i * .1, WALK), (x + 1.2, y + i * .1 + .025, WALK + .012), "TK_Iron", 0)
            b.box((x - .05, y - .05, WALK), (x + 1.25, y + 2.65, WALK + .006), "TK_Black", 0); [b.box((k(y) - s * .27 - .24, y + 8 + i * .1, .0), (k(y) - s * .27 + .24, y + 8.06 + i * .1, .012), "TK_Iron", 0) for i in range(9)]
    b.obj("NY_Grates", col)
    for q in P.d["subway"]:
        if abs(q[0]) < 45 and -330 < q[1] < 330 and (q[0], q[1]) != (0, 0):
            subway(col, q[0], q[1], 0. if q[1] > 100 else math.pi, "49 ST" if q[1] < -230 else "42 ST - TIMES SQ")
    steps(col); shed(col, 17.5, 100., 131., 1); shed(col, -10.6, -218., -203., -1)
    c = B(); c.box((-15.2, 128.3, WALK), (-10.8, 139.6, 4.6), "NY_Steel", .04)        # recruiting booth on its island, with a flag of lights left plain
    [c.quad((x, y0, .9), (x, y1, .9), (x, y1, 4.2), (x, y0, 4.2), "NY_Panel") for x in (-10.78,) for y0, y1 in ((129., 133.4), (134.2, 139.))]; c.obj("NY_Booth", col)
    c = B(); c.tube([(-18., 217., 110.), (-18., 217., 136.)], .35, "TK_Galv", 12); c.lathe([(0, 126.)] + [(3.0 * math.sin(a), 129. - 3.0 * math.cos(a)) for a in np.linspace(.12, 3.02, 22)] + [(0, 132.)], "NY_Ball", (-18., 217., 0), 28, smooth=False); c.obj("NY_TimeBall", col)
    text_ = B(); text(text_, "2027", "Bungee", (-17.8, 206.2, 110.6), 4.2, "NY_Letter", 0., 10.5); text_.obj("NY_Year", col)


def build(P, col, cut=True, stores_at=()):
    signs = sign_atlas(); kit = W.Kit("ny", seed=1912, route=[[0, y, 0] for y in range(-240, 232, 12)])
    ground(P, col, cut); markings(P, col, cut); signals(P, col); furniture(P, col, cut)
    if cut:
        ramps(col)
    bl = Buildings(P, col, kit); S = Screens(P, col, extra=infill(bl.shops)); glow = bl.streetfront(signs, stores_at); kit.build(col)
    for i, (c, n, w) in enumerate(glow):                 # shop light on the pavement
        if abs(c[0]) < 40:
            light("shop", (*(c + n * .25), 3.2), (*(c + n * 2.6), 0.), ((1., .80, .55), (1., .92, .80), (.90, .95, 1.))[i % 3], 42., (w * .8, .8), 160, False, 75.)
    return S, bl
