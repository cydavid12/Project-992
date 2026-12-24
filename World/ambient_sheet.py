"""Test street for World/ambient*.py: the same set by day and by night, with the finished car.
    Tools/bl light World/ambient_sheet.py -- OUT_DIR day|night|snow view[:second][,view...] WIDTH SAMPLES [THREADS] [off]
views: see VIEWS. P992_CAR_CACHE may name a .blend with the finished car. "off" renders without the effects."""
import math, os, resource, sys, time
import numpy as np, bpy
from mathutils import Vector
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path[:0] = [HERE] + [os.path.join(ROOT, d) for d in ("Effects", "Vehicle", "Motion")]
import ambient, road, road_build, buildings as B, sky_blender, sky                                       # noqa: E402
from ambient_core import Track, Wind                                                                    # noqa: E402
out, mode, views, width, spp, *more = sys.argv[sys.argv.index("--") + 1:]; night, snow = mode == "night", mode == "snow"; threads = int(more[0]) if more else 1; plain_ = "off" in more
T0, V = 20., 13.                                                    # the car passes y = 100 at second T0
VIEWS = dict(chase=((1.75, None, 1.75), (1.75, None, 1.0), 48), wake=((-2.6, 88, .9), (2.6, 103, .7), 42), front=((-2.2, 122, 1.1), (3.4, 96, 2.0), 40), shops=((-4.5, 96, 1.7), (9, 108, 3.2), 50), laundry=((0, 118, 1.7), (9, 132, 8), 45), birds=((3.0, 85.5, .55), (6.9, 91.2, .15), 40),
             road=((-1.2, 60, 1.5), (.2, 70, 0), 55), cover=((.6, 66.2, 1.1), (1.2, 68.2, 0), 50), high=((-7, 70, 9), (6, 120, 3), 50), facade=((-6, 60, 1.7), (9, 84, 9), 50), lamp=((3, 88, 2.4), (6.6, 100, 6.0), 30), puddle=((-1.6, 97.5, .75), (2.4, 101.6, .2), 48))
bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; col = bpy.data.collections.new("Set"); sc.collection.children.link(col); g = np.random.default_rng(3)
surf = road.Surface(road.Segment(dict(id="street", control_points=[[0, y, 0] for y in range(-40, 401, 40)], lanes=[dict(id="L", width=3.4, dir=-1), dict(id="R", width=3.4, dir=1)], ego_lane="R", surface="asphalt_worn", marking_style="us", edges=dict(left=dict(kerb="barrier", path=3.4, gutter=.3), right=dict(kerb="barrier", path=3.4, gutter=.3)))))
road_build.build_road(surf, "draft", collection=col, state="snow" if snow else "dry"); S = lambda y: y + 40.
if night: road_build.set_state(wet=.85)
front = 7.55; kit = B.Kit("street", seed=1912, route=[[0, y, 0] for y in range(0, 300, 20)])
for sd, x in (("right", front), ("left", -front)): kit.street([(x, 20, .15), (x, 260, .15)], side=sd, styles={"tenement": 3, "prewar": 1, "rowhouse": 1}, floors=(4, 6), ground="shop")
if not snow: kit.build(col); B.set_env(hour=21.2 if night else 15., wet=.5 if night else 0, grime=.6)
car = None; c = os.environ.get("P992_CAR_CACHE")
if any(v.split(":")[0] in ("chase", "wake", "front", "puddle", "birds") for v in views.split(",")):
    if c:
        with bpy.data.libraries.load(c) as (a, b): b.collections = ["P992"]
        sc.collection.children.link(b.collections[0])
    else: import common; common.build_car("draft")
    car = bpy.data.objects["P992_Body"]; bpy.context.view_layer.update()
n = 900; y = 100 + V * (np.arange(n) / 15 - T0); tr = Track(np.stack([0 * y + 1.7, y, 0 * y], 1), np.full(n, V), step=(0, V * 60, 0)); eye = Track(tr.p + [0, -6.2, 1.5], tr.v, step=tr.step)
slug, when, wx = ("new-york", "2026-10-22T21:12", "clear") if night else ("swiss-alps", "2027-01-20T10:30", "clear") if snow else ("new-york", "2026-10-22T15:40", "clear")
st = sky.sky_state(slug, when, wx, north_deg=205.); r = sky_blender.apply(sc, st, width=2048); wind = Wind(speed=6. if not night else 3., heading=1.15, loop=60); key = st["sun"]["dir"]
A = ambient.Ambient(col, wind=wind, sun=key if key[2] > .03 else (0, 0, 1), track=tr, eye=eye, surf=surf, gain=1. if night else .06); on = not plain_; lanes = (-1.7, 1.7); R, Lf = -math.pi / 2, math.pi / 2
if on:
    A.add("skids", surf=surf, s0=S(20), s1=S(220), lanes=lanes, per_km=30); A.add("oil", surf=surf, s0=S(20), s1=S(220), lanes=lanes, stops=[S(76)]); A.add("seams", surf=surf, s0=S(20), s1=S(220), u0=-3.3, u1=3.3); A.add("covers", surf=surf, rows=[(S(68.2), 1.2), (S(72), -1.4), (S(104), .7), (S(141), 1.9)])
    A.add("cables", spans=[((-7, 96, 7.5), (7, 118, 7.8)), ((7, 60, 7.2), (7, 100, 7.4)), ((7, 100, 7.4), (7, 140, 7.2))])
