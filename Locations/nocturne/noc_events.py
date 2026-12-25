"""Rare moments of Nocturne, added to the unchanged loop (Tools/SCENE_API.md, patches). Opened only when a build asks for events.
Every event is a function add_<id>(place, f0, frames) that returns pose(time s, on, camera position, lap shift). Times come from render_events.json."""
import json, math, os
import bpy
import numpy as np
from mathutils import Matrix, Vector
import kit, noc_forms, noc_place, plan
from kit import B, inst

P, N = plan.LAP, plan.FRAMES
HERE = os.path.dirname(os.path.abspath(__file__))


def sm(a, b, x):
    t = min(1., max(0., (x - a) / (b - a))); return t * t * (3 - 2 * t)


def add(place, ids):
    with open(os.path.join(HERE, "render_events.json")) as f:
        table = {e["id"]: e for e in json.load(f)}
    place.event_movers, run = [], []
    for i in ids:
        e = table[i]; n = (e["f1"] - e["f0"]) % N; run.append((e["f0"], n, globals()["add_" + i.replace("-", "_")](place, e["f0"], n)))
    place.sc.cycles.transparent_max_bounces = max(place.sc.cycles.transparent_max_bounces, 40)
    base = place.frame

    def frame(f):
        out = base(f); c = np.array(place.cam.matrix_world.translation)
        for f0, n, pose in run:
            q = (f - f0) % N; pose(q / 30., 3 <= q < n - 3, c, q)
        bpy.context.view_layer.update(); return out
    place.frame = frame; frame(table[ids[0]]["f0"])


def show(obs, on):
    for o in obs: o.hide_render = not bool(on)


def additive(name, build):
    """Light in the air: emission over full transparency, never a light source for sampling, unseen by the road."""
    m, k, _ = kit.new_mat(name, False); col, st = build(k)
    kit.output(m, k, k.n("ShaderNodeAddShader", i0=k.n("ShaderNodeEmission", Color=col, Strength=st), i1=k.n("ShaderNodeBsdfTransparent"))); m.cycles.emission_sampling = "NONE"; return m


def value(m, name):
    return m.node_tree.nodes[name].outputs[0]


def level(k, name="Level", v=0.):
    n = k.t.nodes.new("ShaderNodeValue"); n.name = name; n.outputs[0].default_value = v; return n.outputs[0]


def private(o):
    o.visible_shadow = o.visible_diffuse = o.visible_glossy = o.visible_transmission = False; return o


