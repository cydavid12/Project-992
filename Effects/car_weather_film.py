"""Water, snow frost, salt, dust, road film and drying marks laid over the finished car materials.

One node group holds every mask and every amount, so a frame is set by a dozen numbers however many materials use it.
The materials of the loaded car are wrapped once; Vehicle/ sources are never touched. Masks live in P992_Body space
(wheels: in the wheel's own space), so nothing swims when the car moves or turns."""
import bpy
from nodes import S, xyz, combine, noise, value

AMOUNTS = ("wet", "beads", "flow", "snow", "melt", "salt", "dust", "grime", "dry")
GROUPS = ("P992_CW_Film", "P992_CW_Wheel")
DUST, SALT, SNOW, FILM = (.46, .335, .215), (.60, .60, .585), (.86, .885, .92), (.050, .048, .045)
# material: (cover allowed, water film allowed[, how much wet paint deepens, metallic when wet: it then mirrors lamps and signs])
BODY = {"Paint": (1, 1, .34, .80), "Carbon": (1, 1), "CarbonMatte": (1, .8), "DecalBlack": (1, .7), "PlasticBlack": (1, .75), "TrimBlack": (1, .75),
        "UnderbodyBlack": (1, .5), "Rubber": (.9, .5), "Chrome": (.8, 1), "MeshGrille": (.9, .4), "P992_DiffuserSatin": (1, .7),
        "PlateBlack": (.30, 1), "PlateSilver": (.30, 1), "P992_ExhaustLip": (.12, 0)}
WHEEL = {"Tire": (.9, .7), "WheelBlack": (.95, .8), "CaliperBlack": (.8, .6), "WheelNut": (.8, .6)}
# no Principled: a thin cover is mixed over the whole shader
GLASS = {"GlassTint": .62, "GlassLamp": .35, "P992_Lamp_TailCover": .35, "P992_Lamp_RedCover": .35, "P992_Lamp_SmokeCover": .35}


def _rgb(t, f, a, b):
    m = t.nodes.new("ShaderNodeMix"); m.data_type = "RGBA"
    i = [s for s in m.inputs if s.type == "RGBA"]
    t.links.new(f.s if isinstance(f, S) else f, m.inputs[0])
    for k, v in zip(i, (a, b)):
        if isinstance(v, tuple):
            k.default_value = (*v[:3], 1)
        else:
            t.links.new(v, k)
    return next(s for s in m.outputs if s.type == "RGBA")


def _over(*xs):
    """Union of covers: 1 - product of (1 - x)."""
    r = 1.0 - xs[0]
    for x in xs[1:]:
        r = r * (1.0 - x)
    return 1.0 - r


def _voronoi(t, vec, scale):
    n = t.nodes.new("ShaderNodeTexVoronoi"); n.inputs["Scale"].default_value = scale
    t.links.new(vec, n.inputs["Vector"])
    return S(t, n.outputs["Distance"]), xyz(t, n.outputs["Color"])


def _group(name):
    g = bpy.data.node_groups.get(name)
    if g:
        bpy.data.node_groups.remove(g)
    g = bpy.data.node_groups.new(name, "ShaderNodeTree")
    for n, k in (("Cover", "Float"), ("Color", "Color"), ("Water", "Float"), ("Runs", "Float"), ("Height", "Float")):
        g.interface.new_socket(n, in_out="OUTPUT", socket_type="NodeSocket" + k)
    return g, {k: value(g, k) for k in AMOUNTS}


def _finish(g, V, dust, salt, frost, grime, marks, water, runs, height):
    """Stack the layers bottom up: film, dust, salt, drying marks, snow. Damp dirt is darker than dry dirt."""
    t = g
    lw = t.nodes.new("ShaderNodeLayerWeight"); lw.inputs[0].default_value = .5
    # a thin powder hides more when seen along the surface
    slant = 1.0 + S(t, lw.outputs["Facing"]) ** 2.0 * 1.6
    thick = lambda m, k: 1.0 - (m * slant * -k).exp()
    dust, salt, grime, marks = thick(dust, 2.4), thick(salt, 1.9), thick(grime, 1.5) * .80, thick(marks, 1.0) * .60
    damp = 1.0 - water.sat() * .55
    salt = salt * (1.0 - water.sat() * .80)                       # wet salt is clear
    c = _rgb(t, dust / (_over(grime, dust)).max(.001), FILM, tuple(DUST))
    c = _rgb(t, marks * .8, c, (.50, .47, .43))
    c = _rgb(t, (salt * 1.05).sat(), c, SALT)
    dk = t.nodes.new("ShaderNodeVectorMath"); dk.operation = "SCALE"
    t.links.new(c, dk.inputs[0]); t.links.new(damp.s, dk.inputs["Scale"])
    c = _rgb(t, frost, dk.outputs[0], SNOW)
    out = t.nodes.new("NodeGroupOutput")
    cover = _over(dust, salt * .85, grime, marks, frost).sat()
    for k, v in (("Cover", cover.s), ("Color", c), ("Water", water.sat().s), ("Runs", runs.sat().s), ("Height", height.s)):
        t.links.new(v, out.inputs[k])


