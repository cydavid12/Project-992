extends Node
## The synthesised library (Audio/API.md) played by what the drive really does: engine by revolutions and load, tyres by surface and water, wind,
## rain, the place at this hour, passing cars, events, and the room of the tunnel. Meant for a wallpaper: quiet, slow to change, nothing sudden.
const DIR := "res://venue/assets/sounds/"
const LEVEL := {"engine": -9.0, "road": -4.0, "weather": -5.0, "place": -2.0, "events": -7.0}      # dB of each bus against the master
const CITY := ["miami", "dubai", "new-york", "tokyo", "nocturne"]
const HOURS := [0.42, 0.34, 0.3, 0.28, 0.32, 0.45, 0.68, 0.95, 1.0, 0.92, 0.88, 0.9, 0.95, 0.94, 0.94, 0.97, 1.0, 1.0, 0.97, 0.9, 0.82, 0.74, 0.64, 0.52]   # as in director/world_director.gd
const LINING := {"tokyo": "ir_tiled", "new-york": "ir_tiled", "nocturne": "ir_brick", "norway": "ir_rock", "iceland": "ir_rock", "amalfi": "ir_rock", "elysium": "ir_rock", "dubai": "ir_steel"}
## Event id contains the word -> [sound, gain, moving]. Only what would be heard from the road; anything else stays silent.
const CUES := [["supercar_falls", "supercar_overtake", 0.7], ["supercar_pass", "supercar_overtake", 1.0], ["supercar_convoy", "supercar_overtake", 1.0], ["supercar_parade", "supercar_oncoming", 0.8], ["gold_supercar", "supercar_overtake", 0.8], ["classic_r", "supercar_oncoming", 0.7],
	["helicopter", "helicopter_pass", 0.8], ["seaplane", "helicopter_pass", 0.4], ["aircraft_low", "jet_pass", 1.0], ["steam_train", "train_horn", 0.8], ["freight_train", "evt_train_pass", 1.0], ["train_passes", "evt_train_pass", 1.0], ["metro", "evt_train_pass", 0.6], ["ghost_tram", "rail_joint_clack", 0.7],
	["speedboat", "boat_pass", 0.8], ["airboat", "boat_pass", 1.0], ["fishing_boat", "boat_pass", 0.4], ["ferry", "ship_horn_far", 0.7], ["boat_aground", "ship_horn_far", 0.6], ["seabirds", "gulls_far", 1.0], ["bird_flock", "wing_flap_far", 0.6], ["pigeons", "wing_flap_far", 1.0], ["flamingos", "wing_flap_far", 0.6], ["elysium_birds", "wing_flap_far", 0.8],
	["whale", "whale_breath", 0.9], ["orca", "whale_breath", 0.9], ["dolphins", "whale_breath", 0.4], ["fireworks", "firework_far", 0.9], ["crash", "crash_metal", 0.5], ["junction_bump", "crash_metal", 0.5], ["spin", "tyre_screech", 0.5], ["clock_strikes", "clock_strike", 0.9], ["powder_slide", "avalanche_rumble", 0.6], ["glacier_calves", "avalanche_rumble", 0.8], ["cab_gridlock", "car_horn_far", 0.6],
	["supercars_oncoming", "supercar_oncoming", 0.8], ["hypercar", "supercar_oncoming", 0.8], ["supercar_pair", "supercar_overtake", 0.9], ["night_race", "supercar_overtake", 1.0], ["police_chase", "supercar_overtake", 0.9], ["underglow", "supercar_overtake", 0.5], ["classic_cruise", "supercar_oncoming", 0.5], ["powerboats", "boat_pass", 0.9], ["jet_low", "jet_pass", 0.8]]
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

func _ready() -> void:
	if not FileAccess.file_exists(DIR + "list.json"): return
	list = JSON.parse_string(FileAccess.get_file_as_string(DIR + "list.json"))
	for b: String in ["engine", "road", "weather", "place", "events"]:
		var i := AudioServer.bus_count; AudioServer.add_bus(i); AudioServer.set_bus_name(i, "venue_" + b); AudioServer.set_bus_volume_db(i, LEVEL[b]); AudioServer.set_bus_send(i, "Master")
		if b in ["engine", "road", "events"]:
			var r := _reverb; if AudioServer.get_bus_effect_count(i) == 0: AudioServer.add_bus_effect(i, r)
	var lim := AudioEffectHardLimiter.new(); lim.ceiling_db = -3.0; AudioServer.add_bus_effect(0, lim)
	_reverb.dry = 1.0; _reverb.wet = 0.0
	for id: String in list: if String(list[id].kind).begins_with("engine") and list[id].has("rpm") and list[id].get("loop", false): _engine.append(id)
	for i in 5:
		var p := AudioStreamPlayer3D.new(); p.bus = "venue_road"; p.unit_size = 5.0; p.max_distance = 90.0; p.attenuation_model = AudioStreamPlayer3D.ATTENUATION_INVERSE_DISTANCE; p.doppler_tracking = AudioStreamPlayer3D.DOPPLER_TRACKING_IDLE_STEP; p.max_db = 0.0; add_child(p); _passing.append({"node": p, "id": null})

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

