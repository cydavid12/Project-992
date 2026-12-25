extends Node3D
## Project 992 real-time wallpaper. Order of one frame: clock, director, origin, car, camera, tiles, sky, quality.
const REBASE_M := 2048.0
var opt: Options
var rig := SkyRig.new()
var cam := ChaseCamera.new()
var tiles := Streamer.new()
var director: Node
var car: Node3D
var ocean: Node3D
var governor := Governor.new()
var slug := "miami"
var place := {}
var preset := {}
var preset_name := "balanced"
var automatic := false
var standins: PackedStringArray = []
var origin := PackedFloat64Array([0.0, 0.0, 0.0])
var fixed_step := 0.0
var clock_offset := 0.0      # seconds added to the wall clock (--time)
var clock_frozen := -1.0     # civil unix time when the run must be repeatable
var elapsed := 0.0
var _traffic := {}
var _kinds := {}
var _spare := {}
var _label: Label
var probe := CarProbe.new()
var fall := Fall.new()
var beams: Array[SpotLight3D] = []
var resumes := 0
var _script_ms := 0.0
var worst_ms := 0.0
var _cam_last := Vector3.ZERO

func _ready() -> void:
	opt = Options.new()
	for n: Node in [rig, tiles, cam, probe, fall]: add_child(n)
	cam.current = true
	RenderingServer.viewport_set_measure_render_time(get_viewport().get_viewport_rid(), true)
	fixed_step = opt.num("step", 0.0)
	_set_clock()
	set_quality(opt.text("preset", "balanced"))
	car = _part("res://vehicle/car.tscn", "res://standin/car.gd", "car"); add_child(car)
	ocean = _part("res://ocean/ocean.tscn", "res://standin/ocean.gd", "ocean"); add_child(ocean)
	_on_layer(car, 2); _make_beams(); _load_traffic()
	var capture := opt.has("shot") or opt.has("bench"); var installed := WorldSource.installed(opt.text("world-root"))
	var first: String = "miami" if installed.is_empty() else installed[0]
	open_world(opt.text("world", first if capture or opt.has("time") else Places.scheduled(_clock().second_of_day, installed)))
	var helper: Node = load("res://core/capture.gd" if capture else "res://core/wallpaper.gd").new(); helper.set("main", self)
	if not capture:
		if opt.has("world"): helper.settings.values.place = slug
		AudioServer.set_bus_mute(0, not helper.settings.values.audio)
		if not opt.has("preset"): set_quality(helper.settings.values.preset)
		if helper.settings.state.has(slug): director.load_state(helper.settings.state[slug]); resume_after_gap()
	add_child(helper)

## Pause stops the simulation and the drawing; the last picture stays on the desktop.
func set_running(on: bool) -> void:
	set_process(on); RenderingServer.render_loop_enabled = on
	Engine.max_fps = int(preset.fps) if on else 4
	if on: resume_after_gap()

## After sleep, a long pause or a changed clock: the drive goes on where it was, the sky and the tiles jump to now.
func resume_after_gap() -> void:
	resumes += 1
	if director == null: return
	_rebase(director.ego()); cam.cut(); probe.cut(); _frame(0.0, true)

func change_world(s: String, state: Dictionary) -> void:
	open_world(s)
	if not state.is_empty(): director.load_state(state); resume_after_gap()

func _part(real: String, standin: String, what: String) -> Node:
	if ResourceLoader.exists(real) and not opt.has("standins"):
		var r: Resource = load(real)
		if r is PackedScene: return (r as PackedScene).instantiate()
		if r is GDScript: return (r as GDScript).new()
	if not what in standins: standins.append(what)
	return (load(standin) as GDScript).new()

func _set_clock(at := opt.text("time")) -> void:
	# --time=18:30 or --time=2026-06-21T18:30:00 (civil time). With --step or a capture the clock runs with the frames, not the wall.
	var now: float = Time.get_unix_time_from_system() + Time.get_time_zone_from_system().bias * 60.0
	if at != "":
		var t := at
		if not "T" in t: t = Time.get_date_string_from_unix_time(int(now)) + "T" + t
		if t.count(":") == 1: t += ":00"
		clock_offset = Time.get_unix_time_from_datetime_string(t) - now
	if opt.has("shot") or opt.has("bench") or fixed_step > 0.0: clock_frozen = now + clock_offset - elapsed

func civil_unix() -> float:
	if clock_frozen >= 0.0: return clock_frozen + elapsed
	return Time.get_unix_time_from_system() + Time.get_time_zone_from_system().bias * 60.0 + clock_offset

