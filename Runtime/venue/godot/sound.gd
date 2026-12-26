extends Node
## The synthesised library (Audio/API.md) played by what the drive really does: engine by revolutions and load, tyres by surface and water, wind,
## rain, the place at this hour, passing cars, events, and the room of the tunnel. Meant for a wallpaper: quiet, slow to change, nothing sudden.
const DIR := "res://venue/assets/sounds/"
const LEVEL := {"engine": -9.0, "road": -4.0, "weather": -5.0, "place": -2.0, "sea": -2.0, "events": -7.0}      # dB of each bus against the master
const CITY := ["miami", "dubai", "new-york", "tokyo", "nocturne"]
const HOURS := [0.42, 0.34, 0.3, 0.28, 0.32, 0.45, 0.68, 0.95, 1.0, 0.92, 0.88, 0.9, 0.95, 0.94, 0.94, 0.97, 1.0, 1.0, 0.97, 0.9, 0.82, 0.74, 0.64, 0.52]   # as in director/world_director.gd
## Streets of Miami where people sit and stroll, in world metres (x, z): [area, how busy, busiest hour, music through the walls at night].
const STREETS := [[Rect2(2930, -1260, 340, 1540), 1.0, 21.5, 1.0], [Rect2(-3860, -3450, 260, 1260), 0.7, 21.0, 0.6], [Rect2(-3260, 600, 460, 1550), 0.5, 18.5, 0.15], [Rect2(3300, -4100, 480, 2900), 0.35, 19.0, 0.2], [Rect2(-2800, -500, 330, 700), 0.4, 17.0, 0.0]]
const TOWERS := Rect2(-3420, -1050, 960, 3150)          # downtown and Brickell: house fronts throw the sound back
## What moves and is heard from where it is: kind -> [loop, full loudness within so many metres, silent beyond, gain, speed of the loop]. Everything not named is an ordinary car.
const MOTORS := {"car": ["veh_petrol", 5.0, 80.0, 1.8, 1.0], "city_bus": ["veh_diesel", 5.0, 90.0, 1.8, 1.0], "coach": ["veh_diesel", 5.0, 90.0, 1.8, 1.0], "box_truck": ["veh_diesel", 5.0, 90.0, 1.8, 1.0], "delivery_van": ["veh_diesel", 5.0, 80.0, 1.6, 1.1],
	"motorcycle": ["veh_moto", 6.0, 160.0, 1.5, 1.0], "scooter": ["veh_moto", 3.0, 60.0, 0.7, 1.5], "exotic_mid": ["veh_exotic", 7.0, 180.0, 1.0, 1.0], "exotic_gt": ["veh_exotic", 7.0, 180.0, 1.0, 0.9], "exotic": ["veh_exotic", 7.0, 180.0, 1.0, 1.0], "wedge": ["veh_exotic", 7.0, 180.0, 1.0, 1.1], "hyper": ["veh_exotic", 7.0, 180.0, 1.0, 1.15],
	"gt": ["veh_exotic", 7.0, 180.0, 1.0, 0.9], "roadster": ["veh_exotic", 6.0, 160.0, 0.9, 1.0], "classic": ["veh_petrol", 7.0, 120.0, 1.3, 0.8], "speaker": ["speaker_music", 7.0, 130.0, 0.8, 1.0],
	"helicopter": ["heli_loop", 80.0, 1400.0, 1.9, 1.0], "seaplane": ["prop_loop", 70.0, 1000.0, 1.5, 1.0], "airship": ["prop_loop", 30.0, 500.0, 0.4, 0.7], "airboat": ["prop_loop", 45.0, 700.0, 1.5, 1.15], "airliner": ["jet_loop", 200.0, 3000.0, 1.6, 1.0],
	"train_engine": ["train_engine", 30.0, 700.0, 1.6, 1.0], "train_wheels": ["train_wheels", 22.0, 500.0, 1.5, 1.0], "metro": ["metro_loop", 16.0, 260.0, 1.2, 1.0], "bell": ["crossing_bell", 14.0, 260.0, 1.1, 1.0], "skid": ["skid_loop", 14.0, 300.0, 1.3, 1.0],
	"boat_speed": ["boat_loop", 40.0, 700.0, 1.6, 1.0], "boat_yacht": ["veh_diesel", 14.0, 260.0, 0.6, 0.7], "boat_fishing": ["veh_diesel", 14.0, 260.0, 0.7, 0.8], "boat_ferry": ["veh_diesel", 25.0, 400.0, 0.7, 0.6], "boat_big_ferry": ["veh_diesel", 25.0, 400.0, 0.7, 0.5]}
const NO_WHEELS := ["helicopter", "seaplane", "airship", "airboat", "airliner", "speaker", "train_engine", "train_wheels", "metro", "bell", "skid"]
const SILENT := ["drone", "balloon", "boat_longship"]
const SIREN := [40.0, 520.0, 1.0]       # near by held at 3 dB over its file, gone at 520 m; a real one would be 30 dB over the engine, this one stays about 6
const MOST := 12                         # moving things heard at once, the traffic's nearest five among them
const LINING := {"tokyo": "ir_tiled", "new-york": "ir_tiled", "nocturne": "ir_brick", "norway": "ir_rock", "iceland": "ir_rock", "amalfi": "ir_rock", "elysium": "ir_rock", "dubai": "ir_steel"}
## Event id contains the word -> [sound, gain]. Only what would be heard from the road and does not move (cars, sirens, boats and aircraft: MOTORS); wrecks bang by themselves (cast/events.gd, bangs), fireworks and thunder come from cast/heavens.gd.
const CUES := [["villain_chase", "supercar_overtake", 0.6], ["waterspout", "thunder_roll", 0.4], ["flamingos", "wing_flap_far", 0.6],
	["steam_train", "train_horn", 0.8], ["freight_train", "evt_train_pass", 1.0], ["train_passes", "evt_train_pass", 1.0], ["metro", "evt_train_pass", 0.6], ["ghost_tram", "rail_joint_clack", 0.7],
	["ferry", "ship_horn_far", 0.7], ["boat_aground", "ship_horn_far", 0.6], ["seabirds", "gulls_far", 1.0], ["bird_flock", "wing_flap_far", 0.6], ["pigeons", "wing_flap_far", 1.0], ["flamingos", "wing_flap_far", 0.6], ["elysium_birds", "wing_flap_far", 0.8],
	["whale", "whale_breath", 0.9], ["orca", "whale_breath", 0.9], ["dolphins", "whale_breath", 0.4], ["clock_strikes", "clock_strike", 0.9], ["powder_slide", "avalanche_rumble", 0.6], ["glacier_calves", "avalanche_rumble", 0.8], ["cab_gridlock", "car_horn_far", 0.6]]
