"""Gold frame: the Porsche in a real photographed street, replaced by 3D step by step.

Tools/bl heavy Benchmarks/gold/scene.py -- --stage 1 --out /path/out.png [--size 1280] [--spp 128] [--pano 4k] [--blur] [--denoise]
Stages: 0 photograph only; 1 car on the photographed road (photo projected on the ground as measured albedo);
2+ see STAGES below. All measured values of the photograph are in PHOTO.
"""
import math, os, sys, bpy
from mathutils import Vector, Matrix

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
CACHE = os.path.join(ROOT, "cache", "gold")

# Measured from the panorama (Benchmarks/gold/measure.py): lens height, road heading, irradiance on a level plane (linear Rec.709).
PHOTO = dict(id="wide_street_01", height=1.72, yaw=-43.0, E=(8.819, 7.962, 7.301), sun_yaw=36.08, sun_elev=52.95)
CAM = dict(back=6.2, focal=35.0, sensor=36.0, target=(0.0, 2.0, 0.85), fstop=8.0)   # shared rear chase preset; height comes from the photograph


def arg(name, default=None, flag=False):
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if flag:
        return ("--" + name) in a
    return type(default)(a[a.index("--" + name) + 1]) if ("--" + name) in a else default


def nodes(tree):
    for n in list(tree.nodes):
        tree.nodes.remove(n)
    def N(kind, **kw):
        n = tree.nodes.new(kind)
        for k, v in kw.items():
            if k.startswith("i_"):
                n.inputs[k[2:].replace("_", " ")].default_value = v
            else:
                setattr(n, k, v)
        return n
    return N, tree.links.new


def pano_image(res):
    p = os.path.join(CACHE, "hdris", f"{PHOTO['id']}_{res}.hdr")
    im = bpy.data.images.load(p, check_existing=True); im.colorspace_settings.name = "Linear Rec.709"
    return im


def phi():
    return -math.radians(PHOTO["yaw"] + 90.0)


def world(sc, res):
    w = bpy.data.worlds.new("GoldPhoto"); sc.world = w; w.use_nodes = True
    N, L = nodes(w.node_tree)
    tc = N("ShaderNodeTexCoord"); rot = N("ShaderNodeVectorRotate", rotation_type="Z_AXIS"); rot.inputs["Angle"].default_value = phi()
    env = N("ShaderNodeTexEnvironment", image=pano_image(res), interpolation="Cubic")
    bg = N("ShaderNodeBackground"); out = N("ShaderNodeOutputWorld")
    L(tc.outputs["Generated"], rot.inputs["Vector"]); L(rot.outputs["Vector"], env.inputs["Vector"]); L(env.outputs["Color"], bg.inputs["Color"]); L(bg.outputs[0], out.inputs["Surface"])
    return w


def photo_lookup(N, L, res):
    """Colour of the photograph seen from the lens position towards the shaded point (projection of the panorama onto geometry)."""
    geo = N("ShaderNodeNewGeometry"); sub = N("ShaderNodeVectorMath", operation="SUBTRACT"); sub.inputs[1].default_value = (0, 0, PHOTO["height"])
    rot = N("ShaderNodeVectorRotate", rotation_type="Z_AXIS"); rot.inputs["Angle"].default_value = phi()
    env = N("ShaderNodeTexEnvironment", image=pano_image(res), interpolation="Cubic")
    L(geo.outputs["Position"], sub.inputs[0]); L(sub.outputs[0], rot.inputs["Vector"]); L(rot.outputs["Vector"], env.inputs["Vector"])
    return geo, env


def photo_ground(res, car_y, r0=30.0, r1=48.0):
    """Level disc that carries the photographed road as albedo = pi * radiance / irradiance, so the unshadowed render equals the photograph
    and the car's shadow and bounce are computed with the photograph's own light. Fades to the plain photograph between r0 and r1 metres."""
    m = bpy.data.materials.new("GoldPhotoGround"); m.use_nodes = True
    N, L = nodes(m.node_tree)
    geo, env = photo_lookup(N, L, res)
    k = N("ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY"); k.inputs["Factor"].default_value = 1.0
    k.inputs["B"].default_value = tuple(math.pi / e for e in PHOTO["E"]) + (1.0,)
    L(env.outputs["Color"], k.inputs["A"])
    d = N("ShaderNodeBsdfDiffuse"); L(k.outputs["Result"], d.inputs["Color"])
    dist = N("ShaderNodeVectorMath", operation="DISTANCE"); dist.inputs[1].default_value = (0, car_y, 0); L(geo.outputs["Position"], dist.inputs[0])
    ramp = N("ShaderNodeMapRange", interpolation_type="SMOOTHSTEP"); ramp.inputs["From Min"].default_value = r0; ramp.inputs["From Max"].default_value = r1
    L(dist.outputs["Value"], ramp.inputs["Value"])
    tr = N("ShaderNodeBsdfTransparent"); mix = N("ShaderNodeMixShader"); out = N("ShaderNodeOutputMaterial")
    L(ramp.outputs["Result"], mix.inputs["Fac"]); L(d.outputs[0], mix.inputs[1]); L(tr.outputs[0], mix.inputs[2]); L(mix.outputs[0], out.inputs["Surface"])
    me = bpy.data.meshes.new("GoldPhotoGround"); n = 96
    vs = [(0, car_y, 0)] + [(r1 * math.sin(2 * math.pi * i / n), car_y + r1 * math.cos(2 * math.pi * i / n), 0) for i in range(n)]
    me.from_pydata(vs, [], [(0, 1 + (i + 1) % n, 1 + i) for i in range(n)]); me.materials.append(m)
    o = bpy.data.objects.new("GoldPhotoGround", me); bpy.context.scene.collection.objects.link(o)
    return o