func once(id: String, gain := 1.0, bus := "events") -> void:
	if not has(id) or muted or gain < 0.02: return
	var p := AudioStreamPlayer.new(); p.stream = _get_stream(id); p.bus = "venue_" + bus; p.volume_linear = gain; add_child(p); p.play(); get_tree().create_timer(float(list[id].get("seconds", 30.0)) + 3.0).timeout.connect(p.queue_free);      # not `finished`: it never comes when the sound device goes away
	scene["once"] = id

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
			for q: Dictionary in _passing: q.node.stop(); q.id = null
			if _rare: _rare.stop()
		return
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
	if not _started: _started = true; once("engine_startup", 0.55, "engine"); _soft = 1.6
	_soft = maxf(0.0, _soft - dt)
	var torque := (0.45 if _cut > 0.0 else 1.0) * (1.0 - clampf(_soft / 0.6, 0.0, 1.0)); var sum := 0.0; var g := {}
	for id: String in _engine:
		var q: Dictionary = list[id]; var k := trapezoid(_rpm, q.blend_rpm) * (trapezoid(_load, q.blend_throttle) if q.has("blend_throttle") else 1.0)
		if k > 0.001: g[id] = k; sum += k * k
	for id: String in g: _loop(id, "engine", g[id] / sqrt(maxf(sum, 0.25)) * torque * (0.55 + 0.45 * _load), clampf(_rpm / float(list[id].rpm), 0.5, 2.0))
	# ---- tyres and wind
	var wet := clampf(w.get("wetness", 0.0), 0.0, 1.0) * (1.0 - 0.7 * _tunnel); var snow: float = clampf(w.get("snow_road", w.get("snow", 0.0)), 0.0, 1.0) * (1.0 - _tunnel); var ref := v / 22.0; var slow := 1.0 - smooth(8.0, 13.0, v); var dry := (1.0 - 0.6 * wet) * (1.0 - snow); var rate := clampf(0.85 + 0.15 * ref, 0.8, 1.25)
	_loop("road_dry", "road", minf(1.4, pow(ref, 1.5)) * dry * sqrt(1.0 - slow), rate); _loop("road_dry_slow", "road", minf(1.0, pow(ref, 1.5) * 1.6) * dry * sqrt(slow), rate)
	_loop("road_wet", "road", minf(1.4, pow(ref, 1.8)) * sqrt(wet) * (1.0 - snow), rate); _loop("road_snow", "road", minf(1.2, pow(ref, 1.3)) * snow, rate)
	var blow := Vector2(w.get("wind_x", 0.0), w.get("wind_z", 0.0)).length(); var open := 1.0 - _tunnel
	_loop("wind", "weather", minf(1.3, pow(ref, 2.2) * 0.8 + 0.35 * minf(1.0, blow / 12.0) * open))
	# ---- weather
	var rain := clampf(w.get("rain", 0.0), 0.0, 1.0); var heavy := smooth(0.35, 0.85, rain)
	_loop("rain_light", "weather", sqrt(rain) * sqrt(1.0 - heavy) * open); _loop("rain_heavy", "weather", sqrt(heavy) * open)
	if float(e.get("wipers", 0.0)) > 0.0 and _every("wiper", 1.4 / maxf(e.wipers, 0.4)): once("wiper_sweep", 0.12, "weather")
	var sky: Node = get_tree().get_first_node_in_group("heavens")      # thunder and bangs, each when its sound has travelled here from its flash (cast/heavens.gd)
	if sky: for q: Array in sky.due(): once(q[0], q[1] * open, "weather")
	# ---- the place: its bed by hour and season of traffic, hushed by rain; distant single sounds now and then
	var h := int(hour) % 24; var busy: float = lerpf(HOURS[h], HOURS[(h + 1) % 24], fposmod(hour, 1.0)); var slug: String = main.slug; var town := slug in CITY
	_loop("place_" + slug, "place", (sqrt(busy) if town else 0.8) * open * (1.0 - 0.35 * rain))
	if town and v < 6.0: _loop("indistinct_murmur", "place", 0.35 * smooth(0.55, 0.95, busy) * open * (1.0 - rain) * (1.0 - v / 6.0))
	if town and open > 0.9 and _every("horn", _rng.randf_range(90.0, 260.0) / maxf(busy, 0.3)): once("car_horn_far", 0.3)
	if slug in ["miami", "amalfi", "norway", "iceland"] and open > 0.9 and hour > 6.0 and hour < 19.5 and _every("gulls", _rng.randf_range(60.0, 200.0)): once("gulls_far", 0.35)
	if slug == "swiss-alps" and open > 0.9 and main.rig.night < 0.3 and int(Time.get_date_dict_from_unix_time(int(main.civil_unix())).month) in [5, 6, 7, 8, 9] and _every("bells", _rng.randf_range(60.0, 180.0)): once("cowbells_far", 0.5)
	# ---- tunnel: its own hum, and the room by the lining of the place whose bore we are in
	var x: float = venue.journey.inside; _tunnel = move_toward(_tunnel, smoothstep(-4.0, 14.0, x), dt / 0.5); _loop("amb_tunnel", "place", sqrt(_tunnel) * 0.8)
	var act: Dictionary = venue.journey.act
	if _tunnel > 0.0:
		var where: String = slug if act.is_empty() or act.crossed or act.b.is_empty() else act.a.slug; var ir: Dictionary = list.get(LINING.get(where, "ir_tunnel"), list.get("ir_tunnel", {})); var rt: Dictionary = ir.get("rt60_s", {}) if ir.get("rt60_s") is Dictionary else {}
		var mid: float = rt.get("mid", 1.9); var fb := pow(10.0, -3.0 * 0.0311 / mid)                 # Godot's reverb: comb feedback 0.7 + 0.28 room
		_reverb.room_size = lerpf(_reverb.room_size, clampf((fb - 0.7) / 0.28, 0.1, 0.95), minf(1.0, dt * 2.0)); _reverb.damping = clampf(1.0 - float(rt.get("high", mid * 0.7)) / mid * 0.8, 0.1, 0.9); _reverb.predelay_msec = 22.0
	_reverb.wet = 0.33 * _tunnel; _reverb.dry = 1.0 - 0.15 * _tunnel; _reverb.hipass = 0.15
	_traffic(dt); _rare_engine(dt); _events(e); _mix(dt)
	scene.merge({"rpm": _rpm, "load": _load, "speed": v, "tunnel": _tunnel, "voices": _voice.size(), "wet": wet, "rain": rain, "busy": busy, "place": slug}, true)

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

