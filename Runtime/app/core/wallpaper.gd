extends Node
## Desktop behaviour: one window per display behind the icons, pause rules, sleep and wake, rotation of places, the start show.
## The scene is drawn once, on the first display; the others show the same picture. Without the native helper (Linux, or a helper that
## fails to load) the app stays an ordinary window. There is no menu: everything is automatic, and core/panel.gd has the few controls.
## While the city loads and shaders compile, core/first_picture.gd covers the view; main.gd raises it before anything is loaded.
const PanelWindow := preload("res://core/panel.gd")
const Reactions := preload("res://core/reactions.gd")
const StartShow := preload("res://core/start_show.gd")
const FirstPicture := preload("res://core/first_picture.gd")
const DIR := "user://"
const SETTLED := 600.0       # a start that ran this long was a good one
const LONGEST := 360.0         # and even if the programs of core/warm.gd are
var patience := 60.0           # seconds of drawing after which the picture opens even if shaders are still compiling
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
var _safe := false           # two crashes in a row: stay on the light preset
var _booted_ok := false
var _boot_on := false        # set only by a real desktop start, so a test that frees the node does not write boot.txt
var _ran := 0.0
var _drawn := -1             # frames drawn when last looked, for the wait before the first picture
var _calm := 0
var _seen := -1
var _wait := 0.0
var _tick := 0
var _go := false             # this start drives although Pause was left on: the self test, or --run; the setting stays as the person left it
var _test: Node              # core/selftest.gd, only with --selftest
var _mem := 0                # memory pressure, held for a minute so that the picture does not jump back and forth
var _mem_t := 0.0
var _kept := -1e9            # when the last picture was kept
var _exe_time := 0
var _exe_new := false

func _ready() -> void:
	if main.venue: main.venue.settings = settings
	process_mode = Node.PROCESS_MODE_ALWAYS
	desktop = FirstPicture.is_desktop(main.opt)
	var test: bool = main.opt.has("selftest"); _go = test or main.opt.has("run")
	if desktop:
		var boot := {"safe": false, "version_changed": false} if test else boot_begin(DIR, app_version())
		_boot_on = not test
		_safe = safe_light(boot.safe, main.opt.has("safe"), main.opt.has("no-safe"))
		Mac.ask(Mac.ACTIVITY_BEGIN); main.set("still_body", Mac.ask(Mac.REDUCE_MOTION) == 1.0)
		if not test and (FirstPicture.shipped() or main.opt.has("fake-mac")):      # never for the Godot editor's own binary
			if first_login(settings.values, Mac.ask): _all_automatic()
			if boot.version_changed and login_after_update(true, Mac.ask(Mac.LOGIN_STATUS)): Mac.ask(Mac.LOGIN_ON) # a replaced app can lose its login item; off stays off
		if not test and FirstPicture.shipped(): _exe_time = FileAccess.get_modified_time(OS.get_executable_path()); _guard()
	elif OS.get_name() == "macOS" and not Mac.present(): push_warning("desktop helper missing: running as an ordinary window")
	get_tree().auto_accept_quit = false
	_wall = Time.get_unix_time_from_system(); _mono = Time.get_ticks_msec()
	_panel = PanelWindow.new(); _panel.settings = settings; _panel.choose = _choose; _panel.quit_app = _quit; add_child(_panel)
	_panel.visibility_changed.connect(_draw_for_panel)
	if not main.opt.has("lab") and not test:
		_own = PanelWindow.beat(DIR, _wall)
		if not _own: get_tree().quit()      # another copy took over while this one was loading
	_displays(); _follow_clock(); _signals()
	if desktop and not held(): _start_show(false)
	if _safe and not main.opt.has("preset"): main.set_quality("battery"); main.governor.ceiling = 0; main.quality.hidden = true # light at once, not by slow slides; do not climb back to balanced after two crashes
	if test: _test = load("res://core/selftest.gd").new(); _test.main = main; _test.wall = self; add_child(_test)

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

## kern.memorystatus_vm_pressure_level as a program sees it: 1 normal, 2 warning, 4 critical (libdispatch's numbers). -> 0, 1, 3, or -1 unknown.
static func pressure_rank(level: int) -> int: return {0: 0, 1: 0, 2: 1, 4: 3}.get(level, -1)

static func pressure_mode(mode: int, r: int) -> int:
	if r >= 3: return PowerPolicy.Mode.PAUSED
	# 27 December: a warning no longer lowers the quality. On the owner's Mac (16 GB, other apps open) it came again and again and held the picture at its poorest for hours, while the poorer
	# preset frees next to nothing of our 4.7 GB. Tiles go by themselves when the engine holds too much (core/streamer.gd); critical still pauses.
	return mode