const ECHO := ["engine", "road", "events"]
var main: Node3D
var venue: Node3D
var list := {}
var volume := 0.5                    # the user's choice, 0..1
var muted := true
var quiet := 1.0                     # the reactions' wish (core/wallpaper.gd)
var engine_share := 1.0              # 0: the start show has not let the engine catch yet
var held := false                    # paused or covered
var live := false                    # false: no player, no stream, no bus, no effect exists
var _level := 0.0                    # the switch, 0..1, faded in _process
var _rest := 0.0                     # seconds since it fell silent
var _slow := true                    # opens over four seconds the first time
var _amp := AudioEffectAmplify.new() # glides between two values inside the engine; a bus volume jumps
var _lim := AudioEffectHardLimiter.new()
var _ring := 0.0                     # seconds the echo is still kept after the last tunnel
var _singles: Array = []             # [player, seconds left]
var _soon: Array = []                # once() calls whose file is still being read
var _asked := {}
var scene := {}                      # what was last played, for tests
var _voice := {}                     # id -> {node, gain, idle}
var _engine: Array = []
var _stream := {}
var _want := {}
var _gear := 1
var _cut := 0.0
var _load := 0.0
var _was_load := 0.0
var _lift := 9.0
var _blip := 0.0
var _worked := 0.0
var _rpm := 900.0
var _tunnel := 0.0
var _started := false
var _movers := {}                    # key -> Mover
var _ear := Vector3.INF              # the camera in world metres, and how it moves
var _ear_v := Vector3.ZERO
var _heard := {}
var _reverb := AudioEffectReverb.new()
var _rng := RandomNumberGenerator.new()
var _wait := {}
var _soft := 0.0
var _decks := {}                     # sound_decks_<place>.json
var _decks_of := ""
var _under := 0.0                    # 0..1 below a bridge deck
var _walls := 0.0                    # 0..1 between towers
var _clear := 7.0
var _joint := 0.0
var _span := 0.0
var _over := Vector2(0.0, 7.0)
var _look := 0
var _sea := {"d": [], "bay": [], "dir": 0, "sea": 9999.0, "water": 9999.0, "to": Vector2.ZERO}
var _pan := AudioEffectPanner.new()

func _ready() -> void:
	set_process(false)
	if not FileAccess.file_exists(DIR + "list.json"): return
	list = JSON.parse_string(FileAccess.get_file_as_string(DIR + "list.json"))
	for id: String in list: if String(list[id].kind).begins_with("engine") and list[id].has("rpm") and list[id].get("loop", false): _engine.append(id)

## Buses and effects exist only while something is heard. Off, the engine has nothing to mix.
func _open() -> void:
	live = true; _level = 0.0; _rest = 0.0; _amp.volume_db = -80.0; _lim.ceiling_db = -3.0; _reverb.dry = 1.0; _reverb.wet = 0.0; _ring = 0.0; _ear = Vector3.INF; _wait.clear(); _heard.clear()
	for b: String in LEVEL:
		var i := AudioServer.bus_count; AudioServer.add_bus(i); AudioServer.set_bus_name(i, "venue_" + b); AudioServer.set_bus_volume_db(i, LEVEL[b]); AudioServer.set_bus_send(i, "Master")
		if b in ECHO: AudioServer.add_bus_effect(i, _reverb); AudioServer.set_bus_effect_enabled(i, 0, false)
	AudioServer.add_bus_effect(AudioServer.get_bus_index("venue_sea"), _pan); AudioServer.add_bus_effect(0, _amp); AudioServer.add_bus_effect(0, _lim); AudioServer.set_bus_mute(0, false)
	var sky: Node = get_tree().get_first_node_in_group("heavens"); if sky: sky.due()      # thunder that nobody fetched while it was off
	set_process(true)

func _drop() -> void:
	for n: Node in get_children(): n.queue_free()
	_voice.clear(); _movers.clear(); _singles.clear(); _soon.clear(); _want.clear()
func _shut() -> void:
	live = false; set_process(false); AudioServer.set_bus_mute(0, true); _drop(); _stream.clear()
	for f: String in _asked: if ResourceLoader.load_threaded_get_status(f) == ResourceLoader.THREAD_LOAD_LOADED: ResourceLoader.load_threaded_get(f)
	_asked.clear()
	for k in range(AudioServer.get_bus_effect_count(0) - 1, -1, -1): if AudioServer.get_bus_effect(0, k) in [_amp, _lim]: AudioServer.remove_bus_effect(0, k)
	for i in range(AudioServer.bus_count - 1, 0, -1): if AudioServer.get_bus_name(i).begins_with("venue_"): AudioServer.remove_bus(i)

## Paused, asleep or covered by a full-screen app. The drive stands still then, but this node goes on until it is silent.
func hold(on: bool) -> void: held = on
func wanted() -> bool: return not muted and not held
func _process(delta: float) -> void:
	_settings(); var on := wanted()
	_level = move_toward(_level, 1.0 if on else 0.0, minf(delta, 0.25) / (4.0 if on and _slow else 1.2 if on else 0.5))
	if _level >= 1.0: _slow = false
	_amp.volume_db = linear_to_db(maxf(0.0001, volume * volume * 4.0 * _level * _level * quiet))
	if on or _level > 0.0:
		if _rest > 0.0: _rest = 0.0; AudioServer.set_bus_mute(0, false)      # wanted again at the last moment
		return
	if _rest == 0.0: AudioServer.set_bus_mute(0, true); _drop()      # the voices first; the amplifier that holds them down a quarter of a second later: together, the last bit of them came out at full strength
	_rest += maxf(delta, 0.001); if _rest > 0.25: _shut()

