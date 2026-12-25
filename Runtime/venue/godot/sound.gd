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
## Other people's vehicles: their own engine beside the tyres. Everything not named is an ordinary car.
const MOTORS := {"city_bus": "veh_diesel", "coach": "veh_diesel", "box_truck": "veh_diesel", "delivery_van": "veh_diesel", "motorcycle": "veh_moto", "scooter": "veh_moto", "exotic_mid": "veh_exotic", "exotic_gt": "veh_exotic"}
const LINING := {"tokyo": "ir_tiled", "new-york": "ir_tiled", "nocturne": "ir_brick", "norway": "ir_rock", "iceland": "ir_rock", "amalfi": "ir_rock", "elysium": "ir_rock", "dubai": "ir_steel"}
## Event id contains the word -> [sound, gain, moving]. Only what would be heard from the road; anything else stays silent.
const CUES := [["police_passes", "siren_pass", 0.8], ["villain_chase", "siren_pass", 0.6], ["waterspout", "thunder_roll", 0.4], ["flamingos", "wing_flap_far", 0.6], ["supercar_falls", "supercar_overtake", 0.7], ["supercar_pass", "supercar_overtake", 1.0], ["supercar_convoy", "supercar_overtake", 1.0], ["supercar_parade", "supercar_oncoming", 0.8], ["gold_supercar", "supercar_overtake", 0.8], ["classic_r", "supercar_oncoming", 0.7],
	["helicopter", "helicopter_pass", 0.8], ["seaplane", "helicopter_pass", 0.4], ["aircraft_low", "jet_pass", 1.0], ["steam_train", "train_horn", 0.8], ["freight_train", "evt_train_pass", 1.0], ["train_passes", "evt_train_pass", 1.0], ["metro", "evt_train_pass", 0.6], ["ghost_tram", "rail_joint_clack", 0.7],
	["speedboat", "boat_pass", 0.8], ["airboat", "boat_pass", 1.0], ["fishing_boat", "boat_pass", 0.4], ["ferry", "ship_horn_far", 0.7], ["boat_aground", "ship_horn_far", 0.6], ["seabirds", "gulls_far", 1.0], ["bird_flock", "wing_flap_far", 0.6], ["pigeons", "wing_flap_far", 1.0], ["elysium_birds", "wing_flap_far", 0.8],
	["whale", "whale_breath", 0.9], ["orca", "whale_breath", 0.9], ["dolphins", "whale_breath", 0.4], ["fireworks", "firework_far", 0.9], ["crash", "crash_metal", 0.5], ["junction_bump", "crash_metal", 0.5], ["spin", "tyre_screech", 0.5], ["clock_strikes", "clock_strike", 0.9], ["powder_slide", "avalanche_rumble", 0.6], ["glacier_calves", "avalanche_rumble", 0.8], ["cab_gridlock", "car_horn_far", 0.6]]
