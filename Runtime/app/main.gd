extends Node3D
## Project 992 real-time wallpaper. Order of one frame: clock, director, origin, car, camera, tiles, sky, quality.
## Far enough to be rare: the cloud maps and global light start again when the origin moves. At 8 km a position is good to half a millimetre.
const REBASE_M := 8192.0
const SkyClock := preload("res://director/sky_clock.gd")
var opt: Options
var rig := SkyRig.new()
var cam := ChaseCamera.new()
var tiles := Streamer.new()
var director: Node
var car: Node3D
var ocean: Node3D
var governor := Governor.new()
var quality := Quality.new()   # carries out what the governor or a choice asks for, unseen
var pace := Pace.new()         # even steps from uneven clock times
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
var way_back := BackOnWay.new()      # brings the car back when it has left its drive
var shown_time := 0.0        # seconds for the shaders (p992_time): starts again behind a cut, because a jump of it moves every leaf
const TIME_SOON := 3600.0; const TIME_LAST := 16384.0      # from here at the next cut; at the latest here (after that 32 bits are too coarse)
var flap := 0.0              # where the flags are in their wave, 0..TAU
var drift := Vector2.ZERO     # how far the gusts have blown (p992_drift), metres
var _off_at := -1e9
var _zone := 1e9             # minutes the Mac's clock is ahead of UTC
var _traffic := {}
var _kinds := {}
var _spare := {}
var signals := StreetSignals.new()
var bridges := BridgeShow.new()      # bascule bridges: leaves, gates, red lamps
var _label: Label
var fall := Fall.new()
var wipers := Wipers.new()
var nature: Node3D            # rt/nature: plants and ground cover of this world, or null
var resumes := 0
var _placed := ""              # the --km/--at this drive was put at already
var off_map := 0
var weather_fixed := {}       # the lab's weather; empty: the director's
var _script_ms := 0.0
var worst_ms := 0.0
var venue: Node3D              # Runtime/venue: the ten-place day, tunnels, sound, shops (null when not plugged in)
var _cam_last := Vector3.ZERO
var intro := {}                # core/wallpaper.gd's start show: {hold, lamps}; empty when none
var shadows: Node = preload("res://core/shadow_plan.gd").new()      # who throws a shadow into which light
var speed: Node = preload("res://core/speed_plan.gd").new()         # what the picture does without to be fast
var neon: Node                 # light of the signs; absent with --no-neon-light or in a city without hand-made fronts
var steady: Node = preload("res://core/steady_motion.gd").new()      # keeps the engine's record of how the cars moved
var guard: Node = preload("res://core/draw_guard.gd").new()         # no step of the drive without a drawn picture
var hitches: Node = preload("res://core/hitches.gd").new()        # what was going on in a picture that came too late
var warm: Node                 # core/warm.gd: programs of the graphics chip, built behind the first picture; absent in pictures and measurements
var skyline: Node3D            # far towers, Miami only; absent with --no-skyline
var still: RefCounted          # core/first_picture.gd: covers the view until the first picture is ready, then null
var refused := ""              # why this drive cannot be made (--at, --km, road graph and path that do not belong together); nothing moves then

## The light of signs and floodlit fronts on road, pavement and cars (Runtime/facades/godot/neon): a picture, no lamps.
func _attach_neon() -> void:
	if neon: neon.close(); neon.queue_free(); neon = null
	if opt.has("no-neon-light") or not ResourceLoader.exists("res://neon/neon_city.gd") or not tiles.source is WorldSource: return
	neon = load("res://neon/neon_city.gd").new(); neon.name = "NeonCity"; add_child(neon)
	if neon.open(tiles.source.dir) == 0: neon.queue_free(); neon = null
	if "neon" in rig and rig.neon: rig.neon.most = 0 if neon else 3      # the picture takes the place of the three lamps before the hotel fronts

## Once, for Miami. tools/plug_in.sh puts Runtime/skyline here like every other part.
func _attach_skyline() -> void:
	if skyline: skyline.queue_free(); skyline = null
	if slug != "miami" or opt.has("no-skyline"): return
	if not ResourceLoader.exists("res://skyline/skyline.gd"): push_warning("no far skyline: run tools/plug_in.sh"); return
	var code: GDScript = load("res://skyline/skyline.gd")
	if not code.can_instantiate(): push_warning("skyline did not compile"); return
	skyline = code.new(); skyline.name = "Skyline"; add_child(skyline)
	if not skyline.setup(self): skyline.queue_free(); skyline = null

