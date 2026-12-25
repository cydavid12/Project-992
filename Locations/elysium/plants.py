"""Cedar forest, silver-grass meadow, ferns, moss and boulders along the lap; dark trees on the floating masses."""
import math, os
import bpy
import numpy as np
import layout
from world import T, fbm, noise3, smooth, polyline_query


def full_cedars():
    """World's cedars carry needles about a millimetre wide, which vanish at any distance. Here each stands for a small spray of them."""
    import vegetation_plants as vp
    if getattr(vp, "ely", False):
        return
    real, vp.ely = vp.make, True

    def make(species, variant=0, lod=0, state="leaf", snow=0.0):
        m = real(species, variant, lod, state, snow)
        if not species.startswith("cedar") or lod > 3:
            return m
        a = m.arrays(); wide, long_ = {"cedar_lebanon": ((9., 4.2, 1.5, 1.7), (3.2, 2.3, 1.5, 1.7)), "cedar_sugi": ((6., 3.6, 1.5, 1.7), (2.4, 2., 1.5, 1.7))}[species]; w, l = wide[lod], long_[lod]
        leaf = [j for j, q in enumerate(a["slots"]) if q.startswith("leaf")]; st = np.cumsum(a["sizes"]) - a["sizes"]; f = np.flatnonzero(np.isin(a["mat"], leaf) & (a["sizes"] == 3)); L = a["loops"][st[f][:, None] + np.arange(3)]; v = a["v"].astype(float)
        P = v[L]; e = np.stack([P[:, (k + 1) % 3] - P[:, k] for k in range(3)], 1); n = np.linalg.norm(e, axis=2); k = n.argmin(1); r = np.arange(len(k)); base = e[r, k]; tip = P[r, (k + 2) % 3]; mid = (P[r, k] + P[r, (k + 1) % 3]) / 2
        if len(np.unique(L)) == L.size:                 # loose triangles: widen the short edge, lengthen towards the tip
            for q, s_ in ((k, -.5), ((k + 1) % 3, .5)):
                v[L[r, q]] = mid + base * w * s_
            v[L[r, (k + 2) % 3]] = mid + (tip - mid) * l
        else:
            c = np.zeros_like(v); cnt = np.zeros(len(v)); np.add.at(c, L.ravel(), np.repeat(P.mean(1), 3, 0)); np.add.at(cnt, L.ravel(), 1); u = cnt > 0; c[u] /= cnt[u, None]; v[u] = c[u] + (v[u] - c[u]) * w
        a["v"] = v; m.arrays = lambda: a; return m
    vp.make = make


def _pick(P, land, terr, rule):
    d, s, side, _, _ = polyline_query(P.pos[:, 0], P.pos[:, 1], land.closed); s = s % land.L
    return P.filter(rule(d, s, side, P.pos))


