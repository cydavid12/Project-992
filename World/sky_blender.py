"""Puts a sky_state into a Blender scene: world, sun or moon lamp, drifting clouds, stars, moon disc, aurora, distance haze. See SKY_API.md.

    import sky_blender
    r = sky_blender.ready("norway", "2026-12-24T03:10", "clear", scene=bpy.context.scene, north_deg=0)
Everything that moves is a pure function of the frame and closes over `frames`."""
import math
import os
import sys

import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import sky            # noqa: E402
import sky_dome       # noqa: E402
from sky_atmosphere import EL0, EL1  # noqa: E402

P = "P992_Sky_"


class _N:
    """Shader math written as arithmetic."""
    def __init__(s, t, sock):
        s.t, s.s = t, sock

    def _m(s, op, *a, clamp=False):
        n = s.t.nodes.new("ShaderNodeMath"); n.operation = op; n.use_clamp = clamp
        for i, v in enumerate((s, *a)):
            if isinstance(v, _N):
                s.t.links.new(v.s, n.inputs[i])
            else:
                n.inputs[i].default_value = v
        return _N(s.t, n.outputs[0])

    def __add__(s, o): return s._m("ADD", o)
    def __sub__(s, o): return s._m("SUBTRACT", o)
    def __mul__(s, o): return s._m("MULTIPLY", o)
    def __truediv__(s, o): return s._m("DIVIDE", o)
    def __pow__(s, o): return s._m("POWER", o)
    def __rsub__(s, o): return s * -1 + o
    __radd__, __rmul__ = __add__, __mul__
    def fn(s, op, *a): return s._m(op, *a)
    def clamp(s): return s._m("ADD", 0.0, clamp=True)
    def exp(s): return s._m("EXPONENT")

    def step(s, a, b):
        n = s.t.nodes.new("ShaderNodeMapRange"); n.interpolation_type = "SMOOTHSTEP"
        s.t.links.new(s.s, n.inputs[0]); n.inputs[1].default_value, n.inputs[2].default_value = a, b
        return _N(s.t, n.outputs[0])


def _xyz(t, x, y, z):
    n = t.nodes.new("ShaderNodeCombineXYZ")
    for i, v in enumerate((x, y, z)):
        if isinstance(v, _N):
            t.links.new(v.s, n.inputs[i])
        else:
            n.inputs[i].default_value = v
    return n.outputs[0]


def _v(t, op, a, b=None, scale=None):
    n = t.nodes.new("ShaderNodeVectorMath"); n.operation = op
    for i, v in ((0, a), (1, b)):
        if v is None:
            continue
        if isinstance(v, (tuple, list)):
            n.inputs[i].default_value = v
        else:
            t.links.new(v, n.inputs[i])
    if scale is not None:
        if isinstance(scale, _N):
            t.links.new(scale.s, n.inputs["Scale"])
        else:
            n.inputs["Scale"].default_value = scale
    return n.outputs["Value"] if op in ("DOT_PRODUCT", "LENGTH", "DISTANCE") else n.outputs["Vector"]


def _split(t, v):
    n = t.nodes.new("ShaderNodeSeparateXYZ"); t.links.new(v, n.inputs[0])
    return [_N(t, o) for o in n.outputs]


def _noise(t, vec, w, scale, detail=2.0, rough=.5):
    n = t.nodes.new("ShaderNodeTexNoise"); n.noise_dimensions = "4D"; n.normalize = True
    t.links.new(vec, n.inputs["Vector"])
    if isinstance(w, _N):
        t.links.new(w.s, n.inputs["W"])
    else:
        n.inputs["W"].default_value = w
    n.inputs["Scale"].default_value, n.inputs["Detail"].default_value, n.inputs["Roughness"].default_value = scale, detail, rough
    return _N(t, n.outputs[0])


