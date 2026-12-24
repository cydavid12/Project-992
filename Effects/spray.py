"""Tyre spray: ballistic drops thrown by the tread plus a low mist wake. Nothing exists at zero speed."""
import numpy as np
import bpy
from nodes import object_for, set_values
from state import smooth, terminal_velocity, G
import streaks, plume

# contact patches from the shared contract: x, y, tyre radius, tyre width
WHEELS = {"FL": (-.815, 2.457, .350, .275), "FR": (.815, 2.457, .350, .275),
          "RL": (-.791, 0.0, .367, .335), "RR": (.791, 0.0, .367, .335)}
LIFE = 0.7           # s
RATE = 26000.0       # drawn drops per second and wheel at 25 m/s on a saturated road
FRONT_SHARE = .35    # front spray is mostly caught by the arch and floor


def film(state):
    return smooth(.15, .85, state.wetness)


def intensity(state, frame):
    """0..1.6. Rises with v^1.5, exactly zero when the car stands."""
    v = max(state.speed_at(frame), 0.0)
    return film(state) * smooth(.4, 3.0, v) * min((v / 25.0) ** 1.5, 1.6)


def _drops(state, frame, name):
    x0, y0, R, w = WHEELS[name]
    C, D, V = [], [], []
    d_now = state.distance_at(frame)
    share = FRONT_SHARE if name[0] == "F" else 1.0
    for fb in range(frame - int(LIFE * state.fps), frame + 1):
        n = int(RATE * intensity(state, fb) * share / state.fps)
        if n == 0:
            continue
        u = np.random.default_rng([state.seed, list(WHEELS).index(name), state.birth(fb)]).random((n, 7))
        age = (frame - fb + u[:, 0]) / state.fps
        d = .25 + 1.1 * u[:, 1] ** 2.5                          # mm
        th = np.radians(4 + 34 * u[:, 2] ** 1.6)                # release angle behind the contact patch
        v = state.speed_at(fb)
        vt = terminal_velocity(d); tau = vt / G
        dec = 1 - np.exp(-age / tau)
        vz0 = v * np.sin(th) * .55
        vx0 = (u[:, 3] - .5) * (1.2 + .10 * v)
        s = (d_now - state.distance_at(fb)) + u[:, 0] * v / state.fps
        slip = .55 + .3 * u[:, 4]                               # wake drags the spray along, so it falls behind slower than the road
        y = y0 - R * np.sin(th) - s * slip
        x = x0 + (u[:, 5] - .5) * w + vx0 * tau * dec
        z = R * (1 - np.cos(th)) + .004 + vz0 * tau * dec - vt * (age - tau * dec)
        vel = np.stack([vx0 * (1 - dec), -state.speed_at(frame) * slip, vz0 * (1 - dec) - vt * dec], 1)
        ok = (z > .003) & (u[:, 6] < np.exp(-s / 3.2))
        C.append(np.stack([x, y, z], 1)[ok]); D.append(d[ok]); V.append(vel[ok])
    if not C:
        return None
    return np.concatenate(C), np.concatenate(D) * 1e-3, np.concatenate(V)


def update(state, frame, body=None):
    """body: P992_Body (or None in world space). Drops and mist are parented to it, so they share its motion."""
    drops = object_for("P992_FX_spray_drops", "spray", body)
    gate = smooth(.3, 1.5, state.speed_at(frame)) if state.on("spray") else 0.0
    parts = [p for p in (_drops(state, frame, w) for w in WHEELS) if p] if gate > 0 else []
    if parts:
        c, d, v = (np.concatenate(a) for a in zip(*parts))
        vec = v * state.exposure
        streaks.build(drops, c, vec, d, streaks.coverage(d, np.linalg.norm(vec, axis=1), 3.0 * gate), 3)
    else:
        drops.data.clear_geometry()
    streaks.finish(drops, bpy.data.materials.get("P992_FX_Streak") or streaks.water_streak_material())
    drops["p992_drops"] = sum(len(p[0]) for p in parts)
    amt = intensity(state, frame) * gate
    if state.loop_frames:                                    # the noise field of the mist restarts at the seam: thin it there for half a second
        n = (frame - state.track_start) % state.loop_frames
        amt *= smooth(-1.0, 14.0, min(n, state.loop_frames - n))
    v = state.speed_at(frame); k = min(v / 25, 1)
    out = [drops]
    for i, (name, (x, y, R, w)) in enumerate(WHEELS.items()):
        mname = f"P992_FX_mist_{name}"
        m = bpy.data.materials.get(mname) or plume.material(mname)
        o = plume.box(mname, "spray", body, (x, y - R * .35, 0.0), 1.1, 7.0, 1.3, m)
        o.hide_render = o.hide_viewport = amt <= 1e-4
        set_values(m.node_tree, amount=amt * (1.5 if name[0] == "R" else .6), w0=w * .5, h0=.07 + .05 * k,
                   wg=.14, hg=.12, reach=.7 + 1.7 * k, drift=state.distance_at(frame) * .7,
                   stretch=1 + v * state.exposure * 4, base=1, seed=i * 13.7, freq=5.5)
        out.append(o)
    return out
