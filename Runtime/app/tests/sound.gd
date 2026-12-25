extends SceneTree
## Sound logic, nothing played and no built city needed: godot --headless --path . -s tests/sound.gd
## The script is read from Runtime/venue, so it is the current one and not an older plugged copy.
var bad := 0; var n := 0
var S: GDScript
func ok(c: bool, what: String) -> void:
	n += 1
	if not c: bad += 1; print("FAIL ", what)

class Sea extends Node3D:
	var _bed_im := Image.new(); var shore := 200.0
	func _bed_px(p: Vector2) -> Color: return Color(-2.0, 1.0, 0.0) if p.x > shore else Color(2.0, 0.0, 0.0)

func _init() -> void: run.call_deferred()
func run() -> void:
	S = load(ProjectSettings.globalize_path("res://").path_join("../venue/godot/sound.gd").simplify_path())
	ok(S != null and S.can_instantiate(), "sound script parses")
	if S and S.can_instantiate(): _storm(); _decks(); _shore(); _people(); _motors(); _cues()
	print("sound tests: %d checks, %d failed" % [n, bad]); quit(1 if bad else 0)

func _storm() -> void:
	var near := 0; var far := 0.0; var last := 1e9
	for i in 400:
		var s: Dictionary = S.strike(i); far = maxf(far, s.metres); near += int(s.metres < 1000.0)
		ok(s.metres >= 700.0 and s.metres < 11000.0 and absf(s.seconds - s.metres / 340.0) < 0.001, "strike %d is in earshot, thunder late by its distance" % i)
	ok(S.strike(7) == S.strike(7), "a strike keeps its place")
	ok(near > 20 and near < 100 and far > 8000.0, "some near, some far: %d near, farthest %d m" % [near, far])
	for m: float in [700.0, 1500.0, 3000.0, 5000.0, 9000.0]:
		var c: Array = S.clap(m); ok(c[1] > 0.0 and c[1] <= 1.0 and c[0] != str(last), "thunder at %d m" % m)
	# The counter: the first look, a jump of the clock and an unchanged count are silent; only a new strike sounds.
	var x: Node = S.new(); root.add_child(x)
	x._thunder(12); ok(not x.scene.has("strike"), "strikes before the sound was on stay silent")
	for i in 50: x._thunder(12)
	ok(not x.scene.has("strike"), "no thunder without a new strike")
	x._thunder(13); ok(x.scene.get("strike", {}) == S.strike(13), "a new strike sounds")
	x.scene.clear(); x._thunder(90); ok(not x.scene.has("strike"), "a jump of the clock is no thunderstorm")
	x.free()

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
	var c := S.get_script_constant_map(); var want: Array = ["surf_near", "surf_far", "crowd_street", "club_far", "insects_night", "deck_above", "deck_joint_thump", "water_lap_soft", "gull_laugh_a", "gull_laugh_b", "gull_laugh_c", "gulls_far", "thunder_near", "thunder_mid", "thunder_mid_b", "thunder_far", "thunder_roll", "veh_petrol"]
	for q: Array in c.CUES: want.append(q[1])
	want.append_array(c.MOTORS.values()); want.append_array(c.LINING.values())
	for id: String in want: ok(have.has(id), "in the library: " + id)