def car(sc, car_y):
    with bpy.data.libraries.load(os.path.join(CACHE, "car.blend")) as (src, dst):
        dst.collections = ["P992"]
    col = dst.collections[0]; sc.collection.children.link(col)
    for o in col.all_objects:
        if o.parent is None:
            o.location.y += car_y
    return col


def camera(sc, car_y):
    cd = bpy.data.cameras.new("GoldCam"); cd.lens, cd.sensor_width = CAM["focal"], CAM["sensor"]; cd.clip_start, cd.clip_end = 0.1, 5000
    o = bpy.data.objects.new("GoldCam", cd); sc.collection.objects.link(o); sc.camera = o
    o.location = (0, car_y - CAM["back"], PHOTO["height"])
    t = Vector((CAM["target"][0], car_y + CAM["target"][1], CAM["target"][2]))
    o.rotation_euler = (t - o.location).to_track_quat("-Z", "Y").to_euler()
    cd.dof.use_dof, cd.dof.focus_distance, cd.dof.aperture_fstop = True, CAM["back"], CAM["fstop"]
    return o


def render_settings(sc, size, spp, denoise):
    sc.render.engine = "CYCLES"; c = sc.cycles
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = size, round(size * 1664 / 2560), 100
    c.samples, c.use_adaptive_sampling, c.use_denoising = spp, False, denoise
    c.max_bounces, c.diffuse_bounces, c.glossy_bounces, c.transmission_bounces, c.transparent_max_bounces = 12, 4, 6, 8, 32
    c.caustics_reflective = c.caustics_refractive = False; c.sample_clamp_indirect = 10.0; c.sample_clamp_direct = 0.0
    c.pixel_filter_type, c.filter_width = "BLACKMAN_HARRIS", 1.5
    sc.render.film_transparent = False
    sc.view_settings.view_transform, sc.view_settings.look, sc.view_settings.exposure = "AgX", arg("look", "AgX - Base Contrast"), arg("ev", 1.0)
    sc.render.image_settings.file_format, sc.render.image_settings.color_depth = "PNG", "16"
    sc.render.threads_mode = "AUTO"; sc.render.use_persistent_data = False


def main():
    stage, out = arg("stage", 1), arg("out", "/tmp/gold.png")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene if bpy.context.scene else bpy.data.scenes.new("Gold")
    res = arg("pano", "4k"); car_y = CAM["back"]            # the lens stands where the photographer's lens stood
    if arg("photo", ""):                                     # stage 0 only: another panorama through the same camera and view transform (blind sheet)
        PHOTO["id"], PHOTO["yaw"] = arg("photo", ""), arg("yaw", 0.0)
    world(sc, res); cam = camera(sc, car_y)
    if arg("photo", ""):
        cam.rotation_euler = (math.radians(90 + arg("pitch", -6.0)), 0, 0)
    if stage >= 1:
        car(sc, car_y); photo_ground(res, car_y)
        fix = arg("carfix", "paint,noblade,trim,floor")
        if fix != "none":
            import carfix; carfix.apply(fix, car_y)
    if stage >= 2:
        import replace3d
        replace3d.build(sc, stage, car_y, res)
    render_settings(sc, arg("size", 1280), arg("spp", 128), arg("denoise", flag=True))
    if arg("blur", flag=True):
        # True shutter blur: car and camera travel together at --kmh; 1/100 s shutter at 30 pictures a second, centred on the frame.
        step = arg("kmh", 100.0) / 3.6 / 30.0
        for o in [o for o in bpy.data.objects if o.parent is None and (o.name.startswith("P992") or o.name in ("GoldCam", "GoldFloor"))]:
            y = o.location.y
            for f, dy in ((0, -step), (1, 0.0), (2, step)):
                o.location.y = y + dy; o.keyframe_insert("location", frame=f)
            for fc in o.animation_data.action.fcurves if hasattr(o.animation_data.action, "fcurves") else []:
                for k in fc.keyframe_points:
                    k.interpolation = "LINEAR"
        sc.frame_set(1); sc.render.use_motion_blur = True; sc.render.motion_blur_shutter = 0.3; sc.render.motion_blur_position = "CENTER"
    crop = arg("crop", "")
    if crop:                                    # x0,x1,y0,y1 as fractions from the top left
        x0, x1, y0, y1 = [float(v) for v in crop.split(",")]
        sc.render.use_border = sc.render.use_crop_to_border = True
        sc.render.border_min_x, sc.render.border_max_x, sc.render.border_min_y, sc.render.border_max_y = x0, x1, 1 - y1, 1 - y0
    sc.render.filepath = out
    import time; t = time.time(); bpy.ops.render.render(write_still=True)
    print("GOLD stage", stage, "render", round(time.time() - t), "s ->", out)


main()
