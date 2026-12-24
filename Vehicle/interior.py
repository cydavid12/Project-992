"""P992 interior and driver. build(ctx) -> dict of objects (owned by w06)."""
import importlib
import math
import bpy
import numpy as np
from mathutils import Matrix, Vector
import interior_env as E
import interior_geo as g


def _empty(ctx, name, M, parent, size=.05):
    o = bpy.data.objects.new(name, None); o.empty_display_size = size
    ctx.collection.objects.link(o); o.parent = parent
    o.matrix_local = g.world(parent).inverted() @ M if parent is not ctx.root else M
    return o


def rig(ctx):
    """SteeringWheel: rotate about local Z. Hands ride on the wheel. Head pivots at the neck."""
    R = Matrix((E.WR, E.WU, E.WN)).transposed().to_4x4()
    sw = _empty(ctx, 'P992_SteeringWheel', Matrix.Translation(E.WC) @ R, ctx.root, .2)
    import interior_driver as d
    r = {'SteeringWheel': sw, 'Head': _empty(ctx, 'P992_Head', Matrix.Translation(Vector(E.HEAD) - Vector((0, .02, .12))), ctx.root, .15)}
    for s in 'RL':
        r['Hand_' + s] = _empty(ctx, 'P992_Hand_' + s, Matrix.Translation(d.wrist(s)) @ R, sw)
    bpy.context.view_layer.update()      # parents must be evaluated before children read their matrices
    return r


PARTS = ('seats', 'cockpit', 'cage', 'trim', 'driver')


def build(ctx, only=None):
    env = E.Env(); print('interior envelope:', env.src)
    r = rig(ctx); out = list(r.values())
    for p in PARTS:
        if only and p not in only:
            continue
        m = importlib.import_module('interior_' + p)
        out += m.build(ctx, r) if p == 'driver' else m.build(ctx, env, r)
    return {o.name: o for o in out}