# ------------------------------------------------------------------------------------------------ figure in lightning
def add_ledge_figure(place, f0, n):
    """Hooded figure on the corner of the granite block; two flashes behind the cloud ahead show it against the sky."""
    import heroes
    at = (-18.9, plan.MOUTH_OUT - .16, 7.0 + 1.1 + .16)
    r = heroes.add_event("ledge_watcher", place.live, anchor=dict(pos=at, heading=math.pi), t0=0., fps=30, frame_start=1, seed=4, rim=.5)
    obs = list(r["objects"]); base = {o: o.location.y for o in obs if o.parent is None}; rel = [o for o in obs]
    def mat(k):
        d = k.vm("NORMALIZE", k.vm("SCALE", k.n("ShaderNodeNewGeometry").outputs["Incoming"], scale=-1.)); s = k.n("ShaderNodeSeparateXYZ", i0=d).outputs
        q = k.math("DIVIDE", 1., k.math("ADD", k.math("MAXIMUM", s[2], 0.), .16)); p = k.n("ShaderNodeCombineXYZ", X=k.math("MULTIPLY", s[0], q), Y=k.math("MULTIPLY", s[1], q), Z=0.).outputs[0]
        cl = k.noise(k.vm("ADD", p, k.vm("SCALE", k.n("ShaderNodeTexNoise", Vector=p, Scale=.9, Detail=2.).outputs[1], scale=.8)), .75, 7., .58)
        c = k.n("ShaderNodeCombineXYZ", X=level(k, "CX", -.2), Y=level(k, "CY", .95), Z=.13).outputs[0]
        a = k.math("DIVIDE", k.vm("LENGTH", k.vm("SUBTRACT", d, c)), .42)
        g = k.math("POWER", math.e, k.math("MULTIPLY", k.math("MULTIPLY", a, a), -1.))
        return (.62, .74, 1., 1), k.math("MULTIPLY", k.math("MULTIPLY", g, k.ramp(cl, .34, .68, .10, 1.)), level(k))
    m = additive("NOC_EV_Flash", mat); b = B(); R = 700.       # inside of a far drum: buildings and the figure stand before it
    V = [(R * math.sin(t), R * math.cos(t), z) for z in (0., 420.) for t in np.linspace(-1.1, 1.1, 33)]; b.add(V, [(i, i + 1, 34 + i, 33 + i) for i in range(32)], "NOC_Black")
    o = private(b.obj("NOC_EV_Flash", place.live)); o.data.materials[0] = m
    lamp = place.lamp("ev_flash", "AREA", (0, 0, 0), (.70, .80, 1.), 0., 8., aim=(0, -1, -.12), parent=None, gloss=False); place.lamps.pop()
    lamp.light_linking.receiver_collection = bpy.data.collections.new("NOC_EV_Fig")
    for q in obs:
        if q.type == "MESH": lamp.light_linking.receiver_collection.objects.link(q)
    hits = ((3.9, .55, -.30), (7.3, 1., -.12), (7.75, .55, -.05), (9.6, .4, -.45))     # seconds, strength, bearing
    start = f0
    def pose(t, on, c, q):
        sh = round((c[1] + 40. - at[1]) / P + .49) * P if c[1] > at[1] + 6 else 0.
        bpy.context.scene.frame_set(bpy.context.scene.frame_current)
        fr = int(q) + 1; e = 0.; cx = -.2
        for t0, g, x in hits:
            u = t - t0; w = g * (sm(0, .04, u) * math.exp(-max(0., u - .05) / .13) if 0 <= u < 1.4 else 0.)
            if w > e: cx = x
            e = max(e, w)
        o.location = (c[0], c[1], 0.); value(m, "Level").default_value = .85 * e; value(m, "CX").default_value = cx; o.hide_render = not (on and e > .004)
        lamp.location = (at[0] + 9., at[1] + sh + 12., 15.); lamp.rotation_quaternion = Vector((-9., -12., -6.)).to_track_quat("-Z", "Y"); lamp.data.energy = 26000. * e; lamp.hide_render = not on
        for x in obs:
            if x.type == "LIGHT": x.hide_render = not on
    place._figure = (obs, base, at)
    def outer(t, on, c, q):
        # the performer's own keys run on Blender frames 1..n: play them at this frame, then come back to the scene's frame
        sc = bpy.context.scene; now = sc.frame_current; held = {o: (tuple(o.location), o.hide_render) for o in ()}
        for x in rel:
            shift_keys(x, now - (int(q) + 1))
        sc.frame_set(now); pose(t, on, c, q)
        if not on: show(obs, False)
    return outer


def shift_keys(o, k):
    """Move an object's (and its mesh's) stored animation so that its first frame falls k frames later than built."""
    for d in (o, o.data, getattr(o.data, "shape_keys", None)):
        ad = getattr(d, "animation_data", None) if d is not None else None
        a = ad.action if ad else None
        if a is None: continue
        was = a.get("noc_shift", 0)
        if was == k: continue
        for fc in curves(a):
            n = len(fc.keyframe_points); co = np.empty(2 * n, np.float32)
            for at in ("co", "handle_left", "handle_right"):
                fc.keyframe_points.foreach_get(at, co); co[::2] += k - was; fc.keyframe_points.foreach_set(at, co)
            fc.update()
        a["noc_shift"] = k