func has(id: String) -> bool: return list.has(id) and not String(list[id].kind).begins_with("impulse")
## Read in a thread, so that a new sound never holds up a picture. null: not there yet.
func _get_stream(id: String) -> AudioStream:
	if _stream.has(id): return _stream[id]
	if not has(id): return null
	var f := DIR + id + ".res"
	if not _asked.has(f): _asked[f] = true; ResourceLoader.load_threaded_request(f); return null
	var how := ResourceLoader.load_threaded_get_status(f)
	if how == ResourceLoader.THREAD_LOAD_IN_PROGRESS: return null
	_asked.erase(f); _stream[id] = ResourceLoader.load_threaded_get(f) if how == ResourceLoader.THREAD_LOAD_LOADED else null
	return _stream[id]

static func smooth(a: float, b: float, x: float) -> float: return smoothstep(a, b, x)
## Equal-power shoulders: neighbouring layers keep their sum (SoundDirector.trapezoid).
static func trapezoid(x: float, b: Array) -> float:
	if x <= b[0] or x >= b[3]: return 1.0 if x <= b[0] and b[0] == 0 else 0.0
	if x < b[1]: return sin((x - b[0]) / (b[1] - b[0]) * PI / 2.0)
	if x > b[2]: return cos((x - b[2]) / (b[3] - b[2]) * PI / 2.0)
	return 1.0

func _loop(id: String, bus: String, gain: float, rate := 1.0) -> void:
	if has(id): _want[id] = [bus, gain, rate]

func once(id: String, gain := 1.0, bus := "events", rate := 1.0, late := 0.0) -> void:
	if live and has(id) and gain >= 0.02 and _soon.size() < 40: _soon.append([id, gain, bus, rate, late])

func _play_singles(dt: float) -> void:
	for q: Array in _singles: q[1] -= dt; if q[1] <= 0.0: q[0].queue_free()      # not by `finished`: it never comes when the sound device goes away
	_singles = _singles.filter(func(q: Array) -> bool: return q[1] > 0.0); var rest := []
	for q: Array in _soon:
		q[4] -= dt; var s := _get_stream(q[0])
		if q[4] > 0.0 or s == null and q[4] > -2.0: rest.append(q); continue      # not due, or its file is still being read
		if s == null: continue
		if _singles.size() >= 14: continue
		var p := AudioStreamPlayer.new(); p.stream = s; p.bus = "venue_" + q[2]; p.volume_linear = q[1]; p.pitch_scale = q[3]; add_child(p); p.play(); _singles.append([p, float(list[q[0]].get("seconds", 30.0)) / float(q[3]) + 0.5]); scene["once"] = q[0]
	_soon = rest

func _settings() -> void:
	var s: Object = venue.settings
	if s and not main.opt.has("sound"): muted = not s.values.audio; var c: Node = venue.part("collection"); volume = c.choice.volume if c else 0.5
	else: muted = not main.opt.has("sound"); volume = main.opt.num("sound", 0.5)

func frame(e: Dictionary, w: Dictionary, delta: float) -> void:
	if list.is_empty() or delta <= 0.0: return
<<<<<<< HEAD
	_settings()
	if muted:
		if not _voice.is_empty():
			for v: Dictionary in _voice.values(): v.node.queue_free()
			_voice.clear(); _stream.clear()
			for q: Dictionary in _passing: q.node.stop(); q.id = null
			if _rare: _rare.stop()
		return
	quiet_start = minf(1.0, quiet_start + delta / 4.0); _want = {}; var dt := minf(delta, 0.1)
	AudioServer.set_bus_volume_linear(0, volume * volume * 1.6 * (0.2 + 0.8 * quiet_start))
=======
	if not live:
		_settings(); if not wanted(): return
		_open()
	if _rest > 0.0: return
	_want = {}; var dt := minf(delta, 0.1)
