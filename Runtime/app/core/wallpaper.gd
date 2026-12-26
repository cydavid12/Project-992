extends Node
## Desktop behaviour: one window per display behind the icons, pause rules, sleep and wake, rotation of places, the start show.
## The scene is drawn once, on the first display; the others show the same picture. Without the native helper (Linux, or a helper that
## fails to load) the app stays an ordinary window. There is no menu: everything is automatic, and core/panel.gd has the few controls.
const PanelWindow := preload("res://core/panel.gd")
const Reactions := preload("res://core/reactions.gd")
const StartShow := preload("res://core/start_show.gd")
const DIR := "user://"
var main: Node3D
var settings := Settings.new()
var mode := PowerPolicy.Mode.RUN
var why := ""
var _copies: Array[Window] = []
var _panel: PanelWindow
var _reactions := Reactions.new()
var _show := StartShow.new()
var _show_t := -1.0      # seconds into the start show; below 0: none
var _waking := false
var _cover: CanvasLayer
var _quiet := 1.0        # sound level the reactions ask for
var _engine := 1.0       # the engine is silent until the start show lets it catch
var _own := false        # this copy holds the lock
var _saved := 0.0
var _wall := 0.0
var _mono := 0
var _hidden_for := 0.0
var desktop := false
var revealed := false
var settled := false
var revealed_once := false

func _ready() -> void:
	if main.venue: main.venue.settings = settings
	process_mode = Node.PROCESS_MODE_ALWAYS
	desktop = Mac.present() and (OS.get_name() == "macOS" or main.opt.has("fake-mac")) and not main.opt.has("window")
	if desktop:
		Mac.ask(Mac.ACCESSORY)
		var w := get_window(); w.borderless = true; w.unfocusable = true; w.title = "Project 992"
		Mac.ask(Mac.ACTIVITY_BEGIN)
		# The user's own picture stays visible until the first frames are ready.
		Mac.ask(Mac.WINDOW_ALPHA, Mac.window_handle(w.get_window_id()), 0); _reveal()
		if first_login(settings.values, Mac.ask): _all_automatic()
	elif OS.get_name() == "macOS" and not Mac.present(): push_warning("desktop helper missing: running as an ordinary window")
	get_tree().auto_accept_quit = false
	_wall = Time.get_unix_time_from_system(); _mono = Time.get_ticks_msec()
	_panel = PanelWindow.new(); _panel.settings = settings; _panel.choose = _choose; _panel.quit_app = _quit; add_child(_panel)
	_panel.visibility_changed.connect(_draw_for_panel)
	if not main.opt.has("lab"):
		_own = PanelWindow.beat(DIR, _wall)
		if not _own: get_tree().quit()      # another copy took over while this one was loading
	_displays(); _follow_clock(); _signals()
	if desktop and not settings.values.paused: _start_show(false)

## Login item: switched on at the very first start only, never again, so that turning it off in System Settings holds.
static func first_login(values: Dictionary, ask: Callable) -> bool:
	if values.login_asked: return false
	if ask.call(Mac.LOGIN_STATUS) != 1.0: ask.call(Mac.LOGIN_ON)
	values.login_asked = true; return true

## The same first start: what an earlier menu may have fixed goes back to automatic, for nothing can change it now.
func _all_automatic() -> void:
	if not main.opt.has("world"): settings.values.place = "auto"
	settings.values.preset = "auto"; settings.values.all_displays = true; settings.values.pause_on_battery = false
	if not main.opt.has("preset"): main.set_quality("auto")
	settings.save()

static func muted(audio: bool, paused: bool) -> bool: return paused or not audio

func _reveal() -> void:
	# First launch: Metal compiles the shaders now (they cannot be prepared on Linux). Wait until five frames in a row need nothing new.
	var calm := 0; var seen := -1; var began := Time.get_ticks_msec()
	while calm < 5 and Time.get_ticks_msec() - began < 30000:
		await RenderingServer.frame_post_draw
		if main.ending: continue
		var c := 0
		for k: int in [RenderingServer.RENDERING_INFO_PIPELINE_COMPILATIONS_MESH, RenderingServer.RENDERING_INFO_PIPELINE_COMPILATIONS_SURFACE, RenderingServer.RENDERING_INFO_PIPELINE_COMPILATIONS_DRAW, RenderingServer.RENDERING_INFO_PIPELINE_COMPILATIONS_SPECIALIZATION]:
			c += RenderingServer.get_rendering_info(k)
		calm = calm + 1 if c == seen else 0; seen = c
	revealed = true; settled = calm >= 5
	Mac.ask(Mac.WINDOW_ALPHA, Mac.window_handle(get_window().get_window_id()), 100)

