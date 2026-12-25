"""Before and after in a finished place, from one build.
    Tools/bl heavy World/ambient_film.py -- SLUG OUT_DIR on|off|both f1,f2,... WIDTH SAMPLES [group,effect,... left out]
A saved draft car (P992_CAR_CACHE) may stand in for the build of the car. Previews only."""
import os, resource, sys, time
import bpy
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
slug, out, which, frames, width, spp, *no = sys.argv[sys.argv.index("--") + 1:]; sys.path[:0] = [os.path.join(ROOT, "Locations", slug)] + [os.path.join(ROOT, d) for d in ("World", "Effects", "Vehicle", "Motion")]
import common, scene                                                                                    # noqa: E402
c = os.environ.get("P992_CAR_CACHE")
if c:
    def _car(quality, **k):
        with bpy.data.libraries.load(c) as (a, b): b.collections = ["P992"]
        bpy.context.scene.collection.children.link(b.collections[0]); return None, {}, {}
    common.build_car = _car
os.makedirs(out, exist_ok=True); trk = os.path.join(out, "trk_" + slug); os.makedirs(trk, exist_ok=True); t = time.time(); rss = lambda: resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2 ** 20
if not os.path.exists(os.path.join(trk, "track.json")): scene.prepare(trk)
s = scene.build("loop", trk, "draft"); sc = bpy.context.scene; print("BUILD %.0f s %.2f GB" % (time.time() - t, rss()), flush=True); base, A = s.frame, None
r, q = sc.render, sc.cycles; r.engine = "CYCLES"; r.resolution_x, r.resolution_y, r.resolution_percentage = int(width), round(int(width) * .65), 100; q.samples, q.use_adaptive_sampling, q.adaptive_threshold, q.use_denoising = int(spp), True, .03, True; r.image_settings.file_format = "PNG"; r.threads_mode, r.threads = "FIXED", 4


def shot(tag):
    for f in list(map(int, frames.split(",")))[:1 if tag == "off" and which == "both" else None]:                      # both: only the first frame without
        t = time.time(); s.frame(f); a = time.time() - t; r.filepath = os.path.join(out, f"{slug}_{f:04d}_{tag}.png"); t = time.time(); bpy.ops.render.render(write_still=True); print("FRAME", tag, f, "set %.1f s, render %.0f s, peak %.2f GB" % (a, time.time() - t, rss()), flush=True)


if which in ("off", "both"): shot("off")
if which in ("on", "both"):
    import ambient_places
    t = time.time(); A = ambient_places.dress(s, slug, "loop", trk, off=no[0].split(",") if no else ()); print("DRESS %.1f s" % (time.time() - t), [x for x in A.log], flush=True); shot("on")
