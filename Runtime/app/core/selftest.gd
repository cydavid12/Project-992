extends Node
## --selftest=<file.json> [--seconds=60]: starts as the real wallpaper, runs, writes what it saw and a picture beside it, quits. Used by
## tools/make_app_mac.sh. Exit code 0: good, 3: the file's "stop" says why not. It leaves login item, crash count and lock alone.
## When other windows cover the desktop macOS draws nothing behind them, so the window comes to the front for the test and goes back.
var main: Node3D
var wall: Node
var front := false
var _born := Time.get_ticks_msec()
var _was := {}
var _alpha := 1.0
var _busy := false

func _ready() -> void: process_mode = Node.PROCESS_MODE_ALWAYS
func _age() -> float: return (Time.get_ticks_msec() - _born) / 1000.0
func _window() -> int: return Mac.window_handle(get_window().get_window_id())

func _process(_d: float) -> void:
	if _busy: return
	_alpha = minf(_alpha, Mac.ask(Mac.WINDOW_ALPHA_NOW, _window()) if Mac.present() else 0.0)
	if not front and _was.is_empty() and _age() > 5.0 and wall.why.contains("covered"): front = true; Mac.ask(Mac.WINDOW_FRONT, _window())
	if _was.is_empty() and wall.revealed:
		var e: Dictionary = main.director.ego(); _was = {"at": _age(), "frames": Engine.get_frames_drawn(), "x": e.x, "z": e.z, "drive": main.elapsed}
	if _was.is_empty():
		if _age() > main.opt.num("patience", 240.0): _finish()
	elif _age() - float(_was.at) > main.opt.num("seconds", 60.0): _finish()

## The reason to stop, or "". Pure, tested by tests/first_start.gd.
static func verdict(r: Dictionary) -> String:
	if not r.helper: return "the desktop helper was not loaded"
	if not r.revealed: return "no picture came: " + (r.why if r.why != "" else "the graphics chip was still preparing")
	if r.alpha != 1.0: return "the window was see-through (alpha %s)" % r.alpha
	if r.shown == 0.0: return "the window was not on the screen"
	if r.level_off != 0.0 and r.mac: return "the window is not at the height of the desktop (off by %s)" % r.level_off
	if not (r.missing as Array).is_empty(): return "parts are missing: " + ", ".join(r.missing)
	if r.tiles < 1: return "no city was loaded"
	if r.moved_m < 5.0: return "the car did not drive"
	if r.fps < 1.0: return "the picture stood still"
	return ""

func _finish() -> void:
	_busy = true; front = false; Mac.ask(Mac.DESKTOP_WINDOW, _window(), 0)
	var out: String = main.opt.text("selftest"); var there := not _was.is_empty(); var e: Dictionary = main.director.ego()
	var secs := maxf(_age() - float(_was.at), 0.001) if there else 0.0
	var r := {"mac": OS.get_name() == "macOS", "helper": Mac.present(), "revealed": wall.revealed, "shaders_ready": wall.settled, "why": wall.why, "opened_after_s": snappedf(_was.get("at", -1.0), 0.1),
		"alpha": _alpha, "shown": Mac.ask(Mac.WINDOW_SHOWN, _window()), "level_off": Mac.ask(Mac.WINDOW_LEVEL_OFF, _window()), "window": [get_window().size.x, get_window().size.y],
		"fps": snappedf((Engine.get_frames_drawn() - int(_was.frames)) / secs, 0.1) if there else 0.0, "gpu_ms": snappedf(main.gpu_ms(), 0.1), "preset": main.preset_name, "scale": snappedf(get_viewport().scaling_3d_scale, 0.01),
		"moved_m": snappedf(Vector2(e.x - _was.x, e.z - _was.z).length(), 0.1) if there else 0.0, "drove_s": snappedf(main.elapsed - float(_was.drive), 0.1) if there else 0.0,
		"tiles": main.tiles.loaded.size(), "missing": Array(main.standins), "skyline": main.skyline != null, "plants": main.nature != null, "venue": main.venue != null,
		"app_mb": roundi(Mac.ask(Mac.FOOTPRINT_MB)), "gpu": RenderingServer.get_video_adapter_name(), "version": wall.app_version()}
	if r.mac and main.slug == "miami":
		for k: String in ["skyline", "plants", "venue"]: if not r[k]: r.missing.append(k)
	r.stop = verdict(r)
	if DisplayServer.get_name() != "headless" and wall.revealed: get_viewport().get_texture().get_image().save_jpg(out.get_basename() + ".jpg", 0.92)
	var f := FileAccess.open(out, FileAccess.WRITE)
	if f: f.store_string(JSON.stringify(r, "  ")); f.close()
	print("P992 selftest ", "ok" if r.stop == "" else "STOP " + r.stop)
	get_tree().quit(0 if r.stop == "" else 3)