func _notification(what: int) -> void:
	if what == NOTIFICATION_WM_CLOSE_REQUEST: _quit()

func _process(delta: float) -> void:
	_play(delta)
	# Real time, not the frame's delta: Godot shortens delta when frames are slow.
	if Time.get_ticks_msec() - _mono < 1000: return
	# A jump between the wall clock and the running clock means sleep or a changed clock: cut to the present instead of racing to it.
	var wall := Time.get_unix_time_from_system(); var mono := Time.get_ticks_msec()
	var gap := absf((wall - _wall) - (mono - _mono) / 1000.0); var stall := (mono - _mono) / 1000.0
	_wall = wall; _mono = mono
	if gap > 5.0 or stall > 20.0:      # after a long sleep: straight to the right place
		main.resume_after_gap(); revealed_once = gap < 120.0 and stall < 120.0
		if revealed: _start_show(true)
	_hidden_for += stall
	if _own:
		if not PanelWindow.beat(DIR, wall): _quit(); return
		if PanelWindow.take_open(DIR) or Mac.ask(Mac.REOPENED) > 0.0: _panel.open(); _draw_for_panel()       # a second copy, or the running app opened again
	_displays(); _signals(minf(stall, 1.5)); _follow_clock()
	_saved += stall
	if _saved > 60.0: _saved = 0.0; save()

func _displays() -> void:
	if not desktop: return
	var n := (int(main.opt.num("fake-displays")) if main.opt.has("fake-displays") else DisplayServer.get_screen_count()) if settings.values.all_displays and revealed else 1
	while _copies.size() > n - 1: (_copies.pop_back() as Window).queue_free()
	while _copies.size() < n - 1:
		var w := Window.new(); w.visible = false; w.borderless = true; w.unfocusable = true; w.force_native = true; w.title = "Project 992"; w.disable_3d = true
		var r := TextureRect.new(); r.texture = get_viewport().get_texture(); r.set_anchors_preset(Control.PRESET_FULL_RECT)
		r.expand_mode = TextureRect.EXPAND_IGNORE_SIZE; r.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
		w.add_child(r); add_child(w); w.show(); _copies.append(w)
	Mac.ask(Mac.DESKTOP_WINDOW, Mac.window_handle(get_window().get_window_id()), 0)
	for i in _copies.size(): Mac.ask(Mac.DESKTOP_WINDOW, Mac.window_handle(_copies[i].get_window_id()), i + 1)

func _visible() -> bool:
	if not desktop: return true
	var windows: Array = [get_window()] + _copies
	for w: Window in windows:
		if Mac.ask(Mac.WINDOW_VISIBLE, Mac.window_handle(w.get_window_id())) != 0.0: return true
	return false

func _signals(delta := 0.0) -> void:
	if _visible(): _hidden_for = 0.0
	var d := PowerPolicy.decide({"visible": _hidden_for < 2.0, "asleep": Mac.ask(Mac.DISPLAY_ASLEEP) == 1.0, "locked": Mac.ask(Mac.SCREEN_LOCKED) == 1.0,
		"user_paused": settings.values.paused, "on_battery": Mac.ask(Mac.ON_BATTERY) == 1.0, "low_power": Mac.ask(Mac.LOW_POWER) == 1.0,
		"thermal": int(maxf(0.0, Mac.ask(Mac.THERMAL))), "pause_on_battery": settings.values.pause_on_battery})
	if d.mode != mode:
		var was := mode; mode = d.mode
		main.set_running(mode != PowerPolicy.Mode.PAUSED)
		Mac.ask(Mac.ACTIVITY_END if mode == PowerPolicy.Mode.PAUSED else Mac.ACTIVITY_BEGIN)
		if not main.opt.has("sound"): AudioServer.set_bus_mute(0, muted(settings.values.audio, mode == PowerPolicy.Mode.PAUSED))
		if mode == PowerPolicy.Mode.PAUSED: save(); _end_show(); _draw_for_panel()
		elif was == PowerPolicy.Mode.PAUSED and why.contains("display off") and revealed: _start_show(true)
		if was == PowerPolicy.Mode.REDUCED or mode == PowerPolicy.Mode.REDUCED: _apply_preset()
	why = d.why
	if delta > 0.0: _react(delta)

## Pause stops all drawing; the panel still has to be drawn while it is open.
func _draw_for_panel() -> void:
	if mode != PowerPolicy.Mode.PAUSED or not _panel: return
	RenderingServer.render_loop_enabled = _panel.visible; Engine.max_fps = 30 if _panel.visible else 4

