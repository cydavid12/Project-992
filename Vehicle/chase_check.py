"""Pictures of the finished and the reduced car from the same camera, and checks that everything that moves still works.

    Tools/bl heavy Vehicle/chase_check.py -- car|chase QUALITY OUT_DIR [views day:0,night:45,rain:-30 ...] [--car file.blend] [--spp 64]
    Tools/bl heavy Vehicle/chase_check.py -- rig QUALITY OUT_DIR [--car file.blend]       # wheels, wing, wipers, lamps, weather
    python3 Vehicle/chase_check.py compare OUT_DIR                                        # needs Pillow and numpy: difference pictures, numbers, sheet
"""
import glob, math, os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path[:0] = [HERE, ROOT + "/Effects", ROOT + "/Motion"]


def opt(a, k, d=None):
    return a[a.index(k) + 1] if k in a else d


def load(kind, quality, file=None):
    import bpy, common
    common.clear_scene()
    if kind == "chase":
        import chase
        return chase.build_car(quality)
    if file:                                                # a saved build of the finished car
        with bpy.data.libraries.load(file) as (s, d):
            d.collections, d.materials = ["P992"], list(s.materials)
        bpy.context.scene.collection.children.link(d.collections[0]); bpy.context.view_layer.update(); return None, {}, {}
    return common.build_car(quality, strict=True)


def stage(light, az, dist=6.75, height=1.38):
    """Chase camera on the real focal length, turned `az` degrees round the car; a road and one of three lights."""
    import bpy, lights
    from mathutils import Vector
    sc = bpy.context.scene; ob = bpy.data.objects; col = sc.collection.objects
    for o in [o for o in ob if o.name.startswith("CHK_")]:
        ob.remove(o)
    w = bpy.data.worlds.new("CHK"); sc.world = w; w.use_nodes = True; t = w.node_tree; bg = t.nodes["Background"]
    if light != "night" and light != "rain":
        g = t.nodes.new("ShaderNodeTexCoord"); s = t.nodes.new("ShaderNodeSeparateXYZ"); r = t.nodes.new("ShaderNodeValToRGB"); t.links.new(g.outputs["Generated"], s.inputs[0]); t.links.new(s.outputs[2], r.inputs[0]); t.links.new(r.outputs[0], bg.inputs[0])
        e = r.color_ramp.elements; e[0].position, e[0].color = 0, (.55, .60, .66, 1); e[1].position, e[1].color = .6, (.10, .22, .50, 1); bg.inputs[1].default_value = 1.0
    else:
        bg.inputs[0].default_value = (.010, .013, .022, 1)
    def lamp(n, kind, loc, energy, color=(1, 1, 1), size=1.0, rot=(0, 0, 0), sy=None):
        l = bpy.data.lights.new("CHK_" + n, kind); l.energy, l.color = energy, color
        if kind == "SUN": l.angle = .0093
        else:
            l.size = size
            if sy: l.shape, l.size_y = "RECTANGLE", sy
        o = ob.new("CHK_" + n, l); o.location, o.rotation_euler = loc, rot; col.link(o)
    if light == "day":
        lamp("Sun", "SUN", (0, 0, 9), 3.6, (1, .95, .87), rot=(math.radians(48), 0, math.radians(38)))
    else:
        for i in range(-3, 6):
            lamp(f"L{i}", "AREA", (4.5, i * 7.0, 6.5), 260, (1, .72, .42), .5, sy=1.4); lamp(f"R{i}", "AREA", (-6, i * 7.0 + 3, 5), 150, (.55, .75, 1), .3, (0, math.radians(-50), 0), 3)
    bpy.ops.mesh.primitive_plane_add(size=400); p = bpy.context.object; p.name = "CHK_Road"; m = bpy.data.materials.new("CHK_Road"); m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"); b.inputs["Base Color"].default_value = (.05, .05, .052, 1); b.inputs["Roughness"].default_value = .12 if light == "rain" else .75; p.data.materials.append(m)
    lights.set_state(running=1.0 if light != "day" else .4, brake=1.0 if light == "night" else 0.0)
    cam = ob.new("CHK_Cam", bpy.data.cameras.new("CHK_Cam")); col.link(cam); sc.camera = cam; a = math.radians(az)
    piv = Vector((0, 1.0, 0)); cam.location = piv + Vector(((dist + 1) * math.sin(a), -(dist + 1) * math.cos(a), height)); cam.rotation_euler = (math.radians(88.5), 0, a)
    cam.data.sensor_fit, cam.data.angle, cam.data.shift_y, cam.data.clip_start = "HORIZONTAL", math.radians(55), .022, .05
    r, c = sc.render, sc.cycles; r.engine = "CYCLES"; r.resolution_x, r.resolution_y, r.resolution_percentage = 2560, 1664, 100
    r.use_border = r.use_crop_to_border = True; half = .19 + .16 * abs(math.sin(a)); r.border_min_x, r.border_max_x, r.border_min_y, r.border_max_y = .5 - half, .5 + half, .16, .60
    c.max_bounces, c.diffuse_bounces, c.glossy_bounces, c.transmission_bounces, c.transparent_max_bounces = 8, 3, 4, 6, 32; c.sample_clamp_indirect = 6
    c.use_denoising, c.denoiser, c.use_adaptive_sampling, c.seed = True, "OPENIMAGEDENOISE", False, 5; c.caustics_reflective = c.caustics_refractive = False
    sc.view_settings.view_transform, sc.view_settings.look, sc.view_settings.exposure = "AgX", "AgX - Medium High Contrast", {"day": -.3, "night": 1.2, "rain": 1.2}[light]
    r.image_settings.file_format, r.image_settings.color_mode = "PNG", "RGB"


