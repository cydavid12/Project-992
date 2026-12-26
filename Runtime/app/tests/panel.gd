extends SceneTree
## Second opening, lock, defaults, sound rule, login once, the window's controls and the start show's hold. No picture:
## godot --headless --path . -s tests/panel.gd
var bad := 0; var n := 0
func ok(c: bool, what: String) -> void:
	n += 1
	if not c: bad += 1; print("FAIL ", what)
func _init() -> void: _run.call_deferred()

func _run() -> void:
	_lock(); _settings(); _login(); _window(); _start_show()
	await process_frame
	print("P992 panel: %d checks, %d failed" % [n, bad]); quit(1 if bad else 0)

func _lock() -> void:
	var P: GDScript = load("res://core/panel.gd"); var d := "user://panel_test"; DirAccess.make_dir_recursive_absolute(d)
	for f in DirAccess.get_files_at(d): DirAccess.remove_absolute(d.path_join(f))
	ok(P.holder(d, 100.0) == 0 and not P.take_open(d), "no lock, no request")
	ok(P.claim(d, 100.0, 1) and P.holder(d, 100.0) == 1, "first copy takes the lock")
	ok(not P.claim(d, 101.0, 2) and P.holder(d, 101.0) == 1, "second copy gives way and leaves the lock")
	ok(P.take_open(d) and not P.take_open(d), "the request is seen once")
	ok(P.beat(d, 109.0, 1) and not P.claim(d, 118.9, 2), "a beat keeps the lock")
	ok(P.claim(d, 119.1, 2) and P.holder(d, 119.1) == 2, "no beat for 10 s: a normal start")
	ok(not FileAccess.file_exists(d.path_join("open")), "a request from before the start is dropped")
	ok(not P.beat(d, 120.0, 1), "the stalled copy gives way when it wakes")
	P.release(d, 1); ok(P.holder(d, 120.0) == 2, "only the holder releases")
	P.release(d, 2); ok(not FileAccess.file_exists(d.path_join("lock")), "released")
	P.beat(d, 500.0, 1); ok(P.claim(d, 100.0, 2), "a lock from the future (clock set back) is dead")
	var f := FileAccess.open(d.path_join("lock"), FileAccess.WRITE); f.store_string("half"); f.close()
	ok(P.claim(d, 100.0, 3), "a damaged lock is dead")

func _settings() -> void:
	DirAccess.remove_absolute(Settings.PATH); var s := Settings.new()
	ok(s.values.audio == false and s.values.login_asked == false and s.values.place == "auto" and s.values.preset == "auto", "defaults: silent, automatic")
	s.values.audio = true; s.save(); ok(Settings.new().values.audio, "sound is remembered")
	var W: GDScript = load("res://core/wallpaper.gd")
	ok(W.muted(false, false) and W.muted(true, true) and W.muted(false, true) and not W.muted(true, false), "sound only when chosen and not paused")
	DirAccess.remove_absolute(Settings.PATH)

func _login() -> void:
	var W: GDScript = load("res://core/wallpaper.gd")
	for status: float in [0.0, 1.0, 2.0, -1.0]:
		var calls := []; var ask := func(op: int) -> float: calls.append(op); return status
		var v := {"login_asked": false}
		ok(W.first_login(v, ask) and v.login_asked and (Mac.LOGIN_ON in calls) == (status != 1.0), "first start, status %s" % status)
		calls.clear(); ok(not W.first_login(v, ask) and calls.is_empty(), "never again, status %s" % status)

func _window() -> void:
	var p: Window = load("res://core/panel.gd").new(); var s := Settings.new(); var got := []; var quits := []
	p.settings = s; p.choose = func(k: String, v: Variant) -> void: s.values[k] = v; got.append(k); p.quit_app = func() -> void: quits.append(1)
	root.add_child(p)
	ok(not p.visible and p.title == "Project 992" and not p.borderless and p.size == Vector2i(300, 150), "hidden, titled, 300 x 150")
	ok(not p.sound.button_pressed and p.pause.text == "Pause", "starts silent and running")
	for c: Control in [p.sound, p.pause, p.quit]: ok(c.accessibility_name != "", "label for screen readers")
	p.open(); ok(p.visible, "opens")
	p.sound.button_pressed = true; ok(s.values.audio and got == ["audio"], "sound box")
	p.pause.pressed.emit(); ok(s.values.paused and p.pause.text == "Resume", "pause")
	p.pause.pressed.emit(); ok(not s.values.paused and p.pause.text == "Pause", "resume")
	p.quit.pressed.emit(); ok(quits.size() == 1, "quit")
	var key := InputEventKey.new(); key.keycode = KEY_ESCAPE; key.pressed = true; p.window_input.emit(key); ok(not p.visible, "Escape closes")
	p.open(); p.close_requested.emit(); ok(not p.visible, "title bar closes")
	p.queue_free()

func _start_show() -> void:
	var sim := GDScript.new(); sim.source_code = "extends RefCounted\nvar v := PackedFloat32Array([20.0, 9.0])\nvar a := PackedFloat32Array([1.0, 1.0])\nvar swing := 1.0\nvar push := 1.0\n"; sim.reload()
	var core := GDScript.new(); core.source_code = "extends RefCounted\nvar sim: RefCounted\n"; core.reload()
	var dir := GDScript.new(); dir.source_code = "extends Node\nvar core: RefCounted\n"; dir.reload()
	var fake := GDScript.new(); fake.source_code = "extends Node3D\nvar intro := {}\nvar covered := false\nvar still: RefCounted\nvar venue: Node3D\nvar director: Node\n"; fake.reload()
	var m: Node3D = fake.new(); m.director = dir.new(); m.director.core = core.new(); m.director.core.sim = sim.new(); root.add_child(m)
	var w: Node = load("res://core/wallpaper.gd").new(); w.main = m
	w._start_show(false); ok(m.intro.is_empty(), "no show in an ordinary window")
	w.desktop = true; w._start_show(false)
	var s: RefCounted = m.director.core.sim
	ok(m.intro.hold and s.v[0] == 0.0 and s.swing == 0.0 and s.v[1] == 9.0, "car held, others not")
	ok((w._cover.get_child(0) as ColorRect).color.a == 1.0 and m.intro.lamps.running == 0.0 and m.intro.lamps.head == 0.0, "black, lamps dark")
	for i in 50: w._play(0.1)
	ok(w._show_t == 0.0, "waits for the reveal")
	w.revealed = true; w._play(0.1); ok(w._show_t == 0.0, "waits while the drive is paused"); m.set_process(true)
	for i in 45: s.v[0] = 3.0; w._play(0.1)
	ok(m.intro.hold and s.v[0] == 0.0 and (w._cover.get_child(0) as ColorRect).color.a == 0.0 and m.intro.lamps.head == 1.0, "opened, lit, still held")
	w._start_show(true); ok(not w._waking, "waking does not cut the first show short")
	for i in 13: w._play(0.1)
	s.v[0] = 3.0; w._play(0.1); ok(not m.intro.hold and s.v[0] == 3.0, "released")
	for i in 20: w._play(0.1)
	ok(m.intro.is_empty() and w._cover == null and w._show_t < 0.0, "show over")
	w._start_show(true); w._play(0.6)
	for i in 5: w._play(0.1)
	ok(not m.intro.hold and not m.intro.lamps.has("head") and m.intro.lamps.running < 0.7 and w._cover == null and s.v[0] == 3.0, "wake: only the tail lamps dip")
	for i in 8: w._play(0.1)
	ok(m.intro.is_empty(), "wake over")
	w.free(); m.director.free(); m.free()
