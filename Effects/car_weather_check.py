"""Checks of the car weather. `python3 Effects/car_weather_check.py` for the numbers alone (about 1 s);
`Tools/bl light Effects/car_weather_check.py -- [car.blend]` also checks the car in Blender (builds the car when no file is given)."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.join(os.path.dirname(HERE), "Vehicle")]
from dataclasses import astuple
import numpy as np
import car_weather_state as cs, car_weather_drive as cd

bad = []


def ok(name, cond, note=""):
    print(("ok   " if cond else "FAIL ") + name, note)
    if not cond:
        bad.append(name)


far = lambda a, b: max(abs(x - y) for x, y in zip(astuple(a), astuple(b)))


def clips(loop):
    lead = lambda c: cd.Drive([loop.speed(cs.JOIN[c] + i) for i in range(360)], clip=c, loop=loop)
    return {"loop": loop, "departure": lead("departure"), "arrival": lead("arrival")}


def numbers():
    e = 0
    for i, p in enumerate(cs.ORDER):
        q = cs.ORDER[i - 1]
        e = max(e, far(cs.TABLE[p][0], cs.TABLE[q][2]))
        for w in cs.WEATHER:
            for pw in (None, "rain", "snow", "clear"):
                en, lo, ex = cs.visit(p, w, pw)
                e = max(e, far(cs.at(p, "arrival", 0, w, pw)[0], en), far(cs.at(p, "arrival", 360, w, pw)[0], lo), far(cs.at(p, "departure", 0, w, pw)[0], lo),
                        far(cs.at(p, "departure", 360, w, pw)[0], ex))
                if min(min(astuple(s)) for s in (en, lo, ex)) < 0 or max(max(astuple(s)) for s in (en, lo, ex)) > 1:
                    ok(f"range {p} {w}", False)
    ok("places hand over exactly; clips begin and end on the table, all weathers", e < 1e-9, f"largest difference {e:.1e}")
    step = max(far(cs.at(p, c, f)[0], cs.at(p, c, f + 1)[0]) for p in cs.ORDER for c in ("arrival", "departure") for f in range(360))
    ok("no jump between frames of a clip", step < .06, f"largest step {step:.3f}")
    T = cs.TABLE
    ok("alpine snow reaches Amalfi and is gone in its loop", T["amalfi"][0].snow > .5 and T["amalfi"][1].snow == 0)
    ok("snow melts to water on the way", max(cs.at("amalfi", "arrival", f)[0].melt for f in range(360)) > .7)
    ok("Dubai dust reaches New York and is washed off", T["new-york"][0].dust > .5 and T["new-york"][1].dust < .15)
    D = cd.Drive.demo(); C = clips(D)
    for n in ("w", "hf", "hr"):
        a = getattr(D, n); s = np.abs(np.diff(a)).max()
        ok(f"{n} closes over the loop", abs(a[0] - a[-1]) <= s + 1e-9)
        ok(f"{n} arrival joins loop frame 720", abs(getattr(C["arrival"], n)[-1] - a[719]) < 1e-6)
        ok(f"{n} departure starts on the loop", abs(getattr(C["departure"], n)[0] - a[0]) <= 2 * s + 1e-9)
    ok("odometer: loop repeats, arrival joins", abs(D.distance(1800) - D.lap) < 1e-6 and abs(C["arrival"].distance(360) - D.distance(720)) < 1e-6)
    ok("wing flat on the straight, up under braking, still when parked", D.w[1050] < .01 and D.w[1165] > .3 and np.ptp(D.w[370:418]) < .02, f"{D.w[1050]:.3f} {D.w[1165]:.3f} rad")
    ok("a lift after acceleration gives a flash of three frames", len(D.pops) > 0 and D.flash(D.pops[0][0]) > .5 and D.flash(D.pops[-1][0] + 3) == 0, D.pops)
    for w in ("rain", "heavy-rain", "snow", "mist"):
        a = cs.air("tokyo", w); u = np.array([cd.wiper(f, lambda q: a, a) for f in range(1801)])
        ok(f"wipers {w}: closed loop, full strokes", abs(u[0] - u[1800]) < 1e-9 and u.max() > .97 and np.abs(np.diff(u)).max() < .12, f"{int(((u[1:] > .5) & (u[:-1] <= .5)).sum())} strokes")
    ar = cs.air("new-york"); u = [cd.wiper(360 + f, lambda q: cs.at("new-york", "arrival", max(q - 360, 0))[1], ar) for f in range(361)]
    ok("wipers start with the rain and join the loop", max(u[:150]) == 0 and max(u[200:]) > .9 and abs(u[360] - cd.wiper(720, lambda q: ar, ar)) < 1e-9)
    l, r = cd.indicators(1800, ((600, "l"),))
    ok("indicator begins 2.6 s before the move, one side only", np.nonzero(l)[0][0] == 600 - 78 and r.max() == 0)


def blender(car):
    import hashlib
    import bpy, common, car_weather, car_weather_geo as geo
    from mathutils.bvhtree import BVHTree
    if car:
        bpy.ops.wm.open_mainfile(filepath=car)
    else:
        common.clear_scene(); common.build_car("draft", strict=True)
    body = bpy.data.objects["P992_Body"]

    def shape():
        """Everything `set` changes, as one digest."""
        h = hashlib.sha1(); bpy.context.view_layer.update()
        for o in sorted((o for o in bpy.data.objects if o.name.startswith("P992_FX_cw") or "Wiper" in o.name or o.name in ("P992_WingHinge",)), key=lambda o: o.name):
            h.update(np.array(o.matrix_world).round(5).tobytes()); h.update(bytes([o.hide_render]))
            if o.type == "MESH" and not o.hide_render:
                c = np.empty(len(o.data.vertices) * 3, np.float32); o.data.vertices.foreach_get("co", c); h.update(c.round(5).tobytes())
                if "size" in o.data.attributes:
                    c = np.empty(len(c), np.float32); o.data.attributes["size"].data.foreach_get("vector", c); h.update(c.tobytes())
        for g in list(bpy.data.node_groups) + [m.node_tree for m in bpy.data.materials if m.name.startswith("P992_FX_cw")]:
            if g and (g.name.startswith("P992_CW") or True):
                h.update(np.array([n.outputs[0].default_value for n in g.nodes if n.type == "VALUE"], np.float32).round(4).tobytes())
        return h.hexdigest()

    def go(cw, f):
        i = cw.set(f); bpy.context.scene.frame_set(cw.frame0 + f); return i
    D = cd.Drive.demo(); C = clips(D)
    cw = car_weather.CarWeather(body, C["arrival"], "amalfi")
    go(cw, 230); a = shape(); go(cw, 40); b = shape(); go(cw, 230)
    ok("a frame looks the same whatever was drawn before it", a == shape() and a != b)
    v = np.empty(len(bpy.data.objects["P992_FX_cw_snow"].data.vertices) * 3, np.float32); go(cw, 0)
    bpy.data.objects["P992_FX_cw_snow"].data.vertices.foreach_get("co", v); v = v.reshape(-1, 3)
    pipe = min(np.hypot(v[v[:, 1] < -.7][:, 0] - x, v[v[:, 1] < -.7][:, 2] - z).min() for x, z in geo.PIPES)
    ok("no snow within 80 mm of a pipe's axis", pipe > .08, f"nearest {pipe * 1e3:.0f} mm")
    cw = car_weather.CarWeather(body, D, "new-york")
    i0 = go(cw, 0); a = shape(); go(cw, 900); b = shape(); go(cw, 1800); bpy.context.scene.frame_set(1)
    ok("loop frame 1800 is loop frame 0", a == shape() and a != b)
    i = go(cw, 375); vis = [o.name for o in bpy.data.objects if o.name.startswith("P992_FX_cw_spray") and not o.hide_render]
    n = sum(len(o.data.vertices) for o in bpy.data.objects if o.name.startswith("P992_FX_cw") and o.name.endswith("_drops"))
    ok("no spray at standstill", i["speed"] == 0 and not vis and n == 0, (i["speed"], vis, n))
    dep = bpy.context.evaluated_depsgraph_get()
    hinge = bpy.data.objects["P992_WingHinge"]; main = bpy.data.objects["P992_Aero_WingMain"]
    tree = lambda o: BVHTree.FromPolygons([o.matrix_world @ q.co for q in o.data.vertices], [p.vertices[:] for p in o.data.polygons])
    M, cut, z = tree(main), {}, {}
    hinge.animation_data_clear()
    for ang in (0, cd.WING_FAST, .3, cd.WING_AIR):
        hinge.rotation_euler.x = -ang; bpy.context.view_layer.update(); bl = bpy.data.objects["P992_Aero_WingBlade"]
        cut[ang] = len(M.overlap(tree(bl))); q = np.array([bl.matrix_world @ p.co for p in bl.data.vertices]); z[ang] = float(q[q[:, 1] < q[:, 1].min() + .02][:, 2].max())
    ok("wing blade clears the main plane at every angle", not any(cut.values()), cut)
    ok("trailing edge rises under braking", z[cd.WING_AIR] > z[0] + .02, {k: round(v, 3) for k, v in z.items()})
    ws = bpy.data.objects["P992_Body_Windscreen"]; worst = (9, -9); lip = []; where = []
    W = tree(ws)
    for u in np.linspace(0, 1, 9):
        cw.wipers.pose(1, (u, u, u)); bpy.context.scene.frame_set(1)
        for s in "RL":
            o = bpy.data.objects["P992_Details_WiperRubber_" + s]
            up = cw.wipers.sets["RL".index(s)][5]
            for i, p in enumerate(o.data.vertices):
                w = o.matrix_world @ p.co; q = W.ray_cast(w + up * .15, -up, .35)[0]
                if q is None or i % 8 or u == 0:                  # lip points on the glass; parked, the blade stays as modelled
                    continue
                h = (w - q).dot(up) * 1e3; worst = min(worst[0], h), max(worst[1], h); lip.append(abs(h)); where.append((round(h, 1), s, round(float(u), 2), i // 8))
    ok("wiper lip follows the glass", worst[0] > -3 and worst[1] < 3 and np.percentile(lip, 95) < 1.5, f"{worst[0]:.1f} .. {worst[1]:.1f} mm, 95 % within {np.percentile(lip, 95):.1f} mm, lowest at {min(where)}")
    # memory and time of one call
    import time, resource
    t = time.time()
    for f in range(0, 200, 10):
        cw.set(f)
    print(f"     set() {1e3 * (time.time() - t) / 20:.0f} ms a frame, peak {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6:.2f} GB")


numbers()
if "bpy" in sys.modules or "--" in sys.argv:
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    blender(a[0] if a else None)
print("FAILED: " + ", ".join(bad) if bad else "all checks passed")
sys.exit(bool(bad))
