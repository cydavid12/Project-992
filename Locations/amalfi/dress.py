"""Everything that stands beside the Amalfi road: parapets, village, plants, life, far coast, grade."""
import math, os, random
import bpy
import numpy as np
from mathutils import Matrix, Vector
import layout, road_build

EV = 0.75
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
    a = road_build.material("AsphaltWorn", "amalfi", 1.0); q = a.copy(); q.name = "AM_Asphalt"; t = q.node_tree
    for n in list(t.nodes):
        if n.type == "BSDF_PRINCIPLED":
            s = n.inputs["Base Color"]; src = s.links[0].from_socket if s.links else None
            if src:
                mx = t.nodes.new("ShaderNodeVectorMath"); mx.operation = "MULTIPLY"; mx.inputs[1].default_value = (1.62, 1.50, 1.34); t.links.new(src, mx.inputs[0]); t.links.new(mx.outputs[0], s)
    wall = masonry("AM_Portal", 2.6, (.52, .46, .36), .04)
    return {"AsphaltWorn": q, "Stone": wall, "StoneDressed": masonry("AM_Dressed", 3.4, (.56, .51, .42), .02, "white_sandstone_bricks")}


def parapets(A):
    """Low rubble walls with a rounded mortar cap on the sea side, a retaining wall at the foot of the rock on the other."""
    surf = A.surf; st = masonry("AM_Parapet", 2.1, (.50, .44, .345)); L = surf.length
    side = lambda q: (lambda s: (1 if q == "right" else -1) * (np.asarray(surf.side(q, s)["gutter"]) + .16))
    wall = [(0, -.7), (.0, .60), (.03, .66), (.10, .70), (.32, .70), (.39, .66), (.42, .60), (.42, -3.2)]
    b0, b1 = layout.segment()[2]
    runs = [(-.0, layout.MOUTH - 1.2), (layout.EXIT + 1.2, b0), (b0, b1), (b1, layout.MARK["village"][0] - 6), (layout.MARK["village"][0] + 40, L)]
    for i, (a, b) in enumerate(runs):
        a, step = a, 9.0
        k = max(1, round((b - a) / step)); e = np.linspace(a, b, k + 1)
        for j in range(k):                                                             # drain gaps between 9 m lengths
            g = .16 if j else 0
            v, f, uv = sweep(surf, e[j] + g, e[j + 1], side("right"), wall, .75, .012, i * 100 + j); mesh(f"AM_Parapet_{i}_{j}", v, f, st, A.lap, uv)
    v, f, uv = sweep(surf, b0, b1, side("left"), wall, .75, .012, 77); mesh("AM_ParapetBridgeL", v, f, st, A.lap, uv)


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
    kit = B.Kit("amalfi", seed=44, route=route[(st > 200) & (st < 640)]); rects = A.rects = []
    house = lambda x, y, z, yaw, w, d, fl, **k: kit.add("amalfi", at=(x, y, z), yaw=yaw, width=w, depth=d, floors=fl, floor_h=3.05, tint=rng.choice(TINTS), accent=rng.choice(BLUES),
                                                        roof=k.pop("roof", rng.choice(("terrace", "terrace", "terrace", "tile", "vault"))), blank=("back",), use="home", lit=.0, **k)
    # street fronts
    for side, s0, s1 in (("left", M["village"][0] - 16, M["village2"][1] + 6), ("right", M["village"][0] + 8, M["village2"][1] + 2)):
        s = s0; sg = -1 if side == "left" else 1
        while s < s1:
            w = rng.uniform(6.2, 9.5); m = s + w / 2; f = {k: float(v) for k, v in surf.frame(m).items() if np.ndim(v) == 0}
            o = float(surf.side(side, m)["gutter"]) + (1.15 if side == "left" else 1.35); bow = 3.6 ** 2 * abs(f["kappa"]) / 2 if f["kappa"] * sg < 0 else 0
            x, y, z = np.asarray(surf.point(m, sg * o)); yaw = f["yaw"] + (math.pi / 2 if sg > 0 else -math.pi / 2)
            x, y = x + sg * math.cos(f["yaw"]) * bow, y + sg * math.sin(f["yaw"]) * bow
            if _fits(rects, x, y, yaw, w - .3, 7.5, -.25):
                house(x, y, z - .02, yaw, w - .08, 7.5, rng.choice((2, 3, 3)) if sg < 0 else rng.choice((1, 2, 2)), ground=rng.choice(("arch", "arch", "door")), roof="terrace"); rects.append((x, y, yaw, w, 7.5))
            s += w
    # church on the crest of the spur
    cx, cy = layout.SPUR[0] - 8, layout.SPUR[1] + 4; yaw = B.face(cx, cy, 95, 270); z = float(land.ground(cx, cy))
    kit.add("amalfi_church", at=(cx, cy, z - 2.5), yaw=yaw, tint=(.74, .60, .38)); rects.append((cx, cy, yaw, 20, 25))
    # terraces of houses, lowest first
    mid = np.asarray(surf.point((M["village"][0] + M["village2"][1]) / 2, 0.0))[:2]
    n = 9000; g = np.random.default_rng(5); X = np.r_[g.normal(layout.SPUR[0], 34, n), g.normal(mid[0], 62, n)]; Y = np.r_[g.normal(layout.SPUR[1], 34, n), g.normal(mid[1] + 18, 58, n)]
    h = lambda x, y: land.ground(x, y); Z = h(X, Y); e = 5.0; gx, gy = (h(X + e, Y) - h(X - e, Y)) / (2 * e), (h(X, Y + e) - h(X, Y - e)) / (2 * e); sl = np.hypot(gx, gy)
    dist = land.route_info(X, Y)[0]; ok = (Z > 4.5) & (Z < 78) & (sl > .12) & (sl < 1.25) & (dist > 9.5)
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
    B_objs = kit.build(A.lap); B.set_env(hour=11.0, wet=0.0, snow=0.0, grime=.55); A.kit = kit
    print("village", count, "terrace houses,", len(kit.buildings), "in all", kit.stats())