## After an update, register again only when the login item is gone (status 3). 0 means the person turned it off.
static func login_after_update(changed: bool, status: float) -> bool: return changed and status == 3.0

## --no-safe wins. --safe is the light preset even when the last start finished.
static func safe_light(from_boot: bool, forced: bool, off: bool) -> bool: return (from_boot or forced) and not off

## Opaque until the picture may open, then it follows the start show's black, so both open together.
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

## The first picture opens when five drawn frames in a row needed no new shader. Only frames that were really drawn count, and only their time:
## a screen that is off or covered draws nothing, compiles nothing, and must neither open the picture too early nor stop this for ever.
func _await_shaders() -> void:
	var now := Time.get_ticks_msec(); var d := Engine.get_frames_drawn(); var since := (now - _tick) / 1000.0; _tick = now
	if d == _drawn: return
	var c := 0; var first := _drawn < 0; _drawn = d
	for k: int in [RenderingServer.RENDERING_INFO_PIPELINE_COMPILATIONS_MESH, RenderingServer.RENDERING_INFO_PIPELINE_COMPILATIONS_SURFACE, RenderingServer.RENDERING_INFO_PIPELINE_COMPILATIONS_DRAW, RenderingServer.RENDERING_INFO_PIPELINE_COMPILATIONS_SPECIALIZATION]:
		c += RenderingServer.get_rendering_info(k)
	_calm = _calm + 1 if c == _seen else 0; _seen = c
	if not first: _wait += since
	if main.warm and not main.warm.done and _wait < LONGEST: return      # the first start after an installation: minutes, but every one of them is spared in the drive
	if _calm < 5 and _wait < patience: return
	revealed = true; settled = _calm >= 5
	if _show_t < 0.0: _drop_plate() # no start show (paused): nothing else would take the still away

func _notification(what: int) -> void:
	if what == NOTIFICATION_WM_CLOSE_REQUEST: _quit()

func _process(delta: float) -> void:
	if not revealed: _await_shaders()
	if main.still: main.still.paint(get_window().size)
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
	if _go and not _test: _tell(stall)
	_saved += stall
	if _saved > 60.0: _saved = 0.0; save(); _replaced()
	if desktop and revealed and not _booted_ok:
		_ran += stall
		if _ran >= SETTLED: boot_settle(DIR, app_version()); _booted_ok = true # this start stayed up; the next one need not be the safe one

func _displays() -> void:
	if not desktop: return
	var n := (int(main.opt.num("fake-displays")) if main.opt.has("fake-displays") else DisplayServer.get_screen_count()) if settings.values.all_displays and revealed else 1
	while _copies.size() > n - 1: (_copies.pop_back() as Window).queue_free()
	while _copies.size() < n - 1:
		var w := Window.new(); w.visible = false; w.borderless = true; w.unfocusable = true; w.force_native = true; w.title = "Project 992"; w.disable_3d = true
		var r := TextureRect.new(); r.texture = get_viewport().get_texture(); r.set_anchors_preset(Control.PRESET_FULL_RECT)
		r.expand_mode = TextureRect.EXPAND_IGNORE_SIZE; r.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
		w.add_child(r); add_child(w); w.show(); _copies.append(w)
	Mac.ask(Mac.WINDOW_FRONT if _test and _test.front else Mac.DESKTOP_WINDOW, Mac.window_handle(get_window().get_window_id()), 0)
	for i in _copies.size(): Mac.ask(Mac.DESKTOP_WINDOW, Mac.window_handle(_copies[i].get_window_id()), i + 1)

func _visible() -> bool:
	if not desktop: return true
	# A full-screen app covers a desktop-level window. Hidden for two seconds, _signals pauses.
	var windows: Array = [get_window()] + _copies
	for w: Window in windows:
		if Mac.ask(Mac.WINDOW_VISIBLE, Mac.window_handle(w.get_window_id())) != 0.0: return true
	return false

