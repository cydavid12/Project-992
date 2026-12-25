extends SceneTree
## Logic tests, no picture: godot --headless --path . -s tests/run.gd
var bad := 0; var n := 0
func ok(c: bool, what: String) -> void:
	n += 1
	if not c: bad += 1; print("FAIL ", what)

func _init() -> void:
	_scripts(); _power(); _governor(); _places(); _sun(); _spread(); _stream_memory(); _stream_disk()
	print("P992 tests: %d checks, %d failed" % [n, bad]); quit(1 if bad else 0)

func _scripts() -> void:
	for d: String in ["res://", "res://core", "res://standin", "res://director", "res://vehicle", "res://ocean"]:
		if DirAccess.dir_exists_absolute(d):
			for f in DirAccess.get_files_at(d):
				if f.ends_with(".gd"): ok((load(d.path_join(f)) as GDScript).can_instantiate(), "script parses: " + f)

func _power() -> void:
	var M := PowerPolicy.Mode
	ok(PowerPolicy.decide({}).mode == M.RUN, "nothing known runs")
	ok(PowerPolicy.decide({"visible": false, "on_battery": true}).mode == M.PAUSED, "covered pauses")
	ok(PowerPolicy.decide({"on_battery": true}).mode == M.REDUCED, "battery reduces")
	ok(PowerPolicy.decide({"on_battery": true, "pause_on_battery": true}).mode == M.PAUSED, "battery pauses on request")
	ok(PowerPolicy.decide({"thermal": 1}).mode == M.RUN and PowerPolicy.decide({"thermal": 2}).mode == M.REDUCED and PowerPolicy.decide({"thermal": 3}).mode == M.PAUSED, "heat steps")
	for k: String in ["asleep", "locked", "user_paused"]: ok(PowerPolicy.decide({k: true}).mode == M.PAUSED, k)

## A machine whose frame costs `cost` ms at scale 1 on preset 1; each preset is 1.5 times the one below.
func _run_governor(cost: float, seconds: float) -> Dictionary:
	var g := Governor.new(); var scale := 0.58; var t := 0.0; var over := 0.0; var scales := [0.45, 0.58, 0.67, 0.85]
	while t < seconds:
		var work := cost * scale * scale * pow(1.5, g.tier - 1) + 3.0; var dt := maxf(work, 33.3) / 1000.0; t += dt
		if t > seconds * 0.5 and work > 33.3: over += dt
		var r := g.observe(work, dt, scale, 0.45, minf(1.0, scales[g.tier] * 1.25))
		if r.has("scale"): scale = r.scale
		if r.has("tier"): scale = scales[r.tier]
	return {"tier": g.tier, "scale": scale, "over": over / (seconds * 0.5), "changes": g.changes, "work": cost * scale * scale * pow(1.5, g.tier - 1) + 3.0}
func _governor() -> void:
	var slow := _run_governor(110.0, 600.0); ok(slow.work < 33.3 and slow.over < 0.02, "slow machine settles under target %s" % slow)
	var fast := _run_governor(12.0, 600.0); ok(fast.tier == 3 and fast.scale >= 0.85 and fast.work > 0.6 * 33.3, "fast machine climbs, then holds in the comfort band %s" % fast)
	var faster := _run_governor(5.0, 900.0); ok(faster.tier == 3 and faster.scale > 0.97, "very fast machine reaches native size %s" % faster)
	for c: float in [30.0, 45.0, 60.0, 75.0, 90.0]:
		var r := _run_governor(c, 1800.0); ok(r.over < 0.05 and r.changes < 60, "cost %s stays calm %s" % [c, r])

func _places() -> void:
	ok(Places.scheduled(0.0, []) == "nocturne" and Places.scheduled(6 * 8640.0, []) == "miami" and Places.scheduled(86399.0, []) == "tokyo", "clock order")
	ok(Places.scheduled(0.0, ["miami"]) == "miami" and Places.scheduled(8 * 8640.0, ["miami", "norway"]) == "norway", "places without data are skipped")