>>>>>>> origin/main
	var v := maxf(e.speed, 0.0); var a: float = e.get("accel", 0.0); var hour: float = main._clock().second_of_day / 3600.0
	# ---- engine: the load needed to hold or gain this speed (rolling, air, mass), then layers by revolutions and load
	var need := (a + 0.13 + 0.00042 * v * v) / maxf(1.2, 9.5 - 0.11 * v); var throttle := clampf(need + 0.13, 0.0, 1.0) * smoothstep(-0.45, -0.12, a)      # holding a speed is part load, not a lifted foot
	if _blip > 0.0: throttle = minf(1.0, throttle + 0.35)
	_load = lerpf(_load, throttle, 1.0 - exp(-dt / 0.12)); _rpm = lerpf(_rpm, clampf(e.get("rpm", 900.0), 700.0, 9200.0), 1.0 - exp(-dt / 0.05)); var gear := int(e.get("gear", 1))
	if gear > _gear and v > 3.0: _cut = 0.09; if _load > 0.45 and _rpm > 3500.0: once("engine_upshift", 0.5, "engine")
	elif gear < _gear and v > 2.0: _blip = 0.18
	_blip = maxf(0.0, _blip - dt); _gear = gear; _cut = maxf(0.0, _cut - dt); _lift = 0.0 if _load > 0.6 else _lift + dt
	if _was_load > 0.12 and _load <= 0.12 and _lift < 0.5 and _rpm > 3500.0: once("engine_crackle_" + ["a", "b", "c"][_rng.randi() % 3], 0.35, "engine")
	_was_load = _load
	# Ticking metal when the car stands still after half a minute of hard work.
	_worked = minf(120.0, _worked + dt) if _load > 0.5 else _worked; if v < 0.2 and _worked > 30.0 and _every("ticks", 240.0): once("evt_heat_ticks", 0.5, "engine"); _worked = 0.0
	if not _started:
		_started = true
		if v < 1.0: once("engine_startup", 0.55, "engine"); _soft = 1.6      # switched on while driving: the engine already runs
	_soft = maxf(0.0, _soft - dt)
	var torque := (0.45 if _cut > 0.0 else 1.0) * (1.0 - clampf(_soft / 0.6, 0.0, 1.0)); var sum := 0.0; var g := {}
	for id: String in _engine:
		var q: Dictionary = list[id]; var k := trapezoid(_rpm, q.blend_rpm) * (trapezoid(_load, q.blend_throttle) if q.has("blend_throttle") else 1.0)
		if k > 0.001: g[id] = k; sum += k * k
	for id: String in g: _loop(id, "engine", g[id] / sqrt(maxf(sum, 0.25)) * torque * (0.55 + 0.45 * _load) * engine_share, clampf(_rpm / float(list[id].rpm), 0.5, 2.0))
	# ---- tyres and wind
	var at: Vector3 = Vector3(main.origin[0], main.origin[1], main.origin[2]) + main.cam.global_position; _surroundings(at, dt, v)
	var wet := clampf(w.get("wetness", 0.0), 0.0, 1.0) * (1.0 - 0.7 * _tunnel); var snow: float = clampf(w.get("snow_road", w.get("snow", 0.0)), 0.0, 1.0) * (1.0 - _tunnel); var ref := v / 22.0; var slow := 1.0 - smooth(8.0, 13.0, v); var dry := (1.0 - 0.6 * wet) * (1.0 - snow); var rate := clampf(0.85 + 0.15 * ref, 0.8, 1.25)
	_loop("road_dry", "road", minf(1.4, pow(ref, 1.5)) * dry * sqrt(1.0 - slow), rate); _loop("road_dry_slow", "road", minf(1.0, pow(ref, 1.5) * 1.6) * dry * sqrt(slow), rate)
	_loop("road_wet", "road", minf(1.4, pow(ref, 1.8)) * sqrt(wet) * (1.0 - snow), rate); _loop("road_snow", "road", minf(1.2, pow(ref, 1.3)) * snow, rate)
	var blow := Vector2(w.get("wind_x", 0.0), w.get("wind_z", 0.0)).length(); var open := (1.0 - _tunnel) * (1.0 - 0.85 * _under)
	_loop("wind", "weather", minf(1.3, pow(ref, 2.2) * 0.8 + 0.35 * minf(1.0, blow / 12.0) * open))
	# ---- weather
	var rain := clampf(w.get("rain", 0.0), 0.0, 1.0); var heavy := smooth(0.35, 0.85, rain)
	_loop("rain_light", "weather", sqrt(rain) * sqrt(1.0 - heavy) * open); _loop("rain_heavy", "weather", sqrt(heavy) * open)
	_loop("rain_roof", "weather", 0.45 * sqrt(rain) * open * (1.0 - 0.7 * smooth(6.0, 22.0, v)))      # on the car in front of us, heard while it is slow
	if float(e.get("wipers", 0.0)) > 0.0 and _every("wiper", 1.4 / maxf(e.wipers, 0.4)): once("wiper_sweep", 0.12, "weather")
	var sky: Node = get_tree().get_first_node_in_group("heavens")      # thunder and bangs, each when its sound has travelled here from its flash (cast/heavens.gd)
	if sky: for q: Array in sky.due(): once(q[0], q[1] * open, "weather", _rng.randf_range(0.9, 1.12) if q[0] == "firework_far" else 1.0)      # a dozen shells must not be one recording
	# ---- the place: its bed by hour and season of traffic, hushed by rain; distant single sounds now and then
	var h := int(hour) % 24; var busy: float = lerpf(HOURS[h], HOURS[(h + 1) % 24], fposmod(hour, 1.0)); var slug: String = main.slug; var town := slug in CITY
	_loop("place_" + slug, "place", (sqrt(busy) if town else 0.8) * open * (1.0 - 0.35 * rain))
	if slug == "miami" and has("crowd_street"): _miami(at, hour, v, blow, rain, float(w.get("temperature", 24.0)))
	elif town and v < 6.0: _loop("indistinct_murmur", "place", 0.35 * smooth(0.55, 0.95, busy) * open * (1.0 - rain) * (1.0 - v / 6.0))
	if town and open > 0.9 and _every("horn", _rng.randf_range(90.0, 260.0) / maxf(busy, 0.3)): once("car_horn_far", 0.3)
	if slug in ["amalfi", "norway", "iceland"] and open > 0.9 and hour > 6.0 and hour < 19.5 and _every("gulls", _rng.randf_range(60.0, 200.0)): once("gulls_far", 0.35)
	if slug == "swiss-alps" and open > 0.9 and main.rig.night < 0.3 and int(Time.get_date_dict_from_unix_time(int(main.civil_unix())).month) in [5, 6, 7, 8, 9] and _every("bells", _rng.randf_range(60.0, 180.0)): once("cowbells_far", 0.5)
	# ---- tunnel: its own hum, and the room by the lining of the place whose bore we are in
	var x: float = venue.journey.inside; _tunnel = move_toward(_tunnel, smoothstep(-4.0, 14.0, x), dt / 0.5); _loop("amb_tunnel", "place", sqrt(_tunnel) * 0.8)
	var act: Dictionary = venue.journey.act
	if _tunnel > 0.0:
		var where: String = slug if act.is_empty() or act.crossed or act.b.is_empty() else act.a.slug; var ir: Dictionary = list.get(LINING.get(where, "ir_tunnel"), list.get("ir_tunnel", {})); var rt: Dictionary = ir.get("rt60_s", {}) if ir.get("rt60_s") is Dictionary else {}
		var mid: float = rt.get("mid", 1.9); var fb := pow(10.0, -3.0 * 0.0311 / mid)                 # Godot's reverb: comb feedback 0.7 + 0.28 room
<<<<<<< HEAD
		_reverb.room_size = lerpf(_reverb.room_size, clampf((fb - 0.7) / 0.28, 0.1, 0.95), minf(1.0, dt * 2.0)); _reverb.damping = clampf(1.0 - float(rt.get("high", mid * 0.7)) / mid * 0.8, 0.1, 0.9); _reverb.predelay_msec = 22.0
	_reverb.wet = 0.33 * _tunnel; _reverb.dry = 1.0 - 0.15 * _tunnel; _reverb.hipass = 0.15
	_traffic(dt); _rare_engine(dt); _events(e); _mix(dt)
	scene.merge({"rpm": _rpm, "load": _load, "speed": v, "tunnel": _tunnel, "voices": _voice.size(), "wet": wet, "rain": rain, "busy": busy, "place": slug}, true)
