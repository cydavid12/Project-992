extends SceneTree
## Sound logic, nothing played and no built city needed: godot --headless --path . -s tests/sound.gd
## The script is read from Runtime/venue, so it is the current one and not an older plugged copy.
var bad := 0; var n := 0
var S: GDScript
func ok(c: bool, what: String) -> void:
	n += 1
	if not c: bad += 1; print("FAIL ", what)

class Sea extends Node3D:
	var _bed_im := Image.new(); var _open_im := Image.new(); var shore := 200.0
	func _px(_im: Image, p: Vector2) -> Color: return Color(-2.0, 1.0, 0.0) if p.x > shore else Color(2.0, 0.0, 0.0)

func _init() -> void: run.call_deferred()
func run() -> void:
	S = load(ProjectSettings.globalize_path("res://").path_join("../venue/godot/sound.gd").simplify_path())
	ok(S != null and S.can_instantiate(), "sound script parses")
	if S and S.can_instantiate(): _storm(); _pass(); _train(); _switch(); _decks(); _shore(); _people(); _motors(); _cues()
	print("sound tests: %d checks, %d failed" % [n, bad]); quit(1 if bad else 0)

## Thunder: heavens.gd says when; the recording fits the distance, farther is softer and later.
func _storm() -> void:
	var last := [0.0, "", 9.0]; var kinds := {}
	for km: float in [0.5, 1.0, 1.5, 2.5, 4.0, 5.5, 8.0, 12.0]: var t: Array = CastHeavens.Plan.thunder(km); ok(t[0] > last[0] and t[2] <= last[2] and absf(t[0] - km / 0.343) < 0.01, "thunder at %.1f km: later and softer" % km); kinds[t[1]] = true; last = t
	ok(kinds.size() == 5, "five recordings of thunder by distance")

## Doppler, sirens and other movers without a city: a patrol car passes us at 21 m/s while we drive 12 m/s the other way, and the world gets a new origin on the way.
func _pass() -> void:
	var M: GDScript = S.get_script_constant_map().Mover
	ok(absf(M.doppler(Vector3(100, 0, 0), Vector3(-34.3, 0, 0), Vector3.ZERO) - 1.111) < 0.002 and M.doppler(Vector3(100, 0, 0), Vector3(20, 0, 0), Vector3(20, 0, 0)) == 1.0, "Doppler: higher when it comes, none beside us at the same speed")
	var fake := GDScript.new(); fake.source_code = "extends Node3D\nvar origin := [0.0, 0.0, 0.0]\nvar cam := Camera3D.new()\nvar _traffic := {}\n"; fake.reload(); var m: Node3D = fake.new(); root.add_child(m); m.add_child(m.cam)
	var g := GDScript.new(); g.source_code = "extends Node\nvar l := []\nfunc heard() -> Array: return l\n"; g.reload(); var cast: Node = g.new(); m.add_child(cast); cast.add_to_group("sounding")
	var x: Node = S.new(); x.main = m; x.list = {}; m.add_child(x); var most := 0.0; var least := 9.0; var jump := 0.0; var before := 1.0; var r := RandomNumberGenerator.new(); r.seed = 4; var t := 0.0; var me := 0.0; var wrong := 0.0
	while t < 34.0:
		var dt := r.randf_range(0.028, 0.040); t += dt; me += 12.0 * dt; var it := 320.0 - 21.0 * t
		if t > 8.0: m.origin = [256.0, 0.0, 0.0]
		m.cam.global_position = Vector3(me - m.origin[0], 2, 0); cast.l = [[77, Vector3(it, 1, -4), "suv", true, "police_oncoming"]] if it - me > -45.0 else []
		x._move(dt)
		if x._movers.has(77):
			var q: Object = x._movers[77]; most = maxf(most, q.shift); least = minf(least, q.shift)
			if t > 1.0: jump = maxf(jump, absf(q.shift - before))
			wrong = maxf(wrong, absf(q.at.x - it)); before = q.shift
	ok(absf(most - 343.0 / 310.0) < 0.006 and absf(least - 343.0 / 376.0) < 0.006, "the siren falls from %.3f to %.3f as it passes" % [most, least]); ok(jump < 0.06, "no jump of the pitch, also over a new origin and uneven pictures: %.3f" % jump)
	ok(wrong < 2.0, "it drives on by itself after it is no longer drawn: %.1f m off" % wrong); ok(x._movers.is_empty(), "and is given up when it is far"); m.free()