def curves(a):
    if hasattr(a, "fcurves"): return list(a.fcurves)
    return [c for l in a.layers for s in l.strips for b in s.channelbags for c in b.fcurves]


# ------------------------------------------------------------------------------------------------ the hour strikes
def add_tower_strikes(place, f0, n):
    """The clock over the bend strikes four: the belfry lamp swells with every stroke, the dial answers, light runs down the stone."""
    at, to, H = noc_place.TOWERS[0]; import buildings
    M = Matrix.Translation(at) @ Matrix.Rotation(buildings.face(at[0], at[1], *to), 4, "Z") @ Matrix.Translation((0, 4.5, 0)); L = []
    for i in (0, 1, 3):
        R = M @ Matrix.Rotation(math.pi / 2 * i, 4, "Z")
        for x in (-2.0, 2.0):
            p, q = R @ Vector((x, -2.7, H * .80)), R @ Vector((x, -9., H * .79)); L.append((place.lamp(f"ev_bell{i}{x}", "AREA", p, (1., .62, .28), 0., 1.6, aim=q - p, gloss=False), 1500.)); place.lamps.pop()
        p, q = R @ Vector((0, -9.5, H * .60)), R @ Vector((0, -4.5, H * .66)); L.append((place.lamp(f"ev_dial{i}", "SPOT", p, (1., .72, .40), 0., .5, aim=q - p, cone=75, gloss=False), 5200.)); place.lamps.pop()
    glow = bpy.data.materials["NOC_LampWarm"].copy(); glow.name = "NOC_EV_Bell"; b = B()
    for i in (0, 1, 3):
        R = M @ Matrix.Rotation(math.pi / 2 * i, 4, "Z")
        for x in (-2.0, 2.0):
            b.add([tuple(R @ Vector((x + u, -3.7, H * .72 + v))) for u, v in ((-.92, 1.5), (.92, 1.5), (.92, H * .13), (-.92, H * .13))], [(0, 1, 2, 3)], "NOC_LampWarm")
    o = private(b.obj("NOC_EV_Bell", place.live)); o.data.materials[0] = glow; bs = next(k for k in glow.node_tree.nodes if k.type == "BSDF_PRINCIPLED")
    def pose(t, on, c, q):
        e = 0.
        for t0 in (.5, 2.1, 3.7, 5.3):
            u = t - t0; e = max(e, sm(0, .10, u) * math.exp(-max(0., u - .1) / .62) if u > 0 else 0.)
        e *= 1 - sm(n / 30. - .9, n / 30. - .25, t); on = on and e > .003
        for l, w in L: l.data.energy = w * e; l.hide_render = not on
        bs.inputs["Emission Strength"].default_value = 5. * e; o.hide_render = not on
    return pose


