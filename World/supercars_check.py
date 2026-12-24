"""Checks for World/supercars.py: Tools/bl light World/supercars_check.py -- [design ...] (default: all four modern designs)
Mesh limits, pose and keyframes, damage on and off, spin-out as a pure function of the frame, use inside World/incidents.py."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import numpy as np
import supercars as SC
bad = 0


def ok(what, v, info=""):
    global bad
    bad += not v
    print("CHECK", "ok  " if v else "FAIL", what, info, flush=True)


def state(root):
    bpy.context.view_layer.update()
    obs = sorted([root] + list(root.children_recursive), key=lambda o: o.name)
    return np.concatenate([np.array(o.matrix_world).ravel() for o in obs]), [o.data.name if o.data else "" for o in obs], [float(SC._part(root, "body")[c]) for c in SC.CHANNELS]


def same(a, b):
    return a[0].shape == b[0].shape and np.abs(a[0] - b[0]).max() < 1e-5 and a[1:] == b[1:]


args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
for d in args or ("wedge", "gt", "roadster", "hyper"):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for lod in (0, 1):
        car, pose = SC.build(d, lod=lod)
        n = len(SC._part(car, "body").data.vertices)
        ok("%s L%d body under 200000 vertices" % (d, lod), n < 2e5, n)
    v = np.empty(3 * n, np.float32)
    SC._part(car, "body").data.vertices.foreach_get("co", v)
    ok(d + " no invalid coordinates", np.isfinite(v).all())
    car, pose = SC.build(d, lod=0)
    base = state(car)
    pose(distance=3., steer=.1, brake=1., frame=5)
    pose(hazard=1)
    on = SC._part(car, "body")["turn_l"]
    pose(hazard=12)
    ok(d + " hazard lamps flash", on == 1. and SC._part(car, "body")["turn_l"] == 0. and SC._part(car, "body")["turn_r"] == 0.)
    pose(distance=0., steer=0., brake=0., hazard=False)
    for o in car.children_recursive:
        o.animation_data_clear()
    for corner in ("FL", "RR"):
        SC.set_damage(car, corner)
        ok("%s damage %s shows, driver unseen" % (d, corner), "_hit_" in SC._part(car, "body").data.name and SC._part(car, "driver").hide_render)
        bpy.context.view_layer.update()
        t = SC._part(car, "flat_" + corner)
        z = min((t.matrix_world @ w.co).z for w in t.data.vertices)
        ok("%s flat tyre rests on the road" % d, abs(z) < .02, round(z, 3))
    SC.set_damage(car, None)
    ok(d + " repairs exactly", same(state(car), base))
    s = SC.SpinOut(car, "spin_wet", t0=0.)
    s.pose(230)
    a = state(car)
    s.pose(20), s.pose(120), s.pose(230)
    ok(d + " spin-out frame 230 the same whatever came before", same(a, state(car)), s.corner)
    turned = [s.pose(f) for f in range(1, 300, 10)]
    ok(d + " really spins, hit seen", np.ptp([t["heading"] for t in turned]) > 1.2 and turned[-1]["hit"] and not turned[0]["hit"], round(float(np.ptp([t["heading"] for t in turned])), 2))
if not args or "wedge" in args:
    import incidents
    for own in (True, False):       # incidents crumples the panels itself, or our damaged state is used
        bpy.ops.wm.read_factory_settings(use_empty=True)
        car, _ = SC.build("wedge")
        e = incidents.plan("spin_wet")
        e.cars["car"]["damage"] = own
        sc = incidents.build(e, cars={"car": car}, on_lamps=SC.on_lamps)
        sp = None if own else SC.SpinOut(car, e, place=False)
        for f in (30, 240):
            sc.pose(f)
            sp and sp.pose(f)
        bpy.context.view_layer.update()
        w = len(sc.rigs["car"].wheels)
        ok("incidents scene, %s crumple" % ("its own" if own else "our"), w == 4 and (len(sc.rigs["car"].swap) > 0 if own else car["sc_damage"] != ""), "wheels %d" % w)
print("SUPERCARS", "PASS" if not bad else "%d FAILED" % bad)
sys.exit(bad > 0)
