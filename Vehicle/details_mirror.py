"""Door mirrors: carbon upper cap, painted lower shell, indicator strip, bezel, dished glass, stalk.

Built for the right side in (outward o, forward y, up z) and reflected for the left, which has no text.
Rim outline measured in direct_back, side profile in direct_side.
"""
import math

import bmesh
import bpy
from mathutils import Vector

import details_util as u

# rim outline seen from behind, counter-clockwise from the inner upper corner (o, z)
RIM = [(.846, .9775), (.829, .966), (.8215, .936), (.8215, .905), (.8255, .876), (.835, .853), (.856, .8405), (.905, .8405), (.968, .8520),
       (1.001, .8780), (1.0125, .9120), (1.0090, .9360), (.991, .9530), (.935, .9675), (.884, .9760)]
Y_REAR, Y_CAP, DEPTH = 1.4320, 1.4475, .2245
SEAM = .8990


def rim(n=120):
    """Arc-length resampled closed spline through RIM."""
    P = [Vector(p) for p in RIM]
    m, D = len(P), []
    for i in range(m):
        p0, p1, p2, p3 = P[i - 1], P[i], P[(i + 1) % m], P[(i + 2) % m]
        L = (p2 - p1).length
        t1 = ((p1 - p0) / (p1 - p0).length ** .5 / ((p1 - p0).length ** .5 + L ** .5) * L ** .5 + (p2 - p1) / L ** .5 / ((p1 - p0).length ** .5 + L ** .5) * (p1 - p0).length ** .5) * L ** .5
        q = (p3 - p2).length ** .5
        t2 = ((p2 - p1) / L ** .5 / (L ** .5 + q) * q + (p3 - p2) / q / (L ** .5 + q) * L ** .5) * L ** .5
        for k in range(40):
            t = k / 40
            D.append(p1 * (2*t**3 - 3*t*t + 1) + t1 * (t**3 - 2*t*t + t) + p2 * (3*t*t - 2*t**3) + t2 * (t**3 - t*t))
    for _ in range(12):  # even out curvature so reflections run clean
        D = [(D[i - 1] + D[i] * 2 + D[(i + 1) % len(D)]) / 4 for i in range(len(D))]
    acc = [0]
    for i in range(len(D)):
        acc.append(acc[-1] + (D[(i + 1) % len(D)] - D[i]).length)
    out, j = [], 0
    for k in range(n):
        s = acc[-1] * k / n
        while acc[j + 1] < s:
            j += 1
        out.append(D[j].lerp(D[(j + 1) % len(D)], (s - acc[j]) / (acc[j + 1] - acc[j])))
    return out


def inset(ring, d):
    n = len(ring)
    out = []
    for i in range(n):
        t = (ring[(i + 1) % n] - ring[i - 1]).normalized()
        out.append(ring[i] + Vector((-t.y, t.x)) * d)      # interior is left of a CCW path
    return out


def housing(ctx, name, S):
    """Shell from the rim forward to a soft nose; returns bmesh in final coordinates."""
    R = rim()
    if sum(a.x * b.y - a.y * b.x for a, b in zip(R, R[1:] + R[:1])) < 0:
        R.reverse()
    zt, zb = max(p.y for p in R), min(p.y for p in R)
    oi, oo = min(p.x for p in R), max(p.x for p in R)
    rings, K = [], 56
    for k in range(K):
        w = math.sin(math.pi / 2 * k / (K - 1) * .985)       # denser towards the nose
        c = math.sqrt(max(0, 1 - w * w))
        top, bot = .8955 + (zt - .8955) * c ** .80, .8790 - (.8790 - zb) * c ** .52
        inn, out = .8540 - (.8540 - oi) * c ** .62, .9150 + (oo - .9150) * c ** .92
        ring = []
        for p in R:
            a, b = (p.x - oi) / (oo - oi), (p.y - zb) / (zt - zb)
            # the front leans back towards the tip in plan and the nose sits lower outboard
            o = inn + (out - inn) * a
            y = Y_CAP + (DEPTH * w) * (1 - .10 * max(0, (o - .86) / .15) ** 2)
            ring.append(S(o, y, bot + (top - bot) * b))
        rings.append(ring)
    V, F = u.loft(rings, caps=(False, True))
    return R, V, F


