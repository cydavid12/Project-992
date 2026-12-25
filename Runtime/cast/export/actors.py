"""Which library makes which actor. Local frame of an actor: +Y travel or away, +X right, Z up (the app sees -Z ahead)."""
import math
H = lambda n, **k: dict(lib="heroes", event=n, args=k)
S = lambda n, T=None, **k: dict(lib="showpieces", event=n, args=k, T=T)
I = lambda n, **k: dict(lib="incidents", event=n, args=k)
C = lambda mod, fn, speed, T, **k: dict(lib="craft", mod=mod, event=fn, speed=speed, T=T, args=k)
ACTORS = {
    "acrobat": H("acrobat", rim=0), "glide_partner": H("glide_partner", rim=0), "ledge_watcher": H("ledge_watcher", rim=0), "falcon": H("falcon"), "holo_fish": dict(H("holo_fish"), haze=True), "skyline_colossus": H("skyline_colossus", flashes=0), "dragon": H("dragon", mist=0), "giant_glider": H("giant_glider", mist=0),
    "rock_giant": H("rock_giant"), "wingsuit": H("wingsuit", smoke=0), "seabird_flock": H("seabird_flock"), "pigeon_flock": H("pigeon_flock"), "bats": H("bats"), "two_whales": dict(H("two_whales"), skip=("_ring",)), "dolphins": H("dolphins"), "orca_pod": dict(H("orca_pod"), skip=("_ring",)),
    "robot_statue": S("robot_statue"), "villain_chase": S("villain_chase"), "camels": S("camels"), "reindeer": S("reindeer"), "ice_hotel": S("ice_hotel_glow"), "floating_temple": S("floating_temple"), "clock_tower": S("clock_strike"),
    "spin_wet": I("spin_wet"), "merge_touch": I("merge_touch"), "spill_boxes": I("spill_boxes"), "spill_lemons": I("spill_lemons"), "hydrant": dict(I("hydrant"), skip=("INC_water",)), "snowbank": I("snowbank"), "train_commuter": C("craft_rail", "commuter", 17, 2), "train_metro": C("craft_rail", "metro", 16, 2), "train_freight": C("craft_rail", "freight", 14, 2, wagons=14), "train_steam": C("craft_rail", "steam", 9, 4), "tram_ghost": C("craft_rail", "tram", 7, 2, ghost=True, driver=False),
    "boat_fishing": C("craft_water", "fishing_boat", 4.6, 6), "boat_ferry": C("craft_water", "small_ferry", 8, 6), "boat_big_ferry": C("craft_water", "large_ferry", 10, 6), "boat_speed": C("craft_water", "speedboat", 17, 6, spray=False), "boat_yacht": C("craft_water", "yacht", 3.4, 6), "boat_longship": C("craft_water", "longship", 3.8, 6),
    **{n: dict(lib="air", event=n, args={}, T=T) for n, T in (("helicopter", 11), ("airliner", 6), ("balloon", 12), ("airship", 12), ("drone", 4))}, "seaplane": C("craft_water", "seaplane", 33, 3, spray=False),
    "aftermath": dict(lib="aftermath", event="barrier", args={}, T=4),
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
        p = incidents.plan(a["event"], side=1, seed=0); s = incidents.build(p, at=(0, 0, 0), heading=0., t0=0., furniture=a["event"] == "snowbank", patch=False, **k)
        if getattr(s, "hyd", None):
            s.hyd = (*s.hyd[:2], float(s.hyd[2]), *s.hyd[3:])
        T = float(getattr(p, "T", getattr(p, "duration", 12.))); return s.pose, T, dict(ego=[[t / 5, *[float(getattr(p.ego.at(t / 5), q)) for q in ("x", "y", "speed", "brake")]] for t in range(int(T * 5))] if not isinstance(p.ego.at(0.), dict) else [])
    if a["lib"] == "aftermath":
        import incidents
        s = incidents.aftermath(a["event"]); return s.pose, float(a["T"]), {}
    if a["lib"] == "air":
        import air
        return getattr(air, a["event"])(col), float(a["T"]), {}
    if a["lib"] == "craft":                                                             # driven straight ahead; the packer takes the way out again
        import importlib, types
        import numpy as np
        import craft_core as K
        line = [(0, 0, 0), (0, 500, 0), (0, 1000, 0)]; v = a["speed"]; m = importlib.import_module(a["mod"]); fn = getattr(m, a["event"]); n = 2
        sea = types.SimpleNamespace(wave=tuple(np.array(q, float) for q in ((.12, .3), (.05, -.12), (2 * math.pi / 6, 2 * math.pi / 3), (.16, .05), (0., 1.))), lam=np.array([50., 20.]), loop=6., wind=5., wind_deg=200.)
        if a["mod"] == "craft_rail":
            o = fn(col, K.Path(line), speed=v, **k); o.set_lights(1)
        elif a["event"] == "seaplane":
            o = fn(col, (0, 0, 0), 0., sea, None, t_touch=60., wake=False, **k)
        else:
            o = fn(col, K.Path(line), sea, None, wake=False, **({} if a["event"] in ("yacht", "longship") else dict(speed=v)), **k)
        p0 = []
        def pose(f):
            o.pose((f - 1) / 30)
        o.pose(0.); q0 = np.array(o.motion.pos(0.)) if hasattr(o, "motion") else np.zeros(3)
        if a["event"] == "seaplane":
            way = []
            for t in range(int(a["T"] * 15) + 1):
                o.pose(t / 15.); way.append([float(x) for x in o.root.location])
            return pose, float(a["T"]), dict(unroll=way)
        return pose, float(a["T"]), dict(unroll=[[float(x) for x in (np.array(o.motion.pos(t / 15.)) if hasattr(o, "motion") else np.array([0, v * t / 15., 0]))] for t in range(int(a["T"] * 15) + 1)])
    raise KeyError(name)
