extends SceneTree
## Writes core/programs.json, the list of every pair of shader and vertex layout the drive needs (core/programs.gd). No picture. After every new city, car, plant, person or shader:
##   godot --headless --path Runtime/app -s tests/programs_list.gd -- files [world=<repo>/cache/worlds/miami]        every tile, front and model as it lies on the disk (all levels of detail)
##   godot --headless --path Runtime/app -s tests/programs_list.gd -- drive --world=miami --world-root=... --step=0.0333 --no-label      the running app at 24 places, by day, dusk, night and in rain
##   godot --headless --path Runtime/app -s tests/programs_events.gd                                                   and every event
## Each run adds to the list; "fresh" as an argument begins it anew. "check" writes nothing and fails when something is missing.
var P := Programs.new(); var have := {}; var before := 0; var came := {}
func _init() -> void: _go.call_deferred()
func _go() -> void:
	var a := OS.get_cmdline_user_args(); begin(a)
	if "files" in a: files()
	if "drive" in a: await drive()
	done("check" in a); quit(1 if "check" in a and have.size() > before else 0)

func begin(a: PackedStringArray) -> void:
	P.world = ProjectSettings.globalize_path("res://").path_join("../../cache/worlds/miami").simplify_path()
	for q in a: if q.begins_with("world="): P.world = q.substr(6)
	if not "fresh" in a: for q: Array in P.open(): for c: Array in Programs.covers(q): have[Programs.key(c)] = c
	before = have.size()
func add(found: Dictionary, from: String) -> void:
	for k: String in found: if not have.has(k): have[k] = found[k][0]; came[k] = from
func done(only_look := false) -> void:
	for k: String in came: print("  new: ", k.left(150), "   from ", came[k])
	print("P992 programs: %d pairs known, %d new" % [before, have.size() - before]); if not only_look: Programs.save(have, Programs.LIST)

func files() -> void:
	var n := 0; var list: Array[String] = []
	for d: String in [P.world, P.world.path_join("facades"), P.world.path_join("shared")]: for f in DirAccess.get_files_at(d): if f.get_extension() == "scn": list.append(d.path_join(f))
	_walk("res://", list)
	for f in list:
		var s := ResourceLoader.load(f, "", ResourceLoader.CACHE_MODE_REUSE) as PackedScene; if s == null: continue
		var i := s.instantiate(); if i == null: continue
		add(P.of_tree(i), f.get_file()); i.free(); n += 1
		if n % 500 == 0: P._mats.clear()      # numbers of freed materials are given again
	print("%d files read" % n)
func _walk(d: String, list: Array[String]) -> void:
	for f in ResourceLoader.list_directory(d):
		if f.ends_with("/"): if not d + f in ["res://tests/", "res://tools/", "res://world/", "res://director/", "res://standin/"]: _walk(d + f, list)
		elif f.get_extension() in ["scn", "tscn", "glb"] and f != "main.tscn": list.append(d.path_join(f))

func drive() -> void:
	var main: Node = (load("res://main.tscn") as PackedScene).instantiate(); root.add_child(main); await process_frame; var lab: GDScript = load("res://core/lab.gd"); var way := SetPath.of(main.director.core)
	var hours := [["2026-06-20T12:30", "clear"], ["2026-12-23T17:20", "clear"], ["2026-12-31T23:00", "clear"], ["2026-09-16T15:00", "storm"], ["2026-10-30T21:00", "rain"], ["2026-01-05T08:00", "fog"]]
	for i in 24:
		var h: Array = hours[i % hours.size()]; main._set_clock(h[0]); main.weather_fixed = lab.sky_for(h[1]); main._start_on(way.at_km(fmod(0.3 + i * way.length / 24000.0, way.length / 1000.0))); main.resume_after_gap()
		for k in 150:
			await process_frame
			if k % 30 == 29: add(P.of_tree(root), "km %.1f %s" % [i * way.length / 24000.0 + 0.3, h[1]])
	main.queue_free(); await process_frame; await process_frame
