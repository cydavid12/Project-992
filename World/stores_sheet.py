"""Test scenes for the hero stores and landmarks. Tools/bl light World/stores_sheet.py -- SHOP:DIST:TIME ... [--out DIR] [--size 640] [--spp 32] [--city newyork]
DIST: 6 or 15 (metres from the glass), or a street view: street. TIME: day night daywet nightwet."""
import math
import os
import random
import sys
import time

import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import buildings as B                                                      # noqa: E402
import stores                                                              # noqa: E402

A = sys.argv[sys.argv.index("--") + 1:]


def opt(k, d):
    if k in A:
        i = A.index(k)
        v = A[i + 1]
        del A[i:i + 2]
        return type(d)(v)
    return d


OUT, SIZE, SPP, PEOPLE, LENS = opt("--out", "/tmp"), opt("--size", 640), opt("--spp", 32), opt("--people", 1), opt("--lens", 0)
OVER = dict(konbini="precast", ramen="stucco", arcade="precast", drugstore="precast")
STYLE = {}
for k, st in dict(tokyo="konbini ramen arcade drugstore", newyork="deli diner pizza sneaker electronics pharmacy theatre", miami="hotel surf icecream ventanita", dubai="showroom jewellery dcafe metro",
                  amalfi="ceramics lemons gelateria bar tabacchi", nocturne="bookshop pawnshop courier nightpharmacy", alps="bakery ski", norway="grocery harbourcafe fuel").items():
    for q in st.split():
        STYLE[q] = k
UP = dict(tokyo=("tenement", dict(wall="precast_white", floors=5, rooftop=False)), newyork=("tenement", dict(floors=5)), miami=("deco_hotel", dict(floors=3)), dubai=("glass_tower", dict(height=90)),
          amalfi=("amalfi", dict(floors=3)), nocturne=("granite_block", dict(floors=6)), alps=("alpine_hotel", dict(floors=4)), norway=("farmhouse", dict(floors=2)))


def ground(wet, kerb=4.2):
    """Pavement of slabs, granite kerb, asphalt with worn wheel tracks; wetness follows the switchboard."""
    import buildings_mat as BM

    def mat(n, kind):
        m, g = BM._mat("GR_" + n)
        e = BM._env(g)
        p = BM.S(g, g.node("ShaderNodeNewGeometry", (), None).outputs["Position"])
        x, y, z = g.sep(p)
        big, fine = g.noise(p, .45, 5.0, .6), g.noise(p, 60.0, 4.0, .7)
        if kind == "walk":
            fx, fy = (x / .9 + g.m("FLOOR", y / .6) * .5) % 1.0, (y / .6) % 1.0
            j = g.m("MAXIMUM", g.step(g.m("ABSOLUTE", fx - .5), .492, .498), g.step(g.m("ABSOLUTE", fy - .5), .488, .497))
            r = g.rnd(g.m("FLOOR", x / .9 + g.m("FLOOR", y / .6) * .5), g.m("FLOOR", y / .6))
            col = g.mix(j * .8, BM._vary(g, g.mix(big, (.20, .19, .175), (.31, .30, .28)), r, .82, 1.12), (.06, .055, .05))
            gum = g.step(g.node("ShaderNodeTexVoronoi", {"Vector": p, "Scale": 2.2}, 0), .045, .03)
            col = g.mix(gum * .6, col, (.05, .05, .05))
            h = j * -.003 + fine * .0006
        else:
            col = g.mix(fine, (.022, .022, .023), (.075, .073, .070))
            col = g.mix(g.step(big, .45, .7) * .4, col, (.03, .03, .031))
            h = fine * .004
        pud = g.step(big, .50, .60)
        w = e["wet"]
        col = g.mix(w * .6, col, g.mix(1.0, col, (.35, .35, .37), "MULTIPLY"))
        ro = g.lerp(w, .82, g.lerp(pud, .34, .03))
        return BM._finish(m, g, col, ro, 0.0, BM._bump(g, h * (1 - w * pud * .95)))
    for n, y0, y1, z in (("walk", -kerb, 60, 0), ("road", -60, -kerb - .15, -.14)):
        me = bpy.data.meshes.new(n)
        me.from_pydata([(-90, y0, z), (90, y0, z), (90, y1, z), (-90, y1, z)], [], [(0, 1, 2, 3)])
        me.materials.append(mat(n, n))
        bpy.context.scene.collection.objects.link(bpy.data.objects.new(n, me))
    from buildings_mesh import Mesh
    import stores_build
    m = Mesh()
    for i in range(-40, 40):
        m.box(i * 1.0 + .004, i * 1.0 + .996, -kerb - .15, -kerb, -.3, .004, stores.C(150, 146, 140, rough=.7, k="out"), .012)
    o = bpy.data.objects.new("kerb", stores_build.to_mesh("kerb", m, dict(over={}, rects={}, sign="", pack="")))
    o["bld"] = [.5, .5, 0.0]
    bpy.context.scene.collection.objects.link(o)


def light(kind, pos, col, watts, size, d=(0, 0, -1)):
    l = bpy.data.lights.new("L", kind)
    l.color, l.energy = col, watts
    if kind == "SUN":
        l.angle = size
    else:
        l.shadow_soft_size = size
    o = bpy.data.objects.new("L", l)
    o.location, o.rotation_euler = pos, Vector(d).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.collection.objects.link(o)
    return o


def world(s):
    w = s.world = bpy.data.worlds.new("W")
    w.use_nodes = True
    env = w.node_tree.nodes.new("ShaderNodeTexEnvironment")
    bg = w.node_tree.nodes["Background"]
    w.node_tree.links.new(env.outputs[0], bg.inputs[0])
    return env, bg


