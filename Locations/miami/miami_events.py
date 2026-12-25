"""Rare moments laid over the unchanged loop (patch events, see Tools/SCENE_API.md). Imported only when an event is asked for."""
import math
import numpy as np
import lap

WINDOW = {"dolphins": (1505, 1785), "seabirds": (1150, 1480), "classic-racer": (1500, 1780)}


def _pose(P, s, u, z, turn=0.):
    p = P.at(np.array([float(s)]), np.array([float(u)]))[0]; return dict(pos=(float(p[0]), float(p[1]), float(z)), heading=float(P.land.axis(s)[2]) + turn)


def add(P, scene, name):
    """Build one event; returns (objects, pose(frame) or None)."""
    f0, f1 = WINDOW[name]; t0 = f0 / 30.
    if name in ("dolphins", "seabirds"):
        import heroes
        if name == "dolphins":                                    # three or four travel with us along the causeway, on the port side of the bay
            r = heroes.add_event("dolphins", P.root, anchor=_pose(P, 892., 66., .02), t0=t0 + .12, fps=30, frame_start=1, seed=2)
        else:                                                     # gulls and terns cross the bridge from the bay
            r = heroes.add_event("seabird_flock", P.root, anchor=_pose(P, 628., 8., 15.5, math.radians(62)), t0=t0 + .12, fps=30, frame_start=1, seed=5)
        return list(r["objects"]), None
    import supercars, road
    FR = P.FR; t = FR / 30.; road2 = P.surf[1]; lane, world = _free_lane(P, t, t0); root, pose = supercars.build("classic", colour="cream", finish="dusty", lamps="day", lod=0, seed=6, collection=P.root)
    S = lap.LAP - world; q = np.mod(S, lap.LAP); k = np.floor(world / lap.LAP); p = np.array(road2.point(q, lane + 0 * q)); p[:, :2] += k[:, None] * P.land.step; fr = road2.frame(q)
    P.key(root, p, "location"); P.key(root, np.c_[np.arctan(fr["grade"]), 0 * q, np.unwrap(fr["yaw"])], "rotation_euler"); P.keyhide(root, (FR < f0 + 4) | (FR > f1 - 5)); P.moving.append(root)
    return [root, *root.children_recursive], lambda f: pose(distance=float(S[int(f) + 1] - S[0]))


def _free_lane(P, t, t0):
    """The oncoming lane and small time shift in which it never closes on another car."""
    best = None
    for lane in (0., -lap.W, lap.W):
        for w0 in np.arange(965., 1060., 10.):
            world = w0 - 25.5 * (t - t0); on = (t > t0) & (t < t0 + 9.2); gap = min([float(np.min(np.abs(w - world)[on])) for l, w in P.oncoming if abs(l - lane) < 1.] or [999.])
            if best is None or min(gap, 45.) > min(best[0], 45.):
                best = (gap, lane, world)
    print("classic racer: nearest car in its lane %.0f m" % best[0]); return best[1:]


def rect(scene, objects, name, set_frame, margin=70):
    """Picture rectangle at 2560x1664 that holds the objects through the event, for render_events.json."""
    import bpy
    from bpy_extras.object_utils import world_to_camera_view as view
    from mathutils import Vector
    f0, f1 = WINDOW[name]; X = []
    for f in range(f0, f1, 10):
        set_frame(f); dg = bpy.context.evaluated_depsgraph_get()
        for o in objects:
            e = o.evaluated_get(dg)
            if o.type == "MESH" and not e.hide_render:
                for c in e.bound_box:
                    v = view(scene, scene.camera, e.matrix_world @ Vector(c))
                    if v.z > .5 and -.3 < v.x < 1.3:
                        X.append((np.clip(v.x, 0, 1) * 2560, (1 - np.clip(v.y, 0, 1)) * 1664))
    X = np.array(X); a, b = np.maximum(X.min(0) - margin, 0), np.minimum(X.max(0) + margin, (2560, 1664)); return [int(a[0]), int(a[1]), int(b[0] - a[0]), int(b[1] - a[1])]
