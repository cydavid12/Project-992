"""Village street, sea traffic, birds and the small moving things of the Amalfi lap (second pass)."""
import math
import bpy
import numpy as np
import layout
from dress import mesh, simple

SHOPS = (("left", 1, "gelateria"), ("left", 4, "ceramics"), ("left", 7, "bar"), ("right", 1, "lemons"), ("right", 4, "tabacchi"))     # side, number of the front, kind
INSET = dict(bar=2.7)


class Mute:
    """Swallows a kit call but keeps its place in the kit's count, so that every seeded draw behind it stays as it was."""
    def __init__(self, kit): self.kit = kit
    def add(self, *a, **k): return None                                   # the house over the shop takes this number
    def part(self, *a, **k): self.kit._n += 1


def shop_at(A, side, n, w):
    """The shop that takes over front `n`, if it fits."""
    import stores, stores_places  # noqa: F401
    k = next((q for sd, i, q in SHOPS if sd == side and i == n), None)
    return k if k and stores.SIZE[k][0] <= w + .4 else None


def open_shop(A, kit, kind, x, y, z, yaw, tint, accent, floors):
    """A real room in the front, a house on top, and no hillside inside it."""
    import bmesh, stores
    if not hasattr(A, "stores"):
        A.stores = stores.Street("amalfi", seed=5)
    q = INSET.get(kind, .75); x, y = x - math.sin(yaw) * q, y + math.cos(yaw) * q; s = A.stores.add(kind, (x, y, z), yaw)
    A.stores.over(kit, "amalfi", s, floors=floors, floor_h=3.05, tint=tint, accent=accent, roof="terrace", use="home", lit=.0, clutter=.8, wear=1.15)
    w, d, h = s["size"]; c, e = math.cos(yaw), math.sin(yaw); cut = 0
    for ob in [o for o in A.lap.objects if o.name.startswith("AM_Land") and o.type == "MESH"]:
        M = np.array(ob.matrix_world); n = len(ob.data.vertices); P = np.empty(3 * n, "f"); ob.data.vertices.foreach_get("co", P); P = P.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]
        u, v, r = (P[:, 0] - x) * c + (P[:, 1] - y) * e, -(P[:, 0] - x) * e + (P[:, 1] - y) * c, P[:, 2] - z; hit = (np.abs(u) < w / 2 + .1) & (v > -q - .3) & (v < d + .2) & (r > .02) & (r < h + 1.6)
        if hit.any():
            bm = bmesh.new(); bm.from_mesh(ob.data); bm.verts.ensure_lookup_table(); fs = {f for i in np.flatnonzero(hit) for f in bm.verts[i].link_faces}; cut += len(fs); bmesh.ops.delete(bm, geom=list(fs), context="FACES"); bm.to_mesh(ob.data); bm.free()
    print("shop", kind, "ground faces cleared", cut)


def finish_shops(A):
    if hasattr(A, "stores"):
        A.stores.build(A.green, camera=tuple(float(q) for q in A.surf.point(530.0, 1.5)), season="summer"); A.stores.set_env(hour=11.0, wet=0.0, snow=0.0, grime=.6, gain=.45)


def _balls(parts):
    """Smooth ellipsoids: rows of centre, radii, material index."""
    a, b = 12, 8; th, ph = np.meshgrid(np.arange(a) * 2 * np.pi / a, np.linspace(.03, np.pi - .03, b)); o = np.stack([np.cos(th) * np.sin(ph), np.sin(th) * np.sin(ph), np.cos(ph)], -1).reshape(-1, 3)
    f = [(y * a + x, y * a + (x + 1) % a, (y + 1) * a + (x + 1) % a, (y + 1) * a + x) for y in range(b - 1) for x in range(a)]; V, F, M = [], [], []
    for i, (c, r, m) in enumerate(parts):
        V.append(o * r + c); F += [tuple(q + i * a * b for q in g) for g in f]; M += [m] * len(f)
    return np.concatenate(V), F, M


