"""Tools/bl light World/showpieces_check.py -- [event ...]
For every event, without rendering: (1) one frame gives the same state whatever frame came before; (2) state just before the start and after the end agree, or the difference is listed;
(3) visible bounds over time against `space`; (4) build and pose time."""
import hashlib
import os
import sys
import time

import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import showpieces as S  # noqa: E402


def state():
    """{object: hash of what the renderer would see}, plus world bounds of visible meshes and points."""
    bpy.context.view_layer.update(); out, lo, hi = {}, np.full(3, 1e9), np.full(3, -1e9)
    for o in bpy.data.objects:
        if not o.name.startswith("SHOW_") or o.type == "EMPTY":
            continue
        h = hashlib.md5(); d = o.data
        if o.hide_render or (o.type == "LIGHT" and d.energy < 1e-6):
            out[o.name] = "off"; continue
        M = np.round(np.array(o.matrix_world), 5); h.update(M.tobytes()); h.update(repr([(k, round(float(o[k]), 5)) for k in o.keys() if isinstance(o[k], (int, float)) and k != "clock"]).encode())
        if o.type == "LIGHT":
            h.update(repr((round(d.energy, 4), [round(c, 4) for c in d.color])).encode())
        elif o.type in ("MESH", "POINTCLOUD"):
            n = len(d.vertices) if o.type == "MESH" else len(d.points); v = np.zeros(3 * n, np.float32); d.attributes["position"].data.foreach_get("vector", v) if n else None; h.update(np.round(v, 4).tobytes()); a = d.attributes.get("foam")
            if a:
                f = np.zeros(n, np.float32); a.data.foreach_get("value", f); h.update(np.round(f, 4).tobytes())
            if n:
                w = v.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]; lo, hi = np.minimum(lo, w.min(0)), np.maximum(hi, w.max(0))
        elif o.type == "VOLUME":
            import openvdb
            for g in openvdb.readAllGridMetadata(d.filepath):
                a = openvdb.read(d.filepath, g.name); b = a.evalActiveVoxelBoundingBox(); h.update(repr((b, a.activeVoxelCount())).encode())
        out[o.name] = h.hexdigest()
    return out, lo, hi


def main():
    names = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []; bad = 0
    for name in names or list(S.EVENTS):
        bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; cam = bpy.data.objects.new("c", bpy.data.cameras.new("c")); sc.collection.objects.link(cam); sc.camera = cam; cam.location = (0, -100, 1.4); cam.rotation_euler = (1.57, 0, 0); k = {}
        if name == "hotel_wave":
            k["fronts"] = [(-12, 10 + 18 * i, 1.57, 15, 12) for i in range(4)]
        if name == "alpenglow_surge":
            me = bpy.data.meshes.new("peak"); me.from_pydata([(0, 0, 0), (900, 0, 0), (450, 300, 900)], [], [(0, 1, 2)]); o = bpy.data.objects.new("peak", me); sc.collection.objects.link(o); k["peaks"] = [o]
        t0 = time.time(); e = S.add(name, sc, cam, **k); tb = time.time() - t0; f = lambda t: int(round(t * 30)) + 1; mid = f(e.T * .47); t0 = time.time(); e.pose(mid); tp = time.time() - t0; a = state(); e.pose(f(e.T * .8)); c = state(); e.pose(mid); b = state(); same = a[0] == b[0]; e.pose(f(-.1)); p = state()[0]; e.pose(f(e.T + .1)); q = state()[0]; left = sorted({n.split(".")[0] for n in p if p[n] != q.get(n)}); lo, hi = np.minimum(a[1], c[1]), np.maximum(a[2], c[2]); bad += not same
        print(f"CHECK {name}: {'ok' if same else 'FRAME STATE DIFFERS ' + str([n for n in a[0] if a[0][n] != b[0].get(n)][:4])} | T {e.T:.1f} s | build {tb:.1f} s pose {tp:.2f} s | bounds {np.round(lo).astype(int).tolist()} {np.round(hi).astype(int).tolist()} | changed after end: {len(left)} {left[:5]}", flush=True)
    print("CHECK failures", bad); sys.exit(bool(bad))


if __name__ == "__main__":
    main()
