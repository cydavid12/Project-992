"""Tokyo night light rig. Cool street lamps carry the silver paint, shopfronts spill warm light on the pavement,
signs add small crimson and turquoise accents. Colour lives in the sources; there is no colour grade.

Reads objects tagged obj['p992_light'] (local -Z = emission direction, obj['p992_size'] = (w, h) in metres).
Without any tag it builds a stand-in rig on the same street plan so the effects can be previewed."""
import math
import bpy
from mathutils import Matrix, Vector

# kind: (linear RGB, watts, default size, spread deg, shows in reflections)
# Signs and windows are off in reflections because their own emissive faces, with their real graphics, are what the wet road mirrors.
KINDS = {
    "street":         ((.80, .90, 1.00), 360.0, (.62, .26), 150, True),    # ~5000 K LED head, 8-9 m up
    "shop":           ((1.00, .66, .36), 65.0, (2.4, 2.0), 160, False),    # ~3000 K interior spill
    "vending":        ((.86, .95, 1.00), 20.0, (.9, 1.5), 150, False),
    "sign_warm":      ((1.00, .70, .42), 17.0, (.7, 1.6), 160, False),
    "sign_crimson":   ((1.00, .045, .06), 112.0, (.7, 1.6), 160, False),
    "sign_turquoise": ((.06, .80, .72), 12.0, (.7, 1.6), 160, False),
    "signal":         ((1.00, .03, .02), 5.5, (.28, .28), 120, False),
    "works":          ((1.00, .92, .78), 150.0, (.8, .8), 175, False),
    "tunnel":         ((1.00, .93, .82), 130.0, (1.3, .18), 165, True),
}
SIGNAL = {"red": (1.0, .03, .02), "amber": (1.0, .42, .03), "green": (.04, 1.0, .55)}   # Japanese green leans blue
HAZE = (.0225, .0218, .0232)           # in-scattered sky glow used by Effects/fog.py
CROWD_LIMIT = {"sign_crimson": 4, "sign_turquoise": 3}   # restraint: extra colour signs stay lit but cast no light


def world():
    """Low wet cloud lit from below by the city: slightly brighter and warmer at the horizon, never black, never blue."""
    w = bpy.data.worlds.get("TK_NightSky") or bpy.data.worlds.new("TK_NightSky")
    w.use_nodes = True
    t = w.node_tree; t.nodes.clear()
    tc = t.nodes.new("ShaderNodeTexCoord"); sep = t.nodes.new("ShaderNodeSeparateXYZ")
    ramp = t.nodes.new("ShaderNodeValToRGB"); bg = t.nodes.new("ShaderNodeBackground")
    t.links.new(tc.outputs["Generated"], sep.inputs[0]); t.links.new(sep.outputs[2], ramp.inputs[0])
    e = ramp.color_ramp.elements
    e[0].position, e[0].color = 0.0, (.0400, .0375, .0375, 1)
    e[1].position, e[1].color = 1.0, (.0135, .0150, .0190, 1)
    m = e.new(.22); m.color = (.0240, .0242, .0275, 1)
    t.links.new(ramp.outputs[0], bg.inputs[0])
    t.links.new(bg.outputs[0], t.nodes.new("ShaderNodeOutputWorld").inputs[0])
    bpy.context.scene.world = w
    return w


def _collection():
    c = bpy.data.collections.get("TK_Lighting")
    if c is None:
        c = bpy.data.collections.new("TK_Lighting"); bpy.context.scene.collection.children.link(c)
    return c


def _area(name, kind, matrix, size=None, scale=1.0):
    col, watts, dsize, spread, gloss = KINDS[kind]
    size = tuple(size) if size else dsize
    d = bpy.data.lights.get(name) or bpy.data.lights.new(name, "AREA")
    d.shape, d.size, d.size_y = "RECTANGLE", size[0], size[1]
    d.color, d.spread = col, math.radians(spread)
    ref = dsize[0] * dsize[1]
    # large windows give more light, but never in full proportion to an oversized anchor
    d.energy = watts * scale * min(max(size[0] * size[1] / ref, .4), 2.5) if kind not in ("street", "tunnel", "signal") else watts * scale
    o = bpy.data.objects.get(name) or bpy.data.objects.new(name, d)
    if o.name not in _collection().objects:
        _collection().objects.link(o)
    o.matrix_world = matrix
    o.visible_camera = False
    o.visible_glossy = gloss
    o["p992_kind"] = kind
    return o


