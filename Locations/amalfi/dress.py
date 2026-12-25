"""Everything that stands beside the Amalfi road: parapets, village, plants, life, far coast, grade."""
import math, os, random
import bpy
import numpy as np
from mathutils import Matrix, Vector
import layout, road_build

EV = 1.55
smooth = layout.smooth


def mesh(name, verts, faces, mat, col, uv=None, smooth_=False):
    me = bpy.data.meshes.new(name); me.from_pydata(np.asarray(verts, float).tolist(), [], faces)
    if uv is not None:
        lay = me.uv_layers.new(name="UVMap"); idx = np.empty(len(me.loops), int); me.loops.foreach_get("vertex_index", idx)
        lay.data.foreach_set("uv", np.asarray(uv, "f")[idx].ravel())
    me.materials.append(mat); me.validate(); me.update()
    if smooth_:
        me.shade_smooth()
    o = bpy.data.objects.new(name, me); col.objects.link(o); return o


def sweep(surf, s0, s1, off, prof, ds=1.0, wob=0.0, seed=0):
    """Closed profile (outward, up) swept beside the road. off(s) = distance of its origin from u=0 (+ right)."""
    n = max(2, int((s1 - s0) / ds) + 1); s = np.linspace(s0, s1, n); rng = np.random.default_rng(seed)
    u0 = off(s); sg = np.sign(u0[0]); V, U, F = [], [], []; m = len(prof)
    per = np.r_[0, np.cumsum(np.hypot(*np.diff(np.array(prof), axis=0).T))]
    base = np.asarray(surf.point(s, u0))
    fr = surf.frame(s); right = np.c_[np.cos(fr["yaw"]), np.sin(fr["yaw"])]
    lump = lambda: np.convolve(rng.normal(0, 1, n + 8), np.ones(5) / 5, "same")[4:-4] * wob
    for j, (o, z) in enumerate(prof):
        a, b = lump(), lump()
        V.append(np.c_[base[:, :2] + right * (sg * (o + a))[:, None], base[:, 2] + z + (b if z > .1 else 0)]); U.append(np.c_[np.full(n, per[j]), s])
    V, U = np.concatenate(V), np.concatenate(U)
    for j in range(m - 1):
        for i in range(n - 1):
            q = (j * n + i, j * n + i + 1, (j + 1) * n + i + 1, (j + 1) * n + i); F.append(q if sg > 0 else q[::-1])
    for i in (0, n - 1):
        c = [j * n + i for j in range(m)]; F.append(c if (i == 0) == (sg > 0) else c[::-1])
    return V, F, U


def masonry(name, size, tint, bump=.03, file="mossy_stone_wall"):
    """Rubble wall from a Poly Haven scan, evened out and regraded to local limestone, with sun-bleached and stained patches."""
    m = bpy.data.materials.get(name)
    if m:
        return m
    from terrain_mat import NT
    m = bpy.data.materials.new(name); m.use_nodes = True; t = m.node_tree; t.nodes.clear(); nt = NT(t); root = os.path.join(layout.ROOT, "cache/polyhaven/textures", file)
    p = nt.scale(nt("ShaderNodeTexCoord", "Object"), 1 / size)
    def im(k, cs):
        i = bpy.data.images.load(f"{root}_{k}.jpg", check_existing=True); i.colorspace_settings.name = cs
        return nt("ShaderNodeTexImage", 0, dict(image=i, projection="BOX", projection_blend=.25), Vector=p)
    d = nt("ShaderNodeRGBToBW", 0, None, Color=im("d", "sRGB")); n1 = nt("ShaderNodeTexNoise", 0, None, Vector=p, Scale=.35, Detail=5.0); n2 = nt("ShaderNodeTexNoise", 0, None, Vector=p, Scale=2.2, Detail=3.0)
    c = nt.scale(tint, nt.ramp(d, .02, .32, .42, 1.25)); c = nt.v("MULTIPLY", c, nt("ShaderNodeMix", 1, dict(data_type="VECTOR"), _0=nt.ramp(n1, .35, .65), _4=(.70, .69, .66), _5=(1.12, 1.08, 1.0)))
    c = nt.v("MULTIPLY", c, nt("ShaderNodeMix", 1, dict(data_type="VECTOR"), _0=nt.ramp(n2, .4, .6), _4=(.9, .92, .95), _5=(1.08, 1.03, .96)))
    b = nt("ShaderNodeBump", 0, None, Strength=1.0, Distance=bump, Height=d)
    nt("ShaderNodeOutputMaterial", None, None, Surface=nt("ShaderNodeBsdfPrincipled", 0, None, Base_Color=c, Roughness=.88, Normal=b)); return m


def materials():
    """Local versions of the shared road materials: sun-bleached warm asphalt, limestone portals."""
    import terrain_mat
    wall = masonry("AM_Portal", 2.6, (.52, .46, .36), .04)
    import detail
    return detail.materials({"Stone": wall, "StoneDressed": masonry("AM_Dressed", 3.4, (.56, .51, .42), .02, "white_sandstone_bricks")})


def parapets(A):
    """Low rubble walls with a rounded mortar cap on the sea side, a retaining wall at the foot of the rock on the other."""
    import detail
    surf = A.surf; new = "AM_Parapet" not in bpy.data.materials; st = masonry("AM_Parapet", 2.1, (.50, .44, .345)); L = surf.length
    if new:
        detail.weathered_wall(st)
    side = lambda q: (lambda s: (1 if q == "right" else -1) * (np.asarray(surf.side(q, s)["gutter"]) + .16))
    wall = [(0, -.7), (.0, .44), (-.03, .445), (-.03, .50), (.02, .535), (.34, .535), (.39, .50), (.39, .445), (.36, .44), (.36, -3.2)]
    b0, b1 = layout.segment()[2]; open_ = layout.MARK["exit"][1] - 78
    low = [(0, -.7), (.0, .16), (-.02, .165), (-.02, .205), (.02, .23), (.30, .23), (.34, .205), (.34, .165), (.32, .16), (.32, -3.2)]
    runs = [(0.0, layout.MOUTH - 1.2, wall), (layout.EXIT + 1.2, open_, wall), (open_, b0, low), (b0, b1, low), (b1, layout.MARK["village"][0] + 4, wall), (layout.MARK["point"][0] + 6, L, wall)]
    for i, (a, b, prof) in enumerate(runs):
        k = max(1, round((b - a) / 9.0)); e = np.linspace(a, b, k + 1)
        for j in range(k):                                                             # drain gaps between 9 m lengths
            v, f, uv = sweep(surf, e[j] + (.16 if j else 0), e[j + 1], side("right"), prof, .75, .012, i * 100 + j); mesh(f"AM_Parapet_{i}_{j}", v, f, st, A.lap, uv)
        if prof is low:
            railing(A, a, b, side("right"), i)
    v, f, uv = sweep(surf, b0, b1, side("left"), low, .75, .012, 77); mesh("AM_ParapetBridgeL", v, f, st, A.lap, uv); railing(A, b0, b1, side("left"), 9)


def damp(A):
    """Water that seeps through the rock and never dries inside the arch: dark, shiny, ragged patches on the carriageway."""
    from terrain_mat import NT
    surf = A.surf; s = np.arange(layout.MOUTH - 9, layout.EXIT + 16, 1.0); us = np.linspace(-3.1, 3.1, 9); m = bpy.data.materials.new("AM_Damp"); m.use_nodes = True; t = m.node_tree; t.nodes.clear(); nt = NT(t)
    P = np.asarray(surf.point(np.repeat(s, 9), np.tile(us, len(s)))) + [0, 0, .006]; n = len(s); F = [(i * 9 + j, i * 9 + j + 1, (i + 1) * 9 + j + 1, (i + 1) * 9 + j) for i in range(n - 1) for j in range(8)]
    q = nt("ShaderNodeTexCoord", "Object"); a = nt("ShaderNodeTexNoise", 0, None, Vector=q, Scale=.23, Detail=6.0, Roughness=.62, Distortion=.4); edge = nt.attr("edge")
    al = nt.ramp(nt.add(a, nt.mul(nt.sub(edge, 1.0), .25)), .50, .60, 0, .82); g = nt("ShaderNodeBsdfPrincipled", 0, None, Base_Color=(.018, .017, .015), Roughness=.09, IOR=1.33)
    nt("ShaderNodeOutputMaterial", None, None, Surface=nt("ShaderNodeMixShader", 0, None, _0=al, _1=nt("ShaderNodeBsdfTransparent", 0), _2=g))
    o = mesh("AM_DampPatches", P, F, m, A.lap); e = np.minimum(np.minimum(np.arange(n), np.arange(n)[::-1]) / 24, 1); o.data.attributes.new("edge", "FLOAT", "POINT").data.foreach_set("value", np.repeat(e, 9).astype("f"))


