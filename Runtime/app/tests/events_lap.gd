extends "res://tests/events_play.gd"
## The special moments as they really come: the scheduler announces them by itself, the player looks for their place, with the real roads, traffic and weather; no drawing. One lap or more from a date and hour.
##   godot --headless --path Runtime/app -s tests/events_lap.gd -- --laps=1 --time=2026-06-12T09:00 [--seed=11] [--km=0] [--out=<file, one line of JSON for each moment>]
## For each: did it find its place, how many seconds was it readable (look() of events_play.gd), how near did it come to the Porsche. At the end nothing may be left of any of them.
const DT := 0.1

func run() -> void:
	var a := {}; for q in OS.get_cmdline_user_args(): a[q.trim_prefix("--").get_slice("=", 0)] = q.get_slice("=", 1)
	for f in ResourceLoader.list_directory("res://vehicle/assets/traffic"): if f.ends_with(".glb"): TrafficCar.prepare(f.get_basename())
	CastFx.Points.watch = true; m = Stage.new(); root.add_child(m); m.add_child(m.cam); m.add_child(m.car); m.cam.current = true
	var src := WorldSource.new(); src.dir = ProjectSettings.globalize_path("res://").path_join("../../cache/worlds/miami"); m.tiles.source = src
	cast = Cast.new(); cast.main = m; cast.quiet = true; m.add_child(cast); cast.set_process(false)
	var time := String(a.get("time", "2026-06-12T09:00"))
	begin(time, float(a.get("km", "0.1")), int(a.get("seed", "11"))); for i in 20: frame(DT)
	var core: Object = m.director.core; var ev: CastEvents = cast.events; var laps := float(a.get("laps", "1")); var list := {}; var before := count(); var gone := 0.0; var t := 0.0; var n := 0; var was := Vector2.INF; var length := SetPath.of(core).length
	core.events.arrive(core.local); core.events.next_t = core.local + 30.0
	while gone < laps * length and t < laps * 4000.0:
		frame(DT); t += DT; n += 1
		if n % 15 == 0: await process_frame
		var e: Dictionary = m.director.ego(); var here := Vector2(e.x, e.z); if was != Vector2.INF: gone += minf(here.distance_to(was), 20.0)
		was = here
		for x: Dictionary in core.events.active:
			var k := "%s@%d" % [x.id, int(x.t0)]
			if not list.has(k): list[k] = {"id": x.id, "at": snappedf(gone / 1000.0, 0.01), "hour": snappedf(fposmod(m.civil, 86400.0) / 3600.0, 0.1), "rarity": x.rarity, "began": -1.0, "seen": 0.0, "px": 0.0, "gap": 99.0, "blow": -1.0, "t": t, "sky": core.weather.STATES[core.weather.state] if core.get("weather") else ""}
		for k: String in ev._on:
			var s: Dictionary = ev._on[k]
			if s.get("wait", false): continue
			if not list.has(k): list[k] = {"id": s.id, "at": snappedf(gone / 1000.0, 0.01), "hour": 0.0, "rarity": "", "began": -1.0, "seen": 0.0, "px": 0.0, "gap": 99.0, "blow": -1.0, "t": t, "sky": ""}
			var o: Dictionary = list[k]; if o.began < 0.0: o.began = snappedf(t - o.t, 0.1)
			var px: float = look(s)[0]; o.px = maxf(o.px, px); if px >= READABLE: o.seen += DT
			o.last = t; o.gap = minf(o.gap, gap_to(ev.guests))
			if s.do == "wreck" and not s.scene.after: o.blow = maxf(o.blow, 0.0) + (DT if px >= READABLE and absf(s.scene.t - s.scene.plan.first - 0.75) < 1.25 else 0.0)
	core.events.next_t = 1e18; for i in 4000: frame(DT); if i % 15 == 0: await process_frame
	var out := PackedStringArray(); var lost := 0; var unseen := 0; var touched := 0
	for k: String in list:
		var o: Dictionary = list[k]; var drawn: bool = o.id in ["fireworks_bay", "new_year_fireworks", "heat_lightning", "partial_rainbow", "holiday_lights", "halloween_lights"]; if o.began < 0.0: o.why = ev.missed.get(o.id, "")
		var say: String = "no place: %s" % o.get("why", "") if o.began < 0.0 else "by heavens.gd or on the houses, not measured here" if drawn else "ok" if o.seen >= BRIEF.get(o.id, 2.5) else "HARDLY SEEN"
		lost += int(o.began < 0.0); unseen += int(say == "HARDLY SEEN"); touched += int(o.gap < 0.35); o.say = say; for f: String in ["seen", "px", "gap", "blow", "t"]: o[f] = snappedf(o[f], 0.01)
		print("%-24s %5.2f km %4.1f h %-13s began after %5.1f s, readable %5.1f s, up to %4.0f px, gap %5.2f m%s  %s" % [o.id, o.at, o.hour, o.sky, o.began, o.seen, o.px, o.gap, ", the blow %.1f s" % o.blow if o.blow >= 0.0 else "", say]); out.append(JSON.stringify(o))
	var left := count() - before; var things: int = ev.guests.filter(func(g: Dictionary) -> bool: return g.id != "bike").size() + ev._pending.size() + ev._on.values().filter(func(s: Dictionary) -> bool: return s.do != "strings").size()
	if a.has("out"): var f := FileAccess.open(a.out, FileAccess.WRITE); f.store_string("\n".join(out) + "\n"); f.close()
	var fine := touched == 0 and left <= 0 and things == 0
	print("events_lap: %s %.1f km in %.0f s from %s: %d moments, %d found no place, %d hardly seen, %d touched the Porsche, left behind %d nodes, %d things" % ["PASS" if fine else "FAIL", gone / 1000.0, t, time, list.size(), lost, unseen, touched, left, things])
	m.free(); await process_frame; quit(0 if fine else 1)

func begin(time: String, km: float, seed_: int) -> void:
	m.civil = Time.get_unix_time_from_datetime_string(time + (":00" if time.length() < 17 else "")); m.director = load("res://director/director.gd").new(); m.add_child(m.director)
	if not m.director.setup({"slug": "miami", "world_dir": "", "seed": seed_, "civil_unix": m.civil}): print("FAIL no drive: ", m.director.failed); quit(1); return
	m.director.core.solid_tiles.open(ProjectSettings.globalize_path("res://").path_join("../../cache/worlds/miami/solids.p9s"))
	var at := SetPath.of(m.director.core).at_km(km); var st: Dictionary = m.director.save_state(); st.edge = at.edge; st.s = at.s; st.path_i = at.i; m.director.load_state(st)
	var e: Dictionary = m.director.ego(); m.origin = PackedFloat64Array([snappedf(e.x, 256.0), 0.0, snappedf(e.z, 256.0)]); m.cam.cut(); cast._world = "?"
