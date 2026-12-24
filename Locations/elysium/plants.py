"""Cedar forest, silver-grass meadow, ferns, moss and boulders along the lap; dark trees on the floating masses."""
import math, os
import bpy
import numpy as np
import layout
from world import T, fbm, noise3, smooth, polyline_query


def _pick(P, land, terr, rule):
    d, s, side, _, _ = polyline_query(P.pos[:, 0], P.pos[:, 1], land.closed); s = s % land.L
    return P.filter(rule(d, s, side, P.pos))


def build(sc, quality):
    import vegetation as veg
    L, terr, S = sc.land_ if hasattr(sc, "land_") else sc.L, sc.terr, sc.surf
    wind = veg.Wind(speed=4.5, heading=2.4, loop=60.); hz = lambda x, y: terr.height(np.asarray(x, float), np.asarray(y, float))
    dense = lambda a, b, st=2.: np.array([S.c.pos(q) for q in np.arange(a, b, st)]).reshape(-1, 3)
    full = dense(0, S.length); guard = veg.RoadGuard([(np.r_[full, full[:1]], 4.2)], clearance=1.1, headroom=4.8)
    low = lambda p: p[:, 2] > -40.
    steep = lambda p, lim: terr.slope_deg(p[:, 0], p[:, 1]) < lim
    b = L.basin; m = b["mid"][:2]
    P = veg.scatter_corridor(dense(150, 338), {"cedar_lebanon": 5, "cedar_sugi": 4, "cypress": 1}, per_ha=430, offset=(6.2, 62), guard=guard, height_fn=hz, seed=7, cluster=.35, scale=(.6, 1.25))
    # gaps on the outside where the drop and the first ridge come into view
    gap = lambda s: ((s > 190) & (s < 206)) | ((s > 228) & (s < 262)) | (s > 306)
    P = _pick(P, L, terr, lambda d, s, side, p: low(p) & steep(p, 50) & ~((side > 0) & gap(s) & (d < 70)) & ~((side > 0) & (d > 34)))
    Q = veg.scatter_corridor(dense(450, 684), {"cedar_lebanon": 4, "cypress": 1}, per_ha=26, offset=(15, 75), guard=guard, height_fn=hz, seed=9, cluster=.7, scale=(.6, 1.2))
    Q = _pick(Q, L, terr, lambda d, s, side, p: low(p) & steep(p, 45) & ~((side > 0) & (s > 440) & (s < 520)))
    H = veg.scatter_corridor(dense(52, 172), {"cedar_lebanon": 3, "cedar_sugi": 2, "cypress": 2}, per_ha=300, offset=(12, 85), side="left", guard=guard, height_fn=hz, seed=11, scale=(.5, 1.05))
    H = _pick(H, L, terr, lambda d, s, side, p: low(p) & steep(p, 58))
    trees = P + Q + H
    U = veg.scatter_corridor(dense(160, 338), {"fern": 5, "moss_cushion": 3, "herb": 3, "grass_tussock": 2}, per_m2=.9, offset=(4.6, 22), guard=None, height_fn=hz, seed=13, cluster=.5)
    U = _pick(U, L, terr, lambda d, s, side, p: low(p) & steep(p, 52))
    G = veg.scatter_corridor(dense(446, 684), {"silver_grass": 1}, per_m2=.75, offset=(5.4, 42), guard=None, height_fn=hz, seed=15, cluster=.45, scale=(.5, .95))
    G += veg.scatter_corridor(dense(0, 60), {"silver_grass": 1}, per_m2=.6, offset=(5.4, 36), guard=None, height_fn=hz, seed=16, cluster=.5, scale=(.5, .9))
    M = veg.scatter_corridor(dense(440, 684), {"grass_meadow": 5, "herb": 1}, per_m2=2.6, offset=(4.4, 15), guard=None, height_fn=hz, seed=17)
    M += veg.scatter_corridor(dense(0, 62), {"grass_meadow": 5, "herb": 1}, per_m2=2.6, offset=(4.4, 15), guard=None, height_fn=hz, seed=18)
    G, M = (_pick(q, L, terr, lambda d, s, side, p: low(p) & steep(p, 46)) for q in (G, M))
    lib = veg.Library(quality="draft" if quality == "draft" else "final", season="summer", wind=wind, seed=1, collection=sc.plants)
    cam = np.array([S.point(a, 1.7) for a in np.arange(0, S.length, 3.)]) + [0, 0, 1.4]
    lib.place(trees, camera_path=cam, name="Trees"); lib.place(U + G + M, camera_path=cam, name="Floor")
    # woods on the floating masses: only on their upper, gentler ground
    g = np.random.default_rng(23); pos, scl = [], []
    for i, (ob, md) in enumerate(getattr(sc, "masses", [])[:]):
        n = md.normals(); v = md.verts; ok = np.flatnonzero((n[:, 2] > .72) & (noise3(v, 26., 60 + i) > -.12)); sz = ob.scale[0]
        k = g.choice(ok, min(len(ok), int(1500 * min(sz, 2.2)))); a = ob.rotation_euler.z; c, s_ = math.cos(a), math.sin(a); q = v[k] * sz + g.normal(0, .8, (len(k), 3)) * [1, 1, 0]
        pos.append(np.c_[q[:, 0] * c - q[:, 1] * s_, q[:, 0] * s_ + q[:, 1] * c, q[:, 2] - .5] + np.array(ob.location)); scl.append(g.uniform(.55, 1.1, len(k)))
    if pos:
        pos, scl = np.concatenate(pos), np.concatenate(scl); n = len(pos); sp = np.where(g.random(n) < .6, "cedar_lebanon", "cedar_sugi")
        F = veg.Placements(sp, g.integers(0, 3, n), pos, g.uniform(0, 6.28, n), scl, 0 * scl, 0 * scl)
        lib.place(F, lod=3, name="Far", cull=False)
    rocks(sc, terr, S, g)
    print("PLANTS", len(trees), len(U), len(G), len(M), {k: v for k, v in list(lib.stats().items())[:0]} if isinstance(lib.stats(), dict) else "")


