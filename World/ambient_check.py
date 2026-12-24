"""Numbers check: every effect builds, closes over 60 s and does not depend on the order of frames.  Tools/bl light World/ambient_check.py
With "-- cost [out.json]": CPU seconds each effect adds to a 480 x 312 picture with 16 samples, and memory."""
import math, os, sys, time
import numpy as np, bpy
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.join(HERE, "..", "Effects")]
import ambient, road                                                                                     # noqa: E402
from ambient_core import Dyn, Track, Wind                                                                # noqa: E402

surf = road.Surface(road.Segment(dict(id="chk", control_points=[[0, y, 0] for y in range(0, 241, 40)], lanes=[dict(id="L", width=3.5, dir=-1), dict(id="R", width=3.5, dir=1)])))
r = 900 / (2 * math.pi); a = np.arange(900) / 900 * 2 * math.pi; tr = Track(np.stack([-r + r * np.cos(a) + 1.75, 100 + r * np.sin(a), 0 * a], 1), np.full(900, 15.)); cam = Track(tr.p - tr.d * 6 + [0, 0, 1.4], tr.v)
face = [[-8, y, 3, math.pi / 2, 1.4, 1.5] for y in (90, 95, 100)]; P = np.random.default_rng(1).uniform([-3, 60, 0], [5, 160, 0], (300, 3))
ARGS = dict(haze=dict(centre=(0, 0, 0), rings=[(300, 0, 40, .3)]), shafts=dict(at=[[5, 100, 0]]), mirage=dict(surf=surf, s0=10, s1=200, u0=-4, u1=4), cloud_shadows={}, motes={}, crystals={}, chimney=dict(at=[[9, 90, 8]]), steam=dict(at=[[4, 90, 0]]), breath=dict(at=[[6, 90, 1.6]]),
            insects=dict(lamps=[[6, 90, 5]]), leaves=dict(at=P), scuttle=dict(area=(4, 100, 0, 20, 3)), falling=dict(trees=[[7, 100, 0, 2.5, 7]]), flags=dict(at=[[8, 100, 0]]), awnings=dict(rows=[[8, 100, 3, -math.pi / 2, 4]]), laundry=dict(lines=[((9, 90, 6), (9, 98, 6))]),
            hanging_signs=dict(rows=[[8, 100, 3, -math.pi / 2]]), cables=dict(spans=[((-8, 90, 7), (8, 110, 7))]), puddles=dict(rows=[[2.6, 100, 0, .9, .6, 0]]), vehicle_spray=dict(roots=[bpy.data.objects.new("v", None)]), snakes=dict(surf=surf, s0=10, s1=200), tree_snow=dict(rows=[[9, 100, 0, 8, 6]]),
            windows=dict(rows=face, busy=1.), television=dict(rows=face), lifts=dict(rows=[[-9, 100, 0, math.pi / 2, 1.8, 90]]), glints=dict(rows=face), masts=dict(rows=[[0, 300, 90, 0]]), shutters=dict(rows=[[8, 100, 0, -math.pi / 2, 3, 2.8, 5, 1]]), pigeons=dict(areas=[[5, 100, 0, 2]]),
            signals=dict(rows=[[5, 110, 0, 0, 0]]), sirens=dict(at=(-20, 100, 2)), skids=dict(surf=surf, s0=10, s1=200, lanes=(-1.75, 1.75)), oil=dict(surf=surf, s0=10, s1=200, lanes=(-1.75, 1.75)), seams=dict(surf=surf, s0=10, s1=200, u0=-3.4, u1=3.4), salt=dict(surf=surf, s0=10, s1=200, lines=(-3, 3)),
            covers=dict(surf=surf, s0=10, s1=200), kerb_leaves=dict(surf=surf, s0=10, s1=60, u=3.6), crumbs=dict(surf=surf, s0=10, s1=40, lines=(1.,)), reflectors=dict(rows=[[3.6, 120, 0, 0, 0]]))


def values(e):
    out = {}
    for o in e.obs:
        d = o.data
        if o.type == "MESH":
            v = np.empty(3 * len(d.vertices), np.float32); d.vertices.foreach_get("co", v); out[d.name] = v.reshape(-1, 3)
            if "lum" in d.attributes: q = np.empty(len(d.vertices), np.float32); d.attributes["lum"].data.foreach_get("value", q); out[d.name + "lum"] = q
        elif o.type == "LIGHT": out[o.name] = np.array([d.energy])
    return out


