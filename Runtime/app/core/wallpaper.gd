extends Node
## Desktop behaviour: one window per display behind the icons, pause rules, sleep and wake, rotation of places, the start show.
## The scene is drawn once, on the first display; the others show the same picture. Without the native helper (Linux, or a helper that
## fails to load) the app stays an ordinary window. There is no menu: everything is automatic, and core/panel.gd has the few controls.
## While shaders compile, a still covers the view (calm_image). A black window there looks frozen; the still is not the scene.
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
var senses := Senses.new()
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
var _plate: CanvasItem       # the still; gone once the intro has opened
var _safe := false           # two crashes in a row: stay on the light preset
var _booted_ok := false
var _boot_on := false        # set only by a real desktop start, so a test that frees the node does not write boot.txt
var _ran := 0.0
const CALM_W := 160          # the still is a smooth gradient; a wider fill only holds the black splash up

func _ready() -> void:
	if main.venue: main.venue.settings = settings
	process_mode = Node.PROCESS_MODE_ALWAYS
	desktop = Mac.present() and (OS.get_name() == "macOS" or main.opt.has("fake-mac")) and not main.opt.has("window")
	if desktop:
		var boot := boot_begin(DIR, app_version())
		_boot_on = true
		_safe = safe_light(boot.safe, main.opt.has("safe"), main.opt.has("no-safe"))
		var calm: bool = not main.opt.has("no-calm")
		Mac.ask(Mac.ACCESSORY)
		var w := get_window(); w.borderless = true; w.unfocusable = true; w.title = "Project 992"
		Mac.ask(Mac.ACTIVITY_BEGIN)
		# Alpha 0 shows the person's own desktop, but only if it works. If it does not, the clear colour is black for the whole compile.
		if calm:
			RenderingServer.set_default_clear_color(Color(0.45, 0.56, 0.68)); _raise_plate()
		Mac.ask(Mac.WINDOW_ALPHA, Mac.window_handle(w.get_window_id()), 0 if not calm else 100); _reveal()
		if first_login(settings.values, Mac.ask): _all_automatic()
		if boot.version_changed and login_after_update(true, Mac.ask(Mac.LOGIN_STATUS)): Mac.ask(Mac.LOGIN_ON) # a replaced app can lose its login item; off stays off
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
	if _safe and not main.opt.has("preset"): main.set_quality("battery"); main.governor.ceiling = 0 # do not climb back to balanced after two crashes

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

static func app_version() -> String: return str(ProjectSettings.get_setting("application/config/version", "0")).replace(" ", "")

## Focus is quiet only when the helper says it is on. -1 (no permission, or Linux) must not calm the drive by accident.
static func focus_quiet(v: float) -> bool: return v == 1.0

## Kernel level -> 0 normal, 1 warning, 3 critical, -1 unknown.
## Current xnu documents 0..3. Older headers used bits 1, 2, 4, 8. 1 is warning in one and normal in the other, so it stays normal:
## a healthy Mac must not drop quality.
static func pressure_rank(level: int) -> int:
	if level == 0 or level == 1: return 0
	if level == 2 or level == 4: return 1
	if level == 3 or level >= 8: return 3
	return -1

static func pressure_mode(mode: int, level: int) -> int:
	var r := pressure_rank(level)
	if r >= 3: return PowerPolicy.Mode.PAUSED
	if r == 1 and mode == PowerPolicy.Mode.RUN: return PowerPolicy.Mode.REDUCED
	return mode

## After an update, register again only when the login item is gone (status 3). 0 means the person turned it off.
static func login_after_update(changed: bool, status: float) -> bool: return changed and status == 3.0

## --no-safe wins. --safe is the light preset even when the last start finished.
static func safe_light(from_boot: bool, forced: bool, off: bool) -> bool: return (from_boot or forced) and not off

## Opaque while shaders compile. Once the picture is up, the intro's black is the still's alpha, so they open together.
static func plate_alpha(shown: bool, black: float) -> float: return 1.0 if not shown else black

static func boot_read(dir: String) -> Dictionary:
	var path := dir.path_join("boot.txt")
	if not FileAccess.file_exists(path): return {"crashes": 0, "open": false, "version": ""}
	var s := FileAccess.get_file_as_string(path).strip_edges().split(" ")
	if s.size() < 2 or not s[0].is_valid_int(): return {"crashes": 0, "open": false, "version": ""}
	return {"crashes": maxi(int(s[0]), 0), "open": s[1] == "open", "version": s[2] if s.size() > 2 else ""}