func open_world(s: String) -> void:
	slug = s
	var src: Object = null if opt.has("standins") else WorldSource.find(slug, opt.text("world-root"))
	var i: Array = Places.INFO.get(slug, ["", 25.8, -80.1, -5.0])
	place = {"lat": i[1], "lon": i[2], "utc_offset_hours": i[3], "sea_level": 0.0}
	if src: place.merge(src.info, true)
	elif not "world" in standins: standins.append("world")
	if src == null: src = StandinWorld.new()
	tiles.start(src)
	if director: director.queue_free()
	director = null
	if src is StandinWorld:
		director = (load("res://standin/director.gd") as GDScript).new()
		if not "director" in standins: standins.append("director")
	else: director = _part("res://director/director.gd", "res://standin/director.gd", "director")
	add_child(director)
	director.setup({"slug": slug, "world_dir": src.dir if src is WorldSource else "", "world": src.info, "seed": int(opt.num("seed", 992)), "state_dir": "user://state"})
	director.step(0.0, _clock())
	origin = PackedFloat64Array([0.0, 0.0, 0.0]); _rebase(director.ego(), true)
	cam.cut(); probe.cut(); _frame(0.0, true); _show_label()

func _clock() -> Dictionary:
	var c := civil_unix()
	return {"civil_unix": c, "utc": c - float(place.get("utc_offset_hours", 0.0)) * 3600.0, "second_of_day": fposmod(c, 86400.0), "sun_height": rig.sun_dir.y, "night": rig.night}

static func _on_layer(n: Node, bits: int) -> void:
	if n is VisualInstance3D and not n is Light3D: n.layers = bits
	for c in n.get_children(): _on_layer(c, bits)

## Head lamps of our car. A car scene that brings its own lamps sets the meta "own_beams" on its root.
func _make_beams() -> void:
	if car.has_meta("own_beams"): return
	for x: float in [-0.66, 0.66]:
		var l := SpotLight3D.new(); l.position = Vector3(x, 0.66, -2.05); l.rotation = Vector3(deg_to_rad(-1.6), deg_to_rad(-x * 2.0), 0.0); l.light_color = Color(0.93, 0.96, 1.0)
		l.spot_range = 95.0; l.spot_angle = 27.0; l.spot_angle_attenuation = 2.2; l.spot_attenuation = 1.15; l.light_size = 0.04; l.light_specular = 0.4; l.light_volumetric_fog_energy = 0.7
		l.light_cull_mask = 0xFFFFF & ~2; l.shadow_enabled = x > 0.0; l.shadow_caster_mask = 0xFFFFF & ~2; P992Headlamp.fit(l); car.add_child(l); beams.append(l)

func _rebase(e: Dictionary, force := false) -> void:
	if not force and absf(e.x - origin[0]) < REBASE_M and absf(e.z - origin[2]) < REBASE_M: return
	var before := origin
	origin = PackedFloat64Array([snappedf(e.x, 256.0), 0.0, snappedf(e.z, 256.0)])
	tiles.rebase(origin)
	var moved := Vector3(before[0] - origin[0], 0.0, before[2] - origin[2]); probe.shift(moved); _cam_last += moved
	RenderingServer.global_shader_parameter_set("p992_origin", Vector3(origin[0], origin[1], origin[2]))

func pose(p: Dictionary) -> Transform3D:
	return Transform3D(Basis.from_euler(Vector3(p.get("pitch", 0.0), p.yaw, p.get("roll", 0.0))), Vector3(p.x - origin[0], p.y - origin[1], p.z - origin[2]))

func _process(delta: float) -> void:
	_frame(fixed_step if fixed_step > 0.0 else minf(delta, 0.1), false)

func _frame(delta: float, eager: bool) -> void:
	var started := Time.get_ticks_usec()
	elapsed += delta
	director.step(delta, _clock())
	var e: Dictionary = director.ego(); var w: Dictionary = director.weather()
	_rebase(e)
	rig.update(_clock().utc, place.lat, place.lon, w, delta)
	e.night = rig.night; e.wetness = w.get("wetness", 0.0)
	car.transform = pose(e)
	if car.has_method("drive"): car.drive(e, delta)
	_place_traffic(delta)
	cam.follow(car.transform, e.speed, e.get("accel", 0.0), delta)
	for l in beams: l.visible = rig.night > 0.15 or float(w.get("rain", 0.0)) > 0.3; rig.set_candela(l, P992Headlamp.PEAK)
	probe.follow(car.transform, e.speed, delta)
	var c := cam.global_position; var ambient := Color(1, 1, 1) * lerpf(1.4, 0.05, rig.night)
	fall.follow(cam, Vector3(c.x + origin[0], c.y + origin[1], c.z + origin[2]), (c - _cam_last) / maxf(delta, 0.001) if delta > 0.0 else Vector3.ZERO, w, ambient, delta); _cam_last = c
	tiles.update(e.x, e.z, director.route_ahead(maxf(900.0, float(e.speed) * 45.0), 96.0), eager)
	var near: PackedFloat64Array = director.route_ahead(260.0, 10.0); rig.travel(car.position, near, origin, delta)
	if "world" in standins: rig.standin_lamps(car.position, director.route_ahead(1500.0, 20.0), origin)
	if ocean.has_method("set_state"):
		ocean.set_state({"time": elapsed, "level": place.get("sea_level", 0.0), "wind": Vector2(w.get("wind_x", 0.0), w.get("wind_z", 0.0)), "sun_dir": rig.sun_dir,
			"camera": cam.global_position, "origin_x": origin[0], "origin_y": origin[1], "origin_z": origin[2]})
	RenderingServer.global_shader_parameter_set("p992_time", fposmod(elapsed, 3600.0))
	if automatic: _govern(delta)
	_script_ms = (Time.get_ticks_usec() - started) / 1000.0
	if not eager: worst_ms = maxf(worst_ms, _script_ms)