def cat(name, col, at, yaw, mats):
    """A cat sitting on the wall."""
    P = [((0, 0, .12), (.075, .095, .125), 0), ((0, .055, .21), (.055, .06, .085), 0), ((0, .085, .315), (.050, .052, .046), 0), ((-.03, .08, .365), (.014, .010, .026), 0), ((.03, .08, .365), (.014, .010, .026), 0), ((0, .13, .302), (.022, .020, .016), 1),
         ((-.03, .11, .08), (.019, .022, .085), 1), ((.03, .11, .08), (.019, .022, .085), 1), ((.07, -.06, .03), (.05, .075, .035), 0), ((-.07, -.06, .03), (.05, .075, .035), 0), ((.10, -.02, .02), (.022, .10, .02), 0)]
    v, f, m = _balls(P); c, s = math.cos(yaw), math.sin(yaw); v = np.c_[v[:, 0] * c - v[:, 1] * s, v[:, 0] * s + v[:, 1] * c, v[:, 2]] + np.asarray(at); o = mesh(name, v, f, mats[0], col, smooth_=True); o.data.materials.append(mats[1]); o.data.polygons.foreach_set("material_index", m); return o


def street_life(A, quality):
    """Parked scooters and the lemon carrier, walkers, cats, washing and wires across the street."""
    import people, traffic
    surf, M = A.surf, layout.MARK; g = np.random.default_rng(77); at = lambda s, u, z=0.0: np.asarray(surf.point(float(s), float(u)), float) + [0, 0, z]
    # people who walk; path ends lie behind the bends
    path = [tuple(at(s, -4.05)) for s in np.arange(M["village"][0] - 40, M["point"][0] + 22, 2.0)]
    act = people.loop_walkers(path, width=.5, per_100m=5, seed=12, season="summer"); idle = []
    for s, u, h in ((507, -4.1, -1.2), (508.1, -4.2, 1.9), (523, -4.3, -1.6), (536, -4.2, -1.0), (537.2, -4.1, 1.6), (551, -4.3, -1.9), (515, 4.15, 1.3), (541, 4.2, 1.0), (542.1, 4.1, 2.8), (563, 4.1, 1.5)):
        f = float(surf.frame(s)["yaw"]); idle.append((*at(s, u), f + h))
    act += people.plan_idle(idle, seed=21, season="summer", poses=("chat", "phone", "wait", "coffee"))
    cr = people.add_actors(act, bpy.data.collections["AM_Life"], camera=tuple(at(530, 1.5, 1.4))); A.hooks.append(lambda t, s, f: cr.pose((t % 60) * 30 + 1)); print("street people", len(act))
    # parked things stand still and belong to the lap
    lib = traffic.Library(collection=A.green, region="amalfi", quality="final" if quality == "final" else "draft")
    v = lib.spawn("three_wheeler", name="AM_Ape", seed=4, lod=0, paint=(.23, .36, .30), dirt=.45); p, q = at(513.5, -3.35), float(surf.frame(513.5)["yaw"]); v.place(tuple(p), q + math.pi + .03, steer=.15)
    v = lib.spawn("compact", name="AM_ParkedCar", seed=9, lod=1, paint=(.55, .10, .06), dirt=.4); p, q = at(464.0, -4.35), float(surf.frame(464.0)["yaw"]); v.place(tuple(p), q + math.pi)
    fur = [[simple("AM_CatGrey", (.12, .11, .10), .9), simple("AM_CatWhite", (.62, .58, .52), .9)], [simple("AM_CatGinger", (.46, .22, .075), .9), simple("AM_CatWhite", (.62, .58, .52), .9)]]
    for i, (s, y) in enumerate(((495.4, .7), (590.5, 2.2), (470.2, 1.1))):
        cat(f"AM_Cat{i}", A.green, at(s, float(surf.side("right", s)["gutter"]) + .33, .53), float(surf.frame(s)["yaw"]) + y, fur[i % 2])