def body_group(body):
    t, V = _group(GROUPS[0])
    tc = t.nodes.new("ShaderNodeTexCoord"); tc.object = body
    p = tc.outputs["Object"]
    x, y, z = xyz(t, p); ax = x.abs()
    # panel direction in the body's axes: the parts are built in body space, so their object normal will do
    nx, ny, nz = xyz(t, tc.outputs["Normal"])
    side = nx.abs().smooth(.55, .85); steep = 1.0 - nz.abs().smooth(.55, .92); up = nz.smooth(.25, .9); back = (-ny).smooth(.25, .8)
    # --- where dirt lands: a fan thrown back and up behind each tyre, the sills, and the dead air behind the tail
    fan = None
    for y0, top in ((0.0, .30), (2.457, .20)):
        s = y0 - y
        f = s.smooth(.02, .34) * (1.0 - s.smooth(.75, 1.75)) * (1.0 - z.smooth(top + s.max(0.0) * .22, top + .34 + s.max(0.0) * .30)) * ax.smooth(.45, .75)
        fan = f if fan is None else fan.max(f)
    low = 1.0 - z.smooth(.10, .62)
    tail = (1.0 - y.smooth(-.80, -.30)) * (1.0 - z.smooth(.55, 1.12) * .62) * (.35 + .65 * back)
    lee = (tail * (.62 + .38 * ax.smooth(.25, .8))).max(fan)
    zone = (lee.max(low * .62)).max(up * .24)
    hot = (1.0 - ax.smooth(.17, .33)) * (1.0 - (z - .30).abs().smooth(.12, .27)) * (1.0 - y.smooth(-.95, -.75))      # around the exhaust
    # --- texture: soft clouds, streaks combed back by the air, grain
    cloud = noise(t, p, 4.2, 5, .62)
    comb = noise(t, combine(t, y * 1.1 * side + x * 13.0 * (1.0 - side), z * 17.0 * side + y * 1.3 * (1.0 - side), x * 2.0), 1.0, 3, .6)
    grain = noise(t, p, 520.0, 1, .6)
    # --- water runs: narrow, wandering, gathered in groups
    u = x * (1.0 - side) + y * side + z * side * -.22          # on the flanks the air leans them back
    wob = (noise(t, combine(t, u, 0, z), 7.0, 2) - .5) * .05
    rn = noise(t, combine(t, (u + wob) * 42.0, y * 3.0 * (1.0 - side), z * 2.0), 1.0, 3, .6)
    where = noise(t, p, 3.1, 2).smooth(.34, .54) * (.2 + .8 * steep)
    runs = rn.smooth(.52, .61) * where
    rim = (rn.smooth(.475, .53) * (1.0 - rn.smooth(.55, .60))) * where                    # dirt left along both banks of a run
    d, pick = _voronoi(t, p, 62.0); dsize = pick[0] * .20 + .15
    drop = (1.0 - d.smooth(.06, dsize)) * pick[1].gt(.42)
    d2, pk2 = _voronoi(t, p, 88.0); r2 = pk2[0] * .16 + .16
    ring = (1.0 - ((d2 - r2).abs()).smooth(.015, .075)) * pk2[1].gt(.55)                  # ring left by a dried drop
    gully = rn.smooth(.45, .57) * (.25 + .75 * steep) * noise(t, p, 4.4, 2).smooth(.25, .5)            # water cuts wider paths through dirt
    washed = 1.0 - gully * (V["flow"] * .95).max(V["dry"] * .75).max(V["melt"] * .7)
    # --- layers
    dust = V["dust"] * .72 * (zone * (.35 + .9 * cloud.smooth(.28, .72)) * (.62 + .55 * comb) + up * .07 + .03) * (.72 + .5 * grain) * washed
    crisp = noise(t, p, 34.0, 4, .7).smooth(.38, .70)
    salt = V["salt"] * .95 * (lee.max(low * .8)) * (.18 + .55 * comb.smooth(.35, .7) + .75 * crisp * cloud.smooth(.35, .65)) * (.7 + .55 * grain) * washed
    grime = V["grime"] * 1.35 * (lee.max(low * .7)) * (.35 + .85 * cloud.smooth(.30, .72)) * (.65 + .5 * grain) * washed
    marks = V["dry"] * ((rim * .85 + ring * .55) * (.30 + .9 * noise(t, p, 2.3, 2).smooth(.35, .65)) + runs * .10) * (.35 + .65 * steep.max(up)) * (.5 + .5 * zone)
    pack = V["snow"] * (lee * .92 * (1.0 - z.smooth(.50, .95) * .75)).max(low * .62).max(up * .26 * (1.0 - hot)) * (1.0 - hot)
    fn = noise(t, p, 9.0, 7, .72) * .62 + noise(t, p, 60.0, 3, .7) * .38
    thr = 1.0 - pack * .78
    frost = fn.smooth(thr * .72 - .05, thr * .72 + .10) * pack.smooth(.02, .15) * (.80 + .3 * grain)
    water = V["wet"].max(V["flow"]).max(V["melt"] * zone.smooth(.0, .5))
    wetruns = runs * V["flow"].max(V["melt"] * lee)
    height = wetruns.max(drop * V["beads"] * 1.3) + noise(t, p, 150.0, 1, .5).smooth(.56, .70) * .2 * V["wet"]
    _finish(t, V, dust, salt, frost.sat(), grime, marks, water, wetruns, height)
    return t


