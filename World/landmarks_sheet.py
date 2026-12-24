"""Landmark test views at true distance. Tools/bl light World/landmarks_sheet.py -- VIEW:TIME ... [--out DIR] [--size 640] [--spp 24]
VIEW: bridge bridgedeck tower towerfar screens screensnear church churchnear quay racks."""
import math
import os
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import stores_sheet as SS                                                  # noqa: E402
import buildings as B                                                      # noqa: E402
import landmarks as LM                                                     # noqa: E402
import buildings_mat as BM                                                 # noqa: E402

VIEW = {   # eye, target, lens
    "bridge": ((-330, -420, 6 - 38), (0, 60, 8), 30), "bridgedeck": ((8.6, -330, 1.5), (4, -243, 13), 26),
    "tower": ((14, -330, 2), (-6, 0, 215), 22), "towerfar": ((260, -1500, 30), (0, 0, 190), 45),
    "screens": ((-4, -46, 1.6), (3, 0, 17), 20), "screensnear": ((2, -15, 1.6), (12, 0, 9), 22),
    "church": ((-46, -62, 9), (4, 14, 13), 35), "churchnear": ((-7, -26, 1.6), (4, 6, 12), 24),
    "quay": ((-24, -34, 4.0), (2, 4, 6), 28), "racks": ((-13, -15, 1.7), (1, 0, 2.6), 26)}


def water(z):
    m, g = BM._mat("LM_water")
    p = BM.S(g, g.node("ShaderNodeNewGeometry", (), None).outputs["Position"])
    h = g.noise(p, .5, 6.0, .6) * .10 + g.noise(p, .06, 3.0) * .5
    BM._finish(m, g, (.010, .020, .024), .07, 0.0, BM._bump(g, h), ior=1.33)
    return plane("water", z, m)


def plane(n, z, m, r=6000):
    me = bpy.data.meshes.new(n)
    me.from_pydata([(-r, -r, z), (r, -r, z), (r, r, z), (-r, r, z)], [], [(0, 1, 2, 3)])
    me.materials.append(m)
    o = bpy.data.objects.new(n, me)
    bpy.context.scene.collection.objects.link(o)
    return o


def land(z, col=(.10, .10, .085)):
    m, g = BM._mat("LM_land")
    p = BM.S(g, g.node("ShaderNodeNewGeometry", (), None).outputs["Position"])
    n = g.noise(p, .7, 6.0, .65)
    BM._finish(m, g, g.mix(n, tuple(.6 * c for c in col), tuple(1.4 * c for c in col)), .9, 0.0, BM._bump(g, n * .08))
    return plane("land", z, m)


def main():
    for job in SS.A:
        v, tod = job.split(":")
        s, cam = SS.setup()
        kit = B.Kit("lm", seed=4, route=[VIEW[v][0], VIEW[v][1]])
        LM.prepare()
        lights = []
        if v.startswith("bridge"):
            br = LM.suspension_bridge(s.collection)
            lights += [o for o in br.values() if o.type == "LIGHT"]
            for y in range(-330, -100, 32):                                  # road lamps of the test scene
                lights.append(SS.light("POINT", (12.4, y, 8), (1, .72, .45), 1100, .2))
            water(-38.7)
            kit.skyline((60, 900), (0, 420), 46, {"deco_tower": 2, "glass_tower": 2, "prewar": 1}, (60, 230))
            for b in kit.buildings:
                b.at = (b.at[0], b.at[1], -36)
        elif v.startswith("tower"):
            kit.add("stepped_tower", at=(0, 0, 0))
            kit.skyline((0, 20), (150, 700), 60, {"deco_tower": 2, "glass_tower": 2, "prewar": 2}, (40, 170), keep_clear=[(-math.pi / 2, .28)])
            for q in (-1, 1):
                kit.street([(q * 24, -360, 0), (q * 24, -40, 0)][::1], "right" if q > 0 else "left", {"prewar": 2, "deco_tower": 1}, floors=(8, 18))
            land(-.02, (.05, .05, .05))
        elif v.startswith("screens"):
            for i, (f, w, x, h) in enumerate((("stack", 20, -21.5, 44), ("round", 24, 1, 48), ("blade", 18, 38, 40))):
                kit.add("screen_tower", at=(x, 0, 0), width=w, height=h, form=f, seed=i + 2)
            kit.street([(-60, 0, 0), (-32, 0, 0)][::-1], "left", "prewar", floors=(6, 9))
            for i in range(-3, 4):
                kit.add("prewar", at=(i * 25, -60, 0), yaw=math.pi, floors=8, seed=i + 60)
            SS.ground(0, 5)
        elif v.startswith("church"):
            kit.add("dome_church", at=(0, 0, 0))
            for i in range(9):
                for j in range(5):
                    kit.add("amalfi", at=(-54 + i * 13 + j * 3, 46 + j * 11, 3 + j * 8), seed=i * 7 + j)
            for i in range(3):
                kit.add("amalfi", at=(-22 - i * 11, 4 + 3 * i, 0), seed=90 + i)
            land(-.02, (.32, .28, .22))
        elif v == "quay":
            for i, x in enumerate((-13, 0, 12.5, 27)):
                kit.add("quay_house", at=(x, i % 2 * 1.5, 0), seed=i + 1, floors=(2, 3, 2, 3)[i], width=(9, 11, 9.5, 12)[i])
            for i in range(3):
                kit.add("rorbu", at=(-24 - i * 9, 4, 0), stilts=1.8, seed=i)
            water(0)
        else:
            LM.fish_racks(s.collection)
            LM.fish_racks(s.collection, (8, 14, 0), .1, seed=2, name="LM_racks2")
            kit.add("rorbu", at=(16, 30, 0), seed=3)
            kit.add("quay_house", at=(-4, 34, 0), stilts=.3, seed=2)
            land(0, (.11, .12, .06))
        kit.build(s.collection)
        for l in kit.lights():
            if l["kind"] == "screen" or (l["kind"] != "beacon" and l["pos"][2] < 7 and len(lights) < 24):
                o = SS.light("AREA", l["pos"], l["color"], l["watts"] * (1.0 if l["kind"] == "screen" else .6), .1, l["dir"])
                o.data.size = l["size"]
                o.visible_camera = o.visible_glossy = False
                lights.append(o)
        e, t, L = VIEW[v]
        cam.location, cam.data.lens = e, L
        cam.rotation_euler = (Vector(t) - Vector(e)).to_track_quat("-Z", "Y").to_euler()
        sun = SS.light("SUN", (0, 0, 90), (1, .92, .82), 3.4, .009, (.62, .52, -.58))
        env, bg = SS.world(s)
        SS.when(s, env, bg, sun, lights, tod, [], L)
        night, wet = tod.startswith("night"), tod.endswith("wet")
        BM.set_env(hour=20.0 if night else 14.5, wet=.85 if wet else 0.0, grime=.55, gain=1.0 if night else .45, pixel=36 / L / SS.SIZE)
        SS.shoot(s, f"lm_{v}_{tod}")


main()