func _ready() -> void:
	opt = Options.new(); quality.main = self; quality.view = get_viewport()
	preload("res://core/first_sight.gd").watch(get_tree())      # what appears has no past: no false movement in its first picture
	if opt.has("profile"): load("res://core/profile.gd").prepare(opt)
	# A second opening only asks the running copy for its window. Pictures, benchmarks and the lab take no part.
	if not (opt.has("shot") or opt.has("bench") or opt.has("profile") or opt.has("endurance") or opt.has("lab") or opt.has("selftest")) and not preload("res://core/panel.gd").claim("user://", Time.get_unix_time_from_system()):
		set_process(false); get_tree().quit(); return
	guard.main = self; add_child(guard); tiles.breathe = end_frame
	var First: GDScript = preload("res://core/first_picture.gd"); var sorry: String = First.trouble(OS.get_executable_path()) if First.shipped() else ""
	if sorry != "": set_process(false); printerr("P992 ERROR ", sorry); OS.alert(sorry, "Project 992"); get_tree().quit(2); return
	if First.is_desktop(opt): still = First.new(); still.raise(get_window(), fposmod(Time.get_unix_time_from_system() + Time.get_time_zone_from_system().bias * 60.0, 86400.0))
	for n: Node in [rig, tiles, cam, fall, wipers, bridges]: add_child(n)
	tiles.entered.connect(func(n: Node3D, t: Vector2i, lod: int) -> void:
		_street_plants(n); bridges.enter(n, t)
		if nature and lod == 0: nature.dress(n, t.x, t.y))
	way_back.main = self; add_child(way_back)
	cam.current = true
	fall.on = not opt.has("no-fall")
	if opt.has("shutter"): rig.lens.shutter = opt.num("shutter")     # motion blur, 0 = off (comparison pictures)
	if ResourceLoader.exists("res://venue/venue.gd") and not opt.has("no-venue"): venue = load("res://venue/venue.gd").new(); venue.main = self
	RenderingServer.viewport_set_measure_render_time(get_viewport().get_viewport_rid(), true)
	fixed_step = opt.num("step", 0.0)
	_set_clock()
	if opt.has("weather"): weather_fixed = load("res://core/lab.gd").sky_for(opt.text("weather"))
	set_quality(opt.text("preset", "ultra" if opt.has("shot") else "balanced"))      # pictures are taken at full quality and full size
	if opt.has("shot") and RenderingServer.get_video_adapter_name().contains("llvmpipe"): RenderingServer.directional_soft_shadow_filter_set_quality(RenderingServer.SHADOW_QUALITY_SOFT_HIGH)      # the sun's soft edges are 8 random points a pixel; the Mac's upscaler averages them over many pictures, a still of twelve drawn here shows them as grain on the paint
	car = _part("res://vehicle/car.tscn", "res://standin/car.gd", "car"); add_child(car)
	if not opt.has("ssr-on-car") and car.has_method("no_ssr"): car.no_ssr(rig.world_env.compositor)      # a lit sign found on the screen for half a panel tore off in the middle of it; the car takes its reflections from the probes
	ocean = _part("" if opt.has("no-ocean") else "res://ocean/ocean.tscn", "res://standin/ocean.gd", "ocean"); add_child(ocean); _guard_sea()
	_load_traffic(); car.add_to_group("agents")
	_link_worlds()
	var capture := opt.has("shot") or opt.has("bench") or opt.has("profile") or opt.has("endurance"); var installed := WorldSource.installed(opt.text("world-root"))
	var first: String = "miami" if installed.is_empty() else installed[0]
	open_world(opt.text("world", first if capture or opt.has("time") else Places.scheduled(_clock().second_of_day, installed)))
	if refused != "":
		set_process(false); printerr("P992 ERROR ", refused)
		if First.shipped() and not opt.has("selftest"): OS.alert("Files of Project 992 are missing or damaged. Please install the app again.", "Project 992")
		get_tree().quit(2); return
	if venue: add_child(venue)
	var helper: Node = load("res://core/profile.gd" if opt.has("profile") else "res://core/capture.gd" if opt.has("shot") or opt.has("bench") else "res://core/endurance.gd" if opt.has("endurance") else "res://core/wallpaper.gd").new(); helper.set("main", self)
	if not capture:
		if opt.has("world"): helper.settings.values.place = slug
		AudioServer.set_bus_mute(0, not helper.settings.values.audio)
		if not opt.has("preset"): set_quality(helper.settings.values.preset)
		if helper.settings.state.has(slug): director.load_state(helper.settings.state[slug]); _placed = ""; resume_after_gap()      # --km and --at win over the place kept from the last time
	add_child(helper)
	if ResourceLoader.exists("res://cast/cast.gd") and not opt.has("no-cast"): var cast: Node = load("res://cast/cast.gd").new(); cast.main = self; add_child(cast)
	if not capture: var party := Party.new(); party.main = self; add_child(party)      # a birthday, if a file in the app's own folder names one
	if not opt.has("no-holiday"): var days := Holiday.new(); days.main = self; add_child(days)      # the season's lights, by the date
	shadows.main = self; add_child(shadows); speed.main = self; add_child(speed); steady.main = self; add_child(steady); hitches.main = self; add_child(hitches)
	if not capture or opt.has("endurance"): warm = load("res://core/warm.gd").new(); warm.main = self; add_child(warm)
	var lab: Node = load("res://core/lab.gd").new(); lab.set("main", self); add_child(lab)

