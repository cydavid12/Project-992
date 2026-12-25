"""Makes the chase version of the finished car: python script for Blender, run by chase.ensure(). -- QUALITY OUT.blend

1. builds the car; 2. sorts every triangle into: seen by the chase camera, open to the outside, never seen; 3. drops the last kind, simplifies the
others until the surface has moved by no more than the limits below, and lays the finished car's own shading normals over the result; 4. writes one file."""
import json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

# Largest movement of the surface in metres (99 % of points). One pixel of the finished picture is 2.1 mm at the tail.
SEEN, WHEEL, INSIDE, OUTSIDE = .00005, .0001, .0006, .0010
# used by name for exact contact (wipers on the glass), legible text, shaded by their own bounding box, or mirrors in which a lamp's reflection would shift: left as built
EXACT = ("P992_Body_Windscreen", "P992_Body_RearGlass", "P992_Body_DoorGlass", "P992_Body_QuarterGlass", "P992_Details_EnginePanel", "P992_Details_Wiper", "P992_Plate", "P992_Details_Plate")
EXACT_MATERIALS = {"ExhaustTip", "ExhaustInner", "PlateBlack", "PlateSilver"}
LIVE = {"NODES", "HOOK"}                          # modifiers that work while driving; all others are applied
CLEAR = {"BSDF_TRANSPARENT", "BSDF_REFRACTION", "BSDF_GLASS"}
CELL = .012


def clear_material(m):
    for n in (m.node_tree.nodes if m and m.node_tree else ()):
        if n.type in CLEAR or n.type == "BSDF_PRINCIPLED" and (n.inputs["Transmission Weight"].links or n.inputs["Transmission Weight"].default_value > .05):
            return True
    return False


class Soup:
    """Triangles of one mesh with corner normals."""

    def __init__(self, me):
        me.calc_loop_triangles(); n = len(me.loop_triangles)
        V = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get("co", V); self.V = V.reshape(-1, 3).astype(float)
        g = lambda k, w=1, t=np.int32: (lambda a: (me.loop_triangles.foreach_get(k, a), a)[1])(np.empty(n * w, t))
        self.T = g("vertices", 3).reshape(-1, 3); lo = g("loops", 3); self.M = g("material_index")
        N = np.empty(len(me.loops) * 3, np.float32); me.corner_normals.foreach_get("vector", N); self.N = N.reshape(-1, 3)[lo].reshape(-1, 3, 3)

    def take(self, sel):
        """(V, T, N) of some triangles with equal points welded."""
        T = self.T[sel]; q = np.rint(self.V[T.ravel()] * 1e6).astype(np.int64)
        _, first, inv = np.unique(q, axis=0, return_index=True, return_inverse=True)
        t = inv.reshape(-1, 3).astype(np.int32); ok = (t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 0] != t[:, 2])
        i = np.nonzero(ok)[0]; ok[:] = False; ok[i[np.unique(np.sort(t[i], 1), axis=0, return_index=True)[1]]] = True      # doubled triangles upset the simplifier
        return self.V[T.ravel()[first]], t[ok], self.N[sel][ok]


def mesh_of(V, T, name="CHASE_T"):
    me = bpy.data.meshes.new(name); me.vertices.add(len(V)); me.loops.add(len(T) * 3); me.polygons.add(len(T))
    me.vertices.foreach_set("co", V.astype(np.float32).ravel()); me.loops.foreach_set("vertex_index", T.astype(np.int32).ravel())
    me.polygons.foreach_set("loop_start", np.arange(0, len(T) * 3, 3, dtype=np.int32)); me.update(calc_edges=True)
    return me


def face_normals(V, T):
    n = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]); return n / np.maximum(np.linalg.norm(n, axis=1), 1e-20)[:, None]


def _tree(V, T):
    return BVHTree.FromPolygons(V.tolist(), T.tolist(), all_triangles=True)


def _far(tree, P):
    return np.array([d if d is not None else 1.0 for d in (tree.find_nearest(p)[3] for p in P.tolist())])


