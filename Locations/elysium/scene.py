"""Elysium for the render pipeline (Tools/SCENE_API.md): a mountain road above a sea of cloud, early afternoon."""
import json, math, os, sys
import bpy
import numpy as np

SCENE = {"api": 1, "weather": ["broken-cloud"], "light": ["day"], "track": "track_spec.json", "samples": 64, "events": "render_events.json"}

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
WHEN, NORTH, SHADE, SKY, HAZE = "2027-04-08T13:40", -28., .30, "clear", (15000., 900.)

OUT_EV, IN_EV = .75, 3.0                               # exposure on the open road and inside the rock
PHOTO = "kloofendal_48d_partly_cloudy_puresky"


def _paths():
    for p in (HERE, ROOT + "/World", ROOT + "/Motion", ROOT + "/Vehicle"):
        if p not in sys.path:
            sys.path.insert(0, p)


def _eye(S, clip, track_dir, layout):
    """Exposure as an eye would set it: opens inside the rock, closes again outside. Smooth, and equal at the loop's ends."""
    import json as _j
    d = np.load(os.path.join(track_dir, clip + ".npz")); f, m = d["frame"], d["s"] + (layout.START if clip == "loop" else 0.)
    if clip != "loop":
        b = {k: d[k] for k in ("x", "y")}; q = [S.sample(float(x), float(y), s_hint=None) for x, y in zip(b["x"][::15], b["y"][::15])]; near = np.array([abs(float(a["u"])) < 4. for a in q]); st = np.array([float(a["s"]) for a in q])
        st = np.where(st > S.length / 2 + 60, st - S.length, st); m = np.interp(f, f[::15], np.where(near, st, layout.T_IN + 40.))
    inside = ((m > layout.T_IN + 4) & (m < layout.T_OUT - 14)).astype(float); k = np.hanning(121); k /= k.sum(); e = np.convolve(np.pad(inside, 60, mode="edge"), k, "valid"); ev = OUT_EV + (IN_EV - OUT_EV) * e
    if clip != "loop":                                   # the bore has its own lamps, set for exposure 0.3
        ev = OUT_EV + (.3 - OUT_EV) * e
    return f, ev


