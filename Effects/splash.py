"""Rain impacts: small crowns of secondary drops on the road and on whatever the rain hits first (car, kerbs).
Each impact lives about 70 ms, so the layer is a pure function of (state, frame) like the falling rain."""
import math
import numpy as np
import bpy
from mathutils import Vector
from nodes import object_for
from ripples import drops_per_second
import streaks

LIFE = .07          # s
G = 9.81
BUDGET = 9000       # impacts drawn


def update(state, frame, ground, boxes, bvh=None, roof=None):
    """ground: BVH that receives the drops from above. boxes: ((x0, x1, y0, y1, z_top, share), ...) areas to fill."""
    o = object_for("P992_FX_splash", "ripples", None)
    if state.precip <= 0 or not state.on("ripples"):
        o.data.clear_geometry(); return o
    r = np.random.default_rng([state.seed, 83, state.birth(frame) if state.loop_frames else frame])
    rate = drops_per_second(state.precip, 1.2) * LIFE
    C, V, D, W = [], [], [], []
    for x0, x1, y0, y1, zt, share in boxes:
        n = min(int(rate * (x1 - x0) * (y1 - y0)), int(BUDGET * share))
        for x, y, a, s in np.column_stack([r.uniform(x0, x1, n), r.uniform(y0, y1, n), r.random(n), r.random(n)]):
            hit, nrm, _, _ = ground.ray_cast(Vector((x, y, zt)), Vector((0, 0, -1)), zt + 3)
            if hit is None or nrm.z < .2:
                continue
            age = a * LIFE
            m = 4 + int(5 * s)
            th = r.uniform(0, 2 * math.pi) + np.arange(m) * 2 * math.pi / m + r.normal(0, .25, m)
            el = np.radians(r.uniform(48, 76, m)); sp = r.uniform(.45, .95, m) * (.7 + .7 * s)
            v = np.stack([np.cos(th) * np.cos(el) * sp, np.sin(th) * np.cos(el) * sp, np.sin(el) * sp - G * age], 1)
            p = np.array(hit) + np.stack([np.cos(th) * np.cos(el) * sp * age, np.sin(th) * np.cos(el) * sp * age, np.sin(el) * sp * age - .5 * G * age * age + .001], 1)
            C.append(p); V.append(v * state.exposure); D.append(r.uniform(.35, 1.0, m) * 1e-3); W.append(np.full(m, 1 - .6 * a))
    if not C:
        o.data.clear_geometry(); return o
    c, v, d, w = (np.concatenate(q) for q in (C, V, D, W))
    streaks.build(o, c, v, d, streaks.coverage(d, np.linalg.norm(v, axis=1), 1.6) * w, 3)
    streaks.finish(o, bpy.data.materials.get("P992_FX_Streak") or streaks.water_streak_material())
    o["p992_drops"] = len(c)
    return o