def wheel_group():
    """Rotates with the wheel: rings and blotches round the hub."""
    t, V = _group(GROUPS[1])
    tc = t.nodes.new("ShaderNodeTexCoord"); p = tc.outputs["Object"]
    x, y, z = xyz(t, p); r = (y * y + z * z).sqrt()
    cloud = noise(t, p, 9.0, 5, .65); grain = noise(t, p, 420.0, 1, .6)
    out = r.smooth(.10, .27); tread = r.smooth(.335, .345)
    lay = (.35 + .65 * out) * (.4 + .9 * cloud.smooth(.3, .7)) * (.7 + .5 * grain)
    dust, salt, grime = V["dust"] * lay * (.55 - tread * .35), V["salt"] * lay * .34, V["grime"] * lay * .4
    fn = noise(t, p, 16.0, 6, .7); thr = 1.0 - V["snow"] * (.25 + .42 * r.smooth(.17, .25) - .30 * r.smooth(.262, .285)) * .80
    frost = fn.smooth(thr * .72 - .04, thr * .72 + .08) * V["snow"].smooth(.02, .15)
    zero = V["wet"] * 0.0
    _finish(t, V, dust, salt, frost.sat(), grime, zero, V["wet"].max(V["melt"] * .6), zero, noise(t, p, 170.0, 1, .5).smooth(.5, .7) * V["beads"] * .3)
    return t


def _drv(t, sock):
    """What feeds an input now, as an S."""
    if sock.links:
        return S(t, sock.links[0].from_socket)
    v = t.nodes.new("ShaderNodeValue"); v.outputs[0].default_value = sock.default_value
    return S(t, v.outputs[0])


