"""Contact strips: Tools/bl light World/incidents_sheet.py -- OUTDIR event [t,t,...] [w] [samples]. Chase-camera view of the Porsche's own reaction plan, true distance."""
import math
import os
import resource
import sys
import time

import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import incidents as I  # noqa: E402
import incidents_fx as X  # noqa: E402
import sky_blender  # noqa: E402

SKY = {"spin_wet": ("miami", "2027-06-10T17:40", "recent_rain", "day"), "spin_dust": ("dubai", "2027-01-10T08:20", "haze", "day"), "merge_touch": ("new-york", "2027-05-10T18:40", "broken", "day"), "spill_boxes": ("new-york", "2027-05-10T17:00", "cloudy", "day"),
       "spill_lemons": ("amalfi", "2027-06-14T17:30", "clear", "day"), "spill_hay": ("swiss-alps", "2027-07-10T10:00", "clear", "day"), "hydrant": ("new-york", "2027-05-10T18:20", "clear", "day"), "snowbank": ("swiss-alps", "2027-02-10T10:20", "clear", "day"),
       "after_barrier": ("miami", "2027-06-10T20:35", "broken", "dusk"), "after_loaded": ("dubai", "2027-01-10T17:55", "clear", "dusk"), "after_snow": ("norway", "2027-02-20T17:40", "cloudy", "dusk")}
TIMES = {"spin_wet": (.6, 1.7, 2.4, 3.1, 4.2, 6.8), "spin_dust": (.6, 1.3, 1.8, 2.5, 3.4, 5.8), "merge_touch": (1.2, 1.75, 2.1, 2.6, 3., 3.4), "spill_boxes": (1.4, 2., 2.3, 2.7, 3.1, 3.9), "spill_lemons": (1.4, 2., 2.3, 2.7, 3.1, 3.9), "spill_hay": (1.4, 2., 2.3, 2.7, 3.1, 3.9),
         "hydrant": (1.3, 1.9, 2.2, 2.9, 4., 5.4), "snowbank": (1.2, 2.1, 2.4, 2.8, 3.6, 5.)}


def ground(sc, snow=False):
    m = bpy.data.materials.new("road"); m.use_nodes = True; n = X._N(m.node_tree); p = n("TexCoord", _out="Object"); a = n("TexNoise", Vector=p, Scale=160., Detail=3.); b = n("TexNoise", Vector=p, Scale=.7, Detail=6.)
    c = n.mix(n.ramp(b, .3, .7), (.052, .052, .054), (.078, .077, .075)) if not snow else n.mix(n.ramp(b, .35, .62), (.70, .73, .77), (.45, .47, .50)); n.out(n("BsdfPrincipled", Base_Color=n.mix(n.m("MULTIPLY", a, .5), c, (.03, .03, .03) if not snow else (.8, .83, .87)), Roughness=.82, Normal=n("Bump", Strength=.35, Distance=.006, Height=a)))
    me = X.raw_mesh("road", [[-26, -400, 0], [26, -400, 0], [26, 900, 0], [-26, 900, 0]], [[0, 1, 2, 3]], [m]); X.obj("road", me)
    e = bpy.data.materials.new("verge"); e.use_nodes = True; n = X._N(e.node_tree); b = n("TexNoise", Vector=n("TexCoord", _out="Object"), Scale=.8, Detail=8.); n.out(n("BsdfPrincipled", Base_Color=n.mix(n.ramp(b, .3, .7), (.10, .095, .06), (.17, .145, .10)) if not snow else (.82, .85, .9), Roughness=.95)); X.obj("verge", X.raw_mesh("verge", [[-3000, -3000, -.05], [3000, -3000, -.05], [3000, 3000, -.05], [-3000, 3000, -.05]], [[0, 1, 2, 3]], [e]))


def lines(xs, solid):
    w = bpy.data.materials.new("line"); w.use_nodes = True; b = w.node_tree.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = (.62, .62, .58, 1); b.inputs["Roughness"].default_value = .7; V, F = [], []
    for x in xs:
        for y in (np.arange(-300, 500, 12.) if x not in solid else [-300.]):
            L = 4. if x not in solid else 900.; k = len(V); V += [[x - .06, y, .0025], [x + .06, y, .0025], [x + .06, y + L, .0025], [x - .06, y + L, .0025]]; F.append([k, k + 1, k + 2, k + 3])
    if V:
        X.obj("lines", X.raw_mesh("lines", V, F, [w]))