def plants(A, quality):
    """Macchia on the rock, terraces of lemons and olives, cypresses and umbrella pines on the skyline, bougainvillea on the street."""
    import vegetation as veg
    surf, land = A.surf, A.land; g = np.random.default_rng(88); L = surf.length; P = veg.Placements()
    st = np.linspace(-80, L + 80, 460); path = np.asarray(surf.point(st, 1.5)) + [0, 0, 1.4]; fr = land.fr; lap = land.lap
    rects = getattr(A, "rects", [])

    def spots(n, lo, hi, slope, near, zmin=5.0, clump=0.0, scale=30.0, power=1.0):
        """Random ground points of one lap; lo..hi metres to the right (-) or left (+) of the lap axis."""
        a, b = g.random(n) * lap, lo + (hi - lo) * g.random(n) ** power; x, y = fr.world(a, b); z = land.height(x, y); d = land.route_info(x, y)[0]; s = land.slope_deg(x, y)
        ok = (z > zmin) & (s < slope[1]) & (s >= slope[0]) & (d > near)
        if clump:
            from terrain_core import fbm
            ok &= fbm(x / scale, y / scale, 3, seed=41) + g.normal(0, .12, n) > clump
        for r in rects:
            c, q = math.cos(r[2]), math.sin(r[2]); u, v = (x - r[0]) * c + (y - r[1]) * q, -(x - r[0]) * q + (y - r[1]) * c; ok &= ~((np.abs(u) < r[3] / 2 + .7) & (v > -.9) & (v < r[4] + .5))
        return np.c_[x, y, z][ok]

    def add(p, names, weights, scale, sink=.05):
        nonlocal P
        n = len(p); sp = g.choice(names, n, p=np.array(weights) / sum(weights)); q = p.copy(); q[:, 2] -= sink
        P = P + veg.Placements(sp, g.integers(0, 6, n), q, g.random(n) * 6.283, g.uniform(*scale, n), g.random(n) * .1, g.random(n) * 6.283)
    k = .5 if quality == "draft" else 1.0
    add(spots(int(30000 * k), -170, 330, (0, 58), 2.6, clump=-.12, scale=26), ["scrub_thorn", "scrub_salt", "olive"], [.50, .46, .04], (.55, 1.15), .12)
    add(spots(int(9000 * k), -170, 120, (0, 66), 2.0, clump=.02, scale=9), ["scrub_salt", "scrub_thorn", "grass_tussock"], [.5, .25, .25], (.45, .9), .1)
    add(spots(2600, -120, 240, (0, 40), 6.0, clump=.05, scale=45), ["olive", "lemon", "cypress", "stone_pine"], [.42, .30, .14, .14], (.65, 1.05), .25)
    A.wind = veg.Wind(speed=3.0, heading=2.6, t0=0.0, loop=60.0)
    lib = veg.Library(quality=quality, season="summer", wind=A.wind, seed=3, dust=.15, collection=A.lap)
    cam = np.concatenate([path[::2] + q * A.step for q in (-1, 0, 1)])
    # bougainvillea over the street fronts
    for i, r in enumerate(rects[:26]):
        if i % 4 == 1:
            c, q = math.cos(r[2]), math.sin(r[2]); o = r[3] * .22 * (1 if i % 8 == 1 else -1); z = float(surf.height(r[0], r[1]))
            P = P + veg.Placements(["bougainvillea_wall"], [i], [[r[0] + c * o + q * .03, r[1] + q * o - c * .03, z + 1.9]], [r[2]], [.85], [0.], [0.])
    lib.place(P, camera_path=cam, name="AM"); A.veg = lib
    print("plants", len(P), lib.stats())


def life(A, quality):
    pass


def far(A, quality):
    pass


def link(A, objs, quality):
    pass


def grade(A):
    v = A.sc.view_settings; v.view_transform = "AgX"; v.look = "AgX - Medium High Contrast"; v.gamma = 1.0
    cy = A.sc.cycles; cy.max_bounces, cy.diffuse_bounces, cy.glossy_bounces, cy.transmission_bounces, cy.transparent_max_bounces = 6, 3, 4, 4, 16
    cy.sample_clamp_indirect = 6.0; cy.caustics_reflective = cy.caustics_refractive = False


def after_haze(A):
    pass
