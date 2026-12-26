extends SceneTree
## Plays the sound part through set situations without a city or a graphics chip and records what the loudspeaker would get, one WAV each:  Runtime/venue/tests/listen.sh /abs/folder [--only=name]
## (needs the sounds packed: Runtime/venue/install.sh --build sounds). Exact on a busy machine too, because Godot's movie mode mixes the sound picture by picture.
const FAKE := "extends Node3D\nvar slug := 'miami'\nvar place := {'sea_level': 0.0}\nvar origin := [0.0, 0.0, 0.0]\nvar car := Node3D.new()\nvar cam := Camera3D.new()\nvar ocean: Node3D\nvar elapsed := 0.0\nvar opt: Object\nvar rig := {'night': 0.0}\nvar director := Node.new()\nvar _traffic := {}\nvar hour := 12.0\nfunc _clock() -> Dictionary: return {'second_of_day': hour * 3600.0}\nfunc civil_unix() -> float: return 1798243200.0 + hour * 3600.0\n"
const VENUE := "extends Node3D\nvar settings: Object = null\nvar journey := {'inside': -999.0, 'act': {}}\nfunc part(_n: String) -> Node: return null\n"
class Sea extends Node3D:
	var _bed_im := Image.new(); var _open_im := Image.new(); var shore := 9e9
	func _px(_im: Image, p: Vector2) -> Color: return Color(-2.0, 1.0, 0.0) if p.x > shore else Color(2.0, 0.0, 0.0)
## name: seconds, start [x, y, z], heading (unit x, z), speed at start, acceleration, hour, night, weather, cars around, shore x
const SCENES := [
	["idle_noon_inland", 8, [-3700, 5, -1800], [0, 1], 0.0, 0.0, 10.0, 0.0, {}, 0, 9e9],
	["cruise_town", 8, [-3700, 5, -1800], [0, 1], 11.0, 0.0, 10.0, 0.0, {}, 0, 9e9],
	["causeway_fast", 8, [-900, 5, -700], [-1, 0], 29.0, 0.0, 15.0, 0.0, {}, 0, 9e9],
	["full_pull", 8, [-900, 5, -700], [-1, 0], 5.0, 4.5, 15.0, 0.0, {}, 0, 9e9],
	["lift_off", 6, [-900, 5, -700], [-1, 0], 30.0, -1.2, 15.0, 0.0, {}, 0, 9e9],
	["ocean_drive_night", 10, [3100, 2, -600], [0, 1], 3.0, 0.0, 22.0, 1.0, {}, 0, 3340.0],
	["beach_day_stop", 10, [3230, 2, -1100], [0, 1], 0.0, 0.0, 12.0, 0.0, {"wind_x": 6.0}, 0, 3330.0],
	["traffic_light", 8, [-3700, 5, -1800], [0, 1], 0.0, 0.0, 17.0, 0.0, {}, 5, 9e9],
	["town_18", 8, [-3700, 5, -1800], [0, 1], 18.0, 0.0, 10.0, 0.0, {}, 0, 9e9],
	["siren_passes", 26, [-900, 5, -700], [-1, 0], 12.0, 0.0, 15.0, 0.0, {"seen": ["suv", true, "police_oncoming", 320.0, -21.0, 4.0, 0.0]}, 0, 9e9],
	["siren_overtakes", 30, [-900, 5, -700], [-1, 0], 12.0, 0.0, 15.0, 0.0, {"seen": ["van", true, "ambulance_passes", -90.0, 24.0, -3.4, 0.0]}, 0, 9e9],
	["supercar_overtakes", 14, [-900, 5, -700], [-1, 0], 12.0, 0.0, 15.0, 0.0, {"seen": ["hyper", false, "night_race", -34.0, 27.0, -3.4, 0.0]}, 0, 9e9],
	["helicopter", 14, [-900, 5, -700], [-1, 0], 12.0, 0.0, 15.0, 0.0, {"seen": ["helicopter", false, "helicopter_bay", 260.0, -22.0, 120.0, 80.0]}, 0, 9e9],
	["fireworks", 12, [3230, 2, -1100], [0, 1], 0.0, 0.0, 0.1, 1.0, {"bangs": true}, 0, 3330.0],
	["club_and_dancers", 10, [3100, 2, -600], [0, 1], 3.0, 0.0, 22.0, 1.0, {"seen": ["speaker", false, "dancers", 25.0, 0.0, 8.0, 0.0]}, 0, 3340.0],
	["burst_41", 8, [-900, 5, -700], [-1, 0], 41.0, 0.0, 15.0, 0.0, {}, 0, 9e9],
	["crossing", 12, [-3700, 5, -1800], [0, 1], 0.0, 0.0, 15.0, 0.0, {"seen": ["bell", false, "rail", 14.0, 0.0, 5.0, 2.0]}, 0, 9e9],
	["train", 14, [-3700, 5, -1800], [0, 1], 0.0, 0.0, 15.0, 0.0, {"seen": ["train_engine", false, "rail", 160.0, -22.0, 12.0, 1.0]}, 0, 9e9],
	["skid", 6, [-900, 5, -700], [-1, 0], 12.0, 0.0, 15.0, 0.0, {"seen": ["skid", false, "junction_bump", 60.0, 2.0, 4.0, 0.0]}, 0, 9e9],
	["switch_off_on", 12, [-900, 5, -700], [-1, 0], 20.0, 0.0, 15.0, 0.0, {"switch": true}, 0, 9e9],
	["heavy_rain", 8, [-3700, 5, -1800], [0, 1], 9.0, 0.0, 17.0, 0.3, {"rain": 0.95, "wetness": 1.0}, 0, 9e9],
	["thunder", 14, [-3700, 5, -1800], [0, 1], 0.0, 0.0, 17.0, 0.5, {"rain": 0.5, "wetness": 1.0, "strike": 2.2}, 0, 9e9],
	["underpass", 8, [-2737, 1.4, -1062], [-0.09, 0.996], 9.0, 0.0, 17.0, 0.0, {}, 0, 9e9],
	["underpass_rain", 8, [-2737, 1.4, -1062], [-0.09, 0.996], 9.0, 0.0, 17.0, 0.0, {"rain": 0.9, "wetness": 1.0}, 0, 9e9]]