## A train of 6 cars over a level crossing: wheels, engine, bell, and the horn's four blasts once for the crossing, also when it is asked for in every picture.
func _train() -> void:
	var g := GDScript.new(); g.source_code = "extends Node\nvar l := []\nvar core: Object\nfunc movers() -> Array: return l\n"; g.reload(); var c := GDScript.new(); c.source_code = "extends RefCounted\nvar rail: Object\nvar gates := [1]\nvar q := []\nfunc shown() -> Array: return q\n"; c.reload()
	var k := GDScript.new(); k.source_code = "extends Node3D\nvar director: Node\n"; k.reload(); var m: Node3D = k.new(); var d: Node = g.new(); var core: Object = c.new(); core.rail = core; d.core = core; m.director = d; m.add_child(d); root.add_child(m)
	var x: Node = S.new(); x.main = m; m.add_child(x); x.live = true; x.list = {"train_horn": {"kind": "event"}}; var s := 1500.0; var all := []; var rang := 0; var longest := 0.0
	while s > -300.0:
		s -= 0.8; all = []; var cars := []; for i in 6: cars.append([Vector3(s + 26.0 * i, 0, 60), Vector3(-1, 0, 0), "coach"])
		d.l = [{"what": "train", "kind": "commuter", "id": 5, "cars": cars}]; core.q = [{"id": 0, "at": Vector3(0, 0, 60), "bell": s < 500.0 and s > -160.0, "horn": s}]
		x._rail(Vector3.ZERO, all); if all.any(func(q: Array) -> bool: return q[3] == "bell"): rang += 1
		for q: Array in all: if q[3] == "train_wheels" and s < 0.0 and s > -130.0: longest = maxf(longest, (q[2] as Vector3).length())
	ok(x._soon.size() == 4, "long, long, short, long, once: %d blasts" % x._soon.size()); ok(rang > 700, "the bell rings while the lamps blink"); ok(longest < 63.0, "the wheels are heard at the nearest car: %.0f m" % longest); core.rail = null; x._soon.clear(); m.free()

## The switch: nothing exists while it is off, opening and closing are gliding, a pause closes as well.
func _switch() -> void:
	var x: Node = S.new(); var fake := GDScript.new(); fake.source_code = "extends Node3D\nvar settings: Object = null\nfunc part(_n: String) -> Node: return null\n"; fake.reload(); var ven: Node = fake.new(); root.add_child(ven)
	var k := GDScript.new(); k.source_code = "extends RefCounted\nvar values := {\"audio\": false}\nfunc has(_k: String) -> bool: return false\nfunc num(_k: String, d := 0.0) -> float: return d\n"; k.reload(); ven.settings = k.new(); var q := GDScript.new(); q.source_code = "extends Node3D\nvar opt: Object\n"; q.reload(); var m: Node3D = q.new(); m.opt = ven.settings; root.add_child(m); x.main = m; x.venue = ven; root.add_child(x)
	var buses := AudioServer.bus_count; var fx := AudioServer.get_bus_effect_count(0); x.list = {"a": {"kind": "event"}}; x.frame({}, {}, 0.033)
	ok(not x.live and not x.is_processing() and x.get_child_count() == 0 and AudioServer.bus_count == buses, "off: no bus, no player, not even a process call")
	ven.settings.values.audio = true; x._settings(); x._open(); var last := -99.0; var step := 0.0; var up := 0
	while x._level < 1.0 and up < 400:
		x._process(0.033); var now := db_to_linear(x._amp.volume_db); step = maxf(step, absf(now - maxf(last, 0.0))); last = now; up += 1
	ok(up > 100 and step < 0.02 and last > 0.3, "opens over four seconds the first time, no step larger than %.3f" % step); ok(AudioServer.bus_count > buses and not AudioServer.is_bus_mute(0), "the buses are there")
	for b: String in S.get_script_constant_map().ECHO: ok(not AudioServer.is_bus_effect_enabled(AudioServer.get_bus_index("venue_" + b), 0), "no echo is worked out in the open: " + b)
	x.hold(true); var down := 0
	while x.live and down < 400: x._process(0.033); down += 1
	ok(down > 10 and down < 35, "a pause closes in under a second (%d pictures)" % down); ok(AudioServer.bus_count == buses and AudioServer.get_bus_effect_count(0) == fx and x.get_child_count() == 0 and not x.is_processing(), "and nothing is left")
	x.free(); ven.free(); m.free(); AudioServer.set_bus_mute(0, false)

## The set drive of Miami against the laser-measured decks.
func _decks() -> void:
	var here := ProjectSettings.globalize_path("res://").path_join("..").simplify_path()
	var d: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(here + "/venue/godot/sound_decks_miami.json"))
	var line: Array = JSON.parse_string(FileAccess.get_file_as_string(here + "/director/paths/miami.json")).line
	var under: Array[float] = []; var on := 0; var most := 0.0; var t := Time.get_ticks_usec()
	for i in line.size():
		var p := Vector3(line[i][0], line[i][1], line[i][2]); var o: Vector2 = S.overhead(d.over, p)
		if o.x > 0.5: under.append(i * 0.005); ok(o.y > 3.5 and o.y < 20.0, "room to drive through at km %.2f: %.1f m" % [i * 0.005, o.y])
		if S.joints(d.on, p) > 0.0: on += 1; ok(S.joints(d.on, p) >= 10.0, "joints not closer than 10 m")
	most = (Time.get_ticks_usec() - t) / float(line.size())
	for km: float in [3.41, 8.985, 14.79, 16.41, 16.5]: ok(under.any(func(q: float) -> bool: return absf(q - km) < 0.03), "a deck overhead at km %.2f" % km)
	ok(under.size() * 5 < 260, "open sky elsewhere: %d m under decks" % (under.size() * 5)); ok(not under.any(func(q: float) -> bool: return q < 3.3 or q > 17.0), "none on Ocean Drive, the causeway or Collins")
	ok(on * 5 > 1500 and on * 5 < 5000, "%d m on bridge decks" % (on * 5)); print("  under decks ", under.size() * 5, " m, on decks ", on * 5, " m; one look costs ", snappedf(most, 0.1), " microseconds here")
	ok(S.room_seconds(5.0) < S.room_seconds(13.0) and S.room_seconds(13.0) < 1.5, "higher deck, longer echo")

