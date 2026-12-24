"""Engine-lid cover behind the rear window: recessed vents with slats and honeycomb, ribbed lamp, latches, rear well mesh.

Positions solved from direct_back (rows and columns) with the side profile of direct_side; details from _AKOS5487.
"""
import math

from mathutils import Vector

import details_util as u

PROFILE = [(-.325, 1.0045), (-.400, .9810), (-.500, .9465), (-.600, .9080), (-.690, .8680), (-.760, .8320)]
HALF = .468
BOW = .70      # vents and slats bow forward towards the sides, which reads level from behind


def smooth(a, b, x):
    t = max(0., min(1., (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


def interp(P, y):
    """Monotone-ish cubic through the (y, z) profile, y descending."""
    P = sorted(P)
    y = max(P[0][0], min(P[-1][0], y))
    i = max(0, min(len(P) - 2, next((k for k in range(len(P) - 1) if y <= P[k + 1][0]), 0)))
    m = lambda k: (P[min(k + 1, len(P) - 1)][1] - P[max(k - 1, 0)][1]) / (P[min(k + 1, len(P) - 1)][0] - P[max(k - 1, 0)][0])
    h = P[i + 1][0] - P[i][0]
    t = (y - P[i][0]) / h
    return (P[i][1] * (2*t**3 - 3*t*t + 1) + h * m(i) * (t**3 - 2*t*t + t) + P[i + 1][1] * (3*t*t - 2*t**3) + h * m(i + 1) * (t**3 - t*t))


class Panel:
    def __init__(self, itf):
        g = itf.get("engine_panel", {}) if isinstance(itf.get("engine_panel"), dict) else {}
        self.P = [tuple(p) for p in g.get("profile", PROFILE)]
        self.half = g.get("half_width", HALF)
        self.crown, self.sweep = g.get("crown", .33), g.get("sweep", .0)

    def base(self, x, y):
        return interp(self.P, y - self.sweep * x * x) - self.crown * x * x - 1.2 * max(0, abs(x) - .40) ** 2

    def recess(self, x, y):
        a = abs(x)
        return .0155 * smooth(.066, .074, a) * (1 - smooth(.272, .288, a)) * (1 - smooth(-.432, -.402, y - BOW * x * x))

    def pt(self, x, y, h=0., floor=True):
        z = lambda a, b: self.base(a, b) - (self.recess(a, b) if floor else 0)
        e = .0015
        n = Vector((-(z(x + e, y) - z(x - e, y)) / (2 * e), -(z(x, y + e) - z(x, y - e)) / (2 * e), 1)).normalized()
        return Vector((x, y, z(x, y))) + n * h, n


def spaced(lo, hi, step, extra=()):
    n = max(2, round((hi - lo) / step))
    s = sorted([lo + (hi - lo) * i / n for i in range(n + 1)] + [e for e in extra if lo < e < hi])
    return [v for i, v in enumerate(s) if i == 0 or v - s[i - 1] > 1e-4]


def honeycomb(f, w, h, pitch, wire, depth):
    """Real hexagonal grid: f(a, b, d) maps the flat sheet to space. Returns one closed-looking lattice."""
    V, F = [], []
    R = pitch / math.sqrt(3)
    rows, cols = int(h / (1.5 * R)) + 2, int(w / pitch) + 2
    for r in range(rows):
        for c in range(cols):
            cx = -w / 2 + (c + .5 * (r % 2)) * pitch
            cy = -h / 2 + r * 1.5 * R
            if abs(cx) > w / 2 or abs(cy) > h / 2:
                continue
            s = len(V)
            for rad, d in ((R, 0), (R - wire, 0), (R - wire * .9, -depth)):
                for k in range(6):
                    a = math.radians(60 * k + 30)
                    V.append(f(max(-w/2, min(w/2, cx + rad * math.cos(a))), max(-h/2, min(h/2, cy + rad * math.sin(a))), d))
            for ring in (0, 1):
                for k in range(6):
                    j = (k + 1) % 6
                    F.append((s + ring * 6 + k, s + ring * 6 + j, s + ring * 6 + 6 + j, s + ring * 6 + 6 + k))
    return V, F


def engine_grille(ctx, skin, itf):
    out, S = {}, Panel(itf)

    def put(k, V, F, mat, smooth_=40):
        n = f"P992_Details_{k}"
        a, b, c = (V[i] for i in F[len(F) // 2][:3])
        out[n] = u.add(ctx, n, V, F, mat, smooth=smooth_)
        return out[n]
    # cover panel with thickness lip all round
    xs = spaced(-S.half, S.half, .012, [s * v for s in (-1, 1) for v in (.066, .068, .070, .072, .074, .272, .276, .280, .284, .288)])
    y0, y1 = S.P[-1][0], S.P[0][0]
    y0, y1 = min(y0, y1), max(y0, y1)
    ys = spaced(y0, y1, .010, (-.402, -.407, -.412, -.417, -.422, -.427, -.432))
    V = [S.pt(x, y)[0] for y in ys for x in xs]
    nx = len(xs)
    F = [(j * nx + i, j * nx + i + 1, (j + 1) * nx + i + 1, (j + 1) * nx + i) for j in range(len(ys) - 1) for i in range(nx - 1)]
    ob = put("EnginePanel", V, F, "PlasticBlack", 180)
    m = ob.modifiers.new("t", "SOLIDIFY")
    m.thickness, m.offset = .003, -1
    # honeycomb openings: dark backing plus lattice, sunk into each recess
    for s, side in ((-1, "L"), (1, "R")):
        xc, w, yc, h = s * .1770, .196, -.5500, .066

        def f(a, b, d, xc=xc, yc=yc):
            return S.pt(xc + a, yc + b + BOW * (xc + a) ** 2, .0012 + d * .3)[0]
        n = 24
        B = [f(-w/2 + w * i / n, -h/2 + h * j / 4, -.002) for j in range(5) for i in range(n + 1)]
        put(f"VentBack_{side}", B, [(j*(n+1)+i, j*(n+1)+i+1, (j+1)*(n+1)+i+1, (j+1)*(n+1)+i) for j in range(4) for i in range(n)], "UnderbodyBlack", 180)
        V, F = honeycomb(f, w, h, .0088, .0011, .004)
        put(f"VentMesh_{side}", V, F, "MeshGrille", 30)
        # raised frame round the mesh
        O = u.rounded_rect(w + .006, h + .006, .008, 6)
        rings = []
        for ins, lift in ((0, -.001), (0, .0022), (.0008, .0030), (.0030, .0030), (.0037, .0022), (.0037, -.001)):
            k = [(x * (1 - 2 * ins / (w + .006)), y * (1 - 2 * ins / (h + .006))) for x, y in O]
            rings.append([S.pt(xc + x, yc + y + BOW * (xc + x) ** 2, lift)[0] for x, y in k])
        V, F = u.loft(rings)
        put(f"VentFrame_{side}", V, F, "PlasticBlack", 50)
    # slats
    for i, x in enumerate((-.2190, -.1410, .1410, .2190)):
        path, N, P = [], [], []
        for k in range(41):
            t = k / 40
            y = -.450 + BOW * x * x - .300 * t
            p, _ = S.pt(x, y, 0, False)
            n = S.pt(x, y, 0, False)[1]
            hh = .0062 * min(1, (min(t, 1 - t) / .035) ** .5 if 0 < t < 1 else 0)
            path.append(p)
            N.append(n)
            w = .0033
            P.append([(-w * 1.25, -.018), (w * 1.25, -.018), (w, hh - .0030), (w * .80, hh - .0010), (w * .35, hh), (-w * .35, hh), (-w * .80, hh - .0010), (-w, hh - .0030)])
        V, F = u.sweep(P, path, N)
        put(f"Slat_{i}", V, F, "PlasticBlack", 50)
    # lamp housing with two ribbed clear bulges over bright reflectors
    def tub(half, ya, yb, r, prof, close):
        O = [(x, (ya + yb) / 2 + y) for x, y in u.rounded_rect(2 * half, abs(yb - ya), r, 10)]
        n, cx, cy = len(O), 0, (ya + yb) / 2
        rings = []
        for ins, lift in prof:
            rings.append([S.pt(x * (1 - ins / half), cy + (y - cy) * (1 - 2 * ins / abs(yb - ya)), lift, False)[0] for x, y in O])
        return u.loft(rings, caps=(False, close))
    V, F = tub(.0640, -.378, -.752, .014, [(-.004, -.004), (0, .0045), (.0012, .0070), (.0035, .0082), (.0100, .0082), (.0125, .0074), (.0135, .0055), (.0135, -.006)], True)
    put("LampHousing", V, F, "PlasticBlack", 60)
    for s, side in ((-1, "L"), (1, "R")):
        for nm, wd, ht, mat, rib in (("Reflector", .0135, .0035, "ExhaustTip", 0.), ("Lens", .0195, .0125, "GlassLamp", .0007)):
            path, N, P = [], [], []
            for k in range(49):
                t = k / 48
                y = -.3960 - .2850 * t
                p, n = S.pt(s * .0252, y, 0, False)
                e = min(1, min(t, 1 - t) / .06)
                e = math.sqrt(max(0, 1 - (1 - e) ** 2))
                path.append(p)
                N.append(n)
                sec = [(-wd, -.004), (wd, -.004)]
                for j in range(49):
                    a = math.pi * j / 48
                    r = 1 + rib / ht * math.cos(16 * a)
                    sec.append((wd * math.cos(a) * (1 if rib == 0 else (1 + (r - 1) * .4)), .001 + ht * e * math.sin(a) ** .8 * r))
                P.append(sec)
            V, F = u.sweep(P, path, N)
            put(f"Lamp{nm}_{side}", V, F, mat, 50)
        # latch: ribbed red pull with its hatch line
        path, N, P = [], [], []
        for k in range(21):
            t = k / 20
            y = -.428 - .104 * t
            p, n = S.pt(s * .402, y, 0, False)
            path.append(p)
            N.append(n)
            hh = .0030 + .0035 * smooth(0, .3, t) * (1 - smooth(.7, 1, t)) + .003 * smooth(.45, .30, t)
            w = .0085
            P.append([(-w, -.003), (w, -.003), (w, hh - .0022), (w * .86, hh - .0009), (w * .5, hh), (-w * .5, hh), (-w * .86, hh - .0009), (-w, hh - .0022)])
        V, F = u.sweep(P, path, N)
        put(f"Latch_{side}", V, F, "LampRedOff", 30)
        O = [(s * .392 + x, -.560 + y) for x, y in u.resample(u.rounded_rect(.118, .190, .012, 8), .006)]
        rings = [[S.pt(s * .392 + (x - s * .392) * k, -.560 + (y + .560) * k, .0009, False)[0] for x, y in O] for k in (1, 1 - .0022 / .06)]
        V, F = u.loft(rings)
        put(f"HatchLine_{side}", V, F, "UnderbodyBlack", 180)
    # honeycomb closing the well between the cover and the ducktail
    W, H = .86, .070

    def well(a, b, d):
        y = y0 - .004 - .016 * (b / H + .5) + .10 * a * a
        z = S.base(a, y0 + S.sweep * a * a) - .012 + (b + H / 2) * .72 - .042
        return Vector((a, y - d * .8, z))
    if itf.get("engine_panel_well", True):
        V, F = honeycomb(well, W, H, .0125, .0012, .006)
        put("WellMesh", V, F, "MeshGrille", 30)
        n = 40
        B = [well(-W/2 + W * i / n, -H/2 + H * j / 2, -.012) for j in range(3) for i in range(n + 1)]
        put("WellBack", B, [(j*(n+1)+i, j*(n+1)+i+1, (j+1)*(n+1)+i+1, (j+1)*(n+1)+i) for j in range(2) for i in range(n)], "UnderbodyBlack", 180)
    return out
