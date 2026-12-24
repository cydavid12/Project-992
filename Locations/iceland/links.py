"""Departure and arrival clips: swaps the headland tunnel for the straight link tube that ends in the shared dark section.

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
                tunnels=[dict(id="iceland-" + role, role=role, portal="hood", fans=0, day_boost=.5, lamp_scale=2.6, **ends)])


def _cut(obs, inside):
    """Remove faces of the objects whose centre lies in the region; instances go by their own origin."""
    for o in obs:
        if o is None or o.name not in bpy.data.objects or o.type != "MESH" or o.hide_render:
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
    import road, road_build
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
    _cut([o for o in sc.col.all_objects if o.name.startswith(("P992_Ice_Land", "P992_Ice_Cover", "P992_Ice_Rock", "P992_Ice_Columns", "P992_Ice_Film"))], land_gone)
    surf = road.Surface(road.Segment(spec)); new = road_build.build_road(surf, sc.quality, rng, collection=sc.col, state="damp"); road_build.set_state(wet=.8)
    sc.weather_concrete(new)
    # the other half of the shared dark middle, closed off, so that no daylight ever shows at the join
    if sc.clip == "departure":
        more = _segment("link_in", mouth + d * tube, yaw, 180.0, 126.0); more["id"] += "-beyond"; r2 = (0.0, 70.0); end = mouth + d * (tube + 69)
    else:
        more = _segment("link_out", mouth - d * (tube + 180), yaw, 180.0, 54.0); more["id"] += "-beyond"; r2 = (110.0, 180.0); end = mouth - d * (tube + 69)
    new.update({"beyond_" + k: o for k, o in road_build.build_road(road.Surface(road.Segment(more)), sc.quality, r2, collection=sc.col, state="damp").items()})
    m = bpy.data.materials.new("P992_Ice_Dark"); m.use_nodes = True; m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0, 0, 0, 1)
    me = bpy.data.meshes.new("P992_Ice_Dark"); me.from_pydata([tuple(end + r * a + np.array([0, 0, b])) for a, b in ((-14, -4), (14, -4), (14, 14), (-14, 14))], [], [(0, 1, 2, 3)]); me.materials.append(m)
    sc.col.objects.link(bpy.data.objects.new("P992_Ice_Dark", me)); road_build.set_state(wet=.8)
    if sc.clip == "arrival":      # the tube is straight, so the mouth would shine into the dark join: a veil 6 m inside it clears in the first two seconds
        import air
        v = bpy.data.materials.new("P992_Ice_Veil"); v.use_nodes = True; t = v.node_tree; t.nodes.clear(); N = air.Nodes(t); a = N.new("Value"); a.node.name = "Veil"
        out = t.nodes.new("ShaderNodeOutputMaterial"); t.links.new(N.new("MixShader", 0, i0=a, i1=N.new("BsdfTransparent", 0), i2=N.new("Emission", 0, Color=(0, 0, 0, 1), Strength=0.0)), out.inputs[0])
        q = bpy.data.meshes.new("P992_Ice_Veil"); q.from_pydata([tuple(mouth - d * 6 + r * x + np.array([0, 0, z])) for x, z in ((-9, -2), (9, -2), (9, 11), (-9, 11))], [], [(0, 1, 2, 3)]); q.materials.append(v)
        sc.veil = v; sc.veil_ob = bpy.data.objects.new("P992_Ice_Veil", q); sc.col.objects.link(sc.veil_ob)
    sc.link = new; sc.link_problems = road.validate(surf)
    import sky_blender
    sky_blender.apply_haze([m for o in new.values() if o.type == "MESH" for m in o.data.materials])
