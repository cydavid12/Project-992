extends SceneTree
## The small signs of life in the REAL app (main.tscn, everything that is plugged in), no picture: do they happen, not only exist?
##   XDG_DATA_HOME=$(mktemp -d) godot --headless --path Runtime/app -s tests/alive.gd -- --time=2026-12-18T21:30 --world=miami --step=0.05 --preset=balanced [--worlds=<repo>/cache/worlds]
## Idle shake at a stand, greeting with the headlamps and its answer, black car, birthday from a file, breath in the cold, the driver's head, battery, music, Focus.
var bad := 0; var n := 0; var main: Node; var cast: Node; var core: Object
func ok(c: bool, what: String) -> void: n += 1; print("  ok   " if c else "FAIL  ", what); bad += int(not c)
func _initialize() -> void: _run.call_deferred()
func frames(k: int) -> void: for i in k: await process_frame
func hold(k: int) -> void: for i in k: core.sim.v[0] = 0.0; core.sim.a[0] = 0.0; await process_frame

func _run() -> void:
	main = load("res://main.tscn").instantiate(); root.add_child(main); await frames(5); core = main.director.get("core"); cast = main.get_node_or_null("Cast")
	if core == null or cast == null or not main.car.has_method("breath"): print("alive: needs the road graph, the cast and the car (tools/plug_in.sh)"); quit(2); return
	core.events.next_t = 1e18; await frames(20)
	await _still(); await _cold(); await _bend(); await _black(); await _flash(); await _birthday(); _mac()
	print("P992 alive: %d checks, %d failed" % [n, bad]); main.free(); await frames(2); quit(1 if bad else 0)

## Held at a stand: the body moves, less than a millimetre, the wheels do not; the Mac's wish for less motion stops it.
func _still() -> void:
	var at := []; var wheel := []
	for i in 40: core.sim.v[0] = 0.0; core.sim.a[0] = 0.0; await process_frame; at.append(main.car.body.position); wheel.append(main.car.hubs.RL.global_position - main.car.global_position)
	var most := 0.0; var least := 1e9; for p: Vector3 in at.slice(15): most = maxf(most, p.y + p.x); least = minf(least, p.y + p.x)
	var hub := 0.0; for p: Vector3 in wheel.slice(15): hub = maxf(hub, p.distance_to(wheel[-1]))
	ok(most - least > 0.0002 and most - least < 0.003, "at a stand the body trembles, %.2f mm" % ((most - least) * 1000.0)); ok(hub < 0.0003, "its wheels stay on the road (%.2f mm)" % (hub * 1000.0))
	main.still_body = true; await hold(40); var p0: Vector3 = main.car.body.position; await hold(6)
	ok(main.car.body.position.distance_to(p0) < 0.0002, "none with Reduce Motion (%.3f mm)" % (main.car.body.position.distance_to(p0) * 1000.0)); main.still_body = false

func _cold() -> void:
	var w: Dictionary = main.director.weather().duplicate(); w.temperature = 21.0; main.weather_fixed = w; await frames(3); ok(main.car._breath == null, "no breath at 21 degrees")
	w.temperature = 6.0; for i in 4: core.sim.v[0] = 0.0; await process_frame
	ok(main.car._breath != null and main.car._breath.emitting, "white breath at the pipes at 6 degrees"); ok(main.car.breath(6.0, 0.0) > 3.0 * main.car.breath(6.0, 14.0) and main.car.breath(12.0, 0.0) == 0.0, "torn away by speed, none from 12 degrees on")
	w.temperature = 21.0; await frames(3); ok(not main.car._breath.emitting, "and gone when it is warm"); main.weather_fixed = {}

func _bend() -> void:
	var car: Node3D = main.car; for i in 40: car.drive({"speed": 12.0, "steer": 0.15}, 0.05)
	var a: float = car.hubs.P992_Head.basis.get_euler().y; for i in 40: car.drive({"speed": 12.0, "steer": 0.0}, 0.05)
	ok(a > 0.1 and a < 0.4 and absf(car.hubs.P992_Head.basis.get_euler().y) < 0.02, "the driver looks into the bend, %.0f degrees, and ahead again" % rad_to_deg(a))

## Plays one event through the director, as its own dice would, and watches it until `seen` says yes.
func _play(id: String, seen: Callable) -> bool:
	for go in 6:
		var t0: float = core.local; while cast.events.can(id) == false and core.local - t0 < 240.0: await process_frame
		core.events.active.clear(); core.events.play(id, core.local); t0 = core.local
		while core.local - t0 < 45.0:
			await process_frame
			if seen.call(): return true
	return false
func _scene(id: String) -> Dictionary:
	for s: Dictionary in cast.events._on.values(): if s.id == id: return s
	return {}

