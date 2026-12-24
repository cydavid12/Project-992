"""Frames of the 60 s Tokyo lap, one file each, resumable.

    python3 Locations/tokyo/lap.py TRACK_DIR
    Tools/bl heavy Locations/tokyo/render_loop.py -- --track TRACK_DIR --out DIR --frames 0-60:2,31 [--size 640x416] [--samples 20] [--minutes 24]
    --check  sets frames without rendering and reports how well frame 1800 returns to frame 0
Finished frames are skipped. DIR/log.json holds build seconds, seconds per frame and peak memory.
"""
import argparse, ctypes, gc, json, os, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bpy  # noqa: E402
import numpy as np  # noqa: E402

hwm = lambda: round(int(next(l for l in open("/proc/self/status") if l.startswith("VmHWM")).split()[1]) / 2**20, 2)


def trim():
    """Give freed heap back to the system: most of the building memory is only needed once."""
    bpy.data.batch_remove([m for m in bpy.data.meshes if m.users == 0]); gc.collect()
    for im in bpy.data.images:
        if im.source == "FILE" and im.has_data and not im.is_dirty and not im.packed_file:
            im.buffers_free()                             # Cycles holds its own copy while it renders
    ctypes.CDLL("libc.so.6").malloc_trim(0)
    return round(int(next(l for l in open("/proc/self/status") if l.startswith("VmRSS")).split()[1]) / 2**20, 2)


def car_loader():
    """render_still.car_scene without running that script."""
    src = open(os.path.join(HERE, "render_still.py")).read().rsplit("\nmain()", 1)[0]
    ns = dict(__file__=os.path.join(HERE, "render_still.py"), __name__="render_still")
    exec(compile(src, "render_still.py", "exec"), ns)
    return ns


def frames(text):
    out = []
    for p in text.split(","):
        r, _, st = p.partition(":")
        a, _, b = r.partition("-")
        out += range(int(a), int(b or a) + 1, int(st or 1))
    return list(dict.fromkeys(out))


def state(L):
    """What the picture depends on, relative to the camera, for the closure check."""
    c = np.array(L.cam.matrix_world); cy = c[1, 3]
    out = dict(cam=c[:3, :3].ravel().tolist() + [c[0, 3], c[2, 3]])
    out["static"] = sorted((s[0].name, round(s[0].location.y - cy, 3)) for s in L.static if not s[0].hide_render)
    out["lamps"] = sorted((o.name, round(o.location.y - cy, 3), round(o.data.energy, 2)) for o, _, _ in L.lamps if not o.hide_render)
    out["cars"] = sorted((v.root.name, round(v.root.matrix_world.translation.y - cy, 3)) for v, _ in L.oncoming if not v.obs[0].hide_render)
    def pts(o):
        v = np.empty(len(o.data.vertices) * 3, "f"); o.data.vertices.foreach_get("co", v)
        return v.reshape(-1, 3)[::97] + np.array(o.matrix_world.translation) - [0, cy, 0]
    ppl = [a["o"] for a in L.actors.values() if not a["o"].hide_render]
    out["people"] = {o.name: pts(o) for o in ppl}
    for n in ("rain_near", "rain_mid", "rain_far", "spray_drops", "streams"):
        o = bpy.data.objects.get("P992_FX_" + n)
        v = np.empty(len(o.data.vertices) * 3, "f"); o.data.vertices.foreach_get("co", v)
        out[n] = v.reshape(-1, 3)
    im = bpy.data.images["P992_FX_RippleSlope"]; px = np.empty(len(im.pixels), "f"); im.pixels.foreach_get(px); out["ripples"] = px
    out["wheels"] = [float(bpy.data.objects["P992_Spin_" + w].rotation_euler.x % (2 * np.pi)) for w in ("FL", "RL")]
    out["train"] = [round(L.train.location.x, 3), round(L.train.location.y - cy, 3)]
    return out


