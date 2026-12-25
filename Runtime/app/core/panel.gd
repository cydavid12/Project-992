extends Window
## The only controls: opening the app a second time shows this small window. How the second copy is noticed is here too: the running copy
## keeps a heartbeat in <dir>/lock ("pid time"); a second copy finds it, writes <dir>/open and quits. Without a beat for 10 s a lock is dead.
const STALE := 10.0
var settings: Settings
var choose: Callable         # (key, value): the wallpaper stores and applies it
var quit_app: Callable
var sound: CheckBox
var pause: Button
var quit: Button

## Process that holds a living lock, 0 when none. A time far off either way is dead, so a changed clock cannot keep a lock for ever.
static func holder(dir: String, now: float) -> int:
	var s := FileAccess.get_file_as_string(dir.path_join("lock")).split(" ")
	return int(s[0]) if s.size() == 2 and absf(now - float(s[1])) < STALE else 0

## Take or renew the lock. False: another living copy has it, and this one must give way (two starts at once, or a long stall).
static func beat(dir: String, now: float, pid := OS.get_process_id()) -> bool:
	var other := holder(dir, now)
	if other != 0 and other != pid: return false
	var f := FileAccess.open(dir.path_join("lock.%d" % pid), FileAccess.WRITE)
	if f == null: return true      # a disk that cannot be written must not stop the wallpaper
	f.store_string("%d %f" % [pid, now]); f.close()
	DirAccess.rename_absolute(dir.path_join("lock.%d" % pid), dir.path_join("lock")); return true

## At the start. True: this copy is the one that runs. False: it has asked the running one to show its window.
static func claim(dir: String, now: float, pid := OS.get_process_id()) -> bool:
	if beat(dir, now, pid): take_open(dir); return true      # a request left from before is void
	var f := FileAccess.open(dir.path_join("open"), FileAccess.WRITE)
	if f: f.close()
	return false

static func take_open(dir: String) -> bool:
	if not FileAccess.file_exists(dir.path_join("open")): return false
	DirAccess.remove_absolute(dir.path_join("open")); return true

static func release(dir: String, pid := OS.get_process_id()) -> void:
	if FileAccess.get_file_as_string(dir.path_join("lock")).begins_with("%d " % pid): DirAccess.remove_absolute(dir.path_join("lock"))

## About 300 x 150 points with the system's title bar. Built hidden.
func _init() -> void:
	title = "Project 992"; visible = false; unresizable = true; always_on_top = true; disable_3d = true

func _ready() -> void:
	var k := maxf(1.0, DisplayServer.screen_get_scale()); content_scale_factor = k; size = Vector2i(Vector2(300, 150) * k)
	var back := PanelContainer.new(); add_child(back); back.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	var v := VBoxContainer.new(); v.alignment = BoxContainer.ALIGNMENT_CENTER; back.add_child(v)
	sound = CheckBox.new(); sound.text = "Sound"; sound.accessibility_name = "Sound on or off"; sound.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
	pause = Button.new(); quit = Button.new(); quit.text = "Quit"; quit.accessibility_name = "Quit Project 992"
	for c: Button in [sound, pause, quit]: v.add_child(c)
	_paint()
	sound.toggled.connect(func(on: bool) -> void: choose.call("audio", on))
	pause.pressed.connect(func() -> void: choose.call("paused", not settings.values.paused); _paint())
	quit.pressed.connect(func() -> void: quit_app.call())
	close_requested.connect(hide)
	window_input.connect(func(e: InputEvent) -> void: if e is InputEventKey and e.pressed and e.keycode == KEY_ESCAPE: hide())

func _paint() -> void:
	sound.set_pressed_no_signal(settings.values.audio)
	pause.text = "Resume" if settings.values.paused else "Pause"
	pause.accessibility_name = pause.text + " the wallpaper"

func open() -> void:
	_paint(); move_to_center(); show(); grab_focus(); sound.grab_focus()
