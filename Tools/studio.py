"""Project 992 premium studio, overcast exterior and render settings (owner: w07).

    import studio
    studio.setup("studio", cam_obj, size=(2560, 1664), samples=96)   # or "overcast"
    cam = studio.photo_camera("3-4tel_Heck", width=960)               # solved camera from Shared/ref_cameras.json
    cam = studio.camera("name", pos, target, lens_mm)

"studio" is a cove wall behind the car seen from the camera, a diagonal pool of light on it, a long overhead
softbox, two side strips and a dark satin floor. Everything is oriented to the camera azimuth, so
each view gets the same controlled highlights. Units metres; the car follows Shared/CONTRACT.md.
"""
import json, math, os
import bpy
from mathutils import Matrix, Vector

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CENTRE = Vector((0.0, 1.22, 0.0))


# ---------------------------------------------------------------- cameras
def solved(key):
    d = json.load(open(os.path.join(ROOT, "Shared", "ref_cameras.json")))["cameras"]
    for k, v in d.items():
        if key in (k, v.get("alias")) or k.strip("_").lower().startswith(key.strip("_").lower()):
            return k, v
    raise SystemExit(f"unknown photo key {key!r}; choose from {list(d)}")


def _link(ob):
    bpy.context.scene.collection.objects.link(ob)
    return ob


def photo_camera(key, width=960, alt=False):
    """Camera matching a reference photo exactly. Also sets the scene resolution."""
    name, c = solved(key)
    s = c.get("alt_w01") if alt else c
    if s is None:
        raise SystemExit(f"{name} has no alternative solve")
    (w, h), R, f, pp = c["size"], s["R"], s["f"], s["pp"]
    cam = bpy.data.cameras.new("cam_" + name)
    ob = _link(bpy.data.objects.new("cam_" + name, cam))
    cam.sensor_fit, cam.sensor_width = "HORIZONTAL", 36.0
    cam.lens = f / w * 36.0
    cam.shift_x, cam.shift_y = (w / 2 - pp[0]) / w, (pp[1] - h / 2) / w
    right, down, fwd = map(Vector, R)
    m = Matrix((right, -down, -fwd)).transposed().to_4x4()
    m.translation = s["pos"]
    ob.matrix_world = m
    cam.clip_start, cam.clip_end = 0.05, 2000
    sc = bpy.context.scene
    sc.camera = ob
    sc.render.resolution_x, sc.render.resolution_y = width, round(width * h / w)
    return ob


def camera(name, pos, target, lens, fstop=None, shift_y=0.0):
    cam = bpy.data.cameras.new(name)
    ob = _link(bpy.data.objects.new(name, cam))
    cam.lens, cam.sensor_width, cam.shift_y = lens, 36.0, shift_y
    cam.clip_start, cam.clip_end = 0.05, 2000
    d = Vector(target) - Vector(pos)
    ob.matrix_world = Matrix.Translation(pos) @ d.to_track_quat("-Z", "Y").to_matrix().to_4x4()
    if fstop:
        cam.dof.use_dof, cam.dof.aperture_fstop, cam.dof.focus_distance = True, fstop, d.length
    bpy.context.scene.camera = ob
    return ob