def rocks(sc, terr, S, g):
    """Scanned boulders on the verges, pale granite in the meadow and mossy in the forest."""
    D = os.path.join(layout.ROOT, "cache", "polyhaven", "models"); L = sc.L
    for name, a, b, n, size in (("rock_moss_set_01", 172, 336, 70, (.5, 1.7)), ("rock_moss_set_02", 172, 336, 50, (.6, 2.)), ("boulder_01", 440, 740, 60, (.35, 1.5)), ("rock_face_01", 440, 560, 5, (.7, 1.2))):
        p = os.path.join(D, name, name + ".gltf"); had = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=p if os.path.exists(p) else p.replace(name + ".gltf", name + "_2k.gltf"))
        new = [o for o in bpy.data.objects if o not in had]; me = [o.data for o in new if o.type == "MESH"]
        for o in new:
            bpy.data.objects.remove(o)
        for i in range(n):
            s = g.uniform(a, b) % S.length; side = g.choice((-1, 1)); u = side * (5.6 + g.exponential(5.)); q = np.array(S.c.pos(s)); w = float(S.frame(s)["yaw"]); x, y = q[0] + u * math.cos(w), q[1] + u * math.sin(w)
            z = float(terr.height(x, y))
            if q[2] - z > 6 or abs(u) > 26:
                continue
            m = me[g.integers(len(me))]; dim = max((max(v.co[k] for v in m.vertices) - min(v.co[k] for v in m.vertices)) for k in range(3)) if "dim" not in m else m["dim"]; m["dim"] = dim
            o = bpy.data.objects.new(f"ELY_Rock_{name}_{i:03d}", m); k = g.uniform(*size) * (1 if g.random() < .85 else 1.8) / dim * 1.3; o.location = (x, y, z - .16 * k * dim); o.scale = (k,) * 3
            o.rotation_mode = "XYZ"; o.rotation_euler = (math.pi / 2 + g.normal(0, .15), g.normal(0, .15), g.uniform(0, 6.28)) if False else (g.normal(0, .15), g.normal(0, .15), g.uniform(0, 6.28)); sc.plants.objects.link(o)
