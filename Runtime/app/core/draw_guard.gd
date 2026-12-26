extends Node
## One step of the drive for one picture that is SHOWN. macOS draws no window that is covered, while the engine keeps calling _process (up to 145 times a second).
## If a step frees something, the engine then draws unseen pictures at full cost (rendering_device.cpp, frames_pending_resources_for_processing). If none does, it ends no
## frame at all, and every step's sea, sky, people and plants join ONE frame, sent as one command buffer when 128 MB of uploads are full (_flush_and_stall_for_all_frames).
## So: no picture shown since the last step, no further step. The wallpaper's own rules and the panel run on (PROCESS_MODE_ALWAYS).
## Off: P992_NO_DRAW_GUARD=1. Headless runs never draw and are left alone.
const SAY_S := 2.0
const GIVE_UP_S := 120.0         # pictures and measurements end with an error instead of waiting for ever
var main: Node
var held := 0                    # steps not made, for tests
var on := DisplayServer.get_name() != "headless" and not OS.has_environment("P992_NO_DRAW_GUARD")
var tree: SceneTree
var _drawn := -1
var _since := 0
var _said := false

func _init() -> void: process_mode = Node.PROCESS_MODE_ALWAYS; process_priority = -10000; name = "DrawGuard"

func _process(_d: float) -> void:
	if on: look(Engine.get_frames_drawn(), Time.get_ticks_msec(), can_show())

static func can_show() -> bool:
	return RenderingServer.render_loop_enabled and Array(DisplayServer.get_window_list()).any(func(w: int) -> bool: return DisplayServer.window_can_draw(w))

func look(drawn: int, now_ms: int, shown := true) -> void:
	if tree == null: tree = get_tree()
	if shown and drawn != _drawn:
		if _said: print("P992 drawing again after %.0f s without a picture" % ((now_ms - _since) / 1000.0))
		_drawn = drawn; _since = now_ms; _said = false
		if tree.paused: tree.paused = false
		return
	held += 1
	if not tree.paused: tree.paused = true
	var quiet := (now_ms - _since) / 1000.0
	if not _said and quiet > SAY_S: _said = true; print("P992 no picture is being drawn (window covered, display off or paused): the drive is held, nothing is sent to the graphics chip")
	if main and quiet > GIVE_UP_S and (main.opt.has("profile") or main.opt.has("shot") or main.opt.has("bench")):
		printerr("P992 ERROR no picture drawn for %d s: the window is covered or the display is off. Stopped; what was measured before is written." % int(quiet)); on = false; tree.quit(3)