var main: Node3D
var venue: Node3D
var list := {}
var volume := 0.5                    # the user's choice, 0..1
var muted := true
var quiet_start := 0.0               # opens over four seconds the first time it is heard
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
var _passing: Array = []             # {node, id}
var _heard := {}
var _reverb := AudioEffectReverb.new()
var _rng := RandomNumberGenerator.new()
var _wait := {}
var _soft := 0.0
var _strikes := -1                   # lightning the weather has counted so far; -1: not looked yet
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
	if not FileAccess.file_exists(DIR + "list.json"): return
	list = JSON.parse_string(FileAccess.get_file_as_string(DIR + "list.json"))
	for b: String in LEVEL:
		var i := AudioServer.bus_count; AudioServer.add_bus(i); AudioServer.set_bus_name(i, "venue_" + b); AudioServer.set_bus_volume_db(i, LEVEL[b]); AudioServer.set_bus_send(i, "Master")
		if b in ["engine", "road", "events"]:
			var r := _reverb; if AudioServer.get_bus_effect_count(i) == 0: AudioServer.add_bus_effect(i, r)
	AudioServer.add_bus_effect(AudioServer.get_bus_index("venue_sea"), _pan)
	var lim := AudioEffectHardLimiter.new(); lim.ceiling_db = -3.0; AudioServer.add_bus_effect(0, lim)
	_reverb.dry = 1.0; _reverb.wet = 0.0
	for id: String in list: if String(list[id].kind).begins_with("engine") and list[id].has("rpm") and list[id].get("loop", false): _engine.append(id)
	for i in 5:
		var p := AudioStreamPlayer3D.new(); p.bus = "venue_road"; p.unit_size = 5.0; p.max_distance = 90.0; p.attenuation_model = AudioStreamPlayer3D.ATTENUATION_INVERSE_DISTANCE; p.doppler_tracking = AudioStreamPlayer3D.DOPPLER_TRACKING_IDLE_STEP; p.max_db = 0.0; add_child(p)
		var m := AudioStreamPlayer3D.new(); m.bus = "venue_road"; m.unit_size = 4.0; m.max_distance = 70.0; m.attenuation_model = AudioStreamPlayer3D.ATTENUATION_INVERSE_DISTANCE; m.doppler_tracking = AudioStreamPlayer3D.DOPPLER_TRACKING_IDLE_STEP; m.max_db = 0.0; add_child(m); _passing.append({"node": p, "motor": m, "id": null})

func has(id: String) -> bool: return list.has(id) and not String(list[id].kind).begins_with("impulse")
func _get_stream(id: String) -> AudioStream:
	if not _stream.has(id): _stream[id] = load(DIR + id + ".res") if has(id) else null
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

func once(id: String, gain := 1.0, bus := "events", rate := 1.0) -> void:
	if not has(id) or muted or gain < 0.02: return
	var p := AudioStreamPlayer.new(); p.stream = _get_stream(id); p.bus = "venue_" + bus; p.volume_linear = gain; p.pitch_scale = rate; add_child(p); p.play(); p.finished.connect(p.queue_free); scene["once"] = id

func _settings() -> void:
	var s: Object = venue.settings; var was := muted
	if s and not main.opt.has("sound"): muted = not s.values.audio; var c: Node = venue.part("collection"); volume = c.choice.volume if c else 0.5
	else: muted = not main.opt.has("sound"); volume = main.opt.num("sound", 0.5)
	if was and not muted: quiet_start = 0.0
	AudioServer.set_bus_mute(0, muted)

func frame(e: Dictionary, w: Dictionary, delta: float) -> void:
	if list.is_empty() or delta <= 0.0: return
	_settings()
	if muted:
		if not _voice.is_empty():
			for v: Dictionary in _voice.values(): v.node.queue_free()
			_voice.clear(); _stream.clear()
			for q: Dictionary in _passing: q.node.stop(); q.motor.stop(); q.id = null
		_strikes = -1; return
	quiet_start = minf(1.0, quiet_start + delta / 4.0); _want = {}; var dt := minf(delta, 0.1)
	AudioServer.set_bus_volume_linear(0, volume * volume * 1.6 * (0.2 + 0.8 * quiet_start))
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
	for id: String in g: _loop(id, "engine", g[id] / sqrt(maxf(sum, 0.25)) * torque * (0.55 + 0.45 * _load), clampf(_rpm / float(list[id].rpm), 0.5, 2.0))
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
	if float(e.get("wipers", 0.0)) > 0.0 and _every("wiper", 1.4 / maxf(e.wipers, 0.4)): once("wiper_sweep", 0.12, "weather")
	_thunder(int(w.get("lightning", 0)))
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
		if _reverb.wet < 0.01: _reverb.predelay_msec = 22.0
		_reverb.room_size = lerpf(_reverb.room_size, clampf((fb - 0.7) / 0.28, 0.1, 0.95), minf(1.0, dt * 2.0)); _reverb.damping = clampf(1.0 - float(rt.get("high", mid * 0.7)) / mid * 0.8, 0.1, 0.9)
	elif _under > 0.01 or _walls > 0.01:                       # a hard low ceiling with open sides, or the street between towers: short room, first answer after the way there and back
		if _reverb.wet < 0.01: _reverb.predelay_msec = clampf(2000.0 * (_clear if _under > 0.01 else 11.0) / 340.0, 20.0, 90.0)
		var rt := lerpf(1.3, room_seconds(_clear), _under); _reverb.room_size = lerpf(_reverb.room_size, clampf((pow(10.0, -3.0 * 0.0311 / rt) - 0.7) / 0.28, 0.1, 0.95), minf(1.0, dt * 6.0)); _reverb.damping = lerpf(0.65, 0.4, _under)
	_loop("deck_above", "place", 0.8 * _under * sqrt(busy))
	_reverb.wet = maxf(0.33 * _tunnel, maxf(0.27 * _under, 0.05 * _walls)); _reverb.dry = 1.0 - 0.15 * _tunnel; _reverb.hipass = 0.15
	_traffic(delta); _events(e); _mix(dt)
	scene.merge({"rpm": _rpm, "load": _load, "speed": v, "tunnel": _tunnel, "voices": _voice.size(), "wet": wet, "rain": rain, "busy": busy, "place": slug, "under": _under, "walls": _walls, "sea_m": _sea.sea, "water_m": _sea.water}, true)

