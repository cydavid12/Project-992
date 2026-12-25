"""Elysium, what gives the floating masses their scale: hanging vines and roots, mist where the falls break up, birds round the near masses."""
import math
import bpy
import numpy as np


def _world(ob, p):
    s = ob.scale[0]; a = ob.rotation_euler.z; c, s_ = math.cos(a), math.sin(a); q = p * s
    return np.c_[q[:, 0] * c - q[:, 1] * s_, q[:, 0] * s_ + q[:, 1] * c, q[:, 2]] + np.array(ob.location)


def _curtain(name, g, n, length, spread, leafy):
    """A handful of hanging strands: three-sided stems that thin out, with clumps of leaves when leafy."""
    V, F, C = [], [], []
    for _ in range(n):
        x0, y0 = g.normal(0, spread / 2.5, 2); L = length * g.uniform(.3, 1.); r0 = g.uniform(.10, .22) * (1.6 if not leafy else 1.); seg = 8
        t = np.linspace(0, 1, seg + 1); dx, dy = (np.cumsum(g.normal(0, .028 * L, seg + 1)) * t for _ in range(2)); o = len(V)
        for k in range(seg + 1):
            r = r0 * (1 - .82 * t[k]); V += [(x0 + dx[k] + r * math.cos(a), y0 + dy[k] + r * math.sin(a), -L * t[k]) for a in (0, 2.094, 4.189)]; C += [0.] * 3
        F += [(o + 3 * k + j, o + 3 * k + (j + 1) % 3, o + 3 * k + 3 + (j + 1) % 3, o + 3 * k + 3 + j) for k in range(seg) for j in range(3)]
        for _ in range(int(L * 1.5) if leafy else 0):
            q = g.uniform(.02, 1) ** .8; k = min(int(q * seg), seg - 1); c = np.array([x0 + dx[k], y0 + dy[k], -L * q]) + g.normal(0, .25, 3); s = g.uniform(.35, .8); a, b = g.normal(0, 1, 3), g.normal(0, 1, 3); a /= np.linalg.norm(a); b /= np.linalg.norm(b)
            o = len(V); V += [tuple(c - a * s), tuple(c + b * s * .6), tuple(c + a * s), tuple(c - b * s * .6)]; C += [1.] * 4; F.append((o, o + 1, o + 2, o + 3))
    me = bpy.data.meshes.new(name); me.from_pydata(V, [], F); me.attributes.new("leaf", "FLOAT", "POINT").data.foreach_set("value", np.array(C, "f4"))
    return me


def dress(col, masses, seed=31):
    """Vines over the rims and bare roots under the bellies of all floating masses. A few shared meshes, many placements."""
    g = np.random.default_rng(seed); m = bpy.data.materials.new("ELY_Vine"); m.use_nodes = True; t = m.node_tree; b = t.nodes["Principled BSDF"]; b.inputs["Roughness"].default_value = .75
    at = t.nodes.new("ShaderNodeAttribute"); at.attribute_name = "leaf"; oi = t.nodes.new("ShaderNodeObjectInfo"); mx = t.nodes.new("ShaderNodeMix"); mx.data_type = "RGBA"; hs = t.nodes.new("ShaderNodeHueSaturation")
    mx.inputs[6].default_value = (.050, .036, .024, 1); mx.inputs[7].default_value = (.040, .075, .022, 1); t.links.new(at.outputs["Fac"], mx.inputs[0]); t.links.new(mx.outputs[2], hs.inputs["Color"])
    mr = t.nodes.new("ShaderNodeMapRange"); mr.inputs["To Min"].default_value = .55; mr.inputs["To Max"].default_value = 1.35; t.links.new(oi.outputs["Random"], mr.inputs["Value"]); t.links.new(mr.outputs[0], hs.inputs["Value"]); t.links.new(hs.outputs[0], b.inputs["Base Color"])
    vines = [_curtain(f"ELY_Vine{i}", g, 11, 26., 9., True) for i in range(3)]; roots = [_curtain(f"ELY_HangRoot{i}", g, 7, 46., 7., False) for i in range(2)]
    for me in vines + roots:
        me.materials.append(m)
    n_obj = 0
    for i, (ob, md) in enumerate(masses):
        v, n = md.verts, md.normals(); sz = ob.scale[0]; zt = np.percentile(v[:, 2], 55)
        for kind, ok, cnt in ((vines, np.flatnonzero((n[:, 2] < .12) & (n[:, 2] > -.55) & (v[:, 2] > zt - 22)), int(56 + 22 * sz)), (roots, np.flatnonzero((n[:, 2] < -.5) & (v[:, 2] < zt - 15)), int(18 + 6 * sz))):
            if not len(ok):
                continue
            k = g.choice(ok, min(cnt, len(ok)), replace=False); P = _world(ob, v[k] + n[k] * .4)
            for p in P:
                o = bpy.data.objects.new(f"ELY_Hang_{i:02d}_{n_obj:04d}", kind[g.integers(len(kind))]); s = sz ** .62 * g.uniform(.6, 1.5); o.location = p; o.scale = (s, s, s * g.uniform(.8, 1.3)); o.rotation_euler.z = g.uniform(0, 6.28); col.objects.link(o); n_obj += 1
    return n_obj


