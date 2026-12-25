"""Frames of the 60 s Tokyo lap, one file each, resumable.

    Tools/bl heavy Locations/tokyo/render_loop.py -- --track TRACK_DIR --out DIR --frames 0-60:2,31 [--size 640x416] [--samples 20] [--minutes 24] [--clip departure] [--car FILE.blend]
    --check  sets frames without rendering and reports how well frame 1800 returns to frame 0
Finished frames are skipped. DIR/log.json holds build seconds, seconds per frame and peak memory.
"""
import argparse, json, os, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bpy  # noqa: E402
import numpy as np  # noqa: E402

hwm = lambda: round(int(next(l for l in open("/proc/self/status") if l.startswith("VmHWM")).split()[1]) / 2**20, 2)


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
    for n in sorted(o.name for o in bpy.data.objects if o.name.startswith("P992_FX_") and o.type == "MESH" and not o.hide_render):
        o = bpy.data.objects[n]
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


def free_cam(L, sc, text):
    """x,y,z,aim x,y,z,hfov relative to the car."""
    from mathutils import Vector
    import math
    v = [float(q) for q in text.split(",")]
    c = bpy.data.objects.get("TK_FreeCam") or bpy.data.objects.new("TK_FreeCam", bpy.data.cameras.new("TK_FreeCam"))
    if c.name not in sc.collection.objects:
        sc.collection.objects.link(c)
    c.location = L.ego.matrix_world.translation + Vector(v[:3]); c.rotation_euler = (Vector(v[3:6]) - Vector(v[:3])).to_track_quat("-Z", "Y").to_euler()
    c.data.angle, c.data.clip_start, c.data.clip_end = math.radians(v[6]), .05, 3000
    c.data.dof.use_dof, c.data.dof.focus_distance, c.data.dof.aperture_fstop = True, (Vector(v[3:6]) - Vector(v[:3])).length, 4.
    return c