def ambient_set(A):
    """The still marks and moving cloth lie in the lap itself, so every copy of the coast carries them."""
    import ambient, os
    from ambient_core import Track, Wind
    from ambient_places import _sun
    surf, M = A.surf, layout.MARK; L = surf.length; loop = os.path.join(A.track_dir, "loop.npz"); at = lambda s, u, z: np.asarray(surf.point(float(s) % L, float(u)), float) + [0, 0, z]; g = np.random.default_rng(78)
    E = A.amb = ambient.Ambient(A.lap, wind=Wind(loop=60, speed=3.2, heading=2.6), sun=_sun(), track=Track.from_npz(loop), eye=loop, surf=surf, gain=.06, t0=dict(arrival=12.0).get(A.clip, 0.0))
    for i, (a, b) in enumerate(((1.0, layout.MOUTH - 4), (layout.EXIT + 4, L - 1.0))):
        E.add("seams", surf=surf, s0=a, s1=b, u0=-2.9, u1=2.9, per_100m=9, seed=i); E.add("skids", surf=surf, s0=a, s1=b, lanes=(-1.5, 1.5), per_km=20, strength=.5, seed=i); E.add("oil", surf=surf, s0=a, s1=b, lanes=(-1.5, 1.5), per_100m=22, strength=.5, seed=i)
        E.add("kerb_leaves", surf=surf, s0=a, s1=b, u=-3.45, per_m=11, width=.55, seed=i); E.add("kerb_leaves", surf=surf, s0=a, s1=b, u=3.42, per_m=9, width=.45, seed=i + 5)
        st = g.uniform(a, b, int((b - a) * .8)); u = np.where(g.random(len(st)) < .8, g.choice([-1, 1], len(st)) * g.uniform(2.5, 3.3, len(st)), g.uniform(-.5, .5, len(st))); E.add("leaves", at=np.array([at(x, y, 0) for x, y in zip(st, u)]), kinds=("leaf", "long", "long", "leaf"), tint="dry", lift=.6, seed=i)
    E.add("covers", surf=surf, rows=[(506., .9), (529., -1.3), (551., 1.9), (566., -.7), (441., 1.2)])
    v0, v1 = M["village"][0], M["village2"][1]; st = g.uniform(v0, v1, 90); E.add("leaves", at=np.array([at(x, y, 0) for x, y in zip(st, g.choice([-1, 1], 90) * g.uniform(2.6, 3.5, 90))]), kinds=("petal", "petal", "paper"), tint=((.42, .05, .16), (.36, .07, .20)), lift=.25, seed=9)
    cross = lambda s, z0, z1, d=0.: (tuple(at(s, -5.4, z0)), tuple(at(s + d, 5.3, z1)))
    E.add("laundry", lines=[cross(516, 6.6, 6.1, 1.5), cross(533, 7.6, 6.3, -1.), cross(549, 6.9, 6.6, 1.2)], seed=3)
    E.add("cables", spans=[(*cross(s, z, z + dz, d), .03) for s, z, dz, d in ((504, 5.7, .5, 5), (511, 6.9, -.6, -3), (521, 5.6, .7, 7), (529, 6.4, .1, -6), (541, 5.8, .4, 4), (545, 7.4, -.9, -5), (558, 6.0, .4, 6))] + [(tuple(at(s, -4.95, 4.9)), tuple(at(s + 11, -4.95, 5.0)), .02) for s in (497, 508, 519, 530, 541, 552)], seed=4)
    E.add("hanging_signs", rows=[(*at(s, u, 3.3), float(surf.frame(s)["yaw"]) + (math.pi / 2 if u < 0 else -math.pi / 2)) for s, u in ((510.0, -4.7), (538.0, -4.7), (527.0, 4.85), (556.0, 4.85))])
    E.add("pigeons", areas=[(*at(577.5, -4.2, 0), .9), (*at(488.0, -4.2, 0), .7)], per=6, scare=8.0)
    A.hooks.append(lambda t, s, f: E.set(f)); print("ambient", [(n, q) for n, q, *_ in E.log])