func _exit_tree() -> void: Loads.leave()

## Pause stops the simulation and the drawing; the last picture stays on the desktop.
func set_running(on: bool) -> void:
	set_process(on); RenderingServer.render_loop_enabled = on
	Engine.max_fps = Pace.limit(governor.pace()) if on else 4
	if on: resume_after_gap()

## Ends the engine's frame without drawing the scene: what was uploaded so far is sent off, and what was freed is really given back. Only while a whole place loads at once.
func end_frame() -> void:
	if RenderingServer.get_rendering_device() == null: return
	var vp := get_viewport().get_viewport_rid()
	RenderingServer.viewport_set_active(vp, false); RenderingServer.force_draw(false, 0.0); RenderingServer.viewport_set_active(vp, true)

## After sleep, a long pause or a changed clock: the drive goes on where it was, the sky and the tiles jump to now.
func resume_after_gap() -> void:
	resumes += 1; quality.hidden = true      # nobody has seen the picture before: now is the time for whatever would show
	if shown_time > TIME_SOON: shown_time = 0.0; drift = Vector2.ZERO
	if director == null: return
	director.step(0.0, _clock())
	if tiles.source is WorldSource and director.get("core"): _start_inside(tiles.source); director.step(0.0, _clock())
	_rebase(director.ego()); cam.cut(); rig.cut(); _frame(0.0, true)

func change_world(s: String, state: Dictionary) -> void:
	open_world(s)
	if refused != "": set_process(false); printerr("P992 ERROR ", refused); return      # the last good picture stays
	if not state.is_empty(): director.load_state(state); resume_after_gap()

## A part from its own track, or its stand-in when the file is absent or its script does not load: one broken track must not stop the drive.
func _part(real: String, standin: String, what: String) -> Node:
	if ResourceLoader.exists(real) and not opt.has("standins"):
		var n := (load(real) as PackedScene).instantiate() if load(real) is PackedScene else null
		if n and n.get_script() and (n.get_script() as Script).can_instantiate(): return n
		push_warning("%s does not load; using the stand-in" % real)
		if n: n.free()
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
	if opt.has("shot") or opt.has("bench") or opt.has("profile") or fixed_step > 0.0: clock_frozen = now + clock_offset - elapsed

func civil_unix() -> float:
	if clock_frozen >= 0.0: return clock_frozen + elapsed
	return Time.get_unix_time_from_system() + Time.get_time_zone_from_system().bias * 60.0 + clock_offset

## The Mac app carries its worlds inside the bundle. Their files name each other as user://worlds/..., so that folder points into the bundle.
## Renewed at every start, because the app may have moved. A world the user put there (a real folder) is left alone.
func _link_worlds() -> void:
	if OS.get_name() != "macOS": return
	var inside := OS.get_executable_path().get_base_dir().path_join("../Resources/worlds").simplify_path(); var d := DirAccess.open(inside)
	if d == null: return
	DirAccess.make_dir_recursive_absolute("user://worlds"); var u := DirAccess.open("user://worlds")
	for w in d.get_directories():
		if u.is_link(w): u.remove(w)
		if not u.dir_exists(w): u.create_link(inside.path_join(w), w)

