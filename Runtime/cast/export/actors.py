"""Which library makes which actor. Local frame of an actor: +Y travel or away, +X right, Z up (the app sees -Z ahead)."""
import math
H = lambda n, **k: dict(lib="heroes", event=n, args=k)
S = lambda n, T=None, **k: dict(lib="showpieces", event=n, args=k, T=T)
I = lambda n, **k: dict(lib="incidents", event=n, args=k)
C = lambda mod, fn, path, speed, T, **k: dict(lib="craft", mod=mod, event=fn, path=path, speed=speed, T=T, args=k)
ACTORS = {
    "acrobat": H("acrobat", rim=0), "glide_partner": H("glide_partner", rim=0), "ledge_watcher": H("ledge_watcher", rim=0), "falcon": H("falcon"), "holo_fish": H("holo_fish"), "skyline_colossus": H("skyline_colossus", flashes=0), "dragon": H("dragon", mist=0), "giant_glider": H("giant_glider", mist=0),
    "rock_giant": H("rock_giant"), "wingsuit": H("wingsuit", smoke=0), "seabird_flock": H("seabird_flock"), "pigeon_flock": H("pigeon_flock"), "bats": H("bats"), "two_whales": H("two_whales"), "dolphins": H("dolphins"), "orca_pod": H("orca_pod"),
    "robot_statue": S("robot_statue"), "villain_chase": S("villain_chase"), "camels": S("camels"), "reindeer": S("reindeer"), "ice_hotel": S("ice_hotel_glow"), "floating_temple": S("floating_temple"), "clock_tower": S("clock_strike"),
    "spin_wet": I("spin_wet"), "merge_touch": I("merge_touch"), "spill_boxes": I("spill_boxes"), "spill_lemons": I("spill_lemons"), "hydrant": I("hydrant"), "snowbank": I("snowbank"), "aftermath": dict(lib="aftermath", event="barrier", args={}, T=4),
}


def build(name, a, sc, cam):
    """-> pose(frame) or None, seconds, meta"""
    import bpy
    col = sc.collection; k = dict(a["args"])
    if a["lib"] == "heroes":
        import heroes
        for q in ("rim", "smoke", "flashes", "mist"):
            try:
                heroes.plan_event(a["event"], seed=1, **{q: k[q]}) if q in k else None
            except TypeError:
                k.pop(q)
        r = heroes.add_event(a["event"], col, anchor=dict(pos=(0, 0, 0), heading=0.), t0=0., seed=1, **k); b = [[float(x) for x in v] for v in r["bounds"]]
        return None, float(r["duration"]), dict(bounds=b, cues=[[c["id"], float(c["t"]), [float(x) for x in c["pos"]]] for c in r["cues"]])
    if a["lib"] == "showpieces":
        import showpieces
        e = showpieces.add(a["event"], sc, cam, at=(0, 0, 0), heading=0., t0=0., **k); return e.pose, float(a["T"] or e.T), dict(space=[float(x) for x in e.space])
    if a["lib"] == "incidents":
        import incidents
        p = incidents.plan(a["event"], side=1, seed=0); s = incidents.build(p, at=(0, 0, 0), heading=0., t0=0., furniture=a["event"] == "snowbank", patch=False, **k); T = float(getattr(p, "T", getattr(p, "duration", 12.))); return s.pose, T, dict(ego=[[t / 5, *[float(getattr(p.ego.at(t / 5), q)) for q in ("x", "y", "speed", "brake")]] for t in range(int(T * 5))] if not isinstance(p.ego.at(0.), dict) else [])
    if a["lib"] == "aftermath":
        import incidents
        s = incidents.aftermath(a["event"]); return s.pose, float(a["T"]), {}
    if a["lib"] == "craft":
        import importlib
        import craft_core as K
        m = importlib.import_module(a["mod"]); o = getattr(m, a["event"])(col, K.Path(a["path"]), speed=a["speed"], **k); K.animate(o, fps=30); return None, a["T"], dict(speed=a["speed"])
    raise KeyError(name)
