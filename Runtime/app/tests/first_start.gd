extends SceneTree
## First start: the still, crash counting, Focus, memory pressure, login after an update. No picture of the city.
## godot --headless --path . -s tests/first_start.gd
## With -- --shots=<dir> also writes first_start_before.jpg and first_start_after.jpg (1920x1080).
var bad := 0; var n := 0
func ok(c: bool, what: String) -> void:
	n += 1
	if not c: bad += 1; print("FAIL ", what)
func _init() -> void: _run.call_deferred()

func _run() -> void:
	var W: GDScript = load("res://core/wallpaper.gd")
	_still(W); _boot(W); _power(W); _plate(W); _shots(W)
	print("P992 first start: %d checks, %d failed" % [n, bad]); quit(1 if bad else 0)

func _still(W: GDScript) -> void:
	var img: Image = W.calm_image(32, 18)
	ok(img.get_width() == 32 and img.get_height() == 18, "small still")
	var dark := 0; var sum := 0.0; var worst := 0.0
	for y in 18:
		for x in 32:
			var c: Color = img.get_pixel(x, y)
			var raw: Color = W._calm_px(float(x) / 31.0, float(y) / 17.0)
			worst = maxf(worst, maxf(absf(c.r - clampf(raw.r, 0.0, 1.0)), maxf(absf(c.g - clampf(raw.g, 0.0, 1.0)), absf(c.b - clampf(raw.b, 0.0, 1.0)))))
			if c.r < 0.03 and c.g < 0.03 and c.b < 0.03: dark += 1
			sum += c.get_luminance()
	ok(dark == 0, "no black pixel")
	ok(sum / (32.0 * 18.0) > 0.22, "a picture, not a black frame")
	ok(worst < 2.0 / 255.0, "pixels match the formula")
	var sky: Color = img.get_pixel(16, 0); var road: Color = img.get_pixel(16, 16)
	ok(sky.b > sky.r and road.get_luminance() < sky.get_luminance(), "cool sky, darker road")
	var wide: Image = W.calm_image(320, 180)
	ok(wide.get_width() == 320 and wide.get_height() == 180 and wide.get_pixel(160, 20).get_luminance() > 0.2, "filtered up, still a sky")

func _boot(W: GDScript) -> void:
	var d := "user://first_start"; DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path(d))
	for f in DirAccess.get_files_at(d): DirAccess.remove_absolute(d.path_join(f))
	ok(W.boot_read(d).crashes == 0 and not W.boot_read(d).open, "missing boot file is a fresh start")
	var f := FileAccess.open(d.path_join("boot.txt"), FileAccess.WRITE); f.store_string("nope\n"); f.close()
	ok(W.boot_read(d).crashes == 0 and W.boot_read(d).version == "", "a damaged boot file is a fresh start")
	W.boot_write(d, 0, false, "0.1.0")
	var b: Dictionary = W.boot_begin(d, "0.2.0")
	ok(b.version_changed and b.crashes == 0 and not b.safe, "a new version is noticed, and is not a crash")
	b = W.boot_begin(d, "0.2.0"); ok(not b.version_changed and b.crashes == 1 and not b.safe, "one crash: not the safe light yet")
	b = W.boot_begin(d, "0.2.0"); ok(b.crashes == 2 and b.safe, "two crashes: safe light")
	W.boot_quit(d, "0.2.0", false); ok(W.boot_read(d).crashes == 2 and not W.boot_read(d).open, "quitting is not a third crash")
	b = W.boot_begin(d, "0.2.0"); ok(b.safe and b.crashes == 2, "safe stays until a start settles")
	W.boot_settle(d, "0.2.0"); b = W.boot_begin(d, "0.2.0"); ok(not b.safe and b.crashes == 0 and not b.version_changed, "a settled start clears the count")
	W.boot_quit(d, "0.2.0", true); ok(W.boot_read(d).crashes == 0 and not W.boot_read(d).open, "a settled quit stays clear")
	W.boot_write(d, 0, false, ""); b = W.boot_begin(d, "0.1.0"); ok(not b.version_changed, "an empty old version is not an update")
	ok(not W.safe_light(false, false, false) and W.safe_light(true, false, false) and W.safe_light(false, true, false), "safe from crashes or --safe")
	ok(not W.safe_light(true, true, true), "--no-safe wins")
	for status: float in [0.0, 1.0, 2.0, -1.0]: ok(not W.login_after_update(true, status), "update does not touch login status %s" % status)
	ok(W.login_after_update(true, 3.0) and not W.login_after_update(false, 3.0), "update registers only when the login item is gone")

