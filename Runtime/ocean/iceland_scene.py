"""A copy of the Iceland coast with the new water. Imports Locations/iceland unchanged; only the parts sea, surf and bursts are left out."""
import math
import os
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); CACHE = os.path.join(ROOT, "cache", "ocean")
sys.path[:0] = [os.path.join(ROOT, "Locations", "iceland"), os.path.join(ROOT, "World")]
PARTS = ["mountains", "cut", "film", "edge", "rocks", "moss", "farm", "vapour", "stacks", "gulls", "traffic"]


def grid(step, near, at, L):
    """Shore grid: +x to the land, +y against the lap direction, repeating with the lap. Returns zb, dx, origin, angle."""
    n = int(round(np.hypot(step[0], step[1]))); dx = float(np.hypot(step[0], step[1]) / n); t = np.array(step[:2]) / np.hypot(step[0], step[1]); y = -t; x = np.array([y[1], -y[0]]); ang = math.atan2(x[1], x[0])
    s = np.linspace(0, L.LENGTH, 90); import land
    w = at(s, land._per(land.SHORE, s))[:, :2]; q = w @ x; lo = math.floor(q.min() - 330); hi = math.ceil(q.max() + 45); o = x * lo + y * (0.0); nx = int((hi - lo) / dx); X, Y = np.meshgrid((np.arange(nx) + .5) * dx, (np.arange(n) + .5) * dx); W = o + X[..., None] * x + Y[..., None] * y
    base = np.zeros(X.shape); lap = np.zeros(X.shape)
    z = near.height(W[..., 0].ravel() + 0.0, W[..., 1].ravel()).reshape(X.shape); return z, dx, o, ang


if __name__ == "__main__":                                        # Tools/bl light Runtime/ocean/iceland_scene.py -- TRACK
    track = sys.argv[sys.argv.index("--") + 1]; import scene, layout as L; scene._paths(); os.makedirs(CACHE, exist_ok=True)
    if not os.path.exists(os.path.join(track, "track.json")):
        scene.prepare(track)
    import stage
    # only the road, the land and the camera: enough for the depth map
    class S0(stage.Scene):
        def __init__(self): pass
    import bpy, apply, terrain as T, land as L_, stacks
    bpy.ops.wm.read_factory_settings(use_empty=True); s = S0(); s.step = L.lap_step(); s.line = L.surface(); near = T.Terrain(L_.near_field(s.line), "lava", 11, loop=s.line); near.p.update(moss=1.05, bare=.45, grass=.22, waves=(20, 9, 3, 1), fac=.2); near.fit_to_route(s.line, 55); near.carve_surface(s.line)
    z, dx, o, ang = grid(s.step, near, s.at, L)
    np.savez_compressed(os.path.join(CACHE, "iceland_bed.npz"), z=z.astype("f4"), dx=dx, origin=o, angle=ang, step=s.step, stacks=np.array([(*s.at(a, b)[0][:2], h, r, el, turn) for a, b, h, r, el, turn, _ in stacks.STACKS])); print("BED", z.shape, dx, o, ang, z.min(), z.max(), "wind", __import__("air").WIND, "step", s.step, flush=True)
    import car; car.load("draft", track); info = apply.apply(track, "loop", frame0=1, running=1); cam = info["camera"]; sc = bpy.context.scene; C = []
    for f in range(0, 1800, 20):
        sc.frame_set(f + 1); C.append(np.array(cam.matrix_world))
    np.savez(os.path.join(CACHE, "iceland_cams.npz"), cams=np.array(C), lens=cam.data.lens, sensor=cam.data.sensor_width, shift=(cam.data.shift_x, cam.data.shift_y)); print("CAM", cam.data.lens, cam.data.sensor_width)
