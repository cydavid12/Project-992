extends Node
## Desktop behaviour: one window per display behind the icons, menu-bar item, pause rules, sleep and wake, rotation of places.
## The scene is drawn once, on the first display; the others show the same picture. Without the native helper (Linux, or a helper that
## fails to load) the app stays an ordinary window and says so in the menu.
var main: Node3D
var settings := Settings.new()
var mode := PowerPolicy.Mode.RUN
var why := ""
var _copies: Array[Window] = []
var _item: StatusIndicator
var _menus := {}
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
	get_tree().auto_accept_quit = false
	_wall = Time.get_unix_time_from_system(); _mono = Time.get_ticks_msec()
	_displays(); _make_menu(); _follow_clock(); _signals()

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

func _notification(what: int) -> void:
	if what == NOTIFICATION_WM_CLOSE_REQUEST: _quit()

func _process(_delta: float) -> void:
	# Real time, not the frame's delta: Godot shortens delta when frames are slow.
	if Time.get_ticks_msec() - _mono < 1000: return
	# A jump between the wall clock and the running clock means sleep or a changed clock: cut to the present instead of racing to it.
	var wall := Time.get_unix_time_from_system(); var mono := Time.get_ticks_msec()
	var gap := absf((wall - _wall) - (mono - _mono) / 1000.0); var stall := (mono - _mono) / 1000.0
	_wall = wall; _mono = mono
	if gap > 5.0 or stall > 20.0: main.resume_after_gap(); revealed_once = gap < 120.0 and stall < 120.0      # after a long sleep: straight to the right place
	_hidden_for += stall
	_displays(); _signals(); _follow_clock()
	_saved += stall
	if _saved > 60.0: _saved = 0.0; save(); _journal()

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

func _signals() -> void:
	if _visible(): _hidden_for = 0.0
	var d := PowerPolicy.decide({"visible": _hidden_for < 2.0, "asleep": Mac.ask(Mac.DISPLAY_ASLEEP) == 1.0, "locked": Mac.ask(Mac.SCREEN_LOCKED) == 1.0,
		"user_paused": settings.values.paused, "on_battery": Mac.ask(Mac.ON_BATTERY) == 1.0, "low_power": Mac.ask(Mac.LOW_POWER) == 1.0,
		"thermal": int(maxf(0.0, Mac.ask(Mac.THERMAL))), "pause_on_battery": settings.values.pause_on_battery})
	if d.mode != mode:
		var was := mode; mode = d.mode
		main.set_running(mode != PowerPolicy.Mode.PAUSED)
		Mac.ask(Mac.ACTIVITY_END if mode == PowerPolicy.Mode.PAUSED else Mac.ACTIVITY_BEGIN)
		if mode == PowerPolicy.Mode.PAUSED: save()
		if was == PowerPolicy.Mode.REDUCED or mode == PowerPolicy.Mode.REDUCED: _apply_preset()
	if d.why != why: why = d.why; _status()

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
	main.change_world(want, settings.state.get(want, {})); _status()

func save() -> void:
	settings.state[main.slug] = main.director.save_state(); settings.save()
func _quit() -> void: save(); get_tree().quit()

# ---- menu -------------------------------------------------------------------------------------------------------------------
func _make_menu() -> void:
	if not DisplayServer.has_feature(DisplayServer.FEATURE_STATUS_INDICATOR): return
	var m := PopupMenu.new(); m.name = "Menu"; add_child(m); _menus.root = m
	m.add_item("Project 992", 0); m.set_item_disabled(0, true); m.add_separator()
	var p := PopupMenu.new(); m.add_child(p); _menus.place = p
	p.add_radio_check_item("Automatic (by the clock)", 0); p.add_separator()
	for i in Places.ORDER.size(): p.add_radio_check_item(Places.label(Places.ORDER[i]), i + 1)
	if main.venue: p.add_separator(); p.add_radio_check_item("Road trip (all built places in turn)", 90)
	p.id_pressed.connect(func(id: int) -> void: _choose("place", "auto" if id == 0 else "trip" if id == 90 else Places.ORDER[id - 1]); _follow_clock())
	m.add_submenu_node_item("Location", p)
	var g := PopupMenu.new(); m.add_child(g); _menus.preset = g
	var keys := Presets.LABEL.keys()
	for i in keys.size(): g.add_radio_check_item(Presets.LABEL[keys[i]], i)
	g.id_pressed.connect(func(id: int) -> void: _choose("preset", keys[id]); _apply_preset())
	m.add_submenu_node_item("Graphics", g)
	if main.venue and main.venue.part("collection"): var j := PopupMenu.new(); m.add_child(j); _menus.journal = j; m.add_submenu_node_item("Journal", j); _journal()
	m.add_check_item("Sound", 10); m.add_check_item("Show on all displays", 11); m.add_check_item("Pause on battery", 12); m.add_check_item("Start at login", 13)
	m.add_separator(); m.add_item("Pause", 14); m.add_item("Run benchmark (3 minutes)", 16); m.add_item("Quit Project 992", 15)
	m.id_pressed.connect(_pressed)
	_item = StatusIndicator.new(); _item.icon = load("res://menubar.svg"); _item.tooltip = "Project 992"; add_child(_item); _item.menu = _item.get_path_to(m)
	_status()