=======
		if _reverb.wet < 0.01: _reverb.predelay_msec = 22.0
		_reverb.room_size = lerpf(_reverb.room_size, clampf((fb - 0.7) / 0.28, 0.1, 0.95), minf(1.0, dt * 2.0)); _reverb.damping = clampf(1.0 - float(rt.get("high", mid * 0.7)) / mid * 0.8, 0.1, 0.9)
	elif _under > 0.01 or _walls > 0.01:                       # a hard low ceiling with open sides, or the street between towers: short room, first answer after the way there and back
		if _reverb.wet < 0.01: _reverb.predelay_msec = clampf(2000.0 * (_clear if _under > 0.01 else 11.0) / 340.0, 20.0, 90.0)
		var rt := lerpf(1.3, room_seconds(_clear), _under); _reverb.room_size = lerpf(_reverb.room_size, clampf((pow(10.0, -3.0 * 0.0311 / rt) - 0.7) / 0.28, 0.1, 0.95), minf(1.0, dt * 6.0)); _reverb.damping = lerpf(0.65, 0.4, _under)
	_loop("deck_above", "place", 0.8 * _under * sqrt(busy))
	_ring = 3.0 if maxf(_tunnel, maxf(_under, _walls)) > 0.001 else maxf(0.0, _ring - dt)      # three seconds for the tail, then the echo costs nothing
	for b: String in ECHO: var i := AudioServer.get_bus_index("venue_" + b); if AudioServer.is_bus_effect_enabled(i, 0) != (_ring > 0.0): AudioServer.set_bus_effect_enabled(i, 0, _ring > 0.0)
	_reverb.wet = maxf(0.33 * _tunnel, maxf(0.27 * _under, 0.05 * _walls)); _reverb.dry = 1.0 - 0.15 * _tunnel; _reverb.hipass = 0.15
	_move(delta); _events(e); _play_singles(dt); _mix(dt)
	scene.merge({"rpm": _rpm, "load": _load, "speed": v, "tunnel": _tunnel, "voices": _voice.size(), "movers": _movers.size(), "wet": wet, "rain": rain, "busy": busy, "place": slug, "under": _under, "walls": _walls, "sea_m": _sea.sea, "water_m": _sea.water}, true)

## ---- what stands around the listener
## Echo time under a deck `clear` metres above the road: the higher, the longer; the open sides swallow most of it.
static func room_seconds(clear: float) -> float: return clampf(0.55 + 0.05 * clear, 0.7, 1.4)
static func _from_line(line: Array, p: Vector3) -> Vector2:                 # distance on the ground, height of the line there
	var best := Vector2(INF, 0.0); var q := Vector2(p.x, p.z)
	for i in line.size() - 1:
		var a := Vector2(line[i][0], line[i][2]); var b := Vector2(line[i + 1][0], line[i + 1][2]); var ab := b - a; var t := clampf((q - a).dot(ab) / maxf(ab.length_squared(), 0.01), 0.0, 1.0); var d := (a + ab * t).distance_to(q)
		if d < best.x: best = Vector2(d, lerpf(line[i][1], line[i + 1][1], t))
	return best
## How far a point is under a deck (0..1) and the metres of air above it.
static func overhead(decks: Array, p: Vector3) -> Vector2:
	var out := Vector2(0.0, 7.0)
	for k: Dictionary in decks:
		var f: Array = k.line[0]
		if absf(f[0] - p.x) > 260.0 or absf(f[2] - p.z) > 260.0: continue
		var d := _from_line(k.line, p); var c := (1.0 - smoothstep(k.half - 1.0, k.half + 2.5, d.x)) * smoothstep(2.0, 3.5, d.y - p.y) * (1.0 - smoothstep(12.0, 20.0, d.y - p.y))
		if c > out.x: out = Vector2(c, d.y - p.y)
	return out
## The bridge deck a point runs on: metres between its joints, or 0.
static func joints(decks: Array, p: Vector3) -> float:
	for k: Dictionary in decks:
		var f: Array = k.line[0]; var l: Array = k.line[-1]; var reach := float(k.metres) + 200.0
		if minf(absf(f[0] - p.x), absf(l[0] - p.x)) > reach or minf(absf(f[2] - p.z), absf(l[2] - p.z)) > reach: continue
		var d := _from_line(k.line, p)
		if d.x < k.half and absf(d.y - p.y) < 1.6: return float(k.span) if k.get("span") != null else 30.0
	return 0.0

func _surroundings(at: Vector3, dt: float, v: float) -> void:
	if _decks_of != main.slug:
		_decks_of = main.slug; _decks = {}; var f: String = (get_script() as Script).resource_path.get_base_dir().path_join("sound_decks_%s.json" % _decks_of)
		if FileAccess.file_exists(f): _decks = JSON.parse_string(FileAccess.get_file_as_string(f))
	var road: float = main.car.global_position.y + float(main.origin[1]) if main.car else at.y - 1.5
	if not _decks.is_empty():
		var here := Vector3(at.x, road, at.z); _look += 1
		if _look % 2 == 0: _over = overhead(_decks.over, here); if _over.x > 0.1: _clear = _over.y
		if _look % 15 == 0: _span = joints(_decks.on, here)
		_under = move_toward(_under, _over.x, dt / 0.25); var span := _span if v > 4.0 else 0.0
		if span > 0.0:
			_joint += v * dt
			if _joint > span: _joint = fposmod(_joint, span); once("deck_joint_thump", clampf(v / 24.0, 0.2, 1.0) * _rng.randf_range(0.35, 0.6), "road", clampf(v / 20.0, 0.4, 1.8))
		else: _joint = 0.0
	_walls = move_toward(_walls, 1.0 if main.slug == "miami" and TOWERS.has_point(Vector2(at.x, at.z)) else 0.0, dt / 3.0)
	# Water: the sea's own depth map, one direction per picture; a full turn takes half a second.
	var sea: Object = main.ocean
	if sea == null or sea.get("_bed_im") == null or not sea.has_method("_px"): _sea.sea = 9999.0; _sea.water = 9999.0; return
	if _sea.d.is_empty(): _sea.d.resize(16); _sea.d.fill(9999.0); _sea.bay = _sea.d.duplicate()
	var k: int = _sea.dir; var u := Vector2.from_angle(k * TAU / 16.0); var p := Vector2(at.x, at.z); var level: float = main.place.get("sea_level", 0.0); _sea.d[k] = 9999.0; _sea.bay[k] = 9999.0
	for m: float in [15.0, 30.0, 50.0, 75.0, 110.0, 150.0, 200.0, 260.0, 330.0, 420.0, 540.0]:
		var c := _water(sea, p + u * m)
		if c.x > level - 0.25: continue
		if _sea.bay[k] > 9000.0: _sea.bay[k] = m
		if c.y > 0.5: _sea.d[k] = m; break
	_sea.dir = (k + 1) % 16
	if k == 15:
		_sea.sea = _sea.d.min(); _sea.water = _sea.bay.min(); var to := Vector2.ZERO
		for i in 16: if _sea.d[i] < 9000.0: to += Vector2.from_angle(i * TAU / 16.0) / float(_sea.d[i])
		_sea.to = to.normalized()

