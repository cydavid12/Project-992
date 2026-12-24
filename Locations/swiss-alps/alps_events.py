"""Special events of the Swiss Alps loop. Imported by scene.py only when an event is asked for (Tools/SCENE_API.md, Events)."""
import math


def add(events, col, off=0):
    """Adds the named events to the built loop; returns their moving root objects."""
    out = []
    if "wingsuit" in events:
        import heroes
        # crosses high over the reservoir from the east ridge while the car runs south on the upper leg; 15 s from loop frame 780
        r = heroes.add_event("wingsuit", col, anchor=dict(pos=(520.0, -260.0, 300.0), heading=math.radians(100)), t0=26.0 - off / 30, fps=30, frame_start=1, seed=1, length=720, speed=48, glide=2.6)
        out += [o for o in r["objects"] if o.parent is None]
    return out