## ---- lightning: the weather only counts strikes. Where each one falls follows from its number, so a picture of it can ask for the same place.
static func strike(n: int) -> Dictionary:
	var r := RandomNumberGenerator.new(); r.seed = hash("strike %d" % n); var m := 700.0 * exp(r.randf() * 2.75); return {"metres": m, "bearing": r.randf() * TAU, "seconds": m / 340.0}
## The recording that fits the distance and how loud. The nearest crack is held back: this is a wallpaper.
static func clap(metres: float) -> Array:
	if metres < 1000.0: return ["thunder_near", 0.5]
	if metres < 1900.0: return ["thunder_mid", clampf(1500.0 / metres, 0.6, 1.0) * 0.75]
	if metres < 3300.0: return ["thunder_mid_b", clampf(2400.0 / metres, 0.6, 1.0) * 0.8]
	if metres < 6000.0: return ["thunder_far", clampf(4500.0 / metres, 0.7, 1.2) * 0.8]
	return ["thunder_roll", clampf(8000.0 / metres, 0.6, 1.2) * 0.7]
func _thunder(count: int) -> void:
	var before := _strikes; _strikes = count
	if before < 0 or count <= before or count - before > 3: return      # just switched on, or the clock jumped
	for n in range(before + 1, count + 1):
		var s := strike(n); var c := clap(s.metres); scene["strike"] = s
		get_tree().create_timer(float(s.seconds)).timeout.connect(func() -> void: once(c[0], c[1] * (1.0 - 0.6 * maxf(_tunnel, 0.5 * _under)), "weather"))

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
	if sea == null or sea.get("_bed_im") == null: _sea.sea = 9999.0; _sea.water = 9999.0; return
	if _sea.d.is_empty(): _sea.d.resize(16); _sea.d.fill(9999.0); _sea.bay = _sea.d.duplicate()
	var k: int = _sea.dir; var u := Vector2.from_angle(k * TAU / 16.0); var p := Vector2(at.x, at.z); var level: float = main.place.get("sea_level", 0.0); _sea.d[k] = 9999.0; _sea.bay[k] = 9999.0
	for m: float in [15.0, 30.0, 50.0, 75.0, 110.0, 150.0, 200.0, 260.0, 330.0, 420.0, 540.0]:
		var c: Color = sea.call("_bed_px", p + u * m)
		if c.r > level - 0.25: continue
		if _sea.bay[k] > 9000.0: _sea.bay[k] = m
		if c.g > 0.5: _sea.d[k] = m; break
	_sea.dir = (k + 1) % 16
	if k == 15:
		_sea.sea = _sea.d.min(); _sea.water = _sea.bay.min(); var to := Vector2.ZERO
		for i in 16: if _sea.d[i] < 9000.0: to += Vector2.from_angle(i * TAU / 16.0) / float(_sea.d[i])
		_sea.to = to.normalized()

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