def build(sc, quality):
    import vegetation as veg
    full_cedars()
    L, terr, S = sc.land_ if hasattr(sc, "land_") else sc.L, sc.terr, sc.surf
    wind = veg.Wind(speed=4.5, heading=2.4, loop=60., t0=12. if sc.clip == "arrival" else 0.); hz = lambda x, y: terr.height(np.asarray(x, float), np.asarray(y, float))
    dense = lambda a, b, st=2.: np.array([S.c.pos(q) for q in np.arange(a, b, st)]).reshape(-1, 3)
    full = dense(0, S.length); guard = veg.RoadGuard([(np.r_[full, full[:1]], 4.2)], clearance=1.1, headroom=4.8)
    low = lambda p: p[:, 2] > -40.
    steep = lambda p, lim: terr.slope_deg(p[:, 0], p[:, 1]) < lim
    b = L.basin; m = b["mid"][:2]
    P = veg.scatter_corridor(dense(150, 338), {"cedar_lebanon": 4, "cedar_sugi": 5, "fir": 2, "fir_young": 3}, per_ha=820, offset=(6.0, 62), guard=guard, height_fn=hz, seed=7, cluster=.35, scale=(.6, 1.25))
    # gaps on the outside where the drop and the first ridge come into view
    gap = lambda s: ((s > 190) & (s < 206)) | ((s > 228) & (s < 262)) | (s > 306)
    P = _pick(P, L, terr, lambda d, s, side, p: low(p) & steep(p, 50) & ~((side > 0) & gap(s) & (d < 70)) & ~((side > 0) & (d > 34)))
    Q = veg.scatter_corridor(dense(450, 684), {"cedar_lebanon": 5, "fir_young": 1}, per_ha=34, offset=(15, 75), guard=guard, height_fn=hz, seed=9, cluster=.7, scale=(.6, 1.2))
    Q = _pick(Q, L, terr, lambda d, s, side, p: low(p) & steep(p, 45) & ~((side > 0) & (s > 440) & (s < 520)))
    H = veg.scatter_corridor(dense(52, 172), {"cedar_lebanon": 3, "cedar_sugi": 2, "fir_young": 2}, per_ha=420, offset=(12, 85), side="left", guard=guard, height_fn=hz, seed=11, scale=(.5, 1.05))
    H = _pick(H, L, terr, lambda d, s, side, p: low(p) & steep(p, 58))
    trees = P + Q + H
    U = veg.scatter_corridor(dense(160, 338), {"fern": 5, "moss_cushion": 3, "herb": 3, "grass_tussock": 2}, per_m2=.9, offset=(4.6, 22), guard=None, height_fn=hz, seed=13, cluster=.5)
    G = veg.scatter_corridor(dense(446, 684), {"silver_grass": 1}, per_m2=1.5, offset=(5.6, 46), guard=None, height_fn=hz, seed=15, cluster=.3, scale=(.42, .8))
    G += veg.scatter_corridor(dense(0, 60), {"silver_grass": 1}, per_m2=1.3, offset=(5.6, 40), guard=None, height_fn=hz, seed=16, cluster=.35, scale=(.42, .8))
    M = veg.scatter_corridor(dense(440, 684), {"grass_meadow": 5, "herb": 1}, per_m2=2.6, offset=(4.4, 15), guard=None, height_fn=hz, seed=17)
    M += veg.scatter_corridor(dense(0, 62), {"grass_meadow": 5, "herb": 1}, per_m2=2.6, offset=(4.4, 15), guard=None, height_fn=hz, seed=18)
    M += veg.scatter_corridor(dense(166, 700), {"grass_verge": 1}, per_m2=4.2, offset=(4.3, 7.4), guard=None, height_fn=hz, seed=19, cluster=.3)
    # second pass: the verge was a carpet. Tall silver grass and tussocks right at the shoulder, ferns and moss at the foot of the rock
    G += veg.scatter_corridor(dense(446, 700), {"silver_grass": 3, "grass_tussock": 1}, per_m2=2.4, offset=(4.7, 13.), guard=None, height_fn=hz, seed=25, cluster=.45, scale=(.5, 1.0))
    U += veg.scatter_corridor(dense(600, 760), {"fern": 4, "moss_cushion": 4, "herb": 2, "grass_tussock": 2}, per_m2=1.6, offset=(4.5, 11.), side="left", guard=None, height_fn=hz, seed=27, cluster=.5)
    U += veg.scatter_corridor(dense(160, 338), {"moss_cushion": 5, "fern": 3}, per_m2=1.2, offset=(4.4, 9.), guard=None, height_fn=hz, seed=29, cluster=.6)
    G, M = (_pick(q, L, terr, lambda d, s, side, p: low(p) & steep(p, 46)) for q in (G, M)); U = _pick(U, L, terr, lambda d, s, side, p: low(p) & steep(p, 56))
    if sc.clip == "departure":                           # load only what the clip can see: the forest lies behind the rock
        trees, U = Q + H, _pick(U, L, terr, lambda d, s, side, p: (s > 560) | (s < 150))
    if sc.clip == "arrival":                             # the meadow beyond the span is 200 m and more away: its trees stay, its grass does not
        G, M = (_pick(q, L, terr, lambda d, s, side, p: (s > 150) & (s < 470)) for q in (G, M))
    lib = veg.Library(quality="draft" if quality == "draft" else "final", season="summer", wind=wind, seed=1, states={"silver_grass": "autumn"}, collection=sc.plants)
    cam = np.array([S.point(a, 1.7) for a in np.arange(0, S.length, 3.)]) + [0, 0, 1.4]
    trees.variant[:] = trees.variant % 2; lod = np.maximum(veg.assign_lod(trees, cam, "final"), 1)      # the nearest stem is 7 m off and blurred: level 0 only costs memory
    for k in range(4):
        lib.place(trees.filter(lod == k), lod=k, name="Trees%d" % k)
    F0 = U + G + M; F0.variant[:] = F0.variant % 2; lod = veg.assign_lod(F0, cam, "final")      # the nearest grass is 2.5 m from the lens: it gets the full blades
    for k in range(4):
        if "floor" not in os.environ.get("ELY_OFF", ""):
            lib.place(F0.filter(lod == k), lod=k, name="Floor%d" % k)
    # woods on the floating masses: only on their upper, gentler ground
    g = np.random.default_rng(23); pos, scl = [], []
    for i, (ob, md) in enumerate(getattr(sc, "masses", [])[:]):
        n = md.normals(); v = md.verts; ok = np.flatnonzero((n[:, 2] > .72) & (noise3(v, 26., 60 + i) > -.12)); sz = ob.scale[0]
        k = g.choice(ok, min(len(ok), int(1500 * min(sz, 2.2)))); a = ob.rotation_euler.z; c, s_ = math.cos(a), math.sin(a); q = v[k] * sz + g.normal(0, .8, (len(k), 3)) * [1, 1, 0]
        pos.append(np.c_[q[:, 0] * c - q[:, 1] * s_, q[:, 0] * s_ + q[:, 1] * c, q[:, 2] - .5] + np.array(ob.location)); scl.append(g.uniform(.55, 1.1, len(k)))
    OFF = os.environ.get("ELY_OFF", "").split(",")
    if pos and "far" not in OFF:
        pos, scl = np.concatenate(pos), np.concatenate(scl); n = len(pos); sp = np.where(g.random(n) < .6, "fir", "cedar_sugi")
        F = veg.Placements(sp, g.integers(0, 3, n), pos, g.uniform(0, 6.28, n), scl, 0 * scl, 0 * scl)
        lib.place(F, lod=3 if quality == 'draft' else 2, name="Far", cull=False)
    if "rocks" not in OFF:
        rocks(sc, terr, S, g)
    print("PLANTS", len(trees), len(U), len(G), len(M), {k: v for k, v in list(lib.stats().items())[:0]} if isinstance(lib.stats(), dict) else "")