## A start that is set to Pause still draws until its first picture stands; then it holds that one.
func _signals(delta := 0.0) -> void:
	if _visible(): _hidden_for = 0.0
	var rank := maxi(0, pressure_rank(int(Mac.ask(Mac.MEMORY)))); _mem_t += delta
	if rank >= _mem: _mem = rank; _mem_t = 0.0
	elif _mem_t > 60.0: _mem = rank; _mem_t = 0.0
	var d := PowerPolicy.decide({"visible": _hidden_for < 2.0, "asleep": Mac.ask(Mac.DISPLAY_ASLEEP) == 1.0, "locked": Mac.ask(Mac.SCREEN_LOCKED) == 1.0,
		"user_paused": held() and revealed, "on_battery": Mac.ask(Mac.ON_BATTERY) == 1.0, "low_power": Mac.ask(Mac.LOW_POWER) == 1.0,
		"thermal": int(maxf(0.0, Mac.ask(Mac.THERMAL))), "pause_on_battery": settings.values.pause_on_battery})
	var pm := pressure_mode(d.mode, _mem)
	if pm != d.mode:
		d.mode = pm; d.why = "Paused: the Mac is short of memory" if pm == PowerPolicy.Mode.PAUSED else "Reduced: the Mac is short of memory"
	if d.mode != mode:
		var was := mode; mode = d.mode
		if mode == PowerPolicy.Mode.PAUSED: _keep_picture()
		main.set_running(mode != PowerPolicy.Mode.PAUSED)
		Mac.ask(Mac.ACTIVITY_END if mode == PowerPolicy.Mode.PAUSED else Mac.ACTIVITY_BEGIN)
		_hush(mode == PowerPolicy.Mode.PAUSED)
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
## venue's buses, "extras" to how often special moments come (director/world_events.gd). Focus, when macOS lets
## the helper see it without asking, and a call are quiet; music or a film in another app, once it has lasted, turns ours down.
func _react(delta: float) -> void:
	_ask_slow(); var others: float = _slow[1]
	var core: Object = main.director.get("core")
	var r := _reactions.observe({"on_battery": Mac.ask(Mac.ON_BATTERY) == 1.0, "battery": Mac.ask(Mac.BATTERY) / 100.0, "thermal": int(maxf(0.0, Mac.ask(Mac.THERMAL))), "music": music(others, delta),
		"load": maxf(0.0, Mac.ask(Mac.GPU_PERCENT)) / 100.0, "quiet": focus_quiet(_slow[0]) or others == 2.0,
		"road": "city" if main.director.ego().get("stretch", "") == "city" else "open"}, delta)
	if core: core.speed_choice = clampf(2.0 * r.pace - 1.0, 0.5, 1.25); core.events.share = r.extras
	_quiet = r.sound; _mix()

## Focus and the sound of other apps: macOS takes 25 to 30 ms for each answer, more under load; asked in the drawing they were one long frame
## every second. A worker asks, the answer of the second before is used.
var _slow: Array[float] = [-1.0, -1.0]
var _asking := -1
func _ask_slow() -> void:
	if OS.get_name() != "macOS": _slow = [Mac.ask(Mac.FOCUS), Mac.ask(Mac.OTHERS_AUDIO)]; return
	if _asking >= 0:
		if not WorkerThreadPool.is_task_completed(_asking): return
		WorkerThreadPool.wait_for_task_completion(_asking)
	_asking = WorkerThreadPool.add_task(func() -> void: _told.call_deferred(Mac.ask(Mac.FOCUS), Mac.ask(Mac.OTHERS_AUDIO)))
func _told(focus: float, others: float) -> void: _slow = [focus, others]

## 0 to 1: another app plays (1) or is in a call (2), long enough not to be a message ping.
var _plays := 0.0
func music(others: float, delta: float) -> float:
	_plays = minf(_plays + delta, 8.0) if others > 0.0 else 0.0
	return clampf(_plays / 4.0 - 1.0, 0.0, 1.0)

func _sound() -> Node: return main.venue.part("sound") if main.venue else null

func _mix() -> void:
	var s := _sound()
	if s: s.set("quiet", _quiet); s.set("engine_share", _engine)

## Off and on without a click: the sound part fades and then lets go of everything; without it the master bus is switched.
func _hush(held: bool) -> void:
	if main.opt.has("sound"): return
	var s := _sound()
	if s and s.has_method("hold"): s.hold(held)
	else: AudioServer.set_bus_mute(0, muted(settings.values.audio, held))

# ---- start show (core/start_show.gd) ------------------------------------------------------------------------------------------
## At the first reveal: black cover, tail and head lamps, engine start, car held. After sleep (wake): the tail lamps dip once.
## The body shake at its idle is the same as at every red light (start_show.gd idle_shake, main.gd).
func _start_show(wake: bool) -> void:
	if not desktop or (_show_t >= 0.0 and not _waking): return
	_waking = wake; _show_t = 0.0; _show.reduced_motion = main.get("still_body") == true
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
	main.intro = {"hold": q.hold, "lamps": {"running": q.tail} if _waking else {"running": q.tail, "head": q.headlamps}, "engine": q.engine}
	if _cover: (_cover.get_child(0) as ColorRect).color.a = q.black
	if main.still: main.still.alpha = plate_alpha(revealed, float(q.black))
	main.covered = not _waking and q.black >= 1.0      # 2.6 s in which the governor may try and change at once
	_engine = q.engine; _mix()
	var core: Object = main.director.get("core")
	if q.hold and core: core.sim.v[0] = 0.0; core.sim.a[0] = 0.0; core.sim.swing = 0.0; core.sim.push = 0.0      # it pulls away gently afterwards

