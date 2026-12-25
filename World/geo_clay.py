"""Plain clay view of a real place from the chase camera: proof of the data, not a finished picture.
    Tools/bl light World/geo_clay.py -- amalfi 420[,600,..] out.png [lane offset right, m] [up]"""
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Vector
from mathutils.geometry import tessellate_polygon

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import geo

SUN = {"amalfi": (55, 215), "tokyo": (50, 150)}     # elevation, compass azimuth: only for readable shading


def mat(name, rgb, rough=0.9):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Roughness"].default_value = rough
    return m


def mesh(name, v, f, m, smooth=False):
    me = bpy.data.meshes.new(name)
    v, f = np.asarray(v, np.float32), np.asarray(f, np.int32)
    n = f.shape[1]
    me.vertices.add(len(v)); me.vertices.foreach_set("co", v.ravel())
    me.loops.add(f.size); me.loops.foreach_set("vertex_index", f.ravel())
    me.polygons.add(len(f)); me.polygons.foreach_set("loop_start", np.arange(len(f)) * n)
    me.polygons.foreach_set("use_smooth", np.full(len(f), smooth))
    me.update(calc_edges=True)
    o = bpy.data.objects.new(name, me)
    me.materials.append(m)
    bpy.context.scene.collection.objects.link(o)
    return o


def grid(name, g, m, hole=None, smooth=True, drop=0.0):
    ny, nx = g["z"].shape
    X, Y = np.meshgrid(g["x0"] + g["step"] * np.arange(nx), g["y0"] + g["step"] * np.arange(ny))
    i = np.arange((ny - 1) * nx).reshape(ny - 1, nx)[:, :-1].ravel()
    f = np.c_[i, i + 1, i + nx + 1, i + nx]
    if hole:
        cx, cy = X.ravel()[i] + g["step"] / 2, Y.ravel()[i] + g["step"] / 2
        f = f[~((cx > hole[0]) & (cx < hole[2]) & (cy > hole[1]) & (cy < hole[3]))]
    return mesh(name, np.c_[X.ravel(), Y.ravel(), g["z"].ravel() - drop], f, m, smooth)


def prisms(place, bs, m, near):
    V, F, n = [], [], 0
    for b in bs:
        z0, z1 = place.tops(b)
        rs = [np.array(r)[:-1] for r in b["rings"]]
        if not b.get("min_height"):
            z0 = min(z0, geo._sample(near, rs[0]).min() - 1)      # follow the ground where it was cut for the road
        for r in rs:
            k = len(r)
            V.append(np.c_[np.r_[r, r], np.r_[np.full(k, z0), np.full(k, z1)]])
            i = np.arange(k); j = (i + 1) % k
            F += [np.c_[i, j, j + k] + n, np.c_[i, j + k, i + k] + n]
            n += 2 * k
        flat = [[Vector((*p, 0)) for p in r] for r in rs]
        t = np.array(tessellate_polygon(flat), int).reshape(-1, 3)
        if len(t):
            allp = np.concatenate(rs)
            V.append(np.c_[allp, np.full(len(allp), z1)]); F.append(t + n); n += len(allp)
    if V:
        mesh("blocks", np.concatenate(V), np.concatenate(F), m)


def ribbon(place, m, half, zoff=0.06):
    s = np.arange(0, place.length, 2.0)
    L, R = (np.array([place.at(x, u)[0] for x in s]) for u in (-half, half))
    v = np.concatenate([L, R]); v[:, 2] += zoff
    i = np.arange(len(s) - 1); k = len(s)
    mesh("drive", v, np.c_[i, i + k, i + k + 1, i + 1], m)