## How the drive answers to the Mac (core/reactions.gd). Pace goes to the director's own choice of speed (it counts half there), sound to the
## venue's buses. "extras" has no place to go yet; the Mac gives no battery level, Focus, music or light, so those keep their neutral values.
func _react(delta: float) -> void:
	var core: Object = main.director.get("core")
	var r := _reactions.observe({"on_battery": Mac.ask(Mac.ON_BATTERY) == 1.0, "thermal": int(maxf(0.0, Mac.ask(Mac.THERMAL))),
		"load": maxf(0.0, Mac.ask(Mac.GPU_PERCENT)) / 100.0, "road": "city" if main.director.ego().get("stretch", "") == "city" else "open"}, delta)
	if core: core.speed_choice = clampf(2.0 * r.pace - 1.0, 0.5, 1.25)
	_quiet = r.sound; _mix()

func _sound() -> Node: return main.venue.part("sound") if main.venue else null

func _mix() -> void:
	var s := _sound()
	if not s: return
	var level: Dictionary = (s.get_script() as Script).get_script_constant_map().get("LEVEL", {})
	for b: String in level:
		var i := AudioServer.get_bus_index("venue_" + b)
		if i >= 0: AudioServer.set_bus_volume_db(i, level[b] + linear_to_db(maxf(0.001, _quiet * (_engine if b == "engine" else 1.0))))

# ---- start show (core/start_show.gd) ------------------------------------------------------------------------------------------
## At the first reveal: black cover, tail and head lamps, engine start, car held. After sleep (wake): the tail lamps dip once.
## Its body shake and reduced motion have no hook here.
func _start_show(wake: bool) -> void:
	if not desktop or (_show_t >= 0.0 and not _waking): return
	_waking = wake; _show_t = 0.0
	if not wake:
		_cover = CanvasLayer.new(); _cover.layer = 100; add_child(_cover)
		var c := ColorRect.new(); c.color = Color.BLACK; c.mouse_filter = Control.MOUSE_FILTER_IGNORE; _cover.add_child(c); c.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
		var s := _sound()
		if s: s.set("_started", true)      # the show plays the engine start itself, at its own moment
	_dress()

## The show's clock runs only while the drive is seen.
func _play(delta: float) -> void:
	if _show_t < 0.0 or not revealed or not main.is_processing(): return
	var was := _show_t; _show_t += minf(delta, 0.1)
	if not _waking and was < StartShow.CRANK_START and _show_t >= StartShow.CRANK_START and _sound(): _sound().once("engine_startup", 0.55)
	_dress()

func _dress() -> void:
	var q: Dictionary = _show.wake(_show_t) if _waking else _show.at(_show_t)
	if q.done: _end_show(); return
	main.intro = {"hold": q.hold, "lamps": {"running": q.tail} if _waking else {"running": q.tail, "head": q.headlamps}}
	if _cover: (_cover.get_child(0) as ColorRect).color.a = q.black
	_engine = q.engine; _mix()
	var core: Object = main.director.get("core")
	if q.hold and core: core.sim.v[0] = 0.0; core.sim.a[0] = 0.0; core.sim.swing = 0.0; core.sim.push = 0.0      # it pulls away gently afterwards

func _end_show() -> void:
	if _show_t < 0.0: return
	_show_t = -1.0; main.intro = {}; _engine = 1.0; _mix()
	if _cover: _cover.queue_free(); _cover = null

func _apply_preset() -> void:
	main.set_quality("battery" if mode == PowerPolicy.Mode.REDUCED else settings.values.preset)

func _follow_clock() -> void:
	var want: String = settings.values.place
	if want == "auto": want = Places.scheduled(main._clock().second_of_day, WorldSource.installed(main.opt.text("world-root")))
	if want == "trip" and main.venue: want = main.venue.plan.get("place", main.slug)
	var awake := revealed_once; revealed_once = true
	if want == main.slug: return
	if awake and main.venue and main.venue.brings(want): return     # a tunnel leads there
	settings.state[main.slug] = main.director.save_state()
	main.change_world(want, settings.state.get(want, {}))

func save() -> void:
	settings.state[main.slug] = main.director.save_state(); settings.save()
func _quit() -> void:
	save()
	if _own: PanelWindow.release(DIR)
	get_tree().quit()
func _exit_tree() -> void:
	if _own: PanelWindow.release(DIR)

func _choose(k: String, v: Variant) -> void:
	settings.values[k] = v; save()
	if k == "audio" and not main.opt.has("sound"): AudioServer.set_bus_mute(0, muted(v, mode == PowerPolicy.Mode.PAUSED))
	if k == "paused": _signals()
