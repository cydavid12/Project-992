"""See an event in place, through the real chase camera, at final pixel scale (2560 px frame).
  P992_CAR_CACHE=car.blend Tools/bl light World/heroes_place.py -- SHOT OUT_DIR [--t a,b,c] [--spp 24] [--crop W,H] [--wide 960] [--scale .5] [--seed N] [--tag x] [--blend f.blend]
  python3 World/heroes_place.py sheet OUT.jpg DIR SHOT[:label] ...
Stages: 'avenue' (building library, wet road, car), 'skyline', and the finished scenes of Locations/ (dubai, swiss-alps, norway)."""
import sys, os, json, math, time

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
for d in ("Motion", "Effects", "Vehicle", "World"):
    sys.path.insert(0, os.path.join(ROOT, d))
NIGHT, DUSK = ("2026-10-24T21:40", "clear", 21.6), ("2026-10-24T18:22", "clear", 18.6)
SHOTS = dict(
    acrobat_night=dict(stage="avenue", when=NIGHT, event="acrobat", z=22, start=-62, params=dict(width=26, length=120, line=15, low=-16.8, launch="L", land="R", high=-8.8), behind=56, v=10.3, crop=(560, 620), look=(0, 0, 1.0),
                       times=(1.0, 1.7, 2.6, 3.4, 4.6, 5.6, 6.6, 8.3, 10.2, 12.2, 13.0, 14.0)),
    acrobat_dusk=dict(like="acrobat_night", when=DUSK),
    partner=dict(stage="avenue", when=NIGHT, event="glide_partner", z=12.5, start=0, params=dict(length=96, speed=13, glide=8.5, sway=8.5, rim=.5), behind=26, v=12.2, crop=(460, 380), times=(1.0, 2.6, 4.2, 5.8, 7.2, 8.2)),
    partner_dusk=dict(like="partner", when=DUSK),
    watcher=dict(stage="avenue", when=NIGHT, event="ledge_watcher", ledge=True, params=dict(), behind=42, v=1.2, crop=(330, 360), times=(1.6, 2.4, 3.2, 5.0, 7.5, 10.0, 12.0, 13.8, 14.8), look=(0, 0, .1)),
    watcher_dusk=dict(like="watcher", when=DUSK),
    holo=dict(stage="avenue", city="tokyo", when=NIGHT, event="holo_fish", z=10.5, start=0, params=dict(size=13, length=85, speed=8), behind=50, v=8, crop=(1180, 760), n=5),
    colossus=dict(stage="skyline", when=("2026-10-24T18:50", "thunderstorm", 21.0), ev=.9, event="skyline_colossus", params=dict(height=290, walk=4.5), crop=(1500, 900), look=(0, 0, 0), times=(2.0, 5.5, 8.0, 10.0, 12.5, 15.0)),
    falcon=dict(stage="dubai", f0=1000, event="falcon", place=(10.0, -1.6, 1.1), params=dict(pace="ego"), crop=(560, 440), times=(.7, 1.6, 2.3, 2.8, 3.4, 4.2, 5.2, 6.0)),
    dragon=dict(stage="swiss-alps", f0=800, fa=950, event="dragon", place=(235, 0, 50), turn=68, params=dict(length=210, speed=21), crop=(900, 560), n=6),
    glider=dict(stage="swiss-alps", f0=800, fa=950, event="giant_glider", place=(320, 0, 72), turn=70, params=dict(length=240, speed=24), crop=(900, 560), n=6),
    rock=dict(stage="swiss-alps", f0=820, fa=950, event="rock_giant", place=(165, 42, 0), turn=165, ground=True, params=dict(duration=9, snow=.9), crop=(640, 560), n=5),
)


def shot(name):
    s = dict(SHOTS[name])
    return {**shot(s["like"]), **s} if "like" in s else s


