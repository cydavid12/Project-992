"""Previews: Tools/bl light World/celebrations_sheet.py -- OUTDIR scene [t,t,...|-] [width] [samples]
scenes: fireworks lightning meteors fireball fireball_dawn rainbow skylanterns, and dress:<theme>:<city|village|mountain>. Chase-camera height and lens."""
import math
import os
import resource
import sys
import time

import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import celebrations as C  # noqa: E402
import celebrations_dress as D  # noqa: E402
import incidents_fx as X  # noqa: E402
import season  # noqa: E402
import sky  # noqa: E402
import sky_blender  # noqa: E402

TIMES = {"fireworks": (0, 1, 2, 3, 4, 5), "lightning": (-.1, .03, .1, .25, .45, .8), "meteors": (0, 1, 2, 3, 4, 5), "fireball": (1.8, 3.2, 4.2, 5.0, 8., 30.), "fireball_dawn": (3.5, 6., 14., 28., 45., 58.), "rainbow": (0,), "skylanterns": (0, 8, 16, 24, 40, 56)}


def mat(name, col, rough=.8, bump=0., scale=20., metal=0., noise=.4):
    m, n = X._new(name)
    if n:
        p = n("TexCoord", _out="Object"); q = n("TexNoise", Vector=p, Scale=scale, Detail=6.); k = dict(Normal=n("Bump", Strength=bump, Distance=.02, Height=q)) if bump else {}
        n.out(n("BsdfPrincipled", Base_Color=n.mix(n.m("MULTIPLY", q, noise), col, tuple(x * .4 for x in col)), Roughness=rough, Metallic=metal, **k))
    return m


def wet_road(name="wet"):
    m, n = X._new(name)
    if n:
        p = n("TexCoord", _out="Object"); a = n("TexNoise", Vector=p, Scale=.35, Detail=5.); g = n("TexNoise", Vector=p, Scale=130., Detail=2.); w = n.ramp(a, .42, .60); n.out(n("BsdfPrincipled", Base_Color=n.mix(w, (.050, .050, .052), (.018, .018, .019)), Roughness=n.m("SUBTRACT", .62, n.m("MULTIPLY", w, .54)), Normal=n("Bump", Strength=n.m("SUBTRACT", .4, n.m("MULTIPLY", w, .36)), Distance=.006, Height=g)))
    return m


def water():
    m, n = X._new("sea")
    if n:
        p = n("TexCoord", _out="Object"); a = n("TexNoise", Vector=p, Scale=.55, Detail=6., Roughness=.6); b = n("TexNoise", Vector=n("VectorMath", _set=dict(operation="MULTIPLY"), i0=p, i1=(.05, .13, 1)), Scale=1., Detail=4.); n.out(n("BsdfPrincipled", Base_Color=(.004, .010, .014), Roughness=.06, IOR=1.33, Normal=n("Bump", Strength=.55, Distance=.35, Height=n.m("ADD", a, n.m("MULTIPLY", b, 2.)))))
    return m


def plane(name, x0, x1, y0, y1, z, m):
    return X.obj(name, X.raw_mesh(name, [[x0, y0, z], [x1, y0, z], [x1, y1, z], [x0, y1, z]], [[0, 1, 2, 3]], [m]))


def ridge(y, h, w, seed, m, base=0., n=500):
    """Mountain wall with depth: ridged noise height field."""
    g = np.random.default_rng(seed); xs = np.linspace(-w, w, n); ys = np.linspace(0, h * 2.4, 60); X_, Y_ = np.meshgrid(xs, ys, indexing="ij"); z = np.zeros_like(X_)
    for i in range(8):
        f = 2 ** i / (h * 3.2); a = g.uniform(0, 6.283, 4); u = X_ * f * 2 + a[0] + np.sin(Y_ * f * 1.7 + a[1]); v = Y_ * f * 2 + a[2] + np.sin(X_ * f * 1.3 + a[3]); z += (1 - np.abs(np.sin(u) * np.cos(v))) * .55 ** i
    z = (z / z.max()) ** 1.5 * h * np.sin(np.clip(Y_ / ys[-1], 0, 1) * np.pi) ** .7 * (.55 + .45 * np.sin(X_ / w * 4 + seed)); V = np.stack([X_, Y_ + y, z + base], -1).reshape(-1, 3); i = np.arange(n * 60).reshape(n, 60); X.obj(f"ridge{seed}", X.raw_mesh(f"ridge{seed}", V, np.stack([i[:-1, :-1], i[1:, :-1], i[1:, 1:], i[:-1, 1:]], -1).reshape(-1, 4), [m]))


def lit_skyline(y0, y1, n, seed, hmax, x=2600.):
    """Dark towers with small lit windows: only a horizon for the test."""
    import buildings as B
    kit = B.Kit("cel_far", seed=seed); g = np.random.default_rng(seed)
    for i in range(n):
        kit.add("glass_tower", at=(g.uniform(-x, x), g.uniform(y0, y1), 0), yaw=g.uniform(-.5, .5), height=30 + hmax * g.random() ** 2.2, lod=3)
    kit.build(); B.set_env(hour=20.5)


