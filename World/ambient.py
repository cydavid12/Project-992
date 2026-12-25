"""The small things a real camera always catches: air, wind-blown things, city life, road marks. One wind, one clock, one switchboard.

    import ambient
    A = ambient.Ambient(collection, wind=wind, sun=sun_dir, track=ambient.Track.from_npz("loop.npz"), eye="loop.npz", surf=surf)
    A.add("cloud_shadows", centre=(0, 0, 0)); A.add("leaves", at=points)
    A.set(f)                          # before EVERY rendered frame; f = frame of the 60 s loop, 0-based

Every effect: AMBIENT_API.md. Ready sets for finished places: ambient_places.py.
"""
import importlib, time
import numpy as np

EFFECTS = {}                                                   # name -> (class, group)
GROUPS = ("air", "move", "city", "road")


def effect(name, group):
    def keep(c):
        EFFECTS[name] = (c, group); return c
    return keep


from ambient_core import LOOP, Track, Wind                     # noqa: E402


def _load():
    for g in GROUPS: importlib.import_module("ambient_" + g)


class Ambient:
    """collection: Blender collection. wind: the scene's vegetation_wind.Wind (loop=60). sun: unit vector to the sun. gain: lamp gain of the scene.
    track: the Porsche's Track; it wakes leaves, puddles, birds and reflectors. eye: Track of the camera (or loop.npz path). surf: road.Surface.
    copies: world offsets of further laps for places that repeat. t0: loop second at frame 0 of the clip. off: names or groups never built."""

    def __init__(self, collection, wind=None, sun=(0, 0, 1), track=None, eye=None, surf=None, gain=1., copies=(), t0=0., fps=30, off=(), quality="final", seed=0):
        _load(); self.col, self.wind = collection, wind or Wind(speed=3., loop=LOOP); self.sun = np.asarray(sun, float) / np.linalg.norm(sun); self.track = Track.from_npz(track) if isinstance(track, str) else track
        eye = Track.from_npz(eye, keys=("cam_x", "cam_y", "cam_z")) if isinstance(eye, str) else eye; self.eye = eye.at if eye is not None else None
        self.surf, self.gain, self.copies, self.t0, self.fps, self.off, self.quality, self.seed = surf, gain, [np.asarray(c, float) for c in copies], t0, fps, set(off), quality, seed
        self.air = self.wind.speed * np.array([np.cos(self.wind.heading), np.sin(self.wind.heading), 0.]); self.parts, self.log = [], []

    def add(self, name, **params):
        """Build one effect. Returns it, or None when its name or group is switched off."""
        if name not in EFFECTS: raise KeyError(f"{name}: one of {sorted(EFFECTS)}")
        c, g = EFFECTS[name]
        if name in self.off or g in self.off: return None
        t = time.time(); e = c(self, **params); e.name, e.group, e.on = name, g, True; self.parts.append(e); self.log.append((name, round(time.time() - t, 2), len(e.obs), sum(len(o.data.polygons) for o in e.obs if o.type == "MESH"))); return e

    def switch(self, name, on):
        """Turn an effect or a whole group on or off without rebuilding."""
        for e in self.parts:
            if name in (e.name, e.group, "all"):
                e.on = bool(on)
                for o in e.obs: o.hide_render = o.hide_viewport = not on

    def set(self, f):
        """Pose everything that is on for frame f. Depends on f only."""
        t = (f / self.fps + self.t0) % LOOP
        for e in self.parts:
            if e.on: e.pose(t)

    def solids(self):
        """Materials that should get the sky library's distance haze: sky_blender.apply_haze(A.solids())."""
        soft = ("AMB_Haze", "AMB_Shaft", "AMB_Mirage", "AMB_Cloud", "AMB_Smoke", "AMB_Steam", "AMB_Breath", "AMB_Mote", "AMB_Crystal", "AMB_Insect", "AMB_Glow", "AMB_Mist")
        return list({m.name: m for e in self.parts for m in e.mats if not m.name.startswith(soft)}.values())