def _image(t, path, uv):
    n = t.nodes.new("ShaderNodeTexImage")
    im = bpy.data.images.load(path, check_existing=True)
    im.colorspace_settings.name = "Linear Rec.709"; im.alpha_mode = "CHANNEL_PACKED"
    n.image, n.extension, n.interpolation = im, "REPEAT", "Linear"
    t.links.new(uv, n.inputs[0])
    return n


def _uv(t, vec, turn=0.0):
    x, y, z = _split(t, vec)
    u = x.fn("ARCTAN2", y) / (2 * math.pi) + (.5 + turn)
    v = ((z.fn("MINIMUM", 1.0).fn("ARCSINE") * (180 / math.pi) - EL0) / (EL1 - EL0)).fn("MAXIMUM", .004).fn("MINIMUM", .996)
    return _xyz(t, u, v, 0.0)


def _phase(t, frame0, frames):
    """0..1 across the loop. A simple driver expression, so it also runs with script execution off."""
    n = t.nodes.new("ShaderNodeValue"); n.name = "phase"
    d = n.outputs[0].driver_add("default_value").driver
    d.type = "SCRIPTED"; d.expression = f"fmod(frame - {frame0} + {100 * frames}, {frames}) / {frames}"
    return _N(t, n.outputs[0])


def _mul_color(t, col, f):
    return _v(t, "SCALE", col, scale=f)


def _aurora(t, d, phase, st, gain, az0):
    """Three curtains 100 km up, each a wandering line on the map. Seen from below: a crisp lower hem, rays, a slow fade into red."""
    x, y, z = _split(t, d)
    turn = phase * (2 * math.pi)
    cs, sn = turn.fn("COSINE"), turn.fn("SINE")
    flat = _v(t, "NORMALIZE", _xyz(t, x, y, 0.0))
    fx, fy, _ = _split(t, flat)
    tan = z / (x * x + y * y).fn("SQRT").fn("MAXIMUM", .02)
    total = None
    seed = st["seed"] * 7.3 + st["lst"]
    lobe = ((fx * math.sin(az0) + fy * math.cos(az0)) * .5 + .5).step(.35, .95) * .85 + .15
    for i, (dist, vary, amp, f) in enumerate(((470, 520, 1.0, 1.5), (680, 560, .55, 2.1), (270, 330, .5, 1.2))):
        c0 = seed + 31.7 * i
        # Time runs round a small circle in noise space, so frame N equals frame 0.
        base = _xyz(t, fx + cs * .05 + c0, fy + sn * .05, sn * .035 + c0 * .37)
        sweep = _noise(t, base, cs * .035 + c0, f, 1.0, .5) - .5
        fold = _noise(t, base, cs * .05 + c0 + 4, f * 5.5, 2.0, .55) - .5      # the curtain doubles back on itself in small folds
        dkm = (sweep * vary + fold * vary * .42 + dist).fn("MAXIMUM", 150.0)
        h = tan * dkm + dkm * dkm / 12742
        fine = _xyz(t, fx + cs * .012 + fold * .5, fy + sn * .012, sn * .06 + c0)
        streak = _noise(t, fine, cs * .06, 11.0, 5.0, .68)
        rays = streak.step(.28, .78)
        patch = _noise(t, base, cs * .09 + c0 + 9, 1.25, 2.5, .55).step(.38, .68)
        hem = h.step(84.0, 111.0)
        up = (h - 100).fn("MAXIMUM", 0.0)
        # A bright narrow band at the hem and a tall faint veil above it, taller where a ray stands.
        body = (up / (rays * 26 + 12) * -1).exp() * .75 + (up / (rays * 95 + 45) * -1).exp() * .4
        a = hem * body * (rays * .55 + .45) * (fold * 1.1 + 1.0) * patch * amp
        red = h.step(150.0, 290.0)
        g = a * (1 - red * .8)
        col = _xyz(t, a * .13 + a * red * .55, g, a * .36 + a * red * .5)
        total = col if total is None else _v(t, "ADD", total, col)
    s = lobe * z.step(.0, .05) * gain
    return _mul_color(t, total, s)


