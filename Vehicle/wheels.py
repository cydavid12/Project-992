"""P992 wheels, tyres, brakes, hubs and the hub/spin rig (owner w02).

Rig: P992_Body > P992_Hub_xx (rotation_euler = (0, camber, steer): animate .z to steer, +z = left)
     > P992_Spin_xx (animate rotation_euler.x; forward rolling is NEGATIVE x: d(rot.x) = -distance / rolling radius).
Tyres flatten against z=0 of P992_Body through a Geometry Nodes modifier, at any spin or steer angle.
"""
import math
import bpy
import numpy as np
import wheels_brake as B
import wheels_rim as W
import wheels_sdf as S
import wheels_tyre as T

WB = 2.457
DEFLECT = .008
# tracks 1.612/1.564 lie between the two published pairs (1.630/1.582 and 1.601/1.553): tyres tuck inside the arch lips.
# x is half the track at ground level; camber moves the hub inboard so the contact patch keeps the track
AXLE = {
    'F': dict(x=.806, y=WB, camber=math.radians(1.7), xd=.008, cal=math.radians(199.5), spoke=6.7, valve=3),
    'R': dict(x=.782, y=0., camber=math.radians(2.0), xd=.000, cal=math.radians(-26), spoke=11.7, valve=2),
}
ROLL_RADIUS = {'F': .342, 'R': .359}


def hub_centre(ax):
    a = AXLE[ax]
    z = T.SPEC[ax]['R'] - DEFLECT
    return a['x'] - z * math.tan(a['camber']), a['y'], z


def build(ctx):
    final = ctx.quality == 'final'
    out = {}
    m = ctx.mat

    def obj(name, data, parent, loc=(0, 0, 0), rot=(0, 0, 0)):
        o = bpy.data.objects.new(name, data)
        o.parent, o.location, o.rotation_euler = parent, loc, rot
        ctx.collection.objects.link(o)
        out[name] = o
        return o

    def empty(name, parent, loc, rot=(0, 0, 0), size=.15):
        o = obj(name, None, parent, loc, rot)
        o.empty_display_size = size
        return o

    def mirror_z(p):
        V, N, F, M = p
        F = [q[::-1] for q in F] if isinstance(F, list) else F[:, ::-1]
        return V * [1, 1, -1], N * [1, 1, -1], F, M

    def mirror_x(p):
        V, N, F, M = p
        F = [q[::-1] for q in F] if isinstance(F, list) else F[:, ::-1]
        return V * [-1, 1, 1], N * [-1, 1, 1], F, M

    def mesh(name, p, mats):
        return S.make_mesh('P992_Wheels_' + name, p[0], p[2], p[1], [m(k) for k in mats], p[3] if len(p) > 3 else None)

    nut = mesh('Nut', S.join([(*W.nut(.0009 if final else .0012), 0), (*W.nut_marks(), 1)]), ['WheelNut', 'BoltMetal'])
    valve = mesh('Valve', W.valve(), ['Rubber'])
    for ax in 'FR':
        a, sp, ts = AXLE[ax], W.SPEC[ax], T.SPEC[ax]
        rim = S.join([(*W.spokes(ax, *((.0009, 112000) if final else (.0016, 80000))), 0), (*W.barrel(ax, 288 if final else 120), 0)])
        rim = mesh('Rim_' + ax, rim, ['WheelBlack'])
        tyre = T.tyre_mesh('P992_Wheels_Tyre_' + ax, ax, [m('Tire'), m('Rubber')], final)
        disc = mesh('Disc_' + ax, B.disc(ax, final), ['RotorCeramic'])
        bell = mesh('Bell_' + ax, B.bell(ax, final), ['TrimBlack', 'BoltMetal'])
        cal = B.caliper(ax, final)
        cals = {}
        cmats = ['CaliperBlack', 'BoltMetal', 'TrimBlack']
        # the -z end carries the bleed nipple and must finish on top
        for sd in 'RL':
            up = (ax == 'F') == (sd == 'R')
            cals[sd] = mesh('Caliper_%s_%s' % (ax, sd), cal if up else mirror_z(cal), cmats)
        upr = (*B.upright(ax, .006), None)
        lnk = B.links(ax, hub_centre(ax))
        hx, hy, hz = hub_centre(ax)
        for sd in 'RL':
            c = ax + sd
            sg = 1 if sd == 'R' else -1
            hub = empty('P992_Hub_' + c, ctx.root, (sg * hx, hy, hz), (0, -sg * a['camber'], 0), .2)
            hub.rotation_mode = 'XYZ'
            spin = empty('P992_Spin_' + c, hub, (0, 0, 0), size=.12)
            yaw = 0 if sd == 'R' else math.pi
            ry = (0, 0, yaw)
            obj('P992_Wheels_Tyre_' + c, tyre, spin, rot=ry)
            T.contact_modifier(out['P992_Wheels_Tyre_' + c], ctx.root)
            sa = math.radians(90 - a['spoke'])
            obj('P992_Wheels_Rim_' + c, rim, spin, (sg * ts['xl'], 0, 0), (sa, 0, yaw))
            obj('P992_Wheels_Nut_' + c, nut, spin, (sg * (ts['xl'] + sp['ring'] * .001 - .001), 0, 0), ry)
            va = sa + 2 * math.pi / 7 * a['valve']
            rv, xv = .8955 * sp['R'], ts['xl'] - .046
            obj('P992_Wheels_Valve_' + c, valve, spin, (sg * xv, sg * rv * math.cos(va), rv * math.sin(va)), ry)
            obj('P992_Wheels_Disc_' + c, disc, spin, (sg * a['xd'], 0, 0), ry)
            obj('P992_Wheels_Bell_' + c, bell, spin, (sg * a['xd'], 0, 0), ry)
            # the yaw sends (y, z) to (-y, z): pi - angle keeps the caliper on the same side of the axle
            ang = a['cal'] if sd == 'R' else math.pi - a['cal']
            obj('P992_Wheels_Caliper_' + c, cals[sd], hub, (sg * a['xd'], 0, 0), (ang, 0, yaw))
            obj('P992_Wheels_Upright_' + c, mesh('Upright_' + c, upr if sd == 'R' else mirror_x(upr), ['BoltMetal']), hub, (sg * a['xd'], 0, 0))
            obj('P992_Wheels_Links_' + c, mesh('Links_' + c, lnk if sd == 'R' else mirror_x(lnk), ['UnderbodyBlack', 'BoltMetal', 'Rubber']), ctx.root)
    return out