def cut(bm, co, no, keep_positive):
    r = bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=co, plane_no=no,
                               clear_outer=not keep_positive, clear_inner=keep_positive, dist=1e-6)
    return r


def piece(V, F, planes):
    bm = bmesh.new()
    vs = [bm.verts.new(v) for v in V]
    for f in F:
        bm.faces.new([vs[i] for i in f])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if sum((f.calc_center_median() - Vector((math.copysign(.915, V[0].x), 1.55, .905))).dot(f.normal) for f in bm.faces) < 0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
    for co, no, keep in planes:
        cut(bm, co, no, keep)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=2e-5)
    return bm


def shell(ctx, name, bm, mat, thick=.0022, offset=0.):
    """Give an open panel thickness inwards and a small rolled edge."""
    me = bpy.data.meshes.new(name)
    if offset:
        bm.normal_update()
        for v, n in [(v, v.normal.copy()) for v in bm.verts]:
            v.co += n * offset
    bm.to_mesh(me)
    bm.free()
    ob = u.add_mesh(ctx, name, me, mat, smooth=50)
    if thick:
        m = ob.modifiers.new("thickness", "SOLIDIFY")
        m.thickness, m.offset, m.use_even_offset = thick, -1, True
        b = ob.modifiers.new("edge", "BEVEL")
        b.width, b.segments, b.limit_method, b.angle_limit = .0006, 2, "ANGLE", math.radians(55)
        b.harden_normals = False
    return ob