def sheet(out, d, rows):
    from PIL import Image, ImageDraw
    W, strips = 2000, []
    for r in rows:
        name, _, label = r.partition(":")
        m = json.load(open(os.path.join(d, name + ".json"))); ims = [Image.open(os.path.join(d, c["file"])).convert("RGB") for c in m["crops"]]
        ar = sum(i.width / i.height for i in ims); h = int(min((W - 3 * (len(ims) - 1)) / ar, 300)); st = Image.new("RGB", (W, h + 16), (16, 16, 16)); x = 0; dr = ImageDraw.Draw(st)
        for i, c in zip(ims, m["crops"]):
            q = i.resize((int(i.width / i.height * h), h), Image.LANCZOS); st.paste(q, (x, 16)); dr.text((x + 2, 2), f"{c['t']:.1f} s  {c['dist']:.0f} m", fill=(220, 220, 220)); x += q.width + 3
        dr.text((W - 420, 2), label or name, fill=(255, 210, 120)); strips.append(st)
    S = Image.new("RGB", (W, sum(s.height for s in strips)), (16, 16, 16)); y = 0
    for s in strips:
        S.paste(s, (0, y)); y += s.height
    q = 90
    while True:
        S.save(out, quality=q, optimize=True)
        if os.path.getsize(out) < 890000 or q < 40:
            break
        q -= 5
    print(out, S.size, os.path.getsize(out), "q", q)


if len(sys.argv) > 1 and sys.argv[1] == "sheet":
    sheet(sys.argv[2], sys.argv[3], sys.argv[4:]); sys.exit(0)

import bpy, resource
import numpy as np
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view
import heroes
from heroes_core import Anim, rz, h01


def load_car():
    c = os.environ.get("P992_CAR_CACHE")
    if not c:
        return None
    with bpy.data.libraries.load(c) as (a, b):
        b.collections = ["P992"]
    col = b.collections[0]; bpy.context.scene.collection.children.link(col)
    root = bpy.data.objects.new("Ego", None); bpy.context.scene.collection.objects.link(root)
    for o in col.all_objects:
        if o.parent is None:
            o.parent = root
    return root


def chase(sc, v, y0, frames, x=0.0):
    """Car and camera rolling along +Y at v m/s; camera geometry of Motion/constants.json."""
    root = load_car(); fr = np.arange(-2, frames + 3); y = y0 + v * (fr - 1) / 30
    d = bpy.data.cameras.new("P992_ChaseCam"); cam = bpy.data.objects.new("P992_ChaseCam", d); sc.collection.objects.link(cam); sc.camera = cam
    d.angle = math.radians(55); d.shift_y = .022; d.clip_end = 30000; cam.rotation_euler = (math.radians(90), 0, 0)
    P = np.stack([0 * y + x, y, 0 * y + 1.38], 1); Anim(cam).vec("location", fr, P)
    if root:
        Anim(root).vec("location", fr, np.stack([0 * y + x, y + 6.75, 0 * y], 1))
        for n in bpy.data.materials:
            if n.name.startswith("P992_Lamp_"):
                break
        try:
            import lights
            lights.set_state(running=1.0)
        except Exception as e:
            print("lamps", e)
    return cam


def base(sc, when, slug):
    import sky as skies, sky_blender
    st = skies.sky_state(slug, when[0], when[1], seed=2)
    sky_blender.apply(sc, st, width=2048)
    sc.view_settings.view_transform, sc.view_settings.look = "AgX", "AgX - Medium High Contrast"
    c = sc.cycles; c.max_bounces, c.diffuse_bounces, c.glossy_bounces, c.transparent_max_bounces = 6, 2, 3, 32
    c.sample_clamp_indirect = 6.0; c.caustics_reflective = c.caustics_refractive = False
    return st


def area(name, loc, size, col, w, rot=(0, 0, 0), spread=2.6):
    q = bpy.data.lights.new(name, "AREA"); q.shape = "RECTANGLE"; q.size, q.size_y = size; q.color = col; q.energy = w; q.spread = spread
    o = bpy.data.objects.new(name, q); bpy.context.scene.collection.objects.link(o); o.location = loc; o.rotation_euler = rot; o.visible_camera = False
    return o