func _shore() -> void:
	var last := 9.0
	for m: float in [30.0, 80.0, 150.0, 200.0, 300.0, 450.0, 600.0]:
		var s: Vector2 = S.surf(m, 4.0); var e := Vector2(s.x, s.y * 0.56).length()      # the far recording is 5 dB softer
		ok(e < last, "surf fades with distance at %d m" % m); last = e
	var real: GDScript = load("res://ocean/ocean.gd"); var props := real.get_script_property_list().map(func(q: Dictionary) -> String: return q.name); var calls := real.get_script_method_list().map(func(q: Dictionary) -> String: return q.name)
	ok("_bed_im" in props and "_open_im" in props and "_px" in calls, "the real sea still has the maps that the surf is heard by")
	ok(S.surf(700.0, 20.0).length() == 0.0 and S.surf(9999.0, 20.0) == Vector2.ZERO, "no surf far inland"); ok(S.surf(150.0, 12.0).length() > S.surf(150.0, 1.0).length(), "wind raises the surf")
	# The shoreline is found in the sea's own depth map, to the east here.
	var fake := GDScript.new(); fake.source_code = "extends Node3D\nvar slug := \"miami\"\nvar place := {\"sea_level\": 0.0}\nvar origin := [0.0, 0.0, 0.0]\nvar car: Node3D\nvar ocean: Node3D\nvar elapsed := 0.0\n"; fake.reload()
	var m: Node3D = fake.new(); root.add_child(m); m.car = Node3D.new(); m.add_child(m.car); m.ocean = Sea.new(); m.add_child(m.ocean)
	var x: Node = S.new(); x.main = m; root.add_child(x)
	for i in 32: x._surroundings(Vector3(0, 3, 0), 0.033, 0.0)
	ok(absf(x._sea.sea - 200.0) < 65.0 and x._sea.to.dot(Vector2(1, 0)) > 0.98, "shore 200 m to the east found: %.0f m" % x._sea.sea)
	m.ocean.shore = 5000.0
	for i in 32: x._surroundings(Vector3(0, 3, 0), 0.033, 0.0)
	ok(x._sea.sea > 9000.0 and x._sea.water > 9000.0, "inland: no water"); x.free(); m.free()

func _people() -> void:
	ok(S.evening(21.5, 21.5, true) > 0.95 and S.evening(5.0, 21.5, true) < 0.05 and S.evening(6.5, 21.5, true) < 0.05, "terraces full in the evening, empty at dawn")
	ok(S.evening(13.0, 21.5, true) > 0.05 and S.evening(13.0, 21.5, true) < S.evening(19.0, 21.5, true), "lunch is quieter than the evening")
	ok(S.evening(21.5, 21.5, false) < S.evening(21.5, 21.5, true), "a weekday is quieter")
	for h in 48: ok(absf(S.evening(h * 0.5, 21.5, true) - S.evening(h * 0.5 + 0.02, 21.5, true)) < 0.03, "no jump at %.1f h" % (h * 0.5))

func _motors() -> void:
	ok(S.revs(0.0) == 0.5, "idles when it stands")
	for v in range(1, 40): ok(S.revs(v) >= 0.85 and S.revs(v) <= 1.5, "engine speed in reach at %d m/s" % v)

## Every sound the script can ask for by name exists in the library's list.
func _cues() -> void:
	var man: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(ProjectSettings.globalize_path("res://").path_join("../../Audio/manifest.json").simplify_path())); var have: Dictionary = man.layers.merged(man.extra_layers)
	var c := S.get_script_constant_map(); var want: Array = ["surf_near", "surf_far", "crowd_street", "club_far", "insects_night", "deck_above", "deck_joint_thump", "water_lap_soft", "gull_laugh_a", "gull_laugh_b", "gull_laugh_c", "gulls_far", "thunder_near", "thunder_mid", "thunder_mid_b", "thunder_far", "thunder_roll", "veh_petrol", "siren_police", "siren_ambulance", "rain_roof", "firework_far", "crash_metal", "tyre_screech"]
	for q: Array in c.CUES: want.append(q[1])
	for q: Array in c.MOTORS.values(): want.append(q[0])
	want.append_array(c.LINING.values())
	for id: String in want: ok(have.has(id), "in the library: " + id)