func open_world(s: String) -> void:
	slug = s; refused = ""; _placed = ""
	var src: Object = null if opt.has("standins") else WorldSource.find(slug, opt.text("world-root"))
	var i: Array = Places.INFO.get(slug, ["", 25.8, -80.1, -5.0])
	place = {"lat": i[1], "lon": i[2], "utc_offset_hours": i[3], "sea_level": 0.0}
	if src: place.merge(src.info, true)
	elif not "world" in standins: standins.append("world")
	if src == null and OS.has_feature("p992app") and not opt.has("standins"): refused = "the city %s is not in the app" % slug; return
	if src == null: src = StandinWorld.new()
	if nature: nature.queue_free(); nature = null
	if src is WorldSource and not opt.has("no-nature") and ResourceLoader.exists("res://nature/nature_world.gd") and DirAccess.dir_exists_absolute(src.dir.path_join("nature")):
		var code: GDScript = load("res://nature/nature_world.gd")
		if code.can_instantiate() and FileAccess.file_exists("res://nature_assets/species.json"):
			nature = code.new(); add_child(nature)
			if not nature.setup(src.dir.path_join("nature")): nature.queue_free(); nature = null
			else: nature.set_quality(quality.leaves())
	var cars: GDScript = load("res://vehicle/traffic.gd") if ResourceLoader.exists("res://vehicle/traffic.gd") else null
	if cars and cars.get("plate_style") != null: cars.set("plate_style", {"norway": 1, "iceland": 1, "swiss-alps": 1, "amalfi": 1, "elysium": 1, "tokyo": 2, "dubai": 3}.get(slug, 0))
	tiles.start(src)
	if director: director.queue_free()
	director = null
	# The real director needs only a road graph; it can drive on the stand-in ground while tiles are being built.
	var brain: GDScript = null if opt.has("standins") or not ResourceLoader.exists("res://director/director.gd") else load("res://director/director.gd")
	if brain and brain.graph_file(slug, src.dir if src is WorldSource else "") != "": director = brain.new()
	else:
		director = (load("res://standin/director.gd") as GDScript).new()
		if not "director" in standins: standins.append("director")
	add_child(director); quality.renew()
	var ready: Variant = director.setup({"slug": slug, "world_dir": src.dir if src is WorldSource else "", "world": src.info, "seed": int(opt.num("seed", 992)), "civil_unix": civil_unix(), "keep": not (opt.has("shot") or opt.has("bench") or opt.has("profile") or opt.has("lab")), "state_dir": "user://state"})
	if ready is bool and not ready: refused = director.failed; return      # never a free drive on a graph the path was not made for
	if src is WorldSource and director.get("core"): _start_inside(src)
	elif opt.has("at") or opt.has("km"): refused = "--at and --km need a built world with a road graph; there is none for %s" % slug
	if refused != "": return
	_attach_skyline(); _attach_neon()
	director.step(0.0, _clock())
	origin = PackedFloat64Array([0.0, 0.0, 0.0]); _rebase(director.ego(), true)
	cam.cut(); rig.cut(); _frame(0.0, true); _show_label()

## Put the car on a road with ground under it: at --km=12.3 (along the set drive) or --at=x,z (the nearest point of the set drive within 200 m; in a
## world without a set drive the nearest road), else where it is if that is built, else on the built road farthest from any gap.
func _start_inside(src: WorldSource) -> void:
	var g: Object = director.core.graph; var e: Dictionary = director.ego(); var at := Vector2(e.x, e.z); var way := SetPath.of(director.core)
	var asked := opt.text("km") + "|" + opt.text("at") + "|" + slug; var again := asked == _placed and not (opt.has("shot") or opt.has("bench") or opt.has("profile")); _placed = asked      # a drive goes on where it is after a gap; pictures and measurements go to their place each time
	if (opt.has("km") or opt.has("at")) and not again:
		if opt.has("km"):
			if way == null: refused = "--km needs a set drive; %s has none" % slug; return
			var there := way.at_km(opt.num("km")) if opt.text("km").is_valid_float() else {}
			if there.is_empty(): refused = "--km=%s is not on the set drive of %s, which is %.2f km long" % [opt.text("km"), slug, way.length / 1000.0]; return
			_start_on(there); return
		var q := opt.text("at").split(",")
		if q.size() != 2 or not q[0].is_valid_float() or not q[1].is_valid_float(): refused = "--at=%s is not two numbers x,z" % opt.text("at"); return
		at = Vector2(float(q[0]), float(q[1]))
		if way:
			var near_way := way.nearest(at.x, at.y)
			if near_way.is_empty(): refused = "--at=%s is more than %d m from the set drive of %s" % [opt.text("at"), int(SetPath.REACH), slug]; return
			_start_on(near_way); return
	elif FileAccess.file_exists("res://director/paths/%s.json" % slug) and src.depth(at.x, at.y) > 0: return      # the director starts on its set path
	elif src.depth(at.x, at.y) >= 2: return
	else: at = src.middle()
	var best := -1; var best_s := 9.0; var near := 1e9
	for k: int in g.edges_near(at.x, at.y, 400.0):
		if g.edge_len[k] < 40.0 or g.edge_class[k] > 11: continue
		var lane: int = g.edge_lane0[k] + g.edge_lanes[k] / 2
		for i in int(g.edge_len[k] / 10.0) - 1:
			var p: Vector3 = g.pos(lane, 10.0 + i * 10.0); var d := Vector2(p.x, p.z).distance_to(at)
			if d < near: near = d; best = k; best_s = 10.0 + i * 10.0
	if best < 0:
		if opt.has("at"): refused = "--at=%s: no road of %s within 400 m" % [opt.text("at"), slug]
		else: push_warning("no road near %s" % at)
		return
	_start_on({"edge": best, "s": best_s})