def avenue(s, seed):
    """A 26 m wide street from the building library: low roofs where he leaves and lands, towers between."""
    import buildings as B, road, road_build
    sc = bpy.context.scene; W = s["params"].get("width", 26.0) if isinstance(s["params"], dict) else 26.0; hw = W / 2; tokyo = s.get("city") == "tokyo"
    col = bpy.data.collections.new("City"); sc.collection.children.link(col)
    seg = road.Surface(road.Segment(dict(id="hx", control_points=[[0, y, 0] for y in range(-260, 700, 60)], lanes=[dict(id="L1", width=3.3, dir=-1, use=.6), dict(id="R1", width=3.3, dir=1, use=.8), dict(id="R2", width=3.3, dir=1, use=.7)],
                                           ego_lane="R1", surface="asphalt_dark", marking_style="jp" if tokyo else "us", edges=dict(left=dict(gutter=.3, kerb="barrier", path=hw - 5.3), right=dict(gutter=.3, kerb="barrier", path=hw - 5.3)), studs=False)))
    road_build.build_road(seg, "draft", None, collection=col, state="wet")
    kit = B.Kit("tokyo_hx" if tokyo else "ny_hx", seed=77, route=[[0, y, 0] for y in range(-120, 400, 20)])
    tall = ["prewar", "deco_tower", "prewar", "warehouse"] if not tokyo else ["glass_tower", "condo", "glass_tower", "prewar"]
    roofs = {}; lowL, lowR = s.get("lowL", -62), s.get("lowR", 53)
    for sg, side in ((-1, "L"), (1, "R")):
        y = -150.0; i = 0
        while y < 420:
            low = abs(y + 10 - (lowL if sg < 0 else lowR)) < 11 and not tokyo
            st = ("tenement" if low else tall[(i + (sg > 0)) % 4]); w = 20.0 if low else (22 + 8 * h01(9, i, sg + 1))
            kw = dict(width=w, depth=22.0)
            if low: kw.update(floors=2, ground="shop", rooftop=False)
            elif st in ("prewar",): kw.update(floors=12 + int(5 * h01(4, i, sg + 1)), ground="shop")
            elif st == "warehouse": kw.update(floors=8, ground="shop")
            elif st == "deco_tower": kw.update(floors=20 + int(12 * h01(5, i, sg + 1)), ground="shop")
            elif st == "glass_tower": kw.update(height=44 + 40 * h01(6, i, sg + 1), form="slab")
            elif st == "condo": kw.update(floors=12)
            try:
                b = kit.add(st, at=(sg * hw, y + w / 2, .15), yaw=B.face(sg * hw, 0, 0, 0), **kw)
            except TypeError:
                kw.pop("ground", None); b = kit.add(st, at=(sg * hw, y + w / 2, .15), yaw=B.face(sg * hw, 0, 0, 0), **kw)
            if low:
                roofs[side] = (y + w / 2, b.height + .15)
            y += w + .02; i += 1
    kit.build(col); B.set_env(hour=s["when"][2], wet=.7, grime=.5, gain=1.0)
    y0 = s.get("light_y", 0)
    near = sorted((l for l in kit.lights() if -80 < l["pos"][1] < 170), key=lambda l: abs(l["pos"][1] - 20))[:26]
    for i, l in enumerate(near):
        d = Vector(l["dir"]).normalized() if "dir" in l else Vector((0, 0, -1))
        area(f"shop{i}", l["pos"], tuple(max(float(q), .3) for q in np.broadcast_to(l["size"], 2)), tuple(l["color"])[:3], .8 * l["watts"], d.to_track_quat("-Z", "Y").to_euler())
    pole = bpy.data.materials.new("pole"); pole.use_nodes = True; pole.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (.03, .03, .032, 1)
    head = bpy.data.materials.new("head"); head.use_nodes = True; h = head.node_tree.nodes["Principled BSDF"]; h.inputs["Emission Color"].default_value = (1, .72, .42, 1); h.inputs["Emission Strength"].default_value = 60
    for i, y in enumerate(range(-90, 260, 27)):
        sg = 1 if i % 2 else -1; x = sg * (hw - 7.2)
        for loc, sz, m in (((x, y, 4.2), (.13, .13, 8.4), pole), ((x - sg * 1.0, y, 8.4), (2.0, .09, .09), pole), ((x - sg * 2.0, y, 8.33), (.7, .26, .07), head)):
            bpy.ops.mesh.primitive_cube_add(size=1, location=loc); o = bpy.context.object; o.scale = sz; o.data.materials.append(m)
        area(f"lamp{i}", (x - sg * 2.0, y, 8.25), (.7, .3), (1, .70, .42), 900 if s["when"][2] > 20 else 420, spread=3.0)
    return roofs


