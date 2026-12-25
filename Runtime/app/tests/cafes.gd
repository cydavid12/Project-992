extends SceneTree
## Cafe terraces: models, hours, putting away. godot --headless --path . -s tests/cafes.gd
const Kit := preload("res://cafes/kit.gd"); const Houses := preload("res://cafes/houses.gd")
var bad := 0; var n := 0
func ok(c: bool, what: String) -> void:
	n += 1
	if not c: bad += 1; print("FAIL ", what)

func _init() -> void:
	_models(); _hours(); _rows(); _node()
	print("cafes: %d checks, %d failed" % [n, bad]); quit(1 if bad else 0)

func _models() -> void:
	var limit := {"parasol": 1500, "chair": 1600, "table": 1700, "set": 1300, "glass": 900, "box": 1400, "pot": 1800, "stand": 500, "board": 400, "heater": 900}; var t0 := Time.get_ticks_msec(); var line := ""
	for kind: String in Kit.KINDS:
		var k: RefCounted = Kit.new(); var m: Array[Mesh] = k.meshes(kind); var last := 1 << 30; ok(m.size() == int(Kit.KINDS[kind][0]) and m.size() == Kit.KINDS[kind][1].size(), kind + " has its levels"); line += "%s" % kind
		for l in m.size():
			var a: Array = m[l].surface_get_arrays(0); var v: PackedVector3Array = a[Mesh.ARRAY_VERTEX]; var no: PackedVector3Array = a[Mesh.ARRAY_NORMAL]; var ix: PackedInt32Array = a[Mesh.ARRAY_INDEX]; var tris := ix.size() / 3; var fine := true; var box := m[l].get_aabb()
			for q in v.size(): fine = fine and v[q].is_finite() and absf(no[q].length() - 1.0) < 0.01
			ok(fine, "%s %d: points and normals are sound" % [kind, l]); ok(tris < last, "%s %d is coarser than the level before" % [kind, l]); last = tris; line += " %d" % tris
			ok(box.position.y > -0.02 and box.size.y < 3.4 and maxf(box.size.x, box.size.z) < 3.3, "%s %d stands on the ground in its size %s" % [kind, l, box])
			if l == 0: ok(tris <= limit[kind.get_slice("_", 0)], "%s: %d triangles" % [kind, tris])
		line += "; "
	print(line); print("all models in ", Time.get_ticks_msec() - t0, " ms"); t0 = Time.get_ticks_msec(); var p := Kit.patterns(); ok(p.get_layers() == 4 and p.has_mipmaps(), "patterns"); print("patterns in ", Time.get_ticks_msec() - t0, " ms")

func _hours() -> void:
	for id: String in ["a", "bb", "8b2f629a", "c3730c35"]:
		ok(Houses.state(id, 13.0, 3) == Houses.OPEN, "open at noon"); ok(Houses.state(id, 20.5, 5) == Houses.OPEN, "open in the evening"); ok(Houses.state(id, 4.5, 3) == Houses.SHUT, "shut at half past four"); ok(Houses.state(id, 5.99, 3) == Houses.SHUT and Houses.state(id, 6.01, 3) == Houses.SHUT, "no jump where the day changes")
		ok(Houses.state(id, 13.0, 3, 16.0) == Houses.SHUT and Houses.state(id, 13.0, 3, 3.0, 0.9) == Houses.SHUT, "storm and cloudburst shut it"); ok(Houses.state(id, 13.0, 3, 12.0) == Houses.HALF, "strong wind folds the parasols")
		var seen := {}; var was := -1; var steps := 0
		for q in 24 * 12: var s := Houses.state(id, fposmod(6.0 + q / 12.0, 24.0), 2 if q < 18 * 12 else 3); seen[s] = true; steps += 1 if s != was else 0; was = s
		ok(seen.size() == 3 and steps == 5, "one day: shut, half, open, half, shut (%d)" % steps)

func _house() -> Dictionary:
	var items := []
	for i in 6:
		var x := i * 3.0; items.append(["parasol_sq", x, 0.0, 0.0, 0.0, 1.0, 1.0, 0xC8322C, 0xF3F0E6, 1.0]); items.append(["box_hedge", x, 0.0, 2.4, 0.0, 1.0, 1.0, 0xD9D4C6, 0, 0.0])
		for s: float in [-0.75, 0.75]:
			items.append(["table_cloth", x + s, 0.0, 0.0, 0.0, 1.0, 1.0, 0xF3F0E8, 0x24406E, 0.0])
			for k: float in [-0.68, 0.68]: items.append(["chair_bistro", x + s, 0.0, k, PI if k > 0 else 0.0, 1.0, 1.0, 0xC8372D, 0, 0.0])
	items.append(["table_round", 30.0, 0.0, 9.0, 0.0, 1.0, 1.0, 0xF3F0E8, 0, 0.0]); items.append(["heater", 1.5, 0.0, 1.5, 0.0, 1.0, 1.0, 0xFFFFFF, 0, 0.0]); items.append(["stand", 20.0, 0.0, 1.0, 0.0, 1.0, 1.0, 0, 0, 0.0])
	return {"id": "test", "items": items, "cold": false}

