"""P992 aerodynamic parts: rear wing, front fascia/splitter, arch blades, louvres, skirts, fins, valance and diffuser."""
import importlib
import json
import os
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
SECTIONS = ("aero_wing", "aero_front", "aero_side", "aero_rear")


def build(ctx):
    path = os.path.join(HERE, "body_interface.json")
    itf = json.load(open(path)) if os.path.exists(path) else {}
    out, errors = {}, {}
    for name in SECTIONS:
        if not os.path.exists(os.path.join(HERE, name + ".py")):
            continue
        try:
            importlib.import_module(name).build(ctx, itf, out)
        except Exception as e:
            traceback.print_exc()
            errors[name] = e
    if errors:
        raise RuntimeError(f"aero sections failed: {errors}")
    return out
