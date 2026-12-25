"""Local changes to shared materials (made on this file's copies in memory, never in World/)."""
import bpy
from terrain_mat import NT


def _principled(m):
    return next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)


def _src(sock):
    return sock.links[0].from_socket if sock.links else tuple(sock.default_value)[:3]


def land(m):
    """Far rock: snow caught on ledges and gullies, darker wet faces, and less relief than a pixel can hold."""
    b = _principled(m); nt = NT(m.node_tree); p = nt("ShaderNodeTexCoord", "Object"); dist = nt("ShaderNodeCameraData", 2); rock = nt.m("MAXIMUM", nt.attr("rock"), nt.attr("scree"))
    nz = nt("ShaderNodeSeparateXYZ", 2, None, _0=nt("ShaderNodeNewGeometry", 1))
    N = lambda sx, sz, d=5., seed=0.: nt("ShaderNodeTexNoise", 0, None, Vector=nt("ShaderNodeVectorMath", 0, dict(operation="MULTIPLY_ADD"), _0=p, _1=(1 / sx, 1 / sx, 1 / sz), _2=(seed, seed, seed)), Scale=1.0, Detail=d, Roughness=.62)
    ledge, gully, tone, fine = N(70, 16, 6., 3.), N(26, 210, 6., 8.), N(240, 120, 5., 1.), N(9, 5, 5., 5.)
    c = nt.v("MULTIPLY", _src(b.inputs["Base Color"]), nt.col(nt.ramp(tone, .32, .68), (.50, .52, .58), (1.12, 1.04, .94)))
    q = nt.add(nt.add(nt.mul(ledge, .8), nt.mul(gully, .75)), nt.add(nt.mul(fine, .35), nt.mul(nz, .55)))
    f = nt.mul(nt.mul(nt.ramp(q, 1.17, 1.33), rock), nt.ramp(dist, 60, 300, .55, 1.0))
    c0 = _src(b.inputs["Base Color"]); keep = nt.m("SUBTRACT", 1.0, rock); base = nt.col(rock, c0, c); green = nt.m("MINIMUM", nt.mul(nt.add(nt.attr("grass"), nt.attr("moss")), 3.0), 1.0); snowy = nt.col(green, nt.col(f, base, (.79, .825, .87)), (.80, .83, .87)); m.node_tree.links.new(snowy, b.inputs["Base Color"])
    bump = b.inputs["Normal"].links[0].from_node; m.node_tree.links.new(nt.ramp(dist, 120, 1100, .85, .16), bump.inputs["Strength"])
    # open snow near the road: wind ridges, old ski lines and fine grain instead of a smooth clay surface
    q = nt("ShaderNodeVectorRotate", 0, dict(rotation_type="Z_AXIS"), Vector=p, Angle=.35); near = nt.mul(nt.ramp(dist, 25, 420, 1.0, 0.0), nt.sub(1.0, rock))
    rid = nt("ShaderNodeTexNoise", 0, None, Vector=nt.v("MULTIPLY", q, (.16, 1.9, .6)), Scale=1.0, Detail=5., Roughness=.62, Distortion=.8)
    grain = nt("ShaderNodeTexNoise", 0, None, Vector=p, Scale=260., Detail=2., Roughness=.5)
    sk = nt("ShaderNodeVectorRotate", 0, dict(rotation_type="Z_AXIS"), Vector=p, Angle=-.6); sx = nt("ShaderNodeSeparateXYZ", None, None, _0=sk)
    wave = nt.add(sx.outputs[0], nt.mul(nt.m("SINE", nt.mul(sx.outputs[1], .09)), 7.0)); lane = nt("ShaderNodeTexNoise", 0, None, Vector=nt.v("MULTIPLY", sk, (.012, .004, .0)), Scale=1.0, Detail=1.)
    ski = nt.mul(nt.ramp(nt.m("ABSOLUTE", nt.sub(nt.m("PINGPONG", wave, 9.0), 4.5)), .0, .09, 1.0, 0.0), nt.ramp(lane, .55, .60))
    h = nt.add(nt.mul(nt.m("ABSOLUTE", nt.sub(rid, .5)), -.22), nt.add(nt.mul(grain, .002), nt.mul(ski, -.03)))
    b2 = nt("ShaderNodeBump", 0, None, Strength=nt.mul(near, 1.0), Distance=1.0, Height=h, Normal=bump.outputs[0]); m.node_tree.links.new(b2, b.inputs["Normal"])