# ------------------------------------------------------------------------------------------------ bats and the moon
def add_moon_bats(place, f0, n):
    """The cloud thins over the river, the moon stands in the gap for a few seconds and a stream of bats crosses it."""
    import heroes
    az, el, R = math.radians(-13.), math.radians(12.2), 690.; d = Vector((math.sin(az) * math.cos(el), math.cos(az) * math.cos(el), math.sin(el)))
    r0 = R * math.tan(math.radians(1.05))
    def moon(k):
        s = k.n("ShaderNodeSeparateXYZ", i0=k.n("ShaderNodeTexCoord").outputs["Object"]).outputs; p = k.n("ShaderNodeCombineXYZ", X=k.math("DIVIDE", s[0], r0), Y=k.math("DIVIDE", s[1], r0), Z=0.).outputs[0]; r = k.vm("LENGTH", p)
        disc = k.ramp(r, .97, 1.02, 1., 0.); sea = k.ramp(k.noise(p, 1.35, 5., .55), .42, .60, 1., .55); cr = k.ramp(k.noise(p, 6., 5., .7), .35, .7, .85, 1.12)
        lv = level(k); veil = k.ramp(k.noise(k.n("ShaderNodeCombineXYZ", X=k.math("ADD", k.math("MULTIPLY", p_x(k, p), .55), level(k, "Drift")), Y=k.math("MULTIPLY", p_y(k, p), 1.3), Z=2.).outputs[0], .8, 6., .6), .34, .66, .16, 1.)
        halo = k.math("ADD", k.math("MULTIPLY", k.math("POWER", math.e, k.math("MULTIPLY", r, -.62)), .085), k.math("MULTIPLY", k.math("POWER", math.e, k.math("MULTIPLY", r, -.20)), .020)); halo = k.math("MULTIPLY", halo, k.ramp(r, 9., 13., 1., 0.))
        body = k.math("MULTIPLY", k.math("MULTIPLY", disc, k.math("MULTIPLY", sea, cr)), .75)
        return (.86, .92, 1., 1), k.math("MULTIPLY", k.math("MULTIPLY", k.math("ADD", body, halo), veil), lv)
    m = additive("NOC_EV_Moon", moon); b = B(); e = r0 * 13.; b.add([(-e, -e, 0), (e, -e, 0), (e, e, 0), (-e, e, 0)], [(0, 1, 2, 3)], "NOC_Black"); o = private(b.obj("NOC_EV_Moon", place.live)); o.data.materials[0] = m; o.rotation_mode = "QUATERNION"; o.rotation_quaternion = d.to_track_quat("Z", "Y")
    r = heroes.add_event("bats", place.live, anchor=dict(pos=(0, 0, 0), heading=math.radians(80)), t0=0., fps=30, frame_start=1, seed=3, n=70, length=60.)
    obs = list(r["objects"]); holder = bpy.data.objects.new("NOC_EV_Bats", None); place.live.objects.link(holder)
    for x in obs:
        if x.parent is None: x.parent = holder
    def pose(t, on, c, q):
        sc = bpy.context.scene
        for x in obs: shift_keys(x, sc.frame_current - (int(q) + 1))
        sc.frame_set(sc.frame_current);
        o.location = Vector(c) + d * R; holder.location = Vector(c) + d * 105. + Vector((0, 0, -1.)); T = n / 30.
        value(m, "Level").default_value = sm(.3, 2.6, t) * (1 - sm(T - 2.6, T - .3, t)); value(m, "Drift").default_value = t * .05; o.hide_render = not on
        if not on: show(obs, False)
    return pose


def p_x(k, p): return k.n("ShaderNodeSeparateXYZ", i0=p).outputs[0]
def p_y(k, p): return k.n("ShaderNodeSeparateXYZ", i0=p).outputs[1]