func _sun() -> void:
	# Reference: solar noon height = 90 - latitude + declination. Solstices and equinox 2026; longitude 0, equation of time under 4 minutes.
	for r: Array in [["2026-06-21T12:02:00", 51.5, 61.94], ["2026-12-21T11:58:00", 51.5, 15.06], ["2026-03-20T12:07:00", 0.0, 89.7]]:
		var h := rad_to_deg(asin(Sun.direction(Time.get_unix_time_from_datetime_string(r[0]), r[1], 0.0).y)); ok(absf(h - r[2]) < 0.4, "sun height %s: %.2f" % [r, h])
	var morning := Sun.direction(Time.get_unix_time_from_datetime_string("2026-03-20T07:00:00"), 40.0, 0.0); ok(morning.x > 0.9, "morning sun is in the east")
	var noon := Sun.direction(Time.get_unix_time_from_datetime_string("2026-03-20T12:07:00"), 40.0, 0.0); ok(noon.z > 0.6, "noon sun is in the south (+Z)")
	# Full moon 2026-12-24 01:28 UTC, new moon 2026-12-09 00:52 UTC.
	ok(Sun.moon_lit(Time.get_unix_time_from_datetime_string("2026-12-24T01:28:00")) > 0.99 and Sun.moon_lit(Time.get_unix_time_from_datetime_string("2026-12-09T00:52:00")) < 0.01, "moon phase")
	var a := Sun.transmittance(Vector3.UP); var b := Sun.transmittance(Vector3(1.0, 0.03, 0.0).normalized())
	ok(a.b > 0.6 and a.b < 0.85 and b.r > 3.0 * b.b, "low sun is dim and red %s %s" % [a, b])

func _spread() -> void:
	var a := PackedFloat64Array(); for i in 100: a.append(100.0 - i)
	var s: Dictionary = load("res://core/capture.gd")._spread(a); ok(s.p50 == 50.0 and s.p99 == 99.0 and s.max == 100.0 and s.mean == 50.5, "percentiles %s" % s)

func _drive(source: Object, frames: int, what: String) -> Streamer:
	var t := Streamer.new(); root.add_child(t); t.radius = 900.0; t.budget_mb = 60.0; t.start(source)
	var z := 0.0; var worst := 0; var most := 0.0; var director: Node = load("res://standin/director.gd").new(); director.setup({"seed": 0})
	t.update(director.ego().x, 0.0, director.route_ahead(1200.0, 96.0), true)
	for i in frames:
		director.step(1.0 / 30.0, {}); var e: Dictionary = director.ego(); z = e.z
		t.update(e.x, z, director.route_ahead(1200.0, 96.0)); worst = maxi(worst, t.late); most = maxf(most, t.used_mb); OS.delay_usec(300)
	ok(worst == 0, "%s: no tile near the car is ever missing (%d)" % [what, worst]); ok(most <= 62.0, "%s: budget kept (%.1f MB)" % [what, most])
	var behind := t.loaded.keys().filter(func(k: Vector2i) -> bool: return (k.y * t.tile_size) - z > 1300.0).size(); ok(behind == 0, "%s: tiles behind are freed" % what)
	director.free(); return t
func _stream_memory() -> void:
	var t := _drive(StandinWorld.new(), 3000, "memory")
	var before := (t.loaded.values()[0].node as Node3D).position; t.rebase(PackedFloat64Array([256.0, 0.0, -2048.0]))
	ok(((t.loaded.values()[0].node as Node3D).position - before).is_equal_approx(Vector3(-256.0, 0.0, 2048.0)), "rebase moves tiles")
	while not t.jobs.is_empty(): t._collect(8); OS.delay_msec(1)
	t.free()

func _stream_disk() -> void:
	# Real binary scenes on disk, loaded through ResourceLoader threads.
	var dir := OS.get_cache_dir().path_join("p992-test"); DirAccess.make_dir_recursive_absolute(dir.path_join("test")); var g := StandinWorld.new(); var list := []
	for y in range(-12, 5):
		for x in [-1, 0, 1]:
			var lods := []
			for l in 2:
				var node := g._build(Vector2i(x, y), l)
				for c in node.get_children(): c.owner = node
				var p := PackedScene.new(); p.pack(node); var f := "tile_%d_%d_%d.scn" % [x, y, l]; ResourceSaver.save(p, dir.path_join("test").path_join(f), ResourceSaver.FLAG_COMPRESS)
				lods.append({"file": f, "max_distance": StandinWorld.LODS[l].max_distance, "bytes": StandinWorld.LODS[l].bytes}); node.free()
			list.append({"x": x, "y": y, "lods": lods})
	var j := FileAccess.open(dir.path_join("test/world.json"), FileAccess.WRITE); j.store_string(JSON.stringify({"schema": 1, "slug": "test", "tile_size": 256, "tiles": list})); j.close()
	var w := WorldSource.find("test", dir); ok(w != null, "world.json found")
	var t := _drive(w, 1500, "disk"); ok(t.added > 30, "disk tiles entered (%d)" % t.added)
	while not t.jobs.is_empty(): t._collect(8); OS.delay_msec(1)
	t.free()