func _black() -> void:
	var fits: Array = core.events.all.filter(func(e: Dictionary) -> bool: return e.id == "black_car_again"); ok(fits.size() == 1 and not fits[0].has("requires") and fits[0].place == "miami", "the black car needs nothing of another city")
	var came: bool = await _play("black_car_again", func() -> bool: var s := _scene("black_car_again"); return s.has("cars") and not s.cars.is_empty() and s.cars[0].n.visible and s.cars[0].s < 150.0)
	ok(came and _scene("black_car_again").paint[0] < 0.01, "the black car comes towards us")

func _flash() -> void:
	var ours := [0.0, 0.0]; var theirs := [0.0, 0.0]
	await _play("headlamp_flash", func() -> bool:
		var s := _scene("headlamp_flash"); if s.is_empty(): return false
		if main.car.channels.head > 2.0 and ours[0] == 0.0: ours[0] = core.local
		if s.has("cars") and not s.cars.is_empty() and s.has("asked") and cast.events.blink(s.t - s.asked - 1.1) > 0.0 and theirs[0] == 0.0: theirs[0] = core.local
		return ours[0] > 0.0 and theirs[0] > 0.0)
	ok(ours[0] > 0.0, "the Porsche flashes its high beam"); ok(theirs[0] > ours[0] and theirs[0] - ours[0] < 2.0, "the other answers %.1f s later" % (theirs[0] - ours[0]))
	await frames(40); ok(main.car.channels.head <= 1.0, "then its lamps are as before")

func _birthday() -> void:
	var party: Node; for k: Node in main.get_children(): if k is Party: party = k
	ok(party != null and party.birthday == null, "without a file nobody is celebrated"); if party == null: return
	var f := "user://birthday_test.txt"; var w := FileAccess.open(f, FileAccess.WRITE); w.store_string("12-18 Ana\n"); w.close(); party.file = f; party.look(); DirAccess.remove_absolute(f)
	ok(party.birthday != null and party.birthday.date == "12-18", "birthday.txt is read"); party.birthday._second = Birthday.START; core.events.active.clear()
	main.weather_fixed = {"rain": 0.0, "cloud": 0.2, "visibility": 20000.0, "temperature": 21.0}; party.set("_wait", 0.0); var t0: float = core.local; var show := {}
	while core.local - t0 < 1200.0 and show.is_empty(): await process_frame; show = _scene("birthday_drones")
	ok(not show.is_empty(), "the drones rise for it"); await frames(3); var sky: GDScript = load("res://cast/skyshow.gd"); ok(sky.wish == "ANA", "with the name")
	core.events.active.clear(); await frames(20); ok(party._owed == false and not party.step(main._clock(), main.weather_fixed, -0.5), "once, not twice"); main.weather_fixed = {}
	for k: String in ["ANA", "MAXIMILIAN", "HAPPY"]:
		var l: Array = sky._party(2, k) if k != "HAPPY" else sky._party(1, ""); var box := Rect2(l[0][1], Vector2.ZERO); for q: Array in l: for i in range(1, q.size()): box = box.expand(q[i])
		ok(l.size() >= k.length() and box.size.x < 205.0 and absf(box.get_center().x) < 12.0 and box.size.y > 20.0, "%s is written, %.0f by %.0f m" % [k, box.size.x, box.size.y])

## What macOS says without being asked for a permission (core/mac.gd), put into the words of core/reactions.gd by core/wallpaper.gd.
func _mac() -> void:
	var W: Object = load("res://core/wallpaper.gd").new(); ok(W.music(1.0, 1.0) == 0.0, "one second of sound is a ping")
	for i in 8: W.music(1.0, 1.0)
	ok(W.music(1.0, 1.0) == 1.0 and W.music(0.0, 1.0) == 0.0 and W.music(-1.0, 1.0) == 0.0, "eight are music; silence and unknown are none"); W.free()
	var R: GDScript = load("res://core/reactions.gd")
	var run := func(s: Dictionary) -> Dictionary:
		var r: Object = R.new(); var o := {}; for i in 40: o = r.observe(s, 0.5)
		return o
	var low: Dictionary = run.call({"on_battery": true, "battery": 0.15}); var full: Dictionary = run.call({"on_battery": true, "battery": 0.8}); var dark: Dictionary = run.call({"on_battery": true, "battery": -0.01})
	ok(low.extras < full.extras and low.pace < full.pace and is_equal_approx(dark.extras, full.extras), "below 20 percent calmer than above, unknown counts as full"); ok(run.call({"music": 1.0}).sound < 0.6 and run.call({}).sound == 1.0, "our sound steps back for music")
	if Mac.present() and OS.get_environment("P992_FAKE") != "":
		var f := FileAccess.open(OS.get_environment("P992_FAKE"), FileAccess.WRITE); f.store_string("25 14\n26 1\n"); f.close(); ok(Mac.ask(Mac.BATTERY) == 14.0 and Mac.ask(Mac.OTHERS_AUDIO) == 1.0 and Mac.ask(Mac.REDUCE_MOTION) == -1.0, "the helper answers for battery and sound")