## The nearest cars: tyres at their own speed and their engine, panned and Doppler-shifted. One in eight is electric and has no engine sound.
func _traffic(dt: float) -> void:
	var near := []; var c: Vector3 = main.cam.global_position
	for id: Variant in main._traffic:
		var n: Node3D = main._traffic[id]; var d := n.global_position.distance_to(c); if d < 60.0: near.append([d, id, n])
	near.sort_custom(func(p: Array, q: Array) -> bool: return p[0] < q[0]); near.resize(mini(near.size(), _passing.size())); var ids := near.map(func(q: Array) -> Variant: return q[1])
	for s: Dictionary in _passing: if s.id != null and not s.id in ids: s.node.stop(); s.motor.stop(); s.id = null
	for q: Array in near:
		var slot := {}; for s: Dictionary in _passing: if s.id == q[1]: slot = s
		var there: Vector3 = q[2].global_position
		if slot.is_empty():
			for s: Dictionary in _passing: if s.id == null: slot = s; break
			slot.id = q[1]; slot.at = there; slot.v = 0.0; slot.rev = 0.5
			var kind: String = str(q[2].get_meta("kind", "")); var h := absi(hash(q[1])); var motor: String = MOTORS.get(kind, "" if h % 8 == 0 else "veh_petrol"); slot.own = 0.9 + 0.2 * ((h / 8) % 100) / 100.0
			for x: Array in [[slot.node, "road_dry"], [slot.motor, motor]]:
				var a: AudioStreamPlayer3D = x[0]; a.stream = _get_stream(x[1]) if x[1] != "" else null; a.volume_linear = 0.0; a.global_position = there
				if a.stream: a.play(_rng.randf() * 5.0)
		var step := (there - Vector3(slot.at)).length(); slot.at = there
		if step < 15.0: slot.v = lerpf(slot.v, minf(step / maxf(dt, 0.001), 45.0), 0.2)      # more is a new origin, not a speed
		var p: AudioStreamPlayer3D = slot.node; p.global_position = there; p.volume_linear = lerpf(p.volume_linear, clampf(pow(slot.v / 22.0, 1.5), 0.0, 1.2), 0.2); p.pitch_scale = clampf(0.8 + 0.2 * slot.v / 22.0, 0.7, 1.3)
		var m: AudioStreamPlayer3D = slot.motor
		if m.stream: slot.rev = lerpf(slot.rev, revs(slot.v), 1.0 - exp(-dt / 0.25)); m.global_position = there; m.pitch_scale = slot.rev * slot.own; m.volume_linear = lerpf(m.volume_linear, 0.3 + 0.45 * smooth(0.5, 6.0, slot.v), 0.15)

func _events(_e: Dictionary) -> void:
	if not main.director.has_method("events"): return
	var shown := {}                                           # an event is heard only when somebody really draws it (group event_player, rt/cast)
	for n: Node in get_tree().get_nodes_in_group("event_player"): if n.has_method("showing"): for x: Dictionary in n.showing(): shown[x.id] = true
	for x: Dictionary in main.director.events():
		if not shown.has(x.id): continue
		var key := "%s %s" % [x.id, x.t0]
		if _heard.has(key): continue
		_heard[key] = true; if _heard.size() > 60: _heard.erase(_heard.keys()[0])
		for q: Array in CUES:
			if not String(x.id).contains(q[0]) or not has(q[1]): continue
			var s: Dictionary = list[q[1]]; var far: float = float(s.get("distance_m", s.get("closest_m", 30.0))); var gain: float = q[2] * clampf(far / maxf(x.distance, 1.0), 0.3, 1.6)
			var late := maxf(0.0, float(x.distance) / 340.0 - float(s.get("sync_s", 0.0))); get_tree().create_timer(late + 0.05).timeout.connect(once.bind(q[1], gain)); break

func arrived(_slug: String) -> void: _wait.clear()