func _start_on(there: Dictionary) -> void:
	var st: Dictionary = director.save_state(); st.edge = there.edge; st.s = there.s
	if there.has("i"): st.path_i = there.i
	director.load_state(st)

## Where the car really is: position, kilometre and street of the set drive, and its height over the drawn road (more than 0.5 m is an error line).
func whereabouts() -> Dictionary:
	var e: Dictionary = director.ego(); var out := {"x": snappedf(e.x, 0.1), "y": snappedf(e.y, 0.01), "z": snappedf(e.z, 0.1), "km": -1.0, "street": "", "above_road_m": NAN}
	var way := SetPath.of(director.core) if director.get("core") else null; var there := way.nearest(e.x, e.z) if way else {}
	if not there.is_empty(): out.km = snappedf(there.km, 0.01); out.street = way.street(there.km)
	var t := Vector2i(floori(e.x / tiles.tile_size), floori(e.z / tiles.tile_size))
	if tiles.loaded.has(t) and tiles.source is WorldSource: out.above_road_m = snappedf(SetPath.gap(tiles.loaded[t].node, Vector3(e.x - origin[0], e.y - origin[1], e.z - origin[2])), 0.01)
	print("P992 at km %.2f %s, x %.1f y %.2f z %.1f, car over road %s m" % [out.km, out.street, out.x, out.y, out.z, out.above_road_m])
	if is_nan(out.above_road_m) and tiles.source is WorldSource: printerr("P992 ERROR no road is drawn under the car at x %.1f z %.1f (%s)" % [out.x, out.z, slug])
	if absf(out.above_road_m) > 0.5: printerr("P992 ERROR the car is %.2f m %s the road at x %.1f z %.1f (%s)" % [absf(out.above_road_m), "above" if out.above_road_m > 0.0 else "below", out.x, out.z, slug])
	return out

func _clock() -> Dictionary:
	var c := civil_unix()
	return {"civil_unix": c, "utc": c - (float(place.get("utc_offset_hours", 0.0)) + (1.0 if _summer(c) else 0.0)) * 3600.0, "second_of_day": fposmod(c, 86400.0), "sun_height": rig.sun_dir.y, "night": rig.night}

## Summer time of the place: without it the sky over Miami was an hour ahead of the clock from March to November.
var _dst := {}
func _summer(c: float) -> bool:
	if _dst.get("of") != slug or absf(c - _dst.at) > 600.0: _dst = {"of": slug, "at": c, "on": SkyClock.WHERE.has(slug) and SkyClock.summer_time(SkyClock.WHERE[slug][3], c)}
	return _dst.on

func _rebase(e: Dictionary, force := false) -> void:
	if not force and absf(e.x - origin[0]) < REBASE_M and absf(e.z - origin[2]) < REBASE_M: return
	var before := origin
	origin = PackedFloat64Array([snappedf(e.x, 256.0), 0.0, snappedf(e.z, 256.0)])
	tiles.rebase(origin)
	var moved := Vector3(before[0] - origin[0], 0.0, before[2] - origin[2]); _cam_last += moved
	RenderingServer.global_shader_parameter_set("p992_origin", Vector3(origin[0], origin[1], origin[2]))

## What the engine and a greeting do to the car: the tiny shake at a red lamp, and the headlamps for a moment (cast/events.gd).
const StartShow := preload("res://core/start_show.gd")
var still_body := false        # the Mac asks for less motion
var wink := 0.0                # 1: the Porsche flashes its headlamps now
static func alive_on(e: Dictionary, t: float, engine: float, still: bool, flash: float) -> void:
	e.shake = Vector3.ZERO if still or engine < 1.0 else StartShow.idle_shake(t, float(e.get("rpm", 800.0)), float(e.speed))
	if flash > 0.0: var l: Dictionary = e.lamps.duplicate() if e.get("lamps") is Dictionary else {}; l.head = 2.5 * flash; e.lamps = l