def simplify(V, T, limit, seed=0):
    """Edge collapse with the fewest triangles whose surface stays within `limit`, both ways. Returns (V, T, distance at 99 %)."""
    if len(T) < 200:
        return V, T, 0.0
    o = bpy.data.objects.new("CHASE_T", mesh_of(V, T)); o.data.validate()
    sc = bpy.data.scenes.get("CHASE_T") or bpy.data.scenes.new("CHASE_T"); sc.collection.objects.link(o); vl = sc.view_layers[0]      # alone, so the car is not evaluated each time
    m = o.modifiers.new("d", "DECIMATE"); m.decimate_type = "COLLAPSE"; m.use_collapse_triangulate = True
    r = np.random.default_rng(seed); k = r.permutation(len(T))[:6000]; b = r.dirichlet((1, 1, 1), len(k))
    P = np.concatenate([(V[T[k]] * b[..., None]).sum(1), V[r.permutation(len(V))[:6000]]]); old = _tree(V, T)
    best, lo, hi = (V, T, 0.0), max(np.log(40 / len(T)), np.log(.01)), 0.0
    for _ in range(6):
        mid = (lo + hi) / 2; m.ratio = float(np.exp(mid)); o.update_tag(); vl.update(); e = o.evaluated_get(vl.depsgraph); me = e.to_mesh(); s = Soup(me); e.to_mesh_clear()
        q = face_normals(s.V, s.T); a = np.concatenate([_far(_tree(s.V, s.T), P), _far(old, s.V[s.T[r.permutation(len(s.T))[:4000]]].mean(1))]) if len(s.T) else np.ones(1)
        far = float(np.percentile(a, 99))
        if far <= limit and a.max() <= limit * 5:
            best, hi = (s.V, s.T, far), mid
        else:
            lo = mid
    me = o.data; bpy.data.objects.remove(o); bpy.data.meshes.remove(me)
    return best


def shade(V, T, V0, T0, N0):
    """Corner normals of the new triangles, read off the finished surface next to each corner on the side the triangle faces."""
    f, f0 = face_normals(V, T), face_normals(V0, T0); tree = _tree(V0, T0); c = V[T].mean(1)
    P = (V[T] * .97 + c[:, None] * .03).reshape(-1, 3); G = np.repeat(f, 3, 0); hit = np.zeros(len(P), np.int64); at = P.copy()
    for i, p in enumerate(P.tolist()):
        q, n, k, d = tree.find_nearest(p)
        if q is None:
            continue
        if n.dot(G[i]) < .6:                                  # another side of an edge or the back of a thin sheet lies nearer
            best = -2.0
            for q2, n2, k2, d2 in tree.find_nearest_range(p, d + .0015):
                s = n2.dot(G[i]) - (d2 - d) * 200
                if s > best:
                    best, q, k = s, q2, k2
        hit[i] = k; at[i] = q
    A, B, C = (V0[T0[hit, j]] for j in range(3)); u, v, w = B - A, C - A, at - A
    a, b, d, e, g = (u * u).sum(1), (u * v).sum(1), (v * v).sum(1), (w * u).sum(1), (w * v).sum(1); den = np.maximum(a * d - b * b, 1e-24)
    y = np.clip((d * e - b * g) / den, 0, 1); z = np.clip((a * g - b * e) / den, 0, 1 - y); W = np.stack([1 - y - z, y, z], 1)
    n = (N0[hit] * W[..., None]).sum(1); n /= np.maximum(np.linalg.norm(n, axis=1), 1e-9)[:, None]
    bad = (n * G).sum(1) < .15; n[bad] = G[bad]
    return n.reshape(-1, 3, 3)


def near(hit, V, T, spin):
    """Triangles that were seen or lie next to one that was. On a wheel, next to means the same ring, because it turns."""
    if not hit.any():
        return hit
    c = V[T].mean(1)
    if spin:
        c = np.column_stack([c[:, 0], np.hypot(c[:, 1], c[:, 2]), 0 * c[:, 0]])
    q = np.floor((c - c.min(0)) / CELL).astype(np.int64) + 1; s = q.max(0) + 2; g = np.zeros(s, bool); g[tuple(q[hit].T)] = True
    d = g.copy()
    for ax in range(3):
        d |= np.roll(d, 1, ax) | np.roll(d, -1, ax)
    return hit | d[tuple(q.T)]