def main():
    ap = argparse.ArgumentParser(prog="render_loop.py")
    for n, d in (("track", None), ("out", None), ("frames", "0"), ("size", "640x416"), ("quality", "final"), ("car", ""), ("clip", "loop")):
        ap.add_argument("--" + n, default=d)
    ap.add_argument("--samples", type=int, default=20); ap.add_argument("--threshold", type=float, default=.03)
    ap.add_argument("--minutes", type=float, default=24.); ap.add_argument("--check", action="store_true")
    ap.add_argument("--border", default="", help="x0,x1,y0,y1 as fractions from the top left: render only this part")
    ap.add_argument("--crops", default="", help="several borders name:x0,x1,y0,y1 separated by ; : one file each, f0000_name.png")
    ap.add_argument("--cam", default="", help="x,y,z,aim x,y,z,hfov: a still from another place, relative to the car")
    ap.add_argument("--shots", default="", help="name@frame@size@samples[@cam] separated by ; : several pictures of one build, DIR/name.png; frame may be a range")
    a = ap.parse_args(sys.argv[sys.argv.index("--") + 1:])
    t0 = time.time(); size = [int(v) for v in a.size.split("x")]
    os.makedirs(a.out, exist_ok=True)
    shots = [q.split("@") for q in a.shots.split(";")] if a.shots else []
    todo = [f for f in frames(a.frames) if a.check or not os.path.exists(f"{a.out}/f{f:04d}.png")]
    if not todo:
        return
    if a.car:
        os.environ["P992_CAR_BLEND"] = a.car
    import scene, loop
    if not os.path.exists(a.track + "/track.json"):
        scene.prepare(a.track)
    L = scene.build(a.clip, a.track, a.quality).lap
    trim = lambda: (loop.trim(), round(int(next(l for l in open("/proc/self/status") if l.startswith("VmRSS")).split()[1]) / 2**20, 2))[1]
    sc = bpy.context.scene; r, cy = sc.render, sc.cycles
    r.resolution_x, r.resolution_y, r.resolution_percentage = *size, 100
    if a.border:
        x0, x1, y0, y1 = (float(q) for q in a.border.split(","))
        r.use_border = r.use_crop_to_border = True
        r.border_min_x, r.border_max_x, r.border_min_y, r.border_max_y = x0, x1, 1 - y1, 1 - y0
    r.use_persistent_data = False; cy.debug_use_compact_bvh = True
    cy.samples, cy.adaptive_threshold = a.samples, a.threshold
    r.image_settings.file_format, r.image_settings.color_depth = "PNG", "8"
    print("BUILT", round(time.time() - t0, 1), "s", len(bpy.data.objects), "objects", len(L.static), "static, peak", hwm(), "GB, after trim", trim(), "GB", flush=True)
    if os.environ.get("P992_MEM"):
        n = {}
        for me in bpy.data.meshes:                          # MB by first letters, as Blender holds them; Cycles needs about 100 bytes a triangle more
            q = n.setdefault(me.name.split(".")[0][:14], [0, 0, 0]); q[0] += 1; q[1] += len(me.loops) - 2 * len(me.polygons)
            q[2] += (sum(len(x.data) * {"FLOAT_VECTOR": 12, "FLOAT_COLOR": 16, "FLOAT2": 8}.get(x.data_type, 4) for x in me.attributes)) / 1e6
        print("MESHES tris k, n, MB", sorted(((round(v[1] / 1e3), v[0], round(v[2]), k) for k, v in n.items()), reverse=True)[:26])
        print("TOTAL", sum(v[1] for v in n.values()), round(sum(v[2] for v in n.values())), "MB")
        lit = {}                                              # triangles that Cycles puts into its light tree
        for o in sc.objects:
            if o.type == "MESH" and not o.hide_render:
                mi = np.empty(len(o.data.polygons), "i"); o.data.polygons.foreach_get("material_index", mi); c = np.bincount(mi, minlength=1)
                for i, sl in enumerate(o.material_slots):
                    if sl.material and i < len(c) and sl.material.cycles.emission_sampling != "NONE":
                        lit[sl.material.name] = lit.get(sl.material.name, 0) + int(c[i])
        def glows(m):
            return any(n.type == "EMISSION" or n.type == "BSDF_PRINCIPLED" and (n.inputs["Emission Strength"].is_linked or n.inputs["Emission Strength"].default_value > 0) for n in m.node_tree.nodes)
        print("LIGHT TREE", sorted(((v, k) for k, v in lit.items() if glows(bpy.data.materials[k])), reverse=True)[:24], "lamps", sum(o.type == "LIGHT" and not o.hide_render for o in sc.objects))
        im = sorted(((round(i.size[0] * i.size[1] * (16 if i.is_float else 4) / 1e6), i.name, tuple(i.size)) for i in bpy.data.images if i.users), reverse=True)
        print("IMAGES", sum(q[0] for q in im), "MB", im[:30])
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
    chase = sc.camera
    for q in shots:
        name, fr, size, smp = q[:4]; many = frames(fr)
        for f in many:
            out = f"{a.out}/{name}" + (f"_{f:04d}" if len(many) > 1 else "") + ".png"
            if os.path.exists(out):
                continue
            t = time.time(); x = L.frame(f); trim(); t1 = time.time()
            r.resolution_x, r.resolution_y = (int(v) for v in size.split("x")); cy.samples = int(smp)
            sc.camera = free_cam(L, sc, q[4]) if len(q) > 4 else chase
            r.filepath = out + ".partial.png"; bpy.ops.render.render(write_still=True); os.replace(r.filepath, out)
            print("SHOT", out.split("/")[-1], size, smp, "set", round(t1 - t, 1), "render", round(time.time() - t1, 1), "s peak", hwm(), "GB", flush=True)
    if shots:
        return
    for f in todo:
        if time.time() - t0 > a.minutes * 60:
            print("TIME LIMIT before frame", f); break
        t = time.time(); x = L.frame(f); rss = trim(); t1 = time.time()
        if a.cam:
            sc.camera = free_cam(L, sc, a.cam)
        r.filepath = f"{a.out}/.f{f:04d}.partial.png"
        for q in a.crops.split(";") if a.crops else ():
            n, b = q.split(":"); x0, x1, y0, y1 = (float(v) for v in b.split(","))
            r.use_border = r.use_crop_to_border = True; r.border_min_x, r.border_max_x, r.border_min_y, r.border_max_y = x0, x1, 1 - y1, 1 - y0
            r.filepath = f"{a.out}/f{f:04d}_{n}.png"; t2 = time.time()
            bpy.ops.render.render(write_still=True); print("CROP", n, round(time.time() - t2, 1), "s, peak", hwm(), "GB", flush=True)
        if a.crops:
            continue
        bpy.ops.render.render(write_still=True)
        os.replace(r.filepath, f"{a.out}/f{f:04d}.png")
        log[str(f)] = dict(x, set_s=round(t1 - t, 1), render_s=round(time.time() - t1, 1), rss_gb=rss, peak_gb=hwm())
        json.dump(log, open(logp, "w"), indent=0)
        print("DONE", f, log[str(f)], flush=True)


main()
