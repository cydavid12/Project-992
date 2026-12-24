"""Road film for the car on a wet night: water runs, fine drops and tyre spray laid over the finished car materials.

Works on the materials of the loaded car (never on Vehicle/ sources): the Principled node keeps its own look and only its
inputs are wrapped. Masks live in P992_Body coordinates, so the film moves with the car and is still between frames."""
import bpy
from nodes import S, xyz, combine, noise

# material: (paint darkening, metallic floor, coat floor, spray strength)
FILM = {"Paint": (.60, .80, 1.0, 1.0), "Carbon": (1.0, 0, 1.0, .8), "CarbonMatte": (1.0, 0, .8, .8), "DecalBlack": (1.0, 0, .7, .7),
        "PlasticBlack": (1.0, 0, .75, .8), "TrimBlack": (1.0, 0, .75, .7), "UnderbodyBlack": (1.0, 0, .5, .6), "Tire": (1.0, 0, .85, .0),
        "Rubber": (1.0, 0, .5, .4)}
DIRT = (.050, .050, .052)          # wet road film


def _in(t, sock):
    """Current driver of an input as (socket or None, default)."""
    return sock.links[0].from_socket if sock.links else None


def _float(t, sock):
    s = _in(t, sock)
    if s is None:
        v = t.nodes.new("ShaderNodeValue"); v.outputs[0].default_value = sock.default_value; s = v.outputs[0]
    return S(t, s)


def _mix(t, f, a, b):
    m = t.nodes.new("ShaderNodeMix"); m.data_type = "RGBA"
    i = [s for s in m.inputs if s.type == "RGBA"]
    t.links.new(f.s, m.inputs[0])
    for k, v in zip(i, (a, b)):
        if isinstance(v, tuple):
            k.default_value = (*v, 1)
        else:
            t.links.new(v, k)
    return next(s for s in m.outputs if s.type == "RGBA")


def _wrap(m, body, dark, metal, coat, spray_k, wet):
    t = m.node_tree
    b = next((n for n in t.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if b is None or m.get("p992_film"):
        return False
    L = t.links.new
    tc = t.nodes.new("ShaderNodeTexCoord"); tc.object = body
    x, y, z = xyz(t, tc.outputs["Object"])
    geo = t.nodes.new("ShaderNodeNewGeometry")
    nx, ny, nz = xyz(t, geo.outputs["Normal"])
    side, steep = nx.abs().smooth(.55, .85), 1.0 - nz.abs().smooth(.55, .92)
    u = x * (1.0 - side) + y * side                                   # across the fall line on tail and flanks alike
    # runs: narrow, long, wandering a little and gathered in groups
    wob = (noise(t, combine(t, u, 0, z), 7.0, 2) - .5) * .05
    runs = noise(t, combine(t, (u + wob) * 40.0, y * 3.0 * (1.0 - side), z * 2.2), 1.0, 3, .6).smooth(.51, .61)
    runs = runs * noise(t, tc.outputs["Object"], 3.1, 2).smooth(.34, .52) * (.25 + .75 * steep)
    fine = noise(t, tc.outputs["Object"], 150.0, 1, .5).smooth(.56, .70)       # merged fine drops
    vo = t.nodes.new("ShaderNodeTexVoronoi"); vo.inputs["Scale"].default_value = 62.0      # standing drops, 5 to 10 mm
    L(tc.outputs["Object"], vo.inputs["Vector"])
    pick = xyz(t, vo.outputs["Color"])
    drops = (1.0 - S(t, vo.outputs["Distance"]).smooth(.08, pick[0] * .22 + .14)) * pick[1].gt(.45)
    # --- spray thrown up by the tyres: heavy low on the tail and behind the wheels, cut through by the runs
    low = 1.0 - z.smooth(.25, 1.08)
    tail = 1.0 - y.smooth(-.55, .9)
    arch = 1.0 - ((x.abs() - .80).abs()).smooth(.10, .42)
    cloud = noise(t, tc.outputs["Object"], 5.0, 5, .65).smooth(.30, .72)
    grit = noise(t, tc.outputs["Object"], 420.0, 1, .6).smooth(.45, .75)
    spray = (low * (.35 + .65 * tail) * (.55 + .45 * arch) * (.35 + .65 * cloud) * (.55 + .45 * grit) * (1.0 - runs * .7) * spray_k).sat()
    if spray_k:
        c = _in(t, b.inputs["Base Color"])
        c = c if c is not None else tuple(b.inputs["Base Color"].default_value)[:3]
        if dark < 1:
            c = _mix(t, S(t, _val(t, 1 - dark)), c, (.02, .024, .03))
        L(_mix(t, spray * .62, S(t, _mix(t, (runs * .55).max(drops * .3), c, (.05, .055, .065))).s, DIRT), b.inputs["Base Color"])
        if metal:
            L((_float(t, b.inputs["Metallic"]).max(metal) * (1.0 - spray * .8)).s, b.inputs["Metallic"])
        L((_float(t, b.inputs["Roughness"]) + spray * .15).sat().s, b.inputs["Roughness"])
    # --- water film
    cw = _float(t, b.inputs["Coat Weight"]) if b.inputs["Coat Weight"].links else None
    base_n = "Coat Normal" if cw is not None or b.inputs["Coat Weight"].default_value > 0 else "Normal"
    src = _in(t, b.inputs[base_n])
    w0 = _float(t, b.inputs["Coat Weight"]).max(coat * wet)
    L((w0 * (1.0 - spray * .25)).s, b.inputs["Coat Weight"])
    r0 = _float(t, b.inputs["Coat Roughness"]) if cw is not None or base_n == "Coat Normal" else S(t, _val(t, .16))
    L((r0 * (1.0 - runs * .8) + spray * .13 + fine * .05).sat().s, b.inputs["Coat Roughness"])
    bp = t.nodes.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = .9
    bp.inputs["Distance"].default_value = .0024
    L((runs.max(drops) + fine * .22 * (1.0 - runs)).s, bp.inputs["Height"])
    if src is not None:
        L(src, bp.inputs["Normal"])
    L(bp.outputs[0], b.inputs["Coat Normal"])
    m["p992_film"] = 1
    return True


def _val(t, v):
    n = t.nodes.new("ShaderNodeValue"); n.outputs[0].default_value = v
    return n.outputs[0]


def apply(body, wet=1.0):
    """Wrap every known car material in the file once. Returns the names treated."""
    return [m.name for m in bpy.data.materials if m.node_tree and m.name.split(".")[0] in FILM and _wrap(m, body, *FILM[m.name.split(".")[0]], wet)]
