extends SceneTree
## The city on its days (core/holiday.gd): which set on which local date, New Year's midnight while driving, lights there before they are seen, nothing left behind, the budget.
##   godot --headless --path Runtime/app -s tests/holiday.gd        about ten seconds; without the plants (tools/plug_in.sh) only the calendar and the data are checked
var bad := 0; var n := 0
func ok(yes: bool, what: String) -> void:
	n += 1
	if not yes: bad += 1; print("FAIL ", what)
class Rig extends Node:
	var sun_dir := Vector3(0, -0.4, 0.9)
	func kcd_to_picture() -> float: return 60.0
class Leaves extends RefCounted:
	var up := 0.0; var list := [{"id": 0, "at": Vector2(-2833.1, 752.0), "deck": 9.61, "axis": Vector2(0.042, 0.99912), "pivots": [[-2833.898, 8.492, 733.017], [-2832.302, 8.511, 770.983]]}]
	func shown() -> Array: return [{"id": 0, "open": up, "gate": 0.0, "lamps": false}]
class Core extends RefCounted:
	var bascule := Leaves.new()
class Drive extends Node:
	var core := Core.new()
	func weather() -> Dictionary: return {}
class Field extends Node3D:
	var _base := Vector3(3072, 0, -256); var tiles := {}
class Plants extends Node3D:
	var field := Field.new()
	func _init() -> void: add_child(field)
class App extends Node3D:
	var slug := "miami"; var director := Drive.new(); var nature := Plants.new(); var _tile_field: Node3D; var origin := PackedFloat64Array([3072.0, 0.0, -256.0]); var cam := Camera3D.new(); var rig := Rig.new(); var weather_fixed := {}; var unix := 0.0
	func civil_unix() -> float: return unix
	func _init() -> void: for c: Node in [director, nature, cam, rig]: add_child(c)

func set_on(day: String) -> String: return Holiday.of(Time.get_datetime_dict_from_datetime_string(day + "T12:00:00", false)).get("id", "")
func at(when: String) -> float: return Time.get_unix_time_from_datetime_string(when)

func _init() -> void: _run.call_deferred()
func _run() -> void:
	for q: Array in [["2026-11-30", ""], ["2026-12-01", "christmas"], ["2026-12-26", "christmas"], ["2026-12-31", "christmas"], ["2027-01-01", "christmas"], ["2027-01-06", "christmas"], ["2027-01-07", ""], ["2027-02-11", ""], ["2027-02-14", "valentine"], ["2027-02-15", ""],
		["2027-06-28", "pride"], ["2027-07-01", ""], ["2027-07-04", "independence"], ["2027-07-05", ""], ["2027-10-23", ""], ["2027-10-31", "halloween"], ["2027-11-01", ""], ["2026-11-25", ""], ["2026-11-26", "thanksgiving"], ["2026-11-29", "thanksgiving"], ["2027-11-25", "thanksgiving"], ["2028-11-23", "thanksgiving"], ["2028-11-22", ""], ["2028-02-29", ""]]:
		ok(set_on(q[0]) == q[1], "%s: %s, not %s" % [q[0], q[1], set_on(q[0])])
	ok(not Holiday.eve(at("2026-12-31T15:59:00")) and Holiday.eve(at("2026-12-31T16:00:00")) and Holiday.eve(at("2027-01-01T02:59:00")) and not Holiday.eve(at("2027-01-01T03:00:00")) and Holiday.crowd(at("2026-12-31T22:00:00")) > 1.0 and Holiday.crowd(at("2026-12-30T22:00:00")) == 1.0, "New Year's Eve from four in the afternoon to three at night")
	var j: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://core/holiday.json"))
	ok(j.trunks.size() == 16 and j.trunks.values().all(func(r: Array) -> bool: return r.size() == 12 and r.all(func(q: Array) -> bool: return q[3] > 0.05 and q[3] < 0.6)), "sixteen palms with twelve rings each")
	ok(j.fronts.size() > 50 and j.way.size() > 800, "%d fronts, %d points of the way" % [j.fronts.size(), j.way.size()])
	if ResourceLoader.exists("res://nature/shaders/nature.gdshaderinc"): _drive(j)
	else: print("no plants here: the calendar only")
	print("P992 holiday: %d checks, %d failed" % [n, bad]); quit(1 if bad else 0)