def skyline(s):
    import buildings as B
    sc = bpy.context.scene
    kit = B.Kit("sky_hx", seed=5, route=[[0, 0, 0]]); rng = np.random.RandomState(4)
    for i in range(70):
        x = -900 + 1800 * (i + .5) / 70 + rng.uniform(-9, 9); y = 760 + rng.uniform(-130, 240); h = rng.uniform(38, 88) * (1.6 if rng.rand() < .10 else 1)
        kit.add("glass_tower" if rng.rand() < .6 else "condo", at=(x, y, 0), yaw=B.face(x, y, 0, 0) + rng.uniform(-.4, .4), width=rng.uniform(22, 36), depth=26, lod=3, **(dict(height=h) if rng.rand() < 2 else {}))
    col = bpy.data.collections.new("City"); sc.collection.children.link(col); kit.build(col); B.set_env(hour=s["when"][2], wet=.6, grime=.4, gain=1.0)
    bpy.ops.mesh.primitive_plane_add(size=6000); m = bpy.data.materials.new("wet"); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (.02, .02, .022, 1); b.inputs["Roughness"].default_value = .22; bpy.context.object.data.materials.append(m)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:]; name, out = argv[:2]; opt = dict(zip(argv[2::2], argv[3::2])); os.makedirs(out, exist_ok=True)
    s = shot(name); seed = int(opt.get("--seed", s.get("seed", 1))); tag = opt.get("--tag", ""); T0 = time.time(); prm = dict(s["params"]); prm.update(json.loads(opt.get("--params", "{}"))); fps = 30
    if "--clay" in opt:                                                       # quick look at shape and pose: no place, soft light, camera rides along
        bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; az, el, dist, lens = map(float, opt["--clay"].split(",")); anc = dict(pos=(0, 0, 0), heading=0.0); f0 = 0; setf = lambda f: sc.frame_set(int(f) + 1)
        w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (.42, .52, .68, 1); w.node_tree.nodes["Background"].inputs[1].default_value = .9
        sn = bpy.data.lights.new("s", "SUN"); sn.energy = 4; so = bpy.data.objects.new("s", sn); sc.collection.objects.link(so); so.rotation_euler = (math.radians(50), 0, math.radians(az + float(opt.get("--sun", 60))))
        cd = bpy.data.cameras.new("c"); cam = bpy.data.objects.new("c", cd); sc.collection.objects.link(cam); sc.camera = cam; cd.angle = 2 * math.atan(lens / 2 / dist); cd.clip_end = 1e5
        prm = {k: v for k, v in prm.items() if v not in ("L", "R", "ego")}
        if s["event"] == "acrobat": prm.update(launch=(-13, -62, -14.5), land=(13, 47, -14.5))
        prm["rim"] = 0 if s["event"] in ("acrobat", "glide_partner", "ledge_watcher") else None
        prm = {k: v for k, v in prm.items() if v is not None}
    elif s["stage"] in ("avenue", "skyline"):
        bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; sc.render.engine = "CYCLES"; base(sc, s["when"], "tokyo" if s.get("city") == "tokyo" or s["stage"] == "skyline" else "new-york")
        sc.view_settings.exposure = float(opt.get("--ev", s.get("ev", {True: 2.3, False: 2.0}[s["when"][2] > 20])))
        f0 = 30; anc = dict(pos=(0, 0, s.get("z", 0)), heading=0.0); subj_v = s.get("v", 10)
        if s["stage"] == "avenue":
            roofs = avenue(s, seed); hw = 13.0
            for k in ("launch", "land"):
                if prm.get(k) in ("L", "R"):
                    q = prm[k]; y, z = roofs[q]; prm[k] = (-hw if q == "L" else hw, y, z - s["z"]); print(k, prm[k])
            if s.get("ledge"):
                y, z = roofs["R"]; anc = dict(pos=(hw, y - 3, z), heading=math.pi / 2)
            y0 = (s.get("start", anc["pos"][1]) if not s.get("ledge") else anc["pos"][1]) - s["behind"] - (0 if s["event"] == "acrobat" else prm.get("length", 0) / 2)
            cam = chase(sc, subj_v, y0 - subj_v * f0 / fps, 900, x=0.0 if not s.get("ledge") else -2.0)
        else:
            skyline(s); cam = chase(sc, 8.0, -60, 700); anc = dict(pos=(30, 1350, 0), heading=math.pi); import sky_blender; sky_blender.apply_haze([m for m in bpy.data.materials if m.node_tree and m.name.startswith(("BLD_", "wet"))])
        setf = lambda f: sc.frame_set(int(f) + 1)
    else:
        os.environ.setdefault("P992_CAR_BLEND", os.environ.get("P992_CAR_CACHE", "")); slug = s["stage"]
        loc = os.path.join(ROOT, "Locations", slug); sys.path.insert(0, loc); trk = os.path.join(out, "trk_" + slug + str(os.getpid())); os.makedirs(trk, exist_ok=True)
        import scene, common
        if os.environ.get("P992_CAR_CACHE"):
            def _car(quality="draft", **k):
                with bpy.data.libraries.load(os.environ["P992_CAR_CACHE"]) as (a, b): b.collections = ["P992"]
                bpy.context.scene.collection.children.link(b.collections[0]); return None, {}, {}
            common.build_car = _car
        scene.prepare(trk); S = scene.build("loop", trk, "draft"); sc = bpy.context.scene; f0 = int(opt.get("--f0", s["f0"])); setf = S.frame; setf(int(opt.get("--fa", s.get("fa", f0)))); bpy.context.view_layer.update(); cam = sc.camera
        M = cam.matrix_world; p = M.translation; fw = M.to_3x3() @ Vector((0, 0, -1)); yaw = math.atan2(-fw.x, fw.y); a, r, u = s["place"] if "--place" not in opt else map(float, opt["--place"].split(","))
        q = np.array([p.x, p.y, 0]) + rz(yaw) @ np.array([r, a, 0]); z = p.z + u
        if s.get("ground"):
            hit = sc.ray_cast(bpy.context.view_layer.depsgraph, Vector((q[0], q[1], p.z + 900)), Vector((0, 0, -1))); z = hit[1].z - 1.0; print("ground", hit[0], z)
        if prm.get("pace") == "ego":
            c0 = cam.matrix_world.translation.copy(); pts = []
            for g in range(0, 241, 8):
                setf(f0 + g); m = cam.matrix_world; e = m.to_3x3() @ Vector((0, 0, -1)); pts.append((*m.translation, math.atan2(-e.x, e.y)))
            prm["pace"] = [(g * 8 / 30, *(rz(-yaw) @ (np.array(P[:3]) - np.array(c0)))[:3], P[3] - yaw) for g, P in enumerate(pts)]
        anc = dict(pos=(float(q[0]), float(q[1]), float(z)), heading=yaw + math.radians(float(opt.get("--turn", s.get("turn", 0)))))
        for k in s.get("sunparam", ()):
            pass
    r = sc.render; r.engine = "CYCLES"; c = sc.cycles; c.samples = int(opt.get("--spp", 24)); c.use_adaptive_sampling = True; c.adaptive_threshold = .03; c.use_denoising = True; c.denoiser = "OPENIMAGEDENOISE"
    r.use_motion_blur = True; r.motion_blur_shutter = .5; r.fps = fps; r.image_settings.file_format = "PNG"; c.transparent_max_bounces = max(c.transparent_max_bounces, 32)
    coll = bpy.data.collections.new("event"); sc.collection.children.link(coll); t1 = time.time()
    res = heroes.add_event(s["event"], coll, anchor=anc, t0=f0 / fps, fps=fps, frame_start=1, seed=seed, **prm)
    if s["stage"] in ("swiss-alps", "norway", "dubai") and "--clay" not in opt:                      # the scene's own air lies in front of the visitor too
        import sky_blender; sky_blender.apply_haze([m for m in bpy.data.materials if m.name in ("HX_Dragon", "HX_DragonSkin", "HX_GliderHide", "HX_GliderSail", "HX_Rock2")])
    dur = res["duration"]; mem0 = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
    print(f"EVENT {name} dur {dur:.2f} objects {len(res['objects'])} build {time.time()-t1:.1f}s setup {time.time()-T0:.0f}s", res["plan"].get("marks"), [(round(q["t"], 1), q["id"]) for q in res["cues"]], flush=True)
    if "--blend" in opt:
        bpy.ops.wm.save_as_mainfile(filepath=opt["--blend"])
    times = [float(x) for x in opt["--t"].split(",")] if "--t" in opt else list(s.get("times", np.linspace(.08, .92, s.get("n", 6)) * dur)); cw, ch = map(int, opt["--crop"].split(",")) if "--crop" in opt else s["crop"]; wide = int(opt.get("--wide", 0))
    crops = []
    for i, te in enumerate(times):
        setf(f0 + round(te * fps)); k = int(np.clip(round(te * fps), 0, len(res["path"]) - 1)); subj = Vector(res["path"][k]) + Vector(s.get("look", (0, 0, 0)))
        if "--clay" in opt:
            dv = Vector((math.sin(math.radians(az)) * math.cos(math.radians(el)), -math.cos(math.radians(az)) * math.cos(math.radians(el)), math.sin(math.radians(el)))); sc.camera.location = subj + dv * dist; sc.camera.rotation_euler = (-dv).to_track_quat("-Z", "Y").to_euler(); bpy.context.view_layer.update()
        d = (subj - sc.camera.matrix_world.translation).length; v = world_to_camera_view(sc, sc.camera, subj)
        if "--clay" in opt:
            r.resolution_x, r.resolution_y = cw, ch; r.use_motion_blur = False
        elif wide:
            r.resolution_x, r.resolution_y = wide, round(wide * .65); r.use_border = False
        else:
            r.resolution_x, r.resolution_y = 2560, 1664; r.resolution_percentage = int(100 * float(opt.get("--scale", 1))); r.use_border = r.use_crop_to_border = True; W, H = cw / 2560, ch / 1664
            x0, y0 = min(max(v.x - W / 2, 0), 1 - W), min(max(v.y - H / 2, 0), 1 - H); r.border_min_x, r.border_max_x, r.border_min_y, r.border_max_y = x0, x0 + W, y0, y0 + H
        fn = f"{name}{tag}_{i:02d}.png"; r.filepath = os.path.join(out, fn); t2 = time.time(); bpy.ops.render.render(write_still=True)
        crops.append(dict(file=fn, t=float(te), dist=float(d), x=float(v.x), y=float(v.y), sec=time.time() - t2)); print("CROP", crops[-1], flush=True)
    json.dump(dict(name=name + tag, crops=crops, duration=dur, mem=mem0), open(os.path.join(out, f"{name}{tag}.json"), "w"))
    print(f"DONE {name} peak {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024:.0f} MB total {time.time()-T0:.0f}s")


if __name__ == "__main__":
    main()