def _wrap(m, group, k, water, deepen=.10, metal=0.0):
    t = m.node_tree; L = t.links.new
    b = next((n for n in t.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if b is None:
        return False
    g = t.nodes.new("ShaderNodeGroup"); g.node_tree = group
    cover = S(t, g.outputs["Cover"]) * k
    film, runs = S(t, g.outputs["Water"]) * water, S(t, g.outputs["Runs"])
    bc = b.inputs["Base Color"]
    c = bc.links[0].from_socket if bc.links else tuple(bc.default_value)
    dark = _rgb(t, film * deepen, c, (.02, .022, .026))                                       # wet paint is a little deeper
    L(_rgb(t, cover, dark, g.outputs["Color"]), bc)
    for n, f in (("Metallic", lambda v: v.max(film * metal) * (1.0 - cover)), ("Roughness", lambda v: v * (1.0 - cover) + cover * .88)):
        L(f(_drv(t, b.inputs[n])).sat().s, b.inputs[n])
    cw, cr, cn, nn = (b.inputs[n] for n in ("Coat Weight", "Coat Roughness", "Coat Normal", "Normal"))
    coated = bool(cw.links) or cw.default_value > 0
    w0, r0 = _drv(t, cw), _drv(t, cr) if coated else S(t, _val(t, .14))
    src = (cn if coated and cn.links else nn)
    src = src.links[0].from_socket if src.links else None
    wetcoat = film * (1.0 - cover * .35)
    L((w0 * (1.0 - cover)).max(wetcoat).sat().s, cw)
    L((r0 * (1.0 - film * .45) * (1.0 - runs * .7) + cover * .22).sat().s, cr)
    bp = t.nodes.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = .9; bp.inputs["Distance"].default_value = .0024
    L(g.outputs["Height"], bp.inputs["Height"])
    if src is not None:
        L(src, bp.inputs["Normal"])
    L(bp.outputs[0], cn)
    return True


def _val(t, v):
    n = t.nodes.new("ShaderNodeValue"); n.outputs[0].default_value = v
    return n.outputs[0]


def _wrap_out(m, group, k):
    t = m.node_tree; L = t.links.new
    o = next((n for n in t.nodes if n.type == "OUTPUT_MATERIAL" and n.inputs[0].links), None)
    if o is None:
        return False
    src = o.inputs[0].links[0].from_socket
    g = t.nodes.new("ShaderNodeGroup"); g.node_tree = group
    df = t.nodes.new("ShaderNodeBsdfDiffuse"); L(g.outputs["Color"], df.inputs[0])
    mx = t.nodes.new("ShaderNodeMixShader")
    L((S(t, g.outputs["Cover"]) * k).s, mx.inputs[0]); L(src, mx.inputs[1]); L(df.outputs[0], mx.inputs[2]); L(mx.outputs[0], o.inputs[0])
    return True


def _rotor(m):
    """Dull red heat, strongest on the swept ring; each disc carries its own amount in ["p992_heat"]."""
    t = m.node_tree
    b = next(n for n in t.nodes if n.type == "BSDF_PRINCIPLED")
    a = t.nodes.new("ShaderNodeAttribute"); a.attribute_type = "OBJECT"; a.attribute_name = "p992_heat"
    h = S(t, a.outputs["Fac"])
    tc = t.nodes.new("ShaderNodeTexCoord"); x, y, z = xyz(t, tc.outputs["Object"]); r = (y * y + z * z).sqrt()
    ring = r.smooth(.105, .135) * (1.0 - r.smooth(.185, .205) * .55) * (.8 + .4 * noise(t, tc.outputs["Object"], 14.0, 3))
    bb = t.nodes.new("ShaderNodeBlackbody"); t.links.new((h * ring * 260.0 + 800.0).s, bb.inputs[0])
    t.links.new(bb.outputs[0], b.inputs["Emission Color"])
    t.links.new(((h * ring) ** 2.2 * .11).s, b.inputs["Emission Strength"])


def apply(body):
    """Wrap every known material once. Returns the names treated."""
    done = []
    if any(m.get("p992_film") for m in bpy.data.materials):
        raise RuntimeError("Effects/car_wet.py is already on this car: use one or the other")
    if any(m.get("p992_cw") for m in bpy.data.materials):
        return [m.name for m in bpy.data.materials if m.get("p992_cw")]
    B, W = body_group(body), wheel_group()
    for m in bpy.data.materials:
        n = m.name.split(".")[0]
        if not m.node_tree or not m.users:
            continue
        ok = (_wrap(m, B, *BODY[n]) if n in BODY else _wrap(m, W, *WHEEL[n]) if n in WHEEL else _wrap_out(m, B, GLASS[n]) if n in GLASS else False)
        if n == "RotorCeramic":
            _rotor(m); ok = True
        if ok:
            m["p992_cw"] = 1; done.append(m.name)
    return done


def set_state(s):
    for g in GROUPS:
        t = bpy.data.node_groups[g]
        for k in AMOUNTS:
            t.nodes[k].outputs[0].default_value = float(getattr(s, k))
        t.update_tag()
