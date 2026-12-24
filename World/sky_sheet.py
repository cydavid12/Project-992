"""Preview sheet: Tools/bl light World/sky_sheet.py -- OUTDIR [indices] [frame]. Grey ball, chrome ball, neutral ground, chase camera height."""
import math
import os
import resource
import sys
import time

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sky_blender  # noqa: E402

# name, slug, local time, weather, camera bearing deg
SHOTS = [("alpine_morning", "swiss-alps", "2027-02-10T08:50", "clear", 75), ("norway_overcast", "norway", "2027-04-20T07:30", "overcast", 60),
         ("aurora_night", "norway", "2027-01-08T03:10", "clear", 0), ("amalfi_sunset", "amalfi", "2026-10-14T18:05", "clear", 230),
         ("dubai_dawn", "dubai", "2027-01-10T07:22", "haze", 91), ("moonlit_night", "elysium", "2026-12-24T03:30", "broken", 275),
         # second sheet: the wet, white and city skies, and the moon itself
         ("iceland_broken_day", "iceland", "2027-06-01T07:00", "broken", 130), ("alps_snowfall", "swiss-alps", "2027-01-20T09:10", "snow", 100), ("norway_rain", "norway", "2027-05-01T04:40", "rain", 60),
         ("miami_broken_sunset", "miami", "2027-03-10T18:05", "broken", 250), ("tokyo_rain_night", "tokyo", "2027-04-20T22:30", "rain", 320), ("moon_in_frame", "elysium", "2026-12-24T05:45", "clear", 283)]


def main():
    a = sys.argv[sys.argv.index("--") + 1:]
    out = a[0]; pick = [int(i) for i in a[1].split(",")] if len(a) > 1 else range(len(SHOTS)); frame = int(a[2]) if len(a) > 2 else 1
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"; sc.cycles.samples = 48; sc.cycles.use_denoising = True
    sc.render.resolution_x, sc.render.resolution_y = 600, 375
    sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Medium High Contrast"

    def mat(n, c, r, m=0):
        k = bpy.data.materials.new(n); k.use_nodes = True; b = k.node_tree.nodes["Principled BSDF"]
        b.inputs["Base Color"].default_value = (c, c, c, 1); b.inputs["Roughness"].default_value = r; b.inputs["Metallic"].default_value = m
        return k
    bpy.ops.mesh.primitive_plane_add(size=16000); bpy.context.object.data.materials.append(mat("ground", .18, .9))
    piv = bpy.data.objects.new("piv", None); sc.collection.objects.link(piv)
    for x, m in ((-.85, mat("grey", .18, .6)), (.85, mat("chrome", .95, .02, 1))):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=96, ring_count=64, radius=.7, location=(x, 6.5, .7))
        o = bpy.context.object; bpy.ops.object.shade_smooth(); o.data.materials.append(m); o.parent = piv
    for i, (x, y, h) in enumerate(((-300, 900, 60), (420, 1900, 140), (-1100, 3600, 330), (900, 5600, 500))):  # haze depth markers
        bpy.ops.mesh.primitive_cone_add(vertices=64, radius1=h * 2.2, depth=h, location=(x, y, h / 2)); o = bpy.context.object
        o.data.materials.append(bpy.data.materials["ground"]); o.parent = piv
    cd = bpy.data.cameras.new("c"); cam = bpy.data.objects.new("c", cd); sc.collection.objects.link(cam); sc.camera = cam
    cd.lens = 28; cam.location = (0, 0, 1.25); cam.rotation_euler = (math.radians(98), 0, 0); cam.parent = piv
    hazed = False
    for i in pick:
        name, slug, when, wx, brg = SHOTS[i]; t = time.time()
        r = sky_blender.ready(slug, when, wx, sc, camera=cam)
        if not hazed:
            hazed = sky_blender.apply_haze()
        piv.rotation_euler[2] = -math.radians(brg); sc.frame_set(frame); t1 = time.time()
        sc.render.filepath = os.path.join(out, f"{name}_{frame}.png"); bpy.ops.render.render(write_still=True)
        s = r["state"]
        print("SHEET", name, "sun", s["sun"]["alt_deg"], s["sun"]["az_deg"], "moon", s["moon"]["alt_deg"], s["moon"]["az_deg"], "ev", s["exposure"]["ev100"], "aur", s["aurora"]["intensity"],
              f"setup {t1 - t:.1f}s render {time.time() - t1:.1f}s peak {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6:.2f} GB")


if __name__ == "__main__":
    main()