def _moon(t, d, m, gain):
    """A lit sphere with soft maria, 0.52 degrees wide, correct phase and tilt."""
    c = Vector(m["dir"]).normalized()
    r = Vector((c.y, -c.x, 0)).normalized(); u = r.cross(c).normalized()
    if u.z < 0:
        u.negate()
    R = m["angular_radius"]
    a, b = _N(t, _v(t, "DOT_PRODUCT", d, tuple(r / R))), _N(t, _v(t, "DOT_PRODUCT", d, tuple(u / R)))
    q = a * a + b * b
    n = (1 - q).fn("MAXIMUM", 0.0).fn("SQRT")
    ph = 2 * math.pi * m["phase"]; bl = m["bright_limb"]
    # Sun direction seen from the moon: towards the viewer at full, away at new.
    sx, sy, sz = abs(math.sin(ph)) * math.sin(bl), abs(math.sin(ph)) * math.cos(bl), -math.cos(ph)
    lit = (a * sx + b * sy + n * sz).fn("MAXIMUM", 0.0) ** .6
    maria = _noise(t, _xyz(t, a, b, 3.1), 2.0, 1.5, 5.0, .55).step(.36, .62) * .5 + .5
    disc = (1 - q.step(.94, 1.03)) * (_N(t, _v(t, "DOT_PRODUCT", d, tuple(c)))).step(.99, .991)
    return disc * (lit * maria + .004) * gain, disc


