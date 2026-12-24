"""Falling rain in three depth ranges. Drops live on a world-fixed lattice that wraps around the camera,
so a frame depends only on (state, frame, camera) and any frame can be re-rendered alone."""
import math
import numpy as np
import bpy
from mathutils import Vector
from nodes import object_for
from state import marshall_palmer, sample_diameters, terminal_velocity
import streaks

# depth range m, smallest drawn diameter mm, most drops drawn in the wrap box
LAYERS = {
    "rain_near": dict(depth=(0.6, 5.0), dmin=0.8, budget=60000, gain=2.5, sides=5),
    "rain_mid": dict(depth=(5.0, 28.0), dmin=1.2, budget=260000, gain=4.0, sides=3),
    "rain_far": dict(depth=(28.0, 80.0), dmin=2.0, budget=260000, gain=3.0, sides=3),
}
MAX_COMPENSATION = 6.0


def air_displacement(state, frame):
    """Movement of the air mass in the scene since the first frame."""
    t = (frame - state.track_start) / state.fps
    y = -state.distance_at(frame) if state.treadmill else 0.0
    return np.array([state.wind[0] * t, state.wind[1] * t + y, 0.0])


def camera_velocity(state, frame, heading=None):
    if state.treadmill:
        return np.zeros(3)
    h = np.array(heading if heading is not None else (0, 1, 0), float)
    return h / np.linalg.norm(h) * state.speed_at(frame)


def frustum(cam, scene):
    """Tangents of the half angles (x, y)."""
    pts = [Vector(p) for p in cam.data.view_frame(scene=scene)]
    return max(abs(p.x / p.z) for p in pts), max(abs(p.y / p.z) for p in pts)


def update(layer, state, frame, cam, scene=None, cam_vel=None, shelter=None, heading=None):
    """Rebuild one rain layer for `frame`. shelter: mathutils BVHTree of roofs, decks and the car in world space."""
    scene = scene or bpy.context.scene
    o = object_for(f"P992_FX_{layer}", layer, cam)      # child of the camera: no second blur from camera motion
    if state.precip <= 0 or not state.on(layer) or (state.reduce_motion and layer == "rain_near"):
        o.data.clear_geometry(); o["p992_drops"] = 0
        return o
    cfg = LAYERS[layer]; z0, z1 = cfg["depth"]
    tx, ty = frustum(cam, scene)
    reach = z1 * math.sqrt(1 + tx * tx + ty * ty)
    # The box spans the whole frustum in every direction, otherwise wrapping would leave dry corners.
    box = np.array([reach * 2 * max(tx, .6), reach * 1.05, z1 * (2 * ty + .6) + 2])
    box[:2] = box[:2].max()
    T = state.loop_frames / state.fps
    if T and state.lap:                                   # a whole number of boxes per lap
        box[1] = state.lap / max(1, int(state.lap / box[1]))
    lam, dens = marshall_palmer(state.precip, cfg["dmin"])
    want = dens * box.prod()
    n = int(min(want, cfg["budget"]))
    comp = min(want / max(n, 1), MAX_COMPENSATION)
    r = np.random.default_rng([state.seed, list(LAYERS).index(layer), 17])
    u = r.random((cfg["budget"], 4))[:n]                 # prefix stays the same when the rate changes
    d = sample_diameters(u[:, 3], state.precip, cfg["dmin"])
    vel = np.zeros((n, 3)); vel[:, 2] = -terminal_velocity(d)
    vel[:, 0] = state.wind[0]; vel[:, 1] = state.wind[1]
    t = (frame - state.track_start) / state.fps
    if T:                                                # each drop crosses the box a whole number of times per repeat
        vel = np.round(vel * T / box) * box / T
        p = u[:, :3] * box + vel * t
    else:
        p = u[:, :3] * box + air_displacement(state, frame)
        p[:, 2] += vel[:, 2] * t
    if state.treadmill:
        vel[:, 1] -= state.speed_at(frame)
    M = np.array(cam.matrix_world.normalized()); R, C = M[:3, :3], M[:3, 3]
    fwd = -R[:, 2]
    lo = C + fwd * z1 * .5 - box * .5
    p = lo + np.mod(p - lo, box)
    q = (p - C) @ R                                      # camera space
    dep = -q[:, 2]
    cv = np.asarray(cam_vel, float) if cam_vel is not None else camera_velocity(state, frame, heading)
    streak = ((vel - cv) @ R) * state.exposure
    pad = np.linalg.norm(streak, axis=1) * .5
    ok = (dep > z0) & (dep < z1) & (np.abs(q[:, 0]) < dep * tx + pad) & (np.abs(q[:, 1]) < dep * ty + pad)
    ok &= dep - np.abs(streak[:, 2]) * .5 > .25          # a streak may not cross the lens
    idx = np.nonzero(ok)[0]
    if shelter is not None and len(idx):
        up = -vel / np.linalg.norm(vel, axis=1)[:, None]
        idx = np.array([i for i in idx if shelter.ray_cast(Vector(p[i]), Vector(up[i]), 60.0)[0] is None], int)
    dm = d[idx] * 1e-3
    cover = streaks.coverage(dm, np.linalg.norm(streak[idx], axis=1), cfg["gain"] * comp)
    streaks.build(o, q[idx], streak[idx], dm, cover, cfg["sides"])
    streaks.finish(o, bpy.data.materials.get("P992_FX_Streak") or streaks.water_streak_material())
    o["p992_drops"] = len(idx)
    return o


def update_all(state, frame, cam, **k):
    return [update(l, state, frame, cam, **k) for l in LAYERS]