## What the weather does to the Porsche. Wing and dirt it works out itself from speed, brakes, kilometres and rain (vehicle/habits.gd).
static func weather_on(e: Dictionary, w: Dictionary) -> void:
	e.wetness = w.get("wetness", 0.0); e.rain = w.get("rain", 0.0); e.snow = w.get("snow", 0.0); e.temperature = w.get("temperature", 22.0)
	e.wipers = maxf(float(e.get("wipers", 0.0)), clampf(float(e.rain), 0.25, 1.0) if float(e.rain) > 0.1 else 0.0)      # the lab's weather has no driver to switch them on
	e.loose = 0.35 * smoothstep(9.0, 20.0, float(w.get("gust", 0.0))) * (1.0 - smoothstep(0.02, 0.15, float(e.wetness)))      # sand on dry streets in strong wind

func pose(p: Dictionary) -> Transform3D:
	return Transform3D(Basis.from_euler(Vector3(p.get("pitch", 0.0), p.yaw, p.get("roll", 0.0))), Vector3(p.x - origin[0], p.y - origin[1], p.z - origin[2]))

func _process(delta: float) -> void:
	# Summer time or another zone: the clock jumps, but no time has passed, so nothing else notices it.
	var zone := float(Time.get_time_zone_from_system().bias)
	if zone != _zone:
		var first := _zone > 1e8; _zone = zone
		if not first and clock_frozen < 0.0: resume_after_gap()
	_frame(fixed_step if fixed_step > 0.0 else pace.step(delta), false)
	way_back.watch(delta)
	if automatic: _govern(delta)

func _frame(delta: float, eager: bool) -> void:
	var started := Time.get_ticks_usec()
	elapsed += delta
	var held: bool = intro.get("hold", false)
	director.step(0.0 if held and director.get("core") == null else delta, _clock())      # the stand-in has no car to hold by itself
	var e: Dictionary = director.ego()
	if intro.has("lamps"): e.lamps = intro.lamps
	if held: e.speed = 0.0; e.accel = 0.0
	alive_on(e, elapsed, float(intro.get("engine", 1.0)), still_body, wink)
	if venue and venue.is_inside_tree(): venue.place_ego(e)
	var w: Dictionary = weather_fixed if not weather_fixed.is_empty() else director.weather()
	if not eager and not (venue and venue.in_passage()) and tiles.source is WorldSource and tiles.source.depth(e.x, e.z) == 0 and elapsed - _off_at > 10.0:      # not in every frame: loading everything again freezes the picture
		_off_at = elapsed
		off_map += 1; print("P992 left the built area at ", snappedf(e.x, 1.0), ", ", snappedf(e.z, 1.0)); resume_after_gap(); return
	_rebase(e)
	rig.update(_clock().utc, float(place.lat), float(place.lon), w, delta)
	e.night = maxf(rig.night, rig.car_lamps); weather_on(e, w)
	car.transform = pose(e); if "eye" in car: car.eye = rig.kcd_to_picture() / 1000.0
	if car.has_method("drive"): car.drive(e, delta)
	_place_traffic(delta)
	cam.look_round(self, delta)
	cam.follow(car.transform, e.speed, e.get("accel", 0.0), delta)
	if venue and venue.is_inside_tree(): venue.frame(e, w, delta)
	var c := cam.global_position; var ambient := rig.grey_card()
	fall.follow(cam, Vector3(c.x + origin[0], c.y + origin[1], c.z + origin[2]), (c - _cam_last) / maxf(delta, 0.001) if delta > 0.0 else Vector3.ZERO, w, ambient, delta); _cam_last = c
	wipers.follow(self, cam, w, delta)
	tiles.update(e.x, e.z, director.route_ahead(maxf(900.0, float(e.speed) * 45.0), 96.0), eager)
	if neon: neon.follow(cam.global_position, -cam.global_basis.z, origin, rig.night, delta)
	if skyline: skyline.follow(origin, tiles.loaded, delta)   # same origin as the tiles; a loaded tile hides its far towers
	signals.update(director, origin, get_tree(), delta)
	bridges.update(director, origin, car.position, delta)
	if nature: nature.follow(cam, origin, eager)     # at a start or jump: load everything near before the first picture
	if eager: end_frame()
	rig.travel(car.position, director.route_ahead(260.0, 10.0), origin, delta)
	if "world" in standins: rig.standin_lamps(car.position, director.route_ahead(1500.0, 20.0), origin)
	if ocean.has_method("set_state"):
		_guard_sea()
		ocean.set_state({"time": elapsed, "level": place.get("sea_level", 0.0), "wind": Vector2(w.get("wind_x", 0.0), w.get("wind_z", 0.0)), "wetness": w.get("wetness", 0.0), "sun_dir": rig.sun_dir,
			"camera": cam.global_position, "origin_x": origin[0], "origin_y": origin[1], "origin_z": origin[2]})
	shown_time = fmod(shown_time + delta, TIME_LAST); flap = fposmod(flap + delta * (1.5 + 0.9 * Vector2(w.get("wind_x", 0.0), w.get("wind_z", 0.0)).length()), TAU)
	drift = Vector2.ZERO if shown_time < delta else drift + (rig._wind as Vector2) * delta * 0.9; RenderingServer.global_shader_parameter_set("p992_drift", drift)
	RenderingServer.global_shader_parameter_set("p992_time", shown_time); RenderingServer.global_shader_parameter_set("p992_flap", flap)
	quality.step(delta)
	_script_ms = (Time.get_ticks_usec() - started) / 1000.0
	if not eager: worst_ms = maxf(worst_ms, _script_ms)