def build_world(st, c, frames=1800, frame0=1, aurora_az=None):
    name = P + "World"
    w = bpy.data.worlds.get(name)
    if w:
        bpy.data.worlds.remove(w)
    w = bpy.data.worlds.new(name); w.use_nodes = True
    t = w.node_tree; t.nodes.clear()
    ln = t.links.new
    d = t.nodes.new("ShaderNodeTexCoord").outputs["Generated"]
    phase = _phase(t, frame0, frames)
    low = _image(t, c["low"], _uv(t, d))
    strength = _N(t, low.outputs["Alpha"])

    # Cloud drift: two copies half a loop apart, each reset while invisible. The reset time varies over the sky, so nothing pulses.
    cl = st["clouds"][-1 if c["pick"]["mode"] == "air" else 0]
    secs = frames / 30.0
    v = [k * secs / max(500.0, cl["base_m"]) for k in cl["wind"]]
    ln_v = math.hypot(*v); cap = min(1.0, .30 / max(ln_v, 1e-6)); v = [k * cap for k in v]
    turn = c["meta"]["u0"] - .5 - c["body_az"] / (2 * math.pi)
    _, _, z = _split(t, d)
    lift = z.fn("MAXIMUM", 0.0) + .14
    offs = _noise(t, d, st["seed"] * 1.7, 1.6, 1.0)
    cols, wts = [], []
    for k in (0.0, .5):
        f = (phase + offs * 1.5 + k).fn("FRACT")
        s = (f - .5) * lift
        moved = _v(t, "NORMALIZE", _v(t, "ADD", d, _xyz(t, s * -v[0], s * -v[1], 0.0)))
        cols.append(_image(t, c["detail"], _uv(t, moved, turn)).outputs["Color"])
        wts.append(1 - ((f - .5).fn("ABSOLUTE")).step(.17, .33))
    mix = t.nodes.new("ShaderNodeMix"); mix.data_type = "VECTOR"
    ln((wts[1] / (wts[0] + wts[1])).s, mix.inputs[0]); ln(cols[0], mix.inputs[4]); ln(cols[1], mix.inputs[5])
    detail = mix.outputs[1]
    # The photographs were taken at sunset or by day; keep their cloud colour only when the light is like that.
    alt = st["sun"]["alt_deg"]
    colour = (1.0 if -7 < alt < 11 else .15) if c["pick"]["mode"] == "air" else (1.0 if alt > -7 else .35)
    if colour < 1:
        grey = _N(t, _v(t, "DOT_PRODUCT", detail, (.2126, .7152, .0722))) * (1 - colour)
        detail = _v(t, "ADD", _v(t, "SCALE", detail, scale=colour), _xyz(t, grey, grey, grey))
    # low * (1 + strength * (detail - 1))
    m = _v(t, "ADD", _v(t, "SCALE", _v(t, "SUBTRACT", detail, (1, 1, 1)), scale=strength), (1, 1, 1))
    m = _v(t, "MAXIMUM", m, (.03, .03, .03))
    col = _v(t, "MULTIPLY", low.outputs["Color"], m)

    plain = low.outputs["Color"]
    night_gain = 2 ** (st["exposure"]["night_ev"] - st["exposure"]["ev100"])
    hide = 1.0
    if st["moon"]["above"] and st["moon"]["klux_open"] > 0 and st["cover"] < .97 or st["moon"]["alt_deg"] > 3 and st["weather"] == "clear":
        # The disc is far brighter than the night around it; it clips, as it does in a photograph of a moonlit road.
        day = st["sun"]["alt_deg"] > -4
        lvl = (.35 if day else 5.0 * night_gain) * (1 - st["cover"]) ** .5
        md, disc = _moon(t, d, st["moon"], lvl)
        col = _v(t, "ADD", col, _v(t, "SCALE", (1.0, .96, .88), scale=md))
        hide = 1 - disc
    if c["stars"]:
        # The photographed star field, turned to the sidereal time.
        s = _image(t, c["stars"], _uv(t, d, -st["lst"] / (2 * math.pi)))
        g = st["stars"]["visibility"] * night_gain * .045
        col = _v(t, "ADD", col, _mul_color(t, s.outputs["Color"], hide * g if isinstance(hide, _N) else g))
    if st["aurora"]["intensity"] > 0:
        az = math.radians(-st["north_deg"]) if aurora_az is None else aurora_az
        col = _v(t, "ADD", col, _aurora(t, d, phase, st, 1.3 * st["aurora"]["intensity"] * night_gain, az))
        # Diffuse surfaces get the same light as a smooth green sky, which is cheaper and free of noise.
        _, _, zz = _split(t, d)
        plain = _v(t, "ADD", plain, _v(t, "SCALE", (.13, .27, .18), scale=zz.step(.05, .5) * (1.3 * st["aurora"]["intensity"] * night_gain)))
    sun = st["sun"]
    if sun["above"] and sun["direct"] >= .5:
        lamp = [k * st["exposure"]["multiplier"] * g for k, g in zip(sun["klux"], c["wb"])]
        top = max(max(lamp), 1e-6)
        ang = _N(t, _v(t, "DOT_PRODUCT", d, tuple(sun["dir"])))
        edge = math.cos(sun["angular_radius"])
        lp = t.nodes.new("ShaderNodeLightPath")
        disc = ang.step(edge - 1.6e-6, edge + 1.6e-6) * z.step(-.004, .0) * _N(t, lp.outputs["Is Camera Ray"]) * min(60.0, top / 6.8e-5)
        off = ang.fn("MINIMUM", 1.0).fn("ARCCOSINE") * (180 / math.pi)
        flare = ((off / -.55).exp() * .9 + (off / -3.0).exp() * .32) * z.step(-.004, .01) * _N(t, lp.outputs["Is Camera Ray"]) * min(5.0, 7 * top)
        col = _v(t, "ADD", col, _v(t, "SCALE", tuple(k / top for k in lamp), scale=disc + flare))
    # Camera and mirror rays see everything. Diffuse light only needs the smooth dome, so those rays skip the costly branch.
    lp = t.nodes.new("ShaderNodeLightPath")
    full, soft, pick = t.nodes.new("ShaderNodeBackground"), t.nodes.new("ShaderNodeBackground"), t.nodes.new("ShaderNodeMixShader")
    ln(col, full.inputs[0]); ln(plain, soft.inputs[0])
    ln((_N(t, lp.outputs["Is Camera Ray"]) + _N(t, lp.outputs["Is Glossy Ray"]) + _N(t, lp.outputs["Is Transmission Ray"])).clamp().s, pick.inputs[0])
    ln(soft.outputs[0], pick.inputs[1]); ln(full.outputs[0], pick.inputs[2])
    ln(pick.outputs[0], t.nodes.new("ShaderNodeOutputWorld").inputs[0])
    w.cycles.sampling_method = "MANUAL"; w.cycles.sample_map_resolution = 1024
    return w


