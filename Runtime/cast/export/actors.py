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
    "spin_wet": I("spin_wet", own="wedge"), "merge_touch": I("merge_touch"), "spill_boxes": I("spill_boxes"), "spill_lemons": I("spill_lemons"), "hydrant": dict(I("hydrant"), skip=("INC_water",)), "snowbank": I("snowbank"), "train_commuter": C("craft_rail", "commuter", 17, 2), "train_metro": C("craft_rail", "metro", 16, 2), "train_freight": C("craft_rail", "freight", 14, 2, wagons=14), "train_steam": C("craft_rail", "steam", 9, 4), "tram_ghost": C("craft_rail", "tram", 7, 2, ghost=True, driver=False),
    "boat_fishing": C("craft_water", "fishing_boat", 4.6, 6), "boat_ferry": C("craft_water", "small_ferry", 8, 6), "boat_big_ferry": C("craft_water", "large_ferry", 10, 6), "boat_speed": C("craft_water", "speedboat", 17, 6, spray=False), "boat_yacht": C("craft_water", "yacht", 3.4, 6), "boat_longship": C("craft_water", "longship", 3.8, 6),
    **{n: dict(lib="air", event=n, args={}, T=T) for n, T in (("helicopter", 11), ("airliner", 6), ("balloon", 12), ("airship", 12), ("drone", 4))}, "seaplane": C("craft_water", "seaplane", 33, 3, spray=False),
    **{f"cyclist{i}": dict(lib="ride", event="bicycle", args=dict(seed=i * 31 + 4), T=1.4, skip=()) for i in range(4)}, "horses": dict(lib="herd", event="horse", args={}, T=8), "ibex": dict(lib="herd", event="ibex", args={}, T=16), "glacier": S("calving_glacier", water=False),
    "airboat": dict(lib="air", event="airboat", args={}, T=4), "gondola": dict(lib="air", event="gondola", args={}, T=8),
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
        import incidents_fx
        incidents_fx.Plume.pose = lambda self, t, tag: setattr(self.ob, "hide_render", True)      # its smoke grids are never recorded (the app makes the smoke); without this a machine without openvdb builds no crash at all
        p = incidents.plan(a["event"], side=1, seed=0)
        if k.pop("own", None):                                                          # one of our supercars with its own damage
            import supercars
            root, _ = supercars.build("wedge", colour="orange", lamps="day", lod=1, seed=3, collection=col); p.cars["car"]["damage"] = False
            s = incidents.build(p, at=(0, 0, 0), heading=0., t0=0., furniture=False, patch=False, cars={"car": root}, on_lamps=supercars.on_lamps); spin = supercars.SpinOut(root, p, place=False, t0=0.)
            def both(f):
                s.pose(f); spin.pose(f)
            return both, 10., dict(paint=[float(x) for x in supercars.COLOURS["orange"][0]])
        s = incidents.build(p, at=(0, 0, 0), heading=0., t0=0., furniture=a["event"] == "snowbank", patch=False, **k)
        if getattr(s, "hyd", None):
            s.hyd = (*s.hyd[:2], float(s.hyd[2]), *s.hyd[3:])
        T = float(getattr(p, "T", getattr(p, "duration", 12.))); return s.pose, T, dict(ego=[[t / 5, *[float(getattr(p.ego.at(t / 5), q)) for q in ("x", "y", "speed", "brake")]] for t in range(int(T * 5))] if not isinstance(p.ego.at(0.), dict) else [])
    if a["lib"] == "aftermath":
        import incidents
        s = incidents.aftermath(a["event"]); return s.pose, float(a["T"]), {}
    if a["lib"] == "ride":                                                              # one turn of the pedals, then again
        import numpy as np
        import people, people_props as pp
        v = pp.BIKE["dev"] / a["T"]; A = people.loop_riders([(0, -400, 0), (0, 400, 0)], "bicycle", n=1, seed=k["seed"], season="summer", speed=v, both_ways=False) if "both_ways" in people.loop_riders.__code__.co_varnames else people.loop_riders([(0, -400, 0), (0, 400, 0)], "bicycle", n=1, seed=k["seed"], season="summer", speed=v)
        act = A[0]; act["t_start"] = -400. / v; act["visible"] = (-1e4, 1e4); C_ = people.Crowd([dict(act, visible=(0., 60.))], col, lod=1); y0 = -400. + v * 400. / v
        def pose(f):
            C_.pose(f)
        import people_motion as pm
        way = [[float(x) for x in pm.path_at(act, pm.travel(act, np.array([t / 15.]))[0])[0][0]] for t in range(int(a["T"] * 15) + 1)]; return pose, float(a["T"]), dict(unroll=way, speed=v)
    if a["lib"] == "herd":
        import copy
        import showpieces_wild as W
        r = copy.deepcopy(W.REINDEER)
        if a["event"] == "horse":
            r.update(name="horse", scale=1., speed=9., period=.52, duty=.30, phase=(0., .12, .52, .64), hip=(-.62, .16, 1.10), sho=(.50, .16, 1.04), seg=((.56, .62), (.52, .58)), leg_r=((.17, .065, .036), (.13, .055, .035)), foot=(.062, .075, .06), bob=.055, body=[((0, -.86, 1.22), (.12, .17)), ((0, -.68, 1.22), (.27, .31)), ((0, -.1, 1.16), (.29, .33)), ((0, .38, 1.17), (.26, .34)), ((0, .68, 1.24), (.17, .25))], hump=((0, .30, 1.40), (.11, .24, .12)),
                     neck=[((0, .56, 1.24), (.15, .27)), ((0, .86, 1.50), (.10, .20)), ((0, 1.08, 1.76), (.08, .14))], head=[((0, 1.00, 1.84), (.07, .09)), ((0, 1.14, 1.84), (.095, .13)), ((0, 1.34, 1.70), (.07, .09)), ((0, 1.54, 1.55), (.058, .062)), ((0, 1.60, 1.51), (.03, .03))], ears=((.06, 1.02, 1.95), .09), tail=[(0, -.84, 1.34), (0, -1.10, 1.22), (0, -1.28, .92)], coat=((.13, .055, .022), (.20, .10, .045)))
        else:
            r.update(name="ibex", speed=.55, period=1.5, scale=.95, coat=((.17, .13, .09), (.24, .19, .14)), neck=[((0, .45, .92), (.13, .20)), ((0, .62, 1.06), (.105, .16)), ((0, .74, 1.26), (.085, .12))], head=[((0, .68, 1.32), (.06, .07)), ((0, .80, 1.33), (.075, .085)), ((0, .95, 1.25), (.052, .06)), ((0, 1.06, 1.18), (.035, .04)), ((0, 1.09, 1.16), (.02, .02))], ears=((.08, .72, 1.40), .06))
        cls = type("Own", (W.Herd,), dict(spec=r, count=6 if a["event"] == "horse" else 3, gap=3.4 if a["event"] == "horse" else 2.6, T=float(a["T"]))); e = cls(sc, cam, at=(0, 0, 0), heading=0., t0=0.)
        import showpieces_fx as F, showpieces_core as K
        for i, (o, _) in enumerate(e.an):                                               # mane and long tail, or the ibex's ringed horns
            q = K.Mesh()
            if a["event"] == "horse":
                q.tube([(0, .50, 1.50), (0, .80, 1.74), (0, 1.02, 1.95), (0, 1.10, 1.94)], [(.02, .10), (.025, .11), (.025, .08), (.02, .03)], "D", 10); q.tube([(0, -.84, 1.32), (0, -1.12, 1.20), (0, -1.32, .92), (0, -1.38, .66)], [.04, .06, .075, .02], "D", 10)
            else:
                [q.tube([(x * .035, .76, 1.40), (x * .07, .68, 1.66), (x * .12, .48, 1.84), (x * .16, .24, 1.84), (x * .18, .08, 1.70)], [.032, .030, .025, .017, .006], "D", 10) for x in (-1, 1)]
            F.mesh_ob(f"{a['event']}_more{i}", q, dict(D=F.surface("OwnDark" + a["event"], (.022, .014, .009) if a["event"] == "horse" else (.12, .095, .07), .75)), o, col)
        base = e.pose
        return base, float(a["T"]), dict(speed=r["speed"])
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
