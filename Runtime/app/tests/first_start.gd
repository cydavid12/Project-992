extends SceneTree
## First start: the still, crash counting, Focus, memory pressure, login after an update. No picture of the city.
## godot --headless --path . -s tests/first_start.gd
var bad := 0; var n := 0
func ok(c: bool, what: String) -> void:
	n += 1
	if not c: bad += 1; print("FAIL ", what)
func _init() -> void: _run.call_deferred()

func _run() -> void:
	var W: GDScript = load("res://core/wallpaper.gd")
	_still(W); _wait(W); _selftest(); _boot(W); _power(W); _plate(W)
	print("P992 first start: %d checks, %d failed" % [n, bad]); quit(1 if bad else 0)

func _still(_W: GDScript) -> void:
	var P: GDScript = load("res://core/first_picture.gd"); var im: Image = P.dusk(64, 40)
	ok(im.get_width() == 64 and im.get_pixel(3, 0).b > im.get_pixel(3, 0).r and im.get_pixel(3, 39).r > im.get_pixel(3, 39).b, "dusk: cool above, warm below")
	var darkest := 1.0
	for y in 40: darkest = minf(darkest, im.get_pixel(9, y).get_luminance())
	ok(darkest > 0.04, "never black")
	var f := "user://last_test.jpg"; DirAccess.remove_absolute(f); var now := fposmod(Time.get_unix_time_from_system() + Time.get_time_zone_from_system().bias * 60.0, 86400.0)
	ok(P.last(now, f) == null, "no kept picture")
	var big := Image.create(2940, 1912, false, Image.FORMAT_RGBA8); big.fill(Color(0.2, 0.5, 0.7)); ok(P.keep(big, f), "kept")
	var got: Image = P.last(now, f); ok(got != null and got.get_width() == 1920 and absf(got.get_pixel(900, 500).g - 0.5) < 0.03, "read again, at most 1920 wide")
	ok(P.last(fposmod(now + 7200.0, 86400.0), f) == null and P.last(fposmod(now - 60.0, 86400.0), f) != null, "only near the same hour")
	var w := FileAccess.open(f, FileAccess.WRITE); w.store_string("not a picture"); w.close(); ok(P.last(now, f) == null, "a damaged one is left alone"); DirAccess.remove_absolute(f)
	ok(P.trouble("/private/var/folders/x/AppTranslocation/1/d/Project 992.app/Contents/MacOS/Project 992") != "" and P.trouble("/Volumes/Project 992/Project 992.app/x") != "" and P.trouble("/Applications/Project 992.app/Contents/MacOS/Project 992") == "", "must be moved to Applications first")

## The wait for the first picture: the Mac's fault of 25 December (window at alpha 0, never drawn, waited for ever) must not come back.
func _wait(W: GDScript) -> void:
	var source := FileAccess.get_file_as_string("res://core/wallpaper.gd") + FileAccess.get_file_as_string("res://core/first_picture.gd")
	var see := RegEx.create_from_string("WINDOW_ALPHA, [^\n]*, (\\d+)\\)"); var sets := see.search_all(source)
	ok(sets.size() == 1 and sets[0].get_string(1) == "100", "nothing makes the window see-through")
	ok(W.app_change(5, 5, false) == "same" and W.app_change(5, 0, false) == "gone" and W.app_change(5, 9, false) == "wait" and W.app_change(5, 9, true) == "new", "a replaced or deleted app is noticed, after a minute's grace")

func _selftest() -> void:
	var T: GDScript = load("res://core/selftest.gd")
	var good := {"helper": true, "revealed": true, "why": "", "alpha": 1.0, "shown": 1.0, "level_off": 0.0, "mac": true, "missing": [], "tiles": 9, "moved_m": 300.0, "fps": 29.0}
	ok(T.verdict(good) == "", "a good start")
	for q: Array in [["helper", false], ["revealed", false], ["alpha", 0.0], ["shown", 0.0], ["level_off", 5.0], ["missing", ["world"]], ["tiles", 0], ["moved_m", 0.0], ["fps", 0.0]]:
		var r := good.duplicate(); r[q[0]] = q[1]; ok(T.verdict(r) != "", "self test notices: " + str(q[0]))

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
	ok(W.pressure_rank(1) == 0 and W.pressure_rank(2) == 1 and W.pressure_rank(4) == 3 and W.pressure_rank(-1) == -1 and W.pressure_rank(5) == -1, "1 normal, 2 warning, 4 critical, others unknown")
	ok(W.pressure_mode(run, 1) == run and W.pressure_mode(reduced, 1) == reduced and W.pressure_mode(run, 3) == paused, "a warning leaves the picture alone, critical pauses")
	ok(W.pressure_mode(run, 0) == run and W.pressure_mode(paused, 1) == paused, "healthy or already paused: leave it")
	ok(W.focus_quiet(1.0) and not W.focus_quiet(0.0) and not W.focus_quiet(-1.0), "Focus is quiet only when the helper says it is on")

func _plate(W: GDScript) -> void:
	ok(W.plate_alpha(false, 0.0) == 1.0 and W.plate_alpha(true, 1.0) == 1.0 and W.plate_alpha(true, 0.0) == 0.0, "still stays up through the compile, then follows the intro")
	var sim := GDScript.new(); sim.source_code = "extends RefCounted\nvar v := PackedFloat32Array([20.0, 9.0])\nvar a := PackedFloat32Array([1.0, 1.0])\nvar swing := 1.0\nvar push := 1.0\n"; sim.reload()
	var core := GDScript.new(); core.source_code = "extends RefCounted\nvar sim: RefCounted\n"; core.reload()
	var dir := GDScript.new(); dir.source_code = "extends Node\nvar core: RefCounted\n"; dir.reload()
	var fake := GDScript.new(); fake.source_code = "extends Node3D\nvar intro := {}\nvar covered := false\nvar still: RefCounted\nvar venue: Node3D\nvar director: Node\n"; fake.reload()
	var m: Node3D = fake.new(); m.director = dir.new(); m.director.core = core.new(); m.director.core.sim = sim.new()
	var w: Node = W.new(); w.main = m; w.desktop = true; w._show_t = 0.0
	var plate: RefCounted = load("res://core/first_picture.gd").new(); m.still = plate; w._dress()
	ok(plate.alpha == 1.0, "the still covers the compile")
	w.revealed = true; w._show_t = 3.4; w._dress(); ok(plate.alpha > 0.0 and plate.alpha < 1.0, "it fades with the intro's black")
	w._show_t = 7.0; w._dress(); ok(m.still == null, "the still goes when the picture has opened")
	w.free(); m.director.free(); m.free()
