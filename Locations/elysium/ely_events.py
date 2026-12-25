"""Elysium's rare moments, each a patch over the unchanged loop (Tools/SCENE_API.md). Imported only when an event is asked for.
Every event is placed from the camera's pose at one loop frame, so it sits in open sky over the cloud sea, away from the road."""
import math
import bpy
import numpy as np

# f0: loop frame of the event's first frame; look: loop frame whose camera pose places it; bearing: radians left (+) of the view; dist, z: metres
SPEC = {
    "second-moon": dict(lib="show", name="second_moon", f0=960, T=20., look=1090, bearing=.20, dist=0., z=0., opts=dict(az=0., alt=.20)),
    "floating-temple": dict(lib="show", name="floating_temple", f0=930, T=24., look=1100, bearing=-.26, dist=950., z=150., opts={}),
    "giant-glider": dict(lib="hero", name="giant_glider", f0=1010, T=17., look=1120, bearing=.10, dist=620., z=95., cross=1.35, opts=dict(span=46., length=900., speed=52.)),
    "dragon": dict(lib="hero", name="dragon", f0=1300, T=17., look=1420, bearing=-.12, dist=820., z=60., cross=-1.2, opts=dict(size=38., length=1100., speed=64.)),
}


def _pose(sc, cam, f):
    sc.frame_set(int(f) + 1); bpy.context.view_layer.update(); M = cam.matrix_world; p = np.array(M.translation); d = -np.array(M.col[2])[:3]
    return p, math.atan2(d[1], d[0])


def add(scene, ids):
    import heroes, showpieces
    sc, cam = scene.sc, scene.cam; hooks = []; scene.event_info = {}
    for i in ids:
        sp = SPEC[i]; p, az = _pose(sc, cam, sp["look"]); a = az + sp["bearing"]; at = np.array([p[0] + sp["dist"] * math.cos(a), p[1] + sp["dist"] * math.sin(a), sp["z"]]); f0 = sp["f0"]
        if sp["lib"] == "show":
            e = showpieces.add(sp["name"], sc, cam, at=tuple(at), heading=a - math.pi / 2, t0=0., gain=1., **sp["opts"])
            hooks.append(lambda f, e=e, f0=f0: e.pose((int(f) - f0) % 1800 + 1))
            x0, x1, y0, y1, z1 = e.space; box = np.array([(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (0, z1)], float) if x1 > x0 else None
            scene.event_info[i] = dict(kind="show", e=e, box=None if box is None else np.array([e.world(q) for q in box]), at=at, sp=sp)
        else:
            col = bpy.data.collections.new("ELY_Event_" + i); sc.collection.children.link(col); h = a + sp["cross"] - math.pi / 2
            r = heroes.add_event(sp["name"], col, anchor=dict(pos=tuple(at), heading=h), t0=f0 / 30., fps=30, frame_start=1, seed=3, **sp["opts"])
            scene.moving += [o for o in r["objects"] if o.parent is None]; scene.event_info[i] = dict(kind="hero", r=r, box=np.array(r["bounds"], float).reshape(-1, 3), path=np.array(r["path"]), at=at, sp=sp)
    sc.frame_set(1)
    return hooks


def rects(scene, pad=70, W=2560, H=1664):
    """Where each event shows in the 2560 x 1664 picture: the rectangle for render_events.json, and whether its first and last frames are clear."""
    from bpy_extras.object_utils import world_to_camera_view
    from mathutils import Vector
    sc, cam = scene.sc, scene.cam; out = {}
    for i, q in scene.event_info.items():
        sp = q["sp"]; f0, f1 = sp["f0"], sp["f0"] + int(sp["T"] * 30); lo, hi, seen = np.array([W, H], float), np.zeros(2), []
        for f in range(f0, f1 + 1, 3):
            sc.frame_set(f % 1800 + 1); bpy.context.view_layer.update()
            if q["kind"] == "hero":
                k = min(max(int(round(f - f0)), 0), len(q["path"]) - 1); c = q["path"][k]; s = max(sp["opts"].get("span", 0), sp["opts"].get("size", 0)) * .6; P = [c + np.array(d) * s for d in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, .5), (0, 0, -.5))]
            elif q["box"] is not None:
                P = q["box"]
            else:                                           # the moon: its own disc, found from the object
                o = max([o for o in bpy.data.objects if "Moon" in o.name and o.type == "MESH"], key=lambda o_: max(o_.dimensions), default=None)
                if o is None:
                    print("EVENT", i, "has no object to measure; objects:", [o_.name for o_ in bpy.data.objects if o_.name.startswith("SHOW")][:8]); break
                c = np.array(o.matrix_world.translation); s = max(o.dimensions) * .9; P = [c + np.array(d) * s for d in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))]
            uv = np.array([world_to_camera_view(sc, cam, Vector(tuple(p))) for p in P]); ok = uv[:, 2] > 0
            if not ok.all():
                continue
            xy = np.c_[uv[:, 0] * W, (1 - uv[:, 1]) * H]; a, b = xy.min(0), xy.max(0)
            if b[0] < 0 or b[1] < 0 or a[0] > W or a[1] > H:
                continue
            seen.append(f); lo, hi = np.minimum(lo, a), np.maximum(hi, b)
        if not seen:
            out[i] = None; print("EVENT", i, "never in view"); continue
        lo, hi = np.clip(lo - pad, 0, [W, H]), np.clip(hi + pad, 0, [W, H]); r = [int(lo[0]), int(lo[1]), int(hi[0] - lo[0]), int(hi[1] - lo[1])]
        out[i] = r; print("EVENT", i, "rect", r, "share %.2f" % (r[2] * r[3] / (W * H)), "in view", seen[0], "to", seen[-1], "of", f0, f1)
    return out