func _end_show() -> void:
	if _show_t < 0.0: return
	_show_t = -1.0; main.covered = false; main.intro = {}; _engine = 1.0; _mix()
	if _cover: _cover.queue_free(); _cover = null
	_drop_plate()

func _drop_plate() -> void:
	if main.still: main.still.drop(); main.still = null

## A real picture of the drive for the next start. While the wallpaper is covered or closing, so the reading back is never seen.
func _keep_picture() -> void:
	var now := Time.get_ticks_msec() / 1000.0
	if not desktop or not revealed or main.still or _show_t >= 0.0 or now - _kept < 600.0 or DisplayServer.get_name() == "headless": return
	_kept = now; FirstPicture.keep(get_viewport().get_texture().get_image())

## A crash must not leave an empty desktop until the next login. A small shell waits for this process; if macOS wrote a crash report since the
## start, it opens the app again. Quit, Force Quit and logging out write none. After the third bad start in a row it lets it be.
const GUARD := "while kill -0 $1 2>/dev/null; do sleep $5; done; sleep $5; n=$(cut -d' ' -f1 \"$3/boot.txt\" 2>/dev/null); [ \"${n:-0}\" -lt 3 ] || exit 0; [ -n \"$(find \"$4\" -name 'Project 992*' -newer \"$3/started\" 2>/dev/null | head -1)\" ] || exit 0; exec $6 \"$2\""
func _guard() -> void:
	var f := FileAccess.open(DIR.path_join("started"), FileAccess.WRITE)
	if f == null: return
	f.close(); var app := OS.get_executable_path().get_base_dir().path_join("../..").simplify_path()
	OS.create_process("/bin/sh", ["-c", GUARD, "p992", str(OS.get_process_id()), app, ProjectSettings.globalize_path(DIR).trim_suffix("/"), OS.get_environment("HOME").path_join("Library/Logs/DiagnosticReports"), "10", "/usr/bin/open"])

## The app was replaced or thrown away while it ran: the city is read from inside it, so this copy must stop. A newer one is opened instead.
static func app_change(then: int, now: int, seen_before: bool) -> String:
	if now == 0: return "gone"
	if now == then: return "same"
	return "new" if seen_before else "wait"      # a minute's grace: it may still be copying
func _replaced() -> void:
	if _exe_time == 0: return
	var exe := OS.get_executable_path(); var c := app_change(_exe_time, FileAccess.get_modified_time(exe) if FileAccess.file_exists(exe) else 0, _exe_new)
	_exe_new = c == "wait"
	if c == "new": OS.create_process("/bin/sh", ["-c", "while kill -0 $1 2>/dev/null; do sleep 1; done; exec /usr/bin/open \"$2\"", "p992", str(OS.get_process_id()), exe.get_base_dir().path_join("../..").simplify_path()])
	if c == "new" or c == "gone": _quit()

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
	_keep_picture(); save()
	if _own: PanelWindow.release(DIR)
	get_tree().quit()
func _exit_tree() -> void:
	if _asking >= 0: WorkerThreadPool.wait_for_task_completion(_asking); _asking = -1
	if _boot_on and not _booted_ok: boot_quit(DIR, app_version(), false) # a kill skips _quit; a finish already wrote ok
	elif _boot_on and _booted_ok: boot_settle(DIR, app_version())
	if _own: PanelWindow.release(DIR)

## A start with --run is watched from outside (a night on the Mac): one line every five minutes. As an error line, for only those are written to the log at once.
var _told_t := 0.0
var _told_frames := -1
func _tell(stall: float) -> void:
	var f := Engine.get_frames_drawn(); _told_t += stall
	if _told_frames >= 0 and _told_t < 300.0: return
	var way: Object = SetPath.of(main.director.core) if main.director.get("core") else null; var e: Dictionary = main.director.ego(); var there: Dictionary = way.nearest(e.x, e.z) if way else {}
	printerr("P992 run fps %.1f over %d s, km %.2f, %d MB, preset %s, scale %.2f, %d long frames%s" % [(f - _told_frames) / _told_t if _told_frames >= 0 and _told_t > 0.0 else 0.0, roundi(_told_t), there.get("km", -1.0), roundi(Mac.ask(Mac.FOOTPRINT_MB)), main.preset_name, get_viewport().scaling_3d_scale, main.hitches.list.size(), "" if why == "" else ", " + why])
	_told_t = 0.0; _told_frames = f

func held() -> bool: return settings.values.paused and not _go

func _choose(k: String, v: Variant) -> void:
	if k == "paused" and _go: v = settings.values.paused or v; _go = false      # the first press on the button of a start like that pauses
	settings.values[k] = v; save()
	if k == "audio": _hush(mode == PowerPolicy.Mode.PAUSED)
	if k == "paused": _signals()