func _count(r: Array, what: String) -> int: return r.filter(func(q: Array) -> bool: return String(q[0]).begins_with(what)).size()
func _rows() -> void:
	var h := _house(); var open := Houses.rows(h, Houses.OPEN); var half := Houses.rows(h, Houses.HALF); var shut := Houses.rows(h, Houses.SHUT); var wet := Houses.rows(h, Houses.OPEN, true)
	ok(_count(open, "chair") == 24 and _count(open, "table") == 13 and _count(open, "set") == 13 and _count(open, "glass") == 13, "open: every table laid"); ok(_count(open, "heater") == 0, "no heater on a warm day"); h.cold = true; ok(_count(Houses.rows(h, Houses.OPEN), "heater") == 1, "heater on a cold evening")
	ok(_count(wet, "set") == 12 and _count(wet, "table_cloth") == 12, "rain: only what stands dry is laid")
	ok(_count(half, "set") == 0 and _count(half, "chair") == 24 and _count(half, "parasol_shut") > 0 and _count(half, "parasol_sq") > 0, "half cleared")
	ok(_count(shut, "set") + _count(shut, "glass") + _count(shut, "stand") + _count(shut, "table_cloth") + _count(shut, "parasol_sq") == 0, "shut: nothing loose is left out"); ok(_count(shut, "chair") == 24 and _count(shut, "table") == 13 and _count(shut, "parasol_shut") == 6, "shut: nothing is lost, all is stacked")
	var foot := 0; var top := 0.0
	for r: Array in shut: if String(r[0]).begins_with("chair"): foot += 1 if r[1].origin.y < 0.01 else 0; top = maxf(top, r[1].origin.y)
	ok(foot == 5 and top < 0.4, "24 chairs in five stacks (%d, %.2f)" % [foot, top])
	var spots := (h.items as Array).map(func(q: Array) -> Vector2: return Vector2(q[1], q[3]))
	for r: Array in shut: if not (r[3] as Array).is_empty(): var at := Vector2(r[1].origin.x, r[1].origin.z); ok(spots.any(func(q: Vector2) -> bool: return q.distance_to(at) < 0.01), "nothing stands where nothing stood")
	var total := 0; for c: Dictionary in Houses.cells(open): for k: String in c.by: total += c.by[k].size() / 16
	ok(total == open.size(), "cells hold every row")

func _node() -> void:
	var T: Node3D = load("res://cafes/terraces.gd").new(); root.add_child(T); var h := _house(); h.at = [1000.0, 2.0, -500.0]; ok(T.take([h]), "takes a house"); var clear := {"wind_x": 1.0, "temperature": 25.0}
	var eye := Vector3(1000, 4, -490); T.follow(eye, Vector3.FORWARD, Vector3(900, 0, -400), 13.0, 3, clear, 0.03, true); ok(T.stats.models > 80 and T.stats.draws < 24, "drawn: %s" % T.stats)
	var seats: Array = T.seats(eye, 60.0); ok(seats.size() == 24, "a seat for each chair"); var face := true
	for s: Dictionary in seats: var to: Vector3 = s.table - s.p; face = face and Vector3(sin(s.yaw), 0, cos(s.yaw)).dot(to.normalized()) > 0.95
	ok(face, "seats look to their tables")
	for i in 60: T.follow(eye, Vector3.FORWARD, Vector3(900, 0, -400), 4.0, 3, clear, 0.1)
	ok(T.houses[0].key & 3 == Houses.OPEN, "nothing changes while it is in the picture")
	for i in 60: T.follow(eye + Vector3(0, 0, -45), Vector3.FORWARD, Vector3(900, 0, -400), 4.0, 3, clear, 0.1)
	ok(T.houses[0].key & 3 == Houses.SHUT, "stacked once it lies behind"); T.follow(Vector3(9000, 0, 0), Vector3.FORWARD, Vector3.ZERO, 4.0, 3, clear, 0.1); ok(T.houses[0].cells.is_empty(), "forgotten far away"); T.free()