def railing(A, a, b, off, tag):
    """Painted iron railing on the low wall: square posts every 1.8 m, three round bars, stone piers every 18 m."""
    import detail
    surf = A.surf; new = "AM_Iron" not in bpy.data.materials; iron = simple("AM_Iron", (.095, .125, .13), .5, .2); new and detail.rusty(iron); st = bpy.data.materials["AM_Parapet"]; sq = lambda o, z, r: [(o - r, z - r), (o - r, z + r), (o + r, z + r), (o + r, z - r), (o - r, z - r)]
    V, F, U, n = [], [], [], 0
    for z, r in ((.42, .013), (.63, .013), (.86, .024)):
        v, f, uv = sweep(surf, a + .1, b - .1, off, sq(.16, z, r), .75); V.append(v); U.append(uv); F += [tuple(q + n for q in g) for g in f]; n += len(v)
    k = max(2, round((b - a) / 1.8)); s = np.linspace(a + .1, b - .1, k + 1); p = np.asarray(surf.point(s, off(s))); fr = surf.frame(s); W, G = [], []
    for i in range(k + 1):
        pier = i % 10 == 0; r, h, z0 = (.21, .98, .1) if pier else (.022, .86, .2); c, q = math.cos(fr["yaw"][i]), math.sin(fr["yaw"][i]); sg = np.sign(off(s)[i]); o = p[i] + np.array([c, q, 0]) * .16 * sg
        v = [o + [c * x * r - q * y * r, q * x * r + c * y * r, z] for z in (z0, h) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))]; f = [(4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
        if pier:
            W += v; G += [tuple(j + len(W) - 8 for j in g) for g in f]
        else:
            V.append(np.array(v)); U.append(np.zeros((8, 2))); F += [tuple(j + n for j in g) for g in f]; n += 8
    mesh(f"AM_Rail_{tag}", np.concatenate(V), F, iron, A.lap, np.concatenate(U)); mesh(f"AM_Piers_{tag}", W, G, st, A.lap)


TINTS = [(.74, .66, .50), (.78, .75, .67), (.72, .49, .33), (.74, .58, .34), (.67, .43, .33), (.78, .72, .60), (.60, .33, .20), (.75, .62, .50)]
BLUES = [(.055, .16, .30), (.05, .13, .21), (.09, .22, .34), (.05, .13, .09), (.55, .52, .45)]


def _fits(rects, x, y, yaw, w, d, gap):
    """Oriented rectangles (front centre, depth behind it) must keep `gap` apart: test sample points both ways."""
    def pts(x, y, yaw, w, d, g):
        a, b = np.meshgrid(np.linspace(-w / 2 - g, w / 2 + g, 5), np.linspace(-g, d + g, 5)); c, s = math.cos(yaw), math.sin(yaw)
        return x + a.ravel() * c - b.ravel() * s, y + a.ravel() * s + b.ravel() * c
    def inside(px, py, r, g):
        X, Y, yw, w, d = r; c, s = math.cos(yw), math.sin(yw); u = (px - X) * c + (py - Y) * s; v = -(px - X) * s + (py - Y) * c
        return ((np.abs(u) < w / 2 + g) & (v > -g) & (v < d + g)).any()
    p = pts(x, y, yaw, w, d, 0)
    return not any(inside(*p, r, gap) or inside(*pts(*r, 0), (x, y, yaw, w, d), gap) for r in rects if math.hypot(r[0] - x, r[1] - y) < 26)


def village(A, quality):
    """Houses stacked along the contours of the spur and of the slope above the street, a church on the crest, a terrace of shops."""
    import buildings as B
    surf, land, M = A.surf, A.land, layout.MARK; rng = random.Random(1163); L = surf.length
    st = np.linspace(-60, L + 60, 400); route = np.asarray(surf.point(st, 0.0))
    kit = B.Kit("amalfi", seed=44, route=route[(st > 200) & (st < 640)]); rects = A.rects = []; A.street = []
    import street
    look, mute = {}, [kit]
    def pick(**k):                                                        # remembers the drawn colours, so that a shop's house wears them
        look.update(k); return k
    house = lambda x, y, z, yaw, w, d, fl, **k: mute[0].add("amalfi", at=(x, y, z), yaw=yaw, width=w, depth=d, floors=fl, floor_h=3.05, **pick(tint=rng.choice(TINTS), accent=rng.choice(BLUES)),
                                                        roof=k.pop("roof", rng.choice(("terrace", "terrace", "terrace", "tile", "vault"))), blank=("back",), use="home", lit=.0, **{"wear": .5, **k})
    # street fronts
    for side, s0, s1 in (("left", M["village"][0] - 16, M["village2"][1] + 6), ("right", M["village"][0] + 8, M["village2"][1] + 2)):
        s = s0; sg = -1 if side == "left" else 1; front = 0
        while s < s1:
            w = rng.uniform(6.2, 9.5); m = s + w / 2; f = {k: float(v) for k, v in surf.frame(m).items() if np.ndim(v) == 0}
            o = float(surf.side(side, m)["gutter"]) + (1.15 if side == "left" else 1.35); bow = 3.6 ** 2 * abs(f["kappa"]) / 2 if f["kappa"] * sg < 0 else 0
            x, y, z = np.asarray(surf.point(m, sg * o)); yaw = f["yaw"] + (-math.pi / 2 if sg > 0 else math.pi / 2)
            x, y = x + sg * math.cos(f["yaw"]) * bow, y + sg * math.sin(f["yaw"]) * bow
            if _fits(rects, x, y, yaw, w - .3, 7.5, -.25):
                shop = street.shop_at(A, side, front, w); front += 1; mute[0] = street.Mute(kit) if shop else kit
                house(x, y, z - .02, yaw, w - .08, 7.5, rng.choice((2, 3, 3)) if sg < 0 else rng.choice((1, 2, 2)), ground=rng.choice(("arch", "arch", "door")), roof="terrace", clutter=.8, wear=.7)
                if shop:
                    street.open_shop(A, kit, shop, x, y, z - .02, yaw, look["tint"], look["accent"], 2 if sg < 0 else 1)
                rects.append((x, y, yaw, w, 7.5)); A.street.append((x, y, z, yaw, w, sg, m))
                if rng.random() < .6:
                    mute[0].part("awning", at=(x - w * .2 * math.cos(yaw), y - w * .2 * math.sin(yaw), z + 2.75), yaw=yaw, w=round(w * .42, 1), accent=rng.choice(((.72, .66, .54), (.70, .62, .46), (.30, .42, .50))))
            s += w
    mute[0] = kit
    # church on the crest of the spur
    cx, cy = layout.SPUR[0] - 8, layout.SPUR[1] + 4; yaw = B.face(cx, cy, 95, 270); z = float(land.ground(cx, cy))
    kit.add("amalfi_church", at=(cx, cy, z - 2.5), yaw=yaw, tint=(.74, .60, .38)); rects.append((cx, cy, yaw, 20, 25))
    # the church stands on a battered stone terrace that reaches the rock on every side
    c, q = math.cos(yaw), math.sin(yaw); at = lambda x, y: (cx + x * c - y * q, cy + x * q + y * c); x0, x1, y0, y1 = -8.2, 11.6, -3.2, 25.6
    per = [(x, y0) for x in np.linspace(x0, x1, 14)[:-1]] + [(x1, y) for y in np.linspace(y0, y1, 18)[:-1]] + [(x, y1) for x in np.linspace(x1, x0, 14)[:-1]] + [(x0, y) for y in np.linspace(y1, y0, 18)[:-1]]
    k = len(per); mx, my = (x0 + x1) / 2, (y0 + y1) / 2; V = []
    for grow, dz in ((1.0, 0.0), (1.0, .55), (.965, .55), (.965, -.02)):
        V += [(*at(mx + (x - mx) * grow, my + (y - my) * grow), z - 2.5 + dz) for x, y in per]
    for x, y in per:
        X_, Y_ = at(mx + (x - mx) * 1.10, my + (y - my) * 1.10); V.append((X_, Y_, min(float(land.ground(X_, Y_)) - 1.5, z - 3.5)))
    F = [(4 * k + i, 4 * k + (i + 1) % k, (i + 1) % k, i) for i in range(k)] + [(r * k + i, r * k + (i + 1) % k, (r + 1) * k + (i + 1) % k, (r + 1) * k + i) for r in range(3) for i in range(k)] + [tuple(range(3 * k, 4 * k))]
    mesh("AM_ChurchTerrace", V, F, masonry("AM_Terrace", 2.8, (.47, .41, .32), .04), A.green)
    # terraces of houses, lowest first
    mid = np.asarray(surf.point((M["village"][0] + M["village2"][1]) / 2, 0.0))[:2]
    n = 9000; g = np.random.default_rng(5); X = np.r_[g.normal(layout.SPUR[0], 34, n), g.normal(mid[0], 62, n)]; Y = np.r_[g.normal(layout.SPUR[1], 34, n), g.normal(mid[1] + 18, 58, n)]
    h = lambda x, y: land.ground(x, y); Z = h(X, Y); e = 5.0; gx, gy = (h(X + e, Y) - h(X - e, Y)) / (2 * e), (h(X, Y + e) - h(X, Y - e)) / (2 * e); sl = np.hypot(gx, gy)
    dist = land.route_info(X, Y)[0]; ok = (land.route_info(X, Y)[1] % L < M['point'][1] - 8) & (land.route_info(X, Y)[1] % L > 270) & (Z > 4.5) & (Z < 78) & (sl > .12) & (sl < 1.25) & (dist > 9.5)
    X, Y, Z, gx, gy = X[ok], Y[ok], Z[ok], gx[ok], gy[ok]; row = np.round((Z - 5) / 5.6); keep = np.abs(Z - 5 - row * 5.6) < .55; X, Y, Z, gx, gy, row = (q[keep] for q in (X, Y, Z, gx, gy, row))
    count = 0
    for i in np.lexsort((g.random(len(X)), row)):
        w, d = rng.uniform(5.6, 9.8), rng.uniform(6.5, 8.5); yaw = math.atan2(gy[i], gx[i]) - math.pi / 2 + rng.uniform(-.06, .06)
        if count >= 150:
            break
        c, s = math.cos(yaw), math.sin(yaw); fx, fy = X[i], Y[i]; bx, by = fx - s * d, fy + c * d
        if land.route_info(np.array([bx, bx + c * w / 2, bx - c * w / 2]), np.array([by, by + s * w / 2, by - s * w / 2]))[0].min() < 4.5 or not _fits(rects, fx, fy, yaw, w, d, rng.choice((.05, .05, .5))):
            continue
        zf = min(float(h(fx + c * o, fy + s * o)) for o in (-w / 2, 0, w / 2)); rise = float(h(bx, by)) - zf
        house(fx, fy, zf - .25, yaw, w, d, max(2, min(4, int(rise / 3.05) + rng.choice((1, 1, 2)))), ground=rng.choice(("door", "arch"))); rects.append((fx, fy, yaw, w, d)); count += 1
    g3 = np.random.default_rng(314)
    for i, (x, y, z, yaw, w, sg, m) in enumerate(A.street):                    # parked scooters and pots between the doors
        if i % 2 == 0:
            o = w * g3.uniform(-.38, .38); kit.part("pavement", at=(x + o * math.cos(yaw), y + o * math.sin(yaw), z), yaw=yaw, kind=("scooter", "planter", "flowers", "scooter")[i // 2 % 4], seed=i, w=1.8)
    kit.build(A.green); street.finish_shops(A); B.set_env(hour=11.0, wet=0.0, snow=0.0, grime=.22, pixel=36 / (18 / math.tan(math.radians(27.5))) / 2560, gain=.3); A.kit = kit
    print("village", count, "terrace houses,", len(kit.buildings), "in all", kit.stats())


def leaf_material(name, a, b, dry):
    m = bpy.data.materials.get(name)
    if m:
        return m
    from terrain_mat import NT
    m = bpy.data.materials.new(name); m.use_nodes = True; t = m.node_tree; t.nodes.clear(); nt = NT(t); rnd = nt("ShaderNodeObjectInfo", "Random"); tone = nt.attr("tone")
    c = nt.col(nt.ramp(rnd, .1, .9), a, b); c = nt.col(nt.mul(nt.ramp(rnd, .80, .97), .8), c, dry); c = nt.scale(c, nt.lerp(tone, .55, 1.5))
    p = nt("ShaderNodeBsdfPrincipled", None, None, Base_Color=c, Roughness=.55); p.inputs["Specular IOR Level"].default_value = .3
    nt("ShaderNodeOutputMaterial", None, None, Surface=nt("ShaderNodeMixShader", 0, None, _0=.28, _1=p.outputs[0], _2=nt("ShaderNodeBsdfTranslucent", 0, None, Color=nt.scale(c, 1.3)))); return m


def bush(name, seed, r, h, lobes, leaves, size, mat, bark, trunk=0.0, far=False):
    """Lumpy crown of real leaf blades over a dark core, on a forked trunk when trunk > 0 (metres). One mesh, shared by every copy."""
    g = np.random.default_rng(seed); V, F, T, MI = [], [], [], []; n = 0
    c = np.c_[g.normal(0, .55 * r, lobes), g.normal(0, .55 * r, lobes), trunk + h * g.uniform(.18, .80, lobes)]; c[0] = (0, 0, trunk + h * .45); R = r * g.uniform(.26, .60, lobes); R[0] = r * .60
    sq = min(1.0, h / (1.5 * r)); per = np.maximum((leaves * R ** 2 / (R ** 2).sum()).astype(int), 20)
    for q in range(lobes):
        k = per[q]; d = g.normal(size=(k, 3)); d /= np.linalg.norm(d, axis=1)[:, None]; d[:, 2] = np.where(d[:, 2] < -.45, -d[:, 2], d[:, 2])
        rr = R[q] * (.74 + .30 * g.random(k) + .20 * np.sin(d[:, 0] * 5 + q * 2.1) * np.cos(d[:, 1] * 4.3 + q) + .10 * np.sin(d[:, 2] * 11 + q) + .45 * (g.random(k) > .93) * g.random(k)); p = c[q] + d * rr[:, None] * [1, 1, sq]; p[:, 2] = np.maximum(p[:, 2], .02)
        up = d * .7 + g.normal(0, .55, (k, 3)) + [0, 0, .35]; up /= np.linalg.norm(up, axis=1)[:, None]; sd = np.cross(up, g.normal(size=(k, 3))); sd /= np.linalg.norm(sd, axis=1)[:, None]
        L = size * g.uniform(.7, 1.35, k)[:, None]; v = np.stack([p - up * L * .5, p + sd * L * .22, p + up * L * .5, p - sd * L * .22], 1).reshape(-1, 3); V.append(v)
        F.append(np.arange(4 * k).reshape(-1, 4) + n); n += 4 * k; low = np.clip((p[:, 2] - trunk) / h, 0, 1); T.append(np.repeat(np.clip(.25 + .5 * low + g.normal(0, .16, k), 0, 1), 4)); MI.append(np.zeros(k, int))
        a, b = 10, 6; th, ph = np.meshgrid(np.linspace(0, 2 * np.pi, a, endpoint=False), np.linspace(.05, np.pi - .05, b)); o = np.stack([np.cos(th) * np.sin(ph), np.sin(th) * np.sin(ph), np.cos(ph)], -1).reshape(-1, 3)
        V.append(c[q] + o * R[q] * .62 * [1, 1, sq]); f = [(y * a + x, y * a + (x + 1) % a, (y + 1) * a + (x + 1) % a, (y + 1) * a + x) for y in range(b - 1) for x in range(a)]
        F.append(np.array(f) + n); n += a * b; T.append(np.full(a * b, .0)); MI.append(np.zeros(len(f), int))
    if trunk:
        for q in range(min(lobes, 5)):
            pts = np.array([(0, 0, -.4), (c[q][0] * .12, c[q][1] * .12, trunk * .45), (c[q][0] * .5, c[q][1] * .5, trunk * .85), c[q]]); tt = np.linspace(0, 3, 8); P = np.stack([np.interp(tt, range(4), pts[:, i]) for i in range(3)], 1)
            rad = np.linspace(.055, .018, 8) * r * 1.1; a = 7; th = np.linspace(0, 2 * np.pi, a, endpoint=False); V.append((P[:, None] + np.stack([np.cos(th), np.sin(th), 0 * th], 1)[None] * rad[:, None, None]).reshape(-1, 3))
            f = [(y * a + x, y * a + (x + 1) % a, (y + 1) * a + (x + 1) % a, (y + 1) * a + x) for y in range(7) for x in range(a)]; F.append(np.array(f) + n); n += 8 * a; T.append(np.full(8 * a, .5)); MI.append(np.ones(len(f), int))
    me = bpy.data.meshes.new(name); me.from_pydata(np.concatenate(V).tolist(), [], np.concatenate(F).tolist()); me.attributes.new("tone", "FLOAT", "POINT").data.foreach_set("value", np.concatenate(T).astype("f"))
    me.materials.append(mat); me.materials.append(bark); me.polygons.foreach_set("material_index", np.concatenate(MI).astype("i")); me.update(); return me


KEEP = {}            # per clip: which plants stay. The others sink out of sight, so all clips grow the same plants with the same tints.


def scatter(name, meshes, p, scale, g, col, tilt=.12):
    """Copies on the faces of a hidden carrier mesh: position, turn and size per face, geometry stored once."""
    pick = g.integers(0, len(meshes), len(p))
    print(name, len(p))
    for i, me in enumerate(meshes):
        q = p[pick == i]; k = len(q)
        if not k:
            continue
        a = g.random(k) * 6.283; z = g.uniform(*scale, k) / 2; n = np.c_[g.normal(0, tilt, (k, 2)), np.ones(k)]; n /= np.linalg.norm(n, axis=1)[:, None]
        x = np.c_[np.cos(a), np.sin(a), 0 * a]; x -= n * (x * n).sum(1)[:, None]; x /= np.linalg.norm(x, axis=1)[:, None]; y = np.cross(n, x); z = z[:, None]
        v = np.stack([q - x * z - y * z, q + x * z - y * z, q + x * z + y * z, q - x * z + y * z], 1).reshape(-1, 3)
        if KEEP:
            v[np.repeat(~KEEP["fn"](q), 4), 2] -= 900.0                                # sunk, not removed: the tint follows the index
        c = bpy.data.meshes.new(f"{name}_at{i}"); c.from_pydata(v.tolist(), [], np.arange(4 * k).reshape(-1, 4).tolist()); par = bpy.data.objects.new(c.name, c); col.objects.link(par)
        par.instance_type = "FACES"; par.use_instance_faces_scale = True; par.show_instancer_for_render = False; o = bpy.data.objects.new(f"{name}_{i}", me); col.objects.link(o); o.parent = par


def plants(A, quality):
    """Macchia on the rock, olives and lemons on the terraces, cypresses on the skyline, bougainvillea on the street."""
    import vegetation as veg
    from terrain_core import fbm
    surf, land = A.surf, A.land; g = np.random.default_rng(88); L = surf.length; fr, lap = land.fr, land.lap; rects = getattr(A, "rects", [])
    b0, b1 = layout.segment()[2]

    def spots(n, lo, hi, slope, near, zmin=5.0, clump=-1.0, scale=30.0, far=1e9, seed=41):
        """Random ground points of one lap, between lo and hi metres left of the lap axis."""
        a, b = g.random(n) * lap, lo + (hi - lo) * g.random(n); x, y = fr.world(a, b); d, st, _ = land.route_info(x, y); near += 3.9; k = (d < far) & (d > near); x, y, d, st = x[k], y[k], d[k], st[k] % L
        z = land.height(x, y); s = land.slope_deg(x, y); n = len(x)
        ok = (z > zmin) & (s < slope[1]) & (s >= slope[0]) & (fbm(x / scale, y / scale, 3, seed=seed) + g.normal(0, .10, n) > clump) & ~((st > b0 - 3) & (st < b1 + 3) & (d < 14))
        ok &= ~((np.minimum(abs(st - layout.MOUTH), abs(st - layout.EXIT)) < 9) & (d < 13))
        for r in rects:
            c, q = math.cos(r[2]), math.sin(r[2]); u, v = (x - r[0]) * c + (y - r[1]) * q, -(x - r[0]) * q + (y - r[1]) * c; ok &= ~((np.abs(u) < r[3] / 2 + .6) & (v > -.8) & (v < r[4] + .5))
        return np.c_[x, y, z - .06][ok]
    bark = simple("AM_Bark", (.10, .085, .065)); mac = leaf_material("AM_Macchia", (.075, .105, .030), (.15, .175, .055), (.27, .21, .085)); sage = leaf_material("AM_Sage", (.15, .175, .105), (.22, .24, .15), (.29, .23, .11))
    oli = leaf_material("AM_Olive", (.14, .17, .09), (.20, .23, .13), (.21, .21, .11)); oak = leaf_material("AM_Oak", (.060, .092, .025), (.105, .145, .038), (.14, .15, .05))
    near = [bush(f"AM_BushN{i}", 10 + i, .62 + .1 * i, .95 + .2 * (i % 3), 6 + i, 4200, .075, m, bark) for i, m in enumerate((mac, mac, sage, mac))]
    mid = [bush(f"AM_BushM{i}", 30 + i, .72 + .1 * i, 1.15 + .25 * (i % 3), 6 + i % 3, 1700, .125, m, bark) for i, m in enumerate((mac, mac, sage, oak, mac))]
    tree = [bush(f"AM_Tree{i}", 50 + i, 2.1 + .2 * i, 2.7 + .3 * i, 8, 5200, .17, m, bark, trunk=1.5 + .2 * i) for i, m in enumerate((oli, oak, oli, oak))]
    scatter("AM_ScrubNear", near, spots(60000, -170, 200, (0, 78), .9, clump=-.16, scale=7, far=20, seed=42), (.35, 1.05), g, A.green)
    scatter("AM_Scrub", mid, spots(80000, -170, 330, (0, 66), 14, clump=-.16, scale=24), (.5, 1.7), g, A.green)
    scatter("AM_ScrubHigh", mid, spots(26000, 120, 900, (0, 56), 60, clump=-.05, scale=60), (1.8, 4.2), g, A.green)
    import detail
    detail.dry_plants(A, spots, scatter, np.random.default_rng(311), bush, bark); lemons = detail.terraces(A, np.random.default_rng(312))
    if getattr(A, "ledge", None):
        scatter("AM_Ledge", near, np.array(A.ledge), (.45, 1.25), g, A.green, .3)
    scatter("AM_Trees", tree, spots(3400, -130, 380, (0, 42), 7.5, clump=.02, scale=42, seed=43), (.65, 1.35), g, A.green, .05)
    A.wind = veg.Wind(speed=0.0, heading=2.6, loop=60.0); lib = veg.Library(quality=quality, season="summer", wind=A.wind, seed=3, dust=.15, collection=A.green); P = veg.Placements()
    q = spots(420, -120, 260, (0, 38), 7.5, clump=.05, scale=40, seed=44); n = len(q); P = P + veg.Placements(g.choice(["cypress", "lemon"], n, p=[.6, .4]), g.integers(0, 4, n), q, g.random(n) * 6.283, g.uniform(.6, 1.05, n), 0 * q[:, 0], 0 * q[:, 0])
    n = len(lemons); g2 = np.random.default_rng(313)
    if n:
        P = P + veg.Placements(["lemon"] * n, g2.integers(0, 4, n), lemons, g2.random(n) * 6.283, g2.uniform(.62, .85, n), np.zeros(n), np.zeros(n))
    q = spots(260, 25, 300, (0, 40), 22, clump=.05, scale=60, seed=66); n = len(q); P = P + veg.Placements(["stone_pine"] * n, g2.integers(0, 4, n), q, g2.random(n) * 6.283, g2.uniform(.55, .95, n), np.zeros(n), np.zeros(n)); print("pines", n)
    for i, (x, y, z, yaw, w, sg, m) in enumerate(getattr(A, "street", [])):
        if i % 3 != 0:
            c, q = math.cos(yaw), math.sin(yaw); o = w * .22 * (1 if i % 2 else -1)
            P = P + veg.Placements(["bougainvillea_wall"], [i], [[x + c * o + q * .03, y + q * o - c * .03, z + 1.9]], [yaw], [.8], [0.], [0.])
    st = np.linspace(-80, L + 80, 300); cam = np.concatenate([np.asarray(surf.point(st, 1.5)) + q * A.step + [0, 0, 1.4] for q in (-1, 0, 1)])
    from vegetation_scatter import assign_lod
    if KEEP:
        P.pos[~KEEP["fn"](P.pos), 2] -= 900.0                                    # same count, so the library tints the rest alike
    lib.place(P, lod=np.maximum(assign_lod(P, cam, quality), 1), name="AM"); A.veg = lib
    print("plants", len(P), lib.stats())


def simple(name, col, rough=.8, metal=0.0):
    m = bpy.data.materials.get(name)
    if not m:
        m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = (*col, 1); b.inputs["Roughness"].default_value = rough; b.inputs["Metallic"].default_value = metal
    return m


def ferry():
    """Small coastal passenger ferry, 27 m: flared hull, two glazed decks, wheelhouse, rails. Origin at the waterline amidships, bow +Y."""
    white, blue, glass, deck, dark = simple("AM_BoatWhite", (.78, .78, .75), .35), simple("AM_BoatBlue", (.03, .09, .20), .35), simple("AM_BoatGlass", (.02, .03, .035), .08), simple("AM_BoatDeck", (.35, .28, .20)), simple("AM_BoatDark", (.05, .05, .05))
    V, F, MI = [], [], []
    def add(v, f, m):
        n = len(V); V.extend(map(tuple, v)); F.extend([tuple(n + i for i in q) for q in f]); MI.extend([m] * len(f))
    t = np.linspace(-1, 1, 25); half = 3.1 * np.where(t > 0, np.sqrt(np.maximum(1 - np.maximum(t, 0) ** 2.6, 0)), 1 - .06 * t ** 2) + .02; sheer = 1.9 + .9 * np.maximum(t, 0) ** 2; prof = ((.55, -.8, 0), (.80, .0, 0), (.90, .55, 0), (1.0, 1.0, 1))
    ring = np.stack([np.stack([half * a * np.where(t > .6, 1 - (1 - z) * .25 * (t - .6) / .4, 1), 13.5 * t * (1 - .05 * (1 - z)), np.where(z < 1, z * sheer if z > 0 else z + 0 * t, sheer)], 1) for a, z, _ in prof])
    for sg in (1, -1):
        for k in range(3):
            v = np.concatenate([ring[k], ring[k + 1]]) * [sg, 1, 1]; f = [(i, i + 1, i + 26, i + 25)[::sg] for i in range(24)]; add(v, f, 1 if k < 2 else 0)
    top = ring[3]; add(np.concatenate([top * [1, 1, 1], top * [-1, 1, 1]]) - [0, 0, .5], [(i, i + 1, i + 26, i + 25) for i in range(24)], 3); add([*(ring[k][0] for k in range(4)), *(ring[k][0] * [-1, 1, 1] for k in range(3, -1, -1))], [tuple(range(8))], 0)
    def box(x, y0, y1, z0, z1, m, rake=0.0):
        v = [(sx * x, y, z) for z in (z0, z1) for sx, y in ((-1, y0), (1, y0), (1, y1 - (rake if z == z1 else 0)), (-1, y1 - (rake if z == z1 else 0)))]; add(v, [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], m)
    box(2.55, -9.5, 7.6, 1.4, 3.7, 0, 1.2); box(2.58, -8.8, 6.6, 2.35, 3.15, 2, .3); box(2.75, -10.6, 7.0, 3.7, 3.82, 0); box(1.9, 1.2, 5.6, 3.82, 5.9, 0, .9); box(1.93, 1.6, 5.35, 4.7, 5.45, 2, .55); box(2.1, .6, 5.3, 5.9, 6.0, 0); box(2.3, -9.8, -.4, 5.75, 5.83, 0)
    for y in np.arange(-9.6, .1, 1.6):
        for sx in (-1, 1):
            add([(sx * 2.25 + a, y + b, z) for z in (3.8, 5.75) for a, b in ((-.03, -.03), (.03, -.03), (.03, .03), (-.03, .03))], [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], 0)
    for y in np.arange(-9, -.5, 1.3):
        box(1.7, y, y + .45, 3.82, 4.3, 1)
    box(.06, 2.4, 2.55, 6.0, 9.0, 4); box(.7, 2.35, 2.6, 7.6, 7.75, 0); box(.5, -11.8, -11.4, 1.4, 4.2, 4)
    me = bpy.data.meshes.new("AM_Ferry"); me.from_pydata([tuple(map(float, v)) for v in V], [], F)
    for m in (white, blue, glass, deck, dark):
        me.materials.append(m)
    me.polygons.foreach_set("material_index", MI); me.update(); return me


def wake():
    """The white V: churned track astern and two diverging crests, foam broken up in the shader and carried aft with the boat."""
    from terrain_mat import NT
    V, F, A_, n = [], [], [], 0
    d = np.linspace(0, 1, 60) ** 1.5 * 260
    for side, c, w, k in ((0, lambda q: 0 * q, lambda q: 1.6 + q * .028, lambda q: np.exp(-q / 95)), (1, lambda q: 2.4 + q * .30, lambda q: .8 + q * .035, lambda q: .8 * np.exp(-q / 80)), (-1, lambda q: -2.4 - q * .30, lambda q: .8 + q * .035, lambda q: .8 * np.exp(-q / 80))):
        y0 = -11 if side == 0 else 11
        for e, a in ((-1, 0), (0, 1), (1, 0)):
            V.append(np.c_[c(d) + e * w(d), y0 - d, .22 + 0 * d]); A_.append(a * k(d))
        for r in range(2):
            F += [(n + r * 60 + i, n + (r + 1) * 60 + i, n + (r + 1) * 60 + i + 1, n + r * 60 + i + 1) for i in range(59)]
        n += 180
    m = bpy.data.materials.new("AM_Wake"); m.use_nodes = True; t = m.node_tree; t.nodes.clear(); nt = NT(t); q = nt("ShaderNodeTexCoord", "Object"); a = nt.attr("foam")
    no = nt("ShaderNodeTexNoise", 0, None, Vector=q, Scale=.8, Detail=5.0, Roughness=.65); al = nt.ramp(nt.add(nt.mul(a, 1.1), nt.sub(nt.mul(no, .9), .62)), .05, .55)
    nt("ShaderNodeOutputMaterial", None, None, Surface=nt("ShaderNodeMixShader", 0, None, _0=al, _1=nt("ShaderNodeBsdfTransparent", 0), _2=nt("ShaderNodeBsdfPrincipled", 0, None, Base_Color=(.80, .84, .85), Roughness=.7)))
    me = bpy.data.meshes.new("AM_Wake"); me.from_pydata(np.concatenate(V).tolist(), [], F); me.attributes.new("foam", "FLOAT", "POINT").data.foreach_set("value", np.concatenate(A_).astype("f")); me.materials.append(m); me.update(); return me


FERRY = (582.3, 472.4)            # where it sails at t = 0 in lap metres; it covers exactly one lap of coast in 60 s (about 18 knots)
ONCOMING = (("compact", 46.0, 11, (.62, .60, .55)), ("van", 28.0, 5, (.70, .70, .68)), ("sedan", 56.5, 8, (.05, .10, .16)), ("classic", 37.5, 3, (.34, .015, .012)))      # kind, phase s, seed, paint


class Classic:
    """The 1960s-style racer behind the same few calls as a traffic vehicle."""
    R, spec = .32, {"wheelbase": 2.4}
    def __init__(self, col, paint, name="AM_Classic", seed=3):
        import supercars
        self.root, self._pose = supercars.build("classic", colour=paint, finish="dusty", lamps="off", lod=0, seed=seed, name=name, collection=col)
    def place(self, pos, heading, pitch=0.0, roll=0.0, steer=0.0, wheel=0.0):
        self.root.location = pos; self.root.rotation_euler = (pitch, roll, heading); self._pose(distance=wheel * self.R, steer=steer)
    def set_lamps(self, drl=0, head=0, tail=0, **k):
        self._pose(head=head, tail=tail, **k)


def life(A, quality):
    import street, traffic
    A.hooks, A._movers = [], []; surf = A.surf; L = surf.length; step = A.step; col = bpy.data.collections.new("AM_Life"); bpy.context.scene.collection.children.link(col)
    fo = bpy.data.objects.new("AM_FerryBoat", ferry()); wk = bpy.data.objects.new("AM_FerryWake", street.wake("AM_FerryWake", 12.0, -11.0, 520, .34, 9.5, 230)); col.objects.link(fo); col.objects.link(wk); wk.parent = fo; A._movers.append(fo); w = 2 * math.pi / 60
    def sail(t, s, f):
        p = np.array([*FERRY, 0.0]) + step * t / 60; n = np.array([step[1], -step[0], 0]) / np.hypot(*step[:2]); lat = 22 * math.sin(w * t); dl = 22 * w * math.cos(w * t); p = p + n * lat; v = step / 60 + n * dl
        fo.location = (p[0], p[1], .06 * math.sin(w * 11 * t)); fo.rotation_euler = (.006 * math.sin(w * 13 * t), .012 * math.sin(w * 9 * t + 1), math.atan2(-v[0], v[1]))
    A.hooks.append(sail)
    # small boats at anchor in the cove
    g = np.random.default_rng(4); hull = bpy.data.meshes.new("AM_Gozzo"); t = np.linspace(-1, 1, 15); h = 1.05 * np.sqrt(np.maximum(1 - np.abs(t) ** 2.4, 0)) + .02; z = .55 + .25 * t ** 2
    V = [(sg * h[i] * a, 3.1 * t[i], zz) for a, zz_ in ((.55, -.3), (1.0, None), (.86, None), (.8, .18)) for sg in (1, -1) for i in range(15) for zz in [(z[i] if zz_ is None else zz_)]]
    F = [(b + i, b + i + 1, b + 30 + i + 1, b + 30 + i)[::(1 if s_ == 0 else -1)] for k in range(3) for s_ in (0, 1) for b in [k * 30 + s_ * 15] for i in range(14)] + [(90 + i, 91 + i, 106 + i, 105 + i) for i in range(14)]
    hull.from_pydata(V, [], F); hull.materials.append(simple("AM_BoatWhite", (.78, .78, .75), .35)); hull.materials.append(simple("AM_BoatBlue", (.03, .09, .20), .35)); hull.materials.append(simple("AM_BoatDeck", (.35, .28, .20))); hull.polygons.foreach_set("material_index", [1 if i < 28 else 0 if i < 84 else 2 for i in range(len(F))]); hull.update()
    n = 0
    while n < 13:
        x, y = g.uniform(105, 330), g.uniform(255, 480)
        if A.land.ground(x, y) < -2.2 and math.hypot(x - layout.SPUR[0], y - layout.SPUR[1]) < 150:
            o = bpy.data.objects.new(f"AM_Gozzo_{n}", hull); A.lap.objects.link(o); o.location = (x, y, .02); o.rotation_euler = (0, 0, 2.2 + g.normal(0, .3)); o.scale = (g.uniform(.85, 1.25),) * 3; n += 1
    street.runabouts(A); street.gulls(A)
    # oncoming traffic: the car's own speed profile, driven the other way, so it slows for the bends and closes after 60 s
    lp = np.load(os.path.join(A.track_dir, "loop.npz")); fr, sg_ = lp["frame"], lp["s"]
    def station(t):
        k = math.floor(t / 60); return float(np.interp((t - 60 * k) * 30, fr, sg_)) + k * L
    lib = traffic.Library(collection=col, quality="final" if quality == "final" else "draft")
    def oncoming(v, ph, shift=0.0):
        """Drives v down the opposite lane; it meets the car at ph/2 and ph/2 + 30 seconds."""
        A._movers.append(v.root); parts = [v.root, *v.root.children_recursive]; shown = {o: o.hide_render for o in parts}; wb = v.spec["wheelbase"] if isinstance(v.spec, dict) and "wheelbase" in v.spec else 2.6; turns = round(L / v.R / (2 * math.pi)) * 2 * math.pi
        def drive(t, s, f):
            q = station(ph - t); k = math.floor((q - (s - 70)) / L); q -= k * L; u = float(surf.lane_center("L1", q % L)) + shift; a, b = (np.asarray(surf.point(x, u)) for x in (q, q + wb)); d = a - b
            v.place(tuple(b), math.atan2(-d[0], d[1]), pitch=math.atan2(d[2], math.hypot(d[0], d[1])), wheel=-station(ph - t) / L * turns); a_ = q % L
            v.set_lamps(drl=1, head=1 if layout.MOUTH - 25 < a_ < layout.EXIT + 25 else 0, tail=1 if layout.MOUTH < a_ < layout.EXIT else 0)
            gone = q - (s - 70) < 1.5 or q - (s - 70) > L - 1.5 or (A.clip == "departure" and (t > 5 or layout.MOUTH - 5 < a_ < layout.EXIT + 5)) or (A.clip == "arrival" and (s < layout.EXIT - 4 or layout.MOUTH - 5 < a_ < layout.EXIT + 5))
            for o in parts:
                o.hide_render = shown[o] or gone
        A.hooks.append(drive)
    A.oncoming, A.station, A.traffic = oncoming, station, lib
    for i, (kind, ph, seed, paint) in enumerate(ONCOMING):
        oncoming(Classic(col, paint) if kind == "classic" else lib.spawn(kind, name=f"AM_On{i}", seed=seed, lod=1, paint=paint, dirt=.35), ph)
    # people on the street
    if getattr(A, "street", None):
        import people
        spots = []
        for i, (x, y, z, yaw, w_, sg, m) in enumerate(A.street):
            if i % 2 == 0:
                c, q = math.cos(yaw), math.sin(yaw); spots.append((x + q * .5 + c * w_ * .28, y - c * .5 + q * w_ * .28, z, yaw + math.pi + g.uniform(-.9, .9)))
        cr = people.add_actors(people.plan_idle(spots, seed=6, season="summer"), col, camera=(130.0, 440.0, 27.0)); A.hooks.append(lambda t, s, f: cr.pose((t % 60) * 30 + 1))
        print("people", len(spots)); street.street_life(A, quality)
        if hasattr(A, "stores"):
            A.hooks.append(lambda t, s, f: A.stores.pose((t % 60) * 30 + 1))


def far(A, quality):
    """Open sea out to the haze and the next capes of the coast, carried along with the car by exactly one lap per loop."""
    m = bpy.data.objects.get("AM_Water")
    rim = np.linspace(0, 2 * np.pi, 97)[:-1]; R = [0, 2000, 6000, 40000]; V = [(r * math.cos(a), r * math.sin(a), -.9) for r in R[1:] for a in rim]; F = [(j * 96 + i, (j + 1) * 96 + i, (j + 1) * 96 + (i + 1) % 96, j * 96 + (i + 1) % 96) for j in range(2) for i in range(96)]
    me = bpy.data.meshes.new("AM_OpenSea"); me.from_pydata(V, [], F); k = len(V); [me.attributes.new(n, "FLOAT", "POINT").data.foreach_set("value", np.full(k, v, "f")) for n, v in (("depth", 200.0), ("lost", .10), ("foam", 0.0), ("rise", 0.0), ("speed", 0.0))]
    if m:
        me.materials.append(m.data.materials[0]); o = bpy.data.objects.new("AM_OpenSea", me); A.far.objects.link(o)
    n = np.array([A.step[1], -A.step[0], 0]) / np.hypot(*A.step[:2]); al = A.step / np.hypot(*A.step[:2]); g = np.random.default_rng(9); from terrain_core import fbm
    capes = []
    for j, (a, b, len_, h) in enumerate(((5200, 900, 3600, 520), (8200, 2600, 5200, 760), (12500, 5200, 7600, 980))):
        U, W_ = np.meshgrid(np.linspace(0, 1, 90), np.linspace(-1, 1, 40)); ridge = h * (1 - U) ** .8 * (.75 + .5 * fbm(U * 5, U * 0 + j, 4, seed=j)) ; zz = ridge * np.maximum(1 - np.abs(W_) ** 1.15, 0) * (1 + .5 * fbm(U * 14, W_ * 5, 5, seed=60 + j, ridged=True)) - 8
        p = al * a + n * b * 0; P = p + (U[..., None] * (n * len_ + al * 500) - n * 2600) + al * (W_ * (900 + 500 * (1 - U)))[..., None]; P[..., 2] = zz; I = np.arange(90 * 40).reshape(40, 90)
        f = np.stack([I[:-1, :-1], I[:-1, 1:], I[1:, 1:], I[1:, :-1]], -1).reshape(-1, 4); c = mesh(f"AM_Cape{j}", P.reshape(-1, 3), f.tolist(), simple("AM_FarRock", (.115, .125, .080), .95), A.far, smooth_=True); capes.append(c)
    import street
    street.clouds(A)
    A.hooks = getattr(A, "hooks", []) + getattr(A, "fades", []); base = [(o, o.location.copy()) for o in A.far.objects]; run = lambda t, s, f: [setattr(o, "location", b + Vector(A.step * (t / 60))) for o, b in base]
    A.hooks = getattr(A, "hooks", []) + [run]


def link(A, objs, quality):
    """Departure and arrival: the headland tunnel is replaced by the long one that ends (or starts) in the shared dark middle."""
    import re, road
    surf = A.surf; out = A.clip == "departure"; starts = sorted({int(m.group(1)) for n in objs for m in [re.match(r"W992_amalfi_loop_Road_(\d+)$", n)] if m}); import road_mesh as rm
    ch = [(a, b) for a, b, _ in rm.chunks(surf, None, None)]; a0 = min(b for a, b in ch if b > layout.MOUTH + 1); b0 = max(a for a, b in ch if a < layout.EXIT - 1)
    for n, o in list(objs.items()):
        c = o.matrix_world.translation; s = float(np.atleast_1d(surf.project(np.array([c.x]), np.array([c.y]))[0])[0]) % surf.length
        if a0 < s < b0 or (not out and s < a0):                                       # the arrival tunnel runs through where the loop's entrance stands
            bpy.data.objects.remove(o)
    if not out:
        for o in [o for o in A.lap.objects if o.name.startswith("AM_MouthIn")]:
            bpy.data.objects.remove(o)
    D = A.meta["clips"][A.clip]["distance"]; sj = float(np.load(os.path.join(A.track_dir, "loop.npz"))["s"][4 + 720 * 2]) if not out else 0.0
    at = a0 if out else b0; f = surf.frame(at); p = np.asarray(surf.point(at, 0.0)); fw = np.array([-math.sin(f["yaw"]), math.cos(f["yaw"]), 0.0]); n = (D - a0) if out else (D - (sj - b0)); m = 0.0 if out else n
    # the straight bore leaves the headland and crosses open slopes that this clip never shows: no ground or plants inside it
    way, rt = fw * (1 if out else -1), np.array([math.cos(f["yaw"]), math.sin(f["yaw"]), 0.0])
    def inside(q, wide_=7.6, low=-2.5):
        r = np.asarray(q, float) - p; u, w = r @ way, r @ rt; return (u > 6) & (u < (n + 135 if out else n + 70)) & (np.abs(w) < wide_) & (r[:, 2] > low) & (r[:, 2] < 9.5)
    gate = np.asarray(surf.point(layout.MOUTH, 0.0))[:2]
    KEEP["fn"] = lambda q: ~inside(q, 13.0, -9.0) & (out | (np.hypot(q[:, 0] - gate[0], q[:, 1] - gate[1]) > (0 if out else 16)))
    import bmesh
    for ob in [o for o in A.lap.objects if o.name.startswith("AM_Land") and o.type == "MESH"]:
        bm = bmesh.new(); bm.from_mesh(ob.data); bm.verts.ensure_lookup_table(); M_ = np.array(ob.matrix_world); fs = list(bm.faces)
        c = np.array([v.co for v in bm.verts]) @ M_[:3, :3].T + M_[:3, 3]; r = c - p; u, w, z_ = r @ way, r @ rt, r[:, 2]; dead = []
        far_ = np.flatnonzero((u > 0) & (u < 260) & (np.abs(w) < 14)); near_ = set(far_.tolist())
        for fc in fs:
            k_ = [v.index for v in fc.verts]
            if near_.intersection(k_) and u[k_].max() > 6 and u[k_].min() < (n + 135 if out else n + 70) and w[k_].min() < 7.6 and w[k_].max() > -7.6 and z_[k_].max() > -2.5 and z_[k_].min() < 9.5:
                dead.append(fc)
        bmesh.ops.delete(bm, geom=dead, context="FACES"); bm.to_mesh(ob.data); bm.free(); print("bore clears", len(dead), "ground faces")
    base = {k: v for k, v in layout.segment()[0].items() if k in ("location", "traffic_side", "ego_lane", "shoulder", "speed_limit", "surface", "marking_style", "seed", "crown", "edges", "roughness")}
    st = np.linspace(0, n, max(6, int(n / 14))); pts = p + fw * (st if out else st - n)[:, None]
    wide = [[0, 3.0], [4, 3.0], [34, 0.0]] if out else [[0, 0.0], [n - 34, 0.0], [n - 4, 3.0]]
    seg = dict(base, id="amalfi_" + A.clip, control_points=pts.tolist(), bank=0, entry={"tangent": fw.tolist()}, exit={"tangent": fw.tolist()}, drain_spacing=0,
               lanes=[{"id": "L1", "width": wide, "dir": -1, "use": .7}, {"id": "R1", "width": 3.0, "dir": 1, "use": .8}],
               tunnels=[{"id": "link", "role": "link_out" if out else "link_in", "s0": 0.0, "s1": n, "lining": "rock", "portal": "headwall", "portal_material": "Stone", "lamp": "strip_cool"}])
    S = road.Surface(road.Segment(seg)); print("link", A.clip, "from %.1f, %.1f m, mouth %.1f" % (at, n, m), road.validate(S))
    import tunnel_build
    A.linkcol = bpy.data.collections.new("AM_Link"); bpy.context.scene.collection.children.link(A.linkcol)
    tunnel_build.build_link(S, collection=A.linkcol, materials=materials(), quality=quality, light_scale=2.0, continuation=False)
    tunnel_build._beyond(S, S.seg.tunnels[0], np.zeros(3), A.linkcol, 1.0, None, None)      # past the join the lamps are the neighbour's: library strength
    glow = [(k_, k_.default_value) for m_ in bpy.data.materials if "TL_Outside" in m_.name for nd in m_.node_tree.nodes if nd.type == "EMISSION" for k_ in [nd.inputs["Strength"]]] if out else []
    if out and not glow:
        raise RuntimeError("no daylight card found past the join")
    def dawn(t, s_, f_):                                                              # the loop's bent tunnel shows no daylight, so it comes up slowly
        for k_, v_ in glow:
            k_.default_value = v_ * float(layout.smooth(1.0, 6.5, t))
    A.fades = [dawn]


def mouths(A, objs):
    """Set both mouths into the headland: the library's flat headwall goes, its dressed arch stays, rubble facing follows the arch and runs
    into bulging limestone that leans back into the slope. Shrubs root along the ledge (plants())."""
    import bmesh, tunnel
    from terrain_core import fbm
    import terrain_mat
    surf = A.surf; t = surf.seg.tunnels[0]; sp = tunnel.spec(surf, t); bore = tunnel.Bore(surf, sp); A.ledge = []; st = masonry("AM_Portal", 2.6, (.52, .46, .36), .04); rock = terrain_mat.material("limestone", A.step[:2])
    for tag, s0, d in (("In", layout.MOUTH, -1), ("Out", layout.EXIT, 1)):
        one = np.array([s0]); U, Z, _ = bore.outline(one); U, Z = U[0], Z[0]; top = float(Z.max()); cu = float(U.min() + U.max()) / 2; W = float(U.max() - U.min()) / 2
        o0 = bore.world(one, np.array([[cu]]), np.array([[0.0]]))[0, 0]; yaw = float(surf.frame(s0)["yaw"]); rt = np.array([math.cos(yaw), math.sin(yaw), 0]); out = np.array([-math.sin(yaw), math.cos(yaw), 0]) * d; up = np.array([0, 0, 1.0])
        ring = np.hypot(U - cu, Z - top * .42); ang = np.unwrap(np.arctan2(Z - top * .42, U - cu))
        for ob in objs.values():
            if ob.type != "MESH" or "_Tunnel_" not in ob.name:
                continue
            bm = bmesh.new(); bm.from_mesh(ob.data); Mx = np.array(ob.matrix_world); dead = []
            for f in bm.faces:
                c = Mx[:3, :3] @ np.array(f.calc_center_median()) + Mx[:3, 3] - o0; a, u, z = c @ out, c @ rt, c[2]
                if -1.3 < a < .6 and (abs(u) > W + .62 or z > top + .62 or np.hypot(u, z - top * .42) > np.interp(math.atan2(z - top * .42, u) % (2 * math.pi) if math.atan2(z - top * .42, u) > -1.6 else 0, ang % (2 * math.pi), ring) + .62) and z > -1.6:
                    dead.append(f)
            bmesh.ops.delete(bm, geom=dead, context="FACES"); bm.to_mesh(ob.data); bm.free()
        # outline grown by the dressed ring, then rays outward
        c0 = np.array([0, top * .42]); H = np.stack([U - cu, Z], 1); n = H - c0; n[[0, -1], 1] = 0; n /= np.linalg.norm(n, axis=1)[:, None]; q = np.r_[0, np.cumsum(np.hypot(*np.diff(H, axis=0).T))]; k = np.linspace(0, q[-1], 110)
        H, n = (np.stack([np.interp(k, q, v[:, i]) for i in (0, 1)], 1) for v in (H, n)); H[:, 1] = np.maximum(H[:, 1], 0); n /= np.linalg.norm(n, axis=1)[:, None]
        def patch(name, r, off, mat, attrs):
            P = [o0 + (H[:, :1] + n[:, :1] * q_[:, None]) * rt + (H[:, 1:] + n[:, 1:] * q_[:, None]) * up + of[:, None] * out for q_, of in zip(r, off)]; m, w = len(r), 110
            f = [(i * w + j, i * w + j + 1, (i + 1) * w + j + 1, (i + 1) * w + j)[::d] for i in range(m - 1) for j in range(w - 1)]
            for i in range(m):
                P[i][:, 2] = np.where(np.arange(w) % (w - 1) == 0, P[i][:, 2] - 1.5, P[i][:, 2])
            ob = mesh(name, np.concatenate(P), f, mat, A.lap, smooth_=attrs)
            for a_ in ("rock", "scree", "sand", "moss", "grass", "snow", "wet") if attrs else ():
                ob.data.attributes.new(a_, "FLOAT", "POINT").data.foreach_set("value", np.full(m * w, .92 if a_ == "rock" else .08 if a_ == "grass" else 0, "f"))
            return np.stack(P)
        th = k / 3.0; edge = 1.5 + .7 * fbm(th * 1.3, 0 * th + d, 3, seed=5) + .9 * np.sin(np.linspace(0, math.pi, 110)) ** 4; r = [.42 + (edge - .42) * v for v in np.linspace(0, 1, 6)]
        patch(f"AM_Mouth{tag}_Facing", r, [np.full(110, .06 + .03 * v) for v in range(6)], st, False)
        V = np.linspace(0, 1, 46); rim = 7.5 + 5.5 * fbm(th * .9 + 7, 0 * th + d, 4, .6, seed=8) + 2.5 * fbm(th * 4, 0 * th + d, 3, seed=9); R = [edge - .25 + rim * v ** 1.2 for v in V]
        off = []
        for v, rr in zip(V, R):
            x, z = H[:, 0] + n[:, 0] * rr, H[:, 1] + n[:, 1] * rr; big = fbm(x / 4.2, z / 3.1, 5, .55, seed=21 + d); fine = fbm(x / 1.1, z / .8, 4, seed=31 + d); w = layout.smooth(0, .08, v)
            off.append(-.10 + w * (.55 + 1.5 * big + .40 * fine) + .5 * layout.smooth(.0, .2, v) - 11 * v ** 1.45)
        P = patch(f"AM_Mouth{tag}_Rock", R, off, rock, True); g = np.random.default_rng(12 + d)
        for _ in range(60):
            i, j = int(g.uniform(5, 32)), int(g.uniform(20, 90)); A.ledge.append(P[i, j] - out * .1)


def shoals(mat):
    """Turquoise over the pale shelf, deep blue beyond it, darker where weed grows on the bottom."""
    from terrain_mat import NT
    t = mat.node_tree; nt = NT(t); bs = next(n for n in t.nodes if n.type == "BSDF_PRINCIPLED"); src = bs.inputs["Base Color"].links[0].from_socket
    d = nt.attr("depth"); weed = nt("ShaderNodeTexNoise", 0, None, Vector=nt("ShaderNodeTexCoord", "Object"), Scale=.028, Detail=5.0, Roughness=.6)
    f = nt.mul(nt.ramp(d, 13.0, 1.5), nt.ramp(weed, .60, .44, .45, 1.0)); lit = nt.col(nt.ramp(d, 6.0, .8), (.010, .175, .215), (.060, .400, .370))
    t.links.new(nt.col(f, src, lit), bs.inputs["Base Color"])
    # cat's paws and slicks: the breeze roughens the water in long patches
    P = nt.v("MULTIPLY", nt("ShaderNodeVectorRotate", 0, dict(rotation_type="Z_AXIS"), Vector=nt("ShaderNodeTexCoord", "Object"), Angle=.7), (.004, .022, 0)); w = nt("ShaderNodeTexNoise", 0, None, Vector=P, Scale=1.0, Detail=6.0, Roughness=.62, Distortion=.6)
    for nd in [n for n in t.nodes if n.type in ("BSDF_PRINCIPLED", "BSDF_GLOSSY")]:
        q = nd.inputs["Roughness"]; r = q.links[0].from_socket if q.links else q.default_value; t.links.new(nt.add(r, nt.ramp(w, .42, .60, 0, .13)), q)


def grade(A):
    if hasattr(A, "water_ob"):
        shoals(A.water_ob.data.materials[0])
    v = A.sc.view_settings; v.view_transform = "AgX"; v.look = "AgX - Medium High Contrast"; v.gamma = 1.0
    cy = A.sc.cycles; cy.max_bounces, cy.diffuse_bounces, cy.glossy_bounces, cy.transmission_bounces, cy.transparent_max_bounces = 6, 3, 4, 4, 28
    cy.sample_clamp_indirect = 6.0; cy.volume_bounces = 2; cy.caustics_reflective = cy.caustics_refractive = False


def after_haze(A):
    for o in list(A.lap.all_objects) + list(A.green.all_objects) + list(A.far.objects):              # the coast never deforms: no second copy of it for motion blur
        o.cycles.use_motion_blur = False
    for o in bpy.data.collections["P992"].all_objects:                              # rigid parts: they move and spin, their shape does not change
        o.cycles.use_deform_motion = False
    A.sc.render.use_simplify = True; A.sc.cycles.texture_limit_render = "2048"
    A.sc.cycles.debug_use_compact_bvh = True