## Height of the ground and share of open sea at a place, from the two maps of ocean.gd.
static func _water(sea: Object, p: Vector2) -> Vector2: return Vector2((sea.call("_px", sea.get("_bed_im"), p) as Color).r, (sea.call("_px", sea.get("_open_im"), p) as Color).g if sea.get("_open_im") != null else 0.0)

## Loudness of the surf at a distance: the near recording fades into the far one. Returns [near, far].
static func surf(metres: float, wind: float) -> Vector2:
	if metres > 9000.0: return Vector2.ZERO
	var near := 1.0 - smoothstep(90.0, 220.0, metres); var swell := 0.55 + 0.45 * minf(1.0, wind / 12.0)
	return Vector2(sqrt(near) * minf(1.0, pow(45.0 / maxf(metres, 1.0), 0.6)), sqrt(1.0 - near) * minf(0.8, pow(200.0 / metres, 1.3)) * (1.0 - smoothstep(480.0, 620.0, metres))) * swell
## People on the terraces, 0..1: from late morning, most around the street's own hour, gone before dawn; more on Friday and Saturday night.
static func evening(hour: float, top: float, weekend: bool) -> float:
	var h := fposmod(hour - 5.0, 24.0); var t := fposmod(top - 5.0, 24.0); var wide := 4.6 if h > t else 6.5
	return clampf(exp(-pow((h - t) / wide, 2.0)) * (1.0 if weekend else 0.75) * smoothstep(1.0, 4.0, h), 0.0, 1.0)

func _miami(at: Vector3, hour: float, v: float, blow: float, rain: float, temp: float) -> void:
	var p := Vector2(at.x, at.z); var open := (1.0 - _tunnel) * (1.0 - 0.85 * _under); var dry := 1.0 - 0.85 * rain; var people := 0.0; var music := 0.0; var night: float = main.rig.night
	var day: int = Time.get_date_dict_from_unix_time(int(main.civil_unix() - 6.0 * 3600.0)).weekday; var weekend := day == 5 or day == 6
	for s: Array in STREETS:
		var edge := maxf(maxf(s[0].position.x - p.x, p.x - s[0].end.x), maxf(s[0].position.y - p.y, p.y - s[0].end.y)); var here: float = 1.0 - smoothstep(-20.0, 60.0, edge)
		if here > 0.0: people = maxf(people, here * float(s[1]) * evening(hour, s[2], weekend)); music = maxf(music, here * float(s[3]) * evening(hour, 23.5, weekend) * night)
	_loop("crowd_street", "place", 0.8 * people * dry * open * (1.0 - 0.6 * smooth(3.0, 14.0, v)))
	_loop("club_far", "place", 0.7 * music * (0.55 + 0.45 * sin(_rng_phase(at))) * (1.0 - 0.4 * rain) * open)
	var s := surf(_sea.sea, blow); _loop("surf_near", "sea", s.x * open); _loop("surf_far", "sea", s.y * open)
	var right: Vector3 = main.cam.global_basis.x; _pan.pan = lerpf(_pan.pan, clampf(Vector2(right.x, right.z).dot(_sea.to), -1.0, 1.0) * 0.55, 0.05)
	if _sea.water < 60.0 and _sea.sea > 400.0: _loop("water_lap_soft", "place", (1.0 - _sea.water / 60.0) * (0.4 + 0.6 * minf(1.0, blow / 8.0)) * open * (1.0 - smooth(4.0, 14.0, v)))
	_loop("insects_night", "place", 0.8 * night * smooth(17.0, 23.0, temp) * dry * open * (1.0 - people) * (1.0 - _walls) * (1.0 - 0.7 * smooth(4.0, 16.0, v)))
	var water: float = minf(_sea.sea, _sea.water)
	if water < 500.0 and open > 0.9 and night < 0.4 and rain < 0.5 and _every("gulls", _rng.randf_range(25.0, 110.0)): once("gull_laugh_" + ["a", "b", "c"][_rng.randi() % 3] if _rng.randf() < 0.75 else "gulls_far", _rng.randf_range(0.25, 0.6))
## Doors and fronts pass: the music swells and falls along the street, always the same at the same place.
func _rng_phase(at: Vector3) -> float: return at.z / 19.0 + 2.1 * sin(at.z / 47.0) + at.x / 23.0
>>>>>>> origin/main

func _every(what: String, seconds: float) -> bool:
	var now: float = main.elapsed
	if not _wait.has(what): _wait[what] = now + seconds * 0.5; return false
	if now < _wait[what]: return false
	_wait[what] = now + seconds; return true

## Loops follow their wishes softly; what is not wanted fades, stops and is given up after two seconds.
func _mix(dt: float) -> void:
	for id: String in _want:
		if not _voice.has(id):
			if _want[id][1] < 0.004: continue
			var s := _get_stream(id); if s == null: continue
			var p := AudioStreamPlayer.new(); p.stream = s; p.bus = "venue_" + _want[id][0]; p.volume_linear = 0.0; add_child(p)
			var long: bool = float(list[id].seconds) > 6.0 and _want[id][0] != "engine"; p.play(_rng.randf() * float(list[id].seconds) if long else 0.0); _voice[id] = {"node": p, "gain": 0.0, "idle": 0.0}
	for id: String in _voice.keys():
		var v: Dictionary = _voice[id]; var q: Array = _want.get(id, ["", 0.0, 1.0]); var tau := 0.06 if list[id].kind != "place_bed" else 1.5
		v.gain = lerpf(v.gain, q[1], 1.0 - exp(-dt / tau)); (v.node as AudioStreamPlayer).volume_linear = v.gain; if q[1] > 0.0: (v.node as AudioStreamPlayer).pitch_scale = maxf(q[2], 0.05)
		v.idle = v.idle + dt if v.gain < 0.003 else 0.0
		if v.idle > 2.0: v.node.queue_free(); _voice.erase(id); if id.begins_with("place_"): _stream.erase(id)

