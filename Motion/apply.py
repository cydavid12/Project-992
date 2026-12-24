"""Keys the car and the chase camera in Blender from an exported track (see API.md).

    import apply                                  # with Motion/ on sys.path
    info = apply.apply(track_dir, clip="loop")    # after build_car(); works with any rig that uses the contract names

P992_Ego is added above P992_Body and carries the road pose; the body moves on it while the tyres stay on the road.
"""
import json, math, os
import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(HERE, "constants.json")) as f:
    C = json.load(f)
WHEELS = ("FL", "FR", "RL", "RR")


def _rot(axis, a):
    a = np.asarray(a, float)
    m = np.zeros(a.shape + (3, 3))
    i, j = {"x": (1, 2), "y": (2, 0), "z": (0, 1)}[axis]
    k = 3 - i - j
    m[..., k, k] = 1
    m[..., i, i] = m[..., j, j] = np.cos(a)
    m[..., i, j], m[..., j, i] = -np.sin(a), np.sin(a)
    return m


def _key(ob, name, frames, values, path):
    """Replace the animation of one property with dense linear keys; values is (n,) or (n, k)."""
    values = np.asarray(values, float)
    values = values[:, None] if values.ndim == 1 else values
    ad = ob.animation_data or ob.animation_data_create()
    if ad.action is None or not ad.action.name.startswith("P992_Drive"):
        act = bpy.data.actions.new("P992_Drive_" + name)
        ad.action = act
        ad.action_slot = act.slots.new("OBJECT", name)
        act.layers.new("Drive").strips.new(type="KEYFRAME")
    bag = ad.action.layers[0].strips[0].channelbag(ad.action_slot, ensure=True)
    for i in range(values.shape[1]):
        old = bag.fcurves.find(path, index=i)
        if old:
            bag.fcurves.remove(old)
        c = bag.fcurves.new(path, index=i)
        c.keyframe_points.add(len(frames))
        c.keyframe_points.foreach_set("co", np.column_stack([frames, values[:, i]]).ravel())
        c.keyframe_points.foreach_set("interpolation", np.ones(len(frames), dtype=np.int32))  # LINEAR
        c.update()


def _lamps(d, frames, whole, running):
    """Step the lamp channels on whole frames, through Vehicle/lights.py. Returns False if the car has no lamps."""
    if "P992_Lamp_Brake" not in bpy.data.materials:
        return False
    import lights
    for m in bpy.data.materials:  # drop keys of a clip applied earlier
        if m.name.startswith("P992_Lamp_") and m.node_tree:
            m.node_tree.animation_data_clear()
    prev = None
    for i in np.nonzero(whole)[0]:
        now = {"brake": d["brake"][i], "high_stop": d["brake"][i], "indicator_l": d["indicator_l"][i], "indicator_r": d["indicator_r"][i]}
        if prev != now:
            if prev:  # hold the old level up to just before the switch, so nothing ramps
                lights.set_state(frame=float(frames[i]) - 0.51, **prev)
            lights.set_state(frame=float(frames[i]) - 0.5 if prev else float(frames[i]), **now)
            prev = now
    if running is not None:
        lights.set_state(running=running)
    return True