def _aim(loc, target):
    q = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y")
    return Matrix.Translation(loc) @ q.to_matrix().to_4x4()


def _standin():
    """Same street plan as the set: road x -2.4..6.2, building faces at -5.2 and +9.2."""
    A = []
    for i, y in enumerate((-22, 3, 28)):
        A.append(("street", _aim((-3.0, y, 8.6), (-.9, y, 0)), None))
    for y in (-10, 16):
        A.append(("street", _aim((7.0, y, 8.6), (4.4, y, 0)), None))
    for y in (-3.5, 9.0, 24.0):
        A.append(("shop", _aim((-5.0, y, 1.6), (-2.0, y, .6)), (3.0, 2.2)))
    A.append(("shop", _aim((9.0, 5.0, 1.6), (6, 5, .6)), (3.0, 2.2)))
    A.append(("sign_crimson", _aim((-4.6, 14.0, 4.6), (-1, 9, 0)), None))
    A.append(("sign_turquoise", _aim((8.6, 19.0, 5.2), (4, 14, 0)), None))
    A.append(("signal", _aim((-2.6, 25.0, 5.2), (0, 0, .5)), None))
    for y in range(63, 84, 6):
        A.append(("tunnel", _aim((0, y, -1.8 + 5.2), (0, y, -4)), None))
    return A


def build(objects=None, scale=1.0, focus=(0.0, 0.0, 0.0)):
    """Create or refresh the rig. Returns {kind: [light objects]}."""
    objects = list(objects if objects is not None else bpy.data.objects)
    world()
    bpy.context.view_layer.update()
    A = []
    for o in objects:
        k = o.get("p992_light")
        if k in KINDS and not o.get("p992_kind"):
            m = o.matrix_world.normalized()
            sz = o.get("p992_size")
            A.append((k, m, tuple(sz) if sz else None))
    fallback = not A
    if fallback:
        A = _standin()
    A.sort(key=lambda a: (a[1].translation - Vector(focus)).length)
    out, used = {}, {}
    for old in [o for o in _collection().objects if o.get("p992_kind")]:
        bpy.data.objects.remove(old)
    for k, m, sz in A:
        n = used[k] = used.get(k, 0) + 1
        if n > CROWD_LIMIT.get(k, 999):
            continue
        if not fallback:
            m = m @ Matrix.Translation((0, 0, -.06))       # sit just in front of the lamp face
        # the lantern right behind the pursuit camera is an ageing one: at full output it bleaches the silver paint
        old = .32 if k == "street" and -20 < m.translation.y < -5 else 1.0
        out.setdefault(k, []).append(_area(f"TK_Light_{k}_{n:02d}", k, m, sz, scale * old))
    out["_fallback"] = fallback
    return out


def brake_glow(body, bar=(0.0, -.985, .905), width=1.55):
    """Diffuse red spill of the light bar on lane paint. The bar's mirror streak comes from the LampRed geometry itself,
    so this light is hidden from reflections."""
    d = bpy.data.lights.get("P992_BrakeGlow") or bpy.data.lights.new("P992_BrakeGlow", "AREA")
    d.shape, d.size, d.size_y, d.color, d.spread = "RECTANGLE", width, .04, (1.0, .028, .018), math.radians(170)
    o = bpy.data.objects.get("P992_BrakeGlow") or bpy.data.objects.new("P992_BrakeGlow", d)
    if o.name not in _collection().objects:
        _collection().objects.link(o)
    o.parent = body; o.location = bar
    o.rotation_euler = (math.radians(-32), 0, 0)           # down and back, onto the lane behind the tail
    o.visible_camera = o.visible_glossy = False
    road = bpy.data.collections.get("TK_road")             # the paint is lit by the real lamps only
    if road:
        o.light_linking.receiver_collection = road
    return o


