"""Tools/bl heavy Locations/nocturne/preview.py -- --track DIR --out DIR --frames 0,300 [--clip loop] [--size 960x624] [--samples 24] [--quality final] [--car lib.blend] [--check] [--save]"""
import argparse, json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
ap = argparse.ArgumentParser()
for n, d in (("track", ""), ("out", ""), ("frames", "0"), ("clip", "loop"), ("size", "640x416"), ("quality", "final"), ("car", ""), ("events", "")): ap.add_argument("--" + n, default=d)
ap.add_argument("--strips", type=int, default=0, help="render a large still in N overlapping horizontal strips (F_s0.png ...), each a separate short render"); ap.add_argument("--samples", type=int, default=20); ap.add_argument("--threshold", type=float, default=.03); ap.add_argument("--check", action="store_true"); ap.add_argument("--jpg", action="store_true")
a = ap.parse_args(sys.argv[sys.argv.index("--") + 1:]); t0 = time.time(); os.makedirs(a.out, exist_ok=True)
import scene
rss = lambda: round(int(next(l for l in open("/proc/self/status") if l.startswith("VmRSS")).split()[1]) / 2**20, 2)
hwm = lambda: round(int(next(l for l in open("/proc/self/status") if l.startswith("VmHWM")).split()[1]) / 2**20, 2)
if not os.path.exists(a.track + "/loop.npz"): scene.prepare(a.track)
if os.environ.get("PROF"):
    import cProfile, pstats; pr = cProfile.Profile(); pr.enable()
scene.CAR_LIB = a.car or None
L = scene.build(a.clip, a.track, a.quality, tuple(e for e in a.events.split(",") if e))
if os.environ.get("PROF"):
    pr.disable(); pstats.Stats(pr).sort_stats("cumtime").print_stats(38)
sc = bpy.context.scene; r, cy = sc.render, sc.cycles
r.resolution_x, r.resolution_y, r.resolution_percentage = *[int(v) for v in a.size.split("x")], 100
cy.samples, cy.adaptive_threshold, cy.use_adaptive_sampling = a.samples, a.threshold, True; cy.debug_use_compact_bvh = True
r.use_persistent_data = False
r.image_settings.file_format = "PNG"
print("BUILT", round(time.time() - t0, 1), "s peak", hwm(), "GB", flush=True)
for f in [int(x) for x in a.frames.split(",")]:
    t = time.time(); info = L.frame(f); t1 = time.time(); print('RSS', rss())
    if a.check:
        print("SET", f, info, round(t1 - t, 1)); continue
    if os.environ.get('TIMING'):
        cy.samples = 1; q = time.time(); bpy.ops.render.render(); print('ONE SAMPLE', round(time.time() - q, 1)); cy.samples = a.samples
    if a.strips:
        r.use_border = r.use_crop_to_border = True; r.border_min_x, r.border_max_x = 0., 1.
        for i in range(a.strips):
            t = time.time(); fn = f"{a.out}/{a.clip}_{f:04d}_s{i}.png"
            if os.path.exists(fn): continue
            lo, hi = max(0, r.resolution_y * i // a.strips - 32), min(r.resolution_y, r.resolution_y * (i + 1) // a.strips + 32)      # from the bottom
            r.border_min_y, r.border_max_y = lo / r.resolution_y, hi / r.resolution_y; r.filepath = fn; bpy.ops.render.render(write_still=True)
            print("DONE", f, "strip", i, lo, hi, "render", round(time.time() - t, 1), "peak", hwm(), flush=True)
        continue
    r.filepath = f"{a.out}/{a.clip}_{f:04d}.png"; bpy.ops.render.render(write_still=True)
    print("DONE", f, info, "set", round(t1 - t, 1), "render", round(time.time() - t1, 1), "peak", hwm(), flush=True)