def road(m, mouths=()):
    """Cleared winter road: grey salt film, darker tyre tracks, frozen slush by the edges and between the wheels. World-fixed, so it meets the leads."""
    b = _principled(m); nt = NT(m.node_tree); links = m.node_tree.links
    u = nt.m("ABSOLUTE", nt("ShaderNodeSeparateXYZ", 0, None, _0=nt("ShaderNodeUVMap", 0))); p = nt("ShaderNodeNewGeometry", 0); open_ = nt.sub(1.0, nt.attr("cover"))
    for x, y, z in mouths:                                                # slush and wet tracks are carried some way under the roof and thin out
        open_ = nt.m("MAXIMUM", open_, nt.ramp(nt("ShaderNodeVectorMath", 1, dict(operation="DISTANCE"), _0=p, _1=(x, y, z)), 3, 42, .85, 0))
    N = lambda s, d=4., r=.6: nt("ShaderNodeTexNoise", 0, None, Vector=p, Scale=s, Detail=d, Roughness=r)
    big, mid, fine = N(.09, 3.), N(.8, 5., .65), N(9., 4., .7)
    wander = nt.mul(nt.sub(big, .5), .5); v = nt.add(u, wander)
    g = lambda c, w: nt.m("EXPONENT", nt.mul(nt.m("POWER", nt.m("DIVIDE", nt.sub(v, c), w), 2.0), -1.0))
    track = nt.m("MINIMUM", nt.add(g(.80, .27), g(2.40, .27)), 1.0)
    n = nt.add(nt.add(nt.mul(mid, .55), nt.mul(fine, .25)), nt.mul(big, .30))
    salt = nt.mul(nt.ramp(n, .46, .74, .0, .20), nt.sub(1.0, nt.mul(track, .9)))
    edge = nt.ramp(nt.add(u, nt.mul(nt.sub(n, .55), 1.5)), 3.10, 3.45); mid_line = nt.mul(nt.ramp(nt.add(nt.m("MULTIPLY", u, -1.0), nt.mul(nt.sub(n, .55), 1.2)), -.12, .12), .8)
    crown = nt.mul(g(1.60, .20), nt.ramp(nt.add(nt.mul(mid, .6), nt.mul(big, .5)), .50, .62))
    slush = nt.m("MAXIMUM", nt.m("MAXIMUM", edge, mid_line), nt.mul(crown, .85)); c = nt.col(nt.mul(salt, open_), _src(b.inputs["Base Color"]), (.30, .305, .31)); damp = nt.mul(nt.mul(track, open_), nt.ramp(big, .36, .52))
    c = nt.scale(c, nt.lerp(damp, .72, .30)); f = nt.mul(slush, open_); c = nt.col(f, c, nt.col(nt.ramp(fine, .35, .7), (.42, .42, .42), (.76, .79, .83))); links.new(c, b.inputs["Base Color"])
    r0 = b.inputs["Roughness"]; r = r0.links[0].from_socket if r0.links else r0.default_value; links.new(nt.lerp(f, nt.lerp(damp, r, .12), .78), r0)


def apply(mouths=()):
    done = []
    for m in bpy.data.materials:
        if not m.node_tree or not _principled(m): continue
        if m.name.startswith("P992_Terrain_"): land(m); done.append(m.name)
        elif m.name.startswith("W992_Asphalt") or m.name in ("W992_PaintWhite", "W992_PatchAsphalt"): road(m, mouths); done.append(m.name)
    return done