static func boot_write(dir: String, crashes: int, open: bool, version: String) -> void:
	var path := dir.path_join("boot.txt"); var f := FileAccess.open(path + ".new", FileAccess.WRITE)
	if f == null: return # a disk that cannot be written must not trap the next start in safe mode
	f.store_string("%d %s %s\n" % [maxi(crashes, 0), "open" if open else "ok", version]); f.close()
	DirAccess.remove_absolute(path); DirAccess.rename_absolute(path + ".new", path)

## An "open" file means the last start never finished. Two of those in a row: safe light. A clean finish clears the count.
static func boot_begin(dir: String, version: String) -> Dictionary:
	var b := boot_read(dir); var n := int(b.crashes) + (1 if b.open else 0)
	boot_write(dir, n, true, version)
	return {"crashes": n, "safe": n >= 2, "version_changed": str(b.version) != "" and str(b.version) != version}

static func boot_settle(dir: String, version: String) -> void: boot_write(dir, 0, false, version)

static func boot_quit(dir: String, version: String, settled: bool) -> void:
	if settled: boot_settle(dir, version); return
	var b := boot_read(dir); boot_write(dir, int(b.crashes), false, version) # closing the file is not another crash

static func _sm(t: float) -> float:
	t = clampf(t, 0.0, 1.0); return t * t * (3.0 - 2.0 * t)

## One pixel of the still. Broad colour only, blended with smoothstep: a hard horizon reads as a cut-out, and this has to scale up cleanly.
static func _calm_px(u: float, v: float) -> Color:
	var k := clampf(v / 0.58, 0.0, 1.0)
	var sky := Color(0.45, 0.56, 0.68).lerp(Color(0.62, 0.66, 0.70), _sm(k / 0.55))
	sky = sky.lerp(Color(0.95, 0.72, 0.50), _sm(maxf(0.0, (k - 0.45) / 0.55)))
	var cloud := sin(u * 4.2 + 0.4) * sin(u * 1.7 + k * 2.0)
	sky = sky.lerp(Color(0.80, 0.78, 0.76), _sm(0.5 + 0.5 * cloud) * (1.0 - k) * 0.16)
	var dx := u - 0.73; var dy := (v - 0.50) * 1.15
	sky = sky.lerp(Color(1.0, 0.86, 0.64), exp(-(dx * dx * 4.0 + dy * dy * 10.0)) * 0.55)
	sky = sky.lerp(Color(1.0, 0.96, 0.86), exp(-(dx * dx * 22.0 + dy * dy * 28.0)) * 0.35)
	var sea_k := clampf((v - 0.52) / 0.16, 0.0, 1.0)
	var sea := Color(0.62, 0.66, 0.68).lerp(Color(0.18, 0.32, 0.40), _sm(sea_k))
	sea = sea.lerp(Color(0.95, 0.78, 0.58), exp(-(dx * dx) * 10.0) * (1.0 - sea_k) * 0.35)
	var rt := clampf((v - 0.66) / 0.34, 0.0, 1.0); var worn := exp(-(u - 0.5) * (u - 0.5) * 8.0)
	var road := Color(0.22, 0.20, 0.18).lerp(Color(0.30, 0.27, 0.24), worn * (0.35 + 0.65 * (1.0 - rt)))
	road = road.lerp(Color(0.12, 0.11, 0.10), _sm(absf(u - 0.5) * 1.4) * 0.55)
	road = Color(0.34, 0.38, 0.42).lerp(road, _sm(minf(1.0, rt * 1.6 + 0.15)))
	road = road.lerp(Color(0.40, 0.30, 0.22), exp(-(u - 0.62) * (u - 0.62) * 6.0) * rt * 0.15)
	return sky.lerp(sea, _sm(clampf((v - 0.50) / 0.12, 0.0, 1.0))).lerp(road, _sm(clampf((v - 0.62) / 0.10, 0.0, 1.0)))

## No shader: the shaders are what is still compiling. Built at most CALM_W wide, then filtered. A wider fill would sit on the black splash.
static func calm_image(w: int, h: int) -> Image:
	w = clampi(w, 2, 1920); h = clampi(h, 2, 1080)
	var sw := mini(w, CALM_W); var sh := maxi(2, int(round(float(h) * float(sw) / float(w))))
	var bytes := PackedByteArray(); bytes.resize(sw * sh * 3); var i := 0
	for y in sh:
		var v := float(y) / float(sh - 1)
		for x in sw:
			var c := _calm_px(float(x) / float(sw - 1), v)
			bytes[i] = int(clampf(c.r, 0.0, 1.0) * 255.0 + 0.5)
			bytes[i + 1] = int(clampf(c.g, 0.0, 1.0) * 255.0 + 0.5)
			bytes[i + 2] = int(clampf(c.b, 0.0, 1.0) * 255.0 + 0.5); i += 3
	var img := Image.create_from_data(sw, sh, false, Image.FORMAT_RGB8, bytes)
	if sw != w or sh != h: img.resize(w, h, Image.INTERPOLATE_BILINEAR)
	return img

