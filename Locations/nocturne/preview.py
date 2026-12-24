"""Tools/bl heavy Locations/nocturne/preview.py -- --track DIR --out DIR --frames 0,300 [--clip loop] [--size 960x624] [--samples 24] [--quality final] [--car lib.blend] [--check] [--save]"""
import argparse, json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
ap = argparse.ArgumentParser()
for n, d in (("track", ""), ("out", ""), ("frames", "0"), ("clip", "loop"), ("size", "640x416"), ("quality", "final"), ("car", "")): ap.add_argument("--" + n, default=d)
ap.add_argument("--samples", type=int, default=20); ap.add_argument("--threshold", type=float, default=.03); ap.add_argument("--check", action="store_true"); ap.add_argument("--jpg", action="store_true")
a = ap.parse_args(sys.argv[sys.argv.index("--") + 1:]); t0 = time.time(); os.makedirs(a.out, exist_ok=True)
import scene
hwm = lambda: round(int(next(l for l in open("/proc/self/status") if l.startswith("VmHWM")).split()[1]) / 2**20, 2)
if not os.path.exists(a.track + "/loop.npz"): scene.prepare(a.track)
if os.environ.get("PROF"):
    import cProfile, pstats; pr = cProfile.Profile(); pr.enable()
scene.CAR_LIB = a.car or None
L = scene.build(a.clip, a.track, a.quality)
if os.environ.get("PROF"):
    pr.disable(); pstats.Stats(pr).sort_stats("cumtime").print_stats(38)
sc = bpy.context.scene; r, cy = sc.render, sc.cycles
r.resolution_x, r.resolution_y, r.resolution_percentage = *[int(v) for v in a.size.split("x")], 100
cy.samples, cy.adaptive_threshold, cy.use_adaptive_sampling = a.samples, a.threshold, True; cy.debug_use_compact_bvh = True
r.use_persistent_data = False
r.image_settings.file_format = "PNG"
print("BUILT", round(time.time() - t0, 1), "s peak", hwm(), "GB", flush=True)
for f in [int(x) for x in a.frames.split(",")]:
    t = time.time(); info = L.frame(f); t1 = time.time()
    if a.check:
        print("SET", f, info, round(t1 - t, 1)); continue
    if os.environ.get('TIMING'):
        cy.samples = 1; q = time.time(); bpy.ops.render.render(); print('ONE SAMPLE', round(time.time() - q, 1)); cy.samples = a.samples
    r.filepath = f"{a.out}/{a.clip}_{f:04d}.png"; bpy.ops.render.render(write_still=True)
    print("DONE", f, info, "set", round(t1 - t, 1), "render", round(time.time() - t1, 1), "peak", hwm(), flush=True)
