"""Builds the Amalfi lap in Blender. One lap of coast lives in a collection; four instances of it surround the car, and the
one behind moves to the front while the car is inside the headland tunnel, so frame 1800 shows the same world as frame 0."""
import json, math, os, sys, time
import bpy
import numpy as np
from mathutils import Matrix, Vector
import layout, road, road_build, terrain as TR, water as W, sky_blender, common, apply as motion
import dress, tunnel_build

FPS, FRAMES = layout.FPS, layout.FRAMES
smooth = layout.smooth
T0 = time.time()
def log(*a): print("[%5.1f]" % (time.time() - T0), *a, flush=True)


def coll(name, link=True):
    c = bpy.data.collections.new(name)
    if link:
        bpy.context.scene.collection.children.link(c)
    return c


def car(quality):
    """The finished car. P992_CAR_CACHE=<file.blend> (previews only) keeps a built copy, because building takes minutes."""
    path = os.environ.get("P992_CAR_CACHE")
    if path and os.path.exists(path):
        with bpy.data.libraries.load(path) as (src, dst):
            dst.collections = ["P992"]
        bpy.context.scene.collection.children.link(dst.collections[0]); return
    _, _, errors = common.build_car(quality)
    if errors:
        raise RuntimeError("car parts failed: %s" % errors)
    if path:
        bpy.data.libraries.write(path, {bpy.data.collections["P992"]}, compress=False)