def _lamp(scene, name, dirv, rgb, angle):
    ob = bpy.data.objects.get(P + name)
    if ob:
        bpy.data.lights.remove(ob.data)
    e = max(rgb)
    if e < 1e-5:
        return None
    li = bpy.data.lights.new(P + name, "SUN"); li.energy = e; li.color = [k / e for k in rgb]; li.angle = angle
    ob = bpy.data.objects.new(P + name, li); scene.collection.objects.link(ob)
    ob.rotation_euler = (-Vector(dirv)).to_track_quat("-Z", "Y").to_euler()
    return ob


def haze_group(st, c):
    """Aerial perspective as a shader group: fades a surface into the sky colour behind it by distance and height. Noise free, no volume."""
    g = bpy.data.node_groups.get(P + "Haze")
    if g is None:
        g = bpy.data.node_groups.new(P + "Haze", "ShaderNodeTree")
        g.interface.new_socket("Shader", in_out="INPUT", socket_type="NodeSocketShader")
        a = g.interface.new_socket("Alpha", in_out="INPUT", socket_type="NodeSocketFloat"); a.default_value = 1.0
        g.interface.new_socket("Shader", in_out="OUTPUT", socket_type="NodeSocketShader")
    t = g; t.nodes.clear(); ln = t.links.new
    gi, go = t.nodes.new("NodeGroupInput"), t.nodes.new("NodeGroupOutput")
    geo, cam, lp = t.nodes.new("ShaderNodeNewGeometry"), t.nodes.new("ShaderNodeCameraData"), t.nodes.new("ShaderNodeLightPath")
    back = _v(t, "SCALE", geo.outputs["Incoming"], scale=-1.0)
    x, y, z = _split(t, back)
    _, _, z1 = _split(t, geo.outputs["Position"])
    dist = _N(t, cam.outputs["View Distance"])
    H = float(st["fog"]["height_m"]); beta = st["fog"]["density_per_m"]
    dz = z * dist
    # Mean density of an exponential layer along the ray, height 0 being the road.
    q = dz / H
    small = q.fn("ABSOLUTE").fn("LESS_THAN", 1e-3)
    qs = q + small * .002
    z0 = (z1 - dz).fn("MAXIMUM", -H)
    mean = (z0 / -H).exp() * (1 - (qs * -1).fn("MINIMUM", 20.0).exp()) / qs
    T = (dist * mean.fn("MINIMUM", 3.0) * -beta).exp()
    flat = _v(t, "NORMALIZE", _xyz(t, x, y, z.fn("MINIMUM", .08).fn("MAXIMUM", .02) * 1.0))
    im = _image(t, c["low"], _uv(t, flat))
    em = t.nodes.new("ShaderNodeEmission"); ln(im.outputs["Color"], em.inputs[0])
    tr = t.nodes.new("ShaderNodeBsdfTransparent")
    ha = t.nodes.new("ShaderNodeMixShader"); ln(gi.outputs["Alpha"], ha.inputs[0]); ln(tr.outputs[0], ha.inputs[1]); ln(em.outputs[0], ha.inputs[2])
    mx = t.nodes.new("ShaderNodeMixShader")
    ln(((1 - T) * _N(t, lp.outputs["Is Camera Ray"])).s, mx.inputs[0]); ln(gi.outputs["Shader"], mx.inputs[1]); ln(ha.outputs[0], mx.inputs[2])
    ln(mx.outputs[0], go.inputs[0])
    return g


