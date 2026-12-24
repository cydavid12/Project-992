"""Assertions for the effect contract. Plain Python for the JSON part (no Blender, no Metal); scene() needs bpy.
Called by the single final test run, or `python3 Effects/checks.py` for the static part."""
import json, os

HERE = os.path.dirname(os.path.abspath(__file__))


def _load(n):
    with open(os.path.join(HERE, n)) as f:
        return json.load(f)


def static(layers=None, settings=None, disabled=()):
    """Returns a list of problems; empty means the contract holds."""
    L, S, bad = layers or _load("layers.json"), settings or _load("settings.json"), []
    order, masks = L["composite_order"], L["masks"]
    active, ids, rank = {}, set(), -1
    for l in L["layers"]:
        i = l["id"]
        if i in ids:
            bad.append(f"duplicate layer id {i}")
        ids.add(i)
        for k in ("family", "order", "mode", "module", "depth", "masks", "blur"):
            if k not in l:
                bad.append(f"{i}: missing field {k}")
        if l.get("order") not in order:
            bad.append(f"{i}: unknown composite stage {l.get('order')}")
        for m in l.get("masks", []):
            if m not in masks:
                bad.append(f"{i}: mask {m} is not defined")
        if l["mode"] == "live":
            if "car" not in l["masks"] or "depth" not in l["masks"]:
                bad.append(f"{i}: a live layer needs car and depth masks")
        elif not os.path.exists(os.path.join(HERE, l["module"] + ".py")):
            bad.append(f"{i}: module {l['module']}.py not found")
        if l.get("enabled", True) and i not in disabled:
            if l["family"] in active:
                bad.append(f"duplicate effect: {active[l['family']]} and {i} both draw {l['family']}")
            active[l["family"]] = i
            if l["mode"] == "baked":
                if order.index(l["order"]) < rank:
                    bad.append(f"{i}: listed after a later composite stage")
                rank = max(rank, order.index(l["order"]))
        if l["order"] == "atmosphere" and "depth" not in l["masks"]:
            bad.append(f"{i}: atmospheric layer without depth mask")
    r = sorted((l["depth"] for l in L["layers"] if l["family"].startswith("rain_") and l["mode"] == "baked"))
    if any(a[1] != b[0] for a, b in zip(r, r[1:])):
        bad.append("rain depth ranges overlap or leave a gap")
    m, t, e, c = S["motion_blur"], S["timing"], S["encode"], S["colour"]
    if not m["allowed_degrees"][0] <= m["shutter_degrees"] <= m["allowed_degrees"][1]:
        bad.append("shutter outside 144..216 degrees")
    if abs(m["shutter_degrees"] / 360 - m["shutter_frames"]) > 1e-6 or abs(m["shutter_frames"] / t["fps"] - m["exposure_s"]) > 1e-5:
        bad.append("shutter degrees, frames and exposure disagree")
    if not e["bitrate_bounds_mbps"][0] <= e["bitrate_mbps"] <= e["bitrate_bounds_mbps"][1]:
        bad.append("bitrate outside bounds")
    if e["gop_frames"] > t["fps"]:
        bad.append("seek interval longer than one second")
    if c["display"] == "sRGB" and e["transfer"] != "iec61966-2-1":
        bad.append("encode transfer does not match the sRGB display transform")
    if c["blanket_grade"]:
        bad.append("blanket grade enabled")
    return bad


def scene(state, frame):
    """Checks the built Blender scene for duplicates, missing masks and effects that should be absent."""
    import bpy
    bad, seen = [], {}
    known = {l["id"]: l for l in _load("layers.json")["layers"]}
    for o in bpy.data.objects:
        if not o.name.startswith("P992_FX_") or o.name.startswith("P992_FX_bead_"):
            continue
        if o.name[-4:-3] == "." and o.name[-3:].isdigit():
            bad.append(f"duplicate effect object {o.name}")
        lid = o.get("p992_layer")
        if lid not in known:
            bad.append(f"{o.name}: no layer id")
        seen.setdefault(lid, []).append(o)
        if o.name.startswith("P992_FX_rain") and (o.parent is None or o.parent.type != "CAMERA"):
            bad.append(f"{o.name}: must ride on the camera or its streaks are blurred twice")
    def alive(lid):
        return any(not o.hide_render and o.type == "MESH" and len(o.data.vertices) for o in seen.get(lid, []))
    if state.speed_at(frame) <= 0 and alive("spray"):
        bad.append("tyre spray present at rest")
    if state.precip <= 0 and any(alive(l) for l in ("rain_near", "rain_mid", "rain_far")):
        bad.append("rain present without precipitation")
    if state.wetness < .1 and (alive("beads") or alive("streams")):
        bad.append("surface water on a dry car")
    for m in bpy.data.materials:
        n = sum(1 for x in m.node_tree.nodes if x.type == "GROUP" and x.node_tree and x.node_tree.name.startswith("P992_FX_Weather")) if m.node_tree else 0
        if n > 1:
            bad.append(f"{m.name}: wet film applied twice")
        if m.get("p992_wet") and state.wetness > 0 and not m.get("p992_wet_applied"):
            bad.append(f"{m.name}: tagged wet but has no film")
    sc = bpy.context.scene
    S = _load("settings.json")
    if state.on("fog") and not (sc.view_layers[0].use_pass_z and sc.view_layers[0].use_pass_position):
        bad.append("fog needs depth and position passes")
    if abs(sc.render.motion_blur_shutter - state.shutter_frames) > 1e-6:
        bad.append("drop exposure differs from renderer shutter")
    if sc.view_settings.view_transform != S["colour"]["view_transform"]:
        bad.append("view transform differs from settings.json")
    if any(b.get("p992_puddle_missing") for b in bpy.data.objects):
        bad.append("puddle mask missing on a road mesh")
    return bad


def require(problems):
    assert not problems, "effect contract broken:\n  " + "\n  ".join(problems)


if __name__ == "__main__":
    require(static())
    print("effect contract holds")