class Amalfi:
    def __init__(self, clip, track_dir, quality, only=None):
        global T0
        T0 = time.time()
        has = lambda n: only is None or n in only
        common.clear_scene(); dress.KEEP.clear(); sc = self.sc = bpy.context.scene; self.clip, self.track_dir = clip, track_dir
        self.d = dict(np.load(os.path.join(track_dir, clip + ".npz"))); self.meta = json.load(open(os.path.join(track_dir, "track.json")))
        surf = self.surf = layout.surface(); self.step = np.r_[surf.c.step[:2], 0.0]
        self.lap = coll("AM_Lap", False); self.green = coll("AM_Green", False); self.sea = coll("AM_Sea", False); self.world = coll("AM_World"); self.far = coll("AM_Far")
        # car and camera
        if has("car"):
            car(quality)
        else:
            c = coll("P992"); b = bpy.data.objects.new("P992_Body", None); c.objects.link(b)
            for w in motion.WHEELS:
                h, s = bpy.data.objects.new("P992_Hub_" + w, None), bpy.data.objects.new("P992_Spin_" + w, None)
                c.objects.link(h); c.objects.link(s); h.parent, s.parent = b, h
        self.cam = motion.apply(track_dir, clip, frame0=1, running=1)["camera"]
        log("car")
        # light
        self.sky = sky_blender.ready("amalfi", _when(), "haze", scene=sc, seed=3, north_deg=_north(), frames=FRAMES, frame0=1,
                                     width=4096, camera=self.cam)
        # land
        import terrain_mat                                                       # greyer, less chalky rock and more scrub than the shared limestone
        terrain_mat.LOOK["limestone"] = dict(rock=(.285, .255, .205), scree=(.30, .265, .205), grass=(.078, .082, .032), sand=(.42, .37, .28))
        TR.STYLES["limestone"].update(rock_lo=.80, rock_hi=1.30, grass=.95, bare=.10)
        land = self.land = TR.Terrain(layout.field(), "limestone", layout.SEED, loop=surf)
        land.fit_to_route(surf, 90); land.carve_surface(surf, cut_deg=74, fill_deg=52, ditch=.12, bridge_drop=9, tunnel_height=7.5)
        W.wetness(land, 0.0, 1.8)
        if has("land"):
            land.build(self.lap, "AM_Land", quality, band=1350, laps=(0, 0)); log("land")
        if has("sea"):
            self.water = W.Ocean(land=land, wind=4.5, wind_deg=200, band=2600, laps=(0, 0), quality=quality, kind="ocean", tint=(.004, .052, .072), seed=5)
            self.water_ob = self.water.build(self.sea, "AM_Water"); self.water_ob = self.water_ob if not isinstance(self.water_ob, (list, tuple)) else self.water_ob[0]
            log("sea")
        # road
        self.road(quality, has)
        dress.damp(self)
        dress.parapets(self); log("parapets")
        if has("village"):
            dress.village(self, quality); log("village")
        if has("green"):
            dress.plants(self, quality); log("plants")
        if has("life"):
            dress.life(self, quality); log("life")
        dress.far(self, quality)
        # four laps of coast, a longer strip of sea
        def inst(c, n, k):
            e = bpy.data.objects.new(f"{n}_{k}", None); e.instance_type, e.instance_collection = "COLLECTION", c; e.location = k * self.step
            self.world.objects.link(e); return e
        self.tiles = [(inst(self.lap, "AM_Tile", k), k) for k in range(-1, 3)]
        self.tiles += [(inst(self.green, "AM_GreenTile", k), k) for k in range(-1, 2)]          # plants, houses: not on the farthest copy, over 1 km away
        self.seas = [(inst(self.sea, "AM_SeaTile", k), k) for k in range(-3, 13)]
        dress.grade(self); sky_blender.apply_haze([m for m in bpy.data.materials if not m.name.startswith(("W992_Lining", "W992_Lamp", "TL_", "AM_Black", "AM_Damp", "AM_Wake", "W992_Pipe"))]); dress.after_haze(self)
        log("built", len(bpy.data.objects), "objects")

    # -------------------------------------------------- road
    def road(self, quality, has):
        surf = self.surf
        objs = tunnel_build.build_link(surf, collection=self.lap, materials=dress.materials(), continuation=False, light_scale=2.0, quality=quality, s_range=(0, surf.length))
        dress.mouths(self, objs)
        if self.clip != "loop":
            dress.link(self, objs, quality)
        log("road")

    def matrix(self, k):
        return Matrix(self.surf.c.matrix(k)) if k else Matrix.Identity(4)

    # -------------------------------------------------- per frame
    def frame(self, f):
        sc = self.sc; sc.frame_set(int(f) + 1)
        d = self.d; s = float(np.interp(f, d["frame"], d["s"])); self.s = s
        t = f / FPS if self.clip == "loop" else (f / FPS + (12.0 if self.clip == "arrival" else 0.0))      # arrival frame 360 = loop frame 720
        L = self.surf.length
        passed = s % L > (layout.MOUTH + layout.EXIT) / 2
        n = math.floor(s / L) + (1 if passed else 0)                                 # laps carried forward
        for e, k in self.tiles:
            e.location = (k + n if k > -1 or not passed else k + n) * self.step
        for e, k in self.seas:
            e.location = (k + n) * self.step
        if hasattr(self, "water"):
            self.water.update(self.water_ob, t % 60)
        for fn in getattr(self, "hooks", []):
            fn(t, s, f)
        sc.view_settings.exposure = self.exposure(s)
        bpy.context.view_layer.update()

    def exposure(self, s):
        """The eye adapts over 50 m on the way in and again before the exit; no jump at either mouth. The dark join sits at the library's own level."""
        a = (s + layout.LENGTH / 2) % self.surf.length - layout.LENGTH / 2
        k = smooth(layout.MOUTH - 8, layout.MOUTH + 45, a) * (1 - smooth(layout.EXIT - 58, layout.EXIT - 4, a))
        low = 1.35
        if self.clip == "departure":
            k = smooth(layout.MOUTH - 8, layout.MOUTH + 45, s); low += (.3 - low) * smooth(layout.MOUTH + 25, layout.MOUTH + 90, s)
        elif self.clip == "arrival":
            k = 1 - smooth(layout.EXIT - 58, layout.EXIT - 4, s); low += (.3 - low) * (1 - smooth(layout.EXIT - 90, layout.EXIT - 25, s))
        return dress.EV + (low - dress.EV) * float(k)

    def movers(self):
        return getattr(self, "_movers", [])


def _when():
    import scene; return scene.WHEN


def _north():
    import scene; return scene.NORTH
