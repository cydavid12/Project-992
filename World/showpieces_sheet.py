"""Previews: Tools/bl light World/showpieces_sheet.py -- OUTDIR event [t,t,...|-] [crop width px] [samples] [full]
First cell is the whole chase-camera frame; the others are the crop at the resolution of a 2560 px frame scaled by the crop."""
import math
import os
import resource
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def compose(src, dst, cell=226):
    """python3 World/showpieces_sheet.py compose DIR OUT.jpg   (needs Pillow, no Blender): one strip per event, whole frame first."""
    import glob
    from PIL import Image, ImageDraw
    import showpieces as S
    rows = []
    for name in S.EVENTS:
        f = [os.path.join(src, f"{name}_{k}.png") for k in ("full", *range(8))]; f = [q for q in f if os.path.exists(q)]
        if f:
            im = [Image.open(q).convert("RGB") for q in f]; rows.append((name, [i.resize((cell, max(1, round(i.height * cell / i.width))), Image.LANCZOS) for i in im]))
    H = [max(i.height for i in r) + 16 for _, r in rows]; o = Image.new("RGB", ((cell + 3) * 7, sum(H)), (16, 16, 18)); d = ImageDraw.Draw(o); y = 0
    for (name, r), h in zip(rows, H):
        d.text((4, y + 2), f"{name}: whole frame, then the event over time", fill=(225, 225, 225)); [o.paste(i, (j * (cell + 3), y + 14)) for j, i in enumerate(r)]; y += h
    q = 90
    while True:
        o.save(dst, quality=q, optimize=True, progressive=True)
        if os.path.getsize(dst) < 880000 or q < 40:
            break
        q -= 4
    print("sheet", o.size, "quality", q, os.path.getsize(dst) // 1000, "kB", len(rows), "events")


def main():
    import bpy
    import sky_blender
    import showpieces_scenes as Z
    a = sys.argv[sys.argv.index("--") + 1:]; out, name = a[0], a[1]; w = int(a[3]) if len(a) > 3 else 400; spp = int(a[4]) if len(a) > 4 else 32; os.makedirs(out, exist_ok=True); q = Z.SCENES[name]; times = [float(x) for x in a[2].split(",")] if len(a) > 2 and a[2] != "-" else q["t"]
    bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; r = sc.render; r.engine = "CYCLES"; c = sc.cycles; c.samples = spp; c.use_denoising = True; c.max_bounces = 6; c.volume_bounces = 2; c.transparent_max_bounces = 48; c.sample_clamp_indirect = 3; sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Medium High Contrast"; r.fps = 30
    cam = bpy.data.objects.new("c", bpy.data.cameras.new("c")); sc.collection.objects.link(cam); sc.camera = cam; cam.data.angle = math.radians(55); cam.data.clip_end = 90000; cam.location = q.get("eye", (0, 0, 1.38)); cam.rotation_euler = (math.radians(90 + q.get("tilt", 1.5)), 0, q.get("pan", 0.)); t0 = time.time()
    sky = sky_blender.ready(q["slug"], q["when"], q["wx"], sc, camera=cam, width=2048, north_deg=q.get("north", 0.)); poses = q["set"](sc, cam, sky); poses = poses if isinstance(poses, list) else [poses]
    if q.get("haze", True):
        sky_blender.apply_haze([m for m in bpy.data.materials if m.use_nodes and not m.get("p992_nohaze") and m.node_tree.get_output_node("CYCLES") and m.node_tree.get_output_node("CYCLES").inputs["Surface"].links])
    print("SHEET built", name, round(time.time() - t0, 1), "s", flush=True); x0, x1, y0, y1 = q["crop"]; full = "full" in a
    for i, t in enumerate(times):
        for whole in ((True, False) if i == q.get("key", 2) and not full else (full,)):
            f = int(round(t * 30)) + 1; t1 = time.time(); sc.frame_set(f); [p.pose(f) for p in poses]
            W = w if whole else int(w / (x1 - x0)); r.resolution_x, r.resolution_y = W, int(W * .65); r.use_border = r.use_crop_to_border = not whole; r.border_min_x, r.border_max_x, r.border_min_y, r.border_max_y = x0, x1, y0, y1; r.filepath = os.path.join(out, f"{name}_{'full' if whole else i}.png"); bpy.ops.render.render(write_still=True); print("SHEET", name, "full" if whole else "", round(t, 2), f"{time.time() - t1:.1f}s peak {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6:.2f} GB", flush=True)


if __name__ == "__main__":
    if "compose" in sys.argv[:2]:
        compose(sys.argv[2], sys.argv[3])
    else:
        main()
