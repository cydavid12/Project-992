"""Water beads as real refracting lenses, 0.5 to 4 mm across, fixed to the car's surface in its rest pose.
The set is chosen once per shot, so beads never swim, pop or slide with the camera."""
import math
import numpy as np
import bpy
from nodes import fresh_material, set_mesh, collection
from surface import anchor_transform, rain_direction

DMIN, DMAX = 0.5, 4.0     # mm
PROTOTYPES = 6
PER_M2 = {"draft": 5000, "final": 14000}
CAP = {"draft": 40000, "final": 220000}


def water_material(name="P992_FX_Water"):
    m, t = fresh_material(name)
    N, L = t.nodes, t.links.new
    b = N.new("ShaderNodeBsdfPrincipled")
    b.inputs["Base Color"].default_value = (1, 1, 1, 1)
    b.inputs["Roughness"].default_value = 0.0
    b.inputs["IOR"].default_value = 1.333
    b.inputs["Transmission Weight"].default_value = 1.0
    L(b.outputs[0], N.new("ShaderNodeOutputMaterial").inputs[0])
    return m


def _prototype(i, seg, rings, rng):
    """Unit-diameter sessile drop on z=0. Large drops flatten under gravity, so height falls with index."""
    ang = math.radians(82 - 5 * i)                       # contact angle on waxed clearcoat
    R = .5 / math.sin(ang); zc = -R * math.cos(ang)
    lob = rng.random((3, 2)) * [.05 + .025 * i, 2 * math.pi]
    V = [[0, 0, zc + R]]
    for r in range(1, rings + 1):
        a = ang * r / rings
        for k in range(seg):
            f = 2 * math.pi * k / seg
            w = 1 + (r / rings) * sum(lob[j, 0] * math.sin((j + 2) * f + lob[j, 1]) for j in range(3))
            V.append([R * math.sin(a) * math.cos(f) * w, R * math.sin(a) * math.sin(f) * w, zc + R * math.cos(a)])
    n = len(V)
    # skirt under the paint so the contact line has no light gap; the paint hides it
    V += [[x, y, -.06] for x, y, _ in V[n - seg:]]
    V.append([0, 0, -.06])
    F = []
    for k in range(seg):
        F.append([0, 1 + k, 1 + (k + 1) % seg])
    for r in range(rings):
        a, b = 1 + r * seg, 1 + (r + 1) * seg
        for k in range(seg):
            k2 = (k + 1) % seg
            F += [[a + k, b + k, b + k2], [a + k, b + k2, a + k2]]
    last = 1 + rings * seg
    F += [[last + (k + 1) % seg, last + k, len(V) - 1] for k in range(seg)]
    return np.array(V, float), np.array(F)


def _protos(quality):
    name = "P992_FX_BeadShapes"
    c = bpy.data.collections.get(name)
    if c is None:
        c = bpy.data.collections.new(name)               # not linked to the scene: only instanced
    seg, rings = (20, 6) if quality == "final" else (12, 4)
    rng = np.random.default_rng(4)
    mat = bpy.data.materials.get("P992_FX_Water") or water_material()
    for i in range(PROTOTYPES):
        n = f"P992_FX_bead_{i}"
        o = bpy.data.objects.get(n) or bpy.data.objects.new(n, bpy.data.meshes.new(n))
        if n not in c.objects:
            c.objects.link(o)
        v, f = _prototype(i, seg, rings, rng)
        set_mesh(o.data, v, f)
        if not o.data.materials:
            o.data.materials.append(mat)
    return c


def _instancer(protos):
    ng = bpy.data.node_groups.get("P992_FX_BeadInstancer")
    if ng:
        return ng
    ng = bpy.data.node_groups.new("P992_FX_BeadInstancer", "GeometryNodeTree")
    ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    N, L = ng.nodes, ng.links.new

    def attr(name, typ):
        a = N.new("GeometryNodeInputNamedAttribute"); a.data_type = typ; a.inputs[0].default_value = name
        return next(s for s in a.outputs if s.enabled and s.name == "Attribute")
    gi, go = N.new("NodeGroupInput"), N.new("NodeGroupOutput")
    ci = N.new("GeometryNodeCollectionInfo"); ci.inputs["Collection"].default_value = protos
    ci.inputs["Separate Children"].default_value = True; ci.inputs["Reset Children"].default_value = True
    ip = N.new("GeometryNodeInstanceOnPoints")
    ip.inputs["Pick Instance"].default_value = True
    L(gi.outputs[0], ip.inputs["Points"]); L(ci.outputs[0], ip.inputs["Instance"])
    L(attr("shape", "INT"), ip.inputs["Instance Index"])
    L(attr("rot", "FLOAT_VECTOR"), ip.inputs["Rotation"]); L(attr("size", "FLOAT_VECTOR"), ip.inputs["Scale"])
    L(ip.outputs[0], go.inputs[0])
    return ng


def _euler(z, x):
    """XYZ euler angles of frames whose columns are (x, z cross x, z)."""
    y = np.cross(z, x)
    return np.stack([np.arctan2(y[:, 2], z[:, 2]), np.arcsin(np.clip(-x[:, 2], -1, 1)), np.arctan2(x[:, 1], x[:, 0])], 1)