# ------------------------------------------------------------------------------------------------ armoured car
def add_black_car(place, f0, n):
    """An unmarked matt-black armoured car comes the other way, fast and nearly dark: slab armour, slit windows, big tyres."""
    kit.LIB.update({"NOC_EV_Armour": lambda q: kit.paint(q, (.0065, .0068, .0075), .34, .35, .5, .55, .0012, local=True), "NOC_EV_Slit": lambda q: kit.paint(q, (.002, .003, .004), .05, 0., .1, 1.), "NOC_EV_Tyre": lambda q: kit.paint(q, (.008, .008, .008), .6, 0., .3, .0, .004, local=True),
                    "NOC_EV_LampW": lambda q: kit.glow(q, (.80, .90, 1.), 26., False), "NOC_EV_LampR": lambda q: kit.glow(q, (1., .03, .015), 7., False)})
    A, G = "NOC_EV_Armour", "NOC_EV_Slit"; b = B()
    rows = [(-2.35, .62, 1.02, .80, 1.30), (-2.1, .50, 1.20, .72, 1.42), (-1.0, .42, 1.24, .74, 1.50), (.15, .40, 1.24, .80, 1.46), (.95, .40, 1.23, .95, 1.10), (2.0, .44, 1.18, .84, .96), (2.65, .56, .92, .60, .80)]      # y, sill, half width, half width at top, top
    V = []
    for y, z0, w, wt, z1 in rows: zs = z0 + (min(z1, 1.05) - z0) * .62; V += [(-w * .9, y, z0), (-w, y, zs), (-wt, y, z1), (wt, y, z1), (w, y, zs), (w * .9, y, z0)]
    F = [(6 * i + j, 6 * i + (j + 1) % 6, 6 * i + 6 + (j + 1) % 6, 6 * i + 6 + j)[::-1] for i in range(len(rows) - 1) for j in range(6)]; b.add(V, F + [tuple(range(6)), tuple(range(len(V) - 6, len(V)))[::-1]], A)
    for s in (-1, 1):
        for i, (y0, y1) in enumerate(((-1.95, -1.05), (-.95, .05), (.12, .85))): b.box((s * 1.16, y0, .60), (s * 1.285, y1, .92), A, .03)
        b.add([(s * 1.075, -.9, 1.16), (s * 1.065, .35, 1.16), (s * .885, .25, 1.37), (s * .865, -.8, 1.40)], [(0, 1, 2, 3)[::s]], G)
        for y, r, w in ((1.62, .43, .36), (-1.62, .50, .46)):
            b.lathe([(.18, -w / 2 + .03), (r * .62, -w / 2 + .02), (r * .93, -w / 2), (r, -w / 2 + .05), (r, w / 2 - .05), (r * .93, w / 2), (r * .62, w / 2 - .02), (.18, w / 2 - .03), (.18, -w / 2 + .03)], "NOC_EV_Tyre", (s * 1.06, y, r), 30, "x"); b.lathe([(0, w / 2 * s - .05 * s), (r * .55, w / 2 * s - .04 * s), (r * .60, w / 2 * s - .01 * s)], A, (s * 1.06, y, r), 10, "x", False)
            b.box((s * .82, y - r - .10, r * 1.55), (s * 1.34, y + r + .10, r * 1.55 + .09), A, .03)
        b.box((s * .50, 2.52, .62), (s * .80, 2.68, .665), "NOC_EV_LampW", 0); b.box((s * .62, -2.37, .92), (s * .92, -2.33, .955), "NOC_EV_LampR", 0); b.lathe([(.05, -.25), (.075, .0), (.06, .02)], A, (s * .42, -2.4, .62), 12, "y")
    b.add([(-.80, .90, 1.135), (.80, .90, 1.135), (.70, .24, 1.415), (-.70, .24, 1.415)], [(0, 1, 2, 3)], G); b.box((-.05, .2, 1.12), (.05, .93, 1.44), A, .02); b.box((-1.0, 2.35, .38), (1.0, 2.86, .60), A, .06); b.box((-.95, -2.62, .45), (.95, -2.25, .60), A, .05)
    b.box((-.62, -1.7, 1.42), (.62, -.7, 1.56), A, .04)
    for i in range(6): b.box((-.52, -1.62 + .15 * i, 1.55), (.52, -1.54 + .15 * i, 1.60), A, .01)
    root = bpy.data.objects.new("NOC_EV_BlackCar", None); place.live.objects.link(root); body = inst(b.mesh("NOC_EV_BlackCarBody"), "NOC_EV_BlackCarBody", place.live, parent=root); place.event_movers.append(root)
    lamps = [place.lamp(f"ev_car{s}", "SPOT", (s * .65, 2.75, .64), (.84, .92, 1.), 340., .04, aim=(0, 1, -.075), parent=root, cone=46) for s in (-1, 1)]; mid = f0 + int(n * .62); V0 = 25.
    import traffic
    def pose(t, on, c, q):
        sc = bpy.context.scene; now = sc.frame_current; Y0 = float(np.interp(mid % N, np.arange(3601), place.loopY)) + (P if c[1] > 500 and mid % N < 400 else 0.); root.animation_data_clear(); root.rotation_mode = "XYZ"
        for j in (-1, 0, 1):
            y = Y0 - V0 * ((f0 + q + j) - mid) / 30.; x, yy = place.lane(y, noc_forms.TRAM); x2, y2 = place.lane(y - 1., noc_forms.TRAM); root.location = (x, yy, .0); root.rotation_euler = (0, 0, math.atan2(y2 - yy, x2 - x) - math.pi / 2); root.keyframe_insert("location", frame=now + j); root.keyframe_insert("rotation_euler", frame=now + j)
        traffic._linear(root); sc.frame_set(now); show([body] + lamps, on)
    return pose


