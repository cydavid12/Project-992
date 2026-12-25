"""Rare moments of the New York lap, declared as patches in render_events.json. Imported only when an event is asked for.
Each entry of EVENTS takes the City and returns a callable (clip frame, camera y). Times are loop seconds; the camera stands at y = 342.6 from 33.8 to 38.7 s."""
import math
import bpy
import numpy as np
import ny_plan as plan
import ny_kit as nk
from ny_kit import Matrix, Vector

FPS, N, LAP = plan.FPS, plan.FRAMES, plan.LAP
SPAN = {"acrobat": (925, 1320), "caped_partner": (875, 1155), "signal_light": (985, 1410), "villain_chase": (1000, 1410), "steam_burst": (1330, 1700), "supercars": (985, 1175)}


def rel(name, f):
    """Event frame of loop frame f, or None outside the event."""
    a, b = SPAN[name]; q = (f - a) % N
    return q if q < b - a else None


class Hero:
    """A figure of World/heroes.py; keyed by Blender frame, hidden outside its own frames."""

    def __init__(self, city, name, event, pos, heading, **kw):
        import heroes
        col = bpy.data.collections.new("NY_Ev_" + name); city.sc.collection.children.link(col)
        self.r = heroes.add_event(event, col, anchor=dict(pos=pos, heading=heading), t0=SPAN[name][0] / FPS, fps=FPS, frame_start=1, **kw); self.movers = ()

    def __call__(self, f, cy):
        pass


def acrobat(city):
    # swings in over the car, 7 to 15 m above the crossing, clear of the boards, and lands on a theatre canopy behind its blade sign
    return Hero(city, "acrobat", "acrobat", (-4.8, 395., 24.), 0., seed=1, width=24., length=120, line=15, low=-17., high=-8.8, land=(-11.2, 28.2, -18.5))


def caped_partner(city):
    # comes down diagonally between the boards to the canopy of the next theatre
    return Hero(city, "caped_partner", "glide_partner", (-6.1, 377., 45.1), -.2, seed=1)


class Show:
    def __init__(self, city, name, event, at, heading=0., **kw):
        import showpieces
        self.name, before = name, {o: o.hide_render for o in bpy.data.objects}
        self.e = showpieces.add(event, city.sc, city.cam, at=at, heading=heading, t0=SPAN[name][0] / FPS, **kw)
        self.own = [o for o in bpy.data.objects if o not in before]; self.movers = ()

    def __call__(self, f, cy):
        k = rel(self.name, f); a = SPAN[self.name][0]
        self.e.pose((a + k if k is not None else a - 5) + 1)          # its clock runs on through the end of the loop
        if k is None:
            for o in self.own:
                o.hide_render = True


def signal_light(city):
    city.cam.data.clip_end = 90000.
    return Show(city, "signal_light", "signal_light", (-30., 1500., 0.), roof=(-60., 0., 120.), throw=820., base=430.)


def villain_chase(city):
    return Show(city, "villain_chase", "villain_chase", (-4.8, plan.J2, 0.), trip_x=-10.)


def steam_burst(city):
    return Show(city, "steam_burst", "steam_burst", (2.9, 432., 0.), stack=False, wind=(1.6, .5))


class Supercars:
    """Two exotics cross in front of the waiting car on the side street's last green seconds."""
    CARS = (("wedge", "orange", -1.8, 35.35, 11.2, 5), ("hyper", None, 1.7, 36.25, 11.4, 2))

    def __init__(self, city):
        import supercars
        self.sc = supercars; self.v = []; self.movers = []
        col = bpy.data.collections.new("NY_Ev_supercars"); city.sc.collection.children.link(col)
        for d, c, dy, tc, v, sd in self.CARS:
            root, pose = supercars.build(d, colour=c, finish="wet", lamps="night", lod=0, seed=sd, collection=col, beams=d == "wedge")
            self.v.append((root, pose, [root, *root.children_recursive], dy, tc, v)); self.movers.append(root)

    def __call__(self, f, cy):
        k = rel("supercars", f); t = f / FPS % 60.; base = -LAP if cy < plan.MID else 0.
        for root, pose, obs, dy, tc, v in self.v:
            x = lambda q: -4.8 + v * (t + q / FPS - tc); on = k is not None and -46. < x(0) < 60.
            root.animation_data_clear()
            for q in (-1, 1, 0):
                root.location = (x(q), plan.J1 + dy + base, -.03); root.rotation_euler = (0, 0, -math.pi / 2)
                if q:
                    root.keyframe_insert("location", frame=f + 1 + q)
                pose(distance=x(q) + 100., steer=0., frame=f + 1 + q)
            for o in obs:
                o.hide_render = not on or o.type == "EMPTY"


EVENTS = {"acrobat": acrobat, "caped_partner": caped_partner, "signal_light": signal_light, "villain_chase": villain_chase, "steam_burst": steam_burst, "supercars": Supercars}