def main(quality, out):
    t0 = time.time(); import common, chase_view
    common.clear_scene(); ctx, built, _ = common.build_car(quality, strict=True); log = lambda *a: print("CHASE", round(time.time() - t0), *a, flush=True)
    for p, d in built.items():
        for o in (d.values() if isinstance(d, dict) else d):
            if o is not None:
                o["p992_part"] = p
    log("built"); B = bpy.data.objects; view = bpy.context.view_layer; view.update()
    inside = {o.name for o in B if o.get("p992_part") == "interior"}
    spin = {o.name for w in ("FL", "FR", "RL", "RR") for o in B["P992_Spin_" + w].children_recursive}
    # one entry per different mesh; the objects that share it are looked at together
    groups = {}
    for o in list(ctx.collection.all_objects):
        if o.type != "MESH":
            assert o.type in ("EMPTY", "LIGHT"), o.name + ": only meshes can be reduced"
            continue
        fixed = [m for m in o.modifiers if m.type not in LIVE]
        groups.setdefault((o.data.name, o.name if fixed else ""), []).append(o)
    todo, items = [], []
    for (_, _), obs in groups.items():
        o = obs[0]; keep = [(m, m.show_viewport) for m in o.modifiers if m.type in LIVE]
        for m, _ in keep:
            m.show_viewport = False
        e = o.evaluated_get(bpy.context.evaluated_depsgraph_get()); me = e.to_mesh(); s = Soup(me); mats = [q.material and q.material.original for q in e.material_slots] or [None]; e.to_mesh_clear()
        for m, v in keep:
            m.show_viewport = v
        if not len(s.T):
            continue
        s.M = np.clip(s.M, 0, len(mats) - 1); clear = np.array([clear_material(m) for m in mats])[s.M]
        todo.append((obs, s, mats, clear, len(items))); items += [(q, s.V, s.T, clear) for q in obs]
    hinge, spins = B["P992_WingHinge"], [B["P992_Spin_" + w] for w in ("FL", "FR", "RL", "RR")]

    def pose(i):
        hinge.rotation_euler.x = -.30 * (i % 2)
        for j, w in enumerate(spins):
            w.rotation_euler.x = .41 * i + .13 * j
        view.update()
    keep = os.environ.get("P992_CHASE_SEEN")                      # work on the reducer only: keeps the result of the views in a file
    vw = None if keep and os.path.exists(keep) else chase_view.Views(items, pose)
    seen = vw and vw.collect(chase_view.CHASE, (False, True), 1800); log("chase views")
    outer = vw and vw.collect(chase_view.ROUND + chase_view.UNDER, (False,), 1000); log("views all round")
    pose(0); hinge.rotation_euler.x = 0
    for w in spins:
        w.rotation_euler.x = 0
    view.update(); rows = []
    if vw:
        vw.close()
    if keep and vw:
        np.save(keep, np.packbits(np.concatenate(seen + outer)))
    elif keep:
        x = np.unpackbits(np.load(keep)).astype(bool); at = np.cumsum([0] + [len(q[2]) for q in items] * 2); n = len(items)
        seen, outer = [x[at[i]:at[i + 1]] for i in range(n)], [x[at[n + i]:at[n + i + 1]] for i in range(n)]
    for obs, s, mats, clear, i in todo:
        print("CHASE_DO", obs[0].name, len(s.T), flush=True)
        lamp = np.array([bool(m) and m.name.startswith(("P992_Lamp_", "Lamp")) for m in mats])[s.M]      # gives light even where nobody sees it
        o = obs[0]; turns = o.name in spin; a = np.any([seen[i + j] for j in range(len(obs))], 0); b = np.any([outer[i + j] for j in range(len(obs))], 0) | a
        exact = any(q.name.startswith(EXACT) for q in obs) or o.name not in inside and (any(m and m.name in EXACT_MATERIALS for m in mats) or len(s.T) < 1500 and a.any())      # small parts gain nothing
        exact = exact or o.name.startswith("P992_Lights_") and (a.mean() > .05 or s.V[:, 1].mean() < 1.0)       # rear lamps and lenses: glints and glow show any change
        a = near(a, s.V, s.T, turns); b = near(b, s.V, s.T, turns) | clear | lamp
        b |= a
        if exact:                                                # its own mesh, point for point: the wiper code counts on the order of the points
            for q in obs:
                fixed = [m for m in q.modifiers if m.type not in LIVE]
                if fixed:
                    q.data = bpy.data.meshes.new_from_object(q.evaluated_get(bpy.context.evaluated_depsgraph_get()), preserve_all_data_layers=True, depsgraph=bpy.context.evaluated_depsgraph_get())
                    for m in fixed:
                        q.modifiers.remove(m)
            rows.append((o.name, len(obs), len(s.T), len(s.T), 0, len(s.T), 0.0)); continue
        PV, PT, PN, PM, base, far = [], [], [], [], 0, 0.0
        for kind, sel in (("seen", a), ("open", b & ~a)):
            lim = OUTSIDE if kind == "open" else INSIDE if o.name in inside else WHEEL if turns else SEEN
            for k in np.unique(s.M[sel]):
                V0, T0, N0 = s.take(sel & (s.M == k))
                if not len(T0):
                    continue
                V, T, d = simplify(V0, T0, lim)
                N = N0 if T is T0 else shade(V, T, V0, T0, N0); far = max(far, d if kind == "seen" else 0)
                PV.append(V); PT.append(T + base); PN.append(N); PM.append(np.full(len(T), k)); base += len(V)
        if not PV:                                               # nothing of it can ever be seen: the object stays, as an empty mesh, so that names still work
            PV, PT, PN, PM = [np.zeros((0, 3))], [np.zeros((0, 3), int)], [np.zeros((0, 3, 3))], [np.zeros(0, int)]
        V, T, N, M = (np.concatenate(q) for q in (PV, PT, PN, PM)); me = mesh_of(V, T, o.data.name + "_chase")
        for m in mats:
            me.materials.append(m)
        me.polygons.foreach_set("material_index", M.astype(np.int32)); me.polygons.foreach_set("use_smooth", np.ones(len(T), bool))
        if len(T):
            me.normals_split_custom_set(N.reshape(-1, 3).astype(np.float32).tolist())
        for q in obs:
            W = weights(q, s.V, V); q.data = me
            for name, w in W:
                g = q.vertex_groups.get(name) or q.vertex_groups.new(name=name)
                for i in np.nonzero(w > 1e-4)[0].tolist():
                    g.add([i], float(w[i]), "REPLACE")
            for m in [m for m in q.modifiers if m.type not in LIVE]:
                q.modifiers.remove(m)
        print("CHASE_PART", o.name, len(s.T), len(T), round(time.time() - t0), flush=True)
        rows.append((o.name, len(obs), len(s.T), int(a.sum()), int((b & ~a).sum()), len(T), round(far * 1e3, 3)))
    log("reduced", sum(r[2] for r in rows), "->", sum(r[5] for r in rows), "different triangles;", sum(r[1] * r[2] for r in rows), "->", sum(r[1] * r[5] for r in rows), "with repeats")
    if "CHASE_T" in bpy.data.scenes:
        bpy.data.scenes.remove(bpy.data.scenes["CHASE_T"])
    with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(out))), f"chase_{quality}_parts.json"), "w") as f:       # name, users, triangles before, seen, open, triangles after, movement in mm
        json.dump(rows, f)
    bpy.data.orphans_purge(do_recursive=True)
    for m in bpy.data.materials:                                 # haze or dust added later must not turn a million triangles into lamps
        if not m.name.startswith(("P992_Lamp_", "Lamp")):
            m.cycles.emission_sampling = "NONE"
    bpy.data.libraries.write(out, {ctx.collection, *bpy.data.materials}, fake_user=False, compress=False); log("written")


def weights(o, old, new):
    """[(group name, weight of each new point)], from the nearest old points: hooks keep moving the same cloth."""
    if not o.vertex_groups or not len(new):
        return []
    W = [np.zeros(len(old)) for _ in o.vertex_groups]
    for v in o.data.vertices:
        for g in v.groups:
            W[g.group][v.index] = g.weight
    kd = KDTree(len(old))
    for i, p in enumerate(old.tolist()):
        kd.insert(p, i)
    kd.balance(); at = np.array([kd.find(p)[1] for p in new.tolist()])
    return [(g.name, w[at]) for g, w in zip(o.vertex_groups, W)]


if __name__ == "__main__":
    main(*sys.argv[sys.argv.index("--") + 1:][:2])
