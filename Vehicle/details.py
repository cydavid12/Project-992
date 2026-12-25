"""P992 small exterior parts: plate, graphics, exhaust tips, mirrors, wipers, caps and engine-lid grille."""
import math
import numpy as np

import bmesh
import bpy
from mathutils import Matrix, Vector

import details_gfxdata as gfx
import details_util as u
from details_mirror import mirrors
from details_wiper import wipers
from details_grille import engine_grille

Y, Z = Vector((0, 1, 0)), Vector((0, 0, 1))


# --- graphics ------------------------------------------------------------------------------------------------
def decal(ctx, skin, name, polys, place, direction, fallback, mat="DecalBlack", grid=.014, edge=.009, lift=.0003, cuts=()):
    """Wrap flat art on the body. place(u, v) gives a ray origin outside the body, fallback(o) a surface point."""
    uv, tris = u.triangulate(polys, grid, edge, cuts)
    d = Vector(direction).normalized()
    ex = d.cross(Z).normalized()
    P, N, depth = [], [], []
    for a, b in uv:
        o = place(a, b)
        p, n = skin.ray(o, d)
        if p is None:
            p, n = fallback(o)
        elif cuts:
            # beside a shut line a ray can fall into the gap: take the panel level from just around it instead
            ring = [skin.ray(o + ex * (.0045 * math.cos(k * math.pi / 4)) + Z * (.0045 * math.sin(k * math.pi / 4)), d) for k in range(8)]
            lv = sorted(((q - o).dot(d), k) for k, (q, _) in enumerate(ring) if q is not None)
            if lv:
                h, k = lv[len(lv) // 3]
                if (p - o).dot(d) > h + .0004 or n.dot(ring[k][1]) < .985:
                    p, n = o + d * h, ring[k][1]
        P.append(p + n * lift)
        N.append(n)
        depth.append((p - o).dot(d))
    # Film is cut at shut lines: drop triangles that dip into a gap or bridge two panels.
    keep = []
    for t in tris:
        q = [depth[i] for i in t]
        span = max((Vector(uv[t[i]]) - Vector(uv[t[i - 1]])).length for i in range(3))
        if max(q) - min(q) < max(.006, 1.2 * span) and min(N[i].dot(-d) for i in t) > .25:
            keep.append(t)
    e1, e2 = P[keep[0][1]] - P[keep[0][0]], P[keep[0][2]] - P[keep[0][0]]
    if e1.cross(e2).dot(d) > 0:
        keep = [t[::-1] for t in keep]
    ob = u.add(ctx, name, P, keep, mat, smooth=180, normals=N, uvs=uv)
    ob.visible_shadow = False
    return ob


def side_graphics(ctx, skin, itf):
    """Art origin is direct_side px (2000, 1425): y=1.207, z=0.325 on the door skin."""
    out = {}
    line = [(p[1], p[2]) for p in u.body_curve("doorR") or (itf.get("door") or {}).get("rear_line_R", [])]
    for s, side in ((-1, "L"), (1, "R")):
        # the film is slit along the door shut line
        art = [(1.207 - y if s < 0 else ART_SPAN - 1.207 + y, z - .3245) for y, z in line if z < .52]
        cuts = [u.strip(art, .0024)] if len(art) > 2 else []

        # On the left the text runs nose to tail, on the right tail to nose, so it reads correctly on both.
        def place(a, b, s=s):
            # The right-hand layout is the same art; its band is centred on the same door span.
            y = 1.207 - (a if s < 0 else ART_SPAN - a)
            return Vector((s * 1.3, y, .3245 + b))

        def flat(o, s=s):
            return Vector((s * .90, o.y, o.z)), Vector((s, 0, 0))
        n = f"P992_Details_SideGraphic_{side}"
        out[n] = decal(ctx, skin, n, gfx.SIDE, place, (-s, 0, 0), flat, cuts=cuts)
    return out


ART_SPAN = min(p[0] for r in gfx.SIDE for p in r[0]) + max(p[0] for r in gfx.SIDE for p in r[0])


def rear_badge(ctx, skin, itf):
    z0, k = itf.get("rear_badge_z", .7104), .2075

    # anchor on the tail skin and lay the art along the local tangent, the panel rolls over just above the badge
    hits = [skin.ray((x, -1.6, z0 + dz), Y) for x in (-.08, 0, .08) for dz in (-.012, 0, .006)]
    n = sum((q for p, q in hits if p), Vector())
    n = Vector((0, n.y, n.z)).normalized() if n.length > 0 else Vector((0, -.94, .34)).normalized()
    p0 = hits[4][0] or Vector((0, -.93, z0))
    up = Vector((1, 0, 0)).cross(-n).normalized()
    up = up if up.z > 0 else -up

    def place(a, b):
        return p0 + Vector((a * k, 0, 0)) + up * (b * k) + n * .12
    name = "P992_Details_RearBadge"
    return {name: decal(ctx, skin, name, gfx.BADGE, place, -n, lambda o: (o - n * .12, n), grid=.022, edge=.012, lift=.0004)}


# --- plate ---------------------------------------------------------------------------------------------------
def plate(ctx, skin, itf):
    z, w, h = itf.get("plate_z", .464), .520, .112
    hits = [skin.ray((x, -1.8, z + dz), Y) for x in (-.2, 0, .2) for dz in (-.045, .045)]
    lo = [p.y for (p, _), i in zip(hits, range(6)) if p and i % 2 == 0]
    hi = [p.y for (p, _), i in zip(hits, range(6)) if p and i % 2 == 1]
    ylo, yhi = (min(lo), min(hi)) if lo and hi else (-1.002, -.994)
    up = Vector((0, max(-.35, min(.35, (yhi - ylo) / .09)), 1))
    M = u.frame((0, (ylo + yhi) / 2 - .0065, z), (1, 0, 0), up)   # local Z points rearwards
    out = {}

    def put(name, VF, mat, smooth=35):
        out[name] = u.add(ctx, name, [M @ v for v in VF[0]], VF[1], mat, smooth=smooth)
    # holder tray, plate sheet with an embossed rim, letters, screws
    put("P992_Details_PlateFrame", u.slab(u.rounded_rect(w + .010, h + .010, .012), -.0045, .0016, .0014), "PlasticBlack")
    rr = lambda i, r: [Vector((*p, 0)) for p in u.rounded_rect(w - 2 * i, h - 2 * i, max(r - i, .003), 10)]
    prof = [(0, .0014), (0, .0030), (.0004, .0036), (.0011, .0040), (.0034, .0040), (.0044, .0037), (.0053, .0030), (.0062, .0028)]
    V, F = u.loft([[p + Vector((0, 0, zz)) for p in rr(i, .010)] for i, zz in prof], caps=(False, True))
    put("P992_Details_Plate", (V, F), "PlateBlack")
    n = "P992_Details_PlateText"
    out[n] = u.raised(ctx, n, gfx.PLATE, .0021, .0007, "PlateSilver", M @ Matrix.Translation((0, 0, .0026)))
    V, F = [], []
    for sx in (-1, 1):
        c = Vector((sx * (w / 2 - .024), 0, .0028))
        v, f = screw(.0046, .0021)
        F += [tuple(i + len(V) for i in q) for q in f]
        V += [p + c for p in v]
    put("P992_Details_PlateScrews", (V, F), "BoltMetal", 30)
    return out


def screw(r, h):
    """Domed button head with a hexagonal socket."""
    seg = 48
    circ = lambda rad, z: [Vector((rad * math.cos(2 * math.pi * k / seg), rad * math.sin(2 * math.pi * k / seg), z)) for k in range(seg)]

    def hexa(rad, z):
        o = []
        for k in range(seg):
            a = 2 * math.pi * k / seg
            m = (a + math.pi / 6) % (math.pi / 3) - math.pi / 6
            o.append(Vector((rad / math.cos(m) * math.cos(a), rad / math.cos(m) * math.sin(a), z)))
        return o
    rings = [circ(r, 0), circ(r, h * .35)] + [circ(r * math.cos(a), h * (.35 + .65 * math.sin(a))) for a in (.3, .6, .85)]
    rings += [hexa(r * .50, h * .97), hexa(r * .46, h * .90), hexa(r * .46, h * .2)]
    return u.loft(rings, caps=(False, True))


# --- exhaust ---------------------------------------------------------------------------------------------------
def _exhaust_mats(ctx):
    """Brushed steel for the rolled lip; heat-tinted, then sooty wall for the bore, driven by the "heat" attribute (0 lip, 1 at 140 mm)."""
    def new(name):
        m = ctx.mat(name)
        ctx.missing.discard(name)
        m.use_nodes = True
        t = m.node_tree
        t.nodes.clear()
        p, o = t.nodes.new("ShaderNodeBsdfPrincipled"), t.nodes.new("ShaderNodeOutputMaterial")
        t.links.new(p.outputs[0], o.inputs[0])
        return m, t, p

    m, t, p = new("P992_ExhaustLip")
    p.inputs["Base Color"].default_value = (.441, .400, .361, 1)
    p.inputs["Metallic"].default_value, p.inputs["Roughness"].default_value = 1.0, .36
    m.diffuse_color = (.56, .54, .515, 1)

    m, t, p = new("P992_ExhaustBore")
    N, L = t.nodes, t.links
    at, no = N.new("ShaderNodeAttribute"), N.new("ShaderNodeTexNoise")
    at.attribute_name = "heat"
    no.inputs["Scale"].default_value, no.inputs["Detail"].default_value = 45.0, 4.0
    co = N.new("ShaderNodeTexCoord")
    L.new(co.outputs["Object"], no.inputs["Vector"])
    j = N.new("ShaderNodeMath")                       # ragged soot edge
    j.operation = "MULTIPLY_ADD"
    j.inputs[1].default_value, j.inputs[2].default_value = .16, -.08
    L.new(no.outputs[0], j.inputs[0])
    s = N.new("ShaderNodeMath")
    L.new(at.outputs["Fac"], s.inputs[0])
    L.new(j.outputs[0], s.inputs[1])

    def ramp(stops, key):
        r = N.new("ShaderNodeValToRGB")
        e = r.color_ramp.elements
        e[0].position, e[1].position = stops[0][0], stops[-1][0]
        for q, _ in stops[1:-1]:
            e.new(q)
        for el, (_, c) in zip(e, stops):
            el.color = (*c, 1) if isinstance(c, tuple) else (c, c, c, 1)
        L.new(s.outputs[0], r.inputs[0])
        L.new(r.outputs[0], p.inputs[key])
    ramp([(0, (.38, .335, .285)), (.10, (.31, .21, .12)), (.18, (.16, .092, .092)), (.27, (.075, .082, .11)), (.42, (.034, .032, .030)), (.74, (.014, .013, .012)), (1, (.003, .003, .003))], "Base Color")
    ramp([(0, .55), (.24, .45), (.48, .10), (1, 0.)], "Metallic")
    ramp([(0, .34), (.20, .42), (.45, .80), (1, .95)], "Roughness")
    m.diffuse_color = (.06, .055, .05, 1)


def exhaust(ctx, itf):
    e = itf.get("exhaust", {}) if isinstance(itf.get("exhaust"), dict) else {}
    x0, ytip, z, R = e.get("x", .0605), e.get("y", -1.0320), e.get("z", .2800), e.get("radius", .0455)
    out = {}
    # (radius, depth): outer skin, a rolled bead 7 mm across, then the bore. The bore narrows step by step to a dark throat.
    b, rb = .0035, R - .0035
    outer = [(R - .0085, .150), (R - .0050, .120), (R - .0024, .070), (R - .0016, .030), (R - .0013, .012), (R - .0009, .0072)]
    lip = [(rb + b * math.cos(a), b - b * math.sin(a)) for a in np.linspace(-.55, math.pi + .55, 22)]
    ri = R - .0064
    inner_lip = [(ri, .0066), (ri - .0006, .0095)]
    inner = [(ri - .0006, .0095), (ri - .0022, .016), (ri - .0042, .026), (ri - .0050, .038), (ri - .0053, .050), (ri - .0056, .062), (ri - .0062, .080),
             (ri - .0072, .100), (ri - .0086, .124), (ri - .0092, .130), (ri - .0125, .134), (ri - .0130, .150), (ri - .0140, .300), (.004, .302)]
    _exhaust_mats(ctx)
    # slight nose-up tilt so the outlet looks down 4 degrees and the pipe axis points forward (+Y)
    for s, side in ((-1, "L"), (1, "R")):
        M = Matrix.Translation((s * x0, ytip, z)) @ Matrix.Rotation(math.radians(-90 + 4), 4, "X")
        for nm, prof, mat in (("Tip", outer + lip + inner_lip, "P992_ExhaustLip"), ("Inner", inner, "P992_ExhaustBore")):
            n = f"P992_Details_Exhaust{nm}_{side}"
            V, F = u.lathe(prof, 128)
            ob = u.add(ctx, n, [M @ v for v in V], [f[::-1] for f in F], mat, smooth=50)
            heat = ob.data.attributes.new("heat", "FLOAT", "POINT")   # 0 at the lip, 1 deep in the pipe
            heat.data.foreach_set("value", [max(0., min(1., v.z / .14)) for v in V])
            out[n] = ob
        n = f"P992_Exhaust_{side}"
        # emission frame: local -Y is the gas direction (rearwards)
        out[n] = u.empty(ctx, n, Matrix.Translation((s * x0, ytip, z)) @ Matrix.Rotation(math.radians(4), 4, "X"))
    # hanger band tying both pipes together, only seen deep in the recess
    return out


# --- caps, flap line, crest --------------------------------------------------------------------------------------
def groove_ring(ctx, skin, name, outline, origin, right, up, direction, depth=.004, width=.0012, default=None, mat="TrimBlack"):
    """Hairline shut line drawn on the body: a flush dark film just above the paint."""
    d = Vector(direction).normalized()
    rings, r, q = [], Vector(right), Vector(up)
    outline = u.resample(list(outline), .006)
    n = len(outline)
    P = [Vector(p) for p in outline]
    for k in (-.5, .5):
        ring = []
        for i in range(n):
            t = (P[(i + 1) % n] - P[i - 1]).normalized()
            c = P[i] + Vector((t.y, -t.x)) * k * width
            o = Vector(origin) + r * c.x + q * c.y
            p, nn = skin.ray(o, d)
            if p is None:
                if default is None:
                    return {}
                p, nn = default(o)
            ring.append(p + nn * .00025)
        rings.append(ring)
    V, F = u.loft(rings)
    a, b, c = (V[i] for i in F[0][:3])
    if (b - a).cross(c - a).dot(d) > 0:
        F = [f[::-1] for f in F]
    ob = u.add(ctx, name, V, F, mat, smooth=180)
    ob.visible_shadow = False
    return {name: ob}


def circle(r, n=64):
    return [(r * math.cos(2 * math.pi * k / n), r * math.sin(2 * math.pi * k / n)) for k in range(n)]


def small_caps(ctx, skin, itf):
    out = {}
    rear = dict(right=(1, 0, 0), up=Z, direction=Y, default=lambda o: (Vector((o.x, -1.0, o.z)), -Y))
    front = dict(right=(-1, 0, 0), up=Z, direction=-Y, default=lambda o: (Vector((o.x, 3.42, o.z)), Y))
    pz = itf.get("plate_z", .464)
    out |= groove_ring(ctx, skin, "P992_Details_TowCapRear", circle(.0235), (.396, -1.8, pz - .024), **rear, width=.0022, mat="UnderbodyBlack")
    for i, x in enumerate((-.600, -.319, .319, .600)):
        out |= groove_ring(ctx, skin, f"P992_Details_SensorRear_{i}", circle(.0085, 40), (x, -1.8, pz + .017), **rear, width=.0017, mat="UnderbodyBlack")
    out |= groove_ring(ctx, skin, "P992_Details_TowCapFront", circle(.0235), (.341, 4.2, itf.get("tow_front_z", .440)), **front, mat="Rubber")
    # filler flap in the right front fender, between door and louvres
    fl = [(p[0], p[1]) for p in u.rounded_rect(.165, .150, .045, 12)]
    out |= groove_ring(ctx, skin, "P992_Details_FuelFlapLine", fl, (.86, itf.get("fuel_flap_y", 1.93), 1.6), (0, 1, 0), (-1, 0, .0),
                       (0, 0, -1), width=.0028)
    return out


def crest(ctx, skin, itf):
    """Small generic enamel shield (own drawing): bright rim, dark field, one diagonal band."""
    y0 = itf.get("crest_y", 3.291)
    p, n = skin.ray((0, y0, 1.6), -Z)
    if p is None:
        p, n = Vector((0, y0, .602)), Vector((0, .53, .85))
    M = u.frame(p, (-1, 0, 0), Z - n * n.z)  # seen from the front, text right = car -X
    W, H = .0225, .0285

    def shield(k):
        half = [(0, H), (W * .55, H * .985), (W, H * .90), (W * 1.0, H * .45), (W * .97, 0), (W * .86, -H * .40), (W * .62, -H * .72), (W * .30, -H * .92), (0, -H)]
        # sample as smooth curve except the top corner and the tip
        pts = []
        from mathutils.geometry import interpolate_bezier
        def cat(q):
            r = []
            for i in range(len(q) - 1):
                a, b = Vector(q[i]), Vector(q[i + 1])
                ta = (b - Vector(q[i - 1])) / 6 if i else (b - a) / 3
                tb = (Vector(q[i + 2]) - a) / 6 if i + 2 < len(q) else (b - a) / 3
                r += [tuple(c) for c in interpolate_bezier(a, a + ta, b - tb, b, 7)][:-1]
            return r + [q[-1]]
        right = cat(half[:3]) + cat(half[2:])[1:]
        pts = right + [(-x, y) for x, y in reversed(right[1:-1])]
        return [(x * k, y * k) for x, y in reversed(pts)]
    out = {}

    def put(nm, VF, mat):
        nn = f"P992_Details_Crest{nm}"
        out[nn] = u.add(ctx, nn, [M @ v for v in VF[0]], VF[1], mat, smooth=12)
    put("Rim", u.slab(shield(1), -.002, .0020, .0009), "Chrome")
    put("Field", u.slab(shield(.90), .0015, .0023, .0003), "PlateBlack")

    def clipband(c, w):
        """45 degree stripe clipped to the shield."""
        poly = [Vector(q) for q in shield(.84)]
        a = Vector((1, 1)).normalized()
        for sgn, off in ((1, c + w), (-1, -(c - w))):
            res = []
            for i, q in enumerate(poly):
                r = poly[i - 1]
                dq, dr = q.dot(a) * sgn - off, r.dot(a) * sgn - off
                if (dq <= 0) != (dr <= 0):
                    res.append(r.lerp(q, dr / (dr - dq)))
                if dq <= 0:
                    res.append(q)
            poly = res
        return [tuple(q) for q in poly]
    for i, (c, w, m) in enumerate(((-.0135, .0022, "PlateSilver"), (0, .0040, "PlateSilver"), (.0135, .0022, "PlateSilver"))):
        put(f"Band_{i}", u.slab(clipband(c, w), .0020, .0027, .0002, 2), m)
    return out


def build(ctx):
    itf = u.interface()
    itf = {**itf, **(itf.get("details") or {})}
    skin = u.Skin(ctx)
    rear = u.Skin(ctx, ("P992_Body_", "P992_Aero_"), skip=("wing", "glass"))
    paint = u.Skin(ctx, skip=("glass", "seal", "cavity", "inner"))
    out = {}
    out |= plate(ctx, rear, itf)
    out |= side_graphics(ctx, paint, itf)
    out |= rear_badge(ctx, paint, itf)
    out |= exhaust(ctx, itf)
    out |= mirrors(ctx, skin, itf)
    out |= wipers(ctx, skin, itf)
    out |= small_caps(ctx, rear, itf)
    out |= crest(ctx, paint, itf)
    out |= engine_grille(ctx, skin, itf)
    return out
