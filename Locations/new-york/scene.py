"""New York for the render pipeline (Tools/SCENE_API.md): a wet evening avenue from the river tunnel to the theatre district and back."""
import json, math, os, sys

SCENE = {"api": 1, "weather": ["wet"], "light": ["night"], "samples": 64, "threshold": 0.015, "interpolate": True, "events": "render_events.json",
         "movers_note": "cabs, cars and queue as roots; walkers, steam and LED boards are cross-faded"}
HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)


def prepare(track_dir):
    import ny_plan
    ny_plan.write(track_dir)


def build(clip, track_dir, quality, events=()):
    import ny_scene
    return ny_scene.City(clip, track_dir, quality, events).scene_object()