def apply(track_dir, clip="loop", frame0=1, origin=(0.0, 0.0, 0.0), camera=True, running=None, lamps=True):
    """Key everything. Clip frame 0 lands on Blender frame `frame0`. `origin` is subtracted from world positions."""
    with open(os.path.join(track_dir, "track.json")) as f:
        meta = json.load(f)
    d = dict(np.load(os.path.join(track_dir, clip + ".npz")))
    fr, n = d["frame"] + frame0, len(d["frame"])
    sc, ob = bpy.context.scene, bpy.data.objects
    body = ob["P992_Body"]
    ego = ob.get("P992_Ego")
    if ego is None:
        ego = ob.new("P992_Ego", None)
        body.users_collection[0].objects.link(ego)
        body.parent = ego
    ego.rotation_mode = body.rotation_mode = "YXZ"  # roll, then pitch, then yaw
    xyz = np.column_stack([d["x"], d["y"], d["z"]]) - np.asarray(origin)
    _key(ego, "Ego", fr, xyz, "location")
    _key(ego, "Ego", fr, np.column_stack([d["road_pitch"], d["road_roll"], d["yaw"]]), "rotation_euler")
    B = _rot("x", d["pitch"]) @ _rot("y", d["roll"])
    pivot = np.array([0, C["vehicle"]["wheelbase"] / 2, C["vehicle"]["suspension_centre_z"]])
    at = pivot - B @ pivot + np.outer(d["heave"], [0, 0, 1])
    _key(body, "Body", fr, at, "location")
    _key(body, "Body", fr, np.column_stack([d["pitch"], d["roll"], 0 * fr]), "rotation_euler")
    Bi = np.swapaxes(B, 1, 2)
    for w in WHEELS:
        hub, spin = ob["P992_Hub_" + w], ob["P992_Spin_" + w]
        rest = hub.get("p992_rest") or [*hub.location, hub.rotation_euler.y]
        hub["p992_rest"] = list(rest)
        x, y, z, camber = rest
        want = np.column_stack([np.full(n, x), np.full(n, y), z + d["road_" + w]])
        loc = (Bi @ (want - at)[..., None])[..., 0]
        M = Bi @ _rot("z", d.get("steer_" + w, 0 * fr)) @ _rot("y", np.full(n, camber))
        hub.rotation_mode = "XYZ"
        _key(hub, "Hub_" + w, fr, loc, "location")
        _key(hub, "Hub_" + w, fr, np.column_stack([np.arctan2(M[:, 2, 1], M[:, 2, 2]), -np.arcsin(M[:, 2, 0]), np.arctan2(M[:, 1, 0], M[:, 0, 0])]), "rotation_euler")
        spin.rotation_mode = "XYZ"
        _key(spin, "Spin_" + w, fr, -d["spin_" + w], "rotation_euler")  # index 0 is x
    sw = ob.get("P992_SteeringWheel")
    if sw:
        from mathutils import Matrix, Quaternion
        q0 = Quaternion(sw.get("p992_rest") or sw.matrix_local.to_quaternion())
        sw["p992_rest"] = list(q0)
        sign = -1 if (q0 @ Matrix.Identity(3).col[2]).y > 0 else 1  # local Z towards the driver: left turn is positive
        q = np.array([q0 @ Quaternion((0, 0, 1), sign * a) for a in d["steer"] * C["channels"]["steering_ratio"]])
        sw.rotation_mode = "QUATERNION"
        _key(sw, "SteeringWheel", fr, q, "rotation_quaternion")
    whole = np.abs(d["frame"] - np.round(d["frame"])) < 1e-6
    lamps = _lamps(d, fr, whole, running) if lamps else False
    cam = None
    if camera:
        cam = ob.get("P992_ChaseCam")
        if cam is None:
            cam = ob.new("P992_ChaseCam", bpy.data.cameras.new("P992_ChaseCam"))
            sc.collection.objects.link(cam)
            cam.data.clip_start, cam.data.clip_end = 0.05, 3000
        cam.data.sensor_fit = "HORIZONTAL"
        cam.data.angle, cam.data.shift_y = math.radians(meta["camera"]["hfov_deg"]), meta["camera"]["shift_y"]
        cam.rotation_mode = "XYZ"
        _key(cam, "ChaseCam", fr, np.column_stack([d["cam_x"], d["cam_y"], d["cam_z"]]) - np.asarray(origin), "location")
        _key(cam, "ChaseCam", fr, np.column_stack([np.pi / 2 + d["cam_pitch"], 0 * fr, d["cam_yaw"]]), "rotation_euler")
        sc.camera = cam
    r, info = sc.render, meta["clips"][clip]
    r.fps, r.fps_base = meta["render"]["fps"], 1.0
    sc.frame_start, sc.frame_end = frame0, frame0 + info["frames"] - 1
    r.use_motion_blur, r.motion_blur_shutter, r.motion_blur_position = True, meta["render"]["shutter"], "CENTER"
    for w in WHEELS:  # curved spoke paths need more than two poses inside the shutter
        for o in ob["P992_Spin_" + w].children_recursive:
            o.cycles.use_motion_blur, o.cycles.motion_steps = True, meta["render"]["wheel_motion_steps"]
    return {"camera": cam, "ego": ego, "lamps": lamps, "frames": [frame0 + k for k in info["render"]], "meta": meta}
