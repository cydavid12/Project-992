"""Test renders for people*.py. Tools/bl heavy World/people_sheet.py -- <view> <out.png> [frame=1] [res=960x540] [spp=48] [key=value ...]
views: line (standing row), sun, night (rainy street), face, walk (cycle strip), extra (riders, vendor, hikers)"""
import math
import os
import resource
import sys
import time

import bpy
import numpy as np
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.environ.get("P992_PEOPLE", HERE))       # lets the sheet render an older copy of the library
import people


def args():
    a = sys.argv[sys.argv.index("--") + 1:]
    return a[0], os.path.abspath(a[1]), dict(x.split("=", 1) for x in a[2:])


def mat(name, col, rough=.8, emit=0., noise=0., wet=False, bump=.0):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*col, 1); b.inputs["Roughness"].default_value = rough
    if emit:
        b.inputs["Emission Color"].default_value = (*col, 1); b.inputs["Emission Strength"].default_value = emit
    if noise:
        g = nt.nodes.new("ShaderNodeTexCoord"); x = nt.nodes.new("ShaderNodeTexNoise"); x.inputs["Scale"].default_value = noise; x.inputs["Detail"].default_value = 8
        nt.links.new(g.outputs["Object"], x.inputs["Vector"])
        r = nt.nodes.new("ShaderNodeMapRange"); r.inputs[1].default_value, r.inputs[2].default_value, r.inputs[3].default_value, r.inputs[4].default_value = .3, .7, .6, 1.3
        s = nt.nodes.new("ShaderNodeVectorMath"); s.operation = "SCALE"; s.inputs[0].default_value = col
        nt.links.new(x.outputs["Fac"], r.inputs[0]); nt.links.new(r.outputs[0], s.inputs["Scale"]); nt.links.new(s.outputs[0], b.inputs["Base Color"])
        if wet:
            y = nt.nodes.new("ShaderNodeTexNoise"); y.inputs["Scale"].default_value = .55; y.inputs["Detail"].default_value = 4; nt.links.new(g.outputs["Object"], y.inputs["Vector"])
            q = nt.nodes.new("ShaderNodeMapRange"); q.inputs[1].default_value, q.inputs[2].default_value, q.inputs[3].default_value, q.inputs[4].default_value = .44, .58, .06, .38
            nt.links.new(y.outputs["Fac"], q.inputs[0]); nt.links.new(q.outputs[0], b.inputs["Roughness"])
        f = nt.nodes.new("ShaderNodeTexNoise"); f.inputs["Scale"].default_value = 140.; nt.links.new(g.outputs["Object"], f.inputs["Vector"])
        p = nt.nodes.new("ShaderNodeBump"); p.inputs["Distance"].default_value = bump or .002; p.inputs["Strength"].default_value = .25 if wet else .6
        nt.links.new(f.outputs["Fac"], p.inputs["Height"]); nt.links.new(p.outputs[0], b.inputs["Normal"])
    return m


