"""Finds which car or road surfaces get wet, and samples points on them. Everything is stored in the surface's own rest space."""
import numpy as np
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

WETTABLE = {"Paint", "Carbon", "CarbonMatte", "TrimBlack", "PlasticBlack", "GlassTint", "GlassClear", "DecalBlack",
            "MirrorGlass", "Chrome", "ExhaustTip"}
# legibility: nothing may sit on these
READABLE = {"PlateBlack", "PlateSilver", "LampRed", "LampRedOff", "LampWhite", "LampAmber", "GlassLamp"}


class Surface:
    """World-space triangle soup of the car at rest, with a wettable flag per triangle and a BVH over everything."""

    def __init__(self, objects, wettable=WETTABLE, extra=()):
        dg = bpy.context.evaluated_depsgraph_get()
        V, T, W, base = [], [], [], 0
        for o in objects:
            if o.type != "MESH" or o.hide_render or o.name.startswith("P992_FX") or o.parent_type == "BONE":
                continue
            ev = o.evaluated_get(dg); me = ev.to_mesh()
            me.calc_loop_triangles()
            nv, nt = len(me.vertices), len(me.loop_triangles)
            if nt:
                v = np.empty(nv * 3, np.float32); me.vertices.foreach_get("co", v)
                t = np.empty(nt * 3, np.int32); me.loop_triangles.foreach_get("vertices", t)
                mi = np.empty(nt, np.int32); me.loop_triangles.foreach_get("material_index", mi)
                M = np.array(ev.matrix_world)
                names = [(s.material.name.split(".")[0] if s.material else "") for s in ev.material_slots] or [""]
                good = np.array([n in wettable or n in extra for n in names])
                spinning = any(p.name.startswith(("P992_Spin", "P992_Hub")) for p in _ancestors(o))
                V.append(v.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]); T.append(t.reshape(-1, 3) + base)
                W.append(good[np.clip(mi, 0, len(names) - 1)] & (not spinning))
                base += nv
            ev.to_mesh_clear()
        if not V:
            raise ValueError("no mesh surfaces to wet")
        self.v = np.concatenate(V).astype(float); self.t = np.concatenate(T); self.wet = np.concatenate(W)
        a, b, c = (self.v[self.t[:, i]] for i in range(3))
        cr = np.cross(b - a, c - a); ln = np.linalg.norm(cr, axis=1)
        self.area = ln / 2; self.n = cr / np.maximum(ln, 1e-12)[:, None]
        self.bvh = BVHTree.FromPolygons(self.v.tolist(), self.t.tolist(), all_triangles=True)

    def sample(self, n, rng, weight=None):
        """n points on wettable triangles, area x weight distributed. Returns (points, normals, triangle ids)."""
        w = self.area * self.wet * (1 if weight is None else weight)
        if w.sum() <= 0:
            return np.zeros((0, 3)), np.zeros((0, 3)), np.zeros(0, int)
        k = np.searchsorted(np.cumsum(w) / w.sum(), rng.random(n)).clip(0, len(w) - 1)
        r1, r2 = np.sqrt(rng.random(n)), rng.random(n)
        a, b, c = (self.v[self.t[k, i]] for i in range(3))
        return (a * (1 - r1)[:, None] + b * (r1 * (1 - r2))[:, None] + c * (r1 * r2)[:, None]), self.n[k], k

    def open_side(self, p, n):
        """Orient normals to the exposed side; drops points buried between skins. Returns (mask, normals)."""
        ok, out = np.zeros(len(p), bool), n.copy()
        for i in range(len(p)):
            P, N = Vector(p[i]), Vector(n[i])
            f = self.bvh.ray_cast(P + N * 4e-4, N, .012)[0] is None
            if f:
                ok[i] = True
                continue
            if self.bvh.ray_cast(P - N * 4e-4, -N, .012)[0] is None and n[i][2] < 0:
                ok[i] = True; out[i] = -n[i]
        return ok, out

    def exposure(self, p, n, rain_dir):
        """1 where rain arrives directly, small where the wing, roof or an arch shelters the point."""
        d = -np.asarray(rain_dir, float); d /= np.linalg.norm(d)
        D = Vector(d); e = np.empty(len(p))
        for i in range(len(p)):
            hit = self.bvh.ray_cast(Vector(p[i]) + Vector(n[i]) * 1.5e-3, D, 4.0)[0] is not None
            e[i] = .10 if hit else 1.0
        return e


def _ancestors(o):
    while o.parent:
        o = o.parent
        yield o


def shelter_bvh(objects):
    """World-space BVH of decks, roofs and the car, for rain culling."""
    return Surface(objects, wettable=set()).bvh


def rain_direction(state, speed):
    """Rain velocity seen from the car for a 2 mm drop."""
    from state import terminal_velocity
    return np.array([state.wind[0], state.wind[1] - speed, -float(terminal_velocity(2.0))])


def anchor_transform(anchor):
    """(R, t) taking world points to the anchor's local space."""
    if anchor is None:
        return np.eye(3), np.zeros(3)
    M = np.array(anchor.matrix_world.inverted())
    return M[:3, :3], M[:3, 3]