## Traffic cars are loaded once at the start and reused, so a new car never costs a frame.
func _load_traffic() -> void:
	var dir := "res://vehicle/traffic"
	if not opt.has("standins") and DirAccess.dir_exists_absolute(dir):
		for f in ResourceLoader.list_directory(dir):
			if f.ends_with(".tscn") or f.ends_with(".scn"): _kinds[f.get_basename()] = load(dir.path_join(f))

func _traffic_car(kind: String, id: int) -> Node3D:
	var free: Array = _spare.get(kind, [])
	if not free.is_empty():
		var old: Node3D = free.pop_back(); old.show(); return old
	var n: Node3D
	if _kinds.has(kind): n = (_kinds[kind] as PackedScene).instantiate()
	else:
		if not "traffic cars" in standins: standins.append("traffic cars")
		n = (load("res://standin/car.gd") as GDScript).new(); n.set("paint", Color.from_hsv(0.6, 0.1, 0.15 + 0.12 * (absi(id) % 6)))
	n.set_meta("kind", kind); add_child(n); return n

func _place_traffic(delta: float) -> void:
	var seen := {}
	for t: Dictionary in director.traffic():
		seen[t.id] = true
		if not _traffic.has(t.id): _traffic[t.id] = _traffic_car(t.kind, int(t.id))
		var c: Node3D = _traffic[t.id]; c.transform = pose(t); t.night = rig.night
		if c.has_method("drive"): c.drive(t, delta)
	for id: Variant in _traffic.keys():
		if seen.has(id): continue
		var c: Node3D = _traffic[id]; c.hide(); _spare.get_or_add(c.get_meta("kind"), []).append(c); _traffic.erase(id)

func set_quality(n: String) -> void:
	automatic = n == "auto"
	# A wallpaper should stay cool and quiet: Automatic never goes past High by itself.
	if automatic: n = "balanced"; governor.ceiling = 2
	if not Presets.TABLE.has(n): n = "balanced"
	preset_name = n; governor.tier = Presets.ORDER.find(n)
	preset = Presets.apply(n, get_viewport(), rig, tiles, opt.text("upscaler", "auto")); probe.active = n != "battery"; fall.quality = 0.4 if n == "battery" else 1.0; governor.target_ms = 1000.0 / float(preset.fps)
	if opt.has("scale"): get_viewport().scaling_3d_scale = opt.num("scale")

## GPU milliseconds of the last frame. Zero when the driver gives no timestamps.
func gpu_ms() -> float: return RenderingServer.viewport_get_measured_render_time_gpu(get_viewport().get_viewport_rid())
func cpu_ms() -> float:
	return RenderingServer.viewport_get_measured_render_time_cpu(get_viewport().get_viewport_rid()) + RenderingServer.get_frame_setup_time_cpu() + _script_ms

func _govern(delta: float) -> void:
	var work := maxf(gpu_ms(), cpu_ms())
	if gpu_ms() <= 0.0: work = maxf(work, delta * 1000.0 * (0.8 if delta * 1000.0 < governor.target_ms * 1.1 else 1.0))
	var vp := get_viewport(); var r := governor.observe(work, delta, vp.scaling_3d_scale, 0.45, minf(1.0, float(preset.scale) * 1.25))
	if r.has("scale"): vp.scaling_3d_scale = Presets.clamped(r.scale, vp.scaling_3d_mode)
	if r.has("tier"): preset_name = Presets.ORDER[r.tier]; preset = Presets.apply(preset_name, vp, rig, tiles, opt.text("upscaler", "auto"))

func _show_label() -> void:
	if standins.is_empty() or opt.has("no-label"):
		if _label: _label.hide()
		return
	if _label == null:
		_label = Label.new(); _label.position = Vector2(16, 12); _label.add_theme_font_size_override("font_size", 15); add_child(_label)
	_label.text = "STAND-IN: " + ", ".join(standins)