def car_accents(body, cars, wheels):
    """What the wet car mirrors from outside the frame: the sign faces behind and beside the camera, plus low road light that
    finds the tyres. All of it is linked to the car (or to its wheels) only, so the street keeps its own exposure."""
    link = {}
    for key, objs in (("TK_CarReceivers", cars), ("TK_WheelReceivers", wheels)):
        c = link[key] = bpy.data.collections.get(key) or bpy.data.collections.new(key)
        for o in objs:
            if o.name not in c.objects:
                c.objects.link(o)
    crimson, cyan, amber, white = (1.0, .06, .09), (.10, .78, .85), (1.0, .55, .22), (.80, .90, 1.0)
    for name, col, watts, size, at, aim, key in (
            ("SignL", crimson, 46., (.8, 3.4), (-5.4, -7.5, 3.0), (-.3, -.6, .8), "TK_CarReceivers"),
            ("SignR", cyan, 34., (.8, 3.0), (6.6, -8.5, 3.4), (.3, -.6, .8), "TK_CarReceivers"),
            ("ShopL", amber, 22., (3.4, 1.3), (-5.0, -1.2, 1.9), (-.9, .3, .7), "TK_CarReceivers"),
            ("Magenta", (1.0, .10, .62), 20., (.7, 2.4), (-5.0, 6.0, 4.6), (-.6, .6, .9), "TK_CarReceivers"),
            ("CafeR", amber, 18., (3.0, 1.2), (7.6, 2.5, 2.2), (.9, .2, .7), "TK_CarReceivers"),
            ("TyreL", white, 34., (.12, .7), (-1.55, -1.9, .30), (-.80, -.2, .12), "TK_WheelReceivers"),
            ("TyreR", white, 34., (.12, .7), (1.55, -1.9, .30), (.80, -.2, .12), "TK_WheelReceivers")):
        n = "TK_Accent_" + name
        d = bpy.data.lights.get(n) or bpy.data.lights.new(n, "AREA")
        d.shape, d.size, d.size_y, d.color, d.energy = "RECTANGLE", size[0], size[1], col, watts
        o = bpy.data.objects.get(n) or bpy.data.objects.new(n, d)
        if o.name not in _collection().objects:
            _collection().objects.link(o)
        o.matrix_world = _aim(at, aim)
        o.visible_camera = False
        o.light_linking.receiver_collection = link[key]


def facade_wash():
    """Lamp and sign light that the wet street throws back up the walls round the junction, so their dirt, joints and cables read.
    Broad, weak, hidden from reflections and linked to the buildings only."""
    c = bpy.data.collections.get("TK_buildings")
    if c is None:
        return
    for name, col, watts, at, aim in (("R", (1.0, .80, .60), 310., (7.5, 9.0, 1.6), (13.5, 23.4, 9.0)), ("L", (.80, .92, 1.0), 200., (-4.5, 9.0, 1.6), (-10.0, 23.4, 9.0)),
                                      ("RN", (1.0, .62, .50), 120., (4.0, 26.0, 1.5), (9.2, 36.0, 9.0)), ("LN", (1.0, .55, .78), 120., (0., 26.0, 1.5), (-5.2, 36.0, 9.0))):
        n = "TK_Wash_" + name
        d = bpy.data.lights.get(n) or bpy.data.lights.new(n, "AREA")
        d.shape, d.size, d.size_y, d.color, d.energy = "RECTANGLE", 5., 2., col, watts
        o = bpy.data.objects.get(n) or bpy.data.objects.new(n, d)
        if o.name not in _collection().objects:
            _collection().objects.link(o)
        o.matrix_world = _aim(at, aim)
        o.visible_camera = o.visible_glossy = False
        o.light_linking.receiver_collection = c


def update(tail=1.0, brake=0.0, signal="red", left=0.0, right=0.0):
    """Per frame: lamp levels 0..1 and signal colour. Also drives the LampRed material when the car library is loaded."""
    level = .22 * tail + .78 * brake
    g = bpy.data.lights.get("P992_BrakeGlow")
    if g:
        g.energy = 60.0 * level
    m = bpy.data.materials.get("LampRed")
    e = m.node_tree.nodes.get("Emission") if m and m.node_tree else None
    if e:
        e.inputs["Strength"].default_value = 26.0 * level
    try:
        import lights_mats                          # the real lamp channels; stop lamps never exceed what the sensor holds
        lights_mats.set_levels(dict(running=tail, brake=brake, high_stop=.035 * brake, plate=1.0, head=1.0, indicator_l=left, indicator_r=right))
    except (ImportError, KeyError):
        pass
    for o in _collection().objects:
        if o.get("p992_kind") == "signal":
            o.data.color = SIGNAL.get(signal, SIGNAL["red"])
    return level


def drive(track, frame):
    """Read brake and signal from Locations/tokyo/signature.json (weather_fx.signature())."""
    c = track["_c"]; r = track["frames"][min(max(frame - track["blender_start_frame"], 0), len(track["frames"]) - 1)]
    return update(1.0, float(r[c["brake_lamp"]]), r[c["car_signal"]])