def mirrors(ctx, skin, itf):
    out = {}
    for s, side in ((-1, "L"), (1, "R")):
        S = lambda o, y, z, s=s: Vector((s * o, y, z))
        n = lambda k, side=side: f"P992_Details_Mirror{k}_{side}"
        R, V, F = housing(ctx, n("Cap"), S)
        X = Vector((1, 0, 0))
        g = .0007
        # wedge under the seam that tapers to the rear: dark indicator field
        a, b = Vector((0, 1.553, .8890)), Vector((0, 1.640, .8640))
        wn = Vector((0, -(b - a).z, (b - a).y)).normalized()      # points up
        up = Vector((0, 0, 1))
        seam_hi, seam_lo = Vector((0, 0, SEAM + g)), Vector((0, 0, SEAM - g))
        out[n("Cap")] = shell(ctx, n("Cap"), piece(V, F, [(seam_hi, up, True)]), "Carbon")
        back = Vector((0, 1.5535, 0))
        rear = piece(V, F, [(seam_lo, up, False), (back, Vector((0, 1, 0)), False)])
        low = piece(V, F, [(seam_lo, up, False), (back, Vector((0, 1, 0)), True), (a - wn * g, wn, False)])
        me = bpy.data.meshes.new("tmp")
        low.to_mesh(me)
        rear.from_mesh(me)
        bpy.data.meshes.remove(me)
        low.free()
        bmesh.ops.remove_doubles(rear, verts=rear.verts, dist=3e-5)
        out[n("Shell")] = shell(ctx, n("Shell"), rear, "Paint")
        # dark core closes every seam from the inside and carries the indicator field
        out[n("Core")] = shell(ctx, n("Core"), piece(V, F, []), "TrimBlack", 0, -.0026)
        field = [(seam_lo - up * .0004, up, False), (back + Vector((0, .004, 0)), Vector((0, 1, 0)), True), (a + wn * .0012, wn, True)]
        out[n("Lens")] = shell(ctx, n("Lens"), piece(V, F, field), "GlassLamp", .0012, -.0008)
        strip = [(Vector((0, 0, .8925)), up, False), (Vector((0, 0, .8895)), up, True), (Vector((0, 1.575, 0)), Vector((0, 1, 0)), True)]
        out[n("Blinker")] = shell(ctx, n("Blinker"), piece(V, F, strip), "LampAmber", 0, -.0023)

        # bezel
        c2 = lambda d, y: [S(p.x, y, p.y) for p in inset(R, d)]
        prof = [(.0030, Y_CAP + .010), (.0012, Y_CAP + .0015), (.0004, Y_CAP - .0010), (0, 1.4425), (.0003, 1.4375), (.0014, 1.4342), (.0033, 1.4324),
                (.0056, Y_REAR), (.0076, 1.4328), (.0090, 1.4346), (.0097, 1.4375), (.0100, 1.4480), (.0100, 1.4560)]
        BV, BF = u.loft([c2(*p) for p in prof])
        out[n("Bezel")] = u.add(ctx, n("Bezel"), BV, BF if s < 0 else [f[::-1] for f in BF], "TrimBlack", smooth=60)
        # convex glass, turned a little towards the driver
        inner = inset(R, .0098)
        cx, cz = sum(p.x for p in inner) / len(inner), sum(p.y for p in inner) / len(inner)
        rings = []
        for k in range(14):
            f = 1 - k / 14
            ring = []
            for p in inner:
                o, z = cx + (p.x - cx) * f, cz + (p.y - cz) * f
                r2 = (o - cx) ** 2 + (z - cz) ** 2
                ring.append(S(o, 1.4445 + r2 / 2.4 - (o - cx) * .030, z))
            rings.append(ring)
        GV, GF = u.loft(rings, caps=(False, True))
        out[n("Glass")] = u.add(ctx, n("Glass"), GV, GF if s < 0 else [f[::-1] for f in GF], "MirrorGlass", smooth=180)

        # stalk from the door shoulder into the shell underside
        zf, yf = .812, 1.622
        p, nn = skin.ray((s * 1.4, yf, zf), (-s, 0, 0))
        xb = abs(p.x) if p else .835
        xb = min(xb, .885)
        path = [(xb - .030, yf, zf - .001), (xb - .002, yf, zf), (xb + .014, yf - .001, zf + .003), (max(xb + .026, .868), yf - .003, zf + .019),
                (max(xb + .034, .880), yf - .006, zf + .042), (max(xb + .040, .888), yf - .008, zf + .066), (max(xb + .046, .895), yf - .010, zf + .080)]
        size = [(.066, .027), (.0655, .0265), (.063, .0245), (.058, .0215), (.054, .0190), (.052, .0180), (.050, .0170)]
        # subdivide with Catmull-Rom for a clean sweep
        def cr(q, t, i):
            a0, a1, a2, a3 = (q[max(0, min(len(q) - 1, j))] for j in (i - 1, i, i + 1, i + 2))
            return tuple(.5 * (2*b1 + (b2 - b0)*t + (2*b0 - 5*b1 + 4*b2 - b3)*t*t + (3*b1 - b0 - 3*b2 + b3)*t**3) for b0, b1, b2, b3 in zip(a0, a1, a2, a3))
        C, H = [], []
        for i in range(len(path) - 1):
            for k in range(7):
                C.append(Vector(cr(path, k / 7, i)))
                H.append(cr(size, k / 7, i))
        rings = []
        for i, c in enumerate(C):
            t = (C[min(i + 1, len(C) - 1)] - C[max(0, i - 1)]).normalized()
            w = Vector((-t.z, 0, t.x)).normalized()          # section normal in the o-z plane
            ring = []
            for k in range(72):
                a = 2 * math.pi * k / 72
                e = lambda v, p: math.copysign(abs(v) ** p, v)
                yy, ww = e(math.cos(a), .72) * H[i][0], e(math.sin(a), .80) * H[i][1]
                if yy < 0:
                    ww *= 1 - .30 * (yy / H[i][0]) ** 2       # trailing side is slimmer
                q = c + Vector((0, yy, 0)) + w * ww
                ring.append(S(*q))
            rings.append(ring)
        SV, SF = u.loft(rings, caps=(True, True))
        bm = bmesh.new()
        vs = [bm.verts.new(v) for v in SV]
        for f in SF:
            bm.faces.new([vs[i] for i in f])
        out[n("Stalk")] = u.add_bm(ctx, n("Stalk"), bm, "TrimBlack", smooth=60)
        # rubber gasket where the stalk meets the door
        k = 6
        ring = rings[k]
        c = sum(ring, Vector()) / len(ring)
        gask = [[c + (p - c) * f + Vector((s * dx, 0, 0)) for p in ring] for f, dx in ((1.0, .004), (1.03, .004), (1.05, .002), (1.05, -.012))]
        V2, F2 = u.loft(gask)
        out[n("Gasket")] = u.add(ctx, n("Gasket"), V2, F2, "Rubber", smooth=50)
    return out