def box(a, b, m):
    x0, y0, z0 = a; x1, y1, z1 = b
    v = [(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]
    me = bpy.data.meshes.new("b"); me.from_pydata(v, [], [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]); me.materials.append(m)
    o = bpy.data.objects.new("b", me); bpy.context.scene.collection.objects.link(o); return o


def light(kind, loc, power, col=(1, 1, 1), size=1., look=None, **kw):
    l = bpy.data.lights.new("l", kind); l.energy = power; l.color = col
    if kind == "AREA":
        l.size = size; l.shape = "RECTANGLE"; l.size_y = kw.get("size_y", size)
    elif kind == "SUN":
        l.angle = size
    else:
        l.shadow_soft_size = size
    o = bpy.data.objects.new("l", l); o.location = loc; bpy.context.scene.collection.objects.link(o)
    if look is not None:
        o.rotation_euler = (Vector(look) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    return o


def world(col, k):
    w = bpy.data.worlds.new("w"); bpy.context.scene.world = w; w.use_nodes = True
    b = w.node_tree.nodes["Background"]; b.inputs[0].default_value = (*col, 1); b.inputs[1].default_value = k
    return w


def camera(loc, look, lens):
    c = bpy.data.cameras.new("c"); c.lens = lens; o = bpy.data.objects.new("c", c); o.location = loc
    o.rotation_euler = (Vector(look) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.collection.objects.link(o); bpy.context.scene.camera = o; return o


def street(night):
    """Pavement x 0..5 beside a road, shop fronts on the far side of it; people walk along Y."""
    r = np.random.default_rng(5)
    road = mat("road", (.035, .035, .037) if night else (.12, .12, .122), .8, noise=60., wet=night)
    pave = mat("pave", (.075, .073, .07) if night else (.33, .31, .29), .8, noise=26., wet=night)
    box((-14, -30, -.3), (0, 90, -.13), road); box((0, -30, -.3), (.15, 90, 0), mat("kerb", (.12, .12, .12) if night else (.4, .39, .37), .7, noise=20., wet=night))
    joint = mat("joint", (.02, .02, .02), .9)
    box((0, -30, -.3), (6, 90, -.006), joint)
    for i in range(-12, 60):
        for j in range(6):
            if -3 < i * 1. < 45 or j < 2:
                box((.16 + j * .9, i * 1. + .006, -.1), (.15 + j * .9 + .89, i * 1. + .996, float(r.uniform(-.002, .001))), pave)
    walls = [mat(f"w{i}", c, .85, noise=5., bump=.006) for i, c in enumerate(((.30, .20, .15), (.38, .35, .30), (.20, .21, .23), (.42, .31, .22)))]
    dark, frame = mat("glassd", (.015, .017, .02), .06), mat("frame", (.03, .03, .032), .4)
    y = -20.; i = 0
    while y < 90:
        w = float(r.uniform(5, 8)); m = walls[i % 4]
        box((5.6, y, 3.2), (9, y + w, 11), m); box((5.45, y, 0), (9, y + .5, 3.2), m); box((5.5, y + .5, 0), (9, y + w, .45), m); box((5.4, y + .4, 2.75), (5.7, y + w, 3.2), frame)
        warm = [(1., .62, .30), (1., .78, .52), (.75, .88, 1.), (1., .70, .42)][i % 4]
        box((5.75, y + .5, .45), (5.8, y + w, 2.75), mat(f"shop{i}", warm, .1, emit=1.6 if i % 3 else .7) if night else dark)
        for q in range(4):
            yy = y + .5 + (w - .5) * q / 4
            box((5.62, yy, .45), (5.72, yy + .06, 2.75), frame)
        if night and i % 3:
            light("AREA", (5.35, y + w / 2, 2.3), 75, warm, 2.2, (2, y + w / 2, 0), size_y=w * .7)
        for f in range(2):
            for q in range(2):
                yy = y + w * (.2 + .42 * q); box((5.55, yy, 4.2 + 3 * f), (5.62, yy + 1.1, 6 + 3 * f), dark)
        y += w; i += 1


def setup(res, spp, exposure=0., view="AgX"):
    s = bpy.context.scene; s.render.engine = "CYCLES"; s.cycles.samples = spp; s.cycles.use_denoising = True; s.cycles.device = "CPU"
    s.cycles.use_adaptive_sampling = True; s.cycles.adaptive_threshold = .03; s.cycles.max_bounces = 6; s.cycles.sample_clamp_indirect = 4.
    s.render.resolution_x, s.render.resolution_y = res; s.view_settings.view_transform = view; s.view_settings.look = "AgX - Medium High Contrast"; s.view_settings.exposure = exposure
    s.render.fps = 30


def sunny(alt=38., az=-60., k=.9):
    w = world((.42, .58, .85), k); e = math.radians(alt); a = math.radians(az)
    d = Vector((math.cos(e) * math.sin(a), math.cos(e) * math.cos(a), math.sin(e)))
    light("SUN", (0, 0, 20), 4.2, (1., .93, .83), .009, -d * 1)
    bpy.data.objects["l"].rotation_euler = d.to_track_quat("Z", "Y").to_euler(); return w


def render(out, frame):
    s = bpy.context.scene; s.frame_set(frame); s.render.filepath = out; t = time.time(); bpy.ops.render.render(write_still=True)
    print("RENDER", os.path.basename(out), round(time.time() - t, 1), "s, peak MB", resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024, flush=True)


def rain(n=5000):
    r = np.random.default_rng(3); V, Q = [], []
    for i in range(n):
        p = np.array([r.uniform(-3, 7), r.uniform(-6, 30), r.uniform(0, 7)]); q = p + [.02, .01, -r.uniform(.10, .22)]; w = np.array([.0006, 0, 0])
        k = len(V); V += [p - w, p + w, q + w, q - w]; Q.append((k, k + 1, k + 2, k + 3))
    me = bpy.data.meshes.new("rain"); me.from_pydata(V, [], Q); m = mat("rain", (.7, .75, .8), .1); m.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = .22
    me.materials.append(m); o = bpy.data.objects.new("rain", me); bpy.context.scene.collection.objects.link(o); o.visible_shadow = False


def motion_len(v, sp):
    return people.motion.natural_stride(sp, v["height"])


def main():
    view, out, kw = args(); frame = int(kw.get("frame", 1)); res = tuple(int(x) for x in kw.get("res", "960x540").split("x")); spp = int(kw.get("spp", 48))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    col = bpy.data.collections.new("people"); bpy.context.scene.collection.children.link(col)
    season = kw.get("season", "autumn"); seed = int(kw.get("seed", 1)); t0 = time.time()
    if view in ("line", "face"):
        setup(res, spp, 0.); sunny(az=-140. if kw.get("back") else -40.); box((-20, -20, -.2), (20, 40, 0), mat("g", (.25, .24, .23), .8, noise=20.))
        n = int(kw.get("n", 7)); d = float(kw.get("dist", 8)); face = math.pi if not kw.get("back") else 0.
        gap = float(kw.get("gap", .85)); A = []
        for i in range(n):
            v = people.variant(seed + i, season, kw.get("kind"), umbrella=bool(int(kw.get("umbrella", 0))))
            h = face + (.5 * (i % 3 - 1) if not kw.get("straight") else 0) + float(kw.get("turn", 0))
            A.append(people.motion.idle_actor(v, ((i - (n - 1) / 2) * gap, 0, 0), h, ("wait", "phone", "chat", "pockets", "look")[i % 5], .1 * i)); A[-1]["visible"] = (0., 60.)
        if kw.get("dark"):
            world((.05, .07, .12), .3); bpy.data.objects["l"].hide_render = True; light("POINT", (4, -5, 4), 420, (1., .72, .45), .2); A[0]["pose"] = A[-1]["pose"] = "phone"
        z = float(kw.get("z", .95)); camera((0, -d, z + .35), (0, 0, z), float(kw.get("lens", 40)))
        crowd = people.add_actors(A, col, lod=int(kw.get("lod", 0)), **(dict(lamps=12., wet=.7) if kw.get("dark") else {}))
    elif view == "walk":                                             # one walker, one stride, ten moments side by side
        setup(res, spp, 0.); sunny(az=-60.); box((-30, -20, -.2), (30, 40, 0), mat("g", (.25, .24, .23), .8, noise=20.)); v = people.variant(seed, season, "adult", bag="none"); A = []
        n = int(kw.get("n", 9)); sp = float(kw.get("v", 1.35)); L = motion_len(v, sp); gap = 1.0; pose = kw.get("pose", "walk")
        for i in range(n):                                           # each copy is i/n of a stride further on, shifted to its own column
            y0 = (i - (n - 1) / 2) * gap; a = people.make_actor(v, [(0, y0 - 6, 0), (0, y0 + 6, 0)], sp, -(6 - 0) / sp, phase0=(i / (n - 1) - 6 / L) % 1., pose=pose); a["visible"] = (0., 60.); A.append(a)
        camera((9.5 if not kw.get("front") else 2.5, 0, 1.2), (0, 0, .92), float(kw.get("lens", 38))); crowd = people.add_actors(A, col, lod=0)
    elif view == "extra":
        what = kw.get("what", "bicycle"); night = bool(int(kw.get("night", 0))); setup(res, spp, .6 if night else -.1); street(night); A = []
        if what in ("bicycle", "scooter"):
            for i, x in enumerate((-1.6, -3.4)):
                A += [q for q in people.loop_riders([(x, -30, -.13), (x, 60, -.13)], what, 1, seed=seed + i, season=season)]
                a = A[-1]; a["t_start"] = -(36.5 + i * 2.2) / a["speed"]; a["visible"] = (a["t_start"], 60.)
            cam, look = (-7.6 if what == "bicycle" else -7.2, 4.8, 1.4), (-2.2, 7.2, .75)
        elif what == "vendor":
            A += people.vendor(4.6, 6., 0, math.pi / 2, seed=seed, season=season, customers=3); A += people.chat_groups([(1.4, 9., 0, .3, 3)], seed=seed, season=season); cam, look = (-3.6, 2.6, 1.6), (3., 6.6, 1.05)
        else:
            A += people.loop_hikers([(1., -14, 0), (2.4, 4, 0), (1.6, 40, 0)], 3, seed=seed, season=season, t0=-18.); cam, look = (-3.6, 6.6, 1.5), (2.0, 4.4, .95)
        if night:
            world((.05, .07, .12), .25); light("POINT", (-1, 5, 6), 420, (1., .72, .45), .2)
        else:
            sunny(az=-115., alt=42.)
        camera(cam, look, float(kw.get("lens", 34))); crowd = people.add_actors(A, col, lod=0, lamps=12. if night else 0., wet=.8 if night else 0., blur=bool(kw.get("blur"))); bpy.context.scene.render.use_motion_blur = bool(kw.get("blur"))
    else:
        night = view == "night"; setup(res, spp, float(kw.get("ev", .6 if night else -.2))); street(night)
        A = people.loop_walkers([(2.6, -14, 0), (2.6, 60, 0)], width=4.2, per_100m=float(kw.get("dens", 24)), seed=seed, season=season, umbrella=.55 if night else 0.)
        if hasattr(people, "loop_groups"):
            A += people.loop_groups([(1.6, -14, 0), (1.6, 60, 0)], n=3, seed=seed + 4, season=season, umbrella=.5 if night else 0.)
        A += people.plan_idle([(4.6, 1.2, 0, 1.4), (4.7, 6.2, 0, 1.9), (4.2, 6.8, 0, -.6)], seed=seed + 1, season=season, umbrella=.4 if night else 0.)
        if night:
            world((.05, .07, .12), .25); light("POINT", (-1, 5, 6), 420, (1., .72, .45), .2); light("POINT", (-1, 27, 6), 420, (1., .72, .45), .2); rain()
        else:
            sunny(az=-115., alt=42.)
        cam = (float(kw.get("cx", -1.2)), float(kw.get("cy", -6.5)), 1.5); camera(cam, (float(kw.get("lx", 3.)), 6, 1.15), float(kw.get("lens", 40)))
        crowd = people.add_actors(A, col, camera=cam, wet=.8 if night else 0., **(dict(lamps=12. if night else 0.) if hasattr(people, "loop_groups") else {}))
    print("BUILD", len(A), "actors", round(time.time() - t0, 1), "s, verts", sum(len(q["o"].data.vertices) for q in crowd.items), flush=True)
    k = int(kw.get("strip", 0))                                    # strip=n: n pictures, step=frames apart
    for i in range(max(k, 1)):
        f = frame + i * int(kw.get("step", 6)); crowd.pose(f); render(out if not k else out.replace(".png", f"_{i}.png"), f)


if __name__ == "__main__":
    main()