## Runtime/venue lists its lines and choices (next place, moon, trip log, collection, volume, pace); rebuilt once a minute and after a pick.
func _journal() -> void:
	if not _menus.has("journal"): return
	var j: PopupMenu = _menus.journal; j.clear(true); var ids := []
	var fill := func(to: PopupMenu, rows: Array, again: Callable) -> void:
		for q: Dictionary in rows:
			if q.has("items"): var sub := PopupMenu.new(); to.add_child(sub); again.call(sub, q["items"], again); to.add_submenu_node_item(q.text, sub)
			elif q.has("id"): ids.append(q.id); (to.add_radio_check_item(q.text, ids.size() - 1) if q.has("on") else to.add_item(q.text, ids.size() - 1)); to.set_item_checked(to.item_count - 1, q.get("on", false))
			else: to.add_item(q.text, 1000); to.set_item_disabled(to.item_count - 1, true)
		to.id_pressed.connect(func(id: int) -> void: if id < ids.size(): main.venue.part("collection").pick(ids[id]); _journal.call_deferred())
	for c: Dictionary in j.id_pressed.get_connections(): j.id_pressed.disconnect(c.callable)
	fill.call(j, main.venue.part("collection").menu(), fill)

func _choose(k: String, v: Variant) -> void: settings.values[k] = v; save(); _status()

func _pressed(id: int) -> void:
	match id:
		10: _choose("audio", not settings.values.audio); AudioServer.set_bus_mute(0, not settings.values.audio)
		11: _choose("all_displays", not settings.values.all_displays); _displays()
		12: _choose("pause_on_battery", not settings.values.pause_on_battery); _signals()
		13: Mac.ask(Mac.LOGIN_OFF if Mac.ask(Mac.LOGIN_STATUS) == 1.0 else Mac.LOGIN_ON); _status()
		14: _choose("paused", not settings.values.paused); _signals()
		15: _quit()
		16: OS.set_restart_on_exit(true, PackedStringArray(["--", "--bench"])); _quit()

func _status() -> void:
	if not _menus.has("root"): return
	var m: PopupMenu = _menus.root; var head: String = Places.label(main.slug)
	if why != "": head += "  ·  " + why
	if not desktop and OS.get_name() == "macOS": head += "  ·  desktop helper missing"
	m.set_item_text(0, head)
	var login := Mac.ask(Mac.LOGIN_STATUS)
	for kv: Array in [[10, settings.values.audio], [11, settings.values.all_displays], [12, settings.values.pause_on_battery], [13, login == 1.0]]: m.set_item_checked(m.get_item_index(kv[0]), kv[1])
	m.set_item_text(m.get_item_index(13), "Start at login (allow it in System Settings)" if login == 2.0 else "Start at login")
	m.set_item_text(m.get_item_index(14), "Resume" if settings.values.paused else "Pause")
	var p: PopupMenu = _menus.place; var g: PopupMenu = _menus.preset
	for i in p.item_count: p.set_item_checked(i, p.get_item_id(i) == (0 if settings.values.place == "auto" else 90 if settings.values.place == "trip" else Places.ORDER.find(settings.values.place) + 1) and not p.is_item_separator(i))
	for i in g.item_count: g.set_item_checked(i, Presets.LABEL.keys()[i] == settings.values.preset)