func _reveal() -> void:
	# First launch: Metal compiles the shaders now (they cannot be prepared on Linux). Wait until five frames in a row need nothing new.
	var calm := 0; var seen := -1; var began := Time.get_ticks_msec()
	while calm < 5 and Time.get_ticks_msec() - began < 30000:
		await RenderingServer.frame_post_draw
		var c := 0
		for k: int in [RenderingServer.RENDERING_INFO_PIPELINE_COMPILATIONS_MESH, RenderingServer.RENDERING_INFO_PIPELINE_COMPILATIONS_SURFACE, RenderingServer.RENDERING_INFO_PIPELINE_COMPILATIONS_DRAW, RenderingServer.RENDERING_INFO_PIPELINE_COMPILATIONS_SPECIALIZATION]:
			c += RenderingServer.get_rendering_info(k)
		calm = calm + 1 if c == seen else 0; seen = c
	revealed = true; settled = calm >= 5
	Mac.ask(Mac.WINDOW_ALPHA, Mac.window_handle(get_window().get_window_id()), 100)
	if settings.values.paused: _drop_plate() # a paused start has no intro to fade the still away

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
	if mode != PowerPolicy.Mode.PAUSED: _saved += stall      # a pause was saved once when it began; nothing moves, so nothing is written again
	if _saved > 60.0: _saved = 0.0; save()
	if desktop and revealed and not _booted_ok:
		_ran += stall
		if _ran >= 8.0: boot_settle(DIR, app_version()); _booted_ok = true # this start stayed up; the next one need not be the safe one

func _displays() -> void:
	if not desktop: return
	var n := (int(main.opt.num("fake-displays")) if main.opt.has("fake-displays") else DisplayServer.get_screen_count()) if settings.values.all_displays and revealed else 1
	while _copies.size() > n - 1: (_copies.pop_back() as Window).queue_free()
	while _copies.size() < n - 1:
		var w := Window.new(); w.visible = false; w.borderless = true; w.unfocusable = true; w.force_native = true; w.title = "Project 992"; w.disable_3d = true
		var r := TextureRect.new(); r.texture = get_viewport().get_texture(); r.expand_mode = TextureRect.EXPAND_IGNORE_SIZE; r.stretch_mode = TextureRect.STRETCH_SCALE
		var place := func() -> void: var c := crop(get_viewport().get_visible_rect().size, Vector2(w.size)); r.position = c.position; r.size = c.size
		w.size_changed.connect(place); get_window().size_changed.connect(place); w.tree_exiting.connect(func() -> void: get_window().size_changed.disconnect(place)); place.call_deferred()
		w.add_child(r); add_child(w); w.show(); _copies.append(w)
	Mac.ask(Mac.DESKTOP_WINDOW, Mac.window_handle(get_window().get_window_id()), 0)
	for i in _copies.size(): Mac.ask(Mac.DESKTOP_WINDOW, Mac.window_handle(_copies[i].get_window_id()), i + 1)

## Where the picture lies on another display: never stretched, no bars. What does not fit goes away mostly at the top, because the car stands low.
const KEEP_LOW := 0.68       # height in the picture that stays at the same height on the display: the Porsche
static func crop(picture: Vector2, display: Vector2) -> Rect2:
	if picture.x <= 0.0 or picture.y <= 0.0: return Rect2(Vector2.ZERO, display)
	var s := picture * maxf(display.x / picture.x, display.y / picture.y); return Rect2(Vector2((display.x - s.x) * 0.5, (display.y - s.y) * KEEP_LOW), s)

func _visible() -> bool:
	if not desktop: return true
	# A full-screen app covers a desktop-level window. Hidden for two seconds, _signals pauses.
	var windows: Array = [get_window()] + _copies
	for w: Window in windows:
		if Mac.ask(Mac.WINDOW_VISIBLE, Mac.window_handle(w.get_window_id())) != 0.0: return true
	return false