def main():
    a = sys.argv[sys.argv.index("--") + 1:]; out, name = a[0], a[1]; key = name.split(":")[0]; times = [float(q) for q in a[2].split(",")] if len(a) > 2 and a[2] != "-" else TIMES.get(key, (1.,)); w = int(a[3]) if len(a) > 3 else 480; spp = int(a[4]) if len(a) > 4 else 24
    bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; sc.render.engine = "CYCLES"; sc.cycles.samples = spp; sc.cycles.use_denoising = True; sc.render.resolution_x, sc.render.resolution_y = w, int(w * .65); sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Medium High Contrast"; sc.render.fps = 30; sc.cycles.max_bounces = 6; sc.cycles.volume_bounces = 1; sc.cycles.transparent_max_bounces = 40; sc.cycles.sample_clamp_indirect = 3
    cam = bpy.data.objects.new("c", bpy.data.cameras.new("c")); sc.collection.objects.link(cam); sc.camera = cam; cam.data.angle = math.radians(55); cam.data.shift_y = .022; cam.data.clip_end = 90000; cam.location = (0, 0, 1.38); cam.rotation_euler = (math.radians(88.5), 0, 0); t0 = time.time(); poses = []; tilt = lambda deg: setattr(cam, "rotation_euler", (math.radians(90 + deg), 0, 0))
    def light(slug, when, wx, north=0.):
        return sky_blender.ready(slug, when, wx, sc, camera=cam, width=2048, north_deg=north)
    if key == "fireworks":
        sh = C.season_show("new-york", "2026-12-31T21:05", 40); north = math.degrees(np.median([s["az"] for s in sh])) - 6; r = light("new-york", "2026-12-31T21:05", "broken", north); plane("road", -6, 7, -20, 60, 0, wet_road()); plane("sea", -9000, 9000, 60, 9000, -2., water()); lit_skyline(4300, 5200, 70, 3, 210); show = C.Fireworks(sh, observer=(0, 0, 0), north_deg=north); poses.append(C.FireworksScene(show, sc, cam, cloud=dict(base=1000., cover=.62))); tb = sorted(s["t"] for s in sh); mid = min(tb, key=lambda q: -sum(0 < x - q < 6 for x in tb)); times = [mid + .3 + q for q in times]; tilt(3)
    elif key == "lightning":
        st = sky.sky_state("miami", "2027-08-10T21:20", "storm"); S_ = [s for s in sky.lightning_schedule(st, 1500) if s["kind"] == "ground" and s["dist_m"] < 6500][:1]; north = math.degrees(S_[0]["az"]) - 9; r = light("miami", "2027-08-10T21:20", "storm", north); q = {**S_[0], "t": 1., "az": S_[0]["az"] - math.radians(north)}; plane("road", -6, 7, -20, 160, 0, wet_road()); plane("sea", -9000, 9000, 160, 16000, -2., water()); lit_skyline(900, 1500, 26, 5, 90, 900.)
        poses.append(C.LightningScene([q], sc, cam)); times = [1. + q for q in times]; tilt(4)
    elif key in ("meteors", "fireball", "fireball_dawn"):
        when = {"meteors": "2026-12-14T03:00", "fireball": "2027-01-08T03:10", "fireball_dawn": "2027-02-20T08:25"}[key]; slug = "iceland" if key == "fireball_dawn" else "norway"; north = 200. if key == "meteors" else 100. if key == "fireball" else 60.; r = light(slug, when, "clear", north); sn = mat("snowy", (.62, .66, .72), .8, .3, .02, noise=.5); plane("road", -4, 4, -20, 900, 0.03, mat("road", (.055, .055, .058), .75, .3, 90.)); plane("sea", -9000, 9000, 40, 9000, -4., water()); plane("shore", -400, 400, -50, 70, 0, sn); ridge(5200, 900, 9000, 3, sn); ridge(7800, 1300, 11000, 5, sn); tilt(11)
        if key == "meteors":
            st = sky.sky_state(slug, when, "clear", north_deg=north); boost = 10.; M = C.shower(st, 1500, 1, boost); f = [q for q in M if all(v[1] > .5 and abs(v[0] / v[1]) < .46 and .12 < v[2] / v[1] < .50 for v in (q["start"], q["end"]))]; times = [q["t"] + q["dur"] * .7 for q in f[:6]]; print("SHEET meteors in view", len(f), "of", len(M)); poses.append(C.SkyFire(sc, cam, M))
        else:
            fb = C.Fireball((-.42, .82, .50), (.30, .92, .16), t0=1., sunlit=key != "fireball"); poses.append(C.SkyFire(sc, cam, (), fb, light=.10 if key == "fireball" else .05))
    elif key == "rainbow":
        st0 = sky.sky_state("iceland", "2027-08-20T18:30", "shower"); ax = sky.rainbow(st0)["axis"]; north = math.degrees(math.atan2(ax[0], ax[1])) - 12; r = light("iceland", "2027-08-20T18:30", "shower", north); st = sky.sky_state("iceland", "2027-08-20T18:30", "shower", north_deg=north); g = mat("moss", (.075, .088, .040), .95, .5, .05, noise=.8); plane("land", -9000, 9000, -200, 9000, -.05, g); plane("road", -4, 4, -20, 900, 0, wet_road()); ridge(1500, 260, 4000, 3, g); ridge(3600, 700, 7000, 6, g); poses.append(C.Rainbow(st, sc, cam)); tilt(9); print("SHEET bow", poses[0].info)
    elif key == "skylanterns":
        r = light("elysium", "2027-09-15T19:40", "clear", 270.); plane("road", -6, 7, -20, 60, 0, wet_road()); plane("sea", -9000, 9000, 60, 9000, -2., water()); ridge(3000, 500, 6000, 4, mat("hill", (.03, .04, .03), .9)); poses.append(C.LanternScene(C.Lanterns(170, ((-55, 45), (60, 170)), ground=0.), sc, cam)); tilt(8)
    elif key == "dress":
        _, theme, place = name.split(":"); import buildings as B
        B_ = {"city": ("new-york", {"tenement": 3, "rowhouse": 3, "prewar": 1}, 9.0, 0., 0.), "village": ("amalfi", {"amalfi": 1}, 5.6, 0., .3), "mountain": ("swiss-alps", {"chalet": 3}, 8.5, 5., 1.5)}[place]; slug, styles, half, gap, setback = B_
        when = {"halloween": "2026-10-30T18:50", "winter": "2026-12-20T17:20", "newyear": "2026-12-31T21:00", "lanterns": "2027-08-14T20:40"}[theme]; r = light(slug, when if not (theme == "lanterns" and place == "mountain") else "2027-08-01T21:20", "clear", 30.); snow = place == "mountain" and theme in ("winter", "newyear"); kit = B.Kit("cel_" + place, seed=7, route=[(0, 0, 0), (0, 140, 0)])
        for sd, x in (("right", half), ("left", -half)):
            kit.street([(x, 4, 0), (x, 130, 0)], side=sd, styles=styles, gap=gap, setback=setback, floors=(2, 3) if place != "city" else (4, 6), **({"ground": "shop"} if place == "city" else {}), **({"snow": .3} if snow else {}))
        h = float(when[11:13]) + float(when[14:]) / 60; kit.build(); B.set_env(hour=h, wet=.6 if place != "mountain" else 0., snow=.8 if snow else 0., grime=.4); sn = mat("snowy", (.72, .76, .82), .7, .35, 1.2, noise=.25); plane("pave", -60, 60, -30, 400, -.02, sn if snow else mat("stone", (.12, .115, .105), .75, .35, 6.)); plane("road", -3.4, 3.4, -30, 400, .01, wet_road() if not snow else mat("packed", (.40, .42, .45), .55, .4, 3.))
        if place != "city":
            ridge(420, 420, 1500, 9, sn if snow else mat("hill", (.03, .035, .025), .95))
        anchors = D.anchors_from_kit(kit, 15., [[0, 4, 0], [0, 130, 0]], 6.6 if place == "city" else 5.4, half - .3); anchors += [dict(tag="square", pos=(half - 1.8 if place != "village" else 3.9, 17., 0), yaw=0.)]; poses.append(D.Dress(theme, place, anchors, seed=3, density=.75, gain=1., lights=14))
        n_l = 0
        for q in sorted(kit.lights(), key=lambda q: np.linalg.norm(np.array(q["pos"]) - [0, 10, 2]))[:10]:
            d = bpy.data.lights.new("kl", "AREA"); d.energy, d.color, d.size = q["watts"] * .6, q["color"][:3], .8; o = X.obj("kl", d); o.location = q["pos"]; from mathutils import Vector; o.rotation_euler = Vector([-v for v in q["dir"]]).to_track_quat("Z", "Y").to_euler(); o.visible_camera = o.visible_glossy = False; n_l += 1
        cam.location = (.9 if place != "village" else 0, 2., 1.38); tilt(1.5)
    print("SHEET built", name, round(time.time() - t0, 1), "s")
    for i, t in enumerate(times):
        f = int(round(t * 30)) + 1; t1 = time.time(); sc.frame_set(f)
        for p in poses:
            p.pose(f)
        sc.render.filepath = os.path.join(out, f"{name.replace(':', '_')}_{i}.png"); bpy.ops.render.render(write_still=True); print("SHEET", name, round(t, 2), f"{time.time() - t1:.1f}s peak {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6:.2f} GB")


if __name__ == "__main__":
    main()