func highest(h: Holiday) -> float:
	var y := -1e9; var b := h.lines.multimesh.buffer
	for r in h.lines.multimesh.visible_instance_count: y = maxf(y, maxf(b[r * 16 + 7], b[r * 16 + 7] + b[r * 16 + 4]))
	return y

## A street of palms along the real way of Ocean Drive, km .2 to 1.2, in tiles of the plant field, and a night drive through it.
func _drive(j: Dictionary) -> void:
	var app := App.new(); root.add_child(app); var way: Array = j.way.filter(func(q: Array) -> bool: return q[2] >= 200 and q[2] <= 1200); var f: Field = app.nature.field; var made := {}
	for i in range(0, way.size() - 1):
		var a := Vector2(way[i][0], way[i][1]); var d := (Vector2(way[i + 1][0], way[i + 1][1]) - a).normalized(); var side := Vector2(-d.y, d.x)
		for s: float in [-9.0, 9.0, 40.0]: var p := a + side * s; made.get_or_add(Vector2i(floori(p.x / 256), floori(p.y / 256)), []).append(p)      # the third stands in the park: not dressed
	var come := func(k: Vector2i) -> void:
		var rows := PackedFloat32Array()
		for p: Vector2 in made[k]: rows.append_array([1.0, 0.0, 0.0, p.x - f._base.x, 0.0, 1.0, 0.0, 1.8, 0.0, 0.0, 1.0, p.y - f._base.z, 0.4, 0.1, 0.3, 1.0])
		f.tiles[k] = {"n": k.x * 1000 + k.y, "t": 1.0, "rows": rows, "cells": {Vector2i.ZERO: {"palm_coconut|0": Vector2i(0, rows.size() / 16)}}}
	var h := Holiday.new(); h.main = app; h.set_process(false); app.add_child(h); app.unix = at("2026-11-30T23:59:50"); h._process(1.1); ok(h.palms == null and h.get_child_count() == 0, "an ordinary day: nothing is made")
	for k: Vector2i in made: come.call(k)
	app.unix = at("2026-12-26T20:00:00"); h._process(1.1); var first := {}; var worst := Vector4i.ZERO; var most := 0; var late := 0
	for i in way.size() - 1:
		var q: Array = way[i]; var to: Array = way[i + 1]; app.cam.position = Vector3(q[0] - app.origin[0], 3.4, q[1] - app.origin[2]); app.cam.look_at(Vector3(to[0] - app.origin[0], 3.4, to[1] - app.origin[2]))
		for k in 3: h._process(1.0 / 30.0)
		most = maxi(most, h.triangles()); worst = Vector4i(maxi(worst.x, h.drawn.x), maxi(worst.y, h.drawn.y), maxi(worst.z, h.drawn.z), maxi(worst.w, h.drawn.w)); var eye := Vector3(q[0], 0, q[1])
		var b := h.palms.multimesh.buffer
		for r in h.palms.multimesh.visible_instance_count:
			if b[r * 16 + 12] > 15.5: continue
			var p := Vector3(b[r * 16 + 3], 0, b[r * 16 + 11]) + h._base; var key := Vector2i(roundi(p.x * 10.0), roundi(p.z * 10.0))
			if not first.has(key): first[key] = Vector2(p.x - eye.x, p.z - eye.z).length(); if i > 0 and first[key] < 250.0: late += 1
	ok(worst.x > 60 and worst.y > 20 and worst.z > 10 and worst.w > 3, "palms, strings, swags and trees are hung: %s" % worst)
	ok(late == 0, "%d of %d palms got their lights closer than 250 m" % [late, first.size()]); ok(most <= Holiday.MOST_TRIANGLES, "%d triangles" % most); ok(h.get_child_count() <= 4, "at most four draw calls")
	ok(is_equal_approx(h._on, 1.0), "at night they are lit"); print("holiday: most %s, %d triangles, first seen at %.0f m or more" % [worst, most, first.values().min()])
	var t0 := Time.get_ticks_usec(); for i in 20: h._stale = true; h.step(0.0)
	print("holiday: choosing anew every %d m takes %.2f ms here" % [int(Holiday.STEP), (Time.get_ticks_usec() - t0) / 20000.0])
	# park palms stay dark, and of the street's nearly all are lit
	ok(first.size() < (way.size() - 1) * 2 and first.size() > (way.size() - 1) * 1.6, "%d of %d palms of the street are dressed, none of the park" % [first.size(), (way.size() - 1) * 2])
	app.rig.sun_dir = Vector3(0, 0.5, 0.8); for i in 260: h._process(1.0 / 30.0)
	ok(h._on == 0.0 and h.palms.multimesh.visible_instance_count > 0, "off by day, the wires stay"); app.rig.sun_dir = Vector3(0, -0.4, 0.9); for i in 260: h._process(1.0 / 30.0)
	# a tile leaves and its lights go with it; the origin moves and nothing on the ground does
	var here := h.position + Vector3(app.origin[0], 0, app.origin[2]); app.origin[0] += 256.0; h._process(0.03); ok((h.position + Vector3(app.origin[0], 0, app.origin[2])).distance_to(here) < 0.01, "the lights stay on the ground when the origin moves"); app.origin[0] -= 256.0
	# New Year's midnight at the wheel
	var was := h.palms; app.unix = at("2026-12-31T23:59:58"); h._process(1.1); for i in 4: h._process(0.03)
	var strings := h.drawn.y; ok(h.party and h.palms == was, "New Year's Eve: more strings, the same palms"); app.unix = at("2027-01-01T00:00:01"); h._process(1.1); h._process(0.03); ok(h.party and h.palms == was and h.drawn.y == strings and h._on == 1.0, "midnight changes nothing on the street")
	app.unix = at("2027-01-01T03:00:01"); h._process(1.1); h._process(0.03); ok(not h.party and h.palms == was, "after three only the season's own lights")
	# the lamps on a drawbridge rise with its leaves
	app.origin = PackedFloat64Array([-2816.0, 0.0, 768.0]); app.cam.position = Vector3(-20, 11, -90); app.cam.look_at(Vector3(-17, 11, 0)); h._process(0.03); var flat := highest(h); app.director.core.bascule.up = 34.0; h._process(0.03)
	ok(h.lines.multimesh.visible_instance_count == 4 and absf(flat - 10.83) < 0.05 and highest(h) > flat + 8.0, "strings on the rails of the drawbridge: %.2f m, raised %.2f m" % [flat, highest(h)])
	f.tiles.clear(); h._process(0.25); ok(h._tiles.is_empty(), "tiles that are gone are forgotten")
	# the season ends while driving: they go out, then everything is gone
	app.unix = at("2027-01-07T00:00:01"); h._process(1.1); ok(h.palms != null and h._on < 1.0 and h._on > 0.0, "the last night ends by going out, not in one picture"); for i in 200: h._process(1.0 / 30.0)
	await process_frame; await process_frame
	ok(h.palms == null and h.get_child_count() == 0 and h.lamps == null and h._tiles.is_empty(), "nothing is left behind")
	app.unix = at("2027-02-14T20:00:00"); h._process(1.1); h._process(0.03); ok(h.palms != null and h.swags == null and h.trees == null, "a small set without evergreen"); app.slug = "tokyo"; h._process(1.1); for i in 200: h._process(1.0 / 30.0)
	ok(h.palms == null, "only Miami"); app.queue_free()
