extends SceneTree
## What the Mac says, the calendar, the drone show and the banner plane: godot --headless --path Runtime/app -s tests/reacts.gd
var bad := 0; var n := 0
func ok(c: bool, what: String) -> void:
	n += 1
	if not c: bad += 1; print("FAIL ", what)
func at(y: int, m: int, d: int, h := 12) -> float: return float(Time.get_unix_time_from_datetime_dict({"year": y, "month": m, "day": d, "hour": h, "minute": 0, "second": 0}))

class Roads:
	var nl := 10; var conn_tls := [-1, 0, 0]; var red := 0.0
	func until_red(_c: int, _t: float) -> float: return red
class Sim:
	var path := [PackedInt32Array([3, 10, 4, 11, 5])]; var pi := PackedInt32Array([0]); var start := [PackedFloat64Array([100.0, 140.0, 150.0, 190.0, 200.0])]; var odo := PackedFloat64Array([120.0]); var now := 0.0
class Core:
	var graph := Roads.new(); var sim := Sim.new()

func _init() -> void: _senses(); _reacts(); _calendar(); _birthday(); _drones(); _plane(); _crop(); print("P992 reacts: %d checks, %d failed" % [n, bad]); quit(1 if bad else 0)

func _senses() -> void:
	var box := [{}]; var s := Senses.new(); s.dir = OS.get_cache_dir()
	s.ask = func(op: int, a := 0, _b := 0) -> float: return box[0].get([op, a], box[0].get(op, -1.0))
	ok(not s.quiet() and s.music(1.0) == 0.0 and s.others_cpu() == 0.0 and s.others_cpu() == 0.0, "a Mac that answers nothing changes nothing")
	box[0] = {[Mac.CPU_TICKS, 0]: 100.0, [Mac.CPU_TICKS, 1]: 1000.0, Mac.CPU_SECONDS: 50.0}; s.others_cpu()
	box[0] = {[Mac.CPU_TICKS, 0]: 106.0, [Mac.CPU_TICKS, 1]: 1010.0, Mac.CPU_SECONDS: 52.0}; ok(is_equal_approx(s.others_cpu(), 0.4), "our own processor time is not somebody else's load")
	box[0] = {[Mac.CPU_TICKS, 0]: 1.0, [Mac.CPU_TICKS, 1]: 9.0, Mac.CPU_SECONDS: 53.0}; ok(s.others_cpu() == 0.0, "a counter that starts again is no load")
	ok(Senses.others_gpu(97.0, 32.0, 33.3) < 0.02 and Senses.others_gpu(97.0, 60.0, 33.3) == 0.0 and absf(Senses.others_gpu(95.0, 10.0, 33.3) - 0.65) < 0.01 and Senses.others_gpu(95.0, 0.0, 33.3) == 0.0 and Senses.others_gpu(-1.0, 10.0, 33.3) == 0.0, "a chip busy with our own picture is no reason to empty the city")
	box[0] = {Mac.OTHERS_AUDIO: 1.0}; s.music(1.0); s.music(1.0); ok(s.music(1.0) == 0.0, "a ping is no music"); for i in 6: s.music(1.0)
	ok(s.music(1.0) == 1.0 and not s.quiet(), "music is, and it is not quiet"); box[0] = {}; ok(s.music(1.0) == 0.0, "music over")
	box[0] = {Mac.OTHERS_AUDIO: 2.0}; ok(s.quiet(), "a call: quiet"); box[0] = {Mac.FOCUS: 1.0}; ok(s.quiet(), "Focus: quiet"); box[0] = {}
	var f := s.dir.path_join(Senses.QUIET_FILE); FileAccess.open(f, FileAccess.WRITE).store_string(""); ok(s.quiet(), "the file: quiet"); DirAccess.remove_absolute(f); ok(not s.quiet(), "and over")
	var h := Senses.new(); var seen := []; for i in 50: seen.append(h.heat_for_picture(2, 1.0))
	ok(seen[0] == 1 and seen[40] == 1 and seen[49] == 2 and h.heat_for_picture(3, 1.0) == 3 and Senses.new().heat_for_picture(1, 1.0) == 1, "heat: extras first, the picture after 45 s, critical at once")
	var core := Core.new(); var l := Senses.lamp(core); ok(l.light_red and is_equal_approx(l.light_m, 70.0), "the next lamp on our way %s" % l)
	core.graph.red = 20.0; ok(not Senses.lamp(core).light_red, "green"); core.sim.odo[0] = 195.0; core.graph.red = 0.0; ok(not Senses.lamp(core).light_red, "a lamp behind us does not count"); ok(not Senses.lamp(null).light_red, "no roads, no lamp")