# ------------------------------------------------------------------ sea and air
def foam_material(name="AM_WakeFoam", gain=1.15):
    m = bpy.data.materials.get(name)
    if m:
        return m
    from terrain_mat import NT
    m = bpy.data.materials.new(name); m.use_nodes = True; t = m.node_tree; t.nodes.clear(); nt = NT(t); q = nt("ShaderNodeTexCoord", "Object"); n = nt.add(nt.mul(nt("ShaderNodeTexNoise", 0, None, Vector=q, Scale=.9, Detail=6.0, Roughness=.68), .65), nt.mul(nt("ShaderNodeTexNoise", 0, None, Vector=q, Scale=.22, Detail=3.0), .35)); a = nt.attr("foam")
    al = nt.ramp(nt.add(nt.mul(a, gain), nt.sub(nt.mul(n, 1.3), .86)), .02, .55, 0, .95); nt("ShaderNodeOutputMaterial", None, None, Surface=nt("ShaderNodeMixShader", 0, None, _0=al, _1=nt("ShaderNodeBsdfTransparent", 0), _2=nt("ShaderNodeBsdfPrincipled", 0, None, Base_Color=(.80, .85, .85), Roughness=.6))); return m


def wake(name, bow, stern, reach, open_, beam, fade, radius=None):
    """Foam behind a hull, bow +Y: the churned track and the two arms of the V with their feathered crests. radius: the boat circles to the left on it."""
    V, F, K, n = [], [], [], 0; d = np.linspace(0, 1, 90) ** 1.6 * reach; bend = lambda x, y: (x, y) if radius is None else ((radius + x) * np.cos(y / radius) - radius, (radius + x) * np.sin(y / radius))
    def strip(c, w, k, y0):
        nonlocal n
        for e, a in ((-1, 0), (-.35, 1), (.35, .8), (1, 0)):
            x, y = bend(c + e * w, y0 - d); V.append(np.c_[x, y, np.full(90, .20)]); K.append(np.maximum(a * k, 0))
        F.extend((n + r * 90 + i, n + (r + 1) * 90 + i, n + (r + 1) * 90 + i + 1, n + r * 90 + i + 1) for r in range(3) for i in range(89)); n += 360
    strip(0 * d, beam * .7 + d * .045, np.exp(-d / (fade * 1.25)), stern)
    for sg in (1, -1):
        strip(sg * (beam * .55 + d * open_), .45 * beam * .5 + d * .030, .95 * np.exp(-d / fade), bow); strip(sg * (beam * .55 + d * open_ * .80), .3 * beam * .5 + d * .022, .55 * np.exp(-d / (fade * .7)) * smooth_(4, 20, d), bow)
    me = bpy.data.meshes.new(name); me.from_pydata(np.concatenate(V).tolist(), [], F); me.attributes.new("foam", "FLOAT", "POINT").data.foreach_set("value", np.concatenate(K).astype("f")); me.materials.append(foam_material()); me.update(); return me


smooth_ = layout.smooth


def runabouts(A):
    """Three motor boats that circle in the bay, one lap a minute, each with its own curved wake."""
    hull = bpy.data.meshes["AM_Gozzo"]; surf = A.surf
    for i, (x, y, R, ph, sc) in enumerate(((272.0, 318.0, 46.0, 1.2, 1.25), (415.0, 372.0, 85.0, 4.0, 1.6), (300.0, 640.0, 60.0, 4.4, 1.2))):
        c = np.array([x, y, 0.0]); e = bpy.data.objects.new(f"AM_Runabout{i}", None); o = bpy.data.objects.new(f"AM_RunHull{i}", hull); w = bpy.data.objects.new(f"AM_RunWake{i}", wake(f"AM_RunWake{i}", 2.2, -2.9 * sc, 62, .26, 2.0, 24, R))
        for q in (e, o, w):
            A.lap.objects.link(q)
        o.parent = w.parent = e; o.scale = (sc,) * 3; o.rotation_euler = (.07, -.05, 0); o.location = (0, 0, .12)
        def run(t, s_, f, e=e, c=c, R=R, ph=ph):
            a = ph + 2 * math.pi * t / 60; e.location = (c[0] + R * math.cos(a), c[1] + R * math.sin(a), 0.0); e.rotation_euler = (0, 0, a)
        A.hooks.append(run)


