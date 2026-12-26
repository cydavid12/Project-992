extends Node
## Plays a Mac to the wallpaper code (tests/desktop.sh). Checks windows, pause rules, sleep, rotation and saved state; not Apple's behaviour.
var bad := 0; var n := 0; var fake := OS.get_environment("P992_FAKE"); var main: Node; var w: Node
func ok(c: bool, what: String) -> void:
	n += 1
	if not c: bad += 1; print("FAIL ", what)
func mac(d: Dictionary) -> void:
	var base := {2: 0, 3: 1, 4: 0, 5: 0, 6: 0, 9: 0, 10: 0, 15: 0}; base.merge(d, true)
	var f := FileAccess.open(fake, FileAccess.WRITE)
	for k: int in base: f.store_line("%d %f" % [k, base[k]])
func secs(t: float) -> void: await get_tree().create_timer(t, true, false, true).timeout
func until(c: Callable, what: String, limit := 12.0) -> void:
	var t := Time.get_ticks_msec()
	while not c.call() and Time.get_ticks_msec() - t < limit * 1000.0: await get_tree().process_frame
	ok(c.call(), what)
func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS; mac({3: 0}); main = load("res://main.tscn").instantiate(); add_child(main)
	for c in main.get_children(): if c.get_script() == load("res://core/wallpaper.gd"): w = c
	var M := PowerPolicy.Mode; w.patience = 600.0      # shaders on the processor of a busy machine take their time
	ok(main.still != null and main.still.up(), "the first still is up before the city")
	await until(func() -> bool: return w.mode == M.PAUSED, "covered while it loads: pauses", 150.0); await secs(2.0); ok(not w.revealed, "and waits"); mac({})
	await until(func() -> bool: return w.desktop and w.revealed, "revealed once the desktop is seen", 250.0); ok(Mac.ask(Mac.WINDOW_ALPHA_NOW) == 1.0, "alpha 1"); ok(w.settled, "revealed because shaders were ready, not because time ran out (calm %d after %.0f s)" % [w._calm, w._wait])
	await until(func() -> bool: return w._copies.size() == int(main.opt.num("fake-displays", 1)) - 1, "one window per display")
	ok(w.mode == M.RUN and main.is_processing(), "running (%d %s)" % [w.mode, w.why]); mac({3: 0})
	await until(func() -> bool: return w.mode == M.PAUSED, "covered: pauses"); var held: float = main.elapsed; await secs(1.5); ok(main.elapsed == held, "covered: nothing moves")
	mac({}); await until(func() -> bool: return w.mode == M.RUN and main.elapsed > held, "uncovered: goes on")
	mac({6: 1}); await until(func() -> bool: return w.mode == M.REDUCED and main.preset_name == "battery", "battery: reduced")
	mac({4: 3}); await until(func() -> bool: return w.mode == M.PAUSED, "critical heat: paused")
	mac({9: 1}); await until(func() -> bool: return w.why.contains("display off"), "display asleep: paused")
	mac({}); await until(func() -> bool: return w.mode == M.RUN and main.preset_name == "balanced", "cool again: preset back")
	var jumps: int = main.resumes; w._wall -= 7200.0; await until(func() -> bool: return main.resumes > jumps, "two hours of sleep noticed"); ok(main.is_processing(), "and the drive goes on")
	w._choose("place", "norway"); w._follow_clock()
	await until(func() -> bool: return main.slug == "norway", "place by hand: arrives, at once or through a tunnel", 60.0)
	var at: Dictionary = main.director.save_state(); w.save(); var again := Settings.new()
	ok(again.values.place == "norway" and absf(float(again.state.norway.z) - float(at.z)) < 5.0, "choices and position survive a restart")
	await until(func() -> bool: return main.still == null, "the still is gone", 20.0)
	print("P992 desktop: %d displays, %d checks, %d failed" % [int(main.opt.num("fake-displays", 1)), n, bad]); get_tree().quit(1 if bad else 0)
