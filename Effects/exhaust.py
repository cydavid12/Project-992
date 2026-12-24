"""Condensing exhaust vapour. Visible only when cold, humid air makes water condense; restrained at Tokyo temperatures."""
import math
import bpy
from nodes import set_values
from state import smooth
import plume

FALLBACK = {"L": (-.075, -1.02, .335), "R": (.075, -1.02, .335)}


def visibility(state):
    return state.engine * (1 - smooth(4.0, 19.0, state.air_temp)) * smooth(.3, .9, state.humidity)


def update(state, frame, body=None):
    out = []
    v = state.speed_at(frame)
    vis = visibility(state) if state.on("exhaust") else 0.0
    t = (frame - state.track_start) / state.fps
    pulse = 1.0 + (0.0 if v > 2 else .18) * math.sin(t * 5.1)   # slow breathing at idle, not individual firing events
    for i, side in enumerate("LR"):
        e = bpy.data.objects.get(f"P992_Exhaust_{side}")
        name = f"P992_FX_exhaust_{side}"
        m = bpy.data.materials.get(name) or plume.material(name, anisotropy=.2)
        loc = FALLBACK[side]
        if e is not None:
            bpy.context.view_layer.update()
            loc = (body.matrix_world.inverted() @ e.matrix_world.translation) if body else e.matrix_world.translation
        o = plume.box(name, "exhaust", body, loc, .8, 3.0, 1.3, m, below=.33)
        o.hide_render = o.hide_viewport = vis <= .01
        k = min(v / 12.0, 1.0)                              # road speed shreds the plume
        jet = 2.2 + 3.5 * state.throttle
        set_values(m.node_tree, amount=6.0 * vis * pulse * (1 - .75 * k) * (1 + .6 * state.throttle), w0=.045, h0=.045,
                   wg=.17 + .1 * k, hg=.17 + .06 * k, rise=.16 * (1 - k), reach=.55 + .35 * k,
                   drift=t * jet * .6 + state.distance_at(frame) * .8, stretch=1.2 + k * 2, base=0, seed=40 + 7.3 * i, freq=8)
        out.append(o)
    return out
