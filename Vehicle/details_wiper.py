"""Front wipers: aero blades parked on the screen base, arms, pivots with articulation empties, washer jets."""
import math

from mathutils import Matrix, Vector

import details_util as u

# The production GT3 RS has no rear wiper (see direct_back); none is modelled unless the interface asks for it.
BLADES = (("R", .040, .075, .600), ("L", -.580, -.545, -.030))      # name, pivot x, blade x from..to (tips to +X)


def screen(skin, x, y):
    p, n = skin.ray((x, y, 2.0), (0, 0, -1))
    if p is None or p.z < .78 or n.z < .5:
        base = 2.125 - .28 * x * x
        n = Vector((x * .35, .46, .89)).normalized()
        return Vector((x, y, .862 + (base - y) * .50)), n
    return p, n


def wipers(ctx, skin, itf):
    g = u.Skin(ctx, skip=("seal", "cavity", "inner", "hood", "lid", "cowl", "frunk"))
    skin = g if g.tree else skin
    out = {}
    w = itf.get("wiper", {}) if isinstance(itf.get("wiper"), dict) else {}
    y0, curve = w.get("base_y", 2.125), w.get("base_curve", .28)     # parked blade line y = y0 - curve x^2
    line = lambda x, dy=0: screen(skin, x, y0 - curve * x * x + dy)
    for side, px, xa, xb in BLADES:
        K = 60
        pts, nrm = [], []
        for k in range(K + 1):
            p, n = line(xa + (xb - xa) * k / K)
            pts.append(p)
            nrm.append(n)
        for _ in range(8):  # a sprung blade is smoother than the panel below it
            pts = [pts[0]] + [(pts[i - 1] + pts[i] * 2 + pts[i + 1]) / 4 for i in range(1, K)] + [pts[-1]]
            nrm = [nrm[0]] + [((nrm[i - 1] + nrm[i] * 2 + nrm[i + 1]) / 4).normalized() for i in range(1, K)] + [nrm[-1]]
        # park frame: Z = screen normal at the pivot. Rotating the empty about local Z sweeps arm and blade.
        pp, pn = line(px, .030)
        M = u.frame(pp, (1, 0, 0), Vector((0, 1, -.5)))
        piv = u.empty(ctx, f"P992_Details_WiperPivot_{side}", M)
        out[piv.name] = piv
        I = M.inverted()
        L = lambda VF: ([I @ v for v in VF[0]], VF[1])

        def put(name, VF, mat, smooth=40):
            nn = f"P992_Details_Wiper{name}_{side}"
            V, F = L(VF)
            out[nn] = u.add(ctx, nn, V, F, mat, parent=piv, smooth=smooth)
        up = lambda h: [p + n * h for p, n in zip(pts, nrm)]
        # rubber: root bead, neck and lip; spoiler: asymmetric fin with a rounded top; end caps
        rub = [(-.0003, 0), (.0003, 0), (.0006, .004), (.0030, .0046), (.0030, .0072), (-.0030, .0072), (-.0030, .0046), (-.0006, .004)]
        put("Rubber", u.sweep(rub, pts, nrm), "Rubber")
        prof = []
        for k in range(K + 1):
            t = k / K
            e = min(1, min(t, 1 - t) / .05) ** .5
            h = .0060 + .0085 * e
            prof.append([(-.0062, .0055), (.0068, .0055), (.0075, .0064), (.0070, .0074), (.0032, .0090), (.0002, .0055 + h * .72),
                         (-.0020, .0055 + h), (-.0031, .0055 + h), (-.0038, .0052 + h), (-.0040, .0100), (-.0062, .0078), (-.0068, .0066)])
        put("Blade", u.sweep(prof, pts, nrm), "PlasticBlack", 40)
        for tag, sl in (("CapA", slice(0, 3)), ("CapB", slice(-3, None))):
            put(tag, u.sweep([(x * 1.18, .0048 + (y - .0048) * 1.10) for x, y in prof[2]], up(-.0002)[sl], nrm[sl]), "TrimBlack")
        # arm: domed pivot head, tapered pressed beam, hook onto the blade adaptor
        mid = int(K * .50)
        side_v = Vector((0, 1, -.45)).normalized()
        a = pp + pn * .016
        b = pts[mid] + nrm[mid] * .0215
        path, prf, N = [], [], []
        for k in range(29):
            t = k / 28
            c = a.lerp(b, t) + pn * (.006 * math.sin(math.pi * t)) + side_v * (.012 * (1 - t) ** 2 * t * 4)
            path.append(c)
            N.append(pn.lerp(nrm[mid], t).normalized())
            hw, hh = .0098 - .0052 * t ** .8, .0050 - .0018 * t
            prf.append([(-hw, -hh), (hw, -hh), (hw * 1.02, -hh * .5), (hw * .98, hh * .35), (hw * .72, hh * .85), (hw * .3, hh), (-hw * .3, hh),
                        (-hw * .72, hh * .85), (-hw * .98, hh * .35), (-hw * 1.02, -hh * .5)])
        put("Arm", u.sweep(prf, path, N), "TrimBlack", 45)
        i0, i1 = mid - 3, mid + 3
        put("Adaptor", u.sweep([(-.0078, .008), (.0078, .008), (.0084, .010), (.0080, .0200), (.0060, .0228), (-.0060, .0228), (-.0080, .0200),
                                (-.0084, .010)], pts[i0:i1 + 1], nrm[i0:i1 + 1]), "TrimBlack")
        V, F = u.lathe([(.0150, -.030), (.0150, .0120), (.0146, .0150), (.0132, .0172), (.0100, .0186), (.0062, .0190), (.0060, .0182), (.0030, .0180), (.0001, .0180)], 64)
        nn = f"P992_Details_WiperHead_{side}"
        out[nn] = u.add(ctx, nn, V, F, "TrimBlack", parent=piv, smooth=40)
    # washer jets on the cowl
    for i, x in enumerate((-.30, .30)):
        p, n = line(x, .042)
        V, F = [], []
        O = [Vector((a, b, 0)) for a, b in u.rounded_rect(.020, .012, .004, 6)]
        rings = [[Vector((v.x * k, v.y * k - dy, h)) for v in O] for k, dy, h in ((1.1, 0, -.004), (1, 0, .003), (.92, -.0008, .0052), (.70, -.0016, .0064), (.35, -.002, .0068))]
        V, F = u.loft(rings, caps=(False, True))
        M = u.frame(p, (1, 0, 0), Vector((0, 1, -.5)))
        nn = f"P992_Details_WasherJet_{i}"
        out[nn] = u.add(ctx, nn, [M @ v for v in V], F, "PlasticBlack")
    return out