if on and not snow:
    k = np.stack([g.uniform(.1, 3.5, 900), g.uniform(86, 128, 900), np.zeros(900) + .003], 1); k = k[(g.random(900) < .25) | (k[:, 0] > 2.8)]; A.add("leaves", at=k, kinds=("leaf", "leaf", "long")); A.add("leaves", at=[[2.9, 98, 0], [3.1, 104, 0], [2.6, 109, 0], [3.2, 91, 0]], kinds=("paper", "cup"), tint="litter", seed=4)
    A.add("kerb_leaves", surf=surf, s0=S(40), s1=S(160), u=3.62); A.add("awnings", rows=[[front - .05, 108.5, 3.45, R, 4.2], [front - .05, 88, 3.45, R, 3.6]]); A.add("hanging_signs", rows=[[front - .05, 103, 3.9, R], [front - .05, 116, 3.9, R]])
    A.add("flags", at=[[6.4, 121, .15]], height=7.5); A.add("laundry", lines=[((front - .5, 124, 8.2), (front - .5, 130.5, 8.3)), ((front - .5, 131, 11.3), (front - .5, 138, 11.2))]); A.add("pigeons", areas=[[5.9, 91, .15, 1.2]], per=11)
    A.add("puddles", rows=[[2.5, 101.5, 0, 1.6, .75, 0], [-1.6, 108, 0, 1.2, .6, .2]]); A.add("steam", at=[[-1.4, 131, .02]]); A.add("falling", trees=[[5.2, 112, .15, 2.6, 7.]]); A.add("shutters", rows=[[front - .06, 98, .2, R, 3., 2.8, 15, -1]])
if night and on:
    face = B.face(front, 80, 0, 80); W = ambient.importlib.import_module("ambient_city").panes((front, 84, 0), R, 26, 16, base=5.4, dz=3.3); A.add("windows", rows=W, busy=.25); A.add("television", rows=ambient.importlib.import_module("ambient_city").panes((front, 104, 0), R, 12, 16, base=5.4, dz=3.3, keep=.4, seed=2))
    A.add("signals", rows=[[4.2, 113, .15, 0, 0.], [-4.2, 113, .15, 0, 0.]], cycle=(8, 3, 19)); A.add("sirens", at=(-6, 150, 2.4), window=None); A.add("masts", rows=[[-6, 190, 24, 0]]); A.add("insects", lamps=[[6.6, 100, 6.]]); A.add("lifts", rows=[[-front + .1, 150, 1, Lf, 1.6, 15]]); A.add("reflectors", rows=ambient.importlib.import_module("ambient_road").Reflectors.along(surf, S(60), S(200), -3.45, 8., .02))
    l = bpy.data.lights.new("Lamp", "SPOT"); l.energy, l.color, l.spot_size, l.shadow_soft_size = 900, (1, .72, .42), 2.4, .15; o = bpy.data.objects.new("Lamp", l); o.location = (6.6, 100, 6.1); col.objects.link(o); m = bpy.data.materials.new("LampGlass"); m.use_nodes = True; m.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 30; m.node_tree.nodes["Principled BSDF"].inputs["Emission Color"].default_value = (1, .72, .42, 1); bpy.ops.mesh.primitive_uv_sphere_add(radius=.13, location=(6.6, 100, 6.25)); bpy.context.object.data.materials.append(m)
if snow and on: A.add("snakes", surf=surf, s0=S(0), s1=S(300)); A.add("tree_snow", rows=[[5.5, 108, 0, 7, 19.]]); A.add("chimney", at=[[9, 116, 7]]); A.add("breath", at=[[5.2, 101, 1.6]]); A.add("crystals")
sky_blender.apply_haze(A.solids())
import camera_look
cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam")); sc.collection.objects.link(cam); sc.camera = cam; look = camera_look.CameraLook(sc, cam, focus=6.) if on else None
x = sc.render; x.engine, x.resolution_x, x.resolution_y, x.use_motion_blur, x.motion_blur_shutter, x.motion_blur_position = "CYCLES", int(width), round(int(width) * .65), True, 1., "CENTER"; q = sc.cycles; q.samples, q.use_denoising, q.adaptive_threshold, q.volume_bounces, q.transparent_max_bounces = int(spp), True, .03, 2, 24
x.threads_mode, x.threads = "FIXED", threads; sc.view_settings.view_transform, sc.view_settings.look = "AgX", "AgX - Medium High Contrast"; x.image_settings.file_format = "PNG"; os.makedirs(out, exist_ok=True)
for v in views.split(","):
    v, *sec = v.split(":"); t = float(sec[0]) if sec else T0; f = round(t * 30); p, a, fov = VIEWS[v]; cy = 100 + V * (f / 30 - T0); p = [p[0], cy - 6.2 if p[1] is None else p[1], p[2]]; a = [a[0], cy + 4 if a[1] is None else a[1], a[2]]; cam.location = p; cam.rotation_euler = (Vector(a) - Vector(p)).to_track_quat("-Z", "Y").to_euler(); cam.data.angle = math.radians(fov)
    if car:
        for d in (-1, 0, 1): car.location = tr.at(np.array(f / 30 + d / 30)); car.keyframe_insert("location", frame=f + 1 + d)
        if v == "chase":
            for d in (-1, 0, 1): cam.location = (p[0], p[1] + d * V / 30, p[2]); cam.keyframe_insert("location", frame=f + 1 + d)
    tt = time.time(); A.set(f); tp = time.time() - tt; sc.frame_set(f + 1)
    if look: look.focus = float((Vector(a) - Vector(p)).length); look.set(f)
    x.filepath = os.path.join(out, f"{mode}_{v}_{f:04d}{'_off' if plain_ else ''}.png"); tt = time.time(); bpy.ops.render.render(write_still=True); print("VIEW", v, f, "pose %.2f s render %.0f s peak %.2f GB" % (tp, time.time() - tt, resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2 ** 20), flush=True)
    if v == "chase": cam.animation_data_clear()
