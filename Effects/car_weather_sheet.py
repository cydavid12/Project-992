"""Preview renders of the weather on the car. Run through Tools/bl:
  Tools/bl heavy Effects/car_weather_sheet.py -- OUT_DIR shot[,shot..] [--car car.blend] [--size 800x520] [--samples 32] [--layers film+beads] [--light day|grey|snow|night] [--vb 2]
A shot is place:clip:frame:view[:speed], for example amalfi:arrival:230:chase or new-york:loop:0:rear34:0."""
import math, os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path[:0] = [HERE, os.path.join(ROOT, "Vehicle")]
import bpy
from mathutils import Vector

HDRI = {"night": ("modern_buildings_night.hdr", .35), "snow": ("snowy_hillside.hdr", .8), "day": ("alps_field.hdr", .8), "grey": ("kloofendal_overcast_puresky.hdr", 1)}
VIEWS = {"chase": ((0, -6.75, 1.38), (0, 8.0, .55), 55), "rear34": ((3.35, -4.35, 1.30), (.05, .15, .58), 42),
         "tail": ((1.5, -2.9, .95), (.35, -.8, .55), 40), "side": ((5.6, .3, .9), (0, .75, .55), 44),
         "glass": ((-.9, 4.2, 1.45), (0, 1.8, 1.02), 30), "close": ((1.05, -2.15, .95), (.55, -.95, .74), 36), "wheel": ((2.7, -1.5, .60), (.8, -.35, .42), 40), "front34": ((-3.0, 6.6, 1.35), (0, 1.9, .6), 40)}


def scene(car, hdr, size, samples):
    import common, render_settings
    if car:
        bpy.ops.wm.open_mainfile(filepath=car)
    else:
        common.clear_scene(); common.build_car("draft", strict=True)
    sc = bpy.context.scene
    render_settings.apply(sc, "draft")
    sc.render.resolution_x, sc.render.resolution_y = size
    sc.cycles.samples, sc.cycles.adaptive_threshold = samples, .03
    sc.render.film_transparent = False
    sc.render.image_settings.file_format = "PNG"
    w = bpy.data.worlds.new("cw"); sc.world = w; w.use_nodes = True
    t = w.node_tree; bg = t.nodes["Background"]
    e = t.nodes.new("ShaderNodeTexEnvironment"); e.image = bpy.data.images.load(hdr[0]); bg.inputs[1].default_value = hdr[1]
    t.links.new(e.outputs[0], bg.inputs[0])
    me = bpy.data.meshes.new("ground"); me.from_pydata([(-60, -60, 0), (60, -60, 0), (60, 120, 0), (-60, 120, 0)], [], [(0, 1, 2, 3)])
    g = bpy.data.objects.new("ground", me); sc.collection.objects.link(g)
    m = bpy.data.materials.new("cw_ground"); m.use_nodes = True; me.materials.append(m)
    cam = bpy.data.objects.new("cw_cam", bpy.data.cameras.new("cw_cam")); sc.collection.objects.link(cam); sc.camera = cam
    return sc, cam


def ground(a):
    """Plain asphalt under the car: tone follows the road state. Only a backdrop for judging the car."""
    from nodes import noise
    m = bpy.data.materials["cw_ground"]; t = m.node_tree; b = t.nodes["Principled BSDF"]
    dry, wet, snow, sand = (.105, .105, .107), (.035, .036, .038), (.70, .73, .77), (.36, .27, .18)
    c = [d * (1 - a.road_wet) + w * a.road_wet for d, w in zip(dry, wet)]
    c = [x * (1 - a.road_snow) + s * a.road_snow for x, s in zip(c, snow)]; k = min(a.road_dust, 1) * .8
    c = [x * (1 - k) + s * k for x, s in zip(c, sand)]
    b.inputs["Base Color"].default_value = (*c, 1); b.inputs["Roughness"].default_value = .85 - .62 * a.road_wet * (1 - a.road_snow)
    if "bump" not in t.nodes:
        tc = t.nodes.new("ShaderNodeTexCoord"); bp = t.nodes.new("ShaderNodeBump"); bp.name = "bump"
        t.links.new((noise(t, tc.outputs["Object"], 90.0, 6, .7)).s, bp.inputs["Height"]); t.links.new(bp.outputs[0], b.inputs["Normal"])
        bp.inputs["Distance"].default_value = .006


def look(cam, view, res):
    p, q, fov = VIEWS[view]
    cam.location = p; cam.data.sensor_fit = "HORIZONTAL"; cam.data.angle = math.radians(fov)
    cam.data.shift_y = .022 if view == "chase" else 0
    cam.rotation_euler = (Vector(q) - Vector(p)).to_track_quat("-Z", "Y").to_euler()


def main():
    import car_weather, car_weather_drive as cd, car_weather_state as cs
    a = sys.argv[sys.argv.index("--") + 1:]
    opt = {a[i][2:]: a[i + 1] for i in range(2, len(a) - 1) if a[i].startswith("--")}
    size = tuple(int(v) for v in opt.get("size", "800x520").split("x"))
    d = os.path.join(ROOT, "cache", "polyhaven", "hdris")
    first = a[1].split(",")[0].split(":")
    air = cs.air(first[0])
    key = opt.get("light") or ("night" if air.night else "snow" if air.road_snow > .3 else "day")
    f = opt.get("hdr") or next((os.path.join(r, n) for r, _, fs in os.walk(d) for n in fs if n == HDRI[key][0]), None)
    if f is None:
        raise SystemExit(f"HDRI {HDRI[key][0]} is not in cache/polyhaven: run Tools/fetch_polyhaven.py or pass --hdr")
    sc, cam = scene(opt.get("car"), (f, float(opt.get("power", HDRI[key][1]))), size, int(opt.get("samples", 32)))
    os.makedirs(a[0], exist_ok=True)
    sc.cycles.volume_bounces = int(opt.get("vb", 0))
    cw, lit = {}, None
    for shot in a[1].split(","):
        q = shot.split(":"); place, clip, frame, view = q[0], q[1], int(q[2]), q[3]
        t0 = time.time()
        loop = cd.Drive.steady(float(q[4])) if len(q) > 4 else cd.Drive.demo()
        drive = loop if clip == "loop" else cd.Drive([loop.speed(cs.JOIN[clip] + i) for i in range(360)], clip=clip, loop=loop)
        w = car_weather.CarWeather(bpy.data.objects["P992_Body"], drive, place, layers=opt["layers"].split("+") if "layers" in opt else car_weather.LAYERS)
        t1 = time.time(); info = w.set(frame); t2 = time.time()
        ground(info["air"]); look(cam, view, size)
        sc.render.filepath = os.path.join(a[0], shot.replace(":", "_") + ".png")
        bpy.ops.render.render(write_still=True)
        import resource
        print(f"SHOT {shot} build {t1 - t0:.1f}s set {t2 - t1:.2f}s render {time.time() - t2:.0f}s peak {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6:.2f} GB", {k: v for k, v in info.items() if k not in ("air", "state")}, flush=True)


if __name__ == "__main__":
    main()