def apply_haze(materials=None):
    """Route surfaces through the haze group. Safe to call again. Call it once, after all materials exist."""
    g = bpy.data.node_groups[P + "Haze"]; n = 0
    for m in (bpy.data.materials if materials is None else materials):
        t = m.node_tree if m else None
        if t is None or any(k.type == "GROUP" and k.node_tree == g for k in t.nodes):
            continue
        out = t.get_output_node("CYCLES") or t.get_output_node("ALL")
        if out is None or not out.inputs["Surface"].links:
            continue
        sock, src = out.inputs["Surface"], out.inputs["Surface"].links[0].from_node
        while src.type == "MIX_SHADER":     # cut-out leaves: haze the solid side only
            ins = [i for i in src.inputs[1:] if i.links]
            clear = [i for i in ins if i.links[0].from_node.type == "BSDF_TRANSPARENT"]
            if len(ins) != 2 or len(clear) != 1:
                break
            sock = next(i for i in ins if i != clear[0]); src = sock.links[0].from_node
        k = t.nodes.new("ShaderNodeGroup"); k.node_tree = g; k.inputs["Alpha"].default_value = 1.0
        if src.type == "BSDF_PRINCIPLED":
            a = src.inputs["Alpha"]
            if a.links:
                t.links.new(a.links[0].from_socket, k.inputs["Alpha"])
            else:
                k.inputs["Alpha"].default_value = a.default_value
        old = sock.links[0].from_socket
        t.links.new(old, k.inputs["Shader"]); t.links.new(k.outputs[0], sock); n += 1
    return n


def apply(scene, st, frames=1800, frame0=1, width=8192, camera=None, aurora_az=None):
    """Install a state. Replaces any earlier P992_Sky_ world and lamps in the file."""
    c = sky_dome.cook(st, width)
    old = {i.name for i in bpy.data.images}
    scene.world = build_world(st, c, frames, frame0, aurora_az)
    k = st["exposure"]["multiplier"]
    soft = lambda b: .0093 + (1 - b) ** 1.5 * .35
    lamps = {}
    for key in ("sun", "moon"):
        b = st[key]
        if st["sun"]["direct"] < .1:                # closed cloud: the dome already holds all the light
            b = {**b, "above": False}
        gain = c["wb"] if key == "sun" else (.80, .97, 1.22)
        lamps[key] = _lamp(scene, key.capitalize(), b["dir"], [q * k * g for q, g in zip(b["klux"], gain)], soft(st["sun"]["direct"])) if b["above"] else \
            _lamp(scene, key.capitalize(), (0, 0, 1), (0, 0, 0), .01)
    g = haze_group(st, c)
    for i in list(bpy.data.images):                 # drop domes of an earlier state
        if i.name in old and i.users == 0 and os.path.dirname(bpy.path.abspath(i.filepath)).endswith(os.path.join("cache", "sky")):
            bpy.data.images.remove(i)
    scene.view_settings.exposure = 0.0
    if camera:
        camera.data.clip_end = max(camera.data.clip_end, 30000)
    return {"world": scene.world, "sun": lamps["sun"], "moon": lamps["moon"], "haze": g, "state": st, "exposure": st["exposure"], "horizon_color": c["horizon_mean"],
            "irradiance": c["irradiance"], "lamp_gain": st["exposure"]["lamp_gain"], "sky": c["pick"]}


def ready(slug, when, weather="clear", scene=None, seed=0, north_deg=0.0, frames=1800, frame0=1, width=8192, camera=None, aurora_az=None):
    """One call: location, local date and hour, weather -> world, lamps, haze and exposure installed in the scene."""
    st = sky.sky_state(slug, when, weather, seed, north_deg)
    return apply(scene or bpy.context.scene, st, frames, frame0, width, camera, aurora_az)
