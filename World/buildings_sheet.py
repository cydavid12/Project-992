"""Test scenes for the building kit (owner w25/buildings2). Runs in Blender through Tools/bl.

Tools/bl light World/buildings_sheet.py -- CITY VIEW:TIME[:wet] ... [--lib DIR] [--out DIR] [--size 640] [--spp 24] [--move N]
CITY: newyork dubai miami amalfi alps nocturne. VIEW: near (8 m) mid (30 m) sky (skyline). TIME: day night.
--lib points at another copy of World/ so the same scene can be compared before and after a change. --move N renders N moving frames.
"""
import math
import os
import random
import sys
import time

import bpy
from mathutils import Vector

A = sys.argv[sys.argv.index("--") + 1:]


def opt(k, d):
    if k in A:
        i = A.index(k)
        v = A[i + 1]
        del A[i:i + 2]
        return type(d)(v)
    return d


HERE = os.path.dirname(os.path.abspath(__file__))
PROF, LODMIN, LIB, OUT, SIZE, SPP, MOVE = opt("--prof", 0), opt("--lodmin", 0), opt("--lib", HERE), opt("--out", "/tmp"), opt("--size", 640), opt("--spp", 24), opt("--move", 0)
sys.path.insert(0, LIB)
import buildings as B                                                      # noqa: E402

if LODMIN:                                                                 # look at a lighter version from close by
    _auto = B.Kit._lod
    B.Kit._lod = lambda k, at, reach: max(LODMIN, _auto(k, at, reach))
ROUTE = [(0, -40, 0), (0, 320, 0)]


def _env_keys():
    import buildings_mat
    return buildings_mat.ENV


def pick(d):
    """Only the styles this copy of the kit has."""
    return {k: v for k, v in d.items() if k in B.STYLES}


def city(name):
    k, far, H = B.Kit(name, seed=7, route=ROUTE), None, 0
    r = random.Random(4)
    if name == "newyork":
        H = 13
        k.street([(H, 0, 0), (H, 300, 0)], "right", pick({"tenement": 4, "prewar": 2, "theatre": .8, "warehouse": .6}), floors=(4, 11), ground=None)
        k.street([(-H, 0, 0), (-H, 300, 0)], "left", pick({"prewar": 3, "tenement": 2, "theatre": .8, "deco_tower": .5}), floors=(5, 14))
        k.skyline((0, 960), (60, 580), 46, {"deco_tower": 2, "glass_tower": 3, "prewar": 1}, (70, 300))
    elif name == "dubai":
        H = 26
        for s in (1, -1):
            y = 0
            while y < 320:
                w = r.uniform(28, 42)
                k.add("condo" if r.random() < .2 else "glass_tower", at=(s * H, y + w / 2, 0), yaw=B.face(s * H, 0, 0, 0), width=w, depth=34, height=r.uniform(70, 230))
                y += w + r.uniform(6, 14)
        k.skyline((0, 1010), (90, 620), 55, {"glass_tower": 5, "condo": 1}, (80, 330))
        k.add("super_tower", at=(-150, 1500, 0))
    elif name == "miami":
        H = 14
        k.street([(H, 0, 0), (H, 300, 0)], "right", "deco_hotel", floors=(3, 5), gap=2.5)
        k.street([(-H, 0, 0), (-H, 300, 0)], "left", pick({"condo": 2, "glass_tower": 1, "deco_hotel": 1}), gap=6)
        k.skyline((0, 1000), (90, 600), 40, {"condo": 4, "glass_tower": 3}, (50, 200))
    elif name == "amalfi":
        H = 6.5
        k.street([(H, 0, 0), (H, 300, 0)], "right", "amalfi", floors=(2, 4))
        for row in range(1, 5):
            k.street([(H + 13 * row, 0, 6 * row), (H + 13 * row, 300, 6 * row)], "right", "amalfi", floors=(2, 3))
        k.street([(-H - 1, 110, 0), (-H - 1, 300, 0)], "left", "amalfi", floors=(1, 3), gap=3)
        k.add("amalfi_church", at=(-H - 4, 88, 0), yaw=B.face(-10, 88, 0, 88))
    elif name == "alps":
        H = 8
        k.street([(H, 0, 0), (H, 300, 0)], "right", {"chalet": 3, "alpine_hotel": 2}, gap=5)
        k.street([(-H, 0, 0), (-H, 300, 0)], "left", {"chalet": 2, "alpine_hotel": 2}, gap=7)
    elif name == "nocturne":
        H = 13
        kw = {"granite_block": 3, "press_building": 2, "gothic": 2, "gothic_tower": 1}
        k.street([(H, 0, 0), (H, 210, 0)], "right", pick(kw), floors=(5, 9))
        k.street([(-H, 0, 0), (-H, 130, 0)], "left", pick(kw), floors=(5, 9))
        if "courthouse" in B.STYLES:
            k.add("courthouse", at=(-H - 6, 166, 0), yaw=B.face(-H, 166, 0, 166))
            k.add("station", at=(0, 300, 0), yaw=0)
        k.skyline((0, 900), (120, 480), 34, pick({"deco_tower": 2, "granite_block": 1, "press_building": 1, "gothic_tower": 3}), (60, 200))
    return k, H