def porsche_stand_in():
    """Dark block with the Porsche's datum size: shows where the car is, nothing more."""
    import traffic_large as tl
    import traffic
    m = tl.box((0, 1.225, .62), (.95, 2.285, .42), "Trim", .12); m.add(tl.box((0, 1.0, 1.10), (.62, .95, .20), "Trim", .12)); return X.obj("stand_in", traffic._mesh("stand_in", m))


def main():
    a = sys.argv[sys.argv.index("--") + 1:]; out, name = a[0], a[1]; times = [float(q) for q in a[2].split(",")] if len(a) > 2 and a[2] != "-" else TIMES.get(name, (.1, .5)); w = int(a[3]) if len(a) > 3 else 480; spp = int(a[4]) if len(a) > 4 else 24; view = a[5] if len(a) > 5 else "chase"
    bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; sc.render.engine = "CYCLES"; sc.cycles.samples = spp; sc.cycles.use_denoising = True; sc.render.resolution_x, sc.render.resolution_y = w, int(w * .65); sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Medium High Contrast"
    sc.render.fps = 30; sc.render.use_motion_blur = True; sc.render.motion_blur_shutter = .5; sc.cycles.volume_bounces = 5; sc.cycles.max_bounces = 7; sc.cycles.transparent_max_bounces = 24; sc.cycles.sample_clamp_indirect = 4
    t0 = time.time(); snow = "snow" in name; ground(sc, snow); cam = bpy.data.objects.new("c", bpy.data.cameras.new("c")); sc.collection.objects.link(cam); sc.camera = cam; cam.data.angle = math.radians(55); cam.data.shift_y = .022; cam.data.clip_end = 60000
    slug, when, wx, light = SKY[name]; r = sky_blender.ready(slug, when, wx, sc, camera=cam, width=2048, north_deg=0)
    import sky
    st = sky.sky_state(slug, when, wx); north = math.degrees(math.atan2(st['sun']['dir'][0], st['sun']['dir'][1])) - (215 if name not in ('hydrant', 'snowbank') else 130); r = sky_blender.ready(slug, when, wx, sc, camera=cam, width=2048, north_deg=north); night = light != "day"; car = porsche_stand_in()
    if name.startswith("after_"):
        s = X.Aftermath(name[6:], night=night, lamp_gain=max(.25, r["lamp_gain"])); y = s.pol.root.location[1]; ego = lambda t: dict(x=0., y=y - 46 + 12 * t); lines((-1.75, 1.75, 5.25), (5.25, -1.75))
    else:
        e = I.plan(name); turn = name.startswith("spill"); s = X.Scene(e, night=night, lamp_gain=max(.25, r["lamp_gain"])); ego = e.ego.at; k = e.ego.k["lane"]
        lines(tuple(e.ego.at(0)['x'] + q for q in (-1.75, 1.75, 5.25)) if name != "snowbank" else (), (k - 1.75,) if k else (-1.75,))
    print("SHEET built", name, round(time.time() - t0, 1), "s")
    for i, t in enumerate(times):
        f = int(round(t * 30)) + 1; t1 = time.time(); s.pose(f); g = ego(t); g2 = ego(t + .02); car.location = (g["x"], g["y"], 0); cam.animation_data_clear()
        if view == "chase":
            tx = s.e.run.pose(next(iter(s.e.cars)), t)["pos"] if hasattr(s, "e") else (3.5, g["y"] + 40, 0); sg = s.e.ego.sign if hasattr(s, "e") else 1.; cam.location = (g["x"], g["y"] - 5.52 * sg, 1.38); yaw = math.atan2(np.clip(tx[0] - g["x"], -40, 40) * sg, max((tx[1] - g["y"]) * sg + 5.52, 12.)) * .5; cam.rotation_euler = (math.radians(88.5), 0, (0 if sg > 0 else math.pi) - np.clip(yaw, -.3, .3))
        else:                                               # inspection view close to the first car, or fixed x,y,z,look-x,y,z
            c = [float(q) for q in view.split("/")]; cam.location = c[:3]; d = np.array(c[3:6]) - c[:3]; cam.rotation_euler = (math.atan2(np.hypot(d[0], d[1]), -d[2]), 0, math.atan2(-d[0], d[1])); cam.data.angle = math.radians(c[6] if len(c) > 6 else 45)
        sc.frame_set(f); s.pose(f); car.hide_render = view != 'ego'; sc.render.filepath = os.path.join(out, f"{name}{"" if view == "chase" else "_v"}_{i}.png"); bpy.ops.render.render(write_still=True); print("SHEET", name, t, f"{time.time() - t1:.1f}s peak {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6:.2f} GB")


if __name__ == "__main__":
    main()