## The nearest cars: tyres at their own speed, panned and Doppler-shifted by the engine.
func _traffic(_dt: float) -> void:
	var near := []; var c: Vector3 = main.cam.global_position
	for id: Variant in main._traffic:
		var n: Node3D = main._traffic[id]; var d := n.global_position.distance_to(c); if d < 60.0: near.append([d, id, n])
	near.sort_custom(func(p: Array, q: Array) -> bool: return p[0] < q[0]); near.resize(mini(near.size(), _passing.size())); var ids := near.map(func(q: Array) -> Variant: return q[1])
	for s: Dictionary in _passing: if s.id != null and not s.id in ids: (s.node as AudioStreamPlayer3D).stop(); s.id = null
	for q: Array in near:
		var slot := {}; for s: Dictionary in _passing: if s.id == q[1]: slot = s
		var p: AudioStreamPlayer3D
		if slot.is_empty():
			for s: Dictionary in _passing: if s.id == null: slot = s; break
			slot.id = q[1]; slot.at = q[2].global_position; p = slot.node; p.stream = _get_stream("road_dry"); p.volume_linear = 0.0; p.global_position = slot.at; p.play(_rng.randf() * 7.0)
		p = slot.node; var v: float = (q[2].global_position - Vector3(slot.at)).length() / maxf(_dt, 0.001); slot.at = q[2].global_position; slot.v = lerpf(slot.get("v", 0.0), minf(v, 45.0), 0.2)
		p.global_position = q[2].global_position; p.volume_linear = lerpf(p.volume_linear, clampf(pow(slot.v / 22.0, 1.5), 0.02, 1.2), 0.2); p.pitch_scale = clampf(0.8 + 0.2 * slot.v / 22.0, 0.7, 1.3)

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
