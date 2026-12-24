"""Ambient sets for finished places. They hang on top of a built scene and change nothing in it:

    s = scene.build(clip, track_dir, quality)
    import ambient_places
    amb = ambient_places.dress(s, "dubai", clip, track_dir)       # wraps s.frame: from now on s.frame(f) also poses the ambient effects and the camera look
    amb.switch("puddles", False)

Every place is one function below; a place without one gets the camera look only."""
import math, os
import numpy as np
import bpy
import ambient
from ambient_core import Track, Wind, rng

START = dict(loop=0, departure=0, arrival=360)


def _sun():
    for o in bpy.context.scene.objects:
        if o.type == "LIGHT" and o.data.type == "SUN" and "Sun" in o.name: return np.array(o.matrix_world.to_3x3().col[2])
    return np.array([0, 0, 1.])


def swiss_alps(A, s, quality):
    """Cold clear morning: ice in the air, snow snakes, smoke from the valley, slipping snow, cloud shadows, salted road."""
    import place as P
    f = A.surf; L = f.length; out = lambda a, b: dict(s0=a, s1=b); g = rng(5); far = P.EXIT + 6
    A.add("cloud_shadows", centre=(0, 100, 0), radius=5200., cover=.26, dark=.72, size=900., height=3000., speed=12.)
    A.add("haze", centre=(0, 100), rings=[(520, -30, 60, .16), (1250, -20, 130, .26), (2600, 0, 240, .30)], color=(.42, .52, .68), cell=230.)
    A.add("crystals", n=2600); u = 3.0
    for a, b in ((2., P.MOUTH - 3), (far, L - 2.)):
        A.add("snakes", surf=f, s0=a, s1=b, u0=-5.2, u1=5.2, amount=.62); A.add("salt", surf=f, s0=a, s1=b, lines=(-2.75, -.55, .5, 2.7), width=.42, strength=.30)
        A.add("seams", surf=f, s0=a, s1=b, u0=-u, u1=u, per_100m=6); A.add("skids", surf=f, s0=a, s1=b, lanes=(-1.6, 1.6), per_km=12)
    rows, sec = [], (4.5, 11.5, 20., 31., 43., 54.)              # beside the road a moment before the car is there
    for t in sec:
        q = A.track.at(np.array(t + 1.6)); d = A.track.at(np.array(t + 1.8)) - q; d /= np.linalg.norm(d); w = q + np.array([d[1], -d[0], 0]) * (9. if g.random() < .5 else -11.); rows.append((w[0], w[1], w[2] + .8, 6.5, t))
    A.add("tree_snow", rows=rows)
    v = [o for o in s.movers() if o.name.startswith("TV_")]
    if v: A.add("vehicle_spray", roots=v, speed=12., kind="snow", amount=.5)
    return dict()


def dubai(A, s, quality):
    """Hot golden hour: mirage and shimmer, sand over the edge lines, sun flashes in the side facades, mast lamps, paper in the wake, worn asphalt."""
    L = s.L; f = A.surf; q0, q1 = L.EXIT + 160, L.LAP + L.START - 20; lanes = [(i - 2) * L.LANE for i in range(5)]; g = rng(6)
    for a, b in ((q0, L.LAP - 1.), (1., L.START - 15.)):
        A.add("mirage", surf=f, s0=a, s1=b, u0=-10.3, u1=11.9, angle=.75, amount=.42); A.add("skids", surf=f, s0=a, s1=b, lanes=lanes, per_km=34, strength=.5); A.add("oil", surf=f, s0=a, s1=b, lanes=lanes, per_100m=60, strength=.55)
        A.add("seams", surf=f, s0=a, s1=b, u0=-8.8, u1=8.8, per_100m=5); A.add("snakes", surf=f, s0=a, s1=b, u0=5.5, u1=12.4, kind="sand", amount=.30)
        A.add("covers", surf=f, s0=a, s1=b, lanes=lanes[1:4], per_km=9)
        n = int((b - a) * .9); st = g.uniform(a, b, n); u = np.where(g.random(n) < .75, g.uniform(9.6, 12., n), g.uniform(-8, 9, n)); at = np.array([f.point(float(x), float(y)) for x, y in zip(st, u)]); A.add("leaves", at=at, kinds=("leaf", "long", "paper", "leaf", "cup", "long"), tint="dry", lift=1.3, seed=int(a))
    rows = []
    for o, xy in s.blocks:                                          # side facades that run with the road: only these can send the sun ahead back to the camera
        P = np.array([o.matrix_world @ v.co for v in o.data.vertices]); lo, hi = P.min(0), P.max(0); side = 1 if lo[0] > A.track.at(np.array(np.interp(lo[1], [A.track.p[0, 1], A.track.p[-1, 1]], [0, 60 - 1e-3])))[0] else -1
        if hi[2] < 25: continue
        x = lo[0] if side > 0 else hi[0]; n = 26; rows.append(np.stack([np.full(n, x), g.uniform(lo[1] + 2, hi[1] - 2, n), g.uniform(8, hi[2] * .9, n), np.full(n, -math.pi / 2 if side > 0 else math.pi / 2) + g.normal(0, .03, n), np.full(n, 1.5), np.full(n, 2.2)], 1))
    if rows: A.add("glints", rows=np.concatenate(rows), strength=22., tilt=.03, width=.02)
    tops = []
    for o, xy in s.blocks:
        P = np.array([o.matrix_world @ v.co for v in o.data.vertices]); i = P[:, 2].argmax()
        if P[i, 2] > 60: m = P[P[:, 2] > P[i, 2] - .6].mean(0); tops.append((m[0], m[1], P[i, 2] + .6, len(tops) % 9))
    if tops: A.add("masts", rows=tops, radius=.35, strength=16.)
    return dict(shimmer=.9)


PLACES = {"swiss-alps": (swiss_alps, dict(speed=6., heading=1.9)), "dubai": (dubai, dict(speed=4., heading=.5))}


def dress(s, slug, clip="loop", track_dir=None, quality="final", off=(), look=True, **over):
    """s: the object scene.build returned. off: effect or group names left out. look=False: no camera look; over: camera_look values."""
    import camera_look, sky_blender
    sc = getattr(s, "scene", bpy.context.scene); bpy.context.view_layer.update(); npz = os.path.join(track_dir, clip + ".npz"); loop = os.path.join(track_dir, "loop.npz"); make, w = PLACES.get(slug, (None, dict(speed=3., heading=0.)))
    col = bpy.data.collections.new("P992_Ambient"); sc.collection.children.link(col); tr = Track.from_npz(loop); surf = None
    if slug == "dubai": surf = s.S["ego"]
    elif slug == "swiss-alps": import place; surf = place.surface()
    gain = dict(dubai=.5).get(slug, .06); copies = [k * s.L.STEP for k in (-1, 1)] if slug == "dubai" else ()
    A = ambient.Ambient(col, wind=Wind(loop=60, **w), sun=_sun(), track=tr, eye=loop, surf=surf, gain=gain, copies=copies, t0=START[clip] / 30, off=off, quality=quality); extra = make(A, s, quality) if make else {}
    sky_blender.apply_haze(A.solids()); sc.cycles.volume_bounces = max(sc.cycles.volume_bounces, 1); sc.cycles.transparent_max_bounces = max(sc.cycles.transparent_max_bounces, 24); L = camera_look.CameraLook(sc, sc.camera, npz, t0=START[clip], **{**extra, **over}) if look else None; base = s.frame

    def frame(f):
        base(f); A.set(f)
        if L: L.set(f)
    s.frame, s.ambient, s.look = frame, A, L; frame(0); return A