def rocks(sc, terr, S, g):
    """Scanned boulders on the verges, pale granite in the meadow and mossy in the forest."""
    D = os.path.join(layout.ROOT, "cache", "polyhaven", "models"); L = sc.L
    # name, stations, count, size, side (0 = both), nearest offset, spread
    for name, a, b, n, size, sd, u0, us in (("rock_moss_set_01", 172, 336, 70, (.5, 1.7), 0, 5.6, 5.), ("rock_moss_set_02", 172, 336, 50, (.6, 2.), 0, 5.6, 5.), ("boulder_01", 440, 740, 60, (.35, 1.5), 0, 5.6, 5.), ("rock_face_01", 440, 560, 5, (.7, 1.2), 0, 5.6, 5.),
                                                ("boulder_01", 440, 760, 240, (.10, .42), 0, 4.5, 1.6), ("rock_moss_set_01", 150, 340, 150, (.12, .4), 0, 4.5, 1.5)):
        p = os.path.join(D, name, name + ".gltf"); had = set(bpy.data.objects); had_im = set(bpy.data.images); bpy.ops.import_scene.gltf(filepath=p if os.path.exists(p) else p.replace(name + ".gltf", name + "_2k.gltf"))
        new = [o for o in bpy.data.objects if o not in had]; me = [o.data for o in new if o.type == "MESH"]
        for im in bpy.data.images:                        # verge stones never fill the frame: 1k is enough
            if (im.name.startswith(name) or im not in had_im) and im.size[0] > 1024 and not im.name.startswith("VEG"):
                im.scale(1024, 1024)
        for o in new:
            bpy.data.objects.remove(o)
        for j, q in enumerate(me):                         # verge stones are a few hundred pixels at most: 12 000 faces each is plenty
            if len(q.polygons) > 12000:
                t_ = bpy.data.objects.new("ELY_tmp", q); sc.plants.objects.link(t_); md_ = t_.modifiers.new("d", "DECIMATE"); md_.ratio = 12000 / len(q.polygons)
                me[j] = bpy.data.meshes.new_from_object(t_.evaluated_get(bpy.context.evaluated_depsgraph_get())); me[j].name = q.name + "_lite"; bpy.data.objects.remove(t_); bpy.data.meshes.remove(q)
        for i in range(n):
            s = g.uniform(a, b) % S.length; side = sd or g.choice((-1, 1)); u = side * (u0 + g.exponential(us)); q = np.array(S.c.pos(s)); w = float(S.frame(s)["yaw"]); x, y = q[0] + u * math.cos(w), q[1] + u * math.sin(w)
            z = float(terr.height(x, y))
            if q[2] - z > 6 or abs(u) > 26 or (sc.clip == "departure" and 150 < s < 560) or (sc.clip == "arrival" and not 150 < s < 470):
                continue
            m = me[g.integers(len(me))]; dim = max((max(v.co[k] for v in m.vertices) - min(v.co[k] for v in m.vertices)) for k in range(3)) if "dim" not in m else m["dim"]; m["dim"] = dim
            o = bpy.data.objects.new(f"ELY_Rock_{name}_{i:03d}", m); k = g.uniform(*size) * (1 if g.random() < .85 else 1.8) / dim * 1.3; o.location = (x, y, z - .16 * k * dim); o.scale = (k,) * 3
            o.rotation_mode = "XYZ"; o.rotation_euler = (math.pi / 2 + g.normal(0, .15), g.normal(0, .15), g.uniform(0, 6.28)) if False else (g.normal(0, .15), g.normal(0, .15), g.uniform(0, 6.28)); sc.plants.objects.link(o)