## seen: kind, siren, event, metres ahead at the start, speed along our way, metres to the side, metres up
const CAST := "extends Node\nvar l := []\nvar due_ := []\nfunc heard() -> Array: return l\nfunc due() -> Array:\n\tvar d := due_; due_ = []; return d\n"
func _init() -> void: run.call_deferred()
func _make(code: String) -> Object:
	var g := GDScript.new(); g.source_code = code.replace("'", '"'); assert(g.reload() == OK); return g.new()

func run() -> void:
	var movie := OS.has_feature("movie")
	var opt := Options.new(); var out: String = opt.text("out"); DirAccess.make_dir_recursive_absolute(out); var volume := opt.num("sound", 0.5)
	var S: GDScript = load("res://venue/sound.gd"); var P := load("res://director/porsche.gd") as GDScript; var ratios: Array = Array(P.get_script_constant_map().RATIOS)
	var cap := AudioEffectCapture.new(); cap.buffer_length = 6.0; var sets := _make("extends RefCounted\nvar values := {'audio': true}\n")
	var first := true
	for q: Array in SCENES:
		if opt.has("only") and not String(q[0]).contains(opt.text("only")): continue
		var m: Node3D = _make(FAKE); root.add_child(m); m.add_child(m.car); m.add_child(m.cam); m.add_child(m.director); m.cam.current = true; m.opt = _make("extends RefCounted\nfunc has(_k: String) -> bool: return false\nfunc num(_k: String, d := 0.0) -> float: return d\n")
		var sea := Sea.new(); sea.shore = q[10]; m.add_child(sea); m.ocean = sea; m.hour = q[6]; m.rig.night = q[7]
		var ven: Node = _make(VENUE); ven.settings = sets; m.add_child(ven); var s: Node = S.new(); s.main = m; s.venue = ven; m.add_child(s); s.volume = volume; s._started = true
		var cast: Node = _make(CAST); cast.add_to_group("sounding"); cast.add_to_group("heavens"); m.add_child(cast); var seen: Array = q[8].get("seen", []); var bang := 0.4; var struck := -1.0; sets.values.audio = true; first = true
		var at := Vector3(q[2][0], q[2][1], q[2][2]); var dir := Vector3(q[3][0], 0, q[3][1]); var v: float = q[4]; var gear := 1; var rpm := 900.0; var held := 9.0; var w: Dictionary = q[8].duplicate(); w.erase("seen")
		for i in int(q[9]): var c := Node3D.new(); c.set_meta("kind", ["sedan", "city_bus", "suv", "motorcycle", "exotic_mid"][i]); m.add_child(c); m._traffic[i * 7 + 1] = c; c.position = at + dir * (6.0 + 5.0 * i) + Vector3(3.5, 0, 0)
		var data := PackedFloat32Array(); var last := Time.get_ticks_usec(); var t := 0.0; cap.clear_buffer(); var trail := PackedStringArray(); var most := 0.0; var cost := 0.0; var frames := 0
		var skip := 5.0                                       # the start (4 s opening, beds fading in) is not measured
		while t < float(q[1]) + skip:
			await process_frame; var now := Time.get_ticks_usec()
			if not movie and now - last < 30000: OS.delay_usec(2000); continue
			var dt := 1.0 / 30.0 if movie else (now - last) / 1e6; last = now; t += dt; var a: float = q[5] if t > skip else 0.0; v = maxf(0.0, v + a * dt); held += dt
			if t > skip or v == 0.0: at += dir * v * dt
			var base := v / 0.359 * 60.0 / TAU * 4.54
			if held > (0.6 if a > 2.5 else 1.6):
				if base * ratios[gear - 1] > (3400.0 + 900.0 * clampf(a, 0.0, 5.3)) and gear < 7: gear += 1; held = 0.0
				elif base * ratios[gear - 1] < 1500.0 and gear > 1: gear -= 1; held = 0.0
			rpm = lerpf(rpm, maxf(base * ratios[gear - 1], 900.0 if v < 0.3 else 1100.0), 1.0 - exp(-dt / 0.09))
			if w.has("strike") and t > skip and struck < 0.0: struck = t + float(w.strike) / 0.343; print("  flash ", w.strike, " km away at 0.0 s, thunder due at ", snappedf(struck - skip, 0.1), " s")
			if struck > 0.0 and t >= struck: struck = 1e9; cast.due_ = [["thunder_mid_b", 1.0]]
			if w.has("bangs") and t > skip: bang -= dt; if bang < 0.0: bang = randf_range(0.05, 0.5); cast.due_ = [["firework_far", randf_range(0.2, 1.0)]]
			if w.has("switch"): sets.values.audio = t < skip + 3.0 or t > skip + 6.0
			if not seen.is_empty() and t > skip: var ahead: float = seen[3] + seen[4] * (t - skip) - v * (t - skip); cast.l = [[77, at + dir * ahead + Vector3(-dir.z, 0, dir.x) * seen[5] + Vector3(0, seen[6], 0), seen[0], seen[1], seen[2]]] if ahead > -45.0 and ahead < 318.0 or seen[4] > 0.0 and ahead < 318.0 or seen[6] > 0.0 else []
			m.elapsed += dt; m.car.position = at; m.cam.position = at - dir * 6.0 + Vector3(0, 1.8, 0); m.cam.basis = Basis.looking_at(dir)
			var u := Time.get_ticks_usec(); s.frame({"speed": v, "accel": a, "rpm": rpm, "gear": gear}, w, dt); cost += Time.get_ticks_usec() - u; frames += 1; most = maxf(most, s.scene.get("under", 0.0))
			if first and s.live: first = false; AudioServer.add_bus_effect(0, cap)      # behind the limiter: what the loudspeaker gets
			var b := cap.get_buffer(cap.get_frames_available())
			if t > skip:
				var i := data.size(); data.resize(i + b.size() * 2)
				for x in b: data[i] = x.x; data[i + 1] = x.y; i += 2
		var bytes := PackedByteArray(); bytes.resize(data.size() * 2)
		for i in data.size(): bytes.encode_s16(i * 2, clampi(roundi(data[i] * 32767.0), -32768, 32767))
		var f := AudioStreamWAV.new(); f.format = AudioStreamWAV.FORMAT_16_BITS; f.stereo = true; f.mix_rate = int(AudioServer.get_mix_rate()); f.data = bytes; f.save_to_wav(out.path_join(q[0] + ".wav"))
		print("%-18s voices %2d  v %4.1f  rpm %4.0f  load %.2f  under %.2f  sea %5.0f m  script %.0f us  dropped %d  %s" % [q[0], s.scene.get("voices", 0) + s.scene.get("movers", 0), v, rpm, s.scene.load, most, s.scene.sea_m, cost / maxf(frames, 1), cap.get_discarded_frames(), " ".join(PackedStringArray(s._voice.keys()))])
		s._shut(); m.queue_free(); await process_frame
		for k in range(AudioServer.get_bus_effect_count(0) - 1, -1, -1): AudioServer.remove_bus_effect(0, k)
	quit()