func _signals(delta := 0.0) -> void:
	if _visible(): _hidden_for = 0.0
	var mem := Mac.ask(Mac.MEMORY)
	var d := PowerPolicy.decide({"visible": _hidden_for < 2.0, "asleep": Mac.ask(Mac.DISPLAY_ASLEEP) == 1.0, "locked": Mac.ask(Mac.SCREEN_LOCKED) == 1.0,
		"user_paused": settings.values.paused, "on_battery": Mac.ask(Mac.ON_BATTERY) == 1.0, "low_power": Mac.ask(Mac.LOW_POWER) == 1.0,
		"thermal": senses.heat_for_picture(int(maxf(0.0, Mac.ask(Mac.THERMAL))), delta), "pause_on_battery": settings.values.pause_on_battery})
	var pm := pressure_mode(d.mode, int(mem))
	if pm != d.mode:
		d.mode = pm; d.why = "Paused: the Mac is short of memory" if pm == PowerPolicy.Mode.PAUSED else "Reduced: the Mac is short of memory"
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
## venue's buses, extras to the traffic and the people. What is asked, and of whom: core/senses.gd.
func _react(delta: float) -> void:
	var core: Object = main.director.get("core")
	var r := _reactions.observe(senses.read(main, main._clock().second_of_day / 3600.0, delta), delta)
	main.extras = Reactions.crowd(r.extras)
	if core: core.speed_choice = clampf(2.0 * r.pace - 1.0, 0.5, 1.25); core.density_scale = main.extras * Calendar.cars(main.occasions.days)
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
func _start_show(wake: bool) -> void:
	if not desktop or (_show_t >= 0.0 and not _waking): return
	_waking = wake; _show_t = 0.0; _show.reduced_motion = Mac.ask(Mac.REDUCE_MOTION) == 1.0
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
	if not _waking and was < StartShow.CATCH and _show_t >= StartShow.CATCH and not _show.reduced_motion: _rock()
	_dress()

## The engine catches: the body rocks once about its long axis, some 4 mm at the shoulder, and its own springs calm it. (The idle's 0.8 mm would
## be a third of a pixel: it could only shimmer, so nothing draws it.)
func _rock() -> void:
	var car: Object = main.get("car"); var springs: Variant = car.get("_spring") if car else null
	if springs is Dictionary and springs.get("roll") is Vector2: springs.roll += Vector2(0.0, 0.06)

func _dress() -> void:
	var q: Dictionary = _show.wake(_show_t) if _waking else _show.at(_show_t)
	if q.done: _end_show(); return
	main.intro = {"hold": q.hold, "lamps": {"running": q.tail} if _waking else {"running": q.tail, "head": q.headlamps}}
	if _cover: (_cover.get_child(0) as ColorRect).color.a = q.black
	if _plate:
		var a := plate_alpha(revealed, float(q.black))
		_plate.modulate.a = a
		if revealed and a <= 0.0: _drop_plate()
	_engine = q.engine; _mix()
	var core: Object = main.director.get("core")
	if q.hold and core: core.sim.v[0] = 0.0; core.sim.a[0] = 0.0; core.sim.swing = 0.0; core.sim.push = 0.0      # it pulls away gently afterwards

func _end_show() -> void:
	if _show_t < 0.0: return
	_show_t = -1.0; main.intro = {}; _engine = 1.0; _mix()
	if _cover: _cover.queue_free(); _cover = null
	_drop_plate()

func _raise_plate() -> void:
	if _plate: return
	var layer := CanvasLayer.new(); layer.layer = 120; add_child(layer)
	var r := TextureRect.new(); r.mouse_filter = Control.MOUSE_FILTER_IGNORE; r.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR
	r.expand_mode = TextureRect.EXPAND_IGNORE_SIZE; r.stretch_mode = TextureRect.STRETCH_SCALE
	var s := get_window().size
	if s.x < 2 or s.y < 2: s = Vector2i(1280, 720) # _ready can run before the window has a size
	var tw := CALM_W; var th := maxi(2, int(round(float(s.y) * float(tw) / float(s.x))))
	r.texture = ImageTexture.create_from_image(calm_image(tw, th))
	layer.add_child(r); r.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT); _plate = r

func _drop_plate() -> void:
	if _plate == null: return
	var layer := _plate.get_parent(); _plate = null
	if layer: layer.queue_free()

func _apply_preset() -> void:
	if _safe and not main.opt.has("preset"): main.set_quality("battery"); main.governor.ceiling = 0; return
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
	if _boot_on: boot_quit(DIR, app_version(), _booted_ok) # a clean quit is "ok": it is not another crash
	save()
	if _own: PanelWindow.release(DIR)
	get_tree().quit()
func _exit_tree() -> void:
	if _boot_on and not _booted_ok: boot_quit(DIR, app_version(), false) # a kill skips _quit; a finish already wrote ok
	elif _boot_on and _booted_ok: boot_settle(DIR, app_version())
	if _own: PanelWindow.release(DIR)

func _choose(k: String, v: Variant) -> void:
	settings.values[k] = v; save()
	if k == "audio" and not main.opt.has("sound"): AudioServer.set_bus_mute(0, muted(v, mode == PowerPolicy.Mode.PAUSED))
	if k == "paused": _signals()