def gulls(A):
    """Yellow-legged gulls that wheel over the parapet and the bay: long glides, a few beats."""
    white, grey, black = simple("AM_GullWhite", (.80, .80, .78), .7), simple("AM_GullGrey", (.36, .39, .42), .7), simple("AM_GullBlack", (.03, .03, .03), .7); surf = A.surf; g = np.random.default_rng(31); birds = []
    for s, u, z, R, k, n in ((318., 22., 12., 13., 5, 3), (338., 60., 6., 26., 3, 4), (420., 40., 14., 18., 4, 3), (545., 38., 20., 15., 4, 3), (40., 26., 10., 17., 4, 3)):
        c = np.asarray(surf.point(s, 0.0)); y = float(surf.frame(s)["yaw"]); c = c + [math.cos(y) * u, math.sin(y) * u, z]
        for _ in range(n):
            birds.append((c + g.normal(0, 1, 3) * [5, 5, 2.4], R * g.uniform(.7, 1.3), k if g.random() < .8 else k + 1, g.random() * 6.283, g.choice([-1, 1]), int(g.integers(9, 14)) * 10, g.random() * 6.283))
    xs = np.array([0, .10, .34, .58, .69]); ch = np.array([.13, .15, .15, .10, .02]); sw = np.array([.02, .07, .05, -.05, -.14]); W = [(sg * x, y + d, 0.0) for sg in (1, -1) for x, y, c_ in zip(xs, sw, ch) for d in (c_ * .5, -c_ * .5)]
    body, bf, _ = _balls([((0, 0, 0), (.055, .20, .052), 0), ((0, .20, .018), (.036, .055, .036), 0), ((0, .275, .010), (.009, .035, .010), 0), ((0, -.23, 0), (.05, .09, .010), 0)]); nb = len(body); base = np.r_[np.array(W), body]; F = [(o + 2 * i, o + 2 * i + 1, o + 2 * i + 3, o + 2 * i + 2)[::d] for o, d in ((0, 1), (10, -1)) for i in range(4)] + [tuple(20 + q for q in f) for f in bf]; mi = [1, 1, 1, 2] * 2 + [0] * len(bf)
    N = len(base); me = bpy.data.meshes.new("AM_Gulls"); me.from_pydata(np.zeros((N * len(birds), 3)).tolist(), [], [tuple(q + i * N for q in f) for i in range(len(birds)) for f in F])
    for m in (white, grey, black):
        me.materials.append(m)
    me.polygons.foreach_set("material_index", mi * len(birds)); me.update(); A.lap.objects.link(bpy.data.objects.new("AM_Gulls", me)); ax = np.abs(base[:, 0]); wing = np.arange(N) < 20
    def pose(t, s, f):
        O = []
        for c, R, k, ph, d, nb_, p2 in birds:
            w = 2 * math.pi / 60; a = ph + d * w * k * t; beat = max(0.0, math.sin(w * k * 2 * t + p2)) ** 2; flap = .16 + beat * .62 * math.sin(w * nb_ * t * 1.0 + p2); v = base.copy(); r = np.minimum(ax, .34); v[:, 2] += np.where(wing, r * flap + np.maximum(ax - .34, 0) * (flap * 1.3 - .30), 0)
            b = -d * .42; x, z = v[:, 0] * math.cos(b) + v[:, 2] * math.sin(b), -v[:, 0] * math.sin(b) + v[:, 2] * math.cos(b); h = a + (0 if d > 0 else math.pi); O.append(np.c_[x * math.cos(h) - v[:, 1] * math.sin(h), x * math.sin(h) + v[:, 1] * math.cos(h), z] + c + [R * math.cos(a), R * math.sin(a), 1.4 * math.sin(w * 2 * t + p2)])
        me.vertices.foreach_set("co", np.concatenate(O).astype("f").ravel()); me.update()
    A.hooks.append(pose)