def mists(falls, col):
    """Where each fall has broken up, a soft body of mist that keeps rolling. Three crossed sheets per fall."""
    m = bpy.data.materials.new("ELY_FallMist"); m.use_nodes = True; t = m.node_tree; t.nodes.clear(); N, ln = t.nodes, t.links.new

    def mth(op, a, b=None):
        q = N.new("ShaderNodeMath"); q.operation = op
        for k, s in enumerate((a, b)):
            if s is None: continue
            if isinstance(s, (int, float)): q.inputs[k].default_value = s
            else: ln(s, q.inputs[k])
        return q.outputs[0]

    def rng(x, a, b, lo=0., hi=1.):
        q = N.new("ShaderNodeMapRange"); q.interpolation_type = "SMOOTHSTEP"; ln(x, q.inputs["Value"])
        for k, s in zip(("From Min", "From Max", "To Min", "To Max"), (a, b, lo, hi)):
            q.inputs[k].default_value = s
        return q.outputs[0]
    uv = N.new("ShaderNodeUVMap"); sp = N.new("ShaderNodeSeparateXYZ"); ln(uv.outputs[0], sp.inputs[0]); u, v = sp.outputs[0], sp.outputs[1]; tx = []
    for sc, n in (((.9, .5, 1), 1), ((2.1, 1.3, 1), 2)):
        mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = sc; ln(uv.outputs[0], mp.inputs[0]); i = N.new("ShaderNodeTexImage"); i.image = falls.im2; i.interpolation = "Cubic"; ln(mp.outputs[0], i.inputs[0]); tx.append(i.outputs[0]); falls.maps.append((mp, n))
    s = mth("ADD", mth("MULTIPLY", tx[0], .65), mth("MULTIPLY", tx[1], .35))
    a = mth("MULTIPLY", rng(s, .40, .66), mth("MULTIPLY", rng(mth("ABSOLUTE", mth("SUBTRACT", u, .5)), .5, .12), mth("MULTIPLY", rng(v, 0., .22), rng(v, 1., .38)))); a = mth("MULTIPLY", a, .62)
    d, l, tr = N.new("ShaderNodeBsdfDiffuse"), N.new("ShaderNodeBsdfTranslucent"), N.new("ShaderNodeBsdfTransparent"); d.inputs[0].default_value = l.inputs[0].default_value = (.90, .92, .94, 1)
    x = N.new("ShaderNodeMixShader"); x.inputs[0].default_value = .5; ln(d.outputs[0], x.inputs[1]); ln(l.outputs[0], x.inputs[2]); y = N.new("ShaderNodeMixShader"); ln(a, y.inputs[0]); ln(tr.outputs[0], y.inputs[1]); ln(x.outputs[0], y.inputs[2])
    o = N.new("ShaderNodeOutputMaterial"); ln(y.outputs[0], o.inputs[0]); out = []
    for ob in [o_ for o_ in col.objects if o_.name.startswith("ELY_Fall_")]:
        me = ob.data; p = np.empty(len(me.vertices) * 3, "f4"); me.vertices.foreach_get("co", p); p = p.reshape(-1, 3); z0, z1 = p[:, 2].min(), p[:, 2].max(); h = z1 - z0; low = p[p[:, 2] < z0 + .22 * h]
        c = low.mean(0); w = max(np.ptp(low[:, 0]), np.ptp(low[:, 1])) * 1.25 + .12 * h; hh = .42 * h; zb = z0 - .04 * h; V, F, UV = [], [], []
        for k, a_ in enumerate((0., 1.05, 2.09)):
            e = np.array([math.cos(a_), math.sin(a_), 0]) * w / 2; q = len(V); V += [tuple(c * [1, 1, 0] - e + [0, 0, zb]), tuple(c * [1, 1, 0] + e + [0, 0, zb]), tuple(c * [1, 1, 0] + e + [0, 0, zb + hh]), tuple(c * [1, 1, 0] - e + [0, 0, zb + hh])]
            F.append((q, q + 1, q + 2, q + 3)); UV += [(.13 * k, .31 * k), (1 + .13 * k, .31 * k), (1 + .13 * k, 1 + .31 * k), (.13 * k, 1 + .31 * k)]
        mm = bpy.data.meshes.new(ob.name.replace("Fall", "FallMist")); mm.from_pydata(V, [], F); mm.uv_layers.new(name="UVMap").data.foreach_set("uv", np.array(UV, "f4").ravel()); mm.materials.append(m)
        mo = bpy.data.objects.new(mm.name, mm); col.objects.link(mo); mo.visible_shadow = False; out.append(mo)
    return out


def flocks(sc, life):
    """Large gliding birds round the two nearest masses: at a kilometre each is a few pixels, which is what tells the eye how big the rock is."""
    out = []
    for i, n, span, lift, radii, off, phase, seed in ((0, 11, 2.7, 24., (185., 150.), 0., .34, 8), (1, 13, 3.1, 40., (150., 95.), 300., .71, 9), (3, 9, 2.9, 30., (140., 90.), 190., .12, 10)):
        if i >= len(sc.masses):
            continue
        ob = sc.masses[i][0]; c = np.array(ob.location); a = ob.rotation_euler.z + 1.1 * i
        fl = life.Flock(sc.life, c[:2] + off * np.array([math.cos(a), math.sin(a)]), radii, c[2] + lift, n=n, seed=seed, span=span, phase=phase, turn=a); fl.t0 = 360 if sc.clip == "arrival" else 0; out.append(fl)
    return out