def compare(a, b):
    rep = {}
    for k in a:
        if k == "people":
            rep[k] = "same people %s, max %.4f m" % (a[k].keys() == b[k].keys(), max([np.abs(a[k][n] - b[k][n]).max() for n in a[k] if n in b[k]] or [0]))
        elif isinstance(a[k], np.ndarray):
            rep[k] = ("max %.2e (%d values)" % (np.abs(a[k] - b[k]).max() if len(a[k]) else 0, len(a[k]))) if a[k].shape == b[k].shape else "DIFFERENT SIZE %s %s" % (a[k].shape, b[k].shape)
        elif k in ("cam", "wheels"):
            q = np.abs(np.array(a[k]) - b[k]); rep[k] = "max %.2e" % np.minimum(q, np.abs(2 * np.pi - q)).max()
        else:
            pair = [(p, q) for p, q in zip(a[k], b[k]) if isinstance(p, tuple)] or [(("",) + (p,), ("",) + (q,)) for p, q in zip(a[k], b[k])]
            bad = [p for p, q in pair if p[0] != q[0] or max(abs(float(u) - float(w)) for u, w in zip(p[1:], q[1:])) > .02]
            rep[k] = "%d / %d items, %d differ by more than 2 cm %s" % (len(a[k]), len(b[k]), len(bad), bad[:4])
    return rep


def main():
    ap = argparse.ArgumentParser(prog="render_loop.py")
    for n, d in (("track", None), ("out", None), ("frames", "0"), ("size", "640x416"), ("quality", "final"), ("car", ""), ("clip", "loop")):
        ap.add_argument("--" + n, default=d)
    ap.add_argument("--samples", type=int, default=20); ap.add_argument("--threshold", type=float, default=.03)
    ap.add_argument("--minutes", type=float, default=24.); ap.add_argument("--check", action="store_true")
    a = ap.parse_args(sys.argv[sys.argv.index("--") + 1:])
    t0 = time.time(); size = [int(v) for v in a.size.split("x")]
    os.makedirs(a.out, exist_ok=True)
    todo = [f for f in frames(a.frames) if a.check or not os.path.exists(f"{a.out}/f{f:04d}.png")]
    if not todo:
        return
    ns = car_loader()
    import loop
    L = loop.Lap(a.track, a.quality, car=lambda c, q: ns["car_scene"](c, q, a.car), clip=a.clip)
    sc = bpy.context.scene; r, cy = sc.render, sc.cycles
    r.resolution_x, r.resolution_y, r.resolution_percentage = *size, 100
    r.use_persistent_data = False; cy.debug_use_compact_bvh = True
    cy.samples, cy.adaptive_threshold = a.samples, a.threshold
    sc.view_settings.exposure = ns["HERO_EV"]
    r.image_settings.file_format, r.image_settings.color_depth = "PNG", "8"
    print("BUILT", round(time.time() - t0, 1), "s", len(bpy.data.objects), "objects", len(L.static), "static, peak", hwm(), "GB, after trim", trim(), "GB", flush=True)
    if os.environ.get("P992_MEM"):
        n = {}
        for me in bpy.data.meshes:
            k = me.name[:11]; q = n.setdefault(k, [0, 0]); q[0] += 1; q[1] += len(me.polygons)
        print("MESHES", sorted(((v[1], v[0], k) for k, v in n.items()), reverse=True)[:22])
    if a.check:
        x = L.frame(0); s0 = state(L); print("FRAME 0", x)
        for f in todo:
            t = time.time(); x = L.frame(f); print("FRAME", f, x, round(time.time() - t, 1), "s")
        L.frame(1800); rep = compare(s0, state(L))
        for k, v in rep.items():
            print("CLOSE", k, v)
        print("PEAK", hwm(), "GB"); return
    logp = a.out + "/log.json"; log = json.load(open(logp)) if os.path.exists(logp) else {}
    log["build_s"], log["samples"], log["size"] = round(time.time() - t0, 1), a.samples, size
    for f in todo:
        if time.time() - t0 > a.minutes * 60:
            print("TIME LIMIT before frame", f); break
        t = time.time(); x = L.frame(f); rss = trim(); t1 = time.time()
        r.filepath = f"{a.out}/.f{f:04d}.partial.png"
        bpy.ops.render.render(write_still=True)
        os.replace(r.filepath, f"{a.out}/f{f:04d}.png")
        log[str(f)] = dict(x, set_s=round(t1 - t, 1), render_s=round(time.time() - t1, 1), rss_gb=rss, peak_gb=hwm())
        json.dump(log, open(logp, "w"), indent=0)
        print("DONE", f, log[str(f)], flush=True)


main()