def ground(H):
    def mat(n, col, rough):
        m = bpy.data.materials.new(n)
        m.use_nodes = True
        t = m.node_tree
        b = t.nodes["Principled BSDF"]
        no, ramp, geo = t.nodes.new("ShaderNodeTexNoise"), t.nodes.new("ShaderNodeMapRange"), t.nodes.new("ShaderNodeNewGeometry")
        no.inputs["Scale"].default_value, no.inputs["Detail"].default_value = .35, 6
        t.links.new(geo.outputs["Position"], no.inputs["Vector"])
        t.links.new(no.outputs["Fac"], ramp.inputs[0])
        ramp.inputs[1].default_value, ramp.inputs[2].default_value = .4, .6
        t.links.new(ramp.outputs[0], b.inputs["Roughness"])
        b.inputs["Base Color"].default_value = (*col, 1)
        return m, ramp, rough
    out = []
    for n, x0, x1, z, col in (("land", -4000, 4000, -.17, (.05, .048, .045)), ("road", -H + 4, H - 4, -.15, (.035, .035, .036)), ("walkR", H - 4, H + 60, 0, (.20, .19, .175)), ("walkL", -H - 60, -H + 4, 0, (.20, .19, .175))):
        if n[0] == "w" and H < 10:
            x0, x1 = (H - 1.2, x1) if n == "walkR" else (x0, -H + 1.2)
        me = bpy.data.meshes.new(n)
        y0, y1 = (-3000, 6000) if n == "land" else (-60, 330)
        me.from_pydata([(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], [], [(0, 1, 2, 3)])
        m, ramp, _ = mat("GR_" + n, col, .8)
        me.materials.append(m)
        bpy.context.scene.collection.objects.link(bpy.data.objects.new(n, me))
        out.append(ramp)
    return out


def lamp(kind, pos, col, watts, size, d=(0, 0, -1)):
    l = bpy.data.lights.new("L", kind)
    l.color, l.energy = col, watts
    if kind == "AREA":
        l.size = size
    else:
        l.shadow_soft_size = size
    o = bpy.data.objects.new("L", l)
    o.location = pos
    o.rotation_euler = Vector(d).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.collection.objects.link(o)
    return o


def main():
    name, shots = A[0], [a.split(":") for a in A[1:]]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    t0 = time.time()
    kit, H = city(name)
    t1 = time.time()
    if PROF:
        import cProfile
        import pstats
        pr = cProfile.Profile()
        pr.runcall(kit.build)
        pstats.Stats(pr).sort_stats("tottime").print_stats(14)
        return
    kit.build()
    print("PLAN", round(t1 - t0, 1), "s")
    st = kit.stats()
    print("BUILT", name, round(time.time() - t0, 1), "s", {k: v for k, v in st.items()}, flush=True)
    ramps = ground(H)
    s.render.engine = "CYCLES"
    c = s.cycles
    c.samples, c.use_denoising, c.max_bounces, c.diffuse_bounces, c.glossy_bounces, c.transparent_max_bounces = SPP, True, 5, 2, 3, 10
    c.sample_clamp_indirect = 4
    s.view_settings.view_transform = "AgX"
    s.render.resolution_x, s.render.resolution_y = SIZE, SIZE * 9 // 16
    s.render.image_settings.file_format = "PNG"
    cam = bpy.data.objects.new("C", bpy.data.cameras.new("C"))
    s.collection.objects.link(cam)
    s.camera, cam.data.clip_end = cam, 12000
    w = s.world = bpy.data.worlds.new("W")
    w.use_nodes = True
    bg = w.node_tree.nodes["Background"]
    env = w.node_tree.nodes.new("ShaderNodeTexEnvironment")
    blue = w.node_tree.nodes.new("ShaderNodeTexSky")                      # clear day; the sun itself is a lamp
    blue.sun_disc, blue.sun_elevation, blue.sun_rotation = False, .72, math.atan2(-.62, -.42)
    hd = os.path.join(HERE, "..", "cache", "polyhaven", "hdris")
    night = []
    x = H - 1.6
    for y in range(-10, 300, 32):
        for sx in (1, -1):
            night.append(lamp("POINT", (sx * (H - 5), y + 8 * sx, 7.5), (1, .70, .42), 900, .18))
    sun = lamp("SUN", (0, 0, 50), (1, .93, .84), 3.4, .009, (.62, .42, -.66))
    views = {"near": ((H - 8, 58, 1.6), (H, 66, 2.6), 28), "mid": ((-H * .35, 22, 1.9), (H * .62, 62, 8.0), 28), "sky": ((40, -900, 45), (0, 600, 70), 42)}
    if name == "nocturne":
        views["civic"] = ((3, 125, 2), (-19, 176, 15), 22)
        views["spire"] = ((9, 112, 2), (-17, 172, 46), 15)
        views["spire2"] = ((95, 150, 48), (-19, 168, 50), 40)
        views["end"] = ((0, 238, 2), (0, 300, 9), 24)
    for i in range(3):                                                        # flat elevation of the right side, to look for repeats
        views[f"elev{i}"] = ((H - 6, 55 + 100 * i, 14), (H, 55 + 100 * i, 14), 35)
    show = next((b for b in kit.buildings if b.style == "theatre" and 20 < b.at[1] < 280), None)
    if show:
        k = 1 if show.at[0] > 0 else -1
        views["show"] = ((show.at[0] - k * 15, show.at[1] - 17, 1.8), (show.at[0], show.at[1] + 1, 6.5), 26)
    if name == "dubai":
        views["mid"] = ((-6, 10, 2), (H * .7, 70, 22), 24)
    shop = [l for l in kit.lights()]
    lit = []
    for view, tod, *wet in shots:
        for o in lit:
            bpy.data.objects.remove(o)
        lit = []
        e, tgt, lens = views[view]
        cam.location, cam.data.lens = e, lens
        cam.data.type, cam.data.ortho_scale = ("ORTHO", 118) if view.startswith("elev") else ("PERSP", 6)
        cam.rotation_euler = (Vector(tgt) - Vector(e)).to_track_quat("-Z", "Y").to_euler()
        is_n = tod == "night"
        B.set_env(hour=21.2 if is_n else 15.5, wet=.8 if wet else 0, grime=.55, gain=1.0 if is_n else .3, **({"pixel": 36 / lens / SIZE} if "pixel" in _env_keys() else {}))
        for r in ramps:
            r.inputs[3].default_value, r.inputs[4].default_value = (.05, .4) if wet else (.7, .95)
        hdri = "rogland_clear_night.hdr" if is_n else "kloofendal_overcast_puresky.hdr" if wet else "snow_field_2_puresky.hdr"
        for im in [q for q in bpy.data.images if q.filepath.endswith(".hdr") and not q.filepath.endswith(hdri)]:
            env.image = None
            bpy.data.images.remove(im)
        env.image = bpy.data.images.load(os.path.join(hd, hdri), check_existing=True)
        clear = not is_n and not wet
        bg.inputs[1].default_value = .35 if is_n else 1.0 if wet else .13
        w.node_tree.links.new((blue if clear else env).outputs[0], bg.inputs[0])
        sun.hide_render = is_n or bool(wet)
        for o in night:
            o.hide_render = not is_n
        if is_n:
            near = sorted(shop, key=lambda l: (Vector(l["pos"]) - Vector(tgt)).length)[:26]
            for l in near:
                if l["kind"] != "beacon":
                    lit.append(lamp("AREA", l["pos"], l["color"], l["watts"] * .8, max(.1, l["size"] * .5), l["dir"]))
        s.view_settings.exposure = 1.0 if is_n else .9
        for f in range(max(1, MOVE)):
            t1 = time.time()
            if MOVE:
                cam.location = Vector(e) + Vector((0, 1.1 * f, 0))         # about 120 km/h at 30 fps
                c.seed = f
            s.render.filepath = os.path.join(OUT, f"{name}_{view}_{tod}{'_wet' if wet else ''}{f'_{f:02d}' if MOVE else ''}.png")
            bpy.ops.render.render(write_still=True)
            hwm = next(l for l in open("/proc/self/status") if l.startswith("VmHWM")).split()[1] if os.path.exists("/proc/self/status") else 0
            print("SHOT", s.render.filepath, round(time.time() - t1), "s peak MB", int(hwm) // 1024, flush=True)


main()
