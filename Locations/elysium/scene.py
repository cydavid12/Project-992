"""Elysium for the render pipeline (Tools/SCENE_API.md): a mountain road above a sea of cloud, early afternoon."""
import json, math, os, sys
import bpy
import numpy as np

SCENE = {"api": 1, "weather": ["clear"], "light": ["day"], "track": "track_spec.json", "samples": 64}

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
WHEN, NORTH, SHADE = "2027-04-08T13:40", -28., .30


def _paths():
    for p in (HERE, ROOT + "/World", ROOT + "/Motion", ROOT + "/Vehicle"):
        if p not in sys.path:
            sys.path.insert(0, p)


class Scene:
    def __init__(self, clip, track_dir, quality, skip=()):
        _paths()
        import apply, cave, common, layout, plants, road_build, sky_blender, world
        common.clear_scene(); self.sc = sc = bpy.context.scene; self.clip = clip
        for i, n in enumerate(("Land", "Road", "Air", "Plants", "Life")):
            c = bpy.data.collections.new("ELY_" + n); sc.collection.children.link(c); setattr(self, n.lower(), c)
        S = self.surf = layout.surface(); L = self.L = world.Land(S); hooks = self.hooks = []
        T = world.T; terr = self.terr = L.terrain()
        road_range = {"loop": (0, S.length), "departure": (-160, layout.T_IN + 12), "arrival": (layout.T_OUT - 12, S.length + 40)}[clip]
        road_build.build_road(S, quality=quality, s_range=road_range, collection=self.road)
        path = np.array([S.point(a, 1.7) for a in np.arange(0, S.length, 4.)])
        if "land" not in skip:
            ob = terr.build(self.land, "ELY_Land", quality=quality, focus=path[:, :2].tolist())
            if clip != "loop":
                layout.clear_bore(ob, track_dir, clip)
        pale = cave.tint(T.material("limestone"), "ELY_Pale", (1.0, .98, .95)); dark = cave.tint(T.material("floating"), "ELY_Basalt", (.52, .53, .55)); mats = (pale, dark); ax = cave.Axis(S)
        if clip == "loop":
            cave.gallery(self.land, ax, layout.T_IN, layout.T_OUT, mats, step=.16 if quality == "final" else .3); cave.roots(self.land, ax, 124., layout.T_OUT + .6)
        else:
            layout.lead(clip, track_dir, self, mats, quality)
        if "masses" not in skip:
            self.masses = world.masses(self.land, L, quality); world.far_peaks(self.land, L)
        if "cloud" not in skip:
            sea = world.cloud_sea(self.air, L, quality); kb = sea.data.shape_keys.key_blocks
            hooks.append(lambda f: (setattr(kb["A"], "value", math.cos(f * math.tau / 1800)), setattr(kb["B"], "value", math.sin(f * math.tau / 1800))))
        hooks.append(world.shadow_layer(self.air, L, SHADE))
        self.falls = world.Falls(self.air); hooks.append(self.falls.at); layout.place_falls(self)
        if "plants" not in skip:
            plants.build(self, quality)
        if "car" in skip:                                # quick looks at the land alone
            for n in ["P992_Body"] + ["P992_%s_%s" % (a, w) for a in ("Hub", "Spin") for w in ("FL", "FR", "RL", "RR")]:
                sc.collection.objects.link(bpy.data.objects.new(n, None))
        else:
            ctx, _, err = common.build_car("final" if quality == "final" else "draft")
            assert not err, err
        info = apply.apply(track_dir, clip, frame0=1, running=1, lamps="car" not in skip); self.cam = info["camera"]; self.cam.data.clip_end = 40000
        r = sky_blender.ready("elysium", WHEN, "clear", scene=sc, seed=4, north_deg=NORTH, camera=self.cam, width=8192 if quality == "final" else 4096)
        sky_blender.apply_haze([m for m in bpy.data.materials if not m.get("no_haze")]); self.sky = r
        sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Medium High Contrast"; sc.view_settings.exposure = .75
        cy = sc.cycles; cy.max_bounces, cy.diffuse_bounces, cy.glossy_bounces, cy.transmission_bounces, cy.transparent_max_bounces = 8, 3, 4, 6, 24
        cy.sample_clamp_indirect = 6; cy.caustics_reflective = cy.caustics_refractive = False
        self.frame(0)

    def frame(self, f):
        self.sc.frame_set(int(f) + 1)
        for h in self.hooks:
            h(f)

    def movers(self):
        return getattr(self, "moving", [])


def build(clip, track_dir, quality):
    return Scene(clip, track_dir, quality)