func _reacts() -> void:
	var R: GDScript = load("res://core/reactions.gd"); var settle := func(s: Dictionary) -> Dictionary:
		var r: Object = R.new(); var o := {}
		for i in 20: o = r.observe(s, 1.0)
		return o
	ok(settle.call({"on_battery": true, "battery": -1.0}).pace == settle.call({"on_battery": true, "battery": 0.9}).pace, "an unknown charge is not an empty battery")
	var low: Dictionary = settle.call({"low_power": true}); ok(is_equal_approx(low.pace, 0.94) and is_equal_approx(low.extras, 0.45) and low.sound == 1.0, "Low Power Mode with the plug in: calm %s" % low)
	ok(is_equal_approx(settle.call({"hour": 23.5}).sound, 0.6) and is_equal_approx(settle.call({"hour": 3.0}).sound, 0.6) and settle.call({"hour": 14.0}).sound == 1.0 and settle.call({"hour": -1.0}).sound == 1.0, "softer at night")
	ok(is_equal_approx(settle.call({"music": 1.0, "hour": 14.0}).sound, 0.5) and is_equal_approx(settle.call({"music": 1.0, "quiet": true, "hour": 2.0}).sound, 0.35), "under somebody's music, and quietest when quiet")
	ok(R.crowd(0.0) == 0.55 and R.crowd(1.0) == 1.0 and R.crowd(9.0) == 1.0, "the city never empties")
	var r: Object = R.new(); r.observe({"on_battery": true}, 1.0); var top := 0.0; for i in 20: top = maxf(top, r.observe({"on_battery": false, "light_red": true, "light_m": 60.0}, 1.0).pace)
	ok(top <= 1.0, "plugged in before a red light: no push")

func _calendar() -> void:
	ok(Calendar.weekday(2026, 12, 25) == 5 and Calendar.weekday(2024, 2, 29) == 4 and Calendar.weekday(1970, 1, 1) == 4, "weekdays")
	ok(Calendar.nth(2026, 11, 4, 4) == 26 and Calendar.nth(2027, 5, 1, -1) == 31 and Calendar.nth(2026, 5, 1, -1) == 25 and Calendar.nth(2025, 12, 5, 1) == 5, "Thanksgiving, Memorial Day, first Friday")
	var is_ := func(k: String, t: float) -> bool: return k in Calendar.today(t)
	ok(is_.call("holidays", at(2026, 12, 25)) and is_.call("holidays", at(2026, 11, 27)) and is_.call("holidays", at(2027, 1, 6)) and not is_.call("holidays", at(2026, 11, 26)) and not is_.call("holidays", at(2027, 1, 8)), "holiday lights from the day after Thanksgiving to Epiphany")
	ok(Calendar.today(at(2026, 12, 31, 20))[0] == "new_year" and Calendar.today(at(2027, 1, 1, 1))[0] == "new_year" and not is_.call("new_year", at(2026, 12, 31, 10)) and not is_.call("new_year", at(2027, 1, 2, 9)), "New Year")
	ok(is_.call("independence", at(2027, 7, 4, 22)) and is_.call("independence", at(2027, 7, 5, 1)) and not is_.call("independence", at(2027, 7, 5, 12)), "the night of the 4th lasts until three")
	ok(is_.call("halloween", at(2026, 10, 31, 23)) and is_.call("art_week", at(2025, 12, 5)) and not is_.call("art_week", at(2025, 12, 12)) and is_.call("memorial_weekend", at(2026, 5, 23)) and is_.call("deco_weekend", at(2026, 1, 10)) and is_.call("pride", at(2027, 4, 10)), "the other days")
	ok(Calendar.today(at(2026, 6, 16)).is_empty() and Calendar.people(PackedStringArray()) == 1.0 and Calendar.lights(PackedStringArray()).is_empty(), "an ordinary day is ordinary")
	var plain := 0; for k in 365: plain += int(Calendar.today(at(2027, 1, 1) + k * 86400.0).is_empty())
	ok(plain > 250, "most days are ordinary (%d)" % plain)
	for k: String in Calendar.DAYS: ok(Calendar.DAYS[k].people >= 0.7 and Calendar.DAYS[k].people <= 1.4 and Calendar.banner(PackedStringArray([k]), 4).length() > 5, "day " + k)

func _birthday() -> void:
	var s := Settings.new(); for k: String in ["birthday", "birthday_name"]: s.values[k] = ""
	s.values.birthday_seen = -1; var f := OS.get_cache_dir().path_join("p992_birthday.txt"); FileAccess.open(f, FileAccess.WRITE).store_string("06-15 Sam\n")
	ok(Occasions.read_file(f, s) and s.values.birthday == "06-15" and s.values.birthday_name == "Sam", "the file is read"); var b := Birthday.new(s)
	ok(b.lines() == PackedStringArray(["HAPPY BIRTHDAY", "SAM"]), "two lines"); ok(b.due({"year": 2027, "month": 6, "day": 15}, 22 * 3600 + 3599), "due in the evening"); b.shown(2027)
	ok(not Birthday.new(s).due({"year": 2027, "month": 6, "day": 15}, 22 * 3600 + 3599) and Birthday.new(s).due({"year": 2028, "month": 6, "day": 15}, 22 * 3600 + 3599), "once a year, also after a restart")
	FileAccess.open(f, FileAccess.WRITE).store_string("nonsense 13-45"); ok(not Occasions.read_file(f, s) and s.values.birthday == "" and s.values.birthday_name == "", "a damaged file celebrates nobody"); DirAccess.remove_absolute(f)
	ok(not Occasions.read_file(f, s), "no file")