# ---------------------------------------------------------------- helpers
def _nodes(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.node_tree.nodes.clear()
    return m, m.node_tree


def _node(t, kind, loc=(0, 0), **inputs):
    n = t.nodes.new("ShaderNode" + kind)
    for k, v in inputs.items():
        n.inputs[k].default_value = v
    return n


def _mesh(name, verts, faces, mat, uvs=None, smooth=False):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    if uvs:
        lay = me.uv_layers.new(name="UV")
        for lp in me.loops:
            lay.data[lp.index].uv = uvs[lp.vertex_index]
    if smooth:
        me.shade_smooth()
    me.materials.append(mat)
    return _link(bpy.data.objects.new(name, me))


def softbox(name, centre, aim, sx, sy, strength, color=(1, 1, 1), edge=0.18, camera_visible=False, long=None):
    """Emissive panel with feathered edges: reads as a real silk in paint and glass, never a hard white slab.
    sy runs along `long` (default: horizontal), sx across it."""
    m, t = _nodes(name)
    uv = _node(t, "TexCoord")
    sep = _node(t, "SeparateXYZ")
    t.links.new(uv.outputs["UV"], sep.inputs[0])
    prod = None
    for ax, e in (("X", edge * min(1, sy / sx) * 1.0), ("Y", edge)):
        for flip in (0, 1):
            mr = _node(t, "MapRange")
            mr.interpolation_type = "SMOOTHERSTEP"
            mr.inputs["From Min"].default_value = 1.0 if flip else 0.0
            mr.inputs["From Max"].default_value = 1.0 - e if flip else e
            t.links.new(sep.outputs[ax], mr.inputs["Value"])
            if prod is None:
                prod = mr.outputs[0]
            else:
                mul = _node(t, "Math")
                mul.operation = "MULTIPLY"
                t.links.new(prod, mul.inputs[0])
                t.links.new(mr.outputs[0], mul.inputs[1])
                prod = mul.outputs[0]
    geo, em, mix, blk = _node(t, "NewGeometry"), _node(t, "Emission"), _node(t, "MixShader"), _node(t, "Emission")
    blk.inputs["Strength"].default_value = 0
    em.inputs["Color"].default_value = (*color, 1)
    st = _node(t, "Math")
    st.operation, st.inputs[1].default_value = "MULTIPLY", strength
    t.links.new(prod, st.inputs[0])
    t.links.new(st.outputs[0], em.inputs["Strength"])
    t.links.new(geo.outputs["Backfacing"], mix.inputs[0])
    t.links.new(em.outputs[0], mix.inputs[1])
    t.links.new(blk.outputs[0], mix.inputs[2])
    t.links.new(mix.outputs[0], _node(t, "OutputMaterial").inputs[0])
    x, y = sx / 2, sy / 2
    ob = _mesh(name, [(-x, -y, 0), (x, -y, 0), (x, y, 0), (-x, y, 0)], [(0, 1, 2, 3)], m,
               [(0, 0), (1, 0), (1, 1), (0, 1)])
    z = (Vector(aim) - Vector(centre)).normalized()
    y = Vector(long) if long else Vector((0, 0, 1)).cross(z)
    y = (y - z * y.dot(z)).normalized()
    ob.matrix_world = Matrix.Translation(centre) @ Matrix((y.cross(z), y, z)).transposed().to_4x4()
    ob.visible_camera = camera_visible
    return ob


def _using(material):
    return [o for o in bpy.data.objects if o.type == "MESH" and any(m and m.name == material for m in o.data.materials)]


def _named(*prefixes):
    return [o for o in bpy.data.objects if o.type == "MESH" and o.name.startswith(tuple("P992_" + p for p in prefixes))]


def silk(name, centre, aim, sx, sy, radiance, color=(1, 1, 1), edge=0.35):
    """Feathered area light, sy horizontal. Unlike a softbox panel it never blocks or shadows the other lights,
    so it is the right tool for a light linked to a few parts only."""
    li = bpy.data.lights.new(name, "AREA")
    li.shape, li.size, li.size_y, li.color = "RECTANGLE", sy, sx, color
    li.energy = radiance * math.pi * sx * sy
    li.use_nodes = True
    t = li.node_tree
    t.nodes.clear()
    geo, sep, em, out = _node(t, "NewGeometry"), _node(t, "SeparateXYZ"), _node(t, "Emission"), _node(t, "OutputLight")
    t.links.new(geo.outputs["Parametric"], sep.inputs[0])
    prod = None
    for ax in "XY":                              # 1 in the middle, smooth fall to 0 at each edge
        a = _node(t, "Math")
        a.operation, a.inputs[1].default_value = "SUBTRACT", 0.5
        t.links.new(sep.outputs[ax], a.inputs[0])
        b = _node(t, "Math")
        b.operation = "ABSOLUTE"
        t.links.new(a.outputs[0], b.inputs[0])
        mr = _node(t, "MapRange", **{"From Min": 0.5, "From Max": 0.5 - edge, "To Min": 0.0, "To Max": 1.0})
        mr.interpolation_type = "SMOOTHERSTEP"
        t.links.new(b.outputs[0], mr.inputs["Value"])
        if prod is None:
            prod = mr.outputs[0]
        else:
            m = _node(t, "Math")
            m.operation = "MULTIPLY"
            t.links.new(prod, m.inputs[0])
            t.links.new(mr.outputs[0], m.inputs[1])
            prod = m.outputs[0]
    t.links.new(prod, em.inputs["Strength"])
    t.links.new(em.outputs[0], out.inputs[0])
    ob = _link(bpy.data.objects.new(name, li))
    ob.matrix_world = Matrix.Translation(centre) @ (Vector(aim) - Vector(centre)).to_track_quat("-Z", "Y").to_matrix().to_4x4()
    ob.visible_camera = False
    return ob


def _bounce(cam, p, n, dist):
    """Point `dist` along the camera ray mirrored at p: where a card must stand to show in a surface with normal n."""
    d, n = (Vector(p) - cam.matrix_world.translation).normalized(), Vector(n).normalized()
    return Vector(p) + (d - 2 * d.dot(n) * n) * dist


def _exclude(lights, name, objects, state="EXCLUDE"):
    """Light linking: these lights neither light nor reflect in the given objects (INCLUDE: only in them)."""
    old = bpy.data.collections.get(name)
    if old:
        bpy.data.collections.remove(old)
    col = bpy.data.collections.new(name)
    for o in dict.fromkeys(objects):
        col.objects.link(o)
    for lk in col.collection_objects:
        lk.light_linking.link_state = state
    for li in lights:
        li.light_linking.receiver_collection = col


def _floor_material(kind):
    m, t = _nodes("Studio_Floor" if kind == "studio" else "Asphalt")
    tc, p, out = _node(t, "TexCoord"), _node(t, "BsdfPrincipled"), _node(t, "OutputMaterial")
    t.links.new(p.outputs[0], out.inputs[0])

    def noise(scale, detail):
        n = _node(t, "TexNoise", Scale=scale, Detail=detail)
        t.links.new(tc.outputs["Object"], n.inputs["Vector"])
        return n.outputs[0]

    def remap(src, a, b, lo=0.3, hi=0.7):
        r = _node(t, "MapRange", **{"From Min": lo, "From Max": hi, "To Min": a, "To Max": b})
        t.links.new(src, r.inputs[0])
        return r.outputs[0]

    bump = _node(t, "Bump")
    if kind == "studio":
        # Smooth dark satin. The gloss lobe has its own weak Fresnel curve, so a low camera sees a soft reflection
        # instead of the lit wall smeared over the whole floor.
        t.nodes.remove(p)
        cloud = noise(0.55, 2)
        lw = _node(t, "LayerWeight", Blend=0.5)
        f = _node(t, "Math")
        f.operation, f.inputs[1].default_value = "POWER", 4.0
        t.links.new(lw.outputs["Facing"], f.inputs[0])
        d = _node(t, "BsdfDiffuse", Color=(0.013, 0.0133, 0.014, 1))
        gl = _node(t, "BsdfAnisotropic", Color=(1, 1, 1, 1))
        t.links.new(remap(cloud, 0.34, 0.38), gl.inputs["Roughness"])
        mx = _node(t, "MixShader")
        t.links.new(remap(f.outputs[0], 0.022, 0.12, 0.0, 1.0), mx.inputs[0])
        t.links.new(d.outputs[0], mx.inputs[1])
        t.links.new(gl.outputs[0], mx.inputs[2])
        mx.name = "Floor"
        t.links.new(mx.outputs[0], out.inputs[0])
        return m
    else:
        col, ro, big, fine = (0.018, 0.055), (0.55, 0.85), noise(110, 3), noise(190, 2)
        t.links.new(fine, bump.inputs["Height"])
        bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = 0.6, 0.003
    t.links.new(remap(big, *ro), p.inputs["Roughness"])
    c = _node(t, "CombineColor")
    v = remap(big, *col)
    for i in range(3):
        t.links.new(v, c.inputs[i])
    t.links.new(c.outputs[0], p.inputs["Base Color"])
    t.links.new(bump.outputs[0], p.inputs["Normal"])
    return m


# ---------------------------------------------------------------- environments
def _detail_cards(cam):
    """Low cards that only the black parts see, so wheels, tyres, exhaust and headlamp glass keep their form while paint,
    floor and wall stay as they are. Each stands where the camera finds it mirrored in the part."""
    eye = cam.matrix_world.translation
    s = 1 if eye.x > 0 else -1
    wheels = _named("Wheels_")
    if wheels and abs(eye.x) > 1.0:
        hub = Vector((s * 0.80, 1.22, 0.36))
        c = _bounce(cam, hub, (s, 0, 0.10), 3.6)
        c.z = 1.25
        face = silk("Wheel_Face", c, hub, 2.2, 5.0, 6.0, (0.96, 0.98, 1.0), 0.45)
        # a steeper strip from ahead of the mirror angle catches spoke edges, rim lip and the tyre shoulder
        e = silk("Wheel_Edge", (s * 3.2, hub.y, 3.0), hub, 0.8, 5.0, 9.0, (1, 1, 1), 0.35)
        _exclude([face, e], "Studio_WheelOnly", wheels, "INCLUDE")
    tips = _named("Details_ExhaustTip", "Details_ExhaustInner", "Aero_ExhaustSurround")
    if tips and eye.y < -1.5:
        p = Vector((0, -0.95, 0.30))
        c = _bounce(cam, p, (0, -1, 0.15), 2.6)
        _exclude([silk("Tip_Card", c, p, 1.2, 2.6, 13.0, (1.0, 0.98, 0.95), 0.45)], "Studio_TipOnly", tips, "INCLUDE")
    lens = _named("Lights_HeadLens")
    near = [o for o in lens if o.name.endswith("_R" if s > 0 else "_L")]
    if near and eye.y > 3.5:
        o = near[0]
        pts = [o.matrix_world @ v.co for v in o.data.vertices]
        mid = (Vector(map(min, zip(*pts))) + Vector(map(max, zip(*pts)))) / 2
        # small silk mirrored high on the outer half of the lens: one crisp window-like highlight
        i = min(range(len(pts)), key=lambda k: math.hypot(pts[k].x - mid.x - s * 0.035, pts[k].z - mid.z - 0.085) - 0.2 * pts[k].y)
        n = o.matrix_world.to_3x3() @ o.data.vertices[i].normal
        c = _bounce(cam, pts[i], n, 3.0)
        _exclude([silk("Lamp_Glint", c, pts[i], 0.26, 0.60, 7.0, (1, 1, 1), 0.45)], "Studio_LensOnly", lens, "INCLUDE")
        # broad dim silk inside the lamps only: draws the bowl, pod lips and trim ring so their depth shows
        inner = _named(*("Lights_Head" + k for k in ("Trim", "Bezel", "Pods", "Barrel", "ProjBowl", "AuxReflector", "Projector", "Covers", "LowBeam", "Script")))
        up = (mid + (eye - mid).normalized() * 2.2) + Vector((0, 0, 1.9))
        _exclude([silk("Lamp_Fill", up, mid, 1.6, 3.2, 8.0, (0.95, 0.98, 1.0), 0.40)], "Studio_LampOnly", inner, "INCLUDE")


def _studio(cam):
    view = CENTRE - cam.matrix_world.translation
    view.z = 0
    view.normalize()
    side = Vector((view.y, -view.x, 0))      # camera right
    def at(r, f, z):                         # right, forward (away from camera), up; relative to the car
        return CENTRE + side * r + view * f + Vector((0, 0, z))

    # one-piece cove: floor sweeps up into the wall so there is no hard horizon
    prof, rad, back = [(-30, 0)], 1.4, 9.0
    prof += [(back - rad + rad * math.sin(a), rad - rad * math.cos(a)) for a in [i / 24 * math.pi / 2 for i in range(25)]]
    prof += [(back, 14)]
    verts = [at(x, f, z) for f, z in prof for x in (-40, 40)]
    faces = [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(len(prof) - 1)]
    cove = _mesh("Studio_Cove", verts, faces, _floor_material("studio"), smooth=True)
    # floor and wall blend across the cove through height
    fm = cove.data.materials[0].node_tree
    mix, geo, sep, mr = _node(fm, "MixShader"), _node(fm, "NewGeometry"), _node(fm, "SeparateXYZ"), _node(fm, "MapRange")
    fl = fm.nodes["Floor"]
    w2 = _node(fm, "BsdfPrincipled", **{"Base Color": (0.17, 0.175, 0.183, 1), "Roughness": 0.85})
    mr.interpolation_type = "SMOOTHSTEP"
    mr.inputs["From Min"].default_value, mr.inputs["From Max"].default_value = 0.0, 0.16
    fm.links.new(geo.outputs["Position"], sep.inputs[0])
    fm.links.new(sep.outputs["Z"], mr.inputs[0])
    fm.links.new(mr.outputs[0], mix.inputs[0])
    fm.links.new(fl.outputs[0], mix.inputs[1])
    fm.links.new(w2.outputs[0], mix.inputs[2])
    fm.links.new(mix.outputs[0], next(n for n in fm.nodes if n.type == "OUTPUT_MATERIAL").inputs[0])

    cool, warm = (0.93, 0.97, 1.0), (1.0, 0.98, 0.95)
    # Large sources at low radiance light the paint; glass and carbon mirror only a soft trace of them.
    key = softbox("Key_Silk", at(-4.6, -6.6, 5.2), at(0, 0, 0.6), 5.0, 9.0, 9.2, (1, 1, 1), 0.40)
    low = softbox("Fill_Low", at(3.8, -8.5, 1.5), at(0, 0, 0.4), 2.6, 7.0, 8.0, cool, 0.45)
    top = softbox("Top_Silk", at(-0.3, 3.4, 5.4), at(0, 0.6, 0), 3.0, 8.5, 2.2, cool, 0.45)
    # narrow strips draw the long highlight lines along shoulders, roof rail and hips
    line = softbox("Line_Near", at(-1.6, -3.6, 3.9), at(0, 0, 0.8), 0.24, 8.5, 26.0, (1, 1, 1), 0.30)
    rim = [softbox("Rim_Left", at(-5.6, 3.2, 2.6), at(0, 0, 0.8), 0.7, 5.0, 6.0, warm, 0.30),
           softbox("Rim_Right", at(5.8, 2.6, 2.6), at(0, 0, 0.8), 0.7, 5.0, 5.0, cool, 0.30)]
    # Flagged off as on a real set: panes would show these panels as solid silver patches, the floor as stray glows.
    panes = _using("GlassTint")
    _exclude([top], "Studio_NoTop", panes + _named("Lights_HeadLens"))
    tails = _named("Lights_LensC")
    _exclude([line], "Studio_NoLine", _using("GlassLamp") + tails)
    # the rear lamp covers are angled to mirror the whole key, which would hide the red strip behind white glare
    _exclude([low], "Studio_NoFill", tails + _named("Lights_ClusterTray"))
    # the clear headlamp lens gets its own small silk instead of a hard band from the key
    _exclude([key], "Studio_NoKey2", tails + _named("Lights_ClusterTray", "Lights_HeadLens"))
    # one dim, heavily feathered silk that only the panes see: a soft partial reflection
    pane = softbox("Pane_Silk", at(1.2, 0.2, 5.4), at(0, 0.2, 0), 5.0, 6.0, 1.3, cool, 0.50)
    _exclude([pane], "Studio_PaneOnly", panes, "INCLUDE")
    _detail_cards(cam)
    # low cabin fill keeps seats, cage and driver readable through the dark tint
    li = bpy.data.lights.new("Cabin_Fill", "AREA")
    li.energy, li.shape, li.size, li.size_y = 40.0, "RECTANGLE", 0.7, 0.9
    ob = _link(bpy.data.objects.new("Cabin_Fill", li))
    ob.location, ob.visible_camera, ob.visible_glossy = (0, 0.95, 1.19), False, False
    cabin = {o.name: o for m in ("InteriorBlack", "InteriorAlcantara", "SeatCarbon", "Helmet", "HelmetVisor", "Suit", "Gloves") for o in _using(m)}
    # and a silk on the camera's side looks in through the glass: seats, belts and wheel rim get a lit edge
    mid, eye = Vector((0, 0.75, 0.90)), cam.matrix_world.translation
    d = (eye - mid).normalized()
    peek = silk("Cabin_Peek", mid + Vector((d.x, d.y, 0)).normalized() * 3.2 + Vector((0, 0, 1.1)), mid, 1.4, 3.0, 65.0, cool, 0.40)
    _exclude([ob, peek], "Studio_CabinOnly", list(cabin.values()), "INCLUDE")
    for nm, level in (("P992_Lamp_Line", 0.40), ("P992_Lamp_LineOut", 0.92)):   # below the point where AgX bleaches red to orange
        strip = bpy.data.materials.get(nm)
        if strip and "Level" in strip.node_tree.nodes:
            strip.node_tree.nodes["Level"].outputs[0].default_value = level
    _exclude(rim, "Studio_NoRim", panes + _using("GlassLamp") + tails + [cove])
    # diagonal pool of light on the wall, as in the factory studio pictures
    for nm, pos, aim, power, size, blend in (("Wall_Pool", at(-8, 0.5, 7.0), at(-3.0, 9, 0.9), 9500, 50, 0.95),
                                             ("Wall_Low", at(5, 4.5, 0.6), at(3.5, 9, 0.8), 90, 110, 1.0)):
        li = bpy.data.lights.new(nm, "SPOT")
        li.energy, li.spot_size, li.spot_blend, li.shadow_soft_size = power, math.radians(size), blend, 0.35
        ob = _link(bpy.data.objects.new(nm, li))
        ob.matrix_world = Matrix.Translation(pos) @ (aim - pos).to_track_quat("-Z", "Y").to_matrix().to_4x4()
    _world((0.012, 0.0125, 0.0135))


def _world(color, strength=1.0):
    w = bpy.data.worlds.new("World")
    bpy.context.scene.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes["Background"]
    bg.inputs[0].default_value, bg.inputs[1].default_value = (*color, 1), strength
    return w


def _overcast(cam):
    _mesh("Ground", [(-900, -900, 0), (900, -900, 0), (900, 900, 0), (-900, 900, 0)], [(0, 1, 2, 3)],
          _floor_material("asphalt"))
    t = _world((1, 1, 1)).node_tree
    tc, sep, ramp = _node(t, "TexCoord"), _node(t, "SeparateXYZ"), _node(t, "ValToRGB")
    t.links.new(tc.outputs["Generated"], sep.inputs[0])
    t.links.new(sep.outputs["Z"], ramp.inputs[0])
    e = ramp.color_ramp.elements
    e[0].position, e[0].color = 0.0, (0.055, 0.06, 0.065, 1)
    e[1].position, e[1].color = 1.0, (0.95, 0.98, 1.0, 1)
    for p, c in ((0.012, (0.10, 0.11, 0.115, 1)), (0.05, (0.46, 0.49, 0.53, 1)), (0.45, (0.68, 0.72, 0.77, 1))):
        n = e.new(p)
        n.color = c
    n = _node(t, "TexNoise", Scale=2.4, Detail=7.0, Roughness=0.55)     # cloud structure for the reflections
    t.links.new(tc.outputs["Generated"], n.inputs["Vector"])
    mr = _node(t, "MapRange", **{"From Min": 0.3, "From Max": 0.7, "To Min": 0.95, "To Max": 1.9})
    t.links.new(n.outputs[0], mr.inputs[0])
    bg = t.nodes["Background"]
    t.links.new(ramp.outputs[0], bg.inputs[0])
    t.links.new(mr.outputs[0], bg.inputs[1])
    li = bpy.data.lights.new("Veiled_Sun", "SUN")
    li.energy, li.angle, li.color = 0.9, math.radians(28), (1, 0.97, 0.93)
    _link(bpy.data.objects.new("Veiled_Sun", li)).rotation_euler = (math.radians(38), 0, math.radians(-50))


# ---------------------------------------------------------------- render settings
def render_settings(size=None, samples=96, threshold=0.04, exposure=0.3, transparent=False, look="AgX - Medium High Contrast"):
    sc = bpy.context.scene
    r, c = sc.render, sc.cycles
    r.engine, c.device = "CYCLES", "CPU"
    if size:
        r.resolution_x, r.resolution_y = size
    r.resolution_percentage = 100
    c.samples, c.use_adaptive_sampling, c.adaptive_threshold, c.adaptive_min_samples = samples, True, threshold, min(16, samples)
    c.use_denoising, c.denoiser = True, "OPENIMAGEDENOISE"
    c.denoising_input_passes, c.denoising_prefilter = "RGB_ALBEDO_NORMAL", "ACCURATE"
    c.max_bounces, c.diffuse_bounces, c.glossy_bounces, c.transmission_bounces, c.transparent_max_bounces = 6, 2, 4, 6, 16
    c.caustics_reflective = c.caustics_refractive = False
    c.sample_clamp_indirect, c.blur_glossy = 8.0, 0.4
    c.use_auto_tile, c.tile_size = True, 1024
    r.use_persistent_data, r.film_transparent, r.filter_size = True, transparent, 1.3
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = look
    sc.view_settings.exposure = exposure
    r.image_settings.file_format, r.image_settings.color_mode = "PNG", "RGBA" if transparent else "RGB"
    r.image_settings.color_depth = "16"      # smooth wall gradients need more than 8 bits
    r.dither_intensity = 1.0
    return sc


def _bloom(sc):
    """Faint lens bloom: only lit lamps are bright enough to pass the threshold, so paint and wall are untouched."""
    t = bpy.data.node_groups.new("Studio_Bloom", "CompositorNodeTree")
    t.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    rl, gl, out = t.nodes.new("CompositorNodeRLayers"), t.nodes.new("CompositorNodeGlare"), t.nodes.new("NodeGroupOutput")
    gl.inputs["Type"].default_value = "Bloom"
    for k, v in (("Threshold", 3.0), ("Smoothness", 0.2), ("Strength", 0.35), ("Size", 0.25)):
        gl.inputs[k].default_value = v
    t.links.new(rl.outputs["Image"], gl.inputs["Image"])
    t.links.new(gl.outputs["Image"], out.inputs[0])
    sc.compositing_node_group = t
    sc.render.use_compositing = True


def setup(kind, cam, **settings):
    {"studio": _studio, "overcast": _overcast}[kind](cam)
    sc = render_settings(**settings)
    if kind == "studio":
        _bloom(sc)
    return sc