def cost(out=None):
    import json, road_build, sky, sky_blender
    sc = bpy.context.scene; [bpy.data.objects.remove(o) for o in list(bpy.data.objects) if o.name in ("Cube", "Light", "Camera")]; road_build.build_road(surf, "draft"); st = sky.sky_state("new-york", "2026-09-22T12:10", "clear", north_deg=232.); sky_blender.apply(sc, st, width=2048); root = bpy.data.objects.new("v", None); sc.collection.objects.link(root); root.location = (1.75, 90, 0); ARGS["vehicle_spray"]["roots"] = [root]
    c = bpy.data.objects.new("C", bpy.data.cameras.new("C")); sc.collection.objects.link(c); sc.camera = c; p0 = 100 - 15 * 4; c.location, c.rotation_euler, c.data.angle = (1.75, 80, 1.6), (math.radians(91), 0, 0), .95; r, q = sc.render, sc.cycles; r.engine, r.resolution_x, r.resolution_y, r.resolution_percentage, r.use_motion_blur, r.motion_blur_shutter = "CYCLES", 480, 312, 100, True, 1.; r.threads_mode, r.threads = "FIXED", 1
    q.samples, q.use_adaptive_sampling, q.use_denoising, q.volume_bounces, q.transparent_max_bounces, q.max_bounces = 16, False, False, 2, 24, 6; r.filepath = "/tmp/amb_cost.png"
    tm = lambda: resource.getrusage(resource.RUSAGE_SELF).ru_utime; fixed = Track(np.tile([[1.75, 80, 1.6]], (900, 1)), np.zeros(900))
    def one(f=None):
        t = tm(); bpy.ops.render.render(); return tm() - t
    sc.view_settings.view_transform = 'AgX'; one(); base = min(one(), one()); res = {"_base": round(base, 2)}; print("BASE %.1f" % base, flush=True); pick = {a for a in os.environ.get("AMB_ONLY", "").split(",") if a}
    for n, k in ARGS.items():
        if pick and n not in pick: continue
        A = ambient.Ambient(sc.collection, wind=Wind(speed=4., heading=1.1, loop=60), sun=st["sun"]["dir"], track=tr, eye=fixed, surf=surf, gain=.3); e = A.add(n, **k); t = tm(); tp = 0; f = {"tree_snow": 230, "puddles": int(30 * tr.passes([[2.6, 100, 0]])[0][0]) + 9, "leaves": int(30 * tr.passes([[2, 100, 0]])[0][0]) + 15}.get(n, 600); A.set(f); tp = tm() - t; [setattr(o, 'hide_render', True) for o in e.obs]; base = min(one(), one()); [setattr(o, 'hide_render', False) for o in e.obs]; A.set(f); sc.frame_set(1); a = min(one(), one()); [bpy.data.images["Render Result"].save_render(os.path.join(os.environ["AMB_OUT"], n + ".png")) if "AMB_OUT" in os.environ else None]; res[n] = [round(a - base, 2), round((a - base) / base * 100), round(tp, 3), sum(len(o.data.polygons) for o in e.obs[:1] if o.type == "MESH")]; print("COST %-14s %+6.2f s %+4.0f %%  pose %.3f s" % (n, *res[n][:3]), flush=True); [bpy.data.objects.remove(o) for o in e.obs]
    if out: json.dump(res, open(out, "w"))


if "cost" in sys.argv: import resource; cost(sys.argv[-1] if sys.argv[-1].endswith(".json") else None); sys.exit(0)
col = bpy.context.scene.collection; bad = []
for s in (3., 9.):
    A = ambient.Ambient(col, wind=Wind(speed=s, heading=.7, loop=60), sun=(.6, .5, .25), track=tr, eye=cam, surf=surf); miss = set(ambient.EFFECTS) - set(ARGS); assert not miss, miss
    for n, k in ARGS.items():
        t = time.time(); e = A.add(n, **k); tb = time.time() - t; A.parts = [e]; t = time.time(); A.set(0); tp = time.time() - t; e.pose(17.3); v1 = values(e); e.pose(44.); e.pose(17.3); v2 = values(e); same = all(np.array_equal(v1[q], v2[q]) for q in v1)
        e.pose(59.9995); a_ = values(e); e.pose(.0005); b_ = values(e); jump = max([float(np.abs(a_[q] - b_[q]).max()) for q in a_ if a_[q].ndim == 2] + [0]); jl = max([float(np.abs(a_[q] - b_[q]).max() / max(np.abs(a_[q]).max(), 1e-6)) for q in a_ if a_[q].ndim == 1] + [0]); fin = all(np.isfinite(q).all() for q in v1.values())
        d = getattr(e, "d", None)
        if hasattr(d, "own"):                                    # pieces that change place do so at size 0
            (p, _, k1), (q, _, k2) = d.state(59.9995), d.state(.0005); k1, k2 = (np.asarray(z, float).reshape(len(p), -1).max(1) for z in (k1, k2)); big = np.minimum(k1, k2) > .02 * max(k1.max(), 1e-9); jump = float(np.abs(p - q)[big].max()) if big.any() else 0.; jump = max(jump, float(np.abs(k1 - k2).max()))
        ok = same and fin and jump < .06 and (jl < .12 or n in ("sirens", "signals", "television")); bad += [] if ok else [(s, n)]
        print(f"{'ok ' if ok else 'BAD'} wind {s:.0f} {n:14s} jump over the loop end {jump:.4f} m, light {jl:.3f}, build {tb:.2f} s, pose {tp * 1000:.0f} ms, faces {sum(len(o.data.polygons) for o in e.obs if o.type == 'MESH')}", flush=True)
print("FAILED" if bad else "ALL OK", bad); sys.exit(bool(bad))