## Engine speed of another car, from its road speed: idling, or somewhere in the gear a driver would be in.
static func revs(v: float) -> float: return 0.5 if v < 0.8 else 0.85 + 0.65 * fposmod(log(maxf(v, 2.5) / 2.5) / log(1.55), 1.0)

## One thing that moves: its tyres, engine and siren as three voices, placed, dulled by distance and shifted by Doppler. The shift is worked out here from how fast the
## gap to the ear changes: the engine's own tracking takes every new origin of the world for a jump at 9 km/s and does not know that we drive as well.
class Mover extends RefCounted:
	var at := Vector3.INF; var vel := Vector3.ZERO; var seen := 0; var gain := 0.0; var rev := 0.5; var own := 1.0; var shift := 1.0; var gone := 0.0
	var linger := 0.5                    # seconds it is still heard, driving on, after it is no longer drawn or no longer among the nearest
	var parts: Array = []                # [player, sound, gain, what]
	func hear(p: Vector3, dt: float) -> void:
		if seen > 0:
			var v := (p - at) / maxf(dt, 0.001)
			if v.length() < 130.0: vel = v if seen == 1 else vel.lerp(v, 1.0 - exp(-dt / 0.2))
		at = p; seen += 1; gone = 0.0
	static func doppler(way: Vector3, vel_: Vector3, ear_v: Vector3) -> float: return 343.0 / (343.0 + clampf((vel_ - ear_v).dot(way.normalized()), -110.0, 110.0))

func _player(id: String, near: float, far: float) -> AudioStreamPlayer3D:
	var p := AudioStreamPlayer3D.new(); p.set_meta("id", id); p.bus = "venue_road"; p.unit_size = near; p.max_distance = far; p.attenuation_model = AudioStreamPlayer3D.ATTENUATION_INVERSE_DISTANCE; p.max_db = 6.0; p.area_mask = 0; p.volume_linear = 0.0; add_child(p); return p

func _mover(key: Variant, kind: String, siren: bool, event: String) -> Mover:
	var m := Mover.new(); var h := absi(hash(key)); var q: Array = MOTORS.get(kind, MOTORS.car); m.own = 0.92 + 0.16 * ((h / 8) % 100) / 100.0; var wheels: bool = event == "" or not (kind.begins_with("boat") or kind in NO_WHEELS)
	if wheels: m.parts.append([_player("road_dry", 5.0, 90.0), 1.0, "tyre"])
	if event != "" or MOTORS.has(kind) or h % 8 != 0: m.parts.append([_player(q[0], q[1], q[2]), q[3], "motor" if wheels else "machine", q[4]])      # one car in eight is electric
	if siren: m.parts.append([_player("siren_ambulance" if event.begins_with("ambulance") else "siren_police", SIREN[0], SIREN[1]), SIREN[2], "siren"]); m.parts[-1][0].max_db = 3.0
	m.linger = 0.5 if event == "" else 1.5 if event == "rail" else 0.25 if kind in ["skid", "bell"] else 9.0; return m

## Trains of the director: the engine where it is, the wheels at the car that is nearest (it changes from car to car, so a long train does not pass in one point), bells of the
## crossings, and the horn, long, long, short, long, once for each crossing when the train is 330 m before it.
func _rail(ear: Vector3, all: Array) -> void:
	if not main.get("director") is Node or not main.director.has_method("movers"): return
	for t: Dictionary in main.director.movers():
		if t.what != "train" or not t.has("cars") or t.cars.is_empty(): continue
		var best := 9e9; var at := Vector3.ZERO; for c: Array in t.cars: var d := (c[0] as Vector3).distance_to(ear); if d < best: best = d; at = c[0]
		if best > 700.0: continue
		if t.kind in ["commuter", "freight"]:
			all.append([best * 0.3, "wheels%d" % t.id, at, "train_wheels", false, "rail"]); var p: Vector3 = t.cars[0][0]; all.append([p.distance_to(ear) * 0.3, "engine%d" % t.id, p, "train_engine", false, "rail"])
		else: all.append([best * 0.5, "wheels%d" % t.id, at, "metro", false, "rail"])
	var core: Object = main.director.get("core"); var rail: Object = core.get("rail") if core else null
	if rail == null or not rail.has_method("shown") or rail.get("gates") == null or rail.gates.is_empty(): return
	for g: Dictionary in rail.shown():
		var d := (g.at as Vector3).distance_to(ear)
		if g.bell and d < 260.0: all.append([d * 0.3, "bell%d" % g.id, g.at, "bell", false, "rail"])
		var key := "horn%d" % g.id
		if float(g.horn) > 330.0 and float(g.horn) < 2000.0: _heard.erase(key)
		elif float(g.horn) > 0.0 and d < 900.0 and not _heard.has(key):
			_heard[key] = true; var gain := clampf(260.0 / maxf(d, 1.0), 0.15, 0.9); for q: Array in [[0.0, 1.0], [3.0, 1.0], [6.0, 1.35], [7.6, 0.97]]: once("train_horn", gain, "events", q[1], q[0] + d / 343.0)