def clouds(A):
    """A few thin streaks of cirrus and a faint bank of far cumulus over the sea: a painted band 24 km out that travels with the car."""
    from terrain_mat import NT
    m = bpy.data.materials.new("AM_CloudVeil"); m.use_nodes = True; t = m.node_tree; t.nodes.clear(); nt = NT(t); sp = nt("ShaderNodeSeparateXYZ", None, None, _0=nt("ShaderNodeUVMap", 0)); a, e = sp.outputs[0], sp.outputs[1]      # degrees round the horizon and above it
    P = lambda x, y, z=0.0: nt("ShaderNodeCombineXYZ", 0, None, _0=nt.mul(a, x), _1=nt.mul(e, y), _2=z); n = lambda v, d, r, w=0.0: nt("ShaderNodeTexNoise", 0, None, Vector=v, Scale=1.0, Detail=d, Roughness=r, Distortion=w)
    tilt = nt("ShaderNodeVectorRotate", 0, dict(rotation_type="Z_AXIS"), Vector=nt("ShaderNodeCombineXYZ", 0, None, _0=a, _1=nt.mul(e, 1.6)), Angle=.22); streak = n(nt.v("MULTIPLY", tilt, (.045, .42, 1)), 8.0, .62, .9); patch = n(P(.035, .07, 3.0), 3.0, .5); fibre = n(nt.v("MULTIPLY", tilt, (.16, 2.6, 1)), 5.0, .6, .5)
    ci = nt.mul(nt.mul(nt.ramp(streak, .46, .74), nt.ramp(patch, .44, .62)), nt.mul(nt.ramp(fibre, .25, .75, .55, 1.0), nt.mul(nt.ramp(e, 3.5, 9.0), nt.ramp(e, 38.0, 24.0))))
    top = nt.add(1.0, nt.mul(nt.ramp(n(P(.11, 0.0, 9.0), 3.0, .5), .42, .72), 2.6)); puff = n(P(.55, 1.3, 5.0), 6.0, .55); cu = nt.mul(nt.ramp(nt.sub(nt.add(e, nt.mul(nt.sub(puff, .5), 2.6)), top), .25, -.55), nt.mul(nt.ramp(e, .5, 1.6), nt.ramp(top, 1.25, 1.9)))
    al = nt.m("MAXIMUM", nt.mul(ci, .50), nt.mul(cu, .30)); em = nt("ShaderNodeEmission", 0, None, Color=nt.col(nt.ramp(cu, 0, .5), (.93, .95, 1.0), (.88, .89, .93)), Strength=CLOUD); nt("ShaderNodeOutputMaterial", None, None, Surface=nt("ShaderNodeMixShader", 0, None, _0=al, _1=nt("ShaderNodeBsdfTransparent", 0), _2=em)); m.cycles.emission_sampling = "NONE"
    I, J = 121, 16; az = np.linspace(0, 360, I); el = np.linspace(.2, 40, J); V, U = [], []
    for q in el:
        for w in az:
            V.append((24000 * math.cos(math.radians(q)) * math.sin(math.radians(w)), 24000 * math.cos(math.radians(q)) * math.cos(math.radians(w)), 24000 * math.sin(math.radians(q)))); U.append((w, q))
    o = mesh("AM_CloudVeil", V, [(j * I + i, j * I + i + 1, (j + 1) * I + i + 1, (j + 1) * I + i) for j in range(J - 1) for i in range(I - 1)], m, A.far, U, True); o.visible_shadow = o.visible_diffuse = False


CLOUD = .62