def main(slug, s, out, u=None, up=0.0):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    p = geo.Place(slug)
    ground, wall, road, water, car, green, white = (mat(*a) for a in (("ground", (.23, .25, .18)), ("wall", (.62, .55, .47)), ("road", (.13, .13, .14)), ("water", (.05, .17, .24), .35), ("car", (.5, .55, .6), .4), ("green", (.2, .3, .14)), ("white", (.8, .8, .78))))
    half = p.extra.get("half_width", 3.4)
    near = p.benched(half + max(4.5, 1.5 * p.terrain[0]["step"]), 12.0)
    if any(k.startswith('tran') for k in p.meshes):
        d, _ = p.distance(np.stack(np.meshgrid(near['x0'] + near['step'] * np.arange(near['z'].shape[1]), near['y0'] + near['step'] * np.arange(near['z'].shape[0])), -1))
        near['z'] = near['z'] - 0.8 * (d < 380)      # the road and pavement models lie on top
    ny, nx = near["z"].shape
    if p.extra.get("sea_level") is not None:
        for g in (near, *p.terrain[1:]):
            g["z"] = np.where(g["z"] < 0.4, -4, g["z"])
        lv = p.extra["sea_level"]
        q = 40000
        mesh("sea", [(-q, -q, lv), (q, -q, lv), (q, q, lv), (-q, q, lv)], [(0, 1, 2, 3)], water)
    grid("near", near, ground)
    prev = near
    for i, g in enumerate(p.terrain[1:]):
        a, b = prev["z"].shape
        e = g["step"]
        grid(f"far{i}", g, ground, (prev["x0"] + e, prev["y0"] + e, prev["x0"] + prev["step"] * (b - 1) - e, prev["y0"] + prev["step"] * (a - 1) - e), drop=e * 0.05)
        prev = g
    for a in p.water:
        r = np.array(a["rings"][0])[:-1]
        z = a.get("level", float(np.median(p.height(r))))
        t = np.array(tessellate_polygon([[Vector((*q, 0)) for q in r]]), int).reshape(-1, 3)
        if len(t):
            mesh("water", np.c_[r, np.full(len(r), z + 0.15)], t, water)
    seen = lambda b: b["height"] > 90 or p.distance(np.array(b["rings"][0][:1]))[0][0] < 1500
    prisms(p, [b for b in p.buildings if b.get("rings") and not b.get("mesh") and not b.get("has_parts") and seen(b)], wall, near)
    V, F, n = [], [], 0
    for b in p.buildings:
        if b.get("mesh"):
            v, f, _ = p.mesh(b["mesh"]); V.append(v); F.append(f + n); n += len(v)
    if V:
        mesh("models", np.concatenate(V), np.concatenate(F), wall)
    for k in p.meshes:
        if k[0] == "b" and k[1:].isdigit():
            continue
        v, f, _ = p.mesh(k)
        mesh(k, v + (0, 0, 0.03), f, road if k.startswith("tran_TrafficArea_10") else white if k.startswith("frn_CityFurniture_1") else green if k.startswith("veg") else wall if k[:4] in ("frn_", "brid") else ground)
    if not any(k.startswith("tran") for k in p.meshes):
        ribbon(p, road, half)
    u = p.extra.get("lane_offset", 1.6) if u is None else u
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    sc.collection.objects.link(cam); sc.camera = cam
    cam.data.angle, cam.data.shift_y, cam.data.clip_end = math.radians(55), 0.022, 60000
    el, az = SUN.get(slug.split(':')[0], (40, 200))
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN")); sc.collection.objects.link(sun)
    sun.data.energy, sun.data.angle = 2.6, 0.03
    d = Vector((math.sin(math.radians(az)) * math.cos(math.radians(el)), math.cos(math.radians(az)) * math.cos(math.radians(el)), math.sin(math.radians(el))))
    sun.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
    w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value, w.node_tree.nodes["Background"].inputs[1].default_value = (.62, .74, .9, 1), .45
    sc.render.engine = "CYCLES"
    sc.render.use_persistent_data = True
    sc.cycles.samples, sc.cycles.use_denoising, sc.cycles.max_bounces = 16, True, 3
    sc.view_settings.view_transform = "Standard"
    sc.render.resolution_x, sc.render.resolution_y = 832, 541
    for k, x in enumerate(s):
        shot(p, x, u, up, cam, car, out if len(s) == 1 else out.replace(".png", f"_{int(x)}.png"))


def shot(p, s, u, up, cam, car, out):
    for o in [o for o in bpy.data.objects if o.name.startswith("car")]:
        bpy.data.objects.remove(o)
    o, yaw = p.at(s, u)
    for x0, x1, y0, y1, z0, z1 in ((-.95, .95, -1.06, 3.51, .2, .8), (-.62, .62, -.1, 2.0, .8, 1.29), (-.9, .9, -1.0, -.75, 1.15, 1.2)):   # size of the real car
        c = [(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]
        q = [(o[0] + math.cos(yaw) * x - math.sin(yaw) * y, o[1] + math.sin(yaw) * x + math.cos(yaw) * y, o[2] + z + .06) for x, y, z in c]
        mesh("car", q, [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)], car)
    b = 6.75
    cam.location = (o[0] + math.sin(yaw) * b, o[1] - math.cos(yaw) * b, o[2] + 1.38 + up)
    cam.rotation_euler = (math.pi / 2, 0, yaw)
    bpy.context.scene.render.filepath = os.path.abspath(out)
    bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    a = sys.argv[sys.argv.index("--") + 1:]
    main(a[0], [float(x) for x in a[1].split(",")], a[2], float(a[3]) if len(a) > 3 else None, float(a[4]) if len(a) > 4 else 0.0)