# ------------------------------------------------------------------------------------------------ searchlight
def add_searchlight(place, f0, n):
    """A lone searchlight from the docks wanders over the low cloud: soft beam in the rain, a drifting oval on the cloud base."""
    src = Vector((-260., 380., 6.)); top = 210.; b = B(); ring = 40
    V = [(1.1 * math.cos(2 * math.pi * i / ring), 1.1 * math.sin(2 * math.pi * i / ring), 0.) for i in range(ring)] + [(math.cos(2 * math.pi * i / ring), math.sin(2 * math.pi * i / ring), 1.) for i in range(ring)]
    b.add(V, [(i, (i + 1) % ring, ring + (i + 1) % ring, ring + i) for i in range(ring)], "NOC_Black", smooth=True)
    def beam(k):
        g = k.n("ShaderNodeNewGeometry"); f = k.math("ABSOLUTE", k.n("ShaderNodeVectorMath", {"operation": "DOT_PRODUCT"}, i0=g.outputs["Normal"], i1=g.outputs["Incoming"]).outputs[1])
        z = k.n("ShaderNodeSeparateXYZ", i0=k.n("ShaderNodeTexCoord").outputs["Object"]).outputs[2]; w = k.ramp(k.noise(k.pos(), .03, 4., .6), .3, .7, .6, 1.25)
        return (.72, .84, 1., 1), k.math("MULTIPLY", k.math("MULTIPLY", k.math("POWER", f, 2.2), k.math("MULTIPLY", w, k.ramp(z, 0., 1., .115, .022))), level(k))
    def spot(k):
        p = k.n("ShaderNodeTexCoord").outputs["Object"]; r = k.vm("LENGTH", p); cl = k.ramp(k.noise(k.pos(), .016, 7., .6), .32, .68, .25, 1.25)
        return (.72, .84, 1., 1), k.math("MULTIPLY", k.math("MULTIPLY", k.ramp(r, .30, 1., .155, 0.), cl), level(k))
    mb, ms = additive("NOC_EV_Beam", beam), additive("NOC_EV_Spot", spot); o = private(b.obj("NOC_EV_Beam", place.live)); o.data.materials[0] = mb; o.rotation_mode = "QUATERNION"
    d = B(); d.lathe([(0, 0), (.25, 0), (.5, 0), (.75, 0), (1., 0)], "NOC_Black", seg=48); s = private(d.obj("NOC_EV_Spot", place.live)); s.data.materials[0] = ms
    def pose(t, on, c, q):
        T = n / 30.; e = sm(.2, 1.6, t) * (1 - sm(T - 1.6, T - .2, t)); hit = Vector((-175. + 85. * math.sin(.30 * t - 1.1), 560. + 70. * math.sin(.47 * t + .4), top)); S = src.copy(); sh = math.floor((c[1] + 100.) / P) * P if c[1] > 700 else 0.; S.y += sh; hit.y += sh
        v = hit - S; o.location = S; o.rotation_quaternion = v.to_track_quat("Z", "Y"); o.scale = (17., 17., v.length); s.location = hit; k = v.normalized(); s.rotation_euler = (0, 0, math.atan2(k.y, k.x)); s.scale = (17. / max(.3, k.z), 17., 1.)
        for m in (mb, ms): value(m, "Level").default_value = e
        show([o, s], on)
    return pose
