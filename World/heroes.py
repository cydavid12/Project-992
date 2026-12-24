"""heroes: public entry for original heroes, flyers and creatures (see World/HEROES_API.md).
    import heroes
    r = heroes.add_event("acrobat", collection, anchor=dict(pos=(x, y, z), heading=h), t0=5, fps=30, frame_start=1, seed=1)
    p = heroes.plan_event("acrobat", seed=1)        # numpy only, for occluder and camera checks
"""
from heroes_core import EVENTS, add_event, plan_event  # noqa: F401
import heroes_city  # noqa: F401
import heroes_cast  # noqa: F401  (second version of the New York performers)
for _m in ("creatures_fx", "creatures_fx_giant", "creatures_fx_winged", "creatures_fx_titan"):
    try:
        __import__(_m)
    except ModuleNotFoundError as e:
        if e.name != _m:
            raise


def list_events():
    return {k: v["doc"] for k, v in EVENTS.items()}