def setup():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    c = s.cycles
    c.samples, c.use_denoising, c.max_bounces, c.diffuse_bounces, c.glossy_bounces, c.transparent_max_bounces = SPP, True, 7, 3, 3, 24
    c.sample_clamp_indirect = 5
    c.use_adaptive_sampling, c.adaptive_threshold = True, .03
    s.view_settings.view_transform = "AgX"
    s.view_settings.look = "AgX - Medium High Contrast"
    s.render.resolution_x, s.render.resolution_y = SIZE, SIZE * 9 // 16
    cam = bpy.data.objects.new("C", bpy.data.cameras.new("C"))
    s.collection.objects.link(cam)
    s.camera, cam.data.clip_end = cam, 9000
    return s, cam


def shoot(s, name):
    t = time.time()
    s.render.filepath = os.path.join(OUT, name + ".png")
    bpy.ops.render.render(write_still=True)
    hwm = next(l for l in open("/proc/self/status") if l.startswith("VmHWM")).split()[1] if os.path.exists("/proc/self/status") else 0
    print("SHOT", s.render.filepath, round(time.time() - t), "s peak MB", int(hwm) // 1024, flush=True)


def when(s, env, bg, sun, street, tod, sts, lens, gain_day=.55):
    night, wet = tod.startswith("night"), tod.endswith("wet")
    for st in sts:
        st.set_env(hour=20.7 if night else 14.5, wet=.85 if wet else 0.0, grime=.55, gain=1.0 if night else gain_day, pixel=36 / lens / SIZE)
    hd = os.path.join(HERE, "..", "cache", "polyhaven", "hdris")
    env.image = bpy.data.images.load(os.path.join(hd, "rogland_clear_night.hdr" if night else "kloofendal_overcast_puresky.hdr" if wet else "snow_field_2_puresky.hdr"), check_existing=True)
    bg.inputs[1].default_value = .30 if night else .9 if wet else .55
    sun.hide_render = night or wet
    for o in street:
        o.hide_render = not night
    s.view_settings.exposure = .55 if night else .35


def main():
    jobs = [a.split(":") for a in A]
    by = {}
    for j in jobs:
        by.setdefault(j[0], []).append(j[1:])
    for k, shots in by.items():
        s, cam = setup()
        t0 = time.time()
        row = k[4:] if k.startswith("row_") else ""                         # row_CITY: its shops side by side
        city = row or STYLE.get(k, "newyork")
        st = stores.Street(k, 3)
        import stores_places, stores_shops                                  # noqa: E401, F401
        names = [q for q, c in STYLE.items() if c == row and q not in ("fuel", "metro")][:4] if row else [k]
        w, S = sum(stores.SIZE[q][0] for q in names), None
        x0, row_s = -w / 2, []
        for q in names:
            row_s.append(st.add(q, (x0 + stores.SIZE[q][0] / 2, 0, 0), 0.0, people=bool(PEOPLE)))
            x0 += stores.SIZE[q][0]
        S = row_s[0]
        cam.location = (0, -6, 1.6)
        kit = B.Kit("bg", seed=5, route=[(-60, -8, 0), (60, -8, 0)])
        style, kw = UP[city]
        if k not in ("newsstand", "fuel", "metro"):
            for i, q in enumerate(row_s):
                st.over(kit, style, q, seed=i + 1, **kw)
        st.build(s.collection, camera=(0, -6, 1.6), season="summer" if city in ("miami", "dubai", "amalfi") else "winter" if city in ("alps", "norway") else "autumn")
        for q, sd in ((-1, 11), (1, 12)):
            x = q * w / 2
            for i in range(3):
                ww = (9, 11, 8)[i]
                if style != "glass_tower" or i == 0:
                    kit.add(style, at=(x + q * ww / 2, 0, 0), yaw=0, width=ww, seed=sd + i, **{a: b for a, b in kw.items() if a != "rooftop"})
                x += q * ww
        for i in range(-5, 6):                                              # other side of the street, for reflections
            kit.add(style, at=(i * 12, -22, 0), yaw=math.pi, width=11.5, seed=40 + i, **{a: b for a, b in kw.items() if a != "rooftop"})
        kit.build(s.collection)
        for l in kit.lights():
            if l["kind"] != "beacon" and l["pos"][2] < 6 and abs(l["pos"][0]) < 26:
                street_l = light("POINT", l["pos"], l["color"], l["watts"] * .5, .15)
                street_l["k"] = 1
        ground(0)
        street = [o for o in s.collection.objects if o.get("k")]
        for i in range(-3, 4):
            street.append(light("POINT", (i * 24 + 9, -4.9, 7.5), (1, .72, .45), 700, .2))
        sun = light("SUN", (0, 0, 40), (1, .93, .84), 3.6, .009, (.42, .60, -.72))
        env, bg = world(s)
        print("BUILT", k, round(time.time() - t0, 1), "s goods", sum(len(v) for v in S["f"].items.values()), "shell tris", S["f"].m.tris(), flush=True)
        for dist, tod in shots:
            if dist == "street":
                e, t, L = (-w / 2 - (0 if row else 9), -6.2, 1.7), (w * .1, .4, 1.9), 26 if row else 30
            else:
                D = float(dist)
                e, t, L = (-D * .32, -D, 1.55), (.1, 0, 1.75), max(16, min(40, 36 * D * 1.06 / (w + 1.2)))
            L = LENS or L
            cam.location, cam.data.lens = e, L
            cam.rotation_euler = (Vector(t) - Vector(e)).to_track_quat("-Z", "Y").to_euler()
            when(s, env, bg, sun, street, tod, [st], L)
            shoot(s, f"{k}_{dist}_{tod}")


if __name__ == "__main__":
    main()