def build(state, surface, anchor=None, quality="draft", design_speed=None, name="P992_FX_beads", region=None):
    """surface: surface.Surface of the car. anchor: object the beads ride on (P992_Body).
    design_speed: fastest speed of the shot; airflow strips the biggest beads above about 60 km/h.
    region: optional ((x0,y0,z0),(x1,y1,z1)) to spend the budget on what the camera sees."""
    o = bpy.data.objects.get(name)
    if o is None:
        o = bpy.data.objects.new(name, bpy.data.meshes.new(name)); collection().objects.link(o)
    o["p992_layer"] = "beads"; o["p992_beads"] = 0
    o.data.clear_geometry()
    if state.wetness < .1 or not state.on("beads"):
        return o
    v = state.speed if design_speed is None else design_speed
    rng = np.random.default_rng([state.seed, 31])
    w = np.ones(len(surface.t))
    if region is not None:
        c = surface.v[surface.t].mean(1)
        w = np.all((c > region[0]) & (c < region[1]), 1).astype(float)
    area = float((surface.area * surface.wet * w).sum())
    n = int(min(area * PER_M2[quality] * (.35 + .65 * state.wetness), CAP[quality]))
    # downward faces hold far fewer beads, so do not spend samples there
    p, nrm, tri = surface.sample(n, rng, w * np.clip(surface.n[:, 2] * .6 + .65, .08, 1.0))
    if len(p) == 0:
        return o
    ok, nrm = surface.open_side(p, nrm)
    p, nrm = p[ok], nrm[ok]
    ex = surface.exposure(p, nrm, rain_direction(state, max(v * .5, 0)))
    keep = rng.random(len(p)) < ex * np.where(nrm[:, 2] < -.2, .15, 1.0)
    p, nrm, ex = p[keep], nrm[keep], ex[keep]
    n = len(p)
    # power law with many small beads; steep and fast surfaces cannot hold the large ones
    q = 2.4; u = rng.random(n)
    slope = np.sqrt(np.clip(1 - nrm[:, 2] ** 2, 0, 1))
    top = np.clip(DMAX - 1.2 * slope - .045 * max(v - 16, 0) * (1 + nrm[:, 1] * .0), 1.6, DMAX)
    a, b = DMIN ** (1 - q), top ** (1 - q)
    d = (a + u * (b - a)) ** (1 / (1 - q))
    order = np.argsort(-d); p, nrm, d, slope = p[order], nrm[order], d[order], slope[order]
    keep = _separate(p, d * 1e-3)
    p, nrm, d, slope = p[keep], nrm[keep], d[keep], slope[keep]
    n = len(p)
    # sag axis: downhill plus airflow, tangent to the surface
    pull = np.array([0, -min(v / 20, 1.5), -1.0])
    tx = pull - (nrm @ pull)[:, None] * nrm
    ln = np.linalg.norm(tx, axis=1); weak = ln < .05
    tx[weak] = np.cross(nrm[weak], [0, 1, 0]) + 1e-6
    tx /= np.linalg.norm(tx, axis=1)[:, None]
    # orthogonalise again after the fallback
    tx -= (tx * nrm).sum(1)[:, None] * nrm; tx /= np.linalg.norm(tx, axis=1)[:, None]
    R, t = anchor_transform(anchor)
    me = o.data
    me.vertices.add(n); me.vertices.foreach_set("co", (p @ R.T + t).astype(np.float32).ravel())
    size = np.repeat((d * 1e-3)[:, None], 3, 1)
    size[:, 0] *= 1 + .28 * slope * np.clip(d / 3, 0, 1); size[:, 2] *= rng.uniform(.88, 1.05, n)
    shape = np.clip((d / DMAX * PROTOTYPES).astype(int), 0, PROTOTYPES - 1)
    rot = _euler(nrm @ R.T, tx @ R.T)
    for nm, typ, arr in (("shape", "INT", shape.astype(np.int32)), ("rot", "FLOAT_VECTOR", rot), ("size", "FLOAT_VECTOR", size)):
        at = me.attributes.new(nm, typ, "POINT")
        at.data.foreach_set("vector" if typ == "FLOAT_VECTOR" else "value", np.asarray(arr, np.int32 if typ == "INT" else np.float32).ravel())
    if anchor is not None:
        o.parent = anchor; o.matrix_parent_inverse.identity()
    if "beads" not in o.modifiers:
        o.modifiers.new("beads", "NODES")
    o.modifiers["beads"].node_group = _instancer(_protos(quality))
    # paint under a lens still has to receive light
    o.visible_shadow = False; o.visible_diffuse = False
    o["p992_beads"] = n; o["p992_bead_mm"] = [float(d.min()), float(np.median(d)), float(d.max())]
    return o


def _separate(p, d):
    """Largest first: reject beads that overlap a bigger one (they would have merged)."""
    cell = DMAX * 1e-3
    grid, keep = {}, np.zeros(len(p), bool)
    ij = np.floor(p / cell).astype(int)
    for i in range(len(p)):
        a, b, c = ij[i]
        near = (j for x in (-1, 0, 1) for y in (-1, 0, 1) for z in (-1, 0, 1) for j in grid.get((a + x, b + y, c + z), ()))
        if all(((p[i] - p[j]) ** 2).sum() > (.54 * (d[i] + d[j])) ** 2 for j in near):
            keep[i] = True; grid.setdefault((a, b, c), []).append(i)
    return keep