## The nearest five of the traffic and everything with an engine or siren among the moments (cast: heard()).
func _move(delta: float) -> void:
	var o := Vector3(main.origin[0], main.origin[1], main.origin[2]); var ear: Vector3 = main.cam.global_position + o; var dt := maxf(delta, 0.001)
	if _ear != Vector3.INF and _ear.distance_to(ear) < 60.0 * maxf(1.0, dt * 2.0): _ear_v = _ear_v.lerp((ear - _ear) / dt, 1.0 - exp(-dt / 0.2))
	_ear = ear; var near := []; var all := []
	for id: Variant in main._traffic:
		var n: Node3D = main._traffic[id]; var p := n.global_position + o; var d := p.distance_to(ear) - (8.0 if _movers.has(id) else 0.0); if d < 60.0: near.append([d, id, p, str(n.get_meta("kind", "")), false, ""])
	near.sort_custom(func(p: Array, q: Array) -> bool: return p[0] < q[0]); near = near.slice(0, 5)
	for n: Node in get_tree().get_nodes_in_group("sounding"): for q: Array in n.heard(): if not q[2] in SILENT: all.append([(q[1] as Vector3).distance_to(ear) * (0.2 if q[3] else 1.0), q[0], q[1], q[2], q[3], q[4]])
	_rail(ear, all)
	all.sort_custom(func(p: Array, q: Array) -> bool: return p[0] < q[0]); all = near + all.slice(0, MOST - near.size()); var now := {}
	for q: Array in all:
		now[q[1]] = true
		if not _movers.has(q[1]):
			if _movers.size() >= MOST + 6: continue
			_movers[q[1]] = _mover(q[1], q[3], q[4], q[5])
		_movers[q[1]].hear(q[2], dt)
	var nearest := 9999.0
	for key: Variant in _movers.keys():
		var m: Mover = _movers[key]
		if not now.has(key): m.gone += dt; m.at += m.vel * dt
		m.gain = move_toward(m.gain, 0.0 if m.gone > 0.0 else 1.0, dt / (m.linger if m.gone > 0.0 else 0.6))
		if m.gone > 0.0 and m.gain <= 0.0: for x: Array in m.parts: x[0].queue_free()
		if m.gone > 0.0 and m.gain <= 0.0: _movers.erase(key); continue
		var way := m.at - ear; var v := minf(m.vel.length(), 60.0); m.shift = lerpf(m.shift, Mover.doppler(way, m.vel, _ear_v), 1.0 - exp(-dt / 0.08)) if m.seen > 3 else Mover.doppler(way, m.vel, _ear_v); m.rev = lerpf(m.rev, revs(v), 1.0 - exp(-dt / 0.25))
		for x: Array in m.parts:
			var p: AudioStreamPlayer3D = x[0]; p.global_position = m.at - o; var g: float = x[1] * m.gain; var rate := 1.0
			match x[2]:
				"tyre": g *= clampf(pow(v / 22.0, 1.5), 0.0, 1.2); rate = clampf(0.8 + 0.2 * v / 22.0, 0.7, 1.3)
				"motor": g *= 0.3 + 0.45 * smooth(0.5, 6.0, v); rate = m.rev * m.own * x[3]
				"machine": rate = x[3] * (0.97 + 0.03 * m.own)
				"siren": nearest = minf(nearest, way.length())
			p.volume_linear = g; p.pitch_scale = clampf(rate * m.shift, 0.2, 3.0)
			if p.stream == null: p.stream = _get_stream(p.get_meta("id")); if p.stream: p.play(_rng.randf() * p.stream.get_length())
	scene.siren_m = nearest

## The nearest supercar or classic is heard by its engine too (TrafficCar.engine): one steady loop bent to its firing rate, so nothing jumps between layers.
var _rare: AudioStreamPlayer3D
func _rare_engine(dt: float) -> void:
	var c: Vector3 = main.cam.global_position; var best := 55.0; var e := {}; var at := Vector3.ZERO
	for id: Variant in main._traffic:
		var n: Node3D = main._traffic[id]; var d := n.global_position.distance_to(c)
		if d < best and n.has_method("engine"): var q: Dictionary = n.engine(); if not q.is_empty(): best = d; e = q; at = n.global_position
	if _rare == null:
		if e.is_empty() or not has("engine_r3500"): return
		_rare = AudioStreamPlayer3D.new(); _rare.bus = "venue_road"; _rare.unit_size = 5.0; _rare.max_distance = 90.0; _rare.max_db = 0.0; _rare.doppler_tracking = AudioStreamPlayer3D.DOPPLER_TRACKING_IDLE_STEP; add_child(_rare); _rare.stream = _get_stream("engine_r3500"); _rare.volume_linear = 0.0
	var gain: float = 0.0 if e.is_empty() else 0.7 * float(e.gain) * (0.35 + 0.65 * float(e.load)); _rare.volume_linear = lerpf(_rare.volume_linear, gain, 1.0 - exp(-dt / 0.3))
	if e.is_empty():
		if _rare.playing and _rare.volume_linear < 0.003: _rare.stop()
		return
	if not _rare.playing: _rare.global_position = at; _rare.play(_rng.randf())
	_rare.global_position = at; _rare.pitch_scale = lerpf(_rare.pitch_scale, clampf(float(e.rpm) * float(e.cylinders) / 6.0 / 3500.0, 0.25, 2.6), 1.0 - exp(-dt / 0.15))

func _events(_e: Dictionary) -> void:
	if not main.director.has_method("events"): return
	var shown := {}                                           # an event is heard only when somebody really draws it (group event_player, rt/cast)
	for n: Node in get_tree().get_nodes_in_group("event_player"): if n.has_method("showing"): for x: Dictionary in n.showing(): shown[x.id] = true
	for n: Node in get_tree().get_nodes_in_group("event_player"): for q: Array in n.get("bangs") if n.get("bangs") else []: var d := (q[2] as Vector3).distance_to(_ear); once(q[0], q[1] * clampf(45.0 / maxf(d, 1.0), 0.15, 1.2), "events", 1.0, maxf(0.0, d / 343.0 - float(list.get(q[0], {}).get("sync_s", 0.0))))
	for x: Dictionary in main.director.events():
		if not shown.has(x.id): continue
		var key := "%s %s" % [x.id, x.t0]
		if _heard.has(key): continue
		_heard[key] = true; if _heard.size() > 60: _heard.erase(_heard.keys()[0])
		for q: Array in CUES:
			if not String(x.id).contains(q[0]) or not has(q[1]): continue
			var s: Dictionary = list[q[1]]; var far: float = float(s.get("distance_m", s.get("closest_m", 30.0))); var gain: float = q[2] * clampf(far / maxf(x.distance, 1.0), 0.3, 1.6)
			var late := maxf(0.0, float(x.distance) / 340.0 - float(s.get("sync_s", 0.0))); once(q[1], gain, "events", 1.0, late); break

func arrived(_slug: String) -> void: _wait.clear()
