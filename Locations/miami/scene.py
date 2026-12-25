"""Miami, 60 s loop: bay causeway, a short land tunnel, and the channel bridge towards the beach skyline. See Tools/SCENE_API.md and lap.py."""
import os, sys

SCENE = {"api": 1, "weather": ["broken-cloud"], "light": ["day"], "samples": 64, "threshold": 0.015, "events": "render_events.json"}
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
WHEN, SKY = "2027-06-20T17:00", "clear"                      # clear air and a hard sun; the broken cloud comes from the photograph below

EV_DAY, EV_TUNNEL = 1.3, 2.0


def _paths():
    for p in (HERE, ROOT + "/Vehicle", ROOT + "/World", ROOT + "/Motion", ROOT + "/Effects"):
        if p not in sys.path:
            sys.path.append(p)


def prepare(track_dir):
    _paths(); import lap
    lap.export(track_dir)


def sky(sc, cam, width, f0=0):
    """The shared sky with one more CC0 cloud photograph (fetch_assets.py), and the bright, contrasty exposure of a coastal afternoon."""
    import bpy, fetch_assets, lap, sky_blender, sky_dome
    if not os.path.exists(fetch_assets.PATH):
        raise RuntimeError("run python3 Locations/miami/fetch_assets.py first")
    keep = sky_dome.pick; sky_dome.PHOTO[fetch_assets.SKY] = {"h0": 0.}; sky_dome.pick = lambda st: dict(pid=fetch_assets.SKY, mode="photo", detail=1.0)
    try:
        r = sky_blender.ready("miami", WHEN, SKY, scene=sc, seed=3, north_deg=lap.NORTH, width=width, camera=cam, frame0=1 - f0)
    finally:
        sky_dome.pick = keep
    v = sc.view_settings; v.view_transform = "AgX"; v.look = "AgX - Medium High Contrast"; v.exposure = EV_DAY
    v.use_white_balance, v.white_balance_temperature, v.white_balance_tint = True, 7600, 8
    g = bpy.data.node_groups.new("MIA_Lens", "CompositorNodeTree"); g.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")   # a trace of glow round sun glints and lamps
    a, b, c = g.nodes.new("CompositorNodeRLayers"), g.nodes.new("CompositorNodeGlare"), g.nodes.new("NodeGroupOutput"); a.scene = sc
    for k, q in (("Type", "Fog Glow"), ("Quality", "Medium"), ("Threshold", 2.2), ("Size", .3), ("Strength", .12)):
        b.inputs[k].default_value = q
    g.links.new(a.outputs["Image"], b.inputs["Image"]); g.links.new(b.outputs["Image"], c.inputs[0]); sc.compositing_node_group = g; sc.render.use_compositing = True
    return r


LAMPS = ("SignalLamp", "Lamp", "lamp", "LED", "TNL_", "TO_", "TX_")            # materials that really give light


def only_lamps():
    """The haze is an emission on every surface. Left alone, Cycles takes each hazed triangle of each copy (lawn, palms, water) for a lamp: 6 GB of light tree and half the render time."""
    import bpy
    for m in bpy.data.materials:
        if m.cycles.emission_sampling == "AUTO" and not any(k in m.name for k in LAMPS):
            m.cycles.emission_sampling = "NONE"


def trim():
    """Hand back what only the build needed: decoded pictures (Cycles reads the files itself) and free heap pages."""
    import bpy, ctypes, gc
    for i in bpy.data.images:
        if i.source == "FILE" and not i.is_dirty and not i.packed_file:
            i.buffers_free()
    gc.collect()
    try:
        ctypes.CDLL("libc.so.6").malloc_trim(0)
    except OSError:
        pass


class Scene:
    def __init__(self, clip, track_dir, quality, sky_width=8192, events=()):
        import bpy, numpy as np
        import common, lap
        if os.environ.get("MIA_CAR"):                            # review only: a car saved earlier by common.build_car
            bpy.ops.wm.open_mainfile(filepath=os.environ["MIA_CAR"])
        else:
            common.clear_scene()
            try:                                                 # the lighter chase car (Vehicle/chase.py) as soon as it is part of the project
                import chase as car
            except ImportError:
                car = common
            car.build_car(quality)
        import apply
        self.info = apply.apply(track_dir, clip, frame0=1, running=1); self.clip = clip; sc = self.scene = bpy.context.scene; cam = self.info["camera"]; cam.data.clip_end = 14000
        d = dict(np.load(os.path.join(track_dir, "loop.npz"))); whole = np.isin(d["frame"], np.arange(1800)); c = dict(np.load(os.path.join(track_dir, clip + ".npz")))
        off = {"loop": 0., "departure": 0., "arrival": float(np.interp(720, d["frame"], d["s"])) - float(np.interp(360, c["frame"], c["s"]))}[clip]
        import place, sky_blender
        ego = dict(s=d["s"][whole], frame=c["frame"], here=c["s"] + off, x=c["x"], y=c["y"])
        self.sky = sky(sc, cam, sky_width, 360 if clip == "arrival" else 0)
        self.place = place.Place(clip, ego, quality, self.info["meta"]); self.s = np.interp(np.arange(int(c["frame"].max()) + 1), c["frame"], c["s"] + off); 
        self.extra, self.event_objects = [], []
        if events:
            import miami_events
            for e in events:
                obs, pose = miami_events.add(self.place, sc, e); self.event_objects += obs; self.extra += [pose] if pose else []
        sky_blender.apply_haze(); self.place.clouds(); only_lamps()
        import car_weather, car_weather_drive, car_weather_state
        cross = np.flatnonzero(self.s > lap.MOUTH) if clip == "departure" else np.flatnonzero(self.s > lap.EXIT); k = dict(mouth=int(cross[0])) if clip != "loop" else {}
        self.weather = car_weather.CarWeather(bpy.data.objects["P992_Body"], car_weather_drive.Drive.from_track(track_dir, clip), "miami", quality=quality, state=car_weather_state.CarState(salt=.04, dust=.0, grime=.03, dry=.05), layers=("film", "wing", "lamps", "discs"), **k)     # a coastal film, much lighter than the table's desert dust; only_lamps()
        cam.data.dof.use_dof = True; cam.data.dof.focus_distance, cam.data.dof.aperture_fstop = 8.0, 5.6
        cy = sc.cycles; cy.max_bounces, cy.diffuse_bounces, cy.glossy_bounces, cy.transmission_bounces, cy.transparent_max_bounces = 7, 3, 4, 5, 32
        cy.sample_clamp_indirect = 8; cy.debug_use_compact_bvh = True; cy.debug_use_spatial_splits = False; cy.debug_bvh_time_steps = 0; cy.volume_bounces = 2; trim()

    def frame(self, f):
        self.scene.frame_set(int(f) + 1); self.place.frame(f)
        import lap
        s = float(self.s[min(int(f), len(self.s) - 1)]) - 6.5     # the camera, not the car, meets the light
        a = lap.ease(lap.MOUTH - 14, lap.MOUTH + 52, s) if self.clip != "arrival" else 1.; b = lap.ease(lap.EXIT - 52, lap.EXIT + 14, s) if self.clip != "departure" else 0.
        self.scene.view_settings.exposure = EV_DAY + (EV_TUNNEL - EV_DAY) * float(a - b)     # the eye opens inside and closes again at the exit
        self.weather.set(int(f))
        for pose in self.extra:
            pose(int(f))

    def movers(self):
        return self.place.moving


def build(clip, track_dir, quality, events=(), **k):
    _paths(); return Scene(clip, track_dir, quality, events=events, **k)