## Traffic cars are loaded once at the start and reused, so a new car never costs a frame.
func _load_traffic() -> void:
	var dir := "res://vehicle/traffic"
	if not opt.has("standins") and DirAccess.dir_exists_absolute(dir):
		for f in ResourceLoader.list_directory(dir):
			if f.ends_with(".tscn") or f.ends_with(".scn"): _kinds[f.get_basename()] = load(dir.path_join(f))
	# Every model once, behind the first picture: a new kind on the road costs neither a file nor a look into the graphics chip.
	var car_code: Variant = load("res://vehicle/traffic.gd") if ResourceLoader.exists("res://vehicle/traffic.gd") else null
	if not _kinds.is_empty() and car_code and car_code.has_method("prepare"):
		for f in ResourceLoader.list_directory("res://vehicle/assets/traffic"): if f.ends_with(".glb"): car_code.prepare(f.get_basename())

func _traffic_car(kind: String, id: int) -> Node3D:
	var free: Array = _spare.get(kind, [])
	if not free.is_empty():
		var old: Node3D = free.pop_back(); old.show(); return old
	var n: Node3D
	if _kinds.has(kind): n = (_kinds[kind] as PackedScene).instantiate()
	else:
		if not "traffic cars" in standins: standins.append("traffic cars")
		n = (load("res://standin/car.gd") as GDScript).new(); n.set("paint", Color.from_hsv(0.6, 0.1, 0.15 + 0.12 * (absi(id) % 6)))
	n.set_meta("kind", kind); n.add_to_group("agents"); add_child(n); return n

func _place_traffic(delta: float) -> void:
	var seen := {}
	for t: Dictionary in director.traffic() if not opt.has("no-traffic") else []:
		seen[t.id] = true
		if not _traffic.has(t.id): _traffic[t.id] = _traffic_car(t.kind, hash(t.id))
		if venue and venue.is_inside_tree(): venue.settle(t)
		var c: Node3D = _traffic[t.id]; c.transform = pose(t); t.night = maxf(rig.night, rig.car_lamps)
		if c.has_method("drive"): c.drive(t, delta)
	for id: Variant in _traffic.keys():
		if seen.has(id): continue
		var c: Node3D = _traffic[id]; c.hide(); _spare.get_or_add(c.get_meta("kind"), []).append(c); _traffic.erase(id)

## Trees that belong to a tile stand in a plant field of their own (worldgen's tile.gd). It must choose levels with the same detail factor that
## the plant shaders fade with (nature_lod), or a level fades to a cloud of dots with no other level behind it.
var _tile_field: Node3D
func _street_plants(tile: Node3D = null) -> void:
	var known := is_instance_valid(_tile_field)
	if tile:
		if known: return
		var f: Variant = tile.get("field")
		if not is_instance_valid(f) or not (f as Object).has_method("set_lod"): return
		_tile_field = f
	elif not known: return
	_tile_field.call("set_lod", quality.leaves())