def drive():
    import numpy as np, car_weather_drive as cd
    return cd.Drive(22 + 6 * np.sin(np.arange(1800) / 1800 * 2 * np.pi), l=np.zeros(1800), r=np.zeros(1800))


def pictures(kind, quality, out, a):
    import bpy
    load(kind, quality, opt(a, "--car")); sc = bpy.context.scene; wet = None
    todo = sorted([v for v in a[3:] if ":" in v and not v.startswith("-")], key=lambda v: v.startswith("rain"))
    for v in todo:
        light, az = v.split(":"); stage(light, float(az)); sc.cycles.samples = int(opt(a, "--spp", 64))
        if light == "rain" and not wet:                    # the film only: beads are strewn at random over the triangles, so they never match one by one
            import car_weather
            wet = car_weather.CarWeather(bpy.data.objects["P992_Body"], drive(), "new-york", layers=("film",)); wet.set(400)
        t = time.time(); sc.render.filepath = f"{out}/{light}_{az}_{kind}.png"; bpy.ops.render.render(write_still=True); print("CHECK", kind, v, round(time.time() - t), "s", flush=True)


def compare(out):
    import numpy as np
    from PIL import Image
    rows = []
    for p in sorted(glob.glob(out + "/*_chase.png")):
        q = p.replace("_chase.png", "_car.png")
        if not os.path.exists(q):
            continue
        a, b = (Image.open(x).convert("RGB") for x in (q, p)); x, y = (np.asarray(i).astype(float) for i in (a, b)); d = np.abs(x - y).max(2)
        # difference after a 3 x 3 mean: what stays is wider than one pixel and not just noise
        k = lambda z: sum(np.roll(np.roll(z, i, 0), j, 1) for i in (-1, 0, 1) for j in (-1, 0, 1)) / 9
        s = np.abs(k(x) - k(y)).max(2); n = os.path.basename(p)[:-10]
        i = np.unravel_index(np.argmax(s[4:-4, 4:-4]), s[4:-4, 4:-4].shape)
        print(f"{n:12s} mean {d.mean():.2f}  99% {np.percentile(d, 99):.0f}  99.9% {np.percentile(d, 99.9):.0f}  max {d.max():.0f} | 3x3: 99.9% {np.percentile(s, 99.9):.0f}  max {s.max():.0f} at x {i[1] + 4} y {i[0] + 4}  over 16: {(s > 16).sum()} px")
        e = Image.fromarray(np.clip(d * 4, 0, 255).astype("uint8")).convert("RGB"); w = Image.new("RGB", (a.width, a.height * 3)); [w.paste(i, (0, j * a.height)) for j, i in enumerate((a, b, e))]; w.save(f"{out}/{n}_trio.png"); rows.append(w)


if __name__ == "__main__":
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    if a[0] == "compare":
        compare(a[1])
    elif a[0] == "rig":
        rig(a[1], a[2], a)
    else:
        os.makedirs(a[2], exist_ok=True); pictures(a[0], a[1], a[2], a)
