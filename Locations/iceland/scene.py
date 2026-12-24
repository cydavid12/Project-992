"""Iceland, dawn: a mossy lava field and a black shore under a glacier. 60 s loop, departure and arrival. See Tools/SCENE_API.md."""
import json
import math
import os
import sys

SCENE = {"api": 1, "weather": ["broken-cloud", "mist", "wet"], "light": ["twilight"], "samples": 64, "threshold": 0.015, "interpolate": True, "events": "render_events.json",
         "movers_note": "two oncoming vehicles; the flock moves as one object"}

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
FRAMES = 1800
ENTER = 720                       # the arrival joins the loop here
WHEN, WEATHER, SEED = "2026-09-12T06:42", "cloudy", 4


def _paths():
    for p in ("Motion", "World", "Vehicle", "Effects"):
        p = os.path.join(ROOT, p)
        if p not in sys.path:
            sys.path.append(p)
    if HERE not in sys.path:
        sys.path.insert(0, HERE)


def prepare(track_dir):
    _paths()
    import layout
    import track
    spec = layout.motion_spec(layout.surface())
    clips, meta = track.build(spec, HERE)
    track.export(clips, meta, track_dir)
    with open(os.path.join(track_dir, "spec.json"), "w") as f:
        json.dump(spec, f)


def build(clip, track_dir, quality, events=()):
    _paths()
    import stage
    return stage.Scene(clip, track_dir, quality, events=events)