## By name at once; "auto" hands over to the governor, which goes on where it was last time. While it governs, "battery" (heat, battery, Low Power Mode) is a ceiling and is
## reached by the same slow slides, and so is the way back.
func set_quality(n: String) -> void:
	var governed := automatic; automatic = n == "auto" or governed and n == "battery" and not opt.has("preset")
	governor.refresh_hz = maxf(DisplayServer.screen_get_refresh_rate(), 0.0); pace.refresh = 1.0 / governor.refresh_hz if governor.refresh_hz > 20.0 else 1.0 / 60.0
	if automatic:
		# A wallpaper should stay cool and quiet: Automatic never goes past High by itself.
		governor.ceiling = 0 if n == "battery" else 2
		if governed:
			if governor.tier > governor.ceiling: _climb(Presets.rung_of(governor.ceiling))
			return
		governor.recall(GOVERNOR_FILE if not opt.has("shot") else "", _situation()); n = Presets.ORDER[governor.tier]
	elif not Presets.TABLE.has(n): n = "balanced"
	preset_name = n; preset = Presets.TABLE[n]
	if not automatic: governor.tier = Presets.ORDER.find(n)
	governor.target_ms = 1000.0 / float(preset.fps); governor.pace_ms = 0.0; Engine.max_fps = Pace.limit(governor.target_ms); tiles.budget_mb = preset.mb; tiles.engine_mb = preset.graphics
	quality.jump(n, opt.text("upscaler", "auto"))
	if automatic: _climb(governor.rung); quality.hidden = true
	if opt.has("msaa"): get_viewport().msaa_3d = {"2": Viewport.MSAA_2X, "4": Viewport.MSAA_4X}.get(opt.text("msaa"), Viewport.MSAA_DISABLED)
	if opt.has("scale"): get_viewport().scaling_3d_scale = opt.num("scale"); quality.keep()

func _climb(rung: int) -> void:
	governor.rung = rung; governor.tier = Presets.tier_of(rung); preset_name = Presets.ORDER[governor.tier]; preset = Presets.TABLE[preset_name]; tiles.budget_mb = preset.mb; tiles.engine_mb = preset.graphics; quality.glide(rung)

## GPU milliseconds of the last frame. Zero when the driver gives no timestamps.
func gpu_ms() -> float: return RenderingServer.viewport_get_measured_render_time_gpu(get_viewport().get_viewport_rid())
func cpu_ms() -> float:
	return RenderingServer.viewport_get_measured_render_time_cpu(get_viewport().get_viewport_rid()) + RenderingServer.get_frame_setup_time_cpu() + _script_ms

const GOVERNOR_FILE := "user://governor_2.cfg"      # a new name: the old file kept the lowest rung, learned with faults that are gone
var covered := false          # core/wallpaper.gd: the black of the start show lies over the picture
func _situation() -> String: return Governor.situation(rig.night, float((weather_fixed if not weather_fixed.is_empty() else director.weather() if director else {}).get("wetness", 0.0)))
var _heat_in := 0.0
func _govern(delta: float) -> void:
	_heat_in -= delta
	if _heat_in <= 0.0: _heat_in = 10.0; governor.heat = int(maxf(0.0, Mac.ask(Mac.THERMAL))); if resumes > 0 or elapsed > 60.0: governor.remember(GOVERNOR_FILE, _situation())
	governor.covered = covered; quality.covered = covered; governor.waiting = quality.waiting(); governor.arriving = quality.late and not quality.settled()
	var scale := get_viewport().scaling_3d_scale; var r := governor.observe(governor.cost(gpu_ms(), cpu_ms(), delta * 1000.0), delta, scale, Presets.least(quality.width()), 1.0)
	quality.late = governor.pressed; quality.rush = governor.pressed and governor.far_over
	if r.has("scale"): quality.resize(r.scale, r.scale < scale)
	if r.has("rung"): _climb(r.rung)
	if r.has("pace"): Engine.max_fps = Pace.limit(governor.pace())

## The sea's textures exist only after its first pass on the graphics chip. A material given one before that cannot be drawn and can crash
## the engine, so it gets them, and becomes visible, when all of them are real.
var _sea := {}
func _guard_sea() -> void:
	if ocean.get("_gpu") == null: return
	var mat: ShaderMaterial = ocean.mat; var names := {"disp": ocean._disp, "slope": ocean._slope, "shore": ocean._state, "foam": ocean._foam, "drift": ocean._drift, "wake": ocean._wake}
	var ready: bool = ocean._gpu.ready and names.values().all(func(t: Texture) -> bool: return t.texture_rd_rid.is_valid())
	if ready and _sea.get("on", false): return
	for n: String in names: mat.set_shader_parameter(n, names[n] if ready else null)
	_sea.on = ready; ocean.visible = ready

func _show_label() -> void:
	if standins.is_empty() or opt.has("no-label"):
		if _label: _label.hide()
		return
	if _label == null:
		_label = Label.new(); _label.position = Vector2(16, 12); _label.add_theme_font_size_override("font_size", 15); add_child(_label)
	_label.text = "STAND-IN: " + ", ".join(standins)