class Scene:
    def __init__(self, clip, track_dir, quality, skip=()):
        _paths()
        import apply, cave, common, layout, life, plants, road_build, sky_blender, tunnel_build, world
        common.clear_scene(); self.sc = sc = bpy.context.scene; self.clip = clip
        for i, n in enumerate(("Land", "Road", "Air", "Plants", "Life")):
            c = bpy.data.collections.new("ELY_" + n); sc.collection.children.link(c); setattr(self, n.lower(), c)
        S = self.surf = layout.surface(); L = self.L = world.Land(S); hooks = self.hooks = []; self.early = []; self.moving = []
        T = world.T; terr = self.terr = L.terrain()
        lead = self.lead = None if clip == "loop" else cave.Lead(S, track_dir, clip)
        road_range = {"loop": (0, S.length), "departure": (layout.T_OUT - S.length, layout.T_IN - 3.), "arrival": (layout.T_OUT + 3., S.length + layout.T_IN)}[clip]
        road_build.build_road(S, quality=quality, s_range=road_range, collection=self.road)
        if lead:
            lead.trim(S, list(self.road.all_objects), L)
            tunnel_build.build_link(lead.surf, quality=quality, collection=self.road)          # themed lining: ours, then the next place's, then the shared dark middle
        cave.parapets(self.road, S, layout.B_IN - 5, layout.B_OUT + 5)
        if not lead:
            cave.parapets(self.road, S, 86., 147., sides=(1,), name="ELY_Sill", pitch=2.6, gap=0., high=.34)
        cave.markers(self.road, S, ((172., 334.), (446., 566.)))
        path = np.array([S.point(a, 1.7) for a in np.arange(0, S.length, 4.)])
        if "land" not in skip:
            ob = terr.build(self.land, "ELY_Land", quality=quality, focus=path[:, :2].tolist())
            ob = ob[0] if isinstance(ob, (list, tuple)) else ob
            if lead:
                lead.cut(ob)
        pale = cave.tint(T.material("limestone"), "ELY_Pale", (1.0, .98, .95)); dark = cave.tint(T.material("floating"), "ELY_Basalt", (.52, .53, .55)); mats = (pale, dark); ax = cave.Axis(S)
        gal = cave.gallery(self.land, ax, layout.T_IN, layout.T_OUT, mats, step=.16 if quality == "final" else .3)
        if lead:
            lead.cut(gal)
        if clip != "departure":
            cave.roots(self.land, ax, 124. if clip == "loop" else layout.T_OUT - cave.INSIDE + .5, layout.T_OUT + .6)
        if "masses" not in skip:
            self.masses = world.masses(self.land, L, quality); world.far_peaks(self.land, L)
        if "cloud" not in skip:
            sea = world.cloud_sea(self.air, L, quality); world.cloud_fringe(self.air, sea); kb = sea.data.shape_keys.key_blocks
            hooks.append(lambda f: (setattr(kb["A"], "value", math.cos(f * math.tau / 1800)), setattr(kb["B"], "value", math.sin(f * math.tau / 1800))))
        hooks.append(world.shadow_layer(self.air, L, SHADE))
        self.falls = world.Falls(self.air); hooks.append(self.falls.at); layout.place_falls(self)
        if "life" not in skip:
            if clip == "loop":                           # both leads are clear of it: it is out of sight at frames 0 and 720
                car = life.Oncoming(self.life, S, start=layout.MEET); self.early.append(car.at); self.moving.append(car.root)
            b = L.basin; c = b["mid"][:2] - b["left"] * 230 + b["along"] * 215; fl = life.Flock(self.life, c, (210., 95.), 46., phase=.10, turn=1.2); fl.t0 = 360 if clip == "arrival" else 0; self.early.append(fl.at)
            self._keyed = [o for o in self.life.all_objects]; self.early.insert(0, lambda f: life.clear_keys(self._keyed))
        if "plants" not in skip:
            plants.build(self, quality)
        if "car" in skip:                                # quick looks at the land alone
            for n in ["P992_Body"] + ["P992_%s_%s" % (a, w) for a in ("Hub", "Spin") for w in ("FL", "FR", "RL", "RR")]:
                sc.collection.objects.link(bpy.data.objects.new(n, None))
        else:
            ctx, _, err = common.build_car("final" if quality == "final" else "draft")
            assert not err, err
        info = apply.apply(track_dir, clip, frame0=1, running=1, lamps="car" not in skip); self.cam = info["camera"]; self.cam.data.clip_end = 40000
        import sky, sky_dome
        sky_dome.PHOTO.setdefault(PHOTO, dict(h0=0.)); sky_dome.pick = lambda st: dict(pid=PHOTO, mode="photo", detail=1.0)      # our own partly cloudy noon sky
        st = sky.sky_state("elysium", WHEN, SKY, 4, NORTH); st["fog"].update(visibility_m=HAZE[0], density_per_m=3.912 / HAZE[0], height_m=HAZE[1])   # moist air over the cloud sea
        r = sky_blender.apply(sc, st, frame0=-359 if clip == "arrival" else 1, width=8192 if quality == "final" else 4096, camera=self.cam)
        sky_blender.apply_haze([m for m in bpy.data.materials if not m.get("no_haze")]); self.sky = r
        sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Medium High Contrast"; sc.view_settings.exposure = .75
        cy = sc.cycles; cy.max_bounces, cy.diffuse_bounces, cy.glossy_bounces, cy.transmission_bounces, cy.transparent_max_bounces = 8, 3, 4, 6, 24
        cy.debug_use_compact_bvh = True; cy.sample_clamp_indirect = 6; cy.caustics_reflective = cy.caustics_refractive = False
        for o in bpy.data.objects:                       # scenery stands still: no motion data for it, only the camera blurs it
            if o.name.startswith(("ELY_", "VEG_", "W992", "P992_Terrain")) and not o.name.startswith(("ELY_Bird", "ELY_T", "ELY_Onc")):
                o.cycles.use_motion_blur = False
        self.eye = _eye(S, clip, track_dir, layout)
        self.frame(0)

    def frame(self, f):
        t = f + (360 if self.clip == "arrival" else 0)   # the world's own clock is the loop's: the arrival ends on loop frame 720
        for h in self.early:
            h(f)
        self.sc.frame_set(int(f) + 1)
        for h in self.hooks:
            h(t)
        self.sc.view_settings.exposure = float(np.interp(f, *self.eye))

    def movers(self):
        return getattr(self, "moving", [])


def build(clip, track_dir, quality, events=()):
    if events:
        raise ValueError("Elysium has no extra events yet: %s" % (events,))
    return Scene(clip, track_dir, quality)
