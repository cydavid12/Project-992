"""Engine-lid cover behind the rear window: recessed vents with slats and honeycomb, ribbed lamp, latches, rear well mesh.

Positions solved from direct_back (rows and columns) with the side profile of direct_side; details from _AKOS5487.
"""
import json
import math
import os
import bpy

from mathutils import Vector

import details_util as u

BOW = .36      # vents and slats bow forward towards the sides, which reads level from behind
# opening edges (x, y, z), used when body_data.json is not available; same curves as the body part
FRONT = [(0, -.3445, .9983), (.0984, -.3428, .9994), (.1968, -.3376, 1.0021), (.2953, -.3285, 1.0048), (.3612, -.3195, 1.0046),
         (.4264, -.3071, 1.0000), (.4865, -.2902, .9872)]
REAR = [(0, -.7141, .8772), (.1070, -.7135, .8762), (.2138, -.7084, .8739), (.2937, -.6962, .8724), (.3470, -.6807, .8722),
        (.4004, -.6567, .8733), (.4542, -.6214, .8760), (.4730, -.5912, .8819)]
SIDE = [(-.2867, .4932), (-.3482, .4871), (-.4095, .4813), (-.4705, .4766), (-.5310, .4736), (-.5912, .4730)]


def smooth(a, b, x):
    t = max(0., min(1., (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


def lerp(xs, ys, x):
    x = max(xs[0], min(xs[-1], x))
    i = next((k for k in range(len(xs) - 1) if x <= xs[k + 1]), len(xs) - 2)
    return ys[i] + (ys[i + 1] - ys[i]) * (x - xs[i]) / (xs[i + 1] - xs[i])


class Panel:
    """Cover surface spanned between the two edges of the body opening, flush in front and dipping behind the lid lip."""

    def __init__(self, itf):
        front, rear, side = FRONT, REAR, SIDE
        try:
            with open(os.path.join(u.HERE, "body_data.json")) as f:
                c = json.load(f)["curves"]
            front, rear = (sorted((abs(p[0]), p[1], p[2]) for p in c[k] if p[0] > -1e-6) for k in ("rgbot", "coverrear"))
            side = sorted((-p[1], p[0]) for p in c["rgside"] if p[1] < -.25)
            side = [(-y, x) for y, x in side]
        except (OSError, ValueError, KeyError, IndexError):
            pass
        self.f, self.r = ([[p[i] for p in e] for i in range(3)] for e in (front, rear))
        self.sy, self.sx = [-p[0] for p in side], [p[1] for p in side]
        self.half = self.r[0][-1]

    def edge(self, e, x):
        return lerp(e[0], e[1], abs(x)), lerp(e[0], e[2], abs(x))

    def side(self, y):
        return lerp(self.sy, self.sx, -y)

    def base(self, x, y):
        (yf, zf), (yr, zr) = self.edge(self.f, x), self.edge(self.r, x)
        t = (y - yf) / (yr - yf)
        return zf + (zr - zf) * t + .012 * t * (1 - t) - .0012 - .030 * smooth(.74, 1.02, t) * (1 - smooth(.37, .46, abs(x)))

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
    # cover panel, 3.5 mm gap to the body opening
    us = sorted(set([round(-1 + 2 * i / 84, 5) for i in range(85)] + [round(q * v / S.half, 5) for q in (-1, 1) for v in
                    (.066, .068, .070, .072, .074, .272, .276, .280, .284, .288)]))
    ts = sorted(set([i / 44 for i in range(45)] + [.150, .165, .180, .195, .210, .225]))
    V = []
    for t in ts:
        for w in us:
            x = w * (S.half - .0035)
            for _ in range(3):      # x limit depends on y through the slanted side edge
                y = S.edge(S.f, x)[0] * (1 - t) + S.edge(S.r, x)[0] * t + .0035 * (2 * t - 1)
                x = w * (S.side(y) - .0035)
            V.append(S.pt(x, y)[0])
    nx = len(us)
    F = [(j * nx + i, j * nx + i + 1, (j + 1) * nx + i + 1, (j + 1) * nx + i)[::-1] for j in range(len(ts) - 1) for i in range(nx - 1)]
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
            y = -.450 + BOW * x * x - .248 * t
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
    V, F = tub(.0640, -.372, -.692, .014, [(-.004, -.004), (0, .0045), (.0012, .0070), (.0035, .0082), (.0100, .0082), (.0125, .0074), (.0135, .0055), (.0135, -.006)], True)
    put("LampHousing", V, F, "PlasticBlack", 60)
    for s, side in ((-1, "L"), (1, "R")):
        for nm, wd, ht, mat, rib in (("Reflector", .0135, .0035, "ExhaustTip", 0.), ("Lens", .0195, .0125, "GlassLamp", .0007)):
            path, N, P = [], [], []
            for k in range(49):
                t = k / 48
                y = -.3890 - .2560 * t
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
            y = -.452 - .104 * t
            p, n = S.pt(s * .402, y, 0, False)
            path.append(p)
            N.append(n)
            hh = .0030 + .0035 * smooth(0, .3, t) * (1 - smooth(.7, 1, t)) + .003 * smooth(.45, .30, t)
            w = .0085
            P.append([(-w, -.003), (w, -.003), (w, hh - .0022), (w * .86, hh - .0009), (w * .5, hh), (-w * .5, hh), (-w * .86, hh - .0009), (-w, hh - .0022)])
        V, F = u.sweep(P, path, N)
        red = bpy.data.materials.get("P992_LatchRed") or bpy.data.materials.new("P992_LatchRed")      # moulded plastic pull, not a lamp
        red.use_nodes = True
        p = red.node_tree.nodes["Principled BSDF"]
        p.inputs["Base Color"].default_value, p.inputs["Roughness"].default_value = (.42, .012, .014, 1), .42
        ob = put(f"Latch_{side}", V, F, "PlasticBlack", 30)
        ob.data.materials[0] = red
        O = [(s * .392 + x, -.560 + y) for x, y in u.resample(u.rounded_rect(.118, .165, .012, 8), .006)]
        rings = [[S.pt(s * .392 + (x - s * .392) * k, -.560 + (y + .560) * k, .0009, False)[0] for x, y in O] for k in (1, 1 - .0022 / .06)]
        V, F = u.loft(rings)
        put(f"HatchLine_{side}", V, F, "UnderbodyBlack", 180)
    # honeycomb closing the well between the cover and the ducktail
    W, H = .90, .040

    def well(a, b, d):
        y, z = S.edge(S.r, a)
        return Vector((a, y + .011 + d * .9, z - .0225 + b))
    if itf.get("engine_panel_well", True):
        V, F = honeycomb(well, W, H, .0125, .0012, .006)
        put("WellMesh", V, F, "MeshGrille", 30)
        n = 40
        B = [well(-W/2 + W * i / n, -H/2 + H * j / 2, -.009) for j in range(3) for i in range(n + 1)]
        put("WellBack", B, [(j*(n+1)+i, j*(n+1)+i+1, (j+1)*(n+1)+i+1, (j+1)*(n+1)+i) for j in range(2) for i in range(n)], "UnderbodyBlack", 180)
    return out