func _drones() -> void:
	var o := DroneShow.outline("HAPPY", 24.0, 2.6); var box := Rect2(o[0], Vector2.ZERO); for p in o: box = box.expand(p)
	ok(absf(box.size.y - 24.0) < 1.5 and absf(box.get_center().x) < 2.5 and absf(box.get_center().y) < 1.0 and box.size.x > 70.0 and box.size.x < 140.0, "letters 24 m high, centred %s" % box)
	var near := INF; for i in o.size(): for j in i: near = minf(near, o[i].distance_to(o[j]))
	ok(near > 0.9, "no two drones closer than 0.9 m in the figure (%.2f)" % near)
	for lines: PackedStringArray in [PackedStringArray(["HAPPY BIRTHDAY"]), PackedStringArray(["HAPPY BIRTHDAY", "MAXIMILIANAA"])]:
		var d := DroneShow.new(); root.add_child(d); d.start(lines, PackedFloat64Array([1000.0, 3.0, 2000.0]), Vector3(1, 0, 0)); var t := 0.0; while d.fly(0.1, PackedFloat64Array([1024.0, 0.0, 2048.0]), 4.0) and t < 200.0: t += 0.1
		ok(absf(t - DroneShow.seconds()) < 0.5 and d.multimesh.instance_count <= DroneShow.MOST and d.position.is_equal_approx(Vector3(1000 + DroneShow.FAR - 1024, 168, -48)), "%s: %d drones, %.0f s, over the bay" % [lines, d.multimesh.instance_count, t])
		var low := INF; for i in d.multimesh.instance_count: low = minf(low, d.multimesh.get_instance_transform(i).origin.y) if DisplayServer.get_name() != "headless" else -163.0
		ok(low > -166.0, "and back on the water, not under it"); d.free()

func _plane() -> void:
	var p := BannerPlane.new(); root.add_child(p); p.start("HAPPY NEW YEAR", PackedFloat64Array([0.0, 2.0, 0.0]), Vector3(0, 0, -1)); var o := PackedFloat64Array([0.0, 0.0, 0.0]); var car := 0.0; var seen := 0.0; var near := INF; var t := 0.0; var tris := 0
	while p.fly(0.1, o, 5.0) and t < 100.0:
		t += 0.1; car += 2.7; var v := p.position - Vector3(0, 2, -car); near = minf(near, v.length()); var ahead := -v.z
		if ahead > 0.0 and absf(v.x) / ahead < tan(deg_to_rad(27.0)) and (v.y - 1.7) / ahead < tan(deg_to_rad(13.4)): seen += 0.1
	ok(seen > 18.0 and near > 80.0, "the plane stays in the picture %.0f s at causeway speed, never nearer than %.0f m" % [seen, near]); ok(p.length > 15.0 and p.length < 40.0, "banner %.1f m" % p.length)
	for m: MeshInstance3D in p.find_children("*", "MeshInstance3D", true, false): for s in m.mesh.get_surface_count(): var a := m.mesh.surface_get_arrays(s); tris += (a[Mesh.ARRAY_INDEX].size() if a[Mesh.ARRAY_INDEX] else a[Mesh.ARRAY_VERTEX].size()) / 3
	ok(tris < 8000, "triangles %d" % tris); print("plane and banner: ", tris, " triangles"); p.free()

func _crop() -> void:
	var W: GDScript = load("res://core/wallpaper.gd"); var pic := Vector2(2940, 1912)
	for d: Vector2 in [Vector2(2940, 1912), Vector2(3840, 2160), Vector2(3440, 1440), Vector2(1440, 2560), Vector2(5120, 2880)]:
		var c: Rect2 = W.crop(pic, d); ok(absf(c.size.x / c.size.y - pic.x / pic.y) < 0.001 and c.position.x <= 0.01 and c.position.y <= 0.01 and c.end.x >= d.x - 0.01 and c.end.y >= d.y - 0.01, "%s: filled, not stretched" % d)
		var car := c.position + c.size * Vector2(0.5, 0.80); ok(car.y < d.y and absf(car.x - d.x * 0.5) < 1.0, "%s: the wheels of the Porsche are on it" % d)
