extends SceneTree
## Logic tests for core/reactions.gd: godot --headless --path Runtime/app -s tests/reactions.gd
var bad := 0; var n := 0
func ok(c: bool, what: String) -> void:
	n += 1
	if not c: bad += 1; print("FAIL ", what)

func approx(a: float, b: float, tol: float = 0.001) -> bool:
	return absf(a - b) <= tol

# Drive `r` with `s` until values settle, return last result.
func _settle(r: Object, s: Dictionary, seconds: float, dt: float = 1/60.0) -> Dictionary:
	var t: float = 0.0
	var last: Dictionary = {}
	var prev: Dictionary = {}
	while t < seconds:
		prev = last
		last = r.observe(s, dt)
		t += dt
		if last == prev and t > 1.0:
			break
	return last

func _init() -> void:
	# 1. enabled false -> everything 1.0
	var r: Object = load("res://core/reactions.gd").new()
	var e: Dictionary = r.observe({"enabled": false, "on_battery": false, "road": "open"}, 1.0)
	ok(approx(e.pace, 1.0) and approx(e.extras, 1.0) and approx(e.sound, 1.0) and e.note == "", "enabled false => all 1.0")

	# 2. starting app while plugged in is not a plug-in
	r = load("res://core/reactions.gd").new()
	e = r.observe({"on_battery": false, "road": "open"}, 1.0)
	ok(approx(e.pace, 1.0), "start plugged in is not a plug-in")

	# 3. plug-in push open road: rise 2s, hold 4s, fade 4s -> back to 1.0 at 10s
	r = load("res://core/reactions.gd").new()
	r.observe({"on_battery": true, "road": "open"}, 0.0)   # establish _had_battery
	r.observe({"on_battery": false, "road": "open"}, 0.0)  # plug-in event
	var p1: Dictionary = r.observe({"on_battery": false, "road": "open"}, 1.0)   # t=1 mid-rise
	var p2: Dictionary = r.observe({"on_battery": false, "road": "open"}, 1.0)   # t=2 full push
	var p3: Dictionary = r.observe({"on_battery": false, "road": "open"}, 4.0)   # t=6 still pushed
	var p4: Dictionary = r.observe({"on_battery": false, "road": "open"}, 2.0)   # t=8 mid-fade
	var p5: Dictionary = r.observe({"on_battery": false, "road": "open"}, 2.0)   # t=10 back to 1.0
	ok(p1.pace > 1.0 and p1.pace < 1.12, "plug-in rises mid-way: %s" % p1.pace)
	ok(approx(p2.pace, 1.12, 0.001), "plug-in reaches 1.12: %s" % p2.pace)
	ok(approx(p3.pace, 1.12, 0.001), "plug-in held at 1.12: %s" % p3.pace)
	ok(p4.pace > 1.0 and p4.pace < 1.12, "plug-in fades mid-way: %s" % p4.pace)
	ok(approx(p5.pace, 1.0, 0.01), "plug-in fades to 1.0: %s" % p5.pace)

	# 4. city cap: plug-in in city at most 1.04
	r = load("res://core/reactions.gd").new()
	r.observe({"on_battery": true, "road": "city"}, 0.0)
	r.observe({"on_battery": false, "road": "city"}, 0.0)
	e = r.observe({"on_battery": false, "road": "city"}, 2.0)
	ok(e.pace <= 1.0401, "city push capped at 1.04: %s" % e.pace)

	# 5. red light caps pace at 1.0 even during push
	r = load("res://core/reactions.gd").new()
	r.observe({"on_battery": true, "road": "open"}, 0.0)
	r.observe({"on_battery": false, "road": "open"}, 0.0)
	r.observe({"on_battery": false, "road": "open"}, 2.0)  # pace 1.12
	e = r.observe({"on_battery": false, "road": "open", "light_red": true, "light_m": 100.0}, 1.0)
	ok(e.pace <= 1.0001, "red light caps pace at 1.0 during push: %s" % e.pace)

	# 6. red light returns to 1.0 within 0.5s
	r = load("res://core/reactions.gd").new()
	r.observe({"on_battery": true, "road": "open"}, 0.0)
	r.observe({"on_battery": false, "road": "open"}, 0.0)
	r.observe({"on_battery": false, "road": "open"}, 2.0)  # pace 1.12
	var red: Dictionary = {"on_battery": false, "road": "open", "light_red": true, "light_m": 100.0}
	var reached: bool = false
	var t: float = 0.0
	while t < 1.0:
		e = r.observe(red, 0.1)
		t += 0.1
		if e.pace <= 1.001:
			reached = true
			break
	ok(reached, "red light returns to 1.0 within 0.5s, got %s at %ss" % [e.pace, t])

	# 7. unplugged calm: pace 0.94, extras 0.6 (settle)
	r = load("res://core/reactions.gd").new()
	e = _settle(r, {"on_battery": true, "battery": 1.0, "road": "open"}, 9.0)
	ok(approx(e.pace, 0.94, 0.01) and approx(e.extras, 0.6, 0.01), "unplugged calm: %s" % e)

	# 8. low battery unplugged: pace 0.88, extras 0.3 (settle)
	r = load("res://core/reactions.gd").new()
	e = _settle(r, {"on_battery": true, "battery": 0.1, "road": "open"}, 9.0)
	ok(approx(e.pace, 0.88, 0.01) and approx(e.extras, 0.3, 0.01), "low battery: %s" % e)

	# 9. thermal >= 2: extras 0.3, pace unchanged (settle)
	r = load("res://core/reactions.gd").new()
	e = _settle(r, {"on_battery": false, "thermal": 2, "road": "open"}, 9.0)
	ok(approx(e.pace, 1.0, 0.01) and approx(e.extras, 0.3, 0.01), "thermal 2: %s" % e)
	e = _settle(r, {"on_battery": false, "thermal": 3, "road": "open"}, 9.0)
	ok(approx(e.pace, 1.0, 0.01) and approx(e.extras, 0.3, 0.01), "thermal 3: %s" % e)
	r = load("res://core/reactions.gd").new()
	e = r.observe({"on_battery": false, "thermal": 1, "road": "open"}, 5.0)
	ok(approx(e.extras, 1.0, 0.01), "thermal 1 no effect: %s" % e.extras)

	# 10. load > 0.85 for 5s -> extras 0.5; then < 0.6 for 10s -> back to 1.0
	r = load("res://core/reactions.gd").new()
	var e2: Dictionary = {}
	for i in range(600):  # 10s at 60fps
		e2 = r.observe({"on_battery": false, "load": 0.9, "road": "open"}, 1/60.0)
	ok(e2.extras <= 0.51, "high load drives extras to 0.5: %s" % e2.extras)
	for i in range(900):  # 15s low load
		e2 = r.observe({"on_battery": false, "load": 0.5, "road": "open"}, 1/60.0)
	ok(e2.extras >= 0.99, "low load restores extras to 1.0: %s" % e2.extras)

	# 11. quiet: extras 0.2, sound 0.35, no push (settle)
	r = load("res://core/reactions.gd").new()
	r.observe({"on_battery": true, "road": "open"}, 0.0)
	r.observe({"on_battery": false, "road": "open"}, 0.0)  # plug-in
	e = _settle(r, {"on_battery": false, "road": "open", "quiet": true}, 9.0)
	ok(e.pace <= 1.001, "quiet cancels push: %s" % e.pace)
	ok(approx(e.extras, 0.2, 0.01) and approx(e.sound, 0.35, 0.01), "quiet extras/sound: %s" % e)

	# 12. music changes pace by at most 0.02
	r = load("res://core/reactions.gd").new()
	e = r.observe({"on_battery": false, "road": "open", "music": 1.0}, 1.0)
	ok(e.pace <= 1.0201 and e.pace > 1.0, "music nudges up <= 0.02: %s" % e.pace)
	r = load("res://core/reactions.gd").new()
	e = r.observe({"on_battery": false, "road": "open", "music": 0.5}, 1.0)
	ok(approx(e.pace, 1.01, 0.01), "music 0.5 nudges 0.01: %s" % e.pace)

	# 13. smooth rate: first push frame moves <= 0.12/s
	r = load("res://core/reactions.gd").new()
	r.observe({"on_battery": true, "road": "open"}, 0.0)
	r.observe({"on_battery": false, "road": "open"}, 0.0)  # plug-in event
	e = r.observe({"on_battery": false, "road": "open"}, 1.0)  # first push frame, dt=1
	ok(e.pace <= 1.0 + 0.12 + 0.001, "first frame move <= 0.12/s: %s" % e.pace)

	var loud: RefCounted = (load("res://core/reactions.gd") as GDScript).new(); var top := 0.0
	for k in 600: top = maxf(top, float(loud.observe({"music": 1.0, "light_red": true, "light_m": 80.0, "road": "open"}, 1.0 / 60.0).pace))
	ok(top <= 1.0, "music never adds speed at a red light")
	print("%d checks, %d failed" % [n, bad]); quit(1 if bad else 0)