func _power(W: GDScript) -> void:
	var run := PowerPolicy.Mode.RUN; var reduced := PowerPolicy.Mode.REDUCED; var paused := PowerPolicy.Mode.PAUSED
	ok(W.pressure_rank(0) == 0 and W.pressure_rank(1) == 0, "normal, and the ambiguous 1, stay normal")
	ok(W.pressure_rank(2) == 1 and W.pressure_rank(4) == 1, "warning")
	ok(W.pressure_rank(3) == 3 and W.pressure_rank(8) == 3 and W.pressure_rank(9) == 3, "critical")
	ok(W.pressure_rank(-1) == -1 and W.pressure_rank(5) == -1, "unknown")
	ok(W.pressure_mode(run, 2) == reduced and W.pressure_mode(reduced, 2) == reduced, "warning reduces a running drive")
	ok(W.pressure_mode(run, 3) == paused and W.pressure_mode(run, 8) == paused, "critical pauses")
	ok(W.pressure_mode(run, 0) == run and W.pressure_mode(run, -1) == run and W.pressure_mode(paused, 2) == paused, "healthy, unknown, or already paused: leave it")
	ok(W.focus_quiet(1.0) and not W.focus_quiet(0.0) and not W.focus_quiet(-1.0), "Focus is quiet only when the helper says it is on")

func _plate(W: GDScript) -> void:
	ok(W.plate_alpha(false, 0.0) == 1.0 and W.plate_alpha(true, 1.0) == 1.0 and W.plate_alpha(true, 0.0) == 0.0, "still stays up through the compile, then follows the intro")
	var sim := GDScript.new(); sim.source_code = "extends RefCounted\nvar v := PackedFloat32Array([20.0, 9.0])\nvar a := PackedFloat32Array([1.0, 1.0])\nvar swing := 1.0\nvar push := 1.0\n"; sim.reload()
	var core := GDScript.new(); core.source_code = "extends RefCounted\nvar sim: RefCounted\n"; core.reload()
	var dir := GDScript.new(); dir.source_code = "extends Node\nvar core: RefCounted\n"; dir.reload()
	var fake := GDScript.new(); fake.source_code = "extends Node3D\nvar intro := {}\nvar venue: Node3D\nvar director: Node\n"; fake.reload()
	var m: Node3D = fake.new(); m.director = dir.new(); m.director.core = core.new(); m.director.core.sim = sim.new()
	var w: Node = W.new(); w.main = m; w.desktop = true; w._show_t = 0.0
	var plate := TextureRect.new(); w._plate = plate; w._dress()
	ok(plate.modulate.a == 1.0, "the still covers the compile")
	w.revealed = true; w._show_t = 4.2; w._dress()
	ok(w._plate == null and plate.modulate.a == 0.0, "the still goes when the picture opens")
	plate.free(); w.free(); m.director.free(); m.free()

func _shots(W: GDScript) -> void:
	var dir := ""
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--shots="): dir = a.trim_prefix("--shots=")
	if dir == "": return
	DirAccess.make_dir_recursive_absolute(dir)
	var before := Image.create(1920, 1080, false, Image.FORMAT_RGB8); before.fill(Color.BLACK)
	ok(before.save_jpg(dir.path_join("first_start_before.jpg"), 0.85) == OK, "before jpg")
	var after: Image = W.calm_image(1920, 1080)
	ok(after.get_width() == 1920 and after.save_jpg(dir.path_join("first_start_after.jpg"), 0.85) == OK, "after jpg")
