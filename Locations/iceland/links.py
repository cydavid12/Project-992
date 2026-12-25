"""Departure and arrival clips: swaps the headland tunnel for the straight themed link tube (World/tunnel_build.py) that ends in the shared
dark section: basalt first, then the Alps' pale concrete with snow markers (departure) or out of Norway's half (arrival).

Departure: the mouth is the loop's own mouth; behind it the tube runs straight on. Arrival: the tube ends on the loop road at station
ENTER - mouth distance. Only what lies ahead of the camera is ever seen, so land and road that the tube would cross are cut away."""
import math

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

import layout as L


def _segment(role, p0, yaw, length, mouth):
    d = np.array([-math.sin(yaw), math.cos(yaw), 0.0]); q = [0, 20, 40, length / 2 + 5, length - 40, length - 20, length]
    pts = [[round(float(v), 5) for v in p0 + d * k] for k in q]
    ends = dict(s0=mouth, s1=length) if role == "link_out" else dict(s0=0, s1=mouth)
    return dict(L.COMMON, id="iceland-" + role, location="iceland", control_points=pts, lanes=L.LANES, ego_lane="R1", patches={"per_km": 0},
                tunnels=[dict(id="iceland-" + role, role=role, portal="headwall", fans=0, **ends)])


def _cut(obs, inside):
    """Remove faces of the objects whose centre lies in the region; instances go by their own origin."""
    for o in obs:
        if o is None or o.name not in bpy.data.objects or o.type != "MESH" or o.hide_render or o.name.startswith("P992_Ice_Mound"):
            continue
        me, M = o.data, np.array(o.matrix_world); n = len(me.polygons)
        if n == 0:
            continue
        c = np.empty(n * 3, "f"); me.polygons.foreach_get("center", c); c = c.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]
        k = inside(c)
        if not k.any():
            continue
        if k.all():
            o.hide_render = True; continue
        new = me.copy(); bm = bmesh.new(); bm.from_mesh(new); bm.faces.ensure_lookup_table()
        bmesh.ops.delete(bm, geom=[bm.faces[i] for i in np.flatnonzero(k)], context="FACES"); bm.to_mesh(new); bm.free(); o.data = new


def build(sc):
    import basalt, road, road_build, tunnel_build
    meta = sc.info["meta"]; dist = meta["mouth_from_join"][sc.clip]; total = meta["clips"][sc.clip]["distance"]; tube = total - dist
    bpy.context.view_layer.update()
    if sc.clip == "departure":
        yaw = 0.0; mouth = sc.at(dist, 0)[0]; d = np.array([0, 1.0, 0]); start = mouth - d * 60
        spec = _segment("link_out", start, yaw, 60 + tube, 60.0); rng = (60.0, 60 + tube)
    else:
        s = sc.enter_s
        f = sc.line.frame(np.array([s - dist])); yaw = float(np.ravel(f["yaw"])[0]); d = np.array([-math.sin(yaw), math.cos(yaw), 0]); mouth = sc.at(s - dist, 0)[0]
        spec = _segment("link_in", mouth - d * tube, yaw, tube + 60, tube); rng = (0.0, tube)
    r = np.array([d[1], -d[0], 0])

    def local(c):
        q = c - mouth; return q @ d, q @ r
    if sc.clip == "departure":
        road_gone = lambda c: local(c)[0] > 0
        land_gone = lambda c: (local(c)[0] > 9) & (local(c)[0] < tube + 60) & (np.abs(local(c)[1]) < 11)
    else:
        road_gone = lambda c: local(c)[0] < 0
        land_gone = lambda c: (local(c)[0] < -1) & (local(c)[0] > -tube - 60) & (np.abs(local(c)[1]) < 14)
    _cut(list(sc.road_obs.values()), road_gone)
    pre = ("P992_Ice_Land", "P992_Ice_Cover", "P992_Ice_Rock", "P992_Ice_Film", "P992_Ice_Edge", "P992_Ice_Moss", "P992_Ice_Pools") + (() if sc.clip == "departure" else ("P992_Ice_Cut",))
    _cut([o for o in sc.col.all_objects if o.name.startswith(pre)], land_gone)
    if sc.clip == "departure":                                 # the far end of the loop's own tunnel stands where the straight tube runs
        for o in sc.col.all_objects:
            if o.name.startswith("P992_Ice_CutB") and np.linalg.norm(np.array(o.location)[:2]) < 500:
                o.hide_render = True
    else:                                                      # the same rock beside the mouth that the car leaves
        cut = basalt.Cut(sc.col, sc.at, sc.near, sc.enter_s - dist, "P992_Ice_CutC", -1, 37, 34.0, False, sc.cuts[0].rock)
    surf = road.Surface(road.Segment(spec)); new = tunnel_build.build_link(surf, collection=sc.col, quality=sc.quality, s_range=rng, state="damp", light_scale=L.LAMPS); road_build.set_state(wet=.8)
    sc.weather_concrete(new); sc.link = new; sc.link_problems = road.validate(surf)
    import sky_blender
    sky_blender.apply_haze([m for o in new.values() if o.type == "MESH" for m in o.data.materials])
